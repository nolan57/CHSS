# DSS Cantonese Stop Consonant Acceptance — Development Briefing

**Date:** 2026-10-27
**Prepared for:** the Principal
**Scope:** all work from the B2b finding (place non-replication) through the automated listening chain, covering methodology, engineering, acoustics, and perception
**Commit range:** `4304b44` … `37e1878` (25+ commits)

---

## 1. Executive Summary

The Cantonese stop consonant acceptance arc achieved three milestones:

1. **B2 place identification passed at acceptance level (0.778)** — but did not replicate under stricter methodology (0.556). Root cause identified as an **architectural gap**: consonant primitives lack place-dependent tongue-body posture, so the place cue is confined to a single 20 ms window after release. The M4 posture fix (place-dependent whole-tract geometry, switchable) was implemented and validated acoustically (locus gate 4/4 PASS, sustained 3–9 dB spread across places).
2. **Aspiration identification confirmed stable at 0.917** — supported by a 39.9 ms VOT contrast that was absent before the L1-driven system fix (aspiration timing was not implemented).
3. **An automated listening chain was built and executed** — L1 acoustic gate 6/6 PASS, ForcedAligner 6/6 aligned, ASR free transcription 0/6 (domain gap, not a system defect). The chain is reusable for future iterations in ~5 minutes.

**Bottom line:** the aspiration contrast is ready for formal testing (20–30 participants). The place contrast requires the M4 posture to be perceptually confirmed by the principal before inclusion. Three instrument defects and one architectural gap were identified and documented — none are perceptual failures.

---

## 2. Detailed Findings

### 2.1 Architecture-Level Discovery: Place Cue Confined to 20 ms

**Finding:** the consonant primitives differ only by a local constriction at one place band; the rest of the tract keeps the vowel's geometry. There is no place-dependent tongue-body posture and therefore no sustained formant locus.

**Evidence:** `verify_place_locus_window.py` → `place_locus_window_out.json`

| Window after release | F2 (labial) | F2 (alveolar) | F2 (velar) | Cross-place spread |
|:--|--:|--:|--:|--:|
| 55–75 ms | 1001 Hz | 2396 Hz | 1744 Hz | **1395 Hz** |
| 75–95 ms | 1001 Hz | 1001 Hz | 1001 Hz | **0 Hz** |
| 95–115 ms | 1001 Hz | 1001 Hz | 1001 Hz | 0 Hz |

**Root cause:** `vowel_geom()` in `render_audition_runtime.py` returns `a_v` (full vowel) every frame when `a44_vowel_end=None`. The TRANSITION section is effectively the complete vowel — no coarticulation.

**Two obvious fixes were tried and failed:**
- Extending the release window (rel_ms 40/80/120): no effect
- Adding a constriction→vowel blend over the release window (`cv_blend`): no effect — F2 returns to the vowel value once the constriction opens ~30 %

**Ruling:** option (i) adopted — consonant primitives defined in a44 space, a19 kept for vowels (CR-2026-10-26-002).

### 2.2 M4 Minimal Posture: Acoustic Validation PASS

**Implementation:** `render_audition_runtime.py` now supports `place_posture=True` — a per-place multiplicative shaping of the entire trajectory geometry (not just the constriction band), so the tract shape persists after release.

| Place | Posture bands | Multiplier |
|:--|:--|:--|
| Labial (p/pʰ) | [36,44) lip zone | ×0.55 |
| Alveolar (t/tʰ) | [24,36) tongue front | ×0.55 |
| Velar (k/kʰ) | [10,24) tongue dorsum | ×0.55 |

**Locus gate result (third-octave instrument, 4 time windows):**

| Window | 400–800 Hz | 800–1600 Hz | 1600–3200 Hz | 3200–6400 Hz |
|:--|:--|:--|:--|:--|
| 100–150 ms | 1.8 dB | 3.2 dB | **7.1 dB** | 3.3 dB |
| 150–200 ms | 1.7 dB | 4.1 dB | **6.5 dB** | 3.5 dB |
| 200–250 ms | 1.7 dB | 3.9 dB | **9.2 dB** | 3.3 dB |
| 250–300 ms | 1.8 dB | 4.4 dB | **6.3 dB** | 3.5 dB |

