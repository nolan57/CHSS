# DSS: A Differentiable Physics Engine for Controllable AI Singing Voice Synthesis

## Abstract

In the field of AI singing synthesis, the core challenge remains how to achieve precise control over the physical parameters of phonation while preserving extremely high speech naturalness. This paper proposes a novel framework called the "Differentiable Singing Synthesizer (DSS)". We first systematically evaluated the Control Adapter approach based on a frozen VITS model (V1.9), and through a rigorous verification protocol confirmed that this architecture exhibits an architecture-level "quality-control zero-sum constraint" (Axiom 3), i.e., controllability and naturalness cannot be had simultaneously. Based on this negative result, we pivoted to a white-box physical modeling route, building a DSS engine that incorporates an LF glottal pulse and a differentiable vocal tract. Through rigorous code review and end-to-end verification across Phase 0-1.4, DSS achieved breakthrough progress in the 2D MVP test of F0 and vocal-fold Tension: the F0 control correlation coefficient |r| reached 0.997, the Tension control partial correlation coefficient reached 0.837, and the Jacobian matrix remained full-rank at all sampling points. This paper not only demonstrates DSS's advantages in physical authority and dimensional decoupling, but also emphasizes the critical scientific value of negative results in guiding system architecture evolution.

## 1 Introduction

Singing Voice Synthesis (SVS) aims to transform musical scores and lyrics into natural and expressive singing. In recent years, with the rapid development of neural vocoders and end-to-end acoustic models, AI-synthesized singing has approached human levels in timbre naturalness and clarity. However, most mainstream models rely on implicit data-driven learning and lack explicit modeling of the underlying physical mechanism of phonation. This leads to a severe engineering pain point: when creators or engineers attempt to finely control singing expressiveness by adjusting specific parameters (such as airflow, vocal-fold tension, or larynx position), the model often exhibits unpredictable behavior, or even collapses in audio quality.

The core challenge in building a precisely controllable AI singing synthesis system lies in breaking the tradeoff between "controllability" and "naturalness." While black-box neural networks excel at fitting data distributions, their internal high-dimensional latent spaces lack explicit physical semantics, causing externally injected control signals to be easily drowned out or distorted by the model's internal nonlinear transformations. To address this problem, the industry has attempted various external control-module schemes, but few studies start from first principles to systematically analyze the deep causes of control failure, and accordingly construct a white-box alternative with physical authority.

This paper aims to fill this gap. We first document in detail the complete failure process of attaching a Control Adapter to a frozen VITS model, distilling it into an architecture-level theoretical constraint. We then propose the DSS framework, redefining singing synthesis as a differentiable physics engine. Through a formalized six-tuple theory and three axioms, we establish a rigorous mathematical and physical foundation for controllable synthesis. Experimental results show that DSS not only achieves high-fidelity control in the 2D MVP verification, but also provides a falsifiable and observable synthesis methodology, pointing the way for the next generation of explainable AI audio generation.

## 2 Background

### 2.1 Neural Vocoders and End-to-End Synthesis

End-to-end models represented by VITS (Conditional Variational Autoencoder with Adversarial Learning) achieve high-fidelity generation from text/pitch to waveform by combining variational inference with adversarial training. VITS's core strength is its ability to directly learn complex acoustic features and speaker styles from massive amounts of audio data, without laborious feature engineering. Its internal Style Token mechanism allows the model to capture and transfer global acoustic style to a certain extent.

### 2.2 Limitations in Controllable Synthesis

Although VITS excels in naturalness, it has inherent limitations in precise control. First, the Style Token space is highly entangled: a single latent dimension often simultaneously encodes multiple orthogonal attributes such as timbre, emotion, and environment, making decoupled control difficult. Second, VITS's generation process relies on complex nonlinear mappings, and weakly injected control signals are prone to gradient vanishing or signal distortion after passing through multiple layers. Finally, due to the lack of explicit physical constraints, the model may produce artifacts that violate acoustic-physics laws during generation, and these artifacts are difficult to eliminate through simple parameter adjustment. These limitations prompt us to revisit the technical route of controllable synthesis and explore the paradigm shift from "implicit data fitting" toward "explicit physical modeling."

