# RRC-1 β=−1 C3 Score — Case B (2026-10-03)

Evidence: `rq_rrc1_c3_score_out.json` · packages `g1c_rrc1_{nat,120}_answers.json`

---

## 1. Scores (bar 0.8 unchanged)

| Package | Rate | Detail | vs pre-β |
|:--|:--|:--|:--|
| **rrc1_nat** | **3/5 = 0.60 FAIL** | a/e/o hit · i render→real · u unsure | 0.4 → 0.6 (↑ still fail) |
| **rrc1_120** | **0/5 = 0.00 FAIL** | **4/4 render→real** · o unsure | **0.8 → 0.0 (REGRESSION)** |

C1: **PASS** (unchanged).  
RQD @β*: HF +1.4 dB · L1 11.6 · centroid −292.

---

## 2. Error direction (critical)

**@120:** every definite answer chose the **render** as “the real recording” (`render→real` 4/4).

Under the **frozen bar**, that is **FAIL** (need correct human ID ≥ 0.8).  
Per standing rule: **do not** flip this to PASS via “confusable = success.”

**Natural F0:** 3/5 correctly identified the human (up from 2/5) but still **&lt; 0.8**.

---

## 3. Case classification

```text
Case B
  C1 PASS
  RQD improved (HF ≈ 0, L1 ↓)
  C3 natural  0.60 < 0.8
  C3 @120     0.00 < 0.8  (regression)
```

**Meaning:** spectral repair ≠ perceptual closure.  
Aspiration at β=−1 did **not** unlock production C3, and **harmed** the previously passing @120 identification metric.

---

## 4. Engineering reading (bar still frozen)

| Observation | Interpretation |
|:--|:--|
| HF repaired | source mix was a real darkness cause |
| nat 0.4→0.6 | partial perceptual gain, not enough |
| @120 0.8→0.0 | β=−1 @120 makes render **strongly confusable** with human |
| centroid −292 | residual; **do not** open a second lever yet |

Possible next probes (not yet run):

1. **β interval [−1.5, −1.0] at @120 only** — see if 0.8 is recoverable without full breath.
2. **Unsure vs render→real** disambiguation trial design (same/different, not only which-is-real).
3. Keep β* for natural-F0 research; **do not** claim production.

---

## 5. Status

| Item | State |
|:--|:--|
| P0 / P1 / Architecture | **CLOSED** |
| RRC-1 β* | −1.0 **calibrated** |
| **Case** | **B** (spectral ≠ perceptual) |
| G1-C natural | 0.6 FAIL |
| G1-C @120 | **0.0 FAIL** (was 0.8) |
| G1-C overall | **OPEN** |
| SING-2 | **WAIT** |
| ABI | **NOT FROZEN** |

C3 bar **0.8 never moved**.
