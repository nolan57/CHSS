# -*- coding: utf-8 -*-
"""analyze_vowel_length_scaling: does tract length close the vowel-identity gap?

Research Audit R-C (`docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md`)
requires the length axis to be answered explicitly rather than absorbed into a
fixed 0.175 m. This holds the certified area *shape* fixed and varies
`tract_len`, so the answer separates "wrong length" from "wrong shape".

Instrument: `tract.ref_fd_solver.reference_tract_transfer` at 2001 points
(0.15 Hz agreement with the 4001-point reading on the certified areas).
Diagnostic only.

Run:  python -X utf8 analyze_vowel_length_scaling.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tract.ref_fd_solver import reference_tract_transfer  # noqa: E402

OUT = ROOT / "analyze_vowel_length_scaling_out.json"
VOWELS = ("a", "e", "i", "o", "u")
LENGTHS = (0.195, 0.185, 0.175, 0.165, 0.155, 0.145, 0.135, 0.125)
N_FINE = 2001


def resonances(areas, tract_len, n_peaks=3):
    f = np.linspace(100.0, 3800.0, N_FINE)
    mag = 20.0 * np.log10(np.abs(reference_tract_transfer(
        areas, f, tract_len=tract_len)) + 1e-12)
    df = f[1] - f[0]
    out = []
    for i in range(1, mag.size - 1):
        if f[i] < 180.0:
            continue
        if mag[i] > mag[i - 1] and mag[i] >= mag[i + 1]:
            hz = float(f[i])
            y0, y1, y2 = mag[i - 1], mag[i], mag[i + 1]
            den = y0 - 2.0 * y1 + y2
            if abs(den) > 1e-12:
                hz += float(0.5 * (y0 - y2) / den) * df
            out.append(round(hz, 1))
        if len(out) >= n_peaks:
            break
    return (out + [None, None, None])[:n_peaks]


def main() -> int:
    import render_sentence_runtime as R
    import yue_identity as Y

    reg = Y.load_registry()["entries"]
    male = {v: [float(reg[f"yue.vowel.{v if v != 'a' else 'aa'}"]["speakers"]
                             ["male"][k]) for k in ("f1", "f2", "f3")]
            for v in VOWELS}
    female = {v: [float(reg[f"yue.vowel.{v if v != 'a' else 'aa'}"]["speakers"]
                               ["female"][k]) for k in ("f1", "f2", "f3")]
              for v in VOWELS}

    rows = []
    for v in VOWELS:
        A = R.a44_of(v)
        grid = {f"{L:.3f}": resonances(A, L) for L in LENGTHS}
        base = grid["0.175"]
        # length that would put F2 on the male / female anchor, at fixed shape
        pred = {}
        for sex, tgt in (("male", male[v]), ("female", female[v])):
            if base[1] and tgt[1]:
                L_req = 0.175 * base[1] / tgt[1]
                pred[sex] = {
                    "target_f2_hz": round(tgt[1], 0),
                    "required_length_m": round(L_req, 3),
                    "required_length_in_range": bool(0.125 <= L_req <= 0.195),
                    "scaled_f1_hz": round(base[0] * 0.175 / L_req, 0),
                    "target_f1_hz": round(tgt[0], 0),
                    "f1_miss_hz": round(base[0] * 0.175 / L_req - tgt[0], 0),
                }
        rows.append({"vowel": v, "certified_44seg": [round(float(x) * 1e4, 3)
                                                     for x in A],
                     "by_length": grid, "length_for_f2": pred})

    # global statement: F2 ~ 1/L for a fixed shape
    scale = []
    for v in VOWELS:
        g = next(r for r in rows if r["vowel"] == v)["by_length"]
        f2_175, f2_125 = g["0.175"][1], g["0.125"][1]
        ratio_pred = (0.175 / 0.125)
        scale.append({"vowel": v, "f2_at_0.175": f2_175, "f2_at_0.125": f2_125,
                      "ratio_observed": round(f2_125 / f2_175, 3),
                      "ratio_if_pure_1_over_L": round(ratio_pred, 3)})

    payload = {
        "schema": "analyze/vowel-length-scaling/1",
        "experiment": "Hold the certified area shape fixed, vary tract length. "
                      "Does length alone close the vowel-identity gap?",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "related": {
            "reachability": "DSS_project/analyze_vowel_f2_reachability_out.json",
            "audit": "docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md (R-C)",
        },
        "method": {"instrument": "tract.ref_fd_solver.reference_tract_transfer",
                   "n_freq": N_FINE, "lengths_m": list(LENGTHS),
                   "shape": "certified a44_of() held fixed; only tract_len varies"},
        "scale_check": scale,
        "rows": rows,
        "caveats": [
            "Diagnostic only; not a gate.",
            "Scaling a fixed shape is not the same as re-articulating: it answers "
            "whether length is a sufficient explanation, not what length is right.",
            "The male and female anchors are single recordings each.",
        ],
    }
    Path(OUT).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print(f"{'vowel':>6} " + " ".join(f"{L:>16.3f}" for L in LENGTHS))
    for r in rows:
        print(f"{r['vowel']:>6} " + " ".join(
            f"{str(r['by_length'][f'{L:.3f}'][1]):>16}" for L in LENGTHS))
    print()
    for r in rows:
        p = r["length_for_f2"]["male"]
        print(f"  /{r['vowel']}/ male F2 {p['target_f2_hz']:.0f} needs L="
              f"{p['required_length_m']:.3f} m -> F1 becomes {p['scaled_f1_hz']:.0f}"
              f" (target {p['target_f1_hz']:.0f}, miss {p['f1_miss_hz']:+.0f} Hz)")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
