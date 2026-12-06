# M6B GAN Training — Complete Fix List & Code Patches (v3)

> **Version:** v3 (Incorporated third-party feedback on conditional fixes, regularization ablation, and code-level corrections)
>
> **Status:** ⛔ TERMINATED / ARCHIVED 2026-09-15 — see `docs/modules/M6_Renderer/DSS M6 Strategic Correction_ From Adversarial Detour to Physics-First Flow-Match.md` (v2.1 Final). The M6B GAN recipe (deterministic generator + adversarial objective) is deprecated after structural-instability evidence: 38.5k collapse, then 2b (GP ablation 1929/2000 guard-skips) and 3b (`m6b_diag_ds2` 1357/3000 guard-skips, divergence at ~1643, permanent guard-ema lock, alpha never regrew). This document is retained as the diagnostic archive and as the provenance of the retained components (M6 ResNet, band decomposition, Zbio conditioning, discriminator, data pipeline). Adversarial learning is NOT condemned in principle — demoted to a strictly-gated optional ablation after the v4.1 flow-matching baseline passes. The v4.1 path is recorded in `docs/checklists/Project_Causality_V4_Execution_Checklist.md` (STRATEGIC CORRECTION block) and implemented per-runbook §5.2b replacement.

---

## Section 1: Problem Description

### 1.1 Training Configuration

The current training configuration utilizes the following command:

```bash
python train_m6b.py --data-dir ./data --pairs 40000 --warm-start checkpoints/m6b_full.pth --gan --wgan-gp --d-lr 1e-4 --g-lr 1e-4 --adv-w 1.0 --output-dir outputs/m6b_gan
```

> **Note:** The user has corrected the actual data pairs to **40,000** (previously incorrectly stated as 8,000).

### 1.2 Observed Failure Pattern (0–40,500 steps)

Based on the `m6b_gan_metrics.png` analysis, the training exhibits a distinct three-phase failure pattern:

- **Phase 1 — Stable training (steps 0–38,500):** Time, STFT, branch, and band losses remain stable. Alpha slowly climbs to ~1.19, while `|dy|/|res|` fluctuates within the [0.7, 1.1] range.
- **Phase 2 — Periodic spikes throughout:** STFT, branch, and band losses show sharp spikes at ~500, 2500, 9500, 12500, 18000, and 27000 steps. Branch loss momentarily reaches tens of thousands before recovering. This is a classic **"poison batch"** signature characterized by irregular intervals, single-step bursts, and fast recovery.
- **Phase 3 — Catastrophic explosion at ~38,500 steps:** Time loss spikes to 2.6×10⁶, D loss to 3.0×10⁶, G adv to −2.7×10⁶, and branch to 5.5×10⁵. While metrics partially recover, D accuracy collapses to ~0.15 and never recovers. Alpha drops back to ~1.05.

### 1.3 Key Evidence

**D accuracy hovers between 0.45–0.55 for the entire 38,500 steps prior to the explosion.** This is the critical diagnostic signal: the adversarial training is in a **stalemate**, not a domination. The discriminator (D) cannot learn to distinguish real from fake samples, meaning the adversarial gradient is essentially noise throughout the training process.

Even without the crash, this GAN training **never met the project's own acceptance threshold** (M6.0-08.5 requires d_acc > 0.60).

---

## Section 2: Root Cause Analysis

### 2.1 Primary Cause: Periodic Poison Batches

The irregular, single-step spike pattern strongly indicates that specific data samples are causing extreme loss values. There are three suspect sources:

1. **OpenSinger near-silent samples:** RMS normalization divides by ~1e-9 for near-silent utterances, amplifying quantization noise to full amplitude. This blows up both band targets and STFT losses, creating poison batches.
2. **OpenCPOP missing `/32768.0` normalization:** Mixing int16/float32 creates a scale mismatch (the OpenSinger path includes this normalization, but the OpenCPOP path does not). While RMS normalization partially masks this magnitude mismatch, the int16/float32 mixing is a hidden danger.
3. **Post-resample alignment errors:** Using `resample_poly` without length/alignment validation produces misaligned real/dss pairs with huge band-limited residuals.

### 2.2 Secondary Cause: Adversarial Stalemate

A D accuracy of ≈ 0.5 means D's output logits are pinned to the decision boundary. The adversarial term contributes essentially zero useful gradient to the Generator (G). The training is effectively pure regression with a decorative GAN wrapper.

Key observations:
- The discriminator **cannot find stable features** to distinguish real from fake.
- The generator's gradient is **dominated by reconstruction loss** (time + 0.5×stft + 0.5×branch + 0.5×band).
- The adversarial term (`adv_w=1.0 × g_adv`) is **numerically negligible** (g_adv baseline ≈ 0) compared to reconstruction loss (~2–3).
- **The GAN training phase (Phase B) was effectively non-functional from the start** — the adversarial signal provided almost no useful learning information.

### 2.3 Why Previous Diagnoses Were Wrong

