# A2 Arm B — STOP Report (Source-Filter Rendering Quality Audit & Minimal Intervention Study)

- **Date:** 2026-10-24
- **Status:** EXECUTED — **PRE-REGISTERED STOP CONDITION FIRED; ARM B HALTED** (no arm-B acceptance claims)
- **Repo head at execution:** 961577f
- **Authority:** Study DR `docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md` §11 (pre-registered protocol, DR-1 admitted on the A0+A1 evidence package) and §12 (executed results, appended after the halt)
- **Scope exercised (DR-1, source module ONLY):** LF parameterization + cycle variation + band-aware aspiration. Prohibited and untouched: geometry, F0 targets, formant targets, phoneme boundaries, certification criteria, duration.

---

## 1. What was built

1. **Estimation (`analyze_a2_lf_estimation.py` → `lf_estimation_out.json`)** — the DR §11.1 three-step method on the 7 A1 natural spans (user reference clip TextGrid spans + registered rs bench clips):
   - Step 1 observables per span (F0, harmonics/decay, tilt, jitter/shimmer, band aperiodicity);
   - Step 2 LPC(14) inverse filtering (16 kHz, WOLA) for INITIAL estimation only, mandatory per-token confidence flags: **2/7 flagged `unstable_f0`** (u@394.4, o@264.8) and excluded — never force-fit;
   - Step 3 grid fit of the ENGINE's own controls (tension/omega/larynx_r; airflow 0.4) over the 5 non-flagged spans, with leave-one-span-out held-out objectives.
   - **Instrument defect found and fixed during validation** (recorded in DR §12.1): the WIP inverse filter had `lfilter` b/a arguments swapped (all-pole 1/A(z) → NaN residual), and the integrated flow was too drift-ridden for direct minima detection at 235–394 Hz; cycle segmentation now uses the LPC-residual excitation spikes → flow minima. Recalibration recorded; registered flag criteria unchanged.
   - **Capacity observation:** the low-dimensional engine parameterization cannot reach the reference H2–H1 on some spans (i@324.1: −30.3 dB reference vs ≈−19.3 dB best achievable) — recorded as evidence for the §11.1 learning-admission clause, NOT exercised.

2. **Fitted deliverable (`singer_source_configuration.json`)** — singer source configuration, target-voice fitting, explicitly NOT a physiological claim:
   - **Layer 1 (identity):** controls tension 1.0 / airflow 0.4 / omega 0.684 / larynx_r 0.760 → pulse Ra 0.5, Re 0.666, Rk 0.328, A0 0.7, α 1.99; spectral-tilt tendency recorded.
   - **Layer 2 (conditional):** register table at 271.7 Hz (3 spans) and 347.1 Hz (2 spans), linear interpolation in F0, clamped to the fitted range.
   - **Layer 3 (cycle variation / noise):** measured jitter_local 0.01415 / shimmer_local 0.0769 (Praat, non-flagged spans); aspiration: per-register noise_bias, `hf_noise_gain` fitted at the acoustic level = **0.0** (registered sweep [0–0.3] found no gain putting ap_4k_8k inside the measured natural band [0.55, 0.76] — the source already overshoots at gain 0; deviation recorded).
   - Confidence: 5/7 spans fitted, flagged spans listed in the config.

3. **Renderer seam (DR §11.3)** — additive, config-gated: `kl_renderer.py` constant-F0 branch uses the singer source ONLY when `KLRenderer(source_config=...)` is explicitly loaded (`differentiable/singer_source.py`; seeded, deterministic; never on the default path). The variable-F0 glide path (`lf_flow_f0t`, Rosenberg) is NOT routed through the configuration — **deferral registered as permitted**.

## 2. Gates

| Gate | Result |
|:--|:--|
| G1 default-path bit-exactness (no config) vs FE-W1R-01 prefix reference | **PASS 11/11** (5 finals @ {385, 120} Hz + cv b+a @385 buffer sha16 identical) |
| G2 seam active + deterministic + finite (config loaded) | PASS |
| G3 no-config render determinism | PASS |
| G4 formant preservation, per stimulus (audio-side LPC d_id vs arm A ≤ 0.10) | **FAIL on the first unit → pre-registered STOP** |
| Overall `arm_b_render_gate_out.json` pass_all | **false** (via the G4 STOP block — honest halt, not silent) |

## 3. The STOP event and its attribution

**Event:** on `final_a_f0385` (first paired unit), audio-side LPC d_id(armB vs armA) = **0.3056 > 0.10** with the registered FE-AE-01 `lpc_formants` instrument (an initial pass with the A1 Praat-burg tracker agreed: 0.482). Per DR §11.4 the arm was **halted and reported**.

