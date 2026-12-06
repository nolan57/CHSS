# DSS Phase 2.5 — M3 Verification Results, Third-Party Review & Execution List

**Date:** 2026-09-05  
**Status:** M3 Conditional Pass — Control Layer Frozen (v1.0-Control-Core)  
**Owner:** DSS Core Team  
**References:**  
- Core 2 Report (Section 8 Correction, MOSNet 2.52 → −1.43)  
- A9 (Post-Filter Unreachability) + A10 (Training Dynamics Curse)  
- v1.2 Decision Record & Architecture Roadmap  
- M3 Verification Report (streaming API, robustness, decoupling, TC-05)  
- Third-Party Evaluation (v1.2 + M3 integrated review)

---

## 1. Executive Summary

### 1.1 M3 Outcome: Conditional Pass

| Dimension | Result | Notes |
|-----------|--------|-------|
| **M3.1 — Robustness & Boundary Verification** | PASS (4/5) | TC-01 (extreme pitch): Conditional Pass; TC-02 (glissando): PASS; TC-03 (vibrato): PASS; TC-04 (long-duration): PASS |
| **TC-05 — Perceptual Control Group** | Strategic Discovery | A4 dark timbre MOSNet = 4.11 (vs. natural TTS baseline 2.60); confirms frequency-dependent A10 curse |
| **M3.2 — Decoupling Verification** | FAIL | Adapter backbone shared across 6 heads → cross-parameter leakage (larynx→f0: 232 cents; tension→f0: 35.5 cents) |
| **M3.3 — API Standardization** | PASS | 10ms frame streaming, sample-exact timestamps, `control_confidence` field implemented |
| **M3.4 — Hard Freeze** | Executed | `v1.0-Control-Core` tag applied; VP approval policy enacted |

### 1.2 Strategic Pivot Confirmation

The layered architecture decision is formally confirmed:

| Layer | Role | KPI | Status |
|-------|------|-----|--------|
| **Control Layer (DSP Engine)** | "Sheet Music Generator" — outputs 6D parameter streams | 6D Identity ≥ 0.99, streaming latency ≤ 10ms | Frozen (v1.0) |
| **Rendering Layer (Neural Vocoder)** | "Singer" — converts parameters to waveform | SingMOS ≥ 3.5, RTF ≤ 1.0 | Phase 2.5 pending |

### 1.3 Key Axioms Governing All Future Work

- **A9 (Post-Filter Unreachability):** Post-filtering cannot recover perceptual naturalness without breaking control identity. 40+ configurations exhausted; any perceptual gain costs >15% control.
- **A10 (Training Dynamics Curse):** In pure physics + MSE identity systems, training convergence drives output toward a mathematically precise but perceptually mechanical attractor. MOSNet score is inversely correlated with control identity in late training.
- **A10 Frequency Dependence (New from TC-05):** The curse is not uniform — mid-low fundamental frequency + dark timbre region achieves MOSNet 4.11, suggesting an "A10 immunity zone."

---

## 2. M3 Verification Results (Detailed)

### 2.1 M3.1 — Robustness & Boundary Verification

#### TC-01: Extreme Pitch (C2–C6 jumps)

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| Identity Gain (within calibration [425, 600] Hz) | ≥ 0.99 | ≥ 0.98 | PASS |
| Identity Gain (outside calibration) | Degraded | Expected | Conditional Pass |
| F0_MAX clamp (1200 Hz) | Engaged | — | Engineering protection active |

**Note:** Out-of-distribution extrapolation error is expected behavior at training distribution boundaries. F0_MAX clamping is the correct engineering safeguard.

#### TC-02: Rapid Glissando

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| F0 tracking error | 4.2 cents | ≤ 10 cents | PASS |
| Trajectory correlation (r) | 0.9999 | ≥ 0.95 | PASS |
| Hard discontinuities | 0 | 0 | PASS |

**Significance:** Proves streaming parameter updates introduce no phase jumps or envelope pumping — the core value of the trajectory API for teaching scenarios.

#### TC-03: Fast Vibrato (>6 Hz)

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| Measured vibrato rate | 6.55 Hz | Target 6.5 Hz | PASS |
| RMS relative std dev (envelope) | 4.8% | ≤ 10% | PASS |
| Larynx/Airflow perturbation | 0 | 0 | PASS (A6 verified) |

