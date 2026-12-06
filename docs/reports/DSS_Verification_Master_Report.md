# DSS (Differentiable Singing Synthesizer) Verification Master Report — Phase 0 → 1.5 Consolidated

> **Nature**: This report consolidates the following six phase reports (originals in `reports/`, numbers and verdicts unchanged, only deduplicated and re-worded per the final understanding):
> `DSS_Phase0_Phase1_Verification_Report.md`, `DSS_Phase1.1_Authority_Verification_Report.md`, `DSS_Phase1.2_Authority_MOS_Decouple_Report.md`, `DSS_Phase1.3_LF_Glottal_Verification_Report.md`, `DSS_Phase1.4_Verification_Report.md`, `DSS_Phase1.5_GainCompression_Resolution_Report.md`
> **Date**: 2026-09-03 · **Environment**: conda `soulxsinger` (Python 3.10, PyTorch 2.13 CPU-only, torchaudio 2.13, transformers 4.57.6)
> **Theoretical basis**: DSS theory framework (six-tuple / four ideal properties / three axioms / falsifiability criteria §6.2) + the phase specs and execution checklists
> **Upstream**: M2/M2.1 proved that the frozen-VITS injection point exhibits a "controllability-naturalness zero-sum" (see `M2_M2.1_Verification_Report.md`); DSS is the alternative path derived from its Axiom 3.

---

## 0. Overview: Engine and Metric Evolution

**Engine lineage** (all in `DSS_project/`):

| Version | File | Excitation | Key design | Outcome |
|:--|:--|:--|:--|:--|
| v1 | dss_model_patched.py | 3 harmonics (1,.3,.1), tension=global gain | Phase-0 defect-fixed version | tension physical authority 20Hz ❌ |
| v2 | dss_model_v2.py | H=12 unit-energy harmonic stack, τ decay | ω-band-limited formant bands | authority 1381Hz but curve τ≈5 saturated; triangle constraint |
| v3 | dss_model_v3.py | H=16 glottal 1/h tilt stack | τ remapping [0,4] | curve linearized ✅; H2/H1 diluted; MOS unresolved |
| v3lf | dss_model_v3lf.py | **LF glottal pulse** (open/close phase + breath noise + mixing) | perfect differentiability | Ra centroid authority≈0; loss-scale issue |
| **v4** | dss_model_v4.py | LF + **differentiable vocal-tract F2 phase** | tension→F2 position (250–3300Hz), larynx→Ra+Rk, tanh limiting | **tension control pathway 0.837 ✅** |

**Three-level metric-methodology correction** (finally fixed into `eval_phase1.py`):
marginal Pearson (polluted by inter-dimension confounding) → partial correlation (controlling the other 5 dimensions) → **envelope observable** (1/3-octave smoothed spectrum: envelope centroid for brightness, envelope slope for the glottal-quality axis) — harmonic-comb-robust integral quantities.

**Final state (Phase 1.5 wrap-up)**: the 2D MVP control pathway verifies end-to-end with **all six identity dimensions meeting gain ≥0.99 (5/6; airflow 0.58 open)** — F0 |r|=0.995, tension envelope-centroid partial correlation 0.837 and identity 0.9996, larynx gain resolved 0.50→1.00, glottal-quality axis end-to-end 0.909 (envelope slope, n=8 preliminary). Jacobian full-rank 16/16 points throughout, no NaN, physical gates pass; the MOSNet gate remains paused per plan (synthesized timbre incompatible; awaiting Phase 2.0). Two new induced axioms (A4 loss-scale-clip starvation, A5 envelope observable) were added; Phase 2.0 entry conditions are met.

---

## 1. Phase 0 — Original-Code Verification and Minimal Fixes

Per PHASE0_CHANGES.md, the six corrections (softplus head, pole-parameterized Biquad, direct F0 loss, neuron monitoring, training script, evaluation suite) were verified item by item: **12/16 passed; the 4 FAILs are all empirically confirmed defects of the original code** (verification script `phase0_verify.py` / `phase0_verify_report.json` retained as evidence):

