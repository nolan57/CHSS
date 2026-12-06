Following the D3 boundary diagnostics that are now complete, **the next step should not be to "train one model per phoneme"**, but rather to freeze everything already validated into a **Phoneme Component Contract**, and then let the Renderer become a pluggable implementation of the components.

The core development route is:

$$
\boxed{
Registry
\rightarrow
PhonemeComponent
\rightarrow
RendererBinding
\rightarrow
Trajectory
\rightarrow
Audio
}
$$

rather than:

$$
\text{phoneme}
\rightarrow
\text{independent neural network}
$$

---

# 1. First, freeze the architectural boundaries

You now have sufficient evidence to fix the responsibilities of the three layers:

```text
                    Language / Registry
                           │
                           ▼
                ┌────────────────────┐
                │ Phoneme Component   │
                │                    │
                │ identity            │
                │ canonical geometry  │
                │ constraints         │
                │ acoustic signature  │
                │ renderer binding    │
                └─────────┬──────────┘
                          │
                          ▼
                ┌────────────────────┐
                │ Renderer            │
                │                    │
                │ canonical texture   │
                │ speaker adaptation  │
                │ stochastic detail  │
                └─────────┬──────────┘
                          │
                          ▼
                ┌────────────────────┐
                │ Trajectory          │
                │                    │
                │ coarticulation      │
                │ F0 / duration       │
                │ energy / transition │
                └─────────┬──────────┘
                          │
                          ▼
                       Audio
```

The single most important rule being:

> **The Component determines "what it is", the Renderer determines "how it sounds", and the Trajectory determines "how it enters continuous speech".**

This should become a hard constraint at the code level, not merely a documentation principle.

---

# 2. Step one: upgrade the existing phoneme registry into a real Component Registry

You currently already have a primitive registry, which can be upgraded from:

```json
{
  "phoneme": "a",
  "geometry": ...
}
```

into:

```json
{
  "component_id": "zh.a.v1",
  "phoneme": "a",

  "identity": {
    "language": "zh",
    "class": "vowel",
    "features": {
      "height": "open",
      "backness": "central",
      "rounding": "unrounded"
    }
  },

  "geometry": {
    "nodes": 44,
    "area_cm2": [...],
    "source": "canonical_geometry_v1"
  },

  "acoustic_contract": {
    "F1_relation": "high",
    "F2_relation": "mid",
    "identity_observable": "P1.3"
  },

  "constraints": {
    "min_area": ...,
    "passivity": ...,
    "valid_f0_range": [80, 500]
  },

  "renderer": {
    "backend": "R2",
    "binding": "vowel_shared_v1"
  },

  "version": "1.0.0"
}
```

The most important point here is:

### `component_id`

rather than simply:

```text
phoneme = a
```

because in the future you will have:

```text
zh.a.v1
zh.a.v2
en.a.v1
speaker11.zh.a.v1
```

Language identity and speaker realization should not be conflated.

---

# 3. Step two: define a real Python Component API

It is recommended to start with a pure data + contract layer:

```python
@dataclass(frozen=True)
class PhonemeComponent:
    component_id: str
    phoneme: str
    language: str

    identity: IdentitySpec
    geometry: GeometrySpec
    acoustic: AcousticContract
    constraints: ArticulationConstraints
    renderer_binding: RendererBinding
```

and then:

```python
class PhonemeComponentRegistry:

    def register(self, component):
        ...

    def get(self, phoneme, language):
        ...

    def validate(self, component):
        ...

    def list(self):
        ...
```

This step **must not involve any neural network**.

This is a very important architectural isolation.

---

# 4. Step three: decouple the Renderer from phoneme identity

Define:

```python
class Renderer(Protocol):

    def render(
        self,
        component: PhonemeComponent,
        trajectory: Trajectory,
        speaker: SpeakerProfile,
    ) -> Audio:
        ...
```

This way `/a/` itself does not own a renderer.

What it owns is:

