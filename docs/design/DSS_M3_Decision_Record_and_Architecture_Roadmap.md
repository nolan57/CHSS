# DSS Phase 2.5 — Decision Record & M3 Architecture Roadmap (v1.2)

**Date:** 2026-09-05  
**Status:** Approved (Revised v1.2 — Post-Review)  
**Owner:** DSS Core Team  
**Reference:** Core 2 Report (Section 8 Correction), A9/A10 Axioms, Strategic Review v1.1  

---

## 1. Executive Summary & Strategic Pivot

### 1.1 The "Bad News" as a Strategic Asset

The correction of the Core 2 verification result (MOSNet 2.52 → −1.43) is formally accepted. This is not a failure of execution, but a revelation of a fundamental truth: **The "Training Dynamics Curse" (Axiom A10).**

### 1.2 The Decision: Layered Architecture

We formally reject the pursuit of high-fidelity audio generation within the pure DSP control layer.

- **Decision:** Adopt a **Layered Architecture**.
- **Control Layer (Current DSP Engine):** Sole focus is **Controllability** (6D Identity ≥ 0.99). Status: **Frozen/Validated**.
- **Rendering Layer (New Module):** Sole focus is **Perceptual Quality** (Naturalness). To be implemented via Neural Vocoders.

### 1.3 M3 Objective

M3 is no longer about "improving the engine." It is about **packaging the engine**. The goal is to solidify the Control Layer into a robust, standard-compliant "Sheet Music Generator" and define the interface for the Rendering Layer.

**M3 Success Criteria:** The team psychologically accepts "the control layer is good enough." A10 is not only a technical constraint but a psychological one — the Hard Freeze must be respected at the organizational level.

---

## 2. Axiom Formalization (The Theoretical Basis)

### Axiom A9: Post-Filter Unreachability

- **Definition:** In a pure DSP framework constrained by physical modeling, post-filtering cannot recover perceptual naturalness without breaking control identity.
- **Evidence:** 40+ configuration exhaustion search showed control degradation > 15% for any perceptual gain.
- **Status:** Upgraded from hypothesis to controlled experimental conclusion.

### Axiom A10: The Training Dynamics Curse

- **Definition:** In "Pure Physics + MSE Identity" systems, training convergence drives the output distribution toward a **"Mathematically Precise but Perceptually Mechanical"** attractor (Buzziness).
- **Implication:** MOSNet score is inversely correlated with Control Identity in the late stages of training.
- **Constraint:** We cannot optimize for MOSNet within the Control Layer.
- **Formalization:** lim(t→∞) Identity(t) = 1 ⟹ lim(t→∞) MOSNet(t) = Minimum.
- **Status:** Upgraded from experimental phenomenon to project axiom.

---

## 3. Layered Architecture Definition

### 3.1 Layer 1: The Control Core (DSP Engine)

- **Role:** The "Sheet Music Generator".
- **Input:** High-level instructions (Notes, Lyrics, Emotion tags).
- **Output:** High-resolution physical parameter streams (The "Score").
- **KPI:** 6D Identity, Cycle Consistency, Numerical Stability.

### 3.2 Layer 2: The Rendering Core (Neural Vocoder)

- **Role:** The "Singer".
- **Input:** The "Score" (from Layer 1) + Learned Acoustic Priors.
- **Output:** Waveform (Audio).
- **KPI:** SingMOS (primary), MOSNet (secondary, with known bias), Real-time Factor (RTF).

### 3.3 Interface Contract

| Aspect | Requirement |
| :--- | :--- |
| **Direction** | Control → Rendering (unidirectional) |
| **Parameter Set** | f0, airflow, tension, larynx_height, breathiness (6D) |
| **Frame Rate** | 24kHz sample rate, 1024-sample frames |
| **Alignment** | ±1 sample timestamp precision |
| **Confidence** | `control_confidence` field per frame (0.0–1.0) |

---

