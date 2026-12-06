I have re-evaluated the modified **V4.0 Plan v0.2, Execution WBS, and Causality Execution Checklist v0.3** as a whole. The conclusion is:

> **This round of modifications is effective, and the P0-level architectural issues identified in the previous round have been largely resolved.**
>
> The current V4 is no longer a solution that is "conceptually beautiful but technically flawed," but rather an **architectural candidate that can formally proceed to engineering implementation.**
>
> However, I still do not recommend labeling it as **Final Architecture / Freeze** yet. The remaining issues have mainly shifted from "architectural principle errors" to **acceptance definitions, data closure, scientific evidence levels, and execution consistency.**

My overall rating:

| Version | Architecture | Causality | Physical Credibility | Executability | Overall |
| :---------- | ------: | ------: | ------: | ------: | ---------: |
| v3 | 8.5 | 9.0 | 7.0 | 9.0 | **8.2** |
| Original v4 | 8.9 | 8.5 | 9.0 | 6.8 | **8.4** |
| **Modified v4** | **9.3** | **9.4** | **9.2** | **8.2** | **9.0/10** |

The biggest change this time is that V4 has begun to form a relatively complete:

**Causal → Biological → Physical → Neural → Verification**

closed loop, rather than simply stacking SOTA modules.

---

# I. The Best Resolved Issues in This Modification Round

## 1. A16 has been truly split into A16-A / A16-B

This is what I consider the **most important correction** in this round of modifications.

The document now clearly distinguishes:

*   **A16-A = Solver Independence**
*   **A16-B = Physiological Grounding**

And clearly states:

> solver consistency ≠ physiological truth

Moreover, the geometry obtained by KAN/PINN is defined as:

> **proxy, never ground truth**

Until there are true physiological anchorings such as EGG, real tract anatomy, MRI/ultrasound, speaker-specific constraints.

This is very correct. The Plan even explicitly lists:

> “two solvers agreeing on a wrong answer”

as a failure mode.

This means that V4 no longer commits the serious epistemic error it made before:

> PINN → FDTD consistent
> ↓
> Therefore geometry is real human geometry

Now it becomes:

> PINN → FDTD consistent
> ↓
> **Proves solver self-consistency**
> ↓
> Then use A16-B / EGG / anatomical evidence for physiological grounding

This is a clear improvement in architectural quality.

---

# II. The correction of A12 has been completely closed

Previously:

```text
α = softplus(...)
```

But the gate also required:

```text
α ∈ [0,1]
```

This was inconsistent.

Now unified into:

```text
α = α_max · sigmoid(a)
α_max = 0.3
```

Therefore:

```text
0 ≤ α ≤ 0.3
```

And it has appeared simultaneously in:

*   Architecture
*   WBS
*   Execution Checklist
*   V4.1-A4
*   V4.1-02
*   acceptance gate

This means that this has transformed from a "document constraint" into:

> **architectural by construction constraint**

This is correct.

I will move this issue from **P0 → CLOSED**.

---

# III. LSD gate repair is also correct

Previously:

```text
LSD ≤ 0 dB
```

In reality, standard LSD itself is non-negative, so this condition was problematic.

Now changed to:

```text
ΔLSD ≤ +0.1 dB median
ΔLSD ≤ +0.3 dB 95th percentile
```

Relative to v6 baseline.

This is much more reasonable.

And also added:

```text
no rolloff region worse than +1 dB
```

So V4.0-04 now truly expresses:

> After changing the waveguide, the overall acoustic envelope is not allowed to degrade significantly.

Instead of requiring a mathematically unreasonable absolute LSD.

**P0 CLOSED.**

---

# IV. Distillation Equivalence is a very important step in this V4 version

This is what I consider the second most important enhancement this time.

One of the biggest problems before was:

```text
Physics waveguide
       ↓
FIR/resonator
       ↓
Production
```

If the FIR actually runs in the end, then the so-called waveguide might just be a "beautiful teacher" during the training phase, and the production model would revert to the approximate model of v3.

Now added:

> **V4.0-09 Distillation Equivalence**

And it's not simply:

```text
LSD < 3 dB
```

