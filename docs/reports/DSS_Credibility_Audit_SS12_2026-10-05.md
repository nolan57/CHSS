# DSS Credibility Audit SS12 — 2026-10-05 (EP Arc + Perceptual Chain + Frozen Contracts)

**Date:** 2026-10-05 · **Scope:** Extreme-Precision arc (EP-01..EP-15 gate implementations and evidence), the perceptual evidence chain (C3_new / ABX / 字辨 / @120 anchors), the frozen contracts (EP-12/13/14, Stage-2 seam, PCF-1), and doc-vs-evidence consistency across the root indices
**Baseline:** `DSS_Credibility_Audit_2026-10-02.md` (SS10) + `DSS_Credibility_Audit_2026-10-04.md` (SS11)
**Method:** read-only audit, 4 parallel tracks (§2); repairs R1–R10 executed in `DSS_project/` after the audit pass and re-run to reproduction (§5)

---

## 1. Verdict in one paragraph

**Conditionally credible.** The top-level verdicts of the EP arc are honestly computed — every gate script does evaluate its measurements and the FINAL NO-GO is real (Identity `identity_metric` MISSING; Perception C3_new below the unmoved 0.8 bar). But the SS11 defect pattern **mutated rather than disappeared**: where SS11 found hardcoded top-level verdicts, SS12 found the layer checks *inside* otherwise-computed gates carrying literals, tautologies, self-round-trips, and placeholder values. Concretely: EP-15's Perception layer was a stale hardcoded 0.5, EP-11's authority/composition "d_id = 0.0" were self-comparison tautologies, EP-13's C++ invariants were unconditional `true`, EP-12 froze unconditionally and verified invariants by docstring grep, and EP-14 validated a bundle it had just created from itself with placeholder shas. None of these flipped a top-level verdict — but several headline claims were overstated until repaired. All repairs R1–R10 are executed and reproduce; no bars were moved; FINAL NO-GO is unchanged.

## 2. Method — 4 parallel audit tracks

| Track | What was audited | Against |
|:--|:--|:--|
| T1 — gate implementations | every `verify_ep*.py` / `verify_identity_*.py` / `verify_kl_*.py` / `verify_geometry_inversion.py` / `verify_reference_acoustic.py` for the exact class computed-verdict / literal / tautology / self-round-trip | committed evidence JSONs |
| T2 — perceptual evidence chain | C3_new run-1 vs `_p1`, ABX 20/20 provenance, 字辨 stimulus validity + the pre-registered slip-diagnosis matrix, @120 anchor caveat | committed score JSONs + audio |
| T3 — frozen contracts | EP-12 authority sets + invariant checks, EP-13 C++ invariants, EP-14 bundle hashes, `stg2_seam_contract.json`, PHN_DIM, PCF-1 freeze constants, solver_provenance cross-labels | source code + committed manifests |
| T4 — doc consistency | README decision log, `VERIFICATION_CRITERIA_INDEX.md` §17/§18, `PROJECT_ARTIFACT_INDEX.md` §1.11, stage reports | evidence JSONs (claim wording vs claim bound) |

## 3. Findings

