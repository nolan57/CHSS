# DSS What/How + E2E Validation Path — Adoption, E0 Freeze, and Ruled Decision Box (2026-10-08)

**Date:** 2026-10-08
**Status:** ADOPTED — owner directive registered; Decision Box RULED (D1–D3, §5); **E0 FROZEN**; **E1 QUEUED as primary next work**.
**Source guidance:** `docs/design/DSS What-How + E2E Guidance Plan.md` (identical text delivered into the listening workspace at `docs/reviews/End-to-End Rendering Evaluation.md`).
**Companion execution checklist:** `docs/design/DSS_WhatHow_E2E_Execution_Checklist.md`.
**Evidence frozen at E0:** `DSS_project` head `716273d` (2026-10-07).
**Scope of this document:** registration + execution re-prioritization. Zero code / gate / threshold / contract changes. Renderer remains FROZEN. No Neural Renderer is authorized or implemented.

---

## 1. Ruling (intent, verbatim)

> DSS should now shift from "continuously fixing every local perceptual residual" to a clearer What / How + E2E validation path.

> E0 has been triggered. We are now shifting from "localizing why it is wrong" to "whether this error affects the final product." Unless E1/E2E demonstrates that the residual has product-level impact, no further localization experiments should be added for it.

The core point is **not** to decide immediately to "add a neural model", but to use an E2E experiment to answer one architectural question:

> Has the DSS Physics Core already determined "what the sound is" correctly enough, with the only remaining gap being the ability to turn that correct state into a natural waveform?

Two falsifiable hypotheses carry the program:

- **H1:** The Physics Core has already gotten WHAT right.
- **H2:** A Neural Renderer can make HOW natural without breaking WHAT.

E2E is the bridge that tests H1 and H2. This prevents falling back into the infinite loop "find an isolated phoneme issue → design another test → localize another parameter → discover another problem".

## 2. Architectural target redefined — WHAT / HOW

```text
                DSS
                 │
      ┌──────────┴──────────┐
      │                     │
 Physics Core          Neural Renderer
      │                     │
    WHAT                   HOW
      │                     │
      └──────────┬──────────┘
                 ↓
              waveform
                 ↓
           E2E perceptual
              quality
```

**WHAT — Physics Core** decides: geometry · F0 · resonance · F1/F2/F3 · source/filter structure · energy/loudness trajectory · phoneme/gesture timing · stability/passivity · interpretable acoustic state. It answers: *"What should this sound be in physical/acoustic terms?"*

**HOW — Neural Renderer** (only if it ultimately proves necessary) handles: phase continuity · harmonic fine structure · aperiodicity · glottal micro-variation · spectral micro-texture · transient detail · fine coarticulation · waveform continuity · high-frequency / micro-level naturalness. It answers: *"How can this acoustic state be realized as a natural-sounding waveform?"*

**Authority boundary (strict):** the Neural Renderer may change waveform microstructure, texture, phase/detail, naturalness — and **must not freely change** F0, F1/F2 identity, timing, geometry-derived structure, phoneme identity. Otherwise DSS degrades into just another neural vocoder / DDSP-SVC-style pipeline.

**Refined boundary (this adoption supersedes the earlier rigid rule "the Neural Renderer must not change the Physics Core"):**

```text
WHAT
│ Physics Core defines the target state
├──────── perceptual tolerance region ────────┐
│       Neural Renderer may move here         │
└─────────────────────────────────────────────┘
                  ↓
          perceptually valid waveform
```

> **Frozen architectural boundary (one sentence):** The Physics Core defines a physically meaningful acoustic target state; the Neural Renderer is permitted to transform that state into a natural waveform, including deviations from the physical target, provided that those deviations remain within empirically validated perceptual tolerance regions and do not produce unacceptable end-to-end degradation.

Corollaries (registered):

1. The output of the Physics Core is **not** the final ground-truth waveform; it is a **physically meaningful reference state**. The real waveform has some freedom around this state.
2. The tolerance region is **inferred from perceptual experiments** — physics does not know where the tolerance band lies; perception is the standard. Tolerance bands are never hand-written (no "ΔF1 ≤ 50 Hz" by decree).
3. Deviations must be assessed **jointly** as well as individually — individually acceptable deltas can combine into a perceptible change.

## 3. Roadmap freeze — E0–E5 (single governing version)