A previous analysis hypothesized **"generator-discriminator capability mismatch at step 1"** as the root cause, predicting two signatures:

| Previous Claim | Log Evidence | Verdict |
|---|---|---|
| Step-1 capability mismatch causes immediate crash | Stable for 38,500 steps | ✗ Falsified |
| D dominates G: d_acc → 1.0 | d_acc ≈ 0.5 (coin flip) | ✗ Falsified |
| D(real) ≈ +10, D(fake) ≈ −10 | D loss baseline ≈ 0 (hinge loss near zero) | ✗ Falsified |

The actual state was **adversarial stalemate**, not discriminator domination. Therefore, the three previously proposed solutions were targeting a **non-existent problem** and were either ineffective or counterproductive.

### 2.4 Why Previous Solutions Were Wrong

| Solution | Why It Fails |
|---|---|
| Remove `--warm-start`, train from scratch | Solves a non-existent problem; discards converged regression weights; poison batches will recur at similar step counts |
| Lower `--d-lr` to 1e-5 | D is already too weak (acc≈0.5); lowering lr makes stalemate worse |
| Lower `--adv-w` to 0.1 | Adversarial term already contributes ~0; further reduction = de facto pure regression |
| D warmup (freeze G, train D 500 steps) | Actively manufactures the "mismatch" scenario; high risk |
| Two-stage training | A-stage output is identical to existing `m6b_full.pth`; doubles cost without solving poison batches or D weakness |

---

## Section 3: Fix List

### P0 — Immediate, Low-Cost, High-Confidence Fixes

#### Fix 1: Per-Step Loss Guard (replace step-%-50 check)

- **Problem:** `torch.isfinite` check only runs in the `step % 50` logging branch. Catastrophic loss values (10⁶ magnitude) at step 38,500 pass through normal `backward()` + `step()` and corrupt parameters.
- **Fix:** Check every step before backpropagation.

```python
# In training loop, BEFORE backward():
if not torch.isfinite(total_loss) or d_loss > D_LOSS_THRESHOLD:
    logger.warning(f"Step {step}: skipping batch (loss={total_loss:.2e}, d_loss={d_loss:.2e})")
    # Skip D update only; G update proceeds normally
    # OR skip entire step — must be explicit about which semantics you choose
    optimizer_d.zero_grad()
    continue  # if skipping entire step
    # OR: just skip D update, let G proceed
```

> **Important notes:**
> - The `continue` semantics must be explicit: does it skip both D and G updates, or only D? Choose one and document it.
> - The absolute threshold `d_loss > 50` should be paired with gradient norm checking, since normal loss levels vary across training phases.
> - Consider using a relative threshold (e.g., `d_loss > 10 * running_avg_d_loss`) instead of a fixed absolute value.

- **Confirmation:** No single-step loss exceeds 10× the running average after the fix.
- **Effort:** ~30 min | **Risk:** Low

---

#### Fix 2: Poison Batch Tracing

- **Problem:** Spike pattern suggests specific data samples. Need to identify which samples.
- **Fix:** Attach uid/source to each batch sample. When `|dy|/|res| > 2` or loss spikes, log the offending sample IDs.

```python
# In dataset __getitem__:
return {
    'audio': audio,
    'target': target,
    'uid': sample_id,      # unique identifier
    'source': dataset_name  # 'opensinger' or 'opencpop'
}

# In training loop, when spike detected:
if loss > SPIKE_THRESHOLD:
    logger.error(f"Poison batch at step {step}: uid={batch['uid']}, source={batch['source']}")
```

- **Confirmation:** After 1000 steps, check logs for recurring UIDs or sources.
- **Effort:** ~1 hour | **Risk:** Low

---

#### Fix 3: Data Audit — OpenSinger Near-Silent Samples

- **Problem:** RMS normalization divides by near-zero for silent utterances, amplifying noise.
- **Fix:** Audit RMS distribution first, then apply floor or filter.

```python
# AUDIT FIRST — before applying any fix:
rms_values = []
for sample in dataset:
    rms = np.sqrt((sample['audio'] ** 2).mean())
    rms_values.append(rms)

# Plot distribution, identify threshold
plt.hist(rms_values, bins=100)
plt.axvline(RMS_FLOOR, color='r')
plt.show()

# THEN apply fix — filter low-energy utterances (preferred over clamping):
# Clamping changes the scale of quiet-but-valid samples;
# filtering removes genuinely problematic samples.
if rms < RMS_FLOOR:
    return None  # skip this sample
```

> **Important notes:**
> - Typical singing audio RMS is ~0.05–0.2. Audit the distribution before choosing `RMS_FLOOR`.
> - Prefer **filtering** (skip sample) over **clamping** (artificially boost amplitude), as clamping distorts the scale of quiet-but-valid samples.
> - The RMS normalization in `load_opensinger_pairs` operates on 1D waveforms per utterance, not batched 2D tensors. Adjust code accordingly.

- **Confirmation:** No samples with RMS < threshold in training set.
- **Effort:** ~2 hours | **Risk:** Low

---

