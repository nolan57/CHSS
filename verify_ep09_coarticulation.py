# -*- coding: utf-8 -*-
"""verify_ep09_coarticulation: EP-09 TransitionModel v2 + CV suite.

Run:  python -X utf8 verify_ep09_coarticulation.py
Out:  ep09_coarticulation_out.json

EP-09-1 CV minimum pairs ba/be/bi/bo/bu @ 120 and 385 Hz
EP-09-2 multi-context skeleton (CV/VC/CVC/CCV)
EP-09-3 contextual identity gate (endpoints + continuity; F0 ≠ identity)

v2 (2026-10-05, DR docs/design/
DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md — SS12 finding
"formant path is a cosmetic linear blend not derived from geometry"):
the endpoint-identity gate is now a REAL measurement — vowel-side endpoint
formants are solver-derived from the planned geometry through the runtime KL
waveguide instrument (same family/settings/grid as the EP-11 H_wg_live
observation stage), and d_id vs the registered formants_meas is gated at 0.8.
The "by construction (plan echo)" caveat is gone. Closure frames with no
detectable formants are null and excluded from the no-cliff gate; the detected
coverage fraction is recorded (informational).
"""
from __future__ import annotations

import json
import os
import sys
import time
from typing import Any, Dict

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dynamic_coarticulation import TransitionModel, trajectory_metrics  # noqa: E402
from identity_factory import sha16_file, sha16_obj  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep09_coarticulation_out.json")
VOWELS = ("a", "e", "i", "o", "u")
F0S = (120.0, 385.0)
CONSONANT = "b"
# EP-09-3 bars (contextual, not isolated-vowel 5-AFC)
BAR_ENDPOINT_D_ID = 0.8         # v2-ENDPOINT (DR 2026-10-05): solver-derived
                                # vowel endpoint vs registered formants_meas —
                                # same bar as the EP-11 observation stages
BAR_MAX_JUMP_HZ = 80.0          # per-frame formant step over DETECTED
                                # consecutive frames (value unchanged from v1)
D_ID_SCALES = (200.0, 300.0, 400.0)  # EP-11 identity-distance scales
BAR_F0_INVARIANT = True         # same identity targets across F0 (measured
                                # below as f0_inv_ok, not assumed)

# Freeze anchor (audit R10, 2026-10-05): sha256_16 of the committed
# pcf1_canonical_phonemes.json (commit a85fc67). Identity-freeze gates
# compare against this constant; re-hashing the same live file was vacuous.
# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): geometry carrier updated to the
# CertifiedRealizationSet selected members; prior freeze anchor was
# "24ed41de6c78323a" (commit a85fc67 era) — kept here for traceability.
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"


def _continuity_ok(met: Dict[str, Any]) -> bool:
    """No formant cliff over DETECTED consecutive frames (null frames excluded).

    A formant with no detected consecutive pair is vacuously excluded (its
    null frames are recorded via formant_coverage).
    """
    jumps = met["max_frame_jump_hz"]
    return all(v is None or v <= BAR_MAX_JUMP_HZ for v in jumps.values())


