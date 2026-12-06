# DSS Project Causality — Verification Report (Phase 0 + Phase 1 + Training P2-01…P2-03)

> **Date**: 2026-09-05 · Framework: `../../Project_Causality_Action_Guide_v1.0.md` §7 (Execution List) · Prototype basis: `../../The ultimate solution to M3.2.md` (CausalAdapter + third-party review refinements)
> **Scope**: M3.2 remediation root fix — Causal Graph Adapter (CGA). Phase 0 API hardening, Phase 1 implementation + unit verification, and the compute-adapted training run P2-01…P2-03.
> **Result**: ✅ **ALL §9 M3.2 PASS GATES MET** on the post-training sweep — forbidden →f0 leakage 232/93.1/47.9/25.2 → **0.3/0.2/0.4/0.1 cents**; tension→f0 (biologically allowed edge) 35.5 → **1.1 cents**; six-dim identity preserved (corr 0.998–0.999, gain 0.989–0.994). Formal protocol re-test (P2-04) and intervention tests (P2-05) remain pending for sign-off.

---

## 1. Execution Content

### 1.1 Phase 0 — API Hardening & Baseline (P0-01…P0-06) — all ✅

| ID | Action | Evidence | Status |
|:--|:--|:--|:--|
| P0-01 | `cross_talk_matrix` in API metadata | `dss_api_metadata.py` (additive schema **v1.1** over the frozen v1.0 stream — frozen files untouched per branch protection), sample emitted: `control_stream_sample_v1.1.json` (100 frames, meta keys verified) | ✅ |
| P0-02 | `param_independence_flag` | Value `DECOUPLED_ACOUSTICALLY_COUPLED_NUMERICALLY` + full enum in stream meta | ✅ |
| P0-03 | M3-001 Known Issue documented | `../KNOWN_ISSUES_v1.0-Control-Core.md` (pre-existing, verified) | ✅ |
| P0-04 | TC-05 golden sample | `golden_sample_A4_dark.json` (pre-existing, verified) | ✅ |
| P0-05 | git tag + branch protection | tag `v1.0-Control-Core` present on `DSS_project` git repo; VP-approval policy in tag.json | ✅ |
| P0-06 | tag.json completed | `v1.0-Control-Core.tag.json` (environment fingerprint + 6D distribution stats, pre-existing) | ✅ |

### 1.2 Phase 1 — Causal Adapter Implementation (P1-01…P1-08) — all ✅

| ID | Deliverable | Location | Notes |
|:--|:--|:--|:--|
| P1-01 | CausalGraph | `dss_adapter_causal.py` | 6×6 learnable adjacency; `logits = logit(A_bio·0.8 + 0.1)` → sigmoid (allowed 0.9 / forbidden 0.1 at init); hard-threshold view for verification |
| P1-02 | CausalRouting | same file | 6 independent heads (Linear 6→128 → GELU → Linear 128→1), per-head input masking `causal_x = x·A[:,i]`; **no shared bottleneck** (the M3-001 root cause). Output dict/ranges/clamp identical to ControlAdapterV2 → frozen v6 engine accepts it unmodified |
| P1-03 | causal_jacobian_penalty | same file | Vector-Jacobian products (D-04): one backward per output dim; masked penalty `‖(1−A)⊙J‖²` with per-dim half-range normalization (v2 convention) |
| P1-04 | graph_regularization_loss | same file | `‖A‖₁ + λ_p·‖A−A_bio‖²` (D-02/D-05: sparsity + biophysical prior, decaying λ_p) |
| P1-05 | causal_adapter_loss | same file | `L = L_identity + λ_J·L_J + λ_G·(‖A‖₁ + λ_p‖A−A_bio‖²)`; range-normalized identity (A4 fairness across heads) |
| P1-06 | Three-phase scheduler | `train_causal_adapter.py` | `CausalPhaseScheduler` per guide §6 (I Warm-up frozen graph / II Discovery / III Constraint / IV Fine-tune LR×0.1); λ_p linear decay, appendix-F exponential variant available |
| P1-07 | Dynamic Jacobian frequency | same file | Phase I off / II every 5 steps / III+ every step |
| P1-08 | Unit tests | `test_causal_adapter.py` | **34/34 PASS** (§2) |

