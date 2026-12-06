# AI Singing Architecture: From Singer Recording to Singing a New Song (V1.9)

> ## 🔬 VERIFICATION STATUS ANNOTATION (2026-09-03)
> The control-related sections of this document have since been executed and verified. Status of key V1.9 assumptions:
> - **§2.3 / §2.7 Control Adapter on frozen VITS (speaker-embedding addition injection)**: executed through M1 (cold-start baseline) → M2 (Wav2Vec feature-matching training, incl. the Side-Tuning fallback of Appendix E §10) → M2.1 (three-round diagnostic). **Outcome: FAIL.** Gradient signal exists (cos∇ up to 0.72 under deterministic inference + paired losses), but the frozen decoder admits only a narrow *quality-preserving regime*: control authority and naturalness are zero-sum at this injection point (best control configs collapse MOSNet to −0.9; quality-preserving configs lose the mapping). This was formalized as Axiom 3 (local-linearity validity) of the DSS theory and motivated the pivot below. Evidence: `reports/M2_M2.1_Verification_Report.md` (in `docs/reports/`).
> - **§2.5 Wav2Vec feature matching + curriculum learning**: both techniques verified effective *as gradient-signal restorers* (M2.1 R2/R3) — the residual blocker is the injection point, not the losses.
> - **Replacement path (current)**: the 6D-control synthesis is being verified on a hand-built differentiable-DSP engine (DSS: LF glottal model + differentiable vocal tract), where the 2D control pathway (F0 + Tension) now passes end-to-end (partial correlation 0.837 on the envelope-centroid observable) with full-rank Jacobians throughout. Evidence: `reports/DSS_Verification_Master_Report.md` (in `docs/reports/`).
> - M1 methodology (Appendix E protocol) itself **PASS** — the failure is specific to the frozen-VITS injection route, not to the verification methodology.
> Full decision log: root `../README.md`.

## V1.9 Changelog (Major Architectural Refinement)

Based on V1.8 evaluation (Round 12), which identified: (1) VITS control signal interface was underspecified — KNN's 6D physical parameters had no clear injection point in VITS architecture → solved via Control Adapter (external MLP mapping to Style Token space, zero VITS modification); (2) Per-Singer LoRA on Flow layers poses mathematical risk (may break normalizing flow invertibility) → restricted LoRA to Vocoder/Decoder layers only, default path uses Control Adapter for all style control; (3) MOSNet scalar optimization has sparse gradients → replaced with Wav2Vec perceptual feature matching (dense gradient field) + curriculum learning; (4) V2 distillation path was overspecified as "DiffSinger→VITS distillation" which has incompatible probability frameworks → restructured as "Controller Migration + Data Distillation"; (5) "Zero-cost singer switching" narrative was imprecise → redefined as "zero full-model retraining + millisecond-level adapter loading"

### Structural Changes in V1.9:

| Change | V1.8 | V1.9 | Rationale |
|--------|------|------|-----------|
| Control Signal Interface | "Parameter Mapper MLP → VITS Control Signals" (vague on injection) | Control Adapter: external MLP mapping 6D params → Style Token space, zero VITS modification | VITS was not designed for external control signals; Control Adapter learns the "translation" without modifying VITS internals |
| Per-Singer Adaptation | "Fine-tune last 1-2 layers" | Per-Singer Control Adapter (shared across singers) + Optional Per-Singer Vocoder LoRA (Decoder/Vocoder only, NOT Flow) | Flow layer LoRA may break invertibility constraint (R11); Control Adapter handles all style control |
| Aesthetic Loss | MOSNet scalar optimization + Wav2Vec features | Wav2Vec perceptual feature matching (primary) + optional MOSNet (secondary) | MOSNet gradients are sparse (scalar output); Wav2Vec features provide dense gradient field |
| Training Strategy | Fixed loss weights | Curriculum learning (3 phases) + GradNorm adaptive weighting | Aesthetic terms too weak at start; curriculum prevents aesthetic gradient drowning |
| V2 Upgrade Path | "Distill DiffSinger into VITS student" | Controller Migration (direct transfer) + Data Distillation (DiffSinger generates training pairs) | DiffSinger (diffusion) and VITS (flow) have incompatible probability frameworks; direct distillation is ill-posed |
| "Zero-Cost Switching" | "Zero-cost singer switching" (imprecise) | "Zero full-model retraining. Switch = load KNN library (~MB) + speaker embedding (~KB) + optional Vocoder LoRA (~MB). Total: <100ms." | Honest engineering narrative |

### What was ADDED in V1.9:

- Section 2.3: Control Adapter — detailed architecture (MLP: 6D → Style Token space), training method, Cold Start strategy
- Section 2.3a: Per-Singer Vocoder LoRA (Optional) — restricted to Decoder/Vocoder layers, mathematical safety analysis
- Section 2.5: Enhanced Loss with Curriculum Learning — Wav2Vec feature matching, 3-phase curriculum, GradNorm
- Section 3.3: Curriculum Learning Training Schedule — detailed phase descriptions, weight schedules
- Section 3.7: V2 Upgrade Paths (Restructured) — Controller Migration + Data Distillation (not DiffSinger→VITS distillation)
- Risk Register: R10 (Control Adapter expression capacity insufficient), R11 (Flow LoRA breaks invertibility constraint)
- Appendix A: Originality Analysis updated with Control Adapter dimension
- Appendix D: V1.9 vs V1.8 vs V1.7 comparison table
- Appendix E: Control Adapter Verification Protocol (new pre-M1 verification step)

---

## Chapter Zero: Core Philosophy & Disruptive Conclusions

### One-Sentence Summary

Distill a pronunciation rule model (KNN) as innate foundation from the target singer's recordings, use a differentiable VITS engine (fine-tuned VAE+Flow model) as the physical renderer — replacing DiffSinger's variance model, with KNN taking over all variance model responsibilities. A **Control Adapter** (external MLP) translates KNN's six physical components into VITS's Style Token space without modifying VITS internals. Timbre (Speaker Embedding), singing style (KNN + Control Adapter), and acoustic physics (VITS engine) are completely decoupled. Two-Tier Aesthetic Alignment guides optimization: (1) pre-trained proxies (Wav2Vec perceptual features, emotion classifier) provide professional consensus guidance via curriculum learning, (2) human feedback Reward Model (V2+) provides personal taste alignment. Per-Singer adaptation uses shared Control Adapter + optional Vocoder LoRA (Flow layers untouched), enabling zero full-model retraining and millisecond-level singer switching.

### Three Disruptive Conclusions

#### Conclusion 1: VITS as the Differentiable Singing Engine

Reposition the acoustic model as a differentiable, fine-tuned VITS model:

- Pre-trained on massive multi-singer data (OpenSinger, M4Singer)
- Fine-tuned (last layers only) on target singer data
- End-to-end differentiable by architecture — VAE + Normalizing Flow has no iterative sampling steps
- Gradients flow freely through the entire model during backpropagation
- Fast inference (single forward pass, no iterative denoising)
- High audio quality comparable to diffusion models

This solves the V1.5/V1.6 fatal flaw: the diffusion model's T-step sampling process makes backpropagation infeasible (memory explosion, vanishing/exploding gradients). VITS is differentiable by design.

#### Conclusion 2: KNN Replaces Variance Model

The core insight: the acoustic model does not need to learn singing style. It only needs to do "physical rendering" well. If an acoustic model can achieve "given a phoneme + a set of component parameters → correct spectrogram", it is perfectly competent. It does not need to know what "Jay Chou's singing style" or "G.E.M.'s explosive power" is — those are controlled by our "brain" (KNN pronunciation rule model).

KNN outputs six interpretable physical components:
1. **Airflow** (breath pressure)
2. **Vocal Fold Tension** (vocal fold vibration patterns)
3. **Larynx Position** (resonance cavity shape)
4. **Resonance** (formant frequencies)
5. **Attack** (onset transient characteristics)
6. **Vibrato** (periodic pitch/ amplitude modulation)

These replace DiffSinger's variance model outputs (energy, breathiness, voicing, tension), providing a more physically meaningful and controllable parameterization.

#### Conclusion 3: Timbre/Style Decoupled via Control Adapter (V1.9 Upgrade)

| Layer | Controller | Responsibility |
|-------|-----------|---------------|
| Singing Style / Expression / Manner | KNN + Control Adapter (Brain) | Determines "how to sing" — KNN provides initial parameters, Control Adapter translates to VITS Style Token space |
| Timbre (Voice Color) | Speaker Embedding + Optional Vocoder LoRA (Timbre Source) | Provides the "voice material" — speaker embedding for identity, optional LoRA for timbre refinement |
| Physical Acoustic Rendering | VITS Engine (Vocal Tract) | Responsible for "producing sound" — frozen or minimally fine-tuned |

Key points:
- **Control Adapter** is the "translator" between KNN's physical parameter space and VITS's latent control space
- Control Adapter is **shared across all singers** (physical laws are universal) — switching singers only requires loading a new KNN library + speaker embedding
- **Optional Per-Singer Vocoder LoRA** (Decoder/Vocoder only) for timbre refinement — Flow layers are NEVER modified
- This is like: KNN is the "conductor" who knows the score, Control Adapter is the "interpreter" who translates the conductor's intentions into the orchestra's (VITS) language, and the VITS engine is the "orchestra" that produces the sound

