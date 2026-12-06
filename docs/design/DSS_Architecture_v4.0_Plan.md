# DSS Architecture v4.0 Plan — Integrating State-of-the-Art Physics & Neural Rendering

**Document Status:** DRAFT for review (planning/design document) — hardened 2026-09-11
**Date:** 2026-09-11
**Version:** 0.3 (Planning; incorporates v4.0-R1 5-P0 hardening + v4.0-R2 acceptance/evidence hardening — evidence classes, statistical human gate, bootstrap A/B, KAN evidence ladder, freeze contract)
**Core Philosophy (inherited from v3.0):** Physics First, Neural Refinement, Causal Verifiability
**Baseline:** docs/architecture/DSS_Architecture_v3.0.md (final), M5.5 Zbio freeze v1.1, M6.0-06 corpus closure

---

## 1. Executive Summary

### 1.1 Purpose

This document specifies the **v4.0 architecture roadmap** for the DSS Causal Biological Singing System. v3.0 established a four-layer causal stack (L1 Causal Controller → L2 Biological Latent Space → L3 Physics Renderer → L4 Neural Residual Renderer) with a verified parametric control pathway and structured, intervenable latent space. v4.0 keeps this stack and its governing axioms intact, and upgrades each layer with **field-proven, peer-reviewed techniques** available in mid-2026, clearly separating **referenceable assets** (open-source code / papers to reuse or port) from **self-developed components** (the causal-integrity layers that constitute the project's differentiation).

### 1.2 What v4.0 Changed Compared to v3.0

| Layer | v3.0 (baseline) | v4.0 (target) | Reference Asset |
|:--|:--|:--|:--|
| L1 Causal Controller (M3.2) | Frozen; cross-talk mitigated via M^(-1) pre-decoupling | **Keep frozen**; add sweep-based monotonicity re-verification after downstream upgrades | — (self, existing) |
| L2 Bio Latent Space (M5) | VAE-derived Zbio (4×8D), EGG-supervised on AVID | **Physics-informed bio inversion**: KAN-operator audio→vocal-tract geometry/respiration, EGG anchoring, Z_glottal/Z_airflow refined from real physiology | KAN inversion (Sci. Reports 2026), AVID EGG |
| L3 Physics Renderer (DSS) | LF glottal source + F1–F3 formant resonator | **Dual-track vocal tract**: (a) differentiable Kelly–Lochbaum waveguide (training/forward), (b) Webster-PINN for physics-informed offline inversion & validation | VocalTrax, Webster-PINN-SVS (ICASSP 2026) |
| L4 Residual Renderer (M6) | Deterministic FiLM residual (y_dsp + α·Δy) | **Conditional flow-matching residual** (8-step, real-time), Zbio+6D FiLM conditioning retained, A12 hard constraint | DiffSinger-RF, flow+DDSP (CEUR 2026), DDSP-SVC, pc-ddsp |
| Perceptual Alignment | MOSNet-in-loop (flagged bias) | **Demo embedding alignment** (CLAP/HuBERT) + singing-domain quality scorer | CLAP, HuBERT |
| Joint Training | M5.2+M6.2 design (~102 GPU-h) | Extended with flow-matched M6, Zbio drift rollback, physics-consistency loss (A13) | Internal M5.2+M6.2 doc |

### 1.3 Guiding Principle

> **Reference everything that is proven; self-develop only what the causal-integrity philosophy requires.**

The project's irreplaceable value is the **causal, intervenable biological coordinate system (Zbio)** and its verification framework. Every adopted external technique must be grafted onto this system without weakening it — otherwise the system degenerates into just another black-box SVS.

**Terminology:** every external paper/code asset is a **candidate transplant**, not a *reference*, until it is re-implemented and validated *inside* DSS. A result being published and peer-reviewed outside proves the technique can work in the source's conditions; it does **not** prove it works inside DSS's causal stack. Each candidate transplant therefore carries its own entry in the verification matrix (WBS Ref column) and only becomes a proven *reference* after its DSS-internal acceptance gate passes.

---

## 2. Design Philosophy and Axioms

v4.0 inherits all axioms from v3.0/roadmap v2.0 and adds three working principles:

- **A15 (Physical-Informability):** Where real physiological data is scarce, physics-informed neural operators (PINN / KAN with PDE-BC residuals) are the preferred source of proxy supervision — they carry physical authority into the latent space without requiring invasive data.
- **A16-A (Solver Independence):** Any physics-informed component whose "inversion result" is used as supervision must be validated against an **independent solver** (different discretization/implementation) to avoid inverse-crime artifacts — adopted from the vocabulary of Webster-PINN-SVS (QMUL). This primarily establishes **G1: Solver-consistent geometry fidelity**.
- **A16-B (Physiological Grounding):** Solver consistency proves *self-consistency*, **not** physiological truth. Recovered geometry is a **proxy**, never "ground truth", until it is anchored against genuine physiological observations (AVID EGG closure/quotient, real tract anatomy — MRI/ultrasound when available —, speaker-specific anatomical constraints, formant trajectories, closure quotient). Until such anchoring exists, every downstream target derived from inverted geometry (Z_resonance / Z_airflow supervision) must be treated as a soft proxy target and documented as such — "two solvers agreeing on a wrong answer" is a named failure mode that A16-B is designed to bound. This establishes **G2: Physiologically anchored geometry fidelity**.
- **A17 (Controlled Stochasticity):** Stochastic generation is confined to the residual "humanity gap". Reproducibility contract: same control stream + same Zbio + same seed ⇒ bit-identical output; seed variation ⇒ microtexture variation ONLY. Formally, for every causal observable `O` with target `T` and seed `s`: `MAE_s(O(x,s), T) < ε_O` and `Var_s(O(x,s)) ≤ ε_O_var` — i.e. the seed-ensemble mean reproduces the target and the seed-ensemble spread is bounded (f0: `ε_f0 < 5 cents`, `Var < 5 cents²`; timing: `< 1 ms`, `< 1 ms²`; spectral centroid: `< 50 Hz`, `< 50 Hz²`). Randomness never enters the causal control layer (a seed must not be able to move a causal observable).

Core axioms that remain binding:
- A3 (Quality-Control Zero-Sum) — forbids returning to bolt-on black-box control.
- A6 (Single Ownership / causal independence) — forbids cross-talk in any upgraded mapping.
- A9 (Post-Filter Unreachability) — forbids "chain-end EQ" shortcuts for timbre.
- A10/A10-F (Mechanical Attractor / frequency dependence) — governs all neural additions; mandatory HIL-03 guardrail.
- A12 (Residual Positivity + Bounded Strength) — the residual renderer only adds the "humanity gap" AND its strength is architecturally bounded: `y_final = y_dsp + α·Δy` with `α = α_max · sigmoid(a_raw)`, `α_max = 0.3` (default, configurable), so `α ∈ [0, α_max]` **by construction** — the architecture and every acceptance gate use this single definition (the previous softplus `α ≥ 0` is superseded).
- A13 (Multi-Domain Stability), A14 (Identifiability) — retain from roadmap v2.0.

---

## 3. Architecture Overview (v4.0)

```
[User Input: Sheet Music + Lyrics + Reference Singer Audio]
                        │
                        v
┌──────────────────────────────────────────────────────────────┐
│ L1 · Causal Controller (M3.2) — FROZEN                       │
│ Output: 6D Control Stream [f0, tension, airflow, larynx,     │
│                           omega, attack] + M^(-1) pre-decouple│
└────────────────────────────┬─────────────────────────────────┘
                             │ 6D stream
                             v
┌──────────────────────────────────────────────────────────────┐
│ L2 · Bio-State Model (M5) — UPGRADED                         │
│ • Zbio 4×8D (kept)                                            │
│ • NEW: KAN bio-inverter (audio → tract geometry, respiration)│
│ • AVID EGG anchoring (existing) + physics-informed priors     │
│ Heads A/B/C (refined DSP, bio aux, acoustic features) — kept  │
└────────────────────────────┬─────────────────────────────────┘
                             │ Zbio (32D) + refined DSP params
                             v
┌──────────────────────────────────────────────────────────────┐
│ L3 · Physics Renderer (DSS) — UPGRADED, DUAL-TRACK            │
│ Track-A (forward, differentiable):                           │
│   LF glottal source (kept) → Kelly–Lochbaum waveguide tract  │
│ Track-B (offline, validation only):                          │
│   Webster-PINN inversion → independent FDTD post-render       │
└────────────────────────────┬─────────────────────────────────┘
                             │ y_dsp (physical waveform)
                             v
┌──────────────────────────────────────────────────────────────┐
│ L4 · Conditional Flow-Matching Residual (M6) — UPGRADED       │
│ • Zbio + 6D FiLM conditioning (kept)                          │
│ • Flow-Matching residual sampler (8-step)                     │
│ • Four-band residual decomposition (kept)                     │
│ • A12: y_final = y_dsp + α·Δy, α = α_max·sigmoid(a) ≤ 0.3     │
└────────────────────────────┬─────────────────────────────────┘
                             │
                             v
                    FINAL OUTPUT (controllable,          ▲
                     interpretable, human-like)          │
              Human Feedback Loop (HIL-01/02/03, kept):   │
              NL feedback → Zbio subspace adjustment      │
              A/B preference → expression reward model    │
              A10 guardrail → auto-rollback               │
```

> **Cross-cutting: Causal Contract Verifier** (non-generating, spans L1→L4). A dedicated verifier continuously asserts the causal contract across every layer upgrade: `∂output/∂control` identity, `∂Zbio/∂control` Jacobian leakage < 5 cents, `∂audio/∂Zbio` intervention paths, monotonicity (Spearman ≥ 0.95), and the A17 seed→variance contract. It is a *test artifact*, not a network — it can never be trained to "pass" itself, and its assertions are what gate milestones (§6) and the runtime A/B mode selection (§4.3.3).

### 3.1 Data Flow (v4.0 additions in bold)

| # | Source | Destination | Data | Purpose |
|:-:|:--|:--|:--|:--|
| 1 | User | L1 | Score + Lyrics + Ref Audio | Performance spec |
| 2 | L1 | L2 | 6D stream | Causal trajectory |
| 3 | L2 (+KAN) | L3 | Zbio + refined DSP + **tract geometry proxy** | Biological state → physics |
| 4 | L3 | L4 | y_dsp | Acoustic foundation |
| 5 | L2+L1 | L4 | Zbio + 6D | Residual conditioning |
| 6 | L4 | Output | y_dsp + α·Δy | Final audio |
| 7 | Real vocals | L2 | **KAN-inverted geometry (proxy)** + EGG-derived states | Proxy anchoring (A16-B) |
| 8 | Human feedback | System | Structured Zbio adjustments | Iterative refinement |

---

## 4. Layer-by-Layer Upgrade Specification

### 4.1 L1 — Causal Controller (M3.2): KEEP FROZEN

**Decision:** No architectural change. The control core is verified (identity ≥ 0.99, Jacobian leakage < 5 cents, streaming API). Downstream upgrades must not degrade its identity or causality.

**Actions:**
- Re-run monotonicity protocol (Spearman ≥ 0.95) after each downstream upgrade to confirm the renderer did not re-couple control axes (roadmap v2.0 §3.9).
- Keep `cross_talk_matrix` M^(-1) pre-decoupling as the only adapter-facing mitigation.

**Reference:** none needed. **Self-developed:** none.

### 4.2 L2 — Biological State Model (M5): PHYSICS-INFORMED BIO INVERSION

#### 4.2.1 Keep
- Zbio structured 4×8D (Z_glottal / Z_airflow / Z_resonance / Z_expression), grouped KL, causal consistency loss L_causal from M3.2's A_bio.
- AdaLN style injection, causal TCN + GRU temporal encoder, triple-head decoder (A/B/C).

#### 4.2.2 Upgrade — KAN Bio-Inversion Module (REFERENCE: Sci. Reports 2026)
- Port the nested three-layer **Kolmogorov-Arnold (KAN) operator** mapping audio spectrum → 19-node vocal-tract cross-sectional areas + respiration dynamics, with embedded mass-momentum conservation and wave-equation residuals.
- Use inverted geometry as **proxy supervision** for Z_resonance (formant/tract posture) and Z_airflow (subglottal pressure evolution).
- **Self-developed guardrails:** project inverted geometry into Zbio subspaces under the A_bio causal mask (forbidden partial derivatives kept ≈ 0); enforce **A16-A** by validating the inverter against the independent FDTD solver (§4.3 Track-B) before using its output as supervision, and **A16-B** by consuming geometry only as a *soft proxy* (weighted, never "ground truth") pending real physiological anchoring (EGG, tract data, speaker anatomical constraints).

#### 4.2.3 EGG Anchoring (REFERENCE: AVID dataset — already ingested)
- 19/19 AVID speakers (4.28 GB, 5 M / 14 F) already provide EGG-derived closure quotient, collision, jitter — continue as hard supervised targets (L_aux), extending the M5.5.11 spk9 coverage remediation.

#### 4.2.4 Evidence Provenance & the KAN Evidence Ladder (R2-01 / R2-04)
Every data item and every gate is tagged with an **evidence class**: `REAL` (measured human physiology/audio), `PROXY` (physics-informed inversion or simulator output, validated solver-consistently but not physiologically anchored), `SYNTHETIC` (paper/synthetic ground truth with no physical source). Provenance must never be silently upgraded (a PROXY result may not be reported as REAL).

KAN-inverted geometry carries a **credibility level**, and each gate states which level it actually exercises:

| Level | Evidence source | Class | What it proves | Where |
|:--|:--|:--|:--|:--|
| **L0** | Synthetic reference mapping (paper) | SYNTHETIC | implementation correctness only | V4.2-A1 |
| **L1** | Independent FDTD post-render of inverted geometry | PROXY | solver-consistent reconstruction | V4.0-C5 / V4.2-A4 |
| **L2** | Acoustic consistency (held-out real vowels / formant trajectories) | REAL (audio) | geometry explains real acoustics | V4.2-A3 / C2 |
| **L3** | EGG physiological consistency (closure, collision, jitter) | REAL (physiology) | geometry agrees with measured laryngeal behaviour | V4.2-B2 / V4.2-02 |
| **L4** | Speaker-specific geometry measurements (ultrasound/MRI, if acquired) | REAL (anatomy) | geometry grounded for that speaker | future |
| **L5** | Real anatomical observation / invasive ground truth | REAL (anatomy) | physiological truth | future |

`KAN geometry fidelity` is therefore reported as **two separate values** and never merged:
- **G1 — solver-consistent geometry fidelity:** MAE-CSA on PROXY/FDTD-validated geometry (what V4.2-03 currently measures).
- **G2 — physiologically anchored geometry fidelity:** MAE-CSA on `REAL` geometry (L3/L4/L5). **Reportable only when real geometry exists**; until then G2 = "not measurable" (explicitly NOT "0" and NOT silently assumed equal to G1).
`G1 ≠ G2` by definition.

**Data path (R2-01 / review §XIX):** the KAN data branch is explicitly branched so that no synthetic-to-synthetic self-consistency loop is presented as physiological validation:
```
REAL physiology ──► KAN train (supervised)  ──► validation on held-out REAL (L3)
      │                                              │
      └──► real tract geometry (L4/L5) ──► G2 ────────┘
PROXY (FDTD-validated) ──► KAN train augmentation ──► G1 (solver-consistent)
```
Gates must label their evidence as one of `{training evidence, validation evidence, physiological evidence}`; a PROXY-only pipeline may satisfy G1 but can never satisfy G2.

**Reference:** KAN-inversion framework (Sci. Reports 2026, implementation to be re-implemented from paper — not yet public), AVID EGG extraction pipeline (internal, verified).
**Self-developed:** Zbio subspace projection under causal mask; inverter validation protocol; L_bio/L_causal extensions for geometry targets.

### 4.3 L3 — Physics Renderer (DSS): DUAL-TRACK VOCAL TRACT

#### 4.3.1 Track-A — Differentiable Kelly–Lochbaum Waveguide (REFERENCE: VocalTrax + biphonic-singing extension)
- Replace the F1–F3 formant resonator with a **differentiable Kelly–Lochbaum waveguide** (44 oral + 28 nasal + 15 sublingual sections), cubic B-spline tract parameterization, spatially-varying learnable damping.
- Source remains the **verified v6 LF glottal model** (do not perturb the glottal authority chart — larynx→Ra/Rk, tension→F2 position logic is re-mapped to B-spline control points under A6).
- **Sygyt-style extension (2026) gives a proven recipe** for: sublingual second source, learnable spatially-structured damping, overtone-salience loss — adopt only the parts that generalize to normal singing (damping + B-spline smoothness), skip the biphonic overtone artifacts.

**Self-developed:** Z_resonance → tract-parameter causal mapping; A6 single-pathway ownership over B-spline control points; keep physical stability gates (tanh clipping, NaN prevention); anti-inverse-crime validation.

#### 4.3.2 Track-B — Webster-PINN Offline Validation (REFERENCE: QMUL ICASSP 2026)
- Train a time-domain Webster PINN (geometry MLP A(x) + Robin radiation ζ) on sustained vowels to **invert** vocal-tract area from audio, given f0(t).
- **Validation-only**: export recovered (Â, ζ) to an *independent* explicit FDTD–Webster solver and compute envelope LSD — this is the **A16-A validation layer** (solver independence) for both Track-A parameters and L2 geometry proxies. Solver agreement bounds *self-consistency*, not truth: the geometry remains a proxy under **A16-B** until anchored to real physiology (EGG closure/quotient, real tract anatomy when available, speaker anatomical constraints).
- DDSP "stabilizer path" used during PINN training is acceptable (matches the source paper) but is removed at inference.

**Reference:** VocalTrax (JAX, open-source), sygyt differentiable-articulatory code (2026, open-source), Webster-PINN-SVS (QMUL, code upcoming).
**Self-developed:** dual-track switching, geometry↔Zbio alignment, integration with DSS verification harness.

#### 4.3.3 Compute Strategy / Runtime Modes
- Train the waveguide at low bandwidth (16 kHz) and moderate segments on a target GPU; the system ships with **two runtime modes**:
  - **Mode A (Scientific, high-fidelity):** full differentiable Kelly–Lochbaum waveguide tract as the forward renderer — used for training, verification, inversion workloads, and any HIL/科学 workloads where maximal physical fidelity matters.
  - **Mode B (Production, lightweight):** the distilled FIR/resonator approximation of the same tract (RTF ≤ 1.0) — used for real-time inference.
- **Distillation equivalence gate (V4.0-09):** Mode B is only a *guided re-programming* of Mode A, never a parallel system. Before Mode B ships, the student must be shown equivalent to the teacher on: waveform pair, **formant-trajectory** envelope, spectral envelope, **group delay**, transient response, damping/Zbio-intervention response (Zbio intervention +10 % → same direction of change), monotonicity (Spearman ≥ 0.95), and Jacobian of control input → output — otherwise distillation has silently re-introduced a causal leak the waveguide never had. LSD ≤ 3 dB against the teacher is necessary but explicitly not sufficient.

### 4.4 L4 — Neural Residual Renderer (M6): CONDITIONAL FLOW-MATCHING RESIDUAL

#### 4.4.1 Keep
- Causal Conv1D waveform encoder; FiLM modulation on (Zbio ⊕ 6D); four-band residual decomposition (R_timing / R_periodicity / R_resonance / R_noise); A12 residual positivity with **bounded strength** (α = α_max·sigmoid(a), α_max = 0.3).

#### 4.4.2 Upgrade — Flow-Matching Residual Sampler (REFERENCE: DiffSinger-RF, flow+DDSP CEUR 2026, DDSP-SVC)
- Replace the deterministic Δy head with a **conditional flow-matching sampler** that models p(Δy | y_dsp, Zbio, 6D, style). Euler integration with 8 steps yields real-time factor RTF < 0.02 (Stretch target, per CEUR 2026, 1-step RTF < 0.02, 8-step MOS ≈ 3.76).
- Preserve the offline band-limited residual targets (existing M6.0-02 approach) as the flow target decomposition.
- **Self-developed integration:** condition the flow on Zbio subspaces *per band* (e.g., Z_expression → R_periodicity microstructure; Z_airflow → R_noise); add physics-consistency loss (residual spectrum energy mostly in physiologically plausible bands) to enforce A12/A13.
- **Determinism / stochasticity contract (A17, enforced at the sampler API):** the sampler exposes a `seed` argument. Same control stream + same Zbio + same seed ⇒ bit-identical audio (unit-tested with assert-equal tensors); different seeds vary microtexture only — `Var(f0 | seed) ≈ 0`, `Var(timing | seed) ≈ 0`, `E[observed | seed] = target`. A deterministic-mode flag (seed = fixed default) is provided for verification and regression runs; sampling is *never* allowed to redirect causal observables (that would be a causal leak into L1/L2).

#### 4.4.3 Discriminator & Adversarial (kept from M6.0)
- WGAN-GP discriminator with spectral norm and Zbio-conditioned bottleneck (existing `m6_discriminator.py`) — retained to prevent mode collapse and enforce realism of residual noise.

**Reference:** DiffSinger-RF (openvpi), CEUR flow-matching SVS (paper + likely code), DDSP-SVC enhancer chain, pc-ddsp (open-source).
**Self-developed:** Zbio-per-band flow conditioning; A12 hard constraint; band-targeted flow matching; integration with HIL guardrails.

### 4.5 Perceptual Alignment (NEW CROSS-CUTTING)

**Reference:** CLAP / HuBERT as frozen perceptual encoders for residual and final-output similarity losses.
**Self-developed:** a **singing-domain quality scorer** (SingMOS fine-tuned on the internal A/B preference data from DATA-05/HIL-02) — because MOSNet is systematically biased against physical-synthesizer timbres (verified in Phase 2.0 Core 2), a domain-adapted scorer is required, not a port.

**Scoring hierarchy (anti-circularity):** the singing-domain scorer is a **secondary** metric only. Primary acceptance uses **blind human A/B preference + human MOS** on a held-out set that the scorer never trains on. No scorer trained on the system's own outputs may gate a quality milestone by itself (an auto-grading loop can silently reward the system's own artifacts — the same bias MOSNet had, relocated).

