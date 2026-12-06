# DSS V4.1-B1 — Rental-GPU Training & Machine-Verifiable Gates Report

**Component:** V4.1-B1 flow-M6 training (primary path) + V4.1-CTRL control arm
**Date:** 2026-09-18 · **Device:** rented GPU (cuda) · **Evidence:** `v41b1_gates_out.json` (16 real windows × 5 seeds) · **Commit:** `176f26e`

## 1. Training acceptance — CLEAN (all runbook criteria met)

| run                                                              | steps / wall     | guard-skips | loss           | α                       | checkpoint           |
| :--------------------------------------------------------------- | :--------------- | :---------- | :------------- | :---------------------- | :------------------- |
| V4.1-B1 flow-M6 (L_fm+L_band+L_phys, no discriminator)           | 60,000 / 8,460 s | **0**       | fm 2.93 → 0.50 | stable 0.094 ∈ (0, 0.3) | `v41b1_final.pth`    |
| V4.1-CTRL deterministic M6 (control arm for V4.1-01 attribution) | 6,000            | **0**       | —              | —                       | `v41_ctrl_final.pth` |

## 2. Gate results — 3 PASS / 3 FAIL-finding (6 machine-verifiable gates; honest record)

| gate | result | key numbers |
|:--|:--|:--|
| V4.1-02 A12 bounded residual | ✅ 4/4 | α∈[0,0.3] by construction; rms(α·Δy)/rms(y_dsp) = **0.119 < 0.3**; out-of-band 0.21% (<10%) |
| V4.1-06 band decomposition | ✅ 4/4 | per-band in-band energy **0.992–0.999 ≥ 0.8** |
| V4.1-05 RTF (phase acceptance) | ✅ | 8-step **0.0442 < 0.05** (16/32-step 0.086/0.172 — informational) |
| V4.1-09 A17 stochastic contract | 🟽 6/7 | A17 seed contract 4/4; onset/centroid pass; **f0 Var median 5.785¢ vs <5¢ spec** (σ≈2.4¢; worst window 47.2¢; reproducible ×5) |
| V4.1-08 Zbio ablation | 🟽 1/2 | **REAL finding — removing Zbio shows NO degradation**: LSD 13.594 (without) vs 13.527 (with; 0.07 dB better WITHOUT; 62% windows worse with); M6-vs-DSP passes (13.594 < 13.645) |
| V4.1-03 control stability | 🟽 7/10 | tension/larynx/leakage PASS; DSP-floor Spearman **0.536 FAIL** (LF period-doubling region); final pitch −0.286 FAIL; attack corr 0.938 < 0.99 marginal |

Deferred (not FAIL): V4.1-01 human MOS/A-B (needs the DATA-05 campaign on the trained chain), V4.1-04 perceptual embedding (no embedder weights on the remote box), V4.1-07 discriminator health (adversarial route terminated — optional ablation only).

## 3. Reading

1. **Training-side acceptance is complete** — finite losses, monotone fm, zero guard-skips, architecturally-bounded α, deterministic ckpts. **V4.1-B1 acceptance unblocks: V4.2-C1 full close → V4.2-C2 two-stage FT**, and opens the FD Adoption Decision Gate window (before V4.0-D1).
2. **V4.1-08 is the load-bearing finding:** the residual layer currently extracts ~no value from Zbio conditioning (ablation slightly IMPROVES LSD). The gate did exactly what it was designed to do — "prove the conditioning does real work" — by failing. Prime suspects for C2 Stage-1: the per-band gates are **zero-initialised** (`nn.init.zeros_`), leaving the Zbio pathway under-trained; and the residual may be largely predictable from y_dsp alone. The joint graph's Zbio→cond path + decoder-only FT is the designated instrument to make conditioning earn its keep (re-run V4.1-08 after C2 as the closure criterion).
3. **V4.1-09/03 failures are marginal and localised** (f0 var 16% over spec with worst-window concentration; DSP-floor Spearman failure inside the LF period-doubling region — plausibly an observable-extraction artifact interacting with the physical floor). Both are C2 Stage-1 targets alongside physics-consistency pressure; A6 keeps f0 bio-untouched at the architecture level.
4. LSD levels (~13.5 dB) use the real-window spectral convention — NOT comparable with the geometry-domain 2.58 dB lineage; the meaningful in-convention comparisons are M6-vs-DSP (residual helps) and Zbio-on/off (currently inert).
5. RTF consistency check: T1-3a instrumentation predicted 0.074 CPU (untrained); the cuda 8-step 0.0442 passes phase acceptance — the <0.05 line held up.

## 4. Disposition

- V4.1-B1 training acceptance recorded; production flow-M6 weights exist (`v41b1_final.pth`) — the L4 weights slot in the product manifest is now fillable pending the C2 shipping decision.
- Three FAIL-findings registered as C2 design inputs (Zbio→residual value; f0/onset observable stability; final-output f0 identity) — none block C2 launch; all three gates re-run after C2 as closure criteria.
- Mainline next: **V4.2-C1 full close → V4.2-C2 Stage-1 (decoder-only)**, then Stage-2 progressive unfreeze on the joint graph with drift rollback.
