#!/usr/bin/env python3
"""
document_and_tabular_forensics.py — Pure-stdlib document collation, tabular CSV
forensic profiling, and arbitrary-precision mathematical expression evaluator
(including Borwein Riemann zeta(s) via analytic continuation).

Part of `uncover-anything` v3.1.0. Zero external dependencies (Python 3.10+ stdlib).
"""

from __future__ import annotations

import argparse
import ast
import collections
import csv
import decimal
import json
import math
import operator
import re
import statistics
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 1. Document Collation & Textual Overlap Engine (with Negative Controls)
# ---------------------------------------------------------------------------

def _tokenize_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def _ngrams(tokens: list[str], n: int) -> set[tuple[str, ...]]:
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def _longest_verbatim_spans(left: list[str], right: list[str], min_span: int = 4, limit: int = 20) -> list[dict[str, Any]]:
    """Find longest contiguous verbatim word runs between left and right."""
    if len(left) < min_span or len(right) < min_span:
        return []
    index: dict[tuple[str, ...], list[int]] = collections.defaultdict(list)
    for j in range(len(right) - min_span + 1):
        index[tuple(right[j : j + min_span])].append(j)

    spans: list[dict[str, Any]] = []
    used_left: set[int] = set()
    i = 0
    while i <= len(left) - min_span:
        if i in used_left:
            i += 1
            continue
        key = tuple(left[i : i + min_span])
        positions = index.get(key)
        if not positions:
            i += 1
            continue
        best_len = 0
        best_j = -1
        for j in positions:
            k = min_span
            while i + k < len(left) and j + k < len(right) and left[i + k] == right[j + k]:
                k += 1
            if k > best_len:
                best_len = k
                best_j = j
        if best_len >= min_span:
            for pos in range(i, i + best_len):
                used_left.add(pos)
            spans.append({
                "word_length": best_len,
                "left_word_offset": i,
                "right_word_offset": best_j,
                "text": " ".join(left[i : i + best_len])[:240],
            })
            i += best_len
        else:
            i += 1

    spans.sort(key=lambda s: (-s["word_length"], s["left_word_offset"]))
    return spans[:limit]


def cmd_collate(args: argparse.Namespace) -> int:
    left_path = Path(args.left).expanduser().resolve()
    right_path = Path(args.right).expanduser().resolve()
    for p in (left_path, right_path):
        if not p.is_file():
            print(json.dumps({"error": f"File not found: {p}"}), file=sys.stderr)
            return 2

    left_toks = _tokenize_words(left_path.read_text(encoding="utf-8", errors="replace"))
    right_toks = _tokenize_words(right_path.read_text(encoding="utf-8", errors="replace"))
    n = max(1, args.ngram)

    left_ng = _ngrams(left_toks, n)
    right_ng = _ngrams(right_toks, n)
    inter = left_ng & right_ng
    union = left_ng | right_ng

    jaccard = len(inter) / len(union) if union else 0.0
    left_in_right = len(inter) / len(left_ng) if left_ng else 0.0
    right_in_left = len(inter) / len(right_ng) if right_ng else 0.0
    spans = _longest_verbatim_spans(left_toks, right_toks, min_span=max(2, args.min_span))

    control_results: list[dict[str, Any]] = []
    if args.controls:
        for raw_c in args.controls.split(","):
            cp = Path(raw_c.strip()).expanduser().resolve()
            if not cp.is_file():
                control_results.append({"path": str(cp), "error": "not_found"})
                continue
            ctoks = _tokenize_words(cp.read_text(encoding="utf-8", errors="replace"))
            cng = _ngrams(ctoks, n)
            c_inter = left_ng & cng
            c_containment = len(c_inter) / len(left_ng) if left_ng else 0.0
            control_results.append({
                "path": str(cp),
                "word_count": len(ctoks),
                "shared_ngrams_with_left": len(c_inter),
                "left_in_control_containment": round(c_containment, 6),
            })

    valid_ctrl = [c["left_in_control_containment"] for c in control_results if "left_in_control_containment" in c]
    mean_ctrl = statistics.fmean(valid_ctrl) if valid_ctrl else None
    lift_vs_controls = (left_in_right / mean_ctrl) if (mean_ctrl is not None and mean_ctrl > 0) else (
        float("inf") if (mean_ctrl == 0 and left_in_right > 0) else None
    )

    max_span = spans[0]["word_length"] if spans else 0
    if max_span >= 8 or (lift_vs_controls is not None and lift_vs_controls >= 3.0 and len(inter) >= 5):
        verdict = "ELEVATED_TEXTUAL_OVERLAP_CANDIDATE"
    elif len(inter) == 0:
        verdict = "NO_NGRAM_OVERLAP_DETECTED"
    else:
        verdict = "MODEST_OR_BASELINE_OVERLAP"

    result = {
        "verdict": verdict,
        "left": {"path": str(left_path), "word_count": len(left_toks), f"{n}gram_count": len(left_ng)},
        "right": {"path": str(right_path), "word_count": len(right_toks), f"{n}gram_count": len(right_ng)},
        "ngram_size": n,
        "shared_ngram_count": len(inter),
        "jaccard_similarity": round(jaccard, 6),
        "left_in_right_containment": round(left_in_right, 6),
        "right_in_left_containment": round(right_in_left, 6),
        "longest_verbatim_span_words": max_span,
        "verbatim_spans": spans,
        "controls": control_results,
        "mean_control_containment": round(mean_ctrl, 6) if mean_ctrl is not None else None,
        "lift_vs_controls": (
            "infinite_zero_control_baseline"
            if lift_vs_controls == float("inf")
            else (round(lift_vs_controls, 4) if lift_vs_controls is not None else None)
        ),
        "epistemic_warning": (
            "Textual overlap is an observed similarity metric, NOT proof of authorship direction "
            "(A->B vs B->A vs common source C). Always check chronology, provenance, and topic controls."
        ),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# 2. Tabular CSV/TSV Forensic Profiler
# ---------------------------------------------------------------------------

DATE_LIKE_RE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[T\s]\d{1,2}:\d{2})?|^\d{1,2}/\d{1,2}/\d{2,4}$")


