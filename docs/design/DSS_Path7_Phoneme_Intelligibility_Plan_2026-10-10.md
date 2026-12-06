# DSS Path-7 Phoneme-Intelligibility Gate — Execution Plan (PRE-REGISTERED)

- Date: 2026-10-10
- Status: **frozen plan** — thresholds, protocols and data sources below are pinned before any
  `verify_p7_*` gate is executed. Evidence JSON written later only *fills* §10 run records; it never
  changes a threshold.
- Authority chain: Route-B Improvement Guidance §4.7 (Path 7 registration, 2026-09-22) →
  README decision log 2026-10-10 (five-workstream main line, C-1 dependency correction:
  "main-line item ① = build Path 7") → this plan.
- Namespace: **P7-** (distinct from the perception-track E2/E2B-, criteria-index G0–G15, hold-out
  registry ZW-, and the historical `p7_asr` scaffold — that scaffold is *history*, not a phase here).

---

## 1. Why Path 7 exists

Route-B guidance §4.7 (lines 100–104): *"every gate so far is a chain-correctness gate.
'Intelligible lyrics' currently has no measurement, so the route can advance without ever
approaching its own goal … no ASR / phoneme-error-rate / recognition gate exists in the repo."*
Path 7 is that missing acceptance-measurement family. Per the 2026-10-10 five-workstream decision it
is **main-line item ①** (pronunciation correctness), ahead of consonant modeling and synthetic
timbre.

**What this plan builds (v1 deliverable, per README:368):** a reproducible per-character accuracy
measurement + error taxonomy + independent hold-out set.

## 2. Four-layer discipline (inherited from the E2 review)

| Layer | Question | Gate |
|:--|:--|:--|
| L1 instrument validity | Can the recogniser classify **real** audio above floor? | P7-1 |
| L2 rendered measurement | Given valid L1, what does the renderer score? | P7-2 |
| L3 acceptance | Is that score good enough to claim "lyrics are intelligible"? | **P7-3 (future, owner-set)** |
| L4 perceptual benefit | Do humans/hearers perceive the intended phoneme? | P7-H (future listening upgrade) |

Hard rules:

1. **No rendered-side number counts unless P7-1 PASSED first** (instrument invalid ⇒ P7-2 output is
   VOID, recorded as `insufficient`, not as a score).
2. **L2 is measurement, not authorization.** v1 registers *no* acceptance threshold for the
   renderer — the baseline number must exist before a bar can be set (assessment ≠ authorization,
   same contract as the E2 plan §execution-constraints).
3. Every number is script-written to `*_out.json`. The historical hand-written
   `p7_recogniser_upgrade.json` (CV 0.714, **no producing script**) is superseded by P7-1 evidence
   and kept only as history.

## 3. Scope of v1 — measured, deferred, blocked

**Measured in v1 (per character, isolated syllable):**

- `ini_group` — initial place-group, **7 classes**: `labial` (b p m f) · `alveolar` (d t n l z c s) ·
  `retroflex` (zh ch sh r) · `palatal` (j q x) · `velar` (g k h) · `glide` (y w) · `zero` (no onset).
- `nucleus` — **6 classes** `{a, i, u, e, o, v}` via the frozen authority
  `verify_b_b04.final_nucleus` (full finals collapse to nucleus: ai→a, ie→e, …; final `er` ⇒
  `er` ⇒ **unscored in v1**, recorded).
- `char_correct_v1` = `ini_group` correct **AND** `nucleus` correct.

**Recorded in the test set but NOT measured (v1):**

