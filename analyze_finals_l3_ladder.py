# -*- coding: utf-8 -*-
"""analyze_finals_l3_ladder: the eight un-adopted compound finals at 0.145 m.

Why
---
D-YUE-03 (DECISION_LOG 2026-12-12 (f)) adopted the female L3 carriers for
a/e/i/o/u at the 0.145 m identity length. The eight remaining finals
`ei ai ui aau eoi ou au iu` were NOT re-fit: they keep their zh geo-lib
profiles, which `build_certified_realization_set_ext1.py` selected at
0.175 m, and the sentence path renders them 17% shorter (formants ~+21%
sharp). The adoption recorded this as a true gap and named the next step:
"the same L3 ladder and audition for these finals".

This script runs that ladder at 0.145 m and checks 19-node representability.
It is EVIDENCE ONLY: no pcf1 file, no carrier, no renderer and no golden is
changed. Adoption remains a separate owner listening decision (the audition
package is built by `audition_finals_l3_female.py`).

Method (deliberately the same protocol as `analyze_vowel_prior_retarget.py`)
-------------------------------------------------------------------------
* Authority / target: `pcf1_canonical_phonemes.json` component
  `acoustic_signature.formants_meas_hz` for each final (authority
  `certified_realization_set.json#extension_wave_1`, the jui 1984 sung-corpus
  median measured formants). All three formants are present -> mask = T,T,T.
* Start a0: the shipped static profile `render_sentence_runtime.a44_of(f)`
  (m^2 despite the misnamed field; A2-MISNOMER). It is the certified 0.175 m
  geometry carried into PCF-1; refitting its AREAS at 0.145 m is exactly the
  gap being measured (areas and length travel together at render time).
* Reuse: the ladder core is imported, not copied. Module globals
  `TRACT_LEN`, `SITE` and `VOWELS` are set on the imported module so
  `fit_level` / `row_for` / `project` see the finals and 0.145 m. The frozen
  solver and the existing evidence scripts are untouched.
* Compound-final caveat (report, do not hide): these are diphthongs/
  triphthongs; their certified target is the LPC nucleus median of a token,
  and the shipped profile is already a single static steady state for the
  whole final. We keep that static-nucleus approximation and do NOT assert a
  single oral place band for a moving constriction: `SITE[f] = ()` for all
  eight finals. Consequently L2, L3 and L4 differ only by the frozen-glottis
  variant (L4) and their L2/L3 solutions are structurally the same prior set.
  That is reported per row; it is not a defect in the ladder.

Run:  python -X utf8 analyze_finals_l3_ladder.py
Out:  analyze_finals_l3_ladder_out.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

FINALS = ("ei", "ai", "ui", "aau", "eoi", "ou", "au", "iu")
TRACT_LEN = 0.145
PCF1 = ROOT / "pcf1_canonical_phonemes.json"
OUT_DEFAULT = ROOT / "analyze_finals_l3_ladder_out.json"
LEVELS = (0, 1, 2, 3, 4)


def load_targets():
    """Certified measured formants per final (authority in the component)."""
    pkg = json.loads(PCF1.read_text(encoding="utf-8"))
    out, auth = {}, {}
    for f in FINALS:
        comp = pkg["components"][f]
        sig = comp["acoustic_signature"]
        fm = sig["formants_meas_hz"]
        out[f] = (float(fm["F1"]), float(fm["F2"]), float(fm["F3"]))
        auth[f] = comp.get("identity_source", {}).get("authority")
    return out, auth


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT_DEFAULT)
    args = ap.parse_args()

    import analyze_vowel_prior_retarget as P
    import render_sentence_runtime as R
    from dss_kan.model import GeometryAdapter
    from analyze_l3_a19_representability import (a19_from_a44, A19_FLOOR,
                                                 A44_CLIP_LO, A44_CLIP_HI,
                                                 N_FINE as REP_N_FINE)

    t0 = time.time()

    # ---- point the reusable ladder at the finals / identity length ---------
    P.TRACT_LEN = TRACT_LEN
    P.VOWELS = FINALS
    P.SITE = dict(P.SITE)
    for f in FINALS:
        P.SITE[f] = ()          # compound final: no single place band asserted

    # A compound final's refit can lose a formant peak (the fine-grid resonance
    # picker returns None). The shared solver's rel_error does not guard None;
    # do NOT edit that frozen file - patch a None-safe version onto the
    # imported module so fit_level/row_for treat a lost peak as a large error.
    # A row whose every candidate loses a peak is still reported (achieved_hz
    # None, rel_err_max large) - that is first-class evidence, not a crash.
    def _safe_rel_error(formants, target, mask):
        vals = []
        for k in range(3):
            if not mask[k]:
                continue
            if formants[k] is None or formants[k] != formants[k]:
                vals.append(1e3)
            else:
                vals.append(abs(formants[k] - target[k]) / abs(target[k]))
        return max(vals) if vals else 0.0

    P.rel_error = _safe_rel_error

    targets, authority = load_targets()

    # shipped certified static profiles (cache cleared so a44_of reads PCF-1)
    R._a44_cache.clear()
    a0 = {f: np.asarray(R.a44_of(f), dtype=float).copy() for f in FINALS}

    rows = []
    prev = {f: a0[f].copy() for f in FINALS}
    for level in LEVELS:
        for f in FINALS:
            tgt = targets[f]
            mask = [x == x for x in tgt]
            gm = float(np.exp(np.mean(np.log(a0[f]))))
            if level == 0:
                starts = (("certified", a0[f]), ("flat", np.full(P.N_SEG, gm)))
            else:
                starts = (("certified", a0[f]), (f"L{level - 1}", prev[f]))
            t = time.time()
            areas, hist, lam, start_name, attempts, info = P.fit_level(
                a0[f], starts, tgt, mask, level, f)
            row = P.row_for(f, level, areas, a0[f], tgt, mask, lam,
                            start_name, attempts, hist, info)
            row["source"] = (f"L0 refit here at {TRACT_LEN} m (converged "
                             "protocol)"
                             if level == 0 else
                             f"ladder L{level} refit at {TRACT_LEN} m")
            row["authority"] = authority[f]
            row["is_compound_final"] = True
            row["place_site_asserted"] = False
            row["runtime_s"] = round(time.time() - t, 1)
            rows.append(row)
        # warm start for the next level = this level's best areas
        for f in FINALS:
            r = next(x for x in rows
                     if x["vowel"] == f and x["level"] == level)
            prev[f] = np.asarray(r["m2"], dtype=float)

    # ---- 19-node representability of the L3 (plausible) proposal -----------
    B = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)
    l3 = {r["vowel"]: r for r in rows if r["level"] == 3}
    rep = []
    for f in FINALS:
        target44 = np.asarray(l3[f]["m2"], dtype=float)
        a19, sol = a19_from_a44(B, target44)
        a44 = np.clip(B @ a19, A44_CLIP_LO, A44_CLIP_HI)
        e = np.log(a44) - np.log(target44)
        fp = P.resonances(a44, REP_N_FINE, tract_len=TRACT_LEN)
        tgt = l3[f]["target_hz"]

        def delta(a, b):
            return [None if (x is None or y is None or y != y)
                    else round(float(x - y), 1) for x, y in zip(a, b)]

        d = delta(fp, tgt)
        rel = max(abs(x) / y for x, y in zip(d, tgt)
                  if x is not None and y is not None and y == y)
        rep.append({
            "final": f,
            "tract_len_m": TRACT_LEN,
            "a19_m2": [float(f"{float(x):.9g}") for x in a19],
            "a44_m2": [float(f"{float(x):.9g}") for x in a44],
            "projection_log_rms": round(float(np.sqrt(np.mean(e ** 2))), 4),
            "projection_log_max_abs": round(float(np.max(np.abs(e))), 4),
            "projection_worst_ratio": round(float(np.exp(np.max(np.abs(e)))), 3),
            "projected_formants_hz": fp,
            "target_hz": tgt,
            "ladder_formants_hz": l3[f]["achieved_hz"],
            "delta_projected_vs_target_hz": d,
            "max_abs_delta_vs_target_hz": round(
                max(abs(x) for x in d if x is not None), 1),
            "max_rel_delta_vs_target": round(float(rel), 5),
            "within_1pct_of_target": bool(rel <= 0.01),
            "a19_at_floor": int(np.sum(a19 <= A19_FLOOR * 1.0001)),
            "a19_at_ceil": int(np.sum(a19 >= A44_CLIP_HI * 0.9999)),
            "optimizer": {"nfev": int(sol.nfev), "status": int(sol.status)},
            "carrier_check": "a44_m2 == clip(GeometryAdapter.B @ a19_m2, "
                             "5e-6, 2e-3)",
        })

    payload = {
        "schema": "analyze/finals-l3-ladder/1",
        "experiment": (f"Fit the eight un-adopted yue compound finals at the "
                       f"{TRACT_LEN} m identity length under the ordered "
                       f"anatomical prior ladder, and check 19-node "
                       f"representability of the plausible L3 solution."),
        "authority": ("pcf1_canonical_phonemes.json "
                      "components[*].acoustic_signature.formants_meas_hz "
                      "(certified_realization_set.json#extension_wave_1)"),
        "tract_len_m": TRACT_LEN,
        "finals": list(FINALS),
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_s": round(time.time() - t0, 1),
        "evidence_only": True,
        "not_adopted": True,
        "notes": [
            "Static-nucleus approximation: each compound final is fit as one "
            "44-segment steady state to its certified LPC nucleus median "
            "formants - the same approximation the shipped zh profile already "
            "makes. No dynamic diphthong trajectory is claimed.",
            "SITE[f] = () for all eight finals: a moving constriction has no "
            "single defensible place band, so L2 and L3 use the same prior "
            "set; only L4 additionally freezes the glottis. Rows report this.",
            "Targets are measured formants, not registry anchors: the yue "
            "identity registry has no entries for these compound finals.",
            "This is evidence only. No pcf1 file, carrier, renderer default "
            "or golden is changed; adoption needs an owner listening ACCEPT "
            "and a separate decision record.",
        ],
        "rows": rows,
        "l3_representability": rep,
    }
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"FINALS LADDER PASS -> {args.out}")
    for r in rep:
        print(f"  /{r['final']:4s}/ L3 max|d| {r['max_abs_delta_vs_target_hz']:6.1f} Hz "
              f"proj ratio {r['projection_worst_ratio']:.3f} "
              f"F {[None if x is None else round(x) for x in r['projected_formants_hz']]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
