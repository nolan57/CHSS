These two boundaries can be located within a fairly rigorous mathematical framework. For your current D3-R0 results, I recommend no longer treating this as a "keep tuning parameters" problem, but instead formally defining it as an **identifiability + map-preservation** problem.

### Conclusion first

You currently actually have two different kinds of boundary:

$$
\boxed{\text{Pipeline boundary}}
$$

is:

> A solution satisfying P1.3 already exists in representation space, but after passing through \(R_{\rm NSF}\) the solution leaves the P1.3 identity set.

whereas

$$
\boxed{\text{Observable boundary}}
$$

is:

> The P1.3 observable \(h_{\rm P13}\) and the independent A5 observable \(h_{\rm A5}\) give different identity verdicts for the same acoustic object.

Therefore they should be studied separately:

$$
m
\xrightarrow{\;R_{\rm NSF}\;}
y
\xrightarrow{\;h_{\rm P13}\;}
z_{\rm P13}
$$

and

$$
y
\xrightarrow{\;h_{\rm A5}\;}
z_{\rm A5}.
$$

Your present data already looks very much like an observation of:

$$
\boxed{
h_{\rm P13}\circ R_{\rm NSF}
\neq
h_{\rm P13}
}
$$

as well as

$$
\boxed{
h_{\rm P13}(y)\neq h_{\rm A5}(y)
}
$$

But these two equations have completely different physical meanings.

---

# 1. Pipeline boundary: mathematically this is exactly "does the map preserve the feasible set"

First define the representation space:

$$
\mathcal M
$$

for example your mel representation.

The P1.3 identity set:

$$
C_I^{P13}
=
\left\{
m:
F_1^a-F_1^i\ge20,\;
F_1^a-F_1^u\ge20
\right\}
$$

and the basin:

$$
C_B=
\left\{
m:
|F_1^v-F_{1,\mathrm{geo}}^v|\le200
\right\}.
$$

Therefore:

$$
C=C_I^{P13}\cap C_B.
$$

D3-R0 has already proven:

$$
m^*\in C
$$

holds in 8/8 of the test groups.

---

## 2. NSF is a map

Write the NSF renderer as:

$$
R:\mathcal M\rightarrow\mathcal Y
$$

where \(\mathcal Y\) is waveform/audio space.

Then pass it through the P1.3 observable:

$$
h:\mathcal Y\rightarrow\mathbb R^3
$$

obtaining:

$$
h(R(m))
=
(F_1^i,F_1^a,F_1^u).
$$

The ideal case does not require NSF to leave the sound completely unchanged; what is required is:

$$
m\in C
\quad\Rightarrow\quad
R(m)\in C_Y
$$

or at least:

$$
h(R(m))\in C_I.
$$

That is:

$$
\boxed{
R(C)\subseteq C_Y
}
$$

This is a very standard **invariance / constraint-preservation** problem.

---

# 3. Your 300/.1 case is exactly a boundary crossing

Your data:

$$
m^*\in C
$$

because:

$$
F_1^a-F_1^i=77.6>20
$$

$$
F_1^a-F_1^u=115.3>20.
$$

But after NSF:

$$
F_1^i=572.8
$$

$$
F_1^a=584.6
$$

$$
F_1^u=361.6.
$$

Thus:

$$
584.6-572.8=11.9<20.
$$

Therefore:

$$
m^*\in C
$$

but

$$
R(m^*)\notin C.
$$

That is:

$$
\boxed{
m^*\in C,\qquad R(m^*)\notin C
}
$$

This is already a rigorous mathematical definition of the pipeline boundary.

It is not "the model may have a problem", but rather:

> **NSF mapping does not preserve the P1.3 identity constraint at this point.**

---

# 4. How to further localize which layer of NSF is responsible

Here one can use a mathematical **local Jacobian / sensitivity analysis**.

Write the renderer as:

$$
y=R(m;\theta)
$$

where \(\theta\) is the NSF parameter.

Then the identity observable:

$$
z=h(y).
$$

Compose them:

$$
z(m)=h(R(m)).
$$

Local linearization:

$$
\Delta z
\approx
J_{h\circ R}(m)\Delta m.
$$

Chain rule:

$$
\boxed{
J_{h\circ R}
=
J_h(R(m))J_R(m)
}
$$

This is very important.

Because it allows the problem to be split into:

### A. Renderer sensitivity

$$
J_R
=
\frac{\partial y}{\partial m}
$$

Answers:

> When the mel representation undergoes a small change, does the waveform undergo an abnormally large change?

---

### B. Observable sensitivity

$$
J_h
=
\frac{\partial F_1}{\partial y}
$$

Answers:

> For a small change in the waveform, does the F1 estimator jump abruptly?

---

### C. Total sensitivity

$$
J_hJ_R
$$

Answers:

> How much does the identity metric change when a tiny perturbation in representation space passes through the renderer plus the observable?

---

# 5. What matters even more is the "margin", not just F1

Define the identity margin:

$$
g_i(m)=F_1^a-F_1^i-20
$$

$$
g_u(m)=F_1^a-F_1^u-20.
$$

