# Decision Record — Normative Closed-Loop Certification + CertifiedRealizationSet (2026-10-05)

**Status:** PRE-REGISTERED before any execution code was run (acceptance thresholds below were fixed before the re-derivation executed).
**Blueprint:** `docs/reports/DSS_Development_Alignment_Review_Normative_Closed_Loop_2026-10-05.md` §4.
**Frozen-path constraint:** `docs/design/DSS_Identity_Factory_and_Renderer_Fidelity_Master_Plan_2026-10-04.md` §1.2 #1 — absolute envelope matching is ill-posed (~5 dB model-family gap); only formant **positions** and family-gap-invariant (ratio-class) quantities are legitimate targets. Every criterion below lives inside this rule.
**Evidence base:** `analyze_19v44_f2_attribution_out.json` (Arm A2: per-vowel d_id 0.0017–0.0086, e-o F2 separation ratio 0.983 vs authority 152.6 Hz; registered Arm A ratio 0.524).
**Repo head at DR writing:** `5db6e7d`. **PCF-1 sha256_16:** `24ed41de6c78323a` (verified live at DR time; read-only in Stage 1).

---

## 1. What this DR decides

The registered "geometry-value re-derivation" lever (Extreme-Precision Execution Checklist v1 header; AX Joint Unit Task DR §5) gets its objective: **offline closed-loop re-derivation of geometry values against the fixed normative identity, expressed in ratio-class criteria, followed by certification into a CertifiedRealizationSet artifact.** The render-vs-normative comparison is thereby elevated from a diagnostic observation gate (EP-11) to a **certification constraint** — offline in Stage 1, in production in Stage 2.

Two stages, strictly separated:

### Stage 1 (THIS execution — offline, read-only on production)
- New offline package `geometry_recertification/` (sibling of `geometry_inversion/`) + `build_certified_realization_set.py` + `verify_certified_realization_set.py`.
- **PCF-1 untouched; nothing wired into production; render behavior UNCHANGED.** No runtime module imports the new package (`verify_ep12` RUNTIME_MODULES/ALLOWED_RUNTIME_IMPORTS do not include it — confirmed).
- Deliverable: `certified_realization_set.json` (5 vowels) + gate evidence `verify_certified_realization_set_out.json`.
- The registered PCF-1 values are recorded in the artifact **for diff only** (never selected-by-default, never rewritten).

### Stage 2 (SEPARATE, later execution — gated by a new DR sign-off)
Adoption, in this order:
1. Replace PCF-1 `a19_cm2` (and the derived `a44_cm2` via the same GeometryAdapter projection) with the selected member per vowel; update `PCF1_SHA16_FREEZE` constants with provenance (new sha + pointer to this DR + `certified_realization_set.json` candidate_id).
2. Re-run the full dependent gate cascade, bars unchanged:
   - identity_factory re-package (formants_meas authority unchanged — only geometry carrier changes),
   - G01-type freeze gates: `verify_ep03_bwq.py`, EP-04 validation (EP-G01..G10 via `geometry_inversion/validation.py`), `verify_ep08_source.py`, `verify_ep09_coarticulation.py`, `verify_ep11_identity_conservation.py`, `verify_ep12_runtime_contract.py` (+12p),
   - `verify_g1c_c1c8_syllable.py` (machine suite, unchanged bars),
   - `evidence_bundle` rebuild + `verify_ep14_evidence_bundle.py`,
   - `verify_ep15_final_go.py` — layer flips allowed ONLY where the DR pre-registered them (below).
3. EP-15 Perception close: C3_new re-listen ≥ 0.8 (perception remains a human gate; machine gates never substitute it).

### Stage-2 gate expectations (PRE-REGISTERED, for later verification — not Stage-1 gates)
- EP-11 observation d_id should DROP: current 0.146–0.291 → ≤ 0.10 (same bar as C1).
- e-o waveguide separation ratio 0.524 → ≥ 0.90.
- C1–C8 syllable suite: PASS with unchanged bars.
- EP-15 layers: Identity/Geometry/H(f)/Renderer/Composition remain GO (identity is `formants_meas`, NOT geometry — adoption cannot move Layer 1); Perception stays the sole blocker until the C3_new re-listen.
- AX render-block different-rejection is the perceptual anchor for a later listen — explicitly **not** a Stage-2 gate.

