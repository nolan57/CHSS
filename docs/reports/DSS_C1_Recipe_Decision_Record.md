# DSS C1 Recipe Decision Record — collapse objective, recipe set, third-party review, revised route

**Date:** 2026-10-02 · **Status:** ADOPTED (this record) · **Scope:** D-A9 R2 neural-renderer conditional-collapse repair (C1 lever)  
**Supersedes wording in:** `docs/status/DSS_Progress_Brief.md` §4–5 · `docs/reports/DSS_R2V3_C0_TargetSource_Arm_Report.md` §5–6 · `docs/reports/DSS_Architecture_Shift_Decision_Record.md` §3 (collapse wording)  
**Does not modify:** frozen Zbio, A12 α≤0.3, L3 physics family, D6/D7 geometry contract, M6B-GAN termination, Route-B adoption.

---

## 1. Problem statement (frozen)

R2 neural renderer (`A44ToMelFiLM`) maps `a44+f0+Zbio → mel128`. Under per-frame **band-weighted L1** (3× on 250–3200 Hz) on a **1-to-many** map (one a44 class → many real mels), training converges to a **point estimate of central tendency** and ignores conditioning:

| Instrument | Result |
|:--|:--|
| Collapse probe `dA9_r2v2_collapse_probe.json` | 0.6–1.2 cm² a44 Δ compressed into <0.002 ln-mel Δ (**>300:1**) |
| A-arm (formant-band weighted L1) | holdout 2.519 · ZW-V1 still merges |
| B-arm (labelled exemplar corpus) | holdout 2.5190 · ZW-V1 still merges |
| C0-arm (true exemplar substitution, `dA9_r2v3_train.py`) | holdout **2.5081** · ZW-V1 merges **even on training exemplars** |
| Representation | holdout L1 fine — network can represent contrast; **objective rewards ignoring it** |

**Attribution (four instruments):** objective-structural. Conditioning-side levers A/B/C0 are exhausted. C0’s single-factor design paid off: any future contrast from a C1 arm is attributable to the **objective breaking the central tendency**, not to prior hallucination on flat conditioning.

---

## 2. Terminology correction (Phase 0, mandatory)

**Wrong (legacy):** “per-frame L1 … converges to / rewards the **conditional mean**”.

**Correct:**

> Per-frame (band-weighted) L1 on 1-to-many conditioning converges to a **point estimate of central tendency** — the conditional **median** for unweighted L1 (L2 → mean), a **weighted quantile** for band-weighted L1. For multi-modal `p(mel | a44)` this point estimate is **not a mode**; all vowel modes collapse toward one central envelope.

Conclusion unchanged (collapse is objective-structural). Wording is fixed so an external audit cannot reopen the finding on “L1 ≠ mean”.

---

## 3. Registered recipe set (IDs renamed)

> **Naming:** prior design used R1–R8 for recipes; the project already uses **R0/R1/R2 as backends** (KL / Webster-FDTD / neural). Recipe IDs are renamed **REC-*** to keep the registry unambiguous.

### 3.1 Contrast vehicle (exactly one per arm)

| ID | Recipe | Role |
|:--|:--|:--|
| **C1(b)** | Variance-preservation / group-separation on geo-lib vowel bins (conditioning-driven, **no unconditional prior**) | Registered default contrast vehicle |
| **C1(a)** | Adversarial / distribution matching per a44-bin | Gated upgrade only (see §6) |
| **REC-K2** | Soft formant-target pull (differentiable envelope-centroid → geo-lib measured F1/F2) + co-equal band-weighted mel L1 | **Phase-1 primary contrast vehicle** (target-space supervision) |

**Mutex (registered):** C1(b) and REC-K2 occupy the **same slot** (“the one anti-collapse contrast pressure”). They are **not isomorphic** (REC-K2 = target-space hard formants; C1(b) = objective-space group separation) but **must not run in the same arm** — that confounds attribution. One contrast vehicle per arm. Sequential fallback is allowed: if the formant estimator is blind, switch the vehicle to C1(b) and re-run.

### 3.2 Architecture / inference recipes

