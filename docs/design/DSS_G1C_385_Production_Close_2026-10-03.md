# DSS G1-C @385 Formal Close (2026-10-03)

**Status:** CLOSED — `production_ready_385 = true`  
**Does not reopen:** P0 Acoustic Identity · P1 Geometry · formants_meas · PCA-R · 5-D · KLRenderer

---

## 1. Gate table @385

| Gate | Score | Status |
|:--|:--|:--|
| C1 Identity | 6/6 = 1.00 | **PASS** |
| C3 matched realism | 4/5 = 0.80 | **PASS** |
| C3 threshold | ≥ 0.80 | **Met** |
| **production_ready_385** | | **true / CLOSED** |
| unmatched which_real | 1/5 | **INVALID_CONFOUNDED, excluded** |

C3 @385 is **not reopened** by the single /i/ miss. The defined bar is ≥ 4/5; 4/5 exactly meets 0.8.

---

## 2. Why unmatched which_real cannot override

| Package | What it measures | Validity |
|:--|:--|:--|
| unmatched which_real | real/render discrimination under F0/duration/RMS mismatch | **INVALID_CONFOUNDED** |
| matched C3 | realism/timbre with F0 + duration + RMS matched | **VALID** |

Different questions. Confounded trials cannot replace controlled trials.

---

## 3. Architecture implication (layered, already closed upstream)

```text
P0 Acoustic Identity          CLOSED
        │
        ▼
P1 Geometry / Renderer        CLOSED
        │
        ▼
Realized phoneme
        ├── C1 identity        PASS @385
        └── C3 matched realism PASS @385
                │
                ▼
        production-grade perceptual anchor @385
```

@385 is a **production-grade perceptual anchor**.

---

## 4. Remaining G1-C scope (narrow)

```text
G1-C
├── C1 Identity @385        PASS   CLOSED
├── C3 Realism @385         PASS 4/5   CLOSED
├── C1 Identity @120        4/6 existing (multi-cue; not production bar)
└── C3 Realism @120         OPEN  ← only remaining item
          │
          ▼
     production_ready_120
```

**Next action:** execute **C3 matched @120** only.

- If C3@120 ≥ 0.8 → G1-C perceptual anchors at 385/120 closed across 80–700.
- If C3@120 < 0.8 → scope as **perceptual robustness under low-F0 / multi-cue**, **not** a reopen of H(f) identity, geometry, or renderer.

**Hard rule:** do not touch P0/P1, formants_meas, PCA-R, 5-D geometry, or KLRenderer for this step.

---

## 5. Evidence (immutable)

| Artifact | Role |
|:--|:--|
| `rq_g1c_v2_answers2_out.json` | C1/C2 facts + validity overlay |
| `rq_g1c_taskb_c3_out.json` | matched C3 build (confounds false) |
| `rq_g1c_taskb_c3_score_out.json` | C3 4/5 · production_ready_385 true |
| `rq_gt_pair/g1c_c3_answers.json` | raw C3 responses |
| `g1c_match_confounds_out.json` | unmatched confound proof |
