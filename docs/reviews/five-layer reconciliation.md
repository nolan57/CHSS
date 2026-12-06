Objective
- Reconcile all five layers (seed → HTML → stimulus manifest → raw answers → scorer) for the L6-JUI-01 listening test, verify the user's item-by-item trial reconstruction, and determine which prior conclusions (di→ba cross-run finding; P3/F0 pattern) survive trial-level alignment before any renderer-unfreeze decision.
Important Details
- Repo: D:\Docs\SS (singing-synthesis research; DSS_project is a git repo).
- Run 2 (current): seed 20761006, 21 trials (10 DSS + 5 natural + 6 catch), answers ts 2026-10-07T10:50:00.795Z, listener "001".
- Run 1 (archived, 385 Hz): keys seed 20661006 recovered from commit 8610bbf; archived answers have NO seed field (pre-Amendment-4); archived answers are byte-identical (sha256:16 fffb446d21276c6f) to the answers scored at 8610bbf — alignment provenance is airtight.
- Registered rules: catches < 5/6 → NO_VERDICT_SESSIONS_INVALID; natural < 4/5 → NO_VERDICT_BASELINE_UNHEALTHY; DSS strict unit-level = both presentations correct; effective N=5.
- Frozen unit mapping: dss_01=ba, dss02=di, dss03=bu, dss04=de, dss05=bo; distractors ba→得, di→爸, bu→地, de→不, bo→地.
- DR §15 says the archived misaligned score must not be rescored for verdict purposes (private reconciliation only); DR §83 confirms catch design = rank-2/3 natural cuts with unambiguous identity vs option set, answer = target character.
- Git history anchors: f5cbccb (build) → 8610bbf (run-1 score of record) → 3105136 (corrected P3 diagnosis) → c7bdd6f (seed bump/archiving) → 71b2d47 (rerun package) → 716273d (run-2 score, HEAD).
Work State
Completed
- Run 2 five-layer reconciliation passes: HTML seed marker = keys seed = answers seed = 20761006; HTML↔keys 0 mismatches across 21 trials (wav, trial id, option chars, order); answers complete 21/21; independent recompute matches score_l6_jui01_out.json exactly.
- Verified run-2 raw facts: P1=10, P2=7, P3=4; DSS P3=0/10; P3 trials = t04 (catch04), t06 (nat01), t11 (catch05), t20 (nat04); catch raw = p3/p1/p1/p2/p3/p2 → catch accuracy 4/6 (misses t04, t11, both answered 都不是); natural = 3/5 (misses t06 ba, t20 de); verdict NO_VERDICT_SESSIONS_INVALID.
- Run-2 DSS per unit (actual): ba 2/2, di 0/2 (t08, t14 both → 爸), bu 2/2, de 2/2, bo 2/2 → 8/10.
- Run 1 fully re-aligned (keys seed 20661006 + archived answers + HTML from 8610bbf): HTML↔keys 0 mismatches; reproduces score-of-record exactly (catches 4/6 with identical rows, DSS 4/5, natural 4/5); raw p1=11/p2=7/p3=3; DSS 9/10 with di 1/2 (t11 → 爸 subst, t17 → 地 target); P3 = t07 (nat de 262.48 Hz), t15 (catch05 bo 206.53 Hz), t20 (catch04 de 260.21 Hz) — all three on 206–262 Hz natural cuts, zero on DSS. Confirms README line 410's corrected diagnosis exactly.
- Cross-run di: 3/4 → 爸 (run1 t11; run2 t08, t14), 1/4 → 地 — the "di attribution 1/4" figure in README line 412 IS trial-aligned-correct for both runs.
- Confirmed archived misaligned score artifact: catches 2/6, DSS 1/5 (matches DR §15 warning).
- Corrections identified in the USER's reconstruction: (a) bo is 2/2 not 1/2 — t12 answer p1 = 波 (target), user misread; (b) natural trials = 5 not 4 (nat01..nat05); (c) DSS total = 8/10, user's "9/10" is internally inconsistent with their own table; (d) catch accuracy IS derivable from keys+answers (scorer does it) = 4/6; (e) natural F0/identity mapping IS fully available in keys (415.46/413.06/260.21/262.48/199.5 Hz).
- Findings: conclusion A's 3/4 number holds under proper alignment of both runs; conclusion B holds for run 1 as registered (all three P3s on 206–262 Hz natural cuts) but does not describe run 2 (4 P3s incl. nat ba at 415 Hz — high F0, so no low-F0 pattern in run 2).
- New discrepancy found: README line 412 / commit 716273d claim run-2's failing catches are "other-class… non-option characters… stable force-attribution" — but t04/t11 stimuli (得, 波) ARE in their option pairs and the listener answered 都不是 (declined), not force-attributed. Same two stimuli (catch04, catch05) failed in BOTH runs with the same 都不是 answer.

