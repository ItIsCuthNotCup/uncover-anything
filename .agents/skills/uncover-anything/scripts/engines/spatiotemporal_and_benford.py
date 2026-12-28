#!/usr/bin/env python3
"""
spatiotemporal_and_benford.py — Quantitative Forensic Screening Primitives:
  - `benford`: Benford's Law First-Digit Chi-Square + Nigrini MAD with mandatory
               applicability firewall (sample size, dynamic range, assigned-ID guards).
  - `map-cluster`: Murder Accountability Project (MAP) unsolved-case cluster screener.
  - `rossmo-cgt`: Exact Rossmo Criminal Geographic Targeting (CGT) Manhattan + buffer
                  zone search-prioritization grid (strictly non-incriminating triage).
  - `graph-centrality`: Brandes Betweenness Centrality, Degree Centrality & All Shortest
                  Paths for offshore/financial/investigative networks.

Zero mandatory external dependencies (pure Python 3.10+ stdlib).
"""

import argparse
import collections
import csv
import json
import math
import sys
from pathlib import Path


def chi2_sf(x: float, df: int) -> float:
    if x <= 0:
        return 1.0
    a, z = df / 2.0, x / 2.0
    if z < a + 1.0:
        ap, summ, delta = a, 1.0 / a, 1.0 / a
        for _ in range(200):
            ap += 1.0
            delta *= z / ap
            summ += delta
            if abs(delta) < abs(summ) * 1e-12:
                break
        return max(0.0, min(1.0, 1.0 - summ * math.exp(-z + a * math.log(z) - math.lgamma(a))))
    b, c, d = z + 1.0 - a, 1e30, 1.0 / (z + 1.0 - a)
    h = d
    for i in range(1, 200):
        an = -i * (i - a)
        b += 2.0
        d = max(1e-30, an * d + b) if abs(an * d + b) < 1e-30 else an * d + b
        c = max(1e-30, b + an / c) if abs(b + an / c) < 1e-30 else b + an / c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return max(0.0, min(1.0, math.exp(-z + a * math.log(z) - math.lgamma(a)) * h))


# ---------------------------------------------------------------------------
# Subcommand 1: BENFORD'S LAW WITH APPLICABILITY FIREWALL
# ---------------------------------------------------------------------------

def cmd_benford(args) -> dict:
    p = Path(args.input)
    vals = []
    if p.suffix.lower() == ".csv":
        with p.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                raw = str(r.get(args.column, "")).replace(",", "").replace("$", "").strip()
                try:
                    v = abs(float(raw))
                    if v > 0:
                        vals.append(v)
                except ValueError:
                    pass
    else:
        data = json.loads(p.read_text(encoding="utf-8"))
        arr = data[args.column] if isinstance(data, dict) and args.column in data else data
        for x in arr:
            try:
                v = abs(float(x[args.column] if isinstance(x, dict) else x))
                if v > 0:
                    vals.append(v)
            except (ValueError, TypeError, KeyError):
                pass

    n = len(vals)
    if n == 0:
        return {"error": "No positive numeric values extracted."}

    min_v, max_v = min(vals), max(vals)
    decades = math.log10(max_v / min_v) if max_v > min_v else 0.0

    # Applicability Firewall
    applicability_warnings = []
    if n < 50:
        applicability_warnings.append(f"SAMPLE_TOO_SMALL: N={n} < 50 minimum for Benford Chi-Square.")
    if decades < 1.5:
        applicability_warnings.append(
            f"NARROW_DYNAMIC_RANGE: Data spans only {decades:.2f} orders of magnitude (<1.5 decades); "
            "Benford requires multi-order multiplicative scale."
        )
    if args.assigned_or_bounded:
        applicability_warnings.append("ASSIGNED_OR_BOUNDED_FLAGGED: Benford is mathematically INVALID on IDs, ZIP codes, or capped prices.")

    # Leading digit extraction
    counts = collections.Counter()
    for v in vals:
        s = f"{v:.12e}"
        d = int(s[0])
        if 1 <= d <= 9:
            counts[d] += 1

    benford_exp = {d: math.log10(1.0 + 1.0 / d) for d in range(1, 10)}
    chi2 = 0.0
    abs_devs = []
    digit_breakdown = []
    for d in range(1, 10):
        obs_c = counts[d]
        obs_p = obs_c / n
        exp_p = benford_exp[d]
        exp_c = exp_p * n
        chi2 += ((obs_c - exp_c) ** 2) / exp_c
        abs_devs.append(abs(obs_p - exp_p))
        digit_breakdown.append({
            "digit": d,
            "observed_count": obs_c,
            "observed_pct": round(obs_p * 100, 2),
            "expected_benford_pct": round(exp_p * 100, 2),
            "diff_pct_pts": round((obs_p - exp_p) * 100, 2),
        })

    p_val = chi2_sf(chi2, 8)
    mad = sum(abs_devs) / 9.0
    if mad <= 0.006:
        mad_tier = "CLOSE_CONFORMITY"
    elif mad <= 0.012:
        mad_tier = "ACCEPTABLE_CONFORMITY"
    elif mad <= 0.015:
        mad_tier = "MARGINALLY_ACCEPTABLE"
    else:
        mad_tier = "NONCONFORMING_AUDIT_TRIAGE_POINTER"

    valid_to_interpret = len(applicability_warnings) == 0
    return {
        "mode": "benford_first_digit_audit",
        "applicable": valid_to_interpret,
        "applicability_warnings": applicability_warnings,
        "epistemic_disclaimer": "A Benford anomaly is strictly a triage pointer for human accounting audit, NEVER standalone proof of fraud.",
        "n_positive_values": n,
        "min_value": min_v,
        "max_value": max_v,
        "orders_of_magnitude_span": round(decades, 3),
        "chi2_stat_df8": round(chi2, 4),
        "p_value": round(p_val, 6),
        "nigrini_mad": round(mad, 5),
        "nigrini_conformity": mad_tier if valid_to_interpret else "BLOCKED_NOT_APPLICABLE",
        "digits": digit_breakdown,
    }


