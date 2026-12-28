#!/usr/bin/env python3
"""
lexicon_and_rarity_gate.py — Deterministic Sign/Lemma Grounding (M01),
Hybrid [UNDECIPHERED] Parsing (M02), Lemma-Rarity & Ultra-Short Hallucination
Gating (Galen r=-0.97 / HalloMTBench <50-token guard), and eBL-Style 3-Gram
Fragment Joining.

Zero mandatory external dependencies (pure Python 3.10+ stdlib + sqlite3).
"""

import argparse
import collections
import json
import re
import sqlite3
import sys
from pathlib import Path


NOISE_TOKENS = {"cvve", "cvne", "1", ""}


def clean_epigraphic_tokens(text: str, strip_orig_xml: bool = True) -> list[str]:
    """Cleans editorial noise (XML <orig>, ORACC cvve/cvne tags) while preserving ATF numerals like 1(u)."""
    s = text
    if strip_orig_xml and "<orig" in s:
        s = re.sub(r"<orig[^>]*>.*?</orig>", "", s, flags=re.DOTALL)
        s = re.sub(r"<[^>]+>", " ", s)
    raw_tokens = re.split(r"\s+", s.strip())
    out = []
    for tok in raw_tokens:
        t = tok.strip(",;:.!?")
        if not t or t.lower() in NOISE_TOKENS:
            continue
        out.append(t)
    return out


def load_lexicon(path: Path, table: str = "lexicon", key_col: str = "form", gloss_col: str = "gloss", freq_col: str = "freq") -> dict:
    """Loads lexicon from JSON dict/list or SQLite DB -> mapping normalized_key -> {gloss, freq, readings}."""
    lex: dict[str, dict] = {}
    if path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
        conn = sqlite3.connect(str(path))
        cur = conn.cursor()
        # Check available columns gracefully
        cols = [r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()]
        has_freq = freq_col in cols
        q = f"SELECT {key_col}, {gloss_col}" + (f", {freq_col}" if has_freq else "") + f" FROM {table}"
        for row in cur.execute(q):
            k = str(row[0]).strip().lower()
            g = str(row[1]).strip() if row[1] is not None else ""
            fr = int(row[2]) if (has_freq and row[2] is not None) else 10
            if k and g and g != "1":
                entry = lex.setdefault(k, {"glosses": [], "freq": 0})
                if g not in entry["glosses"]:
                    entry["glosses"].append(g)
                entry["freq"] = max(entry["freq"], fr)
        conn.close()
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, dict):
                    glosses = v.get("glosses") or ([v["gloss"]] if v.get("gloss") else [])
                    lex[k.lower()] = {"glosses": glosses, "freq": int(v.get("freq", 10))}
                elif isinstance(v, list):
                    lex[k.lower()] = {"glosses": [str(x) for x in v], "freq": 10}
                else:
                    lex[k.lower()] = {"glosses": [str(v)], "freq": 10}
        elif isinstance(data, list):
            for row in data:
                k = str(row.get(key_col, "")).strip().lower()
                g = str(row.get(gloss_col, "")).strip()
                if k and g:
                    entry = lex.setdefault(k, {"glosses": [], "freq": 0})
                    if g not in entry["glosses"]:
                        entry["glosses"].append(g)
                    entry["freq"] = max(entry["freq"], int(row.get(freq_col, 10)))
    return lex


def is_damaged_token(tok: str) -> bool:
    return bool(re.match(r"^(\[.*\]|\[---\]|x+|X+|\.\.\.|\[-\d+-\])$", tok))


def is_atf_numeral(tok: str) -> bool:
    return bool(re.match(r"^\d+(\([a-zA-Z0-9]+\))?$", tok))


