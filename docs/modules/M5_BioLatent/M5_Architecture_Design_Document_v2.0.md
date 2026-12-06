# M5 Architecture Design Document — Bio-Latent-VAE v2 (Final)

## 1. Executive Summary

The M5 Architecture Design Document outlines the finalized specification for the Bio-Latent-VAE v2 module, a critical component within the broader Digital Singing Synthesis (DSS) project. M5 serves as the foundational bridge between the Causal Controller (M3.2) and the downstream Physics Renderer. Its primary function is to map high-level, abstract control parameters into a structured biological latent space, denoted as Zbio.

In the context of the DSS pipeline, M5 answers a fundamental physiological question: "What biological state produced this control?" By translating discrete control signals into continuous, biologically plausible trajectories, M5 ensures that the synthesized vocal output is not merely a mathematical approximation of sound, but a physically grounded simulation of human vocal production. This document represents the final, comprehensive iteration of the M5 design, having rigorously integrated extensive third-party review feedback to enhance robustness, interpretability, and causal consistency.

## 2. Problem Statement

The development of the DSS pipeline has successfully addressed the macro-level control of vocal synthesis. Specifically, Module M3.2 (the Causal Controller) has effectively solved the problem of "who controls what" by establishing a rigorous causal graph of vocal parameter ownership. However, a critical gap remains in the translation of these control parameters into acoustic reality.

When control parameters are fed directly into a physics-based or DSP renderer, the resulting output often exhibits a "perfect physical parameters but robotic output" failure mode. The synthesized voice lacks the micro-fluctuations, non-linear transitions, and expressive nuances inherent to human vocalization. To resolve this, a biological intermediate layer is strictly required between the abstract control parameters and the acoustic rendering engine.

Without the M5 module, the system relies entirely on the subsequent Neural Residual Renderer (M6) to compensate for this lack of biological realism. This creates a catastrophic failure mode: M6 is forced to learn a mapping from "DSP artifact → correction" rather than its intended function of "biological state → realism." By forcing M6 to fix fundamental physical inaccuracies, the residual network becomes an overcompensating equalizer rather than an expressive enhancer. M5 eliminates this bottleneck by providing a rich, structured biological context that grounds the entire synthesis pipeline.

## 3. Design Philosophy

The architectural decisions governing M5 are rooted in a strict adherence to physiological reality over pure statistical modeling. The core tenets of the Bio-Latent-VAE v2 design philosophy are as follows:

**Zbio is a Structured Biological State Model:** Zbio is explicitly NOT designed as a simple compression bottleneck, an autoencoder latent space, or a temporal smoothing filter. It is a highly structured representation of human vocal tract physiology. Every dimension within Zbio is intended to correspond to a specific, interpretable biological mechanism.

**Physics First, Neural Refinement Second:** The model operates on the principle that biological constraints must precede neural generation. The latent space is bounded by physical plausibility, ensuring that the model cannot generate states that violate the laws of human phonation. Neural networks are utilized to refine and interpolate within these physical bounds, not to bypass them.

**Style Conditioning Modulates Trajectories:** Expressive style and speaker identity do not merely apply a post-hoc filter to the generated waveform. Instead, style conditioning fundamentally alters the biological trajectories within Zbio. A "belting" style and a "falsetto" style at the exact same fundamental frequency (f0) and tension level will produce distinctly different glottal closure patterns and airflow dynamics.

**Interpretability and Causal Constraint:** Zbio must remain interpretable and causally constrained. The latent variables must not collapse into entangled, uninterpretable representations. Furthermore, the causal structure established by M3.2 must be strictly respected within M5, ensuring that forbidden physiological transitions remain impossible.

## 4. Architecture Overview

The M5 module operates as a central transformation node within the DSS pipeline. The comprehensive data flow is structured as follows:

User Input → Causal Controller (M3.2) → Causal Graph → Bio-Latent-VAE (Zbio) → Physics Renderer (DSS) → Neural Residual Renderer (M6) → Human-like Vocal Output

