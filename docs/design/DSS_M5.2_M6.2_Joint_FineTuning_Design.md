# DSS M5.2+M6.2 Joint Fine-Tuning Design Document

> **Document**: `DSS_M5.2_M6.2_Joint_FineTuning_Design.md`
> **Phase**: M5.2+M6.2 (Joint Fine-Tuning, post-M5.5 Zbio Freeze v1.1 + M6.0-06 Track B)
> **Date**: 2026-09-08
> **Status**: DRAFT for implementation
> **Dependencies**: M5.5-10 Zbio freeze (ckpt `7fbbc64d3ae38b54`), M6.0-06 closed (42,352 OpenSinger pairs + 19/19 AVID), M6.0-07 A-stage done, M6.0-06 Track B ingested
> **HIL Channels**: HIL-01 (feedback_mapper), HIL-02 (A/B preference → Expression RM), HIL-03 (A10 guardrail)
> **Estimated Timeline**: T+14 weeks from M6.0 complete
> **Estimated Compute**: ~100 GPU-hours total (Stage-1: ~24 GPU-hours, Stage-2: ~72 GPU-hours, Zbio drift: ~4 GPU-hours)

---

## 1. Executive Summary

### 1.1 Current State

| Component | Status | Reference |
|:--|:--|:--|
| M5.5 Zbio freeze v1.1 | ✅ FROZEN | ckpt `7fbbc64d3ae38b54`; M5.5-08 baseline 7/8 |
| M6.0-06 Track B corpus | ✅ CLOSED | 42,352 OpenSinger pairs + 19/19 AVID (4.28 GB) |
| M6.0-07 A-stage GAN | ✅ DONE | GAN = B-stage (post-GPU decision ④) |
| M6.0-08 anti-shortcut | ⬜ PENDING | Zbio masking (gated to M6.0-B kickoff) |
| M5.2+M6.2 joint FT | ⬜ READY TO START | 0/10 tasks initiated |

### 1.2 Joint Fine-Tuning Objective

Integrate the biological latent space (M5) with residual rendering (M6) to achieve **end-to-end joint training** that:

1. **Preserves biological constraint satisfaction** — Zbio interventions remain valid after joint FT (M5.2-08 drift detection).
2. **Maximizes expressiveness** — M6.0-ResNet learns residual between biological prediction and ground truth.
3. **Unifies biological interpretability + residual expressiveness** — unified model inherits M5's biological causal structure and M6's singing-domain residual corrections.

### 1.3 Expected Outcome

A unified rendering model where:
- `final_output = M5_decoder_output + M6_residual_correction`
- Zbio manipulation produces interpretable biological effects (intervention test still effective).
- Style switching sounds natural with smooth transitions (no discontinuity).
- 5-minute+ continuous generation with no accumulated error.

### 1.4 Integration Architecture

```
user input (6D control stream)
        │
        ▼
┌───────────────────────────────────────────────────────────────┐
│  Bio-Latent-VAE v2 (M5)                                       │
│  ├── Zbio [B,T,32] grouped (glottal/airflow/resonance/expression) │
│  ├── M5.5 Decoder (Head A+B+C) → refined_dsp [B,T,6]         │
│  └── bio_aux [B,T,4] → LF physical parameters                 │
└───────────────────────────────────────────────────────────────┘
        │ refined_dsp [B,T,6]
        ▼
┌───────────────────────────────────────────────────────────────┐
│  DSS v6 Physics Engine (frozen)                               │
│  └── rendered_audio [B,T]                                    │
└───────────────────────────────────────────────────────────────┘
        │ rendered_audio
        ▼
┌───────────────────────────────────────────────────────────────┐
│  M6.0-ResNet v2 (residual renderer)                          │
│  └── residual_correction [B,T,6]                              │
└───────────────────────────────────────────────────────────────┘
        │
        ▼ refined_dsp + residual_correction
   final_output [B,T,6]
```

---

## 2. Architecture Integration Design

### 2.1 Why Residual Addition (Not Concatenation)

**Rationale:** The residual composition `final = refined_dsp + residual_correction` is the correct design choice over concatenation for three reasons:

| Design Choice | Pros | Cons | Decision |
|:--|:--|:--|:--|
| **Residual addition** | Gradient flows directly to both modules; M6 learns only what M5 cannot predict; output dimension unchanged; interpretable magnitude of correction | Requires aligned output spaces | ✅ **SELECTED** |
| Concatenation | Allows independent parameter spaces | Doubles output dimension; M6 may ignore M5 output; harder to regularize | ❌ REJECTED |
| Gated fusion | Learnable weighting | Introduces additional learnable parameters; less stable gradient flow | ❌ REJECTED |