---

Based on the five-layer reconciliation you completed, I would **not unfreeze the renderer yet**. The evidence now supports a much narrower set of conclusions than the earlier run-level summary suggested.

## 1. Final reconciliation status

| Layer                    | Run 2                           | Run 1                                              |
| ------------------------ | ------------------------------- | -------------------------------------------------- |
| Seed                     | `20761006`                      | `20661006` recovered from `8610bbf`                |
| HTML ↔ stimulus manifest | **0 mismatches / 21**           | **0 mismatches / 21**                              |
| Stimulus ↔ raw answers   | **21/21 present**               | Archived answers byte-identical to score-of-record |
| Raw answers ↔ scorer     | **Exact reproduction**          | **Exact reproduction**                             |
| Provenance               | **Airtight**                    | **Airtight**                                       |
| Verdict                  | **NO_VERDICT_SESSIONS_INVALID** | Archived score retained; no rescoring for verdict  |

So the important result is: **there is no remaining five-layer alignment problem.** The discrepancies are now substantive interpretation/diagnosis issues, not data-provenance issues.

---

## 2. The registered Run-2 verdict is unambiguous

Run 2 gives:

* catches: **4/6** → below the registered 5/6 threshold
* natural baseline: **3/5** → below the registered 4/5 threshold
* therefore: **`NO_VERDICT_SESSIONS_INVALID`**
* DSS strict unit criterion: **8/10**

  * ba: 2/2
  * di: **0/2**
  * bu: 2/2
  * de: 2/2
  * bo: 2/2

Thus **8/10 cannot be promoted to a DSS perceptual verdict** under the frozen rules.

This is especially important for renderer-unfreeze: the experiment is informative diagnostically, but it is **not a valid session from which to authorize a renderer change**.

---

# 3. Conclusion A — the di→ba cross-run finding survives

This one is solid.

Across the two properly aligned runs:

* Run 1 di: **1/2 target 地, 1/2 → 爸**
* Run 2 di: **0/2 target 地, 2/2 → 爸**
* Combined: **1/4 → 地**
* Combined: **3/4 → 爸**

So the README's **“di attribution 1/4”** statement is trial-level correct.

More importantly, this is not an artifact of the old misaligned scoring. The reconstruction independently establishes the same pattern from:

**HTML → manifest → trial identity → raw answer → option mapping.**

Therefore I would retain:

> **The /di/ unit shows a cross-run systematic confusion toward the /ba/ distractor: 3/4 presentations were answered 爸 rather than the target 地.**

But I would **not yet call this a renderer defect**. It establishes a stable perceptual confusion pattern, not its cause.

---

# 4. Conclusion B — the old P3/F0 conclusion does *not* survive as a cross-run claim

This needs to be explicitly downgraded.

### Run 1

The original diagnosis is correct:

* P3 = 3 trials
* all three are **206–262 Hz natural cuts**
* none are DSS
* specifically:

  * nat de: 262.48 Hz
  * catch05 bo: 206.53 Hz
  * catch04 de: 260.21 Hz

So for **Run 1**, the statement

> P3 failures cluster on low-F0 natural material

is fully supported.

### Run 2

The P3 trials are:

* catch04
* nat01
* catch05
* nat04

and the corresponding stimuli include:

* natural /ba/ at **~415 Hz**
* natural /de/ at **262.48 Hz**
* catches

Therefore Run 2 contains a P3 on a **high-F0 natural cut (~415 Hz)**.

So:

> **“P3 is a low-F0 phenomenon”**

does **not** survive across runs.

The defensible formulation is now:

> **Run 1 exhibited a low-F0 P3 concentration, but Run 2 did not replicate that pattern; therefore low F0 cannot currently be treated as the cross-run explanation for P3.**

That is a materially different conclusion.

---

# 5. The catch diagnosis in `716273d` / README §412 needs correction

