# -*- coding: utf-8 -*-
"""analyze_a2_arm_b_stop_diagnostics: POST-STOP attribution evidence.

The pre-registered STOP condition of Study DR s11.4 fired on the FIRST arm-B
unit (final_a_f0385): audio-side LPC d_id(armB vs armA) = 0.306 > 0.10.
Per the DR, the arm is halted and reported. THIS script collects the
attribution evidence needed for that report — it renders NO new arm-B
acceptance claims and changes NO gate verdict:

  D1  geometric formant drift: the certified _WaveguideFormantSolver
      (F0-independent, the wave-1 G-ID gate instrument) applied to the
      per-frame geometries of the arm-A and arm-B trajectories. The seam
      replaces ONLY the source samples, so identical geometries must give
      identical picks — any drift here would be a real defect.
  D2  ablation attribution of the audio-side LPC shift on final a @385 Hz:
      A   frozen path (no config);
      B0  singer config with jitter/shimmer = 0, hf_noise_gain = 0
          (fitted LF pulse shape only);
      B1  B0 + measured cycle variation (jitter/shimmer), no HF noise;
      B2  full configuration (= the halted arm B render).
      For each: FE-AE-01 lpc_formants F1/F2/F3, d_id vs arm A, Praat HNR,
      band aperiodicity. Attributes the LPC pole shift between pulse
      SHAPE (B0) and cycle VARIATION (B1-B0).
  D3  fresh arm-A baseline across the 5 PCF-1 finals @385 Hz (current
      frozen path, post-d53fe2b aspiration map): HNR / jitter / shimmer /
      band aperiodicity vs the A1 natural bands. Context: A1's
      current_dss group (HNR 45.7-52.4, ap_4k_8k ~0.30) was measured on
      audition_runtime wavs with STALE provenance (2026-10-03, pre-d53fe2b)
      — the fresh renders re-establish the true arm-A baseline.

Run:  python -X utf8 analyze_a2_arm_b_stop_diagnostics.py
Out:  a2_arm_b_stop_diagnostics_out.json
"""
from __future__ import annotations

import copy
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_a1_acoustic_baseline as a1m  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402
from render_a2_arm_b import (  # noqa: E402 (same render helpers/units)
    render_final, render_arm_a, render_arm_b, interior, NAT_HNR_BAND,
    NAT_AP_4K8K_BAND)
from verify_render_envelope_gate import lpc_formants  # noqa: E402

OUT_JSON = os.path.join(BASE, "a2_arm_b_stop_diagnostics_out.json")
CFG_JSON = os.path.join(BASE, "singer_source_configuration.json")
SR = a1m.SR


def solver_picks(traj, t0_ms=120.0, t1_ms=420.0):
    """Certified _WaveguideFormantSolver picks over the vowel hold —
    identical call pattern to the wave-1 G-ID gate instrument."""
    from dynamic_coarticulation.transition_model import _WaveguideFormantSolver
    from phoneme_executable import Phase
    solver = _WaveguideFormantSolver()
    vals = []
    for st in traj.frames:
        if st.phase == Phase.ONSET:
            continue
        tc = st.t_ms + 5.0
        if tc < t0_ms - 1e-9 or tc > t1_ms + 1e-9:
            continue
        p = solver.formants(tuple(float(x) for x in st.geometry))
        if p:
            vals.append([float(x) for x in p[:3]])
    if not vals:
        return None
    mean = [float(np.mean([v[i] for v in vals])) for i in range(3)]
    return {"mean_f123": [round(x, 2) for x in mean], "n_frames": len(vals)}


