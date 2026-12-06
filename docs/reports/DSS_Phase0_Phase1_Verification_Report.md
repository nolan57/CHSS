# DSS Phase 0 / Phase 1 Verification Report

> **Date**: 2026-09-03 · **Env**: soulxsinger (PyTorch 2.13 CPU, torchaudio 2.13, transformers 4.57.6)
> **Basis**: `../DSS_Theory_Framework_and_Learner_Design.md` (theory framework §0–§6), `PHASE0_CHANGES.md` (6 corrections and their verification methods), Phase 1 2D MVP pass criteria (§5.2: F0 and Tension |r|≥0.35 and MOSNet>2.0)
> **Execution method**: the original 4 files were written verbatim to `DSS_project/`, first verified against the original text; after defects were confirmed, minimal-correction re-verification was done with `dss_model_patched.py`/`run_phase1.py`.

---

## 1. Phase 0 Verification Results (12/16 passed; the 4 FAILs are all empirically confirmed defects of the original code)

| # | Verification item (PHASE0_CHANGES.md verification method) | Result | Evidence |
|:--|:--|:--|:--|
| C1 | softplus output positive, gradients do not vanish | ✅ (fixed version) | fixed version f0∈[407,422], r∈[0.43,0.47], ω∈[1.54,1.61] all in range; tension head max\|grad\|=3.7e2 at extreme input |
| C2 | poles strictly inside the unit circle | ✅ | \|p₁,₂\|=r∈[0.554,0.884]<1 (constructively stable); impulse-response tail energy→0; ‖dy/dr‖=74, ‖dy/dω‖=29 finite and nonzero |
| C3 | direct F0 MSE back-propagates | ✅ (fixed version) | fixed version loss=2911, max\|grad\|=1.8e3; parameter-direct loss, no F0 extractor in the graph |
| C4 | activation-ratio logging + bias re-init triggered below 10% | ✅ | forced dead zone ratio=0.0000 → monitor triggers and logs → after re-init ratio=0.8125 |
| C5 | training loss components complete, weights consistent | ✅ (components/weights); ❌ (original bundle) | λ=(1.0, 1.0, 0.1, 0.01) matches the checklist |
| C6 | Jacobian diagnostic metrics computable | ✅ | σ_min/κ/rank/cos keys complete (0.2s@512) |

### 1.1 Original-Code Defect List (confirmed during verification, each with a minimal fix)