**Bootstrap A/B dataset (R2-03; breaks the C1↔C2 circularity):** V4.1-C1 previously implied "scorer is fine-tuned on A/B data" while V4.1-C2 is what *generates* the A/B campaign (and DATA-05 comes after C2) — a bootstrap loop. The pipeline is therefore split and ordered so the first scorer never depends on data it is responsible for producing:
```
Seed human A/B set (small, hand-curated from existing v3/A-stage renders)
        ↓  (scorer training only — never used as the final quality gate)
V4.1-C1 scorer v1
        ↓
V4.1-C2 large BLINDED human A/B campaign (incl. seed-set items held out)
        ↓
Expanded A/B dataset (DATA-05)
        ↓
V4.1-C1b scorer v2 / V4.2-D2 expression reward model
```
The seed set is frozen before scorer v1; the final V4.1-01 / V4.2-05 gates are computed on the *blinded campaign* items, not on the seed set.

---

## 5. Referenceable Assets vs. Self-Developed Components

| Upgrade Area | Reference Asset (borrow/port) | Self-Developed (differentiation) |
|:--|:--|:--|
| Vocal-tract physics | VocalTrax (JAX Kelly–Lochbaum waveguide); biphonic-singing extension (B-spline tract, damping, sublingual source); Pink Trombone baseline | Zbio_Z_resonance → waveguide causal mapping; A6 ownership over B-spline controls; stability gates; dual-track switching |
| Physics-informed validation | Webster-PINN-SVS (QMUL): inversion + independent FDTD post-render; DDSP stabilizer training path | Integration into the DSS verification harness as the A16-A gate; geometry↔Zbio alignment; A16-B proxy anchoring rules |
| Bio-state inversion | KAN operator (Sci. Reports 2026) for audio→tract-geometry + respiration inversion | Projection of inverted geometry into Zbio subspaces under A_bio causal mask; inverter validation protocol |
| Residual generation | DiffSinger-RectifiedFlow (flow-matching backbone); CEUR flow+DDSP (8-step RTF<0.02); DDSP-SVC enhancer chain; pc-ddsp | Zbio per-band flow conditioning; A12 bounded hard constraint (α = α_max·sigmoid(a) ≤ 0.3); band-targeted flow targets; physics-consistency loss |
| Perceptual alignment | CLAP / HuBERT frozen encoders; parselmouth feature pipeline (internal, verified) | Singing-domain quality scorer (fine-tuned on internal HIL-02 A/B data) |
| Joint training | Internal M5.2+M6.2 design (~102 GPU-h) as the starting protocol | Flow-matched M6 JFT schedule; Zbio semantic-drift rollback; progressive Zbio regularization |
| Data | OpenSinger 42,352 pairs (internal), Opencpop 3,240 (internal), AVID 19 speakers EGG (internal) | Vocal-tract geometry proxy annotations from KAN inversion + FDTD-validated PINN |
| Latent/control (L1) | M3.2 verified core (internal) | — (frozen) |