**Key insight from M6.0-06:** The residual renderer learns "what the biological model cannot predict." This is the same principle as ResNet's residual connection — easier optimization because the network learns a perturbation rather than a full mapping.

### 2.2 Gradient Flow Through M5+M6

```
final_loss = L_joint(refined_dsp + residual_correction, ground_truth)

∂L/∂residual_correction → M6.0-ResNet backprop (standard)
∂L/∂refined_dsp         → M5.5 Decoder backprop (through addition)

∂L/∂M5.5 Decoder = ∂L/∂refined_dsp × ∂refined_dsp/∂Decoder
∂L/∂M5 Encoder   = ∂L/∂M5.5 Decoder × gradient through encoder (in Stage 2)
```

**Critical:** The gradient to M5.5 Decoder passes through the residual connection. This means M5 learns what residual is needed — if M6 learns to add positive residual, M5 learns to shift its prediction downward, and vice versa.

### 2.3 Key Design Decision: M5.5 Decoder Conditioned on Zbio

**Design principle:** The M5.5 decoder outputs a refined DSP prediction that is conditioned on Zbio (the biological latent space). The M6.0-ResNet learns the residual between this biologically-grounded prediction and the ground truth from the singing corpus.

```
Zbio [32D grouped]
    │
    ├──→ Decoder → refined_dsp  (biological prediction)
    │
    └──→ FiLM conditioning → M6.0-ResNet (residual branch)

ground_truth
    │
    └──→ L_residual = ground_truth − refined_dsp  (target for M6)
```

**Why this is correct:**
1. Zbio encodes interpretable biological factors (glottal closure, airflow, resonance, expression).
2. M5.5 Decoder maps biological factors → DSP parameters (grounded in physiology).
3. M6.0-ResNet learns corrections needed for singing-specific expressiveness beyond biological prediction.
4. HIL-01 (feedback_mapper) can adjust Zbio → re-render with biological interpretability preserved.

### 2.4 Module Responsibility Boundaries

| Module | Responsibility | Frozen During |
|:--|:--|:--|
| M5.0 Encoder | Compress 6D control → Zbio [32D] | Stage 1 |
| M5.5 Decoder (Head A) | Zbio → refined_dsp [6D] | Stage 1 (unfrozen) |
| M5.5 Decoder (Head B) | Zbio → bio_aux [4D] → LF physical params | Stage 1 (unfrozen) |
| M5.5 Decoder (Head C) | Zbio → auxiliary acoustic features | Stage 1 (unfrozen) |
| M6.0-ResNet v2 | Learn residual (ground_truth − refined_dsp) | Stage 1 |
| DSS v6 Engine | Physics rendering (frozen) | Never |

---

## 3. Two-Stage Training Protocol

### 3.1 Stage 1: Decoder-Only Fine-Tuning (M5.2-04)

**Goal:** Adapt the M5.5 decoder to the full training distribution with the joint loss, without disturbing the frozen Zbio space.

#### Frozen Parameters
```
M5.0 Encoder:          FROZEN
M5.5 Decoder (all):   UNFROZEN
M6.0-ResNet:           FROZEN
DSS v6 Engine:         FROZEN (not in training graph)
```

#### Loss Function
```
L_decoder = λ₁·L_acoustic + λ₂·L_bio_aux + λ₃·L_style
```

| Loss Term | Weight | Description |
|:--|:--|:--|
| L_acoustic | λ₁ = 1.0 | MSE on acoustic features (CPP, H1-H2, jitter, shimmer, spectral centroid) |
| L_bio_aux | λ₂ = 0.5 | MSE on biological auxiliaries (closure_quotient, collision_strength, turbulence_intensity, tract_posture) |
| L_style | λ₃ = 0.1 | Style classification loss (ensure style embedding discriminative) |

#### Learning Rate Schedule
```
Learning rate:  1e-5
Warmup:         1,000 steps (linear)
Total steps:    50,000 steps (~10-20 epochs on 45,592 pairs)
Optimizer:      AdamW (β=[0.9, 0.999], weight_decay=0.01)
LR scheduler:   CosineAnnealingLR (T_max=50,000, η_min=1e-6)
Gradient clip:   max_norm=1.0
Batch size:     32 (per GPU), 8×A100 → effective 256
```

#### Expected Convergence
- Stage 1 should converge within 10-20 epochs (30,000-50,000 steps).
- Convergence indicators:
  - L_acoustic < 0.05 (normalized MSE)
  - L_bio_aux < 0.02
  - Style classifier accuracy > 85%
