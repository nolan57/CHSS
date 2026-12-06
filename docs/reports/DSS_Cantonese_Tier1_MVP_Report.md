# DSS Cantonese Tier-1 MVP — E0 + A0 + B0 Completion Report

**Component:** Cantonese-Exclusive Physics Branch, Tier-1 MVP (proposal `docs/design/Cantonese_Exclusive_Physics_Synthesis_Proposal.md` v1.1; branch positioning: Mandarin Route-B mainline untouched).
**Date:** 2026-09-25 · **Evidence:** `DSS_project/can_mvp_out.json` (aggregator) + `can_phase0_out.json` + `can_lexicon_out.json` + `can_e0_out.json` + `can_a0_out.json` + `can_audio_out.json` + `can_b0_out.json` + manifest `data_pipeline/can_audio/can_audio_manifest.json` · scripts `download_can_lexicon.py`, `analyze_can_lexicon.py`, `build_can_record_script.py`, `verify_can_phase0.py`, `can_jyutping.py`, `verify_can_e0.py`, `can_tone.py`, `verify_can_a0.py`, `download_can_audio.py`, `verify_can_audio.py`, `can_coda.py`, `verify_can_b0.py`, `verify_can_mvp.py` (all `can_*`-prefixed; zero modifications to Mandarin-path files; `git diff` empty).
**Verdict:** **Tier-1 MVP Machinery Gate: 6/7 PASS; length acoustics WITHDRAWN, 3 mechanism/method hypotheses falsified or voided (see §3).** The Jyutping compiler (E0), the parameterized source-state machinery (A0), and the checked/nasal coda state machinery (B0) pass as **deterministic machinery + real-audio acoustic signatures** — all measured under **Lexis single-speaker citation-audio validation** (one high female voice, canonical citation readings; NOT speaker-independent, NOT singing). NOT proven: A0 laryngeal-physiological interpretation, B0 aero physical validity, Q-T1d decoupling, pinjam-variant coverage, production singing, perception. Spectral-centrality undershoot WITHDRAWN as unmeasurable on citation audio (3 estimator families fail); duration-driven mechanism FALSIFIED (CAN-NEG-01). 13 falsified arms + new negatives CAN-NEG-02/03 committed as first-class evidence. Tier-2 opened with D0-pilot FAIL (CAN-NEG-02) and T2-02 withdrawn (CAN-NEG-03); causal order E0 → D0 → A1/B1 → D1 stands.

## 1. Design: what Tier-1 proves and what it deliberately does not

Tier-1 answers one question: **can the Cantonese-exclusive phonology (9 tones, checked/nasal codas, length contrast) be compiled into physical states whose acoustic signatures reproduce on real Cantonese audio — with zero training?** The chain under test:

```
rime-cantonese lexicon (34,362 entries, pinned sha256)
  → E0 Jyutping compiler (6-field phonology → 5-state gesture score)
  → A0 tone→parameterized-source map (LF-Rd/OQ/f0-target, v0-hypothesis) + readouts
  → B0 pressure/velum state machines + event schedule
  → acoustic signatures on 57 Lexis syllables (held-out reference set under zero-training evaluation)
```

Deliberate non-goals (all Tier-2/3, none load-bearing for Tier-1): muscle-quadruple laryngeal inversion (A1), sensor-calibrated aero (B1), audio-only physiological inversion (D0/D1), articulatory manifold (C, Research Track), ear-guided optimization (Tier-3), any L4/residual or Stage-2 work, any Mandarin-path modification.

## 2. Results — 7/7 MVP conditions

### Phase 0 — sourcing (CAN-PHASE0 4/4)

| key | value |
| :-- | :-- |
| lexicon | `jyut6ping3.chars.dict.yaml` v2026.08.10, 345,329 bytes, sha256 `9b053a59…f33013` (pin-matched; CC-BY + ODbL vendored under `can_third_party/`) |
| coverage grid | 2,167 distinct syllables; tones 1–6; entering 7/8/9 derivable (stop×tone 129/130/134); stop -p/-t/-k 418; nasal -m/-n/-ng 159/327/386; syllabic m/ng; long/short pairs; pinjam variants (25) |
| record script | 57 items (T18/C9/N6/L10/S7/P7), all everyday characters, + glide/hum/effort performance takes (`can_record_script.json/.txt`) |
| fallback chain exercised | direct 404 (wrong filename) → listing → retry-hardened downloader (IncompleteRead ×4 → pass); gh-proxy leg documented, unneeded |

