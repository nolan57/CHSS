# M2 Control Adapter Training Verification Checklist

> **Document Type**: Engineering execution checklist for M2 training phase.
> **Core Objective**: Train the Control Adapter (MLP) to map 6 physical control parameters to VITS Speaker Embedding space, validated via differentiable Wav2Vec feature matching.
> **Hardware**: Single GPU (RTX 3060 or better) + 16GB RAM, estimated 30–120 minutes depending on epochs.
> **Prerequisite**: M1 verification must PASS (Track A or Track B).

> ## ⚠️ EXECUTION OUTCOME (2026-09-03)
> This checklist was executed in full (CPU-only environment): Sections 1–5 including the §7 Side-Tuning fallback.
> **Verdict: FAIL on both paths** — main Control Adapter 0/6 correlations, Side-Tuning 0/6 (best |r|=0.22), while all quality gates passed (100% clean, MOSNet 2.52–2.68).
> The failure triggered the M2.1 three-round diagnostic (deterministic inference / paired loss / curriculum), which isolated the root cause as an architectural "quality-preserving regime" constraint of the frozen-VITS speaker-embedding injection point (control authority and naturalness are zero-sum there). Per §8.3 escalation the project pivoted to the differentiable-DSP (DSS) engine path.
> Full evidence: `reports/M2_M2.1_Verification_Report.md` (merged report); originals in `reports/`; decision log in root `../README.md`.

---

## 1. Environment Setup

1. **GPU Environment**: Ensure PyTorch with CUDA support is available. Minimum: 8GB VRAM.
2. **Model Dependencies**:
   - VITS TTS model (frozen, loaded from Hugging Face or local checkpoint)
   - Wav2Vec 2.0 Base model (for feature extraction and proxy loss)
   - MOSNet model (optional, for final quality assessment)
3. **Data Directory**: Prepare a dataset of target audio samples with known acoustic feature values (e.g., LJSpeech or your target singing corpus).
4. **Random Seed**: Fix all random seeds for reproducibility:
   - `torch.manual_seed(42)`
   - `numpy.random.seed(42)`
   - `random.seed(42)`

---

## 2. Control Adapter Architecture

The Control Adapter is a lightweight MLP that maps 6D input → 256D output (matching VITS Speaker Embedding dimension).

| Layer | Input Dim | Output Dim | Activation |
|:---|:---|:---|:---|
| Linear 1 | 6 | 64 | ReLU |
| Linear 2 | 64 | 128 | ReLU |
| Linear 3 | 128 | 256 | None (identity) |

**Initialization**: Use Kaiming uniform for Linear layers. Bias initialized to zero.

**Input Parameters** (6D):
1. Airflow
2. Vocal Fold Tension
3. Larynx Position
4. Resonance
5. Onset Strength
6. Vibrato Rate

**Output**: 256D Style Token vector (added to Speaker Embedding in VITS).

---

## 3. Training Pipeline

### 3.1 Forward Pass

1. **Input**: Sample a 6D control parameter vector from a uniform distribution `U(0, 1)` for each training step.
2. **Adapter**: Pass through Control Adapter MLP → 256D Style Token.
3. **VITS Injection**: Add Adapter output to the fixed Speaker Embedding:
   ```
   modified_embedding = speaker_embedding + adapter_output
   ```
4. **VITS Forward**: Freeze VITS, pass `modified_embedding` + fixed Phoneme/F0/Duration → generate audio.
5. **Feature Extraction**: Run generated audio through frozen Wav2Vec 2.0 → extract layer-wise features.
6. **Target Features**: Pre-compute target Wav2Vec features from reference audio (matched to the same Phoneme/F0/Duration).

### 3.2 Loss Function

**Primary Loss** (Feature Matching):
```
L_feature = MSE(Wav2Vec(gen_audio), Wav2Vec(target_audio))
```
- Use features from Wav2Vec layers [5, 9, 13] (mid-to-high layers capture perceptual qualities).
- Weight each layer equally, or normalize by layer variance.

