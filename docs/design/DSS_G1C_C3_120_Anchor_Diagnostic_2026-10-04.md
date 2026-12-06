# C3_120 Anchor Diagnostic — design (option C, e-attraction check)

**Date:** 2026-10-04 · **Type:** diagnostic (no gate change; bar 0.8 unmoved) · **Trigger:** principal decision "先 C" — C3_new_p1 @120 errors all converge on "e" (i→e, u→e, o→e), single listener; options (a) low-F0 formant work and (b) @120 multi-cue acceptance are parked pending this check ("A/B 需要根本性、全面性的解决方案").

## 1. Question

Is the @120 "e-attraction" (3/3 @120 misses answered "e" in C3_new_p1) a property of the **stimuli** (render-side realization at 120 Hz), of the **register/task itself** (120 Hz vowel identity is genuinely hard), or a **methodology artifact** (single listener, response bias, sheet design)?

## 2. Method

Blind re-test, principal single listener (pre-registered), 10 trials, vowel_identity task (options a/i/u/e/o), all at 120 Hz, order shuffled (seed 20261008):

- **5 render trials**: `c3_120/render_c3_120_{v}.wav` (production-aspiration renders — the same stimuli family as C3_new_p1's @120 trials)
- **5 REAL anchor trials**: `c3_120/real_c3_120_{v}.wav` (real human speech pitch-shifted to 120 Hz, ground truth known — the listener did NOT hear these in C3_new_p1)

The real anchors are the control: same register, same task, known truth, real speech.

## 3. Pre-registered interpretation matrix (computed, not asserted)

| Observation | Reading | Consequence |
|:--|:--|:--|
| Real anchors ≥ 4/5 AND renders ≤ 2/5 | **stimulus-side** — listener CAN do vowel identity at 120 Hz on real speech; the renders specifically attract "e" | Strengthens option (a): the @120 renderer realization (harmonic-lock / F2 compression) is the defect; A/B decision proceeds on better evidence |
| Real anchors ≤ 2/5 (near chance) | **register/task-side** — 120 Hz vowel identity is near-chance even on real speech | The @120 sub-gate task/bar needs re-examination via DR (register semantics), NOT a renderer fix; e-attraction is a property of the register |
| Real anchors show high "e" answers (≥3/5 answered e) | **register-level e-attraction** — pitch-shifted 120 Hz speech sounds "e"-like | Same as above, sharper: the e-percept is what 120 Hz speech does |
| Renders ≥ 4/5 (no reproduction) | previous e-attraction NOT reproduced | Single-listener/order artifact suspected; repeat or panel required |
| Real anchors exactly 3/5 | inconclusive — directional only | repeat with more anchors before concluding |

Response-bias check: if the listener answers correctly on real anchors across DIFFERENT option letters, a button/positional bias is excluded.

## 4. Boundaries

- Diagnostic only: no gate verdict, no bar change, no historical re-grade.
- n=5 per group, single listener — directional.
- Sheet: `rq_gt_pair/c3_120_anchor/g1c_c3_120_anchor.html` + keys; answers via Export button → `g1c_c3_120_anchor_answers.json`; scorer `g1c_c3_120_anchor_score.py` (PASS = execution validity; findings computed).
