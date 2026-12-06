# DSS GADJ Phase 2a — KAN Inverse-Conditioned Supervised Residual Decoder Report

**Component:** GeometryAdapter Phase 2a (adoption-review-hardened protocol, 2026-09-18) — calibrability test: does the KAN 19-node inversion error contain a supervised, generalizable systematic bias?
**Evidence:** `DSS_project/gadj_p2_out.json` · script `verify_gadj_p2.py` (755/800 labels, per-utterance 597/158 split; fitted on train only; strictly paired vs the r=0 incumbent on identical val frames; independent fd resolvent adjudicates) · PROXY L1 / G1 only.
**Verdict (pre-registered rules):** **WEAK-STRUCTURED → P2b eligible** (4/6 gates; best arm p2a-1).

## Results (val, independent fd resolvent)

| arm | MAE44 cm² | LSD dB | drift mean/p95/max | Gate A stat | Gate B −0.10 dB | Gate C physical |
|:--|:--|:--|:--|:--|:--|:--|
| r0 (incumbent, zero residual) | 1.343 | 2.254 | 0% | — | — | — |
| p2a-0 (global bias, unbounded) | **1.133** | **1.890** | **14.65 / 15.90 / 16.17 %** | ✅ (ΔLSD **−0.364**, CI [−0.453,−0.274], 75% utt, worst +0.09) | ✅ | ❌ (F2 390→438 Hz; drift ≫ trust region) |
| p2a-1 (linear residual, tanh-bounded r_max=2%) | 1.323 | 2.187 | 1.92 / 2.01 / 2.02 % | ✅ (ΔLSD **−0.067**, CI [−0.085,−0.049], 75% utt, worst +0.04) | ❌ | ✅ (formants/vol/refl/osc/positivity all hold) |

## Findings

1. **Calibrability answered YES:** the KAN inversion error carries a large, consistent, predictable global bias — a ~15% systematic area under-estimate in the a19_inv→a44 chain (75% of held-out utterances improve under both arms; CIs well below 0). It is NOT irreducible noise at the empirical oracle ceiling.
2. **The unbounded correction is physically unsafe — and the veto caught it:** repairing the full 15% level bias (p2a-0) buys −0.364 dB but shifts F2 by +48 Hz and blows the geometry trust region 7×. Exactly the "engineering gain masking physical side-effects" case the three-layer gate exists for.
3. **The safe, trust-region-bounded fraction of the bias is worth −0.067 dB** (p2a-1): statistically reliable, physically clean, but below the −0.10 engineering threshold. The gain structure says most of the calibrable error is a global magnitude shift that formant preservation will not let us spend in one step.
4. **Per the pre-registered verdict rules:** p2a-1 = WEAK-STRUCTURED → **P2b eligible ONLY under the hardened dual-trust-region protocol with independent-FD veto, ≤ 4 h hard budget, failure closes the GeometryAdapter topic permanently.** Note P2b's realistic target: the −0.10 threshold lies between the bounded (−0.067) and unbounded (−0.364) results — the question is whether a formant-preserving geometry trust region (e.g., shape-preserving level correction: volume-matched bias, ε_geo calibrated from the observed bias structure rather than the conservative 2%) can safely harvest part of the level gain.

## Disposition

- Mainline unchanged; p2a-1 is recorded as a candidate calibration (any production adoption still requires the A3/A4/B1/C1 evidence-chain re-run).
- P2a executed within its 1–2 h budget (22 s compute). P2b is a one-shot, time-boxed, pre-registered experiment; per the review's hard rule, **P2a-FAIL would have closed the topic with no P2b — that branch was not taken**.
- B1 remains the mainline; nothing here gates it.
