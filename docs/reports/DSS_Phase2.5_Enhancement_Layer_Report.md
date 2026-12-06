# DSS Phase 2.5 — Enhancement Layer Verification Report (Negative Result)

> **Date**: 2026-09-04 · basis `docs/legacy/DSS_Phase2.5_Enhancement_Layer_Plan.md`
> **Result**: ❌ **DSP post-filter hypothesis falsified** — every viable parameter configuration was worse than bypass (enhanced MOSNet 1.23 vs un-enhanced baseline **2.52**). The enhancement layer is **not adopted**; v6 stays passthrough (bypass). The target MOSNet>3.0 triggers the plan §4 decision point, requiring user re-authorization.

---

## 1. Execution Content

- **E1** ✅: `enhancement_layer.py` — 4 differentiable DSP blocks (de-harsh low shelf / aspiration-noise shaper / formant high shelf / soft-knee compressor) + peak protection + DC blocker, 7 params (satisfies the ≤11 constraint), scipy lfilter implementation.
- **E2** ✅: MOSNet-in-the-loop coordinate descent (MOSNet serves only as the evaluation outer loop; the non-black-box constraint maintained): 20-sample calibration set, Round 1 three-point grid + Round 2 refinement, ~40 evaluations total.
- **E3** ✅: final verification on 100 samples + discriminability proxy + observable-regression check.

## 2. Search Trajectory & Results

| Stage | MOSNet (calibration set) | Note |
|:--|:--|:--|
| default params | −1.91 | default is already harmful |
| R1 best | −1.26 | all candidates worse than the start point |
| R2 best | **1.15** | convergence direction = degenerating toward neutral (asp_gain→0, shelf→0, tilt→−3dB@3kHz) |
| **un-enhanced baseline** | **2.52** (full 100 samples) | **every tested config < bypass** |
| final verification (best params, 100 samples) | 1.227 | peak 0.99 ✅ / clipping 0.0000 ✅ |

Observable regression (after enhancement with best params): airflow→RMS \|r\| fell to 0.022, tension-centroid partial correlation fell to 0.033 — the chain itself breaks the control observables. **Double falsification: it neither improves MOSNet nor preserves control observability.**

**Adoption decision**: the enhancement-layer params are fixed to **bypass (identity)**; `enhancement_params.json` and the search record are retained as evidence.

## 3. New Hard Constraint A9 (data-induced)

**A9 (post-filter unreachability)**: for "harmonic-buzz + dual-resonance" class synthesized timbres, the MOSNet score gap is determined by **the timbral distribution itself** (missing excitation micro-structure, formant dynamics, noise texture); no sample-wise static DSP post-filter (shelf/compression/additive breathiness) can bridge it — all 40+ tested configs were worse than bypass. This mutually corroborates the Phase 1.2 "timbral-distribution drift" judgment and upgrades it from a hypothesis to a controlled-experiment conclusion.

**Implication for theory**: the MOSNet-gap repair point is not at the end of the synthesis chain but **inside timbre generation** — i.e., it requires either (a) excitation modification with real acoustic texture (the "sampled/neural enhancer" in the Phase 2.5 original vision, or a richer source model), or (b) accepting the 2.52 score and, per the DSS philosophy "prove controllability first, then talk about audio quality", proceed to M3.

## 4. Decision Point (requires user authorization)

| Option | Content | Cost | Recommendation |
|:--|:--|:--|:--|
| (a) | **Accept MOSNet 2.52** (already >1.5 threshold), enter M3 per the DSS philosophy; audio-quality improvement deferred to the production real-engine stage | none | **recommended** |
| (b) | authorize a **sampled/neural enhancer** (black-box, breaks the non-black-box constraint; only realistic with GPU) | violates constraint + resources | requires explicit re-authorization |
| (c) | hybrid: continue the DSP direction (richer source model, e.g., noise-modulated excitation, formant micro-jitter) — medium uncertain benefit | 1–2 days/round | can be a small parallel experiment in M3 |

## 5. Artifacts

`enhancement_layer.py` (incl. peak protection), `tune_enhancement.py`, `tune_e.log` (full search log), `phase2_5_search_results.json` (40+ config evaluation data), `enhancement_params.json` (best-found, not adopted), final-verification data (100-sample MOSNet/peak/clipping/observable regression).