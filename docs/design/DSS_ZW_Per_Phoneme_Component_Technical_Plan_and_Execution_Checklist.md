# DSS-ZW: Per-Phoneme Component Technical Plan and Execution Checklist

> **Status banner (2026-10-02) — PCA PHASE FREEZE / MAINLINE PAUSED.**  
> This checklist remains the **composition-plane** long-term plan (ZW-00…ZW-25).  
> **Current execution authority** for Component Contract work:  
> `docs/design/Phoneme_Component_Architecture_C0_Completion.md` +  
> `docs/reports/DSS_Project_Status_and_Forward_Plan_2026-10-02.md` +  
> freeze record `DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md`.  
> **Frozen:** PCA-0/1/2 CLOSED · D3-R2 HOLD · Continuous LOCKED · PCF-6 LOCKED · PCA-3+ LOCKED · NSF NOT PRE-CERTIFIED.  
> **Reopen sequence (only):** Realization Quality Track → G1-C → re-evaluate D3-R2.  
> Invariant: **Renderer FAIL ⇏ Component FAIL**.  
> Do **not** execute ZW expansion phases as written until the reopen sequence completes.


Given the capability boundary already demonstrated by D-A9, I recommend not turning "per-phoneme components" into a new large-model project. Instead, formally define it as **DSS-ZW: Zero-Word Compositional Phonology / the per-phoneme compositional word-formation system**, serving as the upper control compiler on top of the existing Route-B / D-A1 Hybrid architecture.

The core goal is not "to train more phonemes," but to upgrade what has already been demonstrated:

> phoneme → geometry → articulation → word

into:

> **phoneme primitive → gesture primitives → contextual coarticulation → continuous articulatory score → physics → neural completion**

and to give every level its own independently verifiable gate.

Below is a complete plan that can be turned directly into engineering tasks.

---

# I. First Fix the Final Architecture

## 1. Overall Architecture

```text
                     Text / Phoneme sequence
                              │
                              ▼
                  ┌──────────────────────┐
                  │  ZW Phoneme Registry │
                  │                      │
                  │ /a/ /i/ /u/ ...     │
                  │ /p/ /t/ /k/ ...     │
                  │ /m/ /n/ /ŋ/ ...     │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │ Gesture Decomposition│
                  │                      │
                  │ constriction          │
                  │ voicing               │
                  │ velum                 │
                  │ lip/tongue            │
                  │ noise                 │
                  │ closure/release       │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │ Context Compiler      │
                  │                      │
                  │ prev/current/next     │
                  │ F0 / register         │
                  │ duration              │
                  │ stress/prosody        │
                  │ singer                │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │ Gesture Trajectory    │
                  │      G(t)             │
                  └──────────┬───────────┘
                             │
                 ┌───────────┼────────────┐
                 ▼           ▼            ▼
              A19/A44      nasal       events
              geometry      state       source
                 │           │            │
                 └───────────┼────────────┘
                             ▼
                      L3 physical layer
                             │
                             ▼
                  L4 neural completion
                             │
                             ▼
                         final audio
```

### One Principle Must Be Hard-Coded

**A phoneme is not geometry.**

A phoneme is:

> **A set of articulatory targets + gestures + events + timing constraints.**

Geometry is one continuous realization of those things under a specific context, F0, duration, and speaker condition.

---

# II. First Layer: Phoneme Registry

Establish:

```text
zw_phoneme_registry/
```

One declaration file per phoneme.

For example:

```yaml
phoneme: K

class: stop
place: dorsal
voicing: voiceless

gestures:
  - dorsal_constriction
  - velum_raise
  - voicing_suppression
  - release_burst

targets:
  constriction_location: dorsal
  constriction_area: <range>
  velum: raised
  glottis: unvoiced

events:
  - closure
  - release
  - burst

duration:
  closure_ratio: ...
  release_ratio: ...

context:
  before_front_vowel: ...
  before_back_vowel: ...

verification:
  closure_present: true
  release_present: true
  burst_present: true
```

---

# III. Do Not Build Dozens of Independent Phoneme Models at the Start

The first stage builds an **articulatory primitive library**.

Recommended minimum:

## A. Vocalic primitives

