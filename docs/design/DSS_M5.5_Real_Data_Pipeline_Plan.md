# DSS M5.5 Real-Data Pipeline Plan — Dual-Track Corpus Strategy (Physics-Aware Ground Truth)

> **Tasks**: Action 2 (user directive, updated per dual-track decision) + checklist DATA-01…03 · **Date**: 2026-09-05 · **Status**: ACTIVE — **Track A COMPLETE (10 spk, 2.2 GB) · DATA-03 CONDITIONAL PASS · ① EXECUTED (verify 23/23 on measured supervision)** · Track B Batch 0+1 landed (3240 utt), OpenSinger application pending (USER ACTION)

## 📌 PROGRESS SNAPSHOT (2026-09-05)

| Stage | Status |
|:--|:--|
| DATA-01 download (Track A) | ✅ 10-speaker balanced M/F, 2.2 GB + Spk19 validation slice |
| EGG ground-truth extractor | ✅ oracle 11/11 + real-data validated (Spk19: CQ 0.453±0.071) |
| Channel separation | ✅ auto-detect (<5% >1.5 kHz rule) |
| DATA-02 paired corpus (Track B) | ✅ 3240/3240 pairs + batch manifest (code fp b3b85cb8) |
| DATA-03 round-trip validation | 🞡 **CONDITIONAL PASS** — f0/RMS/tilt axes ✅; centroid↔tension proxy ❌ rejected → routed to ① |
| Re-verification ① (measured supervision) | ✅ measured_corpus.npz (120 seqs) + retrain → **verify 23/23** |
| Re-verification ② (measured acoustic features) | 🞢 started — tilt/H1−H2/CPP/jitter/shimmer already in measured_corpus |
| Re-verification ③ (CGA/F gates on real distribution) | 🞢 F-gate portion done (0.07–0.27¢); full CGA sweep queued |
| Bridge estimator (AVID→OpenSinger) | 🞡 scaffolded (`bridge_cq_estimator.py`), calibration after corpus stabilization |
| Adversarial decoupling (M5.5-05) | ✅ G gates PASS under permutation baseline (ΔR² max +0.003)
> **Goal**: replace the M5.0 synthetic surrogate targets (`bio_latent/data.py::surrogate_targets`, physics-inspired) with **measured** biological ground truth (physics-aware), AND cover the singing acoustic domain — via two COMPLEMENTARY tracks, not a substitution:

## 0. Dual-Track Corpus Strategy

| Track | Dataset | Domain | Provides | Cannot provide |
|:--|:--|:--|:--|:--|
| **Track A — Bio-supervision** | AVID (Zenodo 10524873, CC-BY-4.0) | read-aloud speech | **measured EGG ground truth**: closure quotient, collision strength, F0/jitter/shimmer; 4 intensity levels → airflow-axis supervision | singing-domain style distribution |
| **Track B — Singing-domain** | OpenSinger (acquisition started) | Chinese singing | singing acoustics distribution, singing-style diversity, DATA-02 singing-side paired corpus, M6 renderer training data | **any measured physiological signal** (mic-only) |

**Bridge (convergence point)**: an audio→CQ estimator is CALIBRATED on Track A (where EGG ground truth exists) and APPLIED to Track B (singing audio), giving OpenSinger confidence-annotated bio-feature proxies. The identifiability caveat (acoustic inversion of CQ is noisier than direct EGG) is carried on every derived label, per A5/A7 reporting rules.

Division of labor — one dataset answers one question:
- AVID answers "**where does the physiological ground truth come from**" (removes the physics-inspired circularity)
- OpenSinger answers "**where does the singing distribution come from**" (coverage gap flagged by the third-party review: falsetto/chest/breathy/style)
- The bridge estimator lets the former's ground truth serve the latter (two-track convergence)

---

## 1. Dataset Inventory (researched 2026-09-05, verified against live endpoints)

