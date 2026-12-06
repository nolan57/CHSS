# DSS EP-14 — Formal Perception Gate DR (TEMPLATE)

**Date:** 2026-10-04 · **Status:** **TEMPLATE — NOT YET ADOPTED** · **Phase:** EP-14 (after EP-12-P evidence + EP-13 C++ ABI)  
**Depends on:** EP-11 identity conservation PASS · EP-12 runtime contract PASS · EP-12-P evidence track · EP-13 C++ ABI alignment  
**Does not replace:** EP-12 (contract) · EP-13 (ABI)  
**Bars policy:** start soft; solidify only after evidence; C3_new 0.8 and other frozen bars stay unmoved unless a separate recalibration DR.

---

## 0. Role

Real-audio perceptual testing is a **parallel track**. It must not skip EP-12/EP-13 and must not be reported as “perception passed” before formal adoption.

```text
EP-12 Runtime contract     FROZEN (read-only identity)
EP-13 C++ ABI alignment    REQUIRED (identity conservation in C++)
EP-12-P Perceptual evidence  PARALLEL (soft gates; evidence collection)
        ↓
EP-14 Formal perception gate  THIS DR (solidify bars when evidence exists)
```

---

## 1. Layered objectives

| Layer | Verify | Method |
|:--|:--|:--|
| **L1 Identity conservation** | same identity across F0 / coarticulation contexts | ABX · speaker SIM · which-real (informative) |
| **L2 Renderer fidelity** | H_KL, formant trajectories, F0, envelope, HF stability | MCD · F0-RMSE · SSIM/spectral |
| **L3 Coarticulation naturalness** | CV / VC / CVC / CCV smoothness | listening + formant continuity |
| **L4 Perception gate grounding** | G1-P stays informative only | small-sample MOS / CCR / which-real |

---

## 2. Real-vs-synth comparison types

### Type 1 — Identity 对照

- **ABX:** A = real reference, B = synthesis, X randomized; judge whether X is closer to A or B (same identity).
- **SIM:** speaker encoder / voiceprint cosine(real, syn).
- **which-real:** keep as **reference signal only**, never a standalone production gate.

### Type 2 — Acoustic fidelity 对照

- **MCD:** mel-spectral deviation vs real.
- **F0-RMSE:** F0 trajectory stability.
- **SSIM / spectral similarity:** formant structure preservation.
- **WER / CER:** word/sentence intelligibility (when words/sentences exist) — **does not replace identity**.

### Type 3 — Coarticulation stress

Minimum sets:

```text
CV   ba be bi bo bu
VC   ab eb ib ob ub
CVC  bab beb bib bob bub
CCV  bda bde bdi bdo bdu
```

Check: endpoint identity == `formants_meas`; no formant cliffs, energy breaks, or F0 drift.

---

## 3. Suggested soft acceptance thresholds (initial)

| Metric | Soft gate (start) | Notes |
|:--|:--|:--|
| ABX same-identity | ≥ **70%** | initial baseline; raise after panel |
| SIM | ≥ **0.75** | higher better; encoder-dependent |
| MCD | **track relative change first** | no hard absolute line yet |
| F0-RMSE | no significant drift across realizations of same identity | track |
| Formant continuity | no abrupt jumps in CVC/CCV | machine + listen |
| WER/CER | usable for intelligibility | not identity |

**Rule:** soft gates are **evidence collection**, not production acceptance, until EP-14 is ADOPTED.

---

## 4. Rollout (do not skip)

1. **Keep EP-12 frozen** — identity read-only; realization execute-only; do not relax because of listening tests.
2. **EP-12-P parallel** — ABX / SIM / MCD / F0-RMSE evidence (`ep12p_perceptual_evidence_out.json`).
3. **EP-13 C++ ABI** — identity conservation verified in Python must hold in C++ runtime.
4. **EP-14 formal gate** — fold ABX, SIM, MCD, F0-RMSE, coarticulation continuity into automated reports; then solidify bars.

---

## 5. Formal gate slots (fill when evidence exists)

**EP-12-P evidence status (2026-10-04):**

| Slot | Instrument | Result | Soft bar | State |
|:--|:--|:--|:--|:--|
| EP14-G01 | ABX identity | **PENDING_HUMAN** (20-trial sheet ready) | ≥ 0.70 | sheet `rq_gt_pair/ep12p_abx/g1c_ep12p_abx.html` |
| EP14-G02 | SIM | **SIM_proxy mean 0.825** (log-mel cosine; not encoder SIM) | ≥ 0.75 | `ep12p_abx_sim_out.json` |
| EP14-G03 | MCD | relative track only (provisional estimator) | track | `ep12p_perceptual_evidence_out.json` |
| EP14-G04 | F0-RMSE | tracked per package | stability | same |
| EP14-G05 | Coarticulation | EP-09 machine PASS | no cliffs | `ep09_coarticulation_out.json` |
| EP14-G06 | G1-P non-blocking | by policy | — | EP-10 |
| EP14-G07 | EP-12 contract | PASS | — | `ep12_runtime_contract_out.json` |
| EP14-G08 | C++ identity conservation | **OPEN (EP-13)** | — | pending ABI |

```text
EP14-G01  ABX identity rate          result: PENDING_HUMAN   bar: 0.70   OPEN
EP14-G02  SIM                        result: 0.825 proxy     bar: 0.75   PROXY_OK
EP14-G03  MCD (relative)             result: tracked         bar: rel    OPEN
EP14-G04  F0-RMSE stability          result: tracked         bar: stab   OPEN
EP14-G05  Coarticulation continuity  result: EP-09 PASS      bar: cont   PASS
EP14-G06  G1-P non-blocking check    result: policy held                  PASS
EP14-G07  EP-12 contract intact      result: 0 hits                       PASS
EP14-G08  C++ identity conservation  result: ____                         OPEN
```

**Human-likeness (G1-P) must not by itself block executable phoneme production.**

---

## 6. Forbidden in EP-14

1. Claiming “perception passed” from soft-gate tracking alone.  
2. Relaxing EP-12 / EP-13 because a listen test was favorable.  
3. Moving C3_new 0.8 or other frozen bars without a recalibration DR.  
4. Using WER/CER as a substitute for phoneme identity.  
5. Using which-real as the sole arbiter.  
6. Skipping C++ ABI alignment.

---

## 7. Exit to production

Production Registry entry still requires the Phase-15 stack (Identity → Geometry → H_ref → Renderer preservation → Composition → Contextual perception), with EP-14 providing the **formal perception layer** once bars are solidified.

---

## 8. Adoption checklist (for the real DR)

- [ ] EP-12-P evidence pack complete (ABX + SIM results filled)  
- [ ] EP-13 C++ identity conservation PASS  
- [ ] Soft→hard bar recalibration recorded in `VERIFICATION_CRITERIA_INDEX`  
- [ ] Panel / n-limits documented (credibility audit style)  
- [ ] Principal sign-off  

**Until then this file remains a TEMPLATE.**
