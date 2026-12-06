# DSS V4.2-B-b-04 — Phoneme→Geometry Core, Stage-1 (V1) Validation Report

**Component:** Route-B phase-B3 gate — train-free **Stage-1 V1** phoneme→geometry core (OpenCPOP-backed), validated through the **mandatory 19-node → GeometryAdapter → 44-segment L3 chain**, dual-adjudicated by the independent Webster FDTD (checklist §3.5, Decision Record rev 2.11 §6).
**Date:** 2026-09-20 · **Script:** `verify_b_b04.py` (796.6 s CPU, single-threaded) · **Evidence:** `DSS_project/b_b04_out.json` (every number below reproduces from it).
**Verdict:** **PASS 8/8 gates (S1, S2, Q2, Q3, Q4, C1, C2, C3).** The V1 core predicts per-frame A_19 tract geometry for arbitrary OpenCPOP phoneme sequences, survives the mandatory 19→44 upsampling with L3- and FDTD-consistent formants, and renders finite/bounded/smooth schedules. **D6 (Geometry Contract) frozen and D7 locked (per-frame schedule + per-note anchors)** — the two pre-GPU holds are now satisfied on the routing side; the corpus-scale Stage-2 learned core (6D/singer/context terms) is unblocked.
**Update 2026-09-22 (Addendum A, §6):** two artifacts followed this report — the **6/6 lyric-sample demonstrator** (2026-09-21, `b_b04_lyric_samples_out.json` + `audio_demos/lyric_*.wav`) and the **Stage-2 zero-GPU seam lock + corpus build** (2026-09-22, `stg2_*` contracts; the corpus build was later **terminated** — target re-targeted to real geometry, see §6.2). **The Stage-1 verdict above is unchanged** — the demonstrator adds no gate claims, and no Stage-2 verdict exists yet.

## 1. Design — what "Stage-1 V1" validates, and what it deliberately does not

B-b-04's acceptance is a **chain proof**, not a model-quality claim. V1 is a deterministic, physics-grounded prior that exercises every contract surface that Stage-2 must fill in, with zero trainable parameters:

- **Geometry = `G_t = f(phoneme_t, context)` instantiation of D7.** `schedule_19(segs, T)` produces a per-frame `A_19(t)` sequence: canonical anchors at each phoneme centre, **continuous linear bridging across boundaries** (coarticulatory onset/offset bridge), pauses → `REST`. The 6D / F0-scaled / singer terms of `G_t = f(phoneme_t, 6D_t, context, singer)` are **Stage-2 learned-core surface** — V1 holds global f0 = 200 Hz, fixed 6D defaults, and no singer term, so this Stage-1 report claims nothing about 6D/pitch conditioning.
- **Anchors = positive convex blends of three A_19 archetypes** (B-spline→19-node `coarse_projection` of the canonical 44-seg /a/ /i/ /u/ profiles):

  | nucleus | blend (a, i, u) | target F1 (Hz) |
  | :-- | :-- | :--: |
  | a | 1.00, 0.00, 0.00 | 676 |
  | e | 0.58, 0.42, 0.00 | 489 |
  | o | 0.62, 0.00, 0.38 | 523 |
  | i | 0.00, 1.00, 0.00 | 231 |
  | u | 0.00, 0.00, 1.00 | 272 |
  | v | 0.00, 0.50, 0.50 | 251 |
  | er | 0.58, 0.42, 0.00 | 489 |
  | REST (pause) | 0.30, 0.35, 0.35 | — |

- **Mandatory chain (D6).** Every frame passes `A_19 → GeometryAdapter B-spline → A_44`, exactly the representation the KAN inversion path already emits. No new geometry representation.
- **Dual adjudication (per pair, 26 frames @ f0=200):** Q2 = F1 trace via **L3** `soft_peak` over B-b-02 band; Q3 = **independent** Webster-LIP FDTD (V4.0-C4) — band LSD ≤ 3.0 dB and mean|ΔF1| ≤ 100 Hz vs L3.
- **Corpus proof (per B-b-01/B-b-03):** the 8-pair schema is grounded in real OpenCPOP sequences — the 8 canonical pairs sample the actual onset→nucleus→coda structure (incl. `ong→ing`, `ai→ei`, `u→ang` diphthong/nasal-trajectory finals), and corpus gate C1/C2/C3 audits mapping, singers, determinism, and renders on real annotation files.

