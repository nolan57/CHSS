
## Perceptual-Gated Cantonese Singing Synthesis Loop — Final Specification

### 1. Overview

This document specifies a perceptual-gated synthesis loop for Cantonese singing voice synthesis. The loop treats perceptual dimensions as first-class gates: each candidate render is evaluated against reference anchors and deviation anchors, and promotion is governed by calibrated thresholds rather than free-form listening notes.

Cantonese introduces three project-specific perceptual dimensions—entering-tone coda integrity, tone contour fidelity, and tone–melody coherence—that have no direct counterpart in Mandarin or English singing synthesis pipelines. These are integrated alongside pressed phonation, breathiness, tail truncation, and overall naturalness.

All thresholds are initially marked **PENDING_CALIBRATION**. Gates operate in **advisory mode** by default: they produce evidence and recommendations but do not block promotion until calibration, anchor sufficiency, and closed-loop validation criteria are met.

---

### 2. Design Principles

1. **Anchor-based listening replaces free-form notes.** Every dimension is evaluated against a reference anchor and one or more deviation anchors.
2. **Anchors are versioned assets.** Each anchor carries a manifest entry with signal archive, version tag, and provenance.
3. **Three-layer signal design.** Embedding distance, classifier probability, and physical acoustic parameters cross-validate each other.
4. **Cantonese-specific dimensions are first-class gates.** Entering-tone coda integrity, tone contour fidelity, and tone–melody coherence are treated as core dimensions from the outset, though initially in advisory mode.
5. **Thresholds do not retroactively change old gates.** New calibrations apply forward; frozen sentinel anchors measure pipeline drift across versions.
6. **Signal extraction failure is a first-class state.** When a signal cannot be reliably measured, the gate returns `UNMEASURABLE` and routes to manual review rather than defaulting to pass or fail.
7. **Calibration must progress.** Every PENDING_CALIBRATION item has an owner and target date; advisory mode is a staging state, not a permanent resting place.

---

### 3. Gate Taxonomy and Lifecycle

#### 3.1 Gate Classes

Each dimension is assigned one of three gate classes:

| Class | Behavior | Use case |
|---|---|---|
| **HARD** | Blocks promotion when violated | Core vocal quality dimensions with sufficient anchors and validated correlation |
| **SOFT** | Flags for review but does not block | Dimensions with partial validation or moderate listener agreement |
| **ADVISORY** | Logged only; no routing impact | Dimensions lacking sufficient annotated data or operational definitions |

**Overall naturalness** is not treated as an equal peer dimension. It is classified as **LISTENER**: it is decided by periodic pure-listener review and does not run as a signal-derived gate. This avoids Goodhart risk and eliminates the contradiction of treating naturalness as both automated and manually reviewed.

#### 3.2 Gate Lifecycle

Each dimension maintains a lifecycle record:

| Field | Description |
|---|---|
| `current_class` | Current gate class: ADVISORY, SOFT, HARD, or LISTENER |
| `upgrade_criteria` | Conditions required to advance to the next class |
| `current_evidence` | Latest anchor count, hold-out agreement, and calibration status |
| `last_validation` | Date and result of the most recent hold-out validation |
| `owner` | Responsible party for calibration progress |
| `target_date` | Target date for next class upgrade decision |

**Upgrade criteria (default, pending confirmation):**

- **ADVISORY → SOFT:** anchor count meets per-deviation-mode minimum (≥5 per mode), signal extraction failure paths defined, hold-out agreement specificity ≥ 0.75 over two consecutive validation cycles.
- **SOFT → HARD:** hold-out agreement sensitivity ≥ 0.85 and specificity ≥ 0.85 over three consecutive validation cycles, frozen sentinel anchor drift within bounds, no systematic bias flagged by external listener alignment.
- **LISTENER dimensions** do not upgrade; they remain human-decided.

---

### 4. Listening Protocol

#### 4.1 Playback Conditions

- All stimuli are loudness-normalized to a fixed LUFS target before evaluation. Singing material is highly sensitive to loudness; differences as small as 0.5 dB can flip naturalness judgments.
- Because BS.1770's 400 ms block integration can underestimate perceived loudness for sustained vowels, **momentary loudness and true peak are also reported** per session. The LUFS target for singing material is pending confirmation.
- Headphone model and approximate sound-pressure level are recorded per session.
- Stimulus order is randomized within each session.
- Session size is capped to control listener fatigue.

#### 4.2 Listener Reliability

