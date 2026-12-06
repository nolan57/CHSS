# DSS V4.0 Tract Physics Verification Report — A4 Nasal Coupling · A5 LF-Tract Interface · A6 Stability Gates

> **Date**: 2026-09-12 · Engine: v4.0 Kelly–Lochbaum waveguide (`tract/waveguide.py`, 86.5 kHz lattice, 44 oral + 28 nasal segments, one sample/segment)
> **Basis**: `docs/checklists/Project_Causality_V4_Execution_Checklist.md` (v0.5) gates for V4.0-A4/A5/A6 (§1.1); `docs/design/DSS_Architecture_v4.0_Execution_WBS.md`
> **Snapshot**: evidence bound to commit `0c2a2a5` (DSS_project); result JSONs `v40_a4/a5/a6_results.json`
> **Scope positioning**: gates are **A16-A-class implementation checks** (solver/metric independence), not physiological fidelity — that is deferred to V4.0-C2 / V4.0-04 / A16-B.

---

## 1. Engineering Summary

### A4 — Nasal tract coupling (G1–G3, 3/3 PASS)
- Added nasal branch geometry to `tract/tract_geometry.py`: `N_NASAL=28`, `nasal_branch_areas()`, `velar_nasal_vowel()` (velum port area `nasal[0] = 7.2e-4·weight`, **no absolute area floor** — fully controlled by the velum weight).
- `TractWaveguide.forward` gained `nasal_areas`/`velum_idx`; the velum junction is a 3-way scattering node.
- **Closed-velum correctness**: `velum_thresh=1e-9` — when nasal area is below threshold, `nasal_open` zeroes `f_nas_0` so the nasal branch is fully detached and the 3-way node degenerates **exactly** to the 2-way oral junction.

### A5 — LF source → waveguide interface (G1–G3, 3/3 PASS)
- New `tract/source_interface.py`: `ENGINE_RATE=16000`, `GLOTTAL_FLOW_GAIN=5e-4`, `lf_flow`, `resample_linear` (86491→16000), `lf_to_lattice`, `render_voiced`, `render_engine_16k` → `(p_16k, p_lat, u_16k)`, pitch meters (`epoch_f0`, `lf_pulse_period_f0`, `harmonic_f0`, `cep_f0`…), `lsd_db`.
- The **v6 LF glottal model is untouched** (source authority chart preserved): the interface only resamples and scales the glottal flow, then injects it as the glottal boundary volume-velocity.
- Pitch verification strategy (G1): the LF pulse has a **fractional-sample period**, which defeats integer-lag autocorrelation/cepstrum/HPS (all were fooled by ~491/569 Hz formant ringing). Final: measure f0 on the **pure source pulse by closing-edge epochs** (`epoch_f0`, exact), then prove the source→tract map is LTI by superposition → pitch preserved end-to-end **by theorem**.

### A6 — Physical stability gates (G1–G4, 4/4 PASS)
- New `tract/stability.py`: `bounded_squash` (tanh clamp to [AREA_LO=1e-6, AREA_HI=25e-4] m² and [DAMP_LO=0.0, DAMP_HI=2.0]), `guard_nan`, `anti_clip_limiter` (|y| ≤ limit), `stability_sweep` (with per-probe progress callback).
- **Operational lesson (this run):** the per-sample lattice loop builds an **autograd graph spanning every sample**. Running the 60 s measurement sweep in grad-mode retained the whole 865k-step graph (RSS ~19 GB, host froze twice). Fix: all measurement/verification paths run under `torch.no_grad()` → peak RSS flat at tens of MB regardless of probe length. The differentiable path (production training) intentionally still builds graphs — for training use short windows / GPU batches.

## 2. Verification Results

### A4 — Nasalized /ã/ vs oral /a/
| Gate | Result | Data |
|:--|:--|:--|
| G1 closed-velum reduces to 2-way oral | ✅ PASS | weight=0.0 render vs no-nasal render: **LSD = 0.0000 dB** (bit-identical collapse) |
| G2 /ã/ vs /a/ spectral contrast | ✅ PASS | **LSD = 5.988 dB**; F1 299 → 299 Hz; low-band rise **+2.43 dB** (nasality) |
| G3 stable, no energy growth | ✅ PASS | finite; e_head=1.90e+06, e_tail=0.00e+00 |

### A5 — End-to-end voicing at target f0
| Gate | Result | Data |
|:--|:--|:--|
| G1 LF period ±1 cent + source→tract LTI | ✅ PASS | LF-core f0 = 100.0000 / 200.0000 / 299.9969 Hz (**err +0.000 / −0.018 ct**); additivity **121.7 dB**, homogeneity **359.8 dB**, time-invariance **353.8 dB** ⇒ end-to-end pitch preserved exactly |
| G2 2 s voicing finite, no blow-up | ✅ PASS | finite; e_head=6.797e+01, e_tail=6.374e+01 |
| G3 16k engine f0 ±1 cent, LSD < 2 dB | ✅ PASS | engine f0=**200.00 Hz** (+0.000 ct); round-trip smoothed-envelope **LSD = 1.053 dB** |

