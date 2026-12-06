# DSS Phase 2.0 GPU Exploration Checklist

## 1. GPU Hardware Environment & Configuration Baseline

### 1.1 Hardware Specifications

- **GPU model**: NVIDIA GeForce RTX 3080
- **Video memory**: 24GB GDDR6X
- **FP32 compute**: ~30 TFLOPS
- **CUDA cores**: 8704
- **Tensor Core**: 3rd generation (Ampere architecture)

### 1.2 Software Stack

- **PyTorch**: 2.1.0+cu118
- **CUDA Toolkit**: 11.8
- **cuDNN**: 8.7.0
- **Python**: 3.10
- **OS**: Ubuntu 22.04 LTS

### 1.3 CPU vs GPU Performance Comparison Table

| Metric | CPU baseline (Phase 1.5) | GPU baseline (Phase 2.0) | Speedup | Note |
| :--- | :--- | :--- | :--- | :--- |
| 3000-step training time | 3.5 h | ~18 min | ~11.6x | Batch Size 16 → 64 |
| 10000-step training time | >300 h (infeasible) | ~14 h | N/A | waveguide-mesh approach unlocked |
| Recommended Batch Size | 16 | 64–128 | 4x–8x | 24GB VRAM allows |
| Max sequence length | 256 | 1024 | 4x | supports long-duration vocal-tract modeling |
| Concurrent experiments | 1 | 2–3 | 2x–3x | VRAM time-sharing |

---

## 2. Core 5D Protection Gates (hard constraint)

In all Phase 2.0 Spikes and integration experiments, the following 5D control metrics are non-negotiable hard constraints. If any metric touches its guardline on the validation set, the HALT mechanism must be triggered immediately.

| Control dimension | Evaluation metric | Acceptance gate (target) | HALT guardline | Related axiom |
| :--- | :--- | :--- | :--- | :--- |
| F0 | partial correlation \|r\| | ≥ 0.95 | < 0.90 | A6 |
| Tension | Envelope Centroid partial correlation | ≥ 0.80 | < 0.70 | A5 |
| Larynx | Envelope Slope partial correlation | ≥ 0.85 | < 0.75 | A5 |
| Omega | partial correlation \|r\| | ≥ 0.95 | < 0.90 | A8 |
| Attack | partial correlation \|r\| | ≥ 0.95 | < 0.90 | A8 |

**HALT rule notes**:

1. Run 5D gate verification every 500 steps.
2. If any dimension touches its guardline in 2 consecutive verifications, automatically save a checkpoint and terminate the current experiment.
3. After HALT is triggered, root-cause analysis is required (GradNorm-lite diagnostics, Loss-Scale check); restart only after confirming it is not a systematic collapse.

---

## 3. DSS Compatibility Pre-Flight Checklist

Before every Spike experiment starts, the following four checks must be passed:

1. **Determinism guarantee**: fix all random seeds (Python/NumPy/PyTorch/CUDA), disable cuDNN benchmark mode, ensure identical inputs produce completely identical outputs.
2. **Debuggability**: all differentiable modules must support gradient backpropagation, provide a per-layer gradient-norm monitoring interface, and have no silent NaN/Inf.
3. **Pathway ownership (A6)**: every 5D control dimension must have an architecture-level independent pathway; sharing implicit representation layers is forbidden. New modules must not break the existing pathway independence.
4. **Failure localizability**: experiment configurations must be versioned (Git commit + YAML config); logs must include full hyperparameters, hardware state, and gate-metric time-series curves.

---

## 4. GPU Spike Experiment Design

### Vocal-Tract-Module Spikes

#### SPIKE-01: Time-Varying LPC (Approach A) — lightweight verification

- **Goal**: verify the gradient-propagation stability of time-varying LPC under GPU acceleration and establish the vocal-tract-dynamics baseline.
- **Model config**: Time-Varying LPC, order 18, frame length 256, Hop 64
- **Data scale**: 5000 synthetic utterances, Seq Len 512
- **Training steps**: 3000
- **Estimated GPU time**: ~18 min
- **VRAM estimate**: ~4.2 GB (Batch 64)
- **Acceptance gate**: LSD < 25dB, all 5D gates pass
- **HALT condition**: gradient norm > 100, or LSD rising instead of falling for over 500 steps

