# DSS Architecture v3.0 — Causal Biological Singing System

**Document Status:** Final Architecture Definition  
**Date:** 2026-09-05  
**Version:** 3.0 (Consolidated)  
**Core Philosophy:** Physics First, Neural Refinement  

---

## 1. Executive Summary

### 1.1 Original Vision

The DSS project was founded on a clear and ambitious goal: **to build a system that learns to sing like a human teacher and student combined.** The user provides:

- A target singer's dry vocal recording (as the timbral and stylistic reference)
- Lyrics and sheet music (as the performance specification)

The system then sings with the target singer's unique timbre and learned vocal techniques. The user provides emotional and qualitative feedback, which the system uses to iteratively refine its output until the user is satisfied.

This is not mere voice imitation. It is **vocal pedagogy encoded as a computational model** — the system must understand *how* a singer produces sound, not just *what* sound they produce.

### 1.2 The Paradigm Shift

The journey from V1.9 to v3.0 represents a fundamental paradigm shift:

| Version | Approach | Core Assumption | Outcome |
|:---|:---|:---|:---|
| **V1.9** | Control Adapter on Frozen VITS | A controller can retrofit controllability onto a pre-trained black-box model | **Failed.** The zero-sum constraint (A3) proved that controllability and naturalness cannot be simultaneously optimized on a frozen black-box latent space |
| **DSS v1.0** | Physics-based differentiable renderer | A white-box physical engine can generate controllable singing | **Partially successful.** Achieved parameter ownership (M3.2) but produced mechanically perfect yet emotionally flat output |
| **DSS v3.0** | Causal four-layer stack | True vocal realism requires modeling the *entire causal chain* from neural command to acoustic output | **Final architecture.** Combines causal control (M3.2), biological state modeling (M5), physical rendering (DSS), and neural realism (M6) |

### 1.3 The Four-Layer Causal Stack

DSS v3.0 is a four-layer architecture where data flows causally from top to bottom, and feedback flows from bottom to top:

```
[User Input: Sheet Music + Lyrics + Reference Singer Audio]
                    |
                    v
[Layer 1: Causal Controller (M3.2)]  -- "Who controls what?"
                    |
                    v 6D Control Stream (f0, tension, airflow, larynx, omega, attack)
[Layer 2: Biological Latent Space (M5)]  -- "What biological state produces this control?"
                    |
                    v Zbio (32D Structured: glottal / airflow / resonance / expression)
[Layer 3: Physics Renderer (DSS Engine)]  -- "How does this biology produce sound?"
                    |
                    v Physical waveform (high-fidelity but mechanically clean)
[Layer 4: Neural Residual Renderer (M6)]  -- "How does this biological state sound human?"
                    |
                    v Final Output (controllable, interpretable, human-like singing)
                    ^
                    |
[Human Feedback Loop: Structured adjustments to Zbio parameters]
```

### 1.4 What Each Layer Solves

| Layer | Module | Problem Solved | Key Mechanism |
|:---|:---|:---|:---|
| **L1** | Causal Controller (M3.2) | Parameter ownership and causal separation | Causal Graph Adapter + Jacobian Leakage Penalty |
| **L2** | Bio Latent Space (M5) | Biological plausibility and expressive diversity | Structured Zbio with temporal encoder and style conditioning |
| **L3** | Physics Renderer (DSS) | Physical sound generation with interpretability | LF glottal pulse model + differentiable vocal tract |
| **L4** | Neural Residual (M6) | Human-like texture and timbral realism | Bio-conditioned residual learning with FiLM modulation |

---

## 2. Design Philosophy and Core Axioms

### 2.1 Foundational Axioms

The architecture is built on four axioms derived from empirical failures and theoretical analysis across all previous iterations.

#### Axiom A3: Quality-Control Zero-Sum Constraint

> In a frozen black-box model (e.g., VITS), there exists an inherent trade-off between controllability and naturalness. Increasing control over specific parameters necessarily degrades perceptual quality, and vice versa.

**Strategic Impact:** This axiom **invalidated the V1.9 approach** (Control Adapter on Frozen VITS). It proved that controllability cannot be retrofitted onto a black-box latent space; it must be baked into the model's inductive bias from the start. The DSS physics engine was designed specifically to circumvent this constraint by making the generative process explicitly controllable.

#### Axiom A6: Single Ownership (Causal Independence)

> Each physical parameter should independently influence its corresponding acoustic feature, with minimal cross-talk. The causal graph must reflect true physiological causality, not statistical correlation.

**Strategic Impact:** This axiom **directed the design of M3.2**. The Causal Graph Adapter uses a learnable adjacency matrix constrained by biological priors, and the Jacobian Leakage Penalty mathematically enforces sparsity in forbidden connections (e.g., airflow should not directly control f0). This ensures that when a user adjusts "tension," only the intended acoustic dimensions change.

#### Axiom A10: Training Dynamics Curse

> In a pure physics + MSE loss system, the optimizer converges to a "mechanical attractor" — a solution where parameters are perfectly controlled but the output lacks the micro-variations that characterize human vocalization. The loss landscape has a deep basin at "physically correct but emotionally flat."

**Strategic Impact:** This axiom **necessitates M6 (Neural Residual Renderer)**. It proves that physical correctness alone is insufficient for human-like singing. The system must explicitly model the gap between "physically valid" and "biologically authentic" output.

#### Axiom A12: Residual Positivity

> The neural residual renderer must only learn the "humanity gap" (the difference between physical output and human vocalization), and must not re-learn physics that the DSS engine already handles correctly. Its output should be a true residual, not a compensatory override.

**Strategic Impact:** This axiom **governs M6's design and training**. The residual network is conditioned on Zbio (the structured biological state), ensuring it learns "biology → realism" rather than "DSP artifact → correction." Without this constraint, M6 would become a hidden compensator that reproduces the very black-box behavior DSS was designed to avoid.

### 2.2 Core Design Principles

1. **Physics First, Neural Refinement:** The physics engine (L3) generates the acoustic foundation. Neural components (L2, L4) only add biological structure and realism on top of this foundation. They never override or replace physical correctness.

2. **Causal Interpretability:** Every layer's output must be traceable to a specific physiological or acoustic mechanism. No black-box latent spaces that cannot be interrogated and understood.

3. **Structured Latent Variables:** Any latent representation must be explicitly decomposed into interpretable subspaces (e.g., Z_glottal, Z_airflow, Z_resonance, Z_expression). Undifferentiated latent vectors are forbidden.