**Regularization Loss** (optional, λ=0.01):
```
L_reg = ||adapter_output||^2  (L2 weight decay on adapter output)
```

**Total Loss**:
```
L_total = L_feature + λ * L_reg
```

### 3.3 Optimizer

| Hyperparameter | Value | Notes |
|:---|:---|:---|
| Optimizer | AdamW | With weight decay |
| Learning Rate | 1e-3 | Start with this; reduce if unstable |
| Weight Decay | 1e-5 | |
| Batch Size | 32 | Adjust based on GPU memory |
| Gradient Clipping | 1.0 | Max norm clipping |
| Scheduler | Cosine Annealing | From lr to lr/10 over total steps |

---

## 4. Training Execution Steps

### Step 1: Warm-up Phase (100 steps)
- **Purpose**: Ensure the pipeline runs without NaN/Inf and loss is decreasing.
- **Action**: Run 100 steps with a slightly higher LR (5e-3) to escape poor initial loss landscape.
- **Check**: Loss should be finite and decreasing. If NaN → reduce LR by 10x.

### Step 2: Main Training (1000–5000 steps)
- **Purpose**: Converge the Control Adapter to map parameters to perceptually correct Style Tokens.
- **Action**: Run training with the configured optimizer and scheduler.
- **Logging**: Record loss every 50 steps. Save checkpoint every 500 steps.
- **Monitor**:
  - Loss curve (should monotonically decrease with noise)
  - Gradient norms (should stay in [1e-3, 1e2])
  - Adapter output norm (should not explode)

### Step 3: Checkpoint Selection
- Save the checkpoint with the **lowest validation loss** (computed on a held-out set of 100 parameter samples).
- Also save the final checkpoint for comparison.

---

## 5. M2 Verification (Post-Training)

After training, re-run the **M1 Verification Protocol (Track B)** with the trained Control Adapter:

### 5.1 Re-run M1 Track B

| Metric | PASS Threshold | Target |
|:---|:---|:---|
| Pearson | ≥ 4/6 parameters with \|r\| ≥ 0.35 | 6/6 |
| Audio Quality Gate | ≥ 90% samples artifact-free | 100% |
| Wav2Vec Feature MSE | < 0.01 (normalized) | As low as possible |

### 5.2 Additional M2-Specific Checks

| Check | Method | PASS Threshold |
|:---|:---|:---|
| **Gradient Health** | Compute gradient norms on 10 samples | All in [1e-3, 1e2] |
| **Gradient Direction Consistency** | Cosine similarity of gradients across samples | > 0.5 |
| **Parameter Smoothness** | 2D grid test (2 parameters varied, 4 fixed at neutral) | No discontinuous jumps in acoustic features |
| **MOSNet Quality** | Run MOSNet on 100 generated samples | MOSNet > 2.0 (TTS baseline) |

---

## 6. Pass / Fail / Warn Criteria

| Result | Conditions | Action |
|:---|:---|:---|
| **PASS** | M1 Track B: ≥4/6 params pass Pearson + Quality Gate ≥90% + All M2 checks pass | Proceed to M3 (KNN + MLP controller training) |
| **WARN** | M1 Track B: 3/6 params pass + Quality Gate ≥80% + Most M2 checks pass | Continue to M3 with caution; monitor specific parameters in M3 |
| **FAIL** | M1 Track B: <3/6 params pass OR Quality Gate <80% OR Gradient explosion/Nan | Trigger Fallback: Switch to Side-Tuning Adapter (Section 7) |

---

## 7. Fallback: Side-Tuning Adapter

If M2 training fails (Control Adapter cannot learn the mapping), activate the Side-Tuning path:

### 7.1 Architecture
- **Structure**: 6D → 16D (bottleneck) → 6D, with residual connection to Flow layer input.
- **Affine Alignment**: Output passed through learnable scale (γ) and shift (β):
  ```
  output = γ ⊙ side_tuning_output + β
  ```
- **Insertion Point**: Before Flow layer (in latent z space), NOT between Flow layers.

### 7.2 Training Configuration
- **Optimizer**: AdamW, lr = 1e-3
- **Loss**: Same Wav2Vec feature matching loss as main path
- **Regularization**: Stronger L2 on side-tuning output (λ = 0.1) to prevent distribution shift
- **Training Steps**: 2000–5000 (may need more steps due to bottleneck constraint)

### 7.3 Verification
- Run the same M2 verification checks (Section 5) on the Side-Tuning Adapter.
- If Side-Tuning also fails, review the VITS injection point and consider alternative insertion strategies.

---

## 8. Hardware Requirements

| Configuration Level | Hardware | Estimated Training Time |
|:---|:---|:---|
| **Minimum** | CPU + 16GB RAM | 5–15 minutes per epoch (not recommended for training) |
| **Recommended** | Single GPU (RTX 3060/4060/3090) + 16GB RAM | 30–120 minutes total (1000–5000 steps) |
| **Optimal** | Single GPU (RTX 4090/A100) + 32GB RAM | 10–40 minutes total |

> **Note**: VITS is frozen (no gradient computation through it). Only Control Adapter weights are updated (~15K parameters). This is significantly lighter than full model fine-tuning.

---

## 9. Troubleshooting Guide

| Symptom | Probable Cause | Fix |
|:---|:---|:---|
| Loss = NaN from step 1 | Numerical instability in VITS forward pass | Freeze VITS gradients properly; reduce LR to 1e-4 |
| Loss not decreasing after 500 steps | Adapter output too small to affect VITS | Increase initialization scale; reduce L2 regularization λ |
| Gradient norm > 1e2 | VITS embedding space is sensitive | Enable gradient clipping (max_norm=1.0); reduce LR |
| Gradient norm < 1e-3 | Vanishing gradient through VITS | Use feature matching on earlier Wav2Vec layers; add auxiliary loss |
| Adapter output norm exploding | Unstable MLP training | Add LayerNorm after each Linear layer; reduce LR |
| Generated audio sounds like noise | VITS embedding perturbed too far | Increase L2 regularization; clip adapter output norm to < 2.0 |
| Training too slow | Batch size too large for GPU | Reduce batch size to 16 or 8; use mixed precision (AMP) |

---

## 10. Pre-Flight Checklist (Before Starting Training)

- [ ] M1 verification passed (Track A or Track B)
- [ ] VITS model loaded and frozen (`requires_grad = False` for all VITS parameters)
- [ ] Wav2Vec model loaded and frozen
- [ ] Target audio features pre-computed for validation set
- [ ] Random seeds fixed
- [ ] GPU memory sufficient (check with `nvidia-smi`)
- [ ] Checkpoint directory created
- [ ] Logging infrastructure ready (TensorBoard / WandB / plain text)
- [ ] Gradient clipping configured
- [ ] Learning rate scheduler configured

---

## 11. Post-Training Checklist

- [ ] Best checkpoint saved (lowest validation loss)
- [ ] Final checkpoint saved
- [ ] M1 Track B re-run with trained adapter → results recorded
- [ ] Gradient health check passed
- [ ] Parameter smoothness (2D grid) test passed
- [ ] MOSNet quality assessment completed
- [ ] All metrics logged and compared against baselines
- [ ] Training artifacts cleaned up (intermediate checkpoints > best checkpoint removed)

---

> **Philosophy**: "If something is necessary and on the right direction, we implement it rather than just backing down and avoiding it." The Side-Tuning Adapter is an **alternative path, not a retreat**. If the main Control Adapter path fails, the Side-Tuning path provides a mathematically sound fallback that respects VITS's INN structure.
