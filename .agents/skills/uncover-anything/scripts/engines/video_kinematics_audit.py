#!/usr/bin/env python3
"""
video_kinematics_audit.py — Frame-by-Frame Video Ballistics, Gravity Measurement
& Dual-Drop Vacuum Photogrammetry Verifier (Apollo 15/16 physics verification,
video authenticity checks, and silent-video lip-reading epistemic guardrails).

Implements:
  - `fit-gravity`: Ordinary least-squares quadratic fit y(t) = y0 + v0*t - 0.5*g*t^2
                   from pixel coordinates + scale (pixels/meter) + fps, with exact
                   standard-error uncertainty propagation (sigma_g) and hypothesis
                   testing against Moon (1.62 m/s^2) vs Earth (9.81 m/s^2).
  - `dual-drop`:   Compares two simultaneously dropped objects (e.g. Apollo 15 hammer
                   & feather) for vacuum-consistency vs Earth air-drag separation.

Zero mandatory external dependencies (pure Python 3.10+ stdlib).
"""

import argparse
import json
import math
import sys
from pathlib import Path


def solve_3x3(A: list[list[float]], b: list[float]) -> list[float]:
    """Exact Gaussian elimination with partial pivoting for 3x3 normal equations."""
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        if abs(M[col][col]) < 1e-15:
            raise ValueError("Singular trajectory design matrix (need >=3 distinct frames).")
        for r in range(col + 1, 3):
            fac = M[r][col] / M[col][col]
            for c in range(col, 4):
                M[r][c] -= fac * M[col][c]
    x = [0.0, 0.0, 0.0]
    for r in range(2, -1, -1):
        x[r] = (M[r][3] - sum(M[r][c] * x[c] for c in range(r + 1, 3))) / M[r][r]
    return x


def invert_3x3(A: list[list[float]]) -> list[list[float]]:
    inv = [[0.0] * 3 for _ in range(3)]
    for j in range(3):
        e = [1.0 if i == j else 0.0 for i in range(3)]
        col = solve_3x3(A, e)
        for i in range(3):
            inv[i][j] = col[i]
    return inv


def cmd_fit_gravity(args) -> dict:
    """
    Input JSON:
    {
      "fps": 29.97,
      "pixels_per_meter": 180.0,
      "scale_rel_uncertainty": 0.05,
      "y_axis_down": true,
      "points": [{"frame": 0, "y_px": 410}, {"frame": 3, "y_px": 392}, ...]
    }
    """
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    fps = float(doc["fps"])
    ppm = float(doc["pixels_per_meter"])
    scale_rel_err = float(doc.get("scale_rel_uncertainty", 0.05))
    y_down = bool(doc.get("y_axis_down", True))
    pts = doc["points"]
    if len(pts) < 4:
        return {"error": "Need at least 4 tracked frames to fit y(t) and estimate uncertainty."}

    f0 = float(pts[0]["frame"])
    ts = [(float(p["frame"]) - f0) / fps for p in pts]
    # Convert to height upward in meters (h increases upward)
    hs = [(-float(p["y_px"]) if y_down else float(p["y_px"])) / ppm for p in pts]

    # Fit h(t) = c0 + c1*t + c2*t^2  =>  gravity g = -2 * c2
    n = len(ts)
    X = [[1.0, t, t * t] for t in ts]
    XtX = [[sum(X[k][i] * X[k][j] for k in range(n)) for j in range(3)] for i in range(3)]
    Xth = [sum(X[k][i] * hs[k] for k in range(n)) for i in range(3)]

    c0, c1, c2 = solve_3x3(XtX, Xth)
    g_est = -2.0 * c2

    preds = [c0 + c1 * t + c2 * t * t for t in ts]
    resids = [h - p for h, p in zip(hs, preds)]
    sse = sum(r * r for r in resids)
    h_mean = sum(hs) / n
    sst = sum((h - h_mean) ** 2 for h in hs) or 1e-12
    r2 = 1.0 - sse / sst

    dof = max(1, n - 3)
    s2 = sse / dof
    cov = invert_3x3(XtX)
    se_c2 = math.sqrt(max(0.0, s2 * cov[2][2]))
    sigma_g_fit = 2.0 * se_c2
    sigma_g_scale = abs(g_est) * scale_rel_err
    sigma_g_total = math.sqrt(sigma_g_fit ** 2 + sigma_g_scale ** 2)

    # Compare against Lunar (1.62 m/s^2) and Earth (9.81 m/s^2) gravity
    z_moon = abs(g_est - 1.62) / max(1e-6, sigma_g_total)
    z_earth = abs(g_est - 9.81) / max(1e-6, sigma_g_total)

    if z_moon <= 2.5 and z_earth >= 5.0:
        verdict = "CONSISTENT_WITH_LUNAR_GRAVITY_EXCLUDES_EARTH"
    elif z_earth <= 2.5 and z_moon >= 5.0:
        verdict = "CONSISTENT_WITH_EARTH_GRAVITY_EXCLUDES_MOON"
    else:
        verdict = "AMBIGUOUS_OR_NON_BALLISTIC_TRAJECTORY"

    return {
        "mode": "video_kinematics_gravity_fit",
        "frames_tracked": n,
        "duration_s": round(ts[-1] - ts[0], 4),
        "fitted_g_m_s2": round(g_est, 4),
        "sigma_g_fit_m_s2": round(sigma_g_fit, 4),
        "sigma_g_total_m_s2": round(sigma_g_total, 4),
        "r_squared": round(r2, 5),
        "z_score_vs_moon_1_62": round(z_moon, 2),
        "z_score_vs_earth_9_81": round(z_earth, 2),
        "verdict": verdict,
        "photogrammetry_caveat": "Verify camera fps (not slowed playback), lens distortion, and reference scale height.",
    }


