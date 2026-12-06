# D3-R0 Existence Report

**Date:** 2026-10-02 · **Evidence:** `pcf26_d3r01_r02_out.json`  
**Checklist:** `docs/design/D3-R0_Feasible_Set_Existence_Experiment_Complete_Execution_Checklist.md`  
**Script:** `pcf26_d3r01_r02.py` (3-vowel NSF RT patch)

> **Decision Record (formal close):** D3 existence experiment **completed**.  
> Establishes non-empty **representation** feasibility and **partial** end-to-end audio feasibility,  
> while exposing two independent boundary/measurement issues.  
> **Does not** establish production feasibility. **Does not** mandate R2Head capacity expansion.  
> **D3-R2 remains HOLD.** Next = **diagnostics**, not more existence search.

---

## Three-layer D3 Decision Record (final structure)

### D3-R0 — Representation · **CLOSED / NON-EMPTY**

\[
C_I^{P13}\cap B_{L1}(m_0,0.15)\neq\emptyset
\]

8/8 witnesses (6 baseline + 2 constructive @F0=300 ε=6).

### D3-R0.1 — Pipeline · **CLOSED / BOUNDARY CONFIRMED**

300/α=0.1: \(m\in C_I\) but \(R_{NSF}(m)\notin C_I\).  
Path: \(g_i^{post}(t)<0\ \forall t\in[0,1]\) — no interior \(t^*\).

\[
R_{NSF}(\{m(t)\})\cap C_I^{P13}=\emptyset
\quad\Rightarrow\quad
R_{NSF}(C_I)\not\subseteq C_I
\]

Causal variable: **α** (control α=0: \(g_i^{post}\approx+189\)).  
Mechanism class: **systematic NSF bias** (finite map), not chaotic noise (\(J_h J_R\approx0\) on isotropic dirs).

### D3-R0.2 — Observable regime · **CLOSED / BOUNDARY CONFIRMED**

220 Hz: \(h_{P13}\neq h_{A5}\); spectrum = **harmonic stack** 221/440/660/880.

\[
y\notin\mathcal Y_{\text{peak-F1}}
\]

Peak-based F1 is **not well-posed** in this regime.  
geo_ref = **physical prior** (preserves ordering) — **not** an independent acoustic oracle.

### Frozen formula

\[
\boxed{
\text{Representation feasibility}
\neq
\text{Renderer invariance}
\neq
\text{Observable identifiability}
}
\]

### D3-R2 entry condition (changed)

**Requires a renderer-independent identity contract first** — not “R0 found a witness, expand capacity.”

```text
D3-R0    CLOSED — REPRESENTATION NON-EMPTY
D3-R0.1  CLOSED — PIPELINE BOUNDARY
D3-R0.2  CLOSED — OBSERVABLE-REGIME BOUNDARY
D3-R1    CLOSED — NO PARETO
D3-R2    HOLD — wait for renderer-independent identity contract
P3-B     CLOSED — research-only
Continuous LOCKED
```

### Structured sensitivity note (2026-10-02)

Local \|dF1/dλ\| ≤ 0.05 on F1-band/F2/tilt/harmonic/loudness at the witness.  
58 Hz erosion is a **finite** \(R_{NSF}\) map effect, not a local anisotropic Jacobian claim.

---

---

## Formal status freeze

```text
D3-R0    CLOSED / PASS          representation 8/8 (6 baseline + 2 constructive)
D3-R0.1  CLOSED / PARTIAL       audio 7/8 · NSF boundary 1/8 (300/α=0.1)
D3-R0.2  CLOSED / PARTIAL       P1.3↔A5 6/8 (220 Hz both α disagree)
D3-R1    CLOSED                 λ-only Pareto: NONE
D3-R2    HOLD                   no capacity escalation mandated
P3-B     CLOSED / research-only
Continuous LOCKED
```

**Proven:**

\[
C_I^{P1.3}\cap B_{L1}(m_0,0.15)\neq\emptyset
\quad(8/8)
\]

