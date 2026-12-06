# DSS Phase 2.0 — Pre-Flight Execution Report (P2 Checklist pre-items) + Core 1 design brief

> **Date**: 2026-09-04 · continuation of Phase 1.5. Executed Pre-Flight 2/3 of the P2 Checklist (Pre-Flight 1 human-ear ABX deferred to the end of Phase 2.0 by decision).
> **Incident**: during this period `run_phase1.py` was truncated to 0 bytes by a failed patch script; fully rebuilt to the Phase 1.5 final state (including all accumulated patches and the airflow fix below), functionality verified by smoke test + full 3000-step retraining.

---

## Pre-Flight 2 — Airflow gain investigation: root cause found and fixed ✅ (not hypotheses H1/H2)

| Hypothesis | Test | Result |
|:--|:--|:--|
| H1: tanh limiter squashes the loudness axis | pre-tanh \|x\|>2 proportion = 1.5% | ❌ excluded (saturation region tiny) |
| H2: A0 range is only 2× | A0 realized [0.53,0.92] | partially related but not the main cause |
| **H3 (actual root cause): sampling-range mismatch** | `sample_controls` samples airflow∈**[0,2]** for v4 (inheriting v1's `AIRFLOW_MAX=2.0`), while the v4 adapter A0 maps over domain **[0,1]** | ✅ **confirmed**: half the control space is covered by a clamp dead-zone → airflow identity MSE floor 0.238 (the other five dims 0.0001), gain 0.58 |

**Fix** (`run_phase1.py` v4 branch): airflow sampling changed to [0,1]. **3000-step retraining after the fix**: all six dims reach identity — f0 0.997/0.99, tension 1.000/1.00, **airflow 1.000/1.00**, larynx 1.000/1.00, ω 1.000/1.00, attack 1.000/0.99; best val mean **0.9987** (highest in the project).

**Residual finding (new open item)**: airflow parameter identity is perfect, but RMS vs airflow |r|=0.007 — **the tanh limiter squashes the loudness axis** (an A8-limiter side effect: airflow's audible channel is loudness, and tanh normalizes loudness). Fix direction: add an airflow-exclusive post-stage gain **after** `tanh` (`y *= 0.4+0.6·airflow`), routing the loudness axis around the limiter — a design-level correction of the A6/A8 interaction, folded into Core 1.

## Pre-Flight 3 — envelope-slope sample expansion n=8→40: ❌ preliminary conclusion overturned (negative-result value)

| Sample size | larynx→envelope-slope partial correlation |
|:--|:--|
| n=8 (Phase 1.5 preliminary) | 0.909 |
| **n=40 (this round's expansion)** | **0.113** ❌ |

**The n=8 0.909 was a small-sample false positive — formally retracted.** Deeper conclusion: larynx parameter identity is perfect (corr 1.000/gain 1.00), and the physical-layer Ra-slope authority of 12.3dB also holds, but in the **high-dimensional random scan the 300–2000Hz envelope slope is drowned by the nonlinear interaction of F2 position (tension), f0, and the main resonator** — a single-scalar observable + random-scan protocol is unusable for fine-tilt axes like larynx.

**Protocol correction (Axiom A5 amendment)**: random scan + partial correlation is valid only for "quasi-linear mapping axes" (tension→F2 position→envelope centroid); for "fine-shape axes" (larynx→Ra tilt) **controlled-condition sweeps must be used** (fix the other 5 dims to neutral values, scan the single axis over its full range) — under this protocol the physical-layer 12.3dB is verified; the end-to-end re-test is executed after Core 1 integration. Low-cost alternative: paired controlled comparison (sample pairs differing only in larynx, computed LSD).

## Status Against the P2 Checklist

| P2 item | Status |
|:--|:--|
| Pre-Flight 1 human-ear ABX | deferred to the end of Phase 2.0 by decision (single sign-off on the final post-enhancement timbre) |
| Pre-Flight 2 airflow investigation | ✅ complete (root cause = sampling mismatch, fixed; six-dim identity all pass) |
| Pre-Flight 3 slope expansion | ✅ complete (negative result: overturned n=8; protocol corrected to controlled sweeps) |
| Core 1 vocal-tract dynamics | design brief in §2, implemented after the dimension-mapping decision |
| Core 2 enhancement layer | not started (depends on Core 1) |
| Core 3 MOSNet restoration | mechanism ready, awaiting Core 2 |
| Mandatory methodological items | GradNorm-lite/envelope slope/tanh all already in code; zero-cost continuation |

## Core 1 Design Brief (implemented after decision)

**Decision item (the only one needing sign-off)**: the checklist requires the vocal tract to be controlled by `resonance` and `brightness`, but the current 6D has no independent brightness dimension (brightness is carried by tension→F2 position). Two options:
- **Approach A (recommended)**: no new dimension — `resonance_omega` continues to own the main-resonator frequency, and "brightness" is treated as an alias for tension→F2 position; the vocal-tract "dynamics" are implemented as an **attack-driven onset glide** (F1/F2 gliding from an onset target to the sustain target, duration=attack), keeping the six dims and A6 ownership unchanged. Effort ~0.5 day.
- **Approach B**: add a 7th dimension, brightness (a second degree of freedom for F2 gain/frequency), touching CONTROL_DIM changes and full-pipeline adaptation. Effort ~1–2 days.

**Time-varying implementation notes**: BiquadFilter is already a sample-wise differentiable loop; making coefficients time-varying only requires turning a1/a2/b0 into per-sample tensors (shape (B,T)), +~30% cost; the glide-target interpolation uses a differentiable smoothstep.

**Recommendation**: Approach A first (does not disturb the verified 2D pathway); evaluate Approach B only after the dynamic effect is verified.

## Artifacts

`preflight_p2.py` / `p2_preflight_results.json` (PF2 gradient-norm table + PF3 expansion data), `run_phase1.py` (rebuilt + airflow fix), `phase1_5b_run.log`, `checkpoints/dss_phase1_v4_{best,final}.pth` (best@3000, val mean **0.9987**), `analyze_p15b.log`.
