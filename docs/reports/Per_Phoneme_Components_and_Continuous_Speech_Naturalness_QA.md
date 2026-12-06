# Per-Phoneme Components and Continuous-Speech Naturalness Technical Plan — Q&A

---

Q:

Is the suggestion below reasonable? A judgment, please.

---

A:

**Your diagnosis is basically correct, but it needs one key split. Automatic parameter tuning is the right framework, but it only works on paths where the parameters are still sensitive to the output.**

### Where each half of your statement holds

Statement | Evidence | Conclusion

:-- :-- :--

Phonetic construction can yield differentiable vowel parameters | geo-lib real geometry: i 490/1593 · a 645/1494 · u 462/1305; P2 E2 full-chain dF1 is 246–488 Hz | Holds (when real geometry targets are used)

If parameters use CoreArtic means, the same construction cannot differentiate | F1 spread only 50 Hz | Holds — the source of the targets is critical

The neural renderer loses these differentiable parameters | C0: even with input exemplars, ZW-V1 still merges | Holds — R2 a44→mel under L1

The physical chain does not lose them | P2 E2: /u/ separates, /a-i/ human ABX 6/6 @ 385 Hz | Identity is preserved outside R2

Therefore: the parameters can differentiate; the L1 neural renderer cannot preserve that differentiation. That is the one-sentence summary of the entire C1 series.

### Can "automatic tuning against a reference vowel specification" solve it?

As a goal definition, yes; as a concrete recipe, it does not follow automatically. It depends on what is being tuned:

Automatic tuning target | Facing an already-collapsed R2 | Facing the physical chain / calibrated geometry

:-- :-- :--

Inference-time control variables / geometry, until measured F1/F2 hits the standard | Unlikely — R2 is nearly insensitive to a44 (about 2 Hz of jitter) | Proven (P2 E2) — search/calibration can lock each vowel

Training-time closed-loop formant matching (measure output → loss → update) | Promising but unproven — stronger than our soft formant pull; still experimental | Cheap and natural (the identity is already there)

Runtime user/reference conditioning | Cannot fix it if layer A itself is wrong | Stylizes layer A without redefining /a/ vs /i/

### My recommendation

Adopt your two-layer scheme as the substitute program for C1 — layer A = canonical vowels locked by comparison against a standard table (geo-lib / specified formants); layer B = reference samples + user conditioning for desired matching.

Do the automatic tuning on paths where parameters still drive the sound — calibrate phoneme→geometry (or 6-D control) so the physical/formant-fidelity path hits the standard characteristic signature; then freeze those defaults. This is architecture-native, and half of it is already built.

Stop requiring R2 to be the sole carrier of vowel identity. Keep REC-K1 (texture cannot see a44), or add a REC-K3 physical critic so that the neural residual cannot erase layer A. Identity lives in geometry; completion lives in the neural layer.

Then layer B (samples + user conditioning) is stacked on top of the frozen layer A — consistent with D-A10 (per-voice cost) and the hybrid contract.

**Summary:**

Your understanding is correct: the construction can yield differentiable parameters, and the L1 neural renderer cannot hold them.

Automatic tuning can solve it, provided the tuning is applied on paths that are still sensitive to the parameters (geometry / physical chain), and the canonical vowel is treated both as the optimization objective and as the acceptance standard. One must not expect that "tuning the parameters a bit more" on the already-collapsed R2 will separate the vowels.

Would you like me to write the concrete experimental design of this two-layer scheme as a registered Phase-0 entry? Including the objective-function form and acceptance criteria for the layer-A calibration loop.

---

A:

# Can the renderer Be Repaired? — A Theoretical and Technical Layered Judgment

**Conclusion first: under the premise of "keeping the per-frame point-estimate loss," there is no solution in theory; under the premise of "allowing the estimation target to change," there is a solution in theory with a clear path — but the failure point of every path lies in the "training process," not in the optimum itself.**

## I. First Define "Repair" Clearly (Two Strengths)

- **Weak repair**: the renderer output passes the ZW-V1 contrast gate — different a44 values produce separable outputs.
- **Strong repair**: the renderer recovers the full conditional distribution p(mel|a44) — the output set covers the true multimodal structure, both faithful and diverse.

The answers to these two definitions differ, so they are judged separately below.

## II. Theoretical Layer: Which "Repairs" Do Not Exist Mathematically At All

**Collapse is not the renderer's disease, it is the loss's disease — this must be stated definitively.**

The Bayes-optimal solution of per-frame L1 is the conditional median (for L2, the conditional mean). As long as p(mel|a44) is genuinely multimodal, the median lands in the low-density region between modes, and "collapse" is itself the global optimum. **Therefore:**

- Changing architecture, deepening/widening, changing optimizer, tuning learning rate, adding regularization — all ineffective, because none of them change the Bayes-optimal solution;
- Adding information on the conditioning side (F0/spk/context) is only effective to the extent that "multimodality is thereby eliminated" — and residual multimodality in continuous speech (micro-prosody, non-periodicity, phase-level randomness) is in principle non-eliminable, and can only be pushed into perceptually irrelevant dimensions;
- Precisely stated, collapse is not even "the output being independent of a44" (the median is still a deterministic function of a44), but rather that **contrast-relevant directions have no influence on the median**. This explains why a classifier head (R7) is the right medicine as a repair means.

**Corollary: within the point-estimate framework, "repairing the renderer" is a non-existent technical problem — what you can change is only the rate of approaching the optimum, not the optimum itself.**

## III. Theoretical Layer: Which Repairs Hold Mathematically

Strict paths exist, because there is a class of losses whose global optimum **is the conditional distribution itself, rather than any statistic of it**:

**1. Distributional losses (the theoretical basis of strong repair)**

- **Strictly proper scoring rules** (Gneiting & Raftery 2007): negative log-likelihood has the true conditional distribution as its unique optimum in function space. Mixture density networks (Bishop 1994), conditional flows, and conditional Score/Flow Matching for diffusion models all fall into this class — **multimodality is explicitly preserved by the optimum, so collapse theoretically does not exist**.
- Quantile regression (pinball loss) works the same way: predicting the full quantile function = predicting the entire conditional distribution.

**2. Well-posedification (the limit form of weak repair)**

- If conditioning makes p(mel|a44, ctx) approach unimodality, point-estimate losses become justified again. Theoretically self-consistent, but as noted above it can only be gradual, never complete.

**3. Distribution matching / adversarial (the theoretical basis of C1a)**

- Under the optimal discriminator, the generator's optimum is the true distribution (Goodfellow et al. 2014; the Wasserstein form of WGAN, Arjovsky et al. 2017). The theory holds — but ironically, GAN's own characteristic failure mode is precisely **generator mode collapse**, i.e. it uses the same class of mechanism while solving the same disease.

## IV. Technical Layer: Theory Holding ≠ Training Can Arrive

The actual risk of every theoretical path occurs at the **optimization-dynamics layer**, which is the most honest technical judgment:

| Path | Theoretical optimum | Actual failure mode |
|:--|:--|:--|
| Distributional loss (flow/MDN/diffusion) | True conditional distribution, no collapse | **Posterior / latent collapse**: the network learns to ignore the stochastic source and fall back to deterministic prediction (the classic disease recorded by Bowman et al. 2016). Countermeasures: KL annealing, free bits, InfoVAE — all empirical patches with no convergence guarantee |
| Adversarial matching (C1a) | True distribution | Unstable training, an over-strong discriminator → vanishing gradients, mode loss; plus the prior-strength problem (already registered) |
| Well-posedification (R1/R2) | Any point loss is justified under unimodality | Ambiguous split boundary; residual multimodality flowing back in; shortcut risk from conditional information |
| Bypassing (the two-layer scheme) | Does not depend on the renderer carrying identity | The enforcing power of REC guards must be verified at the final output end |

**Key asymmetry: the evidence for renderer collapse (holdout 2.51) shows that capacity and representation are not the bottleneck — which means the failure risk of the distributional path is not "the network cannot learn it," but "the training dynamics do not converge to the theoretical optimum." That is far better than "theoretically impossible," but it is a real engineering risk.**

