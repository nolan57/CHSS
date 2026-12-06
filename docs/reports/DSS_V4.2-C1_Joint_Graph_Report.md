# DSS V4.2-C1 — Joint Compute-Graph Report

**Date:** 2026-09-17
**Series:** V4.2 (Bio Inversion + Joint Fine-Tuning) — KAN evidence ladder **L1** (structural)
**Scope:** V4.2-C1 joint compute graph `L1(frozen) → M5 → L3(waveguide, frozen) → flow-M6`, with end-to-end gradient-flow verification including the residual connection
**Status:** 🟡 **CODE+GATE-DONE — gate suite 28/28 ALL PASS** (CPU-only, structural); full-milestone close pending **V4.1-B1 rental-GPU acceptance**
**Evidence class:** STRUCTURAL integration gate on an **UNTRAINED** graph (random init); asserts gradient reachability/finiteness, **NOT synthesis quality** (§7)

---

## 1. Objective

Assemble the C1 integration graph that V4.2-C2 trains: the frozen causal controller (L1) drives the M5 bio-latent VAE (L2), whose refined physical controls are rendered by the **frozen** differentiable DSS waveguide/DSP stack (L3), producing a 16 kHz `y_dsp` that the conditional flow-M6 residual head (L4) corrects through an **additive residual connection**.

Acceptance (checklist §V4.2-C1): **gradient norms finite for every module; residual connection backprops to M5**. The WBS specifies `L1(frozen) → L2 (M5 encoder + decoders) → L3 (waveguide/DSP, frozen) → L4 (flow-M6)`.

## 2. Artifacts

| Artifact | Location |
|:--|:--|
| Joint graph module | `joint_graph_v42.py` (`JointGraphV42`) |
| Gate suite | `verify_v42_c1_joint_graph.py` |
| Gate evidence | `verify_v42_c1_joint_graph_out.json` (28/28, deterministic) |
| L1/L2 contract | `bio_latent/bio_vae.py` (`BioLatentVAE`, Zbio 32-D, 6-D controls) |
| L3 geometry head (frozen) | `tract/direct_control.py` (`DirectControlMap`, 6-D → 44-seg areas + damping) |
| L3 source (frozen) | `differentiable/diff_glottal.py` (`DifferentiableGlottalModel`, v6 LF) |
| L3 renderer (frozen) | `tract/waveguide.py` (`TractWaveguide`, Kelly–Lochbaum) via `tract/source_interface.py` |
| L4 residual head | `m6_flowmatch.py` (`M6FlowRenderer`, A12 α∈[0,0.3]) |
| Design input | `docs/design/DSS_M5.2_M6.2_Joint_FineTuning_Design.md` §1.4/§2.1–2.4/§5 |

## 3. Method

### 3.1 Wiring
`JointGraphV42.forward` executes, in order:

1. **L1 (frozen).** A deterministic 6-D control trajectory `[1,64,6]` is registered as a **non-parameter buffer** (`requires_grad=False`): smooth (9-tap moving average) and inside the engine control ranges. It is the C1 stand-in for the frozen M3.2 causal controller.
2. **L2 (M5, trainable).** `BioLatentVAE(controls, style, speaker, sample=False)` → `Zbio [1,64,32]` (mu, deterministic), `refined_dsp [1,64,6]`, `bio_aux [1,64,4]`, `acoustic_pred [1,64,5]`.
3. **L3 (frozen, differentiable in `refined_dsp`).** `c_rep = refined_dsp.mean(T)`; `DirectControlMap('a')` → `areas [1,44]` + `damping`; a **registered frozen** `DifferentiableGlottalModel` (v6 LF, `requires_grad=False`) emits the glottal flow at `f0 = c_rep[0]`; `lf_to_lattice` × `GLOTTAL_FLOW_GAIN` → waveguide input; `TractWaveguide` renders the lattice pressure; `resample_linear` → **`y_dsp [1,1,512]`** (16 kHz).
4. **L4 (flow-M6, trainable).** `Zbio` and the 6-D controls are linearly upsampled `[1,64,·] → [1,512,·]`; `encoder_features(y_dsp, zbio, controls)` → `h`, `branches`, `cond`; a seeded `x0`, `t=0.5`, `x_t = ½x0 + ½·residual_target`; `velocity_at(...)` → `v`; `α = α_max·sigmoid(α_raw)`.
5. **Residual connection (A12).** `y_final = y_dsp + α·v` (residual **addition**, not concatenation; design §2.1).

### 3.2 Structural loss
The gate uses a deterministic surrogate `JointGraphV42.joint_loss` (not the production A13-weighted `L_joint`): waveform MSE on `y_final`, flow-field MSE, `L_bio_aux`, `L_acoustic`, and the M6 band-separation loss. Its only purpose is to give **every** trainable branch a gradient to audit.

### 3.3 Gradient-flow gates
(C1-0) wiring/shapes/α range/residual identity; (C1-1) per-module gradient finiteness and reachability; (C1-2) frozen L1/L3 no-gradient; (C1-3) `dL/dy_dsp` + residual→M5; (C1-4) residual-connection **attribution**; (C1-5) determinism/no-NaN. Attribution works because M5 **Head A** (`refined_dsp`) reaches the loss *only* through L3 → `y_dsp` → the additive term, so detaching `y_dsp` must sever every Head-A gradient, while the M5 **encoder** additionally reaches the loss through the `Zbio` conditioning path (control).

