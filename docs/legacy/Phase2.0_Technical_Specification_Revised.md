# Phase 2.0 Technical Specification (Revised)

> **Version**: v2.0-RC1 (Revised)
>
> **Status**: Phase 1.5 acceptance passed (PASSED) → Phase 2.0 ready (READY)
>
> **Core objective**: integrate differentiable vocal-tract dynamics and a perceptual enhancement layer, restore perceptual quality (MOSNet), while preserving the verified control stability of the 5D system.
>
> **DSS core philosophy**: does not pursue "sounding the best" but rather "provably learning the control mapping." All approaches must start by surpassing existing academic and industrial techniques, challenging the limits of differentiable acoustic modeling.

---

## Table of Contents

1. [DSS Philosophy & Compatibility Pre-Flight Checklist](#1-dss-philosophy--compatibility-pre-flight-checklist)
2. [Core 5D Protection Gates](#2-core-5d-protection-gates)
3. [Pre-Flight Checks](#3-pre-flight-checks)
4. [Differentiable Vocal Tract Module: Beyond the Limits of Static Filters](#4-differentiable-vocal-tract-module-beyond-the-limits-of-static-filters)
5. [Perceptual Enhancement Layer: Breaking the Perceptual Ceiling of Pure-DSP Timbre](#5-perceptual-enhancement-layer-breaking-the-perceptual-ceiling-of-pure-dsp-timbre)
6. [Airflow Gain-Compression Resolution](#6-airflow-gain-compression-resolution)
7. [Core Implementation Tasks](#7-core-implementation-tasks)
8. [Ablation Experiment Matrix & Training Configuration](#8-ablation-experiment-matrix--training-configuration)
9. [Phase Transitions & Acceptance Gates](#9-phase-transitions--acceptance-gates)
10. [Mandatory Methodological Specifications](#10-mandatory-methodological-specifications)
11. [Timeline & Milestones](#11-timeline--milestones)
12. [Risk Mitigation & Future Planning](#12-risk-mitigation--future-planning)
13. [Infeasibility-Record Template](#13-infeasibility-record-template)

---

## 1. DSS Philosophy & Compatibility Pre-Flight Checklist

Before starting any Phase 2.0 task, all architectural designs and problem-solving must pass the following checks:

- [ ] **Determinism guarantee**: does this approach remain end-to-end differentiable and fully deterministic?
- [ ] **Debuggability**: does this approach allow module-by-module gradient-flow checks (Gradient Flow Check)?
- [ ] **Pathway ownership**: does it strictly comply with Axiom A6 (Single-Pathway Ownership), ensuring new dimensions have architecture-level independent pathways?
- [ ] **Failure localizability**: can this approach's failure modes be precisely located, quantified, and recorded?

---

## 2. Core 5D Protection Gates

Any change in Phase 2.0 **must never** cause a regression in the existing 5D control accuracy. This is the highest-priority hard constraint.

| Control dimension | Baseline metric | Guardline (minimum allowed) | Consequence if triggered |
|:---------|:---------|:---------------------|:---------|
| F0 control | partial correlation \|r\| ≥ 0.995 | ≥ 0.95 | Experiment immediately halted, roll back to the last stable checkpoint |
| Tension control | Envelope Centroid partial correlation ≥ 0.837 | ≥ 0.80 | same as above |
| Larynx control | Envelope Slope partial correlation ≥ 0.909 | ≥ 0.85 | same as above |
| Omega control | gain ≥ 1.00 | ≥ 0.95 | same as above |
| Attack control | gain ≥ 1.00 | ≥ 0.95 | same as above |

**Trigger mechanism**: in any ablation experiment or main training, if any of the above metrics touches its guardline, the experiment must be **immediately halted**, the degradation cause recorded, and rolled back to the last stable checkpoint.

---

## 3. Pre-Flight Checks

Before starting Phase 2.0 main training, the following tasks need to be completed or started in parallel:

### 3.1 Airflow Root-Cause Analysis (highest priority)

- **Goal**: before starting any Airflow optimization, first analyze the historical gradient norms of the airflow head.
- **Action**: confirm whether the low 0.58 gain in Phase 1.5 is due to "gradient conflict" or "the physical mapping path itself being weak".
- **Decision branch**:
  - If gradient conflict → may try incremental optimization schemes such as PCGrad.
  - If weak physical mapping → stop trying complex-optimizer schemes; defer Airflow optimization to Phase 2.1.

### 3.2 Tension-Control Human-Ear ABX Sign-Off

- **Goal**: formally verify the `listen_test/` test set.
- **Action**: conduct informal human listening to confirm that the 38dB log-spectral distance (LSD) translates into differences a human listener can clearly perceive.
- **Success criterion**: listeners can reliably distinguish adjacent steps in the tension scan, confirming the objective proxy metric is valid.

### 3.3 Envelope-Slope Sample Expansion

- **Goal**: raise the statistical confidence of the larynx-control metric.
- **Action**: expand the low-breath-subset evaluation sample size from n=8 to n≥30.
- **Method**: use deterministic noise in the validation set and oversample the low-breath region, ensuring the 0.909 partial correlation coefficient is robust.

---

## 4. Differentiable Vocal Tract Module: Beyond the Limits of Static Filters

**Design philosophy**: starting from low-dimensional subspace fitting, pursue differentiable dynamic evolution under physical constraints, refusing to blindly increase parameter scale. Traditional VITS treats the vocal tract as a static latent space, while traditional DSP uses fixed LPC filters. Our goal is to achieve **fully differentiable, non-stationary, physically constrained vocal-tract dynamic evolution**.

### Candidate-Approach Matrix

| Approach | Core idea | Limit challenge | DSS compatibility assessment | Est. CPU time |
|:-----|:---------|:---------|:---------------|:-------------|
| **A: Time-varying LPC** | A neural network predicts per-frame reflection coefficients kᵢ; a differentiable Levinson-Durbin recursion implements all-pole filtering. | Ensure predicted coefficients strictly satisfy \|kᵢ\| < 1 to guarantee absolute stability; resolve high-frequency phase distortion. | **High**. Consistent with the existing Biquad framework, mature mathematical derivation, manageable compute cost. | 48h |
| **B: State-Space Model (SSM)** | Model the vocal tract as continuous-time state-space equations ẋ = Ax + Bu, discretized via bilinear transform into a differentiable RNN layer. | Implement direct gradient backpropagation through arbitrary-order poles/zeros; prevent a 16–32 dimensional state space from overfitting on small samples. | **Medium**. Elegant from a control-theory viewpoint, but state dimension may introduce over-parameterization risk, requiring strict regularization. | 72h |
| **C: Waveguide Mesh (exploratory branch)** | Discretize the vocal tract into a 1D/2D delay-line network controlled by neural network scattering coefficients. | Accurately simulate traveling-wave propagation and energy dissipation in a lightweight compute graph; resolve the numerical stability of scattering coefficients. | **Very low**. Training time may exceed 300h on CPU, and ties weakly to the A5 envelope-observation theory. Only a theoretical exploration. | >300h |

### Approach A Detailed Configuration

| Parameter | Setting |
|:-----|:-----|
| Reflection-coefficient order | 12–16 |
| Prediction network | 2-layer MLP (hidden 128) |
| Stability constraint | softplus + bounded SVD to ensure \|kᵢ\| < 1 |
| Differentiable solver | Levinson-Durbin recursion (fully differentiable) |
| Training steps | 3000 |
| Learning rate | 1e-3 (AdamW) |

### Approach B Detailed Configuration

| Parameter | Setting |
|:-----|:-----|
| State dimension | 16–32 |
| Discretization method | Bilinear Transform |
| Stability guarantee | exponential mapping ensures poles inside the unit circle |
| Regularization | L2 weight decay + state sparsity constraint |
| Training steps | 5000 (more steps needed to converge high-order states) |
| Learning rate | 5e-4 (AdamW) |

### Approach C Downgrade Note

Approach C (waveguide mesh) has been downgraded from the main path to an **exploratory branch (spike)**. Reasons:
1. Phase 1.x already spent considerable effort resolving the stability of a single biquad filter; the scattering-coefficient stability of a waveguide mesh is a harder version.
2. In a CPU-only environment, 10000-step training is estimated at >300h — resource-unacceptable.
3. Weakly tied to A5 (envelope observation), making it hard to provide interpretable gradient signals.

---

## 5. Perceptual Enhancement Layer: Breaking the Perceptual Ceiling of Pure-DSP Timbre

**Design philosophy**: Phase 1.5 proved the objective controllability of the pure-DSP engine, but the MOSNet failure revealed that "physically correct" ≠ "perceptually natural". The enhancement layer must not be a determinism-breaking black box; it must be an **interpretable, invertible physical compensator**. Black-box generative models (e.g., manifold-aligning VAE/GAN) are strictly forbidden on the main path.

### Candidate-Approach Matrix

| Approach | Core idea | Limit challenge | DSS compatibility assessment | Est. CPU time |
|:-----|:---------|:---------|:---------------|:-------------|
| **A: Neural post-filter** | Very shallow causal conv net (<10k params), input the DSP waveform and instantaneous features, output sample-wise correction. | Keep network capacity extremely low to prevent degenerating into a "memory network"; maintain causality. | **High**. Conforms to the "minimal sufficient compensation" principle; gradient flow clearly traceable. | 55h |
| **B: HNR reshaping** | Frequency-domain operation; dynamically redistribute the harmonic-to-noise ratio through a learnable smooth envelope filter. | Achieve perfect differentiable frequency-to-time reconstruction (iSTFT + Overlap-Add), eliminating phase artifacts. | **Very high**. Naturally consistent with A5 (envelope observation), physically meaningful, no black-box risk. | 60h |
| **C: Manifold-alignment projection (downgraded to theoretical reference)** | Project DSP features onto the latent-space manifold of a pretrained natural-speech VAE/GAN, then decode back to waveform. | Guarantee the invertibility and gradient continuity of the projection; ensure control signals such as Tension preserve monotonicity (>90%) through the manifold transform. | **Low**. The latent space is inherently a black box; gradient flow is uncontrollable and easily destroys DSS's debuggability. | 120h |

### Approach A Detailed Configuration

| Parameter | Setting |
|:-----|:-----|
| Network architecture | 1 causal-conv layer (kernel=3, channels=16) + 1 fully-connected layer |
| Parameter cap | <10,000 |
| Input | DSP synthesized waveform + F0 + energy |
| Output | sample-wise waveform correction |
| Causality guarantee | causal convolution + zero padding |

### Approach B Detailed Configuration

| Parameter | Setting |
|:-----|:-----|
| Frequency-domain processing | iSTFT + Overlap-Add |
| Learnable parameters | smooth envelope-filter coefficients (300–2000Hz band) |
| Harmonic-noise separation | soft mask based on instantaneous-frequency estimation |
| Differentiability guarantee | fully differentiable STFT/iSTFT chain |

### Approach C Downgrade Note

Approach C (manifold-alignment projection) has been downgraded from the main path to a **theoretical reference baseline**. Reasons:
1. The pretrained VAE/GAN latent space is inherently a black box; even if the projection network is a 1-layer MLP, the latent space's gradient flow is uncontrollable.
2. If the VAE's latent space does not preserve Tension's monotonicity (document requires >90%), debugging becomes extremely difficult.
3. There is a fundamental tension with the DSS core philosophy of "deterministic, debuggable, low-dimensional".

---

## 6. Airflow Gain-Compression Resolution

**Design philosophy**: the Airflow gain is only 0.58 — this is not just an engineering problem but an extreme manifestation of "gradient conflict" in multi-task learning. Resolving it must go beyond conventional loss tuning, but **root-cause analysis must come first** to avoid over-design.

### Candidate-Approach Matrix

| Approach | Core idea | Limit challenge | DSS compatibility assessment | Recommendation |
|:-----|:---------|:---------|:---------------|:-----|
| **A: PCGrad gradient projection** | Compute in real time the gradient cosine between Airflow and the other heads. If conflicting (cos < 0), project the Airflow gradient onto the normal plane of the other heads. | Efficiently implement per-layer gradient projection, avoiding the memory explosion of global projection. | **High**. A natural extension of GradNorm-lite, upgrading from "balancing magnitude" to "eliminating directional conflict". | Recommended as an incremental upgrade |
| **B: Asymmetric adaptive gain** | A local learning-rate scaler independent of global clipping that dynamically amplifies when it detects the Airflow gradient being truncated. | Design a smooth scaling function to prevent sudden LR changes from causing training divergence. | **Medium**. Ineffective if the root cause is weak physical mapping; a viable alternative if gradient conflict. | Backup approach |
| **C: Alternate optimization manifold (not recommended)** | Freeze Airflow on odd steps, freeze the core 5D on even steps, update Airflow alone with a high LR. | Prove that alternating updates do not cause the overall loss landscape to oscillate. | **Conflict**. Directly contradicts A4 (GradNorm-lite gradient-balancing philosophy) and may break the already-converged 5D stability. | Not recommended |

### Root-Cause Analysis Flow (must be done first)

1. **Step 1**: extract the airflow-head gradient-norm history from the Phase 1.5 training logs.
2. **Step 2**: compute the cosine-similarity distribution between the airflow gradient and the other heads.
3. **Step 3**:
   - If the cosine-similarity median < 0 → confirmed gradient conflict → try approach A (PCGrad).
   - If the cosine-similarity median ≥ 0 but the gain is still low → confirmed weak physical mapping → stop optimizer-approach attempts, defer to Phase 2.1.

---

## 7. Core Implementation Tasks

### 7.1 Integrate Differentiable Vocal-Tract Dynamics

- **Goal**: go beyond static formants to build a dynamic, physics-compliant vocal-tract model.
- **Action**: prioritize implementing differentiable time-varying LPC (approach A) or a state-space model (approach B).
- **Constraint**: strictly comply with Axiom A6 (Single-Pathway Ownership), ensuring the new dimension has an architecture-independent physical pathway.

### 7.2 Develop the Perceptual Enhancement Layer

- **Goal**: bridge the gap between the purely-DSP synthesized output and the natural-speech distribution expected by MOSNet.
- **Action**: focus on the differentiable harmonic-noise reshaping (HNR Reshaper, approach B) and the lightweight neural post-filter (approach A).
- **Key constraint**: black-box generative models (e.g., manifold-aligning VAE/GAN) are strictly forbidden on the main path.

### 7.3 Reactivate MOSNet Gating (staged targets)

| Stage | MOSNet target | Description |
|:-----|:-----------|:-----|
| Alpha | > 1.0 | exit the "inaudible" region |
| Beta | > 1.5 | approaching acceptable |
| Gamma | > 2.0 | naturalness restored |

---

## 8. Ablation Experiment Matrix & Training Configuration

### 8.1 Experiment-Design Overview

Based on third-party review feedback, the original 27 combinations were reduced to **8 main-path experiments + 2 exploratory branches**.

| Experiment # | Vocal-tract module | Enhancement layer | Airflow optimization | Est. time (CPU) | Priority | Note |
|:---------|:---------|:-------|:-------------|:---------------|:-------|:-----|
| EXP-01 | Phase 1.5 baseline | none | GradNorm-lite | 36h | P0 | core 5D protection baseline |
| EXP-02 | time-varying LPC (A) | none | GradNorm-lite | 48h | P0 | verify vocal-tract-dynamics foundation |
| EXP-03 | time-varying LPC (A) | HNR reshaping (B) | GradNorm-lite | 60h | P0 | **core main path** |
| EXP-04 | time-varying LPC (A) | neural post-filter (A) | GradNorm-lite | 55h | P0 | verify lightweight compensation |
| EXP-05 | SSM (B) | HNR reshaping (B) | GradNorm-lite | 72h | P1 | verify high-order state space |
| EXP-06 | time-varying LPC (A) | HNR reshaping (B) | PCGrad (A) | 65h | P1 | verify Airflow gradient surgery |
| EXP-07 | SSM (B) | neural post-filter (A) | PCGrad (A) | 85h | P2 | complex combination |
| EXP-08 | time-varying LPC (A) | HNR + post-filter (A+B) | GradNorm-lite | 70h | P2 | enhancement-layer stacking test |
| EXP-S1 | waveguide mesh (C) | HNR reshaping (B) | GradNorm-lite | >300h | P3 | exploratory branch |
| EXP-S2 | time-varying LPC (A) | manifold alignment (C) | GradNorm-lite | 120h | P3 | theoretical reference baseline |

### 8.2 Unified Training-Environment Configuration

| Parameter | Setting |
|:-----|:-----|
| Optimizer | AdamW (lr=1e-3, weight_decay=1e-4) |
| Gradient balancing | GradNorm-lite (Alpha=1.5, weight lower bound=0.3) |
| Batch size | 16 |
| Training steps | base 3000; EXP-05/07 extended to 5000 |
| Data | single-singer clean dry vocals (3–5h) |
| Hardware | pure CPU (if the original pace is to be maintained, GPU resources must be requested) |

### 8.3 Ablation Experiment Design Notes

- **Orthogonal-design strategy**: the 27 combinations are infeasible on CPU; an orthogonal experimental design prioritizes verifying the combinations with the highest "theoretical transcendence".
- **P0 priority**: EXP-01 to EXP-04, covering baseline verification and core main-path exploration.
- **P1 priority**: EXP-05 to EXP-06, verifying high-order approaches and Airflow gradient surgery.
- **P2 priority**: EXP-07 to EXP-08, complex combinations and enhancement-layer stacking tests.
- **P3 priority**: EXP-S1 to EXP-S2, exploratory branches, launched only after all P0–P2 pass.

---

## 9. Phase Transitions & Acceptance Gates

### 9.1 Phase-Transition Conditions

| Stage | Trigger condition (MOSNet staged target) | Core 5D protection gates (hard constraint) | Failure rollback strategy |
|:-----|:-----------------------------|:-----------------------------|:-------------|
| **Alpha** | MOSNet > 1.0 | F0 \|r\| ≥ 0.95, Tension ≥ 0.80, Larynx ≥ 0.85 | immediately halt, roll back to the EXP-01 baseline |
| **Beta** | MOSNet > 1.5 | same as above, and Airflow gain ≥ 0.70 | downgrade enhancement-layer complexity, or pause Airflow optimization |
| **Gamma** | MOSNet > 2.0 | same as above, and Envelope Slope partial correlation ≥ 0.90 | record infeasibility, move to human perceptual evaluation |

### 9.2 Extreme-Metric Definitions

Phase 2.0 acceptance no longer ends at "passing MOSNet"; the following extreme metrics must also be satisfied simultaneously:

- **Control-perception decoupling**: while the MOSNet score rises by 0.1, the Tension partial correlation coefficient must not drop by more than 0.05.
- **Compute-accuracy Pareto frontier**: while maintaining 5D control accuracy, the extra inference latency introduced by the enhancement layer must not exceed 5ms.

### 9.3 Infeasibility Verdict

If any experiment triggers the "core 5D protection gates" or fails to reach the Alpha target, an infeasibility record must be filled in (see Section 13) and that experiment path terminated.

---

## 10. Mandatory Methodological Specifications

The following rules derive from the axioms induced in Phase 1.5 and must be strictly followed throughout Phase 2.0:

### 10.1 Optimizer Specification (from Axiom A4)

- **Mandatory**: all multi-task-head training must use the **GradNorm-lite** strategy.
- **Reason**: it has been proven that static loss weighting and global gradient clipping cause "loss-scale-clip starvation". Each loss term's gradient must be independently normalized before summation.
- **Incremental upgrade**: PCGrad is only a backup incremental upgrade for the Airflow problem; it cannot replace GradNorm-lite as the main optimization strategy.

### 10.2 Observable Specification (from Axiom A5)

- **Mandatory**: use the **Envelope Slope** (300–2000Hz) as the primary objective metric for glottal-quality (larynx) control.
- **Deprecated**: due to harmonic-comb-tooth interference, point-frequency metrics such as raw H2/H1 and Spectral Centroid are no longer used for the control task.

### 10.3 Output-Limiting Specification (from Axiom A8)

- **Mandatory**: all control-head outputs must pass through a `tanh` limiter, preventing control-axis gain coupling from polluting loudness metrics.

### 10.4 DSS Compatibility Checklist (must pass before every approach)

- [ ] Does this approach remain end-to-end differentiable and deterministic?
- [ ] Does this approach allow module-by-module gradient checks?
- [ ] Does this approach comply with single-pathway ownership (A6)?
- [ ] Are this approach's failure modes localizable and recordable?

---

## 11. Timeline & Milestones (6–8 week plan)

### 11.1 Weekly Schedule

| Week | Main tasks | Milestone |
|:-----|:---------|:-------|
| **Week 1-2** | complete Pre-Flight checks; run through EXP-01 (baseline) and EXP-02 (LPC foundation) | Pre-Flight sign-off passed |
| **Week 3-4** | execute EXP-03, EXP-04; complete the Alpha-stage gate evaluation | Alpha gate passed |
| **Week 5-6** | execute EXP-05, EXP-06; adjust subsequent parameters per the Alpha results | Beta gate evaluation |
| **Week 7-8** | execute EXP-07, EXP-08; complete the Beta/Gamma-stage evaluation, output the final technical report | Phase 2.0 close-out report |

### 11.2 Key Milestones

| Milestone | Condition | Est. time |
|:-------|:-----|:---------|
| M1: Pre-Flight complete | Airflow root-cause analysis + ABX sign-off + sample expansion | end of Week 2 |
| M2: Alpha gate passed | MOSNet > 1.0 + core 5D no regression | end of Week 4 |
| M3: Beta gate passed | MOSNet > 1.5 + Airflow ≥ 0.70 | end of Week 6 |
| M4: Gamma gate passed | MOSNet > 2.0 + Envelope Slope ≥ 0.90 | end of Week 8 |

---

## 12. Risk Mitigation & Future Planning

### 12.1 Risk Matrix

| Risk | Priority | Impact | Mitigation |
|:-----|:-------|:-----|:---------|
| **GradNorm-lite compute cost** | Medium | training time increases (9 back-propagations per step) | evaluate PCGrad as a future alternative, but retain the gradient-balancing core mechanism |
| **Enhancement-layer instability** | High | may break the already-converged 5D control accuracy | core 5D protection gates (hard-halt mechanism); keep the enhancement layer simple and constrained |
| **Waveguide-mesh/manifold-alignment resource consumption** | High | single experiment >300h on CPU | downgraded to exploratory branches (P3), launched only after all P0–P2 pass |
| **MOSNet one-shot target too aggressive** | Medium | may abandon the enhancement layer due to too-high a target | staged targets: 1.0 → 1.5 → 2.0 |
| **Airflow physical-mapping path weak** | Medium | optimizer approaches ineffective, wasting time | root-cause analysis first; if weak physical mapping, defer to Phase 2.1 |
| **Structural coupling recurrence at 6D expansion** | Low | resonance/brightness introduction drives cos_max→1.0 | A6 (single-pathway ownership) architecture-level guarantee |

### 12.2 Future Planning

- **Phase 2.1**: Airflow integration (approach decided after root-cause analysis) and final determination of Resonance/Brightness.
- **Phase 3.0**: full 6D system + multi-singer expansion + real-time inference optimization.
- **Architectural principle**: the A4, A5, A6 axioms established here are critical to their successful integration.

---

## 13. Infeasibility-Record Template

When any experiment triggers the "core 5D protection gates" or fails to reach the Alpha target, the following record must be filled in:

| Field | Content |
|:-----|:---------|
| **Experiment #** | (e.g., EXP-03) |
| **Degraded metric** | (e.g., Tension partial correlation dropped from 0.837 to 0.78) |
| **Degradation magnitude** | (e.g., dropped 0.057, exceeding the 0.05 watch threshold) |
| **Suspected root cause** | (e.g., enhancement-layer gradient backprop polluted the F2 prediction head) |
| **Theoretical falsification** | (e.g., prove that at the current LPC order, HNR reshaping cannot be orthogonal to F2 control) |
| **Experiment halting time** | (steps/epoch) |
| **Rollback checkpoint** | (to which checkpoint) |
| **Follow-up action** | (e.g., discard this enhancement-layer architecture, move to EXP-04) |
| **Axiom sediment** | (whether a new axiom A9+ should be distilled, or record an "infeasibility proof") |

> **Important**: whichever approach ultimately wins, a new axiom (Axiom 9+) must be distilled and added to the DSS theoretical framework. If all approaches fail, an "infeasibility proof" must be recorded — this is likewise a highly valuable scientific contribution.

---

## Appendix: Phase 1.5 Legacy-Status Overview

| Dimension | Phase 1.4 status | Phase 1.5 result | Phase 2.0 baseline |
|:-----|:---------------|:---------------|:---------------|
| F0 | \|r\| 0.997 | \|r\| 0.995 | ≥ 0.95 (guardline) |
| Tension | partial corr 0.837 | partial corr 0.9996 | ≥ 0.80 (guardline) |
| Larynx | gain 0.50 (bottleneck) | gain 1.00 | ≥ 0.85 (guardline) |
| Omega | gain ~0.9 | gain 1.00 | ≥ 0.95 (guardline) |
| Attack | gain ~0.9 | gain 1.00 | ≥ 0.95 (guardline) |
| Airflow | gain 0.43–0.74 | gain 0.58 | pending Phase 2.1 |
| Observable | Centroid (interfered) | Envelope Slope | continue using |
| Optimization strategy | Uncertainty Weighting | GradNorm-lite | continue using |
| Perceptual verification | not tested | LSD 38dB ≫ JND | staged MOSNet restoration |

---

*This document is the Phase 2.0 Technical Specification (Revised), generated by integrating the Phase 1.5 close-out report with third-party review feedback. All approach design and problem solving must follow the DSS core philosophy: differentiable, debuggable, low-dimensional, provable.*
