# DSS Architecture: Comprehensive Technical Reference

> **⚠️ Currency note (2026-10-30 alignment pass):** this document is a **V3.0/V4.0-era consolidated learning & onboarding reference** (footer-stamped 2026-09-13, i.e. written before the V4.2 gates executed). It does **not** cover anything from Route-B adoption (2026-09-20) onward — in particular not the joint compute graph (`joint_graph_v42.py`, L1→M5→L3→flow-M6 with the A12 residual `y_final = y_dsp + α·v`, α ∈ [0, 0.3]), the Cantonese-Exclusive Physics Branch, the DR-2 constrained-learning residual arc, or the Cantonese stop-acceptance protocol. Its four-layer causal stack (§1.2) and axioms (§1.9) remain conceptually valid background; for anything normative, the current authorities are:
> - **Main path:** `docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md` (rev 2.11 — Route-B adopted; D6 geometry contract frozen, D7 locked) + `docs/reports/DSS_WhatHow_E2E_Path_Adoption_2026-10-08.md` (Physics = WHAT / Neural = HOW; renderer FROZEN) + the V4 checklist §6.1 execution log.
> - **Current arc:** `docs/design/DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md` (v2.5) + `docs/architecture/DSS_Decision_Record_and_Complete_Experiment_Specification_v2.5_20261026.md` (master decision record v2.5, five governance principles) + `docs/design/DSS_Stop_Perception_Acceptance_v02_Frozen_2026-10-26.md` (stop protocol) + `docs/architecture/CR-2026-10-26-002_A6_Node_Resolution_and_M4_Invariants.md`.
> - **Shipping control engine:** `dss_model_v6.py`; identity authority D-YUE-01 (Cantonese-primary, `yue_identity.py`); gate criteria: `VERIFICATION_CRITERIA_INDEX.md` (§28 = stop-acceptance gates).
> - See the **"Current Architecture State addendum (2026-10-30)"** at the end of this file for a one-page summary of what changed after V4.2.

## Table of Contents

