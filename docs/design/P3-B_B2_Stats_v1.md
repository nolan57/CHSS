# P3-B B2 Statistical Bars — v1 (PREREGISTERED)

**Date:** 2026-10-02 · **Status:** FROZEN — **bars remain locked after B2 v1 FAIL**  
**Applies to:** P3-B B2 personalization-effect acceptance  
**Does not modify:** B1 IG-3, P1.3, A5, Continuous Speech LOCK

> **2026-10-02 outcome:** B2 v1 **FAIL** on all 6 speakers (see `pcf21_p3b_b2_v1_out.json`).  
> Classified as **effect stability / F0-robustness failure** — not identity failure,  
> not loudness confound, not “personalization is fake.”  
> **Do not loosen** worst-F0 8 Hz or vowel-std 30 Hz.

---

## Why freeze now

First measurement (s11 / s14) showed the bottleneck is **cross-speaker
strength and stability**, not identity safety and not loudness confound.
Bars must be fixed **before** adding speakers to avoid
“see results → move thresholds → repeat.”

---

## Reported statistics (every speaker, every run)

| Stat | Definition |
|:--|:--|
| `mean_abs_F1_offset` | mean over cells of \|F1_spk − F1_can\| |
| `mean_env_delta` | mean tilt-removed, RMS-normed envelope L1 |
| `loudness_only_cells` | count of cells with ΔRMS≈0 and env_delta≈0 |
| `worst_F0_mean_abs_offset` | min over F0 of (mean over vowels of \|F1 offset\|) |
| `per_vowel_mean_offset` | mean F1 offset per vowel across F0 |
| `per_vowel_std_offset` | SD of F1 offset per vowel across F0 |
| `f0_stratified` | offset + env_delta per F0 |

---

## B2 acceptance (speaker-level)

A speaker **B2-PASS** iff **all** of:

### B2-1 Effect
- `mean_abs_F1_offset` **≥ 15 Hz**
- `mean_env_delta` **≥ 0.10**

### B2-2 Non-loudness
- `loudness_only_cells` **= 0**
- effect present after RMS-norm **and** linear-tilt removal (already in env_delta)

### B2-3 Repeatability / stability
- `worst_F0_mean_abs_offset` **≥ 8 Hz**  
  (effect does not vanish at any tested register)
- at least **2 of 3** vowels have `per_vowel_std_offset` **≤ 30 Hz**
- report all `f0_stratified` values (heterogeneity is evidence, not hidden)

**Gates are AND.** Partial credit is not B2-PASS.

---

## B3 (not mixed with B2)

- **s11** = development / train-side reference  
- **s14** = holdout (already measured under provisional bars)  
- **s15+** = additional **speaker-disjoint** holdouts  

B3 question (later): does B2 persist on a **preregistered disjoint set**,  
not only one strong speaker?

**Production GO still requires B1 + B2 + B3 + A5.**

---

## Explicit non-claims

- env_delta alone cannot declare B2-PASS  
- s14 under provisional bars is **not** retroactively scored under v1  
  without rerun (measurement script will rescore all speakers uniformly)