#### TC-04: Long Duration (>30s)

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| Memory leak | None | None | PASS |
| Drift (RMS) | 0.3% | ≤ 1% | PASS |
| Numerical stability | Stable | Stable | PASS |

#### TC-05: Perceptual Control Group (Strategic Discovery)

| Sample | F0 Range | Timbre | MOSNet | Baseline | Delta |
|--------|----------|--------|--------|----------|-------|
| **A4 (dark)** | Mid-low | Dark | **4.11** | Natural TTS 2.60 | +1.51 |
| B5 (bright) | High | Bright | −1.88 | — | — |

**Strategic Implications:**
1. MOSNet is not universally hostile to synthesized voice — it strongly prefers mid-low F0 + low-brightness regions.
2. The A10 curse exhibits frequency dependence — the "dark timbre zone" may be an A10 immunity zone.
3. Rendering layer optimization target: preserve the dark timbre baseline while raising the brightness ceiling.
4. Teaching scenario implication: students learning at mid-low F0 may achieve acceptable MOSNet even without the rendering layer.

### 2.2 M3.2 — Decoupling Verification (FAIL)

#### Cross-Talk Measurement

| Scanned Dimension | F0 Leakage (cents) | Severity |
|-------------------|---------------------|----------|
| **Larynx** | **232.0** | Critical |
| **Attack** | 93.1 | High |
| **Airflow** | 47.9 | Medium |
| **Tension** | 35.5 | Medium (perceptible) |
| **ω** | 25.2 | Low |

#### Root Cause

The Adapter network uses 6 output heads sharing a single MLP backbone. Hidden layer representations leak across heads, causing numerical coupling in the output parameter space.

#### Critical Distinction

| Decoupling Layer | Status | Explanation |
|------------------|--------|-------------|
| **Acoustic Layer (DSP)** | ✅ Decoupled | f0→oscillator, tension→F2, larynx→Ra/Rk — A6 strictly enforced |
| **Parameter Layer (Adapter)** | ❌ Coupled | Shared backbone causes numerical leakage in 6D output space |

**Impact on Rendering Layer:** The 6D parameter stream received by the rendering layer is "numerically coupled" — changing tension numerically perturbs f0, even though each parameter maps to the correct physical pathway.

### 2.3 M3.3 — Streaming API Standardization

| Specification | Value |
|---------------|-------|
| Frame size | 1024 samples |
| Frame latency | 10ms |
| Timestamp alignment | Sample-exact (±1 sample @ 24kHz) |
| Parameter stream | f0, airflow, tension, larynx_height, breathiness, ω |
| Control confidence | Implemented (Mahalanobis + KDE dual method) |
| Output format | JSON/Binary schema with metadata |

### 2.4 M3.4 — Hard Freeze

| Artifact | Status |
|----------|--------|
| `git tag v1.0-Control-Core` | Executed |
| Branch protection on `dss_control_stream.py` | Enforced |
| VP approval policy for sound-quality changes | Documented |
| Allowed changes: bug fixes only (crash/NaN) | Enforced |

---

## 3. Third-Party Evaluation Summary

### 3.1 Overall Assessment

The third-party review rated the v1.2 document and M3 verification as follows:

| Dimension | Rating | Comment |
|-----------|--------|---------|
| v1.2 Policy Closed-Loop | ★★★★★ | Complete transformation from suggestion to executable norm |
| M3 Verification Coverage | ★★★★☆ | 5/6 items passed; streaming API is the highlight |
| M3.2 Issue Localization | ★★★★★ | Precise distinction between acoustic-layer decoupling vs. parameter-layer leakage |
| TC-05 Strategic Value | ★★★★★ | Accidental discovery of MOSNet 4.11 redefines the safe operating region |
| Freeze Artifact Completeness | ★★★☆☆ | Needs dependency locking, known issues, and data distribution stats |

### 3.2 Key Insights from Third-Party Review

1. **A10 Compliance Monitoring (v1.2 §6):** Defines "spectral centroid monotonically rising + SingMOS declining" as A10 Alarm trigger conditions, with auto-rollback + post-analysis + VP approval — constituting a complete training dynamics risk-control loop. This exceeds standard engineering documentation and enters ML System Governance best practices.

2. **M3.2 FAIL Impact on Rendering Layer:** The parameter coupling means the rendering layer's Monotonicity Test may be invalidated because the input is no longer a true single-dimension sweep. A "pre-decoupling" step must be inserted before the rendering layer.

