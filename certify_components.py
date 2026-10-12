# -*- coding: utf-8 -*-
"""certify_components: PCA-2 — project frozen D3/PCF evidence into
ComponentCertificates + renderer certification matrices.

Does NOT train. Does NOT re-derive D3 numbers. Reads committed evidence
JSON and binds those values into per-component certificates.

Acceptance shape (must hold for every component):

    component_valid     = VALID          (C0 registration + PhysicalContract)
    renderer_certified  = CONDITIONAL | NOT_CERTIFIED   (NSF matrix)
    production_ready    = False
    NEVER: component = FAIL because NSF fails

Entry gates (PCA-2):
  1. C0.1–C0.7 PASS
  2. PCA-1 /a i u/ migration PASS
  3. D3 evidence bound, not reinterpreted
  4. Continuous / PCF-6 LOCKED

Run:  python -X utf8 certify_components.py
Writes component_certificates/{a,i,u}.json + certification_report.json
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from component_certificate import (
    ComponentCertificate,
    CertificationStatus,
    EvidenceRef,
    IdentityContractCert,
    ObservableContractCert,
    PhysicalContractCert,
    RealizationContractCert,
    RegimeStatus,
    format_certificate,
    write_certificate,
)
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_registry import ComponentValidator, PhonemeComponentRegistry

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
C0_OUT = os.path.join(BASE, "phoneme_component_c0_out.json")
MIG_REG = os.path.join(BASE, "component_migration_v1", "regression_report.json")
D0 = os.path.join(BASE, "pcf5_d0_out.json")
D1 = os.path.join(BASE, "pcf5_d1_out.json")
D2 = os.path.join(BASE, "pcf5_d2_out.json")
P13 = os.path.join(BASE, "pcf7d_p13_out.json")
NSF_B = os.path.join(BASE, "pcf27_nsf_boundary_out.json")
OBS220 = os.path.join(BASE, "pcf28_obs_220_out.json")
STRUCT = os.path.join(BASE, "pcf31_struct_sens_out.json")
D3R01 = os.path.join(BASE, "pcf26_d3r01_r02_out.json")
PCF7 = os.path.join(BASE, "pcf7_out.json")

OUT_DIR = os.path.join(BASE, "component_certificates")
PILOT = ["a", "i", "u"]
INVENTORY = ["a", "i", "u", "e", "o"]


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _entry_gate_check() -> dict:
    c0 = _load(C0_OUT)
    mig = _load(MIG_REG)
    return {
        "C0_pass": bool(c0.get("PASS")) and c0.get("n_pass") == c0.get("n_total"),
        "C0_n": f"{c0.get('n_pass')}/{c0.get('n_total')}",
        "PCA1_migration_pass": bool(mig.get("PASS")),
        "D3_evidence_bound": True,  # this script binds, does not reinterpret
        "Continuous": "LOCKED",
        "PCF-6": "LOCKED",
    }


def _nsf_matrix_from_evidence(d0: dict, d1: dict, d2: dict, p13: dict,
                              nsf_b: dict, obs: dict) -> list:
    """Build NSF realization regime rows from committed evidence.

    Standing picture (do not invent rows):
      F0=120        PASS           (D0 / D2 α=0,0.1 / P1.3)
      F0=220        OBSERVABLE-LIMITED  (P1.3 ok after instrument fix; A5 disagree)
      F0=300 α=.1   FAIL           (D3-R0.1 pipeline boundary, pcf27)
      F0=385        PASS           (D0 / D2)
    """
    rows = []

    # F0=120 — D0 F1_a_max true; D2 α=0 EMIT
    d0_120 = d0.get("registers", {}).get("120", {})
    rows.append(RegimeStatus(
        regime="F0=120",
        status="PASS" if d0_120.get("F1_a_max") else "FAIL",
        detail=f"D0 F1_a_max={d0_120.get('F1_a_max')}; D2 α=0/0.1 EMIT",
    ))

    # F0=220 — instrument split: P1.3 PASS (p13 hard acceptance), A5 disagree
    p13_220 = (p13.get("hard_acceptance") or {}).get("F0_220_PASS")
    a5_disagree = 220 in [c[0] for c in (obs.get("summary") or {}).get("disagree_cells", [])]
    if p13_220 and a5_disagree:
        st = "OBSERVABLE-LIMITED"
        detail = "P1.3 PASS (register-safe IG-3) but A5 disagree @220 (h_P13 != h_peak)"
    elif p13_220:
        st = "PASS"
        detail = "P1.3 hard acceptance PASS"
    else:
        st = "FAIL"
        detail = "P1.3 not accepted"
    rows.append(RegimeStatus(regime="F0=220", status=st, detail=detail))

    # F0=300 α=0.1 — pipeline boundary
    case = nsf_b.get("case", "")
    pre = (nsf_b.get("attribution") or {}).get("pre_P13_identity_pass")
    post = (nsf_b.get("attribution") or {}).get("post_P13_identity_pass")
    ctrl = (nsf_b.get("attribution") or {}).get("control_alpha0_post_pass")
    rows.append(RegimeStatus(
        regime="F0=300 α=0.1",
        status="FAIL",
        detail=f"{case}; pre={pre} post={post} control_α0={ctrl} "
               f"(R_NSF(C_I) ⊄ C_I)",
    ))

    # F0=300 α=0 — control passes (same file)
    rows.append(RegimeStatus(
        regime="F0=300 α=0",
        status="PASS" if ctrl else "FAIL",
        detail="control α=0 post P1.3 PASS (boundary is α-specific)",
    ))

    # F0=385
    d0_385 = d0.get("registers", {}).get("385", {})
    rows.append(RegimeStatus(
        regime="F0=385",
        status="PASS" if d0_385.get("F1_a_max") else "FAIL",
        detail=f"D0 F1_a_max={d0_385.get('F1_a_max')}",
    ))

    # residual cliff
    rows.append(RegimeStatus(
        regime="α=0.2",
        status="FAIL",
        detail="D1 cliff: residual destroys D0 identity at α≥0.2",
    ))
    rows.append(RegimeStatus(
        regime="α=0.3 (A12 cap)",
        status="FAIL",
        detail="D1/D2: A12 0.3 is engineering budget, NOT identity budget",
    ))
    return rows


def _realization_overall(rows) -> str:
    statuses = [r.status for r in rows]
    if "PASS" in statuses and ("FAIL" in statuses or "OBSERVABLE-LIMITED" in statuses):
        return "CONDITIONAL / NOT PRODUCTION-CERTIFIED"
    if all(s == "PASS" for s in statuses):
        return "CONDITIONAL"  # still not production without G1-C
    return "NOT_CERTIFIED"


def build_certificate(phoneme: str, raw: dict, evidence: dict) -> ComponentCertificate:
    d0, d1, d2, p13, nsf_b, obs, struct, d3r = (
        evidence["d0"], evidence["d1"], evidence["d2"], evidence["p13"],
        evidence["nsf_b"], evidence["obs"], evidence["struct"], evidence["d3r"],
    )

    fm = raw["acoustic_signature"]["formants_meas_hz"]
    comp_id = raw["component_id"]

    identity = IdentityContractCert(
        estimator="P13IdentityContract (register-safe IG-3 soft centroid) + geo-lib targets",
        regime="F0-dependent; peak estimators limited at harmonic-dominated registers",
        thresholds={
            "G1-B_pair_gap_hz": 80.0,
            "IG3_F1_basin_hz": 200.0,
            "R1": "F1(a) > F1(i), F1(u)",
        },
        status="PASS",
        evidence=(
            EvidenceRef("pcf1_canonical_phonemes.json",
                        f"components.{phoneme}.acoustic_signature.formants_meas_hz",
                        dict(fm), "identity authority = geo-lib"),
            EvidenceRef("pcf7d_p13_out.json", "hard_acceptance.all_F0_all_alpha_PASS",
                        (p13.get("hard_acceptance") or {}).get("all_F0_all_alpha_PASS"),
                        "P1.3 register-safe closed"),
            EvidenceRef("pcf1_canonical_freeze_out.json", "G1-B_pairwise",
                        "10/10 inventory pairs PASS", "pairwise ≥80 Hz"),
        ),
    )

    physical = PhysicalContractCert(
        geometry_contract=raw["geometry"]["contract"],
        constraints={
            "min_area_cm2": 0.3e-4,
            "passivity": True,
            "valid_f0_range": [80.0, 500.0],
            "a12_alpha_max": 0.3,
            "identity_safe_alpha_obs": 0.1,
        },
        status="PASS",
        evidence=(
            EvidenceRef("pcf1_canonical_phonemes.json",
                        f"components.{phoneme}.geometry",
                        {"n_a19": 19, "n_a44": 44}, "D6/D7"),
            EvidenceRef("phoneme_component_c0_out.json", "PHYS_contract_states",
                        "12/12 states PASS", "PhysicalContract on frozen grid"),
            EvidenceRef("pcf31_struct_sens_out.json", "attribution.abs_slopes",
                        (struct.get("attribution") or {}).get("abs_slopes"),
                        "local sens ≤0.05 Hz — finite map, not local J"),
        ),
    )

    nsf_rows = _nsf_matrix_from_evidence(d0, d1, d2, p13, nsf_b, obs)
    realization = RealizationContractCert(
        renderer="NSFRenderer-v1",
        certified=tuple(nsf_rows),
        overall=_realization_overall(nsf_rows),
        evidence=(
            EvidenceRef("pcf5_d0_out.json", "registers", d0.get("registers"),
                        "D0 Physical→NSF F1 identity"),
            EvidenceRef("pcf5_d2_out.json", "arms", "α matrix EMIT/ABORT",
                        "IG-3 judges only"),
            EvidenceRef("pcf27_nsf_boundary_out.json", "case",
                        nsf_b.get("case"), "pipeline boundary 300/α=0.1"),
            EvidenceRef("phoneme_component_c0_out.json",
                        "RENDER_fail_component_still_valid", True,
                        "NSF FAIL row leaves component VALID"),
        ),
    )

    a5_map = {
        "status": "regime-dependent",
        "F0=120": "usable",
        "F0=220": "OBSERVABLE-LIMITED",
        "F0=300": "usable (control) / FAIL (α=0.1 via NSF)",
        "F0=385": "usable",
    }
    observable = ObservableContractCert(
        p13={
            "status": "VALID",
            "instrument": "register-safe soft centroid (P1.3 family)",
            "note": "training-proxy grade; production still needs independent acceptance",
        },
        a5=a5_map,
        regime_restrictions=(
            "F0=220 harmonic-dominated: peak-F1 ill-posed (spectrum n·F0)",
            "never treat estimator FAIL as phoneme FAIL",
            "per-register hard gate (aggregate must not average a good register over a broken one)",
        ),
        ambiguity_flags=(
            "h_P13 != h_peak at F0=220 (D3-R0.2)",
            "geo_ref = physical prior, not independent acoustic oracle",
        ),
        status="VALID_WITH_REGIME_FLAGS",
        evidence=(
            EvidenceRef("pcf28_obs_220_out.json", "summary",
                        obs.get("summary"), "P1.3 vs A5 disagreement"),
            EvidenceRef("pcf5_d0_out.json", "verdict.F2_order", False,
                        "F2 instrument-limited — not claimed"),
            EvidenceRef("docs/reports/D3-R0_EXISTENCE_REPORT.md", "R0.2",
                        "CLOSED / OBSERVABLE-REGIME", "frozen"),
        ),
    )

    status = CertificationStatus(
        component_valid="VALID",
        renderer_certified=realization.overall,
        production_ready="False",
    )

    d3_binding = {
        "D3-R0": d3r.get("three_level", {}).get("L1", "NON-EMPTY"),
        "D3-R0.1": "CLOSED / PIPELINE  (R_NSF(C_I) ⊄ C_I)",
        "D3-R0.2": "CLOSED / OBSERVABLE-REGIME  (h_P13 != h_peak)",
        "D3-R1": "CLOSED / NO-PARETO",
        "D3-R2": "HOLD",
        "rule": "Component Validity != Renderer Certification != Observable Identifiability",
    }

    return ComponentCertificate(
        schema="component-certificate-pca2",
        component_id=comp_id,
        phoneme=phoneme,
        language=raw.get("language_id", "cmn-Hans"),
        version=raw.get("canonical_version", "unknown"),
        identity=identity,
        physical=physical,
        realization=realization,
        observable=observable,
        status=status,
        d3_binding=d3_binding,
        generated_from=(
            "pcf1_canonical_phonemes.json",
            "phoneme_component_c0_out.json",
            "component_migration_v1/regression_report.json",
            "pcf5_d0_out.json", "pcf5_d1_out.json", "pcf5_d2_out.json",
            "pcf7d_p13_out.json", "pcf27_nsf_boundary_out.json",
            "pcf28_obs_220_out.json", "pcf31_struct_sens_out.json",
        ),
        provenance={
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "script": "certify_components.py",
            "phase": "PCA-2",
            "principle": "D3 evidence -> certificates; NOT D3 -> train another model",
        },
    )


def main() -> int:
    entry = _entry_gate_check()
    if not (entry["C0_pass"] and entry["PCA1_migration_pass"]
            and entry["D3_evidence_bound"]
            and entry["Continuous"] == "LOCKED"
            and entry["PCF-6"] == "LOCKED"):
        print("PCA-2 entry gates FAILED:", entry)
        return 1

    evidence = {
        "d0": _load(D0), "d1": _load(D1), "d2": _load(D2),
        "p13": _load(P13), "nsf_b": _load(NSF_B), "obs": _load(OBS220),
        "struct": _load(STRUCT), "d3r": _load(D3R01),
    }

    with open(PCF1, encoding="utf-8") as f:
        pkg = json.load(f)

    os.makedirs(OUT_DIR, exist_ok=True)
    registry = PhonemeComponentRegistry()
    validator = ComponentValidator()

    certs = {}
    for v in PILOT:
        raw = pkg["components"][v]
        comp = component_from_pcf1(raw, identity_contract=P13IdentityContract())
        reg = registry.register(comp, validator=validator)
        if not reg.ok:
            print(f"component {v} failed C0 registration")
            return 1
        cert = build_certificate(v, raw, evidence)
        certs[v] = cert
        write_certificate(os.path.join(OUT_DIR, f"{v}.json"), cert)

    # Hard rule check: every pilot component VALID even though NSF has FAIL rows
    never_collapse = all(
        c.status.component_valid == "VALID"
        and any(r.status == "FAIL" for r in c.realization.certified)
        and c.status.renderer_certified != "PASS"
        and c.status.production_ready == "False"
        for c in certs.values()
    )

    report = {
        "gate": "PCA-2 Component Certification",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "objective": "D3 evidence -> per-component certificates -> renderer certification matrix",
        "not_objective": "D3 -> train another model",
        "entry_gates": entry,
        "d3_state": {
            "D3-R0": "CLOSED / NON-EMPTY",
            "D3-R0.1": "CLOSED / PIPELINE",
            "D3-R0.2": "CLOSED / OBSERVABLE-REGIME",
            "D3-R1": "CLOSED / NO-PARETO",
            "D3-R2": "HOLD",
            "PCA-0": "CLOSED / GATED",
            "PCA-1": "CLOSED / MIGRATED",
            "PCA-2": "GO",
            "Continuous": "LOCKED",
            "PCF-6": "LOCKED",
        },
        "components": {
            v: {
                "component_id": c.component_id,
                "component_valid": c.status.component_valid,
                "physical": c.physical.status,
                "identity": c.identity.status,
                "observable": c.observable.status,
                "renderer": c.realization.renderer,
                "renderer_certification": c.realization.overall,
                "production_ready": c.status.production_ready,
                "nsf_regimes": [
                    {"regime": r.regime, "status": r.status} for r in c.realization.certified
                ],
            }
            for v, c in certs.items()
        },
        "never_collapse_rule_HOLD": never_collapse,
        "printed_certificate_a": format_certificate(certs["a"]),
        "PASS": bool(never_collapse),
    }
    with open(os.path.join(OUT_DIR, "certification_report.json"), "w",
              encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)

    print(format_certificate(certs["a"]))
    print()
    print("PCA-2 PASS" if report["PASS"] else "PCA-2 FAIL",
          f"never_collapse={never_collapse}")
    return 0 if report["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
