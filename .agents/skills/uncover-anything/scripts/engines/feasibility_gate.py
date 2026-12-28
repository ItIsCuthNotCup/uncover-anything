#!/usr/bin/env python3
"""
feasibility_gate.py — Pre-Decipherment Feasibility Firewall.

Implements:
  - `cipher`: Shannon Unicity Distance U = H(K)/D, Friedman IC, Chi-Square OTP test,
              cipher-cluster triage, and Multi-Solution Dictionary Enumeration (M14).
  - `script`: Gelb Type 0-III gate, exact deduplication, Rao conditional bigram entropy
              vs. within-inscription permutation null (M06, anchored to Vinca 0.58% control),
              Zipf slope, stock-phrase recurrence (3..6), hapax legomenon + allograph-merge
              stress test, and Cramer's V positional rigidity + exact hypergeometric locks (M07).
  - `cross-modal`: Mutual Information I(Token; Group) vs. shuffled null (M08) + raw &
              type-deduplicated pairwise Jensen-Shannon Divergence (M09).

Zero mandatory external dependencies (pure Python 3.10+ stdlib).
"""

import argparse
import collections
import json
import math
import os
import random
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Exact math helpers (pure Python stdlib — zero scipy/numpy required)
# ---------------------------------------------------------------------------

def chi2_sf_approx(x: float, df: int) -> float:
    """Upper-tail survival function P(Chi2_df >= x) via regularized gamma series/continued fraction."""
    if x <= 0.0:
        return 1.0
    if df <= 0:
        return 0.0
    a = df / 2.0
    z = x / 2.0
    # Use series for z < a + 1, Lentz continued fraction for z >= a + 1
    if z < a + 1.0:
        ap = a
        summ = 1.0 / a
        delta = summ
        for _ in range(200):
            ap += 1.0
            delta *= z / ap
            summ += delta
            if abs(delta) < abs(summ) * 1e-12:
                break
        p_lower = summ * math.exp(-z + a * math.log(z) - math.lgamma(a))
        return max(0.0, min(1.0, 1.0 - p_lower))
    else:
        b = z + 1.0 - a
        c = 1.0 / 1e-30
        d = 1.0 / b
        h = d
        for i in range(1, 200):
            an = -i * (i - a)
            b += 2.0
            d = an * d + b
            if abs(d) < 1e-30:
                d = 1e-30
            c = b + an / c
            if abs(c) < 1e-30:
                c = 1e-30
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-12:
                break
        q_upper = math.exp(-z + a * math.log(z) - math.lgamma(a)) * h
        return max(0.0, min(1.0, q_upper))


def hypergeom_sf(k: int, N: int, K: int, n: int) -> float:
    """Exact P(X >= k) for Hypergeometric(population=N, successes=K, draws=n)."""
    if k <= 0:
        return 1.0
    max_x = min(K, n)
    if k > max_x:
        return 0.0
    denom = math.comb(N, n)
    if denom == 0:
        return 1.0
    num = sum(math.comb(K, x) * math.comb(N - K, n - x) for x in range(k, max_x + 1))
    return min(1.0, num / denom)


def shannon_entropy(counts: collections.Counter) -> float:
    total = sum(counts.values())
    if total == 0:
        return 0.0
    return -sum((c / total) * math.log2(c / total) for c in counts.values() if c > 0)


def conditional_bigram_entropy(sequences: list[list[str]]) -> tuple[float, float, int]:
    """Returns (H1_unigram, H2_conditional, total_bigrams)."""
    unigrams = collections.Counter()
    bigrams = collections.Counter()
    prefix_counts = collections.Counter()
    for seq in sequences:
        unigrams.update(seq)
        for a, b in zip(seq, seq[1:]):
            bigrams[(a, b)] += 1
            prefix_counts[a] += 1
    h1 = shannon_entropy(unigrams)
    n_bi = sum(bigrams.values())
    if n_bi == 0:
        return h1, h1, 0
    h2 = 0.0
    for (a, b), c in bigrams.items():
        p_ab = c / n_bi
        p_b_given_a = c / prefix_counts[a]
        h2 -= p_ab * math.log2(p_b_given_a)
    return h1, h2, n_bi


