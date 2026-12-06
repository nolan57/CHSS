# DSS / AI Singing (SS) — Project Progress Brief

**Date:** 2026-10-05 · **Scope:** the 2026-10-05 arc (EP credibility → instrument → iteration registered → iteration EXECUTED: normative closed-loop certification)
**Authority order:** executable evidence → README decision log → consolidating reports → checklists/indices

---

## 1. Executive status

```text
Architecture                     CLOSED / FROZEN (V4.2 baseline; runtime contract EP-12 FROZEN)
EP-15 (6-layer simultaneous)     5 layers GO (Identity · Geometry · H_ref · Renderer · Composition)
                                 Renderer GO under Amendment 2 (numerical-consistency bar
                                 0.010 → 0.020 dB, locked principal ruling; u AMENDED tag)
                                 Perception NO-GO = sole remaining blocker (C3_new 0.7 < 0.8)
CertifiedRealizationSet          BUILT + GATED (2026-10-05, 103f2c1) — a19 re-derived values
                                 certified C1–C5, adopted into PCF-1 (sha 28542a8b3fdf6eac);
                                 gate G1–G7 ALL PASS; e–o F2 ratio 0.524 → 0.9827
G1-C machine syllable suite      C1–C8 at SYLLABLE level PASS (criteria index §18.5)
Human perceptual gate            C3_new 0.7 < 0.8 — sole EP-15 blocker; renderer FROZEN
                                 (no a19/a44/EP-15 changes on account of C3_new = 0.7)
SING-2                           WAIT
C++ ABI                          NOT FROZEN
Next direction                   C3_new DEFINITION AUDIT (2026-10-05 principal ruling) —
                                 before any further renderer/identity work
```

---

## 2. What happened 2026-10-05 (chronological)

