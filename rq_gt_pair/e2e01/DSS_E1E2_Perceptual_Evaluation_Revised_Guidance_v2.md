Recommended as the **official Revised Guidance Document v2**. It incorporates third-party feedback while holding back several issues that would easily cause experiments to keep ballooning: **not treating a floor effect as a negative conclusion, not pre-setting hard thresholds for the perturbation ladder, not treating N≥5 as a sufficient condition for "proving no difference", while retaining G2 as a stimulus-integrity gate.**

---

# DSS E1/E2 Perceptual Evaluation Revised Guidance Document v2

## 1. Purpose of This Document

This document specifies the principles for experiment design, execution, and adjudication after DSS currently shifts from **JUI/DVI local residual localization** to **E1/E2 perceptual verification**.

The core goal is not to keep localizing `/di/ → /ba/` without limit, but to answer, in order:

1. **Is there a product-level perceptual problem in the complete utterance?**
2. If there is one, or it cannot be ruled out, **is there a reproducible local perceptual residual in `/di/`, `/da/`?**
3. Only after a stable local residual has been confirmed should we study:

   * realization layer
   * acoustic dimensions
   * coupled deviations
   * perceptual tolerance
   * Neural Renderer

---

# 2. Current Evidence Status

Current evidence allows retaining:

> `/di/ → /ba/` is an exploratory perceptual residual that holds across conditions with a certain degree of reproducibility.

But the following conclusions are **all unproven**:

* the `/di/` residual is the main cause of DSS's current product problem;
* the residual comes from F1;
* the residual comes from F2;
* the residual comes from F0;
* the residual comes from the GeometryAdapter;
* the residual comes from the waveform renderer;
* the residual can be fixed by a Neural Renderer.

DVI currently remains:

> `UNLOCALIZED_RESIDUAL`

Therefore one must not jump directly from the existing JUI/DVI to concrete acoustic attribution.

---

# 3. General Principle

The entire experimental route must follow:

> **Perception → Residual → Localization → Realization**

Not:

> Physics metric → assume defect → design experiment to confirm it.

Listeners are responsible for:

> **Reporting perception.**

Experiment designers are responsible for:

> **Interpreting perceptual results and performing causal localization.**

Formal principle:

> **Listener reports percepts; experimenters infer causes.**

---

# 4. Three Experiment Levels

All subsequent tests must explicitly belong to one of the following.

| Level       | Question to answer                              | Primary task                                       |
| ----------- | ----------------------------------------------- | -------------------------------------------------- |
| Sentence    | Does the complete sound meet product-level requirements? | reference comparison / naturalness                 |
| Phoneme     | Are `/di/` and `/da/` clear and distinguishable? | local A/B + ABX                                    |
| Realization | What produces the difference?                   | controlled perturbation + acoustic analysis        |

A single rating must not be made to carry the tasks of all three levels at once.

---

# 5. E1: Sentence-Level Evaluation

## 5.1 The single primary question of E1

> **Does the current DSS utterance realization have a product-level perceptual problem?**

E1 is not responsible for judging:

* whether `/di/` is clear;
* whether `/da/` is clear;
* whether F1/F2/F0 are correct;
* which renderer component is at fault.

---

## 5.2 E1 target matrix

Continue to use:

* 15 targets
* 5 known-residual
* 5 normal
* 5 mixed

Per category:

* 2 word
* 2 phrase
* 1 sentence

No post-hoc substitution is allowed.

---

# 6. Known-Residual Sampling Rule

Adopt the rule validated by corpus measurement:

> **R1: There exists at least one literal `d+i` adjacent phoneme pair.**

Sampling frame:

> `data02_out ∪ data02_out_ext`

Maintain:

> `2 word + 2 phrase + 1 sentence`

R1 is:

> **an operational target-selection rule**

Not:

> **proof of a perceptual residual**

Therefore:

> "R1 target" ≠ "a `/di/` perceptual defect has been proven".

---

# 7. Target Selection Must Be Fully Deterministic

Forbidden:

* post-hoc substitution
* picking samples based on listening results
* changing categories based on predicted results
* redefining residual to get a better balance

If a category cannot satisfy the pre-registered rule:

> `GATE_FAIL`

then stop construction; swapping in samples on the fly is not allowed.

---

# 8. Frozen Rendering Path

E1 must use the frozen B-b train-free utterance chain:

```text
score_interpreter
    ↓
schedule_19
    ↓
up44 / GeometryAdapter 19→44
    ↓
render_transition_16k family
```

F0:

> `note_midi → Hz`

