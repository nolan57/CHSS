# DSS (Differentiable Singing Synthesizer) — Theoretical Framework & Hand-Written Learner Design (Full Version)

> ## 🔬 VERIFICATION STATUS ANNOTATION (2026-09-03, after Phase 1.4)
> This document is the **theory source** cited by every phase spec/checklist; its §6.2 falsifiability criteria were used as pass/fail gates throughout. The body is preserved verbatim below. Per-section verification outcomes (full evidence: `reports/DSS_Verification_Master_Report.md` in this directory; decision log: root `../README.md`):
>
> | Chapter | Verification outcome |
> |:--|:--|
> | §0.1–0.2 Axioms (clean data / single-singer isolation) | **Not yet exercised** — all verification used synthetic identity-mapping ground truth; the axioms await real dry-vocal data (Phase 2.0+), and §0.4's ~75% confidence remains a hypothesis |
> | §0.3 Axiom 3 (local linearity / quality-preserving regime) | **Confirmed** — consistent with the M2/M2.1 consolidated report (the experimental source of this axiom) |
> | §1 Mathematical framework (six-tuple / four properties) | Framework used throughout; **but the original form of §1.3 Jacobian regularization was negated by practice**: −‖J‖²_F unbounded explosion (5.9e5), the diag→1 unit-scale target conflicts with identity supervision, and λ_dec=1.0 cannot decouple structural collinearity (cos≈1.0). Final form: bounded σ_min/σ_max surrogate + active-column-pair orthogonalization + **architecture-level single physical-pathway ownership** (Phase 1.4). §1.3's prose description of L_sens is self-contradictory (smoothness vs sensitivity); practice ruled it as sensitivity (inverse-condition-number direction) |
> | §2 M2.1 three-round results | Accurate; numbers match the archived/consolidated reports |
> | §3.1 Architecture + Phase 0 corrections | Executed; additionally found **6 defects** in the original code (batch crash, F0 clamp dead zone, no_grad Jacobian, diag(3D), cosine algebra, semantic mismatch); fixes see master report §1 |
> | §3.2 Training objectives | Partially superseded: L_diff (paired-difference) effective and inherited; L_neuron implemented as monitoring + re-initialization (not a loss term); L_smooth unused; actual final state = full 6-dim identity supervision + spectral loss + Jacobian terms, with uncertainty weighting (f0 fixed weight + weight lower bound 0.3, ruled by Phase 1.3/1.4 micro-experiments: **loss magnitude is not scale-invariant under Adam + global clip**) |
> | §3.3 Two-stage training (direction → magnitude projection) | **Not executed as designed** — direct identity supervision was sufficient before 1.4; magnitude projection (α scaling) kept as an untested option |
> | §4.1 Dimension priority | Ranking confirmed (F0 passes at 0.99; resonance/attack deferred correctly — attack near-inert via the non-differentiable envelope); **but the risk model missed the dimension that dominated practice: DSP physical authority (authority/noise ratio)** — tension nominally "almost no degradation risk" still required four phases 1.1–1.4 to supply authority (20Hz vs 52Hz noise); the bottleneck was never the Jacobian |
> | §4.2 / §5.2 MVP criteria and plan | F0 ✅; Tension met the bar at Phase 1.4 (partial correlation 0.837) after the **three-level observable correction** (marginal Pearson → partial correlation → envelope centroid) + engine v4 (tension→F2 position, decoupled from Ra); the MOSNet>2.0 criterion is **paused** per the Phase 1.2 decision (synthesized buzz systematically incompatible with MOSNet; awaiting vocal-tract dynamics + enhancement layer). Timeline underestimated (Phase 1 actually spanned five sub-phases 1.0–1.4) |
> | §5.3 Risk table | Several risks materialized (ReLU death→monitoring-triggered; output norm→tanh limiting; CPU fallback enabled); the GPU-unavailable fallback path was actually adopted |
> | §6.2 Falsifiability criteria | (1) Jacobian rank test **never triggered** (full rank at every sampled point in all phases); (2) not triggered; (3) **partially triggered at the buzz-timbre layer** (MOS tradeoff) but the DSS framework was **not falsified** — what was falsified is the "harmonic excitation", and the LF+vocal-tract phase continued; (4) ABX awaits human listeners |
> | §6.3 VITS vs DSS comparison | Practice-confirmed (determinism, debuggability, data efficiency); "quality ceiling: medium" confirmed as the current binding constraint |
>
> **Current open items** (Phase 1.5): small-range-dimension identity gain convergence (gain 0.50–0.87), H2/H1 end-to-end implementation (larynx-axis physical layer 12.3dB ready), F2-scan manual listening test.