---

## 6. Roadmap and Milestones

### 6.1 V4 Phase Plan

| Phase | Content | Estimated Effort | Reference/Self Ratio |
|:--|:--|:--|:--|
| **V4.0 — Tract Physics** | Waveguide replaces formant resonator; LF source kept; monotonicity + identity re-verification; Webster-PINN validation track built | ~4–6 weeks + ~60 GPU-h | Ref 70% / Self 30% |
| **V4.1 — Flow-Match Residual** | M6 upgraded to conditional flow matching; band decomposition kept; perceptual alignment losses added; discriminator kept | ~6–8 weeks + ~150 GPU-h | Ref 60% / Self 40% |
| **V4.2 — Bio Inversion & Joint FT** | KAN bio-inversion integrated; EGG + physics-informed proxy anchoring + partial physiological anchoring; full joint fine-tuning; HIL closed loop re-validated | ~8–10 weeks + ~250 GPU-h | Ref 40% / Self 60% |

### 6.2 Acceptance Gates (验收门) — V4.0: Tract Physics

| Gate | Metric | Target | Method |
|:--|:--|:--|:--|
| V4.0-01 | 6D control identity | corr ≥ 0.99 per dim (baseline preserved) | Partial correlation, sweep protocol |
| V4.0-02 | Forbidden-defect leakage | < 5 cents (larynx/airflow → f0) | Jacobian leakage penalty, M3.2 protocol |
| V4.0-03 | Monotonicity after renderer change | Spearman ≥ 0.95, ≤5% local non-monotonic points | Tension/larynx/f0 sweeps, pre-decoupled |
| V4.0-04 | Envelope fidelity vs v6 baseline | ΔLSD(waveguide vs v6 formant baseline) ≤ +0.1 dB (median); 95th percentile ≤ +0.3 dB; no rolloff region worse than +1 dB | 1/3-octave envelope LSD on standard corpus — *standard LSD is non-negative, so a "≤ 0 dB" bound would be vacuous; the meaningful bound is the *change* in LSD relative to the v6 baseline* |
| V4.0-05 | Physical stability | No NaN / clipping over 60 s of continuous rendering | Long-sequence stability test (M3 TC-04) |
| V4.0-06 | Runtime | RTF ≤ 1.0 (distilled forward tract) | Inference benchmark on target GPU/CPU |
| V4.0-07 | G1: Solver-consistent geometry fidelity (A16-A) | Post-render LSD within ±3 dB of reference envelope when PINN-inverted (Â, ζ) are exported to independent FDTD solver | Webster-PINN inversion → independent FDTD post-render |
| V4.0-08 | A10 guardrail | No mechanical-buzz attractor; spectral centroid + quality alarm clear | HIL-03 monitoring on rendered set |
| V4.0-09 | Distillation equivalence (Mode B ≡ Mode A) | Student (Mode B) matches teacher (Mode A) on formant trajectory, spectral envelope, group delay, transient, damping/Zbio-intervention direction, monotonicity Spearman ≥ 0.95, Jacobian; LSD ≤ 3 dB (necessary, not sufficient) | Waveguide→distilled surrogate equivalence battery (§4.3.3) |

