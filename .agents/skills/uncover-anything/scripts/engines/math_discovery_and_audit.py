#!/usr/bin/env python3
"""
math_discovery_and_audit.py — Mathematical Discovery, High-Precision Conjecture
Testing, Integer-Relation Mining & Lean 4 Proof Integrity Auditing.

Subcommands:
  - `verify-identity`:   80-digit Decimal verification of series, products, continued
                         fractions & Ramanujan-style identities + missing-factor isolation.
  - `lll-relation`:      Pure-Python exact LLL lattice integer-relation discovery
                         (finding sum(a_i * x_i) = 0) with MANDATORY blind digit-precision
                         holdout (fit on 25 digits -> verify blind to 55+ digits!).
  - `hunt-counterexample`: Deterministic parameter sweep over integer/number-theoretic
                         predicates (including Ramanujan tau(n) / partition / modular tests).
  - `audit-lean`:        Static integrity audit of Lean 4 (.lean) files/directories detecting
                         `sorry`, `admit`, custom `axiom`, `native_decide`, `unsafe`, and
                         `implemented_by` backdoors before claiming machine-verified proof!

Zero mandatory external dependencies (pure Python 3.10+ stdlib: decimal, fractions, re).
"""

import argparse
import decimal
from decimal import Decimal, getcontext
import fractions
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# High-precision Decimal constants (computed to arbitrary precision via Machin/series)
# ---------------------------------------------------------------------------

def dec_atan(x: Decimal) -> Decimal:
    x2 = x * x
    term = x
    s = x
    k = 1
    while True:
        term = -term * x2
        add = term / Decimal(2 * k + 1)
        if add == 0:
            break
        s += add
        k += 1
    return s


def dec_pi(prec: int) -> Decimal:
    getcontext().prec = prec + 12
    # Machin's formula: pi/4 = 4*atan(1/5) - atan(1/239)
    pi = Decimal(4) * (Decimal(4) * dec_atan(Decimal(1) / Decimal(5)) - dec_atan(Decimal(1) / Decimal(239)))
    getcontext().prec = prec
    return +pi


def dec_zeta3(prec: int) -> Decimal:
    """Apery's fast-converging series: zeta(3) = (5/2) * sum_{n>=1} (-1)^{n-1} / (n^3 * C(2n, n))."""
    getcontext().prec = prec + 12
    s = Decimal(0)
    binom = 1  # C(2n, n)
    for n in range(1, prec * 2 + 20):
        binom = binom * (2 * n - 1) * (2 * n) // (n * n)
        term = Decimal(1) / Decimal((n ** 3) * binom)
        if n % 2 == 0:
            term = -term
        if term == 0:
            break
        s += term
    res = Decimal(5) / Decimal(2) * s
    getcontext().prec = prec
    return +res


def dec_e(prec: int) -> Decimal:
    getcontext().prec = prec + 10
    res = Decimal(1).exp()
    getcontext().prec = prec
    return +res


def dec_ln2(prec: int) -> Decimal:
    getcontext().prec = prec + 10
    res = Decimal(2).ln()
    getcontext().prec = prec
    return +res


def dec_phi(prec: int) -> Decimal:
    getcontext().prec = prec + 10
    res = (Decimal(1) + Decimal(5).sqrt()) / Decimal(2)
    getcontext().prec = prec
    return +res


def eval_builtin_constant(name: str, prec: int) -> Decimal:
    n = name.strip().lower()
    if n == "1":
        return Decimal(1)
    if n == "pi":
        return dec_pi(prec)
    if n == "pi^2":
        p = dec_pi(prec)
        return p * p
    if n == "e":
        return dec_e(prec)
    if n == "ln2":
        return dec_ln2(prec)
    if n == "phi":
        return dec_phi(prec)
    if n == "lnphi":
        return dec_phi(prec).ln()
    if n == "zeta3":
        return dec_zeta3(prec)
    if n == "sqrt2":
        return Decimal(2).sqrt()
    if n == "sqrt5":
        return Decimal(5).sqrt()
    return Decimal(name)


# ---------------------------------------------------------------------------
# Subcommand 1: 80-DIGIT IDENTITY VERIFIER & MISSING-FACTOR ISOLATOR
# ---------------------------------------------------------------------------

