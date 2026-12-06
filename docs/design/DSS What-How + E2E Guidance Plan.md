DSS should now shift from “continuously fixing every local perceptual residual” to a clearer What / How + E2E validation path.

The core point is not to decide immediately to “add a neural model,” but to use an E2E experiment to answer an architectural question:

Has the DSS Physics Core already determined “what the sound is” correctly enough, with the only remaining gap being the ability to turn that correct state into a natural waveform?

DSS What / How + E2E Guidance Plan

Redefine the architectural target

For now, define DSS’s ultimate goal as:

                    DSS
                     │
          ┌──────────┴──────────┐
          │                     │
     Physics Core          Neural Renderer
          │                     │
        WHAT                   HOW
          │                     │
          └──────────┬──────────┘
                     ↓
                  waveform
                     ↓
               E2E perceptual
                  quality

What: Physics Core

Responsible for determining:

geometry
F0
resonance
F1/F2/F3
source/filter structure
energy / loudness trajectory
phoneme / gesture timing
stability / passivity
interpretable acoustic state

It answers:

“What should this sound be in physical/acoustic terms?”

How: Neural Renderer

If a neural renderer ultimately proves necessary, it is responsible for:

phase continuity
harmonic fine structure
aperiodicity
glottal micro-variation
spectral micro-texture
transient detail
fine coarticulation
waveform continuity
high-frequency / micro-level naturalness

It answers:

“How can this acoustic state be realized as a natural-sounding waveform?”

But there must be a strict authority boundary:

Neural Renderer
    May change:
        waveform microstructure
        texture
        phase/detail
        naturalness

    Must not freely change:
        F0
        F1/F2 identity
        timing
        geometry-derived structure
        phoneme identity

Otherwise it will gradually become just another neural vocoder / DDSP-SVC-style pipeline.

Do not rush to add a Neural Renderer

This is the most important execution principle.

The current evidence is only:

JUI
 ↓
/di/ → /ba/ residual detected
 ↓
DVI
 ↓
No single F1/F2 explanation found
 ↓
UNLOCALIZED_RESIDUAL

This does not directly imply:

“The Physics Core is insufficient; a neural renderer is needed.”

It only indicates:

The current isolated perceptual residual has not yet been localized.

Therefore, the next step is not to train a neural model, but first to run:

E2E Rendering Evaluation

The true purpose of E2E

E2E is not another L6.

It answers only one engineering question:

Does the local residual actually propagate into full words, short phrases, and final rendering quality?

This is critical, because there are three very different possibilities:

A
Isolated phoneme problematic
        ↓
Full sentence also clearly poor
        ↓
Genuine product defect

B
Isolated phoneme problematic
        ↓
Largely disappears in continuous context
        ↓
Local diagnostic residual

C
Isolated phoneme problematic
        ↓
Full sentence still sounds good
        ↓
No fix required

Only case A justifies extensive further engineering localization.

Phase 1 E2E: keep it simple

For the first version, use only 15 full targets:
Category   Count   Purpose
Known residual   5   Check whether /di/-type issues enter continuous context

Normal samples   5   Baseline

Mixed samples   5   Check whether local issues contaminate full rendering

Sample hierarchy:

isolated
   ↓
word
   ↓
phrase
   ↓
sentence

Not every target needs to cover all levels.

The first E2E question should be AB preference

Keep it simple:

Reference
   ↓

Sample A
Sample B

Question:

Which is closer to the Reference?

Randomize A/B.

Where:

A/B = Natural / DSS

Order fully randomized.

The second question should assess overall acceptability

Add a simple rating:

As the target word/phrase, does this DSS rendering sound overall correct and natural?

For example:

1 = Clearly wrong
2 = Noticeable problems
3 = Mostly acceptable
4 = Good
5 = Very good

But one principle applies:

Do not establish complex PASS/FAIL gates in the first round.

This is primarily diagnostic and architectural decision data.

The most important E2E comparison is not the “average score”

It is:

residual-containing vs normal

For example:

Normal samples
    similarity = 4.1

Residual samples
    similarity = 4.0

Then:

The JUI /di/→/ba/ residual likely did not cause clear end-to-end degradation.

In that case, stop.

Conversely:

Normal = 4.2
Residual = 2.8

That would be important:

The local residual has become a product-level issue.

Only then is it worth re-entering physical localization.

E2E should serve as an “architectural fork point”

