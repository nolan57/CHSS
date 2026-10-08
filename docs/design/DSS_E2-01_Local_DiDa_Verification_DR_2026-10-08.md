# DSS E2-01 — Local /di/ vs /da/ Perceptual Verification — PRE-REGISTRATION DR

**Date:** 2026-10-08 · **Registered BEFORE any stimulus** · **Type:** narrow experimental registration (not guidance) — 15 sections, frozen until amendment.
**Governing:** `docs/design/DSS_E1E2_Normative_Design_Record.md` + Revised Guidance v2 (§36 layering). **Renderer FROZEN — E2-1 is a diagnostic experiment, not a renderer experiment.**
**Out of scope by rule:** any perturbation (F1/F2/F0/duration/spectral), any Neural Renderer, any E2-2 design (see §11).

## 1. Core question

> **In a minimal necessary context, can listeners stably distinguish between DSS /di/ and /da/, and does the DSS token exhibit a stable identity residual relative to its counterpart?**

Deliberately NOT phrased as "find the acoustic cause of the /di/ residual" — E2-1 does not presuppose that /di/ is problematic.

## 2. Frozen items (until a registered amendment)

Material construction (§3) · trial matrix (§4) · A/B instruction & readout (§5) · ABX instruction & readout (§6) · randomization/seed (§7) · validity (§8) · outcome taxonomy (§9) · stable-residual synthesis (§10) · re-entry sequence (§11) · forbidden interpretations (§12) · success criterion (§13) · evidence schema (§14). Render path, GeometryAdapter, synthesis chain = the **frozen B-b train-free utterance chain** exactly as in E2E-01 (G2 convention retained as stimulus-integrity gate).

## 3. Material and stimulus construction

- **Paired controlled builds** per context frame, through the frozen chain: `ctx_pre – /d/ + /i/ – ctx_post` (target) and `ctx_pre – /d/ + /a/ – ctx_post` (counterpart). **Only the target nucleus changes.** Same singer/voice parameters · same melody/F0 (frame `note_midi → Hz`, f0-argument convention) · same durations · same energy · identical surrounding phones. The counterpart is a **controlled contrast**, never a casual second natural sample.
- **Minimal necessary context:** target syllable + the immediately preceding and following corpus phones (no isolated /di/ cut; no full sentences). Same context string across each pair.
- **Natural realizations** (anchors / A-B reference): matched corpus cuts of the same spans (`data02_out ∪ data02_out_ext`, same singer where possible; matched context phones, F0, duration, energy — selection rule deterministic).
- **Frame pool:** 6 context frames (3 carrying /di/ spans, 3 carrying /da/ spans), selected by deterministic rule + seed from eligible chunks; no post-hoc substitution (under-filled → `GATE_FAIL`).
- **No new renderer, no new acoustic correction, no new neural component.** Same renderer, same GeometryAdapter, same synthesis chain — different controlled target material only.

## 4. Exact trial matrix (40 trials)

| Block | Trials | Composition |
|:--|:--|:--|
| **R — Local A/B** | 12 + 4 sentinels | 6 frames × 2 targets (/di/, /da/); tokens = {natural realization, DSS realization} of the same target; + 4 sentinel trials (grossly degraded token) |
| **X — ABX** | 24 | 12 unique (6 frames × 2 directions) × 2 randomized repeats (repeats = stability measurement, recorded as repeats) |

- ABX unique trials: direction 1: A = natural `/di/`, B = natural `/da/`, X = **DSS `/di/` build**; direction 2: same anchors, X = **DSS `/da/` build** (the counterpart serves as the controlled reverse-direction contrast).
- Anchors are the matched natural realizations (a DSS-build anchor would make X identical to an anchor — frozen rationale); X is always the DSS build under test.
- **The two tasks are strictly separate: no trial mixes A/B preference with ABX identity; no combined score exists.**

## 5. Local A/B — instruction and readout

**Question (verbatim):**

> *Focus only on the clarity and identity of the target /di/ (or /da/). Which token is clearer or more aligned with the target regarding the target syllable/phoneme identity? Do not judge the overall sentence unless it prevents you from hearing the target.*

- Forced choice (token 1 / token 2); order randomized. Measures: **which realization is clearer / more faithful to the target identity** — not hedonic preference.
- Readout: per-frame preference direction (natural vs DSS) per target; anomaly = stable preference **against** the DSS target token's identity direction. Records "quality difference" axes separately from identity.

## 6. ABX — instruction and readout

**Definition:** A = controlled `/di/` · B = controlled `/da/` · X = test token. **Question (verbatim):**

> *Does X sound more like A or B?*

