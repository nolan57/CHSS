# -*- coding: utf-8 -*-
"""analyze_u_hnr_ledger: /u/ HNR independent ledger (measurement only).

Principal ruling 2026-10-24, item 3 (docs/design/
DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md, section
"Principal Ruling ... /u/ HNR = INDEPENDENT local ledger"): steps (1)-(3)
executed here, strictly in order; step (4) (local intervention design) is
NOT executed this turn.

  (1) fresh renders of /u/ + matched non-/u/ sustained vowels on the CURRENT
      frozen path (same template, same loudness, same F0), plus /u/ at
      additional F0s for register dependence; each stimulus rendered twice,
      bit-identity expected (same path, same seed state) -> render
      reproducibility;
  (2) comparability checks: F0 (pyin), RMS, duration, analysis window, HNR
      settings (stated explicitly);
  (3) per-sample HNR + measurement uncertainty (settings/window grid spread)
      + /u/-vs-controls differences with propagated uncertainty; computed
      reading STABLE_LOCAL_DEFICIT / NOT_REPRODUCIBLE / INCONCLUSIVE.

Instruments: the SAME A1/D3 parselmouth instrument (Praat Harmonicity (cc),
0.01 s / 75 Hz / 0.1 / 4.5 on RMS-0.10-matched interior holds) —
analyze_a1_acoustic_baseline.praat_hnr; variations only widen the registered
settings to estimate measurement uncertainty.  NO renderer change, NO
thresholds.  Natural band [10.7, 24.4] dB is restated from A1 evidence
(a1_acoustic_baseline_out.json natural group min/max HNR) — not re-measured.

Render path (frozen, identical to render_a2_arm_b.render_final/render_arm_a):
  component_from_pcf1(pcf1_canonical_phonemes.json[v], P13IdentityContract)
  -> ExecutablePhoneme.execute(ExecutionContext(f0, duration_ms=450))
  -> render_traj(traj, f0_regime)  (KLRenderer kl44, DEFAULT_PARAMS, LF)
  -> interior [0.08, 0.40] s -> RMS match 0.10 -> measure.

Run:  python -X utf8 analyze_u_hnr_ledger.py
Out:  u_hnr_ledger_out.json  (+ sf_audit_u_ledger/ listening wavs, local only)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_a1_acoustic_baseline as a1m  # noqa: E402 (A1/D3 instrument)
from phoneme_component import component_from_pcf1, P13IdentityContract  # noqa: E402
from phoneme_executable import ExecutionContext, ExecutablePhoneme  # noqa: E402
from render_audition_runtime import render_traj  # noqa: E402

OUT_JSON = os.path.join(BASE, "u_hnr_ledger_out.json")
STIM_DIR = os.path.join(BASE, "sf_audit_u_ledger")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
SR = a1m.SR                       # 44100
RMS_TARGET = a1m.RMS_TARGET       # 0.10
NAT_HNR_BAND = [10.7, 24.4]       # A1 natural group min/max HNR (evidence)
DUR_MS = 450.0                    # registered template duration (A1/A2 finals)
WIN_STD = (0.08, 0.40)            # registered interior hold (A1/A2)
# uncertainty grid: analysis-window x HNR time-step x minimum-pitch
WIN_VARIANTS = [(0.08, 0.40), (0.10, 0.38), (0.06, 0.40)]
TS_VARIANTS = [0.005, 0.01, 0.02]      # s (A1 standard = 0.01)
MP_VARIANTS = [60.0, 75.0, 100.0]      # Hz (A1 standard = 75)
SIL, PPW = 0.1, 4.5                    # fixed (A1 standard, stated)

UNITS_385 = ["a", "i", "u", "e", "o"]            # matched controls + /u/
U_F0S = [385.0, 260.0, 320.0, 415.0]             # /u/ register sweep


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def sha16_file(p: str) -> str:
    return sha16(open(p, "rb").read())


def git_head() -> str:
    h = open(os.path.join(BASE, ".git", "HEAD"), encoding="utf-8").read().strip()
    if h.startswith("ref:"):
        ref = h[4:].strip()
        p = os.path.join(BASE, ".git", ref)
        if os.path.exists(p):
            return open(p, encoding="utf-8").read().strip()
        for line in open(os.path.join(BASE, ".git", "packed-refs"),
                         encoding="utf-8"):
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    return h


def render_final(v: str, f0: float):
    """Identical to render_a2_arm_b.render_final (frozen standard path)."""
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][v],
                               identity_contract=P13IdentityContract())
    return ExecutablePhoneme(comp).execute(
        ExecutionContext(f0=float(f0), duration_ms=DUR_MS))


def render_arm_a(traj, f0: float) -> np.ndarray:
    """Identical to render_a2_arm_b.render_arm_a (no source configuration)."""
    _, buf, _ = render_traj(traj, f0_regime=str(int(round(f0))))
    return np.asarray(buf.data, dtype=np.float64)


def interior(y, lo, hi):
    return y[int(lo * SR): int(hi * SR)]


def hnr_cc(y, ts=0.01, mp=75.0):
    """Praat Harmonicity (cc) — a1m.praat_hnr signature, parameterized."""
    snd = a1m.parselmouth.Sound(y, SR)
    h = a1m.parselmouth.praat.call(
        snd, "To Harmonicity (cc)", ts, mp, SIL, PPW)
    mat = h.values[0]
    vals = mat[np.isfinite(mat) & (mat > -100)]
    return float(vals.mean()) if vals.size else None


def half_range(vals):
    v = [x for x in vals if x is not None and np.isfinite(x)]
    return (max(v) - min(v)) / 2.0, min(v), max(v)


def main() -> int:
    os.makedirs(STIM_DIR, exist_ok=True)
    head = git_head()
    prov_files = {
        "pcf1_canonical_phonemes.json": None,
        "kl_renderer.py": None,
        "render_audition_runtime.py": None,
        "phoneme_executable.py": None,
        "phoneme_component.py": None,
        "dss_runtime.py": None,
        "tract/source_interface.py": None,
        "analyze_a1_acoustic_baseline.py": None,   # HNR instrument
    }
    for f in prov_files:
        p = os.path.join(BASE, f)
        prov_files[f] = sha16_file(p) if os.path.exists(p) else None

    evidence = {
        "stage": "/u/ HNR independent ledger — ruling item 3 steps (1)-(3); measurement only",
        "study_dr": ("docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md "
                     "(Principal Ruling 2026-10-24, item 3)"),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "repo_head": head,
        "renderer_state": "FROZEN, untouched; fresh renders through the standard path only",
        "step4_status": "NOT executed this turn (ruling: only if stable AND perceptually meaningful)",
        "instrument": {
            "hnr": (f"Praat Harmonicity (cc) via parselmouth; standard settings "
                    f"time_step=0.01 s, minimum_pitch=75 Hz, silence={SIL}, "
                    f"periods_per_window={PPW} (a1m.praat_hnr); mean of finite values > -100 dB"),
            "rms": f"every stimulus RMS-matched to {RMS_TARGET} before measurement (A1 convention)",
            "f0": "librosa pyin median, fmin 120 / fmax 700 Hz, frame 2048 (a1m.pyin_f0)",
            "window_std": [WIN_STD[0], WIN_STD[1], "interior hold of the 450 ms render "
                          "(identical to A1/A2 finals convention)"],
            "uncertainty_grid": {
                "windows_s": [list(w) for w in WIN_VARIANTS],
                "hnr_time_step_s": TS_VARIANTS,
                "hnr_minimum_pitch_hz": MP_VARIANTS,
                "fixed": {"silence_threshold": SIL, "periods_per_window": PPW},
                "n_points": len(WIN_VARIANTS) * len(TS_VARIANTS) * len(MP_VARIANTS),
                "statistic": "half-range (max-min)/2 per sample; differences use "
                             "quadratic propagation sqrt(u1^2+u2^2)",
            },
        },
        "natural_band_db": {
            "band": NAT_HNR_BAND,
            "provenance": ("a1_acoustic_baseline_out.json natural group per-span HNR "
                           "min 10.71 (nat_a_0) .. max 24.58 (nat_u_1); restated, not re-measured"),
        },
        "render_path": {
            "trajectory": (f"ExecutablePhoneme(component_from_pcf1(pcf1[vowel]))"
                           f".execute(ExecutionContext(f0, duration_ms={DUR_MS}))"),
            "renderer": "render_traj (render_audition_runtime): KLRenderer kl44, "
                        "DEFAULT_PARAMS + LF controls, 35 ms release fade",
            "render_final_shas256_16": prov_files,
        },
        "stimuli": [],
        "u_vs_controls_f0385": {},
        "register_dependence": [],
        "reading": {},
        "registered_deviations": [],
    }

    # ---------------- step (1)+(2)+(3): per-stimulus renders + measures ----
    units = [(v, 385.0) for v in UNITS_385] + [("u", f) for f in U_F0S if f != 385.0]
    rows = {}
    for v, f0 in units:
        stim = f"final_{v}_f0{int(round(f0))}"
        traj = render_final(v, f0)
        y1 = render_arm_a(traj, f0)
        y2 = render_arm_a(traj, f0)
        sh1, sh2 = sha16(y1.tobytes()), sha16(y2.tobytes())
        bit_identical = bool(sh1 == sh2)
        if not bit_identical:
            evidence["registered_deviations"].append(
                f"{stim}: two renders NOT bit-identical ({sh1} vs {sh2})")

        # comparability (standard window), then measurement
        seg = interior(y1, *WIN_STD)
        ym, rms_raw = a1m.rms_match(seg)
        f0_pyin = a1m.pyin_f0(ym, SR)
        hnr_std = hnr_cc(ym)                       # standard settings
        # rep2 measured on its own rms-matched interior (identical audio
        # expected -> identical HNR; demonstrates measurement-on-identical-
        # input variance = 0 when settings are fixed)
        hnr_std_rep2 = hnr_cc(a1m.rms_match(interior(y2, *WIN_STD))[0])

        # uncertainty grid: window x time-step x minimum-pitch (27 points)
        grid = []
        for (lo, hi) in WIN_VARIANTS:
            ymw = a1m.rms_match(interior(y1, lo, hi))[0]
            for ts in TS_VARIANTS:
                for mp in MP_VARIANTS:
                    grid.append({"window_s": [lo, hi], "time_step_s": ts,
                                 "minimum_pitch_hz": mp,
                                 "hnr_db": round(hnr_cc(ymw, ts, mp), 4)})
        unc, gmin, gmax = half_range([g["hnr_db"] for g in grid])

        a1m.write_wav(os.path.join(STIM_DIR, f"u_ledger_{stim}.wav"), ym)
        row = {
            "stim": stim, "vowel": v, "f0_target_hz": f0,
            "f0_regime": str(int(round(f0))),
            "render_sha256_16": {"rep1": sh1, "rep2": sh2},
            "bit_identical_renders": bit_identical,
            "comparability": {
                "f0_pyin_hz": None if f0_pyin is None else round(f0_pyin, 2),
                "f0_abs_err_hz": None if f0_pyin is None else round(abs(f0_pyin - f0), 2),
                "rms_raw": round(rms_raw, 5), "rms_target": RMS_TARGET,
                "duration_ms_template": DUR_MS,
                "analysis_window_s": list(WIN_STD),
                "analysis_window_ms": round((WIN_STD[1] - WIN_STD[0]) * 1000, 1),
                "hnr_settings": "cc / 0.01 s / 75 Hz / 0.1 / 4.5 (standard)",
            },
            "hnr_db_std": None if hnr_std is None else round(hnr_std, 4),
            "hnr_db_std_rep2": None if hnr_std_rep2 is None else round(hnr_std_rep2, 4),
            "measurement_on_identical_audio_delta_db": (
                None if (hnr_std is None or hnr_std_rep2 is None)
                else round(abs(hnr_std - hnr_std_rep2), 6)),
            "hnr_uncertainty": {
                "half_range_db": round(unc, 4),
                "grid_min_db": round(gmin, 4), "grid_max_db": round(gmax, 4),
                "grid_std_db": round(float(np.std([g["hnr_db"] for g in grid])), 4),
                "grid": grid,
            },
        }
        rows[stim] = row
        evidence["stimuli"].append(row)
        print(f"{stim}: bitid={bit_identical} f0pyin={row['comparability']['f0_pyin_hz']} "
              f"HNR={row['hnr_db_std']} +-{row['hnr_uncertainty']['half_range_db']} "
              f"(grid {gmin:.2f}..{gmax:.2f})")

    # ---------------- /u/ vs matched controls @385 -------------------------
    u = rows["final_u_f0385"]
    ctrls = {v: rows[f"final_{v}_f0385"] for v in ("a", "i", "e", "o")}
    per_ctrl = {}
    for v, r in ctrls.items():
        d = u["hnr_db_std"] - r["hnr_db_std"]
        du = float(np.hypot(u["hnr_uncertainty"]["half_range_db"],
                            r["hnr_uncertainty"]["half_range_db"]))
        per_ctrl[v] = {"hnr_control_db": r["hnr_db_std"],
                       "u_minus_control_db": round(d, 4),
                       "combined_uncertainty_db": round(du, 4),
                       "above_control_beyond_uncertainty": bool(d > du)}
    ctrl_vals = [r["hnr_db_std"] for r in ctrls.values()]
    ctrl_mean = float(np.mean(ctrl_vals))
    u_band_margin = u["hnr_db_std"] - NAT_HNR_BAND[1]
    u_band_margin_unc = u["hnr_uncertainty"]["half_range_db"]
    evidence["u_vs_controls_f0385"] = {
        "u_hnr_db": u["hnr_db_std"], "u_uncertainty_db": u["hnr_uncertainty"]["half_range_db"],
        "controls": per_ctrl,
        "control_mean_db": round(ctrl_mean, 4),
        "u_minus_control_mean_db": round(u["hnr_db_std"] - ctrl_mean, 4),
        "min_control_spread_db": round(max(ctrl_vals) - min(ctrl_vals), 4),
        "u_vs_natural_band": {
            "band_db": NAT_HNR_BAND,
            "margin_above_band_top_db": round(u_band_margin, 4),
            "uncertainty_db": round(u_band_margin_unc, 4),
            "exceeds_band_top_beyond_uncertainty": bool(u_band_margin > u_band_margin_unc),
        },
    }

    # ---------------- register dependence ----------------------------------
    reg = []
    for f0 in U_F0S:
        r = rows[f"final_u_f0{int(round(f0))}"]
        in_band = NAT_HNR_BAND[0] <= r["hnr_db_std"] <= NAT_HNR_BAND[1]
        reg.append({"f0_hz": f0, "hnr_db": r["hnr_db_std"],
                    "uncertainty_db": r["hnr_uncertainty"]["half_range_db"],
                    "in_natural_band": bool(in_band),
                    "margin_vs_band_top_db": round(r["hnr_db_std"] - NAT_HNR_BAND[1], 4)})
    evidence["register_dependence"] = reg

    # ---------------- computed reading (ruling item 3) ----------------------
    ok_repro = all(r["bit_identical_renders"] for r in rows.values()) and all(
        (r["measurement_on_identical_audio_delta_db"] or 0.0) == 0.0 for r in rows.values())
    above_all = all(c["above_control_beyond_uncertainty"] for c in per_ctrl.values())
    exceeds_band = bool(u_band_margin > u_band_margin_unc)
    if ok_repro and above_all and exceeds_band:
        reading = "STABLE_LOCAL_DEFICIT"
    elif (not exceeds_band) and (not above_all):
        reading = "NOT_REPRODUCIBLE"
    else:
        reading = "INCONCLUSIVE"
    evidence["reading"] = {
        "value": reading,
        "criteria": {
            "renders_bit_identical_and_measurement_deterministic": bool(ok_repro),
            "u_above_every_matched_control_beyond_uncertainty_385": bool(above_all),
            "u_exceeds_natural_band_top_beyond_uncertainty_385": bool(exceeds_band),
            "u_hnr_db": u["hnr_db_std"],
            "u_uncertainty_db": round(u_band_margin_unc, 4),
            "band_top_db": NAT_HNR_BAND[1],
            "margin_above_band_top_db": round(u_band_margin, 4),
            "u_minus_control_mean_db": round(u["hnr_db_std"] - ctrl_mean, 4),
            "min_u_minus_control_db": min(c["u_minus_control_db"] for c in per_ctrl.values()),
            "max_combined_uncertainty_db": max(
                c["combined_uncertainty_db"] for c in per_ctrl.values()),
            "note": ("computed from the numbers per the ruling: /u/ consistently above "
                     "matched vowels by > measurement uncertainty AND above the natural "
                     "band -> STABLE_LOCAL_DEFICIT; neither -> NOT_REPRODUCIBLE; "
                     "exactly one -> INCONCLUSIVE"),
        },
        "register_dependence_summary": {
            "hnr_by_f0": {str(int(f)): rows[f"final_u_f0{int(round(f))}"]["hnr_db_std"]
                          for f in U_F0S},
            "all_f0s_above_band_top": all(x["margin_vs_band_top_db"] > 0 for x in reg),
        },
        "step4_local_intervention": "NOT designed this turn (ruling item 3 step 4 gate)",
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(evidence, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON)
    print("READING:", reading, "| u@385 HNR", u["hnr_db_std"],
          "+-", u["hnr_uncertainty"]["half_range_db"],
          "| margin vs band top", round(u_band_margin, 3),
          "| u-ctrl mean", round(u["hnr_db_std"] - ctrl_mean, 3))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