Freeze the flow as:

                  JUI
                   │
                   ↓
             local residual
                   │
                   ↓
                  DVI
                   │
                   ↓
          UNLOCALIZED_RESIDUAL
                   │
                   ↓
              E2E test
                   │
        ┌──────────┴──────────┐
        ↓                     ↓
    E2E good               E2E bad
        │                     │
        ↓                     ↓
   Stop local               Diagnose
   optimization             real failure
        │                     │
        ↓                     ↓
   Renderer frozen       Physics / Neural
                         boundary investigation

If E2E is good: do not introduce a Neural Renderer

For example:

JUI:
di → ba residual

DVI:
unlocalized

E2E:
naturalness good
reference preference good
residual samples ≈ normal samples

Conclusion:

The current residual has not been shown to be product-relevant.

Then:

Do not modify the Physics Core.

Do not change the renderer merely to push JUI from 3/4 to 4/4.

This is an important stopping condition.

Only if E2E is clearly poor should Neural Renderer Feasibility begin

Do not immediately modify the Physics Core.

First run a highly informative A/B:

A = Current DSS waveform

B = Same DSS physical/acoustic state
    ↓
    neural renderer
    ↓
    waveform

Note:

B must use exactly the same Physics Core output.

This isolates the question.

This experiment directly reveals where the bottleneck lies

Case 1

Physics waveform       ❌
Neural render          ✅

And:

F0 preserved
F1/F2 preserved
timing preserved
identity preserved

This is the most ideal outcome.

Conclusion:

The Physics Core has largely solved WHAT; the main gap is HOW.

At that point, formally consider:

A Physics-Constrained Neural Renderer

Case 2

Physics waveform       ❌
Neural render          ❌

This indicates:

The acoustic state itself is not yet correct enough.

Then return to fixing:

geometry
F0
formants
source/filter
timing

Rather than masking the issue with a neural model.

Case 3

Physics waveform       ❌
Neural render          ✅

But with:

F1/F2 drift
F0 drift
identity drift

This is dangerous.

It means the neural model is:

Trading physical fidelity for better perceptual scores.

In that case, tighten constraints on the neural renderer rather than adopting it directly.

Neural Renderer acceptance must therefore be “dual-track”

Do not look at MOS alone.

Evaluate both:

Perceptual track

naturalness
reference preference
intelligibility
speaker/timbre similarity

Physical consistency track

ΔF0
ΔF1
ΔF2
spectral envelope deviation
timing deviation
energy deviation

Final requirement:

text{Perceptual Quality} uparrow

while:

text{Physical Consistency} approx text{Physics Core}

Only this proves:

The Neural Renderer implements HOW, without re-deciding WHAT.

This defines the boundary with DDSP-SVC

Future architecture reviews can use this table directly:
Question   DSS
Who decides F0?   Physics

Who decides geometry?   Physics

Who decides F1/F2?   Physics

Who decides articulation?   Physics

Who decides waveform microstructure?   Neural

Can Neural change phoneme identity?   Not freely

Can Neural change formants?   Only under strict constraints

Can Neural override physics for naturalness?   No

Final evaluation criteria   E2E perceptual quality + physical consistency

This ensures that even with a strong neural renderer, DSS remains:

not “a neural synthesizer with some physics added,”

but rather:

“a controllable synthesis system in which the Physics Core defines the acoustic state and the Neural Renderer produces a high-naturalness waveform.”

Freeze the experimental roadmap into four phases

Phase E0 — Freeze current evidence

Retain:

JUI-01
DVI-02
UNLOCALIZED_RESIDUAL

Do not expand into D8/D9.

Phase E1 — E2E Rendering Evaluation

Test:

word
phrase
sentence

Core metrics:

reference preference
overall acceptability
residual vs normal

This is the current top-priority work.

Phase E2 — Neural Renderer Feasibility

Launch only if E1 shows a clear E2E quality gap:

Physics state
      ↓
neural renderer
      ↓
audio

Start with a proof-of-concept without changing the Physics Core.

Phase E3 — Physics-Constrained Renderer

Formally design only if E2 succeeds:

Physics Core
     ↓
Acoustic State
     ↓
Constrained Neural Renderer
     ↓
Waveform

Alongside:

perceptual gates
physical-consistency gates

Final decision criterion for DSS

Going forward, stop asking:

“Can DSS make every phoneme 100% correct in isolated tests?”

Instead ask three layered questions:

What

Did the Physics Core correctly produce the target acoustic state?

How

Does this acoustic state require a neural model to be naturally realized as a waveform?

End-to-End

Are the final full words/phrases already natural, intelligible, and close enough to the target?

