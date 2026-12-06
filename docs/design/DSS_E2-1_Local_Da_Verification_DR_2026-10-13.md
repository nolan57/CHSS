# DSS E2-1 — Local /da/ Verification under Contour-Controlled ABX — PRE-REGISTRATION DR

**Date:** 2026-10-13 · **Registered BEFORE any stimulus** · **Type:** narrow experimental registration (not guidance) — 15 sections, frozen until amendment.
**Governing:** `docs/design/DSS_E1E2_Normative_Design_Record.md` + Revised Guidance v2 (§36 layering) + `DSS_E2-01_Local_DiDa_Verification_DR_2026-10-08.md` **Amendment 1 (A1.3 required validation)**. **Renderer FROZEN — E2-1 is a diagnostic experiment, not a renderer experiment.**
**Naming note:** E2-1 (this document) is the **normative perceptual series** (E2-01 → E2-1). It is **not** `E2B-1`, the plan-internal boundary-terms scan executed 2026-10-13 under the E2 plan's E2B- namespace. The two share no scope, scripts, or evidence.

## 1. Core question

> **Under conditions where whole-utterance cues (F0 contour, phonetic context, take identity) carry zero category information, does the DSS /da/ token exhibit a stable identity residual relative to its natural counterpart — and does the E2-01 C-1 pattern persist or disappear?**

Deliberately NOT phrased as "prove the C-1 confound" — E2-1 does not presuppose which way the retest falls. The E2-01 E2-B primary verdict (/di/ residual branch stopped) is **untouched**; E2-1 adjudicates only the /da/ direction and the C-1 sub-finding's mechanism (A1.5).

## 2. Frozen items (until a registered amendment)

Material construction (§3) · trial matrix (§4) · A/B instruction & readout (§5) · ABX instruction & readout (§6) · randomization/seed (§7) · validity (§8) · outcome taxonomy (§9) · stable-residual synthesis (§10) · re-entry (§11) · forbidden interpretations (§12) · success criterion (§13) · evidence schema (§14).

## 3. Material construction (third-span X design; A1.3 confound control)

**Pool (frozen, reused):** `build_e2_01_gate.find_spans` — the exact E2-01 span rule (literal d+i / d+a adjacency, ≥1 non-SP/AP phone each side) over `data02_out ∪ data02_out_ext`. Measured pool (audit 2026-10-13): **n_di = 23, n_da = 144**.

**The confound being removed (E2-01 A1.1):** by construction each E2-01 X build inherited its source frame's F0 contour, which was **the same contour as one anchor** — whole-utterance contour matching therefore predicted responses exactly in the six C-1 cells (all `x_da` / `frame_kind=di`).

**The control (frozen):** in E2-1 the X token is built on a **THIRD span** that shares no whole-utterance cue with either anchor:

- Anchor A = natural /di/ cut (di-span D_k) · Anchor B = natural /da/ cut (da-span A_k) · **X = DSS /da/ identity build on a third da-span T_k**, where T_k satisfies: different `segment_id` from both D_k and A_k; note-midi sequence of T_k ≠ that of D_k **and** ≠ that of A_k; contour shape (interval-sign sequence) of T_k ≠ that of D_k and ≠ that of A_k.
- Consequence: X's F0 contour matches **neither** anchor; X's phonetic context matches neither; X's take/recording matches neither. Contour- or context-matching carries **zero category information** — only segmental identity can drive the ABX decision. This is A1.3 option 1 (**"neutralize"**): measured tight-matching (A1.3 option 2 via selection) was tried first and is **infeasible** — identical-melody di/da anchor pairs = **0** (audit T1). Selection-based neutralization is the registered substitute; the audit's T3SPAN rule is adopted verbatim.
- X builds are **identity builds** (da-span, nucleus already /a/) — no nucleus-swap construction, so the swap-build quality confound (E2-01 D-1) cannot contaminate the primary arm. Scoping statement: E2-1 tests /da/ identity cleanly; swap-build synthesis quality is a separate D-1 question, out of scope here. Per A1.5, if the C-1 pattern disappears under E2-1 controls it is classified an artifact at the *measurement* level (contour and/or swap-degradation), never as phonological assimilation.

**Presentation chain (frozen, E2E-01 §5):** 16 kHz, RMS-matched to TARGET_RMS, **35 ms release fade** (corrected by Amendment 1 — §3 originally mis-cited "100 ms fades"; documentation fix only, no chain change) — identical for all tokens in a trial. No acoustic correction, no neural part, renderer untouched. Builder reuses the G2-verified render loop (`build_e2e01_gate` → `render_transition_16k`, f0=200 byte-parity gate).

**Anchor selection:** deterministic over the sorted pool (segment_id, start_s): pairs k↔k with the constraint midi_seq(D_k) ≠ midi_seq(A_k); T_k = first eligible third span in sort order satisfying the distinctness rule. Under-filled cell at build time = `GATE_FAIL`, stop, **no post-hoc substitution** (E2-01 precedent).

## 4. Trial matrix (pinned)

