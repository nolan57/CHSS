# DSS What/How + E2E Track — Execution Checklist (E0–E5)

**Date:** 2026-10-08
**Governing adoption:** `docs/reports/DSS_WhatHow_E2E_Path_Adoption_2026-10-08.md` (E0 freeze + ruled Decision Box D1–D3 + Case A/B/C route controller).
**Source guidance:** `docs/design/DSS What-How + E2E Guidance Plan.md`.
**Status conventions:** ⬜ pending · ✅ done · 🚫 stopped-by-ruling (re-opened only by Case A).
**Evidence conventions (carried from L6):** every machine step writes committed evidence (`*_out.json` / `*_results.json`) next to its script; every listening package is **pre-registered before any stimulus exists**; provenance sha16 recorded post-write; wavs local per git policy, keys/sheets/JSON committed.
**Naming (proposed at pre-registration, then frozen):** `build_e2e01_gate.py` / `score_e2e01.py` / `build_e2e01_gate_out.json` / `score_e2e01_out.json`; packages under `DSS_project/rq_gt_pair/e2e01/` (neutral wav names, per-session keys with full provenance chains).

---

## 0. E0 — Freeze (✅ COMPLETE on adoption, 2026-10-08)

- ✅ E0 triggered; working mode shifted to "does this error affect the final product".
- ✅ JUI-01 frozen as exploratory/reproducibility evidence (D2; methodologically invalid for formal session-level scoring; **no catch-design rerun**).
- ✅ DVI-01 / DVI-02 + UNLOCALIZED_RESIDUAL retained as terminal L6-line evidence (D1/D3).
- ✅ D1–D7 ledger → terminal; **no D8/D9, no further localization stages** (D3; not deleted).
- ✅ DVI-02 re-labeled **terminal closure evidence for the L6 localization line** (complete-or-explicitly-terminate; never delete; never blocks E1; never reopens the ladder).
- ✅ Renderer frozen; **no Neural Renderer implementation before E1**.

## 1. E1 — E2E Rendering Evaluation (PRIMARY — the only critical experiment now)

Purpose (one engineering question, nothing else): *does the local residual actually propagate into full words, short phrases, and final rendering quality?* **E1 is not another L6.**

### 1.1 Stimulus matrix (15 full targets)

| Category | Count | Purpose |
|:--|:--|:--|
| Known residual | 5 | does the /di/→爸-type (i→a-family) residual enter continuous context? |
| Normal | 5 | baseline |
| Mixed | 5 | do local issues contaminate full rendering? |

- Sample hierarchy: `isolated → word → phrase → sentence`. Not every target needs all levels; per-target level coverage is fixed at pre-registration.
- Known-residual category carries /di/ and the registered i→a-family confusions; normal = the attributions that were perfect in JUI-01 (a/o/u/e family); mixed = both classes in context.
- ✅ **E1-1** Pre-registration DR REGISTERED (`docs/design/DSS_E2E01_Rendering_Evaluation_DR_2026-10-08.md`, at head `716273d` BEFORE any stimulus) — matrix (chunk selection rule: known-residual = ≥2 pure-i nuclei + ≥1 `d`+`i` adjacency / mixed = exactly 1 / normal = 0; 2 word + 2 phrase + 1 sentence per category; rule-deterministic), render chain + natF0 per note + **G2 byte-parity gate**, reference processing, seed 20261008, validity (completeness + 3 sentinels; **no identity catches**), routing bands.

### 1.2 Trial design (round 1 — keep it simple)

- **Q1 AB preference vs Reference:** Sample A / Sample B = Natural / DSS, order fully randomized. Question: *"Which is closer to the Reference?"*
- **Q2 overall acceptability (1–5):** *"As the target word/phrase, does this DSS rendering sound overall correct and natural?"* — 1 = clearly wrong · 2 = noticeable problems · 3 = mostly acceptable · 4 = good · 5 = very good.
- **No complex PASS/FAIL gates in round 1.** This round is diagnostic and architectural decision data.
- Session-validity / attestation conventions carried from L6 where applicable. Catch usage in E1 must heed the JUI-01 lesson (other-class catches are a known listener-001 incompatibility — design at pre-registration; **no post-hoc exclusion**).

### 1.3 Registered readout (the comparison that matters)

**Primary: residual-containing vs normal — NOT the average score.**

| Pattern | Reading | Route |
|:--|:--|:--|
| normal ≈ residual (e.g. 4.1 / 4.0) | residual did not reach the product | **Case B** → stop localization |
| normal ≫ residual (e.g. 4.2 / 2.8), difference stably tied to the identity residual | residual is a product-level issue | **Case A** → re-enter targeted localization |
| both poor (e.g. 2.8 / 2.8) | overall naturalness gap | **Case C** → E2 synthetic perturbation |

- ✅ **E1-2** Build package — **READY_TO_LISTEN (2026-10-08, `6d6862c`)**: all five gates GREEN (G1 15 targets 2/2/1 · **G2 byte-parity 3/3** · G3 provenance · G4 structure 14/14 · G5 audio, max RMS dev 0.208 dB). Package `rq_gt_pair/e2e01/` (25 trials: 15 primary + 10 bridge; 3 sentinels). Build history: Amendment 1 (R0→R1 + corpus extension) → Amendment 2 (§7 arithmetic 18/28→15+10=25) → A2.3 (q1_before_q2 checker fix) — all audited in the DR.
- ✅ **E1-3** Listening (listener 001 pilot; N≥5 panel parallel if available — panel size is **not** a gate in round 1) — DONE 2026-10-08, session VALID (25/25, attested, sentinels 3/3).
- ✅ **E1-4** Scoring + evidence `score_e2e01_out.json` + route verdict — DONE: **`E2E1_CASE_C`** (Q2 DSS means 1.0/1.0/1.0, Δ = 0.0; Q1 natural 100%; bridge contrast jui_dss 4.0 vs utterance 1.0).
- 🔶 **E1-5** Route execution — **CORRECTED per Revised Guidance v2 (2026-10-08):** Case C = *measurement resolution inadequate* (floor effect) — **NOT** "residual absent". Next experiment = **Local A/B + ABX on /di/ vs /da/ (E2-1)**; synthetic perturbation is **conditional** on a stable local residual (v2 §31). No renderer change authorized. ~~E2 synthetic perturbation is the registered next experiment~~ — superseded.

