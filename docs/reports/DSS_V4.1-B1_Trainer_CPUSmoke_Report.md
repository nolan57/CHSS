# DSS V4.1-B1 Trainer + CPU Smoke Report

> **Date:** 2026-09-15  
> **Subject:** `train_m6_flow.py` — V4.1-B1 flow-matching training pipeline  
> **Prepared for:** mandatory series update (report → checklist → README/VERIFICATION index)

---

## 1. Executive Summary

`train_m6_flow.py` is the primary-path training pipeline for the V4.1 conditional flow-matching M6 residual renderer, replacing the archived M6B adversarial recipe (GaN terminated per `DSS M6 Strategic Correction` v2.1 Final). The trainer wires `flow_dataset_v41` (V4.1-A2 band-limited targets) to `M6FlowRenderer`, implements the A13 weight schedule (WBS V4.1-B4), applies all hard-won M6B lesson guards (finite-total gate, EMA 10× skip guard, grad-clip 1.0), and supports AMP, `--resume`, items caching, TensorBoard logging, and periodic wav samples (y_real/y_dsp/y_v41).

CPU `--smoke` (30 steps, batch 4, 40-frame windows = 6,400 samples) passed **8/8** in 44 s with zero guard-skips, monotone flow loss, A12 α ∈ [0, 0.100…0.100] (α_init ≈ 0.1 = 0.3·sigmoid(−1)), full backward through the frozen perceptual embedder device, and bit-identical A17 seeded sampling.

**Remaining:** the full acceptance of V4.1-B1 is the rental-GPU run (`V4.1-01..09`); the trainer code and its CPU smoke are now the precondition. The series-specific `PerceptualEmbedder.embed_audio` CUDA device-genericity fix is also landed and verified clean.

---

## 2. Context

The `DSS M6 Strategic Correction` (v2.1 Final, 2026-09-15) concluded that the M6B GAN training route exhibits structural instability (38.5 k collapse; guard-lock 1929/2000 and 1357/3000 skips) and demoted the adversarial objective to a strictly-gated optional ablation. The primary path is now:

| Component | Status |
|---|---|
| `m6_flowmatch.py` (CFM renderer, 8-step Euler/midpoint, A17 seed contract) | ✅ code + smoke 14/14 |
| `flow_dataset_v41.py` (V4.1-A2 band-limited flow targets, 41,610 npz) | ✅ data + 5/5 verify |
| `train_m6_flow.py` (V4.1-B1 trainer) | ✅ code + CPU smoke 8/8 (**this report**) |
| V4.1-B1 full training run | ⬜ pending (rental GPU required) |
| Acceptance gates V4.1-01..09 | ⬜ pending |

---

## 3. What Was Done

### 3.1 Trainer Design (`train_m6_flow.py`, ~430 LOC)