A critical feedback mechanism is also integrated to ensure the latent space remains grounded in reality. Real vocal data is processed through a Bio-Encoder, which maps the acoustic and physiological ground truth directly into the Zbio space. This feedback loop ensures that the structured latent space does not drift into theoretical abstraction but remains tethered to observable human vocal behavior.

## 5. Module 1: Conditioning Block (Style & Speaker Injection)

The Conditioning Block is responsible for injecting high-level expressive and identity information into the biological trajectory generation process. This module comprises three primary components:

**Style Embedding:** A learnable vector that encapsulates singer identity and specific singing styles (e.g., Belting, Falsetto, Operatic, Breath). This embedding captures the complex, multi-dimensional nature of vocal expression.

**Speaker ID:** A discrete or continuous identifier that accounts for the anatomical and physiological differences between individual speakers, such as vocal fold mass and vocal tract length.

**AdaLN (Adaptive Layer Normalization):** Style and speaker information are injected into the temporal encoder via Adaptive Layer Normalization. The style embedding modulates the hidden features through learned scale and shift parameters, dynamically altering the activation distribution of the network.

🔹 **[Review Integration]** A critical design choice, elevated based on third-party review, is the placement of style injection. Style is injected BOTH before AND inside the temporal encoder, rather than solely at the output stage. The rationale is that biological behavior changes the trajectory itself—altering transition speeds, vibrato stability, and onset behavior—not just the final acoustic state. For example, given the same f0=440Hz and tension=0.5, different styles will produce fundamentally different glottal closure and airflow patterns. Injecting style early in the temporal encoding process ensures these trajectory-level differences are captured.

## 6. Module 2: Temporal Encoder

The Temporal Encoder translates the sequence of high-level control parameters into a rich, time-aware hidden representation.

**Input Representation:** The encoder receives a 6D control parameter sequence over a sliding window (e.g., t-5 to t+5). The six dimensions are: f0 (fundamental frequency), tension, airflow, larynx height, omega (vibrato rate), and attack.

**Hybrid Architecture:** The encoder utilizes a Causal TCN + GRU hybrid architecture to capture multi-scale temporal dependencies:

- **Causal TCN (Temporal Convolutional Network):** Captures local periodicities and micro-structures, such as vibrato and tremolo, using dilated causal convolutions.
- **GRU (Gated Recurrent Unit):** Captures medium-term dependencies, such as phrase transitions and dynamic shaping over several seconds.
- **Causal Transformer:** For sequences exceeding 10 seconds, a causal attention mechanism captures long-term phrasing and structural coherence.

Style injection via AdaLN is applied between the layers of this temporal encoder, ensuring that the stylistic modulation influences the temporal dynamics at every level of abstraction. The final output is a hidden representation `h`, which serves as the input for the latent space projection.

## 7. Module 3: Structured Latent Space (Zbio)

The Structured Latent Space is the core innovation of the Bio-Latent-VAE v2.

**Dimensionality:** The total dimension of Zbio is 32D (configurable between 16D and 64D depending on computational constraints and dataset complexity).

🔹 **[Review Integration]** CRITICAL STRUCTURAL CONSTRAINT: Zbio is GROUPED, not a single undifferentiated vector. Based on extensive review feedback regarding latent disentanglement, the 32 dimensions are strictly partitioned into four groups of 8D each, corresponding to distinct physiological subsystems:

| Group | Dimensions | Physiological Subsystem | Predicts |
|-------|-----------|------------------------|----------|
| Z_glottal | 8D | Glottal source properties | Closure quotient, collision strength |
| Z_airflow | 8D | Respiratory dynamics | Breathiness, turbulence intensity |
| Z_resonance | 8D | Vocal tract configuration | Formant behavior, spectral tilt |
| Z_expression | 8D | Expressive variation | Vibrato stability, micro-jitter, shimmer |

**Reparameterization:** The standard VAE reparameterization trick is utilized: z = mu + eps * std, where eps is sampled from a standard normal distribution.

**KL Divergence:** The KL divergence loss, D_KL(q(z|x) || p(z)), is mandatory, not optional. This ensures the latent space remains continuous, smooth, and interpolatable.

This strict grouping prevents Zbio from becoming a "hidden shortcut representation" where the model memorizes acoustic features without learning the underlying biological mechanics.

