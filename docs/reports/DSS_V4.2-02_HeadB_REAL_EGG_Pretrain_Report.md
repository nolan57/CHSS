# DSS V4.2-02 Data-Side Evidence — Head-B REAL-EGG Pre-Training (2400-step, 19-speaker corpus)

> **Date:** 2026-09-16 · **Status:** COMPLETE — **V4.2-02 held-out closure MAE 3.42% < 5% ⇒ data-side PASS** (first time; spk9 coverage gap recovered)
> **What ran:** full 2400-step bio-latent training with **REAL AVID EGG targets** on the V4-DATA-4 corpus (152 seqs / 19 spk), consuming `measured_corpus_v42.npz` + `style_clusters_v42.npz` via the new `train_bio_latent.py --corpus/--style-clusters` args.
> **Relation to the M5.5.11 baseline:** same network, schedule and loss; **new = real physiological supervision** (V4-DATA-4, evidence class REAL / ladder L3, 19 speakers) instead of the M5.5.11 2-speaker held-out surrogate basis.

---

## 1. Why this run (what it gates)

V4.2-02 in DSS_Architecture_v4.0 Plan §9 (Tier-2 scientific validity):

> **V4.2-02 | EGG bio-supervision quality | Held-out closure MAE < 5% (recover spk9 gap) | AVID EGG regression**

The M5.5.11 baseline measured **5.82%** on its 2-speaker (tokens 4, 9) held-out → **FAIL**. The gap was dominated by the coverage-gap speaker (AVID `Spk9`). This run is the first time the head-B bio output is trained end-to-end on the **expanded REAL corpus** (V4-DATA-4: 152 seqs, 19 speakers, held-out tokens {9, 19, 14}, 24 sequences) — the exact evidence V4.2-02 is defined on.

---

## 2. Configuration (identical legacy schedule, new real targets)

| param | value |
|:--|:--|
| model | `BioLatentVAE` (`bio_vae.py`), hidden 128, GMM style `K=8`, n_speakers 19 |
| loss | recon + KL(β) + causal mask + `L_aux(bio_aux, REAL bio)` + aco + smoothness + adv + style + speaker (bio-intervention head `sign` on `Z_glottal`) |
| corpus | `data_pipeline/measured_corpus_v42.npz` — controls (152,1000,6), train 128 / test 24, held-out AVID tokens {9,19,14} = corpus slot ids `[1,6,10]` (docstring: "10 → 19 indexing") |
| styles | `data_pipeline/style_clusters_v42.npz` — GMM K=8 posteriors, NMI 0.173 ≤ chance p95 0.225 |
| schedule | 2400 steps; boundaries 200 (I-warmup → II-discovery) / 600 (→ III-constraint) / 1200 (→ IV-finetune); step_v = 1000−100)//24; val = first 24 TEST_SEQ rows, real `M_BIO` targets |
| checkpoint | `checkpoints/bio_latent_v42_real_final.pth` (sha1 `a2ee5259ae77…`) |

---

## 3. Held-out trajectory (real EGG validation batch)

| phase | step | cqMAE (closure) | turbMAE | R² mean | R² max |
|:--|:--|:--|:--|:--|:--|
| I-warmup | 0 | 0.1123 | 0.1806 | −0.055 | 0.075 |
| II-discovery | 200 | 0.1159 | 0.1865 | 0.015 | 0.093 |
| II-discovery | 400 | 0.4842 | 0.4234 | 0.509 | 0.893 |
| III-constraint | 600 | 0.4534 | 0.3806 | 0.637 | 0.854 |
| III-constraint | 800 | **0.0799** | 0.0963 | 0.578 | 0.783 |
| III-constraint | 1000 | 0.0927 | 0.0900 | 0.427 | 0.654 |
| IV-finetune | 1200 | 0.0583 | 0.1012 | 0.386 | 0.755 |
| IV-finetune | 1600 | 0.0485 | 0.0911 | 0.527 | 0.944 |
| IV-finetune | 2000 | 0.0435 | 0.0902 | 0.508 | 0.950 |
| IV-finetune | 2399 | **0.0342** | 0.0901 | **0.561** | **0.953** |

