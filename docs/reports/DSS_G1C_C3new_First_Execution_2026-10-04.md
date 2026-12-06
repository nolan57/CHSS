# G1-C C3_new First Execution — 5/10 FAIL (2026-10-04)

**Semantic:** `ARTICULATION_IDENTITY` (phoneme-agreement, not who-is-human)  
**Bar:** **0.8 unchanged** · **Result: 5/10 = 0.5 → FAIL**  
**Listener:** SINGLE_LISTENER_PRE_REGISTERED (principal) · 10/10 complete  
**Evidence:** `rq_g1c_c3new_score_out.json` · answers `rq_gt_pair/g1c_c3new_answers.json` (sha16 `a0216906212adf5e`)

---

## 1. Integrity

| Check | Result |
|:--|:--|
| Answers count | **10/10**, no missing |
| Keys match | 10 trials |
| Original file | **untouched** (copy placed at scorer path) |
| Stimulus validity | rebuilt `c3_re` + `c3_120` (post HPS-octave fix) |

---

## 2. Score

| Family | Score | Notes |
|:--|:--|:--|
| **c3_re_natural** (234–412 Hz) | **3/5 = 0.6** | a✓ i✓ u✓ · **e→o** ✗ · **o→e** ✗ |
| **c3_120_matched** | **2/5 = 0.4** | a✓ e✓ · **i→o** ✗ · **u→e** ✗ · **o→e** ✗ |
| **Overall C3_new** | **5/10 = 0.5** | **FAIL vs 0.8** |

**Error pattern:** 5 errors; **3 on e↔o axis** (e→o, o→e×2); @120 also u→e, i→o.  
**a and i correct in every natural occurrence** (i wrong only @120).

---

## 3. Frozen-rule adjudication (no re-attribution)

| Claim | Status |
|:--|:--|
| Identity architecture (C1 6/6, Gate B 50/50) | **unchanged** |
| Historical which-real | **REALISM_TASK** — not re-graded |
| C3_new | **FAIL 0.5** vs bar 0.8 |
| Reading | **renderer implementation quality** (RQD cascade continuation) |

e/o close F1 (≈548 vs 580 Hz) → mutual confusion under **darkening/masking** (RQD HF −17.6/−11.8 dB). @120 worse (0.4) matches “implementation degrades under harsher conditions.”

---

## 4. Status / next

```text
G1-C overall          OPEN
C1–C8 suite           not unlocked
SING-2                WAIT
Bans                  bar move / render→real PASS / β-for-C3   UNCHANGED
```

**Critical path:** production renderer fix (source + tract darkening) → re-run matched C3_new.  
RRC-1 β*=−1.0 remains **diagnostic only**.

**Optional:** extend `g1c_c3_confusion.py` to C3_new to confirm e↔o direction vs RQD darkening (no threshold change).

---

## 5. Docs

README decision log · VERIFICATION_CRITERIA_INDEX (C3_new 🔴 EXECUTED FAIL) · PROJECT_ARTIFACT_INDEX · progress brief · this report · memory.
