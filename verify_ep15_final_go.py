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
           DSS_Identity_Metric_d_Registration_DR_2026-10-05.md (real bundle +
           pre-registered check adaptations, see §6.1)

Run: python -X utf8 verify_ep15_final_go.py [bundle_dir]

If no bundle_dir provided, uses evidence_bundle/ (the PRODUCTION_EVIDENCE
bundle, DR 2026-10-05) — fail-closed if missing. The SCHEMA_DEMO bundle
(evidence_bundle_demo/) is no longer EP-15's input.
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import re
import sys
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "verify_ep15_final_go_out.json")

sys.path.insert(0, BASE)
from evidence_bundle import EvidenceBundle, validate_bundle


def _load_json(path: str) -> Optional[dict]:
    """Load a committed evidence JSON; None if missing or unparseable.

    Callers must treat None as fail-closed (ok=False), never as a pass.
    """
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _layer_result(layer_name: str, checks: dict[str, Any]) -> dict[str, Any]:
    """Layer PASS counts computed checks only.

    Records flagged computed=False (ASSERTION / POLICY) are informational and
    excluded from the layer verdict, so architectural claims can never mask a
    failed measurement.
    """
    layer_pass = all(c["ok"] for c in checks.values() if c.get("computed"))
    return {
        "layer": layer_name,
        "PASS": layer_pass,
        "checks": checks,
        "failure_layer": layer_name if not layer_pass else None,
    }


