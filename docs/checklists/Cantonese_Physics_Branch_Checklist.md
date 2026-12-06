# Cantonese-Exclusive Physics Branch — Execution Checklist

**Document version:** v1.0 (2026-09-25, Tier-1 MVP closed)
**Project:** DSS · **Branch (code):** `cantonese-physics-branch` (in `DSS_project/`) · **Authority docs:** `docs/design/Cantonese_Exclusive_Physics_Synthesis_Proposal.md` v1.1 (Tier structure, gates, branch positioning) + `docs/reports/DSS_Cantonese_Tier1_MVP_Report.md` (Tier-1 evidence)
**Positioning:** Mandarin Route-B mainline untouched — this branch shares L3/FDTD/physical-validation infrastructure and owns its phonological compiler, gesture states, and Cantonese-specific gates. All work items are `can_*`-prefixed new files; `git diff` against Mandarin path stays empty.
**Evidence discipline:** every accepted gate writes a committed `*_out.json` next to its script; TARGET numbers never enter gate criteria; falsified arms are first-class results (inventoried in `can_mvp_out.json`).
**Last updated:** 2026-09-25 (Tier-1 MVP 6/7 machinery PASS + withdrawn length acoustics; Tier-2 opened with CAN-NEG-02/03) · 2026-09-29/30 (CAN-REC-T2 executed + T2 analysis gates measured, rulings D-LEN/D-REG resolved) · **2026-10-30 (status alignment pass): the branch's active continuation is the DR-2 Cantonese Stop Acceptance Arc — see §9; this file's Phase/Tier tables remain at the 2026-09-30 state.**

---

## 📌 PROGRESS SNAPSHOT (2026-09-25)

| Phase | Goal | Items | Status |
|:--|:--|:--|:--|
| **Phase 0 — Sourcing** | Lexicon pinned + record script + exit gate | Track L / Track D | ✅ CAN-PHASE0 4/4 (lexicon sha pin; G-CAN-01 grid; 57-item script; performance takes specified) |
| **Phase 1 — E0 compiler** | Jyutping → gesture score, zero logic errors | G-CAN-01 | ✅ 6/6 (2,167/2,167 syllables; pinjam flagged; deterministic) |
| **Phase 2 — A0 tone model** | Structural tone machinery (no perceptual claims) | G-CAN-02/03 + S1 + Q-T1a precursor | ✅ 6/6 (paired Δ 2.31 dB; corr 0.990; separability 1.54 dB) |
| **Track D — reference audio** | 57 real Lexis syllables landed + QC | CAN-TRACK-D | ✅ 6/6 (50 + 7 canonical-substituted; single high female voice) |
| **Phase 3 — B0 coda layer** | Pressure/velum machines + real-audio signatures | M1/M2/M3 + G-CAN-04/05/06 | ✅ machines + G-CAN-04/05 (sat-order p=∞/t=6/k=5; 16/16 no-release + dur_ratio 0.41; nasal feasibility); G-CAN-06 centrality WITHDRAWN, duration mechanism FALSIFIED (CAN-NEG-01) |
| **Phase 4 — MVP aggregation** | 7 GO conditions + falsified-arm inventory | CAN-MVP-TIER1 | ✅ 6/7 machinery PASS (sole fail MVP-5 withdrawn) — **Tier-1 engineering MVP GO with withdrawn length acoustics** (NOT a full-route validation: physiology/decoupling/singing/perception OPEN) |
| **Tier-2 opening** | D0-pilot FAIL (CAN-NEG-02) · T2-02 withdrawn (CAN-NEG-03) · T2-01/03/04 blocked on recordings | CAN-D0 / CAN-T2 | 🟽 D0-pilot 0–15/28, IQR wild (naive inversion unstable); T2-02 padding-confound; retest needs controlled/continuous recordings |
| **Tier-2 (parked)** | A1/B1/D0/D1 post-evidence upgrades | — | ⬜ separate plan required |
| **Tier-3 (parked)** | C manifold / full twin / FEM B-C / ear optimization | — | ⬜ research, off mainline |
| **Open recording work** | §8 scope landed 2026-09-25/26: 7 pinjam variants (CAN-REC-P) + perf takes (CAN-REC-PERF) | — | ✅ **§8 COMPLETE** — user pool 7×3 pinjam + 21 perf takes, gate **8/8 ALL_PASS**. **Scope guard (3rd-party assessment upheld):** these do NOT cover the Tier-2 gate recordings — T2-01/03/04 stay BLOCKED on a dedicated controlled/continuous session (CAN-REC-T2, see §8); perf glides ≠ tone×melody, intensity ladder ≠ melody variation, no continuous speech, no 2nd speaker. **→ CAN-REC-T2 EXECUTED 2026-09-29 (+ full user-pool re-record): 90-take pool, `can_audio_out.json` 8/8 ALL_PASS (T2 D-classes added to the gate; old 42-take pool archived `user_archive_20260928/`)** |

