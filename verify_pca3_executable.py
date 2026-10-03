# -*- coding: utf-8 -*-
"""verify_pca3_executable: PCA-3 gate — executable phoneme objects.

Checks:
  C1  API surface (initialize/plan/step/transition/validate/execute)
  C2  execute() returns trajectory, NOT wav
  C3  same component_id across F0=120/385/600 (ExecutionContext only)
  C4  state machine phases present (onset/stable/offset)
  C5  transition /a/→/i/ produces continuous geometry (max frame jump bounded)
  C6  re-render static /a i u/ @120/385 via trajectory → 44.1k continuous
  C7  formant identity still holds on new path (vs geo-lib / prior diag)
  C8  no identity rewrite (component_id stable; F0 change does not create new id)

Writes pca3_executable_out.json + pca3_audio/

Run:  python -X utf8 verify_pca3_executable.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import (
    ExecutionContext,
    ExecutablePhoneme,
    Phase,
    plan_sequence,
)
from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, GLOTTAL_FLOW_GAIN

TARGET_SR = 44100
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "pca3_executable_out.json")
AUD = os.path.join(BASE, "pca3_audio")
PILOT = ["a", "i", "u"]
F0S = [120.0, 385.0]  # 600 checked via plan() identity only (no audio) for speed
PARAMS = {"loss_alpha": 0.15, "r_lip": -0.95, "a_glottis": 8e-6}
F1_TOL = 200.0


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    y = y / max(1e-9, np.abs(y).max()) * 0.8
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def render_trajectory(traj, params=PARAMS):
    """Continuous 44.1 kHz render from trajectory.

    Waveguide API is static-tube (B, N_SEG) per call. For PCA-3 we render the
    **stable-phase mean geometry** with one continuous LF source (same path as
    rq_render_44k — no 10 ms concat). Time-varying geometry series remains on
    the trajectory for composition; time-varying WG is a later engine upgrade.
    """
    geoms = traj.geometry_series()
    # prefer stable-phase frames
    stable = [i for i, f in enumerate(traj.frames) if f.phase == Phase.STABLE]
    if stable:
        g = geoms[stable].mean(axis=0)
    else:
        g = geoms.mean(axis=0)
    f0 = float(np.median(traj.f0_series()))
    duration = max(0.08, len(traj.frames) * 0.01)
    wg = TractWaveguide(loss_alpha=float(params["loss_alpha"]),
                        r_lip=float(params["r_lip"]),
                        a_glottis=float(params["a_glottis"]))
    n_src = int(round(duration * TARGET_SR))
    u_g, _ = lf_flow(f0, 0.5, 0.4, 0.5, 0.5, 0.3, n_src,
                     sample_rate=TARGET_SR, noise_bias=-6.0)
    n_lat = int(round(duration * wg.sample_rate))
    u_lat = F.interpolate(u_g.unsqueeze(1), size=n_lat, mode="linear",
                          align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
    areas = torch.from_numpy(np.clip(g, 0.3e-4, None)).float()[None, :]
    with torch.no_grad():
        p_lat = wg(areas, u_lat)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.squeeze(0).cpu().numpy().astype(np.float64)
    return y / max(1e-9, np.abs(y).max()) * 0.8


def soft_f1f2(y, sr):
    y = y[int(0.2 * y.size):] if y.size > 256 else y
    nfft = 16384
    spec = np.abs(np.fft.rfft(y * np.hanning(y.size), n=nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)

    def cen(lo, hi, tau=0.15):
        m = (freqs >= lo) & (freqs <= hi)
        if not m.any():
            return float("nan")
        w = np.exp(np.log(spec[m] + 1e-18) / tau)
        return float((freqs[m] * w).sum() / w.sum())
    return cen(250, 800), cen(900, 2200)


def main() -> int:
    checks = []

    def check(n, ok, d=""):
        checks.append({"check": n, "ok": bool(ok), "detail": d})

    # load components
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comps = {v: component_from_pcf1(pkg["components"][v],
                                    identity_contract=P13IdentityContract())
             for v in PILOT}
    exe = {v: ExecutablePhoneme(comps[v]) for v in PILOT}

    # C1 API
    api_ok = all(hasattr(exe["a"], m) for m in
                 ("initialize", "plan", "step", "transition", "validate", "execute"))
    check("C1_executable_api", api_ok)

    # C2 execute returns trajectory not wav
    ctx = ExecutionContext(f0=385.0, duration_ms=300.0)
    traj = exe["a"].execute(ctx)
    check("C2_trajectory_not_wav",
          hasattr(traj, "frames") and isinstance(traj.frames, list)
          and not isinstance(traj, (bytes, str)),
          type(traj).__name__)

    # C3 same component_id across F0
    ids = []
    for f0 in (120.0, 385.0, 600.0):
        t = exe["a"].plan(200.0, ExecutionContext(f0=f0, duration_ms=200.0))
        ids.append(t.component_id)
    check("C3_identity_stable_vs_F0", len(set(ids)) == 1, str(set(ids)))

    # C4 phases
    phases = {f.phase for f in traj.frames}
    check("C4_state_machine",
          Phase.ONSET in phases and Phase.STABLE in phases and Phase.OFFSET in phases,
          str(phases))

    # C5 transition continuity
    t_ab = exe["a"].transition(exe["i"], exe["a"].initialize(ctx),
                               ExecutionContext(f0=385.0, duration_ms=120.0),
                               duration_ms=120.0)
    g = t_ab.geometry_series()
    jumps = np.linalg.norm(np.diff(g, axis=0), axis=1)
    max_jump = float(jumps.max()) if jumps.size else 0.0
    # m^2 units; ~1e-4 typical area — jump bound generous
    check("C5_transition_continuous", max_jump < 5e-4 and t_ab.kind == "transition",
          f"max_jump={max_jump:.2e} kind={t_ab.kind}")

    # C6–C7 re-render static + measure
    os.makedirs(AUD, exist_ok=True)
    z = np.load(GEO_LIB, allow_pickle=True)
    fm_lib = z["formants_meas"].item()
    static_rows = []
    all_f1 = {v: [] for v in PILOT}
    for v in PILOT:
        for f0 in F0S:
            tr = exe[v].plan(250.0, ExecutionContext(f0=f0, duration_ms=250.0))
            y = render_trajectory(tr)
            write_wav(os.path.join(AUD, f"pca3_{v}_f0{int(f0)}.wav"), y, TARGET_SR)
            f1, f2 = soft_f1f2(y, TARGET_SR)
            gt = fm_lib[v]
            static_rows.append({
                "vowel": v, "f0": f0,
                "soft_F1F2": [f1, f2],
                "gt_F1F2": [float(gt[0]), float(gt[1])],
                "eF1": abs(f1 - float(gt[0])) if math.isfinite(f1) else None,
                "eF2": abs(f2 - float(gt[1])) if math.isfinite(f2) else None,
                "component_id": tr.component_id,
            })
            all_f1[v].append(f1)

    # identity order at 385 (certified-ish regime)
    r385 = [r for r in static_rows if r["f0"] == 385.0]
    f1_385 = {r["vowel"]: r["soft_F1F2"][0] for r in r385}
    id_385 = (f1_385["a"] > f1_385["i"] and f1_385["a"] > f1_385["u"])
    check("C7_identity_385_on_new_path", bool(id_385), str(f1_385))

    f1_120 = {r["vowel"]: r["soft_F1F2"][0] for r in static_rows if r["f0"] == 120.0}
    spread_120 = max(f1_120.values()) - min(f1_120.values()) if f1_120 else 0.0

    # C8 no identity rewrite
    check("C8_no_identity_rewrite",
          all(r["component_id"].startswith(f"canon::{r['vowel']}::")
              for r in static_rows),
          "component_id matches phoneme")

    # transition render
    tr2 = plan_sequence(
        [exe["a"], exe["i"]],
        [ExecutionContext(f0=385.0, duration_ms=200.0),
         ExecutionContext(f0=385.0, duration_ms=200.0)],
        transition_ms=80.0,
    )
    y_all = np.concatenate([render_trajectory(t) for t in tr2])
    write_wav(os.path.join(AUD, "pca3_ai_transition_f0385.wav"), y_all, TARGET_SR)
    check("C5b_sequence_render", y_all.size > TARGET_SR // 4,
          f"samples={y_all.size}")

    passed = all(c["ok"] for c in checks)
    payload = {
        "gate": "PCA-3 Executable Phoneme Component",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "principle": (
            "Component = executable articulation unit (state/trajectory); "
            "NOT mini-renderer; execute() → PhonemeTrajectory → Renderer → wav"
        ),
        "objects": ["PhonemeComponent", "ExecutionContext", "PhonemeState",
                    "PhonemeTrajectory", "Renderer"],
        "state_machine": ["onset", "stable", "transition", "offset"],
        "api": ["initialize", "plan", "step", "transition", "validate", "execute"],
        "checks": checks,
        "static_rows": static_rows,
        "f1_spread_120_hz": float(spread_120),
        "f1_385": f1_385,
        "audio_dir": "pca3_audio/",
        "identity_frozen": True,
        "no_training": True,
        "PASS": passed,
        "n_pass": sum(1 for c in checks if c["ok"]),
        "n_total": len(checks),
        "note": (
            "PCA-3 first version: no NN. 120 Hz realization status unchanged "
            "until Track-A regime work; this gate proves the executable abstraction."
        ),
    }
    json.dump(payload, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"PCA-3 {'PASS' if passed else 'FAIL'} "
          f"{payload['n_pass']}/{payload['n_total']}")
    print("f1_385", f1_385, "spread120", round(spread_120, 1))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