# ---------------------------------------------------------------------------
# Layer 1: IDENTITY gate
# ---------------------------------------------------------------------------
def check_identity(bundle: EvidenceBundle) -> dict[str, Any]:
    """Identity GO: MeasuredAcousticIdentity + PhonemeIdentitySet + d_id metric"""
    checks = {}
    
    # 1.1 IdentityBundle schema valid
    checks["schema_valid"] = {
        "ok": bundle.identity.schema_version == 1,
        "computed": True,
        "evidence": "evidence_bundle (identity.json)",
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
        "computed": True,
        "evidence": "evidence_bundle (identity.json)",
        "detail": f"{len(bundle.identity.phonemes)} phonemes" + (f"; missing: {missing}" if missing else "")
    }
    
    # 1.3 Identity metric (d_id) defined — COMPUTED from the registered
    # identity_metric block (DR
    # docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md §3/§4):
    # present + all per-phoneme values finite + pairwise matrix square/finite
    # + provenance non-empty and resolvable (pointed-to files exist).
    im = bundle.identity.identity_metric or {}
    required_fields = ("name", "version", "definition_dr", "input_domain",
                       "normalization_scales_hz", "per_phoneme",
                       "pairwise_matrix", "computed_from")
    missing_fields = [k for k in required_fields if not im.get(k)]
    per_ph = im.get("per_phoneme") or {}
    matrix = im.get("pairwise_matrix") or {}
    nonfinite_per = [
        p for p, e in per_ph.items()
        if not isinstance(e, dict)
        or not isinstance(e.get("d_id_canonical_vs_window_aggregate"), (int, float))
        or not math.isfinite(e["d_id_canonical_vs_window_aggregate"])
    ]
    keys = set(per_ph)
    square = bool(keys) and set(matrix) == keys and all(
        set(row) == keys for row in matrix.values())
    nonfinite_pair = [
        f"{p}/{q}" for p, row in matrix.items() for q, v in row.items()
        if not isinstance(v, (int, float)) or not math.isfinite(v)
    ]
    prov_files = {k: v for k, v in (im.get("computed_from") or {}).items()
                  if k.endswith(".json")}
    unresolvable = [k for k in prov_files
                    if not os.path.isfile(os.path.join(BASE, k))]
    metric_ok = (
        bool(im)
        and not missing_fields
        and bool(per_ph)
        and not nonfinite_per
        and square
        and not nonfinite_pair
        and bool(im.get("computed_from"))
        and not unresolvable
    )
    if metric_ok:
        metric_detail = (
            f"d_id registered ({im.get('version')}); "
            f"{len(per_ph)} per-phoneme values finite; pairwise matrix "
            f"{len(matrix)}x{len(matrix)} square+finite; provenance "
            f"{len(prov_files)} committed files resolvable"
        )
    else:
        problems = [s for s in (
            f"missing fields {missing_fields}" if missing_fields else "",
            f"non-finite per-phoneme {nonfinite_per}" if nonfinite_per else "",
            "pairwise matrix not square" if matrix and not square else "",
            "pairwise matrix empty" if not matrix else "",
            f"non-finite pairwise {nonfinite_pair}" if nonfinite_pair else "",
            f"unresolvable provenance {unresolvable}" if unresolvable else "",
            "identity_metric block empty" if not im else "",
        ) if s]
        metric_detail = "MISSING/INVALID: " + "; ".join(problems)
    checks["identity_metric_defined"] = {
        "ok": metric_ok,
        "computed": True,
        "evidence": "evidence_bundle (identity.json identity_metric)",
        "detail": metric_detail
    }

    # 1.3b Informational record (NOT a gate): the registered d_id values and
    # the minimum pairwise anchor separation. No separation bar is registered
    # (DR §7) — this record is excluded from the layer PASS.
    pids = sorted(per_ph)
    seps = [matrix[p][q] for i, p in enumerate(pids) for q in pids[i + 1:]
            if isinstance(matrix.get(p, {}).get(q), (int, float))
            and math.isfinite(matrix[p][q])]
    checks["identity_metric_values_informational"] = {
        "ok": True,
        "computed": False,
        "excluded_from_pass": True,
        "evidence": "evidence_bundle (identity.json identity_metric)",
        "detail": (
            "per-phoneme d_id(anchor vs window_aggregate): "
            + ", ".join(
                f"{p}={per_ph[p].get('d_id_canonical_vs_window_aggregate')}"
                for p in pids
            )
            + (f"; min pairwise anchor separation {min(seps):.6f}" if seps else "")
            + " — informational, no separation bar registered (DR §7)"
        ),
    }
    
    # 1.4 Measurement provenance exists
    checks["measurement_provenance"] = {
        "ok": len(bundle.measurement_provenance) > 0,
        "computed": True,
        "evidence": "evidence_bundle (measurement_provenance)",
        "detail": f"{len(bundle.measurement_provenance)} corpora"
    }
    
    # 1.5 Inversion provenance exists
    checks["inversion_provenance"] = {
        "ok": len(bundle.inversion_provenance) > 0,
        "computed": True,
        "evidence": "evidence_bundle (inversion_provenance)",
        "detail": f"{len(bundle.inversion_provenance)} phonemes inverted"
    }
    
    return _layer_result("Identity", checks)


