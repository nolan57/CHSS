# PCA-R Track — Runtime Contract Freeze & Python Alignment

**Date:** 2026-10-03 · **Status:** ACTIVE (independent of PCA-0…3 phoneme track)  
**Authority checklist:** `docs/design/DSS_CPP_Runtime_Object_Model_Freeze_and_Python_Alignment_Execution_Checklist_v1.0.md`  
**Principle:** **Runtime Model First → Python Reference → Verification → C++ last**  
**Gate:** `DSS_project/verify_pca_r.py` **12/12 PASS** (`pca_r_out.json`)

> This track freezes a **language-agnostic** Runtime object model so Python cannot invent object graphs that C++ cannot express.  
> **C++ rewrite is NOT in scope now.** ABI / layout / GPU remain later.

---

## 1. Track map (vs other tracks)

| Track | Role | Relation to PCA-R |
|:--|:--|:--|
| PCA-0/1/2 | Component contract + certificates | **feeds L2** |
| PCA-3 Executable phoneme | Component → trajectory | **feeds L3** |
| **PCA-R** | Runtime object model + lifecycle | **owns L0–L6 skeleton** |
| Track A RQ | F0 regime certification | acceptance, not runtime ABI |
| Track B/C | linguistic / musical | fill R4/R5 objects |

---

## 2. Frozen layering (L0–L6)

```text
L0 External Intent      User / LLM
L1 Linguistic Plan      Lyrics / Score / Controls
L2 Phoneme Components   PhonemeComponent
L3 Execution/Trajectory ExecutionContext · PhonemeState · Trajectory
L4 Speaker/Style        SpeakerProfile
L5 Renderer             Renderer · RendererState
L6 Continuous Audio     AudioBuffer (44.1/48 kHz)
```

**Forbidden:** Phoneme→WAV · Phoneme→standalone renderer · Word/Sentence→wav concat.

---

## 3. Core objects (implemented skeleton)

`DSS_project/dss_runtime.py`:

| Object | Status |
|:--|:--|
| RuntimeContext | ✅ frozen fields |
| RuntimeState (+ ContinuityState) | ✅ snapshot/restore |
| Timeline | ✅ unified ms timeline |
| PhonemeInstance | ✅ registry vs instance |
| ExecutionContext / PhonemeState / Trajectory | ✅ via `phoneme_executable` (PCA-3) |
| Syllable / Word / Sentence / SingingNote | ✅ skeleton fields |
| Renderer / NullRenderer | ✅ protocol |
| SpeakerProfile | ✅ with must-not-change identity |
| AudioBuffer | ✅ continuous only + sha16 |
| Certification | ✅ detached judge records |

**Not in Core (plugin only):** LLM · GAN · NN · KAN · DSP · GPU · vocoder.

---

## 4. Schema / compatibility

`runtime_compatibility.json`:

```text
runtime_schema=1 · component_schema=1 · trajectory_schema=1
renderer_api=1 · observable_schema=1 · certification_schema=1
```

---

## 5. Phase status (checklist §51)

| Phase | Items | Status |
|:--|:--|:--|
| **R0 Contract** | terminology / graph / ownership / lifecycle / timeline / versioning | **FROZEN (v1 semantic)** |
| **R1 Python objects** | 12 core objects | **SKELETON IMPLEMENTED** |
| **R2 Executable phoneme** | /a i u/ + F0 grid | **ALIGNED with PCA-3** (120/385/600 identity; audio 120/385) |
| **R3 Continuous transition** | a→i sample | **SAMPLE PASS** (geometry continuity) |
| **R4 Linguistic** | phoneme→syllable→word→sentence | **SKELETON** (objects only) |
| **R5 Singing** | notes / trajectory | **SKELETON** |
| **R6 Certification** | runtime gates | **RUNTIME-00…06 + CONT sample** |

---

## 6. Gates executed (`verify_pca_r.py`)

| Gate | Result |
|:--|:--|
| RUNTIME-00 object creation | PASS |
| RUNTIME-01 Component→Instance | PASS |
| RUNTIME-02 Instance→State | PASS |
| RUNTIME-03 State→Trajectory | PASS |
| RUNTIME-04 Trajectory→Renderer | PASS |
| RUNTIME-05 continuous AudioBuffer | PASS |
| RUNTIME-06 /a/→/i/ transition | PASS |
| CONT sample (F0/geometry/energy) | PASS |
| FORBID phoneme→wav API | PASS |
| snapshot/restore | PASS |
| schema matrix | PASS |
| linguistic objects present | PASS |

---

## 7. What PCA-R does **not** do

- No C++ code · no ABI freeze  
- No new phoneme inventory expansion  
- No re-open of Continuous / PCF-6  
- No claim that 120 Hz realization is fixed  

---

## 8. Completion definition (from checklist §56)

PCA-R CLOSED when: object model + ownership + lifecycle + timeline + state + versioning frozen, Python reference complete through SingingNote + continuous buffer, regression + snapshot + deterministic mode, evolution protocol, C++ mapping documented.  
**Then** `C++ Runtime implementation = GO` (ABI still separate).

Current: **contract + skeleton + first gates** — track remains **OPEN**.

---

## 9. Artifacts

| Artifact | Path |
|:--|:--|
| Checklist | `docs/design/DSS_CPP_Runtime_Object_Model_Freeze_and_Python_Alignment_Execution_Checklist_v1.0.md` |
| Runtime model | `DSS_project/dss_runtime.py` |
| Compatibility | `DSS_project/runtime_compatibility.json` |
| Gate | `DSS_project/verify_pca_r.py` · `pca_r_out.json` |
| Executable phoneme | `phoneme_executable.py` (PCA-3) |
