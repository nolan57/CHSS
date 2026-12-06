# KAN 19-Node Inversion — External Evidence Registry

**Date:** 2026-10-09
**Status:** E1 SWITCH APPLIED (2026-10-10) — E1 result consumed under the frozen E1-gated rules → **rule 3 + rule 4 → KAN optimization track CLOSED**; R3 remains not launched (was: FROZEN — R3 validation deferred pending E1 E2E result)
**Parent:** `docs/external_evidence/DSS_External_Evidence_Strategy_2026-10-09.md` §5
**Decision:** Defer R3 validation; accept P1 baseline (LSD 2.037 dB, MAE19 1.111 cm²) as current ceiling; E1 E2E result is the re-entry switch — **switch pulled 2026-10-10, did not re-enter (see §4.1)**

---

## 1. Problem Definition

**What DSS actually fails at:**

The KAN ensemble (6 members) predicts 19-node CSA from audio features. The raw MAE is acceptable (1.111 cm² after P1 fix), but the acoustic path carries measurable error (LSD 2.037 dB after P1 fix, down from 2.580 dB baseline).

**Error structure (from P0):**
- 79.8% concentrated in a single PCA mode
- Global bias: ~15% systematic under-estimation (confirmed)
- Train/val gap: 0.942 vs 1.235 cm² (ratio 1.31) → undertrained/protocol class
- Irreversible information loss: ~11.9% (no early exit)

**Key finding from P0/P1:** The main error was ensemble averaging domain (geometric mean in log-area space) and eval/train clamp mismatch, not KAN capacity. P1 delivered LSD −0.543 dB (2.580 → 2.037 dB) with near-zero-cost fixes (arithmetic mean in A-space + unified clamp [−6, −0.9]).

**Remaining error after P1:** LSD 2.037 dB, MAE19 1.111 cm², bias −12.1%. The question is whether external methods can further reduce this.

---

## 2. External Precedents — Item-by-Item Verification

### 2.1 Südholt et al. 2023 (DAFx) — "Vocal Tract Area Estimation by Gradient Descent"

**Source:** arXiv:2307.04702, accepted DAFx 2023
**Authors:** David Südholt, Mateo Cámara, Zhiyuan Xu, Joshua D. Reiss (Queen Mary University of London)

**Method:**
- White-box optimization: gradient descent through a differentiable waveguide model
- Propagates error gradients through the mapping of articulatory features to vocal tract area function
- Uses inverse filtering + optimization of frequency response
- Applied to Pink Trombone (interactive articulatory synthesizer)

**Key results:**
- Accurately recovers control functions for Pink Trombone-generated audio
- Outperforms evolutionary optimization algorithms and neural network baselines
- Subjective evaluation confirms superiority on human vocalizations

**Open-source code:** **VERIFIED AVAILABLE (2026-10-10)** — paper §source note: "The source code is available online: https://github.com/dsuedholt/vocal-tract-grad" (live as `github.com/davidmarttila/vocal-tract-grad`, 39★, created 2023-04-05; `resynth.py` entry point, Pink Trombone synthesis rewritten in PyTorch: `physical_tract.py` / `glottis.py`, analytic tract transfer function `tract_proxy.py` for the gradient-descent loss)

**Comparison to DSS:**

| Dimension | DSS | Südholt et al. | Gap |
|:--|:--|:--|:--|
| **Approach** | Feedforward prediction (KAN: audio → 19-node CSA) | Iterative optimization (gradient descent through waveguide) | Fundamentally different: prediction vs optimization |
| **Parameterization** | 19-node B-spline → 44-seg KL waveguide | Pink Trombone articulatory parameters | Different parameterization |
| **Task** | Predict area from audio features | Optimize area to match target audio | Different: prediction vs copy-synthesis |
| **Training** | Supervised learning on labeled corpus | No training; optimization at inference time | Different paradigm |
| **Output** | Single prediction per frame | Iteratively refined estimate | Different |

**Classification: R3 — Minimal controlled validation**