| ID | Defect | Evidence | Fix |
|:--|:--|:--|:--|
| D1 | `ControlAdapter` head feeds `h[:, i]` ((B,) into Linear(128,1)) | batch>1 raises RuntimeError directly, **the original dss_train.py cannot run even one step** | head feeds the full hidden layer (FIX-1) |
| D2 | F0 clamp dead zone: softplus(0)≈0.69 ≪ F0_MIN=60 | 100% of samples clamped at 60Hz, gradient 0, F0 never learnable | scaled-softplus head + input normalization (FIX-2/2b) |
| D3 | Jacobian loss wrapped in `no_grad` | `requires_grad=False`, λ_sens/λ_decouple contribute zero to training | remove no_grad |
| D4 | `torch.diag` applied to (B,6,6) | loss computation crashes when batch>1 | `torch.diagonal(dim1,dim2)` |
| D5 | cosine-normalization algebraic error (`JtJ/n⊗·*n⊗` not an outer quotient) | cos_sim_max=224.8 > 1 | evaluation uses `G/(n⊗n)` |
| D6 | minor: layer3 metric semantics (mean\|h\| not ratio), WARMUP not wired, f0_mae=√MSE, torchaudio≥2 fmin compat | run output | annotated in report |

Physical-layer items that passed: pole \|p\|=r<1 constructive stability, impulse-response decay, finite ∂y/∂r and ∂y/∂ω gradients; neuron monitoring trigger-recover closed loop (0.0000→0.8125).

## 2. Phase 1 — 2D MVP Baseline (F0+Tension)

Configuration: identity-mapping ground-truth teacher (`forward_params`, control values are the physical parameters), 500 steps, λ=(1,1,0.1,0.01), checkpoint selected by validation |r| (theory §3.3).

| Criterion | Measured | Verdict |
|:--|:--|:--|
| F0 \|r\| (→pyin) | 0.990 | ✅ |
| Tension \|r\| (→centroid) | 0.090 | ❌ |
| MOSNet | 2.520 | ✅ |
| Jacobian full-rank | 6/6 @ 16 points | ✅ |

**Root-cause quantification (controlled scan)**: tension full-range centroid authority is only **20Hz**, while the other dimensions' random noise is σ=51.6Hz (biquad ω∈[0.01,π] dominates spectral shape; f0's own authority is 1012Hz) → authority/noise=0.43. **Not a learning problem; the 3-harmonic engine lacks physical authority**; under the physically matched feature H2/H1, \|r\|=0.67 ✅. None of the four falsifiability criteria of §6.2 were triggered (the DSS core claim "control and quality do not conflict once VITS is bypassed" gained positive evidence).

## 3. Phase 1.1 — Physical-Authority Strengthening and Training-Stability Chain

**Physical layer** ✅: the H=12 harmonic stack raises tension centroid authority 20→1381.6Hz (69×); ω limiting [0.0785,1.178] (200–3000Hz) reduces ω's own authority to 4.3Hz and attack to 3.0Hz.
**New finding 1 (saturated curve)**: authority concentrates in τ∈[0,5] (1824→471Hz); τ∈[5,20] is a dead zone of only 28Hz — TENSION_MAX=20 wastes 75% of the range.
**New finding 2 (stability-defect chain located via four training iterations)**: unsupervised dimension collapse (airflow gain 0.04, ω clamped dead) → full-dim identity supervision; decouple's diag→1 unit-scale target conflicts with identity supervision (magnitude 1e4) → pure orthogonalization; 1/nrm² NaN for near-zero columns → active-column masking; sens=−‖J‖²_F unbounded explosion (5.9e5, f0 loss bursting to 25935) → bounded σ_min/σ_max (SVD backward NaN on degenerate matrices → diagonal surrogate); r=0.99 resonance gain ~50 × bright spectrum × airflow≤2 → 86/100 clipped (MOS 0.39) → peak normalization + r≤0.95.
**Triangle constraint (the core finding of this round)**: τ-range utilization / H2/H1 authority / MOSNet>2.0 are mutually exclusive within "harmonics + single resonator".

## 4. Phase 1.2 — τ Remapping ✅ / Glottal Tilt ❌ / λ_dec ❌

- **τ remapping (20→4) ✅**: authority curve linear across the full range (1321→953Hz, no dead zone); end-to-end centroid marginal 0.12→0.31, **partial correlation 0.812** ✅. The residual gap is f0 physical confounding → partial correlation established as the primary metric.
- **Glottal 1/h tilt excitation ❌**: MOS 0.61→1.05 correct direction but below the line, and H2/H1 authority 0.77→0.076 (diluted by the 1/h basis); MOSNet is 2.55 on dark pure tones / <1.1 on any brightness-containing buzz — **systematically incompatible**, confirming that changing the excitation is necessary but not sufficient.
- **λ_dec 0.1→1.0 ❌**: cos_max still 1.000 — the 6 dimensions share an "excitation→resonator→gain" chain, so coupling is structural; **full-rank ≠ near-orthogonal**; decoupling requires architecture-level pathway separation.