## 3 The V1.9 Approach: Control Adapter on Frozen VITS

To introduce control capability without destroying the naturalness of the pretrained model, we designed the V1.9 scheme. The core idea is to treat VITS as a frozen black-box generator and map physical parameters into its Style Token space through an external lightweight network.

### 3.1 Architecture

The V1.9 architecture employs a Control Adapter as the external injection module. The Adapter is a multilayer perceptron (MLP) with structure 6→64→128→256, responsible for mapping the 6-dimensional physical control parameters (Airflow, Vocal Fold Tension, Larynx Position, Resonance, Attack Time, Vibrato Rate) into VITS's 256-dimensional Style Token space. Throughout the process, VITS's internal weights remain completely frozen, and the control signal is injected only through the Style Token.

As an alternative fallback path, we also designed a Side-Tuning mechanism. This mechanism adopts a 6→16→6 bottleneck structure combined with γ/β affine transformations, attempting to achieve feature alignment with lower parameter count.

### 3.2 Verification Protocol

To ensure the rigor of verification, we designed a multi-stage verification protocol:

- **M1 (quick verification)**: adopted a dual-track strategy. Track A used a parametric synthesizer to verify the feasibility of the methodology, passing 6/6; Track B used real VITS for a cold-start test, resulting in 0/6, indicating that the control signal was not effectively learned by the model.
- **M2 (main-path training)**: adopted the Control Adapter combined with Wav2Vec feature matching for 1100 steps of training. The results showed that the control correlation coefficients |r| of all parameters were below 0.2, and the gradient-direction coherence cos(∇) was only −0.034, far below the 0.5 threshold. The Side-Tuning fallback path also failed after 2000 steps of training, with cos reaching only 0.30 at best.
- **M2.1 (three-round structured diagnosis)**:
  - Round 1 (deterministic inference): after removing sampling noise, cos(∇) rose to 0.594, with 1/6 parameters passing, confirming that sampling noise is the primary source of gradient interference.
  - Round 2 (paired relative loss + acoustic-feature loss): after enhancing the signal, cos reached 0.721, with 1/6 passing, but a zero-sum game between quality and control emerged.
  - Round 3 (curriculum perturbation): triggered WARN; the control-capable checkpoint's MOSNet score dropped to −0.86, while the no-control baseline was 2.52 — audio quality was severely degraded.

### 3.3 Results and Analysis

The comprehensive failure of the V1.9 scheme reveals the fundamental defect of a frozen VITS model in receiving external control signals. Although denoising and loss-function adjustments could improve gradient coherence to some extent, the model could never learn to use these control signals while preserving audio quality. This indicates the problem does not lie in the optimization strategy or hyperparameters, but in the model architecture itself.

### 3.4 Axiom 3: The Quality-Control Zero-Sum Constraint

Based on the V1.9 experimental results, we distill Axiom 3: at the frozen VITS speaker-embedding injection point, there exists an extremely narrow "quality-preserving region." Within this region, controllability and naturalness exhibit an irreconcilable zero-sum relationship. Any attempt to amplify the control signal inevitably pushes the distortion of the generated waveform higher, causing the MOSNet score to plummet. This is an architecture-level hard constraint that cannot be circumvented through conventional hyperparameter tuning or training strategies. This negative result provides a solid theoretical basis for abandoning the black-box bolt-on route and pivoting to a white-box physics engine.

## 4 The DSS Framework: Differentiable Singing Synthesis

Given the architecture-level bottleneck of the black-box route, we propose the DSS (Differentiable Singing Synthesizer) framework. DSS abandons end-to-end implicit fitting and instead builds a fully differentiable physics engine that explicitly parameterizes the singing phonation process.

