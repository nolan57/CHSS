# Project Causality — Action Guide, Decisions & Execution List

## 1. Executive Summary

**Project Causality** is the official execution blueprint for resolving issue **M3.2 (Adapter Parameter Cross-Talk)** within the Digital Singing Synthesis (DSS) project. The core strategy involves replacing the current shared-backbone adapter with a **Causal Graph Adapter (CGA)** architecture.

- **Current Status:** Milestone M3 was Conditionally Passed. The Control Layer is strictly frozen at version `v1.0-Control-Core`.
- **Core Problem:** The existing adapter utilizes a shared MLP backbone for 6 control dimensions, causing hidden representation leakage. This results in severe parameter cross-talk, most notably `larynx → f0` at 232 cents and `tension → f0` at 35.5 cents.
- **Proposed Solution:** The Causal Graph Adapter (CGA) integrates structural causality, measurable independence, biological realism, and adaptive discovery to decouple parameters while preserving valid physiological linkages.
- **Target Metrics:** Reduce forbidden cross-talk to **< 5 cents** across all critical dimensions.

## 2. Problem Statement (M3.2 Deep Dive)

The M3.2 verification resulted in a **FAIL**. The acoustic layer decoupling (DSP) remains solved (A6 principle holds), but parameter layer decoupling (Adapter) is unresolved.

### Cross-Talk Matrix Data

| Control Path | Leakage (cents) | Severity |
| :--- | :--- | :--- |
| larynx → f0 | 232.0 | Critical |
| attack → f0 | 93.1 | High |
| airflow → f0 | 47.9 | Medium |
| tension → f0 | 35.5 | Medium |
| omega → f0 | 25.2 | Low |

### Root Cause & Impact

- **Root Cause:** Six independent heads share the same MLP backbone, resulting in hidden representation mixing before the heads operate.
- **Impact on Rendering Layer:** Parameter coupling invalidates single-dimension scan tests. The rendering layer currently receives numerically coupled 6D parameter streams, necessitating pre-decoupling workarounds.

## 3. Third-Party Evaluation Summary

Multiple independent reviews have established the following facts regarding the DSS project:

- **Overall Maturity:** High for a research prototype, but not yet production-ready.
- **Core Finding:** *"The project has successfully created a controllable vocal physics engine. It has not yet created a human singing generator."*
- **Established Facts:**
  - **A.** Control identity is solved (f0 correlation 0.996, gain 0.98).
  - **B.** Airflow ownership is solved (RMS correlation 0.967).
  - **C.** Pure DSP naturalness ceiling is experimentally confirmed; pushing physical correctness further degrades waveform naturalness.
- **Architecture Evaluation:** The v6 frozen engine demonstrates good engineering discipline. Adapter v2 (shared shallow + independent deep heads) is a reasonable compromise but lacks mathematical independence. The Diagonal Adapter is mathematically clean (exact zero cross-dimension Jacobian) but too rigid for human voice modeling.
- **Key Insight (Causal vs. Numerical Independence):** True independence is causal, not strictly numerical. Biologically valid couplings (e.g., tension → brightness, small F0 tendency) are allowed, while arbitrary couplings (e.g., tension → arbitrary pitch movement, airflow → F0) are forbidden.
- **Data Weakness:** Training distribution is narrow (F0 mean 439.97 Hz, std 50.56 Hz), missing chest voice, head voice, falsetto, growl, breathy phonation, consonant transitions, vowel changes, and singer identity.
- **Naturalness Diagnosis:** The issue is neither a DSP problem nor a control problem; **it is a distribution problem**. DSS generates physically plausible sound but lacks human vocal behavior (irregular vocal fold vibration, micro-timing, nonlinear resonance, biological noise, expressive instability).

## 4. Technical Decisions (Formal Decision Matrix)

| Decision ID | Option | Assessment | Decision | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| D-01 | Architecture Choice | Diagonal is too rigid; Shared Backbone is too leaky. | **Adopt Causal Graph Adapter (CGA)** | Preserves biologically valid couplings while suppressing forbidden leakage. |
| D-02 | Loss Function | Standard MSE fails to capture structural constraints. | **Masked Jacobian Leakage Penalty + Prior-aware Graph Sparsity** | Combines structural causality, measurable independence, biological realism, and adaptive discovery. |
| D-03 | Training Strategy | End-to-end decoupling causes instability. | **3-Phase Curriculum Learning** | Model must first learn "how to sing" before learning "how to decouple". |
| D-04 | Jacobian Computation | Full Jacobian is memory-prohibitive. | **Vector-Jacobian Products + Dynamic Scheduling** | Memory-efficient; early batches skip Jacobian as it is a constraint term, not a feature term. |
| D-05 | Graph Prior | Fixed prior prevents discovering valid biology. | **Decaying Prior (λ_p: 0.5 → 0.05)** | Allows model to discover legitimate effects missing from the initial graph (e.g., tension → spectral tilt). |
| D-06 | Rendering Integration | Coupled parameters break monotonicity tests. | **Require `cross_talk_matrix` in API Metadata** | Enables rendering layer to apply M^(-1) pre-decoupling before testing. |
| D-07 | MOSNet Usage | MOSNet shows frequency-dependent bias. | **Monitoring Metric Only** | TC-05 showed A4 dark timbre MOSNet 4.11 (natural baseline 2.60). Adopt multi-domain perceptual loss for optimization. |

## 5. Causal Graph Adapter Architecture (Detailed Specification)

### 5.1 CausalGraph Module