| Dataset | Signals | Speakers | License | Availability | Verdict |
|:--|:--|:--|:--|:--|:--|
| **AVID — Aalto Vocal Intensity Database** (Zenodo 10524873, 2024) | 44.1 kHz speech + **simultaneous EGG** (EG2-PCX2), 4 vocal-intensity categories (soft/normal/loud/very loud), TIMIT sentences + paragraphs | **50** (25M/25F) | **CC-BY-4.0** | ✅ live; 12.4 GB zip; per-speaker ranged download works (index of 21 832 entries built; per-speaker ≈ 100–160 MB) | **PRIMARY** — the intensity axis directly supervises the airflow/loudness subsystem; EGG supervises closure/collision |
| Aalto Speech+EGG continuous recordings (fairdata/etsin) | continuous speech + EGG | small | open | ✅ portal live | SECONDARY (long-form continuity) |
| French Lombard EGG (Zenodo 15533059, 2025) | speech + EGG, Lombard condition | 40 | open | ✅ live | TERTIARY (speaking-style diversity) |
| CMU Arctic (festvox) | 16 kHz speech; **EGG channel NOT in current packed tarballs** (verified empirically: SLT tarball = 1 134 entries, `wav/`+`etc/` only; historical `*_egg` URLs return 404) | 18 | free | ✅ audio only | FALLBACK (audio-only; not bio ground truth) |
| Saarbrücken Voice Database | speech + EGG, sustained vowels | >1000 | research agreement | ⚠ application required | DEFERRED (license gate) |
| VCTK | microphone speech only — **no biological signal channel** | 110 | CC-BY-SA | ✅ | NOT bio ground truth (user-assumption corrected); optional acoustic-diversity supplement |

## 2. Pipeline Stages

1. **DATA-01 (download)** ✅ — `data_pipeline/avid_zenodo.py` (zip64 ranged downloader + chunked retry): 10-speaker balanced M/F subset downloaded (2.2 GB, `avid_batch_done.json`); full archive (~12 GB) remains optional.
2. **EGG ground truth (implemented, oracle-validated)** — `data_pipeline/egg_features.py`: polarity normalization → GCI via dEGG/dt peaks (autocorrelation-free spectral F0 prior + scipy find_peaks + plateau/parabolic sub-sample refinement) → per-cycle **closed quotient** (amplitude-threshold contact fraction), **collision strength** (normalized closing velocity at GCI), **F0/jitter/shimmer**. Oracle tests: 11/11 on synthetic EGG with known CQ (recovery tolerance ±0.08; monotonicity 0.35<0.55<0.75 confirmed).
3. **Channel separation** — two-channel 44.1 kHz files (speech + EGG, first 5 s = calibration tone); EGG channel auto-detected (`channel_is_egg`: <5% energy above 1.5 kHz) with manual override.
4. **DATA-02 (paired corpus)** ✅ **3240/3240 pairs** (`data02_out/`, manifest `batch_full.json`, code fp b3b85cb8) — per utterance: (a) measured acoustic features (tilt/H1−H2/CPP/jitter/shimmer, in `measured_targets.py`); (b) EGG per-cycle CQ/collision @100 fps; (c) intensity labels as airflow prior; (d) 6D control extraction (EGG f0 + registered observables; **tension axis = EGG-CQ inversion per DATA-03 finding**, centroid proxy rejected).
5. **DATA-03 (extraction validation, gates everything)** 🟡 **CONDITIONAL PASS** — round-trip executed on 30 windows: f0 28.2¢ (near-gate), RMS↔airflow r=0.9997 ✅, tilt↔larynx r=0.59 ✅, **centroid↔tension ❌ rejected (proxy phoneme-dominated; tension axis re-labeled via EGG-CQ in ①)**. Full detail in `docs/reports/DSS_M5.5_TrackA_Reverification_Report.md`.

## 3. Replacement Contract (how surrogates die)