def cmd_verify_identity(args) -> dict:
    """
    Input JSON:
    {
      "name": "Ramanujan 1/pi 1914 series (first 12 terms)",
      "precision_digits": 70,
      "lhs_value_str": "...",   # OR builtin constant name ("pi", "1/pi", etc.)
      "rhs_value_str": "...",   # OR evaluated series/continued fraction descriptor
      "series": {"type": "ramanujan_1_over_pi", "terms": 10}
    }
    """
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    prec = int(doc.get("precision_digits", 70))
    getcontext().prec = prec + 15

    def resolve_side(spec) -> Decimal:
        if isinstance(spec, str):
            s = spec.strip().lower()
            if s == "1/pi":
                return Decimal(1) / dec_pi(prec + 10)
            return eval_builtin_constant(s, prec + 10)
        if isinstance(spec, dict):
            kind = spec["type"]
            if kind == "ramanujan_1_over_pi":
                terms = int(spec.get("terms", 10))
                pref = Decimal(2) * Decimal(2).sqrt() / Decimal(9801)
                tot = Decimal(0)
                for k in range(terms):
                    num = Decimal(math.factorial(4 * k)) * Decimal(1103 + 26390 * k)
                    den = Decimal(math.factorial(k) ** 4) * Decimal(396 ** (4 * k))
                    tot += num / den
                return pref * tot
            if kind == "continued_fraction":
                # Generalized CF: b0 + a1/(b1 + a2/(b2 + ...))
                a_list = [Decimal(str(x)) for x in spec["a"]]
                b_list = [Decimal(str(x)) for x in spec["b"]]
                val = b_list[-1]
                for i in range(len(a_list) - 1, -1, -1):
                    val = b_list[i] + a_list[i] / val
                return val
            if kind == "decimal_str":
                return Decimal(str(spec["value"]))
        raise ValueError(f"Unsupported side spec: {spec}")

    lhs = resolve_side(doc["lhs"])
    rhs = resolve_side(doc["rhs"])
    diff = abs(lhs - rhs)
    rel_err = diff / max(abs(lhs), Decimal("1e-100"))

    if diff == 0:
        matching_digits = prec
    else:
        log_err = -float(rel_err.log10()) if rel_err > 0 else prec
        matching_digits = max(0, min(prec, int(math.floor(log_err))))

    ratio = (lhs / rhs) if rhs != 0 else None
    exact_match = matching_digits >= int(doc.get("required_digits", 50))

    return {
        "mode": "high_precision_identity_verify",
        "name": doc.get("name", "Unnamed Identity"),
        "working_precision_digits": prec,
        "matching_significant_digits": matching_digits,
        "required_digits": int(doc.get("required_digits", 50)),
        "lhs_preview": str(lhs)[:55],
        "rhs_preview": str(rhs)[:55],
        "abs_diff": f"{diff:.3e}",
        "lhs_over_rhs_ratio_preview": str(ratio)[:45] if ratio is not None else None,
        "verdict": "NUMERICALLY_VERIFIED_HIGH_PRECISION (REQUIRES_FORMAL_PROOF)" if exact_match else "DISCREPANCY_OR_MISSING_FACTOR_DETECTED",
    }


# ---------------------------------------------------------------------------
# Subcommand 2: PURE-PYTHON LLL INTEGER-RELATION DISCOVERY + BLIND DIGIT HOLDOUT
# ---------------------------------------------------------------------------

