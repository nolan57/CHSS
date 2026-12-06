# DSS E2E-01 E2E Rendering Evaluation — PRE-REGISTRATION DR (2026-10-08)

- **Date:** 2026-10-08
- **Governing adoption:** `D:\Docs\SS\docs/reports/DSS_WhatHow_E2E_Path_Adoption_2026-10-08.md` (E0 freeze + ruled Decision Box D1–D3 + Case A/B/C route controller) and `D:\Docs\SS\docs/design/DSS_WhatHow_E2E_Execution_Checklist.md` (E1-1..E1-5).
- **Registered at repo head:** `716273d` — **BEFORE any stimulus exists**. No E2E-01 stimulus, sheet, or key file exists at registration.
- **Scope:** this DR freezes the E1 design. It authorizes stimulus CONSTRUCTION only. Renderer, engine, thresholds, and all standing freezes are untouched.
- **Supersedes for E1 purposes:** nothing. JUI-01/DVI-01/DVI-02 remain frozen terminal evidence (adoption §4).

---

## 1. Purpose — one engineering question

> Does the local residual (the JUI-01 `/di/`→爸 i→a-family identity confusion, exploratory evidence) actually propagate into full words, short phrases, and final rendering quality?

E1 is **not another L6 gate**. Round 1 registers **no PASS/FAIL gates**; it produces diagnostic and architectural decision data that routes to Case A / B / C (adoption §6). H1 (Physics Core has WHAT right) and H2 (HOW can be made natural without breaking WHAT) are tested at the product level.

## 2. Frozen by this DR (until a registered amendment)

Stimulus matrix and selection rule (§3) · render path and natF0 rule (§4) · natural reference source and processing (§5) · isolated bridge block (§6) · trial design, questionnaires, randomization, seeds (§7) · session-validity rules and verdict strings (§8) · readout and routing bands (§9) · evidence schema (§10) · presentation audio format (§16 kHz mono, both arms).

## 3. Stimulus matrix — 15 full targets

**Unit of selection = chunk**: maximal run of phones between consecutive `SP`/`AP` boundaries inside one ann segment (`data_pipeline/data02_out/ann/*.json`, OpenCPOP format; `phn` / `phn_start_time` / `phn_end_time` / `note_midi` / `note_start_times` / `note_end_times`), with the matching real wav `data_pipeline/data02_out/real/<segment_id>.wav`. Whole segment used if no internal SP/AP boundary.

**Nucleus counting:** pure-i nucleus = a phone token exactly `i` (the residual carrier class per JUI-01 `/di/`; diphthongal/nasal finals such as `in`/`ian` are NOT counted). `d`+`i` adjacency = phone tokens `["d","i"]` consecutive (the literal residual syllable).

| Category | Rule | Count | Purpose |
|:--|:--|:--|:--|
| **known-residual** | ≥ 2 pure-i nuclei AND ≥ 1 `d`+`i` adjacency | 5 | does the /di/-type residual enter continuous context? |
| **mixed** | exactly 1 pure-i nucleus | 5 | do local issues contaminate full rendering? |
| **normal** | 0 pure-i nuclei | 5 | baseline |

**Length classes** by nucleus count: `word` = 2–3 nuclei · `phrase` = 4–6 · `sentence` = ≥ 7. Allocation per category: 2 word + 2 phrase + 1 sentence (15 total). Chunk duration must lie in [0.8, 8.0] s.

**Eligibility extras:** singer = 10 preferred (same singer as the `real_syl` / JUI-01 natural cuts — cross-experiment continuity); if a (category, length) cell cannot be filled from singer 10, remaining singers fill it in ascending `segment_id` order, and the builder records the substitution per target. No chunk used twice.

**Deterministic selection:** eligible chunks per cell sorted by `(segment_id, chunk_start_s)`; first N taken. Package seed `20261008` governs only trial order and arm randomization (§7) — selection itself is rule-deterministic. If any cell has < N eligible chunks, the build **GATE_FAILs** (registered amendment required; no substitution rule invented post-hoc).

## 4. Render path — frozen chain, natF0, byte-parity gate

**Chain (existing, validated; zero code change to renderer/engine/gate modules):**

```text
ann chunk -> score_interpreter.from_opencpop_ann -> build_phn_timeline (real phn timing)
  -> verify_b_b04.schedule_19 (per-frame A_19) -> verify_b_b04.up44
  -> GeometryAdapter 19->44 (geometry contract D6/D7) -> tract render at per-note f0
  -> 16 kHz mono WAV
```