4. **Style as Biological Trajectory Modifier:** Vocal style (e.g., belting vs. falsetto) is not a post-hoc filter. It is a modifier of the biological state trajectory itself, injected via AdaLN into the temporal encoder.

5. **Human-in-the-Loop as Structured Intervention:** User feedback is not a scalar score. It is a structured adjustment to specific Zbio subspaces (e.g., "more breathy" → increase Z_airflow turbulence components).

---

## 3. Problem Statement and Motivation

### 3.1 The Core Challenge

AI singing synthesis has been stuck in a fundamental dilemma for years:

- **White-box approaches** (physical models, DSP) offer full controllability and interpretability but produce mechanically flat, robotic output.
- **Black-box approaches** (end-to-end neural vocoders like VITS) produce natural-sounding output but offer no meaningful controllability over specific vocal parameters.

The V1.9 attempt to bridge this gap by adding a "Control Adapter" to a frozen VITS model failed because of A3 (Quality-Control Zero-Sum). The controller could nudging the black-box latent space in certain directions, but any improvement in controllability came at the cost of naturalness, and vice versa.

### 3.2 Why M5 is Indispensable (and Why It Cannot Be Skipped)

A critical design decision was the sequencing of M5 and M6. An initial proposal suggested building M6 (Neural Residual) first for faster perceptual gains. This was rejected based on the following analysis:

**If M6 is built before M5:**
- The residual network observes artifacts from the DSS engine
- It learns "DSP weakness → neural correction" (a compensatory shortcut)
- Example: whenever tension=0.8, it adds high-frequency noise to simulate "roughness"
- This is auditory deception, not biological modeling
- The system becomes fragile: fine-tuning control parameters breaks the learned "corrections"
- This reproduces the exact black-box problem DSS was designed to avoid

**If M5 is built before M6:**
- M5 learns the biological state that produces natural vocal trajectories
- Zbio encodes glottal closure patterns, airflow turbulence, resonance shaping, and expressive micro-variations
- M6 receives a rich, structured biological state as input
- M6 learns "biology → realism" (the true mapping)
- The residual network adds appropriate texture based on the biological context

**Conclusion:** M5 provides the **causal biological coordinate system** that prevents M6 from becoming another black-box correction layer. Without M5, M6 is building on sand.

### 3.3 The Three Fundamental Questions

The architecture is organized around three sequential questions, each answered by one layer:

| Question | Layer | Module |
|:---|:---|:---|
| **1. Who controls what?** (Causal parameter ownership) | L1 | Causal Controller (M3.2) |
| **2. What biological state produces this control?** (Physiological plausibility) | L2 | Bio Latent Space (M5) |
| **3. How does this biological state sound human?** (Perceptual realism) | L4 | Neural Residual (M6) |

L3 (Physics Renderer) is the engine that transforms biological states into acoustic waveforms, bridging L2 and L4.

---

## 4. Architecture Overview

### 4.1 Complete System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INPUT                               │
│   Reference Singer Audio  +  Sheet Music  +  Lyrics              │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         v
┌─────────────────────────────────────────────────────────────────┐
│              Layer 1: Causal Controller (M3.2)                  │
│                                                                 │
│   Input:  Sheet Music (MIDI) + Lyrics                           │
│   Output: 6D Control Stream                                     │
│           [f0, tension, airflow, larynx, omega, attack]         │
│                                                                 │
│   Key Components:                                               │
│   • Causal Graph Adapter (CGA) with learnable adjacency matrix  │
│   • Biological prior initialization (A_bio)                     │
│   • Jacobian Leakage Penalty (masked)                           │
│   • Staged training: Warmup → Discovery → Constraint            │
└────────────────────────┬────────────────────────────────────────┘
                         │ 6D Control Stream (time-series)
                         v
┌─────────────────────────────────────────────────────────────────┐
│           Layer 2: Biological Latent Space (M5)                 │
│                                                                 │
│   Input:  6D Control Stream (sliding window) + Style/Speaker    │
│   Output: Zbio (32D) → Triple-Head Decoder                     │
│           • Head A: Refined DSP parameters                      │
│           • Head B: Biological auxiliary states                 │
│           • Head C: Acoustic features (H1-H2, CPP, etc.)       │
│                                                                 │
│   Key Components:                                               │
│   • Conditioning Block (AdaLN style/speaker injection)          │
│   • Temporal Encoder (Causal TCN + GRU)                        │
│   • Structured Zbio: 4 x 8D subspaces                           │
│     - Z_glottal (glottal closure, collision intensity)          │
│     - Z_airflow (turbulence, breathiness)                       │
│     - Z_resonance (formant behavior, spectral tilt)             │
│     - Z_expression (vibrato stability, micro-jitter/shimmer)    │
│   • Loss: L_recon + L_KL + L_aux + L_smooth + L_bio + L_causal │
└────────────────────────┬────────────────────────────────────────┘
                         │ Zbio (32D) + Refined DSP params
                         v
┌─────────────────────────────────────────────────────────────────┐
│          Layer 3: Physics Renderer (DSS Engine)                 │
│                                                                 │
│   Input:  Refined DSP parameters + Biological auxiliary states  │
│   Output: Physical waveform (high-fidelity, mechanically clean)  │
│                                                                 │
│   Key Components:                                               │
│   • LF (Liljencrants-Fant) glottal pulse model                  │
│   • Differentiable vocal tract filter                           │
│   • Physical stability gates (tanh clipping, NaN prevention)    │
│   • Every parameter maps to a specific physical mechanism       │
└────────────────────────┬────────────────────────────────────────┘
                         │ Physical waveform
                         v
