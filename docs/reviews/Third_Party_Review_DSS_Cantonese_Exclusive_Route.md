# Third-Party Review of the DSS Cantonese-Exclusive Route


I review this proposal on "**whether it can become a truly executable DSS Cantonese-exclusive route**," not on conceptual novelty. Conclusion first:

> **This is a proposal of clear strategic value, but currently seriously "theory ahead of evidence."**
>
> I suggest: **keep the overall direction, but do not start all five layers at full scale.**
>
> Truly worth entering engineering validation immediately are **E (Jyutping→Gesture Score) + A's minimal laryngeal physics model + B's stop/nasal physical event models**; C and D should be demoted to follow-up research tracks. Especially the many numbers like "97% / 99% / 90% / <5% / indistinguishable" currently read more like **target hypotheses** and must not be written as performance limits or engineering metrics with credible basis.

---

# 1. First judgment: what is actually "new" here?

The core is not "using physical models for Cantonese" — your existing DSS Route-B is already Physics First.

The three genuinely new things are:

1. **Mapping Cantonese's high-density phonological contrasts directly onto interpretable physiological/aerodynamic states**
2. **Placing tone, checked syllables, nasal codas, vowel length, and coarticulation into separate physics layers**
3. **Changing "exclusive singer" from style embedding to individual physiological parameters**

These three points against your previous Route-B:

> phoneme → tract geometry → L3 physical rendering → L4 bounded microtexture

are actually an **orthogonal extension, not a fresh start**.

Especially the "data firewall":

> calibration / inversion / gates
> data never directly generates waveform

This idea is highly consistent with your current DSS Physics First principle. Cantonese_Exclusive_Physics_Syn…

So **architecturally/philosophically**, I consider this proposal sound.

---

# 2. But the first major problem: the proposal writes "assumptions" as "physical facts"

This is the biggest problem of the whole proposal.

For example:

> "Cantonese demands low/high physical precision"

and:

> 9 tones must be parameterized; f0-curve fitting cannot work

> Mandarin models necessarily collapse in dense regions

> f0 is the natural emergence of four parameters

> surface f0 = melody carrier × tone perturbation

> -p/-t/-k ABX indistinguishable from humans

Among these claims, some are **reasonable research hypotheses**, but some have crossed the boundary of "verifiable hypotheses."

Especially:

### "f0-curve fitting cannot work"

This statement is too strong.

More accurate would be:

> **Using the f0 trajectory alone as the tone control variable may be insufficient under Cantonese singing conditions to jointly preserve tone category, voice quality, and melody constraints — hence testing a physiologically parameterized model.**

That is falsifiable.

While "the f0-curve paradigm cannot do it" is a conclusion with no current evidence.

---

# 3. Proposal A: I consider it the most worth-keeping part of the whole proposal

The core of Proposal A:

```
tone
 ↓
laryngeal gesture
 ↓
(a_CT, a_TA, P_sub, v_vent)
 ↓
vocal-fold physics
 ↓
f0 + source quality
```

This direction fits DSS very well.

Especially your point:

> f0 is the outcome, not the control.

This concept is worth keeping.

But **the current math model is too simplified**.

You give:

```
T_fold = T0 + k_CT*a_CT − k_TA*a_TA
f0 = (1/2L) sqrt(T_fold/(ρA)) Φ(P_sub)
```

which can only serve as a **reduced-order hypothesis**, and cannot currently be called "vocal-fold physics explains Cantonese tone."

Because in reality there exist at minimum:

- vocal-fold mass
- effective stiffness
- collision
- glottal airflow
- subglottal pressure
- vocal-fold length
- register transition
- nonlinear oscillation
- source/filter interaction

Moreover:

### The biggest danger is "parameter unidentifiability."

For example:

```
a_CT ↑
T0 ↑
P_sub ↑
effective length ↓
```

can all change f0.

Therefore:

> "EGG + audio → three individual constants, error <5%"

currently lacks sufficient basis.

This should be changed to:

```
Q-T1a parameter identifiability
Q-T1b held-out tone prediction
Q-T1c melody-conditioned tone discrimination
Q-T1d source-quality prediction
```

