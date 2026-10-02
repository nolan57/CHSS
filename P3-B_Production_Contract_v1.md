# P3-B Production Contract v1

**Date:** 2026-10-02 · **Status:** ADOPTED (contract definition; **NOT production GO**)  
**Scope:** what counts as **production-grade personalization** (P3-B)  
**Does not modify:** P1.3 IG-3, P4-B-ITC v1, A12, geo-lib identity authority

> **Freeze note (2026-10-02):** “Contract written” ≠ “P3-B production GO.”  
> State remains **DEFERRED** until **B1 + B2 + B3 + A5** are all satisfied.

---

## 0. Why this contract (not more “does personalization exist”)

Already established (evidence pool, not production unlock):

| Item | Evidence |
|:--|:--|
| Personalization is non-identity | mel L1 vs canonical **0.058–0.795** |
| Identity preserved | **P3-A 24/24** IG-3 |
| Routing isolation | `/a/-only` → `/i/` `/u/` bit-identical |

Missing: a **production acceptance** definition. mel L1 > 0 is too weak (noise / gain / tilt / F0 / texture can fake it).

---

## B1 — Identity safety (inherit, no redefinition)

| Gate | Source | Bar |
|:--|:--|:--|
| IG-3 R1 | P1.3 | `F1(a) > F1(i), F1(u)` |
| IG-3 R2 | P1.3 | \|F1 − geo-lib F1\| ≤ 200 Hz |
| G4-A isolation | P2 | replace one component → others unchanged |

**No redefinition of identity thresholds.** Any B2/B3 result that fails B1 is **ABORT**.

---

## B2 — Personalization effect (strict target-side definition)

**B2 is not “any Δ.”** A valid personalization effect must satisfy all of:

1. **Occurs on the speaker-target / speaker-adaptation side**  
   (canonical → personalized), attributable to the speaker Δ — not to  
   renderer residual α, seed, or session noise.
2. **Cannot be faked by non-target confounds** (none of these count):

   | Excluded |
   |:--|
   | loudness / gain-only change |
   | global spectral tilt only |
   | F0-only change |
   | stochastic texture variance / residual noise |

3. **Consistency across repeats** — same speaker Δ must reproduce under  
   resampling / repeated runs / F0 grid (repeatability floor).
4. **Dual report required:**  
   - **change magnitude** (target-side observables below)  
   - **identity preservation** (B1 / IG-3 on the same cells)  
   “There is a change” alone is **not** B2 PASS.

### B2 candidate observables (bars set after speaker set, not invented now)

1. **Formant offset** — log-ratio F1/F2 personalized vs canonical @ same F0  
2. **Spectral envelope delta** after RMS-norm **and** tilt removal  
3. **Speaker-similarity proxy** vs reference (when references exist)  
4. **Repeatability coefficient** across repeats

**Rule:** ≥1 target-side observable beyond its repeatability floor  
**AND** B1 PASS on every reported cell.

---

## B3 — Speaker generalization (speaker-disjoint)

After B2 bars exist:

```text
speaker N (held-out)
  × /a i u/
  × F0 {120, 220, 300, 385}
  × α {0, 0.1}
```

**Mandatory:** evaluation speaker is **disjoint** from any speaker used to  
tune B2 bars or adapters. A single-speaker grid expansion is **not** B3.  
Otherwise speaker memorization is easily mistaken for generalization.

---

## Production unlock conditions (all required)

1. B1 PASS on every cell (IG-3 + isolation)  
2. B2 PASS — target-side effect, confounds excluded, repeatable  
3. B3 PASS — held-out speaker  
4. Independent acceptance instrument (A5) — not training proxy alone  

Until then: **P3-B remains DEFERRED / research evidence.**

---

## Roadmap freeze (2026-10-02)

```text
P4-B tracker iteration     STOPPED
ITC-v2                     NOT promoted (candidate evidence kept)
P4-B-ITC v1                FROZEN diagnostic
P3-B Production Contract   v1 written (this doc)
Research listening set     NOW (not a P4-B gate)
D3 / other research        parallel
P4 Continuous Speech       LOCKED
```

ITC-v2 note: 13→9 jumps is **not** a failed result; it is **not promoted** —
7 worse cells, G2 64/96, 1179 low-conf frames → not a stable generalizable
acceptance instrument.
