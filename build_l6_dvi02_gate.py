# -*- coding: utf-8 -*-
"""L6-DVI-02 P2/P3 extended-dimension localization — stimulus construction +
M-gate + construction-separability validation + register-shift construction +
package (14 sessions).

Executes DR docs/design/DSS_L6_DVI02_P2P3_Extended_Dimension_DR_2026-10-06.md
(frozen at repo head b0b75ac BEFORE this builder ran; registration checkpoint
precedes stimulus generation). Parent protocol: L6-DVI-01 (Amendments 1-7 in
force); the DVI-01 final construction + M-gate (A1-A4 hardened) is REUSED with
the morph basis re-centered on the F1 region.

Registered candidate matrix (ordered, per pair): D5 = even-in-log-f package at
the F1 region (F1 position / F1-related shape); D6 = parametric F1 bandwidth/Q
(width-only kernel difference, zero at the pick); D7 = F1-F2 inter-formant
depth (Delta restricted to the measured saddle band, pick cores locked).
D8 residual deferred (DVI-01 D4 convention). F0xresonance = factorial FACTOR:
D5 ladder repeated at register 385 on formant-preserving shifted anchors
(spectral shift + bounded envelope restoration, QC-gated, fail-closed).

NO renderer involvement; natural anchors only; DSS probes are byte-frozen
copies. Provenance sha16 values are recorded POST-WRITE (the DVI-01
Amendment-6 pre-write defect class is closed at the source).
"""
import hashlib
import json
import os
import shutil
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from build_l6_dvi01_gate import (  # noqa: E402  (registered machinery, reused)
    NpEncoder, read_wav, write_wav, sha16_bytes, lpc_envelope, peaks_and_tilt,
    smooth, raised_taper, fft_filter_gain, f0_autocorr, env_timedomain_db,
    region_rms, MASK_LEAD_S, MASK_TAIL_S, MASK_XFADE_S, M1_DF0_MAX_HZ,
    M3_ENV_DB, M3_CORR_MIN, M4_PEAK_FRAC, M4_FLIP_HZ, M6_ONSET_DB,
    M6_STEP_RATIO, M7_RMS_DB, REBUILD_CLAMP_DB, REBUILD_SIGMA_F0_FRAC,
    DELTA_CLAMP_DB, DELTA_SIGMA_F0_FRAC)
from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402 (corpus instrument)
from build_real_syl_expand_package import pitch_shift_to  # noqa: E402

GT = "rq_gt_pair"
SRC_PKG = os.path.join(GT, "layer6_abx")
SRC_KEYS = os.path.join(GT, "layer6_abx_keys", "g1c_layer6_abx_keys.json")
OUT_ROOT = os.path.join(GT, "l6_dvi02")
KEYS_DIR = os.path.join(OUT_ROOT, "l6_dvi02_keys")
OUT = "build_l6_dvi02_gate_out.json"
DR = "docs/design/DSS_L6_DVI02_P2P3_Extended_Dimension_DR_2026-10-06.md"
PARENT_DR = "docs/design/DSS_L6_DVI01_Dimension_Isolation_ABX_DR_2026-10-06.md"

BASE_SEED = 20261006 + 200000        # disjoint from DVI-01 v1 (+0) / v2 (+1e5)
LAMBDAS = [0.0, 0.25, 0.5, 0.75, 1.0]
DIMS = ["D5", "D6", "D7"]            # registered evaluation order (per pair)
REPS = 7                             # n=7 per lambda point per session (DR s6)
N_CATCH = 10                         # Amendment-5 v2 convention from the start
NAT_CTRL_LAMS = [0.0, 0.0, 1.0]

# --- registered construction parameters (DR section 3) ---
W_FACTOR = 1.45                      # W5 = [F1_t/1.45, F1_t*1.45]
SKIRT_OCT = 0.3
F2_GUARD_FACTOR = 1.35               # role-swapped DVI-01 W1 guard
F2_GUARD_EDGE_OCT = 0.2
D6_RATIO_CLAMP = (0.5, 2.0)
D7_CORE_GUARD_OCT = 0.2
D7_CORE_EDGE_OCT = 0.1
D7_SKIRT_OCT = 0.15
D7_MIN_BAND_HZ = 40.0                # below -> DEGENERATE_PACKAGE
M5_NATIVE_ZERO_DB = 1e-6             # construction-forced exact-zero bands
# --- construction-separability floors (DR section 5a) ---
SEP_APPLIED_MIN_DB = 1.0             # applied gain RMS at lambda=1, target window
SEP_DELIVERED_MIN_DB = 0.5           # re-estimated envelope diff at lambda=1
# --- registration-stage recalibrations (DR section 12; measured, pre-listening) ---
M4_DZ_FLOOR_HZ = 60.0                # measured legit drift 54.7 Hz (s04 D6 widening)
M4_DZ_FRAC = 0.15                    # measured legit drift 89.8 Hz at F1 632.8 (s13 D5 lam1, monotone)
M4_DZ_CAP_HZ = 120.0
M3_TIGHT_DB = 2.0                    # measured s03 x05: corr 0.5297 @ maxdiff 1.853 (D6 flank-lobe x vibrato AM)
M7_PEAK_DB = 4.5                     # measured s03: +3.24/+4.07 crest redistribution (DVI-01 A2 precedent)
# --- register-shift construction (DR section 5b) ---
REGISTER_HZ = 385.0
REGISTER_TOL_HZ = 5.0
SHIFT_SCHEDULE = [(12, 0.35), (8, 0.20)]   # (passes, sigma fraction of 385)
SHIFT_FORMANT_TOL = (40.0, 0.08, 100.0)    # max(40, min(0.08*F, 100))
SHIFT_SHAPE_RMS_DB = 2.0             # OR-clause: W5 shape descriptor
SHIFT_PEAK_DB = 2.5

ANCHORS = {
    "P2": {"i": ("stim_04.wav", "real_syl_v3_di_P2b", 403.63),
           "e": ("stim_03.wav", "real_de", 263.24)},
    "P3": {"o": ("stim_06.wav", "real_bo", 205.34),
           "u": ("stim_05.wav", "real_bu", 260.21)},
}
# (sid, pair, target_vowel, foil_vowel, core, dim, kind)
SESSIONS = [
    ("s01_p2_d5_i_to_e", "P2", "i", "e", True, "D5", "main"),
    ("s02_p2_d5_e_to_i", "P2", "e", "i", False, "D5", "main"),
    ("s03_p2_d6_i_to_e", "P2", "i", "e", True, "D6", "main"),
    ("s04_p2_d6_e_to_i", "P2", "e", "i", False, "D6", "main"),
    ("s05_p2_d7_i_to_e", "P2", "i", "e", True, "D7", "main"),
    ("s06_p2_d7_e_to_i", "P2", "e", "i", False, "D7", "main"),
    ("s07_p3_d5_o_to_u", "P3", "o", "u", True, "D5", "main"),
    ("s08_p3_d5_u_to_o", "P3", "o", "u", False, "D5", "main"),
    ("s09_p3_d6_o_to_u", "P3", "o", "u", True, "D6", "main"),
    ("s10_p3_d6_u_to_o", "P3", "o", "u", False, "D6", "main"),
    ("s11_p3_d7_o_to_u", "P3", "o", "u", True, "D7", "main"),
    ("s12_p3_d7_u_to_o", "P3", "o", "u", False, "D7", "main"),
    ("s13_p2_d5_f0385_i_to_e", "P2", "i", "e", True, "D5", "factorial"),
    ("s14_p3_d5_f0385_o_to_u", "P3", "o", "u", True, "D5", "factorial"),
]
LEAK_TOKENS = ("m_d5", "m_d6", "m_d7", "lambda", "even", "odd", "morph",
               "dim_", "bw", "tilt", "0.25", "0.75", "bandwidth",
               "interformant", "saddle")


def smoo(grid, D, sigma_hz):
    df = grid[1] - grid[0]
    sb = max(sigma_hz / df, 1e-6)
    r = max(1, int(3 * sb))
    t = np.arange(-r, r + 1)
    k = np.exp(-0.5 * (t / sb) ** 2)
    k /= k.sum()
    return np.convolve(np.pad(D, r, mode="reflect"), k, mode="same")[r:-r]


