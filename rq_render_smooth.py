# -*- coding: utf-8 -*-
"""rq_render_smooth: continuous physics render (fix pulse/stutter artifact).

Root cause of "脉冲/突突" in rq_recal_loop.render_kl:
  LF source was split into 10 ms frames, each upsampled to lattice, rendered,
  downsampled, then CONCATENATED — creating a discontinuity every 10 ms.
  Real singing is continuous; frame concat is not.

Fix: one continuous LF → lattice → waveguide → 16 kHz resample
     (`tract.source_interface.render_engine_16k`).

Also measures envelope modulation (pulse metric) before vs after.

Run:  python -X utf8 rq_render_smooth.py
"""
from __future__ import annotations

import json
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import render_engine_16k, ENGINE_RATE

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT_JSON = os.path.join(BASE, "rq_render_smooth_out.json")
GT_DIR = os.path.join(BASE, "rq_gt_pair")
RECAL_DIR = os.path.join(BASE, "rq_recal_audio")
PILOT = ["a", "i", "u", "e", "o"]
F0S = [120.0, 385.0]
DURATION = 1.0  # s — enough for stable formants, still short

# calibrated implementation params (from rq_recal_loop, identity FROZEN)
PARAMS = {"loss_alpha": 0.15, "r_lip": -0.95, "a_glottis": 8e-6}


def write_wav(path, x, sr):
    x = np.asarray(x, dtype=np.float64)
    x = x / max(1e-9, np.abs(x).max()) * 0.8
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def load_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        ch = w.getnchannels()
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    return x.astype(np.float64) / 32768.0, sr


def pulse_metric(y, sr, hop_s=0.005):
    """Envelope modulation depth + 10ms-energy jerk. High = pulse/stutter."""
    y = np.asarray(y, dtype=np.float64)
    if y.size < sr // 4:
        return {"err": "too short"}
    hop = max(1, int(hop_s * sr))
    env = np.array([np.sqrt((y[i:i + hop] ** 2).mean() + 1e-12)
                    for i in range(0, y.size - hop, hop)])
    # relative modulation depth
    mu = env.mean()
    md = float(env.std() / (mu + 1e-12))
    # frame-to-frame energy jumps (stutter proxy)
    d = np.abs(np.diff(env)) / (mu + 1e-12)
    return {
        "envelope_modulation_depth": round(md, 4),
        "mean_abs_d_env": round(float(d.mean()), 4),
        "p95_abs_d_env": round(float(np.percentile(d, 95)), 4),
        "rms": round(float(np.sqrt((y ** 2).mean())), 5),
        "duration_s": round(y.size / sr, 3),
    }


def render_smooth(a44_m2, f0, duration=DURATION):
    """Continuous path — no per-frame concat."""
    a44 = np.clip(np.asarray(a44_m2, dtype=np.float32), 0.3e-4, None)
    wg = TractWaveguide(loss_alpha=PARAMS["loss_alpha"], r_lip=PARAMS["r_lip"],
                        a_glottis=PARAMS["a_glottis"])
    areas = torch.from_numpy(a44)[None, :].float()
    controls = {"tension": 0.5, "airflow": 0.4, "omega": 0.5,
                "larynx_r": 0.5, "attack": 0.3}
    with torch.no_grad():
        p16, _, _ = render_engine_16k(
            areas, f0=float(f0), duration=float(duration),
            controls=controls, wg=wg)
    y = p16.squeeze(0).cpu().numpy().astype(np.float64)
    return y, float(ENGINE_RATE)


def main() -> int:
    z = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = z["a44"].item()
    os.makedirs(RECAL_DIR, exist_ok=True)
    os.makedirs(GT_DIR, exist_ok=True)

    rows = []
    for v in PILOT:
        a44 = np.asarray(a44_lib[v], dtype=np.float32)
        for f0 in F0S:
            y, sr = render_smooth(a44, f0)
            # overwrite recal + gt_pair render
            for d in (RECAL_DIR, GT_DIR):
                name = f"recal_{v}_f0{int(f0)}.wav" if d == RECAL_DIR else f"render_{v}_f0{int(f0)}.wav"
                write_wav(os.path.join(d, name), y, sr)
            rows.append({
                "vowel": v, "f0": f0,
                "smooth_render": pulse_metric(y, sr),
                "path": "continuous render_engine_16k (no frame concat)",
            })

    # compare to previous concatenated renders if still around — else real vs new
    real_rows = []
    for v in PILOT:
        rp = os.path.join(GT_DIR, f"real_{v}.wav")
        if os.path.exists(rp):
            yr, sr = load_wav(rp)
            real_rows.append({"vowel": v, "kind": "real", **pulse_metric(yr, sr)})
        sp = os.path.join(GT_DIR, f"render_{v}_f0120.wav")
        if os.path.exists(sp):
            ys, sr = load_wav(sp)
            real_rows.append({"vowel": v, "kind": "render_smooth",
                              **pulse_metric(ys, sr)})

    # old render metric from any leftover listen_rq_compare pcf5 (frame-concat style)
    old_path = os.path.join(BASE, "listen_rq_compare", "pcf5_d0_a_f0120.wav")
    old_m = None
    if os.path.exists(old_path):
        yo, sr = load_wav(old_path)
        old_m = {"file": "listen_rq_compare/pcf5_d0_a_f0120.wav",
                 **pulse_metric(yo, sr)}

    payload = {
        "gate": "RQ smooth render — fix pulse/stutter (continuous waveguide)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "root_cause": (
            "rq_recal_loop.render_kl concatenated independently resampled "
            "10 ms frames -> discontinuity every 10 ms = 脉冲/突突. "
            "Real audio is a continuous glottal source through one tract."
        ),
        "fix": "tract.source_interface.render_engine_16k continuous LF->lattice->WG->16k",
        "implementation_params": PARAMS,
        "identity_frozen": True,
        "new_renders": rows,
        "real_vs_render_metrics": real_rows,
        "old_frame_concat_metric": old_m,
        "note": (
            "Listen rq_gt_pair/index.html — real_* vs render_* should now be "
            "smooth vowels rather than pulses. Identity package unchanged."
        ),
    }
    json.dump(payload, open(OUT_JSON, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps({"n": len(rows), "old": old_m, "sample_new": rows[0]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