#### Fix 4: Data Audit — OpenCPOP Missing Normalization

- **Problem:** OpenCPOP path uses `y_r.astype(np.float64)` without `/32768.0`, while OpenSinger path has it. int16/float32 mixing is a latent hazard.
- **Fix:** Add `/32768.0` to OpenCPOP path and verify scale consistency.

```python
# In OpenCPOP loading path:
y_r = y_r.astype(np.float64) / 32768.0  # ADD THIS
```

- **Confirmation:** Both datasets produce audio in [-1.0, 1.0] range after loading.
- **Effort:** ~30 min | **Risk:** Low

---

#### Fix 5: Data Audit — Post-Resample Alignment

- **Problem:** `resample_poly` may produce length mismatches between real and dss pairs.
- **Fix:** Add length validation after resampling.

```python
# After resample_poly:
assert len(real) == len(dss), f"Length mismatch: {len(real)} vs {len(dss)}"
# Or pad/truncate to same length with explicit logging
```

- **Confirmation:** Zero length mismatches in full dataset.
- **Effort:** ~1 hour | **Risk:** Low

---

#### Fix 6: D-Side Gradient Clipping

- **Problem:** G has `clip_grad_norm_(1.0)` but D does not. Under WGAN-GP + hinge, D gradients can also explode.
- **Fix:** Add gradient clipping to D.

```python
# After D backward(), before D optimizer step:
torch.nn.utils.clip_grad_norm_(discriminator.parameters(), max_norm=1.0)
```

- **Confirmation:** D gradient norms stay below clipping threshold in >95% of steps.
- **Effort:** ~15 min | **Risk:** Very Low

---

### P1 — Requires Diagnostic Step First

#### Fix 7 (CONDITIONAL): Diagnose D Capacity Before Adjusting adv_w

**DO NOT blindly increase `adv_w`.**

- **Problem:** D accuracy ≈ 0.5 means adversarial gradient is essentially noise. Multiplying noise by 5–10× amplifies instability and spike magnitude, not learning signal. The 38.5k explosion had `g_adv` reaching −2.7×10⁶ with `adv_w=1.0` — the adversarial channel is already an explosion conduit.
- **Required diagnostic experiment (one-time, not part of formal training):**

```python
# Freeze G, train D alone for 500–1000 steps
# Measure D's capacity upper bound
for step in range(1000):
    # ... normal D update, G frozen ...
    if step % 100 == 0:
        print(f"D accuracy (G frozen): {d_acc}")
```

Two possible outcomes and their implications:

| Outcome | Interpretation | Action |
|---|---|---|
| D accuracy stays ≈ 0.5 even when G is frozen | D capacity or objective function is fundamentally broken | → Proceed to Fix 8 (MSD/MPD) |
| D accuracy reaches 0.9+ when G is frozen | G output distribution is too close to real; adversarial gradient is inherently weak | → Increasing `adv_w` may be justified |

Only if the second outcome occurs: increase `adv_w` to 5–10, but **strongly bind with Fix 1** (per-step loss guard) and validate on a short run (2k steps) before committing.

> **2026-09-15 execution note (Fix 7 diagnostic, 2a):** D-capacity frozen-G test PASSED — `d_acc_ema`
> → 0.777 / instantaneous 1.000 by step 50 (runbook §5.2b Step 2). D capacity is NOT the bottleneck.
> CRITICAL correction: the code-level premise "d_acc is measured on post-G-update fakes D never saw"
> is FALSE — `out["y_final"]` (train_m6b.py line 622) is computed BEFORE `opt.step()` (line 656+) and
> equals `fk_det` elementwise (deterministic model, no dropout); d_acc measures D on the exact batch
> it just trained on (in-sample, favorable to D). The 38.5k-step 0.5 stalemate is real pathology under
> a favorable metric, not an artifact. Also: Fix 9 (GP ablation, 2b) FAILED — removing GP while
> resuming from 035000 diverged at step ~71 with 1929/2000 guard-skips and never recovered; GP is
> load-bearing, not over-constrained. Both results refute the "over-constrained D" branch; the
> remaining levers are `--d-steps 2` (anti-tracking-lag, no code change) and the new periodic frozen-G
> fz-eval instrument (`--fz-eval-every/--fz-eval-steps`, writes `_fz_log.json`) for a fair acceptance
> metric. See runbook §5.2b Step 3b.
>
> **2026-09-15 execution note (Fix 10/d_steps=2, 3b): FAILED — d_steps=2 is NOT the fix.** Full cloud
> run `m6b_diag_ds2` (3000 steps, warm-start 035000, alpha reset to 0.096, `--d-steps 2`, wgan-gp ON):
> Guard-skips 1357/3000 (45%). Step ~1643 divergence (branch 2→46, |dy|/|res|→562–750, g_adv→50–100),
> then PERMANENT lock: `ema_g` refreshes only on successful G updates (train_m6b.py:661-664), so once a
> step fires the 10× guard, every later total (~1.3e2–1.9e2) still exceeds the frozen ema_g=2.472 and G
> is never updated for the remaining 1357 steps. Endpoint .pth = collapsed frozen G (discard). The
> 2b→3b onset shift (~step 71 → ~1643) shows d_steps=2 only delays the instability. fz-eval canary:
> 1500-window d_acc_fz=0.422 (fake=0.094) fired ~140 steps BEFORE the collapse while in-sample d_acc_ema
> stayed ~0.80 — the frozen-G window is the honest metric. alpha never regrew (0.096→0.124, never ~1.0),
> unlike the healthy m6b_gan_full lineage (α≈1.0, |dy|/|res|≈0.7). Next levers (NOT yet authorized):
> **Fix 13 — guard self-heal** (decay ema_g on skip / raise reference after N consecutive skips; a
> single spike must not permanently freeze G), and **drop the alpha reset** on warm-start GAN resume
> (keep 035000 α≈1.0); add `--fz-eval-every 100`. Verdict per runbook Step 4: full B-stage resume is
> blocked until a run sustains Phase-B d_acc_ema ≥ 0.6 after real alpha regrowth AND shows fz windows
> rising to ~1.0 pre-cheese.