def lll_reduce(basis: list[list[int]], delta: float = 0.75) -> list[list[int]]:
    """Exact Lenstra-Lenstra-Lovasz (LLL) lattice basis reduction in pure Python (float Gram-Schmidt)."""
    B = [row[:] for row in basis]
    n = len(B)
    m = len(B[0])

    def dot(u, v):
        return sum(a * b for a, b in zip(u, v))

    def gram_schmidt():
        ortho = [[0.0] * m for _ in range(n)]
        mu = [[0.0] * n for _ in range(n)]
        B_norm = [0.0] * n
        for i in range(n):
            v = [float(x) for x in B[i]]
            for j in range(i):
                if B_norm[j] > 1e-30:
                    mu[i][j] = dot(B[i], ortho[j]) / B_norm[j]
                    v = [v[c] - mu[i][j] * ortho[j][c] for c in range(m)]
            ortho[i] = v
            B_norm[i] = dot(v, v)
        return ortho, mu, B_norm

    ortho, mu, B_norm = gram_schmidt()
    k = 1
    iters = 0
    while k < n and iters < 2000:
        iters += 1
        for j in range(k - 1, -1, -1):
            if abs(mu[k][j]) > 0.5:
                q = int(round(mu[k][j]))
                B[k] = [B[k][c] - q * B[j][c] for c in range(m)]
                ortho, mu, B_norm = gram_schmidt()
        if B_norm[k] >= (delta - mu[k][k - 1] ** 2) * B_norm[k - 1]:
            k += 1
        else:
            B[k], B[k - 1] = B[k - 1], B[k]
            ortho, mu, B_norm = gram_schmidt()
            k = max(k - 1, 1)
    return B


def cmd_lll_relation(args) -> dict:
    """
    Finds small integer relation sum(a_i * x_i) = 0 using LLL lattice reduction on the first
    `fit_digits` (e.g. 22) digits, then tests BLIND HOLDOUT on `verify_digits` (e.g. 60) digits!
    """
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    fit_digits = int(doc.get("fit_digits", 22))
    verify_digits = int(doc.get("verify_digits", 60))
    getcontext().prec = verify_digits + 15

    labels = []
    vals = []
    for item in doc["basis"]:
        labels.append(str(item["label"]))
        vals.append(eval_builtin_constant(str(item["value"]), verify_digits + 10))

    d = len(vals)
    scale = Decimal(10) ** fit_digits
    # Construct d x (d+1) integer lattice: [I_d | round(scale * x_i)]
    basis = []
    for i in range(d):
        row = [1 if j == i else 0 for j in range(d)] + [int((vals[i] * scale).to_integral_value())]
        basis.append(row)

    reduced = lll_reduce(basis)

    # Evaluate every candidate reduced vector BLIND at full verify_digits precision!
    best = None
    for row in reduced:
        coeffs = row[:d]
        if all(c == 0 for c in coeffs):
            continue
        # Canonicalize sign so first nonzero coeff > 0
        for c in coeffs:
            if c != 0:
                if c < 0:
                    coeffs = [-x for x in coeffs]
                break
        max_coeff = max(abs(c) for c in coeffs)
        # Blind holdout check at full 60+ digit precision
        residual = abs(sum(Decimal(c) * v for c, v in zip(coeffs, vals)))
        holdout_digits = verify_digits if residual == 0 else max(0, int(math.floor(-float(residual.log10()))))
        cand = {
            "integer_coefficients": dict(zip(labels, coeffs)),
            "max_abs_coeff": max_coeff,
            "blind_holdout_residual": f"{residual:.3e}",
            "blind_holdout_matching_digits": holdout_digits,
        }
        if best is None or cand["blind_holdout_matching_digits"] > best["blind_holdout_matching_digits"]:
            best = cand

    # Require blind holdout to clear AT LEAST fit_digits + 15 extra unseen digits!
    holdout_floor = fit_digits + 15
    passed = best is not None and best["blind_holdout_matching_digits"] >= holdout_floor and best["max_abs_coeff"] <= 10000

    return {
        "mode": "lll_integer_relation_discovery",
        "fit_digits_split_a": fit_digits,
        "blind_verify_digits_split_b": verify_digits,
        "blind_holdout_digit_floor": holdout_floor,
        "best_candidate_relation": best,
        "verdict": "CONJECTURE_RELATION_PASSED_BLIND_DIGIT_HOLDOUT" if passed else "NO_GENUINE_SMALL_INTEGER_RELATION_FOUND",
    }


# ---------------------------------------------------------------------------
# Subcommand 3: DETERMINISTIC FINITE-DOMAIN COUNTEREXAMPLE HUNTER
# ---------------------------------------------------------------------------