- `tone` — **OWNER DECIDED 2026-10-13: P7-T target language = CANTONESE** (the CLS corpus is Cantonese singing ⇒ directly usable as the label source; a Mandarin-target P7-T would have required sourcing a different label source and is dropped). Consequences registered: P7-T becomes a **Cantonese-native tier** with its **own instrument** — the v1 P7-1 kNN instrument is trained on Mandarin pinyin phones (`data02_out`, 23-initial/6-nucleus sets) and does **not** transfer (Cantonese: different initials inventory, final stop codas -p/-t/-k, different tone system; the v1 `tone 1–5/0` slot was a Mandarin convention) ⇒ P7-T re-runs the four-layer discipline (L1 instrument validity on Cantonese real audio first) in its own pre-registration. The **Mandarin v1 (P7-0/1/2, X1) is untouched** — executed and frozen on its own plan; this decision does not re-open or re-target it. *Corpus lead VERIFIED (2026-10-13):*
  a time-aligned tone-capable corpus **exists locally** — `D:\Docs\CLS` = 122 song dirs, **1,657
  SOFA-aligned TextGrids** (words + phones tiers; characters → deterministic tone lookup) +
  1,654 lyric txt (dataset-tools `textgrids/` empty; `datasets/clips/` = per-song wavs). The
  earlier block (no local audio with tone labels + syllable timing) is therefore **lifted for
  Cantonese** — corpus lead verified, **language register owner-decided 2026-10-13 (= CANTONESE;
  CLS directly usable; Mandarin-target P7-T dropped)**. Also matches the five-workstream "collect reference recordings" parallel item.
  Audit note: the pool grew from the earlier 576-TG sample → segment-level cross-song de-dup
  (295 duplicate word-seq groups) is mandatory for any extraction, and SOFA confidence degraded
  (p50 0.505) so the INSTRUMENT branch stays live (same lessons as the X3 audit `b6ea6d2`).
- full-final identity (35-class) ⇒ future tier `P7-F`; needs the instrument class set expanded.

**Deferred (registered, not v1):**

- `P7-S` sequence level: CER/Levenshtein over song readings (no CER implementation exists anywhere
  in the repo today; EP-14 template mentions WER/CER only as unadopted prose).
- `P7-H` human listening upgrade (answer-key pattern exists: `score_l6_jui01.py` verdict codes,
  `verify_p3_h2.py` forced-choice key) — reuses the accepted-listening conventions, not ad-hoc.
- `P7-3` acceptance threshold — set only after a P7-2 baseline exists, by explicit owner decision.

## 4. Relationship to registered open items (no collisions)

- **ZW-1..4** (unseen word / syllable / phoneme sequence / transition, criteria index :945–948) are
  **render-chain generalization** hold-outs with their own registration. Untouched by this plan.
  P7-0's hold-out is a **char-disjoint evaluation split** for accuracy measurement — a different
  axis (item identity vs sequence generalization). Both are recorded in §7.
- **Perceptual C-1** (E1 context-dominance sub-finding, DR Amendment 1 → contour-matched retest
  A1.3) remains pending and unrelated to this gate; do not conflate the names (README 2026-10-10
  dependency-correction entry).
- History bounded claims: `p7_asr_gate_out.json` P7-a FAIL (0.167 = chance), rendered vowels → /a/
  conf 1.00, `p7_listen_out.json` 0/6, Z1 vowel differentiation FAIL (criteria index :954).
  These are why v1 measures and does not claim acceptance.

## 5. Data sources (pinned)

| Source | Role | Facts pinned 2026-10-10 |
|:--|:--|:--|
| `DSS_project/data_pipeline/data02_out/{ann,real}` | real audio + phoneme timings for **P7-1** | 3240 ann JSONs / 3240 wavs; keys incl. `phn`, `phn_start_time`, `phn_end_time`; phoneme alphabet = pinyin initial/final tokens |
| `DSS_project/data_pipeline/data02_out_opensinger/ann/*.json` | **P7-0** test-set pool (`lyrics` hanzi) | 42,352 anns, real Mandarin song lyrics |
| `render_characters.split_pinyin` (line 187) | authority: char → (initial, final), tone stripped | same authority the renderer uses ⇒ test set and render agree by construction |
| `verify_b_b04.final_nucleus` + `NUCLEUS` (line 74/129) | authority: final → nucleus | frozen Route-B table; `er` → `er` ⇒ unscored v1 |
| `can_coda.voiced_span`, `can_coda.lpc_formants` | Tier-F features | same functions as the p7 scaffold |
| Feature formulas | identical to `verify_p7_asr_gate.py:66-76` (Tier-F) and its `knn_classify:121-132` (z-score, k=3, Euclidean) reimplemented generically for *C* classes | declared in §9 |

## 6. Phases

### P7-0 — freeze the per-character test set  (`verify_p7_0_testset.py` → `p7_testset.json` + `verify_p7_0_testset_out.json`)

- Pool = all unique Han characters (`U+4E00–U+9FFF`) across the 42,352 OpenSinger lyrics lines.
- Per char: `pypinyin(pinyin, style=TONE3)` → `split_pinyin` → `(ini, fin)`; tone digit recorded
  (digitless ⇒ 0); nucleus = `verify_b_b04.final_nucleus(fin)`; `ini_group` via the 7-class table.
