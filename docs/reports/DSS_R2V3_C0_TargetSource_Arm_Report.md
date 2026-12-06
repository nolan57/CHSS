# DSS R2-v3 / C0 Arm Report — Target-Source Fix (Exemplar Conditioning)

**Date:** 2026-10-02 · **Authority for:** the C0 rung of the registered R2 renderer ladder (record §3o appendices) · **Evidence:** `dA9_vowel_track_out.json`, `r2v3_renderer_out.json`, `train_r2v3.log`, `dA9_zw_v1_r2v3_out.json`, `dA9_zw_v1_r2v3_geolib_out.json`, `r2v3_smoke_out.json` (all `DSS_project/`)

---

## 1. Question and ordering ruling executed

The P3 ablation A/B arms had quantified the conditional-mean collapse (>300:1 compression of 0.6–1.2 cm² a44 differences into <0.002 ln mel differences, `dA9_r2v2_collapse_probe.json`, commit `40abab3`), leaving C (adversarial / distribution matching) as the registered remaining lever. The review asked the ordering question: **fix the conditioning/target source first (exemplar substitution, proven at the physics layer by P1/P2), or run C directly on the current CoreArtic-mean conditioning?** Principal ruling relayed: **fix target source first** — because a C arm trained on mean conditioning could produce vowel contrast from the adversarial prior rather than from geometry, polluting the Intervention-Gate causal conclusion.

This report executes that ruling as **C0**: one factor vs the B arm — conditioning source changed to P2-proven geo-lib exemplars on clean-nucleus frames; everything else (arch, band-weighted L1, data split, seed) held identical.

## 2. Pre-run verification (the premise check)

