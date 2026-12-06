# DSS Phase 1.1 — Two-Item Strengthening Verification Report (tension physical authority + ω band limiting)

> **Date**: 2026-09-03 · continuation of `DSS_Phase0_Phase1_Verification_Report.md`
> **Verification items** (last report §5 recommendations 1/2):
> 1. tension physical authority: deepen the harmonic stack to H≥8–16 + fundamental-amplitude-spectrum normalization, or change the feature mapping to tension→H2/H1 dB;
> 2. limit the biquad ω to the formant band (200–3000 Hz → ω∈[0.0785, 1.178]) to reduce context noise.
> **Engine**: `dss_model_v2.py` (H=12 unit-energy harmonic stack + τ decay slope + ω band), training in 4 iterations (v2→v2b→v2d→v2e, 500 steps each ≈13 min CPU), throughout `checkpoints/dss_phase1_v2_best.pth`.

---

## 1. Verification Item 1: tension Physical Authority — physical layer ✅ / feature layer ✅ / end-to-end centroid ⚠️

### 1.1 Physical authority (direct DSP scan, no adapter)

| Metric | v1 (3 harmonics 1/0.3/0.1, ω∈[0.01,π]) | v2 (H=12 normalized, ω band) |
|:--|:--|:--|
| tension full-range centroid authority | **20.0 Hz** | **1381.6 Hz (69×)** |
| authority/context noise | 0.43 | 3.71 |

### 1.2 New finding: authority-curve saturation (important)

v2's tension→centroid mapping is a **steeply saturated** curve: centroid 1824 Hz @τ=0 → 471 Hz @τ=5 → 443 Hz @τ=20. **All authority concentrates in τ∈[0,5]; τ∈[5,20] is only 28 Hz**. The `TENSION_MAX=20` configuration puts 75% of the control range in a dead zone. This explains why the end-to-end centroid |r| is still low (0.10–0.12): even with a perfect identity mapping, uniformly-sampled Pearson correlation is dragged down by the saturated curve, and brightness information lives only in the first quarter of the range.

### 1.3 Feature mapping changed to H2/H1 dB — **stable PASS ✅**

| Training round | tension→H2/H1 dB | tension→centroid | MOSNet |
|:--|:--|:--|:--|
| v2 (first training) | **0.750** | 0.009 | 2.547 |
| v2b (full-dim identity supervision) | **0.648** | 0.025 | 2.559 |
| v2d (orthogonalization + bounded sens) | **0.766** | 0.099 | 0.394 ⚠ |
| v2e (peak normalization + r≤0.95) | **0.770** | 0.123 | 0.612 ⚠ |

H2/H1 is a scale-invariant feature, **|r| ≥ 0.65 across all four rounds** (threshold 0.35) — decay-slope τ's control of H2/H1 is direct and strong. The previous round's feature-redefinition recommendation is confirmed.

### 1.4 Incidental finding: DSP-level brightness↔MOSNet tradeoff

MOSNet (trained on natural speech) scores **bright multi-harmonic buzz** very low: rounds v2/v2b have MOS 2.55 because dimensional collapse keeps output on the dark pure tone (τ≈10); once the identity mapping truly takes effect (v2d/v2e), the full-range τ sweeps through the bright-buzz region and MOS drops to 0.39–0.61 (v2d 86/100 samples clipped: resonance r=0.99 peak gain ~50 × bright spectrum × airflow≤2 → peak 2.2; v2e after peak normalization + r≤0.95 partially relieves to 0.61). **Conclusion: within this pure-DSP engine, "centroid authority" and "MOSNet>2.0" physically conflict** — not a learning problem but an excitation-waveform design problem; a glottal-like pulse excitation (e.g., LF spectral envelope) or perceptual smoothing of the buzz is needed going forward.

## 2. Verification Item 2: ω Limited to the Formant Band — ✅

| Metric | v1 (ω∈[0.01, π], 25Hz–8kHz) | v2 (ω∈[0.0785, 1.178], 200–3000Hz) |
|:--|:--|:--|
| ω's own centroid authority (single-dim scan) | spectral-shape dominant term | **4.3 Hz** (effectively tamed) |
| larynx_r centroid authority | 29.9 Hz | 13.8 Hz |
| attack centroid authority | 29.0 Hz | 3.0 Hz |

ω's full-range frequency scan went from "can place the resonance anywhere (incl. near 8kHz)" to 4.3 Hz in the band — non-tension dimensions' interference with the centroid is eliminated; the context-noise source shifts from "ω-dominant" to "f0 and tension themselves" (f0 authority 1160 Hz is reasonable; F0 is natively the pitch/brightness master).

