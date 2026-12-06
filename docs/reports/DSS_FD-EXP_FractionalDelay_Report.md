# DSS FD-EXP — Fractional-Delay Experimental Arm Report

**Component:** FD-EXP (experiment, not a WBS component) — Early-Insertion Technology Guidance, adopted 2026-09-18
**Date:** 2026-09-18
**Status:** EVIDENCE COLLECTED (11/11 gates PASS incl. one documented rejection) — **NO ADOPTION**; decision deferred to the FD Adoption Decision Gate (after V4.1-B1 acceptance, before V4.0-D1)
**Isolation:** mainline untouched (`tract/waveguide.py` unmodified; experimental `FDWaveguide` subclass lives only inside `verify_fd_exp.py`)
**Evidence:** `DSS_project/fd_exp_out.json` · script `DSS_project/verify_fd_exp.py` · log reproduced by `python -X utf8 verify_fd_exp.py`

---

## 1. Purpose and design

Measures whether replacing integer-sample scattering-junction delays with fractional-delay interpolation enables continuous sub-sample tract-length control (L_eff = L·(N+ε)/N, ε ∈ [0,1)), and at what cost. Arms (never combined): `integer` (ε quantised — the baseline limitation), `lagrange1` (linear), `lagrange3` (3-tap, DC-exact), `thiran1` (1st-order all-pass). Per-junction fraction f = ε/44; DC group delay of every interpolator is exactly f by construction.

**Independent truth:** uniform-tube quarter-wave analytic modes F_k(ε) = (2k−1)·c/(4·L_eff) — the same analytic family as the V4.0-A1 gate (491/1475 Hz at ε=0); NOT the training solver. Metrics: |F1/F2/F3 − qw-analytic| (mean/max), adjacent-ε step deviation vs analytic derivative, F1 monotonicity, DC-delay exactness, stability (finite, no energy growth), ε=0 bit-identity with the frozen `TractWaveguide`, single-batch RTF.

## 2. Results

| arm | mean \|ΔF1\| Hz | max \|ΔFk\| Hz | step dev Hz | F1 mono \|ρ\| | RTF (B=1 CPU) |
|:--|--:|--:|--:|--:|--:|
| integer (baseline) | 4.82 | 47.91 | — (10.9 Hz full step) | — | 9.45 |
| **lagrange3** | 0.11 | **0.61** | 0.03 | 1.0000 | 13.57 |
| lagrange1 | 0.10 | 1.14 | 0.03 | 1.0000 | 12.04 |
| thiran1 | 0.14 | 1507.89 | 0.13 | 0.9999 | 13.72 |

Gates: FD-0.1 filter DC delay exact (worst 1.73e-7) · FD-0.2 ε=0 bit-identity with frozen waveguide (all modes) · FD-1 Lagrange arms measurably improve formant resolution (0.10–0.11 Hz vs 4.82 Hz mean; 0.61–1.14 Hz vs 47.91 Hz max) · FD-2 no stepping artifacts (0.03 Hz ≪ 2 Hz) + monotone (ρ = 1.0000) · FD-3 stability clean (tail/head ≤ 0.01) + /a/ realism: F1 shifts −7.48 Hz at ε=0.5 (analytic ≈ −7.7 Hz).

## 3. Findings

1. **The integer-delay quantisation is real and material:** one full length step (dx = 3.98 mm) = 10.9 Hz on F1 and up to 47.9 Hz error on upper formants at intermediate lengths; fractional delay removes it to 0.03 Hz residual.
2. **lagrange3 is the accuracy-first adoption candidate** (best max |ΔFk| 0.61 Hz; identical stepping/monotonicity profile to lagrange1); **lagrange1 is the efficiency fallback** (max 1.14 Hz at ~11% lower render cost). This experiment has NOT proven lagrange3's extra cost is worth productionising — that trade-off is decided at the Adoption Decision Gate against the *vectorised* RTF numbers, not these single-batch unvectorised ones.
3. **thiran1 is REJECTED by evidence:** at the tiny fractions this lattice needs (f = ε/44 ≤ 0.023), the 1st-order all-pass coefficient a = (1−f)/(1+f) ≈ 0.955–1 places the pole at **z = −a, INSIDE the unit circle but hugging z = −1 (Nyquist)** — the filter is stable and DC-group-delay-exact, yet its high-frequency phase/group-delay response is severely distorted, which corrupts upper-formant structure (max |ΔFk| 1507.89 Hz; /a/ F1 shift −571 Hz vs −7.5 Hz expected). F1 itself was accurate (0.14 Hz) — the damage is frequency-dependent, exactly where a DC-exact delay spec does not protect. (Correction 2026-09-18: an earlier draft of this finding said "pole just outside the unit circle" — wrong; the pole modulus is a < 1. The rejection stands; the physical explanation is HF group-delay distortion from the pole hugging −1.) This empirically confirms the guidance's ordering ("Lagrange first, Thiran second, only if needed" — it is not needed).
4. **Cost — not yet interpretable as a production verdict:** FD adds +27–45% single-batch CPU render overhead (9.45 → 12.0–13.6 RTF) for the experimental, non-vectorised implementation; D-phase vectorisation applies to integer and FD alike, and the RTF comparison must be re-measured after vectorisation before any "not worth it" conclusion.

## 4. Disposition

Evidence package for the **FD Adoption Decision Gate** (sited between V4.1-B1 acceptance and V4.0-D1 start). Adoption additionally requires: ① waveguide gates re-run on the FD-augmented renderer; ② corpus impact assessment (41,610 pairs — affected data re-rendered in principle, full invalidation NOT presupposed); ③ C1 joint-graph re-validation; ④ Flow-M6 distribution-drift check; ⑤ re-render/retrain cost decision. Any item unacceptable → FD stays a research branch. No existing task IDs, dependencies, or gates modified.
