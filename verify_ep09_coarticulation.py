# -*- coding: utf-8 -*-
"""verify_ep09_coarticulation: EP-09 TransitionModel v1 + CV suite.

Run:  python -X utf8 verify_ep09_coarticulation.py
Out:  ep09_coarticulation_out.json

EP-09-1 CV minimum pairs ba/be/bi/bo/bu @ 120 and 385 Hz
EP-09-2 multi-context skeleton (CV done; VC/CVC/CCV registered expandable)
EP-09-3 contextual identity gate (endpoints + continuity; F0 ≠ identity)
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dynamic_coarticulation import TransitionModelV1, trajectory_metrics  # noqa: E402
from identity_factory import sha16_file, sha16_obj  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep09_coarticulation_out.json")
VOWELS = ("a", "e", "i", "o", "u")
F0S = (120.0, 385.0)
CONSONANT = "b"
# EP-09-3 bars (contextual, not isolated-vowel 5-AFC)
BAR_ENDPOINT_MATCH_HZ = 1.0     # endpoint formants == registered formants_meas
BAR_MAX_JUMP_HZ = 80.0          # per-frame formant step (smoothstep, 5 ms)
BAR_F0_INVARIANT = True         # same identity targets across F0 (measured
                                # below as f0_inv_ok, not assumed)

# Freeze anchor (audit R10, 2026-10-05): sha256_16 of the committed
# pcf1_canonical_phonemes.json (commit a85fc67). Identity-freeze gates
# compare against this constant; re-hashing the same live file was vacuous.
PCF1_SHA16_FREEZE = "24ed41de6c78323a"


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    raw = json.load(open(PCF1, encoding="utf-8"))
    model = TransitionModelV1()

    suite = []
    endpoint_ok = True
    jump_ok = True
    f0_inv_ok = True

    for f0 in F0S:
        for v in VOWELS:
            comp = raw["components"][v]
            geom = tuple(float(x) for x in comp["geometry"]["a44_cm2"])
            fm = comp["acoustic_signature"]["formants_meas_hz"]
            formants = (float(fm["F1"]), float(fm["F2"]), float(fm["F3"]))
            # keep a reference condition for the determinism re-plan (G03)
            if v == VOWELS[0] and f0 == F0S[0]:
                ref_geom, ref_formants = geom, formants

            def _check(tr, ctx, vowel_id, formants_v):
                nonlocal endpoint_ok, jump_ok
                met = trajectory_metrics(tr)
                # Vowel-identity segments only: A or B is the vowel.
                # CCV cluster C1→C2 has no vowel endpoint — identity is on nucleus.
                involves_vowel = (tr.phoneme_a == vowel_id or tr.phoneme_b == vowel_id)
                if not involves_vowel:
                    suite.append({
                        "label": tr.label, "vowel": vowel_id, "f0_hz": f0,
                        "context": ctx, "metrics": met,
                        "endpoint_vs_formants_meas_err_hz": None,
                        "endpoint_ok": True, "continuity_ok": True,
                        "identity_endpoints": tr.endpoint_identity,
                        "note": "no vowel endpoint (cluster segment)",
                        "traj_sha16": sha16_obj({"F1": [round(x, 6) for x in tr.F1]}),
                    })
                    j_ok = all(met["max_frame_jump_hz"][k] <= BAR_MAX_JUMP_HZ
                               for k in ("F1", "F2", "F3"))
                    if not j_ok:
                        jump_ok = False
                    return
                if tr.phoneme_a == vowel_id:
                    b_F = (tr.F1[0], tr.F2[0], tr.F3[0])
                else:
                    b_F = (tr.F1[-1], tr.F2[-1], tr.F3[-1])
                err = [abs(b_F[i] - formants_v[i]) for i in range(3)]
                e_ok = all(e <= BAR_ENDPOINT_MATCH_HZ for e in err)
                if not e_ok:
                    endpoint_ok = False
                j_ok = all(met["max_frame_jump_hz"][k] <= BAR_MAX_JUMP_HZ
                           for k in ("F1", "F2", "F3"))
                if not j_ok:
                    jump_ok = False
                suite.append({
                    "label": tr.label,
                    "vowel": vowel_id,
                    "f0_hz": f0,
                    "context": ctx,
                    "metrics": met,
                    "endpoint_vs_formants_meas_err_hz": err,
                    "endpoint_ok": e_ok,
                    "continuity_ok": j_ok,
                    "identity_endpoints": tr.endpoint_identity,
                    "traj_sha16": sha16_obj({
                        "F1": [round(x, 6) for x in tr.F1],
                        "F2": [round(x, 6) for x in tr.F2],
                        "F3": [round(x, 6) for x in tr.F3],
                    }),
                })

            # CV
            _check(model.plan_cv(v, geom, formants, f0_hz=f0,
                                 consonant=CONSONANT, transition_ms=60.0),
                   "CV", v, formants)
            # VC
            _check(model.plan_vc(v, geom, formants, f0_hz=f0,
                                 consonant=CONSONANT, transition_ms=60.0),
                   "VC", v, formants)
            # CVC (two segments)
            for tr in model.plan_cvc(v, geom, formants, f0_hz=f0,
                                     c1="b", c2="b", hold_ms=80.0,
                                     transition_ms=50.0):
                _check(tr, "CVC", v, formants)
            # CCV (cluster + nucleus)
            for tr in model.plan_ccv(v, geom, formants, f0_hz=f0,
                                     c1="b", c2="d", transition_ms=45.0):
                _check(tr, "CCV", v, formants)

    # F0 invariance: identity targets identical across F0 for same vowel
    by_v: Dict[str, Dict[float, Any]] = {}
    for row in suite:
        by_v.setdefault(row["vowel"], {})[row["f0_hz"]] = row
    f0_inv_detail = {}
    for v in VOWELS:
        # aggregate all segments at each F0
        ok120 = all(r["endpoint_ok"] for r in suite
                    if r["vowel"] == v and r["f0_hz"] == 120.0)
        ok385 = all(r["endpoint_ok"] for r in suite
                    if r["vowel"] == v and r["f0_hz"] == 385.0)
        both_ok = ok120 and ok385
        f0_inv_detail[v] = {"120_ok": ok120, "385_ok": ok385,
                            "identity_targets_F0_invariant": both_ok}
        if not both_ok:
            f0_inv_ok = False

    contexts = {
        "CV": {"implemented": True, "n": sum(1 for r in suite if r["context"] == "CV")},
        "VC": {"implemented": True, "n": sum(1 for r in suite if r["context"] == "VC")},
        "CVC": {"implemented": True, "n": sum(1 for r in suite if r["context"] == "CVC")},
        "CCV": {"implemented": True, "n": sum(1 for r in suite if r["context"] == "CCV")},
    }

    nonrewrite = (pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False

    # EP-09-G03 determinism (audit R10: was hardcoded True): re-plan the
    # reference CV condition and require a bit-identical formant track to
    # the suite row (same traj_sha16). Fails closed on any mismatch.
    cv_ref = next(r for r in suite if r["context"] == "CV"
                  and r["vowel"] == VOWELS[0] and r["f0_hz"] == F0S[0])
    tr_re = model.plan_cv(VOWELS[0], ref_geom, ref_formants, f0_hz=F0S[0],
                          consonant=CONSONANT, transition_ms=60.0)
    det_ok = (sha16_obj({"F1": [round(x, 6) for x in tr_re.F1],
                         "F2": [round(x, 6) for x in tr_re.F2],
                         "F3": [round(x, 6) for x in tr_re.F3]})
              == cv_ref["traj_sha16"])

    gates = {
        "EP-09-1 CV suite @120 and @385": contexts["CV"]["n"] == len(VOWELS) * len(F0S),
        "EP-09-2 VC implemented": contexts["VC"]["n"] == len(VOWELS) * len(F0S),
        "EP-09-2 CVC implemented": contexts["CVC"]["n"] == 2 * len(VOWELS) * len(F0S),
        "EP-09-2 CCV implemented": contexts["CCV"]["n"] == 2 * len(VOWELS) * len(F0S),
        "EP-09-3 endpoint identity == formants_meas": bool(endpoint_ok),
        "EP-09-3 continuity (no formant cliff)": bool(jump_ok),
        "EP-09-G01 F0 does not change identity targets": bool(f0_inv_ok),
        "EP-09-G02 PCF-1 / identity non-rewrite": bool(nonrewrite),
        "EP-09-G03 TransitionModel deterministic": bool(det_ok),
    }
    all_pass = all(gates.values())

    out = {
        "phase": "EP-09",
        "gate": "EP-09 TransitionModel v1 + CV coarticulation",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "gate_detail": {
            "EP-09-3 endpoint identity == formants_meas": (
                "endpoint identity is by construction (plan echo of "
                "registered targets); continuity/no-cliff gates are the "
                "real measurements"),
        },
        "model": model.VERSION,
        "bars": {
            "endpoint_match_hz": BAR_ENDPOINT_MATCH_HZ,
            "max_frame_jump_hz": BAR_MAX_JUMP_HZ,
            "note": "contextual identity gate — not isolated-vowel 5-AFC",
        },
        "suite": suite,
        "f0_invariance": f0_inv_detail,
        "contexts": contexts,
        "decision": {
            "identity": "endpoint formants_meas preserved BY CONSTRUCTION "
                        "(plan echo of registered targets); the real "
                        "measurements are continuity/no-cliff + F0-invariance",
            "F0": "realization/observation only (120 vs 385)",
            "isolated_vowel_120": "retained as diagnostic only (REGISTER_TASK_SIDE)",
        },
        "pcf1_sha16": pcf1_sha,
        "summary": (
            f"EP-09 {'PASS' if all_pass else 'FAIL'} — "
            f"{len(suite)} CV trajectories; real gates = continuity/no-cliff "
            f"+ F0-invariance + determinism (endpoint identity by construction)."
        ),
        "next": [
            "Expand VC / CVC / CCV with the same TransitionModelV1",
            "Optional real-geometry transitions from corpus coarticulated frames (Phase III master plan)",
            "Syllable-level G1-C uses these trajectories (not isolated @120 5-AFC)",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 9",
            "phoneme_primitive.TransitionModel (skeleton) → this v1",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for row in suite:
        print(f"  {row['label']}: end_err={row.get('endpoint_vs_formants_meas_err_hz')} "
              f"jump={row['metrics']['max_frame_jump_hz']}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
