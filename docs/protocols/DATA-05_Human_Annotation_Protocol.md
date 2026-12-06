# DATA-05 Human Annotation Protocol
**Version:** 1.0
**Date:** 2026-09-08
**Phase:** M6.0 post-training evaluation
**Purpose:** Human-annotated evaluation set for M6.0 quality assessment

## 1. Overview

DATA-05 provides human quality judgments for:
1. M6.0-09: MOS pre-test validation
2. M6.0-10: A/B preference vs DSP-Only baseline
3. HIL-02: Preference pair accumulation for Expression Reward Model

## 2. Sub-task Specifications

### 2.1 Quality MOS (Task A)

**Objective:** Rate M6.0 renders on 1-5 scale.

**Stimuli:** 72 render samples
- Coverage: 6 singing styles × 2 pitch levels × 2 dynamics × 6 control variants
- Duration: 3-10 seconds each

**Scale:**
| Score | Description |
|:--|:--|
| 1 | Completely unnatural, major artifacts |
| 2 | Noticeably unnatural, frequent artifacts |
| 3 | Acceptable but with audible issues |
| 4 | Good quality, minor imperfections |
| 5 | Indistinguishable from natural singing |

**Protocol:**
1. Use closed-back headphones (AKG K271, Sony MDR-7506, or equivalent)
2. Room noise < 40 dB(A)
3. Listen to each sample 1-3 times before rating
4. Rate immediately after listening
5. Take 5-min break every 30 samples

### 2.2 A/B Preference (Task B)

**Objective:** Choose which of two renders sounds more natural.

**Stimuli:** Rendered pairs (DSP-Only vs M6.0) with same controls
- Minimum 100 pairs for HIL-02 Expression RM
- Target: 150 pairs for robustness

**Protocol:**
1. Play Sample A, then Sample B (randomized order)
2. Choose: A preferred / B preferred / No preference
3. Confidence: Sure / Somewhat / Guessing
4. Optional: verbal reason (recorded)

**Pair balancing:**
- 50% pairs: A=DSP-Only, B=M6.0
- 50% pairs: A=M6.0, B=DSP-Only
- Randomize within annotator's session

### 2.3 Style Tagging (Task C)

**Objective:** Verify style embedding semantic correctness.

**Stimuli:** 50-100 renders with known style labels
- Each render has a ground-truth style label
- Annotators apply perceived style label

**Tags (tick all that apply):**
- breathy, bright, warm, soft, powerful, emotional, strained, relaxed, clear, buzzy

**Protocol:**
1. Listen to render
2. Check applicable style tags
3. Rate style naturalness: 1-5

## 3. Annotator Requirements

### 3.1 Recruitment
- Minimum 10 annotators per sub-task
- Musical background preferred (singers, music students, audio engineers)
- Native speakers of the target language (for style judgment)

### 3.2 Training
- 30-min training session before annotation
- 10 practice examples with answers
- Must score ≥80% on practice before proceeding

### 3.3 Compensation
- Hourly rate or per-sample payment
- Bonus for consistency (low intra-annotator variance)

## 4. Quality Control

### 4.1 Inter-rater Reliability
- 20% of samples shown to multiple annotators
- Compute Krippendorff's α (target: α ≥ 0.7)
- Flag annotators with α < 0.5 for review

### 4.2 Intra-rater Consistency
- 10% of samples repeated within session
- Flag annotators with >30% inconsistency

### 4.3 Attention Checks
- Include 3 "gold standard" samples per 100
- Annotators must score within 1 point of gold standard
- Failure on >2 gold standards = session invalidated

## 5. Data Format

### 5.1 MOS Score Format
```json
{
  "sample_id": "render_001",
  "annotator_id": "ANN_01",
  "score": 4,
  "session_id": "SESS_20260908_001",
  "timestamp": "2026-09-08T10:30:00Z",
  "notes": null
}
```

### 5.2 A/B Preference Format
```json
{
  "pair_id": "pair_001",
  "annotator_id": "ANN_01",
  "sample_a": "render_dsp_001.wav",
  "sample_b": "render_m60_001.wav",
  "order_shown": "A_B",
  "preference": "B",
  "confidence": "sure",
  "reason": null
}
```

### 5.3 Style Tag Format
```json
{
  "sample_id": "render_style_001",
  "annotator_id": "ANN_01",
  "perceived_tags": ["breathy", "soft"],
  "style_naturalness": 3,
  "ground_truth_tags": ["breathy", "soft"]
}
```

## 6. Analysis Plan

### 6.1 MOS Analysis
- Mean MOS ± 95% CI
- Per-style breakdown
- Per-annotator breakdown (detect outliers)

### 6.2 A/B Analysis
- Win rate: M6.0 vs DSP-Only
- Statistical significance: binomial test
- Effect size: log-odds ratio
- Confidence-weighted analysis

### 6.3 Style Accuracy
- Tag precision/recall per style
- Confusion matrix
- Semantic similarity scores

## 7. Acceptance Criteria

From M6.0-09/10/11:
- MOS: Mean ≥ 3.5 with 95% CI width < 0.5
- A/B: M6.0 preferred in ≥60% of pairs (p < 0.05)
- Style: ≥70% tag accuracy across styles

## 8. Timeline

| Week | Activity |
|:--|:--|
| Week 1 | Annotator recruitment + training |
| Week 2-3 | MOS annotation (Task A) |
| Week 3-4 | A/B annotation (Task B) |
| Week 4-5 | Style tagging (Task C) |
| Week 5 | Analysis + report |

## 9. Ethical Considerations

- Informed consent from annotators
- Right to withdraw at any time
- Data anonymization in published results
- Fair compensation

## 10. Appendix: Forms

### 10.1 Informed Consent Form
### 10.2 Annotator Demographic Survey
### 10.3 Post-annotation Feedback Form