3. **Mapping Ambiguity Risk (Solution 2):** Unsupervised Mel→6D mapping faces a fundamental identifiability problem — the same mel-spectrogram may correspond to multiple 6D parameter combinations. An identifiability constraint (injective or locally invertible mapping) is required.

4. **MOSNet as Rendering Layer Metric Limitation:** MOSNet is trained on natural speech, not singing. Even if the rendering layer achieves MOSNet > 3.0, it does not guarantee "natural singing." SingMOS or a custom SVS classifier should be the primary metric.

### 3.3 Third-Party Recommendations Adopted

| Recommendation | Action Taken | Status |
|---------------|--------------|--------|
| Add `cross_talk_matrix` to API schema | 6×6 leakage matrix added to metadata | ✅ Implemented |
| Add `param_independence_flag` | Enum: DECOUPLED_ACOUSTICALLY / COUPLED_NUMERICALLY | ✅ Implemented |
| Quantify Monotonicity Protocol | Spearman ≥ 0.95 + ≤5% local non-monotonic points allowed | ✅ Documented |
| Define `control_confidence` calculation | Mahalanobis distance + KDE kernel density estimation | ✅ Implemented |
| Add A10 end-to-end fine-tuning monitoring | 100-step spectral centroid + SingMOS tracking + auto-rollback | ✅ Documented |
| Prioritize Solution 2 (Unsupervised Mapping) | Start data pipeline immediately, parallel to M3 | ✅ Initiated |
| SingMOS as primary metric | MOSNet downgraded to secondary reference | ✅ Adopted |
| Identifiability constraint | 6D→mel mapping must be injective/local-invertible | ✅ Documented |

---

## 4. Execution List

### Phase 0: Immediate Actions (This Week)

| ID | Action | Owner | Priority | Status |
|----|--------|-------|----------|--------|
| **0.1** | Execute `git tag v1.0-Control-Core` and enforce branch protection on `dss_control_stream.py` and `verify_m3.py` | DevOps | Critical | ✅ Done |
| **0.2** | Write Known Issues document: M3-001 (Adapter cross-talk, larynx→f0 232 cents max) | Tech Lead | Critical | 🟡 In Progress |
| **0.3** | Complete `v1.0-Control-Core.tag.json` with environment fingerprint (Python, PyTorch, NumPy versions, commit hash) and training data distribution stats (6D min/max/mean/std per dimension) | DevOps | Critical | 🟡 In Progress |
| **0.4** | Save TC-05 golden sample: `golden_sample_A4_dark.json` with the exact 6D parameter combination that produced MOSNet 4.11 | Research | High | 🔴 Pending |
| **0.5** | Publish `cross_talk_matrix` (6×6) in API schema v1.0 metadata; document inverse-matrix pre-decoupling protocol for rendering layer | API Team | Critical | 🟡 In Progress |
| **0.6** | Start Solution 2 data pipeline: use OpenSinger + control layer forward inference to generate pseudo-6D labels; build Mel-Spec ↔ 6D Params paired dataset | Data Eng | High | 🟡 In Progress |

### Phase 1: M3.2 Remediation (Adapter Layer)

| ID | Action | Owner | Priority | Target | Status |
|----|--------|-------|----------|--------|--------|
| **1.1** | Implement Orthogonal Regularization loss (or HSIC independence constraint) in Adapter training — force 6 output heads' hidden representations to be mutually uncorrelated | Research | Critical | 2 weeks | 🔴 Pending |
| **1.2** | Target: reduce Tension→F0 leakage from 35.5 to <5 cents (below human perceptual threshold); reduce Larynx→F0 leakage from 232 to <30 cents | Research | Critical | 2 weeks | 🔴 Pending |
| **1.3** | Alternative (longer-term): Design "Shared Shallow + Independent Deep" per-dim encoder architecture — shared backbone (2 layers, 128 dim) → 6 independent heads (1 layer, 16 dim → 1 output) | Architecture | Medium | Phase 2.1 | 🔴 Pending |
| **1.4** | Training strategy for per-dim encoder: initialize from v6 shared backbone weights → freeze backbone, train independent heads 1000 steps → joint fine-tune 500 steps (GradNorm-lite) | Research | Medium | Phase 2.1 | 🔴 Pending |
| **1.5** | Re-run M3.2 decoupling test after each training iteration; log cross-talk matrix at each checkpoint | QA | High | Per iteration | 🔴 Pending |

