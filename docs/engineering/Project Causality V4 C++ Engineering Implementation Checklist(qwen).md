
Based on the rigorous feedback from the third-party review, here is the complete, production-ready C++ Engineering Implementation Checklist. This document incorporates the "Acoustic Equivalence" paradigm, dual-build determinism, strict physical observers, and real-time safety mandates.

**Objective:** Port the validated V4.0 (Waveguide), V4.1 (Flow-Match), and V4.2 (Bio-Inversion) architectures from Python/MATLAB to a high-performance, real-time C++ engine. **Core Paradigm Shift:** From "Cross-Language Bit-Identical Porting" to "Acoustic Equivalence & Real-Time Safety". **Target Tech Stack:** C++17/20, JUCE (Audio/DSP/GUI), LibTorch/ONNX Runtime (AI Inference), Eigen (Linear Algebra).

---

### 1. Core DSP & Physics Engine (L3 Waveguide)

**Priority:** Critical (P0) | **Source:** V4.0-A Series

|Task ID|C++ Implementation Task|Technical Notes|Accepted When (Acceptance Criteria)|
|:--|:--|:--|:--|
|**ENG-L3-01**|**Kelly-Lochbaum Scattering Junctions**|Port `V4.0-A1`. Use Eigen. Vectorize for SIMD.|Passes `ENG-TEST-01` (Envelope LSD ≤ 2 dB vs FDTD reference).|
|**ENG-L3-02**|**Cubic B-Spline Tract Model**|Port `V4.0-A2`. Ensure $C^2$ continuity.|Jacobian of tract mapping is smooth; no NaNs under extreme parameter sweeps.|
|**ENG-L3-03**|**Spatially-Varying Damping**|Port `V4.0-A3`. Lock-free parameter updates.|Damping direction monotonicity test passes.|
|**ENG-L3-04**|**Nasal Tract Coupling**|Port `V4.0-A4`. Implement `nasal_branch_areas` and `velar` switch.|Graph collapses correctly when velum is closed; zero acoustic leakage.|
|**ENG-L3-05**|**LF Source Interface & Resampling**|Port `V4.0-A5`. Linear resampler (86.491k $\to$ 16k).|**A5 Gate:** Epoch F0 error ≤ 0.018 ct; 16k LSD ≤ 1.05 dB; LTI Homogeneity verified.|
|**ENG-L3-06**|**Hard Real-Time Stability Guards**|Port `V4.0-A6`. `tanh` clipping, NaN guards.|Zero xruns under 100% CPU load test. Lock-free verified.|
|**ENG-L3-07**|**FDTD Validation Solver (Test Tool)**|Port `V4.0-C4`. Independent FDTD-Webster solver (Non-PINN).|Matches analytical tube resonance within 0.1%.|

---

### 2. AI Inference & Integration (L2 & L4)

**Priority:** High (P1) | **Source:** V4.1 & V4.2

|Task ID|C++ Integration Task|Technical Notes|Accepted When (Acceptance Criteria)|
|:--|:--|:--|:--|
|**ENG-AI-01**|**Export & Optimize Flow-M6 Model**|TorchScript/ONNX export. **QAT required** for INT8/FP16.|Quantization error < 0.5 dB LSD vs FP32 baseline.|
|**ENG-AI-02**|**C++ Flow Inference Pipeline**|8-step Euler integration. Deterministic RNG.|Passes `ENG-TEST-02` (Same Engine + Same Seed = Bit-identical output).|
|**ENG-AI-03**|**Band-Limited Residual Logic**|Separate residual targets pre/post inference.|Residual energy strictly bounded by `alpha_max` (A12).|
|**ENG-AI-04**|**KAN Bio-Inversion Integration**|Load ONNX KAN operator.|Zbio output matches Python inference within 1e-4 tolerance.|
|**ENG-AI-05**|**Zbio Subspace Routing (FiLM)**|Feature-wise Linear Modulation.|FiLM scaling correctly modulates flow blocks without NaNs.|
|**ENG-AI-06**|**A12 Hard Constraint Layer**|`alpha_max * sigmoid(a)` clamping.|Residual never exceeds 30% of DSP signal magnitude.|

---

### 3. Control Logic & Mapping (L1 & Mapping)

**Priority:** High (P0) | **Source:** V4.0-B Series