> **Observable registry FINALIZED (Phase 2.0 Core 2, 2026-09-04):** the official Larynx observable is now **Envelope-referenced H2−H1** (level difference of the 1/3-octave envelope at 2f0 vs f0, dB) — end-to-end marginal 0.461 / partial 0.465 (n=40 low-breath, CI [0.19,0.67]), 23.9 dB dynamic range, ABX human-confirmed distinguishable. Raw point-harmonic H2/H1 and envelope slope are formally DEPRECATED for the larynx axis (harmonic-comb interference / cross-dim interaction). Full-registry: f0→pyin/yin, tension→envelope centroid, airflow→RMS (post-CycleRMSNormalizer), omega→resonant-band energy ratio, attack→onset 10–90% rise time.

---

## 0. Axioms and Scope

### 0.1 Axiom 1: Clean Data

**Natural-language statement:** Assume all training data are clean dry vocals, free of accompaniment residue, reverb, recording noise, or compression artifacts. That is, the observation noise term ε = 0.

**Formal statement:** Let the true acoustic-feature observation function be Φ(y), and the observed noisy feature be Φ_noisy(y) = Φ(y) + ε. The axiom declares: ε = 0.

**Mathematical implications:**

- The estimate of the target acoustic feature a(c) is unbiased; the loss function's "bullseye" does not jitter
- The estimate of the Jacobian J(c) is not polluted by noise; the regularization term guides the gradient in the correct direction
- The difference loss L_diff = ‖F_ψ(c+δ) − F_ψ(c) − Δa(δ)‖² remains valid, because F_ψ(c+δ) − F_ψ(c) contains no uncontrollable noise differences

**Consequences if the axiom is violated:** If ε ≠ 0, then:

- The target acoustic feature a(c) itself is inaccurate; the loss function's "bullseye" jitters
- The estimate of the Jacobian J(c) is polluted by noise; the regularization term may guide the gradient in the wrong direction
- The difference loss L_diff breaks down, because F_ψ(c+δ) − F_ψ(c) is contaminated with uncontrollable noise differences

**Engineering implications:**

- No need to implement noise reduction, dereverberation, accompaniment separation, or other preprocessing pipelines
- No need to design data-quality evaluation metrics
- No need to handle edge cases where "dirty data causes training collapse"
- Responsibility for data-quality control is moved from the algorithm to the data-acquisition stage

**Boundary of applicability:** This assumption holds when you record or obtain clean dry-vocal data yourself, using professional recording equipment and environment. It does not apply to automatically separating vocals from popular music.

### 0.2 Axiom 2: Single-Singer Isolation

**Natural-language statement:** Each singer trains one independent learner; cross-singer generalization is not pursued. The target manifold collapses from "the entire singing space" to "a single person's singing subspace."

**Formal statement:**

- Generic model: F_ψ : C × S_all → A, where S_all is the timbre–style space of all singers, extremely high-dimensional (possibly > 100 dims)
- Singer-specific model: F_ψ^(k) : C → A_k, where A_k is the k-th singer's acoustic-feature subspace, of dimension far lower than A

**Mathematical implications (three gains):**

1. **Lower target-manifold dimensionality:** One person's vocal range and timbre variation are far smaller than the whole human singing space; the function the synthesizer must fit is simpler
2. **Smoother control mapping:** The same singer responds more consistently along the same control dimension (e.g., the effect of "increased tension" on spectral brightness is more stable); the function g_α must fit is smoother
3. **More stable Jacobian:** A_k is more concentrated; J(c) varies less across control points; regularization is easier to apply