# ---------------------------------------------------------------------------
# Subcommand 2: MAP UNSOLVED CASE CLUSTER SCREENER
# ---------------------------------------------------------------------------

def cmd_map_cluster(args) -> dict:
    p = Path(args.input)
    if p.suffix.lower() == ".csv":
        with p.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        rows = json.loads(p.read_text(encoding="utf-8"))

    group_cols = [c.strip() for c in args.group_cols.split(",") if c.strip()]
    solved_col = args.solved_col
    total = len(rows)
    if total == 0:
        return {"error": "No incident rows provided."}

    total_unsolved = sum(1 for r in rows if str(r.get(solved_col, "")).strip().lower() in {"no", "false", "0", "unsolved"})
    base_unsolved_rate = total_unsolved / total

    buckets = collections.defaultdict(lambda: {"total": 0, "unsolved": 0, "ids": []})
    for idx, r in enumerate(rows):
        key = tuple(str(r.get(c, "UNK")).strip() for c in group_cols)
        is_unsolved = str(r.get(solved_col, "")).strip().lower() in {"no", "false", "0", "unsolved"}
        buckets[key]["total"] += 1
        if is_unsolved:
            buckets[key]["unsolved"] += 1
            buckets[key]["ids"].append(str(r.get(args.id_col, idx)))

    clusters = []
    for key, info in buckets.items():
        if info["unsolved"] < args.min_unsolved:
            continue
        u_rate = info["unsolved"] / info["total"]
        exp_u = info["total"] * base_unsolved_rate
        # Exact upper-tail binomial p-value for seeing >= info['unsolved'] unsolved given base_unsolved_rate
        p_binom = 0.0
        n_b = info["total"]
        p0 = max(1e-6, min(1.0 - 1e-6, base_unsolved_rate))
        for k in range(info["unsolved"], n_b + 1):
            p_binom += math.comb(n_b, k) * (p0 ** k) * ((1.0 - p0) ** (n_b - k))
        clusters.append({
            "cluster_signature": dict(zip(group_cols, key)),
            "total_cases": info["total"],
            "unsolved_cases": info["unsolved"],
            "expected_unsolved_at_baseline": round(exp_u, 2),
            "unsolved_rate": round(u_rate, 4),
            "enrichment_ratio": round(u_rate / max(1e-6, base_unsolved_rate), 3),
            "binomial_p_value": round(min(1.0, p_binom), 6),
            "sample_unsolved_ids": info["ids"][:15],
        })

    clusters.sort(key=lambda x: (x["binomial_p_value"], -x["unsolved_cases"]))
    return {
        "mode": "map_unsolved_cluster_screener",
        "epistemic_disclaimer": "Statistical anomaly cluster for vetted law-enforcement triage ONLY; never constitutes proof of a single offender.",
        "total_records": total,
        "corpus_baseline_unsolved_rate": round(base_unsolved_rate, 4),
        "flagged_clusters_count": len(clusters),
        "top_clusters": clusters[:20],
    }


