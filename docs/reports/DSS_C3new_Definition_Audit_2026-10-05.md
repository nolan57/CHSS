# C3_new Definition Audit (2026-10-05)

**Type:** Assessment audit — answers the seven questions of the third-party EP-15 review (`docs/reviews/Third_Party_Review_EP15_Renderer_Closed_Loop_2026-10-05.md`), registered as its demand source.
**Demand source:** `docs/reports/DSS_EP15_ThirdParty_Review_Disposition_2026-10-05.md` §4.
**Method:** definition and code read directly; every quantitative claim below was read from committed evidence at git `0c50690` (`DSS_project`). No gate, bar, threshold, or code was touched; the renderer/identity freeze stands.
**Verdict up front:** C3_new as instantiated is a **sensitive diagnostic but a currently non-actionable absolute gate** — the sole EP-15 blocker rests on a bar that was *carried over* to a new task semantic without re-calibration, on an instrument whose measured ceiling (0.75, natural register, this listener) sits below that bar. A principal ruling on instrument/bar semantics is required **before** any further re-listen.

---

## Q1 — The mathematical definition of C3_new

**Authority:** `docs/design/DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_2026-10-03.md` (ADOPTED 2026-10-03); implemented by `rq_g1c_c3new_build.py` (sheet) + `rq_g1c_c3new_score.py` (scorer).

**As implemented:**

- **Task:** 5-alternative forced-choice vowel identity — *"Which vowel do you hear? (intended phoneme agreement)"*, options {a, i, u, e, o}; chance = 0.2. Explicitly **not** "which is human".
- **Stimuli:** 10 rendered isolated vowels — 5 at natural corpus F0 (`c3_re`, pyin F0 ratio 1.0, corpus register 234–412 Hz) + 5 at 120 Hz (`c3_120`), one token per vowel per register, shuffled (seed 20261006 / _p1 re-render on production-aspiration stimuli).
- **Score:** `rate = correct / n` over n=10, with per-source breakdown; **bar = 0.8**; `PASS = rate ≥ 0.8`. UNSURE answers are excluded from the numerator (counted in `unsure`), none occurred.
- **Provenance:** listener = principal, pre-registered, SINGLE_LISTENER; scoring requires listener + timestamp (SS12 rule).

**Formal gaps found (facts, not verdicts):**
1. No registered uncertainty quantification — the scorer reports a raw proportion with no binomial CI/test. For reference: P(≥8/10 | chance 0.2) ≈ 7.8e-5, so 0.8 discriminates from chance; the gap is not statistical significance but that a pass/fail on n=10 × 1 listener carries no reliability bound.
2. "Matched real-vs-render conditions" from the DR text is not part of the scored sheet — the C3_new sheet is **renders-only**; real anchors entered only in the separate anchor diagnostic.

## Q2 — The source of the 0.7 value

`rq_g1c_c3new_score_p1_out.json` (2026-10-04T04:23:00Z; 10/10 answered; listener principal pre-registered):

| Source | Result |
|:--|:--|
| c3_re_natural (5 trials) | **5/5 = 1.0** |
| c3_120_matched (5 trials) | **2/5 = 0.4** (errors i→e, u→e, o→e — all converge on **e**) |
| **Total** | **7/10 = 0.7 → INSUFFICIENT** vs bar 0.8 |

- Run-1 (`rq_g1c_c3new_score_out.json`, 2026-10-04T03:27Z, pre-aspiration-fix stimuli): **5/10 = 0.5** (natural 3/5 · @120 2/5; e↔o-dominant).
- The 0.7 enters EP-15 Layer 6 **computed fail-closed** from this file (SS12 repair) — the chain from answers → score → gate check is intact and reproducible.
- The 0.4→1.0 split is the entire signal: **every residual miss is at 120 Hz**, and every @120 miss answers **'e'** (both runs).

## Q3 — Why 0.8 is a fixed threshold

**Genealogy (traced, not assumed):**

1. Original C3 (realism family): *"correct identification of the human recording ≥ 0.8"* — in force since the G1-C program's @385 close (4/5 = 0.80 PASS, `DSS_G1C_385_Production_Close_2026-10-03.md`).
2. Semantic-revision DR (2026-10-03): changed the **semantic** (who-is-human → is-the-phoneme-realized) and explicitly **kept the number** — *"Bar 0.8 stays strict"*; *"does not lower or raise the 0.8 number"*; bar change listed under **Forbidden** in the builder/scorer ever since.
3. No document anywhere registers a calibration of 0.8 **for the 5-AFC articulation semantic** (searched 2026-10-05): no binomial basis, no pilot-derived standard, no listener-panel norm.