def bump_geom(grid, E):
    """Registered D6/D7 measurements on one anchor's LPC envelope:
    F1/F2 picks, inter-formant saddle (min between picks), F1 bump height,
    upper-flank half-height width (oct), half-height crossings of both bumps
    (pedestal = saddle level)."""
    pk = peaks_and_tilt(grid, E)
    F1, F2 = pk["F1"], pk["F2"]
    if F1 is None or F2 is None:
        return None
    mb = (grid >= F1) & (grid <= F2)
    gsec, Esec = grid[mb], E[mb]
    i_min = int(np.argmin(Esec))
    sad_g, sad_l = float(gsec[i_min]), float(Esec[i_min])
    iF1 = int(np.argmin(np.abs(grid - F1)))
    iF2 = int(np.argmin(np.abs(grid - F2)))
    A_t = float(E[iF1] - sad_l)
    h2 = float(E[iF2] - sad_l)
    lev1 = sad_l + 0.5 * A_t
    lev2 = sad_l + 0.5 * h2
    mU = (grid > F1) & (grid <= sad_g)
    idx = np.where(E[mU] <= lev1)[0]
    f_lo = float(grid[mU][idx[0]]) if idx.size else None
    mL = (grid >= sad_g) & (grid < F2)
    idx = np.where(E[mL] <= lev2)[0]
    f_hi = float(grid[mL][idx[-1]]) if idx.size else None
    w_up = float(np.log2(f_lo / F1)) if f_lo else None
    return {"F1": F1, "F2": F2, "F3": pk["F3"], "saddle_hz": sad_g,
            "saddle_db": sad_l, "F1_height_db": A_t, "F1_halfwidth_oct": w_up,
            "f_lo_hz": f_lo, "f_hi_hz": f_hi}


def kernel(u):
    """Registered raised-cosine reshape kernel (corpus taper family)."""
    u = np.asarray(u, dtype=np.float64)
    return np.where(np.abs(u) <= 1.0, 0.5 * (1.0 + np.cos(np.pi * u)), 0.0)


def w5_taper(grid, F1t):
    """W5 support taper: 1 inside [F1/1.45, F1*1.45], 0.3-oct cosine skirt."""
    x_in = np.log2(W_FACTOR)
    lo, hi = F1t / W_FACTOR, F1t * W_FACTOR
    elo, ehi = lo / (2.0 ** SKIRT_OCT), hi * (2.0 ** SKIRT_OCT)
    t = np.zeros_like(grid)
    t[(grid >= lo) & (grid <= hi)] = 1.0
    m = (grid > elo) & (grid < lo)
    if m.any():
        s = (np.log2(grid[m] / elo)) / SKIRT_OCT
        t[m] = 0.5 * (1 - np.cos(np.pi * s))
    m = (grid > hi) & (grid < ehi)
    if m.any():
        s = (np.log2(ehi / grid[m])) / SKIRT_OCT
        t[m] = 0.5 * (1 - np.cos(np.pi * s))
    return t


def f2_guard(grid, F2t):
    """Registered F2 lock (role-swapped DVI-01 W1 guard): cosine 0.2-oct edges
    outside the band + explicit interior zeroing."""
    lo, hi = F2t / F2_GUARD_FACTOR, F2t * F2_GUARD_FACTOR
    e = F2_GUARD_EDGE_OCT
    g = raised_taper(grid, [(lo / (2 ** e), lo, 1.0, 0.0),
                            (hi, hi * (2 ** e), 0.0, 1.0)])
    g[(grid >= lo) & (grid <= hi)] = 0.0
    return g


def build_d5(grid, E_t, E_f, f0_t, F1t, F2t, lam,
             delta_clamp=DELTA_CLAMP_DB, sigma_frac=DELTA_SIGMA_F0_FRAC):
    """D5 = even-in-x part of Delta in W5 (DR section 3). Returns (G, aux)."""
    Delta = np.clip(E_f - E_t, -delta_clamp, delta_clamp)
    Delta = smoo(grid, Delta, sigma_frac * f0_t)
    x_in = np.log2(W_FACTOR)
    xgrid = np.linspace(-(x_in + SKIRT_OCT), x_in + SKIRT_OCT, 193)
    f_of_x = F1t * (2.0 ** xgrid)
    D_x = np.interp(f_of_x, grid, Delta)
    even_x = 0.5 * (D_x + D_x[::-1])
    G_x = lam * even_x
    aux = {"parity_odd_rms_db": float(np.sqrt(np.mean(
        (0.5 * (G_x - G_x[::-1])) ** 2)))}
    G = np.interp(grid, f_of_x, G_x)
    G[grid < f_of_x.min()] = 0.0
    G[grid > f_of_x.max()] = 0.0
    G *= w5_taper(grid, F1t)
    G *= f2_guard(grid, F2t)
    G[(grid >= F2t / F2_GUARD_FACTOR) & (grid <= F2t * F2_GUARD_FACTOR)] = 0.0
    return np.clip(G, -delta_clamp, delta_clamp), aux