def jsd(counts_a: collections.Counter, counts_b: collections.Counter) -> float:
    """Jensen-Shannon Divergence in [0, 1] (base-2 log)."""
    tot_a = sum(counts_a.values())
    tot_b = sum(counts_b.values())
    if tot_a == 0 or tot_b == 0:
        return 1.0
    vocab = set(counts_a) | set(counts_b)
    div = 0.0
    for tok in vocab:
        pa = counts_a[tok] / tot_a
        pb = counts_b[tok] / tot_b
        m = 0.5 * (pa + pb)
        if pa > 0:
            div += 0.5 * pa * math.log2(pa / m)
        if pb > 0:
            div += 0.5 * pb * math.log2(pb / m)
    return max(0.0, min(1.0, div))


# ---------------------------------------------------------------------------
# Subcommand 1: CIPHER FEASIBILITY & SHANNON UNICITY (M14)
# ---------------------------------------------------------------------------

def pattern_signature(tokens: list[str]) -> tuple[int, ...]:
    seen = {}
    out = []
    for t in tokens:
        if t not in seen:
            seen[t] = len(seen)
        out.append(seen[t])
    return tuple(out)


def is_homophonic_compatible(cipher_tokens: list[str], plaintext: str) -> bool:
    """Each ciphertext symbol must map to a single consistent plaintext letter (homophonic allowed)."""
    if len(cipher_tokens) != len(plaintext):
        return False
    c2p = {}
    for c, p in zip(cipher_tokens, plaintext):
        if c in c2p and c2p[c] != p:
            return False
        c2p[c] = p
    return True


def is_bijective_compatible(cipher_tokens: list[str], plaintext: str) -> bool:
    if len(cipher_tokens) != len(plaintext):
        return False
    c2p, p2c = {}, {}
    for c, p in zip(cipher_tokens, plaintext):
        if c in c2p and c2p[c] != p:
            return False
        if p in p2c and p2c[p] != c:
            return False
        c2p[c] = p
        p2c[p] = c
    return True


def enumerate_short_cipher_matches(
    tokens: list[str],
    wordlist_path: Path | None,
    max_hits: int = 120,
) -> dict:
    n = len(tokens)
    if n > 25:
        return {"ran": False, "reason": f"Length {n} > 25; skip brute 1-2 word enumeration."}
    if wordlist_path is None or not wordlist_path.exists():
        return {"ran": False, "reason": "No clean OS wordlist found (provide --wordlist)."}

    by_len: dict[int, list[str]] = collections.defaultdict(list)
    _eng_dir = str(Path(__file__).resolve().parent)
    if _eng_dir not in sys.path:
        sys.path.insert(0, _eng_dir)
    from _wordlist import iter_wordlist
    for w in iter_wordlist(wordlist_path):
        if w.isalpha() and w.isascii() and w.islower() and 2 <= len(w) <= n:
            by_len[len(w)].append(w.upper())
    for k in by_len:
        by_len[k] = sorted(set(by_len[k]))

    # 1-word matches
    one_word_bijective = []
    one_word_homophonic = []
    for w in by_len.get(n, []):
        if is_homophonic_compatible(tokens, w):
            one_word_homophonic.append(w)
            if is_bijective_compatible(tokens, w):
                one_word_bijective.append(w)

    # 2-word split matches (cap cleanly for fast deterministic execution)
    two_word_homophonic = []
    two_word_bijective = []
    for split in range(3, n - 2):
        left_toks = tokens[:split]
        right_toks = tokens[split:]
        # Filter left words first
        valid_left = [w for w in by_len.get(split, []) if is_homophonic_compatible(left_toks, w)]
        valid_right = [w for w in by_len.get(n - split, []) if is_homophonic_compatible(right_toks, w)]
        if not valid_left or not valid_right:
            continue
        # Index right words by shared-token constraint signature if any
        shared_positions = []
        left_index = {}
        for i, t in enumerate(left_toks):
            left_index.setdefault(t, i)
        for j, t in enumerate(right_toks):
            if t in left_index:
                shared_positions.append((left_index[t], j))

        right_buckets = collections.defaultdict(list)
        for rw in valid_right:
            key = tuple(rw[j] for _, j in shared_positions)
            right_buckets[key].append(rw)

        for lw in valid_left:
            key = tuple(lw[i] for i, _ in shared_positions)
            cands = right_buckets.get(key)
            if not cands:
                continue
            for rw in cands:
                combined = lw + rw
                phrase = f"{lw} {rw}"
                if len(two_word_homophonic) < max_hits:
                    two_word_homophonic.append(phrase)
                if is_bijective_compatible(tokens, combined) and len(two_word_bijective) < max_hits:
                    two_word_bijective.append(phrase)
            if len(two_word_homophonic) >= max_hits and len(two_word_bijective) >= max_hits:
                break
        if len(two_word_homophonic) >= max_hits and len(two_word_bijective) >= max_hits:
            break

    return {
        "ran": True,
        "wordlist": str(wordlist_path),
        "one_word_bijective_count": len(one_word_bijective),
        "one_word_homophonic_count": len(one_word_homophonic),
        "two_word_bijective_count_capped": len(two_word_bijective),
        "two_word_homophonic_count_capped": len(two_word_homophonic),
        "sample_bijective_solutions": (one_word_bijective + two_word_bijective)[:10],
        "sample_homophonic_solutions": (one_word_homophonic + two_word_homophonic)[:10],
    }