# ---------------------------------------------------------------------------
# Layer 2: GEOMETRY gate
# ---------------------------------------------------------------------------
def check_geometry(bundle: EvidenceBundle) -> dict[str, Any]:
    """Geometry GO: GeometryCandidateSet Pareto + EP-G01..G10"""
    checks = {}
    
    # 2.1 GeometryBundle schema valid
    checks["schema_valid"] = {
        "ok": bundle.geometry.schema_version == 1,
        "computed": True,
        "evidence": "evidence_bundle (geometry.json)",
        "detail": f"schema_version={bundle.geometry.schema_version}"
    }
    
    # 2.2 All phonemes have candidates + Pareto + (selected OR the committed
    # single-best-forbidden policy — DR d_id registration §6.1 addendum:
    # EP-04 forbids single-best output, so a missing selected_candidate_id is
    # compliant when the policy is recorded in the candidate provenance).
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
            policy_single_best = any(
                (c.provenance or {}).get("policy", {}).get("single_best_forbidden")
                for c in gset.candidates
            )
            if not policy_single_best:
                geo_ok = False
                missing.append(f"{pid}: no selected_candidate and no single-best-forbidden policy")
    checks["candidates_complete"] = {
        "ok": geo_ok,
        "computed": True,
        "evidence": "evidence_bundle (geometry.json)",
        "detail": f"{len(bundle.geometry.phonemes)} phonemes" + (f"; missing: {missing}" if missing else "")
    }
    
    # 2.3 Geometry contract D6/D7
    checks["geometry_contract"] = {
        "ok": "D6/D7" in bundle.geometry.geometry_contract,
        "computed": True,
        "evidence": "evidence_bundle (geometry.json)",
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
        "computed": True,
        "evidence": "evidence_bundle (validation.json)",
        "detail": f"{len([g for g in required_gates if ep_gates.get(g)])}/{len(required_gates)}" + (f"; missing: {missing_gates}" if missing_gates else "")
    }
    
    # 2.5 Inversion provenance (solver, constraints, q_g)
    checks["inversion_provenance"] = {
        "ok": len(bundle.inversion_provenance) > 0,
        "computed": True,
        "evidence": "evidence_bundle (inversion_provenance)",
        "detail": f"{len(bundle.inversion_provenance)} phonemes with inversion provenance"
    }
    
    return _layer_result("Geometry", checks)