```text
VOWEL_OPEN
VOWEL_FRONT
VOWEL_BACK
VOWEL_ROUND
VOWEL_UNROUND
VOWEL_HIGH
VOWEL_LOW
```

Then:

```text
/a/ = open + low + central
/i/ = high + front + unround
/u/ = high + back + round
/e/ = mid + front
/o/ = mid + back + round
```

This way `/i/` and `/e/` do not have to be learned completely independently.

---

# IV. Consonant Primitives

## Closure

```text
LABIAL_CLOSURE
ALVEOLAR_CLOSURE
DORSAL_CLOSURE
```

## Constriction

```text
LABIAL_NARROW
ALVEOLAR_NARROW
PALATAL_NARROW
DORSAL_NARROW
GLOTTAL_NARROW
```

## Voicing

```text
VOICE_ON
VOICE_OFF
VOICE_TRANSITION
```

## Velum

```text
VELUM_RAISE
VELUM_LOWER
VELUM_TRANSITION
```

## Source

```text
PERIODIC_SOURCE
ASPIRATION
FRICTION
BURST
NASAL_SOURCE
```

## Transition

```text
LIP_APPROACH
TONGUE_APPROACH
TONGUE_RELEASE
GLIDE_APPROACH
GLIDE_RELEASE
```

Ultimately:

```text
phoneme
    ↓
gesture bundle
```

and not:

```text
phoneme
    ↓
independent neural network
```

---

# V. Phoneme Class Coverage

Advance in order of **articulatory mechanism**, not in the lexical order of a language.

## Phase P0: vowels

```text
a i u e o
```

## Phase P1: sonorants

```text
m n ŋ
l
j w
```

## Phase P2: stops

```text
p b
t d
k g
```

## Phase P3: fricatives

```text
f s ʃ h
```

## Phase P4: affricates

```text
ts dz
tʃ dʒ
```

## Phase P5: language-specific

For example, Cantonese:

```text
p t k
m n ŋ
f s h
l
j w
...
```

plus:

```text
final consonants
codas
tone-conditioned variants
```

---

# VI. Second Layer: Gesture Graph

Do not let each phoneme directly output A44.

First establish:

```text
phoneme
  ↓
gesture graph
```

For example `/k/`:

```text
          /k/
           │
    ┌──────┼────────┐
    ▼      ▼        ▼
 dorsal  velum   voicing
closure  raise     off
    │
    ▼
 release
    │
    ▼
 burst
```

`/s/`:

```text
/s/
 │
 ├── anterior constriction
 ├── voicing off
 └── frication source
```

`/m/`:

```text
/m/
 │
 ├── lip closure
 ├── velum lower
 └── nasal source
```

This way components can be shared when phonemes are combined.

---

# VII. Third Layer: Gesture Scheduler

This is the core of the whole system.

Inputs:

```text
phoneme sequence
F0
duration
stress
tone
speaker
```

Output:

```text
gesture timeline
```

For example:

```text
/k a/
```

is not:

```text
K geometry
AAAA geometry
```

but rather:

```text
time →

K closure
██████

K release
      ██

transition
        ████████

A target
             █████████████
```

Finally generating:

```text
G(t)
```

---

# VIII. Coarticulation Must Be Built Explicitly

At minimum establish:

```text
C(prev, current, next)
```

and not:

```text
C(current)
```

Recommended for the first version:

```text
context = previous + current + next
```

i.e.:

```text
3-phone window
```

For example:

```text
/k a/
/k i/
/k u/
```

allowing the actual trajectory of `/k/` to differ.

---

# IX. Do Not Hand All Coarticulation to the Neural Network

What should be adopted here is:

> **Rule-based prior + small learned residual**

rather than fully neural.

For example:

```text
G(t)
=
G_phoneme
+
G_context_rule
+
ΔG_neural
```

where:

```text
|ΔG_neural| ≤ bound
```

This avoids going back to:

> black-box audio → geometry

This is consistent with the earlier A12 / bounded-residual experience: the learned part is suited to local refinement, not to seizing back the entire control plane.

---

# X. Fourth Layer: Articulatory State

Do not store only:

```text
A44
```

Recommended per-frame storage:

```text
A19
A44

tongue_position
tongue_aperture
lip_aperture
lip_rounding

velum
glottal_state

voicing
frication
burst

gesture_state
event_state
```

Only then can one later truly explain:

> why this phoneme produced this acoustic result.

---

# XI. Geometry Output Should Be a "Trajectory," Not a Point

Final:

```text
A44[t,44]
```

should satisfy:

### ① Physical validity

```text
A_i > A_min
A_i < A_max
```

### ② Smoothness

```text
|A_i(t)-A_i(t-1)| < bound
```

### ③ Gesture consistency

For example, closure:

```text
A_min → release → open
```

must not produce:

```text
open → closure → open → closure
```

such a non-physiological trajectory.

---

# XII. Fifth Layer: Event Compiler

Generate short-time events separately.

For example:

```text
/k/

closure
release
burst
```

```text
/s/

frication onset
frication sustain
frication offset
```

```text
/m/

nasal onset
nasal sustain
nasal offset
```

Events should have:

```yaml
event: burst

start: t
duration: d

strength: s
spectral_band: [f1, f2]

source: burst
```

and then enter L3.

---

# XIII. Especially Important: Build an Evaluation System Where "Events Are Not Drowned out by MCD"

D-A9 has already proven:

> the MCD spread of articulation variants is only 0.11 dB, yet human ears can hear the articulation differences.

Therefore the following must be added:

```text
Event-level metrics
```

For example:

### Stop

```text
closure duration
burst presence
burst timing
burst energy
VOT
```

### Fricative

```text
frication duration
frication energy
spectral centroid
spectral slope
```

### Nasal

```text
nasal onset
nasal energy
nasal/oral energy ratio
```

---

# XIV. Sixth Layer: L3 Physical Rendering

L3 is not responsible for "making it sound pretty."

It is responsible for:

```text
geometry
+
source
+
event
+
nasal branch
→
physical skeleton
```

This layer should be as deterministic as possible.

At the same time, the lesson from DEF-01 implies:

> the KL renderer itself is no longer treated as a permanent "physical oracle" that must never change.

If KL has model-family limitations on certain strongly constricted profiles, one should allow:

```text
KL
Webster
FDTD
validated surrogate
```

to serve as replaceable backends.

But:

**the upstream gesture contract stays unchanged.**

---

# XV. Seventh Layer: L4

The responsibilities of L4 must be made explicit:

### May do

```text
speaker coloration
glottal texture
breathiness
roughness
micro-timbre
HF texture
residual envelope correction
```

### May not do

```text
erase phoneme identity
erase articulation
erase geometry intervention
replace timing
replace F0
```

In particular:

> L4 must not re-render different geometries into identical sound.

---

# XVI. Establish the Core Architecture Gate: Geometry Intervention

This is a hard threshold that must be added to the execution checklist.

Fix:

```text
text
speaker
reference
F0
timing
random seed
```

and change only:

```text
gesture / geometry
```

For example:

```text
/i/ → /u/
```

Check:

```text
F1 changes
F2 changes
final audio changes
human ABX changes
```

The following chain must form:

```text
geometry intervention
       ↓
predicted acoustic direction
       ↓
measured acoustic change
       ↓
perceptual change
```

Otherwise:

> DSS geometry is only metadata.

---

# XVII. Establish the Full ZW-1 – ZW-8 Gates

This is the part I suggest formally writing into `VERIFICATION_CRITERIA_INDEX.md`.

| Gate     | Test                          |
| -------- | ----------------------------- |
| **ZW-1** | unseen word                   |
| **ZW-2** | unseen syllable               |
| **ZW-3** | unseen phoneme sequence       |
| **ZW-4** | unseen phoneme transition     |
| **ZW-5** | unseen speaker                |
| **ZW-6** | unseen F0/register            |
| **ZW-7** | unseen duration/prosody       |
| **ZW-8** | unseen gesture combination    |

---

# XVIII. The Most Important Experiment: The Compositional Generalization Matrix

Do not only do train/test random splits.

Do this:

```text
                speaker
                  │
          ┌───────┼───────┐
          ▼       ▼       ▼
       known    unseen   mixed
          │
 phoneme sequence
          │
    ┌─────┼─────┐
    ▼     ▼     ▼
  seen  novel  novel transition
```

Ultimately forming:

| Condition | Word   | Phone seq | Speaker |
| --------- | ------ | --------- | ------- |
| A         | seen   | seen      | seen    |
| B         | unseen | seen      | seen    |
| C         | unseen | unseen    | seen    |
| D         | unseen | unseen    | unseen  |