def run_cipher_gate(args) -> dict:
    raw = args.text if args.text else Path(args.input).read_text(encoding="utf-8")
    if args.token_mode == "space":
        tokens = [t for t in raw.strip().split() if t]
    else:
        tokens = [ch for ch in raw.strip() if not ch.isspace()]

    n = len(tokens)
    counts = collections.Counter(tokens)
    v = len(counts)
    if n < 2:
        return {"error": "Need at least 2 ciphertext tokens."}

    # Friedman Index of Coincidence
    ic = sum(c * (c - 1) for c in counts.values()) / (n * (n - 1))
    # Uniformity Chi-Square vs flat random over observed alphabet (or 26 if standard letters)
    alpha_size = max(v, args.alphabet_size)
    expected = n / alpha_size
    chi2_unif = sum(((counts.get(sym, 0) - expected) ** 2) / expected for sym in counts)
    # Include zero-count symbols in alphabet
    missing = alpha_size - v
    if missing > 0:
        chi2_unif += missing * ((0.0 - expected) ** 2) / expected
    p_unif = chi2_sf_approx(chi2_unif, max(1, alpha_size - 1))

    # Shannon Unicity U = H(K) / D
    d = args.redundancy
    if args.cipher_model == "monoalphabetic":
        hk = math.lgamma(alpha_size + 1) / math.log(2)
    elif args.cipher_model == "vigenere":
        hk = args.key_length * math.log2(alpha_size)
    elif args.cipher_model == "homophonic":
        # Rough upper key entropy: each symbol maps to 1 of 26 plaintext letters
        hk = v * math.log2(26)
    else:
        hk = n * math.log2(alpha_size)  # OTP

    unicity_distance = hk / d if d > 0 else float("inf")
    unicity_margin = n / unicity_distance if unicity_distance > 0 else 0.0

    # Multi-solution enumeration on short ciphers (M14)
    _eng_dir = str(Path(__file__).resolve().parent)
    if _eng_dir not in sys.path:
        sys.path.insert(0, _eng_dir)
    from _wordlist import resolve_wordlist
    wl = resolve_wordlist(args.wordlist)
    multi_enum = enumerate_short_cipher_matches(tokens, wl, max_hits=120)

    # Heuristic cipher cluster triage & hard gate verdict
    if args.cipher_model == "otp" or (n >= 50 and ic < 0.042 and p_unif > 0.25 and v <= 26):
        cluster_hint = "OTP_OR_STRONG_POLY_OR_CODEBOOK"
    elif ic >= 0.058 and v <= 28:
        cluster_hint = "MONOALPHABETIC_OR_TRANSPOSITION"
    elif v > 28:
        cluster_hint = "HOMOPHONIC_OR_NOMENCLATOR_OR_SYLLABARY"
    else:
        cluster_hint = "POLYALPHABETIC_OR_HOMOPHONIC_OR_SHORT_AMBIGUOUS"

    competing_found = (
        multi_enum.get("two_word_homophonic_count_capped", 0)
        + multi_enum.get("one_word_homophonic_count", 0)
    )
    if unicity_margin < 1.0 or competing_found >= 5:
        verdict = "STOP_BELOW_UNICITY"
        rationale = (
            f"Length N={n} is below unicity distance U={unicity_distance:.1f} (margin={unicity_margin:.2f}x) "
            f"or admits {competing_found}+ valid competing English decodings. Do NOT claim a unique decryption."
        )
    elif cluster_hint == "OTP_OR_STRONG_POLY_OR_CODEBOOK":
        verdict = "CAUTION_FLAT_RANDOM_LIKE_OTP"
        rationale = f"IC={ic:.4f} and uniformity Chi2 p={p_unif:.3f} are statistically indistinguishable from random/OTP."
    else:
        verdict = "PROCEED_TO_CALIBRATED_SOLVER"
        rationale = (
            f"Length N={n} clears unicity U={unicity_distance:.1f} ({unicity_margin:.2f}x margin). "
            "Proceed to algebraic elimination (M11) and calibrated C++20/Python solver with matched positive control (M10)."
        )

    return {
        "gate_mode": "cipher",
        "verdict": verdict,
        "rationale": rationale,
        "cipher_model": args.cipher_model,
        "cipher_cluster_hint": cluster_hint,
        "metrics": {
            "length_N": n,
            "unique_symbols_V": v,
            "alphabet_size_assumed": alpha_size,
            "friedman_ic": round(ic, 5),
            "unigram_entropy_bits": round(shannon_entropy(counts), 4),
            "uniformity_chi2": round(chi2_unif, 3),
            "uniformity_p_value": round(p_unif, 6),
            "key_entropy_bits": round(hk, 2),
            "language_redundancy_bits": d,
            "shannon_unicity_distance": round(unicity_distance, 2),
            "unicity_margin_ratio": round(unicity_margin, 3),
        },
        "multi_solution_enumeration": multi_enum,
    }