## V. Verdict: Return to the Execution Layer

**Weak repair**: entirely feasible and cheap — contrastive supervision (R4/C1(b)) essentially pulls the solution of a multi-objective optimization from "the median" toward "the gate-passing region," with no distribution modeling required. This is the already-registered mainline.

**Strong repair**: the theoretically cleanest option is the distributional loss (the R3 flow route), rather than adversarial (C1a) — flow infrastructure already exists within the project, the propriety of NLL is backed by theorem, C1a does not have that. But this engineering cost should be paid only **when sampling diversity is genuinely needed**.

**And the two-layer scheme changes the nature of the problem**: if identity moves out of the renderer (layer A geometry locked), the renderer is left with only texture-completion duty — at that point the only residual multimodality is texture-level randomness, weak repair (fidelity L1 + REC guards) is most likely already sufficient, and strong repair is demoted to an "optional enhancement." **In other words, once the two-layer scheme is adopted, "repairing the renderer" degrades from a mainline problem to a texture-quality problem.**

One-sentence answer to your question: **the renderer is not unfixable — it just cannot be fixed under the original loss; the three theoretical levers that can fix it (distributional loss, well-posedification, moving identity out) are all registered, and the decision now reduces to a single question — do you still need the renderer to carry identity? If the two-layer scheme holds, the answer is no, and most of the repair problem disappears with it.**

---

Q:

The next question is: do I keep repairing, or adopt the two-layer structure? Which one better fits the direction of per-phoneme components?

---

A:

# Judgment: Adopt the two-layer structure. It is not a compromise but the natural completed form of the per-phoneme-component direction

## I. First Ask a Discriminating Question: What Is a "Component"?

The core promise of the per-phoneme-component direction is not "synthesize using discrete units," but:

> **Each phoneme's identity is an enumerable, inspectable, replaceable, and certifiable unit; instance variation (speaker, style, reference sample) is stacked on top of the component rather than dissolving inside it.**

Measuring both paths against this standard:

| Test item | Repairing the renderer | Two-layer structure |
|:--|:--|:--|
| Can each vowel's identity representation be **enumerated**? | No — identity is dissolved in network weights | Yes — the calibration table is the component inventory |
| Can a single component be **inspected/certified**? | Only end-to-end testing as a whole | Per-phoneme certification against the standard table (the native duty of the layer-A closed loop) |
| Can a single component be **replaced** without touching the rest? | No — retraining rewrites everything | Change the table entry + re-freeze, nothing else moves |
| Causal completeness of the intervention gate | Statistical assurance | **Structural assurance** — identity is on the control plane |

Even if repairing the renderer technically succeeds, what it produces is "a black box that happens to pass the contrast gate" — it satisfies vowels defined **functionally**, not vowels defined **as components**. And the already-registered criterion of Intervention Gate 4/4 is, in essence, a demand for component-level causal completeness — the two-layer structure satisfies it constructively, whereas the repair path only ever satisfies it empirically.

## II. The Fundamental Conflict Between the Repair Path and the Direction

There is a sentence in the original diagnostic document that actually already answered this question, it was simply never expanded: **"Requiring a per-frame L1 neural renderer to reinvent the contrasts that the physical/control plane already carries is a category error."**

The knowledge allocation of the per-phoneme-component direction ought to be:

- **phoneme identity → component plane** (phoneme→geometry mapping, whose physical-chain fidelity is already proven by P2 E2)
- **articulatory gestures → control plane** (a44 trajectory)
- **timbre/texture → neural plane**

Repairing the renderer = requiring the neural plane to take on the duty of the first layer again. This is not merely an engineering detour; it is **re-entangling knowledge that has already been separated** — the component direction spent so many steps extracting identity out of data into explicit geometry, only to stuff it back into weights, which is walking backwards.

There is also a structural advantage worth naming: **the two-layer scheme's engineering risk is linearly predictable** (calibration loop + REC guards, verified item by item), whereas the repair path's risk is concentrated in training dynamics (posterior collapse, GAN stability), which is long-tail risk. For a project with acceptance gates, the former is far more controllable.

## III. In Fairness: When Is the Repair Path Actually Right

There is exactly one circumstance: if the product direction pivots to an **end-to-end data-driven, naturalness-over-controllability** paradigm — then the component plane itself must be abandoned, and only then does repairing the renderer have directional legitimacy. But as long as "per-phoneme components" remains the project direction, the repair path is swimming against the current.

## IV. The Two-Layer Structure's Own Debt Must Be Acknowledged

Directional fit does not mean zero cost. The two-layer scheme owes one registered debt: **coarticulation in continuous speech**. Freezing per-phoneme defaults guarantees the isolated canonical vowels, but in continuous speech a phoneme's identity is modulated by context — components need **composition rules** (interpolation/overlap mechanisms on the geometric surface). This debt must be repaid on either path (repairing the renderer likewise has to learn coarticulation implicitly, and more opaquely at that), but the two-layer scheme turns it into an explicit engineering problem — which is in fact a bonus for the component direction: **the composition rules are themselves part of the component theory**, and will be made into inspectable objects rather than statistical traces in weights.

## V. Verdict

**Adopt the two-layer structure, and demote "repairing the renderer" as a whole.** This is not merely choosing the lesser of two evils, but a directional-consistency verdict:

- **Layer A (calibration + freezing) = component plane**: the unit of phoneme identity, at which point the component direction closes its loop;
- **Layer B (reference sample + user conditioning) = instance-variation layer**: priced per voice (D-A10), stacked without disturbing the components;
- **Renderer = shared rendering infrastructure**: demoted to texture completion, floored by L1 + REC guards, no longer carrying identity duty;
- The C1 series is de-scoped per last round's verdict; R3 becomes only an optional enhancement for texture diversity.

The only revision to the execution checklist: in the previous round's merge table, "layer-A calibration closed loop" is upgraded from a Phase 0 entry to the **main program** — the repair route is formally removed as a parallel alternative. The endpoint of the per-phoneme-component path was always "phonemes have explicit identity"; the two-layer structure is how you get there, not a way around it.

---

Q:

Regarding the renderer, an intermediate layer could be inserted: one phoneme component paired with one renderer.

---

A:

# Judgment: This insertion layer is directionally correct, and closer to componentization than a "shared renderer" — it makes the renderer itself part of the component

## I. Why It Is Theoretically On Target

Revisiting the collapse theorem: the shared renderer's fatal weakness is that **inter-phoneme contrast is required to be carried by one and the same set of weights**. Once you have "one renderer per phoneme component," the contrast required by registered acceptance (ZW-V1's i/a/u separation) no longer depends on weights — it is **structurally guaranteed by the routing/selection itself**. This amounts to extending layer A from a "phoneme→geometry table" to a complete component package of "phoneme → (geometry defaults + renderer instance)."

Even better is its effect at the loss level: within its own phoneme partition, each renderer's per-frame L1 Bayes-optimal solution is **the conditional statistic internal to that phoneme** — which is exactly "the canonical texture of the canonical phoneme." What was called "collapse" in the shared renderer becomes a **feature** after partitioning: inter-phoneme contrast is guaranteed by routing, intra-phoneme averaging is given away for free by L1, and genuine intra-phoneme multimodality (speaker, style, micro-prosody) is handed to layer B (reference sample + user conditioning). Every previously analyzed item closes its loop.

Formally: this is a **task-space split** of attack surface A, far harder than R2 (conditional enhancement) — not "giving the network more conditional information," but "cutting the multimodal distribution apart so each sub-task is approximately well-posed."

## II. Component Consistency Check

| Test item | Shared renderer + REC guards | One renderer per phoneme |
|:--|:--|:--|
| Replacing a single phoneme | Change the table entry, but the texture is shared | **Replace the whole package** (geometry + weights), the component is genuinely self-contained |
| Per-component certification | Back-inferred end-to-end | Each renderer independently accepted, attributable |
| Component inventory | Half (geometry only) | Complete |
| Intervention gate | Structurally guaranteed (identity on the control plane) | Same, and can be added at the **component level**: per-renderer intervention testing |

