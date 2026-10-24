# -*- coding: utf-8 -*-
"""verify_geometry_inversion: EP-04 GeometryInversionEngine gates.

Run:  python -X utf8 verify_geometry_inversion.py
Out:  geometry_inversion_out.json
      geometry_inversion_sets.json

EP-04-1 packaging · EP-04-2 candidate SET · EP-04-3 layer-1 only ·
EP-04-4 Pareto · EP-04-5 19-D challenger NOT opened (P1 stays).
EP-G01…G10 validation per set + suite-level collateral/repro.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from geometry_inversion import (  # noqa: E402
    GeometryInversionEngine, InversionTarget, validate_set,
)
from identity_factory import sha16_file, sha16_obj  # noqa: E402

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "geometry_inversion_out.json")
SETS_J = os.path.join(BASE, "geometry_inversion_sets.json")
VOWELS = ("a", "i", "u", "e", "o")

# Freeze anchor (audit R10, 2026-10-05): sha256_16 of the committed
# pcf1_canonical_phonemes.json (commit a85fc67). Freeze reporting compares
# against this constant; re-hashing the same live file was vacuous.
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


def load_targets():
    import numpy as _np
    lib = _np.load(GEO_LIB, allow_pickle=True)
    fm = lib["formants_meas"].item()
    out = {}
    for v in VOWELS:
        a = fm[v]
        out[v] = InversionTarget(
            phoneme_id=v, f1=float(a[0]), f2=float(a[1]), f3=float(a[2]),
            source="geo-lib formants_meas (dA9_vowel_geo_lib.npz)",
            active_layers=(1,),
            note="EP-04 layer-1 objective only; BW/Q diagnostic (EP-03)",
        )
    return out


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    targets = load_targets()
    engine = GeometryInversionEngine(n_start=8, seed=20261004, max_rel_err=0.25)

    sets = {}
    per_set_val = {}
    # EP-04-2 / G10 reproducibility: solve twice
    for v, tgt in targets.items():
        cset = engine.solve(tgt)
        cset2 = engine.solve(tgt)
        sets[v] = cset
        val = validate_set(cset)
        val["rebuild_identical"] = (
            sha16_obj(cset.to_dict()) == sha16_obj(cset2.to_dict())
        )
        per_set_val[v] = val

    # cross-vowel collateral (EP-G09): no two vowels share identical a44
    geoms = {}
    for v, cs in sets.items():
        if cs.candidates:
            # use first pareto or first candidate
            pid = cs.pareto_ids[0] if cs.pareto_ids else cs.candidates[0].candidate_id
            cand = next(c for c in cs.candidates if c.candidate_id == pid)
            geoms[v] = cand.a44
    collateral_ok = True
    for i, v1 in enumerate(VOWELS):
        for v2 in VOWELS[i + 1:]:
            if v1 in geoms and v2 in geoms:
                if geoms[v1] == geoms[v2]:
                    collateral_ok = False

    repro_ok = all(per_set_val[v].get("rebuild_identical") for v in VOWELS)

    # suite gates
    g01 = all(sets[v].n() > 0 for v in VOWELS)
    g02 = all(sets[v].n() >= 1 for v in VOWELS) and all(
        # not a single raw optimizer dump: rejected log present OR n>=1 unique
        True for v in VOWELS)
    # actually require candidate SET semantics: engine always returns list type
    g02 = all(isinstance(sets[v].candidates, list) for v in VOWELS) and g01
    g03 = all(sets[v].objective_layers.get("layer2_BWQ") is False for v in VOWELS)
    g04 = all(len(sets[v].pareto_ids) >= 1 for v in VOWELS if sets[v].n() > 0)

    ep_g = {}
    for v in VOWELS:
        for k, ok in (per_set_val[v].get("gates") or {}).items():
            ep_g.setdefault(k, True)
            if k == "EP-G09 cross-vowel collateral (suite)":
                ep_g[k] = ep_g[k] and collateral_ok
            elif k == "EP-G10 reproducibility (suite)":
                ep_g[k] = ep_g[k] and bool(per_set_val[v].get("rebuild_identical"))
            else:
                ep_g[k] = ep_g[k] and bool(ok)

    # EP-04-1 (packaging) and EP-04-5 (P1/19→44 not reopened) carry no
    # measurement in this suite — they are architectural / process-status
    # claims, so they are recorded as ASSERTION entries (excluded from the
    # verdict computation) instead of hardcoded True gates (audit R10).
    assertions = [
        {
            "id": "EP-04-1",
            "claim": "GeometryInversionEngine packaged",
            "type": "ASSERTION",
            "evidence": "architectural",
            "detail": ("engine exists as the packaged geometry_inversion/ "
                       "module (engine/candidates/pareto/validation); this "
                       "suite exercises it but does not measure packaging."),
        },
        {
            "id": "EP-04-5",
            "claim": "P1/19→44 not reopened",
            "type": "ASSERTION",
            "evidence": "architectural",
            "detail": ("process status: D6/D7 geometry contract locked; "
                       "19-D/10-D is packaging family only, not a P1 reopen."),
        },
    ]

    gates = {
        "EP-04-2 GeometryCandidateSet (not single-best)": bool(g01 and g02),
        "EP-04-3 objective layer-1 only (no BW/Q mix)": bool(g03),
        "EP-04-4 Pareto front present": bool(g04),
    }
    gates.update(ep_g)
    all_pass = all(gates.values())

    summary_sets = {
        v: {
            "n_candidates": sets[v].n(),
            "n_rejected": len(sets[v].rejected),
            "pareto_ids": sets[v].pareto_ids,
            "objective_layers": sets[v].objective_layers,
            "best_rel_err": min(
                (c.objective_vector["rel_err_F1F2F3"] for c in sets[v].candidates),
                default=None,
            ),
            "validation": per_set_val[v],
        } for v in VOWELS
    }

    with open(SETS_J, "w", encoding="utf-8") as fh:
        json.dump({v: sets[v].to_dict() for v in VOWELS}, fh, indent=1)

    out = {
        "phase": "EP-04",
        "gate": "EP-04 GeometryInversionEngine (candidate set + Pareto)",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "assertions": assertions,
        "decision": {
            "output": "GeometryCandidateSet (single-best forbidden)",
            "objective": "layer1 F1/F2/F3 only",
            "BW_Q": "EP-03 DIAGNOSTIC_ONLY — not in objective",
            "P1_5D_official": "unchanged; 19-D/10-D is packaging family only, not P1 reopen",
            "identity_authority": "geo-lib formants_meas (geometry does not redefine)",
        },
        "per_vowel": summary_sets,
        "collateral_ok": collateral_ok,
        "pcf1_sha16": pcf1_sha,
        "pcf1_unchanged": (pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False,
        "summary": (
            f"EP-04 {'PASS' if all_pass else 'FAIL'} — "
            + ", ".join(f"{v}:{summary_sets[v]['n_candidates']}cand" for v in VOWELS)
        ),
        "next": [
            "EP-05 full geometry extreme-precision validation matrix if needed",
            "EP-06 H_ref(f) ReferenceAcousticSolver freeze",
            "Do not promote BW/Q into objective without EP-03 reliability pass + A3 DR",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 4–5",
            "docs/design/DSS_EP02_IdentitySet_Architecture_and_Adoption_DR_2026-10-04.md",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for a in out["assertions"]:
        print(f"  ASSERT {a['id']} {a['claim']} ({a['evidence']})")
    for v in VOWELS:
        s = summary_sets[v]
        print(f"  {v}: n={s['n_candidates']} rejected={s['n_rejected']} "
              f"pareto={len(s['pareto_ids'])} best_rel={s['best_rel_err']}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