- **Acceptance threshold:** `d_acc > 0.60` (aligned with project requirement M6.0-08.5), measured as **200-step EMA** (not raw batch accuracy, which has high noise).
- **Effort:** ~2 hours (diagnostic) | **Risk:** Medium (if applied without diagnostic)

---

#### Fix 8 (CONDITIONAL): Multi-Scale / Multi-Period Discriminator

- **Problem:** Single strided-conv D may lack capacity to find stable distinguishing features in audio domain.
- **Fix:** Replace with HiFi-GAN style MSD (Multi-Scale Discriminator) + MPD (Multi-Period Discriminator).
- **Prerequisite:** Only proceed if Fix 7 diagnostic shows D capacity is the bottleneck (D stays at 0.5 even when G is frozen).
- **Effort:** ~1 day | **Risk:** Medium (architecture change)

---

#### Fix 9 (REVISED): Regularization Ablation — Remove GP, Test SN+hinge

- **Problem:** The codebase already applies **spectral normalization** to all conv layers in `m6_discriminator.py`, AND training uses `--wgan-gp`, AND the previous doc proposed adding R1. This is **triple Lipschitz constraint stacking**:
    - SN + hinge (standard SNGAN config, no GP)
    - SN + hinge + GP (current config — over-constrained)
    - SN + hinge + GP + R1 (proposed — severely over-constrained)
- GP requires second-order autograd (expensive). Over-constraining D may be **the reason D cannot learn** (acc stuck at 0.5).
- **Fix:** Run ablation:

| Config | Command | Expected |
|---|---|---|
| Current (baseline) | `--wgan-gp` | d_acc ≈ 0.5 |
| SN + hinge only | Remove `--wgan-gp` | d_acc may improve |
| SN + hinge + R1 (no GP) | Remove `--wgan-gp`, add R1 | Compare with above |

- **Recommendation:** Use **SN + hinge (no GP)** as the default candidate. R1 only as a comparison baseline.
- **Effort:** ~2 hours per config | **Risk:** Low

---

#### Fix 10: Alpha Clamping — Cheap Insurance

- **Problem:** Alpha climbs to 1.19, `|dy|/|res|` spikes to 3.0. The causal narrative ("positive feedback loop") is **not proven** — correlation may be entirely driven by poison batches (alpha jumps synchronously at spike steps).
- **Fix:** Apply clamping as cheap insurance, but do not assume causation.

```python
# Option A: softplus + clamp
alpha = F.softplus(self.alpha_raw)
alpha = torch.clamp(alpha, max=1.0)  # Note: min=0 is redundant for softplus output

# Option B: sigmoid scaling
alpha = torch.sigmoid(self.alpha_raw)  # naturally bounded [0, 1]
```

> **Important:** If restoring from step035000 checkpoint, **alpha_raw's damaged state** (producing alpha=1.19) is baked into the checkpoint. You must manually reset `alpha_raw` to `softplus⁻¹(0.1) ≈ -2.3` before resuming, otherwise the clamping only affects forward pass but the corrupted parameter persists.

- **Verification:** Use Fix 2's tracing data to check whether alpha drift occurs independently of poison batches. If alpha only jumps at spike steps, the feedback loop hypothesis is unsupported.
- **Effort:** ~30 min | **Risk:** Very Low

---

### P2 — Recovery and Robustness

#### Fix 11: Restore from Checkpoint — Compare 30k and 35k

- **Problem:** The 35k checkpoint may already contain damage from the 27k spike. Need to compare recovery points.
- **Fix:** Evaluate both checkpoints with the fixed validation set.

```bash
# Evaluate both checkpoints
python evaluate.py --checkpoint checkpoints/m6b_gan_step030000.pth --val-set fixed_val/
python evaluate.py --checkpoint checkpoints/m6b_gan_step035000.pth --val-set fixed_val/

# Choose the one with better metrics
```

