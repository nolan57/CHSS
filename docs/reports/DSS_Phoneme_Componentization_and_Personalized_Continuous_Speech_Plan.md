# DSS Phoneme Componentization and Personalized Continuous-Speech Technical Plan

> **Status (2026-10-02): ARCHITECTURE RETAINED / EXECUTION RESET.**  
> Authority for frozen contracts and the new execution order:  
> `docs/reports/DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md`.  
> §22–27 below are **superseded** by PCF-* phases in that record. Product architecture (P1–P4, three layers, registry, personalization-as-goal) stands.  
> Third-party review disposition + prior evaluation: `docs/reports/Per_Phoneme_Components_and_Continuous_Speech_Naturalness_QA.md` (appendix).

## 1. Core Architectural Conclusion

### 1.1 Overall Goal

Establish a finite, enumerable, verifiable **personal phoneme component library**:

> **Canonical phoneme base → personalization fine-tuning from reference samples → F0/MIDI/duration/energy drive → continuous inter-phoneme trajectory → final audio**

Core principle:

> **The phoneme component decides "what sound it is", personalization decides "how this person articulates it", and the continuous-speech layer decides "how these sounds are strung together continuously when spoken/sung".**

No longer require a single shared Neural Renderer to learn all of the following simultaneously:

* phoneme identity
* speaker identity
* geometric articulation
* timbre
* F0
* duration
* coarticulation
* continuous speech

### 1.2 Current evidence boundary (2026-10-02)

Architecture vision holds. **Execution conditions do not.** Do not treat §16-style “identity already differentiated into the renderer” as given.

| Layer | State | Evidence |
|:--|:--|:--|
| Control plane / Intervention | **PASS** | ZW P0 Intervention Gate 4/4 |
| Physics / geometry identity | **PASS** | geo-lib vowels; P2 E2; /a-i/ human ABX 6/6 @ 385 Hz |
| Registry | **PASS** | ZW-00 101/101 |
| Zero-word composition | **PARTIAL** | D-A9: 13 words from zero word-level samples; naturalness 3.67/5 < DDSP-SVC |
| Identity through neural renderer | **FAIL** | ZW-V1 merge on C0 and C1 arms; CoreArtic targets flat |
| V1-VOWEL-INVENTORY | **FAIL** | e/o merge (in-inventory coverage hole) |
| Personalization | **NOT RUN** | deferred to PCF-6 |
| Continuous naturalness | **NOT ACCEPTED** | bootstrap from D-A9 words at PCF-7 |

**Frozen reading:** identity holds on the physical/geometry path; it does **not** yet pass stably through neural realization. That gap is the reason for componentization — not evidence against it.

### 1.3 Frozen contracts (summary — full text in the freeze record)

1. **Canonical identity source** = geo-lib + validated formants + physical solver. CoreArtic conditional-mean targets are **not** identity authority.
2. **Context permission model:** context may modify trajectory/texture/F0/duration/energy; must not redefine phoneme identity.
3. **Identity Guard Interface (IG-*)** is mandatory on every realization/adaptation path; implementation (formant / physics-critic / signature / hybrid) stays open.
4. **C1 = Realization Quality Track** (identity recovery removed from C1).
5. **G1-A/B/C split:** routing ≠ acoustic ≠ perceptual identity. G1-A alone never claims identity.
6. **Personalization is a long-term architecture goal**, deferred in execution until identity survives realization.

---

# 2. Three-Layer Architecture

## Layer A — Phoneme Component

This is the system's **identity layer**.

Every language phoneme has a standard component:

```text
Phoneme Component
├── phoneme_id
├── language
├── canonical geometry
├── canonical 6-D acoustic control
├── physical acoustic signature
├── articulation constraints
├── duration range
├── F0-independent identity features
├── renderer binding
└── validation gates
```

For example, for Mandarin:

```text
Mandarin Registry
├── /a/
├── /i/
├── /u/
├── /ə/
├── /o/
├── /y/
├── /m/
├── /n/
├── /ŋ/
├── ...
```

Cantonese uses its own phoneme registry.

### Principle

**The registry is language-level.**

**The component is language × speaker-level.**

That is:

```text
Language phoneme
        ↓
Canonical Component
        ↓
Speaker-adapted Component
```

rather than:

```text
Speaker embedding
        ↓
the network guesses the phoneme by itself
```

---

# 3. Canonical Phoneme Base

This is the "pretraining" of the whole system.

The goal is not to generate a particular person, but first to guarantee:

> **Every phoneme has a canonical, verifiable, interpretable realization.**

For example `/a/`:

```text
/a/
 ├── canonical geometry
 ├── F1 target
 ├── F2 target
 ├── F3 target
 ├── spectral envelope
 ├── articulatory constraints
 └── valid parameter range
```

in which:

### 3.1 Geometry

Comes from the DSS physical vocal-tract model:

```text
phoneme
   ↓
geometry
   ↓
acoustic solver
   ↓
F1/F2/F3 + spectral response
```

### 3.2 6-D acoustic control

Continue using the control system DSS already has, but it must be guaranteed that:

> **6-D control is sensitive to phoneme identity.**

The CoreArtic conditional-mean situation must not recur, where:

```text
/a/ → a44_A
/i/ → a44_B
/u/ → a44_C

but:

R1(a44_A) ≈ R1(a44_B) ≈ R1(a44_C)
```

---

# 4. Speaker Adaptation

This is the core of the entire new system.

## 4.1 Reference Samples Are Not Relearning the Language

The responsibility of the reference samples is:

> **To turn the canonical phoneme into a particular person's phoneme.**

For example:

```text
Canonical /a/
      +
Speaker X reference samples
      ↓
Speaker X /a/
```

yielding:

```text
Speaker X /a/ Component
├── canonical identity
├── speaker geometry offset
├── speaker spectral characteristics
├── speaker glottal characteristics
├── speaker-specific timbre
└── calibrated renderer parameters
```

---

# 5. Fine-Tuning Principle

Recommended approach:

> **Base model frozen + small adaptation**

rather than retraining the whole model for every new speaker.

Priority:

```text
Level 0
Canonical model

Level 1
speaker calibration

Level 2
phoneme-specific adaptation

Level 3
optional renderer adapter

Level 4
full fine-tuning
```

Jumping directly to Level 4 is forbidden by default.

---

# 6. Speaker Adaptation Data Organization

Reference samples should preferably be organized as:

```text
speaker
  └── language
       └── phoneme
            ├── isolated
            ├── word-initial
            ├── word-medial
            ├── word-final
            └── multiple F0
```

For example:

```text
Speaker_X
└── Mandarin
    ├── a
    │   ├── sample_01
    │   ├── sample_02
    │   └── ...
    ├── i
    ├── u
    └── ...
```

Something here is very important:

**Do not treat continuous sentences as unstructured training data right from the start.**

Stage one must be able to answer:

> What does this person sound like when articulating `/a/` in isolation?

---

# 7. Component Data Contract

Recommend freezing the following schema:

```text
PhonemeComponent
├── component_id
├── phoneme_id
├── language_id
├── speaker_id
├── canonical_version
├── geometry
├── acoustic_signature
├── speaker_delta
├── renderer_id
├── adaptation_version
├── reference_manifest
├── calibration_metrics
├── acceptance_status
└── provenance
```

In particular, retain:

```text
canonical_version
adaptation_version
reference_manifest
```

so that in future it is traceable:

> which canonical `/a/` this person's `/a/` was fine-tuned from.

---

# 8. The Repositioned Renderer

The renderer is no longer responsible for deciding:

> "Is this /a/ or /i/?"

but is responsible for:

> **"Given an already-determined /a/ component, how do you generate this person's concrete sound."**

Therefore the input should be something like:

```text
Renderer(
    phoneme_component,
    F0,
    duration,
    energy,
    style,
    local_context
)
```

rather than:

```text
Renderer(
    speaker_embedding,
    text_embedding,
    ambiguous_acoustic_condition
)
```

---

# 9. Engineering Implementation of the Renderer

Not mandated:

```text
/a/ → Renderer_A
/i/ → Renderer_I
/u/ → Renderer_U
```

It is recommended to verify first:

```text
Shared Renderer Backbone
        +
phoneme-specific adapter/head
        +
speaker-specific adaptation
```

That is:

```text
             Shared Backbone
              /    |    \
             /     |     \
           /a/    /i/    /u/
          adapter adapter adapter
```

If the experiment ultimately proves that fully independent renderers have a clear advantage, then allow:

```text
/a/ → Renderer_A
/i/ → Renderer_I
/u/ → Renderer_U
```

But this is an **implementation optimization outcome, not an architectural premise**.

---

# 10. Continuous-Speech Layer

This is the third layer, and the real focus of the next stage.

```text
Component A
     ↓
Renderer
     ↓
Trajectory
     ↓
Component B
     ↓
Renderer
     ↓
Trajectory
     ↓
Audio
```

Continuous speech cannot simply be:

```text
render(/a/)
+
render(/i/)
+
render(/u/)
```

and then concatenate them.

It must generate:

```text
/a/ ───── transition ───── /i/
```

as well as:

```text
/i/ ───── transition ───── /u/
```

---

# 11. Coarticulation Model

Recommended definition:

```text
C(a, b, context, rate, F0)
```

meaning:

> The continuous trajectory from phoneme A to phoneme B.

Controlling at least:

