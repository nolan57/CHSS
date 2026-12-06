# External-Literature Review Disposition (2026-10-06)

**Review under disposition:** `docs/reviews/Third_Party_Review_External_Literature_Audit_2026-10-06.md` (received as `Outside the DSS proj.txt`, 2026-10-06 14:17).
**Method:** content compared against the project's registered state at git `0c50690`; the review's claims are rated for (a) factual alignment with project evidence and (b) novelty vs. what the project has already registered/executed.
**Authority note:** this disposition changes no gate, bar, frozen contract, or ruling.

---

## 0. Overlap determination (first finding)

The review's text is **already incorporated in the project**: `docs/reports/Why_Registered_a19_Geometry_Values_Are_An_Error_Source.md` (registered 2026-10-05) contains the same analysis near-verbatim — the mean-geometry non-linearity section, the "F1/F2/F3 cannot uniquely determine the vocal tract" section, the 19→44 external-precedent section, the inverse/forward mismatch section, and the A–F external-knowledge audit list with the identical five-column tracking-table template and closing recommendation. The received file is the standalone original of the analysis the project already absorbed; this disposition rates it against what has happened since absorption.

## 1. Claim-by-claim ratings

| # | Review claim | Project state | Rating |
|:--|:--|:--|:--|
| 1 | The phenomena DSS observes (non-uniqueness, averaging non-linearity, F1/F2/F3 insufficiency, inverse/forward mismatch, low-F0 observability, …) are classical, externally-studied issues — maturity table | Informational literature claim; **consistent** with the project's own ranked cause list in the a19 report (6 categories, same ranking: averaging #1) | **ALIGNED** (informational; not repo-verifiable, no contradiction) |
| 2 | **Averaging geometry is the priority item**: F(mean(a)) ≠ mean(F(a)); a canonical a19 aggregated over speaker/register/context can produce an F2 existing in no real sample — consistent with the e/o compression | Already the project's ranked-#1 cause (a19 report §1); D5 confirmed singer-shared core; the e-o compression was the measured residual | **ALIGNED — already incorporated** |
| 3 | F1/F2/F3 insufficiency → identity should carry BW/Q, envelope, higher resonances, uncertainty, distribution/exemplars | **Already frozen before this review**: IdentitySet with canonical/exemplars/clusters/uncertainty (EP-01/EP-02), d_id with ratio-class weights, evidence-bundle schema fields for BW/Q (null-with-reason where unmeasured) | **ALIGNED — adopted in advance** |
| 4 | 19→44 low-dimensional sufficiency is a mature external question; DSS's own 19-D refit (0.983) cleanly falsifies representation-capacity failure — do not reopen 19→44 over a visible geometry error | Exactly the attribution DR outcome (`2a275b1`, `DSS_19to44_F2_Compression_Attribution_Experiment_DR_2026-10-05.md`): compression NOT representational; 19→44 DEFERRED stands | **ALIGNED — already falsified in-house** |
| 5 | Inverse/forward mismatch is classical; audit **under which forward configuration the registered a19 was originally produced** | a19 report cause #3; since then **bypassed by construction**: the normative closed-loop re-derivation ran on the production forward instrument itself (runtime KL waveguide, TransitionModel-v2 solver, EP-06 dual-solver H_ref provenance) — the re-derived values cannot suffer inverse/forward mismatch by construction; solver provenance is recorded in the evidence bundle | **ALIGNED — the proposed audit question is already answered for the current carrier** |
| 6 | No external paper can supply the specific corrected values; correct workflow = external failure modes → DSS experiments → new registered geometry (NOT "literature says averaging is bad → stop using means") | Exactly the normative closed-loop DR's structure (C1–C5 pre-registered criteria; identity authority fixed; loop re-derives geometry values only) — **executed** `103f2c1`: e-o ratio 0.524→0.9827, d_id 0.0017–0.0086, adopted + full cascade re-run | **ALIGNED — executed** |
| 7 | **Recommendation:** perform the external-knowledge audit now (A–F literature mapping + tracking table: external evidence? / literature prediction? / DSS tested? / agree-disagree? / remaining experiment), because it should determine the next re-derivation's inversion objective | **Not yet executed.** No tracking table exists in the repo. It is a documentation/research task with zero gate or code impact; it would inform any FUTURE re-derivation objective (none is currently registered — renderer frozen, EP-15 blocked only on Perception semantics) | **STANDING — registered as candidate next work (below)** |