**Engineering implications:**

- Smaller model: no large capacity needed to cover diversity; a small synthesizer suffices
- Faster training: data volume drops from tens of thousands of hours to a few hours
- Easier debugging: if one singer's learner fails, others are unaffected; problem isolation is more precise
- Parallel development: learners for different singers can be trained and deployed independently

**Analogy:** This resembles "training one recommendation model per user" vs. "training a single generic recommendation model." The former performs far better than the latter when data is sufficient, because the target distribution is more concentrated.

**Boundary of applicability:** Singer A's learner cannot be used directly for singer B. Starting a new singer requires retraining.

### 0.3 Axiom 3 (to-be-validated): Validity of the Local-Linearity Approximation

**Natural-language statement:** Near the frozen decoder's speaker-embedding injection point of VITS, there exists a neighborhood N(0, ε) within which the adapter mapping F_ψ is approximately linear. When ‖δ‖ > ε, nonlinear distortion causes irreversible quality degradation.

**Source note:** This axiom derives from the core finding of the M2.1 three-stage diagnostic experiment — near VITS's frozen injection point there exists a narrow "quality-preserving regime." Beyond this regime, controllability rises but naturalness collapses; within it, naturalness is preserved but the control signal is too weak to pass the checks.

**Formal statement:** There exists ε > 0 such that for all ‖δ‖ ≤ ε:

F_ψ(c + δ) ≈ F_ψ(c) + J(c)·δ and MOSNet(F_ψ(c + δ)) ≥ MOSNet(F_ψ(c)) − τ (τ is the acceptable quality-degradation threshold)

**M2.1 experimental validation:**

- Round 1: cos(∇) = 0.594; adapter output norm inflated to ~49, breaking 2D manifold smoothness
- Round 2: cos(∇) = 0.721 (highest gradient coherence), but training oscillated (val 18.6 → 32 → 26)
- Round 3 stage-1: with ‖δ‖ = 0.8 learned 2/6 PASS, but MOSNet = −0.864 (quality collapse)
- Round 3 stage-4: quality recovered (MOS 2.52), but control direction lost (1/6 PASS)

**Implication:** This is exactly the fundamental reason for switching to a hand-written learner — the extreme sensitivity of the frozen VITS decoder to speaker-embedding perturbations is an architecture-level hard constraint that cannot be fully solved by tuning the loss function or training strategy. The hand-written learner directly generates acoustic features, bypassing the VITS frozen injection point and fundamentally eliminating this bottleneck.

### 0.4 Combined Scope Definition

| Scenario | Target Space | Data Quality | Learning Difficulty | Confidence |
| :--- | :--- | :--- | :--- | :--- |
| Generic + Dirty data | Very high-dim | Low | Very high | ~20% |
| Generic + Clean data | Very high-dim | High | High | ~40% |
| Single-singer + Dirty data | Low-dim | Low | High | ~35% |
| Single-singer + Clean data | Low-dim | High | Low | ~75% |

Clean data eliminates observation noise; single-singer isolation eliminates target-space complexity. Together they reduce the problem from "learning a high-dimensional manifold in noise" to "fitting a low-dimensional subspace from clean signals."

---

## 1. Mathematical Framework

### 1.1 Six-Tuple Definition

The DSS system is formally defined as a six-tuple:

S = (C, Θ, Y, Φ, S_ψ, g_α)

where:

- **C**: control space, 6-dimensional semantic parameters (larynx_position, tension, airflow, vibrato, attack_time, brightness)
- **Θ**: physical-parameter space, DSP coefficients (f0, harmonic-decay slope, Biquad filter parameters, gain, envelope slope, etc.)
- **Y**: waveform output space
- **Φ**: acoustic-feature space, 7-dimensional observable features (RMS energy, spectral centroid, soft 85% rolloff, peak-prominence HNR, onset energy, low-band pitch modulation, brightness)
- **S_ψ**: deterministic physical engine (differentiable DSP synthesizer), mapping Θ → Y
- **g_α**: semantic→physical mapping learner, mapping C → Θ