# ---------------------------------------------------------------------------
# Subcommand 3: ROSSMO CRIMINAL GEOGRAPHIC TARGETING (CGT)
# ---------------------------------------------------------------------------

def cmd_rossmo_cgt(args) -> dict:
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    sites = data["sites"] if isinstance(data, dict) else data
    coords = [(float(s["x"]), float(s["y"])) for s in sites]
    if len(coords) < 3:
        return {"error": "Rossmo CGT requires at least 3 independently linked crime sites (recommended >=5)."}

    xs = [c[0] for c in coords]
    ys = [c[1] for c in coords]
    pad = max(1.0, args.buffer * 1.5)
    min_x, max_x = min(xs) - pad, max(xs) + pad
    min_y, max_y = min(ys) - pad, max(ys) + pad

    B = args.buffer
    f_exp = args.f_exp
    g_exp = args.g_exp
    steps = args.grid_steps

    dx = (max_x - min_x) / max(1, steps - 1)
    dy = (max_y - min_y) / max(1, steps - 1)

    raw_cells = []
    max_score = 0.0
    for ix in range(steps):
        gx = min_x + ix * dx
        for iy in range(steps):
            gy = min_y + iy * dy
            score = 0.0
            for sx, sy in coords:
                dist = abs(gx - sx) + abs(gy - sy)
                if dist > B:
                    score += 1.0 / (dist ** f_exp)
                else:
                    denom = max(1e-6, 2.0 * B - dist)
                    score += (B ** (g_exp - f_exp)) / (denom ** g_exp)
            if score > max_score:
                max_score = score
            raw_cells.append((score, gx, gy))

    raw_cells.sort(reverse=True)
    top_zones = [
        {"rank": r + 1, "x": round(gx, 4), "y": round(gy, 4), "normalized_priority": round(sc / max(1e-9, max_score), 4)}
        for r, (sc, gx, gy) in enumerate(raw_cells[:10])
    ]
    return {
        "mode": "rossmo_cgt_search_surface",
        "epistemic_disclaimer": "Search-prioritization aid ONLY (valid strictly after independent case linkage); NEVER standalone incriminating evidence.",
        "linked_sites_count": len(coords),
        "parameters": {"buffer_B": B, "decay_f": f_exp, "buffer_decay_g": g_exp, "grid_steps": steps},
        "bounding_box": {"min_x": round(min_x, 4), "max_x": round(max_x, 4), "min_y": round(min_y, 4), "max_y": round(max_y, 4)},
        "top_search_priority_sectors": top_zones,
    }


# ---------------------------------------------------------------------------
# Subcommand 4: GRAPH CENTRALITY & ALL SHORTEST PATHS (ICIJ-STYLE BROKER AUDIT)
# ---------------------------------------------------------------------------