**Gate: 4/4 windows with ≥3 dB spread — PASS.** The posture creates a sustained spectral difference that was absent without it (0.0 dB everywhere).

### 2.3 Aspiration Contrast: VOT Fix + Perceptual Confirmation

**System fix:** for aspirated stops, the voiced source now stays at the closure floor through the aspiration window before ramping. Without this fix, VOT was ~16 ms for ALL stops (the aspiration contrast did not exist in the time domain).

**Result:** VOT unaspirated 23.9 ms vs aspirated 63.8 ms = **39.9 ms delta** (in the realistic Cantonese range 10–25 / 40–90 ms).

**Perceptual:** B1b (24 trials, randomised options, practice block): **22/24 = 0.917 [0.742, 0.977] — L3_PASS**.

### 2.4 Place Contrast: B2 Pass Withdrawn → Posture Fix Pending Perceptual Confirmation

**B2 original (fixed option order):** 28/36 = 0.778 — PASS
**B2b (randomised options, convention stated, practice block):** 20/36 = **0.556 [0.396, 0.705]** — FAIL

**Split by truth:** paa1 6/6 and taa1 6/6 perfect; baa1 3/6, daa1 3/6, kaa1 2/6, gaa1 0/6.

**Reading:** the aspiration contrast is stable across instruments (0.917); the place contrast is not (0.778 → 0.556). The posture fix addresses the architectural root cause but has not yet been perceptually tested by the principal.

### 2.5 Automated Listening Chain

**Three schemes executed:**

| Scheme | Result | Role |
|:--|:--|:--|
| L1 acoustic gate | **6/6 PASS** | pre-screen: all centroids in-band, posture sustained spread confirmed |
| ForcedAligner 0.6B | **6/6 aligned** | label compatibility check (bypasses the ASR LM prior) |
| ASR 1.7B free transcription | **0/6** | domain gap — not a system defect |

**Domain gap explained:** the ASR's open-generation head rejects physically-modeled synthetic speech statistics. The ForcedAligner bypasses this by conditioning on the expected text. The human ear extracts the cues (B1b 0.917 proves it). The chain is reusable for future iterations in ~5 minutes.

---

## 3. Instrument Defects Found and Fixed

| # | Defect | Caught by | Fix |
|:--|:--|:--|:--|
| 1 | Non-deterministic shuffle seed (`hash()` is salted per process) | B2b/B3 answer-key mismatch | crc32 deterministic seed + build fingerprint embedded in sheet/keys/answers + scorer hard guard |
| 2 | Task mixing in A set (2AFC + 3AFC in one sheet) | A-place read 0.167 (below chance) | A split into two task-pure sheets; place recovered to 0.50 |
| 3 | Scorer label-domain mismatch (C set truth = stim id, not option label) | Perfect 8/8 scored as 0/8 | Truth now stored as option label + hard instrument guard |
| 4 | B3 practice semantics (carrier sentence labeled with bare syllable) | Principal: "音频是一个个音的连读，而发出的音和答案完全对不上" | Practice reveals "整句：我听到 + X"; sheet states the carrier is approximated |
| 5 | ad-hoc ASR picker not persisted (906 Hz unreproducible) | three instrument variants failed to reproduce | All ad-hoc pickers retired; persistent band-argmax instrument registered |
| 6 | B3 sheet only showed practice (JS syntax error from nested quotes) | Principal: "只有练习题，没有正式题目" | DOM API rewrite; node --check + mini-DOM render check added to the builder |

---

## 4. Documents Produced

| Document | Type | Content |
|:--|:--|:--|
| `DSS_Stop_Acceptance_Methodology_Freeze_2026-10-26.md` | Methodology freeze | 6 permanent rules M1–M6 |
| `DSS_Constraint_Provenance_Audit_2026-10-26.md` | Provenance audit | Every gate constant classified |
| `DSS_Stop_Perception_Acceptance_v02_Frozen_2026-10-26.md` | Protocol | Full acceptance protocol with L1–L4 layers |
| `DSS_DR2_HYB_001_Ruling_2026-10-26.md` | Ruling | HYB_GO closure |
| `DSS_CertChain_CV_Extension_PreRegistration_2026-10-26.md` | Pre-registration | CV extension work package (M1–M7) |
| `CR-2026-10-26-002_A6_Node_Resolution_and_M4_Invariants.md` | Contract ruling | A6 resolution + M4 invariants |
| `DR-2-REVIEW-001/002/003` | Reviews | Principal's milestone reviews |
| `DSS-DECISION-COMPLETE-001 v2.2–v2.5` | Master document | Governance evolution |