and only then decide whether the model needs upgrading.

---

# 4. Q-T1 is one of the best ideas at present, but the threshold design needs changing

The current Q-T1:

> Fix muscle gestures, vary only the melody carrier, 33/22 discriminability <90% → falsified. Cantonese_Exclusive_Physics_Syn…

The direction is right, but there is a logic hole:

**Whether 33/22 are discriminable alone cannot prove whether the "multiplicative superposition model" is correct.**

Because:

- acoustic filtering
- duration
- harmonic/formant interaction
- source nonlinearities
- auditory cue weighting

can all affect the result.

So I would upgrade it to:

```
Q-T1
A. tone identity preserved under melody sweep
B. source-quality cues remain stable
C. predicted f0/source trajectory matches held-out recordings
D. model residual does not show systematic melody × tone interaction
```

Only the last one truly tests your so-called "decoupling."

---

# 5. Proposal B: the part I think most likely to directly produce engineering value

This is very interesting.

Especially:

## 1. -p/-t/-k unreleased stops

You propose:

```
dP_oral/dt =
(U_glottal - U_leak) / C_cavity
```

This idea fits very well with the current Route-B articulatory event layer.

You have already verified:

> localized aperiodic source + constriction + L3 scattering

can form structured /s/, /t/ events.

Now B amounts to upgrading:

```
/t/ closure
```

further into:

```
closure
→ pressure accumulation
→ glottal timing
→ release/no-release
```

This is a **valuable physics upgrade**.

---

# 6. But "no release = pressure vented nasally/glottally" needs special care

Here is a very dangerous spot in the proposal.

You write:

> Release with no burst (pressure vented nasally/glottally)

If your goal truly is:

**The acoustic/aerodynamic physical realization of Cantonese coda -p/-t/-k**

then you must distinguish:

```
closure
+
pressure build-up
+
laryngeal timing
+
oral closure persistence
+
release truncation
```

rather than simply taking:

```
released burst = 0
```

as:

```
pressure → nasal/glottal leak
```

Otherwise it is easy to get:

> "/p t k/ without burst"

instead of:

> "Genuine Cantonese checked codas with checked-coda timing / pressure signature."

So B is most worth doing, but the "pressure state" must be an independent state.

I suggest:

```
CLOSED
 ↓
PRESSURE_BUILD
 ↓
HELD
 ↓
RELEASE_TRUNCATED
```

instead of only a `closure=True`.

---

# 7. Nasal codas -m/-n/-ng: good direction, but "pure physics fingerprint" claims too much

The proposal writes:

> -m/-n/-ng = coupling place + zero trajectory slope pair

This is a very good **parameterization hypothesis**.

But do not directly call it:

> pure physics fingerprint

because actual acoustic differences are also affected by:

- vowel context
- tongue posture
- velum dynamics
- nasal cavity geometry
- speaker anatomy
- coarticulation
- radiation

effects.

Therefore the more rigorous expression is:

> **Build an interpretable low-dimensional discriminative parameterization on a time-varying nasal coupling branch.**

That is good.

---

# 8. Proposal C: theoretically beautiful, but I suggest not doing it now

This is my clearest **NO-GO item** for the whole proposal.

You propose:

> articulatory manifold
> geodesic
> parallel transport
> tone as fiber bundle

Mathematically very beautiful.

But there is a serious engineering risk at present:

### You may be mistaking a "mathematical description tool" for a "generative mechanism."

For example:

```
Real articulation trajectories
      ↓
High-dimensional complex dynamical system
      ↓
Data manifold
      ↓
Riemannian metric
      ↓
geodesic
      ↓
Synthesis
```

There is no evidence proving:

> **Natural articulation trajectories are geodesics on that manifold.**

Even if data indeed lies on a low-dimensional manifold, it does not mean the most natural movement path is the geodesic.

Therefore:

### C can be researched, but must not depend on the Route-B trunk.

I would demote it to:

> **Research Track / optional articulatory trajectory prior**

instead of:

> Next-stage input contract.

---

