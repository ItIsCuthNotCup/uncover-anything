#!/usr/bin/env python3
"""
cipher_diagnostics_and_solver.py — Deterministic Cryptanalysis Toolkit:
  - `algebraic-crib` (M11): Exact algebraic elimination of periodic Vig/Beau/VarBeau,
                            Enigma self-encryption, and 2x2 Hill mod 26 from cribs.
  - `geometry-anomalies` (M12 + Z340): 2D grid column/row exact hypergeometric rare-symbol
                            test (D'Agapeyeff Col 14), orientation-Markov 180-deg test (Dorabella),
                            cross-key alphabetical run test (Beale #1/#2), and Z340 (dr,dc) route scan.
  - `initialism-bayes` (M13): Cross-entropy, JSD, and Bayes Factor for English Word-Initials
                            vs Running Text vs Uniform (with log2(26) sanity guard!).
  - `calibrated-solve` (M10): Mandatory 3-way calibrated monoalphabetic solver that MUST crack
                            a length-matched synthetic positive control blind AND score a shuffled
                            null before evaluating the real target (logged --seed).

Zero mandatory external dependencies (pure Python 3.10+ stdlib; optional g++ C++20 cpp_cryptosolver).
"""

import argparse
import collections
import json
import math
import random
import re
import sys
from pathlib import Path


# Standard English letter distributions (source: Peter Norvig / Brown corpus)
EN_RUNNING = {
    "E": 0.1249, "T": 0.0928, "A": 0.0804, "O": 0.0764, "I": 0.0757, "N": 0.0723,
    "S": 0.0651, "R": 0.0628, "H": 0.0505, "L": 0.0407, "D": 0.0382, "C": 0.0334,
    "U": 0.0273, "M": 0.0251, "F": 0.0240, "P": 0.0214, "G": 0.0187, "W": 0.0168,
    "Y": 0.0166, "B": 0.0148, "V": 0.0105, "K": 0.0054, "X": 0.0023, "J": 0.0016,
    "Q": 0.0012, "Z": 0.0009,
}

# English word-initial letter distribution (running prose word starts, Peter Norvig)
EN_WORD_INITIAL = {
    "T": 0.1598, "A": 0.1168, "O": 0.0763, "S": 0.0669, "I": 0.0729, "W": 0.0675,
    "H": 0.0506, "C": 0.0443, "B": 0.0443, "M": 0.0383, "P": 0.0369, "F": 0.0378,
    "D": 0.0317, "R": 0.0283, "L": 0.0242, "E": 0.0281, "N": 0.0228, "G": 0.0164,
    "U": 0.0118, "V": 0.0082, "Y": 0.0076, "J": 0.0051, "K": 0.0046, "Q": 0.0022,
    "Z": 0.0004, "X": 0.0003,
}

# Compact high-signal English bigram log-probabilities for zero-dependency calibrated solver
COMMON_BIGRAMS = (
    "TH HE IN ER AN RE ON AT EN ND TI ES OR TE OF ED IS IT AL AR ST TO NT NG SE HA AS OU IO LE "
    "VE CO ME DE HI RI RO IC NE EA RA CE LI CH LL BE MA SI OM UR CA EL TA LA NS DI FO HO PE EC "
    "PR NO CT US AC OT IL TR LY NC ET UT SS SO RS UN LO WA GE IE WH EE WI EM AD OL RT PO WE NA "
    "UL NI TS MO OW PA IM MI AI SH IR SU ID OS IV IA AM FI CI VI PL IG TU EV LD RY MP FE BL AB "
    "GH TY OP WO SA AY EX KE FR OO AV AG IF UK UG"
).split()


def hypergeom_sf(k: int, N: int, K: int, n: int) -> float:
    if k <= 0:
        return 1.0
    max_x = min(K, n)
    if k > max_x:
        return 0.0
    denom = math.comb(N, n)
    if denom == 0:
        return 1.0
    return min(1.0, sum(math.comb(K, x) * math.comb(N - K, n - x) for x in range(k, max_x + 1)) / denom)


# ---------------------------------------------------------------------------
# Subcommand 1: EXACT ALGEBRAIC CRIB ELIMINATION (M11)
# ---------------------------------------------------------------------------