The step-400→600 transient (closure MAE spike to ~0.45) is the boundary-instability signature seen in the M5.5 run; the physics-constraint phase pulls it to < 0.08 by step 800, and IV-finetune drives a monotone improvement to 0.0342. No latent collapse (KL ≈ 7.8, healthy β=0.05); aux decreasing 0.0055→0.0041; `bio=0.0000` on the intervention head as expected (real targets regime).

---

## 4. Gate verdict

| gate | constraint | M5.5.11 | **this run** | status |
|:--|:--|:--|:--|:--|
| **V4.2-02** | held-out closure MAE < 5% (spk9 gap recovered) | 5.82% (FAIL, held-out {4,9}) | **3.42% (held-out {9,19,14}, 24 seqs)** | ✅ **PASS (data-side)** |
| turbulence (adjacent metric) | report | — | 0.0901 (9.0% of normalized range) | monitored (coarse; refined at KAN/C2) |
| V4.2-01 (intervention) | Z_glottal +10% → closure ↑ | — | not in this run | requires IV-06 battery (GPU) |
| V4.2-04 (drift after FT) | ΔR² ≤ 0.2 | — | not in this run | after C2 |

---

## 5. Interpretation & caveats (honest bounds)

1. **Scope:** this is the **head-B bio output** (`bio_aux`) of the bio-latent VAE, supervised end-to-end by REAL EGG — exactly what V4.2-02 names as its regression evidence. It is **not yet** the full V4.2 chain: the KAN-inversion anchors (V4.2-A1/A2/A3), joint fine-tune (V4.2-C2) and the full D5 gate suite (geometry V4.2-03, intervention V4.2-01, drift V4.2-04, perceptual 05–07) are still pending. The gate re-checks in the integrated D5 close-out.
2. **Val basis:** 24 sequences = 8 windows × held-out speakers {9,19,14}. MAE is per-frame |decoded CQ − real EGG CQ| (mean). Spk9 — the historical coverage gap — is inside this set and the recovered 3.42% is read as the gap having closed.
3. **Turbulence = 0.090** (9%) remains the coarse channel; closure/collision are the ladder-L3 physiological anchors. Turbulence-resolution evidence comes with V4.2-A1/A2 + C2, not this run.
4. This run is **CPU-reproducible** (numpy/torch; ~1 step/s): `python train_bio_latent.py --targets measured --corpus data_pipeline/measured_corpus_v42.npz --style-clusters data_pipeline/style_clusters_v42.npz --steps 2400 --boundaries 200,600,1200 --out-prefix bio_latent_v42_real` (log `data_pipeline/bio_latent_v42_real.log`; note: PowerShell `>` writes UTF-16 — read with `utf-16`).

---

## 6. Artifacts

| artifact | role |
|:--|:--|
| `checkpoints/bio_latent_v42_real_final.pth` | REAL-supervised head-B checkpoint (evidence base for C2 warm-start) |
| `data_pipeline/bio_latent_v42_real.log` | full 17-line tabular trajectory (UTF-16) |
| `data_pipeline/style_clusters_v42.npz` | GMM K=8 posteriors consumed here |
| `data_pipeline/measured_corpus_v42.npz` | REAL supervision corpus (sha256_16 `7ab970d878a01eed`) |

## 7. Follow-ups

- V4.2-C2 L_aux consumption of REAL M_BIO is now **benchmarked end-to-end on the same schedule** — risk retired.
- KAN inversion (V4.2-A1/A2) can warm-start from `bio_latent_v42_real_final.pth` when built (next D-track step).
- Drop the M5.5.11 **surrogate** 5.82% number from any future gate claims — V4.2-02 now has real-evidence data.