* geometry trajectory
* F1 trajectory
* F2 trajectory
* F3 trajectory
* energy trajectory
* F0 trajectory
* duration
* boundary smoothing

For example:

```text
/a/ canonical
      \
       \
        intermediate trajectory
                       \
                        \
                         /i/ canonical
```

rather than:

```text
/a/ output | hard boundary | /i/ output
```

---

# 12. F0 / MIDI / Prosody Layer

For ordinary speech:

```text
Phoneme sequence
+
F0 contour
+
duration
+
energy
```

For singing:

```text
Phoneme sequence
+
MIDI note
+
note duration
+
velocity
+
F0 trajectory
```

Therefore MIDI and F0 are not responsible for phoneme identity.

They are responsible for:

> **"At what pitch, at what time, and at what dynamics this already-determined phoneme is realized."**

---

# 13. MIDI → F0

In the singing case:

```text
MIDI
 ↓
note pitch
 ↓
base F0
 ↓
vibrato / portamento / expressive deviation
 ↓
F0 trajectory
```

finally:

```text
F0(t)
```

then entering the Renderer.

This makes it possible to completely separate:

> "pitch control"

from:

> "timbre control"

---

# 14. Speech and Singing Share the Same Underlying Layer

Recommended final form:

```text
                 Phoneme Components
                         │
                         ▼
                Speaker Adaptation
                         │
                ┌────────┴────────┐
                │                 │
             Speech            Singing
                │                 │
        F0 + duration       MIDI + F0
                │                 │
                └────────┬────────┘
                         ▼
                Continuous Renderer
                         │
                         ▼
                       Audio
```

This is also a very important long-term value of this route.

---

# 15. Architectural Position After ZW P0

The current ZW P0 conclusions should be retained:

### Verified

```text
Control Plane       PASS
Vowel Identity      PASS at physics layer
Registry            PASS
Intervention        PASS
```

### Currently HOLD

```text
ZW production implementation
```

The reason is not that the ZW concept is wrong, but that:

```text
CoreArtic target
       ↓
R1
```

versus:

```text
R2
```

has obvious information loss between them.

Therefore this problem should not be masked any further by increasing renderer training volume.

---

# 16. How the New Route Handles R2

R2 no longer carries the duty of "learning phoneme identity".

So R2's goal changes to:

> **Texture / realization completion**

rather than:

> phoneme identity recovery.

**Precondition (2026-10-02 freeze):** “already correctly differentiated /a/ /i/ /u/” is **not** true today at the renderer output (ZW-V1 FAIL). PCF-1/2 must first freeze geo-lib identity targets as component authority; PCF-3 then asks the cleaner question **under those targets as inputs**:

```text
"Given frozen geo-lib identity targets,
can the renderer realize them without erasing identity?"
```

If not, the failure is attributable to realization (and to missing/weak IG), not to an undefined component. C1 remains available as the **Realization Quality Track** for texture/fidelity under that precondition.

---

# 17. Recommended Experiment Matrix (RESET)

**PCF-3 first round (only this):**

```text
vowels:   /a/ /i/ /u/
speaker:  canonical only
arms:     Shared backbone
          Shared + phoneme adapter
          Shared + phoneme head
controls: identical data / budget / loss / geo-lib targets / eval
metrics:  M1 identity · M2 holdout · M3 generalization · M4 intervention
```

**Deferred:** multi-speaker personalization matrix, N independent full renderers, MIDI arms.

Speaker A/B personalization arms unlock only after PCF-5 (see §22).

---

# 18. Stage-One Acceptance

Every component must independently pass:

### G1-A / G1-B / G1-C — Identity (split)

```text
G1-A  Routing Identity     component_id == requested phoneme
G1-B  Acoustic Identity    F1/F2 + spectral/physical signature in phoneme basin
G1-C  Perceptual Identity  production-tier ABX PASS
```

**G1-A alone never claims identity.** Requiring for G1-B:

* F1/F2
* spectral envelope
* physical acoustic signature

and for G1-C:

* human ABX

must all retain `/a/ ≠ /i/ ≠ /u/` differences.

### G2 — Speaker adaptation

Requiring:

```text
Canonical /a/
        ↓
Speaker X /a/
```

to approach Speaker X's target significantly without destroying the phoneme identity of `/a/`.

### G3 — Cross-speaker

For Speaker X and Speaker Y:

```text
/a/ identity
     +
different speaker timbre
```

must both be preserved.

### G4 — Replacement

Replacing:

```text
Speaker X /a/
```

should not destroy:

```text
/i/
/u/
```

This directly verifies the value of "componentization".

---

# 19. Continuous-Speech Acceptance

After the single phonemes pass, proceed to:

```text
/a-i/
/i-u/
/u-a/
```

then:

```text
/a-i-u/
/u-a-i/
/i-a-u/
```

checking:

### C1

Phoneme identity is preserved.

### C2

F1/F2 trajectory is continuous.

### C3

No click / discontinuity.

### C4

No obvious phoneme-boundary splicing feel.

### C5

F0 is continuous.

### C6

Duration is controllable.

### C7

Energy trajectory is continuous.

---

# 20. Final Speaker Adaptation Gate

A speaker should not use:

> "model training complete"

as the completion criterion.

Instead there should be:

```text
Speaker Component Gate

/a/ PASS
/i/ PASS
/u/ PASS
...
```

after all required phonemes pass:

```text
Speaker Component Library = READY
```

and only then proceed to continuous speech.

---

# 21. Language Extension

One of the biggest advantages of this architecture is:

**The language itself provides a finite component registry.**

So the extension order can be:

### Mandarin

```text
vowels
 ↓
nasals
 ↓
stops
 ↓
affricates
 ↓
fricatives
 ↓
remaining allophones
```

### Cantonese

Establish separately:

```text
Cantonese Registry
```

The following must not be directly assumed:

```text Mandarin Component == Cantonese Component
```

But the following can be shared:

```text
Renderer backbone
physical primitives
adaptation mechanism
trajectory engine
```

In this way:

```text
Language-specific Component
+
Shared acoustic engine
```

becomes possible.

---

# 22. Execution Checklist (RESET — PCF track)

> Superseded phases ZW-A…H are replaced by **PCF-*** (see freeze record §3).  
> Do **not** execute the 3×3×3 personalization matrix, independent-per-phoneme renderers, or MIDI expansion until PCF-5 passes.

## PCF-0 — Architecture Freeze

**DONE** — `DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md`

* [x] Component = sole identity source (P1)
* [x] Renderer must not redefine identity (P3)
* [x] F0/MIDI not responsible for identity (P4 / §12)
* [x] Context permission model frozen
* [x] Identity Guard Interface frozen (IG-1..4 candidates)
* [x] Canonical target source locked (geo-lib; CoreArtic demoted)
* [x] C1 re-scoped to Realization Quality Track
* [x] G1-A/B/C identity gate split
* [x] Phase namespace PCF-* (no collision with ZW-00..25 / R0-R2)

---

## PCF-1 — Canonical /a i u/ Freeze

Package **existing** geo-lib + physics evidence; do not rebuild from scratch.

* [x] Extract geo-lib /a i u/ (+ inventory e/o targets) into `CanonicalPhoneme` schema — `DSS_project/pcf1_canonical_phonemes.json`
* [x] Bind D6/D7 geometry contract + physical signature fields (a19 + a44 + formants_meas)
* [x] Formant targets in relative/log space (A2 lesson) — `relative_targets.log_F1/log_F2`
* [x] Physics-path KL render samples (F0=120/385 × a/i/u) — `pcf1_canon_*.wav`
* [ ] Human ABX sign-off on frozen canonical set (existing 6/6 evidence referenced; not re-run)
* [x] Canonical component freeze artifact + provenance

**Gate: G1-B library pairwise — 10/10 inventory pairs PASS (≥80 Hz gap).**  
**KL envelope probe (independent of identity authority): F1-a-max holds; F2-order instrument-limited on raw KL — recorded, does not redefine identity.**

Evidence: `DSS_project/pcf1_canonical_freeze_out.json` · `pcf1_canon_kl_formants_out.json`

---

## PCF-2 — Geo-lib Target Lock

* [x] Identity targets enter component schema as **authority** (`identity_source.authority = geo-lib`)
* [x] CoreArtic outputs demoted to estimator/interpolator only (`coreartic_role = estimator_only`)
* [x] V1-VOWEL-INVENTORY coverage recorded (e/o separate: a-e 96 Hz, e-o 153 Hz, …)
* [x] Target-source provenance fields mandatory (`canonical_version=pcf1-geo-lib-2026-10-02`)

---

## PCF-3 — Narrow Renderer Pilot

Canonical speaker only. Not 3×3×3.

* [x] Arms: R0 shared backbone / R1 shared + phoneme adapter / R2 shared + phoneme head
* [x] Same data · same budget · same loss · same geo-lib targets · same eval
* [x] **M1** identity (F1/F2 peaks on predicted canonical vowels) — **FAIL all arms** (F1-a-max + F2-order not met)
* [x] **M2** holdout — **PASS all arms** (2.477 / 2.476 / 2.513 ≤ 2.658 abort bar)
* [x] **M3** generalization (F0 120→385) — does not repair identity
* [x] **M4** intervention — R0/R1 ignore a44 swap; **R2 peaks move** (sensitivity ≠ identity)

**Gate: M1–M4 all PASS → unlock PCF-6. Else branch; do not scale.**

