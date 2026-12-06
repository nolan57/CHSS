# Differentiable Acoustics — External Evidence Registry

**Date:** 2026-10-10
**Status:** STEP-2 COMPLETE + OWNER-REVIEWED (2026-10-10) — **a completed assessment, not proof that differentiable-acoustics capability has been fixed or validated**; R1 armor closed, R2 candidates registered and **E2-gated** (no L3 change without a new DR; assessment ≠ production authorization)
**Parent:** `docs/external_evidence/DSS_External_Evidence_Strategy_2026-10-09.md` §6 (Step 2, problem domain 2 of the mapping table)
**Companion:** `docs/external_evidence/DSS_KAN_19_Inversion_External_Registry.md` (priority start, completed 2026-10-10)

---

## 1. Problem Definition

**What the strategy registered (§6.1):** DSS's differentiable acoustics (KL waveguide + Webster FDTD) produce measurable error in synthesized timbre and perceptual quality; the gap between model assumptions and real human vocal tracts is not automatically resolved by existing literature.

**What DSS actually has (verified in code, 2026-10-10):**

| Component | State | Evidence |
|:--|:--|:--|
| KL waveguide | Pure-torch `nn.Module`, autograd-capable; gradient-through-waveguide **proven** by A1 analytic-vs-finite-difference check, C2 70-DOF Adam calibration, A3b gradient closure (arm CLOSED), C1 joint-graph gates | `tract/waveguide.py:77,154-156`; `verify_v40_a1_waveguide.py:84-96`; `verify_v40_c2_tract_calibration.py:328-348`; `verify_v42_c1_joint_graph.py:71-78` |
| Production training | **Does NOT flow through L3**: M5 trains as a pure VAE (no tract import), M6 consumes offline pre-rendered `y_dsp` npz, corpus render under `no_grad` | `train_bio_latent.py:41-55`; `train_m6_flow.py:41,82`; `data03_v40_waveguide_corpus.py:180` |
| Lip radiation | **Flat gain only**: `r_lip = −0.95` fixed constant → radiated = 0.05·p+; no frequency-dependent radiation impedance, no end correction; DSS's own attribution records `radiation_is_flat_gain: true` | `tract/waveguide.py:37-38,58`; `rq_hf_attrib.py:175` |
| Wall damping | Fixed default `LOSS_ALPHA = 0.5 m⁻¹`, but `forward(damping=…)` accepts a per-segment tensor; omega control axis maps to damping; C2 calibrates diameter+damping | `tract/waveguide.py:40-42,131`; `tract/direct_control.py:43,102`; `verify_v40_c2_tract_calibration.py:3-4` |
| Webster FDTD | numpy-only, explicitly **not in the training graph** — independent cross-check solver (also C++ port) | `verify_v40_c4_fdtd_webster.py:1,41`; `cpp/fdtd_webster.cpp` |
| Differentiable Webster | Frequency-domain ABCD chain (torch complex128) with formant-envelope loss — used in the C3/Stage-2 inversion path | `tract/webster_pinn.py:98-134,189`; `train_stg2_core.py:114-137` |
| Learnable radiation (inversion only) | `zeta_p = nn.Parameter` Robin coefficient exists **in the C3 inversion path**, not in the runtime waveguide | `tract/webster_pinn.py:162-174` |
| Source chain | LF glottal source → lattice resample → waveguide → radiation → 16 kHz; aspiration injected at source; constriction-local event noise (P3-H1); learnable noise/harmonic bias Parameters in the differentiable glottal module | `tract/source_interface.py:33-181`; `tract/waveguide.py:89-97`; `differentiable/diff_glottal.py:34-36,83-122` |
| Freezing | L3 params frozen by C1-2 gates (`requires_grad=False`, `grad is None`); geometry 19→44 contract D6/D7 locked; "L3 waveguide, FDTD stays LOCAL per the V4.2 decision record" | `verify_v42_c1_joint_graph.py:147-159`; `verify_b_b04.py:3-15`; `train_stg2_core.py:3-4` |

**Product-level manifestation (context):** E1 (E2E-01, 2026-10-08) rated utterance-chain renders at the uniform floor 1.0 with Δ = 0 — the product bottleneck is **overall utterance-rendering naturalness**, owned by the E2E track (What/How split: Physics Core = WHAT, Neural Renderer = HOW; renderer frozen; E2 = synthetic perturbation registered next). Whether spectral-boundary details (radiation/damping) sit inside the perceptually relevant band of that bottleneck is exactly what E2's sensitivity curves are designed to answer.