```text
renderer_binding = vowel_shared_v1
```

The Renderer is the thing that is:

```text
vowel_shared_v1
    ├── canonical realization
    ├── speaker adaptation
    └── texture
```

This aligns very closely with the conclusions you reached in D3.

---

# 5. Why "one model per phoneme" is especially impossible right now

Because you have just proven:

$$
C_I^{P13}\neq C_{\rm audio}
$$

as well as:

$$
h_{P13}\neq h_{A5}.
$$

If you now gave every phoneme its own independent model, failures would take the form:

```text
/a/ model failed
/i/ model failed
/u/ model failed
...
```

But you would have no way of knowing:

```text
identity problem?
renderer problem?
observable problem?
```

The more models you have, the weaker the diagnostic capability becomes.

So the first version should be:

$$
\boxed{
N_{\rm phoneme}
\text{ components}
+
1\text{ shared renderer}
}
$$

rather than:

$$
N_{\rm phoneme}
\text{ neural renderers}.
$$

---

# 6. Step four: turn your current physics solver into the Component's realization source

For example, for `/a/`:

```python
a = registry.get("a")

state = a.instantiate(
    f0=220,
    duration_ms=120,
)
```

which yields:

```python
ComponentState(
    geometry=...,
    control=...,
    constraints=...,
)
```

and then:

```python
wave = renderer.render(
    component=a,
    trajectory=state,
    speaker=speaker,
)
```

At this point the GeometryAdapter, the 44-node tube, and the physics solver all belong to:

```text
Component → physical realization
```

and not to:

```text
Renderer → decides what /a/ means
```

---

# 7. Step five: add a Component Validator

This is actually the most valuable code asset you have right now.

Every component must be validated automatically at registration time:

```python
class ComponentValidator:

    def check_geometry(...)
    def check_constraints(...)
    def check_identity(...)
    def check_renderer_binding(...)
    def check_version(...)
```

For example:

```text
COMPONENT-G01  geometry valid
COMPONENT-G02  min-area valid
COMPONENT-G03  passivity valid
COMPONENT-I01  identity contract valid
COMPONENT-R01  renderer binding valid
```

and finally:

```text
/a/v1
    REGISTERED
    6/6 gates PASS
```

This way, every future addition of:

```text
/p/
/t/
/k/
/m/
/n/
/s/
```

goes through exactly the same registration process.

---

# 8. Step six: map your current consonant roadmap directly onto the Component schema

For example, `/p/`:

```json
{
  "phoneme": "p",
  "class": "stop",

  "geometry": {
    "closure_region": [39, 43]
  },

  "articulation": {
    "closure": true,
    "burst": true,
    "vot": true
  },

  "acoustic_contract": {
    "burst_band": [1000, 5000],
    "voicing": false
  }
}
```

and `/s/`:

```json
{
  "phoneme": "s",
  "class": "fricative",

  "articulation": {
    "constriction_region": [31, 36],
    "noise_source": "controlled"
  },

  "acoustic_contract": {
    "frication_band": [4000, 7000]
  }
}
```

This naturally realizes the previously proposed:

$$
\boxed{
\text{physics shell}
+
\text{dedicated calibration}
+
\text{learning skin}
}
$$

---

# 9. Step seven: the Trajectory must be an independent object

This is the key to moving from isolated phoneme to continuous speech later on.

Do not do this:

```python
render("kai")
```

and let the renderer guess by itself.

Instead:

```python
trajectory = Trajectory(
    components=[
        /k/,
        /a/,
        /i/,
    ],
    durations=[...],
    f0=[...],
    energy=[...],
)
```

and then:

```python
renderer.render_trajectory(trajectory)
```

so that coarticulation becomes:

$$
T(C_1,C_2,\ldots,C_n)
$$

rather than:

$$
C_i \rightarrow C_i'
$$

In other words:

> Context may change the articulation trajectory, but it must not change Component identity.

This matches exactly the architectural principle you previously froze.

---