- **Validation gate:** Run intervention test (Z_glottal +10% → closure_quotient change) every 5,000 steps.

#### Stage 1 Acceptance Criteria
- [ ] Decoder adapts to joint loss; convergence normal (loss curve smooth, no NaN).
- [ ] Zbio intervention test still effective (drift < 0.1 from baseline).
- [ ] Style switching produces noticeably different outputs.
- [ ] No severe loss oscillation after warmup.

### 3.2 Stage 2: Full-Parameter Fine-Tuning (M5.2-05)

**Goal:** End-to-end optimization of all M5 + M6 parameters for expressiveness, with progressive unfreezing to preserve Zbio structure.

#### Progressive Unfreezing Schedule

```
Phase A (0-30% of Stage 2):   Freeze M5 Encoder, train rest
Phase B (30-60% of Stage 2): Unfreeze M5 Encoder (lr=1e-6), train rest (lr=1e-5)
Phase C (60-100% of Stage 2): All unfrozen (lr=5e-6 for M5, 1e-5 for M6)
```

| Phase | M5 Encoder | M5.5 Decoder | M6.0-ResNet | M5 LR | M6 LR |
|:--|:--|:--|:--|:--|:--|
| A (0-30%) | Frozen | Train | Train | — | 1e-5 |
| B (30-60%) | Train | Train | Train | 1e-6 | 1e-5 |
| C (60-100%) | Train | Train | Train | 5e-6 | 1e-5 |

#### Loss Function (Stage 2)
```
L_joint = L_decoder + λ_residual·L_residual + λ_reg·L_zbio_regularization
```

| Loss Term | Weight Schedule | Description |
|:--|:--|:--|
| L_decoder | inherited from Stage 1 | acoustic + bio_aux + style |
| L_residual | Start: 0.5 → Middle: 1.0 → End: 1.0 | L1 on (ground_truth − refined_dsp) |
| L_zbio_regularization | Start: 0.0 → Middle: 0.05 → End: 0.1 | KL divergence on Zbio posterior (preserve biological interpretability) |

#### Zbio Regularization Weight Schedule
```
Step 0-30%:     λ_zbio = 0.0    (focus on expressiveness)
Step 30-60%:   λ_zbio = 0.05   (begin preserving structure)
Step 60-100%:  λ_zbio = 0.1    (strong Zbio preservation)
```

**Rationale:** The progressive Zbio regularization schedule allows the model to first optimize for expressiveness, then gradually protect the biological latent space structure. This prevents the model from "forgetting" the biological constraints during end-to-end optimization.

#### Learning Rate Schedule
```
Total Stage 2 steps:  100,000 steps (~20-40 epochs)
Optimizer:             AdamW (β=[0.9, 0.999], weight_decay=0.01)
Phase A scheduler:    ConstantLR (1e-5)
Phase B scheduler:    CosineAnnealingLR (T_max=40,000, η_min=1e-6)
Phase C scheduler:    CosineAnnealingLR (T_max=40,000, η_min=5e-7)
Gradient clip:        max_norm=1.0
Early stopping:       patience=5,000 steps on Zbio drift metric
```

#### Stage 2 Acceptance Criteria
- [ ] Full parameters converge; Zbio structure stays stable (drift < 0.2 from baseline).
- [ ] Expressiveness metrics improve over Stage 1.
- [ ] Long-sequence stability verified (5min+ with no accumulated error).
- [ ] Intervention test (Z_glottal +10%) still effective.
- [ ] Style switching smooth and natural.

---

## 4. Dataset Requirements (M5.2-03)

### 4.1 Minimum Dataset Composition

| Source | Pairs | Duration | Style Coverage | Status |
|:--|--:|--:|:--|:--|
| Opencpop | 3,240 | ~3.0 h | Mandarin singing | ✅ Existing |
| OpenSinger | 42,352 | 51.06 h | Multiple styles | ✅ M6.0-06 closed |
| AVID 6D | ~19 speakers | 6.99 h | Speech (EGG) | ✅ 19/19 downloaded, extraction pending |
| **Total** | **≥45,592** | **~60 h** | **10+ styles** | |

### 4.2 Style Coverage Verification

**Style label system v1** (from M6.0-06, 42,372 entries):
- `spk_id` + `gender` + `source` + acoustic features
- Coverage: breathy, bright, emotional, soft, powerful, etc.

**Style distribution check required (M5.2-03 gap analysis):**