\[
R_{NSF}(f_\theta(\mathcal X))\cap C_I^{P1.3}\neq\emptyset
\quad(7/8\ \text{audio witnesses})
\]

**Not proven:**

\[
R_{NSF}(f_\theta(\mathcal X))\cap C_I^{A5}\cap C_F^{audio}\neq\emptyset
\]

**Counterexample (pipeline boundary):** \(m^\*\in C_I^{P1.3}\) but \(R_{NSF}(m^\*)\notin C_I^{P1.3}\) at 300/α=0.1  
\(\Rightarrow R_{NSF}(C_I)\not\subseteq C_I\) in the current pipeline.

**D3-R2 meaning shift:** do **not** expand capacity yet — R2Head already shows P1.3 representation capacity; next bottleneck is **not yet attributable to R2Head capacity**. Expanding now would optimize the wrong boundary.

---

## Diagnostic phase (next; not existence search)

```text
1. NSF boundary diagnosis     F0=300, α=0.1
2. Observable diagnosis       F0=220, P1.3 ↔ A5 disagreement
```

Existence search (σ/ε expansion) will **not** resolve these two issues.

---

## Frozen contract

| Item | Value |
|:--|:--|
| Identity instrument | **P1.3 soft-centroid** (formal) |
| DELTA_ID | 20 Hz |
| BASIN | ±200 Hz vs geo-lib |
| **TAU_LOCAL_MEL** | **0.15** — local mel budget only; **not** physical/perceptual truth |
| A5 `env_formants` | **secondary diagnostic** |
| R2Head | m0 source only (not optimized) |

Search: Gaussian F1_a basis σ∈{10,20,40,80}, ε grid+ext; **min E_local** among feasible.

---

## Three-level verdict

| Level | Result |
|:--|:--|
| **L1 representation** `C_I^{P1.3} ∩ B_L1(m0,0.15)` | **NON-EMPTY 8/8** |
| **L2 audio** `R_NSF(...) ∩ C_I ∩ C_F^RT` | **PARTIAL 7/8** |
| **L3 independent A5** | **DISAGREE_PARTIAL 6/8** |

## Tally

```text
representation_witness   8/8
baseline_witnesses       6/8
constructive_repaired    2/8   (F0=300, ε=6)
audio_witness            7/8
nsf_break                1/8   (F0=300, α=0.1)
A5_F1_a_max_agree        6/8
```

**Case B (NSF preservation failure):** F0=300, α=0.1 — post-RT dAi 11.9 Hz (<20).

---

## Q1–Q7

| Q | Answer |
|:--|:--|
| **Q1** feasible set empty? | **NO** (8/8 non-empty) |
| **Q2** baseline self-witnesses | **6/8** |
| **Q3** constructive repairs | **2/8** (F0=300 both α) |
| **Q4** NSF identity preserved? | **7/8** (1 NSF break) |
| **Q5** NSF fidelity? | **E_RT reported per vowel** (separate from E_local) |
| **Q6** P1.3 vs A5 agree? | **6/8** (instruments disagree where noted) |
| **Q7** production target exists? | **NO** — only `C_I^{P1.3} ∩ B_L1 ≠ ∅` proven; end-to-end needs full L2+L3 |

---

## Constructive witnesses (highest value)

| Group | ε | E_local | dAi | dAu |
|:--|:--|:--|:--|:--|
| F0=300 α=0 | 6 | 0.048 | 54.5 | 64.5 |
| F0=300 α=0.1 | 6 | 0.048 | 77.6 | 115.3 |

Identity recovered **within** local budget when baseline failed — true constructive repair.

---

## Positioning

```text
D3-R0    representation existence     CLOSED / PASS
D3-R0.1  NSF 3-vowel round-trip       7/8 audio · 1 NSF break
D3-R0.2  A5 secondary                 6/8 agree
D3-R2    capacity                     HOLD (interpret only after R0.1)
P3-B     production personalization   CLOSED
Continuous                           LOCKED
```

**Do not** treat 8/8 representation STOP-A as production feasibility.  
NSF break at 300/α0.1 is a **pipeline boundary**, not an R2Head-only issue.
