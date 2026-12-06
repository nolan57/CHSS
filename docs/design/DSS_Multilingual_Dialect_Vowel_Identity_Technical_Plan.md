Based on the currently frozen DSS main architecture of **Canonical Identity → Executable Pronunciation → Runtime → Renderer**, as well as the recently exposed fact that **Mandarin/Cantonese vowel spaces must not be mixed**, the `van` input-contract risk, and the reality of PolyU as a Cantonese reference set, it is recommended not to simply "add a Cantonese vowel table", but to formally establish a:

> **Language-Scoped Phoneme Identity Architecture (LSPIA)**

The goal is: **the Mandarin identity remains fully intact; Cantonese gets an independent identity space; the two can be switched at Runtime by profile; the underlying executable pronunciation and Renderer are reused as much as possible; and language identities never implicitly contaminate each other.**

The complete technical plan follows.

---

# DSS Multilingual/Dialect Vowel Identity Technical Plan

## 0. Overall Ruling

### 0.1 Architecture Decision

Formally adopt:

```text
                         DSS Identity System
                                │
                   ┌────────────┴────────────┐
                   │                         │
             Mandarin Scope             Cantonese Scope
                   │                         │
          Mandarin phoneme IDs       Cantonese phoneme IDs
                   │                         │
          Mandarin prototypes       Cantonese prototypes
                   │                         │
                   └────────────┬────────────┘
                                │
                       Language Profile
                                │
                       Identity Resolver
                                │
                    Executable Pronunciation
                                │
                         DSS Runtime
                                │
                          Shared Renderer
```

### 0.2 Four Frozen Principles

**P1 — Identity namespace isolation**

Mandarin `/a/` and Cantonese `/aa/`, even if acoustically close, are not the same canonical identity.

**P2 — Runtime explicitly selects the language**

Forbidden:

```python
resolve("a")
```

This kind of language-unscoped resolution.

Required:

```python
resolve(language="cmn", phoneme="a")
resolve(language="yue", phoneme="aa")
```

**P3 — Do not expand the current `PHN_DIM=58` as a first step**

First establish an independent language-scoped identity registry.

The 58-dim one-hot is a problem of the current model/training interface; it must not become the ceiling of the canonical identity architecture.

**P4 — The Renderer does not decide language**

The Renderer only accepts an already-resolved Executable Pronunciation Object.

---

# 1. Why Language Scope Is Mandatory

The project has already hit a typical problem:

```text
PolyU Cantonese
       ↓
real measurement
       ↓
Cantonese vowel space
       ↓
used to explain Mandarin singing
       ↓
error
```

The uploaded material explicitly points out that the PolyU Cantonese space and the Mandarin singing space have a dialect mismatch; therefore PolyU can be the **Cantonese identity/reference**, but it must not become the Mandarin normative target.

> **D-YUE-01 annotation (2026-10-09):** the sentence above still holds **for the Mandarin (zh) profile** — PolyU never feeds the zh anchors, which stay frozen at the geo-lib values (Step-7 oracle asserted in-gate). What changed: PolyU is now the **normative identity authority for the Cantonese (yue) profile v1** (`polyu_clc_reference_yue_v1`), and the yue profile is the architecture's **default** (`target_language="yue"` in `dss_runtime.py` + `cpp/runtime_contract.h`). See README decision log D-YUE-01.

Hence, from now on, this kind of global structure is forbidden:

```json
{
  "a": {...},
  "e": {...},
  "i": {...}
}
```

Because it does not answer:

> Which language's `/a/`?

It should become:

```json
{
  "cmn": {
    "a": {...},
    "e": {...}
  },
  "yue": {
    "aa": {...},
    "a": {...},
    "e": {...}
  }
}
```

---

# 2. Canonical Identity Object

It is recommended to define a unified `PhonemeIdentity`.

```json
{
  "identity_id": "cmn.vowel.a",
  "language": "cmn",
  "phonological_symbol": "a",
  "class": "vowel",

  "canonical": {
    "f1": null,
    "f2": null,
    "f3": null,
    "bandwidth": null,
    "spectral_shape": null
  },

  "sources": [],
  "status": "ACTIVE",
  "version": "1.0"
}
```

Cantonese:

```json
{
  "identity_id": "yue.vowel.aa",
  "language": "yue",
  "phonological_symbol": "aa",
  "class": "vowel",

  "canonical": {
    "f1": null,
    "f2": null,
    "f3": null,
    "bandwidth": null,
    "spectral_shape": null
  },

  "sources": [
    "PolyU"
  ],

  "status": "REFERENCE_ONLY",
  "version": "1.0"
}
```

Note:

**canonical identity ≠ a single F1/F2 number.**

Current DVI has already shown that peak position alone cannot explain the full perceptual identity; P1's D2 F2 peak/valley shape has already produced bidirectional carrier evidence. Therefore the identity object must allow:

```text
F1/F2/F3
BW/Q
spectral tilt
peak/valley shape
source characteristics
dynamic trajectory
```

But these are identity representation fields; it does not mean every field is a canonical target.

---

# 3. Identity ID Design

Recommended:

```text
<language>.<class>.<phoneme>
```

For example:

```text
cmn.vowel.a
cmn.vowel.e
cmn.vowel.i
cmn.vowel.o
cmn.vowel.u
cmn.vowel.y

yue.vowel.aa
yue.vowel.a
yue.vowel.e
yue.vowel.ɛ
yue.vowel.i
yue.vowel.o
yue.vowel.ɔ
yue.vowel.u
yue.vowel.y
```

Do not:

```text
a_1
a_2
a_cantonese
a_mandarin
```

Because this kind of naming turns the language scope into a string convention instead of a schema contract.

---

# 4. Phoneme Registry

Recommended directory:

```text
data/
└── phoneme_registry/
    ├── schema/
    │   └── phoneme_identity.schema.json
    │
    ├── cmn/
    │   ├── vowels.json
    │   ├── initials.json
    │   ├── finals.json
    │   └── registry_manifest.json
    │
    └── yue/
        ├── vowels.json
        ├── initials.json
        ├── finals.json
        └── registry_manifest.json
```

Future extension:

```text
eng/
jpn/
...
```

No change to the core schema is required.

---

# 5. The Reference Dataset Layer Must Be Independent

This is a very important layer of the whole design.

Do not:

```text
PolyU → canonical truth
```

Instead:

```text
Dataset
   ↓
measurement
   ↓
reference evidence
   ↓
identity registry
```

Therefore:

```text
references/
├── cmn/
│   ├── corpus_A/
│   └── corpus_B/
│
└── yue/
    └── polyu/
```

Every reference dataset must carry:

```json
{
  "dataset_id": "polyu_vowel",
  "language": "yue",
  "dialect": "cantonese",
  "role": "reference",
  "speaker_count": 2,
  "coverage": [],
  "measurement_pipeline": "polyu_calibrate_vowels",
  "authority": "reference_only"
}
```

Specially retain:

```text
authority = REFERENCE_ONLY
```

To prevent a reference from being mistakenly upgraded into a normative target.

---

# 6. Relationship Between Reference and Canonical

Four states must be explicit:

```text
REFERENCE
PROTOTYPE
CANONICAL
NORMATIVE
```

They are not synonyms.

### Reference

Real corpus measurement.

### Prototype

A statistical center/distribution built from multiple references.

### Canonical

The identity object internal to DSS.

### Normative

An explicitly prescribed target value.

The project must in particular avoid:

```text
real singer measurement
        =
normative target
```

Because this error has actually caused an LPC audit failure before.

---

# 7. Method for Establishing Cantonese Identity

Recommended in three stages.

## YUE-P0: Coverage Inventory

First answer:

```text
What phoneme identities does Cantonese actually have?
```

Inputs:

* official corpus vocabulary
* PolyU
* the existing DSS input vocabulary
* training data
* pronunciation lexicon

Output:

```text
YUE_PHONEME_COVERAGE.json
```

Per phoneme:

```text
phoneme
frequency
source
speaker coverage
vowel/consonant
tone interaction
mapped_to_existing
status
```

---

# 8. YUE-P1: Establish Cantonese Reference Identity

Based on real Cantonese corpus.

Core principle:

> **Measure first, do not assume first.**

For example:

```text
yue.vowel.aa
    ├── speaker_01
    ├── speaker_02
    ├── ...
    └── prototype
```