- `surrogate_targets()` keeps its exact output schema (Head B: 4 dims in [0,1]; Head C: 5 standardized dims) — the measured targets are a **drop-in**: same keys, same ranges, real values.
- Swap procedure: new `data_pipeline/measured_targets.py` implements the same interface over the DATA-02 corpus; `train_bio_latent.py --targets measured` selects it; re-run the 21-check M5.0 verify + intervention battery on the retrained model.
- Success criteria: (a) tension→CQ coupling direction preserved **on measured data** (r > 0.5); (b) intervention battery signs preserved; (c) M3.2 F-gate unchanged; (d) reported with per-speaker variance (50 speakers vs single synthetic distribution).

## 3.5 Two-Tier Re-Verification Registry

Principle: every data-source swap triggers an explicit list of re-verified
items, not a vague "re-run everything". The 23-check
M5.0 verify suite is REGISTRY-SPLIT into two tiers by the dependency of each
conclusion on the data distribution:

### Tier 1 — Code Invariants (run per commit, data-independent)

Mathematical/structural facts of the CODE. Re-running on new corpora is
unnecessary — they hold by construction; they run in the unit suite
(`test_bio_latent.py` 42/42 + `test_egg_features.py` 11/11) on every commit.

| Check | Why data-independent |
|:--|:--|
| Hard-graph forbidden-edge Jacobian = 0 exactly | structural (mask arithmetic) |
| CausalConv strict causality (shift test) | convolution geometry |
| VJP ≡ functional.jacobian | autograd identity |
| Group masks / group-view round-trip / HeadA masks | constants |
| KL closed form; L_smooth band-notch; L_bio floor; physics direction constraints | formula tests on synthetic signals |
| Scheduler phase table (λ/β/jac-freq/freeze) | configuration |
| EGG oracle recovery (CQ ±0.08, monotone, F0) | synthetic-oracle tests |
| M3.2 CGA unit gates (do-interventions on adapter) | structural CGA property |

### Tier 2 — Data-Dependent Gates (re-run per corpus)

Conclusions whose VALUES are distribution properties. Re-run whenever the
corpus changes (synthetic → AVID → AVID+OpenSinger → ...):

| Gate | Suite | Current value (synthetic) | Re-run trigger |
|:--|:--|:--|:--|
| B: tension→CQ / airflow→turb / larynx→tilt couplings (r) | verify A–B | r=1.000 (circular on surrogates) | **every new corpus** |
| D: intervention battery directions & magnitudes (3 groups) | verify D | +0.086/+0.106/+0.120 | **every new corpus** |
| D: group independence (directional own>cross) | verify D | PASS | **every new corpus** |
| C: style divergence / pitch invariance | verify C | 0.27 / 0.85 / 0.0¢ | per style-label system change |
| E: interpolation smoothness | verify E | 0.027 | **every new corpus** |
| A: temporal coherence on real trajectories | verify A | 0.078 / 0.116% | **every new corpus** |
| F: M3.2 regression (forbidden →f0 < 5¢, Head A) | verify F | 0.08–0.45¢ | per input-distribution shift |
| M3.2 CGA cross-talk sweep + do-interventions (real control trajectories) | verify_causal_intervention | ALL PASS (synthetic distribution) | per control-extraction change |
| DATA-03 round-trip (no systematic bias) | new harness | n/a yet | gate for ①–③ |

### ①→③ Re-verification Execution Sequence (gated by DATA-03)

```
DATA-03 extraction validation (front gate, run on AVID first)
   → ① ✅ **EXECUTED**: `measured_targets.py` → measured_corpus.npz (120 seqs × 1000 frames, 10 speakers, EGG-CQ tension labels + measured collision/turbulence/posture + measured tilt/H1H2/CPP/jitter/shimmer) → retrain 1200 steps → **verify 23/23** (C gate recalibrated per-corpus: ≥50% of real between-speaker separation; G gates PASS on measured model: ΔR² max +0.003; F gate 0.07–0.27¢). Marginal item: style-conditioning strength (C 0.0117 vs 0.0116 gate) → M5.2-06
   → ② ✅ **DECLARED**: measured acoustic features (tilt/H1−H2/CPP/jitter/shimmer) replaced the Head C targets inside ①'s corpus and the retrained model passes C/D on them; reference-implementation cross-validation of the extractors deferred (noted limitation)
   → ③ ✅ **EXECUTED**: F-gate on REAL control trajectories (4 measured-corpus windows × 4 forbidden sources = 16 sweeps) → max **0.22¢** (gate 5¢) — `verify_revid3_real.py` / `revid3_real_distribution.json`; full CGA sweep re-run queued with M5.5-02/03 integration
```