**Reconciliation note:** the source guidance contains two lists that disagree (the "four phases" sketch E0–E3 vs. §10's frozen execution order E0–E5). Per this adoption, **the §10 five-step order governs**; the E0–E3 sketch is superseded. E2 = synthetic perturbation; neural feasibility does not begin until E3.

| Phase | Content | Gate condition |
|:--|:--|:--|
| **E0** | Freeze current evidence (JUI-01, DVI-01, DVI-02, UNLOCALIZED_RESIDUAL). No further infinite localization. No D8/D9. | **triggered & frozen by this document** |
| **E1** | **E2E Rendering Evaluation** — word / phrase / sentence; reference-preference + overall acceptability; residual-vs-normal contrast. | **current top-priority work** |
| **E2** | Synthetic perturbation → perceptual sensitivity curves (isolated + joint deviations). | only on Case A or Case C |
| **E3** | Neural Renderer feasibility — proof-of-concept without changing the Physics Core; measure actual deviation Δ_NR = N − P. | only if E1 shows a clear E2E gap |
| **E4** | Synthetic + real-neural deviation replay → perceptual tolerance map. | after E3 measures real deviations |
| **E5** | Physics-constrained Neural Renderer + final E2E validation (dual-track acceptance). | only if E2/E3 succeed |

Final decision tree (frozen):

```text
        Physics Core
             │
        WHAT correct? ── NO ──→ Fix Physics
             │
            YES
             ↓
      E2E good enough? ── YES ──→ STOP
             │
             NO
             ↓
      Neural Feasibility (E3)
             │
      Can Neural improve? ── NO ──→ Fix Physics
             │
            YES
             ↓
      Add Neural + Physical constraints (E5)
             │
             ↓
         Final E2E
```

## 4. E0 — freeze register (evidence retained, work stopped)

Retained as evidence (never deleted):

1. **JUI-01** — Joint-Unit Identity recognition: both runs + natF0 rerun + five-layer reconciliation (`DSS_project/score_l6_jui01_out.json`, `DSS_project/rq_gt_pair/l6_jui01/`). **Exploratory / reproducibility evidence only** — see D2.
2. **L6-DVI-01** — dimension isolation: terminal **UNLOCALIZED_RESIDUAL** (+ registered sub-status PARTIAL_DIMENSION_LOCALIZATION, P1 a↔e via D2 = F2 peak/valley shape, bidirectional — candidate carrier only; **not** a renderer authorization).
3. **L6-DVI-02** — P2/P3 extended-dimension matrix (D5/D6 flat on evaluated sessions; panel incomplete → provisional UNLOCALIZED_RESIDUAL(P2/P3)).

The negative result is itself the strategic answer:

> Under the registered single-dimensional F1/F2 perturbation, no stable, reproducible identity carrier has been found. Increasing the panel N would at most improve the statistical completeness of this negative localization conclusion — it cannot change the strategic judgment about whether to enter E2E.

Stopped by E0 (re-opened only by Case A, §6):

- no further localization experiments for the /di/→爸 (i→a-family) residual;
- no D8/D9 or any further localization stage of any ladder;
- no JUI-01 catch-design rerun;
- no renderer change of any kind (freeze maintained);
- no Neural Renderer implementation (E1 must run first).

**DVI-02 status change (registered):** from *prerequisite for E1* → **terminal closure evidence for the L6 localization line**. It is a registered experiment and must be **completed or explicitly terminated** for scientific record-keeping — never deleted. Its outcome (whatever it is) must not block E1 and must not reopen the localization ladder.

## 5. Decision Box — RULED (2026-10-08)

*Naming note: ruling labels D1./D2./D3. below are decision-box items of this adoption. They are distinct from the Stage-2→runtime identity-contract ledger entries D1–D7 (ruled 2026-10-06), which D3. disposes of.*

### Decision: Transition from Localization to End-to-End Evaluation

**D1. E1 priority.** E1 becomes the primary next-step work item. Pending D1 boundary adjudication and N≥5/DVI-02 panel completion do not block E1. They may proceed only as bounded closure work and may not reopen the localization ladder.

Rationale (registered): DVI has already answered the most important question — under the registered single-dimensional F1/F2 perturbation, no stable, reproducible identity carrier has been found. More panel N only improves the statistical completeness of that negative conclusion. The real unknown is now: *"Does the /di/→爸 residual actually affect the perceptual quality of complete word / phrase / sentence renderings?"* — only E1 can answer that. Routing DVI panel → more localization → D8 → D9 → … → only then E1 would re-enter the treadmill just decided against. DVI-02 is not cancelled: as a registered experiment it is completed or explicitly terminated, re-labeled as terminal closure evidence for the L6 localization line.

**D2. JUI-01 catch disposition.** The JUI-01 catch-design issue is frozen as a methodological validity limitation. JUI-01 is retained as exploratory/reproducibility evidence, not as a formal perceptual gate. No catch-design rerun is scheduled unless E1 produces a product-relevant failure requiring renewed localization. The precise registered statement:

> JUI-01 is methodologically invalid for formal session-level scoring because the registered catch criterion was not satisfied. The observed /di/→/ba/ residual is retained as exploratory/reproducible evidence, not as a formal JUI pass/fail result. No catch-design rerun is scheduled unless E1 produces a product-relevant failure that requires revisiting L6 localization.

Boundary (registered deliberately): this is neither "the catch is flawed, so JUI counts for nothing" nor "JUI has proven that DSS is broken". JUI-01 provides a residual clue, not a formal product-level gate. Fact record retained in the methodological note: both runs failed the same two catches (catch04/catch05) with 都不是 answers — a decline signature on option-pair tokens per the five-layer reconciliation, i.e. a design–listener incompatibility; recorded as a measured finding, no performance claim, no rerun.

**D3. D1–D7 ledger disposition.** Existing D1–D7 entries remain in the identity-contract/localization ledger for traceability and evidence provenance. No D8/D9 or further localization stages will be added under the current plan. The ledger is considered terminal unless E1/E2E produces a Case-A result.

Reading (registered): "do not expand into D8/D9" = **no further localization stages**; it does **not** mean "delete D1–D7". Clarifications carried: (a) the DVI dimension ladder (D5–D8) is frozen at its registered state for the same reason; (b) the 2026-10-06 standing holds are untouched by this freeze — the C3 seam gate at `m6_flowmatch.py:334` remains a HARD HOLD, every ledger item still requires its own ruling before execution, and freezing the ledger releases nothing.

## 6. Case A / B / C — the route controller

Case A/B/C is not a triage note; it is the **only** switch for re-entering localization.

| Case | E1 observation | Routing | Meaning |
|:--|:--|:--|:--|
| **A** | Residual-containing targets significantly worse than normal targets, and the difference is stably associated with the identity residual (e.g. /di/→爸) | **re-enter targeted localization** (D8-style experiments become worthwhile again) | genuine product defect |
| **B** | Residual persists in isolated tests but full words/phrases/sentences show no clear degradation (e.g. normal 4.1 vs residual 4.0) | **stop localization; renderer stays frozen** | isolated perceptual imperfection ≠ product defect — an important scientific result |
| **C** | Overall poor on BOTH normal and residual targets (e.g. both 2.8) | **→ E2 synthetic perturbation / perceptual sensitivity** — NOT D8/D9 | the question is overall naturalness of Physics Core + waveform realization, not an F1/F2 carrier for one confusion |

```text
        L6 Localization
              │
     D1–D7 terminal ledger
              │
   ┌──────────┴──────────┐
   │                     │
JUI residual        DVI unlocalized
   │                     │
   └──────────┬──────────┘
              ↓
        E0 FREEZE
              ↓
         ┌────────┐
         │   E1   │
         │  E2E   │
         └────┬───┘
              │
     ┌────────┼────────┐
     ↓        ↓        ↓
  Case A   Case B   Case C
     │        │        │
     ↓        ↓        ↓
localize   stop    E2 perceptual
justified  local   perturbation
     │                 │
     └──────→──────────┘
```

Framing (registered deliberately): we are **not** fleeing L6 because "localization failed". L6 has shown that continuing single-dimensional localization yields insufficient return; now we must verify whether this residual has E2E/product relevance. These two framings are very different, and the second is the registered one.

## 7. Final ruling table

| Question | Decision |
|:--|:--|
| E1 vs D1/DVI-02 | E1 becomes the immediate main line; D1/DVI-02 may proceed in parallel for close-out, but must not block E1 |
| JUI catch-design | Frozen at E0, no rerun; retained as a methodological limitation + exploratory evidence |
| D1–D7 | All retained as a terminal ledger; neither deleted nor extended into D8/D9 |
| Renderer | Remains frozen |
| Neural Renderer | No implementation before E1 |
| Next truly critical experiment | E1 E2E Rendering Evaluation |
| Condition for re-localization | Only if E1 yields Case A |

## 8. Interaction with standing rulings (nothing here loosens them)

- Renderer geometry/identity FROZEN (2026-10-06 rulings; FE-AE-01 remediation closed) — unchanged.
- C3 seam gate @ `m6_flowmatch.py:334` HARD HOLD (five prohibitions) — unchanged.
- `PHN_DIM = 58` Stage-2 seam — unchanged.
- L6 thresholds and verdict strings (criteria index §19) — unchanged. E1 round 1 registers **no PASS/FAIL gates** (diagnostic and architectural decision data only; any numeric bar needs a registered amendment before it can gate anything).
- All prior listening evidence keeps its labels ("Historical Evidence — Pre-Amplitude-Envelope-Remediation" where applicable; JUI-01 sessions stay INVALID per PR-8 — now frozen as methodological limitation under D2).
- Dual-track acceptance (applies at E3–E5): perceptual quality ↑ **while** physical consistency ≈ Physics Core (ΔF0, ΔF1, ΔF2, spectral envelope deviation, timing, energy). A renderer that buys perceptual score with F0/F1/F2/identity drift is the Case-3 danger → tighten constraints, do not adopt. The DDSP-SVC boundary table (who decides F0/geometry/formants/articulation = Physics; waveform microstructure = Neural; neural may not override physics for naturalness) is the standing architecture-review reference.

## 9. Registration record

| Artifact | Location | Role |
|:--|:--|:--|
| This document | `docs/reports/` | adoption + E0 freeze + ruled decision box (authority for the shift) |
| `DSS What-How + E2E Guidance Plan.md` | `docs/design/` | source guidance (input; not execution authority) |
| `DSS_WhatHow_E2E_Execution_Checklist.md` | `docs/design/` | E0–E5 execution checklist (E1 spec) |
| E0 evidence | `DSS_project` @ `716273d` | JUI-01 / DVI-01 / DVI-02 packages + score JSONs (retained, terminal) |

**Next action:** E1 pre-registration DR (stimulus matrix + trial design + rendering path + evidence conventions per the checklist §1) — registered **before any stimulus is built**.