### PCF-3 result (2026-10-02) — BRANCH, do not scale personalization

| Arm | M2 holdout | M1 G1-B | M4 a44-sensitivity | mel Δ a–i / a–u |
|:--|:--|:--|:--|:--|
| R0 shared | 2.477 PASS | FAIL | no | ~0.07 |
| R1 +adapter | 2.476 PASS | FAIL | no | ~0.02–0.08 |
| R2 +head | 2.513 PASS | FAIL (wrong order) | **yes** | ~0.33–0.48 |

**Reading:** identity does **not** survive pure-L1 realization even with geo-lib targets as inputs and phoneme-specific capacity. Fidelity is not the blocker. R2 is the only arm with clear a44 sensitivity and large mel separation — but the formant basin is wrong.

**Branch options (freeze §3.3):** (A) IG-1 formant-pull / target injection under realization-quality C1 · (B) REC-K1 split + C1(b) · (C) IG-2 physics-critic · (D) identity stays on geometry plane; renderer = texture-only with IG ABORT.

Evidence: `DSS_project/pcf3_pilot_train.py` · `pcf3_pilot_out.json` · `pcf3_{r0,r1,r2}_renderer.pt`

---

## Branch A (2026-10-02) — R2 + IG-1 formant pull — **PARTIAL**

Single factor vs PCF-3 R2: add REC-K2 soft-centroid pull (λ_form=25, fixed F1 250–800 / F2 1100–2000).

| Instrument | Result |
|:--|:--|
| **IG-1 soft centroid** (training) | **F1_a_max PASS** — a 642.5 vs 644.6, i 498 vs 490, u 476 vs 462 (F1 almost on target) |
| IG-1 F2 | **FAIL order** — i 1587/1593 excellent; a 1175/1494 short; u 1544/1306 high (i>u>a) |
| Peak-picker M1 (independent) | FAIL (A5 different instrument); mel Δ ↑ 0.55/0.69/0.36 vs PCF-3 R2 |
| M2 holdout | **ABORT 2.7966 > 2.6581** — contrast cost (A1) |
| M4 | a44 sensitivity retained |

**Reading:** IG-1 can steer F1 identity onto the R2 scaffold (the PCF-3 sensitivity is real and steerable). F2 remains incomplete; fidelity abort is the registered tradeoff. Same family as C1 REC-K2 PARTIAL, but F1 centroids now land essentially on geo-lib targets.

**Next single-factor options:** A2 λ_form rebalance (recover fidelity, keep F1) · D identity-on-geometry + IG as acceptance-only guard · C IG-2 physics critic. C1(a) still forbidden (abort hit).

Evidence: `DSS_project/pcf3b_r2_ig1_train.py` · `pcf3b_r2_ig1_out.json` · `pcf3b_r2_ig1_renderer.pt`

---

## A2 (2026-10-02) — λ_form rebalance **λ=10** — IG-1 only; **A5 independent FAIL**

Single factor vs Branch A (λ=25): lower formant-pull weight only.

| Gate | Branch A λ=25 | **A2 λ=10** | PCF-3 R2 pure L1 |
|:--|:--|:--|:--|
| M2 holdout | 2.797 ABORT | **2.583 PASS** | 2.513 PASS |
| IG-1 F1_a_max | PASS | **PASS** | FAIL |
| IG-1 F2_order | FAIL | **PASS** | FAIL |
| Peak-picker M1 | FAIL | FAIL | FAIL |
| **A5 env_formants (NSF audio)** | — | **FAIL** | FAIL |

**IG-1 centroids vs geo-lib (training instrument):** a 643/645 · i 496/490 · u 471/462 (F1); F2 also on-target.

**A5 independent (ZW-V1 env_formants on NSF audio):** FAIL — e.g. F0=120 peaks a 312/740 · i 475/627 · u 469/639 (F1(a) not max; F2 cluster).

**Root cause (registered):** IG-1 optimizes **energy-weighted soft centroid in fixed windows**, which matches geo-lib F1/F2, but the envelope has **no corresponding local maxima** (mel peaks a212/i241/u299). Training estimator ≠ acceptance estimator (A5) at the mechanism level.

**Claim:** A2 is **NOT production-accepted**. Identity still does not survive independent ZW-V1.

**Standing architecture = D** (identity on geometry/physics — already PASS). Neural renderer = texture/realization + IG ABORT. PCF-6 stays locked.

Evidence: `pcf3b_r2_ig1_train.py --lambda_form 10` · `pcf3c_a2_lam10_out.json` · `pcf4_a2_zwv1_indep.py` / `pcf4_a2_zwv1_indep_out.json` · `pcf4_a2_mel_vs_nsf_diag.json`

---

## PCF-4 — Identity Guard Integration

* [ ] IG-* wired on pilot outputs (at least IG-1 or IG-3; IG-2 optional)
* [ ] ABORT path: identity degradation > threshold rejects render / adaptation
* [ ] Independent-instrument rule (A5): training estimator is not sole acceptance

---

## PCF-5 — Production-tier ZW-V1

* [ ] G1-B machine on pilot winner (CoreArtic **and** geo-lib input modes)
* [ ] G1-C human ABX production form
* [ ] V1-VOWEL-INVENTORY in-inventory coverage
* [ ] Intervention Gate worded criterion

---

## PCF-6 — Speaker Adaptation *(deferred until PCF-5)*

Long-term architecture goal; not current work.

* [ ] Few-shot reference samples (not large corpus by default)
* [ ] Base frozen + small adaptation (L0–L3; L4 forbidden by default)
* [ ] IG mandatory throughout fine-tune
* [ ] G2/G3 numeric bars + speaker-disjoint holdout
* [ ] G4 replacement: swap Speaker X /a/ must not destroy /i/ /u/

---

## PCF-7 — Continuous Composition *(after PCF-5/6)*

Bootstrap from D-A9 13-word evidence; do not start from empty /a-i/ chains.

* [ ] Trajectory / coarticulation on control plane first (geometry interpolation)
* [ ] C1–C7 continuous acceptance with numeric continuity bars
* [ ] Context permission model enforced (no identity substitution)
* [ ] Prosody / F0 / duration / energy
* [ ] MIDI/singing remains deferred

---

## Deferred (not cancelled)

* large-scale personalization matrix
* massive phoneme expansion
* full independent renderer per phoneme
* MIDI / singing expansion
* large-scale personalization corpus training

## Historical note

Original Phase ZW-A…H text (architecture freeze items, canonical base, speaker adaptation, renderer matrix, continuous, prosody, MIDI, language extension) is **conceptually retained** in sections 2–21 but **re-ordered and gated** by PCF-*. Do not execute that checklist as written.

---

## Phase ZW-B — Canonical Base

* [ ] Establish `/a/`
* [ ] Establish `/i/`
* [ ] Establish `/u/`
* [ ] geometry calibration
* [ ] 6-D control calibration
* [ ] R1 acoustic verification
* [ ] F1/F2/F3 verification
* [ ] physical signature verification
* [ ] human ABX
* [ ] canonical component freeze

**Gate: all 3 vowels PASS.**

---

## Phase ZW-C — Speaker Adaptation

* [ ] Collect speaker reference samples
* [ ] phoneme alignment
* [ ] Build the isolated phoneme subset
* [ ] Build the contextual subset
* [ ] Freeze the canonical base
* [ ] Train speaker calibration
* [ ] Train the phoneme-specific adapter
* [ ] Retain the holdout
* [ ] Run the cross-speaker evaluation

**Gate: speaker adaptation must not destroy phoneme identity.**

---

## Phase ZW-D — Renderer

Compare:

```text
R0 Shared
R1 Shared + phoneme adapter
R2 Shared + phoneme head + speaker adapter
```

* [ ] Identical training set
* [ ] Identical holdout
* [ ] Identical training budget
* [ ] Identical evaluation metrics
* [ ] canonical identity
* [ ] speaker similarity
* [ ] spectral error
* [ ] F1/F2
* [ ] human ABX
* [ ] stability

Only if the evidence shows it is necessary:

* [ ] Full independent renderer

---

# 23. Phase ZW-E — Continuous Trajectory

* [ ] `/a→i/`
* [ ] `/i→a/`
* [ ] `/a→u/`
* [ ] `/u→a/`
* [ ] `/i→u/`
* [ ] `/u→i/`
* [ ] three-phoneme chain
* [ ] geometry interpolation
* [ ] F1/F2 trajectory
* [ ] F0 trajectory
* [ ] energy trajectory
* [ ] duration
* [ ] boundary continuity
* [ ] coarticulation

---

# 24. Phase ZW-F — Speech Prosody

Input:

```text
phoneme sequence
+
duration
+
F0
+
energy
```

Verify:

* [ ] declarative sentence
* [ ] question
* [ ] phrase boundary
* [ ] different speaking rates
* [ ] different F0 contours
* [ ] continuous naturalness ABX/MOS

---

# 25. Phase ZW-G — Singing / MIDI

Input:

```text
phoneme sequence
+
MIDI
+
F0 refinement
+
duration
+
velocity
```

Verify:

* [ ] sustained vowel
* [ ] vowel transition
* [ ] consonant onset
* [ ] note transition
* [ ] vibrato
* [ ] pitch glide
* [ ] note boundary
* [ ] phrase-level naturalness

---

# 26. Phase ZW-H — Language Extension

Only after the Mandarin three-element route passes:

* [ ] Extend Mandarin vowels
* [ ] nasals
* [ ] stops
* [ ] affricates
* [ ] fricatives
* [ ] Cantonese registry
* [ ] Cross-language shared renderer verification

---

# 27. The Most Important Stop Conditions

When any of the following occurs, do not keep piling on data and do not keep expanding the phoneme inventory:

### STOP-1

```text
Canonical component
```

itself cannot produce stable phoneme differences.

→ Return to physics/geometry.

### STOP-2

```text
Canonical → Speaker adaptation
```

causes phoneme identity to disappear.

→ Return to the adaptation constraint.

### STOP-3

The renderer again produces:

```text
/a/ ≈ /i/ ≈ /u/
```

→ Continuing to brute-force it with more training volume is not allowed; check conditioning / loss / target source.

### STOP-4

All single phonemes are correct, but:

```text
/a/ + /i/
```

is unnatural.

→ The problem has officially moved to trajectory/coarticulation; do not modify component identity anymore.

### STOP-5

MIDI/F0 are correct but the timbre varies abnormally.

→ Check the prosody/timbre decoupling rather than retraining phoneme identity.

---

# 28. Final DSS Architecture

The final form can be:

```text
                         LANGUAGE
                            │
                            ▼
                    Phoneme Registry
                            │
                            ▼
                  Canonical Components
                            │
                 ┌──────────┴──────────┐
                 │                     │
          Physical Identity       Canonical Renderer
                 │                     │
                 └──────────┬──────────┘
                            │
                    Reference Samples
                            │
                            ▼
                  Speaker Adaptation
                            │
                            ▼
               Speaker Phoneme Components
                            │
                            ▼
                     Renderer Engine
                            │
             ┌──────────────┼──────────────┐
             │              │              │
            F0           Duration        Energy
             │              │              │
             └──────────────┼──────────────┘
                            │
                         MIDI*
                            │
                            ▼
                Coarticulation / Trajectory
                            │
                            ▼
                    Continuous Audio
```

`* MIDI` is mainly for singing / musical control scenarios.

---

## Final Architectural Principles

I suggest settling this round of discussion into four DSS architectural principles:

**P1 — Identity is Component-owned**

> Phoneme identity belongs to the Phoneme Component, not to the Neural Renderer.

**P2 — Reference is Adaptation**

> The main role of the reference samples is to adapt the canonical phoneme into a particular person's articulation, not to relearn the language's phoneme system.

**P3 — Renderer is Realization**

> The Renderer is responsible for realizing an already-determined personal phoneme component as concrete sound; it is not responsible for re-deciding what the phoneme is.

**P4 — Naturalness is Trajectory-owned**

> Continuous-speech naturalness comes mainly from inter-phoneme trajectory, coarticulation, F0, duration, energy, and MIDI/prosody control, rather than stuffing all naturalness problems back into the phoneme Renderer.

**P5 — Acceptance owns truth (A5 addendum 2026-10-02)**

> Optimization proxy ≠ physical observable ≠ perceptual acceptance. Every production gate runs at least one **independent** estimator outside the training loop, after parameters are frozen.

Three-word form:

> **Component owns identity. Renderer owns realization. Acceptance owns truth.**

Once these five are frozen, ZW is no longer "adding one more model in order to fix R2's averaging," but becomes a more complete **personal articulation componentization infrastructure**: first obtain a finite, verifiable answer to "how this person articulates each phoneme," then solve "how these phonemes connect naturally."

---

## D-ladder (post-A5 execution)

Identity must survive realization **and** independent acceptance (`env_formants` + ZW-V1):

```text
D0  Physical → NSF baseline
D1  Physical + neural residual
D2  D1 + IG-3 post-render abort guard
D3  D2 + peak-aware loss   (research only if D1/D2 fail)
```

### D3 result (2026-10-02) — **mechanism confirmed**

Single-factor: soft-centroid (τ=0.25, A2 family) vs **peak-aware** (τ=0.05). Same R2Head / data / λ=10 / budget. Acceptance = **independent `env_formants` on NSF**.

| Arm | M2 holdout | A5 F1 (a/i/u) | F1_a_max |
|:--|:--|:--|:--|
| centroid | 2.627 PASS | 318 / 477 / 469 | **FAIL** |
| **peak** | 2.679 ABORT (marginal) | **688 / 424 / 396** | **PASS** |

**Mechanism:** soft-centroid proxy can satisfy training while output lacks resonance peaks. Sharp peak loss **puts identity into the independent instrument**. Supports D3 hypothesis: problem is not renderer capacity alone — the loss must constrain peak structure.

**Caveat:** peak arm marginally fails fidelity abort (2.679 > 2.658). **Not** promoted to P1.3; not P3-B unlock; continuous LOCKED.

**Formal grading (2026-10-02):**

```text
D3 mechanism hypothesis       CONFIRMED
D3 peak-aware research arm    CLOSED / informative
D3 production promotion       NO
P1.3 IG-3                     CLOSED / unchanged
P3-B                          DEFERRED / unchanged
P4-B                          OPEN / PARTIAL
Continuous Speech             LOCKED
```

**Design principle (retained):** renderer/texture losses must not chase only windowed energy centroids; they must **directly constrain resonance-peak identity**. A5 `env_formants` stayed independent — stronger than re-tuning P1.3.

**Not claimed:** “peak-aware is better than centroid.” Only: it targets the right structure; cost is fidelity slightly over budget at λ=10.

Evidence: `pcf18_d3_peak_loss.py` · `pcf18_d3_out.json`

### D3-R1 λ sweep (2026-10-02) — **no Pareto region**

Pre-registered λ ∈ {2.5, 5, 10, 15, 20}; peak loss / R2Head / data / A5 / thresholds frozen.

| λ | M2 | A5 F1_a_max | basin | Pareto |
|:--|:--|:--|:--|:--|
| 2.5 | 2.576 PASS | FAIL | FAIL | No |
| 5 | 2.601 PASS | FAIL | FAIL | No |
| **10** | 2.687 **ABORT** | **PASS** | **PASS** | No |
| 15 | 2.717 ABORT | FAIL | FAIL | No |
| 20 | 2.796 ABORT | FAIL | FAIL | No |

**Boundary:** under current R2Head / data / capacity, **peak-aware identity and fidelity are irreducibly traded off**. Identity only at λ=10 (fidelity over budget); fidelity only at λ≤5 (identity gone).

Evidence: `pcf19_d3r1_lambda_sweep.py` · `pcf19_d3r1_out.json`

### D3-R1 CLOSE (2026-10-02) — **no λ tuning further**

```text
D3 mechanism hypothesis       CONFIRMED
D3-R1 λ sweep                 CLOSED
Pareto-feasible λ             NONE (pre-registered set)
Peak-aware production         NO
Current R2Head capacity       INSUFFICIENT
```

**Wording (precise):** under current R2Head / data / capacity / loss family there is an **observable identity–fidelity trade-off**; the pre-registered λ sweep found **no Pareto-feasible operating point**. Do **not** claim a theoretically irreducible trade-off — capacity / data / architecture degrees of freedom remain unexcluded (R2Head width/depth, phoneme-conditioned capacity, speaker diversity, peak-reliable supervision, explicit resonance representation, peak-aware auxiliary branch, physics/renderer coupling).

**λ = 7/8/9/11… forbidden** until architecture/capacity/data is redefined.

**D3-P1 — Resonance-Peak Identity Constraint (project principle):**

> Renderer optimization losses must constrain identity-relevant resonance structure observable on the independent rendering chain. Windowed energy centroids alone are insufficient as an identity-preserving training objective. Independent A5 acceptance remains authoritative.

**Roadmap freeze:**

```text
D3 CONFIRMED → D3-R1 NO PARETO → λ-tuning STOP
                     ↓
         capacity / data / architecture research
                     ↓
P3-B contract evaluation · P4-B OPEN · Tracker STOP · Continuous LOCKED
```

P3-B does **not** wait on D3-R1 (different gate). Next renderer research = expressivity (capacity → data → architecture), always judged by independent A5.

### P3-B B2 first measurement (2026-10-02)

| Set | F1 offset | env Δ (tilt-removed) | loudness-only | B1 IG-3 |
|:--|:--|:--|:--|:--|
| train s11 | **23.6 Hz** | 0.153 | 0 | PASS |
| holdout s14 | 12.1 Hz | 0.115 | 0 | PASS |

Repeatability (F1 offset std across F0): s11 i/a **34.7 / 36.5 Hz** (noisy); u stable.

**Verdict:** B1 **PASS** · B2 **OPEN** (holdout below provisional F1 bar; repeatability not clean) · B3 measured, bars pending · **production_GO false**.

Evidence: `pcf20_p3b_b2.py` · `pcf20_p3b_b2_out.json`

### B2 v1 preregistered measurement (2026-10-02)

Bars frozen in `docs/design/P3-B_B2_Stats_v1.md` **before** s15+ (no post-hoc retune).

| Speaker | B2 | mean \|F1\| | env | worst-F0 | vowels std≤30 |
|:--|:--|:--|:--|:--|:--|
| s11 dev | FAIL | 23.7 | 0.153 | **4.8** | 1 |
| s14 | FAIL | 12.2 | 0.115 | **5.7** | 3 |
| s1 holdout | FAIL | 14.2 | 0.062 | **5.2** | 3 |
| s10 holdout | FAIL | 52.7 | 0.116 | 25.9 | **0** |
| s18 holdout | FAIL | 12.5 | 0.110 | **4.0** | 3 |
| s25 holdout | FAIL | 19.1 | 0.103 | **5.7** | 2 |

