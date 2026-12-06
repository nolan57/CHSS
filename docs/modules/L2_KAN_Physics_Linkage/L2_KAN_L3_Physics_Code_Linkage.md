# L2-KAN Module & L3 Physics Engine — Code File Linkage Summary (Rev.2)

**Rev.2 (2026-09-18):** file inventory corrected to the ACTUAL repository (the Rev.1 §1/§6 file names were planned names that never landed — real modules mapped below); §5 status updated against the executed evidence chain (A3b-EXP closed, C2 code-ready, KAN-INV P0/P1 adopted, B1 trained+gated); §7 roadmap annotated with executed evidence. Hardened §7 framing (Evidence Gates & Adoption Contract, no over-promised claims) retained unchanged.

---

## 1. L2-KAN Module (Bio-Inversion) — actual files

The L2 KAN bio-inversion lives in the `dss_kan/` package (operator graph), the `bio_latent/` package (Zbio encoder), and `train_kan_a2.py` (training/ensemble).

| Actual file | Function | Linkage to L3 |
|:--|:--|:--|
| `dss_kan/model.py` | `DSSKANResp` (audio spectrum → 19-node CSA + respiration u/p), `GeometryAdapter` (19→44 upsample) | `GeometryAdapter.up()` emits the 44-seg area profile consumed by the L3 waveguide |
| `dss_kan/bspline.py` | B-spline KAN layer primitives | basis shared with `tract/tract_geometry.bspline_matrix` |
| `dss_kan/zbio_projection.py` | geometry+respiration → frozen 32-D Zbio under the A_bio causal mask (V4.2-A3 ✅) | feeds `tract/resonance_control.py`'s Z_resonance pathway |
| `dss_kan/targets.py` / `targets_a2.py` | synthetic battery + aligned-pairs corpus builders (A2 targets) | corpus generation-side |
| `train_kan_a2.py` | A2 trainer + `EnsembledKANResp` (production ensemble; **2026-09-18 KAN-INV-P1 adoption: A-space arithmetic mean + unified train clamp — MAE19 1.111 cm², FD LSD 2.037 dB, was 1.235/2.580**) | ensemble output is the runtime 19-node entry into L3 |
| `bio_latent/bio_vae.py` + `engine_adapter.py` | M5 Bio-Latent-VAE (Zbio 4×8D) and Head-B→physics mapping | feeds L3 via refined DSP controls in the joint graph |

*(Rev.1 names `l2_kan_bio_inversion.py` / `l2_kan_geometry.py` / `l2_kan_loss.py` / `l2_kan_utils.py` never existed — historical planning names, do not reference.)*

## 2. L3 Physics Renderer — actual files (unchanged, accurate in Rev.1)

| File | Function | Linkage to L2 |
|:--|:--|:--|
| `tract/tract_geometry.py` | B-spline parameterization, nasal coupling, 6D-to-physics mapping | receives CSA/damping from the KAN chain |
| `tract/waveguide.py` | Kelly–Lochbaum waveguide core (44 oral + 28 nasal) | executes propagation on L2 geometry |
| `tract/source_interface.py` | LF glottal source → waveguide excitation (86491→16 k) | L2-derived glottal states |
| `tract/stability.py` | runtime guards (tanh bounds, NaN nulL, limiter) | mandatory safety for L2-proposed geometry |
| `tract/resonance_control.py` | causal Z_resonance→tract head (V4.0-B1) | single-ownership, zero-leakage |
| `tract/direct_control.py` | direct 6D→tract single-owner map (V4.0-B2) | the per-frame runtime map in the joint graph |

## 3. Data Flow: KAN → L3 Render Chain

```
[Reference Audio / Control Signals]
  → dss_kan DSSKANResp (spectrum → a19 + respiration)
  → GeometryAdapter (a19 → 44-seg areas)                  [KAN-INV-P1 adopted chain]
  → tract/tract_geometry (B-spline / damping profiles)
  → tract/source_interface (LF glottal) + tract/waveguide (KL lattice)
  → tract/stability (runtime guards)
  → y_dsp  (+ V4.1 flow-M6 residual: y_final = y_dsp + α·Δy, α∈[0,0.3])
```

## 4. Key Integration Points

1. **Geometry handoff**: a19 →44 via `GeometryAdapter` (GADJ-EXP Phase 0, 2026-09-18: the incumbent B-spline evaluation SURVIVES its own audit — even an oracle-grade linear decoder does not improve production LSD; a fitted decoder reaches 0.002 cm² ref→ref yet production LSD stays ~2.25–2.28 dB ⇒ the decoder is NOT the bottleneck; the KAN inversion error was, and the P1 ensemble fix harvests it).
2. **Causal mapping**: `resonance_control.py` / `direct_control.py` (V4.0-B1/B2/B3 gates green; zero forbidden leakage by construction).
3. **Differentiable physics**: gradients CAN flow audio-loss → waveguide → adapter → KAN (V4.0-A1 FD-check; V4.2-C1 joint graph 28/28). **Practice is now evidence-governed**: A3b-EXP (2026-09-18) proved this route reaches a SOLVER-SPECIFIC optimum (waveguide-domain loss ↓ while independent-fd LSD ↑ +0.25–0.69 dB) — closed; any retry must be a new controlled experiment (dual-solver consistency), never a bare retrain.
4. **Stability guardrails**: `tract/stability.py` mandatory at runtime (unchanged).

## 5. Status Summary (Rev.2, evidence-anchored)