This is the neural-era counterpart of the classic unit-selection / waveform-concatenation paradigm — **a phoneme unit library + neural texture**. The component direction arriving at this step is natural: geometry is the component's skeletal definition, the renderer is the component's muscle, and only the two together form a deliverable component.

## III. Three Costs That Must Be Acknowledged

**1. Coarticulation in continuous speech — the old problem, but with a changed form.**

The lessons of classic concatenative synthesis apply fully: isolated single-phone renderers produce artifacts at continuous-speech boundaries (formant-trajectory continuity across boundaries is a physical fact, and stationary intra-phoneme texture cannot supply it). The historical answer is context-dependent units (diphone/triphone), at the cost of exponential unit-library inflation. I recommend writing this into the roadmap explicitly: **stage one implements only single-phone renderers** (precisely aligned with the acceptance scope of the ZW-V1 isolated-vowel gate), and **boundary blending is done on the geometric/control plane** (the a44 trajectory is itself continuous; cross-boundary interpolation is handled by the control plane), registering "diphone renderers" as a candidate extension for continuous-speech realization rather than the default.

**2. Data fragmentation.**

Each renderer sees only this phoneme's data. For most phonemes the data volume suffices to train a small narrow-task model, but a **per-phoneme data-sufficiency audit** must be run first, with a contingency plan for sparse phonemes (candidate options: a shared low-level acoustic front end + per-phoneme head — but this reintroduces shared weights, and in terms of attribution one must argue that the front end contains no phoneme identity; or allowing sparse phonemes to fall back to the shared renderer, explicitly marked in the component table).

**3. Training and maintenance cost ×N.**

N phonemes = N models. This is an inherent cost of the component direction, and once the direction is set it must be accepted — but each renderer can be very small (narrow task), and training is fully parallel. In engineering terms this is a linear cost, not an exponential one.

## IV. A Discipline That Must Be Held

The input interface of the per-phoneme renderer must stay clean: **each renderer accepts only this phoneme's geometric/control input and does not see global context**. Once shared context conditioning is fed to each renderer (for the sake of naturalness), shortcut risk and murky attribution are reintroduced — that amounts to replicating the shared renderer's problem N times. The correct outlet for continuous-speech naturalness is trajectory continuity and geometric interpolation on the control plane, not a context backdoor into the renderers.

## V. Verdict and Execution Revision

**Adopted.** This strengthens rather than replaces the two-layer structure: layer A is extended into a complete component package (geometry defaults + renderer instance + calibration certification), layer B is unchanged, REC guards are configured per renderer, and acceptance is executed per component.

Three revisions to the execution checklist:

- **Redefinition of the layer-A component table**: phoneme → (geometric standard signature, renderer instance ID, calibration record), with the freezing protocol unchanged;
- **Acceptance made per component**: each renderer independently passes a ZW-V1-type single-phone gate + holdout-L1 + held-out variant-speaker check, plus one added **component-level intervention test** (replacing a single renderer affects only the corresponding phoneme);
- **New audit item**: per-phoneme data sufficiency + purity of the renderer input interface (no shared context).

**One sentence: this insertion layer turns "phoneme component" from "geometric definition + shared rendering" into "geometric definition + dedicated rendering" — the component becomes, for the first time, a unit that can be packaged, replaced, and certified as a whole. That is the complete form of the per-phoneme-component direction.**

---

I think this scheme is **directionally valuable, but the current "one full renderer per phoneme" conclusion moves too fast**. The earlier "two-layer structure" judgment basically holds; this last step needs its strength downgraded by one level:

> **"Phoneme-level renderer isolation" should be treated as an experimental architecture, rather than defining N independent renderers as the final architecture now.**

The most critical problem is: **it solves the shared R2's "cross-phoneme conditional averaging," but it does not guarantee in theory that each renderer outputs the correct phoneme.**

---

# 1. I Basically Agree With the First Half of the Judgment

These diagnostic paragraphs hold:

```text
phoneme identity
      ↓
Layer A: canonical geometry / physical signature
      ↓
physical chain
      ↓
Layer B: neural completion / texture
```

Especially this sentence:

> One should not require a neural renderer to reinvent the phonetic contrast that the physical/control plane already has.

This is highly consistent with your current DSS evidence chain.

There is already a fairly clear layering:

```text
               already proven
                    │
         ┌──────────┴──────────┐
         │                     │
   control causality     physical identity
         │                     │
      PASS                  PASS
         │                     │
         └──────────┬──────────┘
                    ▼
              R2 renderer
                    │
                    ▼
           identity collapse
```

So **taking phoneme identity out of the neural renderer's duties**, I believe, is the correct architectural move.

---

# 2. But "One Phoneme One Renderer = Collapse Theoretically Solved" Needs Correction

This is the one sentence in the whole scheme I most want to modify.

The original logic is:

> The shared renderer's inter-phoneme contrast is carried by one and the same set of weights; after splitting into per-phoneme renderers, the contrast is guaranteed by routing.

This actually confuses two concepts:

### A. routing identity

This really can be structurally guaranteed:

```text
/a/ → Renderer_A
/i/ → Renderer_I
/u/ → Renderer_U
```

So you will not get:

```text
/a/ → shared R2
/i/ → shared R2
/u/ → shared R2

          ↓

     same median-like output
```

This point holds.

### B. acoustic identity

But:

```text
/a/ → Renderer_A → ?
/i/ → Renderer_I → ?
/u/ → Renderer_U → ?
```

is not guaranteed by routing.

It is entirely possible to get:

```text
Renderer_A → generic vowel X
Renderer_I → generic vowel X
Renderer_U → generic vowel X
```

or:

```text
Renderer_A → incorrect /a/
/Renderer_I → weak /i/
/Renderer_U → weak /u/
```

and even for each renderer to undergo its own conditional averaging.

So strictly speaking:

> **A per-phoneme renderer eliminates "shared conditional averaging caused by cross-phoneme competition," but it does not eliminate the estimation error inside the renderer, nor does it automatically guarantee acoustic target correctness.**

This distinction should be written into the technical plan.

---

# 3. Therefore I Would Change the Architecture to "Three Layers" Rather Than a Simple Two

The current "two-layer" concept can in fact be organized further as:

```text
Layer A — Phoneme Component
│
├── canonical phoneme identity
├── calibrated geometry / 6-D control
├── physical acoustic signature
└── renderer binding
        │
        ▼
Layer B — Renderer / Texture Completion
│
├── canonical texture
├── speaker/style adaptation
└── stochastic detail
        │
        ▼
Layer C — Continuous-Speech Composition
│
├── coarticulation
├── trajectory continuity
├── prosody
└── boundary blending
```

where **Layer A is the sole authority of phoneme identity**.

The renderer is not responsible for defining:

> "What is /a/?"

but is responsible for:

> "Given an already-defined /a/, how do you turn it into a natural /a/ sound?"

This is far more rigorous than "each phoneme has its own renderer, therefore identity is guaranteed."

---

# 4. I Would Not Recommend Going Straight to N Fully Independent Renderers Either

There is a very practical problem here:

## Data fragmentation may be more severe than the current collapse

For example:

```text
/a/ renderer
/i/ renderer
/u/ renderer
/p/ renderer
/t/ renderer
/k/ renderer
/m/ renderer
/n/ renderer
...
```

Each one needs:

* its own training set
* its own holdout
* its own speaker coverage
* its own calibration
* its own failure analysis
* its own model checkpoint
* its own version management

This will quickly become:

> **an MLOps problem of N small models.**

And what you actually want to prove right now is **per-phoneme componentization**, not that "DSS can maintain dozens or hundreds of neural networks."

So I would turn it into a more flexible structure.

---

# 5. What I Recommend More: Shared Texture Backbone + Per-Phoneme Renderer Adapter

For example:

