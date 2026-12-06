# DSS V4.1 Flow-Match M6 — Code-Level Implementation & Smoke Verification Report

> **Date**: 2026-09-15 · Engine: `m6_flowmatch.py` (conditional flow-matching residual renderer, v4.1 primary path) + `m6_resnet.py` (A12 hard constraint)
> **Decision basis**: `docs/modules/M6_Renderer/DSS M6 Strategic Correction_ From Adversarial Detour to Physics-First Flow-Match.md` (v2.1 Final) — adversarial M6B GAN route terminated; physics-first flow-matching is the primary path. Design spec: `docs/design/DSS_Architecture_v4.0_Plan.md` §4.4 (A12 α=α_max·sigmoid, 8-step Euler RTF<0.02, per-band Zbio, physics-consistency, A17 seed contract).
> **Snapshot**: `DSS_project/` (ad-hoc working tree of repo `724ad61`); result JSON `v41_flow_verify.json`; verification binary `verify_m6_flow_v41.py`
> **Scope positioning**: **code-level implementation + local-CPU smoke battery (14/14)** of the four A-tier V4.1 building blocks. It is deliberately NOT the rented-GPU acceptance gate — the plan's real gates (V4.1-01..09: 8-step≈64-step perceptual tolerance, corpus-wide α-bound/out-of-band audit, RTF<0.02 on GPU, embedding cosine ≥15% improvement, Zbio-ablation degradation, A17 seed battery; discriminator collapse-free applies only to the optional GAN ablation path) require the waveguide-corpus training run (V4-DATA-1 → rented GPU) enumerated in the "Remaining work" section.

---

## 1. Implementation (as delivered)

### 1.1 A12 hard constraint — `m6_resnet.py`
`α = α_max·sigmoid(α_raw)`, `α_max = 0.3`, α-init ≈ 0.1 (raw −0.6931 ≈ sigmoid 1/3). This is a **non-bypassable architectural constraint, not a monitor or soft guard**: σ(a) ∈ (0,1) ⇒ α ∈ (0, 0.3) for every finite and ±∞ raw value. The bound is enforced at the residual injection site (`y_final = y_dsp + α·Δ̂`) — it cannot be skipped, overridden, or scheduled away by any training objective, including adversarial ones. It supersedes the previous softplus α ≥ 0 form and its `max=1.2` clamp (the old value would have violated the §4.4 bound). `verify_m6_hook.py` alpha reporting updated to the new form.

### 1.2 Conditional flow-matching renderer — `m6_flowmatch.py` (new)
- **`M6FlowRenderer`**: reuses the M6.0 causal Conv1D waveform encoder + FiLM(Zbio⊕6D, time-resolved to audio-rate) + 4-band branch heads (R_timing 0–80 Hz / R_periodicity 80–800 / R_resonance 800–2400 / R_noise 2400–7800) as the shared causal context (the reusable M6 conditioning / band-rendering components); **replaces** the deterministic Σbranch Δy head with a conditional flow-matching velocity field. The v4.1 renderer is not "M6 ResNet + flow loss" — it is a fundamentally different generation mechanism (ODE-solved flow field) that shares the upstream conditioning infrastructure.
- **`FlowVelocityNet`**: 1-D U-Net (levels 32/64/128, siLU, FiLM modulated by pooled cond + sin(time) embedding) — v_θ(x_t, t, cond). Training objective is conditional flow matching (Lipman et al. 2023): `L_fm = E‖v_θ(x_t,t,cond) − (Δ−x0)‖²` over `x_t = (1−t)x0 + tΔ`, x0~N(0,1), Δ = offline band-limited residual target (reused `m6_resnet.band_targets` / M6.0-02 verbatim).
- **Samplers**: 8-step Euler (default) and midpoint; both ODE-solve the same trained field from x0→Δ̂; `y_final = y_dsp + α·Δ̂`.
- **`train_loss`**: L = fm + band (band-separation on branches) + phys (physics-consistency) + optional perceptual (V4.1-04), each with a weight.

### 1.3 Physics-consistency loss — `physics_consistency_loss`
Two terms against the offline band-limited target: (a) **band leakage** — out-of-band energy of the flow residual relative to the physics-target's band occupancy; (b) **bounded magnitude** — relu(‖α·Δy‖²) ≤ ‖Δ‖² (A12 bounded-residual semantics, A13 warmup floor).