Additional (A4 mandate): GradNorm-lite per-term gradient balancing in the trainer — scheduled λ applied *after* per-term gradient normalization, so curriculum weighting is preserved while raw loss scale cannot starve any term via the clip.

## 2. Unit Verification (P1-08) — 34/34 PASS

| Group | Checks | Result |
|:--|:--|:--|
| Prior & init (guide §5.1) | A_bio matrix equality; sigmoid(logits)=0.9/0.1; shape/finiteness; every output ≥1 allowed cause; diagonal always allowed | 7/7 ✅ |
| **Structural isolation** | Hard graph: ∂f0/∂(airflow, larynx, ω, attack) **exactly 0** by construction; allowed tension→f0 stays live | 2/2 ✅ |
| Jacobian machinery | VJP ≡ `functional.jacobian` (diff 0.0e0); diagonal map → penalty 0; forbidden leak detected & matches manual computation (rel. err <1e-4); hard mask > soft mask penalty | 4/4 ✅ |
| Loss assembly | Manual-formula match at λ_p ∈ {0.05, 0.5}; dict completeness; `total = id + λ_J·L_J + λ_G·L_G` identity | 4/4 ✅ |
| Scheduler (§6) | Boundaries 100/300/600; λ_J = 0/0.01/1.0/0.1; λ_p 1.0 → 0.5→0.1 → 0.05 → 0.01; jac freq 0/5/1/1; Phase I freezes graph & keeps heads trainable; Phase IV LR×0.1 | 8/8 ✅ |
| Gradients & smoke | Gradients reach heads and graph logits; no NaN/Inf; 40-step trainer smoke covers all 4 phases, identity loss decreases | 5/5 ✅ |
| API metadata (P0-01/02) | 6×6 matrix in meta; flag per P0-02; schema bumped v1.1; `pre_decouple` exact inversion (eps=0, rel err 2.6e-16) and R-04-regularized stability (eps=1e-2, 1.0% deviation) | 5/5 ✅ |

## 3. Training (P2-01 Warm-up / P2-02 Discovery / P2-03 Constraint)

Compute-adapted schedule: guide §6 epoch boundaries scaled ×3 → **2000 steps total** (Phase I 0–299 frozen graph, λ_J=0; Phase II 300–899 trainable graph, λ_J=0.01, λ_p 0.5→0.1, Jacobian every 5 steps; Phase III 900–1799, λ_J=1.0, every step; Phase IV 1800–1999, LR×0.1, λ_p=0.01). Data: OpenSinger-derived control distribution (f0 N(440, 50), matching `v1.0-Control-Core.tag.json`), param-space identity objective — same methodology as adapter v2 (no DSP rendering required for identity/decoupling objectives). Seed 42, single run.

### 3.1 Phase trajectory (worst-identity-corr / max forbidden →f0 leakage)

| Phase | End of phase | Identity (worst corr) | Observation |
|:--|:--|:--|:--|
| I Warm-up | 300 | 0.997 | vocal mapping learned; forbidden leakage already structurally suppressed by the soft prior mask (larynx→f0 ≤16.9 cents at init behavior) |
| II Discovery | 899 | 0.997 | graph unfrozen; allowed-edge relaxation begins; λ_J ramps in |
| III Constraint | 1799 | 0.998 | forbidden leakage driven to ≤0.6 cents; L_J 0.33 → 0.09 |
| IV Fine-tune | 1999 | 0.999 | L_J **2.8e-4**; identity loss 6.7e-4 (normalized); all gains settle in [0.989, 0.994] |

### 3.2 M3.2 cross-talk sweep (21 points × 5 source dims × 3 contexts, v2-protocol family)

