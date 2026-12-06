# DSS-ZW Review Submission — File Manifest & Executive Briefing

**Date:** 2026-10-02 · **Scope:** ZW compositional word-formation program (P0) — full evidence package for third-party review
**Repository:** `D:\Docs\SS\DSS_project\` (all paths relative unless noted) · **Docs:** `D:\Docs\SS\docs/reports/`

---

## Executive Briefing

**What this package shows.** D-A10 accepted the hybrid architecture (zero-word-level-sample composition + explicit articulatory control + per-voice completion; perceptual parity not claimed). The ZW program's first phase (P0) built the compositional engine and its verification gates, and executed a three-backend renderer arbitration. Results split cleanly into three verified layers and one identified blocker:

**Verified layers (machine + human):**
1. **Control plane**: Intervention Gate PASS 4/4 — bursts, place ordering (labial 3784 < velar 4106 < alveolar 4183 Hz), frication centroids, nasal murmur all causally reach the final audio.
2. **Vowel contrast, per-register, per-source**: /u/ machine-proven at BOTH registers (120 Hz and 385 Hz); **/a/-vs-/i/ human ABX 6/6 PERFECT** at 385 Hz with real-geometry targets.
3. **Registry**: v1 four-level schema frozen, ZW-00 gate 101/101 PASS; first-calibrated predictions (f/m measured through the chain).

**The identified blocker (registered, with root-cause data):**
- **CoreArtic conditional-mean targets**: R1 FDTD probe shows the a44 targets' acoustic consequences are nearly identical across /a i u/ (F1 spread 50 Hz, F2 225 Hz, directions absent) — the learned map under-expresses vowel contrast (third independent confirmation of this pathology: P-c, G3, now ZW).
- **Renderer averaging-collapse**: R2 v0/v1 (60 utts, per-frame L1, zero-init) smooths a44 variation into one average output (all three vowels identical through R2 despite /u/ differentiating at the physics layer). Registered R2-v2 levers: formant-band loss weighting, full 94-singer corpus, spectral+adversarial losses, L4-v5 checkpoint init.

**Decision states (D-A10, registered):** Architecture GO · ZW implementation HOLD (control-pass, acoustic-pending) · KL DE-EMPHASIZE · Neural renderer GO-TO-HEAD-TO-HEAD (must pass ZW-V1) · Phoneme expansion HOLD.

**What we ask of this review:** (1) validate the three-layer causal chain and the gate designs; (2) rule on R2-v2配方 (loss weighting vs corpus scale vs adversarial) and on whether CoreArtic retrain or library substitution is the correct target-source fix; (3) confirm ZW-V1 production-tier (human ABX) as the acceptance gate for any renderer.

---

## Submission File Manifest

### A. Data / evidence (JSON)

| # | File | Content |
|:--|:--|:--|
| D1 | `dA9_registry_v1.json` | Frozen registry v1 — four separated levels (semantic/gestures/events/acoustic_gate), context_policy, strength classes, source_constraints, backend_calibration. THE control contract. |
| D2 | `dA9_zw00_out.json` | ZW-00 schema gate — 101/101 PASS |
| D3 | `dA9_intervention_out.json` | Intervention Gate — 4/4 PASS (bursts/place ordering/centroids/murmur on final audio) |
| D4 | `dA9_z1_repro_out.json` | Z1 exact reproducible collapse package — stage1 control-space differentiated (a-i 1.216 / a-u 0.869 / i-u 0.634 cm²) → stage2 physics collapse → stage3 inherit |
| D5 | `dA9_z1_vowel_out.json` | Z1 vowel gate — differentiation FAIL + three-layer localization + production ABX 6/6 |
| D6 | `dA9_zw_v1_kl_out.json` | ZW-V1 R0 (KL) baseline — FAIL (registered: a 604/832, u 592/834) |
| D7 | `dA9_r1_fdtd_probe_out.json` | R1 FDTD pure-vowel probe — FAIL (F1 spread 50 Hz) → registry targets acoustically flat |
| D8 | `dA9_zw_v1_neural_out.json` | ZW-V1 R2-v0 — FAIL (a/u identical 312/514) |
| D9 | `dA9_vowel_geo_lib_out.json` | Real-geometry vowel library build — 23,883 windows, per-vowel counts + measured formants |
| D10 | `dA9_zwv1_geolib_out.json` | Geometry-source substitution (KL+L4) — PARTIAL: /u/ breaks out, /a-i/ merged (register×family interaction) |
| D11 | `dA9_zwv1_soprano_out.json` | 385 Hz arbitration — /u/ strong differentiation; /a-i/ instrument blind spot + production ABX 6/6 |
| D12 | `dA9_zw_v1_r2v1_out.json` | ZW-V1 R2-v1 — all vowels identical (averaging collapse, v0 scale) |
| D13 | `dA9_vowel_geo_lib.npz` | Real-geometry vowel library (a19/a44/formants per vowel; 254–1579 windows each) |
| D14 | `dA9_val_text.json` | Cantonese val-clip ASR lyrics (SoulX Qwen3 Cantonese) |
| D15 | `dA9_val_prep_out.json` | Val-clip prep evidence (jyutping mapping, timeline, dialect notes) |

### B. Code (pipeline order)

| # | File | Pipeline stage |
|:--|:--|:--|
| C1 | `dA9_primitives.py` | Registry loader + compositional engine (build_score / solve_targets / trajectory) |
| C2 | `dA9_schedule.py` | Full articulation schedule (4 consonant classes + rime glides; sweep-parameterized) |
| C3 | `dA9_registry_v1.json` | (also schema; see D1) |
| C4 | `dA9_render_hybrid.py` | Round-7 chain: CoreArtic + trajectory + LF + KL + shared NSF (load_models) |
| C5 | `dA9_intervention_gate.py` | Intervention Gate execution (synth_schedule/render/signatures) |
| C6 | `dA9_z1_repro.py` | Z1 exact reproducible package (standalone 3-stage collapse localization) |
| C7 | `dA9_z1_vowel_gate.py` | Z1 vowel gate (env_formants estimator: fundamental exclusion + band-relative floor) |
| C8 | `dA9_zw00_registry_gate.py` | ZW-00 schema validator |
| C9 | `dA9_zw_v1_gate.py` | ZW-V1 gate — pluggable backend interface (kl/webster/fdtd/neural) |
| C10 | `dA9_vowel_geo_lib.py` | Real-geometry vowel library builder (qg-weighted singer-general) |
| C11 | `dA9_zwv1_geolib.py` | Geometry-source substitution probe (KL+L4) |
| C12 | `dA9_zwv1_soprano.py` | 385 Hz soprano arbitration |
| C13 | `dA9_r2_train.py` | R2 v0 renderer (a44+f0 → mel, contract-2 clean) |
| C14 | `dA9_r2v1_train.py` | R2-v1 (multi-utt-per-speaker + Zbio-FiLM, speaker-disjoint) |
| C15 | `dA9_r2_zwv1.py` / `dA9_r2v1_zwv1.py` | ZW-V1 execution on R2 backends |
| C16 | `dA9_abx_ai.html` | /a/-vs-/i/ human ABX instrument (385 Hz, 6 shuffled trials) |

### C. Audio artifacts (local-only, per git size policy)

| File | Content |
|:--|:--|
| `dA9_interv_{k,t,p,s,f,m}a.wav` | Intervention Gate arms |
| `dA9_z1_{a,i,u,e,o}.wav` | Z1 vowel carriers (120 Hz) |
| `dA9_zwv1_{kl→r2v1}_{i,a,u}.wav` | ZW-V1 arms per backend |
| `dA9_sop_{i,a,u}.wav` | 385 Hz soprano arbitration arms |
| `dA9_geolib_r2v1_{i,a,u}.wav` | Geo-lib + R2-v1 arms |
| `data_pipeline/dA9_opensinger/*.wav` | Mandarin-native test (real + final + v6) |
| `data_pipeline/dA9_can_registry/1986-11_02{4,6,7}_g1.wav` | Cantonese G1 renders |

### D. Authorities (docs)

| File | Content |
|:--|:--|
| `docs/reports/DSS_DA9_HeadToHead_Verification_Report.md` | Full D-A9 verification report (rounds 0–8 + ablations + conformance) |
| `docs/reports/DSS_DA9_Executive_Briefing_and_Decision_Points.md` | Executive briefing + 5 decision points |
| `docs/reports/DSS_Architecture_Shift_Decision_Record.md` §3d–3n | Round-by-round decisions and negative results |
| `docs/design/DSS_ZW_Per_Phoneme_Component_Technical_Plan_and_Execution_Checklist.md` | The ZW plan being executed |
| `VERIFICATION_CRITERIA_INDEX.md` §11g | ZW gate registrations + leakage rules |

## 4 Questions for the Review

1. **R2-v2 Recipe **: formant-band loss weighting vs corpus scale (94-singer) vs spectral+adversarial — which lever first, or which combination?
2. **Target source**: CoreArtic acoustic-differentiation retrain, or direct real-geometry library substitution as the permanent target source (CoreArtic demoted to interpolation)?
3. **ZW-V1 production gate**: is human ABX the correct final arbiter for /a-i/, or should a wideband machine instrument (e.g., high-F0 excitation) be built first?
4. **Scope**: confirm HOLD on phoneme expansion until /a-i-u/ passes the full loop (Z1 machine + ZW-V1 human + Z1/ZW re-verification).
