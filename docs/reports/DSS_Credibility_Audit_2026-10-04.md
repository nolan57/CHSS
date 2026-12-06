# DSS Credibility Audit 2026-10-04 — Extension to the Component / Product Era

**Date:** 2026-10-04 · **Git head:** `417729a` · **Scope:** credibility of judgments, conclusions, and decisions accumulated since the 2026-10-02 baseline audit (component architecture, P0/P1, PCA/PCA-R, memory-body ladder, G1-C program, renderer diagnostic cascade, D-RTF, real-singing benchmark, lifecycle reviews, third-party review layer)
**Method:** read-only. (1) 10 new high-stakes claim sets cross-checked field-by-field against committed evidence JSONs; (2) 11 new-era gate scripts code-reviewed for the exact defect class the 10-02 audit found (computed vs hardcoded verdicts); (3) frozen-contract files checked in git history for post-freeze modification; (4) 9 third-party-review documents digested with an independence assessment; (5) all 10-02 repair decisions verified as actually landed. Baseline: `DSS_Credibility_Audit_2026-10-02.md` (16 MATCH / 2 partial / 1 unverifiable→backfilled / **0 numeric mismatches**, all 4 repairs executed same-day).

---

## 1. Verdict in one paragraph

**The evidence chain remains trustworthy: all 10 new claim sets match committed evidence exactly (second consecutive audit with zero numeric mismatches), the 10-02 repairs verifiably landed, frozen contracts are untouched in git history, and the project's self-correction record (invalidating its own stimuli, downgrading its own claims, preserving negative results) is real and expensive — which is the strongest credibility signal a project can show. The new weaknesses are narrower but real: three diagnostic gates write `"PASS": True` unconditionally (measurements fine, verdict fields uninformative), one evidence JSON (P1-6 VOI) contains a hand-augmented verdict block beyond the committed script's schema, one scorer hardcodes the C1 identity input, the P0 headline "Δ=0" is structural rather than empirical, and the entire perceptual layer rests on a single listener with n=3–12. No architectural decision is overturned; several claim wordings need the citation discipline listed in §7.**

## 2. Baseline confirmations (10-02 repairs verified landed)

| 10-02 repair decision | Status at 417729a |
|:--|:--|
| Z1 gate repair (computed verdicts, corrected repro condition, hand-edited block removed) | **DONE & committed** (`dA9_z1_vowel_out.json` regenerated; computed localization in `dA9_z1_repro_out.json`) |
| V4.2-A1 evidence backfill | **DONE** — `verify_kan_a1_out.json` committed; 29/29 re-run reproduces prose numbers exactly (LSD 1.440 / oracle 2.133 / MAE19 7.46e-05) |
| D5 train-side backfill + hardening | **DONE** — `gate_holdout.json` both sides (fair ratio 0.9982, stronger than prose 0.98); shared `--holdout-file` + checkpoint leakage audit |
| Intervention gate wording/thresholds | **DONE** — bursts gated (3854–4523 ≥ 1000), strict p<k<t, docstring aligned, re-run 7/7 PASS unchanged |

## 3. New-era evidence verification (10 claim sets → all MATCH)

