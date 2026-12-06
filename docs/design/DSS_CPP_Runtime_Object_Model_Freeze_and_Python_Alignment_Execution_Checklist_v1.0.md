Yes. This stage should be defined as an independent **PCA-R / Runtime Contract Freeze**. The goal is not "write C++ now", but rather to first freeze a Runtime object model that is **language-agnostic, implementation-agnostic, portable, and extensible**, so that Python becomes the first implementation and C++ is only the second implementation.

Below is a complete execution checklist that can be landed directly into the project.

# DSS C++ Runtime Object Model Freeze and Python Alignment Execution Checklist v1.0

## 0. Overall goal

### 0.1 Stage goal

Without immediately undertaking a large-scale C++ rewrite:

1. Freeze the language-agnostic object model of the DSS Runtime;
2. Freeze the lifecycle, ownership, and state-passing relationships between objects;
3. Freeze a unified timeline;
4. Freeze the hierarchical relationships Phoneme → Syllable → Word → Sentence → Singing;
5. Freeze the RuntimeState required for continuous rendering;
6. Make the current Python implementation run strictly according to this model;
7. Forbid the Python implementation from producing further ad-hoc architectures that cannot be migrated to C++;
8. Provide a one-to-one implementation contract for the future C++ Runtime;
9. Allow future additions of phonemes, Renderers, Speakers, AI Planners, and physical models without breaking the Runtime ABI / object semantics;
10. Guarantee that the already-frozen Component / Identity / Physical / Realization / Certification architecture remains valid.

### 0.2 Core principle

```text
Runtime Model First
Implementation Second
C++ Migration Last
```

that is:

```text
Language-agnostic Contract
        ↓
Python Reference Runtime
        ↓
Verification
        ↓
C++ Runtime
```

rather than:

```text
Python code
        ↓
translated straight into C++
```

---

# 1. Final Runtime layering

Freeze as the following logical layers:

```text
L0  External Intent
        │
L1  Linguistic Plan
        │
L2  Phoneme Components
        │
L3  Execution / Trajectory
        │
L4  Speaker / Style Adaptation
        │
L5  Renderer
        │
L6  Continuous Audio
```

corresponding to:

```text
User / LLM
   ↓
Lyrics / Score / Controls
   ↓
LanguageGraph
   ↓
PhonemeComponent
   ↓
ExecutionContext
   ↓
Trajectory
   ↓
Renderer
   ↓
Continuous AudioBuffer
```

Forbidden:

```text
Phoneme → WAV
Phoneme → standalone renderer
Word → concatenate WAV
Sentence → concatenate WAV
```

---

# 2. Runtime core object freeze

The first stage only permits freezing the following core objects.

```text
Runtime
RuntimeContext
RuntimeState
Timeline
PhonemeComponent
PhonemeInstance
ExecutionContext
PhonemeState
Trajectory
Syllable
Word
Sentence
SingingNote
Renderer
RendererState
SpeakerProfile
AudioBuffer
Certification
```

The following objects are not placed into Core for now:

```text
LLM
GAN
specific neural architecture
specific KAN implementation
specific DSP backend
specific GPU backend
specific framework
specific vocoder
```

They may only be plugged in through an Adapter / Plugin.

---

# 3. DSSRuntime

## 3.1 Responsibilities

`DSSRuntime` is the lifecycle controller for the entire runtime.

Responsible for:

* initialization;
* time advancement;
* object scheduling;
* State lifecycle;
* Trajectory scheduling;
* Renderer scheduling;
* AudioBuffer management;
* Certification / Gate;
* snapshot / restore;
* deterministic execution.

Not responsible for:

* implementing the physics of concrete phonemes itself;
* implementing a specific Neural Renderer itself;
* implementing the language model itself;
* implementing concrete DSP algorithms itself.

---

## 3.2 Python prototype

```python
class DSSRuntime:
    def initialize(self, context): ...
    def load_plan(self, plan): ...
    def prepare(self): ...
    def step(self, dt): ...
    def render(self, duration): ...
    def finalize(self): ...
    def snapshot(self): ...
    def restore(self, snapshot): ...
```

