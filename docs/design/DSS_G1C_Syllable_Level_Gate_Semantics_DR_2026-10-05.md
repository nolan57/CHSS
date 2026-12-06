# DSS G1-C — @120 Sub-Gate Semantics at Syllable (字) Level

**Type:** Decision Record (gate semantics)
**Date:** 2026-10-05
**Status:** ADOPTED — effective for the C1–C8 articulation suite runs that follow; no historical re-grades
**Sibling entry:** README decision log 2026-10-05 "LOW-F0 F2 REALIZATION WORK DEMOTED — ROADMAP REORDER"
**Does not change:** any bar (0.8 unmoved) · P0 · P1 geometry (D6/D7 frozen) · formants_meas · renderer code · C3_new historical scores · which-real labels

---

## 1. Decision

The **@120 sub-gate for the G1-C articulation family is defined at the SYLLABLE (字) level, not the isolated-vowel level.**

- **Isolated-vowel 5-AFC @120 is RETIRED to diagnostic status.** It cannot discriminate render quality: the project's own anchor diagnostic (`8e0c3d5`, `DSS_G1C_C3_120_Anchor_Diagnostic_2026-10-04.md`) showed real pitch-shifted speech at 120 Hz scores **0.4 — near chance** on this task, i.e. the real-speech floor for the register/task sits at render level. A task that real speech cannot pass is not a production gate; the @120 renderer indictment registered against C3_new_p1 is therefore not actionable at isolated-vowel level.
- **Bar 0.8 semantics carry over unchanged to the syllable task:** syllable-level identification **≥ 0.8** (vowel identity in a CV syllable, forced-choice over the nucleus set).
- **No historical re-grades.** C3_new run-1 (0.5) and `_p1` (0.7) stay exactly as recorded, under the REALISM/articulation semantics of `DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_2026-10-03.md`; the bar 0.8 is unmoved; all `*_out.json` / answer files stay byte-stable.

Provenance of this decision (pre-registered diagnostics, both executed):

| Diagnostic | Evidence | Reading |
|:--|:--|:--|
| C3_120 anchor (`8e0c3d5`) | real @120 anchors 2/5 = 0.4; renders 3/5 = 0.6 | **REGISTER_TASK_SIDE** — isolated-vowel identity @120 is near chance on real speech; renderer indictment withdrawn |
| 字辨 syllable (`2e7b1cd`) | syl@120 5/5 = 1.0 (all vowels incl. e, o); syl@385 4/5 (single slip be_385→a, machine-diagnosed, `single_trial_directional`) | **HYPOTHESIS CONFIRMED (directional, single listener)** — CV context restores identifiability; @120 gate semantics move to syllable/字 level |

Additional registered facts that shape the demotion recorded in the README sibling entry: the e-o F2 compression (44% of real separation, 807.5→355.3 Hz) was measured on the **c3_re NATURAL package** — it exists at natural register too, but natural C3_new passes 5/5, so it blocks nothing; @120 F2 measurement is itself **harmonic-locked / instrument-limited** (render gap 0.0; known Track-A limitation); the proper fix for mid-vowel F2 compression is likely the **19→44 geometry upgrade, which is explicitly DEFERRED** (P1 Geometry DR VOI `RETAIN_5D_DEFER`; reopening requires a new DR). Option (a) of `DSS_Renderer_Production_Aspiration_DR_2026-10-04.md` §5 is demoted to OPTIONAL, gated on the syllable-level diagnostic verdict below — not pursued preemptively.

## 2. Task definition (pre-registered)

**CV syllable identification**, forced-choice over the vowel set **{a, i, u, e, o}** given a fixed onset (**b**; extendable to **d, g**), at register **120 Hz** (contested regime, production aspiration β(120)=−4.4) and control **385 Hz** (certified identity register, β(350)=−2.3).

- **Stimulus construction:** the proven word-example path — `build_cv_trajectory` (closure 55 ms → release 40 ms → vowel ≈150 ms, event-source burst) + `render_traj` with release fade, production aspiration regime map active — **identical to the 字辨 build** (`g1c_c3syl_build.py`). Stimulus F0 must be verified machine-side (pyin, per the SS12 `verify_c3syl_stimulus_f0.py` precedent).
- **Real-syllable anchors:** pitch-shifted real CV cuts (ground truth known), **registered caveat: shift artifacts** — added once the corpus-cut set exists; until then the @120 result is measured against the render's own 385 Hz ceiling (the 字辨 v1 caveat, carried forward).
- **Trial count:** **n ≥ 20 per register** is required for any PASS claim (this upgrades the 字辨 n=5/register caveat; 0.8 on n=5 is 4/5, too coarse to separate 0.8 from 0.6).