## 8. Module 4: Triple-Head Decoder

🔹 **[Review Integration]** The decoder architecture has been expanded from a dual-head to a triple-head configuration based on third-party review recommendations. The addition of Head C ensures that the latent space is acoustically grounded.

### Head A: Refined DSP Parameters

- **Input:** Zbio concatenated with the style embedding.
- **Output:** 6D refined control parameters (enhanced, biologically plausible versions of the original controls).
- **Purpose:** Ensures the model can reconstruct and refine the control trajectory within physiological bounds.

### Head B: Biological Auxiliary States

- **Input:** Zbio + style.
- **Output:** Interpretable biological variables (Glottal closure quotient, Collision strength, Turbulence intensity, Vocal tract posture).
- **Purpose:** Provides explicit, measurable biological states that can be fed into the Physics Renderer.

### Head C: Acoustic Reconstruction (NEW)

- **Input:** Zbio + style.
- **Output:** Acoustic features that Zbio should be able to explain (Spectral tilt, H1-H2 difference, CPP [Cepstral Peak Prominence], Jitter, Shimmer).
- **Rationale:** Biological state leads to physical mechanism, which leads to audio. Zbio must be capable of explaining acoustic outcomes, not just control parameters. This head acts as an acoustic regularizer, preventing the latent space from drifting into biologically valid but acoustically silent regions.

## 9. Complete Architecture Diagram

```
[User Input]
      │
      ▼
[Causal Controller (M3.2)] ──────► [Causal Graph (Adjacency Matrix A)]
      │                                     │
      ▼                                     │
[6D Control Sequence]                       │
      │                                     │
      ▼                                     │
[Conditioning Block] ◄── [Style/Speaker]    │
      │                                     │
      ▼                                     │
[Temporal Encoder (TCN+GRU+Transformer)]    │
      │ (AdaLN Style Injection)             │
      ▼                                     │
[Latent Projection] ────────────────────────┘
      │ (Causal Consistency Loss L_causal)
      ▼
[Structured Zbio (32D)]
      ├── Z_glottal (8D)
      ├── Z_airflow (8D)
      ├── Z_resonance (8D)
      └── Z_expression (8D)
      │
      ├──► [Head A: Refined DSP Params (6D)]
      ├──► [Head B: Bio Auxiliary States (4D)]
      └──► [Head C: Acoustic Reconstruction (5D)]
      │
      ▼
[Physics Renderer (DSS)] ──► [Neural Residual Renderer (M6)]
      │
      ▼
[Human-like Vocal Output]

[Real Vocal Data] ──► [Bio-Encoder] ──► [Zbio Grounding Feedback]
```

## 10. Loss Function Design

The training objective is a multi-component loss function designed to balance reconstruction, biological plausibility, and causal consistency.

**Total Loss = L_recon + β·L_KL + λ_aux·L_aux + λ_smooth·L_smooth + λ_bio·L_bio + λ_causal·L_causal**

### L_recon (Reconstruction Loss)

Mean Squared Error (MSE) between the input 6D controls and the Head A output. This ensures the model can accurately reconstruct the control trajectory.

### L_KL (KL Divergence)

D_KL(q(z|x) || p(z)) where p(z) = N(0, I). This forces Zbio to be a continuous, interpolatable latent space, enabling smooth style interpolation and controlled generation.

### L_aux (Biological Auxiliary Loss)

MSE between Head B output and available biological ground truth (e.g., EGG-derived closure quotient). If no biological ground truth is available, physics-based soft constraints are applied (e.g., when tension is high, closure quotient should not be zero).

### L_smooth (Physical Smoothness Loss)

Penalizes unnatural motion by computing the first derivative (velocity) and second derivative (acceleration/jerk). Crucially, this loss does NOT over-penalize controlled oscillations; vibrato is recognized as a physiological signal, not noise. Only non-physiological discontinuities are penalized.

### L_bio (Biological Dynamics Loss) — 🔹 [Review Integration]

