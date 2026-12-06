Consolidating the earlier D3-R0 "feasible-set existence" discussion, I recommend **not treating the existing D3-R0 STOP-A as the final conclusion**, but instead splitting the whole existence validation into a strict **D3-R0 → D3-R0.1 → D3-R0.2** evidence chain.

The core objective is to separate three questions:

1. **Does a feasible point exist in representation space?**
2. **After NSF, does a feasible point still exist in audio space?**
3. **Does this feasible point simultaneously satisfy an independent acceptance ground truth, rather than only satisfying the P1.3 proxy?**

Below is a complete checklist that can be executed directly.

---

# D3-R0 Feasible-Set Existence Experiment: Complete Execution Checklist

## 0. Overall Experiment Definition

### 0.1 Overall mathematical objects

Define the output of the current R2Head:

$$
m=f_\theta(x)
$$

where:

* \(x\): the fixed input condition;
* \(m\): the mel produced by the R2Head output;
* \(R_{\mathrm{NSF}}\): NSF + vocoder/audio rendering;
* \(I(m)\): the P1.3 soft-centroid identity observable;
* \(E(m,m_0)\): local mel fidelity.

What we ultimately actually care about is:

$$
\mathcal F_{\mathrm{audio}}
=
R_{\mathrm{NSF}}
\left(
f_\theta(\mathcal X)
\right)
\cap
C_I^{audio}
\cap
C_F^{audio}
$$

But the experiment must prove this layer by layer:

$$
\boxed{
\text{representation feasibility}
\rightarrow
\text{audio preservation}
\rightarrow
\text{independent truth}
}
$$

---

# Phase 0 — Freeze the Experimental Contract

## R0-01: Freeze the Input Conditions

**Must not change:**

* R2Head architecture
* R2Head weights
* training dataset
* train/holdout split
* NSF checkpoint
* vocoder
* physical geometry
* speaker condition
* F0
* α
* mel preprocessing
* mel normalization
* P1.3 F1 extractor

Frozen:

```text
VOWELS = [i, a, u]
F0 = [120, 220, 300, 385]
ALPHA = [0.0, 0.1]
```

Total:

$$
3\times4\times2=24
$$

vowel cells.

---

## R0-02: Freeze the Current Identity Contract

P1.3 identity:

$$
F_1(a)-F_1(i)\ge20
$$

$$
F_1(a)-F_1(u)\ge20
$$

and:

$$
|F_1(v)-F_{1,geo}(v)|\le200
$$

where:

```text
DELTA_ID = 20 Hz
BASIN_HZ = 200 Hz
```

The thresholds must not be modified in order to increase the feasibility rate.

---

## R0-03: Rename the Fidelity Budget

Current:

```python
TAU_M2 = 0.15
```

Recommended rename:

```python
TAU_LOCAL_MEL = 0.15
```

and state explicitly in the report:

> 0.15 is the local mel perturbation budget defined by the current experiment; it is neither an independent physical ground truth nor a validated perceptual/audio fidelity threshold.

It must no longer be written as "true fidelity" in the general sense.

---

# Phase 1 — D3-R0 Representation-Space Existence

## R0-04: Construct the Baseline Representation

For each:

```text
vowel × F0 × alpha
```

construct:

$$
m_0
=
m_{phys}
+
\alpha(m_{neural}-m_{phys})
$$

Save:

```text
m0
F1_i(m0)
F1_a(m0)
F1_u(m0)
dAi
dAu
M2 baseline
```

---

## R0-05: Determine Whether the Baseline Is Already Feasible

For each group:

```text
identity_pass(m0)
```

record:

```text
BASELINE_WITNESS
```

If:

$$
m_0\in C_I
$$

then it is by itself a mathematical witness.

But the report must distinguish:

```text
baseline witness
```

from:

```text
constructive repaired witness
```

The two must not be conflated into a single "search succeeded".

---

# Phase 2 — Constructive Witness Search

## R0-06: Define the Local Perturbation Family

Current recommendation:

$$
m_\epsilon
=
m_0+\epsilon G_\sigma
$$

where:

$$
\sigma\in\{10,20,40,80\}\ Hz
$$

$$
\epsilon\in
\{0,.25,.5,1,1.5,2,3,4,6,8,12\}
$$

