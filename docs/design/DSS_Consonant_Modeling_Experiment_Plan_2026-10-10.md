# DSS Consonant Modeling — Independent Experiment Plan

**Pre-registered:** 2026-10-10 · **Status: FROZEN-DESIGN** (run-once discipline applies per experiment)
**Position:** main-line item ② **second step** (five-workstream parallel-now table, README decision log 2026-10-10: *inventory consonant coverage gaps + design independent experiments*).
**Inventory authority:** `analyze_consonant_coverage_out.json` (C-INV-0 **PASS 6/6**, `analyze_consonant_coverage.py`).
**Strategy class:** consonant modeling = **R2→R4** (borrow-and-fix; external evidence first — `docs/external_evidence/DSS_External_Evidence_Strategy_2026-10-09.md`).

---

## §1 Scope and inherited hard constraints

1. **Independent experiments only.** Each experiment below carries its own evidence chain and its own pre-registered bars. **No ungated merge into the production line** (forbidden-now, README 2026-10-10). A passing experiment produces a *candidate* for owner merge review — never an automatic production change.
2. **Correctness is measured only by the frozen Path-7 instrument** (P7-0 test set `p7_testset.json` sha16 `7df45416cad4b806` + P7-1 instrument evidence `verify_p7_1_instrument_out.json`). Never by overall quality / naturalness scores (forbidden-now).
3. **Frozen:** P7-0 dev/holdout, P7-1 features & kNN, 19→44 geometry + L3 physics family, H2_CAL `EVENT_GAIN=3e-4` (already carried by `render_characters.py:84`). `dA9_registry.json` onsets stay untouched by any experiment arm (arms use overlay dicts, §4/X2).
4. **Frozen decision rule (C-1):** ABX discriminability ≠ phoneme-level contextual assimilation — not a correctness input (E2-01 DR Amendment 1).
5. Run-once per registered revision; failed arms keep evidence with `_fail` suffix; thresholds below are set **before** any run and may not be loosened afterwards.

## §2 Inventory summary (C-INV-0, executable facts)

| Class | n | Members | Meaning |
|:--|:--|:--|:--|
| GAP-R **hard** | 10 | `l j q x zh ch sh r z c` | in `INITIALS`, no onset spec → rendered as **bare vowel** (`render_characters.render_syllable:470-477`) |
| GAP-R glide | 2 | `y w` | fallback partly by design (glide ≈ vowel onset); no distinct onset event |
| GAP-P wired-unvalidated | 9 | `b p m f d n g k h` | event layer wired, phone outside P3-H1/H2 validated scope (**only `s`,`t`**) |
| GAP-T low support | 5 | `k r c s (zero)` | per-initial support <10 in ≥1 split (group-level bar was the only registered one) |

Renderer mechanism facts: `build_cv_traj` supports class branches **stop / fricative** (nasal is converted to unaspirated stop at `render_syllable:479-480`); unknown `place` falls back to band `[33,38]` (`render_characters.py:370-372`) — retroflex/palatal/lateral need explicit `place_band` entries. L1 conditioning is **not** the bottleneck: all 23 initials are in the 58-dim `PHN` vocabulary (`stg2_cloud_prep.PHN`).

P7-2 baseline (holdout 514, evidence `verify_p7_2_rendered_out.json`): ini_group **0.0992**, nucleus **0.1187**, joint **0.014** (all below chance); per-group recall labial 0.000 · alveolar 0.153 · retroflex 0.000 · palatal 0.000 · velar 0.492 · glide 0.000 · zero 0.000; taxonomy `INIT_SUB→velar` total 295 (retroflex→velar 54, alveolar→velar 116, palatal→velar 66, labial→velar 59, glide→velar 33, zero→velar 10).

**Critical observation driving this plan:** recall is 0.0 for **labial even though all four labial initials are ONSETS-covered** — the renderer-gap alone does not explain the baseline. Both a realization gap (GAP-R) and an event-quality / domain-shift gap (H2/H3 below) must be separated before any modeling work is authorized.

## §3 Hypotheses (directional; tested by X1)