# 9. C's "intrinsic dimension >12 → falsified" also does not hold

This is the second very clear threshold-design problem.

If diffusion-map yields:

```
d = 13
```

it cannot imply:

> manifold hypothesis falsified.

It may only reflect:

- true physiological DOFs >12
- expanded sampling coverage
- noise
- motor state
- temporal embedding
- sensor modality
- coarticulation

causing dimension growth.

So:

```
dimension > 12
```

should at most be:

> **current low-dimensional parameterization hypothesis rejected**

not:

> **articulatory manifold hypothesis falsified**

This is an important scientific-wording distinction.

---

# 10. Proposal D: conceptually most aligned with "exclusivity," but also the most dangerous engineering investment

There is a very good insight here:

> "Single singer" may actually make the inverse problem easier.

Because:

```
θ_anatomy = shared
u(t) = utterance-specific
```

This idea is correct and very valuable.

You change:

> speaker personalization

from:

```
embedding
```

to:

```
physical parameter identification
```

This is highly consistent with the DSS route.

But:

## "Fails fully on anyone else"

I suggest not keeping it.

The truly ideal state should be:

```
θ_target
```

significantly affecting:

- resonance
- source behavior
- articulation
- timbre

rather than:

> Completely non-transferable.

Because "complete failure" is not a necessary condition for exclusivity.

---

# 11. D's biggest problem: parameter identifiability

You want to invert from:

```
audio
EGG
nasal airflow
oral pressure
MRI
```

to:

```
vocal fold
tract geometry
velum
nasal coupling
```

Theoretically strong.

But this is a textbook:

> **ill-posed inverse problem**

So a DSS-style must be added:

### identifiability gate

For example:

```
synthetic recovery:
known θ
↓
forward physics
↓
audio
↓
inverse
↓
θ_hat
```

Requiring, reported separately:

```
tract length error
area-function error
source parameter error
nasal coupling error
```

This point already exists in embryonic form in your Q-NOEGG, and it is the **most worth keeping and front-loading** experiment in the whole proposal. Cantonese_Exclusive_Physics_Syn…

---

# 12. Q-NOEGG is the experiment I think most worth executing immediately

This experiment matters even more than buying EGG.

Because your biggest unknown right now is not:

> Is EGG useful?

but:

> **With dry audio + physics constraints alone, how far can inversion actually go?**

So do directly:

```
known anatomy
      ↓
forward FEM
      ↓
synthetic audio
      ↓
inverse
      ↓
recover anatomy
```

then do:

```
held-out tone
held-out vowel
held-out consonant
held-out pitch
```

prediction.

If it fails here:

**Don't buy hardware.**

If it succeeds here:

then do:

```
audio-only
     vs
audio+EGG
```

A/B.

This is the DSS style:

> **Use the lowest-cost experiment to decide hardware investment.**

---

# 13. Proposal E: I think it should be done immediately

This is the **least controversial part** of the whole proposal.

```
Jyutping
 ↓
phonological structure
 ↓
gesture score
 ↓
physical parameters
```

It does not even depend on EGG, MRI, EMA, FEM.

It can directly do:

```
Jyutping
↓
onset
rime
tone
checkedness
nasality
vowel length
context
↓
gesture schedule
```

And with your current Route-B:

```
phoneme
→ articulatory planner
→ tract state
→ L3
```

naturally compatible.

---

# 14. I would revise E: don't let it have only "four layers"

Now:

> laryngeal layer / aero layer / manifold layer / tone-fiber layer

I instead consider it over-abstracted.

First-version suggestion:

```
Jyutping
   │
   ▼
Phonological Compiler
   │
   ├── Segment
   ├── Tone
   ├── Duration
   ├── Checkedness
   ├── Nasality
   └── Context
   │
   ▼
Gesture Score
   │
   ├── Laryngeal state
   ├── Oral constriction
   ├── Pressure state
   ├── Velum state
   └── Event source
   │
   ▼
Physical Renderer
```

This connects directly to your existing Route-B.

---

# 15. The "performance limit table" in the proposal must all be downgraded for now

This is where I think the report must be revised.

For example:

| Current wording | My verdict |
|---|---|
| 9-tone ≥97% | ❌ unproven |
| -m/-n/-ng ≥99% | ❌ unproven |
| zero-shot ≥90% | ❌ unproven |
| tract <5% | ❌ no evidence yet |
| Q-EAR1 indistinguishable | ❌ cannot be presupposed |
| MUSHRA ≥85 | ❌ target OK, cannot be claimed as limit |

Especially:

> "human baseline 98–99%"

> "current-tech ceiling ~80%"

These should all become **baselines pending validation**.

Because once these numbers enter architecture docs, it is easy to produce:

```
Assumption
 ↓
Design target
 ↓
Misread as verified ceiling
 ↓
Cited by later reports
 ↓
Forged evidence chain
```

This exactly violates the evidence discipline your DSS values so much.

---

# 16. Another important internal contradiction: you say "data only auxiliary," but C/D are essentially highly data-dependent

The proposal writes:

> data-driven only as auxiliary

But:

### C

needs:

- rtMRI
- EMA
- EGG
- diffusion maps
- metric tensor

### D

needs:

- MRI
- EGG
- airflow
- pressure
- inverse model

Actually this is:

> **data-constrained physics**

not:

> **data-free physics**

I suggest changing the framing to:

> **Physics-primary, data-constrained, evidence-gated.**

which is scientifically more accurate than:

> data only auxiliary.

---

# 17. Most worth guarding against is "physics omnipotence"

This proposal has a latent tendency:

```
Statistical model fails
      ↓
Add physics
      ↓
Add more physiology
      ↓
Add more FEM
      ↓
Everything can eventually be explained
```

This is dangerous.

Because:

**Interpretable physics ≠ identifiable parameters ≠ synthesizable ≠ perceptually correct.**

Your current Route-B biggest lesson has actually already proven this:

> The renderer itself can be very correct, but upstream geometry may still be the main error source.

So the Cantonese proposal must insist on four independent gates:

```
Physics correctness
        ↓
Parameter identifiability
        ↓
Acoustic category correctness
        ↓
Human perception / intelligibility
```

No one substitutable by another.

---

# 18. I suggest restructuring this proposal into three tiers

This is what I consider the most important architectural adjustment.

## Tier 1 — do now

### E: Jyutping → Gesture Score

### A0: minimal laryngeal reduced-order model

### B0: checked-coda / nasal-coda physical event layer

These three combined are:

```
Jyutping
   ↓
Gesture Score
   ↓
laryngeal + oral + velum states
   ↓
physical renderer
   ↓
waveform
```

This is the **true Cantonese Physics MVP**.

---

# 19. Tier 2 — upgrade after evidence arrives

### A1

EGG calibration

### B1

intraoral pressure / nasal airflow

### D0

audio-only physiological inversion

### D1

audio + EGG inversion

The goal is not to build the Digital Twin right away.

But first answer:

> **"Can individual physiological parameters be stably recovered from data at all?"**

---

# 20. Tier 3 — Research

Last are:

### C

articulatory manifold

### D full

full physiological digital twin

### FEM B/C

3D fine structure + vocal-fold FEM

### ear-guided optimization

These can all be done, but should not become front dependencies of the main route.

---

# 21. So I would change the actual route to this

```
                 ┌───────────────┐
                 │ Jyutping      │
                 └───────┬───────┘
                         ↓
                ┌─────────────────┐
                │ Gesture Compiler│
                │       E         │
                └───────┬─────────┘
                        ↓
          ┌─────────────┼─────────────┐
          ↓             ↓             ↓
     Laryngeal       Oral/Stop      Velum/Nasal
       A0               B0             B0
          │             │              │
          └─────────────┼──────────────┘
                        ↓
                 Physical Renderer
                        ↓
                  acoustic gates
                        ↓
                  perceptual gates
                        ↓
              Cantonese-specific GO
```

Then:

```
                 ┌──────────────┐
                 │ Q-NOEGG      │
                 │ identifiability
                 └──────┬───────┘
                        ↓
                EGG worth buying?
                  /           \
                NO             YES
                │               │
          audio-only       audio + EGG
                │               │
                └───────┬───────┘
                        ↓
                  individual model
                        ↓
                    Digital Twin
```