---

## 1. Phase 0 — Sourcing

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CAN-Phase0-L | Lexicon download + pin + coverage audit (`download_can_lexicon.py`, `analyze_can_lexicon.py`) | none | P0 | data engineer | byte-exact sha256 pin; G-CAN-01 coverage grid ALL PASS | ✅ COMPLETE 2026-09-25: rime-cantonese v2026.08.10, 345,329 bytes, sha `9b053a59…f33013`; 34,362 entries / 2,167 syllables; tones 1–6, entering derivable, stop/nasal codas, syllabic m/ng; evidence `can_lexicon_out.json` |
| CAN-Phase0-D | Record-script build (`build_can_record_script.py`) | CAN-Phase0-L | P0 | data engineer | orthogonal T/C/N/L/S/P coverage, ≤200 items, all everyday characters | ✅ COMPLETE 2026-09-25: 57 items (T18/C9/N6/L10/S7/P7) + glide/hum/effort takes; evidence via `verify_can_phase0.py` → `can_phase0_out.json` 4/4 |
| CAN-TRACK-D | Reference audio landing + QC (`download_can_audio.py`, `verify_can_audio.py`) | CAN-Phase0-D | P0 | data engineer | decode/specs/tone-bands/single-speaker/coverage; audio git-ignored | ✅ COMPLETE 2026-09-25: 50 + 7 canonical-substituted (P-class variants 404 upstream by design, D6 documented 7/7); single high female voice; 16 kHz resamples local-only; evidence `can_audio_out.json` 6/6 + manifest |

## 2. Phase 1 — E0 Jyutping Compiler

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CAN-E0 | Six-input compiler → five-state gesture score (`can_jyutping.py`); tone targets `v0-hypothesis` (structure is contract, values versioned) | CAN-Phase0-L | P0 | algorithm engineer | G-CAN-01 6/6: full-lexicon zero-error parse; checkedness ⟺ entering exact; pinjam flagged never erroring; script self-consistency; determinism | ✅ COMPLETE 2026-09-25: 2,167/2,167, pinjam 25, gesture sha16 `7065a1f4428df0bb`; evidence `can_e0_out.json` + `can_gesture_score.json` |

## 3. Phase 2 — A0 Minimal Laryngeal Model

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CAN-A0 | LF-Rd/OQ/f0-target map + source-quality readouts (`can_tone.py`; NO muscle quadruple — A1 scope) | CAN-E0 | P0 | algorithm engineer | structural gates only: S1 tracking, tract LTI, paired tone→source effect, contour preservation, separability precursor, determinism; NO perceptual claims; physiological interpretation NOT proven; Q-T1d DEFERRED | ✅ COMPLETE 2026-09-25: 54 plateau renders; paired Δ 2.31 dB; corr 0.990 / flat 0.004 / carsep ≥1.22 dB (interaction 0.707 recorded); separability 1.54 dB; evidence `can_a0_out.json` |