used only as an f0 argument.

No new renderer, no new acoustic correction, and no new neural component may be introduced in the E1 builder.

---

# 9. G2: Stimulus Integrity Gate

G2 is retained, but its nature must be understood correctly.

G2 is **not a perceptual PASS/FAIL gate**.

It is:

> **a stimulus-construction / provenance integrity gate**

Requirement:

> The builder's `f0=200` render must be SHA-16 identical to the canonical `render_transition_16k` on 3 probes.

Purpose:

> To prove that the builder has not introduced a hidden path fork.

---

## 9.1 G2 failure recovery

If:

> `G2 FAIL`

then:

```text
stop stimulus construction
        ↓
compare builder with canonical renderer
        ↓
locate path / parameter mismatch
        ↓
fix the builder
        ↓
re-run G2
        ↓
G2 PASS
        ↓
continue E1
```

G2 FAIL does not mean:

> DSS perceptual FAIL.

Nor is it allowed to change the experimental hypothesis because of a G2 failure.

---

# 10. Natural Reference

Use the prescribed natural reference.

Maintain:

* same singer
* 16 kHz
* bandwidth parity
* RMS matching

But it is mandatory to distinguish:

> **reference similarity**

from:

> **naturalness**

The two are not the same metric.

---

# 11. E1 Listener Questions

Recommended as two independent questions.

### Q1 — Reference similarity

> **Which sample is closer to the reference?**

### Q2 — Naturalness / acceptability

> **How natural and acceptable does this sample sound?**

---

# 12. E1 Listener Instruction

In the sentence-level round:

> **Focus only on the overall naturalness and overall similarity of the complete utterance. Do not try to diagnose individual phonemes or acoustic causes.**

It is forbidden to ask listeners to judge simultaneously:

* sentence naturalness
* `/di/` clarity
* F1/F2
* renderer cause

---

# 13. E1 Validity

Continue to use:

* completeness
* attestation
* sentinel trials

But:

> **identity-classification catches are forbidden.**

The role of sentinels is:

> attention / response compliance

Not:

> making the listener perform phoneme identity attribution.

---

# 14. E1 First Checks "Does the Measurement Have Resolution"

This is E1's most important new adjudication layer.

One must not go directly:

$$
score \rightarrow verdict
$$

Instead it must be:

$$
\text{measurement adequacy}
\rightarrow
\text{score interpretation}
$$

Check at least:

* floor effect
* ceiling effect
* response variance
* listener consistency
* sentinel validity
* usable rating range

---

# 15. Handling Floor / Ceiling

If ratings are highly concentrated at:

> `1`

or:

> `5`

then first conclude:

> **task resolution inadequate**

Not directly:

> residual absent

nor:

> residual severe.

---

# 16. E1 Three-Case Adjudication

## Case A

Premise:

> measurement resolution adequate

and:

> residual-containing targets are clearly worse than normal targets.

Then:

> `E2E1_CASE_A`

Meaning:

> the residual has product-level relevance.

Only in this case is it allowed to re-enter targeted localization.

---

## Case B

Premise:

> measurement resolution adequate

and:

> residual ≈ normal

Then:

> `E2E1_CASE_B`

Meaning:

> the current residual shows no clear product-level impact.

Action:

> **Stop local optimization / localization of this residual.**

---

## Case C

If:

> measurement resolution inadequate

especially with a clear floor effect:

> `E2E1_CASE_C`

Meaning:

> **Sentence-level task unable to differentiate the relevant effect.**

Not:

> the residual is fine.

And not:

> DSS has been proven to fail overall.

---

# 17. Follow-up Actions for E1 Case C

**Do not simply repeat the same sentence MOS.**

Nor automatically expand:

* D8
* D9
* D10
* more F1/F2 localization

Instead:

> **Move to local phoneme perceptual verification.**

---

# 18. Local Phoneme Evaluation

Purpose:

> To determine whether `/di/` and `/da/` have a reproducible phoneme-level perceptual residual.

Use at least:

1. Local A/B
2. ABX

The two cannot substitute for each other.

---

# 19. Local A/B

Use **minimal necessary context**, rather than simply cutting out an extremely short phoneme.

Recommended:

```text
preceding context
       ↓
 target /di/ or /da/
       ↓
following context
```

Control:

* singer / timbre
* melody
* F0 framework
* surrounding phonemes
* duration
* energy
* context
* recording conditions

---

# 20. Local A/B Listener Instruction

> **Focus only on the clarity and identity of the target /di/ or /da/. Do not judge the overall sentence unless it prevents you from hearing the target.**

