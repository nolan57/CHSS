# DSS Stage-2 Perceptual Phase — Four-Arm Close, Human Baseline, and RENDER-CHAIN-DEF-01 Report

**Component:** Stage-2 perceptual-phase opening (post accept-and-record): the four-arm acoustic-loss adjudication, the B-b-06 target-singer chain, the D-LEN/D-REG resolutions, and the path-⑦ listening baseline that exposed and localized RENDER-CHAIN-DEF-01.
**Date:** 2026-09-29/30 · **Evidence:** `stg2_physics_arm2_out.json`, `stg2_physics_arm1b_out.json`, `p7_asr_gate_out.json`, `p7_listen_out.json`, `dlen_perceptual_out.json`, `can_t2reg_fit.json`, `render_chain_def01{,_separation,_audit,_sweeps}.json`, `can_bb06_audit.json`, `data_pipeline/can_bb06_6d/` · commits `5235ecc`..`95fda4f` · criteria §11e.7 / §11f.2.
**Verdict:** **Stage-2 geometry stage CLOSED accept-and-record** (arm-2 adopted: physiology by construction + D5 confirmed + 7.59 dB vs the static prior's 6.76, machinery floor 6.14). **Human listening measured the true baseline: rendered vowels 0/6 identifiable** — and the defect chain localized to **RENDER-CHAIN-DEF-01: low-F1 resonances die in the render chain** (two-stage: LF source −7.2 dB + waveguide −8.1 dB; waveguide IR F1 shifted 229–250 → 279 Hz, ~30 dB relative deficit vs both validated models). Three parameter suspects falsified; remaining hypothesis = **formulation-level discrepancy** (chain ideal-flow-source vs waveguide finite-impedance glottis), arbiter registered (FDTD-with-Zg).

## 1. Four-arm acoustic-loss adjudication (the principal's step-0)

| arm | design | P-c pred-vs-ref | A16-B | outcome |
|:--|:--|:--|:--|:--|
| baseline | control-space qg-L1 | 11.03 dB | 100% | acoustically off, physiologically valid |
| arm-1 | + chain-formant loss (dominant) | **7.70 dB** | **0%** | mechanism proven, physiology lost |
| arm-1b | + L1 anchor + log-space barrier | diverged | 0% | barrier gradient explosion, no grad clip |
| **arm-2** | **10-D articulator head → artic_area** | **7.59 dB** | **100% (by construction)** | **ADOPTED** |

Arm-2 (CoreArtic: sigmoid-scaled params in the inversion family's RANGES → hard-bounded smooth profiles; D6 consumption via coarse_projection → a19) structurally sidesteps both the control non-uniqueness and the B-spline expansion overshoot. **Stage-2 geometry stage closed accept-and-record**: D5/R-B3 CONFIRMED (stratified 10-speaker holdout, mean-embedding protocol, holdout qg-L1 0.00384 ≈ train 0.00393) + structural physiology + an articulating core within 0.83 dB of an unarticulating prior and 1.45 dB of the machinery floor (6.14 dB).

## 2. B-b-06 target-singer chain — COMPLETE

Material located (`D:\Docs\dataset-tools\datasets\clips` + `D:\Docs\Clips-Lyrics`): 950 clips / 120 songs, 44.1 kHz mono; **106 aligned singing clips with MFA TextGrids in Cantonese IPA** (jyutping-based — direct E0 interface). Coverage audit (`can_bb06_audit.py`, word-anchored two-tier parse): **onsets 19/19, 18 nuclei, 45 finals, all 6 codae**, 1,873 phones 0 unmapped. 6D extraction (`can_bb06_extract6d.py`): 106/106 clips, 47,783 frames @ FPS=100. **G2 decision: deferred/hardware-gated** — audio-only corpus = L1 acoustic evidence (adapter material + coverage), not physiological ground truth. B-b-05 prerequisites COMPLETE.

## 3. D-LEN / D-REG resolved (Cantonese rulings)

- **D-LEN: aa/a contrast PERCEIVABLE 24/24 = 100%** (2AFC on the speaker's own citation takes; scoring-bug fixed, recomputed from the trial log). Duration is not the carrier (T2-04 stands) but quality carries it → length machinery re-spec proceeds **formant-carried**.
- **D-REG: 5-point realization curves fitted** (`can_t2reg_fit.json`, registers lo/mel×3/hi). **Non-monotonic in register** (si4 strong fall only at mel mid/high; R² 0.004–0.70) → linear f0 rules rejected; tone map goes **register-binned per-tone target table** (5 bins × 6 tones).

## 4. Path-⑦: instrument validation first, then the human baseline

- **Scaffold v0 instrument-validation FAIL**: 3-formant kNN scores 37% REAL-vs-REAL (chance 17%) — rendered-side numbers VOID; upgrade registered (mel-segment features or HF phoneme model via hf-mirror; re-validate ≥ 70%).
- **Human listening baseline** (18-trial 6-way identification, principal): **arm-2 renders 0/6** (all collapse toward /a/), prior renders 2/6 (~chance), real references 3/6 (task-hardness caveat). **By ear: the render chain does not yet carry vowel identity** — the LSD-vs-prior race was a red herring (neither articulates).

## 5. RENDER-CHAIN-DEF-01 — diagnosis chain (five steps, each committed)

1. **定性** (`e402992`): constricted geometries' low F1 dies in the render; /a/ open geometry near-correct (+5%). LPC-on-tonal-renders caveat recorded (use spectral peaks).
2. **分离** (`71ee667`): three excitations into the same /u/ waveguide — white-noise isolates the waveguide response (250 Hz −8.1 dB vs 1150), LF source adds −7.2 dB; combined ≈ −15 dB closes the observed budget. Impulse-train path unusable (API).
3. **三方 IR 审计** (`1b6fc35`): waveguide impulse-response FFT vs webster chain vs independent FDTD — **F1 shifted 229–250 → 279 Hz, ~30 dB relative deficit**; both validated models agree F1 should dominate.
4. **参数证伪** (`95fda4f`): wall-loss α (4 values), lip r_lip (3), glottal A_glottis (3) ALL fail to close the gap.
5. **剩余假设 = formulation-level**: the chain's `H = 1/(M11 − Z_term·M21)` encodes an IDEAL-FLOW-SOURCE glottis; the waveguide is a finite-impedance boundary. **Registered arbiter: run the V4.0-C4 FDTD with a finite glottal Zg** — if FDTD-with-Zg also loses F1 dominance, the CHAIN's ideal-flow assumption is the artifact (and "DEF-01" re-judges as a chain-model limitation, not a waveguide bug). Deeper theory layer also registered: 1-D plane-wave assumption itself degrades at 0.3 cm² constrictions (cross-modes) — final ownership belongs to real articulatory data (B-b-06/G2 hardware track).

## 5a. ADDENDUM (2026-09-30, post-report) — the arbiter RAN and the formulation hypothesis is FALSIFIED

This report was written BEFORE the registered arbiter executed; the work digest reflects the newer state. Arbiter result (`probe_fdtd_zg.py` + `render_chain_def01_fdtd_zg.json`, commit `717a8f0`): **FDTD with the waveguide's own Zg (8.3e7) KEEPS the /u/ F1 dominance** (230 Hz, +4.4 dB vs rigid +4.5; +3.5 dB at Zg=1e7; soft-Zg degradation only below 3e6, divergence at 1e6). Therefore: the chain's ideal-flow-source assumption is NOT the artifact; **DEF-01 is localized to the KL waveguide implementation / lattice path** — with the precise wording "localized suspect, specific defect not yet identified" (the third-party review's refinement is adopted; "waveguide bug proven" overstates). Zg wording refinement also adopted: finite Zg DOES affect F1 at sufficiently low impedance, but the effect is insufficient at the KL operating point to explain the disappearance.

Third-party review decisions adopted (2026-09-30): (1) stage semantics registered — **Stage-2 Geometry = CLOSED · Stage-2 Renderer = BLOCKED (DEF-01) · Stage-2 Perceptual = OPEN · Full Route-B = NOT READY**; (2) next step = `DEF-01-KL-AUDIT` five unit tests (A reflection-coefficient node test · B loss-off/on · C sample-by-sample divergence localization · D low-frequency IR three-way · E boundary replacement), plus a minimal one-click repro package; (3) KAN/geometry optimization PAUSED (causal bottleneck: a wrong renderer would teach every downstream layer the wrong acoustics); (4) confidence framing adopted: physics route ~85-90% engineering confidence, KL repair restoring F1 ~80-90%, full perceptual success 60-75%.

## 5b. ADDENDUM 2 (2026-09-30, final) — convergence matrix: MODEL-FORM DIVERGENCE, "implementation defect" WITHDRAWN

The KL-AUDIT unit tests (adopted from the third-party review) produced a decisive refinement: (A) the waveguide matches the 2-segment analytic tan-formula to ±1 Hz at ALL severities (490/491, 352/353, 262/263, 191/192) — scattering/delay/terminations are correct; (B) loss-off (α=0) leaves the /u/ F1 dead at 279 Hz — wall-loss eliminated. The full **convergence matrix** (each model N-refined to convergence): waveguide → F1 286 Hz weak (−4.9 dB); chain → 255 Hz dominant (+23.7); FDTD → 235 Hz. **Three self-consistent formulations, each passing its own 2-segment validation (chain −2.6..−3.5% = its resistive lip-load correction, small/physical), give three different answers on the extreme multi-step /u/ profile.** "Implementation defect" is WITHDRAWN; final state = **model-form divergence on sharp multi-step constrictions, ground truth unresolved between formulations**. Practical consequence unchanged (0/6 baseline). **Resolution path adopted: physics-motivated profile smoothing** (real tracts are smooth; the models converge at moderate constrictions — floor experiments) — immediately testable; long-term: 2-D reference + articulatory calibration.

## 6. Honest scope

- Stage-2 verdict unchanged (relative D5 statement); what changed is the instrument: intelligibility is now measured where it lives (ears, ASR) and the render chain's low-F1 defect is quantified, localized, and budget-closed.
- The listening task itself has noise (real references 3/6) — listening numbers are baselines, not precision instruments; the upgraded ASR gate (≥ 70% real-vs-real) will harden them.
- All of today's render-chain numbers concern STEADY 200 Hz vowels without transitions/residual texture — the full lyric chain adds more factors.