┌─────────────────────────────────────────────────────────────────┐
│        Layer 4: Neural Residual Renderer (M6)                   │
│                                                                 │
│   Input:  Physical waveform + Zbio + 6D controls                │
│   Output: Residual Δy (full-band biological deviation)          │
│           Final: y_final = y_dsp + α · Δy                       │
│                                                                 │
│   Key Components:                                               │
│   • Causal Conv1D Encoder                                       │
│   • FiLM (Feature-wise Linear Modulation) conditioned on Zbio   │
│   • Four-path residual decomposition:                           │
│     R_bio = R_periodicity + R_noise + R_resonance + R_timing    │
│   • GAN discriminator for realism                               │
│   • Multi-domain loss (time + STFT + perceptual)                │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         v
┌─────────────────────────────────────────────────────────────────┐
│                     FINAL OUTPUT                                │
│              Human-like, Controllable Singing                   │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│              FEEDBACK & GROUNDING LOOP                          │
│                                                                 │
│   Real Human Vocal Data → Bio Encoder → Zbio Anchoring         │
│                                                                 │
│   Human Feedback:                                               │
│   "More breathy" → increase Z_airflow turbulence                │
│   "Stronger onset" → increase Z_glottal collision               │
│   "Brighter tone" → adjust Z_resonance formants                 │
│   "More expressive" → modulate Z_expression jitter/shimmer      │
└─────────────────────────────────────────────────────────────────┘
```

### 4.2 Data Flow Summary

| Step | Source | Destination | Data Type | Purpose |
|:---|:---|:---|:---|:---|
| 1 | User Input | L1 (M3.2) | Sheet Music + Lyrics | Performance specification |
| 2 | L1 (M3.2) | L2 (M5) | 6D Control Stream | Causal parameter trajectory |
| 3 | L2 (M5) | L3 (DSS) | Refined DSP + Bio Aux States | Biological state → physical parameters |
| 4 | L3 (DSS) | L4 (M6) | Physical Waveform | Acoustic foundation |
| 5 | L2+L1 | L4 (M6) | Zbio + 6D Controls | Biological context for residual |
| 6 | L4 (M6) | Output | y_final = y_dsp + α·Δy | Final human-like singing |
| 7 | Real Vocal Data | L2 (M5) | Zbio anchoring | Ground truth for biological states |
| 8 | Human Feedback | System | Structured Zbio adjustments | Iterative refinement |

---

## 5. Layer 1: Causal Controller (M3.2)

### 5.1 Role

The Causal Controller is the system's "score interpreter." It transforms high-level performance specifications (sheet music, lyrics) into a precise, time-series stream of six physically meaningful control parameters.

### 5.2 Core Innovation: Causal Graph Adapter (CGA)

Unlike a standard MLP adapter, the CGA embeds a **learnable causal graph** that defines which controls can influence which acoustic outputs. The graph is initialized from biological priors (A_bio) and refined during training with a sparsity constraint.

**Allowed causal paths (biological priors):**
- Tension → f0 (vocal fold tension determines fundamental frequency)
- Tension → timbre (tension affects harmonic content)
- Airflow → loudness (subglottal pressure determines amplitude)
- Attack → onset transient (attack envelope shapes the consonant-vowel transition)

**Forbidden causal paths (penalized):**
- Airflow → f0 (airflow should not directly determine pitch)
- Attack → resonance (attack should not reshape formants)
- Larynx → airflow (laryngeal position should not directly control airflow)

### 5.3 Jacobian Leakage Penalty

The core training mechanism that enforces A6 (Single Ownership). The loss penalizes the off-diagonal elements of the Jacobian matrix J = ∂output/∂control, weighted by a mask (1-A) that identifies forbidden connections:

**L_J = ||(1-A) ⊙ J||²**

Where:
- A is the learned adjacency matrix (biological causal graph)
- J is the Jacobian of the adapter's output with respect to its input controls
- ⊙ is element-wise multiplication
- (1-A) masks allowed connections, leaving only forbidden ones to be penalized

### 5.4 Staged Training Strategy

| Phase | Lambda_J | Purpose | Expected Behavior |
|:---|:---|:---|:---|
| **Phase I: Warmup** | 0 | Learn basic vocal mapping without constraints | Identity loss decreases; graph remains near A_bio |
| **Phase II: Discovery** | 1.0 (decaying) | Actively enforce causal sparsity | Jacobian penalty decreases; forbidden connections suppressed |
| **Phase III: Fine-tune** | 0.1 | Stabilize with relaxed constraints | Model fine-tunes while maintaining causal structure |

### 5.5 Verified Results (M3.2)

| Metric | Result |
|:---|:---|
| Identity Preservation (f0 correlation) | 0.9989 |
| Identity Preservation (tension correlation) | 0.9978 |
| Identity Preservation (airflow correlation) | 0.9978 |
| Identity Preservation (larynx correlation) | 0.9984 |
| Identity Preservation (omega correlation) | 0.9985 |
| Identity Preservation (attack correlation) | 0.9981 |
| Jacobian Penalty (step 1500) | 0.0868 |
| Jacobian Penalty (step 1800, fine-tune) | 0.0288 |
| Causal Graph: Tension→f0 | 0.5839 |
| Causal Graph: Tension→omega | 0.7028 |
| Causal Graph: Airflow→airflow (self) | 0.9103 |

### 5.6 Output

A clean, decoupled 6D control parameter sequence:
- **f0** — Fundamental frequency trajectory
- **Tension** — Vocal fold tension (0.0 = relaxed, 1.0 = maximally tense)
- **Airflow** — Subglottal airflow / breath pressure
- **Larynx** — Laryngeal position (affects formant spacing)
- **Omega** — Spectral tilt / brightness control
- **Attack** — Onset envelope shape

---

## 6. Layer 2: Biological Latent Space (M5)

### 6.1 Role

M5 is the architectural bridge between deterministic control (L1) and physical rendering (L3). It answers the question: **"Given these control parameters, what biological state would a human singer actually be in?"**

The 6D control stream is an *interface*, not a complete physiological state. A human singer does not consciously set "tension=0.63, airflow=0.42." Instead, the nervous system controls a complex biological configuration:

```
Neural Command → Muscle Activation → Fold Mechanics → Acoustic Output
```

M5 learns to invert this chain: from the observable control parameters, it infers the hidden biological state that produced them.

### 6.2 Why M5 Cannot Be Skipped

If M6 is trained before M5, the residual network observes DSS artifacts and learns:

```
DSP weakness → neural correction (compensatory shortcut)
```

This is dangerous because:
- The residual becomes a hidden compensator, not a biological model
- It reproduces the black-box behavior DSS was designed to avoid
- It is fragile: fine-tuning control parameters breaks learned "corrections"

With M5 first, M6 learns:

```
Biological state → realism (true mapping)
```

M5 provides the **causal biological coordinate system** that gives M6 meaningful conditioning.

### 6.3 Architecture: Bio-Latent-VAE v2

#### 6.3.1 Conditioning Block (Style/Speaker Injection)

Global style/speaker embeddings are injected via **AdaLN (Adaptive Layer Normalization)**. The style vector is mapped to scale (γ) and shift (β) parameters that modulate the temporal encoder's hidden representations:

```
mod = MLP(style)
scale, shift = mod.chunk(2)
h = h * (1 + scale) + shift
```

**Critical design decision:** Style is injected not only at the output of the temporal encoder, but also *within* the encoder's internal layers. This is because biological behavior changes the trajectory itself, not just the endpoint:

- A belting singer and a falsetto singer have different state transition speeds
- Different vibrato stability patterns
- Different onset behaviors

```
Control Parameter Sequence
        |
        v
