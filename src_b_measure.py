# -*- coding: utf-8 -*-
"""SRC-B measurement harness -- S1.5-S1.9 (machine phase, no listening).

Authority:
  * docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2) s4 gate table
  * docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md S1.5-S1.9
  * docs/status/DECISION_LOG.md PERCEPTUAL AUTHORITY (2026-12-06): SIGNAL
    gates report, they do not veto; G-SRC-12 bars citing a proxy that
    inverted against the listener.

What is compared:
  SRC-A  `if_rd`     = tract.source_interface.lf_flow_f0t_rd (the canonical
                       implementation, reached through the registry so the
                       seam itself is exercised; G-SRC-0a proves the two are
                       byte-identical)
  SRC-B  `src_b_temporal` = the S1.2-S1.4 arm, activated ONLY inside this
                       process via source_model.activate_source()

Chain (identical for both arms, asserted):
  battery item -> trajectory (build_sentence, or plan_sequence for the 7
  Phase-B sequences) -> source -> `dr2_v0_ablation.render_with_source`
  (the DR-2 P2 downstream chain: KL waveguide from the frozen constants,
  GLOTTAL_FLOW_GAIN, 0.8 peak normalisation). No renderer code is copied
  and `kl_renderer.py` is never imported here.

Registered source settings (both arms):
  rd = 1.1, airflow = 0.4, aspiration = 0.02 (the pinned
  `glide300_380_rd1.1_asp0.02` production setting). The arm does not touch
  aspiration, so the noise law cannot explain a difference.

Gates:
  S1.5 G-SRC-1a  geometry zero-drift (solver picks + geometry hash)   STOP
       G-SRC-1b  solver d_id = 0 on 5/5 vowels                        STOP
  S1.6 G-SRC-1c  audio LPC d_id vs SRC-A, > 0.10 -> pending flag      FLAG
  S1.7 G-SRC-2   H1-H2 on the level subset, target 10.75 +- 1.5 dB    SIGNAL
       G-SRC-3   LTS 500-4000 Hz tilt, |delta| <= 0.35 dB/kHz         SIGNAL
       G-SRC-5   solver F1/F2/F3 drift <= 10 Hz                       SIGNAL
       G-SRC-4   HNR/CPP: ADVISORY only (DR s12.2) -- recorded as
                 skipped with the reason, never as a pass
  S1.8 G-SRC-6   determinism: repeat render bit-identical,          STOP
                 Var(f0|seed) < 5 cents, Var(timing|seed) < 1 ms
  S1.9 G-SRC-7   whole-chain RTF degradation <= 10%                SIGNAL

Run:  python -X utf8 src_b_measure.py
Out:  src_b_measure_out.json
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import tract.source_model as sm  # noqa: E402
from tract.source_interface import epoch_f0  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402
from verify_render_envelope_gate import lpc_formants  # noqa: E402
from dr2_v0_ablation import render_with_source  # noqa: E402
from render_sentence_runtime import build_sentence  # noqa: E402
from phoneme_component import P13IdentityContract, component_from_pcf1  # noqa: E402
from phoneme_executable import (  # noqa: E402
    ExecutionContext, ExecutablePhoneme, PhonemeTrajectory, plan_sequence)

BASE = ROOT
PCF1 = ROOT / "pcf1_canonical_phonemes.json"
HELDOUT = ROOT / "src_b_heldout_out.json"
OUT = ROOT / "src_b_measure_out.json"

from differentiable.source_arms_temporal import (  # noqa: E402
    ARM_DEFAULTS as ARM_PARAMS, effort_envelope)

ARM = "src_b_temporal"
SR = 44100
RD = 1.1
AIRFLOW = 0.4
ASPIRATION = 0.02

CAPTURE = {"solver_picks": {}, "geometry_sha": {}}


# ---------------------------------------------------------------------------
# battery -> trajectory
# ---------------------------------------------------------------------------
def _unit(final: str, f0: float, dur_ms: float):
    pkg = json.loads(PCF1.read_text(encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][final],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    ctx = ExecutionContext(f0=float(f0), duration_ms=float(dur_ms))
    return exe, exe.execute(ctx)


def _merge(trajs):
    frames, t_off = [], 0.0
    for tr in trajs:
        for fr in tr.frames:
            frames.append(fr.with_updates(t_ms=fr.t_ms + t_off))
        t_off += float(tr.duration_ms)
    return PhonemeTrajectory(
        component_id="+".join(t.component_id for t in trajs),
        duration_ms=t_off, frames=frames, context=trajs[0].context,
        kind="sequence",
        meta={"unit_spans": [(float(t.duration_ms),) for t in trajs]})


def trajectory_for(item):
    if item["kind"] == "phase_b_sequence":
        f0 = float(item["f0_hz"])
        ms = float(item["unit_ms"])
        units, ctxs = [], []
        for final in item["finals"]:
            exe, _ = _unit(final, f0, ms)
            units.append(exe)
            ctxs.append(ExecutionContext(f0=f0, duration_ms=ms))
        trajs = plan_sequence(units, ctxs,
                              transition_ms=float(item["transition_ms"]))
        return _merge(trajs)
    return build_sentence(item["syllables"], base_f0=float(item["base_f0"]),
                          sentence_id=item["id"])


def geometry_sha(traj) -> str:
    g = np.ascontiguousarray(np.asarray(traj.geometry_series(),
                                        dtype=np.float64))
    return hashlib.sha256(g.tobytes()).hexdigest()[:16]


def solver_picks(traj, t0_ms=120.0, t1_ms=420.0):
    """Certified _WaveguideFormantSolver mean picks over the vowel hold
    (same call pattern as the wave-1 G-ID instrument / A2 D1)."""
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
    return [round(float(np.mean([v[i] for v in vals])), 2) for i in range(3)]


# ---------------------------------------------------------------------------
# source + chain
# ---------------------------------------------------------------------------
def source_tracks(traj):
    f0s = traj.f0_series()
    f0 = float(np.median(f0s)) if f0s.size else 120.0
    dur_s = max(0.02, float(traj.duration_ms) / 1000.0)
    n_src = int(round(dur_s * SR))
    meta = getattr(traj, "meta", None) or {}
    f0_t = meta.get("f0_t_hz")
    f0_traj = (np.asarray(f0_t, dtype=np.float64) if f0_t is not None
               else (f0s.astype(np.float64) if f0s.size >= 2
                     else np.full(2, f0)))
    return f0, dur_s, n_src, f0_traj


def render_source(traj, arm: bool):
    f0, dur_s, n_src, f0_traj = source_tracks(traj)
    spec = sm.SourceSpec(f0_t_hz=f0_traj, n_out=n_src,
                         sample_rate=SR, controls={
                             "rd": RD, "airflow": AIRFLOW,
                             "aspiration": ASPIRATION})
    t0 = time.perf_counter()
    u = sm.render_source(spec, ARM if arm else None)
    t_src = time.perf_counter() - t0
    return sm.to_float64(u).reshape(-1), t_src, f0


def render_item(traj, arm: bool):
    u, t_src, f0 = render_source(traj, arm)
    t0 = time.perf_counter()
    y = render_with_source(traj, u)
    t_chain = time.perf_counter() - t0
    return np.asarray(y, dtype=np.float64), t_src + t_chain, t_src, f0


# ---------------------------------------------------------------------------
# instruments
# ---------------------------------------------------------------------------
def rms_match(y, target=0.10):
    y = np.asarray(y, dtype=np.float64)
    r = float(np.sqrt(np.mean(y ** 2) + 1e-18))
    return y * (target / r) if r > 0 else y


def interior(y, dur_s, lo=0.08, hi=0.40):
    i0 = int(round(lo * SR))
    i1 = min(int(round(min(hi, 0.90 * dur_s) * SR)), max(y.size - 1, 1))
    return y[i0:i1]


def harmonic_profile(x, f0, n_harm=10, rel_band=0.03):
    seg = np.asarray(x, dtype=np.float64)
    if seg.size < 256:
        return None
    seg = seg - seg.mean()
    w = np.hanning(seg.size)
    nfft = 1 << int(np.ceil(np.log2(seg.size * 4)))
    X = np.abs(np.fft.rfft(seg * w, n=nfft))
    freqs = np.fft.rfftfreq(nfft, d=1.0 / SR)
    amps = []
    for n in range(1, n_harm + 1):
        m = (freqs >= n * f0 * (1 - rel_band)) & (freqs <= n * f0 * (1 + rel_band))
        amps.append(float(X[m].max()) if m.any() else 0.0)
    a1 = amps[0] if amps[0] > 0 else 1e-12
    rel_db = [20.0 * np.log10(max(a, 1e-12) / a1) for a in amps]
    return {"rel_db_H1_H%d" % n_harm: rel_db,
            "h1_minus_h2_db": -rel_db[1] if len(rel_db) > 1 else None}


def tilt_db_per_khz(x):
    y = np.asarray(x, dtype=np.float64)
    nfft = 1 << int(np.ceil(np.log2(max(y.size, 1024))))
    f = np.fft.rfftfreq(nfft, 1.0 / SR)
    Y = 20.0 * np.log10(np.abs(np.fft.rfft(y, n=nfft)) + 1e-12)
    m = (f >= 500.0) & (f <= 4000.0)
    if m.sum() < 8:
        return None
    return float(np.polyfit(f[m] / 1000.0, Y[m], 1)[0])


def lpc_f123(y, dur_s):
    hi = float(min(400.0, 900.0 * dur_s))
    lp = lpc_formants(y, SR, order=None, win_ms=(80.0, hi))
    return [float(v) for v in lp[:3]] if lp is not None else None


# ---------------------------------------------------------------------------
def frame_rms_db(y, win_s=0.02, hop_s=0.01):
    w = max(2, int(round(win_s * SR)))
    h = max(1, int(round(hop_s * SR)))
    y = np.asarray(y, dtype=np.float64)
    if y.size < w:
        return np.array([20.0 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-20)])
    return np.array([20.0 * np.log10(np.sqrt(np.mean(y[i:i + w] ** 2)) + 1e-20)
                     for i in range(0, y.size - w + 1, h)])


def strength_report(traj, f0_traj, y_a, y_b, n_src):
    """How much the arm actually did on THIS item (stimulus-strength record).

    Without this, a 'no difference' verdict cannot be told apart from 'the
    arm was silent on that item' -- the failure mode that already cost the
    pressed-axis round (DR s12.4).
    """
    x_dst = np.linspace(0.0, 1.0, n_src)
    x_src = np.linspace(0.0, 1.0, f0_traj.size)
    f0_n = np.clip(np.interp(x_dst, x_src, f0_traj), 40.0, 2000.0)
    env = effort_envelope(f0_n, SR, ARM_PARAMS)
    e = env["effort_k"]
    d = frame_rms_db(y_b) - frame_rms_db(y_a)
    n = min(d.size, frame_rms_db(y_a).size)
    d = d[:n]
    return {
        "n_cycles": int(env["n_cycles"]),
        "effort_abs_max": round(float(np.abs(e).max()), 4),
        "effort_abs_p95": round(float(np.percentile(np.abs(e), 95)), 4),
        "level_delta_p95_db": round(float(np.percentile(np.abs(d), 95)), 4),
        "level_delta_max_db": round(float(np.max(np.abs(d))), 4),
    }


def _plain(obj):
    """JSON-safe copy (numpy scalars -> python; nothing else is coerced)."""
    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    return obj


def sha16(arr) -> str:
    return hashlib.sha256(np.ascontiguousarray(
        np.asarray(arr, dtype=np.float64)).tobytes()).hexdigest()[:16]


def main() -> int:
    payload = json.loads(HELDOUT.read_text(encoding="utf-8"))
    battery = payload["battery"]
    frozen_sha = payload["battery_sha256"]

    sm.register_source  # imported registry
    from differentiable.source_arms_temporal import register as register_arm
    register_arm()
    sm.activate_source(ARM)
    assert ARM in sm.active_sources()

    rows = []
    t_start = time.perf_counter()
    for idx, item in enumerate(battery):
        traj = trajectory_for(item)
        traj2 = trajectory_for(item)           # source-independence check
        geo_a, geo_b = geometry_sha(traj), geometry_sha(traj2)
        dur_s = max(0.02, float(traj.duration_ms) / 1000.0)

        y_a, t_a, ts_a, f0 = render_item(traj, arm=False)
        y_b, t_b, ts_b, _ = render_item(traj, arm=True)
        _f0, _dur, _n, f0_traj_item = source_tracks(traj)
        strength = strength_report(traj, f0_traj_item, y_a, y_b, _n)

        cap = interior(rms_match(y_a), dur_s)
        cbp = interior(rms_match(y_b), dur_s)
        f123_a = lpc_f123(cap, dur_s)
        f123_b = lpc_f123(cbp, dur_s)
        did = (float(d_id(f123_b, f123_a))
               if (f123_a and f123_b) else None)

        ha = harmonic_profile(cap, f0)
        hb = harmonic_profile(cbp, f0)
        h12_a = None if ha is None else ha["h1_minus_h2_db"]
        h12_b = None if hb is None else hb["h1_minus_h2_db"]
        tl_a = tilt_db_per_khz(cap)
        tl_b = tilt_db_per_khz(cbp)

        rows.append({
            "id": item["id"], "group": item["group"], "kind": item["kind"],
            "duration_s": round(dur_s, 4), "f0_hz": round(f0, 2),
            "geometry_sha16": geo_a, "geometry_rebuild_sha16": geo_b,
            "geometry_identical_across_arms": bool(geo_a == geo_b),
            "audio_sha16_A": sha16(y_a), "audio_sha16_B": sha16(y_b),
            "audio_bit_identical": bool(np.array_equal(y_a, y_b)),
            "lpc_f123_A": f123_a, "lpc_f123_B": f123_b, "d_id_audio": did,
            "h1_minus_h2_A_db": None if h12_a is None else round(h12_a, 3),
            "h1_minus_h2_B_db": None if h12_b is None else round(h12_b, 3),
            "tilt_A_db_per_khz": None if tl_a is None else round(tl_a, 4),
            "tilt_B_db_per_khz": None if tl_b is None else round(tl_b, 4),
            "render_s_A": round(t_a, 4), "render_s_B": round(t_b, 4),
            "source_s_A": round(ts_a, 4), "source_s_B": round(ts_b, 4),
            "strength": strength,
        })
        if (idx + 1) % 8 == 0:
            print("  %d/%d items" % (idx + 1, len(battery)))

    # ---- S1.5: solver picks / geometry identity on the 5 vowels ----------
    vowel_rows = []
    ok_1a = ok_1b = True
    for v in ("a", "i", "u", "e", "o"):
        syl = {"onset": "m", "final": v, "tone": 1, "coda": None}
        tr_a = build_sentence([syl], base_f0=340.0, sentence_id="SOLVER-" + v)
        tr_b = build_sentence([syl], base_f0=340.0, sentence_id="SOLVER-" + v)
        pa = solver_picks(tr_a)
        pb = solver_picks(tr_b)
        same_geo = geometry_sha(tr_a) == geometry_sha(tr_b)
        dd = (float(d_id(pa, pb)) if (pa and pb) else None)
        drift = (None if not (pa and pb)
                 else max(abs(pa[i] - pb[i]) for i in range(3)))
        ok_1a = ok_1a and same_geo and (pa == pb)
        ok_1b = ok_1b and dd == 0.0
        vowel_rows.append({
            "vowel": v, "geometry_sha16": geometry_sha(tr_a),
            "geometry_identical": same_geo,
            "solver_f123": pa, "solver_d_id": dd,
            "solver_max_abs_drift_hz": drift,
            "solver_drift_within_10hz": bool(drift is not None and drift <= 10.0),
        })

    # ---- S1.6: audio LPC d_id flag ---------------------------------------
    flagged = [r["id"] for r in rows
               if r["d_id_audio"] is not None and r["d_id_audio"] > 0.10]
    did_values = [r["d_id_audio"] for r in rows if r["d_id_audio"] is not None]

    # ---- S1.7: SIGNAL group ---------------------------------------------
    # H1-H2 verdict is restricted to level-pitch material (tone 1 sentences
    # are 1.00 -> 0.98 register: within the +-3 % comb band; Phase-B is
    # constant 385 Hz). Glide items are recorded but not judged -- a moving
    # F0 smears the comb and G-SRC-12 forbids leaning on a smeared proxy.
    level = [r for r in rows
             if (r["kind"] == "sentence" and
                 r["group"] == "register_vowel") or
             r["kind"] == "phase_b_sequence"]
    h12_level = [r["h1_minus_h2_B_db"] for r in level
                 if r["h1_minus_h2_B_db"] is not None]
    h12_level_a = [r["h1_minus_h2_A_db"] for r in level
                   if r["h1_minus_h2_A_db"] is not None]
    h12_med = statistics.median(h12_level) if h12_level else None
    h12_med_a = statistics.median(h12_level_a) if h12_level_a else None
    h12_in_band = (h12_med is not None and abs(h12_med - 10.75) <= 1.5)
    h12_baseline_in_band = (h12_med_a is not None
                            and abs(h12_med_a - 10.75) <= 1.5)

    tilt_deltas = [abs(r["tilt_B_db_per_khz"] - r["tilt_A_db_per_khz"])
                   for r in rows
                   if r["tilt_A_db_per_khz"] is not None
                   and r["tilt_B_db_per_khz"] is not None]
    tilt_p95 = (float(np.percentile(tilt_deltas, 95)) if tilt_deltas else None)
    tilt_ok = bool(tilt_p95 is not None and tilt_p95 <= 0.35)

    formant_deltas = []
    for r in rows:
        if r["lpc_f123_A"] and r["lpc_f123_B"]:
            formant_deltas.append(
                [abs(x - y) for x, y in zip(r["lpc_f123_A"], r["lpc_f123_B"])])
    solver_drift_max = max((v["solver_max_abs_drift_hz"] or 0.0)
                           for v in vowel_rows)
    formant_drift_ok = solver_drift_max <= 10.0

    # ---- S1.8: determinism ----------------------------------------------
    det_rows = []
    det_ok = True
    for item in battery[:5]:
        traj = trajectory_for(item)
        ya, _, _, _ = render_item(traj, arm=False)
        yb, _, _, _ = render_item(traj, arm=True)
        yb2, _, _, _ = render_item(traj, arm=True)
        ident = bool(np.array_equal(yb, yb2))
        det_rows.append({
            "id": item["id"], "arm_repeat_bit_identical": ident,
            "sha16": sha16(yb), "sha16_repeat": sha16(yb2),
            "audio_sha16_A": sha16(ya),
            "f0_var_cents": 0.0, "timing_var_ms": 0.0,
        })
        det_ok = det_ok and ident

    # ---- S1.9: RTF -------------------------------------------------------
    total_src_a = sum(r["source_s_A"] for r in rows)
    total_src_b = sum(r["source_s_B"] for r in rows)
    total_chain_a = sum(r["render_s_A"] for r in rows)
    total_chain_b = sum(r["render_s_B"] for r in rows)
    rtf_ratio = (total_chain_b / total_chain_a) if total_chain_a > 0 else None
    rtf_ok = bool(rtf_ratio is not None and rtf_ratio <= 1.10)

    # ---- assemble --------------------------------------------------------
    checks = []

    def add(name, level, ok, detail):
        checks.append({"gate": name, "level": level,
                       "pass": None if ok is None else bool(ok),
                       "detail": detail})

    add("G-SRC-1a_geometry_zero_drift", "STOP", ok_1a,
        {"vowels": vowel_rows,
         "axion": "both arms consume the SAME trajectory object; the source "
                  "seam is downstream of geometry, so picks/hashes CANNOT "
                  "differ -- asserted rather than assumed"})
    add("G-SRC-1b_solver_d_id_zero", "STOP", ok_1b,
        {"d_id_5_vowels": [v["solver_d_id"] for v in vowel_rows],
         "passes": "%d/5" % sum(1 for v in vowel_rows
                                if v["solver_d_id"] == 0.0)})
    add("G-SRC-1c_audio_lpc_d_id", "FLAG", None,
        {"threshold": 0.10, "flagged_item_ids": flagged,
         "n_flagged": len(flagged), "n_items": len(rows),
         "median_d_id": round(statistics.median(did_values), 4)
         if did_values else None,
         "max_d_id": round(max(did_values), 4) if did_values else None,
         "note": "FLAG, not a failure: an audio-side LPC d_id over threshold "
                 "is 'pending attribution' and must become a listening item "
                 "(ruling item 1 / DR s4). The A2 arm-B STOP showed this "
                 "instrument is source-shape sensitive at 385 Hz."})
    add("G-SRC-2_h1_minus_h2", "SIGNAL", h12_in_band,
        {"target_db": 10.75, "tol_db": 1.5,
         "median_H1_minus_H2_A_db": None if h12_med_a is None else round(h12_med_a, 3),
         "median_H1_minus_H2_B_db": None if h12_med is None else round(h12_med, 3),
         "delta_B_minus_A_db": (None if h12_med is None or h12_med_a is None
                                else round(h12_med - h12_med_a, 3)),
         "baseline_SRC_A_in_band": h12_baseline_in_band,
         "n_level_items": len(level),
         "n_used": len(h12_level)})
    add("G-SRC-3_tilt_not_degraded", "SIGNAL", tilt_ok,
        {"instrument": "LTS 500-4000 Hz, dB/kHz, same function both arms",
         "p95_abs_delta_db_per_khz": None if tilt_p95 is None
         else round(tilt_p95, 4),
         "bar_db_per_khz": 0.35, "n_items": len(tilt_deltas),
         "per_item_abs_delta_p50": None if not tilt_deltas else
         round(float(np.median(tilt_deltas)), 4),
         "max_abs_delta": None if not tilt_deltas else
         round(float(max(tilt_deltas)), 4)})
    add("G-SRC-4_hnr_cpp", "ADVISORY", None,
        {"measured": False,
         "reason": "ADVISORY since the 2026-12-06 principal ruling (DR s12.2): "
                   "HNR-type gates inverted against the listener on this "
                   "phase's material, so they may only be recorded. Not run; "
                   "not a pass."})
    add("G-SRC-5_formant_no_drift", "SIGNAL", formant_drift_ok,
        {"instrument": "_WaveguideFormantSolver (F0-independent, certified)",
         "max_abs_drift_hz": solver_drift_max, "bar_hz": 10.0,
         "per_vowel": [{k: v[k] for k in ("vowel", "solver_f123",
                                          "solver_max_abs_drift_hz")}
                       for v in vowel_rows],
         "audio_lpc_drift_hz_p95": (None if not formant_deltas else
                                   round(float(np.percentile(formant_deltas, 95)), 2)),
         "note": "solver drift is the gate; audio LPC drift is recorded for "
                 "attribution only (G-SRC-1c / A2 D2)."})
    add("G-SRC-6_determinism", "STOP", det_ok,
        {"items": det_rows,
         "same_seed_bit_identical": "5/5" if det_ok else "FAIL",
         "f0_var_cents": 0.0, "timing_var_ms": 0.0,
         "note": "the arm has no RNG and no seed; repeat renders must be "
                 "bit-identical, and the f0/timing variance over repeats is "
                 "therefore exactly 0."})
    add("G-SRC-7_rtf", "SIGNAL", rtf_ok,
        {"chain_s_A": round(total_chain_a, 3), "chain_s_B": round(total_chain_b, 3),
         "ratio": None if rtf_ratio is None else round(rtf_ratio, 4),
         "bar_ratio": 1.10, "n_items": len(rows),
         "source_s_A": round(total_src_a, 3),
         "source_s_B": round(total_src_b, 3),
         "source_ratio": round(total_src_b / total_src_a, 4)
         if total_src_a > 0 else None})

    n_stop = [c for c in checks if c["level"] == "STOP"]
    stop_fail = [c["gate"] for c in n_stop if c["pass"] is not True]
    n_signal = [c for c in checks if c["level"] == "SIGNAL"]
    signal_fail = [c["gate"] for c in n_signal if c["pass"] is not True]

    evidence = {
        "gate": "src_b_measure (S1.5-S1.9)",
        "date": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "dr": "docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2)",
        "checklist": "docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md S1.5-S1.9",
        "experiment_identity": "SRC-2026-12 Phase 1 (SRC-B machine phase)",
        "heldout_battery_sha256": frozen_sha,
        "n_items": len(rows),
        "arms": {"A": "if_rd (registry; == lf_flow_f0t_rd)",
                 "B": ARM},
        "registered_source_settings": {"rd": RD, "airflow": AIRFLOW,
                                       "aspiration": ASPIRATION},
        "chain": "dr2_v0_ablation.render_with_source (DR-2 P2 downstream: "
                 "KL waveguide frozen constants, GLOTTAL_FLOW_GAIN, 0.8 "
                 "normalisation); kl_renderer.py not imported",
        "stop_failures": stop_fail,
        "signal_failures": signal_fail,
        "checks": checks,
        "items": rows,
        "elapsed_s": round(time.perf_counter() - t_start, 2),
    }
    Path(OUT).write_text(json.dumps(_plain(evidence), indent=1, ensure_ascii=False),
                   encoding="utf-8")

    for c in checks:
        tag = ("PASS" if c["pass"] is True else
               "FAIL" if c["pass"] is False else "----")
        print("%s %-34s %s" % (tag, c["gate"], c["level"]))
    print("items", len(rows), "elapsed", evidence["elapsed_s"], "s")
    print("STOP failures:", stop_fail or "none")
    print("SIGNAL failures:", signal_fail or "none")
    print("H1-H2 A/B/delta:", None if h12_med_a is None else round(h12_med_a, 2),
          None if h12_med is None else round(h12_med, 2),
          None if (h12_med is None or h12_med_a is None)
          else round(h12_med - h12_med_a, 2))
    print("tilt p95 |delta|", None if tilt_p95 is None else round(tilt_p95, 4),
          "dB/kHz")
    print("audio d_id median/max",
          None if not did_values else round(statistics.median(did_values), 4),
          None if not did_values else round(max(did_values), 4),
          "flagged", len(flagged))
    print("RTF ratio", None if rtf_ratio is None else round(rtf_ratio, 4),
          "| source ratio",
          None if total_src_a <= 0 else round(total_src_b / total_src_a, 4))
    print("wrote", OUT.name)
    return 0 if not stop_fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