where **C/D are the true zero-word compositional tests**.

---

# XIX. Avoid a Current Potential Trap in V2: Retrieval Leakage

Earlier V2:

> reference library + physical best-of-K → 6.13 dB

has already proven that distributed candidate selection is valuable.

But upon entering the ZW system, one must especially guard against:

```text
test word
→ retrieve a similar reference
→ essentially reproduce the reference
```

That is not genuine word formation.

Therefore the following must be done:

### Reference exclusion

For test words:

```text
all same-word references forbidden
```

Further:

```text
same syllable
same phoneme sequence
same singer
```

controlled separately.

---

# XX. K Candidates Must Also Be Strictly Controlled

It must not be the case that:

```text
K=1 → 12 dB
K=100 → 5 dB
```

and then treat 5 dB as model capability.

Must produce:

```text
K = 1
K = 2
K = 4
K = 8
K = 16
```

curves.

Final report:

```text
performance vs K
```

and determine the production K.

---

# XXI. How Training Data Should Be Organized

Do not start by collecting a massive vocabulary.

Prioritize establishing:

## Phoneme-balanced corpus

Per phoneme:

```text
initial
medial
final
```

covered as much as possible.

## Transition-balanced corpus

For example:

```text
V→V
C→V
V→C
C→C
```

## Context-balanced

```text
front vowel
back vowel
high F0
low F0
short
long
```

## Speaker-balanced

Per speaker:

```text
multiple phonemes
multiple phoneme combinations
multiple F0
multiple durations
```

---

# XXII. Data Splitting Must Prevent Leakage

The important thing is not a random frame split.

There must at least be:

```text
word-disjoint
syllable-disjoint
phoneme-sequence-disjoint
speaker-disjoint
```

otherwise zero-word composition cannot be proven.

---

# XXIII. Suggested Model Structure

The first version does not need a large model.

Recommended:

```text
Phoneme embedding
      +
gesture embedding
      +
context embedding
      +
F0
      +
duration
      +
prosody
      ↓
small temporal model
      ↓
gesture trajectory
```

Candidates:

```text
MLP
GRU
TCN
small Transformer
```

The point is not model scale.

The point is:

> **the model may only correct within the space permitted by the gesture contract.**

---

# XXIV. Recommended Addition: "Primitive Parameter Sharing"

For example:

```text
/k/
/g/
/ŋ/
```

share:

```text
DORSAL_GESTURE
```

and learn only:

```text
voicing
timing
strength
```

Likewise:

```text
/p/
/b/
/m/
```

share:

```text
LABIAL_GESTURE
```

This substantially improves:

* data efficiency
* unseen-combination generalization
* interpretability
* cross-lingual extensibility

---

# XXV. Ultimately a Three-Level Learning Structure Can Form

## Level 1: Primitive

```text
gesture primitive
```

Learns:

```text
shared
```

---

## Level 2: Phoneme

```text
primitive composition
```

Learns:

```text
phoneme-specific residual
```

---

## Level 3: Context

```text
phoneme + neighbor + prosody
```

Learns:

```text
coarticulation residual
```

i.e.:

```text
G =
G_primitive
+
G_phoneme
+
G_context
+
G_singer
```

but each term has a bound.

---

# XXVI. Singer Adaptation Goes Last

Do not let the singer directly rewrite the phoneme definition.

Correct:

```text
shared phoneme primitive
        ↓
shared gesture trajectory
        ↓
singer adapter
        ↓
small physical variation
```

and not:

```text
singer
→ completely different /k/
```

Only this preserves the core value of D5.

D-A9 has currently confirmed that the design requirement of a shared, singer-independent CoreArtic plus a per-singer adapter is met.

---

# XXVII. Complete Execution Phases

## Phase Z0 — Contract Freeze

**Goal: define interfaces, do not train.**

### Checklist

* [ ] Define the phoneme registry schema
* [ ] Define the gesture registry schema
* [ ] Define the event schema
* [ ] Define the articulatory state
* [ ] Define the A19/A44 interface
* [ ] Define the timing interface
* [ ] Define the F0/prosody interface
* [ ] Define the singer adapter interface
* [ ] Define the L3 interface
* [ ] Define the L4 interface
* [ ] Define ZW-1–ZW-8
* [ ] Define the intervention gate
* [ ] Define the leakage rules