## 2. Results

### 2.1 Archetype chain fidelity (S1)

| archetype | A_19 ∈ [m²] | roundtrip maxrel | roundtrip meanrel | adapter valid |
| :-- | :-- | :-- | :-- | :--: |
| /a/ | [7.49e-5, 7.16e-4] | 1.39% | 0.29% | ✓ |
| /i/ | [1.03e-5, 5.06e-4] | 17.3% | 1.66% | ✓ |
| /u/ | [3.04e-5, 8.08e-4] | 7.02% | 1.51% | ✓ |

The /i/ peak relative error sits at the palatal constriction (expected: the 19-node grid is coarser than the 44-seg closure); mean error < 1.7% and adapter validity holds for all three. **Gates S1 ✓ S2 ✓** (all 8 anchors finite, positive, adapter-valid).

### 2.2 Canonical transitions (Q2/Q3/Q4 — 19→44 → L3 → independent FDTD)

| pair | nuclei | expect | L3 F1 trace (Hz) | ΔF1 | Q2 | LSD max (dB) | mean\|ΔF1\| (Hz) | Q3 | Q4 |
| :-- | :-- | :-- | :-- | --: | :--: | --: | --: | :--: | :--: |
| a→i | a→i | ↓ | 676→630→572→506→409→231 | 445.6 | ✓ | 2.042 | 1.2 | ✓ | ✓ |
| i→u | i→u | flat | 231→292→309→307→293→272 | 41.4 | ✓ | 2.042 | 12.7 | ✓ | ✓ |
| u→a | u→a | ↑ | 272→407→484→550→612→676 | 404.2 | ✓ | 1.776 | 4.8 | ✓ | ✓ |
| u→v | u→v | flat | 272→285→293→301→307→309 | 37.0 | ✓ | 1.776 | 20.9 | ✓ | ✓ |
| e→o | e→o | flat | 569→568→566→564→559→554 | 14.4 | ✓ | 0.953 | 1.5 | ✓ | ✓ |
| ong→ing | o→i | ↓ | 554→529→490→442→370→231 | 323.6 | ✓ | 2.042 | 1.4 | ✓ | ✓ |
| ai→ei | a→e | ↓ | 676→657→637→614→591→569 | 107.6 | ✓ | 0.953 | 1.4 | ✓ | ✓ |
| u→ang | u→a | ↑ | 272→407→484→550→612→676 | 404.2 | ✓ | 1.776 | 4.8 | ✓ | ✓ |

- **Q2** gates decisiveness first: pairs whose target F1 span > 60 Hz must move monotonically the right way; near-equal pairs (≤ 60 Hz: i↔u, u↔v, e↔o) are gated on *stability* (flat trace), not on a psychoacoustically-unstable absolute order. All 8 pass. F1 endpoints land 231–676 Hz and reproduce the exact B-b-02 /a/-/i/ /u/ values (a 676, i 231, u 272 L3 / 228 FDTD).
- **Q3** (independent Webster FDTD): worst-case band LSD 2.042 dB < 3.0 dB; worst mean|ΔF1| 20.9 Hz < 100 Hz. The solver-independent agreement measured at B-b-02 is preserved through the convex-blend anchors — i.e., the *anchor geometry itself* is physically consistent, not just L3-exploited.
- **Q4**: all 26-frame sequences render finite; B-b-02 step-jump / endpoint-cap / area-positivity gates pass; per-frame 44-seg areas stay within the [5e-6, 2e-3] m² physiological window (observed min 2.42e-5 m²).

### 2.3 Corpus gates (C1/C2/C3)

