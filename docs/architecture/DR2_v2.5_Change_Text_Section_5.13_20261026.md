# DSS Project Decision Record and Complete Experiment Specification

**Document ID:** DSS-DECISION-COMPLETE-001

**Version:** 2.5 (Change Text — §5.13)

**Status:** Draft

**Publication Date:** 2026-10-26

**Last Updated:** 2026-10-26 (v2.5 Change Text — Evaluation Instrument Coverage Completeness Requirement)

**Applicable To:** DSS (Differential Singing Synthesis) Project

**Authority:** This change text supplements §5 (Research and Mechanism Alignment Pre-Requirement) of DR-2 v2.4. Upon approval, this section shall be inserted into §5 of the master document at the position indicated below.

---

## §5.13 Evaluation Instrument Coverage Completeness Requirement

### §5.13.1 Purpose

Any aggregated acceptance metric used as a pass/fail gate (e.g., "word-level ASR > 0", "word-level intelligibility score") is **invalid** unless the evaluation instrument (i.e., the test set, rendering pipeline, and signal processing chain that produces the input to the metric) has been independently audited and confirmed to cover **all theoretical dimensions** that the metric depends on for its validity.

This requirement exists to prevent the project from drawing conclusions from metrics whose evaluation instruments have **structural coverage gaps** — i.e., gaps in the instrument itself that make a positive result impossible regardless of the system being evaluated's actual quality.

### §5.13.2 Formal Statement

**Rule:** Before any aggregated acceptance metric M is used to declare success or failure of a development path, the following audit must be completed and recorded in the DR:

1. **Dimension mapping:** Identify every theoretical dimension (per §5.9) that M is sensitive to. For each dimension D, answer: "If D is absent from the evaluation instrument, can M still distinguish between a high-quality system and a low-quality system?"
2. **Coverage confirmation:** For each dimension D identified in (1), confirm that the evaluation instrument contains at least one instance where D is present and measurable. Document the specific data points, rendering steps, or signal segments that cover D.
3. **Gap analysis:** If any dimension D from (1) is found to be uncovered in the instrument, the metric M is declared **invalid for acceptance decisions** until the gap is filled. The DR must record: the gap, its severity (BLOCKING / WARNING / INFO), and the remediation plan with timeline.
4. **Independent reviewer:** The audit must be performed by a reviewer who did not design the evaluation instrument. The reviewer signs off on a checklist (see §5.13.3).

**Consequence of violation:** Any DR entry that claims "success" or "failure" based on a metric M whose evaluation instrument has not passed the audit in §5.13.2 is **procedurally invalid** and must be retracted. The metric may still be reported as "informal observation" with a prominent disclaimer.

### §5.13.3 Audit Checklist

| Check Item | Question | Pass Condition |
|:--|:--|:--|
| **C1. Input completeness** | Does the evaluation instrument contain all phonetic segments (vowels, consonants, vowels+consonants) required by the metric's definition? | Yes — all segments present in at least one test instance |
| **C2. Rendering fidelity** | Does the rendering pipeline faithfully produce the acoustic signal that the metric is designed to measure? (e.g., does the pipeline produce transients for fricatives if the metric measures fricative detectability?) | Yes — pipeline output verified against reference instrument |
| **C3. Source isolation** | Can the contribution of the system-under-test (e.g., DSS excitation source) be isolated from other components in the rendering chain? | Yes — ablation or hybrid rendering confirms isolability |
| **C4. Metric sensitivity** | Has the metric been validated on synthetic signals where the target dimension is manually controlled? (e.g., signals with known H2/H1 ratios, known noise content) | Yes — sensitivity curve documented |
| **C5. Coverage map** | Is there a published coverage map linking each test instance to the theoretical dimensions it covers? | Yes — map attached to DR |

### §5.13.4 Severity Classification for Coverage Gaps

| Severity | Definition | Required Action |
|:--|:--|:--|
| **BLOCKING** | The gap makes a positive result on M impossible, regardless of system quality | Metric M is invalid for acceptance; must remediate before any further use |
| **WARNING** | The gap reduces M's sensitivity for a specific dimension but does not make all results impossible | M may be used with disclaimer; remediation plan required within 1 sprint |
| **INFO** | The gap is theoretical; current evidence suggests it does not affect M's discriminative power | Document for awareness; no immediate action required |

### §5.13.5 Case Study: The Finals-Only Trap (v2.3 → v2.4)

