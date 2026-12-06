# DSS Stage-2 Close & DEF-01 Diagnosis — Geometry Accept-and-Record, Render-Chain Low-F1 Discovery, and Perceptual-Phase Opening

**Component:** Stage-2 full close (four-arm retrain + D5 verdict + physics gate), perceptual-phase opening (D-LEN / D-REG / human listening baseline), and the complete RENDER-CHAIN-DEF-01 diagnosis chain (seven-step, formulation hypothesis to waveguide multi-junction scattering).
**Date:** 2026-09-27 → 2026-09-30 · **Commits:** `9678e3e` through `8e6fb5f` + consolidation `a1f870b`/`f028119`/`e514968`/`2775026`/`309065d` · **Evidence:** all JSON + audio artifacts committed in `DSS_project/`
**Verdict:** **Stage-2 geometry stage CLOSED accept-and-record** (arm-2 CoreArtic adopted: A16-B/L3 100% by construction, D5 singer-independence CONFIRMED on 94 singers, P-c 7.59 dB recorded as the articulator family's expressiveness cap). **Perceptual phase OPENED and its first measurement cycle COMPLETE**: D-LEN ✅ (aa/a 100% perceivable, quality-carried) · D-REG ✅ (non-monotonic → register-binned table) · path-⑦ human baseline ✅ (rendered vowels 0/6) · **RENDER-CHAIN-DEF-01 ✅ failure LOCUS localized** (low-F1 resonances die in the KL lattice under strongly constricted multi-junction profiles; the exact numerical mechanism remains unresolved — see §5a for the wording-refinement trail). Back-vowel smooth-render fix confirmed by ear (/u/ 80%, /a/ 80%); front-vowel compression (i/e/o ~50%) is a **B-ARCH test-set item, not a deferred improvement item** (third-party review #4 adopted). The practical path is L4 perceptual residual compensation. B-b-05 adapter prerequisites COMPLETE.

---

## 1. Stage-2 four-arm acoustic-loss adjudication

| arm | design | P-c pred-vs-ref | A16-B | outcome |
|:--|:--|:--|:--|:--|
| baseline | control-space qg-L1 | 11.03 dB | 100% | acoustically off, physiologically valid |
| arm-1 | + chain-formant loss (dominant) | **7.70 dB** | **0%** | mechanism proven, physiology lost |
| arm-1b | + L1 anchor + log-space barrier | diverged | 0% | barrier gradient explosion, no grad clip |
| **arm-2** | **10-D articulator head → artic_area** | **7.59 dB** | **100% (by construction)** | **ADOPTED** |

Arm-2 (CoreArtic: sigmoid-scaled params in the inversion family's RANGES → hard-bounded smooth profiles; D6 consumption via coarse_projection → a19) structurally sidesteps both the control non-uniqueness and the B-spline expansion overshoot. **D5/R-B3 RESOLVED** — stratified 10-speaker holdout (pre-registered `stg2_d5_holdout.json`, mean-embedding protocol) matches train accuracy: holdout qg-L1 0.00384 vs train 0.00393 (ratio 0.98, NO generalization gap, 10 unseen singers spanning both corpora). R-B3 🔴 → resolved-at-hypothesis-level. B-b-05 adapter owns per-singer fit; B-b-06 remains the G2-class prerequisite.

**P-c FAIL recorded as the family's expressiveness cap**: the static-frame LSD structurally favors the acoustically-average unarticulating prior (6.76 dB); the remaining 0.83 dB is not chaseable in control space (non-uniqueness trap).

## 2. B-b-06 target-singer chain — COMPLETE

Material: `D:\Docs\dataset-tools\datasets\clips` (950 clips, 120 songs) + `D:\Docs\Clips-Lyrics` (65 lyric-annotated dirs). **106 aligned singing clips with MFA TextGrids in Cantonese IPA** (jyutping-based — direct E0 interface).

| step | result |
|:--|:--|
| coverage audit (`can_bb06_audit.py`) | **onsets 19/19 FULL · 18 nuclei · 45 finals · all 6 codae** · 1,873 phones 0 unmapped |
| 6D extraction (`can_bb06_extract6d.py`) | 106/106 clips, **47,783 frames** @ FPS=100, 0 fails |
| G2 decision | **deferred/hardware-gated** — audio-only = L1 acoustic evidence; G2 owned by future EGG/EMA |

**Target singer = Cantonese** — B-b-06 couples directly to the Cantonese branch (E0 compiler vocabulary = the phoneme→geometry interface).

## 3. D-LEN / D-REG resolved (Cantonese rulings 2 + 3)

- **D-LEN: aa/a contrast PERCEIVABLE 24/24 = 100%** (2AFC on own citation takes; scoring bug fixed, recomputed from trial log). Duration is not the carrier (T2-04 stands) but quality carries it → length machinery re-spec proceeds **formant-carried**.
- **D-REG: 5-point realization curves fitted** (`can_t2reg_fit.json`, registers lo/mel×3/hi). **Non-monotonic in register** (si4 strong fall only at mel mid/high; R² 0.004–0.70) → linear f0 rules rejected; tone map goes **register-binned per-tone target table** (5 bins × 6 tones).

## 4. Path-⑦: instrument validation, then the human baseline

- **Scaffold v0 instrument-validation FAIL**: 3-formant kNN scores 37% REAL-vs-REAL (chance 17%) — rendered-side numbers VOID; upgrade registered (mel-segment features or HF phoneme model via hf-mirror; re-validate ≥ 70%).
- **Human listening baseline** (18-trial 6-way identification): **arm-2 renders 0/6** (all collapse toward /a/), prior renders 2/6 (~chance), real references 3/6 (task-hardness caveat). **By ear: the render chain does not yet carry vowel identity** — the LSD-vs-prior race was a red herring (neither articulates).

## 5. RENDER-CHAIN-DEF-01 — seven-step diagnosis chain

| step | commit | finding |
|:--|:--|:--|
| 1 — qualitative (`e402992`) | constricted geometries' low F1 dies in the render; /a/ open geometry near-correct (+5%) | LPC-on-tonal-renders caveat recorded |
| 2 — separation (`71ee667`) | white-noise isolates the waveguide response (250 Hz −8.1 dB vs 1150); LF source adds −7.2 dB; combined ≈ −15 dB closes the observed budget | defect is TWO-STAGE |
| 3 — 3-way IR audit (`1b6fc35`) | waveguide impulse-response FFT vs webster chain vs independent FDTD: **F1 shifted 229–250 → 279 Hz, ~30 dB relative deficit** | both validated models agree F1 should dominate |
| 4 — α sweep | α = 0.5/0.25/0.165/0.08 → gap −4.3/−8.2/−10.1/−12.3 dB | **falsified** — lower α makes it WORSE; F1 pinned at 279 Hz |
| 5 — r_lip + A_glottis sweeps (`95fda4f`) | r_lip −0.95/−0.6/−0.3; A_glottis 3 values | **all falsified** — every variant stays −4..−12 dB |
| 6 — arbiter: FDTD-with-Zg (`717a8f0`) | FDTD with the waveguide's own Zg (8.3e7) **keeps F1 = 230 Hz, +4.4 dB** (≈ rigid) | **formulation hypothesis FALSIFIED** — the chain's ideal-flow-source is NOT the artifact; the waveguide implementation carries a genuine low-frequency defect |
| 7 — uniform tube + single-junction bisection (`58b0cbe`) | uniform tube: ALL THREE AGREE (492/480/484 Hz vs theory 490). Single-junction R 0→0.89: wg matches chain at ALL severities | terminations + injection + loss + delay line + single junctions ALL validated; **the defect requires multi-junction interaction** |

### 5a. Final diagnosis (`8e6fb5f`)

Low-frequency energy tracking (f0=110 Hz /u/, per stage):

```
band (Hz)     LF source   waveguide out   16k resampled
80–160          51.1         111.8            97.6
160–320         43.8         109.2            95.0
320–640         37.3         101.9            84.7
640–1280        36.6          97.0            83.0
```

The waveguide output is a **monotonically decaying low-pass-filtered buzz — NO formant peaks at all**. The low-frequency energy IS present (80–160 Hz strongest). What is missing is the **resonance peak STRUCTURE (F1/F2/F3 enhancement)**.

**Root cause: multi-junction scattering in a strongly constricted profile** (0.3–7.4 cm², R_j up to 0.89 × 6+ segments) acts as a **diffuse reflector rather than a resonant tube**. The chain and FDTD, which solve the continuous wave equation, still show the resonance. The KL delay-line discretization does not form the peak structure at deep constrictions.

## 6. Consequence and path forward

- **Vowel identity requires formant peaks**; the waveguide renders constricted geometries as a generic low-pass buzz. This is why NOTHING is identifiable regardless of f0, smoothing, or loss — the formant peak STRUCTURE never forms.
- **Fix = waveguide low-frequency refinement** (nontrivial research problem — the KL delay-line discretization at deep constrictions needs structural improvement) **or accept the limitation and use L4 perceptual residual to compensate** (the project's original physics-first design: flow-M6 residual was always intended to correct exactly this kind of physics-layer gap).
- **Independently proceeding**: B-b-05 adapter (prerequisites complete), D-LEN perceptual check (instrument ready), D-REG register-binned tone map (data ready).

## 7. Third-party review integration

The third-party assessment of the work digest (2026-09-30) was adopted with the following decisions:
1. Stage semantics four-state registered: **Geometry CLOSED · Renderer BLOCKED · Perceptual OPEN · Full Route-B NOT READY**;
2. DEF-01 wording refined three times: "implementation defect" → "localized to implementation/lattice path" → "model-form divergence on sharp multi-step constrictions" → "multi-junction scattering = diffuse reflector" (final);
3. KAN/geometry optimization **PAUSED** (causal bottleneck: a wrong renderer would teach every downstream layer the wrong acoustics);
4. Confidence framing adopted: physics route ~85–90%, KL repair restoring F1 ~80–90%, full perceptual success 60–75%;
5. Zg wording refined: "finite Zg affects F1 at sufficiently low impedance, but the effect is insufficient at the KL operating point";
6. The report/digest staleness inconsistency (arbiter pre/post) fixed with an addendum.

## 7a. Third-party review #4 adoption (2026-09-30)

**All substantive points adopted:**

1. **DEF-01 wording finalized**: "failure locus localized to the KL lattice / model-form regime under strongly constricted multi-junction profiles; the exact numerical mechanism remains unresolved" — supersedes "root cause = diffuse reflector." The arbiter falsified the FORMULATION hypothesis but did not pinpoint the numerical mechanism (loss application / scattering composition / delay-line conditioning / dispersion remain unseparated).
2. **Arm-2 semantic**: a stable constrained singer-independent geometry parameterization, NOT a ground-truth inverse estimator (consistent with V1's 24% LOO).
3. **Architecture status**: "hybrid VALIDATED" = intra-DSS comparison only (three rounds); the DDSP-SVC comparison has NOT been run — no external naturalness claim.
4. **Decisive experiment = articulation intervention** (review §9): change A19 constriction → verify F1/F2 changes in the expected direction in the FINAL audio (after neural completion). This is DSS's causal-control test.
5. **Resource discipline**: Stage-2 / CoreArtic / DEF-01 FROZEN. Priority: B-ARCH four-way (10-metric matrix, emphasis on vowel recognition / reference similarity / unseen singer / articulation intervention) + DDSP-SVC baseline. No simultaneous KL deep-dive + KAN optimization + large-scale hybrid training.

## 8. Honest scope

- **Smooth-render listening (2026-09-29/30, principal, two rounds)**: /u/ 80% · /a/ 80% · /e/ 60–70% · /o/ ~50% · /i/ ~50% — back-vowel smoothing fix CONFIRMED by ear (reproducible across rounds); front-vowel (i/e/o) compression **reclassified as a B-ARCH test-set item** (third-party review #4: "not a deferred improvement item") — the next architecture round must demonstrate it can fix these.
- The listening task itself has noise (real references 3/6); listening numbers are baselines, not precision instruments — the upgraded ASR gate will harden them.
- All render-chain numbers concern STEADY vowels at fixed f0 without transitions, coarticulation, or residual texture.
- B-b-06 is audio-only (L1 acoustic evidence); physiological ground truth (G2) remains hardware-gated.
- The KL waveguide's low-frequency behavior at deep constrictions is a genuine research question — the fix may require structural changes to the delay-line formulation.