def main() -> int:
    t0 = time.perf_counter()
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    raw = json.load(open(PCF1, encoding="utf-8"))
    model = TransitionModel()  # v2 geometry-derived (default)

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
                    j_ok = _continuity_ok(met)
                    if not j_ok:
                        jump_ok = False
                    suite.append({
                        "label": tr.label, "vowel": vowel_id, "f0_hz": f0,
                        "context": ctx, "metrics": met,
                        "endpoint_vs_formants_meas_err_hz": None,
                        "endpoint_d_id_vs_formants_meas": None,
                        "endpoint_ok": True, "continuity_ok": j_ok,
                        "identity_endpoints": tr.endpoint_identity,
                        "note": "no vowel endpoint (cluster segment)",
                        "traj_sha16": sha16_obj({"F1": [round(x, 6) for x in tr.F1]}),
                    })
                    return
                side = "A" if tr.phoneme_a == vowel_id else "B"
                meas = tr.endpoint_identity[side]["endpoint_measured"]
                if meas is None:
                    # vowel-side endpoint formants not detected → fail-closed
                    err, d = None, None
                    e_ok = False
                else:
                    err = [abs(meas[i] - formants_v[i]) for i in range(3)]
                    d = float(d_id(list(formants_v), list(meas), D_ID_SCALES))
                    e_ok = d <= BAR_ENDPOINT_D_ID
                if not e_ok:
                    endpoint_ok = False
                j_ok = _continuity_ok(met)
                if not j_ok:
                    jump_ok = False
                suite.append({
                    "label": tr.label,
                    "vowel": vowel_id,
                    "f0_hz": f0,
                    "context": ctx,
                    "metrics": met,
                    "endpoint_vs_formants_meas_err_hz": err,
                    "endpoint_d_id_vs_formants_meas": d,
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
    f0_inv_detail = {}
    for v in VOWELS:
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

    # EP-09-G03 determinism (audit R10): re-plan the reference CV condition and
    # require a bit-identical formant track to the suite row (same traj_sha16).
    cv_ref = next(r for r in suite if r["context"] == "CV"
                  and r["vowel"] == VOWELS[0] and r["f0_hz"] == F0S[0])
    tr_re = model.plan_cv(VOWELS[0], ref_geom, ref_formants, f0_hz=F0S[0],
                          consonant=CONSONANT, transition_ms=60.0)
    det_ok = (sha16_obj({"F1": [round(x, 6) for x in tr_re.F1],
                         "F2": [round(x, 6) for x in tr_re.F2],
                         "F3": [round(x, 6) for x in tr_re.F3]})
              == cv_ref["traj_sha16"])

    runtime_s = time.perf_counter() - t0

    gates = {
        "EP-09-1 CV suite @120 and @385": contexts["CV"]["n"] == len(VOWELS) * len(F0S),
        "EP-09-2 VC implemented": contexts["VC"]["n"] == len(VOWELS) * len(F0S),
        "EP-09-2 CVC implemented": contexts["CVC"]["n"] == 2 * len(VOWELS) * len(F0S),
        "EP-09-2 CCV implemented": contexts["CCV"]["n"] == 2 * len(VOWELS) * len(F0S),
        "EP-09-3 v2-ENDPOINT solver-derived vowel endpoint d_id <= 0.8": bool(endpoint_ok),
        "EP-09-3 continuity (no formant cliff over detected frames)": bool(jump_ok),
        "EP-09-G01 F0 does not change identity targets": bool(f0_inv_ok),
        "EP-09-G02 PCF-1 / identity non-rewrite": bool(nonrewrite),
        "EP-09-G03 TransitionModel deterministic": bool(det_ok),
    }
    all_pass = all(gates.values())

    # coverage of detectable formant frames (informational, closure frames
    # excluded from the continuity gate)
    coverages = [r["metrics"]["formant_coverage"] for r in suite]
    d_ids = [r["endpoint_d_id_vs_formants_meas"] for r in suite
             if r.get("endpoint_d_id_vs_formants_meas") is not None]
    worst_d = max(d_ids) if d_ids else None

    out = {
        "phase": "EP-09",
        "gate": "EP-09 TransitionModel v2 (geometry-derived) + CV coarticulation",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "gate_detail": {
            "EP-09-3 v2-ENDPOINT": (
                "REAL measurement (v2, DR 2026-10-05): vowel-side endpoint "
                "formants are solver-derived from the planned geometry via the "
                "runtime KL waveguide instrument (same family/settings/grid as "
                "the EP-11 H_wg_live observation stage); d_id vs the registered "
                "formants_meas is gated at 0.8. Registered formants_meas stay "
                "the declared identity (PCF-1); geometry does not redefine it."),
            "EP-09-3 continuity": (
                "max per-frame jump over DETECTED consecutive frames <= 80 Hz; "
                "closure frames with no detectable formants are null and "
                "excluded (coverage fraction recorded, informational)."),
        },
        "model": model.VERSION,
        "bars": {
            "endpoint_d_id_max": BAR_ENDPOINT_D_ID,
            "d_id_scales_hz": list(D_ID_SCALES),
            "max_frame_jump_hz": BAR_MAX_JUMP_HZ,
            "note": "contextual identity gate — not isolated-vowel 5-AFC",
        },
        "solver": {
            "instrument": ("TractWaveguide impulse (8192 samples, float64) → rfft "
                           "→ 80–8000 Hz / 10 Hz grid → envelope-maxima picker n=3 "
                           "(EP-11 H_wg_live family); tract.waveguide is runtime "
                           "EXECUTE-side physics (EP-12-allowed import)"),
            "unique_frames_evaluated": model._solver.n_frames_evaluated,
            "cache_hits": model._solver.n_cache_hits,
            "runtime_s": round(runtime_s, 2),
        },
        "coverage": {
            "min": min(coverages) if coverages else None,
            "mean": (sum(coverages) / len(coverages)) if coverages else None,
            "n_trajectories_below_1": sum(1 for c in coverages if c < 1.0),
            "note": ("informational: closure frames with no detectable formants "
                     "are excluded from the continuity gate"),
        },
        "suite": suite,
        "f0_invariance": f0_inv_detail,
        "contexts": contexts,
        "decision": {
            "identity": ("v2: endpoint formants are solver-derived from the "
                         "planned geometry (EXECUTE-side realization planning, "
                         "NOT identity inference); registered formants_meas stay "
                         "the declared identity (PCF-1) and d_id vs registered "
                         "is measured + gated (v2-ENDPOINT, 0.8)"),
            "F0": "realization/observation only (120 vs 385)",
            "isolated_vowel_120": "retained as diagnostic only (REGISTER_TASK_SIDE)",
        },
        "pcf1_sha16": pcf1_sha,
        "summary": (
            f"EP-09 {'PASS' if all_pass else 'FAIL'} — "
            f"{len(suite)} trajectories, model {model.VERSION}; worst vowel "
            f"endpoint d_id={worst_d} (bar 0.8); formant coverage "
            f"min={min(coverages) if coverages else None}; real gates = "
            f"endpoint d_id + continuity/no-cliff + F0-invariance + determinism."
        ),
        "next": [
            "Expand VC / CVC / CCV with the same TransitionModel v2",
            "Optional real-geometry transitions from corpus coarticulated frames (Phase III master plan)",
            "Syllable-level G1-C uses these trajectories (not isolated @120 5-AFC)",
        ],
        "refs": [
            "docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md",
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 9",
            "SS12 audit finding: formant path was a cosmetic linear blend (v1)",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for row in suite:
        print(f"  {row['label']}: d_id={row.get('endpoint_d_id_vs_formants_meas')} "
              f"cov={row['metrics']['formant_coverage']:.2f} "
              f"jump={row['metrics']['max_frame_jump_hz']}")
    print(f"solver: {out['solver']['unique_frames_evaluated']} unique frames, "
          f"{out['solver']['runtime_s']}s")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