Future C++:

```cpp
class DSSRuntime {
public:
    void initialize(const RuntimeContext&);
    void load_plan(const Plan&);
    void prepare();
    void step(double dt);
    void render(double duration);
    void finalize();

    RuntimeSnapshot snapshot() const;
    void restore(const RuntimeSnapshot&);
};
```

**Requirement: the Python API must first align strictly with this semantics.**

---

# 4. RuntimeContext

`RuntimeContext` is the read-only / quasi-read-only environment for a single run.

Recommended contents:

```text
sample_rate
audio_format
target_language
speaker_id
style_id
renderer_id
F0 regime
random_seed
observable_context
certification_policy
```

For example:

```python
RuntimeContext(
    sample_rate=44100,
    language="zh",
    speaker_id="s11",
    renderer_id="nsf",
    seed=7
)
```

### Freeze rules

`RuntimeContext`:

* does not store instantaneous audio state;
* does not store the current progress of a phoneme;
* does not store renderer-internal mutable state;
* must not be freely modified by a PhonemeComponent.

---

# 5. RuntimeState

This is the most core shared state of the future C++ Runtime.

Recommended:

```text
RuntimeState
├── current_time
├── current_frame
├── global_F0
├── global_energy
├── phrase_state
├── speaker_state
├── source_state
├── filter_state
├── articulation_state
├── renderer_state
└── continuity_state
```

In particular it must support:

```text
oscillator phase
source phase
filter memory
energy state
F0 state
articulation state
previous trajectory state
renderer state
```

### Core principle

```text
RuntimeState ≠ Configuration
```

Configuration is:

> How we intend to run.

State is:

> Where the system has currently reached in its run.

---

# 6. Timeline

Establish a unified global timeline.

All of:

```text
phoneme
syllable
word
sentence
note
F0
energy
articulation
breath
vibrato
audio
```

must be mapped onto the same Timeline.

For example:

```text
Timeline
0ms ───────────────────── 4000ms
      │        │      │
     /m/      /a/    /i/
      │        │      │
   syllable  syllable
      │
    note
```

Having each level own an independent time system and then stitching them together afterwards is forbidden.

---

# 7. PhonemeComponent

This is the smallest linguistic unit of the entire Runtime.

It must continue to carry:

```text
IdentityContract
PhysicalContract
RealizationContract
ArticulationContract
ObservableBinding
RendererBinding
Certification
```

but gains "executable capability".

Recommended freeze:

```python
class PhonemeComponent:
    component_id
    version
    identity
    physical_contract
    articulation_contract
    realization_contract
    renderer_binding
    observable_binding
    certification

    def initialize(...): ...
    def plan(...): ...
    def transition(...): ...
    def validate(...): ...
```

---

# 8. PhonemeInstance

The following must be completely separated:

```text
Component
```

from:

```text
one concrete utterance
```

For example:

```text
Component:
    /a/

Instance #1:
    /a/ @ 120Hz

Instance #2:
    /a/ @ 385Hz

Instance #3:
    /a/ @ speaker S11
```

Therefore:

```text
PhonemeComponent
        ↓
PhonemeInstance
```

rather than copying the Component.

---

# 9. ExecutionContext

This is the key that turns a static Component into an executable object.

Must include at least:

```text
component_id
speaker
F0
duration
energy
register
articulation target
source target
onset state
offset state
context-left
context-right
style
```

Future extensions may add:

```text
breathiness
tension
nasalization
expression
vibrato
```

but must obey:

> New fields must not break the semantics of old fields.

---

# 10. PhonemeState

Describes the state of a phoneme at the current moment.

For example:

```text
PhonemeState
├── normalized_time
├── F0
├── energy
├── articulation
├── source
├── register
├── onset_weight
├── steady_weight
├── offset_weight
└── context_effect
```

Requirement:

```text
PhonemeState(t)
```

must be able to vary continuously over time.