- **Structure:** Learnable 6×6 adjacency matrix `A`.
- **Biological Prior (`A_bio`):** Hard-coded initialization representing known vocal physiology.
  - `f0`: [1,0,0,0,0,0] (f0, tension)
  - `tension`: [1,1,0,0,1,0] (f0, tension, omega)
  - `airflow`: [0,0,1,0,0,0] (airflow only)
  - `larynx`: [0,0,0,1,0,0] (larynx only)
  - `omega`: [0,1,0,0,1,0] (tension, omega)
  - `attack`: [0,0,1,0,0,1] (airflow, attack)
- **Initialization:** `logit(prior * 0.8 + 0.1)`, passed through sigmoid. `A[i,j]` represents the influence of control `i` on output `j`.

### 5.2 CausalRouting Module

- Replaces the shared latent bottleneck.
- **Heads:** 6 independent heads (Linear(6,128) → GELU → Linear(128,1)).
- **Forward Pass:** `causal_x = x * A[:,i]` (masks input per head based on the graph).
- **Output:** Concatenated `[batch, 6]` + graph matrix `A`.

### 5.3 Loss Functions

- **Identity Loss:** `L_identity = MSE(prediction, target)`
- **Masked Jacobian Leakage Penalty:** `L_J = ‖(1-A)⊙J‖²` where `J = ∂y/∂x`. Only penalizes forbidden connections (`A=0`); allowed connections are exempt.
- **Graph Sparsity + Prior Loss:** `L_G = ‖A‖₁ + λ_p ‖A-A_bio‖²`. Encourages sparsity while keeping the graph close to biological knowledge. `λ_p` decays during training.

### 5.4 Full Objective

`L_total = L_identity + λ_J * L_J + λ_G * L_G`

## 6. Three-Phase Training Schedule

| Phase | Epochs | Graph A | λ_J | λ_p | Jacobian Freq | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| I. Warm-up | 0-100 | Frozen (A_bio) | 0 | 1.0 | N/A | Learn vocal mapping with known physics |
| II. Discovery | 100-300 | Trainable | 0.01 | 0.5→0.1 | Every 5 batches | Learn causal structure, allow deviation |
| III. Constraint | 300-600 | Trainable | 1.0 | 0.05 | Every batch | Remove leakage, solidify causal structure |
| IV. Fine-tune | 600+ | Slow LR | 0.1 | 0.01 | Every batch | Preserve biology, refine parameters |

## 7. Execution List (Action Items)

### Phase 0: Immediate (Week 1) — API Hardening & Baseline

| ID | Action | Owner | Priority | Status |
| :--- | :--- | :--- | :--- | :--- |
| P0-01 | Add `cross_talk_matrix` field to API schema v1.0 (6×6 matrix in metadata) | API Team | P0-Critical | ✅ Done — additive `v1.1` metadata via `DSS_project/dss_api_metadata.py` (frozen `dss_control_stream.py` untouched); sample emitted: `control_stream_sample_v1.1.json` |
| P0-02 | Add `param_independence_flag` to API: "DECOUPLED_ACOUSTICALLY_COUPLED_NUMERICALLY" | API Team | P0-Critical | ✅ Done — same module, enum + flag in stream meta |
| P0-03 | Document M3-001 Known Issue in v1.0-Control-Core repo | Tech Lead | P0-Critical | ✅ Done — `docs/legacy/KNOWN_ISSUES_v1.0-Control-Core.md` |
| P0-04 | Save `golden_sample_A4_dark.json` (A4 dark timbre 6D params with MOSNet 4.11) | Data Team | P1-High | ✅ Done — `DSS_project/golden_sample_A4_dark.json` |
| P0-05 | Enforce git tag `v1.0-Control-Core` with branch protection | DevOps | P0-Critical | ✅ Done — tag applied on `DSS_project` git repo; VP-approval policy in tag.json |
| P0-06 | Complete v1.0 `tag.json` with environment fingerprint + training data distribution summary | DevOps | P1-High | ✅ Done — `DSS_project/v1.0-Control-Core.tag.json` |

### Phase 1: Causal Adapter Implementation (Weeks 2-4) — Project Causality Core

| ID | Action | Owner | Priority | Status |
| :--- | :--- | :--- | :--- | :--- |
| P1-01 | Implement CausalGraph module with biological prior and learnable logits | Algorithm Team | P0-Critical | ✅ Done — `DSS_project/dss_adapter_causal.py::CausalGraph` (A_bio per §5.1, logits=logit(prior·0.8+0.1)) |
| P1-02 | Implement CausalRouting module with 6 independent heads and causal masking | Algorithm Team | P0-Critical | ✅ Done — `CausalRouting` (Linear 6→128→GELU→128→1 per head, `causal_x = x·A[:,i]`, v6-compatible output dict) |
| P1-03 | Implement `causal_jacobian_penalty` using vector-Jacobian products | Algorithm Team | P0-Critical | ✅ Done — VJP-based (D-04); diagonal excluded per A6; unit-tested against `functional.jacobian` |
| P1-04 | Implement `graph_regularization_loss` with sparsity + prior-aware MSE | Algorithm Team | P0-Critical | ✅ Done — `‖A‖₁ + λ_p‖A−A_bio‖²` (D-02/D-05) |
| P1-05 | Implement `causal_adapter_loss` combining all three terms | Algorithm Team | P0-Critical | ✅ Done — returns total/identity/jacobian/graph dict |
| P1-06 | Implement three-phase training scheduler with decaying λ_p | Algorithm Team | P0-Critical | ✅ Done — `train_causal_adapter.py::CausalPhaseScheduler` (guide §6 table; λ_p linear 0.5→0.1 in Phase II, exp variant available) |
| P1-07 | Implement dynamic Jacobian computation frequency (skip early batches) | Algorithm Team | P1-High | ✅ Done — Phase I off / II every 5 steps / III+ every step |
| P1-08 | Write unit tests for CausalGraph (verify A sums, prior initialization) | QA Team | P1-High | ✅ Done — `test_causal_adapter.py`: 34/34 PASS (prior init, structural zero-Jacobian on forbidden edges with hard graph, penalty vs manual, scheduler phases, gradient flow, 40-step smoke, API metadata) |