## 4. Results

**Gate suite:** `python -X utf8 verify_v42_c1_joint_graph.py` → **28/28 ALL PASS** in 24.8 s (build 5.3 s, forward 0.54 s, torch 2.12.1+cpu).

| Gate group | Result |
|:--|:--|
| C1-0.1..0.5 build · outputs finite · α∈[0,0.3] · residual identity · shapes | ✅ (α=0.1000, `max_absdiff=0`, y_dsp `(1,1,512)`, z `(1,64,32)`, areas `(1,44)`) |
| C1-1.1..1.2 all 339 trainable params grads · all finite | ✅ 11 groups, 339 params, loss 0.689935 |
| C1-1.3 per-group finite+nonzero (M5 + M6) | ✅ 11/11 groups (see below) |
| C1-2.1..2.3 frozen L3 requires_grad False + grad None · L1 buffer no-grad | ✅ tract/glottal/waveguide + controls |
| C1-3.1..3.3 dL/dy_dsp · M5 Head-A via residual · α grad | ✅ `‖dL/dy_dsp‖=0.0201`, `dL/dy_dsp` fraction 1.108, α-grad 1.8e-5 |
| C1-4.1..4.2 detach `y_dsp` → Head-A grads all None · encoder still reachable | ✅ 0 Head-A grads; encoder 80/80 |
| C1-5.1..5.2 determinism bit-identical · no NaN/Inf | ✅ loss 0.689935 |

**Per-module gradient norms (after backward):**

| Module group | params | nonzero | Σ‖g‖ | max‖g‖ |
|:--|--:|--:|--:|--:|
| `m5.encoders` | 88 | 88 | 0.2796 | 0.0178 |
| `m5.head_a` | 24 | 24 | 1.55e-4 | 5.9e-5 |
| `m5.head_b` | 16 | 16 | 0.2614 | 0.0301 |
| `m5.head_c` | 20 | 20 | 0.2464 | 0.0449 |
| `m5.cond` | 6 | 6 | 0.0360 | 0.0117 |
| `m6.in_conv` | 2 | 2 | 0.0313 | 0.0312 |
| `m6.blocks` | 24 | 24 | 10.948 | 3.0419 |
| `m6.heads` | 8 | 8 | 1.8459 | 1.7381 |
| `m6.band_gates` | 8 | 8 | 0.0108 | 0.0062 |
| `m6.vel_net` | 142 | 138 | 15.020 | 4.4858 |
| `m6.alpha` | 1 | 1 | 1.8e-5 | 1.8e-5 |

All norms are finite; every parameter receives a gradient tensor (the 4 zero-norm `m6.vel_net` entries are bias-like terms whose upstream contributions cancel — finite, as required).

## 5. Findings

1. **Every module backpropagates.** All 11 trainable groups (M5 encoder/Head A/Head B/Head C/conditioning + M6 in-conv/blocks/heads/band-gates/velocity-net/α) receive finite gradients in a single backward pass.
2. **The residual connection is the decoder's only route.** `y_final = y_dsp + α·v` is bit-exact (`max_absdiff=0`); `dL/dy_dsp` is finite and nonzero (fraction 1.108 of `dL/dy_final`, the excess being the flow-field path), and **detaching `y_dsp` zeroes every M5 Head-A gradient** — the additive residual is the sole channel from the physical decoder to the loss (design §2.1).
3. **The encoder is doubly reachable.** Detaching `y_dsp` leaves the M5 encoder gradient intact (80/80) through the `Zbio` conditioning path, confirming the intended two-path gradient topology (residual trajectory + latent conditioning).
4. **The frozen L3 stack is genuinely frozen.** No frozen parameter ever accumulates a gradient, and the whole graph is deterministic and NaN/Inf-free.

## 6. Reproduce

```
# gate (CPU, ≈ 25 s)
python -X utf8 verify_v42_c1_joint_graph.py --out verify_v42_c1_joint_graph_out.json
```

## 7. Evidence class & residual debt

- **Evidence:** STRUCTURAL integration gate, ladder **L1**, on an **untrained** graph with random init. It asserts gradient reachability and finiteness — **not** synthesis quality, convergence, or a trained operating point.
- **Full-milestone close** awaits **V4.1-B1 rental-GPU acceptance** (dependency not yet satisfied); the C1 graph itself is CPU-verified.
- **Residual debt:** the C1 loss is a structural surrogate (not the A13-weighted `L_joint`); frozen L3 instantiates a fresh v6 LF source rather than loading a specific production checkpoint (gradient topology is checkpoint-independent); the graph runs a fixed `t=0.5` single flow-field evaluation (multi-step Euler and the two-stage FT schedule are V4.2-C2).

## 8. Conclusion

V4.2-C1 **passes 28/28** on CPU: the `L1(frozen) → M5 → L3(waveguide, frozen) → flow-M6` graph is wired, every module's gradient is finite, the frozen L1/L3 layers stay gradient-free, and the additive residual connection carries gradient from the loss into M5 (with attribution proving Head A depends on it exclusively). The integration graph is ready for the V4.2-C2 two-stage fine-tuning protocol once the V4.1-B1 GPU run closes.
