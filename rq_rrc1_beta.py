# -*- coding: utf-8 -*-
"""rq_rrc1_beta: RRC-1 controlled aspiration calibration.

Single lever: noise_bias = β. All other renderer params = baseline.
A0 β=-6 (clean) → A2 β=0 (full breath) as anchors.

Objective (multi-term, not brightness-only):
  minimize  |HFΔ3–8k| + λ·env_L1 + μ·|centroidΔ|
  s.t.      C1 identity preserved (geometry/identity untouched)

Writes rq_rrc1_beta_out.json

Hard rule: no formants_meas / AcousticState / P1 / C3 bar edits.

Run:  python -X utf8 rq_rrc1_beta.py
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
OUT = os.path.join(BASE, "rq_rrc1_beta_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
F0S = [120.0, 300.0, 385.0]
SR = 44100
BASELINE = {
    "tension": 0.5, "airflow": 0.4, "omega": 0.5,
    "larynx_r": 0.5, "attack": 0.3,
    "loss_alpha": float(DEFAULT_PARAMS["loss_alpha"]),
}
# RRC-1A grid: low → high aspiration (A2 upper bound at 0)
BETAS = [-6.0, -5.0, -4.0, -3.0, -2.0, -1.5, -1.0, -0.5, 0.0]
LAM_ENV = 1.0    # weight on envelope L1 (dB)
MU_CEN = 0.01    # weight on |centroidΔ| (Hz) → 100 Hz ≈ 1.0 objective units


def read_wav(path):
    with wave.open(path, "rb") as w:
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return y.astype(np.float64) / 32768.0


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
        f, d = freqs[m], db_env[m]
        out[name] = round(float(f[int(np.argmax(d))]), 1)
    return out


def render_beta(vowel, f0, beta, duration_s=0.4):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][vowel],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=f0, duration_ms=duration_s * 1000.0))
    geoms = traj.geometry_series()
    f0s = traj.f0_series()
    f0_med = float(np.median(f0s)) if f0s.size else float(f0)
    n = int(round(duration_s * SR))

    u_g, _ = lf_flow(
        f0_med, BASELINE["tension"], BASELINE["airflow"], BASELINE["omega"],
        BASELINE["larynx_r"], BASELINE["attack"], n,
        sample_rate=SR, noise_bias=float(beta),
    )
    ug = u_g if u_g.dim() == 2 else u_g.reshape(1, -1)
    u_lat = F.interpolate(
        ug.unsqueeze(1), size=n, mode="linear", align_corners=False
    ).squeeze(1).reshape(-1) * GLOTTAL_FLOW_GAIN

    T = geoms.shape[0]
    if T == 1:
        areas = np.repeat(geoms, n, axis=0)
    else:
        idx = np.linspace(0, T - 1, n)
        i0 = np.floor(idx).astype(int)
        i1 = np.minimum(i0 + 1, T - 1)
        w = (idx - i0)[:, None]
        areas = geoms[i0] * (1.0 - w) + geoms[i1] * w
    areas = np.clip(areas.astype(np.float32), 0.3e-4, None)

    wg = TractWaveguide(
        loss_alpha=BASELINE["loss_alpha"],
        r_lip=float(DEFAULT_PARAMS["r_lip"]),
        a_glottis=float(DEFAULT_PARAMS["a_glottis"]),
    )
    with torch.no_grad():
        p = wg.forward_varying(torch.from_numpy(areas), u_lat, update_every=64)
    return p.detach().cpu().numpy().astype(np.float64).reshape(-1)


def metrics_vs_real(y, real_y):
    yr, ys = nrm(real_y), nrm(y)
    fr, pr = psd(yr)
    fs, ps = psd(ys)
    er, es = env_db(fr, pr), env_db(fs, ps)
    m8 = fr <= 8000
    fpr, fps = formant_peaks(fr, er), formant_peaks(fs, es)
    d_f = {}
    for k in ("F1", "F2", "F3"):
        a, b = fpr.get(k), fps.get(k)
        d_f[k] = round(b - a, 1) if (a is not None and b is not None) else None
    return {
        "d_hf_3_8k_db": round(band_db(fs, ps, 3000, 8000) - band_db(fr, pr, 3000, 8000), 2),
        "d_3_5k_db": round(band_db(fs, ps, 3000, 5000) - band_db(fr, pr, 3000, 5000), 2),
        "d_5_8k_db": round(band_db(fs, ps, 5000, 8000) - band_db(fr, pr, 5000, 8000), 2),
        "d_centroid_hz": round(centroid(fs, ps) - centroid(fr, pr), 1),
        "env_l1_db": round(float(np.mean(np.abs(er[m8] - es[m8]))), 2),
        "d_F1_hz": d_f["F1"], "d_F2_hz": d_f["F2"], "d_F3_hz": d_f["F3"],
    }


def mean(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and math.isfinite(v)]
    return round(float(np.mean(vals)), 2) if vals else None


def main() -> int:
    real_ref = {}
    for v in VOWELS:
        p = os.path.join(GT, f"real_c3_re_{v}.wav")
        if os.path.exists(p):
            real_ref[v] = read_wav(p)

    rows = []
    for beta in BETAS:
        cells = []
        for v in VOWELS:
            if v not in real_ref:
                continue
            for f0 in F0S:
                y = render_beta(v, f0, beta)
                m = metrics_vs_real(y, real_ref[v])
                m.update({"vowel": v, "f0": f0})
                cells.append(m)
        agg = {
            "beta": beta,
            "mean_d_hf_3_8k_db": mean([c["d_hf_3_8k_db"] for c in cells]),
            "mean_d_3_5k_db": mean([c["d_3_5k_db"] for c in cells]),
            "mean_d_5_8k_db": mean([c["d_5_8k_db"] for c in cells]),
            "mean_d_centroid_hz": mean([c["d_centroid_hz"] for c in cells]),
            "mean_env_l1_db": mean([c["env_l1_db"] for c in cells]),
            "mean_abs_dF1": mean([abs(c["d_F1_hz"]) for c in cells if c["d_F1_hz"] is not None]),
            "mean_abs_dF2": mean([abs(c["d_F2_hz"]) for c in cells if c["d_F2_hz"] is not None]),
            "mean_abs_dF3": mean([abs(c["d_F3_hz"]) for c in cells if c["d_F3_hz"] is not None]),
        }
        hf = agg["mean_d_hf_3_8k_db"]
        cen = agg["mean_d_centroid_hz"]
        l1 = agg["mean_env_l1_db"]
        obj = (
            abs(hf if hf is not None else 99)
            + LAM_ENV * (l1 if l1 is not None else 99)
            + MU_CEN * abs(cen if cen is not None else 9999)
        )
        agg["objective"] = round(obj, 3)
        rows.append({"aggregate": agg, "n_cells": len(cells)})
        print(f"beta={beta:5.1f}  HF={agg['mean_d_hf_3_8k_db']:7.2f}  "
              f"cen={agg['mean_d_centroid_hz']:8.1f}  L1={agg['mean_env_l1_db']:6.2f}  "
              f"obj={agg['objective']:7.3f}  |dF1|={agg['mean_abs_dF1']}")

    # select best objective
    best = min(rows, key=lambda r: r["aggregate"]["objective"])
    # local interval: neighbors within +10% of best objective
    thr = best["aggregate"]["objective"] * 1.10
    interval = [
        r["aggregate"]["beta"] for r in rows
        if r["aggregate"]["objective"] <= thr
    ]

    # computed status (credibility-audit repair 2026-10-04): PASS = the
    # calibration executed with a unique finite best and a non-empty
    # candidate interval — not an unconditional literal.
    best_obj = best["aggregate"]["objective"]
    unique_best = (
        sum(1 for r in rows if r["aggregate"]["objective"] == best_obj) == 1
    )
    all_finite = all(
        r["aggregate"]["objective"] is not None
        and math.isfinite(r["aggregate"]["objective"])
        for r in rows
    )
    calibration_ok = bool(
        len(rows) == len(BETAS) and unique_best and interval and all_finite
    )

    # freeze baselines read from the committed rebuilt-C3 score (was a
    # literal "0.8 PASS"/"0.4 FAIL" — computed cross-check now).
    try:
        with open(os.path.join(BASE, "rq_g1c_c3_rebuilt_score_out.json"),
                  encoding="utf-8") as f:
            pg = json.load(f).get("production_gate", {})
        def _fmt(tag):
            s = pg.get(tag) or {}
            if not s:
                return "UNAVAILABLE"
            return f"{s.get('rate')} {'PASS' if s.get('PASS') else 'FAIL'}"
        baseline_c3_re = _fmt("C3_c3_re")
        baseline_c3_120 = _fmt("C3_c3_120")
        overall = (
            "CLOSED"
            if (pg.get("production_ready_385") and pg.get("production_ready_120"))
            else "OPEN"
        )
    except (OSError, json.JSONDecodeError) as exc:
        print(f"WARN: cannot read rebuilt-C3 score baselines: {exc}")
        baseline_c3_re, baseline_c3_120, overall = (
            "UNAVAILABLE", "UNAVAILABLE", "OPEN")

    payload = {
        "gate": "RRC-1 aspiration β calibration",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "single_lever": "noise_bias = β",
        "betas": BETAS,
        "objective": {
            "formula": "|HFΔ3–8k| + λ·env_L1 + μ·|centroidΔ|",
            "lambda_env": LAM_ENV,
            "mu_centroid": MU_CEN,
            "constraints": "C1 / formants_meas / P1 / C3 bar untouched",
        },
        "rows": rows,
        "best": {
            "beta": best["aggregate"]["beta"],
            "aggregate": best["aggregate"],
        },
        "candidate_interval_beta": interval,
        "anchors": {
            "A0_beta": -6.0,
            "A2_beta": 0.0,
            "A2_is_upper_bound_not_production": True,
        },
        "next": (
            "RRC-1B freeze β → RQD regression → C1 regression → "
            "matched C3 natural-F0 → @120 regression. "
            "C3 bar unchanged. Do not skip RQD if C3 alone looks good."
        ),
        "G1C_freeze_unchanged": {
            "c3_120": baseline_c3_120,
            "c3_re": baseline_c3_re,
            "overall": overall,
            "source": "rq_g1c_c3_rebuilt_score_out.json (computed cross-check)",
        },
        "PASS": calibration_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("BEST β", best["aggregate"]["beta"], "obj", best["aggregate"]["objective"])
    print("interval", interval)
    print("calibration_ok", calibration_ok,
          "| baselines", baseline_c3_re, "/", baseline_c3_120, "/", overall)
    return 0 if calibration_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
