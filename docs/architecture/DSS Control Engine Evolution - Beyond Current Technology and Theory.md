
# DSS Control Engine Evolution: Beyond Current Technology and Theory

Based on the current DSS documentation, the project has reached an unusual but valuable point: it has **solved controllability before solving realism**. Most singing synthesis systems historically optimize the opposite direction — maximize perceptual similarity first, then attempt weak controllability afterward.

The next generation of DSS should not simply "improve the DSP engine." The deeper opportunity is to redefine the relationship between:

- **physical causality**
    
- **perceptual representation**
    
- **learned acoustic priors**
    
- **parameter semantics**
    

The current architecture has already discovered two important laws:

1. **Frozen neural latent spaces cannot reliably accept physical control injection.**  
    M2/M2.1 demonstrated that control signal exists, but the frozen VITS interface creates a control-naturalness tradeoff.
    
2. **Pure DSP cannot recover missing vocal realism through post-processing.**  
    The enhancement layer experiment showed that adding filtering/compression/noise shaping reduced MOSNet from the 2.52 baseline to 1.23 and damaged control observability.
    

Therefore, the next architecture should not be:

> Better DSP → better voice

It should become:

> **Causal physical controller + learned biological/acoustic renderer**

---

# 1. Solve Parameter Independence First: Move from "Parameter Separation" to "Causal Ownership"

## Current problem

M3.2 discovered:

- larynx → F0 leakage: 232 cents
    
- tension → F0 leakage: 35.5 cents
    

The current architecture shares a backbone among the six control heads.

This is not merely a neural network problem.

It reveals a deeper issue:

> The model does not understand that different physical mechanisms have different ownership over acoustic dimensions.

A future DSS should abandon the idea of independent output heads attached to a shared latent.

---

# Direction A: Physical Causal Graph Architecture (Recommended)

Instead of:

```
6D parameters
       |
       ↓
 Shared Neural Backbone
       |
       ↓
 Acoustic outputs
```

Move to:

```
             Human Vocal System Graph


Airflow
   |
   ↓
Glottal Excitation
   |
   +------ Vocal Fold Tension
   |
   +------ Larynx Position
              |
              ↓
        Vocal Tract Geometry
              |
              ↓
        Resonance/Formants


F0 Controller
   |
   ↓
Pitch trajectory


Attack Controller
   |
   ↓
Transient dynamics
```

Each parameter owns a causal subsystem.

The model should not learn:

> "Which output should this parameter affect?"

It should learn:

> "Given this physical mechanism, what secondary effects are allowed?"

---

## Implementation

Introduce a **Causal Constraint Layer**:

For each parameter:

Pi→Ai+ϵP_i \rightarrow A_i + \epsilon

where:

- PiP_i = physical parameter
    
- AiA_i = intended acoustic observables
    
- ϵ\epsilon = permitted secondary effects
    

Example:

### Tension

Allowed:

- spectral centroid ↑
    
- H1/H2 change
    
- brightness change
    

Forbidden:

- F0 drift > threshold
    

### Larynx

Allowed:

- formant movement
    
- timbre shift
    

Forbidden:

- pitch movement
    

The training objective becomes:

L=Laudio+λLidentity+μLcausalL = L_{audio} + \lambda L_{identity} + \mu L_{causal}

where:

Lcausal=∑forbidden∣∂yj∂pi∣L_{causal} = \sum forbidden|\frac{\partial y_j}{\partial p_i}|

This directly penalizes leakage.

---

# 2. Replace "Independent Parameters" with an Acoustic Coordinate System

The current six dimensions are still human-engineering concepts:

- airflow
    
- tension
    
- larynx
    
- resonance
    
- attack
    
- vibrato
    

But the human voice does not operate in six independent sliders.

The deeper problem:

> The chosen coordinate system is not orthogonal in human perceptual space.

A more advanced DSS should discover a **voice manifold coordinate system**.

---

# Direction B: Learn a Biological Latent Space

Instead of:

```
Physical Parameters
        ↓
Waveform
```

Use:

```
Physical Parameters
        ↓
Biological State Vector
        ↓
Acoustic Rendering
        ↓
Waveform
```

Example hidden state:

```
Vocal State:

{
 glottal closure,
 tissue stiffness,
 air pressure,
 vocal tract shape,
 resonance coupling,
 breath turbulence,
 muscular activation
}
```

The six user-facing controls become projections:

Control=f(BiologicalState)Control = f(BiologicalState)

This gives two advantages:

1. Internal representation can be physically richer.
    
2. User controls remain simple.
    

---

# 3. Introduce a "Digital Vocal Anatomy Simulator"

The current DSS is already moving toward this idea.

The theoretical framework evolved from waveform manipulation toward physical ownership and differentiable pathways. The verification report notes that the final DSS state achieved six-dimensional identity while using LF glottal modeling and differentiable vocal tract components.

The next leap is:

## Current DSS

```
Parameter
   ↓
DSP Equation
   ↓
Audio
```

## Future DSS

```
Parameter
   ↓
Virtual Vocal Anatomy
   ↓
Biomechanical Simulation
   ↓
Acoustic Field
   ↓
Renderer
```