### Phase 2: Training & Validation (Weeks 5-8)

| ID | Action | Owner | Priority | Status |
| :--- | :--- | :--- | :--- | :--- |
| P2-01 | Run Phase 1 (Warm-up, 100 epochs) on subset of OpenSinger data | Algorithm Team | P0-Critical | ✅ Done — compute-adapted (scale ×3): Phase I warm-up 300 steps, identity converged (worst corr 0.998 by step 300). Log: `DSS_project/adapter_causal_s3_run.log` |
| P2-02 | Run Phase 2 (Discovery, 200 epochs) with graph unfrozen | Algorithm Team | P0-Critical | ✅ Done — Phase II 600 steps, graph trainable, λ_p 0.5→0.1 linear decay, Jacobian every 5 steps |
| P2-03 | Run Phase 3 (Constraint, 300 epochs) with full Jacobian penalty | Algorithm Team | P0-Critical | ✅ Done — Phase III 900 steps (λ_J=1.0) + Phase IV fine-tune 200 steps (LR×0.1, λ_p=0.01); final L_J = 2.8e-4 |
| P2-04 | Execute M3.2 verification: measure cross-talk matrix after training | QA Team | P0-Critical | 🟡 In Progress — post-training sweep already meets all §9 gates (larynx→f0 232→**0.3** cents; tension→f0 35.5→**1.1**; airflow→f0 47.9→**0.4**; ω→f0 25.2→**0.1**; attack→f0 93.1→**0.2**; identity corr 0.998-0.999, gains 0.989-0.994); formal 21-point M3.2 protocol re-test pending |
| P2-05 | Execute Intervention Testing (Do-calculus): do(Tension+=20%), verify effects | QA Team | P1-High | Pending |
| P2-06 | Compare CGA vs Diagonal Adapter vs Shared Backbone on MOSNet and identity loss | Algorithm Team | P1-High | Pending |
| P2-07 | Inspect learned causal graph A: visualize strengthened/weakened connections | Algorithm Team | P2-Medium | Pending |

### Phase 3: Integration & Hardening (Weeks 9-12)

| ID | Action | Owner | Priority | Status |
| :--- | :--- | :--- | :--- | :--- |
| P3-01 | Integrate CausalAdapter into full DSS v7 training pipeline | Algorithm Team | P0-Critical | Pending |
| P3-02 | Update rendering layer to apply M^(-1) pre-decoupling using `cross_talk_matrix` | Rendering Team | P0-Critical | Pending |
| P3-03 | Update Monotonicity Protocol to include "parameter pre-decoupling" step | QA Team | P1-High | Pending |
| P3-04 | Full-scale training on OpenSinger with CGA (all 6D dimensions, broader distribution) | Algorithm Team | P0-Critical | Pending |
| P3-05 | TC-05 replication: verify A4 dark timbre MOSNet 4.11 reproducibility | QA Team | P1-High | Pending |
| P3-06 | Update DSS_Technical_Roadmap with CGA results and Phase 2.5/3 planning | Tech Lead | P1-High | Pending |

### Phase 4: Long-term Research (Weeks 13+)

| ID | Action | Owner | Priority | Status |
| :--- | :--- | :--- | :--- | :--- |
| P4-01 | Research Biological Latent Space (Phase M5): vocal anatomy encoder | Research Team | P2-Medium | Pending |
| P4-02 | Research Neural Residual Renderer (Phase M6): learn Residual = Audio_human - Audio_physics | Research Team | P2-Medium | Pending |
| P4-03 | Expand training data distribution: add chest/head voice, falsetto, growl, breathy phonation | Data Team | P1-High | Pending |
| P4-04 | Publish "Causal DSS Controller" whitepaper | Tech Lead | P2-Medium | Pending |

### Execution Record (2026-09-05, Phase 0 + Phase 1)

Implementation completed in `DSS_project/`, honoring the v1.0-Control-Core freeze (no frozen file touched):

- **`dss_adapter_causal.py`** — CausalGraph / CausalRouting / VJP Jacobian penalty / graph regularization / full objective (P1-01…P1-05). Output dict, ranges, and clamp semantics identical to ControlAdapterV2 so the frozen v6 engine accepts the adapter unmodified.
- **`train_causal_adapter.py`** — CausalPhaseScheduler (guide §6, linear λ_p decay; appendix-F exponential available via `--decay exp`), dynamic Jacobian frequency (P1-07), GradNorm-lite per-term balancing (A4 mandate, scheduled λ applied after normalization), cross-talk + identity monitoring per log interval.
- **`test_causal_adapter.py`** — 34/34 PASS (P1-08), including the M3.2 structural test: with the hard graph, ∂f0/∂(airflow|larynx|ω|attack) = 0 exactly by construction, while tension→f0 (biologically allowed) stays live.
- **`dss_api_metadata.py`** — P0-01/P0-02 as an additive `v1.1` metadata layer over the frozen v1.0 stream schema, plus the R-04-safe M^(−1) pre-decoupling helper (`(M+εI)^(-1)`, ε=1e-3 default); `control_stream_sample_v1.1.json` emitted.

