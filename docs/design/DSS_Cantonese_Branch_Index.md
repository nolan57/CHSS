# DSS Cantonese Branch — Artifact Index (Code / Data / Evidence / Docs)

> **Purpose:** scoped companion to `PROJECT_ARTIFACT_INDEX.md` for the Cantonese-Exclusive Physics Branch (code branch `cantonese-physics-branch` in `DSS_project/`). Classifies every branch file, data holding, and evidence artifact, and maps each to its governing report/checklist/gate. Mandarin-path files are NOT listed here (branch rule: read-only, `git diff` empty).
> **Generated:** 2026-09-25 (Tier-1 MVP close) · **Authority docs:** `docs/design/Cantonese_Exclusive_Physics_Synthesis_Proposal.md` v1.1 (Tier structure, gates) · `docs/reports/DSS_Cantonese_Tier1_MVP_Report.md` (Tier-1 evidence) · `docs/checklists/Cantonese_Physics_Branch_Checklist.md` (workstream) · criteria `VERIFICATION_CRITERIA_INDEX.md` §11f.
> **Path conventions:** `DSS_project/` paths are inside the git repo (engine + active code). Audio holdings are LOCAL-ONLY (git-ignored, never committed).

---

## 0. Branch Overview

| Item | Value |
|:--|:--|
| code branch | `cantonese-physics-branch` (in `DSS_project/`) |
| file prefix rule | all new files `can_*`-prefixed; Mandarin path untouched |
| Tier-1 scope | E0 compiler + A0 structural tone machinery + B0 coda machinery/signatures + MVP aggregation |
| Tier-1 verdict | **6/7 machinery PASS** (`can_mvp_out.json`; sole fail MVP-5 withdrawn) + registered negatives **CAN-NEG-01** (duration mechanism falsified), **CAN-NEG-02** (naive inversion unstable), **CAN-NEG-03** (closure metrology void on fixed files); CAN-NEG-NN scheme for future negatives |
| open work | Tier-2 opening: **D0-pilot FAIL (CAN-NEG-02) · T2-02 WITHDRAWN (CAN-NEG-03)** · T2-01/03/04 BLOCKED on recordings — **recording sheet pre-registered 2026-09-28 (`can_t2_script.txt`, commit `3e89fd6`; contributor matrix: T2-01/04 user, T2-03 user + Lexis N-pool as 2nd speaker)**, session ≈12–15 min; **CAN-REC-T2 EXECUTED 2026-09-29 — 48 T2 takes landed in the re-recorded 90-take user pool (`can_audio_out.json` 8/8, T2 classes added to the gate), T2 analysis gates MEASURED 2026-09-29 (`can_t2_out.json`, 5/10): T2-03 PASS (cross-vowel/speaker velum-zero), T2-01 FAIL-finding (register-dependent tone realization: si1 droop / si6 fall-transform / si5 unstable; si2 si4 survive), T2-04 FAIL-finding + style-retention PASS (duration not the aa/a carrier in either style; production style-stable → length-machinery quality-based re-spec decision)**; causal order **E0 → D0 → A1/B1 → D1** (pre-registered gates CAN-T2-01..04; entry rule: no numeric chasing) · Tier-3 parked · user recordings (7 pinjam + 21 perf takes, complete) |

---

## 1. Code (`DSS_project/can_*.py` — new files only)

| File | Role | Governing gate/doc |
|:--|:--|
| `can_jyutping.py` | **E0 compiler**: Jyutping → 6-field phonology → 5-state gesture score; entering 7/8/9 derivation; pinjam flagging; `tone-targets-v0-hypothesis` | G-CAN-01 · proposal §5/§11 E0 |
| `can_tone.py` | **A0 model**: LF-Rd/OQ/f0-target map (v0) + plateau renders + H1-H2/tilt/CPP readouts; fixed 3-formant cascade; NO muscle quadruple | G-CAN-02/03 · proposal §1 A0 |
| `can_coda.py` | **B0 layer**: pressure 4-state machine + velum schedule + event schedule; nucleus-anchored real-audio measurement utils (LPC-16, harmonic-aware zero probe) | G-CAN-04/05/06 · proposal §2 B0 |
| `download_can_lexicon.py` | lexicon fetch + sha pin (direct + gh-proxy chain, 4× retry) | CAN-PHASE0-L |
| `analyze_can_lexicon.py` | lexicon coverage audit → `can_lexicon_out.json` | CAN-PHASE0-L |
| `build_can_record_script.py` | orthogonal 57-item record script + preferred-character map | CAN-Phase0-D |
| `download_can_audio.py` | Lexis audio landing + `UPSTREAM_ALIAS` canonical substitution + manifest | CAN-TRACK-D |
| `verify_can_phase0.py` | Phase-0 exit gate → `can_phase0_out.json` | CAN-PHASE0 |
| `verify_can_e0.py` | G-CAN-01 gate → `can_e0_out.json` | G-CAN-01 |
| `verify_can_a0.py` | G-CAN-02/03 structural + precursors → `can_a0_out.json` | G-CAN-02/03 |
| `verify_can_audio.py` | Track D data gate (QC + tone bands + single-speaker + substitution docs) → `can_audio_out.json` | CAN-TRACK-D |
| `verify_can_b0.py` | M1/M2/M3 + G-CAN-04/05/06 → `can_b0_out.json` | G-CAN-04/05/06 |
| `verify_can_mvp.py` | MVP 7-condition aggregation + falsified-arm inventory → `can_mvp_out.json` | CAN-MVP-TIER1 |