| Style Category | Expected Coverage | Minimum Samples | Gap Analysis |
|:--|:--|:--|:--|
| Breathiness | breathy / normal / pressed | ≥500 per category | ❓ Need check |
| Brightness | bright / dark / neutral | ≥500 per category | ❓ Need check |
| Emotional | emotional / neutral | ≥200 per category | ❓ Need check |
| Power | powerful / soft | ≥500 per category | ❓ Need check |
| Gender | male / female | ≥5,000 per gender | ✅ M:16,454 / F:26,621 |
| Source | OpenSinger / Opencpop / AVID | ≥10,000 per source | ✅ OS:42,352 / OC:3,240 / AV:20 |

**Gap analysis task (M5.2-03):**
```python
# Verify style coverage
style_counts = style_labels.groupby(['gender', 'source', 'acoustic_breathiness']).size()
underrepresented = style_counts[style_counts < 100]
# Output: list of style categories requiring augmentation
```

### 4.3 Data Augmentation Strategy

If style gaps are identified:

1. **Cross-style mixing:** Blend utterances from different styles with style vector interpolation.
2. **Pitch shifting:** ±2 semitones (limited to preserve naturalness).
3. **Time stretching:** ±5% (preserve pitch, modify tempo).
4. **Dynamic range compression:** Simulate soft/powerful variations.
5. **Breathiness injection:** Add filtered noise to simulate breathy style.

---

## 5. Loss Function Design

### 5.1 Joint Loss Components

```python
L_joint = w1 * L_acoustic + w2 * L_bio_aux + w3 * L_residual + w4 * L_zbio_regularization + w5 * L_style
```

| Component | Weight | Formula | Description |
|:--|:--|:--|:--|
| L_acoustic | w1 = 1.0 | MSE(φ(pred), φ(target)) | MSE on acoustic features (f0, CPP, H1-H2, jitter, shimmer, spectral centroid) |
| L_bio_aux | w2 = 0.5 | MSE(bio_aux_pred, bio_aux_target) | MSE on biological auxiliaries |
| L_residual | w3 = 0.5→1.0 | L1(gt − (refined_dsp + M6_correction)) | L1 loss on residual |
| L_zbio_regularization | w4 = 0.0→0.1 | KL(q(z\|c) ‖ p(z)) | KL divergence on Zbio posterior |
| L_style | w5 = 0.1 | CE(style_pred, style_target) | Style classification loss |

### 5.2 Acoustic Feature Set (L_acoustic)

| Feature | Source | Extraction | Weight |
|:--|:--|:--|:--|
| f0_mean | OpenSinger annotation | Direct | 1.0 |
| f0_std | OpenSinger annotation | Direct | 0.5 |
| cpp_db | Parselmouth v4 | numpy cepstrum | 0.5 |
| H1-H2_db | Parselmouth | Harmonic extraction | 1.0 |
| jitter_local | Parselmouth | Period variation | 0.5 |
| shimmer_local | Parselmouth | Amplitude variation | 0.5 |
| spectral_centroid | Parselmouth | FFT weighted mean | 0.3 |

### 5.3 Weight Schedule During Stage 2

```
Stage 2 Timeline (% of 100k steps):
        0%          30%          60%         100%
        │            │            │            │
w1:     ├────────────┼────────────┼────────────┤  1.0 (constant)
w2:     ├────────────┼────────────┼────────────┤  0.5 (constant)
w3:     ├────────────┼────────────┼────────────┤  0.5 → 1.0 (increase)
w4:     ├────────────┼────────────┼────────────┤  0.0 → 0.1 (increase)
w5:     ├────────────┼────────────┼────────────┤  0.1 (constant)
```

### 5.4 Zbio Regularization Formula

```python
def zbio_kl_regularization(mu, logvar, prior_mu=0.0, prior_logvar=0.0):
    """
    KL divergence between learned Zbio posterior and standard Gaussian prior.
    Encourages Zbio to stay close to the prior, preserving biological interpretability.
    """
    prior_var = torch.exp(prior_logvar)
    posterior_var = torch.exp(logvar)
    
    kl = 0.5 * (
        prior_logvar - logvar 
        + (posterior_var + (mu - prior_mu)**2) / prior_var
        - 1.0
    )
    return kl.sum(dim=-1).mean()
```

---

## 6. Zbio Semantic Drift Detection (M5.2-08)

### 6.1 Critical Requirement

**After joint FT, the Zbio intervention test must still be valid.** The biological interpretability of Zbio is the core value proposition — if users cannot reliably adjust Z_glottal → closure_quotient, the entire M5 module is invalidated.

