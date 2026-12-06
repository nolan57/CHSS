# DSS Phase 2.5 — Enhancement Layer Plan (target MOSNet > 3.0)

> **Date**: 2026-09-04 · precondition: Phase 2.0 Core 2 closed (MOSNet 2.52, six-dim identity ≥0.99, ABX larynx distinguishable)
> **Principle**: the non-"black-box" constraint is maintained — the enhancement layer is a differentiable DSP block; **MOSNet serves only as an evaluation criterion** (outer loop of the parameter search), not a gradient-backpropagation target, preserving the deterministic-debugging advantage (the Module C lesson carries forward).

---

## 1. Gap Analysis (where does the 0.5 gap between 2.52 → 3.0 come from?)

MOSNet (trained on natural speech) penalty points against the current v6 output (ordered by Phase 1.2–2.0 evidence):

| Penalty source | Evidence | Enhancement-layer countermeasure |
|:--|:--|:--|
| pure-harmonic buzz, no breathiness component | LF source has no aspiration; noise mixing only softly governed by attack/airflow | **aspiration-noise shaper** (envelope-following bandpass noise, 3 params) |
| formant structure too narrow / too regular | single F1/F2 dual resonator, no high-frequency shelf | **formant shelf EQ** (high-shelf gain/corner, 2 params) |
| waveform dynamics too hard (tanh) | limiter produces soft-clipping spectral components | **soft-knee compressor** (threshold/ratio, 2 params) + output DC blocker |
| no pitch micro-variation | strictly periodic phase accumulator | **micro-jitter/shimmer** (low-frequency noise modulation slaved to larynx, 2 params, optional) |

Total params ≤ 11, all differentiable (retrieval-search doesn't require differentiability, but keeping it differentiable enables future end-to-end).

## 2. Enhancement-Layer Architecture (in series after the v6 output)

```
v6 out (tanh+loudness norm)
  → [B1] De-harsh tilt: 1st-order low-frequency shelf (tilt_dB ∈ [-3,0], corner ∈ [1k,3k])
  → [B2] Aspiration shaper: + g_n · BP(noise, 1–4kHz), g_n ∈ [0,0.15],
          envelope-following (multiplied by the syllable envelope) to avoid tail noise
  → [B3] Formant shelf: high-frequency shelf (shelf_dB ∈ [0,4], corner ∈ [2.5k,4k])
  → [B4] Soft-knee compressor: (th ∈ [0.3,0.7], ratio ∈ [1.5,4])
  → DC blocker
```

## 3. Search Protocol (MOSNet-in-the-loop, evaluation outer loop)

1. Fix a 20-sample calibration subset (covering the six-dim random space + larynx/airflow extremes).
2. Coordinate descent: per parameter a 5-point grid within its interval → the one maximizing the MOSNet mean wins; 2 rounds.
   - a single MOSNet evaluation (20 samples) ≈ 40s; full search ≈ 11 params × 5 points × 2 rounds × 40s ≈ 1.5h.
3. Final verification: 100-sample full evaluation + six-dim identity retest (the enhancement layer must not change the parameter layer) + perceptual-observation-table retest (envelope observables need re-calibration after B1/B3).

## 4. Acceptance (dual-track, Module D continuation)

| Track | Metric | Target |
|:--|:--|:--|
| Perceptual | MOSNet (100 samples) | **> 3.0** |
| Control | six-dim identity corr/gain | corr ≥ 0.99 (the parameter layer is unaffected by the enhancement layer, should hold naturally) |
| Guardrail | peak/clipping/artifacts | peak <1.0; energy gate 100% clean |

**Honest statement**: 2.52→3.0 is a research-grade target. If MOSNet settles at 2.7–2.9 after the coordinate search, record the "pure-DSP post-filter ceiling" and move to the **sampled/neural-enhancer decision point** (violates the non-black-box constraint; requires user re-authorization).

## 5. Execution Checklist

- [ ] E1: enhancement-layer module implementation (`enhancement_layer.py`, ~0.5 day)
- [ ] E2: search-protocol script (`tune_enhancement.py`, ~0.5 day)
- [ ] E3: search execution + final verification (~2h machine time)
- [ ] E4: report + parameter freeze (`enhancement_params.json`)

## 6. Risks

| Risk | Mitigation |
|:--|:--|
| MOSNet settles <3.0 (DSP ceiling) | record the negative result → neural-enhancer decision point (needs authorization) |
| search overfits the 20-sample subset | final verification uses the full 100 + larynx/airflow extreme samples |
| noise shaping introduces artifacts | g_n cap 0.15 + envelope following |

## 7. Artifact Plan

`enhancement_layer.py`, `tune_enhancement.py`, `enhancement_params.json`, `phase2_5_search_log.csv`, `reports/DSS_Phase2.5_Enhancement_Layer_Report.md`.