### 1.2 Four Desired Properties

1. **Learnability:** g_α can converge to an effective mapping with finite samples and computational resources
2. **Differentiability:** the full computational graph from control parameter c to output waveform y is differentiable, supporting end-to-end gradient propagation
3. **Observability:** the acoustic feature Φ sufficiently reflects changes in control parameter c; the Jacobian J(c) = ∂Φ/∂c is full-rank
4. **Interpretability:** each control dimension has a clear physical meaning; the weight matrix can be analyzed layer by layer

### 1.3 Jacobian Regularization and Semantic Decoupling

Jacobian regularization term:

L_jac = λ_sens · L_sens + λ_decouple · L_decouple

where:

- L_sens = ‖∇_c a_pred‖ prevents drastic output jumps (smoothness regularizer)
- L_decouple forces the control dimensions to be approximately orthogonal in acoustic-feature space

This in effect enforces semantic decoupling — making control dimensions approximately orthogonal in acoustic-feature space. This has more theoretical depth than a pure reconstruction loss.

---

## 2. M2.1 Three-Stage Diagnostic Results

### 2.1 Experiment Overview

The M2.1 three-stage diagnosis was executed in the soulxsinger environment (Python 3.10, PyTorch 2.13 CPU-only), comprising three rounds of experiments:

| Round | Patch | cos(∇) | \|r\|≥0.35 | Best parameter | MOSNet | Clean | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M2 baseline | none | −0.034 | 0/6 | — | 2.678 | 100% | FAIL |
| Round 1 | P1 deterministic inference | 0.594 | 1/6 | larynx 0.516 | 2.455 | 100% | PASS-signal |
| Round 2 | P1+P2+P3 pairing/acoustic | 0.721 | 1/6 | tension 0.414 (airflow 0.308 WARN) | 2.503 | 100% | PASS-signal |
| Round 3 | +P4 curriculum learning (best ckpt, stage-1) | 0.475 | 2/6 | tension 0.481, vibrato 0.389 | −0.864 ⚠ | 100% | WARN-noisy |
| Round 3 (final ckpt, stage-4) | same as left | 0.196 | 1/6 | attack 0.608 | 2.521 | 100% | WARN-noisy |

### 2.2 Core Contradiction: A Zero-Sum Game Between Controllability and Naturalness

The three rounds repeatedly validated the same trade-off:

| Stage | Controllability (r≥0.35) | MOSNet | Description |
| :--- | :--- | :--- | :--- |
| R1 deterministic inference | 1/6 | 2.455 | Adapter output norm inflated to ~49, breaking 2D manifold smoothness |
| R2 paired-relative + acoustic loss | 1/6 | 2.503 | Paired loss and absolute acoustic loss conflict in direction under small perturbations; training oscillates |
| R3 curriculum perturbation (stage-1 ckpt) | 2/6 | −0.86 ⚠ | Large perturbations (‖δ‖=0.8) learn fast but collapse quality |
| R3 curriculum perturbation (stage-4 ckpt) | 1/6 | 2.521 | Quality recovers but control direction is lost |

**Key insight:** Near VITS's frozen injection point there exists a narrow "quality-preserving regime." Beyond this regime, controllability rises but naturalness collapses; within it, naturalness is preserved but the control signal is too weak to pass the checks. This is not an implementation detail but an architecture-level hard constraint: the frozen VITS decoder is extremely sensitive to speaker-embedding perturbations, and once the adapter's output direction is amplified to a "learnable" magnitude, it exceeds the linear-approximation range of the VITS decoder.

### 2.3 Decision to Switch to a Hand-Written Learner

M2.1 has sufficiently demonstrated:

- **The signal exists:** cos(∇) reaches up to 0.721; a learnable mapping from the 6D control vector to acoustic features does exist
- **The bottleneck is not in the mapping itself:** the signal is "truncated" by the nonlinear sensitivity of the VITS frozen injection point
- **The patching cost is too high:** continuing to patch (adding regularization, changing losses, contrastive learning) is essentially forcing control onto an interface not designed for control

