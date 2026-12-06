# Track-A — 120 Hz F1 Collapse Localization (G1-C@120)

**Date:** 2026-10-03 · **Track:** A Realization Quality (priority diagnostic)  
**Evidence:** `DSS_project/rq_track_a_f1_120_out.json` · `rq_diag_120_out.json` · `rq_g1c_v2_out.json`  
**Runtime constraint:** any realization fix MUST run through the PCA-R C++ Runtime object model (`dss_runtime` Component→Instance→State→Trajectory→Renderer→AudioBuffer). Diagnostic-only scripts may measure physics directly; they must not invent object graphs C++ cannot express.

---

## 1. Frozen context (unchanged)

| Item | Value |
|:--|:--|
| Component identity | geo-lib a44 + formants_meas **FROZEN** |
| G1-C v2 F0=385 identity | **6/6 PASS** |
| G1-C v2 F0=120 identity | **3/6 FAIL** |
| Prior diag (`rq_diag_120`) | soft-F1 spread **1.6 Hz** → `RENDERER_REALIZATION_FAILURE_CANDIDATE` |
| Pulse artifact | excluded (continuous 44.1 kHz) |
| F0 coverage | 80–700 Hz; **120 stays in scope** |

---

## 2. Multi-layer instruments (this pass)

`rq_track_a_f1_120.py` measures the **same frozen geometries** under four instrument families and two F0-independent layers:

| Layer | What it measures | F0-dependent? |
|:--|:--|:--|
| **FD transfer** | frequency-domain \|H\| formants of a44 | no |
| **Waveguide IR** | impulse-response envelope formants | no |
| **soft_centroid** | legacy P1.3 (250–800 Hz energy center) | yes |
| **env_formants** | production ZW-V1 peak picker | yes |
| **lpc_formants** | LPC roots (can_coda family) | yes |
| **harm_env** | harmonic-amplitude envelope (low-F0 safe) | yes |

---

## 3. Measurements

### 3.1 F0-independent geometry / implementation

| Vowel | GT F1/F2 | FD transfer F1/F2 | WG IR F1/F2 |
|:--|:--|:--|:--|
| /a/ | 645 / 1494 | **672 / 1532** | 673 / 1534 |
| /i/ | 490 / 1593 | **562 / 1558** | 562 / 1560 |
| /u/ | 462 / 1305 | **554 / 1422** | 554 / 1423 |

- FD F1 spread **118 Hz** · IR F1 spread **119 Hz** — geometry/implementation **do** separate /a/.
- **Residual:** /i/–/u/ FD F1 gap **8 Hz** vs GT **28 Hz** — the close pair is already compressed at the transfer-function layer.

### 3.2 Rendered audio @120 (identity-critical)

| Instrument | /a/ | /i/ | /u/ | spread | P1.3 |
|:--|--:|--:|--:|--:|:--|
| soft_centroid | 361.6 | 360.0 | 360.0 | **1.6 Hz** | FAIL |
| env_formants | — | — | — | 0 | FAIL |
| lpc_formants | — | — | — | 0 | FAIL |
| **harm_env** | **716** | **596** | **596** | **120 Hz** | **PASS** |

- Soft-F1 collapse at 120 is an **instrument harmonic-lock** (all three vowels sit on n·F0 ≈ 360 Hz).
- Harmonic-envelope F1 **is differentiated** and passes the frozen P1.3 bars (R1 F1(a) max + R2 ±200 Hz basin).
- Residual: **/i/–/u/ harm-F1 gap = 0 Hz** (GT 28 Hz) — close-pair merge is **real**.

### 3.3 Control @385

| Instrument | spread | P1.3 |
|:--|--:|:--|
| soft_centroid | 316 Hz | PASS |
| lpc_formants | 309 Hz | FAIL (sparse harmonics) |
| harm_env | 0 Hz | FAIL (only 9 harmonics; envelope under-sampled) |

Instrument family is **F0-regime dependent**. Soft_centroid is valid at 385; harm_env is valid at 120. Neither is universal.

---

## 4. Classification (REVISION after knob sweep — 2026-10-03)

```text
GEOMETRY_TRANSFER_MIDVOWEL_COMPRESSION + DOUBLE_INSTRUMENT_LOCK
```

Supersedes both `RENDERER_REALIZATION_FAILURE_CANDIDATE` (rq_diag_120) and
`INSTRUMENT_COLLAPSE_PLUS_RESIDUAL_IU_MERGE` (first Track-A pass).