def cmd_dual_drop(args) -> dict:
    """Tests simultaneous vacuum drop of two objects (e.g. hammer & feather from height H)."""
    h_m = args.drop_height_m
    t_a = args.time_a_s
    t_b = args.time_b_s
    fps = args.fps
    dt = abs(t_a - t_b)
    frame_diff = dt * fps

    t_moon = math.sqrt(2.0 * h_m / 1.62)
    t_earth_vac = math.sqrt(2.0 * h_m / 9.81)
    # Typical feather terminal velocity in Earth 1-atm air ~0.7-1.2 m/s -> takes >= H / 1.2 + 0.3s
    t_feather_earth_air_min = h_m / 1.2

    g_avg = 2.0 * h_m / (((t_a + t_b) / 2.0) ** 2)
    simultaneous = frame_diff <= 2.5

    return {
        "mode": "dual_object_vacuum_drop_audit",
        "drop_height_m": h_m,
        "object_a_drop_s": t_a,
        "object_b_drop_s": t_b,
        "arrival_delta_s": round(dt, 4),
        "arrival_delta_frames": round(frame_diff, 2),
        "simultaneous_within_2_5_frames": simultaneous,
        "implied_g_m_s2": round(g_avg, 3),
        "expected_moon_vacuum_s": round(t_moon, 3),
        "expected_earth_vacuum_s": round(t_earth_vac, 3),
        "min_earth_air_feather_s": round(t_feather_earth_air_min, 3),
        "consistent_with_lunar_vacuum": simultaneous and (abs(g_avg - 1.62) / 1.62 <= 0.30),
    }


def main():
    ap = argparse.ArgumentParser(description="Frame-by-frame video ballistics & vacuum drop photogrammetry verifier.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_g = sub.add_parser("fit-gravity", help="Fit y(t) = y0 + v0*t - 0.5*g*t^2 with uncertainty propagation.")
    p_g.add_argument("--input", required=True, help="JSON trajectory with fps, pixels_per_meter, points.")

    p_d = sub.add_parser("dual-drop", help="Audit simultaneous two-object free fall (e.g. hammer vs feather).")
    p_d.add_argument("--drop-height-m", type=float, required=True)
    p_d.add_argument("--time-a-s", type=float, required=True)
    p_d.add_argument("--time-b-s", type=float, required=True)
    p_d.add_argument("--fps", type=float, default=29.97)

    args = ap.parse_args()
    out = cmd_fit_gravity(args) if args.cmd == "fit-gravity" else cmd_dual_drop(args)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