[GRU/TCN Block 1]  ← conditioned by style
        |
        v [AdaLN(style)]
[GRU/TCN Block 2]  ← conditioned by style
        |
        v
        Zbio
```

#### 6.3.2 Temporal Encoder

The encoder processes a **sliding window** of 6D control parameters (e.g., t-5 to t+5 frames) to capture temporal dynamics:

- **Vibrato** (periodic oscillation, ~5-7 Hz)
- **Portamento** (pitch glide between notes)
- **Phrasing** (long-term expressive contours over 10+ second phrases)

**Architecture choice:** Causal TCN (Temporal Convolutional Network) + GRU hybrid:
- Causal TCN captures multi-scale temporal patterns (short-term: vibrato; long-term: phrasing)
- GRU provides stable sequence modeling with gradient control
- For the final DSS system, a Causal Transformer may replace this for even longer dependencies

**Why not GRU alone?** A single GRU struggles with 10-second expressive phrases where early decisions influence later vocal states. The Causal TCN's dilated convolutions provide exponential receptive field growth, capturing both micro-dynamics (vibrato) and macro-dynamics (phrasing).

#### 6.3.3 Structured Zbio (32D)

**This is M5's core innovation.** Zbio is NOT a single undifferentiated 32D vector. It is explicitly decomposed into four interpretable 8D subspaces:

| Subspace | Dimension | Interpretable Variables | Maps To |
|:---|:---|:---|:---|
| **Z_glottal** | 8D | Glottal closure quotient, collision intensity, fold vibration asymmetry | Glottal source model parameters |
| **Z_airflow** | 8D | Turbulence intensity, breathiness, subglottal pressure fluctuation | Airflow-driven noise source |
| **Z_resonance** | 8D | Formant center frequencies, bandwidths, spectral tilt, vocal tract shape | Vocal tract filter parameters |
| **Z_expression** | 8D | Vibrato depth/rate, micro-jitter, micro-shimmer, onset transient shape | Expressive micro-variations |

**Why grouping matters:** Without grouping, the network learns Zbio = "hidden shortcut representation" — a compressed but uninterpretable code. Grouping forces each subspace to specialize, making the latent space:
- **Interpretable:** Each dimension has a clear physiological meaning
- **Intervenable:** Users can adjust specific aspects (e.g., "more breathy" → increase Z_airflow turbulence)
- **Trainable:** Each subspace can be supervised with task-specific auxiliary losses

#### 6.3.4 Triple-Head Decoder

Zbio is decoded through three heads, each serving a distinct purpose:

**Head A — Refined DSP Parameters:**
- Output: 6D parameters refined with biological context
- Purpose: Ensure Zbio can reconstruct physically meaningful controls
- Loss: L_recon (MSE between original and reconstructed 6D)

**Head B — Biological Auxiliary States:**
- Output: Physiologically interpretable variables (e.g., glottal closure quotient, turbulence index)
- Purpose: Prevent Zbio from degenerating into a bottleneck autoencoder; provide explicit biological signals to L3
- Loss: L_aux (MSE against available biological annotations, or physics-based constraint penalties)

**Head C — Acoustic Feature Prediction (NEW per review):**
- Output: Predicted acoustic features:
  - Spectral tilt
  - H1-H2 difference (harmonic ratio)
  - CPP (Cepstral Peak Prominence)
  - Jitter (frequency perturbation)
  - Shimmer (amplitude perturbation)
- Purpose: Ensure Zbio explains acoustic outcomes, not just control parameters
- Loss: L_acoustic (MSE against extracted acoustic features from real vocal data)

**Why Head C matters:** The biological state must satisfy:

```
Zbio → Physical Mechanism → Audio
```

Not just:

```
Zbio → Control Parameters
```

Head C forces the latent space to be causally connected to actual acoustic outcomes, preventing it from becoming a mere control-parameter smoothing filter.

### 6.4 Loss Function (Six Components)

The total loss for M5 training is:

**L_total = L_recon + β·L_KL + λ_aux·L_aux + λ_smooth·L_smooth + λ_bio·L_bio + λ_causal·L_causal**

#### L_recon (Reconstruction Loss)
- MSE between input 6D control sequence and Head A output
- Ensures Zbio retains sufficient information to reconstruct controls
- **Note:** Insufficient alone — a smooth filter would minimize this too

#### L_KL (KL Divergence)
- D_KL(q(z|x) || p(z)) where p(z) = N(0, I)
- Forces Zbio to follow a continuous, interpolatable distribution
- Enables smooth style interpolation and stochastic sampling
- **Critical:** Without this, the VAE degenerates into a deterministic autoencoder

#### L_aux (Biological Auxiliary Loss)
- MSE between Head B output and biological annotations (if available)
- If no annotations: physics-based constraint penalties
  - Example: when tension is high, closure quotient should not be near zero
- Prevents Zbio from learning meaningless representations

#### L_smooth (Temporal Smoothness Loss)
- Penalizes unnatural motion in the output:
  - First derivative (velocity): ||Δy||²
  - Second derivative (jerk): ||Δ²y||²
- **Important distinction:** This should NOT be applied uniformly
  - Vibrato is a *controlled oscillation*, not noise
  - Over-smoothing kills natural micro-dynamics
  - Use frequency-aware smoothing: penalize high-frequency jitter but preserve periodic vibrato

#### L_bio (Biological Dynamics Loss) (NEW per review)
- Separates from L_smooth to avoid suppressing natural oscillations
- Constrains the *direction* of state transitions, not just their magnitude
- Example: tension increase should causally lead to (not correlate with) closure increase
- Prevents the model from learning "unnatural motion" that includes legitimate biological oscillations

#### L_causal (Causal Consistency Loss) (NEW per review)
- Inherits the causal graph from M3.2
- Constrains the partial derivatives of Zbio with respect to control inputs:
  - ∂Z_i / ∂X_j should be non-zero only if the causal graph allows X_j → Z_i
  - Example: if tension ↑, then closure strength in Z_glottal should ↑
- Tightly couples M3.2 and M5: M5 inherits the causal structure that M3.2 established
- Prevents Zbio from learning spurious correlations that violate established causality

### 6.5 Verification Strategy

Five verification tests ensure Zbio is meaningful:

#### Test 1: Temporal Coherence
- Input: control sequence with rapid vibrato
- Expected: Zbio trajectory shows smooth periodic oscillation, not sawtooth jumps
- Metric: parameter acceleration and jerk should be bounded and physiologically plausible

#### Test 2: Biological Plausibility
- When tension increases, Zbio should produce:
  - Closure quotient change (not random)
  - Spectral tilt change (not random)
  - Airflow change (proportional, not inverse)
- Metric: cross-correlation between control changes and Zbio subspaces

#### Test 3: Expressive Diversity (Style Swapping)
- Fix 6D controls (f0=440, tension=0.5)
- Swap Style A → Style B
- Expected: pitch and timing remain unchanged; closure, airflow, and texture change
- This is an *intervention test* — style should modulate biology, not pitch

#### Test 4: Latent Intervention (NEW per review)
- Modify Z_glottal +10%
- Expected: closure increases, harmonics strengthen, breathiness decreases
- If changing Zbio has no effect → latent space is meaningless
- If changing Zbio causes pitch collapse → latent variables are entangled

#### Test 5: Latent Space Interpolation
- Interpolate between "breathy" and "full" states in Zbio
- Expected: smooth transition without clicks or timbral breaks
- Metric: perceptual continuity score

### 6.6 Risk Register for M5

| Risk | Severity | Mitigation |
|:---|:---|:---|
| Zbio collapses to identity mapping | High | Strong KL weight; auxiliary heads; intervention tests |
| Style embedding leaks into pitch/timing | Medium | Disentanglement loss; intervention testing |
| Temporal encoder cannot handle long phrases | Medium | Causal TCN with dilated convolutions; positional encoding |
| Grouped subspaces remain entangled | High | Group-level KL divergence; cross-subspace penalty |
| No real biological data for supervision | Medium | Physics-based constraint losses as proxy supervision |

---

## 7. Layer 3: Physics Renderer (DSS Engine)

### 7.1 Role

The Physics Renderer is the system's "vocal organ." It takes the biologically refined parameters from M5 and generates a physically valid acoustic waveform using differentiable signal processing.

### 7.2 Core Components

#### Glottal Source Model (LF Model)
- Uses the Liljencrants-Fant (LF) glottal flow model
- Parameters directly controlled by Zbio subspaces:
  - Z_glottal → open quotient, closure instant, peak flow
  - Z_airflow → subglottal pressure, airflow noise
- The LF model is differentiable, enabling gradient-based training

#### Vocal Tract Filter
- Formant-based resonator model
- Parameters controlled by Z_resonance:
  - Formant center frequencies (F1, F2, F3)
  - Formant bandwidths
  - Spectral tilt
- Differentiable formant shifting enables end-to-end training

#### Stability Gates
- tanh clipping on all output parameters to ensure physical stability
- NaN prevention (gradient checkpointing with fallback)
- Anti-distortion limiting to prevent waveform clipping

### 7.3 Key Properties

| Property | Description |
|:---|:---|
| **White-box** | Every parameter maps to a specific physical mechanism |
| **Differentiable** | Gradients flow through the entire rendering pipeline |
| **Stable** | Output is always physically valid (no NaN, no clipping) |
| **Controllable** | Direct parameter-to-acoustic mapping (short causal chain) |
| **Deterministic** | Same input always produces same output (no stochasticity) |

### 7.4 Output

A clean, high-fidelity physical waveform. It is physically correct but may sound "mechanically perfect" — lacking the micro-variations, noise textures, and expressiveness of human vocalization. This is where M6 enters.

---

## 8. Layer 4: Neural Residual Renderer (M6)

### 8.1 Role

M6 is the system's "humanity injector." It learns the mapping from biological state to human-like vocal texture, adding the micro-details that a pure physics model cannot produce: breath noise, vocal fold irregularity, formant interaction artifacts, and expressive instability.

### 8.2 Core Principle: Residual, Not Replacement

M6 must NEVER replace or override the DSS engine. Its output is strictly a residual:

**y_final = y_dsp + α · Δy**

Where:
- y_dsp is the DSS physical waveform
- Δy is the residual predicted by M6
- α is a learnable or scheduled mixing coefficient (prevents residual from overwhelming physics)

### 8.3 Input Conditioning

M6 receives three inputs, ensuring it knows the full biological context:

| Input | Source | Purpose |
|:---|:---|:---|
| **y_dsp** (physical waveform) | L3 (DSS Engine) | The acoustic foundation to enhance |
| **Zbio** (32D biological state) | L2 (M5) | The exact biological context for appropriate texture |
| **6D controls** | L1 (M3.2) | Global control parameters for cross-checking |

**Why Zbio is critical:** Two singers with identical f0=440 and tension=0.6 may have:
- Singer A: efficient glottal closure (Z_glottal = tight)
- Singer B: leaky glottal closure (Z_glottal = loose)

M6 must produce the same pitch but different human textures. Without Zbio, M6 cannot distinguish these cases and will produce a meaningless average.

### 8.4 Architecture: DSS-ResNet v2

```
[y_dsp] → [Causal Conv1D Encoder] → [Modulated Residual Blocks] → [Linear Head] → [Δy]
                   |
                   v