#### SPIKE-02: State-Space Model SSM (Approach B) — medium verification

- **Goal**: verify the long-range dependency modeling capability of S4/S5 architectures in singing synthesis.
- **Model config**: SSM-DSS, 4 layers, Hidden 256, State 64
- **Data scale**: 5000 items, Seq Len 1024
- **Training steps**: 5000
- **Estimated GPU time**: ~45 min
- **VRAM estimate**: ~8.5 GB (Batch 64)
- **Acceptance gate**: LSD < 20dB, Envelope Slope r > 0.85
- **HALT condition**: SSM state overflow, or any 5D-gate dimension < guardline

#### SPIKE-03: Waveguide Mesh (Approach C) — exploratory but feasible

- **Goal**: use GPU compute to unlock physically modeled vocal tracts and verify the convergence of differentiable waveguide meshes.
- **Model config**: Waveguide Mesh, 20×20 nodes, 4-section tube, differentiable physical parameters
- **Data scale**: 3000 items, Seq Len 512
- **Training steps**: 10000
- **Estimated GPU time**: ~14 h
- **VRAM estimate**: ~16.8 GB (Batch 32)
- **Acceptance gate**: physical parameters converge, LSD < 18dB, all 5D gates pass
- **HALT condition**: VRAM OOM, waveguide numerical instability (pressure > 1e4), training loss divergence

### Enhancement-Layer Spikes

#### SPIKE-04: Neural Post-Filter (Approach A) — lightweight verification

- **Goal**: restore the MOSNet score and verify the compatibility of the perceptual enhancement layer with 5D control.
- **Model config**: Neural Post-Filter, 3-layer CNN, Kernel 5, Channels 64
- **Data scale**: 5000 items, Seq Len 512
- **Training steps**: 3000
- **Estimated GPU time**: ~15 min
- **VRAM estimate**: ~3.8 GB (Batch 128)
- **Acceptance gate**: MOSNet > 1.0, no 5D-gate regression
- **HALT condition**: MOSNet drop or 5D-gate regression

#### SPIKE-05: HNR Reshaping (Approach B) — medium verification

- **Goal**: improve perceptual naturalness through HNR distribution alignment and verify the Envelope-Slope metric improvement.
- **Model config**: HNR Reshaper, MLP 256→128→64, Tanh output (A8)
- **Data scale**: 5000 items, Seq Len 512
- **Training steps**: 5000
- **Estimated GPU time**: ~30 min
- **VRAM estimate**: ~5.2 GB (Batch 128)
- **Acceptance gate**: MOSNet > 1.2, Envelope Slope r > 0.85
- **HALT condition**: HNR distribution shift > 2σ, 5D-gate regression

#### SPIKE-06: Manifold-Alignment Projection (Approach C) — theoretical reference / downgraded

- **Goal**: explore manifold alignment between perceptual space and control space; marked as a downgraded approach.
- **Model config**: Manifold Projection, 2-layer MLP, Contrastive Loss
- **Data scale**: 3000 items, Seq Len 512
- **Training steps**: 5000
- **Estimated GPU time**: ~35 min
- **VRAM estimate**: ~6.0 GB (Batch 64)
- **Acceptance gate**: MOSNet > 1.0, alignment loss converges
- **HALT condition**: Contrastive Loss not decreasing, 5D-gate regression, training time > 2x expected

### Airflow-Optimization Spikes

#### SPIKE-07: Gradient-Norm Diagnostics (root-cause analysis)

- **Goal**: locate the root cause of the Airflow-gain 0.58 compression (gradient conflict vs optimizer saturation).
- **Model config**: Phase 1.5 baseline + GradNorm-lite monitoring
- **Data scale**: 5000 items, Seq Len 512
- **Training steps**: 3000
- **Estimated GPU time**: ~20 min
- **VRAM estimate**: ~4.0 GB (Batch 64)
- **Acceptance gate**: output gradient-conflict heatmap; locate the Airflow-pathway gradient share
- **HALT condition**: diagnostic tool failure

#### SPIKE-08: PCGrad Gradient Projection (incremental upgrade)