- **C1 — mapping + singers.** All 3,240 files under `data02_out/ann/` = **18 singers × 180 utterances** (ids 1, 2, 10–25), 4,218 phoneme tokens each (uniform). 57 distinct tokens in an 80-file sample (full B-b-01 audit: 59) → **mapped without exception** once the two glide onsets `w`, `y` are classified as consonants (they are corpus tokens missing from the conserved STOPS/AFFRICATES/FRICATIVES/SONORANTS sets); `iong→ong`, `ue→e` fallbacks registered. Every singer individually covers **34/34 present finals**.
- **C2 — schedule determinism + validity on 6 real utterances** (T = 378–540 frames): every schedule finite, every frame adapter-valid 19→44, max frame-to-frame ΔA_19 ≤ 4.2e-4 m² (smoothness), rebuild-bit-identical determinism gate passed (sha16 `3539…`), 2 full renders (≤ 180 frames) finite. Render scale: max|p| ≈ 172 — **bounded resonance, not growth** (characterization probe: window RMS 28→40→9→23→18 over five 40-frame windows; head→tail RMS ratio 0.65; the closed-glottis family's open-vowel windows are simply louder; the A6 |y| ≤ 1e3 limiter never engages).
- **C3 — D5 audit: CORRECTED, still unresolved.** OpenCPOP is **18 singers**, not single-singer (Decision Record D4/E1 wording corrected). The singer-independence hypothesis **cannot yet be tested at V1** — the phoneme→geometry map is not learned — so **R-B3 stays RED**; the 18-singer × 180 structure now enables a *direct* split-by-singer test at Stage-2.

## 3. Findings

1. **D5/D4 premise correction (data-legal).** OpenCPOP `data02_out/ann` = 18 singers (1, 2, 10–25), one per-ann file per utterance file — 3,240 ann, not 180. Phonetic-*coverage* (B-b-01) conclusions are unaffected; the new fact upgrades the D5 test from "impossible without target data" to "directly testable" at Stage-2.
2. **Glide onsets `w`/`y` are corpus phonemes.** They appear in tokens (`w`, `y` as onset semivowels) but are absent from the conserved onset classes. B-b-04 classifies glides as consonants → bridging (no nucleus), which the first C1 run exposed and the fix closed.
3. **Blending in A_19 space is not linear in formant space.** `blend(0.58·a + 0.42·i)` measures F1 ≈ 569 Hz (target table says 489); the equivalent-tube F1 of a mixed cross-section is not the blend of endpoint F1s. Ordering stays monotone-consistent (`a > o/e > v,u,i`), and this is honest physics — but it re-justifies Q2's *direction-first* gate (R-B2: no pre-set absolute-Hz canon).
4. **Closed-glottis gain is vowel-window-dependent** (B-b-02 Q4 reasoning confirmed at corpus scale): window RMS spans 9–40 across vowel content at fixed f0; amplitude is bounded and non-growing.
5. **Determinism is exact** at the schedule level (two independent `schedule_19` constructions byte-identical; whole-script render determinism implied by B-b-02's bit-identical waveguide).
6. **The V1 anchor span (231–676 Hz) covers the OpenCPOP Mandarin F1 range** — the fixed-loudness convex core is a usable *initialization* for the Stage-2 learned core, which will add the 6D/F0/singer terms on top of an already-valid geometry.

## 4. Evidence-class & scope guard

- Evidence class **L1 PROXY / deterministic** — zero trainable parameters, no statistics: every boolean and number derives from the chain + corpus files. Reproduce: `python -X utf8 verify_b_b04.py` (full ≈ 797 s; evidence `b_b04_out.json`).
- Final run 796.6 s **PASS 8/8**. A prior run (777.1 s) failed exactly one gate (C1: `w`/`y` unmapped) and, after tracing tokens to the glide-onset classes, was superseded by the full PASS — reported here for transparency.
- Scope: Stage-1 = the *geometry/predictor* contract validated in isolation; it does **not** claim (a) 6D/F0/singer conditioning, (b) D5 singer-independence, (c) corpus-scale GPU training, (d) F2 decisiveness (deferred to a waveform-domains checker, R-B2).

## 5. Next actions

1. **Stage-2 (B-b-04 remainder):** learned corpus core on OpenCPOP 3,240 — encode the D7 surface `f(phoneme_t, 6D_t, context, singer)` onto the V1 prior (6D/F0/singer terms), L3+FDTD dual adjudication maintained; **direct D5 test now possible by splitting the 18-singer corpus** (R-B3 resolution path). Route-side pre-GPU holds are all satisfied (B-b-02 Q1–Q4 PASS 2026-09-20; B-b-03 PASS 2026-09-20; D6 frozen + D7 locked at Stage-1).
2. Update the Decision Record (rev 2.11) with the D5 correction and the Stage-1 verdict; propagate the 18-singer fact to any downstream corpus stats.
3. Keep L4 = bounded micro-texture only (R-B6); do not let articulation back into the residual.

---

## 6. Addendum A — lyric-sample demonstrator + Stage-2 preparation (2026-09-21/22)

Neither item below changes the Stage-1 verdict; they are recorded here so this report stays the round's authority document.

### 6.1 Lyric-sample demonstrator (2026-09-21) — 6/6, demonstrator only

`verify_b_b04_lyric_demos.py` + `lyric_sample_demos.py` (1,095.4 s CPU) run the **already-validated** Stage-1 chain end-to-end — `ann → ScoreIR → phoneme timeline → A_19 schedule → 19→44 GeometryAdapter → L3 waveguide → 16 kHz WAV` — for 6 utterances across 6 different OpenCPOP singers.

| Check | Result |
|:--|:--|
| `a19_finite` | true for all 6 (e.g. `acesinger_10_2044001668.json`: min 1.03e-5 / max 8.08e-4 m², T = 412) |
| `schedule_deterministic` | true for all 6 |
| `render_finite` | true for all 6 (e.g. RMS 0.1092) |
| per-sample `wav_sha16` | recorded (e.g. `lyric_10_0.wav` `c4a0a7f764130455`) |

Evidence `DSS_project/b_b04_lyric_samples_out.json`; audio `DSS_project/audio_demos/lyric_*.wav`; log `lyric_demos.log`. **No new gate claims** — this demonstrates the chain, it does not re-validate it.

### 6.2 Stage-2 preparation (2026-09-22) — seams locked; corpus build TERMINATED + re-targeted

Zero-GPU prep locked every Stage-2 seam before any GPU spend (`stg2_seam_contract.json`, `stg2_train_contract.json`):

- **Vocabulary:** `PHN_DIM = 58` (23 initials + 35 finals + SP/AP); corpus-missing `iong`/`ue` registered as fallbacks `ong`/`e` (decision-record next-action 5).
- **Conditioning seam:** the ONLY Stage-2 code edit — `m6_flowmatch.py:334` `cond = cat([zbio, controls])` → `cat([zbio, controls, phn_onehot])`, `cond_dim = Z_DIM + CONTROL_DIM + PHN_DIM`. Geometry 19→44 (D6) and the L3 physics family are **unchanged**.
- **Training contract:** `train_stg2_core.py` (cloud-GPU self-contained; physics/FDTD stay local) learns `f_theta(phn_onehot[t], f0_log[t], singer) → A_19[t]` against the physics-validated train-free geometry target.
- **Corpus builder:** `stg2_cloud_prep.py` (LOCAL CPU, deterministic; ships only phoneme one-hot / log-F0 / singer / T + the train-free `A_19` target — 6D + L3 residual stay local) → `stg2_corpus.npz` + `stg2_vocab.json` + `stg2_corpus_meta.json`. **The build was TERMINATED 2026-09-22 (~6 h CPU, no outputs)** — its target is the 3-archetype train-free prior, which caps the learned core's ceiling and contaminates the D5 test. **Stage-2 is re-targeted to real geometry** per `docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md`.
- **Acceptance:** `gate_stg2_holdout.py` re-runs **Q1–Q4 on held-out singers** (train {0..15} / eval {16,17}) — the direct **D5 / R-B3 singer-independence test**.

**Status: no Stage-2 gate verdict exists — the corpus build was terminated and re-targeted.** Open surfaces unchanged from Stage-1: 6D/pitch/context conditioning is Stage-2 scope, coarticulation beyond linear bridging is undefined (R-B5), and `w`/`y` plus any corpus-absent tokens rest on registered fallbacks.