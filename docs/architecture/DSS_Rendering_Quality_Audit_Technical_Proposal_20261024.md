# DSS Source-Filter Rendering Quality Audit & Minimal Intervention Study

## Executive Summary

This document synthesizes three distinct perspectives on the DSS (Differential Synthesis System) rendering quality problem into a single, coherent technical proposal:

1. **Third-Party Opinion A** (external reviewer): An assessment of off-the-shelf solutions, a three-phase implementation roadmap, and a recommendation to conduct a minimal-intervention study before unfreezing the Neural Renderer.
2. **Internal Evaluation**: A critical assessment of Third-Party Opinion A, identifying what to accept (70-80% absorption rate), what to adjust, and key corrections needed based on DSS-specific architecture constraints.
3. **Third-Party Opinion B** (refined follow-up): A further correction emphasizing that source quality, vocal-tract parameters, and singing naturalness must not be treated as independent optimization targets, but as components of a single traceable acoustic causal chain, while maintaining independent ablation capability for each factor.

The synthesized proposal recommends a formal study titled **DSS Source-Filter Rendering Quality Audit & Minimal Intervention Study**, with scope limited to sustain vowels and controllable phonation conditions. The study will first complete real-speech acoustic measurement, then compare the independent contributions of LF source, vocal-tract bandwidth, and noise modeling. No new model training, no changes to the certification geometry's identity definition, and no handing over of F0, formants, or phoneme boundaries to the Neural Renderer will be undertaken at this stage.

The core engineering principle is: **first verify what the physical renderer can achieve, then decide what remaining burden falls on learning-based rendering.** This approach ensures that the pursuit of naturalness does not break DSS's articulation-identity constraints, nor does adherence to the existing physical model preclude learning-based compensation where it is genuinely needed.

---

## Part I: Third-Party Assessment of Current Renderer Quality

### 1.1 Off-the-Shelf Solutions Inventory: What Can Be Directly Reused?

There are mature technical routes for the identified problems, and quite mature ones at that. However, no single off-the-shelf solution directly addresses all the issues described: preserving DSS's certified geometry and physical vocal-tract control while improving synthetic voice quality to natural Cantonese pronunciation and ultimately supporting singing synthesis.

The topics are split into two categories: (1) mature algorithms or open-source implementations that can be directly reused, and (2) parts that must be developed specifically for DSS's existing architecture.

Given the rendering chain described, the most important judgment is: **do not immediately un-freeze the Neural Renderer, and do not continue relying solely on tuning source parameters.** Instead, first verify whether the quality defects of the existing physical renderer can be resolved through mature source models, vocal-tract loss modeling, and real-speech-data-driven parameter estimation.

This also aligns with DSS's architectural goals: prioritize guaranteeing reference-speaker identity and articulation correctness; the Physics Core controls F0, formants, envelope, and timing; the neural renderer should not take over these critical variables without verification.

#### 1.1.1 Pink Trombone / Kelly-Lochbaum Physical Vocal-Tract Model

**Reusable Core Implementation:** The Kelly-Lochbaum waveguide currently in use follows the same technical route. It can serve as a reference implementation for vocal-tract wave propagation, glottal excitation, and time-varying tract control, but it is not itself a ready-made solution for high-naturalness speech.

*Suitable for:* Verifying waveguide implementation, reflection coefficients, losses, continuous control, and source coupling.