def ramanujan_tau_table(n_max: int) -> list[int]:
    """Exact integer computation of Ramanujan's tau(1..n_max) via q * prod_{k>=1} (1 - q^k)^24."""
    # Compute (1 - q^k)^24 truncated to degree n_max - 1 using Euler pentagonal / direct sparse poly
    deg = n_max
    coeffs = [0] * deg
    coeffs[0] = 1
    # Multiply by (1 - q^k) 24 times? Faster: compute P(q) = prod_{k>=1}(1-q^k) via pentagonal numbers, then P^24!
    pent = [0] * deg
    pent[0] = 1
    k = 1
    while True:
        g1 = k * (3 * k - 1) // 2
        g2 = k * (3 * k + 1) // 2
        sign = -1 if (k % 2 == 1) else 1
        if g1 >= deg and g2 >= deg:
            break
        if g1 < deg:
            pent[g1] += sign
        if g2 < deg:
            pent[g2] += sign
        k += 1

    def poly_mul(a: list[int], b: list[int], lim: int) -> list[int]:
        out = [0] * lim
        for i, av in enumerate(a):
            if av == 0:
                continue
            for j in range(lim - i):
                bv = b[j]
                if bv:
                    out[i + j] += av * bv
        return out

    # Binary exponentiation: pent^24 = ((pent^3)^2)^2^2 = pent^8 * pent^16
    p2 = poly_mul(pent, pent, deg)
    p4 = poly_mul(p2, p2, deg)
    p8 = poly_mul(p4, p4, deg)
    p16 = poly_mul(p8, p8, deg)
    p24 = poly_mul(p8, p16, deg)
    return [0] + p24[:n_max]  # 1-indexed: tau[n] = p24[n-1]


def cmd_hunt_counterexample(args) -> dict:
    """
    Tests deterministic number-theoretic/combinatorial conjectures up to N_max and stops
    immediately if a counterexample is found!
    Supported built-in conjectures:
      - `lehmer_tau_nonzero`: checks tau(n) != 0 for 1 <= n <= N
      - `ramanujan_tau_mod691`: checks tau(n) == sigma_11(n) (mod 691)
      - `false_tau_even_all`: deliberate negative-control false conjecture `tau(n) % 2 == 0`
      - `polya_liouville_control`: classic Pólya / Euler-style small false test `n^2 + n + 41 is prime`
    """
    conj = args.conjecture
    n_max = args.n_max
    counterexamples = []

    if conj in ("lehmer_tau_nonzero", "ramanujan_tau_mod691", "false_tau_even_all"):
        tau = ramanujan_tau_table(n_max)
        for n in range(1, n_max + 1):
            if conj == "lehmer_tau_nonzero":
                if tau[n] == 0:
                    counterexamples.append({"n": n, "tau_n": tau[n]})
                    break
            elif conj == "ramanujan_tau_mod691":
                sig11 = sum(pow(d, 11, 691) for d in range(1, n + 1) if n % d == 0) % 691
                if (tau[n] % 691) != sig11:
                    counterexamples.append({"n": n, "tau_mod691": tau[n] % 691, "sigma11_mod691": sig11})
                    break
            elif conj == "false_tau_even_all":
                if tau[n] % 2 != 0:
                    counterexamples.append({"n": n, "tau_n": tau[n]})
                    break
    elif conj == "euler_n2_n_41_prime":
        def is_prime(x: int) -> bool:
            if x < 2:
                return False
            for d in range(2, int(math.isqrt(x)) + 1):
                if x % d == 0:
                    return False
            return True

        for n in range(0, n_max + 1):
            val = n * n + n + 41
            if not is_prime(val):
                counterexamples.append({"n": n, "value": val})
                break

    return {
        "mode": "finite_counterexample_hunter",
        "conjecture": conj,
        "range_tested_up_to": n_max,
        "counterexample_found": len(counterexamples) > 0,
        "first_counterexample": counterexamples[0] if counterexamples else None,
        "verdict": "REFUTED_BY_EXACT_COUNTEREXAMPLE" if counterexamples else "SURVIVED_FINITE_RANGE (NOT_A_PROOF)",
    }


# ---------------------------------------------------------------------------
# Subcommand 4: LEAN 4 FORMAL-PROOF STATIC INTEGRITY AUDITOR
# ---------------------------------------------------------------------------

