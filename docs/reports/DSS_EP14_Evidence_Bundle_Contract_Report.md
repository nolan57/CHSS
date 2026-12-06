# DSS EP-14 Evidence Bundle Contract Report

**Date:** 2026-10-04  
**Status:** COMPLETED  
**Gate:** `verify_ep14_evidence_bundle.py` → `verify_ep14_evidence_bundle_out.json`  
**Evidence:** 9-file evidence bundle with full traceability and hash integrity

---

## 1. Summary

EP-14 Evidence Bundle Contract established and verified. Every PCF / geometry / renderer release must now produce a complete, traceable evidence bundle with 9 required JSON files.

### Verification Result

| Check | Status | Detail |
|-------|--------|--------|
| Bundle creation | PASS | Demo bundle generated from existing artifacts |
| 9 required files present | PASS | manifest, identity, geometry, acoustic_reference, measurement_provenance, inversion_provenance, solver_provenance, validation, hashes |
| Schema version (v1) | PASS | All files schema_version=1 |
| Foundation freeze match | PASS | DSS_V4.2_Identity_Geometry_Foundation_2026-10-03 |
| Hash integrity | PASS | 8/8 files + Merkle bundle hash verified |
| Traceability chain | PASS | component_id → corpus → measurement → inversion → geometry → solver → H(f) → renderer → perceptual |

**Overall: PASS**

---

## 2. Evidence Bundle Structure (9 Files)

| # | File | Schema | Description |
|---|------|--------|-------------|
| 1 | `manifest.json` | v1 | Bundle metadata, component IDs, corpus IDs, file hashes |
| 2 | `identity.json` | v1 | `PhonemeIdentitySet` per phoneme (canonical + exemplars + clusters + uncertainty) |
| 3 | `geometry.json` | v1 | `GeometryCandidateSet` per phoneme (Pareto: formants, smoothness, CSA, F3, passivity, tube validity) |
| 4 | `acoustic_reference.json` | v1 | `H_ref(f)` from FD/Webster/KL solvers (freq, H_real, H_imag, formants, BW/Q) |
| 5 | `measurement_provenance.json` | v1 | Corpus, windows, tool (LPC-parselmouth), rejections, q_g stats |
| 6 | `inversion_provenance.json` | v1 | Solver, constraints, objective weights, q_g, residuals, Pareto method |
| 7 | `solver_provenance.json` | v1 | FD/Webster/KL versions, mesh params, tolerances, validation results |
| 8 | `validation.json` | v1 | EP-G01..G10 gates, identity conservation (d_id), renderer preservation, perceptual |
| 9 | `hashes.json` | v1 | SHA256 of all 8 content files + Merkle bundle hash |

---

## 3. Traceability Chain (Verified)

```
component_id: a
    ↓
corpus: opencpop
    ↓
measurement_tool: LPC-parselmouth-v4
    ↓
inversion_solver: GeometryInversionEngine.v1
    ↓
geometry_candidate: a_cand_001
    ↓
acoustic_solver: FD
    ↓
renderer: kl44
    ↓
validation_result: EP-G01..G10 all PASS, d_id=0.0 (composition), 0.18 (KL family)
```

---

## 4. Bundle Content (Demo)

### Manifest
```json
{
  "bundle_id": "dss-ep14-demo-20261004",
  "schema_version": 1,
  "foundation_freeze": "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03",
  "component_ids": ["a", "i", "u", "e", "o"],
  "phoneme_ids": ["a", "i", "u", "e", "o"],
  "corpus_ids": ["opencpop", "opensinger", "avid"]
}
```

### Identity Bundle
- 5 phonemes (a, i, u, e, o)
- Each with canonical `MeasuredAcousticIdentity` + exemplars + clusters + uncertainty
- Identity metric (d_id) defined with regime bands

### Geometry Bundle
- 5 phonemes with `GeometryCandidateSet`
- Each with Pareto candidates (formants, smoothness, CSA, F3, passivity, tube validity)
- Selected candidate per phoneme
- Contract: "D6/D7 19-node B-spline → GeometryAdapter 44-seg"

### Acoustic Reference
- FD solver references for each phoneme
- Frequency sweep + H_real/H_imag
- Formants, BW/Q, solver version, mesh params, numerical tolerance

### Provenance Files
- **Measurement:** opencpop corpus, LPC-parselmouth-v4, 2829 windows, 24 finals
- **Inversion:** GeometryInferenceEngine.v1, constraints (positivity, smoothness, passivity, tube validity), q_g contribution
- **Solvers:** FD (N_seg=44, dx=0.001, dt=1e-6), KL (N_seg=44, sample_rate=86500), cross-solver agreement recorded