Forbidden:

```text
Phoneme = one fixed vector
```

---

# 11. Phoneme lifecycle

Unified and frozen as:

```text
CREATED
   ↓
INITIALIZED
   ↓
PLANNED
   ↓
ACTIVE
   ↓
TRANSITIONING
   ↓
COMPLETED
```

Exceptional states:

```text
INVALID
ABORTED
```

In particular, retain the current:

```text
IG-3 FAIL → ABORT
```

principle.

---

# 12. Phoneme Trajectory

This is the core of continuous singing later on.

Definition:

$$
T_p(t)=
\{
F_0(t),
E(t),
A(t),
S(t),
Q(t)
\}
$$

where:

* \(F_0(t)\): fundamental frequency;
* \(E(t)\): energy;
* \(A(t)\): articulation / configuration;
* \(S(t)\): source;
* \(Q(t)\): voice quality.

Trajectory is not responsible for the final waveform.

---

# 13. Syllable

Freeze:

```text
Syllable
├── onset
├── nucleus
├── coda
├── tone
├── duration
├── singing_note
├── trajectory
└── transition_plan
```

For example:

```text
/m/ → /a/
```

is not:

```text
render(m.wav)
+
render(a.wav)
```

but rather:

```text
/m/
 ↓
transition
 ↓
/a/
```

---

# 14. Word

Word is responsible only for:

```text
phoneme ordering
syllable ordering
lexical identity
boundary information
duration constraints
```

and is not directly responsible for:

```text
waveform
```

What Word outputs is:

```text
WordTrajectory
```

---

# 15. Sentence

Sentence adds:

```text
phrase
prosody
stress
pause
boundary
breath
F0 contour
energy contour
```

Core principle:

> A Sentence is a continuous trajectory, not a concatenation of Word WAVs.

---

# 16. SingingNote

Singing requires an independent musical object.

At minimum:

```text
note_id
pitch
onset
offset
duration
velocity
expression
lyric
syllable_binding
```

Establish:

```text
Note
 ↓
Syllable
 ↓
Phoneme
```

mapping relationships.

---

# 17. MusicalTrajectory

Unify:

```text
F0(t)
duration
energy(t)
expression(t)
vibrato(t)
breath(t)
register(t)
```

where:

> Vibrato / expression / phrase-level dynamics belong to Trajectory, not to Phoneme Identity.

---

# 18. SpeakerProfile

Speaker is responsible only for:

```text
source characteristics
spectral tilt
formant adaptation
loudness
breathiness
register behavior
vibrato style
```

SpeakerProfile is forbidden to rewrite:

```text
phoneme identity
phoneme inventory
language-level phoneme definition
```

Maintain:

```text
Canonical Component
        ↓
Speaker Adaptation
        ↓
Realization
```

---

# 19. Renderer

Renderer accepts only:

```text
Trajectory
RuntimeState
SpeakerState
RendererContext
```

and outputs:

```text
AudioBuffer
+
updated RendererState
```

The Renderer is forbidden to decide by itself:

```text
phoneme identity
lexical structure
sentence prosody
```

---

# 20. Renderer State

Must support continuous state:

```text
RendererState
├── oscillator_phase
├── source_phase
├── filter_state
├── neural_state
├── energy_state
├── previous_frame
└── backend_state
```

This is the foundation for solving the following later on:

```text
cluck
click
seam
phase discontinuity
boundary discontinuity
```

---

# 21. AudioBuffer

Keep only one continuous audio stream in the end.

For example:

```text
AudioBuffer
sample_rate = 44100
channels = 1/2
format = float32
```

The following are forbidden:

```text
phoneme.wav
syllable.wav
word.wav
sentence.wav
```

as intermediate exchange formats in the production Runtime.

WAV may serve as:

```text
debug/export
```

rather than as internal architecture.

---

# 22. Memory ownership rules

C++ ownership thinking must first be simulated during the Python stage.

Freeze:

```text
Runtime owns Plan
Runtime owns Instances
Runtime owns Timeline
Runtime owns RuntimeState
Runtime owns AudioBuffer
```

