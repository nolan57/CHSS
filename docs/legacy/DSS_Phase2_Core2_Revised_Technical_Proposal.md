# DSS Phase 2.0 — Core 2 Revised Technical Proposal (Post Third-Party Review v2)

## Perceptual Enhancement & Manifold Expansion

**Document Status:** Revised (Post Third-Party Review v2 — incorporating Round 10 feedback)

**Core Philosophy:** Transition from \"Mathematical Correctness\" (Core 1) to \"Perceptual Salience\" (Core 2). Execution order: first decouple (physical layer), then verify (perceptual layer), finally optimize (mathematical layer).

---

## 1. Strategic Analysis: The Larynx Manifold Problem

### The Issue

Core 1 verification showed that the Larynx parameter exhibits high controlled-scan controllability (r = 0.975) but an extremely small full-range perceptual magnitude of only 0.08 dB/oct. This means the parameter space direction corresponding to Larynx is \"mathematically present but perceptually flat\" — moving along this dimension changes the waveform in theory but not in human hearing.

### Corrected Diagnosis (Post Third-Party Review v2)

The previous version incorrectly cited \"partial correlation = 0.909 (n=8)\" as supporting evidence. This datum was formally retracted by the Phase 1.5 Pre-Flight 3 expanded-sample verification (n=40), which measured an actual partial correlation of 0.113. The correct evidence is:

- **Controlled scan r = 0.975** — trend controllability is established (the function is monotonic and continuous)
- **Full-range magnitude = 0.08 dB/oct** — perceptual dynamic range is negligible
- **Identity gain = 1.00** (saturated convergence, but this reflects the training objective, not perceptual salience)

The problem is therefore not a \"flat manifold\" in the generative sense (the model does output a monotonic response), but rather a **perceptual space mapping discrepancy** — the waveform changes produced by the Larynx parameter fall within a region of low human auditory sensitivity (likely glottal-quality insensitivity relative to formant sensitivity).

### Revised Approach

The \"flat manifold\" diagnosis is now **strictly conditional** — it must be validated by ABX human listening tests before any architectural warping is applied. This prevents wasted engineering effort on a problem that may be purely perceptual rather than generative.

---

## 2. Revised Module Priority & Execution Plan

| Priority | Task Module | Status | Rationale |
|:---------|:------------|:-------|:----------|
| **P0** | Module B: Loudness Orthogonalization | Confirmed | Directly resolves Airflow marginal |r| = 0.348; perfectly compatible with A6/A8; simplest engineering effort |
| **P1** | ABX Pre-Flight (Larynx diagnostic) | Execute now | Validate whether the \"flat manifold\" diagnosis holds; prevents wasted work |
| **P2** | Module D: MOSNet Restoration + Enhancement Layer | Dependent | Result metric, not optimization method; dual-track acceptance required |
| **P3** | Module A: Larynx Warp (conditional) | Deferred pending ABX | Only if ABX confirms imperceptibility; use monotonic mapping only |
| **P4** | Module C: Perceptual Loss / NGD | Downgraded to optional | High implementation cost, uncertain marginal benefit in small-model CPU-only setting |

---

## 3. Module B: Loudness Orthogonalization [P0 — Highest Priority]

### Problem Statement

Airflow gain = 0.58 in Phase 1.5. The root cause is **loudness coupling**: changes in F2/Resonance/Tension dimensions modulate global RMS, drowning the Airflow signal as the \"loudness axis.\" This directly violates A6 (Single-Pathway Ownership): multiple dimensions share the \"waveform energy\" physical pathway.

Core 1 already delivered a post-stage gain of `0.4 + 0.6 * airflow` (partial correlation 0.636, marginal 0.348). Module B replaces this ad-hoc post-stage gain with a principled pre-tanh RMS normalizer, eliminating the dual-airflow-pathway conflict with A6.

### Technical Design

**Architecture Change:**

1. Insert `CycleRMSNormalizer` between `TVBiquadFilter` and `Tanh` (pre-tanh placement)
2. **Remove** the Core 1 post-stage gain module (`0.4 + 0.6 * airflow`) — its responsibility is fully subsumed by the normalizer

**Mechanism:**

1. Compute current frame short-term energy E_curr
2. Compute target energy E_target = f(Airflow) — a monotonic mapping from Airflow to desired RMS level
3. Apply gain G = sqrt(E_target / E_curr)
4. **Key constraint:** G must be computed independently of F2/Tension parameters, physically severing the resonance-to-loudness modulation path
5. **Peak protection:** G is clamped to G_max to prevent the normalized signal from being pushed into the tanh deep-saturation region (which would introduce distortion). G_max is set based on the tanh linear-range headroom (typically G_max ≈ 1.5–2.0, calibrated empirically)