| ID | Recipe | Status in revised route |
|:--|:--|:--|
| **REC-K1** | Target-space split (geometry head + texture head) | Phase 2 — **bound to the Phase-1 contrast loss**, not a standalone lever |
| **REC-K3** | Physics-as-critic (frozen KL/FDTD consistency ≲3.2 kHz) | Phase 3 — causal ceiling |
| **REC-K4** | Explicit latent (CVAE / conditional flow) | Only if residual multi-modality remains after Phase 2 |
| **REC-K5** | MI / classifier head on generated mel | Optional, never sole vehicle |
| **REC-K6** | Geometry cycle consistency | **Deferred** (CQ bridge weak — documented) |
| **REC-K7** | Enriched conditioning (f0/spk/dur/energy) | **Abandoned** as root fix (weakest; residual 1-to-many remains) |
| **REC-K8** | Best-of-N + ZW-V1 acoustic selection | Production safety net, any phase |

---

## 4. Third-party review — judgments and dispositions

| # | Review judgment | Disposition |
|:--|:--|:--|
| 1 | Attribution = objective-structural | **HOLD** |
| 2 | L1 → conditional **median** (docs must say so) | **ADOPT** — with weighted-quantile refinement (§2) |
| 3 | REC-K1 must be welded to contrast supervision | **ADOPT in spirit** — rule: geometry head **must** use contrast-aware targets; Phase 2 is “split under Phase-1 loss”, not a second lever |
| 4 | REC-K2 ↔ C1(b) mutually exclusive | **ADOPT mutex** — drop the word “isomorphic” |
| 5 | C1(b) default; C1(a) pre-registered upgrade + ABX | **ADOPT** — plus **Intervention Gate re-run** when C1(a) is on |
| 6 | ZW-V1 only tests i/a/u → three-template overfit hole | **ADOPT, reframed** — not open-set / cross-lingual generalization. Scope is the **closed Cantonese/Mandarin vowel inventory** only. The check is **in-inventory coverage**: ZW-V1 samples i/a/u; every other vowel the system *claims* (geo-lib a/i/u/e/o) must also separate, so a three-template solver cannot pass. See §5.2. |

### 4.1 Amendments added by this record (not in the review)

| ID | Gap | Amendment |
|:--|:--|:--|
| A1 | Stage-2 arm-1: dominant formant loss → LSD 7.70 dB, **0% identifiable** (“physiology lost”) | Fidelity term is **co-equal** (λ_mel = λ_form = 1.0), not a small garnish. Holdout-L1 **abort window**: flag regression if holdout L1 > 2.5081 + 0.15 |
| A2 | Formant targets not speaker-invariant | **Relative / log-ratio** formant loss (and optional ±10% Huber tolerance), not raw-Hz L2 |
| A3 | Naming collision R1–R8 vs backends R0/R1/R2 | Recipe IDs = **REC-*** (this record) |
| A4 | “Intervention Gate 4/4” under credibility-audit repair | Acceptance stack uses the **worded** criterion (onset-event signatures reach final audio) until the audit repair closes |
| A5 | Training estimator ≈ acceptance estimator (shared blind spots) | Acceptance must include ≥1 **independent** instrument (ZW-V1 env-formants / geo-lib cross-check / human ABX). Do not accept REC-K2 on its own training loss alone |

---

## 5. Acceptance base (all arms)

1. **ZW-V1** — CoreArtic **and** geo-lib input modes: `F1(a) > F1(i,u)` AND `F2(i) > F2(a) > F2(u)`
2. **V1-VOWEL-INVENTORY** (replaces the misnamed “V1-VOWEL-HELDOUT”; 2026-10-02 scope correction) — **closed-inventory coverage**, not open-set generalization. The project’s phoneme space is **finite and limited to Cantonese/Mandarin**; no other-language vowels are in scope and none need to be generalized to. ZW-V1’s i/a/u is a *gate sample*, not the full inventory. Requirement: every vowel the arm claims (geo-lib `a/i/u/e/o`, the current registered set) must separate pairwise — F1/F2 gap ≥ 80 Hz in at least one dimension. Purpose: a model that hardcodes three templates for the ZW-V1 trio while collapsing e/o must **fail**, even though e/o are in-distribution (they are trained on). *Interim:* if a language inventory is later narrowed (e.g. Cantonese-only finals), the required set shrinks to that inventory — never expands to other languages.
3. **Intervention Gate** — worded criterion (onset-event signatures reach final audio); “4/4” counts only after audit repair
4. **holdout-L1 guard** — speaker-disjoint; abort window vs C0 baseline 2.5081 (+0.15)
5. **ABX** — mandatory iff **C1(a)** is enabled (prior-strength cost)