[Zbio + 6D] → [FiLM Modulators] → (scale & shift for each block)
```

**Key components:**

1. **Causal Conv1D Encoder:** Processes the physical waveform in a causal (non-lookahead) manner, preserving temporal order
2. **FiLM (Feature-wise Linear Modulation):** Zbio modulates each residual block via scale (γ) and shift (β) parameters:
   ```
   output = γ(Zbio) * hidden + β(Zbio)
   ```
   This ensures the residual texture is biologically appropriate:
   - High Z_glottal closure → stronger harmonics, less noise
   - High Z_airflow turbulence → more aspiration noise
   - High Z_expression jitter → micro-perturbations in period

3. **Four-Path Residual Decomposition (per review):**
   ```
   R_bio = R_periodicity + R_noise + R_resonance + R_timing
   ```
   - **R_periodicity:** Glottal pulse irregularity, jitter, shimmer
   - **R_noise:** Aspiration, turbulence, breath noise (high-frequency)
   - **R_resonance:** Formant interaction artifacts, vocal tract nonlinearities (mid-frequency)
   - **R_timing:** Micro-timing deviations, rubato, expression

### 8.5 Loss Function

| Loss | Domain | Purpose |
|:---|:---|:---|
| **L_time (L1)** | Time domain | Minimize ||(y_real - y_dsp) - Δy||₁ |
| **L_stft** | Frequency domain (STFT) | Ensure residual supplements missing harmonics and noise |
| **L_mel** | Mel spectrogram | Perceptual frequency alignment |
| **L_adv (GAN)** | Adversarial | Discriminator forces Δy to produce realistic textures |
| **L_perceptual** | SingMOS / PESQ | Direct perceptual quality optimization |

### 8.6 GAN Discriminator

A lightweight discriminator distinguishes between:
- Real human vocal recordings
- DSS output + predicted residual

This forces M6 to generate realistic "biological noise" (breathing sounds, vocal fold collision transients) rather than smooth, artificial corrections.

### 8.7 Verification

| Test | Method | Success Criterion |
|:---|:---|:---|
| **MOS Listening Test** | Human raters compare DSS-only vs DSS+M6 | M6 score ≥ 0.5 points higher |
| **Artifact vs Biology Test** | Analyze residual spectrum | Residual energy concentrated in biologically plausible bands, not random |
| **Control Stability Test** | Adjust 6D controls after M6 | Pitch, timing, and causality preserved; only texture changes |
| **Ablation Test** | Remove Zbio conditioning | Quality should degrade, proving Zbio is doing meaningful work |

---

## 9. Human-in-the-Loop Feedback System

### 9.1 The Feedback Philosophy

The original vision includes "user provides emotional feedback for iterative refinement." In a black-box model, this means the user says "this doesn't sound right" and the model blindly adjusts millions of parameters. This is ineffective and frustrating.

In DSS v3.0, feedback is **structured and interpretable**:

| User Feedback | Structured Interpretation | Zbio Adjustment |
|:---|:---|:---|
| "Too much breath on this note" | Excess airflow turbulence | Decrease Z_airflow turbulence components |
| "The onset is too soft" | Weak glottal closure | Increase Z_glottal collision intensity |
| "Tone not bright enough" | Insufficient spectral tilt | Adjust Z_resonance formant frequencies |
| "More emotional/vibrato" | Insufficient expressive micro-variations | Increase Z_expression jitter/shimmer |
| "Sounds robotic" | Overall biological deficit | Global Zbio magnitude adjustment |

### 9.2 Feedback Loop Architecture

```
User hears output
        |
        v