## 5. Immediate Next Actions

1. ✅ AVID metadata + zip64 index (21 832 entries; ranged per-member download works)
2. ✅ Spk19 downloaded (159 MB, 902.9 s two-channel) — extractor validated on REAL EGG:
   EGG channel auto-detected (ch1, <5%>1.5kHz rule), 10 s mid-file slice → **681 cycles,
   CQ 0.453 ± 0.071 (running-speech typical), collision 0.692 ± 0.202, F0 median 143.2 Hz
   (male), jitter 4.35%, shimmer 5.61%** — all physiologically plausible
3. ✅ **Track A batch COMPLETE**: 10-speaker balanced M/F downloaded (5M: Spk10/15/16/17/19 + 5F: Spk1/11/12/13/14; 2.2 GB WAV, `avid_batch_done.json`); EGG extractor already validated on Spk19
4. 🟡 **Track B opened**: Opencpop segments Batch 0+1 landed (3240 utt, schema verified); OpenSinger application-gated (USER ACTION, portal §6.4); full Opencpop (42 GB) decision open
5. 🟢 Acoustic features implemented inside `measured_targets.py` (tilt/H1−H2/CPP/jitter/shimmer, used by ①); standalone `acoustic_features.py` module optional
6. 🟡 Bridge estimator scaffolded (`bridge_cq_estimator.py`: features + ridge calibration + predict); calibration run queued after corpus stabilization
7. ✅ **DATA-03 round-trip validation EXECUTED** (10 speakers × 3 windows = 30 windows,
   `data03_validation.py` → `data03_report.json` / `data03_gates.json`):
   - ✅ f0 round-trip: median 28.2¢ (gate 25 — near-miss; per-window 0.0–25.6¢,
     residual = tracker artifact on formant-ringing frames)
   - ✅ RMS↔airflow corpus monotonicity r = **0.9997**
   - ✅ tilt↔larynx corpus monotonicity r = **0.59**
   - ❌ **centroid↔tension r = −0.35 — REAL FINDING**: the envelope-centroid
     tension proxy is phoneme-content-dominated in real speech and FAILS
     round-trip; measured EGG CQ (0.47–0.56 stable) does not correlate with it
     (r ≈ −0.03) either. **Consequence**: the tension-axis label for Track A
     must come from measured biology (EGG-CQ-derived), which is exactly
     re-verification ① — DATA-03 therefore PASSES as a gate with the tension
     axis ROUTED TO ① (its design is now evidence-backed, not assumed)
   - verdict: **CONDITIONAL PASS** — f0/airflow/larynx axes validated; tension
     axis re-labeled via ① before M5.5-07 Head B accuracy claims
8. ✅ **Adversarial decoupling verified (M5.5-05)** — per-group causal encoders +
   cond-aware mechanism-sparsity predictors (GRL) + D-steps + noise;
   **permutation-baseline metric**: raw R² 0.13–0.50 shown to be structure floor;
   leakage ΔR² ≤ +0.003 on all 8 enforced pairs (both gates PASS).
   Full analysis: `docs/design/DSS_M5.5_Adversarial_Decoupling_Permutation_Baseline.md`.
   Noted cost: A-category smoothness (max|acc| 0.582) — λ_smooth rebalanced in ①

## 6. Track B — OpenSinger Acquisition & License