### 6.3 Acceptance Gates — V4.1: Flow-Matching Residual

| Gate | Metric | Target | Method |
|:--|:--|:--|:--|
| V4.1-01 | Perceptual gain vs V3 (DSS + deterministic M6) | ΔMOS ≥ +0.5 **AND 95% CI lower bound > 0** (singing-domain scorer) | A/B listening, DATA-05 annotation tool |
| V4.1-02 | Residual positivity (A12) + bounded strength | Residual band energy concentrated in biologically plausible bands; α = α_max·sigmoid(a) ∈ [0, α_max=0.3] for every sample (architecturally bounded, not just monitored); mean ‖α·Δy‖/‖y_dsp‖ < 0.3 | Residual spectrum analysis; α tensor monitoring (min/max/mean over batch) |
| V4.1-03 | Control stability preserved | Pitch/timing/causality unchanged after residual injection; 6D swept → expected observables | Re-run V4.0-01..03 after M6 upgrade |
| V4.1-04 | Perceptual embedding alignment | CLAP/HuBERT embedding distance to real targets below threshold (defined on validation split) | Embedding cosine distance |
| V4.1-05 | Real-time inference | RTF < 0.05 (Phase acceptance) at 8 flow steps (System hard limit ≤ 1.0) | Latency benchmark |
| V4.1-06 | Band decomposition | In-band energy fraction ≥ 0.8 per residual band | STFT energy audit (M6.0-02 extension) |
| V4.1-07 | Discriminator health | No mode collapse; real-vs-gen accuracy stays discriminative | M6.0-08 anti-shortcut battery |
| V4.1-08 | Robustness to Zbio ablation | Quality degrades when Zbio conditioning removed (proves conditioning does real work) | Ablation test (v3 §8.7) |
| V4.1-09 | Stochastic causality contract (A17) | Same seed ⇒ bit-identical output (assert-equal on frozen test set); Var(f0 \| seed) < 5 cents, Var(timing \| seed) < 1 ms, Var(spectral centroid \| seed) < 50 Hz across ≥ 20 seeds; only microtexture varies | 20-seed determinism battery + causal-observable variance (added to Causal Contract Verifier) |