The final decision tree is:

              Physics Core
                   │
              WHAT correct?
              /           \
            NO             YES
            │               │
        Fix Physics         │
                            ↓
                   E2E good enough?
                    /              \
                  YES               NO
                   │                 │
                STOP          Neural Feasibility
                                   │
                            Can Neural improve?
                             /              \
                           NO                YES
                           │                  │
                      Fix Physics        Add Neural
                                            │
                                    Physical constraints
                                            │
                                            ↓
                                         Final E2E

This roadmap is, in my view, the most prudent next phase for DSS.

Its greatest value is not “finally finding a way to make the sound better,” but reframing an increasingly messy problem into two falsifiable hypotheses:

H1: The Physics Core has already gotten WHAT right.
H2: The Neural Renderer can make HOW natural without breaking WHAT.

E2E is precisely the bridge for testing H1 and H2. This prevents falling back into the infinite loop of “find an isolated phoneme issue → design another test → localize another parameter → discover another problem.”

---

**The output of the Physics Core will inevitably be modified by the Neural Renderer, and it should be.**

I think this is correct, but we need to break “modification” down into two layers.

**If “modification” refers to the waveform microstructure level, it is not only inevitable but desirable.**

The acoustic state produced by the Physics Core is essentially a dimensionality-reduced representation: F0, formants, envelope, timing, and so on are all macro-level constraints. But real speech contains many elements that the physical model does not explicitly model—glottal micro-jitter, fine phase-continuity details, transient texture, and high-frequency aperiodic components. These are not “errors”; they are residuals the physical layer deliberately chooses not to represent. When the Neural Renderer fills them in, it is not tampering with WHAT; it is implementing HOW.

**But if the modification slips into the macro acoustic state, that becomes dangerous.**

A 5 Hz F0 drift, tens of Hz shifts in F1/F2, or phoneme boundaries being “smoothed away” by the neural network may look like mere naturalness improvements, but in essence the Neural Renderer is re-deciding WHAT. Once that happens, the Physics Core becomes an optional前置 module, and the interpretability advantage of the whole architecture will be gradually eroded.

So the key question may not be “whether to modify,” but **whether the level and magnitude of modification can be measured**.

The dual-track acceptance criterion you proposed earlier is essentially addressing this: while perceptual quality improves, physical consistency must remain within a certain tolerance band. That tolerance band itself may need to be determined experimentally—for example, how much ΔF0 counts as “acceptable fine-tuning” versus “identity drift.”

I’m curious: do you think this tolerance band should be defined by physical error thresholds, or inferred backward from perceptual experiments?

**Undoubtedly, it should be inferred from perceptual experiments. Physics itself does not know where the tolerance band lies; perception is the standard.**

Yes, that judgment is clean.

A physical model gives “correctness,” but what the human ear hears is “does it sound right.” There is no a priori mapping between the two—an F0 shift of 3 Hz may be completely imperceptible in some contexts, yet already alter the character of the sound in others. This boundary can only be calibrated through perceptual experiments.

This, in turn, makes your dual-track acceptance more meaningful: physical consistency metrics (ΔF0, ΔF1/F2, etc.) are not the end goal; they are **proxy variables**. What we really need to establish is the point at which perceptual quality begins to drop significantly once these proxies exceed a certain threshold. That threshold is the tolerance band.

This also suggests that the E2E experiment can be designed more cleverly: rather than only asking “Is A or B better,” we can deliberately create samples where physical parameters are modified to different degrees, and observe where the perceptual scores show an inflection point. In this way, the tolerance band is not arbitrarily chosen, but emerges from the data.

There is, however, a practical question: do you plan to calibrate it using synthetic samples (artificially perturbing F0/formants), or rely on the deviations naturally produced by the Neural Renderer during actual operation?

**These must be combined to infer the tolerance band.**

Yes, doing either in isolation has blind spots.

The problem with purely synthetic samples is that you are perturbing “clean parameters,” whereas the deviations actually produced by the Neural Renderer are often not uniform F0 drifts, but some form of coupled, nonlinear distortion. A tolerance band calibrated with artificial perturbations may not match reality.

But relying solely on the Neural Renderer’s natural operation also has issues: the resulting deviation distribution depends entirely on the current model’s capability. If the model has not yet converged, the inferred tolerance band may be too wide or too narrow, and you cannot systematically cover boundary cases.

Combining them allows synthetic samples to provide **systematic parameter scanning**, while the Neural Renderer provides **the true shape of the deviations**. With cross-validation between the two, the tolerance band can both cover boundary conditions and remain faithful to real behavior.