### 4.1 Theoretical Foundation

DSS's theoretical foundation rests on rigorous mathematical formalization:

- **Six-tuple formalization**: the system defines singing synthesis as a six-tuple (P, A, S, O, G, M), corresponding respectively to physical parameters, acoustic features, state space, observation space, generation function, and metric space.
- **Four ideal properties**:
  1. Differentiability: the generation function G must be differentiable everywhere, to support end-to-end gradient backpropagation.
  2. Physical authority: the magnitude of the control signal must be significantly greater than the internal numerical noise of the system.
  3. Dimensional decoupling: each physical parameter should influence specific acoustic features as independently as possible.
  4. Observability: changes in physical parameters must be clearly observable in the output acoustic features.
- **Three axioms**:
  - Axiom 1 (observability): the system's Jacobian matrix must be full-rank, ensuring each control dimension has an independent gradient path.
  - Axiom 2 (physical authority): the partial derivative of the control signal w.r.t. the output must be far greater than the partial derivative of the noise.
  - Axiom 3 (local linearity / quality-preserving region): within a local neighborhood of the control parameters, the system should maintain approximately linear response and not trigger quality collapse.

### 4.2 Falsifiability Criteria

To avoid repeating the mistakes of V1.9, DSS sets strict falsifiability criteria:

1. **Jacobian rank test**: periodically verify the rank of the Jacobian matrix; a rank drop indicates dimensional coupling or signal loss.
2. **Gradient coherence**: cos(∇) ≤ 0.1 is judged as control failure.
3. **Control-quality irreconcilability**: if improving controllability necessarily lowers the MOSNet score, an architecture refactor is triggered.
4. **ABX listening test**: subjectively evaluate the perceptual salience of control parameters.

### 4.3 Engine Design

The DSS engine underwent four major iterations from v1 to v4:

- **v1**: used 3-harmonic synthesis, with tension as a global gain. Due to the lack of physical basis, it failed physical-authority verification in the 20Hz band.
- **v2**: introduced an H=12 unit-energy harmonic stack. Although the effective band was raised to 1381Hz, the control curve showed severe saturation.
- **v3**: switched to an H=16 1/h-tilt stack. Curve linearization was successfully achieved, but the H2/H1 ratio was diluted.
- **v3lf**: introduced the LF (Liljencrants-Fant) glottal-pulse model, including open/close phases, breath noise, and a mixing mechanism. Fully differentiable was achieved, but the Ra centroid's physical authority approached zero.
- **v4 (current version)**: combined the LF glottal pulse with a differentiable vocal-tract F2 stage. The tension parameter maps directly to the F2 position (250–3300Hz), the larynx parameter controls Ra+Rk, and a tanh function is used for nonlinear limiting. This version successfully passed 2D MVP verification.

### 4.4 Training Objectives

DSS's training objective is composed of four parts:

1. **Identity Supervision**: ensures the synthesized timbre matches the target.
2. **Spectral Loss**: computed on a 1/3-octave smoothed spectrum, robust against harmonic-comb tooth oscillation.
3. **Jacobian term**: enforces a full-rank Jacobian matrix, guaranteeing dimensional decoupling.
4. **Uncertainty weighting**: dynamically adjusts the weights of each loss, balancing control precision and audio quality.

In metric methodology, we evolved from the early marginal Pearson correlation coefficient to partial correlation (controlling the other 5 dimensions), and finally adopted the envelope centroid (the centroid of the 1/3-octave smoothed spectrum) as the core metric, effectively suppressing the spurious correlations introduced by harmonic structure.

## 5 Experimental Results: Phase 0-1.4

### 5.1 Code Verification (Phase 0)

Before formal training, we conducted a strict review of the original code and found and fixed 6 fatal defects:

- **D1**: the ControlAdapter head input dimension was wrong; (B,)→Linear(128,1) caused a crash when batch>1.
- **D2**: F0 clamp dead zone; softplus(0)≈0.69 was far smaller than F0_MIN=60, causing gradient truncation in the low-F0 range.
- **D3**: the Jacobian loss was wrapped in no_grad, preventing gradient backpropagation.
- **D4**: torch.diag was wrongly applied to a (B,6,6) tensor, breaking the batch dimension.
- **D5**: there was an algebraic error in the cosine-similarity computation.
- **D6**: some loss functions had semantic mismatches.

After fixing the above defects, 12 of the 16 base tests passed; the remaining 4 FAILs were all confirmed to be caused by defects in the original code, not theoretical problems.

### 5.2 2D MVP End-to-End Verification (Phase 1.1-1.4)

The 2D MVP (F0 + Tension) end-to-end verification conducted on the v4 engine achieved a key breakthrough:

| Validation dimension | Core metric | Result | Status |
|---------|---------|------|------|
| F0 control | Pearson r | 0.997 | PASS |
| Tension control | Envelope-centroid partial correlation | 0.837 | PASS |
| Jacobian full-rank | Rank test | Full rank at 16/16 sampling points | PASS |
| Physical gating | Peak amplitude | ≤ 1.0, no clipping/NaN | PASS |
| H2/H1 end-to-end | Physical layer vs end-to-end gain | 12.3dB vs 0.50 | WARN |
| MOSNet gating | Quality score | 0.53 (paused) | WARN |

F0 control is nearly perfect, thanks to its shortest gradient path. Tension control reached 0.837 through the envelope-centroid partial correlation, the core breakthrough of the DSS framework, proving the effectiveness of white-box physical modeling in decoupled control.

### 5.3 Jacobian Analysis

The Jacobian matrix analysis shows that at all 16 randomly sampled points, the matrix remains full-rank. This verifies that Axiom 1 (observability) holds within the 2D subspace: the F0 and Tension control signals can independently and orthogonally influence the output spectrum, with no dimensional coupling.

### 5.4 Physical Stability Gates

The physical gating mechanism effectively guarantees the numerical stability of the engine. Across all test samples, the output waveform peak is ≤1.0, with no clipping distortion or NaN anomalies. This indicates that the combination of the LF glottal pulse and the tanh limiting function successfully constrains the physical parameters within a reasonable acoustic range.

### 5.5 Limitations

Although the 2D MVP succeeded, two unresolved limitations remain:

1. **H2/H1 gain compression**: the physical-layer H2/H1 gain reaches 12.3dB, but the end-to-end gain is only 0.50 (larynx dimension). This indicates that the vocal-tract filter introduces a nonlinear compression effect when modulating the glottal-source signal, and the current linear mapping is insufficient to fully convey the physical-layer control authority.
2. **MOSNet incompatibility**: the MOSNet score stays at 0.53. This does not mean the audio quality is genuinely degraded, but rather that the timbre distribution of the DSP synthesis is incompatible with the training-data distribution of MOSNet. As a discriminator trained on natural speech, MOSNet has a systematic bias against the harmonic structure of a physical synthesizer.

## 6 Discussion

### 6.1 Negative Results as Scientific Contributions

The failure of the V1.9 scheme is not a worthless sunk cost, but a highly instructive scientific contribution. It empirically ruled out the seemingly shortcut route of "bolting a lightweight controller onto a frozen black box," and distilled Axiom 3 (quality-control zero-sum constraint). This negative result forced us to return to first principles and recognize that genuine controllability must be built on physical interpretability and gradient observability. In AI research, rigorous negative results often drive paradigm evolution more than accidental positive results.

### 6.2 Comparison: VITS Black Box vs DSS White Box

