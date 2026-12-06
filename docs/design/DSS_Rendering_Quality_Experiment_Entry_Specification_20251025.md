# Rendering Quality Experiment Entry Specification

**Document ID:** DSS-SPEC-RQ-001

**Version:** 1.0

**Status:** Active

**Publication Date:** 2026-10-25

**Applicable To:** DSS (Differential Singing Synthesis) Rendering Quality Experiments

---

## 1. Purpose and Scope

This specification establishes mandatory entry gates that any rendering quality experiment must pass before proceeding to formal listening panels. Its purpose is to prevent wasteful allocation of listener resources on experiments whose renders exhibit defects detectable by simpler, faster, and cheaper methods.

This specification applies specifically to **rendering quality experiments** (i.e., experiments evaluating the acoustic naturalness and intelligibility of rendered singing voice output). It does not govern phoneme identity certification, geometry validation, or other non-quality-determination experiments.

All personnel conducting or reviewing rendering quality experiments within the DSS project must comply with this specification effective immediately upon publication.

---

## 2. Background and Motivation

### 2.1. Observed Problem

Previous formal panel experiments (N >= 5 listeners, 8 sessions) on the DSS JUI track revealed a word-level identification rate of approximately 0.34 (19/56), far below the 0.70 threshold. The failure mode was structured and reproducible:

- The `de`/`di` confusion axis was universal across all 5 listeners (0/5 correct, all substituted with 'a' family vowels).
- Non-expert listeners exhibited a systematic tendency to make forced choices rather than decline, landing on adjacent confusion-axis candidates.

### 2.2. Root Cause Analysis

A trained developer can identify these rendering defects after a single listening pass. The decision that "this render is unacceptable" does not require statistical panel data -- it is immediately apparent through direct auditory inspection. The formal panel served only to produce panel-level evidence to compel process progression, not to determine basic quality.

Running full N >= 5 panel experiments for rendering issues that are detectable by common-sense listening represents a misuse of resources and delays corrective action.

### 2.3. Objective

Establish a tiered gate architecture so that:

1. Obviously defective renders are caught before any listener time is expended.
2. Objective automated metrics filter out quantitatively inferior renders.
3. Formal panels are reserved for discriminating betweennear-equivalent versions, not for discovering obvious defects.
4. Every experiment that reaches the panel stage is pre-validated by simpler methods.

---

## 3. Gate Architecture -- Four Mandatory Entry Gates

All four gates must be passed in sequential order. A render that fails any gate must not proceed to subsequent gates without explicit project lead authorization (see Section 6 for exception handling).

### 3.1. Gate 0: Developer Self-Check

**Who:** Lead developer or designated audio reviewer

**When:** Before any listening test is scheduled

**Procedure:**

1. The developer listens to the complete target word set rendered by the candidate build.
2. The developer records every word that is "obviously misheard" or "unclear" on first listening.
3. The developer assesses whether confusion patterns are systematic (e.g., entire vowel classes consistently misidentified) or random/isolated.

**Pass Criteria:**

- No systematic confusion patterns detected.
- The developer can confidently identify >= 80% of the target words on first listening without strain.

**Fail Consequence:**

- If systematic confusion is detected, the render is immediately **FAILED**. No panel is warranted. The developer documents the failure and proposes specific acoustic corrections before re-submitting.

**Effort Estimate:** 5-15 minutes.

### 3.2. Gate 1: ASR-Based Objective Pre-Screening

**Who:** Automated pipeline (CI/CD integrated)

**When:** On every render build, before any human listening is scheduled

**Procedure:**

1. Run the rendered audio through an Automatic Speech Recognition (ASR) system to compute:
   - **WER** (Word Error Rate)
   - **CER** (Character Error Rate)
2. Compute additional objective metrics:
   - **MCD** (Mel Cepstral Distortion)
   - **PESQ** (Perceptual Evaluation of Speech Quality)
   - **STOI** (Short-Time Objective Intelligibility)
3. Compare all metrics against the established baseline.

**ASR Model Configuration:**

- The primary ASR model for WER/CER computation is located at:

  `D:\Docs\SoulX-Singer\pretrained_models\SoulX-Singer-Preprocess`

- If this model is unavailable, the alternative model used must be documented in the experiment report along with a justification of its suitability.
- Model version and configuration parameters must be recorded in every experiment report for reproducibility.

**Pass Criteria:**

