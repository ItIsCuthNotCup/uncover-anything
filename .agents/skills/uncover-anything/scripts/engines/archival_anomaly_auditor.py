#!/usr/bin/env python3
"""
archival_anomaly_auditor.py — Quantitative Scientific Archive Mining &
Systematic Falsification Workbench (inspired by the Skydex multi-epoch Hubble /
JWST / ground-survey vanishing-star discovery & peer-audit pipeline).

Subcommands:
  - `fade-screen`:         Native-frame multi-epoch flux screening with automatic
                           sentinel/flag filtering (29.999, EARTH-CALIB, CHIP_GAP),
                           signed non-detection retention, and conservative 3-sigma floor.
  - `control-positions`:   Matched background / diffraction-spike control sampling
                           measuring empirical scatter, local bias, and roll-correlated
                           inter-epoch systematics r (NGC 7250 spike-audit pattern).
  - `field-census`:        Bidirectional (bright->faint & faint->bright) peer-population
                           census + proper-motion false-positive rejection.
  - `period-sweep`:        Dense multi-epoch trial-period sinusoid fit via exact OLS
                           (separating aperiodic collapse from pulsating red variables).
  - `dust-energy-balance`: Exact Planck blackbody B_nu(T) mid-IR energy conservation test
                           falsifying closed spherical dust shells (NGC 3621 JWST MIRI test).

Zero mandatory external dependencies (pure Python 3.10+ stdlib).
"""

import argparse
import json
import math
import statistics
import sys
from pathlib import Path


BAD_FLAGS = {"EARTH-CALIB", "CHIP_GAP", "SUBARRAY_MISS", "SATURATED", "BLEED_TRAIL", "SENTINEL"}
SENTINEL_VALS = {29.999, 99.99, 99.999, -99.0, -999.0}


def solve_3x3(A: list[list[float]], b: list[float]) -> list[float]:
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        if abs(M[col][col]) < 1e-15:
            return [0.0, 0.0, 0.0]
        for r in range(col + 1, 3):
            fac = M[r][col] / M[col][col]
            for c in range(col, 4):
                M[r][c] -= fac * M[col][c]
    x = [0.0, 0.0, 0.0]
    for r in range(2, -1, -1):
        x[r] = (M[r][3] - sum(M[r][c] * x[c] for c in range(r + 1, 3))) / M[r][r]
    return x


# ---------------------------------------------------------------------------
# 1. MULTI-EPOCH FADE / TRANSIENT SCREEN WITH SENTINEL & FLAG FILTERING
# ---------------------------------------------------------------------------