Two prototype deviations, both adopted as design decisions:

1. **Detach-mask in L_J** (R-01 guard): the penalty weight `(1−A)` is treated as a constant, so the Jacobian term shapes the heads and cannot reward raising A on forbidden edges toward 1 ("everything allowed" degenerate solution). The graph is shaped by the identity loss, sparsity, and the prior term. Raw prototype behavior available via `detach_mask=False`.
2. **Diagonal excluded from L_J** (A6): with the soft graph, the raw `(1−A)⊙J` formula leaves a 0.1 residue on self-edges at init, penalizing the *required* self-sensitivity. The diagonal is explicitly zeroed in the mask.

**Training result (compute-adapted schedule, 2000 steps = guide phases scaled ×3: I 300 / II 600 / III 900 / IV 200, CPU):** all §9 M3.2 pass gates met — forbidden →f0 leakage: larynx **0.3** cents (gate <5, was 232.0), airflow **0.4** (was 47.9), ω **0.1** (was 25.2), attack **0.2** (was 93.1); tension→f0 (A_bio-allowed coupling) **1.1** cents (was 35.5); six-dim identity corr 0.9987-0.9990, gains 0.989-0.994 (gate [0.95, 1.05]); final masked-Jacobian loss 2.8e-4. Learned graph behavior matches design: forbidden edges relaxed 0.1→0.03-0.08, diagonal held ≈0.91, allowed non-biological-strength edges relaxed (tension→f0 0.9→0.58) — adaptive discovery without degenerate collapse (R-01 cleared). Artifacts: `adapter_causal_s3_final.pth`, `adapter_causal_s3_train_log.json`, `adapter_causal_s3_run.log`. Formal 21-point M3.2 protocol re-test (P2-04) and intervention tests (P2-05) remain for full verification sign-off.

## 8. Risk Register

| ID | Risk | Prob. | Impact | Mitigation | Owner |
| :--- | :--- | :--- | :--- | :--- | :--- |
| R-01 | CGA graph learns degenerate solution (all zeros) | Medium | High | Prior loss with decay; warm-up phase | Algorithm Team |
| R-02 | Jacobian penalty causes training instability | Medium | High | Three-phase schedule; gradient clipping; warm-up | Algorithm Team |
| R-03 | Causal prior A_bio is incomplete/wrong | Medium | Medium | Learnable graph with decaying prior; intervention testing | Algorithm Team |
| R-04 | Rendering layer cannot invert cross_talk_matrix (singular M) | Low | High | Add diagonal regularization εI to M; use pseudo-inverse | Rendering Team |
| R-05 | Narrow vocal distribution limits generalization | High | High | Expand OpenSinger; add diverse singing styles | Data Team |
| R-06 | Pure DSP naturalness ceiling cannot be overcome | High | Critical | Neural Residual Renderer (Phase M6); multi-domain perceptual loss | Research Team |
| R-07 | M3-001 Adapter cross-talk (existing) | High | High | CGA (this project); API cross_talk_matrix as workaround | Algorithm Team |
| R-08 | Residual renderer destabilizes control | Medium | High | Constrain renderer to add only "texture"; identity initialization | Research Team |
| R-09 | Biological State Vector (BSV) unidentifiable | Medium | Medium | Projection back to 6D as constraint; compare with known anatomy | Research Team |

## 9. Verification & Acceptance Criteria

### M3.2 Pass Criteria (CGA)

- All forbidden connections (`A_bio=0`): `|J| < 0.05` (95% of sweep points).
- Allowed connections (`A_bio=1`): `|J|` can be non-zero (biologically valid coupling preserved).
- Identity loss within 10% of Shared Backbone baseline.
- Larynx → f0 leakage: **< 5 cents** (down from 232 cents).
- Tension → f0 leakage: **< 5 cents** (down from 35.5 cents).

### Intervention Test Criteria

- `do(Tension += 20%)`: F0 may shift (allowed), brightness increases (allowed), but Airflow must NOT change (forbidden).
- `do(Airflow += 20%)`: RMS increases (allowed), but F0 must NOT change (forbidden).
- `do(Larynx += 20%)`: Formant frequencies shift (allowed), but F0 must NOT change (forbidden).

### API Compliance Criteria

- `cross_talk_matrix` present in every API response.
- `param_independence_flag` correctly set.
- Rendering layer can successfully apply M^(-1) pre-decoupling.

## 10. Appendix

### A. A6 Principle (Single Ownership)

One physical parameter should own one acoustic responsibility. This is the foundational axiom of DSS control theory.

### B. Version History

- **v1.0:** Control Layer frozen (v1.0-Control-Core).
- **v1.2:** Incorporated all third-party recommendations from initial M3 review.
- **v2.0:** Technical Roadmap updated with Causal Graph Adapter, Neural Residual Renderer, Biological Latent Space.
- **v3.0 (Project Causality):** CGA implementation guide, training schedule, execution list.

### C. Known Issues (M3-001)

- **Title:** Adapter Parameter Cross-Talk (Numerical Coupling)
- **Severity:** Medium (Workaround Available)
- **Description:** DSP backend is strictly decoupled (A6), but Adapter network shares a backbone, causing numerical leakage in output parameter space.
- **Quantified Leakage:** larynx→f0 max 232 cents (Critical); tension→f0 max 35.5 cents (Perceptible).
- **Mitigation:** Rendering Layer must apply inverse `cross_talk_matrix` provided in API metadata.
- **Root Cause Fix:** Causal Graph Adapter (Project Causality).
- **Planned Resolution:** Phase M4 (CGA training complete).