Component:

```text
Registry owns Component definitions
Instance references Component
```

Renderer:

```text
Runtime owns Renderer instance
```

Forbidden:

```text
PhonemeComponent → owns Runtime
Renderer → owns Runtime
Word → owns global AudioBuffer
```

Avoid circular dependencies.

---

# 23. Separation of Registry and Instance

In the end:

```text
Registry
    ↓
Component definition
    ↓
Instance
    ↓
Execution
```

For example:

```text
registry["zh.a.v1"]
        ↓
PhonemeComponent
        ↓
PhonemeInstance
        ↓
ExecutionContext
        ↓
Trajectory
```

---

# 24. Data immutability principle

The following objects are immutable in principle:

```text
Component definition
IdentityContract
PhysicalContract
Certification
Registry metadata
```

The following objects are mutable:

```text
RuntimeState
PhonemeState
Trajectory state
RendererState
AudioBuffer
```

This is an important foundation for C++ concurrency / real-time work later on.

---

# 25. Python Reference Runtime

Establish immediately:

```text
DSSRuntimePy
```

It is not temporary test code.

It must be treated as:

> **The Reference Implementation of the C++ Runtime.**

Recommended directory:

```text
DSS_project/
├── runtime/
│   ├── model/
│   │   ├── runtime_context.py
│   │   ├── runtime_state.py
│   │   ├── timeline.py
│   │   ├── phoneme_instance.py
│   │   ├── phoneme_state.py
│   │   ├── trajectory.py
│   │   ├── syllable.py
│   │   ├── word.py
│   │   ├── sentence.py
│   │   ├── singing_note.py
│   │   └── audio_buffer.py
│   │
│   ├── engine/
│   │   ├── runtime.py
│   │   ├── phoneme_engine.py
│   │   ├── trajectory_engine.py
│   │   ├── composition_engine.py
│   │   └── renderer_engine.py
│   │
│   └── contracts/
│       ├── runtime_contract.py
│       └── versioning.py
```

Do not create:

```text
dss/
```

Continue to obey the current project directory constraints.

---

# 26. The Python first stage only does "skeleton execution"

The first version does not pursue sound quality.

The following must work end-to-end first:

```text
/a/
 ↓
Instance
 ↓
ExecutionContext
 ↓
PhonemeState
 ↓
Trajectory
 ↓
Renderer
 ↓
AudioBuffer
```

then:

```text
/a/ + /i/
```

then:

```text
/ma/
```

then:

```text
妈妈
```

then:

```text
妈妈来了
```

and finally:

```text
lyrics + MIDI
```

---

# 27. The first batch of Runtime gates

Establish:

## RUNTIME-00

Object creation:

```text
PASS
```

## RUNTIME-01

Component → Instance:

```text
PASS
```

## RUNTIME-02

Instance → State:

```text
PASS
```

## RUNTIME-03

State → Trajectory:

```text
PASS
```

## RUNTIME-04

Trajectory → Renderer:

```text
PASS
```

## RUNTIME-05

Renderer → continuous AudioBuffer:

```text
PASS
```

## RUNTIME-06

/a/ → /i/ transition:

```text
PASS
```

## RUNTIME-07

Phoneme → Syllable:

```text
PASS
```

## RUNTIME-08

Syllable → Word:

```text
PASS
```

## RUNTIME-09

Word → Sentence:

```text
PASS
```

## RUNTIME-10

Sentence → SingingNote:

```text
PASS
```

## RUNTIME-11

SingingNote → continuous singing trajectory:

```text
PASS
```

---

# 28. Continuity gates

Independent gates must be added:

```text
CONT-01 phase continuity
CONT-02 source continuity
CONT-03 filter continuity
CONT-04 F0 continuity
CONT-05 energy continuity
CONT-06 articulation continuity
CONT-07 audio boundary continuity
```

"sounds acceptable" must not be used as the sole criterion.

---

# 29. Identity Regression