This also implies that the E2E experiments can be layered: first use synthetic samples to roughly locate the approximate position of the perceptual inflection point, then use the Neural Renderer’s actual outputs to calibrate and refine it. In that case, the Phase E2 proof-of-concept would not merely be about “whether the Neural Renderer works,” but would simultaneously begin accumulating tolerance-band data.

If this path succeeds, the architectural boundaries of DSS will no longer be rules written in a document, but constraints that emerge from experimentation.

---

Yes. I think this sentence truly closes the loop for this route:

> **The tolerance band is not manually prescribed; it is jointly inferred from systematic perturbation experiments, actual Neural Renderer deviations, and E2E perceptual results.**

And we should make one point even clearer: **do not treat “physical consistency” as an independent second objective; it should serve as an interpretable proxy for perceptual acceptability.**

---

## 1. What we should ultimately build is not a fixed threshold, but a “perceptual tolerance map”

For example, instead of simply stating:

> ΔF0 < 5 Hz is acceptable.

we should experimentally obtain something like:

```text
                 Perceptual impact
                    ↑
                    │
          Clearly unacceptable
                    │
                 ───┼────
                    │
           Noticeable but acceptable
                    │
                 ───┼────
                    │
              Largely imperceptible
                    │
                    └────────────→ Physical deviation
```

And this boundary will depend on context:

* F0 deviation
* F1/F2 deviation
* phoneme type
* syllable position
* pitch
* continuous context
* speaker / singer
* temporal position
* whether multiple parameters change simultaneously

So the final formulation may not be:

$$
|\Delta F_0| < T
$$

but rather:

$$
P(\text{perceptually acceptable}\mid
\Delta F_0,\Delta F_1,\Delta F_2,\Delta E,\Delta t,\ldots)
$$

That is what is truly valuable.

---

## 2. E2E should become the core of the entire calibration system

I would reorganize the whole experiment into three layers:

```text
                 Physical perturbation
                         │
              ┌──────────┴──────────┐
              ↓                     ↓
       Synthetic perturbation   Neural Renderer
              │                     │
              │               actual deviations
              │                     │
              └──────────┬──────────┘
                         ↓
                    Full rendering
                         ↓
                    E2E listening
                         ↓
                perceptual judgement
                         ↓
             tolerance / sensitivity map
```

This is much more advanced than running “parameter scanning” in isolation.

Because what is ultimately being measured is:

> **How far the human ear allows this system to deviate from the Physics Core.**

---

## 3. The role of synthetic perturbation: establishing a coordinate system

The first part deliberately introduces:

```text
Physics output
   ↓
+ ΔF0
+ ΔF1
+ ΔF2
+ Δspectral
+ Δtiming
```

But do not perturb everything at once.

For example:

```text
F0:
-10%
-5%
-2%
-1%
0
+1%
+2%
+5%
+10%
```

And similarly for F1/F2.

Then have listeners perform E2E judgements:

> Which is closer to the reference?

What we obtain from this is:

> **The human ear’s sensitivity curve for each individual physical variable.**

It answers:

> “If a deviation of this magnitude really occurs, will the human ear care?”

---

## 4. The role of the Neural Renderer: providing the real deviation distribution

Then we run the actual Neural Renderer:

```text
Physics target
      ↓
Neural Renderer
      ↓
actual waveform
      ↓
measure
ΔF0
ΔF1
ΔF2
Δspectral
Δtiming
...
```

This is very important:

**Do not only look at the waveform loss of the neural output.**

We should re-analyze the neural output back into the acoustic domain.

For example:

```text
Physics state
      ↓
      P

Neural output
      ↓
      N

measure:
N - P
```

This yields the true:

$$
\Delta_{\mathrm{NR}}
$$

which is the actual shape of the deviation produced by the Neural Renderer.

---

## 5. Then place both on the same plot

This step would be very revealing.

Suppose the synthetic experiment yields:

```text
ΔF1 = 0~20 Hz
    → almost imperceptible

ΔF1 = 20~50 Hz
    → starts to become noticeable

ΔF1 > 80 Hz
    → clearly affects identity
```

And the Neural Renderer actually produces:

```text
ΔF1:
median = 17 Hz
95% = 42 Hz
max = 65 Hz
```

Then we immediately know:

> The Neural Renderer’s operating region is mostly within the perceptually safe region, but its tail has already entered a region that requires attention.

This is far more scientific than manually writing:

> `ΔF1 ≤ 50 Hz`

---