### D. TC-05 Golden Sample

- A4 dark timbre MOSNet score: **4.11** (natural TTS baseline: 2.60, v6 full average: 2.52).
- This represents the "safe operating zone" for the control layer.
- 6D parameters saved in `golden_sample_A4_dark.json`.
- Strategic value: Rendering layer should preserve this quality while improving brightness.

### E. Final Evaluation Summary

| Dimension | Score | Notes |
| :--- | :--- | :--- |
| Control identity | ★★★★★ | f0 correlation 0.996, gain 0.98 |
| Airflow ownership | ★★★★★ | RMS correlation 0.967, A6 validated |
| Parameter independence | ★★★☆☆ → improving | M3.2 FAIL, CGA in progress |
| Verification rigor | ★★★★☆ | Strong methodology, 21-point sweep |
| Data coverage | ★★★☆☆ | Narrow distribution, needs expansion |
| Code architecture | ★★★★☆ | Good engineering, CGA upgrade planned |
| Vocal realism | ★★☆☆☆ | DSP ceiling identified, residual renderer needed |
| Research value | ★★★★★ | Causal discovery, naturalness diagnosis |

### F. Key Formulas

- **Full Objective:** `L = L_identity + λ_J ‖(1-A)⊙J‖² + λ_G(‖A‖₁ + λ_p‖A-A_bio‖²)`
- **Jacobian:** `J_ij = ∂y_i/∂x_j`
- **Masked Penalty:** Only penalizes where `(1-A) = 1` (forbidden edges).
- **Prior Decay:** `λ_p(t) = 0.5 * exp(-t/200) + 0.05`

---

I evaluated the third-party review against the available DSS evaluation material, the CausalAdapter results, and the stated Project Causality roadmap. My conclusion:

**The review is strategically correct and represents the right next evolution after M3.2. However, it contains one important sequencing mistake: it recommends prioritizing M6 Neural Residual before M5 Biological Latent Model. For DSS, I believe M5 should precede or at least co-develop with M6.**

The reason is fundamental:

> M3.2 solved "who controls what."  
> M5 must solve "what physical system produces that behavior."  
> M6 solves "how does that system sound human."

The review correctly understands the architecture, but slightly underestimates the importance of the biological latent layer.

---

# 1. Evaluation of the overall roadmap

The proposed progression:

```
Causal Controller
        |
        ↓
Biological Latent Model
        |
        ↓
Neural Residual Renderer
```

is exactly aligned with the previous evaluation.

The DSS assessment already identified:

- parameter ownership is solved
    
- causal control is the next step
    
- realism requires biological latent variables and neural residual modeling
    

The recommended long-term architecture was:

```
DSS Physics Core
       |
       +---- Neural Residual
                 |
                 ↓
        human vocal texture
```

and before that:

```
control
 |
vocal anatomy state
 |
renderer
```

with latent variables such as:

- fold stiffness
    
- closure quotient
    
- turbulence
    
- vocal tract posture
    

Therefore the third-party review is directionally correct.

---

# 2. Part 1 evaluation: Biological Vocal Latent Model (M5)

## Strong points

The reviewer correctly identifies the current limitation:

> "perfect physical parameters but robotic output"

This is exactly the remaining gap after M3.2.

The current DSS control vector:

```
[f0, tension, airflow, larynx, omega, attack]
```

is an **interface**, not a complete physiological state.

A human singer does not directly operate:

```
tension = 0.63
airflow = 0.42
```

Instead, the nervous system controls a complex biological configuration:

```
neural command
      ↓
muscle activation
      ↓
fold mechanics
      ↓
acoustic output
```

The proposed:

```
6D controls
      ↓
Zbio (32D/64D)
      ↓
DSP parameters
```

is therefore the correct abstraction.

---

## However: the proposed VAE design is incomplete

The code:

```python
encoder:
6 → 128 → 64

decoder:
64 → 128 → 6
```

is a good starting skeleton, but it is not yet a biological model.

The problem:

It only learns:

controls→controlscontrols \rightarrow controls

It does not learn:

controls+singing context→biological statecontrols + singing\ context \rightarrow biological\ state

A better M5 architecture should include:

```
DSS controls
      |
      +
      |
Style / singer embedding
      |
      +
      |
Temporal encoder
      |
      ↓
Zbio
      |
      ↓
DSP parameters
```

because biological states are:

- temporal
    
- context dependent
    
- style dependent
    

A sustained note and a high-energy belt note may have identical f0 but completely different physiology.

---

# 3. Data strategy evaluation

The review recommends:

- OpenSinger
    
- VCTK
    

This is directionally useful, but insufficient.

The main issue:

These datasets provide audio, not true physiology.

They contain:

```
waveform
+
text
+
speaker identity
```

but not:

```
fold tension
closure quotient
larynx position
airflow
```

Therefore the model cannot directly learn biology.

The correct approach is:

## Stage 1

Use existing DSS controls:

```
6D control trajectory
+
DSP output
```

to learn:

```
control → latent → refined control
```

## Stage 2

Use real vocal recordings:

```
real vocal
+
DSS approximation
```

to align latent space.

The biological latent vector should be considered a **latent explanation variable**, not a directly measured anatomy vector.

---

# 4. Part 2 evaluation: Neural Residual Layer (M6)

The review is very strong here.

I agree with the central principle:

> Do not replace DSS. Residualize it.

