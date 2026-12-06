# DR — DSS Source-Filter Rendering Quality Audit & Minimal Intervention Study (Study DR, pre-registration)

- **Date:** 2026-10-24
- **Status:** REGISTERED (pre-measurement; this turn executes A0 + A1 + Deliverable 1 only)
- **Repo head at ruling:** 2524769 (FE-W1R-01 was ruled at 5229c17 earlier the same day; this study registers at the later head)
- **Governing proposals:** `docs/architecture/DSS_Rendering_Quality_Audit_Technical_Proposal_20261024.md` (Parts I–IV) and `docs/architecture/DSS_Speaker_Conditioned_Glottal_Source_Modeling_20261024.md`
- **Character of this document:** PRE-REGISTRATION. All scope, groups, metrics, staged plan, exit conditions, deliverables, and gate semantics are written BEFORE any measurement. Nothing here authorizes a renderer change.

---

## 1. Scope (pre-registered)

**In scope:** sustained vowels and controllable phonation conditions only, at this stage. First-round stimulus classes: the 5 PCF-1 certified vowels (a/i/u/e/o) at the 385 Hz registration register, matched loudness 0.10, vs. natural sustained-vowel references and a WORLD resynthesis diagnostic reference.

**Out of scope (this study, this phase):** word-level identification experiments; new model training; consonant/coda refinement; F0 micro-prosody modeling; neural renderer unfreezing; certification-geometry changes of any kind.

## 2. Control groups (pre-registered, per Proposal §1.4 Phase B)

| Group | Configuration | Status |
|:--|:--|:--|
| **A** | Current production renderer (fixed LF source, frozen waveguide) | Baseline; rendered via the standard path, unchanged |
| **B** | Improved LF source, parameters estimated from reference speech (three-step estimation, §7) | Phase B, later turn; requires DR-1 evidence first |
| **C** | Keep A's source; add controllable bandwidth, spectral tilt, vocal-tract loss at the rendering layer | Phase B, later turn; requires DR-1 evidence first |
| **D** | B + C combined | Phase B, later turn |
| **E** | WORLD analysis+resynthesis of the natural references — diagnostic reference isolating "what a mature parametric vocoder preserves"; NOT a DSS replacement | A1 this turn (tool availability permitting) |

Phase C (neural residual / DDSP) is only evaluated if Phase B demonstrates traditional parameterized methods are insufficient (DR-2 territory; not scheduled).

The Speaker-Conditioned Glottal Source Modeling document's fixed-LF → singer-specific-LF → +cycle-variation progression (its groups A/B/C) is absorbed as the internal structure of Phase-B arm B: fixed LF (already = group A) → singer-fitted LF → singer-fitted LF + corpus-constrained cycle variation/noise. Fit objective is **target-voice fitting** (a singer source configuration), **NOT physiological inversion**; no claim of unique glottal-flow recovery will be made or accepted.

## 3. Metric families (pre-registered)

1. **Source family:** HNR (Praat harmonicity via parselmouth), CPP (cepstral peak prominence, numpy/librosa implementation), spectral tilt (LTS regression slope, 500–4000 Hz), cycle perturbation (jitter/shimmer via parselmouth where available).
2. **Tract family:** formant positions + bandwidths (the established LPC instrument family), spectral envelope comparison.
3. **Noise family (diagnostic, WORLD-based where available):** band-specific aperiodicity.
4. **Perceptual family:** DEFERRED (word ID / MOS / ABX / wave-2 re-test) — not collected this phase; wave-2 2/9 remains the recorded perceptual baseline.

**HNR methodology caution (Proposal §1.3, honored):** HNR is affected by jitter, glottal-period variation, analysis window, F0 estimation, and vowel spectrum; it cannot be equated to breathiness-noise energy. No single-metric root-cause claims. Cross-validation Praat-HNR + WORLD band aperiodicity is the registered practice. All A1 comparisons are **descriptive** (no Wilson intervals claimed as inference; per-vowel deltas recorded with method caveats).

**Matching:** loudness matched to RMS 0.10 for rendered stimuli; natural references analyzed at native level with level recorded; F0 recorded per stimulus so pitch-dependent artifacts are not misattributed to timbre.

## 4. Staged plan with exit conditions (pre-registered, Proposal §3.4)

| Stage | Effort (planning estimate) | Exit condition |
|:--|:--|:--|
| **A0** Implementation audit | 1–2 eng-days | Waveguide losses, boundary conditions, sample rate, segment count — all key configurations traceable to file:line; anything untraceable flagged |
| **A1** Small-sample baseline | 2–4 eng-days | Key differences between natural and rendered speech reproducibly measured across the 3 groups × 5 vowels; evidence JSON committed |
| **A2** Minimal intervention | 3–5 eng-days | At least one modification shows independent, reproducible improvement or is falsified (Phase B arms B/C/D; requires DR-1) |
| **A3** Singing generalization | expand on results | Gains/degradations across registers, vowels, tones, transition regions quantified |

These are planning estimates, not schedule commitments.

## 5. Deliverables (pre-registered, Proposal §3.5)

1. **Acoustic Baseline Report** — differences among natural references, current physical rendering, WORLD/D4C diagnostics. (This turn.)
2. **Parameter Attribution Report** — source vs tract vs dynamic transitions vs post-processing; direct evidence marked vs hypothesis.
3. **Minimal Intervention Control Results** — groups A/B/C/D/E results.
4. **Singing-Specific Acceptance** — registers, sustained tones, glides, vibrato, tones, codas.
5. **Independent Design Review (DR)** — the DR-1 ruling itself.
6. **Neural Renderer Decision** — the DR-2 ruling, only after DR-1 scope evidence.

## 6. Gate semantics (pre-registered)

- **DR-1:** whether controlled modifications and independent verification of the **physical rendering core** are permitted (LF source parameters, rendering-layer bandwidth/loss/tilt controls). Evidence: A0/A1 + Phase-B pilot results.
- **DR-2:** whether sufficient evidence exists to permit introduction or unfreezing of the **Neural Renderer** (DDSP / constrained neural residual).
- **Passing DR-1 does NOT pass DR-2.** Each is a separate decision document with its own evidence.

## 7. LF three-step estimation method (pre-registered, Proposal §3.3)

1. **Extract observables** from existing reference singing (F0, spectral envelope, harmonic decay, periodic waveform, aperiodicity), filtered to stable voiced spans, excluding consonants/glides/onset transients.
2. **Inverse filtering for initial estimation only**, with retained confidence scores and failure flags (expected unreliable at high F0 / strong coupling / high register — the 385 Hz register is exactly such a case; flags are mandatory, not optional).
3. **Constrained joint waveform–spectrum fitting** on the LF parameterization (synthesized vs reference spectral tilt, harmonic structure, periodic morphology). Learning-based estimation only if this low-dimensional model is proven insufficient.

**Registered clarification:** inverse filtering of monaural singing is not a unique solution; source, tract, recording chain and post-processing confound. The fit goal is effective parameters that stably reproduce target acoustic features — never "recovered true physiological glottal state."

## 8. Prohibitions (pre-registered)

- No certification-geometry identity changes: a19 control points, B-spline mapping, a44 adapter, identity definition, `formants_meas` — all frozen.
- No handing over of F0, formant positions, or phoneme boundaries to any neural module in this phase.
- No renderer modification of any kind before a DR-1 evidence package exists. **This study operates under the SAME freeze rules as the rest of the production path**: renderer changes come only after DR-1 evidence; A0/A1 are read-only on the render path.
- No thresholds are set or modified by this study (perceptual gates and any new acoustic acceptance bars require their own registered decision).

## 9. Relation to prior freezes (registered history)

- The **0.020 dB EP-15 bar** and **FE-AE-01** (amplitude-envelope freeze exception, R-A/R-B scope discipline) are **registered history**: prior decisions on their own evidence. This study's gates are **separate**; nothing here re-opens, re-litigates, or inherits their thresholds. Where A1 reuses instruments defined under those rulings (e.g., the LPC formant instrument, RMS-0.10 matching, the 385 Hz registration register), they are used as measurement instruments only.
- Renderer FROZEN throughout A0/A1 (and this whole turn). The waveguide remains a **verified differentiable acoustic core not yet fully validated** (Proposal §3.5 framing) — exactly why DR-1/DR-2 are separated.

## 10. First-turn execution registered here

This turn executes, under this registration: **A0** (configuration-traceability audit → `a0_implementation_audit_out.json`, every key traced to file:line) and **A1** (3 groups × 5 vowels small-sample baseline → `a1_acoustic_baseline_out.json`) plus **Deliverable 1** (Acoustic Baseline Report). WORLD group E is conditional on pyworld availability; if installation fails, the deferral is registered in the A1 evidence with the natural/DSS comparison intact. Natural references come from the existing acesinger/1984 corpus nucleus spans already recorded in `jui_identity_measurements_raw.json` (3 longest clean spans per vowel a/i/u/e/o); the user's optional reference clip is included only if extractable from existing TextGrid/f0 artifacts. DSS stimuli are reuses of existing standard-path renders (C1C8/JUI vowel-hold spans) or fresh renders via the standard path — rendering is execution of the frozen renderer, not a renderer change.

---

## 11. A2 arm B protocol (2026-10-24)

Appended AFTER the DR-1 ruling admitted the A0+A1 evidence package (a0_implementation_audit_out.json + a1_acoustic_baseline_out.json complete) and the principal approved A2 execution. This section pre-registers the arm-B method BEFORE any renderer code change. Scope: **source module ONLY** — LF parameterization + cycle variation + aspiration HF noise. Prohibited (unchanged from §8): geometry (a19/B-spline/a44), F0 targets, formant targets, phoneme boundaries, certification criteria, duration. The 5 PCF-1 vowels' certified geometries are untouched. Default renderer behavior (no source configuration loaded) remains BIT-EXACT (arm A preservation is a gate, not an assumption).