- Standard MUSHRA (ITU-R BS.1534) requires multiple listeners and hidden-reference post-screening. This project operates with a single primary listener; therefore **test–retest reliability** is the minimum reliability constraint.
- A subset of anchors is re-evaluated in a later session. If consistency falls below a predefined threshold, that session's data is discarded.
- Hidden reference samples are included in each session to detect listener drift.
- **Blinding requirement:** re-evaluation samples are interleaved with ordinary samples; the listener must not know which items are repeats, otherwise the measure reflects memory rather than judgment consistency.
- **Intra-session reliability:** a small number of duplicate items are inserted within each session to detect fatigue-induced drift during the session itself.
- **Systematic bias limitation:** test–retest and hidden-reference checks cover stability and drift but cannot detect systematic bias—a single listener may be consistently and stably misaligned with general perception. To bound this risk, each major version milestone includes a one-time alignment check with 2–3 external listeners on the sentinel anchor set. This is recorded as an Open Decision.

#### 4.3 Dimension Independence

Anchors must be verified to be **discriminative primarily on their target dimension**. A "clearly pressed" anchor that also deviates strongly on spectral tilt, naturalness, and breathiness cannot cleanly isolate the pressed-phonation gate. Anchor sets require a distinction check: each anchor should be extreme on its intended dimension and within distribution on others.

---

### 5. Threshold Governance

#### 5.1 Directionality

Each dimension declares its threshold direction:

- **Upper-bound only** (e.g., jitter, burst energy): higher values indicate worse quality.
- **Lower-bound only** (e.g., coda closure slope): lower values indicate worse quality.
- **Two-sided interval** (e.g., duration ratio): both extremes indicate deviation.

The generic `mean ± kσ` formulation is not applied uniformly. Directionality is declared per dimension.

#### 5.2 Minimum Anchor Count

If the number of anchors for a dimension is below a minimum threshold, the gate is **not activated**. It runs in advisory mode, logging evidence without blocking promotion. Thresholds are reported with bootstrap confidence intervals, not just point estimates.

The default minimum is **≥5 anchors per deviation mode**, summed across all modes for the dimension. For example, entering-tone coda integrity has at least three deviation modes (coda loss, coda overshoot, place confusion), requiring a minimum of approximately 15 anchors total. The exact per-mode breakdown is pending confirmation.

#### 5.3 Frozen Sentinel Anchors

A small set of **frozen sentinel anchors** is preserved across all versions and never updated during recalibration. These anchors measure **pipeline drift**: if the gate's pass/fail boundary shifts significantly on sentinel anchors between v3 and v5, the change is logged and reviewed before the new threshold is promoted. Sentinel anchors are distinct from FROZEN thresholds: sentinel anchors are fixed audio samples; FROZEN thresholds are fixed numerical baselines.

#### 5.4 Calibration Status and Progress Tracking

Every threshold carries a `calibration_status` field:

- `PENDING_CALIBRATION`: the threshold is provisional; it produces recommendations but does not block.
- `CALIBRATED`: the threshold has been fitted on a sufficient anchor set and validated against hold-out listener judgments.
- `FROZEN`: the threshold is locked for cross-version comparison.

All numerical thresholds in this document are initially `PENDING_CALIBRATION`. Each PENDING_CALIBRATION item has an assigned owner and target date to prevent advisory mode from becoming a permanent resting state.

---

### 6. Signal Extraction Failure Handling

When a required signal cannot be reliably extracted—e.g., F0 tracking fails in breathy passages, burst measurement is contaminated by compression or reverb tails, or closure detection is ambiguous—the gate returns:

```json
{
  "dimension": "coda_integrity",
  "status": "UNMEASURABLE",
  "reason": "closure segment too short under studio compression",
  "action": "manual_review"
}
```

`UNMEASURABLE` does not imply pass or fail. It routes the sample to manual review. This follows the same philosophy as the `FROZEN_HARD_UNKNOWN` state in the existing QC standard.

The evidence JSON schema is versioned to accommodate new fields (`gate_class`, `calibration_status`, `UNMEASURABLE`); older audit tools reading newer schema versions will fail explicitly rather than silently.

---

### 7. Core Vocal Quality Dimensions

#### 7.1 Pressed Phonation

Evaluated via LF source parameters (Rd, OQ, SQ), spectral tilt, and classifier probability. LF-to-perception mapping is supported by voice literature. NISQA/DNSMOS signals, if used, are soft until correlated with listener judgments on singing material.

#### 7.2 Breathiness