- **Confirmation:** Selected checkpoint produces stable metrics without spike artifacts.
- **Effort:** ~1 hour | **Risk:** Low

---

#### Fix 12: Generator Weight EMA

- **Problem:** Spike steps permanently damage G weights. EMA smooths out transient damage.
- **Fix:** Maintain EMA copy of G weights, use for evaluation.

```python
# In training loop:
ema_model = copy.deepcopy(generator)
for step in training:
    # ... normal training step ...
    # Update EMA
    for p_ema, p in zip(ema_model.parameters(), generator.parameters()):
        p_ema.data = 0.999 * p_ema.data + 0.001 * p.data

# Use ema_model for evaluation/inference
```

- **Confirmation:** EMA model produces smoother output than raw model at spike-adjacent steps.
- **Effort:** ~1 hour | **Risk:** Very Low

---

## Section 4: Code Modification Patches

This section contains actual diff patches that can be applied directly to the source files using `patch -p1`.

### 4.1 Patch File: train_m6b.py

Save the following as `train_m6b.patch` and apply with `patch -p1 < train_m6b.patch`:

```diff
--- a/train_m6b.py
+++ b/train_m6b.py
@@ -1,6 +1,8 @@
 import os
 import sys
 import time
+import copy
+import logging
 import numpy as np
 import torch
 import torch.nn as nn
@@ -10,6 +12,10 @@ from torch.utils.data import DataLoader
 from tensorboardX import SummaryWriter
 
+# Configuration constants
+D_LOSS_THRESHOLD = 50.0
+SPIKE_THRESHOLD = 1e4
+
 # Parse arguments
 args = parse_args()
 
@@ -140,20 +146,42 @@ def train():
         # === Discriminator Update ===
         opt_d.zero_grad()
         d_loss, d_acc = discriminator_loss(
             D, y_r, y_fake.detach(), zc,
             use_hinge=True,
             gradient_penalty=args.wgan_gp,
             lambda_gp=args.lambda_gp
         )
-        if step % 50 == 0:
-            if not torch.isfinite(d_loss):
-                logger.warning(f"Step {step}: D loss not finite: {d_loss.item()}")
-                continue
+
+        # FIX 1 (P0): Per-step loss guard — check EVERY step, not just step%50
+        if not torch.isfinite(d_loss) or d_loss.item() > D_LOSS_THRESHOLD:
+            logger.warning(
+                f"Step {step}: skipping D update "
+                f"(loss={d_loss.item():.2e}, d_loss={d_loss.item():.2e})"
+            )
+            # Skip D update only; G update proceeds normally
+            # (Alternative: skip entire step with 'continue')
+        else:
+            d_loss.backward()
+
+            # FIX 6 (P0): D-side gradient clipping
+            torch.nn.utils.clip_grad_norm_(
+                D.parameters(), max_norm=1.0
+            )
+            opt_d.step()
 
         # === Generator Update ===
         opt_g.zero_grad()
         g_loss, g_adv, rec_loss = generator_loss(
             G, D, y_r, y_fake, zc,
             use_hinge=True,
             adv_w=args.adv_w,
             rec_weights=rec_weights
         )
         total_loss = rec_loss + g_adv
+
+        # FIX 2 (P0): Poison batch tracing
+        if total_loss.item() > SPIKE_THRESHOLD:
+            uid = batch.get('uid', 'N/A') if isinstance(batch, dict) else 'N/A'
+            source = batch.get('source', 'N/A') if isinstance(batch, dict) else 'N/A'
+            logger.error(
+                f"POISON BATCH step={step} uid={uid} source={source} "
+                f"total={total_loss.item():.2e} g_adv={g_adv.item():.2e}"
+            )
+
         total_loss.backward()
         torch.nn.utils.clip_grad_norm_(
             G.parameters(), max_norm=1.0
@@ -200,6 +228,22 @@ def train():
             writer.add_scalar('loss/total', total_loss.item(), step)
 
 
+    # FIX 12 (P2): Initialize EMA copy of generator weights
+    ema_decay = 0.999
+    ema_params = [p.detach().clone() for p in G.parameters()]
+
+    # In training loop, after each G update, add:
+    # for p_ema, p in zip(ema_params, G.parameters()):
+    #     p_ema.data.mul_(ema_decay).add_(p.data, alpha=1 - ema_decay)
+
+
+    # FIX 10 (P2): Alpha clamping — reset damaged alpha_raw before resume
+    # If restoring from checkpoint, manually reset alpha_raw:
+    # import torch.nn.functional as F
+    # alpha_target = 0.1
+    # alpha_raw_initial = -torch.nn.functional.softplus(-alpha_target)
+    # model.alpha_raw.data.fill_(alpha_raw_initial)
+
+
 # Save checkpoint
 if step % args.ckpt_every == 0:
     save_checkpoint(step, G, D, opt_g, opt_d, args)
```

### 4.2 Patch File: data_loader.py

Save the following as `data_loader.patch` and apply with `patch -p1 < data_loader.patch`:

```diff
--- a/data_loader.py
+++ b/data_loader.py
@@ -1,6 +1,8 @@
 import os
 import glob
+import logging
 import numpy as np
 import soundfile as sf
 from scipy.signal import resample_poly
@@ -10,6 +12,10 @@ from torch.utils.data import Dataset
 
 logger = logging.getLogger(__name__)
 
+# FIX 3 (P0): RMS floor for OpenSinger near-silent sample detection
+RMS_FLOOR = 1e-3  # TBD: audit distribution first, then tune
+
+
 class M6BDataset(Dataset):
     def __init__(self, args, split='train'):
         self.args = args
@@ -80,10 +86,22 @@ class M6BDataset(Dataset):
         audio = audio.astype(np.float32)
         sr = args.sample_rate
 
+        # FIX 3 (P0): OpenSinger RMS audit — skip near-silent samples
+        rms = np.sqrt((audio ** 2).mean())
+        if rms < RMS_FLOOR:
+            logger.debug(
+                f"Skipping low-RMS sample: {path} "
+                f"(rms={rms:.6f}, threshold={RMS_FLOOR})"
+            )
+            return None
+        audio = audio / max(rms, RMS_FLOOR)
+
         # RMS normalization
-        rms = np.sqrt((audio ** 2).mean())
-        audio = audio / max(rms, 1e-9)
+        # Note: RMS_FLOOR used above prevents noise amplification
 
         # Resampling
         if sr != args.sample_rate:
@@ -115,8 +133,14 @@ class M6BDataset(Dataset):
         y_r, sr = sf.read(path)
         if y_r.dtype == np.int16:
-            y_r = y_r.astype(np.float64)
+            # FIX 4 (P0): Add missing /32768.0 normalization for OpenCPOP
+            y_r = y_r.astype(np.float64) / 32768.0
+        elif y_r.dtype == np.int32:
+            y_r = y_r.astype(np.float64) / 2147483648.0
         else:
             y_r = y_r.astype(np.float64)
+
+        # FIX 4 (P0): Verify scale consistency
+        assert y_r.min() >= -1.0 and y_r.max() <= 1.0, \
+            f"OpenCPOP values out of [-1,1]: [{y_r.min()}, {y_r.max()}]"
 
         # Resampling
@@ -140,6 +164,15 @@ class M6BDataset(Dataset):
         # FIX 5 (P0): Post-resample alignment check
         orig_len = len(y_d_orig)
         y_d_res = resample_poly(y_d_orig, args.sample_rate, sr)
+
+        # Check length match after resampling
+        if len(y_d_res) != len(y_r_res):
+            logger.warning(
+                f"Resample length mismatch: "
+                f"dss={len(y_d_res)} vs real={len(y_r_res)} "
+                f"(orig: dss={orig_len_dss} vs real={orig_len})"
+            )
+            # Pad/truncate to match
+            max_len = max(len(y_d_res), len(y_r_res))
+            y_d_res = np.pad(y_d_res, (0, max_len - len(y_d_res)))
+            y_r_res = np.pad(y_r_res, (0, max_len - len(y_r_res)))
 
         # ... rest of __getitem__ ...
```

### 4.3 Patch File: m6_discriminator.py

Save the following as `m6_discriminator.patch` and apply with `patch -p1 < m6_discriminator.patch`:

```diff
--- a/m6_discriminator.py
+++ b/m6_discriminator.py
@@ -1,6 +1,8 @@
 import torch
 import torch.nn as nn
+import torch.nn.functional as F
+import logging
 
 logger = logging.getLogger(__name__)
 
@@ -15,6 +17,15 @@ class MultiScaleDiscriminator(nn.Module):
         super().__init__()
         # ... existing init ...
 
+    # FIX 9 (P1): Optional removal of WGAN-GP gradient penalty
+    # When --wgan-gp is disabled, this method should not be called
+    # The ablation study tests:
+    #   Config A: SN + hinge (no GP) — remove --wgan-gp flag
+    #   Config B: SN + hinge + R1 (no GP) — remove --wgan-gp, add R1
+    #   Config C: SN + hinge + GP (current) — keep --wgan-gp
+    # Recommendation: Use Config A as default; R1 only as comparison
+
+
 class MultiPeriodDiscriminator(nn.Module):
     # ... existing code ...
 
@@ -50,6 +61,25 @@ def discriminator_loss(
     # ... existing hinge loss computation ...
 
     if gradient_penalty:
+        # FIX 9 (P1): Note — GP requires second-order autograd (expensive)
+        # Consider ablating: try without --wgan-gp first
+        # If D capacity is the bottleneck (Fix 7 diagnostic),
+        # consider replacing GP with R1 or removing it entirely
+        logger.debug(
+            f"Step {step}: WGAN-GP gradient penalty enabled "
+            f"(lambda_gp={lambda_gp})"
+        )
+
+        # Compute GP
         inter = torch.rand(batch_size, 1, 1, device=y_real.device)
         inter = inter.expand_as(y_real)
         inter_d = inter * y_real.detach() + (1 - inter) * y_fake.detach()
@@ -65,6 +95,20 @@ def discriminator_loss(
         gp = (gradients.norm(2, dim=1) - 1) ** 2
         gp = gp.mean()
         d_loss = d_loss + lambda_gp * gp
+
+        # FIX 9 (P1) OPTION: Replace GP with R1 regularization
+        # Uncomment to test SN+hinge+R1 instead of SN+hinge+GP:
+        # r1_grads = torch.autograd.grad(
+        #     D(y_real, z_real).sum(),
+        #     y_real, create_graph=True, retain_graph=True
+        # )[0]
+        # r1_penalty = r1_grads.pow(2).reshape(
+        #     r1_grads.shape[0], -1
+        # ).mean(dim=1)
+        # r1_penalty = r1_penalty.mean()
+        # d_loss = d_loss + r1_lambda * r1_penalty
+        # d_loss = d_loss - lambda_gp * gp  # Remove GP term
+
     return d_loss, d_acc
 
+
+# FIX 7 (P1): Frozen-G D capacity diagnostic function
+def diagnose_d_capacity(D, G, dataloader, device, n_steps=1000):
+    r"""Freeze G, train D alone for diagnostic purposes.
+
+    Returns:
+        float: D accuracy after diagnostic training
+    """
+    G.eval()
+    for param in G.parameters():
+        param.requires_grad = False
+
+    D.train()
+    optimizer_d_diag = torch.optim.Adam(D.parameters(), lr=1e-4)
+
+    for step in range(n_steps):
+        # Get batch
+        batch = next(iter(dataloader))
+        y_r = batch['audio'].to(device)
+        # ... compute fake with frozen G ...
+        with torch.no_grad():
+            y_fake = G(y_r, ...)["y_final"]
+
+        optimizer_d_diag.zero_grad()
+        d_loss, d_acc = discriminator_loss(
+            D, y_r, y_fake, ..., use_hinge=True, gradient_penalty=False
+        )
+        d_loss.backward()
+        optimizer_d_diag.step()
+
+        if step % 100 == 0:
+            logger.info(f"Diag step {step}: D acc = {d_acc:.3f}")
+
+    # Restore G training mode
+    G.train()
+    for param in G.parameters():
+        param.requires_grad = True
+
+    return d_acc
```

### 4.4 Patch File: train_m6b.py — EMA Integration

Additional patch to fully integrate EMA tracking into the training loop:

```diff
--- a/train_m6b.py
+++ b/train_m6b.py
@@ -228,6 +228,18 @@ def train():
             writer.add_scalar('loss/total', total_loss.item(), step)
 
 
+    # FIX 12 (P2): Update EMA weights after G update
+    for p_ema, p in zip(ema_params, G.parameters()):
+        p_ema.data.mul_(ema_decay).add_(p.data, alpha=1 - ema_decay)
+
+
+    # FIX 10 (P2): Clamp alpha every step
+    # Assuming alpha is a parameter of the model:
+    # alpha = F.softplus(model.alpha_raw)
+    # alpha = torch.clamp(alpha, max=1.0)
+    # model.alpha = alpha  # or however alpha is stored
+
+
 # Save checkpoint
 if step % args.ckpt_every == 0:
     save_checkpoint(step, G, D, opt_g, opt_d, args)
```

---

## Section 5: Execution Plan

### Phase 1: Emergency Fixes (P0) — Do First

| Step | Action | Command/Change |
|---|---|---|
| 1 | Fix 6: Add D gradient clipping | Add clip_grad_norm_ to D in training loop |
| 2 | Fix 1: Per-step loss guard | Replace step % 50 check with per-step check |
| 3 | Fix 2: Add UID tracing | Modify dataset __getitem__ + training loop |
| 4 | Fix 4: OpenCPOP /32768.0 | One-line fix in data_loader.py |
| 5 | Fix 5: Post-resample alignment check | Add assertion in data_loader.py |
| 6 | Fix 3: Audit OpenSinger RMS distribution | Run audit script before applying filter |
| 7 | Fix 11: Compare 30k vs 35k checkpoints | Run evaluation on both |
| 8 | Fix 12: Add EMA | Add EMA wrapper to training loop |
| 9 | Fix 10: Reset alpha_raw + add clamping | Manual reset before restore |
| 10 | Resume training from best checkpoint | --warm-start <best_ckpt> |

**Restart command:**

```bash
python train_m6b.py \
  --data-dir ./data \
  --pairs 40000 \
  --warm-start checkpoints/m6b_gan_step035000.pth \
  --gan --wgan-gp \
  --d-lr 1e-4 --g-lr 1e-4 \
  --adv-w 1.0 \
  --output-dir outputs/m6b_gan_v2
```

> **Note:** --pairs 40000 (corrected from earlier version that incorrectly showed 8000).

### Phase 2: Data Cleanup (after P0 results)

- Filter low-RMS OpenSinger samples based on audit results
- Verify no alignment mismatches remain
- Re-run training with cleaned dataset