*Reference:* [Pink Trombone (GitHub)](https://github.com/IMAGINARY/pink-trombone)

#### 1.1.2 LF Glottal Source Model and Extensions

**Priority Verification:** The LF model itself is mature; however, fixed LF parameters do not equal a real speaker's source. Existing research also notes that the basic LF model may not sufficiently approximate the real glottal flow waveform, and extended spectral and phase modeling can improve synthesis results.

*Suitable for:* Fitting source parameters by register, phonation type, and glottal-closure characteristics, and introducing controlled periodic variation.

*References:*
- [LF Source Model Study (ScienceDirect)](https://www.sciencedirect.com/science/article/pii/S1877050918312523)
- [Towards an Improved Modeling of the Glottal Source in Statistical Parametric Speech Synthesis (PPT)](https://www.sciencedirect.com/science/article/pii/S1877050918312523)

#### 1.1.3 Klatt Parameterized Speech Synthesizer

**Direct Parameter-System Borrowing:** Klatt controls not only formant center frequencies but also bandwidth, voiced amplitude, breathiness, frication noise, and other spectral features. It provides a mature parameterization philosophy, suitable for bridging the current gap where certified geometry constrains only peak positions and ratios.

*Suitable for:* Building an interpretable source-filter parameter layer rather than replacing the entire DSS with Klatt.

*Reference:* [Klatt Implementation (GitHub - diSpeech)](https://github.com/Orange-OpenSource/diSpeech)

#### 1.1.4 WORLD / D4C Acoustic Analysis and Resynthesis

**Suitable for Diagnostic Baseline:** WORLD can extract F0, aperiodicity, and spectral envelope from real audio and perform parameterized resynthesis. It does not require training a new end-to-end model first.

*Suitable for:* Separating real-speech source from spectral features to measure whether the HNR gap comes from excitation, noise, filtering, or multiple overlapping factors.

*Reference:* [WORLD Open Source (GitHub)](https://github.com/pylon/world-vocoder)

#### 1.1.5 DDSP: Differentiable Digital Signal Processing Synthesis

**Future Upgrade Route:** DDSP combines traditional signal-processing modules (harmonic, noise) with differentiable learning, able to learn richer sound features while preserving some interpretable control.

*Suitable for:* Later letting the model learn details that physical models cannot explain, but constraints must be designed to prevent the learning process from altering DSS-must-preserve articulation, F0, formants, and boundaries.

*Reference:* [DDSP Research (Google Research)](https://research.google/pubs/ddsp-differentiable-digital-signal-processing/)

### 1.2 Mapping Four Main Defects to Solutions

| Topic | Available Solution | Judgment |
|:--|:--|:--|
| Fixed source parameters, synthetic voice | Extended LF model + glottal parameter estimation from real speech | Priority 1 |
| HNR 13-16 dB worse than real speech | WORLD/D4C analysis, harmonic-noise decomposition, band-specific noise modeling | Priority 1, but verify measurement methodology first |
| BW/Q, spectral tilt, inter-formant valleys unconstrained | Klatt-style bandwidth parameters + real-speech spectral envelope constraints | Parallel with source topic |
| 5 ms frame stepping, constant F0 | Continuous parameter trajectories, phase-continuous excitation, controlled micro-prosody | Relatively straightforward implementation; acceptance testing must avoid breaking pitch accuracy |

An important distinction: most of these solutions have algorithms or reference implementations available, but "how parameters are estimated from your reference singing and mapped back to DSS's certified geometry and source control" remains an engineering problem that must be solved.

### 1.3 HNR Measurement Methodology Note

The reported HNR being 13-16 dB lower is an important clue, but before writing it as the root cause for unfreezing the renderer, the measurement methodology must be verified first.

HNR reflects the relationship between periodic and aperiodic components, but it is also affected by jitter, glottal-period variation, analysis window, F0 estimation, and vowel spectrum. HNR cannot be equated directly to the actual energy of breathiness noise.

For example, if natural speech has HNR of 20 dB and synthesized speech has HNR of 5 dB, this does not automatically mean that simply reducing white noise by 15 dB will eliminate the synthetic voice quality. The real causes could be:

- The glottal pulse spectral envelope and phase are incorrect;
- Complete repetition between cycles with no reasonable micro-variation;
- Noise energy too high, or spectral distribution not matching real phonation;
- Vocal-tract bandwidth, loss, or spectral tilt incorrect;
- Multiple factors simultaneously affecting periodicity estimation.

Therefore, cross-validation using Praat's HNR analysis and WORLD's band-specific aperiodicity analysis is recommended, rather than relying on a single HNR value as the acceptance criterion.

### 1.4 Recommended Implementation Roadmap

No large-scale training is needed upfront, and DSS does not need to be rewritten immediately. The work can be split into three phases.

#### Phase A: Establish Real-Speech Acoustic Baseline

**Recommended first action:** Select sustain vowels from existing reference speech with reliable articulation and clear F0, grouped by vowel category, register, and phonation state.

1. Measure HNR, CPP, cycle perturbation, spectral tilt, formant bandwidth, and band-specific aperiodicity for both natural speech and rendered audio.
2. Compare three groups: natural speech, current rendering, and WORLD resynthesis.
3. Match pitch, duration, and loudness to avoid misattributing loudness differences as timbre differences.

**Deliverable:** A difference report that can localize source, tract, and noise defects — not another round of word-level identification experiments.

#### Phase B: Establish a Minimal-Intervention Rendering Control Group

Keep the existing a19-to-a44 geometry, word/phoneme labels, F0 targets, durations, and waveguide core fixed. Change only one factor of source or tract at a time.

| Group | Configuration |
|:--|:--|
| A | Current production renderer |
| B | Improved LF source, with parameters estimated from reference speech |
| C | Keep A's source, add controllable bandwidth, spectral tilt, and vocal-tract loss |
| D | B + C |
| E | WORLD resynthesis, as a reference — not as a DSS replacement |

The focus is on confirming whether B, C, D improve listening quality, and whether their respective gains are independently reproducible. WORLD also has its own synthesis limitations; do not presuppose it will necessarily outperform.

#### Phase C: Decide Whether to Un-freeze the Renderer

Only if Phase B demonstrates that traditional parameterized methods are insufficient, evaluate DDSP or constrained neural residual modules.

Acceptance should cover simultaneously:

- Articulation identity and target-word identifiability;
- F0, formant positions, and phoneme boundaries not disrupted;
- Timbre naturalness and source quality with reproducible subjective improvement;
- Generalization across different words, vowels, registers, and tones;
- Improvement not limited to sustain vowels but also correctly handling consonants, codas, and inter-word transitions.

### 1.5 A Special Note on "Correct Articulation but Sounds Like a Foreigner"

Even if source and HNR both improve, Cantonese naturalness is not guaranteed.

The current rendering chain has an independent problem: 5 ms frame stepping and simple geometric interpolation may not reproduce the coordinated articulatory movements of tongue position, lip shape, nasal coupling, and consonant release that occur in real speech. Correct formant positions only indicate partial acoustic-feature matching; they do not prove the entire articulatory gesture is correct.

Therefore, two goals should be accepted separately:

- **Articulation identity:** Whether the target Cantonese phonemes, initials, finals, tones, and codas are actually produced.
- **Phonation naturalness:** Whether the same correct phoneme has credible timbre, phonation type, and continuous motion.

The former must preserve DSS's articulation and geometry constraints; the latter is the primary domain for source reshaping, vocal-tract detail modeling, and neural residual learning.

### 1.6 Third-Party Final Recommendation

Off-the-shelf technology is sufficient to launch a round of rendering-quality improvement with clear diagnostic power, but not sufficient to immediately declare "the root cause is determined and the renderer should be fully unfrozen."

The most reasonable first formal topic is:

**DSS — Source-Filter Rendering Quality Audit & Minimal Intervention Study**

Scope limited to sustain vowels and controllable phonation conditions; first complete real-speech acoustic measurement, then compare the independent contributions of LF source, vocal-tract bandwidth, and noise modeling. Temporarily no new model training, no changes to the certification geometry's identity definition, and no handing over of F0, formants, or phoneme boundaries to the Neural Renderer.

This is the only way to answer the truly critical question with a set of controlled experiments: how much of the poor listening quality can be fixed by existing physical and signal-processing methods, and how much genuinely requires learning-based rendering.

---

## Part II: Critical Evaluation and Necessary Corrections

### 2.1 Overall Assessment: Directionally Correct, Requires Selective Absorption

This third-party opinion is **overall high quality** with rigorous methodology. The core judgment (do not rush to unfreeze the neural renderer; first conduct a minimal-intervention study using traditional methods) is the correct engineering decision. However, several points require adjustment based on DSS's actual architecture and cannot be adopted wholesale.

The recommended absorption ratio is approximately **70-80%**.

### 2.2 What to Accept (Recommend Direct Adoption)

#### 2.2.1 Three-Phase Roadmap (Phase A → B → C)

This is the most valuable output of the entire opinion. Its core value lies not in specific technology selection, but in **experimental design methodology**:

- **Phase A (Acoustic Baseline):** Use WORLD/D4C for diagnostic baseline rather than continuing to run identification experiments — this saves significant time and directly localizes the defect source.
- **Phase B (Minimal Intervention Control Group):** The A/B/C/D/E five-group control design is very rigorous and can isolate the independent contribution of each improvement factor.
- **Phase C (Re-decision):** Only evaluate DDSP if Phase B demonstrates that traditional methods are insufficient — this is correct risk management.

#### 2.2.2 Separation of "Articulation Identity" and "Phonation Naturalness"

This conceptual distinction is critical. The current certified geometry system guarantees the former (formant placement precise, d_id = 0.006), while the poor listening quality problem falls under the latter (phonation/timbre). Separating these two goals for acceptance testing avoids the common problem of "improving listening quality while breaking articulation correctness."

#### 2.2.3 HNR Measurement Methodology Reminder

The point that "low HNR does not necessarily mean bad noise modeling" is entirely correct. HNR is affected by jitter, glottal-period variation, analysis window, F0 estimation accuracy, vowel spectrum, and multiple other factors. Cross-validation using Praat + WORLD is recommended rather than relying on a single HNR value for acceptance decisions — this is mature acoustic diagnostic practice.

#### 2.2.4 Position Against Immediately Unfreezing the Neural Renderer

Introducing neural networks before the parameterization potential of the physical renderer has been fully explored carries risks:

- The neural network may learn simple problems that the physical model could solve, wasting compute;
- The black-box nature of neural networks may break existing interpretable geometry constraints;
- If the physical model still has improvement space, what the neural renderer learns may be "patterns that could be replaced by physical methods."

### 2.3 What to Adjust or Supplement

#### 2.3.1 Understanding of DSS Architecture Specificity May Be Insufficient

The third-party opinion references Pink Trombone, Klatt, WORLD, and other reference implementations, but these are mostly **general-purpose speech synthesis frameworks** not designed for DSS's core constraints:

- The **certified geometry system** (a19 → B-spline → a44) is unique; the opinion does not deeply discuss how these off-the-shelf solutions integrate with the certification pipeline.
- The **waveguide renderer** (Kelly-Lochbaum, 44-segment per-sample) already has a concrete implementation; suggestions like "continuous interpolation" and "fractional-delay filters" need integration-cost assessment with existing code.
- The **singing synthesis** requirement (previously mentioned) demands much more than pure speech synthesis — the opinion's analysis of the singing scenario is insufficient.

#### 2.3.2 Phase A Time Cost May Be Underestimated

"Select reference speech, group by category, measure seven acoustic metrics, cross-validate" — this workflow, if严格执行, may take weeks or even months on a tonal language like Cantonese (requiring coverage of sufficient register/vowel/phonation-state combinations). Assessment is needed on whether existing reference speech datasets can be used directly or whether new recording is required.

#### 2.3.3 Lack of Detail on "Engineering Implementation Path"

The opinion provides a good experimental framework but insufficient guidance on "how to actually change the code":

- Should LF parameter estimation use inverse filtering or direct learning? If the latter, where does training data come from?
- Are Klatt-style bandwidth parameters added during certification or during rendering?
- Should continuous transitions use area-function interpolation or reflection-coefficient interpolation? These have different impacts on the waveguide implementation.

#### 2.3.4 Overoptimistic Assessment of "Off-the-Shelf Solutions"

- **Pink Trombone** is a teaching/demonstration project, not a production-grade speech synthesizer.
- **KlattGrid's** parameter system, while mature, is optimized for English/Japanese; Cantonese's tonal + coda complexity requires additional work.
- **DDSP**, while conceptually sound, must be ensured compatible with the differentiable geometry pipeline — this is not a simple "plug in."

### 2.4 Key Correction: The Coupled Source-Filter-Articulation Chain

DSS should not treat "source quality," "vocal-tract parameters," and "singing naturalness" as three unrelated modules to be optimized independently, but should place them within a single traceable acoustic causal chain while maintaining independent ablation capability for each factor.

**Reason:** In singing, source, vocal tract, and articulatory gestures are coupled. For example:

- Register changes alter the glottal excitation spectrum;
- Vowel changes alter vocal-tract filtering;
- High-register phonation modes may alter glottal closure and breathiness ratio.

Improving a single metric in isolation does not guarantee final listening-quality improvement.

Additionally, the third-party opinion identified a gap that truly needs to be addressed: what is currently lacking is not another algorithm checklist, but **how to map mature solutions to DSS's a19 → a44 → PhonemeState → Kelly-Lochbaum rendering chain, and how to accept changes without breaking certified geometry.**

---

## Part III: DSS-Specific Engineering Implementation Plan

### 3.1 Architecture Layers

The following layered architecture separates concerns while maintaining traceability:

**Layer 1: Certified Geometry Layer (Frozen)**

```
a19 → B-spline GeometryAdapter → a44
```

- No changes to certification control points, mapping, or identity definition.

**Layer 2: Dynamic Vocal-Tract State Layer (Controlled Verification)**

```
a44 → Time-varying area function → Waveguide scattering coefficients
```

- Independent verification of dynamic updates, losses, and numerical stability.

**Layer 3: Source Parameter Branch**

- LF parameters, spectral tilt, periodic variation, breathiness and noise.

**Layer 4: Vocal-Tract Detail Branch**

- Bandwidth, losses, nasal coupling, and continuous articulatory gestures.

**Output Chain:**

```
Kelly-Lochbaum waveguide → Lip radiation → Output audio
```

- Maintain traceability of F0, duration, labels, and geometry identity.

### 3.2 Where Specific Changes Should Go

| Technical Issue | Proposed Location | First-Round Handling |
|:--|:--|:--|
| LF parameters varying by register | Source module | Estimate parameters from real audio, offline fitting first |
| Jitter, periodic variation | Source excitation | Measure real periodic variation first, then decide on modeling |
| Breathiness and HNR | Source noise module | Use band-specific, controlled aperiodic excitation, not just tuning one β |
| BW/Q, spectral tilt | Rendering parameter layer | Validate as acoustic parameters independent of a19/a44 |
| Inter-frame transitions | PhonemeState-to-waveguide interface | Compare continuous-time trajectories vs. existing 5 ms stepped control |
| F0 micro-prosody | F0 control interface | Analyze reference singing first; do not change note targets or tonal identity |

**Two items requiring special attention:**

**First, bandwidth parameters should not be shoved directly into certified geometry.** Independent loss, bandwidth, or damping control can be introduced at the rendering stage, but their correct and stable acoustic effect in the current waveguide must first be demonstrated. Klatt-style parameter systems serve as reference only; they do not mean converting the entire vocal tract into a Klatt filter.

**Second, continuous transitions should not be directly equated with reflection-coefficient interpolation.** A safer initial experiment is bounded continuous interpolation of positive area functions, then computing corresponding scattering coefficients; subsequently compare with reflection-coefficient interpolation in an independent control. Both require energy, numerical stability, and formant-trajectory checks; success cannot be declared based solely on curves appearing smoother.

### 3.3 LF Parameter Estimation Method

This is the issue that most needs to be spelled out clearly in the formal proposal.

The recommendation is a **three-step approach**, not starting with neural network training:

**Step 1: Extract observables from reference speech.** Use existing reference singing to estimate F0, spectral envelope, harmonic decay, periodic waveform, and aperiodicity. First filter stable voiced segments suitable for analysis, avoiding mixing consonants, strong glides, and onset transients into parameter fitting.

**Step 2: Inverse filtering for initial estimation only.** Approximate compensation for vocal-tract effects to obtain preliminary glottal waveforms, then fit LF parameters. Inverse filtering results may be unreliable for high-F0 singing, strong tract coupling, and high registers; therefore, confidence scores and failure flags must be retained.

**Step 3: Constrained fitting with joint waveform-spectrum error.** Optimize interpretable parameters on the existing LF parameterized model, comparing synthesized vs. reference spectral tilt, harmonic structure, and periodic morphology. Only if the expressive capacity of this low-dimensional model is proven insufficient should learning-based parameter estimation be considered.

**Data source:** Prefer existing DSS reference speech; no need to record new data first. New data collection is only supplemented when existing samples cannot cover specific registers or phonation modes.

**Important clarification:** Reverse-engineering the real glottal flow from monaural singing is not the unique solution. Source, vocal tract, recording equipment, and post-processing effects may confound each other. The parameter-fitting goal should be to find effective parameters that stably reproduce target acoustic features, not to claim recovery of a unique true physiological glottal state.

### 3.4 Phase A Resource Control

Concerns about requiring weeks or months are reasonable for full corpus studies, but the first-round diagnosis need not cover all combinations.

**Recommendation: First conduct a small pilot with explicit exit conditions.**

| Stage | Estimated Effort | Exit Condition |
|:--|:--|:--|
| A0: Implementation audit | 1-2 engineering days | Waveguide losses, boundary conditions, sample rate, and segment count — all key configurations traceable |
| A1: Small-sample baseline | 2-4 engineering days | Key differences between natural and rendered speech can be reproducibly measured |
| A2: Minimal intervention | 3-5 engineering days | At least one modification shows independent, reproducible improvement or is falsified |
| A3: Singing generalization validation | Expand based on results | Gains and degradations across registers, vowels, tones, and transition regions are quantified |

The above are engineering-planning estimates, not verified schedule commitments; they do not include large-scale data organization, training, or comprehensive human listening tests. If current code lacks reliable waveguide verification and unified evaluation tools, actual schedules may be longer.

**First-batch sample recommendations — prioritize covering:**

- **Sustain vowels:** Identify foundational source and tract defects;
- **Same vowel across registers:** Identify source-parameter dependence on pitch;
- **Different vowels at similar pitch:** Identify tract-source parameter coupling;
- **Onsets, glides, and sustained tones:** Identify transient, continuous-transition, and periodic-variation issues;
- **Complete syllables with initials and codas:** Verify whether improvements on sustain vowels truly translate to syllable-level naturalness.

These are diagnostic layers, not a requirement to collect all possible combinations in one shot. Expand sample coverage for whichever defect class proves most prominent in the first round.

### 3.5 Decision Documents and Gates

Per the production-path freeze requirements, the waveguide should currently be treated as a **verified differentiable acoustic core** that has not yet been fully validated. Therefore, the rendering-quality study should have two distinct decision gates:

- **DR-1:** Whether controlled modifications and independent verification of the physical rendering core are permitted.
- **DR-2:** Whether sufficient evidence exists to permit introduction or unfreezing of the Neural Renderer.

Passing the former does not automatically pass the latter.

The following deliverables should be produced:

1. **Acoustic Baseline Report:** Differences among natural references, current physical rendering, and WORLD/D4C diagnostic results.
2. **Parameter Attribution Report:** Distinguish contributions of source, tract, dynamic transitions, and post-processing; mark which conclusions have direct evidence and which remain hypotheses.
3. **Minimal Intervention Control Results:** Current production baseline, LF improvement, vocal-tract detail improvement, combined approach, and WORLD reference.
4. **Singing-Specific Acceptance:** Covering register changes, sustained tones, glides, vibrato, tones, and codas — not limited to sustain vowels.
5. **Independent Design Review (DR):** Only after evidence supports modification scope, acceptance thresholds, and rollback plans should production rendering path modifications be permitted.
6. **Neural Renderer Decision:** First solidify the effective portions of traditional methods; only include in subsequent evaluation those residuals proven unsolvable by controlled physical parameters.

---

## Part IV: Synthesized Final Recommendations

### 4.1 Priority Order

Based on the synthesis of all three perspectives, the recommended priority order is:

1. **Glottal source parameterization + HNR/noise modeling** — largest expected gain. Implement the three-step LF estimation method (extract → inverse filter → constrained fit) rather than jumping to neural approaches.
2. **BW/Q, spectral tilt, and valley certification** — closes the residual perceptual gap. Add as independent acoustic parameters at the rendering layer, not baked into certified geometry.
3. **Continuous transitions and fractional-delay smoothing** — implement bounded area-function interpolation first, then compare with reflection-coefficient interpolation in controlled experiments.
4. **F0 micro-prosody** — analyze reference singing first; do not change note targets or tonal identity in the first round.
5. **Coda and release refinement** — extend the existing event framework with parameterized control.

### 4.2 Acceptance Criteria

The study should produce the following acceptance artifacts:

| Layer | Metrics | Test Method |
|:--|:--|:--|
| Acoustic | HNR, CPP, F1-F4 BW, spectral tilt, valley depth | Compare with natural references |
| Rendering | Transition artifacts, transient stability, lip-radiation behavior | Signal inspection and AB listening |
| Perceptual | Word-level identification, MOS, ABX, wave-2 re-test | Confirm improvement over 2/9 baseline |

The wave-2 2/9 result should be kept as a perceptual baseline. After the renderer upgrade, we should observe higher identification accuracy, reduced "neither" responses, and more interpretable DVI morph behavior.

### 4.3 Final Ruling

The synthesized position is: **adopt the third-party three-phase methodology, but clarify the engineering objective from "improve synthetic voice" to "identify and fix verifiable defects in the source-filter-dynamic articulation chain."**

**First verify what the physical renderer can achieve, then decide what remaining burden falls on learning-based rendering.** This approach:

- Does not break DSS's articulation-identity constraints in the pursuit of naturalness;
- Does not reject learning-based compensation where it is genuinely needed due to adherence to the existing physical model;
- Produces a controlled experimental answer to the critical question: how much of the poor listening quality can be fixed by existing physical and signal-processing methods, and how much genuinely requires learning-based rendering.

The most reasonable first formal topic remains:

**DSS — Source-Filter Rendering Quality Audit & Minimal Intervention Study**

With scope limited to sustain vowels and controllable phonation conditions, proceeding through the A0/A1/A2/A3 staged resource plan, producing the six deliverables listed in Section 3.5, and gating any further architectural changes (Neural Renderer unfreezing) behind the DR-1/DR-2 decision framework.

This is the path that maximizes diagnostic power while minimizing architectural risk.
