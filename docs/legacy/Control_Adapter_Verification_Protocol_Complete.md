# Appendix E: Control Adapter Verification Protocol — Complete Documentation

> ## ⚠️ EXECUTION STATUS (2026-09-03)
> All three parts of this protocol were executed against the official VITS TTS baseline (ORI-Muchim KO 22050 Hz):
> - **Part III / M1 quick-start (3-step core verification)**: executed dual-track — Track A (parametric synthesizer) **PASS 6/6**, Track B (real VITS, cold-start adapter) **0/6 with clean audio / MOS 2.60** → `reports/M1_Verification_Report.md` (in `docs/reports/`).
> - **Part II §9 gradient sanity + §7 correlation criteria, applied to the trained adapter**: executed as M2 (main path + §10 Side-Tuning fallback) — **FAIL 0/6 on both** despite passing quality gates; the M2.1 diagnostic then measured gradient-direction coherence (cos∇) of −0.03 → 0.72 across patches and isolated the frozen-injection quality-regime constraint → `reports/M2_M2.1_Verification_Report.md` (in `docs/reports/`).
> - Consequence: the Control-Adapter-on-frozen-VITS route was parked; the control problem moved to the differentiable-DSS engine (`reports/DSS_Verification_Master_Report.md`, in `docs/reports/`), where the 2D control pathway now verifies end-to-end.
> Decision log: root `../README.md`.

---

# Part I: Control Adapter Verification Protocol — Implementation Guide (V1)

## 1. Purpose and Philosophy

### The Critical Interface

The Control Adapter serves as the definitive bridge between our cognitive engine (KNN) and our vocal synthesizer (VITS). VITS was originally architected for Text-to-Speech (TTS), accepting native inputs of phonemes, fundamental frequency (F0), duration, and speaker embeddings. It possesses no native interface for high-level physical vocal parameters such as airflow, larynx position, or vocal fold tension. The Control Adapter is the external Multi-Layer Perceptron (MLP) responsible for mapping KNN's 6D physical parameter space to VITS's 256-dimensional Style Token space. This mapping must be precise, invertible, and acoustically meaningful.

### Core Implementation Philosophy

Our efforts aim at achieving our expected effects and core philosophy. If something is necessary and on the right direction, we implement it rather than just backing down and avoiding it. We do not compromise on the fidelity of physical modeling. If the primary Control Adapter fails to establish a robust correlation between physical parameters and acoustic output, we do not abandon the objective. Instead, we execute the Side-Tuning Adapter fallback. This is not a retreat; it is a calculated pivot to an alternative implementation path that guarantees the same end goal: precise, physically grounded vocal control.

### Protecting the V1 Timeline

This verification protocol acts as a strict quality gate for the entire V1.9 AI Singing Architecture. By rigorously validating the adapter before committing to M1 training, we prevent downstream compounding errors. A faulty control interface will render M1 training futile. This protocol ensures that we only invest compute resources into M1 when the foundational control mechanism is mathematically and acoustically sound.

## 2. Prerequisites and Environment Setup

### Required Models

- **VITS Checkpoint**: Pre-trained VITS model with frozen weights. Ensure the Prosody Encoder outputs a 256-dim Style Token.
- **ECAPA-TDNN**: For extracting fixed speaker embeddings during the forward pass.
- **Wav2Vec 2.0**: Optional but recommended for advanced acoustic feature extraction (e.g., phoneme alignment, precise HNR).

### Required Python Packages

- torch>=2.0.0
- torchaudio>=2.0.0
- librosa>=0.10.0
- scipy>=1.10.0
- numpy>=1.24.0
- matplotlib>=3.7.0
- soundfile>=0.12.0

### Hardware Requirements

- **GPU**: Minimum NVIDIA RTX 3090 or equivalent (24GB VRAM). VITS inference with Style Token injection is memory-intensive.
- **CPU**: 16+ cores for parallel audio feature extraction.
- **RAM**: Minimum 64GB system memory.

### Directory Structure

```
verification_protocol/
├── models/
│   ├── vits_checkpoint.pt
│   ├── ecapa_tdnn.pt
│   └── control_adapter_init.pt
├── outputs/
│   ├── audio_samples/
│   ├── correlation_matrices/
│   └── verification_report.json
├── scripts/
│   ├── control_adapter.py
│   ├── side_tuning_adapter.py
│   ├── feature_extraction.py
│   └── run_verification.py
└── config.yaml
```

## 3. Step 1: Control Adapter Implementation

### Architecture Specification

Implement a 2-layer MLP with the following exact dimensions:

- **Input**: 6D vector (airflow, vocal_fold_tension, larynx_position, resonance, attack, vibrato)
- **Hidden Layer**: 128 units, ReLU activation
- **Output Layer**: 256 units, No activation (linear output to match VITS Style Token space)

### Heuristic Cold-Start Initialization

Do not use random initialization. Initialize weights using acoustic analysis heuristics to provide a strong starting point:

- **Airflow** → Energy-correlated dimensions: Map high airflow to Style Token dimensions historically associated with high energy/RMS in VITS prosody space.
- **Vocal Fold Tension** → Spectral Centroid dimensions: Map increased tension to dimensions correlated with higher spectral centroid.
- **Larynx Position** → Formant-shift dimensions: Map larynx height to dimensions affecting formant structure.
- **Resonance** → Harmonic-to-Noise dimensions: Map resonance parameters to HNR-correlated dimensions.
- **Attack** → Onset/Transient dimensions: Map attack to dimensions controlling amplitude envelope.
- **Vibrato** → Periodic modulation dimensions: Map vibrato to dimensions associated with F0 modulation depth.

### Weight Initialization Strategy

- **Linear Layers**: Kaiming Uniform initialization (nn.init.kaiming_uniform_)
- **Biases**: Zero initialization (nn.init.zeros_)
- **Output Layer Bias**: Zero initialization to preserve the mean of the Style Token space

### PyTorch Implementation

```python
import torch
import torch.nn as nn

class ControlAdapter(nn.Module):
    def __init__(self, input_dim=6, hidden_dim=128, output_dim=256):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, output_dim)
        )
        self._initialize_weights()
    
    def _initialize_weights(self):
        for m in self.net:
            if isinstance(m, nn.Linear):
                nn.init.kaiming_uniform_(m.weight, nonlinearity='relu')
                nn.init.zeros_(m.bias)
    
    def forward(self, x):
        return self.net(x)
```