def run_ground(args) -> dict:
    raw = args.text if args.text else Path(args.input).read_text(encoding="utf-8")
    tokens = clean_epigraphic_tokens(raw)
    lex = load_lexicon(Path(args.lexicon), table=args.table, key_col=args.key_col, gloss_col=args.gloss_col, freq_col=args.freq_col)

    parsed = []
    grounded = 0
    damaged = 0
    undeciphered = 0
    rare_tokens = []
    polyvalent_tokens = []

    for idx, tok in enumerate(tokens):
        if is_damaged_token(tok):
            damaged += 1
            parsed.append({"idx": idx, "raw": tok, "status": "DAMAGED_LACUNA", "slot": "[DAMAGED_LACUNA]"})
            continue
        if is_atf_numeral(tok):
            grounded += 1
            parsed.append({"idx": idx, "raw": tok, "status": "NUMERAL", "slot": f"NUM({tok})", "freq": 9999})
            continue

        norm = tok.strip("[]#?!").lower()
        hit = lex.get(norm)
        if hit and hit["glosses"]:
            grounded += 1
            is_rare = hit["freq"] <= args.rare_threshold
            if is_rare:
                rare_tokens.append({"raw": tok, "norm": norm, "freq": hit["freq"], "injected_glosses": hit["glosses"]})
            if len(hit["glosses"]) > 1:
                polyvalent_tokens.append({"raw": tok, "readings": hit["glosses"]})
            parsed.append({
                "idx": idx,
                "raw": tok,
                "status": "GROUNDED_RARE" if is_rare else "GROUNDED",
                "slot": "/".join(hit["glosses"][:3]),
                "corpus_freq": hit["freq"],
                "polyvalent": len(hit["glosses"]) > 1,
                "rare_lemma_flag": is_rare,
            })
        else:
            undeciphered += 1
            parsed.append({"idx": idx, "raw": tok, "status": "UNDECIPHERED", "slot": f"[UNDECIPHERED:{tok}]"})

    evaluable = max(1, len(tokens) - damaged)
    coverage = grounded / evaluable
    rare_ratio = len(rare_tokens) / max(1, grounded)

    # Mandatory Hallucination & Quality Risk Gates
    risk_flags = []
    if len(tokens) < 50:
        risk_flags.append("ULTRA_SHORT_HALLUCINATION_RISK (<50 tokens: HalloMTBench U-shaped peak — require human/corpus verification)")
    if len(tokens) > 6000:
        risk_flags.append("LONG_CONTEXT_DRIFT_RISK (>6000 tokens — chunk deterministically with overlap)")
    if rare_ratio >= 0.25 or len(rare_tokens) >= 2:
        risk_flags.append(f"HIGH_LEMMA_RARITY_RISK ({len(rare_tokens)} rare lemmas <= freq {args.rare_threshold}; Galen benchmark r=-0.97 failure predictor — inject verified dictionary glosses and mandate expert review)")
    if coverage < args.min_coverage:
        risk_flags.append(f"BELOW_GROUNDING_FLOOR ({coverage:.1%} < {args.min_coverage:.0%} — DO NOT emit fluent English prose; emit hybrid [UNDECIPHERED] parse only)")
    if undeciphered > 0:
        risk_flags.append(f"PARTIAL_DECIPHERMENT ({undeciphered} unknown tokens MUST remain explicitly tagged [UNDECIPHERED])")

    if coverage >= args.min_coverage and undeciphered == 0:
        gate_verdict = "READY_FOR_GLOSSED_TRANSLATION"
    elif coverage >= 0.30:
        gate_verdict = "HYBRID_PARTIAL_PARSE_ONLY"
    else:
        gate_verdict = "REJECT_INSUFFICIENT_LEXICAL_GROUNDING"

    hybrid_skeleton = " ".join(p["slot"] for p in parsed)
    return {
        "mode": "ground_and_rarity_gate",
        "verdict": gate_verdict,
        "token_count": len(tokens),
        "evaluable_tokens": evaluable,
        "grounded_count": grounded,
        "damaged_count": damaged,
        "undeciphered_count": undeciphered,
        "lexical_coverage": round(coverage, 4),
        "min_coverage_threshold": args.min_coverage,
        "rare_lemma_count": len(rare_tokens),
        "polyvalent_token_count": len(polyvalent_tokens),
        "risk_flags": risk_flags,
        "rare_lemmas_with_injected_glosses": rare_tokens,
        "hybrid_skeleton": hybrid_skeleton,
        "parsed_tokens": parsed,
    }