- Forced choice A/B. Measures: **phoneme discriminability** — never overall preference.
- Readout: per-direction misclassification rate of X toward the wrong category (DSS `/di/` → B answers; DSS `/da/` → A answers), repeat-consistency per unique trial.

## 7. Randomization / seed

Package seed **20261009** (frame tie-breaks, trial order, A/B and A-X-B presentation order, repeat placement). All orders recorded per trial in keys. No listener-behavior prompts; neutral instructions only.

## 8. Validity

- **Completeness** (all 40 trials answered) · **attestation** · **sentinel trials** (attention/compliance only).
- Sentinels live in Block R only (grossly degraded token; expected: intact token preferred). **Identity-classification catches are forbidden in both blocks** — in Block X any "catch" would be an identity trial, which is the task itself (logical conflict). Block X compliance = completeness + repeat-consistency.
- No post-hoc exclusion; invalid sessions are reported, never repaired.

## 9. Outcome taxonomy (pre-registered; never reduced to PASS/FAIL)

| Outcome | Condition | Meaning | Action |
|:--|:--|:--|:--|
| **E2-A — No Residual** | ABX near normal; A/B shows no stable anomaly | `/di/` residual not locally replicated | **STOP residual branch** |
| **E2-B — Preference Difference Only** | stable A/B preference; no stable ABX identity error | quality difference; phoneme identity residual **not proven** | **no acoustic localization** |
| **E2-C — Identity Residual** | stable, repeatable ABX misclassification, supported by perceptual relevance in A/B or other evidence | local identity residual established | **enter product-relevance adjudication** (§11) |
| **E2-D — Measurement Inadequate** | responses unstable / near chance / no effective discriminability | **"unable to differentiate"** — NOT "no residual" | **modify the measurement design**; never jump to perturbation |

## 10. Stable-residual synthesis

The six factors — direction consistency · above-chance discrimination · effect magnitude · confidence interval · cross-listener consistency · replication — are an **evidence synthesis, not six independent gates**. "5/6 PASS ⇒ residual established" is explicitly forbidden (checklist arithmetic ≠ scientific judgment). The six factors jointly determine whether the evidence is strong enough to proceed.

## 11. Re-entry conditions and sequence

```text
E2-1 (this DR)
  ↓ stable local residual?   ── NO ──→ STOP residual branch
  ↓ YES
product relevance?           ── NO ──→ STOP
  ↓ YES
E2-2 / controlled perturbation → localization
```

Localization re-opens **only** via (a) E1 Case A, or (b) **E2-C + product relevance**. E2-2 (perturbation) is **not designed here** — that boundary is deliberate. No D8/D9/D10; D1–D7 terminal.

## 12. Forbidden interpretations (frozen)

1. **ABX normal + significant A/B preference ⇒ "/di/ identity is proven normal" — FORBIDDEN.** The only permitted statement: *"No stable identity residual was demonstrated under ABX, although a local perceptual preference difference was observed."*
2. ABX anomaly ⇒ acoustic cause known. ✗
3. E2-D (inability to differentiate) ⇒ "no residual". ✗
4. R1 target ⇒ "`/di/` defect proven". ✗
5. Mixing A/B preference and ABX identity into one score. ✗
6. Renderer change for any E2-1 outcome. ✗
7. **Quietly re-reading the E1 correction as "no problem":** the E1 floor result stands permanently as *"insufficient measurement resolution → sentence-level indistinguishable → residual unresolved"*; it may never be reinterpreted in later reports as "no difference / naturalness is the bottleneck / no problem". ✗

## 13. Success criterion for E2-1

Not "finding the problem" — but **isolating the question "is there a local perceptual residual?" from the floor-limited sentence task of E1 and obtaining an interpretable, reproducible measurement result.** A final result of **`NO_STABLE_LOCAL_RESIDUAL` is a successful experimental outcome.**

## 14. Evidence schema

Builder `build_e2_01_gate.py` → `build_e2_01_gate_out.json` (G1 selection-rule conformance · **G2 byte-parity vs `render_transition_16k` at f0=200 — stimulus-integrity gate; G2 FAIL ≠ perceptual FAIL and never changes the hypothesis** · G3 provenance sha16 post-write · G4 structure/labels/no-leaks · G5 audio levels); package `rq_gt_pair/e2_01/` (keys + sheets; wavs local); scorer `score_e2_01.py` → `score_e2_01_out.json` (validity §8, readouts §5–6, outcome §9 as a taxonomy verdict). Keys record per trial: frame provenance, build params, pair identity (only nucleus differs), orders, seed.

## 15. Registration record

Registered 2026-10-08 at repo head (before any stimulus; no E2-1 stimulus exists). Next: `build_e2_01_gate.py` (G2 first) → listening → `score_e2_01.py` → outcome taxonomy verdict.


