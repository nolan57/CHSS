# Third-Party Review Disposition — F0 Coverage Claim Strength

**Date:** 2026-10-03 · **Reviewer status:** ADOPTED WITH EXECUTION  
**Reviewed text:** critique of `DSS_F0_Coverage_Dual_Domain_Identity_2026-10-03.md` / `F0_COVERAGE_80_700 = true`  
**Evidence pack:** `DSS_project/verify_f0_evidence_pack_out.json`  
**P1 probe:** `DSS_project/rq_track_a_p1_global_probe_out.json`

---

## 1. Verdict on the review

| Review claim | Disposition | Basis |
|:--|:--|:--|
| P0 dual-domain is the fundamental fix | **AGREE** | AcousticState has no F0; identity on H(f) |
| “50/50” ≠ proof of full coverage | **AGREE** | Grid pass only; claim was overstated |
| Need AcousticState F0-invariance max-Δ table | **AGREE → EXECUTED** | dF1/dF2/dF3/BW/Q/env LSD = **0** |
| Need F0-dependency / hash gate | **AGREE → EXECUTED** | `sha_unique` + Δ=0 |
| Need per-F0 identity matrix, not a count | **AGREE → EXECUTED** | stress anchors table |
| Need 80/120/300/500/700 stress, especially 700 | **AGREE → EXECUTED** | full stress report |
| Need commanded vs tracked + octave errors | **AGREE → EXECUTED** | 25/25 ≤50 ¢; **0 octave errors** |
| Need realization stability (NaN/clip/RMS/RTF) | **PARTIAL → EXECUTED** | NaN/clip/RMS/centroid done; **RTF not measured** |
| Need old vs new A/B (causal, not test-rule change) | **AGREE → EXECUTED** | old **1/5** vs new **5/5** |
| Local polish ≠ irreducible residual | **AGREE** | prior wording too strong |
| Do not start full 19→44 re-invert yet | **AGREE** | only 3-D global probe run |
| P1 needs Q1/Q2/Q3 + Pareto / collateral | **AGREE → EXECUTED** | see §4 |
| Downgrade `F0_COVERAGE_80_700=true` | **AGREE** | layered status below |

**Overall:** the review is **correct on claim strength** and on the missing causal evidence. It is **not** correct if read as “P0 is unproven” — items 1 and 5 now close that hole.

---

## 2. Claim downgrade (replaces `F0_COVERAGE_80_700 = true`)

```text
F0_COVERAGE_80_700_ARCHITECTURE   = PASS     (AcousticState F0-invariance; dual-domain)
F0_COVERAGE_80_700_ENGINEERING    = PASS*    (static grid + stress; *RTF & F0(t) glide open)
F0_COVERAGE_80_700_PERCEPTUAL     = OPEN     (human G1-C)
F0_COVERAGE_80_700_GEOMETRY       = OPEN     (mid-vowel spread; see P1)
```

Narrative form (preferred for logs):

> **P0 architecture gate: PASS** · **P0 implementation sweep: PASS** ·  
> **80–700 Hz production coverage: PROVISIONAL PASS** ·  
> **Perceptual acceptance: OPEN** ·  
> **Geometry fidelity: OPEN, non-blocking to F0-domain architecture**

---

## 3. Evidence pack (review items 1–5)

### 3.1 AcousticState F0 invariance

| vowel | max ΔF1 | max ΔF2 | max ΔF3 | max ΔBW | max env LSD | sha16 stable |
|:--|--:|--:|--:|--:|--:|:--|
| a | 0 | 0 | 0 | 0 | 0 | yes |
| i | 0 | 0 | 0 | 0 | 0 | yes |
| u | 0 | 0 | 0 | 0 | 0 | yes |
| e | 0 | 0 | 0 | 0 | 0 | yes |
| o | 0 | 0 | 0 | 0 | 0 | yes |

`ΔAcousticState/ΔF0 ≈ 0` holds exactly under the current API (geometry-only rebuild).

### 3.2 Stress anchors + old vs new (causal)

| F0 | old (waveform soft-F1 → P1.3) | new (H(f) → AcousticState) |
|---:|:--|:--|
| 80 | **PASS** | PASS |
| 120 | **FAIL** (a/i/u ≈ 360 Hz lock) | PASS |
| 300 | **FAIL** (≈600 Hz lock) | PASS |
| 500 | **FAIL** (all 500 Hz) | PASS |
| 700 | **FAIL** (all 600 Hz) | PASS |

Old **1/5** · New **5/5** → P0 is a **causal architectural fix**, not a relaxed test.

### 3.3 F0 tracking (static)

25/25 cells within **50 cents**; **octave errors = 0** (including 80 and 700).  
**Gap (registered):** continuous `F0(t)` glide is not in `KLRenderer` yet (median f0). Transition octave-jump test stays open.

### 3.4 Realization stability

25/25 finite · 0 clipped · RMS/centroid logged per cell.  
**Gap:** RTF not measured in this pack.

---

## 4. P1 decision dataset (review Q1–Q3)

3-D global log-area probe (not full 19→44 re-invert):

| | GT | current FD | best-case FD |
|:--|--:|--:|--:|
| Mid-vowel F1 spread | 118 Hz | 88 Hz | **120 Hz** |

| Metric | baseline | best | Δ |
|:--|--:|--:|--:|
| mean \|e2\| | 67.1 Hz | **1.4 Hz** | **−65.8 (improved)** |
| vowels with e1 recovery >5 Hz | — | **5/5** | — |

Collateral: areas stay physiological (≈1.3–5.7 cm²); smoothness increases on /u/ /o/ (more wiggle); /u/ area rel-L2 ≈ 0.78 (large reshape).

**Decision rule** (`gain≥20 ∧ d_e2≤15 ∧ n_recovered≥3`): **MET** → **open a Decision Record for mid-vowel a44 retarget** (formants_meas unchanged).  
Local “0 Hz recovery” is **withdrawn** as evidence of irreducibility — it only falsified the *local* route.

---

## 5. Residual open items (after this pack)

1. RTF / high-F0 render-chain history (breath-noise, LF phase reset) — engineering regression  
2. Continuous F0(t) glide + transition octave test  
3. Human G1-C (perceptual)  
4. DR: apply / validate refined a44 under independent FD + geometry constraints  

---

## 6. Artifacts

| Path | Role |
|:--|:--|
| `verify_f0_evidence_pack.py` / `_out.json` | review items 1–5 |
| `rq_track_a_p1_global_probe.py` / `_out.json` | P1 Q1–Q3 decision dataset |
| `verify_f0_coverage_out.json` | original Gate A/B (status downgraded in log) |
| This file | review disposition |