---

## 6. C1(a) upgrade path (pre-registered triggers, not standing)

| Trigger | Action |
|:--|:--|
| Contrast vehicle (REC-K2 or C1b) converges, ZW-V1 margin still fails, holdout-L1 OK | Upgrade **C1(a)**: small prior weight + anneal; **ABX + Intervention Gate** |
| Contrast met but holdout-L1 regresses past abort window | Do **not** upgrade to (a) → revisit REC-K1 target split / fidelity weighting |
| C1(a) trained | Keep C1(a) out of the same arm as REC-K2/C1b |

---

## 7. Revised execution route (adopted)

```text
Phase 0  Registry & wording repair          [this record + doc patches]
         - central-tendency terminology
         - REC-* naming
         - contrast-vehicle mutex
         - V1-VOWEL-INVENTORY registered (closed CN/HK inventory coverage; NOT open-set generalization)
         - Intervention Gate wording freeze

Phase 1  REC-K2 formant-target pull         [single lever; reverse-verifies C0 attribution]
         - differentiable soft formant centroids ← geo-lib formants_meas
         - relative (log) targets, co-equal band-weighted mel L1
         - holdout-L1 abort window
         - accept: ZW-V1 dual-mode + V1-VOWEL-INVENTORY + holdout-L1
         PASS → attribution confirmed, Phase 2
         FAIL → estimator blind-spot check → fallback contrast vehicle C1(b)

Phase 2  REC-K1 target-space split UNDER the Phase-1 contrast loss
         - geometry head supervised by REC-K2 (or C1b)
         - texture-head F1/F2 smoothing audit
         - geometry/texture attribution report

Phase 3  REC-K3 physics-as-critic (≲3.2 kHz only)

Parallel REC-K8 best-of-N safety net (any phase)
Residual REC-K4 latent/flow only if multi-modality remains after Phase 2
Deferred REC-K6 (CQ bridge)
Abandon  REC-K7
```

**One-line route:**  
Phase 0 repair → **REC-K2** (one experiment, reverse-verify C0 attribution) → **REC-K1 bound to that loss** → **REC-K3** causal ceiling → **REC-K4** residual fallback; C1(b) = fallback contrast vehicle; C1(a) = gated upgrade; REC-K8 throughout.

---

## 8. Artifacts (this decision)

| Artifact | Path |
|:--|:--|
| This record | `docs/reports/DSS_C1_Recipe_Decision_Record.md` |
| Phase-1 trainer (REC-K2) | `DSS_project/dA9_r2v4_train.py` |
| Phase-1 ZW-V1 + inventory-coverage gate | `DSS_project/dA9_r2v4_zwv1.py` |
| Phase-1 evidence (written at run) | `DSS_project/r2v4_renderer_out.json` / `dA9_zw_v1_r2v4_out.json` / `dA9_zw_v1_r2v4_geolib_out.json` / `dA9_r2v4_heldout_out.json` |
| Baseline C0 evidence | `DSS_project/r2v3_renderer_out.json` (holdout L1 2.5081) |

## 9. Phase-1 execution record (2026-10-02)

**Arm:** `dA9_r2v4_train.py` — REC-K2 only (mutex honored). Arch/corpus/seed/SEG/batch/epochs single-factor vs C0. Loss = band-weighted L1 (λ_mel=1.0) + relative-log soft-centroid formant pull (λ_form=25.0) to geo-lib `formants_meas`, fixed F1 window 250–800 Hz / F2 1100–2000 Hz (NOT target-centered — zero-init flat spectrum would otherwise give a vacuous pull).