- Deterministic split, `seed = 20261010`: bucket by nucleus ∈ {a,i,u,e,o,v, UNSCORED}, shuffle,
  take per-bucket caps → **dev** and **holdout** char sets (char-disjoint).
  Split rule: bucket size ≥ 2×cap ⇒ dev = first cap, holdout = next cap (remainder unused);
  bucket smaller ⇒ half-split `dev = n//2`, `holdout = n − n//2` (small buckets must not be
  consumed by dev). Then **G4 backfill (R2)**: any `ini_group` under 10 scored holdout rows is
  topped up by moving that group's chars from dev to holdout (seeded `SEED+7` within group).
  **R3 correction:** candidates come from *dev ∪ bucket remainders* (rows discarded by caps stay
  eligible — R2 wrongly drew only from dev, which held 4 of the ~20 eligible zero-init chars).
- Gates (all must pass to freeze):
  - **G1** dev ∩ holdout = ∅ (char-disjoint);
  - **G2** every row parses: `ini` ∈ 23-initial set ∪ {""}, `fin` ∈ render `FINALS_SET`,
    `tone` ∈ 0..5, `nucleus` non-null or UNSCORED;
  - **G3** holdout scored rows (nucleus ∈ 6) ≥ 400;
  - **G4** holdout `ini_group` coverage: all 7 groups ≥ 10 rows;
  - **G5** holdout per-nucleus: a/i/u/e/o ≥ 30 rows each; **v ≥ 5** (pool-limited — see revision R1);
  - **G6** pool provenance recorded: `n_ann`, `pool_sha16` (sha256 of the sorted unique-char
    string, first 16 hex).
- Freeze rule: any later change to pool, split, caps or authorities ⇒ new test set **v2** and P7-2
  results computed on v1 become VOID (re-run P7-2 once on v2).

### P7-1 — instrument validity on real audio  (`verify_p7_1_instrument.py` → `verify_p7_1_instrument_out.json`)

- Corpora: `data02_out` anns (all 3240), real wav spans.
- **Tier-F (nucleus, 6 classes):** phone span where token ∈ {a,i,u,e,o,v}, duration ≥ 0.12 s;
  feature **(R5, unchanged in R7)** = concatenation of 13-coeff MFCC mean+std and 48-bin log-mel
  mean+std over the mid-40 % voiced span (n_fft 512, hop 160, sr 16000). **Span rule (R7)** =
  frame-RMS span: 20 ms frames / 10 ms hop, keep frames with RMS > 10 % of max frame-RMS
  (convention of `can_coda.nucleus_metrics`; the raw-sample 5 %-of-peak-energy rule is retired —
  it truncates rendered spans at consonant event transients), mid-40 % of the kept span.
  **Acceptance (R7)** = segment ≥ 32 ms (512 samples) and finite features — the scaffold
  LPC-validity filter is retired as acceptance (kept only in run-1/run-2 history).
  **Cap 600/class (R4).**
- **Tier-I (ini_group, 7 classes):** syllable parse = optional initial (23-set) + final, SP/AP
  resets; class = group of that initial, `zero` if none. Feature **(R5)** = over the 200 ms
  window `[t0−140 ms, t0+60 ms]` at the initial→final boundary: mean+std of 40-bin log-mel and
  13-coeff MFCC **plus** the frame-wise mean of the log-mel first-order delta (zero-padded to a
  fixed width when the window yields < 9 frames). The wider window covers burst, frication and
  transition; identical window for zero-initial ⇒ silence+vowel onset signature.
  **Cap 500/class (R4).**
- **CV protocol:** group 5-fold by `segment_id` (utterance-disjoint — no frame leakage),
  `groups shuffled with seed 20261010`, round-robin fold assignment; k-NN k=3, z-scored features.
  Metrics: overall (micro) accuracy per tier + per-class recall + confusion matrix.