## 4. M3 Roadmap: "Freezing the Control"

**Crucial Principle:** M3 success is defined by **API stability**, not sound quality improvement. We must avoid the "Control Perfectionism Trap."

### M3.1: Robustness & Boundary Verification

*Goal: Ensure the "Sheet Music" is valid even in extreme musical contexts.*

| ID | Test Case | Success Criteria | Note |
| :--- | :--- | :--- | :--- |
| **TC-01** | **Extreme Pitch** (C2-C6 jumps) | Identity Gain ≥ 0.98 | Verify no parameter explosion. |
| **TC-02** | **Rapid Glissando** | Identity Gain ≥ 0.95 | Verify phase continuity. |
| **TC-03** | **Fast Vibrato** (>6Hz) | Envelope stability | Verify Larynx/Airflow decoupling. |
| **TC-04** | **Long Duration** (>30s) | No memory leak/drift | Numerical stability check. |
| **TC-05** | **Perceptual Control Group** | **MOSNet Monitoring** | Record MOSNet drop. If Identity holds but MOSNet drops, **this is EXPECTED**, not a failure. |

### M3.2: Decoupling Verification (The "Monotonicity" Test)

*Goal: Ensure the "Score" instructions are independent.*

- **Method:** Sweep one parameter (e.g., Tension 0→1) while holding others constant.
- **Metric:** The output parameter trajectory must be monotonic and linear (R² > 0.95).
- **Fail Condition:** If changing Tension causes F0 jitter > 1 cent, the test fails.

### M3.3: API Standardization (The Interface)

*The Control Layer output specification for the Rendering Layer.*

**Data Structure (JSON/Binary Schema):**

```json
{
  "meta": {
    "sample_rate": 24000,
    "frame_size": 1024,
    "timestamp_alignment": "sample_exact",
    "schema_version": "v1.0"
  },
  "frames": [
    {
      "t": 0.000,
      "params": {
        "f0": 440.0,
        "airflow": 0.85,
        "tension": 0.40,
        "larynx_height": 0.10,
        "breathiness": 0.05
      },
      "control_confidence": 0.98
    }
  ]
}
```

**`control_confidence` Field — Calculation Method:**

The `control_confidence` value quantifies how well the generated parameters lie within the training distribution manifold. Two equivalent computation strategies are defined:

- **Method A (Mahalanobis Distance):**
  ```
  control_confidence = exp(-0.5 * D_M^2)
  where D_M^2 = (p - μ)^T Σ^(-1) (p - μ)
  μ, Σ = mean and covariance of training distribution
  ```
- **Method B (Per-Dimension KDE — recommended for non-Gaussian distributions):**
  ```
  control_confidence = ∏_dim min( pdf_kernel(p_dim) / max_training_pdf(p_dim) , 1.0 )
  ```

The Rendering Layer should use `control_confidence` to decide between "normal rendering" (confidence > 0.8) and "conservative rendering" (confidence ≤ 0.8), e.g., by attenuating extreme parameter excursions.

**Alignment:** Timestamps must be aligned to ±1 sample to prevent phase artifacts in the Vocoder.

### M3.4: The "Hard Freeze"

- **Action:** Tag the Control Layer codebase as `v1.0-Control-Core` in the version control system.
- **Branch Protection:** Enable branch protection rules — no direct pushes to main; all changes require PR + CI pass + VP approval.
- **Rule:** No further code changes allowed for "sound quality" reasons. Only bug fixes (crashes, NaNs, overflow) permitted.
- **Change Control:** Any "quality" tweak requires **VP (Vice President of Engineering) written approval**. The request must document:
  1. The specific A10 risk being mitigated.
  2. The expected MOSNet/Identity trade-off.
  3. The rollback plan if the change worsens either metric.
- **Boundary Definition:** "Maintenance" (crash/NaN/overflow fixes) ≠ "Optimization" (sound quality tweaks). This distinction is enforced by the VP approval gate.

---

