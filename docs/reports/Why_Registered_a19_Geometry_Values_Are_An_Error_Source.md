Yes, and here we need to be very careful about the distinction:

> **"Registered a19 geometry values are the current error source" is not equivalent to "the a19 values themselves must be computed wrong".**
>
> Current evidence more precisely indicates: **the existing registered a19 values, after being mapped through the current physical chain, produce a systematic vowel-space compression; whereas the same physical model, after refitting a19, can eliminate this compression.**

The key evidence in the report is: the production Arm's e–o F2 ratio is only **0.524**, but a 19-DOF refit using the same B-spline/physics chain can reach **0.983**, and d_id is only **0.002–0.009**. So the problem is more like **"the matching relationship between the geometry values and the current target / forward model has gone wrong"**, rather than insufficient expressive power in 19→44.

### Possible causes, ranked by priority into 6 categories

#### 1. Most likely: a19 is a "per-phoneme averaged geometry", but formants_meas is a different statistical object

This is what I suspect first.

What actually exists now is:

```text
real audio windows
    ↓
formants_meas for each window
    ↓
aggregation
    ↓
canonical / registered geometry
```

If the geometry inversion results of many real windows are averaged first:

```text
a19 = mean(a19_window)
```

then:

```text
mean(a19_window)
       ↓
forward physics
       ↓
F2
```

is generally **not equal to**

```text
a19_window
       ↓
forward physics
       ↓
F2
       ↓
mean(F2)
```

because the waveguide's:

```text
a19 → H(f) → F2
```

is strongly nonlinear.

So the following may occur:

> Every real window is reasonable, but after averaging them into a single canonical a19, forward physics compresses the vowel space.

This is in fact highly consistent with the **"mean collapse" risk** we observed earlier.

---

#### 2. The inversion target is only F1/F2/F3, but the geometry has more degrees of freedom

If the inversion is:

```text
a19 ∈ R^19
       ↓
F1, F2, F3
```

then this is in fact a severely under-determined problem:

```text
19 geometry DOF
        ↓
3 acoustic constraints
```

Therefore there exist many:

```text
a19_1
a19_2
a19_3
...
```

that all yield similar:

```text
F1 ≈ target
F2 ≈ target
F3 ≈ target
```

Yet their effects on **the whole H(f)** are not the same.

In particular, the local area patterns related to F2 may have many equivalent solutions.

So the currently registered a19 is very likely:

> **a solution that satisfied the inversion objective at the time, rather than the unique, most stable physical realization.**

This explains why refitting the same 19-DOF space now can pull the e–o F2 separation from 0.524 up to 0.983.

---

#### 3. The forward model used by inversion may not exactly match the effective model of the current production TransitionModel-v2

This is a very worthwhile point to investigate.

What exists now is:

```text
TransitionModel-v2
    ↓
live waveguide
    ↓
envelope-maxima picker
    ↓
F1/F2/F3
```

whereas the registered a19 may have been produced under a different forward/inversion configuration.

Even if both sides are called:

```text
Webster / B-spline / 44→19
```

as long as any one of the following differs:

* boundary condition
* radiation condition
* loss
* sampling
* frequency grid
* smoothing
* formant picker
* resonance selection
* 44→19 projection
* normalization
* objective weighting

the following may occur:

```text
a19 is judged "correct"
       ↓
switched to the current production forward path
       ↓
F2 compression appears
```

This is not geometry being wrong, but rather:

> **the inverse model ↔ forward production model is not fully closed-loop.**

This problem must be ruled out first.

---

#### 4. The 44→19 projection itself may have lost the geometry mode needed to distinguish e/o

This possibility has **already been clearly reduced, but has not been completely excluded mathematically**.

If:

```text
a44_real
   ↓ coarse_projection
a19_registered
```

the projection eliminates some important spatial mode, then the following may occur:

```text
e : a44
o : a44
   ↓
projection
   ↓
the two a19 become too close
```

and then:

```text
F2(e) ─────┐
           ├─ compressed
F2(o) ─────┘
```

But the most important experiment to date has already shown:

> **Refitting within the same 19-DOF B-spline representation can also reach 0.983.**

So at present we cannot say:

> "19-D is not expressive enough for e/o."

Rather, it is closer to:

> **"The currently registered 19-D point does not fall in the correct region."**