### 6.4 Acceptance Gates — V4.2: Bio Inversion & Joint Fine-Tuning

| Gate | Metric | Target | Method |
|:--|:--|:--|:--|
| V4.2-01 | Zbio intervention validity | Z_glottal +10% → closure ↑, no pitch collapse; drift vs M5.5 baseline < 0.2 | IT-01..06 battery (M5.2-08) |
| V4.2-02 | EGG bio-supervision quality | Held-out closure MAE < 5% (recover spk9 gap) | AVID EGG regression |
| V4.2-03 | G1: Solver-consistent geometry fidelity (A16-A) & G2: Physiologically anchored geometry fidelity (A16-B) | MAE-CSA ≤ 0.23 (G1) on samples that pass A16-B physiological sanity check (G2); failed samples flagged | KAN inversion vs independent FDTD post-render (PROXY validation evidence); A16-B proxy-anchor screening (REAL physiological evidence) |
| V4.2-04 | Zbio semantic drift after joint FT | |ΔR²| ≤ 0.2 on all interventions; rollback enabled | Drift detection + rollback protocol |
| V4.2-05 | Full-chain naturalness | Singing-domain MOS > 3.5 (target), ≥ +0.5 vs V4.1 **AND 95% CI lower bound > 0** | DATA-05 listening protocol |
| V4.2-06 | Expressiveness (directionality-safe) | **Style separability** (style-classifier accuracy > 85% AND between-style distance > threshold) + **within-style realism** (FID(styles) reported as a distribution-distance metric, NOT "higher is better"; must not degrade below the v3/v4.1 within-style FID) + **transition smoothness** < threshold. FID is one of three terms, never a lone directional target | Style-switching protocol (M5.2-06) |
| V4.2-07 | Long-sequence stability | 5-min render: pitch drift < 10 cents, energy < 3 dB, spectral centroid < 100 Hz | Long-sequence stress test |
| V4.2-08 | Real-time edge inference (optional) | INT8: < 5% quality drop; < 10 ms/frame CPU | Quantization benchmark |
| V4.2-09 | HIL closed-loop | NL feedback → Zbio adjustment → expected perceptual change, ≥ 85% agreement | HIL-01 mapper evaluation with users |