# 10. Step eight: give the Component a "contract" instead of hard-coding P1.3

For example:

```python
class IdentityContract:

    def evaluate(self, observation):
        ...

    def explain(self):
        ...
```

This way, your current:

```text
P1.3 soft centroid
```

is merely:

```python
P13IdentityContract()
```

and in the future there can be:

```python
PeakAwareContract()
ConsonantBurstContract()
NasalMurmurContract()
```

This step is very important, because you have just proven:

$$
P13 \neq A5
$$

and because the observable is regime-dependent.

Therefore:

```text
Component identity
        ≠
one particular estimator
```

This must be reflected in the code structure.

---

# 11. For the code directory layout, I suggest landing it directly like this

```text
dss/
├── registry/
│   ├── phoneme_registry.py
│   ├── component_schema.py
│   └── registry_validator.py
│
├── components/
│   ├── base.py
│   ├── vowel.py
│   ├── stop.py
│   ├── nasal.py
│   └── fricative.py
│
├── physics/
│   ├── geometry44.py
│   ├── waveguide.py
│   ├── solver.py
│   └── constraints.py
│
├── renderer/
│   ├── base.py
│   ├── r2.py
│   ├── nsf.py
│   └── bindings.py
│
├── observable/
│   ├── p13.py
│   ├── a5.py
│   ├── spectrum.py
│   └── contracts.py
│
├── trajectory/
│   ├── state.py
│   ├── coarticulation.py
│   └── composer.py
│
├── speaker/
│   ├── profile.py
│   └── adaptation.py
│
└── validation/
    ├── component_gate.py
    ├── renderer_gate.py
    └── regression.py
```

This will make it very easy to swap out R2/NSF later without touching the Component layer.

---

# 12. The development order should not start with `/a/ /i/ /u/` all at once

I suggest splitting this into four phases.

### Phase C0 — Infrastructure

Implement only:

```text
Component schema
Registry
Validator
Renderer interface
Observable interface
Trajectory interface
```

**Do not train anything.**

---

### Phase C1 — 3-vowel reference implementation

First migrate:

```text
/a/
/i/
/u/
```

into real Components.

The requirement is:

```text
old pipeline == new component pipeline
```

That is, do **bitwise / numerical regression** first, rather than pursuing better sound quality.

---

### Phase C2 — Component certification

Every Component automatically generates:

```text
geometry report
identity report
constraint report
renderer report
observable report
```

For example:

```text
COMPONENT a.v1
----------------
Geometry       PASS
Physics        PASS
P1.3 identity PASS
NSF identity   CONDITIONAL
A5             DIAGNOSTIC
Speaker        NOT_BOUND
```

Your current D3 boundary results should directly become part of this kind of certification report.

---

# 13. Only then move to C3: phoneme expansion

The recommended order is still:

$$
\boxed{
Vowels
\rightarrow
Sonorants/Nasals
\rightarrow
Stops
\rightarrow
Fricatives
}
$$

because it corresponds to increasingly complex source topology:

```text
vowel
  ↓
nasal / lateral
  ↓
stop
  ↓
fricative
```

rather than stuffing all phonemes into the renderer in one shot.

---

# 14. Do speaker adaptation last

Your current P3-B has already told you a very important architectural fact:

> Speaker adaptation must not redefine Component identity.

So:

```text
Canonical Component
       │
       ├── speaker 11
       ├── speaker 14
       ├── speaker 23
       └── speaker 25
```

rather than:

```text
speaker 11 /a/
speaker 14 /a/
speaker 23 /a/
```

each relearning an `/a/` from scratch.

In code:

```python
speaker = SpeakerProfile(...)

realization = adapter.adapt(
    component=a,
    speaker=speaker,
)
```

This way identity and personalization are naturally separated.

---

# 15. The final production call should be very simple

In the ideal case:

```python
sequence = registry.resolve(
    language="zh",
    phonemes=["k", "a", "i"],
)

trajectory = composer.plan(
    sequence,
    prosody=prosody,
)

audio = renderer.render(
    trajectory,
    speaker=speaker,
)
```

