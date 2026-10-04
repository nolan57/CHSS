# -*- coding: utf-8 -*-
"""verify_reference_acoustic: EP-06 H_ref(f) freeze gates.

Run:  python -X utf8 verify_reference_acoustic.py
Out:  reference_acoustic_out.json
      reference_acoustic_href.json

Freezes H_ref(f) for each PCF-1 canonical component (geometry → H_ref).
Identity authority remains formants_meas; H_ref is the forward reference
for later renderer identity-preservation (R-SHAPE), not a new identity.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file, sha16_obj  # noqa: E402
from reference_acoustic import ReferenceAcousticSolver  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "reference_acoustic_out.json")
HREF_J = os.path.join(BASE, "reference_acoustic_href.json")
VOWELS = ("a", "i", "u", "e", "o")


def load_pcf1_geometry():
    raw = json.load(open(PCF1, encoding="utf-8"))
    out = {}
    for v in VOWELS:
        comp = raw["components"][v]
        a44 = [float(x) for x in comp["geometry"]["a44_cm2"]]
        fm = comp["acoustic_signature"]["formants_meas_hz"]
        out[v] = {
            "a44": a44,
            "formants_meas": {k: float(fm[k]) for k in ("F1", "F2", "F3")},
            "component_id": comp["component_id"],
        }
    return out


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    geos = load_pcf1_geometry()
    solver = ReferenceAcousticSolver()

    href = {}
    repro = {}
    for v, g in geos.items():
        geom_sha = sha16_obj(g["a44"])
        env = solver.solve(v, g["a44"], geometry_sha16=geom_sha)
        env2 = solver.solve(v, g["a44"], geometry_sha16=geom_sha)
        href[v] = env
        repro[v] = {
            "sha_a": sha16_obj(env.to_dict()),
            "sha_b": sha16_obj(env2.to_dict()),
            "identical": sha16_obj(env.to_dict()) == sha16_obj(env2.to_dict()),
        }

    # gates
    g01 = all(len(href[v].mag_db) > 0 and len(href[v].formants_hz) >= 1 for v in VOWELS)
    g02 = all(repro[v]["identical"] for v in VOWELS)
    g03 = all(np.isfinite(href[v].mag_db).all() for v in VOWELS)
    g04 = all(
        href[v].solver_id and href[v].solver_version and href[v].mesh and href[v].tolerance
        for v in VOWELS
    )
    g05 = (pcf1_sha == sha16_file(PCF1)) if pcf1_sha else False
    # dual-solver if available
    cross_rows = {}
    cross_ok = True
    have_cross = False
    for v in VOWELS:
        cc = href[v].cross_check
        cross_rows[v] = cc
        if cc is not None:
            have_cross = True
            cross_ok = cross_ok and bool(cc.get("ok"))
    g06 = True if not have_cross else cross_ok

    # H_ref formants should be finite & ordered (physics sanity, not identity rewrite)
    g07 = True
    for v in VOWELS:
        fs = href[v].formants_hz
        if any(not np.isfinite(x) for x in fs):
            g07 = False
        if list(fs) != sorted(fs):
            g07 = False

    gates = {
        "EP06-G01 H_ref for every canonical component": bool(g01),
        "EP06-G02 deterministic rebuild": bool(g02),
        "EP06-G03 finite envelope": bool(g03),
        "EP06-G04 provenance (solver/mesh/tolerance)": bool(g04),
        "EP06-G05 PCF-1 / identity untouched": bool(g05),
        "EP06-G06 dual-solver cross-check (or N/A)": bool(g06),
        "EP06-G07 formant peaks ordered finite": bool(g07),
    }
    all_pass = all(gates.values())

    href_doc = {
        v: {
            "component_id": geos[v]["component_id"],
            "formants_meas_hz": geos[v]["formants_meas"],
            "geometry_sha16": href[v].geometry_sha16,
            "H_ref": {
                "solver_id": href[v].solver_id,
                "solver_version": href[v].solver_version,
                "mesh": href[v].mesh,
                "tolerance": href[v].tolerance,
                "formants_hz": list(href[v].formants_hz),
                "n_freq": len(href[v].freqs),
                "mag_db_sha16": sha16_obj(list(href[v].mag_db)),
                "env_sha16": sha16_obj({
                    "f0": href[v].freqs[0], "f1": href[v].freqs[-1],
                    "step": href[v].mesh.get("f_step"),
                    "mag_head": list(href[v].mag_db[:8]),
                    "mag_tail": list(href[v].mag_db[-8:]),
                }),
            },
            "cross_check": href[v].cross_check,
            "H_ref_dual": href[v].dual,
            "certification_rule": (
                "KLRenderer identity preservation certifies against H_ref_dual "
                "(KL family). Webster H_ref is the independent cross-family "
                "diagnostic (DEF-01 class gap expected)."
            ),
        } for v in VOWELS
    }
    with open(HREF_J, "w", encoding="utf-8") as fh:
        json.dump({
            "schema": "H_ref-f-v1-dual",
            "status": "FROZEN_REFERENCE",
            "role": "dual H_ref (Webster + KL) for renderer identity-preservation; NOT identity authority",
            "dual_policy": {
                "H_ref_webster": "cross-family diagnostic (DEF-01 class gap expected)",
                "H_ref_KL": "certification reference for KLRenderer (H_wg ≈ H_kl)",
            },
            "components": href_doc,
        }, fh, indent=1)

    out = {
        "phase": "EP-06",
        "gate": "EP-06 ReferenceAcousticSolver / H_ref(f) freeze",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "rebuild": repro,
        "cross_check": cross_rows,
        "have_dual_solver": have_cross,
        "pcf1_sha16": pcf1_sha,
        "per_vowel": {
            v: {
                "formants_meas": geos[v]["formants_meas"],
                "H_ref_formants": list(href[v].formants_hz),
                "formant_peak_delta_hz": {
                    "F1": list(href[v].formants_hz)[0] - geos[v]["formants_meas"]["F1"]
                    if href[v].formants_hz else None,
                    "F2": list(href[v].formants_hz)[1] - geos[v]["formants_meas"]["F2"]
                    if len(href[v].formants_hz) > 1 else None,
                    "F3": list(href[v].formants_hz)[2] - geos[v]["formants_meas"]["F3"]
                    if len(href[v].formants_hz) > 2 else None,
                },
                "solver": href[v].solver_id,
                "cross_lsd_db": (href[v].cross_check or {}).get("envelope_lsd_db"),
            } for v in VOWELS
        },
        "findings": {
            "H_ref_formant_peaks_vs_formants_meas": (
                "H_ref envelope peaks are a FORWARD-prediction diagnostic. They "
                "must not replace formants_meas identity. Large peak deltas (or "
                "weak inter-vowel peak separation) are a geometry/realization "
                "gap for later R-POS work — not an identity rewrite."
            ),
            "dual_solver_family_gap": (
                f"Webster-ABCD vs KL-resolvent envelope LSD ≈ "
                f"{[cross_rows[v].get('envelope_lsd_db') for v in VOWELS if cross_rows.get(v)]} dB. "
                "Recorded as model-family gap (consistent with known DEF-01 class); "
                "primary H_ref = Webster chain. Not an identity change."
            ),
            "identity_authority_unchanged": True,
        },
        "decision": {
            "H_ref_role": "ReferenceAcousticSolver freeze for R-POS/R-SHAPE",
            "identity_authority": "geo-lib formants_meas unchanged",
            "not": "not a new identity target; not a renderer",
        },
        "summary": (
            f"EP-06 {'PASS' if all_pass else 'FAIL'} — H_ref frozen for 5 canonical "
            f"components; dual_solver={have_cross}."
        ),
        "next": [
            "EP-07 KLRenderer Identity Preservation (H_KL ≈ H_ref) once renderer gates land",
            "R-POS / R-SHAPE against these frozen envelopes",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 6",
            "docs/design/DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}  dual_solver={have_cross}")
    for k, v in gates.items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for v in VOWELS:
        print(f"  {v}: H_ref F={href[v].formants_hz} "
              f"cross_lsd={(href[v].cross_check or {}).get('envelope_lsd_db')}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
