#!/usr/bin/env python3
"""
stylometry_audit.py — Open-Set Forensic Stylometry:
  - Burrows' Delta (classic Manhattan z-score distance)
  - Cosine Delta (Wurzburg Cosine Delta, top-performing modern Delta variant)
  - Open-Set General Impostors (GI) Method (random subspace ensemble vs external impostors)
  - Rolling Delta (sliding-window detection of mid-document collaboration/tampering)
  - Mandatory <2,000-word reliability floor warning & anti-Softmax discipline.

Zero mandatory external dependencies (pure Python 3.10+ stdlib).
"""

import argparse
import collections
import json
import math
import random
import re
import sys
from pathlib import Path


def tokenize_words(text: str) -> list[str]:
    return re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())


def load_text_map(path: Path) -> dict[str, str]:
    """Loads JSON {author_or_doc: text} or directory of .txt files."""
    if path.is_dir():
        return {p.stem: p.read_text(encoding="utf-8", errors="ignore") for p in sorted(path.glob("*.txt"))}
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return {str(k): str(v) for k, v in data.items()}
    raise ValueError("Expected directory of .txt files or JSON object mapping name -> text.")


def build_freq_vector(tokens: list[str], vocab: list[str]) -> list[float]:
    n = max(1, len(tokens))
    c = collections.Counter(tokens)
    return [c[w] / n for w in vocab]


def z_normalize(vectors: dict[str, list[float]]) -> tuple[dict[str, list[float]], list[float], list[float]]:
    keys = list(vectors.keys())
    dim = len(vectors[keys[0]])
    means = []
    stds = []
    for j in range(dim):
        col = [vectors[k][j] for k in keys]
        m = sum(col) / len(col)
        var = sum((x - m) ** 2 for x in col) / max(1, len(col) - 1)
        s = math.sqrt(var) if var > 1e-12 else 1.0
        means.append(m)
        stds.append(s)
    zvecs = {k: [(vectors[k][j] - means[j]) / stds[j] for j in range(dim)] for k in keys}
    return zvecs, means, stds


def burrows_delta(va: list[float], vb: list[float], idxs: list[int] | None = None) -> float:
    if idxs is None:
        return sum(abs(a - b) for a, b in zip(va, vb)) / max(1, len(va))
    return sum(abs(va[i] - vb[i]) for i in idxs) / max(1, len(idxs))


def cosine_delta(va: list[float], vb: list[float], idxs: list[int] | None = None) -> float:
    if idxs is None:
        dot = sum(a * b for a, b in zip(va, vb))
        na = math.sqrt(sum(a * a for a in va)) or 1e-12
        nb = math.sqrt(sum(b * b for b in vb)) or 1e-12
    else:
        dot = sum(va[i] * vb[i] for i in idxs)
        na = math.sqrt(sum(va[i] * va[i] for i in idxs)) or 1e-12
        nb = math.sqrt(sum(vb[i] * vb[i] for i in idxs)) or 1e-12
    cos_sim = max(-1.0, min(1.0, dot / (na * nb)))
    return 1.0 - cos_sim  # 0 = identical, 2 = opposite


def cmd_attribute(args) -> dict:
    q_text = Path(args.questioned).read_text(encoding="utf-8", errors="ignore")
    q_toks = tokenize_words(q_text)
    candidates = load_text_map(Path(args.candidates))
    impostors = load_text_map(Path(args.impostors)) if args.impostors else {}

    all_toks = {"__QUESTIONED__": q_toks}
    for k, txt in candidates.items():
        all_toks[f"CAND::{k}"] = tokenize_words(txt)
    for k, txt in impostors.items():
        all_toks[f"IMP::{k}"] = tokenize_words(txt)

    # Build Most Frequent Words (MFW) from reference corpus (candidates + impostors)
    ref_counts = collections.Counter()
    for k, toks in all_toks.items():
        if k != "__QUESTIONED__":
            ref_counts.update(toks)
    mfw = [w for w, _ in ref_counts.most_common(args.mfw)]
    if len(mfw) < 10:
        return {"error": "Corpus too small to build MFW stylometric profile (<10 unique words)."}

    # Fit z-score scaling ONLY on reference texts (strict train/test separation!)
    ref_vecs = {k: build_freq_vector(toks, mfw) for k, toks in all_toks.items() if k != "__QUESTIONED__"}
    ref_z, means, stds = z_normalize(ref_vecs)
    q_vec = build_freq_vector(q_toks, mfw)
    q_z = [(q_vec[j] - means[j]) / stds[j] for j in range(len(mfw))]

    # Closed-set Burrows & Cosine Delta rankings
    cand_results = []
    for cname in sorted(candidates.keys()):
        cz = ref_z[f"CAND::{cname}"]
        cand_results.append({
            "candidate": cname,
            "word_count": len(all_toks[f"CAND::{cname}"]),
            "burrows_delta": round(burrows_delta(q_z, cz), 4),
            "cosine_delta": round(cosine_delta(q_z, cz), 4),
        })
    cand_results.sort(key=lambda x: x["cosine_delta"])

    # Open-Set General Impostors (GI) Verification
    gi_summary = None
    imp_keys = [f"IMP::{k}" for k in sorted(impostors.keys())]
    if imp_keys:
        rng = random.Random(args.seed)
        feat_k = max(5, int(len(mfw) * 0.5))
        imp_sample_k = min(len(imp_keys), max(2, min(10, len(imp_keys))))
        gi_scores = {}
        for cname in sorted(candidates.keys()):
            cz = ref_z[f"CAND::{cname}"]
            wins = 0
            for _ in range(args.draws):
                f_idxs = rng.sample(range(len(mfw)), feat_k)
                sampled_imps = rng.sample(imp_keys, imp_sample_k)
                d_cand = cosine_delta(q_z, cz, f_idxs)
                d_best_imp = min(cosine_delta(q_z, ref_z[ik], f_idxs) for ik in sampled_imps)
                if d_cand < d_best_imp:
                    wins += 1
            win_rate = wins / args.draws
            gi_scores[cname] = {
                "gi_win_rate": round(win_rate, 4),
                "open_set_verdict": (
                    "SUPPORTED_OVER_IMPOSTORS" if win_rate >= 0.70 else
                    ("BORDERLINE_INCONCLUSIVE" if win_rate >= 0.45 else "REJECTED_BY_IMPOSTORS")
                ),
            }
        for row in cand_results:
            row["general_impostors"] = gi_scores[row["candidate"]]
        gi_summary = {
            "impostor_pool_size": len(imp_keys),
            "subspace_draws": args.draws,
            "features_per_draw": feat_k,
            "seed": args.seed,
        }

    warnings = []
    if len(q_toks) < 2000:
        warnings.append(
            f"SHORT_TEXT_RELIABILITY_WARNING: Questioned text has only {len(q_toks)} words (<2,000-word forensic stylometry floor). "
            "Treat results as exploratory triage only, NOT courtroom proof."
        )
    if not imp_keys:
        warnings.append(
            "CLOSED_SET_ONLY_WARNING: No external --impostors pool supplied. Standard Delta only finds who in the closed list is "
            "'least unlike' the text — supply genre-matched impostors for open-set verification!"
        )

    return {
        "mode": "forensic_stylometry_attribute",
        "questioned_word_count": len(q_toks),
        "mfw_dimension": len(mfw),
        "strict_train_test_normalization": True,
        "softmax_banned_note": "Raw Softmax probabilities are intentionally omitted; use Cosine Delta + General Impostors win-rate.",
        "warnings": warnings,
        "general_impostors_config": gi_summary,
        "ranked_candidates": cand_results,
    }