| Claim | Committed evidence | Verdict |
|:--|:--|:--|
| P0: AcousticState F0-invariance Δ=0; Gate B 50/50 (80–700 Hz × 5 vowels); causal A/B old 1/5 vs new 5/5 | `verify_f0_evidence_pack_out.json` (per-vowel max Δ all 0.0; old 1/5 — only @80; new 5/5) + `verify_f0_coverage_out.json` (50/50 rows, constant identity sha16) | **MATCH** — with the structural caveat in §4.4 |
| P1-6 VOI 19→44: warm e2 6.12→5.53 (marginal), cold e1 55.8 unstable → RETAIN_5D_DEFER_19to44 | `rq_p1_6_voi_challenger_out.json` (arms A/B/C values exact) | **MATCH (values) / CAVEAT (verdict block, §4.2)** |
| P1-1 merge-u: mid F1 spread 132 Hz (GT 118), NSE 35/35 | `verify_p1_1_merge_u_out.json` (spread 132.0; nse 35/35 fail=[]) | **MATCH** |
| PCA-2 30/30 · PCA-3 8/8 · PCA-R 12/12 | `phoneme_component_pca2_out.json` / `pca3_executable_out.json` / `pca_r_out.json` | **MATCH** |
| SYL-C1..C8 · WORD-C1..C10 · SENT-C1..C8 · SING-C1..C11 CLOSED | `verify_{syllable,word,sentence,singing}_boundary_out.json` — PASS + embedded cpp_report 11/13/17/19 ok | **MATCH** — wrapper caveat §4.3 |
| G1-C v2: identity @385 6/6, @120 3/6; production claim 385 only | `rq_g1c_v2_out.json` | **MATCH** |
| C3_new READY (bar 0.8, ARTICULATION_IDENTITY, not which-is-human) | `rq_g1c_c3new_ready_out.json` | **MATCH** |
| Rebuilt C3: F0 ratio 1.0; old c3/ INVALID_CONFOUNDED | `rq_g1c_taskb_c3_rebuild_out.json` (c3_re ratios 1.0 ×5; c3_120 within pyin tol, 3/5 pairs 1.0058–1.0087) | **MATCH** — old score file preserved with PASS:true by design (superseded via `defect.disposition` + `supersedes`) |
| RRC-1 regression: HF +1.4 dB / L1 11.6 / centroid −292; C1 PASS | `rq_rrc1_regress_out.json` (1.42 / 11.58 / −291.58; C1_identity.PASS, 5/5 geometry_hash_stable) | **MATCH** |
| RS benchmark v0: 7 clips; RS-C1 ~0.59–0.73; RS-C5 ~0.45–0.52; prompt 449 ¢ | `real_singing_bench/bench_out.json` + `verify_real_singing_bench_out.json` (mean_corr 0.594/0.516; 6-OpenSinger-only 0.725/0.452; 448.6 ¢) | **MATCH** — note the two citations (7-clip vs 6-clip mean) differ by construction |

## 4. New integrity findings (the credibility-relevant defects)

1. **Uninformative PASS fields in the three diagnostic gates.** `rq_rqd_v0.py:317`, `rq_hf_attrib.py:242`, `rq_rrc1_beta.py:265` write `"PASS": True` unconditionally. The *measurements* are computed and honest (aggregates, dark-render flags, stage-wise deltas, best-β selection are all derived from data); only the top-level PASS/status strings are constants. Any citation must read the measured fields, never the PASS field.
2. **P1-6 VOI JSON hand-augmented.** `rq_p1_6_voi_challenger_out.json`'s verdict block contains fields the committed script never writes (`B_warm_material_gain`, `decision_rule.material_gain_Hz: 2.0`, `C_cold_unstable`, `reason`). The added values agree with the script's computed win/lose rule and the pre-registered 2 Hz material bar, so the *decision* (RETAIN_5D_DEFER) is sound — but the committed JSON is not reproducible from the committed script. Same defect class as the 10-02 `three_layer_localization` hand-edit.
3. **Composition-gate wrappers mirror labels, not compute them.** In `verify_{syllable,word,sentence,sing}_boundary.py` the per-gate "PASS" strings are template literals; the top-level PASS is computed from the embedded C++ binary report (`ok = parsed["PASS"]`, all checks ok:true). The real evidence is the C++ report — cite it that way.
4. **P0's "Δ=0" is structural, not an empirical discovery.** `acoustic_state_from_geometry(v, a44)` has no F0 parameter, so the invariance test cannot fail. The empirical content of P0 lives in Gate B (50/50 renders across 80–700 Hz) and the human causal A/B (1/5 vs 5/5). Minor related inconsistency: the two F0 JSONs report different state sha16 for the same vowel (different construction paths; measured F1/F2/F3 identical).
5. **One hardcoded identity input in a scorer.** `rq_g1c_c3_rebuilt_score.py:91` sets `c1_385 = True` as a constant (carried from answers_2, not recomputed) and it feeds `production_ready_385`. `rq_rrc1_c3_score.py:72` defaults `c1_pass=True` if the regression JSON is missing, and has a dead `or True` in its case ladder (final case classification itself is computed — Case B is safe).
6. **Frozen contracts clean.** `acoustic_state.py`, `runtime_contract.py`, `dss_runtime.py` last touched by their own freeze commits (7f8ac67/04d9ca7); `kl_renderer.py` by 2383feb; `m6_flowmatch.py` untouched since 2026-09-18. No post-freeze modification; working tree clean at `417729a`.