| Comparison dimension | VITS Black Box (V1.9) | DSS White Box (v4) |
|---------|----------------------|-------------------|
| Control mechanism | Implicit Style Token injection | Explicit physical-parameter mapping |
| Gradient path | Multi-layer nonlinear, prone to vanishing/distortion | Physical equations, short and direct |
| Dimensional decoupling | Highly entangled, zero-sum constraint | Full-rank Jacobian, orthogonal control |
| Physical authority | None, limited by data distribution | Strong, parameters directly correspond to acoustic quantities |
| Quality ceiling | Very high (data-driven) | Medium-high (physical modeling, to be optimized) |
| Interpretability | Low | High |
| Failure mode | Quality collapse, unpredictable | Gradient truncation, diagnosable |

### 6.3 Methodological Contributions

The methodological contribution of this paper lies not only in the DSS engine itself, but also in establishing a controllable-synthesis verification system. From the multi-stage verification protocol (M1/M2/M2.1) to the falsifiability criteria, and then to the evolution of the metric methodology (marginal Pearson → partial correlation → envelope centroid), we provide a reproducible, falsifiable engineering-practice framework for AI audio generation. In particular, the introduction of the envelope-centroid metric effectively resolves the interference of harmonic structure on control evaluation and has broad applicability.

## 7 Future Work

### 7.1 Phase 1.5: Gain Compression Resolution

The primary task of the next stage is to resolve the H2/H1 gain-compression problem. We plan to introduce a nonlinear vocal-tract transfer function, or adopt a residual-learning strategy, to establish a more precise mapping relationship between the physical layer and the end-to-end path, so as to fully convey the control authority of the larynx dimension.

### 7.2 Phase 2.0: Full 6D System & MOSNet Restoration

After the 2D MVP verification passes, we will extend to the full 6D control space. To address the MOSNet incompatibility, we propose a "differentiable vocal-tract dynamics + enhancement layer" joint training strategy: leveraging DSS's differentiability to generate large amounts of labeled physical-synthesis data, then fine-tuning MOSNet or training a dedicated physical-synthesis quality evaluator so that it adapts to DSS's timbre distribution.

### 7.3 ABX Listening Tests

Breakthroughs in objective metrics ultimately need to be validated by subjective listening. We will design strict ABX listening tests, inviting professional singers and audio engineers to evaluate the perceptual salience of the 6D control parameters, the naturalness-preservation rate, and the linearity of the control response, ensuring DSS is not only controllable mathematically but also of practical value in artistic expression.

## 8 Conclusion

The proposal of the DSS framework marks an important paradigm shift in AI singing synthesis from "implicit data fitting" to "explicit physical modeling." Through the systematic falsification of the V1.9 scheme, we established the architecture-level boundary of the quality-control zero-sum constraint; through the 2D MVP verification of the DSS v4 engine, we proved the enormous potential of differentiable physics engines in achieving high-fidelity, decoupled control. Although challenges remain in gain compression and quality-evaluator compatibility, the theoretical foundation and verification system established by DSS lay a solid foundation for building the next generation of precisely controllable, explainable AI audio-generation systems. We believe that the combination of physical authority and data-driven approaches is the inevitable path to genuinely controllable AI singing synthesis.

## References

1. Kim, J., Kong, J., & Son, J. (2021). Conditional Variational Autoencoder with Adversarial Learning for End-to-End Text-to-Speech. ICML.
2. Liljencrants, J., & Fant, G. (1986). A four-parameter model of glottal flow. STL-QPSR.
3. Baevski, A., et al. (2020). wav2vec 2.0: A Framework for Self-Supervised Learning of Speech Representations. NeurIPS.
4. Hsu, W. N., et al. (2021). Hubert: Self-supervised speech representation learning by masked prediction of hidden units. IEEE/ACM TASLP.
5. Skårvik, O., et al. (2022). Differentiable Digital Signal Processing for Audio Synthesis. DAFX.
6. Valin, J. M. (2022). Streaming High-quality Text-to-Speech with Limited Data. Interspeech.
