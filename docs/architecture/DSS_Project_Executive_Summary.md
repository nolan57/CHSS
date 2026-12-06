# DSS Project Strategic Upgrade — Executive Summary

## 1. Core Strategic Decision: M5 First, Three-Track Co-Evolution

Guided by the third-party review, the project formally adopts the core philosophy of **"Physics First, Neural Refinement Second."** To prevent M6 from becoming a black-box compensator that masks physical shortcomings, the strategic focus shifts from "directly improving perceptual quality" to "building a causal biological coordinate system."

- **Execution Model:** Abandon serial development in favor of a parallel model: "minimal interface first, M5 and M6 co-evolution."
- **Core Objective:** M5 is not a smoothing filter — it is a **"biological state vector"** that decodes hidden physiological states.

## 2. System Philosophy and Milestone Positioning

Through three key milestones, the project builds a true white-box computational vocal system:

- **M3.2 (Causal Controller):** Solves **"Who controls what?"** — establishes parameter ownership and causal decoupling.
- **M5 (Biological Latent Model):** Solves **"What biological state produced this control?"** — establishes the causal biological coordinate system linking control to behavior.
- **M6 (Neural Residual Renderer):** Solves **"How does this biological state sound human?"** — performs neural refinement within the correct coordinate system, breathing soul into the voice.

## 3. Architectural Upgrades and Key Design

- **M5 Architecture (Bio-Latent-VAE v2):** Introduces a temporal encoder (TCN) and style embeddings. Zbio (32D–64D) outputs not only DSP parameters but also biological auxiliary states (e.g., glottal closure quotient, micro-jitter) that guide both the physics engine and the residual network.
- **M6 Architecture (DSS-ResNet v2):** The residual network is upgraded from a "noise generator" to a **"biological deviation generator."** It takes DSP waveform, 6D control parameters, and Zbio as joint inputs to produce a full-band residual, ensuring perfect alignment between physical accuracy and perceptual realism.

## 4. Agile Execution Roadmap

- **Phase M5.0 (Minimal Prototype):** Build a VAE with style embeddings, pre-train on existing trajectories, and verify that Zbio evolution is smooth, continuous, and expressive.
- **Phase M5.5 (Bio-Conditioned Rendering):** Connect Zbio to the DSS engine. Validate that, under identical 6D control parameters, switching different style embeddings produces waveforms with distinct timbral and textural differences (e.g., "soft" vs. "powerful").
- **Phase M6.0 (Residual Renderer):** Launch immediately once the Zbio interface stabilizes. Train using a parallel corpus (real vocals vs. M5.5-enhanced DSS output) and validate onset, breathiness, and vibrato realism through MOS testing.

## 5. Strategic Value and Expected Outcomes

This strategic confirmation eliminates the "black-box model" trap entirely. By using a white-box physical model to explain the world and a controlled neural network to depict its details, the project advances from "parameter control research" to a new era of **hybrid physics-neural computational vocal systems**, laying a solid foundation for a high-realism, strongly controllable human-like singing system.