## 5. Third-party review layer (9 documents digested)

- **Independence is thin.** 4 of 9 are genuinely external (one provably ChatGPT via `utm_source=chatgpt.com`; two more are the same unnamed conversational-AI channel; one labeled "external evaluation"); 5 of 9 are same-lineage self-reviews (the G1-C semantics/restructure chain reviews its own gates; one disposition disposes an unnamed critique whose text is not in the repo). **Zero human reviewers anywhere; every ADOPTED/REJECTED verdict is self-declared by the same AI lineage.** One external review carries an in-house "Grade A" rating — the review layer is partly self-graded.
- **But the reviews were consequential, not decorative.** Traceable outcomes: F0 coverage claim downgraded to a four-layer status; component plan → architecture freeze + PCF reset with committed gates (18/18, 30/30); C3 semantic split adopted with a gate map; Stage-2 DEF-01 review → architecture-shift DR + verification experiments (`third_party_review_verification.json`, V2 "−51%"); Cantonese proposal numbers demoted to TARGET (unverified) + G-CAN-01..06 registered; work-digest review → stage semantics four-state + KAN pause.
- **Unimplemented/contradicted items (registered):** DEF-01 "Gate R1" KL repair forked away (defensible — review pre-authorized the four-way decider); `def01_minimal_repro/` one-command package never built; the external-evaluation doc has zero traceable adoption (directional authority only); the C3 re-freeze chain (semantics freeze → stimulus invalidated by HPS octave defect → re-freeze) churned within ~24 h — formally consistent with the "scores are facts" doctrine, but citations must carry package-validity labels.
- **Net:** the opposite of review-washing — reviews changed gates, commits, and claim strength; the risk is not laundering but *provenance* (unnamed reviewers, partially preserved prompts, self-declared adoptions).

## 6. Perceptual layer (standing ceiling)

All human results come from a single listener (the principal) at n=3–12: G1-C v2 identity 6/6 and 3/6; which-real packages 5 trials each (0.4/0.6/0.0/0.8 — one answer moves 0.2); v2 answers_2 10/12; P0 causal A/B 5/5; D-A9 n=3 sweeps. Directional findings (3× chance structure, all-or-nothing regressions, 8/8 sweeps) are robust to single-listener noise; **precise bar comparisons (0.8 vs 0.6) are not statistically meaningful at n=5**. The decisive C3_new human listen is registered and unrun. This is the project's own registered limitation, consistently labeled — it bounds how strongly any "human PASS" can be cited, and no current claim exceeds that bound except by wording carelessness elsewhere.

## 7. Trust tiers (component/product era)

**HIGH — safe to cite as machine-verified:** PCA-0/1/2/3 + PCA-R gate counts (computed gates, committed) · P0 Gate B 50/50 + causal A/B 1/5→5/5 · P1 retarget + P1-1 NSE 35/35 · composition contracts SYL/WORD/SENT/SING-C (as embedded-C++-report evidence) · D-RTF B1–B6 (all computed vs bars; DEFERRED fallbacks excluded from hard_product) · G1-C v2 machine scores + rebuilt-C3 rates · RS benchmark machine half · hard locks (Zbio sha byte-verified 10-02; PHN_DIM=58; A12) · frozen-contract cleanliness (git-verified).

**MEDIUM — cite with the stated caveat:** RQD / HF-attribution / RRC-1 diagnostic gates (read measured fields, not PASS) · P1-6 VOI *values* (verdict block hand-augmented; values consistent with computed rule) · P0 "Δ=0" (structural; cite Gate B + A/B as the empirical content) · Case B classification (computed, n=5, minor code hazards) · preserved which-real set 0.4/0.6/0.0/0.8 (always with package-validity + β-regression labels) · c3_120 "0.8 PASS" (pre-β only; post-β 0.0 — cite both) · c3_120 F0 match (pyin-tolerance, not exact 1.0) · B5 GPU reproducibility (cloud box + `SS_BOX_PW` env; documented, not turnkey).