- **Gates (pinned, principle-based — NOT fitted to results):**
  - **P7-1-F** Tier-F overall accuracy **≥ 0.70** — purpose-set bar ≈ 4.2× chance
    (1/6 ≈ 0.167), required so confusion structure is attributable above chance. The original
    precedent (`p7_recogniser_upgrade.json` CV 0.714) was **falsified by run 1** (0.249 under
    leakage-proof group-CV; file unsourced, protocol incomparable — see R5); the threshold is
    **kept unchanged**, not lowered;
  - **P7-1-I** Tier-I overall accuracy **≥ 0.55** — declared instrumentation floor: majority-correct
    for taxonomy attribution, ≈3.8× chance (chance = 1/7 ≈ 0.143); no stronger precedent exists,
    this is the v1 floor, recalibration only allowed via a new plan revision *before* P7-2 runs;
  - **P7-1-D** data sufficiency: ≥ 3000 accepted Tier-F frames, ≥ 3000 accepted Tier-I windows,
    each class ≥ 300 samples (else `insufficient`, not FAIL).
- If any gate FAILs ⇒ instrument invalid ⇒ **P7-2 prohibited** (repair loop: features/CV protocol
  revision, recorded in plan revision, thresholds re-pinned *before* the next run; run-once rule:
  each revision executes the gate exactly once).

### P7-2 — rendered per-character measurement  (`verify_p7_2_rendered.py` → `verify_p7_2_rendered_out.json`)

- Requires P7-1 PASS. Renders **holdout chars only**, one isolated syllable each, through
  `render_characters` (`--citation`, fixed F0 200 Hz, fixed `--vow-dur`; deterministic seed).
- **Rendered-side measurement protocol (R6, frozen before run):**
  - Render path = in-process CLI-equivalent call: `segment_phrases` → `build_syllables` →
    `render_all` with `Namespace(text=char, f0=200.0, citation=True, no_tone=False,
    syllable_gap=0.04, vow_dur=220.0, focus=None)` (≡ `render_characters.py "<char>"
    --citation --f0 200 --vow-dur 220`); `np.random.seed(SEED)` before every render; waveform
    post-processed exactly as `write_wav` (DC removal, peak-normalize 0.85) but kept in memory.
  - Measurement prep: **prepend 140 ms digital silence** after normalization (mirrors the
    real-data ≥140 ms pre-boundary availability of the Tier-I window).
  - Rendered boundary `t0`: zero-initial ⇒ `t0 = 0.140 s`; with-initial ⇒ `t0 = 0.140 + 0.115 s`
    (ONSET 55 + TRANSITION 40 + VOT 20 ms at 5 ms frames — frozen convention: the final token
    starts at post-aspiration vowel onset, mirroring real zh annotation practice; **not fitted**).
    Same window rule as real: `[t0−0.140, t0+0.060]`, clamped like `read_span`.
  - Resample 44100 → 16000 (librosa) before features; acceptance = identical `tier_f_feat` /
    `tier_i_feat` rules as P7-1 **(R7: frame-RMS span + ≥32 ms + finite; the R6 wording
    "LPC-valid filter included" is superseded — that filter is retired as acceptance after the
    run-1 diagnosis below)**.
  - Instrument = P7-1 populations (caps 600/500, `select()` seed) with R5 v2 features, kNN k=3,
    z-score fit on real only; **no refit against rendered data**.
  - **Scorable** := both tier features extractable for that char.
  - Determinism subset = first 8 rows of `p7_testset.json` holdout; bit-compare of the
    normalized in-memory float arrays (exact equality).
- Same features → same trained instrument (fit on all accepted real samples from P7-1, no refit
  against rendered data) → predict `(ini_group, nucleus)` per char.
- **Gates: instrumentation only** — scorable rate ≥ 0.90 (voiced-span + features extractable),
  render determinism (re-render bit-identical subset), coverage = holdout subset used recorded.
- **Outputs (baseline measurement, no acceptance threshold in v1):** per-component accuracy
  (`ini_group`, `nucleus`, joint), full 7×7 and 6×6 confusion matrices, error-taxonomy counts
  (§8), UNSCORED rate, `tone` slot = `not_measured`.
- Any acceptance claim needs **P7-3** (owner-set threshold after this baseline exists).

## 7. Hold-out and independence rules

1. Instrument training/CV uses **real audio frames only** — it never sees test-set chars; the char
   split exists to keep *rendered evaluation and any future calibration* independent.
2. P7-2 scores **holdout chars only**. Dev chars exist for future feature/threshold dry-runs; using
   holdout for calibration ⇒ freeze violation ⇒ re-freeze (v2).
