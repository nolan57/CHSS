# DSS KAN-INV-IMP P0 — Error Decomposition & Pipeline Audit Report

**Component:** KAN-INV-IMP Phase 0 (docs/design/V4.2-KAN-19-Inversion-Improvement-Experiment-Plan.md v1.1, registered 2026-09-18 with Rev.2 erratum)
**Evidence:** `DSS_project/kan_p0_out.json` · script `verify_kan_p0.py` (4/4 PASS, 5.3 s; read-only diagnostics on the 755/800 labels + A2 ensemble re-scored on train frames)

## Headline results

| analysis | result |
|:--|:--|
| P0.1 node-wise | error is **79.8% concentrated in a single PCA mode** (top-3: 88%); conditioning correlations with input audio are negligible (energy r=0.022, centroid r=−0.097, band r≤0.1) — NOT a conditioning failure |
| P0.2 train/val gap | train 0.942 vs val 1.235 cm² (ratio 1.31) → **undertrained/protocol class** (not overfitting-dominated; both errors substantial) |
| R7 reversible split | global bias 41.3% + structured residual 46.9% correctable; **first-cut irreversible ~11.9% — no early exit, P1–P4 may proceed** |
| P0.3 audit | 8 items closed; 2 S1 findings (below) |

## The two S1 findings (P1 design inputs)

**F2 (CONFIRMED, the big one): the ensemble averaging DOMAIN is a major error source.** The production chain averages members in **log-area space** (= geometric mean in A; Jensen: E[log A] < log E[A]). Member log-spread σ=0.266 predicts a ~8–9% downward pull — observed. A/B on identical label frames:

| combination | MAE19 cm² | bias |
|:--|:--|:--|
| current chain (log-mean → eval clamp) | 1.605 | −22.5% |
| **arithmetic mean in A-space** | **1.111** | **−11.6%** |

The arithmetic-mean variant **beats the 1-NN oracle (1.238) on these frames** and halves the systematic bias — a near-zero-cost P1 fix candidate (change `EnsembledKANResp.area` averaging domain, or add the standard lognormal correction +σ²/2·ln10). Note: exact production-chain numbers must be re-measured under the unchanged eval protocol as the formal P1 experiment (this P0 A/B used a clamp-variant reproduction).

**F1 (pending unit-correct re-check): eval/train clamp mismatch.** `EnsembledKANResp.area` clamps log-area to [−4,−1] (m²) while member training clamps [−6,−0.9]; the initial binding-rate test was run in cm² units and is void — the corrected test (m²: lower clamp binds only where area < 1 cm², i.e. deep constrictions; upper clamp never binds in-range) is queued as the first P1 pre-step.

## Disposition

P0 closes with a clear P1 target list, in expected-yield order: ① ensemble averaging-domain fix (F2 — large, near-free); ② clamp unification audit (F1 — cheap correctness item); ③ P0.2's protocol finding (train-side 0.94 suggests training-side headroom, secondary); ④ per-node weighting (P1.2, likely minor given the single-mode structure). P1 gate unchanged: ΔMAE19 ≤ −5%, ΔMAE44 ≤ −3%, independent-FD LSD not worsened, Holm-corrected stats. Non-blocking vs C2 (which proceeds on GPU).