- **natF0 rule (JUI-01 lesson — register asymmetry is the known confound):** the DSS arm carries the chunk's own melody: per note, `f0 = 440 * 2**((note_midi-69)/12)` Hz held over `[note_start, note_end]`; notes are the chunk's own `note_midi` sequence. Melody/timing therefore match the natural reference by construction.
- **f0 argument precedent:** f0 enters as the existing engine `f0` parameter (cf. JUI-01 Clarification 2: "No renderer code change — only the f0 argument"). `verify_b_b02.render_transition_16k` and all engine modules remain **byte-unmodified**.
- **G-parity (machine gate, must pass before any listening):** the builder's constant-f0 render (`f0 = 200.0`, the wrapper's own `F0`) must reproduce `verify_b_b02.render_transition_16k` output **byte-identically (SHA-16 match)** on 3 registered probe chunks. This proves the builder did not fork the production path.
- Renderer FROZEN (PCF-1 carrier, FE-AE-01 post-remediation) — unchanged by this DR.

## 5. Natural reference — source and presentation processing

- **Source:** the chunk's own real recording (`data_pipeline/data02_out/real/<segment_id>.wav`, 48 kHz) — same singer, same melody, same timing as the DSS arm. Provenance recorded per target (segment_id, chunk bounds, wav sha16).
- **F0 instrument:** `analyze_real_syl_cuts.est_f0_pyin` (the corpus instrument) measures per-note realized F0 on the natural span; recorded in keys as reference metadata (no gating function).
- **Presentation processing (BOTH arms, identical chain):** resample to **16 kHz mono** (bandwidth parity — a 48 kHz natural vs 16 kHz DSS pair would be identifiable on bandwidth alone), RMS-normalize to the registered target RMS (JUI-01 `write_wav_rms` convention), 35 ms release fade. Reference presentation = the same 16 kHz file before arm-level processing is applied… **frozen precisely:** Reference = natural span after the identical presentation chain; the **natural arm** = that same processed file; the **DSS arm** = DSS render through the same chain. Registered limitation L1 (§12): the natural arm is the same take as the Reference (single-take corpus) → Q1 has an expected ceiling; see §7.

## 6. Isolated bridge block — byte-frozen reuse (checklist §1.4 Q3 = YES)

10 context trials reused **byte-frozen** from registered evidence (no re-render, no re-cut):

- 5 JUI-01 DSS units (`rq_gt_pair/l6_jui01/` dss_01..05, natF0 rerun renders) and their 5 paired natural cuts (`rq_gt_pair/real_syl/` cut ids per JUI-01 keys).
- Presented with the same acceptability question (Q2 only, no Q1).
- **Not part of the 15-target primary contrast.** Function: within-experiment bridge tying the E1 span ratings back to the residual evidence on the audited CV realization family (limitation L2, §12).

## 7. Trial design (round 1 — keep it simple)

**Session = 18 primary trials + 10 bridge trials = 28 trials.**

- **Q1 reference preference:** Reference (natural, played first) → Sample A / Sample B = {natural arm, DSS arm}, order randomized per trial. Question: *"Which sample is closer to the Reference?"* (forced choice A/B).
- **Q2 overall acceptability (1–5), DSS arm only:** *"As the target word/phrase, does this DSS rendering sound overall correct and natural?"* — 1 = clearly wrong · 2 = noticeable problems · 3 = mostly acceptable · 4 = good · 5 = very good.
- **Sentinels (3 of the 18 primary trials; attention design, NOT identity catches):** the DSS arm is replaced by a registered gross degradation of the same chunk — 50 ms grain shuffle (seeded by `20261008`) + 20% additive pink noise. Expected response: natural arm preferred AND Q2 ≤ 2. **No identity-classification catches anywhere in E1** — the JUI-01 other-class catch incompatibility (adoption D2) is designed out by construction. One sentinel per category.
- **Randomization (seed `20261008`, recorded per trial in keys):** trial order shuffled; Q1 arm order (natural-first vs DSS-first) counterbalanced within each category; bridge trials interleaved after trial 9.
- **No post-hoc exclusion of any trial or listener.**

## 8. Session validity and verdict strings

| Rule | Value |
|:--|:--|
| Completeness | all 28 trials answered, else `NO_VERDICT_EXECUTION_INVALID` |
| Sentinels | ≥ 2/3 correctly detected (natural preferred AND Q2 ≤ 2), else `NO_VERDICT_SESSION_INVALID` |
| Attestation | listener attestation recorded (ATTESTED provenance convention carried) |
| Exclusion | none post-hoc; invalid sessions are reported, never repaired |