## 4. Phase 3 — B0 Coda Event Layer

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CAN-B0 | Pressure 4-state machine + velum schedule + event schedule (`can_coda.py`; NO sensors — B1 scope); real-audio signature gates | CAN-E0, CAN-TRACK-D | P0 | algorithm/DSP engineer | M1/M2/M3 machines; G-CAN-04 (closure+truncation, no-burst); G-CAN-05 (nasal zero, deepening, contexts); G-CAN-06 (centrality; duration mechanism honestly arbitrated) | ✅ COMPLETE 2026-09-25: sat-order p=∞/t=6/k=5; checked 16/16 (dur_ratio 0.41); nasal valley>6dB all, deepen 5/6; spectral centrality WITHDRAWN (unmeasurable), duration mechanism FALSIFIED on citation (**CAN-NEG-01**, §6b); evidence `can_b0_out.json` |

## 5. Phase 4 — MVP Aggregation

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CAN-MVP | 7 GO conditions over sub-evidence + falsified-arm inventory (`verify_can_mvp.py`) | CAN-E0/A0/B0/TRACK-D | P0 | test engineer | 6/7 qualitative machinery GO (MVP-5 withdrawn); negative evidence committed (CAN-NEG-01/02/03) | ✅ COMPLETE 2026-09-25: 6/7 PASS; 13 falsified arms + 2 registered negatives (`can_mvp_out.json` + `can_d0_out.json` + `can_t2_out.json`) |

## 6. Tier-2 Parked (causal order E0 → D0 → A1/B1 → D1; pre-registered gates CAN-T2-01..04)

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CAN-D0 | Audio-only physiological inversion FIRST — PILOT EXECUTED (Q-NOEGG decides EGG purchase; Lexis 57-item set was first input) | CAN-MVP | P0 | research engineer | shared-anatomy clustering (median plausibility + IQR); if unidentifiable, no hardware | 🟽 **PILOT FAIL 2026-09-25 (CAN-NEG-02)**: 0–15/28 measurable, IQR wild — naive formant inversion unstable on high-f0 citation audio; full D0 needs forward-model joint optimization; lower-f0 retest on user recordings |
| CAN-A1 | EGG calibration targeted at D0's source/tract ambiguities | CAN-D0 | P1 | research engineer | Q-T1a–d with recordings | ⬜ PARKED |
| CAN-B1 | Minimal pressure experiment FIRST (predicted -p/-t/-k trajectories vs measured proxy), full aero only after | CAN-MVP | P1 | DSP engineer | pressure-state↔oral-pressure correspondence | ⬜ PARKED |
| CAN-D1 | Audio + EGG inversion | CAN-D0, CAN-A1 | P1 | research engineer | per-parameter recovery errors | ⬜ PARKED |
| CAN-T2-01..04 | Tier-2 gate suite: tone×melody identity / pressure→codas / velum→zero cross-vowel+speaker / citation-vs-continuous length; entry rule: no 97/99-style numeric chasing | Tier-2 items | P0 | test engineer | pre-registered before execution | T2-02 EXECUTED→WITHDRAWN (CAN-NEG-03, padding-confound); **T2-01/03/04 recording material LANDED 2026-09-29 (CAN-REC-T2 executed)** — T21 mel ×18 (si1..si6 la-la-syllable) + sp ×6 (spoken citations) · T23 nasal ×8 (user) + Lexis N-pool (pre-registered 2nd speaker) · T24 cit ×8 + sen ×8 (no-padding discipline per CAN-NEG-03) — **ANALYSIS GATES MEASURED 2026-09-29** (`verify_can_t2.py` extended, 5/10 with T2-02 withdrawn-FAIL; findings, never tuned): **T2-03 ✅ PASS** (user oral-zero 8/8 ≤−6 dB + cross-vowel 6/6 + Lexis 2nd speaker 6/6 antiresonance 21.8–65.3 dB — velum mechanism cross-vowel/speaker CONFIRMED) · **T2-01 ❌ 3/6 = finding**: tone realization is register-dependent — si2 rising (6.25/3.1/1.45 ST) and si4 falling survive across registers; si1 high-level droops at high register, si6 low-level transforms to consistent fall in singing, si5 unstable (path-⑥-relevant) · **T2-04 ❌ a/b + ✅ c = finding**: order-A confirmed by listening; duration is NOT the aa/a carrier in this speaker's citation speech (3/4 pairs inverted) NOR continuous (4/4 inverted) — but the production is style-STABLE (retention 0.83–0.99) → length machinery re-spec decision (quality-based contrast) registered; **RULINGS 2026-09-30: D-LEN = B (perceptual check first); D-REG = B-lite (supplement 2 registers, 5-min session) — **BOTH RESOLVED 2026-09-30**: D-LEN = aa/a contrast PERCEIVABLE 24/24 = 100% (2AFC on own citation takes, tool scoring bug fixed; duration finding stands, quality carries the contrast → length machinery re-spec PROCEEDS as formant-carried) · D-REG = 5-point curves fitted (`can_t2reg_fit.json`), non-monotonic → tone map goes REGISTER-BINNED per-tone target table (5 bins x 6 tones) |

