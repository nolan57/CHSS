# DSS External Evidence Strategy — Working Mode Shift (2026-10-09)

**Status:** ADOPTED — Owner instruction 2026-10-09
**Authority:** Owner strategic directive
**Scope:** All DSS technical problem domains
**Companion documents:** `docs/reports/DSS_External_Knowledge_Audit_2026-10-06.md`, `docs/reports/DSS_External_Literature_Review_Disposition_2026-10-06.md`

---

## 1. Strategic Shift

### 1.1 Previous Mode (Default)
Every DSS technical problem → internal experimentation from first principles → item-by-item verification → proof of principles already established in literature.

### 1.2 New Mode (Adopted 2026-10-09)
External evidence retrieval → Reuse of ready-made solutions → Minimal-difference validation → Autonomous research only when necessary.

### 1.3 Core Principle
For the vast majority of technical issues DSS faces, we should first assume that relevant research, mature methods, or reusable engineering implementations already exist. We should not default to assuming every problem requires 从零 research. But we also should not swing to the opposite extreme — assuming that because someone else has studied a problem, we can simply apply a ready-made solution.

**What we actually need to judge:**
- Whether they solved the **same** problem
- To what extent they solved it
- Whether their methods remain effective under DSS's constraints

---

## 2. Decision Classification Framework (R1–R5)

| Category | Decision Criterion | Action for DSS |
|:--|:--|:--|
| **R1: Direct reuse** | An existing implementation solves the same problem with compatible constraints and interfaces | Integrate directly; perform only necessary compatibility acceptance |
| **R2: Borrow and fix** | A mature solution exists in principle, but DSS's implementation differs | Prioritize transplanting and fixing; do not reinvent the algorithm |
| **R3: Minimal controlled validation** | Literature findings are relevant but uncertain applicability to DSS | Conduct one A/B or cross-validation with decision thresholds |
| **R4: Autonomous research** | Existing methods cannot satisfy DSS's key constraints, or no reliable evidence solves the problem | Conduct scoped research with stop conditions |
| **R5: Terminate route** | Expected benefit is insufficient, or product goals can be met by more reliable alternatives | Stop the branch; preserve conclusions and reproduction records |

**Critical:** Replication testing should not be the default action. Replication testing has clear value only when it is used to determine whether an existing solution can be transferred to DSS, or to confirm whether DSS's specific implementation deviates.

---

## 3. DSS Problem-Strategy Mapping

| DSS Problem | Priority Strategy | Current Recommendation | Rationale |
|:--|:--|:--|:--|
| **KAN 19→44 inversion error** | R2 → R3 | First compare classic constrained inversion, dimensionality reduction, and calibration methods; only validate candidates that can change the error upper bound | Long-standing external research exists; DSS's P0/P1 already found the main error was ensemble averaging domain, not KAN capacity |
| **GeometryAdapter 19→44** | R5 primarily | No longer assume it is the primary bottleneck; retain only preregistered calibration experiments with independent justification | P1 showed the adapter residual's expected yield shrinks further |
| **Differentiable acoustics and physics constraints** | R1 → R2 | Inventory mature acoustic models, gradient implementations, boundary conditions, and solvers | DDSP has systematic survey treatment; differentiable KL waveguide with B-spline parameterization already demonstrated |
| **Synthesized timbre and perceptual quality** | R2 → R3 | First benchmark against existing baselines; localize whether errors come from source, tract, time-varying control, or perceptual metrics | Both traditional vocal tract models and modern differentiable acoustic models have been extensively studied |
| **C-1 context dominance phenomenon** | R3 | First determine whether A1.3 would change product or architecture decisions before deciding to implement | Falls under cue confounding and measurement validity in speech perception experiments |
| **Consonant physical modeling** | R2 → R4 | First reuse existing articulatory models and frication noise methods; then research phonemes and physical ranges not covered by DSS | Stevens 1998, Shadle-class fricative models, Westbury 1983 stop closure models exist |
| **GPU performance optimization** | R1 → R3 | First benchmark existing implementations and optimization strategies; do not parallelize runtime rewrites while architecture choices are still unstable | Mature DDSP implementations and optimization strategies exist |