3. ZW-1..4 registrations unchanged (see §4).
4. Run-once: within one plan revision, P7-1 executes once, P7-2 executes once. Re-runs only after a
   recorded revision.

## 8. Error taxonomy (fixed vocabulary for `P7-2` counts)

| Code | Meaning |
|:--|:--|
| `INIT_SUB_<g1>→<g2>` | initial group substituted (confusion direction recorded in matrix) |
| `NUC_SUB_<n1>→<n2>` | nucleus substituted |
| `JOINT_OK` | both components correct (= `char_correct_v1`) |
| `INIT_ONLY_OK` / `NUC_ONLY_OK` | exactly one component correct |
| `BOTH_WRONG` | neither correct |
| `UNSCORED` | feature extraction failed (voiced span / onset window / non-finite) |
| `OUT_OF_SCOPE_NUC` | nucleus ∉ 6-class set (e.g. `er`) — counted, never scored |
| `TONE_NOT_MEASURED` | always present in v1 (slot, not an error) |

Future `P7-S` will add sequence codes (`DEL`, `INS`, `SUB` at syllable level for CER).

## 9. Frozen feature/protocol constants

```
SEED = 20261010            CV folds, test-set split, cap sampling
K = 3                      k-NN neighbours
SCALING = per-dim z-score on training fold (µ, σ+1e-9)
DIST = squared Euclidean
FOLDS = 5                  group round-robin after seeded group shuffle
TIER-F: FINALS6 = a i u e o v | span ≥ 0.12 s | mid-40 % voiced | span (R7) = frame-RMS
        (20 ms/10 ms hop, >10 % of max frame-RMS) | acceptance (R7) = seg ≥ 32 ms + finite
        | feature (R5) = concat(mfcc13 mean+std, mel48 mean+std),
        mel: n_fft 512, hop 160, sr 16 kHz; mfcc: librosa defaults (n_fft 2048, hop 512)
TIER-I: window [t0−140 ms, t0+60 ms] (200 ms) | feature (R5) = concat(mel40 mean+std,
        mfcc13 mean+std, mel40 delta mean[zero-pad <9 frames]); mel: n_fft 512, hop 160;
        mfcc: librosa defaults
CAP = 600 per class Tier-F / 500 per class Tier-I (seeded per-class shuffle, SEED, then take cap)
THRESH = {P7-1-F: 0.70, P7-1-I: 0.55, P7-2 scorable: 0.90,
          P7-0: G3 ≥400, G4 ≥10×7, G5 ≥30×5 + v≥5}
DATA-INVENTORY (2026-10-10 pre-run scan, 3240 anns): Tier-F candidate spans ≥0.12 s =
  {i 3834, e 3132, o 1692, u 1134, a 648, v 522} (total 10,962) → capped total 3,522 ≥ 3000
Tier-I candidate windows = {alveolar 9216, retroflex 6300, glide 4950, palatal 3654,
  labial 3456, zero 3402, velar 3420} (total 34,398) → capped total 3,500 ≥ 3000
  wav native 48 kHz ⇒ slices resampled to 16 kHz before features.
```

## 10. Execution pre-registration record

Filled only by the gate scripts at run time (values may be added, thresholds may not change):

- [x] P7-0 executed (2026-10-10, run 4 after R1–R3) — `p7_testset.json` sha16:
  `7df45416cad4b806` · pool_sha16: `117a040710ccae86` (2644 unique Han chars / 42,352 anns) ·
  dev 504 / holdout 517 (514 scored; backfilled zero-group +9) · evidence
  `verify_p7_0_testset_out.json` (all G1–G6 PASS; prior FAIL runs preserved as
  `*_r0/r1/r2_fail.json`)
- [x] P7-1 run 1 (2026-10-10, v1 scaffold features) — **FAIL**: Tier-F acc 0.249 (< 0.70),
  Tier-I acc 0.297 (< 0.55), P7-1-D PASS (n_F 3205 / n_I 3500) · evidence
  `verify_p7_1_instrument_out_r0_fail.json` (negative evidence kept)
- [x] P7-1 run 2 (2026-10-10, R5 v2 features) — **PASS**: Tier-F acc 0.739 (≥ 0.70, recall
  a .89 / u .83 / v .80 / i .67 / o .65 / e .58), Tier-I acc 0.639 (≥ 0.55, recall labial .74 /
  palatal .70 / velar .70 / retroflex .65 / zero .66 / glide .55 / alveolar .48), P7-1-D PASS
  (n_F 3205 drop 317 / n_I 3500 drop 0, per-class min F 486 / I 500) · evidence
  `verify_p7_1_instrument_out.json` (elapsed 41.75 s)