Post-halt diagnostics (`analyze_a2_arm_b_stop_diagnostics.py` → `a2_arm_b_stop_diagnostics_out.json`; attribution evidence only, no gate verdicts):

- **D1 — zero physical formant drift:** the certified `_WaveguideFormantSolver` (the wave-1 G-ID instrument, F0-independent) on the arm-A vs arm-B per-frame geometries gives **identical picks on all 5 vowels** (e.g. a: [640, 1490, 2650] Hz both arms; d_id = 0.0); geometries bit-identical by construction. The seam touched only source samples.
- **D2 — the audio-side LPC shift is a source-pulse-shape measurement interaction:** ablation on a@385 — arm A: F1 682.9 Hz; **B0 (fitted LF pulse alone, jitter/shimmer/hf = 0): F1 443.2 Hz, d_id 0.3127**; B1 (+ measured cycle variation): 0.3056; B2 (full config) = B1. The fitted pulse shape (Ra 0.5, α 1.99) alone moves the LPC pole estimate; cycle variation contributes ≈nothing. The audio-side LPC picker at 385 Hz is source-shape-sensitive — consistent with the pre-declared high-F0 harmonic-locking limitation.
- **D3 — fresh arm-A baseline supersedes the A1 current_dss numbers:**

| vowel @385 Hz | HNR (dB) | in natural band [10.7, 24.4]? | ap_4k_8k |
|:--|:--|:--|:--|
| a | 16.97 | yes | 0.756 |
| i | 22.81 | yes | 0.765 |
| u | 26.70 | no (+2.3) | 0.744 |
| e | 18.85 | yes | 0.759 |
| o | 19.81 | yes | 0.787 |

  A1's "over-regularity" (HNR 45.7–52.4, ap_4k_8k ≈ 0.30) was measured on audition wavs with **stale provenance** (2026-10-03, pre-d53fe2b aspiration F0-regime map) — a discrepancy the seam gate's registered stale-manifest observation anticipated. On the **current frozen path** the sustained-vowel source is already within/near the natural acoustic bands. The arm-B configuration, fitted against the A1 defect picture, **overshoots** irregularity (HNR 8.36–9.42 dB, below the natural band) while leaving ap_4k_8k at 0.769–0.773 (marginally above band).

## 4. Consequences / decision items for the principal (DR §12.5)

1. **Arm B stays halted** under the §11.4 STOP. Resumption requires a registered decision on:
   - (a) the formant gate instrument at 385 Hz — the audio-side LPC d_id is demonstrably source-shape-sensitive (D2); the certified waveguide solver showed zero drift (D1) and is the physically authoritative instrument;
   - (b) whether arm B is still warranted at all given D3 — the motivating defect (over-regularity) is absent on the fresh baseline.
2. **A1 evidence caveat:** the `current_dss` group of `a1_acoustic_baseline_out.json` inherits stale provenance (registered); natural/WORLD groups are unaffected. A1's "arm B first" prioritization is superseded by D3 pending re-measurement.
3. Remaining measured deficits on the fresh baseline: spectral tilt / envelope distance (arm C territory) and the u-vowel HNR 2.3 dB above band.
4. DR-1 was exercised exactly as registered: source-module-only scope, bit-exact default path proven (G1), pre-registered STOP honored on the first violation, no thresholds touched, no geometry/identity change (G1 hashes + D1 solver identity).

## 5. Files

| File | Role |
|:--|:--|
| `analyze_a2_lf_estimation.py` → `lf_estimation_out.json` | three-step estimation evidence (confidence flags, fits, held-out) |
| `singer_source_configuration.json` | the fitted Layer 1/2/3 singer source configuration |
| `differentiable/singer_source.py` | config-gated singer source module (never on the default path) |
| `kl_renderer.py` | additive `source_config` seam (constant-F0 branch only) |
| `verify_a2_arm_b_gate.py` → `arm_b_render_gate_out.json` | G1/G2/G3 seam gates + per-stimulus G4/G5 blocks; pass_all = false via G4 STOP |
| `render_a2_arm_b.py` → `a2_arm_b_acoustic_out.json` | aspiration calibration sweep + paired renders + metric battery (+ `sf_audit_a2/` wavs, local per git policy) |
| `analyze_a2_arm_b_stop_diagnostics.py` → `a2_arm_b_stop_diagnostics_out.json` | D1/D2/D3 post-halt attribution |
| Study DR §11/§12 | pre-registered protocol + executed results |

Runtime: estimation ≈ 3 min CPU; seam gate ≈ 1 min; render+calibration+measurement ≈ 4 min; diagnostics ≈ 2 min (all CPU, `python -X utf8`).
