# DSS V4-DATA-6 — Bridge CQ Estimator Evaluation (audio → CQ, Track A → Track B)

> **Date:** 2026-09-16 · **Status:** EVALUATED — **GATES FAILED — NO Track B labels emitted** (A5/A7 compliance)
> **Scope:** the Track-A→Track-B confluence piece scaffolded under DATA-02 (`bridge_cq_estimator.py`), now that the 19-speaker AVID EGG corpus (V4-DATA-4 / V4.2-B2) is stable.
> **Verdict in one line:** an audio-only closure-quotient (CQ) inverse fails the pre-registered trust gates on AVID held-out speakers AND on the AVID→OpenSinger domain shift → **the bridge does not produce Track B bio-feature labels**; head-B `L_aux` continues strictly on REAL EGG targets.

---

## 1. Purpose & role

The dual-track data strategy (Track A = AVID EGG-physiological supervision; Track B = OpenSinger/Opencpop singing, mic-only, no physiological signal) plans a **confluence bridge**: an audio→CQ estimator **calibrated where EGG ground truth exists (AVID)** and **applied to Track B singing audio**, with every derived label carrying the acoustic-inversion uncertainty caveat (per A5/A7). The scaffold lived in `bridge_cq_estimator.py`; the calibration run was queued "after corpus stabilization" — the stabilization is now closed (V4-DATA-4, 2026-09-15), so this run executes and reports.

Pre-registered validation gates (from the scaffold design and `docs/design/DSS_M5.5_Real_Data_Pipeline_Plan.md` §3.5):

- **gate a** — within-AVID **cross-speaker** CQ prediction `r >= 0.5` (held-out speakers {9, 14, 19});
- **gate b** — calibrated-vs-EGG MAE reported **per held-out speaker**;
- **gate c** — **domain-shift** check AVID vs Track B: per-feature standardized gap, mean `|z| < 1.0` and variance-fold `< 2.0`.

---

## 2. Method

### 2.1 Features (audio-only, NO EGG)

Per-100 ms frame @ 16 kHz (100 fps — identical to the v42 corpus schedule), 9 features, every one derivable from a speech channel alone so the same code path is usable on Track B:

| # | feature | definition |
|:-:|:--|:--|
| 1 | `rms_db` | frame RMS in dB |
| 2 | `centroid` | spectral centroid (Hz) |
| 3 | `tilt` | log2 energy(1600–3200 Hz / 200–400 Hz) |
| 4 | `h1h2` | log2 energy(300–500 / 600–1000 Hz) |
| 5 | `cpp` | cepstral peak prominence (proper per-time-bin rfft across the frequency axis) |
| 6 | `flatness` | spectral flatness, clipped [0,1] |
| 7 | `lf_ratio` | energy fraction in 200–400 Hz band |
| 8 | `zcr` | zero-crossing rate |
| 9 | `hnr` | autocorr HNR proxy (`egg_features.hnr_proxy`) |

STFT-derived quantities are aggregated into frames by **time-bin membership mean** (`_binned`), guaranteeing features and the EGG `y` are aligned over the **same** 10 s window.

### 2.2 Targets

`y` = per-frame closure quotient, `bio[..., 0]` of `measured_corpus_v42.npz` (EGG-measured CQ, interp of per-cycle CQ to 100 fps). Split = corpus train/test (128 seqs train / 24 held-out on speakers {9, 14, 19}). Frames with non-finite features/targets dropped.

### 2.3 Estimator

Ridge regression (numpy-only, no sklearn needed; `alpha = 1.0`) on z-scored features. Two granularities were evaluated:

1. **frame-level** (`--fit`): per-frame X → per-frame CQ (152,000 rows);
2. **window-mean** (`--fit-mean`): per-10 s-window feature statistics → window mean CQ (152 rows) — a robustness attempt for clip-level supervision, since CQ is a glottal property only weakly decodable per frame.

### 2.4 Domain shift (gate c)

`:AVID` = all 152 corpus windows; `Track B` = 24 random OpenSinger wavs, same feature recipe. Report per-feature mean gap `|z|` and variance ratio.

---

## 3. Results

### 3.1 Frame-level calibrator (gate a)

| metric | value | gate |
|:--|:--|:--|
| rows | 152,000 (train 128,000 / held-out 24,000) | — |
| `r_train` (ridge) | 0.096 | — |
| **held-out `r` (3 speakers)** | **0.034** | **FAIL (need ≥ 0.5)** |
| held-out MAE | 0.1000 | reported (gate b) |

Per held-out speaker (gate b detail):

| speaker | held-out r | MAE |
|:--|:--|:--|
| Spk9 | 0.113 | 0.0570 |
| Spk14 | −0.034 | 0.1552 |
| Spk19 | 0.264 | 0.0877 |

> Even `r_train` is low (0.096): with these 9 scalars the per-frame CQ is essentially non-identifiable from speech audio — the mapping audio→CQ is many-to-many at 100 Hz frame granularity.

### 3.2 Window-mean calibrator (gate a, aggregated)

| metric | value | gate |
|:--|:--|:--|
| rows | 152 seqs (train 128 / held-out 24) | — |
| **held-out `r` (3 speakers)** | **−0.725** | **FAIL (need ≥ 0.5)** |
| held-out MAE | 0.0734 | reported |

