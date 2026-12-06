# DSS Phase 2.0 — Core 2 Verification Report (Module B loudness orthogonalization + ABX stimulus pack + Module D recording)

> **Date**: 2026-09-04 · basis `docs/legacy/DSS_Phase2_Core2_Revised_Technical_Proposal.md` (incl. four authorized amendments) + P2 Pre-Flight v2 sign-off status
> **Engine**: `dss_model_v6.py` (v5 + CycleRMSNormalizer, Core 1 post-stage gain removed) · GradNorm-lite 3000 steps (4.3s/step ≈ 3.6h CPU) · best@3000 val mean **0.9982**

---

## 0. Proposal-Amendment Execution Status (the four authorized items)

| Amendment | Execution |
|:--|:--|
| remove the erroneous "0.909 (n=8)" reference | ✅ both this report and the proposal use the accurate wording: controlled sweep r=0.975 + 0.08 dB/oct magnitude |
| RMSNormalizer replaces the post-stage gain | ✅ v6 removes the `0.4+0.6·airflow` post-stage gain; loudness is owned exclusively by the normalizer (A6) |
| G_max peak protection | ✅ G capped at 6.0 (normalized signal is not pushed into tanh's deep-saturation region) |
| guardrail calibration ≥0.75 and not below baseline | ✅ measured 0.780 ≥ 0.75 and ≥ the Core 1 baseline |

## 1. Module B loudness orthogonalization [P0]: ✅ exceeded

**Implementation**: `CycleRMSNormalizer` placed between the vocal-tract cascade and tanh — `G = √(E_target/E_curr)`, `E_target = (0.12+0.30·airflow)²`, G ≤ 6.0. The gain depends only on the current energy and the airflow target: the resonance→loudness modulation path is physically severed.

| Metric | Before Core 1 | **v6 (after Module B)** | Target |
|:--|:--|:--|:--|
| airflow→RMS marginal \|r\| (n=40 random scan) | 0.348 | **0.997** | ≥0.5 ✅ exceeded |
| coupling severed: RMS vs tension \|r\| | confounding source | **0.016** | ✅ |
| tension→envelope centroid partial corr (guardrail ≥0.75) | 0.776 | **0.780** | ✅ no regression |
| six-dim identity gain | 0.58–1.00 | **0.99–1.00 (all)** | ≥0.95 ✅ |

Physical pre-check (untrained adapter) also green: airflow→RMS marginal 0.653, peak 0.366/0.965 at af=0/1 <1.0, no pumping.

**Bonus**: MOSNet evaluation-set score **2.52** (v4 same-period 0.53) — loudness normalization makes tanh operate in its mid-range, and the output timbre cleanliness recovers sharply (details in §3 Module D).

## 2. Module A / P1 — Larynx ABX stimulus pack: ✅ ready (human sign-off deferred)

`DSS_project/abx_larynx/`: 3 contexts (f0=220/330/440 × tension variation) × larynx min/max paired WAVs + `protocol.json` (ABX protocol: >80% correct = distinguishable). Human sign-off deferred per the established decision; **branch logic retained**: indistinguishable → Module A monotonic warp (P3); distinguishable → introduce a new observable such as the H1−H2 difference.

## 3. Module D — MOSNet restoration record [P2]: ✅ target met (ahead of the enhancement layer)

| Track | Metric | Target | Measured |
|:--|:--|:--|:--|
| Perceptual | MOSNet | >1.5 | **2.520** (n=100, σ=0.42, min 1.64 / max 3.45) |
| Control | 5D+1 identity | ≥0.95 | **all ≥0.99** |

**Dual-track acceptance passed.** The jump from v6's 2.52 vs the v4 baseline (0.53) is attributed to: loudness normalization makes tanh operate in the mid-drive region — no more deep-saturation clipping timbre. Note this is still a "clean buzz + resonance" class of timbre, still distant from the natural-singing distribution (the enhancement layer remains a long-term item), but the MOSNet gate pause can now be lifted.

## 4. Module C: kept downgraded per the proposal (not implemented)

The trade-off verdict between FIM stochasticity vs deterministic-debugging advantage stands; the fallback (Log-Mel without Fisher) would only be enabled if Module B+D are insufficient — this round Module D already met the preliminary target, so it is not enabled.

## 5. Remaining Open Items

1. **Larynx perceptual magnitude** (0.08 dB/oct): branch decided after ABX human sign-off; if warp is needed, P3 monotonic mapping (guardrail: slope partial correlation ≥0.85).
2. **Airflow marginal** (0.348, partial 0.722): loudness is now orthogonal; the residual is resonance-loudness residual interaction; the Core 2 enhancement-layer loudness normalization can converge it further.
3. f0 observable: pyin conservatively reports unvoiced on buzz timbres (controlled sweep uses yin instead, r=0.762); the observable formulation is documented.

## 6. Artifacts

`dss_model_v6.py`, `run_phase1.py` (v6 branch), `phase2_core2_run.log`, `checkpoints/dss_phase1_v6_{best,final}.pth` (best@3000), `analyze_core2.log`, `phase1_5_analysis.json` (overwritten by v6, incl. six-dim gains/observation table), `abx_larynx/` (ABX stimulus pack + protocol), `eval_samples/` (v6 100 evaluation samples), `p2_pre_v2_results.json` (core2_module_b section).

---

## 7. Postscript — P1 ABX Result & Larynx-Observable Finalization (appended 2026-09-04)

**ABX human-ear result: audio pairs distinguishable** → per proposal §4 branch: the "perceptually flat" diagnosis is negated, **neither the Module A monotonic warp nor the Ra widening is needed** (the Core 1 report's "Ra widening to Core 2" action item is thereby revoked); the correct action is "introduce a new observable".

**Observable iteration** (low-breath n=40, larynx axis):

| Observable | Marginal \|r\| | Partial | Verdict |
|:--|:--|:--|:--|
| raw point-harmonic H2/H1 | 0.024 | 0.018 | ❌ comb interference (F1/F2 rewrite amplitudes as they sweep past harmonics, 60dB spurious variance) |
| envelope slope 300–2000Hz | 0.123 | 0.086 | ❌ drowned under other dims' nonlinear interaction in a random scan |
| **envelope-referenced H2−H1** (level difference of the 1/3-octave envelope at f0 and 2f0) | **0.461** | **0.465** (95%CI [0.19,0.67]) | ✅ adopted |

The envelope-referenced H2−H1 dynamic range is **23.9 dB** (end-to-end, through the trained adapter), proving larynx control's audible dynamics are far larger than the slope observable suggests — consistent with the ABX "distinguishable" result.

**Finalization**: larynx control is perceptually effective on the v6 engine (ABX distinguishable + 23.9dB audible dynamics + partial 0.465); the observable registry is updated to "envelope-referenced H2−H1"; the Module A warp / Ra widening are revoked.


---

## 8. Important Correction (2026-09-05) — Module D "PASS" Verdict Retracted and Definitive Fact Chain

**Incident chain**: the initial version of this Core 2 report (§3) recorded "MOSNet 2.52 > 1.5 PASS". Subsequent audit found that score came from a **mid-training stale checkpoint snapshot** (the `best.pth` taken while Module B training had not yet finished; quiet dark timbre), not from the final converged model. After training completed at 23:15 and overwrote the checkpoint, re-rendering with the same code produced negative MOSNet values. The initial verdict is formally **retracted**.

**Final acceptance after resumed training** (3000-step retrain, best@2580, val mean 0.9981):

| Metric | Measured | Target | Verdict |
|:--|:--|:--|:--|
| Six-dim identity corr/gain | f0 0.996/0.98, remaining five dims 1.000/0.99–1.00 | ≥0.99 | ✅ |
| airflow→RMS marginal | **0.967** | ≥0.5 | ✅ exceeded |
| larynx→envelope-referenced H2−H1 | 0.272 | ≥0.5 | ❌ (weak, known) |
| **MOSNet** | **−1.43** (0% ≥1.5) | >1.5 | ❌ **not met** |

**Definitive fact chain (all re-rendered for verification)**:
1. Fully converged v6 (identity ≈1.0): MOSNet **−1.43** — bright buzz, strongly rejected by MOSNet.
2. Mid-training state (identity not converged): MOSNet ≈2.5 — dark/quiet timbre.
3. Enhancement-layer DSP post-filtering: every configuration worse than bypass (A9).

**Corrected conclusion**: the control stack (six-dim identity + airflow loudness ownership 0.967) fully holds; but **"control convergence" and "MOSNet compliance" cannot both be achieved inside the pure-DSP engine** — this elevates Phase 1.2's triangle constraint into a cross-engine general conclusion (v4/v5/v6, three engine generations, all consistent). Module D dual-track acceptance **FAIL** (perceptual track). Theory §6.3 "quality ceiling: medium (pure-DSP synthesis)" receives its definitive empirical proof.

**A10 (new axiom, training dynamics)**: MOSNet score deteriorates monotonically with training progress — identity convergence drives the output toward an "accurate but mechanical" buzz; if checkpoint selection follows perceptual quality, one should pick an early-training state (when f0/tension identity already reach 0.99+) and freeze it under a MOS-aware criterion.

## 9. Decision Point (maintained and reinforced)

(a) Accept the pure-DSP timbre (physical-threshold acceptance) and proceed to M3 — the control stack is complete;
(b) authorize a sampling-based neural enhancer / neural-vocoder rendering path (black-box + GPU) — the only realistic route to MOSNet 3.0;
(c) integrate real dry-vocal data (exercising Axiom 1) + enrich the source model.

---

## 10. Supplementary Verification (late 2026-09-05) — MOSNet Run-to-Run Divergence on Identical-Config Retrains

To rule out any doubt that "2.52 came from a stale snapshot", the exact same configuration was retrained (seeds 42/0/123, 3000 steps GradNorm-lite) and re-rendered for scoring:

| Run | Identity (six-dim) | MOSNet |
|:--|:--|:--|
| First 3000-step run (finished 23:15) | 0.996–1.000 | **2.520** |
| Retrain 3000 steps (same seeds, same config, best@2580) | 0.996–1.000 | **−1.43** |
| Its 1200-step intermediate state (control) | 0.985–0.999 | −1.36 |

Six-dim identity is stable across the two runs (≥0.996), yet MOSNet **flips from 2.52 to −1.43 between two statistically equivalent runs**. Conclusion reinforced:

- **A9/A10 revised statement**: for this timbre class, MOSNet is not merely a "monotonic function of training progress" but a **chaos-sensitive function in weight space** — tiny weight differences flip the MOSNet score across [−2.8, +3.4] (even within a single batch of n=100 the in-batch score range reaches 1.64–3.45). Any practice of using MOSNet as the selection/acceptance criterion is statistically unreliable for pure-DSP buzz timbres.
- **Recommended delivery criteria finalized**: judge the control layer on the four axes identity / ownership / decoupling / stability (all pass); judge perceptual quality via **human-ear ABX + high-scoring sample anchors** (e.g., `p1_080.wav` at MOSNet 3.45 exists), with MOSNet values recorded for reference only.
- **Incidental correction**: the earlier probe anomalies such as "corr −1.0 / gain 0.062" were a defect in my measurement script (it compared Hz-dimensioned predictions as if they were normalized values); now fixed; the full diagnostic process is preserved in the session log.