# ---------------------------------------------------------------------------
# Subcommand 2: SCRIPT MULTI-METRIC SCORECARD (M06, M07, arXiv:2604.17828)
# ---------------------------------------------------------------------------

def load_sequences(path: Path, sep: str | None) -> list[list[str]]:
    seqs = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        toks = [t for t in (line.split(sep) if sep else line.split()) if t]
        if toks:
            seqs.append(toks)
    return seqs


def compute_zipf_slope(counts: collections.Counter) -> float:
    freqs = sorted(counts.values(), reverse=True)
    if len(freqs) < 3:
        return 0.0
    xs = [math.log(i + 1) for i in range(len(freqs))]
    ys = [math.log(f) for f in freqs]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    return (num / den) if den > 0 else 0.0


def allograph_merge_hapax_test(sequences: list[list[str]], max_merges: int = 20) -> dict:
    """
    Tests whether hapax legomena rate collapses when distributionally similar sign pairs
    are merged (arXiv:2604.17828 allograph-merge stress test).
    """
    counts = collections.Counter()
    ctx: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for seq in sequences:
        counts.update(seq)
        padded = ["<BOS>"] + seq + ["<EOS>"]
        for i in range(1, len(padded) - 1):
            tok = padded[i]
            ctx[tok][("L", padded[i - 1])] += 1
            ctx[tok][("R", padded[i + 1])] += 1

    vocab = list(counts.keys())
    if len(vocab) < 4:
        return {"base_hapax_rate": 0.0, "post_merge_hapax_rate": 0.0, "merges_applied": 0}

    base_hapax = sum(1 for c in counts.values() if c == 1) / len(vocab)

    # Precompute context norms for top 150 signs (bounded compute for huge corpora)
    cand_vocab = [t for t, _ in counts.most_common(150)]
    norms = {}
    for t in cand_vocab:
        norms[t] = math.sqrt(sum(v * v for v in ctx[t].values())) or 1.0

    # Score candidate pairs by distributional cosine similarity
    pairs = []
    for i in range(len(cand_vocab)):
        a = cand_vocab[i]
        ca = ctx[a]
        na = norms[a]
        for j in range(i + 1, len(cand_vocab)):
            b = cand_vocab[j]
            cb = ctx[b]
            dot = sum(val * cb[k] for k, val in ca.items() if k in cb)
            if dot > 0:
                sim = dot / (na * norms[b])
                pairs.append((sim, a, b))
    pairs.sort(reverse=True)

    # Apply greedy union-find merges
    parent = {t: t for t in vocab}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    merges_done = 0
    for sim, a, b in pairs:
        if merges_done >= max_merges or sim < 0.25:
            break
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
            merges_done += 1

    merged_counts = collections.Counter()
    for t, c in counts.items():
        merged_counts[find(t)] += c
    post_hapax = sum(1 for c in merged_counts.values() if c == 1) / len(merged_counts)

    return {
        "base_vocab": len(vocab),
        "base_hapax_rate": round(base_hapax, 4),
        "merges_applied": merges_done,
        "post_merge_vocab": len(merged_counts),
        "post_merge_hapax_rate": round(post_hapax, 4),
    }