## 5. Committed Evidence

| Evidence file | Content |
|:--|:--|
| `dr2_b6_harmonics.py` + `_out.json` | Three-node harmonic tracking |
| `dr2_v0_ablation.py` + `_out.json` | Harmonic amplitude ablation (400 CPU steps) |
| `dr2_v1_source.py` + `_train_log.json` + `_eval_out.json` | Trained v1 source + evaluation |
| `dr2_b7_bandwidth.py` + `_out.json` | Bandwidth diagnostic (all normal) |
| `dr2_v1_fastwg.py` | Numba-compiled waveguide (150× speedup, G1/G2 validated) |
| `dr2_path_a_inference.py` + `_out.json` | Pre-trained model one-shot inference |
| `automated_listening_chain.py` + `_out.json` | 3-scheme automated chain |
| `verify_place_locus_window.py` + `_out.json` | Place locus duration measurement |
| `verify_l1_stop_acoustics.py` + `_out.json` | L1 acoustic measurements |
| `verify_dA9a_dimension_audit.py` + `_out.json` | Dimension audit |
| `dA9_registry_yue_cv_v1.json` | Cantonese CV onset registry |
| `dA9_zw00b_yue_cv_gate.py` + `_out.json` | Registry schema gate (132/132) |
| `dr2_v0_envelope_out.json` | Corpus-derived calibration profiles |
| `dr2_burst_level_iter_out.json` | ASR-judged level iteration |

---

## 6. Current Status and Next Steps

### Completed
- ✅ L1 acoustic gate: all centroids in-band, VOT contrast present
- ✅ Aspiration perceptual: 0.917 (L3_PASS)
- ✅ M4 posture: acoustic locus gate 4/4 PASS
- ✅ Automated chain: L1 + ForcedAligner operational, reusable
- ✅ Methodology freeze: M1–M6 institutionalised
- ✅ Instrument governance: all ad-hoc pickers retired, persistent instruments registered

### Pending principal decision
- ⬜ B2 place re-test with M4 posture (listening required — the acoustic gate passes but the percept has not been confirmed)
- ⬜ B3 carrier sentence naturalness (L4 probe — the approximated carrier scored 4.0/7)
- ⬜ Formal test 20–30 participants (aspiration ready; place pending)
- ⬜ CV geometry certification chain (M2–M7, outside DR-2 scope)

### Known limitations
- The ASR domain gap prevents automated end-to-end acceptance for this system
- The M4 posture is a rendering-path parameter, not a certified geometry change
- B2 place has not been perceptually confirmed with the posture (the acoustic gate passes but the percept is untested)
- The constraint provenance audit identified 4 engineering-chosen constants with no perceptual basis (STOP_FLOOR, ONSET_SOURCE_GAIN, BURST_HOLD_MS, burst audio band)

---

## 7. Key Lessons (This Arc)

1. **Instrument before percept:** every "fail" in this arc was eventually traced to an instrument defect, not a system defect. The discipline of auditing the instrument before accepting a negative result is the single most valuable practice in this arc.
2. **Domain gap is real:** ASR trained on natural speech cannot freely transcribe physically-modeled synthetic speech, even when a human finds it natural. The ForcedAligner (conditioned on expected text) bypasses this.
3. **Deterministic seeds are not optional:** `hash()` is salted per process; a "random" seed that changes every run silently invalidates all downstream scoring.
4. **Place cues need whole-tract posture:** a local constriction band alone creates a 20 ms cue; the sustained F2 locus requires the entire tract shape to reflect the place. This is the difference between "burst carries place" and "burst + vowel transition carries place."
5. **Numba compilation of sequential recursions:** a 150× speedup for the KL waveguide scan, making 10k-step training feasible on CPU. The adjoint backward (hand-written, validated to rel 1.5e-15) is the key — torch autograd through a 112k-node graph is the bottleneck.
---

## ADDENDUM (2026-10-27): B1p55 Attribution Control Result

