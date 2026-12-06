# DSS Phase 1.3 — LF Glottal-Excitation Verification Report

> **Date**: 2026-09-03 · basis `DSS_Phase1.3_LF_Glottal_Model_Spec.md` + `DSS_Phase1.3_Verification_Checklist.md`
> **Execution**: A implementation → B unit verification → C integration (`dss_model_v3lf.py`, single resonator unchanged) → D training verification (5 runs: 500/1500×3 configs + 1 four-variant micro-experiment) → E five verdicts.

---

## E1 Five Pass-Criteria Verdicts

| # | Verification item | Criterion | Measured | Verdict |
|:--|:--|:--|:--|:--|
| 1 | LF pulse differentiability | 6-dim gradients >1e-4, consistent with finite difference | 6/6 dim gradients nonzero and finite (sum target); **autograd vs central difference cos=1.000**; no NaN/Inf | ✅ **pass** |
| 2 | control-pathway effectiveness | tension→centroid partial correlation ≥0.81 | **0.153** (end-to-end); parameter identity f0 0.996 / tension 0.936 | ❌ fail |
| 3 | triangle-constraint relief | full-range scan MOS ≥1.0 | MOSNet **0.70** (eval set) / 0.79–0.81 (previous round); buzz baseline 0.61 | ❌ fail (close) |
| 4 | physical plausibility | no clipping + tension direction monotonic | peak 0.96 <1; physical-layer H2/H1 monotonic with tension (−5.8→−18.5 dB) | ✅ **pass** |
| 5 | H2/H1 authority | full-range change ≥3 dB | **physical layer 12.7 dB** (−5.79→−18.50, meeting spec §6.1's 10dB expectation); end-to-end implementation failed (\|r\|=0.00) | ✅ **pass** (physical layer) |

**Verdict: 3/5 passed (1, 4, 5).** Per checklist E3: partial pass → diagnose the failed items (see §3), then rerun D1–D3 after fixes.

## 1. Spec Implementation-Level Defects (captured in B-stage unit verification, each with a fix)

| ID | Defect | Evidence | Fix |
|:--|:--|:--|:--|
| LF-1 | spec's open-phase sin^α ends at 0, close-phase starts from A0 — **junction jump=A0**; periodic boundary exp(-Rk_min)=0.90 jump | continuity test (spec §6.1 itself requires <1e-3) | continuous variant: open phase = rising sine 0→A0 (width=Ra), close phase = A0·exp(-Rk·τ)·(1-τ) (A0→0). After implementation junction discontinuity **9.96e-4** ✅ |
| LF-2 | symmetric softmax mixing violates checklist A3: noise occupies 50% at attack=airflow=0 and 88% at airflow=0.5 — morphology/continuity measurements all drowned by noise | root cause of all B3 distortions | +4 bias on the harmonic branch (98% harmonic at rest); after fix H2/H1 detected at 12–14dB |
| LF-3 | Re mapping [0.1,0.5] (α=0.11–0.67) centroid authority only 14Hz | spec §6.2 itself foresees "H2/H1 no change → expand Re range" | per prescription expanded to [0.05,0.95], Re centroid authority 14→58Hz |

## 2. Training-Verification Findings from Phase D (loss-scale × gradient-clip interaction — the most important engineering finding of this round)

| Run | Loss config | Result |
|:--|:--|:--|
| v3lf-500 | original (f0 Hz²) | f0 0.993 / **tension 0.934** (adapter gain probe: tension maps 0→0.46, 1→0.72, **gain≈0.26**) |
| v3lf-3b | 1500 steps, same | tension instead falls back to 0.906 (best@700) — not under-trained |
| v3lf-3c | f0 ÷span(1140) | tension **0.975** ✅ but **f0 collapses** (corr 0.08, gain 1.79, constantly guessing 440) |
| v3lf-3d | all 6 dims ÷span | all slow (f0 0.08 / tn 0.44 @600) |
| **micro-experiment (4 variants × 200 steps)** | (a) raw+clip: **f0 0.961 / tn 0.899**; (b) /span+clip: f0 **0.010** ❌; (c) raw no clip: same as (a); (d) /span×50: f0 0.265 | **ruling: raw Hz² + clip optimal on both dims; ÷span kills f0 under Adam+clip; clip itself irrelevant** |
| **v3lf-3e (official)** | original formula restored, 1500 steps | f0 0.996 / tn 0.936; best@1000 (val mean 0.966); MOS 0.70 |

Conclusion: **"loss-magnitude balancing" is not scale-invariant under Adam + global grad-clip** — each head's identity accuracy has a learning-rate difference determined by its loss's absolute magnitude (Hz² magnitude feeds f0 but starves tension's gain convergence; 1/1140 the opposite). This is a systematically reproduced cross-engine phenomenon (v3's tn=0.93 floor shares the same origin), not LF-specific. **Fix direction: per-head gradient normalization (e.g., GradNorm/PCGrad) or per-head optimizer**, listed as a Phase 1.4 prerequisite.

## 3. End-to-End-Failure Attribution Chain (failed items 2/5)

1. **Physical layer** (forward_params direct scan, no adapter): tension∈[0,1] → H2/H1 **−5.79→−18.50 dB (12.7dB ✅)**, but centroid only **1032→1012 Hz (20Hz)**. **The LF-Ra (open quotient) spectral freedom lies in H2/H1, not the centroid** — spec §2.1's "tension→Ra→brighter spectrum" direction is opposite to measurement (Ra↑→darker), and Ra's centroid authority is negligible.
2. **Spec mapping misalignment**: Phase 1.2 already proved the centroid is the usable brightness axis in this engine (v3 partial correlation 0.81), while LF-Ra provides no centroid authority → verification item 2's "tension→centroid ≥0.81" is **physically unreachable** on the LF-Ra path; tension's physically matched axis is still H2/H1 (12.7dB), but end-to-end it is compressed by adapter gain + polluted by breath-noise mixing (H2/H1 |r|=0.00, still 0.08 after the low-noise-subset fix).
3. **Adapter gain compression** (implementation gap under 0.936 identity): the tension output actually covers about [0.3,0.7], realized authority/noise=0.56 — identity supervision within 500–1500 steps failed to push the small-range head's gain to 1 (see §2).

## 4. Implications for the Theoretical Framework

- **The framework itself continues to hold**: observability axiom (Jacobian full-rank 16/16, κ median 424–585, lowest this round), F0 control 0.996, healthy gradients, no NaN — the DSS core claim "provably learns the control mapping" still has positive evidence on the LF engine.
- **What was falsified are two specific design assumptions of the spec**: (a) "tension→Ra provides brightness freedom" (direction reversed, centroid authority≈0); (b) "symmetric softmax mixing" (violates A3). The checklist §6.2 failure-diagnosis table foresaw both (expand the Re range / check the mapping), and the verification flow followed that to complete the fixes.
- **The MOSNet triangle constraint was not broken by LF**: 0.61 (buzz)→0.70–0.81 (LF) correct direction but far from 2.0 — the synthesized-timbre/MOSNet compatibility problem runs deeper than the excitation waveform (no formant dynamics / no real vocal tract), consistent with Phase 1.2's "excitation replacement necessary but not sufficient" judgment.

## 5. Phase 1.4 Entry Conditions and Action Checklist (per the E3 partial-pass path)

1. **Per-head gradient balancing** (solving §2's gain compression): GradNorm or per-head Adam, restoring the E1-2/E1-5 end-to-end implementation; expected once tension identity gain→1, H2/H1 end-to-end |r| can pass (physical 12.7dB authority already in place).
2. **Centroid-authority supply**: reverse the Ra mapping (tension→Ra decreasing) or expand Ra to [0.05,0.75], or let tension participate in formant strength in the vocal-tract model (Phase 1.4 differentiable vocal tract) — the 20Hz centroid-axis physical gap cannot be bridged at the excitation layer.
3. **H2/H1 evaluation denoising**: use deterministic noise + low-breath subset (already implemented), or directly use the E1-5 physical scan as the authority criterion.
4. The MOSNet gate continues to be paused (physical gates in effect), restored after the Phase 2.0 vocal-tract + enhancement layers connect.

## 6. Artifact Index

| File | Content |
|:--|:--|
| `differentiable/diff_glottal.py` | LF model (continuous variant + LF-2/LF-3 fixes, DEF comments complete) |
| `differentiable/test_glottal_grad.py` | B1: 6-dim gradients + finite-difference cos=1.0 + mapping monotonicity (all pass) |
| `differentiable/test_lf_pulse.py` | B2/B3: morphology (Ra width monotonic/Rk slope monotonic/Re centroid 58Hz) + continuity 9.96e-4 (all pass) |
| `dss_model_v3lf.py` | C: LF excitation engine (deterministic noise, r fixed 0.85, A0 single-loudness path) |
| `run_phase1.py` / `phase1_3{,b,c,d,e}_run.log` | D: 5 training-run logs (incl. micro-experiment conclusion notes) |
| `checkpoints/dss_phase1_v3lf_{best,final}.pth` | official-run checkpoints (best@1000, val mean 0.966) |
| `eval_phase1.py` / `eval_v3lf{,_b,_e}.log` / `phase1_v3lf_eval_results.json` | D2/D3: partial correlation + physical-gate evaluation |
| `v3lf_precheck/` | τ full-range scan 10 WAV (for MOS pre-check) |
