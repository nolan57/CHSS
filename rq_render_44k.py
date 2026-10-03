# -*- coding: utf-8 -*-
"""rq_render_44k: continuous physics render at 44.1 kHz.

Lattice is N*c/L ≈ 86.5 kHz. Engine was 16 kHz. This path:
  continuous LF → lattice waveguide → linear resample to 44100 Hz
No per-frame concatenation (pulse/stutter fix from rq_render_smooth).

Identity package (geo-lib a44 / formants) stays FROZEN.
Implementation params from rq_recal_loop stay as calibrated.

Run:  python -X utf8 rq_render_44k.py
"""
from __future__ import annotations

import json
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, GLOTTAL_FLOW_GAIN

TARGET_SR = 44100
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT_JSON = os.path.join(BASE, "rq_render_44k_out.json")
GT_DIR = os.path.join(BASE, "rq_gt_pair")
RECAL_DIR = os.path.join(BASE, "rq_recal_audio")
PILOT = ["a", "i", "u", "e", "o"]
F0S = [120.0, 385.0]
DURATION = 1.0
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
        ch = w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    return x.astype(np.float64) / 32768.0, sr


def render_44k(a44_m2, f0, duration=DURATION, target_sr=TARGET_SR):
    """One continuous waveguide pass → resample lattice to target_sr."""
    a44 = np.clip(np.asarray(a44_m2, dtype=np.float32), 0.3e-4, None)
    wg = TractWaveguide(loss_alpha=float(PARAMS["loss_alpha"]),
                        r_lip=float(PARAMS["r_lip"]),
                        a_glottis=float(PARAMS["a_glottis"]))
    # LF at 44.1k directly (better source than 16k upsample)
    n_src = int(round(duration * target_sr))
    u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, n_src,
                     sample_rate=target_sr, noise_bias=-6.0)
    # u_g is (1, n_src) at target_sr; resample to lattice rate
    n_lat = int(round(duration * wg.sample_rate))
    u_lat = F.interpolate(u_g.unsqueeze(1), size=n_lat, mode="linear",
                          align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
    areas = torch.from_numpy(a44)[None, :].float()
    with torch.no_grad():
        p_lat = wg(areas, u_lat)          # (1, n_lat) lattice rate
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.squeeze(0).cpu().numpy().astype(np.float64)
    y = y / max(1e-9, np.abs(y).max()) * 0.8
    return y, float(target_sr)


def pulse_metric(y, sr, hop_s=0.005):
    y = np.asarray(y, dtype=np.float64)
    hop = max(1, int(hop_s * sr))
    env = np.array([np.sqrt((y[i:i + hop] ** 2).mean() + 1e-12)
                    for i in range(0, y.size - hop, hop)])
    mu = env.mean()
    md = float(env.std() / (mu + 1e-12))
    d = np.abs(np.diff(env)) / (mu + 1e-12)
    return {
        "envelope_modulation_depth": round(md, 4),
        "mean_abs_d_env": round(float(d.mean()), 4),
        "p95_abs_d_env": round(float(np.percentile(d, 95)), 4),
        "sr": int(sr),
        "duration_s": round(y.size / sr, 3),
    }


def main() -> int:
    z = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = z["a44"].item()
    os.makedirs(RECAL_DIR, exist_ok=True)
    os.makedirs(GT_DIR, exist_ok=True)

    rows = []
    for v in PILOT:
        a44 = np.asarray(a44_lib[v], dtype=np.float32)
        for f0 in F0S:
            y, sr = render_44k(a44, f0)
            write_wav(os.path.join(RECAL_DIR, f"recal_{v}_f0{int(f0)}.wav"), y, sr)
            write_wav(os.path.join(GT_DIR, f"render_{v}_f0{int(f0)}.wav"), y, sr)
            rows.append({
                "vowel": v, "f0": f0, "sr": int(sr),
                "metrics": pulse_metric(y, sr),
            })
            print(v, f0, "sr", sr, "md", rows[-1]["metrics"]["envelope_modulation_depth"],
                  flush=True)

    # real pairs measured at their native rate for comparison
    real_rows = []
    for v in PILOT:
        rp = os.path.join(GT_DIR, f"real_{v}.wav")
        if not os.path.exists(rp):
            continue
        yr, sr = load_wav(rp)
        real_rows.append({"vowel": v, "kind": "real", **pulse_metric(yr, sr)})

    payload = {
        "gate": "RQ render @ 44.1 kHz (continuous waveguide)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target_sr": TARGET_SR,
        "path": "LF@44.1k → lattice 86.5k → linear resample 44.1k (no frame concat)",
        "implementation_params": PARAMS,
        "identity_frozen": True,
        "renders": rows,
        "real_metrics": real_rows,
        "updated": [
            "rq_gt_pair/render_*.wav (44.1k)",
            "rq_recal_audio/recal_*.wav (44.1k)",
        ],
        "note": "Listen rq_gt_pair/index.html — render side is now 44.1 kHz.",
    }
    json.dump(payload, open(OUT_JSON, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("done", len(rows), "renders @", TARGET_SR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
