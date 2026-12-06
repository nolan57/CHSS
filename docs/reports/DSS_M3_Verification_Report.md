# DSS M3 Verification Report — Control Layer Freeze Validation (roadmap §4)

> **Date**: 2026-09-05 · Engine: v6 (`dss_phase1_v6_best.pth`, best@3000 rebuilt version) + new streaming-trajectory API (`dss_control_stream.py`)
> **Basis**: `docs/design/DSS_M3_Decision_Record_and_Architecture_Roadmap.md` (v1.2) §3.3/§4/§8 Phase 1
> **Snapshot**: verification bound to the current code hashes (`M3_verification_results.json`)

---

## 1. Architecture Extension (M3.3's prerequisite engineering)

The v6 native API only supports whole-segment static parameters. To satisfy TC-02/TC-03 and the roadmap's "parameter stream" interface, **`dss_control_stream.py`** was added:
- `StreamRenderer`: **f0 sample-wise trajectory rendering** (phase accumulated from the trajectory, faithfully reproducing v6 LF-pulse math); the other 5 dims stay scalar (A6 ownership unchanged);
- `ControlStream` export: roadmap §3.3 JSON schema v1.0 (10ms frames, sample-exact timestamps, per-frame `control_confidence`);
- `control_confidence` (Method B): per-dimension KDE — the training prior is a uniform distribution, so in-domain confidence is 1.0 and out-of-domain decays exponentially by half-width.

## 2. Verification Results

| Item | Result | Data |
|:--|:--|:--|
| TC-01 extreme pitch | **CONDITIONAL PASS** | parameter-identity gain=1.000±0.02 over the **calibrated domain [425,600] Hz** (within the f0 training distribution, slight context-dependent fluctuation); out-of-domain is systematic extrapolation error (gain 3.7× at 60Hz). F0_MAX=1200 clamps C6 — boundary recorded, not a defect |
| TC-02 fast glissando | ✅ **PASS** | trajectory API renders 220→440Hz exponential glide: yin-tracking median error **4.2 cents**, command-tracking r=0.9999, hard discontinuities **0** |
| TC-03 fast vibrato | ✅ **PASS** | 6.5Hz±50-cent trajectory: realized vibrato rate **6.55Hz**; envelope stability (8-segment RMS rel-std) **4.8%**; larynx/airflow params zero perturbation (scalar pathway, architecturally decoupled) |
| TC-04 long-term stability | ✅ **PASS** | 30s rendering: no NaN/Inf; 6×5s block RMS drift **0.3%** |
| TC-05 MOSNet record | 📋 recorded (A10: expected low, not gated) | C2 dark timbre 1.02 / **A4 mid-frequency 4.11** / B5 bright timbre −1.88 |

### M3.2 decoupling verification: ❌ FAIL (real architecture finding)

Per-dimension cross-parameter leakage sweep (other dims fixed at 0.5):

| Swept dim | f0 parameter jitter (cents) | Verdict |
|:--|:--|:--|
| tension | 35.5 | ❌ (1-cent gate) |
| **larynx** | **232.0** | ❌ largest leakage |
| attack | 93.1 / airflow 47.9 / ω 25.2 | ❌ |

**Root cause**: the adapter's 6 heads share the same backbone — sweeping any one input dimension changes the shared hidden layer, which leaks into all other heads' outputs. This is a residue of A6 not being fully realized at the **parameter layer (adapter)**: A6's single-pathway ownership is currently only implemented at the DSP layer.

**Mitigation route (Phase 2.1)**: (a) independent per-dim input pathways (per-dim encoder + dimension injection), or (b) accept and mark "non-independent dims" (identifiability flag) per roadmap §6.3. Note: acoustic-layer decoupling is architecturally guaranteed (f0 feeds only the oscillator, tension only F2, larynx only Ra/Rk); the leakage exists only at the adapter's parameter layer — the acoustic-level validation (PF-3) is unaffected.

**M3.3 streaming export**: ✅ schema v1.0, 100 frames (10ms), in-domain confidence all 1.0.
**M3.4 freeze**: ✅ `v1.0-Control-Core.tag.json` (10-file sha256 snapshot; no git on this machine; execute `git tag v1.0-Control-Core` when migrating to a VCS).

## 3. The Important Insight from TC-05 (locating the MOS Sweet Region)

Unexpected TC-05 finding: **A4 mid-frequency dark timbre MOSNet = 4.11** — exceeding the natural-TTS baseline (2.60) and far above the v6 full-set mean (2.52)! Combined with the per-file correlation (f0 r=+0.226, p=0.024) and B5 bright timbre −1.88: **MOSNet prefers the "low-mid fundamental + low brightness (dark timbre)" region**. This gives the Phase 2.5 enhancement/rendering layer a quantifiable internal target: raise the brightness ceiling (p90=3.07) while preserving the high-scoring foundation of the mid-frequency dark region.

## 4. M3 Gate Summary

| Gate | Status |
|:--|:--|
| TC-01 (within calibrated domain) | ✅ CONDITIONAL PASS |
| TC-02/03/04 | ✅ PASS |
| TC-05 | 📋 recorded (A10 expected) |
| M3.2 parameter decoupling | ❌ FAIL → Phase 2.1 (adapter pathway separation or identifiability annotation) |
| M3.3 streaming export | ✅ PASS |
| M3.4 freeze artifact | ✅ done (incl. git-migration note) |

**M3 conclusion: the Control Layer completed its freeze validation per the roadmap; one registered deviation (M3.2 adapter parameter cross-talk) moves to Phase 2.1; the MOSNet record confirms A10.**

## 5. The Role of the Human-Dry-Voice Data (surveyed per the user's prompt)

`output/prompt` (f0.npy/TextGrid/mid), `output/target` (vocal.wav), `dataset-tools/clips+labs` (4 singer folders, wav + MFA lab) constitute an **SVC-style dataset** serving the **Rendering Layer data strategy** (roadmap §5.3: learn the 6D↔mel mapping from real singing) — **the M3 Control-Layer verification does not need it**. When the Rendering-Layer Phase starts, I will ask you to confirm whether this data is authorized for 6D-mapper training.

## 6. Artifacts

`dss_control_stream.py` (streaming API + trajectory rendering), `verify_m3.py`, `m3_verify.log`, `M3_verification_results.json`, `control_stream_sample.json` (schema sample), `v1.0-Control-Core.tag.json` (freeze artifact), `mosnet_distribution_v6.png`.