### 6.2 Baseline from M5.5-10

| Intervention | Expected Effect | Baseline ΔR² |
|:--|:--|:--|
| Z_glottal +10% | Measurable change in closure_quotient | −0.340 (M5.5-05) |
| Z_airflow +10% | Measurable change in turbulence_intensity | −0.105 (M5.5-05) |

These baselines are captured in `m55_zbio_freeze.json` v1.1 (ckpt `7fbbc64d3ae38b54`).

### 6.3 Detection Protocol

```python
def detect_zbio_semantic_drift(checkpoint_path, baseline_path, drift_threshold=0.2):
    """
    Detect if Zbio structure has drifted after joint fine-tuning.
    
    Args:
        checkpoint_path: Joint FT checkpoint to evaluate
        baseline_path:   M5.5-10 Zbio freeze baseline
        drift_threshold: Alert if ΔR² changes by >0.2
        
    Returns:
        drift_score: Maximum absolute ΔR² change from baseline
        is_drifted:  True if drift_score > drift_threshold
        report:      Detailed comparison per intervention
    """
    # 1. Load baseline Zbio intervention results
    baseline = load_json(baseline_path)  # Z_glottal→CQ, Z_airflow→turb
    
    # 2. Load joint FT checkpoint
    model = load_joint_model(checkpoint_path)
    
    # 3. Run intervention tests on joint model
    joint_results = run_intervention_tests(model)
    
    # 4. Compute drift
    drift_glottal = abs(joint_results['Z_glottal_dR2'] - baseline['Z_glottal_dR2'])
    drift_airflow = abs(joint_results['Z_airflow_dR2'] - baseline['Z_airflow_dR2'])
    
    drift_score = max(drift_glottal, drift_airflow)
    is_drifted = drift_score > drift_threshold
    
    return drift_score, is_drifted
```

### 6.4 Intervention Test Battery

| Test ID | Intervention | Target Observable | Baseline | Tolerance |
|:--|:--|:--|:--|:--|
| IT-01 | Z_glottal +10% | closure_quotient Δ | −0.340 | ±0.2 |
| IT-02 | Z_glottal −10% | closure_quotient Δ | +0.340 | ±0.2 |
| IT-03 | Z_airflow +10% | turbulence_intensity Δ | −0.105 | ±0.2 |
| IT-04 | Z_airflow −10% | turbulence_intensity Δ | +0.105 | ±0.2 |
| IT-05 | Z_resonance +10% | tract_posture Δ | Directional | ±0.2 |
| IT-06 | Z_expression +10% | vibrato_depth Δ | Directional | ±0.2 |

### 6.5 Rollback Protocol

```
Zbio Drift Detection Timeline:
    
    Checkpoint saved at steps:
    ├── 5,000    → IT-01..06 → drift_score = 0.05 → ✅ CONTINUE
    ├── 10,000   → IT-01..06 → drift_score = 0.08 → ✅ CONTINUE
    ├── 15,000   → IT-01..06 → drift_score = 0.22 → ⚠️ ALERT (threshold exceeded)
    ├── 20,000   → IT-01..06 → drift_score = 0.25 → ⚠️ ALERT
    ├── 25,000   → IT-01..06 → drift_score = 0.28 → 🚨 ROLLBACK TRIGGERED
    
    Rollback to: checkpoint at step 10,000 (last safe checkpoint)
```

**Rollback trigger:** If 3 consecutive checkpoints show drift > 0.2, rollback to last safe checkpoint.

---

## 7. Expressiveness Evaluation (M5.2-06)

### 7.1 Style Switching Test

**Protocol:**
1. Take identical control sequence (same Zbio, same f0, same phonemes).
2. Change style label (e.g., breathy → bright).
3. Render both outputs.
4. Verify: outputs differ noticeably but transition smoothly.

```python
def style_switching_test(model, control_seq, style_a, style_b):
    """
    Test style switching naturalness.
    
    Returns:
        style_diff:     Spectral distance between style-switched outputs
        transition_smoothness:  Spectral continuity during transition
        is_natural:     True if style_diff > threshold AND transition_smoothness < threshold
    """
    # Render with style A
    output_a = model.render(control_seq, style=style_a)
    
    # Render with style B
    output_b = model.render(control_seq, style=style_b)
    
    # Compute metrics
    style_diff = spectral_distance(output_a, output_b)
    transition_smoothness = compute_smoothness(output_a, output_b)
    
    # Acceptance criteria
    is_natural = (style_diff > 3.0) and (transition_smoothness < 0.5)
    
    return style_diff, transition_smoothness, is_natural
```