```text
                 phoneme component
                       │
          ┌────────────┴────────────┐
          │                         │
    geometry/control          renderer_id
          │                         │
          └────────────┬────────────┘
                       ▼
              shared texture backbone
                       │
             ┌─────────┼─────────┐
             ▼         ▼         ▼
           Head_A    Head_I    Head_U
             │         │         │
             ▼         ▼         ▼
           /a/       /i/       /u/
```

And one could go further:

```text
shared acoustic backbone
        │
        ├── phoneme-specific low-rank adapter A
        ├── phoneme-specific low-rank adapter I
        └── phoneme-specific low-rank adapter U
```

This simultaneously yields:

### Componentization

```text
/a/
 ├── geometry
 ├── acoustic signature
 ├── adapter_A
 └── calibration record
```

### Sharing

The low-level texture representation can be shared:

```text
speaker texture
spectral envelope refinement
phase/detail
micro-variation
```

### Replaceability

Swapping out:

```text
adapter_A
```

does not require retraining:

```text
adapter_I
adapter_U
shared backbone
```

This fits the "component" idea better than N fully independent renderers.

---

# 6. But There Is One Very Important Experiment: Do Not Argue About Architecture First

I suggest that you now run an **R2-P1 three-way A/B/C experiment**.

### R2-S: Shared

The existing:

```text
[a44, context]
      ↓
 shared R2
      ↓
 output
```

as the baseline.

### R2-H: Per-phoneme Head

```text
a44
 ↓
shared trunk
 ↓
phoneme-specific head
 ↓
output
```

### R2-I: Independent

```text
/a/ → R_A
/i/ → R_I
/u/ → R_U
```

all three with exactly the same data split, training budget, and loss.

Then measure only four things:

| Gate                               | Shared | Head | Independent |
| ---------------------------------- | -----: | ---: | ----------: |
| canonical vowel identity           |      ? |    ? |           ? |
| holdout L1                         |      ? |    ? |           ? |
| speaker generalization             |      ? |    ? |           ? |
| intervention/component replacement |      ? |    ? |           ? |

This single experiment is extremely valuable.

Because it can directly answer:

> **What we actually need is "phoneme-specific capacity," or a "fully independent model."**

---

# 7. One More Place I Disagree With the Original Scheme: Do Not Forbid the Renderer From Seeing Context

The original says:

> each renderer accepts only this phoneme's geometric/control input and does not see global context.

As a **stage-one diagnostic experiment**, I agree.

As the final continuous-speech architecture, I disagree.

Because this runs straight into the largest debt you have already identified yourself:

> **coarticulation.**

For example, the actual realization of /i/ can never always be:

```text
/i/ canonical geometry
```

it should be:

```text
previous phoneme
      ↓
   context
      ↓
/i/ target trajectory
      ↓
next phoneme
```

So a distinction should be drawn:

### Not allowed

```text
global context → secretly deciding phoneme identity
```

### Allowed

```text
context
   ↓
trajectory / articulation modulation
   ↓
renderer
```

That is:

> **Context may change realization, but must not redefine component identity.**

That is the clean interface.

---

# 8. I Would Put a Hard Constraint on the Interface

This is what I think this scheme really should register:

```text
Component Contract

phoneme identity
    ↓
canonical signature
    ↓
context-conditioned trajectory
    ↓
renderer
    ↓
audio
```

in which:

### Identity variables

must come from:

```text
phoneme component
```

### Context variables

may only affect:

```text
trajectory
prosody
coarticulation
texture
```

and must not allow:

```text
/a/ → /i/
```

such an identity substitution to occur.

Then in the future, whether the renderer is shared, head-based, or independent, all of them can be tested.

---

# 9. Most Important: Turn "Should the Renderer Be Repaired" Into an Experimental Question

We should no longer discuss:

> "Can a shared renderer theoretically be repaired?"

Theoretically of course there are many ways.

What actually needs an answer is:

> **For the component architecture, how small can the renderer capacity actually be?**

So I suggest establishing:

```text
R0 = shared renderer
R1 = shared + REC
R2 = shared trunk + phoneme heads
R3 = independent phoneme renderers
```

and then increasing structural isolation step by step.

If:

```text
R2 ≈ R3
```

then there is no need to maintain N models.

If:

```text
R3 >> R2
```

only then is there sufficient engineering reason to adopt independent renderers.

---

# 10. One Last Important Correction: Do Not State L1's "Conditional Median" Too Absolutely

The earlier theoretical analysis is directionally correct but slightly overstated:

> "L1's Bayes optimum is the conditional median, so collapse must exist in theory."

Strictly speaking it should be written as:

> **When a multimodal distribution exists under the target conditioning, and those modes produce mutually conflicting outputs within the representation space defined by L1, per-frame point-estimation tends to output the conditional median / median-like compromise, thereby producing perceptually collapsed outputs.**

Because a real neural renderer:

* has temporal context;
* is conditioned on more than a44;
* does not output independent scalars;
* has correlated mel bins;
* does not necessarily reach the Bayes optimum under optimization;
* is itself affected by dataset sampling in determining the empirical-risk optimum.

So "L1 must collapse" is too strong.

What your current data actually proves is a more valuable proposition:

> **The current R2's L1 training, under the existing conditioning, dataset, and architecture, produces a stable perceptual averaging-collapse.**

That proposition is already strong enough; there is no need to overstate the theory.

---

## My Final Judgment

I would split the entire scheme you proposed into three conclusions:

### ✅ Conclusion 1: Adopt the "Two-Layer / Componentization" Direction

I support this.

```text
phoneme identity
      ↓
explicit component
      ↓
renderer = realization/completion
```

It fits the current DSS direction much better than continuing to force the shared R2 to learn the identity of /a i u/ by itself.

### ⚠️ Conclusion 2: "One Independent Renderer per Phoneme" Should Not Be Frozen Yet

It is a **very worthwhile experimental architecture**, but not yet the final architecture.

Prioritize verifying:

```text
shared
   vs
shared trunk + per-phoneme head/adapter
   vs
fully independent
```

### ❌ Conclusion 3: "A Per-Phoneme Renderer Theoretically Guarantees Acoustic Identity" Does Not Hold

What it guarantees is:

> **routing-level separation**

and not:

> **acoustic-level correctness**

The latter must still be proven through:

```text
canonical target
+ physical-chain validation
+ per-component acoustic gate
+ human ABX
```

---

## So I Suggest the Next Official Architecture Be Written As

```text
DSS Per-Phoneme Component v0.1

Component =
    canonical identity
  + calibrated geometry
  + physical acoustic signature
  + renderer binding
  + component acceptance record

Renderer =
    realization/completion
    NOT phoneme identity authority

Context =
    may modify trajectory/style/prosody
    must NOT redefine component identity

Continuous speech =
    component composition
  + trajectory interpolation
  + coarticulation layer

Renderer variants:
    R0 shared
    R1 shared + REC
    R2 shared + phoneme adapter/head
    R3 independent renderer
```

**If it were up to me to decide what to do next, I would not directly train dozens of renderers.**

I would first do the **3-vowel pilot of `R2 = shared backbone + per-phoneme head/adapter`**. It is the step with the highest information value in this whole scheme: it can verify "does the renderer need componentization" without immediately bearing the maintenance cost of N models; and if R2 still shows obvious collapse, there will then be sufficient grounds to escalate to R3 independent renderers.

This is more stable than the original scheme jumping straight from the "two-layer structure" to "one full renderer per phoneme," and it better fits the **falsifiable, registrable, layer-by-layer freezing** DSS engineering route you have already established.

---

A phoneme component is a person's already-learned articulation or timbre; the phoneme component and the rendering can accept the training of a specific person's articulation from reference samples, and the phonemes of a particular language are very limited — for example Mandarin or Cantonese.

---

A:

Yes, this addition substantially changes my judgment on the "one renderer per phoneme" scheme.

What you are really envisioning is not:

> "training a separate neural network for each of /a/, /i/, /u/."

but rather closer to:

