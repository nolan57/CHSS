# DSS V4.2 — Identity/Geometry Foundation Freeze

**Checkpoint:** 2026-10-03 · **Status:** **FROZEN**  
**Gate:** `DSS_project/verify_runtime_contract_freeze.py` → `verify_runtime_contract_freeze_out.json`  
**Code contract:** `DSS_project/runtime_contract.py`

---

## 1. What is frozen

```text
                    DSS V4.2 Foundation
                           │
          ┌────────────────┼────────────────┐
          │                │                │
       Identity         Geometry         Runtime
          │                │                │
   AcousticState       5-D official      PCA-R objects
   H(f)-based          frozen target     C++ later
          │                │
       P0 CLOSED         P1 CLOSED
```

| Layer | Frozen content |
|:--|:--|
| **Identity** | `AcousticState` on continuous **H(f)** (F0-free); `formants_meas` authority |
| **Geometry** | **5-D** log-area family (official); mid-vowel family a44 |
| **Runtime** | PCA-R object model + `PhonemeObject` composite + invariants I1–I6 |

---

## 2. Problem hierarchy (standing method)

The 120 Hz question decomposes into:

```text
Identity    → continuous H(f) → AcousticState
Realization → F0 + LF → harmonics → waveform
Observable  → measurement / perception
```

**Standing rule:** a formant-looking anomaly at any F0 is first classified into
identity / realization / observability / measurement / perception — **not**
immediately into geometry or `formants_meas` edits.

---

## 3. PhonemeObject + invariants (C++ mapping)

```text
PhonemeObject
  ├── IdentityState       phoneme id · IPA · identity_class
  ├── GeometryState       a19 / a44 · geometry_sha16
  ├── AcousticStateRef    F1/F2/F3 · BW · Q · env_sha16
  ├── SourceState         LF · voicing · noise
  └── RealizationState    F0 / F0(t) · alpha · renderer_id · continuous
```

| ID | Invariant |
|:--|:--|
| **I1** | `AcousticState` **MUST NOT** contain instantaneous F0 |
| **I2** | `RealizationState` **MAY** contain F0 / F0(t) |
| **I3** | `GeometryState` **MUST NOT** redefine frozen identity target |
| **I4** | `IdentityState` **MUST NOT** depend on harmonic-peak observability |
| **I5** | Phoneme ↛ WAV · continuous `AudioBuffer` only |
| **I6** | P1 retarget CLOSED ≠ 19→44 approved |

Python is the reference; C++ must express the same graph and invariants.

---

## 4. Explicitly unresolved (do not collapse into “overall PASS”)

| Thread | Status |
|:--|:--|
| **Engineering F0 80–700** | **RTF+F0(t) + D-RTF ALL MET** (2026-10-03) — grid 10/10 + glide 3/3; B1–B5 including GPU L2 0.042 |
| **G1-C** | **@120 production_ready true (0.8)** · c3_re/natural-register **false (0.4)** · C1 PASS |
| **19→44** | DEFERRED (VOI CLOSED) |
| **oe / yu** | PENDING_GEOMETRY (extension task; does not reopen P1 5-vowel) |

---

## 5. Next phase (closure, not expansion)

### A. Engineering closure
1. **RTF(F0)** across 80–700 — **DONE** (`verify_eng_f0_out.json`)  
2. **Continuous F0(t) glide** — **DONE** (0 octave jumps)  
3. **C++ product RTF bars (D-RTF)** — **CLOSED_ALL_MET** including **B5 GPU L2 0.042** (`verify_cpp_rtf_product_out.json` + `b5_gpu_rtf_out.json`)  
→ Engineering F0 upgraded out of PROVISIONAL for RTF+F0(t)

### B. G1-C
Validate that AcousticState → Realization → 44.1 kHz is **perceptually consistent**
with the acoustic identity contract. `/a/ @ 120` is a key anchor, not the whole set.
Package READY (`verify_g1c_ready_out.json`); human listen is the remaining step.

### C. Runtime / C++ contract
Promote `PhonemeObject` + I1–I6 from Python into the frozen C++ object model
(checklist §56 path). Stop frequent Python structural iteration.

---

## 6. Provenance (long-term discipline)

| Class | Location | Role |
|:--|:--|:--|
| **Repository-tracked evidence** | `DSS_project/*_out.json` + gates | executable proof, committed |
| **External authoritative design docs** | `D:\Docs\SS\docs\` | contracts, freezes, governance |
| **Listening / media** | local only (gitignored) | regeneratable |

Git commit ≠ contract authority. When freezing C++ / PCA-R / G1-C evidence,
record **both** the commit SHA and the external freeze doc path.

---

## 7. Final checkpoint bar

```text
DSS V4.2 — 2026-10-03 Identity/Geometry Foundation Freeze

P0 Dual-domain Identity     ████████████████████ CLOSED
P1 Geometry / 5-D           ████████████████████ CLOSED
19→44                       DEFERRED (VOI CLOSED)
Engineering F0 80–700       ████████████████████ RTF+F0(t) · D-RTF ALL MET (B5 GPU 0.042)
G1-C                        ████████████████░░░░ @120 PASS · natural-reg FAIL 0.4
oe / yu                     PENDING_GEOMETRY
Runtime contract            FROZEN (I1–I6)
```

**Phase shift:** from “searching for the correct representation” →
“validating runtime and perceptual closure on a frozen representation.”