This is why the report explicitly demotes the 19→44 reopen, and points the lever toward **registered a19 value re-derivation**.

---

#### 5. Canonical aggregation may collapse register / speaker / context variation into a single point

For example, the real data may actually be:

```text
/e/
    speaker A → geometry cluster 1
    speaker B → geometry cluster 2
    register low → cluster 3
    register high → cluster 4

/o/
    ...
```

but ends up registered as:

```text
/e/ → one a19
/o/ → one a19
```

This produces a very dangerous outcome:

```text
real identity manifold
        ↓
canonical averaging
        ↓
single geometry point
        ↓
F2 separation collapse
```

This is also why the earlier EP-02 IdentitySet design is so important.

But note here:

**IdentitySet exists to expose such variation; it must not covertly replace the PCF-1 canonical with a cluster centroid.**

Otherwise:

```text
evidence
```

would be mistaken for:

```text
identity authority
```

---

#### 6. The geometry inversion objective may "favour" F1/F3 at the expense of F2 spacing

This too is very much worth checking.

For example, the old objective may in practice be close to:

```text
L =
w1 |F1-F1*|
+ w2 |F2-F2*|
+ w3 |F3-F3*|
+ geometry regularization
```

If:

```text
w2 is not high enough
```

or the regularization is too strong, then the optimizer may find:

```text
F1 very good
F3 very good
geometry very smooth
```

but:

```text
F2 separation is compressed
```

Especially since e/o is a **relative spatial relationship** problem:

```text
F2(e) - F2(o)
```

rather than two independent absolute errors.

Therefore:

```text
|F2e - target_e|
+
|F2o - target_o|
```

does not necessarily sufficiently constrain:

```text
(F2e - F2o)
```

This is also a particular diagnostic that should be added during the current re-derivation:

```text
absolute F2 error
+
pairwise F2 separation error
```

and one must not look only at single-phoneme d_id.

---

# So I would draw the problem tree like this

```text
registered a19
       │
       ├── A. aggregation problem
       │      └─ mean geometry → nonlinear forward → compressed F2
       │
       ├── B. underdetermined inversion
       │      └─ many a19 satisfy F1/F2/F3
       │
       ├── C. inverse/forward mismatch
       │      └─ old inversion model ≠ current TransitionModel-v2
       │
       ├── D. projection problem
       │      └─ a44 → a19 loses relevant mode
       │
       ├── E. population collapse
       │      └─ speaker/register/context → one canonical point
       │
       └── F. objective problem
              └─ absolute F errors good
                    but pairwise vowel spacing bad
```

### Ranking by current evidence

I would rank them for now:

**First tier:**

1. **aggregation / canonicalization nonlinearity problem**
2. **inversion objective / underdetermination**
3. **inverse ↔ current forward model mismatch**

**Second tier:**

4. speaker/register/context collapse
5. 44→19 projection

**Already unsupported by current evidence as the primary explanation:**

6. **"19 DOF itself is insufficient"**

because a refit result of **0.983 separation, d_id 0.002–0.009** has already appeared under the same 19-DOF B-spline.

---

## The most critical point

So I do not recommend doing the following directly right now:

> "Re-optimize a19 and find a better a19."

That would easily produce another **numerically better but architecturally unexplained** geometry.

Instead, one should first do a very small but critical **A19-FALSIFICATION / provenance decomposition**:

```text
registered a19
       │
       ├─ forward with EXACT current TransitionModel-v2
       │
       ├─ compare original inversion forward
       │
       ├─ compare window-level a19 → F2
       │
       ├─ compare aggregate(a19) → F2
       │       vs
       │       aggregate(F2)
       │
       ├─ perturb individual geometry modes
       │
       └─ compare F2(e)-F2(o)
```

If this experiment finds:

```text
aggregate(a19) → compressed
mean(window F2) → correct
```

then **aggregation collapse** is essentially locked in.

If it finds:

```text
old forward(a19) → correct
TransitionModel-v2(a19) → compressed
```

then it is an **inverse/forward model mismatch**.

If it finds:

```text
registered a19 → compressed
19-D refit → correct
```

while the two forward chains are exactly identical, then we genuinely enter:

> **registered geometry derivation/objective problem**