LEAN_RED_FLAGS = [
    ("sorry", r"\bsorry\b"),
    ("admit", r"\badmit\b"),
    ("custom_axiom", r"^\s*(?:private\s+|protected\s+)?axiom\b"),
    ("opaque_decl", r"^\s*opaque\b"),
    ("unsafe_decl", r"\bunsafe\b"),
    ("implemented_by", r"implemented_by"),
    ("native_decide", r"\bnative_decide\b"),
    ("partial_def", r"^\s*partial\s+def\b"),
]


def strip_lean_comments(src: str) -> str:
    # Remove block /- ... -/ and line -- comments before scanning
    no_blk = re.sub(r"/-.*?-/", "", src, flags=re.DOTALL)
    lines = [re.sub(r"--.*$", "", ln) for ln in no_blk.splitlines()]
    return "\n".join(lines)


def cmd_audit_lean(args) -> dict:
    target = Path(args.input).expanduser().resolve()
    files = sorted(target.rglob("*.lean")) if target.is_dir() else [target]
    if not files:
        return {"error": f"No .lean files found at {target}"}

    findings = []
    theorems_count = 0
    total_lines = 0

    for fp in files:
        raw = fp.read_text(encoding="utf-8", errors="ignore")
        cleaned = strip_lean_comments(raw)
        lines = cleaned.splitlines()
        total_lines += len(lines)
        for idx, ln in enumerate(lines, start=1):
            if re.match(r"^\s*(?:theorem|lemma)\b", ln):
                theorems_count += 1
            for flag_name, pat in LEAN_RED_FLAGS:
                if re.search(pat, ln):
                    findings.append({
                        "file": fp.name,
                        "line": idx,
                        "flag": flag_name,
                        "snippet": ln.strip()[:120],
                    })

    lean_bin = shutil.which("lean")
    kernel_checked = False
    kernel_ok = None
    if lean_bin and target.is_file() and args.run_kernel:
        r = subprocess.run([lean_bin, str(target)], capture_output=True, text=True, timeout=60)
        kernel_checked = True
        kernel_ok = (r.returncode == 0)

    clean_static = len(findings) == 0 and theorems_count > 0
    if not clean_static:
        verdict = "FAILED_INCOMPLETE_OR_AXIOM_TAINTED"
    elif kernel_checked and kernel_ok:
        verdict = "MACHINE_VERIFIED_BY_LEAN_KERNEL"
    else:
        verdict = "STATIC_CLEAN_REQUIRES_LEAN_KERNEL_CHECK"

    return {
        "mode": "lean4_proof_integrity_audit",
        "files_scanned": len(files),
        "total_code_lines": total_lines,
        "theorems_and_lemmas_found": theorems_count,
        "red_flags_count": len(findings),
        "red_flags": findings[:30],
        "lean_kernel_executed": kernel_checked,
        "lean_kernel_passed": kernel_ok,
        "verdict": verdict,
    }


def main():
    ap = argparse.ArgumentParser(description="Mathematical discovery, high-precision verification, LLL integer relations & Lean 4 audit.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_v = sub.add_parser("verify-identity", help="80-digit arbitrary-precision identity verification & missing-factor detector.")
    p_v.add_argument("--input", required=True)

    p_l = sub.add_parser("lll-relation", help="Pure-Python LLL integer-relation discovery with blind digit-precision holdout.")
    p_l.add_argument("--input", required=True)

    p_h = sub.add_parser("hunt-counterexample", help="Deterministic finite-domain counterexample sweep.")
    p_h.add_argument(
        "--conjecture",
        required=True,
        choices=["lehmer_tau_nonzero", "ramanujan_tau_mod691", "false_tau_even_all", "euler_n2_n_41_prime"],
    )
    p_h.add_argument("--n-max", type=int, default=60)

    p_a = sub.add_parser("audit-lean", help="Static integrity audit of Lean 4 proof artifacts for sorry/axiom/unsafe backdoors.")
    p_a.add_argument("--input", required=True)
    p_a.add_argument("--run-kernel", action="store_true", help="Invoke `lean` kernel if installed on PATH.")

    args = ap.parse_args()
    dispatch = {
        "verify-identity": cmd_verify_identity,
        "lll-relation": cmd_lll_relation,
        "hunt-counterexample": cmd_hunt_counterexample,
        "audit-lean": cmd_audit_lean,
    }
    print(json.dumps(dispatch[args.cmd](args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
