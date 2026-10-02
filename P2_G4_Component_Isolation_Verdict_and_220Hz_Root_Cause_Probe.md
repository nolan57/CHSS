# P2 G4 Component Isolation Verdict and the 220 Hz Root-Cause Probe

This result is critical. **P2 G4 can formally be judged PASS, and it has more architectural value than continuing with D3.** But I would adjust "the next step" slightly: **do not go straight into P3 in full, and do not treat 220 Hz as an ordinary threshold problem; first run a minimal 220 Hz root-cause isolation experiment.**

### The evidence chain has now become

```text
P1 F0 matrix
    ↓
120 / 300 / 385 Hz: IG-3 PASS
220 Hz: FAIL
    ↓
P2 Component Replacement
    ↓
/a/ replaceable
/i/ /u/ completely unaffected
    ↓
G4 isolation = PASS PERFECT
```

This actually separates two questions:

1. **Componentization itself holds**

   * Replacing `/a/` requires no retrain;
   * `/i/` and `/u/` are bit-identical;
   * There is no cross-component leakage.

   This is very strong engineering evidence. Especially `ΔF1=0` and `mel L1=0`, which is much stronger than "it looks like there was no effect."

2. **The Identity Contract still has one conditional gap**

   * It is not that component isolation is broken;
   * it is that **the identity basin of `/a/` collapses/aggregates at F0=220 Hz**.
   * So it cannot be attributed to the Component architecture.

Therefore I suggest changing the status to:

```text
G4 Component Isolation          PASS / CLOSED
P1 Identity F0-uniformity       CONDITIONAL FAIL
220 Hz Identity Hole             OPEN
P3 Personalization              LOCKED
D3 Peak-aware loss              DEFERRED
```

### Next step: a very small 220 Hz root-cause probe

Do not modify the model directly.

What you most need to answer right now is:

> **Does the 220 Hz failure come from the "F0→geometry/control" mapping, or from an identity collapse of the same geometry inside the renderer / NSF / env_formants?**

I suggest running only these three controls:

| Probe | Input | Purpose |
| ----- | ---- | ------- |
| **A** | 220 Hz canonical geometry for `/a i u/` → physics → independent `env_formants` | See whether the physical layer has already lost identity |
| **B** | Same geometry → NSF/rendering → `env_formants` | Determine whether the renderer causes the collapse |
| **C** | Fix geometry, vary only F0: 120/220/300/385 | Determine whether the register path itself causes F1 aggregation |

The point is not optimization but obtaining the layer-by-layer result of:

```text
220 Hz:
geometry
   ↓
physics F1
   ↓
renderer F1
   ↓
env_formants F1
```

### Decision tree

If:

```text
physics @220
a > i,u
```

but:

```text
renderer @220
a ≈ i ≈ u
```

then **220 Hz is a renderer / register realization problem**.

If:

```text
physics @220
a ≈ i ≈ u
```

then you should go back to the **F0-dependent geometry / control path ⑥**, rather than continuing to tune the renderer.

If both physics and renderer maintain:

```text
a > i,u
```

but the final `env_formants` FAILs, then it is an **acceptance instrument / peak extraction register-specific failure**, which is the same class of risk as the problem exposed earlier in A5.

---

## Then Decide on P3

I do not recommend fully opening P3 right now.

More precisely:

### P3 can run a "guarded pilot", but cannot claim entry into production personalization

Allowed:

```text
1 speaker
× /a i u/
× already-passed F0 {120,300,385}
× α = 0 / 0.1
× IG-3 hard gate
```

**Explicitly exclude 220 Hz.**

But it can only answer:

> Within an already identity-safe operating region, does personalization preserve Component Identity?

It cannot be used to prove:

> Personalization has already solved the Component Identity Contract.

These two conclusions must be kept separate.

---

## The Execution Order I Recommend Most

```text
[P2 G4]
Component replacement
       │
       └── PASS PERFECT → CLOSED
                │
                ▼
[P1-220]
220 Hz root-cause probe
                │
        ┌───────┴────────┐
        ▼                ▼
geometry/physics      renderer/
problem               instrument problem
        │                │
        └───────┬────────┘
                ▼
        patch + re-run P1
                │
                ▼
       Identity Contract
          PASS / bounded
                │
                ▼
       P3 guarded pilot
       1 speaker × a/i/u
       IG-3 mandatory
                │
                ▼
       personalization gate
                │
                ▼
       continuous speech
```

