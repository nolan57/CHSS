# DSS — Layer 6 Redefinition: Human Linguistic Identity via the AX Joint-Unit Instrument (Principal Ruling A)

**Type:** Decision Record (perceptual-layer acceptance re-anchoring; formal principal ruling encoded verbatim)
**Date:** 2026-10-05
**Head at ruling:** `0c50690`
**Status:** ADOPTED — **ALL pre-registration items in §PR-1…PR-12 are FROZEN BEFORE ANY LISTENING.** Nothing in this DR has been listened to at the time of writing. No answer sheet, no stimulus audio, and no score for this gate existed when these items were pinned.
**Demand source:** `docs/reports/DSS_C3new_Definition_Audit_2026-10-05.md` registered option (a): "re-anchor Layer 6 on the AX joint-unit instrument", with C3_new continuing as an R-family diagnostic.
**Demotes (perceptual duty only):** the C3_new isolated-vowel 5-AFC instrument — it is retained as a **renderer diagnostic ONLY**; it no longer carries any Layer-6 acceptance responsibility. No threshold retuning; the historical 0.7 result and the 0.8 bar are ARCHIVED as history (no re-grading, no re-interpretation).
**Does not change:** any machine gate · P0 · P1 geometry (D6/D7 frozen) · the render engine (FROZEN — renders use the adopted certified geometry via the existing render path: PCF-1 carrier post Amendment 1) · the 5-AFC packages and scores as recorded history · the AX instrument DR (`DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md`), whose 54-trial package and verdict stand as measured.
**Git:** no commits from this DR (orchestrator commits).

---

## 0. The ruling (intent encoded verbatim)

**Layer 6 redefinition.** Layer 6 is redefined as **"Layer 6 — Human Linguistic Identity"** with:

1. **Primary Acceptance Assay = the AX Joint-Unit instrument** (same-different on sung CV syllables), at **syllable/字 level**.
2. **Diagnostic Assay = C3_new isolated-vowel 5-AFC — renderer diagnostic ONLY** (historical 0.7 result + 0.8 bar archived; NO threshold retuning; no Layer-6 acceptance responsibility).

**Rationale** (from the C3_new definition audit, `docs/reports/DSS_C3new_Definition_Audit_2026-10-05.md`): the 0.8 bar is historically inherited and was never recalibrated for the 5-AFC task; the natural-control ceiling (0.75) sits below 0.8; the @120 result is constrained by task capacity; C3_new has proven valuable as a diagnostic (it captured the 0.5 → 0.7 aspiration fix) but is decoupled from identity/geometry improvements.

**The proposition Layer 6 must test:** *"Whether this executable joint pronunciation object is still recognized by normal listeners as the target linguistic unit (字)."*

**Theoretical 100% (handled per the ruling):** "The target identity of the canonical joint pronunciation object is defined as 100% preserved; finite-sample experiments must, according to pre-registered statistical rules, demonstrate that there is no systematic identity loss beyond the accepted tolerance, and must compare against the natural canonical reference." This is NEVER stated or scored as "all listeners 100%". Identity preservation is defined theoretically; the experiment tests for absence of systematic loss beyond tolerance, against the natural reference line.

**Three reference lines** (all three are built into every session, §PR-1/PR-4):

| Line | Construction | Role |
|:--|:--|:--|
| **Natural baseline** | real sung CV cuts (natural canonical reference) | the reference DSS must be non-inferior to |
| **DSS canonical** | the executable joint pronunciation object, rendered via the existing render path | the object under acceptance test |
| **Known degraded** | DSS renders with 50% geometry interpolation toward the pre-registered foil vowel | controlled perturbation with known identity loss by construction — the assay's sensitivity control |

**End state:** pre-register (this §PR block) → multi-listener listening → formal GO/NO-GO. This is consistent with the runtime evolution path: 字/syllable → word → sentence → singing (Layer 6 at the 字/syllable stage here; later stages need their own DRs).

---

## §PR Pre-registration items (FROZEN before any listening)

Each item below is an explicit frozen commitment. The builder (`build_layer6_ax_gate.py`), the keys JSON, the ready-out, and the scorer (`score_g1c_real_syl_120.py --package layer6`) mirror these values verbatim.

### PR-1 — Test objects