def cmd_fade_screen(args) -> dict:
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    epochs = doc.get("epochs", [])
    rejected = []
    clean = []
    for ep in epochs:
        flags = {str(fl).upper() for fl in ep.get("flags", [])}
        flux = ep.get("flux")
        err = ep.get("err")
        if flags & BAD_FLAGS:
            rejected.append({"epoch": ep.get("epoch_id"), "reason": f"BAD_FLAG:{sorted(flags & BAD_FLAGS)}"})
            continue
        if flux is None or err is None or any(math.isnan(float(v)) for v in (flux, err)):
            rejected.append({"epoch": ep.get("epoch_id"), "reason": "NAN_OR_NULL"})
            continue
        if round(float(flux), 3) in SENTINEL_VALS or float(err) <= 0:
            rejected.append({"epoch": ep.get("epoch_id"), "reason": "SENTINEL_OR_NONPOS_ERR"})
            continue
        clean.append({
            "epoch_id": ep.get("epoch_id"),
            "mjd": float(ep["mjd"]),
            "flux": float(flux),
            "err": float(err),
            "group": str(ep.get("group", "auto")),
        })

    clean.sort(key=lambda x: x["mjd"])
    early = [c for c in clean if c["group"] == "early"]
    late = [c for c in clean if c["group"] == "late"]
    if not early or not late:
        mid = len(clean) // 2
        early, late = clean[:mid], clean[mid:]
    if not early or not late:
        return {"error": "Need valid early and late epochs after artifact/sentinel screening."}

    def inv_var_mean(items):
        ws = [1.0 / (x["err"] ** 2) for x in items]
        wsum = sum(ws)
        mean = sum(x["flux"] * w for x, w in zip(items, ws)) / wsum
        formal_err = math.sqrt(1.0 / wsum)
        # Include empirical inter-frame scatter when >=2 exposures exist
        emp_err = statistics.stdev([x["flux"] for x in items]) / math.sqrt(len(items)) if len(items) >= 2 else 0.0
        return mean, max(formal_err, emp_err)

    f_early, e_early = inv_var_mean(early)
    f_late, e_late = inv_var_mean(late)

    # Retain signed non-detection flux; compute nominal & 3-sigma conservative fade floor
    late_upper_3sig = max(f_late, 0.0) + 3.0 * e_late
    nominal_fade_mag = (-2.5 * math.log10(f_late / f_early)) if (f_early > 0 and f_late > 0) else None
    conservative_3sig_fade_mag = (-2.5 * math.log10(late_upper_3sig / f_early)) if (f_early > 0 and late_upper_3sig > 0) else None
    snr_drop = (f_early - f_late) / math.sqrt(e_early ** 2 + e_late ** 2)

    return {
        "mode": "multi_epoch_fade_screen",
        "target_id": doc.get("target_id", "UNKNOWN"),
        "raw_epochs": len(epochs),
        "clean_epochs": len(clean),
        "rejected_artifact_epochs": rejected,
        "early_flux": round(f_early, 5),
        "early_err": round(e_early, 5),
        "late_flux_signed": round(f_late, 5),
        "late_err": round(e_late, 5),
        "drop_significance_sigma": round(snr_drop, 2),
        "nominal_fade_mag": round(nominal_fade_mag, 3) if nominal_fade_mag is not None else "NON_DETECTION_SIGNED_ZERO_OR_NEG",
        "conservative_3sig_fade_floor_mag": round(conservative_3sig_fade_mag, 3) if conservative_3sig_fade_mag is not None else None,
        "passes_3mag_conservative_fade": (conservative_3sig_fade_mag is not None and conservative_3sig_fade_mag >= 3.0 and snr_drop >= 5.0),
    }


# ---------------------------------------------------------------------------
# 2. MATCHED CONTROL-POSITION SYSTEMATICS AUDITOR (DIFFRACTION SPIKE / BIAS)
# ---------------------------------------------------------------------------