Separated from L_smooth to explicitly encourage natural biological oscillations. While L_smooth prevents unnatural jitter, L_bio actively promotes periodic, physiologically plausible variations like vibrato. This prevents the common VAE failure mode of over-smoothing.

### L_causal (Causal Consistency Loss) — 🔹 [Review Integration]

Inherited from M3.2, this loss uses the causal adjacency matrix A from the CausalGraph. It penalizes forbidden partial derivatives: ∂Z_i/∂X_j where A[j,i] = 0. This ensures Zbio respects the same causal structure as the controller (e.g., tension ↑ → closure strength ↑ is allowed; attack → glottal closure is forbidden if not in the causal graph). This tightly couples M3.2 and M5.

## 11. Training Strategy

The training process is divided into four distinct phases to ensure stable convergence and proper latent space formation.

### Phase M5.0: Minimal Zbio Prototype

- **Objective:** Establish a working Zbio interface and validate basic reconstruction.
- **Data:** Existing DSS 6D control trajectories.
- **Train:** VAE reconstruction with all losses.
- **Validate:** Temporal coherence, latent smoothness, and basic style response.

### Phase M5.5: Bio-Conditioned DSS Renderer

- **Objective:** Integrate Zbio with the physics engine.
- **Action:** Connect Zbio to the DSS engine; Zbio decodes auxiliary states that dynamically adjust DSP parameters.
- **Validate:** Same 6D controls + different style embeddings → distinctly different timbres/textures.

### Phase M6.0: Residual Renderer (Parallel Development)

- **Objective:** Enable M6 to learn biological residuals.
- **Input:** DSP waveform + 6D controls + Zbio.
- **Train:** Predict residual (real vocal - DSS output).
- **Validate:** Zbio ensures the residual learns "biology → realism" rather than "DSP failure → correction."

### Training Schedule Details

| Phase | Steps | Active Losses | Focus |
|-------|-------|---------------|-------|
| Warm-up | 0-100 | L_recon + L_KL (β=0.1) | Basic reconstruction, latent space initialization |
| Discovery | 100-300 | + L_causal (λ=0.01), β decays | Causal structure adoption, β decay |
| Constraint | 300-600 | All losses active, λ_causal=1.0 | Full biological + causal enforcement |
| Fine-tune | 600+ | All losses, slow LR | Optimal balance of all objectives |

## 12. Verification & Evaluation

Evaluation of the M5 module is conducted across five rigorous categories to ensure both biological plausibility and acoustic quality.

### A. Temporal Coherence

- **Parameter Velocity:** First derivative should be smooth and continuous.
- **Parameter Acceleration/Jerk:** Second derivative should not exhibit unnatural spikes.
- **Discontinuity Rate:** Should be near zero for non-onset events.

### B. Biological Plausibility

- **Tension-Closure Coupling:** When tension increases, closure quotient must change proportionally.
- **Airflow-Breathiness Coupling:** When airflow increases, breathiness must increase.
- **Larynx-Spectral Coupling:** Spectral tilt must respond appropriately to larynx position changes.

### C. Expressive Diversity

- **Style Divergence:** Same 6D controls + different style embeddings must produce different acoustic outcomes.
- **Style Swapping Test:** Pitch and timing remain constant, while closure, airflow, and texture change appropriately.

### D. Latent Intervention Test — 🔹 [Review Integration]

- **Targeted Modification:** Modify Z_glottal +10% → expect increased closure, enhanced harmonics, reduced breathiness.
- **Failure Detection:** If changing Zbio has no effect, the latent space is meaningless. If changing Zbio causes pitch collapse, the latent variables are entangled (a critical failure).
- **Independence:** Each group must demonstrate semi-independent control over its designated physiological subsystem.

### E. Latent Interpolation

- **Smooth Transitions:** Linear interpolation in Zbio space between two states (e.g., "breathy" → "full") should produce smooth, artifact-free acoustic transitions.

## 13. Risk Register