| Check | Result |
|:--|:--|
| Is `renders_v1` a44 exemplar-substituted? | **NO** — median distance to any geo-lib exemplar 0.828 cm², 0% of frames within 0.05 (geo lib built 10-01 23:32, corpus 10-02 00:17). `renders` vs `renders_v1` common clips: a44 **and** y16 bit-identical (10/10). |
| Did the B arm change the corpus? | **NO** — `dA9_r2v2_train.py` vs `dA9_r2v2b_train.py` differ only in output filenames (4 lines); holdout 2.5193 vs 2.519 (box JSONs). The "B = exemplar corpus" commit label was unbacked — the target-source lever had never been run. |
| Staged `dA9_r2v3_train.py` readiness | **4 defects found and fixed before running**: (1) dead `load_models()` call crashed the box at 07:44 (missing `/root/l4v6/l4_completion.pt`; real file at `/root/autodl-tmp/`) — call removed; (2) `zz`/`bins` tuple order swapped at all three unpack sites (would `IndexError` at first batch); (3) `ZC/CLIPS` pointed at the v0 dirs (58 clips, not covering `renders_v1`'s 60) — restored to `zcache_v1`/`clips_v1`; (4) the advertised anti-collapse variance loss was **not in the training loop** — honestly removed from C0's scope (it is C1, not C0) rather than left as a docstring lie. |

## 3. Method

1. **`dA9_vowel_track.py`** rebuilds each clip's exact `mandarin_schedule` timeline from the OpenSinger transcriptions and marks **final-nucleus spans only** (onglide, coda segment, offglide excluded; frames with constriction / open velum / unvoiced glot excluded defensively — 1,101 frames — so exemplar substitution never wipes a consonantal configuration). Evidence `dA9_vowel_track_out.json`: **60/60 utts, 306 spans = 306 non-SP groups (1.000), pid_mismatch 0** (span-drift guard vs the real renderer schedule), 27,292 frames, **7,399 marked (27.1%)**, per-vowel a 1870 / i 2582 / u 405 / e 1646 / o 896.
2. **`dA9_r2v3_train.py` (C0)**: `a44[frame] ← geo-lib exemplar` for marked frames (`dA9_vowel_geo_lib.npz`, P2-proven, ×1e4 → cm²); `-1` frames keep the planner a44. Arch = `dA9_r2v1_train.A44ToMelFiLM` (imported, one source of truth), band-weighted L1 (3× in 250–3200 Hz, unchanged from A/B), Zbio-FiLM, seed 20261001, SEG 256, batch 8, 60 epochs, speaker-disjoint holdout (last 2 speakers × 6).
3. **Pre-flight**: local CPU `--smoke` PASS (1 ep / 2 batches, holdout 7.0411 after 1 epoch); box smoke ran **without `L4V3_BOX=1`** (env omission in the runner script) and therefore trained 0 pairs — invalid as a gate; the **full run carried the correct env** and is the accepted execution (log: `exemplar substitution applied to 60 clips`, device cuda). Runner defect noted for the record.

## 4. Results

**Training (box, 60 epochs, CUDA):**

| Arm | Conditioning | Loss | Holdout mel L1 vs real |
|:--|:--|:--|:--|
| v1 | planner a44 | plain L1 | 2.545 |
| A / B | planner a44 (identical runs) | band-weighted L1 | 2.5193 / 2.519 |
| **C0** | **exemplar-substituted nuclei** | band-weighted L1 | **2.5081** |

(KL render baseline 12.4024 unchanged.) Fidelity is unharmed — marginally the best of the series; this was never the decider.

**ZW-V1 vowel gate (`dA9_r2v3_zwv1.py`, registered protocol F0 120 Hz, neutral z, only the vowel primitive varied):**

| Input mode | i (F1/F2) | a | u | d1 F1(a) max | d2 F2 i>a>u | Verdict |
|:--|:--|:--|:--|:--|:--|:--|
| **CoreArtic** (R0 protocol) | 328 / 510 | 328 / 510 | 330 / 510 | False | False | **FAIL/PARTIAL — registered** |
| **geo-lib** (matched-distribution diagnostic) | 328 / 510 | 330 / 510 | 328 / 510 | False* | False | **FAIL/PARTIAL — registered** |

\* F1(a)=330 vs 328 is 2 Hz estimator jitter, not a direction. All three vowels — including inputs the model was **trained on** in the matched mode — collapse to the same envelope peaks, the same signature as A (344/508–510) and B.

## 5. Conclusions

1. **C0 is a first-class negative result: the target-source fix alone does not break the renderer's conditional-collapse.** The conditioning side is now exhausted three ways — A (objective weighting), B (re-labelled rerun), C0 (actual exemplar conditioning) — at 60-utt/10-spk scale under per-frame L1. *(2026-10-03: "conditional-mean" → central-tendency wording; L1 point estimate is the median / band-weighted quantile — see C1 decision record §2.)*
2. **The collapse is objective-structural**, exactly as the probe and the review's thesis stated: even when every training vowel frame sits on a P2-proven exemplar whose acoustic consequence is validated end-to-end (P2 E2), per-frame L1 still converges to outputs that ignore the conditioning difference at gate time.
3. **The ordering question is now resolved by data, not argument:** fixing the target source first was methodologically correct (it preserves causal attribution), it was run cleanly as a single factor, and it returned FAIL — so the review's precondition for C is now *satisfied*: any contrast a C arm produces can no longer be blamed on mean conditioning, because the training pairs demonstrably carry exemplar contrast.
4. Holdout L1 2.5081 confirms fidelity and the conditioning transform are not the problem — **representation is not the binding constraint; the objective is.**

## 6. Decision points

1. **C1 recipe (review Q1) is now unblocked and is the sole remaining registered lever — SUPERSEDED 2026-10-03 by the adopted revised route** (`docs/reports/DSS_C1_Recipe_Decision_Record.md`): Phase-1 primary = **REC-K2** soft formant-target pull (contrast vehicle, mutex with C1b); fallback vehicle = variance-preservation (group-separation on geo-lib vowel bins); gated upgrade = adversarial / distribution matching per a44-bin (C1(a), requires ABX + Intervention Gate). Attribution caveat from the review no longer applies to *conditioning*; it still applies to *prior strength*. Acceptance = ZW-V1 (CoreArtic + geo-lib) + V1-VOWEL-INVENTORY (closed CN/HK coverage; not open-set generalization) + Intervention Gate (worded) + holdout-L1 abort window.
2. **Scope stays frozen** per D-A10: no phoneme expansion, no KL/KAN/GeometryAdapter optimization, G1 tuning deferred.
3. **Known runner defect:** box smoke must set `L4V3_BOX=1`; the smoke gate check must assert `train_clips > 0`, not merely the presence of the JSON.

## 7. Artifacts

Code: `dA9_vowel_track.py`, `dA9_r2v3_train.py`, `dA9_r2v3_zwv1.py`, `upload_r2v3_deps.py`, `upload_r2v3_full.py`.
Data: `data_pipeline/dA9_multisinger/voweltrack_v1/` (60 npz).
Evidence: `dA9_vowel_track_out.json`, `r2v3_renderer_out.json`, `r2v3_smoke_out.json`, `train_r2v3.log`, `dA9_zw_v1_r2v3_out.json`, `dA9_zw_v1_r2v3_geolib_out.json`.
Checkpoint: `r2v3_renderer.pt` (7.2 MB, local-only per git size policy).