| Metric | Pass Threshold | Action on Failure |
|--------|---------------|-------------------|
| Word-level recognition rate | >= 0.85 | Automatic block -- render may not proceed |
| CER | >= baseline performance | Automatic block -- render may not proceed |
| MCD | No degradation beyond threshold vs. baseline | Flag for review |
| PESQ | No degradation beyond threshold vs. baseline | Flag for review |
| STOI | No degradation beyond threshold vs. baseline | Flag for review |

**Fail Consequence:**

- Any metric failing its threshold results in automatic blocking. The render may not proceed to any listening test. The developer must document the failure, propose fixes, and re-run the pipeline after corrections.

**Effort Estimate:** Fully automated, typically < 5 minutes per render in CI/CD context.

### 3.3. Gate 2: Small-Scale Rapid Listening Test

**Who:** 1-2 designated listeners (may include non-expert listeners)

**When:** Only after Gates 0 and 1 have passed

**Procedure:**

1. Select 10-15 key test words covering known trouble spots:
   - Vowel confusion axes (e.g., e/i vs. a family)
   - Consonant transitions (especially stops, nasals, fricatives)
   - Sustained vowels across registers
   - Attacks and transients
   - Words with final consonants (韵尾)
2. Play each word once (randomized order) to 1-2 listeners.
3. Record identification responses.
4. Compute identification rate.

**Pass Criteria:**

- Identification rate >= 0.70 with 1-2 listeners.

**Fail Consequence:**

- The render is immediately **FAILED**. It must not proceed to Gate 3 under any circumstances without explicit project lead written approval (see Section 6).
- The developer must document the failure pattern and propose corrections.

**Effort Estimate:** 5-10 minutes per test session.

### 3.4. Gate 3: Formal Panel

**Accessibility Condition:**

- Gate 3 is accessible **only** when Gates 0, 1, and 2 have all passed. Evidence of passage must be included in the experiment report.

**Purpose at This Stage:**

- NOT to determine "is this render bad" (that question was already answered by Gates 0-2).
- To **quantify the quality gap** precisely.
- To **locate confusion axes** with statistical confidence.
- To **verify that proposed fixes produce measurable improvement**.

**Procedure:**

- Use standardized methodologies: MUSHRA (Multiple Stimuli with Hidden Reference and Anchor) or ABX testing.
- Include hidden references and anchors.
- Recruit N >= 5 listeners with ATTESTED status.
- Pre-register hypothesis, success criteria, word set, and listener criteria before data collection begins.

**Pass Criteria:**

- Defined by the specific experiment's pre-registered success thresholds.
- Must meet or exceed the baseline identification rate (0.70) or the experiment-specific improvement target.

**Effort Estimate:** 1-3 hours (depending on panel size and word set).

---

## 4. ASR Model Specification

### 4.1. Primary Model

| Parameter | Value |
|-----------|-------|
| Model Path | `D:\Docs\SoulX-Singer\pretrained_models\SoulX-Singer-Preprocess` |
| Model Type | Pre-trained ASR model for Chinese singing voice recognition |
| Usage | WER and CER computation for Gate 1 pre-screening |

### 4.2. Model Management

- The model path, version, and configuration must be recorded in every experiment report.
- If the primary model is unavailable (e.g., different working environment), an alternative model may be used provided:
  1. The alternative model's name, version, and path are documented.
  2. A justification is provided explaining why the alternative is suitable for the task.
  3. Results obtained with the alternative are flagged as "non-standard ASR" in the report.

### 4.3. Integration Notes

- The ASR pipeline should be integrated into the CI/CD system for automated execution on every render commit.
- Failed Gate 1 checks should trigger automatic build failure and notification to the submitting developer.

---

## 5. Experiment Documentation Requirements

Any experiment that reaches Gate 3 must produce the following deliverables:

### 5.1. Pre-Registration Document

Before data collection begins, the experimenter must submit:

- **Hypothesis:** What specific acoustic improvement is being tested?
- **Success Criteria:** Quantitative thresholds for pass/fail (e.g., identification rate >= 0.75, MCD improvement >= 0.5 dB).
- **Word Set:** Complete list of test words with rationale for selection.
- **Listener Criteria:** Inclusion/exclusion criteria, number of listeners, compensation.
- **Gate 0-2 Evidence:** Screenshots or logs proving passage of all preceding gates.

### 5.2. Post-Experiment Report

After data collection completes:

- **Full Panel Results:** Raw data, statistical analysis, confidence intervals.
- **Confusion Matrix:** Detailed confusion patterns (which words were confused with which).
- **Cross-Gate Consistency:** Do Gate 1 objective metrics correlate with Gate 3 panel results?
- **Conclusions:** What was learned? What changes are proposed?
- **Recommendations:** Go/No-Go for next iteration, with specific action items.

---

## 6. Exception Handling

### 6.1. Failure Documentation

When a render fails Gate 0 or Gate 1:

1. The developer must document the failure in the experiment tracking system.
2. The document must include: what was observed, proposed root cause, and proposed fix.
3. After implementing fixes, the developer re-submits the render for re-testing.

### 6.2. Gate 2 Failure Override

If a render fails Gate 2 but the developer believes it warrants panel testing anyway:

1. The developer must submit a written request to the project lead within 24 hours of the failure.
2. The request must justify why the panel should proceed despite Gate 2 failure.
3. The project lead's decision (approve/deny) must be documented in writing.
4. If approved, the experiment proceeds to Gate 3 with a footnote in the report: "Gate 2 override granted by [Project Lead Name] on [Date]."

### 6.3. Appeal Process

If a developer believes a gate is incorrectly blocking a valid experiment:

1. The developer may request a review from the project lead within 48 hours of the failure.
2. The project lead must respond within 72 hours.
3. The project lead's decision is final.

---

## 7. Enforcement and Compliance

### 7.1. Mandatory Compliance

- No rendering quality experiment may bypass any gate.
- Experiments conducted in violation of this specification will be flagged as "non-compliant" and their results will not be accepted for decision-making purposes.

### 7.2. Automation Recommendations

- **Gate 0:** Integrate as a checklist item in the experiment submission form.
- **Gate 1:** Integrate as an automated CI/CD pipeline stage with automatic build failure on threshold violation.
- **Gate 2:** Integrate as a quick-validation script that can be run with one command.
- **Gate 3:** Gate-keep via experiment approval workflow (requires Gate 0-2 evidence attachment).

### 7.3. Violation Handling

- Violations of this specification must be documented and reviewed in the next sprint retrospective.
- Repeated violations may trigger a specification revision or additional training.

### 7.4. Effective Date

This specification takes effect immediately upon publication. All rendering quality experiments initiated on or after 2026-10-25 must comply with this specification.

---

## 8. Revision History

| Version | Date | Author | Description |
|---------|------|--------|-------------|
| 1.0 | 2026-10-25 | DSS Team | Initial publication. Establishes four-gate entry architecture for rendering quality experiments. |

---

## Appendix A: Quick Reference Checklist

| Gate | Check | Tool/Method | Effort | Pass Threshold |
|------|-------|-------------|--------|---------------|
| 0 | Developer self-check | Human listening | 5-15 min | >= 80% first-listen ID, no systematic confusion |
| 1 | ASR objective pre-screening | `D:\Docs\SoulX-Singer\pretrained_models\SoulX-Singer-Preprocess` + MCD/PESQ/STOI | < 5 min (automated) | Word ID rate >= 0.85, no metric degradation |
| 2 | Small-scale rapid listening | 1-2 listeners, 10-15 words | 5-10 min | Identification rate >= 0.70 |
| 3 | Formal panel | MUSHRA/ABX, N>=5, ATTESTED | 1-3 hours | Pre-registered success criteria met |

---

## Appendix B: Definitions

| Term | Definition |
|------|-----------|
| **DSS** | Differential Singing Synthesis -- the project's parametric singing synthesis pipeline |
| **Panel** | A formal listening test with N >= 5 listeners, ATTESTED status, producing statistically valid results |
| **ATTESTED** | Listener status confirming the listener completed all sessions with valid responses |
| **Confusion Axis** | A systematic pattern where one phoneme is consistently misidentified as another (e.g., e/i -> a) |
| **Gate** | A mandatory checkpoint in the experiment entry pipeline |
| **WER** | Word Error Rate -- ASR-measured word recognition error rate |
| **CER** | Character Error Rate -- ASR-measured character recognition error rate |
| **MCD** | Mel Cepstral Distortion -- objective measure of spectral envelope quality |
| **PESQ** | Perceptual Evaluation of Speech Quality -- objective measure of speech quality |
| **STOI** | Short-Time Objective Intelligibility -- objective measure of speech intelligibility |
| **MUSHRA** | Multiple Stimuli with Hidden Reference and Anchor -- standardized listening test methodology |
| **ABX** | Forced-choice listening test methodology comparing two stimuli against a reference |
| **CI/CD** | Continuous Integration / Continuous Deployment -- automated build and test pipeline |
