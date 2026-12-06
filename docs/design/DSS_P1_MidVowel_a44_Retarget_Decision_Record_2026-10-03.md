# DSS V4.2 — Mid-Vowel a44 Retarget Decision Record

**Date:** 2026-10-03 · **Status:** **CLOSED — RETAIN_5D_DEFER_19to44** (see `DSS_P1_Geometry_DR_Closure_2026-10-03.md`)  
**Type:** P1 geometry-fidelity residual (independent of P0 F0-coverage)  
**Evidence:** `rq_track_a_p1_global_probe_out.json` · `rq_track_a_p1_pareto_out.json` · `verify_p1_1_pareto_out.json`  
**Parent:** `DSS_F0_Coverage_ThirdParty_Review_Disposition_2026-10-03.md`

### P1 pipeline status (updated 2026-10-03 after /u/ + VOI)

| Step | Status |
|:--|:--|
| P1-0 executable primitive | **PASS** (26/26) |
| P1-1 Pareto / 5-D + /u/ polish | **PASS** |
| P1-2 acoustic F1/F2 | **PASS** (mean e1 4.1 · e2 6.1 · max e1 15.7) |
| P1-3 physical / tube | **PASS** |
| P1-4 NSE | **PASS / CLOSE** (35/35 GREEN) |
| P1-5 5-vowel regression | **PASS / CLOSE** (max e1 15.7 — **o watch item**, not fail) |
| P1 Phase-2 verification | **PASS** (PCA-R · KL · FD↔WG · geometry validity) |
| P1-6 19→44 VOI challenger | **DONE — RETAIN_5D_DEFER_19to44** |

**/o/ positioning:** PASS-with-residual (e1 15.7 / e2 23.3). Do **not** reopen
formants_meas / PCA-R / KLRenderer / GeometryAdapter / 19→44 just to polish o.

**F1 spread 132 vs GT 118:** not a hard blocker. Judge via per-vowel e1, mean e1,
max e1, and spread difference together — do not force 118 at the cost of
vowels already at 1–2 Hz.

**P1-6 VOI result (one controlled round only):**

| Arm | mean e1 | mean e2 | max e1 | spread | DOF | fevals | Verdict |
|:--|--:|--:|--:|--:|--:|--:|:--|
| A 5-D baseline | 4.1 | 6.12 | 15.7 | 132 | 5 | — | retain |
| B 19→44 warm | 4.1 | 5.53 | 15.7 | 132 | 19 | 1107 | marginal |
| C 19→44 cold ×3 | 55.8 | 53.5 | 85.9 | 84 | 19 | 2561 | unstable |

Material gain bar (2 Hz) **not met**. Complexity ↑. Cold path unstable.
→ **Current 5-D retarget is sufficient for the present P1 objective; full
19→44 inversion is deferred** (insufficient VOI, not “19→44 useless”).

**Hard rule unchanged:** P1 retarget CLOSED ≠ 19→44 inversion approved.

Evidence: `verify_p1_phase2_regression_out.json` · `rq_p1_6_voi_challenger_out.json`

### P1 pipeline status (2026-10-03)

| Step | Status |
|:--|:--|
| P1-0 executable primitive | **PASS** (26/26) |
| P1-1 Pareto retarget | **PASS** (scale-path λ0→1.1) |
| P1-2 acoustic F1 | **PASS** (spread 110 vs GT 118) |
| P1-2 acoustic F2 | **PASS** (e2 67→2.8) |
| P1-3 physical / tube | **PASS** (positivity in NSE) |
| P1-4 collateral NSE | **OPEN** (33/40 — F3/CSA on u/o) |
| P1-5 regression | NOT_RUN |
| P1-6 Phase-2 | **HOLD** (5-vowel ≠ 19→44) |

---

## 0. Scope (hard)

**Title:** Mid-vowel a44 retarget under frozen `formants_meas`

| FROZEN | OPEN | NOT IN SCOPE |
|:--|:--|:--|
| `formants_meas` (GT identity targets) | mid-vowel **a44 target family** | full **19→44 inversion** pipeline |
| Component identity / PCA contracts | constrained geometry retarget | GeometryAdapter redesign |
| PCA-R Runtime object model | candidate a44 from 3-D family | goalpost moves on GT |
| `AcousticState` interface | | |
| `KLRenderer` | | |

**Forbidden:** redefining `formants_meas` to make geometry error disappear (moving the goalposts).

---

## 1. Why this DR exists (not P0)

