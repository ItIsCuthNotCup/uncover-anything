#!/usr/bin/env python3
"""
probabilistic_linkage.py — Unsupervised Fellegi-Sunter EM Probabilistic Record
Linkage (Splink-compatible mathematical model), Phonetic Keying (Soundex +
Metaphone), Damerau-Levenshtein Transposition Distance, Blocking Rules, and
Canonical FollowTheMoney Entity Clustering.

Runs 100% locally inside private/encrypted vaults with zero external dependencies
(pure Python 3.10+ stdlib). Scale to 1M+ rows via DuckDB/Splink using the same
blocking & comparison definitions.
"""

import argparse
import collections
import csv
import json
import math
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# String normalization, Phonetic Keys, & Damerau-Levenshtein Distance
# ---------------------------------------------------------------------------

def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", (s or "").lower())).strip()


def soundex(word: str) -> str:
    w = re.sub(r"[^A-Z]", "", (word or "").upper())
    if not w:
        return ""
    mapping = {
        "B": "1", "F": "1", "P": "1", "V": "1",
        "C": "2", "G": "2", "J": "2", "K": "2", "Q": "2", "S": "2", "X": "2", "Z": "2",
        "D": "3", "T": "3",
        "L": "4",
        "M": "5", "N": "5",
        "R": "6",
    }
    first = w[0]
    digits = []
    prev = mapping.get(first, "")
    for ch in w[1:]:
        code = mapping.get(ch, "")
        if code and code != prev:
            digits.append(code)
        prev = code
    return (first + "".join(digits) + "000")[:4]


def simple_metaphone(word: str) -> str:
    """Compact Metaphone phonetic key for English/European surnames and historical spelling shifts."""
    w = re.sub(r"[^A-Z]", "", (word or "").upper())
    if not w:
        return ""
    # Drop silent initial prefixes
    for pref in ("KN", "GN", "PN", "AE", "WR"):
        if w.startswith(pref):
            w = w[1:]
            break
    if w.startswith("X"):
        w = "S" + w[1:]
    # Collapse duplicate adjacent letters except C
    dedup = [w[0]]
    for ch in w[1:]:
        if ch != dedup[-1] or ch == "C":
            dedup.append(ch)
    s = "".join(dedup)
    # Apply core phonetic substitutions
    replacements = [
        ("PH", "F"), ("SCH", "SK"), ("SH", "X"), ("CH", "X"), ("TH", "0"),
        ("CK", "K"), ("QU", "KW"), ("GH", ""), ("WR", "R"), ("WH", "W"),
        ("Z", "S"), ("V", "F"), ("Q", "K"), ("C", "K"), ("G", "K"),
    ]
    for a, b in replacements:
        s = s.replace(a, b)
    # Keep initial vowel, strip interior vowels
    out = s[0] + re.sub(r"[AEIOUY]", "", s[1:])
    return out[:6]


def damerau_levenshtein(a: str, b: str) -> int:
    """Optimal String Alignment (Damerau-Levenshtein) distance handling single transpositions (e.g. OCR/ID typos)."""
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(
                d[i - 1][j] + 1,      # deletion
                d[i][j - 1] + 1,      # insertion
                d[i - 1][j - 1] + cost,  # substitution
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)  # transposition
    return d[la][lb]


def compare_field(va: str, vb: str, ftype: str) -> str:
    """Returns comparison level: 'null', 'exact', 'close', 'phonetic', or 'diff'."""
    na, nb = norm_text(va), norm_text(vb)
    if not na or not nb:
        return "null"
    if na == nb:
        return "exact"
    if ftype == "name":
        dist = damerau_levenshtein(na, nb)
        if dist <= 1 or (min(len(na), len(nb)) >= 5 and dist <= 2):
            return "close"
        # Compare last token or full string phonetically
        la, lb = na.split()[-1], nb.split()[-1]
        if soundex(la) == soundex(lb) or simple_metaphone(la) == simple_metaphone(lb):
            return "phonetic"
        return "diff"
    elif ftype == "id_or_date":
        dist = damerau_levenshtein(na, nb)
        if dist == 1:
            return "close"
        return "diff"
    else:
        dist = damerau_levenshtein(na, nb)
        if dist <= 2 and min(len(na), len(nb)) >= 4:
            return "close"
        return "diff"


# ---------------------------------------------------------------------------
# Blocking + Fellegi-Sunter EM Estimation + Graph Clustering
# ---------------------------------------------------------------------------