**B1 PASS all.** **B2 FAIL all under v1** — binding constraint **B2-3**: effect collapses at some F0 (worst-F0 ≪ 8 Hz); s10 strong mean but unstable (0/3 vowels). Non-loudness holds (real formant/envelope motion).

**production_GO false.** Bars **not** loosened.

Evidence: `docs/design/P3-B_B2_Stats_v1.md` · `pcf21_p3b_b2_v1.py` · `pcf21_p3b_b2_v1_out.json`

### B2 v1 formal characterization (2026-10-02) — **preregistered negative**

```text
P3-B B2 v1              FAIL
B1 Identity             PASS
B2-2 Non-loudness       PASS
B2-3 Repeatability      FAIL / binding
Production GO           FALSE
Continuous Speech       LOCKED
B2 v1 bars              FROZEN (no retune)
```

**Failure mode:** speaker adaptation has **not formed a stable mapping across F0**.  
`mean ΔF1 ≠ stable personalization` (s10: largest mean, 0/3 vowels stable).

**Method change, not criteria change** → **P3-B-B2-R1: F0-conditioned personalization**  
(speaker realization as F0-conditioned mapping; B1 identity guard unchanged).  
Dev speakers first; **new** speaker-disjoint holdout; same B2 v1 metrics.

### B2-R1 F0-conditioned (2026-10-02) — **negative under frozen bars**

Pooled vs per-`f0_bin` singer geometry (Stage-2 `rec_f0_bin` ∈ {0,2} only).

| | B2 | worst-F0 | stable vowels | B1 |
|:--|:--|:--|:--|:--|
| s11 pooled / f0cond | FAIL / FAIL | 4.8 / 4.9 | 1 / 1 | PASS |
| s25 pooled / f0cond | FAIL / FAIL | 5.7 / 5.9 | 2 / 2 | PASS |
| s23 holdout | FAIL both | 13.6 / 10.1 | 1 / 1 | PASS |
| **s12 holdout** | FAIL both | 33 / 31 | 0 / 0 | **FAIL** (effect too large) |

**No new-holdout B2-PASS.** Coarse 2-bin conditioning does not fix B2-3.  
s12 shows large Δ can **break B1** — strength without stability is unsafe.

Evidence: `pcf22_b2r1_f0cond.py` · `pcf22_b2r1_out.json`

### B2-R1 CLOSE (2026-10-02) — **NEGATIVE** (informative)

```text
B2 v1       FAIL / FROZEN
B2-R1       NEGATIVE
B1          PASS*  (*s12 exception: over-effect → identity fail)
B2-2        PASS
B2-3        FAIL / binding
Production  FALSE
Tracker     STOPPED
Continuous  LOCKED
```

**Ruled out:** “split adaptation by coarse F0 bins (`rec_f0_bin` ∈ {0,2}) is enough to restore stability.”  
**New safety boundary:** overly strong effect can **fail B1** (s12) — not just be noisy.

**Dual failure modes (frozen):**

```text
too weak  → worst-F0 collapse     → B2 FAIL
too strong → identity failure     → B1 FAIL
```

**D2-R1 principle (P3-B-P1):**

> Personalization **magnitude is not an acceptance objective**. Production personalization requires a **bounded, repeatable, speaker-disjoint** effect across the predefined F0 domain **while preserving canonical identity**.

`effect × F0 stability × identity safety × speaker generalization` — all required.  
“Having a change” ≠ successful personalization.

**Roadmap (frozen):**

```text
P3-B
 ├─ B2 v1     FAIL / frozen
 ├─ B2-R1     NEGATIVE
 └─ next (pick one, not bar-tuning):
      ├─ continuous-F0 adaptation (bounded residual)
      ├─ speaker × F0 interaction  Δ = f(speaker, phoneme, F0)
      └─ research-only personalization scope
           (production = canonical identity + renderer + P1.3)
```

Discrete `f0_bin` refinement = **negated research branch**.  
No B2 v1 bar changes · no tracker restart · no Continuous unlock.

### B2-R2 DEV (2026-10-02) — **stopping rule fires**

Design: `docs/design/P3-B_B2-R2_ContinuousF0_SpeakerInteraction_DEV.md`. DEV s11/s25 only; continuous f0-bin blend + bounded residual; **bars frozen**.

| | pooled | R2 cont-F0 |
|:--|:--|:--|
| s11 worst / stable / B1 | 4.8 / 1 / PASS | 4.9 / 1 / PASS |
| s25 worst / stable / B1 | 5.7 / 2 / PASS | 5.9 / 2 / PASS |

**Dual failure NOT eliminated** (worst-F0 still ≪ 8 Hz).  
`proceed_to_holdout = False`.

**Stopping rule (frozen): P3-B production personalization CLOSED / research-only.**

```text
P3-B production GO   FALSE → CLOSED (research-only)
B2 v1 bars           FROZEN
Continuous           LOCKED
D3 capacity track    OPEN (separate)
```

Evidence: `pcf23_b2r2_dev.py` · `pcf23_b2r2_dev_out.json`

### D3-R2 capacity-only (2026-10-02) — **STOP-A · C1 Pareto**

Fixed: peak-aware loss, λ=10, data, NSF, A5, M2, bars. **Only** R2Head width changed.

| Cap | ch | M2 | A5 identity | Pareto |
|:--|:--|:--|:--|:--|
| C0 | 64/128/256 | 2.700 FAIL | PASS | No |
| **C1** | **128/256/512** | **2.648 PASS** | **PASS** (basin too) | **YES** |
| C2 | 256/512/1024 | 2.525 PASS | FAIL | No |

**Pattern:** identity-only → **both** → fidelity-only. Intermediate region exists → **capacity was a bottleneck**; more is not monotone.

**STOP-A:** capacity hypothesis **SUPPORTED**. **C1 freeze candidate** (not production promotion).

Evidence: `pcf24_d3r2_capacity.py` · `pcf24_d3r2_out.json`

### D3-R0 non-empty witness (2026-10-02) — **representation-space GO / audio PARTIAL**

Ref: `docs/design/D3-R0_Constraint_Feasibility_Non_Empty_Witness.md`.  
Constraints: F1a−Fi,u ≥ 20 Hz · basin ≤200 · M2(m*,m0) ≤ 0.15 · **P1.3 soft-centroid** formal · A5 secondary.

| | |
|:--|:--|
| Groups (F0×α) | **8/8 feasible** (STOP_A constructive) |
| ε* | mostly **0** (m0 already feasible); F0=300 needs ε=6, M2 0.048 |
| NSF round-trip identity kept | **5/8** → grade **PARTIAL** |

**C_I ∩ C_F ≠ ∅** in mel space. Audio-space not fully witnessed (NSF can erode F1).  
Centroid `m0` already satisfies P1.3 identity — consistent with D3 (soft-centroid vs A5 peaks gap).

**Isolation:** feasible acoustic target exists → D3-R2 question = “can R2Head represent m*?”

Evidence: `pcf25_d3r0_witness.py` · `pcf25_d3r0_out.json`

### D3-R0.1 / R0.2 complete chain (2026-10-02)

3-vowel NSF round-trip (patch) + A5 secondary. Report: `docs/reports/D3-R0_EXISTENCE_REPORT.md`.

| Level | Result |
|:--|:--|
| L1 representation | **NON-EMPTY 8/8** (6 baseline + **2 constructive** @F0=300 ε=6) |
| L2 audio | **PARTIAL 7/8** — NSF break F0=300 α=0.1 (dAi_post 11.9) |
| L3 A5 | **DISAGREE_PARTIAL 6/8** |

**Q7:** production target **not** proven — only `C_I^{P1.3} ∩ B_L1(m0,0.15) ≠ ∅`.  
D3-R2 stays **HOLD** until this chain is read into capacity claims.

Evidence: `pcf26_d3r01_r02.py` · `pcf26_d3r01_r02_out.json` · `docs/reports/D3-R0_EXISTENCE_REPORT.md`

### D3 existence Decision Record (2026-10-02) — **formal close**

> Experiment **completed**. Non-empty representation feasibility + partial audio feasibility.  
> Two independent issues exposed. **Not** production feasible. **No** capacity mandate. **D3-R2 HOLD.**

| Item | Status |
|:--|:--|
| D3-R0 | **CLOSED / PASS** (8/8; 6 baseline + 2 constructive) |
| D3-R0.1 | **CLOSED / PARTIAL** (audio 7/8; NSF break 300/α0.1) |
| D3-R0.2 | **CLOSED / PARTIAL** (A5 6/8; disagree @220) |
| D3-R1 | CLOSED / no λ Pareto |
| D3-R2 | **HOLD** — do not expand R2Head yet |
| P3-B / Continuous | CLOSED research-only / LOCKED |

\[
R_{NSF}(C_I)\not\subseteq C_I\ \text{(300/α0.1 counterexample)}
\]

**Next = diagnostics:** NSF boundary (300/α0.1) · observable disagreement (220 P1.3↔A5).  
More σ/ε search will not fix these.

### NSF boundary diagnosis (2026-10-02) — **α=0.1-specific F1 erosion on /a/**