1. [Architecture Knowledge Points](#1-architecture-knowledge-points)
   - 1.1 Core Philosophy
   - 1.2 Four-Layer Causal Stack (V3.0)
   - 1.3 Layer 1: Causal Controller (M3.2)
   - 1.4 Layer 2: Biological Latent Space (M5)
   - 1.5 Layer 3: Physics Renderer (DSS Engine)
   - 1.6 Layer 4: Neural Residual Renderer (M6)
   - 1.7 V4.0 Upgrades Overview
   - 1.8 V4.0 Layer-by-Layer Upgrades
   - 1.9 Key Axioms and Design Principles
   - 1.10 Data Flow Summary
   - 1.11 Training Pipeline and Verification
2. [Detailed Learning Path](#2-detailed-learning-path)
3. [Developer Workflow: L3 Physical Modeling](#3-developer-workflow-l3-physical-modeling)
4. [Developer Workflow: L4 Neural Detail Rendering](#4-developer-workflow-l4-neural-detail-rendering)
5. [Commercialization Technical Team Composition](#5-commercialization-technical-team-composition)
6. [Differentiation and Competitive Barrier Analysis](#6-differentiation-and-competitive-barrier-analysis)
7. [MATLAB Suitability Analysis](#7-matlab-suitability-analysis)

---

## 1. Architecture Knowledge Points

### 1.1 Core Philosophy

The DSS (Causal Biological Singing System) project is founded on a single, ambitious goal: **to build a system that learns to sing like a human teacher and student combined.** The user provides a target singer's dry vocal recording (timbral/stylistic reference), lyrics, and sheet music (performance specification). The system then sings with the target singer's unique timbre and learned vocal techniques, refined through iterative human feedback.

This is not mere voice imitation. It is **vocal pedagogy encoded as a computational model** — the system must understand *how* a singer produces sound, not just *what* sound they produce.

The core philosophy is: **Physics First, Neural Refinement, Causal Verifiability.**

### 1.2 The Paradigm Shift

| Version | Approach | Core Assumption | Outcome |
|:---|:---|:---|:---|
| **V1.9** | Control Adapter on Frozen VITS | A controller can retrofit controllability onto a pre-trained black-box model | **Failed.** The zero-sum constraint (A3) proved that controllability and naturalness cannot be simultaneously optimized on a frozen black-box latent space |
| **DSS v1.0** | Physics-based differentiable renderer | A white-box physical engine can generate controllable singing | **Partially successful.** Achieved parameter ownership (M3.2) but produced mechanically perfect yet emotionally flat output |
| **DSS v3.0** | Causal four-layer stack | True vocal realism requires modeling the *entire causal chain* from neural command to acoustic output | **Final architecture.** Combines causal control (M3.2), biological state modeling (M5), physical rendering (DSS), and neural realism (M6) |
| **DSS v4.0** | Physics-first with neural refinement + KAN bio-inversion + flow-matching residual | Upgrades each layer with field-proven, peer-reviewed techniques while preserving the causal stack | **Current target.** Integrates Kelly-Lochbaum waveguide, Webster-PINN, KAN operators, and conditional flow-matching |

### 1.3 The Four-Layer Causal Stack (V3.0)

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

### 1.5 Layer 1: Causal Controller (M3.2)

**Role:** The Causal Controller is the system's "score interpreter." It transforms high-level performance specifications (sheet music, lyrics) into a precise, time-series stream of six physically meaningful control parameters.

**Output:** 6D Control Stream — [f0, tension, airflow, larynx, omega, attack]

**Core Innovation: Causal Graph Adapter (CGA)**

Unlike a standard MLP adapter, the CGA embeds a **learnable causal graph** that defines which controls can influence which acoustic outputs. The graph is initialized from biological priors (A_bio) and refined during training with a sparsity constraint.

**Allowed causal paths (biological priors):**
- Tension → f0 (vocal fold tension determines fundamental frequency)
- Tension → timbre (tension affects harmonic content)
- Airflow → loudness (subglottal pressure determines amplitude)
- Attack → onset transient (attack envelope shapes the consonant-vowel transition)

**Forbidden causal paths (penalized):**
- Airflow → f0 (airflow should not directly determine pitch)
- Attack → resonance (attack should not reshape formant structure)

**Training Stages:**
1. **Warmup:** Train the adapter on reconstruction loss alone
2. **Discovery:** Allow the causal graph to explore connections
3. **Constraint:** Apply Jacobian Leakage Penalty to enforce sparsity in forbidden connections

**Verification Gates:**
- Identity ≥ 0.99 per dimension
- Jacobian leakage < 5 cents
- Monotonicity (Spearman ≥ 0.95)
- Streaming API with 10ms frames

### 1.6 Layer 2: Biological Latent Space (M5)

**Role:** Maps the 6D control stream into a structured biological latent space (Zbio) that encodes the physiological state producing the vocal output.

**Input:** 6D Control Stream (sliding window) + Style/Speaker conditioning

**Output:** Zbio (32D) → Triple-Head Decoder
- **Head A:** Refined DSP parameters
- **Head B:** Biological auxiliary states
- **Head C:** Acoustic features (H1-H2, CPP, etc.)

**Structured Zbio: 4 x 8D subspaces:**
- **Z_glottal:** Glottal closure patterns, collision intensity
- **Z_airflow:** Turbulence, breathiness
- **Z_resonance:** Formant behavior, spectral tilt
- **Z_expression:** Vibrato stability, micro-jitter/shimmer

**Key Components:**
- Conditioning Block (AdaLN style/speaker injection)
- Temporal Encoder (Causal TCN + GRU)
- Loss: L_recon + L_KL + L_aux + L_smooth + L_bio + L_causal

**Why M5 is Indispensable (and Why It Cannot Be Skipped):**

If M6 is built before M5:
- The residual network observes artifacts from the DSS engine
- It learns "DSP weakness → neural correction" (a compensatory shortcut)
- The system becomes fragile: fine-tuning control parameters breaks the learned "corrections"
- This reproduces the exact black-box problem DSS was designed to avoid

If M5 is built before M6:
- M5 learns the biological state that produces natural vocal trajectories
- Zbio encodes glottal closure patterns, airflow turbulence, resonance shaping, and expressive micro-variations
- M6 receives a rich, structured biological state as input
- M6 learns "biology → realism" (the true mapping)

### 1.7 Layer 3: Physics Renderer (DSS Engine)

**Role:** Transforms biological states into acoustic waveforms using physically interpretable models.

**Input:** Refined DSP parameters + Biological auxiliary states

**Output:** Physical waveform (high-fidelity, mechanically clean)

**Key Components:**
- **LF (Liljencrants-Fant) glottal pulse model:** Models the vocal fold vibration source
- **Differentiable vocal tract filter:** Models the vocal tract as a resonant filter
- **Physical stability gates:** Tanh clipping, NaN prevention, anti-clipping limiter
- Every parameter maps to a specific physical mechanism

**V4.0 Upgrade — Dual-Track Vocal Tract:**

**Track A (Forward, Differentiable):** Kelly-Lochbaum waveguide
- Replace F1-F3 formant resonator with a differentiable Kelly-Lochbaum waveguide
- 44 oral + 28 nasal + 15 sublingual sections
- Cubic B-spline tract parameterization (~70 DOF/frame)
- Spatially-varying learnable damping
- Source remains the verified v6 LF glottal model

**Track B (Offline, Validation Only):** Webster-PINN inversion
- Train a time-domain Webster PINN (geometry MLP A(x) + Robin radiation zeta) on sustained vowels
- Invert vocal-tract area from audio, given f0(t)
- Export recovered geometry to an independent explicit FDTD-Webster solver
- Validation-only: establishes solver independence (A16-A)

### 1.8 Layer 4: Neural Residual Renderer (M6)

**Role:** Learns the "humanity gap" — the difference between physically correct output and human-like vocalization.

**Input:** Physical waveform + Zbio + 6D controls

**Output:** Residual Δy (full-band biological deviation)
- Final: y_final = y_dsp + α · Δy

**Key Components (V3.0):**
- Causal Conv1D Encoder
- FiLM (Feature-wise Linear Modulation) conditioned on Zbio
- Four-path residual decomposition: R_bio = R_periodicity + R_noise + R_resonance + R_timing
- GAN discriminator for realism
- Multi-domain loss (time + STFT + perceptual)

**V4.0 Upgrade — Conditional Flow-Matching Residual:**

- Upgrade deterministic M6 residual renderer to a **conditional flow-matching sampler** p(Δy\|y_dsp, Zbio, 6D, style)
- 8-step Euler integration (real-time capable, RTF < 0.02)
- Zbio + 6D FiLM conditioning retained
- Four-band residual decomposition retained
- A12 hard constraint: y_final = y_dsp + α·Δy, α = α_max·sigmoid(a), α_max = 0.3
- Perceptual alignment losses: CLAP + HuBERT frozen embeddings
- Anti-shortcut verification battery

**V4.0 L2 Upgrade — KAN Bio-Inversion Module:**

- Port nested three-layer **Kolmogorov-Arnold (KAN) operator** mapping audio spectrum → 19-node vocal-tract cross-sectional areas + respiration dynamics
- Embedded mass-momentum conservation and wave-equation residuals
- Use inverted geometry as proxy supervision for Z_resonance and Z_airflow
- AVID EGG anchoring (existing dataset)

### 1.9 Key Axioms and Design Principles

**Foundational Axioms:**

| Axiom | Statement | Strategic Impact |
|:---|:---|:---|
| **A3** | Quality-Control Zero-Sum Constraint: In a frozen black-box model, there exists an inherent trade-off between controllability and naturalness | Invalidated V1.9 approach; controllability must be baked into the model's inductive bias from the start |
| **A6** | Single Ownership (Causal Independence): Each physical parameter should independently influence its corresponding acoustic feature, with minimal cross-talk | Directs M3.2 design; Jacobian Leakage Penalty enforces sparsity in forbidden connections |
| **A10** | Training Dynamics Curse: In pure physics + MSE loss, optimizer converges to "mechanical attractor" — physically correct but emotionally flat | Necessitates M6 (Neural Residual Renderer); physical correctness alone is insufficient |
| **A12** | Residual Positivity: The neural residual renderer must only learn the "humanity gap" and must not re-learn physics the DSS engine already handles | Governs M6 design; residual conditioned on Zbio ensures "biology → realism" not "DSP artifact → correction" |

**V4.0 Additional Axioms:**

| Axiom | Statement |
|:---|:---|
| **A15** | Physical-Informability: Where real physiological data is scarce, physics-informed neural operators (PINN/KAN with PDE-BC residuals) are the preferred source of proxy supervision |
| **A16-A** | Solver Independence: Any physics-informed component's inversion result must be validated against an independent solver to avoid inverse-crime artifacts |
| **A16-B** | Physiological Grounding: Recovered geometry is a proxy, never "ground truth", until anchored against genuine physiological observations |
| **A17** | Controlled Stochasticity: Stochastic generation confined to residual "humanity gap"; reproducibility contract: same control stream + same Zbio + same seed = bit-identical output |

**Core Design Principles:**
1. **Physics First, Neural Refinement:** Physics engine generates acoustic foundation; neural components only add biological structure on top
2. **Causal Interpretability:** Every layer's output must be traceable to a specific physiological or acoustic mechanism
3. **Structured Latent Variables:** Any latent representation must be explicitly decomposed into interpretable subspaces
4. **Style as Biological Trajectory Modifier:** Vocal style is a modifier of the biological state trajectory itself, injected via AdaLN
5. **Human-in-the-Loop as Structured Intervention:** User feedback is a structured adjustment to specific Zbio subspaces

### 1.10 Data Flow Summary

| Step | Source | Destination | Data Type | Purpose |
|:---|:---|:---|:---|:---|
| 1 | User Input | L1 (M3.2) | Sheet Music + Lyrics | Performance specification |
| 2 | L1 (M3.2) | L2 (M5) | 6D Control Stream | Causal parameter trajectory |
| 3 | L2 (M5) | L3 (DSS) | Refined DSP + Bio Aux States | Biological state to physical parameters |
| 4 | L3 (DSS) | L4 (M6) | Physical Waveform | Acoustic foundation |
| 5 | L2+L1 | L4 (M6) | Zbio + 6D Controls | Biological context for residual |
| 6 | L4 (M6) | Output | y_final = y_dsp + α·Δy | Final human-like singing |
| 7 | Real Vocal Data | L2 (M5) | Zbio anchoring | Ground truth for biological states |
| 8 | Human Feedback | System | Structured Zbio adjustments | Iterative refinement |

### 1.11 Training Pipeline and Verification

**V4.0 Execution Phases:**

| Phase | Objective | Key Components | Effort |
|:---|:---|:---|:---|
| **V4.0** | Tract Physics (Waveguide + PINN Validation) | Kelly-Lochbaum waveguide, B-spline parameterization, nasal coupling, Webster-PINN inversion, FDTD validation, distillation | ~6 person-weeks + 60 GPU-h |
| **V4.1** | Flow-Match Conditional Residual (M6 Upgrade) | CFM framework, band-limited targets, Zbio per-band conditioning, A12 hard constraint, flow-M6 training, perceptual losses, anti-shortcut battery | ~5 person-weeks + 80 GPU-h |
| **V4.2** | Bio Inversion + Joint FT | KAN operator, geometry proxy labels, joint graph (L1-L4), two-stage fine-tuning, Zbio drift detection, long-sequence stability | ~6 person-weeks + 100 GPU-h |

**Evidence Provenance Ladder (KAN Geometry Fidelity):**

| Level | Evidence Source | Class | What It Proves |
|:---|:---|:---|:---|
| **L0** | Synthetic reference mapping (paper) | SYNTHETIC | Implementation correctness only |
| **L1** | Independent FDTD post-render of inverted geometry | PROXY | Solver-consistent reconstruction |
| **L2** | Acoustic consistency (held-out real vowels / formant trajectories) | REAL (audio) | Geometry explains real acoustics |
| **L3** | EGG physiological consistency (closure, collision, jitter) | REAL (physiology) | Geometry agrees with measured laryngeal behavior |
| **L4** | Speaker-specific geometry measurements (ultrasound/MRI) | REAL (anatomy) | Geometry grounded for that speaker |
| **L5** | Real anatomical observation / invasive ground truth | REAL (anatomy) | Physiological truth |

---
## 2. Detailed Learning Path

This section outlines a structured learning path to master the knowledge required for DSS architecture development, organized into six progressive phases.

### Phase 1: Mathematical Foundations (Weeks 1-4)

**Objective:** Build the mathematical toolkit required for all subsequent layers.

| Topic | Key Concepts | Resources |
|:---|:---|:---|
| **Linear Algebra** | Vector spaces, eigenvalues/eigenvectors, SVD, matrix decompositions, tensor operations | Strang's Linear Algebra, 3Blue1Brown videos |
| **Calculus & Optimization** | Multivariate calculus, gradient descent, backpropagation, convex optimization, Lagrange multipliers | Boyd's Convex Optimization, Goodfellow Ch. 4-5 |
| **Probability & Statistics** | Bayesian inference, probabilistic graphical models, variational inference, ELBO | Bishop's Pattern Recognition, Murphy's ML Appraoch |
| **Differential Equations** | ODEs (Euler, Runge-Kutta), PDEs (wave equation, heat equation), finite difference methods | LeVeque's Finite Difference Methods, Trefethen's Spectral Methods |
| **Numerical Methods** | Floating-point arithmetic, numerical stability, condition numbers, error propagation | Higham's Accuracy and Stability of Numerical Algorithms |

**Milestone:** Implement a numerical solver for the 1D wave equation in Python/NumPy and verify convergence.

### Phase 2: Core AI/ML Foundations (Weeks 5-10)

**Objective:** Master deep learning frameworks and modern architectures.

| Topic | Key Concepts | Resources |
|:---|:---|:---|
| **Deep Learning Fundamentals** | MLPs, CNNs, RNNs, attention mechanisms, transformers | Goodfellow Deep Learning Book, PyTorch tutorials |
| **Generative Models** | VAEs, GANs, normalizing flows, diffusion models, flow matching | Kingma & Welling (VAE), Radford et al. (GAN), Lipman et al. (Flow Matching) |
| **PyTorch Engineering** | Autograd, custom autograd functions, distributed training (DDP/FSDP), gradient checkpointing, mixed precision | PyTorch documentation, Megatron-LM source code |
| **Causal Inference** | Causal graphs, do-calculus, Jacobian constraints, identifiability | Pearl's Causality, Peters et al. "Elements of Causal Inference" |
| **Differentiable Programming** | Differentiable rendering, differentiable physics, adjoint methods | "Differentiable Rendering" surveys, JAX/PyTorch autograd |

**Milestone:** Build a conditional VAE that learns a structured latent space from audio spectrograms.

### Phase 3: Audio & Speech Synthesis (Weeks 11-16)

**Objective:** Master the domain-specific knowledge for singing voice synthesis.

| Topic | Key Concepts | Resources |
|:---|:---|:---|
| **Digital Signal Processing** | FFT, STFT, filter design, convolution, resampling, windowing | Smith's "Digital Audio Effects" (DAF), Oppenheim & Schafer |
| **Speech Processing** | LPC, MFCCs, cepstral analysis, pitch extraction (PYIN, RMVPE), formant estimation | Shamma et al. "Speech and Audio Signal Processing" |
| **Physical Voice Models** | LF glottal model, source-filter theory, articulatory phonetics, vocal tract modeling | Fant's "Acoustic Theory of Speech Production", Titze's "Principles of Voice Production" |
| **Neural Voice Synthesis** | VITS, FastSpeech, Tacotron, WaveNet, WaveGlow, DiffSinger | Original papers + open-source implementations |
| **Differentiable Audio** | DDSP (Differentially Parametric Synthesis), neural audio codecs, differentiable DSP | Engel et al. "DDSP", Harish et al. "VocalTrax" |

**Milestone:** Implement a differentiable DDSP-style synthesizer with controllable pitch and timbre.

### Phase 4: Physical Acoustics & Voice Science (Weeks 17-22)

**Objective:** Deep dive into the physics of sound production and vocal tract modeling.

| Topic | Key Concepts | Resources |
|:---|:---|:---|
| **Waveguide Synthesis** | Kelly-Lochbaum filter, scattering junctions, loss modeling, delay-line networks | Smith's "Physical Audio Signal Processing", Jot's waveguide tutorials |
| **Finite Element/Difference Methods** | FDTD for wave equations, boundary conditions, stability analysis (CFL condition) | Taflove's "Computational Electrodynamics" (adapted for acoustics), Kelly-Lochbaum original paper |
| **Articulatory Modeling** | B-spline tract parameterization, velum coupling, nasal tract, sublingual cavity | Story et al. "A B-spline model of the vocal tract", Sygyt-style differentiable articulatory models |
| **PINNs & Physics-Informed ML** | Physics-informed neural networks, PDE residuals, boundary condition losses, Kolmogorov-Arnold Networks (KAN) | Raissi et al. "PINNs", Liu et al. "KAN: Kolmogorov-Arnold Networks" |
| **Acoustic Measurement** | EGG (electroglottography), MRI/ultrasound of vocal tract, formant tracking, closure quotient | AVID dataset documentation, Shue's vocal tract imaging work |

**Milestone:** Build a differentiable Kelly-Lochbaum waveguide vocal tract simulator in PyTorch.

### Phase 5: Advanced Neural Methods (Weeks 23-28)

**Objective:** Master the cutting-edge neural techniques used in DSS v4.0.

| Topic | Key Concepts | Resources |
|:---|:---|:---|
| **Flow Matching** | Conditional flow matching (CFM), rectified flows, ODE solvers, Euler/Runge-Kutta sampling | Lipman et al. "Flow Matching for Generative Modeling", Chen et al. "Rectified Flow" |
| **Diffusion Models** | Score matching, Langevin dynamics, DDPM, consistency models | Song et al. "Score-Based Generative Modeling", Song & Ermon |
| **GANs & Adversarial Training** | WGAN-GP, spectral normalization, gradient penalties, mode collapse prevention | Arjovsky et al. "Wasserstein GAN", Miyato et al. "Spectral Normalization" |
| **Perceptual Losses** | CLAP (Contrastive Language-Audio Pretraining), HuBERT, MOS prediction, LSE-D/CSE | Wang et al. "CLAP", Chen et al. "WaveLM/HuBERT" |
| **Efficient Inference** | Knowledge distillation, quantization (INT8), streaming inference, RTF optimization | Distillation surveys, NVIDIA TensorRT, OpenVINO |

**Milestone:** Train a flow-matching residual model on top of a fixed vocoder output.

### Phase 6: System Integration & Engineering (Weeks 29-34)

**Objective:** Master the engineering practices for production-grade audio AI systems.

| Topic | Key Concepts | Resources |
|:---|:---|:---|
| **Real-Time Audio Engineering** | Buffer management, low-latency streaming, DSP chains, VST3/AU plugin development | JUCE framework documentation, Smith's "Introduction to Digital Filters" |
| **Distributed Training** | Data parallelism, model parallelism, pipeline parallelism, checkpointing strategies | PyTorch DDP/FSDP docs, Megatron-LM, DeepSpeed |
| **Verification & Testing** | Unit testing for ML, numerical verification, Jacobian checks, monotonicity tests, A/B testing | ML testing best practices, property-based testing |
| **MLOps & Experiment Tracking** | Experiment tracking (MLflow/W&B), model versioning, CI/CD for ML, data pipelines | Weights & Biases docs, MLflow docs |
| **Product Engineering** | API design, cloud deployment, user interface design for audio tools, A/B testing frameworks | REST/gRPC APIs, audio UI/UX best practices |

**Milestone:** Build a complete end-to-end singing synthesis pipeline with real-time inference capability.

---

## 3. Developer Workflow: L3 Physical Modeling

This section details the step-by-step workflow for developers working on **Layer 3: Physics Renderer (DSS Engine)** — specifically, modeling specific instruments (or vocal tract configurations) using physical simulation.

### 3.1 Overview

The L3 layer is responsible for transforming biological state parameters (from L2) into physically plausible acoustic waveforms. In v4.0, this is implemented as a **dual-track system**:

- **Track A (Forward/Differentiable):** Kelly-Lochbaum waveguide for training and real-time inference
- **Track B (Offline/Validation):** Webster-PINN inversion + independent FDTD solver for validation

### 3.2 Step-by-Step Workflow

#### Step 1: Instrument/Vocal Tract Specification

**Input:** Target instrument or vocal configuration to model

**Tasks:**
1. Define the physical structure: number of segments, boundary conditions, material properties
2. Identify control parameters: what physical quantities can be adjusted (e.g., tube diameters, damping coefficients, tension parameters)
3. Document the anatomical/physical basis: reference real measurements (MRI, ultrasound, laser scanning) when available
4. Define the output metrics: what acoustic features must match (formant frequencies, bandwidths, transient behavior)

**Deliverable:** Technical specification document with physical parameter ranges and target acoustic properties

#### Step 2: Base Waveguide Implementation

**Reference:** VocalTrax (JAX, open-source), biphonic-singing differentiable-articulatory work (2026)

**Tasks:**
1. Implement the Kelly-Lochbaum waveguide in PyTorch:
   - 44 oral segments (cylindrical approximation)
   - 28 nasal segments (velum branch)
   - 15 sublingual segments
   - Scattering junction simulation (batch-friendly)
2. Implement the v6 LF glottal source model (keep frozen)
3. Verify basic functionality: render sustained vowels /a/, /i/, /u/ and verify spectral envelopes

**Acceptance Gate (V4.0-A1):** Unit renders match reference envelope LSD < 2 dB on /a/, /u/ against an independent state-space resolvent on the identical lattice; backward pass finite-diff checked (cos(∇) ≥ 0.95)

**Effort:** 1 week + 2 GPU-hours

#### Step 3: Tract Parameterization

**Reference:** Biphonic-singing differentiable-articulatory work (2026): B-spline basis, C2-continuity rationale

**Tasks:**
1. Implement cubic B-spline tract parameterization (~70 DOF/frame):
   - Oral + sublingual diameter profiles
   - Damping profiles via anatomically-motivated control-point landmarks (glottis, velum, lips)
2. Map B-spline control points to physical tract geometry
3. Verify C2 continuity (no profile kinks)
4. Verify parsimony: 70 DOF reproduce F1-F3 sweep range of v6 formants

**Acceptance Gate:** C2 continuity test passes; 70 DOF reproduce F1-F3 sweep range of v6 formants

**Effort:** 3 days

#### Step 4: Damping and Loss Modeling

**Reference:** Biphonic-singing work (2026), VocalTrax damping maps

**Tasks:**
1. Implement learnable spatially-varying damping (piecewise over tract sections)
2. Implement wall loss modeling (viscous boundary layer effects)
3. Implement radiation impedance at lips (Robin boundary condition)
4. Ablation study: verify damping controls resonant Q without causing instability

**Acceptance Gate:** Damping-field ablations show controlled resonant-Q shift; no instability

**Effort:** 2 days

#### Step 5: Nasal Coupling

**Reference:** VocalTrax (nasal section exists)

**Tasks:**
1. Implement velum branching point (28-segment nasal tract)
2. Map velum control to branching parameters
3. Verify nasalized vs oral vowel spectral contrast

**Acceptance Gate:** Nasalized /ã/ vs oral /a/ spectral contrast ≥ measurable; stable

**Effort:** 2 days

#### Step 6: Source-Tract Interface

**Reference:** Internal v6 LF engine (dss_model_v6.py) — keep source untouched

**Tasks:**
1. Implement LF glottal flow excitation → waveguide volume-velocity boundary at glottis
2. Implement impedance/loss matching at the glottis-tract junction
3. Implement gain normalization
4. Keep glottal authority chart (larynx→Ra/Rk logic re-targets B-spline controls)
5. Verify end-to-end render produces voiced waveform at target f0 within ±1 cent

**Acceptance Gate:** End-to-end render produces voiced waveform at target f0 within ±1 cent; no reflection blow-up

**Effort:** 3 days

#### Step 7: Physical Stability Gates

**Reference:** Internal v6 stability gates (pattern reused)

**Tasks:**
1. Implement tanh clipping on tract/damping parameters
2. Implement NaN guards and anti-clipping limiter
3. Implement periodic stability self-check
4. Extend gates to wave equation state space

**Acceptance Gate:** 60s continuous invasive parameter sweep (all dims) → zero NaN / clipping / divergence

**Effort:** 2 days

#### Step 8: Z_resonance → Tract Control Mapping

**Reference:** Internal M3.2 A_bio adjacency; Internal M5 Head-B interface pattern

**Tasks:**
1. Cluster Z_resonance (8D) to B-spline control points via masked linear/Conv head
2. Implement Jacobian leakage penalty (forbidden dims frozen at ~0)
3. Verify allowed paths have response > 0.7 correlation
4. Verify forbidden leakage < 5 cents

**Acceptance Gate:** Forbidden leakage < 5 cents; allowed paths response > 0.7 correlation

**Effort:** 4 days

#### Step 9: Direct 6D Control → Tract Mapping

**Tasks:**
1. Map each of the 6 control axes (f0, tension, airflow, larynx, omega, attack) to at least one tract parameter with single-owner path
2. Implement f0-driven length scaling
3. Implement larynx height → control points mapping
4. Implement omega/tension → tilt/brightness via damping

**Acceptance Gate:** Each axis has a measurable monotonic observable (partial correlation ≥ 0.7 on controlled sweeps)

**Effort:** 3 days

#### Step 10: Monotonicity Verification

**Tasks:**
1. Implement pre-decoupled sweeps for all 6 dimensions
2. Compute Spearman correlation ≥ 0.95
3. Verify ≤5% local non-monotonic points
4. Automate as CI gate

**Acceptance Gate:** Spearman ≥ 0.95 × 6 dims PASS

**Effort:** 2 days

#### Step 11: Corpus Re-rendering with Waveguide

**Tasks:**
1. Re-render parallel corpus (OpenSinger + Opencpop) with waveguide engine
2. Run 6D control extraction + DSS waveguide rendering
3. Verify determinism (5 identical renders bit-match)
4. Apply blacklist (3,982 excluded samples)

**Acceptance Gate:** ≥98% pair success; rendering 100% deterministic; blacklist re-applied

**Effort:** 1 week + 20 GPU-hours

#### Step 12: Tract Calibration on Real Audio

**Reference:** Webster-PINN-SVS training-loss pattern; Internal parselmouth envelope pipeline

**Tasks:**
1. Curate calibration dataset (AVID speech + OpenSinger)
2. Optimize B-spline control points against real sustained vowels with spectral-envelope loss
3. Implement periodic stability guard
4. Verify calibration improves envelope LSD vs uncalibrated baseline

**Acceptance Gate:** Calibrated params reduce envelope LSD vs uncalibrated baseline on held-out vowels (LSD improved ≥ 2 dB)

**Effort:** 1 week + 10 GPU-hours

#### Step 13: Webster-PINN Inversion Module

**Reference:** Webster-PINN-SVS (QMUL, ICASSP 2026; arxiv 2602.13834)

**Tasks:**
1. Implement geometry MLP → A(x) + Robin radiation ζ
2. Train with PDE/BC residuals + audio/probe losses
3. Remove DDSP stabilizer at inference
4. Verify inversion converges on sustained /a/, /i/, /u/

**Acceptance Gate:** Inversion converges on sustained vowels; recovered A(x), ζ stable under ±10% pitch shift and grid-size change

**Effort:** 1 week + 15 GPU-hours

#### Step 14: Independent FDTD Solver (Validation)

**Reference:** Webster-PINN-SVS (independent FDTD evaluation from source paper)

**Tasks:**
1. Implement standalone explicit finite-difference Webster solver
2. Verify solver self-test reproduces reference vowel envelopes
3. Ensure no shared code with training graph (solver independence)
4. Integrate into verification harness

**Acceptance Gate:** Solver self-test reproduces reference vowel envelopes; no shared code with training graph

**Effort:** 2 days + 1 GPU-hour

#### Step 15: A16-B Validation Gate

**Tasks:**
1. Export PINN-inverted geometry to FDTD solver
2. Compute post-render envelope LSD vs reference
3. Enforce proxy-only flag (geometry is proxy, not ground truth)
4. Integrate into bi-weekly verification run

**Acceptance Gate:** Post-render LSD within ±3 dB of reference across vowels, 3 discretization settings → passes V4.0-07

**Effort:** 2 days

#### Step 16: Distillation for Real-Time Inference

**Tasks:**
1. Train lightweight FIR/resonator approximation from waveguide renders
2. Implement distillation loss (waveguide teacher) + control-axis-preserving student constraints
3. Verify student output LSD ≤ 3 dB from teacher across corpus
4. Verify equivalence battery: formant-trajectory, group delay, transient, Zbio-intervention direction, monotonicity Spearman ≥ 0.95

**Acceptance Gate:** Student output LSD ≤ 3 dB from teacher; equivalence battery PASS; RTF ≤ 1.0

**Effort:** 1 week

#### Step 17: Streaming Inference Pipeline

**Reference:** Internal v1.0-Control-Core streaming API (10ms frames)

**Tasks:**
1. Integrate tract renderer into streaming frame API with sample-exact timestamps
2. Implement mode switch (full/light)
3. Verify streaming parity: frame-aligned outputs match offline render bit-identical

**Acceptance Gate:** Streaming parity: frame-aligned outputs match offline render bit-identical

**Effort:** 2 days

#### Step 18: Performance Benchmark

**Tasks:**
1. Benchmark RTF, memory, latency on target GPU + CPU edge profile
2. Write baseline JSON
3. Verify RTF ≤ 1.0 (system hard limit)

**Acceptance Gate:** RTF ≤ 1.0 (System hard limit); record numbers → passes V4.0-06

**Effort:** 1 day

### 3.3 V4.0 Phase Acceptance Gates (L3 Summary)

| Gate | Requirement |
|:---|:---|
| **V4.0-01** | Identity ≥ 0.99/dimension |
| **V4.0-02** | Forbidden leakage < 5 cents |
| **V4.0-03** | Monotonicity (Spearman ≥ 0.95) |
| **V4.0-04** | Envelope ΔLSD ≤ +0.1 dB (median), ≤ +0.3 dB at 95th pct vs v6 |
| **V4.0-05** | 60s stability (zero NaN/clipping/divergence) |
| **V4.0-06** | RTF ≤ 1.0 |
| **V4.0-07** | A16-A post-render validation |
| **V4.0-08** | A10 guardrail clean |
| **V4.0-09** | Distillation equivalence (Mode B ≡ Mode A) |

---
## 4. Developer Workflow: L4 Neural Detail Rendering

This section details the step-by-step workflow for developers working on **Layer 4: Neural Residual Renderer (M6)** — specifically, rendering neural details that bridge the gap between physically correct output and human-like vocalization.

### 4.1 Overview

The L4 layer learns the "humanity gap" — the difference between physically correct (but mechanically clean) output from L3 and actual human vocalization. In v4.0, M6 is upgraded from a deterministic FiLM residual to a **conditional flow-matching sampler** with 8-step Euler integration for real-time inference.

**Core Equation:** y_final = y_dsp + α · Δy, where α = α_max · sigmoid(a), α_max = 0.3

### 4.2 Step-by-Step Workflow

#### Step 1: Flow-Matching Framework Adapter

**Reference:** DiffSinger-RectifiedFlow (openvpi, flows config); CEUR paper15 (8-step RTF<0.02, MOS≈3.76)

**Tasks:**
1. Implement conditional flow matching (CFM) objective
2. Implement 8-step Euler sampling
3. Implement time-conditioned velocity field network (DiT or Conv-Attn blocks)
4. Adapt SVS-conditioning layer (mel→latent) to waveform-residual prediction
5. Implement CMODE in PyTorch

**Acceptance Gate (V4.1-A1):** Reconstruction: 8-step output matches 64-step within perceptual tolerance; RTF < 0.02 at 8 steps

**Effort:** 1 week + 10 GPU-hours

#### Step 2: Band-Limited Residual Targets Pipeline

**Reference:** Internal m6_resnet.py band_targets() — reuse verbatim

**Tasks:**
1. Compute r_i = bandpass(y_real − y_dsp) for the 4 bands
2. Store as flow targets
3. Integrate data-loader with new V4.0 corpus
4. Run alignment audit

**Acceptance Gate:** 41.6k usable pairs have band targets; histogram sanity (energy in-band ≥ 90%)

**Effort:** 2 days

#### Step 3: Zbio Per-Band Conditioning

**Reference:** Internal m6_resnet.py FiLMBlock (keep); v3 §8.4

**Tasks:**
1. Implement per-band subspace routing:
   - Z_expression → R_periodicity
   - Z_airflow → R_noise
   - Z_resonance → R_resonance
   - Z_glottal → R_timing
2. Implement zero-init modulation
3. Run ablation: removing one subspace should degrade that band's loss ≥ 20% without degrading others

**Acceptance Gate:** Ablation: removing one subspace degrades that band's loss ≥ 20% and does not degrade others

**Effort:** 3 days

#### Step 4: A12 Hard Constraint Module

**Reference:** Internal A12 implementation in m6_resnet.py; A13 schedule (roadmap v2.0 §4.4)

**Tasks:**
1. Implement α = α_max · sigmoid(a_raw), α_max = 0.3 (bounded BY CONSTRUCTION)
2. Implement residual-spectrum energy cap in physiologically-plausible bands
3. Implement L_physical floor term (‖y_final − y_dsp‖ bounded)
4. Implement flow-specific constraint (velocity-field boundedness) + spectral-band energy Lagrangian

**Acceptance Gate:** Max ‖α·Δy‖/‖y_dsp‖ < 0.3 across corpus; α tensor in [0, 0.3] per sample; band-energy outside plausible range < 10%

**Effort:** 2 days

#### Step 5: Flow-M6 Training Pipeline

**Reference:** Internal train_m6b.py, m6_discriminator.py (WGAN-GP + spectral norm + Zbio-conditioned bottleneck)

**Tasks:**
1. Wire flow objective + schedule
2. Freeze L1+L3, train flow-M6 with (L_flow + L_band + L_physical + L_adv)
3. Implement cosine LR, grad-clip, checkpoint policy
4. Monitor loss convergence

**Acceptance Gate:** Loss convergence (flow loss ↓ monotonic); no NaN; discriminator train/eval curves healthy

**Effort:** 1 week + 60 GPU-hours

#### Step 6: Discriminator Integration & Adversarial Loop

**Reference:** Internal m6_discriminator.py

**Tasks:**
1. Re-connect discriminator to flow generator
2. Implement adversarial-to-flow rewards (pathwise)
3. Monitor for mode collapse

**Acceptance Gate:** GAN step improves output perceptual distance (no mode collapse)

**Effort:** 2 days

#### Step 7: Perceptual Alignment Losses

**Reference:** CLAP (LAION-AI), HuBERT (fairseq) — frozen checkpoints

**Tasks:**
1. Implement multi-encoder weighting (CLAP + HuBERT)
2. Implement gradient norm balancing (GradNorm-lite pattern)
3. Log embedding cosine distances

**Acceptance Gate:** Embedding cosine distance on validation drops ≥ 15% vs no-perceptual-loss baseline

**Effort:** 3 days

#### Step 8: A13 Weight Schedule

**Reference:** Roadmap v2.0 §4.4 table

**Tasks:**
1. Implement L_physical dominant early (α=1.0, β=0.5, γ=0.0 for 20 epochs)
2. Ramp perceptual/flow weights
3. Implement cosine annealing
4. Verify weight curves match spec; no loss oscillation post-warmup

**Acceptance Gate:** Schedule implementation verified (weight curves match spec); no loss oscillation post-warmup

**Effort:** 1 day

#### Step 9: Anti-Shortcut Verification Battery

**Reference:** Internal verify_m60_anti_shortcut.py (5 tests)

**Tasks:**
1. Implement identity collapse test
2. Implement Zbio sensitivity test
3. Implement residual magnitude test
4. Implement conditional independence test
5. Implement discriminator collapse test
6. Implement A17 stochastic contract (same-seed determinism, causal-observable variance ≈ 0)

**Acceptance Gate:** All 5 anti-shortcut tests PASS; A17 stochastic contract verified

**Effort:** 3 days

#### Step 10: Singing-Domain Scorer

**Tasks:**
1. Implement singing-domain quality scorer
2. Run HIL-02 human-in-the-loop evaluation
3. Correlate scorer with human preferences

**Acceptance Gate:** Scorer correlates with human MOS ≥ 0.8

**Effort:** 1 week

#### Step 11: MOS/A-B Listening Tests

**Tasks:**
1. Design A/B test protocol
2. Recruit listeners
3. Run statistical analysis
4. Compute MOS scores

**Acceptance Gate:** MOS target > 3.5 (on 5-point scale); A/B preference statistically significant (p < 0.05)

**Effort:** 2 weeks (including listener recruitment)

#### Step 12: Band-Energy Audit

**Tasks:**
1. Audit energy distribution across 4 bands
2. Verify no band dominates or collapses
3. Compare against human vocal reference corpus

**Acceptance Gate:** Band energy distribution within ±3 dB of human reference across all bands

**Effort:** 3 days

#### Step 13: Control Regression (Re-run V4.0-01..03)

**Tasks:**
1. Re-run identity, leakage, and monotonicity tests on full pipeline
2. Verify downstream upgrades did not degrade L1/L2

**Acceptance Gate:** All V4.0-01, V4.0-02, V4.0-03 gates still PASS

**Effort:** 2 days

#### Step 14: RTF Benchmark

**Tasks:**
1. Benchmark end-to-end RTF (including flow-matching sampler)
2. Verify real-time feasibility

**Acceptance Gate:** RTF ≤ 1.0 (system hard limit) at 8-step sampling

**Effort:** 1 day

### 4.3 V4.1 Phase Acceptance Gates (L4 Summary)

| Gate | Requirement |
|:---|:---|
| **V4.1-01** | Flow-M6 reconstruction matches 64-step within perceptual tolerance |
| **V4.1-02** | A12 hard constraint satisfied (α ≤ 0.3) |
| **V4.1-03** | Perceptual loss improves embedding distance ≥ 15% |
| **V4.1-04** | Anti-shortcut battery all PASS |
| **V4.1-05** | Singing-domain scorer correlates with human MOS ≥ 0.8 |
| **V4.1-06** | MOS > 3.5; A/B preference statistically significant |
| **V4.1-07** | RTF ≤ 1.0 at 8-step sampling |

### 4.4 Key Design Decisions for L4 Developers

1. **Never override L3 physics:** L4 only adds the "humanity gap." If L4 corrections exceed α_max = 0.3, the architecture by construction prevents it.

2. **Condition on Zbio, not raw audio:** This ensures L4 learns "biology → realism" rather than "DSP artifact → correction."

3. **Band decomposition is mandatory:** The four-band residual decomposition (R_periodicity, R_noise, R_resonance, R_timing) ensures each aspect of human vocalization is modeled separately.

4. **Stochasticity is bounded:** The A17 contract ensures that randomness only affects microtexture, never causal observables (f0, timing, spectral centroid).

5. **Anti-shortcut testing is continuous:** Every training run must pass the 5-test anti-shortcut battery + A17 stochastic contract.

---
## 5. Commercialization Technical Team Composition

Building a commercial product based on DSS (V3/V4) architecture requires a cross-disciplinary team spanning AI research, physical acoustics, music engineering, software engineering, and legal compliance. Below is the basic team composition with core responsibilities.

### 5.1 Core Algorithm & AI R&D Team

This is the "brain" of the team, responsible for model architecture evolution, training, and optimization.

| Role | Core Responsibilities | Key Skills |
|:---|:---|:---|
| **Generative AI Algorithm Engineer** | Develop deep learning models (Flow-Matching, VAE, GAN, Diffusion); responsible for L2 (Biological State Model) and L4 (Neural Residual Renderer) architecture design and training | PyTorch, generative models, variational inference, flow matching, diffusion models |
| **Reinforcement Learning / Alignment Engineer** | Implement RLHF (Reinforcement Learning from Human Feedback) or DPO (Direct Preference Optimization) alignment techniques; ensure AI-generated voice not only sounds realistic but aligns with human aesthetics and instruction control | RLHF, DPO, preference optimization, reward modeling |
| **AI Infrastructure Engineer** | Build distributed training clusters, underlying compute scheduling, and training framework optimization; solve engineering bottlenecks from massive audio data training | Distributed training (DDP/FSDP), GPU cluster management, CUDA optimization, ML infrastructure |
| **ML Systems Engineer** | Optimize inference latency, model quantization (INT8), streaming deployment, edge deployment | TensorRT, ONNX, model distillation, quantization-aware training |

### 5.2 Physical Acoustics & DSP Team

This is the "soul" of the DSS architecture — the core differentiator that separates it from pure black-box AI models.

| Role | Core Responsibilities | Key Skills |
|:---|:---|:---|
| **Computational Acoustics / Physics Modeling Expert** | Master digital waveguide, finite element analysis (FEM), and physics simulation techniques; responsible for L3 (Physics Renderer) development; translate string, wind, and vocal sound production principles into differentiable mathematical models | Waveguide synthesis, FDTD, FEM, PINNs, Kelly-Lochbaum filters, MATLAB/Python |
| **DSP Algorithm Engineer** | Implement audio signal processing algorithms: variational autoencoders (Audio Tokenizer), audio compression and high-fidelity reconstruction; ensure model output audio meets industrial mixing standards | DSP (FFT, filter design, convolution), audio codecs, real-time audio processing, JUCE |
| **Voice Science / Phonetics Expert** | Provide domain expertise on human voice production: glottal source models, vocal tract acoustics, articulatory phonetics; validate biological plausibility of model outputs | Acoustic phonetics, EGG analysis, laryngeal physiology, IPA |

### 5.3 Music Engineering & Data Team

The ceiling of AI models is determined by data. This team is responsible for injecting "musicality" into the model.

| Role | Core Responsibilities | Key Skills |
|:---|:---|:---|
| **Music AI Researcher (Musicologist/AI Researcher)** | Possess professional music theory knowledge; design music evaluation metrics (harmonic coherence, rhythm alignment); incorporate music theory logic into model training (e.g., causal masking, multi-task supervised fine-tuning) | Music theory, music information retrieval (MIR), evaluation metric design, PyTorch |
| **Data Engineer** | Build high-quality "parallel corpus" (precise alignment of real dry vocals and synthetic audio); perform audio cleaning, track separation, metadata annotation (MIDI, lyrics, emotion labels) | Data pipeline engineering, audio processing (Librosa, torchaudio), data annotation tools, SQL/NoSQL |
| **Professional Musician/Producer Consultant** | Participate in blind listening tests (A/B Test) as internal or external consultants; provide subjective listening feedback; guide model aesthetic alignment and parameter tuning | Music production, audio engineering, critical listening, DAW proficiency |
| **Audio Quality Assurance Engineer** | Design and execute comprehensive audio quality test suites; perceptual listening test methodology; automated audio quality metrics | Psychoacoustics, MOS testing methodology, statistical analysis, audio measurement tools |

### 5.4 Product & Software Engineering Team

Responsible for packaging laboratory models into commercial tools usable by developers or creators.

| Role | Core Responsibilities | Key Skills |
|:---|:---|:---|
| **Audio Plugin / DAW Developer** | Familiar with C++/JUCE framework; package trained models into VST3/AU standard audio plugin formats; enable seamless integration into Ableton Live, Logic Pro, and other professional DAWs | C++, JUCE, VST3/AU/AAX plugin development, real-time audio programming |
| **Backend / Full-Stack Engineer** | If product is offered as SaaS or cloud API: develop high-concurrency inference services, streaming transmission, user authentication, and billing systems | Python/Go/Node.js, REST/gRPC APIs, cloud deployment (AWS/GCP), database design |
| **Frontend / Interaction Designer** | Develop intuitive UI interfaces (visualized timelines, parameter control sliders); lower the usage threshold of professional acoustic models; enable ordinary users to control complex physical parameters through natural language or simple operations | React/Vue, WebAudio API, audio UI/UX design, accessibility |
| **DevOps / MLOps Engineer** | Manage CI/CD pipelines for ML models; experiment tracking; model versioning; production monitoring and alerting | Docker, Kubernetes, MLflow/W&B, CI/CD (GitHub Actions/Jenkins), monitoring |

### 5.5 Compliance & Legal Team

The commercial red line in AI music generation — indispensable.

| Role | Core Responsibilities | Key Skills |
|:---|:---|:---|
| **Copyright & Legal Expert** | Resolve training data copyright compliance; design copyright attribution agreements for generated content; prevent infringement risk | Intellectual property law, copyright licensing, music publishing rights, contract law |
| **AI Safety & Compliance Specialist** | Integrate audio watermarking technology (e.g., SynthID invisible watermark); prevent AI-generated voices from being used for deepfake or other illegal purposes; ensure product complies with national generative AI filing and regulatory requirements | AI safety, digital watermarking, deepfake detection, regulatory compliance (EU AI Act, China generative AI regulations) |
| **Ethics Review Board** | Establish ethical guidelines for AI voice generation; review use cases for potential misuse; develop responsible AI usage policies | AI ethics, responsible AI frameworks, policy analysis |

### 5.6 Team Size Estimation by Phase

| Phase | Team Size | Focus |
|:---|:---|:---|
| **MVP (Months 1-6)** | 8-12 people | Core AI + DSP + 1 product engineer |
| **Beta (Months 7-12)** | 15-20 people | Add music data team + plugin dev + compliance |
| **Commercial Launch (Months 13-18)** | 25-35 people | Full team with marketing, sales, support |
| **Scale (Months 19+)** | 40-60 people | Regional teams, additional instrument domains, enterprise features |

---

## 6. Differentiation and Competitive Barrier Analysis

### 6.1 Competitive Landscape

The current AI music赛道 can be categorized into three major camps:

| Camp | Representative Products | Technical Approach | Core Strength | Core Weakness |
|:---|:---|:---|:---|:---|
| **Text-to-Audio Generation** | Suno, Udio, Hailuo Music (海绵音乐) | Transformer/diffusion "black box" end-to-end generation | Zero threshold (Text-to-Audio), strong creative divergence, suitable for quick Demo or short video scoring | "Blind box" effect — users cannot finely edit generated melody/timbre; lack of understanding of physical sound production mechanisms; long audio suffers from acoustic artifacts |
| **Open-Source Voice Conversion** | RVC (Retrieval-based Voice Conversion) | VITS-based retrieval voice conversion | Extremely active community, high-fidelity voice cloning with few samples, low-latency real-time voice conversion, popular among streamers and fan creators | Lacks "musicality" and "expressiveness";本质 is "skin swapping" — cannot change singing technique, emotional expression, or physical resonance; if original lacks vibrato, RVC cannot generate it |
| **Professional AI Singing Synthesis** | Synthesizer V (SV) by Dreamtonics | Concatenation synthesis + DNN, combined with manually annotated phoneme library | Current commercial singing synthesis ceiling; extremely high naturalness; supports cross-language singing; mature DAW plugin ecosystem and large professional user base | Extremely heavy data and labor dependency; requires professional singers for massive recording + extensive manual tuning; high cost to expand to new timbres or instruments |

### 6.2 DSS Differentiation Strategy

DSS architecture's commercial positioning should be: **"Next-Generation Professional AI Instrument and Physical Acoustics Engine."** It does not pursue one-click song generation, but instead aims to become the sharpest scalpel in professional creators' hands — providing **physics-intuitive control, cross-instrument generalization, and extreme acoustic realism.**

| Dimension | DSS Approach | Competitor Approach | DSS Advantage |
|:---|:---|:---|:---|
| **Control Paradigm** | Top-down: from music theory to physics (L1 causal controller → L3 waveguide) | Bottom-up: black-box generation or source audio conversion | Precise, interpretable control over every vocal parameter |
| **Physical Basis** | Differentiable physics engine (Kelly-Lochbaum waveguide + LF source) | No physical model (pure neural) or simplistic formant filter | Physically plausible output that obeys acoustic laws |
| **Human Realism** | Neural residual (L4) learns the "humanity gap" from biological state | End-to-end neural (sacrifices control) or none | Best of both worlds: controllability + human-like texture |
| **Extensibility** | "One engine,万物发声" — add new instruments by adjusting L3 physics params + lightweight L4 residual | Recreate entire model per timbre/instrument | Exponentially lower cost to expand instrument library |
| **Interpretability** | Every parameter maps to a physical/biological mechanism | Black box | Debuggable, auditable, compliant — critical for professional adoption |

### 6.3 Competitive Moats (Barriers to Entry)

If the DSS architecture is commercialized, its true moat lies not in algorithms alone, but in **"the depth of cross-disciplinary fusion":**

#### Moat 1: Physical Acoustics Modeling Barrier (The Physics Moat)

Pure AI teams (like Suno) excel at "alchemy" (model training) but severely lack experts in computational acoustics, digital waveguides, and physics-informed neural operators (PINNs). DSS places the L3 physics engine as the foundation, meaning competitors cannot simply "stack compute" or "scale parameters" to replicate this **physically-grounded fundamental realism**.

#### Moat 2: Causal Decoupling for Extreme Controllability (The Controllability Moat)

Through L1 (causal controller) and L2 (biological state model), DSS achieves "single ownership" (causal independence) between parameters. This means users can independently adjust "vocal fold tension" without affecting "vocal tract shape." This **interpretable, decoupled fine-grained control** is a刚需 for professional music producers and game audio designers — and is fundamentally unavailable in current black-box large models.

#### Moat 3: Extremely Low Marginal Expansion Cost (The Scalability Moat)

Traditional AI singing engines require re-recording and re-training for each new timbre. In DSS architecture, adding a new instrument (e.g., erhu or synthesizer) only requires adjusting L3 physics parameters and training a lightweight L4 residual network. This **"one engine, all sounds"** architecture makes the commercial expansion cost for new sound sources decrease exponentially.

#### Moat 4: Seamless Integration into Professional Workflows (The Workflow Moat)

Commercialization is not just about selling models — it's about selling workflows. DSS's modular design is naturally suited for packaging as VST3/AU plugins or cloud APIs. Once professional creators habituate to "performing" AI through DSS's causal parameter panel, this **deep DAW interaction habit** creates extremely high user switching costs.

#### Moat 5: Causal Verification Framework (The Verifiability Moat)

DSS's unique causal contract verifier continuously asserts the causal contract across every layer upgrade. This is a test artifact, not a network — it can never be trained to "pass" itself. This **mathematically verifiable causality** is unprecedented in the industry and provides:
- Regulatory compliance assurance (auditable AI decisions)
- Debugging capability (trace artifacts to specific parameters)
- Trust foundation for professional adoption

### 6.4 Summary

In the current AI music battle:
- **Suno** wins on "breadth" and "ease of use"
- **RVC** wins on "open source" and "cloning"
- **Synthesizer V** wins on "professional vocal" extreme refinement

**DSS architecture's commercial positioning:** "Next-generation professional AI instrument and physical acoustics engine." It does not pursue one-click song generation, but instead commits to becoming the sharpest scalpel in professional creators' hands — providing **physics-intuitive control, cross-instrument generalization, and extreme acoustic realism.** This is a barrier that pure data-driven large models cannot cross in the next 3-5 years.

---
## 7. MATLAB Suitability Analysis

This section analyzes which components of the DSS architecture are suitable for prototyping and simulation using MATLAB/Simulink, versus which should be implemented in PyTorch for end-to-end differentiable training.

### 7.1 Decision Framework: MATLAB vs. PyTorch

| Criterion | Use MATLAB/Simulink | Use PyTorch |
|:---|:---|:---|
| **Primary Goal** | Mathematical verification, algorithm prototyping, physics validation | End-to-end training, differentiable rendering, production inference |
| **Differentiability** | Not required (offline analysis) | Required (gradient-based optimization) |
| **Speed** | Slow iteration, high accuracy | Fast iteration, GPU-accelerated |
| **Team Skill** | Signal processing / controls engineers | ML / DL engineers |
| **Output** | Verification reports, reference data, validated models | Trained weights, inference APIs, plugins |

**Guiding Principle:** Use MATLAB for **physics verification and algorithm prototyping** where mathematical rigor and visualization are paramount. Use PyTorch for **training and inference** where differentiability and GPU acceleration are required. Bridge the two via data exchange (CSV/HDF5) or ONNX export.

### 7.2 Components Suitable for MATLAB

#### 7.2.1 L3 Physics Renderer — Waveguide & Acoustic Simulation

**Highly Suitable for MATLAB:**

| Sub-Component | MATLAB Advantage | Recommended Toolboxes |
|:---|:---|:---|
| **Kelly-Lochbaum Waveguide** | Signal Processing Toolbox provides built-in delay lines, scattering junctions, and filter structures; Simulink provides visual block-diagram modeling of waveguide networks | Signal Processing Toolbox, Wavelet Toolbox, Simulink |
| **FDTD Solver Validation** | PDE Toolbox for finite difference/element methods; excellent visualization of wave propagation; built-in stability analysis (CFL condition verification) | PDE Toolbox, Signal Processing Toolbox |
| **B-Spline Tract Parameterization** | Curve Fitting Toolbox for B-spline interpolation; optimization toolbox for control point optimization | Curve Fitting Toolbox, Optimization Toolbox |
| **Nasal Coupling Modeling** | Simulink for multi-port network simulation; acoustic circuit modeling | Simulink, Acoustics Toolbox (if available) |
| **LF Glottal Model Verification** | Simscape for physical system modeling; verification of glottal flow waveforms against analytical solutions | Simscape, Signal Processing Toolbox |
| **Damping & Loss Modeling** | System Identification Toolbox for identifying loss parameters from measured data; optimization for parameter fitting | System Identification Toolbox, Optimization Toolbox |

**MATLAB Workflow Example:**
```
1. Define vocal tract geometry (measured from MRI/ultrasound)
2. Build Kelly-Lochbaum waveguide in Simulink
3. Apply LF glottal excitation
4. Sweep control parameters (tension, airflow, etc.)
5. Record output waveform and compute spectral features
6. Compare with PyTorch implementation (should match within numerical tolerance)
7. Use results as reference data for PyTorch training validation
```

#### 7.2.2 L2 Bio Latent Space — Physiology Modeling

**Suitable for MATLAB:**

| Sub-Component | MATLAB Advantage | Recommended Toolboxes |
|:---|:---|:---|
| **KAN Operator Prototyping** | Symbolic math (Symbolic Math Toolbox) for verifying Kolmogorov-Arnold representation; numerical verification before PyTorch implementation | Symbolic Math Toolbox, Optimization Toolbox |
| **EGG Signal Processing** | Built-in ECG/EGG analysis functions; closure quotient estimation; voice quality measures | Signal Processing Toolbox, BioSemi Toolbox |
| **Physiological Data Analysis** | Statistical analysis of AVID dataset; correlation analysis between EGG features and Zbio dimensions | Statistics and Machine Learning Toolbox |
| **Zbio Subspace Analysis** | PCA/ICA visualization; subspace geometry exploration; manifold learning | Statistics Toolbox, Deep Learning Toolbox |

#### 7.2.3 System-Level Simulation & Verification

**Highly Suitable for MATLAB:**

| Sub-Component | MATLAB Advantage | Recommended Toolboxes |
|:---|:---|:---|
| **End-to-End System Simulation** | Simulink for modeling the complete L1→L2→L3→L4 pipeline; real-time simulation; hardware-in-the-loop testing | Simulink, Real-Time Workshop |
| **Causal Verification** | Formal verification of causal constraints; Jacobian computation and analysis; monotonicity proofs | Symbolic Math Toolbox, Control System Toolbox |
| **Stability Analysis** | Lyapunov stability analysis; bifurcation analysis; parameter space exploration | Control System Toolbox, Phase Plane Toolbox |
| **Perceptual Modeling** | Psychoacoustic models (masking curves, critical bands); loudness perception models | Signal Processing Toolbox, Audio Toolbox |
| **Benchmarking & Testing** | Automated test harnesses; statistical comparison of multiple model variants; report generation | Test Framework, Report Generator |

### 7.3 Components NOT Suitable for MATLAB

| Component | Why Not MATLAB | Recommended Alternative |
|:---|:---|:---|
| **L4 Flow-Matching Residual** | Requires GPU acceleration, automatic differentiation, and large-scale distributed training — PyTorch's ecosystem is vastly superior | PyTorch + Lightning |
| **L1 Causal Controller Training** | Large-scale gradient-based optimization on audio data; requires GPU and distributed training | PyTorch + FSDP |
| **Data Pipeline** | Large-scale audio data processing, streaming, augmentation — Python ecosystem (Librosa, Torchaudio) is unmatched | Python + PyTorch DataLoaders |
| **GAN Discriminator Training** | Adversarial training stability, gradient penalty implementation — PyTorch has mature implementations | PyTorch |
| **Production Inference** | Low-latency real-time inference, plugin deployment, cloud API — Python/C++ ecosystem | PyTorch JIT/TorchScript + C++ |
| **Web/Cloud Frontend** | React/Vue web applications, DAW plugin UIs | JavaScript/TypeScript + WebAudio |

### 7.4 Recommended MATLAB Toolboxes

| Toolbox | Purpose in DSS Project | Priority |
|:---|:---|:---|
| **Signal Processing Toolbox** | Waveguide simulation, filter design, spectral analysis | Critical |
| **Simulink** | System-level modeling, visual block diagrams, real-time simulation | Critical |
| **Optimization Toolbox** | Parameter fitting, tract calibration, hyperparameter optimization | High |
| **PDE Toolbox** | FDTD solver implementation, wave equation solving | High |
| **Curve Fitting Toolbox** | B-spline interpolation, geometry fitting | High |
| **Symbolic Math Toolbox** | KAN operator verification, analytical derivation | Medium |
| **Statistics and Machine Learning Toolbox** | Data analysis, statistical testing, A/B test analysis | Medium |
| **System Identification Toolbox** | Identifying physical parameters from measured data | Medium |
| **Audio Toolbox** | Audio file I/O, basic audio effects, spectral analysis | Low (Python sufficient) |
| **Deep Learning Toolbox** | Prototyping neural networks before PyTorch port | Low (PyTorch preferred) |

### 7.5 Integration Strategy: MATLAB ↔ PyTorch

**Data Exchange Protocol:**
```
MATLAB (Verification)          PyTorch (Training/Inference)
        |                                   |
        v                                   v
   Generate reference data    <---->    HDF5/CSV/NPY files
   Validate physics            <---->    Compare outputs
   Explore parameter space     <---->    Log metrics
   Produce verification report <---->    Git version control
```

**Recommended Workflow:**
1. **Phase 1 (Research):** Prototype physics models in MATLAB/Simulink for mathematical verification
2. **Phase 2 (Implementation):** Port verified models to PyTorch with differentiable implementations
3. **Phase 3 (Validation):** Run MATLAB reference simulations in parallel with PyTorch outputs to ensure numerical consistency
4. **Phase 4 (Production):** Use PyTorch for all training and inference; use MATLAB only for periodic physics verification and new instrument prototyping

**Bridge Tools:**
- **MATLAB Compiler SDK:** Export MATLAB functions as Python-callable libraries
- **ONNX Runtime:** Export PyTorch models to ONNX for MATLAB inference
- **HDF5:** Shared file format for large-scale audio data exchange
- **gRPC:** For real-time MATLAB↔PyTorch communication in hardware-in-the-loop setups

### 7.6 Summary: MATLAB's Role in DSS

| Role | Description | Frequency |
|:---|:---|:---|
| **Physics Verification Lab** | Validate that PyTorch implementations match analytical solutions | Per component, before integration |
| **Algorithm Prototyping** | Rapid exploration of new physics models before PyTorch implementation | When exploring new instruments/voice types |
| **Safety-Critical Verification** | Formal verification of stability, causality, and physical constraints | Continuous integration gate |
| **Cross-Validation** | Independent solver (MATLAB) vs. training graph (PyTorch) — A16-A requirement | Every major release |
| **Education & Documentation** | Creating interactive tutorials and visualizations for team onboarding | As needed |

**Key Takeaway:** MATLAB is not a replacement for PyTorch in the DSS project — it is a **complementary verification and prototyping tool**. The A16-A axiom (Solver Independence) actually mandates having an independent solver, and MATLAB's superior numerical computing ecosystem makes it the natural choice for this role. The ideal workflow is: **MATLAB for verification + PyTorch for training/inference**, with rigorous cross-validation between the two.

---

## Appendix A: Key References and Resources

### A.1 Core Papers

| Paper | Relevance |
|:---|:---|
| Liljencrants & Fant (1972) | LF glottal source model |
| Kelly & Lochbaum (1962) | Waveguide vocal tract model |
| Raissi et al. (2019) | Physics-Informed Neural Networks (PINNs) |
| Liu et al. (2024) | KAN: Kolmogorov-Arnold Networks |
| Lipman et al. (2023) | Flow Matching for Generative Modeling |
| Chen et al. (2023) | Rectified Flow |
| Engel et al. (2020) | DDSP: Differentially Parametric Synthesis |
| Harish et al. (2024) | VocalTrax: Differentiable Articulatory Synthesis |
| Wang et al. (2022) | CLAP: Contrastive Language-Audio Pretraining |
| Chen et al. (2022) | HuBERT/WaveLM |

### A.2 Open Source References

| Resource | URL | Usage |
|:---|:---|:---|
| VocalTrax | GitHub (open-source) | Waveguide implementation reference |
| DiffSinger | GitHub (open-source) | Flow matching for SVS |
| PyTorch | pytorch.org | Deep learning framework |
| JUCE | juce.com | Audio plugin development |
| AVID Dataset | Internal / available upon request | EGG-supervised training data |

### A.3 Dataset References

| Dataset | Description | Size |
|:---|:---|:---|
| AVID | Affective Voice Interaction Database with EGG | 19 speakers, 4.28 GB, 5M utterances |
| OpenSinger | Multi-singer singing corpus | 50+ singers |
| Opencpop | Mandarin pop singing corpus | 10+ singers |
| SV Singing Database | Dreamtonics proprietary | Proprietary |

---

## Appendix B: Glossary

| Term | Definition |
|:---|:---|
| **DSS** | Causal Biological Singing System |
| **L1** | Layer 1: Causal Controller (M3.2) |
| **L2** | Layer 2: Biological Latent Space (M5) |
| **L3** | Layer 3: Physics Renderer (DSS Engine) |
| **L4** | Layer 4: Neural Residual Renderer (M6) |
| **Zbio** | Structured biological latent space (4x8D = 32D) |
| **CGA** | Causal Graph Adapter |
| **FiLM** | Feature-wise Linear Modulation |
| **KAN** | Kolmogorov-Arnold Networks |
| **PINN** | Physics-Informed Neural Network |
| **FDTD** | Finite-Difference Time-Domain |
| **LF Model** | Liljencrants-Fant glottal source model |
| **CEP** | Control Engine Protocol (internal) |
| **RTF** | Real-Time Factor (ratio of processing time to audio time) |
| **MOS** | Mean Opinion Score (subjective quality measurement) |
| **A/B Test** | Paired comparison test for perceptual evaluation |
| **DAW** | Digital Audio Workstation |
| **VST3/AU** | Standard audio plugin formats |
| **AdaLN** | Adaptive Layer Normalization |
| **TCN** | Temporal Convolutional Network |
| **GRU** | Gated Recurrent Unit |
| **ELBO** | Evidence Lower Bound |
| **KL** | Kullback-Leibler divergence |
| **F0** | Fundamental frequency |
| **Formant** | Resonant frequency peaks of vocal tract |
| **Spectrogram** | Visual representation of spectrum of signals over time |
| **STFT** | Short-Time Fourier Transform |
| **MFCC** | Mel-Frequency Cepstral Coefficients |
| **EGG** | Electroglottography |
| **CFL** | Courant-Friedrichs-Lewy condition (stability criterion) |
| **B-spline** | Basis spline (smooth curve parameterization) |
| **DiT** | Diffusion Transformer (architecture) |
| **CLAP** | Contrastive Language-Audio Pretraining |
| **HuBERT** | Hidden-Unit BERT (self-supervised speech representation) |

---

*Document Version: 1.0*
*Last Updated: 2026-09-13*
*Based on: docs/architecture/DSS_Architecture_v3.0.md, DSS_Architecture_v4.0_Plan.md, DSS_Architecture_v4.0_Execution_WBS.md*

---

## 8. Current Architecture State addendum (2026-10-30)

*Added by the 2026-10-30 alignment pass. Sections 1–7 above are the historical V3.0/V4.0 reference; this addendum states what the architecture actually is at HEAD `97a0509` and where each piece is documented. In any conflict, the authorities listed in the currency note at the top win over this summary, and executable gates + evidence JSONs win over everything.*

### 8.1 The shipping main path (unchanged in shape since V4.2-C1, 2026-09-18)

```
phoneme timeline (PHN_DIM = 58) ──► L1 frozen 6-D controls (v6 engine, dss_model_v6.py)
        │                                   │
        ▼ (Route-B planner, B-b)            ▼
   tract geometry (19-node B-spline, D6 frozen / D7 locked)
        │  GeometryAdapter (contract: always 19-node → 44-seg)
        ▼
   L2 M5 BioLatentVAE (Zbio 32-D, frozen ckpt 7fbbc64d3ae38b54)
        ▼
   L3 physical renderer: frozen DirectControlMap + v6 LF glottal source
        + Kelly–Lochbaum 44-seg waveguide (+ P3-H1 constriction event_source)
        ▼  y_dsp
   L4 flow-M6 bounded residual:  y_final = y_dsp + α·v,  α ∈ [0, 0.3] (A12 hard bound)
```

- Joint compute graph: `joint_graph_v42.py` (gate suite 28/28, fully closed 2026-09-18); report `docs/reports/DSS_V4.2-C1_Joint_Graph_Report.md`.
- Stage-2 seams hard-locked: `PHN_DIM = 58`; the only permitted Stage-2 edit is the conditioning seam at `m6_flowmatch.py:334`.
- Identity: D-YUE-01 (2026-10-09) — Cantonese (`yue`) primary; `dss_runtime.py` ↔ `cpp/runtime_contract.h` mirrored; 7 vowel anchors from `yue_identity.py` → `data_pipeline/yue_identity_registry.json` (authority `polyu_clc_reference_yue_v1`).

### 8.2 What the frozen boundaries are (do not re-litigate)

Renderer FROZEN (2026-10-10, What/How adoption) · KAN track closed (`arith_u` + clamp [−6, −0.9]) · geometry 19→44 no-DOF-expansion (owner ruling 2026-10-10) · D1–D7 localization ledger TERMINAL · A12 α ≤ 0.3 · V4.2-C2 no-phoneme GPU route SUSPENDED · M6B GAN TERMINATED · B-b-04 Stage-2 corpus TERMINATED (re-targeted to real geometry) · EP-15 FINAL NO-GO preserved (Perception sole blocker).

### 8.3 The active arc: DR-2 constrained learning + Cantonese stop acceptance (2026-10-24..30)

- **Governing spec:** `docs/design/DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md` (evolved to v2.5) with five governance principles now in the master record v2.5 (`docs/architecture/DSS_Decision_Record_and_Complete_Experiment_Specification_v2.5_20261026.md`): composite-hypothesis decomposition, aggregated-metric decomposition, mandatory parallel paths, architecture-level fallback, and evaluation-instrument coverage completeness (§5.13).
- **Research tracks (parallel, not on the inference path):** Path A (pre-trained DiffSinger) GO; hybrid instrument HYB_GO 4/7 real chars (ruling DR-2-HYB-001 — finals-only ceiling registered as the blocker); trained v1.1 harmonic+noise shaper still 0/7 on consonant frames → registered coverage gap (turbulence/noise source); harmonic-amplitude ablation NOT PASSED (§6.10.4 fallback engaged).
- **Stop acceptance (the perceptual gate for consonants):** protocol v0.2 FROZEN (`docs/design/DSS_Stop_Perception_Acceptance_v02_Frozen_2026-10-26.md`) + methodology freeze M1–M6; M4 stop posture = rendering-path parameter (ruling CR-2026-10-26-002; primitives in a44 space). Results at 2026-10-30: formal sets B1f/B2f **dual 42/60 = 0.700 L3_PASS**, principal option A (freeze + deploy 164 trials); HEAD carries compromise per-place burst bands with **A8_FAIL_BLOCKING + PolyU 3/6** — band×posture joint dependence discovered; open decision = human listening. ASR free transcription is a registered instrument limitation (domain gap, 0/6 over 54 conditions × 4 source models).
- **Composite CI:** `run_all_gates.py` (7 gates); verdict parsing fixed 2026-10-30 — honest HEAD composite = GATES_FAIL (3/5). Gate criteria: `VERIFICATION_CRITERIA_INDEX.md` §28.

### 8.4 TOC/body numbering note

The TOC above lists "1.7 V4.0 Upgrades Overview / 1.8 V4.0 Layer-by-Layer Upgrades", but the body's §1.7/1.8 are Layer 3/Layer 4 — the body numbering is shifted +1 relative to the TOC. Left as-is (historical document; the TOC mismatch is recorded here rather than silently renumbered).