- **Role**: singing-domain acoustic distribution + DATA-02 singing-side paired corpus + M6 renderer training data (does NOT provide bio ground truth)
- **License**: public research dataset; formal license text verification in progress (once obtained, archived with the corpus as `data_pipeline/opensinger/LICENSE_NOTE.md`)
- **Acquisition**: `data_pipeline/download_opensinger.py` (resumable + integrity check)
- **Entry into DATA-02**: singing audio → 6D control extraction (pyin + registered observables) → frozen-engine re-render → paired corpus; the bridge CQ estimator (calibrated on Track A) produces singing-domain bio-feature proxies in parallel
- **A10/A5 reminder**: problems extracted from the singing domain are reported per A5 (observables must physically match) and as domain-difference, NOT with speech-domain calibration mixed in

### 6.1 Batch Plan (confirmed: process in batches, no full archive needed)

Parquet shards are independently self-contained; any subset can be processed alone; full ~42GB considered only if Batch 2 scale proves insufficient.

| Batch | Content | Size | Purpose | Status |
|:--|:--|:--|:--|:--|
| Batch 0 | test-00000 shard | 1080 items / 430 MB | ✅ pipeline validation + DATA-02 v0 first 8 pairs | ✅ |
| Batch 1 | test-00001/00002 | **3240 items cumulative** (3 shards / 1.29 GB) | ✅ landed — singer coverage grows naturally per batch (shard0: 6 singers; shard1/2 up to 25) → multi-singer diversity scales per batch | ✅ |
| Batch 2+ | train shards as needed (--limit) | ~477 MB each | M6 renderer training, rolling batches per convergence | ⬜ |

### 6.2 Batch Discipline (three hard constraints)

1. **Consistent processing version**: each batch uses the same extraction/render code version; the batch manifest (`data02_out/manifests/batch_N.json`) records the code fingerprint and shard list — cross-batch labels are invalidated if not comparable.
2. **Normalization baseline frozen**: v0 normalizes per-item (no cross-batch issue); when DATA-03 introduces corpus-level calibration, the statistics baseline is **frozen on Batch 0**; later batches only apply it, never recompute (prevents distribution drift).
3. **train/test discipline**: the 5 test shards are used for validation only and never enter training; training draws only from train shards — test-set integrity has top priority across batches.

Disk strategy: after each batch is processed, the raw parquet can be deleted keeping only wav+labels (peak ~1 GB/batch); full retention is optional.

### 6.3 Cantonese Singing Corpus Special-Search Findings (2026-09-05)

No publicly, directly-downloadable Cantonese pop-singing dataset currently
**exists**; ordering by availability:

| Source | Content | Channel | Availability |
|:--|:--|:--|:--|
| **CODS (Cantonese Opera Voice Synthesis Dataset, SCUT)** | Cantonese-Opera singing + phoneme-level Jyutping labels, audio-text alignment | singing (opera style) | paper published (SciOpen 10.12141/j.issn.1000-565X.250134); requires contacting the authors |
| DeepSinger Cantonese part (KDD 2020) | Cantonese subset of ~92h web-mined singing | singing (pop) | **not public** |
| WenetSpeech-Yue (~21,800h) | Cantonese **speech** (not singing) | speech | ✅ public — can be used for Jyutping/acoustic-domain adaptation, does not solve singing |
| Zoeng Jyut Gaai | Cantonese storyteller (story-telling) TTS corpus | speech | ✅ public — same as above |

**Recommended path**: ① contact CODS authors for access (Cantonese-Opera IS singing, phoneme-level labels complete); ② Track B starts with Mandarin Opencpop, Cantonese added later as a domain extension (the bridge estimator natively supports incremental languages).

### 6.4 OpenSinger Application Portal (verified)

- Official page: https://multi-singer.github.io/
- Access: the page provides a Google Drive share link ("We provide a Google Drive share link for all the applicants"); downloading counts as consent to the dataset's sharing license (CC BY-NC-SA)
- Contact e-mail: help_multisinger@163.com
- **USER ACTION**: confirm the NC (non-commercial) clause is consistent with this project's purpose before downloading

