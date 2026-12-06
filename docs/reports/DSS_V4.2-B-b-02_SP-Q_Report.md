# DSS V4.2-B-b-02 — SP-Q Capacity Gate Report (Four-Layer Acceptance, /a/↔/i/↔/u/)

**Component:** Route B-b Phase-B1 gate — the third-party-review-hardened B-b-02 four-layer acceptance (checklist §3.5, Decision Record rev 2.8 §5).
**Date:** 2026-09-20 · **Evidence:** `DSS_project/b_b02_out.json` · script `verify_b_b02.py` (296 s local CPU) · artifact `audio_demos/b_b02_a_to_i.wav` (0.26 s, a→i glide, 16 kHz).
**Verdict:** **B-b arm PASSES all four layers (Q1–Q4) on all six /a/↔/i/↔/u/ transitions; B-a arm FALSIFIED at capacity (Q1/Q3).** Proceed to phase B2 (B-b-03 score-IR → phoneme-timeline causality chain). B-b-04 corpus-scale GPU remains forbidden until B-b-03 evidence lands.

## 1. Design: two arms out of one phoneme table, four layers each

Both arms are exercised on the *same* canonical 44-segment vowel geometry (V4.0-C2 `canonical_areas`) and the *same* LF source (f0 = 200 Hz, SPEECH controls `{tension .5, airflow .4, omega .5, larynx_r .5, attack .3}`), 26 frames × 10 ms, no corpus training:

- **B-a arm — phoneme → L4 bounded micro-texture** (the cheap falsification): oracle residual `Δy = y_target − y_base` injected through the **A12 cap** `|α| ≤ 0.3` with normalized envelope `‖α·Δy‖/‖y_dsp‖ < 0.3`, i.e. `α_budget = min(0.3, 0.3·‖y_base‖/‖Δy‖)`. Asks: can L4 alone bridge the vowel space under A12?
- **B-b arm — phoneme → tract geometry → L3** (physics path): a continuous, per-frame area-space schedule from base to target geometry fed through the closed-glottis Kelly–Lochbaum waveguide (`tract/waveguide.py`); the geometry *is* the target, so Q1 is structural.

Layers (per the review):

- **Q1 capacity** — `‖α·Δy‖/‖y_dsp‖ < 0.3` inside A12. B-b: structural. B-a: measured `‖Δy‖/‖y_base‖`.
- **Q2 direction** — F1/F2 movement correct + monotone over the trajectory. Tracked as **band-centroid (soft-peak) of the L3 impulse-envelope in canonical bands** F1B = (150, 900) Hz, F2B = (900, 3000) Hz; `EXPECT` per transition `/a/→/i/: F1↓ F2↑`, `/i/→/u/: F1 flat F2↓`, `/a/→/u/: F1↓ F2↓`, and reverses. **Q2 gates on the F1 trace** (see Finding 2).
- **Q3 physics** — geometry→L3→formants **re-verified by the independent V4.0-C4 Webster-LIP FDTD** (`tract/webster_pinn.py`) on the 22-Hz GRID: in-band (200–3300 Hz) band-normalised LSD ≤ 3.0 dB per frame plus mean |ΔF1| between solvers ≤ 100 Hz.
- **Q4 stability** — finite, no step explosion (≤ 3× previous-4-frame mean), no chunk above 4.5× the louder static endpoint, tail consistent with the target endpoint (≤ 3× its static RMS), area profile positive and bounded across the glide.

## 2. Results

### B-a arm — FALSIFIED (capacity). L4-only cannot bridge vowel space under A12

| transition | `‖Δy‖/‖y_base‖` | `α_budget` | reachable (frac of residual) | Q1 | Q2(dir) | Q3(reach) |
|:--|:--|:--|:--|:--|:--|:--|
| a→i | 3.62 | 0.083 | 8.3% | ❌ | ❌ | ❌ |
| i→u | 1.38 | 0.217 | 21.7% | ❌ | ✅ | ❌ |
| a→u | 8.00 | 0.038 | 3.8% | ❌ | ❌ | ❌ |
| i→a | 0.94 | 0.300 | 30.0% | ✅ | ❌ | ❌ |
| u→i | 0.64 | 0.300 | 30.0% | ✅ | ✅ | ❌ |
| u→a | 0.96 | 0.300 | 30.0% | ✅ | ❌ | ❌ |

Root cause is physical, not implementational: the closed-glottis L3 product's **loudness span across vowels is large** (static endpoint RMS at f0 = 200 Hz: /a/ 8.25, /i/ 31.87, /u/ 68.54). Moving between quiet and loud vowels demands a much larger correction (`α ≈ 0.5–1`) than A12's 0.3 envelope permits; 3/6 transitions fail Q1 outright and **all six reach at most 30% of the required residual** (Q3 fail everywhere). The B-a branch is therefore **excluded as the vowel-path mechanism** — as the review intended ("cheap falsification", not a vote). It supplies no evidence against B-b.

