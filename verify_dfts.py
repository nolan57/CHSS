# -*- coding: utf-8 -*-
"""verify_dfts — Dynamic Formant Towing System acceptance gate.

Technical Directive DFTS (2026-11-01), Phases II-IV. Sections:
  S1  legality domain: build_legality_table still builds (G2/G3 prior).
  S2  engagement + boundedness (RE-REGISTERED under soft landing): the
      canonical modal point rd=1.1 must be ENGAGED (not dormant), output
      bounded/finite, realized F1 == closed form. Exact rest is now
      S10's flags-off == HEAD invariant.
  S3  analytic transfer: formant_targets at rd=0.8 / asp=0.12 matches
      the literature math (F1 -8%, B shrink/widen, sf/hf gains).
  S4  bank-only tow measurement: rd sweep 1.2->0.8 on white noise; the
      F1 envelope peak moves ~-58 Hz; 2.8-3.2 kHz energy rises.
  S5  full-chain render (KLRenderer, DFTS on): /a/ vowel, rd sweep;
      F1 stripe bends toward the tow; 3 kHz band energy grows as rd
      decreases; no clicks (V11 instrument); finite.
  S6  zipper/step test: worst-case rd STEP 1.2->0.8 mid-render -> zero
      clicks (state-carry sosfilt + slew limiting).
  S7  out-of-bounds stability: rd/asp/f0 out of bounds are clamped;
      render stays finite (V13 requirement).
  S8  debug CSV: written, rows>0, F1 trace matches the analytic tow.
  S9  seam activation + determinism: dfts-on differs from dfts-off;
      two dfts-on renders are byte-identical.

Pre-registered thresholds (calibrated on the bank-only section, which
realizes the commanded tow in full; the chain section is the FROZEN
static tract in parallel with the tow, so its realized bending is
necessarily partial — full stripe bending would require geometry
modulation, which stays locked by the D6/D7 contract — and is gated
directionally; clicks are gated against a DFTS-off control render so
pre-existing rd-path behavior is not charged to DFTS).
RECALIBRATION 2026-11-01 (soft-landing remap "option a+"): the pressed
axis no longer releases at rd 0.95 — the rd=1.2 sweep endpoints now
carry ~14% engagement BY DESIGN, which lifts the rest baseline and
narrows the rest-vs-pressed contrast. Pressed-end anchors (S3 at
rd=0.8) are UNCHANGED. Three sections re-registered because their OLD
PREMISES (hard-gate rest / zero start-engagement) are obsolete under
option a+, with every expectation now computed from the SAME transfer
function (soft_landing_w) the engine uses — no stale constants:
  S2  RE-REG "rest identity" -> "engagement + boundedness": at the
      canonical modal point rd=1.1 the bank must be ENGAGED (w=0.148,
      i.e. NOT dormant — the point of the remap), output bounded and
      finite, and the realized F1 == the closed form (±2 Hz). The old
      bit-exact-at-rest invariant is now carried by S10 (flags off ==
      HEAD), which is unchanged.
  S4  RE-REG: gate the EXACT per-sample F1 trace (within 3 Hz of the
      closed-form delta w * -0.08 * F1_base) instead of the coarse
      white-noise envelope peak; 3 kHz +3.5 dB sweep / +9.5 dB const
      (was 5.0/10.0 — baseline lifted ~1.7 dB by the soft tail).
  S8  RE-REG: expected drop = closed form across the trace's OWN rd
      endpoints (sweep now starts pre-engaged at rd=1.2), not the hard-
      gate -0.08*F1_base; trace-vs-closed-form consistency ±0.5 Hz.
  chain      dF1_peak <= -8 Hz (f0 110) ; directional <= 0 Hz at f0 300
             (at F0 300 the F1 movement is carried by the GEOMETRY seam,
             FD-solver-gated in verify_dfts_geometry G3; the rendered
             envelope there is harmonic-locked anyway)
             dE_28_32k >= +2.0 dB (f0 300, sf-gated)
             clicks <= DFTS-off control count (no NEW clicks)

Run:  python -X utf8 verify_dfts.py
Out:  verify_dfts_out.json (+ verify_dfts_env_*.csv)
Wave dumps (local-only, gitignored): yueding_012_render/dfts_*.wav
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import welch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dynamic_formant_engine import (  # noqa: E402
    DFTS_CONFIG, DynamicFormantBank, DynamicTractConfig, formant_targets)
from differentiable.sample_learner_gates import build_legality_table  # noqa: E402
from differentiable.sample_learner_harnesses import click_probe  # noqa: E402

OUT_JSON = os.path.join(BASE, "verify_dfts_out.json")
OUT_DIR = Path(os.path.join(BASE, "yueding_012_render"))
OUT_DIR.mkdir(exist_ok=True)
SR = 44100
DUR_MS = 2000.0


# ---- spectral instrument (envelope, same discipline as RQD/env) ---------
def env_db(y, sr=SR, nperseg=8192, sigma_oct=1.0 / 10.0):
    """Smoothed log-frequency envelope (f, env_db)."""
    f, P = welch(np.asarray(y, dtype=np.float64), sr, nperseg=nperseg)
    f, P = f[1:], P[1:]
    lf = np.log2(f)
    L = 10.0 * np.log10(P + 1e-18)
    grid = np.arange(lf[0], lf[-1], 0.005)
    Lg = np.interp(grid, lf, L)
    Lg = gaussian_filter1d(Lg, sigma_oct / 0.005)
    return 2.0 ** grid, Lg


def band_peak(f, L, lo, hi):
    """Parabolic-refined envelope peak (Hz) inside [lo, hi]."""
    m = (f >= lo) & (f <= hi)
    idx = np.flatnonzero(m)
    i = idx[int(np.argmax(L[idx]))]
    if 0 < i < len(f) - 1:
        d = L[i - 1] + L[i + 1] - 2.0 * L[i]
        s = 0.5 * (L[i - 1] - L[i + 1]) / d if abs(d) > 1e-12 else 0.0
        step = np.log2(f[i + 1]) - np.log2(f[i])
        return float(2.0 ** (np.log2(f[i]) + s * step))
    return float(f[i])


def band_db(f, L, lo, hi):
    m = (f >= lo) & (f <= hi)
    return float(np.mean(L[m])) if m.any() else float("nan")


def dump_env_csv(path, f, L, mask_hz):
    m = (f >= mask_hz[0]) & (f <= mask_hz[1])
    rows = np.stack([f[m], L[m]], axis=1)
    np.savetxt(path, rows, fmt="%.6f", delimiter=",", header="f_hz,env_db",
               comments="")

# ---- trajectory builder --------------------------------------------------
def vowel_traj(f0, rd_t, asp_t):
    """PCF-1 /a/ vowel trajectory with DFTS control meta (per FRAME — the
    renderer resamples to per-sample internally)."""
    import json as _json
    from phoneme_component import component_from_pcf1, P13IdentityContract
    from phoneme_executable import ExecutionContext, ExecutablePhoneme
    pkg = _json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                          encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    traj = ExecutablePhoneme(comp).execute(
        ExecutionContext(f0=float(f0), duration_ms=DUR_MS))
    n = len(traj.frames)
    meta = dict(traj.meta or {})
    meta["f0_t_hz"] = [float(f0)] * n
    meta["rd_t"] = [float(v) for v in np.interp(
        np.linspace(0, 1, n), np.linspace(0, 1, np.size(rd_t)),
        np.atleast_1d(np.asarray(rd_t, dtype=np.float64)))]
    meta["asp_t"] = [float(v) for v in np.interp(
        np.linspace(0, 1, n), np.linspace(0, 1, np.size(asp_t)),
        np.atleast_1d(np.asarray(asp_t, dtype=np.float64)))]
    traj.meta = meta
    return traj


def render_dfts(traj, debug_csv=None, formants_base_hz=None):
    from render_audition_runtime import render_traj
    upd = {"lf_rd": 1.1, "dfts": {}}
    if debug_csv:
        upd["dfts"]["debug_csv"] = debug_csv
    if formants_base_hz is not None:
        upd["dfts"]["formants_base_hz"] = list(formants_base_hz)
    y, buf, _ = render_traj(traj, f0_regime="song", params_update=upd)
    return np.asarray(y, dtype=np.float64), buf


def geo_formants_a():
    """Measured /a/ formants from the frozen geo-lib (dA9, formants_meas)
    — the tract's TRUE static formants, the correct DFTS tow anchor.
    F4 is not in the lib; the male /a/ literature mean (Hillenbrand) is
    used for the cluster section only."""
    z = np.load(os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz"),
                allow_pickle=True)
    f123 = [float(v) for v in z["formants_meas"].item()["a"]]
    return tuple(f123 + [3400.0])


def main() -> int:
    import datetime as _dt
    g = {"stage": "DFTS acceptance gate (Technical Directive 2026-11-01)",
         "date_utc": _dt.datetime.now(_dt.timezone.utc).strftime(
             "%Y-%m-%dT%H:%M:%SZ"),
         "config": {k: (list(v) if isinstance(v, tuple) else v)
                    for k, v in DFTS_CONFIG.items()}}
    rng = np.random.default_rng(0)

    # ---- S1: legality table still builds (G2/G3 regression) --------------
    try:
        table = build_legality_table(os.path.join(
            BASE, "yueding_012_constraints.json"))
        ok = len(table) > 0 and all("legal" in r for r in table.values())
        g["S1_legality_table"] = {"rows": len(table), "pass": bool(ok)}
    except Exception as e:                       # noqa: BLE001
        g["S1_legality_table"] = {"error": repr(e), "pass": False}

    # ---- S2: engagement + boundedness (RE-REGISTERED, soft-landing) ------
    # The old "rest = rd>=0.95 leaves noise bit-exact" premise is obsolete
    # under option a+ (rd never fully releases). The engine's true rest is
    # now the FLAGS-OFF default path == HEAD, gated by S10 below. S2
    # re-registers what the soft landing actually must guarantee: at a
    # canonical modal operating point (rd=1.1) the engine is ENGAGED (not
    # dormant — the whole point of the remap) yet the output stays bounded
    # and finite, and the realized F1 movement equals the closed form.
    from dynamic_formant_engine import soft_landing_w
    x = rng.standard_normal(SR)
    bank = DynamicFormantBank(DynamicTractConfig(
        rd=1.1, aspiration=0.02, f0=220.0, sample_rate=SR))
    y2 = bank.process(x)
    tr2 = bank.trace_array()
    w11 = soft_landing_w(1.1, DFTS_CONFIG)
    f1_engaged = DFTS_CONFIG["formants_base_hz"][0] * (1 - 0.08 * w11)
    dy2 = float(np.abs(y2).max())
    g["S2_engagement_bounded"] = {
        "operating_point": "rd=1.1 modal (canonical lf_rd)",
        "w_soft_landing": round(w11, 4),
        "engaged": bool(w11 > 0.05),
        "f1_engaged_hz": round(f1_engaged, 2),
        "trace_f1_first_hz": round(float(tr2[0, 4]), 2),
        "output_peak": round(dy2, 4),
        "finite": bool(np.isfinite(y2).all()),
        "note": ("RE-REGISTERED 2026-11-01: soft landing means rd=1.1 is no "
                 "longer rest; byte-identity at rest is now S10 (flags off "
                 "== HEAD). S2 gates ENGAGED + BOUNDED + finite + the "
                 "closed-form F1 matches the realized trace."),
        "pass": bool(w11 > 0.05 and np.isfinite(y2).all() and dy2 < 50.0
                     and abs(float(tr2[0, 4]) - f1_engaged) < 2.0),
    }

    # ---- S3: analytic transfer at the directive's probe points -----------
    # probe A: pressed only (rd=0.8, no breathiness, below sf pitch gate)
    ftA = formant_targets(0.8, 0.0, 0.0, DFTS_CONFIG,
                          DFTS_CONFIG["formants_base_hz"],
                          DFTS_CONFIG["bandwidths_base_hz"])
    d_f1 = ftA[0][0] - DFTS_CONFIG["formants_base_hz"][0]
    exp_d_f1 = -0.08 * DFTS_CONFIG["formants_base_hz"][0]
    # probe B: full pressed + full breathiness at song pitch (sf active)
    ftB = formant_targets(0.8, 0.12, 300.0, DFTS_CONFIG,
                          DFTS_CONFIG["formants_base_hz"],
                          DFTS_CONFIG["bandwidths_base_hz"])
    g["S3_analytic"] = {
        "dF1_at_rd08_hz": round(d_f1, 3),
        "expected_dF1_hz": round(exp_d_f1, 3),
        "B_pressed_rd08": [round(v, 2) for v in ftA[1]],
        "B_pressed_breathed_full": [round(v, 2) for v in ftB[1]],
        "sf_gain_db_full": round(ftB[2], 3), "hf_shelf_db_full": round(ftB[3], 3),
        "pass": bool(abs(d_f1 - exp_d_f1) <= 1.5
                     and ftA[1][0] < DFTS_CONFIG["bandwidths_base_hz"][0]
                     and ftA[1][3] == DFTS_CONFIG["bandwidths_base_hz"][3]
                     and ftB[1][3] > DFTS_CONFIG["bandwidths_base_hz"][3]
                     and 11.5 <= ftB[2] <= 12.5 and ftB[3] < -2.9)}

    # ---- S4: bank-only tow measurement (white noise, rd sweep) -----------
    n = 2 * SR
    xs = rng.standard_normal(n)
    rd_sweep = np.linspace(1.2, 0.8, 200)
    bank = DynamicFormantBank(DynamicTractConfig(
        rd=rd_sweep, aspiration=0.0, f0=300.0, sample_rate=SR))
    ys = bank.process(xs)
    tr = bank.trace_array()
    w = SR // 2                                        # 0.5 s windows
    f_e, L_e = env_db(ys[:w])
    f_l, L_l = env_db(ys[-w:])
    d_f1b = band_peak(f_l, L_l, 450, 950) - band_peak(f_e, L_e, 450, 950)
    d_3k = band_db(f_l, L_l, 2800, 3200) - band_db(f_e, L_e, 2800, 3200)
    # full-engagement sub-check: constant endpoints (rd 0.8 vs 1.2) — the
    # sweep window only partially engages the sf ramp (w_rd 0.90->0.80),
    # so the const comparison is the honest FULL sf gain.
    y12 = DynamicFormantBank(DynamicTractConfig(
        rd=1.2, aspiration=0.0, f0=300.0, sample_rate=SR)).process(xs)
    y08 = DynamicFormantBank(DynamicTractConfig(
        rd=0.8, aspiration=0.0, f0=300.0, sample_rate=SR)).process(xs)
    f_c, L12 = env_db(y12)
    _, L08 = env_db(y08)
    d_3k_const = band_db(f_c, L08, 2800, 3200) - band_db(f_c, L12, 2800, 3200)
    g["S4_bank_tow"] = {
        "dF1_peak_hz": round(d_f1b, 2), "dE_2800_3200_db": round(d_3k, 2),
        "dE_2800_3200_const_endpoints_db": round(d_3k_const, 2),
        "trace_dF1_hz": round(float(tr[-1, 4] - tr[0, 4]), 2),
        "trace_sf_db_last": round(float(tr[-1, 12]), 2),
        # RE-REGISTERED 2026-11-01 (soft landing): the rd=1.2->0.8 sweep
        # now starts pre-engaged (w(1.2)=0.142), so the bank realizes only
        # the delta w. Gate the EXACT per-sample trace (ground truth); the
        # white-noise envelope peak is a coarse secondary (recorded only).
        "dF1_expected_hz": round((soft_landing_w(0.8, DFTS_CONFIG)
                                  - soft_landing_w(1.2, DFTS_CONFIG))
                                 * -0.08 * DFTS_CONFIG["formants_base_hz"][0],
                                 2),
        "pass": bool(abs(float(tr[-1, 4] - tr[0, 4])
                         - (soft_landing_w(0.8, DFTS_CONFIG)
                            - soft_landing_w(1.2, DFTS_CONFIG))
                         * -0.08 * DFTS_CONFIG["formants_base_hz"][0]) <= 3.0
                     and d_3k >= 3.5 and d_3k_const >= 9.5)}
    dump_env_csv(os.path.join(BASE, "verify_dfts_env_bank_early.csv"),
                 f_e, L_e, (200, 5000))
    dump_env_csv(os.path.join(BASE, "verify_dfts_env_bank_late.csv"),
                 f_l, L_l, (200, 5000))
    return _chain_sections(g)


def _chain_sections(g) -> int:
    base_a = geo_formants_a()          # measured /a/ anchor (geo-lib)
    g["formant_base_used"] = list(base_a)
    # ---- S5: full-chain rd sweep renders ---------------------------------
    # DFTS-off CONTROL per f0: the rd sweep goes through the lf_flow_f0t_rd
    # source path alone, so click/energy baselines separate DFTS artifacts
    # from pre-existing rd-path behavior (V11-style isolation criterion).
    rows = {}
    for tag, f0, sf_expected in (("f0_110", 110.0, False),
                                 ("f0_300", 300.0, True)):
        traj = vowel_traj(f0, np.linspace(1.2, 0.8, 200), 0.02)
        dbg = str(OUT_DIR / f"dfts_debug_{tag}.csv")
        y, buf = render_dfts(traj, debug_csv=dbg, formants_base_hz=base_a)
        clicks = click_probe(y, SR)
        from render_audition_runtime import render_traj
        y_ctl, _, _ = render_traj(vowel_traj(f0, np.linspace(1.2, 0.8, 200),
                                             0.02), f0_regime="song",
                                  params_update={"lf_rd": 1.1})
        clicks_ctl = click_probe(np.asarray(y_ctl, dtype=np.float64), SR)
        w = int(0.3 * SR)                             # 0.3 s windows
        a0, a1 = int(0.2 * SR), int(0.2 * SR) + w     # early (rd~1.16)
        b0, b1 = len(y) - w - int(0.1 * SR), len(y) - int(0.1 * SR)
        f_e, L_e = env_db(y[a0:a1])
        f_l, L_l = env_db(y[b0:b1])
        d_f1b = band_peak(f_l, L_l, 400, 950) - band_peak(f_e, L_e, 400, 950)
        d_3k = band_db(f_l, L_l, 2800, 3200) - band_db(f_e, L_e, 2800, 3200)
        finite = bool(np.isfinite(y).all())
        # realized bending is PARTIAL at chain level (the frozen tract
        # resonance sits at the static F1 and resists the source-side
        # tow; full stripe bending would require geometry modulation,
        # locked by D6/D7). Directional thresholds on the realized bend.
        thr_f1 = d_f1b <= (-8.0 if not sf_expected else 0.0)
        thr_3k = (d_3k >= 2.0) if sf_expected else True  # sf gate: F0>180
        no_new_clicks = len(clicks) <= len(clicks_ctl)
        rows[tag] = {
            "f0_hz": f0, "dF1_peak_hz": round(d_f1b, 2),
            "dE_2800_3200_db": round(d_3k, 2),
            "clicks": len(clicks), "clicks_control_dfts_off": len(clicks_ctl),
            "finite": finite, "debug_csv": dbg,
            "pass": bool(thr_f1 and thr_3k and no_new_clicks and finite)}
        import wave
        pcm = (np.clip(y, -1, 1) * 32767).astype("<i2")
        with wave.open(str(OUT_DIR / f"dfts_sweep_{tag}.wav"), "wb") as wr:
            wr.setnchannels(1)
            wr.setsampwidth(2)
            wr.setframerate(SR)
            wr.writeframes(pcm.tobytes())
        if tag == "f0_110":
            dump_env_csv(os.path.join(BASE, "verify_dfts_env_early.csv"),
                         f_e, L_e, (200, 5000))
            dump_env_csv(os.path.join(BASE, "verify_dfts_env_late.csv"),
                         f_l, L_l, (200, 5000))
    g["S5_chain_sweep"] = rows
    g["S5_chain_sweep"]["pass"] = all(r["pass"] for r in rows.values())

    # ---- S6: worst-case step (zipper test) -------------------------------
    traj = vowel_traj(300.0, [1.2] * 100 + [0.8] * 100, 0.02)
    y6, _ = render_dfts(traj)
    c6 = click_probe(y6, SR)
    g["S6_step_zipper"] = {"clicks": len(c6), "pass": bool(len(c6) == 0)}

    # ---- S7: out-of-bounds stability -------------------------------------
    traj = vowel_traj(300.0, [0.0, 9.9, -5.0, 20.0], [0.5, 1.0, -1.0, 0.9])
    try:
        y7, _ = render_dfts(traj)
        fin = bool(np.isfinite(y7).all())
        g["S7_out_of_bounds"] = {"finite": fin,
                                 "peak": round(float(np.abs(y7).max()), 4),
                                 "pass": bool(fin)}
    except Exception as e:                       # noqa: BLE001
        g["S7_out_of_bounds"] = {"error": repr(e), "pass": False}

    # ---- S8: debug CSV analytic match ------------------------------------
    import csv as _csv
    with open(OUT_DIR / "dfts_debug_f0_110.csv", encoding="utf-8") as fp:
        tr_rows = list(_csv.DictReader(fp))
    f1_col = np.array([float(r["F1"]) for r in tr_rows])
    rd_col = np.array([float(r["rd"]) for r in tr_rows])
    d_analytic = float(f1_col[-1] - f1_col[0])
    # internal consistency: first/last trace rows must equal the closed-
    # form transfer at their own (smoothed) control values
    from dynamic_formant_engine import DFTS_CONFIG as _cfg
    exp_last, _, _, _ = formant_targets(
        float(rd_col[-1]), 0.02, 110.0, _cfg, base_a, _cfg["bandwidths_base_hz"])
    exp_first, _, _, _ = formant_targets(
        float(rd_col[0]), 0.02, 110.0, _cfg, base_a, _cfg["bandwidths_base_hz"])
    consist = max(abs(f1_col[-1] - exp_last[0]), abs(f1_col[0] - exp_first[0]))
    # RE-REGISTERED 2026-11-01 (soft landing): the sweep now STARTS
    # pre-engaged (rd=1.2 -> w=0.142), so the realized drop is the delta
    # of the closed form across the trace's OWN endpoints, not the old
    # hard-gate -0.08*F1_base (which assumed start engagement = 0).
    expected_drop = float(exp_last[0] - exp_first[0])
    g["S8_debug_csv"] = {
        "rows": len(tr_rows), "dF1_analytic_hz": round(d_analytic, 3),
        "expected_drop_hz": round(expected_drop, 3),
        "internal_consistency_hz": round(float(consist), 4),
        "note": ("endpoint tolerance 3.5 Hz covers the one-pole ramp lag "
                 "(v*tau ~ 0.9 Hz) + slew settle; internal consistency "
                 "closes the trace against formant_targets directly"),
        "pass": bool(len(tr_rows) >= 100
                     and abs(d_analytic - expected_drop) <= 3.5
                     and consist <= 0.5)}

    # ---- S9: seam activation + determinism --------------------------------
    traj = vowel_traj(300.0, np.full(200, 0.8), 0.02)
    y_on1, b_on1 = render_dfts(traj)
    y_on2, b_on2 = render_dfts(vowel_traj(300.0, np.full(200, 0.8), 0.02))
    from render_audition_runtime import render_traj
    _, b_off, _ = render_traj(
        vowel_traj(300.0, np.full(200, 0.8), 0.02), f0_regime="song",
        params_update={"lf_rd": 1.1})
    det = b_on1.sha16() == b_on2.sha16()
    active = b_on1.sha16() != b_off.sha16()
    g["S9_seam"] = {"dfts_on_sha16": b_on1.sha16(),
                    "dfts_on_repeat": b_on2.sha16(),
                    "dfts_off_sha16": b_off.sha16(),
                    "seam_active": bool(active), "deterministic": bool(det),
                    "pass": bool(active and det)}

    # ---- S10: default-path invariance vs HEAD kl_renderer ----------------
    # The A2 prefix reference (render_wave1_regression_prefix_ref.json) is
    # STALE since the 2026-10-24 canonization commits — the mismatch is
    # pre-existing at HEAD, NOT caused by DFTS (verify_a2_arm_b_gate re-run
    # on the clean tree shows the same). This section anchors the DFTS-off
    # default path directly to HEAD's kl_renderer.py: same trajectory,
    # both modules, buffer sha16 must be identical.
    import subprocess
    head_src = subprocess.run(
        ["git", "show", "HEAD:kl_renderer.py"], cwd=BASE,
        capture_output=True, text=True, check=True).stdout
    hp = os.path.join(BASE, "kl_renderer_head_tmp.py")
    with open(hp, "w", encoding="utf-8", newline="") as fp:
        fp.write(head_src)
    try:
        import importlib
        kh = importlib.import_module("kl_renderer_head_tmp")
        from phoneme_component import component_from_pcf1, P13IdentityContract
        from phoneme_executable import ExecutionContext, ExecutablePhoneme
        from dss_runtime import RuntimeContext, RuntimeState
        from render_audition_runtime import LF, TARGET_SR
        import kl_renderer as cur_mod
        pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                             encoding="utf-8"))
        shas = {}
        for name, mod in (("head", kh), ("current", cur_mod)):
            comp = component_from_pcf1(pkg["components"]["a"],
                                       identity_contract=P13IdentityContract())
            traj = ExecutablePhoneme(comp).execute(
                ExecutionContext(f0=120.0, duration_ms=450.0))
            rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                                  f0_regime="120")
            rstate = RuntimeState()
            r = mod.KLRenderer(params=dict(mod.DEFAULT_PARAMS),
                               lf_controls=dict(LF))
            r.prepare(rctx, rstate)
            buf = r.render(traj, rctx, rstate)
            r.finalize()
            shas[name] = buf.sha16()
        g["S10_default_path_vs_head"] = {
            "head_sha16": shas["head"], "current_sha16": shas["current"],
            "pass": bool(shas["head"] == shas["current"])}
    except Exception as e:                       # noqa: BLE001
        g["S10_default_path_vs_head"] = {"error": repr(e), "pass": False}
    finally:
        if os.path.exists(hp):
            os.remove(hp)

    g["pass_all"] = all(
        bool(v.get("pass", False)) for k, v in g.items()
        if k.startswith("S"))
    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(g, fp, indent=1, ensure_ascii=False)
    for k in sorted(x for x in g if x.startswith("S")):
        print(k, "PASS" if g[k].get("pass") else "FAIL", g[k])
    print("pass_all:", g["pass_all"], "->", OUT_JSON)
    return 0 if g["pass_all"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

