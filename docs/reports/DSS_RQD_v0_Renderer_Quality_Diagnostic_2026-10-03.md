# RQD v0 — Renderer Quality Diagnostic (2026-10-03)

**Status:** executed · **Hypothesis supported**  
**Hard rule:** do **not** modify formants_meas / AcousticState / P1 geometry / phoneme targets / C3 bars.

---

## 1. Question

C3@natural **FAIL 0.4** with C1 **6/6** and C3@120 **PASS 0.8**.  
Subjective: renders are **dull / not clear**. Is this renderer realization, not identity?

---

## 2. Method

Loudness-normalized real vs render on **pyin-matched** pairs (`c3_re`, `c3_120`).

| Item | Measure |
|:--|:--|
| RQD-1 | spectral envelope L1 (0–8 kHz, dB) |
| RQD-2 | F1/F2/F3 + BW/Q peak pick |
| RQD-3 | spectral centroid + tilt (500–4000 Hz) |
| RQD-4 | lip-radiation proxy (1–6 kHz slope) |
| RQD-5 | band energy 0–1 / 1–3 / 3–5 / 5–8 kHz |

Evidence: `rq_rqd_v0_out.json`.

---

## 3. Headline (supports “too dark”)

| Metric (render − real) | c3_re (natural F0) | c3_120 |
|:--|:--|:--|
| **HF 3–8 kHz** | **−17.6 dB** | **−11.8 dB** |
| Spectral centroid | **−495 Hz** | **−213 Hz** |
| Envelope L1 | 26.9 dB | 17.6 dB |
| Tilt (dB/oct) | −0.88 | +0.97 |

**Per-vowel HF 3–8 kHz (c3_re):**  
/a/ **−23.1** · /i/ −12.2 · /u/ −14.0 · /e/ −16.7 · /o/ **−22.2**

All five vowels are HF-deficient at natural F0. Centroid shifts down → **duller**.

Formant peak pick is noisier (harmonic spectra at high F0); F1/F2/F3 deltas are **not** clean evidence of wrong phoneme geometry — C1 6/6 remains the identity authority.

---

## 4. Categorization (gate unchanged)

```text
G1-C natural F0     FAIL 0.4          (frozen bar, not reinterpreted)
        ↓
RQD v0              HF deficit ~18 dB (renderer spectral realization)
        ↓
candidate           renderer limitation (dark / weak >3 kHz)
```

**Not claimed:** phoneme identity FAIL · Acoustic target FAIL · P0/P1 reopen · C3 bar change.

---

## 5. Engineering next (realization only)

```text
Realization
    → Renderer diagnostic (RQD)
        ├── source spectrum
        ├── tube transfer
        ├── radiation
        ├── numerical loss
        └── output normalization
              → renderer tuning
              → re-run matched C3
```

**Do not:** modify formants_meas · Acoustic identity · P1 geometry · phoneme target · lower C3 bar.

---

## 6. G1-C freeze (unchanged)

| Condition | C1 | C3 | Production |
|:--|:--|:--|:--|
| @120 | 6/6 | 4/5 **PASS** | **READY** |
| natural high-F0 | 6/6 | 2/5 **FAIL** | **NOT READY** |

Overall production **OPEN**. Architecture **CLOSED**.  
c3_re FAIL → **renderer-quality candidate** (RQD), not architecture.
