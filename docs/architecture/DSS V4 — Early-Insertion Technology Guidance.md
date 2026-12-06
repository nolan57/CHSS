Based on the final third-party review, the document has been hardened to address the 5 critical adjustments: correcting the "adjoint/second-order" terminology, repositioning T1-1 as a controlled experiment rather than a default mainline task, adding the Baseline Preservation gate, aligning the Reproducibility clause with the V4.1 stochastic contract, and quantifying the LSD improvement target.

Here is the final, frozen execution guidance document.

---

# DSS V4 — Early-Insertion Technology Guidance (Final)

**Document purpose:** Identify which advanced technologies from the L2-KAN / L3-Physics technical roadmap are ready for immediate insertion into the current V4.2 mainline as **controlled experiments**, which should run as parallel feasibility tests, and which remain in the research reserve — based on the actual bottleneck state.

**Core principle:** Do NOT create a new "Advanced Technology Phase." Insert enhancement hooks alongside existing execution nodes. Do not alter the main architecture, add new core modules, or break existing Gates. **Production mainline qualification is determined by Gate passage, not by task creation.**

---

## Current Bottleneck Diagnosis

```text
audio → KAN (V4.2-A2 ✅) → 19-node CSA → GeometryAdapter → 44-seg tract → waveguide → audio
                                    ↑
                         ★ CURRENT BOTTLENECK
                   geometry-space accuracy ≠ acoustic-space accuracy
                   (MAE-CSA 1.235 cm² ≤ oracle, but solver LSD 2.580 dB)
```

KAN fits 19-node CSA well, but the acoustic path still carries measurable error. The 19→44 GeometryAdapter + acoustic mapping is the true bottleneck. If the 19→44 Adapter contains systematic errors, downstream acoustic gradients might force the KAN to "compensate" for the adapter, leading to acoustically equivalent but physiologically implausible geometries. Therefore, acoustic fine-tuning must be introduced as a strictly gated experiment.

---

## Tier 1 — Insert as Controlled Experiments NOW (3 items)

### T1-1: Differentiable Acoustic Fine-Tuning → New Task V4.2-A3b (Controlled Experiment)

**Insertion point:** After V4.2-A3 (✅ COMPLETE), running as a controlled experimental branch before qualifying for V4.2-C2.

**What it does:** Use L3 acoustic loss to perform **gradient-based acoustic correction** on L2 KAN inversion weights, closing the geometry→acoustics loop.

_Implementation note: Uses end-to-end autograd through the existing FD-gradient-checked differentiable waveguide; an explicit adjoint-state solver is not required at this stage._

```text
L_acoustic + λ_geo·L_geometry + λ_phys·L_physics + λ_causal·L_causal
       ↓ gradient via autograd
   KAN weights
```

**Execution Flow:**

```text
V4.2-A3 (Baseline)
   ↓
V4.2-A3b-EXP (Controlled acoustic fine-tuning experiment)
   ↓
Strict Gate Evaluation
   ↓
If PASS → Qualify for C2 / Production Mainline
```

**Quantitative Gate Requirements (must ALL pass vs V4.2-A2/A3 Baseline):**

- **Geometry MAE-CSA**: Does NOT worsen (≤ 1.238 cm²).
- **LSD**: Statistically significant reduction (ΔLSD ≤ -0.15 dB, exceeding measurement noise floor).
- **Formant Error (F1/F2/F3)**: Does not worsen.
- **Jacobian / Monotonicity**: Does not degrade.
- **Forbidden Leakage**: Does not increase.
- **Physiological Evidence Class**: Unchanged (L1 PROXY; G1 only).

**Critical constraint:** Must NOT allow KAN to learn acoustically-equivalent but physiologically-implausible geometry to minimize LSD. Solver consistency ≠ physiological truth.

**Owner:** Algorithm engineer. **Priority:** P0 (Experiment).

---

### T1-2: Fractional Delay — Small Experimental Branch

**Insertion point:** Parallel to V4.0-D1/D2, as an experimental arm off the verified V4.0-A1 waveguide.

**What it does:** Replace integer-sample delays at scattering junctions with Lagrange interpolation (first) or Thiran all-pass (second), enabling sub-sample tract-length control.

**Experiment design (A/B comparison, not full rewrite):**

```text
integer delay (baseline)
     │
     └── fractional delay (experiment)
              ↓
       controlled comparison on:
       ΔF1, ΔF2, ΔF3, group delay, LSD, Jacobian, RTF
```

**Gate requirements:**

- Formant frequency resolution improves measurably.
- Continuous tract-length sweep shows no stepping artifacts.
- All V4.0-01..03 gates still PASS.

**Implementation order:** Lagrange first → Thiran second. Do NOT implement both simultaneously.

**Owner:** DSP engineer. **Priority:** P0 (Experiment).

---

### T1-3: Kernel Fusion / Vectorization / Mixed Precision — Engineering Track

**Insertion point:** Parallel to V4.0-D3 and V4.1-C5.

**Execution sequence:**

```text
Performance baseline (V4.0-D3) → Profiler → Vectorization → Kernel fusion → Mixed precision → Benchmark
```

**Mixed precision priority order (by risk):**

