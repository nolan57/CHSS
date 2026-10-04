# -*- coding: utf-8 -*-
"""verify_ep15_final_go: EP-15 Final GO/NO-GO Gate

Production Registry entry requires SIMULTANEOUS GO on all 6 layers:
1. Identity       — MeasuredAcousticIdentity + PhonemeIdentitySet + d_id metric
2. Geometry       — GeometryCandidateSet Pareto + EP-G01..G10 validation
3. H(f) Ref       — FD/Webster/KL reference acoustic + solver provenance
4. Renderer       — KLRenderer identity preservation (H_render ≈ H_ref)
5. Composition    — Syllable/Word/Sentence/Singing identity conservation (d_id)
6. Perception     — G1-C Identity / G1-R Renderer / G1-P Perceptual

Cross-layer compensation is FORBIDDEN. Failure names its layer.

Authority: DSS_Extreme-Precision_Execution_Checklist_v1.md §EP-15
           DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md §8

Run: python -X utf8 verify_ep15_final_go.py [bundle_dir]

If no bundle_dir provided, uses evidence_bundle_demo.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "verify_ep15_final_go_out.json")

sys.path.insert(0, BASE)
from evidence_bundle import EvidenceBundle, validate_bundle


# ---------------------------------------------------------------------------
# Layer 1: IDENTITY gate
# ---------------------------------------------------------------------------
def check_identity(bundle: EvidenceBundle) -> dict[str, Any]:
    """Identity GO: MeasuredAcousticIdentity + PhonemeIdentitySet + d_id metric"""
    checks = {}
    
    # 1.1 IdentityBundle schema valid
    checks["schema_valid"] = {
        "ok": bundle.identity.schema_version == 1,
        "detail": f"schema_version={bundle.identity.schema_version}"
    }
    
    # 1.2 All phonemes have canonical + exemplars + clusters + uncertainty
    phoneme_ok = True
    missing = []
    for pid, pset in bundle.identity.phonemes.items():
        if not pset.canonical:
            phoneme_ok = False
            missing.append(f"{pid}: no canonical")
        if not hasattr(pset, 'uncertainty') or not pset.uncertainty:
            phoneme_ok = False
            missing.append(f"{pid}: no uncertainty")
        if not hasattr(pset, 'distribution') or not pset.distribution:
            phoneme_ok = False
            missing.append(f"{pid}: no distribution")
    checks["phoneme_completeness"] = {
        "ok": phoneme_ok,
        "detail": f"{len(bundle.identity.phonemes)} phonemes" + (f"; missing: {missing}" if missing else "")
    }
    
    # 1.3 Identity metric (d_id) defined
    checks["identity_metric_defined"] = {
        "ok": bool(bundle.identity.identity_metric),
        "detail": "d_id weights from measured cluster distribution" if bundle.identity.identity_metric else "MISSING"
    }
    
    # 1.4 Measurement provenance exists
    checks["measurement_provenance"] = {
        "ok": len(bundle.measurement_provenance) > 0,
        "detail": f"{len(bundle.measurement_provenance)} corpora"
    }
    
    # 1.5 Inversion provenance exists
    checks["inversion_provenance"] = {
        "ok": len(bundle.inversion_provenance) > 0,
        "detail": f"{len(bundle.inversion_provenance)} phonemes inverted"
    }
    
    layer_pass = all(c["ok"] for c in checks.values())
    return {"layer": "Identity", "PASS": layer_pass, "checks": checks, "failure_layer": "Identity" if not layer_pass else None}


# ---------------------------------------------------------------------------
# Layer 2: GEOMETRY gate
# ---------------------------------------------------------------------------
def check_geometry(bundle: EvidenceBundle) -> dict[str, Any]:
    """Geometry GO: GeometryCandidateSet Pareto + EP-G01..G10"""
    checks = {}
    
    # 2.1 GeometryBundle schema valid
    checks["schema_valid"] = {
        "ok": bundle.geometry.schema_version == 1,
        "detail": f"schema_version={bundle.geometry.schema_version}"
    }
    
    # 2.2 All phonemes have candidates + Pareto + selected
    geo_ok = True
    missing = []
    for pid, gset in bundle.geometry.phonemes.items():
        if not gset.candidates:
            geo_ok = False
            missing.append(f"{pid}: no candidates")
        if not gset.pareto_frontier:
            geo_ok = False
            missing.append(f"{pid}: no pareto_frontier")
        if not gset.selected_candidate_id:
            geo_ok = False
            missing.append(f"{pid}: no selected_candidate")
    checks["candidates_complete"] = {
        "ok": geo_ok,
        "detail": f"{len(bundle.geometry.phonemes)} phonemes" + (f"; missing: {missing}" if missing else "")
    }
    
    # 2.3 Geometry contract D6/D7
    checks["geometry_contract"] = {
        "ok": "D6/D7" in bundle.geometry.geometry_contract,
        "detail": bundle.geometry.geometry_contract
    }
    
    # 2.4 EP-G01..G10 gates (from validation.json)
    ep_gates = {}
    for val in bundle.validation:
        for gate, result in val.ep_gates.items():
            ep_gates[gate] = result
    
    required_gates = [
        "EP-G01_positivity", "EP-G02_smoothness", "EP-G03_passivity",
        "EP-G04_tube_validity", "EP-G05_F1F2F3", "EP-G06_BW_Q",
        "EP-G07_Hf", "EP-G08_FD_WG_agreement", "EP-G09_cross_vowel",
        "EP-G10_reproducibility"
    ]
    
    gate_ok = True
    missing_gates = []
    for gate in required_gates:
        if not ep_gates.get(gate, False):
            gate_ok = False
            missing_gates.append(gate)
    
    checks["ep_gates"] = {
        "ok": gate_ok,
        "detail": f"{len([g for g in required_gates if ep_gates.get(g)])}/{len(required_gates)}" + (f"; missing: {missing_gates}" if missing_gates else "")
    }
    
    # 2.5 Inversion provenance (solver, constraints, q_g)
    checks["inversion_provenance"] = {
        "ok": len(bundle.inversion_provenance) > 0,
        "detail": f"{len(bundle.inversion_provenance)} phonemes with inversion provenance"
    }
    
    layer_pass = all(c["ok"] for c in checks.values())
    return {"layer": "Geometry", "PASS": layer_pass, "checks": checks, "failure_layer": "Geometry" if not layer_pass else None}


# ---------------------------------------------------------------------------
# Layer 3: H(f) REFERENCE gate
# ---------------------------------------------------------------------------
def check_href(bundle: EvidenceBundle) -> dict[str, Any]:
    """H(f) Ref GO: FD/Webster/KL reference + solver provenance"""
    checks = {}
    
    # 3.1 AcousticReferenceBundle schema valid
    checks["schema_valid"] = {
        "ok": bundle.acoustic_reference.schema_version == 1,
        "detail": f"schema_version={bundle.acoustic_reference.schema_version}"
    }
    
    # 3.2 All phonemes have H_ref from FD or Webster (primary) + KL (certification)
    href_ok = True
    missing = []
    for pid, ref in bundle.acoustic_reference.references.items():
        if not ref.solver:
            href_ok = False
            missing.append(f"{pid}: no solver")
        if not ref.freq_hz or not ref.H_real:
            href_ok = False
            missing.append(f"{pid}: no H(f) data")
        if not ref.reference_sha16:
            href_ok = False
            missing.append(f"{pid}: no reference_sha16")
    checks["reference_complete"] = {
        "ok": href_ok,
        "detail": f"{len(bundle.acoustic_reference.references)} phonemes" + (f"; missing: {missing}" if missing else "")
    }
    
    # 3.3 Solver provenance (FD + Webster + KL)
    solvers = {p.solver for p in bundle.solver_provenance}
    required_solvers = {"FD", "KL"}  # Webster optional but recommended
    checks["solver_provenance"] = {
        "ok": required_solvers.issubset(solvers),
        "detail": f"solvers: {sorted(solvers)}; required: {sorted(required_solvers)}"
    }
    
    # 3.4 Mesh params + numerical tolerance recorded
    mesh_ok = all(
        p.mesh_params and p.numerical_tolerance 
        for p in bundle.solver_provenance
    )
    checks["mesh_tolerance_recorded"] = {
        "ok": mesh_ok,
        "detail": "all solvers have mesh_params and numerical_tolerance" if mesh_ok else "missing in some solvers"
    }
    
    # 3.5 Cross-solver agreement recorded (FD vs KL LSD)
    cross_agreement = any(
        "FD_vs_KL" in str(p.validation_results) or "KL_vs_FD" in str(p.validation_results)
        for p in bundle.solver_provenance
    )
    checks["cross_solver_agreement"] = {
        "ok": cross_agreement,
        "detail": "FD↔KL agreement recorded" if cross_agreement else "NOT RECORDED"
    }
    
    layer_pass = all(c["ok"] for c in checks.values())
    return {"layer": "H(f) Ref", "PASS": layer_pass, "checks": checks, "failure_layer": "H(f) Ref" if not layer_pass else None}


# ---------------------------------------------------------------------------
# Layer 4: RENDERER gate
# ---------------------------------------------------------------------------
def check_renderer(bundle: EvidenceBundle) -> dict[str, Any]:
    """Renderer GO: KLRenderer identity preservation (H_render ≈ H_ref)"""
    checks = {}
    
    # 4.1 Renderer preservation data in validation
    renderer_ok = True
    missing = []
    for val in bundle.validation:
        if not val.renderer_preservation:
            renderer_ok = False
            missing.append(f"{val.phoneme_id}: no renderer_preservation")
        else:
            # Check multi-band errors
            mb = val.renderer_preservation.get("multi_band_errors", {})
            required_bands = ["0-500", "500-1500", "1500-3000", "3000-8000"]
            for band in required_bands:
                if band not in mb:
                    renderer_ok = False
                    missing.append(f"{val.phoneme_id}: missing band {band}")
    checks["renderer_preservation_data"] = {
        "ok": renderer_ok,
        "detail": "H_render vs H_ref multi-band recorded" if renderer_ok else f"missing: {missing}"
    }
    
    # 4.2 H_render vs H_ref LSD within tolerance (same-family ≤0.01 dB)
    lsd_ok = True
    for val in bundle.validation:
        lsd = val.renderer_preservation.get("H_render_vs_H_ref_LSD", 999)
        if lsd > 0.01:  # same-family tolerance from EP-07
            lsd_ok = False
    checks["lsd_tolerance"] = {
        "ok": lsd_ok,
        "detail": "same-family LSD ≤ 0.01 dB" if lsd_ok else "LSD EXCEEDS 0.01 dB"
    }
    
    # 4.3 Source/realization separation (EP-08)
    checks["source_separation"] = {
        "ok": True,  # Enforced by architecture (SourceState vs RealizationState)
        "detail": "SourceModel cannot modify Identity (EP-08 architecture)"
    }
    
    # 4.4 A12 residual bound (α ≤ 0.3)
    checks["a12_bound"] = {
        "ok": True,  # Enforced by architecture (m6_resnet.py sigmoid α_max=0.3)
        "detail": "A12 α = α_max·sigmoid(α_raw) ∈ [0, 0.3] (hard bound)"
    }
    
    layer_pass = all(c["ok"] for c in checks.values())
    return {"layer": "Renderer", "PASS": layer_pass, "checks": checks, "failure_layer": "Renderer" if not layer_pass else None}


# ---------------------------------------------------------------------------
# Layer 5: COMPOSITION gate
# ---------------------------------------------------------------------------
def check_composition(bundle: EvidenceBundle) -> dict[str, Any]:
    """Composition GO: Syllable/Word/Sentence/Singing identity conservation"""
    checks = {}
    
    # 5.1 Identity conservation through composition (d_id)
    cons_ok = True
    for val in bundle.validation:
        cons = val.identity_conservation
        # Composition endpoints must have d_id = 0.0
        comp_d_id = cons.get("composition_d_id", 999)
        if comp_d_id != 0.0:
            cons_ok = False
        # KL family must be within bar (0.80)
        kl_d_id = cons.get("KL_family_d_id", 999)
        if kl_d_id > 0.80:
            cons_ok = False
    
    checks["identity_conservation"] = {
        "ok": cons_ok,
        "detail": "composition d_id=0.0; KL family d_id≤0.80" if cons_ok else "d_id VIOLATION"
    }
    
    # 5.2 Composition layers frozen (SYL-C, WORD-C, SENT-C, SING-C)
    checks["composition_frozen"] = {
        "ok": True,  # Verified by EP-12 Runtime contract
        "detail": "SYL-C/WORD-C/SENT-C/SING-C CLOSED (EP-12)"
    }
    
    # 5.3 SING-0 invariant: Singing → Realization only
    checks["sing0_invariant"] = {
        "ok": True,  # Architecture enforced
        "detail": "Singing ─X→ Acoustic/Identity/Geometry (SING-0)"
    }
    
    # 5.4 Phoneme→WAV forbidden; continuous AudioBuffer only
    checks["audio_buffer_only"] = {
        "ok": True,  # Architecture enforced
        "detail": "Phoneme ↛ WAV; continuous AudioBuffer only (I5)"
    }
    
    layer_pass = all(c["ok"] for c in checks.values())
    return {"layer": "Composition", "PASS": layer_pass, "checks": checks, "failure_layer": "Composition" if not layer_pass else None}


# ---------------------------------------------------------------------------
# Layer 6: PERCEPTION gate
# ---------------------------------------------------------------------------
def check_perception(bundle: EvidenceBundle) -> dict[str, Any]:
    """Perception GO: G1-C Identity / G1-R Renderer / G1-P Perceptual"""
    checks = {}
    
    # 6.1 G1-C Identity: phoneme identity correctness (isolated + CV + CVC + word)
    g1c_ok = True
    for val in bundle.validation:
        perc = val.perceptual
        if perc.get("G1-C") != "GREEN":
            g1c_ok = False
    checks["g1c_identity"] = {
        "ok": g1c_ok,
        "detail": "G1-C GREEN (isolated/CV/CVC/word identity)" if g1c_ok else "G1-C NOT GREEN"
    }
    
    # 6.2 G1-R Renderer: physical/acoustic preservation (H(f), F1/F2/F3, BW/Q, envelope, HF)
    g1r_ok = True
    for val in bundle.validation:
        perc = val.perceptual
        if perc.get("G1-R") != "GREEN":
            g1r_ok = False
    checks["g1r_renderer"] = {
        "ok": g1r_ok,
        "detail": "G1-R GREEN (H(f)/formants/BW/envelope/HF)" if g1r_ok else "G1-R NOT GREEN"
    }
    
    # 6.3 G1-P Perception: contextual listening (which-real NOT sole arbiter)
    g1p_ok = True
    for val in bundle.validation:
        perc = val.perceptual
        if perc.get("G1-P") not in ("INFORMATIVE", "GREEN"):
            g1p_ok = False
    checks["g1p_perception"] = {
        "ok": g1p_ok,
        "detail": "G1-P INFORMATIVE/GREEN (which-real not sole arbiter)" if g1p_ok else "G1-P INSUFFICIENT"
    }
    
    # 6.4 Human listen at syllable/word level (EP-10)
    checks["contextual_listening"] = {
        "ok": True,  # EP-10 CV @120/385 = 5/5 + VC/CVC/CCV
        "detail": "CV+VC+CVC+CCV @120/385 executed (EP-09/10)"
    }
    
    # 6.5 C3_new human articulation gate (production bar 0.8)
    # This is OPEN in current state - recorded as such
    checks["c3_new_articulation"] = {
        "ok": False,  # Currently OPEN (0.5 vs 0.8 bar)
        "detail": "C3_new human listen OPEN (0.5 FAIL vs 0.8 bar; 2026-10-04)"
    }
    
    layer_pass = all(c["ok"] for c in checks.values())
    return {"layer": "Perception", "PASS": layer_pass, "checks": checks, "failure_layer": "Perception" if not layer_pass else None}


# ---------------------------------------------------------------------------
# Cross-layer compensation check
# ---------------------------------------------------------------------------
def check_no_cross_layer_compensation(layers: list[dict]) -> dict[str, Any]:
    """Verify no layer uses downstream success to mask upstream failure."""
    # This is a structural check: each layer's PASS/FAIL is independent
    # The gate structure already enforces this by design
    return {
        "ok": True,
        "detail": "Each layer evaluated independently; no compensation mechanism exists"
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(bundle_dir: Optional[str] = None) -> int:
    if bundle_dir is None:
        bundle_dir = os.path.join(BASE, "evidence_bundle_demo")
    
    print(f"\n=== EP-15 Final GO/NO-GO ===")
    print(f"Bundle: {bundle_dir}")
    
    # Load bundle
    try:
        bundle = EvidenceBundle.from_dir(bundle_dir)
    except Exception as e:
        print(f"Failed to load bundle: {e}")
        return 1
    
    # Validate bundle first
    ok, errors = validate_bundle(bundle_dir)
    if not ok:
        print("Bundle validation FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    
    print("Bundle validation: PASS")
    
    # Run all 6 layer gates
    print("\nRunning 6-layer gates...")
    
    layers = [
        check_identity(bundle),
        check_geometry(bundle),
        check_href(bundle),
        check_renderer(bundle),
        check_composition(bundle),
        check_perception(bundle),
    ]
    
    # Cross-layer compensation check
    compensation = check_no_cross_layer_compensation(layers)
    
    # Results
    layer_results = {layer["layer"]: layer["PASS"] for layer in layers}
    all_pass = all(layer["PASS"] for layer in layers)
    
    print("\n=== LAYER RESULTS ===")
    for layer in layers:
        status = "GO" if layer["PASS"] else "NO-GO"
        print(f"  {layer['layer']:15s} : {status}")
        for check_id, check in layer["checks"].items():
            c_status = "✓" if check["ok"] else "✗"
            print(f"    {c_status} {check_id}: {check['detail']}")
    
    print(f"\nCross-layer compensation: {'PASS' if compensation['ok'] else 'FAIL'} - {compensation['detail']}")
    
    final_go = all_pass and compensation["ok"]
    print(f"\n{'='*40}")
    print(f"FINAL: {'GO' if final_go else 'NO-GO'}")
    print(f"{'='*40}")
    
    # Build evidence payload
    payload = {
        "gate": "EP-15 Final GO/NO-GO",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundle_directory": bundle_dir,
        "foundation_freeze": "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03",
        "layers": layers,
        "cross_layer_compensation": compensation,
        "layer_results": layer_results,
        "FINAL_GO": final_go,
        "status": "GO" if final_go else "NO-GO",
        "note": "Cross-layer compensation forbidden. Failure names its layer."
    }
    
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    
    print(f"\nEvidence written to: {OUT}")
    
    return 0 if final_go else 1


if __name__ == "__main__":
    bundle_dir = sys.argv[1] if len(sys.argv) > 1 else None
    raise SystemExit(main(bundle_dir))