Therefore, switching from "borrowing the VITS frozen injection point" to "a hand-written learner" is the optimal strategy. The hand-written learner directly bypasses the VITS bottleneck and is fully compatible with the established axioms.

---

## 3. Hand-Written Learner Design (with Phase 0 correction)

### 3.1 Architecture Design

**Input:** 6D control vector c = (larynx_position, tension, airflow, vibrato, attack_time, brightness)

**Output:** directly generates the acoustic feature a(c) (e.g., mel-spectrogram or F0 + spectral envelope)

**Base architecture:** small MLP (3–4 layers, 256–512 hidden dim), far fewer parameters than VITS

**Full architecture after Phase 0 correction:**

```
ControlToAcousticMLP:
  Input: c (6D)
  → Linear(6, 256) + ReLU
  → Linear(256, 256) + ReLU
  → Linear(256, 256) + ReLU
  → Output: Θ (physical parameter space)
```

**Phase 0 key corrections:**

1. **Larynx's sigmoid → softplus:**
   - Original problem: sigmoid loses gradients at extreme values and cannot guarantee f_c > 0
   - Correction: use the softplus activation to output larynx-related parameters, guaranteeing f_c > 0 with no saturation region
   - Implementation: larynx_output = softplus(MLP_linear(c)), ensuring the filter center frequency is always positive

2. **Pole-parameterized Biquad:**
   - Original problem: using Audio EQ Cookbook formulas to compute coefficients from (f_c, Q) makes gradients unstable after the nonlinear transform
   - Correction: directly output (r, ω), where r ∈ [0, 0.99] (controls bandwidth) and ω ∈ [0, π] (controls center frequency)
   - Pole construction: p_{1,2} = r · e^{±iω}, fundamentally guaranteeing filter stability (poles strictly inside the unit circle)
   - Shorter gradient path: ∂y/∂r and ∂y/∂ω are given explicitly by the DSP equations; there is no gradient blockage from random sampling

3. **Direct F0 loss:**
   - Original problem: computing loss via a differentiable F0 extractor (pyin/crepe) suffers non-differentiability
   - Correction: compute the loss directly from the f0 parameter value during training, i.e., MSE(f0_pred, f0_target)
   - Rationale: the synthesizer itself has an explicit f0 parameter, and the target data has annotated F0; no need to detour through waveform→F0 extraction→MSE

4. **Neuron-activity monitoring:**
   - Record the activation ratio of each layer's ReLU during training
   - If any layer's activation ratio falls below 10%, trigger bias re-initialization
   - Implementation: insert a callback in the training loop that computes the mean of each layer's ReLU output; if mean(ReLU(x)) / numel(x) < 0.10, re-initialize that layer's bias to a positive value

### 3.2 Training Objectives

**Reconstruction loss (primary):**

L_recon = ‖a_pred(c) − a_target(c)‖₁

Fits the target acoustic feature directly; L1 norm is more robust to outliers than L2.