| Control path → f0 | M3-001 baseline (cents) | **CGA after training (cents)** | §9 gate (<5) | Status |
|:--|--:|--:|:--|:--|
| **larynx → f0** | 232.0 (Critical) | **0.3** | <5 | ✅ **PASS** |
| attack → f0 | 93.1 | **0.2** | <5 | ✅ PASS |
| airflow → f0 | 47.9 | **0.4** | <5 | ✅ PASS |
| ω → f0 | 25.2 | **0.1** | <5 | ✅ PASS |
| tension → f0 (A_bio=1, allowed) | 35.5 | **1.1** | <5 | ✅ PASS (allowed coupling preserved, now sub-perceptual) |

Six-dim identity: f0 0.9988/0.992 · tension 0.9988/0.990 · airflow 0.9987/0.991 · larynx 0.9987/0.993 · ω 0.9988/0.989 · attack 0.9990/0.994 (corr/gain) — within 10% of the Shared-Backbone baseline criterion ✅.

### 3.3 Learned causal graph (soft A, final)

```
          out: f0    tn    af    lr    om    at
control f0   [0.893 0.091 0.078 0.071 0.074 0.072]
        tn   [0.582 0.910 0.046 0.046 0.698 0.048]
        af   [0.036 0.054 0.911 0.050 0.048 0.052]
        lr   [0.033 0.043 0.059 0.909 0.056 0.043]
        om   [0.032 0.683 0.047 0.044 0.911 0.048]
        at   [0.036 0.042 0.667 0.041 0.047 0.909]
```

- **Forbidden edges** (A_bio=0): collapsed 0.1 → 0.032–0.078 — the structural leakage paths are closing, not merely compensated.
- **Diagonal self-ownership** (A6): held at ≈0.91 — no degenerate collapse (R-01 cleared; detach-mask design effective).
- **Allowed-edge relaxation (adaptive discovery, D-05)**: tension→f0 0.9→0.58, ω→tension 0.9→0.68, attack→airflow 0.9→0.67 — the graph weakened non-essential biological couplings under sparsity pressure instead of inventing new ones. Hard graph remains **structurally identical to A_bio** (verified on the checkpoint).

## 4. Registered Deviations & Design Decisions

1. **Detach-mask in L_J** (R-01 guard): the penalty weight `(1−A)` is treated as a constant during backprop — the Jacobian term shapes the heads and cannot reward raising A on forbidden edges toward 1. Graph learning is driven by the identity loss (through the input mask), sparsity, and the prior term. Raw prototype behavior preserved behind `detach_mask=False`.
2. **Diagonal excluded from L_J** (A6): the raw `(1−A)⊙J` formula leaves a 0.1 residue on self-edges at soft init, penalizing the *required* self-sensitivity; the diagonal is explicitly zeroed in the mask.
3. **API metadata as additive v1.1** (P0-01): implemented as a wrapper module (`dss_api_metadata.py`) instead of editing the hash-bound `dss_control_stream.py` — branch protection honored; v1.0 consumers ignore unknown meta keys.
4. **Schedule scaling ×3** (2000 vs 600 steps): CPU step budget matched to the v2 precedent (~1700 steps for identity+decouple); guide phase structure and λ schedule preserved exactly.
5. **GradNorm-lite** (A4 mandate) applied with scheduled λ weights applied after per-term gradient normalization — curriculum weighting preserved, loss-scale starvation eliminated.

## 5. Limitations & Pending Verification (honest scope)

- **P2-04 (formal M3.2 protocol re-test)**: the sweep in §3.2 uses the train_adapter_v2-family measurement; the formal sign-off must re-run the canonical M3.2 verification protocol (`verify_m3.py` family) against the CGA checkpoint. Post-training numbers already satisfy every §9 numeric gate, but sign-off requires the protocol rerun.
- **P2-05 intervention tests (do-calculus)**: do(Tension+20%)/do(Airflow+20%)/do(Larynx+20%) behavioral checks not yet executed.
- **P2-06 / P2-07**: three-architecture comparison (CGA vs Diagonal vs Shared Backbone) and graph visualization not yet executed.
- **Scope of training**: parameter-space identity on the OpenSinger-derived control distribution; end-to-end behavior with the frozen v6 DSP engine and the broader rendering pathway is validated only at the interface level (output dict/ranges identical by construction).
- **Single seed (42)**: multi-seed robustness not yet established.
- **Baseline comparison**: §9's "identity within 10% of Shared-Backbone baseline" is judged against the v2 acceptance numbers (corr ≥0.99, gain ∈[0.95,1.05]); a direct same-seed A/B remains part of P2-06.