**LOW / do not cite as-is:** old c3 4/5 `production_ready_385: true` (INVALID_CONFOUNDED — preserved fact, superseded) · old unmatched which-real 4/10 (INVALID_CONFOUNDED) · `F0_COVERAGE_80_700 = true` as a boolean (downgraded to layered status) · VOI hand-added verdict fields as machine output · any human-listen claim beyond single-listener direction · diagnostic-gate PASS fields.

## 8. Decision-by-decision credibility

| Decision | Basis | Credibility |
|:--|:--|:--|
| VITS-path negation; M6B GAN termination | multi-round negative evidence, preserved | **HIGH** |
| Route-B adoption (phoneme→geometry) | B-b 6/6 machine + **B-a falsification arm** included; D6/D7 locked | **HIGH** |
| Component architecture freeze + PCF reset | third-party review + computed gates (18/18, 30/30, 8/8, 12/12) | **HIGH** |
| Composition refs-only boundary (SYL→SING-C) | bit-identical identity audits + embedded C++ reports | **HIGH** |
| P0 identity-on-H(f), dual-domain | Gate B 50/50 + human A/B (n=5, directional) + structural invariance | **MEDIUM-HIGH** |
| P1 5-D official; 19→44 DEFERRED | computed challenger vs pre-registered 2 Hz material bar; cold instability | **HIGH** (verdict-block provenance caveat) |
| D-RTF CLOSED_ALL_MET incl. B5 GPU | computed rollup over committed evidence | **HIGH** |
| G1-C semantic split (articulation vs realism) | sound reasoning; partly motivated by a later-invalidated stimulus; decisive human test unrun | **MEDIUM** — right call, immature evidence |
| RRC-1 β\*=−1.0 diagnostic-only freeze | Case B outcome + conservative semantics review | **HIGH** as decision; gate artifacts MEDIUM |
| SING-2 WAIT; ABI last; bar 0.8 unmoved | conservative sequencing consistent with all evidence | **HIGH** |
| D-A9 honest non-adoption (trigger not met) | declared against interest | **HIGH** (credibility signal) |

## 9. Decision points opened by this audit (recommendations, not executed)

1. **Diagnostic-gate verdict hygiene:** make `rq_rqd_v0` / `rq_hf_attrib` / `rq_rrc1_beta` write a computed status (or rename the field `executed: true`) so PASS never carries false weight.
2. **VOI provenance:** either fold the material-gain decision layer into `rq_p1_6_voi_challenger.py` and regenerate, or annotate the JSON block as analyst-added (values verified consistent).
3. **Scorer hardening:** `rq_g1c_c3_rebuilt_score.py` should read C1 from `rq_g1c_v2_answers2_out.json` instead of the literal; `rq_rrc1_c3_score.py` should fail loudly on missing regression JSON and drop the dead `or True`.
4. **Citation discipline:** README/report readers must cite preserved which-real scores only with validity + β-regression labels (the lifecycle report already does this — keep it that way).
5. **Perceptual power:** the registered C3_new human listen should, before any production claim, either add listeners or pre-register its single-listener status explicitly in the result JSON.

## 10. Limitations of this audit

This audit is itself a same-lineage AI review — its value is method (field-level re-verification against committed artifacts, code reading, git-history checks), not independence. Evidence JSONs were re-read, not re-executed (no gate re-runs); the RS/lifecycle claims of prior sessions were accepted where machine artifacts matched. External-review provenance is assessed from the documents alone.

---

## 11. Repairs EXECUTED (2026-10-04, same day)

All five §9 recommendations executed following the 10-02 precedent (scripts fixed → affected gates re-run → measurements must reproduce → regenerated evidence committed; nothing historical deleted, git preserves superseded artifacts).

