# Phase 2.0 Exploration Checklist (CPU-Limited-Resources Edition)

> **Version**: v1.0  
> **Applicable environment**: pure CPU, no GPU  
> **Design philosophy**: fast verification, divide & conquer, incremental integration, fail fast  
> **Total cycle estimate**: 8–10 weeks (conservative)

---

## 1. Design Philosophy & Strategy

### 1.1 Core Principles

Under CPU-limited-resource constraints, Phase 2.0's execution strategy shifts from "full-frontal assault" to "precise reconnaissance". Each principle corresponds to a specific engineering constraint:

| Principle | Meaning | Engineering constraint |
|------|------|----------|
| **Fail Fast** | every experiment must give a clear conclusion within 24 hours; forbids going >48 hours without a check | single-experiment cap 48 hours; auto-terminate on timeout |
| **Divide & Conquer** | the three modules (vocal-tract dynamics, enhancement layer, Airflow optimization) are fully decoupled; validate independently before integrating | forbids integrating multiple modules during the Spike phase |
| **Minimum Viable Experiment (MVE)** | each experiment uses minimal model scale (1/4 params), minimal steps (300–1000), minimal dataset (1 hour) | model hidden_dim ≤ 64, steps ≤ 1000 |
| **Hypothesis-Driven** | each experiment must explicitly state the "hypothesis to verify" and "falsification condition" | no hypothesis, no experiment |
| **Incremental** | introduce only one new module at a time, ensuring each step's improvement is attributable | integration phase adds one module at a time |

### 1.2 Overall Roadmap Overview

| Stage | ID | Goal | Est. time (CPU) | Output |
|------|------|------|---------------|------|
| **Pre-Flight** | Week 1 | pre-validation and baseline confirmation | 1 week | baseline timing report + Airflow root-cause diagnosis |
| **Spike-1** | Week 2–3 | differentiable vocal-tract-module feasibility verification | 1–2 weeks | vocal-tract-module selection conclusion |
| **Spike-2** | Week 3–4 | perceptual enhancement-layer feasibility verification | 1–2 weeks | enhancement-layer selection conclusion |
| **Spike-3** | Week 2 (parallel) | Airflow root-cause confirmation and lightweight optimization | 1 week | Airflow root-cause report |
| **Integration** | Week 5–7 | incremental integration verification | 2–3 weeks | integrated-system verification report |
| **Final** | Week 8–10 | final acceptance and report | 1–2 weeks | Phase 2.0 technical report |

---

## 2. Pre-Flight: Pre-Validation (Week 1)

### Task PF-01: Baseline Reproducibility & Timing

**Goal**: confirm the Phase 1.5 code's runtime and resource usage in the current environment, providing a time baseline for subsequent experiments.

**Experiment config**:
- Data: 1 hour (uniformly sampled from the 3–5-hour dataset)
- Model: Phase 1.5 full architecture
- Training: 3000 steps, GradNorm-lite
- Monitoring: timing every 100 steps + CPU utilization + memory usage

**Output**:
- baseline timing report (per-100-step time, 3000-step total time, CPU utilization)
- resource-usage curve plots

**Decision gate**:
- PASS: 3000 steps ≤ 12 hours → estimate subsequent experiments on this baseline
- WARN: 3000 steps in 12–24 hours → halve subsequent step counts or reduce data volume
- FAIL: 3000 steps > 24 hours → must optimize the training code or reduce model scale

---

### Task PF-02: Airflow Gradient Diagnostics (2 hours)

**Goal**: confirm the root cause of the 0.58 Airflow gain — gradient conflict or physical-mapping problem.

