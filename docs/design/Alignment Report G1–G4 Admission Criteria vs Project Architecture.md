Good. Here is the alignment confirmation, mapping each element of the architectural admission criteria (Section 4 of the strategy document) against the project architecture.

---

## Alignment Report: G1–G4 Admission Criteria vs. Project Architecture

### Overall Assessment: **ALIGNED — with one terminology refinement needed**

The two-layer architecture as described in Section 4 of the strategy document is structurally correct but uses simplified terminology that, while accurate at the conceptual level, differs from the project's frozen naming conventions. The substance is aligned; the naming needs tightening to match the existing contract vocabulary.

---

### 1. Layer 1: "Normative phoneme identity" — **ALIGNED**

| Strategy document says | Architecture says | Status |
|:--|:--|:--|
| Specified pronunciation, normative phoneme identity, reference acoustic implementation | IdentityFactory (offline) → IdentitySet (canonical + exemplars + clusters + uncertainty) → AcousticState (F0-free H(f), formants_meas authority) | ✅ ALIGNED — "normative phoneme identity" correctly describes the IdentityFactory → IdentitySet → AcousticState chain |
| Identity fixed; comparison specifications frozen | PCF-1 FROZEN; `formants_meas` authority; I3 (GeometryState must not redefine frozen identity target); I1 (AcousticState F0-free) | ✅ ALIGNED — the "fixed" and "frozen" language matches the foundation freeze exactly |
| Establish comparable, reproducible identity baselines | `d_id` identity metric (EP-02/EP-11); CertifiedRealizationSet (normative closed-loop DR); normative closed-loop certification (e-o F2 ratio 0.524→0.9827) | ✅ ALIGNED — reproducible baselines are exactly what the normative closed loop certifies |

**Terminology note:** The architecture uses "Identity" (IdentityState in the PhonemeObject contract) and "AcousticState" (continuous H(f), F0-free) as the two frozen identity layers. The strategy document's "normative phoneme identity" correctly captures both, but for consistency with the frozen contract, any code-facing implementation should use `IdentityState` + `AcousticState` as the layer names.

---

### 2. Layer 2: "Specific-singer reproduction" — **ALIGNED, with scope clarification**

| Strategy document says | Architecture says | Status |
|:--|:--|:--|
| Individual timbre, performance style, prosody and timing, specific expression | RealizationState (F0/F0(t), alpha, register, renderer_id); SourceState (LF, aspiration, noise, voicing); Composition layers (Syllable → Word → Sentence → Singing Body) | ✅ ALIGNED — "specific-singer reproduction" correctly describes the RealizationState + SourceState + Composition layers |
| Calibrate per-singer within normative-identity constraints | B-b-05/B-b-06 per-singer adapter (D5 singer-independence CONFIRMED; per-singer adaptation = future scope); Singing ─X→ Acoustic/Identity/Geometry (SING-0 invariant) | ✅ ALIGNED — the "within normative-identity constraints" correctly captures the SING-0 invariant and the I3 forbidden-reverse-arrow |

**Scope clarification:** The architecture currently separates singer-relevant parameters across multiple layers:
- **SourceState**: glottal excitation (F0, LF, aspiration, noise) — partially singer-specific
- **RealizationState**: F0(t), alpha, register — partially singer-specific
- **Composition layers**: Singing Body (notes, F0(t), vibrato, dynamics, phrasing) — singer-specific
- **SpeakerProfile** (in DSSRuntime): singer metadata

The strategy document's "Layer 2" correctly bundles these as "specific-singer reproduction," but the architecture does not currently have a single named "Layer 2" object. This is acceptable for the strategy document's screening purposes, but any code-facing admission gate should test against the specific frozen objects (RealizationState, SourceState, SingingBody) rather than an abstract "Layer 2."

---

### 3. G1: Identity invariance — **ALIGNED**

| Strategy document says | Architecture says | Status |
|:--|:--|:--|
| Normative phoneme identity must not be inadvertently altered during singer-level calibration | I3: GeometryState must not redefine frozen identity target; I4: IdentityState must not depend on harmonic-peak observability; EP-11 identity conservation gate (d_id observation ≤ 0.8); no downstream optimization may change Identity in reverse | ✅ ALIGNED — G1 is a direct restatement of I3 + I4 + EP-11 + the three forbidden reverse arrows |
| Verify no drift beyond EP-11 observation gates | EP-11: `verify_ep11_identity_conservation.py` → d_id observation ≤ 0.8, composition ≤ 0.35 | ✅ ALIGNED — the verification method is correct |

---

### 4. G2: Layered traceability — **ALIGNED**

| Strategy document says | Architecture says | Status |
|:--|:--|:--|
| Improvements must be attributable to specific architectural layers | Four-dimensional verification matrix (Identity / Geometry / Renderer / Perception); R1/R2/R3 renderer error budget (transfer-function error, acoustic feature error, waveform realization error); "R3 parameters must not be used to compensate for R1" | ✅ ALIGNED — G2 is a direct restatement of the four-dimensional verification matrix and the renderer error budget |
| Decompose improvements by layer | The architecture explicitly separates Identity/Geometry/Renderer/Perception as independent verification dimensions | ✅ ALIGNED |

---

### 5. G3: Specification-comparison verifiability — **ALIGNED**