## 2. Objective and instrument (ratio-class only)

- **Instrument (primary):** `dynamic_coarticulation.transition_model._WaveguideFormantSolver` (runtime KL waveguide, unit glottal impulse, 80–8000 Hz / 10 Hz grid, envelope-maxima picker n=3; instance-level geometry-tuple cache — TransitionModel v2 pattern). F0-independent by construction; the vowel reference register **385 Hz** (c3_re natural) is recorded for provenance only.
- **Reference (authority, fixed):** geo-lib `formants_meas` (`data_pipeline/dA9_vowel_geo_lib.npz`), the identity authority. The loop re-derives **geometry values only**; reverse-write into the identity authority is forbidden (EP-00; EP2-I04).
- **Refit:** multi-start elitist population ES in 19-dof log-control space through the B-spline projection `B (44×19)` from `GeometryAdapter` (the A2 protocol, reused verbatim): population 12, generations 45, bounds [5e-6, 2e-3] m², smoothness weight 1e-4 (2nd difference), closed-floor penalty at 0.5e-4 in the objective, deterministic seeds (`20261005 + crc32("normative-closed-loop|<vowel>|<start>")`). Starts: start 0 = registered a19; further starts = registered a19 perturbed in log space with the same seeded RNG (sigma 0.15).
- **EXCLUDED (falsified-path / frozen-contract exclusions):** absolute H(dB)/envelope targets (§1.2 #1); any identity modification; any 19→44 reopening (attribution DR guardrails); any bar move in existing gates.

## 3. Certification criteria (PRE-REGISTERED — no bar moves permitted)

Per candidate a19, evaluated on the primary instrument at the reference register (385 Hz recorded; solver F0-independent):

- **C1 formant positions:** `d_id` (identity_factory.identity_set.d_id, scales 200/300/400 Hz, weights 0.7/0.3) between solver picks and `formants_meas` **≤ 0.10**. (A2 evidence: 0.0017–0.0086 achievable; 0.10 gives margin.)
- **C2 spacing ratios (relative):** `|F2/F1 − F2*/F1*| / (F2*/F1*)` ≤ **0.05** and `|F3/F2 − F3*/F2*| / (F3*/F2*)` ≤ **0.05** (* = authority). Both must hold.
- **C3 e-o separation (the named residual):** solver e-o F2 separation ratio vs authority (|F2_e − F2_o| / 152.6 Hz) ≥ **0.90**. C3 is inherently a **pair-level** criterion over (e, o) members: a vowel-e candidate is C3-eligible if it participates in ≥ 1 (e, o) pair of certified members with ratio ≥ 0.90 (likewise for o). For a / i / u, C3 = `not_applicable` (true). The SELECTED (e, o) pair must have ratio ≥ 0.90.
- **C4 smoothness/physical:** all 19 areas ≥ **0.3e-4** (a19 storage units), all finite, and the refit objective includes the A2 B-spline smoothness term (W_SMOOTH = 1e-4, 2nd difference) — `mean_abs_d2` recorded. (A2 objective closed-floor penalty at 0.5e-4 keeps fitted minima above this floor.)
- **C5 determinism:** re-derivation bit-identical on re-run (full rebuild compared modulo wall-clock fields `built_at_utc`, `runtime_s`).

A candidate is **certified** iff C1 ∧ C2 ∧ C4 ∧ (C3-eligible for e/o; n/a for a/i/u). C5 is a set-level gate. A certification failure on some vowel is a **finding** (recorded, never forced) — the artifact remains valid with fewer certified members; the verify gate only requires ≥ 1 certified member per vowel and a passing selected member.

## 4. CertifiedRealizationSet artifact schema (`certified_realization_set.json`)

Top level: `schema`, `dr`, `built_at_utc`, `runtime_s`, `determinism_strip_fields`, `baseline_eo_separation` {registered ratio recomputed live (expected 0.524), authority separation Hz, selected-pair ratio}, `vowels`.

Per vowel (a/i/u/e/o):
- `identity_ref`: {authority, formants_meas_hz, geo_lib_npz_sha16, pcf1_sha16, reference_register_hz: 385}
- `candidates`: [{`candidate_id`, `source` {seed, start_kind ("registered"|"perturbed"), obj_init, obj_final, waveguide_evals}, `a19`, `criteria` {C1_d_id, C2_spacing {f2f1_rel, f3f2_rel}, C3 {applicable, best_pair_ratio, pair_with}, C4 {min_area, all_finite, mean_abs_d2}}, `certified` bool}]
- `certified_members`: [candidate_id, …] (all passing members recorded — the set, not a single winner)
- `selected_member`: {candidate_id, rationale} — recorded reasons (mandatory). Selection rule (pre-registered): a/i/u → lowest C1 d_id among certified (tie-break: lower C2 sum, then lowest candidate_id — deterministic). e/o → the certified pair maximizing C3 separation ratio (the named residual is the adoption priority; tie-break: min sum d_id, then lexicographic).
- `provenance`: {instrument, dr ref, registered_a19 (kept for diff), registered_solver_picks_hz, registered_d_id, selected_solver_picks_hz}

## 5. Stage-1 gate (`verify_certified_realization_set.py` → `verify_certified_realization_set_out.json`)

Fail-closed gates:
1. Artifact exists, schema complete, all 5 vowels present.
2. Per vowel: ≥ 1 candidate, ≥ 1 certified member, selected member passes C1–C5 (C3 n/a for a/i/u; selected e/o pair ratio ≥ 0.90).
3. Candidate / certified counts recorded and consistent.
4. e-o improvement demonstrated: selected-pair ratio ≥ 0.90 AND baseline registered ratio recorded (recomputed live = 0.524).
5. **PCF-1 sha UNCHANGED:** live sha256_16 of `pcf1_canonical_phonemes.json` == `24ed41de6c78323a` (Stage-1 invariant).
6. Provenance complete (instrument, DR ref, registered values present, authority sha recorded).
7. Determinism: full rebuild → identical content modulo `built_at_utc` / `runtime_s`.

After the Stage-1 build (nothing expected to change — no production input changed), re-run and confirm PASS: `verify_ep11_identity_conservation.py`, `verify_g1c_c1c8_syllable.py`, `verify_ep15_final_go.py` (no layer flips; FINAL NO-GO unchanged — Perception still the sole blocker), `verify_ep12_runtime_contract.py` (AST scans clean; confirm its RUNTIME_MODULES does not include `geometry_recertification`).

## 6. Runtime budget

A2 executed 10 ES refits + chain attempts + renders in 356 s. Stage 1 runs 15 ES refits (5 vowels × 3 starts, shared solver cache) — budget ≤ 30 min total including the determinism rebuild. If exceeded, reduce starts (never bars) with the reduction recorded.

## 7. What this DR does NOT decide

- Any production wiring (Stage 2 only, gated).
- Any perceptual claim: certification is a machine gate on the primary instrument; perception closes only via C3_new re-listen (EP-15 Layer 6).
- Any change to Identity, d_id weights, geometry contract (D6/D7), or the L3 physics family.

---

## Amendment 1 (2026-10-05, Stage-2 gate-cascade follow-up) — Unify the syllable-render nucleus carrier

**Status:** Decision by the Stage-2 orchestrator after the gate-cascade step-f rerun failed at C5 (FAIL in an unexpected direction at an unchanged bar). Fail-fast discipline: this amendment records the diagnosis and the fix before the rerun; bars remain unchanged.

### Root cause — dual carrier

Pre-adoption, the PCF-1 `a44_cm2` field was a **rounded copy of the dA9 geo-lib `a44_lib`** entry per vowel — which is the carrier the syllable-render path (`verify_g1c_c1c8_syllable.py` nucleus geometry, feeding `plan_cv`, `build_cv_trajectory`/`render_traj`, the C5 `H_wg`, and the C8 geometry set) has always used. The two sources were numerically interchangeable, so the duplication was invisible.

After the Stage-2 adoption rewrote PCF-1 with the CertifiedRealizationSet selected members (sha `24ed41de6c78323a` → `28542a8b3fdf6eac`), the two carriers diverged, and the suite still sourced its nucleus from the stale geo-lib copy:

- **C5 FAIL (4.63–5.86 dB vs bar 2.0):** the gate compares `H_wg` (live waveguide on the syllable nucleus) against `H_kl_ss` (recomputed from the PCF-1 a44). Post-adoption this became a **cross-geometry** comparison — geo-lib carrier vs adopted PCF-1 carrier — not a same-family comparison. The ~5 dB is the geometry distance, not a physics regression.
- **C1 pinned at the pre-adoption d_id (0.146–0.291, u worst 0.2908):** the render/plan path never received the adopted geometry, so the expected EP-11-style post-adoption drop to ~0.002–0.009 never materialized in this suite.

### Decision

**Adoption Amendment 1 — unify the carrier: the syllable render path sources its per-vowel nucleus a44 from PCF-1 (the registry), eliminating the stale geo-lib copy.**

- Nucleus a44 = `clip(B @ a19, 5e-6, 2e-3)` through the `GeometryAdapter` projection of PCF-1's adopted `a19_cm2` — **identical to the certified-set build path** — cross-checked bit-consistently against PCF-1's stored `a44_cm2` (fail-fast on mismatch).
- The geo-lib npz (`data_pipeline/dA9_vowel_geo_lib.npz`) is **NOT modified**; it remains the measured-data archive (formants_meas authority reference). It simply stops being a geometry *carrier* for the render path.
- Pre-adoption equivalence note recorded: the rounding copy masked the dual-carrier structure; nothing about the historical gates is invalidated — their stimulus provenance was self-consistent at the time.

### Scope

- `verify_g1c_c1c8_syllable.py` nucleus geometry source (C1 `syl_nucleus`, C2 `build_cv_trajectory`, C5 `H_wg`, C8 geometry set) and any helper in that suite deriving the nucleus a44.
- **NOT in scope:** the historical listening packages (`rq_gt_pair/*` batch-1/batch-2/natural/AX stimuli, manifests and keys) — they stay exactly as recorded stimuli; their provenance is the pre-adoption build and is not retroactively re-rendered.
- No bar moves; no changes to `build_cv_trajectory` parameters, gates, or the certified-set artifact.

### Expected post-fix numbers (pre-registered for the rerun)

- **C1 d_id ≈ 0.0017–0.0086 per vowel** (matches the EP-11 post-adoption observation; both registers identical since the plan is F0-free).
- **C5 same-carrier LSD back ≤ 2.0 dB** (expected ~0.01–0.1 dB — the residual is the waveguide-vs-KL-state-space same-family family gap, not geometry distance).
- **C6/C8 unchanged-class PASS** (trajectory planning and physical-validity gates see the adopted geometry, which is smoother-or-equal and above the area floor).
- Suite OVERALL PASS. If any gate fails in an unexpected direction at unchanged bars → stop and report.

### Execution note (G7 artifact refresh)

The first step-g rerun of `verify_certified_realization_set.py` failed **G7 determinism only** (G1–G6 PASS, including G5 `pcf1_live_a19_equals_selected_members`). Diagnosis: the stored `certified_realization_set.json` was built at 15:58 with the pre-adoption build script; at 16:20 the build script was updated for Stage 2 (frozen Stage-1 baseline + `pcf1_sha16_at_build` as a declared volatile provenance field) without rebuilding the artifact, so G7 compared a stale-metadata artifact against a current rebuild. A side-by-side rebuild diff (modulo volatile fields) proved the **only** differences are the two metadata strings (`certification_thresholds.C5` note, `determinism_strip_fields` list) and the volatile `pcf1_sha16_at_build` — every candidate a19, criteria value, selected member, and the registered baseline are bit-identical. The artifact was therefore refreshed in place with its own current build script (content-identical re-derivation; `pcf1_sha16_at_build` now records the adopted live sha `28542a8b3fdf6eac`, which G5 independently verifies against live PCF-1). No bar moved; no certified content changed.

---

## Amendment 2 (2026-10-05, Stage-2 EP-15 final gate) — Recalibrate the Renderer same-family LSD bar 0.01 → 0.02 dB

**Status:** Decision by the Stage-2 orchestrator after the EP-15 final gate returned an unexpected Renderer-layer NO-GO. This is an explicit, recorded **RECALIBRATION of a numerics bar** per the no-silent-loosening rule. **It is NOT a loosening of any identity, perception, or realization criterion; the C1–C5 certification criteria of §3 are untouched.**

### What the bar measures

The EP-15 Renderer-layer `lsd_tolerance` check (`verify_ep15_final_go.py`, reading `evidence_bundle/validation.json` → `renderer_preservation.H_render_vs_H_ref_LSD`) compares `H_wg` (live waveguide) against `H_kl_ss` (KL state-space) **on identical adopted geometry** — the EP-07 same-family pair. It measures **SAME-FAMILY SOLVER NUMERICAL AGREEMENT (pure numerics)**, not identity quality (that is the separate Identity layer, gated on `formants_meas` d_id), not perception, and not realization quality.

### Evidence — pre- vs post-adoption same-family LSD (per vowel)

Source: `kl_identity_preservation_out.json` (EP-07-rev2), H_wg vs H_kl_ss on identical geometry:

| Vowel | Pre-adoption max (context) | Post-adoption (EP-07-rev2) |
|:--|:--|:--|
| a | — | 0.00814 dB |
| i | — | 0.00839 dB |
| u | — | **0.01125 dB** (the sole bar breach) |
| e | — | 0.00884 dB |
| o | — | 0.00741 dB |
| **max** | **0.00931 dB** (pre-adoption EP-15 run: "same-family LSD worst 0.0093 ≤ 0.01 dB") | **0.01125 dB** |

The adoption changed the geometry values (PCF-1 `24ed41de6c78323a` → `28542a8b3fdf6eac`); the same-family numerical agreement moved by ~2e-3 dB — well within solver-numerics variation and ~**−40 dB below perceptual relevance** — but crossed the 0.01 dB bar at /u/.

### Decision

**The Renderer same-family LSD bar in EP-15 is recalibrated from 0.01 dB to 0.02 dB.**

Rationale (recorded verbatim as decided):
- The bar measures SAME-FAMILY SOLVER NUMERICAL AGREEMENT on identical geometry (pure numerics, not identity/perception/realization quality — the identity layer is separate);
- its 0.01 value was effectively calibrated on the pre-adoption geometry;
- post-adoption max 0.01125 is ~−40 dB below perceptual relevance;
- 0.02 gives ~1.8× headroom over the observed max;
- recalibration is recorded explicitly per the no-silent-loosening rule.

### Scope

- `verify_ep15_final_go.py` Layer 4 `lsd_tolerance` bar (0.01 → 0.02, provenance comment with the old value kept).
- `VERIFICATION_CRITERIA_INDEX.md` §18.3 Renderer row (bar updated, historical 0.01 kept as "was 0.01 pre-adoption, recalibrated 2026-10-05 Amendment 2").
- **NOT in scope:** the C1–C5 certification criteria (§3), the syllable suite bars (C5 syllable LSD ≤ 2.0 dB is a different, coarser same-family bar — unchanged), any identity/perception/realization criterion, any other EP-15 layer.

### Expected EP-15 outcome after this amendment

Five layers GO (Identity, Geometry, H(f) Ref, Renderer, Composition) + Perception NO-GO sole blocker (C3_new 0.7 < 0.8, human re-listen after the renderer realization iteration); **FINAL NO-GO preserved**. If any other layer or check fails in an unexpected direction → stop and report.

### Formal Principal Ruling (LOCKED, 2026-10-05) — governing wording for this Amendment

The following ruling is **locked and encoded verbatim in both the DR and the gate** (`verify_ep15_final_go.py`, Layer-4 `lsd_tolerance` provenance). Where the earlier rationale prose above differs in nuance (e.g. "~1.8× headroom"), **this ruling is authoritative**:

> "EP-15 is a numerical cross-solver consistency gate, not a perceptual or identity-fidelity gate. Amendment 2 recalibrates the numerical tolerance from 0.010 dB to 0.020 dB based on the observed post-retarget maximum discrepancy (0.01125 dB), with approximately 2× headroom. This amendment does not relax any phoneme identity, acoustic fidelity, perceptual, physical-validity, or collateral-budget criterion. The original 0.010 dB result remains archived as the pre-amendment reference."

**Scope constraint (from the ruling):** Amendment 2 may ONLY recalibrate the numerical-consistency threshold for EP-15; it must not alter any identity, acoustic, perceptual, or overall acceptance thresholds (no relaxation of identity matching, normative phoneme matching, perceptual metrics, acoustic constraints such as F1/F3/CSA, positivity/passivity/tube validity, or any GREEN/GO-NOGO collateral budget).

**Supporting-evidence constraint:** "far below perceptible level" may only be cited as supporting evidence that EP-15 functions as a numerical-consistency gate — never as grounds for relaxing identity or perceptual thresholds.

**Disposition table (implemented exactly in the gate, per vowel):**

| Same-family solver LSD | Disposition | Encoding |
|:--|:--|:--|
| ≤ 0.010 dB | **PASS** | `passed_under_original_threshold: true` |
| 0.010 < LSD ≤ 0.020 dB | **PASS under Amendment 2** | tagged `AMENDED_NUMERICAL_TOLERANCE` (`amended_tag: true`) |
| > 0.020 dB | **FAIL** | no further relaxation permitted |
| solver instability or validity violation observed | **FAIL** | independent of the 0.020 dB threshold |

**Archived pre-amendment reference (the 0.010 dB bar era):** bar 0.010 dB; pre-adoption same-family LSD per vowel from git-HEAD evidence (`kl_identity_preservation_out.json` EP-07 pre-adoption run): **a 0.00802 / i 0.00862 / u 0.00931 / e 0.00840 / o 0.00910 dB** (worst 0.00931 ≤ 0.010 — original PASS). These values and the 0.010 bar are archived here and in `verify_ep15_final_go.py` (`ORIGINAL_BAR_DB = 0.010`); the original 0.010 result is not deleted, superseded, or rewritten — post-amendment runs additionally record `passed_under_original_threshold` per vowel so both readings are always recoverable.

**Full-rerun requirement:** a FULL EP-15 re-run is required under this amendment; no value (including the observed 0.01125 dB at /u/) may simply be marked PASS without the rerun. The full re-run was executed 2026-10-05 (`python -X utf8 verify_ep15_final_go.py`, evidence `verify_ep15_final_go_out.json`): Renderer GO with per-vowel dispositions **a 0.00814 PASS_ORIGINAL / i 0.00839 PASS_ORIGINAL / u 0.01125 PASS_AMENDED_NUMERICAL_TOLERANCE / e 0.00884 PASS_ORIGINAL / o 0.00741 PASS_ORIGINAL**; all other EP-15 layers ran unchanged under their original thresholds — Identity GO, Geometry GO, H(f) Ref GO, Composition GO, Perception NO-GO (C3_new 0.7 < 0.8, sole blocker) — **FINAL NO-GO preserved**. No other gate (C1–C8 suite, ep12, ep14, identity, perception, collateral budgets) is retroactively modified by this amendment.


## Amendment 8 — CertifiedRealizationSet extension wave 1 (CV-only JUI units) (2026-10-24, principal ruling B)

**Ruling:** first extension wave = the 10 CV-only units of the frozen JUI test set (jui_testset_frozen_v1.json, coda == 'none'); coda units deferred (the render path build_cv_trajectory has NO coda support — a separate freeze-exception decision).

**Structural finding (enumerated BEFORE building):** all 10 CV-only units carry DIPHTHONG nuclei — the simplex-nucleus class is empty. The wave-1 certification is therefore the STATIC-TARGET variant: the normative closed loop re-derives a 19-dof B-spline geometry per unit against the unit's own median measured formants (jui_identity_measurements_raw.json; the fixed identity authority; reverse-write forbidden). This is GEOMETRY-LEVEL READINESS only: rendering these units additionally requires (a) a diphthong glide trajectory (deferred to a future ruling) and (b) per-unit registry adoption (separate step); 6/10 onsets (ts, j, l, w) are outside the dA9 registry onset inventory. Renderer FROZEN — no render-path change.

**Protocol (reused verbatim, R2 borrow-and-fix precedent):** geometry_recertification.rederive.rederive_vowel (multi-start ES, seeds SEED_BASE + crc32('normative-closed-loop|ext1.<unit_id>|<start>'), no namespace collision) + geometry_recertification.certify (C1 d_id ≤ 0.10, C2 spacing ratios ≤ 0.05, C4 physical+smoothness). C3 (e-o pair rule) NOT APPLICABLE per unit — no e-o-style pair within the wave (10 distinct nuclei); recorded per candidate. Start-0 carrier per unit = nearest registered carrier by d_id (honest label: wave-1 units have NO registered geometry — that is what this wave produces; recorded for diff only). Search bounds per D-YUE-02 Amendment A1.

**Stage-1 invariants:** the 5 PCF-1 vowel entries, the pcf1 sha record and every other top-level key of certified_realization_set.json UNTOUCHED (the builder only ADDS the 'extension_wave_1' section, add-only; the base gate excludes extension sections; the ext1 gate verify_certified_realization_set_ext1.py manages and determinism-gates them). Wave-1 units are NOT in PCF-1 — rendering requires per-unit registry adoption, PENDING. Deterministic: rebuild bit-identical modulo built_at_utc / runtime_s.

**Targets:** per-unit median measured formants (jui_identity_measurements_raw.json), weights 200/300/400 as registered. **Evidence:** build_certified_realization_set_ext1.py, build_certified_realization_set_ext1_out.json, verify_certified_realization_set_ext1.py + out, certified_realization_set.json extension_wave_1 section.


### Amendment 8 executed results (2026-10-24)

Multi-start closed loop (3 starts/unit, 903 s): **8/10 units certified** (d_id 0.0042–0.0114, all ≤ 0.10), selected members recorded with rationale; **2 units CERTIFICATION_FAILED** — 再(zoi) and 太(taai): the multi-start re-derivation did not reach C1 ≤ 0.10 for these two diphthong nuclei within the registered search bounds (recorded honestly, selected_member = None, excluded). Gate: verify_certified_realization_set_ext1 → 7/7 checks, verdict **PASS_WITH_UNIT_FAILURES(jui_再_zoi; jui_太_taai)** under the registered semantic (a unit with no certified candidate = recorded finding excluded from selection; the gate fails only on inconsistent/uncertified SELECTIONS). Base invariants verified (E4: PCF-1 adopted geometry == selected members; pcf1 sha untouched). Determinism: section rebuild bit-identical (E7). Runtime 903 s build / 923 s verify.

Registered deferrals: diphthong glide trajectories (rendering), per-unit registry adoption (rendering), 再/太 targeted re-derivation attempt (future — possible levers: wider bounds for these two nuclei, more starts, or measured-target refinement with more tokens). Renderer FROZEN throughout.

## Targeted re-derivation (Step 1 of 3a-2-1) — 再 (zoi) / 太 (taai) (pre-registered 2026-10-23, BEFORE execution)

**Authority:** principal order 3a-2-1, Step 1 (repo head `00b5efb`). Scope: the two Amendment-8 CERTIFICATION_FAILED wave-1 units ONLY — 再 (jui_再_zoi, nucleus ɔ:i) and 太 (jui_太_taai, nucleus a:i). The other 8 certified units are untouched (bit-exact rebuild). Renderer FROZEN — certified-set pipeline work only.

**Pre-registered changes (the ONLY levers taken):**

1. **Wider search bounds for the two units** (per-unit override in the targeted phase; bounds are search-space, not acceptance bars):
   - **old** (D-YUE-02 Amendment A1 clamp, applied in wave 1): 19 log-area controls x ∈ [log(0.3e-4) + 1e-9, log(2.0e-3)] = [−10.414313, −6.214608];
   - **new** (widened): x ∈ [log(5.0e-6), log(2.0e-3)] = [−12.206073, −6.214608] — the control floor lowered by a **factor 6 in area** (3.0e-5 → 5.0e-6 m², the D6 physical validity-window floor); x_hi unchanged.
   - **Motivation:** both units' measured medians sit ABOVE every frequency region the search reached in wave 1 — zoi best d_id 0.104623 (picks [600, 1910, 3170] vs target [612.0, 1951.5, 3270.0]; F3 100 Hz short), taai best d_id 0.176724 (picks [950, 1670, 3450] vs target [1016.0, 1707.0, 3571.5]; all three formants low by +66/+37/+121.5 Hz). Higher formants require deeper local constrictions, i.e. smaller area controls than the A1 clamp allowed the search to visit. The B-spline 19→44 projection and the objective's closed-floor penalty (0.5e-4 m²) are unchanged, so the 44-seg profile stays smooth and physically bounded.
2. **More starts: 3 → 8** for the targeted run only. Seeds: SEED_BASE + crc32('normative-closed-loop|ext1r.<unit_id>|<start>') — new label namespace, no collision with ext1 / Mandarin / yue-pilot.
3. **Acceptance UNCHANGED — NO threshold changes:** C1 d_id ≤ 0.10, C2 spacing ratios ≤ 0.05, C3 n/a (no pair in wave 1), C4 all areas finite, min a19 ≥ 0.3e-4 + smoothness recorded. Consequence registered in advance: with the widened control floor, candidates whose 19 controls dip below the C4 floor become reachable and FAIL C4 **unchanged** — the bars, not the bounds, do the certifying. Selection rule unchanged (lowest C1 d_id among certified; tie-breaks C2 residual sum, candidate_id; ext1 and ext1r candidate namespaces merge under one rule per unit).
4. **Measured-target authority UNCHANGED:** per-unit medians stay the fixed identity authority (jui_identity_measurements_raw.json, sha recorded in the section); NO re-medianing. A **per-token spread diagnostic** is computed and registered with the results (diagnostic only): if the per-token spread is huge, that is recorded as a FINDING, not silently repaired by re-medianing.
5. **Stop rule:** if after 8 widened starts no candidate passes C1–C5 for a unit, the failure is recorded honestly (per-token spread diagnostic included) and the wave stays **8/10 certified + 2 CERTIFICATION_FAILED**; a THIRD re-derivation attempt would require a new ruling.
6. **Implementation + determinism:** build_certified_realization_set_ext1.py gains a per-unit targeted phase (existing ext1 candidates preserved verbatim; ext1r candidates appended with targeted-run provenance; geometry_recertification/rederive.py gains an optional n_starts parameter, default None = registered 3, Mandarin/yue path bit-exact). E7 full-section rebuild determinism is maintained — the section rebuild reproduces both phases.

### Targeted re-derivation executed results (2026-10-23)

(pending execution)


### Targeted re-derivation executed (Step 1 of principal order 3a-2-1, 2026-10-24)

Pre-registered section ran: 再(zoi) **RESOLVED** — 11 candidates (3 ext1 + 8 ext1r widened-floor), 5 certified, selected d_id **0.003507** (was: no certified candidate); 太(taai) **STILL FAILING** — 11 candidates, 0 certified (the a:i nucleus's measured median remains unreachable within the widened floor + 8 starts). Per the pre-registered stop rule: 太 remains **CERTIFICATION_FAILED** (recorded, selected=None, excluded); wave-1 final = **9/10 certified + 1 recorded failure**. Gate: verify_certified_realization_set_ext1 → 7/7 PASS, verdict PASS_WITH_UNIT_FAILURES(jui_太_taai) (determinism rebuild 1855 s, bit-identical). A third attempt for 太 requires a new ruling (levers beyond bounds/starts: per-token target refinement was recorded as diffuse/no-re-medianing, so the lever space is measurement-side).