## 5. Rendering Layer Strategy (Future Work)

### 5.1 Technology Selection Criteria

| Candidate | Type | Inference | Conditioning | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **HiFi-GAN v2** | GAN-based | Deterministic | Strong (conditioned on mel + params) | **Preferred** |
| **BigVGAN** | GAN-based | Deterministic | Strong | **Preferred** |
| **Diffusion Vocoder** | Diffusion | Stochastic (slow) | Moderate | **Rejected** (too slow for real-time teaching) |
| **Pure GAN (no condition)** | GAN-based | Deterministic | Weak | **Rejected** (no control integration) |

**Selection Principle:** Prefer **conditional vocoders** (HiFi-GAN v2 / BigVGAN) over end-to-end generative models. The rendering layer must be **deterministic** (no stochastic sampling) to preserve DSS debuggability.

### 5.2 The "No Re-Coupling" Constraint

The Rendering Layer must not destroy the decoupling achieved by the Control Layer. This is the **architectural risk #1** for the layered system.

**Monotonicity Verification Protocol:**

1. Feed the Vocoder a linear sweep of `Tension` (0.0 → 1.0) in 20 equal steps, holding all other 5 parameters constant.
2. Compute the Mel-Spectrogram centroid for each step.
3. **Pass Criteria:**
   - **Spearman rank correlation** between Tension input and output centroid ≥ **0.95**.
   - **Local non-monotonic points** ≤ **5%** of total steps (tolerated due to spectral leakage from analysis window).
4. **Fail Consequence:** If the Vocoder fails this test, it is rejected — the model is "re-coupling" the physics and must be retrained or replaced.

**Extension:** This protocol must be run for all 6 control dimensions (F0, Airflow, Tension, Larynx, Breathiness, plus one derived dimension), each swept independently.

### 5.3 Data Strategy

- **Problem:** Lack of "Natural Singing + 6D Control Params" paired data. The 6D control parameter space is a **custom semantic space** (airflow, tension, larynx, etc.) inconsistent with any public dataset's parameter space.

- **Solution 1 — Synthetic Pairing (Gold Standard):**
  - Use Control Layer to generate parameter sequences → Record Professional Singer mimicking these parameters (Human-in-the-loop).
  - **Feasibility:** Medium. High cost but high quality.
  - **Role:** Build the "Golden Set" for final validation.

- **Solution 2 — Unsupervised Mapping (Fast Start):**
  - Train a mapper from `Mel-Spec` to `6D Params` using large-scale singing datasets (OpenSinger, M4Singer), treating 6D Params as a bottleneck representation.
  - **Feasibility:** High. Can start immediately without waiting for M3 end.
  - **Mapping Ambiguity Risk:** A single mel-spectrogram may correspond to multiple 6D parameter combinations (especially larynx and tension in certain frequency regions producing similar spectral effects). This creates **conditional distribution multimodality** during rendering layer training.
  - **Mitigation — Identifiability Constraint:** The 6D → mel-spec mapping must be **injective** (single-valued) or at least **locally invertible**. If during training multiple 6D points are found to map to the same mel-spec, the redundant dimension must be flagged in M3.2 and either removed or merged.

- **Recommendation:** **Prioritize Solution 2** to start immediately (can leverage OpenSinger now). Run Solution 1 in parallel on a small scale for golden-set validation.

### 5.4 Perception Metrics

| Metric | Role | Notes |
| :--- | :--- | :--- |
| **SingMOS** (or custom SVS classifier) | **Primary** | Singing-specific quality metric; avoids MOSNet's bias against singing. |
| **MOSNet** | Secondary (reference) | Trained on natural speech; known bias against singing (e.g., dark pure tone 2.55 vs. bright buzz < 1.1). |
| **Identity Gain (post-rendering)** | Control metric | Must remain ≥ 0.95 after rendering; verifies rendering layer does not distort control parameters. |