Evaluated via HNR, spectral tilt, and breathiness classifier probability. F0 extraction reliability is checked; unreliable F0 in breathy segments triggers `UNMEASURABLE` rather than automatic pass.

#### 7.3 Tail Truncation

Evaluated via RMS decay slope, tract-seam continuity, and KL-renderer tail-decay model. Shares signal infrastructure with entering-tone coda integrity (Section 8.1).

#### 7.4 Overall Naturalness

Classified as **LISTENER**. Decided by periodic pure-listener review; not derived from signal gates. This prevents Goodhart risk where optimizing individual signals to pass gates produces outputs that are signal-compliant but perceptually flat.

---

### 8. Cantonese-Specific Perceptual Dimensions

Cantonese singing synthesis introduces three project-specific perceptual dimensions. These are treated as first-class gates in the architecture but operate as **ADVISORY** until sufficient annotated data and calibration are available.

#### 8.1 Entering-Tone Coda Integrity (-p / -t / -k)

**Perceptual definition.** Cantonese entering-tone syllables end in unreleased stops (-p, -t, -k). The perceptual target is a short, abruptly checked syllable with no audible burst. Common failure modes are:

- **Coda loss**: the syllable sounds like an open vowel, e.g., *baat3* realized as *baa3*;
- **Coda overshoot**: an audible burst appears where there should be none;
- **Place confusion**: -p, -t, -k are misarticulated across bilabial, alveolar, and velar places;
- **Duration error**: the syllable is too short (vowel clipped) or too long (losing the checked quality). Entering-tone syllables are typically about one-half to one-third the duration of comparable non-entering syllables.

**Measurable signals.**

- **Syllable duration ratio**: `syllable_duration / reference_duration`.
- **Coda closure detection**: RMS envelope slope over the final 50–100 ms.
- **Burst energy check**: peak energy in the 10–30 ms window after closure. This threshold is **PENDING_CALIBRATION** and may be unstable under studio compression, reverb tails, or partial release. When closure/burst cannot be reliably measured, the gate returns `UNMEASURABLE`.
- **Place-of-articulation cues**: pre-closure F1/F2 trajectory and burst spectral centroid. A coda place classifier with ≥90% accuracy is an open dependency; training data and annotation ownership must be resolved before this signal is activated.
- **Vowel distortion**: F1/F2 trajectory deviation in the final 30 ms of the vowel relative to reference.

**Anchors.** Reference anchors are **sung** native-speaker recordings of minimal pairs such as *baat3*, *gap1*, *bak1*. Spoken recordings are not used as anchors without explicit cross-domain validation. Deviation anchors include coda loss, coda overshoot, and place confusion.

**Suggested initial gates (PENDING_CALIBRATION).**

- Syllable duration ratio ∈ [0.7, 1.3] relative to reference;
- Closure RMS slope ≥ 70% of reference;
- Post-closure burst energy < noise floor + 3 dB;
- Coda place classification accuracy ≥ 90% on labeled test set (classifier not yet available);
- Vowel-end F1/F2 deviation < 1.5× reference.

**Gate class.** ADVISORY until anchor count meets the per-deviation-mode minimum and coda place classifier is trained.

#### 8.2 Tone Contour Fidelity

**Perceptual definition.** Cantonese has **nine tone categories realized over six tonal contours, three of which occur on entering-tone (checked) syllables.** Failures include tone-class misassignment, contour distortion, register compression, and incorrect entering-tone pitch height despite correct short duration.

**Classifier validity constraint.** A nine-class tone classifier applied to **melodically sung** material risks classifying melodic contour rather than tonal realization—the same lexical tone produces radically different F0 trajectories at different melodic positions. This would make tone-class accuracy redundant with DTW-RMSE and blind to genuine tonal rendering errors such as an inappropriate inflection on a rising tone.

To resolve this:

- The tone-class classifier gate runs **only on fixed-pitch, no-melody-variation test sentences**: the same syllable sung at a fixed pitch, covering the nine-tone minimal set. This is the only experimental design that cleanly separates tone from melody.
- On full-song material, only **DTW-RMSE against reference** is used for tone contour evaluation; tone-class accuracy is not applied.
- The nine-tone minimal-set anchors must be **sung versions**, not spoken. A classifier trained on spoken data requires explicit validation before transfer to singing material.

**Measurable signals (full-song material).**

- **F0 DTW-RMSE and correlation**: F0 contours are time-aligned with DTW; RMSE and Pearson correlation are computed against reference. Entering tones are evaluated separately with tighter duration tolerance.
- **Register preservation**: the F0 span between highest and lowest tones is compared to reference.
- **Contour shape metrics**: rising, falling, and level tones are evaluated with direction-appropriate monotonicity and variance constraints.