- **Goal**: resolve the gradient conflict between Airflow and the other dimensions via PCGrad, raising the gain.
- **Model config**: Phase 1.5 baseline + PCGrad projection layer
- **Data scale**: 5000 items, Seq Len 512
- **Training steps**: 5000
- **Estimated GPU time**: ~50 min
- **VRAM estimate**: ~7.5 GB (Batch 64)
- **Acceptance gate**: Airflow gain > 0.70, all 5D gates pass
- **HALT condition**: PCGrad projection causes other dimensions' gradients to vanish, or training speed drops > 50%

---

## 5. GPU Integration Experiment Design

| Experiment # | Combined approach | Goal | Training steps | Est. GPU time | VRAM | Acceptance gate |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| INT-01 | SPIKE-01 + SPIKE-04 | time-varying LPC + neural post-filter baseline integration | 8000 | ~40 min | ~8 GB | MOSNet > 1.2, LSD < 22dB |
| INT-02 | SPIKE-02 + SPIKE-05 | SSM + HNR reshaping combination | 8000 | ~60 min | ~12 GB | MOSNet > 1.5, Envelope Slope r > 0.88 |
| INT-03 | SPIKE-03 + SPIKE-04 | waveguide mesh + neural post-filter (exploratory) | 12000 | ~18 h | ~20 GB | MOSNet > 1.5, reasonable physical parameters |
| INT-04 | best combination + PCGrad | optimal vocal tract + enhancement layer + Airflow fix | 15000 | ~2 h | ~22 GB | MOSNet > 2.0, Airflow gain > 0.75, all 5D pass |

**Parallel strategy**: INT-01 and INT-02 can run serially (total ~100 min); INT-03 requires exclusive GPU use; INT-04 starts after INT-01/02/03 results are determined.

---

## 6. Phase Transitions & Acceptance Gates

### 6.1 Staged Targets

| Stage | MOSNet target | LSD target | Airflow gain | 5D gates | Transition condition |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Alpha | > 1.0 | < 25dB | > 0.60 | all pass | at least 1 Spike passes acceptance |
| Beta | > 1.5 | < 18dB | > 0.70 | all pass | INT-01 or INT-02 passes acceptance |
| Gamma | > 2.0 | < 12dB | > 0.75 | all pass | INT-04 passes acceptance |

### 6.2 Failure Rollback Strategy

1. **Spike-level rollback**: current Spike fails, retain checkpoint, switch to the same module's backup approach.
2. **Integration-level rollback**: integration experiment fails, roll back to the previous stage's best combination and redesign the enhancement layer.
3. **Architecture-level rollback**: all vocal-tract approaches fail, roll back to the Phase 1.5 static-formant baseline and advance only the enhancement layer.

---

## 7. GPU Timeline & Milestones

### 6-Week Optimal-Path Schedule

| Week | Core tasks | Key deliverables | Decision point |
| :--- | :--- | :--- | :--- |
| W1 | SPIKE-01/04/07 + environment validation | 3 Spike reports, gradient-diagnosis results | whether to advance SSM/waveguide |
| W2 | SPIKE-02/05/08 | 3 Spike reports, PCGrad effectiveness evaluation | settle the enhancement-layer approach |
| W3 | SPIKE-03 (waveguide) + INT-01 | waveguide feasibility conclusion, first integration result | keep/downgrade waveguide |
| W4 | INT-02/03 + Alpha acceptance | 2 integration results, Alpha-gate report | enter Beta stage |
| W5 | INT-04 (best combination) + Beta acceptance | formal training result, Beta-gate report | enter Gamma stage |
| W6 | Gamma tuning + documentation archival | Gamma acceptance report, Phase 2.0 close-out | Phase 2.1 planning |

### Key Milestones

- **M1 (end of W1)**: 5D gates verified on the GPU environment; gradient diagnostics complete.
- **M2 (end of W3)**: final waveguide-mesh feasibility verdict (retain/downgrade).
- **M3 (end of W4)**: Alpha-stage acceptance; settle the Beta combination.
- **M4 (end of W6)**: Gamma-stage acceptance; Phase 2.0 close-out.

---

## 8. GPU vs CPU Resource Comparison Table