def main() -> int:
    cfg = json.load(open(CFG_JSON, encoding="utf-8"))

    def cfg_variant(jitter=0.0, shimmer=0.0, hf_gain=0.0):
        c = copy.deepcopy(cfg)
        c["layer3_cycle_variation"]["jitter_local_std"] = jitter
        c["layer3_cycle_variation"]["shimmer_local_std"] = shimmer
        c["layer3_cycle_variation"]["aspiration"]["hf_noise_gain"] = hf_gain
        return c

    out = {
        "stage": "A2 arm B STOP diagnostics (post-halt attribution; DR s11.4)",
        "study_dr": "docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md s11",
        "date": "2026-10-24",
        "stop_event": "final_a_f0385 audio-side LPC d_id(armB vs armA)=0.3056 > 0.10 (registered instrument FE-AE-01 lpc_formants)",
        "role": "attribution evidence for the STOP report; no gate verdicts, no acceptance claims",
        "D1_waveguide_solver_geometry_drift": [], "D2_ablation": {}, "D3_fresh_arm_a_baseline": [],
        "registered_deviations": [],
    }

    # ---------------- D1: geometry drift via certified solver --------------
    for v in ("a", "i", "u", "e", "o"):
        traj_a = render_final(v, 385.0)
        traj_b = render_final(v, 385.0)
        pa = solver_picks(traj_a)
        pb = solver_picks(traj_b)
        geo_identical = bool(np.array_equal(
            np.asarray(traj_a.geometry_series()),
            np.asarray(traj_b.geometry_series())))
        out["D1_waveguide_solver_geometry_drift"].append({
            "vowel": v,
            "geometries_bit_identical": geo_identical,
            "arm_a_solver_mean_f123": None if pa is None else pa["mean_f123"],
            "arm_b_solver_mean_f123": None if pb is None else pb["mean_f123"],
            "d_id_solver": (round(float(d_id(pa["mean_f123"], pb["mean_f123"])), 6)
                            if pa and pb else None)})
        print("D1", v, geo_identical,
              None if pa is None else pa["mean_f123"],
              None if pb is None else pb["mean_f123"])

    # ---------------- D2: ablation attribution (a @385) --------------------
    traj = render_final("a", 385.0)
    variants = {
        "A": ("frozen path", None),
        "B0": ("fitted LF pulse only (jitter=shimmer=hf=0)",
               cfg_variant(0.0, 0.0, 0.0)),
        "B1": ("B0 + measured cycle variation (hf=0)",
               cfg_variant(cfg["layer3_cycle_variation"]["jitter_local_std"],
                           cfg["layer3_cycle_variation"]["shimmer_local_std"],
                           0.0)),
        "B2": ("full configuration (halted arm B)", cfg),
    }
    fA = None
    for key, (desc, c) in variants.items():
        y = interior(render_arm_a(traj, 385.0) if c is None
                     else render_arm_b(traj, 385.0, c))
        y, _ = a1m.rms_match(y)
        lp = lpc_formants(y, SR, order=None, win_ms=(80.0, 400.0))
        f123 = [round(float(x), 2) for x in lp[:3]] if lp is not None else None
        snd = a1m.parselmouth.Sound(y, SR)
        hnr = a1m.praat_hnr(snd)
        ap = a1m.band_aperiodicity(y)
        jit = a1m.praat_perturbation(y, SR)
        row = {"variant": key, "description": desc, "f123_lpc": f123,
               "hnr_db": None if hnr is None else round(hnr, 3),
               "ap_4k_8k": round(ap["ap_4k_8k"], 4),
               "jitter_local": jit.get("jitter_local"),
               "shimmer_local": jit.get("shimmer_local")}
        if key == "A":
            fA = f123
            row["d_id_vs_A"] = 0.0
        elif fA is not None and f123 is not None:
            row["d_id_vs_A"] = round(float(d_id(f123, fA)), 4)
        else:
            row["d_id_vs_A"] = None
        out["D2_ablation"][key] = row
        print("D2", key, row["f123_lpc"], "d_id", row["d_id_vs_A"],
              "HNR", row["hnr_db"], "ap", row["ap_4k_8k"])

    # ---------------- D3: fresh arm-A baseline (5 finals @385) -------------
    for v in ("a", "i", "u", "e", "o"):
        traj = render_final(v, 385.0)
        y = interior(render_arm_a(traj, 385.0))
        y, _ = a1m.rms_match(y)
        snd = a1m.parselmouth.Sound(y, SR)
        hnr = a1m.praat_hnr(snd)
        jit = a1m.praat_perturbation(y, SR)
        ap = a1m.band_aperiodicity(y)
        row = {"vowel": v, "hnr_db": None if hnr is None else round(hnr, 3),
               "jitter_local": jit.get("jitter_local"),
               "shimmer_local": jit.get("shimmer_local"),
               "ap_4k_8k": round(ap["ap_4k_8k"], 4),
               "hnr_in_natural_band": bool(hnr is not None and
                                           NAT_HNR_BAND[0] <= hnr <= NAT_HNR_BAND[1]),
               "ap_in_natural_band": bool(NAT_AP_4K8K_BAND[0] <= ap["ap_4k_8k"]
                                          <= NAT_AP_4K8K_BAND[1])}
        out["D3_fresh_arm_a_baseline"].append(row)
        print("D3", v, row["hnr_db"], row["ap_4k_8k"],
              "HNR in band:", row["hnr_in_natural_band"],
              "ap in band:", row["ap_in_natural_band"])

    n_hnr = sum(r["hnr_in_natural_band"] for r in out["D3_fresh_arm_a_baseline"])
    n_ap = sum(r["ap_in_natural_band"] for r in out["D3_fresh_arm_a_baseline"])
    out["D3_summary"] = {
        "hnr_in_natural_band": f"{n_hnr}/5",
        "ap_4k_8k_in_natural_band": f"{n_ap}/5",
        "finding": ("fresh arm-A renders (current frozen path, post-d53fe2b "
                    "aspiration map) vs the A1 natural bands; A1's current_dss "
                    "group was measured on stale provenance wavs (registered "
                    "in arm_b_render_gate_out.json)"),
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(out, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