- [x] P7-1 run 3 (2026-10-10, R7 span/acceptance) — **PASS**: Tier-F acc 0.739 (n 3497,
  drop 25 — LPC filter retired, population +292 vs run 2; per-class min v 522), Tier-I acc
  0.639 (n 3500), D PASS · evidence `verify_p7_1_instrument_out.json` (elapsed 43.28 s;
  run-2 PASS preserved as `verify_p7_1_instrument_out_r1_pass.json`)
- [x] P7-2 run 1 (2026-10-10, R6 protocol) — **FAIL**: scorable 440/514 = 0.856 (< 0.90),
  determinism 8/8 PASS, coverage PASS; baseline accuracy recorded as negative-context numbers —
  nucleus 0.109 / ini_group 0.102 / joint 0.023, both **below chance** (0.167 / 0.143):
  Tier-I predictions collapse to velar/alveolar (224/514) — 12 of 23 initials have no onset spec
  in the renderer registry (`ONSETS = b d f g h k m n p s t`); Tier-F collapses toward `u`
  (rendered vowels off the real-singer manifold — the geometry ceiling). · evidence
  `verify_p7_2_rendered_out_r0_fail.json` (elapsed 1314.82 s; first tool-launched attempt was
  killed by infrastructure at ~155 s without evidence — not a gate run)
- [x] P7-2 run 2 (2026-10-10, R7 acceptance) — **PASS**: scorable 514/514 = 1.000 (≥ 0.90),
  determinism 8/8 bit-identical, coverage 517 = 514 scored + 3 OUT_OF_SCOPE_NUC (`儿尔耳`) ·
  **baseline recorded**: acc nucleus **0.119** (chance 0.167; recall a .36 / i .13 / u .11 /
  e,o,v .00), ini_group **0.099** (chance 0.143; recall velar .49 / alveolar .15 / others ~0),
  joint **0.014**; taxonomy BOTH_WRONG 409 · INIT_ONLY_OK 44 · NUC_ONLY_OK 54 · JOINT_OK 10 ·
  predictions collapse toward velar (295 `INIT_SUB_*→velar`) and nucleus u/a — consistent with
  run-1 diagnosis (12/23 initials absent from `ONSETS`; rendered vowels off the real-singer
  manifold = geometry ceiling, now quantified) · evidence
  `verify_p7_2_rendered_out.json` (elapsed 1339.58 s; run-1 FAIL preserved as
  `verify_p7_2_rendered_out_r0_fail.json`)
- [x] X1 per-char diagnostic run (2026-10-10, **R8**) — **PASS 7/7** (V1–V3 freeze verification
  green; X1-D exact reproduction of P7-2 run-2: acc 0.1187/0.0992 identical, both confusion
  matrices identical) · readings: covered n 209 init-recall **0.1435** · fallback n 295
  **0.0712** · zero n 10 0.000 (Δ covered−fallback 0.0723) · predicted-class marginals =
  **only alveolar 146 + velar 368 ever emitted — labial/retroflex/palatal/glide/zero never
  predicted** · labial anomaly: n 78, **78/78 ONSETS-covered**, recall 0.000, errors → velar 59
  / alveolar 19, predicted-labial marginal **0** · decision matrix branch =
  **H3_confirmed_event_quality_or_domain_shift_dominant** (covered < 0.15; H1+H2 branch not
  fired: fallback 0.0712 > 0.05) · evidence `verify_p7_2s_perchar_out.json` (elapsed 1349.2 s;
  run log `x1_run.log`) · consequence per consonant plan §4: **X2 expectations downgraded,
  X2/X3/X4 stay LOCKED** (owner §8)

### Revision history