## 4. Step 2: Random Sampling Protocol

### Uniform Distribution Ranges

Sample 100 groups of 6D control parameters from uniform distributions with physically justified ranges:

| Parameter | Min | Max | Physical Justification |
| :--- | :--- | :--- | :--- |
| airflow | 0.0 | 1.0 | Normalized subglottal pressure (0 = no breath, 1 = maximum phonation pressure) |
| vocal_fold_tension | 0.0 | 1.0 | Normalized cricothyroid muscle activation (0 = relaxed, 1 = maximum stretch) |
| larynx_position | −1.0 | 1.0 | Vertical larynx height (-1 = lowest, 0 = neutral, 1 = highest) |
| resonance | 0.0 | 1.0 | Vocal tract shaping intensity (0 = neutral, 1 = maximum resonance) |
| attack | 0.0 | 1.0 | Onset sharpness (0 = breathy/gradual, 1 = glottal stop/immediate) |
| vibrato | 0.0 | 1.0 | Vibrato intensity (0 = straight tone, 1 = maximum vibrato depth/rate) |

### Sampling Procedure

1. Set random seed for reproducibility: `torch.manual_seed(42)`
2. Generate 100 samples: `samples = torch.rand(100, 6)`
3. Scale each dimension to its specified range using linear transformation
4. Store samples as tensor with shape (100, 6)

### Data Structure

```python
control_samples = {
    'parameters': torch.tensor,  # Shape: (100, 6)
    'parameter_names': ['airflow', 'vocal_fold_tension', 'larynx_position', 
                        'resonance', 'attack', 'vibrato'],
    'ranges': torch.tensor,      # Shape: (6, 2) - [min, max] per param
    'seed': 42
}
```

## 5. Step 3: Forward Pass Through VITS

### Fixed Conditioning Preparation

Generate fixed conditioning inputs that remain constant across all 100 samples:

- **Phoneme Sequence**: Use a standardized test phrase (e.g., "ah" sustained vowel or a fixed lyrical phrase)
- **F0 Contour**: Fixed pitch (e.g., A4 = 440Hz) or a simple ascending scale
- **Duration**: Fixed duration per phoneme (e.g., 0.5s per phoneme)
- **Speaker Embedding**: Extract once using ECAPA-TDNN, reuse for all samples

### Style Token Injection

Replace VITS's native Prosody Encoder output with the Control Adapter's output:

1. Pass control parameters through Control Adapter: `style_tokens = adapter(control_samples)`
2. Inject style_tokens directly into VITS's decoder/flow input, bypassing the Prosody Encoder
3. Ensure tensor shape matches VITS expectations: (batch_size, 256)

### Inference Procedure

- **Batch Processing**: Process in batches of 10 to manage GPU memory
- **Batch Size**: 10 (adjust based on available VRAM)
- **Sampling Temperature**: 1.0 (no stochastic sampling during verification)
- **Audio Output**: WAV format, 22050Hz or native VITS sample rate, mono

### Audio Saving Convention

Save audio files with naming convention: `sample_{idx:03d}_params_{param_hash}.wav`

## 6. Step 4: Acoustic Feature Extraction

Extract the following features for each audio sample:

### Energy RMS

- **Computation**: Root mean square of waveform amplitude
- **Window**: 512 samples, hop length 256
- **Aggregation**: Mean RMS across entire utterance
- **Library**: `librosa.feature.rms(y=y, frame_length=512, hop_length=256)`

### Spectral Centroid

- **Computation**: Center of mass of the spectrum
- **FFT Size**: 2048
- **Aggregation**: Mean across frames
- **Library**: `librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=2048)`

### Spectral Rolloff

- **Computation**: Frequency below which 85% of spectral energy is contained
- **Threshold**: 0.85
- **Aggregation**: Mean across frames
- **Library**: `librosa.feature.spectral_rolloff(y=y, sr=sr, roll_percent=0.85)`

### Harmonic-to-Noise Ratio (HNR)

- **Computation**: Ratio of harmonic to noise energy in dB
- **Method**: Autocorrelation-based decomposition
- **Aggregation**: Mean HNR across voiced frames
- **Library**: parselmouth or custom implementation via librosa.pyin

### Additional Recommended Features

- **F0 Contour**: Mean F0, F0 standard deviation, vibrato rate/depth (extract via librosa.pyin)
- **Attack Time**: Time from onset to peak amplitude (first 100ms)
- **Spectral Bandwidth**: Measure of spectral spread

### Feature Matrix Structure

```python
acoustic_features = {
    'energy_rms': np.ndarray,      # Shape: (100,)
    'spectral_centroid': np.ndarray, # Shape: (100,)
    'spectral_rolloff': np.ndarray,  # Shape: (100,)
    'hnr': np.ndarray,             # Shape: (100,)
    'f0_mean': np.ndarray,         # Shape: (100,)
    'f0_std': np.ndarray,          # Shape: (100,)
    'attack_time': np.ndarray,     # Shape: (100,)
    'feature_names': List[str]
}
```

## 7. Step 5: Correlation Analysis

### Pearson Correlation Computation

Compute Pearson correlation coefficient between each of the 6 input control parameters and each extracted acoustic feature:

- **Function**: `scipy.stats.pearsonr(x, y)`
- **Output**: Correlation coefficient (r) and p-value
- **Matrix Shape**: (6 parameters, N features)

### Expected Correlation Matrix

| | energy_rms | spectral_centroid | spectral_rolloff | hnr | f0_mean | f0_std | attack_time |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| airflow | 0.65 | 0.12 | 0.08 | 0.15 | 0.05 | 0.03 | 0.42 |
| vocal_fold_tension | 0.18 | 0.58 | 0.52 | 0.35 | 0.45 | 0.12 | 0.08 |
| larynx_position | 0.08 | 0.45 | 0.48 | 0.28 | 0.38 | 0.05 | 0.02 |
| resonance | 0.22 | 0.35 | 0.30 | 0.55 | 0.08 | 0.15 | 0.05 |
| attack | 0.48 | 0.08 | 0.05 | 0.12 | 0.02 | 0.01 | — |
| vibrato | 0.05 | 0.03 | 0.02 | 0.08 | 0.02 | 0.58 | 0.01 |