### One Particularly Important Conclusion

**Do not overturn Componentization just because 220 Hz FAILs.**

P2 in fact proves that two things can hold independently:

> **Component identity can be replaced independently.**

as well as:

> **Identity realization may still fail in a given register.**

This is a very healthy architectural separation. The former is an architecture question; the latter is an **identity contract / register path question**.

So I would set the significance of P2 relatively high:

> **G4 PASS PERFECT = the core engineering hypothesis of Componentization has now been machine-verified.**

What genuinely needs to be closed out now is **the domain of applicability of "Component owns identity" along the F0 dimension**, rather than continuing to prove component replacement.

If you give me `pcf7_out.json` and `pcf7_component_replace.py`, my next step can be to directly check **whether 220 Hz should be attributed to geometry path ⑥, the renderer, or the `env_formants` acceptance layer**, and on that basis give you the hard threshold for whether P3 unlocks.


This `pcf7_out.json` nails the conclusion down further. **I will correct one judgment from the previous message: G4 should not now be written as "P2 overall PASS" without qualification; the correct wording is `G4 isolation PASS PERFECT`, and P2's positive-control / "a actually replaced" sub-gate did not pass across the board.**

## 1. P2's Core Conclusion Holds, and It Is Strong

The most important thing is:

```text
/a/ replacement
        ↓
/i/ : ΔF1 = 0, mel L1 = 0
/u/ : ΔF1 = 0, mel L1 = 0
        ↓
bit-identical
```

and it covers:

* F0 = 120 / 220 / 300 / 385
* α = 0 / 0.1

This means **the component dependency/isolation contract has been machine-verified**.

What is especially important is 220 Hz:

> Even though the baseline itself already exhibits `/a i u/` identity collapse, replacing `/a/` still did not change `/i/` or `/u/`.

So 220 Hz is **not caused by component cross-talk**.

This is more valuable than simply passing G4 at normal F0 values.

---

# 2. But There Is a Very Important Detail Here: The Definition of `a_moved` Is Not the Same Thing as G4 Isolation

Your JSON already distinguishes this very well itself:

```text
a_moved_on_mel = true
a_moved_on_F1_count = 3
G4_isolation_PASS = true
```

This should be preserved.

Because the result of `/a/` replacement is:

| F0 | α=0 ΔF1 | α=0.1 ΔF1 | mel Δ |
| --: | ------: | --------: | --------: |
| 120 | 117 | 113 | 0.34–0.38 |
| 220 | 18 | 14 | 0.33–0.37 |
| 300 | 88 | 2 | 1.06–1.18 |
| 385 | 1 | 3 | 0.33–0.37 |

so:

**F1 movement is not a reliable replacement detector.**

But mel Δ is clearly non-zero under all conditions, which shows that the replacement really did occur.

Therefore a principle should be formally frozen here:

> **The positive control for Component replacement cannot rely on the single metric of F1 peak movement.**

This is entirely consistent with the `env_formants` / peak-detector problem exposed in A5.

---

# 3. The Nature of 220 Hz Is Now Clearer Than Before

At 220 Hz:

```text
baseline α=0:
i = 338
a = 322
u = 328

replacement:
i = 338
a = 340
u = 328
```

α=0.1:

```text
baseline:
i = 338
a = 326
u = 340

replacement:
i = 338
a = 340
u = 340
```

A very valuable phenomenon appears here:

### `/i/` and `/u/` do not move at all, but `/a/` can be changed by replacement.

That is to say:

```text
Component routing
      ↓
correct
      ↓
/a/ component
      ↓
replacement signal
      ↓
renderer/output
      ↓
still compressed/aggregated by the 220-Hz register path
```

Therefore there is now **no evidence supporting "the componentization architecture is wrong"**.

It looks more like:

> **220 Hz is a register-specific identity collapse in the realization/measurement chain.**

---

# 4. Next Step: I Would Shrink the "220 Hz Root-Cause Probe" Further

It is not advisable to modify geometry immediately, nor to train anything.

What should be done is a **P1.1 Register Localization Probe**.

There is only one goal:

> Find where the 220 Hz identity collapse first appears.

### Everything Must Be Held Constant

