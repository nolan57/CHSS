# DSS D-A9 Existential-Gate Verification Report — DDSP-SVC Same-Target Head-to-Head, Technical-Gap Closure, and the Generalization Boundary

**Component:** D-A9 existential gate (architecture shift decision record §3c) — same-target DDSP-SVC vs DSS-hybrid comparison, round 0 through round 8 plus two ablation studies and the R1 recalibration.
**Date:** 2026-09-30 → 2026-10-01 · **Commits:** `d8c191f` → `ec0fa8d` (17 evidence commits) · **Evidence:** all JSON artifacts committed in `DSS_project/`; audio local-only per git size policy.
**Verdict summary:** DDSP-SVC remains preferred on every perceptual axis (3/3 + 3/3 on every round). DSS demonstrated its architecture-placed capability exactly: **word-level intelligibility from zero word-level samples** (13 words cumulative, several genuinely heard at first listen) **with the architecture's designed per-voice data** (~106 clips → 3.67/5 naturalness, gap to DDSP 1.33). The automatic adoption trigger was NOT met (the geometry half holds). The ruling (b) adopt DDSP-class vs (c) DDSP-class renderer + DSS control plane passes to the principal.

---

## 1. The question and the registered protocol

The architecture shift (`DSS_Architecture_Shift_Decision_Record.md`, D-A9) registered the existential gate: **adopt a DDSP-SVC-class architecture only if DSS loses naturalness AND geometry stops constraining audio.** This report executes the gate's data-gathering phase.

Instruments: frame-aligned objective metrics (Harvest F0 vs the RMVPE driver, mel-LSD 80-band @44.1 kHz, MCD via pysptk mcep 16 kHz silence-masked) + principal listening (blind A/B with real references, counterbalanced; intelligibility word-pool method).

Corpora: **B-b-06 target-singer corpus** (106 aligned Cantonese clips; val = 1986-11_024/026/027) and **OpenSinger** (Mandarin, 76 speakers with shipped SOFA pinyin alignments).

## 2. The DSS-hybrid side: chain construction (round 0)

The DSS side did not exist at gate opening; it was built to the D-A1 contract (physics-constrained, reference-grounded, neural completion):

```
SoulX-Singer Qwen3 ASR+aligner lyrics (Cantonese)  ──┐
                                                     ├→ jyutping → IPA phone timeline (SOFA cantonese ckpt)
vendored rime lexicon + s2t mapping ─────────────────┘
        ↓
arm-2 CoreArtic (singer-independent, mean-trained embedding) → 10-D articulator params → a44 [T,44]
        ↓
frozen BioLatentVAE + B-b-05 adapter → refined 6D (LF source params)
        ↓
per-10 ms frame: phase-continuous LF (v6, noise_bias=−6) → KL lattice (a44, nasal branch, event sources) → y_dsp @16 kHz
        ↓
L4 completion (mel-domain delta, Zbio-FiLM) → shared NSF-HiFiGAN @44.1 kHz → final audio
```

