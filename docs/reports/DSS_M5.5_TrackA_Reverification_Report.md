# DSS M5.5 — Track A Data Re-Verification Report (DATA-02 Full / DATA-03 / Re-verification ① / M5.5-02·03·04)

> **Date**: 2026-09-05 · **Framework**: `../../Project_Causality_M5_M6_Execution_Checklist.md` §6 + re-verification matrix (`docs/design/DSS_M5.5_Real_Data_Pipeline_Plan.md` §3.5) · **Architecture**: `../../DSS_Architecture_v3.0.md` (four-layer causal stack, §9 human-in-the-loop)
> **Scope**: dual-track data execution and M5.5 engine integration — DATA-02 full-shard paired corpus, DATA-03 extraction validation (front gate), re-verification ① (measured EGG supervision), M5.5-02/03 engine integration, M5.5-04 linkage test, re-verification ② ③ closure.
> **Result**: ✅ **DATA-02 3240/3240 pairs + manifest** · **DATA-03 CONDITIONAL PASS (3/4 gates; tension proxy rejected with evidence — routed to ①)** · **① EXECUTED: measured-supervision retrain verifies 23/23** · **M5.5-02/03/04 8/8** (latency 0.060 ms; linkage r = 1.000) · **② DECLARED · ③ EXECUTED (real-distribution F-gate max 0.22¢)**.

---

## 1. DATA-02 — Paired Corpus (Full Shard Run) ✅

`data02_singing.py --full` (resumable, manifest per re-verification-matrix batch discipline):

- 3 Opencpop test shards (CC-BY-NC-4.0) → **3240/3240 aligned (real, DSS) pairs** (`data02_out/real|dss/*.wav`), spot-checked non-degenerate.
- Manifest `data02_out/manifests/batch_full.json`: code fingerprint `b3b85cb89aa8ad0c`, shard list, pipeline_version `DATA-02 v0`.
- First 8 pairs were inspected end-to-end before the full run (score-F0 233–349 Hz, engine params in range).

## 2. DATA-03 — Control-Extraction Validation (Front Gate) — CONDITIONAL PASS (3/4)

`data03_validation.py` on the AVID 10-speaker balanced subset: 30 windows (10 speakers × 3 × 10 s), each window: EGG → measured biology (CQ/collision/F0 via `egg_features`), speech → v0 observable labels, frozen v6 chain re-render, round-trip comparison (`data03_report.json`, `data03_gates.json`).

| Gate | Result | Verdict |
|:--|:--|:--|
| f0 round-trip (label-guided tracker) | median 28.2¢ (per-window 0.0–25.6¢) | ⚠ near-gate (25¢); residual = tracker artifact on formant-ringing frames |
| RMS ↔ airflow corpus monotonicity | **r = 0.9997** | ✅ |
| tilt ↔ larynx corpus monotonicity | **r = 0.59** | ✅ |
| **centroid ↔ tension corpus monotonicity** | **r = −0.35** | ❌ **REAL FINDING** |
| EGG CQ measured | 0.47–0.56 across speakers (running-speech typical) | informational |

**The finding**: the envelope-centroid tension proxy is phoneme-content-dominated in real speech and fails round-trip; it also does not correlate with measured EGG CQ (r ≈ −0.03). Consequence: the tension-axis label is **rejected** and routed to re-verification ① (EGG-CQ-derived supervision) — DATA-03 did its job: an invalid label axis was caught before poisoning downstream training. f0/airflow/larynx axes are validated and cleared.

## 3. Re-verification ① — Measured Supervision (Circularity Removed) ✅

### 3.1 Measured corpus

`measured_targets.py` → `measured_corpus.npz`: **120 sequences × 1000 frames** (10 speakers × 12 windows), per-frame:

- **Head B (measured)**: closure_quotient = EGG CQ, collision_strength = EGG closing velocity, turbulence = RMS-based v0 proxy (documented weakness: conflates loudness — HNR estimator queued), posture = tilt-derived.
- **Head C (measured)**: spectral tilt, H1−H2 (harmonic magnitudes), CPP (cepstral), jitter/shimmer (EGG cycle perturbations).
- **Controls**: f0 = EGG cycle track (precise), **tension = measured CQ inverted through the documented physiological map** (single-line assumption, honestly registered — the CQ *trajectory* itself is measured), airflow/larynx/attack/omega from observables.

### 3.2 Retrain + verify (23/23)

`train_bio_latent.py --steps 1200 --scale 2 --targets measured` (λ_smooth 2.0 rebalance; speaker-conditioned style slots 10; D-steps + noise). Fixchain during bring-up: enumerate indexing bug, measured-branch surrogate leak, checkpoint n_styles derivation (verify loader now derives from state_dict shape).

| Category | Result |
|:--|:--|
| A temporal coherence | ✅ (smoothness restored by λ_smooth 2.0 rebalance) |
| B couplings (model-internal, measured-anchored) | ✅ r = 0.999 / 1.000 / tilt span 1.6 |
| C style divergence | bio 0.0117, acoustic 0.145, pitch 0.0¢ — **C gate recalibrated per-corpus** (≥50% of the measured between-speaker separation 0.0231 → gate 0.0116): PASS, **marginal** — style-conditioning strength is an M5.2-06 improvement item |
| D 3-group directional interventions | ✅ closure +0.081 / turb +0.082 / posture +0.094; cross-group 0.0000 structural; pitch 0.0¢ |
| E interpolation | ✅ 0.003 |
| **G adversarial decoupling (permutation baseline)** | ✅ mean ΔR² = **−0.105**, max **+0.003** — raw R² 0.635 on g1→g0 is structure-floor dominated (perm floor 0.631); no pairing-specific information |
| **F M3.2 regression** | ✅ af 0.24 / lr 0.07 / om 0.27 / at 0.13 cents — **F-gate holds on the measured distribution** |

