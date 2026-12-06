> **This is not a matter of simply changing the 0.8 in C3_new to some other number. Rather, we discovered that the current "test object, test task, and statistical standard" of C3_new do not fully match what DSS actually needs to verify. Therefore C3_new is suspended as the final GO/NO-GO gate, and the human-perception verification layer is redefined.**

## 1. What C3_new Originally Was

C3_new as originally defined:

> **5-AFC isolated vowel identification**

The test:

* 5 vowels
* natural recordings + DSS-rendered audio
* two pitch conditions
* 10 stimuli in total
* the listener picks 1 of 5 candidates
* original threshold:

$$
C3_{new}\ge0.8
$$

Previously measured:

$$
C3_{new}=0.7
$$

So the original report judged Perception as NO-GO.

---

# 2. The Audit Found the Real Problem

A subsequent definition audit of C3_new found that **0.7 is itself a real, reproducible result, but it cannot be interpreted directly as "DSS pronunciation is unqualified."**

There are several key findings.

### ① The current test has a clear measurement ceiling

The natural control condition itself only reaches:

$$
0.75
$$

That is, even for natural human pronunciation, the current isolated-vowel 5-AFC instrument does not reach 0.8.

Hence:

$$
\boxed{
\text{measurement ceiling}=0.75
<
\text{acceptance threshold}=0.8
}
$$

This means the problem is no longer "should DSS be optimized," but rather:

> **Is this measuring instrument qualified to serve as the GO/NO-GO gate?**

For now, the answer is no.

---

### ② The 0.8 threshold was never recalibrated for the current task

0.8 is an inherited historical value.

It originally came from the semantics of an older binary decision; later C3 was changed to:

> 5-AFC vowel identification

but the threshold was kept at:

$$
0.8
$$

It was never re-established against:

* 5-AFC chance level = 0.2
* listener ceiling
* sample size
* inter-listener variance
* task difficulty

Therefore we cannot simply assume:

> "0.8 is the scientifically proven line of qualification."

---

# 3. A More Important Finding: The Isolated Phoneme Is Not the Best Unit of Human Testing

A highly valuable phenomenon appeared during the experiment:

> **The isolated vowel @120 condition scored only 2/5, but once placed in joint syllable / character-level context it recovered to 5/5.**

In other words:

$$
\text{isolated phoneme perception}
\neq
\text{real linguistic pronunciation perception}
$$

This is consistent with how normal human language perception works.

Ordinary listeners do not normally judge, detached from linguistic context:

> "Which abstract vowel is this sound?"

They listen to:

> **a complete syllable, character, or word.**

Therefore isolated-phoneme testing easily misattributes:

* phoneme discriminability difficulty
* pitch condition
* task difficulty
* human auditory uncertainty

to:

> **incorrect DSS pronunciation identity.**

---

# 4. So the Role of C3_new Has Changed

It should no longer be understood as:

> **the final perception acceptance gate**

but should instead be provisionally positioned as:

> **Human Perception Diagnostic**

That is:

### It can answer:

> Did the renderer change produce a noticeable change in human perception?

For example, previously:

$$
0.5\rightarrow0.7
$$

which did track with renderer changes such as high-frequency darkening and F2 shifting.

Therefore C3_new **is valuable as a diagnostic sensor.**

But for now it cannot answer:

> Has DSS reached the perception acceptance standard for final normative pronunciation?

---

# 5. Then We Discussed a More Fundamental Question

The user raised:

> **If sub-pronunciations are already normative, then once composed into a normative character/syllable, in theory a normal listener should be able to identify it 100%. Otherwise it would contradict reality.**

This view is very important.

Because the goal of DSS is not:

> "Generate a roughly similar-sounding result."

but rather:

> **Establish a normative, executable, composable pronunciation object.**

If:

$$
\text{Canonical Pronunciation Object}
$$

really holds, then its target linguistic identity should be determined:

$$
P(\text{target identity})=1
$$

Therefore the theoretical norm is not:

$$
80\%
$$

but should be:

$$
\boxed{100\%}
$$

---

# 6. But "Theoretically 100%" Cannot Simply Equal "The Experiment Must Be 100%"

An important distinction is made here.

Theoretically:

$$
P_{correct}=1
$$

but an actual test has only a limited number of:

* listeners
* tokens
* repetitions

So we cannot, merely because of:

$$
19/20
$$

declare that the theoretical identity is not 100%.

Therefore we ultimately need to establish the relationship between:

> **the theoretical standard = 100%**

and:

> **how it is statistically verified under a finite sample**

This means that in future we should use:

* multiple listeners
* multiple tokens
* multiple repetitions
* randomization
* blind testing
* catch trials
* test-retest
* confusion matrix
* confidence interval
* natural reference baseline
* necessary statistical power analysis

