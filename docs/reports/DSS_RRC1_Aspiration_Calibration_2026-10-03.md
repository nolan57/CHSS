# RRC-1 — Controlled Aspiration Calibration (2026-10-03)

**Single lever:** `noise_bias = β`  
**All other renderer params = baseline** (tension/omega/loss/r_lip fixed)

Evidence: `rq_rrc1_beta_out.json`.

---

## 1. RRC-1A sweep (A0 β=−6 → A2 β=0)

| β | HF Δ3–8k | centroid Δ | env L1 | objective |
|:--|:--|:--|:--|:--|
| −6.0 (A0) | −31.4 | −472 | 31.4 | 67.4 |
| −4.0 | −23.0 | −472 | 17.9 | 45.7 |
| −2.0 | −6.8 | −445 | **10.0** | 21.3 |
| −1.5 | −2.6 | −400 | 10.3 | 16.9 |
| **−1.0** | **+1.4** | −292 | 11.6 | **15.9** |
| −0.5 | +5.1 | −62 | 13.4 | 19.1 |
| 0.0 (A2) | +8.1 | +321 | 15.4 | 26.7 |

Objective = `|HFΔ| + 1.0·env_L1 + 0.01·|centroidΔ|`

---

## 2. RRC-1B selection

| Item | Value |
|:--|:--|
| **Best β** | **−1.0** |
| **Candidate interval** | **[−1.5, −1.0]** |
| HF Δ at best | **+1.4 dB** (≈0) |
| env L1 at best | 11.6 dB |
| centroid Δ at best | **−292 Hz** (still dark) |

**Local solution exists** for HF + envelope. Centroid does **not** fully converge under aspiration alone (minimum still ≈ −300 Hz). That residual is **not** fixed by more breath (A2 overshoots centroid to +321).

**A2 is upper bound only** — not production.

**Freeze (2026-10-03, semantics review):** RRC-1 β*=−1.0 is **DIAGNOSTICALLY VALID** (spectral + identity), **NOT** a production renderer parameter. Perceptual closure **NOT VALIDATED**. Do not tune β further for which-real. See `docs/design/DSS_G1C_Measurement_Semantics_Review_2026-10-03.md`.

---

## 3. Gate sequence (frozen)

```text
RRC-1A  aspiration sweep          DONE
RRC-1B  choose β by objective     DONE → β* = −1.0  (interval −1.5…−1.0)
RQD regression                    NEXT (HF / centroid / env L1)
C1 identity regression            NEXT
matched C3 natural-F0             NEXT (bar 0.8 untouched)
@120 regression                   NEXT
```

**Principle:** C3 = perceptual product gate · RQD = renderer diagnostic gate.  
Do **not** ship a β that passes C3 while HF/centroid/env remain anomalous.

---

## 4. Freeze (unchanged)

| Item | State |
|:--|:--|
| P0 / P1 / Architecture | **CLOSED** |
| G1-C @120 | **PASS 0.8** |
| G1-C natural-F0 | **FAIL 0.4** |
| G1-C overall | **OPEN** |
| RQD v0 / HF attrib / F0-strat / RRC v0 | **DONE** |
| **RRC-1 β calibration** | **DONE** → β* −1.0 |
| SING-2 | **WAIT** |
| ABI | **NOT FROZEN** |