* the same `/a i u/` geometry
* the same F0
* the same α=0
* the same renderer
* the same `env_formants`
* no retrain
* no threshold tuning

Then measure each layer separately:

```text
Geometry
   ↓
Physics / waveguide observable
   ↓
Renderer / waveform
   ↓
env_formants
```

Record at least:

```text
F1_phys
F1_render
F1_env
```

for:

```text
F0 = 120, 220, 300, 385
vowel = a, i, u
```

into one and the same matrix.

---

# 5. The Decision Criteria Are Very Simple

### Case A — physics already fails at 220 Hz

If:

```text
physics @220:
a ≈ i ≈ u
```

then the problem lies in:

> **The F0-dependent geometry / register path ⑥**

Only then is it worth entering a geometry/control investigation.

---

### Case B — physics is fine, but the renderer collapses

For example:

```text
physics @220:
a > i,u

renderer @220:
a ≈ i ≈ u
```

then:

> **Do not touch geometry.**

Renderer / NSF conditioning / register-dependent realization should be investigated.

---

### Case C — both physics and renderer are fine, only env_formants fails

Then:

> **Do not change the model.**

This is a register-specific failure of the acceptance instrumentation.

This further reinforces A5's conclusion:

```text
optimization proxy
        ≠
physical observable
        ≠
acceptance estimator
```

---

# 6. I Still Do Not Recommend Fully Unlocking P3

Special attention is needed here to your JSON:

```text
P3_personalization = LOCKED_until_P2
```

P2's **G4 isolation has now PASSed**, so if the only meaning of this lock is:

> "Component replacement isolation must be proven first"

then that condition is met and it can be released.

But if P3's entry condition is:

> "The Component Identity Contract passes completely"

then it still cannot be unlocked, because:

```text
P1 = FAIL @220
```

I suggest changing the status to something more precise:

```text
P3_personalization:
    GUARDED-PILOT-ELIGIBLE
    but NOT production-unlocked
```

That is, one may run:

```text
1 speaker
× /a i u/
× F0 = {120,300,385}
× α = {0,0.1}
× IG-3 mandatory
× 220 Hz excluded
```

but one cannot use this pilot to claim:

> Personalization has passed the Component Identity Contract.

---

# 7. How I Would Freeze the Current Architecture Status

```text
P0 / D0-D2
        CLOSED

P1 Component Identity Contract
        CONDITIONAL FAIL
        └── one bounded hole: F0=220

P2 G4 Component Isolation
        PASS PERFECT
        └── /i/, /u/ bit-identical under /a/ replacement

P2 Positive Control
        PASS on mel
        └── F1 movement is NOT a valid universal detector

P3 Personalization
        GUARDED PILOT ELIGIBLE
        └── 220 Hz excluded
        └── IG-3 mandatory

P4 Continuous Speech
        LOCKED

P5 / D3 peak-aware loss
        DEFERRED
```

## The Single Most Important Sentence

It is now possible to completely separate **"does Componentization hold"** from **"does 220 Hz identity hold"**:

> **Componentization: the core isolation promise has PASSed PERFECTLY.**

> **Identity contract: there is still one clearly identifiable, localizable F0=220 Hz hole.**

So what comes next is **not to keep proving componentization**, but to run a minimal **220-Hz register-path localization**.

If this probe ultimately shows that the physics layer is already collapsed at 220 Hz, then the next step is to investigate the **geometry/control path ⑥** you mentioned; if the physics layer still preserves `/a/` identity, geometry should be left alone and the renderer/acceptance chain investigated directly.



After reading the code, one **key judgment about G4 from the previous message must be corrected**: with this implementation, `G4 isolation PASS PERFECT` does hold, but it is **not a complete `P2 replacement gate PASS`**. More importantly, the code contains a gate-definition problem that can be improved directly.

## Conclusion First

I would set the current status as:

```text
P1 F0 Identity Contract       FAIL @220
P2 G4 Isolation               PASS
P2 Replacement Positive Ctrl  PASS on mel, FAIL on F1 at 220/300/385
Componentization              PASS on isolation property
P3                           should not auto-unlock because "P2 overall PASS"
```

And from the code, **220 Hz has no need to have geometry path ⑥ changed immediately**. The first step should still be register-path localization, but there is something more worth fixing first:

> **P2's `/a/ must move` gate should not use `|ΔF1| ≥ 40 Hz` as a hard threshold.**

Your own results already prove that this gate falsely rejects real replacements.

---

# 1. The Code Implementation of G4 Isolation Is Clean

The core logic:

```python
if v == "a":
    ok = dF1 >= MOVE_F1_MIN
else:
    ok = (dF1 <= ISO_F1_TOL) and (mel_d <= ISO_MEL_TOL)
```

For `/i/` and `/u/`:

```python
dF1 <= 50 Hz
AND
mel_L1 <= 0.08
```

This isolation contract is very clear.

The actual results are even stronger:

```text
/i/:
ΔF1 = 0
mel L1 = 0

/u/:
ΔF1 = 0
mel L1 = 0
```

And this is not "a very small error", it is:

> **No change whatsoever.**

Because `comp_rep` only modifies:

```python
comp_rep["a"] = np.asarray(a44_lib["e"], dtype=np.float32)
```

The component inputs for `/i/` and `/u/` do not change at all.

So what G4 verifies is very clear:

> **Replacing the `/a/` component does not contaminate the realization of the other components.**

This evidence can be CLOSED.

---

# 2. But the Positive-Control Gate Design for `/a/` Does Have a Problem

This is the place most worth modifying in the code:

```python
MOVE_F1_MIN = 40.0
```

then:

```python
ok = dF1 >= MOVE_F1_MIN
```

Result:

```text
F0=120: 117 Hz  PASS
F0=220: 18 Hz   FAIL
F0=300: 88 Hz   PASS
F0=385: 1 Hz    FAIL
```

But at the same time:

```text
mel Δ =

120: 0.34–0.38
220: 0.33–0.37
300: 1.06–1.18
385: 0.33–0.37
```

That is to say, **the replacement produced a clear mel-level change at every F0**.

Therefore:

```text
F1 peak movement
       ≠
component replacement occurred
```

This is the same evidence chain as the peak-detector problem you exposed earlier in A5.

So I do not recommend keeping `/a/`'s `MOVE_F1_MIN=40` as a production gate.

---

# 3. There Is an Even Deeper Issue: What P2 Currently Compares Is Actually the "Final Renderer Output"

Your pipeline is:

```text
component geometry
       ↓
render_kl_y16()
       ↓
physical mel
       ↓
mel_neural_for()
       ↓
α blend
       ↓
NSF
       ↓
waveform
       ↓
env_formants()
       ↓
F1
```

So `/a/` replacement:

```text
geo-lib a
   ↓
geo-lib e
```

eventually has to pass through:

```text
physics → neural residual → NSF → env_formants
```

which means:

**"The component was replaced" and "F1 ultimately moved by ≥40 Hz" are two different events.**

The former is an input-side fact.

The latter is an output-side consequence.

Any realization layer in between may compress, alter, or hide F1.

Therefore:

```text
Component replacement
```

should not be defined as:

```text
final F1 must move ≥40 Hz
```

otherwise you have in fact wrongly added:

> "The renderer must display component replacement as F1 movement"

into the componentization contract.

---

# 4. I Suggest Splitting G4 Into Two Gates

This is the most worthwhile architectural improvement in this code.

## G4-A: Isolation Gate

This part is already good:

```text
replace A only

/i/:
ΔF1 ≤ 50
AND mel L1 ≤ 0.08

/u/:
ΔF1 ≤ 50
AND mel L1 ≤ 0.08
```

Actual:

```text
ΔF1 = 0
mel L1 = 0
```

so:

**G4-A PASS PERFECT / CLOSED**

---

## G4-B: Positive-Control Gate

Do not require:

```text
ΔF1 ≥ 40
```

Change it to verify:

> That the replacement input/output actually differs.

The simplest option is to use the mel difference you already computed:

```python
MOVE_MEL_MIN = ...
```

then:

```python
if v == "a":
    ok = mel_d >= MOVE_MEL_MIN
```

Of course this threshold cannot be picked arbitrarily from this single experiment.

The more rigorous approach is:

```text
reference:
same component → same renderer → expected numerical tolerance

positive control:
a → e

measure:
mel L1 / waveform L1 / geometry L1
```

where **the geometry difference is the strongest positive control**, because the replacement happens at the geometry layer.