## 3. Training-Stability Discovery Chain (located progressively across 4 iterations; all apply to Phase 2+)

| Round | Symptom | Root cause | Fix |
|:--|:--|:--|:--|
| v2 first training | centroid \|r\|=0.009, audio amplitude tiny | **unsupervised dimension collapse**: airflow gain 0.041 (output≈0.04, float32 noise floor drowns the centroid), ω clamped at band edge (gradient 0), r→0.14 | full 6-dim identity supervision (teacher provides all ground truth) |
| v2b | identity supervision still suppressed (par≈0.25) | **decouple's diag(JᵀJ)→1 unit-scale target is scale-arbitrary**, original magnitude ~1e4 (λ=0.01 equivalent 100) crushes the identity term | decouple changed to pure orthogonalization (normalized off-diagonal) |
| v2c | NaN (within 1 step) | normalized correlation divides near-zero-sensitive columns by 1/nrm² (attack's column norm≈0 after the non-differentiable envelope) | compute only over "active column pairs" (diagonal > 1%·max) |
| v2c' | f0 loss bursting to 25935, \|r\|f0 stuck at 0.51 | **sens=−‖J‖²_F unbounded** (bursting to 5.9e5; the theory original is −σ_min; dss_train's Frobenius norm is described as its own "efficiency approximation") | bounded surrogate −σ_min/σ_max; SVD backward NaN on degenerate matrices → stable diagonal surrogate (weakest/strongest column-energy ratio) + skip non-finite steps |
| v2d | MOSNet 0.39, 86/100 clipped, tension→RMS 0.91 (amplitude coupled into the tension direction) | resonance r=0.99 peak gain ~50 × bright spectrum × airflow≤2; adapter learns airflow↔tension anti-correlation | excitation peak normalization (÷Σ\|w\|), r∈[0.5,0.95], λ_dec→0.1, control sampling aligned to the r band |
| v2e | MOS 0.61 (still <2); audio-layer coupling cos_max=1.0 not reduced (dec 0.99→0.85) | perceptual quality of the buzz excitation; intrinsic coupling of the single-resonator chain | left to Phase 1.2 (see §5) |

## 4. Overall Verdict (for the two items)

| Verification item | Verdict | Basis |
|:--|:--|:--|
| 1a. harmonic-stack deepening + normalization (physical authority) | **✅ confirmed** | DSP-layer authority 20→1381.6 Hz (69×); but curve τ≈5 saturated |
| 1b. feature mapping tension→H2/H1 dB | **✅ passed** | four-round training |r|=0.65–0.77 ≥ 0.35, scale-invariant, stable |
| 2. ω limited to the formant band | **✅ confirmed** | ω centroid authority down to 4.3 Hz, non-tension interference eliminated |
| end-to-end Phase 1 re-verdict (centroid version + MOS>2.0) | **⚠️ not passed** | saturated curve (§1.2) + brightness↔MOS physical tradeoff (§1.4); not a learning problem |

All other metrics held throughout this round: F0→pyin \|r\|=0.99, Jacobian full rank 16/16 points (observability axiom continues to hold), neuron activity 0.44–0.49, no NaN.

## 5. Next Steps (Phase 1.2 recommendations)

1. **τ range remapping**: `TENSION_MAX` 20 → 4 (or τ = 4·sigmoid(z)), align the control range to the authority region [0,5]; expected large increase in end-to-end centroid |r|.
2. **Excitation perceptual quality**: glottal-like pulse (LF model) or spectral-tilt smoothing of the harmonic stack, to resolve the bright-spectrum↔MOS tradeoff; this is the necessary condition for achieving "MOS>2.0 and full-range brightness".
3. **Audio-layer decoupling**: continue raising λ_dec or per-dimension grouped orthogonalization; the current single-resonator chain cos_max≈1.0 shows the 6 dimensions are strongly coupled at the audio layer (coexisting with full-rank Jacobian: full-rank ≠ near-orthogonal).
4. Phase 2 (+Airflow): airflow→RMS this round 0.52–0.63 ✅, to be merged after the above 1–2.

## 6. Artifacts

`dss_model_v2.py` (CHANGE-A/B/C engine), `run_phase1.py` (full-dim identity supervision + stable Jacobian regularization + NaN protection), four-round logs `phase1_v2{,b,c,d,e}_run.log` / `checkpoints/dss_phase1_v2_{best,final}.pth` (currently v2e), `phase1_v2_eval_results.json` (v2e full metrics), `eval_samples_v2/` (100 samples).
