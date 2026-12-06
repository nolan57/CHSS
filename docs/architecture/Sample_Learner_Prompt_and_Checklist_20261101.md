# Sample Learner Introduction: Combined AI Prompt & Architecture Alignment Checklist

> This document merges two deliverables into a single reusable asset: **Part A** — the AI Collaboration Prompt that *issues the task*, and **Part B** — the Architecture Alignment & Deduplication Checklist that *gates and audits* every output. Use Part A to instruct the AI, and Part B to verify each version it produces. Any red (failed) item blocks the design from advancing.

---

## PART A — AI Collaboration Prompt: Introducing the Sample Learner

### Role
You are a senior architect expert in **Physical Speech Synthesis** and **Differentiable Digital Signal Processing (DDSP)**. Your core task is to help me introduce a **Sample Learner** into the existing physical architecture to achieve automated parameter fitting via **Analysis-by-Synthesis (AbsS)**.

### Background
We own a **physically interpretable** speech rendering architecture (based on the LF-RD glottal source model). The current pain points are:
1. **OFF render**: insufficient energy, perceptually muffled (elevated H1-H2).
2. **ON render**: forced gain introduces transient artifacts and spectral discontinuities.
3. **REAL sample**: provides the perfect physical reference.

We need the Sample Learner to iteratively and automatically optimize physical parameters (e.g., Rd, OQ, RMS) so the synthesized audio approaches REAL — while **never** degenerating into a black-box cloning model (such as DDSP-SVC).

### Execution Instructions
Think, audit, and execute in the following order:

#### Step 1 — Architecture Deduplication Audit (mandatory first step)
1. **Scan the existing code/architecture** for any pre-existing "closed-loop optimization", "parameter fitting", or "inverse-filter analysis" modules.
2. **Report the audit result**:
   - If present: identify its location, analyze its shortcomings, and explain how the new Sample Learner will reuse or upgrade it.
   - If absent: explicitly state "no such module exists in the architecture; confirmed as a new component," then continue.

