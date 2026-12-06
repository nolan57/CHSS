# DSS Phase 1.5 Execution Specification: Gain Compression Resolution and H2/H1 End-to-End Verification

## 1. Project Background and Problem Statement

The Differentiable Singing Synthesizer (DSS) has successfully completed Phase 0 through Phase 1.4, achieving end-to-end validation for the 2D MVP (F0 + Tension). However, critical bottlenecks remain in control dimension scaling and acoustic parameter mapping. Phase 1.5 is strictly dedicated to resolving these issues before proceeding to Phase 2.0.

### 1.1 Small-Scale Dimension Gain Compression

While the Tension identity demonstrates a high correlation coefficient |r| of approximately 0.93-0.99, the realized gain is severely compressed to only 0.7-0.9. Furthermore, the Larynx gain is critically low at 0.50. The root cause has been identified as the lack of scale-invariance in loss magnitude when utilizing the Adam optimizer combined with global gradient clipping.

### 1.2 H2/H1 End-to-End Validation

Although the physical layer authority has been confirmed at 12.3 dB, the end-to-end mapping has not yet converged. Resolution of this issue requires re-evaluation using deterministic noise and a low-breath subset, strictly contingent upon the successful mitigation of gain compression.

### 1.3 MOSNet Gating (Suspended)

Current MOSNet performance stands at 0.53. Optimization for this metric is officially suspended. The recovery path is deferred to Phase 2.0, which will introduce differentiable vocal tract dynamics and perceptual enhancement layers.

## 2. Baseline Training Configuration (Phase 1.4)

The following hyperparameters serve as the baseline for comparison in Phase 1.5 experiments:

- **Optimizer**: Adam
- **Learning Rate Schedule**: 1e-3 (warmup 100 steps), 1e-4 (main training)
- **Batch Size**: 32
- **Gradient Clipping**: 1.0 (global)
- **Training Steps**: 3000
- **Loss Weights**: Fixed weight for F0; lower bound of 0.3 for all other dimensions
- **Uncertainty Weighting**: Fixed weight for F0 + lower bound of 0.3

## 3. Phase 1.5 Experimental Design

### Experiment 1: Per-head Adam vs Global Adam

**Objective**: Validate whether per-head adaptive learning rates can mitigate gain compression.

**Configuration**:
- Independent Adam parameters (per-head learning rate, per-head beta) for each control dimension.
- Baseline comparison: Global Adam (identical to Phase 1.4).
- Learning Rate Grid: [1e-3, 5e-4, 1e-4] × Warmup [50, 100, 200].
- Training Steps: 5000.
- Batch Size: 32.
- Gradient Clipping: 1.0 (global).

**Acceptance Criteria**:
- **PASS**: H2/H1 gain ≥ 0.80, Jacobian full rank 16/16.
- **WARN**: H2/H1 gain between 0.65 and 0.80, Jacobian full rank.
- **FAIL**: H2/H1 gain < 0.65 OR Jacobian not full rank.

### Experiment 2: GradNorm Adaptive Weighting

**Objective**: Automatically balance loss magnitudes across dimensions using GradNorm.

**Configuration**:
- GradNorm alpha = 1.0 (target exponential decay rate for balance).
- Initial loss weights: Equal weight across all dimensions.
- Learning Rate Schedule: 1e-3 (warmup 100 steps), 1e-4 (main training).
- Training Steps: 5000.
- Batch Size: 32.
- Gradient Clipping: 1.0.

**Acceptance Criteria**:
- **PASS**: All dimension gains ≥ 0.80, loss balanced (loss magnitude difference across dimensions < 2x).
- **WARN**: Partial dimension gains between 0.65 and 0.80.
- **FAIL**: Loss imbalance (difference > 5x) OR any gain < 0.65.

### Experiment 3: Extended Training + Learning Rate Schedule Optimization

**Objective**: Validate whether extending training duration allows the mapping to converge.

**Configuration**:
- Learning Rate Schedule: Cosine Annealing, T_max = 5000, warmup 200 steps.
- Training Steps: 5000 (increased from baseline 3000).
- Batch Size: 32.
- Gradient Clipping: 1.0.
- Checkpoint Interval: Save every 500 steps.

**Acceptance Criteria**:
- **PASS**: Tension gain ≥ 0.85, Larynx gain ≥ 0.75.
- **WARN**: Tension gain between 0.75 and 0.85, Larynx gain between 0.65 and 0.75.
- **FAIL**: Tension gain < 0.75 OR Larynx gain < 0.65.

