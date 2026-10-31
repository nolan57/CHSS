#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Closed-loop LF shape sweep for lf_flow_f0t (DR-gated): band deltas vs the
certified lf_flow AND the verify_eng_f0 GLIDE gate's own HPS tracker.

Root cause established 2026-10-31: ANY 2-segment Rosenberg sharpening (tn
0.15 -> 0.04/0.05/0.08/0.12/0.14, both OQ grids) trips single-frame HPS
octave-up errors in the 120-300 Hz glide (e.g. one frame reading 366.1 Hz =
2x183.0), and the frozen gate counts any octave jump as FAIL. This sweep adds
a 3-segment family (cosine rise / PLATEAU / cosine fall) that decouples the
H1-sustaining plateau from the HF-producing fast fall, and evaluates each
candidate against BOTH criteria with the gate's own detector in the loop
(lf_flow_f0t monkeypatched in-process; no source file modified).

Acceptance (pre-registered): all three gate glides 0 octave jumps AND
d(1.5-4k) >= -6 dB AND |d(0.5-1.5k)| <= 6 dB AND d(4-10k) >= -20 dB.
Run: python -X utf8 sweep_lf_shape2.py
"""
import sys

import numpy as np
import torch

sys.path.insert(0, '.')
import tract.source_interface as si
import verify_eng_f0 as G
from tract.source_interface import lf_flow

SR = 44100
F0 = 210.0


def shape3(f0_t, n_out, sample_rate=SR, tp=0.45, pp=0.40, tn=0.05, airflow=0.4):
    """3-segment phase-domain pulse: cosine rise to 1.0, plateau at 1.0,
    cosine fall to 0. Same phase-continuous construction as lf_flow_f0t."""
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
    rise_m = t < tp
    plat_m = (~rise_m) & (t < tp + pp)
    fall_m = (~rise_m) & (~plat_m) & (t < tp + pp + tn)
    u[rise_m] = 0.5 * (1.0 - np.cos(np.pi * t[rise_m] / tp))
    u[plat_m] = 1.0
    u[fall_m] = 0.5 * (1.0 + np.cos(np.pi * (t[fall_m] - tp - pp) / tn))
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


def glide_jumps():
    """Run the gate's own three glides with the patched source; return total jumps."""
    total = 0
    detail = []
    for f0_a, f0_b, name in ((80.0, 700.0, "80_to_700"),
                             (700.0, 80.0, "700_to_80"),
                             (120.0, 300.0, "120_to_300")):
        traj = G.make_glide_traj(f0_a, f0_b, duration_s=1.2)
        y, _dt, _buf = G.render(traj)
        y = np.asarray(y, dtype=np.float64)
        track = G.frame_f0_track(y, 44100)
        jumps = 0
        for i in range(1, len(track)):
            if track[i - 1] > 1 and track[i] > 1:
                r = track[i] / track[i - 1]
                if r < 0.55 or r > 1.8:
                    jumps += 1
        detail.append({name: jumps})
        total += jumps
    return total, detail


def main() -> int:
    n = int(1.0 * SR)
    with torch.no_grad():
        u_v6, _ = lf_flow(F0, 0.5, 0.4, 0.5, 0.5, 0.3, n, sample_rate=SR,
                          noise_bias=0.0)
    u_v6 = np.asarray(u_v6.detach().numpy() if hasattr(u_v6, "detach") else u_v6,
                      dtype=np.float64).flatten()
    bv = bands(u_v6)

    orig = si.lf_flow_f0t
    candidates = [
        # (label, tp, pp, tn)  — OQ = tp+pp+tn
        ("2seg-head-ref", 0.55, 0.00, 0.15),
        ("3seg-a", 0.45, 0.40, 0.05),
        ("3seg-b", 0.40, 0.45, 0.05),
        ("3seg-c", 0.45, 0.42, 0.03),
        ("3seg-d", 0.50, 0.35, 0.04),
        ("3seg-e", 0.40, 0.40, 0.08),
        ("3seg-f", 0.35, 0.45, 0.08),
        ("3seg-g", 0.45, 0.45, 0.03),
    ]
    rows = []
    try:
        for label, tp, pp, tn in candidates:
            if pp <= 0.0:
                def patched(f0_t, n_out, sample_rate=SR, **kw):
                    return orig(f0_t, n_out, sample_rate=sample_rate, **kw)  # head reference
            else:
                def patched(f0_t, n_out, sample_rate=SR, _tp=tp, _pp=pp, _tn=tn, **kw):
                    return torch.from_numpy(
                        shape3(f0_t, n_out, sample_rate, tp=_tp, pp=_pp,
                               tn=_tn).astype(np.float32)).unsqueeze(0)
            si.lf_flow_f0t = patched
            u = np.asarray(patched(np.array([F0]), n, SR), dtype=np.float64).flatten()
            bg = bands(u)
            d15 = bg["0.5-1.5k"] - bv["0.5-1.5k"]
            d14 = bg["1.5-4k"] - bv["1.5-4k"]
            d410 = bg["4-10k"] - bv["4-10k"]
            jumps, detail = glide_jumps()
            ok = bool(jumps == 0 and d14 >= -6.0 and abs(d15) <= 6.0 and d410 >= -20.0)
            rows.append({"label": label, "tp": tp, "pp": pp, "tn": tn,
                         "d_0.5-1.5k": round(d15, 2), "d_1.5-4k": round(d14, 2),
                         "d_4-10k": round(d410, 2), "octave_jumps": jumps,
                         "jump_detail": detail, "accept": ok})
            print(f"{label:14s} tp={tp:.2f} pp={pp:.2f} tn={tn:.2f} "
                  f"1.5-4k={d14:+7.2f} 0.5-1.5k={d15:+6.2f} 4-10k={d410:+7.2f} "
                  f"jumps={jumps} {'PASS' if ok else 'fail'}")
    finally:
        si.lf_flow_f0t = orig

    hits = [r for r in rows if r["accept"]]
    rec = max(hits, key=lambda r: r["d_1.5-4k"]) if hits else None
    import json
    out = {
        "stage": "closed-loop LF shape sweep (band acceptance AND gate-detector octave stability)",
        "instrument": "210 Hz/44.1k band deltas vs certified lf_flow + the verify_eng_f0 HPS tracker on all three gate glides, in-loop",
        "root_cause": "2-segment Rosenberg sharpening trips single-frame HPS octave-up errors (frozen gate counts any jump as FAIL)",
        "acceptance": "0 octave jumps on all gate glides AND d(1.5-4k) >= -6 AND |d(0.5-1.5k)| <= 6 AND d(4-10k) >= -20",
        "rows": rows,
        "recommendation": (f"{rec['label']} (tp={rec['tp']}, pp={rec['pp']}, tn={rec['tn']})"
                            if rec else "NO candidate met dual acceptance — LF/偏闷 fix requires a gate-instrument DR (owner decision); revert LF to HEAD"),
    }
    with open("sweep_lf_shape2_out.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote sweep_lf_shape2_out.json")
    print("recommendation:", out["recommendation"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
