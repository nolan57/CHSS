# -*- coding: utf-8 -*-
"""render_a2_arm_b: A2 arm B — paired renders + acoustic measurement.

Study DR s11 (docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md,
DR-1 authorized, source module ONLY). Arms:
  A  current production renderer (no source configuration) — fresh renders
     through the frozen path (the FE-W1R-01 prefix reference provenance is
     recorded in arm_b_render_gate_out.json; A1's audition wavs pre-date the
     d53fe2b aspiration map and are NOT reused for the paired comparison).
  B  same units/geometry/F0/duration rendered WITH the singer source
     configuration (singer_source_configuration.json): fitted LF controls +
     measured cycle variation + band-aware aspiration.

Units (identical for both arms):
  * the 5 PCF-1 certified finals at the 385 Hz registration register;
  * natF0-matched holds at the fitted natural-span F0s (a@288.7, i@235.9,
    i@324.1, e@290.4, u@370.1). u@394.4 / o@264.8 natural spans are
    confidence-flagged (unstable_f0) and are NOT rendered as matched holds.

Calibration (registered in DR s11.1 step 3 / s11.2 layer 3): the aspiration
HF gain (first-difference white noise, band-aware replacement for the single
beta) is fitted at the ACOUSTIC level on the 'a' final @385 Hz BEFORE the
paired renders, targeting the measured natural 4-8 kHz aperiodicity band
[0.55, 0.76]; the chosen value is written back into the configuration. The
Layer-3 cycle-variation statistics are used AS MEASURED (scale 1.0); if the
resulting HNR lands outside the natural band a scale factor is registered
and written back with the calibration record.

Measurement (A1 instruments, analyze_a1_acoustic_baseline): Praat HNR/CPP,
spectral tilt, formants F1-F4, jitter/shimmer, WORLD band aperiodicity,
envelope distance vs the natural group mean spectrum per vowel, and the
G-ID d_id instrument on audio-side LPC formants vs (a) arm A same-unit and
(b) the certified formants_meas targets. STOP condition (DR s11.4):
audio-side formant drift d_id > 0.10 vs arm A.

Run:  python -X utf8 render_a2_arm_b.py
Out:  a2_arm_b_acoustic_out.json
      arm_b_render_gate_out.json (per_stimulus blocks appended)
      singer_source_configuration.json (aspiration fields finalized)
      sf_audit_a2/ (arm wavs; gitignored per size policy)
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_a1_acoustic_baseline as a1m  # noqa: E402 (same instruments)
from identity_factory.identity_set import d_id  # noqa: E402 (G-ID instrument)
from phoneme_component import component_from_pcf1, P13IdentityContract  # noqa: E402
from phoneme_executable import ExecutionContext, ExecutablePhoneme  # noqa: E402
from render_audition_runtime import render_traj, LF, TARGET_SR  # noqa: E402
from dss_runtime import RuntimeContext, RuntimeState  # noqa: E402
from kl_renderer import KLRenderer, DEFAULT_PARAMS  # noqa: E402
from verify_render_envelope_gate import lpc_formants  # noqa: E402 (FE-AE-01 instrument; the DR s11.4 "audio-side LPC d_id" picker)

OUT_JSON = os.path.join(BASE, "a2_arm_b_acoustic_out.json")
GATE_JSON = os.path.join(BASE, "arm_b_render_gate_out.json")
CFG_JSON = os.path.join(BASE, "singer_source_configuration.json")
STIM_DIR = os.path.join(BASE, "sf_audit_a2")
SR = a1m.SR
RMS_TARGET = a1m.RMS_TARGET
D_ID_MAX = 0.10                      # G-ID bar (measurement instrument, DR s11.4)
NAT_HNR_BAND = [10.7, 24.4]          # measured natural band (A1 evidence)
NAT_AP_4K8K_BAND = [0.55, 0.76]      # measured natural 4-8 kHz band (A1)
NAT_JITTER_RANGE = [0.0028, 0.0300]  # measured natural jitter_local range (A1)
NAT_SHIMMER_RANGE = [0.0166, 0.1763]

# fitted natural-span F0s (non-flagged spans of lf_estimation_out.json)
NAT_F0_UNITS = [("a", 288.7), ("i", 235.9), ("i", 324.1),
                ("e", 290.4), ("u", 370.1)]

HF_GAIN_GRID = [0.0, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30]


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def render_final(v, f0):
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][v],
                               identity_contract=P13IdentityContract())
    traj = ExecutablePhoneme(comp).execute(
        ExecutionContext(f0=float(f0), duration_ms=450.0))
    return traj


def render_arm_a(traj, f0):
    """Frozen production path (no source configuration)."""
    _, buf, _ = render_traj(traj, f0_regime=str(int(round(f0))))
    return np.asarray(buf.data, dtype=np.float64)


def render_arm_b(traj, f0, cfg):
    """Seam path: identical trajectory, singer source configuration loaded."""
    rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                          f0_regime=str(int(round(f0))))
    rstate = RuntimeState()
    r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF),
                   source_config=cfg)
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    y = np.asarray(buf.data, dtype=np.float64)
    # same release fade as render_traj (identical downstream convention)
    n_fade = max(1, int(0.035 * TARGET_SR))
    if y.size > n_fade:
        y = y.copy()
        y[-n_fade:] *= np.linspace(1.0, 0.0, n_fade)
    return y


def interior(y, lo=0.08, hi=0.40):
    return y[int(lo * SR): int(hi * SR)]


def natural_mean_specs():
    """Natural group mean log-spectrum per vowel (sf_audit_a1 wavs)."""
    import glob
    specs = {}
    for p in sorted(glob.glob(os.path.join(BASE, "sf_audit_a1", "nat_*.wav"))):
        v = os.path.basename(p)[4]
        y, sr = a1m.read_wav(p)
        assert sr == SR
        y, _ = a1m.rms_match(y)
        f, S = a1m.mean_logspec(y)
        specs.setdefault(v, []).append(S)
    return ({v: np.mean(ss, axis=0) for v, ss in specs.items()},
            f)


def acoustic_metrics(y, v, nat_spec, f):
    ym, rms_raw = a1m.rms_match(y)
    m = {"rms_raw": rms_raw}
    snd = a1m.parselmouth.Sound(ym, SR)
    m["hnr_db"] = a1m.praat_hnr(snd)
    m["cpp_db"] = a1m.cpp_numpy(ym, SR)
    m["tilt_db_per_hz"] = a1m.spectral_tilt(ym, SR)
    m.update(a1m.praat_formants(ym, SR))
    m.update(a1m.praat_perturbation(ym, SR))
    m.update(a1m.band_aperiodicity(ym))
    spec = a1m.mean_logspec(ym)[1]
    m["envelope_distance_db"] = a1m.envelope_distance(spec, nat_spec, f)
    m.update(a1m.praat_formants(ym, SR))  # descriptive (A1 burg instrument)
    # d_id gate vector: the REGISTERED audio-side instrument (DR s11.4,
    # "audio-side LPC d_id") = FE-AE-01 lpc_formants root picker on the
    # interior vowel hold; scale-invariant, run on the raw interior audio.
    lp = lpc_formants(y, SR, order=None, win_ms=(80.0, 400.0))
    m["formants_f123"] = ([round(float(x), 2) for x in lp[:3]]
                          if lp is not None else None)
    return m


def main() -> int:
    os.makedirs(STIM_DIR, exist_ok=True)
    cfg = json.load(open(CFG_JSON, encoding="utf-8"))
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    certified = {v: pkg["components"][v]["acoustic_signature"]["formants_meas_hz"]
                 for v in ("a", "i", "u", "e", "o")}
    cert_vec = {v: [c["F1"], c["F2"], c["F3"]] for v, c in certified.items()}

    nat_specs, f_axis = natural_mean_specs()

    evidence = {
        "stage": "A2 arm B — paired renders + acoustic measurement (DR s11.4)",
        "study_dr": "docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md s11",
        "date": "2026-10-24",
        "arm_a": "fresh renders, frozen production path (no source configuration)",
        "arm_b": "same trajectories with singer_source_configuration.json loaded (source module ONLY)",
        "units": {"f0385": ["a", "i", "u", "e", "o"],
                  "natF0_matched": [f"{v}@{f0}" for v, f0 in NAT_F0_UNITS],
                  "excluded_flagged_spans": ["u@394.4", "o@264.8"]},
        "acceptance_bands": {"natural_hnr_db": NAT_HNR_BAND,
                             "natural_ap_4k_8k": NAT_AP_4K8K_BAND,
                             "natural_jitter_local": NAT_JITTER_RANGE,
                             "natural_shimmer_local": NAT_SHIMMER_RANGE,
                             "d_id_max_vs_arm_a": D_ID_MAX},
        "calibration": {}, "stimuli": [], "summary": {},
        "stop_conditions": {}, "registered_deviations": [],
    }

    # ---------------- aspiration calibration (arm B, 'a' @385) -------------
    cal_rows = []
    chosen = None
    traj = render_final("a", 385.0)
    y_a = interior(render_arm_a(traj, 385.0))
    y_a, _ = a1m.rms_match(y_a)
    hnr_a_ref = a1m.praat_hnr(a1m.parselmouth.Sound(y_a, SR))
    ap_a_ref = a1m.band_aperiodicity(y_a)["ap_4k_8k"]
    for gain in HF_GAIN_GRID:
        cfg_t = copy.deepcopy(cfg)
        cfg_t["layer3_cycle_variation"]["aspiration"]["hf_noise_gain"] = gain
        yb = interior(render_arm_b(traj, 385.0, cfg_t))
        yb, _ = a1m.rms_match(yb)
        hnr = a1m.praat_hnr(a1m.parselmouth.Sound(yb, SR))
        ap = a1m.band_aperiodicity(yb)["ap_4k_8k"]
        ok_band = NAT_AP_4K8K_BAND[0] <= ap <= NAT_AP_4K8K_BAND[1]
        center = 0.5 * (NAT_HNR_BAND[0] + NAT_HNR_BAND[1])
        row = {"hf_noise_gain": gain, "hnr_db": None if hnr is None else round(hnr, 3),
               "ap_4k_8k": round(ap, 4), "ap_in_band": bool(ok_band),
               "hnr_dist_to_band_center": (None if hnr is None else
                                           round(abs(hnr - center), 3))}
        cal_rows.append(row)
        if ok_band and hnr is not None and np.isfinite(hnr):
            if chosen is None or row["hnr_dist_to_band_center"] < chosen["hnr_dist_to_band_center"]:
                chosen = row
        print(f"cal hf_gain={gain:.2f} HNR={row['hnr_db']} ap_4k_8k={row['ap_4k_8k']}")
    evidence["calibration"] = {
        "unit": "final a @ 385 Hz (interior 0.08-0.40 s, RMS 0.10)",
        "arm_a_reference": {"hnr_db": None if hnr_a_ref is None else round(hnr_a_ref, 3),
                            "ap_4k_8k": round(ap_a_ref, 4)},
        "sweep": cal_rows,
        "chosen": chosen,
        "note": "Layer-3 jitter/shimmer used AS MEASURED (scale 1.0); hf_noise_gain fitted at the acoustic level against the measured natural 4-8 kHz band; HNR distance to the natural-band center breaks ties.",
    }
    if chosen is None:
        evidence["registered_deviations"].append(
            "no hf_noise_gain put ap_4k_8k inside the natural band — keeping gain 0.0 and recording the sweep")
        chosen = next((r for r in cal_rows if r["hf_noise_gain"] == 0.0),
                      {"hf_noise_gain": 0.0})
    hf_gain = float(chosen["hf_noise_gain"])
    cfg["layer3_cycle_variation"]["aspiration"]["hf_noise_gain"] = hf_gain
    cfg["layer3_cycle_variation"]["aspiration"]["status"] = (
        "FITTED — render_a2_arm_b.py acoustic calibration sweep on final a @385 Hz "
        f"(chosen hf_noise_gain={hf_gain}; see a2_arm_b_acoustic_out.json calibration)")
    cfg["layer3_cycle_variation"]["aspiration"]["calibration"] = {
        "date": "2026-10-24", "unit": "a@385",
        "arm_a_ap_4k_8k": round(ap_a_ref, 4),
        "arm_b_ap_4k_8k": chosen.get("ap_4k_8k"),
        "arm_b_hnr_db": chosen.get("hnr_db"),
        "method": "registered sweep " + json.dumps(HF_GAIN_GRID)}
    with open(CFG_JSON, "w", encoding="utf-8") as fp:
        json.dump(cfg, fp, indent=1, ensure_ascii=False)

    # ---------------- paired renders ---------------------------------------
    units = [("final_a_f0385", "a", 385.0)] + \
            [(f"final_{v}_f0385", v, 385.0)
             for v in ("i", "u", "e", "o")] + \
            [(f"final_{v}_f0{int(round(f0))}", v, f0) for v, f0 in NAT_F0_UNITS]
    stim_rows = []
    per_stim = {}
    stop = False
    for name, v, f0 in units:
        traj = render_final(v, f0)
        yA = interior(render_arm_a(traj, f0))
        yB = interior(render_arm_b(traj, f0, cfg))
        a1m.write_wav(os.path.join(STIM_DIR, f"armA_{name}.wav"), yA)
        a1m.write_wav(os.path.join(STIM_DIR, f"armB_{name}.wav"), yB)
        mA = acoustic_metrics(yA, v, nat_specs[v], f_axis)
        mB = acoustic_metrics(yB, v, nat_specs[v], f_axis)
        if mA["formants_f123"] is None or mB["formants_f123"] is None:
            evidence["stop_conditions"]["instrument_failure"] = (
                f"{name}: lpc_formants returned no F1-F3 pick — STOP (measurement instrument, DR s11.4)")
            stop = True
            stim_rows.append({"unit": name, "vowel": v, "f0_hz": f0,
                              "arm_a": mA, "arm_b": mB, "d_id": None})
            break
        d_ba = float(d_id(mB["formants_f123"], mA["formants_f123"]))
        d_bcert = float(d_id(mB["formants_f123"], cert_vec[v]))
        d_acert = float(d_id(mA["formants_f123"], cert_vec[v]))
        row = {"unit": name, "vowel": v, "f0_hz": f0,
               "arm_a": mA, "arm_b": mB,
               "d_id": {"armB_vs_armA": round(d_ba, 4),
                        "armB_vs_certified": round(d_bcert, 4),
                        "armA_vs_certified": round(d_acert, 4),
                        "caveat": "audio-side LPC formants at 385 Hz: harmonic locking pre-declared (FE-W1R-01 Amendment A1); the STOP gate is armB_vs_armA (DR s11.4)"}}
        stim_rows.append(row)
        g4 = bool(d_ba <= D_ID_MAX)
        per_stim[name] = {
            "G4_formant_preservation": {
                "d_id_armB_vs_armA": round(d_ba, 4), "max": D_ID_MAX,
                "ok": g4, "STOP_condition_triggered": bool(not g4)},
            "G5_acceptance": {
                "hnr_arm_a": mA["hnr_db"], "hnr_arm_b": mB["hnr_db"],
                "natural_band": NAT_HNR_BAND,
                "hnr_in_natural_band": bool(mB["hnr_db"] is not None and
                                            NAT_HNR_BAND[0] <= mB["hnr_db"] <= NAT_HNR_BAND[1]),
                "jitter_arm_b": mB["jitter_local"],
                "shimmer_arm_b": mB["shimmer_local"],
                "jitter_in_natural_range": bool(mB["jitter_local"] is not None and
                                                NAT_JITTER_RANGE[0] <= mB["jitter_local"] <= NAT_JITTER_RANGE[1]),
                "shimmer_in_natural_range": bool(mB["shimmer_local"] is not None and
                                                 NAT_SHIMMER_RANGE[0] <= mB["shimmer_local"] <= NAT_SHIMMER_RANGE[1]),
                "ap_4k_8k_arm_b": mB["ap_4k_8k"],
                "ap_4k_8k_in_band": bool(NAT_AP_4K8K_BAND[0] <= mB["ap_4k_8k"] <= NAT_AP_4K8K_BAND[1]),
                "finite_stable": bool(np.isfinite(yB).all() and yB.size > 1000)},
        }
        if not g4:
            stop = True
            evidence["stop_conditions"]["formant_drift"] = (
                f"{name}: d_id(armB vs armA)={d_ba:.4f} > {D_ID_MAX} — STOP (DR s11.4)")
            break
        print(f"{name}: HNR A={mA['hnr_db']} B={mB['hnr_db']} "
              f"d_id(B,A)={d_ba:.4f} d_id(B,cert)={d_bcert:.4f}")

    evidence["stimuli"] = stim_rows
    evidence["stop_conditions"]["triggered"] = bool(stop)

    # ---------------- summary ----------------------------------------------
    def agg(rows, key):
        vals = [r[key] for r in rows if r.get(key) is not None
                and np.isfinite(r[key])]
        return {"mean": round(float(np.mean(vals)), 4), "n": len(vals)} if vals else None

    summary = {}
    for arm in ("arm_a", "arm_b"):
        rows = [{k: r[arm].get(k) for k in
                 ("hnr_db", "cpp_db", "tilt_db_per_hz", "jitter_local",
                  "shimmer_local", "ap_4k_8k", "envelope_distance_db")}
                for r in stim_rows]
        f0385 = rows[:5]
        summary[arm] = {
            "f0385": {k: agg(f0385, k) for k in rows[0]},
            "all_units": {k: agg(rows, k) for k in rows[0]},
        }
    # natural reference bands re-stated from A1 evidence (no re-measurement)
    a1ev = json.load(open(os.path.join(BASE, "a1_acoustic_baseline_out.json"),
                          encoding="utf-8"))
    summary["natural_reference_from_a1"] = {
        "hnr_band_db": NAT_HNR_BAND,
        "ap_4k_8k_band": NAT_AP_4K8K_BAND,
        "jitter_local_range": NAT_JITTER_RANGE,
        "shimmer_local_range": NAT_SHIMMER_RANGE,
        "dss_a1_hnr_mean_f0385": a1ev["group_summary"]["current_dss"]["ALL"]["hnr_db"]["mean"],
    }
    hnr_a = summary["arm_a"]["all_units"]["hnr_db"]["mean"]
    hnr_b = summary["arm_b"]["all_units"]["hnr_db"]["mean"]
    center = 0.5 * (NAT_HNR_BAND[0] + NAT_HNR_BAND[1])
    summary["acceptance"] = {
        "hnr_arm_a_mean": hnr_a, "hnr_arm_b_mean": hnr_b,
        "natural_band_center": center,
        "arm_b_moved_toward_natural": bool(abs(hnr_b - center) < abs(hnr_a - center)),
        "hnr_b_in_natural_band": bool(NAT_HNR_BAND[0] <= hnr_b <= NAT_HNR_BAND[1]),
    }
    evidence["summary"] = summary

    # ---------------- gate file per-stimulus blocks -------------------------
    gate = json.load(open(GATE_JSON, encoding="utf-8"))
    gate["per_stimulus"] = per_stim
    g4_all = all(b["G4_formant_preservation"]["ok"] for b in per_stim.values())
    gate["G4_formant_preservation_all"] = {"pass": bool(g4_all),
                                           "stop_condition_triggered": bool(stop)}
    gate["pass_all"] = bool(gate.get("pass_all") and g4_all)
    with open(GATE_JSON, "w", encoding="utf-8") as fp:
        json.dump(gate, fp, indent=1, ensure_ascii=False)

    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(evidence, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON)
    print("wrote per-stimulus blocks to", GATE_JSON)
    print("calibration chosen:", chosen)
    print("STOP triggered:", stop)
    return 1 if stop else 0


if __name__ == "__main__":
    raise SystemExit(main())