def cmd_graph_centrality(args) -> dict:
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    edges = data["edges"] if isinstance(data, dict) else data
    adj = collections.defaultdict(set)
    for e in edges:
        u = str(e.get("source", e.get("subject")))
        v = str(e.get("target", e.get("object")))
        if u and v and u != v:
            adj[u].add(v)
            adj[v].add(u)

    nodes = sorted(adj.keys())
    # Brandes algorithm for unweighted undirected betweenness centrality
    cb = {v: 0.0 for v in nodes}
    for s in nodes:
        S = []
        P = {w: [] for w in nodes}
        sigma = {w: 0.0 for w in nodes}
        sigma[s] = 1.0
        dist = {w: -1 for w in nodes}
        dist[s] = 0
        Q = collections.deque([s])
        while Q:
            v = Q.popleft()
            S.append(v)
            for w in adj[v]:
                if dist[w] < 0:
                    Q.append(w)
                    dist[w] = dist[v] + 1
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
                    P[w].append(v)
        delta = {w: 0.0 for w in nodes}
        while S:
            w = S.pop()
            for v in P[w]:
                delta[v] += (sigma[v] / sigma[w]) * (1.0 + delta[w])
            if w != s:
                cb[w] += delta[w]

    n = len(nodes)
    norm = (n - 1) * (n - 2) if n > 2 else 1.0
    ranking = [
        {"node": v, "degree": len(adj[v]), "betweenness_centrality": round(cb[v] / norm, 5)}
        for v in nodes
    ]
    ranking.sort(key=lambda x: (-x["betweenness_centrality"], -x["degree"]))

    shortest_paths = None
    if args.from_node and args.to_node and args.from_node in adj and args.to_node in adj:
        # BFS all shortest paths
        src, dst = args.from_node, args.to_node
        dist = {src: 0}
        parents = collections.defaultdict(list)
        q = collections.deque([src])
        while q:
            u = q.popleft()
            if dst in dist and dist[u] >= dist[dst]:
                continue
            for w in sorted(adj[u]):
                if w not in dist:
                    dist[w] = dist[u] + 1
                    parents[w].append(u)
                    q.append(w)
                elif dist[w] == dist[u] + 1:
                    parents[w].append(u)
        paths = []

        def backtrack(cur, acc):
            if len(paths) >= 20:
                return
            if cur == src:
                paths.append(list(reversed(acc)))
                return
            for p_node in parents[cur]:
                backtrack(p_node, acc + [p_node])

        if dst in dist:
            backtrack(dst, [dst])
        shortest_paths = {"from": src, "to": dst, "hop_distance": dist.get(dst), "paths": paths}

    return {
        "mode": "graph_centrality_and_bridges",
        "node_count": n,
        "top_brokers_by_betweenness": ranking[:15],
        "shortest_paths": shortest_paths,
    }


def main():
    ap = argparse.ArgumentParser(description="Benford's Law, MAP clustering, Rossmo CGT, and Graph Centrality forensics.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("benford", help="Benford's Law First-Digit Chi-Square & MAD with applicability firewall.")
    p_b.add_argument("--input", required=True, help="CSV or JSON file containing numerical ledger values.")
    p_b.add_argument("--column", default="amount", help="Column or JSON field name.")
    p_b.add_argument("--assigned-or-bounded", action="store_true", help="Flag if numbers are assigned IDs or capped ranges.")

    p_m = sub.add_parser("map-cluster", help="MAP-style unsolved case anomaly cluster screener.")
    p_m.add_argument("--input", required=True, help="CSV or JSON of public incident records.")
    p_m.add_argument("--group-cols", default="jurisdiction,method,victim_group")
    p_m.add_argument("--solved-col", default="solved")
    p_m.add_argument("--id-col", default="case_id")
    p_m.add_argument("--min-unsolved", type=int, default=3)

    p_r = sub.add_parser("rossmo-cgt", help="Rossmo Criminal Geographic Targeting search-prioritization grid.")
    p_r.add_argument("--input", required=True, help="JSON list of linked site coordinates [{'x': ..., 'y': ...}].")
    p_r.add_argument("--buffer", type=float, default=1.5)
    p_r.add_argument("--f-exp", type=float, default=1.2)
    p_r.add_argument("--g-exp", type=float, default=1.2)
    p_r.add_argument("--grid-steps", type=int, default=25)

    p_g = sub.add_parser("graph-centrality", help="Brandes betweenness centrality & all shortest paths.")
    p_g.add_argument("--input", required=True, help="JSON graph with 'edges': [{'source': ..., 'target': ...}].")
    p_g.add_argument("--from-node", default=None)
    p_g.add_argument("--to-node", default=None)

    args = ap.parse_args()
    if args.cmd == "benford":
        out = cmd_benford(args)
    elif args.cmd == "map-cluster":
        out = cmd_map_cluster(args)
    elif args.cmd == "rossmo-cgt":
        out = cmd_rossmo_cgt(args)
    else:
        out = cmd_graph_centrality(args)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