Store:

```text
F1
F2
F3
BW1
BW2
BW3
spectral tilt
duration
F0-conditioned variants
```

But do not directly write a single speaker's values as canonical.

---

# 9. YUE-P2: Prototype Construction

Recommended prototype form:

```text
median / robust mean
+ covariance
+ percentile bounds
```

Instead of:

```text
single mean
```

Because a language vowel is not a point.

Conceptually:

```text
Identity = distribution
```

Not:

```text
Identity = (F1,F2)
```

Therefore:

```json
{
  "prototype": {
    "f1": {
      "median": 820,
      "p10": 760,
      "p90": 890
    },
    "f2": {
      "median": 1450,
      "p10": 1300,
      "p90": 1600
    }
  }
}
```

The actual numbers must be recomputed from real Cantonese data; the example values here must not be reused.

---

# 10. Tone Must Be Independent

Cantonese must not fuse tone and vowel identity into a single phoneme.

Instead:

```text
YueVowelIdentity
        +
ToneIdentity
        ↓
ProsodicPronunciationObject
```

For example:

```json
{
  "segment": "yue.vowel.aa",
  "tone": 5
}
```

Not:

```text
aa5
```

as an indecomposable canonical identity.

Only then can the following be realized in the future:

```text
same vowel identity
+
different tone
```

---

# 11. Runtime Object Model

Recommended final C++ freeze:

```cpp
struct LanguageId {
    uint16_t value;
};

struct PhonemeId {
    uint32_t value;
};

struct PhonemeIdentityRef {
    LanguageId language;
    PhonemeId phoneme;
    uint32_t registry_version;
};

struct ExecutablePhoneme {
    PhonemeIdentityRef identity;

    SourceSpec source;
    TractSpec tract;
    TimingSpec timing;
    ProsodySpec prosody;

    Provenance provenance;
};
```

The most critical piece is:

```cpp
PhonemeIdentityRef
```

It must carry all of:

```text
language
phoneme
registry_version
```

So that this never happens:

```text
phoneme = "a"
```

with no way of knowing which language it belongs to.

---

# 12. Language Profile

Add at the Runtime layer:

```cpp
struct LanguageProfile {
    LanguageId language;
    uint32_t identity_registry_version;
    uint32_t pronunciation_registry_version;
    uint32_t renderer_contract_version;
};
```

For example:

```text
MANDARIN_PROFILE
CANTONESE_PROFILE
```

Run:

```cpp
runtime.setLanguageProfile(CANTONESE_PROFILE);
```

Then:

```cpp
runtime.compile("aa");
```

resolves to:

```text
yue.vowel.aa
```

While:

```cpp
runtime.setLanguageProfile(MANDARIN_PROFILE);
runtime.compile("a");
```

resolves to:

```text
cmn.vowel.a
```

---

# 13. Implicit Fallback Strictly Forbidden

This is the lesson especially worth taking from the current `van` problem.

Forbidden:

```python
identity = registry.get(token, SP)
```

Because:

```text
unknown
   ↓
SP
```

causes identity contamination.

Required:

```python
resolve(token)
    ↓
FOUND
    ↓
return identity
```

Or:

```text
UNKNOWN_PHONEME
```

and then handle it explicitly.

---

# 14. How the `van` Problem Should Land in the New Architecture

Do not decide directly right now:

```text
van → e
```

Nor:

```text
van → SP
```

First establish:

```text
raw token
   ↓
language
   ↓
phonological identity
   ↓
canonical identity
```

For example:

```json
{
  "raw": "van",
  "language": "cmn",
  "phonological_status": "...",
  "canonical_id": "...",
  "fallback": null
}
```

If it belongs to the Cantonese/other inventory, it must also be resolved by the corresponding scope.

Therefore the VAN-01 result should ultimately go into:

```text
Language-specific Input Mapping Registry
```

Not into modifying the renderer.

---

# 15. Input Adapter Layer

The complete input chain should be:

```text
raw corpus token
        ↓
Language Adapter
        ↓
Normalization
        ↓
Phoneme Resolver
        ↓
Language-scoped Identity
        ↓
Executable Phoneme
```

For example:

```text
OpenCPOP token
      ↓
Mandarin Adapter
      ↓
normalized phoneme
      ↓
cmn.vowel.*
```

Cantonese:

```text
Cantonese corpus
      ↓
Yue Adapter
      ↓
normalized phoneme
      ↓
yue.vowel.*
```

This way the token conventions of different corpora are never mixed together.

---

# 16. One-hot / Model Conditioning No Longer Equals Identity

This is a very critical architecture upgrade.

Currently:

```text
PHN_DIM=58
```

belongs to:

> **Model Conditioning Representation**

Not to:

> **Canonical Phoneme Identity Registry**

So:

```text
Canonical Identity
        ↓
Model Encoder
        ↓
58-D / future-N-D representation
```

Not the reverse:

```text
58-D index
      =
phoneme identity
```

Only this way can both of the following be satisfied simultaneously:

> **Current PHN_DIM=58 stays untouched**

and:

> **Cantonese identity can be added in the future**

---

# 17. The Two Spaces Must Be Explicitly Separated

Recommended formal definitions:

### Identity Space

```text
cmn.vowel.a
yue.vowel.aa
...
```

Infinitely extensible.

### Conditioning Space

```text
PHN_DIM=58
```

The current model interface.

Between the two:

```text
Identity → Encoder → Conditioning
```

Not:

```text
Conditioning → Identity
```

---

# 18. Renderer Contract

Renderer input:

```cpp
ExecutablePhoneme
```

Not:

```cpp
phoneme_index
```

The Renderer must not know about:

```text
Mandarin
Cantonese
PolyU
OpenCPOP
```

It only processes:

```text
source
tract
timing
prosody
identity-derived parameters
```

Therefore:

```text
Cantonese /aa/
```

and:

```text
Mandarin /a/
```

can ultimately share:

```text
KLRenderer
Waveguide
LF source
Radiation
Envelope machinery
```

But by the time they enter the Renderer they are already different identity-derived executable objects.

---

# 19. Language-specific Identity Does Not Mean Two Renderers

This is the core of long-term maintenance.

Correct:

```text
        cmn.a ──┐
                ├─→ Executable Phoneme → Shared Renderer
        yue.aa ─┘
```

Not:

```text
cmn.a → MandarinRenderer

yue.aa → CantoneseRenderer
```

Unless future experiments genuinely prove that some language-specific rendering mechanism must be independent.

---

# 20. Cross-language Mapping Gets Its Own Table

In the future, when:

```text
Cmn ↔ Yue
```

is needed, the identity must not be modified.

Create:

```json
{
  "source": "cmn.vowel.a",
  "target": "yue.vowel.aa",
  "relation": "acoustic_similarity",
  "strength": 0.72,
  "evidence": [...]
}
```

Relation types may be:

```text
EQUIVALENT
SIMILAR
RELATED
DISTINCT
NO_MAPPING
```

This way:

> "the two vowels sound similar"

is never mistakenly upgraded into:

> "the two vowels are the same identity".

---

# 21. Significance of DVI for the New Architecture

The D2 results you just obtained should also be incorporated into this design.

Currently:

```text
P1 a↔e
     ↓
D2 F2 peak/valley shape
     ↓
bidirectional identity migration
```

This shows that the canonical identity representation cannot only store:

```text
F1
F2
F3
```

It must allow:

```text
spectral-shape descriptors
```

Therefore future Cantonese identity should use the same abstraction:

```text
Identity
 ├── resonance positions
 ├── resonance widths
 ├── spectral shape
 ├── source
 └── dynamic behavior
```

But the **specific Cantonese values are newly built from Cantonese data**.

---

# 22. Identity Versioning

Every language registry must be versioned:

```text
cmn.identity.v1
yue.identity.v1
```

If updating:

```text
yue.vowel.aa
```

the old identity must not be overwritten directly.

Instead:

```text
yue.identity.v1
        ↓
yue.identity.v2
```

and record:

```text
reason
dataset
measurement pipeline
statistical method
changed fields
affected executable objects
regression results
```

---

# 23. Provenance

Every identity carries at least:

```json
{
  "identity_id": "yue.vowel.aa",
  "registry_version": "1.0",
  "dataset_ids": [],
  "measurement_pipeline": "",
  "speaker_ids": [],
  "measurement_commit": "",
  "created_at": "",
  "status": "REFERENCE_BACKED"
}
```