### 7.2 Style Classifier Accuracy

**Goal:** Style embedding must be discriminative enough for downstream tasks.

```python
# Train style classifier on rendered outputs
style_classifier = StyleClassifier(input_dim=128, num_styles=8)

# Accuracy metrics
accuracy = correct / total
# Target: >85% accuracy on held-out style classification
```

### 7.3 Diversity Metrics

| Metric | Formula | Target |
|:--|:--|:--|
| Intra-style diversity | Var(outputs \| same_style) | < 0.1 |
| Inter-style diversity | Var(outputs \| different_styles) | > 1.0 |
| Style separation | Fisher discriminant ratio | > 5.0 |

### 7.4 FID Score Between Styles

```python
# Compute FID between style distributions
fid_breathy_bright = compute_fid(
    real_activations(style='breathy'),
    generated_activations(style='bright')
)
# Target: FID > 50 (distinct distributions)
```

---

## 8. Long-Sequence Stability (M5.2-07)

### 8.1 Test Protocol

Generate 5-minute continuous singing and monitor for accumulated errors:

```python
def long_sequence_stability_test(model, duration_minutes=5):
    """
    Stress test for long-sequence stability.
    
    Args:
        model:           Joint FT model
        duration_minutes: Duration of generated sequence
        
    Returns:
        pitch_drift:     Accumulated pitch deviation at t=5min
        energy_drift:    Accumulated energy deviation
        spectral_drift:  Accumulated spectral centroid deviation
        is_stable:       True if all drifts < threshold
    """
    # Generate 5-minute sequence
    output = model.generate(duration_s=duration_minutes * 60)
    
    # Segment into 1-minute chunks
    chunks = split(output, duration_minutes)
    
    # Compute metrics per chunk
    pitch_drift = measure_pitch_drift(chunks)
    energy_drift = measure_energy_drift(chunks)
    spectral_drift = measure_spectral_centroid_drift(chunks)
    
    # Acceptance criteria (from M5.5-08)
    is_stable = (
        (pitch_drift < 10.0) and    # cents
        (energy_drift < 3.0) and     # dB
        (spectral_drift < 100.0)     # Hz
    )
    
    return pitch_drift, energy_drift, spectral_drift, is_stable
```

### 8.2 Stability Metrics

| Metric | Measurement | Threshold | Source |
|:--|:--|:--|:--|
| Pitch drift | f0 deviation at t=5min vs t=0 | < 10 cents | M5.5-08 baseline |
| Energy drift | RMS deviation at t=5min vs t=0 | < 3 dB | M5.5-08 baseline |
| Spectral centroid drift | SC deviation at t=5min vs t=0 | < 100 Hz | M5.5-08 baseline |
| 90s stability | Drift over 90s generation | < 8.16% | M5.5-08 baseline |

### 8.3 Acceptance Criteria

- [ ] No noticeable artifacts after 3 minutes.
- [ ] Pitch, energy, and spectral centroid remain within thresholds.
- [ ] Zbio intervention effects remain consistent throughout the sequence.

---

## 9. HIL Integration During Joint FT

### 9.1 HIL-01: feedback_mapper → Zbio adjustments

**During training:** Not active during training itself.

**During inference (post-joint FT):**
```
Human feedback
    │
    ├──→ feedback_mapper (learned or rule-based)
    │
    ├──→ Zbio adjustment (e.g., "more breathy" → Z_airflow +10%)
    │
    └──→ Re-render with adjusted Zbio
```

**Key property:** The feedback_mapper relies on Zbio being interpretable. M5.2-08 ensures this interpretability is preserved after joint FT.

### 9.2 HIL-02: A/B preference → Expression Reward Model

**Timeline:**
- Captured during M6.0-07 (first renderings).
- Expression RM trained at M5.2 (concurrent with joint FT).

**Integration as training term:**
```python
def expression_reward_loss(preferred_output, rejected_output, reward_model):
    """
    L_expression = -log R(preferred | feedback)
    
    Encourages the model to generate outputs that match human preference.
    """
    r_preferred = reward_model(preferred_output)
    r_rejected = reward_model(rejected_output)
    
    # Reward difference loss (contrastive)
    loss = -torch.log(torch.sigmoid(r_preferred - r_rejected))
    
    return loss.mean()
```

**Full joint loss with HIL-02:**
```python
L_full = L_joint + λ_expression * L_expression
# λ_expression = 0.1 (tuned on validation set)
```

### 9.3 HIL-03: A10 guardrail monitoring

