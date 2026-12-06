
# Evaluation of DSS Verification Report, Code, and Data

## Executive assessment

**Overall maturity: high for a research prototype, but not yet a production-ready vocal synthesis system.**

The verification package shows something important: **the DSS control theory is substantially validated**, while the **naturalness problem has been correctly isolated as an architectural boundary problem rather than an optimization problem**.

My evaluation:

|Category|Assessment|
|---|--:|
|Experimental methodology|★★★★★|
|Reproducibility|★★★★★|
|Control semantics|★★★★☆|
|Parameter independence|★★★☆☆ → improving|
|Verification rigor|★★★★☆|
|Data coverage|★★★☆☆|
|Code architecture|★★★★☆|
|Vocal realism|★★☆☆☆|
|Research value|★★★★★|

The most important conclusion:

> The project has successfully created a controllable vocal physics engine. It has not yet created a human singing generator.

That distinction is now experimentally demonstrated.

---

# 1. Verification Report Evaluation

## 1.1 Strong point: the report discovered the real bottleneck

The strongest part of the verification work is that it avoided the common failure mode:

> "The model sounds bad → add more losses → train longer."

Instead, the report established three independent facts:

### A. Control identity is solved

The final corrected report shows:

- f0 identity: 0.996 correlation / 0.98 gain
    
- remaining five dimensions: 1.000 correlation / 0.99–1.00 gain
    

This is excellent.

The control layer is no longer a vague latent manipulation system. It has measurable ownership.

---

### B. Airflow ownership is solved

The loudness orthogonalization work is particularly good.

The report shows:

- airflow → RMS correlation: 0.967
    
- RMS no longer depends strongly on other dimensions
    

This validates the A6 principle:

> One physical parameter should own one acoustic responsibility.

This is probably the most important architectural success.

---

### C. Pure DSP naturalness ceiling is experimentally confirmed

The most valuable discovery is not the MOSNet number.

It is this:

> Better physical correctness pushed the waveform further away from natural singing.

The final report states:

- fully converged v6:
    
    - identity ≈1.0
        
    - MOSNet −1.43
        

while an intermediate checkpoint achieved ~2.5 MOSNet.

This demonstrates a fundamental tradeoff:

```
Physical accuracy ↑
        |
        |
        ↓
Perceptual naturalness ↓
```

for this class of deterministic synthesis.

This is a major research finding.

---

# 2. Code Architecture Evaluation

## 2.1 Current v6 architecture

The frozen engine consists of:

- LF glottal model
    
- dual-formant tract
    
- RMS normalization
    

The release tag documents:

```
DSS v6
LF glottal + dual-formant tract + RMS normalizer
```

The frozen artifact list includes:

- `dss_model_v6.py`
    
- differentiable glottal module
    
- control stream
    
- training/evaluation scripts
    

This is good engineering discipline.

---

## 2.2 The original adapter problem was correctly diagnosed

The M3-001 issue:

> shared backbone → hidden representation leakage

was real.

The measurement:

- tension → f0: 31.7 cents
    
- airflow → f0: 51.3 cents
    
- larynx → f0: 46.8 cents
    
- omega → f0: 84.9 cents
    
- attack → f0: 55.4 cents
    

is documented.

The cross-talk matrix confirms the same values.

This was not noise. The architecture caused it.

---

# 3. Adapter v2 Evaluation

## 3.1 Shared shallow + independent deep heads

The proposed fix:

```
6D input
 |
shared shallow layers
 |
six independent deep heads
```

is a reasonable compromise.

The code explicitly removes shared deep layers:

> "6 independent deep heads structurally eliminate the shared-deep-layer leakage"

Advantages:

- keeps nonlinear capacity
    
- avoids complete parameter isolation
    
- maintains interface compatibility
    

The training schedule is also sensible:

Stage 1:

- identity
    
- hidden orthogonality
    

Stage 2:

- Jacobian penalty
    

Stage 3:

- stronger Jacobian penalty
    

---

## 3.2 However: it is not mathematically independent

This is the key criticism.

The v2 adapter says:

> independent deep heads

but all heads still receive:

```
shared backbone output
```

The code:

```python
h = self.backbone(...)
o = {k: head(h)}
```

Therefore:

The heads are independent **after the bottleneck**, but the representation is already mixed.