### Statistical Significance Testing

- **Alpha Level**: 0.05
- **Multiple Comparison Correction**: Apply Bonferroni correction (alpha / number of tests)
- **Report**: Both raw p-values and corrected significance

### Pass/Fail Criteria

| Status | Condition | Action |
| :--- | :--- | :--- |
| PASS | Correlation ≥ 0.5 for at least 4 out of 6 parameters | Proceed to M1 training |
| WARN | Correlation ≥ 0.3 for at least 4 out of 6 parameters | Proceed with caution, implement enhanced monitoring during M1 |
| FAIL | Correlation < 0.3 for more than 2 parameters | Trigger Side-Tuning Adapter fallback |

### Visualization

Generate a heatmap using matplotlib/seaborn:

- **Color Map**: RdBu_r (diverging, centered at 0)
- **Annotations**: Display correlation values to 2 decimal places
- **Significance Mask**: Mark cells with p < 0.05 with asterisk

## 8. Step 6: Decision Logic and Next Actions

### Decision Tree

```
START Verification
    │
    ├─ Compute Correlation Matrix
    │
    ├─ Count parameters with |r| >= 0.5
    │   │
    │   ├─ >= 4 parameters → PASS → Proceed to M1 Training
    │   │
    │   └─ < 4 parameters
    │       │
    │       ├─ Count parameters with |r| >= 0.3
    │       │   │
    │       │   ├─ >= 4 parameters → WARN → Proceed to M1 with Enhanced Monitoring
    │       │   │
    │       │   └─ < 4 parameters → FAIL → Trigger Side-Tuning Adapter Fallback
    │       │
    │       └─ (Edge case: exactly 3 params >= 0.5, 1 param >= 0.3)
    │           → WARN → Document specific weak parameter, proceed with caution
    │
    └─ Log Results → Generate Report
```

### Specific Actions by Outcome

**PASS:**

1. Save Control Adapter weights to `models/control_adapter_verified.pt`
2. Archive correlation matrix and audio samples
3. Update V1.9 architecture status to "Control Adapter Verified"
4. Initiate M1 training pipeline

**WARN:**

1. Save Control Adapter weights with warning tag
2. Document specific parameters with weak correlation
3. Implement real-time correlation monitoring during M1 training
4. Set automatic M1 abort trigger if correlation degrades below 0.3 during training
5. Prepare Side-Tuning Adapter implementation as standby

**FAIL:**

1. Halt Control Adapter development
2. Immediately initiate Side-Tuning Adapter implementation (Step 8)
3. Document failure analysis: which parameters failed, potential causes
4. Do NOT proceed to M1 training with failed Control Adapter

### Logging and Reporting Requirements

Generate `verification_report.json` containing:

- Timestamp, git commit hash, model versions
- Full correlation matrix with p-values
- Pass/Warn/Fail status with rationale
- Audio sample paths
- Decision and next actions
- Engineer sign-off field

## 9. Step 7: Invertibility Check (for Vocoder LoRA)

### Mathematical Formulation

For each LoRA-updated vocoder checkpoint, verify:

```
||f(f⁻¹(x)) - x||₂ < 1e-4
```

Where:

- f = forward vocoder transformation
- f⁻¹ = inverse vocoder transformation
- x = input mel-spectrogram or latent representation
- ||·||₂ = L2 norm

### Computation Procedure

1. Sample 1000 random mel-spectrograms from training distribution
2. Pass through inverse vocoder: `latent = f⁻¹(x)`
3. Pass through forward vocoder: `x_reconstructed = f(latent)`
4. Compute L2 norm: `error = torch.norm(x_reconstructed - x, p=2)`
5. Compute mean error across all samples
6. Verify: `mean_error < 1e-4`

### When to Run

- After every LoRA checkpoint save during M1 training
- Before deploying any LoRA-updated vocoder to production
- As part of the Control Adapter verification if vocoder LoRA is active

### Remediation Steps if Check Fails

1. **Reduce LoRA Rank**: Decrease from current rank to rank/2
2. **Reduce Learning Rate**: Multiply current LR by 0.5
3. **Increase Regularization**: Add L2 regularization to LoRA parameters (weight_decay=1e-4)
4. **Retrain**: Resume training with adjusted hyperparameters
5. **Re-verify**: Run invertibility check again after 1000 steps
6. **Escalate**: If still failing after 3 attempts, disable vocoder LoRA and use base vocoder

## 10. Step 8: Side-Tuning Adapter Fallback (Detailed Implementation)

### Philosophy: Alternative Path, Not Retreat

The Side-Tuning Adapter is NOT a failure state. It is a different architectural approach to achieve the same goal: precise physical-to-acoustic mapping. When the Control Adapter cannot establish sufficient correlation through the Style Token space alone, the Side-Tuning Adapter provides a parallel pathway that directly modulates VITS's Normalizing Flow layers. This is a deliberate, well-engineered alternative implementation path.

### Architecture Specification

- **Type**: Parallel bottleneck adapter
- **Dimensions**: 6D → 16D → 6D
- **Activation**: GELU for hidden layer, linear output
- **Placement**: Inserted between VITS Flow layers
- **Connection**: Additive (output added to Flow layer output)

### Insertion Procedure

1. Identify target Flow layer: Flow Layer 3 (middle of VITS flow stack)
2. Create Side-Tuning Adapter module
3. Hook into VITS forward pass:

```python
# In VITS Flow forward:
flow_output = original_flow_layer(x)
side_tuning_output = side_tuning_adapter(control_params)
x = flow_output + side_tuning_output
```

4. Ensure gradient flow: Control parameters must receive gradients through the additive connection

### Training Procedure

- **Frozen Components**: VITS base model, Control Adapter (if previously trained)
- **Trainable Parameters**: Side-Tuning Adapter only
- **Optimizer**: AdamW (lr=1e-3, weight_decay=1e-4)
- **Scheduler**: Cosine annealing with warmup (1000 steps)
- **Loss**: Reconstruction loss + correlation regularization loss
- **Correlation Regularization**: Add term to loss that maximizes Pearson correlation between control params and acoustic features (differentiable approximation)
- **Batch Size**: 32
- **Training Duration**: Until convergence or 10,000 steps

### Verification Protocol

Run the exact same verification protocol (Steps 2-5) with the Side-Tuning Adapter:

1. Random sampling (same 100 samples)
2. Forward pass through VITS with Side-Tuning Adapter
3. Acoustic feature extraction
4. Correlation analysis
5. Apply same pass/warn/fail criteria

### When to Prefer Side-Tuning Over Control Adapter

- Control Adapter verification returns FAIL
- Style Token space is too rigid/entangled for clean physical mapping
- Need for finer-grained control over specific acoustic features
- Willingness to accept slightly higher computational cost for better control fidelity

## 11. Step 9: Complete Verification Pipeline

### Automation Script Outline

```python
def run_full_verification(config):
    # Step 1: Initialize Control Adapter
    adapter = ControlAdapter()
    adapter.load_state_dict(torch.load(config['init_weights']))
    
    # Step 2: Random Sampling
    samples = generate_random_samples(seed=42, n_samples=100)
    
    # Step 3: Forward Pass
    audio_files = forward_pass_vits(adapter, samples, config['vits_checkpoint'])
    
    # Step 4: Feature Extraction
    features = extract_acoustic_features(audio_files)
    
    # Step 5: Correlation Analysis
    corr_matrix, p_values = compute_correlations(samples, features)
    
    # Step 6: Decision
    status, report = make_decision(corr_matrix, p_values)
    
    # Step 7: Invertibility Check (if applicable)
    if config.get('vocoder_lora_active'):
        invertibility_ok = check_invertibility(config['vocoder_lora_checkpoint'])
        report['invertibility'] = invertibility_ok
    
    # Step 8: Fallback if needed
    if status == 'FAIL':
        side_tuning_adapter = implement_side_tuning_fallback(config)
        # Re-run verification with Side-Tuning Adapter
        status, report = run_full_verification_with_side_tuning(config)
    
    # Save report
    save_report(report, config['output_dir'])
    return status, report
```

### Expected Runtime

- **Step 1 (Initialization)**: < 1 second
- **Step 2 (Sampling)**: < 1 second
- **Step 3 (Forward Pass)**: 3-5 minutes (100 samples, batch=10)
- **Step 4 (Feature Extraction)**: 2-4 minutes
- **Step 5 (Correlation Analysis)**: < 30 seconds
- **Step 6 (Decision)**: < 1 second
- **Total**: Approximately 8-10 minutes on recommended hardware

---

# Part II: Control Adapter Verification Protocol — Implementation Guide (V2.1 — Refined)

## Section 1: Purpose and Philosophy

### The Critical Interface

The Control Adapter serves as the definitive bridge between our cognitive engine (KNN) and our vocal synthesizer (VITS). VITS was originally architected for Text-to-Speech (TTS), accepting native inputs of phonemes, fundamental frequency (F0), duration, and speaker embeddings. It possesses no native interface for high-level physical vocal parameters such as airflow, larynx position, or vocal fold tension. The Control Adapter is the external Multi-Layer Perceptron (MLP) responsible for mapping KNN's 6D physical parameter space to VITS's 256-dimensional Style Token space. This mapping must be precise, invertible, and acoustically meaningful.

### Core Implementation Philosophy

Our efforts aim at achieving our expected effects and core philosophy. If something is necessary and on the right direction, we implement it rather than just backing down and avoiding it. We do not compromise on the fidelity of physical modeling. If the primary Control Adapter fails to establish a robust correlation between physical parameters and acoustic output, we do not abandon the objective. Instead, we execute the Side-Tuning Adapter fallback. This is not a retreat; it is a calculated pivot to an alternative implementation path that guarantees the same end goal: precise, physically grounded vocal control.

### Protecting the V1 Timeline

This verification protocol acts as a strict quality gate for the entire V1.9 AI Singing Architecture. By rigorously validating the adapter before committing to M1 training, we prevent downstream compounding errors. A faulty control interface will render M1 training futile. This protocol ensures that we only invest compute resources into M1 when the foundational control mechanism is mathematically and acoustically sound.

### Version Note

This is V2.1 of the protocol, incorporating refinements from V2.0 based on independent review. Key changes from V2.0:

1. **Distribution-matched random baseline (Section 7.5)**: Replaced naive random weight matrix with sampling from the empirical distribution of VITS's Prosody Encoder outputs, ensuring a fairer and more meaningful baseline comparison.
2. **Jacobian condition number threshold calibration (Section 10.2)**: Replaced absolute threshold (>100) with relative condition number (cond(J)/cond(J_neutral) > 10) and introduced local Lipschitz constant as an alternative smoothness metric.
3. **Gradient Sanity Check (Section 11)**: New verification step ensuring that Control Adapter gradients are numerically stable and can flow back through VITS without explosion or vanishing.

## Section 2: Prerequisites and Environment Setup

### Required Models

- **VITS Checkpoint**: Pre-trained VITS model with frozen weights. Ensure the Prosody Encoder outputs a 256-dim Style Token.
- **ECAPA-TDNN**: For extracting fixed speaker embeddings during the forward pass.
- **Wav2Vec 2.0**: Recommended for perceptual feature extraction and quality assessment.
- **MOSNet (optional)**: For perceptual quality baseline screening.

### Required Python Packages

- torch>=2.0.0
- torchaudio>=2.0.0
- librosa>=0.10.0
- scipy>=1.10.0
- numpy>=1.24.0
- matplotlib>=3.7.0
- soundfile>=0.12.0
- seaborn>=0.12.0
- statsmodels>=0.14.0

### Hardware Requirements

- **GPU**: Minimum NVIDIA RTX 3090 or equivalent (24GB VRAM)
- **CPU**: 16+ cores for parallel audio feature extraction
- **RAM**: Minimum 64GB system memory

### Directory Structure

Standard `verification_protocol/` layout:

```
verification_protocol/
├── models/
│   ├── vits_checkpoint.pt
│   ├── ecapa_tdnn.pt
│   └── control_adapter_verified.pt
├── outputs/
│   ├── audio_samples/
│   ├── features/
│   └── reports/
├── scripts/
│   ├── run_verification.py
│   └── extract_features.py
└── config.yaml
```

## Section 3: Step 1 — Control Adapter Implementation

### Architecture Specification

- **Input**: 6D vector (airflow, vocal_fold_tension, larynx_position, resonance, attack, vibrato)
- **Hidden Layer**: 128 units, ReLU activation
- **Output Layer**: 256 units, No activation (linear output to match VITS Style Token space)