| | pre P1.3 | post NSF | drift |
|:--|:--|:--|:--|
| /a/ | 642.7 | **584.6** | **−58 Hz** (toward /i/) |
| /i/ | 565.1 | 572.8 | +8 |
| /u/ | 527.4 | **361.6** | **−166 Hz** |
| dAi | 77.6 PASS | **11.8 FAIL** | |
| Control α=0 | 54.5 | **209.4 PASS** | |

**Attribution:** NSF + mel re-extraction erodes `/a/` F1 on a **feasible representation witness** at α=0.1 / F0=300.  
\(R_{NSF}(C_I)\not\subseteq C_I\). **Pipeline boundary**, not R2Head capacity. A5 also sees `/a/` drop.

Evidence: `pcf27_nsf_boundary.py` · `pcf27_nsf_boundary_out.json`

### Observable diagnosis (2026-10-02) — **P1.3 ↔ A5 disagree at 220 by construction**

| F0 | P1.3 F1_a_max | A5 F1_a_max | mel-peaks | agree |
|:--|:--|:--|:--|:--|
| **220** | **True** (a 602 vs i/u 414) | **False** (322/326 vs 338/328) | False (all 183/413) | **No** |
| 120 ctrl | True | True | False | **Yes** |

At 220: **soft centroid carries identity; peak instruments are degenerate** (shared ~322–340 / 183+413). P13−A5 gap on `/a/` ≈ 280–295 Hz. A5 F1 not n·F0-locked (n=1–2).

**Frozen reading:** different observables; A5 FAIL ≠ representation impossible. Independent-truth production still **not** claimed.

Evidence: `pcf28_obs_220.py` · `pcf28_obs_220_out.json`

### Theory conformity + D3-R0.3 path scan (2026-10-02)

vs `docs/design/Mathematical_Theory_of_Pipeline_Boundary_and_Observable_Boundary_Localization.md`:

| Requirement | Status |
|:--|:--|
| Pipeline: \(m^\*\in C,\ R(m^\*)\notin C\) | **SATISFIED** (300/0.1) |
| Margins \(g_i,g_u\) not raw F1 | **SATISFIED** |
| Continuous path \(t^\*\) | **DONE** — see below |
| Observable \(h_{P13}\neq h_{A5}\) same \(y\) | **SATISFIED** (220) |
| 3rd observable triangulation | **PARTIAL** (mel-peaks) |
| Jacobian \(J_h J_R\) / robustness \(\rho\) | **NOT RUN** (optional) |

**Path scan α=0.1:** \(g_i^{post}\approx-8.3\) at **t=0** and \(-8.1\) at t=1 — **no interior \(t^*\)**. Whole segment fails post-NSF identity. Control α=0: \(g_i^{post}\approx+189\) flat.

**Stronger than a single crossing:** NSF already maps even \(m_0\) outside \(C_I\) on \(g_i\) at α=0.1; constructive rep repair does not re-enter audio identity. Reinforces \(R(C)\not\subseteq C_Y\).

Evidence: `pcf29_r03_boundary_loc.py` · `pcf29_r03_out.json`

### Optional: Jacobian FD + 220 spectrum triangulation (2026-10-02)

| Probe | Result |
|:--|:--|
| \(J_R\) mel stretch | **2.2–4.7×** (NSF amplifies local mel L2) |
| \(J_h\) on noise | **≈0** (dF1≈0 under isotropic perturbation) |
| Classification | **systematic NSF bias**, not chaotic observable jump |
| 220 `/a/` spectrum | **pure n·F0 stack** 221/440/660/880 — no free F1 peak |
| 220 P13-on-audio | all **440 = 2·F0** |
| 220 A5 / melpeak | clustered 328–340 / 183.6 |
| **geo_ref** | **only** clear `a_max` (645>490>462) |
| 120 control A5 | a_max True (599.6) near geo 645 |

**Triangulation:** measurement-model mismatch (theory §9–11). Formal P1.3-on-mel ≠ P13-on-audio ≠ A5. Identity at 220 is not an acoustic peak in NSF audio.

Evidence: `pcf30_jac_spectrum.py` · `pcf30_jac_spectrum_out.json`

Research branch (kept, low priority): centroid loss vs peak-aware loss, single-factor, accept only with independent `env_formants`.

### D0 result (2026-10-02) — PARTIAL, strengthens D

| Path | F0=120 F1 (a/i/u) | F1_a_max | F2_order |
|:--|:--|:--|:--|
| A2 neural → NSF | 312 / 475 / 469 | **FAIL** | FAIL |
| **D0 phys → NSF** | **715 / 480 / 598** | **PASS** | FAIL |
| D0 @385 | **480 / 426 / 426** | **PASS** | FAIL |

F1 identity **does** survive physical→NSF (both registers) where neural A2 inverted it. F2 still fails the order bar (env_formants F2 cluster; known F2/register instrument limit). **Physics is the correct F1 identity carrier** — Architecture D reinforced.

Evidence: `DSS_project/pcf5_d0_phys_nsf.py` · `pcf5_d0_out.json` · `pcf5_d0_{i,a,u}_f0{120,385}.wav`

Next: **D1** = D0 + A12-bounded neural residual, same independent acceptance.

### D1 result (2026-10-02) — residual identity cliff at α≈0.2

`mel = mel_phys + α (mel_neural − mel_phys)`; baseline D0 = α0. Same NSF + env_formants.

| α (A12 cap 0.3) | F1_a_max @120 | @385 | Reading |
|:--|:--|:--|:--|
| **0.0** | PASS | PASS | exact D0 |
| **0.1** | PASS | PASS | residual coexists |
| **0.2** | **FAIL** | **FAIL** | residual destroys identity |
| **0.3** | PASS | **FAIL** | non-monotonic near cliff |

**Headline:** A12 `α≤0.3` is **not** sufficient to protect F1 identity on this residual. Observed safe band **α≤0.1**; cliff between 0.1–0.2. F2_order FAIL throughout (not claimed).

**Implications:** D2 **IG-3 post-render ABORT is mandatory** (reject residual/α that leave the F1 basin). Product A12 0.3 may remain for texture; identity-preserving realization needs tighter α or guard.

Evidence: `pcf5_d1_phys_residual.py` · `pcf5_d1_out.json` · `pcf5_d1_*_a{0.0,0.3}.wav`

### D2 result (2026-10-02) — IG-3 ABORT gate **CLOSED**

Not α tuning. IG-3 = independent `env_formants` + per-register hard gate (R1 F1(a) max · R2 F1 basin ±200 Hz); **FAIL → ABORT** (no retrain, no threshold relax).

| α | 120 | 385 | Arm (any-register FAIL → ABORT) |
|:--|:--|:--|:--|
| 0.0 | EMIT | EMIT | **EMIT** |
| 0.1 | EMIT | EMIT | **EMIT** |
| 0.2 | ABORT | ABORT | **ABORT** |
| 0.3 | EMIT | ABORT | **ABORT** ← blocks aggregate false-PASS |

**matrix_matches_D1 = True (4/4).** α=0.3@120 alone would look fine; per-register gate correctly aborts the arm.

**Standing:** A12 0.3 = engineering residual budget **only**; identity budget = whatever survives IG-3 (observed α≤0.1). Architecture D is now an executable control system.

Evidence: `pcf5_d2_ig3.py` · `pcf5_d2_out.json`

---

## D0–D2 CLOSE (2026-10-02) — F1 identity-safety contract

| Step | Status |
|:--|:--|
| D0 Physical → NSF | **CLOSED** |
| D1 + A12 residual | **CLOSED** |
| D2 + IG-3 abort | **CLOSED** |
| D3 peak-aware loss | **DEFERRED / RESEARCH** |

**Frozen wording:**

- A12 `α≤0.3` = residual **engineering** budget, **not** identity budget
- Identity budget = **whatever survives IG-3**; observed α≤0.1 **under the tested protocol only**
- **IG-3 is invariant; α=0.1 is evidence**
- IG-3 **only judges**; FAIL → ABORT (never retrain / relax / declare PASS)
- **Per-register hard gate** (aggregate must not average a good register over a broken one)

**Status boundary (do not overclaim):**

```text
F1 identity track     PASS / CLOSED
F2 ordering           FAIL / instrument-limited
Full ZW-V1            NOT CLAIMED
Personalization       LOCKED
D3 peak-loss          DEFERRED
```

> **Neural rendering has no unconditional authority over phoneme identity.**  
> Physical identity → independent observation → IG-3 → EMIT / ABORT.

Architecture D is an **executable safety contract on the F1 track**, not a full ZW-V1 pass.

---

## Next-phase route (P0–P5) — 2026-10-02

D3 is **not** next. D0–D2 closed the identity-protection mechanism; the next claim is that identity is a **manageable Component**.

```text
P0  D0–D2 identity safety          CLOSED
P1  Component Identity Contract    /a i u/ × F0 range + α∈{0,0.1}
P2  Component Replacement Gate     replace /a/ only → /i/ /u/ unchanged
P3  Speaker Personalization        1 speaker × /a i u/ + IG-3 (PCF-6 unlocks into guarded experiment)
P4  Two-phoneme transition → continuous → 13-word ZW
P5  D3 peak-aware loss             parallel research, non-blocking
```

**If only one next step: P2 Component Replacement** — “replace one component without retraining or damaging the others.”