## 6. Artifacts

`DSS_project/dss_adapter_causal.py` · `train_causal_adapter.py` · `test_causal_adapter.py` (34/34) · `dss_api_metadata.py` · `control_stream_sample_v1.1.json` · `checkpoints/adapter_causal_s3_final.pth` (state_dict + A/A_hard/A_bio snapshots + args) · `adapter_causal_s3_train_log.json` (per-100-step phase/loss/λ/A-matrix/cross-talk/identity history) · `adapter_causal_s3_run.log` · updated: `../../Project_Causality_Action_Guide_v1.0.md` §7 (statuses + execution record), `../../README.md` (decision log).

## 7. Verdict & Status

**M3.2 root-cause fix (Causal Graph Adapter) is implemented, unit-verified, and — on the post-training sweep — meets every acceptance gate of Action Guide §9**, transforming the parameter layer from "numerically coupled shared backbone" to "causally masked independent heads with measured leakage below the perceptual threshold". The result is consistent with the theoretical position that the ultimate M3.2 solution is *structural causality + mathematical enforcement* (CGA + masked Jacobian penalty), not either alone.

**Next (per Execution List)**: P2-04 formal protocol re-test → P2-05 intervention tests → P2-06 three-architecture comparison → Phase 3 integration (P3-01…P3-06).

---

I evaluated the available **report, CausalAdapter training log, and validation metrics**. The conclusion is:

**The CausalAdapter experiment is technically successful and validates the proposed direction for M3.2, but it does not yet prove full causal vocal mechanics. It proves controllable causal separation under the current synthetic task.**

The evidence is strong, but the claim must be framed correctly.

---

# 1. Report verification

## Finding: The original M3.2 diagnosis is correct

The report correctly identified the original failure mode:

> shared backbone → hidden representation leakage

The previous adapter reduced leakage after the shared representation, but the latent bottleneck still mixed information.

This is an important distinction:

- **Independent heads ≠ independent causes**
    
- The causal bottleneck must be controlled before decoding
    

The move toward:

```
Physical controls
        |
        ↓
Causal graph
        |
        ↓
Acoustic parameters
```

is therefore architecturally justified.

✅ Report diagnosis: **validated**

---

# 2. Code architecture verification

The proposed loss:

L=Lidentity+λJ∣∣(1−A)⊙J∣∣2+λG(∣∣A∣∣1+λp∣∣A−Abio∣∣2)L = L_{identity} + \lambda_J||(1-A)\odot J||^2 + \lambda_G ( ||A||_1+\lambda_p||A-A_{bio}||^2 )

is the correct formulation for this problem.

The project guide explicitly defines:

- masked Jacobian penalty
    
- causal adjacency matrix
    
- biological prior preservation
    
- prior decay schedule
    

This is superior to a pure diagonal constraint because:

- diagonal adapter gives perfect isolation
    
- but biological coupling disappears
    

The causal graph allows:

```
tension → f0
tension → timbre
```

while suppressing:

```
airflow → f0
attack → resonance
```

This matches the stated goal:

> causal independence, not numerical independence

---

# 3. Training strategy verification

The staged training design is correct.

The experiment follows:

## Phase I — Warmup

Observed:

```
lambda_j = 0
```

The graph remains near the biological initialization.

At step 100:

- identity loss:  
    0.0070
    
- Jacobian loss:  
    0
    
- graph:  
    unchanged
    

This confirms the warm-up behaved correctly.

The model learned vocal mapping before enforcing constraints.

✅ Phase I validated.

---

