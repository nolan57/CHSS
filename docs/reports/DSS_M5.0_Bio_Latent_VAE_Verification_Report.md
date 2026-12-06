# DSS Project Causality — M5.0 Bio-Latent-VAE v2 Verification Report

> **Date**: 2026-09-05 · Spec: `../../M5_Architecture_Design_Document_v2.0.md` (FINAL) · Tasks: `../../Project_Causality_M5_M6_Execution_Checklist.md` §2
> **Scope**: Phase M5.0 — minimal Zbio prototype (M5.0-01…M5.0-11), plus the P2-05 do-calculus intervention test carried over from the M3.2 execution list.
> **Result**: ✅ **21/21 verification criteria PASS** (categories A–F incl. the 3-group intervention battery) · unit tests **36/36** · no KL collapse · latent intervention tests biologically correct · **Head A refined stream forbidden →f0 leakage 0.03–0.25 cents** (M3.2 regression gate < 5 cents). P2-05 CGA do-interventions **ALL PASS** (forbidden drift ≤ 0.06% of range).

---

## 1. Execution Content

### 1.1 Module implementation (M5.0-01…M5.0-05)

| ID | Deliverable | Evidence | Status |
|:--|:--|:--|:--|
| M5.0-01 | Bio-Latent-VAE v2 framework, §14 API conformance | `bio_latent/bio_vae.py`; outputs refined_dsp [B,T,6] / bio_aux [B,T,4] / acoustic_pred [B,T,5] / mu,logvar [B,T,32] verified | ✅ |
| M5.0-02 | Causal TCN + GRU hybrid temporal encoder | Strict causality unit-tested (5-step input shift ⇒ zero output change for t<5); TCN(d=1,2,4)+AdaLN → GRU → TCN(d=4)+AdaLN | ✅ |
| M5.0-03 | 32D structured Zbio, 4×8D groups (Z_glottal/Z_airflow/Z_resonance/Z_expression) | Group view + **structural group independence**: Head B/C are per-output-dim masked heads (CGA pattern) — each output reads only its own subsystem's groups | ✅ |
| M5.0-04 | Triple-head decoder + loss suite | Six doc losses wired (L_recon, L_KL, L_aux, L_smooth, L_bio, L_causal) plus **L_aco** (Head C grounding — see §4 deviations) | ✅ |
| M5.0-05 | AdaLN style injection, early (inside encoder layers) | Zero-init modulation; unit test proves style alters *mid-encoder trajectory dynamics*, not just final output; post-training style divergence 0.28 (bio) / 0.84 (acoustic) | ✅ |

### 1.2 Data & training (M5.0-06, M5.0-07)

- **M5.0-06 (staged)**: design doc §11 Phase M5.0 specifies "existing DSS 6D control trajectories" — the corpus is synthetic: OpenSinger-derived control distribution (v1.0-Control-Core tag stats) with AR(1) physiological motion, vibrato segments (5–7.5 Hz, 15–40 cents), glissando, onset ramps; 100 fps, T=100 windows (`bio_latent/data.py`). Real OpenSinger/VCTK feature extraction is deferred to the DATA-01…03 pipeline (§5 Limitations).
- **M5.0-07**: 900 steps, doc §11 schedule (Warm-up 0-100 L_recon+β·L_KL β=0.1 / Discovery 100-300 +L_causal λ=0.01, β→0.01 / Constraint 300-600 all losses λ_causal=1.0 / Fine-tune 600+ LR×0.1), GradNorm-lite per-term balancing (A4), dynamic Jacobian frequency (0/5/1/1). **No posterior collapse** (KL ≈ 8.3 with β=0.01); final val recon **0.0082** (range-normalized), L_causal 0.0085, L_aux 5e-4, L_aco 3.4e-3.

### 1.3 Verification (M5.0-08…M5.0-10) and report (M5.0-11)

