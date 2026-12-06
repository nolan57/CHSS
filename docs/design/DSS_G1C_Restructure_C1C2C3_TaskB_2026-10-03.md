# DSS G1-C Restructure — C1/C2/C3 + Matched Task B (2026-10-03)

**Status:** ADOPTED (experimental-design correction)  
**Trigger:** `g1c_v2_answers_2` which_real@385 = 1/5 is **not** a pure realism measure.  
**Rule:** response scores are facts; **validity** gates inference. Do not rewrite historical score JSON.

---

## 1. Finding (confound)

The unmatched which_real task asked “which is the real recording?” on pairs that also differed in **F0, duration, and intensity**.

Measured (`g1c_match_confounds_out.json`, real vs render):

| Confound | Count |
|:--|:--|
| duration mismatch | **10 / 10** (real 0.30–0.47 s vs render 0.80 s) |
| F0 mismatch | **7 / 10** |
| intensity (RMS) mismatch | **10 / 10** |

Therefore which_real under these stimuli measures:

> real/render discrimination under uncontrolled F0–duration–intensity mismatch

**not**

> timbre realism / naturalness discrimination.

`which_real @385 = 1/5` is recorded as a **fact**. It is **INVALID_CONFOUNDED** for realism inference. It is **neither FAIL nor PASS** on the realism axis.

---

## 2. Three-layer G1-C

```text
G1-C
├── C1 Identity
│      “Is it the correct phoneme?”
│      → phoneme identity of the render
│
├── C2 Same-vowel / consistency
│      “Are both items the same phoneme?”
│      → identity alignment render ↔ real
│
└── C3 Realism discrimination  (MATCHED)
       F0 / duration / intensity matched
       “Which one is the real recording?”
       → ONLY this layer is the production realism gate
```

**Orthogonality rule:** C1/C2 may PASS while C3 is unresolved. C1/C2 PASS must not be reported as realism PASS. Low unmatched which_real must not be reported as realism FAIL.

---

## 3. Validity schema (additive; scores unchanged)

```json
{
  "metric": "which_real",
  "f0_hz": 385,
  "score": 1,
  "n": 5,
  "valid_for_realism_inference": false,
  "validity": "INVALID_CONFOUNDED",
  "confounds": ["f0_mismatch", "duration_mismatch", "intensity_mismatch"],
  "interpretation": "identity correct, real/render discrimination not isolatable"
}
```

`which_real_validity ∈ {VALID, INVALID_CONFOUNDED, VALID_WITH_CAVEAT}`.

---

## 4. Production bar (revised wording, same numeric thresholds)

```text
production_ready(regime) ⇔
    C1 identity ≥ 0.8
AND valid_real_render_discrimination ≥ 0.8     # C3 matched only
```

Unmatched which_real **cannot** enter the second metric.

Current state:

| Regime | C1 identity | C3 matched realism | Production |
|:--|:--|:--|:--|
| 385 | **PASS 6/6** | **NOT_YET_MEASURED** | **NOT_YET_DETERMINED** |
| 120 | 4/6 (0.667) | **NOT_YET_MEASURED** | **NOT_YET_DETERMINED** |

---

## 5. Task B redesign (matched C3)

Do **not** present raw Real /a/ vs Render /a/ and ask which is real.

### Condition 1 — Identity matching (minimum)

| | Real | Render |
|:--|:--|:--|
| phoneme | /a/ | /a/ |
| F0 | 385 Hz | 385 Hz |
| duration | 400 ms | 400 ms |

Only then: “Which one is the real recording?”

### Condition 2 — F0/duration/intensity neutralization (preferred)

Normalize both sides to the same:

- F0 (or F0 contour)
- duration
- intensity (RMS / LUFS)

so residual cues concentrate in:

- spectral envelope / formants / bandwidth
- source characteristics (LF, aspiration, microtexture)
- temporal fine structure

Under C3-matched conditions, which_real approaches:

> whether render and real are already perceptually confusable in timbre/naturalness.

### Stimulus build requirements

1. Measure real token F0 / duration / RMS (`measure_g1c_match.py` family).
2. Re-render at **matched** F0 and duration (ExecutionContext), or time/pitch-align the real token to the render grid (document transform).
3. Intensity-match both (target RMS within 0.5 dB).
4. Re-run confound measurement → require `f0_mismatch=false`, `duration_mismatch=false`, `intensity_mismatch=false` before C3 scoring.
5. If any confound remains → mark that trial `VALID_WITH_CAVEAT` or `INVALID_CONFOUNDED`.

### Trial design

- C1 identity: forced-choice (existing form OK).
- C2 same-vowel: forced-choice same/different (existing form OK).
- C3 matched which_real: ABX or 2AFC on matched pairs; ≥5 pairs per regime (385 and 120).

---

## 6. Disposition of existing evidence

| Artifact | Action |
|:--|:--|
| `rq_g1c_v2_out.json` (historical) | **preserve** scores |
| `rq_gt_pair/g1c_v2_answers_2.json` | **preserve** raw responses |
| `rq_g1c_v2_answers2_out.json` | scores **unchanged**; add `metrics_with_validity` + `production_gate` overlay |
| `g1c_match_confounds_out.json` | confound measurement (new) |
| Unmatched which_real 1/5 @385 | fact; **INVALID_CONFOUNDED** for realism |
| Production claim 385 | **NOT_YET_DETERMINED** (was wrongly forced false by confounded metric) |

---

## 7. Next actions

1. Build **matched C3** stimulus set (Condition 1 at least).
2. Human re-listen Task B (C3 only) under matched conditions.
3. Score C3 → `valid_real_render_discrimination`.
4. Only then evaluate `production_ready` with the revised formula.