---

## 4. Architectural Admission Criteria for External Solutions

DSS is not building a general-purpose singing voice synthesizer. It is establishing a constrained, calibratable, and reproducible layered system:

- **Layer 1: Normative phoneme identity** — Specified pronunciation · Normative phoneme identity · Reference acoustic implementation · Establish comparable, reproducible identity baselines · Identity fixed; comparison specifications frozen
- **Layer 2: Specific-singer reproduction** — Individual timbre · Performance style · Prosody and timing · Specific expression · Calibrate per-singer within normative-identity constraints

**External modules may enter the DSS main chain only when they do not disrupt the responsibilities, interfaces, and acceptance definitions of these two layers.**

This means that even if an external system can generate naturally sounding singing voice, it may not be suitable for DSS. For example, if an end-to-end model implicitly mixes phoneme identity, singer timbre, and performance prosody into a single latent variable, it may achieve high subjective naturalness yet struggle to guarantee that normative identity holds before proceeding to singer-level reproduction. For DSS, such an approach cannot directly replace the main architecture simply on the basis of overall audio quality.

Conversely, if an external component can more accurately fulfill a specific independent responsibility — such as acoustic solving, inversion constraints, or phoneme-boundary processing — it is worth prioritizing for reuse, even if it does not itself generate complete singing voice.

### 4.1 Four Architectural Admission Gates

Before any external solution is admitted into DSS, it must pass the following four checks:

| Gate | Criterion | Verification Method |
|:--|:--|:--|
| **G1: Identity invariance** | When calibrating at the singer level for the same normative phoneme identity, the normative phoneme identity must not be inadvertently altered | Measure d_id (identity metric) before and after singer-level calibration; verify no drift beyond EP-11 observation gates |
| **G2: Layered traceability** | It must be possible to determine whether a given improvement originates from the normative-pronunciation layer, the singer-reproduction layer, or the interface between the two layers | Decompose improvements by layer; verify that gains are attributable to specific architectural components |
| **G3: Specification-comparison verifiability** | Verification through specified pronunciation, fixed controls, and explicit metrics — not reliance on overall naturalness or subjective listening impressions alone | Use DSS's existing gate suite (C1–C8 syllable suite, EP-11 identity conservation, RQD-2 formant bands, etc.) |
| **G4: Gains must not violate constraints** | Having timbre more like a particular singer must not come at the cost of phoneme confusion, prosodic-cue misdirection, or normative-identity drift | Verify that singer-level gains do not degrade phoneme discriminability, prosodic control, or identity stability |

### 4.2 Priority External Research Directions

The following three research directions are worth focused examination, but their value lies not in globally replacing DSS — it lies in providing reusable local capabilities for the established architecture.

| Direction | External Research | Relevance to DSS |
|:--|:--|:--|
| **A: Singer timbre and performance-style disentanglement** | Lee et al.'s multi-singer synthesis research explicitly distinguishes singer timbre and performance style and attempts to model them separately | Helps design the singer-calibration boundaries of Layer 2, rather than letting singer timbre retroactively alter the normative phoneme identity of Layer 1 |
| **B: Phoneme-level prosody control** | Existing research enhances synthesis controllability through phoneme-level F0, duration, and prosodic representations while preserving speaker identity as much as possible | Clarifies which variations belong to normative phoneme implementation and which belong to specific-singer performance |
| **C: Layered source and vocal-tract modeling** | The source-filter route provides a framework for separately processing excitation, vocal-tract resonance, and residual texture; related implementations can serve as local architecture candidates rather than unvalidated global replacements | Prioritize finding components that improve specific errors under existing physical constraints, validated through independent solvers or controlled benchmarks |