Every Runtime update must run:

```text
/a/
/i/
/u/
```

covering at least:

```text
F0 = 120
220
300
385
```

Continuing to use:

```text
P1.3
A5
G1-C
```

but it is necessary to distinguish:

```text
Component validity
Renderer validity
Perceptual validity
```

A Component must not be declared dead merely because the Runtime failed.

---

# 30. F0 Regime

Since it has already been found that:

```text
120 Hz ≠ 385 Hz
```

the Runtime must support the following from the first version:

```text
Regime-aware execution
```

For example:

```text
LOW
CORE
HIGH
```

but in the first version:

> Do not freeze the concrete thresholds.

The thresholds must come from the subsequent Realization Quality Track.

---

# 31. ObservableContext

Continue to preserve the current:

```text
F0
harmonic spacing
observable regime
instrument
```

because you have already proven that:

```text
F0=220
```

has an observable limitation.

Therefore:

```text
Runtime
 ↓
ExecutionContext
 ↓
ObservableContext
```

It is not permissible to assume that every F0 can use the same F1 estimator.

---

# 32. Certification must be detached from the Runtime

The Runtime may call:

```text
certification.validate(instance)
```

but:

```text
Certification
```

must not control in reverse:

```text
Component definition
```

Structure:

```text
Component
      ↓
Runtime
      ↓
Renderer
      ↓
Evidence
      ↓
Certification
```

rather than:

```text
Certification
      ↓
modify Component
```

---

# 33. Versioning

All Runtime objects must have:

```text
schema_version
object_version
component_version
renderer_version
```

For example:

```text
runtime_schema = 1
component_schema = 1
renderer_api = 1
```

When fields are added later:

```text
v1 → v1.x
```

is compatible.

Only a semantic break results in:

```text
v2
```

---

# 34. Extension Rule

Future additions of:

```text
nasal
stop
fricative
new renderer
new speaker
new language
new style
```

must obey:

```text
Existing Core Contract
        ↓
Extension
```

rather than:

```text
new feature
 ↓
modify the core Runtime semantics
```

---

# 35. AI/LLM interface

The future LLM must not directly access:

```text
RuntimeState
RendererState
AudioBuffer
```

and may only output:

```text
Intent
Plan
Constraints
```

For example:

```text
AI
 ↓
SingingPlan
 ↓
DSSRuntime
```

Therefore the Runtime reserves from the very beginning:

```text
Plan
StructuredIntent
ControlEnvelope
```

but does not implement an LLM.

---

# 36. C++ correspondence freeze

In the end this must be achieved:

| Python           | C++              |
| ---------------- | ---------------- |
| RuntimeContext   | RuntimeContext   |
| RuntimeState     | RuntimeState     |
| Timeline         | Timeline         |
| PhonemeComponent | PhonemeComponent |
| PhonemeInstance  | PhonemeInstance  |
| ExecutionContext | ExecutionContext |
| PhonemeState     | PhonemeState     |
| Trajectory       | Trajectory       |
| Syllable         | Syllable         |
| Word             | Word             |
| Sentence         | Sentence         |
| SingingNote      | SingingNote      |
| Renderer         | IRenderer        |
| RendererState    | RendererState    |
| AudioBuffer      | AudioBuffer      |
| Certification    | Certification    |

**One-to-one semantic mapping is the final goal.**

---

# 37. The C++ ABI is not frozen yet

For now only the following is frozen:

```text
semantic contract
```

and the following is not frozen for now:

```text
memory layout
ABI
SIMD implementation
threading implementation
GPU implementation
allocator
```

These belong to the C++ Migration stage.

---

# 38. Architectural debt forbidden in Python

After the Runtime is aligned, the following are forbidden:

### 38.1 WAV splicing as an internal mechanism

```text
FORBIDDEN
```

### 38.2 A phoneme internally calling the global renderer directly

```text
FORBIDDEN
```

### 38.3 Global mutable singleton

```text
FORBIDDEN
```

### 38.4 Implicit global F0

```text
FORBIDDEN
```