For example:

```python
geom_d = np.mean(np.abs(comp_base["a"] - comp_rep["a"]))
```

which should be naturally > 0.

And then take:

```text
geometry difference
      ↓
mel difference
      ↓
waveform difference
```

as realization evidence, rather than forcing F1 movement.

---

# 5. G4's Causal Structure Will Then Be Very Clean

It can ultimately be frozen as:

```text
                 Component Replacement
                         │
                         ▼
              A component actually changed
                         │
                         ▼
                 realization changes
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
         /i/, /u/ unchanged       /a/ changed
              │                     │
              ▼                     ▼
         ISOLATION PASS        POSITIVE CONTROL
```

rather than:

```text
/a/ replacement
      ↓
F1 must move 40 Hz
      ↓
otherwise componentization FAIL
```

The latter mixes renderer/measurement limitations into the component contract.

---

# 6. 220 Hz Becomes More Valuable Because of This

Because you can now see clearly:

```text
220 Hz baseline:
a 322
i 338
u 328

220 Hz replacement:
a 340
i 338
u 328
```

This in fact already tells us:

**The replacement signal reached the final F1 measurement, and `/i/` `/u/` did not move.**

So 220 Hz is not:

> `/a/` component cannot be replaced

but rather:

> **In this register, the renderer/measurement chain is very weak at F1 separation for different vowel geometries.**

These two are completely different.

---

# 7. One More Code-Level Detail Worth Noting

You now have:

```python
def render_all(comp, tag, alphas, f0s):
```

which for both baseline and replacement re-does:

```python
mp = mel_phys_for(...)
mn = mel_neural_for(...)
```

then:

```python
mel = mp + alpha * (mn - mp)
```

This is reasonable.

And because of:

```python
model.eval()
torch.no_grad()
```

as well as the explicit separation of component inputs, P2's isolation evidence is quite clean.

Especially for `/i/` and `/u/`:

```text
mel L1 = 0.0
```

shows that this is not "the random seed happening to be very close", but that they literally went through the exact same numerical path.

I would preserve this point.

---

# 8. So Do Not Change the Component Architecture Now

The current evidence does not support:

```text
The Component architecture is broken
```

and instead supports:

```text
Component routing / isolation = correct

Identity realization:
    120 PASS
    220 FAIL
    300 PASS
    385 PASS
```

Therefore the next experiment is still the **220-Hz localization probe** I proposed in my previous message.

But I would make the probe stricter:

```text
F0 = 220
α = 0

/a i u/

① geometry
② physical waveguide
③ physical mel
④ NSF waveform
⑤ env_formants F1
```

and then take the same set for:

```text
F0 = 120
```

as a control.

The goal is not to train, but to find:

> **The layer at which identity separation first disappears.**

---

# 9. P3's Status Can Also Be Made More Precise

The code currently has:

```python
"P3_personalization": "LOCKED_until_P2"
```

That statement is no longer precise enough, because P2 has two different questions:

```text
G4 isolation       PASS
positive control   F1-based FAIL at some F0
P1 identity        FAIL @220
```

Recommended change to:

```text
P3_personalization:
    GUARDED_PILOT_ELIGIBLE
    production unlock: NO
    F0=220: excluded
    IG-3: mandatory
```

This avoids re-treating an already-solved engineering problem as a blocker.

---

## Final Verdict

Here is the review I would formally give this code / these results:

| Item | Verdict |
| --------------------------------- | --------------------------- |
| P1 F0 identity | **FAIL @220** |
| P2 `/i/u` isolation | **PASS PERFECT** |
| `/a/` replacement actually occurs | **PASS on mel** |
| `/a/` F1 ≥40 Hz positive control | **Over-strict design / FAIL at 220, 385** |
| Componentization core promise | **PASS / CLOSED** |
| 220 Hz root cause | **Not yet localized** |
| P3 production unlock | **NO** |
| P3 guarded pilot | **Can be considered for opening, 220 excluded** |
| D3 | **Continue to DEFER** |

**So what is most worth changing now is not the model, but the definition of the G4 gate: completely separate "component replacement occurred" from "F1 peak moved".**

Then run a **220 Hz three-layer/four-layer localization**. If the physics layer has already collapsed, then proceed to path ⑥; if the physics layer preserves separation, do not touch geometry.