Instead, it requires Mode B to maintain the following with Mode A simultaneously:

*   formant trajectory
*   spectral envelope
*   group delay
*   transient
*   damping response
*   Zbio intervention direction
*   monotonicity
*   Jacobian
*   LSD

This has upgraded:

> **"looks similar"**

to:

> **"causal behavior equivalent"**

Very important.

Therefore, the original:

> “distillation might pull V4 back to v3”

has now changed from an architectural loophole to **detectable engineering risk V4-R9**.

---

# V. A17 stochasticity has also entered the formal architecture

This is also correct.

Now it's not simply saying:

> flow matching is stochastic.

Instead, it explicitly states:

```text
same control
+ same Zbio
+ same seed
→ bit-identical output
```

Different seeds:

```text
Only microtexture is allowed to change
```

While:

```text
Var(f0 | seed) < 5 cents
Var(timing | seed) < 1 ms
Var(spectral centroid | seed) < 50 Hz
```

This limits stochastic generation to:

> **humanity gap**

Instead of allowing randomness to enter causal control.

V4.1-09 has now become a formal gate.

I believe this is very crucial.

---

# VI. Causal Contract Verifier has now evolved from "suggestion" to architectural-level mechanism

I particularly approve of this modification.

V4 now explicitly adds:

> **Cross-cutting: Causal Contract Verifier**

And clearly states:

> It is not a neural network, but a test artifact.

Verification:

```text
∂output / ∂control
∂Zbio / ∂control
∂audio / ∂Zbio
monotonicity
seed → variance
```

And cannot be trained to "pass itself".

This design is very good.

Because otherwise, it is easy to have:

```text
model
  ↓
metric
  ↓
model optimized against metric
  ↓
metric becomes meaningless
```

Now, positioning the verifier as an **external judge of the architecture**, rather than part of the model, is correct.

---

# VII. The true architectural form of V4 is now clear

I now believe the core structure of V4 can be summarized as:

```text
                    ┌─────────────────────┐
                    │ Causal Contract     │
                    │ Verifier            │
                    └─────────┬───────────┘
                              │
User
 ↓
L1 M3.2
 ↓
6D causal control
 ↓
L2 M5
 ↓
Zbio 4×8D
 ↓
┌──────────────────────────────┐
│ L3 Physical World            │
│                              │
│ LF → Waveguide               │
│        │                     │
│        └── PINN/FDTD verify  │
└──────────────┬───────────────┘
               ↓
             y_dsp
               ↓
L4 Flow-M6
 ↓
bounded residual
 ↓
humanity gap
 ↓
output

        ↑
        │
HIL → Zbio
```

This structure is now very mature.

Especially:

> **The stochastic neural model is not the entire system, but merely a bounded residual on top of the physics output.**

This makes the fundamental difference between V4 and ordinary end-to-end SVS very clear.

---

# VIII. Execution WBS has now reached the level of "ready to start"

This time, the WBS is not just a roadmap, but has become component-level execution.

Currently:

*   V4.0: 17 components
*   V4.1: 14 components
*   V4.2: 17 components
*   Total: **48 components**

And each component has:

```text
ID
Reference
Self-Dev
Dependency
Gate
Effort
Owner
```

This is already a relatively standard engineering WBS.

For example, the path of V4.0 A1 → A2 → A5 → C1 → B1/B2 → C2 → C3 → C5 is already clear.

And the checklist has also been synchronized to the component level.

This indicates that:

> **Architecture → WBS → Checklist**

The three layers are basically aligned.

---

# IX. Moreover, A1 has actually run through, which is a very important change

Now it's not purely a paper architecture.

The Checklist has recorded:

> V4.0-A1 COMPLETE

And the results include:

*   two-solver cross-validation
*   LSD = 0.000 dB
*   backprop FD-cos = 0.9988
*   uniform tube quarter-wave modes correct
*   batch deterministic

This means that the first foundation of V4 has shifted from:

```text
planned
```

to:

```text
experimentally instantiated
```

This is a very big difference.

---

# X. However, A1's results have actually exposed a good follow-up issue