### 11.1 Three-step LF estimation (Proposal §3.3, registered as executable method)

- **Step 1 — extract observables** from the reference singing per stable voiced span (the 7 A1 natural spans: user clip `D:/Docs/output/prompt/1988-2-04_000.wav` TextGrid spans a/i/e + real_singing_bench u/o spans; F0 ≈ 230–400 Hz): F0 curve, harmonic structure (harmonic amplitudes at k·F0 and their decay), spectral tilt (500–4000 Hz), cycle periods via parselmouth PointProcess, jitter/shimmer, band aperiodicity via pyworld D4C. Consonants/glides/onset transients excluded by the A1 span rules (interior margins).
- **Step 2 — inverse filtering for INITIAL estimation only.** LPC-based inverse filter (pre-emphasis + LPC roots at the A1 instrument order) yields a preliminary glottal-flow-derivative estimate per span; per-cycle morphology (open fraction, closing steepness) and source spectral tilt give INITIAL LF parameter estimates. **Confidence flags per token are mandatory:** F0 > 400 Hz → low confidence; unstable spans (F0 IQR > 40 Hz) → flag; inverse-filter residual periodicity below the natural HNR floor → flag. Unreliable tokens are never force-fit; they are excluded from the fit and recorded.
- **Step 3 — constrained joint fit.** Optimize the **KL-renderer's own LF control vector** (tension / airflow / omega / larynx_r — the knobs the existing engine exposes, per A0 `lf_source.controls_production`), not an abstract Rd/tp/te/ta parameterization the engine cannot render: initial estimates from Step 2 are mapped through the engine's own parameter maps (`diff_glottal.py:43-55`), then refined by minimizing synthesized-vs-reference error on (a) source spectral tilt, (b) harmonic decay, (c) periodic morphology (open fraction, closing slope), on held-out spans. The aspiration component (mix level + HF noise shape) is fitted at the acoustic level against the measured natural HNR band (10.7–24.4 dB) and 4–8 kHz aperiodicity band (0.55–0.76). Learning-based estimation is NOT part of this phase; it is only admissible if this low-dimensional capacity is proven insufficient (registered as a future decision, not exercised).

### 11.2 Fitted deliverable = singer source configuration (Layer 1/2/3)

Per `DSS_Speaker_Conditioned_Glottal_Source_Modeling_20261024.md`: the deliverable is a **SINGER SOURCE CONFIGURATION** (`singer_source_configuration.json`), never a unique physiological claim:

- **Layer 1 — singer identity parameters:** fitted baseline LF control vector, derived open-fraction / closing-stiffness ranges, spectral-tilt tendency, breathiness tendency.
- **Layer 2 — conditional control:** per-register (F0-binned) table of the LF control vector + aspiration mix level, with linear interpolation in F0 at render time.
- **Layer 3 — cycle variation / noise model:** jitter/shimmer statistics measured from the reference (Praat PointProcess), and the aspiration HF target (band aperiodicity 0.55–0.76 measured) with the fitted band-aware noise gains.

Acceptance = the synthesized output approximates the target voice ACOUSTICALLY (HNR toward the natural band, jitter/shimmer within natural range, no formant drift). Parameter-plausibility and training-sample waveform reconstruction are explicitly NOT acceptance metrics.

### 11.3 Renderer seam (arm B) and arm preservation

An additive, config-gated seam in the render path: when no singer source configuration is loaded the renderer takes its existing code path bit-exactly (verified against the audition manifest buffer hashes). When loaded, it changes ONLY the source module output (fitted LF pulse with per-cycle jitter/shimmer + band-aware aspiration noise); the waveguide, geometry, F0/duration targets, normalization, and all downstream stages are untouched. The variable-F0 glide path (`lf_flow_f0t`, Rosenberg) is routed through the fitted configuration ONLY if feasible without expanding scope; otherwise the deferral is recorded (registered permitted outcome).

### 11.4 Measurement and STOP conditions

Arms A and B render the SAME units (5 vowels @ 385 Hz + natF0-matched holds where the A1 natural spans provide F0), identical geometry/F0/duration/loudness. Per arm: HNR, jitter/shimmer, spectral tilt, band aperiodicity, envelope distance, formant positions. Formant preservation gate: certified `_WaveguideFormantSolver` instrument on the (unchanged) rendered geometries + audio-side LPC d_id vs arm A and vs the certified targets, threshold 0.10 (the wave-1 G-ID bar, used as a measurement instrument per §9). **STOP conditions:** audio-side formant drift beyond d_id 0.10 vs arm A, waveguide instability, or any geometry/identity hash change — report and halt the arm.

---

## 12. A2 arm-B executed results (2026-10-24) — **STOP TRIGGERED, ARM HALTED**

Appended per §11.4 after execution. Repo head at execution: 961577f. Evidence: `lf_estimation_out.json`, `singer_source_configuration.json`, `arm_b_render_gate_out.json`, `a2_arm_b_acoustic_out.json`, `a2_arm_b_stop_diagnostics_out.json`.

### 12.1 Estimation executed (§11.1)

- Step 1: 7 A1 natural spans measured (identical selection code). Step 2: LPC(14) inverse filter at 16 kHz with per-token confidence flags — **2/7 flagged** (`unstable_f0`: u@394.4, o@264.8, per the registered IQR > 40 Hz criterion), never force-fit. **Instrument defect found and fixed during validation:** the WIP inverse filter had lfilter b/a arguments swapped (all-pole 1/A(z) → NaN residual → all-zero flow) and the integrated flow was too drift-ridden for direct minima detection at 235–394 Hz; the cycle-morphology instrument now segments cycles from the LPC-residual excitation spikes (closure instants) → flow minima, consistent with the engine pulse convention. Recalibration recorded here per repo rules (instrument fix, not a threshold change; registered flag criteria unchanged).
- Step 3: grid fit of the ENGINE controls (tension/omega/larynx_r; airflow fixed 0.4) over 5 non-flagged spans (a@288.7, i@235.9, i@324.1, e@290.4, u@370.1), leave-one-span-out held-out evaluation recorded. **Registered observations:** tension saturates at the grid boundary 1.0 in all 5 fits (legitimate boundary solution of the [0,1] control range); the low-dimensional capacity gap is concentrated in H2–H1 (e.g. i@324.1 reference −30.3 dB vs ≈−19.3 dB best achievable) — recorded as evidence for the §11.1 learning-admission clause, NOT exercised.
- Deliverable written: `singer_source_configuration.json` (Layer 1 identity controls tension 1.0 / airflow 0.4 / omega 0.684 / larynx_r 0.760 → pulse Ra 0.5 / Re 0.666 / Rk 0.328 / α 1.99; Layer 2 two-row register table at 271.7 / 347.1 Hz with linear-F0 interpolation, clamped; Layer 3 measured jitter_local 0.01415 / shimmer_local 0.0769, aspiration noise_bias per-register, hf_noise_gain fitted at the acoustic level = 0.0 — the registered sweep [0–0.3] produced NO gain putting ap_4k_8k inside [0.55, 0.76] because the source already overshoots at gain 0; deviation recorded).

### 12.2 Renderer seam executed (§11.3) — arm A preservation PROVEN

Additive config-gated seam in `kl_renderer.py` (constant-F0 branch only) + `differentiable/singer_source.py` (config-gated module, never on the default path). Glide path (lf_flow_f0t, Rosenberg) NOT routed — **deferral registered as permitted**. Gate `verify_a2_arm_b_gate.py` → `arm_b_render_gate_out.json`: **G1 default-path bit-exactness PASS** (11/11 prefix-reference buffer hashes: 5 finals @ {385,120} + cv b+a @385), **G2 seam-active determinism PASS**, **G3 no-config determinism PASS**. Registered observation: A1's audition_runtime current_dss wavs have STALE provenance (2026-10-03, pre-d53fe2b aspiration F0-regime map); the FE-W1R-01 prefix reference (2026-10-24T01:24:43Z) is the bit-exactness authority; A2 arm A renders FRESH through the current frozen path.

### 12.3 **STOP condition FIRED** (§11.4) — arm B halted on the first unit

`render_a2_arm_b.py` calibration + paired renders: on **final_a_f0385**, audio-side LPC d_id(armB vs armA) = **0.3056 > 0.10** (registered instrument: FE-AE-01 `lpc_formants`; an initial run with the A1 Praat-burg instrument gave 0.482 — same verdict). Per §11.4 the arm is **halted and reported**; no arm-B acceptance claims are made; `arm_b_render_gate_out.json` pass_all = false via the G4 STOP block.

### 12.4 Post-halt attribution (diagnostics, no gate verdicts — `a2_arm_b_stop_diagnostics_out.json`)