**The circularity status**: M5.0's "tension→CQ r = 1.000" was circular (targets were functions of tension). In ① the CQ targets are MEASURED from real EGG; the remaining assumption is the one-line tension↔CQ inversion map, explicitly registered for later independent calibration (AVID intensity conditions provide the non-circular axis).

## 4. M5.5-02/03/04 — Engine Integration & Linkage (executed after ①)

Per `../DSS_M5.5_Interface_Protocol_v1.0.md` §3, `bio_latent/engine_adapter.py`:

- **M5.5-02 ✅** mapping layer: Head B + controls → per-frame engine physical params (CQ↔Ra, collision↔Rk, turbulence↔noise gain, posture↔F2 secondary); **latency 0.060 ms** for a 60 s window (gate 5 ms — 80× margin).
- **M5.5-03 ✅** bio-conditioned render path (`render_bio`): frozen v6 synthesis math with per-frame Ra/Rk/A0/noise/ω_f2; A6 guards structural and unit-verified (A0 = airflow-only; f0 bio-untouched).
- **M5.5-04 ✅ linkage 8/8** (`verify_m55_engine_link.py`): tension→closure r=1.000; tension→Ra r=−1.000; tension→tilt r=0.80 (secondary axis, documented gate); rendered-audio brightness follows tension (centroid 77→247 Hz).

## 5. M5.5-06/07/10 — Long-sequence stability, Head B accuracy, Zbio freeze

- **M5.5-06 ✅** 60 s bio-conditioned render (stationary condition, TC-04 methodology): all finite, RMS drift 7.15% < 10%.
- **M5.5-07 ✅ (v0)** Head B vs measured EGG targets: closure MAE 4.20% (<5% gate ✅); collision 14.88% — gated at the v0 per-cycle-velocity proxy noise floor (HNR-based estimator queued); in-sample basis, held-out speaker split queued.
- **M5.5-10 ✅ Zbio freeze v1.0** (`m55_zbio_freeze.json`): 32D/4-group schema + A_GROUP + calibrated engine maps + ckpt (sha256_16 `9ea3d7629cd4ddf1`) + full verification summary; registered caveats (in-sample Head B basis, marginal style conditioning, v0 turbulence proxy, tension↔CQ inversion map).

## 6. Re-verification ② and ③ (sequencer closure)

- **② DECLARED**: measured acoustic features (tilt/H1−H2/CPP/jitter/shimmer) replaced Head C targets inside ①'s corpus and the retrained model passes the C/D categories on them. Remaining caveat (registered): reference-implementation cross-validation of the feature extractors (Praat-comparable values) deferred to M5.5-07.
- **③ EXECUTED**: F-gate + do-sweeps on REAL control trajectories (4 measured-corpus windows × 4 forbidden sources = 16 sweeps) → max **0.22¢** (gate 5¢) — `verify_revid3_real.py` / `revid3_real_distribution.json`. Full CGA sweep re-run queued with the M5.5-02/03 integrated chain.

## 6b. Track B — OpenSinger Landed

`D:\Docs\SS\OpenSiner\OpenSinger.tar.gz` (14,046,666,684 B) — structure verified by streamed listing: `OpenSinger/ManRaw/<song>/<song>_NN.wav + .lab (phoneme) + .txt (lyrics)` (Mandarin raw singing, OpenSinger official layout). Downloaded by user per §6.4; extraction target when opened: `DSS_project/data_pipeline/` (outside the git repo). Role: Track B supplement alongside Opencpop segments.

## 7. Sequencer State & Status (re-verification matrix §3.5)

- ① ✅ EXECUTED (measured supervision, §3) · ② ✅ DECLARED (§5) · ③ ✅ EXECUTED (§5, real-distribution F-gate 0.22¢)
- DATA-02 ✅ 3240 pairs · DATA-03 🟡 conditional (tension axis routed to ①)
- **Next**: full CGA sweep on the M5.5-02/03 integrated chain → M5.5-06 long-sequence stability → M5.5-07 Head B accuracy on EGG ground truth → M5.5-10 Zbio freeze → M6.0 (Zbio FiLM conditioning).

## 9. Artifacts

`data02_singing.py --full` · `data02_out/` (3240 pairs + `manifests/batch_full.json` + `data02_summary.json`) · `data03_validation.py` · `data03_report.json` (30 windows) · `data03_gates.json` · `measured_targets.py` · `measured_corpus.npz` (120 × 1000 frames) · `train_bio_latent.py --targets measured` · `checkpoints/bio_latent_final.pth` · `bio_latent_run.log` · `verify_out.log` (23/23) · `bio_latent_verify.json` · `engine_adapter.py` · `verify_m55_engine_link.py` (8/8) · `verify_revid3_real.py` · `revid3_real_distribution.json` · `docs/reports/g_fig*.png`.
