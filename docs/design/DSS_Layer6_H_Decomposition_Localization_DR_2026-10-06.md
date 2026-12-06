# DR — Layer-6 Structured H(f) Decomposition Localization Study (Option a)

- **Date:** 2026-10-06
- **Status:** PRE-REGISTERED (this document is frozen at registration; execution evidence lands in `analyze_h_decomposition_localization_out.json`)
- **Repo head at registration:** 430e43c
- **Supersedes:** no prior dimension-localization instrument. Builds on: commit 381cc3c (one-directional vowel-chain shift), 87c2095 (key-integrity audit, ad-hoc instruments inconclusive), 430e43c (polyu reference instrument-validated but vowel-space-inapplicable).
- **Renderer status:** FROZEN. This study localizes a dimension; it authorizes NO renderer change. Any future targeted edit requires its own freeze-exception ruling on the localized dimension.

---

## 1. Ruling being executed (verbatim intent)

For each confusion pair of the post-remediation Layer-6 ABX (seed 20261022), decompose the rendered H(f) against the two natural anchors of the pair along four registered dimensions — peak position (known exact), bandwidth BW, spectral tilt, inter-peak valley depth — and identify which dimension carries the perceptual shift. Machine localization precedes any renderer-dimension work (option c).

## 2. Why this instrument differs from the two failed ad-hoc ones

| Prior instrument | Failure mode |
|:--|:--|
| LPC vs canonical targets (87c2095) | wrong reference frame — real singers deviate from canonical picks (3/20 self-classification) |
| 40-band LTS cosine to anchors (87c2095) | global shape metric dominated by timbre/F0; answers a different question than the listener's task |

This study does not classify into an external vowel space and does not use a global shape distance. It measures, **within each trial's own pair**, where X sits on each of four *scalar* dimensions relative to the two anchors the listener actually heard. The listener's task — "which of these two references does X belong to" — is exactly a per-pair relative judgment; ρ (below) is its per-dimension analogue. Registered Track-A limitation (LPC all-pole harmonic bias at low F0) is dodged by construction: no all-pole fit is used for any measurement.

## 3. Stimulus set (fixed)

- Layer-6 ABX package seed 20261022, all 56 trials, wavs `rq_gt_pair/layer6_abx/stim_*.wav`, keys `rq_gt_pair/layer6_abx_keys/g1c_layer6_abx_keys.json`.
- Hypothesis-bearing groups: `dss_abx_*` (30 trials), `nat_abx` (10, instrument validity control). `degraded_abx` (10) measured as construction sanity only. `catch` (6) excluded.
- Listener record: `g1c_layer6_abx_answers_3.json` (listener 001, attested ts) used ONLY for the secondary correlational analysis (§7 H4).

## 4. Envelope estimator (single pipeline, all stimuli)

1. Load wav; resample to 16 kHz by linear interpolation if needed (same convention as `identity_factory/bwq_measure.py`).
2. Analysis segment: **central 50%** of the waveform (polyu pipeline nucleus-mid-50 convention), applied uniformly to anchors, natural X, DSS X, degraded X.
3. Frames: 32 ms Hann, hop 8 ms. Per frame, rFFT magnitude at NFFT = 4096 (3.9 Hz bins) → dB (20·log10).
4. Frame-average in dB → mean log-magnitude L(f).
5. **Envelope (operative after Amendment 2):** E_up = moving maximum of the mean dB spectrum L over window W = odd(round(0.6·f0/df)) bins, then Gaussian smoothing with σ = W/2 bins (df = sr/NFFT = 3.9 Hz); f0 is the stimulus's own F0 from keys provenance (anchors: `f0_manifest_hz`; DSS X: `render_f0_hz`; natural X: `f0_target_hz`). Envelope resolution ≈ 1.2·f0 is recorded per stimulus. No all-pole model anywhere. (Registration history: step 5 as originally registered was a cepstral lifter with Q = clamp(round(0.8·sr/(2·f0)), 10, 60); see Amendments 1–2 below for the two recorded falsifications and the replacement rationale.)
   - **Amendment 1 (2026-10-06, estimator recalibration, recorded per repo discipline):** the as-registered formula Q = 0.8·sr/(2·f0) was mis-scaled by 2× — envelope resolution sr/(2Q) came out ≈ 533 Hz at anchor F0 415 Hz, merging the /a/ F1–F2 pair (≈840/1490 Hz) into one hump and failing the H0 validity gate on ALL dimensions (D1 1/10, D2 1/2, D3 5/10, D4 0/10) at first execution. The gate caught the mis-scale as designed. Recalibrated to Q = 0.8·sr/f0 (resolution ≈ 258 Hz at 415 Hz, ≈ 129 Hz at 205 Hz, 100 Hz floor at clamp) — **itself superseded by Amendment 2; retained as registered history.** **All decision thresholds (H0–H4) unchanged; no stimulus, window, band, or feature definition changed.** First-execution failed-run evidence is superseded, not deleted (out.json regenerated; the failure is recorded here).
   - **Amendment 2 (2026-10-06, estimator replacement after a second falsification):** the recalibrated cepstral lifter STILL failed H0 (D1 1/10 on nat controls). Diagnosis: the mean dB spectrum of these sung stimuli has a comb 25–35 dB deep (window resolves harmonics at every anchor F0 205–415 Hz); a low-quefrency lifter convolves the spectrum with a ≈f0-wide kernel, so the reconstructed envelope sits near the between-harmonic leakage floor and formant contrast collapses (measured: /a/ envelope range only ~9 dB across 250–2200 Hz, no resolvable F2 hump). Cepstral smoothing is therefore structurally wrong for deep-comb material regardless of Q. **Replaced step 5 with a morphological upper envelope:** E_up = moving maximum of L over window W = odd(round(0.6·f0/df)) bins, then Gaussian smoothing σ = W/2 bins (df = sr/NFFT = 3.9 Hz). Rationale: the information-bearing surface of a deep-comb spectrum is the harmonic-peak surface; sampling its local maxima is unbiased by construction, at the cost of harmonic-scale resolution (recorded per stimulus as ≈1.2·f0). No all-pole model is used anywhere — the Track-A LPC bias objection to the 87c2095/430e43c audits therefore does not apply to this estimator. F1 sanity: /a/ anchor stim_01 → 844 Hz vs corpus-manifest 839.8 Hz (RQD instrument). All decision thresholds (H0–H4), windows, bands, and feature definitions unchanged from the registration.