| ID | Severity | Finding | Evidence |
|:--|:--|:--|:--|
| F-01 | HIGH | EP-15 Perception layer hardcoded a stale 0.5; 5 checks were `ok=True` literals; the cross-compensation check was decorative | `verify_ep15_final_go.py` (pre-repair) |
| F-02 | HIGH | EP-11 authority/composition d_id = 0.0 were self-comparison tautologies presented as computed conservation gates | `verify_ep11_identity_conservation.py` (pre-repair) |
| F-03 | HIGH | EP-13 C++ `CheckI1–I6` were unconditional `true`; `eng_runtime_contract.cpp` contained a dead `&& true` ladder | `cpp/runtime_contract.h`, `cpp/eng_runtime_contract.cpp` (pre-repair) |
| F-04 | HIGH | EP-12 declared FROZEN unconditionally; invariant check was a docstring grep; READ-set check was a tautology | `verify_ep12_runtime_contract.py` (pre-repair) |
| F-05 | HIGH | EP-14 default invocation created the bundle then validated it (self-round-trip); bundle carried placeholder shas (`a1b2c3d4e5f67890`, `fedcba9876543210`) | `verify_ep14_evidence_bundle.py`, `evidence_bundle_demo/` |
| F-06 | MEDIUM | solver_provenance recorded FD_vs_Webster 0.008 / FD_vs_KL 11.0 — cross-labeled garbage producing an apparent contradiction (real: 0.008 is the same-family identity, 11.0 is the cross-family diagnostic) | `evidence_bundle_demo/solver_provenance` vs `kl_identity_preservation_out.json` + `reference_acoustic_out.json` |
| F-07 | HIGH (citation) | ABX 20/20 = 1.0 lacks attestable human provenance (answers carry no timestamp/listener; answer keys colocated with the sheet) yet was being cited as perceptual evidence | `score_ep12p_abx.py` output, pre-repair |
| F-08 | MEDIUM | 字辨 stimuli F0 never verified against target (validity gap); the be_385→a slip was never machine-diagnosed despite the pre-registered matrix demanding it; the @120 anchor output carried no caveat about pitch-shifted real anchors | `g1c_c3syl_score_out.json`, `g1c_c3_120_anchor_score_out.json` |
| F-09 | MEDIUM | `stg2_prep.py` PHN_DIM = 60 (duplicate `iong`) vs locked 58; `stg2_seam_contract.json` implied the conditioning seam had been applied when it never was | `stg2_prep.py`, `stg2_seam_contract.json` |
| F-10 | MEDIUM | literal/tautology fields replicated across EP-03 (G05), EP-04 (2 entries), EP-07 (EP-07-5), EP-08 (EP-08-1), EP-09 (endpoint identity), EP-12P freeze/assertion checks | per-gate outputs (pre-repair) |
| F-11 | LOW | TransitionModel formant path is a cosmetic linear blend, not geometry-derived — flagged for a future decision record (NOT repaired in SS12) | `dynamic_coarticulation/transition_model.py` |
| F-12 | LOW (wording) | 'FULLY VALIDATED' phrasing on C3_new natural 5/5 and 字辨 'HYPOTHESIS CONFIRMED' exceed the registered directional claim bound (single listener, n small) | §17 rows vs claim-bound fields |

## 4. Repairs executed (R1–R10) — all re-run, measurements reproduce