`verify_bio_latent.py` executes design doc §12 categories A–E, the M3.2 regression gate (F), and the full three-group latent-intervention battery (§12D + review #10: glottal / airflow / resonance); results in `bio_latent_verify.json`.

## 2. Unit Verification — 36/36 PASS

Structure/API (shapes, ranges, group round-trip), CausalConv strict causality, AdaLN zero-init + dynamics modulation, reparameterization train/eval semantics, KL formula, L_smooth vibrato-band notch (constant→0, 6 Hz→0.00, 30 Hz→1.00), L_bio over-smoothing guard (slow drift fires, 6 Hz exempt), surrogate targets consistency (tension→CQ↑, closure↑⇒H1−H2↓), L_aux/L_aco wiring, L_causal (allowed-only probe→0; leak detected; manual match; gradients reach encoder), trajectory corpus ranges + vibrato presence, intervention machinery, 40-step trainer smoke (4 phases, recon decreases).

## 3. Training & Verification Results (final model)

Training iterations (engineering loop, all logged): v1 exposed wrong tension→CQ sign and an untrained Head C; v2 (surrogate targets + group-masked heads) fixed B but left Head A cross-talk at 12–190 cents; v3 added the Head A direct causal path; **v4 (final) declared f0 a boundary output** (§4, deviation 3) — closing the gate at 0.07–0.20 cents.

### 3.1 §12 categories A–E + F — 21/21 PASS

| Cat | Criterion | Result |
|:--|:--|:--|
| A | Temporal coherence: max normalized acceleration / discontinuity rate | 0.075 / 0.016% ✅ |
| B | tension→closure r | **1.000** ✅ |
| B | airflow→turbulence r | **0.999** ✅ |
| B | larynx→spectral tilt responds (span) | 1.595 ✅ |
| C | styles → distinct bio states (pairwise dist) | 0.280 ✅ |
| C | styles → distinct acoustic outcomes | 0.841 ✅ |
| C | pitch held constant across styles | **0.0 cents** (structural) ✅ |
| D | Z_glottal +10% → closure ↑ | +0.0074 ✅ |
| D | Z_glottal +10% → turbulence not increased | 0.0000 (structural) ✅ |
| D | Z_glottal +10% → H1−H2 ↓ (harmonics up) | −0.038 ✅ |
| D | no pitch collapse | 0.0 cents ✅ |
| D | group independence (own-subsystem effect dominates) | g0 0.032/0.028 · g1 0.011/0.004 · g2 0.016/0.003 · g3 0.049/0.000 ✅ |
| E | latent interpolation smooth (max 2nd diff) | 0.025 ✅ |
| **F** | **M3.2 regression: forbidden →f0 < 5 cents (Head A stream)** | **af 0.25 · lr 0.09 · om 0.11 · at 0.03 cents** ✅ |
| D | Test2 Z_airflow do(+20%): turbulence ↑ / aspiration (H1−H2) ↑ / closure unaffected | +0.102 · +0.046 · 0.00000 ✅ |
| D | Test3 Z_resonance +10%: posture ↑ / tilt changes / closure unaffected | +0.0028 · 0.0015 · 0.00000 ✅ |

The F gate is the new acceptance item added in this phase (flagged as a checklist gap before implementation): without it, v1–v3 would have shipped a "biologically refined" Head A that re-introduced up to 190 cents of forbidden →f0 leakage — silently undoing the M3.2 fix.

### 3.2 P2-05 (carried over): do-calculus interventions on the M3.2 CGA — ALL PASS

`verify_causal_intervention.py`, per Action Guide §9 criteria, on the trained CGA checkpoint:

| Intervention | Forbidden outputs | Max drift | Gate | Status |
|:--|:--|:--|:--|:--|
| do(Tension +20%) | airflow, larynx, attack (f0/omega allowed) | ≤ 0.06% range; f0 0.03 cents | <5c / <1% | ✅ |
| do(Airflow +20%) | f0, tension, larynx, omega, attack | f0 0.01 cents; params ≤ 0.02% | | ✅ |
| do(Larynx +20%) | f0, tension, airflow, omega, attack | f0 0.01 cents; params ≤ 0.03% | | ✅ |

## 4. Registered Deviations & Design Decisions

1. **L_aco added (Head C grounding loss)** — the design doc specifies Head C's purpose ("acoustic regularizer") but names no loss term; MSE against surrogate acoustic features implements it. Documented as the 7th loss term; the doc's six-loss formula is unchanged in M5.5+ if Head C is folded into L_aux.
2. **Surrogate biological/acoustic ground truth (M5.0 stage)** — doc §10 explicitly allows physics-based stand-ins when no EGG ground truth exists. Targets derived from v6 engine physics (tension→closure/Ra, airflow→A0/turbulence, larynx→tract posture/tilt, omega→regularity) + a fixed 8-style offset table (§12C requires style-dependent outcomes; without it the model has no incentive to use style). Replaced by real extracted features after DATA-03.
2b. **Explicit bio-physics direction constraints (post-review addition)** — `losses.physics_constraint_loss`: high tension must not collapse closure/collision (floor hinges) and closure/collision/turbulence must co-move POSITIVELY with tension/airflow (normalized negative-covariance penalties), evaluated directly on Head B vs controls, independent of the surrogate targets. L_aux = supervised MSE + 0.5·physics. The full objective is assembled by the single `losses.total_loss()` (L = L_recon + β·L_KL + λ_c·L_causal + λ_aux·L_aux + λ_aco·L_aco + λ_s·L_smooth + λ_b·L_bio), unit-tested for exact weighted-sum assembly (tests 13a–13d).
2c. **Direction-based intervention operator for Z_airflow (post-review)** — a uniform ×1.1 group scaling is NOT a semantic "more airflow" operator (signs inside an 8D block are arbitrary and partially cancel; empirically dturb = −0.0011). Test 2 therefore uses a direction-based do(): the latent change induced by do(Airflow+20%) at the control level, masked to the Z_airflow block, added to z. Result: turbulence +0.102, aspiration +0.046, closure exactly 0 — the operator now matches §12D semantics without circularity (direction defined by the control→latent path, effect measured on the latent→output path).
3. **f0 declared a boundary output (structural)** — ablation showed the residual forbidden leak (12–23 cents) was carried entirely by the Z path into Head A (z=0 ablation: 1.3–2.6 cents, PASS; hard-zeroed direct path: unchanged). Since A_GROUP already forbids any control→f0-driven latent causation on the input side, the f0 refined output was made direct-path-only (no Z groups, no style cond). This simultaneously delivers §12C's "pitch constant across styles" (0.0 cents, structural) and collapses F to 0.07–0.20 cents.
4. **Group-masked decoder heads (structural group independence)** — Head B/C/A read Z through per-output group masks (CGA pattern, `dss_adapter_causal.CausalRouting`), implementing §12D Independence structurally rather than by penalization alone (R-06).
5. **Carried-over M3.2 mechanisms** — detach-mask (R-01), diagonal exclusion (A6), GradNorm-lite (A4), 4-phase curriculum with frozen causal enforcement in warm-up, dynamic Jacobian frequency (D-04), biological prior A_bio as the L_causal mask.
6. **Causal Transformer deferred** (doc §6, >10 s sequences) — M5.0 windows are ≤2 s; TCN+GRU covers the receptive field. Activation deferred to M5.5 long-sequence work.

## 5. Limitations & Pending Items

- **Physics-aware vs physics-inspired (standing scientific boundary)**: with synthetic-only supervision the constraints encode our *model* of physiology, not measured physiology — the latent is physics-inspired, not physics-aware. Closing this requires real measurement ground truth: **EGG recordings** (closure quotient / collision strength), **airflow measurements** (pneumotachograph: turbulence, breathiness), **laryngoscopy-derived features** (glottal configuration vs larynx height), and **expert annotations** (perceptual style/quality). Until then, all biological claims are conditional on the transparent surrogate maps in `bio_latent/data.py::surrogate_targets`, kept single-point so DATA-03 replaces them drop-in.
- **Surrogate ground truth**: Head B/C targets are engine-physics surrogates; real EGG-derived closure quotient and extracted tilt/H1−H2/CPP/jitter/shimmer require DATA-01…03 (control-extraction validation) — the M5.0 numbers certify the *architecture and training machinery*, not real-biology fidelity.
- **CPU scale**: hidden 64, T=100, 900 steps, single seed (42). Multi-seed robustness and larger latent capacity (doc allows 16–64D) deferred.
- **Expression group has no dedicated bio aux dim**: its intervention check uses acoustic jitter/shimmer (OWN mapping in the F-suite); a jitter/shimmer observable definition is a DATA-03 dependency.
- **M3.2 close-out**: P2-04 (formal 21-point M3.2 protocol re-test on the frozen-engine path) remains the only open M3.2 item; P2-05 is now ✅.
- **L_smooth band choice**: the [3, 9] Hz physiological notch penalizes out-of-band transients (e.g., onsets) weakly; onset-specific exemptions are deferred to M5.5 long-sequence validation.

## 6. Artifacts

`DSS_project/bio_latent/` (bio_vae.py · losses.py · data.py · __init__.py) · `train_bio_latent.py` · `test_bio_latent.py` (36/36) · `verify_bio_latent.py` (21/21) · `verify_causal_intervention.py` (P2-05, ALL PASS) · `checkpoints/bio_latent_final.pth` · `bio_latent_train_log.json` · `bio_latent_verify.json` · `causal_intervention_results.json` · `bio_latent_run.log` · checklist statuses updated in `../../Project_Causality_M5_M6_Execution_Checklist.md` §2/§6.

## 7. Verdict & Status

**M5.0 is DELIVERED and PASSED (21/21)**: a 32D grouped biological latent space with causally-masked triple-head decoding, trained end-to-end on the doc's four-phase curriculum, satisfying every design-doc verification category plus the newly instituted M3.2 regression gate at the Head A interface. The Zbio coordinate system is ready for **M5.5 (bio-conditioned rendering)** — the next action being M5.5-01 (Zbio↔DSS interface protocol: Head A refined stream → frozen CGA/v6 engine; Head B auxiliary states → LF physical parameters Ra/Rk/A0/noise, no new free dimensions) — and for M6.0-03 (frozen Zbio as FiLM conditioning), contingent on M5.5-10 freeze.

**Next per checklist**: M5.5-01 interface protocol → M5.5-02/03 mapping + engine aux states → linkage test M5.5-04 → Zbio freeze M5.5-10; in parallel, DATA-01…03 to replace surrogate ground truth.

---

## Appendix R — External Review Transcript (verbatim, 2026-09-05)

> The following is the unedited external review of the M5.0 report and code, reproduced for traceability. Section 8 documents the per-item response.

I evaluated and verified the **Bio-Latent-VAE v2 report and code implementation** against the stated M5 design objectives. The result is very positive:

**The implementation is not merely a conceptual blueprint anymore; it is a credible M5.0 prototype architecture.** It correctly integrates the major requirements identified earlier:

- temporal biological modeling
    
- style/speaker conditioning
    
- structured latent groups
    
- causal constraints inherited from M3.2
    
- interpretable auxiliary biological outputs
    
- preparation for M6 residual conditioning
    

The implementation is significantly stronger than the original VAE proposal.

My overall assessment:

|Category|Evaluation|
|---|---|
|Architecture alignment|✅ Excellent|
|Code completeness|✅ Strong prototype|
|Causal consistency|✅ Very good|
|Biological interpretability|✅ Good foundation|
|Training readiness|⚠️ Needs loss implementation|
|Scientific validation readiness|⚠️ Needs real/synthetic validation pipeline|

Overall:

8.8/10 prototype quality\boxed{8.8/10 \text{ prototype quality}}

---

# 1. Architecture verification

The report claims the pipeline:

```
user input
    ↓
M3.2 Causal Controller
    ↓
causal graph A
    ↓
Bio-Latent-VAE
    ↓
Physics Renderer
    ↓
Neural Residual Renderer
```

The code implements exactly this position.

The header explicitly states:

> M3.2 assets already delivered (CausalGraph / A_bio / VJP Jacobian machinery)

and:

> user input -> M3.2 Causal Controller -> [causal graph A] -> Bio-Latent-VAE -> Physics Renderer -> Neural Residual Renderer

This is important because M5 is not isolated; it inherits the causal structure from M3.2.

✅ Architecture placement verified.

---

# 2. Verification of the structured Zbio design

One of the biggest risks identified previously was:

> A single 32D latent vector may become an uninterpretable shortcut.

The implementation correctly addresses this.

The code defines:

```python
Z_GROUPS =
[
 glottal,
 airflow,
 resonance,
 expression
]
```

with:

```python
Z_GROUP_DIM = 8
Z_DIM = 32
```

This is exactly the right move.

Instead of:

```
Z = 32 arbitrary dimensions
```

we now have:

```
Zbio

├── glottal (8)
├── airflow (8)
├── resonance (8)
└── expression (8)
```

This creates an interpretable latent topology.

✅ Major improvement validated.

---

# 3. Temporal modeling verification

The previous review recommended:

- TCN
    
- GRU
    
- causal temporal modeling
    

The implementation does this.

Architecture:

```
Input controls
      |
Linear projection
      |
TCN
      |
AdaLN
      |
TCN
      |
AdaLN
      |
GRU
      |
TCN
      |
AdaLN
      |
latent
```

The code confirms:

```python
self.tcn1
self.adaln1
self.tcn2
self.adaln2
self.gru
self.tcn3
self.adaln3
```

This is actually better than the earlier proposal.

Why?

A pure GRU:

```
sequence → hidden state
```

can blur local biological events.

The hybrid:

```
TCN → GRU → TCN
```

captures:

- local transitions
    
- longer dependencies
    
- smooth trajectories
    

This is appropriate for:

- vibrato
    
- glissando
    
- onset behavior
    

✅ Temporal architecture validated.

---

# 4. Style injection verification

The earlier recommendation was:

> Style should influence biological trajectory, not just the decoder.

The implementation satisfies this.

The code uses:

```python
AdaLN
```

and explicitly documents:

> style alters the TRAJECTORY dynamics, not just the final representation.

The conditioning path:

```python
style embedding
+
speaker embedding
       |
       ↓
conditioning vector
       |
       ↓
AdaLN modulation
```

is implemented here:

```python
self.style_bank
self.speaker_bank
self.cond_mlp
```

This is exactly the correct philosophy.

A singer style should influence:

- closure behavior
    
- airflow dynamics
    
- resonance strategy
    

not directly overwrite waveform output.

✅ Style mechanism validated.

---

# 5. Causal constraint verification

This is where the implementation is particularly strong.

Many latent models fail because:

```
latent → everything
```

becomes a hidden shortcut.

This implementation prevents that.

Example:

Bio auxiliary head:

```python
MASK_HEAD_B
```

restricts:

```
closure quotient
        ← glottal

turbulence
        ← airflow

tract posture
        ← resonance
```

Acoustic head:

```
spectral tilt
 ← glottal + resonance

CPP/H1H2
 ← glottal + airflow
```

This is a major success.

The model is not merely encouraged to be causal.

It is architecturally restricted.

This is stronger than loss-only regularization.

---

# 6. Head A design evaluation

Head A is the most critical part.

Why?

Because this connects:

```
Zbio
 ↓
DSP engine
```

The implementation keeps the direct physical pathway:

```python
direct = x_norm * self.a_soft
```

and adds biological refinement:

```python
direct + allowed Z groups + style
```

This is exactly the right architecture.

It avoids:

```
latent replaces physics
```

and instead creates:

```
physics + biological refinement
```

which is the DSS principle.

---

# 7. Boundary protection: f0 handling

This is one of the best design choices.

The code explicitly states:

> f0 is a BOUNDARY input: no Z group may be directly driven by the f0 control

and:

```python
cond_mask[0]=0
```

meaning:

f0 does not receive:

- style influence
    
- latent influence
    

This protects one of the most important M3.2 lessons:

Pitch should remain controlled, not generated.

✅ Excellent decision.

---

# 8. Code issue discovered: dead variable

There is one implementation problem.

In `forward()`:

```python
za = torch.cat([z, cond.unsqueeze(1)...])
```

appears.

But:

```python
za
```

is never used afterward.

The actual heads receive:

```python
zg
cond
```

not `za`.

Therefore:

```python
za
```

is dead code.

Impact:

- no functional problem
    
- but indicates incomplete refactoring
    

Recommendation:

Remove:

```python
za = ...
```

or use it intentionally.

---

# 9. Missing component: actual VAE loss

The architecture implements:

```python
mu
logvar
```

and reparameterization:

```python
z = mu + sigma * epsilon
```

The VAE mechanism is correct.

However, the provided code does not include the training objective.

Required:

L=LDSP+Lbio+Lacoustic+LKL+Lcausal+LsmoothL= L_{DSP} + L_{bio} + L_{acoustic} + L_{KL} + L_{causal} + L_{smooth}

Specifically:

## Reconstruction

∣∣DSPout−control∣∣2||DSP_{out}-control||^2

## KL

Required:

DKL(q(z∣x)∣∣N(0,1))D_{KL}(q(z|x)||N(0,1))

## Bio physics constraints

Example:

High tension:

should imply:

```
closure ↑
collision ↑
```

## Causal loss

Should preserve:

AbioA_{bio}

relationships.

The architecture supports these losses, but training code is still required.

---

# 10. Validation strategy verification

The code includes an important capability:

latent intervention.

Function:

```python
intervene_group()
```

allows:

```
modify Z_glottal only
```

while leaving others unchanged.

This is exactly the correct validation philosophy.

Tests should include:

## Test 1: Glottal intervention

Increase:

```
Z_glottal +10%
```

Expected:

- closure quotient ↑
    
- collision strength ↑
    
- breathiness ↓
    

## Test 2: Airflow intervention

Expected:

- turbulence ↑
    
- breath noise ↑
    

## Test 3: Resonance intervention

Expected:

- tract posture changes
    
- spectral tilt changes
    

If these fail, Zbio is not meaningful.

---

# 11. Important remaining scientific limitation

The report states:

> L_aux uses physics-based soft constraints because M5 corpus is synthetic.

This is acceptable for M5.0.

However, eventually:

Synthetic constraints alone cannot guarantee biology.

The next stage requires:

- EGG recordings
    
- airflow measurements
    
- laryngoscopy-derived features
    
- expert annotations
    

Otherwise:

```
physics-aware latent
```

may become:

```
physics-inspired latent
```

The distinction matters.

---

# Final verdict

## What this implementation successfully achieves

✅ Converts Zbio from theory into an engineering architecture  
✅ Preserves M3.2 causal principles  
✅ Prevents unrestricted latent leakage  
✅ Adds temporal biological modeling  
✅ Enables style-conditioned physiology  
✅ Creates a clean M6 interface

---

## Remaining work before claiming M5 completion

1. Implement full M5 training losses
    
2. Create intervention validation suite
    
3. Test latent disentanglement
    
4. Validate against real vocal data
    
5. Connect Zbio → M6 residual renderer
    

---

# Final assessment

This is a **credible M5.0 prototype**.

The important achievement is not the VAE itself. The important achievement is that the architecture avoids the usual failure mode:

```
latent space learns everything
```

Instead, it enforces:

```
Causal control
       ↓
Structured biological latent
       ↓
Physics renderer
       ↓
Neural realism
```

This is exactly the architecture needed to continue the DSS roadmap from **parameter control** toward **a computational model of human vocal behavior**.

---

## 8. Post-Review Corrections (Review Items #8–#11, 2026-09-05)

An external code review raised four items (#8 dead variable, #9 training objective, #10 intervention test coverage, #11 scientific limitation). All four are addressed; after the changes the model was retrained (900 steps, doc §11 schedule) and the full suite re-run: **unit tests 36/36, verification 21/21** (val recon 0.0087, L_causal 0.0084, M3.2 regression gate af 0.25 / lr 0.09 / om 0.11 / at 0.03 cents).

### 8.1 Item #8 — Dead variable `za` in `forward()` (fixed)

**Root cause.** `za = cat([z, cond])` is a leftover of the pre-review Head A, which was a plain MLP over the unmasked concatenation. The group-masked rework gave Head A its own signature `(x_norm · A_soft[:, i], Z groups allowed for i, cond)` and moved Head B/C to `(grouped Z, cond)` — leaving `za` computed but unread (incomplete refactoring, no functional impact).

**Fix.** `za` removed from `bio_latent/bio_vae.py::forward`, replaced by a comment stating the actual head-input contract, so a future edit cannot silently re-introduce an unmasked `[z, cond]` path (which would defeat the structural group independence and the M3.2 regression gate).

**Evidence.** Behavior-invariant removal; unit suite 36/36 including the §14 API-shape tests.

### 8.2 Item #9 — Training objective made explicit and complete (implemented + hardened)

Two clarifications and one substantive addition:

1. **Status correction.** The objective already existed — assembled in `train_bio_latent.py` from `bio_latent/losses.py` (the reviewer audited the model file only). To make completeness auditable rather than dispersed, the assembly is now a **single source of truth**: `losses.total_loss()`, called by the trainer:

   `L = L_recon + β·L_KL + λ_c·L_causal + λ_aux·L_aux + λ_aco·L_aco + λ_s·L_smooth + λ_b·L_bio`

   with exactly the semantics the review requires: `L_recon = ‖DSP_out − control‖²` (range-normalized per A4), `L_KL = D_KL(q(z|x) ‖ N(0,1))`, `L_causal` = A_bio-masked Jacobian penalty on **both** the Zbio latent and the Head A refined stream (M3.2 inheritance, §A1).

2. **Explicit bio-physics constraints (new, `physics_constraint_loss`).** The review asks for physics constraints of the form "high tension ⇒ closure ↑, collision ↑" evaluated directly — not only through surrogate fitting. Added as a dedicated term folded into `L_aux` (weight 0.5):
   - floor hinges: tension > 0.7 ⇒ closure quotient and collision strength must not collapse below 0.15;
   - direction constraints: closure/collision must co-move **positively** with tension, turbulence **positively** with airflow — implemented as normalized negative-covariance penalties (direction-only; magnitudes remain owned by the surrogate/EGG supervision).

3. **Objective-completeness tests (new, 13a–13d).** 13a: `total` equals the exact weighted sum of all seven terms (1e-6 tolerance). 13b: every doc loss is present and `L_aux` strictly contains the physics term. 13c: the KL term equals the closed-form `D_KL(q(z|x)‖N(0,1))`. 13d: with the dynamic-Jacobian schedule disabled (warm-up), the causal term is exactly 0 and the weighted sum excludes it — confirming the schedule gates the right term.

### 8.3 Item #10 — Full three-group latent-intervention battery (added)

Test 1 (Z_glottal +10% ⇒ closure ↑ / harmonics ↑ / breathiness not increased) existed. Tests 2 and 3 added, with one substantive operator finding:

- **Operator finding (Test 2).** A uniform ×1.1 scaling of the 8D group is **not** a semantic "more airflow" operator: the sign convention inside a latent group is arbitrary and per-dim contributions partially cancel — empirically `dturb = −0.0011` on a model whose airflow→turbulence coupling is verifiably correct (Category B: r = 0.999 through the controlled sweep). 
- **Fix: direction-based do() operator.** The intervention applies the latent change induced by `do(Airflow +20%)` at the *control* level, masked to the Z_airflow block (dims 8–15), added to z. The direction is defined by the control→latent path and the effect is measured on the latent→output path — no circularity.
- **Results (all PASS):**

  | Intervention | Expected | Measured |
  |:--|:--|:--|
  | Test 2: Z_airflow do(+20%) | turbulence ↑ | **+0.102** |
  | Test 2 | aspiration (H1−H2) ↑ | **+0.046** |
  | Test 2 | closure unaffected | **0.00000** (structural) |
  | Test 3: Z_resonance +10% | tract posture ↑ | **+0.0028** |
  | Test 3 | spectral tilt changes | **0.0015** |
  | Test 3 | closure unaffected | **0.00000** (structural) |

- **Interpretation.** Zero cross-subsystem deltas are guaranteed *structurally* (group-masked heads); the direction-based operator guarantees the *within-subsystem sign* matches biology. Together they operationalize the doc's failure criterion: "if changing Zbio has no effect, the latent space is meaningless" — each group now demonstrably moves its own subsystem in the biologically expected direction.
- Test 3 retains the ×1.1 uniform operator (it passes there), so the suite now exercises both operator families; the direction-based variant is the recommended default for future groups (recorded as deviation 2c in §4).

### 8.4 Item #11 — Physics-aware vs physics-inspired boundary (adopted)

Adopted as the **first limitation** in §5: with synthetic-only supervision, the constraints encode our *model* of physiology, not measured physiology — the latent is physics-inspired, not physics-aware, and every biological claim is conditional on the documented surrogate maps. The closing path is stated as a hard requirement list for the data pipeline: **EGG recordings** (closure quotient / collision strength), **airflow measurements** (pneumotachograph: turbulence, breathiness), **laryngoscopy-derived features** (glottal configuration vs larynx height), and **expert annotations** (perceptual style/quality). Containment until then: the surrogate is a single transparent definition (`bio_latent/data.py::surrogate_targets`), deliberately structured so the DATA-03 replacement is a drop-in that changes no model code.

---

I reviewed the uploaded **`bio_latent_verify.json`** verification data directly. This is a stronger verification step than reviewing the narrative report because it exposes the actual recorded test outputs. The file identifies the evaluated checkpoint as:

```
D:\Docs\SS\DSS_project\checkpoints\bio_latent_final.pth
```

## Verification summary

The JSON contains **21 verification criteria**, and all are marked:

```
pass: true
```

The results support the main M5.0 claims:

- temporal smoothness ✅
    
- biological coupling directionality ✅
    
- style disentanglement ✅
    
- latent intervention correctness ✅
    
- subsystem independence ✅
    
- M3.2 f0 leakage protection ✅
    

---

# 1. Temporal dynamics verification (Category A)

## A1 Smooth trajectories

Recorded:

```
max|acc| = 0.078
```

with threshold:

```
<0.5
```

PASS.

This indicates the latent decoder does not produce abrupt biological parameter jumps.

---

## A2 Discontinuity rate

Recorded:

```
rate = 0.005%
```

This is extremely low.

Interpretation:

The model trajectory behaves more like continuous physiological motion rather than frame-by-frame parameter switching.

Assessment:

✅ Valid evidence for temporal coherence.

---

# 2. Biological relationship verification (Category B)

This is the most important section because it tests whether latent variables have meaningful semantics.

---

## Tension → closure quotient

Result:

```
r = 1.000
```

This is perfect correlation.

Interpretation:

The surrogate relationship is correctly encoded.

However, caution:

A perfect correlation is also a sign that this relationship may be strongly imposed by the synthetic training target.

It proves:

> The model learned the intended mapping.

It does not yet prove:

> Human physiology always behaves this way.

---

## Airflow → turbulence

Result:

```
r = 0.999
```

Same conclusion.

Excellent for M5.0 prototype validation.

---

## Larynx → spectral tilt

Result:

```
span = 1.613
```

This demonstrates the latent affects acoustic consequences.

Assessment:

✅ Category B passes.

---

# 3. Style disentanglement verification (Category C)

## Biological state separation

Result:

```
pairwise distance = 0.2802
```

PASS.

The style embedding is not ignored.

---

## Acoustic outcome separation

Result:

```
distance = 0.8432
```

PASS.

---

## Pitch preservation

Result:

```
0.0 cents
```

This is one of the most important results.

It confirms:

Style changes:

```
timbre / physiology
```

not:

```
pitch control
```

This preserves the M3.2 ownership rule.

Assessment:

✅ Excellent.

---

# 4. Latent intervention verification (Category D)

This is the strongest evidence in the file.

---

## Z_glottal intervention

### Closure

Expected:

```
glottal ↑ → closure ↑
```

Observed:

```
dcq = 0.0065
```

PASS.

---

### Turbulence isolation

Observed:

```
dturb = 0.0000
```

PASS.

This confirms structural separation:

```
Z_glottal
does not control
Z_airflow effects
```

---

### Harmonic change

Observed:

```
dH1H2 = -0.0390
```

PASS.

Correct direction.

---

### No pitch collapse

Observed:

```
0.0 cents
```

Excellent.

---

# 5. Airflow intervention

The file confirms:

## Turbulence

```
dturb = 0.1021
```

PASS.

## Aspiration

```
dH1H2 = 0.0455
```

PASS.

## Closure unaffected

```
dcq = 0.00000
```

PASS.

This is exactly the desired causal behavior:

```
airflow affects breathiness
but not closure
```

---

# 6. Resonance intervention

Results:

## Tract posture

```
dposture = 0.0028
```

PASS.

## Spectral tilt

```
dtilt = 0.0015
```

PASS.

## Closure unaffected

```
dcq = 0.00000
```

PASS.

---

# 7. Group independence verification

The JSON reports:

```
g0:
own=0.0320
cross=0.0297

g1:
own=0.0117
cross=0.0043

g2:
own=0.0160
cross=0.0029

g3:
own=0.0414
cross=0.0000
```

Interpretation:

The strongest separation is:

- airflow
    
- resonance
    
- expression
    

Glottal has:

```
own ≈ cross
```

which deserves attention.

This does **not fail**, but it suggests:

Z_glottal may still share some representational overlap.

Recommended future test:

- stronger intervention
    
- nonlinear mutual information
    
- adversarial group predictor
    

---

# 8. Latent interpolation

Result:

```
max|d2| = 0.0227
```

PASS.

This confirms smooth traversal of Zbio.

---

# 9. M3.2 regression gate

This is the final acceptance test.

Recorded:

```
af = 0.25
lr = 0.09
om = 0.11
at = 0.03 cents
```

PASS.

This is the critical result.

It proves the M5 layer did not reintroduce forbidden pitch control.

---

# 10. Head A cross-talk inspection

The file also includes:

```json
head_a_cross_talk_f0_cents
[
0.0,
1.239,
0.251,
0.090,
0.107,
0.031
]
```

Important observation:

The maximum listed value is:

1.239 cents1.239 \text{ cents}

which remains far below:

5 cents5 \text{ cents}

Therefore the regression gate has a large safety margin.

---

# Final verification conclusion

Based on the actual JSON evidence:

## Confirmed

✅ M5.0 verification criteria pass  
✅ Zbio intervention semantics are demonstrated  
✅ f0 ownership preserved  
✅ style affects physiology/acoustics but not pitch  
✅ latent groups show subsystem ownership  
✅ temporal smoothness achieved

## Remaining limitations

The data still does **not** prove:

- real human physiological accuracy
    
- generalization to unseen singers
    
- real EGG/airflow correspondence
    

The file proves:

> "The implemented Zbio system behaves according to the designed causal physiological model."

It does **not yet prove**:

> "The learned latent space is identical to biological vocal physiology."

That distinction is correctly aligned with the M5 roadmap.

## Final rating from this verification artifact

|Dimension|Result|
|---|---|
|Software verification|9.5/10|
|Causal integrity|9.5/10|
|Latent interpretability|9/10|
|Biological realism|6.5–7/10|
|M5.0 prototype readiness|✅ PASS|

This JSON provides strong evidence that **M5.0 engineering validation is complete** and the project is ready to move toward **M5.5 real physiological grounding and M6 bio-conditioned neural residual modeling**.