**Background:** The trained-v1 path (harmonic source learning + frozen waveguide) achieved V1-A success (harmonic morphology within natural neighborhood for /a/, /i/, /u/) and V1-C success (F0 ownership = 0.0 Hz drift). However, V1-B (word-level ASR > 0 on 7 Phase-B sequences) returned 0/7 — uniformly producing interjections/fillers rather than content words.

**Initial (incorrect) attribution:** "The harmonic source has not learned adequate temporal structure; need more training or noise branch (v1.1)."

**Correct attribution (after §5.9 expansion + §5.10 decomposition):** Deep inspection revealed that the 7 Phase-B evaluation sequences were composed exclusively of **final-only** (rime-only) phonetic components — the rendered pipeline contained **no consonant frames** because the certified geometry set (PCF1) covered only finals. The ASR metric M = "word-level ASR" is sensitive to consonants (a theoretical dimension per §5.9's turbulence/noise source and time-varying tract dimensions), but the evaluation instrument contained zero consonant instances. Therefore, M was **structurally incapable** of returning a positive result, regardless of source quality.

**Independent verification:** Path A (pre-trained DiffSinger, v2.4 §5.11 parallel path) succeeded on the same 7 sequences (6/7 with content words) precisely because DiffSinger's rendering pipeline produced **full syllables with onset consonants**. The hybrid instrument (DiffSinger full-syllable context + DSS source injected into vowel segments) immediately produced 4/7 content words — confirming that the bottleneck was the instrument's coverage gap, not source quality.

**Remediation:** The mixed-instrument script (`dr2_hybrid_instrument.py`) was created as a transitional Gate-1 instrument. The long-term fix requires extending the certified geometry set from finals to CV syllables (certification chain change request, out of DR-2 scope).

**Lesson encoded in this section:** This incident is the canonical example that §5.13 exists to prevent. The key failure mode was not "we forgot to check consonants" but rather "we assumed the certification boundary (PCF1 = finals only) was sufficient for word-level intelligibility testing, without auditing whether word-level ASR actually depends on consonants." The audit checklist in §5.13.3, particularly C1 (Input completeness) and C3 (Source isolation), would have caught this before any training was wasted.

### §5.13.6 Cross-Reference

This principle operates as a **pre-condition** for any metric cited in a Gate decision (see §7.3) or acceptance criterion (see §7.11.4 V1-A through V1-D). It supplements §5.9 (Theoretical Dimension Expansion) by requiring that the expansion not only identifies dimensions but verifies the evaluation instrument actually exercises them. It also reinforces §5.10 (Aggregated Metric Decomposition) by ensuring that each sub-metric's underlying instrument covers the corresponding dimension. See also §7.10.4 (Change Request Procedure) for the process of requesting geometry set extensions (e.g., PCF1 → CV syllables) when the audit reveals a BLOCKING gap that requires architectural changes to fill.

---

## Insertion Instructions for v2.5 Master Document

Upon approval of this change text, the following insertion shall be made into the DR-2 v2.4 master document:

1. **§5.13** (Evaluation Instrument Coverage Completeness Requirement) — inserted after existing §5.12 (or after §5.12 from the v2.4 expansion text if Scenario B numbering is in use, this section becomes §5.14)

**Note on numbering:** The section number §5.13 in this document corresponds to the "evaluation instrument coverage" provision. Two insertion scenarios are possible:

- **Scenario A (v2.4 numbering preserved):** If the master document currently uses the v2.4 numbering (§5.1–§5.12, where §5.9–§5.12 are the expansion/innovation provisions from this v2.4 change text), then §5.13 is inserted as the direct successor to §5.12. The master document §5 structure becomes: §5.1–§5.12 (existing) → §5.13 (new — Evaluation Instrument Coverage Completeness).

- **Scenario B (anti-premature-exclusion also adopted):** If the "anti-premature-exclusion" provisions (Exclusion Assumption Reversibility, Zero-Result Search Space Boundary Recording, Assumption Space Audit, Exclusion Resurrection Mechanism) are adopted as §5.6–§5.9, and the v2.4 expansion provisions shift to §5.10–§5.13, then this new provision shifts to **§5.14**. The master document §5 structure becomes: §5.1–§5.5 (existing) → §5.6–§5.9 (anti-premature-exclusion) → §5.10–§5.13 (v2.4 expansion, shifted) → §5.14 (new — Evaluation Instrument Coverage Completeness).

In either scenario, all cross-references within this section use the master document's current numbering as the baseline. Post-insertion, the master document's table of contents and all internal cross-references must be updated accordingly.

All cross-references within these sections use the master document's current numbering as the baseline. Post-insertion, the master document's table of contents and all internal cross-references must be updated accordingly.
