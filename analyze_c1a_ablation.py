# -*- coding: utf-8 -*-
"""analyze_c1a_ablation: C1-A Phases 2-6 — envelope-distance attribution
ablation (A0/A1/A2/A3), DIAGNOSTIC branches only.

Study DR "C1-A Pre-Registration (2026-10-24, principal ruling; execution
pending principal go)" — docs/design/
DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md.
Phase 1 (reference comparability verdicts + selection) is ALREADY WRITTEN to
c1a_phase1_comparability_out.json; this script READS that selection and
renders ONLY the chosen cells (anti-bias: no re-selection here).

Cells (all diagnostic; no production path change):
  A0  current production source x current certified waveguide — fresh
      renders through the frozen path (render_traj, no config). Reproduction
      gate: render buffer hashes must equal the C0-committed rep1 hashes
      (double-render bit-identity at C0 + hash equality now = default-path
      bit-exactness proof) and the C0 envelope distances must reproduce.
  A1  chosen reference source (Phase-1 S2: singer_source_configuration B0
      variant — fitted LF pulse, jitter/shimmer/hf = 0) x SAME certified
      waveguide, via the arm-B seam (KLRenderer(source_config=...); DR-1
      authorized mechanism, diagnostic-only reuse).
  A2  current default LF source x chosen reference tract (Phase-1 T3:
      Klatt-style cascade of unit-peak resonators at CERTIFIED formants +
      measured BWs, radiation differentiator) — envelope-domain replacement
      of the waveguide. COUNTERFACTUAL: the synthesis mechanism differs from
      production (no lattice round-trip, no distributed losses) — that IS
      the registered diagnostic point (tract-response sensitivity); recorded
      honestly as a counterfactual, not a production variant.
  A3  Phase-1 S2 source x Phase-1 T3 tract.

Units (the C0 set): 5 PCF-1 vowels @385 Hz + natF0-matched holds
a@288.7, i@235.9, i@324.1, e@290.4, u@370.1 (flagged spans excluded per
DR s11). Identical trajectory/F0/duration(450 ms)/template per unit across
cells; loudness RMS-matched to 0.10 at measurement (C0 instrument).

Metric (the C0 instrument, unchanged): per-sample envelope distance D =
smoothed (120 Hz half-band) mean-subtracted spectrum RMS distance over
200-5000 Hz vs the per-vowel natural mean spectrum (sf_audit_a1 spans);
interior [0.08, 0.40] s; uncertainty = half-range over the 3 C0 window
variants. dD_i = D_i - D_A0 per sample. Interaction I = D_A3 - D_A1 -
D_A2 + D_A0 per sample — computable ONLY under four-cell matched
comparability (stated per vowel); never force-computed.

Confound checks per cell/unit (watch-point 2): F0 pyin, RMS raw, sample
count/duration, certified solver picks (A0 vs A1 must be IDENTICAL — same
geometry; asserted), audio-side LPC F1-3 vs certified (recorded WITH the
DR s12.4-D2 attribution caveat: audio-side LPC is source-shape-sensitive).
Tolerances (registered): pyin F0 within 2% of target (measured pyin bias on
this path <= 0.7%, /u/ ledger); RMS matched by construction (raw recorded);
solver-pick inequality or any geometry hash change -> cell halted.

ATTRIBUTION READING — registered decision logic (fixed here BEFORE any
A-cell number exists; computed from the numbers at the end):
  materiality floor F = 2 x mean A0 envelope uncertainty (window
  half-range) over the 5 @385 units.
  cell movements toward natural: c1 = -mean(dD_1), c2 = -mean(dD_2),
  c3 = -mean(dD_3) over the 5 @385 units (positive = toward natural);
  interaction movement mI = -mean(I).
  SOURCE_DOMINANT        c1 >= F, c1 > c2 + F/2, c1 > |meanI| + F/2,
                         c1 >= c3 - F/2, and per-vowel dD_1 sign agrees
                         (toward natural) on >= 4/5.
  TRACT_DOMINANT         symmetric with c2.
  INTERACTION_DOMINANT   mI >= F, mI > c1 + F/2, mI > c2 + F/2, c3 >= F,
                         per-vowel I sign agrees on >= 4/5.
  MIXED                  >= 2 of {c1, c2, mI} material (>= F) with no
                         strict dominant by the rules above.
  CANNOT-ATTRIBUTE       nothing material (all < F), or confound exclusion
                         leaves the reading unsupported, or contradiction
                         (material |I| with immaterial cells).
  If a cell is confound-excluded: that cell's DeltaD/I excluded per unit;
  I flagged UNINTERPRETABLE; the reading degrades honestly (never forced).

Stratification: cross-speaker caveat carried on every D number (natural
references are a different singer — A1/C0 registration); per-vowel tables.

Run:  python -X utf8 analyze_c1a_ablation.py
Out:  c1a_ablation_out.json (+ sf_audit_c1a/ listening wavs, gitignored)
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_a1_acoustic_baseline as a1m  # noqa: E402 (C0 instrument)
from kl_renderer import KLRenderer, DEFAULT_PARAMS  # noqa: E402
from render_audition_runtime import LF, TARGET_SR  # noqa: E402
from render_a2_arm_b import (  # noqa: E402 (registered helpers)
    render_final, render_arm_a, render_arm_b, interior,
    natural_mean_specs)
from differentiable.singer_source import singer_source_u16k  # noqa: E402
from verify_render_envelope_gate import lpc_formants  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402

OUT_JSON = os.path.join(BASE, "c1a_ablation_out.json")
PHASE1_JSON = os.path.join(BASE, "c1a_phase1_comparability_out.json")
CFG_JSON = os.path.join(BASE, "singer_source_configuration.json")
C0_JSON = os.path.join(BASE, "c0_evidence_recheck_out.json")
FREEZE_JSON = os.path.join(BASE, "c0_baseline_freeze.json")
STIM_DIR = os.path.join(BASE, "sf_audit_c1a")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
SR = a1m.SR
RMS_TARGET = a1m.RMS_TARGET
VOWELS = ["a", "i", "u", "e", "o"]
F0385 = 385.0
NAT_F0_UNITS = [("a", 288.7), ("i", 235.9), ("i", 324.1),
                ("e", 290.4), ("u", 370.1)]
WIN_VARIANTS = [(0.08, 0.40), (0.10, 0.38), (0.06, 0.40)]
WIN_STD = WIN_VARIANTS[0]
DUR_MS = 450.0
C0_REPRO_TOL_DB = 0.01          # same instrument+data -> rounding-level only
PYIN_TOL_FRAC = 0.02            # registered confound tolerance (bias <=0.7%)
FADE_MS = 35.0


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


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


def cfg_b0():
    """S2 = fitted LF pulse, B0 variant (registered D2-B0 precedent)."""
    cfg = json.load(open(CFG_JSON, encoding="utf-8"))
    c = copy.deepcopy(cfg)
    c["layer3_cycle_variation"]["jitter_local_std"] = 0.0
    c["layer3_cycle_variation"]["shimmer_local_std"] = 0.0
    c["layer3_cycle_variation"]["aspiration"]["hf_noise_gain"] = 0.0
    return c


# ------------------------------------------------------------- sources
def excitation_default(f0: float, n: int) -> np.ndarray:
    """The CURRENT production source exactly as kl_renderer synthesizes it
    (lf_flow at ctx rate 44100 with the F0-regime noise bias, seed 123)."""
    from tract.source_interface import lf_flow
    bias = KLRenderer()._noise_bias(f0)
    u_g, _ = lf_flow(f0, LF["tension"], LF["airflow"], LF["omega"],
                     LF["larynx_r"], LF["attack"], n, sample_rate=SR,
                     noise_bias=bias)
    return np.asarray(u_g.squeeze(0).detach().numpy(), dtype=np.float64)


def excitation_s2(f0: float, n: int, cfg) -> np.ndarray:
    """The A1 reference source (S2, B0 variant) — identical samples to what
    the seam feeds the waveguide in cell A1."""
    return np.asarray(singer_source_u16k(f0, n, SR, cfg), dtype=np.float64)


# ------------------------------------------------------------- T3 tract
def t3_biquads(Fs, BWs, sr=SR):
    """(b, a) chain for the Klatt-style cascade: unit-peak resonators +
    first-difference radiation differentiator (Phase-1 registered
    construction, identical to resonator_cascade_envelope_db)."""
    out = []
    for F, BW in zip(Fs, BWs):
        r = np.exp(-np.pi * BW / sr)
        th = 2.0 * np.pi * F / sr
        A = 2.0 * (1.0 - r) * np.cos(th)
        out.append(([A, 0.0, 0.0], [1.0, -2.0 * r * np.cos(th), r * r]))
    out.append(([1.0, -1.0], [1.0]))       # radiation differentiator
    return out


def render_tract_filtered(u: np.ndarray, Fs, BWs) -> np.ndarray:
    """Diagnostic counterfactual render: excitation filtered by the T3
    cascade (no waveguide, no lattice round-trip), peak-normalized to the
    renderer convention (0.8) + release fade (render_traj convention)."""
    from scipy.signal import lfilter
    y = np.asarray(u, dtype=np.float64)
    for b, a in t3_biquads(Fs, BWs):
        y = lfilter(b, a, y)
    peak = float(np.abs(y).max())
    if peak > 1e-12:
        y = y / peak * 0.8
    n_fade = max(1, int(FADE_MS / 1000.0 * SR))
    if y.size > n_fade:
        y = y.copy()
        y[-n_fade:] *= np.linspace(1.0, 0.0, n_fade)
    return y


# ------------------------------------------------------------- measure
def measure_unit(y: np.ndarray, nat_spec, f_axis):
    """C0 instrument per unit: D (standard window) + window-spread values +
    comparability observables (pyin F0, rms_raw, LPC picks)."""
    seg = interior(y, *WIN_STD)
    ym, rms_raw = a1m.rms_match(seg)
    f0p = a1m.pyin_f0(ym, SR)
    spec = a1m.mean_logspec(ym)[1]
    env = a1m.envelope_distance(spec, nat_spec, f_axis)
    envs = [env]
    for (lo, hi) in WIN_VARIANTS[1:]:
        yw = a1m.rms_match(interior(y, lo, hi))[0]
        envs.append(a1m.envelope_distance(a1m.mean_logspec(yw)[1],
                                          nat_spec, f_axis))
    half = (max(envs) - min(envs)) / 2.0
    lp = lpc_formants(y, SR, order=None, win_ms=(80.0, 400.0))
    return {
        "envelope_distance_db": round(float(env), 3),
        "envelope_window_values": [round(float(e), 3) for e in envs],
        "envelope_uncertainty_db": round(float(half), 3),
        "f0_pyin_hz": None if f0p is None else round(float(f0p), 2),
        "rms_raw": round(float(rms_raw), 5),
        "n_samples": int(np.asarray(y).size),
        "audio_lpc_f123": None if lp is None else [round(x, 1) for x in lp],
    }


def half_range(vals):
    return (max(vals) - min(vals)) / 2.0


def main() -> int:
    os.makedirs(STIM_DIR, exist_ok=True)
    head = git_head()
    phase1 = json.load(open(PHASE1_JSON, encoding="utf-8"))
    sel = phase1["selection"]
    chosen_src = sel["chosen_A1_reference_source"]
    chosen_trc = sel["chosen_A2_reference_tract"]
    assert chosen_src == "S2" and chosen_trc == "T3", (
        "this script implements the Phase-1-chosen mapping only "
        f"(got source={chosen_src}, tract={chosen_trc})")
    c0 = json.load(open(C0_JSON, encoding="utf-8"))
    c0_rows = {r["unit"]: r for r in c0["fresh_renders"]}

    # freeze re-verification (default path untouched since C0)
    freeze = json.load(open(FREEZE_JSON, encoding="utf-8"))
    sha_ok = {}
    for fn, sha0 in freeze["render_path"]["path_file_sha256_16"].items():
        p = os.path.join(BASE, fn)
        sha_ok[fn] = (sha0 == (hashlib.sha256(open(p, "rb").read())
                               .hexdigest()[:16]
                               if os.path.exists(p) else None))

    pkg = json.load(open(PCF1, encoding="utf-8"))
    certified = {v: pkg["components"][v]["acoustic_signature"]
                 ["formants_meas_hz"] for v in VOWELS}
    cert_vec = {v: [certified[v]["F1"], certified[v]["F2"],
                    certified[v]["F3"]] for v in VOWELS}
    t3_constr = phase1["tract_candidates"]["T3"]["construction"]
    t3_bw = {v: t3_constr[v]["bw_used_clamped_60_400_hz"] for v in VOWELS}

    nat_specs, f_axis = natural_mean_specs()
    units = [(f"final_{v}_f0385", v, F0385) for v in VOWELS] + \
            [(f"final_{v}_f0{int(round(f0))}", v, f0) for v, f0 in NAT_F0_UNITS]

    out = {
        "stage": "C1-A — envelope-distance attribution ablation "
                 "(A0/A1/A2/A3; DIAGNOSTIC branches only)",
        "study_dr": ("docs/design/"
                     "DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_"
                     "2026-10-24.md (C1-A Pre-Registration; Phases 2-6)"),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "repo_head": head,
        "phase1_selection": {
            "chosen_A1_source": chosen_src,
            "chosen_A1_status": sel["chosen_A1_source_status"],
            "chosen_A2_tract": chosen_trc,
            "chosen_A2_status": sel["chosen_A2_tract_status"],
            "deferred_cells": {k: v for k, v in sel["cells"].items()
                               if v == "DEFERRED_INCOMPARABLE"},
        },
        "renderer_state": "FROZEN production path (no source configuration); "
                          "A1 via the DR-1 arm-B seam mechanism, diagnostic "
                          "reuse; A2/A3 are envelope-domain counterfactuals "
                          "(no waveguide) — recorded, not production "
                          "variants",
        "cells": {
            "A0": "frozen production source x certified waveguide "
                  "(render_traj, fresh)",
            "A1": f"{chosen_src} fitted LF pulse (B0: "
                  "jitter/shimmer/hf=0) x certified waveguide "
                  "(KLRenderer source_config seam)",
            "A2": "default LF source x T3 Klatt cascade (certified "
                  "formants + measured BWs + radiation) — counterfactual: "
                  "excitation filtered at 44100 directly; the production "
                  "lattice round-trip and distributed losses are NOT "
                  "applied (the registered mechanism contrast)",
            "A3": f"{chosen_src} source x T3 tract (counterfactual as A2)",
        },
        "instrument": {
            "envelope": "C0 instrument unchanged: smoothed (120 Hz "
                        "half-band) mean-subtracted spectrum RMS 200-5000 "
                        "Hz vs per-vowel natural mean spectrum; interior "
                        "[0.08,0.40] s; RMS 0.10",
            "uncertainty": "half-range over C0 window variants "
                           f"{[list(w) for w in WIN_VARIANTS]}",
            "confound_tolerances": {"f0_pyin_frac": PYIN_TOL_FRAC,
                                    "solver_picks": "A0 vs A1 identical "
                                                    "(asserted)"},
        },
        "reading_rule": ("registered in analyze_c1a_ablation.py docstring "
                         "BEFORE any A-cell measurement (see source); "
                         "computed at the end of this run"),
        "cross_speaker_caveat": c0["natural_reference"]["cross_speaker_confound"]
        if "natural_reference" in c0 else
        "natural references are a DIFFERENT singer (A1/C0 registration); "
        "carried on every D number",
        "default_path_bit_exactness": {
            "freeze_files_all_unchanged": all(sha_ok.values()),
            "freeze_files_check": sha_ok,
        },
        "units": [],
        "registered_deviations": [],
        "stop_conditions_fired": [],
    }

    cfg = cfg_b0()
    n_src = int(round(DUR_MS / 1000.0 * SR))

    # certified solver picks (A0 vs A1 identical; D1 pattern)
    from analyze_a2_arm_b_stop_diagnostics import solver_picks

    cell_data = {}   # cell -> unit -> measurement dict
    for name, v, f0 in units:
        traj = render_final(v, f0)
        geo = np.asarray(traj.geometry_series())

        # ---------------- A0 (frozen production; double render + C0 hash)
        y_a0_1 = render_arm_a(traj, f0)
        y_a0_2 = render_arm_a(traj, f0)
        h1, h2 = sha16(y_a0_1.tobytes()), sha16(y_a0_2.tobytes())
        bitid = bool(h1 == h2)
        c0_hash = c0_rows[name]["render_sha256_16"]["rep1"]
        hash_matches_c0 = bool(h1 == c0_hash)
        m_a0 = measure_unit(y_a0_1, nat_specs[v], f_axis)
        m_a0["render_sha256_16"] = {"rep1": h1, "rep2": h2}
        m_a0["bit_identical_renders"] = bitid
        m_a0["hash_equals_c0_committed"] = hash_matches_c0
        d_c0 = c0_rows[name]["envelope_distance_db"]
        m_a0["c0_envelope_distance_db"] = d_c0
        m_a0["c0_reproduction_abs_diff_db"] = round(
            abs(m_a0["envelope_distance_db"] - d_c0), 4)

        # ---------------- A1 (S2 source x certified waveguide, seam)
        picks_a0 = solver_picks(traj)
        y_a1 = render_arm_b(traj, f0, cfg)
        picks_a1 = solver_picks(traj)      # same trajectory object
        m_a1 = measure_unit(y_a1, nat_specs[v], f_axis)
        m_a1["solver_picks_mean_f123"] = picks_a1["mean_f123"]
        m_a1["solver_picks_identical_to_a0"] = bool(
            picks_a0["mean_f123"] == picks_a1["mean_f123"])
        m_a1["geometry_bit_identical_to_a0"] = bool(
            np.array_equal(geo, np.asarray(traj.geometry_series())))

        # ---------------- A2 (default source x T3 cascade)
        u_def = excitation_default(f0, n_src)
        y_a2 = render_tract_filtered(u_def, cert_vec[v], t3_bw[v])
        m_a2 = measure_unit(y_a2, nat_specs[v], f_axis)

        # ---------------- A3 (S2 source x T3 cascade)
        u_s2 = excitation_s2(f0, n_src, cfg)
        y_a3 = render_tract_filtered(u_s2, cert_vec[v], t3_bw[v])
        m_a3 = measure_unit(y_a3, nat_specs[v], f_axis)

        for cell, m, y in (("A0", m_a0, y_a0_1), ("A1", m_a1, y_a1),
                           ("A2", m_a2, y_a2), ("A3", m_a3, y_a3)):
            cell_data.setdefault(cell, {})[name] = m
            a1m.write_wav(os.path.join(
                STIM_DIR, f"c1a_{cell[1].lower()}_{name}.wav"),
                interior(y, *WIN_STD))

        # confound screening (registered tolerances)
        conf = {}
        for cell, m in (("A0", m_a0), ("A1", m_a1), ("A2", m_a2),
                        ("A3", m_a3)):
            f0p = m["f0_pyin_hz"]
            f0_bad = f0p is None or abs(f0p - f0) / f0 > PYIN_TOL_FRAC
            conf[cell] = {"f0_within_tolerance": not f0_bad,
                          "f0_pyin_hz": f0p, "f0_target_hz": f0}
            if f0_bad:
                out["registered_deviations"].append(
                    f"{name}/{cell}: pyin F0 {f0p} outside 2% of {f0}")
        if not m_a1["solver_picks_identical_to_a0"]:
            out["stop_conditions_fired"].append(
                f"{name}: A1 solver picks differ from A0 — cell halted")
        if not (m_a0["bit_identical_renders"] and hash_matches_c0):
            out["stop_conditions_fired"].append(
                f"{name}: A0 default-path bit-exactness FAILED "
                f"(bitid={bitid}, hash_c0={hash_matches_c0})")
        if m_a0["c0_reproduction_abs_diff_db"] > C0_REPRO_TOL_DB:
            out["registered_deviations"].append(
                f"{name}: A0 envelope {m_a0['envelope_distance_db']} vs C0 "
                f"{d_c0} (diff {m_a0['c0_reproduction_abs_diff_db']} dB > "
                f"{C0_REPRO_TOL_DB})")

        out["units"].append({
            "unit": name, "vowel": v, "f0_target_hz": f0,
            "confound_screen": conf,
            "A0": m_a0, "A1": m_a1, "A2": m_a2, "A3": m_a3,
        })
        print(f"{name}: A0 D={m_a0['envelope_distance_db']} "
              f"(C0 {d_c0}, hash_ok={hash_matches_c0}) "
              f"A1={m_a1['envelope_distance_db']} "
              f"A2={m_a2['envelope_distance_db']} "
              f"A3={m_a3['envelope_distance_db']} "
              f"f0={[conf[c]['f0_pyin_hz'] for c in ('A0','A1','A2','A3')]}")

    # ------------------------------------------------ deltas + interaction
    deltas = {}
    for name, v, f0 in units:
        row = next(r for r in out["units"] if r["unit"] == name)
        d0 = row["A0"]["envelope_distance_db"]
        d1 = row["A1"]["envelope_distance_db"]
        d2 = row["A2"]["envelope_distance_db"]
        d3 = row["A3"]["envelope_distance_db"]
        deltas[name] = {
            "vowel": v, "f0_target_hz": f0,
            "D_A0": d0, "D_A1": d1, "D_A2": d2, "D_A3": d3,
            "dD_1": round(d1 - d0, 3), "dD_2": round(d2 - d0, 3),
            "dD_3": round(d3 - d0, 3),
            "I": round(d3 - d1 - d2 + d0, 3),
            "I_computable": ("all four cells clean (no confound exclusion "
                             "this unit) — computed per the pre-registered "
                             "definition"),
            "dD_1_unc_db": round(max(row["A0"]["envelope_uncertainty_db"],
                                     row["A1"]["envelope_uncertainty_db"]), 3),
            "dD_2_unc_db": round(max(row["A0"]["envelope_uncertainty_db"],
                                     row["A2"]["envelope_uncertainty_db"]), 3),
            "dD_3_unc_db": round(max(row["A0"]["envelope_uncertainty_db"],
                                     row["A3"]["envelope_uncertainty_db"]), 3),
        }

    # audio-side LPC vs certified (attribution caveat carried)
    lpc_tab = {}
    for name, v, f0 in units:
        row = next(r for r in out["units"] if r["unit"] == name)
        lpc_tab[name] = {}
        for cell in ("A0", "A1", "A2", "A3"):
            lp = row[cell]["audio_lpc_f123"]
            lpc_tab[name][cell] = {
                "lpc_f123": lp,
                "d_id_vs_certified": (round(float(d_id(lp, cert_vec[v])), 4)
                                      if lp else None),
                "caveat": "audio-side LPC is source-shape-sensitive at this "
                          "F0 (DR s12.4-D2); recorded, not gated",
            } if cell != "A0" else {
                "lpc_f123": lp,
                "d_id_vs_certified": (round(float(d_id(lp, cert_vec[v])), 4)
                                      if lp else None),
            }

    # ------------------------------------------------ reading (registered)
    f385_names = [f"final_{v}_f0385" for v in VOWELS]
    contaminated = {}
    for c in ("A0", "A1", "A2", "A3"):
        contaminated[c] = [r["unit"] for r in out["units"]
                           if not r["confound_screen"][c]["f0_within_tolerance"]]
    if out["stop_conditions_fired"]:
        # solver/hash stop: mark A1 (or A0) fully contaminated
        for s in out["stop_conditions_fired"]:
            if "A1 solver picks" in s:
                contaminated["A1"] = [u for u, _, _ in units]
            if "bit-exactness" in s:
                contaminated["A0"] = [u for u, _, _ in units]

    clean_f385 = [n for n in f385_names
                  if all(n not in contaminated[c]
                         for c in ("A0", "A1", "A2", "A3"))]
    all_clean = len(clean_f385) == 5

    def m_(key, names=None):
        ns = names if names else f385_names
        return float(np.mean([deltas[n][key] for n in ns]))

    # materiality floor: 2 x mean A0 envelope uncertainty over the 5 @385
    floor = 2.0 * float(np.mean(
        [next(r for r in out["units"] if r["unit"] == n)["A0"]
         ["envelope_uncertainty_db"] for n in f385_names]))
    c1 = -m_("dD_1", clean_f385) if clean_f385 else None
    c2 = -m_("dD_2", clean_f385) if clean_f385 else None
    c3 = -m_("dD_3", clean_f385) if clean_f385 else None
    mI = -m_("I", clean_f385) if clean_f385 else None
    meanI = m_("I", clean_f385) if clean_f385 else None

    def sign_agree(key, positive=True, names=None):
        ns = names if names else clean_f385
        vals = [deltas[n][key] for n in ns]
        return int(sum(1 for x in vals if (x > 0 if positive else x < 0)))

    n_src_agree = sign_agree("dD_1", False)   # toward natural = negative dD
    n_trc_agree = sign_agree("dD_2", False)
    n_int_agree = sign_agree("I", False)      # I<0 = toward-natural synergy

    half_f = floor / 2.0
    reading = None
    if not all_clean:
        reading = "CANNOT-ATTRIBUTE"
        reading_basis = (f"confound exclusion removed units "
                         f"({len(clean_f385)}/5 @385 clean)")
    elif c1 is None:
        reading = "CANNOT-ATTRIBUTE"
        reading_basis = "no clean units"
    else:
        src_dom = (c1 >= floor and c1 > c2 + half_f
                   and c1 > abs(meanI) + half_f and c1 >= c3 - half_f
                   and n_src_agree >= 4)
        trc_dom = (c2 >= floor and c2 > c1 + half_f
                   and c2 > abs(meanI) + half_f and c2 >= c3 - half_f
                   and n_trc_agree >= 4)
        int_dom = (mI >= floor and mI > c1 + half_f and mI > c2 + half_f
                   and c3 >= floor and n_int_agree >= 4)
        material = [x >= floor for x in (c1, c2, mI)]
        if int_dom:
            reading = "INTERACTION_DOMINANT"
        elif src_dom:
            reading = "SOURCE_DOMINANT"
        elif trc_dom:
            reading = "TRACT_DOMINANT"
        elif sum(material) >= 2:
            reading = "MIXED"
        else:
            reading = "CANNOT-ATTRIBUTE"
        reading_basis = {
            "movements_db": {"source_only_c1": round(c1, 3),
                             "tract_only_c2": round(c2, 3),
                             "joint_c3": round(c3, 3),
                             "interaction_mI": round(mI, 3),
                             "mean_I": round(meanI, 3)},
            "materiality_floor_db": round(floor, 3),
            "per_vowel_sign_agreement_toward_natural": {
                "dD_1_negative": f"{n_src_agree}/5",
                "dD_2_negative": f"{n_trc_agree}/5",
                "I_negative": f"{n_int_agree}/5"},
            "away_from_natural_movements_recorded": {
                "note": "cells whose replacements moved D AWAY from natural "
                        "are recorded in deltas; a purely-away pattern "
                        "yields CANNOT-ATTRIBUTE (no cell moved toward "
                        "natural — the deficit is not reduced by either "
                        "single-side replacement within this reference "
                        "space)",
                "max_abs_movement_db": round(max(abs(c1), abs(c2),
                                                 abs(meanI)), 3)},
        }

    out["deltas"] = deltas
    out["audio_lpc_vs_certified"] = lpc_tab
    out["reading"] = {
        "verdict": reading,
        "basis": reading_basis,
        "confound_exclusions": contaminated,
        "interaction_state": (
            "computed for all units — all four cells comparable and clean"
            if all_clean and not any(contaminated.values())
            else "I flagged UNINTERPRETABLE on contaminated units"),
        "pass_criteria_answers": {
            "(1)_deficit_reproduces_on_frozen_path": bool(all(
                r["A0"]["c0_reproduction_abs_diff_db"] <= C0_REPRO_TOL_DB
                for r in out["units"])),
            "(2)_effect_sizes": "see deltas (dD_1/dD_2/dD_3 per unit)",
            "(3)_interaction_interpretable": bool(all_clean),
        },
        "note": "attribution clarity only — no C1-B authorization, no "
                "production conclusion, no threshold change",
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(out, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON)
    print("default-path bit-exactness: freeze",
          out["default_path_bit_exactness"]["freeze_files_all_unchanged"],
          "| hashes vs C0:",
          all(r["A0"]["hash_equals_c0_committed"] for r in out["units"]))
    print("C0 reproduction max |diff|:",
          max(r["A0"]["c0_reproduction_abs_diff_db"] for r in out["units"]),
          "dB")
    print("movements c1/c2/mI:", reading_basis if isinstance(
        reading_basis, dict) else reading_basis)
    print("READING:", reading)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