rather than simply:

> find one person to listen to 10 sounds, obtain 0.7, and then use 0.8 to decide GO/NO-GO.

---

# 7. Therefore the New Perception Verification Unit Should Move Upward

The direction now taking shape is:

```text
Machine layer
canonical sub-pronunciation
    ↓
Machine verification
F1/F2/F3
CSA
H(f)
Geometry
LSD
Identity distance
...
    ↓
Joint pronunciation object
syllable / character
    ↓
Human perception verification
    ↓
word
    ↓
sentence
    ↓
singing
```

The core principle can be summarized as:

> **The machine measures sub-pronunciation; humans measure linguistic identity.**

---

# 8. The Most Likely New Form of C3

A more reasonable future C3 would no longer be:

> "isolated vowel 5-AFC ≥ 0.8"

but rather something like:

## C3: Canonical Joint-Unit Identity

Test a **meaningful syllable/character-level joint pronunciation object**.

For example:

$$
O_{syllable}
=
P_1+P_2+\cdots+P_n
$$

and then ask a normal listener:

> "Which character/syllable did you hear?"

Core metric:

$$
A_{DSS}
=
\frac{N_{correct}}{N_{total}}
$$

Theoretical target:

$$
\boxed{A_{DSS}=1.0}
$$

At the same time there must be:

$$
A_{natural}
$$

as the natural normative-pronunciation baseline.

---

# 9. But We Still Cannot Simply Declare "C3 Will Be 100% From Now On"

This point is important.

At present we have only established:

> **100% is the theoretical target for canonical-object identity preservation.**

We have not yet completed:

> **How to statistically convert this theoretical target, from a finite-listener experiment, into a formal GO/NO-GO criterion.**

So the current state should be:

```text
C3_new original test
        ↓
Definition audit
        ↓
Discovered ceiling < threshold
        ↓
Proved the current assay is unsuitable as the final gate
        ↓
Freeze Renderer / Identity
        ↓
Demote C3_new to Diagnostic
        ↓
Redesign the joint syllable/character-level perception experiment
        ↓
Multiple listeners + multiple tokens + natural baseline
        ↓
Pre-register statistical rules
        ↓
Re-establish a formal Perception Gate
```

---

# 10. The Currently Correct Way to Handle This

Therefore we **should not** now:

### ❌ Lower 0.8 to 0.7

Because that would be fitting the standard to the existing result.

### ❌ Change 0.8 to 0.75

Because that merely treats the natural-test ceiling as the threshold.

### ❌ Keep repeatedly optimizing the Renderer

Because there is already evidence that the problem lies mainly in the perception assay, not in the current renderer.

### ❌ Declare a pass from a single 100% listening test

Because the sample size and statistical reliability are insufficient.

---

but rather should:

### ✅ Preserve the historical result C3_new = 0.7

Do not modify it, do not erase it.

### ✅ Preserve the historical definition of 0.8

Do not silently change the threshold.

### ✅ Explicitly mark

> **C3_new: Diagnostic / Acceptance qualification pending**

### ✅ Keep the Renderer frozen

to avoid perception-assay problems contaminating the Identity / Geometry / Renderer results that have already passed.

### ✅ Design a new joint syllable/character-level perception experiment

so that the test genuinely corresponds to:

> **"Does the canonical pronunciation object preserve its target linguistic identity?"**

### ✅ Finally establish new formal GO/NO-GO statistical rules

---

## 11. The Core Understanding Formed by This Discussion

I believe it can be fixed down in four sentences:

> **First, C3_new = 0.7 is a real measurement result, but it is not sufficient evidence of the current pronunciation quality of DSS.**

> **Second, the measurement ceiling of the current 5-AFC isolated-vowel assay is below 0.8, so it is not qualified to serve directly as the final GO/NO-GO gate.**

> **Third, the unit of human perception acceptance for DSS should move upward from the "isolated phoneme" to a "linguistically meaningful joint pronunciation unit (syllable / character)."**

> **Fourth, for a joint pronunciation object already defined as canonical, the theoretical identity-preservation target should be 100%; what needs to be solved in future is not "how low should the standard be lowered to," but the establishment of an experimental and statistical method that can rigorously verify this 100% target with finite listener data.**

This in fact transforms C3 from "**a metric that failed at 0.7**" into a far more important question:

> **How should DSS scientifically prove that "this executable pronunciation object is this character," and that it remains this character across different pitches, durations, and control conditions?**

Once this question is resolved, C3 truly becomes the last bridge for DSS to move from **machine pronunciation correctness** to **human linguistic identity correctness**.