def run_fragment_join(args) -> dict:
    """
    eBL-style overlapping n-gram fragment matcher across ancient tablets/inscriptions.
    Input JSON: [{"id": "P123", "tokens": ["a", "b", "c", ...]}, ...] OR {"id": "a b c ..."}
    """
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    docs = []
    if isinstance(raw, dict):
        for k, v in raw.items():
            toks = v if isinstance(v, list) else clean_epigraphic_tokens(str(v))
            docs.append((str(k), [t.lower() for t in toks if not is_damaged_token(t)]))
    else:
        for row in raw:
            did = str(row["id"])
            val = row.get("tokens") if "tokens" in row else row.get("text", "")
            toks = val if isinstance(val, list) else clean_epigraphic_tokens(str(val))
            docs.append((did, [t.lower() for t in toks if not is_damaged_token(t)]))

    k = args.ngram
    inv_index: dict[tuple[str, ...], list[tuple[int, int]]] = collections.defaultdict(list)
    doc_ngrams: list[set[tuple[str, ...]]] = []

    for di, (did, toks) in enumerate(docs):
        ngs = set()
        for pos in range(len(toks) - k + 1):
            ng = tuple(toks[pos : pos + k])
            ngs.add(ng)
            inv_index[ng].append((di, pos))
        doc_ngrams.append(ngs)

    # Score pairwise candidate joins
    pair_hits: dict[tuple[int, int], list[tuple[str, ...]]] = collections.defaultdict(list)
    for ng, postings in inv_index.items():
        if len(postings) < 2 or len(postings) > 50:  # skip ultra-common boilerplate
            continue
        doc_ids = sorted({di for di, _ in postings})
        for i in range(len(doc_ids)):
            for j in range(i + 1, len(doc_ids)):
                pair_hits[(doc_ids[i], doc_ids[j])].append(ng)

    candidates = []
    for (i, j), shared in pair_hits.items():
        if len(shared) < args.min_shared:
            continue
        union_sz = len(doc_ngrams[i] | doc_ngrams[j]) or 1
        min_sz = min(len(doc_ngrams[i]), len(doc_ngrams[j])) or 1
        candidates.append({
            "fragment_a": docs[i][0],
            "fragment_b": docs[j][0],
            "shared_ngrams": len(shared),
            "overlap_coeff": round(len(shared) / min_sz, 4),
            "jaccard": round(len(shared) / union_sz, 4),
            "sample_matches": [" ".join(ng) for ng in sorted(shared)[:8]],
        })

    candidates.sort(key=lambda x: (-x["shared_ngrams"], -x["overlap_coeff"]))
    return {
        "mode": "ebl_fragment_join",
        "fragments_indexed": len(docs),
        "ngram_size": k,
        "min_shared_ngrams": args.min_shared,
        "candidate_joins_found": len(candidates),
        "top_candidates": candidates[: args.top_k],
    }


def main():
    ap = argparse.ArgumentParser(description="Deterministic lexicon grounding, lemma-rarity gate, and eBL 3-gram fragment joiner.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_g = sub.add_parser("ground", help="Ground raw tokens in SQLite/JSON scholarly lexicon + enforce rarity/short-text gates.")
    p_g.add_argument("--lexicon", required=True, help="Path to SQLite (.db/.sqlite) or JSON lexicon.")
    p_g.add_argument("--text", default=None, help="Inline transliteration text.")
    p_g.add_argument("--input", default=None, help="Path to transliteration text file.")
    p_g.add_argument("--table", default="lexicon", help="SQLite table name (default: lexicon).")
    p_g.add_argument("--key-col", default="form", help="Lexicon key column (default: form).")
    p_g.add_argument("--gloss-col", default="gloss", help="Lexicon gloss column (default: gloss).")
    p_g.add_argument("--freq-col", default="freq", help="Reference corpus frequency column (default: freq).")
    p_g.add_argument("--min-coverage", type=float, default=0.50, help="Hard lexical grounding floor (default: 0.50).")
    p_g.add_argument("--rare-threshold", type=int, default=5, help="Corpus frequency <= threshold triggers lemma-rarity flag.")

    p_f = sub.add_parser("fragment-join", help="eBL-style overlapping n-gram fragment matcher across ancient tablets.")
    p_f.add_argument("--input", required=True, help="JSON list/dict of fragments with token sequences.")
    p_f.add_argument("--ngram", type=int, default=3, help="Sign/word n-gram size (default: 3, matching LMU eBL).")
    p_f.add_argument("--min-shared", type=int, default=2, help="Minimum shared n-grams to propose a join.")
    p_f.add_argument("--top-k", type=int, default=25, help="Maximum candidate joins to return.")

    args = ap.parse_args()
    if args.cmd == "ground":
        if not args.text and not args.input:
            ap.error("Provide --text or --input for ground mode.")
        out = run_ground(args)
    else:
        out = run_fragment_join(args)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