def cmd_rolling(args) -> dict:
    """Rolling Cosine Delta sliding window across a single document to spot style shifts or collaboration."""
    q_toks = tokenize_words(Path(args.questioned).read_text(encoding="utf-8", errors="ignore"))
    refs = load_text_map(Path(args.candidates))
    ref_toks = {k: tokenize_words(v) for k, v in refs.items()}

    ref_counts = collections.Counter()
    for toks in ref_toks.values():
        ref_counts.update(toks)
    mfw = [w for w, _ in ref_counts.most_common(args.mfw)]
    ref_vecs = {k: build_freq_vector(toks, mfw) for k, toks in ref_toks.items()}
    ref_z, means, stds = z_normalize(ref_vecs)

    win = args.window
    step = args.step
    slices = []
    for start in range(0, max(1, len(q_toks) - win + 1), step):
        seg = q_toks[start : start + win]
        if len(seg) < max(20, win // 3):
            break
        sv = build_freq_vector(seg, mfw)
        sz = [(sv[j] - means[j]) / stds[j] for j in range(len(mfw))]
        dists = {k: round(cosine_delta(sz, ref_z[k]), 4) for k in sorted(refs.keys())}
        best_author = min(dists, key=lambda k: dists[k])
        slices.append({
            "word_range": [start, start + len(seg)],
            "closest_author": best_author,
            "cosine_deltas": dists,
        })

    switches = sum(1 for a, b in zip(slices, slices[1:]) if a["closest_author"] != b["closest_author"])
    return {
        "mode": "rolling_delta_style_change",
        "total_words": len(q_toks),
        "window_words": win,
        "step_words": step,
        "windows_evaluated": len(slices),
        "author_switches_detected": switches,
        "style_shift_flagged": switches > 0,
        "windows": slices,
    }


def main():
    ap = argparse.ArgumentParser(description="Open-Set Forensic Stylometry (Burrows/Cosine Delta, General Impostors, Rolling Delta).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_a = sub.add_parser("attribute", help="Rank candidates with Burrows/Cosine Delta + Open-Set General Impostors.")
    p_a.add_argument("--questioned", required=True, help="Path to questioned document (.txt).")
    p_a.add_argument("--candidates", required=True, help="Directory of candidate .txt files or JSON {author: text}.")
    p_a.add_argument("--impostors", default=None, help="Optional directory or JSON of external genre-matched impostor texts.")
    p_a.add_argument("--mfw", type=int, default=150, help="Number of Most Frequent Words (default: 150).")
    p_a.add_argument("--draws", type=int, default=100, help="General Impostors subspace draws (default: 100).")
    p_a.add_argument("--seed", type=int, default=42)

    p_r = sub.add_parser("rolling", help="Rolling Delta sliding-window style-change / mid-document tampering detector.")
    p_r.add_argument("--questioned", required=True)
    p_r.add_argument("--candidates", required=True)
    p_r.add_argument("--mfw", type=int, default=100)
    p_r.add_argument("--window", type=int, default=150)
    p_r.add_argument("--step", type=int, default=50)

    args = ap.parse_args()
    out = cmd_attribute(args) if args.cmd == "attribute" else cmd_rolling(args)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
