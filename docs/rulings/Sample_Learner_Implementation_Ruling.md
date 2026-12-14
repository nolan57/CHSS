# Sample Learner — Implementation Ruling (Authoritative)

**Document:** Sample_Learner_Implementation_Ruling
**Date:** 2026-11-01
**Status (as ruled, 2026-11-01):** CONDITIONAL GO (revised) — **Gate G0 is BLOCKED**
**Status (current, 2026-11-02 alignment):** G0 **CLOSED IN WRITING** 2026-11-01
(`7aca72f` rd=1.1 unified across design+config, N5 same-take provenance cleared);
**G1 PASS (re-anchored)** same day (`b6be0fa`, evidence
`yueding_012_render/sample_learner_g1_reanchored_out.json`, per Appendix A
Amendment 01 — V2 recalibrated, V3 cleared; flat-region "WIDE"
under-constraint logged, not a gate failure); **G2/G3 PENDING** in order.
**Scope:** Authorizes construction of the Sample Learner under the
Analysis-by-Synthesis (AbsS) per-instance paradigm. This ruling is
self-contained; it is the single source of truth for what may start now
and what is hard-gated.

---

## 0 — Positioning Baseline (non-negotiable frame)

This architecture is **not** a generalizable singing-voice model and does
**not** pursue speaker/timbre cloning. It is a *per-utterance physical
parameter inverter* operating under three coupled axioms:

- **Canonical-phoneme prior = the physical legality anchor.** Each phoneme
  carries a hard range of physically admissible values (formant target
  trajectories, voiced/voiceless excitation type, plosive silence+burst
  structure). This is the *prior*, not a learned model.
- **Sample Learner = per-instance AbsS solver.** Each instance is an
  independent inversion that recovers real source parameters
  (Rd, open quotient, airflow, gain, aspiration) *inside* the legal domain.
  *Amended 2026-12-14 (charter 1.0 §6 S9, §7 item 4):* the method is **not
  prescribed** — L-BFGS is one option; Gauss–Newton, evolution strategies,
  hybrids and a learned proposer are equally admissible. What the axioms
  require is an independent solve per sample, frozen physical quantities only,
  and the result landing inside the legality domain. (The L-BFGS mentions in
  R-3 and R-5 below are read the same way: "the inversion loop".)
- **Per-instance parameters are knowledge assets.** They must be clustered
  into a "phoneme -> physical-parameter distribution" store, not discarded.

**Corollary: no-generalization != no-constraint.** Because external
cross-sample regularization is deliberately removed, overfitting has no
external control. The two *substitute* controls are (a) the canonical-
phoneme legality domain and (b) source-filter decoupling verification. They
are load-bearing and may never be waived.

---

## 1 — The Ruling

1. **R-1 (Overall).** Construction is approved as **CONDITIONAL GO**. The
   blocking defects are local and cheap, not structural; a full NO-GO would
   be disproportionate.
2. **R-2 (Start now).** All green-lit work packages (section 3) need no
   further approval. They do not depend on the unresolved prior-value question.
3. **R-3 (Hard block).** **Not one instance** may enter the L-BFGS inversion
   loop until **Gate G0 is CLOSED in writing** (sections 4, 5).
4. **R-4 (Permanent prohibitions).** The RED list (section 2) is
   constitution-level, enforced across the whole architecture lifecycle, and
   is not schedule-managed.
5. **R-5 (Pre-denied request).** Any proposal to "just start with the scan
   best value, reconcile the prior later" is **pre-denied** by this ruling and
   treated as a red-line violation.
6. **R-6 (Upgrade path unchanged).** This ruling grants "may build / may run
   a pilot once G0 closes." It is **not** a licence to declare success.

---

## 2 — RED List (constitution-level prohibitions)

