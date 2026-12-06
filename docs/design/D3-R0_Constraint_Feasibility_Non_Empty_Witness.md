Yes, I would suggest formally defining it as **D3-R0: Constraint Feasibility / Non-Empty Witness**, placed before D3-R2 (capacity).

But first, one mathematical correction: **you cannot claim a strict proof of non-emptiness on the basis of "locally adding an F1 peak" alone.** To be a complete proof, three things must be proven simultaneously:

1. the identity constraints have a feasible point;
2. the fidelity constraints have a feasible point;
3. **the same output** satisfies both.

The cleanest method is to construct a **constraint-only witness**, which bypasses R2Head entirely. Below is a directly implementable proof and execution checklist.

---

# I. Formal Problem Definition

For each test condition \(x\), define the target output:

$$
m\in\mathbb R^N
$$

where \(m\) is the mel spectrum.

Define the currently frozen acceptance:

### Identity

$$
g_1(m)=F_1^a(m)-F_1^i(m)
$$

$$
g_2(m)=F_1^a(m)-F_1^u(m)
$$

requiring:

$$
g_1(m)\ge \delta
$$

$$
g_2(m)\ge \delta
$$

Recommended value for the formal experiment:

$$
\delta=20\text{ Hz}
$$

so that it does not sit right on the equality boundary.

### Geometry basin

For \(v\in\{a,i,u\}\):

$$
g_{3,v}(m)
=
200-|F_1^v(m)-F_{1,\mathrm{geo}}^v|
\ge0
$$

### Fidelity

Current D3 M2:

$$
g_4(m)=\tau_{M2}-M_2(m,m_0)\ge0
$$

where:

* \(m_0\): the frozen baseline output;
* \(\tau_{M2}\): the current formal M2 threshold.

Therefore:

$$
\boxed{
\mathcal C(x)=
\left\{
m:
\begin{array}{l}
F_1^a-F_1^i\ge20\\
F_1^a-F_1^u\ge20\\
|F_1^v-F_{1,\rm geo}^v|\le200\\
M_2(m,m_0)\le\tau_{M2}
\end{array}
\right\}
}
$$

What we want to prove is:

$$
\boxed{\mathcal C(x)\ne\varnothing}
$$

and ideally, over the entire preregistered evaluation set:

$$
\boxed{
\forall x\in X_{\rm eval},
\quad
\mathcal C(x)\ne\varnothing
}
$$

---

# II. Complete Existence Proof

## Lemma 1: The identity constraint is non-empty

For any one condition, for example the 220 Hz you already have:

$$
F_{1,\rm geo}
=
(645,490,462)
$$

Take:

$$
m_{\rm geo}
$$

such that its resonance locations are:

$$
F_1^a=645
$$

$$
F_1^i=490
$$

$$
F_1^u=462.
$$

Then:

$$
645-490=155>20
$$

$$
645-462=183>20.
$$

At the same time:

$$
|645-645|=0
$$

$$
|490-490|=0
$$

$$
|462-462|=0.
$$

Therefore:

$$
m_{\rm geo}\in C_I.
$$

So:

$$
\boxed{C_I\ne\varnothing}
$$

This part can use the geo-lib values you already have directly as the witness.

---

# III. But This Is Not Enough

What now needs to be proven is:

$$
m_{\rm geo}\in C_F
$$

that is:

$$
M_2(m_{\rm geo},m_0)\le\tau.
$$

If it holds, the entire proof ends immediately:

$$
\boxed{
m_{\rm geo}\in C_I\cap C_F
}
$$

So:

$$
\boxed{
C_I\cap C_F\ne\varnothing.
}
$$

**This is the strongest and simplest witness.**

But it is very likely that geo-lib's own Mel distance is too large.

Therefore a second-layer construction is needed.

---

# IV. Existence Proof via Local Minimal Perturbation

Start from a currently M2-PASSing baseline:

$$
m_0
$$

Because the current soft-centroid arm already has:

$$
M_2(m_0,m_{\rm ref})<\tau
$$

but:

$$
F_1^a(m_0)\le
\max(F_1^i(m_0),F_1^u(m_0)).
$$

Construct a local perturbation:

$$
m_\epsilon=m_0+\epsilon q
$$

where \(q\) satisfies:

* it acts only near the F1 of /a/;
* it does not change i/u;
* it does not change other formant regions;
* it does not change F0;
* it does not change global energy normalization.

If the \(F_1\) estimator is continuous, then:

$$
F_1^a(m_\epsilon)
$$

is a continuous function of \(\epsilon\).

Define:

$$
h(\epsilon)
=
F_1^a(m_\epsilon)
-
\max(F_1^i(m_\epsilon),F_1^u(m_\epsilon)).
$$

If there exists:

$$
h(0)<20
$$

while some finite \(\epsilon_1\) satisfies:

$$
h(\epsilon_1)>20,
$$

then by the intermediate value theorem there exists:

$$
\epsilon^*\in(0,\epsilon_1)
$$

such that:

$$
h(\epsilon^*)=20.
$$

Taking an \(\epsilon\) slightly larger than that value gives:

$$
h(\epsilon)>20.
$$

---

# V. Simultaneously Proving M2 Does Not Exceed the Threshold

Define:

$$
D(\epsilon)=M_2(m_\epsilon,m_0).
$$

If M2 is continuous, then:

$$
D(0)=0.
$$

Therefore for any:

$$
\tau>0
$$

there exists:

$$
\eta>0
$$

such that:

$$
|\epsilon|<\eta
\Rightarrow
D(\epsilon)<\tau.
$$

So if the minimum perturbation required for identity satisfies:

$$
\epsilon^*<\eta,
$$

we obtain:

$$
M_2(m_{\epsilon^*},m_0)<\tau
$$

while simultaneously:

$$
F_1^a(m_{\epsilon^*})
>
\max(F_1^i,F_1^u)+20.
$$

Hence:

$$
\boxed{
m_{\epsilon^*}\in C_I\cap C_F.
}
$$

---

# VI. The Mathematical Conditions That Actually Require Experimental Verification

So the complete proof ultimately reduces to three measurable conditions:

### Condition A

There exists an identity-improving perturbation:

$$
h(\epsilon_1)>20
$$

### Condition B

The perturbation required for the identity crossing:

$$
\epsilon^*
$$

exists.

### Condition C

At this crossing point:

$$
M_2(m_{\epsilon^*},m_0)<\tau.
$$

If all three hold:

$$
\boxed{
C_I\cap C_F\ne\varnothing
}
$$

This is the **constructive existence proof** you are after.

---

# VII. The Most Important Experiment: D3-R0

I recommend the formal name:

> **D3-R0 — Constraint Feasibility / Non-Empty Witness**

Purpose:

> To prove, without changing R2Head at all, whether the frozen identity constraints and the frozen M2 fidelity constraint admit a common feasible output.

---

## R0-00: Freeze Everything

Forbidden:

* changing the A5 estimator
* changing the P1.3 threshold
* changing the M2 threshold
* changing geo-lib
* changing NSF
* changing R2Head
* retraining
* tuning λ
* tuning the identity threshold

Frozen:

```text
A5 instrument
P1.3 F1 soft-centroid instrument
R2 basin ±200 Hz
M2 threshold
NSF
mel representation
F0
speaker
phoneme set
evaluation split
```

---

# VIII. R0-01: Select the Baseline

Using D3 soft-centroid:

$$
m_0=f_{\theta_{\rm centroid}}(x)
$$

requiring:

$$
M_2(m_0,m_{\rm ref})\le\tau.
$$

Also record:

```text
M2
F1_a
F1_i
F1_u
F1_a - F1_i
F1_a - F1_u
distance to geo-lib
```

This step is not for proving identity, but to establish a fidelity-feasible starting point.

---

# IX. R0-02: Define the Perturbation Basis

Do not let the optimizer modify the entire mel arbitrarily.

Define:

$$
q_k(f)
$$

as a local band basis.

For example:

```text
F1_a ± 1 mel bin
F1_a ± 2 mel bins
F1_a ± 3 mel bins
```

or use a Gaussian basis:

$$
q_k(f)
=
\exp
\left[
-\frac{(f-\mu_k)^2}{2\sigma_k^2}
\right].
$$

Recommended:

$$
\sigma
\in
\{10,20,40,80\}\text{ Hz}
$$

preregistered.

---

# X. R0-03: Monotonic Identity Sweep

Sweep over:

$$
\epsilon
\in
\{0,\epsilon_1,\ldots,\epsilon_N\}
$$

At each point measure:

$$
I(\epsilon)
=
F_1^a-F_1^i
$$

$$
U(\epsilon)
=
F_1^a-F_1^u
$$

$$
E(\epsilon)
=
M_2(m_\epsilon,m_0)
$$

as well as:

$$
B_v=
|F_1^v-F_{1,\rm geo}^v|.
$$

Forming:

|   ε | M2 | F1a | F1i | F1u | Δai | Δau | basin |
| --: | -: | --: | --: | --: | --: | --: | ----- |
|   0 |    |     |     |     |     |     |       |
| ... |    |     |     |     |     |     |       |
|  ε* |    |     |     |     |     |     |       |

---

# XI. R0-04: Find the Minimum Feasible Perturbation

Define:

$$
\epsilon^*
=
\min_{\epsilon}
\left\{
\epsilon:
I(\epsilon)\ge20,\,
U(\epsilon)\ge20
\right\}.
$$

Do not let the trainer "pick a point that looks good on its own."

Use a fixed grid + bisection.

If \(h(\epsilon)\) is monotonic, one can:

1. find the first crossing;
2. bracket;
3. binary search;
4. obtain:

$$
\epsilon^*.
$$

---

# XII. R0-05: Check the Fidelity Margin

The core computation:

$$
M_2^*
=
M_2(m_{\epsilon^*},m_0).
$$

Required:

$$
\boxed{
M_2^*\le\tau_{M2}
}
$$

Preferably record the margin:

$$
\Delta_{\rm M2}
=
\tau_{M2}-M_2^*.
$$

Do not record only PASS.

---

# XIII. R0-06: Check the Identity Margin

Also record:

$$
\Delta_I=
\min
(
F_1^a-F_1^i,
F_1^a-F_1^u
)
$$

requiring:

$$
\boxed{
\Delta_I\ge20\text{ Hz}
}
$$

and not exactly 20.

---

# XIV. R0-07: Check the Geometry Basin

Requiring:

$$
\max_v
|F_1^v-F_{1,\rm geo}^v|
\le200.
$$

And record the maximum value.

---

# XV. R0-08: The Most Important Independent Verification

It cannot be proven only on the estimator used by the optimization.

Both must be run:

### Instrument A

The current P1.3 soft-centroid:

$$
F_1^{SC}
$$

### Instrument B

A5 `env_formants`:

$$
F_1^{A5}
$$

But particular care is needed here:

**A5's current peak instrument is not equivalent to P1.3's soft-centroid acceptance.**

So R0's formal feasibility theorem should state explicitly:

> "The feasible region is defined using the frozen P1.3 acceptance instrument."

A5 can serve only as a secondary diagnostic.

Otherwise you will once again conflate D3's two different instruments into a single constraint system.

---

# XVI. R0-09: NSF / Render Round-Trip

It cannot be proven only on the mel tensor.

Finally:

$$
m^*
\rightarrow NSF
\rightarrow wav
\rightarrow mel'
$$

then re-measure:

$$
M_2(m',m_0)
$$

as well as:

$$
F_1(m').
$$

Requiring:

$$
\boxed{
m^*_{\rm pre-render}
\approx
m^*_{\rm post-render}
}
$$

At minimum, neither identity nor fidelity may disappear after rendering.

Otherwise it can only be called:

> **a representation-space witness**

and not:

> **an audio-space witness**.

---

# XVII. R0-10: Repeatability

Execute over:

$$
\{a,i,u\}
\times
\{120,220,300,385\}
\times
\{0,0.1\}
$$

that is:

$$
3\times4\times2=24
$$

cells.

This matches the P3-A matrix from before, so it can be reused directly.

---

# XVIII. Final Verdict

## GO: non-emptiness proven

If:

$$
\forall x\in X_{\rm eval},
$$

there exists:

$$
m_x^*
$$

satisfying:

$$
F_1^a-F_1^i\ge20
$$

$$
F_1^a-F_1^u\ge20
$$

$$
|F_1^v-F_{1,\rm geo}^v|\le200
$$

$$
M_2(m_x^*,m_{0,x})\le\tau
$$

and still satisfying after the render round-trip:

$$
C_I\land C_F
$$

then:

$$
\boxed{
\forall x,\quad
C_I(x)\cap C_F(x)\ne\varnothing.
}
$$

This is the **empirical constructive existence proof** you are after.

---

# XIX. PARTIAL: non-empty only locally

For example:

$$
21/24
$$

cells have a witness.

Then the conclusion can only be:

$$
\boxed{
C_I\cap C_F\ne\varnothing
\quad
\text{for tested subset}
}
$$

It cannot be extrapolated to the entire production domain.

---

# XX. NO-GO: the current acceptance constraints may genuinely conflict

If, after using the preregistered perturbation basis and constrained optimization, one finds:

$$
\min_{m}
M_2(m,m_0)
$$

subject to identity constraints:

$$
\Delta_I\ge20
$$

yields:

$$
M_2^*>\tau
$$

then one can state very forcefully:

> Under the current output representation, M2 definition, and identity constraints, the minimum fidelity cost of an identity correction exceeds the budget.

But note:

**This is still not a mathematical proof of infeasibility over all possible mel spectra.**

To upgrade it to a strict infeasibility claim, a lower bound is required:

$$
\boxed{
\inf_{m\in C_I}M_2(m,m_0)>\tau
}
$$

rather than a single optimization failure.

---

# XXI. The Genuine "Mathematical-Proof-Grade" Version

If you want the final paper / Decision Record to be written as a mathematical proposition, I recommend setting the target as:

### Proposition

For every evaluation condition \(x\), if there exist \(m_0\) and a perturbation direction \(q\) satisfying:

$$
M_2(m_0,m_{\rm ref})<\tau
$$

and there exists \(\epsilon_1>0\) with:

$$
g_I(m_0+\epsilon_1q)>0
$$

and:

$$
\sup_{0\le\epsilon\le\epsilon_1}
M_2(m_0+\epsilon q,m_0)<\tau,
$$

while also:

$$
\sup_{0\le\epsilon\le\epsilon_1}
|F_1^v(m_0+\epsilon q)-F_{1,\rm geo}^v|
<200,
$$

then:

$$
\boxed{
C_I(x)\cap C_F(x)\neq\varnothing.
}
$$

**Proof:**

By continuity, take the minimum \(\epsilon^*\in[0,\epsilon_1]\) that attains the identity constraint. Given the M2 and geometry upper bounds above, that point still satisfies the fidelity and basin constraints. Therefore:

$$
m^*=m_0+\epsilon^*q
$$

satisfies all constraints simultaneously.

$$
\blacksquare
$$

This proof is very clean.

---

# XXII. Only Then Does D3-R2 Become Meaningful

Once R0 obtains:

```text
D3-R0
Constraint feasible: YES
24/24 witness
```

then D3-R2's question becomes:

$$
\boxed{
\text{Can R2Head represent }m^*_x?
}
$$

At that point:

### R0

proves:

$$
C_I\cap C_F\neq\varnothing
$$

### R1

has already proven that the:

$$
\lambda\text{-path}
$$

finds no Pareto point.

### R2

tests whether:

$$
\mathcal F_{\rm R2}
$$

covers:

$$
C_I\cap C_F.
$$

The logical chain of these three steps becomes very clean:

```text
D3-R0
    │
    ├── feasible witness exists
    │
    ▼
D3-R1
    │
    ├── λ-only path has no Pareto point
    │
    ▼
D3-R2
    │
    ├── increase representation capacity
    │
    ├── C0
    ├── C1
    └── C2
    │
    ▼
Does R2Head reach the proven feasible set?
```

---

# XXIII. Recommended Final JSON Status

```json
{
  "experiment": "D3-R0",
  "name": "Constraint Feasibility / Non-Empty Witness",

  "objective": "Prove that frozen identity and fidelity constraints have a common feasible output",

  "frozen": {
    "identity_instrument": "P1.3_soft_centroid",
    "identity_margin_hz": 20,
    "geometry_basin_hz": 200,
    "m2_threshold": "FROZEN_D3_M2",
    "renderer": "FROZEN",
    "nsf": "FROZEN",
    "a5": "SECONDARY_DIAGNOSTIC"
  },

  "search_space": {
    "representation": "mel",
    "perturbation": "local_F1_basis",
    "epsilon_search": "grid_then_bisection"
  },

  "evaluation": {
    "phonemes": ["a", "i", "u"],
    "f0": [120, 220, 300, 385],
    "alpha": [0.0, 0.1],
    "cells": 24
  },

  "primary_constraints": [
    "F1_a - F1_i >= 20",
    "F1_a - F1_u >= 20",
    "abs(F1_v - F1_geo_v) <= 200",
    "M2 <= frozen_threshold"
  ],

  "round_trip": true,

  "stop_rules": {
    "A": "all 24 cells have post-render feasible witness",
    "B": "some cells lack witness",
    "C": "constraint-only optimization cannot establish witness"
  },

  "status": "OPEN"
}
```

### Final Recommendation

**Do not do the D3-R2 capacity sweep yet.**

Do this R0 first.

Because if R0 proves:

$$
\boxed{C_I\cap C_F\neq\varnothing}
$$

then your subsequent architectural question is strictly isolated into:

> **"There exists an acoustic target that satisfies the requirements, but the current R2Head cannot reach it."**

This completely separates "is it a physical target conflict" from "is it an R2Head capacity shortfall", and it is the single most valuable cut for DSS D3 at present.