| Risk ID | Risk Description | Mitigation Strategy |
|---------|-----------------|---------------------|
| R-01 | Zbio collapses to identity/smoothing filter | Enforce structured groups, L_causal, and L_bio to prevent trivial solutions |
| R-02 | Style embedding shortcuts to waveform modification | Restrict style injection to AdaLN only; prohibit direct style-to-output path |
| R-03 | KL loss causes posterior collapse | Implement β warmup schedule and capacity matching techniques |
| R-04 | Over-smoothing suppresses vibrato | Strictly separate L_smooth and L_bio to preserve expressive oscillations |
| R-05 | Causal constraint too rigid | Implement soft masking via learned adjacency matrix A to allow minor variations |
| R-06 | Group dimensions become entangled | Continuous cross-group correlation monitoring and optional decorrelation loss |

## 14. API / Interface Specification

To ensure seamless integration with the broader DSS pipeline, M5 exposes a clean, well-defined API.

### Input Tensors

| Tensor | Shape | Description |
|--------|-------|-------------|
| controls | [Batch, SeqLen, 6] | The 6D control parameter sequence |
| style | [Batch, StyleDim] | The style embedding vector |
| speaker_id | [Batch] | Discrete or continuous speaker identifier |

### Output Tensors

| Tensor | Shape | Description |
|--------|-------|-------------|
| refined_dsp | [Batch, SeqLen, 6] | Biologically refined control parameters (Head A) |
| bio_aux | [Batch, SeqLen, 4] | Interpretable biological auxiliary states (Head B) |
| acoustic_pred | [Batch, SeqLen, 5] | Predicted acoustic features for regularization (Head C) |
| mu | [Batch, SeqLen, 32] | Mean of the latent distribution |
| logvar | [Batch, SeqLen, 32] | Log-variance of the latent distribution |

### Inference Mode

During inference, the reparameterization trick is disabled. The system uses `mu` directly for deterministic output, or samples from N(mu, std) when expressive diversity is required.

## 15. Appendix

### A1: Relationship to M3.2 CausalGraph

M5 does not operate in isolation. The adjacency matrix A from M3.2's CausalGraph is directly shared with M5. This matrix is used to compute L_causal, ensuring that the biological latent space respects the same causal dependencies as the high-level controller. If M3.2 determines that "attack" cannot directly cause "glottal closure," M5's latent dynamics are mathematically prohibited from learning this relationship.

### A2: Relationship to M6 Residual Renderer

M6 receives Zbio as a conditioning input alongside the DSP waveform and 6D controls. This ensures that M6's residual corrections are modulated by the biological state. For example, if Zbio indicates high breathiness, M6 knows to apply noise-like residuals appropriate for breathy phonation, rather than applying a generic harmonic enhancement.

### A3: Comparison with Alternative Approaches

The VAE architecture was chosen over GANs and Flow-based models for specific reasons:

- **GANs:** Lack an explicit, structured latent space, making biological interpretability and causal intervention impossible.
- **Flow-based models:** While invertible, often struggle with the high-dimensional, noisy nature of vocal control trajectories and lack the built-in regularization of the KL divergence.
- **VAE:** Provides the optimal balance of structured representation, smooth interpolation, and training stability required for biological modeling.

### A4: Key Formulas Summary

- **Reparameterization:** z = mu + eps * std, where eps ~ N(0, I)
- **KL Divergence:** D_KL(q(z|x) || p(z)) = -0.5 * Σ(1 + log(σ²) - μ² - σ²)
- **Causal Loss:** L_causal = Σ ||∂Z_i/∂X_j||² for all (i,j) where A[j,i] = 0
- **Total Loss:** L_total = L_recon + β·L_KL + λ_aux·L_aux + λ_smooth·L_smooth + λ_bio·L_bio + λ_causal·L_causal

### A5: Version History

| Version | Date | Changes |
|---------|------|---------|
| v1.0 | Initial | Bio-Latent-VAE design with dual-head decoder |
| v1.5 | — | Integration of Causal Consistency Loss from M3.2 |
| v2.0 (Final) | Current | Third-party review integration: Head C added, L_smooth/L_bio separated, grouped Zbio structure, early style injection via AdaLN |

---

**Document Status:** FINAL — This document serves as the single source of truth for M5 (Bio-Latent-VAE v2) development within the DSS project. All subsequent M5 implementation, testing, and integration work must conform to the specifications defined herein.