| Experiment | CPU time | GPU time | Savings | VRAM bottleneck analysis |
| :--- | :--- | :--- | :--- | :--- |
| SPIKE-01 | ~3.5 h | ~18 min | 91% | no bottleneck |
| SPIKE-02 | ~8 h | ~45 min | 91% | no bottleneck |
| SPIKE-03 | >300 h (infeasible) | ~14 h | N/A | 16.8GB/24GB, needs Batch 32 |
| SPIKE-04 | ~3.5 h | ~15 min | 93% | no bottleneck |
| SPIKE-05 | ~8 h | ~30 min | 94% | no bottleneck |
| SPIKE-06 | >300 h (infeasible) | ~35 min | N/A | no bottleneck |
| SPIKE-07 | ~3.5 h | ~20 min | 90% | no bottleneck |
| SPIKE-08 | ~10 h | ~50 min | 92% | no bottleneck |
| INT-04 | infeasible | ~2 h | N/A | 22GB/24GB, near the ceiling |
| **Total** | **>650 h** | **~38 h** | **>94%** | only SPIKE-03/INT-04 need attention |

---

## 9. Risk Mitigation & Future Planning

### 9.1 GPU-Specific Risks

| Risk | Probability | Impact | Mitigation |
| :--- | :--- | :--- | :--- |
| VRAM overflow (OOM) | Medium | High | SPIKE-03/INT-04 use gradient checkpointing and dynamic Batch Size |
| CUDA memory fragmentation | Medium | Medium | enable PyTorch CUDA caching allocator; periodic torch.cuda.empty_cache() |
| FP32 numerical instability | Low | High | waveguide module uses FP32 mixed precision; critical physical computation forced to FP32 |
| Multi-experiment thermal throttling | Low | Medium | monitor GPU temperature; auto-downclock above 85°C; cooling intervals between experiments |
| Gradient explosion | Medium | High | global gradient clipping (max_norm=1.0); GradNorm-lite real-time monitoring |

### 9.2 Future Planning

- **Phase 2.1**: expand to 8D control (adding Breathiness/Resonance) based on the Phase 2.0 best combination; explore RTX 4090/Ada architecture.
- **Phase 3.0**: introduce large-scale pretrained acoustic models, end-to-end differentiable training, targeting MOSNet > 3.0.

---

## 10. Infeasibility-Record Template

```
## Infeasibility Record: [Experiment #]

- **Experiment name**: 
- **Record date**: 
- **Owner**: 

### Failure Symptom
[Describe the specific failure manifestation, including log segments, metric-curve screenshots]

### Root-Cause Analysis
[Analyze the fundamental cause of the failure, distinguishing systematic/configurational/theoretical]

### Remediation Measures Attempted
1. [Measure 1] → Result: [success/failure]
2. [Measure 2] → Result: [success/failure]

### Conclusion & Recommendations
[Clearly mark as "infeasible", give follow-up recommendations (abandon/downgrade/defer)]

### Related Axioms
[List affected axioms, e.g. A4/A5/A6/A7/A8]
```

---

## Appendix

### Phase 1.5 Legacy-Status Overview Table

| Metric | Phase 1.5 final value | Phase 2.0 target | Status |
| :--- | :--- | :--- | :--- |
| F0 \|r\| | 0.96 | ≥ 0.95 | ✅ achieved |
| Tension Centroid r | 0.82 | ≥ 0.80 | ✅ achieved |
| Larynx Slope r | 0.87 | ≥ 0.85 | ✅ achieved |
| Omega \|r\| | 0.97 | ≥ 0.95 | ✅ achieved |
| Attack \|r\| | 0.96 | ≥ 0.95 | ✅ achieved |
| Airflow gain | 0.58 | > 0.75 | ⚠️ to optimize |
| MOSNet | 0.53 | > 2.0 | ⚠️ to optimize |
| LSD | 38 dB | < 12 dB | ⚠️ to optimize |

### Axioms A4–A8 Quick-Reference Table

| Axiom | Name | Core requirement | Phase 2.0 application |
| :--- | :--- | :--- | :--- |
| A4 | Loss-Scale-Clip Starvation | GradNorm-lite must be used | mandated in all Spikes |
| A5 | Envelope Observable | use Envelope Slope (300–2000Hz) instead of point-frequency metrics | core evaluation metric of enhancement-layer Spikes |
| A6 | Single-Pathway Ownership | every dimension must have architecture-level independent pathway | new modules must not share pathways |
| A7 | Authority-Noise Ratio | controllability ceiling determined by physics | waveguide-mesh physical-constraint verification |
| A8 | Control-Axis Gain Coupling | outputs must pass through tanh limiter | all control-output layers forced to tanh |