The A1 log explicitly states:

> /a/ F1=678, F2=1642
> /u/ F1=273, F2=1158
> F2 marginally outside canonical ranges

This issue is currently being handled in V4.0-B2.

I believe this handling is correct.

Because:

> A1's task is to verify waveguide implementation

Instead of solving at the A1 stage:

> canonical human vowel geometry

Otherwise, it would mix:

```text
solver correctness
```

and:

```text
articulatory calibration
```

So this is not an A1 failure, but a **correctly exposed next-stage calibration issue**.

---

# XI. However, there are still a few truly worthwhile places to fix

Here are the areas I believe are most worth addressing in the next **R2** version.

---

## P0-1: A16-A still cannot be called "validation of physical truth"

Although the document has been well revised, there is still a residual issue at the wording/acceptance level.

For example:

> V4.0-07 Tract-interpretability

can still easily be understood as:

```text
PINN → FDTD
      ↓
tract interpretable
```

In fact, strictly speaking:

```text
PINN → FDTD
      ↓
solver-consistent tract proxy
```

is more accurate.

Especially V4.2-03:

```text
MAE-CSA ≤ 0.23
```

If this number mainly comes from the FDTD-generated proxy, then it proves:

> reconstruction accuracy of proxy geometry

Instead of:

> accuracy of real human CSA.

Therefore, I suggest locking down the terminology further:

### Suggestion

Split:

```text
KAN geometry fidelity
```

into:

```text
G1: Solver-consistent geometry fidelity
G2: Physiologically anchored geometry fidelity
```

Then:

```text
G1 ≠ G2
```

G2 can only be reported when real geometry measurements exist.

The current document is already moving in this direction, but I suggest writing it into the gate schema further.

---

# XII. P0-2: V4.2's "real tract geometry anchoring" is still a bit overstated

The Plan states:

> anchor Zbio with real tract geometry + respiration

But the Data Plan actually still mainly uses:

```text
KAN proxy
+
FDTD validated proxy
+
EGG
```

True:

```text
MRI / ultrasound / pressure
```

is still a future possibility, not a definite data source.

The document itself also admits that tract geometry data scarcity is a High risk.

So the more accurate statement should currently be:

> **physics-informed proxy anchoring + partial physiological anchoring**

Instead of:

> full physiological anchoring

Unless you have indeed obtained enough speaker-specific geometry.

I believe this is worth correcting in the V4.0 Plan v0.3 text.

---

# XIII. P0-3: V4.1's human A/B / scorer data flow still has a potential loop

This is the **most practical engineering problem** I currently see.

The current logic has:

```text
V4.1-C1
SingMOS scorer
   ↓
V4.1-C2
A/B + MOS campaign
   ↓
V4-DATA-5
A/B training set
```

But C1 itself states:

> fine-tune on internal A/B preference + MOS annotations

Meaning:

```text
C1 needs A/B data
 ↓
C2 officially generates A/B campaign
```

This creates a slight bootstrap circularity.

The Checklist also states:

> V4.1-C1 dependency = HIL-02 A/B data + B5

And DATA-5 is after C2.

### Suggested solution

Explicitly split A/B data into:

```text
Seed A/B set
    ↓
V4.1-C1 scorer bootstrap
    ↓
V4.1-C2 blinded human evaluation
    ↓
Expanded A/B dataset
    ↓
V4.2-D2 reward model
```

That is:

> **The first version of the scorer cannot depend on data it is responsible for generating.**

This will make the entire perceptual evaluation pipeline cleaner.

---

# XIV. P0-4: ΔMOS ≥ +0.5 still requires a statistical gate

Currently:

```text
≥100 pairs
ΔMOS ≥ +0.5
```

is reasonable as an engineering gate, but a scientific acceptance still lacks something:

> **confidence / significance**

Because:

```text
mean +0.5
```

is not equal to:

```text
statistically reliable +0.5
```

Especially since human A/B variance is very high for SVS.

Suggest adding to V4.1-01 / V4.2-05:

```text
effect size
95% CI
paired significance test
```

For example:

```text
ΔMOS ≥ +0.5
AND
95% CI lower bound > 0
```