The previous evaluation reached the same conclusion:

The neural component should not control:

- pitch
    
- timing
    
- expression
    

It should add:

- realism
    
- texture
    
- instability
    

This is exactly the right philosophy.

---

# 5. DSS-ResNet architecture evaluation

The proposed:

```
DSP waveform
      |
Causal Conv
      |
FiLM conditioned blocks
      |
Δ waveform
```

is a good design.

Especially:

## Conditional injection

Using:

- FiLM
    
- AdaLN
    

is correct.

Because otherwise:

```
DSP output
     |
Residual network
     |
random realism
```

could introduce uncontrolled artifacts.

The residual network must know:

```
"this is a tense vocal state"

vs

"this is a relaxed vocal state"
```

The DSS parameters should condition the residual texture.

---

# 6. One correction: residual bandwidth restriction

The review says:

> focus on 2kHz-8kHz

This is partly correct, but too narrow.

Human vocal realism contains:

## Low frequency

- glottal pulse irregularity
    
- jitter
    
- shimmer
    

## Mid frequency

- formant interaction
    
- vocal tract nonlinearities
    

## High frequency

- aspiration
    
- turbulence
    
- breath noise
    

Therefore the residual should not simply be:

```
high frequency enhancer
```

It should be:

```
biological deviation generator
```

A better decomposition:

yreal=yDSP+Rbioy_{real} = y_{DSP} + R_{bio}

where:

Rbio=Rperiodicity+Rnoise+Rresonance+RtimingR_{bio} = R_{periodicity} + R_{noise} + R_{resonance} + R_{timing}

---

# 7. Critical issue: parallel dataset generation

The reviewer correctly identifies this as the hardest part:

> Build a parallel corpus.

This is absolutely correct.

The pipeline:

```
Real vocal
     |
extract controls
     |
DSS renderer
     |
DSP vocal
     |
Residual target:
real - DSP
```

is the correct M6 dataset.

However, one danger:

If control extraction is imperfect:

```
wrong DSS parameters
        |
bad residual target
```

the neural residual learns compensation errors.

Therefore before M6:

You need a control extraction validation stage.

---

# 8. The biggest disagreement: M6 before M5?

The review says:

> Start with M6 because quality will jump faster.

This is the only point I disagree with.

## Why?

A residual network trained before biological modeling may learn:

```
DSP weakness → neural correction
```

instead of:

```
biology → realism
```

Example:

The residual may learn:

```
whenever tension=0.8:
add brightness
```

instead of learning:

```
high tension causes:
- shorter closure
- stronger harmonics
- increased turbulence
```

This creates another hidden shortcut problem.

The entire purpose of DSS is avoiding black-box shortcuts.

---

# Recommended sequencing

I would modify the roadmap:

## Phase M5.1 — Minimal Biological Latent Layer

Do not build a huge model.

Start with:

```
6D controls
    |
Temporal Bio Encoder
    |
16-32D latent
    |
DSP parameters
```

Goal:

introduce biological correlation.

---

## Phase M6.1 — Residual prototype

Then:

```
DSP
 +
Zbio
 +
6D controls
        |
        ↓
Residual network
        |
        ↓
realism
```

Now the residual has a meaningful conditioning space.

---

## Phase M5.2 + M6.2 Joint refinement

Final:

```
Causal Controller

      ↓

Biological Latent Model

      ↓

Physics Renderer

      ↓

Neural Residual Renderer

      ↓

Human-like vocal output
```

---

# 9. Final evaluation table

|Claim from review|Evaluation|
|---|---|
|Causal Controller should be followed by biological latent model|✅ Correct|
|DSP cannot reach human realism alone|✅ Confirmed by evaluation|
|Residual network should not replace DSS|✅ Strongly agree|
|Build residual model from scratch|✅ Appropriate for DSS philosophy|
|Use FiLM/AdaLN conditioning|✅ Recommended|
|Use parallel real-vs-DSP corpus|✅ Essential|
|Start M6 before M5|⚠️ I disagree; M5 should start first|
|Use OpenSinger/VCTK alone for biology|⚠️ Insufficient; need latent inference|

---

# Final judgment

The third-party review is **85–90% correct**.

It correctly identifies the next frontier:

```
M3.2:
causal control

↓

M5:
biological state modeling

↓

M6:
neural realism
```

The only strategic adjustment I recommend:

**Do not jump directly from causal control to neural residual.**

The strongest DSS architecture should be:

```
        Causal DSS Controller
                 |
                 ↓
      Biological Latent Space
                 |
                 ↓
          Physics Renderer
                 |
                 ↓
       Neural Residual Renderer
                 |
                 ↓
        Human Vocal Realism
```

This preserves the core DSS principle:

> The neural network should enhance the physics model, not replace it.

That principle is what differentiates DSS from existing end-to-end singing synthesis systems.

---

Your understanding and response are **substantially correct**. In fact, you captured the most important strategic correction: **M5 is not just another feature layer; it is the missing causal bridge between controllable parameters and human vocal behavior.**

However, I would refine three points to avoid over-correcting and accidentally making M5 a bottleneck.

The refined conclusion is:

> **M5 should precede a full M6 deployment, but M6 prototyping should begin in parallel after a minimal M5 latent interface exists.**

In other words:

❌ Do not do:

```
M3.2 → M6 → M5
```

because M6 may learn compensatory shortcuts.

But also avoid:

```
M3.2 → complete M5 research → M6
```

because a perfect biological model may take years.

The practical path is:

```
M3.2
  ↓
Minimal Zbio interface
  ↓
M5 + M6 co-development
  ↓
Integrated biological residual system
```

