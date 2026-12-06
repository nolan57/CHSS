# DSS T1-3a — Runtime Baseline Instrumentation Report

**Component:** Early-Insertion T1-3a (V4.0-D3 expansion, adopted 2026-09-18) — measurement infrastructure ONLY; no optimization, no implementation change
**Date:** 2026-09-18
**Evidence:** `DSS_project/perf_baseline.json` · script `DSS_project/perf_instrument_baseline.py` (fixed workloads, 1 warmup + median of 5, CPU, torch `get_num_threads` recorded)
**Disposition:** baseline for V4.0-D3 / V4.1-C5; deep optimization (vectorize → fuse → mixed precision) remains DEFERRED until V4.1-B1 + FD Adoption Decision Gate + D1/D2 settle the waveguide/data path

---

## 1. Baseline numbers (CPU, this workstation)

| Workload | Result | Notes |
|:--|:--|:--|
| W1 waveguide impulse render, B=1/8/32, 8192 lattice samples (94.7 ms audio) | RTF **9.60 / 9.52 / 10.03**; latency ~0.90–0.95 s | Python-loop lattice at its natural 86.5 kHz rate — the known D3 vectorisation target |
| W2 KAN 6-member ensemble `area()`, 960-frame batch | 0.29 s → **0.31 ms/frame** | production ensemble from `tmp_a4_ens.pt` |
| W3 flow-M6 8-step Euler sampler, 64 frames (0.64 s audio) | 47.3 ms → **RTF 0.074** | UNTRAINED weights — compute-path shape only, quality NOT claimed |
| W4 `JointGraphV42` end-to-end forward (64 frames) | 0.63 s | structural product-chain forward (L1 frozen → M5 → frozen L3 → flow-M6) |
| Memory | process RSS 206 → 802 MB across the suite | torch CPU tensors bypass tracemalloc — RSS is the authoritative figure (noted in JSON) |

## 2. Profiler hook (cProfile, W1 B=8)

`tract/waveguide.py: forward` holds **87% tottime**; `torch.cat` 7.5% (16,384 calls — the per-sample concatenation in the state update). The D3 optimisation target is therefore the lattice time loop + per-step tensor concatenation (pre-allocated state buffers / chunked ops), not the arithmetic. Top-12 cumulative rows are recorded verbatim in `perf_baseline.json`.

## 3. Reading

- The flow-M6 sampler is already within 1.5× of the V4.1-05 phase-acceptance RTF (< 0.05) **on CPU with untrained weights**; the GPU run (V4.1-B1) and later T1-3b work should clear it with margin — but the acceptance measurement belongs to V4.1-C5, this is only the baseline.
- The waveguide at natural rate is the real-time bottleneck by two orders of magnitude in its current unvectorised form; this is expected (Mode A scientific renderer; Mode B ships the distilled student, V4.0-D1) and is precisely what D3's profiler → vectorization → fusion sequence addresses.
- No implementation was modified: all measurement lives in `perf_instrument_baseline.py`; production modules were only imported and executed.