| Metric | Result | vs registered bar |
|:--|:--|:--|
| Train mel-L1 | 12.52 → 6.06 (60 ep, CPU) | converged |
| Train form-pull | 0.111 → 0.043 | objective active |
| Holdout form-pull | **0.0258** | formants placed on speaker-disjoint mel |
| Holdout mel-L1 | **2.8231** | C0 2.5081 + 0.15 = 2.6581 → **ABORT WINDOW HIT** |
| ZW-V1 CoreArtic | i/a/u = 359 / 527–602 merged | **FAIL** |
| ZW-V1 geo-lib | a **480/646** vs i/u 359/521; d1 **True**, d2 False | **PARTIAL — /a/ breaks out** (C0 geolib was fully merged 328–330/510) |
| V1-VOWEL-INVENTORY | e/o both 480/646 (merged); a/i/u cluster 359 | **FAIL** (two clusters, not five) — in-inventory coverage failure; e/o were in training, not unseen |

**Verdict: PARTIAL.** First lever to produce any gate-time differentiation (/a/ on matched inputs) — partial attribution of contrast to the **objective** is confirmed. Full ZW-V1 is NOT met; holdout-L1 abort flagged. Device confound registered (C0 = cuda box, this arm = CPU) — does not rescue the FAIL, but a GPU re-run is the fair fidelity comparison.

**Branch (per §7 FAIL path):** (1) holdout-L1 abort → **do not** upgrade C1(a); revisit fidelity weighting / REC-K1 split. (2) Contrast incomplete → next single lever = **C1(b) fallback contrast vehicle** (group-separation on geo-lib bins) *or* REC-K1 geometry/texture split under an *amended* REC-K2 (e.g. higher λ_form + GPU parity re-run of C0). Estimator blind-spot check: gate `env_formants` (audio) vs training soft-centroid (mel) are different instruments (A5) — the /a/ breakout on geo-lib is consistent with real (not estimator-only) differentiation.

**Evidence:** `r2v4_renderer_out.json` · `dA9_zw_v1_r2v4_out.json` · `dA9_zw_v1_r2v4_geolib_out.json` · `dA9_r2v4_heldout_out.json` · ckpt `r2v4_renderer.pt` (local-only).

---

## 10. Phase-1b execution record (2026-10-02) — C1(b) contrast vehicle

**Arm:** `dA9_r2v5_train.py` — C1(b) ONLY (mutex: REC-K2 out). Single factor vs C0: add batch group-separation hinge (margin 1.0 ln-mel L2 on dominant-vowel bin means) + between-bin std match (pred vs target). λ_mel=1.0, λ_c1b=2.0. Conditioning-driven (voweltrack vid); no unconditional prior; no adversarial.

| Metric | C1(b) r2v5 | REC-K2 r2v4 | C0 baseline |
|:--|:--|:--|:--|
| Train mel-L1 | 12.51 → **5.48** | 12.52 → 6.06 | — |
| Contrast loss | c1b 2.28 → 0.39 | form-pull 0.11 → 0.04 | — |
| Holdout mel-L1 | **2.6956** (abort, marginal +0.19) | 2.8231 (abort +0.32) | 2.5081 |
| ZW-V1 CoreArtic | i 344/510 · a/u 342/578 merged · d1 F · d2 F | i/a/u 359 merged · d1 F · d2 F | merged |
| ZW-V1 geo-lib | **a 361/641 · i 320/490 · u 318/469 · d1 True · d2 F** | a 480/646 · i/u 359/521 · d1 T · d2 F | merged |
| V1-VOWEL-INVENTORY | e/o 361/641 & 355/641 (merged); a/u merged | e/o 480/646 merged; two clusters | — |

**Reading (2026-10-02):**
1. **Both registered contrast vehicles are PARTIAL — neither breaks collapse at ZW-V1 CoreArtic.** Mutex held; attribution stays clean.
2. **C1(b) > REC-K2 on fidelity and geo-lib F1 ordering:** holdout 2.70 vs 2.82 (closer to C0); geo-lib F1 a>i≈u with *three-way F2 spread* 469/490/641 (REC-K2 had i/u tied at 521). d2 still fails because /a/ carries the highest F2 under the estimator (known lattice-lobe / F0=120 instrument caveat).
3. **Inventory coverage still fails on both arms** (e/o merge with each other or with /a/). Not an unseen-vowel issue — in-inventory coverage hole remains.
4. **Holdout-L1 abort on both arms** → C1(a) still forbidden by the registered trigger table.