Personalization later runs as: Canonical → Speaker Δ → bounded adaptation → NSF → **IG-3** → EMIT/ABORT. Speaker adaptation may change timbre but **must not purchase identity**.

Frozen D0–D2 baseline (immutable): geo-lib identity source · A12 ≤0.3 engineering · identity = IG-3 survival · per-register ABORT · F2/ZW-V1 not claimed.

### P1/P2 result (2026-10-02) — G4 isolation **PASS PERFECT**

**P2 Component Replacement** (`Component-A(v2) := geo-lib /e/`; `/i/` `/u/` untouched):

| Check | Result |
|:--|:--|
| `/i/` `/u/` isolated | **PASS PERFECT** — ΔF1 = 0, mel L1 = **0.00000** (bit-identical) across all F0 × α |
| `/a/` actually replaced | **PASS on mel** (Δ 0.33–1.18); F1-peak movement weak at some F0s (A5 family) |

> **Replace one component without retraining or damaging the others — machine-verified.**

**P1 F0 matrix** (`/a i u/` × F0 {120,220,300,385} × α {0,0.1}):

- IG-3 **PASS** at 120 / 300 / 385  
- IG-3 **FAIL** at **220** (both α) — F1 clustered (i 338 · a 322 · u 328)

**Finding:** F1 identity basin is **not F0-uniform**. Gap at 220 is a real hole, not an averaging artifact.

**Componentization status:** **HOLD on isolation** (G4 core promise met). Remaining: F0=220 identity hole; do not gate replacement movement on F1 peaks alone.

Evidence: `pcf7_component_replace.py` · `pcf7_out.json`

### Disposition of the P2 G4 review (2026-10-02) — ADOPT

| Judgment | Disposition |
|:--|:--|
| G4 isolation PASS PERFECT / CLOSED | **HOLD** |
| Do not claim full “P2 PASS” | **HOLD** — split G4-A / G4-B |
| `MOVE_F1_MIN=40` is a bad positive-control | **ADOPT** — F1 peak ≠ replacement occurred |
| Positive control = geometry Δ + mel Δ | **ADOPT** (G4-B) |
| 220 Hz root cause **not** yet localized; don’t jump to path ⑥ | **HOLD** |
| Next = P1.1 register-path localization (physics→renderer→env) | **HOLD** |
| P3 = GUARDED_PILOT_ELIGIBLE, production unlock **NO** | **ADOPT** |
| Don’t change component architecture | **HOLD** |

**Frozen G4 definition:**

```text
G4-A Isolation     replace /a/ → /i/ /u/ unchanged (ΔF1≤50, mel≤0.08)
                   [PASS PERFECT / CLOSED]

G4-B Positive Ctrl replacement input actually changed
                   (geometry Δ > 0 AND mel Δ > MOVE_MEL_MIN)
                   F1-peak movement is DIAGNOSTIC ONLY, never a hard gate
```

**Status freeze (after the P2 G4 verdict review):**

```text
P0 / D0–D2              CLOSED
P1 Identity Contract    CONDITIONAL FAIL (hole = F0=220)
P2 G4-A Isolation       PASS PERFECT / CLOSED
P2 G4-B Positive Ctrl   PASS on mel + geometry; F1-peak diagnostic only
Componentization        PASS on isolation property
P3 Personalization      GUARDED-PILOT-ELIGIBLE · production NO · 220 excluded · IG-3 mandatory
P4 Continuous           LOCKED
P5 / D3                 DEFERRED
220 Hz root cause       OPEN → P1.1 localization

### P1.1 result (2026-10-02) — hole is **L3 NSF/env_formants**, not geometry

| F0 | L1 physics | L2 phys mel | L3 NSF + env_formants |
|:--|:--|:--|:--|
| 120 control | F1_a_max T · spread 107 | T · 106 | T · 235 |
| **220** | **T · 144** | **T · 210** | **F · spread 16** ← first fail |
| 300 | T · 94 | T · 19 | T · 203 |
| 385 | T · 197 | T · 292 | T · 54 |

**Branch:** Case B/C — **do NOT touch geometry path ⑥.** Collapse enters at NSF waveform / `env_formants` peak extraction under ~220 Hz F0. Same family as A5 instrument risk.

**Actions frozen:** G4-A/B split · P3 GUARDED-PILOT-ELIGIBLE (220 excluded, IG-3 mandatory) · production personalization NO.

Evidence: `pcf7b_p11_register_localize.py` · `pcf7b_p11_out.json`

### P1.2 result (2026-10-02) — root cause = **instrument**, not NSF

| Observable @220 | /a/ | /i/ | /u/ | F1_a_max |
|:--|:--|:--|:--|:--|
| Physical mel soft centroid | 626 | 416 | 415 | **True** |
| NSF audio soft centroid | 660 | 440 | 440 | **True** |
| `env_formants` peaks (prod) | 322 | 338 | 328 | False |
| `env_formants` 2·F0 floor | 572 | 572 | 572 | False |

**NSF preserves F1 identity at 220** in the energy-distribution sense. Production peak extraction locks onto harmonics / a common ~572 Hz peak. 2·F0 floor does **not** fix the picker.

**Do not change geometry or NSF.** Fix/replace the acceptance instrument (harmonic-aware centroid / LPC / spectrogram peak with F0-aware merge), then re-run IG-3. 220 may close without any model change.

Evidence: `pcf7c_p12_nsf_vs_instrument.py` · `pcf7c_p12_out.json` · `pcf7c_p12_centroid_diag.json`

### P1.3 result (2026-10-02) — **P1 F0-uniformity CLOSED**

Register-safe IG-3: F1 = soft centroid in F1_WIN; harmonic-locked peaks (n·F0, n≥2) demoted to diagnostic. **Thresholds unchanged.**

**Hard acceptance @220 (α=0):** new F1 a **567.9** > i 548.2 / u 549.4 → R1 PASS; basin vs geo-lib (645/490/462) all ≤200 Hz → R2 PASS.

| F0 | old env_formants (a/i/u) | new IG-3 (a/i/u) | IG-3 |
|:--|:--|:--|:--|
| 120 | 715/480/598 | 696/494/549 | PASS |
| **220** | **322/338/328 FAIL** | **568/548/549** | **PASS** |
| 300 | 598/396/395 | 588/412/397 | PASS |
| 385 | 480/426/426 | 686/420/428 | PASS |

All **8/8** F0×α cells PASS. Old instrument kept as regression baseline (not overwritten).

**Not a threshold rescue** — new observable is the soft-centroid family independently proven in P1.2 (physical mel + NSF already carried identity).

```text
P1 Identity Contract    CLOSED
220 Hz                  INSTRUMENT_CLOSED (no model change)
P3 guarded pilot        ELIGIBLE (IG-3 mandatory)
```

Evidence: `pcf7d_p13_ig3_instrument.py` · `pcf7d_p13_out.json`

### P3 guarded pilot (2026-10-02) — **P3-A CLOSED / P3-B HOLD**

Matrix: singer-11 per-singer a19 components × /a i u/ × F0{120,220,300,385} × α{0,0.1} = **24 grid points**. IG-3 = P1.3 soft-centroid F1; R1/R2 bars unchanged. Geometry/NSF/renderer frozen.

| Chain | Result |
|:--|:--|
| **P3-A Identity** | **CLOSED** — 24/24 R2 basin PASS · R1 trio 8/8 PASS · zero ABORT |
| **P3-B Personalization** | **HOLD** — mel L1 vs canonical **0.058–0.795** (measurable); identity kept |
| Routing isolation | `/a/-only` swap: `/i/` `/u/` bit-identical (P2 G4-A basis) |
| production unlock | **NO** |

**Rule honored:** any IG-3 FAIL = cell ABORT; no threshold rescue. 220 Hz retained in matrix and passed.

Evidence: `pcf8_p3_guarded_pilot.py` · `pcf8_p3_out.json`

### P3-B disposition (2026-10-02)

**DEFERRED / RESEARCH EVIDENCE** (not FAIL). Measurable personalization + identity held; production acceptance contract not yet defined. Unlock path: after P4 trajectory contract → multi-speaker P3-B production qualification.

### P4 two-phoneme (2026-10-02) — **PARTIAL**

Transitions `a→i`, `i→u` · F0{120,220} · α{0,0.1} · smoothstep geometry interp · concat control.

| Gate | Result |
|:--|:--|
| **P4-A endpoints** | **PASS 8/8** — start/end in component F1 basin |
| **P4-B continuity** | **PARTIAL** — `a→i@120` smooth 654→471; **`a→i@220` jump ~177 Hz** (658→479) |
| **P4-C transition** | **PARTIAL** — `a→i` is a real graded path; `i→u` F1 nearly flat (lib 490 vs 462) so F1-only distinctness is pair-inappropriate |

**Finding:** geometry-interp coarticulation works for endpoints and for `a→i@120`. Mid-path jump at 220 is a trajectory/realization issue on the **path** (not endpoints). `i→u` needs F2 / mel-distance transition metrics.

Evidence: `pcf9_p4_transition.py` · `pcf9_p4_out.json`

### P4-01 dense cliff diagnosis (2026-10-02) — **Case A confirmed**

`a→i @220`, N=65 smoothstep samples, α=0, IG-3 P1.3, old peak-picker diagnostic.

| | Result |
|:--|:--|
| Geometry | **smooth** — no kink (smoothstep second-diff benign) |
| F1 path | **oscillates ~650 ↔ ~450** mid-path (jumps −160 / +130 / −164 Hz) |
| **Case** | **A — acoustic mapping cliff** (not trajectory math) |

**Do not** smooth the trajectory to hide the cliff or redesign articulation. Endpoints stay correct (P4-A CLOSED). Cause class = 220-Hz geometry→acoustic / resonance interaction (centroid hops energy modes).

**Next:** P4-02 (F2 + mel-arc pair metrics) and/or dual-mode F1 tracking at 220 — instrument/realization, not geometry.

Evidence: `pcf10_p4b_cliff_diag.py` · `pcf10_p4b_out.json`

### P4-02 pair metrics (2026-10-02) — evidence collected, **no new thresholds**

| Pair | F1 span | F2 span | mel EP | mel arc | centroid hops | P4-A |
|:--|:--|:--|:--|:--|:--|:--|
| **a→i** | 187–236 Hz | 38–172 | 11–13 | 596–667 | 1–3 (**3 @220**) | all PASS |
| **i→u** | **17–28 Hz** | **72–170** | 11–13 | 586–655 | **0** | all PASS |

**`i→u` is a real transition** in F2 + mel even when F1 is flat — F1-only P4-C is pair-inappropriate. **`a→i@220` mode-switching confirmed** (3 hops) vs `i→u` smooth (0). Dual-mode F1 = diagnostic only (P1.3 not replaced). F2/mel for `i→u` does **not** repair the `a→i@220` F1 cliff (independence kept).

P4-C definition pending data-based bar: endpoints + continuity + pair-appropriate movement (F1 / F2 / mel).

Evidence: `pcf11_p4c_pair_metrics.py` · `pcf11_p4c_out.json`

### P4-C v0 + F1_mode_track (2026-10-02)

**P4-C v0** (no new empirical F1 rescue bar):

```text
C1 Endpoint identity      = P4-A basin ±200
C2 Trajectory continuity  = geometry continuous AND no unexplained
                            mode-switch jumps (hops recorded, not washed by mel)