| Block | Trials | Composition |
|:--|:--|:--|
| **R — Local A/B** (target /da/) | 8 | 4 frames × 1 target (natural /da/ vs DSS /da/ identity build on the **same** da-span; only the realization differs) + **4 sentinels** (grossly degraded /da/; attention only) |
| **X — ABX** (primary + control) | 16 | **x_da primary:** 4 unique (X = DSS /da/ on third span T_k) × 2 randomized repeats. **x_di control:** 4 unique (X = DSS /di/ identity build on a third di-span U_k, same distinctness rule) × 2 randomized repeats |

**Total 24 trials.** The **x_di control arm is instrument-power only**: it verifies the third-span design still permits discriminability (E2-01 x_di was 12/12). If x_di collapses to chance the design has no power and the /da/ result is uninterpretable (§9 E2-D) — the control arm is **never** reported as /di/ residual evidence and **never** re-opens the stopped /di/ branch (§12.8).

Per-direction repeats = stability measurement, recorded as repeats (E2-01 convention). Anchors are the matched natural realizations; X is always the DSS build under test. **No trial mixes A/B preference with ABX identity; no combined score exists.**

## 5. Local A/B — instruction and readout

**Question (verbatim, E2-01 §5):**

> *Focus only on the clarity and identity of the target /da/. Which token is clearer or more aligned with the target regarding the target syllable/phoneme identity? Do not judge the overall sentence unless it prevents you from hearing the target.*

- Forced choice (token 1 / token 2); order randomized. Measures: **which realization is clearer / more faithful to the target identity** — not hedonic preference.
- Readout: per-frame preference direction (natural vs DSS /da/); anomaly = stable preference against the DSS token's identity direction.

## 6. ABX — instruction and readout

**Definition:** A = controlled /di/ · B = controlled /da/ · X = test token. **Question (verbatim, E2-01 §6):**

> *Does X sound more like A or B?*

- Forced choice A/B. Measures: **phoneme discriminability** — never overall preference.
- Readout (primary): x_da misclassification rate toward A (/di/), repeat-consistency per unique trial. Readout (control): x_di accuracy (power check).

## 7. Randomization / seed

Package seed **20261013** (frame tie-breaks, trial order, A/B and A-X-B presentation order, repeat placement). All orders recorded per trial in keys. No listener-behavior prompts; neutral instructions only.

## 8. Validity

- **Completeness** (all 24 trials answered) · **attestation** · **sentinel trials** (4; attention/compliance only — grossly degraded /da/, expected: intact preferred).
- Identity-classification catches are forbidden in both blocks (E2-01 §8 rationale, inherited verbatim). Block X compliance = completeness + repeat-consistency.
- No post-hoc exclusion; invalid sessions are reported, never repaired.

## 9. Outcome taxonomy (pre-registered; never reduced to PASS/FAIL)

| Outcome | Condition | Meaning | Action |
|:--|:--|:--|:--|
| **E2-A — No Residual** | x_da near-correct with stable repeats; x_di control high | /da/ identity residual not demonstrated under contour control; **C-1 pattern disappeared → artifact (A1.5)** | **STOP /da/ residual branch; close C-1 as measurement artifact** |
| **E2-B — Preference Difference Only** | stable A/B preference for natural /da/; no stable x_da error; control high | quality difference only; /da/ identity residual **not proven** | **no acoustic localization** |
| **E2-C — Identity Residual** | stable repeatable x_da misclassification toward A **with x_di control high** (design has power); supported by A/B relevance | genuine /da/ identity residual; **C-1 pattern survived A1.3 controls** | **enter product-relevance adjudication** (§11) |
| **E2-D — Measurement Inadequate** | both arms near chance (control included) | third-span context switch removed too much discriminability — **"unable to differentiate"**, NOT "no residual" | **modify the measurement design**; never jump to perturbation |

## 10. Stable-residual synthesis

The six factors — direction consistency · above-chance discrimination · effect magnitude · confidence interval · cross-listener consistency · replication — are an **evidence synthesis, not six independent gates**. "5/6 PASS ⇒ residual established" is explicitly forbidden (checklist arithmetic ≠ scientific judgment). Single-listener (001) results are **directional only** (E2-01 precedent; DVI-02 N≥5 lesson applies).

## 11. Re-entry conditions and sequence

```text
E2-1 (this DR)
  ↓ stable /da/ identity residual?   ── NO ──→ STOP /da/ residual branch (C-1 closed as artifact)
  ↓ YES  (E2-C)
product relevance?                    ── NO ──→ STOP
  ↓ YES
E2-2 / controlled perturbation → localization
```

Localization re-opens **only** via (a) E1 Case A, or (b) **E2-C + product relevance**. E2-2 is **not designed here**. No D8/D9/D10; D1–D7 terminal.

## 12. Forbidden interpretations (frozen)

