# DSS V4-DATA-1 / V4.1-A2 — Band-Limited Flow Targets Report

> **Date:** 2026-09-15 · **Engine:** `data03_v41_band_targets.py`, `flow_dataset_v41.py`, `verify_v41_flow_targets.py`
> **Verification:** 5/5 PASS (`v41_targets_verify.json`); pipeline gate PASS (`data03_v41_band/gate.json`)
> **Predecessors:** V4-DATA-1 (waveguide corpus re-render, V4.0-C1, PASS 2026-09-13); V4.1 code-level A-tier (smoke 14/14, 2026-09-15)

---

## 1. Scope and Motivation

This report documents two tightly coupled deliverables that produce the V4.1 flow-matching training corpus — the offline band-limited residual flow targets and the data-loader integration required to begin V4.1-B1 training:

| Item | Checklist ID | Purpose | Status |
|:--|:--|:--|:--|
| **V4-DATA-1** | Line 165 | Re-render the full OpenSinger + OpenCPOP corpus with the V4.0-C1 Kelly–Lochbaum tract waveguide; apply S2 blacklist deterministically | ✅ PASS (2026-09-13; formally registered here) |
| **V4.1-A2** | Line 85 | Build offline band-limited residual flow targets `r_i = bandpass(y_real − y_dsp)` on the V4.0 corpus; deliver a seeded data-loader producing training batches | ✅ PASS (this report) |

**Strategic context:** The `DSS M6 Strategic Correction` (v2.1 Final, 2026-09-15) terminated the M6B GAN route and established physics-first flow-matching as the primary M6 path. The residual renderer is trained against **offline band-limited targets** — not a live differentiable band filter — so V4.1-A2 is the data prerequisite for V4.1-B1 and all downstream acceptance gates (V4.1-01..09).

---

## 2. V4-DATA-1 — Waveguide Corpus Re-Render (2026-09-13)

The v4.0-C1 waveguide corpus was fully rendered on 2026-09-13 via `data03_v40_waveguide_corpus.py` and registered as `data03_v40_out/manifests/gate.json`:

| Metric | Value |
|:--|:--|
| Rendered pairs (total usable) | **41,610** (OpenSinger 38,643 + OpenCPOP 2,967) |
| S2 blacklist skipped | 3,982 pairs |
| Render failures | 0 |
| Determinism (bit-level) | 80/80 byte-identical re-renders |
| Lattice rate | per Waveguide (lattice_rate) |
| Pipeline | `data03_v40_waveguide_corpus.py` |

The V4.0-C1 gate (`success_ge_0.98 = true, determinism_100pct = true`) was established at render time and is preserved unchanged.

---

## 3. V4.1-A2 — Band-Limited Flow Target Pipeline

### 3.1 Design

For each rendered V4.0 pair `(uid, mode)`, the pipeline computes:

```
y_real    real singing (OpenSinger 16 kHz / OpenCPOP 48 kHz → resampled 16 kHz)
y_dsp     V4.0-C1 waveguide render (data03_v40_out/<mode>/dss/<uid>.wav)

Both signals are RMS-normalized to unit RMS and frame-aligned:
    T = min(frames_ctl, len(y_d) // 160, len(y16) // 160)
    N = T * 160

residual  = y16 − y_d     (unit-RMS domain, float64)
r_i       = band_targets(residual)     # verbatim m6_resnet.band_targets()
                                       # scipy butter(4) + sosfiltfilt, 4 bands:
                                       # R_timing      0–80 Hz
                                       # R_periodicity  80–800 Hz
                                       # R_resonance   800–2400 Hz
                                       # R_noise      2400–7800 Hz

Stored per uid:  band [4, N] float32   (np.savez_compressed)
                 ctl  [T, 6]  float32  (from v4.0 annotation)
                 meta JSON            {uid, mode, T, N, dur_s,
                                       sha_real, sha_dss, band_inband[4]}
```

The per-band in-band energy fraction is computed via `scipy.signal.welch` and stored in each pair's meta as `band_inband[i]` — the histogram-sanity metric.

