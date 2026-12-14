# -*- coding: utf-8 -*-
"""rq_track_a_instrument: revise F1@120 reading — double harmonic-lock + geometry residual.

Produces rq_track_a_instrument_out.json

Findings encoded here (do not re-derive):
  A. soft_centroid @120 locks to 3·F0 ≈ 360 Hz (all a/i/u)
  B. harm_env peak @120 locks to 5·F0 ≈ 600 Hz for mid vowels (i/u/e/o)
     and 6·F0 ≈ 720 Hz for /a/ — i-u "0 Hz gap" was ALSO instrument
  C. FD transfer (F0-independent) is the reliable formant layer:
        a 672/1532 · i 562/1558 · u 554/1422 · e 606/1516 · o 638/1442
     vs GT  a 645/1494 · i 490/1593 · u 462/1305 · e 548/1481 · o 580/1329
     Mid-vowel F1 spread GT 118 Hz → FD 84 Hz; systematic +60..+90 Hz bias.
  D. KLRenderer knobs (loss_alpha, r_lip, a_glottis, LF) do NOT move
     formant positions (16-cell sweep, rq_track_a_contrast_out.json).

Revised verdict:
  GEOMETRY_TRANSFER_MIDVOWEL_COMPRESSION + DOUBLE_INSTRUMENT_LOCK
  (supersedes RENDERER_REALIZATION_FAILURE_CANDIDATE and
   INSTRUMENT_COLLAPSE_PLUS_RESIDUAL_IU_MERGE as the primary reading)

Identity remains FROZEN on geo-lib formants_meas. Renderer FAIL ⇏ Component FAIL.

Run:  python -X utf8 rq_track_a_instrument.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from rq_track_a_f1_120 import fd_formants, ir_formants

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "rq_track_a_instrument_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
MID = ["i", "u", "e", "o"]
F0 = 120.0


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()

    rows = {}
    for v in VOWELS:
        gt = np.asarray(fm[v], dtype=np.float64)
        fd, _ = fd_formants(a44[v])
        ir = ir_formants(a44[v])
        rows[v] = {
            "gt_F1F2": [float(gt[0]), float(gt[1])],
            "fd_F1F2": [fd[0], fd[1] if len(fd) > 1 else float("nan")],
            "ir_F1F2": [ir[0], ir[1] if len(ir) > 1 else float("nan")],
            "e_fd_F1": float(fd[0] - gt[0]) if math.isfinite(fd[0]) else None,
            "e_fd_F2": float((fd[1] if len(fd) > 1 else float("nan")) - gt[1]),
        }

    gt_mid = [rows[v]["gt_F1F2"][0] for v in MID]
    fd_mid = [rows[v]["fd_F1F2"][0] for v in MID]
    gt_spread = max(gt_mid) - min(gt_mid)
    fd_spread = max(fd_mid) - min(fd_mid)
    mid_bias = float(np.mean([rows[v]["e_fd_F1"] for v in MID]))

    payload = {
        "gate": "Track-A instrument revision — F1@120 double harmonic-lock",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "no_training": True,
        "f0": F0,
        "instrument_locks": {
            "soft_centroid": f"locks to ~3*F0={3*F0:.0f} Hz (rq_diag_120)",
            "harm_env_peak": f"locks to ~5*F0={5*F0:.0f} Hz for mid vowels "
                             f"and ~6*F0={6*F0:.0f} Hz for /a/ "
                             f"(rq_track_a_contrast / F1 596-602 & 714)",
            "lpc_roots": "empty / unstable on pure harmonic KL output @120",
            "FD_transfer": "F0-independent; reliable formant layer",
            "waveguide_IR": "agrees with FD within ~1 Hz",
        },
        "per_vowel": rows,
        "midvowel_F1": {
            "gt_spread_hz": float(gt_spread),
            "fd_spread_hz": float(fd_spread),
            "mean_fd_bias_hz": mid_bias,
            "f0_spacing_hz": F0,
            "note": (
                "FD mid-vowel F1 spread "
                f"{fd_spread:.0f} Hz < F0 spacing {F0:.0f} Hz → any "
                "harmonic-grid instrument merges i/u/e/o at 120"
            ),
        },
        "knob_sweep": {
            "file": "rq_track_a_contrast_out.json",
            "result": "loss_alpha/r_lip/a_glottis/LF do not move formants",
            "best_equals_baseline": True,
        },
        "classification": {
            "verdict": "GEOMETRY_TRANSFER_MIDVOWEL_COMPRESSION + DOUBLE_INSTRUMENT_LOCK",
            "reading": (
                "Soft-F1@120 collapse (1.6 Hz) = instrument H3 lock. "
                "Harm-env i/u merge (0 Hz) = instrument H5 lock (both ≈600). "
                "True residual: geo-lib a44 → transfer compresses mid-vowel F1 "
                f"(GT spread {gt_spread:.0f} Hz → FD {fd_spread:.0f} Hz; "
                f"mean bias +{mid_bias:.0f} Hz) so at F0=120 the physical "
                "formants sit inside one harmonic spacing. "
                "Realization knobs cannot invent a gap the transfer does not "
                "have. Identity authority remains geo-lib formants_meas."
            ),
            "supersedes": [
                "rq_diag_120 RENDERER_REALIZATION_FAILURE_CANDIDATE",
                "rq_track_a_f1_120 INSTRUMENT_COLLAPSE_PLUS_RESIDUAL_IU_MERGE",
            ],
        },
        "next": (
            "1) P1.3 / G1-B identity instrument = FD/transfer formants "
            "(F0-independent) + multi-cue (F1 for /a/, F2/tilt for mid). "
            "2) Decision point (principal): mid-vowel geometry inversion bias "
            "is outside renderer knobs — re-invert a44 for i/u/e/o "
            "(requires decision record; identity formants_meas unchanged) "
            "OR accept 120 as multi-cue / partial certification. "
            "3) Re-render G1-C@120 via KLRenderer and human re-listen. "
            "4) Do NOT retune soft_centroid/harm_env to force a pass."
        ),
        "invariant": "Renderer FAIL does not collapse to Component FAIL",
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("verdict", payload["classification"]["verdict"])
    print("mid GT spread", round(gt_spread, 1), "FD", round(fd_spread, 1),
          "bias", round(mid_bias, 1))
    for v in VOWELS:
        r = rows[v]
        print(v, "GT", [round(x, 1) for x in r["gt_F1F2"]],
              "FD", [round(x, 1) for x in r["fd_F1F2"]],
              "eF1", round(r["e_fd_F1"], 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