def _parse_float(val: str) -> float | None:
    s = val.strip().replace(",", "").replace("$", "").replace("€", "").replace("£", "")
    if not s:
        return None
    try:
        v = float(s)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def cmd_csv_profile(args: argparse.Namespace) -> int:
    path = Path(args.input).expanduser().resolve()
    if not path.is_file():
        print(json.dumps({"error": f"CSV/TSV file not found: {path}"}), file=sys.stderr)
        return 2

    delim = args.delimiter
    if delim == "auto":
        delim = "\t" if path.suffix.lower() == ".tsv" else ","
    elif delim == "\\t":
        delim = "\t"

    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.reader(fh, delimiter=delim)
        headers = next(reader, None)
        if not headers:
            print(json.dumps({"error": "CSV file has no header row."}), file=sys.stderr)
            return 2

        col_values: list[list[str]] = [[] for _ in headers]
        row_counter: collections.Counter[tuple[str, ...]] = collections.Counter()
        total_rows = 0
        truncated = False
        for row in reader:
            if total_rows >= args.max_rows:
                truncated = True
                break
            total_rows += 1
            norm_row = tuple((row[i] if i < len(row) else "").strip() for i in range(len(headers)))
            row_counter[norm_row] += 1
            for i, val in enumerate(norm_row):
                col_values[i].append(val)

    duplicate_rows = sum(cnt - 1 for cnt in row_counter.values() if cnt > 1)
    profiles: list[dict[str, Any]] = []
    benford_candidates: list[str] = []

    for col_name, vals in zip(headers, col_values):
        non_empty = [v for v in vals if v != ""]
        null_count = len(vals) - len(non_empty)
        unique_count = len(set(non_empty))

        nums: list[float] = []
        date_hits = 0
        for v in non_empty:
            fv = _parse_float(v)
            if fv is not None:
                nums.append(fv)
            elif DATE_LIKE_RE.match(v):
                date_hits += 1

        n_non = len(non_empty)
        if n_non > 0 and len(nums) / n_non >= 0.90:
            inferred_type = "integer" if all(float(x).is_integer() for x in nums) else "numeric"
        elif n_non > 0 and date_hits / n_non >= 0.80:
            inferred_type = "date_like"
        else:
            inferred_type = "string"

        prof: dict[str, Any] = {
            "column": col_name,
            "inferred_type": inferred_type,
            "non_empty_count": n_non,
            "null_count": null_count,
            "null_rate": round(null_count / len(vals), 4) if vals else 0.0,
            "unique_count": unique_count,
        }

        if inferred_type in ("integer", "numeric") and nums:
            s_nums = sorted(nums)
            n = len(s_nums)
            q1 = s_nums[n // 4]
            q3 = s_nums[(3 * n) // 4]
            iqr = q3 - q1
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            outliers = [x for x in s_nums if x < lo or x > hi] if iqr > 0 else []

            ge_100 = [x for x in nums if abs(x) >= 100 and float(x).is_integer()]
            round_100 = sum(1 for x in ge_100 if int(round(abs(x))) % 100 == 0)
            round_share = (round_100 / len(ge_100)) if ge_100 else 0.0

            pos_nums = [abs(x) for x in nums if abs(x) > 0]
            span_dex = (math.log10(max(pos_nums)) - math.log10(min(pos_nums))) if len(pos_nums) >= 2 and max(pos_nums) > min(pos_nums) else 0.0
            benford_ok = len(pos_nums) >= 50 and span_dex >= 1.5 and unique_count >= 15
            if benford_ok:
                benford_candidates.append(col_name)

            prof.update({
                "min": s_nums[0],
                "max": s_nums[-1],
                "mean": round(statistics.fmean(s_nums), 6),
                "median": round(statistics.median(s_nums), 6),
                "iqr_outlier_count": len(outliers),
                "round_hundreds_share": round(round_share, 4),
                "magnitude_span_dex": round(span_dex, 3),
                "benford_eligible": benford_ok,
            })
        else:
            top = collections.Counter(non_empty).most_common(5)
            prof["top_values"] = [{"value": k[:80], "count": c} for k, c in top]

        profiles.append(prof)

    anomalies: list[str] = []
    if duplicate_rows > 0:
        anomalies.append(f"Found {duplicate_rows} exact duplicate rows.")
    for p in profiles:
        if p.get("round_hundreds_share", 0) >= 0.40 and p["non_empty_count"] >= 20:
            anomalies.append(f"Column '{p['column']}' has {p['round_hundreds_share']*100:.1f}% multiples of 100 (possible rounding/estimation).")
        if p.get("iqr_outlier_count", 0) > 0:
            anomalies.append(f"Column '{p['column']}' has {p['iqr_outlier_count']} IQR outliers.")

    result = {
        "verdict": "PROFILED_WITH_ANOMALIES" if anomalies else "PROFILED_CLEAN",
        "path": str(path),
        "delimiter": delim,
        "row_count": total_rows,
        "truncated_at_max_rows": truncated,
        "column_count": len(headers),
        "duplicate_row_count": duplicate_rows,
        "benford_eligible_columns": benford_candidates,
        "recommended_next_commands": [
            f'uncover forensics benford --input "{path}" --column "{c}"' for c in benford_candidates[:3]
        ],
        "anomalies": anomalies,
        "columns": profiles,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# 3. Safe Arbitrary-Precision Mathematical Expression Evaluator (with zeta(s))
# ---------------------------------------------------------------------------

def _dec_pi(prec: int) -> decimal.Decimal:
    """Compute pi via Machin's formula to prec+10 digits."""
    with decimal.localcontext() as ctx:
        ctx.prec = prec + 14

        def arctan_inv(k: int) -> decimal.Decimal:
            inv_k = decimal.Decimal(1) / decimal.Decimal(k)
            inv_k2 = inv_k * inv_k
            term = inv_k
            total = term
            n = 1
            eps = decimal.Decimal(10) ** (-(prec + 12))
            while abs(term) > eps:
                term = -term * inv_k2
                total += term / decimal.Decimal(2 * n + 1)
                n += 1
            return total

        pi = decimal.Decimal(4) * (decimal.Decimal(4) * arctan_inv(5) - arctan_inv(239))
    return +pi


def _dec_sin(x: decimal.Decimal, prec: int) -> decimal.Decimal:
    with decimal.localcontext() as ctx:
        ctx.prec = prec + 14
        pi = _dec_pi(prec + 4)
        two_pi = decimal.Decimal(2) * pi
        x = x % two_pi
        if x > pi:
            x -= two_pi
        x2 = x * x
        term = x
        total = term
        n = 1
        eps = decimal.Decimal(10) ** (-(prec + 12))
        while abs(term) > eps:
            term = -term * x2 / decimal.Decimal((2 * n) * (2 * n + 1))
            total += term
            n += 1
    return +total


def _dec_cos(x: decimal.Decimal, prec: int) -> decimal.Decimal:
    with decimal.localcontext() as ctx:
        ctx.prec = prec + 14
        pi = _dec_pi(prec + 4)
        two_pi = decimal.Decimal(2) * pi
        x = x % two_pi
        if x > pi:
            x -= two_pi
        x2 = x * x
        term = decimal.Decimal(1)
        total = term
        n = 1
        eps = decimal.Decimal(10) ** (-(prec + 12))
        while abs(term) > eps:
            term = -term * x2 / decimal.Decimal((2 * n - 1) * (2 * n))
            total += term
            n += 1
    return +total


def _dec_pow(base: decimal.Decimal, exp: decimal.Decimal, prec: int) -> decimal.Decimal:
    with decimal.localcontext() as ctx:
        ctx.prec = prec + 14
        if exp == exp.to_integral_value() and abs(exp) <= 10000:
            return +(base ** int(exp))
        if base <= 0:
            raise ValueError("Fractional power of non-positive real number is undefined in real Decimal evaluator.")
        return +(exp * base.ln()).exp()


def _dec_gamma(z: decimal.Decimal, prec: int) -> decimal.Decimal:
    """High-precision Gamma(z) for positive integers/half-integers or Stirling+recurrence for general real z."""
    with decimal.localcontext() as ctx:
        ctx.prec = prec + 16
        if z <= 0 and z == z.to_integral_value():
            raise ValueError("Gamma has a pole at non-positive integers.")
        # Shift z up if small or negative
        if z < decimal.Decimal(1):
            # Reflection: Gamma(z) = pi / (sin(pi*z) * Gamma(1-z))
            pi = _dec_pi(prec + 4)
            return +(pi / (_dec_sin(pi * z, prec + 4) * _dec_gamma(decimal.Decimal(1) - z, prec)))
        # Exact for integers
        if z == z.to_integral_value() and z <= 200:
            return decimal.Decimal(math.factorial(int(z) - 1))
        # Exact for half-integers
        twice = z * 2
        if twice == twice.to_integral_value() and int(twice) % 2 == 1 and z <= 200:
            pi = _dec_pi(prec + 4)
            n = int(z - decimal.Decimal("0.5"))
            val = pi.sqrt()
            for k in range(n):
                val *= decimal.Decimal(2 * k + 1) / decimal.Decimal(2)
            return +val
        # General positive real via shift to x >= prec//2 + 12 and asymptotic Stirling series
        shift_target = max(30, prec // 2 + 15)
        prod = decimal.Decimal(1)
        x = z
        while x < shift_target:
            prod *= x
            x += 1
        # Bernoulli numbers B_{2k} for k=1..20 (exact rational)
        bernoulli_even = [
            (1, 6), (-1, 30), (1, 42), (-1, 30), (5, 66),
            (-691, 2730), (7, 6), (-3617, 510), (43867, 798), (-174611, 330),
            (854513, 138), (-236364091, 2730), (8553103, 6), (-23749461029, 870),
            (8615841276005, 14322), (-7709321041217, 510), (2577687858367, 6),
        ]
        pi = _dec_pi(prec + 4)
        inv_x = decimal.Decimal(1) / x
        inv_x2 = inv_x * inv_x
        s = decimal.Decimal(0)
        p = inv_x
        for k, (num, den) in enumerate(bernoulli_even, start=1):
            term = (decimal.Decimal(num) / decimal.Decimal(den)) * p / decimal.Decimal(2 * k * (2 * k - 1))
            s += term
            p *= inv_x2
            if abs(term) < decimal.Decimal(10) ** (-(prec + 12)):
                break
        log_gamma_x = (x - decimal.Decimal("0.5")) * x.ln() - x + decimal.Decimal("0.5") * (decimal.Decimal(2) * pi).ln() + s
        return +(log_gamma_x.exp() / prod)


def _dec_zeta(s: decimal.Decimal, prec: int) -> decimal.Decimal:
    """Compute Riemann zeta(s) for real s != 1 using Borwein's accelerated eta series."""
    with decimal.localcontext() as ctx:
        ctx.prec = prec + 20
        one = decimal.Decimal(1)
        if s == one:
            raise ValueError("Riemann zeta(1) has a simple pole.")
        if s == 0:
            return decimal.Decimal("-0.5")
        if s < 0:
            # Trivial zeros at negative even integers
            if s == s.to_integral_value() and int(s) % 2 == 0:
                return decimal.Decimal(0)
            pi = _dec_pi(prec + 6)
            return +(
                _dec_pow(decimal.Decimal(2), s, prec + 6)
                * _dec_pow(pi, s - one, prec + 6)
                * _dec_sin(pi * s / decimal.Decimal(2), prec + 6)
                * _dec_gamma(one - s, prec + 6)
                * _dec_zeta(one - s, prec + 4)
            )
        # Borwein algorithm (1995): n ~ 1.32 * digits for full convergence
        n = max(25, int(math.ceil(1.4 * (prec + 8))))
        # Compute d_k = n * sum_{i=0}^k (n+i-1)! 4^i / ((n-i)! (2i)!)
        d: list[decimal.Decimal] = []
        running = decimal.Decimal(0)
        for i in range(n + 1):
            # Use exact integer arithmetic for binomial/factorial term
            num = math.factorial(n + i - 1) * (4 ** i) * n
            den = math.factorial(n - i) * math.factorial(2 * i)
            running += decimal.Decimal(num) / decimal.Decimal(den)
            d.append(running)
        dn = d[n]
        total = decimal.Decimal(0)
        for k in range(n):
            sign = decimal.Decimal(1) if (k % 2 == 0) else decimal.Decimal(-1)
            coeff = d[k] - dn
            denom = _dec_pow(decimal.Decimal(k + 1), s, prec + 12)
            total += sign * coeff / denom
        eta = -total / dn
        factor = one - _dec_pow(decimal.Decimal(2), one - s, prec + 12)
        return +(eta / factor)


def _safe_eval_decimal(expr: str, prec: int) -> decimal.Decimal:
    tree = ast.parse(expr, mode="eval")
    with decimal.localcontext() as ctx:
        ctx.prec = prec + 14
        pi = _dec_pi(prec + 4)
        e_val = decimal.Decimal(1).exp()
        phi = (decimal.Decimal(1) + decimal.Decimal(5).sqrt()) / decimal.Decimal(2)
        constants = {
            "pi": pi,
            "e": e_val,
            "phi": phi,
        }

        def _eval_node(node: ast.AST) -> decimal.Decimal:
            if isinstance(node, ast.Expression):
                return _eval_node(node.body)
            if isinstance(node, ast.Constant):
                if isinstance(node.value, (int, float)):
                    return decimal.Decimal(str(node.value))
                raise ValueError(f"Unsupported constant type: {type(node.value).__name__}")
            if isinstance(node, ast.Name):
                if node.id in constants:
                    return constants[node.id]
                raise ValueError(f"Unknown identifier '{node.id}'. Allowed constants: {sorted(constants)}")
            if isinstance(node, ast.UnaryOp):
                v = _eval_node(node.operand)
                if isinstance(node.op, ast.UAdd):
                    return +v
                if isinstance(node.op, ast.USub):
                    return -v
                raise ValueError(f"Unsupported unary op: {type(node.op).__name__}")
            if isinstance(node, ast.BinOp):
                a = _eval_node(node.left)
                b = _eval_node(node.right)
                if isinstance(node.op, ast.Add):
                    return a + b
                if isinstance(node.op, ast.Sub):
                    return a - b
                if isinstance(node.op, ast.Mult):
                    return a * b
                if isinstance(node.op, ast.Div):
                    return a / b
                if isinstance(node.op, ast.Pow):
                    return _dec_pow(a, b, prec + 4)
                if isinstance(node.op, ast.Mod):
                    return a % b
                raise ValueError(f"Unsupported binary op: {type(node.op).__name__}")
            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name):
                    raise ValueError("Only direct named math function calls are allowed.")
                fname = node.func.id
                fargs = [_eval_node(a) for a in node.args]
                if len(fargs) != 1:
                    raise ValueError(f"Function '{fname}' expects exactly 1 argument.")
                x = fargs[0]
                if fname == "sqrt":
                    return x.sqrt()
                if fname == "cbrt":
                    return -_dec_pow(-x, decimal.Decimal(1) / decimal.Decimal(3), prec + 4) if x < 0 else _dec_pow(x, decimal.Decimal(1) / decimal.Decimal(3), prec + 4)
                if fname in ("ln", "log"):
                    return x.ln()
                if fname == "log10":
                    return x.log10()
                if fname == "exp":
                    return x.exp()
                if fname == "sin":
                    return _dec_sin(x, prec + 4)
                if fname == "cos":
                    return _dec_cos(x, prec + 4)
                if fname == "tan":
                    return _dec_sin(x, prec + 4) / _dec_cos(x, prec + 4)
                if fname == "abs":
                    return abs(x)
                if fname == "factorial":
                    if x < 0 or x != x.to_integral_value() or x > 500:
                        raise ValueError("factorial(n) requires integer 0 <= n <= 500.")
                    return decimal.Decimal(math.factorial(int(x)))
                if fname == "gamma":
                    return _dec_gamma(x, prec + 4)
                if fname == "zeta":
                    return _dec_zeta(x, prec + 4)
                raise ValueError(f"Unknown function '{fname}'.")
            raise ValueError(f"Disallowed AST node: {type(node).__name__}")

        val = _eval_node(tree)

    with decimal.localcontext() as ctx:
        ctx.prec = prec
        return +val


def cmd_math_eval(args: argparse.Namespace) -> int:
    digits = max(10, min(100, args.digits))
    try:
        val = _safe_eval_decimal(args.expr, digits)
    except Exception as exc:
        print(json.dumps({"error": f"Expression evaluation failed: {exc}"}), file=sys.stderr)
        return 2

    out: dict[str, Any] = {
        "verdict": "EVALUATED",
        "expression": args.expr,
        "digits": digits,
        "value": format(val, "f") if abs(val) < decimal.Decimal("1e30") and (val == 0 or abs(val) >= decimal.Decimal("1e-12")) else str(val),
        "float_approx": float(val),
    }

    if args.compare:
        try:
            rhs = _safe_eval_decimal(args.compare, digits)
        except Exception as exc:
            print(json.dumps({"error": f"Comparison expression failed: {exc}"}), file=sys.stderr)
            return 2
        with decimal.localcontext() as ctx:
            ctx.prec = digits
            diff = abs(val - rhs)
            denom = max(abs(val), abs(rhs), decimal.Decimal(1))
            rel = diff / denom
            match_digits = digits if rel == 0 else max(0, int(-float(rel.log10())))
        out["compare_expression"] = args.compare
        out["compare_value"] = format(rhs, "f") if abs(rhs) < decimal.Decimal("1e30") and (rhs == 0 or abs(rhs) >= decimal.Decimal("1e-12")) else str(rhs)
        out["abs_diff"] = str(diff)
        out["rel_diff"] = str(rel)
        out["matching_significant_digits"] = match_digits
        out["verdict"] = "NUMERICALLY_CONSISTENT" if match_digits >= digits - 4 else "NUMERICALLY_DIVERGENT"
        out["epistemic_warning"] = "High-precision numerical agreement is NOT a formal proof; pair with symbolic or Lean 4 verification."

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Document collation, CSV forensic profiling, and arbitrary-precision mathematical evaluator."
    )
    sub = ap.add_subparsers(dest="subcmd", required=True)

    p_col = sub.add_parser("collate", help="Collate two texts with n-gram overlap, longest verbatim spans, and negative controls.")
    p_col.add_argument("--left", required=True, help="Left/first text file path.")
    p_col.add_argument("--right", required=True, help="Right/second text file path.")
    p_col.add_argument("--controls", default="", help="Optional comma-separated negative-control text files.")
    p_col.add_argument("--ngram", type=int, default=3, help="Word n-gram size (default: 3).")
    p_col.add_argument("--min-span", type=int, default=4, help="Minimum contiguous verbatim word span (default: 4).")
    p_col.set_defaults(func=cmd_collate)

    p_csv = sub.add_parser("csv-profile", help="Forensic profile of a CSV/TSV file (types, nulls, duplicates, outliers, Benford screen).")
    p_csv.add_argument("--input", required=True, help="CSV or TSV file path.")
    p_csv.add_argument("--delimiter", default="auto", help="Delimiter: auto, ',', '\\t', ';' (default: auto).")
    p_csv.add_argument("--max-rows", type=int, default=200000, help="Maximum rows to scan (default: 200000).")
    p_csv.set_defaults(func=cmd_csv_profile)

    p_eval = sub.add_parser("math-eval", help="Arbitrary-precision safe Decimal expression evaluator with zeta(s), gamma(s), pi, e.")
    p_eval.add_argument("--expr", required=True, help="Mathematical expression, e.g. 'zeta(3/2)/zeta(3)'.")
    p_eval.add_argument("--compare", default=None, help="Optional RHS expression to compare precision agreement against.")
    p_eval.add_argument("--digits", type=int, default=50, help="Precision in decimal digits (10-100, default: 50).")
    p_eval.set_defaults(func=cmd_math_eval)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
