# DSS V4.2-B1 — FDTD-Validated Geometry Proxy Labels Report

**Date:** 2026-09-17
**Series:** V4.2 (Bio Inversion + Joint Fine-Tuning) — KAN evidence ladder **L1**
**Scope:** V4.2-B1 geometry proxy labels — ≥ 500 FDTD-validated tract-geometry annotations with per-utterance metadata + checksums (Z_resonance supervision/eval)
**Status:** ✅ **COMPLETE — builder 755/800 validated, gate suite 20/20 ALL PASS** (CPU-only)
**Evidence class:** PROXY (FDTD-validated parametric tract family), ladder L1, **G1 only — G2 not claimable** (see §7)

---

## 1. Objective

Produce the supervision/eval asset that V4.2-C1/C2 consume for Z_resonance: a curated, checksummed set of **tract-geometry annotations** that have been **independently validated** with the V4.0-C4 FDTD-Webster solver (the A4 discipline). Each annotation carries:

- the physical 44-segment area profile (the proxy geometry ground truth, cm²);
- the associated 19-node coarse spline control CSA (the A2/A3 inversion target, cm²);
- the acoustic input spectrum (`feats96`, unit-L2) and respiration channels (`u`, `p`);
- the A2 **inverted** geometry and its A16-B flag / inversion LSD / geometry MAE (inversion-quality metadata);
- per-utterance metadata (utterance id/name, frame index, split) and an artifact checksum.

Acceptance (checklist §V4.2-B1): **500-sample validated set; per-utterance metadata; checksummed**.

## 2. Artifacts

| Artifact | Location |
|:--|:--|
| Label builder | `data_pipeline/data03_b1_geometry_labels.py` |
| **Label set** (primary deliverable) | `data_pipeline/data03_b1_geo_labels/geo_proxy_labels_v1.npz` — sha256_16 `c7b670cb6025afec` |
| Dataset manifest | `data_pipeline/data03_b1_geo_labels/manifest_v1.json` |
| Gate suite | `verify_b1_geo_labels.py` |
| Gate evidence | `verify_b1_geo_labels_out.json` (20/20, deterministic) |
| Source stream | A2 proxy corpus (`dss_kan/targets_a2.py`, `make_proxy_corpus` seed 7, val split) |
| Independent solver (reused) | `verify_v40_c4_fdtd_webster.solve_vowel` |

## 3. Method

### 3.1 Candidates and labels
Candidates = the **held-out val split** of the A2 proxy corpus (seed 7, 400 train / 24 val): utterances `s0400..s0419` (20 utterances × 40 frames = **800 candidates**). This keeps the label set disjoint from A2 training and independent of A4's stride-8 subsample.

Per frame the label is:
- `area44_cm2_ref` — the physical 44-segment area profile from `ParametricTractModel` (the proxy geometry ground truth);
- `area19_cm2_ref` — the 19-node coarse CSA (least-squares 19→44 B-spline projection, `coarse_projection`; note: spline control coefficients, which **can be negative** — the same quantity A2 clips at 1e-6 m² during training and Z_resonance consumes as `log10(area19)`);
- `feats96` (unit-L2 log-magnitude spectrum of `reference_tract_transfer`), `u`, `p` (respiration).

### 3.2 Independent FDTD validation
Each label geometry is rendered with the **independent V4.0-C4 FDTD-Webster solver** (`solve_vowel`) and validated by four conditions:
1. **A16-B physiological screen** — 44-seg areas finite, strictly positive, within [5e-6, 2e-3] m²;
2. **finite envelope** (FDTD stability);
3. **non-degenerate acoustics** — a detectable first formant in [120, 1600] Hz;
4. **solver consistency** — FDTD envelope vs the C4 analytic transfer-chain envelope, band-LSD ≤ 5 dB (the A4-0.1b bound), on the C5 band [200, 3300] Hz.

`valid = (1) ∧ (2) ∧ (3) ∧ (4)`. A shared 1e-5 m² numerical render floor is applied identically to both envelopes (B-spline/parametric undershoot), exactly as in A4.

