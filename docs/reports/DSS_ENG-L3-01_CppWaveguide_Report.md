# DSS ENG-L3-01 — C++ Kelly–Lochbaum Lattice Port Report (first vertical slice)

**Component:** ENG-L3-01 (C++ checklist Phase-1 head), per "Project Causality V4 C++ Engineering Implementation Checklist (opencode)"
**Date:** 2026-09-18 · **Evidence:** `DSS_project/eng_l3_cpp_out.json` · code `DSS_project/cpp/` (`waveguide_core.h`, `eng_l3_main.cpp`, `build_eng_l3.bat`) · bridge `verify_eng_l3_cpp.py`
**Verdict:** **5/5 gates PASS.** Toolchain: MSVC 19.51 (found in-repo at `D:\Applications\VisualStudio`; no installs needed). No Python mainline file touched.

## Results

| gate | result |
|:--|:--|
| G1 parity sample-exact | **byte-identical** (max\|Δ\| = 0) vs the NumPy IEEE mirror, B=8 (/a/, /u/, uniform, 5 smoothed-random), S=8192 |
| G2 fast-build envelope | LSD 2.0e-14 dB (/fp:fast + AVX2 + FMA) |
| G3 A16-A independence | C++ envelope vs state-space resolvent: /a/ 1.424 dB, /u/ 1.160 dB (< 2, A1-class) |
| G4 determinism | 5 separate-process runs SHA-256-equal (A17 within-engine) |
| G5 performance | **237× / 120× / 42×** vs torch (B=1/8/32, S=65536); C++ single-voice RTF **0.0258** (torch 6.13); B=32 RTF 0.164 — subprocess-spawn overhead included, in-process will be faster. ENG-SYS-03 baseline evidence; the T1-3a "87% in the lattice loop" bottleneck is confirmed and addressed. |

## The D1 amendment (load-bearing finding)

The first parity run failed with max\|Δ\| = 2.2e-11 — bisected to **torch eager `scalar/tensor` division differing from IEEE-exact rounding by 1 ulp** on the glottal gain (k = 416.24/8e-5: torch 5202999.999999999 vs CPython/NumPy/MSVC 5203000.0), amplified through 8192 recursive lattice steps. Consequence, now recorded in the checklist:

> **The bit-level parity reference is the NumPy plain-double mirror** (identical op order; equals C++ UCRT ops bit-exactly). Torch renders are verified by envelope/behavioral gates (G2/G3) — torch itself is NOT a bit-stable reference. This amends D1's "sample-exact match with the Python renderer": "Python renderer" for parity = the IEEE mirror of `waveguide.py`, with the torch-vs-mirror ulp-noise floor (2.2e-11 @ S=8192) reported alongside.

## Scope & seams

Oral 44-seg lattice only (integer junction delays, uniform wall loss, glottal/lip boundaries) — nasal (ENG-L3-04), piecewise damping (ENG-L3-03), LF source interface (ENG-L3-05), streaming (ENG-SYS-01) excluded by design. D4 discipline held (all state pre-allocated; process() zero-heap-alloc). The junction-write step carries a documented seam for the Fractional-Delay adoption (B1→D1 gate). MSVC `/fp:precise` = parity; `/fp:fast /arch:AVX2` = fast.
