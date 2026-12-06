# M2 Control Adapter Training — Verification Report

> **Date**: 2026-09-03
> **Checklist**: `../M2_Training_Verification_Checklist.md`
> **Environment**: soulxsinger conda env (Python 3.10, PyTorch 2.13 CPU-only, transformers 4.57.6), 16 threads. No CUDA GPU available — checklist "Minimum" CPU configuration.
> **Prerequisite**: M1 dual-track verdict — Track A PASS (6/6), Track B FAIL-coldstart (adapter needs training). M2 was executed as the prescribed remedy.

---

## 1. What Was Executed

### 1.1 Main path — Control Adapter (Checklist §2–§4)
- Architecture exactly per checklist: MLP `6 → 64 (ReLU) → 128 (ReLU) → 256 (identity)`, Kaiming-uniform init, zero bias; output added to the frozen VITS speaker embedding (SID=5, ORI-Muchim KO 22050 Hz checkpoint `G_172000.pth`).
- Differentiable chain: `control → Adapter → speaker-embedding perturbation → frozen VITS (gradients flow through) → 1 s audio → frozen Wav2Vec2-base → layer features → MSE`.
- Wav2Vec layers [5, 9, 13]: the base model has 12 transformer layers, so layer 13 was clamped to the top layer (hidden_states index 12).
- Target features: M1 Track-A parametrized synthesizer (same fixed phoneme sequence / F0 / duration), 256 train + 100 held-out validation control vectors, per-layer variance-normalized MSE.
- Schedule per checklist: warm-up 100 steps @ lr 5e-3, main 1000 steps @ lr 1e-3, AdamW (wd 1e-5), cosine annealing to lr/10, grad clip 1.0, λ_reg = 0.01, batch 4, seeds fixed (42/2025/2026). ~3 s/step on CPU; total ≈ 1.2 h.
- Artifacts: `train_control_adapter.py`, `ckpt/adapter_best.pth` (step 250), `ckpt/adapter_final.pth`, `training_log.csv`, `gradient_health.json`.

### 1.2 M2 verification (Checklist §5) — main path → **FAIL**
Re-ran M1 Track B protocol (100 random 6D controls, seed 2024, fixed text/SID) with the trained adapter (`verify_m2.py`, `M2_results.json`):

| Parameter | Target feature | \|r\| | Status |
|:---|:---|:---|:---|
| airflow | energy_rms | 0.102 | FAIL |
| vocal_fold_tension | spectral_centroid | 0.198 | FAIL |
| larynx_position | spectral_rolloff | 0.083 | FAIL |
| resonance | hnr | 0.010 | FAIL |
| attack_time | attack_transient_energy | 0.089 | FAIL |
| vibrato_rate | f0_modulation_index | 0.006 | FAIL |

Quality gates were fine: clean ratio **100%**, MOSNet **2.678** (TTS baseline 2.603), parameter smoothness SMOOTH, gradient norms all within [1e-3, 1e2]. Gradient **direction consistency cos = −0.034** (threshold > 0.5) — gradients across samples point in inconsistent directions, i.e. the feature-matching loss does not contain a coherent control signal.

### 1.3 Fallback — Side-Tuning Adapter (Checklist §7) → **FAIL**
Triggered automatically per §6 FAIL rule. Implemented per §7.1: `6 → 16 (bottleneck) → 6` with affine alignment `γ⊙out + β`, inserted **before the Flow** in latent z-space (6 channel-group modulations on z_p, residually gated: `z_p' = z_p * (1 + g)`). AdamW lr 1e-3, λ_reg = 0.1, 2000 steps (~1.7 h).

- Best val loss 7.393 (vs main-path best 7.43; untrained baseline ≈ 7.5) — marginal improvement.
- Verification (`verify_m2.py --adapter side`, `M2_side_results.json`): **0/6** correlations pass; best parameter airflow |r| = 0.220 (vs 0.102 main). Clean ratio 100%, MOSNet 2.575, smoothness SMOOTH, gradient health OK, direction consistency cos = 0.296 (still < 0.5).

## 2. Verdict

**M2 = FAIL** (both main Control-Adapter path and Side-Tuning fallback).
Quality/architecture gates all pass; the 6D→acoustics **correlation mapping was not learned** by either adapter.

## 3. Root-Cause Analysis

1. **Loss dominated by timbre mismatch, not control.** The Wav2Vec feature MSE between Korean TTS speech and the Track-A synthetic vowel is dominated by speaker/phoneme identity (~7.4 loss units). The variance attributable to the 6D control is a tiny fraction, so the control gradient is buried under a large constant error term and VITS's stochastic sampling noise (DP + latent noise redrawn every step).
2. **Stochastic forward resampling.** Each step redraws duration and latent noise; the resulting feature variance across draws exceeds the feature difference caused by control changes, yielding the observed near-zero/contradictory gradient directions.
3. **Cold-start sensitivity.** VITS speaker-embedding space: perturbations large enough to change acoustics (>norm ~5) risk quality; the quality-preserving regime is too weak to move the acoustic features (val loss barely moved over 1100+2000 steps).

## 4. Recommended Next Steps (Checklist §7.3: "review injection point / alternative strategies")

1. **Relative (paired) loss instead of absolute matching**: train on *differences* — `MSE(f(x+c·δ) − f(x), f_target(c·δ) − f_target(0))` with the same sampling seed, which cancels timbre mismatch and sampling noise.
2. **Deterministic inference during training**: fix duration prediction and latent noise (mean path, noise_scale→0) to remove step-to-step stochasticity.
3. **Anchor on speaker-space directions**: instead of learning absolute embeddings, learn the 6 basis directions by pairing each control dimension with a contrastive objective on the classical acoustic features (energy/centroid/rolloff/HNR/attack/F0-mod) that M1 Track A already validates as linear.
4. **Direct acoustic-feature loss** (differentiable proxies of the six M1 features) rather than Wav2Vec MSE — it removes the identity-dominated component entirely.
5. If a GPU becomes available, increase steps (5000) and batch (32) per checklist §3.3; CPU runs completed at batch 4, 3 s/step.

## 5. Deliverables Index

| File | Content |
|:---|:---|
| `M2_training/adapter.py` | Control Adapter (checklist §2 spec) |
| `M2_training/train_control_adapter.py` | Differentiable VITS→Wav2Vec training (§3–§4) |
| `M2_training/train_side_tuning.py` | Side-Tuning fallback (§7) |
| `M2_training/verify_m2.py` | Full §5 verification (Track-B rerun + M2 checks) |
| `M2_training/grad_health_side.py` | Gradient health for side adapter |
| `M2_training/training_log.csv`, `side_training_log.csv` | Step logs (loss/val/grad-norm/output-norm) |
| `M2_training/gradient_health.json`, `gradient_health_side.json` | §5.2 gradient checks |
| `M2_training/M2_results.json`, `M2_side_results.json` | Full metric dumps + verdicts |
| `M2_training/vits_m2_samples/`, `vits_side_samples/` | 100 generated samples each |
| `M2_training/ckpt/` | best/final checkpoints (both paths) |

> Checklist philosophy note: the Side-Tuning path was implemented and executed as an *alternative*, not a retreat. Its result (airflow |r| 0.10 → 0.22, direction cosine −0.03 → 0.30) shows it is the more trainable injection point, and it is the recommended base for the §4 follow-ups.
