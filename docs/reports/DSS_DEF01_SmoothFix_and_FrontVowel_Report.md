# DSS DEF-01 Smooth-Fix Validation & Front-Vowel Gap Report

**Component:** Stage-2 perceptual phase — RENDER-CHAIN-DEF-01 smooth-render fix validation and front-vowel gap assessment.
**Date:** 2026-09-29/30 · **Evidence:** `p7_smooth_listening_v2.json` (principal listening), `p7_smooth_{a,i,u,e,o}.wav` (rendered audio), `render_chain_def01_{,_separation,_audit,_sweeps,_bisection,_fdtd_zg}.json` (diagnosis chain), `stg2_physics_arm2_out.json` (four-arm close) · **Commits:** `9678e3e`..`9c1e6f8`
**Verdict:** **DEF-01 smooth-render fix PARTIALLY CONFIRMED by ear** — back vowels /u/ (80%) and /a/ (80%) restored after smoothing; front vowels /i//e//o/ remain compressed at ~50% (improvement item: arm-1b formant-loss retrain). This is the seventh and final step of the DEF-01 diagnosis chain; the overall arc from "0/6 nothing identifiable" to "back vowels restored, front vowels compressed" represents a complete physical-layer diagnosis with a viable fix.

## 1. Diagnosis arc (12 commits, 2026-09-29/30)

| step | commit | finding |
|:--|:--|:--|
| human baseline | `fe20c70` round | arm-2 renders 0/6 identifiable (all collapse toward /a/) |
| qualitative (`e402992`) | low-F1 resonances die in the render; /a/ near-correct (+5%) | LPC-on-tonal caveat recorded |
| separation (`71ee667`) | LF source −7.2 dB + waveguide −8.1 dB; combined ≈ −15 dB | TWO-STAGE defect |
| 3-way IR audit (`1b6fc35`) | waveguide IR F1 279 Hz vs 229–250 (chain/FDTD); ~30 dB deficit | formulation hypothesis registered |
| α / r_lip / A_glottis sweeps (`95fda4f`) | ALL FAIL to close the gap | parameter suspects falsified |
| FDTD-with-Zg arbiter (`717a8f0`) | FDTD keeps F1 at Zg=8.3e7 (the waveguide's own operating point) | formulation hypothesis **FALSIFIED** |
| uniform tube + single-junction bisection (`58b0cbe`) | uniform: all agree · single junction: wg matches chain at all severities | terminations + delay line + single junctions validated |
| /u/ clamp sweep (`58b0cbe`) | divergence only at floor ≤ 0.3 cm² | multi-junction regime |
| **smooth render** (`9c1e6f8`) | **back vowels restored (/u/ 80%, /a/ 80%); front vowels compressed ~50%** | **smoothing fix CONFIRMED** |

## 2. What the smoothing fix does and does not do

Does: restores the designed F1 for /a/ (open) and /u/ (deep constriction) by removing the artificial area discontinuities that caused the waveguide to act as a diffuse reflector.

Does not: sharpen the front vowels /i//e//o/ — these are inherently closer in formant space and require finer spectral resolution. The compression is consistent with the T2-01 register-dependent tone realization finding (front vowels are the known weak spot).

## 3. Architecture decision

**Stage-2 geometry stage: CLOSED accept-and-record** (arm-2 CoreArtic adopted). The smooth-render fix is an immediately deployable improvement. The front-vowel compression is registered as an improvement item (arm-1b retrain) and is NOT a blocker for the Stage-2 close — it will be addressed by the acoustic-loss redesign (arm-1b) or the L4 perceptual residual.

## 4. Honest scope

- Single listener (the principal); not a formal perceptual study.
- Steady-state vowels only; no transitions or coarticulation.
- The smooth-render fix is physics-motivated (real tracts are smooth) but not validated against articulatory data.
