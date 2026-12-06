# DSS E1/E2 Perceptual Evaluation — Normative Design Record

**Date:** 2026-10-08 · **Status:** GOVERNING (per Revised Guidance v2 §36-A)
**Source:** `docs/reviews/DSS_E1E2_Perceptual_Evaluation_Revised_Guidance_v2.md` (official)
**Companion:** `docs/design/DSS_E1E2_Execution_Checklist_v2.md` (§36-B, tester-facing)
**Supersedes for interpretation:** the E1-5 route wording in `DSS_WhatHow_E2E_Execution_Checklist.md` (see §5.3 here). The E2E-01 DR (stimulus construction) remains in force unchanged.

---

## 1. Principles (binding)

1. **Unable to differentiate ≠ no issue found.** A floor/ceiling-saturated measurement is *resolution-inadequate*, never a negative (or positive) conclusion about the residual.
2. **Listener reports percepts; experimenters infer causes.** Listeners answer perception questions only; causal attribution is the experimenter's job, after the evidence supports it.
3. **No causal localization without a reproducible perceptual residual.**
4. **No renderer modification merely to improve an isolated diagnostic score** (e.g. pushing JUI 3/4 → 4/4).
5. Route discipline: **Perception → Residual → Localization → Realization** (never: physics metric → assume defect → confirm).

## 2. Evidence status (frozen baseline)

| Item | Status |
|:--|:--|
| JUI `/di/`→`爸` | exploratory, reproducible perceptual residual |
| DVI localization | `UNLOCALIZED_RESIDUAL` |
| E1 sentence test | **floor-limited / locally inconclusive** (`E2E1_CASE_C`, measurement resolution inadequate) |
| `/di/` residual | unresolved · `/da/` comparison requires controlled local testing |
| R0 / R1 | R0 rejected as operational rule · R1 adopted (selection rule, **not** proof of residual) |
| Renderer / G2 | FROZEN · G2 = stimulus-integrity gate |
| D1–D7 / D8+ | terminal ledger / closed unless evidence reopens localization |
| Neural Renderer | not implemented; freedom ultimately set by perceptual experiments, not preset physical thresholds |

**Unproven and forbidden to assume:** that the `/di/` residual causes the product problem; any F1/F2/F0/GeometryAdapter/renderer attribution; that a Neural Renderer can fix it.

## 3. Three experiment levels (a single rating must never carry all three)

| Level | Question | Task |
|:--|:--|:--|
| Sentence | does the complete sound meet product requirements? | reference comparison / naturalness |
| Phoneme | are `/di/` and `/da/` clear and distinguishable? | local A/B + ABX |
| Realization | what produces the difference? | controlled perturbation + acoustic analysis |

Also binding: **reference similarity and naturalness are different metrics** (v2 §10) and must not be conflated.

## 4. Decision logic

### 4.1 E1 measurement adequacy comes FIRST (before score interpretation)

Check: floor effect · ceiling effect · response variance · listener consistency · sentinel validity · usable rating range. Ratings concentrated at 1 (or 5) ⇒ **"task resolution inadequate"** — never "residual absent" and never "residual severe".

### 4.2 E1 three-case adjudication

| Case | Premise | Meaning | Action |
|:--|:--|:--|:--|
| **A** | resolution adequate ∧ residual-targets clearly worse than normal | residual has product-level relevance | targeted localization re-entry (the only E1-side re-entry) |
| **B** | resolution adequate ∧ residual ≈ normal | no clear product-level impact | stop local optimization of this residual |
| **C** | resolution inadequate (esp. floor) | **sentence-level task unable to differentiate** — not "residual fine", not "DSS proven to fail" | **step down to local phoneme verification** (never: repeat sentence MOS; never: D8/D9/D10) |

### 4.3 E2 = local perceptual verification → conditional realization diagnosis

```text
E1 floor (Case C)
  ↓
Local A/B  (/di/ vs /da/, minimal necessary context)  +  ABX (A=/di/, B=/da/, X=test)
  ↓
stable, reproducible, product-relevant residual?
  ├── NO  → stop the residual branch
  └── YES → controlled perturbation (ladder + coupled deviations)
              ↓
            realization diagnosis (Δ measurement, neural-deviation replay if ever needed)
```