## 2. Synthesis

The review is a **re-statement of analysis the project has already registered and, in large part, already executed**: its mean-geometry priority matches the project's own #1 ranked cause; its richer-identity prescription predates the frozen IdentitySet/d_id architecture; its 19→44 caution matches the in-house falsification; its provenance-audit question is answered by construction for the current adopted carrier; and its "external modes → DSS experiments → registered values" workflow is precisely the normative closed loop that closed the e-o residual at 0.9827.

The single standing item is the **external-literature audit itself** (A–F mapping + tracking table). Its stated motivation — "determine the inversion objective for the next Geometry-Value Re-Derivation" — is currently **latent**: no next re-derivation is registered (renderer frozen; EP-15's sole blocker is the C3_new instrument-semantics question, per `DSS_C3new_Definition_Audit_2026-10-05.md`). The audit's highest-value near-term use is instead as **reference armor for the frozen decisions**: each of the 14 maturity-table rows can be anchored to a citation set so that future reviews do not re-litigate settled questions (averaging, F1/F2/F3 sufficiency, 19→44) from first principles.

## 3. Disposition

1. **No decision changes.** Zero gates, bars, thresholds, or frozen contracts are created, moved, or reopened.
2. The review is filed at `docs/reviews/Third_Party_Review_External_Literature_Audit_2026-10-06.md`; its content was already registered via the a19 report — this disposition records the standalone original and the post-absorption state.
3. **Candidate next work (owner decision required):** *external-knowledge cross-check audit* — build the A–F tracking table (external evidence / literature prediction / DSS-tested / agree-disagree / remaining experiment), anchored on the 14-row maturity map, with priority use = citation armor for the frozen decisions (mean-geometry, F1/F2/F3-sufficiency, 19→44-deferral, inverse/forward provenance) rather than a driver for any new re-derivation. If a future re-derivation is ever registered, the table then serves its originally stated purpose (inversion-objective selection). No DR is created until the owner elects to schedule the work. → **EXECUTED 2026-10-06 (owner instruction):** `docs/reports/DSS_External_Knowledge_Audit_2026-10-06.md` — A–F table delivered and extended to all identity/rendering knowledge domains (A–M); assessment-only, zero decision changes; registered in README decision log + doc map, PROJECT_ARTIFACT_INDEX, lifecycle review Rev 3 addendum 4.
4. Registered in the README decision log, document map, and artifact index (this round).

## 4. Verdict

**ALREADY INCORPORATED — independent consistency confirmed; one standing candidate-work item registered.** The review's analysis matches the project's own ranked root-cause assessment and its executed remediation; nothing in it contradicts committed evidence; the only unexecuted element (the literature audit) is now on the registered candidate list pending owner decision.

**Update (2026-10-06): the standing item is EXECUTED** — `docs/reports/DSS_External_Knowledge_Audit_2026-10-06.md` (see §3.3). The verdict above stands: the audit confirms independent consistency (every committed DSS result agrees with external speech science; no contradictions found) and closes the candidate-work item.

---

*Postscript (same day, 2026-10-06):* subsequent Layer-6 perceptual-gate work advanced independently of this disposition (valid re-pilot NO_VERDICT_INSENSITIVE / timbre saturation `856c2d7`; Ruling A continued → ABX anchored identification as the Layer-6 object, DR Amendment 3 `7538561`; ABX pilot LAYER6_NO_GO with the machine-exact-but-perceptually-divergent /u/ datum `7408a40`; Amendment 4 duration-confound suspension + corpus re-cut `73056f1`; a further scored session left uncommitted at the time of writing). None of this alters the disposition verdict; it supersedes only the parenthetical context that "EP-15's sole blocker is the C3_new instrument-semantics question" — the Layer-6 thread has since become the live perceptual-gate track under its own DR series (`docs/design/DSS_Layer6_AX_Joint_Unit_Perception_Gate_DR_2026-10-05.md`, Amendments 2–4).