User provides structured feedback (e.g., "more breathy here")
        |
        v
System maps feedback to Zbio subspace adjustments
        |
        v
Adjust Zbio → re-render through L3 + L4 → new output
        |
        v
User evaluates → iterate or approve
```

This transforms "black-box tuning" into **vocal pedagogy** — the system understands the user's feedback in terms of vocal mechanics and makes precise, interpretable corrections.

### 9.3 Training-Time Grounding

During training, real human vocal recordings are used to anchor Zbio:

```
Real Vocal Recording → Bio Encoder (inverted M5) → Zbio_ground_truth
        |
        v
M5 learns: 6D controls → Zbio that matches Zbio_ground_truth
```

This ensures Zbio is not just a mathematical construct but is grounded in observable biological reality.

---

## 10. Training Strategy

### 10.1 Overall Roadmap

| Phase | Timeline | Goal | Key Deliverable |
|:---|:---|:---|:---|
| **M5.0** | Weeks 1-4 | Minimal biological latent prototype | Zbio interface with 4x8D subspaces, temporal encoder, triple-head decoder |
| **M5.5** | Weeks 5-7 | Bio-conditioned DSS rendering | Zbio → DSS integration; style swapping verified |
| **M6.0** | Weeks 5-10 | Residual renderer prototype | Parallel corpus + M6 trained with Zbio conditioning |
| **M5.2+M6.2** | Weeks 11-14 | Joint fine-tuning and integration | End-to-end system with human feedback loop |

**Note:** M5.5 and M6.0 start in parallel after M5.0's Zbio interface is stable. This ensures M6 is conditioned on a meaningful biological coordinate system while M5 continues to refine.

### 10.2 Phase M5.0: Minimal Bio Latent Prototype

**Tasks:**
1. Implement Bio-Latent-VAE v2 architecture (Causal TCN + GRU encoder, 4x8D Zbio, triple-head decoder)
2. Implement AdaLN style/speaker conditioning (injected at multiple encoder layers)
3. Prepare training data: extract 6D control trajectories from OpenSinger using existing DSS engine
4. Pre-train VAE on DSS-generated 6D trajectories (self-supervised reconstruction)
5. Verify Zbio: temporal coherence, style swapping, latent intervention tests

**Success Criteria:**
- Zbio trajectory is smooth and continuous (no jumps)
- Style embedding modulates Zbio meaningfully (intervention test passes)
- Reconstruction loss converges; KL loss is stable
- Latent space allows smooth interpolation between styles

### 10.3 Phase M5.5: Bio-Conditioned DSS Rendering

**Tasks:**
1. Implement Zbio → DSS interface (map Zbio subspaces to DSP parameters)
2. Integrate biological auxiliary states into DSS engine
3. Implement disentanglement loss (prevent Zbio subspaces from leaking into each other)
4. Train with long-sequence stability monitoring
5. Freeze M5 encoder for M6 training

**Success Criteria:**
- Same 6D controls + different style embeddings → different timbres/textures
- Zbio subspaces are independently controllable (intervention test)
- No gradient instability during long-sequence rendering

### 10.4 Phase M6.0: Residual Renderer Prototype

**Tasks:**
1. Build parallel corpus: DSS renderings of OpenSinger + real vocal recordings
2. Implement DSS-ResNet v2 (Causal Conv1D + FiLM conditioned on Zbio)
3. Train with multi-domain loss (time + STFT + adversarial + perceptual)
4. Verify: MOS testing, artifact vs. biology analysis, control stability

**Success Criteria:**
- MOS score improvement ≥ 0.5 over DSS-only
- Residual spectrum concentrated in biologically plausible bands
- Control stability: 6D adjustments still work correctly after M6

### 10.5 Phase M5.2+M6.2: Joint Fine-Tuning

**Tasks:**
1. Build end-to-end computation graph: M3.2 → M5 → DSS → M6
2. Implement learning rate scheduling (lower LR for M3.2, higher for M6)
3. Full fine-tuning with semantic drift detection (monitor Zbio distribution)
4. Inference optimization (distillation, quantization if needed)

**Success Criteria:**
- System produces human-like singing with full controllability
- Human feedback loop works: structured adjustments produce expected changes
- MOS and control accuracy both meet target thresholds

---

## 11. Verification and Evaluation Framework

### 11.1 M3.2 Verification (Already Passed)

| Metric | Result | Target | Status |
|:---|:---|:---|:---|
| Identity Preservation (f0) | 0.9989 | > 0.99 | PASS |
| Identity Preservation (tension) | 0.9978 | > 0.99 | PASS |
| Identity Preservation (airflow) | 0.9978 | > 0.99 | PASS |
| Identity Preservation (larynx) | 0.9984 | > 0.99 | PASS |
| Identity Preservation (omega) | 0.9985 | > 0.99 | PASS |
| Identity Preservation (attack) | 0.9981 | > 0.99 | PASS |
| Jacobian Penalty (fine-tune) | 0.0288 | < 0.05 | PASS |
| Causal Graph Interpretability | Promising | Interpretable | PASS |

### 11.2 M5 Verification (To Be Executed)

| Test | Category | Method | Success Metric |
|:---|:---|:---|:---|
| Temporal Coherence | A. Temporal | Analyze Zbio trajectory for smoothness | Jerk < threshold; no discontinuities |
| Biological Plausibility | B. Biological | Cross-correlation: control changes → Zbio response | Correlation > 0.7 for allowed paths |
| Expressive Diversity | C. Expressive | Style swapping test (fixed controls, swapped style) | Texture changes; pitch/timing stable |
| Latent Intervention | C. Expressive | Modify Z_glottal +10%; measure output | Closure increases; harmonics strengthen; no pitch collapse |
| Latent Interpolation | A. Temporal | Linear interpolation in Zbio space | Smooth perceptual transition; no clicks |

### 11.3 M6 Verification (To Be Executed)

| Test | Method | Success Metric |
|:---|:---|:---|
| MOS Listening Test | Human raters: DSS-only vs DSS+M6 | M6 score ≥ 0.5 points higher |
| Artifact vs. Biology | Spectral analysis of residual | Energy in biologically plausible bands |
| Control Stability | Adjust 6D controls post-M6 | Pitch, timing, causality preserved |
| Ablation | Remove Zbio conditioning | Quality degrades (proves Zbio is useful) |

---

## 12. Technical Roadmap and Milestones

### 12.1 Milestone Schedule

| Milestone | Week | Deliverable | Acceptance Criteria |
|:---|:---|:---|:---|
| **M5.0 Complete** | 4 | Bio-Latent-VAE v2 prototype | Zbio passes all 5 verification tests |
| **M5.5 Complete** | 7 | Bio-conditioned DSS rendering | Style swapping verified; subspaces independent |
| **M6.0 Complete** | 10 | Residual renderer prototype | MOS improvement ≥ 0.5; control stability confirmed |
| **M5.2+M6.2 Complete** | 14 | End-to-end integrated system | Full pipeline passes all verification tests; human feedback loop functional |

### 12.2 Data Pipeline (Cross-Phase)

| Task | Description | Phase |
|:---|:---|:---|
| **DATA-01** | Extract 6D control trajectories from OpenSinger using DSS engine | M5.0 |
| **DATA-02** | Build parallel corpus: real vocals + DSS renderings (aligned) | M6.0 |
| **DATA-03** | Extract acoustic features (H1-H2, CPP, jitter, shimmer) from real vocals | M5.0 |
| **DATA-04** | Annotate style/speaker labels for training data | M5.0 |
| **DATA-05** | Build evaluation set with human-annotated quality scores | M6.0 |

### 12.3 Risk Register

| Risk | Probability | Impact | Mitigation |
|:---|:---|:---|:---|
| Zbio subspaces remain entangled | Medium | High | Group-level KL; cross-subspace penalty; intervention tests |
| Insufficient biological data for supervision | High | Medium | Physics-based constraint losses as proxy; data augmentation |
| M6 learns compensatory shortcuts anyway | Medium | High | Strong Zbio conditioning; GAN discriminator; ablation verification |
| Long-sequence instability in temporal encoder | Medium | Medium | Causal TCN with dilated convolutions; gradient clipping |
| Style embedding leaks into pitch/timing | Low | Medium | Disentanglement loss; intervention testing |
| End-to-end training instability | Medium | High | Staged training; gradient monitoring; semantic drift detection |

---

## 13. Appendix

### 13.1 M3.2 ↔ M5 Causal Connection

M5 inherits the causal graph from M3.2 through L_causal:

```
M3.2 Causal Graph (A):
  tension → f0 (allowed)
  tension → timbre (allowed)
  airflow → f0 (forbidden)
  attack → resonance (forbidden)

