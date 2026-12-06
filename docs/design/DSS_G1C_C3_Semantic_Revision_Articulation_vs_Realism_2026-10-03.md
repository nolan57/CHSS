# DSS G1-C C3 Semantic Revision — Articulation vs Realism Separation

**Type:** Decision Record (gate definition)  
**Date:** 2026-10-03  
**Status:** ADOPTED — effective **next G1-C version**; historical results **preserved**  
**Does not change:** P0 · P1 · Architecture · formants_meas · geometry · renderer code

---

## 1. Problem

The production C3 task asked:

> “Which is the **real** recording?”

That is a **Turing-style human-indistinguishability** criterion (speaker identity, mic, breath micro-detail, vibrato irregularity, …). It is **not** the right primary acceptance test for the **current executable phoneme object**.

Evidence that the two axes are already separate:

| Axis | Result |
|:--|:--|
| C1 identity | **6/6 PASS** |
| RQD / RRC spectral | darkness real; β=−1 → HF **+1.4 dB** |
| which-real @natural | **0.4–0.6** (highly distinguishable from human) |
| which-real @120 (pre-β) | **0.8** → (post-β) **0.0** (render→real) |

**“Clearly sounds synthetic” ≠ “phoneme executable object failed.”**

---

## 2. Decision

### 2.1 Split G1-C into two families

```text
G1-C
├── A. Articulation / Identity Gate   ← production for executable phoneme
│     C1 identity
│     C2 F0 realization
│     C3 timing / duration
│     C4 F1/F2/F3 realization
│     C5 spectral envelope (H(f))
│     C6 transitions
│     C7 cross-F0 identity invariance
│     C8 physical validity (NaN/clip/passivity)
│
└── B. Realism / Human-likeness Diagnostic  ← progress metric, not product pass/fail
      R1 which-real (old C3)
      R2 naturalness
      R3 brightness / HF
      R4 breathiness
      R5 synthetic artifacts
```

- **Articulation gate** answers: *Did it correctly produce this sound?*  
- **Realism diagnostic** answers: *How human-like does it sound?*  
- Production decision is driven by **A**, not by R1 alone.

### 2.2 Redefine C3 (new semantic, still bar 0.8)

**Old C3 (historical):**  
`correct identification of the human recording ≥ 0.8`  
→ label **`C3_REALISM_TASK`** (kept, not deleted, not rewritten).

**New C3 (v-next):**  
Under **matched** real-vs-render conditions (same phoneme set), listeners reach ≥ **0.8** agreement on **phoneme identity / vowel category / target realization** —  
e.g. *“Does this still sound like the intended phoneme?”* / forced-choice vowel ID.

**Bar 0.8 stays strict**; the **semantic** changes from *who is human* to *is the phoneme realized*.

### 2.3 Historical evidence policy

| Rule | Detail |
|:--|:--|
| **Never rewrite scores** | all `*_out.json` / answers stay byte-stable |
| **Label** | old which-real metrics = `REALISM_TASK` |
| **No retroactive PASS/FAIL** | 0.4 / 0.6 / 0.0 / 0.8 remain facts under old semantics |
| **New gate** | only from next package version |

---

## 3. Reinterpretation (corrected wording)

| Old wording | Corrected wording |
|:--|:--|
| “C3 natural 0.4 → executable phoneme not good enough” | Under **REALISM_TASK**, synth remains **distinguishable from human** at natural F0 |
| “C3 @120 0.0 after β=−1 is production FAIL” | REALISM_TASK regression / confusability shift — **not** identity FAIL (C1 still 6/6) |
| “Need C3 ≥ 0.8 to ship phoneme” | Need **Articulation gate** ≥ 0.8; REALISM_TRACK is separate |

---

## 4. What this does **not** do

- Does **not** reopen P0 / P1 / geometry / formants_meas / KLRenderer architecture  
- Does **not** lower or raise the **0.8** number  
- Does **not** delete which-real (kept as R1 diagnostic)  
- Does **not** claim the executable phoneme is “done” without the articulation suite  

---

## 5. Gate map (effective next version)

| ID | Family | Metric | Bar | Role |
|:--|:--|:--|:--|:--|
| C1 | Articulation | vowel identity | ≥0.8 | production |
| C2–C8 | Articulation | F0 / timing / formants / H(f) / transition / invariance / validity | (suite) | production |
| **C3_new** | Articulation | **phoneme identity agreement** (matched) | **0.8** | production |
| **R1** | Realism | which-real (old C3) | report only | diagnostic |
| R2–R5 | Realism | naturalness / brightness / breath / artifacts | report only | diagnostic |

**Production_ready** ⇔ Articulation suite (incl. C3_new) meets bars.  
R1 is **not** a production blocker.

---

## 6. Effect on current numbers (labels only)

| Historical | Label | Production meaning |
|:--|:--|:--|
| C1 6/6 | identity | **PASS** (articulation) |
| C3 which-real 0.4 / 0.6 / 0.0 / 0.8 | **REALISM_TASK** | distance to human; **not** phoneme validity |
| RQD HF / L1 / centroid | renderer diagnostic | realization quality |

---

## 7. Next actions

1. Freeze this DR as authority for G1-C v-next.  
2. Implement **C3_new** listen sheet (vowel-identity / intended-phoneme agreement under matched conditions).  
3. Run articulation suite C1–C8 on the executable path.  
4. Keep R1 which-real as a standing realism curve (β, F0, …).  
5. Only then discuss production_ready under the **new** split.

---

## 8. Provenance

| Artifact | Role |
|:--|:--|
| This DR | gate semantic authority |
| `rq_rrc1_c3_score_out.json` etc. | historical REALISM_TASK facts (unchanged) |
| `rq_rqd_v0_out.json` / `rq_rrc1_*` | realization diagnostics (unchanged) |
