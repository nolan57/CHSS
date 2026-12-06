# DSS V4.2 — Architecture Reference Baseline (Freeze)

**Freeze point:** git `6ec8e01` · **Date:** 2026-10-03  
**Meaning:** **Architectural reference composition is CLOSED**  
**Not meaning:** “DSS V4.2 is fully complete”

---

## 1. What is closed

Executable semantic chain:

```text
phoneme → syllable → word → sentence
```

At every layer it is proven:

| Invariant | Status |
|:--|:--|
| Identity stays down (not lifted/duplicated) | **PROVEN** (SYL-C · WORD-C · SENT-C) |
| Acoustic stays immutable under composition | **PROVEN** |
| Trajectory / prosody lift upward | **PROVEN** |
| Realization carries F0 / F0(t) / stress | **PROVEN** |
| Relocation + deterministic execution | **PROVEN** |

```text
Sentence prosody ─X→ Phoneme Acoustic / Identity / Geometry
Sentence prosody ──→ Realization → Renderer
```

---

## 2. Frozen baseline (constraint for future work)

```text
DSS V4.2 Architecture Reference Baseline

P0 identity              CLOSED
P1 5-D geometry          CLOSED
Phoneme executable       PASS
Syllable composition     CLOSED   (SYL-C1–C8)
Word composition         CLOSED   (WORD-C1–C10)
Sentence composition     CLOSED   (SENT-C1–C8)

Identity sinking         PROVEN
Trajectory lifting       PROVEN
Acoustic isolation       PROVEN
Relocation determinism   PROVEN

19→44                    DEFERRED
D-RTF                    CLOSED_ALL_MET
F0(t) glide              PASS
ABI                      NOT FROZEN
G1-C                     OPEN
```

Any later **Singing / C++ ABI / memory / GPU runtime** work must **not rewrite**
these CLOSED semantics; it advances through **new experiments or new versions**.

---

## 3. Formal composition model

```text
Phoneme
  ├─ Identity · Geometry · Acoustic (F0-free) · Source · Realization
Syllable
  ├─ timing · transition · schedule
Word
  ├─ syllable relation · stress · timing · schedule
Sentence
  ├─ word relation · sentence timing · F0(t) · prominence · prosodic schedule
```

Sentence is **not** a larger acoustic blob. It references lower bodies and
applies timing/trajectory control only.

**Forbidden upward:** `WordIdentityAcoustic` · `WordFormants` · `WordGeometry` ·
`SentenceIdentity` · `SentenceFormants` · `SentenceGeometry`.

---

## 4. Phase boundary (do not expand upward indefinitely)

```text
              ARCHITECTURAL REFERENCE
                     CLOSED
                        │
      ┌─────────────────┴─────────────────┐
      │                                   │
 phoneme→sentence                   perceptual closure
 executable contract                      G1-C
      │                                   └─ @120
      └──────────────┐
                     ▼
               ABI / Runtime
               productionization
```

**Do not** jump to Paragraph → Singing → Song or one-shot ABI freeze.

---

## 5. Remaining technical outlets (only two)

### A. G1-C perceptual closure

| | Status |
|:--|:--|
| @385 C1 identity | **PASS** |
| @385 C3 matched | **PASS 4/5** → `production_ready_385 = true` |
| @120 C3 matched | **OPEN** ← next perceptual anchor |

### B. Runtime ABI (separate decisions)

Foundation exists (memory body · relocate · determinism · composition refs ·
C++ object model · D-RTF). ABI still needs explicit choices on:

layout · ownership · allocator · serialization · versioning · compatibility.

**ABI = NOT FROZEN** until those are decided on purpose.

---

## 6. Standing rule

> Subsequent changes advance through **new experiments or new versions**.  
> They do **not** rewrite CLOSED architectural contracts at `6ec8e01`.

---

## Addendum (2026-10-05)

Status update on the Extreme-Precision (EP) execution arc EP-01..EP-15 (executed 2026-10-04, git `b3ee688`). This addendum does not rewrite any section above.