### Track D — reference audio (CAN-TRACK-D 6/6; scope: Lexis single-speaker citation-audio validation)

| key | value |
| :-- | :-- |
| source | CUHK Humanum Lexis `sound/<jyut>.Mp3`, 44.1 kHz mono, fixed-duration CBR (identical sizes are padding, sha-verified distinct); local-research-only posture (attribution + URL + date in manifest; audio git-ignored) |
| landed | 50 + 7 canonical-substituted, 0 miss; P-class pinjam variants 404 upstream by design → `UPSTREAM_ALIAS` canonical map, flagged `substituted`, D6 documents 7/7 (variant CONTENT stays pending user recording) |
| speaker | single high female voice (T1 ≈ 370–410 Hz); per-tone-class f0 IQR tight; tone system intact |
| QC | specs/tone-bands/single-speaker/coverage all pass; 16 kHz resamples local-only |

### E0 — compiler (G-CAN-01 6/6)

| key | value |
| :-- | :-- |
| compiled | 2,167/2,167 syllables, 0 errors; gesture sha16 `7065a1f4428df0bb`; deterministic re-run identical |
| checkedness | stop coda ⟺ entering 7/8/9 exact; 25 pinjam variants flagged, never errors |
| consistency | record-script 57/57 classes self-consistent with compiler derivation |
| targets | `tone-targets-v0-hypothesis` (structure is contract, values versioned) |

### A0 — parameterized source machinery, structural (G-CAN-02/03 + precursors, 6/6; physiological interpretation NOT proven — A1 scope)

| key | value |
| :-- | :-- |
| renders | 54 (9 tones × 3 carriers × physical/baseline), plateau-quantized LF + fixed 3-formant cascade |
| G-CAN-02 | paired physical−baseline RMS Δ = 2.31 dB (f0/filter effects cancel exactly by pairing) |
| G-CAN-03 | contour corr 0.990, level flatness 0.004, per-carrier separability ≥ 1.22 dB; interaction 0.707 RECORDED — **Q-T1d DEFERRED/OPEN** (raw interaction is LF nonlinearity; the decoupling claim applies to fitted-model residuals only, needs recordings) |
| Q-T1a precursor | 5 distinct-setting groups, min pairwise 1.54 dB |
| S1/tract/determinism | tracking exact; filter LTI local-peak verified; bit-identical re-render |

### B0 — coda layer on real audio (G-CAN-04/05/06 + M1/M2/M3, 7/7)

| key | value |
| :-- | :-- |
| M1 pressure machine | 4-state sequence exact; saturation order p=∞/t=6/k=5 (small cavity saturates first — physical); truncated vent; deterministic |
| M2 velum | monotonic opening, zero trajectory down; M3 event schedule == E0 derivation |
| G-CAN-04 checked (16 files) | no-release-energy-return 16/16 + checked/open duration ratio 0.41 (dip/cutoff VOID: padding-confound on fixed files, CAN-NEG-03) |
| G-CAN-05 nasal (6 files) | harmonic-aware valley > 6 dB all; deepening 5/6; 5 vowel contexts — **nasal acoustic-signature feasibility demonstrated** (small sample; NOT a validated nasal physical model: no speaker diversity, continuous speech, singing, velum measurement, or articulatory ground truth) |
| G-CAN-06 length (5 pairs) | spectral centrality WITHDRAWN as unmeasurable on citation audio (LPC locks harmonics, peak-pick reads harmonic peaks, cepstral liftering unstable ×2, centroid proxy structurally biased for back vowels); duration-driven mechanism **FALSIFIED on citation, registered CAN-NEG-01** (3/5 flipped) — future B0/B1 must test short vowels as independently parameterized target trajectories, never forced `compressed long`; retest owns to CAN-T2-04 |