**Difference-consistency loss (inherits M2.1's paired-difference idea):**

L_diff = ‖Δa_pred − Δa_target‖²

where Δa_pred = a_pred(c + δ) − a_pred(c), Δa_target = a_target(c + δ) − a_target(c)

This loss ensures that when control parameters change, the direction of the predicted acoustic-feature change matches the target.

**Direct F0 loss:**

L_f0 = MSE(f0_pred, f0_target)

Directly computes MSE using the synthesizer's explicit f0 parameter and the target f0; no need for a differentiable F0 extractor.

**Smoothness regularization:**

L_smooth = ‖∇_c a_pred‖²

Prevents drastic output jumps with control parameters, ensuring synthesis continuity.

**Neuron-activity regularization (new):**

L_neuron = Σ_k max(0, 0.10 − active_ratio_k)

where active_ratio_k is the activation ratio of the k-th layer's ReLU. A penalty is applied when the activation ratio falls below 10%.

**Total loss:**

L = λ_recon · L_recon + λ_diff · L_diff + λ_f0 · L_f0 + λ_smooth · L_smooth + λ_neuron · L_neuron

### 3.3 Two-Stage Training Strategy

**Stage A — Direction learning (large perturbations, 2000 steps):**

- ‖δ‖ decays linearly from 0.8 to 0.2 (curriculum learning)
- LR = 5e-3 (cosine-annealing schedule)
- Loss: paired-difference loss + relative acoustic loss (no absolute acoustic loss)
- Goal: find the subspace directions that respond most strongly among the 6 control dimensions
- This stage does not care about absolute quality, only about learning the correct control directions

**Stage B — Magnitude projection (small perturbations, 1000 steps):**

- Freeze the directions learned in Stage A
- Multiply the adapter output by a learnable scaling factor α (initial 0.2, optimized via the correlation coefficient on the validation set)
- ‖δ‖ restricted to within 0.05
- Loss: MOSNet quality regularization + paired-difference loss + reconstruction loss
- Goal: fine-tune the magnitude within the quality-preserving regime

**Checkpoint selection:**

- On the validation set, compute the mean |r| of the 6 (control, target) pairs
- Select the checkpoint with the highest mean, not the one with the lowest absolute acoustic loss
- This is a key lesson from M2.1 Rounds 2 and 3: the checkpoint with the lowest absolute acoustic loss is often a near-initial-state or quality-collapsed optimum

### 3.4 Key Advantages

- **No quality bottleneck:** output is directly an acoustic feature, not passing through the VITS decoder; control magnitude is unbounded
- **Fully interpretable:** the gradient direction of each control dimension can be directly observed
- **Very fast training:** small parameter count (~135K); completes in minutes to tens of minutes on CPU
- **Perfectly compatible with the axioms:** clean data + single-singer isolation; target space is low-dimensional and concentrated
- **Embedded physical constraints:** pole-parameterized Biquad guarantees filter stability; softplus guarantees f_c > 0

---

## 4. Control-Dimension Selection Criteria (Revised)

### 4.1 Dimension Priority Ranking

Based on M2.1 diagnostic results, theoretical analysis, and engineering feasibility, the 6 control dimensions are re-evaluated:

| Dimension | Composite score | MVP suggestion | Jacobian correlation | Biquad stability | Gradient sparsity | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| F0 | 4.8 | Required | Low | N/A | None | Shortest gradient path (phase accumulator, analytic gradient); most stable |
| Tension | 4.2 | Required | Low | N/A | None | Monotonic mapping of harmonic-decay slope; almost no Jacobian-degradation risk |
| Airflow | 4.0 | Replaces 2D | Low | N/A | None | Simple gain multiplier; far more stable than Biquad; can serve as Larynx fallback |
| Larynx | 3.4 | 3D MVP (deferred) | Medium | Needs pole parameterization | None | Requires pole-parameterized Biquad; deferred from MVP |
| Resonance | 2.6 | Deferred | High | Complex | None | High Jacobian correlation; Biquad stability constraint complex |
| Attack | 2.2 | Deferred | Low | N/A | High | Only active in the first tens of milliseconds of a note |

### 4.2 MVP Evolution Path

**Phase 0 (0.5 days):** implement code corrections (softplus replacement, pole parameterization, direct F0 loss, neuron monitoring)

**Phase 1 — 2D MVP (F0 + Tension) (1–2 days):**

- The lowest-risk, theoretically strongest-guarantee entry point
- F0's gradient path is shortest (phase accumulator, analytic gradient)
- Tension's harmonic-decay slope is a monotonic mapping
- Both have almost no Jacobian-degradation risk
- Pass criterion: |r| ≥ 0.35 for F0 and Tension among the 6 controlled dimensions

**Phase 2 — 3D MVP (F0 + Tension + Airflow) (2–3 days):**

- If 2D PASS → add Airflow (rather than Larynx)
- Airflow's gradient path is a simple gain multiplier, far more stable than Biquad
- This is the Larynx fallback strategy

**Phase 3 — 4D MVP (F0 + Tension + Airflow + Larynx) (3–5 days):**

- If 3D PASS → add Larynx (pole-parameterized Biquad)
- Full 5D (adding brightness) is incorporated at this or a later stage

**Phase 4 — Full 6D system + ABX listening test (5–7 days):**

- Full 6D control + ABX listening test (p < 0.01 significance)

### 4.3 Theoretical Basis for Dimension Selection

1. **Jacobian correlation prioritized:** the question is not "what sounds important should be built first," but "what can be learned stably should be built first." Resonance and Larynx, though perceptually important, are decisively downgraded because of high Jacobian correlation and complex Biquad stability constraints.
2. **Gradient-path length prioritized:** F0 has the shortest gradient path (analytic gradient), Airflow is second (gain multiplier), Larynx is longest (must pass through the Biquad filter's nonlinear transform). The shorter the gradient path, the more stable the training.
3. **Physical-constraint solvability prioritized:** the Biquad filter's pole parameterization (r, ω) is theoretically solvable but engineering-heavy. The MVP stage prioritizes dimensions with simple physical constraints.

---

## 5. Execution Checklist and Plan

### 5.1 Phase 0: Code-Correction Checklist

| # | Correction item | Priority | Est. time | Verification method |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Larynx's sigmoid → softplus | High | 0.5h | Check f_c > 0 and gradients don't vanish |
| 2 | Pole-parameterized Biquad | High | 2h | Check poles are strictly inside the unit circle |
| 3 | Direct F0 loss | High | 0.5h | Check MSE(f0_pred, f0_target) back-propagates normally |
| 4 | Neuron-activity monitoring | Medium | 1h | Check activation-ratio logging; bias re-init below 10% |
| 5 | Checkpoint-selection strategy change | High | 0.5h | Verify selection of |
| 6 | Two-stage training framework | Medium | 2h | Verify the transition from Stage-A direction learning to Stage-B magnitude fine-tuning |

### 5.2 Phase 1–4 Detailed Plan

**Phase 1 — 2D MVP (F0 + Tension)**

- Steps: 2000 (Stage A) + 1000 (Stage B)
- LR: 5e-3 (cosine annealing)
- Loss weights: λ_recon=1.0, λ_diff=0.5, λ_f0=1.0, λ_smooth=0.1, λ_neuron=0.01
- Curriculum: ‖δ‖ decays linearly from 0.8 to 0.05
- Evaluation metric: Pearson |r| of the 6 (control, target) pairs; target ≥4/6 passing |r|≥0.35
- Pass criterion: |r| ≥ 0.35 for F0 and Tension, and MOSNet > 2.0

**Phase 2 — 3D MVP (F0 + Tension + Airflow)**

- Add the Airflow dimension on top of 2D
- Airflow as a simple gain multiplier; stable gradient path
- Pass criterion: ≥2/3 of the 3 dimensions with |r| ≥ 0.35

**Phase 3 — 4D MVP (F0 + Tension + Airflow + Larynx)**

- Add Larynx (pole-parameterized Biquad) on top of 3D
- Verify the gradient stability of pole parameterization
- Pass criterion: ≥3/4 of the 4 dimensions with |r| ≥ 0.35

**Phase 4 — Full 6D system + ABX listening test**

- Full 6D control
- ABX listening test: expert listeners distinguish parameter changes, requiring p < 0.01 significance
- Pass criterion: ≥4/6 of full 6D with |r| ≥ 0.35, and ABX test p < 0.01

### 5.3 Risk Assessment and Rollback Strategy

| Risk | Triggering condition | Rollback action |
| :--- | :--- | :--- |
| Two-stage training still cannot balance control + quality | best after Phase 1 | Roll back to contrastive learning (InfoNCE/NT-Xent) |
| GPU unavailable | resource constraints | Extend Phase 1 to 5000 steps (CPU, ~2–3 hours) |
| Adapter output norm still out of control | MOSNet plunges when α ≥ 0.5 in Stage B | Add hard output-norm constraint (clip ≤ 2.0) |
| Among the 6 acoustic features, some feature itself is noisy | a certain r | Larynx pole-parameterization gradient unstable |
| Training oscillation in Phase 3 | | Roll back to Airflow (3D MVP), defer Larynx |
| Widespread ReLU neuron death | activation ratio < 10% in some layer | Trigger bias re-initialization + lower LR |
| Difference loss fails when F0 changes | systematic bias of difference loss across F0 ranges | Introduce timbre-invariance regularization |

---

## 6. Feasibility Proof and Falsifiability

### 6.1 Provable vs. Open Problems

| Provable | Open problems |
| :--- | :--- |
| UAP existence (2-layer ReLU MLP has universal approximation capability) | Global convergence to the global optimum |
| Non-zero gradient lower bound (under clean-data + single-singer conditions) | Generalization to unseen control points |
| Lipschitz stability (under the assumption of a valid local-linear approximation) | Sample complexity (PAC-Bayes) |
| Local identifiability | Convergence rate |

### 6.2 Falsifiability Criteria

This framework is falsified under the following conditions:

1. **Jacobian rank test fails:** computing the rank of the Jacobian matrix J(c) on the validation set, if min_rank(J) < min(6, 7) (i.e., not full-rank), the observability axiom is violated
2. **Gradient coherence is zero:** if cos(∇) ≤ 0.1 across all rounds, the 6D→acoustic-feature mapping is unlearnable
3. **Control–quality trade-off is irreconcilable:** if, under all tried λ configurations, it is impossible to simultaneously satisfy |r| ≥ 0.35 (≥4/6) and MOSNet > 2.0, then the hand-written learner architecture is unsuitable for this problem
4. **Listening test fails:** if expert listeners cannot distinguish parameter changes with p < 0.01 significance in the ABX test, the control mapping is ineffective at the perceptual level

### 6.3 Comparison Advantage over the VITS Black Box

| Dimension | VITS | DSS (hand-written learner) |
| :--- | :--- | :--- |
| Gradient signal-to-noise ratio | Very low (timbre-dominant; control signal is drowned) | High (control signal is explicit) |
| Training determinism | Non-deterministic due to random sampling | Fully deterministic |
| Debuggability | Cannot locate the failing stage | Gradients can be inspected module by module |
| Data efficiency | Requires thousands of hours of multi-speaker data | Hours of single-singer data |
| Quality ceiling | High (pre-trained vocoder) | Medium (pure DSP synthesis) |
| Interpretability | Low (black box) | High (physically interpretable) |

**Key insight:** DSS does not pursue "sounding the best" but rather "provably learning the control mapping." This is the essential difference between a research prototype and a production system.

---

## Appendix

### Appendix A: M2.1 Experiment Data and Result Archive

> Pointer update (2026-09-03): the M2.1 phase report has been merged into
> `reports/M2_M2.1_Verification_Report.md` (in `docs/reports/`; original archived at
> `reports/M2.1_Diagnostic_Report.md`).

M2.1_project/ directory structure:

- **data/**: fixed phonemes, durations, speaker embedding, F0, 256+100 control vectors
- **results/round{1,2,3}/**: adapter_best/final.pth, training_log.csv, M2.1_round{N}_results.json, loss_curve.png, correlation_matrix.png, samples/
- **audio_samples/**: 10 WAV files per round
- project root (not a scripts/ subdir): prep_data.py, common_m21.py, train_adapter_round1.py, train_adapter_round23.py, verify_m2_1.py
- **M2.1_round3_results_finalckpt.json**: stage-4 checkpoint verification

### Appendix B: References

1. Cybenko, G. (1989). Approximation by superpositions of a sigmoidal function. *Mathematics of Control, Signals, and Systems*.
2. Hornik, K. (1991). Approximation capabilities of multilayer feedforward networks. *Neural Networks*.
3. Kingma, D. P. & Ba, J. (2015). Adam: A method for stochastic optimization. *ICLR*.
4. Chen, X. et al. (2021). VITS: Variational Inference with adversarial learning for end-to-end text-to-speech. *ICML*.
5. Audio EQ Cookbook (Robert Bristow-Johnson): https://www.w3.org/2011/08/audio-eq-cookbook