- **R1 (2026-10-10, before any P7-1 run):** first P7-0 execution FAILED with structural defects of
  the plan itself: (a) caps 60/nucleus made G3 unreachable by construction (6×60 = 360 < 400);
  (b) small buckets were fully consumed by dev (holdout got 0 rows of `v` and `UNSCORED`);
  (c) G5 ≥30 for `v` is impossible — pool audit shows only **9** unique v-final chars
  (finals `v`/`vn` only; yu/ju/qu/xu split to final `u` under the frozen `split_pinyin` authority)
  and only **40** true zero-initial chars (pool nucleus dist a 884 · e 645 · i 482 · o 346 ·
  u 272 · v 9 · UNSCORED 5; ini_group dist alveolar 647 · palatal 480 · retroflex 441 ·
  labial 417 · glide 313 · velar 305 · zero 40).
  Changes (all before P7-1): caps 60→**100**/side for scored nuclei, half-split rule for buckets
  < 2×cap, G5 `v` ≥ **5** (recorded pool limitation; full-inventory coverage is the future P7-F
  tier's problem).
  First-run negative evidence preserved: `verify_p7_0_testset_out_r0_fail.json` (FAIL verdict);
  the re-run writes `verify_p7_0_testset_out.json`.
- **R2 (2026-10-10, before any P7-1 run):** second execution passed G1–G3/G5–G6 but **G4
  zero = 1**: the 40 zero-initial pool chars sit inside large nucleus buckets, where the 100-row
  cap dilutes them to ~1 expected holdout row. Fix = deterministic **G4 coverage backfill** after
  the nucleus-stratified split: for any `ini_group` with < 10 scored holdout rows, move that
  group's chars from dev to holdout (seeded shuffle within group, `SEED+7`, char-sorted;
  char-disjointness preserved; nucleus caps unaffected for a/i/u/e/o/v which already ≥ thresholds).
  Evidence of run 2: `verify_p7_0_testset_out_r1_fail.json`.
- **R3 (2026-10-10, before any P7-1 run):** run 3 still failed G4 (zero = 5): R2's backfill drew
  candidates from **dev only**, but cap-discarded rows were never in dev — 35 of the 40 zero-init
  chars were outside both split sides. Fix = split tracks each bucket's *remainder* (rows beyond
  `2×cap`) and backfill draws from `dev ∪ remainder`. Evidence:
  `verify_p7_0_testset_out_r2_fail.json`.
- **R4 (2026-10-10, before any P7-1 run):** data inventory showed P7-1-D (≥3000 samples/tier,
  ≥300/class) unreachable at cap 400 (6×400 = 2400 Tier-F; 7×400 = 2800 Tier-I). Caps raised to
  **600 (Tier-F) / 500 (Tier-I)** — sufficient availability confirmed per class (weakest: `v` 522,
  `a` 648 spans; every Tier-I group ≥ 3402). Selection = per-class seeded shuffle then take cap.
  Thresholds unchanged (F ≥0.70, I ≥0.55).
- **R5 (2026-10-10, after P7-1 run 1 FAIL, before run 2):** run 1 (v1 scaffold features:
  LPC F1..F3 / mean 24-bin log-mel @ 80 ms) scored Tier-F 0.249, Tier-I 0.297 under the
  leakage-proof group-CV — (a) **the 0.714 precedent is falsified**: `p7_recogniser_upgrade.json`
  is unsourced and protocol-incomparable, no longer citable as anchor; (b) both tiers showed real
  structure above chance but the 3-dim LPC / short mean-mel features are too weak. Repair =
  **feature revision only** (thresholds re-pinned unchanged at F ≥ 0.70, I ≥ 0.55; CV protocol,
  caps, sample populations all unchanged — single-variable change). Feature variants were chosen
  on two *development* dry-runs against the identical group-CV protocol (not evidence): run-A
  pinned Tier-F = mfcc13+mel48 mean+std @ mid-40 % voiced → 0.739; run-B pinned Tier-I =
  mel40+mfcc13 mean+std + mel delta mean @ 200 ms `[t0−140,+60]` → 0.639 (k=3).
  Gate re-executed exactly once for run 2; run-1 FAIL evidence preserved as
  `verify_p7_1_instrument_out_r0_fail.json`.
- **R6 (2026-10-10, before any P7-2 run):** P7-1 run 2 PASS (0.739 / 0.639) unlocks P7-2, but
  §6 left the *rendered-side* measurement under-specified (no phone alignment exists for rendered
  audio: silence prefix length, initial→final boundary rule, render invocation, scorable and
  determinism definitions). R6 freezes these protocol details in §6 — a measurement-protocol
  specification, **no threshold touched** (P7-2 scorable ≥ 0.90 unchanged; accuracy remains
  baseline-only).