**Audit finding:** 0.8 is a **carried convention, not a calibrated parameter** for the task it now gates. Under the old 2-choice realism semantic it was already a loose convention (4/5 at n=5 has p ≈ 0.19 under chance 0.5); under the new semantic it is statistically discriminating but its **absolute-quality basis was never established**. The 2026-10-05 natural-control listen then measured the instrument's real ceiling at **0.75** (natural register, unshifted real cuts) — i.e., the bar sits above what this instrument could certify for this listener even at the production-relevant register, on real speech. (Caveat recorded at the time: the 0.75 control used real corpus cuts, not renders; and the e/i onset gap is documented. It bounds the *task*, not the renderer.)

## Q4 — Sensitivity to identity / geometry / renderer

| Variable | Evidence | C3_new sensitivity |
|:--|:--|:--|
| Renderer realization state | 0.5 → 0.7 across the aspiration fix (single-variable re-render); `g1c_c3new_confusion_out.json`: wrongly-identified stimuli systematically darker (HF 3–8k delta −17.35 vs −12.07 dB) with ~2× F2 render-real deviation (404.8 vs 219.6 Hz) | **HIGH — and coherent** (errors track machine-measurable realization defects) |
| Register (@120 vs natural) | Both runs: @120 = 0.4 while natural moved 0.6 → 1.0; all @120 errors converge on 'e' | **DOMINANT** — the entire residual signal is register-dependent |
| Identity / geometry | C1 identity 6/6 @385; Gate B 50/50; EP-11 d_id post-adoption 0.0017–0.0086; normative closed-loop closed the e-o F2 residual (0.9827) — yet @120 stayed 0.4 | **LOW / demonstrated-decoupled**: the anchor diagnostic showed real pitch-shifted speech @120 = 0.4 — the floor is a property of the register+task, not of the render |

**Conclusion:** C3_new behaves as a **renderer-realization × register sensor**; it is demonstrably blind to (i.e., not measuring) the identity/geometry axes that EP-15 Layers 1–3 certify.

## Q5 — Genuine perceptual discriminability, or a proxy?

**A proxy, with measured limits.** What it tests: vowel-category labeling of **isolated sung vowels** by one listener. What production needs: perceptual correctness of the executable phoneme **in articulation context**.

Measured instrument properties (all pre-registered, committed):

- **Real @120 floor** (anchor diagnostic): 0.4 ≈ chance-adjacent on real speech → at 120 Hz the task cannot discriminate render quality at all.
- **Syllable context restores signal** (字辨): same renders @120 scored 5/5 in CV-syllable context → the isolated-vowel deficit is a **task property**, not a production defect.
- **Instrument ceiling** (natural control): 0.75 PARTIAL at natural register on real unshifted cuts → the 5-AFC-on-sung-syllables design cannot certify 0.8 for this listener at any register.
- **AX joint-unit** (redesigned instrument): valid (catch 4/4, same-acceptance nat→385 = 1.0, different-rejection 0.65) and measured nat→385 = **1.0** vs nat→120 0.7 — i.e., under a valid joint-unit instrument, the production-relevant register is at ceiling.

**Conclusion:** C3_new (isolated-vowel 5-AFC) is a **proxy with a measured ceiling below its own bar**; the AX instrument exists, is validated, and shows the system at 1.0 where the isolated-vowel instrument showed 0.6–0.7.

## Q6 — Redundancy with earlier acoustic metrics

**Partially redundant — by construction of the error mechanism.** The corroboration analysis (`a02c7a8`) showed the labeling errors track quantities the machine gates already measure: HF darkness (G1-R / RQD family) and F2 deviation (EP-11/EP-09 formant realization). EP-15 Layer 6 separately requires G1-C identity GREEN, G1-R renderer GREEN, contextual listening executed — all satisfied — so the **incremental information of C3_new over the machine layer is concentrated in the @120 register**, where Q4/Q5 show the instrument is least valid.

Not *fully* redundant: no machine gate observes human category-labeling behavior, and C3_new's 0.5→0.7 response to a single-variable renderer change proved its diagnostic value (it caught what the spectral bar alone had not closed perceptually). Its right role is demonstrably **diagnostic/comparative** (A/B between two render states), where register and instrument are fixed; its role as **absolute release gate** is where redundancy and validity limits bite.