**Verdict strings (scorer-emitted, routing not gating):** `E2E1_CASE_A` / `E2E1_CASE_B` / `E2E1_CASE_C` / `E2E1_DIRECTIONAL_BAND` / `NO_VERDICT_SESSION_INVALID` / `NO_VERDICT_EXECUTION_INVALID`. Single-listener sessions are directional by standing convention (panel N≥5 upgrades, never retro-gates).

## 9. Readout and routing (bands are routing conventions, NOT gates)

**Primary contrast: Q2 acceptability, known-residual vs normal (mixed reported separately). NOT the average score.**

Let `Δ = mean(Q2 | normal) − mean(Q2 | known-residual)` on a valid session. Q1 preference rates per category are corroborating readouts (see limitation L1).

| Order of tests | Condition | Verdict / route |
|:--|:--|:--|
| 1 (both-poor first) | `mean(Q2 | normal) ≤ 3.0` AND `mean(Q2 | known-residual) ≤ 3.0` | **`E2E1_CASE_C`** → open E2 synthetic perturbation (NOT D8/D9) |
| 2 | `Δ ≥ 1.0` (residual targets clearly worse; difference stably associated with the i→a-family residual class) | **`E2E1_CASE_A`** → targeted-localization DR becomes authorized to open (investigation only; not a patch authorization) |
| 3 | `Δ < 0.5` | **`E2E1_CASE_B`** → STOP localization; register the scientific result: isolated perceptual imperfection ≠ product defect; renderer stays frozen |
| 4 | `0.5 ≤ Δ < 1.0` | **`E2E1_DIRECTIONAL_BAND`** → report as directional; N≥5 panel may be run to break the band; **no localization opens** until a panel confirms Case A |

The numeric bands (3.0 / 1.0 / 0.5) are **decision bands taken from the guidance's own worked examples** (4.1/4.0 → stop; 4.2/2.8 → product issue) — registered as routing conventions, explicitly **not** statistical significance claims on n=5; they may be recalibrated only by a registered amendment with panel data.

## 10. Evidence schema

| Artifact | Path | Role |
|:--|:--|:--|
| Builder | `build_e2e01_gate.py` | selection + render + cut + sheets + machine gates |
| Build evidence | `build_e2e01_gate_out.json` | G1 selection-rule conformance + eligible-pool counts · **G2 byte-parity vs `render_transition_16k` at f0=200 (3 probes, SHA-16)** · G3 provenance sha16 recorded post-write for every wav/key · G4 sheet node-check + no leaks · G5 audio finite, peak ≤ 0.95, per-arm RMS within ±0.5 dB |
| Package | `rq_gt_pair/e2e01/` | neutral wav names (ref/a/b per trial), HTML sheets, per-session keys in `rq_gt_pair/e2e01/e2e01_keys/` |
| Scorer | `score_e2e01.py` | validity (§8) + readout (§9) + route verdict |
| Score evidence | `score_e2e01_out.json` | per-trial table, per-category means, Δ, sentinel results, verdict string |

Keys record per trial: chunk provenance (segment_id, bounds, wav sha16), category, length class, render f0 trace (per-note), arm randomization, sentinel flag, seed. Wavs stay local per git policy; keys/sheets/JSON committed.

## 11. Prohibitions (this DR authorizes nothing else)

- No renderer / engine / gate-module code change (f0 argument only; G2 proves byte-identity of the builder path).
- No Layer-6 threshold change; no new PASS/FAIL bar (bands §9 are routing conventions).
- No JUI-01 catch-design rerun (adoption D2) — and no identity-classification catches in E1.
- No new localization stage may open on any E1 outcome except confirmed Case A (panel-confirmed if in the directional band).
- DVI-02 panel completion and D1 adjudication remain bounded close-out work; they never block E1 and never reopen the ladder (adoption D1).
- No claimed result without a committed `*_out.json`.

## 12. Registered limitations

- **L1 Q1 ceiling:** single-take corpus ⇒ the natural arm equals the Reference take (after identical processing) ⇒ Q1 expected to ceiling toward the natural arm. Q1 functions as anchor + catastrophic-failure detector; the **primary** readout is Q2 (registered before listening; not a post-hoc excuse).
- **L2 cross-realization-family:** the residual evidence (JUI-01/DVI) was measured on the audited CV realization family (`render_audition_runtime`); E1 spans render through the Route-B train-free utterance chain. E1 tests product relevance of the residual **class** (pure-i / `d`+`i` content), not mechanism identity. If Case A fires, localization re-entry must **first** re-attribute the residual within the utterance family.
- **L3 single-listener pilot:** directional by convention; panel N≥5 upgrades.
- **L4 presentation bandwidth:** 16 kHz presentation on both arms deliberately removes bandwidth as a cue (registered as a design choice, not a defect).