def positional_rigidity_cramers_v(sequences: list[list[str]]) -> dict:
    """
    Computes 3-slot positional contingency table (Initial / Medial / Final) over sequences of length >= 2,
    Cramer's V rigidity, and top position-locked signs with exact hypergeometric p-values (M07).
    """
    slot_counts: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0, 0])
    slot_totals = [0, 0, 0]
    for seq in sequences:
        L = len(seq)
        if L < 2:
            continue
        for i, tok in enumerate(seq):
            slot = 0 if i == 0 else (2 if i == L - 1 else 1)
            slot_counts[tok][slot] += 1
            slot_totals[slot] += 1

    grand_total = sum(slot_totals)
    if grand_total == 0 or len(slot_counts) < 2:
        return {"cramers_v": 0.0, "chi2": 0.0, "p_value": 1.0, "top_locked_signs": []}

    active_slots = [s for s in range(3) if slot_totals[s] > 0]
    chi2 = 0.0
    for tok, sc in slot_counts.items():
        row_tot = sum(sc)
        for s in active_slots:
            exp = row_tot * slot_totals[s] / grand_total
            if exp > 0:
                chi2 += ((sc[s] - exp) ** 2) / exp

    df = (len(slot_counts) - 1) * (len(active_slots) - 1)
    r_cnt, c_cnt = len(slot_counts), len(active_slots)
    k_min = min(r_cnt - 1, c_cnt - 1)
    cramers_v = math.sqrt(chi2 / (grand_total * k_min)) if k_min > 0 else 0.0
    # Bergsma (2013) finite-sample bias-corrected Cramer's V (essential on sparse sign tables!)
    phi2 = chi2 / grand_total
    phi2_corr = max(0.0, phi2 - ((r_cnt - 1) * (c_cnt - 1)) / max(1, grand_total - 1))
    r_corr = r_cnt - ((r_cnt - 1) ** 2) / max(1, grand_total - 1)
    c_corr = c_cnt - ((c_cnt - 1) ** 2) / max(1, grand_total - 1)
    denom_corr = min(r_corr - 1.0, c_corr - 1.0)
    cramers_v_corr = math.sqrt(phi2_corr / denom_corr) if denom_corr > 1e-9 else 0.0
    p_val = chi2_sf_approx(chi2, df)

    # Top position-locked signs (min freq >= 4)
    slot_names = ["INITIAL", "MEDIAL", "FINAL"]
    locks = []
    for tok, sc in slot_counts.items():
        tot = sum(sc)
        if tot < 4:
            continue
        best_s = max(range(3), key=lambda s: sc[s] / tot)
        frac = sc[best_s] / tot
        if frac >= 0.65:
            p_hyp = hypergeom_sf(sc[best_s], grand_total, slot_totals[best_s], tot)
            locks.append({
                "sign": tok,
                "dominant_slot": slot_names[best_s],
                "count_in_slot": sc[best_s],
                "total_count": tot,
                "slot_fraction": round(frac, 4),
                "hypergeometric_p": p_hyp,
            })
    locks.sort(key=lambda x: (x["hypergeometric_p"], -x["total_count"]))

    return {
        "evaluated_tokens": grand_total,
        "slot_totals": {"INITIAL": slot_totals[0], "MEDIAL": slot_totals[1], "FINAL": slot_totals[2]},
        "chi2": round(chi2, 3),
        "df": df,
        "p_value": p_val,
        "cramers_v": round(cramers_v, 4),
        "cramers_v_bias_corrected": round(cramers_v_corr, 4),
        "top_locked_signs": locks[:12],
    }