**Measurable signals (fixed-pitch test sentences only).**

- **Tone-class classification accuracy**: a nine-class Cantonese tone classifier predicts the tone label on fixed-pitch sung syllables; accuracy is measured against the intended tone.

**Anchors.** Reference anchors are **sung** native-speaker recordings of the nine-tone minimal set at fixed pitch. Deviation anchors include tone-class substitution, contour distortion, and register compression.

**Suggested initial gates (PENDING_CALIBRATION).**

- F0 DTW-RMSE < 15% of reference mean (full-song material);
- F0 correlation > 0.85;
- Tone-class accuracy ≥ 95% (fixed-pitch test sentences only);
- Register compression < 30%;
- Level-tone F0 coefficient of variation < 8%; rising/falling monotonicity > 80%.

**Gate class.** ADVISORY until anchor count meets the per-deviation-mode minimum and the tone classifier is validated on singing material.

#### 8.3 Tone–Melody Coherence (协音)

**Perceptual definition.** In Cantonese song, lexical tone direction must align with melodic direction; otherwise the lyric is perceived as misheard or semantically distorted (拗音). This is unique to tonal languages with strong tone–melody constraints. Failure modes include:

- **Tone–melody inversion**: melody rises while the lexical tone falls, or vice versa;
- **Forced coherence**: direction matches but magnitude is poorly matched, sounding stiff;
- **Over-compromised melody**: melody is distorted to accommodate tone at the expense of musicality.

**Measurable signals.**

- **Direction consistency**: for each syllable, the lexical tone direction (rise / fall / level) is compared with the melodic pitch direction over the same time span.
- **Magnitude matching**: the ratio between lexical F0 excursion and melodic excursion. This metric requires an operational definition of lexical F0 excursion over sung pitch, which is not yet finalized. In sung F0, lexical tone manifests as a local perturbation over the melodic contour; isolating it from the melody itself is non-trivial.
- **拗音 classifier**: a binary classifier trained on native-annotated coherent vs. incoherent syllables. This classifier does not yet exist.

**Anchors.** Reference anchors are well-known coherent Cantonese song phrases. Deviation anchors include tone–melody inversion and direction-matched but magnitude-mismatched examples.

**Suggested initial gates (PENDING_CALIBRATION).**

- Direction consistency ≥ 90%;
- Magnitude ratio ∈ [0.5, 2.0];
- Incoherence classifier probability < 0.2.

**Gate class.** **ADVISORY-only** until a native-annotated dataset of ≥100 coherent/incoherent syllables is available and an operational definition of lexical F0 excursion over sung pitch is established. This gate runs at the phrase or line level and does not block single-syllable promotion.

---

### 9. Model Signal Validity

#### 9.1 NISQA / DNSMOS / UTMOS

These models are trained on speech, conferencing, or noise-enhancement data. They may penalize singing-specific phenomena such as intentional breathiness, vibrato, resonance, and reverb tails. Before use as HARD or SOFT gates, they must be validated against listener judgments on the project's own singing anchor set. Until then, they are **soft signals only**.

The existing `artifact_risk` migration to NISQA/UTMOS/DNSMOS is merged with this validation task to avoid running two parallel MOS-signal efforts.

#### 9.2 voice2mode

The off-the-shelf voice2mode model is treated as unvalidated for singing. Default plan: **fine-tuning required** before activation as a gate. This is recorded as an Open Decision.

#### 9.3 HuBERT Embedding Distance

HuBERT shallow-layer embedding distance is content-sensitive. Cosine distance between anchor and test audio reflects lyrical and melodic content differences as much as vocal quality differences. Embedding distance is computed **only between same-text, same-melody sample pairs**, or after explicit content normalization.

---

### 10. Integration with Existing Gates

Cantonese-specific dimensions plug into the existing evidence chain:

- **Coda integrity** shares signals with the tract-seam and KL-renderer tail-decay checks; the RMS decay slope used for tail-truncation gating is reused for closure detection.
- **Tone contour fidelity** is added to the Sample Learner G0–G3 gates as an F0 DTW-RMSE gate on full-song material; tone-class accuracy is evaluated only on fixed-pitch test sentences.
- **Tone–melody coherence** runs at the phrase or line level after rendering; it does not block single-syllable promotion and is advisory-only until calibrated.
- **Anchor storage** is unified under `blind_song/anchors/cantonese/`, with manifest fields `coda_type`, `tone_class`, `melody_direction`, and `coherence_label`.
- All gates produce the same versioned evidence JSON format, consumable by the existing promotion and audit workflow.