**Rationale:** The gradient-descent-through-waveguide approach is conceptually relevant (it shows that differentiable waveguide models can be used for area estimation), but the method is fundamentally different from DSS's feedforward KAN prediction. The value is not in directly reusing their method, but in understanding whether iterative refinement of KAN predictions could reduce the remaining error.

**Minimal validation:** Take DSS's KAN predictions as initial estimates, then apply gradient descent through DSS's own waveguide to refine them. Measure whether LSD improves beyond 2.037 dB.

**Decision threshold:** If gradient-descent refinement reduces LSD by ≥ 0.1 dB, consider adding a post-processing refinement step. Otherwise, the feedforward KAN approach is sufficient.

---

### 2.2 Cámara et al. 2026 (DAFx) — "Differentiable Articulatory Copy-Synthesis of Biphonic Singing"

**Source:** arXiv:2606.04943, accepted DAFx 2026
**Authors:** Mateo Cámara, María Pilar Daza-Llin, Fernando Marcos-Macías, José Luis Blanco

**Method:**
- Differentiable Kelly-Lochbaum waveguide
- Cubic B-spline tract parameterization
- Spatially varying learnable damping
- Optimized end-to-end by gradient descent from audio
- Augmented with sublingual second source for biphonic singing

**Key results:**
- Reduces log-spectral distance by 30–38% relative to articulatory baseline
- Largest gains in overtone region (1–3 kHz)
- Outperforms DDSP harmonic-plus-noise baseline
- Cepstral-envelope analysis shows more accurate formant recovery

**Open-source code:** **NOT FOUND (searched 2026-10-10)** — no repository or project page in arXiv HTML, GitHub, or web search (DAFx 2026 just convened, Sept 2026; paper CC BY-SA). Treat as unavailable until an official release appears.

**Comparison to DSS:**

| Dimension | DSS | Cámara et al. | Gap |
|:--|:--|:--|:--|
| **Approach** | Feedforward prediction (KAN) | End-to-end optimization (gradient descent) | Different paradigm |
| **Parameterization** | 19-node B-spline | Cubic B-spline | Similar concept, different implementation |
| **Waveguide** | 44-seg KL waveguide | KL waveguide (segment count not specified) | Similar architecture |
| **Task** | Predict area from audio features | Copy-synthesize target audio | Different: prediction vs copy-synthesis |
| **Domain** | Mandarin vowels | Tuvan biphonic singing | Different domain |
| **Damping** | Fixed (from physics) | Spatially varying learnable | DSS uses fixed damping |

**Classification: R3 — Minimal controlled validation**

**Rationale:** The cubic B-spline parameterization is directly relevant to DSS's 19-node B-spline. Their 30–38% LSD reduction is impressive but on a different task (copy-synthesis vs prediction). The key question is whether their B-spline implementation offers any advantage over DSS's current parameterization.

**Minimal validation:** Compare DSS's current 19-node B-spline with a cubic B-spline parameterization on DSS's validation set. Measure whether the cubic B-spline reduces LSD or MAE19.

**Decision threshold:** If cubic B-spline reduces LSD by ≥ 0.1 dB without worsening bias, consider adopting it. Otherwise, retain DSS's current parameterization.

---

### 2.3 Lu & Reiss 2026 (ICASSP) — "Learning Vocal-Tract Area and Radiation with a Physics-Informed Webster Model"

**Source:** arXiv:2602.13834, accepted ICASSP 2026
**Authors:** Minhui Lu, Joshua D. Reiss (Queen Mary University of London)

**Method:**
- Physics-informed neural network (PINN) for singing voice synthesis
- Time-domain Webster model
- Estimates vocal-tract area function AND open-end radiation coefficient
- Training enforces PDE and boundary consistency
- Lightweight DDSP path used only to stabilize learning
- Inference is purely physics-based

**Key results:**
- On sustained vowels (/a/, /i/, /u/), parameters rendered by independent FD Webster solver reproduce spectral envelopes competitively with compact DDSP baseline
- Stable under changes in discretization, moderate source variations, and ~10% pitch shifts
- In-graph waveform remains breathier than reference (motivating periodicity-aware objectives)