**Why this resolves the coupling:** The RMS normalizer acts as a projection operator that forces waveform energy to depend primarily on the Airflow parameter. Since F2/Tension changes no longer modulate global RMS, the Airflow dimension becomes the sole \"loudness owner\" — satisfying A6.

### Acceptance Criteria

| Metric | Target | Guardrail |
|:-------|:-------|:----------|
| Airflow Marginal \|r\| | >= 0.5 | Tension Envelope Centroid Partial Corr >= 0.75 (Core 1 baseline = 0.776; guardrail = 0.75, never below Core 1 baseline) |

### Compatibility Assessment

| Axiom | Compatibility |
|:------|:--------------|
| A6 (Single-Pathway Ownership) | Very High — core implementation; enforces Airflow-exclusive loudness ownership |
| A8 (Limiter) | Very High — logical extension; pre-emptive decoupling before tanh prevents saturation-induced coupling |
| A5 (Envelope Observable) | High — reinforces envelope-level control by cleaning the RMS channel |

---

## 4. Module A: Larynx Perceptual Verification & Adjustment [P3 — Conditional, Post-ABX]

### Status: Deferred Pending ABX Pre-Flight (P1)

The third-party review correctly identified that the previously cited Phase 1.5 data (Corr 0.909, n=8) contradicts the \"flat manifold\" assumption. The n=40 expanded-sample measurement (partial correlation = 0.113) further undermines the claim that the model outputs a strong envelope-slope response. The problem may be \"human ear insensitivity\" rather than \"model not outputting enough.\"

### P1: ABX Blind Test (Pre-Flight) — Execute Now

- **Procedure:** Generate two audio samples — Larynx parameter at Min (0.0) and Max (1.0), all other parameters fixed. Use 3 context types x multiple participant groups.
- **Goal:** Confirm whether human listeners can reliably distinguish the change
- **Branch Decision:**

| ABX Result | Diagnosis | Action |
|:-----------|:----------|:-------|
| Listeners cannot distinguish (>=80% correct threshold not met) | Perceptual flatness confirmed | Implement MonotonicWarp (exponential mapping x^gamma); strictly prohibit high-order splines to preserve monotonicity |
| Listeners can distinguish reliably | Problem is perceptual mapping, not generative flatness | Introduce new observables (e.g., H1-H2 difference); abandon pure manifold stretching; consider perceptual-space remapping instead |

### Conditional Implementation (Only if ABX confirms imperceptibility)

**Strategy 1: Non-linear Remapping (Ra-range Widening)**

- Based on the Implicit Function Theorem: if the local Jacobian is small, a stronger input push is needed
- Replace linear mapping of Larynx parameter with a high-gain **monotonic** non-linear function (e.g., power function x^gamma with gamma < 1 for expansion, or a constrained monotonic spline) for formant shifting logic
- Increase effective range of formant shift (Delta F) driven by Larynx
- **Constraint:** The mapping must be strictly monotonic to preserve control interpretability

**Strategy 2: Source-Filter Decoupling (Architecture Tweak)**

- Ensure Larynx modulates formant bandwidth (not just center frequency)
- Narrower bandwidths (higher Q-factor) perceptually simulate a \"tenser\" throat, adding a secondary perceptual cue
- This is a form of source-filter decoupling: Larynx controls glottal source properties (bandwidth/Q) independently of the resonator's center frequencies

### Guardrail

- Larynx Envelope Slope Partial Corr >= 0.85 (immediate rollback if violated)
- **Monotonicity check:** The warping function must be strictly monotonic over [0, 1] (verified via numerical derivative)

---

## 5. Module C: Perceptual Loss & Fisher-Weighted Natural Gradient [P4 — Downgraded to Optional]

### Status: Deferred

The third-party review raised three valid concerns:

1. **FIM estimation introduces stochasticity** (requires Monte Carlo sampling or empirical Fisher), which may break DSS's deterministic debugging advantage
2. **Conflict with A5:** Log-Mel STFT loss is pointwise in time-frequency, while A5 argues that point-frequency observables are corrupted by harmonic-formant interference. Improper Mel-band weighting may reintroduce the harmonic comb-oscillation problem resolved in Phase 1.4
3. **Uncertain marginal benefit:** Phase 1.5 GradNorm-lite already converged 5D identity to ~0.997. In small-model (~135K parameters) + single-singer data, Natural Gradient's marginal gain over Adam may be far below its implementation complexity