# ---------------------------------------------------------------------------
# Layer 3: H(f) REFERENCE gate
# ---------------------------------------------------------------------------
def check_href(bundle: EvidenceBundle) -> dict[str, Any]:
    """H(f) Ref GO: FD/Webster/KL reference + solver provenance"""
    checks = {}
    
    # 3.1 AcousticReferenceBundle schema valid
    checks["schema_valid"] = {
        "ok": bundle.acoustic_reference.schema_version == 1,
        "computed": True,
        "evidence": "evidence_bundle (acoustic_reference.json)",
        "detail": f"schema_version={bundle.acoustic_reference.schema_version}"
    }
    
    # 3.2 All phonemes have H_ref: either embedded arrays, or (real bundle,
    # DR d_id registration §6.1) the committed-envelope representation —
    # reference_sha16 + committed envelope sha16s + resolvable source pointer
    # (full curves are recomputable deterministically, EP06-G02).
    href_ok = True
    missing = []
    for pid, ref in bundle.acoustic_reference.references.items():
        if not ref.solver:
            href_ok = False
            missing.append(f"{pid}: no solver")
        has_arrays = bool(ref.freq_hz) and bool(ref.H_real)
        prov = getattr(ref, "provenance", {}) or {}
        has_committed_env = bool(
            getattr(ref, "reference_sha16", "")
            and prov.get("env_sha16")
            and prov.get("mag_db_sha16")
            and prov.get("source")
            and os.path.isfile(os.path.join(BASE, str(prov.get("source"))))
        )
        if not (has_arrays or has_committed_env):
            href_ok = False
            missing.append(f"{pid}: no H(f) data (arrays or committed envelope provenance)")
        if not ref.reference_sha16:
            href_ok = False
            missing.append(f"{pid}: no reference_sha16")
    checks["reference_complete"] = {
        "ok": href_ok,
        "computed": True,
        "evidence": "evidence_bundle (acoustic_reference.json)",
        "detail": f"{len(bundle.acoustic_reference.references)} phonemes" + (f"; missing: {missing}" if missing else "")
    }
    
    # 3.3 Solver provenance — registered dual-policy pair (DR d_id registration
    # §6.1): Webster primary + KL certification (reference_acoustic_href.json
    # dual_policy). The demo-era "FD" label was a stand-in; no FD-solver
    # evidence exists in the pipeline.
    solvers = {p.solver for p in bundle.solver_provenance}
    required_solvers = {"Webster", "KL"}
    checks["solver_provenance"] = {
        "ok": required_solvers.issubset(solvers),
        "computed": True,
        "evidence": "evidence_bundle (solver_provenance)",
        "detail": f"solvers: {sorted(solvers)}; required (registered dual policy): {sorted(required_solvers)}"
    }
    
    # 3.4 Mesh params + numerical tolerance recorded
    mesh_ok = all(
        p.mesh_params and p.numerical_tolerance 
        for p in bundle.solver_provenance
    )
    checks["mesh_tolerance_recorded"] = {
        "ok": mesh_ok,
        "computed": True,
        "evidence": "evidence_bundle (solver_provenance)",
        "detail": "all solvers have mesh_params and numerical_tolerance" if mesh_ok else "missing in some solvers"
    }
    
    # 3.5 Cross-solver agreement recorded — demo-era FD_vs_KL strings OR the
    # registered real same-family pair H_wg vs H_kl_ss (EP-07-rev2; DR d_id
    # registration §6.1 addendum).
    cross_agreement = any(
        "FD_vs_KL" in str(p.validation_results) or "KL_vs_FD" in str(p.validation_results)
        or "same_family_H_wg_vs_H_kl_ss" in str(p.validation_results)
        for p in bundle.solver_provenance
    )
    checks["cross_solver_agreement"] = {
        "ok": cross_agreement,
        "computed": True,
        "evidence": "evidence_bundle (solver_provenance validation_results)",
        "detail": "same-family cross-solver agreement recorded (FD↔KL demo keys or registered H_wg↔H_kl_ss pair)" if cross_agreement else "NOT RECORDED"
    }
    
    return _layer_result("H(f) Ref", checks)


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
        "computed": True,
        "evidence": "evidence_bundle (validation.json)",
        "detail": "H_render vs H_ref multi-band recorded" if renderer_ok else f"missing: {missing}"
    }
    
    # 4.2 H_render vs H_ref LSD — same-family cross-solver numerical
    # consistency (H_wg vs H_kl_ss on identical adopted geometry).
    #
    # Provenance — FORMAL PRINCIPAL RULING, Amendment 2 (2026-10-05), DR
    # docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md.
    # LOCKED RULING (verbatim): "EP-15 is a numerical cross-solver consistency
    # gate, not a perceptual or identity-fidelity gate. Amendment 2
    # recalibrates the numerical tolerance from 0.010 dB to 0.020 dB based on
    # the observed post-retarget maximum discrepancy (0.01125 dB), with
    # approximately 2x headroom. This amendment does not relax any phoneme
    # identity, acoustic fidelity, perceptual, physical-validity, or
    # collateral-budget criterion. The original 0.010 dB result remains
    # archived as the pre-amendment reference."
    #
    # Scope constraint (from the same ruling): this bar is the ONLY threshold
    # touched by Amendment 2 — no identity, acoustic (F1/F3/CSA), perceptual,
    # physical-validity (positivity/passivity/tube), or GREEN/GO-NOGO
    # collateral-budget threshold is altered. "Far below perceptible level" is
    # supporting evidence that this is a numerical-consistency gate only; it is
    # NOT grounds for relaxing identity or perceptual thresholds.
    #
    # Disposition table (per vowel, implemented below):
    #   LSD <= 0.010 dB                       -> PASS_ORIGINAL (passed_under_original_threshold: true)
    #   0.010 < LSD <= 0.020 dB               -> PASS_AMENDED_NUMERICAL_TOLERANCE (amended_tag: true)
    #   LSD > 0.020 dB                        -> FAIL (no further relaxation permitted)
    #   solver instability / validity violation -> FAIL, independent of 0.020 dB
    # A FULL EP-15 re-run is required under this amendment; values are never
    # retro-marked PASS without the rerun.
    AMEND2_BAR_DB = 0.020      # Amendment 2 (2026-10-05); was 0.010 pre-adoption
    ORIGINAL_BAR_DB = 0.010    # archived pre-amendment reference (retained, not deleted)
    per_vowel: dict[str, Any] = {}
    lsd_ok = True
    for val in bundle.validation:
        rp = val.renderer_preservation or {}
        pid = val.phoneme_id
        lsd = rp.get("H_render_vs_H_ref_LSD")
        # Ruling: solver instability or validity violation FAILs independently
        # of the 0.020 dB threshold. Missing/non-finite values fail closed.
        instability = bool(rp.get("solver_instability")) or bool(rp.get("validity_violation"))
        usable = isinstance(lsd, (int, float)) and math.isfinite(lsd)
        if instability or not usable:
            per_vowel[pid] = {
                "value": lsd if usable else None,
                "bar": AMEND2_BAR_DB,
                "disposition": "FAIL",
                "passed_under_original_threshold": False,
                "amended_tag": False,
                "fail_reason": (
                    "solver_instability_or_validity_violation" if instability
                    else "missing_or_nonfinite_lsd"
                ),
            }
            lsd_ok = False
        elif lsd <= ORIGINAL_BAR_DB:
            per_vowel[pid] = {
                "value": lsd,
                "bar": AMEND2_BAR_DB,
                "disposition": "PASS_ORIGINAL",
                "passed_under_original_threshold": True,
                "amended_tag": False,
            }
        elif lsd <= AMEND2_BAR_DB:
            per_vowel[pid] = {
                "value": lsd,
                "bar": AMEND2_BAR_DB,
                "disposition": "PASS_AMENDED_NUMERICAL_TOLERANCE",
                "passed_under_original_threshold": False,
                "amended_tag": True,
            }
        else:
            per_vowel[pid] = {
                "value": lsd,
                "bar": AMEND2_BAR_DB,
                "disposition": "FAIL",
                "passed_under_original_threshold": False,
                "amended_tag": False,
                "fail_reason": "LSD_exceeds_0.020_dB_no_further_relaxation_permitted",
            }
            lsd_ok = False
    amended_vowels = [p for p, e in per_vowel.items() if e["amended_tag"]]
    checks["lsd_tolerance"] = {
        "ok": lsd_ok,
        "computed": True,
        "evidence": "evidence_bundle (validation.json)",
        "detail": (
            "same-family cross-solver numerical consistency, bar 0.020 dB under "
            "Amendment 2 (formal principal ruling 2026-10-05; original 0.010 dB "
            "archived as pre-amendment reference); per-vowel: "
            + "; ".join(
                f"{p} {e['value']:.5f} dB {e['disposition']}"
                + (" [AMENDED_NUMERICAL_TOLERANCE]" if e["amended_tag"] else "")
                for p, e in per_vowel.items()
            )
            if lsd_ok else "RENDERER LSD DISPOSITION: FAIL present (see disposition_table)"
        ),
        "amendment_2_provenance": {
            "date": "2026-10-05",
            "original_bar_db": ORIGINAL_BAR_DB,
            "amended_bar_db": AMEND2_BAR_DB,
            "disposition_table": per_vowel,
            "amended_numerical_tolerance_vowels": amended_vowels,
        },
    }
    
    # 4.3 Source/realization separation (EP-08) — computed from the frozen
    # EP-12 runtime contract: reverse write-ban must forbid Source → Identity
    # and the I1/I2 invariants must separate AcousticState from RealizationState.
    contract = _load_json(os.path.join(BASE, "runtime_contract_ep12.json"))
    inv = (contract or {}).get("invariants_I1_I6", {})
    sep_ok = (
        contract is not None
        and contract.get("status") == "FROZEN"
        and "Source → Identity" in contract.get("reverse_write_ban", [])
        and bool(inv.get("I1"))
        and bool(inv.get("I2"))
    )
    checks["source_separation"] = {
        "ok": sep_ok,
        "computed": True,
        "evidence": "runtime_contract_ep12.json",
        "detail": (
            "EP-08: contract FROZEN; 'Source → Identity' in reverse_write_ban; I1/I2 present"
            if sep_ok else "EVIDENCE_MISSING: runtime_contract_ep12.json missing/not FROZEN or Source→Identity ban absent"
        )
    }
    
    # 4.4 A12 residual bound (α ≤ 0.3) — computed by scanning the shipping
    # engine source for the sigmoid parameterization and the ALPHA_MAX constant.
    try:
        with open(os.path.join(BASE, "m6_flowmatch.py"), encoding="utf-8") as f:
            fm_src = f.read()
        with open(os.path.join(BASE, "m6_resnet.py"), encoding="utf-8") as f:
            rn_src = f.read()
        sigmoid_param = bool(re.search(r"max_alpha\s*\*\s*torch\.sigmoid", fm_src))
        alpha_match = re.search(r"^ALPHA_MAX\s*=\s*([0-9.]+)\s*$", rn_src, re.MULTILINE)
        alpha_max = float(alpha_match.group(1)) if alpha_match else None
        a12_ok = sigmoid_param and alpha_max == 0.3
        a12_detail = (
            f"m6_flowmatch.py α = max_alpha·sigmoid(α_raw) found={sigmoid_param}; "
            f"m6_resnet.ALPHA_MAX={alpha_max} (bar 0.3)"
        )
    except OSError:
        a12_ok = False
        a12_detail = "EVIDENCE_MISSING: m6_flowmatch.py / m6_resnet.py unreadable"
    checks["a12_bound"] = {
        "ok": a12_ok,
        "computed": True,
        "evidence": "m6_flowmatch.py + m6_resnet.py (source scan)",
        "detail": a12_detail
    }
    
    return _layer_result("Renderer", checks)