**Critical caveat:** The above research only demonstrates that relevant routes worth examining exist; it does not prove that these methods already satisfy DSS's normative-identity standards. In particular, even if external systems claim to have achieved timbre-prosody disentanglement, one must verify whether that disentanglement truly satisfies DSS's comparison specifications rather than merely achieving disentanglement on training metrics.

### 4.3 Screening Criteria for External Solutions

DSS's external-research review should be organized around the question of **"whether normative identity can be preserved and singer differences can be controllably reproduced"** — not around **"which ready-made model achieves the highest composite score."**

This approach both enables reuse of external research and protects the architectural direction DSS has already committed to.

**Screening priority order:**
1. **Local components** that improve specific responsibilities (acoustic solving, inversion constraints, phoneme-boundary processing) without disrupting the two-layer architecture
2. **Interface components** that improve the boundary between Layer 1 and Layer 2 without mixing responsibilities
3. **Global replacements** only if they demonstrably preserve the two-layer architecture and pass all four admission gates (G1–G4)

**Anti-patterns to reject:**
- End-to-end models that implicitly mix phoneme identity, singer timbre, and performance prosody into a single latent variable
- Models that achieve high overall naturalness but cannot guarantee normative identity preservation
- Components that improve singer similarity at the cost of phoneme discriminability or identity stability

---

## 4. External Evidence Registry Template

Each problem needs to record only the following:

```markdown
## [Problem ID]: [Problem Name]

### Problem Definition
What DSS actually fails at, not a vague "audio quality isn't good enough."

### External Precedents
- Papers: [Citation list]
- Open-source implementations: [Links]
- Mature tools: [Names]
- Verifiable real-world products: [Names]

### What Is Already Solved
Which conclusions and methods can be directly inherited.

### Applicability Gaps
Differences in:
- Data: [DSS's data vs external data]
- Model assumptions: [DSS's assumptions vs external assumptions]
- Hardware: [DSS's constraints vs external constraints]
- Target phonemes: [DSS's targets vs external targets]
- Acceptance criteria: [DSS's gates vs external benchmarks]

### Minimal Validation
Validate only the single item with highest transfer risk.

### Decision and Exit Criteria
When to reuse, when to fix, when to research, when to close.
```

---

## 5. KAN 19-Node Inversion — Priority External Evidence Review

### 5.1 Problem Definition
KAN fits 19-node CSA well in terms of raw MAE (1.235 cm²), but the acoustic path still carries measurable error (LSD 2.580 dB). The 19→44 GeometryAdapter + acoustic mapping is the true bottleneck — not KAN capacity, not waveguide physics.

**Key finding from P0/P1:** The main error was ensemble averaging domain (geometric mean in log-area space) and eval/train clamp mismatch, not KAN capacity. P1 delivered LSD −0.543 dB (2.580 → 2.037 dB) with near-zero-cost fixes.

### 5.2 External Precedents

| Paper | Year | Method | Relevance to DSS |
|:--|:--|:--|:--|
| Schroeder 1967 | 1967 | Spatial-FT direct inversion | Classical foundation for vocal tract inversion |
| Mermelstein 1967 | 1967 | Succeeded /i,a/, failed /u/ — symmetric components indistinguishable | Shows vowel-dependent success; DSS targets /a/, /i/, /u/ |
| Wakita 1973/1979 | 1973/1979 | LPC area recovery | Classic method for area function estimation |
| Badin et al. 1995 | 1995 | Midsagittal-to-area function conversion model with gradient descent regularization | Directly relevant to DSS's 19-node parameterization |
| Sorokin et al. 2000 | 2000 | Variational regularization with constraints | Shows importance of constraints for ill-posed inversion |
| Südholt et al. 2023 | 2023 | White-box optimization with gradient descent through waveguide model | **Directly relevant:** optimizes frequency response of waveguide model with gradient descent; outperforms black-box baselines |
| Lu & Reiss 2026 | 2026 | Physics-informed Webster model for singing voice synthesis | **Directly relevant:** trains time-domain Webster model as physics-informed neural network; estimates vocal-tract area function and radiation coefficient |
| Cámara et al. 2026 | 2026 | Differentiable Kelly-Lochbaum waveguide with cubic B-spline tract parameterization | **Directly relevant:** uses differentiable KL waveguide with B-spline parameterization; reduces LSD by 30-38% |
| Deng et al. 2026 | 2026 | Physics-informed neural operators for vocal tract inversion | **Directly relevant:** uses nested reversible modeling with Lipschitz regularization |

