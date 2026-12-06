# G1-C C3 Stimulus Defect — HPS Octave Error (2026-10-03)

**Severity:** production-gate validity  
**Scope:** C3 stimulus only — **P0/P1/formants_meas/PCA-R/5-D/KLRenderer untouched**

---

## 1. Defect

`measure`/`build` used an HPS `est_f0` that returned **~½ true F0**.

| Vowel | real pyin | old render pyin | ratio |
|:--|:--|:--|:--|
| a | 412.3 | 206.2 | **0.50** |
| i | 391.4 | 195.7 | **0.50** |
| u | 386.9 | 195.7 | **0.51** |
| e | 348.7 | 173.9 | **0.50** |
| o | 234.1 | 117.7 | **0.50** |

The first C3 package (`rq_gt_pair/c3/`) was built “at real F0” using the HPS number, so renders sat **one octave below** the real tokens. Duration and RMS matched; **F0 did not**.

---

## 2. Consequence for production_ready_385

The C3 score **4/5 (0.8)** remains a **response fact**.

But the package was **not F0-matched**, so it is:

```text
C3_old  →  INVALID_CONFOUNDED (f0_mismatch, octave)
```

Under the frozen formula (`identity ≥ 0.8 AND valid_real_render_discrimination ≥ 0.8`):

| Field | Status |
|:--|:--|
| C1 identity @385 | **PASS 6/6** (unchanged) |
| C3 matched realism (old) | **INVALID_CONFOUNDED** |
| **production_ready_385** | **NOT_YET_DETERMINED** (supersedes earlier `true`) |

**Do not** treat the old 4/5 as production evidence. **Do not** rewrite the score JSON.

---

## 3. Corrected packages (pyin-verified, ratio 1.0)

| Package | F0 policy | Match | Path |
|:--|:--|:--|:--|
| **c3_re** | both at real true F0 (pyin) | 5/5 confounds false | `rq_gt_pair/c3_re/` |
| **c3_120** | both at 120 Hz (real pitch-shifted from true F0) | 5/5 confounds false | `rq_gt_pair/c3_120/` |

Evidence: `rq_g1c_taskb_c3_rebuild_out.json`.

---

## 4. Required re-test

1. Listen **c3_re** (F0-matched realism → feeds production_ready_385).
2. Listen **c3_120** (low-F0 regime → feeds production_ready_120).
3. Score with the matching scorers.

Only a **VALID** C3 on corrected stimuli may close production.

---

## 5. What this does *not* reopen

P0 Acoustic Identity · P1 Geometry · formants_meas · PCA-R · 5-D · KLRenderer  
remain CLOSED. This is stimulus construction, not architecture.
