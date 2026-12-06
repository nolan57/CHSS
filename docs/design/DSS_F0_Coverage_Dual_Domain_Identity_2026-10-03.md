# F0 Coverage 80–700 Hz — Dual-Domain Identity Architecture

**Date:** 2026-10-03 · **Status:** **P0 ARCHITECTURE CLOSED** (engineering provisional)  
**Authority plan:** `docs/design/Technical_Plan_for_F0_Coverage_80_to_700_Hz.md`  
**Gates:** `verify_f0_coverage.py` · `verify_f0_evidence_pack.py`  
**Review:** `DSS_F0_Coverage_ThirdParty_Review_Disposition_2026-10-03.md`

### Frozen status tree (P1 closed 2026-10-03)

```text
P0 Dual-Domain Identity          ARCHITECTURE CLOSED

Engineering F0 80–700            PROVISIONAL
  ├── RTF                        OPEN
  └── F0(t) glide                OPEN

P1 Geometry                      CLOSED
  ├── Feasibility / Phase-1      PASS
  ├── P1-4 NSE / P1-5 5-vowel    CLOSED
  ├── Phase-2 Regression         PASS
  ├── P1-6 VOI                   CLOSED
  └── 19→44                      DEFERRED

Perceptual G1-C                   OPEN
```

**Governance:** P1 retarget CLOSED ≠ 19→44 approved. Do not reopen
formants_meas / PCA-R / KLRenderer / GeometryAdapter for residual polish.

### Frozen status tree (updated 2026-10-03)

```text
P0 Dual-Domain Identity          ARCHITECTURE CLOSED

Engineering F0 80–700            PROVISIONAL
  ├─ static F0 tracking          PASS
  ├─ stability                   PASS
  ├─ RTF                         OPEN
  └─ F0(t) glide                 OPEN

P1 Geometry
  ├─ feasibility                 PASS
  ├─ Phase-1 retarget            PASS   (5-D + /u/ polish; mean e1 4.1 / e2 6.1)
  ├─ P1-4 NSE                    PASS/CLOSE (35/35)
  ├─ P1-5 5-vowel                PASS/CLOSE (o = watch item)
  ├─ Phase-2 regression          PASS   (PCA-R · KL · FD↔WG · validity)
  └─ 19→44 inversion             HOLD   (VOI challenger: RETAIN_5D_DEFER)

Perceptual G1-C                   OPEN
```

**Note:** P1 retarget CLOSED ≠ 19→44 authorized. 5-vowel GREEN is not a
19→44 GO. The VOI challenger was one controlled comparison only.

### Frozen status tree (2026-10-03)

```text
P0 Dual-Domain Identity          ARCHITECTURE CLOSED
  AcousticState F0-independent   PASS (Δ=0)
  80–700 static stress           PASS
  old/new causal A/B             PASS (1/5 vs 5/5)
  architecture invariant         PASS

Engineering coverage             PROVISIONAL PASS
  static F0 tracking             PASS (0 octave errors)
  stability                      PASS
  RTF                            OPEN
  F0(t) glide                    OPEN

Geometry                         P1 DR OPEN
  local probe                    0 gain (local route only)
  global feasibility             PASS (88→110–120 Hz)
  formal retarget                OPEN
  → DSS_P1_MidVowel_a44_Retarget_Decision_Record_2026-10-03.md

Perceptual (human G1-C)          OPEN   (do not conflate with the above)
```

---

## 1. Architectural norm (frozen)

> **F0 SHALL NOT determine the representational resolution of phoneme identity.**  
> **Phoneme identity SHALL be represented in a continuous acoustic / transfer-function domain independent of instantaneous F0.**  
> **F0-dependent harmonic realization SHALL be treated as a downstream rendering process.**

This supersedes any workflow that re-discovers formants from a realized harmonic waveform as the identity authority.

---

## 2. Dual-domain object model

```text
                 PHONEME OBJECT
                       │
             ┌─────────┴─────────┐
             ▼                   ▼
       Domain A              Domain B
       AcousticState         RealizationState
       (identity)            (how it sounds)
             │                   │
        H(f) continuous      F0 + LF source
        FormantState         harmonics n·F0
        F1 F2 F3 BW Q        waveform
             │                   │
             └─────────┬─────────┘
                       ▼
                  PERCEPTUAL MIX
                  (human G1-C)
```

