# -*- coding: utf-8 -*-
"""verify_phoneme_component_c0: C0 gate — Component Contract infrastructure.

C0.1 schema            phoneme_component.py
C0.2 registry          phoneme_registry.py
C0.3 identity contract P13 / Peak / IG3 (pluggable; above Renderer)
C0.4 physical contract PhysicalContract
C0.5 renderer iface    Renderer Protocol + RendererBinding
C0.6 observable iface  Observable Protocol + ObservationContext (regime-aware)
C0.7 certification     ComponentValidator + RendererCertification

Acceptance:
  - all C0 modules import
  - PCF-1 /a i u e o/ package registers under ComponentValidator
  - D3 three contracts are first-class (not prose)
  - Identity Contract validates WITHOUT a renderer
  - Renderer certification is a matrix, never a bare PASS
  - C1 migration regression PASS

Writes phoneme_component_c0_out.json.

Run:  python -X utf8 verify_phoneme_component_c0.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "phoneme_component_c0_out.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
MIG_DIR = os.path.join(BASE, "component_migration_v1")


def main() -> int:
    checks = []

    def check(name: str, ok: bool, detail: str = ""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    # ---- C0.1–C0.7 module surface ----
    try:
        import phoneme_component as pc
        import phoneme_registry as pr
        import component_validator as cv
        check("C0_imports", True, "phoneme_component/registry/validator")
    except Exception as e:
        check("C0_imports", False, repr(e))
        _write(checks, passed=False)
        return 1

    check("C01_schema_api",
          hasattr(pc, "PhonemeComponent") and hasattr(pc, "IdentitySpec")
          and hasattr(pc, "PhysicalSpec") and hasattr(pc, "ArticulationSpec"),
          "Identity/Physical/Articulation specs present")

    check("C03_identity_above_renderer",
          hasattr(pc, "IdentityContract") and hasattr(pc, "P13IdentityContract")
          and hasattr(pc, "PeakIdentityContract") and hasattr(pc, "IG3SignatureContract")
          and hasattr(pc.IdentityContract, "validate"),
          "identity_contract.validate(observation) — not renderer.validate(audio)")

    check("C04_physical_contract", hasattr(pc, "PhysicalContract"),
          "PhysicalContract.evaluate(component, state)")

    check("C05_renderer_iface",
          hasattr(pc, "Renderer") and hasattr(pc, "RendererBinding")
          and "render" in getattr(pc.Renderer, "__annotations__", {})
          or hasattr(pc.Renderer, "render"),
          "Renderer Protocol + multi RendererBinding")

    check("C06_observable_regime",
          hasattr(pc, "Observable") and hasattr(pc, "ObservationContext")
          and "f0" in pc.ObservationContext.__dataclass_fields__,
          "ObservationContext carries F0 / signal_regime / harmonic_spacing")

    check("C07_certification_matrix",
          hasattr(pc, "RealizationContract") and hasattr(cv, "certify_renderer"),
          "Renderer certification is a matrix (never bare PASS)")

    # D3 three contracts are first-class in schema
    check("D01_identity_independent_of_renderer",
          "identity_contract" in pc.PhonemeComponent.__dataclass_fields__
          and "renderer_bindings" in pc.PhonemeComponent.__dataclass_fields__,
          "Component holds identity_contract; renderer_bindings is a tuple")

    check("D02_component_validity_neq_renderer_cert",
          hasattr(pc, "CertificationReport")
          and "identity_preservation" in pc.CertificationReport.__dataclass_fields__,
          "CertificationReport separates identity_preservation from component validity")

    # ---- register PCF-1 inventory ----
    try:
        with open(PCF1, encoding="utf-8") as f:
            pkg = json.load(f)
        registry = pr.PhonemeComponentRegistry()
        validator = pr.ComponentValidator()
        reg_rows = []
        for v, raw in pkg["components"].items():
            comp = pc.component_from_pcf1(raw)
            res = registry.register(comp, validator=validator)
            reg_rows.append({
                "phoneme": v,
                "component_id": comp.component_id,
                "registered": bool(res.ok),
                "gates_pass": res.n_pass,
                "gates_total": res.n_total,
                "gates": res.gates,
            })
        all_reg = all(r["registered"] for r in reg_rows)
        check("REG_pcf1_inventory", all_reg,
              f"{sum(r['registered'] for r in reg_rows)}/{len(reg_rows)} registered")
        # G1-B pairwise already frozen in PCF-1; do not re-derive — just presence
        check("REG_component_ids_unique",
              len({r['component_id'] for r in reg_rows}) == len(reg_rows),
              "component_id uniqueness")
    except Exception as e:
        reg_rows = []
        check("REG_pcf1_inventory", False, repr(e))
        all_reg = False

    # ---- Identity Contract without renderer ----
    try:
        comp = registry.get("a")
        obs = {"F1": float(comp.physical.formants_meas_hz["F1"]),
               "F2": float(comp.physical.formants_meas_hz["F2"]),
               "target": {"F1": float(comp.physical.formants_meas_hz["F1"]),
                          "F2": float(comp.physical.formants_meas_hz["F2"])},
               "tol_f1": 50.0}
        id_res = comp.identity_contract.validate(obs)
        check("ID_contract_no_renderer", bool(id_res.get("PASS")),
              f"{comp.identity_contract.contract_id} PASS={id_res.get('PASS')}")
    except Exception as e:
        check("ID_contract_no_renderer", False, repr(e))

    # ---- Physical contract on frozen states ----
    try:
        ok_states = 0
        n_states = 0
        for v in ("a", "i", "u"):
            c = registry.get(v)
            for f0 in (120.0, 220.0, 300.0, 385.0):
                for a in (0.0, 0.1):
                    st = pc.instantiate(c, f0=f0, duration_ms=600.0, alpha=a)
                    pr_ph = c.physical_contract.validate(c, st)
                    n_states += 1
                    if pr_ph.get("PASS"):
                        ok_states += 1
        check("PHYS_contract_states", ok_states == n_states and n_states > 0,
              f"{ok_states}/{n_states} states PASS")
    except Exception as e:
        check("PHYS_contract_states", False, repr(e))

    # ---- Renderer certification is a matrix ----
    try:
        comp = registry.get("a")
        # Synthetic matrix encoding the D3 standing NSF picture (not a live NSF run)
        matrix = [
            {"test_id": "geometry_compatibility", "status": "PASS", "detail": "D6/D7"},
            {"test_id": "F0=120", "status": "PASS", "detail": "D0"},
            {"test_id": "F0=220", "status": "OBSERVABLE-LIMITED", "detail": "h_P13 != h_peak"},
            {"test_id": "F0=300 a=.1", "status": "FAIL", "detail": "R_NSF not map-preserving"},
            {"test_id": "F0=385", "status": "PASS", "detail": "D0"},
            {"test_id": "speaker_adaptation", "status": "NOT_CERTIFIED", "detail": "PCF-6 LOCKED"},
        ]
        report = cv.certify_renderer(comp, "NSFRenderer-v1", matrix)
        ok = (report.identity_preservation == "FAIL"
              and report.geometry_compatibility == "PASS"
              and report.speaker_adaptation == "NOT_CERTIFIED")
        check("RENDER_cert_matrix", ok,
              f"identity_preservation={report.identity_preservation} "
              f"(component remains VALID)")
        # Component validity must NOT flip because renderer failed
        reval = validator.validate(comp)
        check("RENDER_fail_component_still_valid", bool(reval.ok),
              f"component gates {reval.n_pass}/{reval.n_total} after NSF FAIL row")
    except Exception as e:
        check("RENDER_cert_matrix", False, repr(e))
        check("RENDER_fail_component_still_valid", False, repr(e))

    # ---- C1 migration ----
    try:
        with open(os.path.join(MIG_DIR, "regression_report.json"), encoding="utf-8") as f:
            reg = json.load(f)
        with open(os.path.join(MIG_DIR, "migration_report.json"), encoding="utf-8") as f:
            mig = json.load(f)
        check("C1_migration_registered", bool(mig.get("all_registered")),
              f"registry_size={mig.get('registry_size')}")
        check("C1_regression_old_eq_component", bool(reg.get("PASS")),
              "geometry/formants/f0/alpha/state/identity preserved")
    except Exception as e:
        check("C1_migration_registered", False, repr(e))
        check("C1_regression_old_eq_component", False, repr(e))

    # ---- acceptance principle encoded ----
    check("ACCEPT_rule_present",
          hasattr(pc, "ACCEPTANCE_PRINCIPLE")
          and "independent acceptance" in pc.ACCEPTANCE_PRINCIPLE
          and "ABORT" in getattr(pc, "IDENTITY_GUARD_POLICY", ""),
          "Acceptance Principle: training proxy != physical observable != perceptual")

    passed = all(c["ok"] for c in checks)
    _write(checks, passed=passed, extra={
        "registry_rows": reg_rows if 'reg_rows' in dir() else [],
    })
    print(f"phoneme_component_c0: {'PASS' if passed else 'FAIL'} "
          f"{sum(c['ok'] for c in checks)}/{len(checks)}")
    return 0 if passed else 1


def _write(checks, passed: bool, extra: dict | None = None):
    payload = {
        "gate": "C0 Phoneme Component Contract infrastructure",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "d3_basis": {
            "F_representation": "NON-EMPTY",
            "R_NSF_subset_F_identity": False,
            "h_P13_eq_h_peak": False,
            "D3-R2": "HOLD",
            "C0": "GO",
        },
        "phases": {
            "C0.1": "schema",
            "C0.2": "registry",
            "C0.3": "identity contract",
            "C0.4": "physical contract",
            "C0.5": "renderer interface",
            "C0.6": "observable interface",
            "C0.7": "certification framework",
        },
        "checks": checks,
        "PASS": bool(passed),
        "n_pass": sum(1 for c in checks if c["ok"]),
        "n_total": len(checks),
    }
    if extra:
        payload.update(extra)
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')

if __name__ == "__main__":
    raise SystemExit(main())