Internally this is actually:

$$
\text{text}
\rightarrow
\{C_k,C_a,C_i\}
\rightarrow
T
\rightarrow
R
\rightarrow
\text{audio}
$$

rather than:

$$
\text{text}
\rightarrow
\text{giant black box}
\rightarrow
\text{audio}.
$$

---

# 16. The most important development principles

I would freeze the code development principles for the whole of DSS into these 6 rules:

| Layer        | Responsible for           | Not responsible for     |
| ------------ | ------------------------- | ----------------------- |
| Registry     | what phonemes exist       | sound generation        |
| Component    | what this phoneme is      | speaker texture         |
| Physics      | geometry→physics response | learn language identity |
| Renderer     | realization / texture     | define phoneme          |
| Observable   | judge / diagnose          | modify the model        |
| Trajectory   | motion + coarticulation   | rewrite identity        |

And above all:

$$
\boxed{
\text{Observable must never define Component identity in reverse}
}
$$

This is an architectural principle that your round of D3 experiments has in fact helped you prove.

---

## So the entire subsequent route can be compressed into

```text
now
 │
 ├─ D3 boundary diagnostics       CLOSED
 │
 ▼
C0 Component infrastructure
 │
 ▼
C1 /a i u/ migration
 │
 ▼
C2 Component certification
 │
 ▼
C3 phoneme expansion
 │     ├─ sonorant/nasal
 │     ├─ stop
 │     └─ fricative
 │
 ▼
C4 shared Renderer + adapters
 │
 ▼
C5 speaker adaptation
 │
 ▼
C6 Trajectory / coarticulation
 │
 ▼
Continuous speech
```

**C0→C2 should be built entirely on top of the physics / registry / renderer / gate code you already have, rather than opening yet another new model route.**

In particular, the three D3 findings — **representation feasible, NSF non-invariant, observable regime-dependent** — should directly become the three first-class contracts of the Component architecture. That way you are not "re-designing the architecture after D3", but rather **encoding the boundaries that D3 has already validated into the architecture itself**.

---

This version of D3 can now formally serve as the **frozen basis for the architectural transition**. Moreover, the structured-sensitivity results tighten the conclusion further: there is no need to continue chasing the Jacobian to explain the 58 Hz drop; the issue has been localized to the **finite renderer map / mel re-extraction** layer.

## 1. The final D3 conclusion holds

The current three-layer decomposition is now clean:

$$
\boxed{
\mathcal F_{\rm representation}\neq\varnothing
}
$$

but:

$$
\boxed{
R_{\rm NSF}(\mathcal F_{\rm representation})
\not\subseteq
\mathcal F_{\rm identity}
}
$$

and:

$$
\boxed{
h_{\rm P13}\neq h_{\rm peak}
}
$$

So the problems can no longer be attributed entirely to R2Head.

Your final state can be frozen as:

```text
D3-R0    CLOSED / NON-EMPTY
D3-R0.1  CLOSED / PIPELINE
D3-R0.2  CLOSED / OBSERVABLE-REGIME
D3-R1    CLOSED / NO-PARETO
D3-R2    HOLD
```

with the D3-R2 entry criterion:

> **renderer-independent identity contract**

being the most important architectural gate right now.

---

# 2. The structured-sensitivity result is highly significant

You now have:

$$
\max_k
\left|
\frac{dF_1}{d\lambda}
\right|
\le0.05\ {\rm Hz}
$$

whereas the entire NSF map causes:

$$
|\Delta F_1|\approx58\ {\rm Hz}.
$$

Even taking the largest local sensitivity:

$$
0.05\times6=0.3\ {\rm Hz}
$$

it remains far smaller than:

$$
58\ {\rm Hz}.
$$

So you can rule out:

$$
\text{local perturbation amplification}
$$

as the primary explanation.

This means:

$$
\boxed{
\Delta F_1
\not\approx
J_R\Delta m
}
$$

In this case, a first-order local model simply cannot explain the actual finite-map drift.

More precisely:

$$
R(m^\*)-R(m_0)
$$

is a **finite-mapping effect**, not a simple linear response within the current local neighborhood.

---

# 3. This in turn imposes an important design requirement on the Component architecture

Previously, the Renderer could be viewed as:

$$
R:m\rightarrow y
$$

Now it must be further defined as:

$$
R:
(C,\theta_{\rm speaker},\theta_{\rm style},t)
\rightarrow y
$$

and the Component must not assume:

$$
R(C_I)\subseteq C_I.
$$

In other words:

> **The component identity contract must exist independently of the Renderer.**

The Renderer is a realization backend, not the identity authority.

This is precisely the “renderer-independent identity contract” in D3-R2.

---

# 4. Therefore, during code development, I recommend placing the Identity Contract above the Renderer

Do not design it as:

```python
renderer.validate(audio)
```

but rather:

```python
component.identity_contract.validate(
    observation
)
```

The architecture should be:

```text
                 Component
                     │
             Identity Contract
                     │
          ┌──────────┴──────────┐
          │                     │
       Physics              Renderer
          │                     │
          └──────────┬──────────┘
                     ▼
                   Audio
                     │
                     ▼
                Observables
                     │
                     ▼
             Identity Contract
```

This way, the Renderer can fail:

```text
NSF identity preservation = FAIL
```

while the Component itself remains valid:

```text
/a/v1 = VALID COMPONENT
```

This is a crucial distinction.

---

# 5. I even recommend separating “renderer certification” as its own concern

In the future, when a Renderer is registered, the outcome should not be:

```text
Renderer = PASS
```

but rather:

```text
Renderer Certification
──────────────────────
geometry compatibility     PASS
identity preservation      CONDITIONAL
F0=120                     PASS
F0=220                     OBSERVABLE-LIMITED
F0=300 α=.1                FAIL
F0=385                     PASS
speaker adaptation         NOT CERTIFIED
```

So:

$$
\boxed{
Component\ validity
\neq
Renderer\ certification
}
$$

The same `/a/` component can bind to multiple renderers:

```text
/a.v1
 ├── PhysicsRenderer-v1
 ├── NSFRenderer-v1
 └── FutureRenderer-v2
```

with each renderer having its own certification matrix.

---

# 6. The 220 Hz result should also be encoded into the Observable Contract

Do not write:

```python
P13SoftCentroid()
```

as:

```python
def get_f1(audio):
    ...
```

but instead:

```python
class ObservableContract:
    def evaluate(self, audio, context):
        ...
```

because you have already shown that:

$$
h(y;F_0=120)
$$

and

$$
h(y;F_0=220)
$$

do not share the same identifiability conditions.

Therefore, the Observable must be aware of:

```text
F0
signal regime
harmonic spacing
expected resolution
```

Otherwise, you will again encounter incorrect causal attributions such as:

```text
F1 estimator FAIL
→ phoneme FAIL
```

---

# 7. The Component Contract should ideally be split into three contracts

I recommend formally freezing the following now:

### Identity Contract

Answers:

> Which phoneme is this?

For example:

$$
C_I^{P13}
$$

but without mandating a unique estimator.

---

### Physical Contract

Answers:

> Do the geometry / articulation / physical constraints for this phoneme hold?

For example:

$$
A_i> A_{\min}
$$

$$
\text{passivity}\ge0
$$

$$
F_{1,\rm geo}
$$

and so on.

---

### Realization Contract

Answers:

> Does a given Renderer preserve the Component identity?

For example:

$$
R(C_I)\subseteq C_I
$$

but allowing different Renderers to have different certifications.

Once these three are separated, D3’s three layers map directly into the code architecture.

---

# 8. I would revise the first version of the Component API as follows