def run_script_gate(args) -> dict:
    raw_seqs = load_sequences(Path(args.input), args.sep)
    if not raw_seqs:
        return {"error": "No sequences loaded from input."}

    # 1. Exact deduplication (mandatory per arXiv:2604.17828 & M15)
    seen = set()
    dedup_seqs = []
    for seq in raw_seqs:
        key = tuple(seq)
        if key not in seen:
            seen.add(key)
            dedup_seqs.append(seq)
    dup_count = len(raw_seqs) - len(dedup_seqs)
    dup_rate = dup_count / len(raw_seqs)

    total_tokens = sum(len(s) for s in dedup_seqs)
    unigrams = collections.Counter(t for s in dedup_seqs for t in s)
    vocab_size = len(unigrams)

    # 2. Rao Conditional Bigram Entropy vs. within-inscription permutation null (M06)
    h1, h2, n_bi = conditional_bigram_entropy(dedup_seqs)
    rng = random.Random(args.seed)
    null_h2_vals = []
    for _ in range(args.draws):
        shuf_seqs = []
        for s in dedup_seqs:
            sc = list(s)
            rng.shuffle(sc)
            shuf_seqs.append(sc)
        _, shuf_h2, _ = conditional_bigram_entropy(shuf_seqs)
        null_h2_vals.append(shuf_h2)

    null_mean = sum(null_h2_vals) / len(null_h2_vals)
    null_std = math.sqrt(sum((v - null_mean) ** 2 for v in null_h2_vals) / max(1, len(null_h2_vals) - 1))
    drop_vs_null_pct = ((null_mean - h2) / null_mean * 100.0) if null_mean > 0 else 0.0
    z_score = ((null_mean - h2) / null_std) if null_std > 1e-9 else 0.0
    emp_p = (sum(1 for v in null_h2_vals if v <= h2) + 1) / (len(null_h2_vals) + 1)

    # 3. Stock-phrase recurrence (lengths 3..6) on deduplicated corpus
    stock_phrases = {}
    for k in (3, 4, 5, 6):
        ng = collections.Counter()
        for s in dedup_seqs:
            for i in range(len(s) - k + 1):
                ng[tuple(s[i : i + k])] += 1
        repeated = sum(1 for c in ng.values() if c >= 2)
        stock_phrases[f"{k}-gram"] = {
            "unique": len(ng),
            "repeated_types": repeated,
            "top": [" ".join(p) + f" (x{c})" for p, c in ng.most_common(3) if c >= 2],
        }

    # 4. Zipf slope, Hapax + Allograph merge test, Cramer's V positional rigidity
    zipf_slope = compute_zipf_slope(unigrams)
    allograph = allograph_merge_hapax_test(dedup_seqs, max_merges=args.allograph_merges)
    positional = positional_rigidity_cramers_v(dedup_seqs)

    # 5. Hard STOP/PROCEED Verdict anchored to empirical 45-script atlas (Vinca control = 0.58%)
    gelb = args.gelb_type
    if total_tokens < 150:
        verdict = "STOP_BELOW_STATISTICAL_DEPTH"
        rationale = f"Deduplicated corpus has only {total_tokens} tokens (<150 floor). Statistical decipherment is underdetermined."
    elif drop_vs_null_pct < 2.0 and (positional["cramers_v_bias_corrected"] < 0.15 or positional["p_value"] > 0.05):
        verdict = "STOP_NON_LINGUISTIC_SIGNAL"
        rationale = (
            f"Entropy drop vs permutation null is only {drop_vs_null_pct:.2f}% (near Vinca non-linguistic control 0.58%) "
            f"with no significant positional rigidity (bias-corrected Cramer's V={positional['cramers_v_bias_corrected']:.3f}, "
            f"p={positional['p_value']:.4f}). Likely decorative or non-syntactic marks."
        )
    elif gelb in ("II", "III"):
        verdict = "PROCEED_STRUCTURAL_AND_ACCOUNTING_ONLY"
        rationale = (
            f"Genuine sequential/positional structure detected (drop={drop_vs_null_pct:.2f}%, p={emp_p:.4f}, "
            f"Cramer's V={positional['cramers_v']:.3f}), but Gelb Type {gelb} lacks bilingual/family anchors. "
            "Permit structural/accounting/calendar decoding ONLY — strictly ZERO fabricated phonetic translations."
        )
    else:
        verdict = "PROCEED_KNOWN_OR_PARTIAL_DECIPHERMENT"
        rationale = (
            f"Strong linguistic structure (drop={drop_vs_null_pct:.2f}%, p={emp_p:.4f}) under Gelb Type {gelb}. "
            "Proceed to deterministic lexicon + lemma-rarity-gated decipherment."
        )

    return {
        "gate_mode": "script",
        "gelb_type": gelb,
        "verdict": verdict,
        "rationale": rationale,
        "seed": args.seed,
        "permutation_draws": args.draws,
        "corpus_summary": {
            "raw_inscriptions": len(raw_seqs),
            "deduplicated_inscriptions": len(dedup_seqs),
            "exact_duplicates_removed": dup_count,
            "duplicate_rate": round(dup_rate, 4),
            "dedup_tokens": total_tokens,
            "dedup_vocab": vocab_size,
            "mean_length": round(total_tokens / len(dedup_seqs), 2),
        },
        "entropy_vs_null": {
            "H1_unigram_bits": round(h1, 4),
            "H2_conditional_bits": round(h2, 4),
            "H_null_mean_bits": round(null_mean, 4),
            "H_null_std_bits": round(null_std, 4),
            "drop_vs_null_pct": round(drop_vs_null_pct, 3),
            "z_score": round(z_score, 3),
            "empirical_p_value": round(emp_p, 5),
            "reference_vinca_nonlinguistic_drop_pct": 0.58,
            "reference_45script_linguistic_range_pct": [5.5, 67.3],
        },
        "zipf_slope": round(zipf_slope, 4),
        "stock_phrases": stock_phrases,
        "allograph_hapax_stress_test": allograph,
        "positional_rigidity": positional,
    }