- **H1 (fallback renders unrecognizable):** chars whose initial is GAP-R hard render as bare vowels → ini recall on that subset ≈ 0.
- **H2 (covered renders partially recognizable):** ONSETS-covered subset recall > fallback subset (velar 0.492 already suggests this).
- **H3 (collapse-to-velar = domain prior / event quality):** the 295 `→velar` confusions and labial 0.000 arise even for covered initials → instrument trained on real speech + current event renders are far outside the real manifold for non-velar places.

## §4 Experiment roster

### X1 — per-char diagnostic split (measurement-only, no new mechanism)
- **Change:** re-run the P7-2 pipeline on the frozen testset/instrument **with a per-char prediction dump**, then split ini recall by `render_path` (`cv_event_traj` vs `pure_vowel_fallback`) and per initial. No renderer change.
- **Pre-registered decision matrix:**
  - fallback-subset ini recall **≤ 0.05** AND (covered − fallback) **≥ 0.15** → **H1+H2 confirmed**, renderer-gap dominant → X2 is the justified next spend.
  - covered-subset ini recall **< 0.15** → **H3 confirmed** (event quality / domain shift dominant) → X2 expectations downgraded; event-realization work (X3 territory) prioritized; X2 bar re-examination is *not* automatic — requires plan revision.
  - Mixed → both arms registered as contributing; X2 proceeds with its §5 bars unchanged.
- **Execution-validity gates (not hypothesis gates):** scorable = 1.000, determinism 8/8, dump schema complete 514/514.
- **Note:** the dump changes the P7-2 evidence schema → requires a **Path-7 plan amendment (R8)** in `DSS_Path7_Phoneme_Intelligibility_Plan_2026-10-10.md` §10 *before* the run (run-once rule).
- **Proposed script/evidence:** `verify_p7_2s_perchar.py` → `verify_p7_2s_perchar_out.json`.

### X2 — renderer onset-gap closure arm (isolated overlay, zero production edits)
- **Change:** overlay onset specs for the 10 GAP-R hard initials in an **experiment-local dict**; merge over the base registry inside the experiment script and call `rc.render_syllable(..., onsets=merged)` (the `onsets` argument is already per-call). `dA9_registry.json` and `render_characters.py` are never edited.
- **Manner mapping (registry-only, minimal arm X2a):**
  - affricates → stop branch: `zh z j` = stop unaspirated; `ch c q` = stop aspirated (closure+burst[+aspiration] is the only available branch; no frication segment — registered caveat).
  - fricatives → fricative branch: `sh x` (aspirated=false for `sh`, true for `x` per Mandarin aspiration facts — **owner confirms at spec sign-off**).
  - approximants `l r` → **provisional** voiced-stop-like mapping (registered caveat: manner-unfaithful; manner-faithful branch = X2b, separate prereg, code change to `build_cv_traj`).
- **Proposed `place_band` (44-seg, 0=glottis, 43=lips; pending owner spec sign-off):** retroflex `[27,31]`, palatal `[24,28]`, lateral `[31,36]` (alveolar contact). All other fields (min_dur, pred_burst_centroid_hz) copy the nearest registered same-manner member: alveolar stops for `z c s`, etc.
- **Bars (frozen before run):**
  - **primary:** mean recall over the two fully-affected groups (retroflex, palatal) **≥ 0.30 absolute** (baseline 0.000/0.000), **AND** overall ini_group acc ≥ 0.15 (baseline 0.0992);
  - **regression guard:** recall on covered groups (labial, velar) Δ ≥ −0.02 vs P7-2 baseline; alveolar (partly affected) Δ ≥ 0;
  - **validity:** scorable ≥ 0.90, determinism 8/8, render fails 0, re-scorable on the frozen holdout only;
  - **decision:** primary met → *candidate* for owner merge review (still no production write); not met → negative evidence archived, no loosening.
- **Proposed script/evidence:** `verify_x2_onset_closure.py` → `verify_x2_onset_closure_out.json`.