| Component | Status | Evidence |
|:--|:--|:--|
| L2-KAN operator chain | ✅ complete + **calibrated** | A1 29/29 · A2 16/16 · A3 19/19 · A4 12/12 (re-certified 2026-09-18 under the adopted chain: FDTD median 0.63 dB, oracle+3.0 window 98.3%) · **KAN-INV P0/P1: ensemble averaging-domain fix ADOPTED (MAE19 1.235→1.111, LSD 2.580→2.037)** |
| L3 waveguide | ✅ frozen | V4.0-A1..A6 + B1–B3 + C1–C5 all green |
| L2→L3 linkage | ✅ integrated | V4.0-B1..B3; GADJ-EXP Phase 0 audit passed by the incumbent |
| **KAN-side joint optimization** | 🟽 **CLOSED (negative)** | A3b-EXP FAIL→discarded (solver-specific optimum; anti-shortcut gate caught it) — do NOT retry with bare acoustic loss |
| **M5+M6 joint fine-tuning (C2)** | 🟡 code-ready, GPU pending | `joint_graph_v42.py` 28/28 structural; `train_v42_c2.py` Stage-1 decoder-only (V4.1-08-targeted: m6.band_gates/α trainable) smoke 6/6; B1 weights + data on the GPU instance |
| L3→student distillation (V4.0-D1) | ⬜ pending | after C2/D-phase; FD Adoption Decision Gate sits before D1 |
| Fractional delay | 🟽 evidence collected, NO adoption | FD-EXP 11/11: lagrange3 accuracy-first (0.61 Hz vs integer 47.9), thiran rejected; decision at the B1→D1 gate |
| Runtime optimization | 🟡 baseline only | T1-3a: waveguide RTF ~9.5 (87% in lattice loop = D3 target), flow-M6 sampler 0.074 CPU-untrained / **0.0442 GPU measured (passes <0.05)**; deep opt deferred to D3/C5 |

## 6. Files NOT in Product Runtime (corrected names)

`tract/webster_pinn.py` (offline PINN validation) · `tract/ref_fd_solver.py` (independent FDTD/resolvent — A16-A judge) · the whole training/verification toolchain (`train_*.py`, `verify_*.py`, `perf_instrument_baseline.py`) · data pipelines in `data_pipeline/` (34 files; incl. `data03_b1_geo_labels/`) · cloud-ops (`upload_*.py`, `setup_autodl.sh`).

## 7. Technical Path to Performance & Quality Limits (framing unchanged; progress annotations added)

### 7.1 Evidence Gates & Adoption Contract — unchanged; this contract has since been EXERCISED four times (A3b FAIL→discard; GADJ Phase-0 veto 0/7; GADJ P2a three-layer gate; FD-EXP thiran rejection) — the framework works.

### 7.2 Geometry Representation — the "only if 19-node is the proven bottleneck" condition has been **tested**: GADJ Phase-0 + KAN-INV P1 show 19-node is NOT the binder (linear decoder near-lossless; post-P1 MAE19 1.111 < 1-NN oracle 1.238). SDF stays deferred.

### 7.3 Physics Propagation — **Fractional Delay EXECUTED** (FD-EXP 2026-09-18): Lagrange-3 accuracy-first candidate (step residual 0.03 Hz vs 10.9 Hz integer quantisation), Thiran-1 rejected (pole hugging z=−1 inside the unit circle at small fractions → HF group-delay distortion). Adoption decision deferred to the B1→D1 gate (corpus impact + C1 re-validation + Flow-M6 distribution checks). Nonlinear/Burgers: unchanged, research-only.

### 7.4 L2–L3 Joint Optimization — **route settled by evidence**: bare differentiable FT is CLOSED (A3b); the live path is C2 two-stage FT on the joint graph (M5 decoders + conditioning entry points first — directly targeting the V4.1-08 finding that Zbio ablation showed no degradation), with Stage-2 progressive unfreeze + drift rollback. "Adjoint-state" terminology retired (autograd suffices at this scale).

### 7.5 Runtime Optimization — baseline RECORDED (T1-3a `perf_baseline.json`); RTF 0.0442 @ 8-step already measured on GPU (V4.1-05 PASS); vectorization/fusion/mixed-precision deferred to D3/C5 per the rework-risk rationale (FD may change the waveguide kernel).

### 7.6 Exploratory Physics-Informed Learning — unchanged (research reserve; entry conditions unmet).

### 7.7 Technology Prioritization (Rev.2 rows)

| Technology | Priority | Status note |
|:--|:--|:--|
| ~~Adjoint / differentiable L2→L3~~ | 🔴 resolved-closed | A3b negative; only dual-solver-consistency retries admissible as new experiments |
| C2 joint FT (M5+M6) | 🟢 High (mainline) | code-ready, GPU pending; V4.1-08 targeting built in |
| Kernel/Vectorization opt. | 🟢 High (at D3/C5) | baseline recorded; deferred by protocol |
| Fractional Delay | 🟡 evidence collected | adoption decision B1→D1 |
| Mixed precision (FP16/INT8) | 🟡 Med-High | INT8 waits A3b-settled chain (now settled → unblocked at V4.2-D4) |
| Higher-res geometry / SDF | 🟡 deferred | 19-node proven non-binding on current corpora |
| Nonlinear / Burgers | 🟡 Med-Low | unchanged |
| SSM reformulation | 🔵 exploratory | unchanged |
| Hamiltonian / Symplectic NN | 🔵 research | unchanged |