### 6.5 Metric Tiering (how acceptance gates are read)

| Tier | Kind | Example gates | Role |
|:--|:--|:--|:--|
| **Tier-1** | Hard safety + causal integrity | V4.0-01 identity, V4.0-02 leakage, V4.0-03 monotonicity, V4.0-05 stability, V4.0-06 RTF, V4.0-09 A/B equivalence, V4.1-03 control stability, V4.1-09 stochastic contract | Blocking, binary pass/fail, run on every milestone |
| **Tier-2** | Scientific validity | V4.0-04 envelope ΔLSD, V4.0-07 A16-A post-render, V4.1-04 perceptual embedding, V4.2-02 EGG MAE, V4.2-03 geometry MAE-CSA | Supervises/anchors the physics; completeness of *mechanism* |
| **Tier-3** | Perceptual quality | V4.1-01 ΔMOS/A-B, V4.2-05 full-chain MOS, V4.2-06 expressiveness | Human/SCORER-judged; scorer stays secondary (see §4.5) |

A gate may move between tiers only by documented decision; Tier-1 failures cannot be waived by Tier-3 wins (a nicer-sounding leak is still a leak).

### RTF Target Hierarchy

To unify the various RTF targets, the following hierarchy is established:

| Level             |    RTF |
| ----------------- | -----: |
| Stretch target    | < 0.02 |
| Phase acceptance  | < 0.05 |
| System hard limit |  ≤ 1.0 |

### 6.6 V4 Architecture Freeze Contract (R2-05)

`v4.0 FINAL` may be declared only when **all** of the following hold (this supersedes the coarse V4.2-D5 rule "100% of applicable gates PASS → v4.0 tag"):

