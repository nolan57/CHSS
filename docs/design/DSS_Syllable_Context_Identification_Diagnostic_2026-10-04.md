# C3-syllable context identification diagnostic ("字辨" @120) — design

**Date:** 2026-10-04 · **Type:** diagnostic (no gate change; C3_new bar 0.8 unmoved) · **Trigger:** principal hypothesis — *"单音素在 120 Hz 难以准确分辨，但多个音素联合发音形成的字应该可辨；字可辨且正确 ⇒ 联合发音的音素发音正确"* · **Context:** option-C anchor diagnostic (REGISTER_TASK_SIDE) showed isolated-vowel identity at 120 Hz sits at the real-speech floor (real 2/5, renders 3/5).

## 1. Question

Does **CV-syllable context** (constant onset b + nucleus, coarticulated closure→release→vowel) restore vowel identifiability at 120 Hz — where isolated-vowel identity sits near the real-speech floor — for the production renders?

## 2. Method

- **Stimuli (10, rendered, shuffled seed 20261009):** minimal-pair syllables **b + {a, i, u, e, o}** at two registers — **@120 Hz** (contested regime; production aspiration β(120)=−4.4) and **@385 Hz** (certified identity register, ceiling control; β(350)=−2.3). Construction = the proven word-example path (`build_cv_trajectory`: closure 55 ms → release 40 ms → vowel ≈150 ms, event-source burst; `render_traj` with release fade; kl_renderer F0-regime aspiration applies automatically).
- **Task:** vowel identity in the syllable (5 options a/i/u/e/o; onset constant) — the listener discriminates the nucleus, not the onset.
- v1 has **no real-syllable anchors** (corpus real-syllable cuts = follow-up); registered caveat: the 120 Hz result is measured against the render's own 385 Hz ceiling, not against real speech at 120.

## 3. Pre-registered interpretation (computed, not asserted)

| Observation | Reading | Consequence |
|:--|:--|:--|
| syl@120 ≥ 0.8 AND syl@385 = 1.0 | **HYPOTHESIS CONFIRMED** — joint articulation restores what isolated vowels lose | @120 gate semantics move to syllable/word level (DR); C1–C8 articulation suite unblocks at syllable level; SING-2B lyrics path evidence |
| syl@120 ≤ 0.6 (isolated floor class) | hypothesis **NOT confirmed** — the register deficit survives coarticulation | fundamental low-F0 realization work (A/B) required before any @120 claims |
| 0.6–0.8 | directional — expand trial count before concluding | repeat/extend |
| syl@385 < 1.0 | **chain-level issue independent of register** — investigate the syllable render path before interpreting the 120 column | diagnose first |

Per-vowel recovery is reported (which nuclei regain identifiability in context — the e/o pair is the watch item from the corroboration).

## 4. Logical note (honest scope)

Syllable-level recognizability demonstrates that the **composition chain carries distinguishable identity in context** — the production-relevant standard (lyrics intelligibility is word-level). It does **not** certify each isolated phoneme separately; deliberately so: the standard moves from isolated-phoneme certification to in-context intelligibility, which is what the hierarchical composition architecture (SYL/WORD bodies; plan §12.3 P2–P3) was built to deliver.

## 5. Boundaries

Diagnostic only — no gate verdict, C3_new bar 0.8 unmoved, single listener pre-registered, renders only (no real-syllable anchors in v1), aspiration = production regime map.
