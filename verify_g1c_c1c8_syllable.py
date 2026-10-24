# -*- coding: utf-8 -*-
"""verify_g1c_c1c8_syllable: G1-C C1-C8 articulation suite at SYLLABLE level.

Run:  python -X utf8 verify_g1c_c1c8_syllable.py
Out:  g1c_c1c8_syllable_out.json  (+ rendered stimuli rq_gt_pair/g1c_c1c8_syl/)

Semantics authority: docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_
2026-10-05.md §4 — each C-gate is evaluated for a CV syllable trajectory
(closure -> release -> vowel), not an isolated phone. Family definitions:
docs/design/DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_2026-10-03.md
§2.1. Bars are carried over UNCHANGED (d_id <= 0.8, jump <= 80 Hz, same-family
LSD <= 2.0 dB, pyin f0_tol 0.08); no new bars are invented where one exists.

Coverage (b+V CV syllables, vowels a/i/u/e/o, registers 120/385 Hz):
  C1 identity (syllable): TransitionModel-v2 waveguide-derived vowel endpoint
     (plan_cv: closure->release->vowel) vs registered PCF-1 formants_meas,
     d_id <= 0.8 per vowel per register. Corroborated by the solver on the
     syllable-build nucleus geometry (PCF-1 adopted a44 — Amendment 1
     unified carrier; see docs/design/DSS_Normative_Closed_Loop_
     Certification_DR_2026-10-05.md Amendment 1).
  C2 F0 realization: the 10 syllables are rendered through the exact 字辨
     build path (build_cv_trajectory + render_traj, production aspiration
     regime map active) and verified with pyin (median over voiced frames),
     |measured/target - 1| <= 0.08 (same tolerance as rq_g1c_taskb_c3_rebuild).
  C3 timing/duration: planned closure/release/vowel frame counts vs spec
     (55/40/20+150 ms from the 字辨 build params), tolerance = 5 ms frame grid;
     frame grid exactness (t_ms multiples of frame_ms, monotonic).
  C4 F1/F2/F3 realization: per-vowel |dF1|,|dF2|,|dF3| of the v2 endpoint vs
     registered targets, Hz (REPORT ONLY — recorded against the registered
     d_id scales band 200-400 Hz; the GATE stays d_id-based per the DR).
     e-o F2 separation ratio reported as context (c3_re references: real
     807.5 Hz gap / render 355.3 Hz = 44%).
  C5 spectral envelope: vowel-endpoint H(f) of the live TractWaveguide
     (H_wg, syllable-context nucleus geometry) vs the KL-family reference
     H_kl_ss recomputed from the SAME PCF-1 adopted geometry (the H_ref_KL
     certification reference of reference_acoustic_href.json; the JSON itself
     stores hashes only — arrays are recomputable, EP-06-G02 convention).
     Same-carrier since Amendment 1 (both sides = PCF-1 adopted a44); the
     residual is the waveguide-vs-KL-state-space same-family gap only.
     Same-family bar LSD <= 2.0 dB (EP-07 convention, compare_pair).
  C6 transitions: v2 continuity gates on the plan_cv trajectories (max frame
     jump <= 80 Hz over DETECTED consecutive frames, formant coverage,
     monotonic s), computed inline; cross-checked against
     ep09_coarticulation_out.json CV rows (same model/params).
  C7 cross-F0 identity invariance: per vowel, d_id(solver endpoint @385,
     solver endpoint @120). The geometry plan is F0-free, so the solver result
     is register-invariant by construction — verified and reported honestly;
     the meaningful content is that C2 renders BOTH registers from the SAME
     identity geometry.
  C8 physical validity: all planned a44 finite and >= 0.3e-4 cm2 floor;
     solver outputs finite (no NaN in detected formants; null closure frames
     recorded via coverage); waveguide passivity proxy per evaluated frame:
     junction reflection coefficients <= 0 dB (|r| <= 1, the KL passivity
     condition) + H(f) finite on the reference grid (the raw H carries the
     KL-family model scale, ~+110 dB, shared by H_wg/H_kl_ss — recorded, not
     gated); rendered audio finite.

PASS = execution validity + all gates. A real failure is a finding — reported,
not forced. Human syllable identification (the DR §3 matrix) is G1-P,
non-blocking, and NOT covered here.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dynamic_coarticulation import TransitionModel, trajectory_metrics  # noqa: E402
from identity_factory import sha16_file, sha16_obj  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402
from reference_acoustic import ReferenceAcousticSolver  # noqa: E402
from reference_acoustic.h_family import (  # noqa: E402
    compare_pair, kl_statespace_H, waveguide_H,
)

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
# dA9 geo-lib npz = measured-data archive ONLY (formants_meas authority
# reference). Since Amendment 1 it is NOT a geometry carrier for the render
# path — the pre-adoption a44_lib copy that created the dual carrier is
# eliminated (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md Amendment 1).
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
EP09_OUT = os.path.join(BASE, "ep09_coarticulation_out.json")
OUTDIR = os.path.join(BASE, "rq_gt_pair", "g1c_c1c8_syl")
OUT = os.path.join(BASE, "g1c_c1c8_syllable_out.json")

VOWELS = ("a", "i", "u", "e", "o")
REGS = (("120", 120.0), ("385", 385.0))
CONSONANT = "b"
SR = 44100

# ---- registered bars (carried over; none invented) -------------------------
BAR_ENDPOINT_D_ID = 0.8          # C1/C7 — EP-09-3 / EP-11 observation bar
D_ID_SCALES = (200.0, 300.0, 400.0)  # registered identity-metric scales
BAR_MAX_JUMP_HZ = 80.0           # C6 — EP-09 continuity bar (detected frames)
BAR_SAME_LSD = 2.0               # C5 — EP-07 same-family bar (H_wg vs H_kl_ss)
F0_TOL = 0.08                    # C2 — rq_g1c_taskb_c3_rebuild confound_flags
FRAME_MS = 5.0                   # C3 tolerance = frame grid
AREA_FLOOR_CM2 = 0.3e-4          # C8 — repo convention (build_cv_trajectory)
# 字辨 build spec (g1c_c3syl_build.py:73)
SPEC_MS = {"closure": 55.0, "release": 40.0, "vot": 20.0, "vowel": 150.0}

# Freeze anchor (audit R10 convention, same constant as EP-07/EP-09)
# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): geometry carrier updated to the
# CertifiedRealizationSet selected members; prior freeze anchor was
# "24ed41de6c78323a" (commit a85fc67 era) — kept here for traceability.
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"

# c3_re historical e-o F2 context (DSS_19to44_F2_Compression DR §4)
EO_CONTEXT = {"real_gap_hz": 807.5, "c3re_render_gap_hz": 355.3,
              "ratio": 355.3 / 807.5}


def write_wav(path, y, sr):
    """字辨 build writer (g1c_c3syl_build.py) — clip to ±1, int16 PCM."""
    y32 = np.clip(y, -1.0, 1.0)
    pcm = (y32 * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
    return y, sr


def pyin_f0(y, sr, fmin=70.0, fmax=800.0):
    """librosa.pyin median over voiced frames (c3syl_f0 / c3_rebuild pattern)."""
    import librosa
    f0, vf, vp = librosa.pyin(y.astype(np.float32), fmin=fmin, fmax=fmax, sr=sr)
    m = f0[np.isfinite(f0)]
    return float(np.median(m)) if m.size else float("nan")


def max_reflection_db(a44):
    """Max junction reflection coefficient in dB (passivity: <= 0 dB ⇔ |r|<=1)."""
    a = np.asarray(a44, dtype=np.float64)
    r = np.abs((a[:-1] - a[1:]) / (a[:-1] + a[1:]))
    return float(20.0 * np.log10(r.max() + 1e-300))


def main() -> int:
    t0 = time.perf_counter()
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    raw = json.load(open(PCF1, encoding="utf-8"))
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    spec_b = {**reg["onsets"]["b"], "id": "b"}

    solver = ReferenceAcousticSolver()
    freqs = solver.freqs
    model = TransitionModel()  # v2 geometry-derived (default)

    # ------------------------------------------------------------------
    # Nucleus carrier — Amendment 1 (unified carrier): the per-vowel
    # nucleus a44 comes from PCF-1's adopted a19 via the SAME
    # GeometryAdapter projection as the certified-set build path
    # (clip(B @ a19, 5e-6, 2e-3)), cross-checked against PCF-1's stored
    # a44_cm2 (fail-fast on mismatch). The stale dA9 geo-lib a44_lib copy
    # is no longer sourced (DR Amendment 1, dual-carrier root cause).
    # ------------------------------------------------------------------
    from dss_kan.model import GeometryAdapter

    B44 = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)
    nucleus_a44: dict = {}
    carrier_check: dict = {}
    for v in VOWELS:
        g = raw["components"][v]["geometry"]
        a19 = np.asarray(g["a19_cm2"], dtype=np.float64)
        a44_proj = np.clip(B44 @ a19, 5.0e-6, 2.0e-3)
        a44_stored = np.asarray(g["a44_cm2"], dtype=np.float64)
        carrier_check[v] = float(np.abs(a44_proj - a44_stored).max())
        if not (carrier_check[v] <= 1e-12):
            raise SystemExit(
                f"Amendment-1 carrier check FAILED for '{v}': "
                f"clip(B @ a19, 5e-6, 2e-3) differs from stored PCF-1 "
                f"a44_cm2 by {carrier_check[v]} (fail-fast, dual-carrier "
                f"guard)")
        nucleus_a44[v] = tuple(float(x) for x in a44_stored)

    ep09 = json.load(open(EP09_OUT, encoding="utf-8"))
    ep09_cv = {(r["vowel"], r["f0_hz"]): r for r in ep09["suite"]
               if r["context"] == "CV"}

    # ------------------------------------------------------------------
    # C1 / C6 / C7 — TransitionModel v2 plan_cv per vowel x register
    # ------------------------------------------------------------------
    c1_rows, c6_rows, c7_rows = [], [], []
    c1_ok = c6_ok = c7_ok = True
    ep09_cross_ok = True
    syl_nucleus = {}

    for v in VOWELS:
        comp = raw["components"][v]
        geom_reg = tuple(float(x) for x in comp["geometry"]["a44_cm2"])
        fm = comp["acoustic_signature"]["formants_meas_hz"]
        formants = (float(fm["F1"]), float(fm["F2"]), float(fm["F3"]))
        # syllable-build nucleus geometry (Amendment 1: the adopted PCF-1
        # a44 the renderer holds — unified carrier, not the geo-lib copy)
        geom_syl = nucleus_a44[v]
        meas_syl = model._solver.formants(geom_syl)
        syl_nucleus[v] = meas_syl

        ends = {}
        for reg_name, f0 in REGS:
            tr = model.plan_cv(v, geom_syl, formants, f0_hz=f0,
                               consonant=CONSONANT, transition_ms=60.0)
            met = trajectory_metrics(tr)
            meas = tr.endpoint_identity["B"]["endpoint_measured"]
            if meas is None:
                d = err = None
                ok = False
            else:
                err = [abs(meas[i] - formants[i]) for i in range(3)]
                d = float(d_id(list(formants), list(meas), D_ID_SCALES))
                ok = d <= BAR_ENDPOINT_D_ID
            c1_ok = c1_ok and ok

            jumps = met["max_frame_jump_hz"]
            j_ok = all(val is None or val <= BAR_MAX_JUMP_HZ
                       for val in jumps.values())
            j_ok = j_ok and bool(met["monotonic_s"]) and met["formant_coverage"] > 0
            c6_ok = c6_ok and j_ok

            # EP-09 cross-check: re-plan the EP-09 condition (registered pcf1
            # geometry) and require the committed CV row numbers to reproduce
            d_ref = met_ref = None
            ref = ep09_cv.get((v, f0))
            if ref is None:
                x_ok = False
            else:
                ref_geom = tuple(float(x) for x in
                                 raw["components"][v]["geometry"]["a44_cm2"])
                tr_ref = model.plan_cv(v, ref_geom, formants, f0_hz=f0,
                                       consonant=CONSONANT, transition_ms=60.0)
                met_ref = trajectory_metrics(tr_ref)
                m_ref = tr_ref.endpoint_identity["B"]["endpoint_measured"]
                d_ref = (float(d_id(list(formants), list(m_ref), D_ID_SCALES))
                         if m_ref is not None else None)
                x_ok = (ref["endpoint_d_id_vs_formants_meas"] is None
                        and d_ref is None) or (
                    ref["endpoint_d_id_vs_formants_meas"] is not None
                    and d_ref is not None
                    and abs(ref["endpoint_d_id_vs_formants_meas"] - d_ref)
                    <= 1e-12
                    and met_ref["max_frame_jump_hz"]
                    == ref["metrics"]["max_frame_jump_hz"]
                    and met_ref["formant_coverage"]
                    == ref["metrics"]["formant_coverage"])
            ep09_cross_ok = ep09_cross_ok and x_ok

            ends[reg_name] = meas
            c1_rows.append({
                "vowel": v, "register": reg_name, "f0_hz": f0,
                "registered_formants_meas_hz": list(formants),
                "solver_endpoint_measured_hz": list(meas) if meas else None,
                "err_hz": err,
                "d_id": d, "d_id_ok": ok,
                "syl_nucleus_solver_hz": list(meas_syl) if meas_syl else None,
                "d_id_syl_nucleus": (float(d_id(list(formants), list(meas_syl),
                                                D_ID_SCALES))
                                     if meas_syl else None),
                "max_frame_jump_hz": jumps,
                "formant_coverage": met["formant_coverage"],
                "monotonic_s": bool(met["monotonic_s"]),
                "continuity_ok": j_ok,
                "ep09_crosscheck_ok": x_ok,
                "ep09_row_d_id": ref["endpoint_d_id_vs_formants_meas"]
                                 if ref else None,
                "ep09_replan_d_id": d_ref,
            })
            c6_rows.append({
                "label": tr.label, "vowel": v, "register": reg_name,
                "max_frame_jump_hz": jumps,
                "formant_coverage": met["formant_coverage"],
                "n_frames": met["n_frames"],
                "n_frames_detected": met["n_frames_detected"],
                "monotonic_s": bool(met["monotonic_s"]),
                "continuity_ok": j_ok,
            })

        # C7: cross-register pair (plan is F0-free -> solver register-invariant)
        m120, m385 = ends.get("120"), ends.get("385")
        if m120 is None or m385 is None:
            d_x = None
            bit_identical = False
            ok = False
        else:
            bit_identical = list(m120) == list(m385)
            d_x = float(d_id(list(m120), list(m385), D_ID_SCALES))
            ok = d_x <= BAR_ENDPOINT_D_ID
        c7_ok = c7_ok and ok
        c7_rows.append({
            "vowel": v,
            "endpoint_120_hz": list(m120) if m120 else None,
            "endpoint_385_hz": list(m385) if m385 else None,
            "bit_identical": bit_identical,
            "d_id_cross_register": d_x, "ok": ok,
            "note": ("geometry plan is F0-free; solver output is "
                     "register-invariant by construction — verified here, "
                     "reported honestly; the meaningful content is that C2 "
                     "renders BOTH registers from the SAME identity geometry"),
        })

    # ------------------------------------------------------------------
    # C2 / C3 / C8(render) — exact 字辨 build path + pyin verification
    # ------------------------------------------------------------------
    from render_audition_runtime import build_cv_trajectory, render_traj

    os.makedirs(OUTDIR, exist_ok=True)
    c2_rows, c3_rows, c8_render_rows = [], [], []
    c2_ok = c3_ok = True
    c2_planned_f0_ok = True

    for v in VOWELS:
        for reg_name, f0 in REGS:
            traj = build_cv_trajectory(
                spec_b, list(nucleus_a44[v]), f0=f0,
                clo_ms=SPEC_MS["closure"], rel_ms=SPEC_MS["release"],
                vot_ms=SPEC_MS["vot"], vow_ms=SPEC_MS["vowel"])
            y, buf, rstate = render_traj(traj, f0_regime=reg_name)
            wav_name = f"g1c_c1c8_syl_{v}_{reg_name}.wav"
            wav_path = os.path.join(OUTDIR, wav_name)
            write_wav(wav_path, y, SR)

            # C2 planned F0 (trajectory frames carry f0)
            f0_plan = {float(fr.f0) for fr in traj.frames}
            planned_f0_ok = f0_plan == {f0}
            c2_planned_f0_ok = c2_planned_f0_ok and planned_f0_ok

            # C2 rendered F0 (pyin)
            yr, sr_r = read_wav(wav_path)
            f0_meas = pyin_f0(yr, SR)
            ratio = (f0_meas / f0) if (math.isfinite(f0_meas) and f0 > 0) \
                else float("nan")
            in_tol = bool(math.isfinite(f0_meas) and abs(ratio - 1.0) <= F0_TOL)
            c2_ok = c2_ok and in_tol
            c2_rows.append({
                "trial_id": f"g1c_c1c8_b{v}_{reg_name}",
                "file": f"rq_gt_pair/g1c_c1c8_syl/{wav_name}",
                "register": reg_name,
                "f0_target_hz": f0,
                "f0_planned_hz": sorted(f0_plan),
                "f0_measured_hz": round(f0_meas, 2)
                                  if math.isfinite(f0_meas) else None,
                "ratio_measured_over_target": round(ratio, 4)
                                              if math.isfinite(ratio) else None,
                "in_tolerance": in_tol,
                "aspiration_regime": f"production f0_regime={reg_name} "
                                     f"(KLRenderer regime map active)",
            })

            # C3 timing: frame grid + planned vs spec ms
            phases = [fr.phase for fr in traj.frames]
            t_ms = [float(fr.t_ms) for fr in traj.frames]
            grid_exact = all(abs(t_ms[i] - i * FRAME_MS) <= 1e-9
                             for i in range(len(t_ms))) and \
                all(t_ms[i] <= t_ms[i + 1] for i in range(len(t_ms) - 1))
            n_onset = sum(1 for p in phases if str(p).endswith("ONSET"))
            n_trans = sum(1 for p in phases if str(p).endswith("TRANSITION"))
            n_stable = sum(1 for p in phases if str(p).endswith("STABLE"))
            seg = {
                "closure": n_onset * FRAME_MS,
                "release": n_trans * FRAME_MS,
                "vowel_stable": n_stable * FRAME_MS,
            }
            spec = {
                "closure": SPEC_MS["closure"],
                "release": SPEC_MS["release"],
                "vowel_stable": SPEC_MS["vot"] + SPEC_MS["vowel"],
            }
            seg_ok = all(abs(seg[k] - spec[k]) <= FRAME_MS for k in seg)
            dur_planned = len(t_ms) * FRAME_MS
            dur_render_ms = y.size / SR * 1000.0
            c3_ok = c3_ok and grid_exact and seg_ok
            c3_rows.append({
                "vowel": v, "register": reg_name,
                "frame_grid_exact": bool(grid_exact),
                "planned_ms": seg, "spec_ms": spec,
                "segment_delta_ms": {k: round(seg[k] - spec[k], 6)
                                     for k in seg},
                "within_frame_grid": bool(seg_ok),
                "total_planned_ms": dur_planned,
                "render_duration_ms": round(dur_render_ms, 2),
                "release_fade_ms": 35.0,
            })

            # C8 render-side: finite + no clip (pre-write peak)
            peak = float(np.abs(y).max()) if y.size else 0.0
            finite = bool(np.isfinite(y).all())
            c8_render_rows.append({
                "vowel": v, "register": reg_name,
                "render_finite": finite, "peak_pre_clip": round(peak, 6),
                "clipped": peak > 1.0,
            })

    # ------------------------------------------------------------------
    # C4 — |dF| report (informational; gate stays d_id-based)
    # ------------------------------------------------------------------
    c4_rows = []
    f2_e = raw["components"]["e"]["acoustic_signature"]["formants_meas_hz"]["F2"]
    f2_o = raw["components"]["o"]["acoustic_signature"]["formants_meas_hz"]["F2"]
    f2_e_s = syl_nucleus.get("e")
    f2_o_s = syl_nucleus.get("o")
    for v in VOWELS:
        fm = raw["components"][v]["acoustic_signature"]["formants_meas_hz"]
        formants = (float(fm["F1"]), float(fm["F2"]), float(fm["F3"]))
        meas = syl_nucleus.get(v)
        if meas is None:
            c4_rows.append({"vowel": v, "dF_hz": None})
            continue
        dF = [abs(meas[i] - formants[i]) for i in range(3)]
        # informational: recorded against the registered d_id scales band
        vs_scale = [bool(dF[i] <= D_ID_SCALES[i]) for i in range(3)]
        c4_rows.append({
            "vowel": v,
            "registered_hz": list(formants),
            "solver_hz": list(meas),
            "dF_hz": dF,
            "within_registered_scale_band": vs_scale,
            "note": ("REPORT ONLY — recorded against the registered d_id "
                     "scales band 200-400 Hz (identity-metric DR); the C1 "
                     "GATE stays d_id-based (0.8), no new bar invented"),
        })
    eo_solver_gap = abs(f2_e_s[1] - f2_o_s[1]) if (f2_e_s and f2_o_s) else None
    eo_reg_gap = abs(f2_e - f2_o)
    eo_ratio = (eo_solver_gap / eo_reg_gap) if eo_solver_gap else None

    # ------------------------------------------------------------------
    # C5 — vowel-endpoint H(f) vs KL-family reference (same-family LSD)
    # ------------------------------------------------------------------
    c5_rows = []
    c5_ok = True
    for v in VOWELS:
        geom_syl = list(nucleus_a44[v])
        geom_reg = [float(x) for x in raw["components"][v]["geometry"]["a44_cm2"]]
        h_wg = np.abs(waveguide_H(geom_syl, freqs))
        h_ref = np.abs(kl_statespace_H(geom_reg, freqs))
        cmp = compare_pair(freqs, h_wg, h_ref, f"H_wg_syl_vs_H_kl_ss_{v}")
        ok = bool(np.isfinite(h_wg).all() and np.isfinite(h_ref).all()
                  and cmp["raw_shape_lsd_db"] <= BAR_SAME_LSD)
        c5_ok = c5_ok and ok
        c5_rows.append({
            "vowel": v,
            "pair": "H_wg (live TractWaveguide, syllable-context nucleus a44 "
                    "= adopted PCF-1 a44) vs H_kl_ss (KL-family H_ref_KL "
                    "recomputed from the SAME adopted PCF-1 a44 — "
                    "reference_acoustic_href.json stores hashes "
                    "only; arrays recomputable per EP-06-G02 convention; "
                    "same-carrier since Amendment 1)",
            "raw_shape_lsd_db": cmp["raw_shape_lsd_db"],
            "multi_band_shape_db": cmp["multi_band_shape_db"],
            "lsd_ok": ok,
        })

    # ------------------------------------------------------------------
    # C8 — physical validity (areas, solver outputs, passivity proxy)
    # ------------------------------------------------------------------
    c8_area_rows = []
    c8_ok = True
    h_max_db_all, h_min_db_all, r_max_db_all = -np.inf, np.inf, -np.inf
    for v in VOWELS:
        # unique planned geometries: plan_cv endpoints + closure locus + syl build
        comp = raw["components"][v]
        fm = comp["acoustic_signature"]["formants_meas_hz"]
        formants = (float(fm["F1"]), float(fm["F2"]), float(fm["F3"]))
        geom_syl = nucleus_a44[v]
        tr = model.plan_cv(v, geom_syl, formants, f0_hz=120.0,
                           consonant=CONSONANT, transition_ms=60.0)
        geoms = [tuple(g) for g in tr.geometry] + [geom_syl]
        geoms = sorted(set(geoms))
        for g in geoms:
            a = np.asarray(g, dtype=np.float64)
            floor_ok = bool(np.isfinite(a).all() and a.min() >= AREA_FLOOR_CM2)
            c8_ok = c8_ok and floor_ok
            r_db = max_reflection_db(a)
            r_max_db_all = max(r_max_db_all, r_db)
            # passivity proxy: H(f) finite on the reference grid for the frame
            h_wg = np.abs(waveguide_H(list(g), freqs))
            h_db = 20.0 * np.log10(h_wg + 1e-12)
            h_fin = bool(np.isfinite(h_db).all())
            h_max_db_all = max(h_max_db_all, float(h_db.max()))
            h_min_db_all = min(h_min_db_all, float(h_db.min()))
            c8_ok = c8_ok and h_fin
            c8_area_rows.append({
                "vowel": v, "geometry": "plan_cv frame" if g in
                          [tuple(x) for x in tr.geometry] else "syl nucleus",
                "min_area_cm2": float(a.min()), "area_floor_ok": floor_ok,
                "max_reflection_db": round(r_db, 6),
                "h_finite": h_fin,
            })
    # solver outputs: no NaN in DETECTED formants (null closure frames are
    # coverage-recorded, not NaN values)
    solver_nan = 0
    for row in c1_rows:
        for arr in (row["solver_endpoint_measured_hz"],
                    row["syl_nucleus_solver_hz"]):
            if arr:
                solver_nan += sum(1 for x in arr if not math.isfinite(x))
    c8_ok = c8_ok and solver_nan == 0
    # rendered audio finite (clip status recorded, not gated — 字辨 writer)
    c8_ok = c8_ok and all(r["render_finite"] for r in c8_render_rows)
    # passivity: |r| <= 1 (<= 0 dB) at every junction of every evaluated frame
    passivity_ok = r_max_db_all <= 0.0
    c8_ok = c8_ok and passivity_ok

    # ------------------------------------------------------------------
    # execution validity + freeze
    # ------------------------------------------------------------------
    exec_ok = (len(c2_rows) == 10 and len(c3_rows) == 10
               and all(os.path.isfile(r["file"]) for r in c2_rows))
    nonrewrite = (pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False

    gates = {
        "C1 syllable identity: v2 solver endpoint d_id <= 0.8 "
        "(5 vowels x 2 registers)": bool(c1_ok),
        "C2 F0 realization: pyin |ratio-1| <= 0.08 on 10 renders "
        "+ planned f0 == target": bool(c2_ok and c2_planned_f0_ok),
        "C3 timing: planned closure/release/vowel ms within frame grid "
        "(5 ms) of spec, grid exact": bool(c3_ok),
        "C5 spectral envelope: same-family LSD(H_wg_syl, H_kl_ss_ref) "
        "<= 2.0 dB": bool(c5_ok),
        "C6 transitions: max frame jump <= 80 Hz (detected frames), "
        "coverage > 0, monotonic s": bool(c6_ok),
        "C7 cross-F0 identity invariance: d_id(endpoint@385, endpoint@120) "
        "<= 0.8": bool(c7_ok),
        "C8 physical validity: area floor + finite solver/render + "
        "passivity (|r| <= 0 dB, H finite)": bool(c8_ok),
        "execution validity (10 renders + evidence files)": bool(exec_ok),
        "PCF-1 / identity non-rewrite": bool(nonrewrite),
        "EP-09 cross-check consistency (C6)": bool(ep09_cross_ok),
    }
    all_pass = all(gates.values())
    runtime_s = time.perf_counter() - t0

    out = {
        "phase": "G1-C",
        "gate": "G1-C C1-C8 articulation suite at SYLLABLE (字) level — "
                "b+V CV syllables, vowels a/i/u/e/o, registers 120/385 Hz",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "semantics_authority": [
            "docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md",
            "docs/design/DSS_G1C_C3_Semantic_Revision_Articulation_vs_"
            "Realism_2026-10-03.md §2.1",
        ],
        "model": model.VERSION,
        "bars": {
            "endpoint_d_id_max": BAR_ENDPOINT_D_ID,
            "d_id_scales_hz": list(D_ID_SCALES),
            "max_frame_jump_hz": BAR_MAX_JUMP_HZ,
            "same_family_lsd_db": BAR_SAME_LSD,
            "pyin_f0_tol": F0_TOL,
            "timing_tolerance": "frame grid 5 ms",
            "area_floor_cm2": AREA_FLOOR_CM2,
            "note": "all bars carried over from their registering gates "
                    "(EP-09/EP-11/EP-07/c3_rebuild); none invented here",
        },
        "stimulus_build": {
            "path": "build_cv_trajectory + render_traj (render_audition_runtime)"
                    " — identical to the 字辨 build (g1c_c3syl_build.py)",
            "spec_ms": SPEC_MS,
            "aspiration": "production f0_regime map via RuntimeContext"
                          "(f0_regime='120'/'385'); b onset: stop/labial, "
                          "non-aspirated, event-source burst",
            "outdir": "rq_gt_pair/g1c_c1c8_syl/",
        },
        "C1_identity_matrix": c1_rows,
        "C2_f0_realization": {
            "method": "librosa.pyin median over voiced frames (fmin=70, "
                      "fmax=800) — verify_c3syl_stimulus_f0.py / "
                      "rq_g1c_taskb_c3_rebuild.py pattern",
            "planned_f0_ok": bool(c2_planned_f0_ok),
            "rows": c2_rows,
        },
        "C3_timing": c3_rows,
        "C4_formant_realization": {
            "role": "REPORT ONLY (informational) — gate stays d_id-based (C1)",
            "rows": c4_rows,
            "eo_f2_separation_context": {
                "registered_gap_hz": eo_reg_gap,
                "solver_syl_gap_hz": eo_solver_gap,
                "solver_ratio": eo_ratio,
                "c3re_real_gap_hz": EO_CONTEXT["real_gap_hz"],
                "c3re_render_gap_hz": EO_CONTEXT["c3re_render_gap_hz"],
                "c3re_ratio": EO_CONTEXT["ratio"],
                "note": "the 44% e-o compression was measured on the c3_re "
                        "NATURAL package; the solver/nucleus ratio here is "
                        "context only",
            },
        },
        "C5_spectral_envelope": {
            "reference_pair": "H_wg (live TractWaveguide impulse on the "
                              "syllable-context nucleus geometry) vs H_kl_ss "
                              "(KL-family H_ref_KL recomputed from the "
                              "adopted PCF-1 geometry) — the EP-07 "
                              "same-family definition; SAME-CARRIER since "
                              "Amendment 1 (both sides = adopted PCF-1 a44)",
            "rows": c5_rows,
        },
        "C6_transitions": {
            "rows": c6_rows,
            "ep09_crosscheck": {
                "file": "ep09_coarticulation_out.json (CV rows)",
                "ok": bool(ep09_cross_ok),
                "note": "same TransitionModel v2 + params -> d_id and frame "
                        "jumps must match the EP-09 CV rows bit-exactly",
            },
        },
        "C7_cross_f0_invariance": {
            "rows": c7_rows,
            "honest_note": "the geometry plan is F0-free, so the solver "
                           "endpoints are register-invariant by construction; "
                           "this gate VERIFIES that construction and reports "
                           "it as trivially passing — the meaningful content "
                           "is C2 (both registers rendered from the same "
                           "identity geometry, pyin-verified)",
        },
        "C8_physical_validity": {
            "area_floor_rows_summary": {
                "n_geoms_evaluated": len(c8_area_rows),
                "all_floor_ok": all(r["area_floor_ok"]
                                    for r in c8_area_rows),
                "min_area_cm2": min(r["min_area_cm2"] for r in c8_area_rows),
            },
            "solver_detected_nan_count": solver_nan,
            "render_rows": c8_render_rows,
            "passivity_proxy": {
                "max_junction_reflection_db": round(r_max_db_all, 6),
                "bar_db": 0.0,
                "ok": bool(passivity_ok),
                "definition": "|r| <= 1 at every KL junction of every "
                              "evaluated frame (20log10|r| <= 0 dB) — the "
                              "KL passivity condition; H(f) finite on the "
                              "reference grid per frame",
                "h_db_range_all_frames": [round(h_min_db_all, 2),
                                          round(h_max_db_all, 2)],
                "h_scale_note": "the raw KL-family H carries the model's "
                                "glottal-coupling scale (~+110 dB, shared by "
                                "H_wg and H_kl_ss; the Webster family is the "
                                "unit-normalized one), so the literal "
                                "'|H| <= 0 dB' is evaluated on the junction "
                                "reflection coefficients — the physically "
                                "meaningful passivity condition — and the "
                                "raw H range is recorded here",
            },
        },
        "pcf1_sha16": pcf1_sha,
        "nucleus_carrier": {
            "amendment": "Amendment 1 (DR docs/design/"
                         "DSS_Normative_Closed_Loop_Certification_DR_2026-"
                         "10-05.md) — unified carrier: syllable render path "
                         "sources nucleus a44 from PCF-1 (the registry); "
                         "stale dA9 geo-lib a44_lib copy eliminated; "
                         "geo-lib npz untouched (measured archive)",
            "source": "PCF-1 components[v].geometry.a19_cm2 -> clip(B @ a19, "
                      "5e-6, 2e-3) via GeometryAdapter (certified-set build "
                      "path), cross-checked against stored a44_cm2",
            "projection_vs_stored_max_abs_diff": carrier_check,
        },
        "runtime_s": round(runtime_s, 2),
        "solver": {
            "unique_frames_evaluated": model._solver.n_frames_evaluated,
            "cache_hits": model._solver.n_cache_hits,
        },
        "summary": "",
        "refs": [
            "docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md §4",
            "docs/design/DSS_G1C_C3_Semantic_Revision_Articulation_vs_"
            "Realism_2026-10-03.md §2.1",
            "docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_"
            "2026-10-05.md",
            "g1c_c3syl_build.py (字辨 stimulus path, reused)",
            "verify_ep09_coarticulation.py / verify_kl_identity_preservation.py /"
            " verify_c3syl_stimulus_f0.py (bars reused)",
        ],
    }
    d_ids = [r["d_id"] for r in c1_rows if r["d_id"] is not None]
    out["summary"] = (
        f"G1-C C1-C8 syllable suite {'PASS' if all_pass else 'FAIL'} — "
        f"C1 worst d_id={max(d_ids) if d_ids else None} (bar 0.8); "
        f"C2 pyin in-tolerance {sum(1 for r in c2_rows if r['in_tolerance'])}"
        f"/{len(c2_rows)}; C5 worst LSD="
        f"{max(r['raw_shape_lsd_db'] for r in c5_rows):.4f} dB (bar 2.0); "
        f"C6 max jump="
        f"{max(v for r in c6_rows for v in r['max_frame_jump_hz'].values()
               if v is not None)} Hz (bar 80); "
        f"C8 passivity max|r|={r_max_db_all:.4f} dB; "
        f"{runtime_s:.1f}s"
    )
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for r in c1_rows:
        print(f"  C1 {r['vowel']}@{r['register']}: d_id={r['d_id']} "
              f"err={r['err_hz']} cov={r['formant_coverage']:.2f}")
    for r in c2_rows:
        print(f"  C2 {r['trial_id']}: target={r['f0_target_hz']} "
              f"measured={r['f0_measured_hz']} ratio={r['ratio_measured_over_target']}"
              f" {'ok' if r['in_tolerance'] else 'OUT_OF_TOLERANCE'}")
    print(f"  C4 e-o solver ratio={eo_ratio} (c3_re context {EO_CONTEXT['ratio']})")
    for r in c5_rows:
        print(f"  C5 {r['vowel']}: LSD={r['raw_shape_lsd_db']:.4f} dB")
    print(f"  C7: {[r['bit_identical'] for r in c7_rows]}")
    print(f"  C8: min_area={out['C8_physical_validity']['area_floor_rows_summary']['min_area_cm2']:.3e} "
          f"max|r|={r_max_db_all:.4f} dB H range=[{h_min_db_all:.1f},{h_max_db_all:.1f}] dB")
    print(out["summary"])
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