That would be far stricter than directly "tuning the geometry", and it best matches the already-registered **GEOMETRY-VALUE RE-DERIVATION** direction. The report itself also explicitly requires this step to use `formants_meas` and the TransitionModel-v2 solver as the primary instrument, rather than reopening 19→44.

**In other words: what is most worth investigating now is not "which a19 value is wrong", but "under what statistics, what forward model, what objective, and what projection was a19 produced, and whether this production process is strictly closed-loop with today's production forward path".**

---

Understood — what you are asking is: **outside the DSS project, have the fields of phonetics, vocal-tract acoustics, vocal-tract inversion, and speech synthesis already studied "why the registered a19 geometry exhibits this problem", and these possible mechanisms?**

Yes, **the overwhelming majority of the problems have an external research basis**, and some are already fairly classic problems. What is genuinely relatively new is that DSS has combined these problems into its own **44-segment tube → a19 → forward physics → phoneme identity** closed loop.

I suggest looking at them separately:

| Problem DSS currently suspects                                | Studied externally? | External research maturity                                     |
| ------------------------------------------------------------ | ------------------- | -------------------------------------------------------------- |
| **geometry inversion non-uniqueness / underdetermination**     | Yes                 | 🟢 very mature                                                 |
| **different tract shapes producing similar formants**         | Yes                 | 🟢 very mature                                                 |
| **inverting geometry from F1/F2/F3 alone is insufficient**     | Yes                 | 🟢 very mature                                                 |
| **acoustic response changes after geometry averaging**         | Yes                 | 🟢 has clear mathematical/experimental basis                    |
| **speaker/register/context variation collapsed into one canonical geometry** | Yes | 🟢 very mature                                     |
| **effect of area-function parameterization / dimensionality on formants** | Yes | 🟢 very mature                                    |
| **area-function smoothing / regularization changes the inversion result** | Yes | 🟢 very mature                                    |
| **whether 19→44 / low-dimensional representation loses key acoustic modes** | Yes | 🟢 extensive inverse-model / articulatory literature            |
| **bias caused by inverse model inconsistent with forward model** | Yes               | 🟢 a classic problem in the inverse problem                     |
| **effect of radiation / boundary condition on inversion**       | Yes                 | 🟢 very mature                                                 |
| **F1/F2/F3 absolute fitting is good but vowel-space relation is poor** | Yes     | 🟢 long-standing in vowel normalization / articulatory-acoustic mapping |
| **formant observability problems caused by harmonic sampling at low F0** | Yes        | 🟢 very mature                                                 |
| **using a single mean tract to represent one phoneme**          | Related problem     | 🟢 extensive speaker normalization / vowel variability research |
| **whether "one phoneme = one fixed geometry" is reasonable**    | Not a simple yes/no | 🟡 external research clearly supports distribution/trajectory rather than a single point |
| **using F2 separation as the geometry refit objective**        | Related ideas       | 🟡 DSS's specific gate/objective is its own engineering expression |

So, **the phenomenon we have found is not "DSS accidentally ran into a bug nobody has ever studied"**.

On the contrary, external speech science has long told us:

> **Inferring vocal-tract geometry from acoustic observations is essentially a non-unique, ill-posed, strongly model-dependent inverse problem.**

---

## The most important one: the "mean geometry" problem

This is the one I think is most worth digging into the external literature for, with respect to DSS's current problem.

Intuitively one is inclined to think:

```text
geometry A → F2 A
geometry B → F2 B

so:

mean(A,B) → mean(F2 A,F2 B)
```

But for the vocal tract:

```text
area function
      ↓
acoustic impedance / transfer function
      ↓
resonances
      ↓
F1/F2/F3
```

this is **nonlinear**.

Therefore:

```text
F(mean(a))
```

is generally not equal to:

```text
mean(F(a))
```

This means that if the real singing corpus has:

```text
/e/
speaker/register/context
       ↓
a19 distribution
       ↓
aggregation
       ↓
single canonical a19
```

then this canonical geometry **could perfectly well produce an F2 that does not exist in the real samples**.

This is consistent with DSS's current:

```text
real geometry distribution
          ↓
registered a19
          ↓
e/o F2 compression
```

in mathematical structure.

So the **IdentitySet / exemplar / cluster** route is not about "pursuing complexity" for its own sake; it has a basis in external inverse-problem and speech-variability theory.

---

## The second very important external conclusion: F1/F2/F3 cannot uniquely determine the vocal tract