The Jacobian penalty helps:

∂yi∂xj≈0\frac{\partial y_i}{\partial x_j}\approx0

but it is still learned independence, not structural independence.

---

# 4. Diagonal Adapter Evaluation

The diagonal adapter is actually a more radical solution.

Architecture:

```
x1 → MLP1 → y1

x2 → MLP2 → y2

...

x6 → MLP6 → y6
```

The code states:

> cross-dim input-Jacobian is EXACTLY zero by construction

This is mathematically cleaner.

The forward path confirms:

```python
f0 = head(c[:,0])
tension = head(c[:,1])
airflow = head(c[:,2])
...
```

This achieves true ownership.

---

## But there is a tradeoff

The diagonal adapter assumes:

Outputi=f(Inputi)Output_i=f(Input_i)

The human voice is not actually like this.

For example:

Increasing tension naturally affects:

- F0
    
- spectral tilt
    
- brightness
    
- phonation
    

So perfect independence may become physically unrealistic.

The better future solution is:

## Causal independence, not numerical independence

Meaning:

Allowed:

```
tension
 |
 +--> brightness
 +--> H1-H2
 +--> small F0 tendency
```

Forbidden:

```
tension
 |
 +--> arbitrary pitch movement
```

The current system is moving toward this, but not there yet.

---

# 5. Data Evaluation

## 5.1 Strength: good synthetic verification coverage

The verification methodology is rigorous:

Cross-talk measurement:

- 21-point sweep
    
- four contexts
    
- maximum drift calculation
    

This is much stronger than random testing.

---

## 5.2 Weakness: insufficient vocal distribution

The largest data weakness:

The training distribution is narrow.

The frozen release shows:

F0:

- mean: 439.97 Hz
    
- std: 50.56 Hz
    

This means the model learned:

```
central singing region
```

not:

```
human vocal universe
```

Missing:

- chest voice
    
- head voice
    
- falsetto
    
- growl
    
- breathy phonation
    
- consonant transitions
    
- vowel changes
    
- singer identity
    

---

# 6. Naturalness Problem Diagnosis

The evidence strongly supports:

## Not a DSP problem

Enhancement layers failed.

The report states:

> DSP post-filtering configurations were inferior.

## Not a control problem

Control is already excellent.

## It is a distribution problem

The DSS generates:

```
physically plausible sound
```

but not:

```
human vocal behavior
```

Missing:

- irregular vocal fold vibration
    
- micro timing
    
- nonlinear resonance
    
- biological noise
    
- expressive instability
    

---

# 7. Recommended Technical Direction

## Short term: fix parameter independence

Priority:

### Replace shared latent adapter

Move toward:

```
Physical controls
        |
        ↓
Causal graph
        |
        ↓
Acoustic parameters
```

Not:

```
controls
 |
latent
 |
outputs
```

---

## Medium term: introduce biological latent variables

Add hidden states:

```
control
 |
vocal anatomy state
 |
renderer
```

Examples:

- fold stiffness
    
- closure quotient
    
- turbulence
    
- vocal tract posture
    

The user controls remain six-dimensional.

The internal model becomes richer.

---

## Long term: hybrid neural residual renderer

The correct architecture is likely:

```
DSS Physics Core
       |
       |
       +---- Neural Residual
                |
                ↓
        human vocal texture
```

The neural component should not control:

- pitch
    
- timing
    
- expression
    

It should add:

- realism
    
- texture
    
- instability
    

---

# Final Evaluation

## What has been proven

✅ DSS controls are real  
✅ Parameter ownership is measurable  
✅ Loudness ownership works  
✅ Pure DSP naturalness ceiling is identified  
✅ Verification methodology is strong

## What remains unsolved

❌ True causal vocal mechanics  
❌ Broad vocal distribution  
❌ Human singing realism

---

# Final judgment

The current DSS project is no longer a "singing synthesizer experiment."

It has evolved into something more valuable:

> A controllable vocal mechanics platform.

The next breakthrough should **not** be more DSP refinement.

The highest-value research path is:

1. **Causal DSS controller**
    
2. **Biological vocal latent model**
    
3. **Neural residual realism layer**
    

The verification package is strong enough to justify moving from "control research" into "hybrid physical-neural singing synthesis research."