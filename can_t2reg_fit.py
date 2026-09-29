# -*- coding: utf-8 -*-
"""can_t2reg_fit: D-REG 5-point tone-realization curves (ruling 3 B-lite).

Data: 5 registers x si1..si6 — T2REG_lo (very low), T21_mel take1/2/3
(low/mid/high), T2REG_hi (very high). Per take: steady-portion slope
([35%,100%] of the tone chunk, ST; same estimator as verify_can_t2.t2_01)
+ register center f0 (la-la lead-in median). Per tone: slope vs register
center f0 -> linear fit slope(f0) = a + b*f0 -> register-dimension design
constants for the tone map (f0-target map input).
Writes can_t2reg_fit.json.
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from verify_can_t2 import (USERDIR, contour_features,  # noqa: E402
                           read16)

OUT = os.path.join(BASE, "can_t2reg_fit.json")

TONES = [f"si{k}" for k in range(1, 7)]
REGS = [("lo", "T2REG_lo_{t}.wav"), ("low", "T21_mel_{t}.wav"),
        ("mid", "T21_mel_{t}_take2.wav"), ("high", "T21_mel_{t}_take3.wav"),
        ("hi", "T2REG_hi_{t}.wav")]


def register_center(x, kind):
    """Median f0 of the lead-in (la-la) chunk = the melodic anchor."""
    from verify_can_t2 import f0_track, voiced_chunks
    f0 = f0_track(x)
    chunks = voiced_chunks(f0, min_frames=5)
    if not chunks:
        return None
    seg = f0[chunks[0][0]:chunks[0][1]]
    seg = seg[~np.isnan(seg)]
    return float(np.median(seg)) if len(seg) >= 5 else None


def main():
    rows = {t: [] for t in TONES}          # tone -> (center_f0, slope)
    skipped = []
    for tone in TONES:
        for reg, fn in REGS:
            p = os.path.join(USERDIR, fn.format(t=tone))
            if not os.path.exists(p):
                skipped.append(fn.format(t=tone))
                continue
            x = read16(p)
            f = contour_features(x, "mel")
            if f is None:
                skipped.append(fn.format(t=tone))
                continue
            c = register_center(x, "mel")
            if c is None:
                skipped.append(fn.format(t=tone))
                continue
            rows[tone].append({"reg": reg, "center_f0": round(c, 1),
                               "slope_st": round(f[0], 2),
                               "range_st": round(f[1], 2)})
    fits = {}
    for tone, pts in rows.items():
        if len(pts) < 3:
            fits[tone] = {"points": pts, "fit": None,
                          "note": "insufficient registers"}
            continue
        x = np.array([p["center_f0"] for p in pts])
        y = np.array([p["slope_st"] for p in pts])
        b, a = np.polyfit(x, y, 1)
        pred = a + b * x
        ss_res = float(((y - pred) ** 2).sum())
        ss_tot = float(((y - y.mean()) ** 2).sum()) + 1e-12
        fits[tone] = {
            "points": pts,
            "fit": {"slope_per_hz": round(float(b), 5),
                    "slope_at_150hz": round(float(a + b * 150.0), 2),
                    "r2": round(1.0 - ss_res / ss_tot, 3)},
        }
    out = {
        "component": "D-REG 5-point tone-realization curves (B-lite "
                     "supplement, ruling 2026-09-30)",
        "registers": [r for r, _ in REGS],
        "skipped": skipped,
        "tones": fits,
        "design_note": "tone-map register dimension: slope(f0_center) = "
                       "a + b*f0 per tone; b != 0 = the contour must "
                       "rotate with register (register-aware targets)",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    for tone in TONES:
        f = fits[tone]["fit"]
        pts = "; ".join(f"{p['reg']}@{p['center_f0']:.0f}Hz:"
                        f"{p['slope_st']:+.2f}" for p in fits[tone]["points"])
        print(f"[t2reg] {tone}: {pts}"
              + (f"  -> slope {f['slope_per_hz']:+.5f}/Hz, "
                 f"@150Hz {f['slope_at_150hz']:+.2f} ST, R2 {f['r2']}"
                 if f else " (no fit)"))
    print(f"[t2reg] -> {OUT}")


if __name__ == "__main__":
    main()
