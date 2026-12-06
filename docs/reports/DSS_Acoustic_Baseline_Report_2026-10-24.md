# DSS Acoustic Baseline Report — Source-Filter Rendering Quality Audit (A0 + A1)

- **Date:** 2026-10-24
- **Study DR (pre-registration):** `docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md`
- **Governing proposal:** `docs/architecture/DSS_Rendering_Quality_Audit_Technical_Proposal_20261024.md` (Phase A, A0/A1; §1.3 HNR caution honored throughout)
- **Repo head:** 2524769 · **Renderer: FROZEN** (read-only audit + measurement only; no renderer change, no thresholds)
- **Evidence:** `DSS_project/a0_implementation_audit_out.json` (A0), `DSS_project/a1_acoustic_baseline_out.json` (A1; script `DSS_project/analyze_a1_acoustic_baseline.py`), stimulus wavs `DSS_project/sf_audit_a1/` (local, git policy)
- **A1 runtime:** ≈3 min CPU (19 stimuli, all metrics)

---

## 1. Scope and groups

First-round diagnostic sample: sustained/nucleus vowels **a i u e o**, 3 groups × 5 vowel classes, every stimulus RMS-matched to 0.10 with F0 recorded per stimulus:

| Group | Material | n |
|:--|:--|:--|
| **natural** | User reference clip `1988-2-04_000.wav` (TextGrid phones tier, IPA labels a/ɐ, i:, ɛ:) + registered OpenSinger bench real clips (`real_singing_bench/clips/rs_*_real.wav`, u/o) | 7 |
| **current_dss** | Existing standard-path renders `audition_runtime/final_{v}_f0385.wav` (450 ms vowel holds, 385 Hz register, frozen renderer reused — no re-render) | 5 |
| **world (E)** | WORLD (harvest F0 + D4C aperiodicity + CheapTrick envelope) analyze+resynthesize of the SAME natural spans — diagnostic reference isolating what a mature parametric vocoder preserves | 7 |

**Registered deviations from the original A1 design (all in the evidence JSON):**
1. The acesinger/1984 corpus nucleus spans behind `jui_identity_measurements_raw.json` carry **formants only**; the clip audio is absent from this environment (verified in the FE-W1R-01 DR §3). Fallback materials used: user reference clip (a/i/e) + rs bench real clips (u/o), with the extraction rules registered in code BEFORE measurement (interior margins, dur floors, F0-stability bands).
2. Natural span counts are **1–2 per vowel** (a:1, i:2, u:2, e:1, o:1), below the 3-per-vowel target — small-sample, descriptive only.
3. Diphthong spans (ɐi/ei/ou/ɐu/œ:) and 'AP' (aspiration) excluded; one vibrato run (o) and one high-F0 u run accepted under the registered vibrato rule (IQR ≤ 90 Hz).
4. Natural F0 spans 235–394 Hz vs DSS fixed 385 Hz — cross-register comparison by necessity; F0 recorded per stimulus so pitch-dependent artifacts are not silently attributed to timbre.
5. Praat CPPS not callable in this parselmouth build → numpy CPPS-lite (instrument recorded in the evidence).
6. Formant instruments at high F0 are harmonic-locked (pre-declared limitation, FE-W1R-01 Amendment A1): DSS F2 picks sit near 385 Hz harmonics; formant deltas are recorded but **not attributed** this round. The rs clips are also a different singer/tract than the 1984 corpus — vowel-class formant comparison is confounded by speaker.

## 2. A0 implementation audit — traceability verdict

**PASS: every key configuration traced to file:line; nothing untraceable.** Chain: `PhonemePrimitive → ExecutablePhoneme/build_cv_trajectory → PhonemeTrajectory (5–10 ms frames) → KLRenderer → TractWaveguide.forward_varying (lattice ≈ 86.49 kHz, 44 segments, coefficients refreshed every 64 samples) → linear resample → 44.1 kHz AudioBuffer`. Full trace in `a0_implementation_audit_out.json`. Anomalies flagged (all traceable, none untraceable):

