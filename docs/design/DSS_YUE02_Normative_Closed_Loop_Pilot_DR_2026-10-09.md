# Decision Record — D-YUE-02: Yue Normative Closed-Loop Certification Pilot (2026-10-09)

**Status:** PRE-REGISTERED before any execution code was run (acceptance thresholds below were fixed before the pilot executed).
**Parent architecture:** `docs/design/DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md` (EP-00, ADOPTED freeze) + `docs/design/DSS_Identity_Factory_and_Renderer_Fidelity_Master_Plan_2026-10-04.md` (rev 3, GO WITH AMENDMENTS).
**Protocol authority (reused verbatim):** `docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md` §2/§3/§4 (the executed Mandarin normative closed loop; e–o F2 ratio 0.524→0.9827).
**Preceding decision:** D-YUE-01 (README decision log, 2026-10-09) — PolyU CLC = yue normative identity authority v1 (`polyu_clc_reference_yue_v1`).
**Working-mode authority:** `docs/external_evidence/DSS_External_Evidence_Strategy_2026-10-09.md` (ADOPTED) + `docs/design/Alignment Report G1–G4 Admission Criteria vs Project Architecture.md` (ALIGNED).

**Frozen read-only baselines at DR time (live sha256_16, verified):**

| Artifact | sha256_16 | Invariant |
|:--|:--|:--|
| `pcf1_canonical_phonemes.json` (Mandarin PCF-1) | `28542a8b3fdf6eac` | never modified by this DR |
| `pcf1_cantonese_ext.json` (OE/YU posture blends) | `50c24fd6d5546851` | never modified by this DR (Stage-1 only) |
| `data_pipeline/yue_identity_registry.json` (yue v1.0) | `e787dd9ef39bb074` | never modified — the yue identity authority |

---

## 1. What this DR decides

**Yue enters the Extreme-Precision mainline.** The two-phase identity architecture (identity = fixed normative measurement; closed-loop re-derives the geometry carrier; renderer realizes, never redefines — EP-00 directional law, Master Plan Pillar A/B) has been executed once for Mandarin (Normative Closed-Loop Certification DR, 2026-10-05). This DR extends the **same protocol** to the Cantonese (yue) track, starting with a **pilot on the front-mid pair (oe, e)** — the yue analogue of the Mandarin e–o named residual.

The yue identity registry (D-YUE-01) is measurement-only: PolyU prototypes (F1/F2/F3 medians) with **no geometry carrier, no factory provenance chain, no certified realization**. The T3-r3 lyric render consumes static `verify_b_b04` archetype postures — ad-hoc carriers outside the DEFINE→…→CERTIFY loop. This DR closes that gap for the pilot pair, offline, without touching production.

### External-evidence classification (per External Evidence Strategy §2)

| Item | Class | Rationale |
|:--|:--|:--|
| Closed-loop re-derivation protocol (multi-start ES, 19-DOF B-spline, waveguide instrument) | **R2 — borrow and fix** | Mature in-repo solution (executed Mandarin DR, G1–G7 PASS, e–o 0.524→0.9827); transplant with minimal difference = authority swap (geo-lib formants_meas → PolyU yue prototypes); do not reinvent |
| C1–C5 certification criteria (ratio-class) | **R1 — direct reuse** | Bars unchanged (d_id ≤ 0.10, spacing ≤ 0.05, pair ratio ≥ 0.90, area floor, determinism); pre-registered here as in the Mandarin DR |
| Pilot scope (2 vowels, not 7) | **Minimal validation** (Strategy §2 critical note) | Validate only the highest-transfer-risk item first: does the PolyU authority + ext-blend start carrier produce certifiable yue geometry? Full 7-vowel coverage is WP-A7 sequenced work, not this pilot |

### G1–G4 admission mapping (per Alignment Report §10)

| Gate | How this pilot honors it |
|:--|:--|
| **G1 identity invariance** | PolyU prototypes (yue registry) are the FIXED authority; reverse-write forbidden (EP-00/EP2-I04); registry sha pinned read-only; the loop re-derives geometry carrier only |
| **G2 layered traceability** | Artifact separates `identity_ref` (PolyU) / `registered carrier` (start-0, for diff) / `certified members`; any perceptual miss decomposes into identity-construction vs realization fault by the contract layer |
| **G3 specification-comparison verifiability** | Verification = d_id + C1–C5 ratio-class machine gates on the waveguide instrument; no naturalness or listening claim; perception stays a separate human gate |
| **G4 gains must not violate constraints** | Stage-1 offline only: nothing wired into production, render behavior unchanged, Mandarin PCF-1 / yue registry / ext file all sha-pinned read-only; pilot changes no renderer, no D6/D7, no PHN_DIM |

