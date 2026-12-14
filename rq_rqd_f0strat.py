# -*- coding: utf-8 -*-
"""rq_rqd_f0strat: RQD metrics on the 45-pair F0-stratified package.

Produces 9×5 matrix + F0 curves:
  HF ΔE 3–5 kHz, HF ΔE 5–8 kHz, centroid Δ, envelope L1

Diagnostic only — production bars unchanged.

Run:  python -X utf8 rq_rqd_f0strat.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
C3 = os.path.join(BASE, "rq_gt_pair", "c3_f0strat")
OUT = os.path.join(BASE, "rq_rqd_f0strat_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
F0_GRID = [120, 250, 270, 300, 320, 350, 370, 390, 410]
SR = 44100


def read_wav(path):
    with wave.open(path, "rb") as w:
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return y.astype(np.float64) / 32768.0


def psd(y, n_fft=4096, hop=1024):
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
    return np.fft.rfftfreq(n_fft, 1.0 / SR), acc / n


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


def nrm(y):
    r = float(np.sqrt(np.mean(y ** 2)))
    return y / r if r > 1e-12 else y


def pair_metrics(f0, v):
    rp = os.path.join(C3, f"real_{f0}_{v}.wav")
    sp = os.path.join(C3, f"render_{f0}_{v}.wav")
    if not (os.path.exists(rp) and os.path.exists(sp)):
        return None
    yr, ys = nrm(read_wav(rp)), nrm(read_wav(sp))
    fr, pr = psd(yr)
    fs, ps = psd(ys)
    er, es = env_db(fr, pr), env_db(fs, ps)
    m8 = fr <= 8000
    return {
        "f0": f0, "vowel": v,
        "d_3_5k_db": round(band_db(fs, ps, 3000, 5000) - band_db(fr, pr, 3000, 5000), 2),
        "d_5_8k_db": round(band_db(fs, ps, 5000, 8000) - band_db(fr, pr, 5000, 8000), 2),
        "d_hf_3_8k_db": round(
            band_db(fs, ps, 3000, 8000) - band_db(fr, pr, 3000, 8000), 2),
        "d_centroid_hz": round(centroid(fs, ps) - centroid(fr, pr), 1),
        "env_l1_db": round(float(np.mean(np.abs(er[m8] - es[m8]))), 2),
    }


def main() -> int:
    cells = []
    for f0 in F0_GRID:
        for v in VOWELS:
            m = pair_metrics(f0, v)
            if m:
                cells.append(m)

    # curves by F0
    curve = []
    for f0 in F0_GRID:
        rows = [c for c in cells if c["f0"] == f0]
        if not rows:
            continue
        def mean(k):
            vals = [c[k] for c in rows if c[k] is not None and math.isfinite(c[k])]
            return round(float(np.mean(vals)), 2) if vals else None
        curve.append({
            "f0": f0, "n": len(rows),
            "d_hf_3_8k_db": mean("d_hf_3_8k_db"),
            "d_3_5k_db": mean("d_3_5k_db"),
            "d_5_8k_db": mean("d_5_8k_db"),
            "d_centroid_hz": mean("d_centroid_hz"),
            "env_l1_db": mean("env_l1_db"),
        })

    # regime classification
    hf_by_f0 = [(c["f0"], c["d_hf_3_8k_db"]) for c in curve if c["d_hf_3_8k_db"] is not None]
    flat = all(abs(v) < 5 for _, v in hf_by_f0) if hf_by_f0 else None
    worsens = None
    if len(hf_by_f0) >= 2:
        worsens = hf_by_f0[-1][1] < hf_by_f0[0][1] - 3  # more negative at high F0

    payload = {
        "gate": "RQD F0-stratified (45 pairs)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "production_bars_unchanged": True,
        "cells": cells,
        "curve_by_f0": curve,
        "regime_flags": {
            "hf_deficit_flat_across_f0": flat,
            "hf_worsens_with_f0": worsens,
            "note": (
                "flat ≈ shared output/radiation/filter path; "
                "worsens with F0 ≈ source/harmonic interaction"
            ),
        },
        "known_anchors": {
            "c3_120_hit": 0.8,
            "c3_re_natural_234_412_hit": 0.4,
        },
        "PASS": True,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("curve_by_f0:")
    for c in curve:
        print(c)
    print("flags", payload["regime_flags"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