| Step | Commit(s) | What |
|:--|:--|:--|
| Lifecycle review | `b3ee688` / `5ad34f4` | project lifecycle + alignment review committed |
| SS12 credibility audit + repairs R1–R10 | `e6ab423` | SS11 defect pattern found mutated (computed verdicts, literal/tautology layer checks); gate structures R1–R10 repaired; EP-15 Perception stale 0.5 → computed 0.7; all gates re-run, no bars moved, FINAL NO-GO unchanged |
| TransitionModel v2 | `2592231` | geometry-derived formants (live waveguide + envelope-maxima picker) adopted under pre-registered DR; endpoint + composition gates real |
| d_id metric + real evidence bundle | `0e9ce1e` | d_id formally registered; EP-14 REAL PRODUCTION_EVIDENCE bundle built; EP-15 Identity layer UNLOCKED (Identity GO) |
| Roadmap reorder + 19→44 attribution + real-syl batch | `2a275b1` | low-F0 F2 work demoted; 19→44 F2-compression attribution experiment (compression NOT representational); real-CV-syllable cut set + @120 package |
| Batch-1 listen | `7a19b36` | @120 floor collapses in mixed-anchor context (real 0/5, render 1/5) |
| Batch-2 matrix listen | `81b22d4` | matrix verdict CHAIN_ISSUE_REGISTER_INDEPENDENT, scope refined to the stimulus/task pipeline |
| Natural-register control | `d6faccc` | PARTIAL 0.75; monotone register gradient 0.75 → 0.55 → 0.30 |
| Principal feedback → AX redesign | — | 5-AFC instrument measured the wrong perceptual unit (holistic 字, not vowel identity) |
| AX package + AX listen | `0b7f7b6` / `5db6e7d` | AX joint-unit same-different instrument built and executed → DIRECTIONAL_NO_VERDICT with structured gradient |
| Iteration registration | — (this doc set) | principal accepted the AX directional result; renderer realization iteration direction registered |
| Third-party alignment review | — (this doc set) | normative closed-loop reframing assessed against development actuality → HIGH ALIGNMENT; confirmed gap: render-compare exists as EP-11 diagnostic, not certification constraint; one DR recommended (`docs/reports/DSS_Development_Alignment_Review_Normative_Closed_Loop_2026-10-05.md`) |
| **Iteration EXECUTED: normative closed-loop certification** | `103f2c1` | DR `docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md` written first; Stage-1 offline certification + Stage-2 adoption: a19 values re-derived against `formants_meas`, certified C1–C5 (ratio-class criteria; absolute-dB excluded per §1.2 #1), adopted into PCF-1 (live sha `28542a8b3fdf6eac`, G5-verified); **Amendment 1** = syllable-render-path carrier unification (nucleus a44 from PCF-1 registry — root cause of the post-adoption C5 cross-geometry FAIL eliminated); **Amendment 2** = FORMAL PRINCIPAL RULING, EP-15 same-family LSD bar 0.010 → 0.020 dB (numerical-consistency gate only; no identity/acoustic/perceptual bar touched; 0.010 archived as pre-amendment reference); `build_certified_realization_set.py` + `geometry_recertification/` + `verify_certified_realization_set.py` (G1–G7 ALL PASS); FULL EP-15 re-run — Renderer GO (a 0.00814 / i 0.00839 / u 0.01125 AMENDED / e 0.00884 / o 0.00741 dB); **FINAL NO-GO preserved, Perception sole blocker** |
| Renderer FROZEN ruling | — (README) | FINAL NO-GO must not be read as renderer failure (5/6 layers GO); **renderer FROZEN** — no a19/a44/EP-15/bar changes on account of C3_new = 0.7; next round audits **C3_new itself** (definition, 0.7 source, 0.8 basis, sensitivity, proxy-vs-discriminability, calibration corpus) before any further renderer/identity work |

---

## 3. Key findings of the day

1. **SS11-pattern mutation fixed.** Verdicts were computed but layer checks carried literals/tautologies; R1–R10 repairs restored real checks (EP-12 now 8 gates, EP-11 five real observation gates, EP-13 SFINAE with negative control). Evidence quality of EP-11/EP-15 repaired — d_id 0.146–0.291 ≤ 0.8 real observations, EP-15 Perception computed from real C3_new data.
2. **d_id registered; Identity GO.** Formal metric (scales 200/300/400 Hz, w_p 0.7 / w_s 0.3) + fail-closed REAL bundle → EP-15 goes from 4 GO + 2 NO-GO to **5 GO + Perception sole blocker**.
3. **TransitionModel v2 is geometry-derived.** The F-11 "cosmetic linear blend" item closed: per-frame formants derived through the runtime waveguide; solver d_id is now a real machine gate.
4. **Compression is not representational.** 19→44 attribution (pre-registered DR): Arm A (production) e–o F2 ratio 0.524, Arm B (44-dof refit) 0.983, **A2 (19-dof refit through the SAME B-spline) 0.983 (d_id 0.002–0.009)** → the compression lives in the REGISTERED GEOMETRY VALUES (a19 inversion/aggregation); evidence AGAINST reopening 19→44; the lever is re-deriving the registered a19 values.
5. **The 5-AFC instrument measured the wrong perceptual unit.** Principal feedback: the sheet never communicated onset structure; the listener's strategy was holistic joint-unit (字) discrimination. Rates re-labeled as holistic-unit floors; instrument redesigned to AX same-different on the joint unit (chance 0.5, no guessing floor).
6. **Under the correct paradigm, the register gradient is real but narrower.** AX: nat→385 **1.0** / nat→120 **0.7** (gradient −0.3) → pre-registered DIRECTIONAL_NO_VERDICT; different-rejection 0.65 ≥ 0.6; catch 4/4. All 3 same-pair failures at 120 are **i (2/2) + a (1)** — high-F2 vowel damaged by 120 Hz harmonic spacing (RQD-2-consistent).
7. **Render vowel-space compression at low register.** Render block: same 5/5, different-rejection **0/5** — adjacent-vowel RENDER pairs at 120 collapse to 'same' while REAL pairs reject at 0.65; consistent with the measured 44% e–o F2 compression.
8. **The registered iteration is EXECUTED and closed the geometry-value gap.** Normative closed-loop certification DR adopted: re-derived a19 values pass C1–C5 (C1 d_id ≤ 0.1, C2 spacing ≤ 0.05, C3 e–o ratio ≥ 0.9, C4 area floor, C5 same-family LSD) and are ADOPTED into PCF-1 — the certified e–o F2 separation ratio is **0.9827** vs the pre-iteration registered 0.524 (authority 0.983), the sharpest machine-side realization residual removed inside the frozen 19-dof B-spline space (19→44 stays deferred). Amendment 1 fixed the dual-carrier root cause (one authoritative a44 source for certification + render chains). Amendment 2 is a properly-scoped numerical recalibration (u PASS_AMENDED_NUMERICAL_TOLERANCE 0.01125 dB ≤ 0.020; all other vowels PASS_ORIGINAL) — Renderer layer GO, FINAL NO-GO preserved with Perception the sole blocker. Render-compare is now a certification constraint (pre-registration gate), not merely an EP-11 diagnostic.

---

## 4. Open items

| Item | Status |
|:--|:--|
| EP-15 Perception (sole blocker) | C3_new 0.7 < 0.8 — **C3_new definition audit is the next work** (principal ruling 2026-10-05); bar unmoved; renderer FROZEN meanwhile |
| C3_new definition audit | NEXT — audit the metric's mathematical definition, source of the 0.7, the 0.8 threshold basis, sensitivity to identity/geometry/renderer, proxy-vs-genuine-discriminability, redundancy with acoustic metrics, calibration-corpus representativeness — before any further renderer/identity work |
| CertifiedRealizationSet | CLOSED for v0 (G1–G7 PASS, adopted sha `28542a8b3fdf6eac`); future style variants = new candidates under the same C1–C5 certification |
| @120 sub-gate semantics DR | partially served by the AX joint-unit DR; residual scope recorded |
| Render response-bias watch | flat-'u' signature in batch-2 renders; modal-response check now in every scorer |
| EP-12P ABX provenance | UNATTESTED — must not be cited as human perceptual evidence |
| F0(t) glide noise parameter | open engineering item |
| Old-history credential literal | recorded (pre-EP-arc history); not blocking |

---

## 5. Next work: C3_new definition audit (renderer FROZEN)

**Executed this arc:** the registered renderer realization iteration is DONE — geometry-value re-derivation lever pulled (certified + adopted, e–o ratio 0.9827), carrier unified (Amendment 1), EP-15 re-run (Renderer GO under the locked Amendment 2 ruling), evidence chain committed (`103f2c1`).

**Next (principal ruling 2026-10-05):** the FINAL NO-GO must not be read as a renderer failure — 5/6 layers GO, and the renderer is **FROZEN** (no a19/a44 changes, no EP-15 changes, no 0.020 dB bar changes on account of C3_new = 0.7). The next round audits **C3_new itself**: its mathematical definition, the source of the 0.7, the 0.8 threshold basis, sensitivity to identity/geometry/renderer layers, whether it tests genuine perceptual discriminability or a proxy, redundancy with acoustic metrics, and calibration-corpus representativeness — before any further renderer/identity work, to avoid misattributing a perception-gate issue to lower layers.

Perceptual anchors standing for any future realization work: AX joint-unit render-block different-rejection; i-specific damage at 120 (2/2 i-cuts). Eventual human gate: **C3_new re-listen ≥ 0.8 — the only remaining EP-15 blocker** (bar unmoved). Constraints: 19→44 DEFERRED (evidence against reopening); low-F0 aspiration work demoted; cross-layer compensation FORBIDDEN.

---

*Evidence files for every claim are committed next to their scripts under `DSS_project/` (see `PROJECT_ARTIFACT_INDEX.md`); decisions are logged in the root `README.md` decision log.*