```python
@dataclass(frozen=True)
class PhonemeComponent:
    component_id: str

    identity: IdentitySpec
    physical: PhysicalSpec
    articulation: ArticulationSpec

    identity_contract: IdentityContract
    physical_contract: PhysicalContract

    renderer_bindings: tuple[RendererBinding, ...]
```

Renderer:

```python
class Renderer(Protocol):

    def render(
        self,
        component: PhonemeComponent,
        state: ComponentState,
    ) -> Audio:
        ...
```

Observable:

```python
class Observable(Protocol):

    def measure(
        self,
        audio: Audio,
        context: ObservationContext,
    ) -> Observation:
        ...
```

Certification:

```python
class RendererCertification:

    def evaluate(
        self,
        component,
        renderer,
        test_matrix,
    ) -> CertificationReport:
        ...
```

This code structure already hard-codes the D3 logic.

---

# 9. There is also an important engineering decision: do not wait to fix NSF before starting Component work

I instead recommend:

$$
\boxed{\text{Start Component infrastructure now}}
$$

but:

$$
\boxed{\text{Do not treat the current NSF as a certified renderer}}
$$

In other words, the following can proceed in parallel:

```text
Component architecture       GO
Registry                     GO
Validator                    GO
/a i u/ migration            GO
Renderer abstraction         GO

NSF identity certification   CONDITIONAL
R2Head capacity expansion    HOLD
P3-B production              CLOSED
Continuous                   LOCKED
```

This way, the two tracks do not block each other.

---

# 10. `/a i u/` migration should become the first real code acceptance line

I suggest creating:

```text
component_migration_v1/
├── a.json
├── i.json
├── u.json
├── migration_report.json
└── regression_report.json
```

The acceptance criterion is not “improved audio quality.”

It is:

$$
\boxed{
\text{old pipeline}
\equiv
\text{component pipeline}
}
$$

At minimum, on the currently frozen test set:

- geometry values match
- physics outputs match
- F0 matrix matches
- α=0/.1 results match
- P1.3 observable matches
- renderer output matches
- gate decisions match

Only then can you demonstrate that you are performing an **architectural refactor**, not secretly swapping the model.

---

# 11. Only then should you extend to consonants

At that point, the Component schema can naturally support:

```text
Vowel
 ├── source
 ├── tract geometry
 └── resonance contract

Nasal
 ├── oral geometry
 ├── nasal coupling
 └── murmur contract

Stop
 ├── closure
 ├── burst
 └── VOT contract

Fricative
 ├── constriction
 ├── noise source
 └── spectral-band contract
```

So there is no need for:

```text
VowelComponent
StopNeuralNetwork
FricativeNeuralNetwork
...
```

Instead:

$$
\boxed{
\text{Component = structured linguistic/physical object}
}
$$

The Renderer can still share a backbone.

---

# 12. Finally, I recommend formally naming the next phase C0

```text
D3
│
│  feasibility / boundary diagnosis
│
▼
C0 — Phoneme Component Contract
│
├── C0.1 schema
├── C0.2 registry
├── C0.3 identity contract
├── C0.4 physical contract
├── C0.5 renderer interface
├── C0.6 observable interface
└── C0.7 certification framework
│
▼
C1 — /a i u/ migration
│
▼
C2 — component certification
│
▼
C3 — sonorant/nasal expansion
│
▼
C4 — stop/fricative expansion
│
▼
C5 — speaker adaptation
│
▼
C6 — trajectory/coarticulation
```

**The key point is: C0/C1 do not need to wait for D3-R2 to be unlocked.**

Because D3-R2 now addresses:

> **Whether the Renderer can be certified as identity-preserving.**

Whereas C0 addresses:

> **How to make identity, physics, renderer, and observable four independently replaceable and certifiable objects in code.**

These two problems are orthogonal.

Therefore, the most reasonable engineering state right now is:

$$
\boxed{
D3\text{-}R2\ HOLD
\quad\parallel\quad
C0\text{ GO}
}
$$

rather than holding the entire Component Architecture together.

---