### 5.3 What Is Already Solved

1. **Ensemble averaging domain:** DSS P0/P1 already solved this — arithmetic mean in A-space + unified clamp [−6, −0.9] reduces LSD from 2.580 to 2.037 dB. **This is an R1 fix (direct reuse of standard lognormal correction).**

2. **Constrained inversion:** External literature shows that inversion from formants alone is possible only under strong constraints (Schroeder 1967, Mermelstein 1967). DSS's normative closed-loop re-derivation already uses constraints (commit `103f2c1`; e-o F2 ratio 0.524→0.9827). **This is R2 (borrow and fix).**

3. **Differentiable waveguide optimization:** Südholt et al. 2023 and Cámara et al. 2026 show that gradient descent through differentiable waveguide models works for vocal tract area estimation. DSS already has a differentiable KL waveguide (`dss_model_v6.py`). **This is R1/R2 (direct reuse of gradient descent approach; transplant B-spline parameterization).**

4. **Physics-informed Webster model:** Lu & Reiss 2026 show that physics-informed Webster model can estimate vocal-tract area function and radiation coefficient. DSS already has Webster FDTD (`verify_v40_c4_fdtd_webster.py`). **This is R2 (borrow and fix).**

### 5.4 Applicability Gaps

| Gap | DSS | External | Risk |
|:--|:--|:--|:--|
| **Data** | Proxy corpus (755/800 labels); OpenCPOP 3,240 phonemes | Pink Trombone synthetic data; sustained vowels /a/, /i/, /u/ | Medium — DSS has more diverse data but less controlled |
| **Model assumptions** | 19-node B-spline → 44-seg KL waveguide; ensemble KAN | Single waveguide model; no ensemble | Low — DSS's architecture is more complex but compatible |
| **Hardware** | CPU-only (most gates); GPU for training | CPU/GPU | Low — external methods are CPU-compatible |
| **Target phonemes** | /a/, /i/, /u/ + consonants | /a/, /i/, /u/ primarily | Medium — consonant modeling not covered by external work |
| **Acceptance criteria** | LSD ≤ 2.037 dB (P1 best); MAE19 ≤ 1.111 cm² | LSD reduction 30-38%; no absolute threshold | Medium — DSS has stricter absolute thresholds |

### 5.5 Minimal Validation

**Highest transfer risk:** B-spline parameterization from Cámara et al. 2026 → DSS's 19-node B-spline.

**Validation experiment:** Compare DSS's current 19-node B-spline with Cámara et al.'s cubic B-spline parameterization on the same validation set. Measure:
1. MAE19 (cm²)
2. LSD (dB)
3. Bias (%)
4. Independent FDTD LSD (dB)

**Decision threshold:** If Cámara et al.'s B-spline parameterization reduces LSD by ≥ 0.1 dB without worsening bias, adopt it. Otherwise, retain DSS's current parameterization.

> **Binding note (2026-10-10, owner):** this experiment is subject to the same **Path A/B admission rules as §6.5** (D6/D7 frozen contract — literature precedent or G1–G4 pass does not authorize execution). Assessment-only until Path A is demonstrated or a Path B DR is approved; see `docs/design/DSS_BSpline_Contract_Compatibility_Review_2026-10-10.md`. The proposed six admission gates live in that review.

### 5.6 Decision and Exit Criteria