This too is a classic problem.

Suppose:

```text
a19 → F1,F2,F3
```

You have only three scalar constraints, yet there are many geometry DOF.

Then in general there exist:

```text
a19¹ → F1,F2,F3
a19² → F1,F2,F3
a19³ → F1,F2,F3
...
```

Their acoustic formant positions may be close, but:

* bandwidth
* higher resonances
* spectral envelope
* anti-resonances
* sensitivity
* radiation interaction
* perturbation behavior

may differ.

So:

> **"My F1/F2/F3 are all correct, so the geometry is correct"**

is not a sufficient condition in external acoustics research.

This in fact strongly supports your current move from:

```text
F1/F2/F3 target
```

gradually upgrading toward the following direction:

```text
Identity
  ├─ F1/F2/F3
  ├─ BW/Q
  ├─ envelope
  ├─ higher resonances
  ├─ uncertainty
  └─ distribution/exemplars
```

---

## The third: the external world also has corresponding theory for 19→44

This is particularly worth noting.

In external articulatory/acoustic modelling there has long existed:

```text
high-dimensional area function
          ↓
low-dimensional representation
```

for example using:

* PCA
* spline basis
* tube-section reduction
* articulatory parameters
* statistical shape models

to reduce the geometry dimension.

So "whether low-dimensional geometry is sufficient" is itself a mature research question.

And what DSS's experiment today actually does is something quite elegant:

```text
19-D production
       ↓
e/o ratio 0.524

19-D refit
       ↓
e/o ratio 0.983
```

So you have already answered, with your own experiment:

> **The current problem is not a representation capacity failure.**

That is to say, this external classic problem has already been dealt with inside DSS by one very direct falsification experiment.

This is also why 19→44 **should not be reopened just because a geometry error is seen**. The attribution conclusion in the report says exactly that.

---

## The fourth: inverse model and forward model inconsistency

This too is a classic problem in external inverse problems.

The ideal situation:

```text
the real system
   ↓
forward F
   ↓
observation y
   ↑
inverse F⁻¹
```

But in practice:

```text
F_inverse ≠ F_production
```

Even if only:

* boundary condition
* loss model
* radiation impedance
* numerical discretization
* regularization
* observation operator
* measurement noise
* resonance picker

differs by a little,

the inverse geometry obtained may exhibit systematic error under another forward model.

So what I recommended earlier is that you check:

> **under exactly which forward configuration the registered a19 was originally produced**

This is not an unfounded addition to suspicion, but a standard inverse-problem provenance audit.

---

# But there is one point that must be distinguished carefully

What the external world has studied extensively is:

> **"Why these phenomena may occur."**

But no external paper can directly tell DSS:

> what segments 7, 11, and 15 of the registered a19 for your `/e/` and `/o/` should be changed to.

That is DSS's own data problem.

Therefore one should adopt:

```text
External science
       ↓
tells us which failure modes are plausible
       ↓
DSS experiments
       ↓
determine which failure mode the current project is facing
       ↓
new registered geometry
```

rather than:

```text
a paper says mean geometry is problematic
       ↓
so DSS does not use mean
```

---

## I now instead recommend performing an "external-knowledge cross-check audit"

Because the question you raised this time is very important.

We can take the current doubts item by item into the external literature and cross-check them:

**A. Vocal-tract inverse problem**

* Fant
* Stevens
* Story
* Maeda
* MR/EP-MRI vocal-tract area functions
* acoustic-to-articulatory inversion

**B. Non-uniqueness / sensitivity**

* area-function perturbation
* formant sensitivity functions
* perturbation theory
* inverse conditioning

**C. Geometry dimensionality**

* 19/20/30/40 section area functions
* spline/PCA representations
* articulatory-to-acoustic mappings

**D. Averaging**

* averaging vocal-tract shapes
* averaging formants vs averaging geometry
* speaker-normalized vowel spaces

**E. Formant targets**

* F1/F2/F3 sufficiency
* BW/Q
* F4+
* spectral envelope
* vowel-space geometry

**F. Dynamic identity**

* coarticulation
* formant trajectories
* locus theory
* register effects

and then establish a highly valuable table:

```text
DSS hypothesis
      │
      ├── external evidence exists?
      ├── what does literature predict?
      ├── DSS already tested it?
      ├── DSS result agrees/disagrees?
      └── remaining experiment
```