**What is actually missing (ranked by evidence):**
1. Frequency-dependent lip radiation / end correction in the runtime chain (flat 0.05 gain today; cross-family convention mismatch KL `r_lip=−0.95` vs FDTD `R_LIP=0.1` already registered as a cross-family diagnostic).
2. Calibratable spatial damping profile beyond the C2 axis (fixed default; no free learnable loss parameters in the runtime waveguide).
3. End-to-end gradient use in production training (capability exists and is gated; the wiring does not — by decision, not by defect).
4. Engineering costs if (3) is ever wanted: per-sample python time loop (graph grows linearly in S), numpy enhancement layer, numpy FDTD.

**Evidence layers (owner review 2026-10-10) — each evidenced separately; passing layer 1 never substitutes for 2–4:**

| Layer | Statement | Status |
|:--|:--|:--|
| Differentiability (code) | the computation graph supports autograd | ✅ evidenced, **scope-limited** (A1/C2/A3b/C1) — does not mean production training uses it |
| Gradient validity | analytic ≈ finite difference within checked gates | ✅ (A1 G2 `cos ≥ 0.95`); not claimed elsewhere |
| Training integration | production objectives flow through the layer | ❌ absent **by decision** (M5 pure VAE, M6 offline `y_dsp`) — a real gap between differentiable physics and training objectives, not a defect |
| Perceptual benefit | improves final naturalness / Mandarin pronunciation accuracy | ❌ **undemonstrated for both candidates** — requires independent speech and perceptual acceptance; never inferable from physics-model metrics |

*The boundary-physics gap (flat-gain radiation) and the optimization-method layer are distinct findings and stay separated: an interface existing (`forward(damping=…)`) does not prove the parameter is wired to training or validated; a kernel existing (`zeta_p`) does not mean the runtime waveguide has the capability.*

---

## 2. External Precedents — Item-by-Item Verification

### 2.1 Hayes et al. 2024 — "A review of differentiable digital signal processing for music and speech synthesis"

**Source:** Frontiers in Signal Processing 3:1284100 (2024), doi 10.3389/frsip.2023.1284100, open access CC BY; preprint arXiv:2308.15422; companion web book `intro2ddsp.github.io`.
**Authors:** Ben Hayes, Jordie Shier, György Fazekas, Andrew McPherson, Charalampos Saitis (QMUL / Imperial).
**Verified:** 2026-10-10 — exact title/venue/authors confirmed against publisher PDF + arXiv.

**Method/content:** Systematic survey of differentiable DSP (loss gradients backpropagated through DSP processors); catalogue of differentiably-implemented DSP operations; discussion of optimisation pathologies, robustness, and design trade-offs; supported by a practical web book.

**Applicability to DSS:** The survey's "optimisation pathologies" and design-trade-off guidance directly addresses DSS's open engineering questions for this domain (python-loop graph cost, when to differentiate through the tract at all, surrogate-vs-exact gradient choices). Its operation catalogue is the reference inventory for the pending torch migration of the numpy enhancement layer.

**Classification: R1 — Direct reuse.** No transfer risk (a survey + web book, CC BY); adopt as the systematic inventory and reference armor. No validation experiment required.

---

### 2.2 Südholt et al. 2023 — "Vocal Tract Area Estimation by Gradient Descent" (for THIS domain)

