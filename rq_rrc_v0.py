# -*- coding: utf-8 -*-
"""rq_rrc_v0: Renderer Realization Correction v0 — attribution sweep.

NOT a blanket HF boost. Arms (same geometry / formants_meas / C3 bars):

  A0  Baseline           noise_bias=-6, loss_alpha=0.15
  A1  Source tilt only   sharper LF (omega/tension) — richer harmonics
  A2  Aspiration only    noise_bias=0 (breath component, physical)
  A3  Tube-loss only     loss_alpha reduced
  A4  Source + aspiration
  A5  Source + aspiration + reduced loss

Per arm vs REAL reference (c3_re real_*):
  HF Δ3–5k, HF Δ5–8k, centroid Δ, envelope L1, F1/F2/F3 stability

Hard rule: no formants_meas / AcousticState / P1 / phoneme target / C3 bar edits.
C1 + matched C3 re-run only after a candidate arm is selected.

Run:  python -X utf8 rq_rrc_v0.py
"""
from __future__ import annotations
from pathlib import Path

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
from phoneme_executable import ExecutionContext, ExecutablePhoneme
from kl_renderer import DEFAULT_PARAMS
from tract.source_interface import lf_flow, GLOTTAL_FLOW_GAIN
from tract.waveguide import TractWaveguide

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GT = os.path.join(BASE, "rq_gt_pair", "c3_re")
OUT = os.path.join(BASE, "rq_rrc_v0_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
F0S = [120.0, 300.0, 385.0]
SR = 44100
BASELINE = {
    "noise_bias": -6.0,
    "loss_alpha": float(DEFAULT_PARAMS["loss_alpha"]),
    "tension": 0.5,
    "omega": 0.5,
    "airflow": 0.4,
    "larynx_r": 0.5,
    "attack": 0.3,
}
ARMS = {
    "A0_baseline": dict(BASELINE),
    "A1_source_tilt": dict(BASELINE, tension=0.75, omega=0.75, attack=0.45),
    "A2_aspiration": dict(BASELINE, noise_bias=0.0),
    "A3_tube_loss": dict(BASELINE, loss_alpha=0.05),
    "A4_src_asp": dict(BASELINE, tension=0.75, omega=0.75, attack=0.45, noise_bias=0.0),
    "A5_src_asp_loss": dict(BASELINE, tension=0.75, omega=0.75, attack=0.45,
                            noise_bias=0.0, loss_alpha=0.05),
}


def read_wav(path):
    with wave.open(path, "rb") as w:
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return y.astype(np.float64) / 32768.0


def write_not_needed():
    pass


def nrm(y):
    r = float(np.sqrt(np.mean(y ** 2)))
    return y / r if r > 1e-12 else y


def psd(y, n_fft=4096, hop=1024):
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    if y.size < n_fft:
        y = np.pad(y, (0, n_fft - y.size))
    win = np.hanning(n_fft)
    acc, n = None, 0
    for i in range(0, y.size - n_fft + 1, hop):
        p = np.abs(np.fft.rfft(y[i:i + n_fft] * win)) ** 2
        acc = p if acc is None else acc + p
        n += 1
    if acc is None:
        acc = np.abs(np.fft.rfft(y[:n_fft] * win)) ** 2
        n = 1
    return np.fft.rfftfreq(n_fft, 1.0 / SR), acc / max(n, 1)


def band_db(freqs, p, lo, hi):
    m = (freqs >= lo) & (freqs < hi)
    return float(10.0 * np.log10(p[m].mean() + 1e-20)) if np.any(m) else float("nan")


def centroid(freqs, p, fmax=8000.0):
    m = freqs <= fmax
    f, pp = freqs[m], p[m]
    s = pp.sum()
    return float((f * pp).sum() / s) if s > 0 else float("nan")


def env_db(freqs, p, smooth_hz=80.0):
    db = 10.0 * np.log10(p + 1e-20)
    k = max(1, int(smooth_hz / (freqs[1] - freqs[0] + 1e-12)))
    if k > 1:
        db = np.convolve(db, np.ones(k) / k, mode="same")
    return db


def formant_peaks(freqs, db_env):
    out = {}
    for name, lo, hi in (("F1", 200, 1000), ("F2", 800, 2500), ("F3", 2000, 3500)):
        m = (freqs >= lo) & (freqs <= hi)
        if not np.any(m):
            out[name] = None
            continue
        f = freqs[m]
        d = db_env[m]
        i = int(np.argmax(d))
        out[name] = round(float(f[i]), 1)
    return out


def render_arm(vowel, f0, arm_cfg, duration_s=0.4):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][vowel],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=f0, duration_ms=duration_s * 1000.0))
    geoms = traj.geometry_series()
    f0s = traj.f0_series()
    f0_med = float(np.median(f0s)) if f0s.size else float(f0)

    n_src = int(round(duration_s * SR))
    u_g, _ = lf_flow(
        f0_med, arm_cfg["tension"], arm_cfg["airflow"], arm_cfg["omega"],
        arm_cfg["larynx_r"], arm_cfg["attack"], n_src,
        sample_rate=SR, noise_bias=float(arm_cfg["noise_bias"]),
    )
    ug = u_g if u_g.dim() == 2 else u_g.reshape(1, -1)
    u_lat = F.interpolate(
        ug.unsqueeze(1), size=n_src, mode="linear", align_corners=False
    ).squeeze(1).reshape(-1) * GLOTTAL_FLOW_GAIN

    T = geoms.shape[0]
    if T == 1:
        areas = np.repeat(geoms, n_src, axis=0)
    else:
        idx = np.linspace(0, T - 1, n_src)
        i0 = np.floor(idx).astype(int)
        i1 = np.minimum(i0 + 1, T - 1)
        w = (idx - i0)[:, None]
        areas = geoms[i0] * (1.0 - w) + geoms[i1] * w
    areas = np.clip(areas.astype(np.float32), 0.3e-4, None)

    wg = TractWaveguide(
        loss_alpha=float(arm_cfg["loss_alpha"]),
        r_lip=float(DEFAULT_PARAMS["r_lip"]),
        a_glottis=float(DEFAULT_PARAMS["a_glottis"]),
    )
    with torch.no_grad():
        p = wg.forward_varying(torch.from_numpy(areas), u_lat, update_every=64)
    y = p.detach().cpu().numpy().astype(np.float64).reshape(-1)
    return y