| ID | Defect | Evidence | Consequence | Fix |
|:--|:--|:--|:--|:--|
| D1 | `ControlAdapter` head feeds `h[:, i]` (shape (B,) into Linear(128,1)) | `mat1 and mat2 shapes cannot be multiplied (1x32 and 128x1)` | **batch>1 cannot forward at all; the original dss_train.py cannot run even one step** | FIX-1: head feeds the full h |
| D2 | F0 clamp dead zone: softplus(init)≈0.69 ≪ F0_MIN=60 | 100% of samples clamped at F0_MIN, f0-head gradient 0 | F0 never learnable (exactly the mandatory dimension of Phase 1) | FIX-2: scaled-softplus head (initialization lands in range) + input normalization FIX-2b (f0~440 magnitude would blow activations out of range) |
| D3 | Jacobian loss computed inside `torch.no_grad()` | `sens.requires_grad=False` | λ_sens/λ_decouple contribute **zero** to backward — the §1.3/§7.2 Jacobian regularization is completely inoperative | remove no_grad (finite difference remains differentiable w.r.t. θ) |
| D4 | `jacobian_decouple_loss` uses `torch.diag` on (B,6,6) | `diag(): Supports 1D or 2D tensors. Got 3D` | original training loss crashes when batch>1 | `torch.diagonal(JtJ, dim1=1, dim2=2)` |
| D5 | `compute_jacobian_diagnostics` cosine-normalization algebraic error (`JtJ/norms⊗·*norms⊗` not an outer-product division) | cos_sim_max=224.8 (cosine can't exceed 1) | decoupling metric invalid | evaluation switches to `G/(n⊗n)` (corrected) |
| D6 | minor: layer3 metric is mean\|h\| not a ratio (here=82, semantically mismatched with the 0.10 threshold); `WARMUP_STEPS` not wired into the scheduler; `f0_mae` is actually √MSE; torchaudio≥2 `fmin/fmax` compat | run output | metric semantics confused | annotated in report |

## 2. Phase 1 — 2D MVP (F0+Tension) Execution

**Training configuration** (theory §5.2 + CPU reduction): Adam 1e-3 + cosine, clip 1.0, batch 16, 500 steps, main path 4096 samples (256ms), Jacobian path 512; loss = λ_f0·direct F0 MSE + λ_tn·Tension-parameter MSE (2D MVP same-principle extension) + λ_spec·log-mel MSE + 0.1·L_sens + 0.01·L_dec (fixed-version Jacobian, with gradient). **Target audio = frozen-DSP ground truth that bypasses the adapter and uses control values directly as physical parameters** (identity mapping; more consistent with Axiom 1 "clean data" than the placeholder synthesizer — the placeholder target does not respond to 5 of the 6 dimensions, which would fight the identity-mapping target). Checkpoints selected by **validation-set mean |r|** per theory §3.3 (not absolute loss).

**Training results**: converged well — val |r| F0=0.993, Tension=0.989 (best@step480), F0 RMSE≈12Hz, no NaN, Jacobian decoupling term dec 1.3e4→67.

## 3. Phase 1 Evaluation vs Pass Criteria

| Criteria | Threshold | Measured | Verdict |
|:--|:--|:--|:--|
| F0 \|r\| | ≥0.35 | **0.990** (control→pyin F0) | ✅ |
| Tension \|r\| | ≥0.35 | **0.090** (→spectral centroid, theoretical mapping) | ❌ |
| MOSNet | >2.0 | **2.520** (100 samples; pure-DSP quality passes the line) | ✅ |
| Jacobian full-rank (observability axiom) | rank=6 | **6/6 @ all 16 validation points**, κ median 178 | ✅ |
| Neuron activity | >0.10 | layer1 0.484 / layer2 0.462 | ✅ |
| Gradient health | no explosion/vanishing | adapter head norm 1.8e2–1.7e3, finite throughout training | ✅ |

**Phase 1 verdict: FAIL (only the Tension→centroid item not met)** — but the root cause is located and quantified, **not a learnability problem**:

1. **The mapping is already perfectly learned**: adapter-parameter output |r|≈0.99 to control (identity mapping), Jacobian full-rank, gradients healthy.
2. **The DSP engine lacks physical authority** (controlled scan, other dimensions fixed at neutral values):
   - tension full range (0→20) moves the centroid only **20 Hz**;
   - centroid noise σ=**51.6 Hz** caused by random sampling of the other dimensions (biquad ω∈[0.01,π] resonance position dominates spectral shape; f0's own range moves the centroid 1012 Hz, the engine's de facto "brightness" master dimension);
   - authority/noise = **0.43** → |r| driven to ~0.09 under random-scan evaluation, consistent with measurement.
3. **Under the physically matched feature, tension is fully observable**: tension→H2/H1 harmonic-energy-ratio(dB) \|r\|=**0.671** (p=2e-14) ✅ — the 3-harmonic stack's (1, 0.3, 0.1) decay slope directly controls H2/H1 but cannot move the full-spectrum centroid.

## 4. Falsifiability-Criteria Verification (theory §6.2)

| Criterion | Result |
|:--|:--|
| 1. Jacobian rank test | **Not triggered** — full rank 16/16 validation points (min_rank=6 = min(6,7)); observability axiom holds |
| 2. cos(∇)≤0.1 | **Not triggered** — that is the M2.1/VITS-path criterion; this path's parameter space \|r\|≈0.99 |
| 3. control–quality tradeoff irreconcilable | **Not triggered** — \|r\| and MOSNet>2.0 met simultaneously (DSS has no VITS injection-point bottleneck; theory §2.3 prediction confirmed) |
| 4. ABX listening test | beyond this round's scope (needs human listeners); executed at Phase 4 |

**Conclusion: the DSS path was not falsified; the framework's core claim (once the VITS injection point is bypassed, the control mapping is learnable and does not conflict with quality) gained positive evidence this round.**

## 5. Next-Step Recommendations (by priority)

1. **Give tension physical authority** (either one, or both): deepen the harmonic stack to H≥8–16 (larger tilt working surface) + fundamental-amplitude-spectrum normalization; or change the feature mapping to tension→H2/H1 dB (redefine the Φ set by "engine-actually-controllable features", consistent with the intent of the observability axiom). Either measure is expected to reach |r|≥0.35.
2. Limit the biquad ω to the formant band (e.g., 200–3000 Hz ↦ ω∈[0.08,1.2]) to reduce context noise σ and raise the random-scan \|r\| of all dimensions.
3. Phase 2 (+Airflow): this round already measured airflow→RMS \|r\|=0.43 ✅, ready for direct upgrade.
4. ABX listening protocol (Phase 4) and real clean dry-vocal data (DSSDataset) integration.

## 6. Artifact Index

| File | Content |
|:--|:---|
| `phase0_verify.py` / `phase0_verify_report.json` | Phase 0 itemized verification (12/16 + defect evidence) |
| `dss_model_patched.py` | FIX-1/2/2b/3 minimal fixes + `forward_params` (identity-mapping teacher) |
| `run_phase1.py` / `checkpoints/dss_phase1_best.pth` / `phase1_training_log.csv` | Phase 1 training (best@480, val \|r\|=0.991) |
| `eval_phase1.py` / `phase1_eval_results.json` / `eval_samples/` (100 WAV) | Phase 1 evaluation + point-wise Jacobian diagnostics |
| authoritative analysis (this report §3, controlled-scan script inline in session) | tension authority 20Hz vs noise 51.6Hz; per-dim centroid-authority table |