- **Loss family incomplete:** no viscous or thermal losses; only uniform wall absorption `exp(-α·dx)`. Production `loss_alpha=0.15` vs the module-documented Q-calibration value 0.5 (config divergence, both frozen).
- **Nasal coupling dead on the production path** (`forward_varying` has no nasal/velum support; the 3-way junction exists only in the unused `forward`).
- **Radiation is a bare scalar** `(1+r_lip)=0.05` — no radiation differentiator characteristic.
- **Resampling not band-limited** (linear interpolation at both 16 k→86.5 k and 86.5 k→44.1 k interfaces).
- **Variable-F0 (glide) path bypasses LF entirely** — Rosenberg-like pulse, aspiration map not applied.
- **LF controls frozen at defaults** (tension .5 / airflow .4 / omega .5 / larynx_r .5 / attack .3) for all registers and vowels; the only F0-dependent source quantity is the aspiration noise bias (map −4.4 @120 Hz → −2.3 @350 Hz, clamped).
- Glottal coupling constant (Rg ≈ +1, fixed a_glottis 8e-6 production vs 5e-6 module default).

## 3. A1 metric table (group means per vowel class; full per-stimulus rows in the evidence JSON)

**Source family**

| metric | natural (n=7) | current_dss (n=5) | world (n=7) | reading |
|:--|:--|:--|:--|:--|
| HNR dB (per vowel a/i/u/e/o) | 10.7 / 15.8 / 24.4 / 17.1 / 24.2 | **52.4 / 45.7 / 46.0 / 48.0 / 52.1** | 11.7 / 16.6 / 24.8 / 17.2 / 26.1 | DSS **+22 to +42 dB more periodic than natural** (see §4 caution) |
| CPP dB | 0.96 / 1.24 / 1.18 / 0.81 / 0.82 | 1.73 / 1.88 / 1.73 / 1.95 / 1.78 | 0.81 / 1.16 / 1.79 / 0.69 / 1.45 | same direction: DSS over-regular |
| jitter local % | 0.30 / 0.09 / 0.03 / 0.20 / 0.03 | **0.000–0.002** | 0.23 / 0.11 / 0.04 / 0.15 / 0.03 | DSS has essentially zero cycle perturbation |
| shimmer local | 0.07 / 0.10 / 0.02 / 0.08 / 0.02 | **0.001** | 0.09 / 0.07 / 0.02 / 0.08 / 0.02 | same |
| F0 pyin Hz | 236–394 (varies) | 385.4 all | ≈ natural | register mismatch recorded, not hidden |

**Tract family**

| metric | natural | current_dss | world | reading |
|:--|:--|:--|:--|:--|
| spectral tilt dB/kHz (LTS 500–4k) | −6.0 (a) / +0.1 (i) / −4.2 (u) / −4.0 (e) / −1.7 (o) | **−7.8 / −6.7 / −6.6 / −7.2 / −7.4** | ≈ natural (±1) | DSS uniformly steep (~−7) regardless of vowel; natural varies widely incl. positive (bright i token) |
| smoothed-envelope distance vs natural mean, dB (200–5k) | — | **10.3 / 13.2 / 7.5 / 13.2 / 11.1** (a/i/u/e/o) | **3.1 / 2.0 / 2.0 / 3.3 / 1.5** | DSS envelope deviates 4–6× more than the WORLD vocoder's on the SAME material |
| F1/F2/BW | (cross-speaker, harmonic-locked instrument — see caveat) | recorded | ≈ natural | **not attributable this round** |

**Noise family (WORLD D4C band aperiodicity, 0–1)**

| band | natural | current_dss | world |
|:--|:--|:--|:--|
| 0–1 kHz | 0.003–0.22 | 0.003 | ≈ natural |
| 2–4 kHz | 0.26–0.52 | **0.168–0.175** | ≈ natural |
| 4–8 kHz | **0.55–0.76** | **0.30** | ≈ natural |

## 4. Defect localization reading (multi-factor; no single-metric root-cause claims)

The §1.3 caution is honored: these are descriptive instrument readings on a 19-stimulus sample, with the F0/register mismatch and the formant-instrument caveat attached. Within those limits:

1. **The sustained-vowel render is too REGULAR, not too noisy.** HNR +22…+42 dB above natural, jitter/shimmer ≈ 0, CPP elevated: the fixed-LF source at a fixed F0 produces machine-periodic excitation with no cycle-to-cycle variation, no vibrato, no micro-perturbation. Natural singing at comparable registers carries substantial cycle variation (jitter 0.03–0.30 %). Cross-check passes: the WORLD reference (same spans, mature noise model) reproduces natural HNR/jitter/shimmer within ≈1 dB / small factors — the measurement pipeline is sound, and the DSS deltas are a property of the signal, not an artifact of one instrument.
2. **Direction note vs prior evidence:** the E2-1 token audit (2026-10-13) measured HNR 13–16 dB LOWER on DSS /da/-/di/ consonant tokens (16 kHz E-line, event/burst path). This vowel-hold measurement shows the opposite direction. Both are registered history; they are different stimulus classes — the event/burst path injects broadband noise, while the sustained vowel source is over-periodic. This contrast is itself the strongest argument for keeping the §1.3 multi-factor discipline (and for treating source vs event as separate defect classes in Phase B).
3. **Tract/envelope family shows a real, instrument-robust deficit.** Smoothed-envelope distance to the natural mean is 7.5–13.2 dB for DSS vs 1.5–3.3 dB for WORLD resynthesis of the same spans — the envelope/tilt difference is genuine. DSS spectral tilt is uniformly ~−7 dB/kHz across all five vowels while natural varies −6…+3; the DSS spectrum rolls off early and vowel-independently. A0 candidate mechanisms (hypotheses, not conclusions): scalar lip radiation with no differentiator characteristic, absence of viscous/thermal loss shaping, uniform wall-loss at the production α=0.15, 4 kHz-lowpassed aspiration noise contributing little HF energy (consistent with the 4–8 kHz aperiodicity deficit: natural 0.55–0.76 vs DSS 0.30).
4. **Noise floor level is NOT the dominant vowel defect.** DSS band aperiodicity is LOW relative to natural at HF, not high. For sustained vowels, "reduce the noise" would move the wrong way; "shape and modulate the source (cycle variation, vibrato, HF-appropriate aspiration)" is the measured direction.
5. **Formant positions/bandwidths: unresolved.** The 385 Hz register makes LPC picks harmonic-locked and the natural material is cross-speaker; F2 deltas are recorded but carry no attribution weight this round. The certified waveguide-solver remains the identity instrument of record; this audit makes no identity claim.

## 5. What Phase B arms should target first (per the data; DR-1 evidence required before ANY renderer modification)

| Priority | Arm | Measured target | A0 mechanism candidates |
|:--|:--|:--|:--|
| 1 | **B — source** | over-regularity: HNR/jitter/shimmer/CPP deltas; add singer-fitted LF + corpus-constrained cycle variation/vibrato + HF-appropriate aspiration (three-step estimation, Study DR §7, confidence flags mandatory) | fixed LF controls (kl_renderer.py:79-84); aspiration EMA cutoff 4 kHz (diff_glottal.py:27) |
| 2 | **C — tract detail** | envelope distance 7.5–13.2 dB + uniform steep tilt | radiation scalar (waveguide.py:306), missing viscous/thermal loss, loss_alpha divergence, band-limited-resampling absence |
| — | formants/BW | deferred — instrument + speaker confounds; re-visit with matched-register material (e.g. paired natural cuts if corpus audio becomes available) | — |

No A2 (minimal intervention) work is scheduled by this report; it requires the DR-1 evidence package per the Study DR.

## 6. Files

| File | Role |
|:--|:--|
| `D:\Docs\SS\docs\design\DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md` | Study DR (pre-registration; scope/groups/metrics/stages/gates) |
| `D:\Docs\SS\DSS_project\a0_implementation_audit_out.json` | A0 evidence — every render-path configuration traced to file:line |
| `D:\Docs\SS\DSS_project\analyze_a1_acoustic_baseline.py` | A1 measurement script (registered extraction + instrument rules) |
| `D:\Docs\SS\DSS_project\a1_acoustic_baseline_out.json` | A1 evidence — 19 stimuli × all metrics, group summaries, deltas, envelope distances |
| `D:\Docs\SS\DSS_project\sf_audit_a1\*.wav` | stimulus wavs (local per git size policy) |
| this report | Deliverable 1 |

## 7. Honest limitations

Small n (1–2 natural spans per vowel); cross-register (natural 235–394 Hz vs DSS 385 Hz) and cross-speaker (rs clips) comparisons; formant instrument harmonic-locked at high F0; CPP implemented in numpy not Praat; WORLD group inherits WORLD's own synthesis limitations (do not presuppose superiority — Proposal §1.4); all findings descriptive, no acceptance thresholds set or implied; renderer untouched throughout.