|Task ID|C++ Implementation Task|Technical Notes|Accepted When (Acceptance Criteria)|
|:--|:--|:--|:--|
|**ENG-CTRL-01**|**Causal Mapping Head**|Port `V4.0-B1`. Masked linear head.|Causal mask strictly enforced (no future leakage).|
|**ENG-CTRL-02**|**Direct 6D Control Mapping**|Port `V4.0-B2`. Single-owner axis mapping.|**B3 Gate (Per-Axis Observers @ 0.8s window):**• f0 → fd F1 shift• tension → fd F2 shift• larynx → fd centroid shift• omega → 0.8s render centroid (damping blind)• airflow/attack → Zero-column bit-identical|
|**ENG-CTRL-03**|**Cross-Talk & Jacobian Test**|Port `V4.0-B3`. 6-dim sweeps.|Cross-talk matrix off-diagonal < threshold. Jacobian leakage = 0.|

---

### 4. System Architecture & Real-Time Pipeline

**Priority:** Critical (P0) | **Source:** V4.0-D Series

|Task ID|C++ Implementation Task|Technical Notes|Accepted When (Acceptance Criteria)|
|:--|:--|:--|:--|
|**ENG-SYS-01**|**Real-Time Audio Stream Processor**|JUCE `processBlock`. Circular buffers.|**Zero memory allocation** in audio thread. FTZ/DAZ enabled globally.|
|**ENG-SYS-02**|**Distilled FIR/Resonator Student**|Port `V4.0-D1`. Lightweight FIR mode.|**D1 Equivalence Battery:** Passes all 9 tests (formant-trajectory, group delay, transient, damping direction, monotonicity, Jacobian, etc.). **LSD ≤ 3 dB.**|
|**ENG-SYS-03**|**Performance Benchmarking Tool**|RTF & Memory profiler.|**RTF ≤ 1.0** on target hardware (e.g., i7-12700K / Apple M1).|
|**ENG-SYS-04**|**Plugin Wrapper (VST3/AU)**|JUCE AudioProcessorValueTreeState.|Loads in Ableton Live / Reaper without glitches or initialization hangs.|

---

### 5. Verification, Testing & CI

**Priority:** Medium (P2) | **Source:** Execution Log / Verification Scripts

|Task ID|C++ Implementation Task|Technical Notes|Accepted When (Acceptance Criteria)|
|:--|:--|:--|:--|
|**ENG-TEST-01**|**Cross-Validation Test Suite**|Catch2/Google Test. Load `.wav` references.|**Acoustic Equivalence:** Envelope LSD ≤ A1 tolerance (2 dB). **NOT bit-identical across languages.**|
|**ENG-TEST-02**|**Determinism Check (SRP)**|Same Engine + Same Seed.|Bit-identical output for repeated runs within the _same_ C++ build.|
|**ENG-TEST-03**|**Parity Build Mode**|Serial, fixed op order, no FMA.|Used _only_ for debugging float discrepancies. Disabled in Fast/Release builds.|
|**ENG-CI-01**|**JSON Schema CI Hook**|Reuse `v40_b*.json` schema.|C++ outputs isomorphic JSON; CI auto-passes gates.|

---

### ️ Engineering Infrastructure & Real-Time Safety Mandates

|Requirement|Specification|
|:--|:--|
|**Build Matrix**|Windows (MSVC), macOS (Clang), Linux (GCC), ARM64 (Apple Silicon).|
|**Real-Time Safety**|`processBlock` must be strictly lock-free and allocation-free. Enable FTZ/DAZ flags globally to prevent Denormal CPU spikes.|
|**Threading Model**|Audio Thread (High Priority), Background Thread (Model Loading/FFT), GUI Thread. Strict data passing via lock-free queues.|
|**CI/CD Pipeline**|Automated execution of `ENG-TEST-01` and `ENG-TEST-02` on every PR. Block merge if acoustic gates fail.|
|**Quantization Strategy**|Flow-M6 must undergo Quantization-Aware Training (QAT) before C++ export. Evaluate A17 determinism under INT8.|

---

### ️ Execution Strategy

1. **Phase 1 (The Engine):** Complete **ENG-L3** and **ENG-CTRL**. Get a "dumb" physical waveguide running in C++ that responds to basic control changes and passes the B3 Observers gate.
2. **Phase 2 (The AI):** Complete **ENG-AI**. Integrate the exported PyTorch models. Verify that the "Residual" adds the correct texture and respects A12 limits.
3. **Phase 3 (The Product):** Complete **ENG-SYS**. Wrap it in a VST/AU plugin, optimize the SIMD code, enable FTZ/DAZ, and pass the RTF ≤ 1.0 gate.

---

要不要我接着帮你起草 ENG-L3-01 的头文件结构？