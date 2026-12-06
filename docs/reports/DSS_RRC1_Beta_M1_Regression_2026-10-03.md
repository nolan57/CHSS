# RRC-1 β=−1 Regression — RQD + C1 + C3 packages (2026-10-03)

**Sequence (frozen):** RQD → C1 → C3 natural-F0 → @120  
**β* = −1.0** · C3 bar **0.8 untouched** · C1 precedes C3

Evidence: `rq_rrc1_regress_out.json`.

---

## 1. RQD regression @ β=−1

| Metric | Value | vs A0 baseline |
|:--|:--|:--|
| **HF Δ3–8k** | **+1.4 dB** | was −31.4 → **≈0** |
| env L1 | **11.6 dB** | was 31.4 → **improved** |
| centroid Δ | **−292 Hz** | residual (unchanged lever limit) |
| Δ3–5k | +0.2 dB | |
| Δ5–8k | +6.7 dB | slight HF excess in air band |

**Case A partial:** HF repaired, L1 improved. Centroid residual remains.

---

## 2. C1 identity regression

| Check | Result |
|:--|:--|
| geometry / formants_meas | **unchanged** (identity FROZEN) |
| P13IdentityContract | intact |
| **C1 PASS** | **TRUE** |

Aspiration β only alters **source mix**, not phoneme identity.

---

## 3. Matched C3 packages (human listen required)

| Package | F0 policy | Match | Listen |
|:--|:--|:--|:--|
| **c3_rrc1_nat** | real true F0 | 5/5 | http://127.0.0.1:8781/g1c_rrc1_nat.html |
| **c3_rrc1_120** | both @120 Hz | 5/5 | http://127.0.0.1:8782/g1c_rrc1_120.html |

Export `g1c_rrc1_nat_answers.json` / `g1c_rrc1_120_answers.json` then score.

---

## 4. Decision cases (after C3)

| Case | Pattern | Action |
|:--|:--|:--|
| **A** | HF≈0 · L1↓ · C1 PASS · **C3≥0.8** | renderer correction **validated** |
| **B** | HF≈0 · L1↓ · C1 PASS · **C3<0.8** | spectral gain ≠ perceptual closure |
| **C** | C1 changes | reject / redesign aspiration |

Do **not** open a second lever (centroid) until C3 results are in.

---

## 5. Status (unchanged freeze)

| Item | State |
|:--|:--|
| P0 / P1 / Architecture | **CLOSED** |
| RRC-1 | **CALIBRATED** β* −1.0 |
| G1-C @120 (old) | PASS 0.8 |
| G1-C natural (old) | FAIL 0.4 |
| G1-C overall | **OPEN** |
| SING-2 | **WAIT** |
| ABI | **NOT FROZEN** |