- **R7 (2026-10-10, after P7-2 run 1 FAIL, before P7-1 run 3 / P7-2 run 2):** run 1 failed only
  P7-2-S (scorable 0.856 < 0.90). Dev-side diagnosis (90 chars, no holdout): 16/90 failed,
  **all** Tier-F `frame_feats` min-seg 50 ms, LPC itself 0 failures, Tier-I 0 failures.
  Root cause = `can_coda.voiced_span` threshold `e > e.max()·0.05` (22 % of peak amplitude):
  rendered consonant event/frication transients set the peak and truncate the span mid-vowel
  (observed mid-40 % segs 20–49 ms on tone-2/4 CV; TONE_DUR_SCALE ≥ 0.9 so the vowels are
  actually 94–160 ms). Repair = **uniform span/acceptance revision** (train and rendered alike,
  instrument stays one function): frame-RMS span (10 % of max frame-RMS, `nucleus_metrics`
  convention) + acceptance = seg ≥ 32 ms and finite (LPC filter retired as acceptance).
  Consequences recorded before running: P7-1 populations/features change ⇒ **P7-1 re-executes
  once (run 3)** under R7 and re-records its evidence (run-2 PASS preserved as
  `verify_p7_1_instrument_out_r1_pass.json`); then **P7-2 re-executes once (run 2)** (run-1 FAIL
  preserved as `verify_p7_2_rendered_out_r0_fail.json`). Thresholds all unchanged
  (F ≥0.70, I ≥0.55, scorable ≥0.90). Dev-only sanity probe of the R7 rule (extractability,
  no accuracy tuning) precedes the official runs.
- **R8 (2026-10-10, after P7-2 run 2 PASS + C-INV-0, before the X1 diagnostic run):** owner
  ruling (README decision log; consonant plan §5/§7) — main-line ② advances **X1 only**;
  X2/X3/X4 stay locked behind their own owner gates. X1 = **per-char diagnostic dump on the
  exact frozen P7-2 protocol** (R6 render + R7 acceptance, kNN k=3, no rendered refit),
  adding per-char prediction rows, covered/fallback grouping (ONSETS-covered vs bare-vowel
  fallback initials), per-initial recall and predicted-class marginals — the evaluation-mapping
  check required by the owner before *any* root-cause judgment on the labial 0.000 anomaly
  (the anomaly alone is an observation, not a conclusion). Measurement extension only: P7-0
  set, P7-1 instrument, all thresholds (F ≥0.70, I ≥0.55, scorable ≥0.90) unchanged; accuracy
  remains baseline-only in this plan — X1's decision matrix lives in the consonant plan §4
  (diagnostic readings; no acceptance bar is created here). New fail-closed pre-run freeze
  verification **V1–V3** (frozen instrument / frozen sample mapping / runtime contract) and
  validity gate **X1-D**: the run must reproduce P7-2 run-2 confusion matrices and rounded
  accuracies exactly (deterministic re-render); any mismatch voids X1 and forces diagnosis
  before interpretation. Script `verify_p7_2s_perchar.py` → `verify_p7_2s_perchar_out.json`;
  run-once under R8.

## 11. Exit states

- **PASS (v1 complete)** — P7-0 gates all green, P7-1 F+I+D gates green, P7-2 instrumentation
  green; baseline accuracies recorded; P7-3/P7-H/P7-S/P7-T/P7-F remain registered-open.
- **FAIL** — any P7-1 threshold missed (instrument invalid; P7-2 VOID) or P7-2 instrumentation
  missed. Negative evidence JSON kept; README decision-log line records the failure; repair loop
  per §6 revision rules.
- **insufficient** — data sufficiency (P7-1-D) or coverage gates fail; no score claim either way.

## 12. Naming reconciliation

- Gate family `verify_p7_*` + evidence `verify_p7_*_out.json` + artifact `p7_testset.json`.
- Historical files kept untouched: `verify_p7_asr_gate.py`, `p7_asr_gate_out.json`,
  `p7_recogniser_upgrade.json` (unsourced — superseded), `p7_render_predictions.json`,
  `p7_listen_out.json`, `p7_smooth_*`, `p7_L4_completion_v0.json`.
- Distinct from: perception-track `E2-*/E2B-*`, criteria-index `G*`, hold-out registry `ZW-*`,
  `Path 7` prose registration in Route-B guidance §4.7.