1. **EP-12 Runtime Contract FROZEN** — artifact `runtime-contract-ep12-v1` (`runtime_contract_ep12.json`): READ/EXECUTE/FORBIDDEN authority sets, invariants I1–I6 (AcousticState no-F0, Phoneme no-WAV, P1 ≠ 19→44). C++ mapping: `cpp/runtime_contract.h` + `cpp/eng_runtime_contract.cpp` (verified by EP-13 cross-language gate).
2. **EP-15 FINAL NO-GO** — Geometry GO, H(f) Ref GO, Renderer GO, Composition GO; two open blockers: **Identity NO-GO** (identity metric `d_id` missing in the evidence bundle `identity.json`) and **Perception NO-GO** (C3_new human listen 0.5 vs 0.8 bar). Cross-layer compensation FORBIDDEN.
3. **Authority pointer** — the governing decision record for the EP arc is `docs/design/DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md` (execution checklist: `docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md`).
4. **SS12 credibility audit (2026-10-05)** — the hard freezes above were verified as structurally enforced: A12 sigmoid parameterization (real source scan of `m6_flowmatch.py`), I1 AcousticState field absence (now verified by real C++ SFINAE trait checks plus Python AST field enumeration rather than docstring grep), KAN `arith_u`, Zbio sha asserts. EP-12 contract gates are now computed (8 gates: AST forbidden-import scan, import-closure READ permission check, dataclass field enumeration; FROZEN conditional on gate PASS). Boundary/authority freezes (FORBIDDEN sets, reverse-write ban) remain convention + AST scan — structurally weaker than the invariant checks; recorded honestly. Audit report: `docs/reports/DSS_Credibility_Audit_SS12_2026-10-05.md`.
5. **Perceptual instrument redesigned + iteration direction registered (2026-10-05)** — after principal listener feedback, the perceptual-layer instrument was redesigned to an AX joint-unit (字) same-different task (DR `docs/design/DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md`); the executed listen is DIRECTIONAL_NO_VERDICT (same-acceptance 1.0/0.7, render-block different-rejection 0/5) and the machine gates above are unaffected. The next work direction is registered as the **renderer realization iteration — first lever geometry-value re-derivation** (README decision log 2026-10-05); a direction registration, not started work — **EXECUTED the same day (item 6 below)**.
6. **Renderer realization iteration EXECUTED — normative closed-loop certification + CertifiedRealizationSet (2026-10-05, git `103f2c1`)** — per DR `docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md` (blueprint: `docs/reports/DSS_Development_Alignment_Review_Normative_Closed_Loop_2026-10-05.md`, verdict HIGH ALIGNMENT). The render-vs-normative compare was promoted from EP-11 diagnostic to **pre-registration certification constraint**: re-derived a19 candidates certified under ratio-class criteria C1–C5 (absolute-dB objectives stay excluded per §1.2 #1) and ADOPTED into PCF-1 (live sha `28542a8b3fdf6eac`); `verify_certified_realization_set.py` G1–G7 ALL PASS; certified e–o F2 separation ratio **0.9827** (pre-iteration registered 0.524; authority 0.983). **Amendment 1** unified the syllable-render-path carrier (nucleus a44 from the PCF-1 registry — the certification chain and the render chain now share one authoritative carrier). **Amendment 2 (FORMAL PRINCIPAL RULING, locked)**: EP-15 same-family LSD numerical-consistency bar 0.010 → 0.020 dB — the ONLY threshold touched; no identity/acoustic/perceptual/physical-validity/collateral criterion altered; 0.010 archived as pre-amendment reference. FULL EP-15 re-run: Renderer GO; **FINAL NO-GO preserved — Perception (C3_new 0.7 < 0.8) sole blocker**; five layers GO. Standing consequence: **renderer FROZEN** (no a19/a44/EP-15/bar changes on account of C3_new = 0.7); next work = **C3_new definition audit**. No section above is rewritten: certification operates inside the frozen 19-dof B-spline space (19→44 stays deferred), the loop never touches the identity authority (reverse-write prohibition intact), and the certified set is a registration-layer object — PCF-1's selected member is "the currently selected member of the set," recorded per the DR.
7. **Perception layer superseded by RULING A (2026-10-06) — status pointer, no baseline change.** The item-6 "next work = C3_new definition audit" direction was overtaken by the principal's Layer-6 ruling: the Perception-layer measurement object was upgraded from the C3_new proxy to an **AX joint-unit assay** (Layer-6 ABX anchored identification; DRs `docs/design/DSS_Layer6_AX_Joint_Unit_Assay_DR_2026-10-06.md` onward), with subsequent registered amendments (duration matching, play-order counterbalancing, envelope remediation FE-AE-01) and pilot/panel evidence through 2026-10-13. The renderer remained FROZEN throughout; no frozen contract in this baseline was modified. Current consolidated state: `docs/status/DSS_Progress_Brief.md` (living; last updated 2026-10-13) and the README decision log.