---

## 11. GPU device-parity (2026-10-02) — confound CLOSED

**Box:** connect.bjb2.seetacloud.com:16346, RTX 3080 Ti, `L4V3_BOX=1`, `/root/l4v6` (same corpus as C0 cuda). Scripts `upload_r2v4_gpu.py` / `upload_r2v5_gpu.py`.

| Arm | device | holdout mel-L1 | abort vs 2.6581 | ZW-V1 CoreArtic | ZW-V1 geo-lib | inventory |
|:--|:--|:--|:--|:--|:--|:--|
| **C0** (frozen) | cuda | **2.5081** | no | FAIL (merged) | FAIL (merged) | — |
| REC-K2 r2v4 | cuda | **2.7287** | **YES** (+0.22) | FAIL i/a/u 477/641 | PARTIAL d1 T (a 479/643 vs i/u 359) | FAIL |
| C1(b) r2v5 | cuda | **2.8422** | **YES** (+0.33) | FAIL (a 312/475 vs i/u 342/508) | PARTIAL d1 T (a 342/508 vs i/u 312/475) | FAIL |
| REC-K2 r2v4 | cpu | 2.8231 | YES | FAIL | PARTIAL | FAIL |
| C1(b) r2v5 | cpu | 2.6956 | YES | FAIL | PARTIAL | FAIL |

**Readings:**
1. **Device is not the confound.** Both contrast arms abort on **cuda** against the cuda C0 (2.51 → 2.73 / 2.84). CPU/GPU ranking even flips (REC-K2 better on GPU; C1(b) better on CPU) — optimization noise, not a device explanation of the fidelity gap.
2. **Contrast cost is real and objective-attributable.** ~+0.22 (REC-K2) / ~+0.33 (C1(b)) holdout L1 vs C0 on the same box/device/corpus/seed.
3. **Gate picture unchanged in kind:** CoreArtic still collapses on both GPU arms; geo-lib still yields d1-only PARTIAL. C1(b) GPU shows a *reversed* CoreArtic F1 order (a lowest) — estimator/valley instability, not a pass.
4. **C1(a) remains forbidden** (abort window hit on cuda parity).

**Evidence (local copies):** `r2v4_gpu_renderer_out.json` · `r2v5_gpu_renderer_out.json` · `r2v4_gpu_renderer.pt` / `r2v5_gpu_renderer.pt` (local-only) · `dA9_zw_v1_r2v4_gpu{,_geolib}_out.json` · `dA9_r2v4_gpu_inventory_out.json` · `dA9_zw_v1_r2v5_gpu{,_geolib}_out.json` · `dA9_r2v5_gpu_inventory_out.json`. Original cuda C0 JSON stays frozen at `r2v3_renderer_out.json`.

**Branch after parity:** device question closed. Remaining levers are objective/architecture only: **Phase-2 REC-K1 split bound to C1(b)** (already scaffolded `dA9_r2v6_train.py`), λ_rebalance (lower contrast weight to recover C0 fidelity while keeping any geo-lib d1 signal), or accept-and-record that at 60-utt / 10-spk scale the registered contrast forms cannot hold fidelity *and* break CoreArtic collapse.

---

## 12. Phase-2 execution record (2026-10-02) — REC-K1 split + C1(b)

**Arm:** `dA9_r2v6_train.py` → `A44ToMelSplit` on the C0 cuda box (RTX 3080 Ti). Geometry head (a44+f0+Zbio) → freq-smoothed envelope; texture head (Zbio+f0, **a44 zeroed**) → residual. C1(b) on geometry head only (mutex). λ_mel=1 / λ_geo=1 / λ_c1b=2.