## 3. Pre-registered interpretation matrix (for the syllable-level suite runs; computed, not asserted)

| Observation | Reading | Consequence |
|:--|:--|:--|
| syl@120 ≥ 0.8 **AND** syl@385 ≥ 0.8 (n ≥ 20 both registers) | **SYLLABLE_LEVEL_PASS** — @120 sub-gate satisfied at syllable level | C1–C8 suite results carry production semantics at syllable level; no renderer work is warranted by @120 |
| syl@120 < 0.8 with syl@385 ≥ 0.8 | **REGISTER_RESIDUAL** — the register deficit survives coarticulation at scale | Fundamental low-F0 realization A/B becomes **warranted** (this re-opens the demoted F2 work as a candidate, with the 19→44 effect-comparison experiment as its first instrument — reopening 19→44 itself still needs its own DR) |
| syl@385 < 0.8 | **CHAIN_ISSUE_REGISTER_INDEPENDENT** | Diagnose the chain before interpreting the @120 column (same discipline as the 字辨 matrix and the be_385→a disposition) |
| Either register in 0.6–0.8 | directional | Expand trial count before concluding; no verdict |

**Per-vowel recovery is reported** in every run (the e/o pair remains the watch item from the anchor corroboration). Any PASS claim requires n ≥ 20 per register.

## 4. Relationship to C1–C8 (suite at syllable level)

The C1–C8 articulation suite runs at **syllable level with machine gates**; this DR defines what each gate **means for a CV syllable trajectory** rather than for an isolated phone (families per `DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_2026-10-03.md` §2.1, unchanged):

| ID | Syllable-level meaning | Gate |
|:--|:--|:--|
| C1 | vowel identity of the realized nucleus, via TransitionModel-v2 waveguide-derived formants vs registered targets (DR `DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md`) | d_id ≤ 0.8 |
| C2 | F0 realization along the CV trajectory (onset register held; aspiration regime map active) | suite |
| C3 | timing/duration: closure → release → vowel structure preserved | suite |
| C4 | F1/F2/F3 realization \|dF\| of the nucleus in coarticulated context | suite |
| C5 | H(f) spectral envelope of the full syllable | suite |
| C6 | transitions: closure→release→vowel continuity (TransitionModel v2) | suite |
| C7 | cross-F0 invariance: syllable identity stable 120 vs 385 Hz | suite |
| C8 | physical validity: NaN/clip/passivity on the whole utterance | suite |

**Human syllable identification** (the §3 matrix) remains the perceptual layer — **G1-P, non-blocking for production per EP-10**. Machine gates and the human syllable matrix are complementary evidence; neither silently substitutes for the other.

## 5. Boundaries

- **No bars moved** — 0.8 carries over to the syllable task unchanged; no other threshold is touched.
- **No which-real revival** — R1 stays REALISM_TASK / report-only.
- **Isolated-vowel @120 results stay REALISM_TASK / diagnostic** (0.4 / 0.6 as recorded); the task is retired from gate duty, its evidence preserved.
- **Single-listener claim bound** — all human syllable results remain directional (`claim_bound: single_listener_directional`) until a listener panel is declared.
- **This DR does NOT itself declare any pass** — it only fixes semantics; the verdict comes from the syllable-level suite runs under the §3 matrix.
- Geometry contract untouched: 19-node / B-spline → `GeometryAdapter` → 44-seg L3 (D6 frozen, D7 locked); the 19→44 effect-comparison experiment, when run, is diagnostic only.

## 6. Provenance

| Artifact | Role |
|:--|:--|
| This DR | @120 sub-gate semantics authority (syllable/字 level) |
| `DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_2026-10-03.md` | families A/B, C1–C8 definitions, C3_new semantic, bar 0.8 |
| `DSS_G1C_C3_120_Anchor_Diagnostic_2026-10-04.md` + `g1c_c3_120_anchor_score_out.json` (`8e0c3d5`) | REGISTER_TASK_SIDE evidence |
| `DSS_Syllable_Context_Identification_Diagnostic_2026-10-04.md` + 字辨 score evidence (`2e7b1cd`) | syllable-level confirmation (directional) |
| `g1c_c3syl_build.py` | stimulus construction path (reused) |
| README decision log 2026-10-05 | roadmap reorder sibling entry (option (a) demotion) |