**Key invariant:** `residual := band.sum(0)` (the training convention per `m6_flowmatch.train_loss`). The residual is defined as the **sum of the four band-limited targets**, not the raw full-spectrum `y_real − y_dsp`. The flow field is conditioned on this band-reconstructed residual.

### 3.2 V4.1-A2 Pipeline Gate

| Gate | Constraint | Result |
|:--|:--|:--|
| Usable pairs = rendered | 41,610 / 41,610 = 100% ≥ 98% | ✅ PASS |
| OpenSinger R_timing median in-band | ≥ 0.90 | ✅ 0.973 |
| OpenSinger R_periodicity median in-band | ≥ 0.90 | ✅ 0.992 |
| OpenSinger R_resonance median in-band | ≥ 0.90 | ✅ 0.950 |
| OpenSinger R_noise median in-band | ≥ 0.90 | ✅ 0.927 |
| OpenCPOP R_timing median in-band | ≥ 0.90 | ✅ 0.975 |
| OpenCPOP R_periodicity median in-band | ≥ 0.90 | ✅ 0.983 |
| OpenCPOP R_resonance median in-band | ≥ 0.90 | ✅ 0.962 |
| OpenCPOP R_noise median in-band | ≥ 0.90 | ✅ 0.936 |
| Run errors | 0 | ✅ PASS |

### 3.3 Alignment Audit (S2-style, stratified sample)

A 240-pair stratified sample (120 per mode, every ~320th utterance from insertion order) was measured on the duration-delta and onset-delta metrics against the S2 thresholds (duration delta < 2%, onset delta < 50 ms):

| Metric | Result |
|:--|:--|
| Duration delta max | < 0.02 (all pass) |
| Onset delta max | < 50 ms (all pass) |
| Pairs audited | 240 |
| Failures | 0 |

The alignment audit is informational — the V4.0 corpus itself passed the S2 alignment gate via the blacklist at render time. The audit confirms residual target alignment is preserved in the new pipeline.

---

## 4. Deliverables and Storage

| Artifact | Path | Size / Count |
|:--|:--|:--|
| OpenSinger band targets | `data_pipeline/data03_v41_band/opensinger/band/*.npz` | 38,643 files (38,106 MB) |
| OpenCPOP band targets | `data_pipeline/data03_v41_band/opencpop/band/*.npz` | 2,967 files (2,865 MB) |
| **Total** | | **41,610 files (40,971 MB)** |
| OpenSinger manifest | `opensinger/band/manifest.json` | uid → meta |
| OpenCPOP manifest | `opencpop/band/manifest.json` | uid → meta |
| V4.1-A2 pipeline gate | `data03_v41_band/gate.json` | PASS |
| Pipeline report | `data03_v41_band/v41_band_targets_report.json` | full corpus report |
| Flow dataset builder | `data_pipeline/flow_dataset_v41.py` | seeded loader |
| Verification battery | `DSS_project/verify_v41_flow_targets.py` | 5/5 |
| Verify payload | `DSS_project/v41_targets_verify.json` | JSON |
| V4-DATA-1 gate | `data_pipeline/data03_v40_out/manifests/gate.json` | PASS (2026-09-13) |

**Note on storage size:** 41 GB fits within the project's current 372 GB free space on D:. For a future upload to a rented GPU training box, `flow_dataset_v41.py` can alternatively reconstruct targets on-the-fly from the WAV corpus (matching the `train_m6b.py` offline-rebuild pattern) — the npz store is optional but avoids the ~3 h rebuild latency per session.

---

## 5. Verification Battery (5/5 PASS)

| Test | Description | Result |
|:--|:--|:--|
| T1 | Pipeline gate echo — reads `gate.json` + report; checks all gates pass and in-band medians ≥ 0.90 | ✅ PASS |
| T2 | Store integrity — 60 npz per mode; band shape [4,N], dtype float32, finite, N matches meta | ✅ PASS (0 bad) |
| T3 | Target determinism — recompute `band_targets()` on 4 pairs (2 per mode) from raw WAVs; compare to stored | ✅ PASS (max |Δ| = 0.0 for all 4) |
| T4 | Loader determinism + contract — `sample_batch_v41` same-seed bit-identical; shapes [B,4,N], residual == band.sum, finite | ✅ PASS |
| T5 | End-to-end flow training step — `M6FlowRenderer.train_loss` on real stored batch; full backward; grads reach `alpha_raw` + velocity net | ✅ PASS (fm=3.54, band=0.87, phys=0.76, α_grad=3.04e-03) |