This is the most important newly discovered documentation error.

The claim that the Run-2 failed catches were:

> “other-class … non-option characters … stable force-attribution”

is contradicted by the actual trial reconstruction.

The two failed catches are:

* **t04 / catch04**
* **t11 / catch05**

and their stimuli are **得** and **波**.

Those characters **are in their respective option pairs**.

The listener did not force-select one of the options. They answered:

> **都不是**

on both.

And this is particularly strong evidence because the same two stimuli failed in **both runs with the same response**.

So the correct interpretation is not:

> “The listener systematically force-attributed non-option stimuli.”

It is closer to:

> **Two catch stimuli repeatedly elicited an explicit “none of the above” response despite being members of the registered option sets.**

That distinction matters. It changes the likely interpretation from an option-mapping/forced-attribution failure to something involving **stimulus recognition, perceived mismatch, or the catch item's intended identity**, depending on exactly how the UI encoded `都不是`.

I would mark the old README §412 wording as **superseded**.

---

# 6. The user's reconstruction corrections

Your five corrections are also internally consistent:

1. **bo = 2/2**, not 1/2
   `t12 = 波` is target and the answer was `p1`.

2. **Natural = 5 trials**, not 4
   `nat01 … nat05`.

3. **DSS = 8/10**, not 9/10.
   The user's own table already implies 8/10.

4. **Catch accuracy = 4/6 is directly derivable** from manifest + answers.
   It isn't unavailable merely because the raw answer file doesn't explicitly store a derived catch-accuracy field.

5. **Natural F0/identity is completely recoverable from the stimulus manifest**, including approximately:

   * 415.46
   * 413.06
   * 260.21
   * 262.48
   * 199.5 Hz

So there is no need to treat the F0 interpretation as underdetermined because of missing stimulus metadata.

---

# 7. What survives, what is rejected

I would freeze the evidence table like this:

| Claim                                        | Status                      | Reason                                                                     |
| -------------------------------------------- | --------------------------- | -------------------------------------------------------------------------- |
| Run-1 archived score was misaligned          | **Confirmed**               | Reconstructed artifact gives 2/6 catch, 1/5 DSS                            |
| Run-1 score-of-record provenance             | **Confirmed**               | Archived answers byte-identical to scored artifact                         |
| Run-2 five-layer alignment                   | **Confirmed**               | 0 HTML↔manifest mismatches; exact scorer reproduction                      |
| di→ba = 3/4 across runs                      | **Confirmed**               | Trial-level reconstruction                                                 |
| di target accuracy = 1/4                     | **Confirmed**               | Same evidence                                                              |
| Run-1 P3 concentrated at low F0              | **Confirmed**               | All 3 P3s are 206–262 Hz natural/catch material                            |
| P3 is explained by low F0 across runs        | **Rejected**                | Run 2 includes ~415 Hz P3                                                  |
| Run-2 failed catches were non-option stimuli | **Rejected**                | t04/t11 stimuli are in their option pairs                                  |
| Run-2 failed catches were force-attributions | **Rejected**                | Both responses were `都不是`                                                  |
| Run-2 DSS performance is 8/10                | **Descriptively confirmed** | Trial-level alignment                                                      |
| Run-2 establishes a valid perceptual verdict | **Rejected**                | Catch 4/6 + natural 3/5                                                    |
| Renderer should now be unfrozen              | **No**                      | Registered session is invalid and causal interpretation remains unresolved |

---

## 8. Renderer-unfreeze decision

My recommendation is therefore:

### **KEEP RENDERER FROZEN.**

Not because the experiment failed to produce useful evidence—it actually produced **better evidence after reconciliation**—but because the evidence now says two things very clearly:

1. **The di→ba confusion is real enough to investigate.**
2. **The previously proposed P3/low-F0 explanation is not replicated.**

And Run 2 itself cannot serve as the authorization run because **both independent session-health gates failed**.

There is also now a third issue: the README/commit diagnosis of the catch failures is factually wrong and should be corrected before using the run as a basis for a renderer decision.

### The clean decision boundary is therefore:

> **No renderer change from L6-JUI-01 yet. Correct the trial-level record first, retain the di→ba finding, retract the cross-run low-F0 P3 claim, correct the catch-failure diagnosis, and require a new valid session before any renderer-unfreeze decision.**

