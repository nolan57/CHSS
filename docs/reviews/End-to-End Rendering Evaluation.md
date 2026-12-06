Based on the current L6-JUI-01 + L6-DVI-02 results, I recommend against further splitting the test into D8/D9/D10, and instead shifting the evaluation focus from "whether isolated phonemes can be strictly identified" to whether end-to-end continuous rendering achieves acceptable perceptual/lexical similarity.

I suggest executing along the following path:

Freeze the current L6 conclusion; stop further localization

The formal conclusion is now fixed as:

A cross-run replicated identity residual exists for /di/ → /ba/ (3/4), but DVI-02 failed to localize it through any single F1/F2 dimension; therefore it is currently classified as UNLOCALIZED_RESIDUAL, not as a localized renderer defect.

Stop here.

Do not add D8/D9 merely to eliminate UNLOCALIZED_RESIDUAL.

In particular, do not modify the renderer based on JUI/DVI results and then re-test.

Create a new independent test: End-to-End Rendering Evaluation

Ask only one core question:

When these phonemes are placed back into real continuous words or short phrases, is the overall DSS perceptual quality already good enough?

This is a different level from JUI/DVI:

L6-JUI
Isolated syllables/phonemes
      ↓
Local identity residual detected
      ↓
L6-DVI
Attempt to explain the residual
      ↓
UNLOCALIZED_RESIDUAL
      ↓
────────────────────────
Do not continue infinite localization
────────────────────────
      ↓
E2E Rendering Evaluation
Full words / full phrases
      ↓
Determine whether this residual actually affects final product experience

This step is much closer to DSS's ultimate objective.

Keep the test objects simple

For the first version, prepare only 3 audio types:
Type   Content
A   Natural reference

B   Current frozen DSS render

C   Existing baseline (if available)

If no reliable baseline exists, A/B-only is perfectly fine.

For example:

Reference:
    A natural recording of a complete word/phrase

DSS:
    The current DSS rendering of the same target content

Do not add extensive phoneme-level controls.

Expand samples from "problem phonemes" to full content

An important principle here:

Do not test full sentences using only /di/.

Otherwise the experiment will remain driven by the local /di/→/ba/ issue.

Instead, build a small E2E corpus:

A. Include the currently identified residual

For example:

Words containing /di/
Short phrases containing /di/

This tests whether the local residual persists in continuous context.

B. Add normal samples

For example:

/ba/
/bo/
/bu/
/de/

These are categories that performed well in JUI.

C. Add mixed phrases

For example:

Normal syllable + /di/ + normal syllable

The goal is not to test the phoneme itself, but to see:

Whether a local error propagates into an obvious perceptual problem at the word/phrase level.

Start with a simple binary judgment

I even recommend avoiding a complex 1–5 scale in the first version.

Ask only one question per trial:

Which one sounds more like the reference recording?

For example:

Reference
    ↓
played

Sample A
Sample B

Question:
Which is closer to the Reference?
    ○ A
    ○ B

Randomize A/B order.

Do not tell the listener which sample is DSS.

If only A/B is used, add a simple "acceptability" question

A second question can be added:

Overall, does this DSS rendering sound correct as the target word/phrase?

○ Yes
○ Mostly acceptable
○ Clearly wrong

But treat this as a descriptive metric, not as an immediate set of PASS/FAIL gates.

What you most need to know right now is:

/di/ is wrong in isolation, but does that actually make full sentences noticeably worse?

Keep trial count small

Do not expand to 20–50 conditions.

The first version can use:

10 full words
5 short phrases
=
15 targets

Among them:

5 containing the known residual
5 normal DSS items
5 mixed/general samples

If only one listener is available, start with a pilot.

If the results show a clear direction, then decide whether to expand the listener panel.

The most important addition is "continuous context对照"

This is, in my view, the most valuable part of the plan.

Take the same /di/:

Isolated:
    di
    ↓
    ba-like

Word:
    X-di-X
    ↓
    Is it still heard as ba?