### A6 — Invasive stability sweep
| Gate | Result | Data |
|:--|:--|:--|
| G1 tanh squash bounds | ✅ PASS | raw areas [−1e6, +1e6] → **[1e-6, 25e-4]** (bounds inclusive; saturation lands exactly on the edge) |
| G2 NaN guard | ✅ PASS | NaN/inf nulled + counted (nan_count=2, clean sample `[1.0, 0.0, 0.0, −2.0]`) |
| G3 anti-clip limiter | ✅ PASS | |y| ≤ 1e3 (`[1000, −1000, 1.0, 462.1]`) |
| G4 60 s invasive sweep | ✅ PASS | 6 probes × 10 s: all **finite**, **nan=0**, **max|y| ∈ [0.042, 333]** (no clip hits), **tail/head growth ∈ [0.948, 1.034]** (≈ neutral), zero divergence |

G4 probe set: alternating extreme areas + 10 Hz impulse train · injected noise (amp 1e-3) · voiced /u/ driven 700 Hz · occluded glottis 60 Hz · uniform wide nasal branch · closed velum + max damping. Sample-quantized total = 59.99998 s; gate tolerance `>= 60.0 − 0.01` s (6 × int(round(10·sr)) samples).

## 3. Key Findings

1. **A4**: closed-velum self-consistency is the hard part of nasal coupling; a residual sub-threshold coupling (e.g., a 0.1 cm² floor) still shifts resonances through the nasal cavity — the threshold-switch + zeroed mask is what makes `/a/ ≡ /ã|weight=0/` bit-exact.
2. **A5**: output-domain pitch meters cannot certify the LF interface — the fractional-period source plus strong F1 ringing makes every integer-lag method equivocal. The trusted chain is: source-pulse epoch f0 (exact) + LTI-superposition proof (transfer of exactness). `epoch_f0` is only reliable on a clean pulse (mixing breath noise at pitch-range S/N breaks it).
3. **A6**: a purely numerical stability gate is only credible if the sweep itself cannot be destabilized by the framework (see autograd-graph RSS finding above). All per-probe metrics sweep clean, including near-occlusion and closed-velum cases.

## 4. MATLAB Cross-Validation Judgment (A16-A solver-independence)

Priority and per-sub-task plan recorded in the checklist resolved-decisions (2026-09-12): **A5 > A4 > A6**.
- **A5**: independent LF re-synthesis + glottal-flow boundary gain (~5000-sample flow ∝ 5e-4·GLOTTAL_FLOW_GAIN) + per-epoch f0 match within ±1 cent — highest value, least rework.
- **A4**: independent nasal-branch transmission-line / chain-matrix spectral solver vs waveguide nasal anti-resonance.
- **A6**: control-theoretic eigenvalue / root-locus analysis on the linearized junction-parameterized lattice to ground the tanh/clip bounds analytically.
Positioning: solver independence (A16-A-class), never physiological ground truth.

### Executed — A5 arm (independent MATLAB re-implementation), 4/4 PASS (2026-09-12)

`DSS_project/verify_A5_LF_Interface.m` re-derives the v6 LF pulse equations (DEV-1 continuous open/close phases, control maps Ra/Re/Rk/A0, EMA breath mixing) and mirrors the PyTorch gate protocol. Evidence (run fixed-seeded):

| MATLAB test | Value | PyTorch reference |
|:--|:--|:--|
| T1 LF-core epoch-f0 (pure carrier) | 100.0000 / 200.0000 / 299.9969 Hz, err +0.000 / +0.000 / −0.018 ct | same targets: +0.000 / −0.018 ct |
| T2 interface resample+scale additivity / homogeneity | 2.070e-16 / 0.000e+00 | 121.7 / 359.8 dB |
| T3 tract-path noise-superposition / homogeneity / TI / finite | 3.33e-13…6.07e-12 / 0 / 0 / 1 | LTI proof (Theorem transfer of exactness) |
| T4 pure-carrier round-trip f0, mixed round-trip LSD | exact / 0.360 dB < 2 | 200.00 Hz (+0.000 ct) / 1.053 dB |

Conclusion: **A5 verified independently in a second solver environment; gate expectations reproduced to machine precision.** The earliest MATLAB attempt (half-cosine pseudo-LF + crude AC peak-pick) failed because it re-introduced exactly the estimator defects A5 is designed around — a live confirmation of §3 Finding 2. Non-gating observations from the independent run: harmonic-comb recovers the true f0 at 100/300 Hz but slips to 3×f0 at 200 Hz (the ~700 Hz F1 peak); LP-epoch reads the ring edges; pure-carrier LSD is numerically unstable (deep spectral notches) so LSD is gated on the mixed render, matching PyTorch. A4/A6 cross-validation arms remain recorded, not executed.

## 5. Artifacts

`DSS_project/tract/tract_geometry.py` (nasal geometry) · `tract/waveguide.py` (nasal junction, velum threshold, preallocated output) · `tract/source_interface.py` · `tract/stability.py` · `verify_v40_a4_nasal.py` / `verify_v40_a5_interface.py` / `verify_v40_a6_stability.py` · `v40_a4_results.json` / `v40_a5_results.json` / `v40_a6_results.json` · `verify_A5_LF_Interface.m` (**MATLAB cross-validation, 4/4 PASS**) · `docs/reports/v40_a4_nasal.png` / `v40_a5_interface.png`. Registration: `PROJECT_ARTIFACT_INDEX.md` §1.7; checklist v0.5 execution log.