### X3 — physics scope expansion (path-③ registered continuation)
- **Position:** the checklist-registered next phase after P3-H2 GO: *real-corpus consonant gates, `/s/` first* (`docs/checklists/Project_Causality_V4_Execution_Checklist.md` 2.17). Addresses GAP-P (9 wired-unvalidated phones) and H3 event quality.
- **Design skeleton:** per phone, (a) machine feature gates vs real OpenCPOP segments (frication centroid/duration, closure/burst/VOT where applicable — BB-C1b gate family), (b) BB-C2-style recognizability on the real-corpus-trained matrix, (c) H2-style single-listener pilot only after (a)+(b) pass.
- **Proposed order (owner picks scope/budget):** `s` real-corpus confirmation → `t` → aspirated affricates (`ch c q`) → voiced stops → remaining. One phone = one run-once unit with its own evidence file.
- **Bars:** inherit BB-C1b/P3-H2 gate definitions per phone (no new thresholds invented here; per-phone bars are registered inside each phone's gate script before its run).

### X4 — testset support supplement (GAP-T; owner-gated)
- **Change:** optional P7-0b supplement adding char-disjoint rows to lift `k r c s (zero)` per-initial support ≥10. **Amends the frozen test set → owner approval required**; group-level bars remain primary either way. Not scheduled; registered so the need is on record.

## §5 Execution order and evidence map

| # | Experiment | Needs owner first? | Proposed evidence |
|:--|:--|:--|:--|
| 1 | X1 per-char split | Path-7 plan R8 amendment | `verify_p7_2s_perchar_out.json` |
| 2 | X2a overlay arm | spec sign-off (place_band + aspiration of `sh/x`) | `verify_x2_onset_closure_out.json` |
| 3 | X3 per-phone gates | scope/budget order | per-phone `*_out.json` (BB-C1b family) |
| 4 | X4 supplement | frozen-testset amendment | `verify_p7_0b_*` |

~~Recommended next run = **X1** (measurement-only, unblocks interpretation of X2/X3 spend). All four may be *designed* concurrently; **no experiment runs before its owner gate above is cleared.**~~
**Superseded by the owner ruling below (2026-10-10):** X1 gate **cleared** (Path-7 R8 written); X2/X3/X4 **LOCKED**, unlocked item-by-item.

## §6 Forbidden (inherited + explicit)

- merging any overlay/branch into production render path without an owner merge review + gate;
- loosening any bar in §4 after seeing results (recalibration only via a registered revision, stated with evidence);
- claiming intelligibility from machine recognition alone (P3-H2 scope guard), or correctness from overall quality scores;
- editing `dA9_registry.json` / `render_characters.py` inside an experiment arm;
- tone-level claims (P7-T remains blocked pending corpus approval).

## §7 Execution log

(run-once entries appended only after evidence lands)

- **X1 executed (2026-10-10, Path-7 R8) — PASS 7/7**, evidence
  `verify_p7_2s_perchar_out.json` (elapsed 1349.2 s; run log `x1_run.log`). Freeze
  verification V1 (P7-1 sha ties C-INV-0) / V2 (testset sha `7df45416cad4b806` + label
  re-derivation 0 mismatches) / V3 (R6/R7 constants == P7-2 protocol) all green;
  **X1-D exact reproduction** of P7-2 run-2 (acc + both confusion matrices identical →
  protocol identity proven). **Readings:** covered n 209 recall **0.1435** · fallback n 295
  **0.0712** (Δ 0.0723; H1+H2 branch NOT fired — fallback > 0.05) · zero n 10 = 0.000 ·
  **predicted marginals: only alveolar (146) + velar (368) emitted; labial/retroflex/palatal/
  glide/zero never predicted** — evaluation mapping verified intact (label maps re-derived,
  same class order as P7-1/P7-2), so the collapse is a rendered-domain property, not a
  mapping defect · labial anomaly resolved as observation: n 78, **78/78 covered**, recall
  0.000, → velar 59 / alveolar 19, predicted-labial marginal 0.
  **Branch = H3_confirmed_event_quality_or_domain_shift_dominant** (covered 0.1435 < 0.15).
  Consequence per §4: **X2 expectations downgraded**; X2/X3/X4 remain **LOCKED** (§8); the
  branch does not unlock anything by itself — X3's prioritization still needs its own
  scope/budget approval, and X4 its frozen-set approval. Observation/interpretation wording
  discipline applied; no causal claim beyond the registered branch.

## §8 Owner ruling (2026-10-10): locking states + reading discipline

Recorded in the README decision log the same day; Path-7 plan **R8** written to unblock X1.

| Item | State | Gate to unlock |
|:--|:--|:--|
| **X1** per-char diagnostic | **CLOSED (executed 2026-10-10, PASS 7/7, branch H3; §7)** — evidence frozen, **do not re-run** | (done) |
| **X2** onset-gap closure | **DEFERRED (sign-off deferred after X1; no longer the default next experiment)** | first clarify *which* errors are actually caused by missing specifications (X3/phase-2 readings), then re-evaluate **specific** spec-completion items — **no wholesale X2 approval** |
| **X3** per-phone real-corpus gates | **LOCKED — approval materials prioritized** (`docs/design/DSS_X3_RealVsSynth_SonicDiagnostic_ScopeProposal_2026-10-10.md`, phase 1 = `/s/`) | owner approves scope + budget of the proposal (frozen items §2 there); run is its own run-once authorization — preparing ≠ approving |
| **X4** testset supplement | **LOCKED — not approved for now** (frozen set already yields reproducible anomaly evidence) | submit a change request only when the frozen set provably cannot answer a clearly defined question |
| **E2-1** damping/radiation grid (differentiable acoustics) | **PARALLEL PRE-REGISTRATION — not authorized to run** (E2 plan §11 pinned) | owner authorization + registry §4 decision 2; never conflated with X3 (§4 of the X3 proposal) |

**Sequencing (affects the differentiable-acoustics sequence):** *now* = X1 diagnostics + independent E2 plan preparation (scan-grid pre-registration for E2-1); *next* = decide X2 from X1 readings; decide real-corpus physics runs from X3's own approval; *later* = production training integration **only if** experiments show differentiable physical parameters improve specific consonant issues **and** existing gating passes **and** a new DR is approved. Parallel engineering branches unchanged: GPU = behavior-neutral baseline measurement only; GeometryAdapter = restricted P2b.

**Reading discipline (owner, preserved verbatim in force):** three questions stay separate — **coverage completeness** (X2) · **physical plausibility** (X3) · **pronunciation correctness** (X1 readings → P7 acceptance). A physically valid model does **not** imply the current recognition errors are caused by physical rendering (X3 cannot substitute X1). Labial recall 0.000 is a **strong anomaly signal but not yet a root cause**: the per-char confusion matrix, the covered/fallback grouping, and the evaluation mapping must be checked first (X1's three readings) before any falsifiable root-cause judgment. Observation / interpretation / required-validation wording discipline (inherited from E2-01 DR Amendment 1) applies to every X1 result.

### §8.1 Follow-up ruling (2026-10-10, after X1 — execution-order recommendation, **not approvals**)

**X1 closed · X2 deferred · X3 approval materials prioritized but LOCKED · X4 stays locked · E2-1 pre-registered in parallel.** Consequences recorded:

1. **X1's contribution is attribution, not low recall:** it separated *missing specifications* (fallback 0.0712, 295 chars) from *covered-but-still-mispronounced* (0.1435, 209 chars) — with labial 78/78 covered, recall 0, **never once predicted** while the evaluation mapping passed. Completing onset specs is therefore **insufficient to explain or resolve** the current problem; at least one failure mode beyond missing specifications exists.
2. **H3 branch = correct registered outcome, not final root-cause proof.** Event quality, rendering domain shift, and classifier-vs-synthesized-acoustics mismatch **still need to be distinguished** (this is exactly X3's job). Fallback > 0.05 keeps the H1/H2 branches unfired — and does **not** mean the fallback subset is problem-free.
3. **X3 must be designed as a diagnostic** (see the scope proposal): phase 1 = `/s/` only, with the six items frozen (corpus/labels/context rules · boundary-anchored alignment, no DTW · metric families M1–M5 · reference+holdout+failure criteria · four-way decision mapping · non-claims). **Do not assume `/s/` explains the labial zero-recall** — `/b p m f/` need their own separate diagnostics (phase-2 candidate, separately approved).
4. **E2-1 ≠ X3:** X3 determines *which phenomena need explaining*; E2-1 determines *whether existing physical parameters stably control them* (and may turn out insufficient for consonant events or the classification collapse). Passing E2-1 gradient/response tests is **never** passing consonant modeling and **never** licenses differentiable-acoustics integration into L3 production training — separate DR, L3 freeze hard lock maintained.
5. **Execution order:** retain X1 evidence + frozen set + H3 branch (no re-run) → prepare X3 minimal plan/budget (done: proposal doc) ∥ complete E2-1 grid/metrics/stopping pre-registration (done: E2 plan §11) → per-item owner decisions → X2 re-evaluated item-by-item only after X3 readings → X4 only on a proven measurement need.

### §8.2 Cantonese-primary scope ruling (2026-10-10, second ruling, still not approvals)

Owner ruled X3's real-corpus question (why not yue track → why not OpenCPOP): **Option 1 — same-source Cantonese target-singer singing only; expand-then-sign.** Recorded consequences (full text: proposal rev 2):

1. **Corpus:** X3 real side = B-b-06 pool (`D:\Docs\Clips-Lyrics`, SOFA Cantonese TextGrids; `/s/` n=82 in the aligned 106). OpenCPOP demoted to phase-2 cross-language reference candidate; `polyu_daily` spoken Cantonese excluded from phase 1. Rationale: fix language domain + singing register + alignment pipeline to isolate the acoustic gap — one variable set, not three.
2. **Caps semantics:** 400/100 are upper bounds, not minimums; no segment duplication; song-disjoint hold-out (same song never splits across reference/hold-out).
3. **Synth arm:** existing frozen chain + shared Jyutping/pinyin syllables only; Cantonese-specific units (ng/gw/kw/oe/…) explicitly marked incomparable — **no approximate mapping into `PHN_DIM=58`, no masking**; production phoneme-space lock untouched.
4. **Roadmap constraint (frozen):** ultimate goal includes Cantonese singing synthesis; phase-1 real-Cantonese-only is a diagnostic strategy, not permanent scope narrowing. Three phases: X3 diagnostic → Cantonese pronunciation-representation **separate DR** (if PHN_DIM 58 insufficient) → implement + validate (pronunciation correctness + singing naturalness + singer similarity). Two false-success modes registered (X3-succeeds-product-fails; freeze broken prematurely via quiet Mandarin-space embedding). Cantonese ≠ Jyutping swap (lyric-context pronunciation, phonology, tone–melody, target-singer habits).
5. **Expand-then-sign pre-signature steps:** (a) pool audit → `analyze_x3_pool_audit.py` / `analyze_x3_pool_audit_out.json` **FEASIBLE 6/6, re-run after expansion (2026-10-10)**: 576 TextGrids / `/s/` raw 1,046 / ctx-rule pass **977** across **115 songs** (pre-expansion was 82/68/33); seeded song-disjoint split (seed 20261010) = **hold-out 100 tok/12 songs + reference 400 tok/46 songs + unused pool 477 tok/57 songs** (both upper-bound caps respected, disjoint, covers all tokens); 50 within-song dup word-seq groups covered by the song-disjoint rule; SOFA confidence **degraded after expansion (p50 0.485, 138/576 < 0.45)** → INSTRUMENT branch must be written real and low-confidence clips flagged; (b) lyric-confirm expansion **DONE 2026-10-10**: headless driver `dataset-tools\audio-edit\lyric_batch_headless.py` ran 829 new clips, 0 ASR errors → ok 567 / warn 93 / bad 278 / pending 12, sidecars 108 → **576** (cache key migration `tmp_ok`→clips dir, backup kept); SOFA align pass **DONE** (470 new TextGrids, failed=0, low_conf=138) → pool now 576 aligned; **human review of 371 WARN/BAD clips outstanding** (score bands: 93 in 75–90, 54 in 50–75, 50 in 25–50, 174 < 25 ≈ no-lyric candidates) + incremental `sofa_batch.py` pass after review; (c) re-audit (already refreshed, FEASIBLE) then §5 sign-off request activates. Expansion is data preparation — **no M1–M5, no synthetic renders before sign-off**.
6. This ruling defines experimental scope only; **X3's Owner approval lock stays**; X2/X4/E2-1 statuses unchanged.
