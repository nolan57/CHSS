# -*- coding: utf-8 -*-
"""verify_place_locus_window: how long does the place cue actually last?

Trigger: B2b (place 2AFC, randomised options, verified build) returned
20/36 = 0.556 [0.396, 0.705] -> L3_FAIL, i.e. the earlier B2 result (0.778)
did NOT replicate. Per protocol §5 (L1 pass + L3 fail) the question is which
acoustic cue is missing.

Measurement (frozen): LPC order 16 on 20 ms Hamming windows stepping across the
release-to-vowel span, F1 band-argmax in [250,900] Hz and F2 in [1000,2400] Hz,
for the three unaspirated places at F0 = 385 Hz.

Run:  python -X utf8 verify_place_locus_window.py
Out:  place_locus_window_out.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "place_locus_window_out.json")
SR = 44100
WINDOWS_MS = (55, 75, 95, 115, 135)
STOPS = (("p", "labial"), ("t", "alveolar"), ("k", "velar"))


def f12(seg, order=16):
    seg = seg * np.hamming(seg.size)
    r = np.correlate(seg, seg, mode="full")[seg.size - 1:seg.size + order]
    if r[0] <= 1e-12:
        return None, None
    R = np.array([[r[abs(i - j)] for j in range(order)] for i in range(order)])
    try:
        a = np.linalg.solve(R, -r[1:order + 1])
    except np.linalg.LinAlgError:
        return None, None
    from scipy.signal import freqz
    w, h = freqz([1.0], np.concatenate([[1.0], a]), worN=4096, fs=SR)
    mag = 20 * np.log10(np.abs(h) + 1e-12)
    out = []
    for lo, hi in ((250, 900), (1000, 2400)):
        m = (w >= lo) & (w <= hi)
        out.append(round(float(w[m][int(np.argmax(mag[m]))]), 0) if m.any()
                   else None)
    return tuple(out)


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    table = {}
    for tok, place in STOPS:
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place, "aspirated": False},
            a44, f0=385.0)
        y, _b, _s = rar.render_traj(traj, f0_regime="385")
        y = np.asarray(y, dtype=np.float64)
        row = {}
        for t0 in WINDOWS_MS:
            seg = y[int(t0 / 1000 * SR):int((t0 + 20) / 1000 * SR)]
            f1, f2 = f12(seg)
            row[f"{t0}-{t0+20}ms"] = {"F1": f1, "F2": f2}
        table[tok] = {"place": place, "windows": row}

    # how long does F2 differ across places by >= 300 Hz?
    spread = {}
    for t0 in WINDOWS_MS:
        k = f"{t0}-{t0+20}ms"
        vals = [table[tok]["windows"][k]["F2"] for tok, _ in STOPS]
        if all(v is not None for v in vals):
            spread[k] = {"F2_by_place": dict(zip([s[0] for s in STOPS], vals)),
                         "spread_hz": round(max(vals) - min(vals), 0)}
    cue_windows = [k for k, v in spread.items() if v["spread_hz"] >= 300]

    out = {
        "stage": "place locus window (protocol §5 missing-cue diagnostic)",
        "date": "2026-10-26",
        "method": "LPC16, 20 ms Hamming windows, F1 [250,900] F2 [1000,2400] Hz, "
                  "F0 385 Hz, unaspirated trio",
        "per_stop": table,
        "f2_spread_by_window": spread,
        "windows_with_place_cue": cue_windows,
        "verdict": ("PLACE_CUE_CONFINED — the place cue is measurable only in "
                    f"the window(s) {cue_windows} and has converged elsewhere; "
                    "there is no sustained place cue after the release"
                    if cue_windows and len(cue_windows) < len(spread) else
                    "PLACE_CUE_PRESENT_THROUGHOUT"
                    if cue_windows else "NO_PLACE_CUE_DETECTED"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in spread.items():
        print(f"{k}: {v['F2_by_place']} spread {v['spread_hz']:.0f} Hz")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
