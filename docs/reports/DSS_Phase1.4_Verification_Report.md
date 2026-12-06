# DSS Phase 1.4 — Verification Report (control-pathway fix + vocal-tract centroid authority + MOSNet pause)

> **Date**: 2026-09-03 · basis the action checklist from the Phase 1.3 verification conclusions
> **Core actions**: ① per-head gradient balancing (uncertainty weighting) ② differentiable vocal-tract model supplies centroid authority ③ MOSNet gate paused ④ H2/H1 evaluation denoising
> **Engine**: `dss_model_v4.py` (LF glottal source + differentiable vocal-tract F2 stage); trained 1500 steps × 2 iterations (~80 min each)

---

## 1. Actions Implemented and Results

### ① Per-head gradient balancing (Kendall uncertainty weighting) → partial achievement + new finding

Implementation: `loss = Σ_k exp(-lv_k)·L_k + lv_k` (7 terms: 6 identity dims + spec), lv ∈ [-2,2], weight lower bound 0.3.

| Iteration | Result |
|:--|:--|
| v4 first training | **new failure mode**: the f0 term's lv saturates to +4 (weight 0.018) → f0 identity "legitimately optimized away" (\|r\|f0=0.03, raw loss bursting to 25515) |
| v4b (fixed) | f0 fixed weight 1.0 (proven learnable by micro-experiment) + the other 6 terms uncertainty-weighted + lower bound 0.3 → **f0 0.997 / tension 0.868** stable |

Conclusion: uncertainty weighting solves the "scale-starvation" directionality but exposes its own failure mode (a large loss term can be down-weighted without bound until the corresponding head is shut off) — **"a fixed-weight head + weighting the rest + a weight lower bound" is the current reliable form**. The small-range dimensions' identity gain is still compressed (larynx gain 0.50, tension gain ~0.7–0.9): progressive convergence rather than a step change; further convergence needs more steps or per-head Adam.

### ② Centroid-authority supply (v4 vocal-tract model) → ✅ core success

Evidence-taking process across three physical iterations:

| Plan | Physical measurement | Verdict |
|:--|:--|:--|
| v4a: F2 fixed 1800Hz, tension→gain | centroid authority only 30Hz — Ra darkening and F2-gain brightening **cancel along the same axis** | ❌ |
| v4b: tension→F2 position (250→3300Hz) | centroid **232→1458Hz (1226Hz authority, monotonic)**; but tension simultaneously drives Ra darkening → H2/H1 non-monotonic; at tn=0 F2≈250Hz resonates with the fundamental at peak 5.0 | ⚠ |
| **v4c (final)**: architecture-level decoupling + tanh limiting | **tension→centroid 273→1445Hz (1172Hz, monotonic)**; larynx→Ra (H2/H1 **12.3dB monotonic**); the two axes do not interfere; peak ≤1.0 | ✅ |

**Key architectural decision (carrying through the Phase 1.2 lesson)**: tension owns only the F2 position (brightness axis), larynx owns Ra+Rk (glottal-quality axis) — single physical-pathway ownership, eliminating inter-axis cancellation architecturally.

### ③ Metric-observable correction (third lesson, the decisive finding of this round)

End-to-end evaluation still FAILed at first (tension→centroid partial correlation 0.016), yet the neutral-scan authority is 4.2 — the contradiction is diagnosed as an **observable error**: as the F2 position sweeps across the harmonic comb, the per-harmonic centroid saw-tooth oscillates (rises and falls each time a harmonic is crossed), so both marginal and partial correlations are decorrelated. After switching to the **envelope centroid** (the centroid of the 1/3-octave smoothed spectrum, tracking the formant position rather than the comb teeth):

| Observable | tension marginal \|r\| | tension partial correlation |
|:--|:--|:--|
| raw centroid (harmonic-comb sensitive) | 0.113 | 0.016 |
| **envelope centroid** | **0.630** | **0.837 ≥ 0.81 ✅** |

**The tension control pathway meets the bar end-to-end** (Phase 1.3's failed item 2 passes after the observable correction). The methodology chain is now complete: marginal Pearson → partial correlation → envelope centroid (harmonic-comb-robust brightness).

### ④ MOSNet gate: paused per the action checklist

v4 evaluation MOSNet=0.53 (tanh limiting + bright F2 scan). Consistent with the Phase 1.2/1.3 conclusions: the synthesized-timbre/MOSNet compatibility needs the Phase 2.0 vocal-tract dynamics + enhancement layer; this round only records, does not optimize.

### ⑤ H2/H1 evaluation denoising: partially complete

Physical layer (larynx→Ra) 12.3dB monotonic ✅. End-to-end: larynx identity corr 0.911 but **gain 0.50** (range [0.29,0.85]); the low-noise subset is only n=4, insufficient to rule — carried to Phase 1.5 (retest after per-head convergence enhancement).

## 2. Summary Verdict (against the Phase 1.3 failed items)

| Phase 1.3 failed item | Phase 1.4 result |
|:--|:--|
| verification item 2: tension→centroid partial correlation 0.15 < 0.81 | **✅ 0.837 (envelope-centroid partial correlation)** — pathway fix achieved |
| verification item 3: MOS < 1.0 | **paused** per the action plan (recorded 0.53), moved to Phase 2.0 |
| verification item 5: H2/H1 end-to-end not implemented | physical layer ✅ 12.3dB (larynx axis); end-to-end gain 0.50 not converged — **open item moved to Phase 1.5** |
| differentiability / physical gates | inherited passing (full-rank 16/16, peak ≤1.0, no NaN) |

**The core Phase 1.4 goal (fixing the tension control pathway) is achieved.** Unfinished items: small-range-head identity-gain convergence (0.5–0.87) and H2/H1 end-to-end implementation → Phase 1.5.

## 3. Phase 1.5 Recommendations

1. **Identity-gain convergence**: extend training (3000–5000 steps) or per-head Adam/GradNorm; add per-dimension realized gain to the monitoring metrics.
2. **H2/H1 end-to-end retest**: conditioned on deterministic noise + a matched larynx implementation range; if still low after the gain fix, switch to the spectral-envelope slope as a robust H2/H1 observable.
3. **Perceptual verification of the F2 scan**: the F2 position is formant migration (a golden audible parameter); recommend manual listening of `eval_samples_v4/` to confirm perceptual validity (the substitute during the MOSNet pause).
4. Phase 2.0 (vocal-tract dynamics + enhancement layer + MOSNet restoration) per the original roadmap.

## 4. Artifacts

`dss_model_v4.py` (FIX-A final form: F2 position axis + decoupling + tanh), `run_phase1.py` (v4 + uncertainty weighting + f0 fixed weight + weight lower bound), `phase1_4{,b}_run.log`, `checkpoints/dss_phase1_v4_best.pth` (best@920), `eval_v4.log` / `phase1_v4_eval_results.json` / `phase1_4_axis_results.json` (envelope-centroid and H2/H1 axis data), `eval_samples_v4/` (100 samples).