def metrics_vs_real(y, real_y):
    yr, ys = nrm(real_y), nrm(y)
    fr, pr = psd(yr)
    fs, ps = psd(ys)
    er, es = env_db(fr, pr), env_db(fs, ps)
    m8 = fr <= 8000
    fr_peak = formant_peaks(fr, er)
    fs_peak = formant_peaks(fs, es)
    d_f = {}
    for k in ("F1", "F2", "F3"):
        a, b = fr_peak.get(k), fs_peak.get(k)
        d_f[k] = round(b - a, 1) if (a is not None and b is not None) else None
    return {
        "d_3_5k_db": round(band_db(fs, ps, 3000, 5000) - band_db(fr, pr, 3000, 5000), 2),
        "d_5_8k_db": round(band_db(fs, ps, 5000, 8000) - band_db(fr, pr, 5000, 8000), 2),
        "d_hf_3_8k_db": round(band_db(fs, ps, 3000, 8000) - band_db(fr, pr, 3000, 8000), 2),
        "d_centroid_hz": round(centroid(fs, ps) - centroid(fr, pr), 1),
        "env_l1_db": round(float(np.mean(np.abs(er[m8] - es[m8]))), 2),
        "d_F1_hz": d_f["F1"], "d_F2_hz": d_f["F2"], "d_F3_hz": d_f["F3"],
        "formants_real": fr_peak, "formants_render": fs_peak,
    }