| Decision | Criteria | Action |
|:--|:--|:--|
| **Reuse** | External method reduces LSD by ≥ 0.1 dB without worsening bias | Integrate directly; update evidence chain |
| **Fix** | External method reduces LSD by ≥ 0.05 dB but worsens bias | Transplant and fix; re-run P1 |
| **Research** | External method shows promise but fails DSS's thresholds | Conduct scoped research with stop conditions |
| **Terminate** | External method fails to improve LSD or worsens it | Stop the branch; preserve conclusions |

---

## 6. Differentiable Acoustics — External Evidence Review

### 6.1 Problem Definition
DSS's differentiable acoustics (KL waveguide + Webster FDTD) produce measurable error in synthesized timbre and perceptual quality. The gap between model assumptions and real human vocal tracts is not automatically resolved by existing literature.

### 6.2 External Precedents

| Paper | Year | Method | Relevance to DSS |
|:--|:--|:--|:--|
| Hayes et al. 2024 | 2024 | Survey of differentiable digital signal processing for music and speech synthesis | **Directly relevant:** systematic survey of DDSP methods; shows gradient descent through waveguide models is mature |
| Südholt et al. 2023 | 2023 | White-box optimization with gradient descent through waveguide model | **Directly relevant:** shows gradient descent through waveguide model outperforms black-box baselines |
| Cámara et al. 2026 | 2026 | Differentiable Kelly-Lochbaum waveguide with cubic B-spline tract parameterization | **Directly relevant:** uses differentiable KL waveguide with B-spline parameterization; reduces LSD by 30-38% |
| Lu & Reiss 2026 | 2026 | Physics-informed Webster model for singing voice synthesis | **Directly relevant:** trains time-domain Webster model as physics-informed neural network; estimates vocal-tract area function and radiation coefficient |

### 6.3 What Is Already Solved

1. **Differentiable waveguide models:** External literature shows that differentiable KL waveguide models are mature and effective (Südholt et al. 2023, Cámara et al. 2026). DSS already has a differentiable KL waveguide (`dss_model_v6.py`). **This is R1 (direct reuse).**

2. **Physics-informed Webster models:** Lu & Reiss 2026 show that physics-informed Webster model can estimate vocal-tract area function and radiation coefficient. DSS already has Webster FDTD (`verify_v40_c4_fdtd_webster.py`). **This is R2 (borrow and fix).**

3. **Gradient descent optimization:** External literature shows that gradient descent through differentiable waveguide models works for vocal tract area estimation (Südholt et al. 2023). DSS already uses gradient descent in training. **This is R1 (direct reuse).**

### 6.4 Applicability Gaps

| Gap | DSS | External | Risk |
|:--|:--|:--|:--|
| **Data** | Proxy corpus; OpenCPOP 3,240 phonemes | Pink Trombone synthetic data; sustained vowels | Medium — DSS has more diverse data but less controlled |
| **Model assumptions** | 19-node B-spline → 44-seg KL waveguide; ensemble KAN | Single waveguide model; no ensemble | Low — DSS's architecture is more complex but compatible |
| **Hardware** | CPU-only (most gates); GPU for training | CPU/GPU | Low — external methods are CPU-compatible |
| **Target phonemes** | /a/, /i/, /u/ + consonants | /a/, /i/, /u/ primarily | Medium — consonant modeling not covered by external work |
| **Acceptance criteria** | LSD ≤ 2.037 dB (P1 best); MAE19 ≤ 1.111 cm² | LSD reduction 30-38%; no absolute threshold | Medium — DSS has stricter absolute thresholds |

### 6.5 Minimal Validation (REVISED 2026-10-10 rev2 — Path A/B admission framework, owner instruction)

**B-spline status: assessment-only — NOT in the execution queue for the two R2 candidates.** A literature precedent passing, or a G1–G4 pass, does **not** authorize execution. Two legitimate paths only:

- **Path A (preferred, no D6/D7 change):** treat the B-spline as an isolated experimental candidate; demonstrate by code and tests that its parameterization, geometric mapping, boundary conditions, and output constraints **all comply** with the existing contract; after independent verification, request execution authorization through the existing approval process.
- **Path B (contract change required):** a **new DR first** — explicitly list the conflicting clauses, rationale for modification, scope of impact, alternative constraints, rollback plan, and acceptance thresholds. No experiment that touches frozen constraints executes until the DR is approved and the related contract updates are completed.

**Critical dividing line:** is the candidate *replacing* the geometric representation, or doing constrained interpolation/fitting *on top of* it? Only the latter can prioritize Path A. Changing geometric degrees of freedom, knot semantics, geometric mapping, or frozen invariants cannot bypass a DR as "just a different interpolation method". The distinction **cannot be made from class names or implementation files alone** — actual parameterization, output mapping, and where constraints are enforced must be inspected.

**Contract-compatibility review (2026-10-10):** `docs/design/DSS_BSpline_Contract_Compatibility_Review_2026-10-10.md` — inspection of the actual operator (`bspline_matrix` cubic/clamped, `GeometryAdapter` `(44×19)` mapping, constraint-enforcement sites, bit-exact C++ G1 pin, shared 70→44 operator inside frozen L3). Current finding: candidate parameterization **unverified** (Cámara code not found) ⇒ **Path A not established**; any operator difference = Path B (DR), operator-identical = vacuous. Status per decision rules: **assessment-only**; executing now = **prohibited** (known D6/D7 touch without approved DR).