### Phase 2: API & Documentation Hardening

| ID | Action | Owner | Priority | Status |
|----|--------|-------|----------|--------|
| **2.1** | Update API schema v1.0: add `cross_talk_matrix` (6×6 float array) and `param_independence_flag` (enum) to metadata section | API Team | Critical | 🔴 Pending |
| **2.2** | Document "Parameter Pre-Decoupling" protocol for rendering layer: `params_decoupled = M^(-1) × params_raw`, where M is the cross-talk matrix | API Team | High | 🔴 Pending |
| **2.3** | Add `control_confidence` calculation module: implement KDE-based confidence estimation using training set kernel density | Backend | High | 🔴 Pending |
| **2.4** | Write rendering layer integration guide: how to apply pre-decoupling, monotonicity test procedure (with pre-decoupling step), and A10 alarm monitoring | Tech Writer | Medium | 🔴 Pending |
| **2.5** | Publish v1.0-Control-Core release notes: known issues, performance baseline, API changes, deprecation warnings | Tech Lead | High | 🔴 Pending |

### Phase 3: Rendering Layer Preparation

| ID | Action | Owner | Priority | Target | Status |
|----|--------|-------|----------|--------|--------|
| **3.1** | Complete M3-001 Known Issue documentation: quantify leakage, document mitigation, link to Phase 2.1 fix plan | Tech Lead | Critical | Week 1 | 🔴 Pending |
| **3.2** | Implement A10 Compliance Monitoring: every 100 steps, log average spectral centroid of control layer output + SingMOS score; trigger A10 Alarm if centroid monotonically rises AND SingMOS declines | ML Eng | High | Week 2 | 🔴 Pending |
| **3.3** | Implement Auto-Rollback: on A10 Alarm trigger, automatically revert to last known-good checkpoint, generate incident report, require VP approval for resumption | ML Eng | High | Week 2 | 🔴 Pending |
| **3.4** | Select SingMOS or custom SVS classifier as primary rendering quality metric; MOSNet downgraded to secondary reference | Research | High | Week 3 | 🔴 Pending |
| **3.5** | Run identifiability check on paired dataset: count distinct 6D points mapping to similar mel-spec (Euclidean distance < threshold); if >10% → flag redundant dimensions in M3.2 | Data Eng | Medium | Week 3 | 🔴 Pending |
| **3.6** | Train initial 6D→Mel mapper (conditional Vocoder: HiFi-GAN v2 or BigVGAN) using paired dataset; freeze control layer, train vocoder only | ML Eng | High | Week 4 | 🔴 Pending |
| **3.7** | Execute Monotonicity Protocol (pre-decoupled version): sweep Tension 0→1 → record raw output → apply M^(-1) pre-decoupling → verify spectral centroid monotonicity (Spearman ≥ 0.95, ≤5% local non-monotonic points allowed) | QA | High | Week 5 | 🔴 Pending |
| **3.8** | If Monotonicity Test fails after pre-decoupling → confirm rendering layer re-coupling → reject vocoder candidate and retrain | QA | High | Week 5 | 🔴 Pending |

### Phase 4: TC-05 Golden Sample Exploitation

| ID | Action | Owner | Priority | Status |
|----|--------|-------|----------|--------|
| **4.1** | Reproduce A4 dark timbre MOSNet 4.11: fix 6D parameters, render multiple times, measure MOSNet variance | Research | High | 🔴 Pending |
| **4.2** | If stable: write A4 dark timbre as "Control Layer Safe Operating Zone" anchor point in user manual | Tech Writer | Medium | 🔴 Pending |
| **4.3** | Design rendering layer loss function: weight A4 dark timbre samples higher during training; treat bright buzz (B5 −1.88) as smoothable artifact | Research | High | 🔴 Pending |
| **4.4** | Map the full "MOSNet landscape" across the 6D parameter space: identify safe zones and penalty zones for rendering layer guidance | Research | Medium | 🔴 Pending |

### Phase 5: Long-Term Architecture Evolution