## Q7 — Is the calibration corpus sufficiently representative?

**No — narrow on every axis, by design and by record:**

| Axis | C3_new package | Gap |
|:--|:--|:|
| Inventory | 5 vowels (a/i/u/e/o), 1 token each per register | no consonants, no syllable context in the scored sheet; oe/yu pending geometry |
| Registers | natural corpus F0 (234–412 Hz) + 120 Hz | 385 Hz appears only in side instruments; the failing register (120) is the least production-relevant and the one where real speech also fails |
| Source diversity | renders only (scored); real anchors only in the separate diagnostic | scored sheet never presents real speech |
| Listeners | 1 (principal, pre-registered) | no panel, no inter-listener agreement/ICC |
| Statistics | n=10 per session, 2 sessions | no repetitions of items; no reliability bound; no floor/ceiling normalization |

Each later instrument (anchor → 字辨 → natural control → batch-1/2 → AX) was **motivated by a representativeness gap in this package** — which is itself the record that the corpus was known-narrow at build time and the package was built for speed of first signal, not for release-grade calibration.

---

## Synthesis

| Question | Answer in one line |
|:--|:--|
| Q1 definition | 5-AFC vowel identity on 10 isolated rendered vowels, rate ≥ 0.8; no registered uncertainty quantification |
| Q2 0.7 source | `_p1` listen: natural 5/5 + @120 2/5 (all misses → 'e'); computed into EP-15 fail-closed |
| Q3 0.8 basis | carried over from the old realism bar; **never re-calibrated for the new semantic**; instrument ceiling later measured at 0.75 |
| Q4 sensitivity | high to renderer state and register; demonstrated-decoupled from identity/geometry |
| Q5 discriminability | proxy (isolated-vowel labeling); valid AX successor exists and reads 1.0 at the production register |
| Q6 redundancy | partially redundant with G1-R/RQD/EP-11 machine axes; unique only as a human-labeling sensor; strongest as a diagnostic |
| Q7 corpus | not representative for a release gate (5 vowels · 1 token · 2 registers · renders-only · 1 listener · n=10) |

**The sole EP-15 blocker is therefore not currently actionable as instantiated:** re-listening against C3_new-as-is cannot produce a PASS at any register for this listener (ceiling 0.75 < bar 0.8), and that ceiling is a property of the instrument, not the system.

## Recommendations (for principal ruling — each requires its own DR if adopted; **no bar is moved by this audit**)

1. **Re-anchor the Layer-6 articulation check on the validated AX joint-unit instrument** (`5db6e7d`): it already measured nat→385 = 1.0 under pre-registered bands; a C3_new-successor gate on AX semantics with its own pre-registered bar would be instrument-valid where C3_new is instrument-limited. (This is the option most consistent with the already-adopted syllable-level gate-semantics DR and the C1–C8 syllable-suite PASS.)
2. **If the isolated-vowel semantic is to be kept**, calibrate a new bar from instrument-floor/ceiling data (real-speech floor + natural ceiling per register) under a dedicated calibration DR — never by retro-fitting this audit's numbers.
3. **Either way, the next re-listen must not be run against C3_new-as-is** — doing so would repeat a measurement against an instrument that cannot fire, and risks manufacturing a false renderer/identity signal (the exact misattribution the third-party review warned about).
4. C3_new's proper continuing role is the one it has already proven: **single-variable renderer diagnostic** (0.5→0.7), under frozen instrument conditions, reported in the R-family, not the production gate family.

**Boundaries honored:** renderer FROZEN (no a19/a44/EP-15/0.020 dB changes); bar 0.8 untouched; no historical re-grades; no gate code modified; assessment only.

---

*Evidence base: `rq_g1c_c3new_build.py` · `rq_g1c_c3new_score.py` (+`_p1`) · `rq_g1c_c3new_score_out.json` (0.5) · `rq_g1c_c3new_score_p1_out.json` (0.7) · `g1c_c3new_confusion_out.json` · `rq_g1c_taskb_c3_rebuild.py` · `verify_ep15_final_go_out.json` · DRs: C3 semantic revision 2026-10-03 · production aspiration 2026-10-04 §5 · syllable-level gate semantics 2026-10-05 · anchor diagnostic 2026-10-04 · AX joint-unit 2026-10-05. Git `0c50690`.*
