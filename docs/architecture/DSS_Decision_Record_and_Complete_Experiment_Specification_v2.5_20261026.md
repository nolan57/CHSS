# DSS Project Decision Record and Complete Experiment Specification

**Document ID:** DSS-DECISION-COMPLETE-001

**Version:** 2.5

**Status:** Active

**Publication Date:** 2026-10-26

**Last Updated:** 2026-10-26 (v2.5 — §5.13 Evaluation Instrument Coverage Completeness Requirement adopted per ruling DR-2-HYB-001; HYB_GO hybrid-instrument closure)

**Applicable To:** DSS (Differential Singing Synthesis) Project

---

## 1. Executive Summary

This document compiles all formal decisions, measurement results, and experimental findings from the DSS project through the current state, and establishes the complete experiment pipeline for subsequent work. The narrative arc is as follows:

1. **Formal Panel (N>=5, 8 sessions)** revealed a pooled word-level identification rate of approximately 0.34 (19/56), far below the 0.70 threshold, with structured and reproducible failure modes (e/i->a confusion axis universal across all 5 listeners).

2. **Verdict (a)** was selected: issue formal P-A_FAIL determination, re-register panel gates for non-primary listeners, and adopt the full Entry Specification.

3. **C1-B measurements (B-m1/B-m2)** revealed that the envelope distance metric is saturated at the current reference scale - the variability floor of the reference set itself swallows the render-natural difference, rendering the metric unable to discriminate quality.

4. **Gate 1 ASR Baseline** using Qwen3-ASR (Cantonese) returned 0/14 = 0.000 - all 14 renders transcribed as filler words. Cross-instrument triple consistency confirmed: Mandarin Paraformer 1/14, Cantonese Qwen3-ASR 0/14, 5 human listeners pooled 0.27 - three completely different "listeners" all failed on the same renders.

5. **Phase B Five-Group Controlled Comparison** proved that WORLD resynthesis achieves near-natural performance (~0.9+ word ID) on the same instrument, while all DSS variants (frozen render, singer LF, loss 0.5, B+C dual-lever) scored 0/8. The judgment TRADITIONAL_LEVER_INSUFFICIENT was triggered.

6. **DR-2 (Neural Renderer / Constrained Learning Residual)** was approved with hard constraints: articulatory identity, F0, formant positions, and phoneme boundaries must not be taken over by the learning process. Phase 0 (WORLD Equivalence Comparison) is embedded within the DR-2 pre-registration as a diagnostic step, not as a separate pre-approval gate.

7. **Third-Party Review Integration (v2.0):** An external technical review was solicited. Key integrations include: root cause label split (OBSERVED vs HYPOTHESIS), Phase 0 reinforcement with "source-to-output energy account" and training data audit, architecture constraint tightening (allow/prohibit/frozen lists), and the decision to proceed with an offline prototype only - without unfreezing the production Neural Renderer.

8. **v0c Diagnostic + Third-Party v0c Review Integration (v2.1):** Pure formant cascade diagnostic (v0c) revealed vowel-dependent F2 pickup failure (i/e recovered, a/o/u failed). Third-party review accepted v0c as diagnostic evidence but required splitting root cause into OBSERVED (VOWEL_DEPENDENT_FORMANT_PICKUP_FAILURE) + HYPOTHESIS (INSUFFICIENT_HARMONIC_CONTRAST) layers, mandating a pre-training harmonic amplitude ablation gate before any DR-2 training, and adding a failure fallback path. /u/ registered separately as pending confirmation.
9. **Research Audit Pre-Requirement + v2.2 Ruling (v2.2):** Formal adoption of the Research and Mechanism Alignment Pre-Requirement as project-level mandatory development discipline (see §5). §8.4 OBSERVED label reclassified from OUTPUT_ENVELOPE_COLLAPSE to F2_REGION_SALIENCE_DEFICIT based on persistent instrument validation (three independent instrument variants all failed to reproduce 906 Hz anchor). New HYPOTHESIS labels added: LF_TEMPORAL_STRUCTURE_DEFICIT and BANDWIDTH_PARAMETER_ANOMALY. Pre-training Harmonic Amplitude Ablation Gate results documented: P0 pass (delivery gate, <=0.01 dB), P1 instrument re-registration required (ad-hoc picker artifact), P2 fail (word-level ASR 0/7 - mechanistically expected per perception literature). seq_bank dB-to-linear conversion bug recorded. Fallback path initiated: bandwidth diagnostic first (per §7.10.4). DR-2 learning objectives tightened: primary target = restore vowel-specific harmonic amplitude proportion morphology (not uniform adjustment). Instrument governance: all ad-hoc pickers retired, persistent instrument (band argmax: F1 in [250,900] Hz, F2 in [1000,2200] Hz) registered. Production Neural Renderer remains unfrozen.


10. **B7 Bandwidth Diagnostic + Trained-v1 Change Request Ruling (v2.3):** Bandwidth diagnostic executed per Research Audit Pre-Requirement §5.4 (literature review per de Krom 1993 + signal analysis): all 15 formant peak positions within ≤8 Hz of certified values, all bandwidths 52–103 Hz within literature normal range — BANDWIDTH_PARAMETER_ANOMALY excluded. Fallback checklist complete: LF_TEMPORAL_STRUCTURE_DEFICIT is the sole remaining primary suspect. Trained-v1 change request (learning excitation waveform including temporal structure) approved as offline prototype only, subject to §7.5 constraints.

11. **Governance Expansion (v2.4):** The §5.9–§5.12 change text was approved and inserted (Scenario A): §5.9 Theoretical Dimension Expansion (composite hypotheses such as LF_TEMPORAL_STRUCTURE_DEFICIT must be decomposed into sub-dimensions evaluated on system coverage / literature support / independent verifiability before any experiment); §5.10 Aggregated Metric Decomposition (no aggregated metric may serve as the sole acceptance criterion — five sub-metrics required on the trained-v1 path); §5.11 Parallel Path Exploration (at least one low-cost alternative path approved alongside the primary path — Path A: pre-trained model one-shot inference registered for the trained-v1 training period); §5.12 Architecture-Level Fallback Registration (framework armed; trigger conditions not yet met).

12. **HYB_GO Closure (v2.5, ruling DR-2-HYB-001):** the hybrid instrument (DiffSinger full-syllable context + DSS v1.1 source on vowel spans) moved word-level ASR from 0/7 (finals-only) to 4/7 with real characters (得/做/不) — the principal RULED: DSS source quality PASSES; the finals-only ceiling is the confirmed blocker; the harmonic training direction is correct; the noise branch is not the current bottleneck; no source-side retuning is warranted. §5.13 (Evaluation Instrument Coverage Completeness Requirement) adopted as the institutional safeguard; finals-only sequences RETIRED as word-intelligibility acceptance instruments; the hybrid script is the interim Gate-1 instrument; the certification-chain request (PCF1 finals → CV full syllables) is the prioritized root fix.
13. **B1p55 Attribution Finding (2026-10-27):** The per-token burst band re-calibration (PolyU values) is identified as the primary cause of the aspiration perceptual regression (0.917→0.792), not the posture change. The per-token bands create too much within-pair spectral difference, confusing the aspiration judgment that should be carried by VOT alone. Recommendation: use a compromise band per place pair so place identity is preserved and aspiration is carried by VOT independently.

---

## 2. Verdict (a): P-A_FAIL Formal Determination

### 2.1. Panel Results

A formal listening panel (N >= 5 listeners, 8 sessions, all ATTESTED) was conducted on the DSS JUI track. This remains the most consequential result on the JUI track to date.

**Pooled results (all listeners x all sessions, descriptive):**

| Unit | Identification Rate | Pattern |
|:--|:--|:--|
| bu 不 | 3/5 (best) | - |
| ba/bo/侶/做/再/唏/回 | 2/5 | Mixed |
| 兆/拋 | 1/5 | - |
| **de 得 / di 地** | **0/5, all substituted** | **e/i->a axis: all 5 listeners universally** |
| **優 / 唯** | **0/5** | - |

**Pooled word-level identification rate: approximately 0.34 (19/56) - explicit FAIL** (far below the 0.70 threshold).

### 2.2. Two Cross-Listener Replicated Findings

**Finding 1: The e/i->a confusion axis is universal across listeners.**

de/di received 0/5 correct across all 5 listeners, with all responses substituted toward the 'a' family. This is no longer a single-listener directional effect; it is a formal cross-listener finding. The rendering itself carries systematic distortion in the e/i vowel region.

**Finding 2: Mode drift - non-expert listeners force-choice rather than decline.**