## 2. Data holdings

| Path | Content | Git status |
|:--|:--|
| `DSS_project/can_third_party/jyut6ping3.chars.dict.yaml` (+ `.sha256`) | rime-cantonese v2026.08.10, 345,329 bytes, 34,362 entries / 2,167 syllables (CC-BY + ODbL, vendored for offline deterministic builds) | committed (source data, text) |
| `DSS_project/data_pipeline/can_audio/raw/` | 57 Lexis MP3 (50 + 7 canonical-substituted), 44.1 kHz mono | **LOCAL-ONLY** (git-ignored) |
| `DSS_project/data_pipeline/can_audio/16k/` | resampled 16 kHz anchors (gate byproducts) | **LOCAL-ONLY** (git-ignored) |
| `DSS_project/data_pipeline/can_audio/can_audio_manifest.json` | per-item bytes/sha16/status/alias + attribution + access posture | committed (manifest) |
| `DSS_project/can_gesture_score.json` | 2,167 compiled gesture records, sha16 `7065a1f4428df0bb` | committed (evidence) |
| `DSS_project/can_record_script.json` / `.txt` | 57-item orthogonal script (T18/C9/N6/L10/S7/P7) + read-aloud sheet + performance takes | committed |

## 3. Gate evidence JSON (all committed, next to scripts)

| File | Gate / result |
|:--|:--|
| `can_phase0_out.json` | CAN-PHASE0 4/4 (lexicon pin, grid, script, performances) |
| `can_lexicon_out.json` | coverage grid ALL PASS (tones/entering/stop/nasal/syllabic/length/pinjam-25) |
| `can_e0_out.json` | G-CAN-01 6/6 (2,167 parse, checkedness, nasal, duration, consistency, determinism) |
| `can_a0_out.json` | G-CAN-02/03 structural 6/6 (paired Δ 2.31 dB; corr 0.990; separability 1.54 dB; interaction 0.707 recorded) |
| `can_audio_out.json` | CAN-TRACK-D 6/6 (landed/specs/bands/single-speaker/coverage/substitution-docs) |
| `can_b0_out.json` | M1/M2/M3 + G-CAN-04/05 PASS; G-CAN-06 WITHDRAWN (centrality unmeasurable; duration mechanism falsified CAN-NEG-01) |
| `can_mvp_out.json` | CAN-MVP-TIER1 6/7 (sole fail MVP-5 withdrawn) + 13 falsified arms |
| `can_d0.py` + `verify_can_d0.py` + `can_d0_out.json` | **CAN-D0-PILOT FAIL (CAN-NEG-02)**: shared-anatomy clustering unmet (0–15/28 measurable, IQR wild) — naive formant inversion unstable on high-f0 citation audio |
| `verify_can_t2.py` + `can_t2_out.json` | **CAN-T2-02 WITHDRAWN (CAN-NEG-03)**; T2-01/03/04 BLOCKED status recorded with required inputs |

## 4. Docs / reports / checklists

| Path | Role |
|:--|:--|
| `docs/design/Cantonese_Exclusive_Physics_Synthesis_Proposal.md` v1.1 | branch proposal (English-only): Tier structure, gates, branch positioning |
| `docs/reports/DSS_Cantonese_Tier1_MVP_Report.md` | Tier-1 completion report (this index §0 authority) |
| `docs/checklists/Cantonese_Physics_Branch_Checklist.md` | branch workstream checklist (Phase 0–4 done; Tier-2/3 parked; open recordings) |
| `docs/design/DSS_Cantonese_Branch_Index.md` | this file |

## 5. Gate threshold pointer

All Cantonese gate thresholds live in `VERIFICATION_CRITERIA_INDEX.md` §11f (G-CAN-01..06, CAN-PHASE0, CAN-TRACK-D, CAN-MVP + paired/structural/engineering-margin conventions; Tier-2 gates CAN-T2-01..04 pre-registered). No numeric TARGET from the proposal enters any gate. Registered negatives: CAN-NEG-01 (duration-driven undershoot falsified on citation).

## 6. Naming Conventions & Maintenance Rules

1. New branch files MUST use the `can_` prefix; Mandarin-path files are read-only (verify via `git status` + `git diff` at every gate).
2. Every gate writes its `*_out.json` next to the script; audio/waveforms/EXEs never committed (`.gitignore` `data_pipeline/can_audio/`).
3. Lexicon/data re-fetches must reproduce byte-identical pins (sha recorded); upstream changes require review before re-vendoring.
4. This index is updated at every phase close, in English (standing instruction). Master indices carry only registration pointers (full tables live here).