### 1.4 Per-band Zbio conditioning — `per_band=True` branch
Each residual band gets a learned linear gate on Zbio⊕6D (`band_gates`) that modulates its branch (Z_expression→R_periodicity, Z_airflow→R_noise routing per plan §4.4); the fused gated-band signal is an extra input channel of the velocity net. Default is off (base model unchanged).

### 1.5 Perceptual alignment hook (V4.1-04) — `PerceptualEmbedder`
Frozen external embedder (HuBERT via transformers; CLAP slot reserved) loaded only if a weights path is provided; otherwise a clean no-op returning 0 loss, so local CPU training never hard-requires the embedder. `perceptual_loss` = 1 − cosine(pooled embeddings). Weights are frozen at load; the forward runs under the caller's grad mode so the renderer receives gradient through the frozen embedder.

### 1.6 A17 stochastic-causality contract (sampler API)
`sample(y_dsp, zbio, controls, steps=8, euler_scheme=..., seed=None)` — equal `seed` ⇒ **bit-identical** y_final; draws flow through a generator-local RNG and never mutates the global torch RNG state; `seed=None` ⇒ fresh entropy draw (stochastic singing).

## 2. Verification Results (local smoke battery, `verify_m6_flow_v41.py`)

**14/14 PASS; exit code 0.** Result payload: `v41_flow_verify.json`.

| Test | Gate | Detail | PASS |
|:--|:--|:--|:--|
| T1 | V4.1-02 (A12) | α = α_max·sigmoid over ±∞/finite raw: −1e9→0.0000, −5→0.0020, −0.7→0.0995, 0→0.1500, 3→0.2858, 5→0.2980, 1e9→0.3000 (σ≤1 ⇒ α≤α_max; f32-domain bound holds exactly) | ✅ |
| T2 | V4.1-09 (A17) | equal seed → bit-identical (diff 0.00e+00); different seed → differs (6.4e-01); global torch RNG state untouched; seed=None → entropy draw differs (5.7e-01) | ✅ |
| T3 | V4.1-A1 | 8-step Euler + midpoint finite, aligned dims, same field (rel diff 0.000); synthesis bound α·max‖Δy‖=0.432 ≤ 2·y_dsp peak=0.414×2 — **note: this verifies the α-injection bound only; full residual-spectrum energy cap and physiological-band constraints still require V4.1 acceptance testing** | ✅ |
| T4 | V4.1-A1/B1 | CFM loss finite (fm=1.0089, band=0.7713, phys=0.7666); backward reaches in_conv/film/velnet/alpha (dead: none) | ✅ |
| T6 | V4.1-A3 | per_band model runs (+8-wide input), loss finite, backward reaches gates/velnet/alpha (dead: none) | ✅ |
| T7 | V4.1-04 | perceptual no-op without weights (loss=0.0, available=False, no crash); mock embedder alignment ≠0 / identical=0; backward reaches renderer (dead: none) | ✅ |
| T5 | V4.1-05 (record) | mean 871.8 ms per 1 s audio on CPU → RTF ≈ 0.872 (CPU, unoptimized); **GPU RTF < 0.02 remains a rented-GPU gate** | ✅ (record only) |

## 3. Key Findings