The Executable Phoneme then inherits:

```text
identity provenance
+
compile provenance
+
renderer provenance
```

So that the final trace is possible:

```text
audio
 ↓
render hash
 ↓
executable phoneme
 ↓
identity
 ↓
reference dataset
 ↓
measurement pipeline
```

---

# 24. Gate System

New gates:

## YUE-0 — Schema Gate

Checks:

* language required
* identity_id unique
* no cross-scope collision
* version valid

## YUE-1 — Coverage Gate

Checks:

```text
corpus token
→ identity
```

No silent fallback may exist.

## YUE-2 — Reference Integrity

Checks:

* dataset provenance
* speaker coverage
* measurement reproducibility

## YUE-3 — Prototype Integrity

Checks:

* statistics
* outlier handling
* confidence intervals
* no normative contamination

## YUE-4 — Runtime Resolution

Checks:

```text
cmn.a != yue.aa
```

and confirms the profile switch works correctly.

## YUE-5 — Conditioning Compatibility

Checks:

```text
identity
→ encoder
→ current PHN_DIM=58
```

Existing Mandarin conditioning must not change.

## YUE-6 — Renderer Invariance

After switching the language registry:

```text
Mandarin existing tests
```

must be byte/metric regression clean.

---

# 25. Negative Tests Must Be Added

In particular, test:

```text
resolve("a")
```

which should:

```text
FAIL / REQUIRE_LANGUAGE
```

While:

```text
resolve("cmn", "a")
```

succeeds.

```text
resolve("yue", "aa")
```

succeeds.

At the same time:

```text
resolve("cmn", "aa")
```

must fail explicitly rather than fall back.

And:

```text
unknown → SP
```

must be tested as:

```text
FAIL
```

This directly prevents VAN-class problems from recurring.

---

# 26. Data Migration Strategy

Do not change the existing 58-dim system in one shot.

Four phases.

### Phase A — Registry Sidecar

Add:

```text
phoneme_registry/
```

Without changing the existing model.

### Phase B — Resolver

Existing:

```text
PHN_IDX
```

keeps running.

Add:

```text
IdentityResolver
```

and verify consistency between the two.

### Phase C — Runtime Bridge

```text
Identity
   ↓
legacy PHN_IDX
```

Temporarily compatible with the old model.

### Phase D — C++ Native Identity

Final:

```text
C++ Runtime
  ↓
LanguageProfile
  ↓
IdentityResolver
  ↓
ExecutablePhoneme
```

The Python implementation strictly mirrors the C++ contract.

---

# 27. Recommended Final Directory Shape

```text
DSS/
├── identity/
│   ├── schema/
│   ├── resolver/
│   ├── registry/
│   │   ├── cmn/
│   │   └── yue/
│   ├── mappings/
│   │   ├── cmn/
│   │   └── yue/
│   └── provenance/
│
├── data/
│   ├── references/
│   │   ├── cmn/
│   │   └── yue/
│   └── corpora/
│
├── runtime/
│   ├── language_profile/
│   ├── executable_phoneme/
│   ├── executable_syllable/
│   └── resolver/
│
├── conditioning/
│   └── legacy_58d/
│
├── renderer/
│
└── tests/
    ├── identity/
    ├── language/
    ├── resolver/
    ├── runtime/
    └── regression/
```

---

# 28. Actual Implementation Order

Given your current state, I recommend not writing a large amount of code immediately.

### Step 0 — Freeze the status quo

```text
Mandarin registry
PHN_DIM=58
Renderer
Layer-6 thresholds
```

All untouched.

### Step 1 — Complete VAN-01

First confirm:

```text
van
idx_map
fallback
geometry mapping
runtime mapping
```

This is the input-contract task already queued.

### Step 2 — Establish the Identity Schema

Do only:

```text
cmn
yue
```

two namespaces.

### Step 3 — Mandarin Migration

Map the existing 58 identities to:

```text
cmn.*
```

**Without changing any acoustic value.**

This is a very important zero-behavior-change migration.

### Step 4 — Cantonese Registry