| Metric | REC-K1+C1(b) r2v6 GPU | C1(b) r2v5 GPU | REC-K2 r2v4 GPU | C0 cuda |
|:--|:--|:--|:--|:--|
| Holdout mel-L1 | **2.5992** | 2.8422 | 2.7287 | 2.5081 |
| Abort (bar 2.6581) | **NO** ✅ | YES | YES | no |
| Holdout geo-env L1 | 2.2318 | — | — | — |
| ZW-V1 CoreArtic | FAIL (i 312/467 · a 338/492 · u 340/533; d1 F d2 F) | FAIL | FAIL | FAIL |
| ZW-V1 geo-lib | FAIL (d1 F d2 F) | PARTIAL d1 T | PARTIAL d1 T | FAIL |
| Inventory | FAIL | FAIL | FAIL | — |
| Texture re-smooth | **True** (CoreArtic sum−geo ΔF>40 Hz) | n/a | n/a | — |

**Readings:**
1. **REC-K1 is the first arm to clear the holdout-L1 abort window** (2.599 ≤ 2.658). Target-space split recovers fidelity that both single-head contrast arms lost — the A1 arm-1 lesson holds: contrast terms on a full-mel head cost physiology; putting contrast on a coarse geometry head does not.
2. **ZW-V1 contrast is still NOT met.** CoreArtic shows some F2 spread (467/492/533) but wrong order (u>a>i) and d1 fails by 2 Hz (u 340 vs a 338). geo-lib d1 regressed vs r2v5.
3. **Texture audit flags re-smooth risk on CoreArtic** (sum−geo formant shifts >40 Hz). The texture head is a44-blind by construction, but the vocoder path still couples — REC-K1 texture/F1-F2 audit is a standing check, not a pass.
4. **C1(a) upgrade trigger is MET for the first time** (§6 row 1): contrast vehicle ran, ZW-V1 margin fails, **holdout-L1 OK**. Registered action = C1(a) small-prior + anneal, with mandatory ABX + Intervention Gate. That is a principal-facing decision, not auto-executed.

**Evidence:** `r2v6_gpu_renderer_out.json` · `r2v6_gpu_renderer.pt` (local-only) · `dA9_zw_v1_r2v6_out.json` · `dA9_zw_v1_r2v6_geolib_out.json` · `dA9_r2v6_inventory_out.json`.

---

## 13. C1(a) execution record (2026-10-02) — adversarial per-bin

**Arm:** `dA9_r2v7_train.py` — C1(a) ONLY (mutex). Scaffold = REC-K1 `A44ToMelSplit` (fidelity-safe). Conditional PatchGAN `D(mel, vowel_onehot)`, non-saturating, λ_adv 0.05→0.30 linear anneal (registered small-prior + anneal). cuda box.

| Metric | C1(a) r2v7 GPU | REC-K1+C1(b) r2v6 GPU | C0 cuda |
|:--|:--|:--|:--|
| Holdout mel-L1 | **2.5620** abort=**False** (best of series) | 2.5992 abort=False | 2.5081 |
| Train stability | advG ~1.0–1.3, advD ~0.9–1.1 (no M6B-style explosion) | c1b 2.3→0.14 | — |
| ZW-V1 CoreArtic | **FAIL — all vowels 318/590 identical** | FAIL (partial F2 spread) | FAIL |
| ZW-V1 geo-lib | **FAIL — all 318/590 identical** | FAIL | FAIL |
| Inventory | FAIL (5/5 identical) | FAIL | — |
| Texture re-smooth | True | True | — |

**Readings:**
1. **C1(a) buys fidelity, not contrast.** Holdout 2.562 is the best in the C1 series and the GAN trained stably (unlike M6B), but the gate shows **zero vowel differentiation** — worse contrast than C1(b) on the same scaffold.
2. **Prior-strength caveat is live.** The adversarial term did not produce conditioning-driven contrast; it matched the conditional marginal without letting a44 select the mode. This is exactly the attribution risk §6 warned about — and it failed *before* ABX, so no prior-invented contrast is even claimed.
3. **C1(a) is NOT acceptable** on ZW-V1. Per §5, ABX + Intervention Gate remain mandatory and cannot rescue a machine-gate FAIL; do not promote r2v7 to a production candidate.
4. Series summary (cuda): C0 2.51/FAIL · REC-K2 2.73/abort/PARTIAL · C1(b) 2.84/abort/PARTIAL · REC-K1+C1(b) 2.60/OK/FAIL · **C1(a) 2.56/OK/FAIL-worst**. Fidelity and gate-time contrast are still anti-correlated at this scale; only the REC-K1 scaffold restores fidelity.