---

Possible modules:

## 3.1 Vocal Fold Physics Module

Model:

- mass
    
- stiffness
    
- collision
    
- mucosal wave
    

Not necessarily full finite-element simulation.

A reduced-order model:

Fvocal=g(m,k,c,Pair)F_{vocal} = g(m,k,c,P_{air})

would already create much richer variation.

---

## 3.2 Vocal Tract Dynamic Model

Current resonance models are relatively static.

Future:

```
Tongue position
Jaw opening
Larynx height
Pharyngeal expansion
Soft palate
```

drive:

- formant movement
    
- spectral texture
    
- vowel transitions
    

This is where singing realism comes from.

---

# 4. Solve Naturalness Through Hybrid Rendering

The project already reached the correct conclusion:

The control engine should not be the singer.

The rendering layer should be.

The roadmap defines this split:

- Control layer = sheet music generator
    
- Rendering layer = singer
    

The next step should be:

## Neural Rendering with Physical Conditioning

Architecture:

```
DSS Control Stream
       |
       ↓
Physical Embedding Encoder
       |
       ↓
Neural Vocoder
       |
       ↓
Audio
```

Important:

The neural renderer should not invent control.

It should only add:

- breath texture
    
- micro instability
    
- tissue noise
    
- resonance complexity
    
- singer identity
    

---

# 5. Add a "Naturalness Residual Field"

A powerful future direction:

Do not ask the neural network to generate audio.

Ask it to generate the missing difference:

Audiohuman=Audiophysics+ResidualAudio_{human} = Audio_{physics} + Residual

Architecture:

```
DSS waveform
      |
      |
      +------ Neural Residual Model
                 |
                 ↓
          Human vocal texture
```

The neural component learns:

- missing harmonics
    
- noise structure
    
- micro timing variation
    

while DSS preserves:

- pitch
    
- expression
    
- physical meaning
    

This avoids the VITS failure mode.

---

# 6. Replace MOS Optimization with Perceptual Physics

The project already discovered MOSNet is dangerous as a direct objective.

The documentation identifies A10:

> optimizing physical identity can converge toward mathematically precise but perceptually mechanical output.

Therefore future optimization should use:

## Multi-domain perceptual loss

Not:

Loss=MOSNetLoss = MOSNet

Instead:

Loss=αLphysical+βLspectral+γLhuman+δLstyleLoss= \alpha L_{physical} + \beta L_{spectral} + \gamma L_{human} + \delta L_{style}

Where:

### Physical loss

Maintains control.

### Spectral loss

Maintains timbre.

### Human loss

Maintains realism.

### Style loss

Maintains singer identity.

---

# 7. New Research Direction: "Foundation Model for Voice Mechanics"

A truly beyond-state-of-the-art direction:

Build a pre-trained biological voice model.

Training data:

- singers
    
- speakers
    
- vocal exercises
    
- sustained vowels
    
- articulation sequences
    

Learning target:

Not waveform prediction.

Learning target:

Audio→LatentVocalStateAudio \rightarrow Latent Vocal State

Then DSS becomes:

```
Human recording
       ↓
Voice Anatomy Encoder
       ↓
Universal Vocal State Model
       ↓
DSS Controller
       ↓
New song
```

This would solve:

- singer transfer
    
- expression transfer
    
- controllability
    

simultaneously.

---

# Recommended Development Roadmap

## Phase M4 — Control Core v1.1

Goal:

Remove leakage.

Tasks:

1. Replace shared backbone.
    
2. Implement causal ownership modules.
    
3. Add Jacobian leakage penalties.
    
4. Re-run M3.2.
    

Acceptance:

- cross-parameter leakage < 5 cents equivalent
    
- 6D identity ≥0.99
    

---

## Phase M5 — Biological Latent Expansion

Goal:

Increase expressive power.

Tasks:

- vocal fold state model
    
- dynamic vocal tract
    
- breath turbulence model
    

Acceptance:

- maintain control identity
    
- expand perceptual dimensions
    

---

## Phase M6 — Neural Rendering Integration

Goal:

Human realism.

Architecture:

```
DSS Control Core
        +
Neural Residual Renderer
        ↓
Singing Voice
```

Acceptance:

- SingMOS >3.5
    
- no control regression
    

---

# Final Strategic Recommendation

The ultimate DSS architecture should become:

```
              User Intent
                  |
                  ↓
          Physical Control Layer
          ("Voice Physics Brain")
                  |
                  ↓
          Biological State Model
          ("Virtual Vocal Anatomy")
                  |
                  ↓
          Neural Residual Renderer
          ("Human Texture Generator")
                  |
                  ↓
               Singing
```

The current project has already solved the hardest conceptual part: **making voice controls real instead of decorative**.

The next breakthrough is not a better synthesizer.

It is creating the first system where:

> **Every acoustic change has a causal owner, every physical parameter has a measurable perceptual effect, and neural generation is constrained to complete humanity rather than replace controllability.**

That is the direction where DSS could move beyond existing singing synthesis paradigms.