**Open-source code:** **VERIFIED AVAILABLE (2026-10-10)** — project page `https://minhuilu.github.io/webster-pinn-svs/` (Paper / Code / Audio Examples) → reproducibility repo `github.com/minhuilu/webster-pinn-svs` ("public reproducibility code for the ICASSP 2026 paper", sustained-vowel setting); paper footnote confirms code at the project page.

**Comparison to DSS:**

| Dimension | DSS | Lu & Reiss | Gap |
|:--|:--|:--|:--|
| **Approach** | Supervised learning on labeled corpus | Physics-informed training (PDE constraints) | Different training paradigm |
| **Model** | KAN (feedforward) | Webster PINN (physics-constrained) | Different model family |
| **Output** | 19-node CSA | Area function + radiation coefficient | Lu & Reiss also estimates radiation |
| **Validation** | Independent FDTD | Independent FD Webster solver | Similar validation approach |
| **Task** | Predict area from audio features | Estimate area from audio + F0 | Similar task |
| **Domain** | Mandarin vowels (proxy corpus) | Sustained vowels (/a/, /i/, /u/) | Similar domain |

**Classification: R3 — Minimal controlled validation**

**Rationale:** The physics-informed training approach is conceptually relevant — it shows that PDE constraints can improve area function estimation. DSS's KAN currently uses only supervised learning; adding physics constraints could potentially reduce the remaining error. However, the training paradigm is fundamentally different.

**Minimal validation:** Add a physics-based regularization term to DSS's KAN training loss (e.g., waveguide consistency loss). Measure whether it reduces LSD beyond 2.037 dB.

**Decision threshold:** If physics-informed training reduces LSD by ≥ 0.1 dB, consider adopting it. Otherwise, supervised learning is sufficient.

---

### 2.4 Classical Methods (Schroeder 1967, Mermelstein 1967, Wakita 1973/1979, Badin 1995, Sorokin 2000)

**Sources:**
- Schroeder 1967: Spatial-FT direct inversion
- Mermelstein 1967: Succeeded /i,a/, failed /u/ — symmetric components indistinguishable
- Wakita 1973/1979: LPC area recovery
- Badin et al. 1995: Midsagittal-to-area function conversion model with gradient descent regularization
- Sorokin et al. 2000: Variational regularization with constraints

**What they established:**
- Vocal tract area inversion from acoustics is a classic ill-posed inverse problem
- Non-uniqueness: many geometries share formants
- Success is vowel-dependent (/u/ harder than /a/, /i/)
- Constraints (morphological, spatial smoothing, temporal continuity, regularization) are essential
- Analysis-by-synthesis and parametric dimensionality reduction help

**DSS already incorporates these principles:**
- Normative closed-loop re-derivation (commit `103f2c1`)
- Constrained inversion (physiological bounds, smoothness, passivity)
- e-o F2 separation ratio 0.524 → 0.9827
- d_id identity metric (0.0017–0.0086)

**Classification: R5 — Terminate route**

**Rationale:** The principles established by these classical methods are already incorporated into DSS's architecture. There is no specific implementation to reuse — these are foundational knowledge, not ready-made solutions. The project's own external knowledge audit (`docs/reports/DSS_External_Knowledge_Audit_2026-10-06.md`) already anchored these as Bucket 1 (long-established externally — do not re-derive).

**Action:** No further work needed. These serve as citation armor for DSS's existing design decisions.

---

## 3. Summary Classification

| Precedent | Classification | Rationale | Next Action |
|:--|:--|:--|:--|
| **Südholt et al. 2023** | **R3** | Gradient-descent refinement of KAN predictions; different paradigm | Minimal validation: refine KAN predictions with gradient descent |
| **Cámara et al. 2026** | **R3** | Cubic B-spline parameterization; different task | Minimal validation: compare B-spline implementations |
| **Lu & Reiss 2026** | **R3** | Physics-informed training; different training paradigm | Minimal validation: add physics regularization to KAN loss |
| **Classical methods** | **R5** | Principles already incorporated; no implementation to reuse | No action; citation armor only |