### 38.5 Implicit speaker state

```text
FORBIDDEN
```

### 38.6 Component modifying Registry

```text
FORBIDDEN
```

### 38.7 Renderer modifying Component identity

```text
FORBIDDEN
```

### 38.8 Arbitrarily extending core state with a Python dict

```text
FORBIDDEN
```

All formal state must go into a schema / model.

---

# 39. Schema first

For every core object, define first:

```text
schema
validation
serialization
version
```

and only then write the Python.

For example:

```text
PhonemeInstanceSchema
ExecutionContextSchema
TrajectorySchema
SingingNoteSchema
RuntimeSnapshotSchema
```

This way C++ can later be implemented directly against the schema.

---

# 40. Snapshot / Restore

Must be supported from the first version:

```python
snapshot = runtime.snapshot()
runtime.restore(snapshot)
```

Uses:

* debugging
* deterministic reproduction
* regression
* failure recovery
* future distributed rendering
* C++ migration validation

---

# 41. Deterministic Mode

Must provide:

```text
seed
deterministic=True
```

The same:

```text
Plan
+
Context
+
Component version
+
Renderer version
+
Seed
```

must produce a reproducible result.

The following is permitted:

```text
floating-point backend differences
```

but there must be an explicit tolerance.

---

# 42. Golden Test

Establish:

```text
runtime_golden/
```

containing at least:

```text
/a/
 /i/
 /u/

a-i
a-u
m-a
n-a

word
sentence
singing-note
```

Save for each:

```text
input plan
runtime snapshot
trajectory
observable summary
audio hash
```

Note:

> Bit-identical WAVs are not required.

Priority goes to comparing:

```text
trajectory
F0
energy
identity
boundary
spectral metrics
```

---

# 43. Python/C++ dual-implementation consistency test

Establish once the future C++ work begins:

```text
Python Reference
       ↕
Semantic Equivalence
       ↕
C++ Runtime
```

Compare:

```text
Plan
State
Trajectory
Observable
Audio statistics
```

rather than pursuing, in the first stage:

```text
sample-by-sample identical waveform
```

---

# 44. Migration Gate

C++ migration may only begin once the following conditions are met:

```text
RUNTIME-00 ~ RUNTIME-11 PASS
CONT-01 ~ CONT-07 PASS
Identity regression PASS
Snapshot/restore PASS
Deterministic mode PASS
Schema frozen
Versioning frozen
Python reference stable
```

otherwise:

```text
C++ Migration = HOLD
```

---

# 45. C++ Migration order

Strictly follow in the future:

```text
C++ RuntimeContext
        ↓
RuntimeState
        ↓
Timeline
        ↓
PhonemeInstance
        ↓
Trajectory
        ↓
AudioBuffer
        ↓
Renderer interface
        ↓
Existing renderer adapter
        ↓
Syllable
        ↓
Word
        ↓
Sentence
        ↓
Singing
```

Do not migrate the entire Renderer right at the start.

---

# 46. Renderer migration strategy

First:

```text
C++ Runtime
      ↓
Python Renderer Adapter
```

to verify that the Runtime is correct.

Then:

```text
C++ Runtime
      ↓
C++ Renderer
```

This makes it possible to separate:

```text
Runtime bug
```

from:

```text
Renderer bug
```

---

# 47. Performance Gate

These are only tested at the C++ stage:

```text
real-time factor
CPU usage
memory
latency
allocation
cache
GPU transfer
```

The first stage does not permit breaking the object model for the sake of performance.

---

# 48. Real-time Safety

The final Runtime must support:

```text
preallocated audio buffers
bounded memory
no unpredictable allocation
no blocking in audio callback
state continuity
```

but these are implementation constraints of the C++ Runtime and must not pollute the current Python semantic model.

---

# 49. Architecture Evolution Protocol

If the architecture changes in the future, for example by adding:

```text
new phoneme class
new articulation dimension
new source model
new trajectory type
new renderer
LLM planner
new singing style
```

it must follow:

```text
1. Proposal
2. Contract impact analysis
3. Schema change
4. Version decision
5. Python implementation
6. Regression
7. Certification
8. C++ mapping
```

and then be executed.

Forbidden:

```text
directly modifying the core objects
```

---

# 50. Architecture Compatibility Matrix

Establish:

```text
runtime_compatibility.json
```

recording:

```text
runtime schema
component schema
renderer API
speaker schema
trajectory schema
observable schema
certification schema
```

For example:

```json
{
  "runtime_schema": 1,
  "component_schema": 1,
  "trajectory_schema": 1,
  "renderer_api": 1,
  "observable_schema": 1
}
```

---

# 51. Actual execution order for the first stage

## Phase R0 — Contract Design

```text
[ ] R0-01 Runtime terminology freeze
[ ] R0-02 Object graph freeze
[ ] R0-03 Ownership rules
[ ] R0-04 Lifecycle rules
[ ] R0-05 State/config separation
[ ] R0-06 Timeline definition
[ ] R0-07 Versioning policy
[ ] R0-08 Extension policy
```

**Exit: Runtime Contract v1 FROZEN**

---

## Phase R1 — Python Object Model

```text
[ ] R1-01 RuntimeContext
[ ] R1-02 RuntimeState
[ ] R1-03 Timeline
[ ] R1-04 PhonemeInstance
[ ] R1-05 ExecutionContext
[ ] R1-06 PhonemeState
[ ] R1-07 Trajectory
[ ] R1-08 Syllable
[ ] R1-09 Word
[ ] R1-10 Sentence
[ ] R1-11 SingingNote
[ ] R1-12 AudioBuffer
```

**Exit: object model PASS**

---

## Phase R2 — Executable Phoneme

```text
[ ] R2-01 /a/ execution
[ ] R2-02 /i/ execution
[ ] R2-03 /u/ execution
[ ] R2-04 F0=120
[ ] R2-05 F0=220
[ ] R2-06 F0=300
[ ] R2-07 F0=385
[ ] R2-08 trajectory generation
[ ] R2-09 state transition
[ ] R2-10 renderer binding
```

**Exit: Executable Phoneme v1**

---

## Phase R3 — Continuous Transition

```text
[ ] R3-01 a→i
[ ] R3-02 a→u
[ ] R3-03 m→a
[ ] R3-04 n→a
[ ] R3-05 phase continuity
[ ] R3-06 source continuity
[ ] R3-07 filter continuity
[ ] R3-08 F0 continuity
[ ] R3-09 energy continuity
```

**Exit: Continuous Phoneme Runtime PASS**

---

## Phase R4 — Linguistic Composition

```text
[ ] R4-01 phoneme → syllable
[ ] R4-02 syllable → word
[ ] R4-03 word → sentence
[ ] R4-04 coarticulation
[ ] R4-05 duration propagation
[ ] R4-06 boundary handling
[ ] R4-07 phrase trajectory
```

**Exit: Continuous Linguistic Runtime PASS**

---

## Phase R5 — Singing Composition

```text
[ ] R5-01 MIDI Note
[ ] R5-02 Note → syllable
[ ] R5-03 syllable → phoneme
[ ] R5-04 note duration constraints
[ ] R5-05 F0(t)
[ ] R5-06 vibrato
[ ] R5-07 expression
[ ] R5-08 breath
[ ] R5-09 phrase contour
```

**Exit: Singing Runtime v1**

---

## Phase R6 — Runtime Certification

```text
[ ] R6-01 Identity regression
[ ] R6-02 Physical regression
[ ] R6-03 Realization regression
[ ] R6-04 Observable regime regression
[ ] R6-05 G1-C
[ ] R6-06 continuous audio
[ ] R6-07 deterministic reproduction
[ ] R6-08 snapshot/restore
```

**Exit: Python Reference Runtime CERTIFIED**

---

# 52. C++ Migration Entry Gate

Only when:

```text
R0 CLOSED
R1 CLOSED
R2 CLOSED
R3 CLOSED
R4 CLOSED
R5 CLOSED
R6 CLOSED
```

is:

```text
C++ Runtime = GO
```

otherwise:

```text
C++ Runtime = HOLD
```

---

# 53. Relationship to the current project state

The current state is recommended to be frozen as:

```text
D3-R2                 HOLD
PCA-0                 CLOSED
PCA-1                 CLOSED
PCA-2                 CLOSED

Executable Component  NEXT
Runtime Contract      NEXT
C++ implementation    FUTURE
Continuous singing    FUTURE
```

In other words:

```text
now:
design the Runtime Contract
        ↓
Python Reference Runtime
        ↓
Executable Phoneme
```

rather than:

```text
now → write C++ directly
```

---

# 54. Final architecture

Once complete, the target structure is:

```text
                 USER / LLM
                     │
                     ↓
              Structured Plan
                     │
                     ↓
              ┌──────────────┐
              │ DSSRuntime   │
              └──────┬───────┘
                     │
              ┌──────▼───────┐
              │   Timeline   │
              └──────┬───────┘
                     │
          ┌──────────▼──────────┐
          │ Linguistic Graph    │
          │ Sentence/Word/...   │
          └──────────┬──────────┘
                     │
              Phoneme Instances
                     │
              Executable Components
                     │
                Trajectories
                     │
             Speaker Adaptation
                     │
               Certified Renderer
                     │
              Continuous State
                     │
                AudioBuffer
                     │
                44.1/48 kHz
```

---

# 55. Final freeze principles

For the entire Runtime stage, only the following ten need be remembered:

1. **A Component is an identity, not a WAV.**
2. **An Instance is one concrete utterance.**
3. **ExecutionContext defines the conditions of the current utterance.**
4. **Trajectory describes change over time.**
5. **The Renderer is responsible for implementation, not for defining identity.**
6. **All layers share the same Timeline.**
7. **All continuous sound shares the RuntimeState.**
8. **The production Runtime does not splice phoneme WAVs.**
9. **Python is the Reference Implementation, not temporary code.**
10. **C++ is the second implementation of the Runtime, not the architecture itself.**

Final goal:

$$
\boxed{
\text{One Runtime}
+
\text{One Timeline}
+
\text{Persistent State}
+
\text{Composable Components}
+
\text{Continuous Renderer}
}
$$

rather than:

$$
\boxed{
\text{Many WAVs}
+
\text{Many Independent Models}
+
\text{Post-hoc Concatenation}
}
$$

---

# 56. Definition of PCA-R completion

Once all of the following hold, announce:

```text
PCA-R Runtime Contract = CLOSED
```

```text
[✓] Runtime object model frozen
[✓] Ownership frozen
[✓] Lifecycle frozen
[✓] Timeline frozen
[✓] State model frozen
[✓] Versioning frozen
[✓] Python Reference Runtime implemented
[✓] Executable /a i u/ implemented
[✓] Continuous transition implemented
[✓] Phoneme→Syllable implemented
[✓] Syllable→Word implemented
[✓] Word→Sentence implemented
[✓] SingingNote implemented
[✓] Continuous AudioBuffer implemented
[✓] Regression gates pass
[✓] Snapshot/restore pass
[✓] Deterministic mode pass
[✓] Architecture evolution protocol frozen
[✓] C++ mapping documented
```

At this point:

```text
C++ Runtime implementation = GO
```

but:

```text
C++ ABI / memory layout / backend optimization
```

can still be designed separately, without affecting the already-frozen Runtime Semantic Contract.

**I suggest placing this work before the current "Executable Phoneme" item, and treating it together as an independent PCA-R track.** The most important thing is not to write C++ immediately, but rather to first make the Python code **no longer able to create any object relationship that C++ cannot naturally express**.

This way, later expansion of the architecture from `/a i u/` to consonants, from speech to singing, from a single Renderer to multiple Renderers, and even hooking up an LLM, will all merely be adding capability on top of this Runtime rather than restructuring the foundation all over again.

