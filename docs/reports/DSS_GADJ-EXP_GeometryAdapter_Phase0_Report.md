# DSS GADJ-EXP — GeometryAdapter 19→44 Phase 0: Bottleneck-Localization Report

**Component:** GeometryAdapter investigation (registered follow-up ① of the A3b 2026-09-18 review), per "GeometryAdapter 19→44 Ultimate Optimization Plan (Final Hardened Edition)"
**Date:** 2026-09-18 (revised same day per cross-review) · **Evidence:** `DSS_project/gadj_exp_out.json` · script `verify_gadj_exp.py` (755/800 FDTD-validated labels; per-utterance 80/20 split 597/158 — utterance-level, not frame-random; fitted decoders fit on train only, all headline numbers are held-out)
**Verdict:** **Not an optimization failure — a successful BOTTLENECK-LOCALIZATION experiment.** The "19→44 interpolation algorithm" hypothesis is now thoroughly excluded as the dominant cause of the production acoustic error; the deterministic-replacement route is CLOSED (0/7 candidates pass the independent-solver veto). Evidence class PROXY L1 / G1 only throughout.

## 1. Design: a system-level attribution (intervention) experiment

Dual track on the same held-out frames, independent fd resolvent as **absolute veto** (G-A3 — a candidate must beat the incumbent on *production* LSD to be adoptable, regardless of reconstruction beauty):
- **Track A (ref→ref, decoder ceiling):** if we held the CORRECT 19-node geometry, can a 19→44 map recover the correct 44-segment tract?
- **Track B (inv→ref, production):** KAN's actual `a19_inv` → adapter → a44 vs truth — the decision track.
- `lstsq-linear` (M = argmin‖M·a19 − a44‖_F, fitted on train only) is an **oracle-like decoder ceiling**: the freest possible linear map, no spline physics required.

## 2. Results (val split, independent fd resolvent)

| candidate | track A MAE44 / LSD | **track B (production) MAE44 / LSD** |
|:--|:--|:--|
| cubic-bspline (incumbent) | 0.059 cm² / 0.131 dB | **1.343 cm² / 2.254 dB** |
| linear / pchip | 0.337 / 0.543 | 1.372 / 2.313 |
| natural-cubic | 0.390 / 0.781 | 1.363 / 2.325 |
| log-* variants | 0.35–0.44 / 0.40–0.66 | 1.40–2.32 / 2.33–5.04 |
| **lstsq-linear (ceiling)** | **0.002 / 0.002** | 1.344 / 2.282 |

**The intervention logic:** fix the upstream, swap the decoder to near-perfect (0.002 cm² on ref inputs) — production LSD barely moves (2.254 → 2.282, −0.028 dB ≈ noise of the comparison). Decoder massively improved, acoustics did not follow ⇒ **the decoder is not the dominant cause**. The production error decomposes as: 19-node representation loss (not the main factor on this corpus) + 19→44 decoder error (small, ~0.13 dB) + **KAN 19-node inversion error (the current dominant bottleneck — already at its 1-NN oracle ceiling, 1.235 ≈ 1.238 cm²)**.

## 3. Findings

1. **"19-values-as-samples" is a semantic misinterpretation, not an upgrade:** a19 are lstsq B-spline control coefficients by corpus construction; every point-sampling interpolator (linear/PCHIP/natural-cubic, ±log-domain — all properly implemented, Fritsch–Carlson PCHIP included) loses to the incumbent on both tracks. The interpolation-algorithm question is settled: **stop spending R&D on deterministic interpolator swaps.**
2. **The incumbent is "cleared", not proven perfect:** "mainline unchanged" means the incumbent passed its own baseline-preservation comparison — no evidence supports replacing it (lstsq-linear's gorgeous 0.002 did NOT translate into production gain; that is exactly the veto gate doing its job). Adoption of anything later additionally requires re-running the A3/A4/B1/C1 evidence chain.
3. **Phase 1 Jacobian audit: pre-armed, not triggered.** The hardened three-layer audit (N=1000 interior stats 1e-4/5e-4/1e-3, cos ≥ 0.999, boundary-directed multi-eps sign consistency) is fully implemented in the script but is a dormant gate — no winner emerged to audit.
4. **Evidence-class discipline on the 19-node claim (tightened per review):** the supported statement is — *on the current 755/800 FDTD-validated corpus and its data-generation mechanism, a learnable linear 19→44 decoder is near-lossless, so there is no evidence that the current main error stems from 19-node representational capacity insufficiency.* NOT "19-node is information-sufficient for all real speech". Three questions remain outside this experiment: ① whether it holds after C2 real-audio calibration; ② under C5 independent post-render validation; ③ across the broader real articulation space.

## 4. The only remaining adapter-side lever — and its risk contract

**Phase-2 residual adapter (`A44 = A44_base·exp(r_θ)`, magnitude-limited ΔlogA44)** is the sole remaining GeometryAdapter experiment, now with a sharpened protocol:
- Loss must combine waveguide acoustic + **geometry trust region FIRST** (‖ΔA44‖/‖A44‖ ≤ ε_geo, ‖ΔA19‖ anchored) + parameter/residual trust region second + **independent-fd-resolvent validation as final adjudication** — never a bare retrain. (This experiment proves the protected object is the GEOMETRY, not KAN weights: KAN-param drift % ≠ geometry drift %.)
- A3b's solver-transfer risk applies verbatim: waveguide-domain gain must not be accepted without independent-solver gain.
- **Exit rule:** if Phase 2 cannot achieve a stable improvement under independent-FD + geometry preservation, STOP adapter work entirely and carry the current baseline into C2 real-audio tract calibration.

## 5. Evidence chain after A3b + GADJ-EXP (hypothesis ledger)

| Hypothesis | Experiment | Status |
|:--|:--|:--|
| KAN cannot learn 19-node geometry | A2: CSA MAE 1.235 ≈ oracle | partially excluded |
| 19→44 interpolation is the main bottleneck | lstsq ceiling 0.002 cm²; KAN input still ~2.28 dB | **basically excluded** |
| PCHIP/log/spline swap solves acoustic error | 0/7 beat baseline | **closed** |
| Direct acoustic FT of KAN improves production | A3b: independent LSD worsened | **closed** |
| Integer-delay quantisation is a real renderer error | FD-EXP: 47.9→0.61 Hz | retained as Adoption Candidate (B1→D1 gate) |
| Adapter residual ΔlogA44 can improve further | not yet tested | **only remaining adapter-side experiment** |
| 19-node capacity is insufficient | near-lossless linear decoder on this corpus | no current evidence |

**One-line engineering conclusion:** stop optimizing the interpolator, stop acoustic-tuning KAN; the live questions are the KAN 19-node inversion error itself, and — only under dual trust regions with independent-FD arbitration — a minimal ΔlogA44 residual; otherwise carry the baseline into C2.