**Active throughout joint FT inference evaluation:**
- Monitors spectral centroid + SingMOS during HIL-01 sessions.
- Alerts if output exceeds A10 thresholds (e.g., spectral centroid > 4000 Hz = harsh artifact).
- Blocks rendering if guardrail violation detected.

---

## 10. Implementation Plan

### 10.1 Task Dependency Graph

```
M5.2-01 (joint graph)
    │
    ├──→ M5.2-02 (LR schedule)
    │         │
    │         └──→ M5.2-03 (dataset augmentation)
    │                   │
    │                   ├──→ M5.2-04 (Stage-1)
    │                   │         │
    │                   │         └──→ M5.2-05 (Stage-2)
    │                   │                   │
    │                   │                   ├──→ M5.2-06 (expressiveness eval) [parallel]
    │                   │                   ├──→ M5.2-07 (long-seq stability) [parallel]
    │                   │                   └──→ M5.2-08 (Zbio drift detection) [parallel]
    │                   │                             │
    │                   │                             └──→ M5.2-09 (inference optimization) [sequential]
    │                   │                                           │
    │                   │                                           └──→ M5.2-10 (final acceptance)
    │                   │
    │                   └──→ M5.2-06 (expressiveness eval) [can run with partial data]
    │
    └──→ M5.2-04 (Stage-1) [can start after M5.2-02]
```

### 10.2 Compute Budget

| Stage | Duration | GPUs | Total GPU-hours | Notes |
|:--|:--|:--|:--|:--|
| Stage 1 (Decoder-only FT) | 50,000 steps | 8×A100 | ~24 | 30 sec/step |
| Stage 2 (Full-param FT) | 100,000 steps | 8×A100 | ~72 | 45 sec/step (larger model) |
| Zbio drift detection | Per checkpoint | 1×A100 | ~4 | 10 checkpoints × 0.4 hr |
| Expressiveness eval | Per checkpoint | 1×A100 | ~2 | Style switching + FID |
| **Total** | | | **~102 GPU-hours** | |

### 10.3 Implementation Checklist

| Task ID | Task | Owner | Duration | Notes |
|:--|:--|:--|:--|:--|
| M5.2-01 | Build the M5+M6 joint training compute graph | Algorithm engineer | 1 week | Key: gradient flow verification |
| M5.2-02 | Design joint FT LR schedule | Algorithm engineer | 1 day | Progressive unfreezing schedule |
| M5.2-03 | Dataset expansion and augmentation | Data engineer | 2 weeks | ≥10 singing styles |
| M5.2-04 | Stage-1 joint FT | Algorithm engineer | 2 weeks | Decoder-only fine-tuning |
| M5.2-05 | Stage-2 joint FT | Algorithm engineer | 4 weeks | Full-parameter fine-tuning |
| M5.2-06 | Expressiveness-diversity evaluation | Evaluation engineer | 1 week | Style switching natural |
| M5.2-07 | Long-sequence stability stress test | Evaluation engineer | 1 week | 5min+ generation |
| M5.2-08 | Zbio semantic-drift detection | Algorithm engineer | 1 week | After M5.2-05 |
| M5.2-09 | Inference-performance optimization | Systems engineer | 2 weeks | Quantization/pruning |
| M5.2-10 | Final acceptance and project retrospective | Project manager | 1 week | All milestones met |

**Total estimated timeline:** ~14 weeks from M6.0 complete.

---

## 11. Risk Register

| Risk | Likelihood | Impact | Mitigation | Status |
|:--|:--|:--|:--|:--|
| **M6.0-ResNet dominates M5 decoder** | Medium | M5 biological interpretability lost | Stronger weight on L_bio_aux (w2=0.5→0.8); Zbio regularization (w4=0.1) | Monitor G-gates during Stage 2 |
| **Zbio semantic drift during Stage-2** | Medium | Intervention test fails; entire M5 invalidated | M5.2-08 drift detection + rollback protocol; progressive Zbio regularization | Checkpoint every 5k steps |
| **Style switching discontinuity** | Low | Expressiveness goal not met | L_style loss (w5=0.1); human eval during M5.2-06 | ABX test with human evaluators |
| **Dataset style imbalance** | Medium | Some styles not learned | M5.2-03 data augmentation; style-balanced sampling | Gap analysis in M5.2-03 |
| **GPU resource conflict with M6.0-B GAN** | High | Timeline delay | Stage-1 can run on single GPU; GAN on separate node | Stage-1 on 1×A100; Stage-2 on 8×A100 |
| **M6.0-ResNet not learning residual** | Low | M6 provides no benefit | Monitor L_residual magnitude; verify gradient flow | Per-step logging |
| **Stage-2 catastrophic forgetting** | Medium | Stage-1 gains lost | Conservative LR schedule; Zbio regularization | Early stopping on drift |
| **Compute budget overrun** | Medium | Timeline delay | Monitor GPU-hours per stage; checkpointing | Budget: 102 GPU-hours |