**Gate: Z0 PASS**

---

# XXVIII. Phase Z1 — Vowel Primitives

Establish:

```text
/a/
/i/
/u/
/e/
/o/
```

### Checklist

* [ ] static vowel target
* [ ] F1/F2 target
* [ ] A19 trajectory
* [ ] A44 trajectory
* [ ] duration
* [ ] F0
* [ ] context
* [ ] singer adapter
* [ ] physical rendering
* [ ] L4 completion

### Gate

* [ ] vowel ABX
* [ ] F1 error
* [ ] F2 error
* [ ] intervention
* [ ] unseen word
* [ ] unseen duration
* [ ] unseen F0

---

# XXIX. Phase Z2 — Sonorants

```text
m n ŋ l j w
```

### Gate

* [ ] nasal branch
* [ ] glide transition
* [ ] lateral articulation
* [ ] V→C
* [ ] C→V
* [ ] C→C
* [ ] unseen sequence

---

# XXX. Phase Z3 — Stops

```text
p b t d k g
```

Focus:

```text
closure
release
burst
VOT
```

### Gate

* [ ] closure detection
* [ ] burst detection
* [ ] VOT
* [ ] timing
* [ ] human ABX
* [ ] geometry intervention

---

# XXXI. Phase Z4 — Fricatives

```text
f s ʃ h
```

Focus:

```text
constriction
noise source
front cavity
spectral shape
```

### Gate

* [ ] frication detection
* [ ] duration
* [ ] spectral centroid
* [ ] energy
* [ ] vowel transition
* [ ] word intelligibility

---

# XXXII. Phase Z5 — Complex Phonemes

```text
affricates
clusters
codas
language-specific finals
```

True combinatorial ability begins to be tested here.

---

# XXXIII. Phase Z6 — Compositional Stress Test

This is the most critical phase.

Establish:

```text
unseen word
unseen syllable
unseen sequence
unseen transition
unseen speaker
unseen F0
unseen duration
unseen gesture combination
```

### Must be reported simultaneously

```text
objective
perceptual
physical
generalization
```

and not only LSD.

---

# XXXIV. Phase Z7 — L4 Robustness

Do:

```text
L4 off
L4 weak
L4 normal
L4 strong
```

Test:

> does the geometry intervention still pass through to the final audio?

If:

```text
L4 strong
```

erases the intervention:

**NO-GO.**

---

# XXXV. Phase Z8 — Production Compiler

Only at the end compile:

```text
phoneme sequence
```

into:

```text
gesture score
```

forming:

```text
Text
 ↓
ASR/lexicon
 ↓
phoneme
 ↓
ZW compiler
 ↓
gesture score
 ↓
A44
 ↓
L3
 ↓
L4
 ↓
audio
```

---

# XXXVI. Final Acceptance Matrix

Recommended table for the final report:

| Dimension            | Gate   | PASS condition                          |
| -------------------- | ------ | --------------------------------------- |
| Word composition     | ZW-1   | unseen words are recognizable           |
| Syllable composition | ZW-2   | unseen syllables are recognizable        |
| Sequence composition | ZW-3   | unseen phone sequences are recognizable  |
| Transition           | ZW-4   | unseen transitions keep the correct trajectory |
| Speaker              | ZW-5   | unseen speaker does not break composition |
| F0                   | ZW-6   | a register change does not break identity |
| Timing               | ZW-7   | a duration change does not break identity |
| Gesture              | ZW-8   | new gesture combinations work           |
| Physics              | P-GATE | geometry is legal                       |
| Acoustic             | A-GATE | F1/F2/event directions are correct      |
| Perceptual           | H-GATE | ABX / identification                   |
| Causality            | I-GATE | geometry intervention passes through L4 |
| Leakage              | L-GATE | no reference/test leakage              |
| Efficiency           | C-GATE | K / RTF / training cost are acceptable  |

---

# XXXVII. What the Final "Technical Ceiling" Should Strive For

I do not recommend defining the endpoint as:

> "Every phoneme has been trained."

That is only lexicon coverage.

The real ceiling should be:

### Level 1

**Unseen word generation**

↓