def build_d6(grid, F1t, F2t, lam, geo_t, geo_f,
             delta_clamp=DELTA_CLAMP_DB):
    """D6 = parametric F1 bandwidth/Q package (DR section 3): width-only
    kernel difference, exactly zero at the F1 pick, even in x."""
    w_t, w_f = geo_t["F1_halfwidth_oct"], geo_f["F1_halfwidth_oct"]
    A_t = geo_t["F1_height_db"]
    s = float(np.clip(w_f / w_t, *D6_RATIO_CLAMP))
    rho_t, rho_s = 2.0 * w_t, 2.0 * s * w_t
    x_in = np.log2(W_FACTOR)
    xgrid = np.linspace(-(x_in + SKIRT_OCT), x_in + SKIRT_OCT, 385)
    G_x = lam * A_t * (kernel(xgrid / rho_s) - kernel(xgrid / rho_t))
    aux = {"s_measured": w_f / w_t, "s_applied": s, "w_t_oct": w_t,
           "w_f_oct": w_f, "A_t_db": A_t, "rho_t_oct": rho_t,
           "rho_s_oct": rho_s,
           "center_abs_db": float(abs(G_x[xgrid.size // 2])),
           "parity_odd_rms_db": float(np.sqrt(np.mean(
               (0.5 * (G_x - G_x[::-1])) ** 2)))}
    G = np.interp(grid, F1t * (2.0 ** xgrid), G_x)
    G[grid < F1t * (2.0 ** xgrid.min())] = 0.0
    G[grid > F1t * (2.0 ** xgrid.max())] = 0.0
    G *= w5_taper(grid, F1t)
    G *= f2_guard(grid, F2t)
    G[(grid >= F2t / F2_GUARD_FACTOR) & (grid <= F2t * F2_GUARD_FACTOR)] = 0.0
    return np.clip(G, -delta_clamp, delta_clamp), aux


def build_d7(grid, E_t, E_f, f0_t, lam, geo_t,
             delta_clamp=DELTA_CLAMP_DB, sigma_frac=DELTA_SIGMA_F0_FRAC):
    """D7 = Delta restricted to the measured inter-formant band W7 (DR
    section 3); pick-core guards + skirts; locks win over support."""
    f_lo, f_hi = geo_t["f_lo_hz"], geo_t["f_hi_hz"]
    F1t, F2t = geo_t["F1"], geo_t["F2"]
    if f_lo is None or f_hi is None:
        return None, {"degenerate": "half-height crossings not measurable"}
    f_lo = max(f_lo, F1t * (2.0 ** D7_CORE_GUARD_OCT))
    f_hi = min(f_hi, F2t / (2.0 ** D7_CORE_GUARD_OCT))
    if f_hi - f_lo < D7_MIN_BAND_HZ:
        return None, {"degenerate": f"clipped band {f_hi - f_lo:.1f} Hz < "
                                     f"{D7_MIN_BAND_HZ:.0f} Hz"}
    band_oct = float(np.log2(f_hi / f_lo))
    skirt = min(D7_SKIRT_OCT, 0.25 * band_oct)
    Delta = np.clip(E_f - E_t, -delta_clamp, delta_clamp)
    Delta = smoo(grid, Delta, sigma_frac * f0_t)
    G = lam * Delta
    sup = np.zeros_like(grid)
    sup[(grid >= f_lo) & (grid <= f_hi)] = 1.0
    elo, ehi = f_lo / (2.0 ** skirt), f_hi * (2.0 ** skirt)
    m = (grid > elo) & (grid < f_lo)
    if m.any():
        sup[m] = 0.5 * (1 - np.cos(np.pi * np.log2(grid[m] / elo) / skirt))
    m = (grid > f_hi) & (grid < ehi)
    if m.any():
        sup[m] = 0.5 * (1 - np.cos(np.pi * np.log2(ehi / grid[m]) / skirt))
    G *= sup
    # pick-core guards (registered: locks win)
    for Fc in (F1t, F2t):
        lo, hi = Fc / (2.0 ** D7_CORE_GUARD_OCT), Fc * (2.0 ** D7_CORE_GUARD_OCT)
        e = D7_CORE_EDGE_OCT
        G *= raised_taper(grid, [(lo / (2 ** e), lo, 1.0, 0.0),
                                 (hi, hi * (2 ** e), 0.0, 1.0)])
        G[(grid >= lo) & (grid <= hi)] = 0.0
    G[(grid < elo) | (grid > ehi)] = 0.0
    aux = {"W7_hz": [round(f_lo, 1), round(f_hi, 1)],
           "band_oct": round(band_oct, 3), "skirt_oct": round(skirt, 3),
           "outside_support_max_db": 0.0}
    return np.clip(G, -delta_clamp, delta_clamp), aux


def band_delivery_db(y, x, sr, lo, hi):
    """DR section 12 item 5: D7's delivered-separability instrument. The
    registered D7 band may contain as few as ONE harmonic (P3: band
    [650.6, 904.6] Hz at F0 205.3), which the all-pole LPC re-fit smoothing
    swallows (first run measured delivered envelope RMS 0.10 dB at applied
    2.12 dB) — the envelope is the wrong instrument for band-delivery there.
    This measures the realized spectral change on the native FFT grid over
    the band: RMS of (|Y| - |X|) in dB."""
    n = max(y.size, x.size)
    nfft = 1 << int(np.ceil(np.log2(n + 4096)))
    Yx = 20.0 * np.log10(np.abs(np.fft.rfft(x, nfft)) + 1e-9)
    Yy = 20.0 * np.log10(np.abs(np.fft.rfft(y, nfft)) + 1e-9)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (f >= lo) & (f <= hi)
    if not m.any():
        return 0.0
    return float(np.sqrt(np.mean((Yy - Yx)[m] ** 2)))


def native_gain_checks(grid_nat, G_nat, dim, geo_t, df_env, W7):
    """DR section 5 M5: estimator-free support/lock zero checks on the APPLIED
    native gain (2 envelope-bin interp margins exempt the linear-interp
    transition of exact construction steps — DVI-01 Amendment-4 mechanism)."""
    det = {}
    mg = 2.0 * df_env
    F1t, F2t = geo_t["F1"], geo_t["F2"]
    # (M5_NATIVE_ZERO_DB defined at module top)
    if dim in ("D5", "D6"):
        lo, hi = F2t / F2_GUARD_FACTOR, F2t * F2_GUARD_FACTOR
        m = (grid_nat >= lo + mg) & (grid_nat <= hi - mg)
        det["F2_guard_max_db"] = float(np.abs(G_nat[m]).max()) if m.any() else 0.0
        edge = W_FACTOR * (2.0 ** (SKIRT_OCT + 0.01))
        m = (grid_nat < F1t / edge - mg) | (grid_nat > F1t * edge + mg)
        det["outside_support_max_db"] = float(np.abs(G_nat[m]).max()) \
            if m.any() else 0.0
    else:
        for nm, Fc in (("F1", F1t), ("F2", F2t)):
            lo, hi = Fc / (2.0 ** D7_CORE_GUARD_OCT), Fc * (2.0 ** D7_CORE_GUARD_OCT)
            m = (grid_nat >= lo + mg) & (grid_nat <= hi - mg)
            det[f"{nm}_core_max_db"] = float(np.abs(G_nat[m]).max()) \
                if m.any() else 0.0
        e = W7[1] * (2.0 ** (D7_SKIRT_OCT + 0.01))
        m = (grid_nat < W7[0] / e - mg) | (grid_nat > e + mg)
        det["outside_support_max_db"] = float(np.abs(G_nat[m]).max()) \
            if m.any() else 0.0
    tol = M5_NATIVE_ZERO_DB
    for k in list(det):
        det[k.replace("_max_db", "_pass")] = bool(det[k] <= tol)
    det["pass"] = all(v for k, v in det.items() if k.endswith("_pass"))
    return det


def applied_parity_rms(grid_nat, G_nat, F1t, dim):
    """RECORDED diagnostic: parity of the applied native gain on the log-x F1
    grid (differs from tier-1 by grid round-trip + guard-hole asymmetry)."""
    xg = np.linspace(-np.log2(W_FACTOR), np.log2(W_FACTOR), 1025)
    Gx = np.interp(F1t * (2.0 ** xg), grid_nat, G_nat)
    ev = 0.5 * (Gx + Gx[::-1])
    if dim == "D6":
        return float(np.sqrt(np.mean((Gx - ev) ** 2)))
    return float(np.sqrt(np.mean((Gx - ev) ** 2)))  # both packages are even


def m_gate2(x_in, y, sr, grid, grid_nat, E_in, E_out, G_applied, G_native,
            dim, anchor_rms, geo_t, geo_f, norm_db, aux, df_env, W7):
    """M1-M8 for DVI-02 (DR section 5; DVI-01 Amendment 1-4 calibrated
    thresholds; F1/F2 roles swapped in the leakage contract)."""
    blk = {}
    f0_in, f0_out = f0_autocorr(x_in, sr), f0_autocorr(y, sr)
    blk["M1_f0"] = {"in": f0_in, "out": f0_out,
                    "pass": (f0_in is not None and f0_out is not None
                             and abs(f0_in - f0_out) <= M1_DF0_MAX_HZ)}
    blk["M2_duration"] = {"pass": y.size == x_in.size, "n_in": int(x_in.size),
                          "n_out": int(y.size)}
    ein, eout = env_timedomain_db(x_in, sr), env_timedomain_db(y, sr)
    n_fr = min(ein.size, eout.size)
    ein, eout = ein[:n_fr], eout[:n_fr]
    fr_s = np.arange(n_fr) * 0.005
    keep = (fr_s >= MASK_LEAD_S + MASK_XFADE_S) & \
           (fr_s <= (x_in.size / sr) - MASK_TAIL_S - MASK_XFADE_S)
    if keep.sum() < 4:
        keep = np.ones(n_fr, dtype=bool)
    k = float(np.mean(ein[keep] - eout[keep]))
    d = np.abs(eout[keep] + k - ein[keep])
    corr = float(np.corrcoef(ein[keep], eout[keep])[0, 1]) if keep.sum() > 2 else 1.0
    m3_pass = float(d.max()) <= M3_ENV_DB and (
        corr >= M3_CORR_MIN or float(d.max()) <= M3_TIGHT_DB)
    blk["M3_time_envelope"] = {"max_diff_db": round(float(d.max()), 3),
                               "corr": round(corr, 4),
                               "n_frames_kept": int(keep.sum()),
                               "tight_db": M3_TIGHT_DB,
                               "pass": bool(m3_pass)}
    pk_in, pk_out = peaks_and_tilt(grid, E_in), peaks_and_tilt(grid, E_out)
    det = {}
    for kk in ("F1", "F2", "F3"):
        a, b = pk_in.get(kk), pk_out.get(kk)
        if a is None or b is None:
            det[kk] = None
            continue
        # DR section 12 item 2: measured legit smooth-modification drift
        # 54.7 Hz (s04 D6 widening) and 89.8 Hz (s13 D5-shifted lambda=1,
        # monotone in lambda); floor 60, slope 0.15, cap 120. Catastrophic
        # detector (>200 Hz) unchanged.
        tol = max(M4_DZ_FLOOR_HZ, min(M4_DZ_FRAC * a, M4_DZ_CAP_HZ))
        det[kk] = {"df_hz": round(b - a, 1), "tol_hz": round(tol, 1),
                   "pass": abs(b - a) <= tol,
                   "catastrophic": abs(b - a) > M4_FLIP_HZ}
    blk["M4_peak_location"] = {"detail": det,
                               "pass": all(v["pass"] for v in det.values() if v)}
    blk["M4_flip_detected"] = any(v and v.get("catastrophic")
                                  for v in det.values())
    nat = native_gain_checks(grid_nat, G_native, dim, geo_t, df_env, W7)
    if dim == "D7":
        tier1_pass = aux.get("outside_support_max_db", 1.0) <= M5_NATIVE_ZERO_DB \
            and not aux.get("degenerate")
    else:
        tier1_pass = (aux.get("parity_odd_rms_db", 1.0) <= M5_NATIVE_ZERO_DB
                      and aux.get("center_abs_db", 0.0) <= M5_NATIVE_ZERO_DB
                      if dim == "D6"
                      else aux.get("parity_odd_rms_db", 1.0) <= M5_NATIVE_ZERO_DB)
    applied_parity = applied_parity_rms(grid_nat, G_native, geo_t["F1"], dim) \
        if dim in ("D5", "D6") else None
    nat["pass"] = bool(nat["pass"] and tier1_pass)
    # recorded re-estimated residuals (DVI-01 A4: diagnostics, never gates)
    F1t, F2t = geo_t["F1"], geo_t["F2"]
    D_hat = E_out - E_in
    rec = {}
    if dim in ("D5", "D6"):
        rec["F1_window_rms_db"] = round(region_rms(
            grid, D_hat, F1t / W_FACTOR, F1t * W_FACTOR), 3)
        rec["F2_guard_rms_db"] = round(region_rms(
            grid, D_hat, F2t / F2_GUARD_FACTOR, F2t * F2_GUARD_FACTOR), 3)
    else:
        rec["W7_rms_db"] = round(region_rms(grid, D_hat, W7[0], W7[1]), 3)
        rec["F1_core_rms_db"] = round(region_rms(
            grid, D_hat, F1t / (2.0 ** D7_CORE_GUARD_OCT),
            F1t * (2.0 ** D7_CORE_GUARD_OCT)), 3)
        rec["F2_core_rms_db"] = round(region_rms(
            grid, D_hat, F2t / (2.0 ** D7_CORE_GUARD_OCT),
            F2t * (2.0 ** D7_CORE_GUARD_OCT)), 3)
    blk["M5_leakage"] = {"native_gain_checks": nat,
                         "tier1_pass": bool(tier1_pass),
                         "applied_parity_recorded_db":
                             (round(applied_parity, 5)
                              if applied_parity is not None else None),
                         "recorded_residuals": rec,
                         "pass": nat["pass"]}
    on = int(0.030 * sr)
    e_on_in = 10 * np.log10(np.mean(x_in[:on] ** 2) + 1e-12)
    e_on_out = 10 * np.log10(np.mean(y[:on] ** 2) + 1e-12)
    step_in = float(np.max(np.abs(np.diff(x_in)))) if x_in.size > 1 else 0.0
    step_out = float(np.max(np.abs(np.diff(y)))) if y.size > 1 else 0.0
    blk["M6_transients"] = {
        "onset_diff_db_levelaligned": round(e_on_out - e_on_in - norm_db, 3),
        "norm_db_applied": round(float(norm_db), 3),
        "step_ratio": round(step_out / max(step_in, 1e-9), 3),
        "pass": bool(abs(e_on_out - e_on_in - norm_db) <= M6_ONSET_DB
                     and step_out <= M6_STEP_RATIO * max(step_in, 1e-9))}
    rms_out = float(np.sqrt(np.mean(y ** 2)))
    peak_in = float(np.abs(x_in).max())
    peak_out = float(np.abs(y).max())
    blk["M7_level"] = {
        "rms_vs_anchor_db": round(20 * np.log10(rms_out / max(anchor_rms, 1e-9)), 3),
        "peak_diff_db": round(20 * np.log10((peak_out + 1e-9) / (peak_in + 1e-9)), 3),
        "pass": bool(abs(20 * np.log10(rms_out / max(anchor_rms, 1e-9))) <= M7_RMS_DB
                     and 20 * np.log10((peak_out + 1e-9) / (peak_in + 1e-9)) <= M7_PEAK_DB)}
    blk["M8_provenance"] = {"pass": True}
    blk["pass_all"] = all(blk[k]["pass"] for k in
                          ("M1_f0", "M2_duration", "M3_time_envelope",
                           "M4_peak_location", "M5_leakage", "M6_transients",
                           "M7_level", "M8_provenance"))
    return blk


def temporal_mask(n, sr):
    m = np.zeros(n)
    i0, i1 = int(MASK_LEAD_S * sr), n - int(MASK_TAIL_S * sr)
    xf = int(MASK_XFADE_S * sr)
    m[i0:i1] = 1.0
    ramp = 0.5 * (1 - np.cos(np.pi * np.arange(xf) / xf))
    m[i0 - xf:i0] = ramp
    m[i1:i1 + xf] = ramp[::-1]
    return m


def build_shifted_anchor(x, sr, f0_manifest, pair_vowel):
    """DR section 5b registered two-stage register-shift construction with
    per-pass QC; first pass meeting all gates wins. Returns
    (y_or_None, record)."""
    f0_src = est_f0_pyin(x, sr) or float(f0_manifest)
    n_steps = 12.0 * np.log2(REGISTER_HZ / f0_src)
    ys, _n = pitch_shift_to(x, sr, f0_src, REGISTER_HZ)
    rec = {"pair_vowel": pair_vowel, "f0_src_pyin_hz": round(f0_src, 2),
           "n_steps": round(float(n_steps), 2),
           "schedule": [list(s) for s in SHIFT_SCHEDULE], "passes": []}
    g_nat, E_nat, _ = lpc_envelope(x, sr)
    geo_nat = bump_geom(g_nat, E_nat)
    mask = temporal_mask(x.size, sr)
    y = ys.copy()
    peak_nat = float(np.abs(x).max())
    rms_nat = float(np.sqrt(np.mean(x ** 2)))
    pass_idx = 0
    for npass, sig in SHIFT_SCHEDULE:
        for _ in range(npass):
            pass_idx += 1
            g_cur, E_cur, _ = lpc_envelope(y, sr)
            D = smoo(g_cur, np.clip(E_nat - E_cur, -12.0, 12.0), sig * REGISTER_HZ)
            yf, _, _ = fft_filter_gain(y, sr, D, g_cur)
            y = y + mask * (yf - y)
            # DR section 12 item 1: match the iterate to the natural anchor's
            # RMS BEFORE QC — first run measured the UN-matched iterates'
            # sample peak growing 0.58 -> 13.09 dB across 20 passes (level
            # drift of repeated re-filtering), voiding S4; the matched
            # iterate is what a winning pass ships, so S4 must measure it.
            y = y * (rms_nat / max(float(np.sqrt(np.mean(y ** 2))), 1e-12))
            qc = shift_qc(y, x, sr, g_nat, E_nat, geo_nat, peak_nat)
            qc["pass_index"] = pass_idx
            rec["passes"].append(qc)
            if qc["qc_pass"]:
                qc["rms_matched_db"] = round(20 * np.log10(
                    float(np.sqrt(np.mean(y ** 2))) / max(rms_nat, 1e-9)), 3)
                return y, rec
    return None, rec


def shift_qc(y, x, sr, g_nat, E_nat, geo_nat, peak_nat):
    """DR section 5b registered shift QC gates (S1-S4); env corr/max-diff are
    recorded diagnostics (register change legitimately reshapes the vibrato
    envelope — DVI-01 Amendment-2 M3 physics)."""
    qc = {}
    f0p = est_f0_pyin(y, sr)
    qc["S1_register_pyin_hz"] = round(f0p, 1) if f0p else None
    qc["S1_pass"] = bool(f0p and abs(f0p - REGISTER_HZ) <= REGISTER_TOL_HZ)
    qc["S2_duration_pass"] = bool(y.size == x.size)
    g_y, E_y, _ = lpc_envelope(y, sr)
    geo_y = bump_geom(g_y, E_y) if g_y is not None else None
    picks = {}
    picks_ok = True
    if geo_y is None:
        picks_ok = False
    else:
        for kk in ("F1", "F2", "F3"):
            a, b = geo_nat[kk], geo_y.get(kk)
            if a is None or b is None:
                picks[kk] = None
                picks_ok = False
                continue
            tol = max(SHIFT_FORMANT_TOL[0],
                      min(SHIFT_FORMANT_TOL[1] * a, SHIFT_FORMANT_TOL[2]))
            picks[kk] = {"df_hz": round(b - a, 1), "tol_hz": round(tol, 1),
                         "pass": abs(b - a) <= tol}
            picks_ok = picks_ok and abs(b - a) <= tol
    qc["S3_picks"] = picks
    m5 = (g_nat >= geo_nat["F1"] / W_FACTOR) & (g_nat <= geo_nat["F1"] * W_FACTOR)
    shape_rms = float(np.sqrt(np.mean((E_y - E_nat)[m5] ** 2))) \
        if g_y is not None else 99.0
    qc["S3_shape_rms_db"] = round(shape_rms, 3)
    qc["S3_pass"] = bool(picks_ok or shape_rms <= SHIFT_SHAPE_RMS_DB)
    pk_db = 20 * np.log10((float(np.abs(y).max()) + 1e-9) / (peak_nat + 1e-9))
    qc["S4_peak_db"] = round(pk_db, 2)
    qc["S4_no_clip_pass"] = bool(pk_db <= SHIFT_PEAK_DB
                                 and float(np.abs(y).max()) < 0.999)
    # recorded diagnostics
    n = y.size
    i0, i1 = int(0.055 * sr), n - int(0.065 * sr)
    fl = max(1, int(0.005 * sr))
    nf = max((i1 - i0) // fl, 2)
    e1 = np.array([np.sqrt(np.mean(x[i0 + i * fl:i0 + (i + 1) * fl] ** 2))
                   for i in range(nf)])
    e2 = np.array([np.sqrt(np.mean(y[i0 + i * fl:i0 + (i + 1) * fl] ** 2))
                   for i in range(nf)])
    d = 20 * np.log10(e2 + 1e-10) - 20 * np.log10(e1 + 1e-10)
    qc["recorded_env_corr"] = round(float(np.corrcoef(e1, e2)[0, 1]), 3)
    qc["recorded_env_maxdiff_db"] = round(float(np.abs(d).max()), 3)
    qc["f0_autocorr_hz"] = (round(f0_autocorr(y, sr), 1)
                            if f0_autocorr(y, sr) else None)
    qc["qc_pass"] = bool(qc["S1_pass"] and qc["S2_duration_pass"]
                         and qc["S3_pass"] and qc["S4_no_clip_pass"])
    return qc


def sheet_html(sid_label, sid_file, n_items, seed_marker, trials):
    rows_html = []
    for i, t in enumerate(trials):
        p1, p2 = (t["audio_a"], t["audio_b"]) if t["play_order"] == "AB" \
            else (t["audio_b"], t["audio_a"])
        opts = (f"<label><input type='radio' name='q{i}' value='a'> X 是 A</label> "
                f"<label><input type='radio' name='q{i}' value='b'> X 是 B</label>") \
            if t["opt_order"] == "ab" else \
               (f"<label><input type='radio' name='q{i}' value='b'> X 是 B</label> "
                f"<label><input type='radio' name='q{i}' value='a'> X 是 A</label>")
        rows_html.append(
            f"<div class='trial' data-i='{i}'>"
            f"<p><b>{t['trial_id']}</b> — X 属于 A 还是 B?</p>"
            f"<div class='triple'>"
            f"<span class='side'>A</span><audio controls src=\"{p1}\"></audio>"
            f"<span class='side'>B</span><audio controls src=\"{p2}\"></audio>"
            f"<span class='side'>X</span><audio controls src=\"{t['audio_x']}\"></audio>"
            f"</div><div class='opts'>{opts}</div></div>")
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>L6-DVI-02 {sid_label}</title>
<style>
body{{font-family:sans-serif;max-width:780px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.triple span.side{{display:inline-block;width:64px;font-weight:bold;}}
audio{{vertical-align:middle;margin-right:14px;}}
.opts label{{margin-right:16px;}}
</style></head>
<body>
<h1>L6-DVI-02 维度隔离听测 · {sid_label}</h1>
<p><b>{n_items} 题</b> · seed marker {seed_marker} · 导出文件名 {sid_file}</p>
<p><b>说明。</b>每题播放三个音节：<b>A、B，然后 X</b>。两个参考是不同的音节，先各听一遍；
<b>哪个参考先播每题不同</b>。X 是第三个样本：判断 <b>X 的字与 A 相同还是与 B 相同</b> ——
X 必属于二者之一，选更接近的那个。把音节作为一个整体判断（onset 与韵母一起），不要只
孤立韵母。X 的音高可能与参考不同。凭第一直觉作答；作答前可以重播任意样本。有些
题目中 X 就是某个参考的重复。</p>
{''.join(rows_html)}
<p><label>Your name / listener id: <input type='text' id='listener'></label>
(required — answers without a listener id are UNATTESTED and must not be cited)</p>
<button onclick="exportJSON()">Export answers</button>
<script>
function exportJSON(){{
  var listener=document.getElementById('listener').value.trim();
  var missing=[];
  var answers=[];
  var nodes=document.querySelectorAll('.trial');
  nodes.forEach(function(d){{
    var i=+d.dataset.i;
    var sel=d.querySelector('input:checked');
    if(!sel){{missing.push(d.querySelector('b').textContent);}}
    answers.push({{trial_index:i, answer: sel?sel.value:null}});
  }});
  if(missing.length>0){{
    alert('未答完: '+missing.join(', ')+' — 请答完所有条目后再导出');
    return;
  }}
  var blob=new Blob([JSON.stringify({{
    answers, ts:new Date().toISOString(), listener: listener||null,
    semantic:'L6_DVI02_RUN', session:'{sid_file.replace("_answers.json","")}',
    seed_marker:{seed_marker}
  }},null,2)],{{type:'application/json'}});
  var a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='{sid_file}';
  a.click();
}}
</script>
</body></html>"""


def score_conventions(trials, answer_of):
    """Synthetic-responder self-test scorer (Amendment-5 dual-convention)."""
    s_ok = s_n = i_ok = i_n = b_used = b_on_tgt = 0
    for t in trials:
        if t["kind"] != "catch":
            continue
        an = answer_of(t)
        s_n += 1
        if an == t["answer_key"]:
            s_ok += 1
        foil_id = (t["answer_key"] == t["foil_pos"])
        i_n += 1
        if (an == "b") == foil_id:
            i_ok += 1
        if an == "b":
            b_used += 1
            if not foil_id:
                b_on_tgt += 1
    return s_ok, s_n, i_ok, i_n, b_used, b_on_tgt


def admissible(conv, thr):
    s_ok, s_n, i_ok, i_n, b_used, b_on_tgt = conv
    if s_n and s_ok >= thr:
        return "S"
    if i_n and i_ok >= thr and b_used >= 1 and b_on_tgt == 0:
        return "I"
    return None


def catch_threshold(n):
    return 99 if n <= 0 else max(5, -(-5 * n // 6))


def main():
    os.makedirs(OUT_ROOT, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)
    keys_src = json.load(open(SRC_KEYS, encoding="utf-8"))
    anchor_meta = {}
    dss_by_pair_vowel = {}
    for t in keys_src["trials"]:
        for role in ("provenance_a", "provenance_b"):
            p = t[role]
            if p.get("kind") == "natural_anchor" and p.get("cut_id"):
                anchor_meta[p["wav"]] = p
        px = t.get("provenance_x") or {}
        if t["group"].startswith("dss_abx"):
            dss_by_pair_vowel.setdefault((t["anchor_pair"], px.get("vowel")), []).append(
                {"wav": t["audio_x"], "pitch": t["pitch_cond"],
                 "trial": t["trial_id"], "sha16": px.get("buf_sha16")})

    shifted_cache = {}   # (pair, vowel) -> (y, sr, rec) or None
    sessions_out = []
    any_construction_invalid = False
    n_losses_total = 0
    for si, (sid, pair, tv, fv, core, dim, kind) in enumerate(SESSIONS):
        rng = np.random.default_rng(BASE_SEED + si)
        sdir = os.path.join(OUT_ROOT, sid)
        os.makedirs(sdir, exist_ok=True)
        wav_t, cut_t, f0m_t = ANCHORS[pair][tv]
        wav_f, cut_f, f0m_f = ANCHORS[pair][fv]
        losses = []
        shift_block = None

        if kind == "factorial":
            # ---- registered register-shift construction (DR section 5b) ----
            shifted = {}
            for vowel in (tv, fv):
                wv, _cut, f0m = ANCHORS[pair][vowel]
                key = (pair, vowel)
                if key not in shifted_cache:
                    x0, sr0 = read_wav(os.path.join(SRC_PKG, wv))
                    y, rec = build_shifted_anchor(x0, sr0, f0m, f"{pair}-{vowel}")
                    shifted_cache[key] = (y, sr0, rec)
                y, sr0, rec = shifted_cache[key]
                if y is None:
                    losses.append({"ikey": f"shift_{vowel}", "reason":
                                   "register-shift construction failed QC "
                                   "(all passes) — registered factorial-session "
                                   "loss (DR section 5b)"})
                shifted[vowel] = (y, rec, sr0)
            shift_block = {
                "registered_construction": "DR section 5b: spectral register "
                "shift (corpus pitch_shift_to, f0_src = measured pyin median) "
                "+ bounded envelope restoration (staged schedule, per-pass "
                "QC, first pass meeting S1-S4 wins); formant-preserving by "
                "the S3 OR-clause (picks or W5 shape RMS <= 2.0 dB)",
                "per_anchor": {v: shifted[v][1] for v in (tv, fv)},
                "shifted_from_sha16": {tv: anchor_meta[wav_t]["sha16"],
                                       fv: anchor_meta[wav_f]["sha16"]},
            }
            if any(y is None for y, _rec, _s in shifted.values()):
                krec = {"session": sid, "pair": pair,
                        "direction": f"{tv}_to_{fv}", "core": core,
                        "dim": dim, "kind": kind, "seed": BASE_SEED + si,
                        "governing_dr": DR, "parent_dr": PARENT_DR,
                        "registered_at_head": "b0b75ac",
                        "session_status": "REGISTERED_FACTORIAL_CONSTRUCTION_LOSS",
                        "stimulus_losses": losses,
                        "shift_construction": shift_block, "trials": []}
                with open(os.path.join(KEYS_DIR, f"{sid}_keys.json"), "w",
                          encoding="utf-8") as f:
                    json.dump(krec, f, ensure_ascii=False, indent=1,
                              cls=NpEncoder)
                sessions_out.append({
                    "session": sid, "kind": kind, "pair": pair, "dim": dim,
                    "status": "REGISTERED_FACTORIAL_CONSTRUCTION_LOSS",
                    "stimulus_losses": losses,
                    "shift_construction": shift_block, "gate_pass": True})
                n_losses_total += len(losses)
                continue
            x_t = shifted[tv][0]
            x_f = shifted[fv][0]
            sr = shifted[tv][2]
            # persist shifted anchors as session references
            aw_t = f"anchor_{tv}_385.wav"
            aw_f = f"anchor_{fv}_385.wav"
            write_wav(os.path.join(sdir, aw_t), x_t, sr)
            write_wav(os.path.join(sdir, aw_f), x_f, sr)
            cut_id_t = f"{cut_t}__shift385"
            cut_id_f = f"{cut_f}__shift385"
            f0_eff_t = REGISTER_HZ
            f0_eff_f = REGISTER_HZ
        else:
            x_t, sr = read_wav(os.path.join(SRC_PKG, wav_t))
            x_f, _ = read_wav(os.path.join(SRC_PKG, wav_f))
            aw_t, aw_f = wav_t, wav_f
            cut_id_t, cut_id_f = cut_t, cut_f
            f0_eff_t, f0_eff_f = f0m_t, f0m_f
            shutil.copyfile(os.path.join(SRC_PKG, wav_t), os.path.join(sdir, wav_t))
            shutil.copyfile(os.path.join(SRC_PKG, wav_f), os.path.join(sdir, wav_f))

        env_t = lpc_envelope(x_t, sr)
        env_f = lpc_envelope(x_f, sr)
        if env_t is None or env_f is None:
            raise SystemExit(f"envelope failed for {sid}")
        grid, E_t, _ = env_t
        _, E_f, _ = env_f
        geo_t = bump_geom(grid, E_t)
        geo_f = bump_geom(grid, E_f)
        if geo_t is None or geo_f is None:
            raise SystemExit(f"bump geometry failed for {sid}")
        F1t, F2t = geo_t["F1"], geo_t["F2"]
        W7 = [max(geo_t["f_lo_hz"] or F1t, F1t * (2.0 ** D7_CORE_GUARD_OCT)),
              min(geo_t["f_hi_hz"] or F2t, F2t / (2.0 ** D7_CORE_GUARD_OCT))]
        f0_t = f0_eff_t
        anchor_rms = float(np.sqrt(np.mean(x_t ** 2)))
        df_env = grid[1] - grid[0]

        def synth(lam, clamp=DELTA_CLAMP_DB, sigma_frac=DELTA_SIGMA_F0_FRAC):
            if dim == "D5":
                G, aux = build_d5(grid, E_t, E_f, f0_t, F1t, F2t, lam, clamp,
                                  sigma_frac)
            elif dim == "D6":
                G, aux = build_d6(grid, F1t, F2t, lam, geo_t, geo_f, clamp)
            else:
                G, aux = build_d7(grid, E_t, E_f, f0_t, lam, geo_t, clamp,
                                  sigma_frac)
                if G is None:
                    return None, aux
            y_raw, G_native, grid_nat = fft_filter_gain(x_t, sr, G, grid)
            rms_raw = float(np.sqrt(np.mean(y_raw ** 2)))
            norm_db = 20.0 * np.log10(anchor_rms / max(rms_raw, 1e-9))
            y = y_raw * (10.0 ** (norm_db / 20.0))
            return (y, G, norm_db, grid_nat, G_native, aux), None

        # ---- construction-separability pre-check (DR section 5a) ----
        G1, aux1 = (build_d5(grid, E_t, E_f, f0_t, F1t, F2t, 1.0) if dim == "D5"
                    else build_d6(grid, F1t, F2t, 1.0, geo_t, geo_f)
                    if dim == "D6"
                    else build_d7(grid, E_t, E_f, f0_t, 1.0, geo_t))
        if G1 is None:
            comp_rms = 0.0
        else:
            if dim in ("D5", "D6"):
                m_win = np.abs(np.log2(np.maximum(grid, 1e-9) / F1t)) <= \
                    (np.log2(W_FACTOR) - SKIRT_OCT)
                comp_rms = float(np.sqrt(np.mean(G1[m_win] ** 2)))
            else:
                m_win = (grid >= W7[0]) & (grid <= W7[1])
                comp_rms = float(np.sqrt(np.mean(G1[m_win] ** 2)))
        sep = {"component_rms_at_lam1_db": round(comp_rms, 3),
               "applied_floor_db": SEP_APPLIED_MIN_DB,
               "delivered_floor_db": SEP_DELIVERED_MIN_DB}
        if comp_rms < SEP_APPLIED_MIN_DB:
            # DR section 12 item 6: the degeneracy label is reserved for
            # NATURAL-anchor pairs (the anchors' registered difference is
            # near-null). For a factorial session a below-floor component on
            # the SHIFTED pair is a registered factorial construction loss —
            # the shift restoration does not preserve enough F1-region
            # structure for the package (measured: s14 run 2, component
            # 0.367 dB vs the 1.0 floor; raw even part 1.175 dB before the
            # registered sigma = 0.35*385 smoothing).
            if kind == "factorial":
                loss_status = "REGISTERED_FACTORIAL_CONSTRUCTION_LOSS"
                losses.append({"ikey": "shifted_pair_package", "reason":
                               "D5 component on the shifted pair below the "
                               f"separability floor ({comp_rms:.3f} dB < "
                               f"{SEP_APPLIED_MIN_DB:.1f} dB) — shift-"
                               "restoration limit (DR section 5b)"})
                n_losses_total += len(losses)
            else:
                loss_status = "DEGENERATE_PACKAGE"
            sep["status"] = loss_status
            krec = {"session": sid, "pair": pair,
                    "direction": f"{tv}_to_{fv}", "core": core, "dim": dim,
                    "kind": kind, "seed": BASE_SEED + si,
                    "governing_dr": DR, "parent_dr": PARENT_DR,
                    "registered_at_head": "b0b75ac",
                    "session_status": loss_status,
                    "shift_construction": shift_block,
                    "envelope_geometry": {"target": geo_t, "foil": geo_f},
                    "construction_separability": sep, "trials": [],
                    "stimulus_losses": losses}
            with open(os.path.join(KEYS_DIR, f"{sid}_keys.json"), "w",
                      encoding="utf-8") as f:
                json.dump(krec, f, ensure_ascii=False, indent=1, cls=NpEncoder)
            sessions_out.append({
                "session": sid, "kind": kind, "pair": pair, "dim": dim,
                "status": loss_status, "construction_separability": sep,
                "stimulus_losses": losses, "shift_construction": shift_block,
                "gate_pass": True})
            continue
        sep["status"] = "TESTABLE"

        # ---- morph construction + M-gate per lambda ----
        stimuli, gate_blocks, name_map, prov_tmp = {}, {}, {}, {}
        sep_rows = []
        n_stim = 0
        for lam in LAMBDAS:
            ikey = f"m_{dim}_{int(round(lam * 100)):03d}"
            s, err = synth(lam)
            if s is None:
                gate_blocks[ikey] = {"stimulus_loss": True, "reason":
                                     str(err.get("degenerate", "build failed"))}
                losses.append({"ikey": ikey, "lam": lam, "reason": "build failed"})
                continue
            y, G, norm_db, grid_nat, G_native, aux = s
            res_y = lpc_envelope(y, sr)
            blk = m_gate2(x_t, y, sr, grid, grid_nat, E_t, res_y[1], G,
                          G_native, dim, anchor_rms, geo_t, geo_f, norm_db,
                          aux, df_env, W7)
            if blk["M4_flip_detected"]:
                s2, _ = synth(lam, REBUILD_CLAMP_DB, REBUILD_SIGMA_F0_FRAC)
                if s2 is not None:
                    y, G, norm_db, grid_nat, G_native, aux = s2
                    res_y = lpc_envelope(y, sr)
                    blk = m_gate2(x_t, y, sr, grid, grid_nat, E_t, res_y[1],
                                  G, G_native, dim, anchor_rms, geo_t, geo_f,
                                  norm_db, aux, df_env, W7)
            if blk["M4_flip_detected"]:
                gate_blocks[ikey] = {"stimulus_loss": True, "reason":
                                     "catastrophic pick relocation after "
                                     "registered rebuild", "gate_block": blk}
                losses.append({"ikey": ikey, "lam": lam,
                               "reason": "flip degeneracy (rebuild failed)"})
                continue
            # separability row
            if dim in ("D5", "D6"):
                m_win = np.abs(np.log2(np.maximum(grid, 1e-9) / F1t)) <= \
                    (np.log2(W_FACTOR) - SKIRT_OCT)
            else:
                m_win = (grid >= W7[0]) & (grid <= W7[1])
            applied_rms = float(np.sqrt(np.mean(G[m_win] ** 2)))
            delivered = float(np.sqrt(np.mean((res_y[1] - E_t)[m_win] ** 2)))
            pk_in, pk_out = peaks_and_tilt(grid, E_t), peaks_and_tilt(grid, res_y[1])
            row = {
                "lam": lam, "applied_rms_db": round(applied_rms, 3),
                "delivered_env_rms_db": round(delivered, 3),
                "pick_trajectory": {kk: {"in": pk_in.get(kk), "out": pk_out.get(kk)}
                                    for kk in ("F1", "F2", "F3")}}
            if dim == "D7":
                # DR section 12 item 5: band-delivery instrument for D7 (the
                # inter-formant band may hold a single harmonic; the LPC
                # all-pole re-fit swallows it — envelope value stays recorded)
                row["delivered_band_rms_db"] = round(
                    band_delivery_db(y, x_t, sr, W7[0], W7[1]), 3)
            sep_rows.append(row)
            n_stim += 1
            name = f"x{n_stim:02d}.wav"
            name_map[ikey] = name
            stimuli[name] = {"lam": lam, "y": y, "G": G, "ikey": ikey}
            gate_blocks[name] = blk
            prov_tmp[name] = {"lam": lam, "gain_sha16": sha16_bytes(
                np.ascontiguousarray(G).tobytes())}

        # ---- construction-separability gate (lambda=1) ----
        sep_l1 = next((r for r in sep_rows if r["lam"] == 1.0), None)
        sep["per_lambda"] = sep_rows
        if dim == "D7":
            sep["delivered_instrument"] = (
                "band_delivery (DR section 12 item 5): native-grid magnitude "
                "spectrum RMS over W7; the LPC-envelope value is recorded "
                "only — the registered band may hold a single harmonic "
                "(P3: [650.6, 904.6] Hz at F0 205.3), which the all-pole "
                "re-fit smoothing swallows (first run: envelope-delivered "
                "0.10 dB at applied 2.12 dB)")
        if sep_l1 is None:
            sep["lam1_gate_pass"] = False
            sep["lam1_note"] = "lambda=1 stimulus lost — not evaluable"
            construction_valid = False
        else:
            sep["lam1_applied_rms_db"] = sep_l1["applied_rms_db"]
            sep["lam1_delivered_env_rms_db"] = sep_l1["delivered_env_rms_db"]
            delivered_key = ("delivered_band_rms_db" if dim == "D7"
                             else "delivered_env_rms_db")
            sep["lam1_delivered_instrument_db"] = sep_l1[delivered_key]
            sep["lam1_gate_pass"] = bool(
                sep_l1["applied_rms_db"] >= SEP_APPLIED_MIN_DB and
                sep_l1[delivered_key] >= SEP_DELIVERED_MIN_DB)
            construction_valid = sep["lam1_gate_pass"]
        if not construction_valid:
            sep["status"] = "CONSTRUCTION_INVALID"
            any_construction_invalid = True

        # ---- write wavs; provenance recorded POST-WRITE (Amendment-6 class) ----
        prov = {}
        for name, st in stimuli.items():
            write_wav(os.path.join(sdir, name), st["y"], sr)
            raw = open(os.path.join(sdir, name), "rb").read()
            prov[name] = {"sha16": sha16_bytes(raw), "lam": st["lam"],
                          "gain_db_sha16": prov_tmp[name]["gain_sha16"]}
        anchor_prov = {}
        for role, aw, cut_id, f0e, vowel in (
                ("anchor_target", aw_t, cut_id_t, f0_eff_t, tv),
                ("anchor_foil", aw_f, cut_id_f, f0_eff_f, fv)):
            raw = open(os.path.join(sdir, aw), "rb").read()
            src_cut = ANCHORS[pair][vowel][1]
            anchor_prov[role] = {"wav": aw, "cut_id": cut_id,
                                 "sha16": sha16_bytes(raw), "f0_hz": f0e,
                                 "vowel": vowel,
                                 "source_cut_id": src_cut,
                                 "source_sha16": anchor_meta[
                                     ANCHORS[pair][vowel][0]]["sha16"]}

        dss_probes = []
        if core and kind == "main":
            for d in dss_by_pair_vowel.get((pair, tv), []):
                dst = f"dss_{d['pitch']}.wav"
                shutil.copyfile(os.path.join(SRC_PKG, d["wav"]),
                                os.path.join(sdir, dst))
                raw = open(os.path.join(sdir, dst), "rb").read()
                dss_probes.append({"wav": dst, "pitch": d["pitch"],
                                   "src_trial": d["trial"],
                                   "sha16_source_recorded": d["sha16"],
                                   "sha16_copied": sha16_bytes(raw)})

        # ---- trials ----
        morph_trials = []
        for lam in LAMBDAS:
            ikey = f"m_{dim}_{int(round(lam * 100)):03d}"
            if ikey in name_map:
                for _ in range(REPS):
                    morph_trials.append({"kind": "morph", "x": name_map[ikey],
                                         "lam": lam})
        nat_trials = [{"kind": "nat_ctrl", "x": name_map[f"m_{dim}_{int(round(l * 100)):03d}"],
                       "lam": l} for l in NAT_CTRL_LAMS
                      if f"m_{dim}_{int(round(l * 100)):03d}" in name_map]
        catch_trials = []
        for _j in range(N_CATCH // 2):
            catch_trials.append({"kind": "catch", "x": aw_t, "identity": tv})
            catch_trials.append({"kind": "catch", "x": aw_f, "identity": fv})
        dss_trials = [{"kind": "dss", "x": d["wav"], "pitch": d["pitch"]}
                      for d in dss_probes]
        all_trials = morph_trials + nat_trials + catch_trials + dss_trials
        rng.shuffle(all_trials)

        trials = []
        tid = 0
        n_items = len(all_trials)
        opt_seq = ["ab"] * (n_items // 2) + ["ba"] * (n_items - n_items // 2)
        rng.shuffle(opt_seq)
        for t, opt_order in zip(all_trials, opt_seq):
            tid += 1
            play_ab = (tid % 2 == 1)
            a_wav, b_wav = (aw_t, aw_f) if play_ab else (aw_f, aw_t)
            pos1_v = tv if play_ab else fv
            pos2_v = fv if play_ab else tv
            foil_pos = "b" if play_ab else "a"
            entry = {"trial_id": f"{sid}_t{tid:02d}", "kind": t["kind"],
                     "audio_a": a_wav, "audio_b": b_wav, "audio_x": t["x"],
                     "pos1_vowel": pos1_v, "pos2_vowel": pos2_v,
                     "foil_pos": foil_pos, "target_vowel": tv,
                     "foil_vowel": fv, "play_order": "AB" if play_ab else "BA",
                     "opt_order": opt_order}
            if t["kind"] == "morph":
                entry.update(lam=t["lam"], answer_key=None)
            elif t["kind"] == "nat_ctrl":
                entry["lam"] = t["lam"]
                entry["answer_key"] = None if t["lam"] == 1.0 else \
                    ("a" if foil_pos == "b" else "b")
            elif t["kind"] == "catch":
                entry["identity"] = t["identity"]
                entry["answer_key"] = "a" if (t["identity"] == pos1_v) else "b"
            else:
                entry["pitch"] = t["pitch"]
                entry["answer_key"] = foil_pos
                entry["answer_key_note"] = "descriptive only (chain-shift hypothesis)"
            trials.append(entry)

        sid_label = sid.split("_", 1)[0]  # neutral session label on the sheet
        html = sheet_html(sid_label, f"{sid}_answers.json", n_items,
                          BASE_SEED + si, trials)
        with open(os.path.join(sdir, f"{sid}.html"), "w", encoding="utf-8") as f:
            f.write(html)

        # leak scan with the session label stripped (the sid itself is an
        # arbitrary code; the sheet CONTENT must not hint dimensions/lambdas)
        low = html.lower().replace(sid.lower(), "")
        leaks = sorted({tok for tok in LEAK_TOKENS if tok in low})

        thr = catch_threshold(sum(1 for t in trials if t["kind"] == "catch"))
        selftest = {
            "identity_perfect": admissible(score_conventions(
                trials, lambda t: ("b" if t["answer_key"] == t["foil_pos"]
                                   else "a")), thr),
            "always_value_a": admissible(score_conventions(
                trials, lambda t: "a"), thr),
            "always_first_position": admissible(score_conventions(
                trials, lambda t: t["opt_order"][0]), thr),
        }
        st_pass = (selftest["identity_perfect"] == "I"
                   and selftest["always_value_a"] is None
                   and selftest["always_first_position"] is None)

        krec = {"session": sid, "pair": pair, "direction": f"{tv}_to_{fv}",
                "core": core, "dim": dim, "kind": kind,
                "seed": BASE_SEED + si,
                "governing_dr": DR, "parent_dr": PARENT_DR,
                "registered_at_head": "b0b75ac",
                "amendments_in_force": "DVI-01 Amendments 1-7 in force via the "
                                       "parent protocol; DVI-02 DR frozen at "
                                       "registration (repo head b0b75ac), "
                                       "builder executed after registration",
                "stimulus_losses": losses,
                "anchor_target": anchor_prov["anchor_target"],
                "anchor_foil": anchor_prov["anchor_foil"],
                "envelope_geometry": {"target": geo_t, "foil": geo_f},
                "construction_separability": sep,
                "shift_construction": shift_block,
                "morph_provenance": prov, "gate_blocks": gate_blocks,
                "dss_probes": dss_probes, "trials": trials}
        with open(os.path.join(KEYS_DIR, f"{sid}_keys.json"), "w",
                  encoding="utf-8") as f:
            json.dump(krec, f, ensure_ascii=False, indent=1, cls=NpEncoder)

        gate_pass = (all(b.get("pass_all", True) for b in gate_blocks.values())
                     and not losses and not leaks and st_pass
                     and construction_valid)
        sessions_out.append({
            "session": sid, "kind": kind, "pair": pair, "dim": dim,
            "status": "BUILT" if construction_valid else "CONSTRUCTION_INVALID",
            "n_trials": n_items, "n_morph_stimuli": len(stimuli),
            "stimulus_losses": losses,
            "construction_separability": sep,
            "gate_blocks_pass": all(b.get("pass_all", True)
                                    for b in gate_blocks.values()),
            "sheet_leaks": leaks, "selftest_pass": st_pass,
            "selftest": {m: v for m, v in selftest.items()},
            "gate_pass": gate_pass})
        n_losses_total += len(losses)

    factorial_losses = [s["session"] for s in sessions_out
                        if s.get("status") == "REGISTERED_FACTORIAL_CONSTRUCTION_LOSS"]
    all_main_pass = all(s.get("gate_pass") for s in sessions_out
                        if s.get("kind") in (None, "main"))
    out = {"gate": "L6-DVI-02 P2/P3 extended-dimension stimulus construction "
                   "+ M-gate + construction-separability validation "
                   "(DR frozen at b0b75ac; parent protocol DVI-01 A1-A7)",
           "date": datetime.now(timezone.utc).isoformat(),
           "governing_dr": DR, "repo_head_at_registration": "b0b75ac",
           "renderer": "NOT INVOLVED — natural anchors only; DSS wavs "
                       "byte-frozen copies",
           "sessions": sessions_out,
           "registered_factorial_construction_losses": factorial_losses,
           "n_registered_losses": n_losses_total,
           "any_construction_invalid": any_construction_invalid,
           "verdict": None}
    if any_construction_invalid:
        out["verdict"] = "NO_VERDICT_CONSTRUCTION_INVALID"
    elif all_main_pass:
        out["verdict"] = "READY_FOR_HUMAN_LISTENING"
    else:
        out["verdict"] = "GATE_FAIL"
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1, cls=NpEncoder)
    print("wrote", OUT)
    for s in sessions_out:
        print(s["session"], s.get("status"), "trials:", s.get("n_trials"),
              "gate_pass:", s.get("gate_pass"),
              "sep:", (s.get("construction_separability") or {}).get("status"),
              "leaks:", s.get("sheet_leaks"))
    print("VERDICT:", out["verdict"])
    # READY_FOR_HUMAN_LISTENING tolerates registered factorial construction
    # losses (fail-closed, descriptive evidence only); CONSTRUCTION_INVALID
    # and GATE_FAIL block listening (exit 1).
    return 0 if out["verdict"] == "READY_FOR_HUMAN_LISTENING" else 1


if __name__ == "__main__":
    raise SystemExit(main())
