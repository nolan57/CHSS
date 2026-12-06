# DSS v4.0 Execution WBS — Component-Level Work Breakdown (All Phases)

**Document:** `DSS_Architecture_v4.0_Execution_WBS.md`
**Parent:** `DSS_Architecture_v4.0_Plan.md` (component-level refinement)
**Date:** 2026-09-11
**Status:** DRAFT for execution planning (v4.0-R2 evidence/acceptance hardening applied — 48 components unchanged)
**Scope:** Decomposes all three v4.0 phases (Tract Physics / Flow-Match Residual / Bio Inversion + Joint FT) into immediately implementable smallest components with per-component acceptance gates.

---

## 1. How To Read This Document

- **ID** — stable component ID (used in dependency graph).
- **Reference (Ref)** — the exact external resource to port/borrow; `[self]` = internally developed, `[internal]` = existing in-repo asset.
- **Self-Dev** — what must be built on top of the reference (the differentiation layer).
- **Gate** — the per-component acceptance criterion that must PASS before the component is considered done.
- **Effort** — engineering estimate (person-days / person-weeks) plus GPU-hours where relevant.
- **Deps** — prerequisite component IDs (must be completed first).

All top-level stage gates (V4.0-01…V4.2-09) from the parent plan are preserved and re-rooted to their owning components here (§7).

---

## 2. Global Dependency Graph

```
                       ┌──────────────────────────────────────────┐
                       │  EXISTING v3 BASELINE (frozen)           │
                       │  L1 M3.2 · M5 Zbio · v6 LF source · M6    │
                       │  corpus (42k+3k pairs, AVID 19 spk)      │
                       └───────────────┬──────────────────────────┘
                                       │
    V4.0 ── TRACT PHYSICS               v
   A1 wave guide base ◄── A2 B-spline ◄── A5 source-tract ifc ◄── A6 stability gates
     │        │                            │                          │
     │        ├──► A3 damping              │                          │
     │        └──► A4 nasal coupl.         │                          │
     ▼                    ▼               ▼                           ▼
   B1 Zbio→ctrl map   B2 6D direct map   C1 corpus re-render ◄── A5/A6
     │                    │                 │
     ▼                    ▼                 ▼
   B3 monotonicity      B3                C2 tract calibration ◄── real audio
     │                                    │
     ▼                                    ▼
   C3 Webster-PINN inv ◄── audio          C5 A16 validate ◄── C4 FDTD solver
     │                                        │
     └──────────────────► [C5 PASS → geometry proxies valid] ─┐
                                                               │
   D1 distillation ◄── A4/A6                                   │
     │                                                        ▼
     ▼                                            V4.2 uses them
   D2 inference pipeline ──► D3 perf bench ◄── (V4.0-06 gate)┌┐
                                                              └┘
    V4.1 ── FLOW-MATCH RESIDUAL
   A2 band targets (independent)     A1 flow-framework ◄── D2
        │        │                        │
        │        ▼                        ▼
        └──► A3 Zbio per-band cond. ◄── A1 ;  A4 A12 hard constraint ◄── A1
                  │                            │
                  ▼                            ▼
   B1 flow-M6 training ◄── A1..A4 + D2 ;  B2 discriminator (existing m6_disc)
        │                  │               │B5 anti-shortcut battery
        ▼                  ▼               ▼
   B3 perceptual loss ◄─ CLAP/HuBERT     B4 schedule (A13 warmup)
        │
        ▼
   C1 singing-domain scorer ◄── A/B data (HIL-02)     C2 MOS/A-B listen (DATA-05)
        │                                                            │
        ▼                                                            ▼
   C3 band-energy audit   C4 control regression (re-run V4.0-01..03)  ──► C5 RTF bench
        │                                                            │
        └──────────────────► [V4.1 stage gates]──────────────────────┘

    V4.2 ── BIO INVERSION + JOINT FT
   A1 KAN operator ◄── paper          A4 A16 validate ◄── V4.0 C4 (FDTD)
     │                                 │
     ▼                                 ▼
   A2 KAN train (audio→tract+resp) ► A3 project → Zbio subspaces (A_bio mask)
        │                                │
        ▼                                ▼
   B1 geometry proxy labels(≥500)  B2 AVID 6D extract (data02b_avid, internal)
        │                                │
        ▼                                ▼
   C1 joint graph (L1..L4, incl. flow-M6) ◄── V4.1 B1
        │  └─ C2 two-stage FT protocol (Stage1 decoder-only → Stage2 progressive)
        │
        ▼
   C3 Zbio drift detect + rollback (M5.2-08 ext.)     C4 expressiveness eval (style-switch/FID)
        │                                                                 │
        ▼                                                                 ▼
   C5 long-seq stability (5 min) ◄── C6 full-chain MOS (target >3.5) ── C4
                                                                   │
   D1 HIL-01 re-validate · D2 HIL-02 reward · D3 HIL-03 recalibrate │
                                                                   │
   D4 edge inference (INT8, optional)                              │
                                                                   ▼
   D5 FINAL ACCEPTANCE ◄── C1..C6, D1..D4  ◄── V4.1 stage gates
```