One subtle but important point: **the di→ba finding can remain as a research finding even though Run 2 is formally invalid.** What the invalidity prevents is using Run 2 to make a registered pass/fail or renderer-change decision—not using its trial-level observations for hypothesis generation.

That gives you a much cleaner causal chain going forward:

**alignment problem → resolved → di confusion replicated → P3 explanation not replicated → session-health failure → renderer remains frozen.**

---

Based on the current five-layer reconciliation, parts of the original conclusion still hold, but two key claims have been overturned by the evidence.

Bottom line first

Can be retained:

The cross-run reproducible misattribution of di → 爸;
di = 1/4;
Its status as a pending research finding to be verified in subsequent DVI-02 / N≥5 sessions;
No immediate renderer unfreeze based solely on this finding.

Must be corrected:

The claim that “stimulus defects have been ruled out (duration/envelope/F0 fully controlled)” is overstated.
The entire explanation that “other-class catches / non-option stimuli caused invalidity” is incorrect.
Therefore, the mechanistic interpretations that “this listener is incompatible with other catches” or “everything sounds like one of the five vowels” can no longer remain registered.

The core di → 爸 finding basically does not need to be withdrawn

The table itself is now further corroborated by the five-layer reconciliation:
Unit   385 run   natF0 run   Total
ba   2/2   2/2   4/4

bo   2/2   2/2   4/4

bu   2/2   2/2   4/4

de   2/2   2/2   4/4

di   1/2   0/2   1/4

So:

Across the four presentations of /di/, three were answered as “爸” and one as the target “地”.

This figure is no longer an artifact of scorer misalignment; it remains valid after trial-level reconciliation.

Notably, both /di/ trials in Run 2 were:

target 地 → answer 爸

So the claim that “the di→ba direction is stable across runs” remains a reasonable descriptive finding.

But the “two F0 conditions” wording should be revised

Original:

“The DSS /i/ vowel realization was consistently heard as an /a/-family vowel across two F0 conditions (413 natF0 and 385) and across two sessions.”

This can mostly be kept, but should be reworded more precisely as:

DSS /di/ showed systematic misattribution toward /ba/ in both test conditions (the 385 Hz run and the ~413 Hz natF0 run); three out of four presentations were answered as “爸”.

Strictly speaking:

385 run: di 1/2 → 爸
natF0 run: di 0/2 → 爸

So it is not “consistently” heard as an /a/-family vowel on every trial, but rather:

It showed a stable ba-directional bias across runs, but not a 4/4 total shift.

If “consistent” refers to directional consistency, it is acceptable; if it means it occurred on every trial, it is not.

“Stimulus defects have been ruled out” should be downgraded

The sentence:

“This is the first result in the project: a cross-session, cross-register, unidirectionally stable perceptual-identity measurement with stimulus defects ruled out (duration/envelope/F0 fully controlled).”

should no longer be written in this form.

The issue is not that the stimuli are defective, but that the current evidence only supports:

No obvious data or alignment errors in the stimulus/manifest/renderer provenance were found that would account for this result.

That is not the same strength as:

Stimulus defects have been ruled out.

Especially given that Run 2 itself shows:

catch 4/6
natural 3/5
session invalid
the P3 pattern did not replicate as previously expected

It is therefore better not to elevate this listener’s behavior directly into a “pure perceptual-identity measurement result.”

A more defensible registration would be:

Current evidence rules out alignment/archival errors among HTML, stimulus manifest, raw answers, and the scorer; the /di/→/ba/ direction also replicates across the two runs. Whether this reflects a stable perceptual-identity shift, rather than a more general session- or task-level behavior, requires verification in subsequent valid sessions.

This is stronger because it does not exceed the evidentiary boundary.

The biggest issue: the original catch conclusion must be withdrawn

Original:

“The two missed catches were again other-class (t04: de slice, t11: bo slice—the played character was not in the option pair).”

This is now clearly a factual error.

According to the trial-level reconstruction:

t04 / catch04: 得
t11 / catch05: 波

And these two stimuli were in their respective option pairs.

More importantly:

The listener did not forcibly assign them to one of the options.

Both responses were:

都不是

So the original mechanistic explanation:

“The listener forcibly assigned them to one of the options”

is actually the reverse of what happened.

More importantly, this catch behavior reveals a more interesting stability

What you actually have now is:

catch04 and catch05 failed repeatedly across both runs, and both times the response was 都不是.

That is:

Same stimulus → same response → replicated across runs.

This is actually cleaner than the original explanation that “other stimuli were forcibly classified.”

But what it means cannot yet be determined directly.

At least three possibilities remain:

The listener genuinely perceived a mismatch between the stimulus and the option identities, and therefore actively chose 都不是;
There is a systematic issue between the catch stimulus/target identity and the main task’s identity judgments;
The use of 都不是 itself reflects a session-independent strategic behavior.

So it should now be registered as:

Two specific catch stimuli triggered 都不是 in both runs, forming a reproducible catch-specific response pattern; but this should not be interpreted as a failure to reject other-class stimuli.

Therefore, the second “pending your ruling” also needs revision

The original:

“The other-class catch design is incompatible with this listener”

is no longer supported by the evidence.

In particular, your proposal:

“001 already scored 12/12, so switch to pure target-identity catches”

can be discussed as an experimental design option, but you should no longer use:

“Other-class catches are incompatible with 001”

as an already-confirmed justification.

There is also an important distinction:

Do not remove this catch gate merely to make the session valid.

Otherwise, you risk creating:

listener fail → modify gate → listener pass

which amounts to post-hoc validity drift.

If catches are to be changed, you should:

pre-register new catch rules for the next session;
clearly keep the old run judged under the old rules;
not mix old and new rules;
explain why the new catches better measure the target construct.

I recommend replacing the original registration with the following version

This aligns better with the current evidence:

natF0 rerun: revised conclusion registration

The natF0 rerun is complete and archived (716273d). Five-layer trial-level reconciliation is complete: HTML seed, stimulus manifest, raw answers, and scorer are fully aligned; Run 2 has 21/21 trials with no HTML↔manifest mismatch; independent rescoring matches score_l6_jui01_out.json.

Cross-session misattribution of DSS /di/ still holds
Unit   385 run   natF0 run   Total
爸 ba   2/2 ✓   2/2 ✓   4/4

波 bo   2/2 ✓   2/2 ✓   4/4

不 bu   2/2 ✓   2/2 ✓   4/4

得 de   2/2 ✓   2/2 ✓   4/4

地 di   1/2 (one → 爸)   0/2 (both → 爸)   1/4

Thus, across the four /di/ presentations in the two runs, three were answered as “爸” and one as the target “地”. The di → ba direction appeared in both runs, so it can continue to be registered as a current descriptive, reproducible perceptual-confusion finding.

However, because the natF0 run failed both the catch and natural-baseline validity gates, this result should not yet serve as a formal renderer pass/fail or renderer-unfreeze basis. It should continue to be verified in subsequent valid sessions, including L6-DVI-02.

The P3 / F0 conclusion should be downgraded

In the 385 run, all three P3 trials fell on natural/catch stimuli around 206–262 Hz, so “Run 1 showed a low-F0 concentration” still holds.

But the natF0 run included a P3 on a natural stimulus around 415 Hz, so you can no longer register:

“P3 is a low-F0 phenomenon”
or
“Low F0 is the cross-run explanation for P3.”

The current claim should be limited to:

Run 1 showed low-F0 P3 clustering, but this pattern did not replicate in the natF0 run.

The old catch-failure diagnosis is withdrawn

The previous diagnosis that “the two missed catches were other-class, the stimuli were not in the option pairs, and the listener forcibly assigned them to an option” does not hold.

Trial-level reconstruction shows:

t04 / catch04 stimulus = 得
t11 / catch05 stimulus = 波

Both belong to their registered option pairs; the listener answered “都不是” on both trials, rather than forcibly choosing one of the options.

More importantly, the same two catch stimuli failed with “都不是” in both runs, forming a reproducible catch-specific response pattern.

Therefore, the current registration should be:

Two specific catch stimuli triggered “都不是” in both runs; this pattern is reproducible, but its mechanism cannot yet be attributed to incompatibility between other-class catches and the listener.

Session validity

natF0 run:

DSS = 8/10
catch = 4/6 → below the registered 5/6 threshold
natural baseline = 3/5 → below the registered 4/5 threshold
verdict = NO_VERDICT_SESSIONS_INVALID

Therefore, this run can be used as trial-level exploratory/reconciliation evidence, but it cannot produce a formal DSS perceptual verdict, nor can it alone support a renderer unfreeze.

Next steps