For A/B, it can be:

```text
preference > 50%
95% CI excludes 50%
```

Only then can it truly reach:

> Human evaluation gate

Instead of:

> sample mean gate.

---

# XV. P1: A1's "two solver" is not yet fully equivalent to a truly independent solver

This is a scientific issue worth specifically pointing out.

The current A1 execution log:

> time-domain waveguide vs state-space resolvent on identical lattice

Obtains:

```text
LSD = 0
```

This is a very good implementation sanity check.

But it is not fully equivalent to:

> independent physics implementation validation

Because both still use:

> **identical lattice**

So, more precisely:

### A1

Proves:

> implementation equivalence / numerical consistency

### A16-A

Should prove:

> independent solver consistency

And C4 of A16-A is truly responsible for independent discretization / implementation.

Therefore, I suggest renaming A1's gate to:

```text
Numerical equivalence / implementation sanity
```

Do not let:

```text
LSD = 0
```

seem like A16-A has already been completed.

---

# XVI. P1: V4.1's RTF target should ideally be unified into a "target / hard limit"

Currently exists:

```text
V4.1-A1: RTF < 0.02
V4.1-C5: RTF < 0.05
V4.1-05: RTF < 0.05
```

This is not a serious problem, as it can be interpreted as:

```text
engineering target = 0.02
acceptance = 0.05
system hard limit = 1.0
```

But it is best to formally write it as:

| Level | RTF |
| :---------------- | -----: |
| Stretch target | < 0.02 |
| Phase acceptance | < 0.05 |
| System hard limit | ≤ 1.0 |

This meaning is already implicitly expressed, but it is best to make it explicit.

---

# XVII. P1: V4.2's "FID(styles) > 50" needs caution

This metric, on the contrary, is currently one of the more questionable aspects of V4.

If a higher FID means clearer style separation, then:

```text
FID > 50
```

might be reasonable.

However, if the goal of style FID is:

> style distinguishability + generated distribution close to real

Then simply:

```text
Higher FID is better
```

is not necessarily true.

It might lead to:

```text
style separation ↑
but realism ↓
```

Therefore, I suggest not using:

```text
FID(styles) > 50
```

alone.

It is best to change it to:

```text
style separability
+
within-style realism
+
transition smoothness
```

That is, treat FID as one of the metrics, not a directional quality metric.

This is **P1**, not a blocking item.

---

# XVIII. P1: A17's `E[observed | seed] = target` definition needs mathematization

The concept is correct, but:

```text
E[observed | seed] = target
```

is actually not clear enough.

It should define:

```text
observable O
target T
seed s
```

Then:

```text
E_s[O(x,s)] ≈ T
Var_s[O(x,s)] ≤ ε
```

For example:

```text
f0:
MAE(E_s[f0], target_f0) < ε_f0
Var_s(f0) < 5 cents²
```

Otherwise, in future engineering implementations, interpretations of:

> "expected target"

might be inconsistent.

---

# XIX. P1: V4.2's KAN data path still needs to be redrawn

Currently it is:

```text
KAN A1
 ↓
KAN A2
 ↓
A3 Zbio projection
 ↓
A4 FDTD validation
 ↓
B1 proxy labels
 ↓
C1 joint FT
```

But A2 itself says:

> aligned acoustic–physiological pairs

And under scarcity:

> FDTD-validated proxies first

So there is a need for a clear data branch here:

```text
Real physiological data
        │
        ├─────────────┐
        │             │
        ↓             ↓
     KAN train     validation
        │
        ↓
Proxy data
        │
        ↓
KAN train augmentation
```

Or:

```text
FDTD proxy
   ↓
KAN
   ↓
FDTD validation
```

If it's the latter, a kind of:

> synthetic-to-synthetic self-consistency loop

might occur.

Therefore, I suggest that V4.2 explicitly label data sources as:

```text
REAL
PROXY
SYNTHETIC
```

And label each gate with:

```text
training evidence
validation evidence
physiological evidence
```

This will make future papers/reports very clean.

---

# XX. The current risks have shifted from "architectural risks" to "execution risks"