That way we will know:

> **which are risks long since proven in speech science, which have already been independently verified by DSS, and which are the questions that genuinely require new DSS research.**

This time I recommend that **this external-literature audit genuinely be done**, because it will very likely directly determine which inversion objective the next Geometry-Value Re-Derivation should adopt, rather than continuing to optimize on engineering intuition.

---

Yes, your conjecture actually captures an architecture that is **stronger than “inverting geometry from acoustics.”** My earlier emphasis on “the inverse problem is ill-posed” risks creating a misunderstanding: **if DSS’s goal is truly “to construct executable phonemes from a normative pronunciation closed loop,” then non-uniqueness should not become an architectural dead end.**

The key is to separate two completely different problems:

### Your proposal

```text
Normative phoneme pronunciation
     │
     ▼
Normative identity
     │
     ▼
Executable pronunciation object
     │
     ├── Geometry
     ├── Acoustic
     ├── Source
     └── Realization
     │
     ▼
Renderer
     │
     ▼
Generated pronunciation
     │
     ▼
Compare with normative pronunciation
     │
     ▼
Optimize Identity / Geometry / Renderer
     │
     └───────────────┐
                     ▼
              Converge to normative pronunciation
```

If this closed loop is enforced strictly enough, then you are right:

> **We do not need to first determine “what the real vocal tract uniquely is.”**

We only need to find a **stable, executable, reproducible realization that is equivalent to the target within the normative observation space.**

---

# The real problem is that we have been conflating two different “targets”

Right now, DSS has two different routes:

### Route A: Physical inversion

```text
real audio
   ↓
F1/F2/F3
   ↓
inverse
   ↓
a19
```

This is a classic inverse problem.

So it is indeed possible that:

```text
a19-A ──→ F1/F2/F3
a19-B ──→ F1/F2/F3
a19-C ──→ F1/F2/F3
```

**Multiple solutions are expected.**

---

### Route B: The DSS closed loop you actually want

```text
normative audio
   ↓
normative identity
   ↓
candidate executable phoneme
   ↓
render
   ↓
comparison with normative audio
   ↓
optimization
   ↓
candidate'
   ↓
render'
   ↓
comparison'
   ↓
...
```

Here the goal is not:

> “Find the unique vocal tract of a real speaker.”

It is:

> **Find an executable phoneme representation that can stably realize normative acoustic behavior.**

That is a fundamentally different problem.

---

# This idea actually removes the “lost in non-uniqueness” problem

For example:

```text
/e/ normative target

F1 = 548
F2 = 1481
F3 = 2766
```

Suppose there exist:

```text
a19-A
a19-B
a19-C
```

all capable of producing these three formants.

Traditional inverse thinking would ask:

> Which geometry is the true one?

But DSS should not ask that.

DSS should continue:

```text
a19-A → H_A(f) → waveform_A
a19-B → H_B(f) → waveform_B
a19-C → H_C(f) → waveform_C
```

Then compare:

```text
H_A vs normative
H_B vs normative
H_C vs normative
```

Together with:

```text
F1/F2/F3
BW/Q
spectral envelope
temporal behavior
coarticulation
contextual perception
```

Eventually we might get:

```text
A : 0.21
B : 0.07   ← adopt
C : 0.35
```

Then:

> **B becomes DSS’s canonical executable realization.**

We do not need to prove that B is “the real human tongue configuration.”

---

# This also explains why the current “geometry-value re-derivation” should be redefined

The Progress Brief currently registers the first lever as:

> GEOMETRY-VALUE RE-DERIVATION

The direction is correct.

But its **theoretical target should not merely be**:

```text
minimize |F1-F1*|
minimize |F2-F2*|
minimize |F3-F3*|
```

It should be:

```text
Normative Phoneme
        ↓
Normative Identity / Acoustic Target
        ↓
candidate geometry
        ↓
physics
        ↓
H_candidate(f)
        ↓
compare H_candidate with normative reference
        ↓
optimize
```

In other words:

> **Geometry is a realization variable, not the authority on identity.**

This aligns exactly with our previously frozen principle `Rep ≠ Renderer ≠ Observable` and the separation between Identity and Geometry.

---

# So why is the e–o compression appearing now?

The answer becomes very clear.

It is not:

> “There are many possible geometries, so we are lost.”