## 6. More importantly, we must allow “joint deviations”

This is, in my view, the most likely pitfall in the next stage.

The Neural Renderer will probably not produce clean, isolated deviations such as:

```text
ΔF0 = 2 Hz
ΔF1 = 20 Hz
ΔF2 = 30 Hz
```

It may instead produce something like:

```text
ΔF0 = +2 Hz
ΔF1 = +25 Hz
ΔF2 = -40 Hz
spectral tilt = +1.5 dB/oct
timing = +8 ms
```

Each of these deviations might look acceptable in isolation.

**But combined, they may change the perceived sound.**

So the second stage must include:

> **Real neural deviation replay**

That is, we re-apply the actual deviation patterns produced by the Neural Renderer onto controlled synthetic or physics-based renderings.

This allows us to ask:

> “Does this particular set of real neural distortions carry a perceptual cost?”

---

## 7. This is where E2E truly becomes decisive

The final experiment is not:

> “Is ΔF1 smaller than 30 Hz?”

but:

> **“For this complete rendering, does the listener still consider it the same target?”**

That is the ultimate criterion.

Therefore, I would structure the metric system as follows:

### Level 1 — Physical deviation

```text
ΔF0
ΔF1/F2
Δenergy
Δtiming
spectral deviation
...
```

### Level 2 — Perceptual consequence

```text
AB preference
identity judgement
naturalness
acceptability
```

### Level 3 — End-to-end product consequence

```text
word
phrase
sentence
full rendering
```

---

## 8. This can ultimately yield a very strong DSS principle

Going forward, the DSS design principle should no longer be:

> **The Neural Renderer must not change the Physics Core.**

That rule is too rigid.

It should instead become:

> **The Neural Renderer may deviate from the Physics Core, but such deviations must remain within perceptually acceptable regions validated by E2E perceptual experiments.**

This definition is clearly more advanced.

Because it acknowledges the fact you just stated:

> **The output of the Physics Core should not be treated as the final ground-truth waveform.**

It is only a:

> **physically meaningful reference state.**

The real waveform may have some freedom around this state.

---

## 9. This also clarifies the true meaning of What / How

So the final picture is not:

```text
WHAT = absolutely no change allowed
HOW  = change freely
```

but:

```text
WHAT
│
│ Physics Core defines the target state
│
├──────── perceptual tolerance region ────────┐
│                                             │
│       Neural Renderer may move here         │
│                                             │
└─────────────────────────────────────────────┘
                                              ↓
                                      perceptually valid
                                           waveform
```

In other words:

> **The Physics Core defines where the system is allowed to operate, and the Neural Renderer decides how to sound best within that allowed region.**

I think this is much more accurate than the earlier, simpler “Physics = what / Neural = how.”

---

## 10. For the current DSS, I suggest finally freezing the execution order as

```text
E0
Current JUI / DVI
        ↓
UNLOCALIZED_RESIDUAL
        ↓
No further infinite localization
```

↓

```text
E1
E2E baseline
word / phrase / sentence
        ↓
Confirm whether the residual truly affects final rendering
```

↓

If it does:

```text
E2
Synthetic perturbation
        ↓
Establish perceptual sensitivity curves
```

↓

```text
E3
Neural Renderer feasibility
        ↓
Measure actual deviations
```

↓

```text
E4
Synthetic + Neural deviation replay
        ↓
Establish perceptual tolerance map
```

↓

```text
E5
Constrained Neural Renderer
        ↓
E2E final validation
```

---

## Ultimately, I would write the architectural boundary of DSS as this single sentence

> **The Physics Core defines a physically meaningful acoustic target state; the Neural Renderer is permitted to transform that state into a natural waveform, including deviations from the physical target, provided that those deviations remain within empirically validated perceptual tolerance regions and do not produce unacceptable end-to-end degradation.**

This is much more reasonable than “the Neural Renderer must not modify the Physics Core.”

And it gives DSS a crucial **scientific closed loop**:

**Physics provides an interpretable reference → Neural produces real sound → We measure how much it deviates → E2E measures whether the human ear cares → Data infers how much deviation is permissible.**

This means that even if the Neural Renderer later modifies F0, formants, or the spectral envelope, it is not automatically wrong; **as long as E2E perceptual experiments show that the modification remains within the acceptable region, it is legitimate renderer behavior.**

Conversely, if a change that looks small in physical terms causes listeners to clearly perceive something as wrong, it should also be rejected.

This is what truly closes the loop among **Physics, Neural, Perception, and E2E**.