**Source:** arXiv:2307.04702, DAFx 2023; code `github.com/dsuedholt/vocal-tract-grad` ✓ (verified 2026-10-10; see KAN registry §2.1).
**Domain-specific reading (different from the KAN registry's R3):** the transferable claim here is *"gradient descent through a differentiable waveguide model is a sound, effective method class."* DSS already **implements and gates** that claim: A1 finite-difference gradient verification, C2 Adam calibration through the waveguide, A3b gradient closure — three independent in-house proofs.

**Classification: R5 — Terminate route (already incorporated).** The method class is proven in-house; their implementation targets Pink Trombone controls (different parameterization) and offers no structural delta to transplant. Serve as external validation + citation armor. *Cross-reference:* the KAN registry's **R3** variant of this paper (gradient-refinement **on top of KAN predictions**) remains governed by that registry — consumed by E1, track closed 2026-10-10.

---

### 2.3 Cámara et al. 2026 — "Differentiable Articulatory Copy-Synthesis of Biphonic Singing"

**Source:** arXiv:2606.04943, DAFx 2026; code **not found** (searched 2026-10-10; see KAN registry §2.2).
**Verified against DSS code:** differentiable KL waveguide ✓ (both have one); tract parameterization **already B-spline in DSS** (D6 frozen contract: 19-node B-spline → GeometryAdapter → 44-seg).

**Transferable deltas, split three ways:**

| Delta | DSS state | Classification |
|:--|:--|:--|
| **Spatially varying learnable damping** | Runtime default fixed (`LOSS_ALPHA=0.5`); interface already accepts per-segment damping tensors; C2 calibrates damping along the omega axis | **R2 — Borrow and fix.** Mature demonstration (their model trains it end-to-end); DSS's `forward(damping=…)` seam already exists — the delta is "make it calibratable/free", not a new solver. Code unavailable ⇒ follow the paper's parameterization (minimal-difference), do not reinvent. |
| Cubic B-spline tract parameterization | DSS already B-spline; **representation FROZEN by D6/D7** | **R5 — assessment-only, not in the execution queue (owner, 2026-10-10).** Admission only via **Path A** (prove no-contract-change compliance: parameterization, geometric mapping, boundary conditions, output constraints — then existing approval process) or **Path B** (new DR first: conflicting clauses · rationale · scope · alternatives · rollback · acceptance thresholds). Contract-compatibility review completed: `docs/design/DSS_BSpline_Contract_Compatibility_Review_2026-10-10.md` — Path A not established (candidate parameterization unverified, code ✗; operator-identical = vacuous, any operator difference = Path B). Literature/G1–G4 pass ≠ engineering admission. |
| Sublingual second source (biphonic) | Outside DSS product scope (monodic singing) | **N/A — not applicable** |

**30–38% LSD reduction claim:** measured on copy-synthesis of sygyt overtone singing (20 segments, 2 datasets) — a different task and domain from DSS's prediction/render chain; the figure does not transfer as an expectation. Registered as motivation only.

---

### 2.4 Lu & Reiss 2026 — "Learning Vocal-Tract Area and Radiation with a Physics-Informed Webster Model"

**Source:** arXiv:2602.13834, ICASSP 2026; reproducibility code ✓ (`github.com/minhuilu/webster-pinn-svs`, project page `minhuilu.github.io/webster-pinn-svs`; verified 2026-10-10).

**Key content:** time-domain Webster PINN estimating area function **and an open-end Robin radiation coefficient ζ**; PDE + boundary consistency in training; **solver-independent validation** (parameters rendered by an independent FDTD-Webster solver reproduce spectral envelopes); stability under discretization/source/pitch variation.

**Applicability to DSS — the strongest R2 of this domain:**
- DSS's runtime lip boundary is a **flat 0.05 gain** (`r_lip=−0.95`), and its own attribution says `radiation_is_flat_gain: true` — i.e., the frequency-shaping radiation physics real vocal tracts have is structurally absent from the chain whose naturalness E1 floored.
- DSS **already owns** the concept's kernel: `tract/webster_pinn.py:162-174` implements a learnable Robin `zeta_p` — but only in the C3 inversion path, never transplanted to the runtime waveguide (whose `r_lip` is a plain constructor constant).
- Their independent-solver validation pattern matches DSS's existing dual-solver discipline (KL vs FDTD cross-checks; the `−0.95`/`0.1` cross-family convention mismatch is already registered in `evidence_bundle.py`).

**Classification: R2 — Borrow and fix.** Mature, code-available demonstration of the exact boundary term DSS lacks; transplant target = runtime radiation boundary, reusing DSS's own `zeta_p` machinery as the starting point. **Execution gated** (L3 physics family freeze ⇒ new decision record; see §4).

---

### 2.5 Additional candidates surfaced during Step-2 verification (not in §6.2)

| Candidate | Verification | Classification |
|:--|:--|:--|
| **Magenta DDSP library** (Engel et al. 2020, `github.com/magenta/ddsp`) — library of differentiable DSP building blocks; the library the Hayes survey documents | Repo exists, actively referenced by the survey | **R1** — component inventory/reference for the numpy→torch enhancement-layer migration; not a wholesale replacement for DSS's bespoke tract physics |
| **Liu et al. 2024** — "Fast, High-Quality and Parameter-Efficient Articulatory Synthesis using Differentiable DSP" (arXiv:2409.02451, SLT 2024; DDSP articulatory vocoder from EMA, WER 6.67% / MOS 3.74) | arXiv verified 2026-10-10 | **R3 — deferred / not now.** A neural vocoder = HOW-layer territory (Neural Renderer); the What/How ruling forbids implementation before the E-track licenses it, and E2 (not this registry) is the route controller. Recorded so it is not re-discovered later. |

---

## 3. Summary Classification

| Precedent | Classification | One-line rationale | Action |
|:--|:--|:--|:--|
| **Hayes et al. 2024** (survey) | **R1** | Systematic DDSP inventory + optimisation-pathology guidance; zero transfer risk | Adopt as reference armor + design guidance for (a) enhancement-layer torch migration, (b) any future end-to-end gradient decision |
| **Südholt et al. 2023** (this domain) | **R5** | Method class already implemented and gated in-house (A1/C2/A3b) | No action; citation armor; KAN-registry R3 branch separately closed by E1 |
| **Cámara 2026 — learnable damping** | **R2** | Demonstrated; DSS's `forward(damping=…)` seam exists | Registered transplant candidate; E2-gated (§4) |
| **Cámara 2026 — cubic B-spline** | **R5** | Would violate frozen D6/D7 geometry contract; strategy §6.5 proposal flagged | Do not execute without a new DR (§4) |
| **Cámara 2026 — sublingual source** | **N/A** | Biphonic singing, outside product scope | — |
| **Lu & Reiss 2026 — learnable radiation** | **R2** | Code available; exact boundary term DSS lacks; kernel already exists in DSS's inversion path | Registered transplant candidate; E2-gated (§4) |
| **Magenta DDSP library** | **R1** | Reusable differentiable components for the numpy layer | Reference when enhancement-layer migration is scheduled |
| **Liu et al. 2024** (bonus) | **R3 (not now)** | HOW-layer neural vocoder; E-track owns that route | Record only |

**Contrast with the KAN registry:** KAN found **no R1/R2** (only R3 + R5). This domain finds **two R2 candidates with one of them code-available**, plus two R1 items — consistent with the strategy's §3 mapping (R1→R2) for differentiable acoustics.

---

## 4. Decision

**Four decisions:**

1. **R1 armor closed now:** the Hayes 2024 review + intro2ddsp web book + Magenta DDSP library are adopted as the domain's reference inventory (assessment-only; no code change). Südholt's "gradient through waveguide" claim is recorded as externally validated and in-house gated — no re-derivation.

2. **Two R2 transplant candidates registered, both E2-gated:** learnable/calibrated **radiation boundary** (Lu & Reiss; code ✓; DSS `zeta_p` kernel exists) and **spatially varying damping** (Cámara; paper-followed reimplementation). Neither launches before **E2** shows that spectral-boundary perturbations of this class lie inside the product-relevant perceptual band — E1 floored every category (Δ = 0), so it cannot attribute the naturalness bottleneck to (or exonerate) radiation/damping; E2 is the registered instrument that can. This mirrors the KAN registry's gated structure, with E2 (not E1) as this domain's switch. **E2 is now frozen as a sensitivity & attribution experiment** (phases E2-0…E2-5; radiation and damping scanned **separately**, joint arm only after both singles pass): `docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md`.

3. **Any execution requires a new decision record:** both transplants modify the L3 physics family — under the hard lock (L3 + geometry 19→44 unchanged "unless a new decision record says so"), this registry is assessment-only. The DR (when and if opened) inherits: G1–G4 admission (§5), the What/How WHAT-layer ownership, and the D6/D7 geometry contract untouched (damping/radiation are boundary terms, not geometry — but the lock names the physics family, hence the DR).

4. **Strategy §6.5/§6.6 conflict RESOLVED by contract revision (owner review, 2026-10-10):** §6.5's copy-pasted B-spline validation is now explicitly **prohibited as execution** (theoretical comparison only; D6/D7 freeze; not a valid candidate experiment), and the actual minimal validation for this domain now points at the frozen E2 plan. §6.6 now separates the **three metric classes** — numerical-inversion metrics / physical-consistency metrics / perceptual-effect metrics — each with its own evaluation method and pass conditions; KAN thresholds are not importable, and the perceptual class is never inferred from physics-model metrics. **B-spline disposition (owner instruction, 2026-10-10):** not in the execution queue for the R2 pair (queue = radiation + damping only); admission framework = **Path A** (no-contract-change compliance, proven by code+tests, then existing approval process) or **Path B** (new DR first with conflicting clauses, rationale, scope, alternatives, rollback, acceptance thresholds). **Contract-compatibility review completed:** `docs/design/DSS_BSpline_Contract_Compatibility_Review_2026-10-10.md` — D6 freezes the *validated chain* (operator `bspline_matrix` cubic/clamped pinned bit-exact by the C++ G1 mirror; same operator runs 70→44 inside frozen L3), so Path A is **not established** (candidate parameterization unverified; operator-identical = vacuous, any difference = Path B). Six **proposed** admission gates (G1 contract-compatibility · G2 parameter-identifiability · G3 geometric-validity · G4 numerical-stability · G5 independent-benefit · G6 execution-authorization) recorded in the review §6 — **do not exist in DSS, not passed**; execution decision rules (proceed / assessment-only / prohibited) per owner. Current state: **assessment-only**.

**Execution constraints (retained, owner review 2026-10-10):**
1. Completion of this assessment does **not** constitute authorization for production implementation.
2. Any change involving L3 must first pass a new decision record, clearly specifying change scope, freeze-contract impact, rollback conditions, and acceptance thresholds.
3. Neither candidate has yet been shown to improve final naturalness or Mandarin pronunciation accuracy — that requires independent speech and perceptual acceptance and cannot be inferred from physics-model metrics.

**Re-entry / exit criteria:**

| Signal | Decision |
|:--|:--|
| E2 shows spectral-boundary-class perturbations move perception inside the product-relevant band | Open the L3 boundary-term DR (radiation first — code-available, kernel exists; then damping) |
| E2 shows perception is insensitive to this class | Close both R2 candidates; accept flat-gain radiation + fixed damping as product-sufficient; keep R1 armor |
| E2 inconclusive / floor-limited | Fix the E2 instrument; do not convert uncertainty into an L3 experiment (same rule as KAN §4.1 rule 4) |

**What this registry decides:** classification of every §6.2 precedent (+2 surfaced); R1 armor adopted; two R2 candidates registered and E2-gated; the §6.5 strategy conflict surfaced. **What it does NOT decide:** whether either transplant is worth its DR cost (E2 first); any L3/geometry/identity change; anything about the Neural Renderer / HOW layer.

---

## 5. Architectural Admission Check (G1–G4)

For the two R2 candidates (both would be local boundary-term changes inside the WHAT layer):

| Candidate | G1: Identity invariance | G2: Layered traceability | G3: Specification-comparison | G4: Gains ≠ violations | Pass? |
|:--|:--|:--|:--|:--|:--|
| **Learnable radiation boundary** | ✅ Boundary term after geometry; cannot redefine frozen identity targets (d_id untouched) | ✅ Any gain traces to the physics/boundary layer (What/How: WHAT layer) | ✅ Measurable via existing LSD / FDTD cross-check / E2 sensitivity curves | ✅ No phoneme/identity path; constrained reflection keeps passivity | **PASS** (pending E2) |
| **Spatially varying damping** | ✅ Loss term on the same segment geometry; identity carrier unchanged | ✅ Traces to physics layer; C2 already isolates damping effects | ✅ LSD + independent FDTD; damping axis already instrumented | ✅ Bounded absorptive term (passive by construction) | **PASS** (pending E2) |

Both are boundary/loss terms, not geometry or identity changes — the four admission gates are satisfied; the binding constraints are the **L3 freeze (new DR)** and the **E2 perceptual gate**, not G1–G4.

---

*Registry complete: 2026-10-10 (Step 2, problem domain 2 of the strategy mapping table) · owner review closed 2026-10-10*
*Mode: assessment-only — zero code, gate, bar, or contract changes; **completion ≠ proof of fixed capability ≠ implementation authorization***
*Re-entry switch for the R2 pair: **E2 boundary-terms sensitivity & attribution plan** — `docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md` (E2-0…E2-5, frozen 2026-10-10)*
*Code provenance: Hayes ✓ open-access · Südholt ✓ repo · Cámara ✗ not found · Lu & Reiss ✓ repo · DDSP lib ✓ repo · Liu 2024 ✓ arXiv*
*Next action: E2 execution pre-registration (pin tolerances) → run E2-0…E2-5 with separate arms → E2-5 DR decides PASS / FAIL / insufficient evidence → new L3 DR only on PASS. No zeta_p port, no damping rewrite, no backprop re-proof meanwhile.*