### Level 2

**Unseen phoneme sequence generation**

↓

### Level 3

**Unseen transition generation**

↓

### Level 4

**Unseen speaker + unseen sequence**

↓

### Level 5

**Intervention-consistent generation**

i.e.:

```text
changing /i/ → /u/
```

ultimately:

```text
geometry changed
↓
F1/F2 changed
↓
audio changed
↓
human hears the intended change
```

↓

### Level 6

**Composable gesture system**

For example:

```text
closure
+
voicing
+
nasalization
+
frication
+
glide
```

able to combine freely without retraining for every combination.

---

# XXXVIII. I Suggest Splitting the Engineering into These Tasks Right Now

```text
ZW-00  Contract / schema freeze
ZW-01  Primitive registry
ZW-02  Vowel primitive library
ZW-03  Sonorant primitives
ZW-04  Stop primitives
ZW-05  Fricative primitives
ZW-06  Gesture graph
ZW-07  Gesture scheduler
ZW-08  Coarticulation compiler
ZW-09  Event compiler
ZW-10  A19/A44 trajectory compiler
ZW-11  L3 integration
ZW-12  L4 integration
ZW-13  Geometry intervention gate
ZW-14  ZW-1 unseen-word gate
ZW-15  ZW-2 unseen-syllable gate
ZW-16  ZW-3 unseen-sequence gate
ZW-17  ZW-4 unseen-transition gate
ZW-18  ZW-5 unseen-speaker gate
ZW-19  ZW-6 F0/register gate
ZW-20  ZW-7 duration gate
ZW-21  ZW-8 gesture-combination gate
ZW-22  leakage audit
ZW-23  K-scaling audit
ZW-24  L4 suppression audit
ZW-25  final compositionality report
```

---

# XXXIX. Suggested GO / NO-GO Ordering

This is especially important: **do not finish all 25 tasks before judging the route.**

### First life-or-death gate

```text
ZW-02 vowel primitive
+
ZW-08 coarticulation
+
ZW-13 geometry intervention
```

If these three fail:

> it is not worth continuing to build a complete phoneme library.

---

### Second life-or-death gate

```text
ZW-04 stops
ZW-05 fricatives
ZW-09 event compiler
```

If these pass:

> it shows that componentization applies not only to vowel geometry but also covers real consonant articulation.

---

### Third life-or-death gate

```text
ZW-16 unseen sequence
ZW-17 unseen transition
```

This is what determines whether:

> **"per-phoneme components" is a real compositional architecture, or merely a more complicated lookup table.**

---

### Final architecture gate

```text
ZW-18 unseen speaker
+
ZW-21 gesture combination
+
ZW-24 L4 suppression
```

If these pass:

> **"shared zero-word-level word formation" can officially be listed as a core, non-removable capability of DSS.**

---

## Final Recommended DSS Architecture State

I would fix it as:

```text
                   DSS
                    │
        ┌───────────┴────────────┐
        ▼                        ▼
  COMPOSITION PLANE         PERCEPTUAL PLANE
        │                        │
 phoneme primitives          reference
        │                        │
 gesture primitives          neural completion
        │                        │
 context compiler             speaker adaptation
        │                        │
 articulatory trajectory       texture
        │                        │
        └───────────┬────────────┘
                    ▼
              PHYSICAL PLANE
                    │
               geometry
               source
               events
                    │
                    ▼
                  audio
```

Of these, what is most worth protecting is not any particular KL renderer, nor any current KAN network, but this middle part:

> **Phoneme → Gesture → Context → Articulatory trajectory**

because that is the true technical asset of "**zero-word-level word formation**."

And D-A9 has already proven that this asset is not a theoretical hypothesis: under the current implementation, DSS has already obtained 13 recognizable words from phoneme composition, and some were identifiable on first listen. At the same time, the report explicitly shows that the final naturalness is still below DDSP-SVC, so the next stage should be to **strengthen this composition/control plane while letting the neural renderer take on perceptual completion**, rather than returning to the route of "a purely physical renderer must independently solve all naturalness."

**Therefore, I recommend registering ZW-00–ZW-25 right now as an independent execution package, and setting ZW-13 (geometry intervention pass-through) and ZW-16/17 (unseen sequence / unseen transition) as the highest-priority architecture gates.**