> **A phoneme component = an already-learned, reusable articulation unit of one person.**
> The component stores this person's core articulation knowledge for that phoneme; the Renderer is responsible for realizing that component into sound under specific context, speaking state, and reference-sample conditions.

If so, **"phoneme component + Renderer" as the basic production unit is reasonable**, and it is considerably stronger than my previous-round understanding of "a fully independent model per phoneme."

### I Would Redefine the Architecture Like This

```text
               a person's articulation knowledge
                        │
             ┌──────────┴──────────┐
             │                     │
       Phoneme Component       Voice / Style
             │                     │
      ┌──────┴──────┐              │
      │             │              │
 /a/ component  /i/ component ... │
      │             │              │
      └─────────────┼──────────────┘
                    ↓
             Phoneme Renderer
                    ↓
         continuous-speech trajectory
                    ↓
             Coarticulation
             Prosody / Timing
                    ↓
                  Audio
```

The most critical point here is:

**The Renderer no longer bears the deciding authority over "whether this sound is /a/."**

What it is responsible for is:

> "Given this person's /a/ component, under the current reference sample / context / pitch / intensity / speaking style, how should it be articulated?"

---

## 1. Given This, "The Number of Phonemes in a Language Is Limited" Is a Very Important Architectural Advantage

For example, in Mandarin, the set of **phonemes / articulation components that genuinely need independent modeling is finite**.

The same is true of Cantonese.

So here there is an essential difference from the ordinary "large model generates all sounds":

```text
Traditional Neural TTS:

text
 ↓
huge conditioning space
 ↓
the Renderer learns "what a sound is"
 ↓
Audio
```

What you are envisioning is:

```text
language
 ↓
finite Phoneme Registry
 ↓
personal Phoneme Components
 ↓
Renderer
 ↓
Audio
```

This actually turns the problem from:

> "letting the network discover all of this person's articulation units by itself from a large number of samples"

into:

> **"establishing this person's finite library of articulation components, then letting the Renderer learn to realize these components continuously."**

This matches very well the causal chain DSS has already verified.

---

# 2. And "Training This Person's Articulation From Reference Samples" Also Fits In Naturally

For example, one person's Mandarin component library:

```text
Speaker A

/a/
 ├─ geometry
 ├─ 6-D acoustic control
 ├─ canonical target
 ├─ renderer binding
 └─ calibration

/i/
 ├─ geometry
 ├─ 6-D acoustic control
 ├─ canonical target
 ├─ renderer binding
 └─ calibration

/u/
 ├─ geometry
 ├─ 6-D acoustic control
 ├─ canonical target
 ├─ renderer binding
 └─ calibration

...

```

Then give it a batch of this person's reference speech.

Not to make the network relearn:

> "What does Speaker A's voice sound like?"

but to make it learn:

> **"How Speaker A realizes /a/."**

> **"How Speaker A realizes /i/."**

> **"How Speaker A realizes /u/."**

Going further:

> "How these components transition in continuous speech."

This is far easier to control than having a single shared Renderer explain all of the following at once:

```text
/a/ + Speaker A
/i/ + Speaker A
/u/ + Speaker A
/a/ + Speaker B
/i/ + Speaker B
/u/ + Speaker B
...
```

---

# 3. This Also Explains Why Your ZW P0 Results Are So Important

You now already have one extremely critical experimental fact:

```text
physical layer:

a44
 │
 ├── /a/
 ├── /i/
 └── /u/
 │
 ↓
R1 FDTD
 │
 └── can preserve obvious acoustic differences
```

But at CoreArtic → R2:

```text
a44
 │
 ├── /a/
 ├── /i/
 └── /u/
 │
 ↓
R2 conditional L1
 │
 ↓
averaging
 │
 └── the three phonemes converge
```

So your architectural thought is actually saying:

> **Why should a shared Renderer be the one deciding phoneme identity?**

Since `/a/`, `/i/`, `/u/` are themselves **enumerable, finite, verifiable articulation components**, identity should be determined before entering the Renderer.

The Renderer's task should shrink to:

```text
/a/ component
      ↓
"articulate this /a/"
```

rather than:

```text
[a44 + context + speaker embedding]
      ↓
"guess what sound should be said here"
```

This is a very important architectural shift.

---

# 4. But I Still Recommend Not Writing "Component = an Independent Model" as Fixed

Here I would retain one caution from the previous round, but its meaning is now different.

Your **conceptual unit** can clearly be:

> **Phoneme Component + Renderer**

But in implementation the Renderer does not necessarily have to be:

```text
/a/ → independent full network A
/i/ → independent full network B
/u/ → independent full network C
...
```

More likely:

```text
                    Shared Renderer Backbone
                            │
              ┌─────────────┼─────────────┐
              ↓             ↓             ↓
           /a/ head       /i/ head       /u/ head
              │             │             │
              ↓             ↓             ↓
         /a/ Component  /i/ Component  /u/ Component
```

And even further:

```text
Shared acoustic renderer
        +
phoneme-specific adapter
        +
speaker-specific calibration
```

In this way your **architectural semantics are still "one set of phoneme components",** but in engineering terms you do not have to maintain dozens of complete neural networks.

---

# 5. What Is Really Worth Freezing Is Actually the "Component Boundary"

I would now suggest shifting the focus of the architecture definition from:

> one Renderer per phoneme

to:

> **one independently certifiable, replaceable, calibratable Phoneme Component per phoneme; the Renderer is that component's realizer.**

For example:

| Layer                      | Responsibility                                    |
| ---------------------- | -------------------------------------------- |
| Phoneme Registry       | which phonemes the language has          |
| Phoneme Component      | what this person's phoneme is          |
| Geometry / 6-D control | the physical core of the articulation   |
| Renderer               | realize the component into concrete acoustic texture |
| Speaker calibration    | adapt to this specific person's articulation       |
| Continuous composition | how phonemes transition continuously              |

This is very clear.

---

## 6. And This Architecture Naturally Supports "Gradually Learning One Person's Voice"

For example, if at first there are only:

```text
/a/
/i/
```

then the system can already form:

```text
Speaker X
 ├── /a/ component ✓
 └── /i/ component ✓
```

Later adding:

```text
/u/
/o/
/e/
...
```

then adding:

```text
/m/
/n/
/ŋ/
...
```

finally forming:

```text
Speaker X
 └── Language: Mandarin
       ├── vowels
       ├── nasals
       ├── stops
       ├── affricates
       ├── fricatives
       └── ...
```

This is very close to what you said:

> **"the articulation or timbre a person has already learned."**

It is even more concrete than the concept of "speaker embedding".

Speaker embedding is:

> "what this person is like overall."

Your Phoneme Component is:

> **"what this person actually is when articulating /a/."**

These two are not the same thing.

---

# 7. The Continuous-Speech Problem Therefore Becomes Easier to Define

The truly difficult part is no longer:

> "How does the Renderer know that this is /a/?"

but:

> **"When going from /a/ to /i/, how do two already-determined components transition continuously?"**

This is the third layer I think your direction really should add:

```text
Component Identity
       ↓
Phoneme Renderer
       ↓
Trajectory / Coarticulation Layer
       ↓
Audio
```

For example:

```text
/a/ component
      \
       \ transition trajectory
        \
         /i/ component
```

So the core debt of continuous-speech naturalness becomes:

**Not re-handing phoneme identity to the Neural Renderer to learn, but learning/modeling the component → component transition.**

This is actually quite consistent with DSS's current physics-first route.

---

## My Conclusion

After this clarification of yours, I would adjust the architectural judgment from last round's:

> "One independent Renderer per phoneme is too heavy; experiment first."

to:

> **"One independently certifiable articulation component per phoneme is a reasonable core architecture; one fully independent Renderer per phoneme is merely one of its implementation methods and should not be a hard architectural constraint."**

Especially this sentence is worth becoming a core principle of the subsequent ZW architecture:

> **The phoneme component is responsible for "who I am", the Renderer is responsible for "how I am articulated by this person", and the continuous-speech layer is responsible for "how I connect continuously to the next component".**