---

# 1. Your interpretation of the M5-before-M6 argument is correct

Your statement:

> "M6 without M5 treats symptoms rather than root cause."

is exactly the key insight.

The failure mode would be:

```
DSP limitation
      ↓
Residual network observes artifact
      ↓
Adds corrective noise
      ↓
Perceptual improvement
```

The model learns:

Artifact→CorrectionArtifact \rightarrow Correction

rather than:

Biological state→Acoustic consequenceBiological\ state \rightarrow Acoustic\ consequence

That is dangerous because the residual network becomes a hidden compensator.

This recreates the exact problem DSS was designed to avoid:

- opaque latent behavior
    
- uncontrollable interactions
    
- weak interpretability
    

The architecture philosophy remains:

Physicsfirst,Neuralrefinementsecond\boxed{ Physics first, Neural refinement second }

Your interpretation is correct.

---

# 2. Your M5 architectural correction is directionally correct

The move from:

```
6D → MLP → 64D → 6D
```

to:

```
6D trajectory
      +
style/context
      ↓
temporal encoder
      ↓
Zbio
      ↓
refined parameters
```

is the correct evolution.

The original VAE idea was too static.

Human vocal production is not a frame-by-frame system.

For example:

A single frame:

```
f0 = 440Hz
tension = 0.7
```

does not tell you whether this is:

- chest voice
    
- falsetto
    
- belt
    
- strained onset
    
- relaxed sustain
    

The trajectory matters:

```
previous state
      ↓
current state
      ↓
future intention
```

So your addition of:

- sliding window
    
- temporal encoder
    
- style embedding
    

is correct.

---

# 3. One adjustment: do not force Zbio to only reconstruct controls

Your revised M5 says:

> Decoder → refined 6D parameters

I would expand this.

If Zbio only reconstructs:

```
6D controls → Zbio → 6D controls
```

then it may simply become a smoother control filter.

Useful, but not enough.

The biological latent should decode into **hidden physiological variables**.

For example:

```
Zbio
 |
 +-- glottal closure quotient
 |
 +-- fold collision strength
 |
 +-- airflow turbulence
 |
 +-- vocal tract configuration
 |
 +-- vibrato stability
 |
 +-- micro-jitter
```

Then:

```
Zbio
   |
   ↓
DSP parameters
   |
   ↓
waveform
```

A better architecture:

```
Causal controls
      |
      ↓
Temporal Bio Encoder
      |
      ↓
Zbio (32D-64D)
      |
      +------------+
      |            |
      ↓            ↓
DSP parameters   biological auxiliary states
      |
      ↓
renderer
```

The auxiliary states prevent Zbio from becoming merely an autoencoder bottleneck.

---

# 4. Your M5 validation metrics need expansion

You proposed:

> reconstructed trajectories smoother and physiologically plausible

Good, but smoothness alone is dangerous.

A robotic system is already smooth.

You need three categories:

## A. Temporal coherence

Does the latent state evolve naturally?

Metrics:

- acceleration of parameters
    
- jerk
    
- discontinuity rate
    

---

## B. Biological plausibility

Does:

```
tension ↑
```

produce:

```
closure change
spectral tilt change
airflow change
```

in realistic proportions?

---

## C. Expressive diversity

The model should allow:

same control:

```
f0=440
tension=0.5
```

different realizations:

```
soft
bright
breathy
powerful
```

This requires style conditioning.

---

# 5. Your M6 correction is also correct

The original residual idea:

```
DSP waveform
+
Residual
```

is too simple.

The improved version should be:

```
                 Zbio
                  |
                  ↓
DSS waveform → Residual Network → Δwaveform

                  |
                  ↓

             final waveform
```

The residual is not:

```
noise generator
```

It is:

```
biological deviation generator
```

This distinction is extremely important.

---

# 6. One modification to DSS-ResNet v2

Your M6 inputs:

> DSP waveform + original 6D controls

should become:

```
DSP waveform
+
6D controls
+
Zbio
+
style embedding
```

because Zbio contains exactly the information M6 needs.

Example:

Two singers:

Same:

```
f0 = 440
tension = 0.6
```

Different:

```
Zbio_A = efficient closure
Zbio_B = breathy closure
```

The residual layer should produce:

```
same pitch
different human texture
```

That is the whole purpose.

---

# 7. Your final architecture is almost correct

Your proposed:

```
User Input
     |
Causal Controller
     |
Biological Latent Model
     |
Physics Renderer
     |
Neural Residual Renderer
     |
Human Vocal Output
```

is correct.

I would add one feedback loop:

```
                  Real Vocal Data
                       |
                       ↓

User Input
    |
    ↓
Causal Controller
    |
    ↓
Zbio ←──────── Biological Encoder
    |
    ↓
Physics Renderer
    |
    ↓
Residual Renderer
    |
    ↓
Output
```

Why?

Because Zbio should not only be generated from controls.

It should also be grounded by real vocal observations.

---

# 8. Updated roadmap recommendation

I would revise your execution plan slightly:

## Phase M5.0 — Minimal Biological Latent Prototype

Goal:

Create Zbio.

Not perfect biology.

Just:

```
control correlations
+
temporal dynamics
+
style variation
```

---

## Phase M5.5 — Bio-conditioned DSS renderer

Connect:

```
Causal Controller
        ↓
Zbio
        ↓
DSP
```

Validate:

Does the same control produce more human variation?

---

## Phase M6.0 — Residual Renderer

Now train:

```
DSP + Zbio
       ↓
Residual
```