---

## 4. Decision

**No R1 or R2 precedents found.** All three actionable precedents are R3 (minimal controlled validation). This means:

1. There is no ready-made solution that can be directly reused or transplanted
2. The remaining error (LSD 2.037 dB, MAE19 1.111 cm²) is not solved by any specific external implementation
3. The P1 fix (arithmetic mean + unified clamp) was the highest-yield, lowest-cost improvement
4. Further improvement requires either:
   - Minimal validation of one R3 candidate (gradient descent refinement, cubic B-spline, or physics-informed training)
   - Or accepting the current ceiling and moving to the next problem

**Recommendation:** Before launching any R3 validation, consider whether the remaining error (LSD 2.037 dB) is the actual bottleneck for the product. The What/How + E2E Guidance Plan suggests that E1 E2E Rendering Evaluation should determine whether local residuals propagate into product-level issues. If E1 shows the KAN inversion error does not propagate, the correct action is to stop optimizing KAN and move to the next problem.

**Decision (2026-10-09):** R3 validation DEFERRED. P1 baseline (LSD 2.037 dB, MAE19 1.111 cm²) accepted as current ceiling. E1 E2E result is the re-entry switch.

**E1-gated decision rules:**

| E1 Outcome | Decision |
|:--|:--|
| KAN error causes no measurable product-level degradation | **Close** the KAN optimization track; accept the current error ceiling |
| KAN error clearly causes product-level degradation, and the cause can be traced to the inversion stage | **Launch** a minimal R3 validation |
| Product-level degradation exists, but cannot be attributed to KAN | **Do not optimize** KAN yet; first locate the true bottleneck |
| E1 results are inconclusive or measurement validity is insufficient | **Fix** the end-to-end measurement; do not convert uncertainty into a new KAN experiment |

**Important distinction:** "No ready-made reusable external solution" does not mean "we must develop our own," and "internal metrics still show error" does not mean "we must continue optimizing." R3 validation is only necessary when the error affects DSS's established product goals.

### 4.1 E1 Switch Applied (2026-10-10) — frozen rules consumed against the actual E1 result

**E1 evidence:** `DSS_project/score_e2e01_out.json` (E2E-01, valid session: 25/25 complete, attested, sentinels 3/3, sheet sha `CE804EC902B73430`, listener 001 directional) — verdict **`E2E1_CASE_C`**; Q2 DSS-arm means (sentinels excluded) = known-residual 1.0 · mixed 1.0 · normal 1.0 (uniform floor); **Δ = mean(normal) − mean(residual) = 0.0**; Q1 natural preferred 100% in every category; cross-family bridge: JUI-01 CV-family units 4.0 vs utterance-chain renders 1.0. Reading per README decision log: the isolated /di/ residual does **not** differentiate product quality; the product bottleneck is the overall utterance-rendering naturalness of the current chain. Revised Guidance v2 (governing) re-reads E1 as *measurement-resolution-inadequate / floor-limited / locally inconclusive* (Principle 1: floor → negative conclusion; unable to differentiate → no issue found) — renderer frozen, route = E2 synthetic perturbation under the E2E track.

**Applying the four frozen E1-gated rules (§4 above, unchanged):**

| # | Rule | E1 outcome matches? | Consequence |
|:--|:--|:--|:--|
| 1 | No measurable product-level degradation → **Close** KAN track | ✗ — degradation exists (uniform floor 1.0) | not this branch |
| 2 | KAN-caused degradation traceable to inversion → **Launch** R3 | ✗ — the normal category (0 residual material) sits at the same floor as the residual category; Δ = 0 means the inversion-residual does not explain the degradation | **R3 NOT launched** |
| 3 | Degradation exists but not attributable to KAN → **Do not optimize KAN; locate true bottleneck** | ✓ — primary match; bottleneck located = overall utterance-chain naturalness (bridge contrast 4.0 vs 1.0), owned by the E2E track | **KAN optimization track CLOSED** |
| 4 | E1 inconclusive / measurement validity insufficient → **Fix measurement; do not convert uncertainty into a new KAN experiment** | ✓ — floor-limited / locally inconclusive per Revised Guidance v2 | reinforces rule 3; no KAN experiment may be opened from E1's uncertainty |