---

### 11. Closed-Loop Validation

The success criterion for the loop is: **agreement between automatic gate decisions and fresh listener judgments on held-out samples.**

- A hold-out listening set is maintained separately from anchor calibration data.
- **Hold-out sampling rule:** hold-out samples are drawn from different songs and different parameter regions than the anchor set. Near-duplicates of anchor samples are excluded by an embedding-distance threshold to prevent inflated agreement scores.
- Periodically, gate predictions are compared against fresh listener judgments.
- Sensitivity, specificity, and overall agreement rates are logged per dimension.
- If agreement degrades after recalibration, the loop is paused for review rather than tightened.
- Overall naturalness is decided by periodic pure-listener review (LISTENER class) and is not derived from gate signals.

---

### 12. Rollout Plan

1. **Listening protocol finalized.** LUFS target for singing material, momentary loudness and true peak reporting, session capacity, randomization, test–retest reliability, blinding requirement, and intra-session reliability are written into the execution spec.
2. **First rollout converges on four dimensions:** pressed phonation, breathiness, tail truncation (HARD/SOFT once criteria met), and overall naturalness (LISTENER class, pure-listener review only).
3. **Cantonese-specific dimensions run advisory-only.** Coda integrity, tone contour fidelity, and tone–melody coherence log evidence without blocking until per-deviation-mode anchor counts are met, classifiers are trained, and operational definitions are finalized.
4. **All numerical thresholds marked PENDING_CALIBRATION** with assigned owners and target dates. Distribution reports are generated from real data before thresholds are promoted to CALIBRATED.
5. **NISQA/DNSMOS/voice2mode接入 as soft signals only**, merged with the artifact_risk migration and validated for singing material.
6. **Each dimension is activated only after three checks:** anchor count meets per-deviation-mode minimum, anchor discriminability is verified, and signal extraction failure paths are defined.
7. **Hold-out validation runs on a fixed cadence.** Agreement metrics are reported per dimension; degraded agreement triggers recalibration pause. Each PENDING_CALIBRATION item is tracked against its target date.

---

### 13. Open Decisions

| Item | Status | Owner | Target Date |
|---|---|---|---|
| LUFS target for singing material; momentary loudness and true peak thresholds | PENDING_CONFIRMATION | TBD | TBD |
| Test–retest consistency threshold | PENDING_CONFIRMATION | TBD | TBD |
| Intra-session duplicate item count | PENDING_CONFIRMATION | TBD | TBD |
| Per-deviation-mode anchor minimum (recommended: ≥5 per mode) | PENDING_CONFIRMATION | TBD | TBD |
| External listener alignment protocol (2–3 listeners per major version milestone) | PENDING_CONFIRMATION | TBD |

---

### 14. Execution Mapping (2026-11-03)

The executable layer of this specification lives in `DSS_project/`; operations
runbook: `docs/runbooks/Listening_Protocol_Runbook.md`.

| Spec element | Implementation |
|---|---|
| §4.1 loudness normalization / momentary / true peak | `listening_protocol.py` (BS.1770-4, normative 48 kHz coefficients; LUFS target −16 PENDING_CALIBRATION) |
| §4.1/§4.2 session build (randomization, hidden reference, intra-session duplicates, blinding) | `listening_protocol.build_session()` → `run_perceptual_session.py` |
| §4.2 reliability scoring (duplicates, hidden-ref detection, test–retest, discard) | `listening_collect.py` |
| §6 UNMEASURABLE / versioned evidence schema | `verify_perceptual_gates_v1.py` (schema_version=1, `gate_class`, `calibration_status`, `UNMEASURABLE`/`NOT_APPLICABLE`) |
| §7/§8 signal gates (all dimensions) | `verify_perceptual_gates_v1.py` — ADVISORY + PENDING_CALIBRATION |
| §3.2 gate lifecycle records | `listening_gate_lifecycle.json` |
| §5.3/§8/§10 anchor storage + manifest fields | `blind_song/anchors/cantonese/manifest.json` (registry empty at creation; sung anchors only) |
| §11 closed-loop agreement | `analyze_listening_agreement.py` |

First protocol session: `listening_sessions/pressed_axis_p1/` (7 items =
4 pressed-axis renders + real-singer hidden reference + 2 intra-session
duplicates, all equalized to −16.53 LUFS effective).


