Yes. **If the final goal has already been settled as "phoneme → word → sentence → continuous singing", then the existing `PhonemeComponent` should now be evolved into an "executable phonation object".**

But I suggest watching one boundary:

> **Do not turn the Component into "a small Renderer"; turn it into an "executable pronunciation-state / trajectory generation unit".**

This is a very important distinction between the two.

### The Component as it stands

At present it is closer to:

```text
PhonemeComponent
├── IdentityContract
├── PhysicalContract
├── Articulation
├── AcousticPrior
├── RendererBinding
└── Certification
```

It is already a **verifiable phoneme identity object**.

The next step should add:

```text
ExecutablePhoneme
├── Identity
├── Physical constraints
├── Articulation state
├── Source state
├── Duration model
├── State initialization
├── State transition
├── Trajectory generation
├── Renderer binding
├── Observable
└── Certification
```

That is, evolving from:

$$
\text{Component = description}
$$

upgraded to:

$$
\boxed{\text{Component = executable pronunciation generation unit}}
$$

---

## But do not let it output a WAV directly

I would design the execution interface as:

```text
PhonemeComponent
       │
       │ execute(state, context)
       ↓
PhonemeTrajectory
       │
       ↓
Renderer
       │
       ↓
Waveform
```

For example, for `/a/`:

```text
/a/
 ├─ identity = /a/
 ├─ speaker = S11
 ├─ F0(t)
 ├─ energy(t)
 ├─ articulation(t)
 ├─ source(t)
 ├─ duration
 └─ context
       ↓
   trajectory
       ↓
   renderer
```

This way `/a/` itself knows **"how to be uttered as an /a/"**, but is not responsible for sample-level acoustic generation.

---

# Why is this extremely well-timed right now?

Because you have already completed several key prerequisites:

* The Component API has been frozen
* The Identity / Physical / Realization three-layer Contract has been established
* `/a i u/` have been migrated
* The Component Certificate has been established
* Renderer certification and Component validity are already separated
* 44.1 kHz continuous rendering has been proven to be a necessary condition
* D3 has already delineated the representation / pipeline / observable three boundaries

So continuing to hold:

```text
Component = static data structure
Renderer = external black box
```

will instead start to constrain what comes after:

```text
/a/ → /ai/ → word → sentence → singing
```

because continuous pronunciation genuinely requires:

$$
\boxed{Component(t)}
$$

rather than a static `Component`.

---

# The most critical addition is the "state machine"

I believe this is the core piece most worth doing in the next phase.

A phoneme is not:

```text
START → WAV → END
```

but rather should be:

```text
Onset
  ↓
Stable
  ↓
Transition
  ↓
Offset
```

For example, for `/a/`:

```text
             /a/
              │
       ┌──────┼──────┐
       ↓      ↓      ↓
    onset   steady  offset
       │      │      │
       └──────┴──────┘
              ↓
        PhonemeTrajectory
```

So in the future `/ma/` is no longer:

```text
/m/.wav + /a/.wav
```

but rather:

```text
/m/ trajectory
       ↓
    transition
       ↓
/a/ trajectory
```

This is exactly what continuous speech / singing needs.

---

# Going one step further: the Component should own an "executable protocol"

I suggest the final interface be similar to:

```python
component.initialize(context)
component.plan(duration, target_state)
component.step(dt, context)
component.transition(next_component, context)
component.validate(state)
```

where:

### `initialize()`

establishes:

```text
speaker
F0
register
articulation
source
```

### `plan()`

based on:

```text
duration
F0 trajectory
energy
context
```

generates the target trajectory.

### `step()`

advances the pronunciation state:

$$
S(t+\Delta t)=f(S(t),u(t),context)
$$

### `transition()`

resolves:

```text
a → i
i → u
m → a
n → a
```

and so on, for coarticulation problems.

---

# This makes "the phoneme is the smallest unit of pronunciation" genuinely hold

A little precision is needed here.

**The phoneme is the smallest unit of linguistic contrast, but not the smallest unit of temporal acoustics.**

So the bottom layer of DSS should not be defined as:

```text
Phoneme = one fixed sound
```

but rather as:

$$
\boxed{
Phoneme =
Identity
+
State
+
Trajectory
+
Constraints
}
$$

For example, the same `/a/`:

```text
/a/
F0=120
speaker=A
```

and:

```text
/a/
F0=385
speaker=B
```

are still **the same Phoneme Component**.

What changes is:

$$
S_a(t)
$$

and not:

$$
C_a \rightarrow C_{a,120}
$$

---

# This step will even resolve your earlier F0=120 problem

You have currently found:

```text
385 Hz → G1-C PASS
120 Hz → G1-C FAIL
```

so you cannot simply treat:

```text
/a/ @385
/a/ @120
```

as two independent Components.

A more reasonable arrangement is:

```text
Component /a/
       │
       ├── low-F0 realization
       ├── core-F0 realization
       └── high-F0 realization
```

and finally:

```text
/a/ Component
       ↓
ExecutionContext
       ↓
Regime-aware realization
```

This way 120 Hz is **another execution state of the same `/a/`**, rather than being excluded by the architecture.

---

# I suggest not doing a "big rewrite" now, but rather doing PCA-3

Your current state is well suited to:

```text
PCA-0  Component architecture       CLOSED
PCA-1  migration                    CLOSED
PCA-2  certification                CLOSED

PCA-3  Executable Component         NEXT
```

The first version of PCA-3 does not even need to retrain any NN.

Only do:

```text
Component
    ↓
ExecutionContext
    ↓
PhonemeState
    ↓
PhonemeTrajectory
    ↓
existing certified renderer
```

First let `/a i u/` implement:

```text
render("/a", F0=120)
render("/a", F0=385)
render("/i", F0=120)
...
```

and then do:

```text
/a/ → /i/
/a/ → /u/
```

and one level above:

```text
phoneme → syllable → word → sentence → singing
```

---

## In the end I would settle on these four core objects

```text
PhonemeComponent
    = "who I am"

ExecutionContext
    = "the conditions under which I pronounce now"

PhonemeTrajectory
    = "how I pronounce across this stretch of time"

Renderer
    = "turn this trajectory into continuous sound"
```

So the minimal executable unit of the whole of DSS becomes:

$$
\boxed{
PhonemeComponent
\rightarrow
ExecutionContext
\rightarrow
Trajectory
\rightarrow
Renderer
}
$$

rather than:

$$
\boxed{
PhonemeComponent
\rightarrow WAV
}
$$

**I think this step should be taken now, and it is more important than continuing to expand the number of phonemes directly within PCA-3.** Because once the "executable phoneme" abstraction holds, phoneme → syllable → word → sentence → singing actually gains a unified dynamical foundation, instead of accumulating layer upon layer of stitching code.