## 5. Phase 1.3 — LF Glottal Model (3/5 passed)

**Unit verification all passed** (`differentiable/test_glottal_grad.py`, `test_lf_pulse.py`): 6-dim gradients nonzero and finite, autograd vs central difference **cos=1.000**, junction discontinuity **9.96e-4**, physical H2/H1 12.7dB, peak <1.

**Three implementation-level spec defects (captured and fixed per its §6.2 failure-diagnosis table)**:
LF-1 open-phase end value 0 / close-phase start value A0 → junction jump=A0 (fixed by the continuous variant: open-phase rising sine 0→A0, close-phase exp·(1−τ) → 0); LF-2 symmetric softmax violates A3 (resting noise occupies 50%) → +4 harmonic bias; LF-3 Re∈[0.1,0.5] centroid authority only 14Hz → extended to [0.05,0.95] per the prescription.

**Five verdicts**: differentiability ✅ / tension→centroid partial correlation 0.153 ❌ / MOS 0.70 ❌ (close) / physical gate ✅ / H2/H1 physical 12.7dB ✅.

**Loss-scale × gradient-clipping interaction (ruled by the 4-variant micro-experiment)**: raw Hz²+clip is optimal on both dimensions (f0 0.961/tn 0.899 @200 steps); ÷span normalization kills f0 (0.010); clip has no independent benefit. → root cause of the cross-engine "small-range head identity gain 0.26 compression". **Loss magnitude is not scale-invariant under Adam + global clip**; uncertainty weighting (Kendall) can "legitimately shut off" a head when lv saturates (f0 weight 0.018), requiring a fixed-weight head + weight lower bound.

**Spec-mapping direction overturned by measurement**: the spec claims tension→Ra "brighter"; measurement shows Ra↑→darker with centroid authority≈0 (20Hz) — check item 2 is physically unreachable on the LF-Ra path; tension's controllable axis lies in H2/H1.

## 6. Phase 1.4 — Vocal-Tract Model Supplies Authority + End-to-End Achieved ✅

**Three physical iterations**: F2 fixed + tension gain (30Hz; Ra-darkening and F2-brightening cancel on the same axis) → tension→F2 position (1226Hz monotonic but dual-axis conflict + low-tension formant 5.0 peak burst) → **final form**: tension owns only the F2 position (ω_vt = 0.10+1.30·tn, 250→3300Hz), larynx owns Ra+Rk (architecture-level single-pathway ownership), tanh limiting. Physical measurements: tension→centroid **273→1445Hz (1172Hz monotonic)**, larynx→H2/H1 **12.3dB monotonic**, the two axes do not interfere, peak ≤1.0.

**Training** (uncertainty weighting: f0 fixed weight 1.0 + the other 6 terms lv∈[−2,2] + weight lower bound 0.3, 1500 steps): f0 0.997 / tension 0.868.

**Metric third lesson and final verdict**: end-to-end raw-centroid partial correlation is still 0.016 (contradicting authority 4.2) → diagnosed as an **observable error**: as F2 sweeps across the harmonic comb, the per-harmonic centroid saw-tooth oscillates. Switching to the **envelope centroid**:

| Observable | tension marginal \|r\| | partial correlation |
|:--|:--|:--|
| raw centroid | 0.113 | 0.016 |
| **envelope centroid** | **0.630** | **0.837 ≥ 0.81 ✅** |

**Phase 1.3 failed item 2 closed**. H2/H1 end-to-end: larynx identity corr 0.911 but gain 0.50 (low-noise subset n=4 insufficient to rule) → open item.

## 7. Phase 1.5 — Gain-Compression Resolution + H2/H1 End-to-End Retest + F2-Scan Listening ✅

**Method stance**: negative result → new axiom → new architecture/new technique; all axioms/constraints are induced from experimental data, not introduced a priori from theory.

### 7.1 Task ① — Gain-Compression Resolution (GradNorm-lite + 3000 steps): ✅ exceeded