Build from PolyU + subsequent Cantonese corpora:

```text
yue.*
```

PolyU explicitly marked as:

```text
reference
```

not normative.

> **D-YUE-01 annotation (2026-10-09):** executed as **reference for zh, normative for yue v1** — `yue_identity.py` (Step 4) builds the versioned registry `data_pipeline/yue_identity_registry.json` (v1.0, 29 entries) with authority `polyu_clc_reference_yue_v1`; prototype = median + p10/p90 per speaker (YUE-P2), tone-independent segment ids (§10), scoped resolver `resolve(language, token)` (Step 5). "not normative" remains binding **for Mandarin only**. Gate: `verify_yue_p1.py` 12/12, criteria index §21.

### Step 5 — Resolver

Implement:

```text
(language, token)
→ Identity
```

Completely eliminating unscoped token resolution.

### Step 6 — Runtime Bridge

Implement:

```text
Identity
→ Executable Phoneme
→ legacy conditioning
```

### Step 7 — Dual-language regression

Confirm:

```text
Mandarin old input
→ identical identity
→ identical conditioning
→ identical renderer behavior
```

### Step 8 — Cantonese first executable vowels

Do not do complete Cantonese at once.

Recommended:

```text
aa
a
e
ɛ
i
o
ɔ
u
y
```

Build the vowel core first.

### Step 9 — Cantonese tone layer

Then add:

```text
tone identity
```

### Step 10 — C++ Runtime freeze

Final freeze:

```text
LanguageProfile
IdentityRef
ExecutablePhoneme
ExecutableSyllable
ExecutableWord
```

---

# 29. Relationship to Current DVI Work

The two lines should be explicitly separated:

```text
                    DSS Identity Architecture
                             │
             ┌───────────────┴───────────────┐
             │                               │
       Language Identity               Perceptual Localization
             │                               │
      Mandarin / Cantonese              DVI P1/P2/P3
             │                               │
       registry/runtime                 carrier discovery
             │                               │
             └──────────────┬────────────────┘
                            │
                         Renderer
```

**Do not pause DVI because you are working on the Cantonese registry.**

DVI is:

> finding out "why the current Mandarin DSS identity produces a perceptual shift".

The Cantonese registry is:

> building another language's own identity space.

The two provide architectural constraints to each other, but neither can replace the other.

---

# 30. Final Acceptance Criteria

Once this architecture is complete, it must be demonstrable that:

### Identity

```text
cmn.a != yue.aa
```

### Resolution

```text
(cmn, a) → cmn.vowel.a
(yue, aa) → yue.vowel.aa
```

### No silent fallback

```text
unknown → ERROR
```

### Conditioning compatibility

```text
existing Mandarin
→ same 58-D representation
```

### Renderer compatibility

```text
Mandarin regression = PASS
```

### Provenance

```text
audio
→ executable
→ identity
→ language
→ dataset
→ measurement
```

A complete closed loop.

---

# 31. Final Architecture Ruling

I recommend formally defining this plan as:

> **DSS-LSPIA v1 — Language-Scoped Phoneme Identity Architecture**

Its core principle can be compressed into one sentence:

> **Language determines the Identity Scope, Identity determines the Executable Pronunciation, Runtime determines the execution context, and the Renderer does not decide language.**

So the future is not:

```text
Mandarin phonemes
+
Cantonese phonemes
+
English phonemes
```

simply piled together.

But rather:

```text
             Language
                │
        ┌───────┴───────┐
        │               │
       cmn             yue
        │               │
   Identity Space  Identity Space
        │               │
        └───────┬───────┘
                ↓
       Executable Phoneme
                ↓
        Executable Syllable
                ↓
          Word / Transition
                ↓
         Prosody / Singing
                ↓
             Renderer
```

This is also fully compatible with the direction you have already settled on: **"the phoneme is the smallest executable pronunciation unit", rather than treating a 58-dim training index as the final phoneme ontology.**

In particular, it is recommended to **demote `PHN_DIM=58` from "phoneme identity definition" to "current model conditioning contract"**. This is the architectural boundary of this multilingual expansion most worth freezing now; otherwise, when Cantonese, English, and other languages are added later, 58 dimensions will in turn hold the entire Canonical Identity system hostage.
