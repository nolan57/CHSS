# DSS KAN-INV-IMP P1 — Target/Output Calibration Report (F2 averaging domain + F1 clamp)

**Evidence:** `kan_p1_out.json` · script `verify_kan_p1.py` (65 s; exact production protocol — baseline reproduces MAE19 1.235 / LSD 2.580 to the digit; post-hoc combination change, no retraining)
**Verdict:** **PASS 3/3 arms** — best `lncorr` on MAE19, best `arith_u` on LSD.

## Results (A2 production val split, 960 frames; independent fd resolvent)

| arm | MAE19 cm² | ΔMAE19 | MAE44 cm² | LSD dB | ΔLSD | bias | gates |
|:--|:--|:--|:--|:--|:--|:--|:--|
| base (production) | 1.235 | — | 1.188 | 2.580 | — | −15.3% | — |
| arith (A-space mean) | 1.105 | −10.5% | 1.079 | 2.330 | −0.250 | −11.2% | ✅ all |
| **lncorr** (log-mean + ln10/2·σ²) | **1.066** | **−13.7%** | **1.046** | 2.294 | −0.286 | −9.4% | ✅ all |
| **arith_u** (arith + unified train clamp [−6,−0.9]) | 1.111 | −10.0% | 1.081 | **2.037** | **−0.543** | −12.1% | ✅ all |

All Holm-corrected p ≈ 0 (1000 paired frame-bootstrap; seed-count deviation documented in JSON — post-hoc combination has no training seeds). F1 audit (m² units, correcting P0's void cm² test): **3.60%** of val entries have true log10A < −4 — the eval clamp WAS flattening deep constrictions, which is why the unified clamp buys an extra −0.29 dB LSD on top of arith.

## Findings

1. **The "empirical oracle ceiling" was a combination-chain artifact**: lncorr reaches MAE19 1.066, well below the 1-NN oracle (1.238) — the 19-node inversion information limit was never the binder; the geometric-mean pull + eval clamp were. This retroactively sharpens GADJ/A3b-era attributions (they were measured through the biased chain).
2. **P1 delivers more than the entire adapter-side track**: best LSD −0.543 dB vs GADJ P2a's bounded −0.067 / vetoed-unbounded −0.364. Per the registered P2b ordering clause, the adapter residual's expected yield shrinks further — P2b now trends toward closure-by-redundancy at its decision point.
3. The two fixes are COMPLEMENTARY (F2 = global-magnitude pull; F1 = constriction preservation) but were registered as separate arms; the **combined candidate (lncorr + unified clamp) is the natural adoption candidate** — to be A/B'd as the single adoption check, not swept.

## Disposition

- Candidate calibration recorded; **production adoption** = swap `EnsembledKANResp.area` to the chosen combination + combined-arm confirmation A/B + re-run the affected evidence chain (A3/A4 use the ensemble; the B1 geo labels' `area19_cm2_inv` metadata would warrant regeneration under the fixed chain — decision at adoption time, labels' ref-side fields unaffected).
- Evidence class PROXY L1 / G1 only. Non-blocking vs C2 (which proceeds on GPU).