Phrase:
    X-di-X X-X
    ↓
    Is the problem still perceptible?

This directly answers:

Is the residual found in JUI a "local laboratory artifact," or does it enter the final rendering experience.

This has more engineering value than running another F1/F2 sweep.

Keep the decision logic very simple

Ultimately, classify into only three outcomes:

Case A: Full words/phrases perform well

For example:

DSS is frequently chosen as closer to reference
and overall acceptable

Then conclude:

An isolated-phoneme residual exists, but there is currently no evidence that it significantly harms end-to-end rendering quality.

At that point:

Stop further L6 deep-dives.

The renderer can remain frozen.

Case B: Isolated phonemes are problematic, but full words/phrases are largely normal

This is actually an ideal outcome.

It would indicate:

Phoneme-level identity
        ↓
Local error present
        ↓
Coarticulation / context / prosody
        ↓
Continuous rendering
        ↓
Overall perceptual recovery

In that case, you should not modify the architecture merely to achieve "100% correctness for isolated /di/."

This avoids breaking the overall renderer in pursuit of local benchmark optimization.

Case C: Full words/phrases are clearly poor

Only this case justifies re-entering engineering localization.

For example:

Isolated JUI:
di → ba

Full word:
X-di-X → entire word clearly does not match target

Then the residual upgrades from:

UNLOCALIZED_RESIDUAL

to:

PRODUCT-RELEVANT RESIDUAL

Only then is it worth investigating further:

F0
F1/F2
Spectral envelope
Source/filter interaction
Temporal envelope
Coarticulation
Geometry

And the next round of testing should be designed around failure modes at the word/phrase level, rather than expanding L6 into an ever-larger experimental tree.

Formally separate the two test layers

Future documentation can clearly distinguish:

L6 — Local Identity Diagnostics
│
├── JUI-01
│     Local identity residual detected
│
└── DVI-02
      Attempt to localize single-dimension causes
      ↓
      UNLOCALIZED_RESIDUAL

And separately:

E2E — End-to-End Rendering Quality
│
├── Word-level
│
├── Phrase-level
│
└── Sentence-level

Their responsibilities differ:
Test   Question it answers
JUI   Can the isolated target be identified?

DVI   Can the known residual be explained by a single physical dimension?

E2E   Is the final full rendering actually good/similar to the target?

This would actually simplify the experimental system.

Things I recommend not doing at this stage

At this point, I would explicitly prohibit the following expansions:

❌ D8: Continue sweeping F0
❌ D9: Continue sweeping spectral tilt
❌ D10: Continue sweeping temporal envelope
❌ D11: Continue multi-dimensional combinations
❌ Modify the renderer solely to pass JUI
❌ Add experiments merely to obtain LOCALIZED_RESIDUAL
❌ Add many more catch gates

Unless E2E clearly shows:

This problem already affects the perceptual quality of full words/phrases.

Otherwise, these efforts risk becoming "experimentation for its own sake."

Recommended minimal executable version

If this needs to be implemented now, I would freeze it as:

E2E-01
│
├── 15 full targets
│     ├── 5 × residual-containing
│     ├── 5 × normal
│     └── 5 × mixed
│
├── Reference
│
├── DSS
│
├── A/B randomization
│
├── Question 1
│     Which is closer to the reference?
│
└── Question 2
      Is the DSS rendering overall acceptable?

Then compute only:

Reference similarity preference
DSS acceptance rate
Difference between residual-containing and normal items

Do not build a new complex validity tree.

The key decision principle

DSS has now reached an important fork:

Stop asking "Can we prove every isolated phoneme is physically correct?"

Instead ask:

"Are these local imperfections already severe enough to make the full DSS rendering bad?"

If the answer is no, then the current UNLOCALIZED_RESIDUAL can be frozen as a known but non-blocking product issue.

If the answer is yes, then perform one targeted localization focused on the word/phrase-level failure mode.

This is more appropriate for DSS's current stage than continuing to expand DVI-02, and it pulls the testing complexity away from an ever-growing diagnostic tree back toward final product quality validation.

