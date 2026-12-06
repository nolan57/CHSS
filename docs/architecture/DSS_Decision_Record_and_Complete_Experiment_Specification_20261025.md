# DSS Project Decision Record and Complete Experiment Specification

**Document ID:** DSS-DECISION-COMPLETE-001

**Version:** 1.0

**Status:** Superseded by `_2025102503.md` (v2.1) via `_2025102502.md` (v2.0) — retained as evidence; do not cite this edition as current authority (note: filename dates do not sort; this v1.0 predates both).

**Publication Date:** 2026-10-25

**Applicable To:** DSS (Differential Singing Synthesis) Project

---

## 1. Executive Summary

This document compiles all formal decisions, measurement results, and experimental findings from the DSS project through the current state, and establishes the complete experiment pipeline for subsequent work. The narrative arc is as follows:

1. **Formal Panel (N>=5, 8 sessions)** revealed a pooled word-level identification rate of approximately 0.34 (19/56), far below the 0.70 threshold, with structured and reproducible failure modes (e/i->a confusion axis universal across all 5 listeners).

2. **Verdict (a)** was selected: issue formal P-A_FAIL determination, re-register panel gates for non-primary listeners, and adopt the full Entry Specification.

3. **C1-B measurements (B-m1/B-m2)** revealed that the envelope distance metric is saturated at the current reference scale – the variability floor of the reference set itself swallows the render-natural difference, rendering the metric unable to discriminate quality.

4. **Gate 1 ASR Baseline** using Qwen3-ASR (Cantonese) returned 0/14 = 0.000 – all 14 renders transcribed as filler words. Cross-instrument triple consistency confirmed: Mandarin Paraformer 1/14, Cantonese Qwen3-ASR 0/14, 5 human listeners pooled 0.27 – three completely different "listeners" all failed on the same renders.

5. **Phase B Five-Group Controlled Comparison** proved that WORLD resynthesis achieves near-natural performance (~0.9+ word ID) on the same instrument, while all DSS variants (frozen render, singer LF, loss 0.5, B+C dual-lever) scored 0/8. The judgment TRADITIONAL_LEVER_INSUFFICIENT was triggered.

6. **DR-2 (Neural Renderer / Constrained Learning Residual)** was approved with hard constraints: articulatory identity, F0, formant positions, and phoneme boundaries must not be taken over by the learning process. Phase 0 (WORLD Equivalence Comparison) is embedded within the DR-2 pre-registration as a diagnostic step, not as a separate pre-approval gate.

---

## 2. Verdict (a): P-A_FAIL Formal Determination

### 2.1. Panel Results

A formal listening panel (N >= 5 listeners, 8 sessions, all ATTESTED) was conducted on the DSS JUI track. This remains the most consequential result on the JUI track to date.

**Pooled results (all listeners x all sessions, descriptive):**

| Unit | Identification Rate | Pattern |
|:--|:--|:--|
| bu 不 | 3/5 (best) | – |
| ba/bo/侶/做/再/唏/回 | 2/5 | Mixed |
| 兆/拋 | 1/5 | – |
| **de 得 / di 地** | **0/5, all substituted** | **e/i->a axis: all 5 listeners universally** |
| **優 / 唯** | **0/5** | – |

**Pooled word-level identification rate: approximately 0.34 (19/56) – explicit FAIL** (far below the 0.70 threshold).

### 2.2. Two Cross-Listener Replicated Findings

**Finding 1: The e/i->a confusion axis is universal across listeners.**

de/di received 0/5 correct across all 5 listeners, with all responses substituted toward the 'a' family. This is no longer a single-listener directional effect; it is a formal cross-listener finding. The rendering itself carries systematic distortion in the e/i vowel region.

**Finding 2: Mode drift – non-expert listeners force-choice rather than decline.**