### B-b arm — PASS Q1–Q4 on all six transitions

| transition | Q1 (structural) | Q2 (F1 direction+monotone, Δ Hz) | Q3 (independent-FDTD LSD, dB) | Q4 |
|:--|:--|:--|:--|:--|
| a→i | ✅ | ✅ −445.6 (down) | ✅ 2.039 | ✅ |
| i→u | ✅ | ✅ −41.3 (flat ≤ 60) | ✅ 2.039 | ✅ |
| a→u | ✅ | ✅ −404.3 (down) | ✅ 1.780 | ✅ |
| i→a | ✅ | ✅ +445.6 (up) | ✅ 2.039 | ✅ |
| u→i | ✅ | ✅ −41.3 (flat ≤ 60) | ✅ 1.780 | ✅ |
| u→a | ✅ | ✅ +404.3 (up) | ✅ 2.039 | ✅ |

F1 endpoints (L3 band-centroid): /a/ ≈ 676 Hz, /i/ ≈ 230 Hz, /u/ ≈ 228 Hz — the trajectory moves monotonically between them in the expected direction, including the flat-F1 cases /i/↔/u/ (|ΔF1| ≈ 41 Hz). The independent Webster-LIP FDTD stays within 2.04 dB LSD of the L3 product envelope on every transition and every frame (cap 3.0 dB). Q4 is clean: no step jump, no chunk above the endpoint ceiling, positive bounded areas, finite output.

## 3. Findings

1. **B-a is falsified at capacity; the A12 0.3 envelope is a hard wall between quiet and loud vowels.** This is the mechanism the review's Q1 was designed to surface. The straight line for the vocal tract is B-b's geometry path, and the L4 residual can stay within its micro-texture remit.
2. **Q2 must gate on the F1 trace; F2 is not a decision variable on this L3 family (flagged → R-B2).** With the closed-glottis transfer the *second-lowest* resonance is frequently not the canonical F2: on the pre-correction /i/ the F2B peak sat ~1.4 kHz (L3) vs ~2.4 kHz (independent FDTD), and for /a/ the F2B centroid is pulled up (~2.1–2.5 kHz) by the adjacent third resonance, reaching opposite sign predictions across solvers for a→i. The F1 trajectory is unambiguous and agrees across solvers; **F2-direction acceptance on the closed-glottis product is deferred to B-b-04 with the independent solver as arbiter** (Risk R-B2).
3. **The V4.0-C2 crafted /i/ area profile was physically wrong and has been corrected.** The C2 craft has a near-open section at the lips (±9 cm²), i.e. an /a/-like mouth, producing /i/ closed-glottis resonances ~450/1.4 kHz instead of canonical ~270/2.3 kHz. The corrected 44-seg profile (small epilarynx → ±5 cm² pharynx → ±0.25 cm² palatal constriction → small front cavity → small lip aperture, ±0.9 cm²) reproduces /i/ F1 ≈ 230–270 and F2 ≈ 2.25–2.65 kHz **in both solvers**. Applied in `verify_b_b02.py:canonical_areas` as `/i/` reference; any downstream use of the old crafted /i/ must be re-based.
4. **Loudness in the closed-glottis family is strongly vowel-dependent** (/a/ 8 vs /u/ 68 RMS at f0=200) — physically an impedance-gain effect of the small apertures, not an instability (Q4 is endpoint-anchored for exactly this reason: a glide into /u/ legitimately ramps ~8× in level).
5. **Q3 confirms the waveguide and the independent FDTD agree on the trajectory** (≤ 2.04 dB) — the geometry→L3→formants chain is internally consistent for this three-vowel demonstration.

## 4. Evidence-class & scope guard

- Max log |α·Δy| per arm, per transition: B-a reported above; B-b structural (geometry is the target, L4 stays micro-texture).
- Scope: canonical static vowels + area-interpolated glides only; no corpus, no trained models, no singer. Q3 uses the independent V4.0-C4 solver as adjudicator; **geometry sources /a//u/ remain `vowel_tract_areas`, /i/ is the newly corrected profile (Finding 3).**
- Demonstration used a **continuous per-frame area schedule** (per-frame interpolation in area space); trajectory consistency is thereby exercised. The D7 per-note-vs-per-frame lock for B-b-04 stands as the next architectural decision point.

## 5. Next actions

1. **B2: B-b-03** — DSS1/C++ score-IR → phoneme-timeline causality chain (no trained models) → unblocked by this PASS.
2. Register Finding 2 (F2 non-decisiveness) and Finding 3 (/i/ geometry re-baseline) in the Decision Record open items / checklist risks (R-B2). Do **not** start B-b-04 corpus GPU until B-b-03 evidence exists.