> **Supersession note (2026-10-08):** interpretation and E2+ routing are now governed by `docs/design/DSS_E1E2_Normative_Design_Record.md` + `docs/design/DSS_E1E2_Execution_Checklist_v2.md` (source: Revised Guidance v2). This file's E2–E5 sections predate the v2 E2 redefinition and are historical.

### 1.4 Pre-build questions — RESOLVED in the pre-registration DR (§13)

1. **Rendering path** → frozen B-b train-free utterance chain (`score_interpreter` → `schedule_19` → `up44`/GeometryAdapter 19→44 → `render_transition_16k` family), natF0 per note via the f0 argument only; byte-parity gate G2 proves no path fork (DR §4).
2. **Natural reference** → the chunk's own acesinger take (singer 10 preferred — same singer as real_syl/JUI cuts); both arms 16 kHz + RMS-matched (DR §5).
3. **Isolated level** → byte-frozen JUI-01 + real_syl reuse as a non-primary bridge block (DR §6).
4. **Validity design** → completeness + ATTESTED + 3 sentinel trials (gross-degradation detection); identity-classification catches designed out per D2 (DR §7–8).

## 2. E2 — Synthetic perturbation → perceptual sensitivity (⬜ not started; launch only on Case A or Case C)

- Single-dimension perturbation ladders (ΔF1, ΔF2, F1 BW/Q, spectral tilt, timing, energy, …) on controlled synthetic / physics renderings → **perceptual sensitivity curves** (example shape only — measured, never assumed: ΔF1 0–20 Hz imperceptible / 20–50 Hz noticeable / >80 Hz identity-affecting).
- Joint deviations are first-class: real deviations arrive combined (e.g. ΔF0 +2 Hz, ΔF1 +25 Hz, ΔF2 −40 Hz, tilt +1.5 dB/oct, timing +8 ms); individually acceptable ≠ jointly acceptable (feeds E4).

## 3. E3 — Neural Renderer feasibility (⬜ not started; only if E1 shows a clear E2E gap)

- Proof-of-concept neural render **without changing the Physics Core** (E3 measures; it does not adopt).
- Measure the true deviation **Δ_NR = N − P**: re-analyze the neural output back into the acoustic domain (F0, formants, envelope, timing) against the physics state.
- Case classification: (1) physics ✅ neural ✅ → renderer unnecessary; (2) physics ❌ neural ✅, no drift → fix the physics layer (F0/formants/source-filter/timing), do not mask with a model; (3) physics ❌ neural ✅ **with** F0/F1/F2/identity drift → dangerous; tighten constraints, do not adopt.
- Dual-track acceptance applies from E3 on: perceptual track (naturalness, reference preference, intelligibility, speaker/timbre similarity) **and** physical-consistency track (ΔF0, ΔF1, ΔF2, spectral envelope deviation, timing deviation, energy deviation). Required shape: perceptual quality ↑ while physical consistency ≈ Physics Core.

## 4. E4 — Deviation replay + tolerance map (⬜ not started)

- Replay **actual** neural deviation patterns (including joint patterns) onto controlled synthetic/physics renderings — not clean isolated deltas.
- Overlay E2 sensitivity curves with measured Δ_NR distributions on one plot (median / 95% / max vs perceptual bands).
- Output: **perceptual tolerance map** — the empirically validated region the renderer may operate in. Physics provides the reference; perception defines the tolerance; data quantifies it.

## 5. E5 — Physics-constrained Neural Renderer + final E2E (⬜ not started; only if E2/E3 succeed)

- Constrained renderer with **perceptual gates + physical-consistency gates** (dual-track, §3).
- Final E2E criterion (Level 3 — the ultimate criterion): *"For this complete rendering, does the listener still consider it the same target?"*
- Metric system (all three levels registered): **L1 physical deviation** (ΔF0, ΔF1/F2, Δenergy, Δtiming, spectral deviation) → **L2 perceptual consequence** (AB preference, identity judgement, naturalness, acceptability) → **L3 product consequence** (word / phrase / sentence / full rendering).

## 6. Standing prohibitions (all phases)

- Renderer frozen; no Freeze Exception without a separate ruled DR. **Case A is permission to investigate, not a patch authorization.**
- No Neural Renderer implementation before E1 completes.
- No new localization stages (no D8/D9; no ladder extension) — re-entry only via Case A.
- No Layer-6 threshold changes; no PASS/FAIL bars invented post-hoc in E1 round 1.
- No claimed result without a committed evidence JSON next to its script.

## 7. Dependency graph

```text
E0 (done) ──→ E1 E2E ──┬── Case A → targeted-localization DR (only re-entry) ──→ (localization ladder)
                       ├── Case B → STOP — register result: local residual ≠ product defect
                       └── Case C → E2 sensitivity ──→ E3 feasibility ──→ E4 tolerance map ──→ E5 constrained renderer + final E2E

parallel close-out (bounded; never blocks E1; never reopens localization):
  D1 coverage-option adjudication · DVI-02 panel completion or explicit termination · N≥5 panel if run
```