In this way, a limited phoneme set such as Mandarin or Cantonese is precisely an advantage of this architecture rather than a burden.

And the most worth verifying next is no longer "one Renderer or N Renderers", but rather: **can one Speaker's three Components /a/ /i/ /u/ each complete personalization from a small number of reference samples, while maintaining phoneme identity and continuous naturalness when strung together as /a-i-u/?** This will directly verify the most core assumption of your architecture.

---

Just as it is possible to fine-tune on top of an existing model, one can first let the phoneme realize the canonical pronunciation, and then treat the reference samples as the fine-tuning. Finally, combine with the score, MIDI, or F0 to complete the continuous-speech naturalness.

---

# Evaluation: `DSS_Phoneme_Componentization_and_Personalized_Continuous_Speech_Plan.md`

**Verdict:** Directionally correct and the right productization of the QA’s final architecture — **adopt as the Layer-A/B/C narrative**. As an executable program against current evidence it is **not ready without revision**: it under-states the renderer blocker, drops several QA hard contracts, collides with the already-running ZW checklist, and starts personalization before identity can survive the realization path.

---

## 1. What the plan gets right

Against the QA’s final judgment, the plan is largely faithful:

| QA conclusion | Plan status |
|:--|:--|
| Two/three-layer: identity out of the renderer | P1 + Layer A sole identity authority |
| Reference = adaptation, not relearn language | §4–5, P2 |
| Renderer = realization, not identity | §8, P3 |
| Naturalness = trajectory/coarticulation | §10–12, P4 |
| Don’t freeze N independent renderers | §9 recommends shared backbone + adapter first |
| Finite language registry is an advantage | §21 |
| Falsifiable stop conditions | §27 STOP-1…5 |

That is the correct completed form of per-phoneme componentization. The fine-tune ladder (L0–L4, ban default L4) and “component = certifiable unit, not necessarily one network” also match the QA’s strongest refinements.

---

## 2. Alignment with current progress — the critical gap

As of **2026-10-03** (C1 recipe record), the evidence stack is:

```text
Proven                          Blocked
─────────────────────────       ─────────────────────────────
Control plane (Intervention 4/4)  R2 identity through renderer (ZW-V1 FAIL)
Physics / geo-lib vowel identity  CoreArtic targets still flat
Registry v1 (101/101)             V1-VOWEL-INVENTORY (e/o merge)
13 words from zero samples        Perceptual naturalness < DDSP-SVC
D6/D7 geometry contract           Personalization (untested)
                                  Continuous naturalness (untested)
```

The plan’s §16 quietly assumes the block is already lifted:

> “Given already correctly differentiated /a/ /i/ /u/, can R2 realize them naturally?”

That precondition is **false today**. Even with matched geo-lib inputs, C0 still merges vowels at ZW-V1. The full C1 series is worse than a clean story:

- REC-K2 / C1(b): PARTIAL (geo-lib d1 only), holdout-L1 **abort**
- REC-K1+C1(b): fidelity recovered (2.599), **ZW-V1 still FAIL**
- C1(a): best fidelity (2.562), **zero contrast**
- REC-K8: no-op on point-mass outputs

So the plan cannot treat “identity is already differentiated into the renderer” as a given. It must register the current branch: **identity must be supplied as geometry/formant targets at the realization boundary, and the renderer must be gated so it cannot erase them** — or keep a parallel C1 track until that is true.

---

## 3. What the plan dropped from the QA

These QA corrections are either missing or only implicit:

1. **Routing identity ≠ acoustic identity**
   G1 requires F1/F2 + ABX (good), but the architecture text still sometimes reads as if component binding *guarantees* identity. State explicitly: routing only guarantees selection; acoustic correctness is always a gate.

2. **Hard context interface**
   QA: *“Context may change realization, but must not redefine component identity.”*
   Plan §8 feeds `local_context` into the renderer and §11 defines `C(a,b,…)` but never freezes that contract. Without it, coarticulation/personalization can re-collapse /a/→/i/ (exactly STOP-2’s failure mode).

3. **Output-side identity guards**
   QA wanted REC-K1 / REC-K3 so the neural residual cannot erase Layer A. The plan demotes the renderer but installs **no** formant-pull / physics-critic / continuous ZW-V1 guard. Personalization fine-tuning will re-open collapse without one.

4. **Canonical target source**
   §3.2 says “6-D must be sensitive to phoneme identity” and warns about CoreArtic means — but does not **mandate** the evidenced source (geo-lib / formant positions). That should be a hard lock, not a preference.

5. **Relationship to C1**
   QA originally said two-layer *substitutes* for C1. C1 then continued and is still open (C1(a) trigger met, not executed). The plan must declare: C1 de-scoped to texture-quality, or C1 kept as a parallel objective-repair arm — not leave both ambiguous.

---

## 4. Process / registry problems

**Name collision.** Phases `ZW-A…H` collide with:

- `docs/design/DSS_ZW_Per_Phoneme_Component_Technical_Plan_and_Execution_Checklist.md` (ZW-00…ZW-25, Z0–Z8) — already the executed P0 program
- Backend names R0/R1/R2 (C1 record already renamed recipes to `REC-*` for this reason)
- §17’s R0/R1/R2 renderer variants again collide with backends

This plan is **not registered** in README / artifact index (only self-referential). Until it is layered against the design checklist, two “ZW” programs will fork.

**Recommended layering:**

```text
Composition plane   = existing ZW checklist (registry, gestures, unseen-sequence)
Identity plane      = this plan’s Layer A (canonical + certified components)
Personalization     = this plan’s §4–5 (speaker adaptation)
Realization         = renderer variants + guards (REC-*)
Continuous plane    = this plan’s §10–13 (trajectory, coarticulation, MIDI)
```

---

## 5. Acceptance and evidence design

Gates are directionally right but too soft for DSS standards:

| Gate | Issue |
|:--|:--|
| G2 speaker adaptation | “Approach significantly” — no numeric bar, no holdout, no abort window |
| G3 cross-speaker | No separation metric |
| C2 F1/F2 continuous | “Continuous” undefined (jump limit? slope? listener?) |
| All | No independent instrument (A5 lesson) — training estimator ≠ acceptance estimator |
| All | No speaker-disjoint holdout-L1 style guard on adaptation |
| ABX | Mentioned, not locked as production-tier form (ZW-V1-style) |

Also missing: bind gates to frozen contracts (D6/D7 19→44, A12 α≤0.3, Zbio hash, Stage-2 seam). §3.1 “geometry from DSS physical model” is too loose.

---

## 6. Scope / prioritization vs. what should run next

The experiment matrix (3 vowels × 3 speakers × 3 architectures) is **too wide too early**. The QA’s highest-information step was narrower:

> 3-vowel pilot of **shared backbone + per-phoneme head/adapter**, same data/budget/loss, four metrics: identity · holdout L1 · speaker generalization · intervention.

And before that: **freeze Layer A targets** (geo-lib formants), because without differentiable targets no renderer arm can attribute collapse vs. input flatness.

Suggested order (replaces / reorders ZW-A…D):

1. **ZW-A′ Architecture freeze** — including the hard context contract + identity-guard requirement + target-source lock (geo-lib).
2. **ZW-B′ Canonical freeze** — certify /a i u/ (+ inventory e/o) on the **physics/formant** path; this is largely already evidenced (geo-lib, P2 E2, ABX 6/6) and should be packaged, not rebuilt.
3. **ZW-D′ Renderer pilot (narrow)** — R0 shared / R1 shared+adapter / R2 head — **canonical targets as inputs**, ZW-V1 + inventory + holdout + intervention.
4. **Only then ZW-C personalization** on the winning realization, with identity-guard (formant pull or physics critic) mandatory during fine-tune.
5. **ZW-E continuous** — bootstrap from D-A9’s 13-word evidence rather than from empty /a-i/ chains.

Singing/MIDI (ZW-G) and language expansion (ZW-H) are correctly late. But §6’s phoneme-aligned reference corpus is aspirational: DSS’s competitive claim is **low/no word-level samples** (D-A9). The plan should keep dual bars: (a) few-shot personalization as product goal, (b) zero-word composition as the architecture proof — and not let (a) become “need 1000 clips like DDSP-SVC.”

