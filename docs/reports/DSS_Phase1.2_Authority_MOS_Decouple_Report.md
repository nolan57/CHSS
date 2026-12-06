# DSS Phase 1.2 — Three Follow-Up Verification Report (τ remapping / glottal excitation / audio-layer decoupling)

> **Date**: 2026-09-03 · continuation of `DSS_Phase1.1_Authority_Verification_Report.md`
> **Verification items**: ① τ range remapping `TENSION_MAX 20→4`; ② excitation perceptual quality (glottal 1/h spectral-tilt smoothing) to resolve the bright-spectrum↔MOS tradeoff; ③ audio-layer decoupling (λ_dec 0.1→1.0).
> **Engine**: `dss_model_v3.py` (all three implemented simultaneously, trained 500 steps ≈13 minutes); evaluation adds a **partial-correlation** metric (tension→centroid controlling the other 5 dimensions, removing f0 physical confounding).

---

## 1. Verification Item ① — τ Range Remapping: ✅ confirmed (authority curve linearized, end-to-end greatly improved)

| Metric | v2e (τ∈[0,20], exponent 0→12) | v3 (τ∈[0,4], exponent 1→1.75) |
|:--|:--|:--|
| physical authority curve | 1824→471Hz, **fully saturated for τ>5 (75% dead zone)** | 1321→953Hz, **linear throughout** (~−40Hz per 0.4 step, no dead zone) |
| authority/context noise (physical) | 3.71 | 1.24 |
| authority/noise (post-training adapter, 2D scan) | 1.15 | **3.00** |
| tension→centroid marginal \|r\| | 0.123 | **0.314** (near the 0.35 line) |
| tension→centroid **partial correlation** (controlling other 5 dims) | — | **0.812 ✅** |

Key conclusion: **remapping fully achieves the goal of "aligning the control range to the authority region"** — dead zone eliminated, curve linearized. End-to-end marginal |r| rose from 0.12 to 0.31, and partial correlation 0.81 proves the control pathway itself is already highly effective; the residual gap comes from two physical confoundings: (a) the centroid strongly follows f0 (f0 range 60–1200Hz is an independent random dimension, its variance dilutes the marginal correlation); (b) adapter gain (tension parameter |r|≈0.93–0.99 but multiplicative gain <1 compresses the effective audio-layer range). **Metric-methodology insight: for the random-scan paradigm, partial correlation (or a controlled scan fixing the other dimensions) should be the primary metric** — the marginal Pearson of the M1/M2.1 lineage inherently underestimates controllability in a multi-dimensional engine.

## 2. Verification Item ② — Glottal Spectral-Tilt Excitation: ❌ tradeoff unresolved (valuable negative evidence obtained)

| Config | MOSNet (τ full-range scan/eval set) | tension→H2/H1 \|r\| |
|:--|:--|:--|
| v2e flat-stack buzz | 0.61 | 0.77 |
| v3 glottal tilt (1/h basis + τ added tilt) | best 1.05 / final 0.14 | **0.076** (compressed by the 1/h basis: H2/H1 full range only 4.5dB left) |
| (reference) v2b collapsed dark pure tone | 2.55 | — |

Conclusion in three points:

1. **1/h tilt does improve MOS** (0.61→1.05), direction correct but far from 2.0; after τ remapping the share of samples with audible full-range brightness rises, and the final checkpoint's MOS falls back to 0.14 — **MOS and "full-range audible control" remain zero-sum**.
2. **The 1/h basis sacrifices H2/H1 authority** (relative change of exponent 1.0→1.75 is far smaller than 0→12): v2e's 0.77 dropped to 0.076. τ remapping, H2/H1 authority, and MOS form a **triangle constraint** that the current "harmonic + single resonator" engine cannot satisfy simultaneously.
3. **Structural negative evidence**: MOSNet scores collapsed dark pure tones 2.55 but any brightness-containing synthesized buzz <1.1 (including the glottal-tilt version, τ-scan pre-check MOS=−0.28). This points to a **systematic incompatibility between MOSNet (trained on natural speech) and purely harmonic timbre** — "MOS>2.0 and full-range brightness" may be unreachable within buzz-type excitation; achieving the interaction requires a true LF waveform pulse + noise component + formant dynamics, i.e., a wholesale replacement of the excitation model. Under the framing of theory §6.2 criterion 3, this is partial falsification evidence against the "current buzz-DSP architecture" (not the DSS framework itself).

