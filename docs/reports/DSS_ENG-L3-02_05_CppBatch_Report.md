# DSS ENG-L3-02/03/04/05 — C++ L3 Batch Port Report (basis · damping · nasal · LF interface · SIMD/MT)

**Evidence:** `DSS_project/eng_l3_full_out.json` · code `cpp/l3_engine.h` + `cpp/eng_l3_full.cpp` · bridge `verify_eng_l3_full.py` · **8/8 gates PASS** (7.3 s). Builds: MSVC `/fp:precise` (parity) + `/fp:fast /arch:AVX2` (fast).

## Results

| gate | scope | result |
|:--|:--|:--|
| G1 ×2 | B-spline basis 19→44 and 70→44 (Cox–de Boor, NumPy-linspace semantics) | **bit-exact vs NumPy mirror** (torch-vs-mirror ~3e-6 — torch basis is float32) |
| G2 | lattice with per-segment damping vectors (0–2 m⁻¹) | **bit-exact** |
| G3a | nasal branch open (velar port 0.7, 28 segs, 3-way P-node) | **bit-exact** |
| G3b | closed velum vs oral-only | envelope LSD **2.95e-05 dB** (A4-G1 convention); sample-level max\|Δ\| 1.98 documented as the 3-way-vs-2-way algebra property of the frozen Python design |
| G4 | end-to-end u_g → resample → lattice (damping+nasal) → 16 k | **bit-exact** vs mirror chain |
| G5 | multithread bench (B=32, 1 s, fast build) | 1t 0.105 s → 8t 0.045 s (**2.34×**); **RTF/voice 0.0014** |
| G6 | determinism | 5-process SHA-256 equal |

## Notes

1. **LF oscillator not ported (deliberate)**: `DifferentiableGlottalModel` carries torch-RNG noise — u_g is passed in as an input, mirroring the engine's source/tract module split. A bit-portable C++ LF (noise via a documented RNG contract) is a follow-up if Mode B needs offline-source parity.
2. **Bug caught by the parity discipline**: the 3-way velum override slot was off by one (Python's `f_right[V-1]` feeds **new f[V]**; the b-side is direct). First run diverged by 1.6e5; the mirror-vs-torch cross-check isolated the C++ side in one diagnostic step.
3. **G3b semantics**: closed-velum is envelope-equivalent, not sample-identical, to oral-only — an algebraic property of the frozen Python junction (P-node with dead port ≠ 2-way scattering at sample level); the A4 gate's "LSD 0.0000 dB" convention is the correct reading, now encoded in the C++ gate.
4. **MT scaling (2.34× @ 8 threads)** is bounded by per-voice work being small (0.1 s for 32 voice-seconds) — thread spawn dominates; the meaningful number is **RTF/voice 0.0014** (batch-amortized). AVX2 auto-vectorization covers the junction loops; no intrinsics needed at this stage.
5. Cumulative engine state: oral+damping+nasal lattice + LF interface all bit-parity-verified; remaining L3 = stability guards (L3-06), FDTD reference solver port (L3-07), LF oscillator, streaming integration (SYS-01).