def run_algebraic_crib(args) -> dict:
    ct = re.sub(r"[^A-Z]", "", args.ciphertext.upper())
    cribs: list[tuple[int, str]] = []
    for part in args.cribs.split(","):
        part = part.strip()
        if not part:
            continue
        pos_s, word = part.split(":")
        p0 = int(pos_s)
        for off, ch in enumerate(word.strip().upper()):
            if ch.isalpha():
                cribs.append((p0 + off, ch))

    if not cribs:
        return {"error": "No valid cribs parsed. Use format '21:EASTNORTHEAST,63:BERLINCLOCK'."}

    # Check Enigma self-encryption impossibility (C[i] == P[i])
    self_enc = [pos for pos, ch in cribs if pos < len(ct) and ct[pos] == ch]

    # Periodic Vig, Beaufort, Variant Beaufort elimination across p = 1..max_period
    families = {
        "vigenere": lambda c, p: (c - p) % 26,
        "beaufort": lambda c, p: (c + p) % 26,
        "variant_beaufort": lambda c, p: (p - c) % 26,
    }
    surviving = {}
    for fname, fn in families.items():
        ok_periods = []
        for period in range(1, args.max_period + 1):
            slots = {}
            conflict = False
            for pos, pch in cribs:
                if pos >= len(ct):
                    continue
                kval = fn(ord(ct[pos]) - 65, ord(pch) - 65)
                slot = pos % period
                if slot in slots and slots[slot] != kval:
                    conflict = True
                    break
                slots[slot] = kval
            if not conflict:
                ok_periods.append(period)
        surviving[fname] = ok_periods

    # Exact 2x2 Hill cipher mod 26 impossibility check across even-aligned crib bigrams
    even_pairs = []
    crib_map = dict(cribs)
    for pos in sorted(crib_map):
        if pos % 2 == 0 and (pos + 1) in crib_map and (pos + 1) < len(ct):
            pvec = (ord(crib_map[pos]) - 65, ord(crib_map[pos + 1]) - 65)
            cvec = (ord(ct[pos]) - 65, ord(ct[pos + 1]) - 65)
            even_pairs.append((pvec, cvec))

    hill_2x2_possible = None
    if len(even_pairs) >= 2:
        hill_2x2_possible = False
        # Try finding any invertible 2x2 matrix A mod 26 matching ALL even crib pairs
        # Search using pairs of crib equations whose P matrix is invertible mod 26
        found_inv_pair = False
        for i in range(len(even_pairs)):
            for j in range(i + 1, len(even_pairs)):
                (p00, p10), (c00, c10) = even_pairs[i]
                (p01, p11), (c01, c11) = even_pairs[j]
                det = (p00 * p11 - p01 * p10) % 26
                if math.gcd(det, 26) != 1:
                    continue
                found_inv_pair = True
                inv_det = pow(det, -1, 26)
                # P^-1 = inv_det * [[p11, -p01], [-p10, p00]]
                ip00, ip01 = (inv_det * p11) % 26, (-inv_det * p01) % 26
                ip10, ip11 = (-inv_det * p10) % 26, (inv_det * p00) % 26
                # A = C * P^-1
                a00 = (c00 * ip00 + c01 * ip10) % 26
                a01 = (c00 * ip01 + c01 * ip11) % 26
                a10 = (c10 * ip00 + c11 * ip10) % 26
                a11 = (c10 * ip01 + c11 * ip11) % 26
                # Verify A against ALL even_pairs
                if all(
                    ((a00 * pv[0] + a01 * pv[1]) % 26 == cv[0])
                    and ((a10 * pv[0] + a11 * pv[1]) % 26 == cv[1])
                    for pv, cv in even_pairs
                ):
                    hill_2x2_possible = True
                    break
            if hill_2x2_possible:
                break
        if not found_inv_pair:
            hill_2x2_possible = "UNDETERMINED_NO_INVERTIBLE_CRIB_PAIR"

    return {
        "mode": "algebraic_crib_elimination",
        "ciphertext_len": len(ct),
        "crib_letter_count": len(cribs),
        "max_period_tested": args.max_period,
        "self_encryption_positions": self_enc,
        "standard_enigma_eliminated": len(self_enc) > 0,
        "surviving_periodic_families": surviving,
        "hill_2x2_mod26_possible": hill_2x2_possible,
    }