Where the primary listener (001) responded "neither" (i.e., declined to answer) due to poor audibility, new listeners made forced choices that landed on the 'a' family confusion axis. Non-expert listeners encountering poor-quality renders do not say "I can't hear this" – they guess an adjacent word. This means the true problem is worse than the panel data reflects: users do not realize they are mishearing; they simply understand the wrong word. The catch-main coherence also holds cross-listener (de/di/bo all lose points on each listener's catch trials).

### 2.3. Decision: Verdict (a)

Two disposal options were presented:

- **(a)** Re-register panel gate for non-primary listeners (validity = ATTESTED + all responses, catch scores converted to descriptive rows) -> issue formal **P-A_FAIL** determination.
- **(b)** Maintain NO_VERDICT, treat the pooled table itself as a finding.

**Decision: (a) is selected.**

Rationale: Maintaining NO_VERDICT would reduce this data to a "descriptive finding" and strip it of the coercive force needed to drive corrective action. The P-A_FAIL is panel-level evidence of structured, reproducible failure across the population – it closes every exit route of "I think it's fine" and "let's tweak it more," compelling the process to enter the C1-B diagnostic and remediation phase.

### 2.4. Full Execution of Verdict (a) (commit 291e73f)

1. **Formal P-A_FAIL determination issued:** Non-primary listener gate re-registered (validity = ATTESTED + all responses, catch converted to descriptive rows – the Ruling-(i) gate was calibrated to the primary listener's skill level, duly recorded). 5/5 listeners valid, pooled **0.2714** (CI [0.18, 0.39]), non-inferiority failure against natural baseline (1.0).

2. **Render freeze + full Entry Specification adoption:** Gate 0 self-check (>=80% first-listen identification) -> Gate 1 ASR objective pre-screen (word ID >=0.85, SoulX-Singer preprocess model + MCD/PESQ/STOI) -> Gate 2 rapid listening (>=0.70) -> Gate 3 panel – rendering quality experiment gates mandatory; other experiments follow by reference.

3. **C1-B B-m1/B-m2 executed immediately.**

---

## 3. C1-B Measurement Results: Envelope Distance Metric Saturation

### 3.1. B-m2 (Representation Control)

| Measurement | Result | Judgment |
|:--|:--|:--|
| B-m2 (representation control) | Peak pickup 9.93 vs FFT 10.11 dB; cheaptrick reversed to 19.5 | **REPRESENTATION_ROBUST** – not an FFT/harmonic sparsity artifact |

The representation is robust: the envelope distance signal is not a spectral artifact.

### 3.2. B-m1 (Variability Floor)

| Measurement | Result | Judgment |
|:--|:--|:--|
| B-m1 (variability floor) | Natural-Natural LOO floor 10.01 dB ≈ Render-Natural 10.11 dB (ratio 1.01) | **Metric Saturation**: The difference between two natural spans within the reference set itself is as large as the render-natural difference |

### 3.3. Implication: Envelope Distance Metric is Saturated

The "7.5-14 dB envelope defect" lies within the reference set's own variability floor – this metric has no discriminative power for render quality at the current reference scale. **B-m3 (render-side intervention arm) is not opened** per pre-registered gate conditions (conditions not met); per the post-C1A gate #3 directive: fix the reference and measurement design (more spans per vowel, speaker-controlled), and never write measurement error into production.

### 3.4. Honest Global Picture

| Item | Status |
|:--|:--|
| Real defect | Panel-level perceptual failure (P-A_FAIL 0.27, e/i->a axis universal across 5 listeners) – population-level, structured, reproducible |
| Failed instrument | Envelope distance metric cannot localize it (swamped by reference variability) |
| Next localization instrument | Entry-Spec gate chain (perceptual anchoring): Gate 0 (5-minute self-check) intercepts obvious defects; Gate 1 (ASR objective screen) – both two orders of magnitude cheaper than panel |

---

## 4. Gate 1 ASR Baseline Pipeline

### 4.1. Integration Facts

**Fact 1: Language parameter is Cantonese, not yue.**

The official qwen_asr package (v0.0.6) language table writes Cantonese as the full name "Cantonese"; passing "yue" is rejected by the API (supported list verified and archived). The effect is equivalent to the requested Cantonese-specific recognition.

**Fact 2: Integration arc (all registered):**

The local checkpoint using original thinker.* key names is incompatible with transformers 5.20.2 direct loading (the processor does not expand audio tokens to feature windows; the latest version has no fix; this期间 also encountered Windows symlink segfaults). **Ultimately resolved natively by the official qwen_asr package** – the model loads directly from the original directory, 5-second load, 2 seconds per inference, funasr/Paraformer coexist without disruption.

### 4.2. Unified Frozen-State Baseline

**Qwen3-ASR (Cantonese): 0/14 = 0.000** – all 14 renders transcribed as filler words/discourse markers (嗯 x8, 啊 x2, 你, 哦, 係, 诶).

### 4.3. Cross-Instrument Triple Consistency

| Listener Type | Result |
|:--|:--|
| Mandarin Paraformer | 1/14 |
| **Cantonese Qwen3-ASR** | **0/14** |
| 5 Human Listeners (panel) | Pooled 0.27 (unit-level) |

Three completely different "listeners" (Mandarin machine, Cantonese machine, human beings) all failed on the same renders with consistent failure modes (non-lexicalized vocalization / guessing-level) – the conclusion that the frozen render state does not carry identifiable syllable identity is now **instrument-independent**. Gate 1 baseline is complete; Direction 1 (formant position/bandwidth) intervention experiment baseline anchor is ready. "go" initiates execution.

---

## 5. Phase B: Five-Group Controlled Comparison

### 5.1. Results (Valid Word-Level Instrument, Natural Baseline ≈ 1.0)

| Group | Configuration | Word ID | Character Rate |
|:--|:--|:--|:--|
| Natural (validity ceiling) | Real speech slices | ≈1.0 | ≈1.0 |
| **E – WORLD Resynthesis** | Parametric resynthesis of same natural slices | **Near-natural** (isolated word errors only: 满没留→没没留, 優美動人→很有味道人, 数晚→数码) | ~0.9+ |
| **A – Frozen Render** | Current | **0/8** | **0.000** |
| **B – Singer LF** | Fitted L1 source | 0/8 | 0.000 |
| **C – loss 0.5** | A0-calibrated loss value | 0/8 | 0.000 |
| **D – B+C** | Dual lever | 0/8 | 0.000 |

### 5.2. Three Layers of Meaning

**1. The defect is DSS-chain-specific, not "synthesis" per se.**

Group E proves that the parametric vocoder (WORLD) works perfectly on the same instrument with the same material – WORLD achieves near-perfect scores. The DSS LF source + waveguide + CV template full-chain output is treated by ASR as a single filler word. This eliminates the exit routes of "the ASR instrument is bad," "the test method is wrong," and "parametric synthesis is inherently insufficient."

**2. Traditional levers produce zero movement on valid instruments.**

The pre-registered reading of proposal §1.4: **TRADITIONAL_LEVER_INSUFFICIENT** is triggered. The LF source parameters and loss bandwidth – the two registered traditional levers – contribute almost nothing to "carrying syllable identity" in DSS's current architecture.

**3. Phase C evidence base is now complete.**

The answer to the two-document-designed final question – "how much can physics/parametric methods fix, and how much residual truly requires learning-based rendering补 (fill)?" – is already out: the two registered levers (source parameters, loss bandwidth) **cannot fix it**.

### 5.3. Implications for DR-2

Since traditional levers are insufficient, the next step is **pre-registration of constrained learning residual** (e.g., DDSP-style harmonic + noise differentiable synthesis, or neural residual correction), with hard constraints carried from the proposal: articulatory identity / F0 / formant positions / phoneme boundaries must not be taken over by the learning process; acceptance proceeds via Entry-Spec four gates (Gate 0 self-check -> Gate 1 word-level ASR >= 0.85 -> Gate 2 rapid listening -> Gate 3 panel).

---

## 6. DR-2: Neural Renderer / Constrained Learning Residual

### 6.1. Approval Decision

**DR-2 is approved.**

The Phase B results demonstrate that traditional levers (LF source parameters and loss bandwidth) contribute almost nothing to "carrying syllable identity" in DSS's current architecture. A constrained learning residual approach is needed to quantify "how much can learning-based rendering补 (fill)."

### 6.2. Hard Constraints

The following must be explicitly provided by DSS's physics chain and must NOT be taken over by the learning module:

- **Articulatory identity** (构音身份)
- **F0** (fundamental frequency)
- **Formant positions** (共振峰位置)
- **Phoneme boundaries** (音素边界)

The learning module is responsible only for "the residual between the physics chain output and identifiable speech." This ensures that even if neural rendering is ultimately introduced, DSS's traceable chain (a19 -> a44 -> PhonemeState -> Kelly-Lochbaum) is not swallowed by a black box.

### 6.3. Acceptance Criteria

Acceptance proceeds via the **Entry-Spec four gates**:

| Gate | Check | Pass Threshold |
|:--|:--|:--|
| Gate 0 | Developer self-check | >= 80% first-listen ID, no systematic confusion |
| Gate 1 | ASR objective pre-screen | Word ID rate >= 0.85 (using SoulX-Singer preprocess model + MCD/PESQ/STOI) |
| Gate 2 | Small-scale rapid listening | Identification rate >= 0.70 (1-2 listeners, 10-15 words) |
| Gate 3 | Formal panel | Pre-registered success criteria met (MUSHRA/ABX, N>=5, ATTESTED) |

---

## 7. DR-2 Phase 0: WORLD Equivalence Comparison

### 7.1. Rationale

Group E (WORLD resynthesis) achieves near-natural performance, proving the parametric vocoder itself works fine. The question then becomes: **where exactly in the DSS chain is the problem?** The answer requires comparing DSS output against WORLD's equivalence chain to identify which equivalent环节 falls below WORLD's identifiable baseline.

### 7.2. Phase 0 Placement: Embedded in DR-2, Not a Separate Pre-Approval Gate

**Phase 0 (WORLD equivalence comparison) should be embedded as a diagnostic step within the DR-2 pre-registration, NOT as a separate pre-approval gate that blocks DR-2立项.**

**Reasoning:**

- DR-2's essence is "constrained learning residual" – it needs to answer: given that the physics chain explicitly provides articulatory identity, F0, formant positions, and phoneme boundaries, how much can the learning module补 (fill)?
- WORLD comparison alone cannot directly provide DR-2's hard constraints; it can only tell you where DSS falls below WORLD's identifiable baseline.
- **But WORLD comparison determines how DR-2's residual is defined:** If the envelope has collapsed, the residual should be constrained to envelope correction; if the envelope is normal but the excitation is distorted, the residual should be constrained to the source end.
- Therefore: WORLD comparison is worth doing, but not worth standalone立项 to slow down DR-2. It should serve as DR-2's前置诊断 (pre-diagnostic), not前置审批 (pre-approval gate).

This approach avoids both returning to the old pattern of "repeated experiments" and the risk of DR-2 defining the wrong residual from the start.

### 7.3. Cross-Chain Equivalence Table

| Dimension | WORLD Side | DSS Side – Items to Verify |
|:--|:--|:--|
| **Excitation Source** | Pulse train + aperiodic noise, controlled by F0 | LF source phase continuity, closure instant, Glottal Flow waveform – check for abnormal harmonics / DC offset |
| **Spectral Envelope** | Estimated by CheapTrick, carries vowel/consonant identity | Waveguide reflection coefficients -> spectral envelope stability; check if e/i F2/F3 are suppressed toward 'a' family |
| **Aperiodic Component** | Aperiodicity controls frication, plosion, breathiness | Check if DSS noise/turbulence model is missing; check if voiceless segments are over-periodized |
| **Temporal Structure** | Frame-level envelope continuity, smooth F0 trajectory | Check PhonemeState switching, phoneme boundaries, transitions for breaks or transient distortion |
| **Output Representation** | Time-domain waveform directly recognizable by ASR/humans | Check DSS output for envelope saturation, clipping, formant trailing, frame-to-frame jumps |

### 7.4. Phase 0 Execution Steps

**Step 1: Spectral Envelope – Does it Carry Phonemic Identity?**

Extract spectral envelopes from both DSS output and natural audio using CheapTrick (or equivalent) and overlay on the same plot.

- If e/i F2/F3 peak positions have collapsed toward 'a': the problem lies primarily in the vocal tract / waveguide mapping.
- If envelope peak positions are basically correct but ASR still scores 0/14: the problem lies more likely in the excitation source or aperiodic components.

**Step 2: Excitation Source – Does it "Sound Like Speech"?**

Examine LF source output: check for abnormal sub-harmonics,周期断裂 (periodicity breaks), closure instant overshoot. WORLD's excitation is simple but guarantees stable pulse structure and reasonable aperiodicity; if DSS's source is unstable from the start, even a correct waveguide will sound like filler words.

**Step 3: Waveguide Reflection Coefficients – Physically Valid?**

Kelly-Lochbaum waveguide is sensitive to reflection coefficients. Check for |r| >= 1, fractional delay interpolation instability, insufficient sampling rate – all of which can distort formants or produce non-speech-like spectral structures.

**Step 4: CV Template and PhonemeState Transitions**

Check if envelope jumps occur at phoneme boundary switches – ASR loses segmental cues; this is more fatal than individual static vowel errors because the entire segment gets classified as "non-lexicalized vocalization."

**Step 5: Minimal Isolation Experiments**

Run two isolation synthèses:

- **DSS F0 + WORLD envelope + WORLD aperiodicity**
- **WORLD F0 + DSS envelope**

Whichever path loses scores localizes the responsibility to "source" vs. "filter."

### 7.5. How Phase 0 Results Determine DR-2 Residual Arm Morphology

| Phase 0 Finding | DR-2 Residual Arm Priority |
|:--|:--|
| Envelope collapsed | Prioritize spectral envelope / formant position and bandwidth correction |
| Envelope normal but excitation distorted | Prioritize LF source / periodicity structure / aperiodic component correction |
| Both deviate | DR-2 must constrain both source and filter ends, but must not release phoneme identity |

---

## 8. Complete Experiment Pipeline: Current State and Next Steps

### 8.1. Current State Snapshot

| Item | Status |
|:--|:--|
| Formal verdict | **P-A_FAIL**, pooled 0.2714, CI [0.18, 0.39], non-inferiority failure, 5/5 listeners valid |
| Render version | **Frozen** – no render may enter any listening test without passing Gate 0-2 |
| Entry Specification | **Adopted and active**: Gate 0 self-check -> Gate 1 ASR pre-screen -> Gate 2 rapid listening -> Gate 3 panel |
| C1-B B-m1/B-m2 | **Executed**: envelope distance metric saturated at current reference set; B-m3 not opened |
| Gate 1 ASR baseline | **Complete**: Qwen3-ASR Cantonese, 0/14, triple consistency confirmed |
| Phase B | **Executed**: traditional levers show zero movement, TRADITIONAL_LEVER_INSUFFICIENT triggered |
| DR-2 | **Approved**, Phase 0 WORLD equivalence comparison embedded in pre-registration |
| Next step | Execute DR-2 Phase 0 -> Define residual arm based on results -> Execute DR-2主体 -> Accept via Entry-Spec four gates |

### 8.2. Execution Order

1. **Draft DR-2 pre-registration framework** (including Phase 0 WORLD equivalence comparison)
2. **Execute Phase 0: WORLD equivalence comparison** (spectral envelope / F0 / aperiodicity side-by-side comparison + minimal isolation experiments)
3. **Phase 0 results determine DR-2 residual arm morphology**
4. **Execute DR-2主体** (constrained learning residual)
5. **Acceptance via Entry-Spec four gates** (Gate 0 self-check -> Gate 1 word-level ASR >= 0.85 -> Gate 2 rapid listening -> Gate 3 panel)

### 8.3. Four-Direction Diagnostic Priority

Within the Entry-Spec gate chain, each candidate intervention is tested sequentially. Every modification must pass Gate 0/1 before entering any listening test:

| Priority | Direction | Rationale |
|:--|:--|:--|
| **1 (highest)** | Vowel formant position and bandwidth | Directly corresponds to e/i->a confusion axis |
| **2** | Source spectral tilt and closure characteristics x F0 | Second-order effect on vowel identity |
| **3** | Periodicity variation and noise model | Aperiodic component quality |
| **4** | Transition dynamics (consonant->vowel衔接) | Segmental boundary integrity |

---

## 9. Revision History

| Version | Date | Author | Description |
|:--|:--|:--|:--|
| 1.0 | 2026-10-25 | DSS Team | Initial publication. Compiles all verdicts, C1-B measurement results, Gate 1 ASR baseline, Phase B findings, DR-2 approval, and WORLD comparison strategy into a single comprehensive document. |

---

## Appendix A: Quick Reference Checklist

| Gate | Check | Tool/Method | Effort | Pass Threshold |
|:--|:--|:--|:--|:--|
| 0 | Developer self-check | Human listening | 5-15 min | >= 80% first-listen ID, no systematic confusion |
| 1 | ASR objective pre-screening | Qwen3-ASR Cantonese (qwen_asr package) + SoulX-Singer preprocess model + MCD/PESQ/STOI | < 5 min (automated) | Word ID rate >= 0.85, no metric degradation |
| 2 | Small-scale rapid listening | 1-2 listeners, 10-15 words | 5-10 min | Identification rate >= 0.70 |
| 3 | Formal panel | MUSHRA/ABX, N>=5, ATTESTED | 1-3 hours | Pre-registered success criteria met |
| DR-2 Phase 0 | WORLD equivalence comparison | CheapTrick envelope extraction + minimal isolation synthesis | Variable | Determines DR-2 residual arm morphology |

---

## Appendix B: Definitions

| Term | Definition |
|:--|:--|
| **DSS** | Differential Singing Synthesis – the project's parametric singing synthesis pipeline |
| **Panel** | A formal listening test with N >= 5 listeners, ATTESTED status, producing statistically valid results |
| **ATTESTED** | Listener status confirming the listener completed all sessions with valid responses |
| **Confusion Axis** | A systematic pattern where one phoneme is consistently misidentified as another (e.g., e/i -> a) |
| **Gate** | A mandatory checkpoint in the experiment entry pipeline |
| **WER** | Word Error Rate – ASR-measured word recognition error rate |
| **CER** | Character Error Rate – ASR-measured character recognition error rate |
| **MCD** | Mel Cepstral Distortion – objective measure of spectral envelope quality |
| **PESQ** | Perceptual Evaluation of Speech Quality – objective measure of speech quality |
| **STOI** | Short-Time Objective Intelligibility – objective measure of speech intelligibility |
| **MUSHRA** | Multiple Stimuli with Hidden Reference and Anchor – standardized listening test methodology |
| **ABX** | Forced-choice listening test methodology comparing two stimuli against a reference |
| **CI/CD** | Continuous Integration / Continuous Deployment – automated build and test pipeline |
| **P-A_FAIL** | Formal panel-level failure determination under Verdict (a) – pool identification rate fails non-inferiority against natural baseline |
| **TRADITIONAL_LEVER_INSUFFICIENT** | Judgment that traditional adjustment levers (LF source parameters, loss bandwidth) produce no measurable improvement on valid instruments |
| **REPRESENTATION_ROBUST** | Judgment that the envelope distance signal is genuine and not an FFT/harmonic sparsity artifact |
| **DR-2** | Decision Record 2 – Neural Renderer / Constrained Learning Residual立项 |
| **Phase 0** | WORLD Equivalence Comparison – diagnostic step embedded within DR-2 pre-registration |
| **Entry Specification** | The four-gate experiment entry specification (DSS-SPEC-RQ-001) |
| **Qwen3-ASR** | Qwen3-ASR-1.7B – the ASR model used for Gate 1 baseline, accessed via official qwen_asr package |
| **WORLD** | A parametric speech synthesis system using F0 + spectral envelope + aperiodicity analysis-synthesis chain |
| **CheapTrick** | A spectral envelope estimation algorithm used as alternative to WORLD's envelope extraction |
| **LF Source** | Lute-like Source / Glottal source model in the DSS pipeline |
| **Kelly-Lochbaum** | A waveguide filter structure used in DSS for vocal tract simulation |
| **CV Template** | Consonant-Vowel template system in DSS for phoneme-specific synthesis |
| **Residual** | The difference between physics chain output and identifiable speech, to be learned by the neural module in DR-2 |