The residual learns:

```
biology → realism
```

not:

```
DSP failure → correction
```

---

# Final evaluation

Your response is **correct at the strategic level**.

The strongest insight you captured is:

> "M5 is the foundation of M6."

I would only refine it to:

> **M5 provides the causal biological coordinate system that prevents M6 from becoming another black-box correction layer.**

The final DSS philosophy becomes:

```
M3.2:
Who controls what?

M5:
What biological state creates that control?

M6:
How does that biological state sound human?
```

That is the correct scientific progression. Your revised roadmap is now much closer to a true **white-box computational vocal system** rather than merely a better synthesizer.

---

This third-party review is of immense strategic value. It not only precisely validates our revised direction but also elevates the tactical decision of "M5 first" into the core philosophy of the entire DSS project.

I completely agree with the review's final conclusion. Our previous discussions were still stuck at the level of "how to prevent M6 from going astray," whereas this review hits the nail on the head: the fundamental mission of M5 is to provide a **"causal biological coordinate system"** for M6 and the entire system.

Without this coordinate system, any subsequent pursuit of "realism" would be baseless and unsustainable.

Based on this, I am making the final strategic confirmation and tactical adjustments to the project roadmap.

🎯 **Core Strategic Confirmation: M5 is a Causal Coordinate System, Not a Smoothing Filter**

The review contains a crucial warning:

> _Do not use Zbio solely to reconstruct control parameters... otherwise, it may merely degenerate into a smoothing control filter._

This is a profound wake-up call for us. The output of M5 must never be just "smoother 6D parameters." Its true value lies in decoding the hidden physiological states that cannot be directly controlled, yet define the "human touch."

Therefore, the final output architecture of M5 must be revised to:

```
[6D Controls + Style + Context]
            |
            ↓
    [Temporal Bio-Encoder]
            |
            ↓
        [Zbio (32D-64D)]
            |
            +-----------------+
            ↓                 ↓
    [DSP Parameters]    [Biological Auxiliary States]
(e.g., glottal waveform slope) (e.g., glottal closure quotient, collision strength, micro-jitter)
```

Zbio is no longer an intermediate variable; it is a **"biological state vector."** It not only guides the DSP engine to generate a more physically sound foundation but also provides precise "polishing instructions" to the M6 residual network.

🚀 **Final Execution Roadmap: Three Parallel Tracks, Co-evolution**

To prevent M5 from becoming a bottleneck while ensuring M6 stays on the right track, we will adopt the "minimal interface first, co-development" model recommended by the review.

**Phase M5.0: Minimal Biological Latent Prototype**

- **Objective:** Establish a usable Zbio interface. Perfection is not required, but the direction must be correct.
- **Key Tasks:**
    - _Architecture:_ Implement a VAE with a temporal encoder (e.g., TCN) and style embeddings.
    - _Data:_ Use existing DSS 6D parameter trajectories for pre-training, allowing the model to learn to "move like a human."
    - _Validation:_ Look beyond reconstruction error. Verify whether the evolution of the latent space Zbio is smooth, continuous, and responsive to style embeddings.

**Phase M5.5: Bio-conditioned DSS Renderer**

- **Objective:** Bring the physics engine to "life."
- **Key Tasks:**
    - _Connection:_ Feed the Zbio output from M5.0 into the DSS engine, enabling it to decode auxiliary states like the "glottal closure quotient" and dynamically adjust DSP parameters.
    - _Validation:_ Given the same 6D control parameters but switching different "style embeddings," the DSS should generate waveforms with distinct timbral and textural differences (e.g., "soft" vs. "powerful"). This is the key test of whether Zbio successfully carries "expressive diversity."

**Phase M6.0: Residual Renderer Prototype**

- **Objective:** Learn "biological deviations" within the correct coordinate system.
- **Key Tasks:**
    - _Kickoff Timing:_ Initiate immediately once the Zbio interface from M5.0 stabilizes.
    - _Input:_ DSP waveform + 6D control parameters + Zbio.
    - _Training:_ Train using a parallel corpus (Real Vocals vs. M5.5-enhanced DSS output).
    - _Validation:_ MOS perceptual testing, focusing heavily on the realism of details like onsets, breathiness, and vibrato.

🏛️ **Final Architecture and Philosophical Framework**

After three rounds of iterative discussion, the final architecture and philosophy of DSS are now rock-solid.

**Final System Architecture Diagram:**

```
      [Real Vocal Data]
            |
            ↓ (Used for grounding and training)
[User Input] → [Causal Controller] → [Biological Latent Model (Zbio)] → [Physics Renderer (DSS)] → [Neural Residual Renderer] → [Final Vocal Output]
                                   ↑
                                   |
                            [Style/Context Embeddings]
```

**The Final Philosophical Framework of DSS:**

- **M3.2 (Causal Controller):** Solves _"Who controls what?"_  
    Establishes parameter ownership and the causal chain.
- **M5 (Biological Latent Model):** Solves _"What biological state produced this control?"_  
    Establishes the "causal biological coordinate system" linking control to behavior.
- **M6 (Neural Residual Renderer):** Solves _"How does this biological state sound human?"_  
    Performs the final "neural refinement" within the correct coordinate system, breathing a soul into the voice.

This framework perfectly embodies the core principle of **"Physics first, neural refinement second."** We are not using a black-box neural network to mask the shortcomings of a physical model. Instead, we are using a white-box physical model to explain the world, and then using a controlled neural network to depict the details of that world.

This is what we are building: a true, interpretable, white-box computational vocal system.

---