M5 Causal Consistency Loss (L_causal):
  ∂Z_glottal / ∂tension > 0  (allowed: tension affects glottal state)
  ∂Z_glottal / ∂airflow ≈ 0  (forbidden: airflow should not directly affect glottal state)
```

This ensures M5's biological state is consistent with M3.2's causal structure.

### 13.2 Key Formulas Summary

| Formula | Name | Purpose |
|:---|:---|:---|
| **L_J = \|(1-A) ⊙ J\|²** | Jacobian Leakage Penalty | Enforce causal sparsity in M3.2 |
| **L_KL = D_KL(q(z\|x) \|\| p(z))** | KL Divergence | Regularize Zbio to N(0,I) |
| **L_total = L_recon + β·L_KL + λ_aux·L_aux + λ_smooth·L_smooth + λ_bio·L_bio + λ_causal·L_causal** | M5 Total Loss | Comprehensive M5 training objective |
| **y_final = y_dsp + α · Δy** | Residual Composition | M6 output formula |
| **R_bio = R_periodicity + R_noise + R_resonance + R_timing** | Residual Decomposition | M6 residual structure |
| **h = h * (1 + γ(Zbio)) + β(Zbio)** | FiLM Modulation | M6 conditioning mechanism |
| **mod = MLP(style); scale, shift = mod.chunk(2)** | AdaLN Injection | M5 style conditioning |

### 13.3 Version History

| Version | Date | Changes |
|:---|:---|:---|
| **v1.0** | Initial | V1.9 Control Adapter on Frozen VITS (failed due to A3) |
| **v2.0** | DSS Engine | Physics-based approach; M3.2 Causal Adapter (solved A6) |
| **v2.5** | M5 Proposal | Bio-Latent-VAE v2 with temporal encoder and style conditioning |
| **v3.0** | 2026-09-05 | **Consolidated architecture.** Structured Zbio (4x8D), triple-head decoder, M5-before-M6 sequencing, L_causal, L_bio, M6 FiLM conditioning, human-in-the-loop feedback, complete verification framework |
| **v3.0+PCA** | 2026-10-02 | **Consistency addendum (non-breaking).** Phoneme Component Contract layer (PCA-0/1/2) inserted *above* L3/L4 as the **identity / realization split** — see `docs/design/Phoneme_Component_Architecture_C0_Completion.md` + `docs/reports/DSS_Project_Status_and_Forward_Plan_2026-10-02.md`. L3/L4 remain the **Renderer realization plane** (A12 residual unchanged). Component owns phoneme identity (geo-lib + physics); Renderer owns texture/realization; Acceptance owns truth (IG-3). **Invariant: Renderer FAIL ⇏ Component FAIL.** No change to Zbio freeze, A12, or L1–L4 dataflow. |

### 13.4 Glossary

| Term | Definition |
|:---|:---|
| **DSS** | Deep Singing Synthesis — the physics-based vocal synthesis engine |
| **M3.2** | Causal Controller module — solves parameter ownership and causal separation |
| **M5** | Biological Latent Space module — models physiological state (Zbio) |
| **M6** | Neural Residual Renderer — adds human-like texture via residual learning |
| **Zbio** | 32D structured biological latent variable (4 subspaces × 8D) |
| **CGA** | Causal Graph Adapter — the M3.2 core component with learnable adjacency matrix |
| **AdaLN** | Adaptive Layer Normalization — style/speaker conditioning mechanism |
| **FiLM** | Feature-wise Linear Modulation — Zbio conditioning for M6 |
| **LF Model** | Liljencrants-Fant glottal pulse model — physical voice source |
| **Jacobian Penalty** | L_J = \|(1-A) ⊙ J\|² — enforces causal sparsity |
| **Parallel Corpus** | Aligned pair of real vocals and DSS renderings for M6 training |
| **Residual Positivity (A12)** | M6 should only learn the "humanity gap," not re-learn physics |

---


---

# 14. Hierarchical Singing Realization (v3.1 product architecture — 2026-10-03)

> **Status:** ADOPTED (validation-gated). Authority: `docs/reports/DSS_Hierarchical_Singing_Realization_Architecture_2026-10-03.md`.  
> Evolves v3.0 L1–L4 causal stack into a **layered, verifiable, rollback-friendly singing realization system**. Does not delete A12 / Zbio / L3 / L4.

## 14.1 Product definition

```
DSS =
  Physics-grounded Phoneme Components
  + Certified Realization
  + Hierarchical Linguistic Composition
  + Continuous Musical Trajectory
  + Continuous High-rate Rendering