---

## 12. Acceptance Criteria (from Checklist)

### M5.2-01: Joint Training Compute Graph
- [ ] Gradients backpropagate normally to M5 encoder through residual connection.
- [ ] Loss components (L_acoustic, L_bio_aux, L_residual, L_zbio, L_style) all computed correctly.
- [ ] Zbio intervention gradient path verified.

### M5.2-02: Learning Rate Schedule
- [ ] No severe loss oscillation after M5 frozen layers unfreeze.
- [ ] Progressive unfreezing schedule (Phase A→B→C) implemented correctly.
- [ ] Zbio regularization weight schedule (0.0→0.1) implemented correctly.

### M5.2-04: Stage-1 Convergence
- [ ] Decoder adapts to joint loss; convergence normal (loss curve smooth, no NaN).
- [ ] L_acoustic < 0.05, L_bio_aux < 0.02, style classifier > 85%.
- [ ] Zbio intervention test still effective (drift < 0.1 from baseline).

### M5.2-05: Stage-2 Convergence
- [ ] Full parameters converge; Zbio structure stays stable (drift < 0.2 from baseline).
- [ ] Expressiveness metrics improve over Stage-1 (FID between styles > 50).
- [ ] Style switching smooth and natural (ABX test with human evaluators).

### M5.2-06: Expressiveness Evaluation
- [ ] Style switching test: outputs differ noticeably but transition smoothly.
- [ ] Style classifier accuracy > 85% on rendered outputs.
- [ ] FID between styles > 50.
- [ ] Intra-style diversity < 0.1, inter-style diversity > 1.0.

### M5.2-07: Long-Sequence Stability
- [ ] Continuous 5min generation with no accumulated error.
- [ ] Pitch drift < 10 cents, energy drift < 3 dB, spectral drift < 100 Hz.
- [ ] Zbio intervention effects consistent throughout sequence.

### M5.2-08: Zbio Drift Detection
- [ ] Intervention test (Z_glottal +10%) still effective (ΔR² within ±0.2 of baseline).
- [ ] Rollback protocol functional (3 consecutive drift > 0.2 → rollback).
- [ ] Last safe checkpoint identified and recorded.

### M5.2-09: Inference Optimization
- [ ] Quantization: INT8 inference achieves < 5% quality degradation.
- [ ] Pruning: 30% weight sparsity with < 5% quality degradation.
- [ ] Inference latency meets real-time requirements (< 10ms per frame on CPU).

### M5.2-10: Final Acceptance
- [ ] All milestones M5.2-01 through M5.2-09 verified.
- [ ] Close-out report delivered.
- [ ] HIL integration validated (HIL-01, HIL-02, HIL-03).
- [ ] Documentation updated (README.md, PROJECT_ARTIFACT_INDEX.md).

---

## 13. Appendix: Reference Documents

| Document | Location | Role |
|:--|:--|:--|
| docs/checklists/Project_Causality_M5_M6_Execution_Checklist.md | root | Phase M5/M6 task dependencies |
| DSS_M5.0_Bio_Latent_VAE_Verification_Report.md | docs/reports/ | M5.0 architecture and verification |
| DSS_M5.5.11_M6.0_Hook_Corrective_Release_Report.md | docs/reports/ | M5.5.11 Zbio freeze v1.1 |
| DSS_M6.0_06_Track_B_Data_Ingestion_Report.md | docs/reports/ | M6.0-06 corpus ingestion |
| docs/design/DSS_M5.5_Interface_Protocol_v1.0.md | docs/ | M5.5 ↔ DSS Engine interface |
| docs/design/DSS_M5.5_Adversarial_Decoupling_Permutation_Baseline.md | docs/ | G-gate verification methodology |
| docs/design/DSS_Theory_Framework_and_Learner_Design.md | docs/ | DSS theoretical framework |
| m55_zbio_freeze.json v1.1 | DSS_project/checkpoints/ | Zbio freeze baseline (ckpt 7fbbc64d3ae38b54) |

---

## 14. Revision History

| Version | Date | Author | Changes |
|:--|:--|:--|:--|
| 0.1 | 2026-09-08 | Algorithm Engineer | Initial draft |