### 3.3 Inversion-quality metadata
The A2 operator (`EnsembledKANResp`, cached ensemble, seed-7 z-stats) inverts each candidate spectrum → 19-node CSA → `GeometryAdapter`-upsampled 44-seg profile. The artifact records the inverted geometry, its A16-B flag, the chain-domain inversion LSD, and the geometry MAE vs reference — so the set doubles as an inversion eval asset.

### 3.4 Checksum + metadata
The `.npz` is written deterministically and hashed (`sha256_16`); the manifest records counts, units, validity rule, FDTD/inversion summaries, and a per-utterance breakdown.

## 4. Results

**Builder:** 755 / 800 candidates validated (**94.4%**), 999 s CPU single-threaded (≈ 1.25 s FDTD render/frame).
**Gate suite:** `python -X utf8 verify_b1_geo_labels.py` → **20/20 ALL PASS** in 9.9 s.

| Gate | Result |
|:--|:--|
| B1-0.1..0.3 artifact+manifest exist · schema complete · checksum matches | ✅ |
| B1-0.4 ≥ 500 FDTD-validated annotations | ✅ **755** |
| B1-0.5 manifest counts agree | ✅ |
| B1-1.1..1.4 validated rows: rule · finite+in-window · LSD ≤ 5 dB · F1 window | ✅ (LSD median 3.18, max 4.98 dB; F1 228–560 Hz) |
| B1-2.1..2.6 metadata complete · 21-ch Z_resonance contract · evidence class | ✅ |
| B1-3.1 independent FDTD re-render of a deterministic 8-frame sample | ✅ 0 mismatches |
| B1-4.1 label geometry bit-matches the A2 corpus | ✅ 20/20 utterances |

**Key numbers.** Candidates 800 · validated 755 (94.4%) · utterances 20. FDTD-vs-chain LSD (valid): median 3.18 dB, max 4.98 dB. A16-B: reference 100%, inverted 100%. FDTD first formant range 215–560 Hz. Inversion metadata: geometry MAE 1.227 cm² (mean) / 1.033 cm² (median) — consistent with the A2 MAE-CSA 1.235 cm²; chain inversion LSD 2.013 dB.

## 5. Findings

1. The parametric proxy family is **FDTD-renderable by construction** once the area window is enforced (A16-B 100%), validating the label geometry as a well-posed acoustic object.
2. About **5.6% of candidates fail** the combined rule; the failures concentrate in a few utterances (s0409 27/40, s0417 21/40) and are driven by the FDTD-vs-chain consistency bound / F1 window — i.e. solver discretization at extreme constrictions, matching the A4 near-closure tail, not label corruption.
3. The A2 inversion stream applied to held-out frames recovers the proxy geometry at **1.23 cm² MAE**, reproducing the A2 operating point on an independent (val) slice.
4. The set is **reproducible to the byte** at the validation-count level and the geometry level; the FDTD sample re-render is bit-stable.

## 6. Reproduce

```
# build (≈ 17 min CPU; reuses A4 corpus + ensemble caches)
python -X utf8 data_pipeline/data03_b1_geometry_labels.py

# gate
python -X utf8 verify_b1_geo_labels.py
```

## 7. Evidence class & residual debt

- **Evidence:** PROXY FDTD-validated parametric geometry family; ladder **L1**, **G1 only — G2 (physiologically anchored, real-anatomy) is NOT claimable** on this proxy corpus.
- **Real-data contracts** (0.23 cm² CSA-MAE / 1.5 dB post-render LSD) remain deferred to real-anatomy staging.
- **Residual debt:** no real-audio 96-D log-magnitude front-end exists, so labels are proxy-only; v42 freeze manifest (B2 closeout); a future solver-robustness pass (grid refinement/implicit scheme) would recover the near-closure tail.

## 8. Conclusion

V4.2-B1 **passes 20/20**: **755 FDTD-validated geometry annotations** (≥ 500 required) across 20 held-out utterances, each with complete per-utterance metadata, a checksummed artifact, and an independent FDTD reproducibility gate. The set is ready for Z_resonance supervision/eval in V4.2-C1/C2, consumed strictly as a **flagged PROXY**.