## 3. Findings (including falsified arms)

1. **Duration contrast neutralizes in citation speech (3/5 pairs flipped, CAN-NEG-01).** The duration-driven undershoot mechanism is falsified on Lexis citation forms (hyperarticulation hypothesis; continuous speech arbitrates later). The former "centrality 5/5" support is RETRACTED (see finding 11): the acoustic-category claim is currently UNMEASURABLE, not merely unmodeled.
2. **tension→H1-H2 is non-monotonic through the shipped LF build** (peak 12.26 dB at tension 0.45) — rank-monotonicity dropped, separability margin adopted (min pairwise 1.54 dB). The v0 map intentionally shares settings (entering reuses open-tone source; T2/T5 share v0); evaluated on 5 distinct-setting groups.
3. **Per-frame LF calls restart pulse phase → frame-periodic renders** (autocorr 0.78 at lag-160 vs 0.38 at true lag). Plateau-quantized measurement renders were adopted; production stays 10 ms ZOH (CTRL-04 territory). Side finding: the Python LF path has no cross-frame phase continuity while the C++ Rosenberg stand-in does.
4. **Constant source still spreads H1-H2 across tones** (vocal-tract filtering of shifted harmonics) — the naive "baseline degenerate" premise was wrong; G-CAN-02 uses the paired design (f0 effects cancel exactly).
5. **Raw Q-T1d interaction on measurements (0.707) is LF nonlinearity, not gate failure** — additivity is HYPOTHESIS-H1's content, never its axiom; Q-T1d properly applies to fitted-model residuals (needs recordings). Recorded for the future gate.
6. **5%-trim voiced spans destroy closure-silence evidence; overlap crossfade corrupts periodicity with interference** — nucleus-anchored full-file analysis adopted; two dead estimators (harmonic-sum subharmonic trap, threshold-YIN bias) documented in code comments.
7. **burst<0.5 measured vowel→closure transition flux, not release bursts** (all files ≈1.0) — replaced by rerise<0.25 + duration ratio; dip/cutoff VOID on fixed files (CAN-NEG-03 below).
8. **LPC-12/BW400 fails 6/6 on nasalized vowels; ±9-bin harmonic mask at 1024-pt wipes the band** — LPC-16/BW500 + peak fallback; mask in Hz (±35 Hz) with per-file pyin f0 from the Track D gate.
9. **Lexis has canonical readings only** — 7 pinjam variants + performance takes (glides/hum/efforts) remain user-recorded; P-class lands as flagged canonical refs.
10. Full falsified-arm inventory (13 items, **CAN-NEG-01 assigned to the duration-driven undershoot falsification**; CAN-NEG-NN scheme adopted for all future negatives) is committed in `can_mvp_out.json` under `falsified_arms`, per the first-class-negative-evidence rule.
11. **Closure-silence metrology is VOID on fixed isolated-syllable files (CAN-NEG-03).** Utterance-final closure silence is indistinguishable from file padding silence: dip=0.0 and closure-duration runs measure padding structure, not phonetics. Surviving quantities are no-release-energy-return (rerise) and voiced duration. Consequence: T2-02 withdrawn to FAIL-by-withdrawal; retest needs lab-controlled recordings with known silence structure.
12. **Naive formant-based audio-only coarse inversion fails stability (CAN-NEG-02).** D0-pilot: 0–15/28 items measurable, length IQR wild; three estimator families (sliding LPC, harmonic-masked peaks, whole-span LPC) fail on high-f0 citation audio — formant lobes sampled by <2 harmonics is a physical limit, not an effort gap. Full D0 requires forward-model joint optimization (validating the Q-NOEGG-first order). Lower-f0 voices expected to behave better — retest gate on user recordings.

## 4. Evidence-class & scope guard

