# Sample Learner — Risk Review & Verification

**Document:** Sample_Learner_Risk_Review_and_Verification
**Date:** 2026-11-01
**Verdict:** CONDITIONAL GO — construction approved, **Gate G0 BLOCKED**,
first-instance inversion held.

This document is self-contained and reflects the post-audit state. It carries
the philosophy red lines, the re-scored risk register, the new mandatory
constraints (N4, N5), the methodology rule M1, and the implementation-phase
verification checklist.

---

## 0 — Positioning Baseline

- **No generalization.** Not a singing-voice model; not a timbre/cloning model.
- **Canonical-phoneme prior.** Each phoneme defines a hard physical legality
  domain (formant targets, voiced/voiceless excitation, plosive structure).
  This is a *prior*, not a learned model.
- **Per-instance AbsS inversion.** Each instance is an independent L-BFGS
  fit recovering source parameters (Rd, OQ, airflow, gain, aspiration) inside
  the legal domain.
- **Knowledge accumulation.** Fitted parameters cluster into a
  "phoneme -> physical-parameter distribution" store (interpretable asset).

**Core corollary: no-generalization != no-constraint.** With cross-sample
regularization removed, the only anti-overfit controls are the legality
domain (N1) and source-filter decoupling (R1 control). Both are load-bearing.

---

## 1 — Verdict

- **Philosophy alignment: PASS.** Source remains LF-RD three-phase flow, no
  latent vectors, constraint layer frozen by construction. The boundary
  against DDSP-SVC-style cloning is clear and provable — the architecture has
  no motivation to learn any general voice.
- **Release: CONDITIONAL GO.** Build proceeds; the first instance stays out of
  the inversion loop until G0 closes (prior self-consistency + REAL take
  alignment).

---

## 2 — What Holds Up (real alignment, not box-ticking)

1. **Constraint freezing is construct-level, not declarative.** `f0_t` as a
   frozen buffer, `span` precomputed from `.ds`, tone as contour input — the
   gradient path is structurally removed for B2/B3/B4.
2. **Anti-clone red line is clean.** No `L_clone`; speaker-similarity is an
   external reference only; every loss term traces to a diagnosed physical
   defect.
3. **Differentiable H2-H1 observable.** Frozen-f0 -> constant bin mask ->
   1/3-octave envelope dB gap (2f0 vs f0) turns a discrete harmonic ratio into
   a fully differentiable, more stable quantity than pointwise H1-H2.
4. **Checkpoint selection by pinned observable, not absolute loss.** Avoids
   the low-dimensional non-convex "lowest loss = collapsed optimum" trap.
5. **Proxy/certification chain split + authority/noise pre-check.** A +/-10%
   perturbation must move the main loss > 3 dB, else the parameter has no
   "authority" and is removed — prevents fitting on noise.

---

## 3 — Risk Register (re-scored under the post-audit state)

| ID | Risk | Note / Action | Severity |
|---|---|---|---|
| **R1** | Source-filter coupling compensation | Per-instance has no cross-sample averaging to dilute ambiguity; the learner is *more* inclined to distort Rd to compensate tract-proxy error. The "swap Rd only, hold tract fixed" control is now a **per-instance mandatory gate (V2)**. | **Extreme (top-tier)** |
| **R2** | Prior self-consistency | Design prior vs config still split: scan-table best = 2.0 (Rosenberg ceiling, possibly clipped pseudo-optimum) vs blind-promoted 1.1 (H2-H4 = -2.0 dB tie-breaker). In per-instance mode this initial is reused every time. **Must be unified in writing to 1.1 before any fit.** | **High (head blocker)** |
| **R3** | Loss-weight misalignment | OFF pathology is H1 dominance (dull), but L_h21env weight is only 0.5 vs main multires-STFT 1.0; CMN chain good, but the pinned H2-H1 observable can be averaged away. Run weight-sensitivity ablation. | Medium |
| **R4** | Proxy high-frequency gradient bias | Proxy/certification rate mismatch (22.05k/interp) can inject spurious HF gradients treated as real. Add a per-instance LTAS-deviation tolerance pre-check (proxy vs certification at same theta < tolerance). | Medium-high |
| **R5** | Generalization verification | **Reversed: now an explicit non-goal.** Replaced by N1/N2/N3. | N/A (converted) |
| **R6** | Aspiration as artifact cover-up | Single instance has no "other instances' aspiration is normal" reference; the learner can raise air noise to mask transients (smooth-looking, actually smeared). Tie aspiration ceiling to L_smooth; monitor HNR does not degrade. | Medium-high |
| **R7** | A/B listen / clicks re-probe | Still G3 hard gates; not run = no delivery qualification. | Gate |
| **N4** | Realization layer as a fit degree of freedom | R6->R8 proved realization/output-EQ is a net-negative asset; "naturalness comes from the source, not output EQ." Learner optimizable set must be pure source parameters; realization frozen at canonical, never in gradient. | **Extreme (red line)** |
| **N5** | Corpus provenance / alignment | `.ds` t0 grid vs `real.wav` shows systematic sentence-end drift (1-2 syllables). If the REAL anchor is not the same take/alignment, the frozen F0/Duration/Tone constraints anchor to a misaligned target. Higher than R1: R1 compensates tract error; N5 questions whether the compensated object is even co-aligned. | **High (co-head blocker)** |
| **M1** | Listening verdict can reverse | Same session read both "LF-RD rejected" and "LF-RD promoted." A blind-driven promotion is *current evidence*, not permanent proof. Retain original sheet + dual-track reading; never cite a promotion as a permanent PASS credential. | Methodology |