### Heuristic Cold-Start Initialization

- **Airflow** → Energy-correlated dimensions
- **Vocal Fold Tension** → Spectral Centroid dimensions
- **Larynx Position** → Formant-shift dimensions
- **Resonance** → Harmonic-to-Noise dimensions
- **Attack** → Onset/Transient dimensions
- **Vibrato** → Periodic modulation dimensions

### Weight Initialization

- Kaiming Uniform for weights, Zero for biases.
- Output Layer Bias: Zero to preserve mean of Style Token space.

### PyTorch Implementation

```python
import torch
import torch.nn as nn
import numpy as np

class ControlAdapter(nn.Module):
    def __init__(self, input_dim=6, hidden_dim=128, output_dim=256):
        super(ControlAdapter, self).__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, output_dim)
        )
        # Heuristic cold-start initialization
        self._initialize_weights()
    
    def _initialize_weights(self):
        # Kaiming Uniform for hidden layer
        nn.init.kaiming_uniform_(self.net[0].weight, nonlinearity='relu')
        nn.init.zeros_(self.net[0].bias)
        
        # Kaiming Uniform for output layer, zero bias
        nn.init.kaiming_uniform_(self.net[2].weight, nonlinearity='linear')
        nn.init.zeros_(self.net[2].bias)
    
    def forward(self, x):
        # x shape: (batch_size, 6)
        # output shape: (batch_size, 256)
        return self.net(x)
```

## Section 4: Step 2 — Random Sampling Protocol

### Uniform Distribution Ranges

| Parameter | Min | Max | Physical Justification |
| :--- | :--- | :--- | :--- |
| airflow | 0.0 | 1.0 | Normalized subglottal pressure |
| vocal_fold_tension | 0.0 | 1.0 | Normalized cricothyroid muscle activation |
| larynx_position | −1.0 | 1.0 | Vertical larynx height (negative=low, positive=high) |
| resonance | 0.0 | 1.0 | Vocal tract shaping / pharyngeal expansion |
| attack | 0.0 | 1.0 | Glottal onset sharpness |
| vibrato | 0.0 | 1.0 | Vibrato depth/rate modulation |

### Sampling Procedure

```python
import torch

def generate_random_samples(seed=42, n_samples=100):
    torch.manual_seed(seed)
    ranges = torch.tensor([
        [0.0, 1.0],   # airflow
        [0.0, 1.0],   # vocal_fold_tension
        [-1.0, 1.0],  # larynx_position
        [0.0, 1.0],   # resonance
        [0.0, 1.0],   # attack
        [0.0, 1.0]    # vibrato
    ])
    # Generate uniform samples in [0, 1] then scale
    samples = torch.rand(n_samples, 6)
    samples = samples * (ranges[:, 1] - ranges[:, 0]) + ranges[:, 0]
    return samples
```

## Section 5: Step 3 — Forward Pass Through VITS

### Fixed Conditioning

- **Phoneme Sequence**: Standardized test phrase
- **F0 Contour**: Fixed A4=440Hz or simple ascending scale
- **Duration**: 0.5s per phoneme
- **Speaker Embedding**: Extracted once via ECAPA-TDNN, reused for all samples

### Style Token Injection

Replace VITS's Prosody Encoder output with Control Adapter output. Inject into VITS decoder/flow input.

### Inference Parameters

- batch_size = 10
- temperature = 1.0
- Output: Mono WAV at 22050Hz

## Section 6: Step 4 — Acoustic Feature Extraction

Extract the following features for each audio sample:

- **Energy RMS**: librosa.feature.rms, frame_length=512, hop_length=256
- **Spectral Centroid**: librosa.feature.spectral_centroid, n_fft=2048
- **Spectral Rolloff**: librosa.feature.spectral_rolloff, roll_percent=0.85
- **HNR**: parselmouth or librosa.pyin
- **F0 Contour**: Mean, std, vibrato rate/depth
- **Attack Time**: Onset to peak, first 100ms
- **Spectral Bandwidth**: librosa.feature.spectral_bandwidth

### Feature Matrix Structure

```python
features = {
    'energy_rms': np.array(shape=(100,)),
    'spectral_centroid': np.array(shape=(100,)),
    'spectral_rolloff': np.array(shape=(100,)),
    'hnr': np.array(shape=(100,)),
    'f0_mean': np.array(shape=(100,)),
    'f0_std': np.array(shape=(100,)),
    'attack_time': np.array(shape=(100,)),
    'spectral_bandwidth': np.array(shape=(100,))
}
```

## Section 7: Step 5 — Correlation Analysis (V2.1 — Refined)

This section has been significantly upgraded from V1.0 and further refined in V2.1. The previous version used only Pearson correlation with a threshold of 0.5, which was shown to produce false negatives due to VITS's highly nonlinear internal mappings and parameter coupling effects. V2.0 relaxed thresholds to 0.35 and added Spearman, partial correlation, and multiple regression. V2.1 further refines the relative baseline test to use a distribution-matched random baseline.

### 7.1 Pearson Correlation

Compute Pearson correlation coefficient between each of the 6 input control parameters and each extracted acoustic feature using `scipy.stats.pearsonr`. Output: correlation coefficient (r) and p-value. Matrix shape: (6 parameters, N features).

### 7.2 Spearman Rank Correlation

Compute Spearman rank-order correlation to capture monotonic nonlinear relationships. While Pearson measures linear correlation, Spearman detects any monotonic relationship (e.g., sigmoidal, logarithmic). If Pearson is low but Spearman is high, it indicates an effective but nonlinear mapping. Use `scipy.stats.spearmanr`. Report both Pearson r and Spearman rho side by side.

### 7.3 Partial Correlation Analysis

Control for confounding effects: compute partial correlation between each parameter and target feature while holding the other 5 parameters constant. This isolates the unique contribution of each parameter, stripping away coupling effects. Use `statsmodels.stats.correlation.parcorr` or manual computation via residualization:

1. Regress parameter A on parameters B-F → get residuals
2. Regress feature Y on parameters B-F → get residuals
3. Compute Pearson correlation between the two residual sets

### 7.4 Multiple Linear Regression R²

For each acoustic feature, fit a multiple linear regression model with all 6 parameters as predictors:

```
Y[feature] = β₀ + β₁·airflow + β₂·vocal_fold_tension + … + β₆·vibrato + ε
```

Report R² for each feature. R² > 0.5 indicates the 6D parameter space collectively explains a meaningful portion of variance in that acoustic feature, even if individual correlations are modest.

### 7.5 Relative Baseline Test (V2.1 CORRECTION — Distribution-Matched)

**Rationale for correction from V2.0:** The V2.0 protocol generated a random 6×256 weight matrix to create a random baseline. However, the Control Adapter's output is a Style Token vector, not a weight matrix. A random weight matrix produces outputs whose distribution can be wildly different from the empirical distribution of VITS's Prosody Encoder outputs, making the baseline unfairly loose or tight depending on the random seed.

**V2.1 approach:** Instead of random weights, we sample Style Token vectors from the empirical distribution of VITS's Prosody Encoder outputs on the training set. This ensures the baseline operates in the same representational space as the actual Control Adapter.

**Procedure:**

1. Collect a set of Style Token vectors from VITS's Prosody Encoder on a diverse subset of the training set (e.g., 1000 samples with natural prosody variation)
2. Compute the empirical mean μ_emp and covariance Σ_emp of these tokens
3. Generate 100 random Style Token vectors from a Gaussian distribution N(μ_emp, Σ_emp + εI) where ε=1e-6 ensures numerical stability
4. Pass these random tokens through VITS (bypassing the Control Adapter) to generate 100 audio samples
5. Compute the same correlation metrics (Pearson, Spearman, R²) between the random tokens (treated as "pseudo-control-parameters" via a random linear readout) and the acoustic features
6. Run paired t-test between Control Adapter correlations and random baseline correlations across the 6×N feature space
7. Control Adapter is valid if its correlations are significantly higher than the distribution-matched baseline (paired t-test, p < 0.05)

**Why this is better:** The Control Adapter is not compared against "random noise in 256D space" but against "random samples from the same distribution that the Prosody Encoder naturally produces." This is a fairer, more meaningful comparison. Even if the absolute correlation is only 0.3, if it significantly exceeds the distribution-matched baseline, the Adapter is still valid.

### 7.6 Pass/Fail Criteria (V2.1 — Refined)

V1.0 used |r| ≥ 0.5 as PASS threshold, which was too strict. V2.0 relaxed to 0.35. V2.1 retains the 0.35 threshold but adds the distribution-matched baseline requirement.

| Status | Condition | Action |
| :--- | :--- | :--- |
| PASS | ≥4/6 parameters have \|Pearson r\| ≥ 0.35 AND \|Spearman rho\| ≥ 0.35, AND Control Adapter correlations significantly exceed distribution-matched random baseline (paired t-test, p < 0.05) | Proceed to M1 training |
| WARN | ≥4/6 parameters have \|Pearson r\| ≥ 0.25 (but < 0.35) OR Spearman substantially exceeds Pearson (indicating nonlinear but valid mapping) | Proceed with caution, implement enhanced monitoring during M1 |
| FAIL | < 4/6 parameters have \|Pearson r\| ≥ 0.25, OR Control Adapter does not significantly exceed distribution-matched baseline | Trigger Side-Tuning Adapter fallback (Step 8) |

### 7.7 Visualization

Generate heatmap (seaborn, RdBu_r colormap) with Pearson r values, Spearman rho values, and R² values in separate panels. Mark significance with asterisks (Bonferroni-corrected p < 0.05).

## Section 8: Step 6 — Decision Logic and Next Actions

### Decision Tree

```
START Verification
  │
  ├─ Compute Pearson + Spearman + Partial Correlation + R²
  │
  ├─ Run Distribution-Matched Relative Baseline Test
  │   │
  │   ├─ Adapter not significantly better than baseline → FAIL → Step 8 (Side-Tuning)
  │   │
  │   └─ Adapter significantly better than baseline
  │       │
  │       ├─ ≥4/6 params: |Pearson r| ≥ 0.35 AND |Spearman rho| ≥ 0.35 → PASS → M1 Training
  │       │
  │       └─ ≥4/6 params: |Pearson r| ≥ 0.25 (but < 0.35) → WARN → M1 with Monitoring
  │
  └─ Log Results → Generate Report
```

### Specific Actions by Outcome

**PASS:**

1. Save Control Adapter weights to `models/control_adapter_verified.pt`
2. Archive correlation matrices (Pearson, Spearman, partial, R²), audio samples, and baseline comparison results
3. Update V1.9 architecture status to "Control Adapter Verified"
4. Initiate M1 training pipeline

**WARN:**

1. Save Control Adapter weights with warning tag
2. Document specific parameters with weak correlation
3. Implement real-time correlation monitoring during M1 training
4. Set automatic M1 abort trigger if correlation degrades below 0.25 during training
5. Prepare Side-Tuning Adapter implementation as standby

**FAIL:**

1. Halt Control Adapter development
2. Immediately initiate Side-Tuning Adapter implementation (Step 8)
3. Document failure analysis: which parameters failed, potential causes
4. Do NOT proceed to M1 training with failed Control Adapter

### Logging

Generate `verification_report.json` with timestamp, git hash, model versions, full correlation matrices (Pearson + Spearman + partial + R²), baseline comparison results, Pass/Warn/Fail status, audio sample paths, decision and next actions, engineer sign-off field.

## Section 9: Step 7 — Audio Quality Baseline Gate

### Rationale

Even with perfect correlation, if a significant fraction of samples contain artifacts (noise, clicks, unlistenable distortion), the Control Adapter is not production-ready. Correlation alone cannot detect artifacts.

### 9.1 Energy Anomaly Detection

For each generated audio sample:

1. Compute RMS energy across the full waveform
2. Compute RMS energy in 10ms sliding windows
3. Flag samples where:
   - Overall RMS exceeds 3× the median RMS (clipping/distortion)
   - Any 10ms window RMS exceeds 5× the median window RMS (transient artifacts)
   - Silence ratio (fraction of frames with RMS < 1e-4) exceeds 30% (dropout)

### 9.2 MOSNet Quick Filter (Optional but Recommended)

Run all 100 samples through a frozen MOSNet (or similar perceptual quality predictor):

- Compute mean predicted MOS across all samples
- Flag samples with predicted MOS < 2.0 as artifacts
- Acceptable threshold: ≤10% of samples flagged as artifacts