---

## 7. Missing cost / risk registration

Not in the plan but required by project norms:

- **Per-voice cost (D-A10)** — adaptation is priced; default is population / shared until a speaker gate passes.
- **Coarticulation debt** is named (good) but not sized (diphone inflation vs. geometric interpolation). Prefer control-plane interpolation first (QA already recommended this).
- **Data sufficiency audit** per phoneme before any per-phoneme adapter.
- **MLOps of N components** — schema §7 is good; add version/rollback and the “replace one component must not touch others” machine gate (G4 is the right idea; needs an executable form).

---

## 8. Concrete revision list (priority)

1. **Register the plan** in README + artifact index; rename phases to avoid ZW-* / R0–R2 collisions (e.g. `PC-A…` or `ZW-PER-*`); state relation to `docs/design/DSS_ZW_Per_Phoneme_Component_Technical_Plan_and_Execution_Checklist.md` (composition vs personalization planes).
2. **Add a “Current evidence” section** (2026-10-03): what is PASS/HOLD/FAIL, including C1 series PARTIAL/abort picture and the geo-lib vs CoreArtic target split.
3. **Hard-lock canonical target source** = geo-lib / formant positions; CoreArtic means forbidden as identity targets.
4. **Freeze the context contract**: context may modulate trajectory/texture/F0/duration; must not redefine phoneme identity.
5. **Mandate an output identity guard** (REC-K2-style formant pull or REC-K3 physics critic) on any adaptation/fine-tune path.
6. **Clarify C1 disposition** — de-scope or parallel texture track; do not leave both open.
7. **Tighten gates** — numeric G2/G3/C2 bars, speaker-disjoint holdout, abort window, independent instrument, production ABX form.
8. **Reorder execution** — freeze A → certify B on physics path → narrow renderer pilot → personalization with guards → continuous bootstrap from D-A9 words.
9. **Bind to frozen contracts** (D6/D7, A12, Zbio, Stage-2 seam) in the data contract §7.
10. **Dual data bars** — few-shot personalization *and* zero-word composition; don’t make the plan’s success depend on large per-speaker corpora.

---

## Bottom line

| Dimension | Score |
|:--|:--|
| Architectural direction (vs QA final) | **Strong adopt** |
| Product narrative (personal components + continuous + MIDI) | **Adopt** |
| Fidelity to current evidence | **Weak — over-assumes identity realization** |
| Executable checklist quality | **Needs revision** (ordering, gates, naming, C1 relation) |
| Completeness of QA hard contracts | **Partial** (context rule, identity guards, target-source lock missing) |

**Recommendation:** Adopt the four principles (P1–P4) and the three-layer architecture as the **canonical product architecture**. Do **not** execute ZW-A…H as written. First write the revision pack above into the plan (or a short amendment record), then start at **architecture freeze + canonical certification + narrow renderer pilot** — the same “highest information value first” discipline the QA already applied to the one-renderer-per-phoneme overreach.

I can draft that amendment record or a revised execution checklist next if you want.

---
I believe this third-party opinion is **correct in its overall judgment, and more valuable than merely saying "the architectural direction is right."** It has grasped the mistake this adventurous project is most prone to making: **mistaking "the architectural vision holds" for "the current execution conditions are already in place."**

But I will not adopt it as-is. My judgment is:

> **Architectural judgment: basically adopted.**
>
> **Execution order: strongly adopted.**
>
> **Judgment on the current ZW/C1 state: basically adopted, but the actual records need to be checked.**
>
> **Some gate and naming recommendations: adopted.**
>
> **The logic of "freeze Canonical first, then run the renderer pilot": especially important.**
>
> **But it is still slightly too conservative about the value of "Personalized Component" itself; that should be treated as a long-term architectural goal, rather than being completely held hostage by the current R2 failure.**

There is also one small issue: it is written as **2026-10-03**, whereas the current system date is **2026-10-02**. If the C1 recipe record does indeed come from October 3, then this is a timeline error; if it is only a pre-labeled document date, it should be corrected. This does not affect the technical judgment, but it does affect the rigor of DSS's evidence chain.

---

# I. The One Point I Agree With Most: Completely Separating "Architecturally Correct" From "Executable Right Now"

This is the single most valuable thing about the whole opinion.

It actually splits two questions apart:

### A. The architectural question

```text
Phoneme Component
       ↓
Speaker Adaptation
       ↓
Renderer
       ↓
Continuous Trajectory
       ↓
Audio
```

This direction holds.

### B. The current experimental question

In reality right now it is still:

```text
Canonical / Geo-lib
       ↓
     Renderer
       ↓
   identity collapse
       ↓
    ZW-V1 FAIL
```

So one cannot, because the architecture already stipulates:

> "The Renderer is not responsible for identity"

assume that the real renderer is already not destroying identity.

This is a very critical distinction.

The third-party opinion points out:

> "The plan's §16 quietly assumes the block is already lifted"

I consider this **an entirely correct criticism**.

What you actually have right now is:

> **Identity can hold on the physical/geometry path.**

and not:

> **Identity can already pass stably through neural realization.**

These two conclusions are very far apart.

---

# II. It Caught the Biggest Hidden Risk of Your New Architecture: Component ≠ identity guarantee

I think this one should go directly into the general architectural principles.

The third party says:

> Routing identity ≠ acoustic identity

Completely correct.

For example:

```text
/a/
 ↓
Component_A
 ↓
Renderer_A
```

can only prove:

> it was routed to A.

It cannot prove:

> the output really is still /a/.

Even:

```text
/a/ → Renderer_A → /i/
```

is entirely possible technically.

Therefore DSS's future Component Contract should explicitly distinguish:

### Identity selection

```text
phoneme_id = /a/
```

from:

### Identity realization

```text
F1/F2/signature/ABX → /a/
```

The former is **identity at the software level**.

The latter is **acoustic identity**.

So I would strengthen G1 in the original plan into:

```text
G1-A Routing Identity
    component_id == requested phoneme

G1-B Acoustic Identity
    output acoustic signature == requested phoneme

G1-C Perceptual Identity
    production-tier ABX PASS
```

Then this kind of logic hole will no longer appear:

> "The /a/ component is already bound, so /a/ already holds."

---

# III. It Points Out That the "Context Contract" Is Missing — This Is a Very Serious Problem

I strongly agree with this point too.

Your new architecture will inevitably have:

```text
/a/
 ↓
context = /i/
 ↓
coarticulation
```

and the question arises:

**How much can context change?**

Without a hard contract, it will very easily turn back into:

```text
Component Identity
       ↓
Context
       ↓
Neural Renderer
       ↓
"overall judgment"
       ↓
/a/ → /i/ 
```

in which case all the Component Identity you worked so hard to establish has been taken away from you by the model again.

So I suggest the final architecture stipulate directly:

> **Context is allowed to modify realization trajectory, but not phoneme identity.**

Broken out concretely:

### Context is allowed to change

* F0 trajectory
* duration
* energy
* formant trajectory
* articulation trajectory
* transition timing
* micro-timbre
* coarticulation

### Context is not allowed to change

* phoneme ID
* canonical identity class
* fundamental acoustic identity
* phoneme-specific articulation constraints

This is in fact the **authority model** that determines whether the whole architecture can hold up over the long term.

---

# IV. My View on "An Output Identity Guard Must Be Added": Agree, but the Wording Needs Slight Rewriting

The third party proposes:

> REC-K2-style formant pull or REC-K3 physics critic

The direction is right, but I do not recommend fixing one particular guard as the sole solution right now.

Because what genuinely needs to be frozen right now is:

> **An output-side identity guard must exist.**

and not:

> **Formant pull must be used.**

One can first define:

```text
Identity Guard Interface
```

with candidate implementations:

```text
G1 = formant-distance guard
G2 = physics-critic
G3 = physical acoustic signature
G4 = hybrid guard
```