Do not ask:

> "Which sentence is more natural?"

Because that would mix sentence-level quality back into the phoneme-level measurement.

---

# 21. ABX

Definition:

```text
A = controlled /di/
B = controlled /da/
X = test token
```

Question:

> **Does X sound more like A (/di/) or B (/da/)?**

ABX measures:

$$
\text{phoneme discriminability}
$$

Not overall preference.

---

# 22. Why A/B + ABX Are Both Needed

### A/B

Measures:

> Which realization is clearer / easier to hear?

### ABX

Measures:

> Can the listener reliably distinguish `/di/` from `/da/`?

Possible outcomes:

### Case 1

A clear preference in A/B, but ABX is normal.

May mean:

> a quality difference, not identity confusion.

### Case 2

ABX is clearly biased toward the wrong category.

This is stronger evidence of:

> a genuine identity residual

### Case 3

Neither is stable.

Then:

> the residual has not been established.

---

# 23. "Stable Residual" Does Not Use a Single Fixed p-value Gate

Do not pre-specify now:

> `d > 0.5`

or:

> `p < 0.05`

as the sole condition for entering perturbation.

Instead synthesize:

1. **direction consistency**
2. **above-chance discrimination**
3. **effect magnitude**
4. **confidence interval**
5. **cross-listener consistency**
6. **replication / repeated evidence**

Formal language:

> **A local residual may be considered stable only when its direction, magnitude, and reproducibility are sufficiently consistent to support a causal follow-up.**

---

# 24. Number of Listeners

Exploratory local test:

> **N ≥ 5 listeners**

can serve as the minimum exploratory scale.

But:

> N=5 ≠ proving "no difference".

To formally establish absence / equivalence, you need:

* a larger panel
* confidence intervals
* a predefined equivalence margin
* power analysis when necessary

Therefore, currently:

> **N≥5 = exploratory lower bound**

Not:

> **formal absence proof**

---

# 25. If A/B and ABX Disagree

Do not force them into a single verdict.

For example:

> A/B shows a preference, but ABX is near chance.

Record it as:

> **preference without demonstrated identity confusion**

Conversely:

> ABX shows misclassification, but the A/B preference is very weak.

Record it as:

> **identity residual without strong quality preference**

Only when both plus replication support it should it be escalated to a strong residual.

---

# 26. Perturbation Ladder

Enter only after the local test has confirmed a stable perceptual residual.

Purpose:

> To measure the sensitivity of one variable or a combination of variables to perception.

For example:

$$
\Delta x =
[-a,-b,0,+b,+a]
$$

But:

> `a` / `b` must not be interpreted as an a priori "physical safety margin".

The real goal is to estimate:

$$
P(\text{acceptable}\mid\Delta x,\text{context})
$$

---

# 27. Do Not Pre-Specify Physics Tolerance

It must be maintained that:

> **Physics does not define the perceptual tolerance band.**

The Physics Core provides:

> a physically meaningful target state

Not:

> a perceptual tolerance threshold.

Perception experiments work backward to derive:

$$
\text{acceptable region}
$$

---

# 28. Neural Renderer Stage

If a Neural Renderer is pursued in the future:

First measure the actual deviation:

$$
\Delta_{\mathrm{NR}}
=
(\Delta F0,\Delta F1,\Delta F2,\Delta E,\Delta t,\ldots)
$$

These deviations must not be treated directly as physics violations.

It must be tested:

> **Does the actual neural deviation remain perceptually acceptable?**

---

# 29. Real Neural Deviation Replay

When necessary, replay the deviation actually produced by the Neural Renderer into controlled rendering.

This distinguishes:

> "what the Neural Renderer actually changed"

from:

> "whether humans can actually hear those changes / whether they actually affect identity".

---

# 30. Coupled Deviations

It is not enough to test only:

```text
ΔF1
```

One should also consider:

```text
ΔF0 + ΔF1
ΔF1 + Δduration
ΔF1 + Δenergy
...
```

Because the actual changes of the Neural Renderer may be:

> nonlinear + coupled

What is ultimately obtained is not a set of independent ±thresholds, but:

> **a context-dependent perceptual tolerance region**

---

# 31. The True Definition of E2

E2 should not be simply understood as:

> "keep investigating sentence realization."

E2 is currently defined as:

> **Local perceptual verification → conditional realization diagnosis**

That is:

```text
E1 floor
  ↓
local A/B + ABX
  ↓
stable residual?
  ├── NO → stop residual branch
  └── YES
        ↓
controlled perturbation
        ↓
realization diagnosis
```

