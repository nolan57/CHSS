# DSS V4.2-B2 / V4-DATA-4: AVID EGG Bio-State Extraction Report

**Date:** 2026-09-15
**Scope:** V4.2-B2 AVID EGG 6D control + bio-state extraction (closure/collision/turbulence) → L_aux supervised targets; V4-DATA-4 evidence class REAL (physiological), ladder L3.
**Source code:** `data_pipeline/data02_avid_egg.py` (new, 2026-09-15)
**Run command:** `python data02_avid_egg.py --full --windows 8 --raw`

---

## 1. Purpose

V4.2-B2 builds the **supervised target library** that replaces the M5.0 surrogate targets (`bio_latent/data.py::surrogate_targets`) for head-B bio-physical supervision (`bio_latent/losses.py::aux_loss`). The AVID corpus (Zenodo 10524873, Aalto Vocal Intensity Database, CC-BY-4.0) provides simultaneous speech + EGG recordings from 19 speakers at 4 vocal-intensity levels (soft/normal/loud/very loud), making it the PRIMARY ground-truth source for the L_aux training signal.

**Head-B alignment target [B,T,4]:**

| Dim | Name | Source | Status |
|:--|:--|:--|:--|
| 0 | closure_quotient | EGG cycle_features (amplitude-threshold CQ) | ✅ REAL (physiological) |
| 1 | collision_strength | EGG cycle_features (DECGA closing velocity) | ✅ REAL (physiological) |
| 2 | turbulence_intensity | speech HNR proxy (1 − autocorr HNR) | ✅ measured (speech) |
| 3 | tract_posture | speech tilt v0 proxy | ⚠️ PROXY — replaced by V4.2-A3 KAN inversion |

**Evidence class:** REAL (physiological), ladder L3 (Plan §4.2.4). The 19-speaker corpus structurally resolves the M5.5.11 held-out spk9 coverage gap (CQ std 0.162 in spk9 was 1.6–2.4× the training speakers).

---

## 2. Deliverables

| Artifact | Path | Size | sha256_16 |
|:--|:--|:--|:--|
| Head-B target corpus | `data_pipeline/measured_corpus_v42.npz` | ~50 MB | `7ab970d878a01eed` |
| Raw per-speaker state library | `data_pipeline/data03_avid_egg/{spk}.npz` | 19 files | — |
| Manifest + gates | `data_pipeline/data03_avid_egg/manifest_v42.json` | 1 file | — |
| Smoke corpus (Spk9, 2 windows) | `data_pipeline/measured_corpus_v42_smoke.npz` | ~2 MB | `6faebbcb07416c84` |

**Corpus dimensions:** 152 sequences × 1000 frames @ 100 fps (10 s windows), 19 speakers, 128 train / 24 test.

---

## 3. Sanity Gate Results (all PASS)

| Gate | Result |
|:--|:--|
| 19 speakers represented | ✅ PASS (set coverage exact) |
| CQ mean in [0.20, 0.85] | ✅ PASS |
| collision in (0, 1] | ✅ PASS |
| turbulence in (0, 1] | ✅ PASS |
| F0 medians within [60, 400] Hz | ✅ PASS |
| male median F0 < female median F0 | ✅ PASS |

**Oracle battery (egg_features, synthetic EGG):** 11/11 PASS — CQ recovery (3 frequencies), CQ monotonicity, collision finite/positive, jitter < 2%, channel_is_egg (2 tests).

---

## 4. Drop-In Compatibility with M5.5.11

`measured_corpus_v42.npz` mirrors the M5.5.11 `measured_corpus.npz` (10 speakers) key-for-key: `controls [N,T,6]`, `bio [N,T,4]`, `aco [N,T,5]`, `speaker [N]`, `split [N]`, `meta [N]`.

**Numerical cross-validation (Spk10, window 0):** v42 cq_mean = 0.597457942040975; M5.5.11 cq_mean = 0.597457942040975 — **bit-identical** (same window offset, same code path).

`train_bio_latent.py` can be pointed at `measured_corpus_v42.npz` without code changes.

---

## 5. Construction Notes

| Parameter | Value | Rationale |
|:--|:--|:--|
| SR (internal) | 16,000 Hz | DSS engine rate; matches egg_features |
| Window length | 10 s (1000 frames @ 100 fps) | Matches M5.5-09 / M5 training segment length |
| Start offset | 30 s | Skip calibration tone + recording onset (as M5.5.11) |
| EGG F0 band | 60–400 Hz | Running speech range (both M/F) |
| Posture source | tilt-derived v0 | PROXY; V4.2-A3 replaces with KAN inversion |

**v0 6D control construction:** identical to `measured_targets.py` (M5.5.11): `f0, tension(=CQ-derived), rms(=airflow), tilt(=larynx), vibrato_regularity, attack(=gradient)`. The tension channel uses EGG-CQ inversion (`tn = clip((cq_f - 0.25 + 0.15 * norm01(rms)) / 0.55, 0, 1)`), not the speech-centroid v0 proxy.

**HNR turbulence:** `hnr_proxy` (autocorr-based periodicity); mapped `0.8x + 0.1` to `[0.1, 0.9]` for sigmoid-compatible bio range (same as M5.5.11 `measured_targets`). Registered caveat (M5.5.11 §10.2): HNR conflates loudness; vacuum-clean HNR estimator queued.

---

## 6. Held-Out Speakers

| Spk | Gender | Role |
|:--|:--|:--|
| 9 | woman | **V4.2-02 coverage gap** (CQ std 0.162; M5.5.11 closure MAE 7.67% > gate 5%) |
| 19 | man | held-out (overlap with M5.5.11 test set) |
| 14 | man | held-out (overlap with M5.5.11 test set) |

The expansion from 10 → 19 speakers adds 9 new speakers (including Spk9) covering a wider CQ-dynamics range, directly addressing the V4.2-02 gate "held-out closure MAE < 5% (recover spk9 gap)".

---

## 7. Next Steps (P2 → P3 pipeline)

1. **V4.2-C2 integration:** point `train_bio_latent.py` at `measured_corpus_v42.npz` for head-B pre-training with REAL (not surrogate) targets. The posture dim (bio[...,3]) remains tilt-derived until V4.2-A3 provides KAN-inverted posture.
2. **Bridge calibrator** (`bridge_cq_estimator.py`): calibrate audio→CQ proxy on the AVID EGG ground truth → enables V4.1 Track-B supervised target generation (OpenSinger/Opencpop = no EGG, needs proxy).
3. **V4.2-02 gate** (KAN inversion stage): measure held-out closure MAE on Spk9 (target < 5%).

---

## 8. Artifacts

| File | Description |
|:--|:--|
| `data_pipeline/data02_avid_egg.py` | extraction script (19-spk, deterministic, resume) |
| `data_pipeline/measured_corpus_v42.npz` | head-B aligned corpus |
| `data_pipeline/data03_avid_egg/manifest_v42.json` | coverage + sha256 + gates |
| `data_pipeline/data03_avid_egg/{spk}.npz` | raw per-speaker state library |
| `data_pipeline/measured_corpus_v42_smoke.npz` | smoke artifact (Spk9, 2 windows) |
| `data_pipeline/test_egg_features.py` | oracle battery (11/11 PASS) |