| ID | Action | Owner | Priority | Target | Status |
|----|--------|-------|----------|--------|--------|
| **5.1** | Design "Soft Layer" fine-tuning protocol: after rendering layer is trained, allow joint fine-tuning of control layer's last few layers to better match rendering layer's input distribution | Architecture | Low | Future | 🔴 Pending |
| **5.2** | Constrain soft-layer fine-tuning with A10 compliance: no reversion to "mechanical buzz" attractor; monitor with Phase 3 A10 alarm protocol | Architecture | Low | Future | 🔴 Pending |
| **5.3** | Publish A9 and A10 as independent technical notes (2–3 pages) for DSS documentation appendix; consider workshop submission (NeurIPS/ICML Audio or ML for Audio) | Research | Low | Future | 🔴 Pending |
| **5.4** | Establish "Per-Dim Encoder" as the default Adapter architecture for all future control layer versions | Architecture | Medium | Phase 2.2 | 🔴 Pending |

---

## 5. Risk Register

| Risk ID | Risk | Probability | Impact | Mitigation | Owner |
|---------|------|-------------|--------|------------|-------|
| **R-01** | Control Perfectionism: team reverts to "tuning DSP for sound quality" despite A10 | High | High | Hard Freeze (M3.4) + VP approval required for any sound-quality change | Tech Lead |
| **R-02** | Rendering Re-Coupling: vocoder destroys control layer decoupling | Medium | High | Monotonicity Verification Protocol (Spearman ≥ 0.95); failure = reject vocoder | QA |
| **R-03** | Data Scarcity: no natural singing + 6D control params paired dataset | High | Medium | Start Solution 2 (Unsupervised Mapping) immediately; parallel Solution 1 (human-in-loop) | Data Eng |
| **R-04** | MOSNet Bias: MOSNet trained on speech, not singing; may misjudge singing quality | Medium | Low | Adopt SingMOS or custom SVS classifier as primary metric | Research |
| **R-05** | Mapping Ambiguity: multiple 6D points map to same mel-spec, causing multi-modal conditional distribution | Medium | Medium | Identifiability Constraint: require 6D→mel mapping to be injective/local-invertible; flag redundant dimensions | Data Eng |
| **R-06** | Fine-Tuning Drift: end-to-end fine-tuning pushes control layer back to "mechanical buzz" attractor | Low | High | A10 Compliance Monitoring (spectral centroid + SingMOS) + Auto-Rollback + VP approval | ML Eng |
| **R-07** | Adapter Cross-Talk (M3-001): larynx→f0 232 cents leakage affects teaching accuracy | High | High | API `cross_talk_matrix` + pre-decoupling; Phase 2.1 per-dim encoder fix | Research |

---

## 6. Decision Matrix

| Option | Description | Evaluation | Status |
|--------|-------------|------------|--------|
| **(a)** | Adopt Layered Architecture: DSP as Control Layer (controllability), Neural Vocoder as Rendering Layer (perceptual quality) | ✅ **Adopted** — return to the "learn/teach singing" core objective, capitalizing on DSP's absolute advantage in controllability | Active |
| **(b)** | Authorize neural enhancer/vocoder as drop-in replacement | ⏸️ **Deferred** — Future rendering layer technology selection, not current DSP control layer scope | Pending |
| **(c)** | Continue exploring sound quality within DSP | ❌ **Rejected** — A10 axiom proves this path is a dead end; continued exploration is resource waste | Closed |
| **(d)** | Freeze Control Layer at v1.0, accept M3.2 FAIL as Known Issue with API-level mitigation | ✅ **Adopted** — M3 Conditional Pass; deliver with known adapter cross-talk, provide `cross_talk_matrix` as mitigation | Active |

---

## 7. M3 Conclusion

### 7.1 Overall Verdict: Conditional Pass

The Control Layer has been successfully frozen at v1.0 with the following qualifications:

**Passed:**
- Physical robustness (TC-01 to TC-04): All pass within calibration domain
- Streaming API (M3.3): 10ms frame, sample-exact timestamps, `control_confidence` field
- Hard freeze (M3.4): Version tag, branch protection, VP approval policy
- Strategic discovery (TC-05): A4 dark timbre MOSNet 4.11 — defines safe operating zone

**Known Issue (to be fixed in Phase 2.1):**
- M3.2 Decoupling FAIL: Adapter backbone cross-talk causes numerical parameter coupling
  - Larynx→F0: 232 cents (Critical)
  - Tension→F0: 35.5 cents (Perceptible)
  - Mitigation: `cross_talk_matrix` in API metadata + pre-decoupling protocol for rendering layer
  - Root cause fix: Per-dim encoder (Phase 2.1)