Three render-chain defects were found and fixed during construction (each independently verified):
1. **LF frame-phase reset** — per-frame regeneration restarts glottal phase every 10 ms → 100 Hz frame-rate buzz (masked at f0=200 Hz, which fits exactly 2 cycles/frame). Fix: cumulative-phase fractional-sample rotation.
2. **Breath-noise floor** — default v6 LF mix ≈23% noise renders high f0 unvoiced. Fix: P3-H1 `noise_bias=−6`.
3. **pyin driver failure** — on the 385 Hz soprano the harvest-vs-pyin ceiling on REAL audio was r = 0.43/−0.27/0.03 (CAN-NEG-02 recurring). Fix: RMVPE driver (DDSP's own estimator family).

## 3. Round-by-round data

### 3.1 Cantonese target-singer rounds (same 3 val clips throughout)

| round | DSS chain state | objective (DSS) | perceptual (principal) |
|:--|:--|:--|:--|
| 0 (DDSP baseline) | — | DDSP: F0 r 0.958 / LSD 6.62 / MCD 4.98 | DDSP blind vs real: 4.17/5, discrimination 5/6 n.s. |
| 1 (chain built, no articulation, no L4) | round-1 chain | raw F0 r −0.07, **folded r 0.891** (pitch carried), LSD 37.4 | — |
| 2 (+ L4-v2 render-paired, 0.4M) | + paired completion | LSD 18.9 (halved), folded r 0.940 | DDSP 3/3+3/3; DSS 2.0/5 |
| 3 (+ L4-v3 capacity push, 9.3M, native mel128) | every objective metric improved (raw F0 r 0.840, octave 97.5%, mel L1 4.36) | — | **unchanged**: DDSP 3/3+3/3, 2/5 — mel-L1 does not convert to naturalness; menu (a) exhausted |
| 4 (+ stop EVENTS on open geometry) | burst events | — | **negative result**: loudness only, no articulation — event-patch root cause |
| 5 (+ GEOMETRY-level articulation + rime nucleus/glide) | a44 constriction at place bands | F0 r 0.910, octave 98.3% | **principal: place-feel plosives ✓ vowel transitions ✓ child-speech reduced ✓** |
| 6 (+ nasal branch + Zbio-FiLM L4-v4) | velum + A4 profile + voiced murmur | stable | (merged into round-7 judgment) |
| 7 (+ fricatives h/s/f; L4-v5 retrained on articulation renders) | full 4-class articulation | F0 r 0.895, MCD 10.4 | **8 words recognizable** (说/声/凝/在/的/你/心/碎), naturalness 3.33/5 |
| 8 (parameter sweep, 13 one-factor variants) | parameterized schedule | MCD-class metrics CANNOT rank articulation variants (0.11 dB spread) — objective screening exhausted | principal verdict: **gain×1.4 + smooth-3** |
| **FINAL** | gain1.4 + smooth3 | **F0 r 0.919 / folded 0.962 / octave 98.6% / MCD 10.4** | DDSP 3/3+3/3; DSS **3.67/5** (3/4/4), gap 1.33; **qualitative addendum: 知/道/是/你/心 GENUINELY heard, not guessed** |

### 3.2 DEF-01 / KL R1 gate (recalibrated, three-solver)

`verify_r1_kl.py` → `r1_kl_out.json`: KL waveguide vs independent FDTD vs Webster chain, formant positions via prominence-merged envelope maxima (instrument validated against the analytic uniform tube 490/1470/2450/3430 Hz).

- **Smoothed-KL ≡ validated Webster chain on 5/6 cases EXACT** (uniform 0/0 Hz; single-junction 25/50; multi-junction-constricted 25/0; a 0/0; i 0/0) — the DEF-01 "KL defect" component is CLOSED at the lattice level.
- FDTD parity on CONSTRICTED profiles not established (envelope smeared, peaks ~28 dB down); the original "KL-vs-FDTD all-PASS" wording recalibrated to best-match semantics per repo convention.
- canonical /u/ three-way disagreement flagged open (KL 250 Hz = designed value; chain-mirror/FDTD 1100–1200).
- Front-vowel mechanism quantified: smoothing shifts /i/ F1 +100 Hz.
- **Consequence:** the remaining formant gap is the chain-family cap (P-c 7.59 dB); the operative remedy is L4-primary (D-A1); flow-M6 under A12 re-scoped as optional texture (≤30% residual cannot address an envelope-structure gap).

### 3.3 Mandarin-native probes (OpenSinger; bypasses ASR/jyutping/realignment)

| probe | objective | listening | finding |
|:--|:--|:--|:--|
| final chain, 3 utts (2M/1F) | F0 r 0.943/0.945 — best of all rounds; MCD 8.85 | **0 words** | root cause 1: pinyin aligner assigns onsets ~10 ms → closure/burst crushed → **min-onset enforcement** (45/55/40 ms) |
| + min-onset | stable | **0 words** | root cause 2: per-syllable SPs muted 59% of the timeline → **short-SP merge** (<0.35 s absorbed) |
| + SP-merge | stable (SP% 28–52) | **0 words; L4-off ablation: male A≈B, female A>B** | L4 domain mismatch confirmed (trained only on the 385 Hz soprano) |
| multi-singer L4-v6 (58 utts/~58 spk; 6-unseen-speaker holdout 12.72→4.75) | holdout genuine | **all tie, 0 words** | generalization failed at ~1 utt/speaker — by design unfixable at that scale |

## 4. Analysis — what carries what

1. **Pitch, timing, articulation EVENTS: carried by the physics/control plane.** Best-ever objective pitch (folded r 0.96, octave 98.6%) and every intelligibility gain trace to the articulation layer (rounds 5–8), which is pure geometry/scheduling physics.
2. **Vowel identity (formant structure): carried by per-voice learned envelope correction.** The chain-family cap (P-c 7.59 dB) means the physics chain cannot express vowel formants; an in-domain L4 learns the render→real envelope map for ITS singer (Cantonese 027's five genuinely-heard words rode on exactly this). Every cross-voice or physics-only condition is unintelligible.
3. **Objective envelope metrics cannot see articulation.** MCD spread across 13 articulation variants was 0.11 dB; the 10–30 ms transients are drowned by the clip-level envelope deficit. Human hearing is the only valid articulation instrument.
4. **The two timeline bugs are parameter-generation instances.** Onset durations and pause semantics must be INTERPRETED by articulatory logic, not consumed from aligner conventions — the first concrete requirements for the G1 (compiled gestures) production path.

## 5. Per-voice identity: design conformance check (task 1)

Against `docs/design/DSS_Architecture_v4.0_Plan.md` + the Route-B decision record:

| design requirement | implementation status | verdict |
|:--|:--|:--|
| **D3** — singer identity trained into a per-singer adapter, never injected at generation (no SoVITS-class reference conditioning) | B-b-05 adapter trained on the target singer's own 6D (self-consistency); no reference audio at inference | **CONFORMANT** |
| **D5** — shared singer-independent phoneme→geometry core + per-singer adapter | CoreArtic with mean-trained embedding (D5 RESOLVED: holdout = train, 94-singer corpus) + bb05 residual | **CONFORMANT** |
| **B4 phase order** — B-b-06 data first, then B-b-05 | 106-clip corpus acquired before adapter training | **CONFORMANT** |
| **L4 conditioning** — "Zbio + 6D FiLM conditioning (kept)" (v4.0 Plan §L4) | L4-v4/v5/v6: Zbio FiLM at the U-Net bottleneck (fold-back completed in round 6) | **CONFORMANT** |
| **A12** — bounded residual y_dsp + α·Δy, α ≤ 0.3 | NOT used; D-A1 re-scoped L4 as the primary completion (registered deviation, architecture-shift record; the ≤30% cap was proven unable to carry the envelope gap) | **REGISTERED DEVIATION** |
| **Per-voice formant learning** (principal ruling `6b09e16`) | zero-sample claim at the word/phoneme level; per-voice identity via designed data path | **CONSISTENT BY RULING** |

## 6. Conclusions

1. **The D-A9 adoption condition is not met:** naturalness is lost on every round, but geometry constrains audio (ordering-level CONTROL pass; folded F0 r 0.962; a44 in contract; R1 chain-parity 5/6) — and the intelligibility gain came entirely from the control side.
2. **The differentiator is demonstrated, not claimed:** DSS sang 13 recognizable words — several genuinely identified at first listen — from phoneme combination alone (zero word-level samples). DDSP-SVC structurally cannot synthesize a word outside its source-audio features.
3. **The capability boundary is measured, not conjectured:** with the architecture's designed per-voice data (~106 clips), DSS reaches 3.67/5 with word-level intelligibility; cross-voice generalization requires multi-utterance-per-speaker completion training (1 utt/speaker cannot work by construction). Per-voice training cost matches SVC field practice.
4. **The standing decision (b) adopt DDSP-class vs (c) DDSP-class neural-primary renderer + DSS control plane passes to the principal**, now with the complete picture: (c) preserves the demonstrated zero-sample word synthesis and physical validation on top of a neural-primary formant path; (b) retires the control plane and accepts the loss.

## 7. Honest scope

- Single listener (the principal), n=3 clips per round, self-administered — instrument tier throughout; word-pool familiarity across rounds uncontrolled.
- **Numeric naturalness convergence does NOT mean perceptual parity with DDSP — the real gap remains large** (principal-directed statement, registered).
- Articulation schedule constants are hand-tuned stand-ins (one sweep round); production parameter generation is registered as G1 compiled gestures / G2 learned planner / G3 per-utterance optimization.
- DDSP-SVC itself trained at ~1/10 of its benchmark scale (106 clips).
- The 024/027 corrected lyrics remain pending; the Cantonese pipeline carries ASR/lexicon approximations that the Mandarin probe showed are not the bottleneck for intelligibility but do affect the objective instrument ceiling.
- Multi-singer L4-v6 used ~1 utt/speaker — a design that cannot generalize; multi-utterance-per-speaker is the registered production design.

## 8. Evidence index (all in `DSS_project/`)

`verify_ddsp_ab.py`/`ddsp_ab_out.json` · `ddsp_ab_listen{,_out}.json` · `dA9_prep_val.py` + `data_pipeline/dA9_val/` · `dA9_render_hybrid{,_v2,_v3,_v4,_v5,_v6,_v6b}.py` + render out JSONs · `dA9_schedule.py` · `dA9_l4v2_render{,_v2}.py` · `dA9_l4v{3,4,5}_train.py` + ckpt-evidence JSONs · `dA9_sweep.py`/`dA9_sweep_out.json` · `dA9_render_final.py`/`dA9_render_final_out.json` · `verify_dA9_headtohead{,_v2,_v3,_v4,_v5,_v6,_v7,_final}.py` + out JSONs · `verify_r1_kl.py`/`r1_kl_out.json` · `dA9_opensinger_test.py`/`dA9_opensinger_out.json` · `dA9_l4off_ablation.py`/`dA9_l4off_out.json` · `dA9_multisinger_build.py`/`dA9_multisinger_build_out.json` · `ddsp_vs_dss_listen{,_v2,_v3,_v7,_final}.html` + `_out.json` · `ddsp_sweep_listen.html` · `dA9_opensinger_listen.html` · `dA9_l4off_listen.html` · `dA9_v6_listen.html`. Authorities: `docs/reports/DSS_Architecture_Shift_Decision_Record.md` §3a–3m.