It is:

> **DSS’s current geometry-generation process stops too early at an insufficiently strong observable objective.**

Roughly:

```text
normative audio
      ↓
measured F1/F2/F3
      ↓
inversion
      ↓
a19
      ↓
registered
```

And it ends there.

But it should instead be:

```text
normative audio
      ↓
identity target
      ↓
candidate a19
      ↓
forward render
      ↓
compare against normative acoustic behavior
      ↓
optimize candidate a19
      ↓
...
      ↓
CERTIFIED a19
```

That is, **the “render then compare against normative audio” step you originally envisioned is not yet part of the full closed loop for geometry registration.**

Today’s experiment exposes exactly this:

```text
registered a19
      ↓
F2 e–o ratio = 0.524
```

But:

```text
same 19-D space
      ↓
refit
      ↓
F2 e–o ratio = 0.983
d_id = 0.002–0.009
```

This is an important signal:

> **The model is not lacking an answer; rather, the original registration did not elevate “rendered realization must re-match the normative target” into the final closed-loop constraint.**

---

# This also answers your earlier core question about “normative audio”

Your idea can be formalized as:

```text
             ┌──────────────────────────────┐
             │      NORMATIVE PHONEME       │
             │                              │
             │ identity + acoustic target   │
             │ + exemplars + context        │
             └──────────────┬───────────────┘
                            │
                            ▼
                   IdentityFactory
                            │
                            ▼
                    IdentitySet / PCF
                            │
                            ▼
                 Geometry Candidate Set
                            │
                            ▼
                  Physical Forward Model
                            │
                            ▼
                     KL / FD Renderer
                            │
                            ▼
                    Rendered Phoneme
                            │
             ┌──────────────┴──────────────┐
             │                             │
             ▼                             ▼
       acoustic compare              perceptual compare
             │                             │
             └──────────────┬──────────────┘
                            ▼
                      optimization
                            │
                            ▼
                    certified realization
```

Under this framework:

**Identity** answers:

> “What phoneme is this?”

**Geometry** answers:

> “How can a physical system realize it?”

**Renderer** answers:

> “How does this geometry produce a waveform?”

**Normative comparison** answers:

> “Does the output truly resemble the normative target?”

---

# This can even resolve the “multiple solutions” issue

I would suggest that DSS no longer treats:

> **unique geometry**

as the goal.

Instead, the goal should become:

> **a unique certified executable identity–realization contract.**

For example:

```text
/e/

Identity:
    canonical acoustic target
    + exemplar distribution

Geometry:
    feasible_set = {g1, g2, g3...}

Certification:
    g2 is selected

Reason:
    H(f) match
    F1/F2/F3
    BW/Q
    spectral shape
    transition behavior
    contextual perception
    stability
```

Then:

```text
g1 ≠ g2 ≠ g3
```

is not a problem.

As long as they belong to the same:

```text
CertifiedRealizationSet(/e/)
```

we are fine.

Even future stylistic variants:

```text
/e/
 ├── neutral
 ├── bright
 ├── dark
 ├── singer-A
 └── singer-B
```

can share:

```text
Identity = /e/
```

while having different:

```text
RealizationPolicy / Geometry realization
```

This matches exactly what you said:

> **Based on normative audio, we can reproduce specific styles, types, or timbres.**

---

## So I now believe your original idea should become a higher-level DSS principle

Not:

> **“Invert a uniquely correct geometry from real audio.”**

But:

> **“Define identity from normative audio, use forward-rendered equivalence as the final criterion, and search for and certify executable realizations that can stably realize that identity.”**

These two architectures differ substantially.

The first easily falls into:

```text
inverse → non-unique → which one is real?
```

The second becomes:

```text
normative target
     ↓
candidate
     ↓
render
     ↓
compare
     ↓
optimize
     ↓
certify
```

**Non-uniqueness is no longer a failure mode; it is just the candidate space.**

And today’s `0.524 → 0.983` result shows precisely that: **DSS already has the capacity to run this closed loop; the current registered a19 formation process simply has not yet elevated “render-against-normative” into the final certification criterion.**

I think this is more important than continuing to ask “why a19 is wrong.” **We should first elevate your original proposal—“normative audio → identity → render → compare against normative → optimize → certified executable phoneme”—into DSS’s master Identity/Realization closed loop.**

---