| ID | Prohibition | Why it is constitution-level |
|---|---|---|
| B1 | Learner may optimize **only** semantic physical source quantities (Rd, OQ, Sq, Ee, airflow, gain, aspiration) | Any latent/embedding/hidden-weight target = clone route |
| B2 | F0 is a **frozen buffer**, never a gradient target | Constrains pitch by construction, not by claim |
| B3 | Duration / syllable boundaries are frozen | Timing must not be back-propagated |
| B4 | Tone / pitch-contour is a fixed input | Contour integrity cannot be gradient-tampered |
| B5 | Source layer is a **physically described** source behind the `SourceModel` seam (`tract/source_model.py`, FE-SRC-01): the LF-RD pulse family stays as the fallback **and the reference**; a self-oscillating physical glottis (mass–spring, mucosal wave, glottal area coupled to the pressure) **may replace it** (owner 2026-12-12, charter 1.0 §3.2). *Amended 2026-12-14 from the literal "remains LF-RD three-phase flow" (charter 1.0 §6 S9); F0 remains a specified input.* | No black-box vocoder / diffusion replacing the source |
| **N4** | **Realization / output-EQ layer is permanently frozen at the canonical config and never enters the gradient** | R6->R8 proved realization is a *net-negative* asset: "naturalness must come from the source, not from output EQ." Letting the learner fit LTAS-alignment / RMS / dynamic-swell / aspiration-level would reproduce the "more-real-looking, processed-sounding" failure |
| **N5** | **The REAL reference used to anchor constraints must be proven the same take/alignment as the rendered target** | AbsS freezes F0/Duration/Tone against the REAL baseline; if the baseline itself is time-drifted, the frozen constraints are anchored to a misaligned target |

A learner fitting *any* realization parameter, or fitting against an
unaligned REAL reference, is judged a **false solution even if the waveform
loss is the lowest**.

---

## 3 — Green-lit Work Packages (start today)

| WP | Deliverable |
|---|---|
| WP1 | Differentiable LF-RD operator + unit tests (F0(t), Rd parametrization) |
| WP2 | Differentiable H2-H1 observable (frozen-f0 constant bin mask -> 1/3-octave envelope dB gap at 2f0 vs f0) |
| WP3 | Proxy-chain / certification-chain dual-chain skeleton |
| WP4 | **"Swap Rd only, hold tract fixed" sensitivity harness** (R1 control) + legality-domain rejection wired into the convergence loop (N1) |
| WP5 | authority/noise pre-check (+ per-instance LTAS tolerance pre-check, R4) |
| WP6 | Canonical-phoneme legality-domain table |
| WP7 | Config-store schema + same-phoneme variance recorder (N2/N3) |
| WP8 | Loss-weight ablation harness (R3) |
| WP9 | Clicks-probe + A/B harness scaffolding (build only, do not judge yet) |

**Critical ordering rule:** the gate logic (WP4 / WP6) must be built **before**
the loop first accepts a fitted value. Retrofitting it as a post-hoc report
makes N1 a dead letter.

---

## 4 — Gate Chain (order is not commutative)

| Gate | Purpose | State now |
|---|---|---|
| **G0** | Prior self-consistency: the per-instance inversion initial Rd is **unified in writing** (1.1, blind-listening-promoted value), not the scan-table best (2.0) | **BLOCKED** |
| **G1** | First-instance acceptance: V2 source-filter decoupling + V3 phoneme legality (construct-fidelity precedence) | Locked until G0 closes |
| **G2** | Batch acceptance: V7 same-phoneme variance clustering | Locked |
| **G3** | Delivery upgrade: V10-V13 (A/B listen, clicks re-probe, exportability, no non-physical artifacts) | Locked |

**A later gate passing while an earlier gate is open is INVALID**, not
"partially acceptable."

**On G0 closure evidence.** A prior blind-listening promotion of rd=1.1
supports the *direction*. It is **current evidence, not permanent proof**
(methodology rule M1, section 6). G0 closes only when the inversion initial
value is written down as 1.1 across the design and config — not "validated
once forever."

---

## 5 — Mandatory Pre-Fit Closures (block the first instance)