Extend only when necessary:

```text
16, 24, 32
```

---

## R0-07: Search Conditions

Every candidate must be checked on all of the following simultaneously:

### Identity

$$
d_{Ai}\ge20
$$

$$
d_{Au}\ge20
$$

### Geometry basin

$$
|F_1(v)-F_{1,geo}(v)|\le200
$$

### Local fidelity

$$
L_1(m_\epsilon,m_0)
\le0.15
$$

---

## R0-08: Record the Minimal Witness

For each group, record at least:

```json
{
  "sigma": ...,
  "epsilon": ...,
  "f1_i": ...,
  "f1_a": ...,
  "f1_u": ...,
  "dAi": ...,
  "dAu": ...,
  "M2": ...,
  "identity_pass": true,
  "basin_pass": true,
  "local_fidelity_pass": true
}
```

The selection rule is fixed:

> Among the candidates satisfying all constraints, select the one with the smallest M2.

Candidates must not be hand-picked because they look best.

---

# Phase 3 — Fix the "Bisection" Implementation Problem

The current code declares:

```text
BISECT_ITERS = 12
```

but in fact performs no bisection.

Therefore choose one of the two:

### Option A — Minimal change, delete the false declaration

If the grid search suffices:

```text
delete BISECT_ITERS
```

The report then says:

> exhaustive finite grid search

### Option B — Genuinely implement bisection

For a fixed σ:

1. find the first ε that satisfies identity;
2. find the preceding identity-fail ε;
3. bisect within the interval;
4. check fidelity;
5. obtain the approximate minimal-ε witness.

Only if Option B is executed may the report say:

> bracketed/bisection refinement

**Option B is recommended, but is not a prerequisite for D3-R0.1.**

---

# Phase 4 — The Formal Conclusion of D3-R0

## R0-09: Representation-Space STOP-A

If all 8:

```text
F0 × alpha
```

groups have:

$$
m^* \in C_I^{P1.3}
\cap
B_{L1}(m_0,0.15)
$$

then:

$$
\boxed{
C_I^{P1.3}
\cap
B_{L1}(m_0,0.15)
\neq\emptyset
}
$$

holds.

Current existing result:

```text
8 / 8 feasible
```

Therefore:

```text
D3-R0 representation-space = STOP-A / CLOSED
```

---

# Phase 5 — The Mandatory D3-R0.1 Patch

This is the most important patch in the entire existence experiment.

The problem with the current code is:

```python
f1i_rt = f1_sc(m0["i"])
f1u_rt = f1_sc(m0["u"])
```

That is:

* `/a/` went through NSF;
* `/i/` did not go through NSF;
* `/u/` did not go through NSF.

So currently:

$$
R_{NSF}(a)
$$

is being compared against:

$$
i_{representation},u_{representation}
$$

This cannot prove:

$$
R_{NSF}(C_I)\subseteq C_I
$$

---

# R0.1-01: Send the Whole Triplet Through NSF

For every witness:

```text
i
a
u
```

all of them:

```text
mel → NSF → waveform
```

then:

```text
waveform → mel → P1.3 F1
```

It is mandatory to obtain:

```text
F1_i_post
F1_a_post
F1_u_post
```

---

# R0.1-02: Recompute Audio-Space Identity

Strictly using:

$$
F_{1,a}^{post}-F_{1,i}^{post}\ge20
$$

$$
F_{1,a}^{post}-F_{1,u}^{post}\ge20
$$

and:

$$
|F_{1,v}^{post}-F_{1,geo}^{v}|\le200
$$

If this fails:

```text
representation witness
    ↓ NSF
identity lost
```

then the problem can no longer be attributed to the R2Head.

It should be marked:

```text
NSF preservation failure
```

---

# R0.1-03: Define Post-Render Fidelity

Current:

```python
M2_post = m2_l1(mel2, m0["a"])
```

This can no longer be called:

```text
M2
```

because it is not the same quantity as the search-stage:

$$
L_1(m^*,m_0)
$$

It is recommended to distinguish explicitly:

```text
M2_local
M2_audio_roundtrip
```

For example:

$$
E_{local}
=
L_1(m^*,m_0)
$$

and:

$$
E_{RT}
=
L_1(
R_{NSF}(m^*),
R_{NSF}(m_0)
)
$$

Here the best practice is:

> **Send both the witness and the baseline through NSF, then compare the two post-render mels.**

---

# R0.1-04: Do Not Confuse Round-Trip Fidelity with Identity

Three independent results:

```text
Identity
Fidelity
Geometry basin
```

Report them separately:

| Gate           | Condition            |
| -------------- | -------------------- |
| Identity       | dAi ≥ 20, dAu ≥ 20   |
| Basin          | ≤ 200 Hz             |
| Local fidelity | L1 ≤ 0.15            |
| RT fidelity    | reported separately  |
| A5             | secondary diagnostic |

---

# Phase 6 — Classification for D3-R0.1

For each of the 8 groups:

### Case A

```text
representation PASS
audio PASS
```

→ **audio-space witness**

### Case B

```text
representation PASS
audio FAIL
```

→ **NSF preservation failure**

### Case C

```text
representation FAIL
```

→ **R2Head representation limitation**

Final tally:

```text
representation_witness = ?
audio_witness = ?
nsf_break = ?
```

---

# Phase 7 — Independent Truth: A5

After D3-R0.1 passes, do A5.

## R0.2-01: Keep P1.3 Unchanged

A5 must not in turn modify:

```text
P1.3 thresholds
P1.3 extractor
R2Head
witness search
```

A5 is only a second independent observability channel.

---

## R0.2-02: Run the Independent `env_formants`

For all audio witnesses:

```text
waveform
    ↓
env_formants
    ↓
F1/F2
```

record:

```text
F1_A5_i
F1_A5_a
F1_A5_u
F2_A5_i
F2_A5_a
F2_A5_u
```

---

# R0.2-03: Clarify the Role of A5

It is not permissible to use:

```text
A5 FAIL → representation impossible
```

One may only say:

> The P1.3 observable and the independent A5 observable disagree.

Because it has already been proven that:

```text
P1.3 soft centroid
≠
A5 peak observable
```

These are two different measurement instruments.

---

# Phase 8 — The Final Three-Level Existence Verdict

The final report must adopt a three-level status.

## Level 1 — Representation Feasibility

$$
\boxed{
f_\theta(\mathcal X)
\cap
C_I^{P1.3}
\cap
C_F^{local}
\neq\emptyset
}
$$

If this holds:

```text
REPRESENTATION SPACE = NON-EMPTY
```

Current:

```text
8/8 PASS
```

---

## Level 2 — Audio-Space Feasibility

$$
\boxed{
R_{NSF}(f_\theta(\mathcal X))
\cap
C_I^{P1.3}
\cap
C_F^{RT}
\neq\emptyset
}
$$

This may only be announced after all three vowels pass D3-R0.1.

---

## Level 3 — Independent-Truth Feasibility

If A5 also satisfies the predefined independent acceptance contract:

$$
\boxed{
R_{NSF}(f_\theta(\mathcal X))
\cap
C_I^{A5}
\cap
C_F^{audio}
\neq\emptyset
}
$$

only then may it be called:

```text
end-to-end / independent-truth feasible witness
```

---

# Phase 9 — The Correct Positioning of D3-R2

D3-R2 should not immediately answer:

> "Can increasing R2Head capacity solve it?"

It should first answer:

> "Does the current R2Head already have the representational capacity to produce an end-to-end feasible witness?"

Therefore:

### C0

The current R2Head.

### C1

2× capacity.

### C2

4× capacity.

But **each capacity must execute the identical:**

```text
R0
 ↓
R0.1
 ↓
R0.2
```

and must not simply compare M2.

---

# D3-R2 Formal Stop Conditions

## STOP-A

Some capacity:

```text
representation PASS
+
audio identity PASS
+
audio fidelity PASS
```

then:

```text
capacity can produce an end-to-end witness
```

and the capacity search may be terminated.

---

## STOP-B

representation is all PASS, but audio is all FAIL:

```text
R2Head representation ≠ pipeline-realizable representation
```

In this case, investigate first:

```text
NSF / mel inversion / renderer
```

rather than continuing to expand the R2Head.

---

## STOP-C

Even at C2:

```text
representation FAIL
```