## 13. Checklist §1.4 open questions — resolved here

1. **Rendering path:** the frozen B-b train-free utterance chain (§4), natF0 per note, byte-parity gate G2.
2. **Natural reference:** the chunk's own acesinger take (singer 10 preferred), 16 kHz presentation-matched (§5).
3. **Isolated level:** byte-frozen JUI-01 + real_syl reuse as a non-primary bridge block (§6).
4. **Validity design:** completeness + ATTESTED + **sentinel** trials (gross-degradation detection); identity catches designed out (§7–8).

## 14. Registration record

Registered at head `716273d` (2026-10-08) before any stimulus. Next: `build_e2e01_gate.py` (E1-2) → listening (E1-3) → `score_e2e01.py` (E1-4) → route (E1-5).

---

## Amendment 1 (2026-10-08) — E1 corpus-selection amendment: R0 → R1 due to measured corpus infeasibility

- **Ruled by:** principal (2026-10-08), on the build GATE_FAIL decision box. **Approved:** R1 + corpus extension + 2/2/1. **Rejected:** R0 + changed allocation; re-scanning the 89 train shards for `didi`-type structures to preserve R0.
- **Registered BEFORE the builder patch and the re-run** (audit order: amendment → code → evidence).

### A1.1 Trigger — measured infeasibility of the R0 word condition

The build (`build_e2e01_gate_out.json`, commit `37e0748`) measured 0 eligible known-residual word and phrase chunks in the sampling frame then in force (test split = `data02_out`, 3,240 segments). Train-split measurement (`process_trackb_train.py count`, shard `train-00000-of-00089`, 1,130 rows):

| rule | known-residual word / phrase / sentence | mixed w/p/s | normal w/p/s |
|:--|:--|:--|:--|
| R0 (original §3) | **0** / 5 / 14 | 158/338/166 | 411/349/134 |
| R1 (this amendment) | **6** / 21 / 17 | 152/322/163 | 411/349/134 |

R0's word condition (≥2 pure-i nuclei AND ≥1 `d`+`i` adjacency within a 2–3 nucleus chunk) is **infeasible as an operational sampling rule**: the `di` syllable already spends one pure-i nucleus, leaving only `didi`-type structures. Satisfying it would require reverse-engineering corpus search around an artificially imposed formal condition — corpus selection would dominate experimental design. R1 (≥1 literal `d`+`i` adjacent phoneme pair) directly encodes the intended class: **utterances containing the known /di/ residual**. Semantically cleaner, operationally feasible.

### A1.2 Changes (ONLY these two)

1. **known-residual selection rule: R0 → R1**, formulated with precedence for disjointness: `known-residual` = ≥1 `d`+`i` adjacent phoneme pair, **evaluated first**; chunks not in known-residual keep the ORIGINAL definitions (mixed = exactly 1 pure-i nucleus; normal = 0 pure-i). Chunks with ≥2 pure-i nuclei and no `d`+`i` adjacency remain outside the three categories, exactly as under R0. **mixed and normal definitions are textually unchanged.**
2. **Sampling frame: `data02_out` → `data02_out ∪ data02_out_ext`** (`data_pipeline/data02_out_ext/` = train-split segments extracted in OpenCPOP ann/real schema, commit `8267a9b`).

### A1.3 Explicitly NOT changed

15-target total (5+5+5) · 2 word + 2 phrase + 1 sentence per category · normal/mixed definitions · seed `20261008` · Q1/Q2 · scoring · Case A/B/C routing · G1–G5 · renderer/render path · G2 parity · listening protocol.

### A1.4 Record correction (prerequisite of this amendment)