## 6b. Registered negative evidence

| ID | Finding | Status |
|:--|:--|:--|
| CAN-NEG-01 | duration-driven undershoot from identical target FALSIFIED on citation speech (3/5 pairs flipped) | registered 2026-09-25; future B0/B1 must test independently parameterized short-vowel targets |
| CAN-NEG-02 | naive formant-based audio-only coarse-anatomy inversion fails stability on high-f0 citation audio (0–15/28 measurable, length IQR wild; 3 estimator families fail — formant lobes sampled by <2 harmonics is a physical limit) | registered 2026-09-25; full D0 needs forward-model joint optimization; retest on lower-f0 user recordings |
| CAN-NEG-03 | closure-silence metrology VOID on fixed isolated-syllable files (utterance-final closure indistinguishable from padding; dip/duration runs measure padding structure) | registered 2026-09-25; T2-02 withdrawn; rerise + voiced duration survive; retest needs lab-controlled recordings |

## 7. Tier-3 Parked (research, off mainline — NOT started)

| Task ID | Task description | Status |
| :--- | :--- | :--- |
| CAN-C | Articulatory manifold (zero-hardware acoustic-only trajectory prior precursor allowed) | ⬜ PARKED |
| CAN-D-full | Full physiological digital twin | ⬜ PARKED |
| CAN-FEM-BC | 3D fine-structure + fold-solid FEM | ⬜ PARKED |
| CAN-EAR | Donor + ear preference optimization (Q-EAR1/2/3 defined, Tier-3 targets) | ⬜ PARKED |

## 8. Open Recording Work (user-side)