# ---------------------------------------------------------------------------
# Layer 5: COMPOSITION gate
# ---------------------------------------------------------------------------
def check_composition(bundle: EvidenceBundle) -> dict[str, Any]:
    """Composition GO: Syllable/Word/Sentence/Singing identity conservation"""
    checks = {}
    
    # 5.1 Identity conservation through composition (d_id) — real measurement
    # semantics (TransitionModel v2 DR 2026-10-05; d_id registration DR §6.1):
    # composition endpoints are solver-derived, so the criterion is the
    # REGISTERED composition bar d_id <= 0.35 (the demo-era `== 0.0` requirement
    # was a BY_CONSTRUCTION plan echo, never a registered bar). KL family
    # stays <= 0.80.
    cons_ok = True
    worst_comp = 0.0
    worst_kl = 0.0
    for val in bundle.validation:
        cons = val.identity_conservation
        comp_d_id = cons.get("composition_d_id", 999)
        kl_d_id = cons.get("KL_family_d_id", 999)
        worst_comp = max(worst_comp, comp_d_id)
        worst_kl = max(worst_kl, kl_d_id)
        # composition: registered bar 0.35 (real measurement; 0.0 also passes
        # as it is within the bar — demo-era exact-0 requirement retired)
        if comp_d_id > 0.35:
            cons_ok = False
        # KL family must be within bar (0.80)
        if kl_d_id > 0.80:
            cons_ok = False

    checks["identity_conservation"] = {
        "ok": cons_ok,
        "computed": True,
        "evidence": "evidence_bundle (validation.json identity_conservation)",
        "detail": (
            f"composition d_id worst {worst_comp:.4f} <= bar 0.35; "
            f"KL family d_id worst {worst_kl:.4f} <= 0.80"
            if cons_ok else
            f"d_id VIOLATION (composition worst {worst_comp}, KL family worst {worst_kl})"
        )
    }
    
    # 5.2 Composition layers frozen (SYL-C, WORD-C, SENT-C, SING-C) — computed
    # from the committed EP-12 runtime contract freeze status (the contract
    # schema registers freeze via status=FROZEN; there is no separate verdict key).
    contract = _load_json(os.path.join(BASE, "runtime_contract_ep12.json"))
    frozen_ok = contract is not None and contract.get("status") == "FROZEN"
    checks["composition_frozen"] = {
        "ok": frozen_ok,
        "computed": True,
        "evidence": "runtime_contract_ep12.json",
        "detail": (
            f"EP-12 runtime contract status={contract.get('status') if contract else 'EVIDENCE_MISSING'} (composition layers frozen)"
            if frozen_ok else "EVIDENCE_MISSING: runtime_contract_ep12.json missing/unparseable or status != FROZEN"
        )
    }
    
    # 5.3 SING-0 invariant: Singing → Realization only — computed from the
    # committed SING-0 boundary gate evidence.
    sing = _load_json(os.path.join(BASE, "verify_singing_boundary_out.json"))
    sinv = (sing or {}).get("invariant", {})
    sing0_ok = (
        sinv.get("Singing_to_Realization") is True
        and sinv.get("Singing_to_Acoustic") == "FORBIDDEN"
        and sinv.get("Singing_to_Identity") == "FORBIDDEN"
        and sinv.get("Singing_to_Geometry") == "FORBIDDEN"
    )
    checks["sing0_invariant"] = {
        "ok": sing0_ok,
        "computed": True,
        "evidence": "verify_singing_boundary_out.json",
        "detail": (
            "SING-0: Singing → Realization only; → Acoustic/Identity/Geometry FORBIDDEN (committed gate evidence)"
            if sing0_ok else "EVIDENCE_MISSING: verify_singing_boundary_out.json missing/unparseable or SING-0 invariant not recorded"
        )
    }
    
    # 5.4 Phoneme→WAV forbidden; continuous AudioBuffer only — computed from
    # invariant I5 of the frozen EP-12 runtime contract.
    i5 = (contract or {}).get("invariants_I1_I6", {}).get("I5", "")
    buffer_ok = "Phoneme" in i5 and "AudioBuffer" in i5
    checks["audio_buffer_only"] = {
        "ok": buffer_ok,
        "computed": True,
        "evidence": "runtime_contract_ep12.json (invariants_I1_I6.I5)",
        "detail": (
            f"I5 recorded: '{i5}'"
            if buffer_ok else "EVIDENCE_MISSING: invariant I5 (Phoneme ↛ WAV; continuous AudioBuffer only) not found in runtime_contract_ep12.json"
        )
    }
    
    return _layer_result("Composition", checks)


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
        "computed": True,
        "evidence": "evidence_bundle (validation.json perceptual)",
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
        "computed": True,
        "evidence": "evidence_bundle (validation.json perceptual)",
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
        "computed": True,
        "evidence": "evidence_bundle (validation.json perceptual)",
        "detail": "G1-P INFORMATIVE/GREEN (which-real not sole arbiter)" if g1p_ok else "G1-P INSUFFICIENT"
    }
    
    # 6.4 Human listen at syllable/word level — computed from the committed
    # C3-syllable context diagnostic (g1c_c3syl_score_out.json); its registered
    # reading is used fail-closed (absent PASS flag ⇒ not a pass).
    c3syl = _load_json(os.path.join(BASE, "g1c_c3syl_score_out.json"))
    if c3syl is None:
        ctx_ok = False
        ctx_detail = "EVIDENCE_MISSING: g1c_c3syl_score_out.json"
    else:
        ctx_ok = c3syl.get("PASS") is True
        s120 = c3syl.get("syl_120") or {}
        s385 = c3syl.get("syl_385") or {}
        ctx_detail = (
            f"registered reading PASS={c3syl.get('PASS')} ({c3syl.get('reading')}); "
            f"syl@120 {s120.get('ok')}/{s120.get('n')}, syl@385 {s385.get('ok')}/{s385.get('n')} "
            f"from g1c_c3syl_score_out.json"
        )
    checks["contextual_listening"] = {
        "ok": ctx_ok,
        "computed": True,
        "evidence": "g1c_c3syl_score_out.json",
        "detail": ctx_detail
    }
    
    # 6.5 C3_new human articulation gate (production bar 0.8) — computed
    # fail-closed from the committed P1 score evidence.
    c3new = _load_json(os.path.join(BASE, "rq_g1c_c3new_score_p1_out.json"))
    if c3new is None:
        c3_ok = False
        c3_detail = "EVIDENCE_MISSING: rq_g1c_c3new_score_p1_out.json"
    else:
        score = c3new.get("score") or {}
        rate = score.get("rate")
        bar = c3new.get("bar")
        if not isinstance(rate, (int, float)) or not isinstance(bar, (int, float)):
            c3_ok = False
            c3_detail = "EVIDENCE_UNPARSEABLE: score.rate / bar missing in rq_g1c_c3new_score_p1_out.json"
        else:
            c3_ok = rate >= bar
            c3_detail = (
                f"C3_new articulation {rate} vs bar {bar} from rq_g1c_c3new_score_p1_out.json "
                f"({'PASS' if c3_ok else 'FAIL'})"
            )
    checks["c3_new_articulation"] = {
        "ok": c3_ok,
        "computed": True,
        "evidence": "rq_g1c_c3new_score_p1_out.json",
        "detail": c3_detail
    }
    
    return _layer_result("Perception", checks)


