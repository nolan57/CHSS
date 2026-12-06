# P3-B B2-R2 — Continuous-F0 × Speaker Interaction (DEV only)

**Date:** 2026-10-02 · **Status:** METHOD DESIGN + DEV — not holdout, not GO  
**Bars:** `docs/design/P3-B_B2_Stats_v1.md` **FROZEN** (unchanged)  
**B1:** IG-3 unchanged

---

## 1. R2 design constraints (from dual failure)

| Failure | Meaning | R2 must not |
|:--|:--|:--|
| too weak | worst-F0 collapse → B2-3 FAIL | let Δ→0 at some F0 |
| too strong | identity fail (s12) → B1 FAIL | optimize mean ΔF1 upward |

**R2 objective:**

```text
maximize stable speaker realization
subject to:
  B1 identity safety
  B2 v1 frozen bars
  speaker-disjoint evaluation (later)
```

**P3-B-P1:** magnitude is not an acceptance objective.

---

## 2. Parameterization (single factor)

Replace **pooled / discrete f0_bin** with:

```text
Δ = f(z_speaker, phoneme, F0)   continuous in F0
     ↓
bounded residual  (clip ‖Δ‖)
     ↓
speaker realization
```

**Not** `f(z_speaker, phoneme) + f(bin(F0))`.

**Bounded residual:** clip a44 residual so geometry cannot explode toward s12-type over-effect.

---

## 3. R2-DEV protocol (first round)

| | |
|:--|:--|
| Speakers | **s11, s25 only** (DEV) |
| Holdout | **not used** |
| Phonemes | `/a i u/` |
| F0 | full grid 120/220/300/385 |
| Baseline | pooled adaptation (B2 v1 method) |
| R2 | continuous-F0 × speaker interaction + bounded residual |
| Bars | **unchanged** |
| Goal | “Does dual failure disappear on DEV?” — **not GO** |

### DEV metrics (4 + diagnostic)

| Metric | Question |
|:--|:--|
| worst-F0 effect | no longer → 0? |
| vowel stability | improved? |
| B1 IG-3 | any over-effect identity fail? |
| mean effect | still measurable? |
| **effect envelope** ΔF1(F0) | **diagnostic only** — not a new bar |

Envelope want: non-zero · no explosion · no collapse in any F0 region.

---

## 4. Stopping rule (frozen now)

```text
R2-DEV
  ├─ mechanism NO  → P3-B production personalization CLOSED
  │                  (research-only scope)
  └─ mechanism YES → freeze R2 method → NEW speaker-disjoint holdout
                         → frozen B2 v1 bars
                              ├─ PASS → B3
                              └─ FAIL → research-only (no R3/R4 chain)
```

**No infinite R3→R4→R5.** If continuous interaction still cannot jointly
satisfy bounded + repeatable + F0-wide + identity-safe → **stop production
personalization route**.

---

## 5. Parallel tracks (do not merge)

| Track | Problem |
|:--|:--|
| **A — P3-B B2-R2** | speaker adaptation × F0 stability × identity |
| **B — D3 capacity** | peak identity vs fidelity (R2Head expressivity) |

One combined “big renderer + personalization” experiment is **forbidden**
(attribution would be lost).

---

## 6. Always-on state

```text
P4-B        OPEN / PARTIAL
Tracker     STOPPED
P4-C        PARTIAL
Continuous  LOCKED
P1.3        CLOSED / production
B2 v1       FAIL / FROZEN
```