---

# 32. Renderer Freeze Principle

Until the above evidence is formed:

> **Renderer remains FROZEN.**

It is forbidden to directly modify the renderer because of:

* JUI residual
* DVI residual
* E1 floor effect

In particular, it is forbidden:

> to perform local optimization just to turn JUI `3/4 → 4/4`.

---

# 33. The Only Condition for Re-Entering Localization

Localization may be reopened only in the following cases:

> **E1 Case A, or a local test establishing a stable, reproducible, and product-relevant phoneme-level residual.**

Otherwise:

> do not add D8/D9/D10.

The existing D1–D7 are retained as:

> **a terminal localization ledger**

for evidence traceability, not for continued expansion.

---

# 34. Difference Between G2 and Perceptual Gates

It must be explicit:

| Gate          | Type                        | Meaning                                        |
| ------------- | --------------------------- | ---------------------------------------------- |
| G2            | machine integrity           | whether the builder matches the frozen renderer |
| sentinel      | attention validity          | whether the listener completed as instructed    |
| E1 Case A/B/C | perceptual routing          | determines the next research direction          |
| ABX/A-B       | local perceptual evidence   | judging the phoneme residual                    |
| perturbation  | causal follow-up            | judging acoustic sensitivity                    |

Therefore:

> **G2 FAIL ≠ perceptual FAIL.**

---

# 35. Recommended Execution Order

Final, strictly in order:

```text
E1-0  Validate preregistration
   ↓
E1-1  Select 15 targets under R1
   ↓
E1-2  Run G2
   ↓
E1-3  Build/render stimulus package
   ↓
E1-4  Run machine gates
   ↓
E1-5  Sentence listening
   ↓
E1-6  Check measurement adequacy
   ↓
      ┌───────────────┐
      │               │
 adequate          inadequate
      │               │
      ↓               ↓
 Case A/B          Case C
      │               │
      │               ↓
      │         Local A/B + ABX
      │               │
      │          stable residual?
      │          /            \
      │        no              yes
      │        ↓                ↓
      │       STOP       Perturbation /
      │                   localization
      │
      ↓
Case A → targeted localization
Case B → stop
```

---

# 36. Document and Execution Layering

Recommended to formally produce two documents.

### A. Normative Design Record

Retains:

* principles
* assumptions
* decision logic
* forbidden interpretations
* statistical caveats
* What/How architecture

### B. Execution Checklist

Testers only need to execute:

1. R1 selection
2. G2
3. stimulus construction
4. machine validation
5. E1 listening
6. floor/ceiling check
7. Case A/B/C
8. if Case C → local A/B + ABX
9. enter perturbation only with a stable residual

This prevents the full theoretical document from becoming so long that it hampers actual execution.

---

# 37. Current Formal Status

| Item                | Status                                        |
| ------------------- | --------------------------------------------- |
| JUI `/di/→/ba/`     | exploratory reproducible residual             |
| DVI localization    | `UNLOCALIZED_RESIDUAL`                        |
| E1 sentence test    | floor-limited / locally inconclusive          |
| `/di/` residual     | unresolved                                    |
| `/da/` comparison   | requires controlled local testing             |
| R0                  | rejected as operational corpus rule           |
| R1                  | adopted                                       |
| Renderer            | FROZEN                                        |
| G2                  | stimulus-integrity gate                       |
| D1–D7               | terminal ledger                               |
| D8/D9+              | closed unless evidence reopens localization   |
| Local A/B           | required if E1 is floor-limited               |
| ABX                 | required if phoneme identity is questioned    |
| Perturbation ladder | conditional                                   |
| Neural Renderer     | not yet implemented                           |

---

# 38. Final Adjudication Principles

The whole system ultimately follows four principles:

### Principle 1

> **Unable to differentiate ≠ no issue found.**

### Principle 2

> **Listener reports percepts; experimenters infer causes.**

### Principle 3

> **No causal localization without a reproducible perceptual residual.**

### Principle 4

> **No renderer modification merely to improve an isolated diagnostic score.**

---

## One-Sentence Summary

> **First determine whether the complete sentence has a measurable product-level problem; if the measurement itself cannot answer because of a floor effect, step down to the controlled local perceptual level of `/di/`/`/da/`; only after the local residual has been stably and reproducibly established is one allowed to enter perturbation, realization, and acoustic localization. The Physics Core retains its central role in DSS, and the freedom of the Neural Renderer is ultimately determined by perceptual experiments rather than preset physical thresholds.**
