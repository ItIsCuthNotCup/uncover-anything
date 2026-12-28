#!/usr/bin/env python3
"""
visual_fragment_joiner.py — Multi-Signal Physical, Visual & Textual Fragment
Reassembly Engine (Cairo Geniza manuscripts, shredded documents, Dead Sea
Scrolls, and broken tablets).

Combines:
  1. Boundary Ink-Row Profile Cross-Correlation (aligning left/right or top/bottom
     torn/cut edges across vertical/horizontal shifts using PIL grayscale strips)
  2. Script Line-Pitch Compatibility (autocorrelation of horizontal ink projections
     to verify matching inter-line ruling spacing across libraries!)
  3. Paper / Substrate Tone Compatibility (mean & std luminance near edges)
  4. Cross-Boundary Word / Syllable Continuation (detecting split words/names
     across a tear, e.g., half a name in Cambridge + half in Manchester!)
  5. Prior-Join Catalog Exclusion Check (avoiding rediscovering already-published joins)

Zero mandatory third-party deps beyond PIL (already bundled; graceful text-only fallback).
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def normalize_vec(vals: list[float]) -> list[float]:
    if not vals:
        return []
    m = sum(vals) / len(vals)
    centered = [v - m for v in vals]
    norm = math.sqrt(sum(x * x for x in centered))
    if norm < 1e-9:
        return [0.0] * len(vals)
    return [x / norm for x in centered]


def extract_image_features(img_path: Path, strip_px: int = 8) -> dict:
    if not HAS_PIL:
        raise RuntimeError("PIL/Pillow required for visual fragment feature extraction.")
    with Image.open(img_path) as im:
        gray = im.convert("L")
        w, h = gray.size
        px = gray.load()
        sw = min(strip_px, max(1, w // 4))
        sh = min(strip_px, max(1, h // 4))

        # Edge ink darkness profiles (255 - luminance so ink = high value)
        left_prof = [sum(255.0 - px[x, y] for x in range(sw)) / sw for y in range(h)]
        right_prof = [sum(255.0 - px[w - 1 - x, y] for x in range(sw)) / sw for y in range(h)]
        top_prof = [sum(255.0 - px[x, y] for y in range(sh)) / sh for x in range(w)]
        bot_prof = [sum(255.0 - px[x, h - 1 - y] for y in range(sh)) / sh for x in range(w)]

        # Full-width horizontal ink projection for inter-line pitch autocorrelation
        row_proj = [sum(255.0 - px[x, y] for x in range(0, w, max(1, w // 64))) for y in range(h)]
        rn = normalize_vec(row_proj)
        best_lag = 0
        best_ac = -1.0
        min_lag = max(4, h // 40)
        max_lag = min(h // 2, max(min_lag + 2, h // 3))
        for lag in range(min_lag, max_lag):
            ac = sum(rn[i] * rn[i + lag] for i in range(h - lag)) / max(1, h - lag)
            if ac > best_ac:
                best_ac = ac
                best_lag = lag

        # Paper background tone estimate (75th-percentile bright pixels)
        sample_vals = sorted(px[x, y] for y in range(0, h, max(1, h // 32)) for x in range(0, w, max(1, w // 32)))
        bg_tone = sample_vals[int(0.75 * (len(sample_vals) - 1))] if sample_vals else 200.0

    return {
        "width": w,
        "height": h,
        "left_prof": left_prof,
        "right_prof": right_prof,
        "top_prof": top_prof,
        "bot_prof": bot_prof,
        "estimated_line_pitch_px": best_lag if best_ac > 0.15 else None,
        "line_pitch_autocorr": round(best_ac, 4),
        "paper_bg_luminance": round(float(bg_tone), 2),
    }


def best_edge_alignment(prof_a: list[float], prof_b: list[float], max_shift: int = 12) -> tuple[float, int]:
    """Normalized cross-correlation between edge profiles allowing small shift."""
    la, lb = len(prof_a), len(prof_b)
    min_ov = max(8, min(la, lb) // 2)
    best_corr = -1.0
    best_shift = 0
    for shift in range(-max_shift, max_shift + 1):
        a0 = max(0, shift)
        b0 = max(0, -shift)
        ov = min(la - a0, lb - b0)
        if ov < min_ov:
            continue
        va = normalize_vec(prof_a[a0 : a0 + ov])
        vb = normalize_vec(prof_b[b0 : b0 + ov])
        corr = sum(x * y for x, y in zip(va, vb))
        if corr > best_corr:
            best_corr = corr
            best_shift = shift
    return round(best_corr, 4), best_shift


def check_cross_tear_word_join(left_lines: list[str], right_lines: list[str], vocab: set[str]) -> list[dict]:
    """Detects words/names split across the right edge of fragment A and left edge of fragment B."""
    hits = []
    for idx, (ll, rl) in enumerate(zip(left_lines, right_lines)):
        ltoks = re.findall(r"[A-Za-z\u0590-\u05FF\u0600-\u06FF]+", ll)
        rtoks = re.findall(r"[A-Za-z\u0590-\u05FF\u0600-\u06FF]+", rl)
        if not ltoks or not rtoks:
            continue
        joined = (ltoks[-1] + rtoks[0]).lower()
        if len(joined) >= 4 and (joined in vocab):
            hits.append({
                "line_index": idx,
                "left_half": ltoks[-1],
                "right_half": rtoks[0],
                "reconstructed_word": joined,
            })
    return hits


def main():
    ap = argparse.ArgumentParser(description="Multi-signal visual + physical + cross-tear textual fragment joiner.")
    ap.add_argument("--input", required=True, help="JSON list of fragments: [{'id', 'collection', 'image_path'?, 'edge_lines'?}]")
    ap.add_argument("--wordlist", default=None, help="Optional dictionary/lexicon file (.txt or .txt.gz); defaults to bundled ENABLE1 wordlist.")
    ap.add_argument("--prior-joins", default=None, help="Optional JSON list of already-known joins [['idA','idB'], ...] to flag as PRIOR_KNOWN.")
    ap.add_argument("--max-shift", type=int, default=12, help="Max vertical/horizontal pixel alignment shift.")
    ap.add_argument("--top-k", type=int, default=20)
    args = ap.parse_args()

    frags = json.loads(Path(args.input).read_text(encoding="utf-8"))
    prior_set = set()
    if args.prior_joins and Path(args.prior_joins).exists():
        for pair in json.loads(Path(args.prior_joins).read_text(encoding="utf-8")):
            prior_set.add(tuple(sorted([str(pair[0]), str(pair[1])])))

    vocab = set()
    _eng_dir = str(Path(__file__).resolve().parent)
    if _eng_dir not in sys.path:
        sys.path.insert(0, _eng_dir)
    from _wordlist import iter_wordlist, resolve_wordlist
    wl = resolve_wordlist(args.wordlist)
    if wl is not None:
        for ln in iter_wordlist(wl):
            w = ln.lower()
            if len(w) >= 4:
                vocab.add(w)
    # Also allow custom lexicon words supplied in fragment metadata
    for fr in frags:
        for kw in fr.get("expected_lexicon", []):
            vocab.add(str(kw).strip().lower())

    feats = {}
    for fr in frags:
        fid = str(fr["id"])
        img_p = fr.get("image_path")
        feats[fid] = extract_image_features(Path(img_p)) if (img_p and Path(img_p).exists()) else None

    candidates = []
    for i in range(len(frags)):
        fa = frags[i]
        ida = str(fa["id"])
        for j in range(len(frags)):
            if i == j:
                continue
            fb = frags[j]
            idb = str(fb["id"])

            edge_corr = 0.0
            shift = 0
            pitch_compat = 0.5
            bg_compat = 0.5
            has_visual = feats[ida] is not None and feats[idb] is not None

            if has_visual:
                edge_corr, shift = best_edge_alignment(feats[ida]["right_prof"], feats[idb]["left_prof"], args.max_shift)
                pa, pb = feats[ida]["estimated_line_pitch_px"], feats[idb]["estimated_line_pitch_px"]
                if pa and pb:
                    pitch_diff = abs(pa - pb) / max(pa, pb)
                    pitch_compat = max(0.0, 1.0 - pitch_diff * 4.0)
                bg_diff = abs(feats[ida]["paper_bg_luminance"] - feats[idb]["paper_bg_luminance"])
                bg_compat = max(0.0, 1.0 - bg_diff / 80.0)

            word_joins = check_cross_tear_word_join(fa.get("edge_lines", []), fb.get("edge_lines", []), vocab)
            word_score = min(1.0, len(word_joins) * 0.5)

            if has_visual:
                combined = 0.45 * max(0.0, edge_corr) + 0.20 * pitch_compat + 0.15 * bg_compat + 0.20 * word_score
            else:
                combined = word_score

            if combined < 0.35:
                continue

            pair_key = tuple(sorted([ida, idb]))
            candidates.append({
                "left_fragment": ida,
                "right_fragment": idb,
                "collections": [fa.get("collection", "unknown"), fb.get("collection", "unknown")],
                "cross_collection_join": fa.get("collection") != fb.get("collection") and bool(fa.get("collection")),
                "novelty_status": "PRIOR_KNOWN_IN_CATALOG" if pair_key in prior_set else "NOVEL_CANDIDATE_REQUIRES_EXPERT_CHECK",
                "combined_join_score": round(combined, 4),
                "visual_right_to_left_corr": edge_corr if has_visual else None,
                "best_vertical_shift_px": shift if has_visual else None,
                "line_pitch_compatibility": round(pitch_compat, 4) if has_visual else None,
                "paper_tone_compatibility": round(bg_compat, 4) if has_visual else None,
                "cross_tear_word_reconstructions": word_joins,
            })

    candidates.sort(key=lambda x: (-x["combined_join_score"], x["left_fragment"]))
    print(json.dumps({
        "mode": "visual_and_textual_fragment_joiner",
        "fragments_analyzed": len(frags),
        "candidate_joins_found": len(candidates),
        "top_joins": candidates[: args.top_k],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
