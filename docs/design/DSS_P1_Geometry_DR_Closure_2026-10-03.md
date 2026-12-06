# DSS P1 Geometry DR — Formal Closure

**Date:** 2026-10-03 · **Status:** **CLOSED**  
**Decision:** **RETAIN_5D_DEFER_19to44**  
**Evidence:** `verify_p1_phase2_regression_out.json` · `rq_p1_6_voi_challenger_out.json` · `verify_p1_1_merge_u_out.json`

---

## 1. Disposition

| Item | Ruling |
|:--|:--|
| P1 Geometry DR | **CLOSED** |
| Official geometry parameterization | **5-D log-area family** (scale, pharynx, front, mid, lip-round) + node polish |
| 19→44 inversion | **DEFERRED** (not FAILED) |
| /o/ residual (e1 15.7 / e2 23.3) | **watch item** — no further geometry loop |
| formants_meas / PCA-R / KLRenderer / GeometryAdapter | **do not reopen** for residual polish |

---

## 2. What the VOI round established

| Question | Evidence | Conclusion |
|:--|:--|:--|
| Is 5-D retarget effective? | mean e1/e2 **4.1/6.12** · NSE **35/35** · Phase-2 **GREEN** | **Yes** |
| Does 19→44 warm-start add capacity? | e1 4.1→4.1 · e2 6.12→5.53 · spread 132→132 | **No material gain** |
| Is 19→44 optimization stable? | cold ×3: e1 **55.8** · e2 53.5 · max e1 85.9 | **Instability under current setup** |

### Statement to preserve

> The 19→44 challenger was evaluated as a **value-of-information experiment**, not as an architecture migration. The absence of material warm-start gain and the instability of cold starts **do not establish that 19→44 is intrinsically ineffective**; they establish that **its present complexity is not justified by the measured incremental benefit under the current frozen target and constraint regime**.

Reopen path later (if needed): **VOI-19→44**, not overturning this P1 conclusion. Triggers might include: complex consonants, continuous coarticulation, singing, extreme F0, speaker-specific geometry, higher-order nasal coupling.

---

## 3. Architecture governance rule (formal)

> **P1 retarget CLOSED ≠ 19→44 approved.**  
> **5-vowel GREEN ≠ 19→44 authorized.**  
> Expanding geometry DOF requires a **new** VOI/DR with a **material** gain bar and full regression — not residual polish.

5-D is **not** a temporary hack: under this P1 objective it is the **formally controlled geometry parameterization**.

---

## 4. Final status tree (DSS V4.2)

```text
P0 Dual-Domain Identity          ARCHITECTURE CLOSED

Engineering F0 80–700            PROVISIONAL
  ├── RTF                        OPEN
  └── F0(t) glide                OPEN

P1 Geometry                      CLOSED
  ├── Feasibility                PASS
  ├── Phase-1 Retarget           PASS   (5-D + /u/; mean e1 4.1 / e2 6.1)
  ├── P1-4 NSE                   CLOSED (35/35)
  ├── P1-5 5-vowel               CLOSED (o = watch item)
  ├── Phase-2 Regression         PASS   (PCA-R · KL · FD↔WG · validity)
  ├── P1-6 VOI                   CLOSED (RETAIN_5D_DEFER_19to44)
  └── 19→44                      DEFERRED

Perceptual G1-C                   OPEN
```

---

## 5. Resource focus after this close

**Stop:** geometry retarget loops · 19→44 · formants_meas edits · PCA-R/KL/GeometryAdapter churn for residuals.

**Start / continue:**

1. **Engineering F0 80–700** — RTF (F0 grid), F0(t) continuous glide + octave-jump tests  
2. **G1-C** — human perceptual acceptance on Runtime-path audio

---

## 6. Artifacts (frozen set)

| Path | Role |
|:--|:--|
| `verify_p1_1_merge_u_out.json` | 5-vowel family (a/i/e/u/o a44) |
| `rq_p1_1_collateral_out.json` · `rq_p1_1_u_retarget2_out.json` | retarget chain |
| `verify_p1_phase2_regression_out.json` | Phase-2 GREEN |
| `rq_p1_6_voi_challenger_out.json` | VOI A/B/C + DEFER verdict |
| This file | **closure authority** |