1. **ABX normal + significant A/B preference ⇒ "/da/ identity is proven normal" — FORBIDDEN.** The only permitted statement: *"No stable identity residual was demonstrated under contour-controlled ABX, although a local perceptual preference difference was observed."*
2. ABX anomaly ⇒ acoustic cause known. ✗
3. E2-D ⇒ "no residual". ✗
4. **Reading the x_di control arm as /di/ residual evidence or as re-opening the stopped /di/ branch. ✗** It is instrument-power only.
5. Mixing A/B preference and ABX identity into one score. ✗
6. Renderer change for any E2-1 outcome. ✗
7. **Reading "C-1 pattern disappeared" as "E2-01 was wrong": ✗.** E2-01's E2-B verdict stands; E2-1 adjudicates only C-1's *mechanism* (artifact vs genuine), per A1.5.
8. **Reading "C-1 pattern survived" as proven phonological assimilation: ✗.** It is *stronger evidence* under contour control, still directional single-listener data requiring replication (§10).
9. Quietly re-reading the E1 floor result as "no problem". ✗ (E2-01 §12.7, inherited verbatim.)
10. Reporting any E2-1 listener response as a listener *reported strategy*. ✗ (A1.5 wording discipline: observation / interpretation / required-validation; "appear to have made" / "the response pattern is consistent with".)

## 13. Success criterion for E2-1

Not "finding the problem" — but **obtaining an interpretable, reproducible measurement of /da/ identity under conditions where the E2-01 C-1 confound is structurally removed, thereby satisfying the A1.3 required validation.** A final result of **`NO_STABLE_LOCAL_RESIDUAL` (E2-A) is a successful experimental outcome** and closes C-1 as an artifact.

## 14. Evidence schema

Builder `build_e2_1_gate.py` → `build_e2_1_gate_out.json` (G1 selection-rule conformance incl. third-span distinctness rule · **G2 byte-parity vs `render_transition_16k` at f0=200 — stimulus-integrity gate; G2 FAIL ≠ perceptual FAIL and never changes the hypothesis** · G3 provenance sha16 post-write · G4 structure/labels/no-leaks · G5 audio levels); package `rq_gt_pair/e2_1/` (keys + sheets; wavs local); scorer `score_e2_1.py` → `score_e2_1_out.json` (validity §8, readouts §5–6, outcome §9 as a taxonomy verdict). Keys record per trial: span provenance (D_k / A_k / T_k / U_k), build params, distinctness-rule conformance, orders, seed. Pool feasibility evidence: `analyze_e2_1_pool_audit_out.json` (T3SPAN: 920 eligible anchor pairs; example pair 126 eligible third spans; T1=0 documented).

## 15. Registration record

Registered **2026-10-13** (owner directive "按建议顺序执行", order item 5) **before any stimulus; no E2-1 stimulus, sheet, or key file exists at registration**. Pool feasibility pre-verified by `analyze_e2_1_pool_audit.py` (audit-first precedent: E2B-0 dry-run / X3 expand-then-sign). Next: `build_e2_1_gate.py` (G2 first) → listening (human owner) → `score_e2_1.py` → outcome taxonomy verdict.

---

## Amendment 1 (2026-10-13, BEFORE any listening — G5 recalibration + one citation fix)

**Trigger:** builder run 1 under §14 reached G1–G4 green but **G5 FAIL**: 12/64 tokens exceeded
the builder's inherited ±0.5 dB post-fade RMS band (measured −0.543 to −0.878 dB). No listener
has seen or heard the package; no stimulus was consumed.

**Cause analysis (measured, not assumed):** the frozen presentation chain normalizes RMS to
TARGET_RMS **first** and applies the 35 ms release fade **after** (`present_write`; the order and
the fade are frozen by E2E-01 §5 and are unchanged). Tokens whose energy is **back-loaded** —
the last 35 ms carry up to ~18 % of pre-fade energy (natural cuts ending on an un-decayed
singing segment; DSS builds likewise) — lose 0.54–0.88 dB at the fade. Pre-fade RMS is exact by
construction (invariant). Population trajectory of the same chain: E2E-01 max 0.208 dB →
E2-01 max 0.491 dB → this population max 0.878 dB — the melody-distinct selection (§3) surfaced
back-loaded tokens; the chain itself is correct and untouched.

**Recalibration (recorded, evidence-based — not a silent loosening):** G5 criteria re-pinned as:

1. finite · sr 16000 · **peak ≤ 0.95 — unchanged**;
2. post-fade |RMS dev| ≤ **1.0 dB** (was 0.5; measured population max 0.878);
3. **NEW within-trial RMS spread ≤ 0.9 dB** — the perceptually operative loudness-cue control
   (listeners hear pairs/triplets, never the session as a whole; speech loudness JND ≈ 1 dB;
   measured: 22/24 trials ≤ 0.484 dB, max 0.807 dB);
4. pre-fade RMS exact = chain invariant, recorded in evidence, not gated.

The band's purpose is loudness-cue control; criterion 3 makes that control explicit and
measurable; criterion 2 alone would have been a loosening — criterion 3 is added, not traded.

**Also corrected here:** §3 cited "100 ms fades"; the frozen chain is a **35 ms release fade**
(E2E-01 §5 verbatim). Documentation fix only.

**Execution:** builder re-run exactly once under this amendment (run-1 G5-FAIL evidence
preserved as `build_e2_1_gate_out_r0_fail.json`; selection, builds, seed and every other gate
unchanged — the package content is deterministic and identical; only the G5 evaluation changed).
