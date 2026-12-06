# DSS Credibility Audit — Conclusions, Judgments, and Verification Results

**Date:** 2026-10-02 · **Scope:** full-project audit of accumulated conclusions (README decision log through the C0 arm), gate code correctness, data reasonableness, and evidence basis · **Method:** 19 high-stakes claims cross-checked field-by-field against committed evidence JSONs (read-only), 7 gate implementations code-reviewed, frozen-identity hash recomputed, corpus statistics sampled, independent re-verification of every adverse finding · **Read-only:** no gate code, evidence JSON, or historical record was modified.

---

## 1. Verdict in one paragraph

**The project's major conclusions are credible and well-founded; its numeric evidence chain is highly consistent (16/19 sampled claims exactly match committed evidence, 2 partial, 1 unverifiable, ZERO numeric mismatches).** Weaknesses are concentrated in three places — one untrustworthy *verdict layer* (Z1 gate's message strings and repro condition, raw measurements fine), two prose-only claims (V4.2-A1; D5 train-side), and two overstated claim wordings (Intervention Gate "bursts"/"control plane"; B-b-02 "Q1 capacity" as asserted-not-measured). **None of these overturns a major decision:** the renderer collapse — the project's binding finding — is independently proven by four separate instruments (collapse probe, A/B/ZW-V1 gates, P1/P2 physics probes, C0 matched-input gate), and every architectural ruling (M6B termination, Route-B, D-A10, C0-before-C1) rests on quantified evidence that survives even the harshest reading of the weak spots.

## 2. Evidence integrity (claims vs committed evidence)

Audit sample: 15 mandated claims + 4 self-selected (ZW-00, Intervention, joint-graph, B1 labels, DDSP-AB, A3). Result: **16 exact/rounded-exact MATCH · 2 PARTIAL · 1 UNVERIFIABLE · 0 MISMATCH.**

| Gap | Detail | Severity |
|:--|:--|:--|
| **V4.2-A1 has no evidence JSON** | `verify_kan_a1.py` (20 KB) writes no `*_out.json` at all; LSD 1.440 / oracle 2.133 / MAE19 7.46e-05 live only in report prose — **evidence-chain rule violated** | HIGH (missing evidence) |
| **D5 train-side numbers prose-only** | `gate_holdout.json` holdout side verified (L1_qg 0.003844 ✓) but train 0.00393 and ratio 0.98 have no committed field; `stg2_train_log.json` is **0 bytes** | MEDIUM |
| **Merged corpus 28,892 is derived** | 23,883 + 5,009 both MATCH; the sum is arithmetic, never written as a field | LOW |
| **A≡B bookkeeping (already registered)** | B's "exemplar corpus" label unbacked — scripts differ only in output names; holdout 2.5193 vs 2.519; A/B gate JSONs byte-identical (i 344/508, a 344/510, u 344/510) | MEDIUM (narrative, not numbers) |
| **A-arm analysis narrative** | `dA9_zw_v1_r2v2_out.json` analysis block asserts the geo-lib corpus "already built" with substituted conditioning — falsified by C0's premise check (median 0.828 cm², 0% near-matches) | MEDIUM (narrative) |

Everything that exists as a machine artifact agrees with the decision log — including byte-level verification of the frozen Zbio identity (`sha256_16 = 7fbbc64d3ae38b54` recomputed on `checkpoints/bio_latent_final.pth`, MATCH).

## 3. Gate code correctness (7 implementations)