| Repair | Finding | What was done | Reproduced outcome |
|:--|:--|:--|:--|
| **R1 EP-15** | F-01 | all 28 checks computed: Perception c3_new computed from `rq_g1c_c3new_score_p1_out.json`; contextual_listening from committed `g1c_c3syl_score_out.json`; a12_bound by real source scan of the sigmoid parameterization in `m6_flowmatch.py`; composition/sing0/buffer/source-separation from committed evidence; `cross_layer_compensation_policy` is type POLICY, excluded from PASS | Perception **0.7 < 0.8 FAIL**; FINAL **NO-GO preserved** (Identity `identity_metric` MISSING) |
| **R2 EP-11** | F-02 | authority + composition stages relabeled BY_CONSTRUCTION (plan echo), moved to `assertions`; PASS = 5 real gates on the H-derived observation d_id; Webster cross-family recorded-only; PCF-1 freeze constant recorded | d_id **a 0.14572 / i 0.21553 / u 0.29078 / e 0.22268 / o 0.24348**, all ≤ 0.8 (bar unchanged); Webster 1.15–1.36 recorded-only; PCF-1 `24ed41de6c78323a` (commit `a85fc67`); verdict **PASS** |
| **R3 ABX provenance** | F-07 | `score_ep12p_abx.py` output now carries a computed provenance block with `citable_as_human_evidence=false` + citation_rule | `human_provenance: UNATTESTED` (no ts+listener), `keys_colocated_with_sheet: true`; score reproduces exactly (20/20, 1.0 vs 0.70 soft bar) — **must not be cited as human evidence** |
| **R4 字辨** | F-08, F-12 | new `verify_c3syl_stimulus_f0.py` (pyin measured/target F0, tol 0.08 = same threshold as `rq_g1c_taskb_c3_rebuild`); new `analyze_be385_slip.py` performing the machine diagnosis the pre-registered matrix demanded (CHAIN_ISSUE_REGISTER_INDEPENDENT branch); `g1c_c3_120_anchor_score.py` output carries a caveats block (pitch-SHIFTED real-speech anchors) | stimulus F0 ratios **0.9992–1.0040, PASS 10/10**; slip diagnosis: render e/a F1 contrast **0.0 Hz < one 385 Hz harmonic spacing (385.0 Hz)**; be_385 F1 387.6 Hz sits 36 Hz from real-e vs 432.7 Hz from real-a → finding **SUPPORTED**, claim_bound single_trial_directional; @120 anchor re-run reproduces exactly (real 2/5, render 3/5, REGISTER_TASK_SIDE) |
| **R5 seam** | F-09 | `stg2_prep.py` PHN_DIM 60 → 58 (duplicate `iong` removed, matches `stg2_cloud_prep.py`; nothing consumed the 60); `stg2_seam_contract.json` records `seam_edit_applied=false`, `seam_status REGISTERED_NOT_APPLIED` | the permitted edit point `m6_flowmatch.py:334` exists but phn_onehot conditioning was never merged into the committed model — now recorded honestly |
| **R6 solver_provenance** | F-06 | contradiction resolved without touching `verify_reference_acoustic.py`: real same-family identity gate KL(waveguide H_wg) ↔ KL state-space = **0.008021 dB ≤ 0.01 bar**; cross-family diagnostic Webster bridge residual = **11.0495 dB**, KL-vs-Webster envelope **16.7933 dB** (CROSS_FAMILY_DIAGNOSTIC) | real evidence chain had no contradiction — the old FD/KL labels were cross-labeled literals |
| **R7 EP-13** | F-03 | C++ `CheckI1–I6` rewritten as real SFINAE member-trait checks with a compile-time negative control (a struct carrying `f0_hz` now breaks the build); dead `&& true` ladder removed; `verify_ep13` fail-closed reads C++-emitted booleans | compile clean; **12/12 PCA-R types + 13/13 required-field checklists (83 fields)** verified; overall **PASS** |
| **R8 EP-12** | F-04 | FROZEN now conditional on gate PASS; tautology gates replaced by a real AST forbidden-import scan (comment whitelist removed, 0 hits), a READ-set import-closure permission check (recorded deviation: READ is a permission, not an obligation — 0/6 runtime modules import runtime_contract; direct-importer audit kept non-gating), and I1/I2 verified by real dataclass field enumeration | **8/8 gates PASS**; `AcousticStateRef` fields f1/f2/f3/bw1/q/env_sha16, zero F0 fields; core-freeze sha `19309962caf7c208` |
| **R9 EP-14** | F-05 | default invocation = validate existing bundle fail-closed (create-then-validate removed); demo creation behind `--rebuild-demo` with a SCHEMA DEMO NOT MEASUREMENT warning; placeholder shas replaced with computed shas; manifest `demo:true` + provenance `SCHEMA_DEMO_NOT_MEASUREMENT` | spectral env sha computed `c3970a739a24becb`; gate **PASS** |
| **R10 literal-gate relabeling** | F-10 | EP-03 (G05 computed, G06 freeze), EP-04 (2 entries → ASSERTIONS excluded from PASS; PCF-1 freeze), EP-07 (EP-07-3/4 computed, EP-07-5 assertion, G01 freeze), EP-08 (EP-08-1 assertion, freeze), EP-09 (G03 = computed determinism gate, re-plans reference CV, requires bit-identical traj_sha16; endpoint-identity honestly caveated as by-construction plan echo; continuity/no-cliff/F0-invariance remain the real gates), EP-12P (G02 freeze, EP12P-5/G01 assertions) | all affected gates re-run: ep03 byte-identical, geometry_inversion OK, reference_acoustic OK, kl_identity OK, ep08 OK (byte-identical across runs), ep09 OK, ep12 8/8, ep12p OK |

**EP-08 determinism fix (folded into R10/R8 work):** aspiration seed `hash(name)` (salted, non-reproducible across processes) → `zlib.crc32(name)`; two consecutive runs now byte-identical; measurements regenerated (max shift **1.85 dB** across 25 variants; `neutrality_ok` all True; conclusions unchanged). Verdict PASS 5/5.

**Full re-run matrix after repairs:** identity_factory OK · identity_set OK · ep03 OK (byte-identical) · geometry_inversion OK · reference_acoustic OK · kl_identity OK · ep08 OK (byte-identical) · ep09 OK · ep10 OK · ep11 OK · ep12 OK (8/8) · ep12p OK · ep13 OK · ep14 OK · ep15 NO-GO preserved · new scripts OK · ABX/anchor reproduce.