---

## 2. Scope and instrument

### Stage-1 (THIS execution — offline, read-only on production)

- New builder `build_yue_certified_realization_set.py` + gate `verify_yue_certified_realization_set.py` (sibling pattern of the Mandarin pair; reuses `geometry_recertification.rederive` / `.certify` **verbatim**).
- Pilot vowels: **oe (named pilot) + e (companion)** — the yue front-mid pair. Authority separation |F2_e − F2_oe| computed live from the registry (= 280.50 Hz at DR time).
- **Nothing wired into production; render behavior UNCHANGED; yue registry / PCF-1 / pcf1_cantonese_ext all untouched.**
- Deliverable: `yue_certified_realization_set_pilot.json` + gate evidence `verify_yue_certified_realization_set_out.json`.

### Stage-2 (NOT decided here — separate, later, gated by its own DR)

Adoption of the selected members into a yue geometry-carrier layer (e.g. yue PCF package or registry extension) + full dependent gate cascade + lyric-render carrier unification (mirror of Mandarin Amendment 1). This DR does **not** authorize any production wiring.

---

## 3. Protocol (reused verbatim from the Mandarin DR §2; only the authority and start carriers differ)

- **Instrument:** `dynamic_coarticulation.transition_model._WaveguideFormantSolver` (runtime KL waveguide, unit glottal impulse, 80–8000 Hz / 10 Hz grid, envelope-maxima picker n=3; F0-independent by construction; register 385 Hz recorded for provenance only).
- **Refit:** multi-start elitist population ES in 19-dof log-control space through the B-spline projection `B (44×19)` from `GeometryAdapter` — population 12, generations 45, bounds [5e-6, 2e-3] m², smoothness weight 1e-4 (2nd difference), closed-floor penalty at 0.5e-4, 3 starts (start 0 = carrier below; starts 1–2 = log-space perturbation σ=0.15).
- **Seeds:** `SEED_BASE(20261005) + crc32("normative-closed-loop|<label>|<start>")` with yue-namespaced labels `"yue.oe"` / `"yue.e"` (no seed collision with the Mandarin runs; module untouched).
- **Objective:** rel-squared formant error vs PolyU prototype (F1, F2, F3) + smoothness + closed-floor penalty. Absolute H(dB)/envelope targets stay excluded (Master Plan §1.2 #1).

### Start-0 carriers (honest labels — yue has NO registered geometry; that is what the pilot produces)

| Vowel | Start-0 a19 source | Start kind label |
|:--|:--|:--|
| oe | `pcf1_cantonese_ext.json` OE component (the 0.5·e+0.5·o posture blend the T3-r3 render consumes) | `ext_blend` |
| e | Mandarin PCF-1 adopted `e` a19 (nearest in-repo carrier prior; NOT a yue registration) | `pcf1_prior` |

Registered-baseline solver picks (start-0 carriers through the instrument) are recomputed live and recorded **for diff only** — the improvement demonstration.

---

## 4. Certification criteria (PRE-REGISTERED — bars identical to the Mandarin DR §3; no bar moves)

Per candidate a19, evaluated on the primary instrument:

- **C1 formant positions:** `d_id` (identity_factory.identity_set.d_id, scales 200/300/400 Hz, weights 0.7/0.3) between solver picks and PolyU prototype **≤ 0.10**.
- **C2 spacing ratios:** `|F2/F1 − F2*/F1*| / (F2*/F1*)` ≤ **0.05** and `|F3/F2 − F3*/F2*| / (F3*/F2*)` ≤ **0.05** (* = PolyU prototype). Both must hold.
- **C3 pair separation (the yue named residual — oe vs e):** solver |F2_oe − F2_e| / authority separation (280.50 Hz live) ≥ **0.90**. Pair-level criterion: a candidate is C3-eligible iff it participates in ≥ 1 certified (oe, e) pair with ratio ≥ 0.90. The SELECTED pair must have ratio ≥ 0.90.
- **C4 smoothness/physical:** all 19 areas ≥ **0.3e-4** (storage units), all finite; `mean_abs_d2` recorded.
- **C5 determinism:** full rebuild bit-identical modulo `built_at_utc` / `runtime_s`.

A candidate is **certified** iff C1 ∧ C2 ∧ C4 ∧ C3-eligible. C5 is set-level. A certification failure on either vowel is a **finding** (recorded, never forced); the gate requires ≥ 1 certified member per vowel and a passing selected pair.

**Selection rule (pre-registered):** the certified (oe, e) pair maximizing C3 separation ratio (tie-break: min sum d_id, then lexicographic candidate_id).

**No expected-baseline pin:** unlike the Mandarin G4 (which pinned the known 0.524), this first-run pilot records the registered-baseline ratio live only (nothing to pin against); the improvement gate is selected-pair ratio ≥ 0.90.

---

## 5. Stage-1 gate (`verify_yue_certified_realization_set.py` → `verify_yue_certified_realization_set_out.json`)

Fail-closed gates:

1. **G1** artifact exists, schema complete, both vowels (oe, e) present, DR ref matches.
2. **G2** per vowel: ≥ 1 candidate, ≥ 1 certified member, selected member passes C1–C5; selected (oe, e) pair ratio ≥ 0.90 and names the two selected candidates.
3. **G3** candidate / certified counts recorded and consistent; rationales present.
4. **G4** pair improvement: baseline ratio recorded live (not None) AND selected pair ratio ≥ 0.90.
5. **G5** Stage-1 read-only invariants: live sha256_16 of yue registry == `e787dd9ef39bb074`, `pcf1_cantonese_ext.json` == `50c24fd6d5546851`, Mandarin PCF-1 == `28542a8b3fdf6eac` (all three unchanged since DR time).
6. **G6** provenance complete (instrument, DR ref, registered carriers + live baseline picks + registered d_id, authority).
7. **G7** determinism: full rebuild identical modulo declared strip fields.

After the Stage-1 build, re-run and confirm unchanged: `verify_pcf1_ext_yue.py` (extension gate, 11/11) and `verify_yue_p1.py` (YUE-P1, 12/12) — the pilot must not disturb either.

---

## 6. Runtime budget

2 vowels × 3 starts = 6 ES refits (shared solver cache) + determinism rebuild ≈ 12 refit-equivalents. Mandarin: 15 refits ≈ 356 s → budget **≤ 15 min** total including rebuild. If exceeded, reduce starts (never bars) with the reduction recorded.

---

## 7. What this DR does NOT decide

- Any production wiring, registry adoption, or render-path change (Stage 2 only, separate DR).
- Any perceptual claim (certification is a machine gate; perception stays a human gate per EP-15 / C3_new).
- Any change to the yue identity authority (PolyU prototypes stay the fixed norm — reverse-write forbidden).
- Any Mandarin mainline item (PCF-1, certified_realization_set, EP-15, C3_new audit — all untouched).
- Full yue 7-vowel coverage (WP-A7 sequenced work; this is the pilot pair only).
- Any renderer change (renderer FROZEN by the 2026-10-05 principal ruling; third-party constraint: do not parallel-launch B2/B3/B4/B5 with factory-side work).

---

## 8. Decision

| | |
|:--|:--|
| **Yue mainline entry** | **PILOT AUTHORIZED (Stage-1 offline)** |
| **Protocol** | Reuse Mandarin normative closed-loop verbatim (R2 borrow-and-fix) |
| **Pilot scope** | (oe, e) pair; PolyU authority; ext-blend / pcf1-prior start carriers |
| **Bars** | C1 ≤ 0.10 · C2 ≤ 0.05 · C3 ≥ 0.90 · C4 floor · C5 determinism (identical to Mandarin) |
| **Next executable step** | Run `build_yue_certified_realization_set.py` then `verify_yue_certified_realization_set.py` |
| **Stage-2** | NOT decided — adoption + carrier unification requires its own DR sign-off |

---

## 9. Amendment A1 (2026-10-09, between Stage-1a and Stage-1b — bars unchanged)

**Stage-1a finding (kept as negative evidence):** first execution with the
verbatim Mandarin search bounds (log-control clamp [5e-6, 2e-3], D6
validity floor) produced **0/6 certified** — not because the PolyU targets
were unreachable, but because C4 (min a19 area ≥ 0.3e-4) rejected every
oe candidate (min areas 3.46e-6 / 5.49e-6 / 8.74e-6, all below the 0.3e-4
floor) and one e candidate (2.55e-5). The ES objective (rel-squared
formant error) had driven the front constriction of the [œ]/[ɛ] tract
toward the D6 floor to hit the higher PolyU F2 targets — a search-space /
certification-bar mismatch, **not** an authority problem: C1/C2 already
passed with large margin (d_id 0.007–0.011; spacing residuals
0.1–0.8 % vs 5 % bar). Evidence:
`DSS_project/yue_certified_realization_set_pilot_s1a_c4_finding.json`
(registered-baseline ratio live 2.78, reg_d_id oe 1.029 / e 0.538 —
the ext-blend / pcf1-prior carriers do not realize the PolyU pair).

**Probe (A1 rationale):** re-running the same ES with the projection floor
raised to the C4 bar (0.3e-4) certifies oe at d_id 0.0086 (picks
660/1590/2670 vs 656.2/1593.5/2672.5), e at 0.0131 / 0.0072, pair ratio
**0.998 ≥ 0.90**. The bar is reachable inside the C4 region.

**Rule change (A1):** the yue builder clamps the ES log-controls `x` to
`[log(0.3e-4)+1e-9, log(2e-3)]` at every use (init, perturbation,
population candidates, selection, final a19) so the search never leaves
the C4-certifiable region. Implemented as an optional `x_bounds` parameter
of `rederive_vowel` (default `None` = original Mandarin path, bit-exact —
Mandarin rebuild determinism re-verified in the Stage-1b gate chain).

**Bars unchanged (pre-registered §4 stand):** C1 ≤ 0.10 · C2 ≤ 0.05 ·
C3 ≥ 0.90 · C4 floor 0.3e-4 · C5 determinism. A1 changes *where the search
runs*, never *what is certified*. Consistent with the External Evidence
Strategy R2 rule (borrow-and-fix: fix the transplant, not the standard).

---

## 10. Stage-2 sign-off (2026-10-09, owner authorization)

**Authorized by:** owner instruction 授权和提交 (2026-10-09), immediately
after Stage-1 gate 8/8 PASS. This section is the Stage-2 DR sign-off the
pilot DR §7 reserved; it executes the mirror of Mandarin Amendment 1
(unified render consumes certified carriers) for the yue track.

### Scope (executed under this sign-off)

1. **Yue geometry-carrier package** `pcf1_yue.json` (schema
   `pcf1-yue/1.0`): adopts the **selected certified members** of the
   pilot pair (oe, e) as first-class yue carriers — `a19_cm2` +
   `a44_cm2` (GeometryAdapter D7 chain) + per-component provenance
   (candidate id, certified picks, d_id, PolyU prototype, certified-set
   sha16). **A new file** — PCF-1, the yue registry, and
   `pcf1_cantonese_ext.json` stay untouched (read-only shas re-verified
   post-adoption in G5). The other yue vowels (a/i/u/o/yu + syllabic
   m/ng) are **NOT covered** — they keep their current carriers
   (archetype blends / ext blend), registered as a limitation pending
   future pilot rounds.
2. **Render-path carrier unification** (`render_lyrics_yue.py`):
   `load_anchors()` now consumes the certified carriers for **OE and e**
   from `pcf1_yue.json` (mirror of Mandarin Amendment 1, where the
   unified syllable render consumes the adopted PCF-1 a44); a/i/u/o stay
   on the B-b-04 archetype blends, YU stays on the ext blend (both
   registered as uncertified carriers). New wav
   `audio_demos/t3_render_yue_44k_s2.wav` (the T3-r3 wav is committed
   history of the ext-blend-carrier render, retained).
3. **Gate semantics** (`verify_yue_certified_realization_set.py` G5):
   promoted to Mandarin post-adoption semantics — live `pcf1_yue.json`
   per-component `a19_cm2` must equal the certified set's selected
   members (fail-closed value comparison), **in addition to** the three
   frozen read-only shas (yue registry / ext / Mandarin PCF-1 unchanged).

### Stage-2 invariants

- Adoption writes **only** `pcf1_yue.json`; all three frozen baselines
  (registry `e787dd9ef39bb074`, ext `50c24fd6d5546851`, PCF-1
  `28542a8b3fdf6eac`) must re-verify unchanged in the post-adoption gate.
- Certified-set artifact `yue_certified_realization_set_pilot.json` is
  read-only input to adoption (its sha16 is recorded in the carrier
  package).
- Renderer algorithm unchanged — only the anchor source for OE/e; no
  L3/physics/PHN_DIM change; still offline Stage-1-family work (no
  production wiring beyond the T3 render readout script).
- A certification failure or adoption mismatch is a finding — recorded,
  never forced.