and the acceptance criterion is:

```text
Renderer adaptation
      ↓
identity guard
      ↓
if identity degradation > threshold
      ↓
ABORT
```

This is more reasonable than hard-wiring REC-K2 or REC-K3 themselves.

Because you are defining an architectural interface right now, and one should not prematurely elevate an experimental recipe into permanent architecture.

---

# V. On "Canonical Target Source = geo-lib": I Think the Third Party Is Right, and It Should Be Stronger Still

This is the single item that most needs to be frozen right now.

Because you already have a very clear experimental lesson:

```text
CoreArtic conditional mean
        ↓
a44 targets flatten
        ↓
physical consequences flatten
        ↓
renderer cannot recover identity
```

So if you now again permit:

```text
CoreArtic predicted target
```

as the canonical source of phoneme identity, a very serious problem arises:

> **You are putting a target source already known to be problematic back into the identity authority position of the architecture.**

Therefore it should be made explicit:

### Canonical identity source

Priority:

```text
Geo-lib
+
validated formant positions
+
physical solver
```

rather than:

```text
CoreArtic learned conditional mean
```

CoreArtic can of course re-enter later.

But it should be:

> **target estimator / adaptation estimator**

and not:

> **identity authority**

These two roles must be thoroughly separated.

---

# VI. The Third Party's Handling Recommendation for C1: I Basically Agree, but the Wording Should Be More Precise

It says:

> C1 de-scoped to texture-quality, or parallel texture track.

I suggest adopting the following in the end:

> **Do not delete C1, but demote it to a realization-quality research arm.**

Do not simply "terminate C1."

Because C1 in fact still has scientific value:

```text
correct canonical identity
        ↓
renderer
        ↓
can neural realization preserve it?
```

This is a very core question.

It is just that it is no longer responsible for:

> "recovering phoneme identity."

and should instead be responsible for:

> **"Given that identity is already correctly supplied, can the renderer improve texture/fidelity/naturalness?"**

So C1's positioning should become:

```text
C1 = Realization Quality Track
```

rather than:

```text
C1 = Identity Recovery Track
```

This makes the logic of the whole project much cleaner.

---

# VII. The Third Party's Proposed Execution Order Is the Most Valuable Part of This Opinion

It proposes:

```text
A' Architecture freeze
        ↓
B' Canonical freeze
        ↓
D' Narrow renderer pilot
        ↓
C Personalization
        ↓
E Continuous
```

I basically agree.

Especially:

> **Do not start with 3 vowels × 3 speakers × 3 architectures.**

This criticism is important.

Because the biggest unknown right now is not:

> "Which renderer architecture is best?"

but rather:

> **"Can a correct identity input pass through the renderer without being erased?"**

Therefore information gain should be maximized, not experiment scale.

---

# VIII. I Would Further Compress It Into a Very Small Experiment

In fact stage one may not even need:

```text
3 vowels × 3 speakers × 3 renderers
```

One could first do:

```text
/a/ /i/ /u/
      ×
canonical speaker
      ×
3 renderer variants
```

in which:

```text
R0 = shared backbone
R1 = shared + phoneme adapter
R2 = shared + phoneme head
```

keeping everything identical:

```text
same data
same budget
same loss
same canonical targets
same evaluation
```

and then look at only four questions:

### M1 Identity

```text
F1/F2
+
spectral signature
+
ABX
```

### M2 Holdout

```text
speaker-disjoint / frame-disjoint
```

### M3 Generalization

```text
identity survives unseen realization conditions
```

### M4 Intervention

```text
replace /a/
→ /i/, /u/ unchanged
```

Only if all four hold is it worth proceeding to personalization.

---

# IX. But I Have One Important Addition to the Third-Party Opinion: Do Not Let "the Current R2 Failure" Disprove Componentization

This is where I differ slightly from this opinion.

It strongly emphasizes:

> The current renderer still cannot carry identity.

That is a fact.

But one cannot therefore infer:

> So the Component Architecture is not yet supported.

Quite the opposite.

The current evidence in fact already supports a smaller but very important proposition:

```text
Physics / Geometry
        ↓
phoneme identity
        ↓
verifiable
```

while at the same time:

```text
Neural Renderer
        ↓
identity collapse
```

which is precisely what constitutes the motivation for the Component Architecture.

That is to say:

> **Identity should be taken out of the renderer.**

and not:

> "The renderer is failing now, therefore componentization also fails."

---

# X. This Third-Party Opinion Has Actually Redefined Your Adventure More Accurately

You previously said:

> "This is a very interesting adventure."

Now I think this adventure can be formally defined as:

> **DSS is not trying first to prove that "a neural network can generate natural speech," but rather to prove that "one person's finite linguistic articulation knowledge can be decomposed into phoneme components that are certifiable, adaptable, replaceable, and continuously composable."**

And then the whole verification chain becomes very clean:

```text
                ┌──────────────┐
                │ Language     │
                │ Phoneme      │
                │ Registry     │
                └──────┬───────┘
                       ↓
                ┌──────────────┐
                │ Canonical    │
                │ Component    │
                └──────┬───────┘
                       ↓
                Physics Identity
                       ↓
                 Speaker Δ
                       ↓
                ┌──────────────┐
                │ Personal     │
                │ Component    │
                └──────┬───────┘
                       ↓
                 Renderer
                       ↓
              Identity Guard
                       ↓
            Continuous Trajectory
                       ↓
                    Audio
```

And each layer can be asked one very clear question:

| Layer | Core question |
| --------------- | ------------- |
| Registry | what finite phonemes does this language have? |
| Canonical | what exactly is this phoneme? |
| Physics | can it be objectively verified? |
| Personalization | how does this person articulate it? |
| Renderer | can it realize it naturally? |
| Identity Guard | was it lost somewhere in the realization? |
| Trajectory | how does it connect naturally to the next phoneme? |

This is far clearer than "keep training a bigger R2."

---

# XI. My Final Revision to the Third-Party Opinion

What it gives is:

> Adopt architecture, don't execute plan as written.

I think this should be made further explicit as:

## **ADOPT — WITH ARCHITECTURE FREEZE / EXECUTION RESET**

Not an overthrow.

But rather:

### Retained

* P1 Identity = Component
* P2 Reference = Adaptation
* P3 Renderer = Realization
* P4 Naturalness = Trajectory
* finite phoneme registry
* component versioning
* speaker-specific components
* shared renderer + adapters
* continuous speech/singing later

### Redefined

* C1 → realization-quality track
* CoreArtic → non-authoritative estimator
* context → trajectory modifier only
* renderer → mandatory identity guard
* G1 → routing + acoustic + perceptual three-layer gate

### Deferred

* large-scale personalization
* massive phoneme expansion
* 3×3×3 renderer matrix
* full independent renderer per phoneme
* MIDI/singing expansion
* large-scale corpus training

### Do Immediately

```text
Architecture Freeze
       ↓
Canonical /a i u/ Freeze
       ↓
Geo-lib target lock
       ↓
Narrow Renderer Pilot
       ↓
Identity Guard
       ↓
Production-tier ZW-V1
       ↓
Speaker Adaptation
       ↓
Continuous Composition
```

---

## Final Assessment

If I were to give this third-party opinion a technical verdict, I would write it as:

> **It is not negating your new architecture; it is turning "an interesting architectural adventure" back into a falsifiable engineering experiment.**

The most worth adopting from it is not its various naming suggestions, but these three principles:

**First, Component being selected ≠ Component having been realized correctly.**

**Second, the Renderer may realize identity, but has no authority to define identity.**

**Third, before identity can pass stably through the realization path, one should not rush to scale up personalization and continuous speech.**

Once these three are frozen, the logic of your project becomes very clean:

> **First prove that "a phoneme can become a genuinely independent knowledge/articulation component," then prove that "a person can possess a personal version of that component," and only then prove that "these personal components can compose natural continuous speech."**

This is harder than going straight for "full personalized TTS," but precisely for that reason, **once this closed loop holds, it proves a system architecture, not just a model recipe.**