**(a) DSS canonical** = the 5 PCF-1 vowel 字: b+V CV syllables (V ∈ {a, i, u, e, o}) rendered via the **existing word-example render path** (`render_audition_runtime.build_cv_trajectory` + `render_traj`, onset spec `b` from `dA9_registry.json`, clo 55 / rel 40 / vot 20 / vow 150 ms — the exact 字辨 `g1c_c3syl_build.py` construction), with the nucleus geometry from the **PCF-1 carrier post Amendment 1**: `a44 = clip(B44 @ a19_cm2, 5e-6, 2e-3)` via the same `GeometryAdapter` B-spline projection as `verify_g1c_c1c8_syllable.py`, cross-checked against PCF-1's stored `a44_cm2` (fail-fast). The renderer is FROZEN — no renderer or geometry change of any kind. DSS renders are produced at the specified F0s (PR-3); the production aspiration regime map (kl_renderer F0-regime interpolation, DR `DSS_Renderer_Production_Aspiration_DR_2026-10-04` §5 rev 2) applies automatically.

**(b) Natural canonical** = real sung CV cuts from `rq_gt_pair/real_syl/real_syl_manifest_v2.json`: the **20 cuts** (4/vowel). Per vowel, the batch-1 rank-1 cut and the rank-2 cut are the 10 cuts used in the primary comparisons; all 20 manifest cuts may serve as foil sources where the design needs them (the registered foil pairing is rank-k ↔ rank-k, §PR-4).

**(c) Known degraded** = DSS renders of the **5 vowels with the GEOMETRY INTERPOLATED 50% between vowel v and its pre-registered foil**: `a19_deg = 0.5 · (a19_v + a19_foil(v))` on the two vowels' **certified PCF-1 a19_cm2 vectors**, then `a44_deg = clip(B44 @ a19_deg, 5e-6, 2e-3)` (GeometryAdapter B-spline interpolation between the two vowels' certified a19 vectors — deterministic, DSS-realized, known partial identity loss by construction). Foil map (PRE-REGISTERED, reused verbatim from `DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md` §3.3 — the observed 5-AFC confusion axes):

| v | foil(v) |
|:--|:--|
| a | e |
| e | i |
| i | e |
| u | o |
| o | u |

Degraded renders are built with the same CV construction at the per-cut natural F0 (PR-3) and verified to actually sit between the two vowels' formant space (solver F1/F2 of v, deg, foil recorded as construction evidence in the ready-out; §Step-2).

### PR-2 — Task definition

**AX same-字 / different-字**: each trial plays stimulus **A first, then X**. The listener answers **SAME 字 (同一个字)** or **DIFFERENT 字 (不同的字)**. A is always first; **X may differ in pitch and/or synthesis origin** (natural speech vs DSS render). The judged unit is the **joint unit = the 字** (onset + vowel as one gestalt). The sheet instructions state this explicitly — sung CV syllables, A first, X may be at a different voice pitch or synthesized, judge the syllable as a whole — **no hidden structure**.

### PR-3 — Pitch conditions (X side)

1. **natural-F0-matched** — the DSS render is produced at the natural cut's **own pyin F0** (the renderer supports arbitrary F0; pyin vowel-span median per the batch-1 instrument). The pair is then matched in register by construction.
2. **385 Hz** — the certified identity register.
3. **120 Hz** — the contested low register.

Natural-baseline pairs use the batch-1/2 pitch-shift method on the real cuts (librosa pitch_shift, duration preserved, shift source = pyin vowel-span median, ±24 st clip, RMS 0.10; post-shift pyin |ratio−1| ≤ 0.08 verified).

### PR-4 — Token counts and block structure (96 trials per listener; split-session capable)