| Task ID | Task description | Status |
| :--- | :--- | :--- |
| CAN-REC-P | 7 pinjam variants (aap2鴨/hap2盒/hok2鶴/dip2碟/gaap2鴿+gap2/gok2角) | ✅ **COMPLETE 2026-09-25** — 7/7 items × 3 takes = 21 takes, D7 `selected=7/7`, D8 no dupes; CAN-056 first copied byte-identical from CAN-055 (defect found post-gate) then genuinely re-recorded as `gap2` (20:58–21:00); gate hardened same day: filename-jyutping validation + **D8 cross-item SHA-256 duplicate check** (negative-tested: planted dup → FAIL, exit 1) → `can_audio_out.json` **8/8 ALL_PASS**. ⚠ CAN-057 `gok2` take1 was destroyed by a test-harness plant collision (analyst error) and **re-recorded 21:18** (56,068 B, distinct) — incident closed, 3-take spec restored |
| CAN-REC-PERF | 5 octave glides + hummed scale + 5 anchors × 3 efforts | ✅ **COMPLETE 2026-09-26** — 21/21 files landed (`PERF_glide1..5` ~14–17 s each on fixed /a/; `PERF_hum`; 15 effort takes si/ji/wai/sam/daai × soft/mid/loud, anchor map in `can_perf_script.txt`); gate `n_perf=21`, **8/8 ALL_PASS** — D7 bad-name check caught `PERF_samloud.wa.wav` typo pre-acceptance (renamed); speaker = same as CAN-051..057. **Does NOT unblock T2-01/03/04** (see CAN-REC-T2) |
| CAN-REC-T2 | **Tier-2 gate recording session (dedicated, controlled/continuous)** — per proposal §11 gate definitions: ① T2-01 melody-varied singing (same tone across ≥2–3 melodies, G-CAN-03 material) ② T2-04 continuous speech (citation-vs-continuous length, G-CAN-06 retest) ③ T2-02 retest material (lab-controlled, known silence structure) ④ T2-03 2nd-speaker nasal/coda contexts (optional — may stay out of single-speaker scope) | ✅ **EXECUTED 2026-09-29** (+ full user-pool re-record): 90-take pool, `can_audio_out.json` 8/8 ALL_PASS (T2 D-classes added to the gate; old 42-take pool archived `user_archive_20260928/`); analysis gates measured 2026-09-29 — **T2-03 PASS, T2-01/T2-04 FAIL-findings** (register-dependent tone realization; duration NOT the aa/a carrier, style-stable) → rulings **D-LEN = B / D-REG = B-lite, BOTH RESOLVED 2026-09-30**. *(This row's older "PENDING (BLOCKED)" text was superseded by the 09-29 execution — see §6b snapshot and the §11f.2b criteria; contradiction fixed 2026-10-30.)* |

---

## 9. Continuation: DR-2 Cantonese Stop Acceptance Arc (2026-10) — tracked elsewhere

The branch's phoneme-inventory work continued in October 2026 as the **DR-2 constrained-learning + Cantonese stop acceptance arc** (commits 4304b44…97a0509, 2026-10-24..30). That arc is tracked in dedicated documents, not here:

- **Live tracker:** `docs/checklists/Project_Causality_V4_Execution_Checklist.md` → "DR-2 Cantonese Stop Acceptance Arc (2026-10-26/30)" section.
- **Gate criteria:** `VERIFICATION_CRITERIA_INDEX.md` §28 (L1 acoustic, M4 locus, PolyU similarity, corpus similarity, ForcedAligner, ASR instrument limitation, harmonic ablation, CV certification G-CV1..5, A8 burst place-cue audit, formal acceptance sets B1f/B2f, composite CI).
- **Narrative authority:** `docs/reports/DSS_Stop_Acceptance_Development_Briefing_2026-10-27.md` (+ addendum).
- **Governing spec:** `docs/design/DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md` (v2.5) + `docs/design/DSS_Stop_Perception_Acceptance_v02_Frozen_2026-10-26.md` (protocol v0.2, FROZEN).

State at the 2026-10-30 alignment pass: formal sets B1f/B2f both **42/60 = 0.700 L3_PASS** (principal option A: freeze + deploy 164 trials to 20–30 participants); HEAD carries compromise per-place burst bands with **A8_FAIL_BLOCKING + PolyU 3/6** — open decision = human listening (HEAD vs the frozen formal builds). Tier-1/Tier-2 tables in this file (§1–§8) are historical for the machinery phase and unchanged.

---

## Standing rules (branch)

1. `can_*`-prefixed new files only; Mandarin path read-only (`git diff` empty at every gate).
2. Every gate writes committed `*_out.json` next to its script; audio/waveforms never committed (`.gitignore` `data_pipeline/can_audio/`).
3. TARGET numbers never enter gate criteria; falsified arms committed alongside passes.
4. This checklist is updated at every phase close, in English.
