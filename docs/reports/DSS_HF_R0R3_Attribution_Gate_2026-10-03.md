# HF-R0..R3 Attribution Gate (2026-10-03)

**Scope:** renderer path only · **Hard rule:** no formants_meas / P0 / P1 / C3 bar changes

---

## 1. Stage map (KLRenderer / TractWaveguide)

```text
HF-R0  source glottal flow u_lat (LF)
HF-R1  waveguide lip pressure f_lip (pre-radiation scale)
HF-R2  lip radiation  p_out = (1+r_lip)·f_lip
HF-R3  peak-normalized final y
```

**Radiation model note:** `r_lip = −0.95` ⇒ `(1+r_lip) = 0.05` is a **constant gain**.  
It cannot create spectral tilt. Measured R1→R2 HF delta = **0.00 dB** on all cells.

Evidence: `rq_hf_attrib_out.json`.

---

## 2. Where HF changes (HF 3–8 kHz, dB)

| Stage delta | Typical | Meaning |
|:--|:--|:--|
| **R0 → R1** | **+5 … +16 dB** | tube reshape vs glottal pulse (HF share rises into formants) |
| R1 → R2 | **0.0** | radiation is flat scale |
| R2 → R3 | **0.0** | peak-norm does not change shape |

**First major shift: R0→R1 (source → tube), not radiation/output.**

### Sample (a @ 385)

| Stage | centroid | tilt | HF 3–8k |
|:--|:--|:--|:--|
| R0 source | 92 Hz | −5.3 dB/oct | −9.0 dB |
| R1/R2/R3 | 518 Hz | −7.4 dB/oct | −8.9 dB |

Source is **pulse-dominated** (centroid tens of Hz). Tube moves energy toward formants; **radiation/output add no extra HF loss**.

---

## 3. F0-stratified RQD (45 pairs) — `rq_rqd_f0strat_out.json`

| F0 | HF ΔE 3–8k | 3–5k | 5–8k | centroid Δ | env L1 |
|:--|:--|:--|:--|:--|:--|
| 120 | −11.8 | −12.9 | −1.7 | **−213** | 17.4 |
| 250 | −20.1 | −19.4 | −21.4 | −300 | 22.7 |
| 320 | **−24.3** | −23.9 | −23.4 | −282 | 26.7 |
| 370 | −15.4 | −13.8 | −21.7 | **−476** | 25.1 |
| 410 | −20.7 | −19.3 | −18.5 | **−585** | 26.1 |

- **Centroid Δ worsens with F0** (−213 → −585 Hz).
- HF deficit is **large across the whole range** (−11 to −24 dB), worst mid/high bands.
- Not a single-vowel formant error — **shared realization-path darkness**.

---

## 4. Attribution conclusion

```text
Source (LF pulse)     dark (centroid ~30–90 Hz)
        ↓
Waveguide             reshapes to formants; HF share rises vs source
        ↓
Radiation (r_lip)     FLAT 0.05 gain — not the tilt source
        ↓
Output norm           shape-preserving
```

**Renderer realization darkness** originates mainly in **source spectrum + tube transfer vs real voice**, **not** in lip radiation or output normalization.

Real vocal voice carries aspiration / noise / richer HF that the LF+KL path does not reproduce.

---

## 5. Status (unchanged freeze)

| Item | State |
|:--|:--|
| G1-C overall | **OPEN** |
| Architecture / P0 / P1 | **CLOSED** |
| SING-0 | **FROZEN** |
| SING-C1–C11 | **CLOSED** |
| **Renderer HF attribution** | **DONE (this gate)** |
| F0-stratified RQD | **DONE (curves)** |
| SING-2 | **WAIT** |
| ABI | **NOT FROZEN** |

**Next (realization only):** source spectrum / aspiration / tube loss / optional radiation impedance — then re-run matched C3.  
**Do not:** formants_meas · AcousticState · P1 · phoneme targets · lower C3 bar.