| Block | Cell (keys `group`) | Pair | n |
|:--|:--|:--|--:|
| **B1 Natural baseline** | `same_real_385` | (natural_v, shift385(v)) — same token, register differs | 10 |
| | `same_real_120` | (natural_v, shift120(v)) — same token, register differs | 10 |
| | `diff_real_385` | (natural_v, shift385(foil cut)) | 10 |
| | `diff_real_120` | (natural_v, shift120(foil cut)) | 10 |
| **B2 DSS canonical** | `dss_same_natf0` | (natural_v cut, DSS render of v at that cut's pyin F0) | 10 |
| | `dss_same_385` | (natural_v cut, DSS render of v at 385) | 10 |
| | `dss_same_120` | (natural_v cut, DSS render of v at 120) | 10 |
| **B3 DSS foil different** | `dss_foil_diff` | (natural_v cut, DSS render of foil(v) at that cut's pyin F0) | 10 |
| **B4 Known degraded** | `degraded_diff` | (natural_v cut, DSS 50%-interpolated render at that cut's pyin F0) | 10 |
| **Catches** | `catch` | (natural cut, same cut) — identical token, answer SAME | 6 |
| **Total** | | | **96** |

- The 10 natural cuts (rank-1 + rank-2 per vowel) drive B1/B2/B3/B4 one trial each per cell; the B1 foil pairing is the registered rank-k ↔ rank-k rule (a cut of vowel v pairs with the same-rank cut of foil(v)).
- Catches: 6 identical-token pairs — the rank-1 cuts of all 5 vowels + the rank-2 'a' cut (`real_ba`, `real_bu`, `real_de`, `real_bo`, `real_di`, `real_ba_2`), recorded in the keys.
- 96 > 60 → the sheet carries **split-session markers** (Part 1 / Part 2, 48 trials each; the split point is after trial 48 of the shuffled order; a listener may complete the two parts in separate sittings; both parts export into one answers file with the same listener id and seed marker).
- Per-cell n values above are FROZEN; the scorer refuses to score a package whose per-cell counts differ.

### PR-5 — Listeners

- Target **N ≥ 5** for the formal GO/NO-GO (independent listeners; per-listener session independence; **no answer-sheet reuse** — each listener receives a fresh seed, a fresh shuffle, and exports under their own id).
- **Listener 001 (the principal) may run first**; that result is tagged **`PILOT_SINGLE_LISTENER`** and is **directional only**.
- The formal verdict requires the pre-registered N ≥ 5 **or** a **registered reduction decision** (an explicit principal decision recorded in the README decision log before scoring — never a silent reduction).

### PR-6 — Randomization and audit conventions

- **Fresh seed per listener session** (the builder takes `--seed`; the base seed 20261015 is used for the shipped package and recorded in the keys; each future listener session must be rebuilt or re-shuffled with a distinct recorded seed).
- Trial order **shuffled** (uniform over the 96).
- **Neutral trial ids** (`lax_NN`, assigned post-shuffle) and **neutral audio filenames** (`stim_XX.wav`).
- **Neutral export name**: `g1c_layer6_ax_answers.json` (the name is fixed by the ruling; it carries no trial-structure tokens).
- **Leak check 0**: the whole sheet HTML must contain none of the registered leak tokens (kind/register/group/key tokens); the check result is recorded in the ready-out.
- SS12 rules: answers require **listener + ts**; UNATTESTED answers must never be cited as human evidence. Keys live in a **SEPARATED directory** `rq_gt_pair/layer6_ax_keys/` and are never colocated with the sheet.

### PR-7 — Catch trials

**6 identical-token catch trials** (PR-4). **Catch compliance ≥ 5/6 per listener is required; a session failing it is INVALID** (no verdict computed; rates still reported).

### PR-8 — Exclusion criteria (pre-registered)

1. A **session** is invalid (excluded entirely, no verdict) if: catch compliance < 5/6; or any trial unanswered at export (the sheet enforces complete answers); or provenance missing (listener/ts).
2. A **listener** is excluded from the formal panel only for **documented non-compliance** (e.g., catch failure, failure to follow the sheet instructions as logged by the listener or the session record). No other exclusion.
3. **No post-hoc trial exclusion** of any kind. Every answered trial counts.

### PR-9 — PRIMARY endpoint

**DSS-canonical same-字 acceptance rate per pitch condition, compared against the Natural-baseline same-字 acceptance rate at the matched register (paired within listener):**

| Pitch condition | DSS cell | Natural-baseline comparator (per listener) |
|:--|:--|:--|
| natural-F0-matched | `dss_same_natf0` (n=10) | Natural baseline same-token acceptance **pooled over the two register cells** `same_real_385` + `same_real_120` (n=20) — the natural baseline has no natF0 cell by design; the pooled rate is the matched natural reference for per-cut-F0 pairs |
| 385 Hz | `dss_same_385` (n=10) | `same_real_385` (n=10) |
| 120 Hz | `dss_same_120` (n=10) | `same_real_120` (n=10) |

All rates are same-字 acceptance ("same" answered on a same-字 pair). B3/B4 (different pairs) feed the sensitivity line and diagnostics only, never the primary comparison.

### PR-10 — Statistical test

- **Per listener per cell: Wilson 95% CI** on the acceptance proportion (z = 1.960, no continuity correction), reported for every cell.
- **Primary decision on POOLED listeners**: counts are summed over the pre-registered panel (N ≥ 5); the decision statistic is the pooled difference **Δ = DSS_acc − Nat_acc** per pitch condition. The **95% CI of the difference** is reported (Newcombe hybrid-score interval from the two independent Wilson intervals; B2 and B1 cells are independent samples — different trials — so a two-independent-proportions interval is the registered choice; "paired within listener" designates the comparison structure, not a paired-significance test).
- **Non-inferiority margin δ = 0.15** (FROZEN). **A cell is GO iff Δ ≥ −0.15 AND DSS_acc ≥ 0.70 (absolute floor)** — both computed on pooled point estimates; the CI of the difference is reported alongside and must be quoted in any verdict write-up.
- If the formal panel ends up smaller than N = 5 under a registered reduction decision, the pooled decision stands with the reduced n stated plainly in the verdict record.

### PR-11 — GO/NO-GO decision rules (exact verdict strings, FROZEN)

**Step 1 — ASSAY VALIDITY first.** All three must hold on the pooled panel (per-listener catches individually):

1. **Catch compliance ≥ 5/6 for every counted listener** (else that session is invalid, PR-7/PR-8; if fewer than 2 valid sessions remain → `NO_VERDICT_EXECUTION_INVALID`).
2. **Degraded-line rejection ≥ 0.70 pooled** (cell `degraded_diff`: "different" answered, n=10·N). If listeners cannot reject the known 50% identity loss, the assay is insensitive → verdict **`NO_VERDICT_INSENSITIVE`** (no Layer-6 claim either way; the degraded construction evidence is re-examined before any re-run).
3. **Natural-baseline same-字 acceptance at 385 ≥ 0.80 pooled** (cell `same_real_385`) — the natural baseline must itself be healthy. If it fails → **`NO_VERDICT_BASELINE_UNHEALTHY`**.

**Step 2 — Layer-6 verdict** (only when assay validity holds). Per pitch condition (PR-9/PR-10), define cell pass = (Δ ≥ −0.15 AND DSS_acc ≥ 0.70):

| Outcome | Verdict |
|:--|:--|
| All THREE pitch conditions pass (natural-F0, 385, 120) | **`LAYER6_GO`** |
| Any register fails non-inferiority; not the 385-passes-120-only-fails case | **`LAYER6_NO_GO`** |
| 385 passes and ONLY 120 fails (natural-F0 and 385 both pass) | **`REGISTER_RESIDUAL_UNDER_LAYER6`** |

`REGISTER_RESIDUAL_UNDER_LAYER6` **reuses the registered register-residual semantics with a VALID instrument** — and would constitute the **licensed re-open signal for the demoted low-F0 work, per its own DR** (the demotion decision record governs the re-open procedure; geometry-value re-derivation remains its first instrument per the 19→44 experiment).

**Any verdict from a panel with fewer than the pre-registered N is tagged `PILOT_SINGLE_LISTENER` (or `PILOT_N_BELOW_REGISTERED`) and is directional only.**

**The 0.8 number does NOT appear in this DR's acceptance rules.** The audit showed 0.8 was never calibrated for this paradigm; the NO bar here is the pre-registered non-inferiority machinery above (δ = 0.15 + 0.70 absolute floor + the two validity gates), not 0.8.

### PR-12 — Archival

The C3_new **0.7 result and the 0.8 bar are ARCHIVED as renderer-diagnostic history** (`rq_g1c_c3new_score_p1_out.json`, `rq_g1c_c3new_score_out.json`, `verify_ep15_final_go_out.json` stand as recorded). **No re-grading**, no re-interpretation, no threshold edits anywhere. C3_new remains available as a single-variable renderer-realization diagnostic (its proven role); a future C3_new re-listen, if ever run, is a diagnostic readout and carries no Layer-6 acceptance weight.

---

## Scorer and verdict authority

`score_g1c_real_syl_120.py --package layer6` mirrors PR-1…PR-11 verbatim (Wilson CIs, the three reference lines, catch compliance, degraded-line rejection, per-vowel recovery, modal-response check, ATTESTED provenance, pilot tagging, and the exact verdict strings above). Prior packages' scorer paths (`batch1`, `expand`, `natural`, `ax`) are byte-identical — verified by re-run diff.

## Runtime-evolution note

This gate accepts the Layer-6 measurement object at the **字/syllable** stage. Word-, sentence-, and singing-stage acceptance each require their own DRs with the same discipline (pre-register → multi-listener → formal GO/NO-GO) and are explicitly out of scope here.

## Provenance

| Artifact | Role |
|:--|:--|
| This DR | Layer-6 redefinition authority + ALL frozen pre-registration items |
| `docs/reports/DSS_C3new_Definition_Audit_2026-10-05.md` | demand source; audit rationale (0.8 never recalibrated; ceiling 0.75 < 0.8; @120 task capacity; diagnostic value 0.5→0.7; decoupling from identity/geometry) |
| Principal Ruling A (2026-10-05) | the ruling encoded in §0, verbatim intent |
| `DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md` | the AX instrument authority; foil map and shift method reused verbatim |
| `build_layer6_ax_gate.py` + `rq_gt_pair/layer6_ax/` + `rq_gt_pair/layer6_ax_keys/` + `rq_g1c_layer6_ax_ready_out.json` | package + separated keys + ready-out (READY_FOR_HUMAN_LISTENING; NOT scored at build) |
| `score_g1c_real_syl_120.py --package layer6` | scorer computing PR-9…PR-11 |
| `pcf1_canonical_phonemes.json` (PCF-1 carrier, post Amendment 1) + `dA9_registry.json` + `render_audition_runtime.py` + `kl_renderer.py` | frozen render path (FROZEN — no changes) |
| `rq_gt_pair/real_syl/real_syl_manifest_v2.json` | natural canonical cuts |


## Amendment 2 (2026-10-06) — Duration-matched DSS stimuli (principal listener defect report)

**Defect (first-class listener report + quantified):** listener 001 reported "multiple X stimuli are very short, so I default to same." Quantified: ALL 50 DSS-origin X stimuli (dss_same ×30, degraded_diff ×10, dss_foil_diff ×10) are fixed 0.265 s (the render template clo 55 + rel 40 + vot 20 + vow 150 ms), while their natural A references run 0.303–0.710 s — X shorter than A by up to 0.445 s (63%). Real-cut pairs are duration-matched (Δ = 0.0). This is the SAME confound class that invalidated the original G1-C which-real stimuli (duration mismatch, INVALID_CONFOUNDED discipline). Perceptual signature: brief X after full-length A defaults to "same" — polluting degraded rejection (0.3), DSS canonical (flat 0.6), and DSS foil rejection (0.4).

**Fix:** all DSS-origin stimuli are RE-RENDERED with duration matching: the vowel-hold (vow_ms) is extended so the total render duration matches the paired A reference within ±10% (or ±30 ms, whichever is larger). F0 conditions unchanged (natF0-matched/385/120). Degraded stimuli keep the 50% interpolation at the new durations. All re-rendered stimuli re-verified (pyin F0 ratio ≤0.08; duration delta within tolerance; degraded FDTD formants between endpoints).

**Scope:** B2/B3/B4 stimuli rebuilt; B1 natural baseline and catches unchanged; seed refreshed; the pilot session (c09096d) is ARCHIVED as pilot-under-defective-stimuli (its NO_VERDICT_INSENSITIVE stands for that instantiation — the degraded-line verdict may have been depressed by the duration confound and is superseded by the re-pilot). Acceptance rules, δ, floors, and verdict strings UNCHANGED.

---

## Amendment 3 (2026-10-06) — Primary measurement object: ABX anchored identification

**Ruling (principal, 2026-10-06, at head 856c2d7):** the Layer-6 primary measurement object formally changes from "cross-source same/different (AX)" to **"ABX anchored identification" — joint pronunciation unit identity identification**. The AX instrument is retired from primary duty (its packages are archived evidence); the renderer stays FROZEN (renders use the adopted certified geometry via the PCF-1 carrier — no renderer or geometry change of any kind, misattribution guard).

### Registered conclusions (from the valid re-pilot at 856c2d7)

1. **Amendment 2 VALIDATED** — the duration mismatch was a real term. DSS canonical same-acceptance after the fix: natF0 1.0 / 385 0.9 / 120 1.0; non-inferiority vs the natural baseline PASSES all three cells (δ = 0.15 + 0.70 floor).
2. **The AX assay is INVALID/INSENSITIVE as the primary criterion** — timbre saturation: 49/50 DSS-origin trials answered 'same'; degraded rejection 0/10 AND foil rejection (100% vowel change) 0/10. A same/different judgment on synthetic stimuli is dominated by the shared synthetic voice, not by the linguistic identity.
3. **Identification vs same-different DISSOCIATE for synthetic stimuli** — the 字辨 renders-only 5-AFC identified the same vowels 5/5 @120 that the AX assay could not separate. Identification against forced anchors is therefore the registered replacement.
4. **NO renderer changes** — the insensitive result is a property of the instrument, not of the renderer (misattribution guard).

### New primary task (FROZEN definition)

**"Given two natural reference joint pronunciation units A and B, and one DSS executable joint pronunciation unit X, the listener judges whether X belongs to A or B."** The question is which LINGUISTIC IDENTITY X belongs to — the listener must choose between two linguistic-identity anchors heard in-trial. This is immune to the timbre-same bias that saturated the AX assay (there is no 'same' escape answer).

**Theoretical-100% clause carries over unchanged:** P(identify target | canonical joint unit) = 1 is the theoretical identity target. Empirically, GO is NOT "DSS scores 100%": GO is that DSS canonical reaches **non-inferiority to the natural control** under the pre-registered criteria, **clearly outperforms the known-degraded condition**, and shows **no systematic identity confusion**.

### Package structure (FROZEN)

| Package | Content | Role |
|:--|:--|:--|
| **L6-A ABX Joint-Unit Identity** | A = natural identity anchor 1, B = natural identity anchor 2, X = DSS render; answer A/B | the object under acceptance test |
| **L6-B Natural Control** | X = natural recording against the same natural A/B | the natural performance ceiling |
| **L6-C Known-Degraded Control** | X = identity-degraded render (50% a19 interpolation toward the pre-registered foil) | sensitivity line |
| **L6-D pitch/duration conditions** | F0-matched (natF0) / 385 / 120 | register coverage (Amendment-2 duration matching carries over) |
| **L6-E reliability** | catch trials, confusion matrix, per-listener consistency, degradation sensitivity | assay validity |
| **C3_new** | unchanged | renderer diagnostic (Amendment-3 does not touch its archived status) |

### Pre-registration items (numbered, FROZEN before any listening)

1. **Anchor pair set:** 4 adjacent pairs from the registered foil map — **(a,e), (e,i), (u,o), (o,u)** — plus 1 easy control pair **(a,u)**. Anchors = natural cuts of those two 字 from `real_syl_manifest_v2.json` (rank-1 cuts; distinct tokens where possible; the exact cut per anchor is recorded in the keys).
2. **Trial composition (total 56, split at 28 for session fatigue):**
   - **L6-A DSS canonical ×30** — per anchor pair: X = DSS render of one of the pair's two 字, **side-balanced** (X's true identity appears as A half the time, B half the time); pitch conditions natF0-matched / 385 / 120 ×10 each (per pair per pitch: one X = each of the pair's two identities).
   - **L6-B natural control ×10** — X = a natural cut of one of the pair's 字 (different token from the anchors where available); pitch balanced across the three conditions (4/3/3, the maximum balance at n=10).
   - **L6-C known degraded ×10** — X = DSS 50% a19-interpolated render toward the pre-registered foil of its SOURCE vowel (foil map a→e, e→i, i→e, u→o, o→u, reused verbatim). The DEGRADED X's truth is its SOURCE vowel v (the identity it started from); its expected attribution rate is BELOW canonical — that gap is the sensitivity line. Keys record the source vowel and the foil direction. Pitch = the A-anchor's pyin F0; duration-matched to the A anchor.
   - **Catches ×6** — X = literally the A or B anchor token itself (trivially answerable; compliance ≥ 5/6).
3. **Scoring:** per trial correct = the listener chose the anchor matching X's true source vowel. Cells: `dss_abx_natf0`, `dss_abx_385`, `dss_abx_120` (×10 each), `nat_abx` (×10, pooled + per pitch), `degraded_abx` (×10), `catch` (×6).
4. **Statistics:** Wilson 95% CI per cell. **Primary endpoint = DSS canonical attribution accuracy per pitch condition vs the natural control at matched pitch, paired within listener.** Cell pass = (DSS_acc − Nat_acc) ≥ **−0.15 (δ, FROZEN)** AND DSS_acc ≥ **0.70 (absolute floor, FROZEN)**, pooled point estimates. **Sensitivity rule: (canonical pooled − degraded pooled) ≥ 0.20**, else `NO_VERDICT_INSENSITIVE` (again). **Catch compliance ≥ 5/6 per listener else session invalid.** Confusion matrix per anchor pair reported (which vowel X was attributed to).
5. **Verdicts (exact strings, FROZEN):** `LAYER6_GO` (non-inferiority at all three pitch conditions + sensitivity line met) / `LAYER6_NO_GO` (non-inferiority fails at natF0 or 385) / `REGISTER_RESIDUAL_UNDER_LAYER6` (natF0 + 385 pass, only 120 fails) / `NO_VERDICT_INSENSITIVE` / `NO_VERDICT_EXECUTION_INVALID`. **The 0.8 number appears in NO acceptance rule of this gate.**
6. **Listeners:** N ≥ 5 for the formal verdict; listener 001 first = `PILOT_SINGLE_LISTENER` (directional only); formal verdict requires the pre-registered N or a registered reduction decision.
7. **Randomization:** fresh seed per session; side-balance of the true identity across A/B positions counterbalanced and recorded per trial in the keys; neutral trial ids (`lab_NN`) and audio filenames (`stim_XX.wav`); leak check 0 (keys never colocated with the sheet; no structure tokens in the sheet).

### Relation to prior layers

The AX packages (batch AX + Layer-6 AX ×3 sessions) are **archived**: the insensitive branch fired correctly, twice. C3_new's diagnostic role is unchanged. No prior threshold, verdict, or evidence file is re-graded.


## Amendment 4 (2026-10-06) — Anchor duration floor + triple duration matching (principal listener defect report: "部分 B 音频过于短促")

**Defect (first-class listener report + quantified):** anchor-pair durations are uncontrolled — P3/P4/P5 (u,o / o,u / a,u pairs) have ALL anchors at ~0.30–0.33 s (11/11 trials each), P1/P2 mixed (0.30–0.71 s). The confusion hotspots of the ABX pilot (P5 u→a 4/5, P4 u→o 3/5) fall exactly on the short-anchor pairs: a 0.3-s sung vowel is itself hard to identify, so /u/-perceptual-divergence conclusions from the pilot are CONFOUNDED by anchor duration and must be re-measured.

**Fix:** (1) anchor duration floor: every anchor (A and B) total duration ≥ 0.40 s (re-cut from data02_out with vowel-span ≥ 0.30 s where the current cuts are short); (2) triple duration matching: dur_A, dur_B, dur_X within max(10%, 30 ms) of each other per trial; (3) anchors keep rank-provenance; X renders re-matched to the new anchor durations (Amendment-2 rule). F0/pyin/degraded construction rules unchanged. Side-balance rule unchanged; anchor play order randomization (A-B vs B-A) ALSO pre-registered here to address the 66% A-side bias: play order counterbalanced per trial, recorded in keys, answer options remain positional ("第一个参考"/"第二个参考").
**Scope:** anchor re-cutting + X re-rendering + sheet rebuild (fresh seed); pilot c09096d / sessions answers_2 (invalid) / answers_3 (valid pilot, NO-GO under short anchors) all archived; the /u/ perceptual-divergence finding is SUSPENDED pending re-measurement under duration-controlled anchors. Acceptance rules, δ, floors, verdict strings unchanged.