def pearson_r(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return (num / den) if den > 1e-12 else 0.0


def cmd_control_positions(args) -> dict:
    """
    Input JSON:
    {
      "target_flux": 1841.0,
      "target_formal_err": 107.0,
      "control_epochs": [
        [c1_ep1, c2_ep1, ...],  # M matched control positions along diffraction spike/background
        [c1_ep2, c2_ep2, ...]
      ]
    }
    """
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    t_flux = float(doc["target_flux"])
    t_ferr = float(doc["target_formal_err"])
    ep_mat = [[float(v) for v in row] for row in doc["control_epochs"]]
    n_ep = len(ep_mat)
    m_pos = len(ep_mat[0])

    # Average across epochs per control position to expose roll-locked repeating systematics!
    per_pos_avg = [sum(ep_mat[e][p] for e in range(n_ep)) / n_ep for p in range(m_pos)]
    per_ep_rms = [statistics.stdev(row) for row in ep_mat]
    avg_rms = statistics.stdev(per_pos_avg)
    expected_uncorr_rms = (sum(per_ep_rms) / n_ep) / math.sqrt(n_ep)
    median_bias = statistics.median(per_pos_avg)

    pair_corrs = []
    for i in range(n_ep):
        for j in range(i + 1, n_ep):
            pair_corrs.append(pearson_r(ep_mat[i], ep_mat[j]))
    mean_r = sum(pair_corrs) / len(pair_corrs) if pair_corrs else 0.0

    # Revised target measurement subtracting local crowding/halo bias and inflating error to empirical scatter
    revised_flux = t_flux - median_bias
    revised_err = math.sqrt(t_ferr ** 2 + avg_rms ** 2)
    formal_snr = t_flux / max(1e-9, t_ferr)
    empirical_snr = revised_flux / max(1e-9, revised_err)
    correlated_flag = (mean_r >= 0.35) or (avg_rms > 1.5 * expected_uncorr_rms)

    return {
        "mode": "control_position_systematics_audit",
        "control_positions_M": m_pos,
        "epochs_E": n_ep,
        "mean_inter_epoch_correlation_r": round(mean_r, 4),
        "single_epoch_control_rms": round(sum(per_ep_rms) / n_ep, 3),
        "expected_uncorrelated_avg_rms": round(expected_uncorr_rms, 3),
        "observed_averaged_control_rms": round(avg_rms, 3),
        "local_median_background_bias": round(median_bias, 3),
        "roll_correlated_systematics_detected": correlated_flag,
        "formal_snr_before_controls": round(formal_snr, 2),
        "revised_flux_bias_corrected": round(revised_flux, 3),
        "revised_empirical_err": round(revised_err, 3),
        "revised_snr_after_controls": round(empirical_snr, 2),
    }


# ---------------------------------------------------------------------------
# 3. BIDIRECTIONAL POPULATION FIELD CENSUS + PROPER MOTION REJECTION
# ---------------------------------------------------------------------------

def cmd_field_census(args) -> dict:
    """
    Input JSON:
    {
      "target_id": "HSC_44261340",
      "fade_threshold_mag": 1.5,
      "sources": [
        {"id": "...", "delta_mag": 3.81, "snr_change": 25.0, "recentered_flux_recovery": 0.05}, ...
      ]
    }
    delta_mag > 0 means faded (bright->faint); delta_mag < 0 means brightened (faint->bright).
    """
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    thresh = float(doc.get("fade_threshold_mag", 1.5))
    sources = doc["sources"]
    n_tot = len(sources)

    pm_false_positives = []
    true_faders = []
    true_brighteners = []

    for s in sources:
        dmag = float(s["delta_mag"])
        snr = float(s.get("snr_change", 10.0))
        recov = float(s.get("recentered_flux_recovery", 0.0))
        if abs(dmag) >= thresh and snr >= 3.0:
            if recov >= 0.70:
                pm_false_positives.append(s["id"])
            elif dmag >= thresh:
                true_faders.append({"id": s["id"], "delta_mag": dmag})
            else:
                true_brighteners.append({"id": s["id"], "delta_mag": dmag})

    true_faders.sort(key=lambda x: -x["delta_mag"])
    fader_rate = len(true_faders) / max(1, n_tot)
    bright_rate = len(true_brighteners) / max(1, n_tot)
    if len(true_faders) == 1 and n_tot >= 100:
        verdict = "UNIQUE_POPULATION_OUTLIER"
    elif fader_rate >= 0.01 or len(true_brighteners) >= 2:
        verdict = "VARIABLE_RICH_POPULATION_CAUTION"
    else:
        verdict = "MODERATE_RARE_CANDIDATE"

    return {
        "mode": "bidirectional_field_census",
        "target_id": doc.get("target_id", "UNKNOWN"),
        "matched_peer_sources": n_tot,
        "fade_threshold_mag": thresh,
        "proper_motion_shifted_false_positives_rejected": len(pm_false_positives),
        "true_faders_count": len(true_faders),
        "true_brighteners_count": len(true_brighteners),
        "fader_population_rate": round(fader_rate, 5),
        "brightener_population_rate": round(bright_rate, 5),
        "top_true_faders": true_faders[:10],
        "verdict": verdict,
    }


# ---------------------------------------------------------------------------
# 4. DENSE PERIODIC LIGHT-CURVE FALSIFIER (PERIODOGRAM SWEEP)
# ---------------------------------------------------------------------------

def cmd_period_sweep(args) -> dict:
    """Tests trial periods P in [p_min, p_max] against sparse multi-epoch measurements."""
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    pts = [(float(p["mjd"]), float(p["mag"]), float(p["err"])) for p in doc["observations"]]
    if len(pts) < 4:
        return {"error": "Need at least 4 epoch measurements for periodicity falsification."}

    p_min = float(doc.get("p_min_days", args.p_min))
    p_max = float(doc.get("p_max_days", args.p_max))
    n_grid = int(doc.get("n_periods", args.n_periods))
    dof = max(1, len(pts) - 3)
    chi2_thresh = float(doc.get("chi2_threshold", dof * 3.0 + 6.0))

    t0 = pts[0][0]
    best_chi2 = 1e18
    best_p = None
    best_amp = 0.0
    fitting_count = 0

    # Log-spaced period grid covering short & multi-year periods evenly
    log_min, log_max = math.log(p_min), math.log(p_max)
    for k in range(n_grid):
        P = math.exp(log_min + (log_max - log_min) * k / max(1, n_grid - 1))
        w = 2.0 * math.pi / P
        # Weighted OLS for m(t) = c0 + c1*cos(w*dt) + c2*sin(w*dt)
        XtWX = [[0.0] * 3 for _ in range(3)]
        XtWy = [0.0] * 3
        for mjd, mag, err in pts:
            dt = mjd - t0
            wt = 1.0 / (err * err)
            row = [1.0, math.cos(w * dt), math.sin(w * dt)]
            for i in range(3):
                XtWy[i] += wt * row[i] * mag
                for j in range(3):
                    XtWX[i][j] += wt * row[i] * row[j]
        c0, c1, c2 = solve_3x3(XtWX, XtWy)
        chi2 = 0.0
        for mjd, mag, err in pts:
            dt = mjd - t0
            pred = c0 + c1 * math.cos(w * dt) + c2 * math.sin(w * dt)
            chi2 += ((mag - pred) / err) ** 2
        if chi2 <= chi2_thresh:
            fitting_count += 1
        if chi2 < best_chi2:
            best_chi2 = chi2
            best_p = P
            best_amp = 2.0 * math.hypot(c1, c2)  # peak-to-peak amplitude

    fit_frac = fitting_count / n_grid
    verdict = "PERIODIC_VARIABLE_RULED_OUT" if fitting_count == 0 else (
        "PERIODIC_VARIABLE_VIABLE_CAUTION" if fit_frac >= 0.05 else "SPARSE_PERIODIC_ALIAS_CHECK_NEEDED"
    )
    return {
        "mode": "dense_periodicity_falsifier",
        "observations_count": len(pts),
        "dof": dof,
        "trial_periods_tested": n_grid,
        "period_range_days": [p_min, p_max],
        "chi2_fit_threshold": round(chi2_thresh, 2),
        "fitting_periods_count": fitting_count,
        "fitting_periods_fraction": round(fit_frac, 4),
        "best_chi2": round(best_chi2, 3),
        "best_period_days": round(best_p, 2) if best_p else None,
        "best_peak_to_peak_amp_mag": round(best_amp, 3),
        "verdict": verdict,
    }


# ---------------------------------------------------------------------------
# 5. PLANCK BLACKBODY DUST-SHELL ENERGY-BALANCE FALSIFIER (JWST MIRI TEST)
# ---------------------------------------------------------------------------

def planck_b_nu(lam_um: float, T_k: float) -> float:
    """Planck function B_nu(T) in SI units (W / m^2 / Hz / sr)."""
    h = 6.62607015e-34
    c = 2.99792458e8
    k_b = 1.380649e-23
    nu = c / (lam_um * 1e-6)
    x = (h * nu) / (k_b * T_k)
    if x > 700.0:
        return 0.0
    return (2.0 * h * (nu ** 3) / (c ** 2)) / math.expm1(x)


def cmd_dust_energy_balance(args) -> dict:
    """
    Tests whether observed late-time mid-IR fluxes (e.g. 7.7 & 21.0 um) can hide a surviving
    star of luminosity L_pre_lsun inside a closed spherical warm dust shell.
    """
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    d_mpc = float(doc["distance_mpc"])
    l_pre = float(doc["l_pre_lsun"])
    l1, f1_ujy, e1_ujy = float(doc["lam1_um"]), float(doc["flux1_ujy"]), float(doc["err1_ujy"])
    l2, f2_ujy, e2_ujy = float(doc["lam2_um"]), float(doc["flux2_ujy"]), float(doc["err2_ujy"])

    # Fit blackbody temperature T in [60, 1500] K matching exact flux ratio f1/f2
    target_ratio = f1_ujy / f2_ujy
    best_T, best_err = 300.0, 1e18
    for t_step in range(60, 1501):
        b1 = planck_b_nu(l1, float(t_step))
        b2 = planck_b_nu(l2, float(t_step))
        if b2 <= 0:
            continue
        r = b1 / b2
        err = abs(math.log(max(1e-30, r)) - math.log(max(1e-30, target_ratio)))
        if err < best_err:
            best_err = err
            best_T = float(t_step)

    # Compute exact solid angle Omega = F_nu / (pi * B_nu) -> bolometric L_post = 4 * pi * d^2 * Omega * sigma * T^4 / pi
    # Since F_nu = Omega * B_nu and F_bol = (Omega / pi) * sigma * T^4 (for Lambertian blackbody sphere of solid angle Omega = pi*(R/d)^2):
    # Wait: F_nu_obs = pi * (R/d)^2 * B_nu(T), and L_bol = 4 * pi * R^2 * sigma * T^4 = 4 * d^2 * (F_nu_obs / B_nu(T)) * sigma * T^4!
    sigma_sb = 5.670374419e-8
    lsun_w = 3.828e26
    d_m = d_mpc * 3.085677581e22
    f2_si = f2_ujy * 1e-32  # 1 uJy = 1e-32 W / m^2 / Hz
    b2_fit = planck_b_nu(l2, best_T)
    l_post_w = 4.0 * (d_m ** 2) * (f2_si / b2_fit) * sigma_sb * (best_T ** 4)
    l_post_lsun = l_post_w / lsun_w

    # What flux at lam2 would a CLOSED spherical shell at T=best_T reradiating L_pre produce?
    pred_closed_f2_ujy = f2_ujy * (l_pre / max(1e-9, l_post_lsun))
    excess_sigma = (pred_closed_f2_ujy - f2_ujy) / max(1e-9, e2_ujy)
    collapse_ratio = l_pre / max(1e-9, l_post_lsun)

    return {
        "mode": "dust_shell_energy_balance_test",
        "distance_mpc": d_mpc,
        "l_pre_lsun": l_pre,
        "fitted_dust_temp_k": best_T,
        "implied_l_post_lsun": round(l_post_lsun, 1),
        "bolometric_collapse_factor": round(collapse_ratio, 2),
        "observed_lam2_flux_ujy": f2_ujy,
        "closed_shell_predicted_lam2_ujy": round(pred_closed_f2_ujy, 2),
        "closed_shell_rejection_sigma": round(excess_sigma, 1),
        "closed_spherical_warm_shell_ruled_out": excess_sigma >= 5.0 and collapse_ratio >= 2.5,
        "remaining_alternatives": [
            "Patchy/edge-on dusty torus beaming flux out of line of sight",
            "Very cold dust (<= 60 K) radiating beyond 21 um",
            "True bolometric collapse (failed supernova / direct collapse)",
        ],
    }


def main():
    ap = argparse.ArgumentParser(description="Archival scientific anomaly discovery & falsification suite (Skydex pattern).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_f = sub.add_parser("fade-screen", help="Multi-epoch flux screening with sentinel/flag filtering & 3-sigma fade floor.")
    p_f.add_argument("--input", required=True)

    p_c = sub.add_parser("control-positions", help="Matched control-position systematics & roll-correlation audit.")
    p_c.add_argument("--input", required=True)

    p_fc = sub.add_parser("field-census", help="Bidirectional peer-population census + proper-motion rejection.")
    p_fc.add_argument("--input", required=True)

    p_p = sub.add_parser("period-sweep", help="Dense trial-period light-curve falsifier.")
    p_p.add_argument("--input", required=True)
    p_p.add_argument("--p-min", type=float, default=100.0)
    p_p.add_argument("--p-max", type=float, default=5000.0)
    p_p.add_argument("--n-periods", type=int, default=400)

    p_d = sub.add_parser("dust-energy-balance", help="Planck blackbody mid-IR energy conservation test vs closed dust shell.")
    p_d.add_argument("--input", required=True)

    args = ap.parse_args()
    dispatch = {
        "fade-screen": cmd_fade_screen,
        "control-positions": cmd_control_positions,
        "field-census": cmd_field_census,
        "period-sweep": cmd_period_sweep,
        "dust-energy-balance": cmd_dust_energy_balance,
    }
    print(json.dumps(dispatch[args.cmd](args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
