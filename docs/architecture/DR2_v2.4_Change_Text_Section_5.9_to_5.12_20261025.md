# DSS Project Decision Record and Complete Experiment Specification

**Document ID:** DSS-DECISION-COMPLETE-001

**Version:** 2.4 (Change Text — §5.9 to §5.12)

**Status:** Draft

**Publication Date:** 2026-10-25

**Last Updated:** 2026-10-25 (v2.4 Change Text — Theoretical Dimension Expansion, Metric Decomposition, Parallel Path Exploration, Architecture-Level Fallback Registration)

**Applicable To:** DSS (Differential Singing Synthesis) Project

**Authority:** This change text supplements §5 (Research and Mechanism Alignment Pre-Requirement) of DR-2 v2.3. Upon approval, these sections shall be inserted into §5 of the master document at the positions indicated below.

---

## §5.9 Theoretical Dimension Expansion Principle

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

### §5.9.1 Cross-Reference

This principle applies to all HYPOTHESIS labels in §7.4. The LF_TEMPORAL_STRUCTURE_DEFICIT label (introduced in v2.2) is the first label subject to this expansion requirement. Subsequent labels must be expanded at the time of their introduction or at the next major decision point. See also §5.11 (Parallel Path Exploration) for alternative approaches when the primary path's dimension coverage proves insufficient.

---

## §5.10 Aggregated Metric Decomposition Requirement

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

### §5.10.1 Cross-Reference

This principle supplements the Entry-Spec four gates (see §7.3) by requiring that Gate 1 (ASR objective pre-screen) and Gate 2 (rapid listening) report sub-metric breakdowns. See also §7.11.4 (Trained-v1 Change Request Ruling) for the V1-A through V1-D acceptance criteria.

---

## §5.11 Parallel Path Exploration Obligation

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
| **Path B: Physical parametric glottal model + neural correction** | Learn Klatt/Liljcrantz glottal model parameters (open quotient, velocity peak, tilt parameter) rather than raw waveforms; parameters have physical interpretability | Medium | Whether parameterized physical models can carry temporal structure without neural black box |

**Rule:** Parallel path results must be reported in the same DR entry as the primary path results. A primary path claim of "success" is incomplete without a parallel path report. If the primary path fails and the parallel path succeeds, the DR must document which direction to pursue next — the project must not continue down a failed primary path simply because "we are already invested."

### §5.11.1 Cross-Reference

This principle operates within the constraints of §7.5 (Architecture Constraint Tightening). Alternative paths must respect the frozen list. See also §5.12 (Architecture-Level Fallback Registration) for scenarios where all paths within the current architecture have been exhausted.

---

## §5.12 Architecture-Level Fallback Registration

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

### §5.12.1 Cross-Reference

This principle complements the fallback mechanism in §7.10.4 (Change Request Procedure). While §7.10.4 governs in-scope changes (within the current architecture), §5.12 governs out-of-scope alternatives (new architectures). See also §5.11 (Parallel Path Exploration) for within-architecture alternative paths that should be explored before triggering an architecture-level study.

---

## Insertion Instructions for v2.4 Master Document

Upon approval of this change text, the following insertions shall be made into the DR-2 v2.3 master document:

1. **§5.9** (Theoretical Dimension Expansion Principle) — inserted after existing §5.8 (or after §5.5 if §5.6–§5.8 from the v2.4 anti-premature-exclusion proposal are also adopted)
2. **§5.10** (Aggregated Metric Decomposition Requirement) — inserted after §5.9
3. **§5.11** (Parallel Path Exploration Obligation) — inserted after §5.10
4. **§5.12** (Architecture-Level Fallback Registration) — inserted after §5.11

**Note on numbering:** The section numbers §5.9–§5.12 in this document correspond to the "expansion and innovation" provisions from the v2.4 design discussion (round 10 proposal). Two insertion scenarios are possible:

- **Scenario A (this document only):** If only these four sections are adopted in v2.4, they are inserted as direct successors to existing §5.5 (Retroactive Application), retaining their proposed numbers §5.9–§5.12. The master document §5 structure becomes: §5.1–§5.5 (existing) → §5.9–§5.12 (new).

- **Scenario B (full v2.4 upgrade):** If the "anti-premature-exclusion" provisions proposed in the v2.4 design discussion (round 9 proposal: Exclusion Assumption Reversibility, Zero-Result Search Space Boundary Recording, Assumption Space Audit, Exclusion Resurrection Mechanism) are also adopted, they occupy §5.6–§5.9 in the master document (since §5.5 is already "Retroactive Application"). These "expansion and innovation" sections then shift to §5.10–§5.13. The master document §5 structure becomes: §5.1–§5.5 (existing) → §5.6–§5.9 (anti-premature-exclusion) → §5.10–§5.13 (expansion and innovation).

In either scenario, all cross-references within these sections use the v2.3 numbering as the baseline. Post-insertion, the master document's table of contents and all internal cross-references must be updated accordingly.

All cross-references within these sections use the v2.3 numbering as the baseline. Post-insertion, the master document's table of contents and all internal cross-references must be updated accordingly.
