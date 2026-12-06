# DSS Contract Ruling CR-2026-10-26-002 — A6 Node-Resolution Contract Scope + M3 Freeze + M4 Invariants

**Document ID:** CR-2026-10-26-002
**Date:** 2026-10-26
**Status:** IN FORCE
**Relates:** M3 closure / M4 pre-condition; evidence commit 8ab49ab; ruling basis DR-2-REVIEW-003 + third-party assessment
**Authority chain:** DR-2-HYB-001 (route 2) → DR-2-REVIEW-001 (M2/M3a/M3 defined) → DR-2-REVIEW-002 (M3a accepted, M3 GO, M4 HOLD) → **this ruling**

---

## 1. A6-NODE-RESOLUTION — formally registered

**Title:** representability of consonant local constrictions by the 19-node B-spline basis

**Nature:** an EMPIRICAL finding under the current engineering contract — **not** a mathematical theorem.

**Content (as ruled):** under the current 19-node B-spline basis, current node placement, and current parameterization, the a19 round-trip residual of consonant local constrictions (4–5 segments wide) reaches at most **29.5 % (labial end)** and at least **4.9 % (palatal end)**. The residual follows a place gradient (labial > velar > alveolar > palatal), which points directly at basis-function resolution, not implementation error.

**Limitation (as ruled):** the finding applies to the current configuration ONLY; it does **not** constitute the general theorem "no B-spline configuration can express consonant constrictions".

**Decision:** **option (i) adopted** — consonant primitives are defined in **a44 space**; a19 remains reserved for the vowel geometry contract.

## 2. M3 dual-gate conclusion (FROZEN — original numbers preserved, nothing rewritten)

| Gate | Status | Note |
|:--|:--|:--|
| G-M3-2 band minimum equals registry | **PASS** 19/19 | ≤ 1e-12 |
| G-M3-2b areas physically valid | **PASS** | — |
| G-M3-2c dA9 convention conformance | **PASS** | stop/affricate/nasal = 0.3 cm² floor |
| G-M3-1b a44 convention conformance | **PASS** | — |
| **G-M3-1 a19 round-trip ≤ 5 %** | **FAIL** | **max 29.5 % (labial)** — original record retained, NOT rewritten as PASS |

**Per-place residuals (original, retained):** labial 29.5 % (kʷ/kʷʰ/p/pʰ/m), f 25.0 %, velar 17.9 % (k/ŋ), w 17.0 %, alveolar 16.4 % (t/ts/n), s 14.7 %, l 12.2 %, j 4.9 % (PASS).

The two gates are **not merged**.

## 3. M4 execution invariants (5 — any violation makes M4 void)

1. **Geometry/event separation** — a44 geometry owns the constriction shape; the event layer owns closure, release, frication and their temporal evolution. Arbitrarily changing the area curve may not substitute for event timing.
2. **Nasal two-state constraint** — oral closure and the velum port must be two independently verifiable states; the nasal may not be judged by oral minimum area alone.
3. **Stop three-way separation** — closure floor, closure duration, and the release event must each be recorded separately; a static closure geometry is not a complete stop realization.
4. **Identity protection** — do not change the vowel a19 contract, do not introduce post-waveguide neural repair, do not reopen the frozen vowel-identity question via M4.
5. **Traceability** — every onset must retain its primitive class, place band, floor, exception rules and corresponding acceptance result, all traceable to the registry.

## 4. Execution order (as ruled)

1. Write this ruling into the contract record, preserving G-M3-1's original failure and every original number. ✔ (this document)
2. Confirm the M3 registry fixes (nasal `velum_port`, `/h/` glottal condition, unit assertions) are committed **and keep regression tests**.
3. Execute the event-level re-registration with **separate** acceptance of geometry, event states, temporal boundaries and acoustic output — a single area gate may not stand in for all checks.
4. Only after that acceptance, enter M4 trajectory assembly. **Do not pre-emptively expand to 19-node upsizing or any other geometry-contract rework.**

## 5. Current state

| Item | Status |
|:--|:--|
| M3 | closure complete (a44 PASS, a19 FAIL retained) |
| Event-level re-registration | **GO** (bound by the 5 invariants) |
| M4 | **HOLD** (report for review after re-registration acceptance) |
| 19-node upsizing | not adopted (separate project if ever needed) |

---

Signed: 主裁 — 2026-10-26