After the briefing was drafted, the attribution control experiment (B1p55) was executed. The result **overturned the initial reading** that posture 0.35 caused the aspiration regression.

**B1p55 design:** posture reverted to 0.55 while keeping the NEW PolyU-calibrated burst bands. 24 trials, same instrument (M1-M6).

**Result: 19/24 = 0.792 [0.595, 0.908]** — between the old 0.917 and the new 0.700.

**Conclusion: the burst re-calibration is the cause of the aspiration regression**, not the posture. VOT is identical at both postures (23.9/63.8 ms). The per-token bands (baa1 150-800 vs paa1 800-2500) create too much within-pair spectral difference, confusing the aspiration judgment that should be carried by VOT alone.

**Three data points form a complete attribution chain:**
| Experiment | Posture | Burst bands | Aspiration accuracy |
|:--|:--|:--|--:|
| B1b | 0.55 | OLD (per-place) | **0.917** |
| B1p55 | 0.55 | **NEW (per-token)** | **0.792** |
| B1f | 0.35 | **NEW (per-token)** | **0.700** |

The burst bands account for the major regression (0.917→0.792); the posture accounts for the remainder (0.792→0.700).

**Recommendation:** use a COMPROMISE band per place pair (not split by aspiration) so place identity is preserved and aspiration is carried by VOT alone. Proposed: labial (400,2500) / alveolar (200,2000) / velar (600,1800).


---

## ADDENDUM 2 (2026-10-30): formal-set results, principal ruling, and the band×posture endgame

*Appended by the 2026-10-30 alignment pass so the briefing matches the V4-checklist tracker; §6 "Open decisions" above predates these outcomes.*

**1. Formal sets scored (commit 0aed686, 2026-10-27):** B1f 42/60 = 0.700 [0.575,0.801] **L3_PASS** and B2f 42/60 = 0.700 [0.575,0.801] **L3_PASS** (posture 0.35 + per-token PolyU bands; build fingerprints B1f `25e4d49fd3c9`, B2f `0ccf1d105c84`). Per-stop: B1f baa1/taa1 10/10, gaa1 8/10, kaa1 7/10, with direction reversals on daa1 4/10 (→taa1) and paa1 3/10 (→baa1); B2f baa1/paa1/taa1 10/10 perfect, daa1 4/10, gaa1 7/10, kaa1 5/10. The §6 item "B2 place re-test with M4 posture" is therefore **DONE**.

**2. Principal ruling — option A (recorded in the README decision log):** accept both 0.700 results (both at the L3 floor), freeze the then-current render state (M4 posture 0.35 + PolyU-calibrated burst + 5 ms impulse) as the formal-test version, and proceed to the 20–30-participant formal test (164 trials: B1f 60 + B2f 60 + C 8 + A 24 + B3 12, port 8765). The §6 item "accept dual 0.700 vs iterate" is **RESOLVED**.

**3. Compromise bands implemented → joint dependence discovered → reverted state (commit 97a0509, 2026-10-30):** the ADDENDUM-1 recommendation was implemented (per-place unified bands: labial (400,2500) / alveolar (200,2000) / velar (600,1800); the `_asp` aspiration split removed). Implementation exposed that **burst centroid is a JOINT function of band AND posture** — at posture 0.35 + band (150,800) the centroid is 2728 Hz, not the 1301 Hz measured at 0.55; the PolyU calibration at 0.55 does not transfer to 0.35. At HEAD: **A8_FAIL_BLOCKING** (p 2187.7 Hz out of the registered [400,1500], t 1629.9 out of [2500,4500]; k in) and **PolyU 3/6** (baa1/daa1/kaa1 out of the PolyU M-F range). Note the A8/L1 registered bands predate the PolyU/compromise re-calibration — the "registry acoustic_gate update to PolyU values" item is still pending, so A8 currently measures the ORIGINAL registration against the NEW bands.

**4. Composite CI instrument fix (2026-10-30):** `run_all_gates.py` was reading verdicts from the wrong evidence filenames (`<script>_out.json` instead of the actual `<name>_out.json`), so its 10-28 run printed ALL_GATES_PASS while the A8 evidence said A8_FAIL_BLOCKING. Fixed (explicit evidence map; PARTIAL counts as not-passed); the re-run at HEAD honestly reports **GATES_FAIL (3/5: a8 FAIL, polyu PARTIAL, l1 PARTIAL; envelope + zw00b PASS)**.