6. Envelope resolution sr/(2Q) is recorded per stimulus. Features whose expected scale sits at/below resolution are flagged low-confidence per stimulus (§6), not silently dropped.

## 5. Registered dimensions and features

From E(f), f ∈ [180, 3600] Hz:

- **D1 peak positions (control dimension, expected exact for DSS X):**
  - F1 = argmax E over [250, 900]; F2 = argmax over [max(900, F1+150), 2300]; F3 = argmax over [max(2000, F2+200), 3400]. Argmax at a band edge is flagged `edge`.
- **D2 bandwidth:** BW_k = full width of E at (peak − 6 dB) around F_k (primary); −3 dB width recorded as secondary; Q_k = F_k / BW_k recorded. If the −6 dB crossing is not found inside the band, feature = None (recorded, not imputed).
- **D3 spectral tilt:** least-squares slope of E vs log2(f) over f ∈ [300, 3000], restricted to grid points with E ≥ maxE − 45 dB (noise-floor guard); reported in dB/octave.
- **D4 valley depth:** V12 = min E over (F1+50, F2−50) minus min(E(F1), E(F2)) (≤ 0 dB, relative to the lower adjacent peak); V23 likewise over (F2+80, F3−80).

Per-trial relative position per scalar feature: **ρ = |x − a| / (|x − a| + |x − b|)**, where a, b are the two anchors of the trial and x is X. ρ < 0.5 ⇒ X closer to anchor A. For hypothesis tests, features are re-referenced to true-vs-foil: **ρ_vw = |x − a_v| / (|x − a_v| + |x − a_w|)** where a_v is the anchor whose vowel equals X's true source vowel and a_w the foil anchor (from `true_source_vowel` + provenance vowels). ρ_vw → 0 means X hugs its true anchor; → 1 means X sits on the foil.

## 6. Instrument-validity gate (H0) — registered before analysis

For `nat_abx` trials (natural X recorded from one of the pair vowels), the instrument must place X near its true anchor: **ρ_vw ≤ 0.30 on ≥ 8/10 trials, per dimension (D1/D2/D3/D4)**. Dimensions failing H0 are declared invalid and excluded from H1–H3 conclusions (NO_VERDICT at dimension granularity). Feature-level confidence flags (envelope resolution vs feature scale; band-edge argmax; missing −6 dB crossing) are reported per stimulus alongside, and any H2/H3 declaration on a low-confidence cell must carry the flag.

## 7. Hypotheses and decision rules

- **H1 (between-space, from 87c2095):** DSS canonical X has ρ_vw ∈ [0.40, 0.60] on every valid dimension, per pair pooled across pitch conditions. Supports "spectra sit between the anchors" as the null posture for attribution degeneracy.
- **H2 (carrier localization):** the listener's confusion directions are P1 DSS-e→a, P2 DSS-i→e, P3/P4 DSS-o→u (381cc3c). A dimension D is declared a **carrier candidate** for a confusion direction iff, on the valid features:
  1. pooled mean ρ_vw(D) ≥ 0.65 (X sits toward the foil anchor), AND
  2. same direction in ≥ 2/3 of constituent trials, AND
  3. the reverse-direction X of the same pair (e.g. DSS-a in P1) does NOT show the same foil-ward ρ (mean ρ_vw ≤ 0.50 — the listener's shift is one-directional and the machine finding must mirror that asymmetry), AND
  4. D passed H0 on nat controls.
  - **Verdicts:** `LOCALIZED_DIMENSION (D, pair, direction)` if ≥1 candidate; `BETWEEN_SPACE_CONFIRMED` if H1 holds and no candidate meets all four clauses; `INCONCLUSIVE` otherwise. Clauses are applied literally; no cherry-picking of sub-threshold patterns.
- **H3 (degraded sanity):** degraded X is a 50% geometry interpolation — its D1 ρ_vw must land in [0.35, 0.65]. Failure means the estimator does not even reproduce a known construction; everything above is then re-checked before any conclusion stands.
- **H4 (listener link, secondary, correlational, single listener):** per-trial listener correctness (answers_3 vs `answer_key`) vs trial-level ρ_vw on each dimension, DSS cells only. Reported descriptively (mean ρ for correct vs incorrect trials); no inferential claim, no threshold.

## 8. What this study does NOT do

- No renderer change, no threshold change, no re-render (stimuli byte-frozen at seed 20261022).
- No claim about absolute vowel space (polyu/Cantonese reference remains retired for this question).
- No listening claim: N≥5 (option b) remains the formal perceptual confirmation track, parallel and independent.
- No promotion of any measured dimension into a geometry constraint — that is a separate decision (EP-03 diagnostic lineage applies).

## 9. Deliverables

- Script: `DSS_project/analyze_h_decomposition_localization.py`
- Evidence: `DSS_project/analyze_h_decomposition_localization_out.json` (committed with the code)
- README decision-log entry + artifact-index row on completion.