- **Tier-1 = 100% PASS** — every blocking causal/safety gate (§6.5), binary, no waiver.
- **Tier-2 = 100% PASS** — every scientific-validity gate.
- **Tier-3 = human PASS** — blind human A/B/MOS with statistical significance (R2-02: effect size + 95% CI, not sample means).
- **A16-B evidence level documented** — the geometry credibility level (L0–L5, §4.2.4) is recorded per gate; `G1 ≠ G2` is preserved and G2 is reported only where REAL geometry exists ("not measurable" otherwise).
- **A17 PASS** — V4.1-09 stochastic causality contract.
- **Mode A/B equivalence PASS** — V4.0-09 distillation equivalence.
- **Rollback tested** — each layer's fallback exercised: L1 → v3 controller; L2 → proxy barred from hard supervision; L3 → v3 renderer; L4 → α → 0 (`y_final → y_dsp`).
- **Artifact checksums archived** — checkpoints + configs + evaluation sets, reproducible from a clean environment.
- No outstanding Tier-1/2 waiver; any Tier-3 miss is reported as a known limitation, never hidden.

---

## 7. Training Strategy

### 7.1 Sequencing (causal integrity first)

1. **V4.0**: Re-render parallel corpus with waveguide tract; verify identity/monotonicity before any neural change.
2. **V4.1**: Train flow-matching M6 against waveguide DSS output (frozen); keep discriminator + band targets.
3. **V4.2**: Integrate KAN inverter as auxiliary supervision; run joint FT per the internal M5.2+M6.2 protocol extended with flow-M6; enforce Zbio drift rollback.

### 7.2 Loss Families

| Phase | Dominant Losses | Guard |
|:--|:--|:--|
| V4.0 | L_id + L_physical + L_spectral + L_causal (M3.2) | Monotonicity; A6 |
| V4.1 | L_flow(targets) + L_band + L_perceptual(CLAP) + L_adv(WGAN-GP) + L_physical(DSP floor) | A12 α; A13 warmup; L_physical early dominance |
| V4.2 | L_bio(EGG) + L_geom(KAN proxy) + L_acoustic + L_zbio(KL) + L_expression(reward) | L_zbio progressive 0→0.1; rollback on drift |

### 7.3 Compute Budget Estimate

| Phase | GPU-hours | Note |
|:--|--:|:--|
| V4.0 tract physics | ~60 | waveguide low-bw training + distillation |
| V4.1 flow-M6 | ~150 | 8-step flow + GAN, ~41.6k usable pairs |
| V4.2 joint FT + inversion | ~250 | incl. KAN inversion training + re-renders |
| **Total** | **~460** | (estimate, 8×A100-class) |

**Engineering contingency (R2, review §XXI):** the ~460 GPU-h figure is *planned compute* only. The historically dominant overrun sources are integration/debugging, dataset repair, metric calibration, human evaluation, rollback, and failed experiments — so the planning envelope carries a **+30–50% contingency → ~600–700 GPU-h**. GPU budget is not the main project risk; engineering hours are.

---

## 8. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|:--|:--|:--|:--|
| Waveguide computation cost blows runtime | Medium | High | Low-bw training + FIR distillation; RTF gate V4.0-06 |
| KAN inversion yields artifacts used as supervision | Medium | High | A16-A gate (independent FDTD validation) + A16-B proxy-only consumption; only validated geometry enters supervision |
| Flow-Matching residual weakens control causality | Medium | High | A12 hard constraint; re-run V4.0-01..03 after every M6 change |
| Perceptual scorer bias (MOSNet-style) recurs | Medium | Medium | Domain-adapted scorer from internal A/B data, not MOSNet |
| Zbio semantic drift during joint FT | Medium | High | Progressive Zbio regularization + rollback (V4.2-04) |
| Style/speaker entanglement in inverted geometry | Medium | Medium | GRL adversary + speaker-ID-free conditioning (M5.5.11 pattern) |
| Tract-geometry data scarcity | High | Medium | KAN proxy supervision + physics-informed priors (A15) |
| Compute budget overrun | Medium | Medium | Phased gates; stop criteria per phase |
| Distillation silently re-introduces a causal leak (Mode B ≠ Mode A) | Medium | High | V4.0-09 equivalence battery incl. Jacobian/Zbio-intervention direction, not just LSD (V4.0-D1) |
| Stochastic sampler makes verification non-reproducible | Medium | Medium | A17 deterministic mode (fixed default seed) for regression runs; V4.1-09 seed battery |

---

## 9. Data Plan

### Data Provenance & Evidence Types

All data used in V4.2 and beyond should be classified by its provenance:
- **REAL**: Directly measured physiological or acoustic data (e.g., EGG, MRI, actual vocal recordings).
- **PROXY**: Data derived from real data or physics-informed models, but not directly measured (e.g., KAN-inverted geometry validated by FDTD).
- **SYNTHETIC**: Data generated entirely by models without direct real-world grounding (e.g., purely simulated vocal tracts).

And for each gate, the type of evidence (training, validation, physiological) should be clearly documented.

| Data | Role | Status |
|:--|:--|:--|
| OpenSinger 42,352 pairs | Parallel corpus for M6 flow targets | ✅ ingested (98.32%) |
| Opencpop 3,240 | Mandarin singing + score | ✅ existing |
| AVID 19 speakers (EGG) | REAL: Bio supervision (physiological evidence) for L_aux | ✅ ingested, 6.99 h |
| KAN-inverted tract geometry | PROXY: Proxy supervision (training evidence, validation evidence) for Z_resonance/Z_airflow | 🔶 to build (V4.2) |
| DATA-05 human annotation | MOS / A/B / style tags for scorer + HIL-02 | 🟢 protocol + tool ready |
| S2 alignment blacklist | Excluded 3,982 pairs (8.7%) | ✅ closed |

**New data task (V4.2):** produce tract-geometry proxy labels over a validation subset ≥ 500 utterances, FDTD-validated (A16-A) **and** A16-B physiological sanity-screened, for Z_resonance supervision and evaluation.

---

## 10. Reference Documents