**Proposed admission gates (six):** G1 contract compatibility · G2 parameter identifiability · G3 geometric validity · G4 numerical stability · G5 independent benefit ("more flexible, therefore better" is not accepted) · G6 execution authorization — recorded in the review §6. These are **proposed execution gates: they do not exist in DSS and have not been passed** (distinct from §5's G1–G4 and the G0–G15 index).

**Actual minimal validation for this domain = the frozen E2 boundary-terms sensitivity & attribution plan:** `docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md` (phases E2-0…E2-5; radiation and damping scanned **separately** for attribution; entry = the registry's E2-gate; assessment-only until a new DR). The R2 queue contains **only** radiation + damping.

**Highest transfer risk** for this domain is therefore **boundary-term perturbation** (lip radiation / wall damping), not geometry parameterization.

### 6.6 Decision and Exit Criteria (REVISED 2026-10-10 — three metric classes; no KAN threshold import)

KAN inversion thresholds (LSD ≥ 0.1 dB etc.) are **not importable** into acoustic/perceptual domains. Metrics are re-distinguished into three classes; each experiment pre-registers its evaluation method and pass conditions per class:

| # | Metric class | Examples | Evaluation method | Pass condition |
|:--|:--|:--|:--|:--|
| 1 | Numerical inversion metrics | LSD (dB), MAE19, bias, code provenance | KAN registry protocol / existing `verify_*` gates (this class's native domain) | Pre-registered per experiment; effect must exceed instrument resolution — do **not** import §5 numbers blindly |
| 2 | Physical-consistency metrics | formant positions, peak magnitudes, spectral tilt, gradient-vs-finite-difference agreement, cross-geometry/pitch/phoneme stability, independent-solver agreement | finite differences (A1 G2 precedent `cos ≥ 0.95`); independent Webster-FDTD cross-solver (stg2 G4 precedent: formant rel err ≤ 15%, band-LSD median ≤ 5 dB) | Within pre-registered tolerances pinned **before** the phase runs; no systematic bias across geometry families |
| 3 | Perceptual-effect metrics | E2 sensitivity curves, non-degradation constraints, independent speech & perceptual acceptance | perceptual protocol under the normative E1/E2 record | Must be scored **independently** — never inferred from classes 1–2; physics-model metrics do not substitute |

**Decision rule:** Reuse / Fix / Research / Terminate only after all applicable classes are scored; a class-1 or class-2 pass with class-3 fail or unscored = **no adoption**.

**Execution constraints (retained):**
1. Completion of an assessment does not constitute authorization for production implementation.
2. Any change involving L3 must first pass a new decision record, clearly specifying change scope, freeze-contract impact, rollback conditions, and acceptance thresholds.

**Domain-specific exit criteria (boundary terms):** E2 plan §7 — PASS / FAIL / insufficient evidence.

---

## 7. Implementation Sequence

### Step 1: External Technical Review (Current)
Item-by-item retrieval of DSS's actual failures, classic methods, recent papers, and open-source implementations.

**Status:** IN PROGRESS — this document is the first deliverable.

### Step 2: Compare Ready-Made Solutions
Determine whether to directly reuse, transplant-and-fix, or preserve autonomous research.

**Status:** TWO PROBLEM DOMAINS COMPLETE (2026-10-10) — ① the §9 priority start (**KAN 19→44 inversion**) → `docs/external_evidence/DSS_KAN_19_Inversion_External_Registry.md` (9 precedents → 3×R3 + R5, no R1/R2; code provenance 2/3; E1-gated rules applied → **optimization track CLOSED**); ② **Differentiable acoustics** (§6, mapping R1→R2) → `docs/external_evidence/DSS_Differentiable_Acoustics_External_Registry.md` (Hayes 2024 R1 armor · Südholt R5-already-incorporated · **two R2 candidates: learnable radiation [Lu & Reiss, code ✓, DSS `zeta_p` kernel exists] + spatially varying damping [Cámara]**, both **E2-gated**, execution = new DR under the L3 freeze · bonus R3 recorded: Liu 2024 DDSP articulatory vocoder = HOW-layer, E-track-owned). **Owner review 2026-10-10 (contract revision):** §6.5 B-spline validation = **PROHIBITED execution** (D6/D7 freeze; §5.5 duplicate), actual minimal validation = the frozen **E2 boundary-terms sensitivity & attribution plan** `docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md` (phases E2-0…E2-5, separate radiation/damping arms, PASS/FAIL/insufficient-exit); §6.6 now separates the three metric classes (numerical-inversion / physical-consistency / perceptual) with evaluation methods and pass conditions. Remaining mapping-table problems — **owner prioritization received (2026-10-10):** main line = **pronunciation correctness → naturalness**, consonants early; final order **correctness test (Path 7 build-out — see the C-1 dependency correction in the README decision log) → consonant modeling → synthetic timbre**; **GPU** = baseline measurement now, optimization only after workloads stabilize; **GeometryAdapter** = last, stays at registered P2b (no full re-tuning, no DOF expansion; re-entry only on adapter-origin evidence). Three objectives kept separate: correctness / naturalness / engineering efficiency — no single experiment validates all three.

### Step 3: Minimal Transfer Validation
Validate only the parts of ready-made methods whose applicability within DSS remains uncertain.

**Status:** PENDING — requires Step 2 completion.

### Step 4: Close at Product Thresholds
Integrate when requirements are met; fix or terminate according to pre-defined criteria when they are not, without endlessly 追加 experiments.

**Status:** PENDING — requires Step 3 completion.

---

## 8. Two Kinds of Waste to Prevent

1. **Reinventing the wheel:** Re-developing existing regularization, numerical solving, acoustic modeling, or performance optimization solutions.
2. **Re-proving the obvious:** Knowing a problem is an ill-posed inverse problem but continuing to confirm its multiplicity of solutions through extensive experimentation, without pivoting to constraint design and engineering trade-offs.

---

## 9. Final Recommendation

DSS should shift from "driving every route through internal experiments" to "selecting routes based on external evidence, and using internal experiments to validate transfer."

**Priority start:** KAN 19-node inversion. It currently has a clear error problem, accumulated failure evidence, and external research has already provided comparable routes (constrained inversion, morphological priors, analysis-by-synthesis). Compared to continuing blind hyperparameter tuning, this is more likely to directly shorten DSS's R&D cycle.

**This review constitutes preliminary evidence inventory, not a complete systematic literature review.** Before actually starting to change code, the algorithms, data conditions, and reusable implementations of key papers should be verified item by item, to avoid mistaking "someone in the field has studied it" for "our specific problem is already solved."

---

## 10. Document Status

**Status:** ADOPTED — Owner instruction 2026-10-09

**Next Action (updated 2026-10-10):** main-line order adopted (README decision log): **① pronunciation-correctness test system (Path 7) → v1 COMPLETE** (2026-10-10: P7-0 testset + P7-1 instrument + P7-2 rendered baseline all PASS; baseline **below chance** — nucleus 0.119 vs 0.167, ini_group 0.099 vs 0.143 → renderer `ONSETS` gap (11/23 initials) + geometry ceiling now quantified; acceptance thresholds = P7-3 owner-set) → **② consonant modeling — steps 1–3 DONE (2026-10-10)**: inventory C-INV-0 **PASS 6/6** + experiment plan frozen + owner ruling (X1 only; X2/X3/X4 locked) → **X1 executed PASS 7/7 under Path-7 R8** (`verify_p7_2s_perchar_out.json`: V1–V3 freeze green, X1-D exact reproduction of P7-2 run 2; covered 0.1435 vs fallback 0.0712; predicted marginals only alveolar+velar — labial never predicted despite 78/78 ONSETS coverage; eval mapping verified intact) → registered branch **H3 confirmed (event-quality/domain-shift dominant)** → **post-X1 ruling (2026-10-10): X1 CLOSED (do not re-run) · X2 DEFERRED (no longer default; item-by-item re-eval after X3) · X3 scope+budget proposal prepared, still LOCKED (`DSS_X3_RealVsSynth_SonicDiagnostic_ScopeProposal_2026-10-10.md`, phase 1 `/s/`, four-way decision mapping) · X4 not approved** → **③ synthetic timbre**; GPU baseline measurement starts in parallel; GeometryAdapter stays at P2b. **E2 launched:** plan §10 execution pre-registration pinned → **E2B-0 PASS** (`verify_e2b0_baseline_out.json`) → **E2-1 grid pre-registration pinned in parallel (plan §11: separate damping/radiation scans, metrics, STOP conditions; <1 h CPU) — NOT AUTHORIZED to run** (owner authorization + registry §4 decision 2 required). Constraint chain unchanged: E2 PASS → new L3 DR (scope, freeze impact, rollback, acceptance) → only then any production implementation; no zeta_p port / damping rewrite before that DR; **E2-1 gradient/response PASS never licenses consonant-modeling or L3 training integration** (separate DR). **X3 second owner ruling (2026-10-10, Cantonese-primary scope, expand-then-sign):** real side = same-source Cantonese target-singer singing only (B-b-06 pool, `/s/` n=82) · synth arm = frozen chain + shared syllables only (PHN_DIM 58 lock untouched; Cantonese-specific units INCOMPARABLE) · three-phase roadmap constraint frozen (X3 diagnostic → Cantonese phoneme-representation separate DR → implement+validate) · pre-signature pool audit `analyze_x3_pool_audit_out.json` **FEASIBLE 6/6, re-run post-expansion** (576 TextGrids; `/s/` ctx-rule pass 977/1,046 across 115 songs; split holdout 100 tok/12 songs + ref 400 tok/46 songs + unused 477 tok/57 songs; SOFA confidence p50 0.485, 138 < 0.45 → INSTRUMENT branch real) · lyric-confirm expansion **DONE** (829 clips / 0 errors → sidecars 576) + SOFA align **DONE** (470 new, failed=0) → pool 576 aligned; **outstanding: GUI human review 371 WARN/BAD + incremental sofa pass** · proposal amended to rev 2 · sign-off activates only after review + re-audit · X2/X4/E2-1 unchanged.

**Freeze Condition:** Upon owner decision, this document becomes the sole execution reference for DSS's external evidence strategy. No additional internal experiments may be proposed without first completing the external evidence review for that problem domain.

---

*Document created: 2026-10-09*
*Owner: [Principal]*
*Authority: Owner strategic directive*