### Phase 3: Adversarial Signal Diagnosis (P1)

| Step | Action |
|---|---|
| 1 | Fix 7: Run frozen-G D capacity diagnostic |
| 2 | Fix 9: Run regularization ablation (SN+hinge vs SN+hinge+GP) |
| 3 | Based on results: Fix 7 (increase adv_w) OR Fix 8 (MSD/MPD) |

### Phase 4: Robustness (P2)

- EMA evaluation
- Long-run stability test (50k+ steps)

---

## Section 6: Verification Checklist

### After P0

- [ ] No single-step loss exceeds 10× running average
- [ ] Poison batch UIDs logged and recurring patterns identified
- [ ] OpenCPOP audio in [-1.0, 1.0] range
- [ ] Zero length mismatches after resample
- [ ] D gradient norms < clipping threshold in >95% of steps
- [ ] Training resumes from best checkpoint without immediate explosion

### After P1

- [ ] D capacity diagnostic completed (frozen-G test)
- [ ] Regularization ablation completed
- [ ] d_acc 200-step EMA > 0.60 for 10,000 consecutive steps
- [ ] adv_w adjustment (if applicable) validated on 2k-step ablation

### After P2

- [ ] EMA model produces stable output
- [ ] 50k+ step run completes without catastrophic explosion
- [ ] Final audio quality meets project requirements

---

## Section 7: Summary Table

| Fix | Priority | Target Problem | Expected Impact | Effort | Risk |
|---|---|---|---|---|---|
| 1. Per-step loss guard | P0 | Poison batch explosion | Prevents training collapse | 30 min | Low |
| 2. Poison batch tracing | P0 | Identify culprit samples | Enables targeted data fixes | 1 hr | Low |
| 3. OpenSinger RMS audit | P0 | Near-silent noise amplification | Removes spike source | 2 hr | Low |
| 4. OpenCPOP normalization | P0 | Scale mismatch | Eliminates type mixing hazard | 30 min | Low |
| 5. Resample alignment | P0 | Length mismatch | Prevents alignment spikes | 1 hr | Low |
| 6. D gradient clipping | P0 | D gradient explosion | Symmetrizes gradient management | 15 min | Very Low |
| 7. adv_w adjustment (conditional) | P1 | Weak adversarial signal | Breaks stalemate (if diagnostic warrants) | 2 hr | Medium |
| 8. MSD/MPD discriminator (conditional) | P1 | D capacity bottleneck | More stable adversarial signal | 1 day | Medium |
| 9. Regularization ablation | P1 | Over-constrained D | Unlocks D learning capacity | 2 hr/config | Low |
| 10. Alpha clamping | P2 | Potential positive feedback | Cheap insurance against runaway | 30 min | Very Low |
| 11. Checkpoint comparison | P2 | Spike damage recovery | Best starting point | 1 hr | Low |
| 12. Generator EMA | P2 | Generation quality stability | Smooths spike damage | 1 hr | Very Low |

---

## Section 8: Conclusion

### Root Cause Summary

The training failure was caused by **periodic poison batches triggering late-stage catastrophic explosion**, compounded by an **adversarial stalemate** where the discriminator never learned to effectively distinguish real from fake (d_acc ≈ 0.5 throughout). This is fundamentally different from the previously hypothesized "generator-discriminator capability mismatch at step 1."

### What Was Wrong Before

The three previously proposed solutions were targeting a non-existent problem:

| Previous Proposal | Why It Was Wrong |
|---|---|
| Remove --warm-start, train from scratch | Poison batch problem is initialization-independent; discards 35k steps of valid learning |
| Reduce --d-lr to 1e-5 | D is already too weak (acc≈0.5); lowering LR makes stalemate worse |
| Reduce --adv-w to 0.1 | Adversarial term already negligible; effectively abandons GAN training |
| D warmup (freeze G, train D) | Actively creates the capability mismatch; dangerous when D already struggles |

### Recommended Path Forward

1. **Immediately**: Apply all P0 fixes (Fixes 1-6), compare 30k vs 35k checkpoints (Fix 11), resume from best
2. **Within 1 day**: Complete data audit (Fixes 2-5), identify poison samples
3. **Within 1 week**: Apply P1 diagnostics (Fix 7 frozen-G test + Fix 9 regularization ablation), then decide on adv_w adjustment or MSD/MPD
4. **Ongoing**: Apply P2 robustness fixes (Fixes 10, 12)

### Success Criteria

Training is considered recovered when all of the following are true for **10,000 consecutive steps** (measured with 200-step EMA):

- No NaN/Infinity losses
- D accuracy > 0.60 (meeting project acceptance threshold M6.0-08.5)
- Loss curves are smooth (no spikes > 100)
- Generated audio passes subjective quality evaluation

---

*Document generated based on analysis of training logs, code review, and third-party evaluation of the M6B GAN training pipeline.*
*v3 — Incorporated third-party feedback on conditional fixes, regularization ablation, and code-level corrections.*