1. **R2 unify the initial value (head blocker).** Design prior and config
   must agree on **Rd = 1.1** (blind-promoted, H2-H4 = -2.0 dB harmonic
   balance), NOT the scan-table best (2.0, which sits at the Rosenberg ceiling
   and may be a clipped pseudo-optimum). Until written unification, G0 stays
   BLOCKED.
2. **N5 take / alignment consistency (co-head blocker).** Verify the `.ds` t0
   grid and `real.wav` are the *same take and alignment* (sentence-end drift
   of 1-2 syllables was observed). Render uses ph_dur and is unaffected; but
   the AbsS REAL anchor must be co-aligned or the frozen constraints are
   meaningless.

R1 sensitivity control and N1 legality rejection (WP4) must be live before the
first fit. R3/R4/R6 belong to the implementation ablation set. R7 (A/B,
clicks re-probe) are G3 hard gates.

---

## 6 — Exemption Policy (deliberately asymmetric)

- **Numeric details** (loss weights, tolerances, perturbation percentages)
  may be set provisionally, *provided* the ablation is scheduled and the
  result recorded.
- **G0, V2, V3, N4, N5 are NEVER exempt.**

**Methodology rule M1.** Blind-listening verdicts can reverse within one
round (the same session was read both "LF-RD rejected" and "LF-RD promoted"
hours apart). Therefore every listening-driven promotion must retain the
original blind sheet + dual-track reading, and remains *revocable by the next
blind test*. A promotion may **not** be cited as a permanent PASS credential
for any G gate. The split-review lesson holds: conclusions from a
single-layer review are valid only within the same-layer combination.

Rationale for asymmetry: safety no longer comes from generalization; it comes
from the canonical-phoneme legality domain and source-filter decoupling.
Exempting them saves no time and re-opens the very door the positioning
clarification already shut.

---

## 7 — One-Line Ruling

> **START THE BUILD, HOLD THE FIRST FIT.** Operators, harnesses, gate logic,
> and schema are cleared for construction today; **no instance may enter the
> L-BFGS loop until G0 is CLOSED in writing (Rd unified to 1.1, N5 take
> alignment cleared)**, because this architecture's safety rests on the
> canonical-phoneme legality domain and source-filter decoupling — which must
> be **built first and can never be retrofitted or exempted**.


---

## Appendix A — Amendment 01 (G1 Re-anchor)

An amendment is in force. Full text: `G1_Amendment_01.md`. Net effect on this ruling:

- The G1 "H2−H1 unreachable on frozen geometry" structural limit is **reclassified as a
  pseudo-problem**: part of the human harmonic richness is a non-essential, out-of-singing
  residual (tract idiosyncrasy / capture chain / EQ coloration / momentary instability) that
  a canonical synthesizer should **not** own.
- **Main path:** re-anchor H2−H1 to the **source-controllable relative comb structure**;
  do not chase the absolute level or speaker-specific formant amplification. The heavy
  source/tract decomposition prerequisite is **downgraded** to a one-line target-semantics
  statement in `sample_learner_store.json`.
- **Option 1 (DR: admit formant amplification into the fit) is rejected outright** — no
  reason to touch the anti-clone boundary for a component deemed non-essential.
- **Option 2 (×12 instances)** stays as flat-region hygiene only.
- **N4 reaffirmed:** re-anchoring is a change of target semantics, never a gain patch;
  no output gain/EQ to absorb the dropped richness; trainable θ = {rd, aspiration}.
- **R3 stays OPEN** (unmeasurable until re-anchor restores loss-term competition).
- **G1 remains BLOCKED.** Re-anchor ≠ auto-pass: the first re-anchored instance must still
  clear V2 (source–filter decoupling) and V3 (legal-domain acceptance). Success is still
  recognized only by G1/G2/G3 (R-6). The threshold does not drop.

> **Amended one-line:** Re-anchor H2−H1 to source-controllable relative structure (one-line
> store statement), reject the formant-fit DR, keep ×12 as hygiene, keep R3 OPEN, and
> **G1 stays BLOCKED until a re-anchored instance clears V2/V3.**

---

内容由 AI 生成