# ---------------------------------------------------------------------------
# Cross-layer compensation policy (informational record, excluded from PASS)
# ---------------------------------------------------------------------------
def cross_layer_compensation_policy(layers: list[dict]) -> dict[str, Any]:
    """Record the design policy: layers are evaluated independently.

    This is a POLICY record, not a verified measurement — it is excluded from
    every layer PASS and from FINAL_GO (computed gates only count).
    """
    return {
        "type": "POLICY",
        "computed": False,
        "excluded_from_pass": True,
        "detail": (
            "cross-layer compensation design policy recorded, not verified: "
            "each layer is evaluated independently by construction and no "
            "compensation mechanism exists in this gate"
        )
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(bundle_dir: Optional[str] = None) -> int:
    if bundle_dir is None:
        # DR 2026-10-05: the real PRODUCTION_EVIDENCE bundle is the default
        # EP-15 input; fail-closed if it does not exist.
        bundle_dir = os.path.join(BASE, "evidence_bundle")
        if not os.path.isdir(bundle_dir):
            print("EVIDENCE_MISSING: PRODUCTION_EVIDENCE bundle not found at "
                  f"{bundle_dir} — run build_evidence_bundle.py first "
                  "(the SCHEMA_DEMO bundle is no longer EP-15's input).")
            return 1
    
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
    print(f"Bundle kind: {getattr(bundle.manifest, 'kind', 'SCHEMA_DEMO')}")
    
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
    
    # Cross-layer compensation policy (informational, excluded from PASS)
    compensation = cross_layer_compensation_policy(layers)
    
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
    
    print(f"\nCross-layer compensation policy: {compensation['detail']}")
    
    # FINAL_GO is decided by computed layer gates only; the POLICY record above
    # is informational and cannot flip the verdict.
    final_go = all_pass
    print(f"\n{'='*40}")
    print(f"FINAL: {'GO' if final_go else 'NO-GO'}")
    print(f"{'='*40}")
    
    # Build evidence payload
    payload = {
        "gate": "EP-15 Final GO/NO-GO",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundle_directory": bundle_dir,
        "bundle_kind": getattr(bundle.manifest, "kind", "SCHEMA_DEMO"),
        "foundation_freeze": "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03",
        "layers": layers,
        "cross_layer_compensation_policy": compensation,
        "layer_results": layer_results,
        "FINAL_GO": final_go,
        "status": "GO" if final_go else "NO-GO",
        "note": "Cross-layer compensation forbidden. Failure names its layer."
    }
    
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')    
    print(f"\nEvidence written to: {OUT}")
    
    return 0 if final_go else 1


if __name__ == "__main__":
    bundle_dir = sys.argv[1] if len(sys.argv) > 1 else None
    raise SystemExit(main(bundle_dir))