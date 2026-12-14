# -*- coding: utf-8 -*-
"""analyze_l3_a19_representability: can an L3 44-segment tract be written into
the frozen 19-node canonical carrier without changing the geometry contract?

Why
---
The owner adopted L3 as the official vowel scheme and made the female group the
project default voice (DECISION_LOG 2026-12-12 (d), DR section 8i). The ladder
fits areas directly on the 44 solver segments. The canonical package, however,
stores a 19-node vector and the certification gate reproduces the 44 segments
as

    a44 = clip(GeometryAdapter.B @ a19, 5e-6, 2e-3)

(`verify_g1c_c1c8_syllable.py`, Amendment-1 carrier check). If no 19-node
vector reproduces an L3 profile, the adoption cannot go through the frozen
contract and needs a separate schema decision. This script answers that
question before anything is written into a canonical file: for each vowel it
fits the best bounded 19-node vector to the L3 44-segment target and reports
the formant residual of the projected tract.

The fit is least squares in log area (the solver's own coordinate), bounded to
the runtime area floor and the canonical clip ceiling, so the projection is a
tract the runtime can actually hold.

Not
---
* Not an adoption. Nothing is written to pcf1, the runtime, goldens or the C++
  contract; the output is a proposal + residual table for the adoption DR.
* Not a listening claim. The ear decides identity; this only proves the frozen
  geometry contract can represent the chosen profile.
* Not a re-fit of the anchors. The target is the ladder's L3 output, and the
  formants are measured on the projected 44-segment tract at the sex's runtime
  length.

Run:  python -X utf8 analyze_l3_a19_representability.py
      python -X utf8 analyze_l3_a19_representability.py --sex female
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

SEX_LEN = {"male": 0.175, "female": 0.145}
LADDERS = {
    "male": ROOT / "analyze_vowel_prior_retarget_out.json",
    "female": ROOT / "analyze_vowel_prior_retarget_female_out.json",
}
OUTS = {
    "male": ROOT / "analyze_l3_a19_representability_out.json",
    "female": ROOT / "analyze_l3_a19_representability_female_out.json",
}

VOWELS = ("a", "e", "i", "o", "u")
A19_FLOOR = 3.0e-5          # render_sentence_runtime.a44_of clip (m^2)
A44_CLIP_LO = 5.0e-6        # canonical carrier clip (verify_g1c)
A44_CLIP_HI = 2.0e-3
N_FINE = 2001
TOL_REL = 0.01


def _r3_m2(x):
    """m^2 with 6 significant digits is enough for a 44-segment tract."""
    return float(f"{float(x):.9g}")


def a19_from_a44(B, a44, x0=None):
    """Bounded log-area least squares: B @ a19 closest to a44."""
    from scipy.optimize import least_squares

    lo, hi = np.log(A19_FLOOR), np.log(A44_CLIP_HI)

    def resid(log_a19):
        pred = np.clip(B @ np.exp(log_a19), A44_CLIP_LO, A44_CLIP_HI)
        return np.log(pred) - np.log(a44)

    if x0 is None:
        x0 = np.linalg.lstsq(B, a44, rcond=None)[0]
    x0 = np.log(np.clip(x0, A19_FLOOR * 1.0001, A44_CLIP_HI * 0.9999))
    sol = least_squares(resid, x0, bounds=(lo, hi),
                        xtol=1e-13, ftol=1e-13, max_nfev=400)
    return np.exp(sol.x), sol


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sex", choices=("male", "female"), default="male")
    ap.add_argument("--tract-len", type=float, default=None)
    ap.add_argument("--level", type=int, default=3,
                    help="ladder level to project (default L3)")
    ap.add_argument("--ladder", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    sex = args.sex
    tract_len = float(args.tract_len or SEX_LEN[sex])
    ladder_path = Path(args.ladder) if args.ladder else LADDERS[sex]
    out_path = Path(args.out) if args.out else OUTS[sex]
    if not ladder_path.exists():
        raise SystemExit(f"no ladder file: {ladder_path} "
                         f"(run analyze_vowel_prior_retarget.py --sex {sex})")

    import analyze_vowel_prior_retarget as P     # chunked solver wrap
    from dss_kan.model import GeometryAdapter

    B = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)
    ladder = json.loads(ladder_path.read_text(encoding="utf-8"))
    rows = {r["vowel"]: r for r in ladder["rows"] if r["level"] == args.level}
    missing = [v for v in VOWELS if v not in rows]
    if missing:
        raise SystemExit(f"ladder has no L{args.level} row for {missing}")

    t0 = time.time()
    out_rows, proposals = [], {}
    for v in VOWELS:
        row = rows[v]
        a44_target = np.asarray(row["m2"], dtype=float)
        a19, sol = a19_from_a44(B, a44_target)
        a44 = np.clip(B @ a19, A44_CLIP_LO, A44_CLIP_HI)
        e = np.log(a44) - np.log(a44_target)
        f = P.resonances(a44, N_FINE, tract_len=tract_len)
        target = row["target_hz"]
        fit_hz = row["achieved_hz"]

        def delta(a, b):
            return [None if (x is None or y is None or y != y)
                    else round(float(x - y), 1) for x, y in zip(a, b)]

        d_target = delta(f, target)
        d_fit = delta(f, fit_hz)
        rel_target = max(abs(x) / y for x, y in zip(d_target, target)
                         if x is not None and y is not None and y == y)
        out_rows.append({
            "vowel": v,
            "tract_len_m": tract_len,
            "a19_m2": [_r3_m2(x) for x in a19],
            "a19_cm2_readable": [round(float(x) * 1e4, 4) for x in a19],
            "a44_m2": [_r3_m2(x) for x in a44],
            "projection_log_rms": round(float(np.sqrt(np.mean(e ** 2))), 4),
            "projection_log_max_abs": round(float(np.max(np.abs(e))), 4),
            "projection_worst_ratio": round(float(np.exp(np.max(np.abs(e)))),
                                            3),
            "projected_formants_hz": f,
            "target_hz": target,
            "ladder_formants_hz": fit_hz,
            "delta_projected_vs_target_hz": d_target,
            "delta_projected_vs_ladder_hz": d_fit,
            "max_abs_delta_vs_target_hz": round(max(abs(x) for x in d_target
                                                    if x is not None), 1),
            "max_rel_delta_vs_target": round(float(rel_target), 5),
            "within_1pct_of_target": bool(rel_target <= TOL_REL),
            "source_fit_stop": row.get("fit_stop"),
            "a19_at_floor": int(np.sum(a19 <= A19_FLOOR * 1.0001)),
            "a19_at_ceil": int(np.sum(a19 >= A44_CLIP_HI * 0.9999)),
            "optimizer": {"nfev": int(sol.nfev), "status": int(sol.status)},
        })
        proposals[v] = {
            "a19_m2": [_r3_m2(x) for x in a19],
            "a44_m2": [_r3_m2(x) for x in a44],
            "carrier_check": "a44_m2 == clip(GeometryAdapter.B @ a19_m2, "
                             "5e-6, 2e-3)",
        }
        print(f"  /{v}/  max|d| vs target {out_rows[-1]['max_abs_delta_vs_target_hz']:5.1f} Hz  "
              f"proj worst ratio {out_rows[-1]['projection_worst_ratio']:.3f}  "
              f"F {[None if x is None else round(x) for x in f]}")

    payload = {
        "schema": "analyze/l3-a19-representability/1",
        "experiment": f"Fit the best bounded 19-node canonical vector to the "
                      f"L{args.level} {sex} 44-segment tract of each vowel and "
                      f"measure the formant residual of the projected profile "
                      f"at {tract_len} m.",
        "authority": "Diagnostic evidence only. Not an adoption, not a gate, "
                     "not a listening result.",
        "sex": sex,
        "tract_len_m": tract_len,
        "ladder": ladder_path.name,
        "level": args.level,
        "geometry_contract": "D6/D7 19-node B-spline -> GeometryAdapter -> 44seg",
        "carrier_formula": "a44 = clip(B @ a19, 5e-6, 2e-3) "
                           "(verify_g1c Amendment-1)",
        "units_note": "The canonical fields are NAMED a19_cm2/a44_cm2 but STORE "
                      "m^2 (verify_dA9a A2-MISNOMER). This file names its own "
                      "fields *_m2 explicitly; a19_cm2_readable is cm^2 for "
                      "humans only.",
        "bounds_m2": {"a19_floor": A19_FLOOR, "a44_clip": [A44_CLIP_LO,
                                                          A44_CLIP_HI]},
        "summary": {
            "all_within_1pct_of_target": all(r["within_1pct_of_target"]
                                             for r in out_rows),
            "max_abs_delta_vs_target_hz": max(
                r["max_abs_delta_vs_target_hz"] for r in out_rows),
            "max_projection_worst_ratio": max(
                r["projection_worst_ratio"] for r in out_rows),
            "n_at_floor": sum(r["a19_at_floor"] for r in out_rows),
            "n_at_ceil": sum(r["a19_at_ceil"] for r in out_rows),
            "source_fit_stop": {r["vowel"]: r["source_fit_stop"]
                                for r in out_rows},
            "runtime_s": round(time.time() - t0, 1),
        },
        "proposal_a19_m2": proposals,
        "rows": out_rows,
        "notes": [
            "The bounded fit is in log area, the solver's coordinate, so the "
            "reported ratio is the multiplicative error of the projected tract.",
            "Projected formants are measured on the 44-segment clip(B @ a19), "
            "not on a19 directly: that is exactly what the runtime plays.",
            "A within-1%-of-target result means the frozen 19-node contract "
            "can carry the adopted profile; it does NOT mean the profile is "
            "adopted.",
            "Anchors stay n=2 per sex (audit R-D); Hz agreement is not "
            "precision evidence about the speakers.",
        ],
    }
    Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"\nwrote {out_path}")
    print(f"all within 1%: {payload['summary']['all_within_1pct_of_target']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