## 5. What was NOT repaired (registered, open)

| Item | Status |
|:--|:--|
| **TransitionModel formant path** (F-11) | the transition realization is a cosmetic linear blend of endpoint formants, not derived from geometry through the physical chain — flagged for a future decision record; EP-09's real gates (continuity/no-cliff/F0-invariance) are unaffected. **RESOLVED (2026-10-05):** TransitionModel v2 geometry-derived formants adopted under `docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md` (pre-registered acceptance matrix) — formant coverage 1.00 on all 60 EP-09 trajectories; endpoint gate now REAL (solver-derived vowel endpoint d_id worst 0.2908 /u/ ≤ 0.8, bit-identical to the EP-11 `H_wg_live` observation numbers); composition 0.35 restored as a real gate (PASS, worst 0.2908 /u/); identity authority unchanged (PCF-1 `formants_meas` — EXECUTE-side realization planning, not identity inference); legacy `linear_blend` kept behind explicit flag for A/B |
| **Demo bundle still 1 phoneme, self-declared** | R9 made the self-declaration honest (`demo:true`, `SCHEMA_DEMO_NOT_MEASUREMENT`) but the bundle remains a schema demo; any production claim requires a real multi-phoneme bundle |
| **ABX provenance** (F-07) | downgraded and bounded, not fixed — remains UNATTESTED until a proper listen with separated keys + listener timestamps is executed |
| **Single-listener perceptual layer** | standing limitation from SS10/SS11; directional claim bounds now enforced in wording (F-12), sample size unchanged |

## 6. Overall verdict

**Post-repair: conditionally credible, upgraded.** Top-level verdicts are computed end-to-end across the EP arc (EP-01..EP-15 all re-run and reproduce; FINAL NO-GO unchanged: Identity `identity_metric` MISSING; C3_new 0.7 < 0.8 with the 0.8 bar unmoved). Headline claims are now bounded: the ABX 20/20 may not be cited as human evidence; 字辨@120 5/5 stands as directional single-listener evidence with the 385-control slip diagnosed machine-side; the 2026-09-27 pilot 8/8 is annotated as not reproducible from committed evidence (superseded by the 2026-09-29 full-tier 7/8). No bars were moved and no verdicts were flipped by the repairs — the repairs changed *what the gates compute*, not *what the project claims*, except where a claim exceeded its evidence (ABX citation, 'FULLY VALIDATED' / 'HYPOTHESIS CONFIRMED' wording), which is exactly the repair that was needed.

## 7. Citation rules going forward

1. **ABX 20/20** — must not be cited as human perceptual evidence (provenance UNATTESTED, keys colocated). Cite only as a soft, non-gating pilot until a proper listen is registered.
2. **Directional single-listener results** (C3_new natural 5/5, 字辨@120 5/5) — cite as directional/single-listener with the claim bound stated; 'FULLY VALIDATED' / 'HYPOTHESIS CONFIRMED' wording is retired.
3. **@120 anchor scores** — cite only with the pitch-shifted-anchor caveat (REGISTER_TASK_SIDE).
4. **Stage-2 8/8 pilot (2026-09-27)** — not reproducible from committed evidence; cite the 2026-09-29 full-tier 7/8 instead.
5. **EP-14 evidence bundle** — the demo bundle is a SCHEMA_DEMO; no measurement claim may rest on it.
6. **Cross-family numbers** (Webster 11.05 / 16.79 dB) — cite only as CROSS_FAMILY_DIAGNOSTIC; the same-family identity gate is 0.008 dB.
7. **Composition/authority d_id = 0.0** — cite as by construction (plan echo), never as a measured conservation result; the measured observation d_id values are 0.146–0.291.

---

**Report authority:** this document is the SS12 audit record; repairs live in `DSS_project/` (uncommitted at audit time, to be committed with this report registered).
**Cross-references:** `DSS_Credibility_Audit_2026-10-02.md`, `DSS_Credibility_Audit_2026-10-04.md`, `VERIFICATION_CRITERIA_INDEX.md` §18, `docs/reports/DSS_EP15_Final_GO_NOGO_Report.md`, README decision log (2026-10-05 entry).