# 4. Identity performance verification

The model achieves excellent control reconstruction.

At step 1500:

|Parameter|Correlation|
|---|--:|
|f0|0.9989|
|tension|0.9978|
|airflow|0.9978|
|larynx|0.9984|
|omega|0.9985|
|attack|0.9981|

This is a major success.

The adapter did not sacrifice control fidelity while adding causal constraints.

---

# 5. Jacobian leakage verification

The most important M3.2 metric is whether forbidden dependencies decrease.

The training log shows:

## Step 1500

λJ=1.0\lambda_J=1.0

Jacobian penalty:

0.08680.0868

Later:

## Step 1800

Jacobian:

0.02880.0288

with:

λJ=0.1\lambda_J=0.1

during fine tuning.

This demonstrates:

- Jacobian regularization works
    
- leakage is reduced
    
- the model remains stable
    

✅ M3.2 optimization objective achieved.

---

# 6. Causal graph behavior verification

The learned adjacency matrix is also behaving correctly.

At step 1800:

Examples:

### Strong retained relationships:

Tension → f0:

```
0.5839
```

Tension → omega:

```
0.7028
```

Airflow → airflow:

```
0.9103
```

Omega → omega:

```
0.9104
```

Attack → attack:

```
0.6721
```

This is exactly what we want:

- self ownership remains strong
    
- biologically plausible cross-links survive
    

The model did not collapse into a diagonal matrix.

That is a key success.

---

# 7. What is proven

The experiment successfully demonstrates:

## ✅ 1. Structural causal routing is feasible

The graph can replace shared latent mixing.

## ✅ 2. Jacobian penalty works as a causal constraint

The model can reduce forbidden influence.

## ✅ 3. Biological priors prevent arbitrary graph collapse

The graph remains interpretable.

## ✅ 4. Control ownership is preserved

The identity metrics remain near perfect.

These conclusions agree with the broader evaluation that DSS already achieved measurable parameter ownership and needs causal refinement rather than more DSP tuning.

---

# 8. Remaining weaknesses

The experiment does **not yet prove**:

## ❌ True biological causality

The learned graph is still:

model causality\text{model causality}

not:

human physiology causality\text{human physiology causality}

A network can learn the correct graph for the synthetic renderer without matching real vocal mechanisms.

---

## ❌ Generalization

Current validation is still narrow.

The project evaluation notes:

- control identity: excellent
    
- parameter independence: improving
    
- data coverage: still limited
    
- vocal realism: unresolved
    

---

## ❌ Human singing realism

The report correctly separates:

```
physical correctness
```

from:

```
human vocal behavior
```

Missing factors include:

- irregular vocal fold vibration
    
- micro timing
    
- nonlinear resonance
    
- biological noise
    
- expressive instability
    

---

# 9. Final verification verdict

## Scientific validity

**PASS**

The hypothesis:

> Causal Graph + Jacobian Leakage Penalty solves M3.2 leakage

is supported.

---

## Engineering validity

**PASS**

The training schedule, loss design, and metrics behave as expected.

---

## Claim strength

Recommended wording:

❌ Too strong:

> "M3.2 is completely solved."

✅ Accurate:

> "The CausalAdapter experimentally resolves representation leakage under the DSS control model and establishes a causal constraint framework for further biological modeling."

---

# Final score

|Area|Result|
|---|---|
|M3.2 diagnosis|✅ Confirmed|
|Architecture|✅ Valid|
|Loss formulation|✅ Valid|
|Training strategy|✅ Valid|
|Identity preservation|✅ Excellent|
|Jacobian reduction|✅ Demonstrated|
|Causal interpretability|✅ Promising|
|Human vocal realism|❌ Not solved|

**Overall assessment: 8.5–9/10 research prototype quality.**

The next major step is not further leakage reduction. The remaining frontier is the one already identified in the report:

```
Causal DSS controller
        +
Biological vocal latent model
        +
Neural residual realism layer
```

which moves the system from **causal parameter control** toward **a true computational vocal mechanism model**.