1. **The 8-step sampler is self-consistent before any training**: Euler and midpoint reproduce the same field trajectory (rel diff 0.000) and stay finite at full 0.8 Mp-timestep — no blow-up in the solver itself. Perceptual tolerance vs 64-step is a training-time property and is deliberately **not claimed** here.
2. **A12 is a true hard bound by construction**: α saturates at 0.30000001192 (= float32 encoding of 0.3) for raw → +∞; in the f32 domain α ≤ α_max holds exactly. No clamping, no monitoring, no schedule.
3. **A17 is enforced at the sampler API only**: reproducibility comes from a generator-scoped draw — global torch RNG is provably untouched, so stochastic extension (different `seed` per render pass) cannot perturb anything else in a training/eval harness.
4. **Perceptual + physics losses are closed-loop and backward-complete, yet severable**: without embedder weights the perceptual term is exactly 0 (local CPU training harmless); the physics-consistency leash ties flow energy to the offline band-limited target without any new differentiable filter in the graph (band targets stay constants).
5. **M6B GAN route terminated — high-risk optimization regime, not a universal GAN indictment**: The M6B experiment (`train_m6b.py --gan`) entered a structurally high-risk optimization regime: a deterministic residual renderer trained under adversarial pressure (WGAN-GP, λ_gp=10, adv_w=1.0) while the residual branches lacked sufficient hard output bounds. The observed failure chain was: uncontrolled residual growth (`|dy|/|res|` ≈ 500+ by step 1650) → discriminator/generator imbalance → gradient/loss spikes → guard triggered → G updates skipped (1357/3000 steps) → EMA reference frozen → persistent zombie training. The recovery guard itself contributed to failure persistence: once triggered, repeated generator skips prevented the EMA reference from recovering, creating a prolonged dead-training state. The regression baseline (`m6b_final`) outperformed the best GAN checkpoint (STFT=1.3304, band=0.0965), confirming no perceptual advantage was gained from the added adversarial complexity. **This constitutes an implementation-level failure of this specific adversarial residual architecture — it does not establish that GAN/adversarial learning is universally unsuitable for speech synthesis.** `m6_discriminator.py` is retained only as the optional, strictly-gated ablation input: any future GAN ablation must (a) pass Tier-1 and Tier-2 regression gates without degradation, AND (b) demonstrate MOS/A-B improvement on top of the validated Flow-M6 baseline.
6. **Flow-M6 status: structurally verified, full-scale training not yet validated**: The 14/14 smoke battery confirms that the Flow-M6 architecture is structurally sound — A12 α-bound holds by construction, A17 stochastic contract is enforced at the sampler API, 8-step Euler/midpoint solvers are self-consistent, FM backward reaches all critical parameters, and per-band/perceptual hooks are functional. However, this is **smoke/structural verification only**. Full-scale training stability, perceptual superiority over the regression baseline, long-sequence coherence, mode-collapse freedom, and MOS/A-B validation all remain to be established on rented GPU with the waveguide corpus.

## 4. Artifacts

- `DSS_project/m6_flowmatch.py` — flow-matching M6 renderer (renderer, U-Net velocity net, physics-consistency, per-band gates, perceptual hook, A17 sampler)
- `DSS_project/m6_resnet.py` — A12 α=α_max·sigmoid(a) hard bound (modified); `band_targets` reused verbatim
- `DSS_project/verify_m6_flow_v41.py` — smoke battery (14/14)
- `DSS_project/v41_flow_verify.json` — per-test results, α tabulation, CPU RTF
- `DSS_project/verify_m6_hook.py` — M6.0-01/02/03 hook gate with updated A12 alpha reporting (no regression from the A12 change; M6.0-02 FAIL is a pre-existing domain drift from the 2026-09-13 v4.0-corpus re-render against the 2026-09-09 v6-era checkpoint — unrelated to this change, tracked in the checklist)

## 5. Remaining Work (rented-GPU / corpus gates)

1. **V4-DATA-1 + V4.1-A2**: run the waveguide-corpus band-limited target pipeline (`band_targets` on the new v4.0 corpus). The corpus inventory contains 45,592 indexed pairs (OpenSinger 42,352 + OpenCPOP 3,240); after S2 alignment filtering the effective B-stage training pool is reduced to ≈41.6k usable pairs — do not conflate the raw index count with the usable training pool.
2. **V4.1-B1 training run** (rented GPU, successor to the archived M6B route): frozen L1+L3, train flow-M6 with L_fm + L_band + L_physics (+ perceptual when weights are available), cosine LR, grad-clip, checkpoint policy. **This is a full-scale validation run — Flow-M6 has NOT yet been proven training-stable at scale; that proof is this run.**
3. **Acceptance gates after training**: V4.1-01 (ΔMOS ≥ +0.5, 95% CI LB>0 via DATA-05), V4.1-02 (corpus-wide α∈[0,0.3] + ‖α·Δy‖/‖y_dsp‖<0.3 + **full residual-spectrum energy cap / out-of-band<10%** — extending beyond the T3 α-injection bound), V4.1-05 (RTF<0.05 on GPU — the CPU RTF≈0.872 recorded here is informational only), V4.1-06 (band fraction≥0.8), V4.1-08 (Zbio-ablation), V4.1-09 (A17 batch battery), V4.1-C4 (control stability re-run).
4. **Optional GAN ablation (strictly gated)**: permitted only AFTER Flow-M6 baseline passes Tier-1/Tier-2 acceptance. The ablation must re-pass Tier-1 (A12/A17/control-stability) and Tier-2 gates without regression AND demonstrate MOS/A-B gain over the baseline; a MOS gain alone, in the absence of Tier-1/Tier-2 clean re-pass, is insufficient for retention. The M6B GAN checkpoints (`m6b_gan_step035000`, etc.) are retained only for forensic ablation, not as a resumable mainline.