### Experiment 4: H2/H1 End-to-End Validation (Deterministic Noise + Low-Breath Subset)

**Objective**: Re-validate the H2/H1 end-to-end mapping using enhanced control signals from the best checkpoints of Experiments 1-3.

**Configuration**:
- Noise Strategy: Deterministic noise (mean-path inference, noise_scale = 0).
- Data Subset: Low-breath rate samples (airflow < 0.5).
- Evaluation Metrics: H2/H1 Pearson |r|, H2/H1 gain, Jacobian rank, Physical gating (peak ≤ 1.0, no NaN).

**Acceptance Criteria**:
- **PASS**: H2/H1 |r| ≥ 0.70, gain ≥ 0.80, Jacobian full rank 16/16.
- **WARN**: H2/H1 |r| between 0.50 and 0.70, gain between 0.65 and 0.80.
- **FAIL**: H2/H1 |r| < 0.50 OR gain < 0.65.

### Experiment 5: Spectral Envelope Slope as Robust Observation Metric (Fallback)

**Objective**: Establish spectral envelope slope as an alternative observation metric if H2/H1 end-to-end mapping fails to converge.

**Configuration**:
- Compute spectral envelope slope.
- Substitute H2/H1 as the primary observation metric.
- Re-evaluate control quality across all dimensions.

**Acceptance Criteria**:
- **PASS**: Envelope slope correlation |r| with all dimensions ≥ 0.60.
- **WARN**: Partial dimension correlation between 0.40 and 0.60.
- **FAIL**: All dimensions < 0.40.

## 4. Phase 1.5 Gate Acceptance Criteria

| Metric | PASS | WARN | FAIL |
|--------|------|------|------|
| Tension Gain | ≥ 0.85 | 0.75 - 0.85 | < 0.75 |
| Larynx Gain | ≥ 0.75 | 0.65 - 0.75 | < 0.65 |
| H2/H1 \|r\| | ≥ 0.70 | 0.50 - 0.70 | < 0.50 |
| H2/H1 Gain | ≥ 0.80 | 0.65 - 0.80 | < 0.65 |
| Jacobian Full Rank | 16/16 | 14-15/16 | < 14/16 |
| Physical Gating | All PASS | Partial WARN | Any FAIL |
| No NaN / Clipping | All PASS | N/A | Any FAIL |

## 5. Risk Mitigation Strategies

### 5.1 Complete Experimental Failure

If all experiments yield FAIL status:
- Revert to Phase 1.3 configuration (LF glottal pulse).
- Consider advancing the Phase 2.0 differentiable vocal tract dynamics solution.
- Evaluate Reinforcement Learning (RL) as an alternative optimization approach.

### 5.2 Partial Convergence with H2/H1 Failure

If partial dimensions converge but H2/H1 does not:
- Implement spectral envelope slope substitution (Experiment 5).
- Consider dimension decoupling redesign (separate Larynx → Ra + Rk paths).

### 5.3 Training Instability

If training exhibits instability:
- Reduce learning rate (1e-4 → 5e-5).
- Increase warmup steps (200 → 500 steps).
- Enable gradient scaling for mixed-precision training.

## 6. Execution Timeline

| Phase | Task | Estimated Duration | Dependencies |
|-------|------|--------------------|-------------|
| Week 1 | Experiment 1 (Per-head Adam) + Baseline Reproduction | 5 Days | Phase 1.4 Codebase |
| Week 2 | Experiment 2 (GradNorm) + Experiment 3 (Extended Training) | 5 Days | Week 1 Baseline |
| Week 3 | Experiment 4 (H2/H1 Validation) + Experiment 5 (Fallback) | 5 Days | Week 1-2 Best Checkpoints |
| Week 4 | Result Analysis + Phase 1.5 Report Compilation | 5 Days | All Experiments Completed |

## 7. Deliverables and Reporting Requirements

Upon completion of Phase 1.5, the following deliverables must be submitted:

1. **Complete Experiment Log**: All hyperparameters, loss curves, and checkpoint metadata.
2. **Acceptance Criteria Status**: Explicit PASS/WARN/FAIL designation for all metrics.
3. **Best Checkpoint Evaluation Report**: Detailed assessment of the optimal model state.
4. **Failure Root Cause Analysis**: Required if any metric yields FAIL status, including actionable next-step recommendations.
5. **Phase 2.0 Planning Update**: Revised roadmap based on Phase 1.5 empirical results.
