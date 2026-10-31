#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pre-registered alveolar burst-band sweep (deployment re-tune, DR-gated).

Renders daa1/taa1 in the REGISTERED polyu-gate config (posture 0.35 via
place_posture=True, aspiration-correct, f0 385, release±10 ms window, 8192-FFT
amplitude centroid — identical instrument to verify_polyu_similarity.py) across
candidate UNIFIED alveolar bands, and reports the rendered centroid against:
  d range [1254.7, 1771.3] Hz, t range [1743.2, 3845.3] Hz
  joint window (both ranges) [1743.2, 1771.3] Hz  ← pre-registered target
Analysis only: PLACE_BURST_BAND_HZ is monkeypatched in-process; no source file
is modified. Run: python -X utf8 sweep_alveolar_band.py
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
SR = 44100

CANDIDATES = [
    ("current", (200.0, 2000.0)),
    ("u1", (150.0, 1600.0)),
    ("u2", (150.0, 1400.0)),
    ("u3", (150.0, 1200.0)),
    ("u4", (120.0, 1000.0)),
    ("u5", (100.0, 900.0)),
    ("u6", (100.0, 800.0)),
    ("frozen-d-ref", (80.0, 650.0)),
    ("frozen-t-ref", (800.0, 2500.0)),
]
D_RANGE = (1254.7, 1771.3)
T_RANGE = (1743.2, 3845.3)
JOINT = (max(D_RANGE[0], T_RANGE[0]), min(D_RANGE[1], T_RANGE[1]))


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)
    original = dict(rar.PLACE_BURST_BAND_HZ)

    rows = []
    for name, band in CANDIDATES:
        rar.PLACE_BURST_BAND_HZ["alveolar"] = band
        rar.PLACE_BURST_BAND_HZ["alveolar_asp"] = band
        cents = {}
        for tok, asp in (("daa1", False), ("taa1", True)):
            traj = rar.build_cv_trajectory(
                {"id": "d" if not asp else "t", "class": "stop",
                 "place": "alveolar", "aspirated": asp},
                a44, f0=385.0, place_posture=True)
            y, _b, _s = rar.render_traj(traj, f0_regime="385")
            y = np.asarray(y, dtype=np.float64)
            ev = np.asarray(traj.meta.get("event_source", []), dtype=np.float64)
            lat = 44 * 344.0 / 0.175
            nz = np.flatnonzero(np.abs(ev) > 0)
            rel_s = nz[0] / lat if nz.size else 0.055
            b0 = max(0, int((rel_s - 0.010) * SR))
            b1 = min(len(y), int((rel_s + 0.010) * SR))
            seg = y[b0:b1] if b1 > b0 else y[b0:b0 + int(0.01 * SR)]
            X = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n=8192))
            f = np.fft.rfftfreq(8192, d=1.0 / SR)
            cents[tok] = float((X * f).sum() / max(float(X.sum()), 1e-30))
        rows.append({
            "candidate": name, "band_hz": list(band),
            "daa1_centroid_hz": round(cents["daa1"], 1),
            "taa1_centroid_hz": round(cents["taa1"], 1),
            "daa1_in_d_range": bool(D_RANGE[0] <= cents["daa1"] <= D_RANGE[1]),
            "taa1_in_t_range": bool(T_RANGE[0] <= cents["taa1"] <= T_RANGE[1]),
            "in_joint_window": bool(JOINT[0] <= cents["daa1"] <= JOINT[1]),
        })
        print(f"{name:14s} band={band} d={cents['daa1']:7.1f} t={cents['taa1']:7.1f} "
              f"d_in={rows[-1]['daa1_in_d_range']} t_in={rows[-1]['taa1_in_t_range']} "
              f"joint={rows[-1]['in_joint_window']}")

    rar.PLACE_BURST_BAND_HZ.clear()
    rar.PLACE_BURST_BAND_HZ.update(original)

    hits = [r for r in rows if r["in_joint_window"]]
    out = {
        "stage": "alveolar unified-band sweep (deployment re-tune pre-registration evidence)",
        "config": "polyu-gate instrument: posture 0.35, aspiration-correct, f0 385, release±10 ms, 8192-FFT centroid",
        "targets": {"d_range_hz": list(D_RANGE), "t_range_hz": list(T_RANGE),
                    "joint_window_hz": list(JOINT)},
        "rows": rows,
        "joint_hits": [r["candidate"] for r in hits],
        "recommendation": (f"unified band = {hits[0]['band_hz']} (candidate {hits[0]['candidate']})"
                            if hits else "NO candidate hit the joint window — widen the grid or consider the aspiration-split fallback (DR §fallback)"),
    }
    with open(os.path.join(BASE, "sweep_alveolar_band_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote sweep_alveolar_band_out.json")
    print("recommendation:", out["recommendation"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
