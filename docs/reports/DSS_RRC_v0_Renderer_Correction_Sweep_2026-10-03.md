# RRC v0 — Renderer Realization Correction Attribution Sweep (2026-10-03)

**Hard rule:** no formants_meas / AcousticState / P1 / phoneme targets / C3 bar edits.  
**Not** a blanket HF boost.

Evidence: `rq_rrc_v0_out.json`.

---

## 1. Arms

| Arm | Change vs baseline |
|:--|:--|
| A0 Baseline | noise_bias=−6, loss_alpha=0.15 |
| A1 Source tilt only | tension/omega/attack ↑ (sharper LF) |
| A2 Aspiration only | noise_bias=0 (breath component) |
| A3 Tube-loss only | loss_alpha 0.15→0.05 |
| A4 Source + aspiration | A1+A2 |
| A5 Source + aspiration + loss | A1+A2+A3 |

Metrics vs **real** tokens (c3_re): HF Δ3–5k / 5–8k, centroid Δ, env L1, F1/F2/F3 peak Δ.

---

## 2. Ranking (HF gap = render−real, closer to 0 is better)

| Arm | HF 3–8k Δ | centroid Δ | env L1 | score |
|:--|:--|:--|:--|:--|
| **A5 src+asp+loss** | **+10.6** | +941 | 16.9 | 1.90 |
| **A4 src+asp** | **+10.6** | +904 | 17.3 | 1.85 |
| **A2 aspiration** | **+8.1** | +321 | 15.4 | 0.73 |
| A1 source tilt | −27.2 | −480 | 27.2 | −34.0 |
| A3 tube loss | −31.3 | −466 | 31.6 | −36.8 |
| A0 baseline | −31.4 | −472 | 31.4 | −37.0 |

---

## 3. Attribution reading

1. **Aspiration is the only single lever that closes the HF gap**  
   A2 moves HF Δ from **−31 → +8 dB**. Real singing carries breath/turbulence that the clean LF path (`noise_bias=−6`) removes.

2. **Source tilt (as parameterized) is the wrong direction**  
   A1 did **not** add useful HF (−27). Sharper LF here did not restore 3–8 kHz vs real.

3. **Tube loss is not the primary darkness source**  
   A3 ≈ A0 (−31). Reducing `loss_alpha` does **not** restore HF.

4. **A4/A5 overshoot**  
   HF Δ becomes **positive (+10)** and centroid **+900 Hz** — likely too much noise / brightness. **Not** a free production win.

5. **Formant peak Δ is unreliable** (|dF1| ~190–400 Hz on all arms).  
   Do **not** use peak-picking as primary F1/F2/F3 evidence at these F0s (C1 + continuous H(f) remain identity authority).

**Caveat:** this sweep compared render@fixed F0 to real@natural F0 (shape, not pitch-matched). Relative arm ranking is still valid; absolute dB are not the same scale as pitch-matched RQD v0 (−17.6 dB).

---

## 4. Candidate (narrow, not a pass)

```text
Physical component that was missing: aspiration / breath source
Safe next step: A2-style aspiration at a controlled level
Do NOT adopt A5 wholesale (overshoot)
Do NOT “HF +10 dB” post-filter
```

**Next (after level calibration):**  
re-render matched C3 (c3_re / c3_120) with **aspiration only** at a level that brings HF Δ toward 0 (not past it), re-check envelope L1 + C1, then frozen C3.

---

## 5. Freeze (unchanged)

| Item | State |
|:--|:--|
| G1-C @120 | 0.8 **PASS** |
| G1-C natural F0 | 0.4 **FAIL** |
| Overall | **OPEN** |
| P0 / P1 / Architecture | **CLOSED** |
| SING-0 | **FROZEN** |
| SING-C1–C11 | **CLOSED** |
| RQD v0 / HF attrib / F0-strat | **DONE** |
| **RRC v0 sweep** | **DONE** (candidate = aspiration) |
| SING-2 | **WAIT** |
| ABI | **NOT FROZEN** |