C3 Pair-appropriate move  = a→i: F1 and/or F2/mel
                            i→u: F2+mel required; F1 NOT required
```

**Re-score:**

| Cell | C1 | C2 | C3 | P4-C v0 |
|:--|:--|:--|:--|:--|
| a→i @120 α0 | ✓ | ✗ (2 hops) | ✓ | PARTIAL |
| a→i @120 α0.1 | ✓ | ✓ | ✓ | **PASS** |
| a→i @220 α0/α0.1 | ✓ | ✗ (3 hops) | ✓ | PARTIAL |
| **i→u all 4** | ✓ | ✓ | ✓ | **PASS** |

**F1_mode_track (diagnostic only — not P1.3):** on `a→i@220`, **raw centroid switches = 12, tracked path = 0**.

> Raw observable: **mode-switch instability**. Tracked observable: **continuous**.

P4-B failure can be named precisely. Tracked F1 is **not** auto-promoted to production IG-3 (needs its own validation/acceptance contract).

```text
P4-A CLOSED · P4-B PARTIAL · P4-C PARTIAL · continuous LOCKED
```

Evidence: `pcf12_p4c_v0_and_modetrack.py` · `pcf12_p4c_out.json`

### P4-B holdout validation of F1_mode_track (2026-10-02) — report only

**Frozen:** tracker + `continuity_cost=80`, geometry/identity/renderer/NSF/P1.3, no retune, no pass-rate threshold.

**Holdout (DEV path excluded):** 4 pairs (`a→i`, `i→u`, `a→u`, `u→i`) × 3 shapes (smoothstep / linear / smootherstep) × F0{120,220,300,385} × α{0,0.1} · T=72 · **96 cells**

| Metric | Result |
|:--|:--|
| raw F1 jumps (≥80 Hz) | **178** |
| **tracked F1 jumps** | **8** |
| tracking_failures | **0** |
| endpoint identity | **96/96** |
| geometry continuity | **96/96** |
| tracked better / worse / equal | **65 / 0 / 31** |

**Reading:** tracking stability, geometric consistency, pair consistency (`a→u`/`u→i` not DEV-optimized), and F0 robustness (220 included) all hold. Residual 8 jumps = forced mode breaks (not hidden).

**Not promoted** — `promote_to_P4_B_instrument: false` pending principal acceptance contract. No thresholds retuned.

Evidence: `pcf13_f1track_holdout.py` · `pcf13_holdout_out.json`

### P4-B-ITC v1 (2026-10-02) — F1_mode_track = **P4-B VALIDATED CANDIDATE**

Formal contract: `docs/design/P4-B-ITC_v1.md` + `pcf14_p4b_itc_out.json`.

**Scope (hard):** P4 trajectory acceptance only. **Not** P1.3 replacement. Continuous **LOCKED**. P3-B **DEFERRED**.

**Assignment frozen:** tracker cost=80 · no geo-lib · no identity target · no retune.

**Required:** endpoint identity · geometry continuity · tracking_failures=0.

**Failure classes:** 1 geometry · 2 tracker failure · 3 unexplained tracked discontinuity (**FAIL**) · 4 explained raw mode-switch (**NOT FAIL**).

**No universal `tracked_jumps=0` bar** (holdout residual 8 @120).

**P4 re-score under ITC v1 (16 cells):**

| | |
|:--|:--|
| P4-A | **CLOSED** |
| a→i@220 cliff | **class-4 EXPLAINED** (instrument mode-switch) |
| class-4 cells | 7 |
| class-3 fails | **2** (`a→i@120`, tracked jumps 2 and 1) |
| **P4-B v1** | **OPEN** (2 fail cells) |
| i→u | clean / class-4; F2+mel still the pair metric |

Evidence: `pcf14_p4b_itc_v1.py` · `docs/design/P4-B-ITC_v1.md` · `pcf14_p4b_itc_out.json`

### Class-3 dense diagnostic (2026-10-02) — `a→i@120` = **tracker limitation**

ITC v1 frozen; dense N=65; only added observables (raw/tracked F1, F2, mel, candidates, assignment cost).

| Cell | Geometry | Assignment | Tracked jumps | Branch |
|:--|:--|:--|:--|:--|
| α=0.0 | smooth | **10× cost≥80** (max 127) | 10 | **tracker_limitation** |
| α=0.1 | smooth | **2× cost≥80** (max 88) | 2 | **tracker_limitation** |

**Not** genuine class-3 (third branch requires stable assignment + tracked jump). **Not** reclassified as class-4 (no causal story yet). Dense sampling shows far more raw F1 volatility at 120 than the 16-slice score.

**Implication:** nearest-peak assignment cannot hold continuity through competing F1-window modes at 120 Hz. ITC **v2** would need a new assignment rule **validated on independent holdout** — not tuned on these two cells.

```text
P4-A CLOSED · P4-B OPEN · continuous LOCKED · ITC v1 frozen
```

Evidence: `pcf15_p4b_class3_diag.py` · `pcf15_class3_out.json`

### ITC-v2 candidate (2026-10-02) — **NOT formalized**

Viterbi sequence assignment; params frozen before holdout; fresh holdout (cosine/asym/plateau · T=96 · 4 pairs · 4 F0 · 2α · **96 cells**).

| Metric | ITC-v1 | ITC-v2 |
|:--|:--|:--|
| tracked jumps | **13** | **9** |
| better / worse / equal | — | **9 / 7 / 80** |
| G1 endpoints | 96 | **96** |
| G2 geometry ok | — | **64/96** |
| low-confidence frames | — | **1179** (G5 exposed) |

**7 v2-worse cells reported** (mostly `@300`). High low-conf rate at margin=30.

**Verdict: CANDIDATE ONLY** — modest gain, explicit regressions, weak confidence. **Not** P4-B-ITC v2. v1 remains frozen validated diagnostic. Do not iterate the tracker solely to force closure.

```text
P1.3 unchanged · continuous LOCKED · P3-B DEFERRED
```

Evidence: `pcf16_itc_v2.py` · `docs/design/ITC-v2_candidate.md` · `pcf16_itc_v2_out.json`

---

## Roadmap freeze (2026-10-02) — tracker iteration STOPPED

```text
P1.3 IG-3              CLOSED / production
P3-A                   CLOSED
P3-B                   DEFERRED → Production Contract v1 written
P4-A                   CLOSED
P4-B                   OPEN / PARTIAL
P4-C                   PARTIAL
P4-B-ITC v1            FROZEN diagnostic
ITC-v2                 NOT promoted (13→9 but 7 worse, G2 64/96, 1179 low-conf)
Continuous Speech      LOCKED
```

**P3-B Production Contract v1:** `docs/design/P3-B_Production_Contract_v1.md`  
B1 identity safety (IG-3 inherit) · B2 personalization effect (strict target-side; exclude loudness/tilt/F0-only/texture; repeatability; magnitude+identity) · B3 **speaker-disjoint**. Unlock = B1+B2+B3+A5. **Contract written ≠ production GO.**

**Research listening package (frozen, independent):** 9 wavs `pcf17_*` — a→i@120/220, i→u@220 × α{0,0.1} + static a/i/u. Does **not** feed ITC/P4-B iteration.

**ITC-v2 standing judgment:** not “too weak” — **objective trade-off failure** (mode-switch ↓ at G2 64/96).

Evidence: freeze record §10 · `docs/design/P3-B_Production_Contract_v1.md` · `pcf17_listen_manifest.json`
```