**Recommendation:** Evaluate existing open-source SingMOS implementations (e.g., discriminator from DiffSinger) or train a simple binary classifier (natural vs. synthetic singing) as the primary rendering-layer acceptance metric.

---

## 6. End-to-End Fine-Tuning Protocol (Future, Soft-Layer)

*This section defines the governance for any future soft-layer fine-tuning that spans both Control and Rendering layers.*

### 6.1 A10 Compliance Monitoring

Any end-to-end fine-tuning must respect A10 — the Control Layer must not drift back toward the "mechanical buzz" attractor.

**Monitoring Protocol:**

| Check | Frequency | Threshold | Action |
| :--- | :--- | :--- | :--- |
| **Average Spectral Centroid** (Control Layer output) | Every 100 steps | Monotonic increase → alert | If centroid rises monotonically AND SingMOS drops → trigger **A10 Alarm** |
| **6D Identity Gain** | Every 100 steps | Drop > 0.02 from baseline | Trigger rollback to last checkpoint |
| **SingMOS** | Every 100 steps | Drop > 0.1 from baseline | Trigger rollback to last checkpoint |

### 6.2 Auto-Rollback Rule

If an **A10 Alarm** is triggered:
1. Immediately pause fine-tuning.
2. Roll back to the last checkpoint that passed both Identity ≥ 0.95 and SingMOS ≥ baseline.
3. File a post-mortem documenting which dimension drifted and why.
4. Require VP approval before resuming.

### 6.3 Identifiability Constraint in Fine-Tuning

If fine-tuning reveals that certain 6D dimensions are redundant (multiple points map to similar acoustic output), those dimensions must be:
- Flagged in the M3.2 decoupling report.
- Either merged into a single effective dimension or explicitly marked as "non-independent" in the API schema.

---

## 7. Risk Assessment

| Risk | Probability | Impact | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Control Perfectionism** | High | High | **Hard Freeze (M3.4) + VP approval gate.** Any "quality" tweak requires VP written approval with A10 risk analysis. |
| **Rendering Re-Coupling** | Medium | High | **Monotonicity Verification Protocol** (Spearman ≥ 0.95, ≤5% local violations). Failing vocoder is rejected. |
| **Data Scarcity** | High | Medium | Start Solution 2 (Unsupervised Mapping) immediately. Don't wait for M3 end. |
| **Mapping Ambiguity** | Medium | Medium | **Identifiability constraint:** 6D→mel mapping must be injective/local-invertible. Redundant dimensions flagged in M3.2. |
| **MOSNet Bias** | Medium | Low | Adopt **SingMOS** or custom SVS classifier as primary metric. MOSNet kept as secondary reference only. |
| **End-to-End Fine-Tuning Drift** | Medium | Medium | **A10 Monitoring Protocol** (spectral centroid + SingMOS tracking + auto-rollback). |
| **Rendering Latency** | Medium | Medium | Prefer deterministic vocoders (HiFi-GAN/BigVGAN) over diffusion for real-time teaching. |

---

## 8. Verification Execution List

### Phase 1: Control Layer Validation

- [ ] **TC-01 (Pitch Extremes):** Pass/Fail
- [ ] **TC-02 (Glissando):** Pass/Fail
- [ ] **TC-03 (Vibrato):** Pass/Fail
- [ ] **Decoupling Test (Tension vs F0):** Pass/Fail
- [ ] **Decoupling Test (Airflow vs Larynx):** Pass/Fail
- [ ] **API Schema Validation:** Pass/Fail
- [ ] **Confidence Score Calibration (KDE/Mahalanobis):** Pass/Fail
- [ ] **Numerical Stability (Long-run):** Pass/Fail
- [ ] **MOSNet Baseline Record:** (Expected < -1.0)
- [ ] **Code Freeze v1.0 — Tag `v1.0-Control-Core`:** Executed
- [ ] **Branch Protection Enabled:** Confirmed
- [ ] **VP Change Control Policy Documented:** Published