The identity conditions are:

$$
g_i\ge0,\qquad g_u\ge0.
$$

For 300/.1:

in representation space:

$$
g_i=77.6-20=57.6
$$

$$
g_u=115.3-20=95.3.
$$

After NSF:

$$
g_i=584.6-572.8-20=-8.1.
$$

So what actually happened is:

$$
\boxed{
57.6\rightarrow -8.1
}
$$

This is far more mathematically meaningful than simply saying "F1 changed".

---

# 6. Use a continuous path to find the boundary

This is the experiment I recommend most strongly as your next step.

Do not merely compare:

$$
m_0\rightarrow m^*.
$$

Instead construct:

$$
m(t)=m_0+t(m^*-m_0),
\qquad t\in[0,1].
$$

Then:

$$
y(t)=R(m(t))
$$

$$
g_i(t)=F_1^a(t)-F_1^i(t)-20.
$$

Find:

$$
\boxed{
t^*=\inf\{t:g_i(t)=0\}
}
$$

or:

$$
g_u(t)=0.
$$

This way you obtain a genuine **boundary crossing point**.

For example:

```text
t=0.00   margin +57.6
t=0.25   margin +44
t=0.50   margin +28
t=0.75   margin +9
t=0.90   margin +1
t=0.95   margin -3
t=1.00   margin -8.1
```

then the boundary lies near:

$$
t^*\approx0.92
$$

This is far stronger than "NSF failed on this case".

---

# 7. One more Jacobian, and you can determine the nature of the boundary

Near \(t^*\):

$$
\frac{dg_i}{dt}
=
\nabla_m g_i(m)
\cdot
\frac{dm}{dt}
$$

But in reality:

$$
g_i(t)
=
h_a(R(m(t)))
-
h_i(R(m(t)))
-20.
$$

Therefore:

$$
\boxed{
\frac{dg_i}{dt}
=
\nabla_y
(F_1^a-F_1^i)
\,
J_R(m)
\,
\frac{dm}{dt}
}
$$

This tells you:

* if \(J_R\) is normal but \(\nabla_y h\) is huge → **observable instability**
* if \(h\) is smooth but \(J_R\) is large → **renderer sensitivity**
* if both are normal, but the direction causes a margin crossing → a **genuine representation→audio geometry boundary**
* if \(R\) itself exhibits a discontinuity → **pipeline structural boundary**

This is an extremely clean classification in principle.

---

# 8. The observable boundary is a different problem

Your current 220 Hz:

P1.3:

$$
F_1^a>F_1^i,F_1^u
$$

so PASS.

But A5:

for example 220/0:

```text
A5:
i = [337.9, 548.8]
a = [322.3, 560.5]
u = [328.1, 548.8]
```

When A5 takes local peaks:

$$
F_{1,A5}^a < F_{1,A5}^i
$$

therefore:

$$
\boxed{
h_{P13}(y)\in C_I
}
$$

but:

$$
\boxed{
h_{A5}(y)\notin C_I
}
$$

This is not a pipeline failure.

Because you did not change \(y\).

What you changed is:

$$
h.
$$

So this belongs to:

$$
\boxed{\text{observable disagreement}}
$$

---

# 9. There is a very classical mathematical concept here: identifiability

Let the true acoustic state be:

$$
x\in\mathcal X.
$$

Two observables:

$$
h_1:\mathcal X\rightarrow\mathbb R
$$

$$
h_2:\mathcal X\rightarrow\mathbb R.
$$

If there exist:

$$
x_1\neq x_2
$$

but:

$$
h_1(x_1)=h_1(x_2),
$$

then \(h_1\) is not injective for some states.

Your problem is actually subtler:

$$
h_{P13}(x)
$$

and

$$
h_{A5}(x)
$$

may not be measuring exactly the same latent quantity.

Therefore A5 cannot simply be treated as "the ground truth for P1.3".

One must first prove whether they are consistent estimators of the same latent variable \(q\):

$$
h_{P13}(x)\approx q(x)
$$

$$
h_{A5}(x)\approx q(x).
$$

If that cannot be proven, this is a **measurement-model mismatch**.

---

# 10. How to determine who is actually wrong

A third observable can be introduced here.

For example:

$$
h_1=\text{P1.3 soft centroid}
$$

$$
h_2=\text{A5 local peak}
$$

and then add:

$$
h_3=\text{independent spectral/formant estimator}
$$

and even:

$$
h_4=\text{geometry/solver prediction}.
$$

Then construct:

$$
H(x)=
\begin{bmatrix}
h_1(x)\\
h_2(x)\\
h_3(x)\\
h_4(x)
\end{bmatrix}.
$$

You are not asking:

> Is P1.3 right or is A5 right?

You are asking:

> Which observable agrees more closely with an independent reference / physical prediction?

That is **triangulation**.

---

# 11. Stricter still: treat the observable as a measurement model

It can be written as:

$$
z_k=h_k(x)+\epsilon_k
$$

where:

* \(x\): the true acoustic state
* \(h_k\): the k-th measurement model
* \(\epsilon_k\): measurement error

Then the 220 Hz problem is:

$$
h_{P13}(x)\neq h_{A5}(x).
$$

What should be estimated next is:

$$
P(h_k(x)\mid x)
$$

or at minimum, measure:

$$
e_k=h_k(x)-x_{\rm reference}.
$$

and then judge:

$$
|e_{P13}| \quad\text{vs}\quad |e_{A5}|.
$$

Only then does it become legitimate to talk about "which observable is closer to the reference".

---

# 12. You actually already have a very good experimental design

It is recommended to define the next round as:

## D3-R0.3 Boundary Localization

Split into two independent experiments.

### Experiment A: Pipeline boundary

Fix the observable:

$$
h=h_{P13}.
$$

Study only:

$$
m\rightarrow R(m)\rightarrow h.
$$

For 300/.1:

$$
m(t)=m_0+t(m^*-m_0)
$$

Sweep:

$$
t=0,0.05,\ldots,1.
$$

Record:

|   t |  F1-i |  F1-a |  F1-u | margin-i | margin-u |
| --: | ----: | ----: | ----: | -------: | -------: |
|   0 |       |       |       |          |          |
| .25 |       |       |       |          |          |
| .50 |       |       |       |          |          |
| .75 |       |       |       |          |          |
|   1 | 572.8 | 584.6 | 361.6 |     -8.1 |    203.0 |

Then localize:

$$
t^*.
$$

---

# 13. Experiment B: Observable boundary

Fix the waveform/audio:

$$
y=R(m^*).
$$

Change only the measurement:

$$
h_{P13},h_{A5},h_3.
$$

At minimum measure:

1. P1.3 soft centroid
2. A5 local peak
3. independent formant estimator
4. raw spectrum / harmonic-normalized spectrum
5. geometry-predicted F1

What is especially important is to plot:

$$
\text{spectrum}
$$

rather than looking only at a few F1 numbers.

---

# 14. Another very useful theoretical tool: margin robustness

You can define a robustness radius for an observable.

For example P1.3:

$$
g_i(y)=F_1^a-F_1^i-20.
$$

If:

$$
g_i(y)=+57.6
$$

that indicates a large identity margin.

If:

$$
g_i(y)=+0.5
$$

then although it PASSes, it is almost on the boundary.

One can define a local perturbation robustness:

$$
\rho(y)
=
\sup\{
\delta:
g_i(y+\Delta)\ge0,\;
g_u(y+\Delta)\ge0,\;
\|\Delta\|\le\delta
\}.
$$

This is your **identity robustness radius**.

---

# 15. This is particularly important for D3-R2

Because right now you should not immediately ask:

> "Is it that R2Head lacks capacity?"

You should first determine:

$$
\boxed{
\text{Representation}
\rightarrow
\text{Renderer}
\rightarrow
\text{Observable}
}
$$

Which layer is it that shrank the feasible set.

It can be drawn as:

```text
                    ┌──────────────┐
                    │ Representation│
                    │ feasible C_M  │
                    └──────┬───────┘
                           │
                           ▼
                    ┌──────────────┐
                    │    NSF R      │
                    └──────┬───────┘
                           │
                  C_M ─────┼─────→ R(C_M)
                           │
                           ▼
                    ┌──────────────┐
                    │  Observable  │
                    │ P1.3 / A5    │
                    └──────┬───────┘
                           │
                           ▼
                    acceptance set
```

Current evidence:

$$
C_M\neq\emptyset
$$

already holds.

Whereas:

$$
R(C_M)\subseteq C_Y
$$

**does not yet hold**, because a 1/8 counterexample appeared.

At the same time:

$$
h_{P13}(y)\equiv h_{A5}(y)
$$

obviously does not hold either, because at 220 Hz there is a 2/8 disagreement.

---

# 16. So my recommendation is that your next step is not a Capacity Sweep

Strictly following the mathematical evidence chain:

$$
\boxed{
D3-R0\rightarrow
D3-R0.1\rightarrow
D3-R0.2
}
$$

you should then add:

$$
\boxed{\text{D3-R0.3 Boundary Localization}}
$$

and only then decide whether:

$$
\text{D3-R2 Capacity}
$$

is worth doing.

The concrete decision tree:

```text
Representation feasible?
        │
       YES
        │
        ▼
Renderer preserves identity?
        │
   ┌────┴────┐
  YES        NO
   │          │
   │          ▼
   │    Pipeline boundary
   │    → diagnose NSF
   │
   ▼
Observable agreement?
        │
   ┌────┴────┐
  YES        NO
   │          │
   │          ▼
   │    Observable boundary
   │    → diagnose estimator
   │
   ▼
End-to-end feasible
```

You are currently at:

```text
Representation       YES  8/8
        ↓
NSF identity         PARTIAL 7/8
        ↓
Independent A5       PARTIAL 6/8
```

Therefore **the mathematically most valuable work is not to expand model capacity, but to measure the location and local mechanism of the two boundaries.**

Especially, the three cases 300/.1, 220/.0 and 220/.1 have naturally formed very good "diagnostic samples": **300/.1 for the pipeline boundary, the two 220 cases for the observable boundary.**