| Document | Role |
|:--|:--|
| docs/architecture/DSS_Architecture_v3.0.md (root) | v3.0 final architecture (source of truth for stack/axioms) |
| docs/architecture/DSS_Technical_Roadmap_v2.0.md (root) | v2.0 roadmap: axioms A11–A14, monotonicity protocol |
| DSS_M5.2_M6.2_Joint_FineTuning_Design.md | joint FT protocol to extend |
| docs/design/DSS_M5.5_Interface_Protocol_v1.0.md | Head B → LF parameter mapping (extends to waveguide controls) |
| m6_resnet.py / m6_discriminator.py | existing residual/discriminator baselines |
| verify_m60_anti_shortcut.py | anti-shortcut battery reused for flow-M6 |
| hil_01_feedback_mapper.py / hil_03_guardrail.py | HIL channels to re-validate |

---

## 11. Version History

| Version | Date | Author | Changes |
|:--|:--|:--|:--|
| 0.1 | 2026-09-11 | Architecture | Initial v4.0 planning doc: layer upgrades, reference/self matrix, acceptance gates V4.0–V4.2, risk register |
| 0.2 | 2026-09-11 | Architecture | v4.0-R1 hardening after third-party architecture review: A16 → A16-A/A16-B (solver independence vs physiological grounding); new A17 Controlled Stochasticity axiom; A12 α redefined as α_max·sigmoid(a) ∈ [0, 0.3] (resolves softplus-vs-[0,1] inconsistency); V4.0-04 ΔLSD gate (replaces vacuous "LSD ≤ 0"); new V4.0-09 distillation equivalence gate + Runtime Modes A/B; new V4.1-09 stochastic causality gate; metric tiering §6.5; SingMOS as secondary metric only; reference assets → candidate transplants (§1.3) |
| 0.3 | 2026-09-11 | Architecture | v4.0-R2 acceptance/evidence hardening (second review): evidence classes REAL/PROXY/SYNTHETIC (§4.2.4, §9); KAN evidence ladder L0–L5 + explicit G1 ≠ G2 geometry reporting; bootstrap A/B dataset ordering to break the C1↔C2 circularity (§4.5); human statistical gate (effect size + 95% CI) on V4.1-01/V4.2-05; FID directionality fix (V4.2-06); A17 formalized (§2); RTF target/hard-limit hierarchy; compute-planning contingency (~600–700 GPU-h envelope); V4 Architecture Freeze Contract §6.6 (supersedes the coarse V4.2-D5 tag rule) |
| 0.4 | 2026-10-02 | Architecture | **PCA consistency addendum (non-breaking).** Route-B / Phoneme Component layer (PCA-0/1/2 CLOSED) is **consistent with** v4.0 L1–L4: Component = identity authority (geo-lib + validated formants + D6/D7 19→44 physics); **L3 waveguide + L4 residual/NSF = Renderer realization** (A12 α≤0.3 engineering budget unchanged; identity budget = IG-3). D3 three-layer boundary (representation ≠ renderer invariance ≠ observable identifiability) is now first-class in `phoneme_component.py`. Evidence ladder A16-B aligns with Component identity source (CoreArtic conditional-mean demoted to estimator). Acceptance Principle (training proxy ≠ physical observable ≠ perceptual) matches A16-A independent-solver spirit. **No change** to Zbio hash freeze, G1≠G2, or V4.0–4.2 gate IDs. Mainline freeze: D3-R2 HOLD ∥ PCA-0/1/2 CLOSED. |

---


---

# 12. Hierarchical Singing Realization alignment (v4.0-R3 — 2026-10-03)

Aligns v4.0 layer upgrades with the adopted product architecture  
(`docs/reports/DSS_Hierarchical_Singing_Realization_Architecture_2026-10-03.md`).

## 12.1 What v4.0 already provides

| v4.0 asset | Role in hierarchical architecture |
|:--|:--|
| L3 waveguide / Webster / FDTD | Physics-grounded Component realization |
| KAN inverse + A16-A/B | Identity/physical truth (proxy ladder) |
| A12 residual | Realization quality (not identity) |
| A17 seed contract | Deterministic continuous render |
| Flow-M6 / NSF | Learning skin / texture |
| G1≠G2 geometry | Component vs measured formants |

## 12.2 New contracts adopted into v4.0 scope

1. **`render(ComponentState)`** — F0/register/context enter **state**, not new Components.  
2. **Continuous 44.1/48 kHz** as production render requirement (no frame concat).  
3. **Syllable / word / sentence composition layers** above phoneme components.  
4. **Musical score** binds to Trajectory (note ↔ phoneme allocation).  
5. **Regime adapters** for F0 bands inside 80–700 Hz (not per-phoneme nets).  
6. **Hierarchical gates** G-Phoneme … G-Singing (replaces single-MOS production).

## 12.3 Training order (replaces “one big model”)

```
P0 Component inventory
P1 Isolated phoneme realization (regime-certified)
P2 Syllable (onset–nucleus–coda transitions)
P3 Word (no wav concat)
P4 Sentence prosody
P5 Singing notes (MIDI + phoneme allocation)
P6 Continuous singing
```

## 12.4 F0 coverage (unchanged)

Production **80–700 Hz**; phase-1 grid 100/120/160/200/250/300/385/500/600/700;  
120 in scope; 385 = one certified regime only.

## 12.5 Locks retained

A12 α≤0.3 · frozen Zbio · D6/D7 · PCF-6 personalization order · D3-R2 HOLD until renderer-independent identity certification plan.

## 12.6 Three tracks

**A** Realization Quality (F0 grid) · **B** Linguistic Composition · **C** Musical Trajectory — meet at G-Singing.

*This document is a planning artifact. It does not supersede docs/architecture/DSS_Architecture_v3.0.md, which remains the single source of truth for the causal stack until the v4.0 design is formally adopted.*