| Gate | Verdict | Key finding |
|:--|:--|:--|
| `dA9_z1_vowel_gate.py` + `dA9_z1_repro.py` | **UNTRUSTWORTHY (verdict layer only)** | Hardcoded verdict strings printed unconditionally ("5/5 pairwise distinct / produce DISTINCT vowel signatures" appear even when the measured verdict is FAIL — `dA9_z1_vowel_gate.py:228-230`); `three_layer_localization` block in the evidence JSON is **hand-edited** (not written by the script); repro's "Collapse occurs at the PHYSICS RENDER stage" fires on an **inverted** condition (`... and not collapse["physics_render"]`, `dA9_z1_repro.py:132`); stage-3 circularly reads the vowel-gate JSON. **Raw formant measurements are honest and usable** (pairwise_distinct field itself is computed correctly). |
| `dA9_intervention_gate.py` | CAVEATED | Real end-to-end intervention (not tautological), but: burst presence is **never gated** (flux recorded as floats; `passed` counts bools only) while README lists bursts in the 4/4; `place_ok = p < k < t*1.6` does not enforce k<t (evidence happened to satisfy strict order); docstring says /m/ ≥0.5 and /f/ ≤3000 Hz while code gates 0.35 and 4500–6500 (README "calibrated" — post-hoc threshold, measured 0.405); neutral 6D across arms ⇒ proves **onset-event signatures reach audio**, not the full "control plane". |
| `dA9_zw00_registry_gate.py` | CAVEATED | Honest schema lint; weaker than its contract (vowel `gestures`/`F1_hz` never checked, absolute-gain leak for values ≥0.01). "101/101" = schema checks, not physical validation. |
| `dA9_r2v2b_zwv1.py` / `dA9_r2v3_zwv1.py` | CAVEATED | Direction criteria (d1 F1(a) max; d2 F2 i>a>u) correctly implemented; estimator at F0=120 Hz cannot resolve formants <~300 Hz apart and can lock onto lattice lobes — **do not read 510 Hz as a measured F2**. The FAIL verdicts are robust: the geo-lib cross-check (inputs with literature-separated formants 462–645/1305–1593) also collapse to 2 Hz jitter, and the same instrument differentiated /u/ strongly at 385 Hz — merging is real in the signal. |
| `verify_b_b02.py` | CAVEATED | B-b Q1 "capacity" is **hardcoded `"ok": True`** (asserted, not measured); B-a's "falsified at capacity" is arithmetic-by-construction (budget ≤ 0.3 makes reachable ≥0.9 impossible — a valid structural bound, but not an empirical falsification); Q2 gates F1 only; `/i/` reference geometry was hand-crafted to reproduce canonical formants in both solvers (comment admits it). Q2/Q3/Q4 measurements on the transitions are genuine. |
| `gate_stg2_holdout.py` | CAVEATED | Honest strict protocol (mean-trained-embedding, T-masked, qg-weighted, pre-registered holdout file with 10 named singers). Caveats: no checkpoint leakage audit; trainer/gate default holdout mismatch is a silent footgun; **"D5 CONFIRMED (ratio 0.98)" is a report-level comparison, not a machine verdict**. |
| `verify_kan_a2.py` | CAVEATED (mostly honest) | Oracle is a genuine held-out 1-NN retrieval ceiling (fair, no leakage); model must **beat** it (margin 0.2%, razor-thin). Free-points channel: A2-3.1 passes at LSD 2.580 vs oracle 2.265 via a documented **+0.5 dB offset**. Semantics: proves "not worse than retrieval", not absolute quality. |

## 4. Data reasonableness