| Claim | Status |
|:--|:--|
| Soft-F1@120 spread 1.6 Hz | **Instrument** — soft_centroid locks to 3·F0 ≈ 360 Hz |
| Harm-env i/u merge 0 Hz | **Also instrument** — mid vowels lock to 5·F0 ≈ 600 Hz; /a/ to 6·F0 ≈ 720 |
| FD transfer formants | **Reliable** (F0-independent); IR agrees within ~1 Hz |
| Mid-vowel F1 (i/u/e/o) | GT spread **118 Hz** → FD **84 Hz**, mean bias **+70 Hz** |
| Realization knobs | `loss_alpha` / `r_lip` / `a_glottis` / LF **do not move formants** (16-cell sweep) |

**True residual:** geo-lib a44 → transfer compresses mid-vowel F1 into 554–638 Hz
(GT 462–580). At F0=120 that range is **inside one harmonic spacing (120 Hz)**, so
any harmonic-grid instrument merges i/u/e/o. /a/ stays separable (FD 672, harm 714).
This matches G1-C@120: /a/ and /u/ identity OK; /i/ /e/ /o/ miss.

Identity authority remains **geo-lib formants_meas**. Renderer FAIL ⇏ Component FAIL.

---

## 5. Runtime object model (standing constraint)

User directive (2026-10-03): **current Python implementation must strictly follow the C++ Runtime object model.**

| Allowed | Forbidden |
|:--|:--|
| Component → Instance → State → Trajectory → `Renderer` → `AudioBuffer` | Phoneme → WAV |
| Continuous `AudioBuffer` only | Phoneme → standalone renderer |
| Implementation params on Renderer (loss / r_lip / a_glottis / LF controls) | Word/Sentence → wav concat |
| Identity on Component / geo-lib | Renderer redefining phoneme class |

**Delivered:** `DSS_project/kl_renderer.py` — `KLRenderer(dss_runtime.Renderer)`  
Smoke: `python -X utf8 kl_renderer.py` → **PASS** (PCA-3 trajectory → continuous AudioBuffer).

---

## 6. Track-A next actions

| # | Action | Acceptance |
|:--|:--|:--|
| A1 | P1.3 / G1-B identity instrument = **FD/transfer formants** (not soft/harm peaks on harmonic grid) | mid-vowel pairs distinguishable on transfer |
| A2 | **Decision point (principal):** mid-vowel a44 inversion bias (+70 Hz F1, compressed spread) is **outside renderer knobs** — re-invert geometry for i/u/e/o (**decision record required**; formants_meas unchanged) **or** accept 120 as multi-cue / partial | written ruling |
| A3 | G1-C stimuli re-rendered via `KLRenderer` ✅ (`rq_track_a_g1c_rerender.py`) | continuous 44.1 kHz, no concat |
| A4 | Human G1-C re-listen @120 (multi-cue: F1 for /a/, F2/tilt for mid) | identity ≥ 0.8 or formal partial |
| A5 | Do **not** retune soft_centroid / harm_env to force a machine pass | — |
| A6 | Expand Track-A regime grid 160→700 after A2 ruling | per-regime matrix |

**Invariant:** Renderer FAIL ⇏ Component FAIL. 120 Hz stays in production scope.

---

## 7. Artifacts

| Path | Role |
|:--|:--|
| `DSS_project/rq_track_a_f1_120.py` | multi-layer F1@120 diagnostic |
| `DSS_project/rq_track_a_f1_120_out.json` | evidence (first pass) |
| `DSS_project/rq_track_a_contrast.py` | KLRenderer knob sweep (negative) |
| `DSS_project/rq_track_a_contrast_out.json` | sweep evidence |
| `DSS_project/rq_track_a_instrument.py` | instrument revision + geometry residual |
| `DSS_project/rq_track_a_instrument_out.json` | **current authority for F1@120 reading** |
| `DSS_project/rq_track_a_g1c_rerender.py` | G1-C stimuli via KLRenderer |
| `DSS_project/kl_renderer.py` | PCA-R Renderer (KL continuous) |
| `DSS_project/rq_diag_120_out.json` | prior soft-centroid diagnostic (superseded) |
| `DSS_project/rq_g1c_v2_out.json` | G1-C v2 perceptual (unchanged scores) |