### (R1) Diagnostic-gate verdict hygiene — DONE
- `rq_rqd_v0.py`: `PASS` is now **computed execution validity** (expected cells present, all aggregates finite) with computed exit code; new computed `finding` block (`renderer_too_dark_supported`, criterion = mean HF 3–8k Δ ≤ −3.0 dB on c3_re, dark-cell count). Re-run: measurements reproduce exactly (c3_re HF −17.62 / centroid −494.84 / L1 26.93; c3_120 −11.8 / −212.52 / 17.56); `too_dark_supported: true`, `execution_ok: true`.
- `rq_hf_attrib.py`: same pattern — computed `finding` (`radiation_flat_confirmed` = |R1→R3 HF Δ| ≤ 0.5 dB every cell; `first_major_HF_shift_counts`; darkness-source derived from shift counts). Re-run: reproduces exactly (8× R0→R1 + 1× none@a@385; radiation_flat true).
- `rq_rrc1_beta.py`: `PASS` now = calibration executed with a unique finite best and non-empty candidate interval; the `G1C_freeze_unchanged` baselines ("0.8 PASS"/"0.4 FAIL") are now **read from `rq_g1c_c3_rebuilt_score_out.json`** (computed cross-check) instead of literals.

### (R2) VOI provenance — DONE (bridge, not regeneration)
- `rq_p1_6_voi_challenger.py` now **computes the material-gain decision layer** itself (`material_gain_Hz: 2.0`, `B_warm_material_gain`, `C_cold_unstable`, `challenger_material_WIN`, computed `reason`); the pre-registered 0.5 Hz rule is kept as the technical layer and the 2 Hz material bar governs the recommendation.
- The historical JSON is deliberately **not regenerated** (cold multi-start arm is non-reproducible by finding). New gate **`verify_voi_provenance.py`** re-derives the entire decision layer from the committed arm aggregates and verifies the recorded verdict field-by-field: **7/7 OK → PASS** (`verify_voi_provenance_out.json`, committed). The hand-added block is now machine-verified consistent, and future runs emit the full schema natively.

### (R3) Scorer hardening — DONE
- `rq_g1c_c3_rebuilt_score.py`: C1 identity @385 is now **read from `rq_g1c_v2_answers2_out.json`** (`scores["F0=385_identity"]` rate ≥ 0.8) instead of the `c1_385 = True` literal; fail-closed on missing evidence (counts as not-passed with a printed warning). Re-run: reads PASS 6/6 (rate 1.0) → production fields unchanged (385 False / 120 True).
- `rq_rrc1_c3_score.py`: missing regression JSON now **fails loudly** (`FATAL … refusing to score C3 without the C1/RQD regression record`); C1 defaults to False, not True; the dead `or True` ladder removed (single computed case ladder). Re-run: Case **B** reproduced with identical meaning string; rates 0.6 / 0.0 unchanged.

### (R4) Citation discipline — VERIFIED + STRENGTHENED
- README fold-in entry, milestone line, and lifecycle §10.2 already carry validity + β-regression labels on every which-real citation. Strengthened: the regenerated score JSONs now **self-carry** the `semantic_label` block (REALISM_TASK, authority = the semantic revision DR, `labeled_at` preserved from the labeling event) — previously hand-stamped post-hoc and silently droppable on re-scoring; the re-run initially dropped it and the repair folds it into the scorers so it can never be lost again.

### (R5) Perceptual power pre-registration — DONE
- `perceptual_power` blocks (`listeners: 1, listener: principal, pre_registered: true, status: SINGLE_LISTENER_PRE_REGISTERED, claim_bound: directional…`) added to all three human-result scorers: `rq_g1c_c3new_score.py` (the registered C3_new listen), `rq_rrc1_c3_score.py`, `rq_g1c_c3_rebuilt_score.py`.

### Reproduction certificate

| Regenerated evidence | Measurement reproduction | Exit |
|:--|:--|:--|
| `rq_rqd_v0_out.json` | exact (all aggregates bit-identical) | 0 |
| `rq_hf_attrib_out.json` | exact (all stage deltas bit-identical) | 0 |
| `rq_rrc1_beta_out.json` | exact (9-β sweep re-run: rows/best/interval bit-identical; β\*=−1.0, obj 15.916, [−1.5,−1.0]) | 0 |
| `rq_g1c_c3_rebuilt_score_out.json` | exact scores (0.4/0.8; prod 385 F / 120 T) | 1 (expected, PASS=false) |
| `rq_rrc1_c3_score_out.json` | exact scores (0.6/0.0; Case B) | 1 (expected, PASS=false) |
| `verify_voi_provenance_out.json` | new — 7/7 fields match recorded verdict | 0 |