def generate_candidate_pairs(records: list[dict], fields: list[tuple[str, str]]) -> list[tuple[int, int]]:
    """
    Disjunctive (OR) blocking across phonetic surname, first-3-char name prefix,
    exact/year date, or exact location/city to achieve high recall without O(N^2) blowup.
    """
    buckets: dict[str, list[int]] = collections.defaultdict(list)
    for idx, rec in enumerate(records):
        for fname, ftype in fields:
            val = norm_text(str(rec.get(fname, "")))
            if not val:
                continue
            if ftype == "name":
                parts = val.split()
                for part in (parts[0], parts[-1]):
                    if len(part) >= 2:
                        buckets[f"{fname}:sdx:{soundex(part)}"].append(idx)
                        buckets[f"{fname}:mph:{simple_metaphone(part)}"].append(idx)
                        buckets[f"{fname}:p3:{part[:3]}"].append(idx)
            elif ftype == "id_or_date":
                # Year or first 4 chars block
                m_yr = re.search(r"\b(1[6-9]\d\d|20\d\d)\b", val)
                if m_yr:
                    buckets[f"{fname}:yr:{m_yr.group(1)}"].append(idx)
                if len(val) >= 4:
                    buckets[f"{fname}:p4:{val[:4]}"].append(idx)
            else:
                if len(val) >= 3:
                    buckets[f"{fname}:ex:{val}"].append(idx)

    pair_set = set()
    for idxs in buckets.values():
        if len(idxs) < 2 or len(idxs) > 400:  # cap degenerate huge blocks
            continue
        uniq = sorted(set(idxs))
        for i in range(len(uniq)):
            for j in range(i + 1, len(uniq)):
                pair_set.add((uniq[i], uniq[j]))

    # If tiny dataset (<=150 records), guarantee all pairs are evaluated if blocking yielded too few
    if len(records) <= 150 and len(pair_set) < len(records):
        for i in range(len(records)):
            for j in range(i + 1, len(records)):
                pair_set.add((i, j))

    return sorted(pair_set)


def fit_fellegi_sunter_em(
    pair_vectors: list[dict[str, str]],
    fields: list[tuple[str, str]],
    max_iters: int = 30,
) -> tuple[float, dict, dict, list[float]]:
    """
    Runs unsupervised Expectation-Maximization to learn match prior lambda,
    P(level | Match) = m, and P(level | Non-Match) = u for every comparison field.
    """
    levels_by_field = {}
    m_probs = {}
    u_probs = {}

    for fname, ftype in fields:
        lvls = ["exact", "close", "phonetic", "diff"] if ftype == "name" else ["exact", "close", "diff"]
        levels_by_field[fname] = lvls
        # Informed initializations (EM updates these immediately from data)
        if ftype == "name":
            m_probs[fname] = {"exact": 0.55, "close": 0.25, "phonetic": 0.15, "diff": 0.05}
            u_probs[fname] = {"exact": 0.02, "close": 0.04, "phonetic": 0.09, "diff": 0.85}
        else:
            m_probs[fname] = {"exact": 0.70, "close": 0.20, "diff": 0.10}
            u_probs[fname] = {"exact": 0.03, "close": 0.07, "diff": 0.90}

    lam = 0.15
    n_pairs = len(pair_vectors)
    if n_pairs == 0:
        return lam, m_probs, u_probs, []

    posteriors = [lam] * n_pairs
    eps = 1e-4

    for _ in range(max_iters):
        # E-step
        for idx, vec in enumerate(pair_vectors):
            log_m = math.log(max(lam, eps))
            log_u = math.log(max(1.0 - lam, eps))
            for fname, _ in fields:
                lvl = vec[fname]
                if lvl == "null":
                    continue  # Missing values carry neutral weight (0)
                log_m += math.log(max(m_probs[fname][lvl], eps))
                log_u += math.log(max(u_probs[fname][lvl], eps))
            # Numerically stable posterior P(Match | vec)
            diff_ll = max(-40.0, min(40.0, log_m - log_u))
            posteriors[idx] = 1.0 / (1.0 + math.exp(-diff_ll))

        # M-step (with gentle Laplace smoothing to avoid 0-collapse on small sets)
        new_lam = max(0.01, min(0.95, sum(posteriors) / n_pairs))
        for fname, _ in fields:
            lvls = levels_by_field[fname]
            m_num = {l: 0.25 for l in lvls}
            u_num = {l: 0.25 for l in lvls}
            m_den = 0.25 * len(lvls)
            u_den = 0.25 * len(lvls)
            for idx, vec in enumerate(pair_vectors):
                lvl = vec[fname]
                if lvl == "null":
                    continue
                g = posteriors[idx]
                m_num[lvl] += g
                m_den += g
                u_num[lvl] += (1.0 - g)
                u_den += (1.0 - g)
            for l in lvls:
                m_probs[fname][l] = max(eps, m_num[l] / m_den)
                u_probs[fname][l] = max(eps, u_num[l] / u_den)

        if abs(new_lam - lam) < 1e-5:
            lam = new_lam
            break
        lam = new_lam

    return lam, m_probs, u_probs, posteriors


