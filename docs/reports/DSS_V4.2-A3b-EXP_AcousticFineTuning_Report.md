# DSS V4.2-A3b-EXP — Differentiable Acoustic Fine-Tuning (Controlled Experiment) Report

**Component:** V4.2-A3b-EXP (Early-Insertion Technology Guidance, adopted 2026-09-18; ISOLATED from the production mainline — task creation ≠ production adoption)
**Date:** 2026-09-18
**Verdict:** **FAIL — DISCARDED.** 13/18 gates PASS; the binding gate G2 (independent-solver ΔLSD ≤ −0.15 dB) failed on every ablation arm with statistically significant worsening. Per the adoption contract, **C2 proceeds on the A2/A3 baseline KAN weights**; the follow-on verify_kan_a3 re-run is NOT triggered (PASS-only).
**Evidence class:** PROXY, ladder L1, G1 only — G2 (physiological) not claimable; negative-result evidence retained.
**Evidence:** `DSS_project/verify_kan_a3b_out.json` · script `DSS_project/verify_kan_a3b.py` · arm checkpoints `tmp_a3b_{ac,ac_geo,ac_geo_causal}.pt` · reproduce `python -X utf8 verify_kan_a3b.py` (~2.9 h CPU; caches make re-runs eval-only)

---

## 1. Design (as adopted)

Fine-tune each of the 6 A2 ensemble members with `L_acoustic + λ_geo·L_geo + λ_causal·L_causal` backpropagated via autograd through the FD-gradient-checked differentiable waveguide (KAN → GeometryAdapter 19→44 → impulse response → rfft band envelope [200,3300] Hz → same-solver LSD vs reference render; solver colour cancels). Minimal ablation matrix: baseline (frozen A2) / `ac` / `ac_geo` / `ac_geo_causal`. Config: lr 2e-4, grad-clip 10, 300 steps, 2×8-frame windows/step, hinge floor 0.1 dB on the sqrt-LSD. Gate evaluation is always through the INDEPENDENT fd resolvent (A2-3.1 convention; baseline 2.580 dB, MAE 1.235, oracle 1.238 — all reproduced exactly by the 6-member cache, validating the eval path).

## 2. Ablation matrix (held-out val, independent solver)

| arm | MAE-CSA cm² | LSD dB | ΔLSD | F1/F2/F3 Hz err | RMSE-P | verdict |
|:--|--:|--:|--:|:--|--:|:--|
| baseline (A2 frozen) | 1.235 | 2.580 | — | 112/390/526 | 0.378 | production |
| ac | 1.250 | 3.272 | **+0.692** | 125/496/535 | 0.388 | FAIL |
| ac_geo (best) | 1.187 | 2.833 | **+0.253** | 120/440/456 | 0.379 | FAIL |
| ac_geo_causal | 1.220 | 2.868 | **+0.289** | 115/428/514 | 0.405 | FAIL |

Gates: G1 PASS on best arm (1.187 ≤ 1.238 — the CSA anchor even improved geometry accuracy) · G2 FAIL (2.833 > 2.430; paired bootstrap 95% CI [+0.211, +0.296] dB — significant worsening, win-rate 33.2%; oracle calibration broken) · G3 FAIL on F1/F2 (F3 passed) · G4 PASS (resp RMSEs, roughness, grad audit) · G5 PASS (resp-head weights bitwise unchanged; structural) · G6 PASS (labels enforced).

## 3. Findings

1. **The waveguide-domain acoustic loss does NOT transfer to the independent solver.** Training loss decreased in the waveguide domain for most members (e.g. 1.66→0.47 dB) while the fd-resolvent LSD worsened on every arm. The optimisation moves geometry along a solver-specific direction — exactly the failure mode the same-solver-training / independent-solver-evaluation design was built to catch (the guidance's anti-shortcut constraint: solver consistency ≠ physiological truth).
2. **Ablation attribution is clean:** the geo anchor halves the damage (ac +0.692 → ac_geo +0.253) and actually improved MAE-CSA (1.187 < 1.235), showing the acoustic gradient contains geometry-relevant signal MIXED with solver-specific signal; the causal term adds nothing over geo (+0.289 vs +0.253). No combination passes.
3. **The bottleneck diagnosis stands, but this lever is closed:** the 19→44 adapter / acoustic-mapping error is real (solver LSD 2.580 vs oracle 2.265+0.5 headroom is thin), yet closing it by fine-tuning the KAN against the waveguide is the wrong instrument. The honest remaining routes: improve the GeometryAdapter itself (not its input), or accept the A2/A3 baseline into C2 as-is (its LSD is within one calibrated window of the 1-NN oracle).
4. **Method artefacts fixed during bring-up** (documented for reproducibility): lr 1e-3 diverged (→ 2e-4 + clip 10); window sampling dimension bug; sqrt-LSD 1/√ gradient explosion on near-perfect frames (→ 0.1 dB hinge).

## 4. Disposition

- **Mainline unchanged:** A2/A3 baseline weights remain the C2 input; no checkpoint, gate, or task ID modified.
- **The branch is CLOSED against revival attempts** (2026-09-18 review): the failure is structural — an objective/solver-consistency problem, not a hyperparameter deficiency. Re-running with more steps, different lr, or different λ_geo/λ_causal in the hope of passing G2 is explicitly out of scope; the ac_geo→ac_geo_causal regression (+0.253 → +0.289) provides no evidence that added regularisation can rescue it.
- **The 19→44 diagnosis STANDS — and is now better localised.** This experiment proved "acoustic fine-tuning of KAN weights" is the wrong *lever*, NOT that the adapter problem is solved or absent. Read together with FD-EXP (which proves the waveguide has its own real, quantised discretisation limitation), the cross-experiment synthesis is: **do not let the learner compensate renderer/adapter errors — fix the geometry mapping itself first, then decide whether the renderer needs fractional delay.** Notably, ac_geo *improved* MAE-CSA to 1.187 while worsening acoustic LSD — the KAN retains geometry-learning capacity; it is the objective that misdirects it.
- **Registered follow-up (queued, NOT auto-started; ranked by the 2026-09-18 review):** ① **GeometryAdapter-side investigation FIRST** — freeze the A2 KAN; inspect the 19→44 mapping (interpolation scheme, area conservation, spatial smoothing, endpoint behaviour, resonance sensitivity, 44-node correspondence); run a 19→44 reconstruction test and geometry-only acoustic sensitivity study; attempt adapter-side correction; validate through the independent solver. ② **dual-solver (waveguide + fd) consistency loss SECOND**, only if a mismatch remains after ① — as a NEW controlled experiment under the same Adoption Contract, never a modification of this one.