1. Flow-M6 → FP16/BF16 candidate
2. KAN → FP16 candidate
3. Waveguide state → FP16 (most sensitive to recursive accumulation)

**RTF targets (three-tier):**

|Tier|Target|Scope|
|---|---|---|
|Hard limit|RTF ≤ 1.0|System must not exceed real-time|
|Acceptance|RTF < 0.05|Phase acceptance (V4.1-05)|
|Stretch|RTF < 0.02|Best-case engineering target|

**Owner:** System architect + DSP engineer. **Priority:** P0.

---

## Tier 2 — Small Experiments, No Architecture Change (2 items)

### T2-1: INT8 KAN Benchmark

Run FP32 vs FP16 vs INT8 KAN inference. Measure CSA error, LSD, F1/F2/F3, Jacobian. If INT8 is nearly lossless → include in V4.2-D4. If geometry perturbation is measurable → defer. **Priority:** P2.

### T2-2: SDF Feasibility Experiment

Answer ONE question: Under a fixed acoustic target, does SDF provide stable geometry solutions that the current B-spline (~70 DOF) cannot represent? Do NOT rewrite KAN I/O structure. If NO → defer indefinitely. If YES → enter V4.3 research track. **Priority:** P2.

---

## Tier 3 — Research Reserve (Do NOT Insert Now)

|Technology|Disposition|Entry Condition|
|---|---|---|
|**SSM reformulation**|V4.3 research branch|Benchmark proves RTF benefit over vectorized waveguide AND physics equivalence PASS|
|**Burgers / nonlinear propagation**|V4.3 research track|High-SPL evidence shows linear waveguide is the dominant perceptual error source|
|**Hamiltonian / Symplectic NN**|V5+ theoretical research|Well-defined conservative/dissipative state formulation exists for the target problem|

---

## Integration Map

```text
                    CURRENT DSS V4 MAINLINE
                         │
             ┌───────────┴───────────┐
             │                       │
         L3 Waveguide              L2 KAN
             │                       │
       A1..A6 ✅ DONE           A1..A4 ✅ DONE
             │                       │
             └──────────┬────────────┘
                        │
                        ▼
                ★ CURRENT BOTTLENECK
                  19 → 44 Adapter
                  Acoustic mismatch
                        │
              ┌─────────┴─────────┐
              │                   │
              ▼                   ▼
       ★ T1-1: A3b-EXP       ★ T1-2: Fractional
       Differentiable         Delay experiment
       Acoustic FT            (parallel arm)
       (Controlled Exp)       
              │                   │
              └─────────┬─────────┘
                        ▼
                 Strict Gates
                        │
                (PASS? → Mainline)
                        ▼
                 V4.2-C2 Joint FT
                        │
                        ▼
              ★ T1-3: Runtime Opt Track
              ┌─────────┼─────────┐
          Vectorize   Fusion    Mixed FP
              └─────────┼─────────┘
                        ▼
                    RTF Gates
```

---

## Adoption Contract — Unified Gate for ALL Inserted Technologies

Every technology entering the production path must pass ALL of the following:

|Gate Category|Metrics & Requirements|
|---|---|
|**Baseline Preservation / Regression**|**Must prove incremental improvement, not destructive reconstruction.**Δ metrics (CSA MAE, LSD, F1-F3, Jacobian, leakage) must not worsen vs baseline; physiological evidence class must not downgrade.|
|**Physics**|ΔLSD, formant error, group delay, damping accuracy, numerical stability.|
|**Causality**|∂output/∂control monotonicity, Jacobian condition number, cross-axis leakage < 5¢.|
|**Physiology**|Evidence class preserved (REAL/PROXY/SYNTHETIC); G1 ≠ G2 distinction maintained.|
|**Perception**|MOS, A/B preference, 95% CI lower bound > 0.|
|**Performance**|RTF ≤ 1.0 (hard), < 0.05 (acceptance), < 0.02 (stretch); memory footprint.|
|**Reproducibility**|**Same seed → reproducible within numerical tolerance; different seeds → bounded variance under the V4.1 stochastic causality contract.**|

**Pipeline:** Research hypothesis → Prototype → Controlled ablation → Gate validation → Production adoption.

---

## Summary: What Changes in the Execution Checklist

|Action|Task ID|Status|
|---|---|---|
|**NEW**|V4.2-A3b-EXP (Differentiable Acoustic Fine-Tuning)|Insert after A3 as **P0 Controlled Experiment**. Qualifies for C2 only if Gates pass.|
|**NEW**|Fractional Delay experimental arm|Parallel to V4.0-D1/D2. P0 experimental.|
|**EXPAND**|V4.0-D3 (Performance benchmark)|Add profiler → vectorization → fusion → mixed-precision pipeline. P0.|
|**NEW**|INT8 KAN benchmark|Alongside V4.2-D4. P2.|
|**NEW**|SDF feasibility experiment|Independent research. P2.|
|**DEFER**|SSM, Burgers, Hamiltonian/Symplectic|Research reserve. Not in V4.2.|

**No existing task IDs, dependencies, or Gates are modified. No new core modules are added. The mainline architecture remains unchanged.**