Where the primary listener (001) responded "neither" (i.e., declined to answer) due to poor audibility, new listeners made forced choices that landed on the 'a' family confusion axis. Non-expert listeners encountering poor-quality renders do not say "I can't hear this" - they guess an adjacent word. This means the true problem is worse than the panel data reflects: users do not realize they are mishearing; they simply understand the wrong word. The catch-main coherence also holds cross-listener (de/di/bo all lose points on each listener's catch trials).

### 2.3. Decision: Verdict (a)

Two disposal options were presented:

- **(a)** Re-register panel gate for non-primary listeners (validity = ATTESTED + all responses, catch scores converted to descriptive rows) -> issue formal **P-A_FAIL** determination.
- **(b)** Maintain NO_VERDICT, treat the pooled table itself as a finding.

**Decision: (a) is selected.**

Rationale: Maintaining NO_VERDICT would reduce this data to a "descriptive finding" and strip it of the coercive force needed to drive corrective action. The P-A_FAIL is panel-level evidence of structured, reproducible failure across the population - it closes every exit route of "I think it's fine" and "let's tweak it more," compelling the process to enter the C1-B diagnostic and remediation phase.

### 2.4. Full Execution of Verdict (a) (commit 291e73f)

1. **Formal P-A_FAIL determination issued:** Non-primary listener gate re-registered (validity = ATTESTED + all responses, catch converted to descriptive rows - the Ruling-(i) gate was calibrated to the primary listener's skill level, duly recorded). 5/5 listeners valid, pooled **0.2714** (CI [0.18, 0.39]), non-inferiority failure against natural baseline (1.0).

2. **Render freeze + full Entry Specification adoption:** Gate 0 self-check (>=80% first-listen identification) -> Gate 1 ASR objective pre-screen (word ID >=0.85, SoulX-Singer preprocess model + MCD/PESQ/STOI) -> Gate 2 rapid listening (>=0.70) -> Gate 3 panel - rendering quality experiment gates mandatory; other experiments follow by reference.

3. **C1-B B-m1/B-m2 executed immediately.**

---

## 3. C1-B Measurement Results: Envelope Distance Metric Saturation

### 3.1. B-m2 (Representation Control)

| Measurement | Result | Judgment |
|:--|:--|:--|
| B-m2 (representation control) | Peak pickup 9.93 vs FFT 10.11 dB; cheaptrick reversed to 19.5 | **REPRESENTATION_ROBUST** - not an FFT/harmonic sparsity artifact |

The representation is robust: the envelope distance signal is not a spectral artifact.

### 3.2. B-m1 (Variability Floor)

| Measurement | Result | Judgment |
|:--|:--|:--|
| B-m1 (variability floor) | Natural-Natural LOO floor 10.01 dB ≈ Render-Natural 10.11 dB (ratio 1.01) | **Metric Saturation**: The difference between two natural spans within the reference set itself is as large as the render-natural difference |

### 3.3. Implication: Envelope Distance Metric is Saturated

The "7.5-14 dB envelope defect" lies within the reference set's own variability floor - this metric has no discriminative power for render quality at the current reference scale. **B-m3 (render-side intervention arm) is not opened** per pre-registered gate conditions (conditions not met); per the post-C1A gate #3 directive: fix the reference and measurement design (more spans per vowel, speaker-controlled), and never write measurement error into production.

### 3.4. Honest Global Picture

| Item | Status |
|:--|:--|
| Real defect | Panel-level perceptual failure (P-A_FAIL 0.27, e/i->a axis universal across 5 listeners) - population-level, structured, reproducible |
| Failed instrument | Envelope distance metric cannot localize it (swamped by reference variability) |
| Next localization instrument | Entry-Spec gate chain (perceptual anchoring): Gate 0 (5-minute self-check) intercepts obvious defects; Gate 1 (ASR objective screen) - both two orders of magnitude cheaper than panel |

---

## 4. Gate 1 ASR Baseline Pipeline

### 4.1. Integration Facts

**Fact 1: Language parameter is Cantonese, not yue.**

The official qwen_asr package (v0.0.6) language table writes Cantonese as the full name "Cantonese"; passing "yue" is rejected by the API (supported list verified and archived). The effect is equivalent to the requested Cantonese-specific recognition.

**Fact 2: Integration arc (all registered):**

The local checkpoint using original thinker.* key names is incompatible with transformers 5.20.2 direct loading (the processor does not expand audio tokens to feature windows; the latest version has no fix). **Ultimately resolved natively by the official qwen_asr package** - the model loads directly from the original directory, 5-second load, 2 seconds per inference, funasr/Paraformer coexist without disruption.

### 4.2. Unified Frozen-State Baseline

**Qwen3-ASR (Cantonese): 0/14 = 0.000** - all 14 renders transcribed as filler words/discourse markers (嗯 x8, 啊 x2, 你, 哦, 係, 诶).

### 4.3. Cross-Instrument Triple Consistency

| Listener Type | Result |
|:--|:--|
| Mandarin Paraformer | 1/14 |
| **Cantonese Qwen3-ASR** | **0/14** |
| 5 Human Listeners (panel) | Pooled 0.27 (unit-level) |

Three completely different "listeners" (Mandarin machine, Cantonese machine, human beings) all failed on the same renders with consistent failure modes (non-lexicalized vocalization / guessing-level) - the conclusion that the frozen render state does not carry identifiable syllable identity is now **instrument-independent**. Gate 1 baseline is complete; Direction 1 (formant position/bandwidth) intervention experiment baseline anchor is ready. "go" initiates execution.

---

## 5. Research and Mechanism Alignment Pre-Requirement (Mandatory)

### 5.1 Total Principle

Before initiating any new phase, new experiment, or new fix proposal, a **Research Audit** must be completed to confirm whether third-party literature / mechanisms / principles can predetermine the cause or technical solution. Where mechanisms already yield definitive conclusions, **no redundant experimentation is permitted**; where mature solutions already exist in prior work, **adaptation on top of prior art is prioritized** over development from scratch.

### 5.2 Three-Layer Alignment in Research Audit

**Layer 1: Mechanism Principle Alignment**

- Confirm whether the phenomenon in question has already been settled in acoustics / perception / signal processing theory (e.g., source-filter theory, nonlinear source-filter coupling, spectral transitions and landmark perception, etc.)
- Where mechanisms can already determine causal direction (e.g., "F2 peak position is determined by the vocal tract, independent of source spectrum"), that conclusion is **directly adopted as a preregistration premise**, and no experiment is conducted to "verify" it
- The experimental objective is narrowed from "verify the mechanism" to "quantify the specific deviation of this system under that mechanism"

**Layer 2: Literature Solution Alignment**

- Search third-party literature for mature solutions to equivalent problems (e.g., de Krom 1993 on bandwidth vs. source slope differentiation, ASR dependency on consonant onsets, etc.)
- Where a literature solution is transferable, **adaptation is prioritized over reinvention**; where the decision is made not to adopt, the rationale must be documented in the DR
- No experiment may be initiated without awareness of relevant literature

**Layer 3: Engineering Implementation Alignment**

- Confirm whether the system implementation is consistent with mechanism principles (e.g., whether the waveguide inadvertently introduces source-filter coupling, whether dimension conversions are correct)
- Engineering bugs (e.g., the seq_bank dB-to-linear conversion error) do not constitute "mechanism unknown"; they are **implementation deviations from mechanism** and must be caught via dimension audits and unit tests before experiment execution

### 5.3 Conditions for Experiment Exemption

Any of the following conditions permits **skipping experimentation and directly adopting the conclusion as a DR premise**:

1. The conclusion is a foundational theory in acoustics / perception (e.g., source-filter separation principle)
2. The conclusion is consistently reported in >= 2 peer-reviewed publications, and the experimental conditions are analogous to this system
3. The conclusion can be directly proven via mathematical derivation or signal-flow analysis (e.g., the F2 peak positions of FLAT and CAL must necessarily be identical)

**The following cases still require experimentation**:

- The need to **quantify** this system's specific deviation values (e.g., H2/H1 mismatch of +21 to +28 dB)
- The need to **falsify** pseudo-artifacts from this system's historical instruments/implementations (e.g., the 906 Hz anchor)
- The need to **exclude** erroneous readings caused by engineering bugs
- Contradictory conclusions in the literature that require arbitration under this system's conditions

### 5.4 Research Audit Deliverables

Before each new phase begins, the DR must include a new **Section X.Y Research Audit** subsection containing:

| Item | Content |
|:--|:--|
| Mechanism Principles | List the core theories supporting or refuting the hypothesis, with citations |
| Literature Solutions | List transferable third-party solutions, with citations |
| Conclusions Determinable in Advance | Explicitly state which conclusions require no experimental validation |
| Questions Still Requiring Experimental Quantification | Explicitly define the boundary of experimentation's independent value |
| Engineering Implementation Risk Points | List items requiring dimension audits / unit tests |

**No phase may proceed to experiment execution without an attached Research Audit.**

### 5.5 Retroactive Application

This principle takes effect from v2.2 and is **retroactively applied to existing DR-2 sections**:

- **Section 6.4 Root-Cause Labels**: Supplement citations to de Krom (1993) and source-filter theory; when requalifying the "906 collapse" as "F2-region saliency deficit," explicitly annotate the mechanistic basis
- **Section 6.10 Ablation Gate**: Supplement perception literature citations on "word-level intelligibility dependency on consonant onsets," explaining why the P2 failure was mechanistically expected
- **Subsequent Bandwidth Diagnostic**: First consult literature to confirm the bandwidth-to-harmonics influence range, then decide whether to run the experiment


### 5.9 Theoretical Dimension Expansion Principle

Any hypothesis designated as a **"primary suspect"** in the root-cause label table (see §7.4) must undergo **Theoretical Dimension Expansion** before any experiment or training is initiated. Composite concepts (e.g., "temporal structure," "source quality," "expressiveness") must not be treated as monolithic, indivisible hypotheses. Instead, each composite concept must be decomposed into its constituent theoretical sub-dimensions, and each sub-dimension must be independently evaluated along three axes:

| Evaluation Axis | Question | Purpose |
|:--|:--|:--|
| **System Coverage** | Does the current DSS architecture explicitly model or generate this dimension? | Identify coverage gaps that no experiment can fill |
| **Literature Support Strength** | What is the strength of third-party evidence for this dimension's impact on the target metric (word-level intelligibility)? | Prevent over-weighting weakly-supported dimensions |
| **Independent Verifiability** | Can this dimension's presence or absence be measured independently of other dimensions? | Enable targeted diagnostics that isolate failure modes |

**Example application (LF_TEMPORAL_STRUCTURE_DEFICIT):** The composite concept "temporal structure" must be expanded into at least the following sub-dimensions:

| Sub-Dimension | Physical/Perceptual Mechanism | Current System Coverage |
|:--|:--|:--|
| Glottal pulse shape | Closure slope, open quotient, velocity waveform peak — determines harmonic roll-off (Titze 1994) | Static source, fixed shape |
| Inter-cycle perturbation | Jitter, shimmer — carry singer identity and expressive information | Not modeled |
| Source-tract coupling | Nonlinear source-filter interaction (Titze 1988) — coupling when F1 approaches F0, altering glottal waveform | Waveguide frozen, no coupling |
| Radiation impedance feedback | Lip-end radiation impedance reflects back into tract, affecting formant bandwidth and position | Simplified waveguide terminal boundary condition |
| Time-varying tract properties | Formant transitions, CV transitions — key carrier of intelligibility (Summerfield 1981) | Geometry interpolation, but waveguide frozen |
| Turbulence/noise source | Broadband noise of fricatives, aspirates — core of consonant intelligibility | Not modeled (harmonic source only) |
| Sub-harmonics and nonlinearities | Sub-harmonics, bifurcation during forte/voiceless transitions | Not modeled |

**Rule:** If a sub-dimension has **high literature support** but **zero system coverage**, it must be registered as a known coverage gap in the DR, and the experiment design must account for the possibility that this gap constitutes the true bottleneck — even if the primary suspect path succeeds on other dimensions.

#### 5.9.1 Cross-Reference

This principle applies to all HYPOTHESIS labels in §7.4. The LF_TEMPORAL_STRUCTURE_DEFICIT label (introduced in v2.2) is the first label subject to this expansion requirement. Subsequent labels must be expanded at the time of their introduction or at the next major decision point. See also §5.11 (Parallel Path Exploration) for alternative approaches when the primary path's dimension coverage proves insufficient.

### 5.10 Aggregated Metric Decomposition Requirement

Any aggregated acceptance metric used as a pass/fail gate (e.g., "word-level ASR > 0") must be decomposed into **sub-metrics** that map one-to-one with the theoretical dimensions identified in §5.9. This prevents a single aggregated number from masking heterogeneous failure modes.

**Required sub-metrics for the trained-v1 pre-registration (v2.3 §7.11.4):**

| Sub-Metric | Test Method | Corresponding Theoretical Dimension |
|:--|:--|:--|
| Vowel distinguishability | Vowel classification accuracy (/a/ /i/ /u/ etc.) | Formant positions (verified normal per B7) |
| Consonant distinguishability | Consonant classification accuracy (/p/ /t/ /k/ /s/ etc.) | Turbulence noise, transients |
| Syllable boundary clarity | Forced alignment score vs. manual annotation | Time-varying tract, envelope |
| F0 trajectory trackability | F0 extraction success rate, jitter magnitude | Inter-cycle perturbation |
| Speaker identity recognizability | Embedding similarity of same speaker, different utterances | Glottal pulse shape, micro-perturbation |

**Failure interpretation rule:** If the trained-v1 model improves "vowel distinguishability" but not "consonant distinguishability," the bottleneck is identified as **noise source deficiency** rather than **pulse shape deficiency** — directing the next intervention toward adding a neural noise model rather than continuing to tune the harmonic source. This prevents the project from falling into the trap of "tuning the wrong knob because the aggregate metric did not move."

**Rule:** No aggregated metric may serve as the sole acceptance criterion. At minimum, the five sub-metrics listed above (or their domain-equivalent, justified in the DR) must be reported in any DR entry claiming "success" on the trained-v1 path. Failure on any single sub-metric triggers a diagnostic write-up identifying which theoretical dimension is the bottleneck, not a blanket rejection of the path.

#### 5.10.1 Cross-Reference

This principle supplements the Entry-Spec four gates (see §7.3) by requiring that Gate 1 (ASR objective pre-screen) and Gate 2 (rapid listening) report sub-metric breakdowns. See also §7.11.4 (Trained-v1 Change Request Ruling) for the V1-A through V1-D acceptance criteria.

### 5.11 Parallel Path Exploration Obligation

When approving a primary development path (e.g., the trained-v1 offline prototype per §7.11.4), the approving authority must also identify and approve **at least one low-cost alternative path** that will be executed in parallel during the primary path's training period.

**Purpose:** The alternative path is not intended to replace the primary path. Its purpose is to provide **independent information gain** — even if the primary path fails, the alternative path's results can guide the next direction and prevent the project from exploring a dead end for months before realizing a simpler approach might have worked.

**Requirements for alternative path selection:**

| Criterion | Description |
|:--|:--|
| **Low cost** | Execution cost must be <= 10% of the primary path's estimated cost (in compute + engineer time) |
| **Independent signal** | The alternative path must test a different hypothesis or use a different methodology than the primary path |
| **Bounded scope** | The alternative path must have a defined endpoint (max runtime / max data) and a go/no-go decision criterion |
| **No production risk** | The alternative path must not modify any frozen-list components (see §7.5) |

**Example approved parallel paths (v2.3 context):**

| Path | Description | Cost | What It Tests |
|:--|:--|:--|:--|
| **Path A: Pre-trained model one-shot inference** | Use a pre-trained singing synthesis model (e.g., DiffSinger, NSF pre-trained weights) to infer Phase B test sentences; compare output quality against static source baseline | Very low (inference only, no training) | Whether "learning excitation" direction is fundamentally correct |
| **Path B: Physical parametric glottal model + neural correction** | Learn Klatt/Liljencrants glottal model parameters (open quotient, velocity peak, tilt parameter) rather than raw waveforms; parameters have physical interpretability | Medium | Whether parameterized physical models can carry temporal structure without neural black box |

**Rule:** Parallel path results must be reported in the same DR entry as the primary path results. A primary path claim of "success" is incomplete without a parallel path report. If the primary path fails and the parallel path succeeds, the DR must document which direction to pursue next — the project must not continue down a failed primary path simply because "we are already invested."

#### 5.11.1 Cross-Reference

This principle operates within the constraints of §7.5 (Architecture Constraint Tightening). Alternative paths must respect the frozen list. See also §5.12 (Architecture-Level Fallback Registration) for scenarios where all paths within the current architecture have been exhausted.

### 5.12 Architecture-Level Fallback Registration

When all intervenable dimensions within the current architecture have been systematically explored and failed to achieve the acceptance criteria, the project must initiate a feasibility study for **architecture-level alternatives** — approaches that operate outside the current architectural paradigm.

**Trigger conditions (any one triggers the study):**

| Condition | Description |
|:--|:--|
| **All-hypothesis exhaustion** | Every HYPOTHESIS label in §7.4 (except EXCLUDED ones) has been tested via experiment or proof, and none achieved the target metric |
| **Primary path failure + no parallel success** | The trained-v1 path (or equivalent primary learning-based path) fails all Entry-Spec gates, and no parallel path (per §5.11) produces positive results |
| **External paradigm shift** | A new publication or open-source implementation demonstrates an approach that fundamentally challenges the current architecture's assumptions |

**Requirements for the feasibility study:**

| Deliverable | Description |
|:--|:--|
| **Option catalog** | List 2–3 architecture-level alternatives (e.g., end-to-end latent variable models, diffusion-based synthesis, scattering-joint learning), each with: brief description, maturity assessment (open-source availability, community adoption), estimated cost, and known risks |
| **Compatibility analysis** | For each option, assess compatibility with DSS's core design principles (physical traceability, differentiable physics chain) and note which §7.5 constraints would need to be relaxed |
| **Maturity tracking** | Register each option in a living document; reassess quarterly or upon significant external developments (new SOTA results, new open-source releases) |
| **Go/no-go criterion** | Define the threshold at which the project transitions from "monitoring" to "active development" on an architecture-level alternative |

**Rule:** Architecture-level alternatives must not be executed without a formal change request (per §7.10.4) that explicitly documents which architectural constraints are being relaxed and why. The Production Neural Renderer remains frozen until such a change request is approved. The purpose of this registration is not to abandon the current architecture, but to ensure that if the current architecture proves insufficient, the project has a documented, vetted set of alternatives ready to deploy — rather than starting from scratch in a crisis.

#### 5.12.1 Cross-Reference

This principle complements the fallback mechanism in §7.10.4 (Change Request Procedure). While §7.10.4 governs in-scope changes (within the current architecture), §5.12 governs out-of-scope alternatives (new architectures). See also §5.11 (Parallel Path Exploration) for within-architecture alternative paths that should be explored before triggering an architecture-level study.



### 5.13 Evaluation Instrument Coverage Completeness Requirement

#### 5.13.1 Purpose

Any aggregated acceptance metric used as a pass/fail gate (e.g., "word-level ASR > 0", "word-level intelligibility score") is **invalid** unless the evaluation instrument (i.e., the test set, rendering pipeline, and signal processing chain that produces the input to the metric) has been independently audited and confirmed to cover **all theoretical dimensions** that the metric depends on for its validity.

This requirement exists to prevent the project from drawing conclusions from metrics whose evaluation instruments have **structural coverage gaps** — i.e., gaps in the instrument itself that make a positive result impossible regardless of the system being evaluated's actual quality.

#### 5.13.2 Formal Statement

**Rule:** Before any aggregated acceptance metric M is used to declare success or failure of a development path, the following audit must be completed and recorded in the DR:

1. **Dimension mapping:** Identify every theoretical dimension (per §5.9) that M is sensitive to. For each dimension D, answer: "If D is absent from the evaluation instrument, can M still distinguish between a high-quality system and a low-quality system?"
2. **Coverage confirmation:** For each dimension D identified in (1), confirm that the evaluation instrument contains at least one instance where D is present and measurable. Document the specific data points, rendering steps, or signal segments that cover D.
3. **Gap analysis:** If any dimension D from (1) is found to be uncovered in the instrument, the metric M is declared **invalid for acceptance decisions** until the gap is filled. The DR must record: the gap, its severity (BLOCKING / WARNING / INFO), and the remediation plan with timeline.
4. **Independent reviewer:** The audit must be performed by a reviewer who did not design the evaluation instrument. The reviewer signs off on a checklist (see §5.13.3).

**Consequence of violation:** Any DR entry that claims "success" or "failure" based on a metric M whose evaluation instrument has not passed the audit in §5.13.2 is **procedurally invalid** and must be retracted. The metric may still be reported as "informal observation" with a prominent disclaimer.

#### 5.13.3 Audit Checklist

| Check Item | Question | Pass Condition |
|:--|:--|:--|
| **C1. Input completeness** | Does the evaluation instrument contain all phonetic segments (vowels, consonants, vowels+consonants) required by the metric's definition? | Yes — all segments present in at least one test instance |
| **C2. Rendering fidelity** | Does the rendering pipeline faithfully produce the acoustic signal that the metric is designed to measure? (e.g., does the pipeline produce transients for fricatives if the metric measures fricative detectability?) | Yes — pipeline output verified against reference instrument |
| **C3. Source isolation** | Can the contribution of the system-under-test (e.g., DSS excitation source) be isolated from other components in the rendering chain? | Yes — ablation or hybrid rendering confirms isolability |
| **C4. Metric sensitivity** | Has the metric been validated on synthetic signals where the target dimension is manually controlled? (e.g., signals with known H2/H1 ratios, known noise content) | Yes — sensitivity curve documented |
| **C5. Coverage map** | Is there a published coverage map linking each test instance to the theoretical dimensions it covers? | Yes — map attached to DR |

#### 5.13.4 Severity Classification for Coverage Gaps

| Severity | Definition | Required Action |
|:--|:--|:--|
| **BLOCKING** | The gap makes a positive result on M impossible, regardless of system quality | Metric M is invalid for acceptance; must remediate before any further use |
| **WARNING** | The gap reduces M's sensitivity for a specific dimension but does not make all results impossible | M may be used with disclaimer; remediation plan required within 1 sprint |
| **INFO** | The gap is theoretical; current evidence suggests it does not affect M's discriminative power | Document for awareness; no immediate action required |

#### 5.13.5 Case Study: The Finals-Only Trap (v2.3 → v2.4)

**Background:** The trained-v1 path (harmonic source learning + frozen waveguide) achieved V1-A success (harmonic morphology within natural neighborhood for /a/, /i/, /u/) and V1-C success (F0 ownership = 0.0 Hz drift). However, V1-B (word-level ASR > 0 on 7 Phase-B sequences) returned 0/7 — uniformly producing interjections/fillers rather than content words.

**Initial (incorrect) attribution:** "The harmonic source has not learned adequate temporal structure; need more training or noise branch (v1.1)."

**Correct attribution (after §5.9 expansion + §5.10 decomposition):** Deep inspection revealed that the 7 Phase-B evaluation sequences were composed exclusively of **final-only** (rime-only) phonetic components — the rendered pipeline contained **no consonant frames** because the certified geometry set (PCF1) covered only finals. The ASR metric M = "word-level ASR" is sensitive to consonants (a theoretical dimension per §5.9's turbulence/noise source and time-varying tract dimensions), but the evaluation instrument contained zero consonant instances. Therefore, M was **structurally incapable** of returning a positive result, regardless of source quality.

**Independent verification:** Path A (pre-trained DiffSinger, v2.4 §5.11 parallel path) succeeded on the same 7 sequences (6/7 with content words) precisely because DiffSinger's rendering pipeline produced **full syllables with onset consonants**. The hybrid instrument (DiffSinger full-syllable context + DSS source injected into vowel segments) immediately produced 4/7 content words — confirming that the bottleneck was the instrument's coverage gap, not source quality.

**Remediation:** The mixed-instrument script (`dr2_hybrid_instrument.py`) was created as a transitional Gate-1 instrument. The long-term fix requires extending the certified geometry set from finals to CV syllables (certification chain change request, out of DR-2 scope).

**Lesson encoded in this section:** This incident is the canonical example that §5.13 exists to prevent. The key failure mode was not "we forgot to check consonants" but rather "we assumed the certification boundary (PCF1 = finals only) was sufficient for word-level intelligibility testing, without auditing whether word-level ASR actually depends on consonants." The audit checklist in §5.13.3, particularly C1 (Input completeness) and C3 (Source isolation), would have caught this before any training was wasted.

#### 5.13.6 Cross-Reference

This principle operates as a **pre-condition** for any metric cited in a Gate decision (see §7.3) or acceptance criterion (see §7.11.4 V1-A through V1-D). It supplements §5.9 (Theoretical Dimension Expansion) by requiring that the expansion not only identifies dimensions but verifies the evaluation instrument actually exercises them. It also reinforces §5.10 (Aggregated Metric Decomposition) by ensuring that each sub-metric's underlying instrument covers the corresponding dimension. See also §7.10.4 (Change Request Procedure) for the process of requesting geometry set extensions (e.g., PCF1 → CV syllables) when the audit reveals a BLOCKING gap that requires architectural changes to fill.

---

## 6. Phase B: Five-Group Controlled Comparison

### 6.1. Results (Valid Word-Level Instrument, Natural Baseline ≈ 1.0)

| Group | Configuration | Word ID | Character Rate |
|:--|:--|:--|:--|
| Natural (validity ceiling) | Real speech slices | ≈1.0 | ≈1.0 |
| **E - WORLD Resynthesis** | Parametric resynthesis of same natural slices | **Near-natural** (isolated word errors only: 满没留→没没留, 優美動人→很有味道人, 数晚→数码) | ~0.9+ |
| **A - Frozen Render** | Current | **0/8** | **0.000** |
| **B - Singer LF** | Fitted L1 source | 0/8 | 0.000 |
| **C - loss 0.5** | A0-calibrated loss value | 0/8 | 0.000 |
| **D - B+C** | Dual lever | 0/8 | 0.000 |

### 6.2. Three Layers of Meaning

**1. The defect is DSS-chain-specific, not "synthesis" per se.**

Group E proves that the parametric vocoder (WORLD) works perfectly on the same instrument with the same material - WORLD achieves near-perfect scores. The DSS LF source + waveguide + CV template full-chain output is treated by ASR as a single filler word. This eliminates the exit routes of "the ASR instrument is bad," "the test method is wrong," and "parametric synthesis is inherently insufficient."

**2. Traditional levers produce zero movement on valid instruments.**

The pre-registered reading of proposal §1.4: **TRADITIONAL_LEVER_INSUFFICIENT** is triggered. The LF source parameters and loss bandwidth - the two registered traditional levers - contribute almost nothing to "carrying syllable identity" in DSS's current architecture.

**3. Phase C evidence base is now complete.**

The answer to the two-document-designed final question - "how much can physics/parametric methods fix, and how much residual truly requires learning-based rendering?" - is already out: the two registered levers (source parameters, loss bandwidth) **cannot fix it**.

### 6.3. Implications for DR-2

Since traditional levers are insufficient, the next step is **pre-registration of constrained learning residual** (e.g., DDSP-style harmonic + noise differentiable synthesis, or neural residual correction), with hard constraints carried from the proposal: articulatory identity / F0 / formant positions / phoneme boundaries must not be taken over by the learning process; acceptance proceeds via Entry-Spec four gates (Gate 0 self-check -> Gate 1 word-level ASR >= 0.85 -> Gate 2 rapid listening -> Gate 3 panel).

## 7. DR-2: Neural Renderer / Constrained Learning Residual

### 7.1. Approval Decision

**DR-2 is approved.**

The Phase B results demonstrate that traditional levers (LF source parameters and loss bandwidth) contribute almost nothing to "carrying syllable identity" in DSS's current architecture. A constrained learning residual approach is needed to quantify "how much can learning-based rendering fill."

**Third-Party Review Integration (v2.0):** An external technical review was solicited. The reviewer endorsed the overall direction and recommended the following tightening measures, all of which are adopted in this document:

1. **Root cause label split** (OBSERVED vs HYPOTHESIS) - see §7.4
2. **Phase 0 reinforcement** with source-to-output energy account and training data audit - see §7.4
3. **Architecture constraint tightening** (allow/prohibit/frozen lists) - see §7.5
4. **Offline prototype first, no production unfreeze** - see §7.6
5. **Training data suitability audit** for 1984/CLS - see §8.4.0

**Third-Party v0c Review Integration (v2.1):** A second external review of the v0c formant cascade diagnostic results was solicited. The reviewer accepted v0c as important diagnostic evidence but did not accept "a/o/u residual problem located to harmonic amplitude structure" as final attribution. Key integrations:

6. **v0c accepted as diagnostic evidence only** - not as root cause final judgment - see §7.8
7. **Root cause labels expanded** with VOWEL_DEPENDENT_FORMANT_PICKUP_FAILURE + INSUFFICIENT_HARMONIC_CONTRAST - see §7.4
8. **Pre-training harmonic amplitude ablation gate** mandated before any DR-2 training - see §7.10
9. **Learning objectives refined** based on v0c findings - see §7.9
10. **Failure fallback path** defined - see §7.10
11. **/u/ registered separately as pending confirmation** (154 Hz deviation insufficient to classify as "clear failure" or "recovered") - see §7.8

### 7.2. Hard Constraints

The following must be explicitly provided by DSS's physics chain and must NOT be taken over by the learning module:

- **Articulatory identity** (构音身份)
- **F0** (fundamental frequency)
- **Formant positions** (共振峰位置)
- **Phoneme boundaries** (音素边界)

The learning module is responsible only for "the residual between the physics chain output and identifiable speech." This ensures that even if neural rendering is ultimately introduced, DSS's traceable chain (a19 -> a44 -> PhonemeState -> Kelly-Lochbaum) is not swallowed by a black box.

### 7.3. Acceptance Criteria

Acceptance proceeds via the **Entry-Spec four gates**:

| Gate | Check | Pass Threshold |
|:--|:--|:--|
| Gate 0 | Developer self-check | >= 80% first-listen ID, no systematic confusion |
| Gate 1 | ASR objective pre-screen | Word ID rate >= 0.85 (using SoulX-Singer preprocess model + MCD/PESQ/STOI) |
| Gate 2 | Small-scale rapid listening | Identification rate >= 0.70 (1-2 listeners, 10-15 words) |
| Gate 3 | Formal panel | Pre-registered success criteria met (MUSHRA/ABX, N>=5, ATTESTED) |

**Any gate failure blocks production integration.** No gate may be bypassed or downgraded on the grounds that another gate passed. In particular, ASR improvement alone does not constitute naturalness improvement.

### 7.4. Root Cause Label Split (v2.1 Update)

Per the third-party reviews (v2.0 + v2.1), the root cause designation is split into multiple layers to maintain scientific rigor and provide clear falsification paths:

| Label | Type | Definition | Evidence Status |
|:--|:--|:--|:--|
| **F2_REGION_SALIENCE_DEFICIT** | OBSERVED (v2.2) | Persistent instrument validation (band argmax: F1 in [250,900] Hz, F2 in [1000,2200] Hz) shows vowel-dependent F2 region saliency deficit (-17 to -46 dB), with vowel-specific mismatch pattern (a/i/e H2 over-strong +21 to +28 dB; u globally weak -16.6 dB). Previously labeled OUTPUT_ENVELOPE_COLLAPSE ("all 906 Hz") - reclassified in v2.2 because: (1) the 906 Hz anchor was confirmed as ad-hoc picker artifact (three independent instrument variants: cheaptrick / mcep-24 / smoothed variant all failed to reproduce 906 Hz); (2) FLAT control and CAL arm produce identical F2 picks (mechanistically expected per source-filter theory: F2 peak position determined by vocal tract geometry, independent of source spectrum); (3) PROD arm itself already has in-band F2 peaks on a/i/e (1529/1572/1507, within ~100 Hz of certified values) | Supported by persistent instrument measurements (B6 three-node harmonic tracking); 906 Hz anchor falsified by three instrument variants; reclassification retroactively applied per Research Audit Pre-Requirement §5.5 |
| **EXCITATION_SPECTRAL_COLLAPSE** | HYPOTHESIS (superseded in v2.2) | Previously hypothesized that LF source steep spectral decay (F2 harmonics ≈ -36 dB) + DC offset (24%) causes envelope collapse. Superseded by F2_REGION_SALIENCE_DEFICIT in v2.2 per mechanism alignment (source-filter theory confirms F2 position determined by vocal tract, not source spectrum). Remaining responsibility: source-side harmonic amplitude proportion morphology | High-confidence mechanism hypothesis; superseded by more precise label per v2.2 reclassification |
| **VOWEL_DEPENDENT_FORMANT_PICKUP_FAILURE** | OBSERVED (v2.1) | Pure formant cascade: /i/, /e/ F2 pickup close to certified values (43/67 Hz deviation), while /a/, /o/ significantly deviate (584/424 Hz); /u/ intermediate (154 Hz) - formant position difference alone insufficient to distinguish all vowel pairs | Supported by v0c diagnostic results (see §7.8); pickup failure does not equal formant absence |
| **INSUFFICIENT_HARMONIC_CONTRAST** | HYPOTHESIS (v2.1) | /a/, /o/, /u/ vowel distinction insufficiency may relate to harmonic amplitude structure (H2/H3 differences) and other envelope details. Updated in v2.2: refined to "vowel-specific harmonic amplitude proportion mismatch" (not uniform high-frequency deficiency, but a/i/e H2 over-strong + u globally weak) | High-confidence hypothesis; NOT upgraded to confirmed root cause. Requires pre-training harmonic amplitude ablation (see §7.10) for verification |
| **LF_TEMPORAL_STRUCTURE_DEFICIT** | HYPOTHESIS (v2.2 NEW) | LF source temporal structure deficit: inter-cycle closure / energy envelope / consonant onset missing. Listed as primary suspect after ablation gate P2 fail (static oscillator group v0 insufficient to carry residual arm). Mechanistically grounded in perception literature: word-level intelligibility depends on spectral transitions (spectral transitions) as landmarks (Klatt 1979; Summerfield 1981); steady-state vowels alone lack consonant onsets and VCV transitions | Post-ablation fallback candidate; per source-filter nonlinear coupling (Titze 1994): vocal tract acoustic back-pressure feeds back to vocal fold vibration, producing rich harmonics through nonlinear coupling - decoupled static harmonic source inherently loses temporally structured information |
| **BANDWIDTH_PARAMETER_ANOMALY** | **EXCLUDED (v2.3)** | Waveguide bandwidth parameter anomaly causing F2 region energy absorption. Per de Krom (1993): bandwidth affects at most 1-2 harmonics, while source slope affects a broad band of harmonics - mechanism already determines the expected influence range, satisfying Research Audit Pre-Requirement §5.3 experiment exemption conditions. **B7 diagnostic (v2.3) confirmed all bandwidths normal (52–103 Hz), all peak positions within ≤8 Hz of certified values** — hypothesis excluded. See §7.11 for full results. | B7 bandwidth diagnostic executed (v2.3): all measurements within normal range per de Krom (1993), Kent & Read (2018), Fant classic data. BANDWIDTH_PARAMETER_ANOMALY excluded. Fallback checklist: LF_TEMPORAL_STRUCTURE_DEFICIT = sole remaining primary suspect. |
| **BANDWIDTH_NORMAL** | RESULT label (v2.3): B7 bandwidth diagnostic confirmed all formant peak positions within ≤8 Hz of certified values, all bandwidths 52–103 Hz within literature normal range (de Krom 1993; Kent & Read 2018; Fant). F2/F3 prominence 17–23 dB, no flattening. Vocal tract side fully cleared (peak positions, gain, bandwidth). BANDWIDTH_PARAMETER_ANOMALY excluded. See §7.11 |

**Rationale:** This multi-layer split ensures every step of DR-2 can clearly answer: "Are we fixing an observed fault, or testing an unconfirmed hypothesis?" The v2.1 update adds the vowel-dependent dimension from v0c: even when formant positions are correctly set (i/e success), the output may still be unidentifiable due to harmonic amplitude deficits. This establishes that the problem is layered, not monolithic, and that DR-2's learning target must address both formant-level and harmonic-level dimensions.

**v2.2 Reclassification (F2_REGION_SALIENCE_DEFICIT):** The previous OBSERVED label OUTPUT_ENVELOPE_COLLAPSE ("all 906 Hz") is reclassified in v2.2 based on persistent instrument validation. Three independent instrument variants (cheaptrick, mcep-24 with dim24@16k, smoothed variant) all failed to reproduce the 906 Hz anchor, confirming it as an ad-hoc picker artifact rather than a real acoustic phenomenon. The persistent instrument (band argmax: F1 in [250,900] Hz, F2 in [1000,2200] Hz) reveals the true defect: F2 region saliency deficit (-17 to -46 dB) with vowel-specific mismatch pattern. This reclassification is applied retroactively per the Research Audit Pre-Requirement (§5.5), which mandates that existing sections be updated with mechanism-based citations when new diagnostic evidence becomes available.

**Important caveat (v2.1, updated v2.2):** Pickup failure does not prove formant absence. The 906 Hz peak for /a/, /o/ was confirmed in v2.2 to be an ad-hoc picker artifact (not reproducible by any of three independent instrument variants). The true defect is F2 region saliency deficit with vowel-specific mismatch pattern. Direct measurement of harmonics at source, waveguide input, and final output (B6 three-node tracking) has been completed and results archived in §8.4.1 check 6 and the B6 execution report.

### 7.5. Architecture Constraint Tightening (v2.0 Update)

Per the third-party review, the DR-2 architecture is constrained via three explicit lists:

**Allowed Learning (允许学习):**

- Constrained high-frequency excitation energy
- Smooth source spectral tilt
- Limited periodicity and aperiodicity residuals
- Harmonic amplitude residuals (within bounded scope)

**Prohibited Learning (禁止学习):**

- F0 (fundamental frequency)
- Phoneme boundaries
- Lyrics/phonetic identity
- Independent F1/F2 prediction
- Free spectral filters that can arbitrarily reshape vowel envelopes

**Keep Frozen (保持冻结):**

- Certified GeometryAdapter
- Vocal tract geometry
- Waveguide solver
- Production Neural Renderer (not unfrozen for DR-2)

**Training Supervision:**

- Target歌声 audio with reliable lyrics alignment
- If training objective is used to learn source spectrum, the source target acquisition method and its uncertainty must be explicitly defined

### 7.6. Deployment Scope: Offline Prototype Only (v2.0 Update)

**DR-2 is approved for offline prototype design only. Production Neural Renderer integration is NOT approved at this time.**

This means:

- DR-2 prototype operates in an isolated environment, separate from the production pipeline
- Failure cost is limited to compute and time resources only
- Upon successful validation through all Entry-Spec gates, integration into production is evaluated as a separate change request
- This prevents a repeat of the pattern where "direct production changes" leave no safe rollback path

### 7.7. Architecture Choice Rationale

**Selected: Constrained DDSP-style Harmonic + Noise Source** (option i, constrained variant)

**Not Selected: General Neural Spectral Residual Correction** (option ii)

The third-party review endorsed selecting (i) over (ii) for the following reasons:

- The problem is identified as "source-side harmonic energy deficiency" - DDSP's harmonic oscillator bank is structurally aligned with restoring high-frequency harmonic energy
- DDSP provides a clear constraint boundary: physics chain provides F0, articulatory identity, formant positions, phoneme boundaries; DDSP only fills the verified residual
- General neural spectral residual correction, while more flexible, risks becoming a "black box cover" that could absorb vowel distinction, formant shape, and even phoneme transition features - blurring the boundary between Physics Core and Neural Renderer
- External research (DDSP, SawSing, VISinger 2) supports the architectural choice, but DSS must not copy the learnable filter degrees of freedom from those systems since DSS has already明确规定 that the physics chain controls articulatory identity, F0, formant positions, and phoneme boundaries

### 7.8. v0c Formant Cascade Diagnostic Results (v2.1 New)

**Document Status:** Diagnostic evidence only. Not root cause final judgment.

#### 7.8.1. v0c Test Configuration

Pure formant cascade (v0c) was executed: formant positions from the certification chain were directly injected into the cascade path, bypassing the LF source and waveguide mapping, to measure whether F2 positions could be recovered at the audio output.

#### 7.8.2. F2 Pickup vs Certified F2

| Vowel | F2 Pickup | Certified F2 | Deviation | Judgment |
|:--|:--|:--|:--|:--|
| **/i/** | **1547** | 1590 | **43 Hz** | **PASS** - position matched |
| **/e/** | **1547** | 1480 | **67 Hz** | **PASS** - position matched |
| **/a/** | 906 | 1490 | 584 | **FAIL** |
| **/u/** | 1156 | 1310 | 154 | **PENDING** - intermediate |
| **/o/** | 906 | 1330 | 424 | **FAIL** |

#### 7.8.3. Key Findings

**Finding 1: i/e F2 recovered, a/o/u not recovered - the critical divide.**

i/e F2 deviation only 43/67 Hz, indicating pure formant cascade is effective for these two vowels - the vocal tract transfer function can correctly convey F2 position. a/o/u deviation 424-584 Hz, and consistent with 0/5 substitution results (these units were NEVER heard as anything but 'a'-family even by the cascade), indicating a/o/u problem is not formant position loss but harmonic amplitude structure failing to support vowel distinction.

**Finding 2: "Formant position difference insufficient to distinguish all vowel pairs."**

If formant positions alone could distinguish all vowels, DR-2 would not need to learn harmonic amplitude structure. v0c proves: even when formant positions are correct (i/e), output may still be unidentifiable; even when formant positions are wrong (a/o/u), the root cause is not formant but harmonic amplitude. This directly establishes DR-2's learning target - harmonic amplitude structure (H2/H3 differences etc.) - not formant positions.

**Finding 3: Layered problem structure.**

| Layer | Phenomenon | Responsibility |
|:--|:--|:--|
| L1 | i/e F2 position recoverable | Cascade itself effective; problem in source-side harmonic energy |
| L2 | a/o/u F2 position not recoverable | Harmonic structure overlaps with 'a' family; dual failure of source + amplitude distribution |

/u/ is registered separately as **PENDING** (154 Hz deviation insufficient to classify as "clear failure" or "recovered").

#### 7.8.4. Third-Party Assessment of v0c (v2.1)

The third-party reviewer accepted v0c as important diagnostic evidence but raised three important caveats:

1. **Pickup failure does not equal formant absence.** For /a/ and /o/, 906 Hz could be a stronger peak, harmonic-sampling affected peak, or LPC fitting main peak. Only by F2 pickup results, the true F2 peak disappearance cannot be determined.

2. **i/e success does not equal full vowel identity recovery.** F2 position match is only one acoustic dimension; formant bandwidth, F1/F3, spectral tilt, harmonic amplitude ratios, and temporal dynamics may still affect identification.

3. **"a-family overlap" is currently a descriptive conclusion, not a root cause conclusion.** The 0/5 recognition results are noteworthy, but proving overlap comes from H2/H3 requires direct measurement of these harmonics' amplitudes at source, waveguide input, and final output.

**Third-Party Verdict:** "Pure formant cascade provides positive evidence for /i/, /e/ F2 positions; pickup results for /a/, /o/, /u/ remain insufficient. Current evidence supports further checking harmonic contrast, but has not proven H2/H3 is the unique or main root cause. DR-2 should first conduct constrained offline harmonic amplitude ablation, then decide whether to train."

### 7.9. DR-2 Learning Objective Refinement (v2.1 New)

Based on v0c diagnostic results, the DR-2 residual arm learning targets are refined as follows:

**Primary Target:** Restore H2/H3 and higher harmonic relative amplitude structure. The v0c results demonstrate that formant positions alone cannot guarantee vowel distinguishability - harmonic amplitude contrast is the residual dimension that carries vowel identity information beyond what formant positions provide.

**Secondary Target:** Supplement F2 region harmonic energy density on /a/, /o/, /u/. Where formant cascade fails to recover F2 pickup (a/o/u), the residual arm must address harmonic energy in the F2-adjacent region.

**Not Learning (explicitly excluded):** Formant positions (by physics chain provision; v0c proved i/e effective on formant positions). The learning module must not attempt to "fix" formant positions - that is the physics chain's responsibility.

**Training Data Suitability Warning:** "Having lyrics ground truth ≠ having supervision signals suitable for learning singing excitation spectrum." If the 1984/CLS corpus is primarily speech (non-singing), the model learns "speech excitation spectrum" rather than "singer excitation characteristics at high F0," producing a model that has transferred incorrect priors - more dangerous than not training at all. See §8.4.0 for audit requirements.

### 7.10. Harmonic Amplitude Ablation Gate: Pre-Training Mandatory (v2.1 New)

**This gate MUST be passed before any DR-2 training begins. No exceptions.**

#### 7.10.1. Purpose

Close the causal loop between "harmonic contrast insufficient" hypothesis and actual audio output. Before investing compute in model training, verify that harmonic amplitude modification alone (without changing F0, formant positions, phoneme boundaries, or vocal tract geometry) can recover vowel distinguishability for /a/, /o/, /u/.

#### 7.10.2. Ablation Design

The ablation experiment must satisfy the "change amplitude only, not structure" constraint:

- **Fixed:** F0, phase strategy, vocal tract geometry, certified formants, phoneme boundaries, duration
- **Only varied:** Constrained harmonic amplitude envelope (specifically H2/H3 and F2-region energy)
- **Not allowed:** Improving results by moving F0, changing certified formants, or changing phoneme boundaries

#### 7.10.3. Success Criterion

If **only changing harmonic amplitude** restores /a/, /o/, /u/ distinguishability (measured by both F2 pickup accuracy and ASR identification), then there is strong evidence supporting harmonic amplitude restoration as DR-2's primary learning target, and training may proceed.

#### 7.10.4. Failure Fallback Path

If the ablation **fails** to recover vowel distinguishability when only harmonic amplitude is changed, DR-2 must NOT expand its degrees of freedom. Instead, the following must be re-examined in order:

1. Waveguide loss/dissipation characteristics at F2-adjacent frequencies
2. Formant bandwidth parameters (not just position)
3. Envelope estimator (CheapTrick or equivalent) accuracy at low SNR
4. Peak pickup algorithm validity (is 906 Hz a real peak or artifact?)
5. DC offset chain (24% offset signal definition and propagation)
6. LF source signal definition at waveguide input (volume velocity? derivative? other transformation?)

**Only after exhausting the fallback path and still finding harmonic amplitude as the most likely cause should DR-2 training proceed with expanded learning scope - and even then, only with explicit change request approval.**

#### 7.10.5. Third-Party Support for This Gate

The third-party reviewer explicitly recommended: "I approve submitting this round's evidence and archiving it, but make three adjustments to the next phase... DR-2 first prototype still selects constrained DDSP, but first do diagnostic verification... Add a necessary ablation: only change harmonic amplitude, not harmonic frequency... If only changing harmonic amplitude can recover vowel distinction, there is strong evidence supporting it as DR-2's first learning target. If it cannot recover, re-examine vocal tract bandwidth, envelope representation, or analysis methods, rather than continuing to expand DDSP degrees of freedom."
#### 7.10.6. v2.2 Execution Results: Ablation Gate Outcome

**Execution Date:** 2026-10-25 (post-v2.1)

**P0 Delivery Gate: PASS (<=0.01 dB)**

Attempt #1's "excitation corrupted by lf_flow" issue is confirmed resolved: oscillator bank injected as waveform directly into true source node (bypassing lf_flow's aspiration/energy/normalization chain), audio = CAL + transfer function exact hold (deviation <=0.01 dB). The v0 fix path = synthesize oscillator bank at waveguide input node, bypassing lf_flow entirely.

**P1 Instrument Validation: RE-REGISTRATION REQUIRED**

S1/B5's 906->1562 pickup numbers are **not reproducible** (ad-hoc picker artifact):
- The 906 Hz anchor was never persisted in any instrument; cheaptrick / mcep-24 / smoothed variants all fail to reproduce it
- New persistent instrument (band argmax: F1 in [250,900] Hz, F2 in [1000,2200] Hz) shows:
  - CAL arm: 4/5 in-band, pickup normal
  - FLAT control: pickup identical to CAL - F2 peak position determined by vocal tract, independent of source profile (mechanistically expected per source-filter theory)
  - PROD arm (frozen): already has in-band F2 peaks on a/i/e (1529/1572/1507, within ~100 Hz of certified values)
- **§8.4 OBSERVED label OUTPUT_ENVELOPE_COLLAPSE ("all 906") is not reproducible under persistent instrument** - true defect is F2 region saliency deficit (-17 to -46 dB; u/o no F2 band peak). Reclassification registered pending approval for v2.2 write-in.

**P2 Word-level ASR: FAIL (0/7)**

- The seq_bank bug was discovered during execution: seq_bank was using dB values directly as linear amplitude (0.0 dB -> amplitude 0), meaning all CAL arm waveforms were silence. ASR's "係。" transcription was silence transcription.
- Per anti-bias discipline: discarded buggy version results, fixed, re-ran.
- CAL arm now audible with correct contour, but ASR perception is single sustained vowel.
- **Mechanistic explanation (per perception literature, exempt from repeated experimentation per Research Audit Pre-Requirement §5.3):** Word-level intelligibility depends on spectral transitions (spectral transitions) as "landmarks" (Klatt 1979; Summerfield 1981). Pure vowel steady-state lacks consonant onsets (initial consonant) and VCV transitions - ASR cannot recognize words. This ablation arm only changed harmonic amplitude, did not restore consonant onsets and VCV transitions. The P2 fail is **mechanistically expected** - not an "experiment failure" but rather the experimental design itself did not provide the necessary conditions for word-level intelligibility.

**Fallback Path Status (per §7.10.4):**

| Item | Status |
|:--|:--|
| Loss (B2/B3+C group) | Excluded |
| DC offset (B4) | Excluded |
| Excitation injection corruption (attempt #1) | Fixed and passed P0 |
| Envelope estimator (processed) | Handled |
| Pickup validity confirmation | Deficient - ad-hoc picker artifact (see P1 above) |
| **Bandwidth parameters** | **Not tested - next diagnostic candidate** |
| **LF temporal structure** (per-cycle closure/energy envelope/consonant onset missing) | **Primary suspect** |

**v2.2 Ruling:** Fallback path initiated. Per §7.10.4, DR-2 must NOT expand degrees of freedom. Next step: bandwidth diagnostic (literature review per de Krom 1993 + signal analysis to check waveguide bandwidth parameters' effect on F2-region harmonics) - cost: low (pure analysis, no model training). If bandwidth normal -> evaluate trained v1 (requires change request approval per §7.10.4).

**seq_bank Bug Record:** CAL arm wav all silence (dB value used directly as linear amplitude, 0.0 dB -> amplitude 0). ASR's "係。" was silence transcription. Per Research Audit Pre-Requirement §5.2 Layer 3: engineering bugs do not constitute "mechanism unknown" - they are implementation deviations from mechanism, must be caught via dimension audits and unit tests. All intermediate conclusions based on buggy-version CAL arm marked as "pending verification."

---



---

## 7.11. B7 Bandwidth Diagnostic (v2.3 New)

**Document Status:** Diagnostic execution results. BANDWIDTH_PARAMETER_ANOMALY excluded.

### 7.11.1. Research Audit (per §5.4)

**Mechanism Principles:**

- **de Krom (1993)** JSHR 36, 1034–1047: Bandwidth affects at most 1–2 harmonics, never broadband; F1 bandwidth broadening is a byproduct of breathiness. Source slope and bandwidth are separable in their harmonic influence patterns.
- **Fant classic data:** Vowel bandwidths approximately 50 Hz.
- **Kent & Read (2018)** review: Measured vowel bandwidths 12–60 Hz (speech), wider in singing.
- **Fleischer et al. (2015):** Formant frequencies and bandwidths of the vocal tract transfer function (Springer).
- **Sundberg (2001):** Level and center frequency of the singer's formant (ScienceDirect).

**Literature Solutions:**

- de Krom (1993): bandwidth vs. source slope are separable; bandwidth affects narrow harmonic range (at most 1–2 harmonics). This mechanism already determines the expected influence range of bandwidth anomalies → satisfies Research Audit Pre-Requirement §5.3 experiment exemption conditions. If system bandwidths are within normal range, they cannot cause broadband F2-region energy loss.

**Conclusions Determinable in Advance:**

- Bandwidth affects at most 1–2 harmonics (de Krom 1993) → if system bandwidths are in normal range, BANDWIDTH_PARAMETER_ANOMALY is excluded as a cause of broadband F2-region energy loss.
- Therefore, measuring actual system bandwidths directly tests (and potentially falsifies) the BANDWIDTH_PARAMETER_ANOMALY hypothesis.

**Questions Still Requiring Experimental Quantification:**

- None for bandwidth hypothesis — B7 directly measures system bandwidths and falsifies the hypothesis if normal.

**Engineering Implementation Risk Points:**

- Linear sweep window must cover full recording to avoid F1 region being outside sweep energy window (confirmed: initial window [0.08, 0.40] s excluded F1 energy; corrected to full-record window).

### 7.11.2. Execution Results

Linear frequency sweep 100→5000 Hz through identical downstream chain. |H| division method to estimate transfer function, reading −3/−6 dB bandwidths.

**Initial instrument issue (corrected):** C0 internal window [0.08, 0.40] s on 0.45 s linear sweep covered only ~971–4456 Hz — the F1 row (460–645 Hz) fell outside the sweep energy window, making division readings invalid for F1 (F2/F3 rows valid, judgment unchanged). A false "LF shelf" artifact was recorded and subsequently retracted. Corrected to full-record window; all readings clean.

| | F1 measured/certified (bandwidth) | F2 measured/certified (bandwidth) | F3 measured/certified (bandwidth) |
|:--|:--|:--|:--|
| a | 635.9/644.6 (69) | 1494.2/1493.8 (69) | 2646.2/2650.5 (81) |
| i | 493.2/490.0 (52) | 1593.1/1593.0 (65) | 2737.4/2744.8 (71) |
| u | 457.9/462.1 (55) | 1310.2/1305.5 (55) | 2767.0/2769.3 (69) |
| e | 551.8/548.2 (61) | 1483.1/1481.4 (63) | 2768.7/2766.2 (78) |
| o | 582.4/580.3 (67) | 1333.7/1328.7 (74) | 2709.8/2709.3 (103) |

**Key findings:**

- **15/15 formant peak positions within ≤8 Hz of certified values.**
- **Bandwidths 52–103 Hz — all within literature normal range** (de Krom 1993; Kent & Read 2018; Fant).
- **F2/F3 prominence 17–23 dB — no flattening.**
- **Vocal tract side fully cleared:** peak positions, gain (B2/B3), and bandwidth (B7) all normal.

### 7.11.3. Conclusion: BANDWIDTH_PARAMETER_ANOMALY Excluded

**BANDWIDTH_PARAMETER_ANOMALY: EXCLUDED (v2.3).** All three vocal-tract-side parameters cleared: peak positions (certified d_id 0.006), gain (B2/B3 etc.), bandwidth (B7).

**Fallback checklist final state:**

| Item | Status |
|:--|:--|
| Loss (B2/B3+C group) | Excluded |
| **Bandwidth (B7)** | **EXCLUDED (v2.3)** |
| Envelope estimator | Handled |
| Pickup validity | Deficient — ad-hoc picker artifact retired (see §7.10.6) |
| DC offset | Excluded |
| **LF temporal structure** | **SOLE REMAINING PRIMARY SUSPECT** |

### 7.11.4. Trained-v1 Change Request Ruling

**Decision: APPROVED with conditions.**

The trained-v1 change request — learning the excitation waveform (including temporal structure) — is approved as an **offline prototype only**, subject to §7.5 allow/prohibit/frozen lists:

**Allowed Learning:**

- Constrained high-frequency excitation energy (including temporal structure learning)
- Smooth source spectral tilt
- Limited periodicity and aperiodicity residuals
- Harmonic amplitude residuals (within bounded scope)

**Prohibited Learning:**

- F0 (fundamental frequency)
- Phoneme boundaries
- Lyrics/phonetic identity
- Independent F1/F2 prediction
- Free spectral filters that can arbitrarily reshape vowel envelopes

**Keep Frozen:**

- Certified GeometryAdapter
- Vocal tract geometry
- Waveguide solver
- Production Neural Renderer (not unfrozen for DR-2)

**Conditions:**

1. Training data suitability audit (§8.4.0) must be completed before training begins.
2. All Entry-Spec gates (Gate 0–3) must be passed; no gate may be bypassed or downgraded.
3. The prototype operates in an isolated environment, separate from the production pipeline; failure cost limited to compute and time resources only.
4. Production integration requires a separate change request (not part of DR-2 approval).
5. If training fails to improve word-level ASR above the P2 ablation baseline (0/7), the fallback path must be re-examined. **Note (2026-10-27): B1p55 confirmed the aspiration regression is from the burst band re-calibration, not from a perceptual deficit — see §5.13.5 case study addendum** — DR-2 must NOT expand degrees of freedom beyond the approved scope.

**Rationale:** With all bandwidth parameters confirmed normal (B7), the LF temporal structure deficit is the sole remaining hypothesis among the registered candidates. The trained-v1 approach directly targets this hypothesis by learning the excitation waveform including temporal structure (per-cycle closure, energy envelope, consonant onsets), grounded in perception literature on spectral transitions as landmarks (Klatt 1979; Summerfield 1981) and Titze's nonlinear source-filter coupling. This is the most targeted intervention remaining within the approved DR-2 architecture. The offline prototype constraint ensures failure cost is bounded per §7.6.

**Per §7.10.4:** This is a明确的变更请求决策点. Approval initiates v1 preregistration. Production Neural Renderer remains unfrozen.


## 8. DR-2 Phase 0: WORLD Equivalence Comparison and Energy Account

### 8.1. Rationale

Group E (WORLD resynthesis) achieves near-natural performance, proving the parametric vocoder itself works fine. The question then becomes: **where exactly in the DSS chain is the problem?** The answer requires comparing DSS output against WORLD's equivalence chain to identify which环节 falls below WORLD's identifiable baseline.

### 8.2. Phase 0 Placement: Embedded in DR-2, Not a Separate Pre-Approval Gate

**Phase 0 (WORLD equivalence comparison + energy account) should be embedded as a diagnostic step within the DR-2 pre-registration, NOT as a separate pre-approval gate that blocks DR-2立项.**

**Reasoning:**

- DR-2's essence is "constrained learning residual" - it needs to answer: given that the physics chain explicitly provides articulatory identity, F0, formant positions, and phoneme boundaries, how much can the learning module fill?
- WORLD comparison alone cannot directly provide DR-2's hard constraints; it can only tell you where DSS falls below WORLD's identifiable baseline.
- **But WORLD comparison determines how DR-2's residual is defined:** If the envelope has collapsed, the residual should be constrained to envelope correction; if the envelope is normal but the excitation is distorted, the residual should be constrained to the source end.
- Therefore: WORLD comparison is worth doing, but not worth standalone立项 to slow down DR-2. It should serve as DR-2's pre-diagnostic, not pre-approval gate.

This approach avoids both returning to the old pattern of "repeated experiments" and the risk of DR-2 defining the wrong residual from the start.

### 8.3. Cross-Chain Equivalence Table

| Dimension | WORLD Side | DSS Side - Items to Verify |
|:--|:--|:--|
| **Excitation Source** | Pulse train + aperiodic noise, controlled by F0 | LF source phase continuity, closure instant, Glottal Flow waveform - check for abnormal harmonics / DC offset |
| **Spectral Envelope** | Estimated by CheapTrick, carries vowel/consonant identity | Waveguide reflection coefficients -> spectral envelope stability; check if e/i F2/F3 are suppressed toward 'a' family |
| **Aperiodic Component** | Aperiodicity controls frication, plosion, breathiness | Check if DSS noise/turbulence model is missing; check if voiceless segments are over-periodized |
| **Temporal Structure** | Frame-level envelope continuity, smooth F0 trajectory | Check PhonemeState switching, phoneme boundaries, transitions for breaks or transient distortion |
| **Output Representation** | Time-domain waveform directly recognizable by ASR/humans | Check DSS output for envelope saturation, clipping, formant trailing, frame-to-frame jumps |

### 8.4. Phase 0 Execution Steps (v2.1 Updated)

#### 8.4.0 Step 0: Training Data Suitability Audit (NEW in v2.0)

Per the third-party review: "Having lyrics ground truth ≠ having supervision signals suitable for learning singing excitation spectrum."

Before any training begins, the following must be audited and documented:

- **Actual content of 1984/CLS corpus:** Is it primarily singing or speech? What is the vocal range?
- **Vocal production mode:** Does the corpus match the target singing style, or is it predominantly spoken/semi-spoken?
- **Alignment quality:** Quality of lyrics-to-audio alignment (phoneme-level, frame-level)
- **Suitability assessment:** Can this corpus alone prove the model learned the target singer's excitation characteristics at high F0? If the corpus is primarily speech, it provides partial articulatory supervision but cannot alone prove learning of singing-specific excitation properties

**This audit must be completed and documented before Phase 0 Step 1 begins.** If the audit reveals significant mismatch, the training data plan must be revised before proceeding.

#### 8.4.1 Phase 0 Pre-Training: Source-to-Output Energy Account (NEW in v2.0)

Per the third-party review, before any model training, the following 5 checks must be completed to close the "energy account" from source to output:

1. **Normalization baseline confirmation:** Is the LF source's -36 dB value referenced to fundamental frequency, peak, or other normalization baseline?
2. **Per-node amplitude tracking:** What are the actual amplitudes of individual harmonics near F2 at the source output, waveguide input, and final audio output?
3. **Waveguide gain/loss verification:** What is the current waveguide's gain, loss, and output sampling at F2-adjacent frequencies - does it match expectations?
4. **DC offset tracing:** What is the origin of the 24% DC offset - signal definition, normalization, or injection method? Does it affect the effective AC excitation?
5. **Controlled excitation boost validation:** For identical vocal tract and identical F0, does boosting excitation high-frequency energy restore expected vowel envelope differentiation?

**v2.1 Addition - H2/H3 Relative Amplitude Tracking:** In addition to the above 5 checks, the following must be added to the energy account:

6. **H2/H3 relative amplitude tracking at three nodes:** Source output, waveguide input, and final audio output - measure H1 through H5 absolute and relative amplitudes for each of the five vowels (/i/, /e/, /a/, /u/, /o/). Compare natural speech harmonic structure with DSS output to quantify the exact harmonic contrast deficit that DR-2 must learn to fill.

**This phase requires only existing implementation signal analysis and controlled offline computation - no large model training needed.** It helps distinguish "source lacks energy" from "energy passes through physics chain but is not correctly expressed" - two fundamentally different problems.

#### 8.4.2 Step 1: Spectral Envelope - Does it Carry Phonemic Identity?

Extract spectral envelopes from both DSS output and natural audio using CheapTrick (or equivalent) and overlay on the same plot.

- If e/i F2/F3 peak positions have collapsed toward 'a': the problem lies primarily in the vocal tract / waveguide mapping.
- If envelope peak positions are basically correct but ASR still scores 0/14: the problem lies more likely in the excitation source or aperiodic components.

#### 8.4.3 Step 2: Excitation Source - Does it "Sound Like Speech"?

Examine LF source output: check for abnormal sub-harmonics, periodicity breaks, closure instant overshoot. WORLD's excitation is simple but guarantees stable pulse structure and reasonable aperiodicity; if DSS's source is unstable from the start, even a correct waveguide will sound like filler words.

#### 8.4.4 Step 3: Waveguide Reflection Coefficients - Physically Valid?

Kelly-Lochbaum waveguide is sensitive to reflection coefficients. Check for |r| >= 1, fractional delay interpolation instability, insufficient sampling rate - all of which can distort formants or produce non-speech-like spectral structures.

#### 8.4.5 Step 4: CV Template and PhonemeState Transitions

Check if envelope jumps occur at phoneme boundary switches - ASR loses segmental cues; this is more fatal than individual static vowel errors because the entire segment gets classified as "non-lexicalized vocalization."

#### 8.4.6 Step 5: Minimal Isolation Experiments

Run two isolation syntheses:

- **DSS F0 + WORLD envelope + WORLD aperiodicity**
- **WORLD F0 + DSS envelope**

Whichever path loses scores localizes the responsibility to "source" vs. "filter."

### 8.5. How Phase 0 Results Determine DR-2 Residual Arm Morphology

| Phase 0 Finding | DR-2 Residual Arm Priority |
|:--|:--|
| Envelope collapsed | Prioritize spectral envelope / formant position and bandwidth correction |
| Envelope normal but excitation distorted | Prioritize LF source / periodicity structure / aperiodic component correction |
| Both deviate | DR-2 must constrain both source and filter ends, but must not release phoneme identity |

### 8.6. DC Offset Handling (v2.0 Update)

The 24% DC offset is a significant implementation alert. Per the third-party review:

- The DC offset should be investigated as a **separate fix item**, not dependent on the learning module
- Priority: Investigate and fix via physics/engineering means first (check signal definition, normalization, injection method)
- If engineering fix is confirmed infeasible, the DC offset penalty term may be added to the loss function as a constraint
- The signal definition at the waveguide input must be clarified before the DC offset can be properly classified as root cause or symptom

## 9. Complete Experiment Pipeline: Current State and Next Steps

### 9.1. Current State Snapshot

| Item | Status |
|:--|:--|
| Formal verdict | **P-A_FAIL**, pooled 0.2714, CI [0.18, 0.39], non-inferiority failure, 5/5 listeners valid |
| Render version | **Frozen** - no render may enter any listening test without passing Gate 0-2 |
| Entry Specification | **Adopted and active**: Gate 0 self-check -> Gate 1 ASR pre-screen -> Gate 2 rapid listening -> Gate 3 panel |
| C1-B B-m1/B-m2 | **Executed**: envelope distance metric saturated at current reference set; B-m3 not opened |
| Gate 1 ASR baseline | **Complete**: Qwen3-ASR Cantonese, 0/14, triple consistency confirmed |
| Phase B | **Executed**: traditional levers show zero movement, TRADITIONAL_LEVER_INSUFFICIENT triggered |
| DR-2 | **Approved (v2.3)**: Third-party reviews (v2.0 + v2.1) integrated; root cause labels split (6 labels, 1 excluded); v0c diagnostic results archived; pre-training harmonic amplitude ablation gate executed (P0 pass/P1 re-register/P2 fail); B7 bandwidth diagnostic completed (all normal, BANDWIDTH_PARAMETER_ANOMALY excluded); trained-v1 change request approved as offline prototype (§7.11.4); LF_TEMPORAL_STRUCTURE_DEFICIT = sole remaining primary suspect; offline prototype scope defined; /u/ pending confirmation |
| v0c diagnostic | **Completed**: Pure formant cascade shows vowel-dependent F2 pickup failure (i/e pass, a/o/u fail, u pending) - see §7.8 |
| Next step | Execute Phase 0.5 (data audit + energy account incl. H2/H3 tracking) -> Execute Phase 0 (WORLD comparison) -> Define DR-2 residual arm morphology based on Phase 0 results -> Execute trained v1 prototype (approved per §7.11.4, offline only) -> Accept via Entry-Spec four gates |

### 9.2. Execution Order

1. **Phase 0.5: Training data audit + Source-to-output energy account** (v2.0, must complete before Phase 0); v2.1 addition: H2/H3 relative amplitude tracking at three nodes (source output, waveguide input, final audio)
2. **Execute Phase 0: WORLD equivalence comparison** (spectral envelope / F0 / aperiodicity side-by-side comparison + minimal isolation experiments)
3. **Phase 0 results determine DR-2 residual arm morphology**
4. **MANDATORY GATE: Harmonic Amplitude Ablation** (v2.1 NEW - must pass before any DR-2 training; see §7.10)
   - Fix F0, phase strategy, vocal tract geometry, certified formants, phoneme boundaries, duration
   - Only vary constrained harmonic amplitude envelope (H2/H3 + F2 region)
   - Success: only harmonic amplitude change restores a/o/u distinguishability -> proceed to training
   - Failure: do NOT expand DR-2 degrees of freedom; follow fallback path (§7.10.4)
5. **Execute trained v1 offline prototype** (approved per §7.11.4: learning excitation waveform including temporal structure, constrained per §7.5 allow/prohibit/frozen lists, isolated from production)
6. **Acceptance via Entry-Spec four gates** (Gate 0 self-check -> Gate 1 word-level ASR >= 0.85 -> Gate 2 rapid listening -> Gate 3 panel)
7. **Production integration evaluation** (separate change request, not part of DR-2 approval)

### 9.3. Four-Direction Diagnostic Priority

Within the Entry-Spec gate chain, each candidate intervention is tested sequentially. Every modification must pass Gate 0/1 before entering any listening test:

| Priority | Direction | Rationale |
|:--|:--|:--|
| **1 (highest)** | Vowel formant position and bandwidth | Directly corresponds to e/i->a confusion axis |
| **2** | Source spectral tilt and closure characteristics x F0 | Second-order effect on vowel identity |
| **3** | Periodicity variation and noise model | Aperiodic component quality |
| **4** | Transition dynamics (consonant->vowel) | Segmental boundary integrity |

---

## 10. Revision History

| Version | Date | Author | Description |
|:--|:--|:--|:--|
| 1.0 | 2026-10-25 | DSS Team | Initial publication. Compiles all verdicts, C1-B measurement results, Gate 1 ASR baseline, Phase B findings, DR-2 approval, and WORLD comparison strategy into a single comprehensive document. |
| **2.0** | **2026-10-25** | **DSS Team** | **Third-party review integration. Key changes: (1) Root cause label split: OBSERVED: OUTPUT_ENVELOPE_COLLAPSE + HYPOTHESIS: EXCITATION_SPECTRAL_COLLAPSE (§8.4); (2) Phase 0 reinforced with Step 0 Training Data Audit and Pre-Training Energy Account (§8.4.0, §8.4.1); (3) Architecture constraint tightening with allow/prohibit/frozen lists (§7.5); (4) Deployment scope restricted to offline prototype only, production Neural Renderer not unfrozen (§7.6); (5) DC offset handling strategy defined (§8.6); (6) Architecture choice rationale documented with external reference context (§7.7); (7) Execution order updated to include Phase 0.5 (§9.2); (8) Acceptance criteria strengthened with explicit block conditions (§7.3).** |
| **2.1** | **2026-10-25** | **DSS Team** | **v0c diagnostic integration + third-party v0c review + harmonic amplitude ablation gate. Key changes: (1) v0c pure formant cascade diagnostic results archived as §7.8 with F2 pickup table (i/e pass, a/o/u fail, u pending); (2) Root cause labels expanded from 2 to 4: added VOWEL_DEPENDENT_FORMANT_PICKUP_FAILURE (OBSERVED) and INSUFFICIENT_HARMONIC_CONTRAST (HYPOTHESIS) (§7.4); (3) DR-2 learning objectives refined based on v0c: primary target = harmonic amplitude structure restoration, secondary target = F2 region energy on a/o/u, formant positions explicitly excluded (§7.9); (4) Pre-training Harmonic Amplitude Ablation Gate mandated as mandatory gate before any DR-2 training, with success criterion and failure fallback path (§7.10); (5) Phase 0 energy account extended with H2/H3 relative amplitude tracking at three nodes (§8.4.1); (6) Execution order updated to include ablation gate as step 4 (§9.2); (7) Third-party v0c assessment with three caveats archived (§7.8.4); (8) /u/ registered separately as pending confirmation (§7.8.3); (9) Appendix B definitions updated.** |
| **2.2** | **2026-10-25** | **DSS Team** | **Research Audit Pre-Requirement adoption + v0c reclassification + ablation execution results + instrument governance. Key changes: (1) New §5 Research and Mechanism Alignment Pre-Requirement (Mandatory) adopted as project-level development discipline, with three-layer alignment mechanism (mechanism principle / literature solution / engineering implementation) and experiment exemption conditions; (2) §7.4 root cause labels reclassified: OUTPUT_ENVELOPE_COLLAPSE -> F2_REGION_SALIENCE_DEFICIT (v2.2 new), EXCITATION_SPECTRAL_COLLAPSE superseded; two new HYPOTHESIS labels added: LF_TEMPORAL_STRUCTURE_DEFICIT and BANDWIDTH_PARAMETER_ANOMALY (§7.4); (3) Pre-training Harmonic Amplitude Ablation Gate executed: P0 pass (<=0.01 dB), P1 re-registration required (ad-hoc picker artifact falsified), P2 fail (0/7 word-level ASR, mechanistically expected per perception literature); seq_bank dB-to-linear bug recorded (§7.10.6); (4) Fallback path initiated: bandwidth diagnostic first (literature review per de Krom 1993 + signal analysis); (5) DR-2 learning objectives tightened: primary target = restore vowel-specific harmonic amplitude proportion morphology; (6) Instrument governance: all ad-hoc pickers retired, persistent instrument (band argmax) registered; (7) Production Neural Renderer remains unfrozen; (8) Execution order updated with bandwidth diagnostic step (§9.2); (9) Section renumbering: new §5 inserted, original §5-§9 -> §6-§10; (10) Appendix B definitions updated.** |
| **2.3** | **2026-10-25** | **DSS Team** | **B7 Bandwidth Diagnostic results + BANDWIDTH_PARAMETER_ANOMALY excluded + Trained-v1 Change Request approved. Key changes: (1) New §7.11 B7 Bandwidth Diagnostic section: Research Audit per §5.4 (de Krom 1993 + Kent & Read 2018 + Fant); execution results — 15/15 formant peak positions within ≤8 Hz of certified values, bandwidths 52–103 Hz all normal; instrument issue (window artifact) identified and corrected; BANDWIDTH_PARAMETER_ANOMALY EXCLUDED (§7.11); (2) Fallback checklist complete: LF_TEMPORAL_STRUCTURE_DEFICIT = sole remaining primary suspect; (3) Trained-v1 Change Request APPROVED with conditions: offline prototype only, learning excitation waveform including temporal structure, subject to §7.5 constraints, must pass all Entry-Spec gates (§7.11.4); (4) §7.4 BANDWIDTH_PARAMETER_ANOMALY row updated to EXCLUDED status; (5) §9.1 Current State updated; (6) §9.2 Execution Order updated (step 5 = trained v1 prototype); (7) Appendix A checklist updated; (8) Appendix B definitions updated (BANDWIDTH_NORMAL added).** |
| **2.4** | **2026-10-25** | **DSS Team** | **§5.9–§5.12 change text adopted (Scenario A — direct successors to §5.5; the round-9 anti-premature-exclusion provisions were NOT adopted in this edition and remain available as a future §5.6–§5.9 insertion, at which point §5.9–§5.12 renumber to §5.10–§5.13). Key changes: (1) §5.9 Theoretical Dimension Expansion Principle — composite primary-suspect hypotheses must be decomposed into sub-dimensions evaluated on system coverage / literature support / independent verifiability BEFORE any experiment or training; LF_TEMPORAL_STRUCTURE_DEFICIT expanded into 7 sub-dimensions with the coverage-gap rule; (2) §5.10 Aggregated Metric Decomposition Requirement — five sub-metrics (vowel / consonant distinguishability, syllable boundary clarity, F0 trackability, speaker identity) mandatory on any trained-v1 success claim; failure on a sub-metric triggers dimension-localized diagnostics, not blanket rejection; (3) §5.11 Parallel Path Exploration Obligation — ≥1 low-cost alternative path (≤10% cost, independent signal, bounded scope, no production risk) approved alongside any primary path; Path A (pre-trained model one-shot inference) registered for the trained-v1 training period; (4) §5.12 Architecture-Level Fallback Registration — framework armed with trigger conditions and feasibility-study deliverables; Production Neural Renderer remains frozen until a formal change request; (5) Executive Summary item 11 added; (6) Appendix B definitions added; (7) study DR §15.1/§16 amended accordingly (dimension expansion + sub-metrics + parallel path registered).** |
| **2.5** | **2026-10-26** | **DSS Team** | **§5.13 Evaluation Instrument Coverage Completeness Requirement adopted per ruling DR-2-HYB-001 (HYB_GO closure). Key changes: (1) New §5.13 with the formal instrument-coverage audit (dimension mapping / coverage confirmation / gap analysis with BLOCKING-WARNING-INFO severities / independent reviewer) and the C1-C5 audit checklist; (2) §5.13.5 canonical case study 'The Finals-Only Trap' archived; (3) Executive Summary item 12 added (HYB_GO closure: 0/7 → 4/7 with real characters 得/做/不; source quality PASSES; finals-only ceiling confirmed); (4) ruling effect clauses in force: finals-only sequences retired as word-intelligibility acceptance instruments; hybrid script = interim Gate-1 instrument; certification-chain request (PCF1 finals → CV full syllables) is the prioritized root fix (out of DR-2 scope); (5) Appendix B definitions added; (6) Scenario A numbering (§5.13 direct successor to §5.12).** |

---

## Appendix A: Quick Reference Checklist

| Gate | Check | Tool/Method | Effort | Pass Threshold |
|:--|:--|:--|:--|:--|
| 0 | Developer self-check | Human listening | 5-15 min | >= 80% first-listen ID, no systematic confusion |
| 1 | ASR objective pre-screening | Qwen3-ASR Cantonese (qwen_asr package) + SoulX-Singer preprocess model + MCD/PESQ/STOI | < 5 min (automated) | Word ID rate >= 0.85, no metric degradation |
| 2 | Small-scale rapid listening | 1-2 listeners, 10-15 words | 5-10 min | Identification rate >= 0.70 |
| 3 | Formal panel | MUSHRA/ABX, N>=5, ATTESTED | 1-3 hours | Pre-registered success criteria met |
| DR-2 Phase 0 | WORLD equivalence comparison | CheapTrick envelope extraction + minimal isolation synthesis | Variable | Determines DR-2 residual arm morphology |
| **DR-2 Phase 0.5 (NEW in v2.0)** | **Training data audit + Energy account (incl. H2/H3 tracking)** | **Corpus analysis + signal chain tracing** | **Variable** | **Must pass before Phase 0 begins** |
| **DR-2 Harmonic Amplitude Ablation (NEW in v2.1)** | **Pre-training ablation: only change harmonic amplitude, not structure** | **Controlled synthesis with fixed F0/formants/boundaries; vary only harmonic amplitude envelope** | **Variable** | **Must pass before any DR-2 training; if fail, follow fallback path §7.10.4. RESULT: P2 FAIL (0/7)** |
| **Research Audit (NEW in v2.2)** | **Pre-phase mandatory review: confirm third-party literature/mechanisms can predetermine cause before experiment** | **Three-layer alignment: mechanism principle / literature solution / engineering implementation** | **Variable** | **Must complete before any new phase/experiment/fix proposal; see §5** |
| **Bandwidth Diagnostic (NEW in v2.2, COMPLETED in v2.3)** | **Post-ablation-fail diagnostic: literature review (de Krom 1993) + signal analysis of waveguide bandwidth parameters — COMPLETED (v2.3): all normal, BANDWIDTH_PARAMETER_ANOMALY excluded** | **Check waveguide bandwidth parameters effect on F2-region harmonics; linear sweep 100->5000 Hz, |H| division method** | **Low (pure analysis)** | **COMPLETED (v2.3). Next: trained v1 prototype per §7.11.4** |

---

## Appendix B: Definitions

| Term | Definition |
|:--|:--|
| **DSS** | Differential Singing Synthesis - the project's parametric singing synthesis pipeline |
| **Panel** | A formal listening test with N >= 5 listeners, ATTESTED status, producing statistically valid results |
| **ATTESTED** | Listener status confirming the listener completed all sessions with valid responses |
| **Confusion Axis** | A systematic pattern where one phoneme is consistently misidentified as another (e.g., e/i -> a) |
| **Gate** | A mandatory checkpoint in the experiment entry pipeline |
| **WER** | Word Error Rate - ASR-measured word recognition error rate |
| **CER** | Character Error Rate - ASR-measured character recognition error rate |
| **MCD** | Mel Cepstral Distortion - objective measure of spectral envelope quality |
| **PESQ** | Perceptual Evaluation of Speech Quality - objective measure of speech quality |
| **STOI** | Short-Time Objective Intelligibility - objective measure of speech intelligibility |
| **MUSHRA** | Multiple Stimuli with Hidden Reference and Anchor - standardized listening test methodology |
| **ABX** | Forced-choice listening test methodology comparing two stimuli against a reference |
| **CI/CD** | Continuous Integration / Continuous Deployment - automated build and test pipeline |
| **P-A_FAIL** | Formal panel-level failure determination under Verdict (a) - pool identification rate fails non-inferiority against natural baseline |
| **TRADITIONAL_LEVER_INSUFFICIENT** | Judgment that traditional adjustment levers (LF source parameters, loss bandwidth) produce no measurable improvement on valid instruments |
| **REPRESENTATION_ROBUST** | Judgment that the envelope distance signal is genuine and not an FFT/harmonic sparsity artifact |
| **DR-2** | Decision Record 2 - Neural Renderer / Constrained Learning Residual (approved for offline prototype only per v2.0; pre-training ablation gate required per v2.1; trained-v1 change request approved per v2.3 §7.11.4) |
| **Phase 0** | WORLD Equivalence Comparison + Source-to-Output Energy Account - diagnostic steps embedded within DR-2 pre-registration |
| **Phase 0.5** | Training Data Suitability Audit + Energy Account (incl. H2/H3 tracking) - mandatory pre-phase for DR-2 (NEW in v2.0, extended in v2.1) |
| **Entry Specification** | The four-gate experiment entry specification (DSS-SPEC-RQ-001) |
| **Qwen3-ASR** | Qwen3-ASR-1.7B - the ASR model used for Gate 1 baseline, accessed via official qwen_asr package |
| **WORLD** | A parametric speech synthesis system using F0 + spectral envelope + aperiodicity analysis-synthesis chain |
| **CheapTrick** | A spectral envelope estimation algorithm used as alternative to WORLD's envelope extraction |
| **LF Source** | Lute-like Source / Glottal source model in the DSS pipeline |
| **Kelly-Lochbaum** | A waveguide filter structure used in DSS for vocal tract simulation |
| **CV Template** | Consonant-Vowel template system in DSS for phoneme-specific synthesis |
| **Residual** | The difference between physics chain output and identifiable speech, to be learned by the neural module in DR-2 |
| **OUTPUT_ENVELOPE_COLLAPSE** | OBSERVED label: the actual rendered audio exhibits spectral envelope collapse (all vowels concentrated around ~906 Hz single peak) |
| **EXCITATION_SPECTRAL_COLLAPSE** | HYPOTHESIS label: the LF source's steep spectral decay causes the envelope collapse - high-confidence mechanism requiring verification |
| **VOWEL_DEPENDENT_FORMANT_PICKUP_FAILURE** | OBSERVED label (v2.1): pure formant cascade shows vowel-dependent F2 pickup failure - /i/, /e/ close to certified values, /a/, /o/ significantly deviate, /u/ intermediate (see §7.8) |
| **INSUFFICIENT_HARMONIC_CONTRAST** | HYPOTHESIS label (v2.1): /a/, /o/, /u/ vowel distinction insufficiency may relate to harmonic amplitude structure (H2/H3 differences) - not upgraded to confirmed root cause (see §8.4) |
| **DDSP** | Differentiable Digital Signal Processing - framework combining interpretable DSP modules with learned models |
| **Offline Prototype** | DR-2 implementation in isolated environment, separate from production pipeline; failure cost limited to compute/time only |
| **Harmonic Amplitude Ablation** | v2.1 mandatory pre-training gate: controlled experiment fixing all parameters except harmonic amplitude envelope, testing whether harmonic amplitude change alone can restore vowel distinguishability (see §7.10) |
| **v0c** | v0c formant cascade diagnostic: pure formant cascade test measuring F2 pickup accuracy at audio output vs. certified formant values (see §7.8) |
| **F2_REGION_SALIENCE_DEFICIT** | OBSERVED label (v2.2): vowel-dependent F2 region saliency deficit (-17 to -46 dB) with vowel-specific mismatch pattern (a/i/e H2 over-strong +21 to +28 dB; u globally weak -16.6 dB). Supersedes OUTPUT_ENVELOPE_COLLAPSE per persistent instrument validation (three independent instrument variants failed to reproduce 906 Hz anchor) (see §7.4) |
| **LF_TEMPORAL_STRUCTURE_DEFICIT** | HYPOTHESIS label (v2.2): LF source temporal structure deficit including inter-cycle closure, energy envelope, and consonant onset missing. Primary suspect after ablation gate P2 fail. Mechanistically grounded in perception literature on spectral transitions as landmarks and Titze nonlinear source-filter coupling (see §7.4) |
| **BANDWIDTH_PARAMETER_ANOMALY** | **EXCLUDED (v2.3)**: waveguide bandwidth parameter anomaly causing F2 region energy absorption. B7 diagnostic (v2.3) confirmed all bandwidths normal (52–103 Hz), all peak positions within ≤8 Hz of certified values — hypothesis excluded. Per de Krom (1993), bandwidth affects at most 1-2 harmonics (see §7.4, §7.11) |
| **Research Audit** | Mandatory pre-phase review per §5: confirmation whether third-party literature/mechanisms/principles can predetermine cause or technical solution before initiating new experiments. Comprises three-layer alignment (mechanism principle, literature solution, engineering implementation) and experiment exemption conditions |
| **Persistent Instrument** | v2.2 replacement for ad-hoc pickers: band argmax method (F1 in [250,900] Hz, F2 in [1000,2200] Hz) that reliably measures formant positions without 906 Hz artifact. Adopted per instrument governance ruling (see §7.10.6) |
| **Theoretical Dimension Expansion** | v2.4 §5.9 principle: composite primary-suspect hypotheses are decomposed into sub-dimensions evaluated on system coverage, literature support strength, and independent verifiability before any experiment or training; high-support/zero-coverage sub-dimensions are registered as coverage gaps |
| **Aggregated Metric Decomposition** | v2.4 §5.10 principle: no aggregated acceptance metric may serve as the sole pass/fail criterion; five sub-metrics map results back to theoretical dimensions and localize the bottleneck on failure |
| **Parallel Path Exploration** | v2.4 §5.11 principle: every approved primary path is accompanied by at least one low-cost (≤10%), independent-signal, bounded-scope alternative executed in parallel; parallel results are mandatory in the primary path's DR entries |
| **Architecture-Level Fallback** | v2.4 §5.12 principle: when all in-architecture dimensions are exhausted (or a paradigm shift occurs), a pre-registered feasibility study of 2–3 out-of-architecture alternatives is initiated; execution requires a formal change request; Production Neural Renderer stays frozen until then |
| **Evaluation Instrument Coverage Completeness** | v2.5 §5.13 principle: no aggregated acceptance metric is valid until the evaluation instrument is audited to cover all theoretical dimensions the metric depends on; BLOCKING gaps invalidate the metric for acceptance decisions; canonical case = the finals-only trap (§5.13.5) |