### Validation
- EP-G01..G10 all PASS (positivity, smoothness, passivity, tube validity, formants, BW/Q, H(f), FD/WG agreement, cross-vowel, reproducibility)
- Identity conservation: composition d_id=0.0, KL family d_id=0.18 (bar 0.80)
- Renderer preservation: same-family LSD 0.008 dB, multi-band errors recorded
- Perceptual: G1-C GREEN, G1-R GREEN, G1-P INFORMATIVE

---

## 5. Hash Integrity

### File Hashes (SHA256)
| File | Hash |
|------|------|
| manifest.json | 82c67eca342d29f370c1e4f53dd7f134b2e43bae11a79aaaba39ac66783d0271 |
| identity.json | d65f44028f842606edffcd1c9c587de5709756c9af61ae937d66f0e4291519dc |
| geometry.json | e710c2f9acd97838d3a6ef5b6d934f64c09c64cf3cc6615e78f84ca18b2ce9e0 |
| acoustic_reference.json | 9a26722bc5d91c101a81e6fc5639b3713fc5147957ad3535d6976b5743d9580e |
| measurement_provenance.json | 8d5265f38829540635dd00b35f9f0936a966eacf345f16f8542a060a9b057605 |
| inversion_provenance.json | e327e1d2ea8940a749c70586ab7ab4cefae23758684bca985198ac6c9cc2daf3 |
| solver_provenance.json | 5f12068c6c61597b72c4c0459e0a3bf04144b5bc068f1536ac46bdbe33c43f29 |
| validation.json | 5b3a4e1261d655ffe8b10b9b3f13a6ceb5130ee546691a2250941daf77c83131 |

### Bundle Hash (Merkle Root)
```
bundle_sha256 = SHA256(concat(sorted(file_hashes)))
= c383a9af27b43deadcf1ec278a965952e93bd2e68c1f802aac1536addae33350
```

**Verification:** All 8/8 files match declared hashes; bundle hash verified.

---

## 5. Verification Gate

**Script:** `verify_ep14_evidence_bundle.py`  
**Evidence:** `verify_ep14_evidence_bundle_out.json`

### Checks
- All 9 required files exist ✅
- Schema versions match (v1) ✅
- Foundation freeze matches ✅
- Bundle loads successfully ✅
- Hash integrity verified (8/8 files + bundle hash) ✅
- Traceability chain complete ✅

**Overall: PASS**

---

## 6. Schema Definitions (Key Types)

### Identity Types
```python
MeasuredAcousticIdentity: { phoneme_id, f0_hz, f1_hz, f2_hz, f3_hz, bw1_hz, bw2_hz, bw3_hz, q1, q2, q3, spectral_env_sha16, uncertainty, observation_context }
PhonemeIdentitySet: { phoneme_id, canonical, exemplars[], clusters{}, distribution{}, uncertainty{}, regimes{}, provenance{} }
IdentityBundle: { schema_version, phonemes{}, identity_metric{} }
```

### Geometry Types
```python
GeometryCandidate: { candidate_id, a19_m2[], a44_m2[], objectives{}, constraints{}, q_g, solver_status, provenance{} }
GeometryCandidateSet: { phoneme_id, candidates[], pareto_frontier[], selected_candidate_id, schema_version }
GeometryBundle: { phonemes{}, geometry_contract, schema_version }
```

### Validation Types
```python
ValidationResult: { phoneme_id, ep_gates{}, identity_conservation{}, renderer_preservation{}, perceptual{}, schema_version }
```

---

## 7. Evidence Files

| File | Description |
|------|-------------|
| `evidence_bundle.py` | Contract implementation (schemas, validation, demo bundle) |
| `verify_ep14_evidence_bundle.py` | Verification gate |
| `verify_ep14_evidence_bundle_out.json` | Verification evidence |
| `evidence_bundle_demo/` | Generated demo bundle (9 JSON files) |

---

## 8. Status

| Component | Status |
|-----------|--------|
| Evidence Bundle Contract | **ESTABLISHED v1** |
| Schema Version | 1 |
| Foundation Freeze | DSS_V4.2_Identity_Geometry_Foundation_2026-10-03 |
| Bundle Demo | GENERATED & VERIFIED |
| Traceability | COMPLETE |
| Hash Integrity | VERIFIED |

---

## 9. Next Steps

1. EP-15 Final GO/NO-GO (uses bundle for traceability)
2. Production bundles for actual releases
3. Evidence bundle CI integration

---

**Report Authority:** This report is the current authority for EP-14 Evidence Bundle Contract.  
**Cross-references:** `DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md` §EP-14, `DSS_Extreme-Precision_Execution_Checklist_v1.md` §EP-14