### Alternative (Fallback Only)

If Module B alone does not recover MOSNet, consider introducing a lightweight Log-Mel STFT Loss **without** Fisher weighting, to avoid over-complication.

#### Guardrail

- Training time increase < 20%
- Any dimension identity gain >= 0.95

---

## 6. Module D: MOSNet Restoration + Enhancement Layer [P2 — Final Acceptance]

### Status: Dependent on Prerequisite Modules (P0 + P1)

MOSNet is a result metric, not an optimization method. Phase 1.2–1.5 repeatedly demonstrated that MOSNet is incompatible with pure harmonic/pulse excitation systems (dark pure tone MOS 2.55, bright buzz < 1.1). Therefore, MOSNet recovery cannot be achieved by \"parameter tuning\" alone — it requires a substantive timbral distribution shift via an enhancement layer.

### Enhancement Layer Design (Differentiable Post-Filter)

The enhancement layer is a fixed-architecture, fully differentiable post-processing module with < 20 parameters. It consists of three cascaded stages:

**Stage 1: Fixed Formant Shelf Filter**
- A set of fixed shelf filters centered at the first three formant frequencies (F1, F2, F3)
- Each shelf provides adjustable gain (±6 dB range) and slope
- Purpose: Boost or attenuate formant regions to match natural voice timbre more closely
- Parameters: 3 gains + 3 slopes = 6 parameters

**Stage 2: Breath Noise Shaper**
- A bandpass-filtered noise source mixed additively with the main signal
- The noise source is shaped by a frequency-dependent filter that mimics the spectral envelope of turbulent airflow noise (more energy in high frequencies, rolling off at ~8 kHz)
- Mix level controlled by a single \"breathiness\" parameter (0–1 range)
- Purpose: Add the high-frequency turbulent noise component that MOSNet associates with naturalness
- Parameters: 2 filter coefficients + 1 mix level = 3 parameters

**Stage 3: Light Compression**
- A single-band, low-ratio (1.5:1 to 2:1) compressor with slow attack (10–30 ms) and medium release (50–150 ms)
- Threshold set to engage only on transient peaks, preserving natural dynamics
- Purpose: Smooth out residual dynamic irregularities without squashing the envelope — MOSNet favors slightly compressed signals
- Parameters: 2 (ratio + threshold) = 2 parameters

**Total parameters: < 20 (fully differentiable, no black-box neural networks)**

### Dual-Track Acceptance Criteria

| Track | Metric | Target |
|:------|:-------|:-------|
| Perceptual | MOSNet Score | > 1.5 (Baseline recovery) |
| Control | 5D Parameter Identity | >= 0.95 (Prevent black-box degradation) |

#### Guardrail

- If MOSNet > 1.5 but any 5D identity < 0.95 -> immediate rollback
- Enhancement layer parameters must remain fixed (not learned via backprop); tuned via grid search or manual calibration

---

## 7. Comprehensive Compatibility Matrix

| Module | A4 (GradNorm) | A5 (Envelope Observable) | A6 (Single-Pathway) | A8 (Limiter) | Overall |
|:-------|:--------------|:-------------------------|:--------------------|:-------------|:--------|
| B-Loudness Norm | Independent | High (reinforces) | High (core implementation) | High (pre-coupling fix) | **Very High** |
| A-Larynx Warp | Independent | Medium (risk if monotonicity broken) | Independent | Independent | **Medium** |
| C-Perceptual Loss | Medium (risk) | Medium (pointwise risk) | Independent | Independent | **Low** |
| D-MOSNet + Enhancement | Independent | Independent | Independent | Independent | **High** |

---

## 8. Execution Checklist

| Priority | Task | Action | KPI | Guardrail |
|:---------|:-----|:-------|:----|:----------|
| P0 | Loudness Orthogonalization | Insert CycleRMSNormalizer (pre-tanh), remove Core 1 post-stage gain, add G_max peak protection | Airflow Marginal \|r\| >= 0.5 | Tension Centroid Partial Corr >= 0.75 (Core 1 baseline = 0.776; never below baseline) |
| P1 | ABX Pre-Flight | Generate larynx Min/Max stimulus pairs (3 contexts x multiple groups); run ABX test | ABX distinguishability > 80% | Larynx Slope Corr >= 0.85 |
| P2 | MOSNet + Enhancement Layer | Implement differentiable post-filter (formant shelf + breath noise + light compression, <20 params); run MOSNet evaluation | MOSNet > 1.5 | 5D Identity >= 0.95 |
| P3 | Larynx Warp (conditional) | Only if ABX confirms imperceptibility; use monotonic mapping (x^gamma); verify monotonicity | Controlled Scan magnitude > 0.5 dB/oct | Larynx Slope Corr >= 0.85; monotonicity verified |
| P4 | Perceptual Loss (optional) | Only if P2 fails; Log-Mel without Fisher weighting | Val Loss decrease | Training time increase < 20% |