- Corpus: 60/60 clips, T mean ≈526 frames (~5.3 s — lyric-dense selection, consistent with OpenSinger's 4.4 s mean), f0 median 226 Hz (p5 134 / p95 483 — singing-plausible), a44 range 0.30–6.63 cm² (inside the registered physiological window).
- Vowel track: 27.1% clean-nucleus coverage, 306/306 spans (1.000), pid_mismatch 0; `u` only 5.5% of marked frames — **explained and acceptable** (Mandarin pure-u finals are rare; most /u/ occurs as onglides, deliberately excluded from substitution).
- Corpus-scale claims (42,352 OpenSinger pairs, 23,883 + 5,009 windows, 94 singers) match their manifests; AVID/Zbio freeze verified byte-level.
- Box/local corpus identity verified (md5 match on sampled npz; 60/60 voweltrack files present on box for the C0 run).

## 5. Is the basis appropriate?

| Basis | Assessment |
|:--|:--|
| Evidence-class ladder (G1/G2/G3, L1 PROXY vs REAL) | **Appropriate and consistently labeled** — KAN arms explicitly claim "G1 only, G2 not claimable"; negative evidence retained as first-class. |
| Oracle-relative gate recalibrations (A1/A2/A4) | **Legitimate for synthetic proxy corpora and honestly documented**, but changes claim semantics: "≤1-NN oracle + offset" means *not worse than retrieval*, never absolute quality. Readers must not cite these as absolute thresholds. |
| Single-listener perceptual (n=3 principal, n=1 in places) | **Caveats correctly registered** (instrument-tier noise, binomial n.s.). Direction claims (DDSP sweeps 8/8 rounds; C0 merges) are robust to listener noise; absolute MOS values are not. |
| Post-hoc "calibrated" thresholds (G2d, Intervention /m/ 0.35, envelope floors) | Project-registered practice, but each such threshold is **demonstration-grade, not pre-registered pass** — correctly weakened in claim wording except where noted (Intervention docstring drift). |
| Instrument limits (MCD/LSD cannot rank articulation; high-F0 estimator blind spots; path-⑦ ASR 71%; kNN void 37%) | **Appropriately registered as instrument findings**; resolved or bounded where it mattered (385 Hz human ABX 6/6 closes the a-i blind spot). |
| Hand-set schedule constants (G1/G2/G3, EVENT_GAIN) | Registered as open production items — appropriate. |

## 6. Trust tiers for the major conclusions

**HIGH (safe to cite):** M2/M2.1 VITS-path negation · M6B GAN termination · Phase-2.5 falsification (A9) · A12 α≤0.3 structural ceiling · B-b-02/03/04 machine results (measurements) · consonant-event GO chain P3-H1/H2 · Stage-2 D5 singer-independence *holdout side* · D-A9 objective metrics + perceptual trajectory + 13-word capability statement · renderer conditional-mean collapse (>300:1; A/B/C0 all FAIL) · Zbio freeze identity · joint-graph 28/28 · C0 arm result.

**MEDIUM (cite with the stated caveat):** Intervention Gate (as "onset-event signatures reach final audio", not "bursts 4/4 / full control plane") · ZW-V1 FAIL verdicts (as merging, not as Hz values) · B-b-02 "capacity" (as a structural bound) · D5 "0.98 ratio" (holdout verified; train side prose) · KAN A2/A3 (as ≤retrieval-ceiling) · D-A9 naturalness scores (n=3) · ZW-00 (schema lint only).

**LOW / do not cite as machine-verified:** Z1 three-layer localization *verdict layer* (raw formants + independent corroboration remain valid) · V4.2-A1 headline numbers (no evidence JSON) · B-arm "exemplar corpus" identity · staged-r2v3 features claimed in docstrings.

## 7. Decision points opened by this audit

1. **Z1 gate repair** — replace hardcoded verdict strings with computed text, invert-correct the repro condition, regenerate `three_layer_localization` from the script (or annotate the existing JSON as hand-written analysis, not evidence). The finding does not change the physics story (independently corroborated) but the gate cannot be cited as a machine proof until repaired.
2. **Evidence backfill** — V4.2-A1: run/extend `verify_kan_a1.py` to write `verify_kan_a1_out.json`, or mark its README/report numbers PROSE-ONLY. D5: restore `stg2_train_log.json` or drop the train-side numbers from the decision log.
3. **Claim-wording tightening** (README + Intervention docstring) — "bursts" out of the 4/4 list or gate them; "control plane" → "onset-event signatures"; /m/ 0.35 and /f/ 4500–6500 as the gated contract (docstring currently contradicts code).
4. **D5 hardening** — trainer/gate must share one holdout file argument and the gate should assert checkpoint-side exclusion (leakage audit).
5. No decision is reversed by this audit; the C1 ordering (target-source first, now exhausted → objective lever) stands unchanged.

## 8. Artifacts

This report: `docs/reports/DSS_Credibility_Audit_2026-10-02.md`. Audit method: evidence cross-check (19 claims), gate code review (7 files), independent re-verification of all adverse findings (`dA9_z1_vowel_gate.py:228-230`, `dA9_z1_repro.py:132`, `dA9_intervention_gate.py:216,227,232-233`), Zbio hash recomputation, corpus sampling.

---

## 9. Repair decisions EXECUTED (2026-10-02, same day)

All four repair decisions from §7 have been executed. Nothing historical was deleted — repaired gates were re-run to regenerate their evidence; git history preserves the superseded artifacts.

### (1) Z1 gate repair — DONE
- `dA9_z1_vowel_gate.py` verdict is now **computed** from `distinct`/`n_ok`/`o_ok` (the hardcoded "5/5 pairwise distinct / produce DISTINCT" text is gone). Re-run: **FAIL/PARTIAL — 3/5 in range, 0/3 orderings, differentiation FAIL (closest pair a,i sep 0)**; a=i identical 598/840, u 480/631, e 721/957, o 359/721 — measurements reproduced exactly.
- `dA9_z1_repro.py` rewritten: tolerance-based peak matching (150 Hz = the estimator merge window — the old exact-set criterion could not see 428-vs-430 Hz as shared), computed `vowel_distinctive_peaks`, explicit stage-differentiation rules replacing the inverted condition. Re-run: peak share a-i 0.917 / a-u 0.607 / i-u 0.726 → **physics_render_collapsed True**; stage differentiation control T / physics F / final F; **localization = PHYSICS RENDER** (computed, correct condition).
- `dA9_z1_vowel_out.json` regenerated by the script — the hand-edited `three_layer_localization` block is **gone**; the computed localization lives in `dA9_z1_repro_out.json` with `stage3_source` labeled.

### (2) Evidence backfill — DONE
- **V4.2-A1:** `verify_kan_a1.py` extended with a `--out` evidence writer (gates + metrics + config); **full suite re-run 29/29 ALL PASS in 1537 s** and **reproduces the historical prose numbers exactly** — LSD **1.440** dB, oracle **2.133**, MAE19 **7.46e-05** m², sub-bands [0.170, 0.197, 0.278], formants 93/227/334. Claim 7 moves UNVERIFIABLE → **MATCH** (`verify_kan_a1_out.json` now committed evidence). Quick config (3×600) honestly fails the strict gates and is labeled as smoke.
- **D5:** `gate_stg2_holdout.py --split both` re-run locally → `gate_holdout.json` now carries machine evidence for both sides: holdout L1_qg **0.003844** (reproduces history) · train L1_qg **0.003851** under the same mean-emb protocol (**fair ratio 0.9982** — even stronger than the prose 0.98) · train L1_qg **0.003935** under the trainer's per-singer protocol (recovers the prose 0.00393 to 4 decimal places). The 0-byte `stg2_train_log.json` was never a valid artifact (the trainer writes `outdir/train_log.json`); it is no longer cited.

### (3) Claim-wording tightening — DONE
- `dA9_intervention_gate.py`: bursts now **gated** (`burst_present_{k,t,p}` ≥ BURST_FLUX_FLOOR 1000; measured 3854–4523), `place_ok` tightened to **strict** p<k<t, docstring aligned with the gated contract (/m/ ≥0.35 calibrated-from-0.5, /f/ 4500–6500 Hz calibrated-from-≤3000, ALL signatures must pass), verdict scoped to "onset-event signatures causally reach the final audio" with an explicit `scope` field (neutral 6D; demonstration-grade thresholds). Re-run: **7/7 PASS** — measurements unchanged (p 3784 / k 4106 / t 4183, s 4325, f 6047, m 0.405).

### (4) D5 hardening — DONE
- `train_stg2_core.py` + `gate_stg2_holdout.py` now **share** `--holdout-file` default `stg2_d5_holdout.json` (legacy {16,17} only if the file is absent, with a printed warning).
- Checkpoint meta extended: `holdout_file`, `holdout_sha16`, `train_singer_ids` written at train time.
- Gate-side **leakage audit**: asserts holdout-file hash vs checkpoint meta and held-out ∩ train = ∅ when meta is present; for the pre-hardening `stg2_core.pt` it correctly reports `UNVERIFIABLE` while recording `file_matches_ckpt_ids: true` (the checkpoint's `heldout_ids` matches the registered 10-singer file exactly — strong circumstantial support). Future runs will be fully auditable.

**Residual (registered, not blocking):** the B-b-02 Q1 "capacity" wording and the B-a "empirical falsification" framing remain as historical claims with their caveats (MEDIUM tier) — outside the four repair decisions; recommended for the next wording pass along with the ZW manifest's "B = exemplar corpus" label.