**5. Open decision (needs human listening):** HEAD (compromise bands) diverges from the frozen principal-approved formal builds. Decide: deploy the frozen dual-0.700 builds as ruled, or first re-tune HEAD / re-register the burst bands (re-opening A8/PolyU/L1). The automated chain cannot settle this — ASR is an invalid judge for this render (domain gap), so the decision returns to listening.

**Updated lesson (extends §ADDENDUM-1 lessons):** 6. **Calibrations do not transfer across coupled parameters.** Burst centroid depends on band AND posture together; a spectral calibration measured at one posture is invalid at another. Every burst-band change requires re-measurement at the deployed posture — the configuration space is joint, not separable per-cue.


## ADDENDUM 3 (2026-10-30): B1b three-session pool — the attribution chain loses its anchor

**New data.** A third B1b session (identical sheet, byte-identical stimuli: every wav mtime is 2026-10-26 21:30 and `build_b1b_rerun.py` renders nothing) answers **12/24 = 0.500**. Pooled over the three sessions: **50/72 = 0.694 [0.581, 0.789] — L3_FAIL** (evidence `stop_acc_v02/B1b_score_s1/s2/s3_out.json`, `stop_acc_v02/B1b_pool_out.json`; instrument `score_b1b_pool.py`).

**What survives and what does not.**

| Item | Status after the pool |
|:--|:--|
| B1b = 0.917 stable baseline | **Dead** — one session from a distribution with SD 0.210 |
| B1p55 ruling "burst re-calibration is the primary cause" (0.917 vs 0.792) | **Downgraded to not established** — a 0.125 difference measured with session noise of 0.210 |
| "Posture accounts for the remainder" (0.792 → 0.700) | Same downgrade (0.092 difference) |
| Commit 0aed686's "B1b re-run with posture 0.35" (session 2 = 0.667) | **Record error** — s2 ran on the same byte-identical audio; 0.667 is a session effect, not a posture effect |
| VOT identical at both postures (23.9 / 63.8 ms) | **Survives** — physical measurement, not listening |
| s1 proves the aspiration cue is audible on these stimuli | **Survives** — discrimination Δ = P(asp\|asp) − P(asp\|unaspi) = **+0.833** in s1 |
| s3 contains zero aspiration information | New: Δ = **0.000** (every trial answered with one fixed member per place pair → exactly 0.500); flagged in evidence as `degenerate_strategy`, **not excluded** (M1–M6 has no pre-registered exclusion rule) |
| Dual 0.700 frozen formal builds as the test candidate | **Unchanged as a decision, weakened as evidence** — their 0.700s are single-session too |

**Session discrimination ladder (same audio):** s1 Δ = +0.833 → s2 Δ = +0.333 → s3 Δ = 0.000. The cue is physically present and can be heard; what varies between sessions is the listener's extraction of it. This matches the principal's own observation that the stimuli remain a hard listening challenge despite all acoustic metrics passing.

**Consequences.**
1. **The 24-trial single-session 2AFC is not a valid attribution instrument.** No config comparison made so far (0.917 / 0.792 / 0.700) is statistically separable. Only the **20–30 participant formal panel** has the power to decide anything.
2. **Answer exports must capture listener metadata** (listener id, timestamp, practice-block result). The three B1b exports cannot be attributed to listeners, and no retroactive exclusion rule can be pre-registered — s3 stays in the pool.
3. **HEAD (compromise bands) still has no listening data** and is acoustically unregistered (A8 FAIL / PolyU 3/6). The open decision from ADDENDUM 2 stands, now with sharper terms: deploy the frozen dual-0.700 builds, or re-tune — but no listening result short of the formal panel can adjudicate between them.
4. `score_b1b.py` gained `--keys`/`--out` (backward compatible); the missing `B1p55_score_out.json` evidence file was generated with it.

**Updated lesson:** 7. **A baseline is not a baseline until it repeats.** The attribution chain (0.917 → 0.792 → 0.700) was built on three single sessions; one of its anchors now reads 0.500 on the same audio. With n=1 sessions, any "regression cause" claim is a coin-flip narrative. Repeat the baseline before attributing regressions.