(a) DSS /di/: retain as a substantive research finding pending verification.
The 3/4 cross-run directional stability of di → ba warrants further verification; it should be evaluated together with the remaining L6-DVI-02 sessions and the pre-registered N≥5 criterion.

(b) Catch design: do not delete or replace the current failed items post hoc merely to pass the validity gate.
If the current catch construct or stimulus design is suspected to be problematic, a new catch design, validity thresholds, and their interpretation should be independently pre-registered before the next round of testing. The old run should remain registered as invalid under the original rules.

(c) Renderer: remain frozen.
The current evidence is sufficient to retain /di/→/ba/ as a research hypothesis, but insufficient to authorize a renderer unfreeze.

The single most important revision

I would change the original:

“The other-class catch design is incompatible with this listener”

to:

“Two specific catch stimuli stably triggered ‘都不是’ across both runs, but the cause cannot yet be attributed to incompatibility with other-class catches.”

And change:

“di was stably misattributed to the a-family”

to a downgraded form:

“A cross-run reproducible di→ba directional confusion has been observed, pending verification in a valid session as to whether it reflects a stable perceptual-identity shift.”

This preserves the genuinely valuable di finding while preventing the catch mechanism that has already been overturned by trial-level reconciliation from continuing to contaminate subsequent renderer decisions.

---

Both runs now reconcile end-to-end. Here is the completed report.
Five-layer reconciliation — L6-JUI-01, both runs
Run 2 (natF0, seed 20761006) — all layers green
Layer
HTML seed marker ↔ keys ↔ answers
HTML ↔ keys
Answers
Independent recompute vs score_l6_jui01_out.json
Facts: raw P1 10 / P2 7 / P3 4; DSS 8/10 (ba/bo/bu/de 2/2 each, di 0/2 both → 爸), DSS P3 = 0/10; natural 3/5 (misses t06 ba 415.46, t20 de 262.48); catch 4/6 (misses t04=catch04, t11=catch05, both answered 都不是); verdict NO_VERDICT_SESSIONS_INVALID.
Run 1 (385 Hz, seed 20661006) — recovered from git, reproduces score-of-record
- Keys at f5cbccb/8610bbf seed 20661006 (builder: 20261006 + 400000); archived answers are the byte-identical (R100) answers scored at 8610bbf; run-1 HTML (pre-Amendment-4, no seed marker) ↔ keys 0 mismatches.
- Raw P1 11 / P2 7 / P3 3; P3 = t07 (nat de 262.48), t15 (catch05 bo 206.53), t20 (catch04 de 260.21) — all ≤262 Hz natural cuts, zero on DSS.
- DSS 9/10 (di 1/2: t11→爸, t17→地); natural 4/5; catch 4/6 (same two cuts).
- Independent recompute reproduces the score-of-record exactly: catches 4/6, DSS strict 4/5, natural 4/5.
Corrections to your reconstruction
1. bo is 2/2, not 1/2 — t12 and t19 both answered p1=波 (target). Your t12 "地" misreads p1/p2.
2. Natural = 5 trials, not 4 (nat01…nat05); run-2 P3 on natural = 2/5.
3. DSS total = 8/10, not "9/10" (your own table sums to 7/10). 10/10 chose a character; 8/10 correct.
4. Catch accuracy is derivable — keys carry answer_key_char for all six; both runs = 4/6.
5. Natural identity/F0 mapping is fully in keys (415.46/413.06/260.21/262.48/199.5).
Which conclusions survive
- Conclusion A (di→ba 3/4 cross-run): SURVIVES trial-aligned. di correct 1/4 (run1 t17), →爸 3/4 (run1 t11; run2 t08, t14), both F0 conditions. README's "1/4" figure is correct.
- Conclusion B (all P3 on low-F0 natural): holds for run 1 as registered (262/206/260 Hz, zero on DSS — exactly README line 410). Does not describe run 2: 4 P3s include t06 nat ba at 415.46 Hz (high F0). What does hold in both runs: 0/10 DSS P3, and the same three low-F0 cuts declined in both runs (real_de 262.48, real_de2 260.21, real_bo2 206.53); run 2 adds one high-F0 decline.
New discrepancy: README line 412's catch mechanism is wrong
Claim: failing catches are "other-class… natural cuts of characters outside the option pair… listener force-attributes non-option tokens to offered characters." Facts on both counts:
- t04 = catch04 (real_de2), options 不/得, key 得; t11 = catch05 (real_bo2), options 波/地, key 波 — both stimuli are in their option pairs. DR §83 defines all 6 catches as target-class (rank-2/3 cuts, answer = target char); no "other-class" catch exists in keys or DR.
- The listener answered 都不是 (declined) on both — the opposite of force-attribution. Same for run 1's misses (line 408's version of this claim was already corrected by line 410; line 412 reintroduced it).
Stable true version: the same two physical catch cuts (catch04, catch05) are declined with 都不是 in both runs — low-F0 cuts, consistent with the registered decline pattern, not a comprehension/force-attribution signature.
Minor provenance wart: archive filename tag seed60601006 matches no actual seed (true run-1 seed = 20661006); DR §220 cites that filename, so renaming would need a DR touch.