```

Hard pipeline (text never generates audio directly):

```
text / lyrics / phonology
  → Phoneme Components          (identity atoms)
  → Musical Score               (note / F0 / duration / velocity)
  → Trajectory                  (coarticulation, F0(t), E, D, register)
  → Realization                 (shared renderer + regime/speaker adapters)
  → continuous 44.1 / 48 kHz waveform
```

## 14.2 Component vs ComponentState

```
PhonemeComponent = what the phoneme IS (canonical identity atom)
ComponentState   = S(t; F0, energy, register, context, speaker_Δ, …)
```

Same `/a/` at F0=120 / 385 / 600 is **one Component**, many states.  
Target is `R(C, S)` — **not** separate `R_120(C)`, `R_385(C)` models.

G1-C v2 evidence: Component VALID ≠ every F0 regime realization-certified (385 PASS, 120 FAIL).

## 14.3 Layer ownership (hard)

| Layer | Owns | Forbidden |
|:--|:--|:--|
| Language | phonology / inventory | acoustics |
| Component | phoneme identity + physical + articulation contracts | final waveform, style |
| Score | note pitch, timing, velocity, lyric binding | phoneme identity |
| Trajectory | F0(t), E, D, Δ articulation, vibrato, breath | identity rewrite |
| Realization | texture / regime / speaker adaptation | defining phoneme |
| Acceptance | hierarchical truth | repair |

**Vibrato, emotion, register style are Trajectory/Realization — never Component fields.**

## 14.4 Linguistic hierarchy

```
phoneme → syllable (onset/nucleus/coda/tone) → word → sentence
```

Chinese: `声母 + 韵母 + 声调` re-organized under singing pitch.  
**Never** `concat(render(phoneme_i))`. Always `trajectory.plan → render(continuous)`.

Coarticulation: `X_i(t) = C_i + Δ_i(t)` with `Δ_i(t) ⇏ identity change`.

## 14.5 Musical trajectory

```
Note_k = (F0_k, T_k, E_k, Φ_k)
Trajectory(t) = [F0, E, D, A, B, V, Q]
F0(t) = F_phrase + F_syllable + F_note + vibrato
```

Singing F0 production target **80–700 Hz** (120 in scope). Multi-regime realization `R(C, F0, regime)` via shared backbone + adapters.

## 14.6 Continuous rendering (hard constraint)

- Continuous oscillator / filter state across phoneme boundaries.  
- Production rate **44.1 or 48 kHz continuous**.  
- Internal multi-rate allowed (latent → mid-rate source → HF waveform).  
- 10 ms frame-concat is **forbidden** (G1-C v1 contamination lesson).

## 14.7 Hierarchical truth

```
Physical → Component → Phoneme Realization → Syllable → Word → Sentence → Singing
```

Failure does **not** climb: e.g. F0=120 realization FAIL ⇒ not Component `/a/` invalid.

## 14.8 Layered acceptance

`G_singing = G_phoneme ∧ G_syllable ∧ G_word ∧ G_sentence ∧ G_trajectory`  
(not a single MOS).

## 14.9 Execution tracks (staged)

| Track | Scope | Note |
|:--|:--|:--|
| A Realization Quality | F0 grid 100→700 | 120 priority diagnostic |
| B Linguistic Composition | phoneme→syllable→word→sentence | no singing yet |
| C Musical Trajectory | note→F0(t)→continuous singing | after A+B |

**Still LOCKED until staged unlock:** PCA-3+ mass expansion · PCF-6 production personalization · Continuous composition mainline.

## 14.10 Relation to v3.0

v3.0 L1–L4 + A12 + Zbio freeze remain. This section **adds** Component/Score/Trajectory hierarchy **above** the causal stack and renames the product goal as singing realization (not end-to-end lyric-to-waveform).

*This document represents the consolidated, final architecture of the DSS v3.0 Causal Biological Singing System. It integrates all verification results, third-party reviews, and design refinements from the project's evolution from V1.9 through M3.2, M5, and M6. The architecture is designed to be the single source of truth for all future development.*