**Experiment config**:
- insert gradient-norm monitoring into the Phase 1.5 code (record each head's gradient L2 norm each step)
- train only 500 steps

**Output**:
- per-head gradient-norm time-series plots
- gradient cosine-similarity matrix (Airflow vs other heads)

**Decision gate**:
- if the Airflow gradient norm is far smaller than the other heads (< 20%) and the cosine similarity is mostly negative → **gradient conflict**, proceed with the PCGrad approach
- if the Airflow gradient norm is comparable to the other heads → **physical-mapping problem**, need to modify the mapping function; optimizer approaches are ineffective
- if the Airflow gradient norm is moderate (20–50%) → **mixed problem**, try PCGrad first; if ineffective, change the mapping

---

### Task PF-03: Small-Dataset Preparation (1 day)

**Goal**: prepare 1 hour of high-quality data for exploratory experiments, ensuring even coverage of the 6D control space.

**Experiment config**:
- sample 1 hour from the 3–5-hour dataset
- validation set: 100 items (evenly covering the 6D space)
- data augmentation: keep only phase-preserving augmentation (e.g., time-stretch), no change to acoustic characteristics

**Output**:
- 1-hour training set (.wav + labels)
- 100-item validation set
- data statistics report (per-dimension distribution histograms)

---

## 3. Spike-1: Differentiable Vocal-Tract-Module Verification (Week 2–3)

> **Design philosophy**: start from low-dimensional subspace fitting, pursue differentiable dynamic evolution under physical constraints, refuse to blindly increase parameter scale.  
> **DSS compatibility check**: all approaches must remain end-to-end differentiable and deterministic, allow module-by-module gradient checks, and comply with A6 single-pathway ownership.

### Experiment S1-01: Time-Varying LPC Feasibility Verification (48 hours)

**Hypothesis to verify**: differentiable time-varying LPC can be trained stably on small-scale data, and the F0 fitting error improves >5% relative to the static-LPC baseline.

**Experiment config**:
- model: 2-layer MLP (hidden=64) predicting per-frame reflection coefficients k_i
- stability constraint: softplus + scaling to ensure |k_i| < 1
- data: 1 hour
- steps: 500
- optimizer: Adam (lr=1e-3) + GradNorm-lite (Alpha=1.5)
- batch size: 16
- environment: CPU

**Verification metrics**:
| Metric | Pass criterion | Measurement |
|------|---------|---------|
| training loss convergence | drop > 20% (relative to baseline) | record every 100 steps |
| LPC coefficient stability | |k_i| < 1 ratio > 99% | count every 100 steps |
| F0 fitting error | relative to static LPC, improve > 5% | compare on validation set |
| single-step inference time | < 5ms (24kHz, 1-second audio) | average over 100 runs |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | loss converges + stability > 99% + F0 improvement > 5% | enter integration stage |
| **WARN** | loss converges but stability 95–99% | strengthen regularization (e.g., k_i L2 constraint); tune 1 more round |
| **FAIL** | loss does not converge or stability < 95% | abandon time-varying LPC; skip S1-02 |

---

### Experiment S1-02: State-Space-Model (SSM) Feasibility Verification (48 hours)

**Trigger condition**: executed only when S1-01's result is WARN or FAIL.

**Hypothesis to verify**: the state-space model can be trained on small-scale data and can capture vocal-tract dynamics.

**Experiment config**:
- model: SSM (state_dim=8, 2 layers), bilinear-transform discretization
- data: 1 hour
- steps: 500
- optimizer: Adam (lr=1e-3) + GradNorm-lite
- regularization: state-matrix L2 constraint + dropout(0.1)

**Verification metrics**:
| Metric | Pass criterion |
|------|---------|
| training loss convergence | drop > 15% |
| state-matrix stability | eigenvalues' modulus < 1 ratio > 99% |
| overfitting detection | train/val loss gap < 10% |
| single-step inference time | < 10ms |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | loss converges + stability satisfied + no overfitting | enter integration stage |
| **WARN** | loss converges but overfitting | increase regularization, run 200 more steps |
| **FAIL** | no convergence or severe overfitting | abandon SSM, enter S1-03 |

---

### Experiment S1-03: Waveguide-Mesh Concept Verification (24 hours, purely exploratory)

**Trigger condition**: executed when both S1-01 and S1-02 FAIL (very low probability).

**Hypothesis to verify**: a 1D delay-line network's compute graph is feasible at 24kHz (no expectation of producing a usable model).

**Experiment config**:
- model: 1D delay line (64 delay units), neural network controlling scattering coefficients
- data: 0.5 hour
- steps: 100
- optimizer: Adam (lr=1e-3)

**Verification metrics**:
| Metric | Pass criterion |
|------|---------|
| training stability | 100 steps without crashing or NaN |
| per-step time | < 6 hours (otherwise abandon) |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | 100 steps < 2 hours and stable | mark as "future exploration", not on the main path |
| **FAIL** | 100 steps > 6 hours or crash | thoroughly abandon the waveguide mesh |

---

## 4. Spike-2: Perceptual Enhancement-Layer Verification (Week 3–4)

> **Design philosophy**: the enhancement layer must be an interpretable, invertible physical compensator; black-box generative models that break determinism are strictly forbidden.  
> **DSS compatibility check**: all approaches must remain end-to-end differentiable and deterministic, allow module-by-module gradient checks, and comply with A6 single-pathway ownership.

### Experiment S2-01: HNR Reshaping Feasibility Verification (24 hours)

**Hypothesis to verify**: frequency-domain HNR reshaping can raise the MOSNet score without breaking control accuracy.

**Experiment config**:
- model: lightweight frequency-domain filter (1 layer, 128-dim, learnable smooth envelope)
- input: Phase 1.5 baseline output spectrum (Mel-spectrogram)
- output: corrected spectrum → iSTFT + Overlap-Add back to waveform
- data: 1 hour
- steps: 300
- optimizer: Adam (lr=5e-4) + GradNorm-lite
- loss function: L1 spectral distance + MOSNet perceptual loss (if available)

**Verification metrics**:
| Metric | Pass criterion | Measurement |
|------|---------|---------|
| MOSNet change | improvement > 0.2 relative to baseline | validation-set evaluation |
| Tension control accuracy | partial-correlation drop < 0.03 | compare to Spike-pre baseline |
| Larynx control accuracy | partial-correlation drop < 0.03 | same as above |
| F0 control accuracy | \|r\| drop < 0.02 | same as above |
| spectral reconstruction error | L1 < 0.1 | frequency-domain comparison |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | MOSNet improvement > 0.2 and all 5D drops < threshold | enter integration stage |
| **WARN** | MOSNet improves but some 5D drop slightly exceeds threshold | increase 5D-protection loss weight; run 100 more steps |
| **FAIL** | no MOSNet improvement or severe 5D regression | abandon HNR reshaping |

---

### Experiment S2-02: Neural Post-Filter Feasibility Verification (24 hours)

**Trigger condition**: run in parallel with S2-01 (does not depend on S2-01's result).

**Hypothesis to verify**: a very shallow causal convolution can compensate for the "unnaturalness" of DSP timbre.

**Experiment config**:
- model: causal convolution (2 layers, 32 channels each, kernel=3), total params < 5k
- input: DSP synthesized waveform + instantaneous features (F0, energy)
- output: sample-wise waveform correction (added to the input waveform)
- data: 1 hour
- steps: 300
- optimizer: Adam (lr=5e-4) + GradNorm-lite

**Verification metrics**: same as S2-01.

**Decision gate**: same as S2-01.

---

### Experiment S2-03: Enhancement-Layer Combination Verification (48 hours)

**Trigger condition**: executed when both S2-01 and S2-02 PASS.

**Hypothesis to verify**: the series combination of HNR reshaping + neural post-filter can further raise MOSNet without causing 5D regression.

**Experiment config**:
- model: HNR reshaping → neural post-filter (series)
- data: 1 hour
- steps: 500
- optimizer: Adam (lr=5e-4) + GradNorm-lite
- loss function: L1 spectral distance + MOSNet loss + 5D-protection loss

**Verification metrics**:
| Metric | Pass criterion |
|------|---------|
| MOSNet | > 1.0 (exit the inaudible region) |
| core 5D protection | all 5D drops < 0.05 |
| perceptual evaluation | informal listening with no severe artifacts |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | MOSNet > 1.0 and 5D protection passes | enter integration stage |
| **WARN** | MOSNet > 0.8 but < 1.0 | increase training steps or adjust loss weights |
| **FAIL** | MOSNet < 0.8 or severe 5D regression | roll back to the best single enhancement layer (S2-01 or S2-02) |

---

## 5. Spike-3: Airflow Root-Cause Analysis & Lightweight Optimization (Week 2, parallel with Spike-1)

### Experiment S3-01: Root-Cause Confirmation (2 hours)

**Note**: same as PF-02; independently numbered here.

**Decision branch**:
| Root cause | Follow-up approach |
|------|---------|
| gradient conflict | proceed with S3-02 approach A (PCGrad) |
| weak physical mapping | proceed with S3-02 approach B (modify the mapping function) |
| mixed problem | try PCGrad first; if ineffective, change the mapping |

---

### Experiment S3-02: Lightweight Optimization Verification (24 hours)

**Approach A (PCGrad)**:
- config: replace GradNorm-lite with PCGrad, projecting gradients only for the Airflow head
- data: 1 hour, steps: 500
- verification metric: Airflow gain improvement > 0.1 (from 0.58 to 0.68+)

**Approach B (mapping-function modification)**:
- config: modify the airflow→RMS mapping function (add nonlinearity, e.g., softplus + learnable scaling)
- data: 1 hour, steps: 500
- verification metric: Airflow gain improvement > 0.1

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | Airflow gain improvement > 0.1 and no core-5D regression | bring the successful approach to the integration stage |
| **WARN** | Airflow gain improvement 0.05–0.1 | mark as "partially effective"; retain in integration but lower priority |
| **FAIL** | no Airflow gain improvement or 5D regression | defer Airflow optimization to Phase 2.1+ |

---

## 6. Incremental Integration Verification (Week 5–7)

> **Core principle**: introduce only one new module at a time, ensuring each step's improvement is attributable. Any step triggering the "core 5D protection gates" must be halted immediately.

### Integration Experiment I-01: Vocal-Tract Dynamics + Baseline (48 hours)

**Goal**: integrate the Spike-1-passed vocal-tract module into the Phase 1.5 baseline, verifying that existing control accuracy is not broken.

**Config**:
- baseline: Phase 1.5 full architecture
- new: Spike-1-passed vocal-tract module (time-varying LPC or SSM)
- data: 1 hour (validate on small data first; if it passes, retrain on full data)
- steps: 1000
- optimizer: Adam + GradNorm-lite

**Core 5D protection gates (hard constraint)**:
| Dimension | Baseline value | Guardline | Measurement |
|------|--------|--------|---------|
| F0 | |r| ≥ 0.995 | must not drop below 0.95 | validation-set partial correlation |
| Tension | partial correlation ≥ 0.837 | must not drop below 0.80 | Envelope Centroid |
| Larynx | partial correlation ≥ 0.909 | must not drop below 0.85 | Envelope Slope |
| Omega | |r| ≥ 1.00 | must not drop below 0.95 | formant tracking |
| Attack | |r| ≥ 1.00 | must not drop below 0.95 | envelope fitting |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | all 5D protection gates pass | enter I-02 |
| **HALT** | any 5D touches its guardline | halt immediately, record the degradation cause, roll back to the Phase 1.5 baseline |

---

### Integration Experiment I-02: Vocal-Tract Dynamics + Enhancement Layer (72 hours)

**Goal**: integrate the Spike-2-passed enhancement layer on top of I-01, verifying MOSNet improvement without breaking control accuracy.

**Config**:
- baseline: the I-01-passed model
- new: Spike-2-passed enhancement layer (HNR/post-filter/combination)
- data: 1 hour
- steps: 1000
- loss function: L1 spectral distance + MOSNet loss + 5D-protection loss (weight=10)

**Verification metrics**:
| Metric | Pass criterion |
|------|---------|
| MOSNet | > 1.0 (Alpha target) |
| core 5D protection | all 5D drops < 0.05 (relative to I-01) |
| spectral distance | improvement > 3dB relative to baseline |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | MOSNet > 1.0 and 5D protection passes | enter I-03 |
| **WARN** | MOSNet 0.8–1.0 | increase training steps or adjust loss weights |
| **HALT** | any 5D drop > 0.05 | halt immediately, check for enhancement-layer gradient pollution |

---

### Integration Experiment I-03: Complete System (72 hours)

**Goal**: integrate the Spike-3-passed Airflow-optimization approach on top of I-02, verifying the full 6D system.

**Config**:
- baseline: the I-02-passed model
- new: Spike-3-passed Airflow-optimization approach
- data: 1 hour
- steps: 1000
- optimizer: GradNorm-lite (or PCGrad, depending on Spike-3 conclusion)

**Verification metrics**:
| Metric | Pass criterion |
|------|---------|
| MOSNet | > 1.5 (Beta target) |
| core 5D protection | all 5D drops < 0.05 (relative to I-02) |
| Airflow gain | ≥ 0.65 (improved from 0.58) |
| all 6D control | all dimensions \|r\| ≥ 0.90 |

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | all metrics pass | enter Final stage |
| **WARN** | MOSNet 1.0–1.5 or Airflow gain 0.60–0.65 | increase training steps (full data) |
| **HALT** | core 5D regression or Airflow gain < 0.55 | halt, roll back to I-02 (without Airflow optimization) |

---

## 7. Final Acceptance (Week 8–10)

### Task F-01: Full-Data Retraining (72 hours)

**Goal**: retrain the I-03-passed config on the full dataset (3–5 hours), verifying scalability.

**Config**:
- model: the I-03-passed architecture
- data: full (3–5 hours)
- steps: 3000 (or until MOSNet converges)
- optimizer: GradNorm-lite (or PCGrad)

**Acceptance metrics**:
| Stage | MOSNet target | Core 5D protection | Airflow |
|------|-----------|-----------|---------|
| Alpha | > 1.0 | F0≥0.95, Tension≥0.80, Larynx≥0.85 | not required |
| Beta | > 1.5 | same as above + spectral-distance improvement > 5dB | gain ≥ 0.65 |
| Gamma | > 2.0 | same as above + Envelope Slope ≥ 0.90 | gain ≥ 0.70 |

---

### Task F-02: Human-Ear Listening Sign-Off (1 week)

**Goal**: complete Tension-control ABX human listening, confirming that the objective metric is consistent with subjective perception.

**Config**:
- stimulus set: the 21 files under `listen_test/` (Tension scan)
- method: informal ABX listening (3–5 listeners)
- task: distinguish adjacent Tension steps

**Decision gate**:
| Result | Condition | Decision |
|------|------|------|
| **PASS** | accuracy > 90% | objective-proxy verification passed |
| **WARN** | accuracy 70–90% | combine with subjective evaluation for an overall judgment |
| **FAIL** | accuracy < 70% | check the DSP engine's F2 mapping function |

---

### Task F-03: Technical-Report Output

**Output**: Phase 2.0 technical report, including:
- complete records of all Spike experiments (including failed ones)
- detailed integration-experiment results
- final system architecture and hyperparameters
- infeasibility proofs (if any)
- Phase 2.1/3.0 recommendations

---

## 8. Resource Estimation & Timeline

### 8.1 Experiment-Resource Summary Table

| Experiment # | Experiment name | Est. time (CPU) | Priority | Trigger condition |
|---------|---------|---------------|--------|---------|
| PF-01 | baseline reproducibility & timing | 4h | P0 | mandatory |
| PF-02 | Airflow gradient diagnostics | 0.1h | P0 | mandatory |
| PF-03 | small-dataset preparation | 1h | P0 | mandatory |
| S1-01 | time-varying LPC feasibility | 48h | P0 | mandatory |
| S1-02 | SSM feasibility | 48h | P1 | when S1-01 is WARN/FAIL |
| S1-03 | waveguide-mesh concept verification | 24h | P3 | when both S1-01 & S1-02 FAIL |
| S2-01 | HNR reshaping feasibility | 24h | P0 | mandatory (parallel with S1) |
| S2-02 | neural post-filter feasibility | 24h | P1 | mandatory (parallel with S1) |
| S2-03 | enhancement-layer combination verification | 48h | P1 | when both S2-01 & S2-02 PASS |
| S3-01 | Airflow root-cause confirmation | 0.1h | P0 | mandatory (parallel with S1) |
| S3-02 | Airflow lightweight optimization | 24h | P1 | after S3-01 completes |
| I-01 | vocal-tract-dynamics integration | 48h | P0 | after all Spike stages complete |
| I-02 | enhancement-layer integration | 72h | P1 | when I-01 PASSes |
| I-03 | complete-system integration | 72h | P2 | when I-02 PASSes |
| F-01 | full-data retraining | 72h | P0 | when I-03 PASSes |
| F-02 | human-ear listening sign-off | 1 week | P0 | after F-01 completes |
| **Total (optimal path)** | | **~480h** | | **≈ 6–8 weeks** |
| **Total (worst path)** | | **~720h** | | **≈ 8–10 weeks** |

### 8.2 Parallel Strategy

The following experiments can run in parallel to save total time:

| Parallel group | Experiments | Note |
|--------|------|------|
| **Group A** | PF-01 + PF-02 + PF-03 | all pre-flight tasks, completed within 1 week |
| **Group B** | S1-01 + S2-01 + S2-02 + S3-01 + S3-02 | all Spike experiments can run in parallel |
| **Group C** | I-01 + I-02 + I-03 | must run serially (incremental integration) |
| **Group D** | F-01 + F-02 | can partially parallelize |

**Critical path**: PF → S1-01/S2-01/S2-02 → I-01 → I-02 → I-03 → F-01  
**Critical-path total time**: about 4+48+48+48+72+72 = 292h ≈ 4–5 weeks (ideal parallel)  
**With-buffer total time**: 6–8 weeks (conservative)

---

## 9. Risk Matrix

| Risk | Probability | Impact | Mitigation | Trigger signal |
|------|------|------|---------|---------|
| **Baseline-reproduction timeout** | Medium | High | PF-01 runs 500 steps first to estimate total time | 500 steps in PF-01 > 2h |
| **Vocal-tract module non-convergence** | Medium | High | S1-01/S1-02 set explicit FAIL conditions; waveguide mesh marked as an exploration branch | S1-01/02 loss not decreasing |
| **Enhancement layer breaks control accuracy** | High | High | 5D-protection loss weight=10; check 5D metrics every 100 steps | any 5D drop > 0.05 in I-02 |
| **MOSNet cannot improve** | High | High | staged targets (1.0→1.5→2.0); I-02 sets a HALT condition | MOSNet < 0.8 in I-02 |
| **Airflow cannot be optimized** | High | Medium | root-cause analysis first; if it fails, defer to Phase 2.1 | no gain improvement in S3-02 |
| **Insufficient CPU resources** | Medium | High | strictly limit per-experiment steps; use parallel groups | total time > 8 weeks |
| **Enhancement layer introduces artifacts** | Medium | Medium | informal listening checked at every step; limit enhancement-layer complexity | listen-test FAIL in F-02 |

---

## 10. Decision-Gate Overview

### 10.1 Stage-Transition Conditions

| Stage transition | Precondition | Decision |
|---------|---------|------|
| **Pre-Flight → Spike** | PF-01/PF-02/PF-03 all completed | decide the Airflow strategy per PF-02 result |
| **Spike → Integration** | S1-01 PASS (or replaced by S1-02/S1-03); at least 1 of S2-01/S2-02 PASS | record the selection conclusion, enter integration |
| **Integration → Final** | I-01 + I-02 + I-03 all PASS | enter full-data retraining |
| **Final → Complete** | F-01 reaches the Alpha target + F-02 passes | Phase 2.0 acceptance passed |

### 10.2 HALT Rules (immediate-halt conditions)

Any experiment that triggers any of the following conditions must be **immediately halted**, the cause recorded, and rolled back to the last stable checkpoint:

| # | HALT condition | Note |
|------|---------|------|
| 1 | F0 \|r\| drop > 0.05 (relative to previous-stage baseline) | F0 is the core dimension, non-negotiable |
| 2 | Tension partial-correlation drop > 0.05 | control-accuracy protection |
| 3 | Larynx partial-correlation drop > 0.05 | control-accuracy protection |
| 4 | training loss is NaN or Inf | numerical instability |
| 5 | per-step time > 3x expected | resource-waste risk |
| 6 | MOSNet drop > 0.3 (relative to baseline) | perceptual-quality regression |

---

## Appendix A: Phase 1.5 Legacy-Status Overview

| Dimension | Status | Key metric | Note |
|------|------|---------|------|
| F0 | passed | \|r\| = 0.995 | no optimization needed |
| Tension | passed | partial correlation = 0.9996 | no optimization needed |
| Larynx | passed | partial correlation = 1.000 | no optimization needed |
| Omega | passed | \|r\| = 1.000 | no optimization needed |
| Attack | passed | \|r\| = 1.000 | no optimization needed |
| Airflow | open | \|r\| = 0.919, gain = 0.58 | Phase 2.0 priority |
| MOSNet | paused | ~0.53 | Phase 2.0 core target |
| human-ear ABX | untested | — | Phase 2.0 pre-flight task |

---

## Appendix B: Infeasibility-Record Template

When any experiment triggers HALT or fails to reach a stage target, the following template must be filled in:

| Field | Filling instructions |
|------|---------|
| **Experiment #** | e.g., S1-01, I-02 |
| **Triggered-HALT condition** | which metric triggered the halt |
| **Regression details** | baseline value → experiment value (e.g., Tension: 0.837 → 0.78) |
| **Suspected root cause** | hypothesis based on gradient analysis/loss curves/listening |
| **Theoretical falsification** | whether there is a theoretical proof that this approach is infeasible in this scenario |
| **Alternative approach** | whether there is a backup approach to try |
| **Follow-up action** | continue tuning / abandon this approach / defer to a later stage |
| **Lessons learned** | general insights for the DSS framework |

---

## Appendix C: Glossary

| Term | Definition |
|------|------|
| **DSS** | Differentiable Singing Synthesis, a differentiable singing-synthesis framework |
| **GradNorm-lite** | a gradient-normalization strategy that independently normalizes each task head's gradient before summing |
| **PCGrad** | Projected Gradient, projects conflicting gradients onto other heads' normal plane |
| **HNR** | Harmonic-to-Noise Ratio |
| **LPC** | Linear Predictive Coding |
| **SSM** | State Space Model |
| **MOSNet** | a perceptual-quality evaluation network trained on natural speech |
| **LSD** | Log-Spectral Distance |
| **JND** | Just Noticeable Difference |
| **Axiom** | a hard constraint in the DSS axiom system (A4–A8) |
| **Spike** | an exploratory experiment for quickly verifying an approach's feasibility |
| **MVE** | Minimum Viable Experiment |
| **5D** | the five passed control dimensions: F0/Tension/Larynx/Omega/Attack |
| **6D** | 5D + Airflow |
| **HALT** | immediate-halt rule; the experiment must stop when triggered |