then the current local capacity expansion has not found a feasible representation.

But it still cannot be said that:

> no solution exists mathematically.

It can only be said that:

> no witness was found under the current architecture/data/capacity/search family.

---

# Phase 10 — How to Re-file the Currently Existing Results

It is recommended to reorganize the existing results as:

```text
D3-R0
├── representation feasibility: CLOSED
├── groups: 8/8
├── baseline witnesses: 6/8
├── constructive repaired witnesses: 2/8
├── local M2 budget: PASS 8/8
└── conclusion:
    P1.3 + local-mel feasible set is non-empty
```

Especially:

```text
F0=300
alpha=0
epsilon=6
M2=0.04809
```

and:

```text
F0=300
alpha=0.1
epsilon=6
M2=0.04809
```

these two are the most valuable **genuine constructive witnesses**.

Because they are not merely:

```text
epsilon=0
```

but rather:

> When the original identity was not satisfied, identity was recovered within the fidelity budget through a constrained local perturbation.

---

# Phase 11 — The 7 Questions the Final Report Must Answer

The final `docs/reports/D3-R0_EXISTENCE_REPORT.md` must explicitly answer:

### Q1

Is the feasible set as currently defined by P1.3 + local-mel empty?

```text
YES / NO
```

Current evidence:

```text
NON-EMPTY
8/8
```

---

### Q2

How many of them are merely baseline self-witnesses?

```text
6/8
```

---

### Q3

How many are constructive repairs?

```text
2/8
```

---

### Q4

After NSF, is identity preserved for these witnesses?

**Pending D3-R0.1.**

---

### Q5

After NSF, does fidelity still satisfy the formal definition?

**Pending D3-R0.1.**

---

### Q6

Do P1.3 and the independent A5 agree?

**Pending D3-R0.2.**

---

### Q7

Can this therefore prove that the production target exists?

After D3-R0 is complete:

```text
No.
```

It can only prove:

$$
C_I^{P1.3}\cap B_{L1}(m_0,0.15)\neq\emptyset
$$

True production/end-to-end existence must wait for:

```text
D3-R0.1
+
D3-R0.2
```

---

# Final Execution Order

It is recommended to strictly lock this down as the single path below, with no further lateral divergence:

```text
                    ┌──────────────────┐
                    │ D3-R0            │
                    │ Representation   │
                    │ feasibility      │
                    └────────┬─────────┘
                             │
                         8/8 PASS
                             │
                             ▼
                  ┌─────────────────────┐
                  │ D3-R0.1             │
                  │ 3-vowel NSF         │
                  │ round-trip          │
                  └─────────┬───────────┘
                            │
                    ┌───────┴────────┐
                    │                │
                 PASS              FAIL
                    │                │
                    ▼                ▼
             Audio witness      NSF boundary
                    │             diagnosis
                    ▼
             ┌───────────────┐
             │ D3-R0.2       │
             │ A5 independent │
             │ truth          │
             └───────┬───────┘
                     │
              ┌──────┴──────┐
              │             │
            PASS           FAIL
              │             │
              ▼             ▼
       End-to-end       Observable
       witness          disagreement
              │
              ▼
         D3-R2 capacity
```

## Recommended Frozen Current Status

```text
D3-R0
  representation-space existence = CLOSED / PASS
  8/8 feasible
  6/8 baseline witnesses
  2/8 constructive witnesses

D3-R0.1
  NSF round-trip existence = OPEN
  required before production feasibility claim

D3-R0.2
  independent A5 truth = OPEN
  secondary independent validation

D3-R1
  lambda-only Pareto = CLOSED / NO PARETO

D3-R2
  capacity research = HOLD
  do not interpret as necessary until R0.1 is complete

P3-B
  production personalization = CLOSED
  research-only

Continuous
  LOCKED
```

**The single most important point: do not modify the R2Head right now on the strength of D3-R0's 8/8 STOP-A.** The current experiment has already completed its most fundamental mathematical task — proving that **a witness exists under the definition of P1.3 + local mel budget**. The most informative, lowest-cost next action is to send **all three vowels i/a/u through the complete NSF round-trip**. This step will directly separate "the R2Head is fine but the renderer destroyed identity" from "the R2Head itself cannot form an end-to-end realizable representation".