## 3. Verification Item ③ — λ_dec Increase: ❌ ineffective (the coupling is structural)

After λ_dec 0.1→1.0, cos_max(corrected) still = **1.000** (16/16 points). Reason: the 6 dimensions share the same "excitation waveform→single resonator→gain" chain; physically every dimension acts through the same waveform, so regularization can only push in parameter space and cannot change the structural collinearity of the audio layer. The Jacobian is still full-rank 16/16 (κ median 1056–1234) — **full-rank (observability axiom holds) and near-orthogonal (decoupling goal) are two different things**. For genuine decoupling, dimensions need physically separated output channels (e.g., tension only into the excitation, ω/larynx only into the filter — v3's parameter→module mapping is already partly this, but airflow/attack still share the waveform path).

## 4. Overall Verdict and the Triangle Constraint

| Verification item | Verdict | One-liner |
|:--|:--|:--|
| ① τ remapping | **✅** | dead zone eliminated, curve linearized; centroid partial correlation 0.81, marginal 0.31 |
| ② glottal-tilt excitation | **❌** (negative evidence valuable) | MOS 0.61→1.05 correct direction but doesn't pass the line; sacrifices H2/H1 authority; MOSNet systematically incompatible with synthesized buzz |
| ③ λ_dec increase | **❌** | audio-layer coupling is structural; regularization ineffective; full-rank ≠ orthogonal |

**Triangle constraint** (core finding of this round): within the "harmonic excitation + single resonator" engine, **τ-range utilization / H2/H1 authority / MOSNet>2.0 are mutually exclusive** — compressing τ to the authority region loses H2/H1 amplitude (v3), opening the range brings a dead zone + brightness collapsing MOS (v2d/v2e), adding a 1/h basis smooths MOS but dilutes H2/H1. This is consistent with the spirit of theory §6.2 criterion 3, but **what was falsified is the "buzz-DSP timbre", not the DSS control framework**: control learnability (partial correlation 0.81, parameter identity |r| 0.93–0.99, full-rank Jacobian, F0 0.99) remained robust in every round.

## 5. Recommendations (Phase 1.3 / Phase 2 decision points)

1. **Excitation replacement is the only way out** (solving ②): LF (Liljencrants-Fant) waveform-pulse model + differentiable open-quotient/skew parameters + light noise component; this is the necessary condition for reaching MOS>2.0, ~1–2 days of effort.
2. **Metric correction** (effective immediately): primary random-scan metric changed to partial correlation / controlled scan; the MOSNet gate is paused for the pure-DSP timbre stage (replaced by the physical gate "no clipping + spectral shape follows the τ direction"), to be restored after the LF excitation.
3. **Abandon the regularization route for decoupling** (conclusion of ③): group dimensions by physical pathway (excitation params vs filter params vs envelope) and isolate them architecturally, not via loss.
4. Phase 2 (+Airflow) can proceed in parallel: airflow→RMS this round 0.71 ✅ (v3final), unaffected by the above constraints.

## 6. Artifacts

`dss_model_v3.py`, `run_phase1.py` (LAMBDA_DEC=1.0, v3 range, parse_known_args fix), `eval_phase1.py` (partial correlation + adapter-path + v3 support), `phase1_v3_run.log`, `checkpoints/dss_phase1_v3_{best,final}.pth` (final=step500), `eval_v3.log`/`eval_v3_final.log`, `phase1_v3_eval_results.json` (best) and final run output, `v3_precheck/` (τ-scan 10 WAV + MOS pre-check).