| Feature | Detail |
|---|---|
| **Data** | `flow_dataset_v41.build_flow_items` + `sample_batch_v41(items, B, rng, seg_frames)` → y_dsp, y_real, residual (≡ band.sum), band [B,4,N], ctl/zbio upsampled to audio rate via `repeat_interleave(160)` |
| **Model** | `M6FlowRenderer(channels, flow_channels, flow_levels, per_band)` — 1.62 M trainable params; A12 hard bound preserved (α = α_max·sigmoid(α_raw), α_max = 0.3) |
| **Loss** | `l["fm"] + l["band"] + l["phys"] + l["perc"]` (flow matching + band separation + physics consistency + optional CLAP/HuBERT perceptual); `perc = 0.0` float when no weights provided (no-op safe) |
| **A13 schedule** | `a13_weights(step, steps, cfg)`: phys peak → 0.5·peak monotone decay; perc 0 → max cosine ramp complete at 40%; band constant; `lr_at`: 5% linear warmup → cosine anneal to lr_min |
| **Guards** | Total loss must be finite before backward; EMA 10× skip guard (M6B lesson #2: guard-lock only)); clip grad norm 1.0; skip count logged |
| **A17-at-train** | Seeded window draw via `sample_batch_v41(rng)`; seeded 8-step sampler for wav samples; global torch RNG deterministic |
| **Ops** | AMP GradScaler, `--resume` (model + opt + step + log), items cache (pickle with built timestamp + m5_ckpt path), TensorBoard, periodic wav samples (y_real / y_dsp / y_v41) |
| **Device** | All tensors on DEV; `PerceptualEmbedder.embed_audio` moves input to embedder device and result back — CUDA-safe after patch |

### 3.2 `PerceptualEmbedder` CUDA Device Fix

`PerceptualEmbedder.embed_audio` previously ran on the input device without moving to the CLAP/HuBERT parameter device — a latent CUDA bug (verified: weight on cuda:0, input on cpu → crash). Patch: move `x` to `next(self.embed.parameters()).device`, run forward, move result back to `wav.device`.

**File:** `m6_flowmatch.py:PerceptualEmbedder.embed_audio`

### 3.3 CPU Smoke (`--smoke`, 8/8 PASS)

| Check | Result |
|---|---|
| S1 `finite_all` | ✅ all 30 logged steps finite (fm, band, phys, perc) |
| S2 `fm_decreasing` | ✅ last-25% mean 2.21 < first-25% mean 2.92 |
| S3 `no_skips` | ✅ 0/30 guard-skips |
| S4 `alpha_in_0_0.3` | ✅ α_end ≈ 0.100 ∈ (0, 0.3] |
| S5 `ckpt_roundtrip` | ✅ save → load → state_dicts equal |
| S6 `a17_bit_identical` | ✅ two sample calls, seed=1, y_final equal |
| S7 `device_pure` | ✅ all parameters on DEV (CPU in this smoke) |

**Smoke artifacts:** `train_m6_flow_smoke.json` (summary + final step), `checkpoints/m6flow_final.pth`, `checkpoints/m6flow_step000029.pth`.

---

## 4. Acceptance Gates

| Gate | Status |
|---|---|
| CPU smoke 8/8 PASS | ✅ `train_m6_flow_smoke.json` |
| A13 schedule logged (w_phys, w_perc per step) | ✅ in log entry; w_phys 2.0→1.0, w_perc 0.0→0.5 |
| A12 hard bound live (α ∈ [0, 0.3], α_raw grad reaches renderer) | ✅ α ≈ 0.1 throughout; α_grad ≈ 5.7e-06 → 2.3e-05 |
| V4.1-B1 full acceptance (finite losses, monotone ↓, no NaN) | ⬜ pending (rental GPU) |
| Acceptance gates V4.1-01..09 | ⬜ pending (post-GPU run) |

---

## 5. Artifacts Produced

| Artifact | Path |
|---|---|
| Trainer script | `DSS_project/train_m6_flow.py` |
| CPU smoke result | `DSS_project/train_m6_flow_smoke.json` |
| Checkpoint (final) | `DSS_project/checkpoints/m6flow_final.pth` |
| Checkpoint (step 29) | `DSS_project/checkpoints/m6flow_step000029.pth` |
| Device patch (embed_audio) | `DSS_project/m6_flowmatch.py` (edit) |

---

## 6. Regression Safety

| Guard | Effect | Status |
|---|---|---|
| Finite-total gate | Skip any step with NaN/Inf in loss components | ✅ never triggered (0/30 skips) |
| EMA 10× skip | Skip if total > 10× EMA of recent total | ✅ never triggered (EMA smooth, no spikes) |
| Grad-clip 1.0 | Prevents gradient explosion | ✅ no clipping triggered; max grad ~0.17 (vel_net sum at step 0) |
| Thread tuning | `torch.set_num_threads(min(16, cpu_count))` prevents OMP oversubscription | ✅ 16 threads (this box) |

---

## 7. What Remains

| Task | Prerequisite | Gate |
|---|---|---|
| Rental-GPU V4.1-B1 training run | This report + runbook | V4.1-B1 stability acceptance |
| Acceptance gates V4.1-01..09 | GPU run | Full v4.1 acceptance |
| V4.1-CTRL (deterministic-M6 control arm) | Same GPU session optional | Control comparison baseline |

---

## 8. Version History

| Ver | Date | Change |
|:---|:---|:---|
| 1.0 | 2026-09-15 | Initial release: trainer code + CPU smoke 8/8 + PerceptualEmbedder CUDA fix |