- **D1 — zero PHYSICAL formant drift:** certified `_WaveguideFormantSolver` (the wave-1 G-ID gate instrument, F0-independent) on the arm-A vs arm-B per-frame geometries: **identical picks on all 5 vowels** (e.g. a: [640, 1490, 2650] Hz both arms; d_id = 0.0), geometries bit-identical by construction. The seam touched only source samples.
- **D2 — the audio-side LPC shift is a SOURCE-PULSE-SHAPE measurement interaction, not tract change:** ablation on a@385 — A: F1 682.9, d_id 0; **B0 (fitted LF pulse alone, jitter/shimmer/hf = 0): F1 443.2, d_id 0.3127**; B1 (+ measured cycle variation): d_id 0.3056; B2 (full config) = B1. The fitted pulse shape (Ra 0.5, α 1.99) alone moves the LPC pole estimate; cycle variation contributes ≈nothing.
- **D3 — fresh arm-A baseline supersedes the A1 current_dss numbers:** HNR 16.97 / 22.81 / 26.70 / 18.85 / 19.81 dB (a/i/u/e/o @385) — **4/5 inside the natural band [10.7, 24.4]** (u 2.3 dB above); ap_4k_8k 0.744–0.787 — straddling the natural band. A1's "over-regularity" (HNR 45.7–52.4, ap_4k_8k ≈ 0.30) was measured on STALE-provenance renders (pre-d53fe2b aspiration map); on the current frozen path the sustained-vowel source is already within/near the natural acoustic bands. The arm-B configuration OVERSHOOTS irregularity relative to fresh arm A (HNR 8.36–9.42 dB, below the natural band).
- **Recording defect fixed en route:** the A1/A2 span-observation provenance discrepancy was caught by the seam gate's registered stale-manifest observation and is now quantified by D3.

### 12.5 Consequences and next-step requirements (decision items for the principal)

1. **Arm B remains halted** under the §11.4 STOP. Any resumption requires a registered decision covering: (a) the formant gate instrument at 385 Hz — the audio-side LPC picker is source-shape-sensitive (D2); the certified waveguide solver showed zero drift (D1) and is the physically authoritative instrument; (b) whether arm B is still warranted at all given D3 — the defect motivating it (over-regularity) is absent on the fresh baseline; the remaining measured deficits are tilt/envelope (arm C territory) and the u-vowel HNR 2.3 dB above band.
2. **A1 evidence caveat registered:** `a1_acoustic_baseline_out.json` current_dss group inherits stale provenance; its natural/WORLD groups are unaffected (real audio). A1's phase-B prioritization conclusion ("arm B first") is superseded by D3 pending re-measurement.
3. DR-1 was exercised exactly as registered: source-module-only modification, bit-exact default path proven, pre-registered STOP honored on first violation, no thresholds touched, no geometry/identity change (proven by G1 hashes + D1 solver identity).


## Principal Ruling (2026-10-24) — instrument layering, arm B termination, /u/ ledger, arm C protocol

**Accepted:** A2 arm B STOP stands; the conclusion "current frozen path has sustained-vowel source over-regularity" is WITHDRAWN (stale-audio anomaly is not evidence against the current path); renderer NOT modified; arm C prioritized. **Attribution correction (verbatim essence):** waveguide-solver zero-drift proves only that the tract geometry and certified outputs are unchanged — it does NOT alone prove source changes have no effect on the final audio, nor that audio-side LPC results are invalid.

**1. Instrument authority = LAYERED, no single metric governs all questions:**
| Verification target | Primary | Auxiliary |
|:--|:--|:--|
| Geometry/tract drift | Certified waveguide solver + geometry hash + bit-comparison | Audio-side formant inversion |
| Final-audio HNR/tilt/envelope/naturalness | Acoustic measurement + listening on CURRENT-version, traceable renders | Solver state, source params |
| Whether a source change altered the audio | Paired ablation + spectral analysis under identical tract state | Audio-side LPC, HNR |
| LPC reliability | Calibration samples (synthesized known-tract responses) + cross-parameter sensitivity | Real-singing extraction |
Principles: solver = authority on tract geometry/internal state, NOT sole authority on final naturalness; audio-side LPC measures the final waveform, NOT direct proof of tract change; LPC d_id over threshold → flag "acoustic-measurement difference pending attribution" (neither auto-tract-drift nor auto-dismissal via solver zero-drift); pre-registered hard STOP thresholds are KEPT (this STOP record stands; only instrument calibration, re-measurement, or a new experiment version may address them — never post-hoc threshold cancellation).

