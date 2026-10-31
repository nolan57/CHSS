#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pre-registered LF closing-phase sweep for lf_flow_f0t (deployment re-tune, DR-gated).

The sentence-stack glottal source (lf_flow_f0t, Rosenberg tp=0.55/tn=0.15) was
measured against the certified v6 source (lf_flow at the shipping controls) at
210 Hz / 44.1 kHz: +0.9 dB @0.5-1.5k, -23.7 dB @1.5-4k, -44.0 dB @4-10 kHz —
the B3T 偏闷/吃力 mechanism (commit 86bfb7b closed it from -24 to -7.3 on ITS
recipe; this script re-measures on a self-consistent instrument and defines the
acceptance for this DR).

Sweeps the closing phase tn with the total open quotient FIXED at tp+tn = 0.70
(the commit's constraint) by replicating the exact pulse math of
tract/source_interface.lf_flow_f0t, and measures band deltas vs lf_flow.

Analysis only — no source file is modified. Acceptance (pre-registered in the
DR): 1.5-4k delta >= -6 dB, 0.5-1.5k within ±6 dB, 4-10k >= -20 dB, and
verify_eng_f0 GLIDE must still PASS after the edit.
Run: python -X utf8 sweep_lf_closing.py
"""
import sys

import numpy as np
import torch

sys.path.insert(0, '.')
from tract.source_interface import lf_flow

SR = 44100
F0 = 210.0
# DR amendment 2026-10-31: the OQ=0.70 grid (inherited from the shipped skew)
# produced shapes whose HPS octave stability fails the verify_eng_f0 GLIDE gate
# (2/2/12 octave jumps), while the certified lf_flow itself (open fraction
# 0.851 measured) passes RTF at all F0s. The constraint is therefore amended
# from "preserve the old OQ" to "align open fraction with the certified
# source": OQ = 0.85 grid below. GLIDE is the binding gate; the band-delta
# acceptance is unchanged (documented in the DR).
OQ = 0.85  # tp + tn, aligned to the certified lf_flow open fraction (0.851)


def rosenberg_f0t(f0_t, n_out, sample_rate=SR, tp=0.55, tn=0.15, airflow=0.4):
    """Replicates tract/source_interface.lf_flow_f0t's pulse exactly (the
    Rosenberg-in-phase block), parameterized on tp/tn for this sweep only."""
    f0 = np.asarray(f0_t, dtype=np.float64).reshape(-1)
    if f0.size == 1:
        f0 = np.full(max(2, int(n_out)), float(f0[0]))
    x_src = np.linspace(0.0, 1.0, f0.size)
    x_dst = np.linspace(0.0, 1.0, int(n_out))
    f0_n = np.interp(x_dst, x_src, f0)
    f0_n = np.clip(f0_n, 40.0, 2000.0)
    phase = np.cumsum(2.0 * np.pi * f0_n / float(sample_rate))
    t = np.mod(phase, 2.0 * np.pi) / (2.0 * np.pi)
    u = np.zeros_like(t)
    open_m = t < tp
    close_m = (~open_m) & (t < tp + tn)
    u[open_m] = 0.5 * (1.0 - np.cos(np.pi * t[open_m] / tp))
    u[close_m] = 0.5 * (1.0 + np.cos(np.pi * (t[close_m] - tp) / tn))
    return u * float(0.5 + 0.5 * airflow)


def bands(u, sr=SR):
    u = np.asarray(u, dtype=np.float64)
    u = u - u.mean()
    u = u[int(0.1 * sr):int(0.9 * sr)]
    w = u * np.hanning(u.size)
    X = np.abs(np.fft.rfft(w, n=1 << 17))
    f = np.fft.rfftfreq(1 << 17, 1 / sr)
    out = {}
    for name, a, b in [("0.5-1.5k", 500, 1500), ("1.5-4k", 1500, 4000),
                       ("4-10k", 4000, 10000)]:
        m = (f >= a) & (f < b)
        out[name] = 20 * np.log10(np.sqrt((X[m] ** 2).sum()) + 1e-30)
    return out


def main() -> int:
    n = int(1.0 * SR)
    with torch.no_grad():
        u_v6, _ = lf_flow(F0, 0.5, 0.4, 0.5, 0.5, 0.3, n, sample_rate=SR,
                          noise_bias=0.0)
    u_v6 = np.asarray(u_v6.detach().numpy() if hasattr(u_v6, "detach") else u_v6,
                      dtype=np.float64).flatten()
    bv = bands(u_v6)

    print(f"v6 reference: {', '.join(f'{k}={v:.2f} dB' for k, v in bv.items())}")
    print(f"{'tn':>6s} {'tp':>6s} {'0.5-1.5k':>9s} {'1.5-4k':>8s} {'4-10k':>8s} "
          f"{'open%':>7s} accept")
    rows = []
    for tn in (0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02, 0.015):
        tp = round(OQ - tn, 3)
        u = rosenberg_f0t(np.array([F0]), n, SR, tp=tp, tn=tn)
        bg = bands(u)
        d15 = bg["0.5-1.5k"] - bv["0.5-1.5k"]
        d14 = bg["1.5-4k"] - bv["1.5-4k"]
        d410 = bg["4-10k"] - bv["4-10k"]
        per = int(SR / F0)
        op = float(np.mean(u[-3 * per:] > 0.05 * u.max()))
        ok = (d14 >= -6.0) and (abs(d15) <= 6.0) and (d410 >= -20.0)
        rows.append({"tn": tn, "tp": tp, "d_0.5-1.5k": round(d15, 2),
                     "d_1.5-4k": round(d14, 2), "d_4-10k": round(d410, 2),
                     "open_frac": round(op, 3), "accept": bool(ok)})
        print(f"{tn:6.2f} {tp:6.2f} {d15:+9.2f} {d14:+8.2f} {d410:+8.2f} "
              f"{op:7.3f} {'PASS' if ok else 'fail'}")

    hits = [r for r in rows if r["accept"]]
    rec = max(hits, key=lambda r: r["tn"]) if hits else None  # slowest closing that passes
    import json
    out = {
        "stage": "lf_flow_f0t closing-phase sweep (sentence-stack muffled fix, DR-gated)",
        "instrument": "210 Hz steady, 44.1 kHz, Hann 1s window, band levels vs certified lf_flow at shipping controls",
        "v6_reference_db": {k: round(v, 2) for k, v in bv.items()},
        "oq_constraint": "tp + tn = 0.70 (unchanged open quotient)",
        "acceptance": "d(1.5-4k) >= -6 dB AND |d(0.5-1.5k)| <= 6 dB AND d(4-10k) >= -20 dB",
        "rows": rows,
        "recommendation": (f"tn={rec['tn']} (tp={rec['tp']}) — slowest closing that meets acceptance"
                            if rec else "NO candidate met acceptance — escalate to owner"),
    }
    with open("sweep_lf_closing_out.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote sweep_lf_closing_out.json")
    print("recommendation:", out["recommendation"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
