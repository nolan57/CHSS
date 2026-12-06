# DR — Production Renderer Aspiration Adoption (darkening fix)

**Date:** 2026-10-04 · **Status:** ADOPTED (production default change, machine-validated; perceptual acceptance = C3_new re-run pending) · **Order:** principal ("实施生产级渲染器暗化修正") · **Commits:** kl_renderer param + this DR + `rq_g1c_c3new_prod_rerender.py`

---

## 1. Decision

The production aspiration level of the KLRenderer LF source is changed:

```text
noise_bias (production default):  -6.0  →  -1.0
```

- Implemented as a named renderer parameter (`DEFAULT_PARAMS["noise_bias"]`), read by the static-F0 branch of `KLRenderer.render` (previously a hardcoded `-6.0` literal).
- Value = the **RRC-1 calibrated optimum** β\* = −1.0 (objective 15.9; candidate interval [−1.5, −1.0]; `rq_rrc1_beta_out.json`).
- **No tuning against the perceptual test**: the value is the pre-calibrated RRC-1 optimum, adopted as-is. The β-for-C3 prohibition stands (no further β adjustment may be justified by C3 results).

## 2. Why this is the production fix (evidence chain)

1. **Defect quantified**: RQD v0 — render too dark (HF 3–8k −17.6/−11.8 dB vs real; centroid −495/−213 Hz); HF deficit worsens with F0 (−11.8 @120 → −20.7 @410 dB).
2. **Locus attributed**: HF R0–R3 gate — darkness originates in **source spectrum + tube transfer** (R0→R1 +5..+16 dB); lip radiation is a flat 0.05 gain (excluded); normalization excluded.
3. **Lever selected**: RRC v0 6-arm sweep — **aspiration is the only single lever closing the HF gap** (−31 → +8 dB); source tilt wrong direction; tube loss ineffective; combos overshoot.
4. **Level calibrated**: RRC-1 — β\* = −1.0 (single-lever objective minimum).
5. **Perceptual failure mechanism confirmed**: C3_new 0.5 FAIL corroboration — wrong stimuli darker (HF −17.35 vs −12.07 dB), 2× F2 deviation, e–o render F2 separation compressed to 44% of real.

## 3. Supersession (explicit, not silent)

The RRC-1 freeze ("β\* = −1.0 DIAGNOSTICALLY VALID, NOT a production parameter") is **superseded by this DR**: that freeze governed shipping β to pass the which-real task (now REALISM_TASK). Production adoption is instead validated by:

```text
Machine (pre-listen):  RQD re-measure on re-rendered stimuli (HF/centroid/env L1)
                       + e–o F2 separation recovery
                       + identity sha16 unchanged (AcousticState, geometry untouched)
                       + no frozen-contract edits (formants_meas / P1 / PCA-R untouched)
Perceptual (listen):   C3_new re-run (_p1 package) vs bar 0.8
```

Case B (spectral repair ≠ perceptual closure on which-real) is **not contradicted**: which-real is demoted (REALISM_TASK); the production acceptance is C3_new articulation. The Case B lesson is retained as the reason perceptual re-validation is mandatory before "CONFIRMED".

## 4. Known remaining anomalies (registered, honest)

- **Centroid residual ≈ −292 Hz** and **env L1 ≈ 11.6 dB** remain at β\* = −1.0 (RRC-1 regression) — aspiration-only fix; the **centroid lever stays forbidden** (RRC v0: wrong direction).
- `lf_flow_f0t` (glide branch) has **no noise_bias parameter** — glide-path aspiration consistency is a registered follow-up (C3_new stimuli use the static branch).
- Historical gates that pass `noise_bias=-6.0` explicitly (pcf-series physics gates) are untouched — their evidence chains pin −6.0 by design.

## 5. Validation results (machine, this DR)

See `rq_g1c_c3new_prod_rerender_out.json` (filled by `rq_g1c_c3new_prod_rerender.py`): before/after RQD table on the 10 C3_new stimulus pairs, e–o F2 gap recovery, identity sha16 table. Perceptual acceptance: C3_new `_p1` listen → `rq_g1c_c3new_score_p1_out.json`.

**Pre-registered acceptance:**
- C3_new_p1 **≥ 0.8** → production adoption **CONFIRMED**; C1–C8 articulation suite unlocks.
- **< 0.5** (worse than run 1) → **REVERT** default to −6.0 pending redesign.
- 0.5 – < 0.8 → adoption **INSUFFICIENT**; keep default, register residual gap, renderer redesign decision to principal (single listener, directional).

## 6. Boundaries

- Identity contracts untouched: `acoustic_state.py` / geo-lib `formants_meas` / P1 geometry / PCA-R object model — aspiration is realization-only (AcousticState sha16 asserted unchanged).
- C++ parity: aspiration is a source-side realization parameter; at C++ renderer migration (checklist §45/§46) the same mix must carry over. D-RTF bars unaffected (16k instrument chain; noise-gen cost negligible).
- SING-2 remains WAIT; bar 0.8 unmoved; no historical re-grades.