### 9.3 Quality Gate Decision

| Status | Condition | Action |
| :--- | :--- | :--- |
| PASS | ≤5% of samples flagged as artifacts | Proceed to coupling test (Step 10) |
| WARN | 5-10% of samples flagged | Proceed with caution, document artifact types |
| FAIL | >10% of samples flagged | FAIL — Control Adapter produces too many artifacts |

## Section 10: Step 8 — Parameter Coupling Test

### Rationale

In real-world usage, singers do not change only one parameter at a time. Parameters interact in complex ways. The coupling test verifies that the Control Adapter produces smooth, predictable, and interpretable 2D response surfaces.

### 10.1 Test Procedure

For each pair of parameters (there are C(6,2) = 15 pairs):

1. Fix the other 4 parameters at their neutral values (0.0 for airflow/attack/vibrato/resonance, 0.0 for vocal_fold_tension, 0.0 for larynx_position)
2. Create a 10×10 grid spanning the min-max range of the 2 active parameters
3. Generate 100 audio samples (10×10 grid points)
4. Extract acoustic features for each sample
5. Compute the response surface for key features (energy_rms, spectral_centroid, spectral_rolloff)

### 10.2 Smoothness Check (V2.1 CORRECTION — Calibrated Thresholds)

**Rationale for correction from V2.0:** The V2.0 protocol used an absolute Jacobian condition number threshold of >100 for a 100×2 matrix as a FAIL condition. However, a 100×2 matrix (100 rows, 2 columns) is inherently tall-and-skinny, and its condition number can be very large even for well-behaved mappings simply because the number of rows far exceeds the number of columns. An absolute threshold of 100 is therefore overly strict and may produce false positives.

**V2.1 approach — Two complementary smoothness metrics:**

**Metric A: Relative Condition Number**

- Compute the Jacobian matrix J at each grid point (100×2)
- Compute the condition number κ(J) = σ_max / σ_min
- Also compute the condition number at the neutral point κ(J_neutral)
- Flag only if κ(J) / κ(J_neutral) > 10
- This measures whether the mapping becomes relatively more ill-conditioned compared to the neutral (default) setting, rather than imposing an absolute threshold

**Metric B: Local Lipschitz Constant**

- For each pair of adjacent grid points (i, j), compute:
  - Δ_input = ‖x_i - x_j‖₂ (input space distance)
  - Δ_output = ‖y_i - y_j‖₂ (output feature space distance)
  - Local Lipschitz constant L = Δ_output / Δ_input
- Compute the median L across all adjacent pairs
- Flag regions where L exceeds 3× the median L
- This directly measures whether small input changes cause disproportionately large output changes, which is the operational definition of "smoothness" that matters for user experience

**Decision:** A pair is flagged only if BOTH metrics indicate abnormality (relative condition number > 10 AND local Lipschitz constant > 3× median). This dual-criteria approach reduces false positives from either metric alone.

### 10.3 Coupling Test Decision

| Status | Condition | Action |
| :--- | :--- | :--- |
| PASS | All 15 pairs show smooth, monotonic response surfaces with no discontinuities (dual-criteria check passed) | Proceed to M1 |
| WARN | 1-2 pairs show mild non-smoothness (one metric flagged) | Proceed with caution, document affected pairs |
| FAIL | ≥3 pairs show significant non-smoothness (both metrics flagged) | FAIL — Control Adapter produces discontinuous responses |

## Section 11: Step 9 — Gradient Sanity Check (V2.1 New)

### Rationale

The Control Adapter must not only produce correct forward outputs but also stable gradients. If gradients explode or vanish when flowing back through VITS, the adapter cannot be trained effectively, regardless of forward-pass performance.

### 9.1 Gradient Norm Monitoring

During a short validation pass (100 samples):

1. Compute forward pass through Control Adapter → VITS
2. Compute loss (e.g., reconstruction loss or correlation loss)
3. Backpropagate and record gradient norms for:
   - Control Adapter parameters
   - VITS Flow layers (upstream of adapter insertion point)
   - VITS decoder (downstream of adapter insertion point)

### 9.2 Pass/Fail Criteria

| Metric | PASS Threshold | WARN Threshold | FAIL Threshold |
| :--- | :--- | :--- | :--- |
| Max gradient norm (Adapter) | < 10 | 10-100 | > 100 |
| Min gradient norm (Adapter) | > 1e-8 | 1e-10 - 1e-8 | < 1e-10 |
| Gradient norm ratio (max/min) | < 1e6 | 1e6 - 1e8 | > 1e8 |
| Vanishing check | No zero gradients | < 1% zero gradients | > 10% zero gradients |

### 9.3 Remediation if Check Fails

1. **Gradient Clipping**: Apply global gradient clipping (max_norm=1.0)
2. **Layer Normalization**: Add LayerNorm before adapter insertion
3. **Lower Learning Rate**: Reduce adapter learning rate by 10×
4. **Residual Connection**: Ensure additive residual connection is properly implemented
5. **Re-verify**: Run gradient sanity check again after applying fixes

---

# Part III: M1 Verification Execution Checklist — Control Adapter Quick-Start Guide

This is the stripped-down, engineer-friendly version of Appendix E. Run this in ~2 hours (including model downloads).

## Hardware Requirements

Do you need high-end hardware for this verification? No. This is a pure inference + statistical analysis task. There is no training involved, so multi-GPU setups or data-center-grade clusters are completely unnecessary. A standard engineer workstation is more than enough.

### Minimum Configuration

- **CPU**: Modern multi-core processor (e.g., Intel i5 / Ryzen 5 or better)
- **RAM**: 16 GB
- **Storage**: ~5 GB free space for models and generated audio
- **Estimated Runtime**: 30–60 minutes

### Recommended Configuration

- **GPU**: Single consumer-grade GPU (RTX 3060 / 4060 / 3090)
- **RAM**: 16 GB
- **Estimated Runtime**: 5–10 minutes

### Why High-End Hardware Isn't Needed

| Component | Model Size | GPU VRAM Needed | CPU Runtime (100 samples) | GPU Runtime (100 samples) |
| :--- | :--- | :--- | :--- | :--- |
| VITS Inference | 10–50M params | ~2 GB | ~10–20 min | ~1–2 min |
| Wav2Vec 2.0 Base | ~355M params | ~1.5 GB | ~5–10 min | ~1 min |
| MOSNet | Tiny | Negligible | Negligible | Negligible |
| Statistical Analysis | N/A | Not needed | Seconds | Seconds |