---

Yes. With this completed report, I would treat the **trial-level evidence base as closed** and make the following final disposition.

### What is now solid

**1. `di → ba` survives.**
The strongest defensible statement is:

> Across the two aligned runs, /di/ was identified as **爸 in 3/4 presentations** and correctly as **地 in 1/4**. The same directional error occurred under both the 385-Hz and ~413-Hz conditions.

That is a real cross-run finding. The `1/4` figure in README §412 is valid.

I would, however, avoid the stronger phrase **“恒定被听成 a 族”**, because 1/4 was correctly identified. “稳定的 ba 方向偏移/混淆” is more precise.

**2. The P3 conclusion must be split by run.**

* Run 1: the low-F0 P3 pattern is valid: all 3 P3s were the ~206–262 Hz natural/catch cuts, 0/10 DSS.
* Run 2: it does **not** replicate as an exclusively low-F0 phenomenon because t06 is a ~415-Hz natural trial.
* Cross-run invariant: **0/10 DSS P3**.
* Also highly reproducible: the same three low-F0 physical cuts were declined in both runs.

So the proper conclusion is no longer “P3 is a low-F0 phenomenon.” It is:

> **Low-F0 clustering characterized Run 1 but was not sufficient to explain Run 2; however, the three specific low-F0 cuts were reproducibly declined across both runs, while DSS stimuli produced no P3.**

That is actually a more interesting result.

### What is definitively overturned

The old catch explanation should be **removed, not merely softened**.

There is no “other-class catch” in the registered design. DR §83 says all six catches are target-class rank-2/3 cuts. And the two failed stimuli are explicitly in their option sets:

* catch04: stimulus **得**, options **不/得**
* catch05: stimulus **波**, options **波/地**

The response was **都不是**, not a forced selection.

So these statements should no longer appear:

> “other 类 catch”
> “non-option characters”
> “force-attribution”
> “什么听起来都像五个元音之一”
> “other 类 catch 与这位听者不兼容”

The stable observation is much narrower:

> **The same two physical low-F0 catch cuts were explicitly rejected (`都不是`) in both runs.**

That is a reproducible behavioral observation, but its mechanism is **not established**.

### One important nuance about the renderer decision

I would **not use the invalid-session status to discard the `di→ba` observation**. The session validity gate answers a different question:

* **Can this run produce a registered perceptual verdict?** → No.
* **Can its perfectly aligned trial-level observations contribute to hypothesis generation?** → Yes.

Therefore the correct status is:

**`di→ba`: retain as a replicated exploratory finding; do not yet call it a renderer defect.**

And:

**Renderer: remain frozen.**

The next evidentiary step should be independent replication under the registered valid-session criteria, rather than changing the renderer in response to this run.

### Provenance wart

The `seed60601006` archive filename is worth fixing, but I would classify it as **metadata/provenance hygiene**, not an experimental-data problem. Since the actual recovered seed is `20661006` and the byte-identical answer artifact establishes the run identity, the underlying reconciliation remains sound. If DR §220 formally names the filename, then correcting it should indeed be a small DR amendment rather than silently renaming the artifact.

**Bottom line:** the report now supports **one strong surviving perceptual finding (`di→ba`)**, **one run-specific P3 finding plus a cross-run invariant (0/10 DSS P3)**, and **one corrected catch observation (repeatable `都不是` rejection of the same two cuts)**. It no longer supports the earlier “other-catch incompatibility” mechanism or a cross-run “low F0 causes P3” conclusion.

Available next action: Create a MD file here in this chat containing the finalized decisions and immediate actions above