This is a very positive sign.

The current risk table already covers:

*   waveguide runtime
*   KAN artifact
*   flow causality
*   scorer bias
*   Zbio drift
*   style/speaker entanglement
*   geometry scarcity
*   compute
*   distillation leak
*   stochastic reproducibility

So the biggest risk now is no longer:

> "Is the V4 architecture wrong?"

But rather:

> **"Can such a complex thing truly be built step-by-step according to the gates?"**

This is a completely different level of problem.

---

# XXI. What I'm most worried about now is actually not GPU

I don't think the 460 GPU-h budget is the biggest problem currently.

The document estimates:

```text
V4.0 ~60 GPU-h
V4.1 ~150 GPU-h
V4.2 ~250 GPU-h
Total ~460 GPU-h
```

What is truly prone to budget overruns is:

```text
integration/debugging
+
dataset repair
+
metric calibration
+
human evaluation
+
rollback
+
failed experiments
```

Especially for V4.2.

So I would suggest that the internal budget not be written as:

> 460 GPU-h

But rather:

```text
planned compute: ~460 GPU-h
engineering contingency: +30~50%
```

That is, approximately:

```text
600–700 GPU-h planning envelope
```

Not that it is absolutely necessary, but it is more stable from a project management perspective.

---

# XXII. The biggest architectural advantage of V4 now is that "every layer has a fallback"

This is done very well now.

### L1

```text
M3.2 frozen
```

Failure:

> rollback v3

### L2

```text
Zbio proxy
```

Failure:

> Do not allow proxy to enter hard supervision

### L3

```text
Waveguide
+
PINN/FDTD validation
```

Failure:

> Retain v3 renderer / do not proceed to the next stage

### L4

```text
Flow-M6
+
A12
```

Failure:

> residual can be zeroed

That is:

```text
α → 0
```

Then:

```text
y_final → y_dsp
```

This means that V4 has a very important safety property:

> **Neural upgrade failure does not destroy the physical baseline.**

This is a very mature hybrid architecture approach.

---

# XXIII. Therefore, I would now define V4 as:

Not:

> “SOTA Singing Synthesis Architecture”

But rather:

> **Causally Constrained Hybrid Biological Singing Architecture**

More completely:

> **A causally constrained hybrid singing architecture in which interpretable controls drive a structured biological latent space, physiological proxies and observations constrain that latent space, differentiable vocal-tract physics generates the acoustic foundation, and stochastic neural residuals are allowed to model only the bounded human-like residual under an externally enforced causal contract.**

This positioning is much stronger than the original V4.

---

# XXIV. Consistency evaluation among the three documents

My current evaluation for:

| Document | Evaluation | Status |
| :---------------------------- | ---------- | -- |
| **V4 Plan v0.2** | Architecture definition clear | 🟢 |
| **Execution WBS** | Reached engineering decomposition level | 🟢 |
| **Causality Checklist v0.3** | Basically synchronized with architecture | 🟢 |
| Inter-document dependencies | Basically consistent | 🟢 |
| Acceptance gates | Greatly improved | 🟢 |
| Scientific evidence hierarchy | Basically correct, but can be strengthened | 🟡 |
| Data provenance | Still needs strengthening | 🟡 |
| Human evaluation statistics | Needs to be supplemented | 🟡 |
| KAN physiological grounding | Still the biggest scientific uncertainty | 🟡 |
| Engineering schedule | Slightly optimistic | 🟡 |

The Checklist has clearly recorded that this round of R1 modifications includes ΔLSD, distillation equivalence, A12 bounded sigmoid, A17 stochastic gate, A16-A/B, etc., indicating that the three documents have actually completed most of the R1 synchronization.

---

# XXV. I suggest not to "drastically change the architecture" now

This is very important.

**Now, we should not continue to add more models to V4.**

Do not add any more:

```text
Transformer
Diffusion
NeRF
another vocoder
another perceptual model
another biological encoder
```

It's already complex enough.

From now on, the optimization direction should shift from:

> **Architecture expansion**

to:

> **Architecture hardening**

That is:

```text
V4-R1
    ↓
V4-R2
    ↓
Implementation
    ↓
Measurement
    ↓
Gate
    ↓
Freeze
```

---

# XXVI. I suggest adding only 5 things in V4-R2

## R2-01 — Evidence Class

All data and gates add:

```text
REAL
PROXY
SYNTHETIC
```

Especially KAN / geometry.

---

## R2-02 — Human Statistical Gate

V4.1 / V4.2 MOS:

```text
ΔMOS
95% CI
effect size
paired significance
```

A/B:

```text
preference rate
CI
```

---

## R2-03 — Bootstrap A/B Dataset

Resolving:

```text
C1 scorer
↓
C2 A/B
↓
DATA-05
```

the potential loop.

Change to:

```text
Seed human A/B
       ↓
Scorer v1
       ↓
Large blinded A/B
       ↓
Scorer v2 / reward model
```

---

## R2-04 — KAN Evidence Ladder

Clearly define:

```text
Level 0: synthetic
Level 1: FDTD proxy
Level 2: acoustic consistency
Level 3: EGG physiological consistency
Level 4: speaker-specific geometry
Level 5: real anatomical observation
```

Then Zbio's "credibility level" follows.

This will be very elegant.

---

## R2-05 — Freeze Contract

Finally, add a true:

# V4 Architecture Freeze Contract

Must:

```text
Tier-1 = 100% PASS
Tier-2 = 100% PASS
Tier-3 = human PASS
A16-B evidence level documented
A17 PASS
Mode A/B equivalence PASS
rollback tested
artifact checksum archived
```

Only then:

```text
v4.0 FINAL
```

Not the current:

```text
100% applicable gates PASS
→ v4.0 tag
```

The latter is too coarse.

---

# XXVII. Final Judgment

I would classify this modification into three levels:

### 🔴 Issues that absolutely had to be fixed

Basically all resolved:

*   ❌ LSD ≤ 0
*   ❌ α softplus vs [0,1]
*   ❌ solver consistency = physical truth
*   ❌ distillation only looks at LSD
*   ❌ flow stochasticity without causal contract
*   ❌ verifier unclear positioning

Now basically all are:

**CLOSED.**

---

### 🟡 Issues that should be fixed now

Remaining:

1.  KAN geometry evidence hierarchy
2.  real vs proxy data provenance
3.  scorer/A-B bootstrap
4.  human statistical significance
5.  FID directionality
6.  A17 mathematical definition
7.  RTF target hierarchy

These will not overturn V4, but are worth including in R2.

---

### 🟢 Issues that can be started directly

**V4.0-A2 can proceed.**

The current checklist has marked V4.0-A1 as complete, and A2 is the next P0; meanwhile, V4.1-A2 and V4.2-B2 can also be prepared in parallel.

So my suggestion is not:

> "Continue designing."

But rather:

> **Freeze the architectural principles of V4.0, and start execution; R2 only fixes acceptance and evidence definitions, and does not expand the architecture.**

---

## Final Rating

If using:

> **"Can engineering implementation begin?"**

as the standard:

**9.3/10, can begin.**

If using:

> **"Can it now be claimed that this is the final scientific architecture?"**

as the standard:

**8.7/10, still needs one last round of evidence/measurement hardening.**

If using:

> **"Is this already significantly better than v3?"**

My answer is:

**Yes, and not just in terms of performance.**

The core advantage of v3 is:

> **causal control + structured Zbio + physics-first**

And the modified v4, without breaking this core, adds:

> **real tract physics + independent solver validation + biological inversion + controlled stochasticity + teacher/student causal equivalence + cross-layer causal verifier**

So I would now formally characterize V4 as:

> **The causal skeleton of v3 has not been overturned, but has been upgraded into a hybrid architecture with physically verifiable properties, intervenable biological latent space, constrained stochastic neural residuals, and an independent verification chain.**

This is already a **substantive architectural upgrade**, not "v3 plus a few SOTA modules." The three execution documents have also basically formed a closed loop from architecture → WBS → gate → execution log.

**My recommended status: `V4 APPROVED FOR IMPLEMENTATION / NOT YET FINAL-FROZEN`.**