While C:

```
Articulatory manifold
```

placed alongside as a **research branch**, not on the main chain.

---

# 22. Phase 1 I suggest only 6 hard experiments

This is much steadier than taking the whole proposal straight to FEM and MRI.

### G-CAN-01: Jyutping compilation correctness

Covering:

- 9 tones
- checked tones
- -p/-t/-k
- -m/-n/-ng
- long/short vowels
- syllabic m/ng
- tone sandhi / changed tone

---

### G-CAN-02: tone physical identifiability

Fixed segment:

```
same syllable
different tone
```

Test:

```
physical source model
vs
f0-only baseline
```

Don't presume who wins first.

---

### G-CAN-03: melody conflict experiment

Same tone:

```
melody A
melody B
melody C
```

Test tone identity preservation.

This is the true core experiment of A.

---

### G-CAN-04: checked-coda

```
-aa
-ap
-at
-ak
```

Test separately:

- duration
- closure
- pressure
- release
- spectral transition

Here you can directly reuse your P3 articulatory-event experimental methods.

---

### G-CAN-05: nasal coda

```
-am
-an
-ang
```

Test:

- nasal coupling
- zero movement
- F1/F2
- spectral antiresonance
- held-out vowel

---

### G-CAN-06: long/short vowels

```
aa
a
```

Fix:

```
target geometry
```

Vary only:

```
duration
target relaxation τ
```

Verify whether it naturally produces:

```
undershoot
```

---

# 23. Then the first true "big GO/NO-GO"

I suggest not using the current:

> 97% / 99% / 90%

as the first-round master gate.

Change to:

## Cantonese Physics MVP Gate

### GO conditions

Must simultaneously:

1. **9-tone compilation with zero logic errors**
2. **No structural collapse of tone identity under melody change**
3. **Stably producible checked-coda acoustic signature for -p/-t/-k**
4. **Stably producible nasal signature for -m/-n/-ng**
5. **Verifiable aa/a duration→undershoot relation**
6. **Independent acoustic/physical verification passed**
7. **At least one real Cantonese corpus held-out evaluation with no catastrophic mismatch**

---

# 24. Finally an overall verdict on this "brand-new proposal"

My verdict is not a simple "good/bad," but:

| Dimension | Verdict |
|---|---|
| Strategic direction | **GO** |
| Consistency with DSS Physics First | **High** |
| E compiler | **Immediate GO** |
| A laryngeal physics | **GO, but must be reduced-order MVP** |
| B stop/nasal codas | **Strong GO, very high priority** |
| C articulatory manifold | **Research only** |
| D Digital Twin | **Conditional GO, identifiability first** |
| FEM full stack | **Deferred** |
| EGG procurement | **Q-NOEGG first, then decide** |
| MRI/EMA | **Deferred, never main-chain prerequisites** |
| 97/99/90 performance numbers | **All downgraded to target / hypothesis** |
| Whether "Cantonese-exclusive physics system established" can be declared now | **NO** |
| Whether building the Cantonese Physics MVP is worthwhile | **Clear GO** |

---

## The single most critical sentence

The truly correct direction of this proposal is **not "redoing all of Cantonese as one giant physiological digital-twin system."**

But rather:

> **First convert the phonological contrasts hardest for ordinary Route-B to express — 9 tones, checked codas, nasal codas, long/short vowels — into a few falsifiable physical state variables; prove these variables actually improve acoustic categories and perception, then gradually add physiological inversion, FEM, and digital twin.**

This turns it from a very beautiful but easily over-theorized proposal into an **independent Cantonese Physics route that can plug into your existing DSS V4.2 / Route-B and continuously accumulate an evidence chain**.

Especially, it is recommended to **leave the existing Mandarin Route-B trunk untouched**; take this proposal as a `Cantonese-Exclusive Physics Branch` sharing L3/FDTD/physical validation infrastructure, but owning its own phonological compiler, gesture state, and Cantonese-specific gates.