# ---------------------------------------------------------------------------
# Subcommand 2: GRID-GEOMETRY, ORIENTATION-MARKOV, CROSS-KEY & ROUTE SCAN (M12)
# ---------------------------------------------------------------------------

def run_geometry_anomalies(args) -> dict:
    raw = args.text if args.text else Path(args.input).read_text(encoding="utf-8")
    tokens = raw.strip().split() if args.token_mode == "space" else [c for c in raw.strip() if not c.isspace()]
    n = len(tokens)
    counts = collections.Counter(tokens)
    out = {"mode": "geometry_anomalies", "length_N": n, "unique_symbols": len(counts)}

    # 1. 2D Grid rare-symbol column/row concentration test (D'Agapeyeff Col 14 signature)
    cols = args.cols
    if cols is None:
        # Pick largest divisor <= sqrt(N) for near-square grid if exact divisor exists
        sq = int(math.isqrt(n))
        for d in range(sq, 1, -1):
            if n % d == 0:
                cols = n // d
                break
    if cols and cols >= 2 and n >= cols * 2:
        rows = math.ceil(n / cols)
        # Define rarest symbols = frequency <= rare_max (default 2, or bottom 15% of vocab)
        rare_syms = {s for s, c in counts.items() if c <= args.rare_max}
        total_rare_pos = sum(1 for t in tokens if t in rare_syms)
        best_col = None
        if total_rare_pos >= 3:
            for c_idx in range(cols):
                col_toks = [tokens[i] for i in range(c_idx, n, cols)]
                k_rare = sum(1 for t in col_toks if t in rare_syms)
                p_val = hypergeom_sf(k_rare, n, total_rare_pos, len(col_toks))
                cand = {
                    "column_1based": c_idx + 1,
                    "rare_in_col": k_rare,
                    "total_rare_positions": total_rare_pos,
                    "col_length": len(col_toks),
                    "exact_hypergeometric_p": p_val,
                }
                if best_col is None or p_val < best_col["exact_hypergeometric_p"]:
                    best_col = cand
        out["grid_2d_test"] = {
            "rows": rows,
            "cols": cols,
            "rare_symbol_max_freq": args.rare_max,
            "rare_symbol_types": len(rare_syms),
            "most_anomalous_column": best_col,
        }

    # 2. Optional Orientation-Markov opposite-angle test (e.g. 0..7 compass steps like Dorabella)
    if args.orientation_modulo and args.orientation_modulo >= 4:
        mod = args.orientation_modulo
        half = mod // 2
        angles = []
        for t in tokens:
            m = re.search(r"(\d+)", t)
            if m:
                angles.append(int(m.group(1)) % mod)
        if len(angles) >= 10:
            obs_opp = sum(1 for a, b in zip(angles, angles[1:]) if (b - a) % mod == half)
            rng = random.Random(args.seed)
            shuf_opp = 0
            for _ in range(args.mc_draws):
                cp = list(angles)
                rng.shuffle(cp)
                c_opp = sum(1 for a, b in zip(cp, cp[1:]) if (b - a) % mod == half)
                if c_opp >= obs_opp:
                    shuf_opp += 1
            p_mc = (shuf_opp + 1) / (args.mc_draws + 1)
            out["orientation_markov_test"] = {
                "modulo": mod,
                "opposite_step": half,
                "transitions": len(angles) - 1,
                "observed_opposite_jumps": obs_opp,
                "opposite_rate": round(obs_opp / (len(angles) - 1), 4),
                "expected_uniform_rate": round(1.0 / mod, 4),
                "mc_draws": args.mc_draws,
                "empirical_p_value": round(p_mc, 6),
            }

    # 3. Z340-style (dr, dc) transposition route bigram-repeat scan
    if cols and cols >= 4 and n >= 40:
        grid = [tokens[i : i + cols] for i in range(0, (n // cols) * cols, cols)]
        R, C = len(grid), cols
        route_scores = []
        for dr in range(1, min(4, R)):
            for dc in range(0, min(5, C)):
                seq = []
                r, c = 0, 0
                for _ in range(R * C):
                    seq.append(grid[r][c])
                    r = (r + dr) % R
                    c = (c + dc) % C
                bi = collections.Counter(zip(seq, seq[1:]))
                repeats = sum(v - 1 for v in bi.values() if v > 1)
                route_scores.append({"dr": dr, "dc": dc, "repeating_bigrams": repeats})
        route_scores.sort(key=lambda x: -x["repeating_bigrams"])
        out["transposition_route_scan_top5"] = route_scores[:5]

    return out


# ---------------------------------------------------------------------------
# Subcommand 3: CROSS-LANGUAGE INITIALISM BAYES FACTOR (M13)
# ---------------------------------------------------------------------------

def run_initialism_bayes(args) -> dict:
    s = re.sub(r"[^A-Z]", "", args.text.upper())
    n = len(s)
    if n < 5:
        return {"error": "Need at least 5 uppercase letters for initialism Bayes Factor."}

    models = {
        "english_word_initials": EN_WORD_INITIAL,
        "english_running_text": EN_RUNNING,
        "uniform_random_26": {chr(65 + i): 1.0 / 26.0 for i in range(26)},
    }

    scores = {}
    counts = collections.Counter(s)
    for mname, dist in models.items():
        # Exact per-character cross-entropy (NEVER double-weight by counts[ch]!)
        ll_bits = sum(math.log2(max(dist.get(ch, 1e-6), 1e-6)) for ch in s)
        xent = -ll_bits / n
        # JSD vs model
        div = 0.0
        for i in range(26):
            ch = chr(65 + i)
            p = counts.get(ch, 0) / n
            q = dist[ch]
            m = 0.5 * (p + q)
            if p > 0:
                div += 0.5 * p * math.log2(p / m)
            if q > 0:
                div += 0.5 * q * math.log2(q / m)
        scores[mname] = {
            "cross_entropy_bits_per_char": round(xent, 4),
            "total_log2_likelihood": round(ll_bits, 4),
            "jsd": round(div, 4),
        }

    # Built-in sanity guard (M13 bug prevention!)
    unif_xent = scores["uniform_random_26"]["cross_entropy_bits_per_char"]
    assert abs(unif_xent - math.log2(26)) < 1e-3, f"Sanity check failed: uniform xent {unif_xent} != log2(26)"

    bf_init_vs_run = 2.0 ** (
        scores["english_word_initials"]["total_log2_likelihood"]
        - scores["english_running_text"]["total_log2_likelihood"]
    )
    bf_init_vs_unif = 2.0 ** (
        scores["english_word_initials"]["total_log2_likelihood"]
        - scores["uniform_random_26"]["total_log2_likelihood"]
    )
    best_model = min(scores, key=lambda k: scores[k]["cross_entropy_bits_per_char"])

    return {
        "mode": "initialism_bayes_factor",
        "length_N": n,
        "sanity_check_uniform_xent_pass": True,
        "best_model": best_model,
        "bayes_factor_initials_over_running": round(bf_init_vs_run, 2),
        "bayes_factor_initials_over_uniform": round(bf_init_vs_unif, 2),
        "model_scores": scores,
    }


# ---------------------------------------------------------------------------
# Subcommand 4: CALIBRATED MONOALPHABETIC SOLVER + POSITIVE CONTROL + NULL (M10)
# ---------------------------------------------------------------------------

# Public-domain English prose for zero-dependency empirical bigram/trigram statistics
# (strictly disjoint from the Declaration-of-Independence positive control & Dickens test!)
_REF_ENGLISH_PROSE = (
    "FOURSCOREANDSEVENYEARSAGOOURFATHERSBROUGHTFORTHONTHISCONTINENTANEWNATIONCONCEIVEDINLIBERTY"
    "ANDDEDICATEDTOTHEPROPOSITIONTHATALLMENARECREATEDEQUALNOWWEAREENGAGEDINAGREATCIVILWAR"
    "TESTINGWHETHERTHATNATIONORANYNATIONSOCONCEIVEDANDSODEDICATEDCANLONGENDUREWEAREONAGREAT"
    "BATTLEFIELDOFTHATWARWEHAVECOMETODEDICATEAPORTIONOFTHATFIELDASAFINALRESTINGPLACEFORTHOSE"
    "WHOHEREGAVETHEIRLIVESTHATTHATNATIONMIGHTLIVEITISALTOGETHERFITTINGANDPROPERTHATWESHOULDDO"
    "THISBUTINALARGERSENSEWECANNOTDEDICATEWECANNOTCONSECRATEWECANNOTHALLOWTHISGROUNDTHEBRAVE"
    "MENLIVINGANDDEADWHOSTRUGGLEDHEREHAVECONSECRATEDITFARABOVEOURPOORPOWERTOADDORDETRACTTHE"
    "WORLDWILLLITTLENOTENORLONGREMEMBERWHATWESAYHEREBUTITCANNEVERFORGETWHATTHEYDIDHEREITIS"
    "FORUSTHELIVINGRATHERTOBEDEDICATEDHERETOTHEUNFINISHEDWORKWHICHTHEYWHOFOUGHTHEREHAVETHUS"
    "FARSOBLYADVANCEDITISRAHERFORUSTOBEHEREDEDICATEDTOTHEGREATTASKREMAININGBEFOREUSTHATFROM"
    "THESEHONOREDDEADWETAKEINCREASEDDEVOTIONTOTHATCAUSEFORWHICHTHEYGAVETHELASTFULLMEASUREOF"
    "DEVOTIONTHATWEHEREHIGHLYRESOLVETHATTHESEDEADSHALLNOTHAVEDIEDINVAINTHATTHISNATIONUNDERGOD"
    "SHALLHAVEANEWBIRTHOFFREEDOMANDTHATGOVERNMENTOFTHEPEOPLEBYTHEPEOPLEFORTHEPEOPLESHALLNOT"
    "PERISHFROMTHEEARTHAMONGTHENUMEROUSADVANTAGESPROMISEDBYAWELCONSTRUCTEDUNIONNONEDESERVESTO"
    "BEMOREACCURATELYDEVELOPEDTHANITSTENDENCYTOBREAKANDCONTROLTHEVIOLENCEOFFACTIONTHEFRIEND"
    "OFPOPULARGOVERNMENTSNEVERFINDSHIMSELFSOUCHALARMEDFORTHEIRCHARACTERANDFATEASWHENHE"
    "CONTEMPLATESTHEIRPROPENSITYTOTHISDANGEROUSVICEHEWILLNOTFAILTHEREFORETOSETADUEVALUEONANY"
    "PLANWHICHWITHOUTVIOLATINGTHEPRINCIPLESTOWHICHHEISATTACHEDPROVIDESAPROPERCUREFORIT"
    "BYAFACTIONIUNDERSTANDANUMBEROFCITIZENSWHETHERAMOUNTINGTOAMAJORITYORAMINORITYOFTHEWHOLE"
    "WHOAREUNITEDANDACTUATEDBYSOMECOMMONIMPULSEOFPASSIONOROFINTERESTADVERSEDOTOTHRIGHTSOF"
    "OTHERCITIZENSORTOTHEPERMANENTANDAGGREGATEINTERESTSOFTHECOMMUNITYTHEREARETWOMETHODSOF"
    "CURINGTHEMISCHIEFSOFFACTIONTHEONEBYREMOVINGITSCAUSESTHEOTHERBYCONTROLLINGITSEFFECTS"
    "THELATENTCAUSESOFFACTIONARETHUSSOWNINTHENATUREOFMANANDWESEEETHEMEVERYWHEREBROUGHTINTO"
    "DIFFERENTDEGREESOFACTIVITYACCORDINGTOTHEDIFFERENTCIRCUMSTANCESOFCIVILSOCIETY"
    "INTHEBEGINNINGTHEUNIVERSEWASCREATEDTHISHASMADEALOTOFPEOPLEVERYANGRYANDHASBEENWIDELY"
    "REGARDEDASABADMOVETHEROADNOTTAKENINTHEWOODSBRANCHEDINTOTWOPATHSANDTRAVELERSHADTOCHOOSE"
    "CAREFULLYBETWEENTHEHIGHMOUNTAINSANDTHEDEEPVALLEYSBELOWTHECLEARWINTERSKY"
)


def build_ngram_models() -> tuple[list[float], list[float], list[float]]:
    """Builds empirical English unigram (26), bigram (676), and trigram (17576) log-prob tables."""
    u1_cnt = [1.0] * 26
    b2_cnt = [0.5] * (26 * 26)
    t3_cnt = [0.05] * (26 * 26 * 26)

    # Weight running prose heavily for authentic cross-word transitions & function words
    nums = [ord(c) - 65 for c in _REF_ENGLISH_PROSE if "A" <= c <= "Z"]
    w_prose = 25.0
    for i, a in enumerate(nums):
        u1_cnt[a] += w_prose
        if i + 1 < len(nums):
            b2_cnt[a * 26 + nums[i + 1]] += w_prose
        if i + 2 < len(nums):
            t3_cnt[(a * 26 + nums[i + 1]) * 26 + nums[i + 2]] += w_prose

    # Augment smoothly with bundled/OS clean wordlist for broad vocabulary coverage
    _eng_dir = str(Path(__file__).resolve().parent)
    if _eng_dir not in sys.path:
        sys.path.insert(0, _eng_dir)
    from _wordlist import iter_wordlist, resolve_wordlist
    wl = resolve_wordlist()
    if wl is not None:
        for w in iter_wordlist(wl):
            if w.isalpha() and w.isascii() and w.islower() and len(w) >= 3:
                wn = [ord(c) - 97 for c in w]
                for i in range(len(wn) - 1):
                    b2_cnt[wn[i] * 26 + wn[i + 1]] += 0.25
                for i in range(len(wn) - 2):
                    t3_cnt[(wn[i] * 26 + wn[i + 1]) * 26 + wn[i + 2]] += 0.35

    u1_tot = sum(u1_cnt)
    b2_tot = sum(b2_cnt)
    t3_tot = sum(t3_cnt)
    u1_log = [math.log(c / u1_tot) for c in u1_cnt]
    b2_log = [math.log(c / b2_tot) for c in b2_cnt]
    t3_log = [math.log(c / t3_tot) for c in t3_cnt]
    return u1_log, b2_log, t3_log


def score_total_ll(nums: list[int], u1_log: list[float], b2_log: list[float], t3_log: list[float]) -> float:
    sc = 0.0
    n = len(nums)
    for i in range(n):
        sc += 0.35 * u1_log[nums[i]]
    for i in range(n - 1):
        sc += 0.45 * b2_log[nums[i] * 26 + nums[i + 1]]
    for i in range(n - 2):
        sc += t3_log[(nums[i] * 26 + nums[i + 1]) * 26 + nums[i + 2]]
    return sc


def hill_climb_mono(
    ct_nums: list[int],
    restarts: int,
    steps: int,
    seed: int,
    models: tuple[list[float], list[float], list[float]],
) -> tuple[float, list[int], str]:
    rng = random.Random(seed)
    u1_log, b2_log, t3_log = models
    freq_order_en = [ord(ch) - 65 for ch, _ in sorted(EN_RUNNING.items(), key=lambda x: -x[1])]

    ct_counts = collections.Counter(ct_nums)
    ct_freq_order = [k for k, _ in ct_counts.most_common()] + [i for i in range(26) if i not in ct_counts]
    n = len(ct_nums)

    best_score = -1e18
    best_key = list(range(26))

    for r in range(restarts):
        key = [0] * 26
        if r < max(3, restarts // 2):
            for c_sym, p_sym in zip(ct_freq_order, freq_order_en):
                key[c_sym] = p_sym
            for _ in range(r * 2):
                i, j = rng.sample(range(26), 2)
                key[i], key[j] = key[j], key[i]
        else:
            perm = list(range(26))
            rng.shuffle(perm)
            key = perm

        dec = [key[c] for c in ct_nums]
        cur_sc = score_total_ll(dec, u1_log, b2_log, t3_log)
        local_best_sc = cur_sc
        local_best_key = list(key)

        # Properly scaled simulated annealing on unnormalized log-likelihood
        for st in range(steps):
            frac = st / max(1, steps)
            temp = max(0.05, 6.0 * ((1.0 - frac) ** 1.5))
            i, j = rng.sample(range(26), 2)
            key[i], key[j] = key[j], key[i]
            cand_dec = [key[c] for c in ct_nums]
            cand_sc = score_total_ll(cand_dec, u1_log, b2_log, t3_log)
            delta = cand_sc - cur_sc
            if delta >= 0.0 or rng.random() < math.exp(max(-40.0, delta / temp)):
                cur_sc = cand_sc
                if cur_sc > local_best_sc:
                    local_best_sc = cur_sc
                    local_best_key = list(key)
            else:
                key[i], key[j] = key[j], key[i]

        # Deterministic greedy steepest-ascent 2-swap polish from restart's best key
        key = local_best_key
        cur_sc = local_best_sc
        for _ in range(10):
            improved = False
            for i in range(26):
                for j in range(i + 1, 26):
                    key[i], key[j] = key[j], key[i]
                    cand_sc = score_total_ll([key[c] for c in ct_nums], u1_log, b2_log, t3_log)
                    if cand_sc > cur_sc + 1e-6:
                        cur_sc = cand_sc
                        improved = True
                    else:
                        key[i], key[j] = key[j], key[i]
            if not improved:
                break

        if cur_sc > best_score:
            best_score = cur_sc
            best_key = list(key)

    plain = "".join(chr(65 + best_key[c]) for c in ct_nums)
    return best_score / max(1, n), best_key, plain


def run_calibrated_solve(args) -> dict:
    """
    Mandatory M10 protocol:
      1. Build & crack a length-matched synthetic positive control blind.
      2. Score a shuffled-ciphertext null.
      3. Run the exact same solver on the real target and compare margin vs both.
    """
    ct = re.sub(r"[^A-Z]", "", (args.text if args.text else Path(args.input).read_text(encoding="utf-8")).upper())
    n = len(ct)
    if n < 30:
        return {
            "mode": "calibrated_solve",
            "verdict": "BLOCKED_TOO_SHORT",
            "reason": f"Ciphertext length {n} < 30; run gate-decipherment-feasibility first.",
        }

    ct_nums = [ord(c) - 65 for c in ct]
    rng = random.Random(args.seed)
    models = build_ngram_models()

    # 1. Build matched-length English synthetic positive control (disjoint from reference prose)
    ctrl_prose = (
        "WHENINTHECOURSEOFHUMANEVENTSITBECOMESNECESSARYFORONEPEOPLETODISSOLVETHEPOLITICALBANDS"
        "WHICHHAVECONNECTEDTHEMWITHANOTHERANDTOASSUMEAMONGTHEPOWERSOFTHEEARTHTHESEPARATEANDEQUAL"
        "STATIONTOWHICHTHELAWSOFNATUREANDOFNATURESGODENTITLETHEMADECENTRESPECTTOTHEOPINIONSOFMANKIND"
        "REQUIRESTHATTHEYSHOULDDECLARETHECAUSESWHICHIMPELTHEMTOTHESEPARATIONWEHOLDTHESETRUTHSTOBESELFEVIDENT"
    )
    while len(ctrl_prose) < n:
        ctrl_prose += ctrl_prose
    ctrl_plain = ctrl_prose[:n]
    true_perm = list(range(26))
    rng.shuffle(true_perm)
    ctrl_ct_nums = [true_perm[ord(ch) - 65] for ch in ctrl_plain]

    ctrl_sc, _, ctrl_dec = hill_climb_mono(ctrl_ct_nums, args.restarts, args.steps, args.seed + 1, models)
    ctrl_acc = sum(1 for a, b in zip(ctrl_plain, ctrl_dec) if a == b) / n

    # 2. Shuffled-ciphertext null (destroys n-gram structure while keeping exact unigram counts)
    shuf_nums = list(ct_nums)
    rng.shuffle(shuf_nums)
    null_sc, _, _ = hill_climb_mono(shuf_nums, max(4, args.restarts // 2), args.steps, args.seed + 2, models)

    # 3. Real target solve
    tgt_sc, _, tgt_dec = hill_climb_mono(ct_nums, args.restarts, args.steps, args.seed + 3, models)

    ctrl_passed = ctrl_acc >= 0.70 and (ctrl_sc - null_sc) > 0.40
    margin_over_null = tgt_sc - null_sc
    if not ctrl_passed:
        verdict = "CALIBRATION_FAILED_INCREASE_BUDGET_OR_USE_CPP20"
    elif margin_over_null >= 0.45 and tgt_sc >= (ctrl_sc - 0.80):
        verdict = "CANDIDATE_DECRYPTION_CLEARS_NULL"
    else:
        verdict = "NO_DECRYPTION_INDISTINGUISHABLE_FROM_NULL"

    return {
        "mode": "calibrated_solve",
        "seed": args.seed,
        "length_N": n,
        "restarts": args.restarts,
        "steps_per_restart": args.steps,
        "verdict": verdict,
        "positive_control": {
            "score_per_char": round(ctrl_sc, 4),
            "blind_char_accuracy": round(ctrl_acc, 4),
            "calibration_passed": ctrl_passed,
            "sample_decoded_60": ctrl_dec[:60],
        },
        "shuffled_null": {
            "score_per_char": round(null_sc, 4),
        },
        "target_result": {
            "score_per_char": round(tgt_sc, 4),
            "margin_over_shuffled_null": round(margin_over_null, 4),
            "candidate_plaintext_preview": tgt_dec[:160],
        },
        "cpp20_upgrade_hint": "For homophonic/nomenclator/Vigenere heavy sweeps, compile bundled ./scripts/cpp_cryptosolver.cpp with `g++ -O3 -std=c++20`.",
    }


def main():
    ap = argparse.ArgumentParser(description="Deterministic cryptanalysis diagnostics & calibrated solver (M10-M13).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_a = sub.add_parser("algebraic-crib", help="Exact algebraic elimination from plaintext cribs (M11).")
    p_a.add_argument("--ciphertext", required=True)
    p_a.add_argument("--cribs", required=True, help="Comma-separated 0-indexed 'pos:WORD', e.g. '21:EASTNORTHEAST,63:BERLINCLOCK'.")
    p_a.add_argument("--max-period", type=int, default=48)

    p_g = sub.add_parser("geometry-anomalies", help="2D grid rare-symbol, orientation-Markov, and Z340 route scan (M12).")
    p_g.add_argument("--text", default=None)
    p_g.add_argument("--input", default=None)
    p_g.add_argument("--token-mode", choices=["char", "space"], default="space")
    p_g.add_argument("--cols", type=int, default=None, help="Grid width (auto-factored if omitted).")
    p_g.add_argument("--rare-max", type=int, default=2, help="Max symbol frequency considered 'rare'.")
    p_g.add_argument("--orientation-modulo", type=int, default=None, help="Optional compass angle modulo (e.g. 8 for Dorabella).")
    p_g.add_argument("--mc-draws", type=int, default=2000)
    p_g.add_argument("--seed", type=int, default=42)

    p_i = sub.add_parser("initialism-bayes", help="Word-initialism vs running-text Bayes Factor (M13).")
    p_i.add_argument("--text", required=True)

    p_s = sub.add_parser("calibrated-solve", help="Calibrated monoalphabetic solver with matched positive control + shuffled null (M10).")
    p_s.add_argument("--text", default=None)
    p_s.add_argument("--input", default=None)
    p_s.add_argument("--restarts", type=int, default=16)
    p_s.add_argument("--steps", type=int, default=2500)
    p_s.add_argument("--seed", type=int, default=42)

    args = ap.parse_args()
    if args.cmd == "algebraic-crib":
        out = run_algebraic_crib(args)
    elif args.cmd == "geometry-anomalies":
        if not args.text and not args.input:
            ap.error("Provide --text or --input.")
        out = run_geometry_anomalies(args)
    elif args.cmd == "initialism-bayes":
        out = run_initialism_bayes(args)
    else:
        if not args.text and not args.input:
            ap.error("Provide --text or --input.")
        out = run_calibrated_solve(args)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