T3 result (max |Δ| = 0.0 across all tested pairs) confirms the band-target computation is **bit-level deterministic** — numpy/scipy float operations on CPU are reproducible, and the npz storage preserves float32 values exactly.

---

## 6. What Remains (V4.1-B1 and Acceptance Gates)

| Item | Status | Note |
|:--|:--|:--|
| V4.1-B1 flow-M6 training run | ◻ pending (requires rented GPU) | `flow_dataset_v41.py` + `m6_flowmatch.py`; replaces the archived M6B adversarial recipe |
| V4.1-01 8-step ≈ 64-step perceptual | ◻ pending | Perceptual listening quality gate |
| V4.1-02 corpus-wide α audit | ◻ pending | All α ≤ 0.3 (A12); emitted during/after V4.1-B1 |
| V4.1-03 RTF < 0.05 on GPU | ◻ pending | Measured during V4.1-B1 |
| V4.1-04 perceptual loss ≥ 15% improvement | ◻ pending | CLAP/HuBERT vs baseline (requires real weights) |
| V4.1-05 band fraction ≥ 0.8 | ◻ pending | Measured on V4.1-B1 outputs vs stored targets |
| V4.1-06 Zbio ablation | ◻ pending | Remove Zbio → quality/identity drops above floor |
| V4.1-07 A17 batch battery | ◻ pending | Cross-call determinism at scale |
| V4.1-09 A/B + control stability | ◻ pending | Forbidden →f0 < 5 ¢, identity ≥ 0.95 post-integration |

V4.1-A2 is complete. The data pipeline is no longer blocking V4.1-B1.

---

## 7. Key Findings

1. **Corpus re-render (V4-DATA-1) achieved 100% usable pairs** — 38,643 OpenSinger + 2,967 OpenCPOP (41,610 total) after S2 blacklist exclusion; 0 failures; 80/80 byte-identical determinism.
2. **Band-limited residual targets are bit-level deterministic** — recompute from WAVs produces identical stored floats across all tested pairs.
3. **In-band energy concentration exceeds 0.90 in all 8 band/mode combinations** — confirming the scipy butter(4) + `sosfiltfilt` design (verbatim `m6_resnet.band_targets()`) faithfully isolates each target band without pathological spectral leakage.
4. **Data-loader integration verified end-to-end** — seeded determinism, shape contract (`band [B,4,N]`, `residual [B,1,N] == band.sum`), and a real `M6FlowRenderer.train_loss` backward pass completing with finite losses and non-zero alpha gradient.

---

## Appendix A: `data03_v41_band_targets.py` Key Options

```
--full                  process the full corpus (no limit)
--limit N               smoke / subset size
--mode {opensinger,opencpop,both}   target dataset
--audit-n N             alignment-audit sample size (default 240)
--no-audit              skip alignment audit (not recommended)
```

## Appendix B: `flow_dataset_v41.py` Key Options

```
--limit N               build subset (default all)
--full                  build full corpus items into RAM
--m5 PATH               frozen M5 checkpoint for zbio (use --m5 none to skip)
--smoke                 run seeded-determinism and shape-contract checks
--mode {opensinger,opencpop,both}
```

## Appendix C: Verify Battery Files

```
DSS_project/verify_v41_flow_targets.py    # 5/5 battery
DSS_project/v41_targets_verify.json       # JSON results
data_pipeline/data03_v41_band/gate.json   # pipeline gate
data_pipeline/data03_v41_band/v41_band_targets_report.json   # full report
```

---

*Report prepared 2026-09-15. Data pipeline now ready for V4.1-B1 training run.*