#### Step 2 — Philosophy & Boundary Alignment ("Physical Architecture Constitution")
When designing the Sample Learner, strictly obey:
1. **Parameter semanticity**: the learner must optimize only **human-interpretable physical quantities** (e.g., the LF model's `Rd`, open quotient `Oq`, spectral tilt). Optimizing meaningless latent vectors is strictly forbidden.
2. **Constraint-layer freezing**: **F0 (fundamental frequency), Duration, and Tone** are absolute constraints. The learner must **never** update them via gradients; it may optimize only Source-layer and Envelope characteristics.
3. **Differentiability requirement**: use **DDSP** to re-implement the LF operator so the physical formulas remain differentiable — do not fit through a black-box neural network.

#### Step 3 — External Literature Audit
Search and compare the latest research to ensure the design stays on the scientific frontier:
1. **Differentiable Glottal Flow Models**: confirm the differentiable implementation of the LF model.
2. **Analysis-by-Synthesis (AbsS) in Speech**: compare against classical AbsS and confirm the advantage of gradient-based optimization.
3. **Perceptual Loss for Physical Synthesis**: find the best loss combination for physical synthesis (e.g., multi-scale STFT loss + H1-H2 loss); do not copy DDSP-SVC's cloning loss.

#### Step 4 — Design & Implementation
Based on the audits above, output a concrete implementation plan:
1. **Initialization strategy**: define how to extract physical priors from the REAL sample (e.g., coarse Rd via inverse filtering) as the learner's starting point to avoid local minima.
2. **Loss function design**: design a multi-dimensional loss (spectral, time-domain envelope, physical-parameter constraint), explicitly including a **smoothness penalty** to prevent recurrence of the ON-render "discontinuity".
3. **Code / pseudocode**: provide the core PyTorch/JAX implementation logic showing how to build the differentiable LF operator and the optimization loop.

### Output Requirements
- First output the results of **Step 1 (deduplication audit)** and **Step 3 (literature audit)**.
- Only after confirmation, output the concrete architecture design.
- Keep the tone professional and rigorous; highlight any risk point that could drift from physical interpretability.

---

## PART B — Architecture Alignment & Deduplication Checklist (Sample Learner Edition)

This is a **gating checklist**: the AI must self-check every item for each version it outputs. Any single red (failed) item blocks progress and forces a rework. Each item follows the pattern: **Check item + Pass criteria + Remediation action**.

### A. Architecture Deduplication Audit (execute first; design forbidden until complete)

| # | Check Item | Pass Criteria | Remediation if Failed |
|---|---|---|---|
| A1 | Have all "loop/optimization/fitting" modules in the codebase been located? | List candidate modules (path + one-line responsibility) | No scan = process violation; redo |
| A2 | Do existing inverse-filter / glottal-estimation / parameter-fitting modules exist? | Give a clear yes/no with location | If yes, assess reuse; no reinventing |
| A3 | Do existing loss / error-metric frameworks exist? | Indicate location; state whether the new loss is "extension" or "new build" | Prefer extension; avoid parallel loss stacks |
| A4 | Do existing differentiable operators (DDSP primitives) exist? | Indicate location; state whether the LF operator is refactored or rewritten | Prefer refactoring existing operators |
| A5 | Is the boundary between new and existing modules clear and non-overlapping? | Provide a one-line boundary statement | If overlapping, make a merge/refactor decision first |

> Closing rule: once Section A is done, explicitly state "this is a new component" **or** "this is an upgrade of module XX" — pick one; no ambiguity.

### B. Architecture Philosophy Alignment ("Physical Interpretability Constitution" red lines)

| # | Check Item | Pass Criteria | Violation Verdict |
|---|---|---|---|
| B1 | Are the optimized objects semantically clear physical quantities? | Only Rd, OQ, Sq, Ee, RMS gain, envelope params | Any latent/embedding/hidden weight = severe violation |
| B2 | Is F0 frozen as a constant (detached)? | F0 receives no gradient in the compute graph | F0 entering optimizable params = severe violation |
| B3 | Are Duration / syllable boundaries frozen? | Duration and boundaries excluded from backprop | Duration optimizable = severe violation |
| B4 | Are Tone constraints frozen? | Tone contour is a fixed input | Tone altered by gradients = severe violation |
| B5 | Is the source layer still driven by the LF-RD physical model? | Excitation formula traceable to the LF model | Black-box vocoder / diffusion replacing the source = severe violation |
| B6 | Is the OFF/ON/REAL three-state physical diagnostic path retained? | Learner output still returns to three-state comparison | Removing three-state diagnostics = process violation |

### C. Initialization & Convergence Strategy Alignment

| # | Check Item | Pass Criteria |
|---|---|---|
| C1 | Is a physical-prior initialization (inverse filter / H1-H2 coarse estimate) used rather than random init? | Clear prior source, preventing non-physical solutions |
| C2 | Are legal bounds set on physical parameters (e.g., Rd in [0.8, 2.0])? | Optimizer constrained within the physically reasonable range |
| C3 | Do coupled parameters (OQ/Sq/Ee) stay within the LF legal domain? | Parameter coupling explicitly constrained |
| C4 | Is an optimizer suited to low-dimensional non-convex physical parameters chosen (e.g., L-BFGS)? | No blind use of standard Adam |

### D. Loss Design Alignment (close to REAL without degenerating into cloning)

| # | Check Item | Pass Criteria |
|---|---|---|
| D1 | Is a multi-scale STFT / spectral-tilt loss included? | Covers global spectral tilt, fixes "muffled" |
| D2 | Is an H1-H2 / H2-H4 source-layer constraint included? | Directly locks phonation state, approaching the REAL baseline |
| D3 | Is a time-domain envelope L1/L2 + smoothness (1st/2nd derivative) penalty included? | Actively suppresses ON-style discontinuity and glitches |
| D4 | Are timbre-cloning targets (black-box speaker-similarity metrics) wrongly introduced? | Allowed only as auxiliary perceptual reference, never a primary target |
| D5 | Is each loss term traceable to a specific physical defect? | Each loss corresponds to an interpretable diagnostic issue |

### E. External Literature Audit Alignment

| # | Check Item | Pass Criteria |
|---|---|---|
| E1 | Compared against "differentiable glottal-flow / LF model" research? | Confirms mathematical feasibility of differentiation |
| E2 | Compared against "Analysis-by-Synthesis / source-filter joint optimization"? | Confirms the "init-then-iterate" flow is sound |
| E3 | Compared against "perceptual loss for physical synthesis" designs? | Loss selection is evidence-based, not copied from DDSP-SVC |
| E4 | Is the difference from the DDSP-SVC route documented in writing? | Clearly demarcates "physical fitting vs. timbre cloning" |

### F. Delivery Acceptance Gate (prevents "metric-matching but perceptually poor")

| # | Check Item | Pass Criteria |
|---|---|---|
| F1 | Do converged parameters stay within legal physical bounds? | No non-physical extreme values |
| F2 | Does the fitted version pass A/B listening test (>= human-tuned baseline)? | Perceptual quality not worse than the manual version |
| F3 | Is the ON-style transient discontinuity reproduced or eliminated? | No new glitches in the time domain |
| F4 | Are interpretable parameters still exportable (as config / sliders)? | Real-time controllability is preserved |
| F5 | Are any non-physical artifacts retained just to lower the loss? | Any artifact = overfitting verdict; rework |

---

## Usage Rules (meta-instructions for the executing AI)

1. **Order is fixed**: Section A (deduplication) must finish before Section B design; until A+B pass, no code may be written.
2. **Every item requires evidence**: when ticking a box, attach "path / parameter name / literature entry / numeric value"; never write only "confirmed".
3. **Severe violations are one-strike rejections**: if any of B1, B2, B3, B4, B5 is crossed, the design is rejected outright regardless of other items.
4. **Final-round forced closing**: before delivery, provide a complete "pass/fail + evidence" list item by item; missing items count as incomplete.

---

## Relationship Between Part A and Part B

Part A and Part B are complementary: **Part A issues the task**, while **Part B performs item-by-item acceptance and interception**. Together they ensure the Sample Learner acts as the architecture's **automatic physical-parameter fitting tool**, never drifting into the DDSP-SVC black-box cloning route.