---

## 9. Implementation Timeline

| Step | Content | Estimated Time |
|:-----|:---------|:---------------|
| 1 | **P0 Module B:** v5 engine + CycleRMSNormalizer (pre-tanh, E_target=f(airflow), G_max protection), remove post-stage gain; physical pre-checks (airflow->RMS marginal >= 0.5, resonance-loudness coupling severed, tension centroid >= 0.75, no pumping artifacts) | ~30 min |
| 2 | **P1 ABX Stimulus Package:** Larynx Min/Max paired samples (3 contexts x multiple groups) + objective distinguishability proxy; human listening sign-off deferred (consistent with prior decisions), does not block subsequent steps | ~15 min |
| 3 | **D1 Training:** GradNorm-lite 3000 steps (~4.5 hours, run overnight) | ~4.5 hours |
| 4 | **D2/D3 Verification:** Six-dimensional identity (>= 0.95 all dims), Airflow marginal >= 0.5, Tension >= 0.75, MOSNet recorded (enhancement layer complete -> run Module D dual-track: > 1.5 and identity >= 0.95) | ~30 min |
| 5 | **Report:** Core 2 verification report + README/P2 checklist sync | — |

**Module A/P3** (Larynx Warp) and **Module C** remain in conditional suspended state pending ABX results.

**Resources:** 32GB memory sufficient (peak ~3GB); total compute ~5.5–6 hours (training 4.5 hours overnight), completable within 1 business day.

---

## 10. Risk Register

| Risk | Severity | Mitigation |
|:-----|:---------|:-----------|
| Larynx warp breaks monotonicity | High | Use only monotonic functions (exponential, constrained spline); ABX validation first; numerical monotonicity check |
| RMS normalizer introduces pumping artifacts | Medium | Cycle-aware design; G_max clamping; verify no audible pumping in edge cases |
| Post-stage gain removal creates transient discontinuity | Medium | Smooth gain transition ramp (10–20 ms attack) when removing Core 1 post-stage gain |
| Enhancement layer adds artifacts | Medium | Fixed architecture (no backprop); < 20 params; grid-search tuning only |
| MOSNet improvement at cost of control precision | High | Dual-track acceptance; immediate rollback if identity drops below 0.95 |
| FIM estimation stochasticity breaks debugging | Medium | Module C deferred; deterministic GradNorm-lite as baseline |

---

## 11. Summary

The revised Core 2 proposal (v2) incorporates all third-party review corrections:

1. **Corrected diagnostic evidence** — Removed the retracted \"partial correlation = 0.909 (n=8)\" reference; replaced with the verified n=40 data (r = 0.113) and the correct controlled-scan r = 0.975 / 0.08 dB/oct characterization
2. **Resolved Module B / Core 1 gain conflict** — RMS normalizer (pre-tanh) replaces the ad-hoc post-stage gain; peak protection (G_max) prevents tanh saturation; single-airflow-pathway principle enforced
3. **Calibrated guardrail thresholds** — Tension centroid partial correlation guardrail set to >= 0.75 (not >= 0.80), respecting the Core 1 baseline of 0.776
4. **Added Enhancement Layer design** — Module D now includes a concrete differentiable post-filter specification (formant shelf + breath noise + light compression, < 20 parameters, fully differentiable, no black-box networks)

The proposal shifts from a \"manifold-theory-driven mathematical experiment\" to a **\"physics-decoupling-first engineering fix\"**:

- No blind manifold stretching — ABX validation precedes any architectural warping
- Loudness orthogonalization as the anchor — the highest-value engineering action, directly resolving Airflow 0.348 -> >= 0.5
- Strict guardrails on legacy metrics — Phase 1.x control precision (verified over 6 sub-stages, hundreds of experiments) must not regress
- Enhancement layer as a fixed, interpretable post-processor — no black-box neural networks, < 20 parameters, fully differentiable
- Perceptual loss as fallback, not primary path — deferred until simpler interventions prove insufficient

**Immediate Next Action:** Proceed with P0 (Loudness Orthogonalization) implementation and prepare P1 (ABX test) audio samples.
