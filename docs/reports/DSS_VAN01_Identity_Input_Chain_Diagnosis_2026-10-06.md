# VAN-01 — Identity Input-Chain Diagnosis (2026-10-06)

**Queue position:** step 1 of the decision queue in `docs/rulings/Principal_Ruling_Rev2_Execution_Order_2026-10-06.md` ("Immediate action: van coverage gap"), executed under its diagnosis-only scope.
**Evidence (authority):** `DSS_project/van01_token_chain_out.json` — produced by `DSS_project/verify_van01_token_chain.py`, `checks 14/14 → PASS`, ~17 s CPU, this session. Every number below is read from that JSON (file:line cites are code locations, not claims).
**Scope compliance:** no code, corpus, gate, threshold, `PHN_DIM=58`, or renderer change was made. `van → e` is recorded as **CURRENT BEHAVIOR**, never as an approved mapping. Repo head `b2eaa49`; this session adds only the two evidence files above (untracked additions; the Layer-6 modified/untracked pair is untouched).

---

## 1. Q1 — Does `van` exist in the official annotations? (ruling step 1: sample list)

**YES — 144 occurrences, independently re-derived (Rev 2's figure reproduced, not adopted).**

| Measurement | Value |
|:--|:--|
| Source of record | `data_pipeline/trackb_opencpop/test-0000{0,1,2}-of-00005.parquet` — 3 shards present × 1080 rows = **3,240 rows** |
| `van` occurrences / rows | **144 / 144** (one `van` per affected row) |
| Distinct base segments | **8** — `2044001637, 2044001654, 2044001669, 2092003434, 2093003454, 2100003715, 2100003743, 2100003751`, each sung by **18** singers (8 × 18 = 144) |
| Independent cross-check `data02_out/ann` | 3,240 files, key `phn`, **144** in 144 files — and **all 59 token counts match the parquet exactly** (`annotation_counts_match_source_of_record = true`) |
| Cross-check `data03_v40_out/opencpop/ann` | 2,967 files, key `phonemes`, **144** in 144 files |
| Corpus token inventory | **59 = frozen 58-vocab + `van`**; `corpus − vocab = ["van"]` (the only OOV token), `vocab − corpus = []` |
| Contexts (official transcription) | `… y van AP` ("yuan"), `… AP y van f en` ("yuan fen"), `… b ian y van x iang sh i …` ("bian yuan xiang shi") — `van` is the *üan* final after `y` |

**Caveat (recorded, not a blocker):** shards `test-0000{3,4}-of-00005` were never downloaded, so 144 is complete over the local source-of-record set — which is exactly the 3,240-row annotation set every downstream consumer uses (`data02` was counted from it and matches token-for-token). It is corpus-complete, not upstream-download-complete.

## 2. Q2 — What does each path do with `van`? (ruling step 2: full trace)

| Path | Location | What happens to `van` | Status |
|:--|:--|:--|:--|
| **encoder-1** (Stage-2 builder) | `stg2_cloud_prep.py:75-79` (`:77` fallback, `:78` `PHN_IDX.get(p, PHN_IDX[SP])`) | code resolve → **SP column 56** via the silent default branch (no `van` entry in `FALLBACK:45`) | artifact `stg2_corpus.npz` **never produced** (builder terminated 2026-09-22, re-targeted to real geometry) |
| **encoder-2** (real geometry, the shipped corpus) | `data_pipeline/data03_stg2_real_geo.py:428-431` | code resolve → **SP column 56**; in the shipped npz the SP write lands on the *token-table* segment in **144/144** rows, while the **true `van` frames** carry: all-zero **54** rows / a wrong token **72** rows (`en` 18, `iang` 18, `an` 36) / SP **18** rows (coincidental position). Frame totals for `van`: 378 rule-matched / 1,188 other-token / 2,358 zero of 3,924 | **`van → SP` occurs, but not cleanly "silently" — it is a default branch, and the frames it lands on are mostly not `van`'s frames (see §7)** |
| **encoder-3** (OpenSinger branch) | `data_pipeline/data03_stg2_real_geo_os.py:204-209` (per-segment loop, `map_token:65`) | → **SP** on the **true `van` frames**, verified 6/6 selected OpenSinger rows containing `van` (labels: 42,352 utts, 3,030 contain `van`, 3,211 occ) | correct pairing; still the SP bucket for identity |
| **geometry (train-free anchor)** | `verify_b_b04.py:83` `"van": "e"` in `NUCLEUS` (+ generic `final_nucleus:134-135 → 'e'`) | → **nucleus `e`**, consumed by `schedule_19` → a19 targets | **CURRENT BEHAVIOR — the only `van → e` site in shipped code** |
| **geometry (real-geometry planner)** | `data_pipeline/data03_stg2_real_geo.py:80` `VOWEL_LIKE = set(FINALS) ∪ {v, er}` — `van` ∉ it; `plan_windows:301` | → **skipped**: no inversion window, a19 keeps the **REST prior**, `qg = 0` (measured: REST anchor 115/144 rows, `qg>0` on 29/144) | a *third* geometry answer for the same token |
| **renderer / runtime** | `score_interpreter.py:49-54` (`van ∈ FINALS`), `:159` syllable parse, `:67-78` `final_openness → 1.0`, `:60` `PHN_DUR SP/AP = 0` | → **genuine syllable final, openness 1.0** (open, /a/-like); `SP`/`AP` are pause syllables | `van → e` is *not* the renderer's answer — the renderer has always known `van` |

**Van-to-e verified in shipped code:** yes, exactly one occurrence, `verify_b_b04.py:83` — recorded as current behavior of the train-free anchor table only.

## 3. Q3 — Do the paths agree? (acceptance question 3)

**DIVERGENT.** Four different outcomes for one input token, none agreeing:

1. renderer/runtime — a real open syllable final (openness 1.0);
2. train-free geometry anchor — nucleus `e`;
3. real-geometry planner — non-vowel → REST posture prior, `qg = 0`;
4. encoders — SP bucket (encoder-3, and encoder-2's stray write) / all-zero or a wrong token on the true frames (encoder-2).

## 4. Ruling step 3 — is `van → SP` silent? Is `van → e` shipped?

- **`van → SP` occurs silently:** yes as *mechanism* — it is the default branch of `PHN_IDX.get(p, PHN_IDX[SP])` (`stg2_cloud_prep.py:78`), reached because `FALLBACK:45` has no `van`. There is no warning, counter, or OOV flag on that branch (`oov_found:90-91` only bounds-checks frame indices, so the "OOV impossible by construction" comment above it is unfalsifiable by its own instrument). Caveat for the record: in encoder-2 it is *silent* but not *faithful* — the zip defect (§7) puts that SP on the wrong frames in 126/144 rows.
- **`van → e` exists in shipped code:** yes, `verify_b_b04.py:83` only.

## 5. Ruling step 4 — what is `SP`?

`SP` is **not a single state**; the same column carries three different things:

| Layer | Meaning of SP |
|:--|:--|
| Corpus | a genuine **short pause** token (`AP` = breath pause) — `score_interpreter.py:16`, `PHN_DUR {"SP":0.0,"AP":0.0}:60` |
| Geometry | **REST anchor** — a neutral mid-central rest *posture* (`verify_b_b04` anchor19) |
| Encoders, as used | the **silent unknown/OOV bucket** — `PHN_IDX.get(tok, PHN_IDX[SP])` maps any unregistered token onto it |
| Encoder-2 extra | a fourth state exists on the wire: **all-zero one-hot** frames past the truncated zip (neither a token nor SP) |

So `is_true_silence = false`, `is_unknown_bucket_in_code = true`: SP doubles as silence *and* as the unknown bucket, which is precisely why `van → SP` conflates a vowel final with a pause without ever raising.

## 6. Ruling step 5 — `idx_map` vs frozen vocabulary, and the actual call path

- `stg2_seam_contract.json → phoneme_vocab.idx_map`: **58 entries, same token set as code `PHN_IDX`**, but **56/58 indices disagree** (only `SP=56` and `AP=57` coincide). Contract order is initials-first (`b,p,m,f,d,t,n,l,g,k,h,j,…`); code order is `sorted(…) + [SP, AP]` (`stg2_cloud_prep.py:48-49`). → **not item-for-item consistent.**
- `van` is absent from **both** (it has no slot in either).
- **Actual call path does not use the contract mapping:** no shipped consumer reads `phoneme_vocab.idx_map`; all three encoders import code `PHN_IDX` (enc-2 via `data03_stg2_real_geo.py:62`). Confirmed against tensor output — the built npz has SP in column **56** (code order), not the contract's position. Seam state `REGISTERED_NOT_APPLIED`, `seam_edit_applied = false`.
- Per the ruling's second distinction: this is a **latent contract conflict, not a proven runtime mismatch** — no runtime scramble has occurred because nothing consumes the contract file. Regenerating `idx_map` from the frozen vocabulary remains the separate parallel queue item (out of VAN-01 scope).

## 7. Acceptance artifact — per-token, per-path mapping table

59 rows = all corpus tokens. "enc-2 actual frames" is the measured write in the shipped `stg2_corpus_real.npz` (pairing correctness of the zip), not the code's intent.

| raw token | n (SoR) | vocab slot | enc-1 (code) | enc-2 (code) | enc-2 actual frames in shipped npz | enc-3 (code) | geometry path | renderer/runtime | semantic status |
|:--|--:|:--|:--|:--|:--|:--|:--|:--|:--|
| AP | 4068 | yes | AP | AP | partial (7380/123606 correct) | AP | REST (pause) | pause (AP) | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| SP | 4392 | yes | SP | SP | partial (6876/84150 correct) | SP | REST (pause) | pause (SP) | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| a | 810 | yes | a | a | partial (4788/14058 correct) | a | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ai | 2862 | yes | ai | ai | partial (14598/102582 correct) | ai | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| an | 1260 | yes | an | an | partial (9324/32454 correct) | an | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ang | 846 | yes | ang | ang | partial (6894/26766 correct) | ang | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ao | 864 | yes | ao | ao | partial (3384/29070 correct) | ao | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| b | 1296 | yes | b | b | partial (2340/6174 correct) | b | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| c | 720 | yes | c | c | partial (1548/7164 correct) | c | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ch | 1008 | yes | ch | ch | partial (3456/9864 correct) | ch | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| d | 2988 | yes | d | d | partial (3096/14310 correct) | d | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| e | 4104 | yes | e | e | partial (20988/100008 correct) | e | nucleus=e | syllable final, openness 0.6 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ei | 1026 | yes | ei | ei | partial (8370/25092 correct) | ei | nucleus=e | syllable final, openness 0.6 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| en | 864 | yes | en | en | partial (7236/20394 correct) | en | nucleus=e | syllable final, openness 0.6 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| eng | 1440 | yes | eng | eng | partial (8514/32832 correct) | eng | nucleus=e | syllable final, openness 0.6 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| er | 270 | yes | er | er | partial (2340/8046 correct) | er | nucleus=er | syllable final, openness 0.6 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| f | 504 | yes | f | f | partial (2394/5706 correct) | f | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| g | 1602 | yes | g | g | partial (2214/5490 correct) | g | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| h | 1422 | yes | h | h | partial (5004/13086 correct) | h | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| i | 4392 | yes | i | i | partial (25470/108954 correct) | i | nucleus=i | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ia | 180 | yes | ia | ia | partial (648/7272 correct) | ia | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ian | 1188 | yes | ian | ian | partial (8010/40500 correct) | ian | nucleus=e | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| iang | 648 | yes | iang | iang | partial (10764/20412 correct) | iang | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| iao | 360 | yes | iao | iao | partial (1008/13104 correct) | iao | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ie | 378 | yes | ie | ie | partial (2322/10926 correct) | ie | nucleus=e | syllable final, openness 0.6 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| in | 648 | yes | in | in | partial (3384/32868 correct) | in | nucleus=i | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ing | 1818 | yes | ing | ing | partial (11160/84204 correct) | ing | nucleus=i | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| iu | 306 | yes | iu | iu | partial (2898/6300 correct) | iu | nucleus=o | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| j | 1512 | yes | j | j | partial (3510/11790 correct) | j | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| k | 558 | yes | k | k | partial (432/3654 correct) | k | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| l | 1440 | yes | l | l | partial (3546/11124 correct) | l | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| m | 1368 | yes | m | m | partial (2682/13158 correct) | m | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| n | 1512 | yes | n | n | partial (4464/11286 correct) | n | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| o | 1980 | yes | o | o | partial (17928/50076 correct) | o | nucleus=o | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ong | 1710 | yes | ong | ong | partial (6066/50112 correct) | ong | nucleus=o | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ou | 1728 | yes | ou | ou | partial (15336/53694 correct) | ou | nucleus=o | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| p | 360 | yes | p | p | partial (702/1998 correct) | p | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| q | 810 | yes | q | q | partial (3798/10242 correct) | q | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| r | 630 | yes | r | r | partial (2862/5076 correct) | r | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| s | 360 | yes | s | s | partial (2538/4266 correct) | s | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| sh | 3024 | yes | sh | sh | partial (15588/42876 correct) | sh | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| t | 1026 | yes | t | t | partial (3258/7722 correct) | t | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| u | 1404 | yes | u | u | partial (14220/28350 correct) | u | nucleus=u | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ua | 342 | yes | ua | ua | partial (2772/6984 correct) | ua | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| uai | 378 | yes | uai | uai | partial (3690/9630 correct) | uai | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| uan | 396 | yes | uan | uan | partial (4356/8730 correct) | uan | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| uang | 414 | yes | uang | uang | partial (5670/20430 correct) | uang | nucleus=a | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| ui | 486 | yes | ui | ui | partial (4320/12366 correct) | ui | nucleus=e | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| un | 234 | yes | un | un | partial (2232/7704 correct) | un | nucleus=e | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| uo | 1386 | yes | uo | uo | partial (10512/40806 correct) | uo | nucleus=o | syllable final, openness 1.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| v | 540 | yes | v | v | partial (5508/14454 correct) | v | nucleus=v | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| van | 144 | **NO** | SP | SP | no vocab slot -> code rule = SP bucket; on the true frames: 378 rule-matched / 1188 other-token / 2358 zero | SP | nucleus=e | syllable final, openness 1.0 | DIVERGENT (no vocab slot: encoders=SP-bucket/zero, geometry=e, renderer=open final) |
| ve | 90 | yes | ve | ve | partial (1062/1908 correct) | ve | nucleus=e | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| vn | 18 | yes | vn | vn | misaligned (0 frames correct; 990 other-token, 0 zero) | vn | nucleus=v | syllable final, openness 0.0 | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| w | 2178 | yes | w | w | partial (7020/15462 correct) | w | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| x | 1422 | yes | x | x | partial (9882/20556 correct) | x | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| y | 3060 | yes | y | y | partial (7794/26910 correct) | y | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| z | 1404 | yes | z | z | partial (4878/12528 correct) | z | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |
| zh | 1746 | yes | zh | zh | partial (6336/11952 correct) | zh | onset bridge (None) | onset consonant | ENCODER_MISALIGNED (token mapped correctly by code; frame assignment wrong) |

**Read-out:** every in-vocab token is mapped correctly *by code* but mis-paired *by frame* in encoder-2 (all 58 rows partial/misaligned; `vn` has **0** correct frames); `van` is the single row where the four paths assign different **semantic identities** — hence `DIVERGENT`.

### Adjacent finding `ADJ-VAN01-01` (surfaced by step 2; fixing it is out of this diagnosis's scope)

The trace cannot be done honestly without reporting what actually reaches the tensor, which exposed a frame-level defect independent of `van`'s identity:

- **Mechanism:** `build_phn_timeline` (`score_interpreter.py:282-310`) returns `tokens` as the **distinct first-appearance table**, but `stg2_cloud_prep.py:76` and `data03_stg2_real_geo.py:299/:429` `zip` it against the **per-segment span list** → truncation at `len(tokens)` plus off-by-k mis-pairing for the rest.
- **Blast radius (measured):** **3,204/3,240** rows pair-misaligned; **566,730/1,511,046 = 37.51%** of all frames written as all-zero one-hot; all 58 in-vocab tokens carry wrong-frame writes; encoder-2 rows are the first 3,240 of the 3,544-utterance merged Stage-2 training corpus.
- **Not present in encoder-3** (per-segment loop — verified 6/6 rows) and encoder-1's output was never produced.
- **Why no gate caught it:** `verify_stg2_real_geo.py:91-115` G1_schema checks keys/shapes/ranges/off-final-qg only — there is no phoneme-semantic or frame-alignment check in the suite.
- **Recommended handling:** register as a candidate output-correctness defect for a **separate DR** (ruling §3 category 1: identify mechanism → authorize minimal change → regression certification). Not fixed here — diagnosis-only scope. **Status since 2026-10-06: INITIATED as an independent item by `docs/rulings/Principal_Ruling_VAN01_Status_Separation_2026-10-06.md` — it must not be folded into any future VAN-01 fix (separate failure mechanism; folding would contaminate VAN-01's causal boundary and destroy before/after attribution), and it also stands as a candidate validation coverage-gap item.**

## 8. Q4 + verdict

**Q4 — did `van` enter training/production flow?**
- **Stage-2 training data flow: YES.** `data03_stg2_real_geo_merged/merge_meta.json` → `trainer = train_stg2_core.py --corpus stg2_corpus_merged.npz`, `n = 3,544` = encoder-2 rows (3,240, including the 144 `van` rows) + 304 OpenSinger rows; arm logs `3544 utt; train=3152 holdout=392`; artifacts `stg2_arm1_out/stg2_core.pt`, `stg2_arm2_out/stg2_core.pt` exist. `van` is therefore conditioning in the trained Stage-2 core's inputs — in a wrong state.
- **Shipping runtime flow: NO.** The shipping joint graph carries no phoneme input at all (`m6` seam `REGISTERED_NOT_APPLIED`, `m6_flowmatch.py:334`); `van` is absent at runtime.

**Classification:** `van` exists (Q1) + paths diverge (Q3) + entered the training data flow (Q4) →
**`IDENTITY-INPUT CONTRACT VIOLATION / OPEN`** — queue step 2 (the coverage-scheme ruling among the three options) is unblocked and must decide on this evidence. Per the ruling, corpus-side remapping must carry a proof that it does not systematically merge distinct finals, and neither `van → e` nor `PHN_DIM` expansion is approved by this diagnosis.

## 9. Post-execution ruling (2026-10-06) — statuses frozen

Filed as `docs/rulings/Principal_Ruling_VAN01_Status_Separation_2026-10-06.md`, received after this report's evidence was committed. The principal rules that **the VAN-01 outcome is an executed fact, not a restatement of Rev 2**, and freezes:

- **(1)-a — CLOSED / EXECUTED.** The 14/14 PASS closes the diagnostic loop for this phase (144/144 · both annotation exports consistent · 58 frozen + `van` · four-path divergence points located · idx_map confirmed as a *latent* contract conflict, not a runtime call-site mismatch · Stage-2 inclusion verified · PHN_DIM/renderer/threshold/mapping untouched). **Not to be reopened** to "clean it up in passing."
- **(1)-b — OPEN, audit-first.** The 56/58 mismatch is confirmed, and no call site consumes the contract mapping — so the next action is the **call-chain audit**, *then* the classification "contract that must be fixed" vs "historical artifact inconsistent with the actual indexing system." **No premature conclusions.**
- **Stage-2 → shipping runtime 断层 — OPEN, the priority item** (it touches the production boundary of Identity Input), but **gated**: before any runtime touch, the four-path semantics of `van` must be defined consistently — *is `van` a genuine executable Identity, a special control token, or a token that exists only in the training input space and does not enter the phoneme runtime?*
- **ADJ-VAN01-01 — INITIATED as an independent item**, separate DR candidate, **must not be merged into the VAN-01 fix**; also a candidate validation coverage-gap issue (no gate captured it).

**Frozen status tree (verbatim as ruled):**

```text
VAN-01
├─ (1)-a token-chain diagnosis      CLOSED / EXECUTED
│
├─ (1)-b idx_map regeneration       OPEN
│
├─ Stage-2 → runtime contract       OPEN
│
└─ ADJ-VAN01-01 frame-zip
       └─ separate DR candidate
```

**Registered limits of this report (ruling's words):** current evidence is *sufficient to show the system's semantics for `van` are inconsistent, but not sufficient to adjudicate its final semantics*; severity stays **`IDENTITY-INPUT CONTRACT VIOLATION`** (not "adding a new OOV token"); next step is a **contract-level disposition, not a code patch** — no `PHN_DIM`, renderer, or threshold modification, and no direct move of `van` out of the SP bucket.

---

*Registered 2026-10-06: README decision log + doc map, Rev 2 disposition §3 item 1 (EXECUTED) and §1 premise row (resolved), external-knowledge audit §VI.7 item 1, PROJECT_ARTIFACT_INDEX. Diagnosis-only; no mapping, dimension, renderer, gate, or threshold was changed. §9 added on receipt of `docs/rulings/Principal_Ruling_VAN01_Status_Separation_2026-10-06.md` (statuses frozen; still zero code/contract change).*

**Queue pointer (2026-10-06, does NOT reopen this diagnosis):** queue step ①-b executed and **adjudicated** — `docs/reports/DSS_IDXMAP_Callchain_Audit_2026-10-06.md` (read-only audit, evidence `DSS_project/analyze_idx_map_callchain_out.json` 20/20 PASS) → third ruling `docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`: **①-b CLOSED / CLASSIFIED (historical artifact, non-authoritative; no regeneration/revision/reinstatement)** and **four-path `van` semantics RULED C: training-input-space-only** (A rejected, B not approved; boundary condition: no runtime path may treat `van` as executable phoneme identity until a formal Identity registration). Boundary-contract disposition: **filed and ADOPTED the same day** (C1–C5 adopted · D1–D7 accepted as pending ledger, nothing authorized · C3 seam hard hold — fourth ruling `docs/rulings/Principal_Ruling_Stage2_Runtime_Boundary_C1C5_Adoption_2026-10-06.md`); next queue = **D1 coverage-option adjudication (adjudication, not implementation)**; `ADJ-VAN01-01` remains INITIATED / NOT OPEN and opens only after boundary closure. This report's §9 statuses otherwise stand as frozen (①-a CLOSED; severity `IDENTITY-INPUT CONTRACT VIOLATION`; non-approvals unchanged).