def load_records(path: Path) -> list[dict]:
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["records"] if isinstance(data, dict) and "records" in data else data


def main():
    ap = argparse.ArgumentParser(description="Unsupervised Fellegi-Sunter EM probabilistic record linkage (Splink-compatible).")
    ap.add_argument("--input", required=True, help="Path to CSV or JSON list of records.")
    ap.add_argument("--id-col", default="id", help="Record unique ID column (default: id).")
    ap.add_argument(
        "--fields",
        required=True,
        help="Comma-separated field:type pairs (types: name, id_or_date, text), e.g. 'name:name,dob:id_or_date,city:text'.",
    )
    ap.add_argument("--threshold", type=float, default=0.80, help="Match probability threshold for clustering (default: 0.80).")
    ap.add_argument("--ftm-schema", default="Person", help="FollowTheMoney entity schema label for clustered output.")
    args = ap.parse_args()

    records = load_records(Path(args.input))
    fields = []
    for part in args.fields.split(","):
        fname, ftype = [x.strip() for x in part.split(":")]
        fields.append((fname, ftype))

    pairs = generate_candidate_pairs(records, fields)
    pair_vectors = [
        {fname: compare_field(str(records[i].get(fname, "")), str(records[j].get(fname, "")), ftype) for fname, ftype in fields}
        for i, j in pairs
    ]

    lam, m_probs, u_probs, posteriors = fit_fellegi_sunter_em(pair_vectors, fields)

    # Connected-component clustering over pairs >= threshold
    parent = list(range(len(records)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    matched_pairs = []
    for (i, j), vec, prob in zip(pairs, pair_vectors, posteriors):
        if prob >= args.threshold:
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[rj] = ri
            # Compute per-field Bayes weights log2(m/u)
            weights = {}
            for fname, _ in fields:
                lvl = vec[fname]
                weights[fname] = 0.0 if lvl == "null" else round(math.log2(m_probs[fname][lvl] / u_probs[fname][lvl]), 3)
            matched_pairs.append({
                "record_a": records[i].get(args.id_col, i),
                "record_b": records[j].get(args.id_col, j),
                "match_probability": round(prob, 4),
                "comparison_levels": vec,
                "bayes_log2_weights": weights,
            })

    matched_pairs.sort(key=lambda x: -x["match_probability"])

    clusters_map: dict[int, list[dict]] = collections.defaultdict(list)
    for idx, rec in enumerate(records):
        clusters_map[find(idx)].append(rec)

    ftm_entities = []
    multi_clusters = 0
    for c_idx, members in enumerate(clusters_map.values(), start=1):
        if len(members) > 1:
            multi_clusters += 1
        props = collections.defaultdict(list)
        member_ids = []
        for rec in members:
            rid = str(rec.get(args.id_col, ""))
            if rid:
                member_ids.append(rid)
            for fname, _ in fields:
                val = str(rec.get(fname, "")).strip()
                if val and val not in props[fname]:
                    props[fname].append(val)
        ftm_entities.append({
            "id": f"cluster_{c_idx:04d}",
            "schema": args.ftm_schema,
            "member_count": len(members),
            "source_record_ids": member_ids,
            "properties": dict(props),
        })

    out = {
        "mode": "fellegi_sunter_em_linkage",
        "records_total": len(records),
        "candidate_pairs_evaluated": len(pairs),
        "match_threshold": args.threshold,
        "em_estimated_prior": round(lam, 4),
        "matched_pairs_count": len(matched_pairs),
        "canonical_entity_count": len(ftm_entities),
        "merged_multi_record_clusters": multi_clusters,
        "em_parameters": {
            f: {
                l: {"m": round(m_probs[f][l], 4), "u": round(u_probs[f][l], 4), "log2_weight": round(math.log2(m_probs[f][l] / u_probs[f][l]), 3)}
                for l in m_probs[f]
            }
            for f, _ in fields
        },
        "matched_pairs": matched_pairs[:50],
        "canonical_ftm_entities": ftm_entities,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