---

## 3. Phase V4.0 — Tract Physics (Waveguide + PINN Validation)

### 3.1 Phase Objective
Replace the F1–F3 formant resonator with a differentiable Kelly–Lochbaum waveguide while keeping the verified v6 LF glottal source; build the physics-informed (Webster-PINN + independent FDTD) validation track; distill a real-time tract approximation. Re-verify control identity/monotonicity after the change.

### 3.2 Component List

| ID | Component (Scope) | Reference (Ref) | Self-Dev / Internal | Deps | Gate (accepted when…) | Effort |
|:--|:--|:--|:--|:--|:--|:--|
| **V4.0-A1** | Baseline Kelly–Lochbaum waveguide: oral tract, 44 cylindrical segments, glottis→lips, 16 kHz, scattering-junction simulation in PyTorch (batch-friendly) | VocalTrax JAX implementation (open-source, efficient waveguide code) | Port to PyTorch; add batching + gradient checkpointing | — | Unit renders match reference envelope LSD < 2 dB on /a/, /u/ against an *independent state-space resolvent on the identical lattice*; backward pass finite-diff checked (cos(∇) ≥ 0.95). This is an **A16-A-class solver-independence check** (implementation correctness), **NOT** physiological fidelity; Vowel/physical fidelity is deferred to V4.0-C2, the V4.0-04 ΔLSD stage gate, and A16-B (from V4.0-C5 onward) | 1 wk + 2 GPU-h |
| **V4.0-A2** | Cubic B-spline tract parameterization (~70 DOF/frame): oral + sublingual diameter profiles and damping profiles via anatomically-motivated control-point landmarks (glottis, velum, lips) | Biphonic-singing differentiable-articulatory work (2026): B-spline basis, C2-continuity rationale | Control-point coordinate scheme + 6D control binding stub | V4.0-A1 | C2 continuity test passes (no profile kinks); parsimony: 70 DOF reproduce F1–F3 sweep range of v6 formants | 3 d |
| **V4.0-A3** | Learnable spatially-varying damping (piecewise over tract sections) | Biphonic-singing work (2026), VocalTrax damping maps | None major (adopt recipe) | V4.0-A2 | Damping-field ablations show controlled resonant-Q shift; no instability | 2 d |
| **V4.0-A4** | Nasal tract coupling (velum branch, 28 segments) | VocalTrax (nasal section exists) | Velum branching point control mapped from Z_resonance later (B1) | V4.0-A1 | Nasalized /ã/ vs oral /a/ spectral contrast ≥ measurable; stable | 2 d |
| **V4.0-A5** | Source-tract interface: LF glottal flow excitation → waveguide volume-velocity boundary at glottis; impedance/loss matching | [internal] v6 LF engine (`dss_model_v6.py`) — keep source untouched | Boundary formulation + gain normalization; keep glottal authority chart (larynx→Ra/Rk logic re-targets B-spline controls) | V4.0-A1, A2 | End-to-end render produces voiced waveform at target f0 within ±1 cent; no reflection blow-up | 3 d |
| **V4.0-A6** | Physical stability gates: tanh clipping on tract/damping params, NaN guards, anti-clipping limiter, periodic stability self-check | [internal] v6 stability gates (pattern reused) | Extend gates to wave equation state | V4.0-A1..A5 | 60 s continuous invasive parameter sweep (all dims) → zero NaN / clipping / divergence | 2 d |
| **V4.0-B1** | Z_resonance → tract control-point causal mapping under A_bio mask (A6): cluster Z_resonance (8D) to B-spline control points via masked linear/Conv head; Jacobian leakage penalty active | [internal] M3.2 A_bio adjacency; [internal] M5 Head-B interface pattern | New masked mapping head + Jacobian mask; forbidden dims frozen at ~0 | V4.0-A2, A6 | Forbidden leakage < 5 cents (e.g., Z_airflow→-tract-shape); allowed paths (tension→F2-position-equivalent) response > 0.7 corr | 4 d |
| **V4.0-B2** | Direct 6D control → tract mapping (bypass through L2 optional): f0-driven length scaling, larynx height → control points, omega/tension → tilt/brightness via damping | v6 mapping table (`v6` parameter ownership chart) | Re-map each of the 6 axes to at least one tract parameter with single-owner path | V4.0-A2, A6 | Each axis has a measurable monotonic observable (partial corr ≥ 0.7 on controlled sweeps) | 3 d |
| **V4.0-B3** | Monotonicity verification protocol: pre-decoupled sweeps for all 6 dims (Spearman ≥ 0.95, ≤5% local non-monotonic points) | Roadmap v2.0 §3.9 protocol | Automation script over new engine | V4.0-B1, B2 | Spearman ≥ 0.95 × 6 dims PASS | 2 d |
| **V4.0-C1** | Re-render parallel corpus with waveguide engine: re-run OpenSinger + Opencpop 6D control extraction + DSS waveguide rendering → new paired corpus (checksummed) | [internal] data pipeline (data02b/OpenSinger ingestion), S2 alignment audit + blacklist (3,982 excluded) | New renderer flag in pipeline; determinism re-check (5 identical renders bit-match) | V4.0-A5, A6 | ≥ 98% pair success; rendering 100% deterministic; blacklist re-applied | 1 wk + 20 GPU-h |
| **V4.0-C2** | Tract calibration on real audio: optimize B-spline control points (damping / diameters) against real sustained vowels (AVID speech + OpenSinger) with spectral-envelope loss | Webster-PINN-SVS training-loss pattern; [internal] parselmouth envelope pipeline | Calibration dataset curation + envelope-loss tuning; periodic stability guard | V4.0-A2, A3, C1 | Calibrated params reduce envelope LSD vs un-calibrated baseline on held-out vowels (LSD improved ≥ 2 dB) | 1 wk + 10 GPU-h |
| **V4.0-C3** | Webster-PINN inversion module: geometry MLP → A(x) + Robin radiation ζ, trained with PDE/BC residuals + audio/probe losses (DDSP stabilizer path OK) | Webster-PINN-SVS (QMUL, ICASSP 2026; arxiv 2602.13834) | Subset to normal singing vowels; DDSP stabilizer removed at inference | V4.0-C2 (audio), V4.0-A1 (render graph ref) | Inversion converges on sustained /a/ /i/ /u/; recovered A(x), ζ stable under ±10% pitch shift and grid-size change | 1 wk + 15 GPU-h |
| **V4.0-C4** | Independent FDTD–Webster solver (explicit finite-difference discretization, NOT in the training graph) for post-render validation | Webster-PINN-SVS (independent FDTD evaluation is from the source paper's method) | Implement standalone solver + harness | V4.0-A1 | Solver self-test reproduces reference vowel envelopes; no shared code with training graph | 2 d + 1 GPU-h |
| **V4.0-C5** | A16-B validation gate: export PINN-inverted (Â, ζ) and calibrated tract params to C4; compute post-render envelope LSD vs reference; geometry stays a *proxy* until physiological anchoring (A16-B) | Webster-PINN-SVS post-render protocol | Gate integrated into DSS verification harness (bi-weekly run); A16-A (solver independence) + A16-B (proxy-only) screening | V4.0-C3, C4 | Post-render LSD within ±3 dB of reference across vowels, 3 discretization settings → **passes V4.0-07**; proxy flag enforced | 2 d |
| **V4.0-D1** | Distillation: train a lightweight FIR/resonator approximation (e.g., all-pole vocal-tract filter with same control axes) from waveguide renders to restore RTF ≤ 1.0 | [internal] v6 formant-style filter (baseline for distil student) | Distillation loss (waveguide teacher) + control-axis-preserving student constraints | V4.0-A4, A6 | Student output LSD ≤ 3 dB from teacher across corpus (necessary, not sufficient) AND equivalence battery: formant-trajectory, group delay, transient, Zbio-intervention direction, monotonicity Spearman ≥ 0.95, Jacobian(control→output) → **passes V4.0-09** | 1 wk |
| **V4.0-D2** | Streaming inference pipeline: integrate V4.0 tract (full or distilled) into `dss_control_stream.py` frame API with sample-exact timestamps; mode switch full/light | [internal] v1.0-Control-Core streaming API (10 ms frames) | New renderer back-end registration; config flag | V4.0-D1 | Streaming parity: frame-aligned outputs match offline render bit-identical | 2 d |
| **V4.0-D3** | Performance benchmark: RTF, memory, latency on target GPU + CPU edge profile; write baseline JSON | — | Benchmark harness + regression threshold | V4.0-D2 | RTF ≤ 1.0 (System hard limit); record numbers → **passes V4.0-06** | 1 d |

### 3.3 V4.0 Stage Acceptance (runs at end of phase)
V4.0-01 identity ≥ 0.99/dim · V4.0-02 forbidden leakage < 5 cents · V4.0-03 monotonicity · V4.0-04 envelope **ΔLSD ≤ +0.1 dB (median), ≤ +0.3 dB at 95th pct** vs v6 · V4.0-05 60 s stability · V4.0-06 RTF · V4.0-07 A16-A post-render · V4.0-08 A10 guardrail clean · V4.0-09 distillation equivalence (Mode B ≡ Mode A). All gates re-run via existing harness (`verify_m3.py` / `verify_m55_*` extensions).

### 3.4 Phase Effort
Engineering ≈ 6 person-weeks; GPU ≈ 60 h. Parallelizable: A4 ‖ C3/C4 (geometry aspects) after A1.

---

## 4. Phase V4.1 — Flow-Match Conditional Residual (M6 Upgrade)

### 4.1 Phase Objective
Upgrade the deterministic M6 residual renderer to a conditional flow-matching sampler p(Δy|y_dsp, Zbio, 6D, style) with 8-step Euler integration; keep band decomposition, discriminator, and A12; add perceptual alignment; build the singing-domain scorer.

### 4.2 Component List

| ID | Component (Scope) | Reference (Ref) | Self-Dev / Internal | Deps | Gate (accepted when…) | Effort |
|:--|:--|:--|:--|:--|:--|:--|
| **V4.1-A1** | Flow-matching framework adapter: conditional flow matching (CFM) objective, 8-step Euler sampling, time-conditioned velocity field network (DiT or Conv-Attn blocks) | DiffSinger-RectifiedFlow (openvpi, flows config); CEUR paper15 (8-step RTF<0.02, MOS≈3.76) | SVS-conditioning layer (mel→latent) adapted to waveform-residual prediction; CMODE in PyTorch | V4.0-D2 (inference back-end for data gen) | Reconstruction: 8-step output matches 64-step within perceptual tolerance; RTF < 0.02 at 8 steps | 1 wk + 10 GPU-h |
| **V4.1-A2** | Band-limited residual targets pipeline (offline): compute r_i = bandpass(y_real − y_dsp) for the 4 bands; store as flow targets | [internal] `m6_resnet.py` `band_targets()` — reuse verbatim | Data-loader integration + alignment audit with new V4.0 corpus | V4.0-C1 | 41.6k usable pairs have band targets; histogram sanity (energy in-band ≥ 90%) | 2 d |
| **V4.1-A3** | Zbio per-band conditioning: each flow-block FiLM-modulated by its own Z-subspace (Z_expression→R_periodicity, Z_airflow→R_noise, Z_resonance→R_resonance, Z_glottal→timing) | [internal] `m6_resnet.py` FiLMBlock (keep); v3 §8.4 | Per-band subspace routing + zero-init modulation | V4.1-A1 | Ablation: removing one subspace degrades that band's loss ≥ 20% and does not degrade others | 3 d |
| **V4.1-A4** | A12 hard constraint module: α = α_max·sigmoid(a_raw), α_max = 0.3 (bounded BY CONSTRUCTION — supersedes softplus); residual-spectrum energy cap in physiologically-plausible bands; L_physical floor term (‖y_final − y_dsp‖ bounded) | [internal] A12 implementation in `m6_resnet.py`; A13 schedule (roadmap v2.0 §4.4) | Flow-specific constraint (velocity-field boundedness) + spectral-band energy lagrangian | V4.1-A1 | Max ‖α·Δy‖/‖y_dsp‖ < 0.3 across corpus; α tensor in [0, 0.3] per sample; band-energy outside plausible range < 10% | 2 d |
| **V4.1-B1** | Flow-M6 training pipeline: frozen L1+L3, train flow-M6 with (L_flow + L_band + L_physical + L_adv); cosine LR, grad-clip, checkpoint policy | [internal] `train_m6b.py`, `m6_discriminator.py` (WGAN-GP + spectral norm + Zbio-conditioned bottleneck) | Flow objective wiring + schedule | V4.1-A1..A4, V4.0-C1 | Loss convergence (flow loss ↓ monotonic); no NaN; discriminator train/eval curves healthy | 1 wk + 60 GPU-h |
| **V4.1-B2** | Discriminator integration & adversarial loop (retained as-is, re-connect to flow generator) | [internal] `m6_discriminator.py` | Adversarial-to-flow rewards (pathwise) | V4.1-B1 | GAN step improves output perceptual distance (no mode collapse) | 2 d |
| **V4.1-B3** | Perceptual alignment losses: CLAP + HuBERT frozen embeddings on final output vs real targets; gradient norm balanced (GradNorm-lite pattern) | CLAP (LAION-AI), HuBERT (fairseq) — frozen checkpoints | Multi-encoder weighting + logging | V4.1-B1 | Embedding cosine distance on validation drops ≥ 15% vs no-perceptual-loss baseline | 3 d |
| **V4.1-B4** | A13 weight schedule: L_physical dominant early (α=1.0, β=0.5, γ=0.0 for 20 epochs) then ramp perceptual/flow weights; cosine annealing | Roadmap v2.0 §4.4 table | — | Schedule implementation verified (weight curves match spec); no loss oscillation post-warmup | 1 d |
| **V4.1-B5** | Anti-shortcut verification battery for flow-M6: identity collapse, Zbio sensitivity, residual magnitude, conditional independence, discriminator collapse + **A17 stochastic contract (same-seed determinism, causal-observable variance ≈ 0)** | [internal] `verify_m60_anti_shortcut.py` (5 tests) | Extend for stochastic sampler (N-seed determinism + causal-observable variance checks) | V4.1-B1 | All 5 tests PASS on frozen test split → **V4.1-08 partially**; seed battery → **V4.1-09** | 3 d |
| **V4.1-C1** | Singing-domain quality scorer: fine-tune SingMOS (or custom SVS classifier) on a **seed A/B preference + MOS dataset** to replace biased MOSNet | SingMOS (external OpenMOS nnet), MOSNet — retrain head; [internal] DATA-05 annotator | Domain-adaptation dataset build (physical-timbre negatives), scorer API | **Seed A/B data**; V4.1-B5 | Scorer correlates with human A/B picks ≥ 0.85 agreement on held-out set | 1 wk |
| **V4.1-C2** | MOS + A/B listening test campaign (≥100 pairs) using scorer + human protocol **(produces Expanded A/B dataset)** | [internal] `data05_annotator.py` | Test set construction + blinded orchestration | V4.1-C1 | ΔMOS vs v3 (DSS + deterministic M6) ≥ +0.5 **AND 95% CI lower bound > 0** → **V4.1-01**; A/B preference > 50% **AND 95% CI excludes 50%** | 1 wk (human time) |
| **V4.1-C3** | Band separation audit on flow-M6 output: in-band energy fraction per residual band (STFT) | [internal] `band_separation_loss` logic (validated method) | Output-only audit (vs training-loss form) | V4.1-B1 | In-band fraction ≥ 0.8 per band → **V4.1-06** | 1 d |
| **V4.1-C4** | Control stability regression: re-run V4.0-01..03 (identity, leakage, monotonicity) on final flow-M6 output | V4.0 harness | — | All pass → **V4.1-03** | 1 d |
| **V4.1-C5** | Real-time benchmark of flow-M6: 8-step inference RTF + memory | — | — | RTF < 0.05 (Phase acceptance) → **V4.1-05** | 1 d |

### 4.3 V4.1 Stage Acceptance (consolidated)
V4.1-01 MOS Δ≥+0.5 (scorer secondary; blind human A/B primary) · V4.1-02 A12 (band energy + α∈[0,0.3] by construction) · V4.1-03 control stability · V4.1-04 CLAP/HuBERT alignment · V4.1-05 RTF<0.05 · V4.1-06 band fraction ≥0.8 · V4.1-07 discriminator collapse-free · V4.1-08 Zbio ablation degrades quality · V4.1-09 stochastic causality contract (A17).

### 4.4 Phase Effort
Engineering ≈ 7 person-weeks; GPU ≈ 150 h. Parallelizable: C1 scorer ‖ B1 flow training (scorer uses separate data).

---

## 5. Phase V4.2 — Bio Inversion + Joint Fine-Tuning (+ HIL Closure)

### 5.1 Phase Objective
Integrate physics-informed bio inversion (KAN) so Zbio is anchored by real tract geometry + respiration; anchor EGG supervision; run full joint FT (M5 decoder + flow-M6) with Zbio drift rollback; re-validate the human-in-the-loop loop end-to-end; optional edge deployment.

### 5.2 Component List

| ID | Component (Scope) | Reference (Ref) | Self-Dev / Internal | Deps | Gate (accepted when…) | Effort |
|:--|:--|:--|:--|:--|:--|:--|
| **V4.2-A1** | KAN operator implementation: nested 3-layer KAN with learnable B-spline bases for audio-spectrum → 19-node vocal-cavity area mapping | KAN physics-informed inversion (Scientific Reports 2026; algorithm from paper — no public code, re-implement) | Efficient B-spline basis eval (GPU); gated recurrent respiration module with mass–momentum conservation | — | KAN forward reproduces reference mapping on synthetic data (LSD < 1.5 dB, sub-band error < 7%) — **evidence class: SYNTHETIC, ladder L0** (implementation correctness only, NOT any physical fidelity) | 1.5 wk + 20 GPU-h |
| **V4.2-A2** | KAN training on aligned acoustic–physiological pairs: 19-node CSA areas + expiratory flow/pressure; wave-equation residual + fractional-order temporal regularization | Same paper (regularization scheme) | Dataset construction (ultrasound/pressure scarce → use FDTD-validated proxies first, real data when available) | V4.2-A1 | Held-out geometry MAE-CSA ≤ 0.23; respiration RMSE-P ≤ 0.52 (paper-competitive) — **evidence class: PROXY training evidence (validated by FDTD), ladder L1; G1 only, G2 not claimable** | 1 wk + 30 GPU-h |
| **V4.2-A3** | Projection of inverted geometry/respiration into Zbio subspaces under A_bio mask: Z_resonance (tract posture), Z_airflow (subglottal pressure evolution); L_causal enforces forbidden ≈ 0 | [internal] M3.2 A_bio; [internal] M5 L_causal implementation | Projection head + masked Jacobian; group-wise supervision for L_aux | V4.2-A2, V4.0-C5 (validated proxies) | Intervention: Z_resonance +10% → tract posture shifts directionally; no pitch collapse; forbidden drift ≤ 0.06% | 4 d |
| **V4.2-A4** | A16-A re-validation of inverted geometry: feed KAN outputs to independent FDTD solver (reuse V4.0-C4); flag/anchor only valid samples; then A16-B physiological sanity screening (real-geometry constraints, EGG-derived formant consistency) — consumed as soft proxy, never ground truth | V4.0-C5 gate pattern; A16-B rules (Plan §2) | Batch validator for proxy labels + proxy-flag store | V4.2-A2, V4.0-C4 | ≥ 90% of inverted geometry passes post-render LSD window; A16-B screening applied → labels enter supervision as flagged proxies | 2 d |
| **V4.2-B1** | Geometry proxy labels: produce ≥ 500 FDTD-validated tract-geometry annotations over validation subset for Z_resonance supervision/eval | [internal] corpus pipeline | Label store + validation split | V4.2-A4 | 500-sample validated set; per-utterance metadata; checksummed | 1 wk |
| **V4.2-B2** | AVID EGG 6D control extraction (deterministic) + bio states (closure, collision, turbulence) → builds supervised targets for L_aux | [internal] `data02b_avid.py` (gated to M6.0-B kickoff) | Completion + alignment to M5 head-B outputs | — | Extracted states cover 19 speakers; oracle tests pass (11/11 pattern) | 1 wk |
| **V4.2-C1** | Joint compute graph: L1(frozen) → L2(M5 encoder + decoders) → L3(waveguide/DSP, frozen) → flow-M6; verify gradient flow end-to-end incl. through residual connection | [internal] M5.2+M6.2 joint-FT design (14 sections, ~102 GPU-h base) | Re-wire for flow-M6 + waveguide; gradient-flow sanity tests | V4.1-B1 (flow-M6), V4.2-A3, B1, B2 | Gradient norms finite for every module; residual connection backprops to M5 ✓ | 4 d |
| **V4.2-C2** | Two-stage FT protocol: Stage-1 decoder-only FT (frozen encoder/flow-M6) → Stage-2 full-param with progressive unfreezing (M5 enc 1e-6 → 5e-6; M6 1e-5); LR schedules per M5.2 doc | [internal] M5.2+M6.2 doc §3 (progressive unfreezing table) | Flow-M6 variant of schedules; activation memory pass | V4.2-C1 | Stage-1: L_acoustic < 0.05, L_bio < 0.02; Stage-2: no loss oscillation post-unfreeze | 2 wk + 120 GPU-h |
| **V4.2-C3** | Zbio semantic-drift detection + rollback: IT-01..06 battery, drift ΔR² ≤ 0.2, checkpoint every 5k, 3-strikes rollback | [internal] `detect_zbio_semantic_drift` (M5.2-08) | Extend to include geometry-anchored interventions | V4.2-C2 | All IT drift ≤ 0.2; rollback triggers correctly in dry-run → **V4.2-04** | 3 d |
| **V4.2-C4** | Expressiveness evaluation: style-switch (spectral distance / smoothness), distribution-distance FID(styles) reported (not "higher is better"; no degradation vs v3/v4.1 within-style FID), style classifier > 85% | [internal] M5.2-06 protocol | Retarget to flow-M6 outputs | V4.2-C2 | Style-separability + within-style-realism + smoothness all PASS → **V4.2-06** | 2 d |
| **V4.2-C5** | Long-sequence stability: 5-min render drift bounds (pitch < 10 cents, energy < 3 dB, spectral centroid < 100 Hz); used to gate joint FT | [internal] M5.2-07 protocol | — | All drift bounds hold → **V4.2-07** | 2 d + 5 GPU-h |
| **V4.2-C6** | Full-chain naturalness: singing-domain scorer + human MOS on final chain | V4.1-C1 scorer; DATA-05 human tool | Test batch + statistical report (paired test + effect size + 95% CI, R2-02) | V4.2-C2, C5 | Scorer MOS > 3.5 (secondary) and human ΔMOS ≥ +0.5 vs V4.1 **with 95% CI lower bound > 0 and significant paired test** → **V4.2-05** | 1 wk (human + bench) |
| **V4.2-D1** | HIL-01 re-validation: NL feedback → Zbio adjustments → expected perceptual change; ≥ 85% agreement with user verdicts | [internal] `hil_01_feedback_mapper.py` | Re-tune subspace gains after joint FT | V4.2-C2 | Agreement ≥ 85% → **V4.2-09** | 2 d |
| **V4.2-D2** | HIL-02 expression reward model: train RM on A/B preference (≥100 pairs) and integrate as contrastive loss term (λ=0.1 path) | [internal] M5.2 §9.2 reward-loss; internal preference data | RM training + integration gate | V4.2-C2, A/B data | RM aligns with human A/B ≥ 85%; when added, no quality drop | 1 wk |
| **V4.2-D3** | HIL-03 guardrail recalibration for joint model: spectral centroid + scorer + G-gate integrity + auto-rollback thresholds adjusted to flow-M6/waveguide outputs | [internal] `hil_03_guardrail.py` | Threshold re-derivation from new distribution | V4.2-C2 | Guardrail fires on synthetic mechanical-buzz corpus; false-positive < 5% | 2 d |
| **V4.2-D4** | Edge inference optimization (optional): INT8 quantization + pruning (30% sparsity) with < 5% quality drop; < 10 ms/frame CPU | [internal] M5.2-09 guideline | Quantized graph + regression benchmark | V4.2-D3 | Quality drop < 5%; latency meets target → **V4.2-08** | 1 wk |
| **V4.2-D5** | Final acceptance & close-out: run complete v4.0 gate suite (V4.0-01…V4.2-09), archive checkpoints + configs + eval-set checksums, update README/PROJECT artifact index | [internal] VERIFICATION_CRITERIA_INDEX.md + **Plan §6.6 Freeze Contract (R2-05)** | Final integrated report | All above | **V4 Architecture Freeze Contract (Plan §6.6) satisfied** — Tier-1 = 100% PASS, Tier-2 = 100% PASS, Tier-3 = human PASS w/ statistics, A16-B evidence level documented (G1≠G2), A17 PASS, Mode A/B equivalence PASS, rollback tested, checksums archived → **v4.0 tag** (this contract supersedes the coarse "100% of applicable gates PASS" rule) | 1 wk |

### 5.3 V4.2 Stage Acceptance (consolidated)
V4.2-01 intervention validity · V4.2-02 EGG closure MAE<5% · V4.2-03 **G1** (solver-consistent, MAE-CSA ≤ 0.23) **& G2** (physiologically anchored, A16-B sanity-screened; "not measurable" until REAL geometry exists) · V4.2-04 Zbio drift ≤0.2 · V4.2-05 human MOS>3.5 AND Δ≥+0.5 vs V4.1 with 95% CI lower bound > 0 (5% significance, paired) · V4.2-06 expressiveness (separability + within-style realism + smoothness) · V4.2-07 long-seq · V4.2-08 edge (optional) · V4.2-09 HIL ≥85%. *All gates report evidence class {training / validation / physiological} per Plan §4.2.4.*

### 5.4 Phase Effort
Engineering ≈ 10 person-weeks; GPU ≈ 250 h. Parallelizable: A1/A2 (KAN) ‖ B2 (AVID ext.); D2 (reward model) can start early if A/B data exists.

---

## 6. Critical Path & Milestones

```
V4.0:  A1 → A2 → A5 → C1 → B1/B2 → C2 → C3 → C5 ──► [V4.0 gates]
        └──────────────── A6 gate at A5 ▸ all later ─┘
V4.1:  A1 → A3 → B1 → B4 → B5 ─► C2(mos) ─► [V4.1 gates]
        └── A2 (independent)    └► C1 scorer ┘
V4.2:  A1 → A2 → A3/A4 → B1 ─► C1 → C2 → C3 →► C6 ─► D5
        └── B2 (independent) ─┘
```

| Milestone | Gate Set | Expected (after effort estimates) |
|:--|:--|:--|
| v4.0-Tract | V4.0-01..09 | ~week 6 |
| v4.1-FlowRes | V4.1-01..09 | ~week 14 |
| v4.2-BioJoint | V4.2-01..09 | ~week 24 |

---

## 7. Full Acceptance-Gate Index (Mapping to Components)

| Gate | Owner Component(s) | Metric Bound |
|:--|:--|:--|
| V4.0-01 identity | B3, C5 | corr ≥ 0.99 / dim |
| V4.0-02 forbidden leakage | B1, B3 | < 5 cents |
| V4.0-03 monotonicity | B3, D1(student) | Spearman ≥ 0.95 |
| V4.0-04 envelope | C2, C5 | ΔLSD ≤ +0.1 dB median / ≤ +0.3 dB 95th pct vs v6 |
| V4.0-05 stability | A6, C1 | 60 s clean |
| V4.0-06 RTF | D1, D3 | ≤ 1.0 |
| V4.0-07 A16-A post-render | C3, C4, C5 | ≤ 3 dB window |
| V4.0-08 A10 | A6 + (HIL-03 infra) | guardrail clean |
| V4.0-09 distillation equiv. | D1, D2 | Mode B ≡ Mode A (trajectory/GD/transient/Jacobian/monotonicity/Zbio-intervention direction; LSD ≤ 3 dB nec. not suff.) |
| V4.1-01 MOS gain | C1, C2 | ≥ +0.5 & 95% CI lower bound > 0 |
| V4.1-02 A12 | A4 | band-energy + α∈[0,0.3] by construction |
| V4.1-03 control stab | C4 | re-pass V4.0-01/02/03 |
| V4.1-04 perceptual | B3 | cosine dist ↓ ≥15% |
| V4.1-05 RTF flow | A1, C5 | < 0.05 |
| V4.1-06 band fraction | A2, C3 | ≥ 0.8 |
| V4.1-07 discriminator | B2, B5 | collapse-free |
| V4.1-08 Zbio ablation | A3, B5 | degrades when removed |
| V4.1-09 stochastic causality (A17) | B5, A4 | seed determinism; Var(f0)<5 c, Var(timing)<1 ms, Var(centroid)<50 Hz |
| V4.2-01 intervention | C3 | drift ≤ 0.2 |
| V4.2-02 EGG | B2, C1 | MAE < 5% |
| V4.2-03 geometry | A1, A2, A4 | G1: MAE-CSA ≤ 0.23 (PROXY validated); G2: A16-B physiologically sanity-screened (REAL), "not measurable" until REAL geometry exists |
| V4.2-04 Zbio drift | C3 | \|ΔR²\| ≤ 0.2 |
| V4.2-05 MOS | C6, D5 | > 3.5 & Δ≥+0.5 vs V4.1, 95% CI lower bound > 0, paired-significant |
| V4.2-06 expressiveness | C4 | separability + within-style realism + smoothness (FID not directional) |
| V4.2-07 long-seq | C5 | drift bounds |
| V4.2-08 edge (opt.) | D4 | < 5% qual / < 10 ms |
| V4.2-09 HIL | D1, D2 | ≥ 85% agreement |

---

## 8. Version History

| Version | Date | Author | Changes |
|:--|:--|:--|:--|
| 0.1 | 2026-09-11 | Architecture | Initial component-level WBS: 48 components (V4.0 ×17, V4.1 ×14, V4.2 ×17), dependency graph, per-component gates, effort estimates |
| 0.2 | 2026-09-11 | Architecture | v4.0-R1 hardening after third-party architecture review: V4.0-04 gate → ΔLSD (median ≤ +0.1 dB / 95th ≤ +0.3 dB); new V4.0-09 distillation-equivalence gate (V4.0-D1 battery, incl. Jacobian/Zbio-intervention/monotonicity); A12 α = α_max·sigmoid(a) ∈ [0, 0.3] (V4.1-A4, V4.1-02, was softplus vs [0,1] mismatch); new V4.1-09 stochastic causality gate (A17, in V4.1-B5); A16 → A16-A (solver independence, V4.0-C5/V4.2-A4/V4.0-07) + A16-B (physiological grounding, proxy-not-truth); V4.0-A1 gate clarified as an A16-A-class solver-independence check (not physiological fidelity — deferred to C2/V4.0-04/A16-B) |
| 0.3 | 2026-09-11 | Architecture | v4.0-R2 hardening (second review): statistical human gate on V4.1-01/V4.2-05 and V4.1-C2/V4.2-C6 (ΔMOS + effect size + 95% CI lower bound > 0; A/B preference > 50% with CI excluding 50%); V4.2-C1 (scorer) restricted to seed A/B set, V4.1-C2 produces the Expanded A/B dataset (bootstrap de-circularization, Plan §4.5); KAN evidence labels on V4.2-A1/A2/A4 (SYNTHETIC-L0 / PROXY-L1; G1≠G2); FID directionality fix (V4.2-C4); V4.2-D5 freeze condition replaced by Plan §6.6 V4 Architecture Freeze Contract |

---

*Execution entry points (ready to start today): V4.0-A1 (waveguide base) and V4.1-A2 (band targets on new corpus) are leaf tasks with no unmet dependencies. V4.2-B2 (AVID 6D extraction) and V4.2-D2 data collection can also begin concurrently.*