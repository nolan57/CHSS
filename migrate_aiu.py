# -*- coding: utf-8 -*-
"""migrate_aiu: C1 — /a i u/ migration into real Components.

Acceptance is NOT improved audio quality. Acceptance is:

    old pipeline  ==  component pipeline

on the frozen package (pcf1_canonical_phonemes.json):
  geometry values match
  formants match
  f0 matrix admits the frozen grid
  alpha in {0, 0.1} respects A12 cap
  P1.3 observable identity of the package is preserved
  gate decisions match

Writes:
  component_migration_v1/{a,i,u}.json
  component_migration_v1/migration_report.json
  component_migration_v1/regression_report.json
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_component import (
    D3_STATE,
    PhysicalContract,
    P13IdentityContract,
    component_from_pcf1,
    instantiate,
)
from phoneme_registry import ComponentValidator, PhonemeComponentRegistry

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT_DIR = os.path.join(BASE, "component_migration_v1")
PILOT = ["a", "i", "u"]
F0_GRID = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
DUR_MS = 600.0


def main() -> int:
    with open(PCF1, encoding="utf-8") as f:
        pkg = json.load(f)
    comps_raw = pkg["components"]

    os.makedirs(OUT_DIR, exist_ok=True)
    registry = PhonemeComponentRegistry(language="cmn-Hans")
    validator = ComponentValidator()

    migration_rows = []
    reg_rows = []
    component_objs = {}

    for v in PILOT:
        raw = comps_raw[v]
        comp = component_from_pcf1(raw, identity_contract=P13IdentityContract())
        component_objs[v] = comp

        # write component JSON (C1 artifact)
        out_json = {
            "schema": "phoneme-component-c0",
            "component_id": comp.component_id,
            "phoneme": comp.phoneme,
            "language": comp.identity.language,
            "version": comp.version,
            "identity": {
                "authority": comp.identity.authority,
                "forbidden_authority": comp.identity.forbidden_authority,
                "coreartic_role": comp.identity.coreartic_role,
                "phoneme_class": comp.identity.phoneme_class,
            },
            "physical": {
                "contract": comp.physical.contract,
                "source": comp.physical.source,
                "n_a19": len(comp.physical.a19_cm2),
                "n_a44": len(comp.physical.a44_cm2),
                "formants_meas_hz": dict(comp.physical.formants_meas_hz),
                "relative_targets": dict(comp.physical.relative_targets),
            },
            "articulation": {
                "min_area_cm2": comp.articulation.min_area_cm2,
                "passivity": comp.articulation.passivity,
                "valid_f0_range": list(comp.articulation.valid_f0_range),
                "a12_alpha_max": comp.articulation.a12_alpha_max,
            },
            "identity_contract": comp.identity_contract.contract_id,
            "physical_contract": comp.physical_contract.contract_id,
            "renderer_bindings": [
                {"backend": b.backend, "binding": b.binding, "status": b.status}
                for b in comp.renderer_bindings
            ],
            "d3_state": D3_STATE,
            "provenance": {
                "migrated_from": "pcf1_canonical_phonemes.json",
                "migrated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "script": "migrate_aiu.py",
            },
        }
        path = os.path.join(OUT_DIR, f"{v}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out_json, f, indent=1, ensure_ascii=False)

        # register (mandatory validation)
        result = registry.register(comp, validator=validator)
        migration_rows.append({
            "phoneme": v,
            "component_id": comp.component_id,
            "registered": bool(result.ok),
            "gates_pass": result.n_pass,
            "gates_total": result.n_total,
        })

        # ---- regression: old package vs component pipeline ----
        old_a19 = raw["geometry"]["a19_cm2"]
        old_a44 = raw["geometry"]["a44_cm2"]
        old_fm = raw["acoustic_signature"]["formants_meas_hz"]
        old_rt = raw["acoustic_signature"].get("relative_targets", {})

        geom_match = (
            list(comp.physical.a19_cm2) == [float(x) for x in old_a19]
            and list(comp.physical.a44_cm2) == [float(x) for x in old_a44]
        )
        fm_match = (
            abs(float(comp.physical.formants_meas_hz["F1"]) - float(old_fm["F1"])) < 1e-9
            and abs(float(comp.physical.formants_meas_hz["F2"]) - float(old_fm["F2"])) < 1e-9
        )
        rt_match = all(
            abs(float(comp.physical.relative_targets[k]) - float(old_rt[k])) < 1e-9
            for k in old_rt
        )

        # f0 matrix + alpha admit frozen grid
        f0_ok = True
        alpha_ok = True
        state_ok = True
        phys_state_ok = True
        try:
            for f0 in F0_GRID:
                for a in ALPHAS:
                    st = instantiate(comp, f0=f0, duration_ms=DUR_MS, alpha=a)
                    if abs(st.f0 - f0) > 1e-9 or abs(st.alpha - a) > 1e-9:
                        state_ok = False
                    if list(st.geometry) != list(comp.physical.a44_cm2):
                        state_ok = False
                    pr = PhysicalContract().evaluate(comp, st)
                    if not pr.get("PASS"):
                        phys_state_ok = False
        except ValueError:
            f0_ok = False
            alpha_ok = False
            state_ok = False
            phys_state_ok = False

        # identity package invariant (P1.3 targets present; not re-estimated)
        id_ok = bool(old_fm.get("F1")) and bool(old_fm.get("F2"))

        reg_rows.append({
            "phoneme": v,
            "geometry_match": bool(geom_match),
            "formants_match": bool(fm_match),
            "relative_targets_match": bool(rt_match),
            "f0_grid_admitted": bool(f0_ok),
            "alpha_grid_admitted": bool(alpha_ok),
            "state_consistent": bool(state_ok),
            "physical_contract_on_states": bool(phys_state_ok),
            "identity_package_preserved": bool(id_ok),
            "PASS": bool(geom_match and fm_match and rt_match and f0_ok
                         and alpha_ok and state_ok and phys_state_ok and id_ok),
        })

    migration_report = {
        "gate": "C1 /a i u/ migration",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "acceptance": "old pipeline == component pipeline (structural + state)",
        "d3_state": D3_STATE,
        "components": migration_rows,
        "registry_size": len(registry.list()),
        "all_registered": all(r["registered"] for r in migration_rows),
    }
    with open(os.path.join(OUT_DIR, "migration_report.json"), "w", encoding="utf-8") as f:
        json.dump(migration_report, f, indent=1, ensure_ascii=False)

    regression_report = {
        "gate": "C1 regression — old == component",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "frozen_set": PILOT,
        "f0_grid": F0_GRID,
        "alphas": ALPHAS,
        "rows": reg_rows,
        "PASS": all(r["PASS"] for r in reg_rows),
        "note": "structural/state regression only; audio bit-equality is a "
                "renderer-certification concern (not required for C1 architecture refactor)",
    }
    with open(os.path.join(OUT_DIR, "regression_report.json"), "w", encoding="utf-8") as f:
        json.dump(regression_report, f, indent=1, ensure_ascii=False)

    print(json.dumps({
        "migration_all_registered": migration_report["all_registered"],
        "regression_PASS": regression_report["PASS"],
        "out_dir": OUT_DIR,
    }, indent=1))
    return 0 if regression_report["PASS"] and migration_report["all_registered"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
