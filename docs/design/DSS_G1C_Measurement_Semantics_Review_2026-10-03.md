# G1-C Measurement Semantics Review + RRC-1 Freeze (2026-10-03)

**Type:** Review / freeze (not a silent bar change)  
**Authority:** `DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_2026-10-03.md`

---

## 1. Core question (one)

> At the current DSS stage, are we validating **correct pronunciation**, or **human indistinguishability**?

**Answer for the executable phoneme object:** **correct pronunciation / articulation realization.**  
Human indistinguishability is a **later voice-synth** objective, not the current production gate.

---

## 2. RRC-1 freeze (β = −1.0)

| Claim | Status |
|:--|:--|
| Spectral correction (HF −31 → **+1.4 dB**, L1 31 → **11.6**) | **VALIDATED** |
| Identity preservation (C1 **6/6**, formants_meas/geometry frozen) | **VALIDATED** |
| Perceptual closure (which-real ≥ 0.8) | **NOT VALIDATED** |
| **Production renderer parameter** | **NO** — diagnostic only |

```text
RRC-1 β=-1
  ├── spectral correction     VALIDATED
  ├── identity preservation   VALIDATED
  └── perceptual closure      NOT VALIDATED
```

**Do not** revert aspiration only to push which-real back to 0.8 (would discard spectral evidence).  
**Do not** productionize β=−1 as the shipping source mix without a later articulation-gate pass.

---

## 3. Two independent facts (experiment)

| Fact | Content |
|:--|:--|
| **A** | β=−1 fixed spectral mismatch (RQD) + kept C1 |
| **B** | Same correction moved which-real: natural 0.4→0.6 · **@120 0.8→0.0** (4/4 render→real) |

So a single loop *“C3 low → tune HF more”* is **invalid**.  
Acoustic quality ↑ can **lower** which-real (discrimination direction flips).

---

## 4. G1-C map (explicit)

```text
G1-C
├── Identity / articulation     C1 = authoritative (production)
├── Renderer diagnostics        RQD · RRC  (engineering)
└── Human-likeness              which-real = realism benchmark
```

which-real **remains** as a realism curve; it **no longer alone** means “phoneme production-ready.”

---

## 5. Historical results (preserve; no re-grade)

| Package | Metric | Fact |
|:--|:--|:--|
| Old C3 @120 | which-real | **0.8 PASS** (old semantics) |
| Old C3 natural | which-real | **0.4 FAIL** |
| RRC-1 @120 | which-real | **0.0 FAIL** (render→real 4/4) |
| RRC-1 natural | which-real | **0.6 FAIL** |

None deleted. None flipped to PASS. Old C3 family labeled **`REALISM_TASK`**.

---

## 6. Forbidden now

- Change the 0.8 bar  
- Reinterpret render→real as PASS  
- Keep tuning β for C3  
- Open second centroid lever for C3  
- Touch AcousticState / P1 geometry / phoneme targets  
- Enter SING-2 early  

---

## 7. Allowed / next

1. **C3_new** = target-phoneme / pronunciation-consistency perceptual task (bar **0.8** kept).  
2. Articulation suite C1–C8 as production gate.  
3. which-real stays as **R1 realism diagnostic** (β, F0 curves).  
4. RRC-1 β* archived as **diagnostic correction**, not ship parameter.

---

## 8. Strict state

```text
P0 / P1 / Architecture    CLOSED
RRC-1                     DIAGNOSTICALLY VALID
G1-C                      OPEN
SING-2                    WAIT
ABI                       NOT FROZEN
```