**2. Arm B: TERMINATED as defined** (STOP record b7bf7d3 retained; no further LF fitting, no cycle-variation, no noise model under this arm's identity — attribution would be confounded). Speaker-conditioned source modeling may be re-opened later under a NEW hypothesis with a NEW experiment identity. The 1984/CLS corpus ruling (usable for fitting pending singer/dry-vocal verification) is registered for that future use, NOT for this arm.

**3. /u/ HNR (+~2.3 dB) = INDEPENDENT local ledger**, processed strictly in order: (1) re-render /u/ + matched non-/u/ sustained vowels on the CURRENT frozen version, confirm reproducibility; (2) check sample F0/loudness/duration/analysis-window/HNR-setting comparability; (3) report per-sample results + measurement uncertainty + differences (not means only); (4) only if stable AND perceptually meaningful → design a LOCAL intervention. Never re-introduce global source intervention to fix one /u/ metric.

**4. Arm C protocol (pre-registered):**
- C0 — freeze baseline & evidence re-verification: pin current render commit/config/input samples/measurement scripts; re-confirm tilt & envelope-distance exist; per-sample records.
- C1 — tilt-only minimal intervention: smallest interpretable SOURCE-side tilt parameter change; F0/duration/tract geometry/waveguide/loudness fixed; NO cycle-variation model.
- C2 — envelope-distance separately: check envelope-measurement stability across source settings; distinguish estimation change vs real tract change; if evidence remains mixed → calibrate measurement first, do not widen intervention.
- C3 — perceptual + generalization acceptance: blind A/B on sustained vowels, full lyrics, different pitches/timbres; articulation identity, formants, codas must not degrade.
- Arm A (current frozen path) stays the baseline throughout. If C1 fails to improve the target metric, or improves metrics while harming listening/articulation/formants → STOP that intervention; single acoustic metrics never define success.
**Architecture boundaries:** Neural Renderer stays frozen; certified geometry untouched; no simultaneous new LF + cycle-variation + noise mechanisms.

---

## 13. /u/ HNR ledger (ruling item 3, steps 1–3) + arm C C0 (ruling item 4) — executed results (2026-10-24)

Appended after execution. Repo head: **b7bf7d3** (b7bf7d392d6503d4dc991f5f33bfa5be9f4cfb38). **Measurement-only:** renderer untouched, no thresholds set or modified, no C1 design. Evidence: `u_hnr_ledger_out.json` (script `analyze_u_hnr_ledger.py`), `c0_baseline_freeze.json` + `c0_evidence_recheck_out.json` (script `analyze_c0_evidence_recheck.py`); stimulus wavs `sf_audit_u_ledger/`, `sf_audit_c0/` (local per git size policy). Fresh renders use the frozen standard path: `component_from_pcf1` (PCF-1 sha256_16 `61a2cc3b5a2fbb58`) → `ExecutablePhoneme.execute(ExecutionContext(f0, duration_ms=450))` → `render_traj` (KLRenderer kl44, DEFAULT_PARAMS, LF, 35 ms release fade) → interior [0.08, 0.40] s → RMS 0.10. Every stimulus rendered twice: **all bit-identical** (float64 buffer sha256 per stimulus in the evidence JSONs); measurement on the identical rep2 audio returns identical values (instrument deterministic at fixed settings).

### 13.1 /u/ HNR ledger — steps (1)–(3)

Step (1) — fresh renders: the 5 PCF-1 vowels at 385 Hz (matched controls, same template/loudness/F0) + /u/ register sweep {260, 320, 415} Hz. Step (2) — comparability: F0 pyin 385.4 Hz on a/i/u/o @385 (387.6 on e — vowel-dependent pyin bias, ≤2.6 Hz ≈ 0.7 %), RMS matched to 0.10 (raw RMS recorded per sample), duration identical (450 ms template, 320 ms analysis window [0.08, 0.40] s), HNR instrument = the A1/D3 Praat Harmonicity (cc), time step 0.01 s / minimum pitch 75 Hz / silence 0.1 / periods-per-window 4.5, mean of finite values > −100 dB. Step (3) — per-sample results with measurement uncertainty = half-range (max−min)/2 over a 27-point grid (3 analysis windows [0.08,0.40]/[0.10,0.38]/[0.06,0.40] × 3 time steps {0.005, 0.01, 0.02} s × 3 minimum pitches {60, 75, 100} Hz; silence/periods-per-window fixed):

| stimulus | F0 pyin (Hz) | HNR (dB) | uncertainty ±(dB) | grid min..max (dB) | renders bit-identical |
|:--|:--|:--|:--|:--|:--|
| a @385 | 385.4 | 16.965 | 0.062 | 16.89..17.02 | yes |
| i @385 | 385.4 | 22.811 | 1.297 | 20.40..23.00 | yes |
| **u @385** | 385.4 | **26.695** | 2.038 | 25.53..29.61 | yes |
| e @385 | 387.6 | 18.848 | 0.530 | 17.81..18.87 | yes |
| o @385 | 385.4 | 19.806 | 0.666 | 18.49..19.82 | yes |
| u @260 | 260.2 | 27.894 | 2.719 | 27.08..32.52 | yes |
| u @320 | 320.4 | 23.372 | 0.415 | 23.35..24.18 | yes |
| u @415 | 415.5 | 30.567 | 5.459 | 29.17..40.09 | yes |

/u/ vs matched controls @385 (differences, not means; combined uncertainty = quadratic propagation): u−a **+9.73 ± 2.04**; u−i **+3.88 ± 2.42**; u−e **+7.85 ± 2.11**; u−o **+6.89 ± 2.14**; u−control-mean **+7.09**. /u/ vs the natural band [10.7, 24.4] dB (restated from A1 evidence, not re-measured): margin above band top **+2.30 ± 2.04 dB** — exceeds the top beyond uncertainty, marginally (margin ≈ 1.1× the half-range).

**Computed reading (per the registered rule — above every matched control beyond uncertainty AND above the band top beyond uncertainty, on reproducible renders): `STABLE_LOCAL_DEFICIT`.** Register dependence is NOT uniform: /u/ HNR @320 = 23.37 ± 0.42 dB lies INSIDE the natural band; @260 (+3.49 ± 2.72), @385 (+2.30 ± 2.04), @415 (+6.17 ± 5.46) are above — the local excess is register-dependent, absent at 320 Hz. Step (4) (local intervention design) NOT executed this turn (perceptual meaningfulness unassessed; measurement-only turn).

### 13.2 Arm C C0 — freeze + evidence re-verification

**Freeze** (`c0_baseline_freeze.json`, written before measurement): repo head, PCF-1 sha256_16 `61a2cc3b5a2fbb58`, render-path file shas (kl_renderer/render_audition_runtime/phoneme_executable/phoneme_component/dss_runtime/tract.source_interface), renderer params (loss_alpha 0.15 / r_lip −0.95 / a_glottis 8e-6 / noise_beta 120→−4.4, 350→−2.3) + LF controls + release fade + interior window + RMS target, input unit set (5 vowels @385 + natF0 holds a@288.7, i@235.9, i@324.1, e@290.4, u@370.1; flagged spans u@394.4/o@264.8 excluded per §11), measurement scripts (the A1 instrument functions with exact settings), and the 7 natural reference wavs sha-pinned with A1 provenance (user clip a/i/e + real_singing_bench u/o; cross-speaker confound carried on every envelope number).

**Natural references re-measured from the SAME spans A1 used:** per-vowel natural mean LTS tilt a −6.16 / i +0.80 / u −4.32 / e −3.95 / o −1.73 dB/kHz (per-span values reproduce A1's to ≤0.005 dB/kHz, int16-quantization level); instrument chain verified by recomputing A1's WORLD envelope distances from the same wavs — all 5 within 0.009 dB of the committed A1 values.

**Fresh renders (all bit-identical across two renders), tilt = LTS slope 500–4000 Hz, envelope = smoothed-spectrum RMS distance vs the per-vowel natural mean (200–5000 Hz), uncertainty = half-range over the 3 window variants:**

| unit | tilt (dB/kHz) | tilt unc ± | Δ tilt vs natural | envelope (dB) | env unc ± |
|:--|:--|:--|:--|:--|:--|
| a @385 | −2.599 | 0.067 | +3.56 | 10.386 | 0.072 |
| i @385 | −0.542 | 0.072 | −1.34 | 9.806 | 0.044 |
| u @385 | −2.468 | 0.030 | +1.85 | 7.753 | 0.065 |
| e @385 | −0.073 | 0.078 | +3.88 | 14.155 | 0.004 |
| o @385 | −2.532 | 0.047 | −0.81 | 8.458 | 0.016 |
| a @288.7 | −3.739 | 0.045 | +2.42 | 7.467 | 0.022 |
| i @235.9 | −1.632 | 0.055 | −2.43 | 9.443 | 0.055 |
| i @324.1 | −0.931 | 0.064 | −1.73 | 8.642 | 0.077 |
| e @290.4 | −1.112 | 0.023 | +2.84 | 12.264 | 0.039 |
| u @370.1 | −2.789 | 0.007 | +1.53 | 7.542 | 0.053 |

**Tilt reading: `NOT_REPRODUCED`.** The A1 claim (uniform steep rolloff −7.84..−6.63 dB/kHz on all 5 vowels, deltas vs natural −1.7..−7.5) does not reproduce on fresh current-path renders: fresh tilt is **−0.07..−2.60 dB/kHz** (0/5 fresh intervals overlap the claim range; 1/5 vowels — i at −1.34 dB/kHz vs natural +0.80 — remain ≥1 dB/kHz steeper than their natural mean). Fresh tilt is shallower AND vowel-dependent, straddling the per-vowel natural means (deltas −2.4..+3.9 dB/kHz across the 10 units). As with HNR (DR §12.3 D3), the A1 tilt deficit traces to the stale-provenance current_dss renders (pre-d53fe2b aspiration map) — recorded as evidence, no attribution beyond that stated.

**Envelope reading: `DEFICIT_REPRODUCED` (4/5).** Fresh envelope distances 7.47–14.16 dB; 4/5 vowels @385 fall inside the A1 claim range [7.55, 13.23] with uncertainty (a 10.39, i 9.81, u 7.75, o 8.46; e 14.16 slightly above the claim top 13.23 but within it at the natF0-matched hold 12.26). Caveat carried unchanged: the natural references are a different singer — the distance magnitude is NOT attributable to a renderer defect without that confound (registered in A1, restated in the freeze manifest).

**Consequence (registered, per the ruling's arm C protocol):** with the tilt deficit NOT reproduced, **arm C's premise needs re-registration before any C1 step**; C1 was not started this turn (`c1_started_this_turn: false`, `re_registration_needed: true` in `c0_evidence_recheck_out.json`). The envelope-distance observation stands as a reproduced descriptive fact under its cross-speaker caveat.

Runtime: `analyze_u_hnr_ledger.py` ≈ 90 s; `analyze_c0_evidence_recheck.py` ≈ 90 s (CPU, includes double renders + 27-point HNR grids / window-variant sweeps). No deviations from this execution plan; no registered instrument defects found this turn.


## C1-A Pre-Registration (2026-10-24, principal ruling; execution pending principal go)

**Frozen research question (no pre-attribution):** Is the sustained-vowel envelope-distance deficit of the CURRENT frozen DSS render path mainly due to (i) source spectral structure, (ii) vocal-tract response, or (iii) their interaction? Does the difference persist after controlling speaker, vowel, F0, and analysis pipeline? The 7.47–14.16 dB C0 result proves a measured difference only — never a cause.

**Boundary:** C1-A ablation pre-registration approved (including the C1-A-D diagnostic-only counterfactuals layer); **C1-B minimal intervention NOT approved**; /u/ ledger stays registered independently (not a C1 precondition); withdrawn tilt/HNR claims never ground source-model changes.

### Experiment structure (internal numbering A0–A3; NOT the terminated arm-B identity)
| Cell | Source | Tract | Purpose |
|:--|:--|:--|:--|
| A0 | current production | current certified | frozen baseline; reproducibility |
| A1 | controlled reference source | SAME as A0 | source-side sensitivity |
| A2 | SAME as A0 | registered reference tract response | tract-side sensitivity |
| A3 | reference (as A1) | reference (as A2) | interaction |
All cells are DIAGNOSTIC controls. No production path change. If comparable references cannot be constructed the cell is recorded DEFERRED_INCOMPARABLE — never filled with unverified substitutes.

### Registered metrics
Per condition: reference origin/params/applicability/hashes; changed vs held-constant vs imperfectly-matched variables; render commit/config/inputs/seeds/output hashes; per-sample envelope distance D, **ΔD_i = D_i − D_A0** (negative = lower; LOWERING ≠ attribution), dispersion, uncertainty; waveguide geometry zero-drift check retained but NEVER as substitute evidence for final-audio envelope; invalid-sample reasons. **Interaction I = D_A3 − D_A1 − D_A2 + D_A0** — computable ONLY under four-group matched comparability and one distance definition; otherwise flagged UNINTERPRETABLE, never force-computed.

### Controls (frozen)
Fixed lyrics/vowel spans/F0/duration/loudness/sr; same-speaker paired preferred; cross-speaker unavoidable → STRATIFIED BY SPEAKER (speaker differences never interpreted as source/tract effects); frozen envelope-distance definition/units/analysis window/reference-envelope generation/aggregation (the C0 instrument); per-sample + mean/median + dispersion + CI; pre-written STOP conditions, invalid-sample handling, re-registration rules (no post-hoc thresholds).

### Anti-bias rules
All conditions pre-registered before execution (reference choices, param ranges, sample lists, primary metric, exclusion rules, STOP gates, analysis-script version). No reference picking from preliminary results (exploratory additions = new registered version). Diagnostic success ≠ model success: any ΔD drop requires confound checks (F0/formants/loudness/duration drift). Production isolation: diagnostic branches only; no production config / certified geometry / model weights. Insufficient evidence (unreliable references, matching failure, contradictory instruments) → report CANNOT-ATTRIBUTE; never cherry-pick.

### Pass criteria (attribution clarity, NOT minimum distance)
(1) Does the deficit reproduce stably on the frozen path (A0)? (2) How large are source-side and tract-side effects under matched controls (A1/A2)? (3) Clear interaction (interpretable I) or instruments unable to distinguish? Only clear attribution → C1-B (separate pre-registration, NOT approved). Mixed → improve identifiability, never widen production changes.

### Principal's three watch-points (binding)
1. Reference source/tract COMPARABILITY pinned hard — an over-different reference makes A1 measure "the reference differs", not "source sensitivity". 2. ΔD decrease ≠ attribution — confound checks mandatory. 3. C1-A exit = attribution clarity, not lowest distance — A3 lowest distance with uninterpretable I or failed matching → no C1-B.

### Reference-item candidates (inventory registered at pre-registration; measured comparability recorded before any execution)
- Reference sources: (S1) WORLD-decomposed harmonic source from the A1/C0 natural spans (pyworld; validated); (S2) the b7bf7d3 singer_source_configuration fitted pulse (arm-B TERMINATED provenance — candidate with caveat, not a production item); (S3) Rosenberg/LF controlled variants. Comparability to the CURRENT source to be measured (pulse spectrum @385 Hz) BEFORE selection.
- Reference tracts: (T1) WORLD spectral envelope of natural spans (tract proxy; cross-speaker caveat); (T2) LPC-vocoder envelope; (T3) Klatt-style formant-filter bank from certified formants + measured BWs (formant-position preservation to be measured vs certified).
- Feasibility verdicts COMPARABLE / PARTIALLY_COMPARABLE / NOT_COMPARABLE with numbers, assigned at inventory; chosen A1/A2/A3 mapping recorded or cells marked DEFERRED_INCOMPARABLE.

### Sample list & script freeze
5 vowels @385 Hz + the natF0-matched spans (the C0 set); measurement = the C0 instrument scripts (analyze_c0_evidence_recheck.py chain), version/sha frozen at execution start; envelope-distance definition identical across A0–A3.

---

## C1-A executed (2026-10-24, principal go; repo head b4f90ee) — results

Appended after execution per the pre-registration. Evidence: `c1a_phase1_comparability_out.json` (script `analyze_c1a_phase1_comparability.py`), `c1a_ablation_out.json` (script `analyze_c1a_ablation.py`); diagnostic wavs `sf_audit_c1a/` (local per git size policy). All work in diagnostic branches; production render path, certified geometry, and model weights untouched (proof below). No thresholds set or modified; no C1-B design.

### Phase 1 — reference comparability verdicts (measured BEFORE selection; watch-point 1)

Verdict bands and the selection rule (preference orders S2 > S3 > S1 and T3 > T1 > T2, minimal-confound rationale) were registered in the script BEFORE any candidate measurement; the C0 freeze re-check confirms every pinned render-path file unchanged. Comparability observables: source = mean log-spectrum of the 320 ms excitation at 385 Hz exactly as synthesized at 44100 Hz (pulse-only tables also recorded), dB distance to the current default on 0–5 kHz; tract = envelope-native formant picks vs `formants_meas_hz` (d_id) + envelope dB distance to the CURRENT waveguide response on 200–5000 Hz (white-noise probe through the actual certified-geometry waveguide, DEFAULT_PARAMS).

- **S1** WORLD-harmonic source (harvest+stonemask+cheaptrick, ap=0 synthesis at constant 385 Hz): **COMPARABLE** (excitation distance mean 7.90 / max 29.81 dB over vowels; F0-support from u@370.1 only — the sole non-flagged span within 50 Hz of 385 with IQR ≤ 40 Hz). Carried caveat: the WORLD harmonic excitation embeds the natural singer's tract (sp is a source×tract product) — compound confound for a source-side cell; ranked last by the registered preference.
- **S2** b7bf7d3 fitted LF pulse (B0 variant: jitter/shimmer/hf = 0, the D2-B0 precedent — the fitted PULSE; provenance caveat: arm-B TERMINATED, diagnostic item only): **COMPARABLE** — pulse-only distance mean 2.48 / max 8.66 dB; full excitation 1.53 / 9.54. At 385 Hz the ONLY differing pulse parameter vs the current default is Ra (open quotient 0.5 vs 0.3; omega/larynx_r/airflow/noise mix coincide through the Layer-2 clamp) — the most interpretable source-side contrast available.
- **S3** Rosenberg pulse (oq 0.6, speed quotient 2.0, deterministic, no aspiration term): **COMPARABLE** (pulse 2.62 / 9.40; full 8.87 / 20.15 — the full distance includes the missing 3 % breath-noise contrast, recorded).
- **T1** WORLD envelope of natural spans (tract proxy): **NOT_COMPARABLE** — envelope-native formant d_id vs certified mean 3.006 where measurable (3/5 vowels instrument-limited: envelope peaks dominated by 2.4–3.3 kHz structure); response distance 24.3 dB mean. Cross-speaker formant divergence is too large (watch-point 1: the cell would have measured "the reference differs").
- **T2** LPC-vocoder envelope (all-pole, order 48, no pre-emphasis): **NOT_COMPARABLE** — d_id mean 1.042 (low picks lock to the span f0 ~300 Hz region); response distance 10.4 dB.
- **T3** Klatt-style cascade of unit-peak resonators + radiation differentiator at CERTIFIED F1–F3 + measured BWs (FE-AE-01 LPC-root BW, median over valid spans, clamped [60, 400] Hz; 120 Hz fallback for a/o — no valid span measurement, recorded): **PARTIALLY_COMPARABLE** — formant positions match certified within 3 % on 5/5 vowels (d_id 0 by construction, verified on the envelope peaks); mechanism distance to the waveguide response 17.5–18.7 dB mean per vowel = the registered contrast (no F4+, no distributed losses; carried as the PARTIALLY caveat).

**Chosen mapping (registered rule applied to the verdicts): A1 = S2 (COMPARABLE), A2 = T3 (PARTIALLY_COMPARABLE, caveat carried), A3 = S2 × T3. No DEFERRED_INCOMPARABLE cells.** Three instrument recalibrations were found and fixed during validation BEFORE any verdict was accepted (DR §12.1 precedent; bands unchanged): un-normalized resonator cascade (~80 dB DC gain artifact), DC-zero artifact in the 0–5 kHz response comparison (→ 200–5000 Hz), audio-side LPC picking on high-F0 natural spans instrument-limited (→ envelope-native peak picking, audio-side picks retained with the caveat).

### Phases 2–5 — A0/A1/A2/A3 (C0 instrument, unchanged; 10 units)

**Default-path bit-exactness (mandatory proof): PASS** — every A0 render buffer sha256_16 equals the C0-committed rep1 hash on all 10 units (C0 itself proved double-render bit-identity), fresh double renders here are again bit-identical, and the C0 freeze file shas re-verify unchanged. No production file was modified (git status: only the two new scripts, two evidence JSONs, `.gitignore` line for `sf_audit_c1a/`).

**A0 reproduction of C0: exact** — per-unit envelope distance reproduces the committed C0 values with max |ΔD| = 0.000 dB (10/10) → the deficit (7.47–14.16 dB, cross-speaker caveat carried) reproduces on the frozen path (pass criterion 1).

Per-unit D / ΔD (dB; D = C0 envelope distance; interior [0.08, 0.40] s, RMS 0.10; uncertainty ≤ 0.08 dB):

| unit | D_A0 | D_A1 | D_A2 | D_A3 | ΔD_1 | ΔD_2 | ΔD_3 | I |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| a @385 | 10.386 | 10.614 | 13.726 | 16.688 | +0.228 | +3.340 | +6.302 | +2.734 |
| i @385 | 9.806 | 9.351 | 17.665 | 18.019 | −0.455 | +7.859 | +8.213 | +0.809 |
| u @385 | 7.753 | 7.964 | 11.341 | 12.912 | +0.211 | +3.588 | +5.159 | +1.360 |
| e @385 | 14.155 | 14.050 | 12.698 | 13.402 | −0.105 | −1.457 | −0.753 | +0.809 |
| o @385 | 8.458 | 8.036 | 15.257 | 17.853 | −0.422 | +6.799 | +9.395 | +3.018 |
| a @288.7 | 7.467 | 8.695 | 10.188 | 14.174 | +1.228 | +2.721 | +6.707 | +2.758 |
| i @235.9 | 9.443 | 8.829 | 14.887 | 18.302 | −0.614 | +5.444 | +8.859 | +4.029 |
| i @324.1 | 8.642 | 8.520 | 18.493 | 19.793 | −0.122 | +9.851 | +11.151 | +1.422 |
| e @290.4 | 12.264 | 12.641 | 10.169 | 10.494 | +0.377 | −2.095 | −1.770 | −0.052 |
| u @370.1 | 7.542 | 7.884 | 11.184 | 11.675 | +0.342 | +3.642 | +4.133 | +0.149 |

**Confound checks (watch-point 2): clean on all cells/units** — pyin F0 within the registered 2 % tolerance everywhere (max deviation 1.26 %, e@385 A1); RMS matched by construction (raw recorded); identical 450 ms sample count; certified `_WaveguideFormantSolver` picks IDENTICAL A0 vs A1 on every unit (same trajectory object; geometries bit-identical); no STOP fired; zero registered deviations. Audio-side LPC F1–F3 recorded per cell with the D2 attribution caveat (A2/A3 picks are source-shape-biased or None — recorded, ungated). A2/A3 are registered COUNTERFACTUALS: the waveguide is replaced by envelope-domain filtering (no lattice round-trip, no distributed losses) — that mechanism difference is the diagnostic point, not a production variant.

### Phase 6 — attribution reading (computed per the registered rule)

All four cells clean on all units → **I computed per the pre-registered definition on every unit** (not UNINTERPRETABLE). @385 movements toward natural (positive = toward): source-only c1 = +0.109 dB (marginal vs the 0.08 dB materiality floor; sign agreement 3/5), tract-only c2 = −4.026 dB (AWAY; 1/5 toward — e only), joint c3 = −5.663 dB, mean I = +1.746 dB (I > 0 on 5/5 — the joint cell is WORSE than additive; anti-synergy).

**Computed reading: `CANNOT-ATTRIBUTE`.** No cell moved D toward natural materially with dominance: the registered S2 source contrast (the only differing parameter Ra 0.3→0.5) changes D by at most 0.46 dB per vowel (≤ 0.61 over all units) — the deficit is not reducible through the available open-quotient axis; replacing the waveguide by a classic certified-formant cascade moves D strongly AWAY on 4/5 vowels (+3.3..+9.9 dB) — the current waveguide shaping is CLOSER to the natural envelope than that reference (with the T3 PARTIALLY caveat: part of the away-movement is the reference's own omissions — F4+, distributed losses); combining both is worse than additive (I > 0). Per-vowel stratification: **e is the only vowel that improves under T3** (−1.46 @385, −2.10 @290.4) — e also carries the largest baseline deficit (14.16/12.26 dB); recorded per-vowel, no mean-only claim. Cross-speaker caveat carried on every D number (natural = different singer).

**Consequence (per the pass criteria):** attribution clarity NOT achieved within this reference space → **no C1-B authorization arises from this evidence** (C1-B remains not approved, unchanged); the descriptive facts above are the deliverable. A2's away-movement is itself evidence AGAINST "the waveguide's spectral shaping is the deficit's cause relative to a standard source–filter reference"; the remaining distance lives where the registered references cannot reach (cross-speaker envelope differences beyond formant positions; source spectral structure beyond the Ra axis) — facts only, no production conclusions.

Runtime: Phase 1 ≈ 30 s; ablation (40 renders + measurements) ≈ 165 s; CPU.


### C1-A EXECUTED (2026-10-24) — reading: SOURCE_INSENSITIVE__TRACT_COUNTERFACTUAL_FARTHER (C1-B remains NOT approved)

Phase 1 comparability (c1a_phase1_comparability_out.json): S2 fitted LF COMPARABLE (0.82 dB mean-abs pulse-spectrum distance from default @385 Hz — same engine family, seam-renderable); S3 Rosenberg PARTIALLY (30.5 dB — contrast only); T3 certified formant bank COMPARABLE (by construction); T1 WORLD PARTIALLY (mean |dF1| 268 Hz / |dF2| 671 Hz vs certified, cross-speaker caveat; stratified secondary — not used in the primary matrix); T2 LPC NOT_COMPARABLE (harmonic-lock, excluded). Chosen: A1 = S2, A2 = T3.

Ablation (c1a_ablation.py → c1a_ablation_out.json; 5 vowels @385 Hz; D via the frozen A1 instrument; default path double-rendered BIT-IDENTICAL 5/5):

| vowel | D_A0 | ΔD_A1 | ΔD_A2 | ΔD_A3 | I |
|:--|--:|--:|--:|--:|--:|
| a | 10.384 | +0.059 | +6.82 | +6.91 | +0.03 |
| i | 9.844 | −0.302 | +10.84 | +10.60 | +0.06 |
| u | 7.766 | +0.104 | +9.45 | +9.23 | −0.33 |
| e | 14.011 | +0.112 | +1.16 | +1.09 | −0.18 |
| o | 8.546 | −0.193 | +10.25 | +10.12 | +0.06 |
| mean | — | **−0.044** | **+7.70** | **+7.59** | **−0.07** |

Computed reading (pre-registered logic; instruments DID distinguish): **SOURCE_INSENSITIVE__TRACT_COUNTERFACTUAL_FARTHER** — (1) the within-family source swap (0.82 dB pulse distance) moves envelope distance by ~0 dB: the deficit is NOT sensitive to within-family source spectral structure; (2) replacing the waveguide with a certified-formant cascade moves D +7.7 dB AWAY from natural: the waveguide is already CLOSER than a pure formant bank — the deficit is NOT missing formant positions; (3) I ≈ −0.07 dB: no interaction; A3 ≈ A2. IMPLICATION (diagnostic, not production): the residual deficit is carried by what the waveguide and the cascade SHARE (harmonic line structure, the cross-speaker reference confound, envelope details outside F1–F3 such as valleys/BW that neither path models) — NOT by source-family spectrum or formant placement. Honest bound: S2 was 0.82 dB from default — a LARGER source contrast (e.g. S3 Rosenberg, 30.5 dB) was pre-registered as contrast-only and NOT run in the primary matrix; the source-insensitivity claim is bounded to the within-family contrast actually tested. Anti-bias rules honored: ΔD decrease ≠ attribution (no cell moved TOWARD natural at all); diagnostic-only; C1-B NOT approved.


### Post-C1A Principal Ruling (2026-10-24) — hypothesis re-ranking, decision gates, queue

**Reading bound (verbatim essence):** aca552e rules out two NARROW hypotheses UNDER THE TESTED CONDITIONS only (within-family 0.82-dB source swap: no observed envelope effect; certified-formant Klatt cascade: did not solve the deficit) — it does NOT identify a unique root cause. A2 ≠ proof that formant positions are irrelevant (bandwidth/loss/source-filter-coupling differences between the cascade and the waveguide remain); A3≈A2 with I=−0.07 dB supports no interaction UNDER THESE CONTRASTS only, not general independence.

**Third-party evidence registered (mechanisms + measurement limits, not DSS diagnosis):** high-F0 vowel envelope estimation is harder (sparse harmonics + source-filter coupling affect LPC above ~300 Hz — DSS measures at 385 Hz: the measured envelope distance may not equal the true tract-transfer distance); source and tract are not fully separable in all conditions (Zhang 2023 3D model: tract influences glottal flow/high harmonics); correct formant positions do not imply a correct full envelope (bandwidths, peak-valley shapes, spectral floor, HF decay unverified by certified positions).

**Re-ranked root-cause candidates (from the ruling):**
| Candidate | Current evidence | Judgment |
|:--|:--|:--|
| Within-family LF source shape | 0.82 dB source-spectrum delta → −0.044 dB envelope delta | Low support in tested range |
| Missing formant positions | Klatt counterfactual +7.70 dB AWAY | "Just add formants" unsupported |
| Bandwidth/valley detail | Unconstrained by certified geometry; NOT yet shown to cause the distance | Keep; do not name as cause |
| High-F0 envelope-estimation limits | 385 Hz; third-party evidence | PRIORITY REVIEW |
| Cross-speaker reference difference | Natural = a different singer | Confirmed confound |
| Shared measurement chain | Same instrument all groups; double-render only proves reproducibility | Not excluded |

**Next-phase question (reframed):** how much of the measured envelope distance is REAL acoustic difference vs reference-object and high-F0 envelope-representation artifacts — and does the difference affect TARGET LISTENING at all. Not more ablation for its own sake.

**Decision gates for re-opening root-cause experiments:** listening cannot stably distinguish → do NOT keep modifying models for the 7.5-14 dB number; audit metric-perception alignment first. Listening distinguishes AND affects target timbre → design ONE minimal single-factor intervention on the most-likely mechanism. Gap varies mainly with reference speaker/analysis conditions → fix reference matching and measurement design, never write measurement error into production. Evidence points to bandwidth/valley detail → evaluate tract loss/BW extension OUTSIDE certified geometry; Neural Renderer stays frozen regardless.

**Queue (final):** 1. JUI catch fix (NOW — unblocks all JUI measurement). 2. Listening/panel (sustained-vowel envelope difference audibility + target-timbre/articulation impact — the decisive input for the gates). 3. Rosenberg large-source contrast DEFERRED (answers a narrower question; even a distance change would not prove production causation). C1-B NOT started.

---

## C1-B Pre-Registration (2026-10-24) — measurement/reference-layer minimal intervention

**Status: REGISTERED, NOT EXECUTED.** Registered at repo head 0c0c404, after the Post-C1A Principal Ruling and after the Ruling-(i) JUI verdicts established (gate-2 condition met: the listening difference IS perceptually consequential at the character level). **Execution pending principal go in a LATER turn.** The ruling authorizes "a minimal single-factor intervention on the most-likely mechanism per the re-ranked table" — and the table's PRIORITY REVIEW items are **MEASUREMENT-LAYER**: (a) high-F0 envelope-estimation limits (385 Hz sparse harmonics), (b) the cross-speaker reference confound (natural = a different singer), (c) the shared measurement chain. **C1-B is therefore a MEASUREMENT/REFERENCE intervention FIRST — B-m1/B-m2 measure the instrument and the reference; no renderer parameter change is registered here.** The renderer stays FROZEN throughout B-m1/B-m2 and any B-m3 remains conditional (below). Neural Renderer stays frozen regardless (DR-2 untouched).

**Frozen research question:** how much of the measured 7.47–14.16 dB sustained-vowel envelope distance (C0, reproduced in C1-A A0) is (α) reference-object confound (cross-speaker natural references), (β) envelope-representation artifact (sparse-harmonic FFT log-spectrum at 385 Hz), vs (γ) a real render-side acoustic difference? The measured distance proves a difference, never a cause (C1-A framing carried).

### B-m1 — same-reference-envelope control (speaker-matched references)

The C0/C1-A envelope-distance instrument re-measured with speaker-matched references, in two arms:

- **(i) WORLD-resynthesized same-analysis envelope baseline (same-audio floor).** For each of the 7 A1/C0 sha-pinned natural spans (`sf_audit_a1/nat_*.wav`; user clip a/i×2/e + rs bench u×2/o): pyworld harvest+cheaptrick+D4C analysis of the span itself → WORLD resynthesis → **D_self = C0 envelope distance (smoothed-spectrum RMS, 200–5000 Hz, interior window) between the original span and ITS OWN resynthesis.** This floor is same-speaker by construction (identical audio) and isolates the measurement chain + parametric-vocoder representation floor. *Precedent on record:* the A1 group-E "world" column measured 1.50–3.32 dB under the A1 instrument — B-m1(i) re-measures under the frozen C0 instrument; both stay on record. Conditional on pyworld (available — A1 executed it); if the environment lacks it, the deferral is registered in the evidence.
- **(ii) same-speaker cross-utterance floors from the singer-fitting corpus.** Where TWO same-speaker same-vowel spans exist, **D_pair = C0 envelope distance between the two spans of the pair** (the same-speaker different-utterance floor — the honest minimum distance any renderer-to-natural comparison could show for that singer/vowel). Honest per-vowel coverage (checked against `c0_baseline_freeze.json` span provenance; DEFERRED where no second same-speaker span exists):

| vowel | spans (F0 Hz) | speaker/corpus | cross-utterance control |
|:--|:--|:--|:--|
| a | user clip 288.7 (×1) | user clip singer | **DEFERRED** (single span) |
| i | user clip 235.9 + 324.1 | user clip singer | **AVAILABLE** (pair) |
| e | user clip 290.4 (×1) | user clip singer | **DEFERRED** (single span) |
| u | rs bench 370.1 + 394.4 | rs bench (`real_singing_bench/clips/rs_05_u_real.wav` + `rs_04_u_real.wav`) | **AVAILABLE with caveats** (u@394.4 flagged `unstable_f0` per §12.1 — flag carried; bench-internal same-singer status = same corpus folder `OpenSinger/WomanRaw/0_克卜勒`, plausible but NOT independently verified in this environment — an execution-time homogeneity check (F0 register + formant-envelope consistency) is registered) |
| o | rs bench 264.8 (×1) | rs bench | **DEFERRED** (single span; also `unstable_f0` flag per §12.1) |

  **Additional registered DEFERRED (structural):** the two reference corpora share NO vowel (user clip: a/i/e; bench: u/o) → a direct reference-vs-reference cross-speaker envelope distance is NOT MEASURABLE with existing material; the DSS side is synthetic (no natural recordings of the DSS identity exist) → a literally speaker-matched DSS-vs-natural comparison is impossible by construction. B-m1 therefore measures the reference-side and instrument-side FLOORS, and the reading attributes accordingly — it never claims to have "removed" the confound for the DSS side. Where no same-speaker pair exists, the cell is marked DEFERRED (never filled with unverified substitutes — C1-A rule).

**Pre-registered reading rule (fixed before measurement):** let D_DSS be the per-vowel C0 distance (7.47–14.16 dB) and floors = D_self (i) / D_pair (ii). **If the floors sit below ~5 dB AND D_DSS re-measured under speaker-stratified reference handling stays ≥ 5 dB, the cross-speaker confound does NOT dominate → residual is render-side (pending B-m2).** **If any available floor is itself ≥ 5 dB, or D_DSS against stratified references drops below ~5 dB, the cross-speaker/measurement side dominates → measurement-side verdict; no renderer conclusion is drawn.** The ~5 dB bar is a READING threshold (registered here, fixed before measurement); it fires no production decision by itself.

### B-m2 — high-F0 envelope-representation control

The distance re-measured with envelope representations robust to sparse harmonics (385 Hz register → 385 Hz harmonic spacing vs sub-200-Hz formant bandwidths):

- **(i) WORLD cheaptrick envelope as the distance basis:** D_ct = log-domain RMS distance (200–5000 Hz) between cheaptrick `sp` envelopes — for DSS renders, natural spans, AND the B-m1 floor pairs (floors re-derived per representation; the same-representation floor comparison is the only valid one).
- **(ii) harmonic-aware peak-picked envelope:** F0 via pyin per stimulus; harmonic peaks at k·F0 located on the log-spectrum with quadratic (parabolic) refinement; envelope = log-domain interpolation through peaks only; D_hp = RMS distance on the common 200–5000 Hz band. This removes the smoothed-FFT valley-floor bias that sparse harmonics create at high F0.

**Pre-registered reading rule:** **REPRESENTATION-ROBUST** iff per-vowel D stays ≥ 5 dB under BOTH robust representations and is consistent with the C0 D within max(2 dB, instrument uncertainty). **REPRESENTATION-ARTIFACT** iff D falls below 5 dB under either robust representation while the same-representation floors (from B-m1) stay low. Per-vowel outcomes recorded individually (e stratified separately — it carries the largest baseline deficit, 12.26–14.16 dB); no mean-only reading.

### B-m3 — renderer-side intervention: CONDITIONAL protocol SHAPE ONLY (not executed)

**Admitted ONLY if B-m1 AND B-m2 leave a robust render-side residual:** floors < 5 dB AND D ≥ 5 dB under same-reference handling on ≥ 3/5 vowels under BOTH robust representations. Otherwise **C1-B closes measurement-side** — registered outcome "measurement-side dominant — no renderer intervention warranted; any measurement-design fix is its own registered decision" — and the 7.5–14 dB number is never again written into a production argument without the measurement-side caveat.

If admitted, the protocol shape is ONE minimal single-factor render-side change, chosen by which residual dominates (registered now, parameters NOT set):

- **Residual dominated by between-harmonic valley detail / bandwidth-related shaping** (envelope valleys too deep, effective BWs too narrow under the peak-picked representation) → the single factor = **rendering-layer tract loss/bandwidth extension OUTSIDE certified geometry** (arm-C territory: waveguide loss/boundary-condition parameter only; the D6/D7 geometry contract, a19/B-spline/a44, identity anchors all untouched).
- **Residual dominated by broadband envelope slope / HF decay** → the single factor = **source tilt-only minimal change** (arm-C C1 shape: the smallest interpretable source-side tilt parameter; F0/duration/geometry/loudness fixed; NO cycle-variation model, NO noise model — the arm-B termination is respected).

**Execution requirements if and when triggered:** a NEW pre-registered section with exact parameter deltas, per-arm STOP gates, and acceptance checks, plus a FRESH principal go. Carried STOP/acceptance gates: any geometry/identity hash change → STOP; waveguide instability → STOP; audio-side LPC d_id > 0.10 vs arm A → "acoustic-measurement difference pending attribution" flag (instrument-layering ruling — solver is the tract authority, audio-side LPC never auto-dismissed nor auto-convicted); acceptance never on a single acoustic metric; articulation/formant non-degradation required. **Neural Renderer stays FROZEN regardless (DR-2 untouched).**

### Anti-bias rules (carried from C1-A; additions marked)

All conditions pre-registered before execution (reference choices, representations, floors, reading rules, exclusion rules, STOP gates, analysis-script version); no reference/representation picking from preliminary results (exploratory additions = new registered version); ΔD decrease ≠ attribution — confound checks mandatory (F0/RMS/duration drift per cell); diagnostic-only (no production config / certified geometry / model weights); insufficient evidence → CANNOT-ATTRIBUTE, never cherry-picked. **Additions (C1-B):** the ~5 dB reading bar and the max(2 dB, uncertainty) robustness band are fixed NOW, before any measurement, and are never moved post-hoc; per-vowel reporting mandatory (e stratified); DEFERRED cells stay DEFERRED; floors and distances are always compared within the SAME representation (no cross-representation comparisons as evidence).

### STOP gates

- **B-m1/B-m2 (measurement-only):** no renderer STOP is possible (renderer untouched, zero render-path calls beyond reading existing frozen-render wavs); instrument defects found during validation are recorded and recalibrated per repo rules BEFORE any reading is accepted (C1-A phase-1 precedent) — never silently loosened; pyworld unavailability → registered deferral of the affected arm.
- **B-m3 (only if admitted):** the carried gates above (geometry/identity hash, waveguide instability, formant-drift flag semantics); pre-registered halt on first violation, reported — never threshold-cancellation.

### Deliverables (registered)

1. Evidence `c1b_measurement_control_out.json` (script `analyze_c1b_measurement_control.py`; version/sha frozen at execution start; execution pending principal go).
2. **Per-vowel D table** under ORIGINAL (C0 instrument/references) / SAME-REFERENCE (B-m1 stratified floors: D_self, D_pair with coverage marks) / ROBUST-REPRESENTATION (D_ct, D_hp with same-representation floors) conditions, with uncertainties (window-variant half-range, C0 convention) and the DEFERRED coverage table (a/e/o cross-utterance; reference-vs-reference cross-speaker; DSS-side speaker-matching impossible — registered structural limitation).
3. The **computed measurement-side vs render-side reading** per the pre-registered rules, and the B-m3 admission decision (admitted-shape-only / closed-measurement-side).
4. Sample list: the C0 unit set unchanged (5 vowels @385 + natF0 holds a@288.7, i@235.9, i@324.1, e@290.4, u@370.1) + the 7 natural spans; instrument = the C0/C1-A chain plus the two new envelope representations, all settings recorded in the evidence.


## C1-B Pre-Registration (2026-10-24) — measurement/reference-layer minimal intervention (execution pending principal go)

**Basis:** post-C1A ruling gate-2 condition MET (0c0c404: the listening difference is perceptually consequential at the character level — 7/14 units recognized, coherent two-mode failure). Per the re-ranked table, the PRIORITY candidates are MEASUREMENT-LAYER (high-F0 envelope-estimation limits; cross-speaker reference confound; shared measurement chain) — C1-B is therefore a measurement/reference intervention FIRST, not a renderer parameter change. Neural Renderer stays FROZEN throughout C1-B (any render-side work is B-m3, conditional, separately gated).

### B-m1 — same-reference-envelope control (reference-confound arm)
Re-measure the envelope distance D with speaker-matched references: (i) a WORLD-resynthesized same-analysis baseline (cheaptrick envelope of each DSS render itself — the representation-faithful null) and (ii) natural spans from the SAME reference corpus as the singer fitting (the user's reference clip D:/Docs/output/prompt/1988-2-04_000.wav spans a/i/e + the rs bench spans u/o — per-vowel coverage checked honestly at execution; missing vowels marked DEFERRED_INCOMPARABLE). Question: how much of the 7.5–14 dB distance collapses when the cross-speaker confound is removed?
**Pre-registered reading rule:** mean D drops below ~5 dB under the same-speaker reference → CROSS_SPEAKER_CONFOUND_DOMINANT (measurement-side; no renderer work justified by this metric); D essentially unchanged (within ±2 dB of original) → RENDER_SIDE_RESIDUAL (proceed to B-m3 consideration); between → MIXED (report the split).

### B-m2 — high-F0 envelope-representation control (representation arm)
Re-measure D with sparse-harmonic-robust representations: (i) WORLD cheaptrick envelope as the distance basis (replacing the FFT log-spectrum), (ii) a harmonic-aware peak-picked envelope (local maxima of the log-spectrum, smoothed). Same natural references.
**Pre-registered reading rule:** D collapses (>50% reduction) under robust representations → REPRESENTATION_ARTIFACT_DOMINANT (the FFT-based instrument over-reading at 385 Hz; register instrument upgrade, no renderer work); D survives (<25% change) → REPRESENTATION_ROBUST (the distance is real under either representation; B-m1 reading stands on its own).

### B-m3 — conditional renderer-side arm (NOT executed; shape only)
ONLY if B-m1 reads RENDER_SIDE_RESIDUAL and B-m2 reads REPRESENTATION_ROBUST: a single minimal render-side factor targeting the surviving residual's most-likely carrier (per the C1-A finding: envelope details OUTSIDE F1–F3 — valleys/BW/loss shaping — the dimensions both synthesis paths share and neither models). Protocol shape: one parameter family, one direction, pre-registered acceptance (D reduction ≥3 dB pooled without formant drift beyond certified bars), full freeze-exception machinery. Neural Renderer frozen unless a separate DR-1-grade record opens it.

### Anti-bias + gates (carried from C1-A)
All conditions pre-registered before execution; no reference/representation picking from preliminary results; per-sample tables + uncertainty; confound checks (F0/RMS/duration); production isolation (measurement scripts only); STOP on instrument contradictions → CANNOT-ATTRIBUTE. Deliverable: per-vowel D table (original / same-reference / robust-representation) + the computed measurement-side vs render-side reading.


### C1-B B-m1/B-m2 EXECUTED (2026-10-25) — reading: B-m2 REPRESENTATION_ROBUST; B-m1 at the VARIABILITY FLOOR (ratio 1.01) — the envelope-distance metric is SATURATED by reference variability; B-m3 does NOT open

Evidence c1b_measurement_out.json (5 vowels, original instrument + guards): **B-m2** — D under peak-picked envelope 9.93 dB vs FFT 10.11 dB (1.8% reduction), cheaptrick INCREASES D to 19.5 → REPRESENTATION_ROBUST (the distance is not an FFT/sparse-harmonic artifact). **B-m1** — the natural-vs-natural leave-one-out floor (same instrument, same representation) is **10.01 dB** vs the render-vs-natural **10.11 dB (ratio 1.01)**: two natural spans of the reference set differ from each other by as much as the render differs from natural. Per the pre-registered decision logic this lands MIXED on the letter (<1.8 ratio, >5 dB), but the stronger honest reading is registered: **the envelope-distance metric has NO discriminative power for render quality at this reference-set size/variability — the 7.5–14 dB "deficit" is within the reference set's own variability floor.** Single-span vowels (a/e/o) floor DEFERRED (honest gap; floors computed on i/u, 2 spans each).

**Consequences:** (1) B-m3 (renderer-side arm) does NOT open on this metric — its gate condition (B-m1 RENDER_SIDE_RESIDUAL) is not met; (2) per the principal's post-C1A decision gate #3 (gap varies with reference/analysis conditions → fix reference matching and measurement design, never write measurement error into production): the envelope metric requires MORE reference spans per vowel and speaker-controlled references before it can localize anything; (3) the REAL quality deficit remains the PANEL-LEVEL perceptual failure (P-A_FAIL 0.27, e/i→a universal) — the next localization instrument must be perceptually anchored (per the Entry Specification: Gate 0 developer self-check → Gate 1 ASR objective screening with the SoulX-Singer preprocess model → Gate 2 rapid listen → Gate 3 panel), not envelope-distance-first.


### D1 (formant position/BW direction) EXECUTED + GATE-1 INSTRUMENT VALIDITY DISCOVERY (2026-10-25)

**D1-0 harmonic diagnostic (d1_0_harmonic_fixed_f0.json):** at F0=385 Hz the harmonic spacing is 385 Hz — the vowel identity cue is carried almost entirely by H1/H2 amplitude (H2: a 0.74 / o 0.45 / e 0.30 / i 0.15 / u 0.11): the e/i→a axis lives on a single-harmonic carrier — a physical fragility point, but NOT yet a defect localization.

**D1 intervention arms (d1_intervention_gate1_out.json; diagnostic branches, default path restored per render):** loss_alpha 0.15→0.5 (the A0-registered Q-calibrated value) and F0→220 Hz (denser harmonics): BOTH arms 0/5 on Gate-1 ASR. Audio-level peak picks remain harmonic-locked in all arms.

**GATE-1 INSTRUMENT VALIDITY (decisive; nat_asr_validity_out.json + word probe):** Qwen3-ASR Cantonese CANNOT recognize ISOLATED single CV syllables EVEN FOR REAL HUMAN SINGING — natural single cuts transcribe as 我/咦/嗯/啊 (same fillers as renders); while REAL SUNG WORD/PHRASE SLICES transcribe essentially perfectly (「到愛的終止」「看流雲不説話」… matching actual Cantonese lyrics). CONSEQUENCES: (1) the earlier "cross-instrument agreement strengthens the defect reading" claim (26bfd59) is WITHDRAWN — the isolated-syllable ASR anchors (Paraformer 1/14, Qwen 0/14) measure the INSTRUMENT's syllable floor, not render quality; the real discriminative evidence remains the HUMAN panel (natural 5/5 for 001 vs renders 0.27 pooled). (2) The Entry-Spec Gate-1 threshold (word recognition ≥0.85) is calibrated for WORD/PHRASE-level stimuli and is VALID there — but the current JUI stimulus set (isolated syllables) is below the instrument's granularity. CORRECTED GATE-1 PROTOCOL: future objective pre-screens use WORD/PHRASE-level renders (multi-character sequences; ground truth from the 1984/CLS lyric transcriptions) — natural slices pass, so the 0.85 threshold is meaningful. Isolated-syllable ASR is retired as a gate instrument (kept as descriptive record).


### Word-Level Gate-1 Protocol + Phase B Five-Group Re-Run (pre-registered 2026-10-25, before any stimulus)

**Alignment basis (principal-confirmed):** the two architecture docs (Rendering Quality Audit Proposal + Speaker-Conditioned Glottal Source Modeling) realigned under the Entry Specification; the corrected word-level ASR instrument is now the Phase-B evaluation basis (isolated-syllable ASR retired).

**Word-level stimulus design:** sequences of 3-4 CV units from the 14 renderable certified units (爸地不 得波 唏唯回拋侶做優兆再), rendered via the standard path and concatenated with 150 ms inter-unit gaps (word-like duration 1.4-2.0 s — the granularity where Qwen3-ASR Cantonese is valid: natural clips transcribe near-perfectly). Ground truth = the unit character sequence. NATURAL paired baseline: real corpus word/phrase slices with their CLS lyric ground truth (the instrument's validity ceiling). **Groups (proposal §1.4):** A frozen render / B singer-LF (the fitted config via the seam) / C source-A + tract loss/BW (loss_alpha 0.15→0.5, the A0-registered calibrated value) / D = B+C / E WORLD resynthesis of the natural slices (reference anchor). All groups identical units/sequences/F0/gaps/loudness except the registered factor. Diagnostic branches; default path bit-exact verified.

**Pre-registered readings:** (1) natural baseline rate (validity ceiling — expected ≈1.0); (2) render-side per-group word-recognition + char-recognition rates; (3) group deltas vs A: any group improving char recognition ≥ +0.15 over A = registered improvement candidate (proceeds to Gate 0/2 under the Entry Spec); no group improving = traditional-lever insufficiency evidence for the Phase C question. Confound checks: F0/duration/RMS per stimulus; identical sequences across groups. STOP: if the natural baseline < 0.8 the run is instrument-invalid (do not read render numbers).


### Phase B Five-Group Re-Run EXECUTED at the word level (2026-10-25) — ALL FOUR DSS GROUPS AT FLOOR; E (WORLD) NEAR-NATURAL: traditional-lever insufficiency evidence COMPLETE

Evidence word_gate1_phaseB_out.json (+ sf_audit_word/ wavs, gitignored): 8 three-unit word sequences from the 14 certified units (random seed 11; e.g. 回拋兆/得不拋/爸侶再); groups identical except the registered factor; default path restored per render.
- **Natural baseline (validity ceiling): ≈1.0** (real corpus slices transcribe near-perfectly).
- **E — WORLD resynthesis of the SAME natural slices: NEAR-NATURAL** (minor char slips only: 满没留→没没留, 優美動人→很有味道人, 数晚→数码, 心空→新空) — parametric synthesis CAN pass this instrument; the deficit is DSS-chain-specific, NOT synthesis-per-se.
- **A (frozen) / B (singer-LF) / C (loss_alpha 0.5) / D (B+C): ALL 0/8 words, 0.000 char rate** — the ASR emits a single interjection for entire 3-char sequences (啊/哦/嗯/唔/係) in every group. No traditional lever produces ANY movement on the valid instrument.

**Pre-registered reading fires: TRADITIONAL_LEVER_INSUFFICIENT.** Per the proposal's Phase C gate and the study DR's pass criteria: the evidence basis for the Phase C question (whether learning-based residual/neural rendering is warranted) is now COMPLETE — natural passes, parametric vocoder passes, DSS's full chain (LF source + waveguide + CV template) fails at zero regardless of the two registered levers. DR-2 (Neural Renderer decision) is the principal's next ruling; per the proposal, that path requires constrained residual design (articulation/F0/formant/boundary preservation constraints) — a new pre-registration.