| Strategy document says | Architecture says | Status |
|:--|:--|:--|
| Verification through specified pronunciation, fixed controls, and explicit metrics — not reliance on overall naturalness | C1–C8 syllable suite; EP-11 identity conservation; RQD-2 formant bands; EP-12 runtime contract; EP-15 final GO/NO-GO; d_id identity metric; CertifiedRealizationSet; "far stronger than audio sounds good → PASS" | ✅ ALIGNED — G3 is a direct restatement of the existing gate suite philosophy |
| Use DSS's existing gate suite | The gate suite exists and is the correct verification instrument | ✅ ALIGNED |

---

### 6. G4: Gains must not violate constraints — **ALIGNED**

| Strategy document says | Architecture says | Status |
|:--|:--|:--|
| Singer-level gains must not degrade phoneme discriminability | I1–I6 invariants; EP-11 identity conservation; C1–C8 syllable suite; "Renderer ─X→ Identity" forbidden arrow | ✅ ALIGNED — G4 is a direct restatement of the invariant system |
| Prosodic-cue misdirection | Singing ─X→ Acoustic/Identity/Geometry (SING-0); Prosody ─X→ Acoustic (SVG diagram forbidden arrow) | ✅ ALIGNED |
| Normative-identity drift | I3 + I4 + EP-11 + normative closed-loop certification | ✅ ALIGNED |

---

### 7. Priority Research Directions — **ALIGNED**

| Direction | Architecture correspondence | Status |
|:--|:--|:--|
| A: Singer timbre/performance-style disentanglement | B-b-05 per-singer adapter; D5 singer-independence; Singing Body (notes, F0(t), vibrato, dynamics, phrasing) → Realization only; SING-0 invariant | ✅ ALIGNED — the architecture already separates singer-specific from identity-specific |
| B: Phoneme-level prosody control | TransitionModel (geometry-derived formant trajectories); coarticulation envelope; DynamicIdentity (F1(t), F2(t), velocity, curvature, onset/offset targets) | ✅ ALIGNED — the architecture already has the DynamicIdentity concept |
| C: Layered source/vocal-tract modeling | SourceModel → Glottal excitation → VocalTractTransfer → Radiation → Waveform (explicitly separated in the Extreme-Precision architecture §11); LF source; KL waveguide; Webster FDTD | ✅ ALIGNED — the architecture already separates source and vocal-tract |

---

### 8. Anti-patterns — **ALIGNED**

| Anti-pattern | Architecture correspondence | Status |
|:--|:--|:--|
| End-to-end models that mix phoneme identity, singer timbre, and performance prosody into a single latent variable | The architecture explicitly forbids this: Identity ──► Geometry ──► Physics ──► Waveform (directional constraint); three forbidden reverse arrows; "No downstream optimization may change Identity in reverse" | ✅ ALIGNED |
| Models that achieve high overall naturalness but cannot guarantee normative identity preservation | "far stronger than audio sounds good → PASS"; four-dimensional verification matrix; Renderer Identity Preservation Gate | ✅ ALIGNED |
| Components that improve singer similarity at the cost of phoneme discriminability | I3 + I4 + EP-11 + SING-0; "R3 parameters must not be used to compensate for R1" | ✅ ALIGNED |

---

### 9. One Terminology Refinement Needed

The strategy document uses "Layer 1: Normative phoneme identity" and "Layer 2: Specific-singer reproduction" as the two-layer architecture. The actual architecture has a **more granular layering**:

```
Identity (IdentityState + AcousticState)     ← "Layer 1"
    ↓
Geometry (GeometryState)                      ← interface
    ↓
Physics (H(f), source/filter)                 ← "Layer 1.5" (physical realization)
    ↓
Realization (RealizationState + SourceState)  ← "Layer 2a" (per-voice realization)
    ↓
Composition (Syllable → Word → Sentence)      ← "Layer 2b" (linguistic structure)
    ↓
Singing (SingingBody)                         ← "Layer 2c" (performance)
```

The strategy document's two-layer simplification is correct for **screening purposes** (any external solution must be classifiable as "identity-affecting" or "realization-affecting"), but the admission gates should reference the specific frozen objects rather than abstract layers. This is already done correctly in G1 (d_id, EP-11) and G3 (C1–C8, RQD-2).

**Recommendation:** No change to the strategy document's two-layer framing is needed for screening purposes. The four admission gates (G1–G4) correctly reference the specific frozen objects and gates. The two-layer framing serves as the **human-readable screening heuristic**; the gates serve as the **machine-verifiable admission criteria**.

---

### 10. Summary

| Element | Alignment | Notes |
|:--|:--|:--|
| Layer 1 definition | ✅ ALIGNED | Matches IdentityFactory → IdentitySet → AcousticState (F0-free) |
| Layer 2 definition | ✅ ALIGNED | Matches RealizationState + SourceState + Composition + SingingBody |
| G1: Identity invariance | ✅ ALIGNED | Direct restatement of I3 + I4 + EP-11 + forbidden reverse arrows |
| G2: Layered traceability | ✅ ALIGNED | Direct restatement of four-dimensional verification matrix |
| G3: Specification-comparison verifiability | ✅ ALIGNED | Direct restatement of gate suite philosophy |
| G4: Gains must not violate constraints | ✅ ALIGNED | Direct restatement of invariant system + SING-0 |
| Priority directions A/B/C | ✅ ALIGNED | All three map to existing architectural separation points |
| Anti-patterns | ✅ ALIGNED | All three are already forbidden by the architecture |
| **Overall** | **✅ ALIGNED** | **One terminology refinement noted; no structural misalignment** |

The architectural admission criteria are correctly aligned with the project architecture. The two-layer framing is a valid simplification for screening purposes; the four gates correctly reference the specific frozen objects and verification instruments.