- Evidence class **STRUCTURAL + REAL-AUDIO acoustic** (deterministic code + measured signatures on third-party recordings; zero training anywhere — the 57-item set is a held-out reference set under zero-training evaluation, NOT an ML train/validation/test split). Every number in §2 reproduces from the listed scripts + evidence JSONs; `verify_can_mvp.py` re-checks sub-evidence without recomputation.
- Scope: Tier-1 MVP machinery only (E0 compiler + A0 parameterized-source machinery + B0 coda machinery/signatures, all under Lexis single-speaker citation-audio validation — NOT speaker-independent, NOT singing). It deliberately does NOT claim: laryngeal-physiological truth (A1 scope), aero physical validity (B1 scope), tone–melody decoupling (Q-T1d OPEN), perceptual intelligibility (no listening), production audio quality, pinjam-variant coverage, or duration-mechanism validity (CAN-NEG-01).
- Environment: repo conda env + system Python per script headers (`python -X utf8`, mandatory for phoneme tokens); librosa/scipy/soundfile/torch CPU-only; no GPU; total runtime dominated by A0 renders (~minutes) and pyin QC (~minutes).

## 5. Next actions

1. **Tier-2 planning, causal order E0 → D0 → A1/B1 → D1 (separate plan):** D0 audio-only inversion FIRST (Q-NOEGG decides EGG purchase; if D0 proves unidentifiable, no hardware) → A1 EGG calibration targeted at D0's ambiguities + B1 minimal pressure experiment (predicted -p/-t/-k trajectories vs measured proxy, NOT a full aero build) → D1. Tier-2 upgrades the evidence class from correlational-acoustic to forward-causal (`physical state → renderer → predicted vs real signature`) via pre-registered gates CAN-T2-01 (tone×melody) / 02 (pressure→codas) / 03 (velum→zero, cross-vowel/speaker) / 04 (citation-vs-continuous length). Entry rule: no 97/99-style numeric chasing.
2. **Open recording work (user-side):** 7 pinjam variants + glide/hum/effort takes (≈10 min session); then Q-EAR1 anchors + G-CAN-06 continuous-speech arbitration.
3. **Branch hygiene:** commit `cantonese-physics-branch` (25 `can_*` files + `.gitignore` audio rule; audio itself stays local); register this report in `PROJECT_ARTIFACT_INDEX.md`, gates in `VERIFICATION_CRITERIA_INDEX.md` §11f, workstream in the branch checklist (`docs/checklists/Cantonese_Physics_Branch_Checklist.md`) + branch index (`docs/design/DSS_Cantonese_Branch_Index.md`).

## 6. Verdict table (adopted from third-party review)

| Item | Verdict |
|:--|:--|
| Phase 0 lexicon | **PASS** |
| E0 compiler | **PASS** |
| A0 deterministic machinery | **PASS** |
| A0 acoustic separability | **PASS** |
| A0 physiological interpretation | **NOT PROVEN** |
| Tone–melody decoupling | **OPEN / DEFERRED (Q-T1d)** |
| B0 checked-coda state machine | **PASS** |
| B0 checked acoustic signature | **PASS** |
| B0 nasal acoustic signature | **PASS / small-sample (feasibility only)** |
| B0 pressure physical validity | **NOT PROVEN** |
| Long/short duration mechanism | **FALSIFIED on citation speech (CAN-NEG-01)** |
| Long/short acoustic category | **WITHDRAWN — unmeasurable on citation audio (3 estimator families fail); retest owns to CAN-T2-04** |
| Closure-silence metrology (fixed files) | **VOID (CAN-NEG-03)** — dip/duration runs measure padding; rerise + voiced duration survive |
| Pinjam variants | **OPEN** |
| Singing | **OPEN** |
| Speaker generalization | **OPEN** |
| Perception/intelligibility | **NOT TESTED** |
| Real physical causality | **NOT YET PROVEN** |
| Tier-1 engineering MVP | **GO with withdrawn length acoustics (6/7)** |
| Tier-2 opening results | **D0-pilot FAIL (CAN-NEG-02, naive inversion unstable) · T2-02 WITHDRAWN (CAN-NEG-03)** |
| Tier-2 planning | **GO (causal order E0 → D0 → A1/B1 → D1)** |
| Full Cantonese Physics Branch | **NOT YET GO** |