**Applied decision (2026-10-10):** rules 3 + 4 → **the KAN 19→44 inversion optimization track is CLOSED.** The registry's R3 candidates (gradient-descent refinement · cubic B-spline · physics-informed training) remain verified-but-unlaunched; reopening requires a *new* owner decision supported by evidence that product-level degradation is attributable to the inversion stage (none exists — Δ = 0). No gate, bar, threshold, or frozen contract changes; the P1 baseline (LSD 2.037 dB, MAE19 1.111 cm²) stands as the accepted error level. Code availability for the three R3 candidates was closed in the same pass (2/3 available, see §2.1/§2.3; §2.2 not found) so a future re-entry would not start from unverified provenance.

**What was consumed, not revised:** the E1-gated rules and their thresholds are the frozen 2026-10-09 decision; this section records their evaluation against the E1 result that the freeze designated as the switch. The switch was pulled; it did not re-enter.

---

## 5. Architectural Admission Check (G1–G4)

For each R3 candidate, verify against the architectural admission gates:

| Candidate | G1: Identity invariance | G2: Layered traceability | G3: Specification-comparison | G4: Gains ≠ violations | Pass? |
|:--|:--|:--|:--|:--|:--|
| **Gradient descent refinement** | ✅ Refines geometry, not identity | ✅ Improvement traceable to geometry layer | ✅ Measurable via LSD + MAE19 | ✅ Refinement cannot worsen identity (constrained) | **PASS** |
| **Cubic B-spline** | ✅ Changes geometry parameterization, not identity | ✅ Improvement traceable to geometry layer | ✅ Measurable via LSD + MAE19 | ✅ Parameterization change cannot worsen identity | **PASS** |
| **Physics-informed training** | ✅ Changes training loss, not identity definition | ✅ Improvement traceable to training layer | ✅ Measurable via LSD + MAE19 | ✅ Regularization cannot worsen identity | **PASS** |

All three R3 candidates pass the architectural admission gates. They are local improvements to the geometry/training layer, not identity-affecting changes.

---

## 6. What This Registry Does NOT Decide

- Whether the remaining error is product-relevant *in general* — E1 answered it for the current product readout (Δ = 0, floor-limited), not as a timeless property
- Whether to proceed with KAN inversion improvement **re-opening** — that now requires a *new* owner decision with inversion-attributable evidence (§4.1)
- Any change to the frozen architecture, identity, or geometry contract

**What this registry DOES decide:**
- The P1 baseline (LSD 2.037 dB, MAE19 1.111 cm²) is the accepted error level (E1 did not promote it to a product bottleneck)
- No external ready-made solution exists that can be directly reused (R1) or transplanted (R2); code provenance for all three R3 candidates verified (2/3 available)
- **E1 switch consumed 2026-10-10: rules 3 + 4 → KAN optimization track CLOSED; R3 never launched** (§4.1)
- The question has shifted from "how else can KAN be optimized?" to "whether KAN's remaining error is worth further optimization?" — and E1's answer for now is **no**

---

*Registry complete: 2026-10-09*
*Frozen: 2026-10-09 (owner decision)*
*Re-entry switch: E1 E2E Rendering Evaluation result — **consumed 2026-10-10 (rules 3+4): track CLOSED, no re-entry***
*Code availability verified: 2026-10-10 (Südholt ✓ repo, Lu & Reiss ✓ repo, Cámara ✗ not found)*
*Next action: none on this track — E2E track owns the bottleneck (E2 synthetic perturbation); re-open only on inversion-attributable evidence + owner decision*