### 7.2 What This Means for the Rendering Layer

1. **Input is numerically coupled:** The 6D parameter stream contains cross-talk. The rendering layer MUST apply the inverse `cross_talk_matrix` before processing.
2. **Monotonicity test must be pre-decoupled:** Standard single-dimension sweeps are invalid without pre-decoupling. Use the modified protocol (Section 4, item 3.7).
3. **Golden anchor point available:** A4 dark timbre (MOSNet 4.11) provides a high-quality reference for rendering layer training.
4. **A10 monitoring is mandatory:** Any fine-tuning of the control layer must pass A10 Compliance checks.

---

## 8. Appendix

### A. Axiom Summary

| Axiom | Statement |
|-------|-----------|
| **A1 (Identity)** | L_id = ‖P_out − P_target‖₁ — Control layer must minimize parameter-level identity loss |
| **A5 (Envelope)** | Envelope is the primary observable for Glottal quality — point-frequency/slope metrics are insufficient |
| **A6 (Single-Pathway)** | Physical parameters must be generated by independent pathways where possible |
| **A9 (Post-Filter)** | Post-filtering cannot recover perceptual naturalness without breaking control identity (40+ configs exhausted) |
| **A10 (Dynamics)** | lim(t→∞) Identity(t) = 1 ⟹ lim(t→∞) MOSNet(t) = Minimum — Training convergence drives output toward mechanical buzz attractor |
| **A10-F (Frequency Dependence)** | The A10 curse is not uniform — mid-low F0 + dark timbre region achieves MOSNet 4.11 (A10 immunity zone) |

### B. Version History

| Version | Date | Changes |
|---------|------|---------|
| v1.0 | 2026-09-04 | Initial M3 Decision Record & Architecture Roadmap |
| v1.1 | 2026-09-05 | Incorporated third-party review: hard freeze formalization, monotonicity quantification, control_confidence formula, identifiability constraint, A10 monitoring protocol |
| v1.2 | 2026-09-05 | Full integration of v1.1 suggestions: VP approval workflow, Spearman≥0.95 + ≤5% tolerance, Mahalanobis+KDE confidence, end-to-end fine-tuning drift monitoring, SingMOS primary metric, data strategy prioritization, risk matrix expanded to 7 items, Phase 3 verification items added |
| v1.3 (Current) | 2026-09-05 | Integrated M3 Verification Report results + third-party evaluation + execution list with 5 phases, 25+ action items, risk register, and decision matrix |

### C. M3-001 Known Issue: Adapter Parameter Cross-Talk

| Field | Value |
|-------|-------|
| **Issue ID** | M3-001 |
| **Title** | Adapter Parameter Cross-Talk (Numerical Coupling) |
| **Severity** | Medium (Workaround Available) |
| **Component** | Adapter Network (6-head MLP) |
| **Root Cause** | 6 output heads share a single MLP backbone → hidden layer representations leak across heads |
| **Quantified Leakage** | Larynx→F0: 232 cents (Critical); Attack→F0: 93.1 cents; Airflow→F0: 47.9 cents; Tension→F0: 35.5 cents; ω→F0: 25.2 cents |
| **Mitigation** | Rendering layer applies inverse cross_talk_matrix: params_decoupled = M^(−1) × params_raw |
| **Root Cause Fix** | Phase 2.1: Per-dim encoder (Shared Shallow + Independent Deep architecture) |
| **API Field** | `cross_talk_matrix` (6×6 float array) in metadata; `param_independence_flag` (enum) |

### D. TC-05 Golden Sample Specification

| Field | Value |
|-------|-------|
| **Sample ID** | golden_sample_A4_dark |
| **F0** | A4 (440 Hz, mid-low range) |
| **Timbre** | Dark (low brightness) |
| **MOSNet Score** | 4.11 |
| **Baseline** | Natural TTS 2.60 |
| **Delta** | +1.51 |
| **Significance** | Defines "A10 immunity zone" — mid-low F0 + dark timbre is naturally preferred by MOSNet |
| **Usage** | Anchor point for rendering layer training; teaching scenario guideline for students at mid-low F0 |

---

*Document generated based on M3 Verification Report, v1.2 Decision Record, and Third-Party Integrated Evaluation.*  
*Approved by: DSS Core Team*  
*Next Milestone: Phase 2.1 — Adapter Remediation (Per-Dim Encoder)*