| | Domain A | Domain B |
|:--|:--|:--|
| Module | `acoustic_state.py` | `kl_renderer.py` |
| Inputs | a44 geometry | FormantState + F0 + LF |
| Outputs | FormantState, env, sha16 | `AudioBuffer` |
| F0 | **not an input** | 80–700 Hz |
| Identity | authoritative | must not redefine identity |

Runtime path (C++ object model):

```text
Component(+AcousticState) → ExecutionContext → PhonemeTrajectory
    → KLRenderer → AudioBuffer
```

---

## 3. Gates

### Gate A — F0-independent acoustic identity

- Geometry → continuous `H(f)` → FormantState
- Same `identity_sha16` at every F0 (F0 is not an argument)
- F1/F2 basin vs geo-lib `formants_meas` (±200 Hz)

**Result:** PASS (`Gate_A_PASS=true`)  
F1: a 672 · i 562 · u 554 · e 606 · o 638 Hz

### Gate B — F0 realization sweep

- F0 ∈ {80, 100, 120, 150, 200, 300, 400, 500, 600, 700}
- 5 vowels × 10 F0 = **50/50 PASS**
- Checks: finite audio, peak level, F0 tracking (octave-safe), harmonics at n·F0, identity invariants unchanged
- **Does not** require waveform FFT → re-measured F1

**Result (downgraded after third-party review 2026-10-03):**

```text
F0_COVERAGE_80_700_ARCHITECTURE = PASS
F0_COVERAGE_80_700_ENGINEERING  = PROVISIONAL PASS   (RTF + F0(t) glide still open)
F0_COVERAGE_80_700_PERCEPTUAL   = OPEN
F0_COVERAGE_80_700_GEOMETRY     = OPEN               (P1 DR candidate)
```

Evidence pack (review items 1–5): `verify_f0_evidence_pack_out.json`  
Disposition: `docs/reports/DSS_F0_Coverage_ThirdParty_Review_Disposition_2026-10-03.md`

---

## 4. What this fixes at 120 Hz

| Old coupling | New split |
|:--|:--|
| identity ← formant peaks on n·F0 | identity ← continuous H(f) |
| 120 Hz “F1 collapse” as identity FAIL | 120 Hz is a **realization regime** only |
| instrument harmonic-lock treated as physics | instruments are secondary analysis tools |

120 Hz is no longer an input constraint for formant identification.

---

## 5. P1 geometry residual (necessary, not fundamental)

| | GT mid F1 spread | FD / AcousticState |
|:--|--:|--:|
| i/u/e/o | **118 Hz** | **84–88 Hz** |

Local a44 polish (`rq_track_a_p1_geometry_residual.py`) recovered **0 Hz** under a bounded log-area search. Residual needs a full 19→44 re-invert (decision record; `formants_meas` unchanged) or is accepted as Domain-A geometry error.

Even a perfect inversion cannot make an F1 gap of 118 Hz look like two separate peaks when F0=120 (spacing 120 Hz). Domain-B perception at low F0 remains **multi-cue** (F1 for /a/, F2/tilt for mid vowels) plus human G1-C.

---

## 6. Implementation map

| Artifact | Role |
|:--|:--|
| `acoustic_state.py` | Domain A: `FormantState`, `AcousticState`, `gate_a_identity`, `PRINCIPLE` |
| `dss_runtime.AcousticStateRef` | Runtime object-graph handle (C++-expressible) |
| `kl_renderer.py` | Domain B continuous renderer |
| `verify_f0_coverage.py` | Gate A + Gate B |
| `verify_f0_coverage_out.json` | Evidence: **coverage 80–700 PASS** |
| `rq_track_a_p1_geometry_residual.py` | P1 probe (negative local recovery) |

---

## 7. Invariants

1. Renderer FAIL ⇏ Component FAIL.
2. Identity authority = geo-lib `formants_meas` + continuous H(f) state.
3. Waveform peak formants are diagnostic only.
4. No phoneme→WAV; continuous `AudioBuffer` only.
5. Do not retune instruments to force a machine identity pass on harmonic peaks.