Extraction evidence `data02_out_ext/trackb_ext_extract_out.json` is reconciled as: **10 chunk items written (4 word + 4 phrase + 2 sentence — every requested cell filled)** spanning **9 unique segments**; segment `acesinger_1#2001000016` contributes two different chunks (chunk#0 word `z u g ou d i`; chunk#2 phrase `t ian x van d i zh uan`), so `ann/` and `real/` hold 9 files each (one per segment). The earlier prose "4+4+2 = 9 segments" conflated chunk items with segments — corrected here and in the registries.

### A1.5 Frozen sampling specification (E1 known-residual corpus)

```text
sampling frame = data02_out ∪ data02_out_ext
rule           = R1: ≥1 literal d+i adjacent phoneme pair (precedence-first)
allocation     = 2 word + 2 phrase + 1 sentence
total          = 5 known-residual targets
selection      = deterministic; no post-hoc substitution
if any cell cannot be filled: GATE_FAIL
```

### A1.6 Boundary (results-language rule)

R1 does **not** "prove the /di/ residual". It defines only **which E1 utterances count as residual-containing**. The experimental question remains: *does this known residual cause product-level perceptual degradation within full utterances?* E1 results **must** be written as "targets selected under the preregistered R1 residual-containing operational definition; E1 perception determines whether they exhibit different product-level quality" — never as "R1 targets were selected, therefore they are the residual".

### A1.7 Rejected alternatives (audited)

- **R0 + changed allocation** (residual = phrase+sentence only): rejected — deletes the word level from the residual category by decree instead of by measurement.
- **Re-scan the 89 train shards for `didi`-type words**: rejected — tens of GB of search cost to sustain a sampling rule already falsified by measurement; no scientific gain. The experiment is not a corpus census.

---

## Amendment 2 (2026-10-08) — §7 arithmetic correction (trial counts) + crash record

- **Type:** typo/consistency correction of §7 against the frozen §3 matrix. **No design change.** Registered before the builder fix and the re-run.

### A2.1 Correction

§7 as written said "Session = 18 primary trials + 10 bridge trials = 28 trials" and "Sentinels (3 of the 18 primary trials …)". This is arithmetically inconsistent with the frozen §3 matrix (**15 targets** = 5+5+5) and with §7's own sentinel wording ("the DSS arm is **replaced**" — sentinels are trials of the 15, not additional trials). Corrected specification:

```text
primary trials  = 15 (one per selected target; 3 of them are sentinel trials
                     whose DSS arm is the registered degradation)
bridge trials   = 10 (byte-frozen JUI-01 block, Q2 only)
session         = 15 + 10 = 25 trials
sheet audios    = 15 x 3 + 10 = 55 <audio> elements
```

Everything else in §7–§8 is unchanged (Q1/Q2, randomization seed 20261008, sentinel construction, validity rules, verdict strings). All dependent machine counts in G4 are corrected to match (25/15/10, audio 55, trial ids `e2e01_t01..t25`).

### A2.2 Crash record (audit trail)

The Amendment-1 re-run (launched 2026-10-08 ~14:33) **passed G1 (all checks, 15 targets, 2/2/1 per category) and passed G2 (byte-parity 3/3)**, then crashed in `build_package`'s bridge-interleaving with `IndexError: list index out of range` (`primary[9 + i]` assumed 18 primary trials). The crash occurred after the hard gates and before any package wav was written (package wavs = 0); the run wrote no out JSON (crash before the evidence write), which is itself being hardened — crash evidence will be written going forward. No stimulus exists from that run; nothing to remediate beyond the arithmetic fix.

### A2.3 Verification-check fix record (q1_before_q2)

The next full run generated the complete package (55 wavs) and evaluated **G1 ✓ G2 ✓ G3 ✓ G5 ✓** with G4 failing on the single check `q1_before_q2`. Evidence review of the generated sheet showed the **stimulus package is correct**: pair trials carry Q1 before Q2 (measured positions 247 < 451), bridge trials carry Q2 only with no Q1 (DR §6). The **check** was wrong: it demanded a Q1 marker in every `<fieldset>` block, including bridge blocks where DR §6 deliberately omits Q1. The check is corrected to be kind-aware (pair: Q1 present and before Q2; single: Q1 absent and Q2 present). No stimulus, question, or protocol change.

### A2.4 Sheet presentation fix record (position labels + per-trial Q2 wording)

Pre-listening sheet fix (JUI-01 ergonomics-amendment precedent). Principal review of the generated `g1c_e2e01.html` found: (a) the three `<audio>` players per pair trial carried **no visible position labels** — the listener could not tell which player is the Reference and which are Sample A / Sample B; (b) the Q2 construct ("as the target word/phrase … correct and natural?") appeared only in the header instructions, not on the per-trial Q2 rows. Assessment: (a) is a **template defect, not a design choice** — blindness (DR §7) hides the *roles* (natural vs DSS) but the *positions* are structural and the DR presupposes them; (b) was header-only shorthand. Fix (HTML only; **audio bytes unchanged; roles remain hidden**): each player row is labeled `Reference` / `Sample A` / `Sample B` (bridge: `Rendering`), and every Q2 row carries the full construct wording including "target word/phrase". Registered design note: the "target" is **not displayable as text** — the corpus carries no lyrics (`note_lyrics` is a phoneme placeholder in this dataset); the **Reference audio is the target specification**. G4 gains a `position_labels_present` regression check. No trial, question set, seed, or protocol change; sheet regenerated by a deterministic full builder run.