# ---------------------------------------------------------------------------
# Subcommand 3: CROSS-MODAL MUTUAL INFORMATION & JSD (M08, M09)
# ---------------------------------------------------------------------------

def run_cross_modal(args) -> dict:
    """Input JSON mapping group_name -> list of token strings (or list of lists of tokens)."""
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    groups: dict[str, list[str]] = {}
    for g, items in data.items():
        flat = []
        for it in items:
            if isinstance(it, list):
                flat.extend(str(x) for x in it)
            else:
                flat.extend(str(it).split())
        if flat:
            groups[g] = flat

    if len(groups) < 2:
        return {"error": "Need at least 2 groups for cross-modal MI & JSD."}

    # Mutual Information I(Token; Group)
    def calc_mi(g_map: dict[str, list[str]]) -> float:
        n_tot = sum(len(v) for v in g_map.values())
        tok_tot = collections.Counter()
        for v in g_map.values():
            tok_tot.update(v)
        mi = 0.0
        for g, toks in g_map.items():
            pg = len(toks) / n_tot
            c_g = collections.Counter(toks)
            for t, c in c_g.items():
                p_tg = c / n_tot
                pt = tok_tot[t] / n_tot
                mi += p_tg * math.log2(p_tg / (pt * pg))
        return mi

    obs_mi = calc_mi(groups)
    # Shuffled-group permutation null preserving exact group sizes
    all_toks = [t for v in groups.values() for t in v]
    sizes = [(g, len(v)) for g, v in groups.items()]
    rng = random.Random(args.seed)
    null_mis = []
    for _ in range(args.draws):
        rng.shuffle(all_toks)
        shuf_map = {}
        pos = 0
        for g, sz in sizes:
            shuf_map[g] = all_toks[pos : pos + sz]
            pos += sz
        null_mis.append(calc_mi(shuf_map))

    null_mean = sum(null_mis) / len(null_mis)
    mi_above_null = obs_mi - null_mean
    emp_p = (sum(1 for v in null_mis if v >= obs_mi) + 1) / (len(null_mis) + 1)

    # Pairwise raw-token JSD vs type-deduplicated JSD (M09)
    g_names = sorted(groups.keys())
    raw_counters = {g: collections.Counter(groups[g]) for g in g_names}
    type_counters = {g: collections.Counter(set(groups[g])) for g in g_names}
    pairwise = []
    for i in range(len(g_names)):
        for j in range(i + 1, len(g_names)):
            ga, gb = g_names[i], g_names[j]
            pairwise.append({
                "group_a": ga,
                "group_b": gb,
                "raw_token_jsd": round(jsd(raw_counters[ga], raw_counters[gb]), 4),
                "dedup_type_jsd": round(jsd(type_counters[ga], type_counters[gb]), 4),
            })

    return {
        "gate_mode": "cross-modal",
        "seed": args.seed,
        "permutation_draws": args.draws,
        "observed_mi_bits": round(obs_mi, 4),
        "shuffled_null_mi_bits": round(null_mean, 4),
        "mi_excess_above_null_bits": round(mi_above_null, 4),
        "empirical_p_value": round(emp_p, 5),
        "semantic_coupling_detected": mi_above_null > 0.05 and emp_p < 0.05,
        "pairwise_jsd": pairwise,
    }