A/B measures *clarity/preference*; ABX measures *phoneme discriminability*. They cannot substitute for each other. Disagreement handling: "preference without demonstrated identity confusion" / "identity residual without strong quality preference" — escalate to a strong residual only when **both + replication** support it.

**"Stable residual"** = a synthesis of: direction consistency · above-chance discrimination · effect magnitude · confidence interval · cross-listener consistency · replication. Formal: *direction, magnitude, and reproducibility sufficiently consistent to support a causal follow-up*. **No single fixed p-value or d gate** may be the entry condition to perturbation; ladder magnitudes (±a, ±b) are **not** a priori "physical safety margins" — the output is a *context-dependent perceptual tolerance region* (incl. coupled deviations ΔF0+ΔF1 etc.).

**Listeners (statistics caveats):** N ≥ 5 = exploratory lower bound, **not** formal absence proof; equivalence requires a larger panel, CIs, a predefined equivalence margin, and power analysis where necessary.

### 4.4 Re-entry conditions (only two)

Localization reopens **only** on (a) E1 Case A, or (b) a local test establishing a stable, reproducible, product-relevant phoneme-level residual. Otherwise D8/D9/D10 stay closed; D1–D7 remain a **terminal ledger** (traceability, not expansion).

### 4.5 Gate taxonomy (never conflated)

| Gate | Type | Meaning |
|:--|:--|:--|
| G2 | machine integrity | builder == frozen renderer (G2 FAIL ≠ perceptual FAIL; never changes the hypothesis) |
| sentinel | attention validity | listener compliance (identity-classification catches **forbidden**) |
| E1 Case A/B/C | perceptual routing | next research direction |
| A/B + ABX | local perceptual evidence | phoneme residual judgement |
| perturbation | causal follow-up | acoustic sensitivity |

## 5. Forbidden interpretations (audit list)

1. Floor/ceiling saturation ⇒ "no issue" (or "severe issue"). ✗
2. R1 target ⇒ "`/di/` defect proven". ✗ (R1 = operational selection rule only)
3. N≥5 ⇒ "proven no difference". ✗
4. G2 FAIL ⇒ perceptual FAIL / hypothesis change. ✗
5. JUI/DVI evidence ⇒ any concrete acoustic attribution (F1/F2/F0/adapter/renderer). ✗
6. One rating simultaneously carrying sentence + phoneme + realization tasks. ✗
7. Renderer change for an isolated diagnostic score (JUI 3/4→4/4) or because of an E1 floor. ✗
8. Repeating sentence MOS as the Case-C follow-up. ✗

## 6. What/How architecture (retained unchanged)

Physics Core = WHAT (geometry, F0, formants, source/filter, timing, energy, stability) — a physically meaningful **reference state** plus a **perceptual tolerance region**; Neural Renderer = HOW (microstructure/texture/phase/naturalness), free to deviate **only within empirically validated perceptual tolerance regions** established by experiments (never preset physical thresholds). Renderer implements HOW without re-deciding WHAT. No Neural Renderer before the evidence chain permits it (currently: not implemented; perturbation ladder conditional on a stable local residual).

## 7. E1-5 interpretation correction (registered 2026-10-08)

The E1 scorer verdict `E2E1_CASE_C` stands (evidence unchanged: `score_e2e01_out.json`, commit `d123fa6`), but its **meaning is corrected per v2**: the uniform floor (Q2 = 1.0 across all categories) is **measurement resolution inadequate** — the sentence-level task could not differentiate; Δ = 0.0 is **locally inconclusive**, not evidence of residual absence. The earlier route wording ("E2 = synthetic perturbation directly") is **superseded** by v2 §31: the next experiment is **local A/B + ABX**; perturbation is conditional on a stable local residual. The bridge contrast (CV-family 4.0 vs utterance-chain 1.0) remains **descriptive** cross-family evidence (L2) and is not a causal attribution.