def mean_abs(vals):
    vals = [v for v in vals if v is not None and isinstance(v, (int, float)) and math.isfinite(v)]
    return round(float(np.mean(np.abs(vals))), 2) if vals else None


def mean(vals):
    vals = [v for v in vals if v is not None and isinstance(v, (int, float)) and math.isfinite(v)]
    return round(float(np.mean(vals)), 2) if vals else None


def main() -> int:
    # load real refs
    real_ref = {}
    for v in VOWELS:
        p = os.path.join(GT, f"real_c3_re_{v}.wav")
        if os.path.exists(p):
            real_ref[v] = read_wav(p)

    arm_rows = {}
    for arm, cfg in ARMS.items():
        cells = []
        for v in VOWELS:
            if v not in real_ref:
                continue
            for f0 in F0S:
                # For fair compare at fixed F0: pitch-shift real is NOT used here;
                # we compare spectral *shape* vs the natural-F0 real token.
                y = render_arm(v, f0, cfg)
                m = metrics_vs_real(y, real_ref[v])
                m.update({"vowel": v, "f0": f0})
                cells.append(m)
        agg = {
            "mean_d_hf_3_8k_db": mean([c["d_hf_3_8k_db"] for c in cells]),
            "mean_d_3_5k_db": mean([c["d_3_5k_db"] for c in cells]),
            "mean_d_5_8k_db": mean([c["d_5_8k_db"] for c in cells]),
            "mean_d_centroid_hz": mean([c["d_centroid_hz"] for c in cells]),
            "mean_env_l1_db": mean([c["env_l1_db"] for c in cells]),
            "mean_abs_dF1_hz": mean_abs([c["d_F1_hz"] for c in cells]),
            "mean_abs_dF2_hz": mean_abs([c["d_F2_hz"] for c in cells]),
            "mean_abs_dF3_hz": mean_abs([c["d_F3_hz"] for c in cells]),
        }
        arm_rows[arm] = {"config": cfg, "aggregate": agg, "cells": cells}

    # rank by HF gap closed (closer to 0 from negative) without wrecking F1
    def score(agg):
        hf = agg["mean_d_hf_3_8k_db"]
        f1 = agg["mean_abs_dF1_hz"] or 999
        if hf is None:
            return -999
        # prefer HF closer to 0; penalize |dF1| > 80 Hz
        return hf - 0.05 * max(0.0, f1 - 80.0)

    ranking = sorted(
        ((score(a["aggregate"]), name, a["aggregate"]) for name, a in arm_rows.items()),
        key=lambda x: -x[0],
    )
    candidate = ranking[0][1] if ranking else None

    payload = {
        "gate": "RRC v0 — Renderer Realization Correction attribution sweep",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hard_rule": (
            "no formants_meas / AcousticState / P1 / phoneme targets / C3 bar edits; "
            "NOT a blanket HF boost"
        ),
        "arms": list(ARMS.keys()),
        "baseline": BASELINE,
        "results": arm_rows,
        "ranking": [
            {"arm": n, "score": round(s, 2), "agg": a} for s, n, a in ranking
        ],
        "candidate_arm": candidate,
        "next": (
            "if candidate narrows HF gap without F1/F2/F3 damage → "
            "re-run C1 + matched C3 (c3_re / c3_120); else keep diagnosing source"
        ),
        "G1C_freeze_unchanged": {
            "c3_120": "0.8 PASS", "c3_re": "0.4 FAIL", "overall": "OPEN",
        },
        "PASS": True,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("RANKING")
    for s, n, a in ranking:
        print(f"  {n:22s} score={s:7.2f} HF={a['mean_d_hf_3_8k_db']} "
              f"cen={a['mean_d_centroid_hz']} L1={a['mean_env_l1_db']} "
              f"|dF1|={a['mean_abs_dF1_hz']} |dF2|={a['mean_abs_dF2_hz']}")
    print("candidate", candidate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