#### Conclusion 4: Two-Tier Aesthetic Alignment

| Tier | Component | Role | When | What It Represents |
|------|-----------|------|------|-------------------|
| First Tier | Pre-trained Aesthetic Proxies (Wav2Vec perceptual features, emotion classifier) | "Professional consensus baseline" — ensures the output is perceptually reasonable, emotionally appropriate, and timbrally coherent | V1 (current) | The "academy-trained basics" — what professional musicians agree sounds "good" |
| Second Tier | Human Feedback Reward Model (Expression Reward Model) | "Personal taste ceiling" — fine-tunes the output to match a specific producer's/artiste's unique aesthetic preferences | V2+ | The "personal artistic style" — what makes a specific singer's voice unique and irreplaceable |

Why Two Tiers?
- The first tier (V1) works with **zero human annotation** — all proxy models are pre-trained and frozen
- The second tier (V2+) captures **idiosyncratic preferences** that no general model can predict
- Together they form a complete aesthetic alignment mechanism: "professional competence" + "personal soul"

Business Value of Two-Tier Alignment:
1. V1: Deliver "professionally competent" singing — better than 80% of mechanical synthesis today
2. V2: Deliver "personally distinctive" singing — indistinguishable from the target artiste's unique expression
3. Data flywheel: Every V1 inference collects controller-parameter → proxy-score pairs, accumulating training data for the V2 Reward Model
4. Customization: Enterprise clients can provide their own "aesthetic preferences" (e.g., a record label's signature sound) as a second-tier fine-tuning target

---

## Chapter One: Architecture Overview

### Overall Pipeline Diagram (V1.9)

```
Input: Song (S) + Key (K) + Voice Reference (V) + Music (M)
    |
    v
[Phase 1: Pre-Training]
Target Singer Recordings -> MFA Alignment -> Acoustic Analysis -> KNN Experience Library
    |
    v
[Phase 2: Controller Training]
KNN (cold start) -> Control Adapter (MLP: 6D -> Style Token) -> VITS (frozen/minimally fine-tuned) -> Audio
    |
    v
Aesthetic Proxy Layer (frozen):
    -> Wav2Vec Feature Extractor (multi-layer perceptual features)
    -> Wav2Vec Emotion Classifier
    -> MOSNet (optional, secondary)
    |
    v
Loss Calculation (Curriculum Learning):
    -> Phase 1 (0-50 steps): Objective Loss only (F0_RMSE + Spectral_L1 + Energy_Smoothness)
    -> Phase 2 (50-200 steps): + Aesthetic Proxy Loss (Wav2Vec Perceptual_L1 + Emotion_KL)
    -> Phase 3 (200+ steps): GradNorm adaptive weighting
    |
    v
Backpropagation through frozen VITS -> Update Control Adapter MLP only
    |
    v
Iterate until converged -> Final Audio Output
```

Human feedback is NOT in the V1 training loop. Humans listen to final versions and optionally make A/B preference choices for V2 Expression Reward Model training. Local regeneration is reserved for V2.

### Core Component Responsibilities (V1.9)

| Component | Responsibility | Training Method |
|-----------|---------------|----------------|
| Pronunciation Rule Model (KNN) | Outputs initial 6D component parameters, replaces VITS variance model | Supervised learning from singer recordings |
| Control Adapter (MLP) | External translator: maps KNN's 6D physical parameters to VITS Style Token space; trained via gradient descent | Cold start from heuristic rules, then curriculum learning with aesthetic proxies |
| Per-Singer Vocoder LoRA (Optional) | Fine-tunes timbre details in Decoder/Vocoder layers only; Flow layers untouched | Low-rank adaptation on target singer data (1-2% params) |
| Aesthetic Proxy Layer | Provides professional consensus guidance via frozen Wav2Vec features + emotion classifier | No training — all models frozen |
| VITS Engine | Fine-tuned differentiable singing model (VAE+Flow); generates audio from parameters | Fine-tune last 1-2 layers on target singer data (not from scratch) |
| Speaker Embedding | Fixed-dimension vector from reference audio; provides timbre identity | Extracted via frozen ECAPA-TDNN / Resemblyzer |

### Key Design Decisions

- **VITS as Differentiable Singing Engine** (V1.7 upgrade): VITS (VAE + Normalizing Flow) is naturally end-to-end differentiable, solving the diffusion model backpropagation infeasibility problem. Fine-tuned on target singer data (last layers only), not trained from scratch
- **KNN Replaces Variance Model**: KNN outputs 6 interpretable physical components, replacing DiffSinger's black-box variance model
- **Control Adapter** (V1.9): External MLP maps 6D params to Style Token space — zero VITS modification needed. Solves the "VITS was not designed for external control signals" problem
- **Per-Singer Adaptation via Shared Control Adapter + Optional Vocoder LoRA** (V1.9): Control Adapter shared across singers; optional per-singer LoRA restricted to Decoder/Vocoder layers (Flow layers NEVER modified)
- **Timbre/Style Decoupled**: Timbre = Speaker Embedding + optional LoRA; Style = KNN + Control Adapter
- **Two-Tier Aesthetic Alignment**: Tier 1 (V1) = pre-trained proxies with curriculum learning; Tier 2 (V2+) = human feedback Reward Model
- **Wav2Vec Feature Matching** (V1.9): Replaces MOSNet scalar optimization for denser gradient signals
- **Curriculum Learning** (V1.9): 3-phase training schedule (objective-only → aesthetic → adaptive)
- **Zero Full-Model Retraining**: Switching singers = load KNN library + speaker embedding + optional LoRA (<100ms)
- **Local regeneration reserved for V2**: V1 focuses on global (full-song) generation
- **Human feedback is "outer loop", not "inner loop"**: Humans make offline A/B choices for future reward model training
- **K (style) is a constraint, not a scoring dimension**: Gives the pronunciation planning layer an initial tendency

### What the First Version DOES Do (V1.9)

1. KNN controller: Pre-trained from target singer recordings, outputs initial 6D component parameters
2. Control Adapter: External MLP that translates KNN's 6D output to VITS Style Token space; trained via curriculum learning with gradient descent
3. VITS engine: Fine-tuned differentiable singing model (VAE+Flow), generates audio from parameters
4. Aesthetic proxy layer: Frozen Wav2Vec perceptual features + emotion classifier provide professional consensus guidance via curriculum learning
5. Optional Per-Singer Vocoder LoRA: Fine-tunes timbre details in Decoder/Vocoder layers only (Flow untouched)
6. Speaker Embedding: Provides timbre identity from reference audio
7. Curriculum learning: 3-phase training schedule (objective-only → aesthetic → adaptive)
8. GradNorm: Adaptive loss weight balancing in Phase 3

### What the First Version DOES NOT Do

- Does NOT modify VITS Flow layers (mathematical safety: invertibility preserved)
- Does NOT use PPO (gradient descent is sufficient)
- Does NOT use Expression Reward Model in V1 (reserved for V2+)
- Does NOT do local regeneration (reserved for V2+)
- Does NOT train aesthetic proxy models (all frozen)
- Does NOT require full model retraining for singer switching

### Upgrade Paths for Each Module

| Module | Current Solution (V1.9) | Future Upgrade |
|--------|------------------------|---------------|
| Perceptual Ear (Auto-Scoring) | Wav2Vec perceptual features + emotion classifier (frozen) | End-to-end neural network scoring model |
| Control Adapter (MLP) | 2-layer MLP, 64 hidden dim, shared across singers | Larger MLP or Transformer-based adapter, multi-task learning |
| Per-Singer Vocoder LoRA | Low-rank adaptation on Decoder/Vocoder only (optional) | Higher rank, multi-layer LoRA, or full Vocoder fine-tuning |
| Aesthetic Proxy Layer | Wav2Vec + MOSNet (frozen) | Distill into single model for efficiency; V2 human feedback Reward Model |
| VITS Engine | Fine-tuned VAE+Flow (last 1-2 layers) | V2: Distill from diffusion model via data distillation (not direct) |
| Vocoder | HiFi-GAN (standard) | V2/V3: Replace with diffusion-based vocoder for higher quality |

### Progressive Path for Human Feedback Replacement

- **Phase 0 (V1.9 — Current)**: Curriculum learning fine-tunes Control Adapter using combined objective + Wav2Vec perceptual loss. Humans listen to final versions and optionally make A/B preference choices (data collected but not used in training). No Expression Reward Model, no local regeneration.
- **Phase 1 (V2 — Expression Reward Model)**: After accumulating sufficient human preference data (100+ A/B pairs), train the Expression Reward Model. Integrate it into the training loop as a subjective reward component alongside the aesthetic proxy scores. This is the "Second Tier" of aesthetic alignment.
- **Phase 2 (V3 — Local Regeneration)**: Add local regeneration capability. The Control Adapter is enhanced with local context awareness (windowed input or lightweight Transformer).
- **Phase 3 (V4+ — End-to-End Optimization)**: Jointly optimize Control Adapter + VITS engine with human feedback. The system becomes a closed-loop "singing coach" that continuously improves.

### V1.9 Success Criteria

| # | Criterion | Metric | Target |
|---|-----------|--------|--------|
| 1 | KNN + Control Adapter produces intelligible singing | MOS (MOSNet) | >= 3.0 |
| 2 | Pitch accuracy | F0 RMSE | <= 50 Hz |
| 3 | Timbre similarity to target singer | Speaker similarity score | >= 0.7 (normalized) |
| 4 | Emotional appropriateness | Emotion classifier agreement with target | >= 70% top-1 accuracy |
| 5 | Gradient descent improves loss | Loss reduction over 100 steps | >= 20% reduction |
| 6 | Wav2Vec perceptual loss decreases | Perceptual feature L1 distance reduction | >= 15% reduction |
| 7 | No obvious artifacts | Human evaluation (5-rater panel) | <= 1 artifact per 30 seconds |
| 8 | Timbre identifiable | Speaker identification from generated audio | >= 60% top-1 accuracy |
| 9 | Style distinguishable | Style classifier agreement with target | >= 65% top-1 accuracy |
| 10 | Control Adapter correlation | Control params vs. acoustic features correlation | >= 0.5 (verified in M1 pre-step) |

---

## Chapter Two: Module Details

### 2.1 Voice Identity Encoder

**Purpose:** Extract a speaker embedding (fixed-dimension vector) from the target singer's reference audio V. This embedding is the "timbre fingerprint" injected into the VITS engine.

**Architecture:** Pre-trained speaker recognition model (e.g., ECAPA-TDNN or Resemblyzer), frozen during V1 training.

**Input:** Reference audio V (any length, ideally 10-30 seconds of clean dry vocals)

**Output:** Speaker embedding vector (e.g., 512-dimensional)

**Injection Mechanism:** The speaker embedding is concatenated with the control signals and fed into the VITS encoder. VITS was pre-trained with speaker conditioning, so it already knows how to use this vector to condition its output on a specific timbre.

### 2.2 Pronunciation Rule Model (KNN)

**Purpose:** Extract and store the target singer's "pronunciation DNA" — how they naturally realize each phoneme/note with specific physical parameters.

**Architecture:** K-Nearest Neighbors lookup over a database of annotated singing segments.

**Process:**
1. Target singer recordings (10-30 songs) are aligned using MFA (Montreal Forced Aligner)
2. Acoustic analysis tools extract: F0 (vocal fold vibration), amplitude envelope (airflow), spectral features (resonance), onset characteristics (attack)
3. These are mapped to 6 physical components: airflow, vocal fold tension, larynx position, resonance, attack, vibrato
4. Each segment is stored as a (phoneme, pitch, duration, 6-components) tuple in the KNN database

**Cold Start:** The Parameter Mapper MLP is initialized with heuristic rules derived from the KNN output, providing a meaningful starting point for gradient descent.

### 2.3 Control Adapter (V1.9 — NEW)

**Purpose:** Translate KNN's 6-dimensional physical component parameters into VITS's Style Token space, enabling external control of the VITS engine without modifying its internal architecture.

**The Core Problem:** VITS was designed for TTS, not SVS. Its native control inputs are phonemes, F0, duration, and speaker embedding. There is no built-in interface for "airflow", "larynx position", etc. Modifying VITS internals to add these inputs would:
- Require retraining the encoder (breaking the "frozen engine" promise)
- Risk corrupting the pre-trained latent space
- Make the adapter singer-specific (not reusable)

**Architecture:**
- **Input:** 6-dimensional vector [airflow, vocal_fold_tension, larynx_position, resonance, attack, vibrato]
- **Network:** 2-layer MLP (6 → 128 → Style Token dim, e.g., 256)
- **Activation:** ReLU (hidden), no activation (output)
- **Output:** Style Token vector (same dimension as VITS's native Style Token)
- **Parameters:** ~1,000-10,000 (depending on Style Token dim) — negligible compared to VITS

**Why External (Not Internal)?**
Three possible approaches to inject control signals into VITS:

| Approach | Method | Feasibility | Risk |
|---------|--------|------------|------|
| A. Modify VITS Encoder | Concatenate control signals to text encoder input | Medium | Requires retraining encoder, breaks "frozen engine" promise |
| B. Extend Speaker Embedding | Concatenate control signals to speaker embedding | Low | Speaker space may be polluted, timbre/style coupled |
| C. Modify Flow/Decoder Conditioning | Add conditional BN in Flow or Decoder | High | Requires modifying VITS internals, engineering heavy |
| D. Control Adapter (V1.9) | External MLP maps 6D → Style Token, zero VITS modification | High | None — completely external, plug-and-play |

**V1.9 adopts Approach D (Control Adapter)** as the default and recommended approach.

**Cold Start Strategy:**
- Initialize Control Adapter weights using heuristic rules derived from acoustic analysis
- For example: high airflow → higher values in Style Token dimensions correlated with energy
- This provides a meaningful starting point, preventing early training collapse

**Training:**
- Frozen VITS engine + frozen aesthetic proxies
- Only Control Adapter MLP weights are updated via gradient descent
- Loss: Curriculum learning (see Section 2.5)

**Why Shared Across Singers?**
Physical laws of singing are universal — the relationship between "increased airflow" and "brighter timbre" is the same for all singers. The Control Adapter learns this universal mapping. Each singer's uniqueness is captured by:
1. Their KNN experience library (how they typically realize each parameter combination)
2. Their Speaker Embedding (timbre identity)
3. Optional Per-Singer Vocoder LoRA (timbre refinement)

**Verification Step (Before M1):**
Before starting M1 training, run a correlation test:
- Fix VITS, randomly sample 100 groups of 6D control parameters
- Pass through Control Adapter (initialized from heuristics) to generate Style Tokens
- Feed into VITS and analyze output audio
- Check if energy/spectral_tilt of output correlates with input control parameters
- If correlation < 0.3, the Style Token space may not adequately carry the control semantics → fall back to Side-Tuning Adapter (see Risk R10)

### 2.3a Per-Singer Vocoder LoRA — Optional (V1.9 — NEW)

**Purpose:** Provide per-singer timbre refinement through low-rank adaptation, restricted to Decoder/Vocoder layers only. Flow layers are NEVER modified.

**Architecture:**
- **LoRA rank:** r = 4-8 (low rank to prevent overfitting)
- **Applied to:** Decoder linear layers and/or HiFi-GAN Vocoder layers
- **NOT applied to:** Normalizing Flow coupling layers (mathematical safety)
- **Initialization:** BA = 0 (zero initialization, so LoRA starts as identity)
- **Parameters per singer:** ~1-2% of total model

**Mathematical Safety Analysis:**
Normalizing Flow requires strict invertibility: the forward transform f and inverse transform f⁻¹ must be exact inverses. LoRA updates W = W₀ + BA, which modifies coupling layer weights. If LoRA is applied to Flow coupling layers:
- Scale transformation parameters may change sign → Jacobian determinant sign change → invertibility broken
- Numerical instability may arise from deep propagation of small perturbations → latent space "holes"
- Unlike Transformer or Diffusion U-Net (where LoRA is safe due to "soft" parameter constraints), Flow has "hard" mathematical constraints

Therefore, LoRA is restricted to Decoder/Vocoder layers where no invertibility constraint exists.

**When to Use:**
- If Speaker Embedding alone is insufficient to capture singer-specific timbre nuances
- Typically needed when the target singer has distinctive vocal characteristics not covered by the multi-singer pre-training
- Can be skipped for singers whose timbre is well-captured by the base model

**Switching Singers:**
- Load new KNN library (~MB)
- Load new Speaker Embedding (~KB)
- Optionally load new Vocoder LoRA (~MB)
- Total time: <100ms, no GPU training required

### 2.4 Aesthetic Proxy Layer (Updated for V1.9)

**Purpose:** Provide professional consensus aesthetic guidance via frozen pre-trained models. All models are frozen — only their scores/features are used as loss signals.

**Components (V1.9 — Updated):**

| Proxy Model | What It Knows | What It Ensures | Role in V1.9 Loss |
|------------|--------------|----------------|-------------------|
| Wav2Vec Perceptual Features | What "natural speech/singing" sounds like (from massive corpora) | Timbre and texture are coherent and human-like | PRIMARY: Perceptual_L1 (dense gradient field) |
| Wav2Vec Emotion Classifier | What "sad", "happy", "angry", "calm" sound like | Emotional expression matches song's intent | PRIMARY: Emotion_KL (classification gradient) |
| MOSNet / SuperMOS | What sounds "good quality" (from thousands of human ratings) | Output is perceptually pleasant, not noisy or distorted | SECONDARY (optional): MOS_Neg |

**Why Wav2Vec Features Over MOSNet (V1.9 Upgrade):**
- MOSNet outputs a scalar (1-5 score). Gradient of scalar w.r.t. audio is extremely sparse — small audio changes may not change the score at all
- Wav2Vec intermediate layer features are high-dimensional continuous vectors (e.g., 768-dim per frame). Gradients are dense — every time step, every feature dimension provides a gradient signal
- Feature matching is equivalent to KL divergence minimization in perceptual space, which is more stable than scalar regression
- MOSNet is kept as optional secondary loss for absolute quality guidance

**Computational Cost:**
- Wav2Vec (15 layers): ~30% inference time increase
- Wav2Vec Emotion Classifier: ~10% increase
- MOSNet (optional): ~20% increase
- Total: ~40-60% increase (acceptable for V1 training; V2+ can distill into single model)

### 2.5 Differentiable Loss (V1.9 — Enhanced with Wav2Vec Feature Matching + Curriculum Learning)

**V1.9 Loss Function:**

Total Loss = Objective_Loss + Aesthetic_Proxy_Loss

Objective_Loss = λ₁ · F0_RMSE + λ₂ · Spectral_L1 + λ₃ · Energy_Smoothness

Aesthetic_Proxy_Loss = λ₄ · Perceptual_L1 + λ₅ · Emotion_KL + λ₆ · MOS_Neg (optional)

**Perceptual_L1 (V1.9 — Primary Aesthetic Term):**
Perceptual_L1 = Σₗ ||Wav2Vec_layer(real_audio) - Wav2Vec_layer(generated_audio)||₁
- Summed over layers l = 5, 10, 15 (mid-level perceptual features)
- Dense gradient field: every frame, every feature dimension provides gradient
- Equivalent to matching the "perceptual fingerprint" of the generated audio to the target

**Emotion_KL:**
Emotion_KL = KL(P_target_emotion || P_generated_emotion)
- P_target_emotion: target emotion distribution (annotated or inferred from reference)
- P_generated_emotion: emotion classifier output on generated audio
- KL divergence encourages the generated audio to match the target emotional expression

**MOS_Neg (Optional, Secondary):**
MOS_Neg = -MOSNet(generated_audio)
- Negative MOS score (maximize MOS)
- Kept as optional secondary term for absolute quality guidance
- Weight λ₆ typically smaller than λ₄, λ₅ due to gradient sparsity

**Curriculum Learning Schedule (V1.9 — NEW):**

| Phase | Steps | Objective Weights | Aesthetic Weights | Goal |
|-------|-------|------------------|-------------------|------|
| Phase 1: Foundation | 0-50 | λ₁=1.0, λ₂=1.0, λ₃=0.1 | λ₄=0, λ₅=0, λ₆=0 | Learn "sing correctly" (pitch, rhythm, energy) |
| Phase 2: Aesthetic Refinement | 50-200 | λ₁=1.0, λ₂=1.0, λ₃=0.1 | λ₄=0.1→0.3, λ₅=0.01→0.1, λ₆=0 | Learn "sing beautifully" (perceptual + emotion) |
| Phase 3: Fine-Tuning | 200+ | GradNorm adaptive | GradNorm adaptive | Fine-tune balance automatically |

**Why Curriculum Learning?**
- In Phase 1, the controller is learning basic pitch and rhythm. Aesthetic gradients would be too weak relative to objective gradients, causing the aesthetic terms to be drowned out
- In Phase 2, once basic singing is stable, aesthetic terms are gradually introduced to refine quality
- In Phase 3, GradNorm automatically balances all terms based on their gradient magnitudes

**GradNorm (V1.9 — Phase 3):**
GradNorm dynamically adjusts λᵢ based on the gradient magnitude of each loss term:
- If a loss term's gradient is too small (being dominated), GradNorm increases its weight
- If a loss term's gradient is too large (dominating), GradNorm decreases its weight
- This eliminates manual weight tuning in Phase 3

### 2.6 VITS Engine (Updated)

VITS (Voice Inference with Text-to-Speech) is a neural vocoder that generates high-quality speech/singing audio from mel-spectrograms. It consists of:
- **Encoder:** Converts phoneme sequences, F0, duration, and speaker embedding into latent representations
- **VAE (Variational Autoencoder):** Models the distribution of latent representations
- **Normalizing Flow:** Transforms simple distributions into complex mel-spectrogram distributions via invertible transformations
- **Vocoder:** Converts mel-spectrogram to waveform (e.g., HiFi-GAN)

**Why VITS over DiffSinger?**
- VITS is end-to-end differentiable by architecture — VAE + Normalizing Flow has no iterative sampling steps
- Gradients flow freely through the entire model during backpropagation
- No memory explosion from storing T intermediate states
- No vanishing/exploding gradients from T-step chain rule
- Fast inference (single forward pass, no iterative denoising)
- High audio quality comparable to diffusion models

**Fine-Tuning Strategy:**
- Use a pre-trained multi-singer VITS checkpoint
- Fine-tune only the last 1-2 layers on target singer data (not from scratch)
- This is NOT per-singer full training — it's a light adaptation
- The Control Adapter handles style control, so VITS only needs to learn "sound like this singer"

**V1.9 Update — Flow Layer Protection:**
- Flow coupling layers are NEVER modified during training
- Only Decoder and Vocoder layers may receive LoRA adaptation (Per-Singer Vocoder LoRA)
- This guarantees invertibility of the normalizing flow is preserved
- Mathematical guarantee: zero-rank LoRA (BA=0) at initialization means Flow starts as identity; no update to Flow weights means invertibility is mathematically guaranteed

### 2.7 Speaker Embedding Injection (Updated)

**Mechanism: Speaker Embedding Injection**
1. **Extraction:** The reference audio V is passed through a frozen speaker recognition model (e.g., ECAPA-TDNN) to extract a fixed-dimension speaker embedding vector (e.g., 512-dim).
2. **Injection:** The speaker embedding is concatenated with the control signals and fed into the VITS text encoder. VITS was pre-trained with speaker conditioning, so it already knows how to use this vector to condition its output on a specific timbre.
3. **Conditioning:** During training, the VITS model learns "the same acoustic parameters + different speaker embeddings → different timbres". During inference, the target singer's speaker embedding tells VITS "use this person's voice".

**V1.9 Update — Control Adapter Integration:**
The Control Adapter's output (Style Token) is used to replace or supplement VITS's native Style Token:
- **Option A (Replacement):** Control Adapter output replaces the native Style Token entirely
- **Option B (Concatenation):** Control Adapter output is concatenated with the native Style Token
- **Option C (Addition):** Control Adapter output is added to the native Style Token (after projection to same dimension)
- **Recommended:** Option A for V1 (cleaner, less interference); Option B/C for V2+ experimentation

---

## Chapter Three: Training Pipeline

### 3.1 Training Pipeline Diagram (V1.9)

```
┌─────────────────────────────────────────────────────────────────────┐
│                      PHASE 1: PRE-TRAINING                          │
│                                                                      │
│  Target Singer's Recordings (10-30 songs)                            │
│        |                                                               │
│        v                                                               │
│  MFA Alignment -> Acoustic Analysis -> KNN Experience Library          │
│  (phoneme + pitch + duration + 6 physical components)                 │
└─────────────────────────────────────────────────────────────────────┘
                               |
                               v
┌─────────────────────────────────────────────────────────────────────┐
│                     PHASE 2: CONTROLLER TRAINING                     │
│                                                                      │
│  New Song S+K+V+M -> KNN Lookup -> Control Adapter (MLP)             │
│        |                                                               │
│        v                                                               │
│  Style Token -> VITS (frozen/minimally fine-tuned) -> Audio           │
│        |                                                               │
│        v                                                               │
│  Aesthetic Proxy Layer (frozen):                                      │
│  -> Wav2Vec Feature Extractor: extracts multi-layer perceptual features│
│  -> Wav2Vec Emotion Classifier: predicts emotion distribution          │
│  -> MOSNet (optional): predicts MOS score                            │
│        |                                                               │
│        v                                                               │
│  Loss Calculation (Curriculum Learning):                               │
│  -> Phase 1 (0-50 steps): Objective Loss only                         │
│  -> Phase 2 (50-200 steps): + Wav2Vec Perceptual_L1 + Emotion_KL      │
│  -> Phase 3 (200+ steps): GradNorm adaptive weighting                 │
│        |                                                               │
│        v                                                               │
│  Backpropagation through frozen VITS -> Update Control Adapter only    │
│        |                                                               │
│        v                                                               │
│  Iterate until converged -> Final Audio Output                        │
└─────────────────────────────────────────────────────────────────────┘
                               |
                               v
┌─────────────────────────────────────────────────────────────────────┐
│                      PHASE 3: INFERENCE                              │
│                                                                      │
│  Input S+K+V+M -> KNN -> Control Adapter -> VITS -> Audio           │
│  (No optimization, single forward pass)                              │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 Aesthetic Proxy Training Details (Updated)

**Why Pre-trained Proxies Instead of Training from Scratch?**
- Training a reward model requires thousands of human preference annotations — prohibitively expensive
- Pre-trained models (MOSNet, Wav2Vec) have already absorbed human aesthetic judgment from massive data
- By freezing these models and using their outputs as loss signals, we "borrow" their aesthetic understanding without any training cost
- All three models are frozen. They provide gradient signals but have no trainable parameters. This means:
  - No additional training data needed for the proxies
  - Gradients flow back only to the Control Adapter MLP
  - The proxies act as "expert consultants" — they don't write the music, they just score it

**V1.9 Update — Wav2Vec Feature Matching:**
- Wav2Vec 2.0 (or HuBERT) intermediate layer features are extracted from both real and generated audio
- Features are extracted from layers 5, 10, 15 (mid-level representations that encode timbre and prosody)
- L1 distance between real and generated features is minimized
- This provides dense, meaningful gradients that guide the Control Adapter to produce perceptually similar audio

### 3.3 Curriculum Learning Training Schedule (V1.9 — NEW)

**Phase 1: Foundation (Steps 0-50)**
- **Goal:** Learn basic singing — pitch accuracy, rhythm, energy
- **Loss:** Objective_Loss only (F0_RMSE + Spectral_L1 + Energy_Smoothness)
- **Aesthetic weights:** all zero
- **Learning rate:** 1e-4
- **Expected outcome:** Controller produces intelligible, in-tune singing

**Phase 2: Aesthetic Refinement (Steps 50-200)**
- **Goal:** Learn to sing beautifully — perceptual quality + emotional expression
- **Loss:** Objective_Loss + Aesthetic_Proxy_Loss (with linearly increasing aesthetic weights)
- **Aesthetic weights schedule:**
  - λ₄ (Perceptual_L1): 0 → 0.3 (linear increase)
  - λ₅ (Emotion_KL): 0 → 0.1 (linear increase)
  - λ₆ (MOS_Neg): 0 (disabled in Phase 2)
- **Learning rate:** 5e-5 (reduced for stability)
- **Expected outcome:** Singing sounds natural, emotionally appropriate

**Phase 3: Fine-Tuning (Steps 200+)**
- **Goal:** Fine-tune the balance between all terms
- **Loss:** All terms with GradNorm adaptive weighting
- **Learning rate:** 1e-5 (fine-tuning)
- **Expected outcome:** Optimized balance of accuracy + aesthetics

**Verification at Each Phase:**
- Phase 1 exit: MOS >= 2.5, F0 RMSE <= 80 Hz
- Phase 2 exit: MOS >= 3.0, perceptual L1 reduction >= 10% vs Phase 1 final
- Phase 3 exit: MOS >= 3.0, all criteria met (see Section 3.6)

### 3.4 What the First Version DOES Do (V1.9)

1. KNN controller: Pre-trained from target singer recordings, outputs initial 6D component parameters
2. Control Adapter: External MLP that translates KNN's 6D output to VITS Style Token space; trained via curriculum learning with gradient descent
3. VITS engine: Fine-tuned differentiable singing model (VAE+Flow), generates audio from parameters
4. Aesthetic proxy layer: Frozen Wav2Vec perceptual features + emotion classifier provide professional consensus guidance via curriculum learning
5. Optional Per-Singer Vocoder LoRA: Fine-tunes timbre details in Decoder/Vocoder layers only (Flow untouched)
6. Speaker Embedding: Provides timbre identity from reference audio
7. Curriculum learning: 3-phase training schedule (objective-only → aesthetic → adaptive)
8. GradNorm: Adaptive loss weight balancing in Phase 3

### 3.5 Why Gradient Descent (not PPO)?

The entire chain (KNN → Control Adapter → VITS → Wav2Vec proxies) is end-to-end differentiable. The Control Adapter MLP is the only trainable component (VITS is frozen or minimally fine-tuned, aesthetic proxies are frozen). Therefore:
- Gradient descent can directly backpropagate through the frozen VITS engine and frozen aesthetic proxies to update the Control Adapter parameters, which is 1000x more sample-efficient than PPO
- PPO requires random exploration + complete audio generation per step, which is wasteful when the chain is differentiable
- PPO is retained as a future upgrade path (only if gradient descent gets stuck in local optima AND zero-order optimization also fails)

**V1.9 Update — Control Adapter as the Only Trainable Component:**
The Control Adapter MLP is the only fully trainable component. VITS may have last 1-2 layers fine-tuned (per-singer adaptation), but the Control Adapter is the universal "brain" that works for all singers.

### 3.6 Success Criteria (V1.9)

| # | Criterion | Metric | Target |
|---|-----------|--------|--------|
| 1 | KNN + Control Adapter produces intelligible singing | MOS (MOSNet) | >= 3.0 |
| 2 | Pitch accuracy | F0 RMSE | <= 50 Hz |
| 3 | Timbre similarity to target singer | Speaker similarity score | >= 0.7 (normalized) |
| 4 | Emotional appropriateness | Emotion classifier agreement with target | >= 70% top-1 accuracy |
| 5 | Gradient descent improves loss | Loss reduction over 100 steps | >= 20% reduction |
| 6 | Wav2Vec perceptual loss decreases | Perceptual feature L1 distance reduction | >= 15% reduction |
| 7 | No obvious artifacts | Human evaluation (5-rater panel) | <= 1 artifact per 30 seconds |
| 8 | Timbre identifiable | Speaker identification from generated audio | >= 60% top-1 accuracy |
| 9 | Style distinguishable | Style classifier agreement with target | >= 65% top-1 accuracy |
| 10 | Control Adapter correlation | Control params vs. acoustic features correlation | >= 0.5 (verified in M1 pre-step) |

### 3.7 V2 Upgrade Paths (Restructured for V1.9)

**V2 Path A: Controller Migration (Highest Feasibility)**
- Keep VITS engine as-is (or upgrade to a better pre-trained checkpoint)
- Directly transfer the trained Control Adapter to the new engine
- The Control Adapter learns the universal mapping from 6D physical parameters to Style Token space — this mapping is engine-agnostic as long as the new engine has a compatible Style Token interface
- No retraining needed — the Control Adapter is plug-and-play

**V2 Path B: Data Distillation (Medium Feasibility)**
- Use DiffSinger (or any high-quality singing model) to generate large-scale (phoneme+pitch+control → mel) data pairs
- Train a new VITS engine (or upgrade existing) on this distilled data
- The Control Adapter can be fine-tuned on the new engine with minimal data (few-shot adaptation)
- This avoids the ill-posed "DiffSinger→VITS distillation" problem by using data-level distillation rather than model-level distillation

**Why NOT Direct DiffSinger→VITS Distillation?**
DiffSinger (diffusion model) and VITS (normalizing flow) have fundamentally different probability frameworks:
- DiffSinger models p(x|c) through iterative denoising — the probability is defined through a diffusion process
- VITS models p(x|c) through normalizing flow — the probability is defined through an invertible transformation
- Direct distillation (matching output distributions) is mathematically ill-posed because the two models define probability over different latent spaces
- Data-level distillation (using DiffSinger as a data generator) avoids this problem entirely

**V2 Path C: End-to-End Fine-Tuning (Lower Priority)**
- If Controller Migration doesn't achieve desired quality, jointly fine-tune Control Adapter + VITS engine
- This requires more data but may achieve better results
- The Control Adapter's universal mapping provides a good initialization for this fine-tuning

### 3.8 Why Two-Tier Aesthetic Alignment Works

**The Core Insight:** We don't need to train a reward model from scratch. We can "borrow" aesthetic judgment from pre-trained models that already absorbed human taste from massive data.

**First Tier (V1) — Professional Consensus:**
- MOS predictor knows "what sounds good" (absorbed from thousands of human ratings)
- Emotion classifier knows "what sounds sad/happy/energetic" (absorbed from labeled datasets)
- Wav2Vec features know "what sounds natural" (absorbed from massive speech/singing corpora)
- These are the "maximum common divisor" of human aesthetic judgment
- They provide a meaningful optimization direction without any human annotation

**Second Tier (V2+) — Personal Taste:**
- Human feedback Reward Model learns what a specific producer/artiste finds "good"
- Captures idiosyncratic preferences that no general model can predict
- Requires human preference annotations (A/B choices)
- Available only after sufficient data is collected in V1

**Why Two Tiers Are Necessary:**

| Dimension | Tier 1 (Proxies) | Tier 2 (Human Feedback) |
|-----------|-----------------|------------------------|
| Scope | Professional consensus (what sounds "good" generally) | Personal taste (what sounds "good" to THIS person) |
| Data Source | Pre-trained on public datasets (no annotation needed) | Requires human preference annotations |
| Availability | Available in V1 (zero annotation cost) | Available in V2+ (requires data collection) |
| Differentiability | Yes (frozen, differentiable) | Yes (if trained as a neural network) |
| Limitation | Cannot capture idiosyncratic preferences | Requires expensive human annotation |
| Role | Safety net (prevents terrible output) | Artistic ceiling (enables unique output) |

**The Musician Analogy:**

| Stage | Real-World Equivalent | Architecture Equivalent |
|-------|----------------------|------------------------|
| V1 Foundation | Music school (learn basics) | Phase 1: Objective loss only — pitch, rhythm, energy |
| V1 Refinement | Conservatory (learn artistry) | Phase 2: Aesthetic loss introduced — Wav2Vec features + emotion |
| V2 Mastery | Masterclass with a specific teacher | Tier 2: Human feedback Reward Model — personal taste |
| V2+ Collaboration | Duet with another artist | Mix-and-match: Control Adapter(A) + Voice(B) |

**The Data Flywheel:**
Every V1 inference generates training data for V2:
(Controller parameters, MOS score, Emotion distribution, Perceptual features)
These pairs accumulate over time. In V2, they become training data for the Expression Reward Model.

---

## Chapter Four: System Design

### 4.1 System Architecture

The system consists of four main services:
- **Pre-Processing Service:** Audio upload, score parsing, speaker embedding generation, job dispatch
- **Inference Service:** KNN lookup, Control Adapter forward pass, VITS forward pass, GPU batch management
- **Post-Processing Service:** Audio mastering, format conversion, metadata tagging, quality check
- **Management Service:** User management, singer library management, model versioning, monitoring

### 4.2 API Design

**Primary Endpoint:** POST /api/v1/generate
- Input: { song_id, singer_id, reference_audio, style_params (optional), control_strength (optional) }
- Output: { audio_url, processing_time, quality_score }

**Management Endpoints:**
- GET /api/v1/singers — list available singers
- POST /api/v1/singers — register new singer (upload recordings)
- GET /api/v1/models — list available model versions
- POST /api/v1/feedback — submit A/B preference data (for V2)

### 4.3 Infrastructure Requirements

| Component | Specification | Quantity | Notes |
|-----------|--------------|----------|-------|
| GPU Node | NVIDIA A10G (24GB VRAM) | 2-8 | Scales with concurrent inference jobs |
| CPU Node | 8 vCPU, 32GB RAM | 4-16 | Pre/post-processing + API gateway |
| Object Storage | S3/GCS Standard | - | Audio artifacts, generated outputs |
| PostgreSQL | 4 vCPU, 16GB RAM, 500GB SSD | 1 primary + 1 replica | Job tracking, user data |
| Redis | 4GB RAM | 3-node cluster | Caching, job queue, rate limiting |
| Vector DB | Managed (Pinecone/Weaviate) | - | KNN experience library (10K-100K vectors per singer) |
| CDN | CloudFront/Cloudflare | - | Static assets, generated audio delivery |

### 4.4 Reliability & Fault Tolerance

**Retry Policy:**
- Inference failures: Retry up to 3 times with exponential backoff (1s, 5s, 30s)
- GPU OOM: Retry with reduced batch size
- Model loading failures: Auto-reload from backup checkpoint

**Health Checks:**
- Liveness probe: Check if GPU is accessible and model is loaded
- Readiness probe: Synthetic forward pass to verify end-to-end functionality
- Health check interval: Every 30 seconds

**Monitoring:**
- GPU utilization, memory usage, inference latency (p50/p95/p99)
- Queue depth, error rate, throughput
- Audio quality metrics (MOS, F0 RMSE) on sampled outputs

### 4.5 Security & Compliance

**Data Protection:**
- All audio files encrypted at rest (AES-256) and in transit (TLS 1.3)
- Speaker embeddings are non-reversible; raw voice reference audio is deleted after embedding extraction unless user opts for retention
- API keys rotated every 90 days; scoped to minimum required permissions

**Access Control:**
- RBAC: Admin, Producer, Listener roles with granular permissions
- Audit logging: All API calls, job executions, and model access logged with timestamps and user IDs
- Rate limiting: Per-user and per-API-key throttling to prevent abuse

**Compliance:**
- GDPR: Right to erasure support (delete singer data on request)
- CCPA: Consumer privacy rights support
- Copyright: Built-in watermarking for generated audio to prevent misuse

### 4.6 Deployment Strategy

**Blue-Green Deployment:**
- Maintain two identical production environments (blue and green)
- Route traffic to one environment while deploying to the other
- Switch traffic once new version is validated
- Zero-downtime deployments

**Model Versioning:**
- Each model version tagged with semantic version (v1.0.0)
- Singer models versioned independently from engine models
- Rollback supported via version switching

### 4.7 Cost Estimation

| Component | Monthly Cost (Estimate) | Notes |
|-----------|------------------------|-------|
| GPU Nodes (2x A10G) | $1,500-3,000 | Depends on utilization |
| CPU Nodes (4x) | $400-800 | Pre/post-processing |
| Storage | $100-500 | Audio files, model checkpoints |
| Database | $200-400 | PostgreSQL + Redis |
| Vector DB | $300-600 | Managed service |
| CDN | $200-1,000 | Depends on bandwidth |
| **Total** | **$2,700-6,300** | For small-scale production |

### 4.8 V1.9 Production Readiness Checklist

| # | Requirement | Status | Owner |
|---|-------------|--------|-------|
| 1 | All 4 services deployed and health-checked | ☐ | DevOps |
| 2 | GPU nodes provisioned with correct drivers/CUDA | ☐ | DevOps |
| 3 | VITS + Control Adapter + proxy models loaded and validated | ☐ | ML Eng |
| 4 | KNN experience library populated for target singers | ☐ | ML Eng |
| 5 | Control Adapter verification protocol passed (correlation >= 0.5) | ☐ | ML Eng |
| 6 | Load testing completed (100 concurrent jobs) | ☐ | QA |
| 7 | Security audit passed (penetration test + code review) | ☐ | Security |
| 8 | Monitoring dashboards and alerts configured | ☐ | SRE |
| 9 | Disaster recovery runbook documented and tested | ☐ | SRE |
| 10 | API documentation published (OpenAPI 3.0) | ☐ | Backend |
| 11 | End-to-end smoke test passed (generate + deliver) | ☐ | QA |

---

## Chapter Five: Two-Tier Aesthetic Alignment — The Core Philosophy

This chapter contains the most important philosophical contribution of V1.8/V1.9. It answers the question: "Good at what?"

### The Problem V1.7 Left Behind

V1.7 solved the differentiability problem by switching to VITS. But in doing so, it reduced "singing well" to "singing accurately":

V1.7 Loss = λ₁·F0_RMSE + λ₂·Spectral_L1 + λ₃·Energy_Smoothness

The three terms measure "how close to the target" — pitch accuracy, spectral similarity, energy smoothness. But they cannot measure "how good it sounds" — the emotional expressiveness, the artistry, the "human touch" that makes a listener feel something.

A singer can hit every note perfectly, match every spectral detail, and still sound like a metronome with a voice. The V1.7 architecture has no mechanism to optimize for "goodness" — only "accuracy."

### V1.9 Solution: Wav2Vec Feature Matching + Curriculum Learning

V1.9 addresses the aesthetic dimension through two key innovations:

**Innovation 1: Wav2Vec Perceptual Feature Matching**
Instead of optimizing a scalar MOS score (sparse gradients), V1.9 matches high-dimensional perceptual features:
- Wav2Vec intermediate layers (5, 10, 15) extract frame-level 768-dim features
- L1 distance between real and generated features provides dense gradients
- Every time step, every feature dimension guides the controller toward better quality
- This is equivalent to matching the "perceptual fingerprint" of the generated audio to the target

**Innovation 2: Curriculum Learning**
Aesthetic gradients are too weak in early training when the controller is still learning basics:
- Phase 1 (0-50 steps): Objective loss only — learn to sing correctly
- Phase 2 (50-200 steps): Gradually introduce aesthetic loss — learn to sing beautifully
- Phase 3 (200+ steps): GradNorm automatically balances all terms

This ensures the aesthetic optimization doesn't drown in the objective gradients during the critical early learning phase.

### Two-Tier Aesthetic Alignment (V1.9)

| Tier | Component | Role | When | What It Represents |
|------|-----------|------|------|-------------------|
| First Tier | Pre-trained Aesthetic Proxies (Wav2Vec perceptual features, emotion classifier) | "Professional consensus baseline" — ensures the output is perceptually reasonable, emotionally appropriate, and timbrally coherent | V1 (current) | The "academy-trained basics" — what professional musicians agree sounds "good" |
| Second Tier | Human Feedback Reward Model (Expression Reward Model) | "Personal taste ceiling" — fine-tunes the output to match a specific producer's/artiste's unique aesthetic preferences | V2+ | The "personal artistic style" — what makes a specific singer's voice unique and irreplaceable |

**Why Two Tiers Are Necessary:**

| Dimension | Tier 1 (Proxies) | Tier 2 (Human Feedback) |
|-----------|-----------------|------------------------|
| Scope | Professional consensus (what sounds "good" generally) | Personal taste (what sounds "good" to THIS person) |
| Data Source | Pre-trained on public datasets (no annotation needed) | Requires human preference annotations |
| Availability | Available in V1 (zero annotation cost) | Available in V2+ (requires data collection) |
| Differentiability | Yes (frozen, differentiable) | Yes (if trained as a neural network) |
| Limitation | Cannot capture idiosyncratic preferences | Requires expensive human annotation |
| Role | Safety net (prevents terrible output) | Artistic ceiling (enables unique output) |

### The Musician Analogy

| Stage | Real-World Equivalent | Architecture Equivalent |
|-------|----------------------|------------------------|
| V1 Foundation | Music school (learn basics) | Phase 1: Objective loss only — pitch, rhythm, energy |
| V1 Refinement | Conservatory (learn artistry) | Phase 2: Aesthetic loss introduced — Wav2Vec features + emotion |
| V2 Mastery | Masterclass with a specific teacher | Tier 2: Human feedback Reward Model — personal taste |
| V2+ Collaboration | Duet with another artist | Mix-and-match: Control Adapter(A) + Voice(B) |

### The Data Flywheel

Every V1 inference generates training data for V2:

```
(Controller parameters, MOS score, Emotion distribution, Perceptual features)
```

These pairs accumulate over time. In V2, they become training data for the Expression Reward Model:

```
V1 data collection:
  For each generated audio:
    - Record controller parameters
    - Record proxy scores (MOS, emotion, perceptual)
    - Ask human: "Which do you prefer? A or B?"

V2 Reward Model training:
  Input: (controller parameters, style context)
  Output: predicted human preference score
  Loss: binary cross-entropy (human A/B choice)
```

### Business Value of Two-Tier Alignment

1. **V1: Deliver "professionally competent" singing** — better than 80% of mechanical synthesis today
2. **V2: Deliver "personally distinctive" singing** — indistinguishable from the target artiste's unique expression
3. **Data flywheel:** Every V1 inference collects controller-parameter → proxy-score pairs, accumulating training data for the V2 Reward Model
4. **Customization:** Enterprise clients can provide their own "aesthetic preferences" (e.g., a record label's signature sound) as a second-tier fine-tuning target

### Use Cases Enabled by Two-Tier Alignment

- **Education:** Teacher's style (Control Adapter) + Student's timbre (Speaker Embedding) = personalized singing lessons
- **A/B Testing:** Same song, same singer, different emotional interpretations (controlled via KNN parameters)
- **Collaboration:** Singer A's style (Control Adapter A) + Singer B's timbre (Speaker Embedding B) = "What if A sang in B's voice?"
- **Therapy:** Music therapy applications using emotionally appropriate singing generated for specific therapeutic contexts

---

## Chapter Zero-B: Core Highlight — Timbre/Style Decoupling Mechanism

### The Core Problem

In most existing singing synthesis systems, timbre (who is singing) and style (how they sing) are tightly coupled:
- RVC/So-VITS-SVC: Timbre transfer is tied to the source audio — you cannot independently control style
- DiffSinger: Style control is limited to variance model parameters, which are singer-specific black boxes
- StyleSinger: Partial decoupling via style tokens, but style is still entangled with timbre

### Our Decoupling Architecture

| Layer | Controller | Responsibility |
|-------|-----------|---------------|
| Singing Style / Expression / Manner | KNN + Control Adapter (Brain) | Determines "how to sing" — KNN provides initial parameters, Control Adapter translates to VITS Style Token space |
| Timbre (Voice Color) | Speaker Embedding + Optional Vocoder LoRA (Timbre Source) | Provides the "voice material" — speaker embedding for identity, optional LoRA for timbre refinement |
| Physical Acoustic Rendering | VITS Engine (Vocal Tract) | Responsible for "producing sound" — frozen or minimally fine-tuned |

### The "Top Producer + Custom Instrument" Analogy

- **KNN (Pronunciation Rule Model)** = The "top producer" who knows exactly how to sing — determines "how to sing"
- **Control Adapter** = The "translator" who converts the producer's instructions into the instrument's language
- **Speaker Embedding + Vocoder LoRA** = The "custom instrument" (timbre source) — provides the unique voice material
- **VITS Engine** = The "physics simulator" — renders sound based on parameters and timbre

This means:
- **Switching singers** = Replace KNN library + Speaker Embedding (+ optional LoRA), Control Adapter unchanged
- **Cross-singer creation** = KNN(A) + Speaker Embedding(B) = "A singing in B's voice"
- **Style transfer** = Change KNN parameters, keep everything else the same
- **Timbre transfer** = Change Speaker Embedding, keep KNN + Control Adapter the same

### Free Mix-and-Match Capability

| Combination | Result | Use Case |
|------------|--------|---------|
| KNN(A) + Speaker(B) | B sings in A's style | Style transfer |
| KNN(A) + Speaker(A) | A sings naturally | Natural singing |
| KNN(A) + Speaker(C) + LoRA(C) | C sings in A's style with refined timbre | High-quality style transfer |
| KNN(B) + Speaker(A) + LoRA(A) | A sings in B's style with refined timbre | Cross-style creation |

### Commercial Value of Decoupling

1. **Infinite Combinations:** N singers × M styles = N×M products from N+M inputs
2. **A/B Testing:** Same singer, different styles → measure which style performs better
3. **Collaboration Scenarios:** "What if Singer A covered Singer B's song?" — generate it instantly
4. **Education:** Teacher's style + Student's timbre = personalized singing lessons

### Cross-Architecture Comparison

| Capability | RVC / So-VITS-SVC | DiffSinger | StyleSinger | This Architecture (V1.9) |
|-----------|-------------------|-----------|-------------|-------------------------|
| Per-singer timbre transfer | Yes | Yes (per-singer training) | Yes (reference audio) | Yes (Reference Audio V) |
| Style control | No (locked to source) | Limited (variance model params) | Yes (style tokens) | Full (KNN six components + Control Adapter) |
| Timbre x Style decoupled | No | No | Partial | Yes — Fully Decoupled |
| Cross-singer creation | No | No | No | Yes — KNN(A) + Speaker(B) |
| White-box control | No | No | No | Yes — Six physical components |
| Zero-cost singer switch | No | No | No | Yes — Replace KNN + Speaker only |
| Education use case | No | No | No | Yes — Teacher style + Student timbre |
| Aesthetic guidance (V1) | None | None | None | Yes — Wav2Vec + Emotion (curriculum learning) |
| Per-singer adaptation cost | Full retraining | Full retraining | Reference audio only | KNN library + optional LoRA (<100ms load) |

### Decoupling Advantages Summary

| Dimension | Coupled (Prior Art) | Decoupled (V1.9) |
|-----------|--------------------|-------------------|
| Timbre control | Tied to source audio | Independent Speaker Embedding |
| Style control | Locked to timbre | Independent KNN + Control Adapter |
| Singer switching | Full retraining | Load new KNN + Speaker (<100ms) |
| Cross-singer | Impossible | KNN(A) + Speaker(B) |
| Education | Not possible | Teacher style + Student timbre |
| Aesthetic optimization | None | Two-Tier (proxies + human feedback) |
| Control interpretability | Black box | Six physical components |

---

## Chapter Zero-C: Control Adapter — The Key Engineering Innovation (V1.9 NEW)

### Why Control Adapter?

The fundamental problem: VITS was designed for TTS, not SVS. Its native control inputs (phonemes, F0, duration, speaker embedding) do not include "airflow", "larynx position", "resonance", etc. — the 6 physical components that our KNN controller outputs.

Three possible approaches:

| Approach | Method | Feasibility | Risk |
|---------|--------|------------|------|
| A. Modify VITS Encoder | Concatenate control signals to text encoder input | Medium | Requires retraining encoder, breaks "frozen engine" promise |
| B. Extend Speaker Embedding | Concatenate control signals to speaker embedding | Low | Speaker space may be polluted, timbre/style coupled |
| C. Modify Flow/Decoder Conditioning | Add conditional BN in Flow or Decoder | High | Requires modifying VITS internals, engineering heavy |
| D. Control Adapter (V1.9) | External MLP maps 6D → Style Token, zero VITS modification | High | None — completely external, plug-and-play |

**V1.9 adopts Approach D (Control Adapter)** as the default and recommended approach.

### Control Adapter Architecture

- **Input:** 6D [airflow, vocal_fold_tension, larynx_position, resonance, attack, vibrato]
- **Network:** 2-layer MLP (6 → 128 → Style Token dim, e.g., 256)
- **Output:** Style Token vector (e.g., 256-dim)
- **Parameters:** ~1,000-10,000 (negligible vs. VITS)

### Per-Singer Adaptation Strategy (V1.9)

| Component | Scope | Training | Switching Cost |
|-----------|-------|---------|---------------|
| KNN Experience Library | Per-singer | Built from recordings | Load ~MB file |
| Speaker Embedding | Per-singer | Extracted from reference audio | Load ~KB file |
| Control Adapter | Shared (all singers) | Trained once on multi-singer data | None (shared) |
| Vocoder LoRA (Optional) | Per-singer | Fine-tuned on target singer data | Load ~MB file |

**"Zero Full-Model Retraining" Redefined:**
- Not "zero training" — KNN library and optional LoRA still need to be built
- But "zero full-model retraining" — VITS backbone never retrained per singer
- Switching cost = load KNN (~MB) + speaker embedding (~KB) + optional LoRA (~MB) = <100ms
- No GPU training required for switching

### Risk R10: Control Adapter Expression Capacity Insufficient

- **Severity:** Medium
- **Likelihood:** Medium
- **Mitigation:** Early correlation verification before M1; if Style Token space cannot carry 6D control semantics, fall back to Side-Tuning Adapter (parallel bottleneck adapter between Flow layers)
- **Verification:** Fix VITS, sample 100 random 6D params → Control Adapter → Style Token → VITS → check if output energy/spectral_tilt correlates with input (target correlation >= 0.5)

### Risk R11: Flow Layer LoRA Breaks Invertibility (V1.9 — NEW)

- **Severity:** Critical
- **Likelihood:** Medium (if LoRA is incorrectly applied to Flow layers)
- **Mitigation:** NEVER apply LoRA to Normalizing Flow coupling layers. Restrict LoRA to Decoder/Vocoder layers only. Mathematical guarantee: zero-rank initialization (BA=0) + no Flow weight updates = invertibility preserved.
- **Monitoring:** Periodically verify flow invertibility by checking ||f(f⁻¹(x)) - x|| < ε during training

---

## Chapter Four: Risk Register (V1.9)

| Risk ID | Risk Description | Severity | Likelihood | Mitigation Strategy | Status |
|---------|-----------------|----------|------------|--------------------|--------|
| R1 | VITS fine-tuning quality insufficient — VITS fine-tuned on limited singer data may not capture full vocal range | High | Medium | Use high-quality pre-trained multi-singer checkpoint; fine-tune on diverse public datasets (OpenSinger, M4Singer) before singer-specific fine-tuning; V2 can distill from diffusion model via data distillation | Active |
| R2 | KNN coverage insufficient — a dozen recordings may not cover the full parameter space | Medium | High | Data augmentation (pitch shifting, tempo variation, formant-preserving time stretching); V2 upgrade to Transformer-based controller for better generalization | Active |
| R3 | Speaker embedding insufficiently discriminative | Medium | Low | Use stronger speaker model (ECAPA-TDNN); V2 use reference encoder | Active |
| R4 | Gradient vanishing to KNN part | Low | Medium | KNN frozen, only Control Adapter trained; Adapter initialized from heuristic rules | Active |
| R5 | Target singer data too little | High | Medium | Pre-train VITS on public datasets; KNN augmented with multi-singer data | Active |
| R6 | Aesthetic proxy mismatch with human aesthetics | Medium | Medium | V1 uses proxy guidance for optimization direction; V2 introduces human feedback for final calibration | Active |
| R7 | VITS fine-tuning breaks pre-trained knowledge | Medium | Medium | Fine-tune only last 1-2 layers; use low learning rate; monitor on validation set | Active |
| R8 | Speaker embedding leakage — timbre info leaks into style control | Low | Low | Monitor speaker similarity across different style conditions; add adversarial disentanglement if needed | Active |
| R9 | Diffusion model backpropagation infeasible | Eliminated | — | VITS is naturally differentiable; no diffusion model in V1 | Eliminated |
| R10 | Control Adapter cannot effectively map 6D params to VITS Style Token space | Medium | Medium | Early correlation verification before M1; if correlation < 0.3, fall back to Side-Tuning Adapter (parallel bottleneck between Flow layers) | Active |
| R11 | Flow layer LoRA breaks invertibility constraint | Critical | Medium | NEVER apply LoRA to Flow coupling layers; restrict to Decoder/Vocoder only; verify invertibility periodically | Active |

**Changes from V1.8:**
- R9 (Diffusion differentiability) — ELIMINATED (same as V1.8)
- R10 (Control Adapter expression capacity) — NEW in V1.9
- R11 (Flow LoRA invertibility) — NEW in V1.9
- R4 likelihood updated: Control Adapter provides better initialization than raw KNN, but risk remains if Style Token space is insufficient

---

## Appendix A: Originality Analysis (V1.9)

| Aspect | Prior Art | This Architecture's Innovation |
|--------|-----------|-------------------------------|
| Acoustic Engine | Per-singer trained (DiffSinger, So-VITS-SVC) | VITS fine-tuned (differentiable) — end-to-end differentiable by architecture, no diffusion sampling, enabling gradient-based optimization of the controller |
| Variance Model | Per-singer trained black box (DiffSinger) | KNN replaces variance model — explicit six physical components, white-box, interpretable, controllable |
| Parameter Mapping | Built into variance model (black box) | Control Adapter (V1.9): External MLP mapping 6D params to Style Token space — zero VITS modification, shared across singers, differentiable |
| Timbre Control | Tied to acoustic model (RVC, DiffSinger) | Reference Audio V independently injected via Speaker Embedding + optional Vocoder LoRA — completely decoupled from style control |
| Style Control | Locked to source or limited | Full control via KNN six components + Control Adapter — white-box, interpretable, controllable |
| Aesthetic Guidance (V1) | None | Wav2Vec perceptual features + emotion classifier with curriculum learning — professional consensus guidance without human annotation |
| Per-Singer Adaptation | Full model retraining | Shared Control Adapter + optional Vocoder LoRA — zero full-model retraining, millisecond switching |

---

## Appendix B: Objective Assessment (V1.9)

| Dimension | Assessment |
|-----------|-----------|
| Technical Feasibility | High: All components use existing, well-documented tools. VITS is naturally differentiable (R9 eliminated). Control Adapter avoids VITS modification (R10 mitigated by verification). Flow LoRA restricted to safe layers (R11 eliminated by design). Key risks: (1) VITS fine-tuning quality (R1), (2) KNN coverage (R2), (3) Control Adapter expression capacity (R10, verified before M1). All have mitigation strategies. |
| Data Feasibility | High: Requires quality recordings from target singer (10-30 segments). KNN coverage (R2) mitigated by data augmentation. VITS pre-trained on public datasets (OpenSinger, M4Singer), reducing dependency on target singer data. Control Adapter trained on multi-singer data, not per-singer. |
| Engineering Complexity | Medium-High: Modular design keeps individual modules simple. Control Adapter is a small MLP (<10K params) — easy to implement. Curriculum learning adds training complexity but is standard practice. Vocoder LoRA restricted to safe layers. Key risk: Control Adapter verification step adds pre-M1 overhead. |
| MVP Clarity | High: 4 milestones, 5-week plan, each with clear acceptance criteria. M0 pre-step verifies Control Adapter feasibility before committing to full training. |

---

## Appendix C: Timbre/Style Decoupling — The Ultimate Competitive Advantage (V1.9)

| Capability | RVC / So-VITS-SVC | DiffSinger | StyleSinger | This Architecture (V1.9) |
|-----------|-------------------|-----------|-------------|-------------------------|
| Per-singer timbre transfer | Yes | Yes (per-singer training) | Yes (reference audio) | Yes (Reference Audio V) |
| Style control | No (locked to source) | Limited (variance model params) | Yes (style tokens) | Full (KNN six components + Control Adapter) |
| Timbre x Style decoupled | No | No | Partial | Yes — Fully Decoupled |
| Cross-singer creation | No | No | No | Yes — KNN(A) + Speaker(B) |
| White-box control | No | No | No | Yes — Six physical components |
| Zero-cost singer switch | No | No | No | Yes — Replace KNN + Speaker only |
| Education use case | No | No | No | Yes — Teacher style + Student timbre |
| Aesthetic guidance (V1) | None | None | None | Yes — Wav2Vec + Emotion (curriculum learning) |
| Per-singer adaptation cost | Full retraining | Full retraining | Reference audio only | KNN library + optional LoRA (<100ms load) |

---

## Appendix D: V1.9 vs. V1.8 vs. V1.7 vs. V1.6 Comparison

| Dimension | V1.6 | V1.7 | V1.8 | V1.9 |
|-----------|------|------|------|------|
| Acoustic Engine | DiffSinger (frozen, diffusion) | VITS (fine-tuned, VAE+Flow) | VITS (fine-tuned, VAE+Flow) | VITS (fine-tuned, VAE+Flow) |
| Differentiability | Assumed (R9 risk) | Guaranteed by architecture | Guaranteed by architecture | Guaranteed by architecture |
| Control Signal Interface | Variance Model params (built-in) | "Parameter Mapper MLP → VITS Control Signals" (vague) | "Parameter Mapper MLP → VITS Control Signals" (vague) | Control Adapter: External MLP → Style Token space (explicit, verified) |
| Per-Singer Adaptation | Full fine-tuning | Fine-tune last 1-2 layers | Fine-tune last 1-2 layers | Shared Control Adapter + Optional Vocoder LoRA (Flow untouched) |
| LoRA Safety | N/A | N/A | Not discussed | Explicitly restricted to Decoder/Vocoder only (R11) |
| Loss Function | F0 + Spectral + Energy | F0 + Spectral + Energy | F0 + Spectral + Energy + MOS + Emotion + Perceptual | F0 + Spectral + Energy + Wav2Vec Perceptual + Emotion (+ optional MOS) |
| Aesthetic Gradients | N/A | N/A | MOSNet scalar (sparse) + Wav2Vec features | Wav2Vec features (dense, primary) + MOSNet (optional, secondary) |
| Training Strategy | Fixed weights | Fixed weights | Fixed weights | Curriculum learning + GradNorm |
| V2 Upgrade Path | N/A | N/A | "Distill DiffSinger into VITS" | Controller Migration + Data Distillation (not direct distillation) |
| "Zero-Cost Switching" | Claimed | Claimed | Claimed | Redefined: "Zero full-model retraining + millisecond adapter loading" |
| Risk Count | 9 (R1-R9) | 5 (R1-R5) | 5 (R1-R5, R9 eliminated) | 11 (R1-R11, R9 eliminated) |
| MVP Milestones | 4 (with P0) | 4 (without P0) | 4 (without P0) | 4 (with M0 pre-verification step) |
| Core Philosophy | "Universal renderer + KNN brain" | "Differentiable engine + KNN brain" | "Differentiable engine + KNN brain + aesthetic compass" | "Differentiable engine + KNN brain + Control Adapter + aesthetic compass + curriculum learning" |

---

## Appendix E: Control Adapter Verification Protocol (V1.9 — NEW)

Before starting M1 training, run the following verification:

### Step 1: Random Sampling
- Fix VITS (all layers frozen)
- Randomly sample 100 groups of 6D control parameters from uniform distribution
- Pass through Control Adapter (initialized from heuristic rules) to generate 100 Style Tokens

### Step 2: Forward Pass
- Feed each Style Token into VITS (with fixed phoneme/F0/duration conditions)
- Generate 100 audio clips

### Step 3: Correlation Analysis
- Extract acoustic features from each audio clip: energy RMS, spectral centroid, spectral rolloff, harmonic-to-noise ratio
- Compute Pearson correlation between input control parameters and output acoustic features
- Target: correlation >= 0.5 for at least 4 out of 6 parameters

### Step 4: Decision
- If target met: Proceed to M1 training
- If not met (correlation < 0.3): Fall back to Side-Tuning Adapter
  - Insert parallel bottleneck adapter between Flow layers
  - Adapter: 6D → bottleneck (dim=16) → 6D, added to Flow output
  - This bypasses Style Token space entirely

### Step 5: Invertibility Check (if Vocoder LoRA is used)
- For each LoRA-updated model checkpoint, verify ||f(f⁻¹(x)) - x|| < 1e-4
- If check fails: reduce LoRA rank or learning rate, retrain

This verification protocol ensures that the Control Adapter is actually learning a meaningful mapping before committing to full training.