### Phase 2: Rendering Layer Prep

- [ ] **Vocoder Candidate Selection:** (HiFi-GAN v2 vs BigVGAN)
- [ ] **Dataset Pipeline Setup:** (Solution 2: Unsupervised Mapping from OpenSinger)
- [ ] **Golden Set Collection (Solution 1):** In Progress
- [ ] **Monotonicity Test Script (6D sweep):** Ready
- [ ] **Interface Integration Test:** Pass/Fail
- [ ] **SingMOS Evaluation Pipeline:** Ready

### Phase 3: End-to-End (Future)

- [ ] **A10 Monitoring Protocol Implemented:** Ready
- [ ] **Auto-Rollback Mechanism Tested:** Pass/Fail
- [ ] **Identifiability Constraint Checked:** Pass/Fail

---

## 9. Decision Matrix

| Option | Content | Cost / Risk | Evaluation |
| :--- | :--- | :--- | :--- |
| **(a)** | **Layered Architecture:** DSP engine as Control Layer, audio rendering delegated to future Rendering Layer. | None (strategic alignment) | **✅ Adopted** — Returns to "teaching/singing instruction" core objective, leverages DSP's absolute advantage in controllability. |
| **(b)** | Authorize Neural Enhancer/Vocoder as part of Control Layer. | Violates non-black-box constraint; GPU dependency. | **⏸️ Shelved** — This is the future "Rendering Layer" technology choice, not part of current DSP Control Layer development. |
| **(c)** | Continue exploring quality limits within DSP. | Wasted resources (A10 proven). | **❌ Rejected** — A10 axiom proves this path is a dead end. |
| **(d)** | Stochastic excitation (M3.1 PyTorch implementation). | Moderate effort; uncertain ROI under A10. | **⏸️ Shelved** — May be revisited as a rendering-layer technique, not a control-layer fix. |

---

## 10. Appendix

### A9 Constraint Summary

- **Statement:** For "harmonic buzz + dual-resonance" synthetic timbres, the MOSNet score gap is determined by the timbre distribution itself (missing excitation micro-structure, formant dynamics, and noise textures). Any sample-by-sample static DSP post-filtering cannot bridge this gap.
- **Evidence:** 40+ DSP configurations evaluated via coordinate descent; all resulted in MOSNet degradation and control observability collapse.
- **Status:** Active constraint.

### A10 Axiom Summary

- **Statement:** In pure DSP synthesis frameworks, MOSNet score and model control identity (congruence) are fundamentally in conflict. Training drives the model to converge toward a mathematically "precise" but perceptually "mechanical" buzz attractor, causing MOSNet scores to monotonically degrade with training progress.
- **Formalization:** lim(t→∞) Identity(t) = 1 ⟹ lim(t→∞) MOSNet(t) = Minimum.
- **Status:** Active axiom.

### Search Logs Archive

- `enhancement_params.json` — Enhanced layer parameter search results.
- MOSNet evaluation history — Archived in `/docs/phase2.5_search_logs/`.

### Version History

| Version | Date | Author | Change |
| :--- | :--- | :--- | :--- |
| v1.0 | 2026-09-05 | DSS Core Team | Initial layered architecture decision; M3 roadmap defined. |
| v1.1 | 2026-09-05 | DSS Core Team | Revised based on strategic review: added monotonicity verification, control_confidence field, risk matrix updates. |
| **v1.2** | **2026-09-05** | **DSS Core Team** | **Post-review revision: Added Hard Freeze VP approval process, quantified Monotonicity Protocol (Spearman ≥ 0.95), control_confidence calculation (Mahalanobis/KDE), mapping ambiguity risk + identifiability constraint, end-to-end A10 monitoring protocol with auto-rollback, SingMOS as primary metric, updated risk matrix (7 items), branch protection requirements.** |

---

*Document generated based on the review of Core 2 Report, Strategic Pivot Decision, and Third-Party Review v1.1.*