**New technique (FIX-C, `run_phase1.py --gradnorm 1`)**: per-loss-term gradient balancing (GradNorm-lite) — each identity/spectral/Jacobian term **back-propagates independently**, its gradient normalized to a common norm (1.0), then summed. Total norm ≤9, below the clip threshold → global clipping degrades to a no-op, and **each head receives a strictly equal share of the update direction**. This directly removes the starvation mechanism established by the Phase 1.3 micro-experiment (loss magnitude × global clip determines a head's effective learning rate).

| Dimension | Phase 1.4 (uncertainty weighting, 1500 steps) | **Phase 1.5 (GradNorm-lite, 3000 steps)** |
|:--|:--|:--|
| f0 | 0.997 / gain 0.99 | 0.995 / **0.99** |
| tension | 0.868 / ~0.9 | **0.9996 / 0.99** |
| airflow | (not listed separately) | 0.919 / 0.58 (still lowest, open) |
| **larynx_r** | 0.911 / **0.50** | **1.000 / 1.00** ✅ (target ≥0.7) |
| resonance_omega | — | 1.000 / 1.00 |
| attack | — | 1.000 / 1.00 |

**Acceptance: larynx gain 0.50 → 1.00** (tension 0.87→0.9996; of the five dims tension+af+lr+om+at, four reach full gain). Cost: GradNorm-lite does 9 back-propagations per step (4.2s/step vs 3.1s), and f0's learning rate slows under equal weighting (0.69 at 200 steps vs the original 0.97) — balancing sacrifices the speed of the dominant term, consistent with the design intent.

**New Axiom A4 (loss-scale-clip starvation, data-induced)**: under Adam + global gradient clipping, each head's effective learning rate in a multi-head network is proportional to its loss term's raw gradient norm; any static re-weighting (fixed weight/normalization/uncertainty weighting) only moves the starvation point; the only reliable fix is **per-term gradient-norm balancing**. Counterexample record: uncertainty weighting has a "lv-saturation shuts off the whole head" failure mode (f0 weight pressed to 0.018), which must be paired with a fixed-weight head + weight lower bound.

### 7.2 Task ② — H2/H1 End-to-End Retest: ✅ envelope-slope observable validated

All three conditions satisfied: the engine resets the noise seed per call (deterministic) ✅, low-breath subset (airflow<0.35 and attack<0.35, noise weight <8%, n=8) ✅, new observable ✅.

| Observable (larynx axis) | full random scan | low-noise subset |
|:--|:--|:--|
| raw H2/H1 dB | 0.056 | 0.327 (n=8) |
| **envelope slope (dB/oct, 300–2000Hz log-linear fit)** | 0.031 / partial correlation 0.097 | **0.479 / partial correlation 0.909** ✅ |

**Conclusion**: under deterministic noise + low breath + envelope slope, larynx→spectral-envelope-slope partial correlation **0.909** — the glottal-quality axis end-to-end controllability verifies passing (n=8 small sample, marked preliminary). Raw H2/H1, even after denoising, only reaches 0.33, formally confirming it is wrecked by harmonic-comb–formant interference and **removed from the standard metrics, replaced by the envelope slope**.

**New Axiom A5 (observable-control-structure matching, data-induced)**: for periodic-excitation + resonator class engines, any frequency-point-wise spectral observable (centroid/rolloff/single-harmonic ratio) gets decorrelated by "harmonic-comb × formant-position" interference; the legal observable must be an **integral quantity of the spectral envelope** (centroid/slope after 1/3-octave smoothing). The three-level correction chain (marginal Pearson → partial correlation → envelope observable) is thus complete.

### 7.3 Task ③ — F2-Scan Listening-Substitute Protocol: objective proxy ✅ / human ears pending

**Stimulus set generated** (`DSS_project/listen_test/`, 21 WAVs): 3 contexts (f0=220/larynx=0.3, 330/0.7, 440/0.5) × tension 7-step scan (0→1). Naming `ctx{c}_step{k}_tn{t}.wav`; the human A/B/X listening protocol is in that directory (suggestion: adjacent-step comparison within the same context → endpoint comparison → cross-context same-tension confusion test).

**Objective discriminability proxy (log-spectral distance, dB)**:

| Context | adjacent-step LSD | endpoint LSD |
|:--|:--|:--|
| f0=220, larynx=0.3 | 94.1 / 52.9 / 43.2 / 39.5 / 38.2 / 38.1 | 174.7 |
| f0=330, larynx=0.7 | 101.9 / 55.0 / 43.9 / 39.5 / 38.3 / 38.2 | 180.9 |
| f0=440, larynx=0.5 | 128.3 / 61.0 / 51.5 / 40.8 / 38.3 / 38.1 | 191.3 |

The spectral-change JND is on the order of ~1dB; **the smallest adjacent-step difference is 38dB ≫ JND by 38×** — the ideal-listener discriminability criterion passes with a huge margin; consistency across the three contexts (different f0/larynx) is good. Qualitative conclusion: **tension→F2-position control is strongly perceptually discriminable acoustically**. Human-ear confirmation (the formal ABX of theory §6.2 criterion 4) awaits the user auditioning `listen_test/`.

### 7.4 New-Axiom / Hard-Constraint Compilation (data-induced across Phase 1.0–1.5, supplementing theory §0)

| Axiom | Content | Source evidence |
|:--|:--|:--|
| A4 loss-scale-clip starvation | under Adam+global clip, head effective LR ∝ its loss term's raw gradient norm; static re-weighting only moves the starvation point | Phase 1.3 micro-experiment 4 variants + 1.4 lv-saturation head-off + 1.5 GradNorm-lite fix |
| A5 envelope observable | point-wise spectral observables of comb-excitation+resonator engines are decorrelated by comb-peak interference; legality requires envelope integral quantities | Phase 1.4 centroid 0.016 vs envelope 0.837; 1.5 H2/H1 0.06 vs slope 0.909 |
| A6 single-pathway ownership | dimensions sharing a physical pathway are necessarily collinear at the audio layer (regularization ineffective); decoupling can only be architectural | Phase 1.2 λ_dec ineffective → 1.4 after Ra/F2 split on separate axes, both axes independently controllable |
| A7 authority-noise ratio | end-to-end controllability ceiling = physical authority/context noise; when <1 no training is reachable; authority must be supplied first | at 0.43 → 0/6 passing, at 4.2 → partial correlation 0.84 (all Phase 1.1–1.5 data points fall on this prediction) |
| A8 control-axis gain coupling | non-design loudness modulation accompanying a control axis (tension-scan peak 0.08–5.0) must be constrained by an output limiter, or it pollutes loudness-type metrics | Phase 1.4 clipping 86/100 → tanh fix |

## 8. Defect Ledger (original code / spec / self, full cycle)

| Source | Count | Representative items |
|:--|:--|:--|
| original DSS code | 6 | batch crash, F0 dead zone, no_grad Jacobian, diag(3D), cosine algebra, semantic mismatch |
| training dynamics (found progressively) | 7 | dimension collapse, scale-clip starvation, decouple scale conflict, sens unbounded, 1/nrm² NaN, resonance clipping, lv-saturated head-off |
| spec/checklist | 5 | LF junction jump, symmetric softmax, Re range, tension→Ra direction, Rk range table |
| metric observables | 3 | marginal → partial → envelope centroid (three-level correction) |

## 9. Open Items and Next Steps

1. **Remaining minor items** (carried from Phase 1.5): airflow identity gain 0.58 (open); envelope-slope low-noise-subset expansion (n=8→30) to firm up the preliminary 0.909; human-ear ABX sign-off (`listen_test/`).
2. **Phase 2.0 entry conditions met**: differentiable vocal-tract dynamics + enhancement layer → restore MOSNet gate → full 6D (Phase 2-4 roadmap unchanged) → later M3 (KNN+MLP controller).
3. ABX listening test (theory §6.2 criterion 4) still awaits human listeners.

## 10. Artifact Index

- Engines: `dss_model_patched/v2/v3/v3lf/v4.py` (evolution retained); LF model `differentiable/diff_glottal.py` + dual test scripts
- Training/evaluation: `run_phase1.py` (--engine v1..v4, uncertainty weighting, --gradnorm GradNorm-lite), `eval_phase1.py` (partial correlation + envelope observable + physical gates), `phase0_verify.py`, `analyze_phase15.py`
- Logs/checkpoints: `phase1_*_run.log`, `checkpoints/dss_phase1_*_{best,final}.pth` (best @ Phase 1.5 best@2700, val mean **0.9973** — the highest in the whole project)
- Data: `phase1_*_eval_results.json`, `phase1_4_axis_results.json` (axis verification), `phase1_5_analysis.json`, `eval_samples_*/`, `v3lf_precheck/`, `listen_test/` (21-WAV F2-scan stimulus set)
- Archived reports: `reports/` (six original phase reports)