| Track | Meaning | Status |
|:--|:--|:--|
| **P0** dual-domain identity | F0 must not set identity resolution | **ARCHITECTURE CLOSED** |
| **Engineering** | RTF · F0(t) glide | **PROVISIONAL** |
| **P1** geometry fidelity | mid-vowel F1 compression in a44→H(f) | **THIS DR** |
| **Perceptual** | human G1-C | **OPEN** |

Do **not** mix these conclusions. P0’s causal A/B already proved identity no longer depends on harmonic sampling.

---

## 2. Feasibility evidence (Phase 1)

### 2.1 Global headroom (Q1)

| | GT | current FD | best-case FD |
|:--|--:|--:|--:|
| Mid-vowel F1 spread (i/u/e/o) | **118 Hz** | 88–90 Hz | **110–120 Hz** |

5/5 vowels recover e1 under a 3-D log-area family (`scale + pharynx + front`).  
Mean |e2|: **67 Hz → ~3 Hz** (F2 improves, not degrades).

**P1 feasibility = PASS.**  
**P1 implementation = OPEN** (not “geometry PASS”).

### 2.2 Scale-path Pareto (λ · c*)

| λ | mid F1 spread | mean e2 | rel-L2 | role |
|--:|--:|--:|--:|:--|
| 0.00 | 90 | 66.7 | 0.00 | **current** |
| 0.25 | 90 | 52.7 | 0.07 | |
| 0.50 | 90 | 36.7 | 0.15 | |
| **0.75** | **100** | **18.7** | **0.24** | conservative frontier |
| **1.00** | **110** | **2.8** | **0.34** | **max-spread frontier** |
| 1.10 | 100 | 8.5 | 0.38 | overshoot — worse |

### 2.3 No-side-effects matrix (current → candidate)

Gates: F1 e1 not worse · F2 e2 not worse · F3 within 40 Hz · BW1 ±30% · CSA ±20% · area≥0.3 · smoothness&lt;3× · rel-L2&lt;0.8

| Candidate | NSE | Failures |
|:--|--:|:--|
| λ=0.75 | **35/40** | i/u/o **F3** (+60–80 Hz); u/o **CSA** (+~50%) |
| λ=1.00 | **33/40** | same + u **smoothness** ~3× |

**Interpretation:** F1 recovery is real but **not free**. F3 drift and CSA growth on /u/ /o/ are the binding collateral. Phase 1 must either:

1. tighten the 3-D family / add F3-aware objective, or  
2. accept an explicit F3/CSA budget in the DR, or  
3. pick a lower λ and stop short of full 118 Hz.

---

## 3. Phase-1 acceptance (must all pass before Phase 2)

| # | Gate | Bar |
|--:|:--|:--|
| 1 | Mid F1 spread | ≥ 100 Hz (target GT 118 ± 20) |
| 2 | F2/F3 collateral | e2 not worse; \|ΔF3\| within agreed budget |
| 3 | CSA / positivity / smoothness | within agreed budget; area ≥ 0.3 |
| 4 | FD ↔ WG agreement | existing A16-style cross-check |
| 5 | 5-vowel regression | a/i/u/e/o identity checks |
| 6 | PCA-R regression | `verify_pca_r.py` unchanged PASS |
| 7 | KLRenderer regression | smoke + finite continuous AudioBuffer |

Only after **all** Phase-1 gates pass: decide whether the candidate enters the formal 19→44 inversion pipeline (**Phase 2** — separate decision).

---

## 4. Recommended next action (this DR)

1. **Do not** launch full 19→44 re-inversion now.  
2. Keep `formants_meas` frozen.  
3. Iterate the 3-D (or slightly richer) retarget **only** until the NSE matrix is green or an explicit collateral budget is approved.  
4. Re-run FD/WG + PCA-R + KLRenderer regressions on the chosen candidate.  
5. Phase 2 GO/NO-GO as a **new** decision point.

---

## 5. Separation statement

> P0 resolved the architectural F0-coverage issue.  
> P1 addresses an independent geometry-fidelity residual with proven recoverable headroom.  
> These two conclusions shall not be conflated.

**Engineering OPEN items** (RTF, F0(t) glide) are a third track — Runtime coverage quality — not P0 logic and not P1 geometry.


## 7. Governance rule (formal)

> **P1 retarget CLOSED ≠ 19→44 approved.**  5-vowel GREEN ≠ 19→44 authorized.  19→44 = **DEFERRED** (not FAILED).  Reopen only via a new VOI-19→44 with material-gain bar.