**Evidence:** `r2v7_gpu_renderer_out.json` · `r2v7_gpu_renderer.pt` (local-only) · `dA9_zw_v1_r2v7{,_geolib}_out.json` · `dA9_r2v7_inventory_out.json`.

**Standing requirement:** even if ZW-V1 later passes, C1(a) still needs **human ABX + Intervention Gate** before any acceptance claim.

**Reproduce:**

```bash
python -X utf8 upload_r2v7_gpu.py
set R2V6_CKPT=r2v7_gpu_renderer.pt
python -X utf8 dA9_r2v6_zwv1.py
python -X utf8 dA9_r2v6_zwv1.py --geolib
python -X utf8 dA9_r2v6_zwv1.py --inventory
```

---

## 14. REC-K8 execution record (2026-10-02) — best-of-N inference selection

**Arm:** `dA9_r2v8_bestofn.py` — inference-only (no retrain). N=16 nuisance variants per ZW vowel (Zbio jitter σ=0.15 + a44 micro-jitter σ=0.04), NSF render, env-formants, exhaustive select of the (i,a,u) triple maximizing `min(F1a−Fi, F1a−Fu, Fi2−Fa2, Fa2−Fu2)`.

| Proposal | Mode | Baseline n=0 | Best-of-N | Candidate spread |
|:--|:--|:--|:--|:--|
| r2v6 REC-K1+C1(b) | CoreArtic | d1 T / d2 F, score −43 | d1 T / d2 F, score **−25** | u F2_std **30 Hz**, a F1_std 6; i F1_std **0** |
| r2v6 | geo-lib | d1 F / d2 F | **no gain** (idx 0,0,0) | a/u std ≈ 0 |
| r2v7 C1(a) | CoreArtic | all identical | **no-op** (std 0 everywhere) | point mass |

**Readings:**
1. **REC-K8 only harvests multi-modality that the proposal already has.** Where the collapsed model is a point mass (r2v7, r2v6 geo-lib a/u), best-of-N is a no-op — it cannot invent contrast.
2. **Where variance exists (r2v6 CoreArtic u/a), selection helps numerically** (score −43 → −25) **but does not flip d2.** i is stuck (F1_std 0) so F2(i) can never exceed F2(a).
3. Consistent with the designed role: **production safety net / decode-time polish**, not a substitute for a contrast objective. At current collapse levels REC-K8 is **insufficient alone**.
4. Pairing note: REC-K8 would be the natural decode for REC-K4 (latent/flow) if residual multi-modality is restored — still the registered residual path.

**Evidence:** `dA9_r2v8_bestofn_r2v6_out.json` · `dA9_r2v8_bestofn_r2v6_geolib_out.json` · `dA9_r2v8_bestofn_r2v7_out.json` · demo wavs `r2v8_*_{i,a,u}_{0,1,2}.wav` (local).

**Reproduce:**

```bash
python -X utf8 dA9_r2v8_bestofn.py --ckpt r2v6_gpu_renderer.pt --n 16 --tag r2v6
python -X utf8 dA9_r2v8_bestofn.py --ckpt r2v6_gpu_renderer.pt --n 16 --tag r2v6 --geolib
python -X utf8 dA9_r2v8_bestofn.py --ckpt r2v7_gpu_renderer.pt --n 16 --tag r2v7
```


**Evidence:** `r2v5_renderer_out.json` · `dA9_zw_v1_r2v5_out.json` · `dA9_zw_v1_r2v5_geolib_out.json` · `dA9_r2v5_inventory_out.json` · ckpt `r2v5_renderer.pt` (local-only).

**Reproduce (Phase 1b):**

```bash
cd DSS_project
python -X utf8 dA9_r2v5_train.py --smoke
python -X utf8 dA9_r2v5_train.py
python -X utf8 dA9_r2v5_zwv1.py
python -X utf8 dA9_r2v5_zwv1.py --geolib
python -X utf8 dA9_r2v5_zwv1.py --inventory
```