Bottom line: A single RTX 3060 (or even a laptop with integrated graphics) can run this verification. No A100, no multi-GPU, no cluster needed.

## Prerequisites

### Software Dependencies

- Python 3.9+
- PyTorch (with or without CUDA)
- librosa, numpy, scipy, pandas
- transformers (for Wav2Vec 2.0)

### Model Downloads

- VITS singing synthesis model checkpoint
- Wav2Vec 2.0 Base (facebook/wav2vec2-base-960h)
- MOSNet checkpoint for artifact detection
- Pre-defined phoneme / F0 / duration / speaker embedding fixtures

## The 3-Step Core Verification

### Step 1: Generate Audio Samples

Fix all base inputs (phoneme, F0, duration, speaker embedding). Iterate through the 6-dimensional control parameters and generate exactly 100 audio samples.

**6 Control Parameters:**

1. airflow — airflow pressure
2. vocal_fold_tension — vocal fold tension
3. larynx_position — larynx height
4. resonance — vocal tract resonance
5. attack_time — sound onset time
6. vibrato_rate — vibrato frequency

**Pseudocode:**

```python
for i in range(100):
    control_params = sample_6d_control_vector()
    audio = vits_model.synthesize(
        phoneme=FIXED_PHONEME,
        f0=FIXED_F0,
        duration=FIXED_DUR,
        speaker=FIXED_SPK,
        control=control_params
    )
    save_audio(audio, f"sample_{i:03d}.wav")
```

Expected output: 100 WAV files in a single directory. Total disk usage: ~50–100 MB.

### Step 2: Extract Acoustic Features & Compute Correlations

Extract 6 target acoustic features from the generated audio, then compute Pearson correlation coefficients against the 6 control parameters.

**Feature-to-Parameter Mapping (what should correlate):**

| Control Parameter | Target Acoustic Feature | Expected Correlation |
| :--- | :--- | :--- |
| airflow | energy_rms | high |
| vocal_fold_tension | spectral_centroid | high |
| larynx_position | spectral_rolloff | high |
| resonance | hnr (harmonic-to-noise ratio) | high |
| attack_time | attack_transient_energy | high |
| vibrato_rate | F0_modulation_index | high |

**Pseudocode:**

```python
features = extract_acoustic_features(audio_dir)
# Returns matrix: shape (100, 6)
# Columns: [energy_rms, spectral_centroid, spectral_rolloff, hnr, F0_jitter, F0_shimmer]

control_matrix = load_control_params()
# Shape: (100, 6)

correlation_matrix = pearson_correlation(control_matrix, features)
# Shape: 6x6 matrix of |r| values

print("Correlation Heatmap (|r|):")
print(correlation_matrix)
```

Pass criterion: >= 4 of 6 parameters have |r| >= 0.35 with their target features.

### Step 3: Run Artifact Detection

Use energy-based anomaly detection to scan all 100 generated samples for obvious audio artifacts.

**Pseudocode:**

```python
artifact_count = 0
for each sample:
    rms = compute_rms(sample)
    if rms > threshold_high or rms < threshold_low:
        artifact_count += 1

clean_ratio = (100 - artifact_count) / 100
print(f"Clean ratio: {clean_ratio:.1%}")
```

Pass criterion: >= 90% of samples pass artifact detection (clean_ratio >= 0.90).

## Decision Matrix

| Criterion | PASS | WARN | FAIL |
| :--- | :--- | :--- | :--- |
| Control Mapping | >= 4 of 6 parameters have \|r\| >= 0.35 | 3 of 6 parameters have \|r\| >= 0.35 | < 3 of 6 parameters have \|r\| >= 0.35 |
| Audio Quality | >= 90% samples pass artifact detection | 80–89% samples pass | < 80% samples pass |

M1 Milestone is PASS only if BOTH criteria meet the PASS threshold.

- **PASS** → Proceed to M2 (KNN + MLP Controller)
- **WARN** → Investigate which parameters failed. Try adjusting control range or re-initializing Adapter. Re-run after adjustment.
- **FAIL** → Check Troubleshooting section below. If unresolved, activate Side-Tuning Adapter fallback (see full V2.1 protocol).

## Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| All correlations near zero | Control params not reaching VITS Style Token space | Print intermediate latent vectors to verify they change across samples |
| High correlations but terrible audio | Model collapse; F0 or duration accidentally varying | Ensure all base inputs are strictly fixed; add verification print |
| MOSNet flags > 10% of samples | Control range too extreme | Clip airflow and vocal_fold_tension to [0.2, 0.8] range |
| Wav2Vec 2.0 OOM on GPU | Batch processing too large | Process in batches of 10–20 samples |
| Only 1–2 parameters correlate | Style Token space too small / saturated | Try Side-Tuning Adapter fallback (Section 10 of V2.1 protocol) |

## When to Use the Full V2.1 Protocol

This quick-start checklist is designed for rapid M1 milestone gating. Revert to the full 10-page V2.1 protocol if:

- The M1 checklist returns a WARN or FAIL and you need to diagnose why a specific control parameter failed (use Spearman correlation, partial correlation, and multiple linear regression from V2.1).
- You are preparing a formal research paper or external audit, requiring rigorous statistical significance tests (p-values, confidence intervals, distribution-matched random baselines).
- You need to evaluate inter-parameter interference (2D grid coupling test from Section 10 of V2.1).
- The model architecture changes significantly, requiring a complete re-validation of the Style Token mapping.

## Quick Reference: Commands Summary

```bash
# 1. Download models
huggingface-cli download facebook/wav2vec2-base-960h
# ... download VITS and MOSNet checkpoints

# 2. Generate samples (5-20 min depending on hardware)
python generate_samples.py --output_dir ./samples --n 100

# 3. Extract features and compute correlations (1-10 min)
python compute_correlations.py --audio_dir ./samples

# 4. Run artifact detection (seconds)
python check_artifacts.py --audio_dir ./samples

# 5. Check results
# Look at the printed correlation matrix and clean ratio
# Apply PASS/WARN/FAIL criteria from Decision Matrix above
```