def main():
    ap = argparse.ArgumentParser(description="Pre-decipherment mathematical feasibility gate.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_c = sub.add_parser("cipher", help="Shannon Unicity, IC, OTP Chi2, and short-cipher multi-solution firewall.")
    p_c.add_argument("--text", default=None, help="Inline ciphertext string.")
    p_c.add_argument("--input", default=None, help="File path containing ciphertext.")
    p_c.add_argument("--token-mode", choices=["char", "space"], default="char", help="Tokenize by char or whitespace.")
    p_c.add_argument("--cipher-model", choices=["monoalphabetic", "homophonic", "vigenere", "otp"], default="monoalphabetic")
    p_c.add_argument("--key-length", type=int, default=8, help="Assumed Vigenere key length if cipher-model=vigenere.")
    p_c.add_argument("--alphabet-size", type=int, default=26, help="Plaintext/ciphertext alphabet size.")
    p_c.add_argument("--redundancy", type=float, default=3.25, help="Language redundancy D in bits/char (English ~3.25).")
    p_c.add_argument("--wordlist", default=None, help="Optional clean dictionary path (.txt or .txt.gz); defaults to bundled ENABLE1 wordlist.")

    p_s = sub.add_parser("script", help="Multi-metric script scorecard (dedup, permutation-null entropy, Cramer's V, allograph hapax).")
    p_s.add_argument("--input", required=True, help="Line-delimited inscription file (one inscription per line, space-separated signs).")
    p_s.add_argument("--sep", default=None, help="Optional token separator (default: whitespace).")
    p_s.add_argument("--gelb-type", choices=["0", "I", "II", "III"], default="III", help="Gelb & Whiting classification.")
    p_s.add_argument("--draws", type=int, default=200, help="Within-inscription permutation null draws (use 1000 for publication).")
    p_s.add_argument("--allograph-merges", type=int, default=20, help="Max top-similar sign pairs to merge in hapax stress test.")
    p_s.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed.")

    p_m = sub.add_parser("cross-modal", help="Cross-modal Mutual Information (M08) + raw/dedup JSD (M09).")
    p_m.add_argument("--input", required=True, help="JSON file mapping group/section/site name -> token lists.")
    p_m.add_argument("--draws", type=int, default=100, help="Shuffled-group permutation null draws.")
    p_m.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed.")

    args = ap.parse_args()
    if args.cmd == "cipher":
        if not args.text and not args.input:
            ap.error("Provide either --text or --input for cipher mode.")
        out = run_cipher_gate(args)
    elif args.cmd == "script":
        out = run_script_gate(args)
    else:
        out = run_cross_modal(args)

    print(json.dumps(out, ensure_ascii=False, indent=2))
    if "error" in out:
        sys.exit(2)


if __name__ == "__main__":
    main()