---

## 4 — Mandatory Constraints (replace the removed generalization control)

- **N1 Canonical-phoneme legality gate.** After each instance converges, verify
  every parameter falls in that phoneme's canonical physical domain (formant
  error, voicing type, Rd legal range). Out-of-domain = false solution even at
  lowest loss. Priority equal to B red lines. Must be **wired into the
  convergence loop**, not a post-hoc report.
- **N2 Cross-instance clustering self-check.** Same canonical phoneme across
  instances should cluster. Wild Rd variance for one vowel directly exposes
  R1 / R4 without needing external data. Log "same-phoneme fit variance" as a
  routine monitor.
- **N3 Parameter knowledge-base.** Per-instance parameters must persist as
  "phoneme -> distribution + CI"; this is a *prior* store, not a generalizer,
  consistent with the philosophy.
- **N4 Source-only freedom.** Learner optimizable set = pure source physics.
  Realization / EQ / dynamic level frozen at canonical, never gradient.
- **N5 REAL reference alignment.** The REAL baseline must be proven same
  take/alignment as the render target before it can anchor any frozen
  constraint.
- **M1 Listening-revocation discipline.** Every listening promotion keeps
  dual-track audit and stays revocable; promotions are not permanent gate PASS.

---

## 5 — Closure Items (priority, pre-code)

1. **R2** unify inversion initial Rd to **1.1** in design + config (head blocker).
2. **N5** clear take / alignment consistency between `.ds` and `real.wav`.
3. **N1** build legality-domain table + rejection wired into the loop (WP6/WP4).
4. **R1** build "swap Rd only, hold tract fixed" sensitivity harness (WP4).
5. Schedule R3/R4/R6 ablations; reserve R7 (A/B, clicks) as G3 gates.
6. Encode M1 into the ruling: G0 rests on "blind currently supports," not
   "blind permanently proved."

---

## 6 — Verification & Gate Checklist (implementation phase; every item needs evidence)

| ID | Check | Evidence required |
|---|---|---|
| V1 | Differentiable LF-RD operator gradient-correct (finite-diff) | Max grad error < tol on Rd/OQ |
| **V2** | Source-filter decoupling: Rd-only swap moves the main loss; tract held fixed | Loss delta per Rd step; decoupling curve |
| **V3** | Post-fit pitch/clicks/register gate — **construct fidelity has precedence**; gate reading only corroborating, and must report its drift vs canonical (pyin reads 77.5c under LF vs 42.5c, an instrument artifact) | F0 phase-integral residual + gate reading & drift |
| V4 | H2-H1 observable differentiable and stable vs pointwise H1-H2 | Gradient norm / variance comparison |
| V5 | authority/noise pre-check removes no-authority parameters | +/-10% perturbation moves main loss > 3 dB or pruned |
| V6 | Per-instance LTAS tolerance pre-check (proxy vs certification, same theta) | LTAS band deviation < tolerance |
| **V7** | Same-phoneme fit variance within band across instances | Variance table per phoneme |
| V8 | H2-H1 / H2-H4 source constraints not averaged away by main STFT term | Loss-term ablation result |
| V9 | Aspiration ceiling coupled to L_smooth; HNR does not degrade post-fit | HNR before/after |
| V10 | Converged parameters remain in physical legal domain (N1) | Per-parameter domain report |
| V11 | A/B listen >= manual-tuning baseline | Blind sheet (dual-track, revocable per M1) |
| V12 | ON-style transient splitting reproduced/eliminated; no new clicks | Clicks-probe report |
| V13 | Parameters exportable as config/sliders; no non-physical artifact kept to lower loss | Config export + artifact audit |

**Gate chain:** G0 (prior self-consistency, **BLOCKED**) -> G1 (V2 + V3) ->
G2 (V7) -> G3 (V10-V13). A later gate passing while an earlier one is open is
INVALID.

---

## 7 — One-Line Conclusion

> This is not a DDSP-SVC clone; it is a correctly constrained physical-parameter
> inverter. After the audit its safety rests entirely on two substitute
> controls — the canonical-phoneme legality domain (N1/N4) and source-filter
> decoupling with a co-aligned REAL reference (R1/N5). Both must be **built
> before the first fit and can never be exempted**; the first instance stays
> out of the loop until G0 (R2 unified to 1.1 + N5 cleared) is closed in writing.