Per held-out speaker: Spk9 r=−0.574 (systematic level shift, the V4.2-02 coverage-gap speaker), Spk14 r=0.011, Spk19 r=0.086. Aggregating to window means did **not** restore identifiability — cross-speaker CQ levels are not linearly decodable from spectral statistics at this n.

### 3.3 Domain shift (gate c): AVID speech vs OpenSinger singing

| feature | mean AVID | mean OpenSinger | \|z\| | var-fold | gate c |
|:--|:--|:--|:--|:--|:--|
| rms_db | −62.0 | −20.1 | **2.33** | 0.33 | **warn** |
| centroid | 2025 | 1626 | 0.40 | 1.01 | PASS |
| tilt | 0.553 | −0.205 | 0.33 | **2.76** | **warn** |
| h1h2 | −0.03 | 0.15 | 0.12 | 1.35 | PASS |
| cpp | 44.0 | 66.0 | 0.50 | 1.51 | PASS |
| flatness | 0.000 | 0.000 | 0.67 | 0.00 | PASS |
| lf_ratio | 0.146 | 0.243 | 0.54 | **2.44** | **warn** |
| zcr | 0.137 | 0.122 | 0.11 | 1.02 | PASS |
| hnr | 0.307 | 0.496 | 1.00 | 1.40 | PASS |

**gate c: FAIL** — AVID running-speech (soft→very-loud intensity protocol) and OpenSinger singing are materially different in loudness and low-frequency spectral balance (`rms_db`, `tilt`, `lf_ratio`).

---

## 4. Decision (A5/A7 compliance)

- **Both internal gates fail** (gate a across both granularities; gate c). Per A5/A7 reporting rules, **no audio-derived CQ (or other bio) proxy labels are emitted for Track B**. The `--apply` path in `bridge_cq_estimator.py` is **locked**: it refuses to run without an explicit `--allow`, and even then emits labels with a mandatory uncertainty/`uncertain_mae` caveat.
- **Impact on the architecture is bounded and favorable**: head-B `L_aux` supervision in V4.2-C2 runs on **REAL EGG targets** (V4-DATA-4, 19 AVID speakers, evidence class REAL / ladder L3). Track B sequences keep `bio = None` rather than a noisy acoustic proxy — a cleaner data position than embedding a broken estimator.
- **If Track B bio supervision is ever required**, the evidential path is a *direct* measurement route (EGG/laryngograph on singers, or a physiology-anchored inverter validated on the independent FDTD solver per A16-A), NOT more regression on spectral features.

---

## 5. Artifacts & reproducibility

| artifact | path | role |
|:--|:--|:--|
| estimator | `DSS_project/data_pipeline/bridge_cq_estimator.py` | `--fit`, `--fit-mean`, `--domain-shift`, `--apply` (locked), `--smoke` (6-seq plumbing check PASS) |
| frame-level model | `DSS_project/data_pipeline/bridge_cq_model.npz` | negative-result evidence (r_train 0.096, held-out 0.034, per-speaker MAE) |
| window-mean model | `DSS_project/data_pipeline/bridge_cq_model.npz.window.npz` | negative-result evidence (held-out r −0.725) |
| corpus | `DSS_project/data_pipeline/measured_corpus_v42.npz` | source X/y (sha256_16 `7ab970d878a01eed`) |
| Track B | OpenSinger `opensinger_extracted/` | domain-shift sampling (24 wavs) |

Smoke check PASS (6 sequences — 4 train + 2 held-out — deterministic plumbing). Full run deterministic: ridge on z-scored features, no RNG.

---

## 6. Discovered data caveat (auxiliary feature only)

During this work a defect was found in the v42 (and M5.5.11) auxiliary acoustic feature **`aco[..., 2]` (cpp)**: `np.fft.rfft(..., axis=1)` was applied across the STFT-time axis instead of the frequency axis, yielding a value along quefrency that was then re-indexed by frame ids — not a per-frame CPP. This affects only the **auxiliary `L_aco` reconstruction feature**; it does **not** affect the gated Head-B targets (`bio`: CQ/collision/turbulence — EGG-derived), the `controls`, or the corpus checksum, and no gate depends on it. **Action:** correct `cpp` to the frequency-axis rfft (as done in `bridge_cq_estimator.audio_features`) in the next corpus data revision, and re-record the two B-reports' aco row only if `L_aco` moves to gate status. Registered with the V4-DATA-6 entry.

---

## 7. Follow-ups

1. `train_bio_latent.py --targets measured --corpus measured_corpus_v42.npz --style-clusters style_clusters_v42.npz` — **head-B REAL-target training path verified** (smoke PASS, auxiliary in this series; `L_aux` feeds on `M_BIO` v42).
2. `style_clusters_v42.npz` generated — GMM K=8 speaker-normalized soft posteriors for the 19-speaker corpus; NMI 0.173 ≤ chance p95 0.225 (low leakage parity with M5.5.11's 0.040).
3. Bridge stays **locked**; no calibrator feature-stack upgrade scheduled unless a direct-measurement Track B route is adopted.

Report chain: `docs/reports/DSS_V4.2-B2_V4-DATA-4_AVID_EGG_BioStates_Report.md` (V4-DATA-4) → this report (V4-DATA-6) → V4.2-C2 head-B pre-training on REAL EGG targets.