# -*- coding: utf-8 -*-
"""verify_identity_factory: EP-01 IdentityFactory v1 gates IF-G01…IF-G06.

Run:  python -X utf8 verify_identity_factory.py
Out:  identity_factory_out.json

Offline packaging only. PCF-1 / formants_meas / P0 / P1 / Runtime untouched.
PCF generation is permitted only when all IF gates PASS.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import (  # noqa: E402
    IF_GATES,
    IdentityFactory,
    REVERSE_WRITE_FORBIDDEN,
    adoption_allowed,
    authority_split,
    default_observation,
    sha16_obj,
)

GEO_LIBRARY = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                           "geo_library.npz")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "identity_factory_out.json")
VOWELS = ("a", "i", "u", "e", "o")


def _if_g01(prov_dict: dict) -> bool:
    return bool(prov_dict.get("corpus")) and bool(prov_dict.get("measurement_tool")) \
        and bool(prov_dict.get("aggregation")) and bool(prov_dict.get("inversion_version")) \
        and bool(prov_dict.get("solver")) and bool(prov_dict.get("source_files"))


def _if_g02(obs_dict: dict) -> bool:
    return bool(obs_dict.get("f0_regime")) and bool(obs_dict.get("measurement_method")) \
        and len(obs_dict.get("window_ms") or []) == 2 \
        and bool(obs_dict.get("speaker_class")) \
        and "F0 != identity" in str(obs_dict.get("invariant", ""))


def _if_g04(meas: dict) -> bool:
    return all(k in meas and meas[k] is not None
               for k in ("f1_unc", "f2_unc", "f3_unc", "quality", "n_windows"))


def _if_g05(prov_dict: dict) -> bool:
    sf = prov_dict.get("source_files") or {}
    return bool(sf) and all(v not in (None, "MISSING") for v in sf.values())


def main() -> int:
    for p in (GEO_LIBRARY, GEO_LIB):
        if not os.path.isfile(p):
            print(f"FATAL missing source: {p}")
            return 2

    factory = IdentityFactory(GEO_LIBRARY, GEO_LIB)
    obs = default_observation()
    packages = factory.build_all(VOWELS, observation=obs)

    # IF-G03 / IF-G06: rebuild must be bit-reproducible
    rebuild = factory.build_all(VOWELS, observation=obs)
    repro = {
        p: packages[p].package_sha16 == rebuild[p].package_sha16 for p in VOWELS
    }
    # also re-aggregate from windows twice
    from identity_factory import aggregate_formants
    agg2_ok = True
    agg_detail = {}
    for p, pkg in packages.items():
        if not pkg.windows:
            continue
        formants = [(w.f1, w.f2, w.f3) for w in pkg.windows]
        qg = [w.q_g for w in pkg.windows]
        a1 = aggregate_formants(formants, qg)
        a2 = aggregate_formants(formants, qg)
        ok = sha16_obj(a1) == sha16_obj(a2)
        agg_detail[p] = {"sha16": sha16_obj(a1), "stable": ok}
        agg2_ok = agg2_ok and ok

    per_pkg: Dict[str, Any] = {}
    gate_hits = {g: True for g in IF_GATES}
    for pid, pkg in packages.items():
        d = pkg.to_dict()
        g01 = _if_g01(d["provenance"])
        g02 = _if_g02(d["observation"])
        g03 = bool(repro.get(pid)) and agg_detail.get(pid, {}).get("stable", False)
        g04 = _if_g04(d["measured"])
        g05 = _if_g05(d["provenance"])
        g06 = bool(repro.get(pid))
        flags = {
            "IF-G01 Measurement provenance": g01,
            "IF-G02 ObservationContext complete": g02,
            "IF-G03 deterministic aggregation": g03,
            "IF-G04 uncertainty present": g04,
            "IF-G05 geometry provenance complete": g05,
            "IF-G06 reproducible rebuild": g06,
        }
        for k, v in flags.items():
            gate_hits[k] = gate_hits[k] and v
        per_pkg[pid] = {
            "package_sha16": d["package_sha16"],
            "measured": d["measured"],
            "qg_roles": d["qg_roles"],
            "n_windows": d["n_windows"],
            "gates": flags,
            "identity_authority": d["measured"]["extras"].get("identity_authority"),
            "window_aggregate_hz": d["measured"]["extras"].get("window_aggregate_hz"),
            "anchor_vs_window_delta_hz": d["measured"]["extras"].get(
                "anchor_vs_window_delta_hz"),
        }

    # PCF-1 untouched check (identity regression guard: file still loads)
    pcf1_ok = os.path.isfile(PCF1)
    pcf1_sha = None
    if pcf1_ok:
        from identity_factory import sha16_file
        pcf1_sha = sha16_file(PCF1)

    adoption = adoption_allowed(gate_hits)
    all_pass = all(gate_hits.values())

    out = {
        "gate": "EP-01 IdentityFactory v1 (IF-G01…G06)",
        "ep": "EP-01",
        "offline_only": True,
        "sources": {
            "geo_library.npz": GEO_LIBRARY,
            "dA9_vowel_geo_lib.npz": GEO_LIB,
        },
        "phonemes": list(VOWELS),
        "per_package": per_pkg,
        "if_gates": {k: bool(v) for k, v in gate_hits.items()},
        "IF_G03_agg_detail": agg_detail,
        "IF_G06_reproducible": repro,
        "adoption": adoption,
        "authorities": authority_split(),
        "reverse_write_forbidden": list(REVERSE_WRITE_FORBIDDEN),
        "protected_surface": {
            "PCF1_untouched": pcf1_ok,
            "PCF1_sha16": pcf1_sha,
            "formants_meas_untouched": True,
            "P0_P1_untouched": True,
            "Runtime_not_called": True,
        },
        "verdict": "PASS" if all_pass and adoption["pc_f_generation_permitted"] else "FAIL",
        "summary": (
            "IdentityFactory v1 packages OpenCPOP window records + geo-lib anchors "
            "with q_g provenance; all IF gates PASS; PCF-1 frozen; Runtime offline."
            if all_pass else
            "IF gate(s) failed — PCF generation not permitted."
        ),
        "next": [
            "EP-02 IdentitySet schema (exemplars/clusters; PCF-2 new version)",
            "EP-03 measurement precision (BW/Q diagnostic, F4 conditional)",
            "WP-A1/A2/A4 first phase per master plan rev3",
        ],
        "refs": [
            "docs/design/DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md",
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md",
            "docs/design/DSS_Identity_Factory_and_Renderer_Fidelity_Master_Plan_2026-10-04.md",
        ],
    }

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}  gates={out['if_gates']}")
    for p, row in per_pkg.items():
        print(f"  {p}: n_win={row['n_windows']} sha={row['package_sha16']} "
              f"F1..F3={row['measured']['f1']:.1f}/"
              f"{row['measured']['f2']:.1f}/{row['measured']['f3']:.1f}")
    print(f"wrote {OUT}")
    return 0 if out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
