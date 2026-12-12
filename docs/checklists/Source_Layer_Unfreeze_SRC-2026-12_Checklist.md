# Checklist — SRC-2026-12 Source-Layer Unfreeze (FE-SRC-01)

- **Governing DR:** `docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md` (rev2, APPROVED 2026-12-06)
- **Binding precedent:** `docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md` — principal ruling items 1 (instrument layering), 2 (arm B terminated), 4 (no simultaneous LF + cycle-variation + noise; Neural Renderer frozen)
- **Identity:** `SRC-2026-12` — a NEW experiment identity. It is **not** a revival of arm B.
- **Rule of the road:** a box is ticked only when the evidence JSON exists and is committed. Prose is not evidence.

---

## Instrument registry (fill BEFORE measuring anything; freeze per phase)

| Quantity | Registered instrument | Recorded in | Must NOT be compared against |
|:--|:--|:--|:--|
| tract drift | certified `_WaveguideFormantSolver` picks + geometry hash + buffer compare | phase evidence | audio-side LPC |
| audio identity | FE-AE-01 `lpc_formants` `d_id` | phase evidence | other experiments' absolute values |
| HNR / CPP | Praat Harmonicity (cc), 0.01 s, min pitch 75 Hz, silence 0.1, ppw 4.5; window [0.08, 0.40] s | phase evidence | the E2-1 numbers (−8.3…−11.1 dB) |
| H1−H2 | harmonic regression, k ≤ 10, on the interior window | phase evidence | the rd-scan rows (different window) |
| tilt | LTS slope 500–4000 Hz, dB/kHz (the C0 chain) | phase evidence | dB/oct numbers converted by hand |
| intelligibility | Qwen3-ASR Cantonese, the 7 Phase-B sequences (DR-2 §12 protocol) | phase evidence | a different ASR's 0/7 |
| envelope distance | descriptive ONLY (C1-A proved it source-insensitive) | phase evidence | **never as a gate** |
| playback level | loudness-normalised + peak guard; declare the actual ~SPL | phase evidence | ratings from a different level (G-SRC-14) |
| octave-band share | 2048 Hanning / 512 hop on one common frame set, dB re total | phase evidence | per-file frame sets (they are not comparable) |

---

## Phase 0 — Seam (no behaviour change)

- [x] **S0.1** `tract/source_model.py`: `SourceSpec`, `SourceModel`, registry (`register/activate/deactivate/get/render`), canonical `LFRDSource`, precedent `SingerConfigSource` (known, never active).
- [x] **S0.2** Canonical adapter is sample-identical to `lf_flow_f0t_rd` across 8 parameter cases — **G-SRC-0a PASS** (torch.float32 `[1, n]` preserved; no dtype coercion).
- [x] **S0.3** Default routing resolves to `if_rd`; `active_sources() == ("if_rd",)` — **G-SRC-0b PASS**.
- [x] **S0.4** Fail-closed: unregistered arm, unknown activation, known-but-inactive name, reserved control key, bad `n_out` all raise — **G-SRC-0c PASS**.
- [x] **S0.5** Source waveform pin: `const340_rd1.1` → `d8b0cd758baaf05a`; `glide300_380_rd1.1_asp0.02` → `d7f9d82581c7129b` — **G-SRC-0d PASS**.
- [x] **S0.6** Seam does not import `kl_renderer` — **G-SRC-0e PASS**.
- [x] **S0.7** Golden baseline not re-blessed (`29ca1635…`) — **G-SRC-0f PASS**; `verify_render_golden.py` PASS on its own.
- [x] **S0.8** Determinism (same spec twice, bit-identical) — **G-SRC-0g PASS**.
- [x] **S0.9** `verify_smoke.py` 8/8 PASS after the seam landed.
- Evidence: `DSS_project/verify_source_model_out.json` (7/7).

**Exit:** production renderer untouched, default path bit-exact, seam available for arms. ✅

---

## Phase 1 — SRC-B: temporal structure only

**Preconditions (hard):**
- [x] **S1.0** `pressed_axis_p1` collected and read (2026-12-06): reliability **PASS** (duplicate mean |Δ| 0.07); **no arm promoted**; canonical unchanged; pressed axis **OPEN**; machine gates invert 4/6 against the listener (DR §12). SRC-B unblocked.
- [x] **S1.1** Held-out list frozen (pitch / vowel / tone / coda / register) and written into the phase evidence **before** any arm render. — `DSS_project/src_b_harness.py` → `src_b_heldout_out.json`, 40 items in 5 groups (register×vowel 15, six tones 12, codas 4, register extremes 2, 7 registered Phase-B sequences), `battery_sha256 998da942394520e6…`, `status: FROZEN`. No arm render existed at freeze time (`differentiable/source_arms_temporal.py` written after). The file also freezes the decision rule (owner verdict, `level: matched | not matched`, no re-tune on heard items) and the no-fit statement (DR §3.2/§3.3).
- [ ] **S1.1b** **(OPTIONAL — does not block SRC-B since 2026-12-06.)** Sensitivity ritual: calibrate the LUFS target and declare the playback level; include ≥1 known-different anchor (e.g. ±6 dB local level or ±10 dB 4–8 kHz) plus the real reference. Rationale: `pressed_axis_p1` rated a **20 dB** 1–16 kHz difference as identical (DR §12.4). Under the **PERCEPTUAL AUTHORITY** ruling this is recommended, not required — the owner's verdict stands without it; the only hard requirement is that the verdict record states `level: matched | not matched`.

**Build (single mechanism — closure/energy envelope only; pulse family and noise law untouched):**
- [x] **S1.2** `differentiable/source_arms_temporal.py` implements `src_b_temporal`, registered via `register_source` (not active by default). — gated by `verify_src_b_arm.py` G-SRC-B-1: name known, `activate_source`/`deactivate_source` round-trip clean, `active_sources() == ("if_rd",)` before and after, default render unchanged.
- [x] **S1.3** Its only difference from `if_rd`: per-cycle closure instant (te position / closing steepness) and per-cycle energy envelope. **No** rd refit, **no** jitter/shimmer, **no** new noise term. — `verify_src_b_arm.py` G-SRC-B-2 (jitter/shimmer/`asp_oq_mod`/`asp_gate_*`/`te_step_legacy`/unknown controls/out-of-bounds depths all fail closed) and G-SRC-B-3 (closure=steep=peak=0 is **bit-identical** to `lf_flow_f0t_rd` on 6 cases incl. rd trajectory, aspiration and 44.1 kHz — proves pulse family + noise law untouched). G-SRC-B-4: each knob moves the waveform, closing-edge F0 delta ≤ 0.5 ¢.
- [x] **S1.4** `activate_source("src_b_temporal")` only inside the measurement harness; `kl_renderer.py` remains unmodified. — `verify_src_b_arm.py` G-SRC-B-6 records `kl_renderer` **not imported** by the arm/gate and its sha256; `verify_source_model.py` G-SRC-0e and `verify_render_golden.py` (`29ca1635…` vs golden) still PASS. Evidence: `verify_src_b_arm_out.json` 7/7.

**Measure (STOP group first, then SIGNAL):**
- [x] **S1.5** G-SRC-1a/1b: solver picks identical, geometry hash unchanged, solver `d_id = 0` (5/5 vowels). — `src_b_measure.py` S1.5 block: both arms consume the SAME trajectory object (source seam downstream of geometry → picks/hashes asserted identical); solver d_id 0.0 on a/i/u/e/o, max drift 0 Hz. PASS (STOP).
- [x] **S1.6** G-SRC-1c: audio LPC `d_id` recorded; > 0.10 → flag "pending attribution" + must become a listening item (never auto-fail, never auto-dismiss). — 6/40 flagged (RV-220-o 1.6684, T3-i 1.6345, PB-4 1.2670, RE-520 0.5862, T2-i 0.1653, T5-a 0.1129); recorded as FLAG, `pass: null`; reasoning note cites A2 D2 (source-shape-sensitive LPC picker at 385 Hz) so none is auto-dismissed. Evidence `src_b_measure_out.json` G-SRC-1c detail + per-item `d_id_audio`/`strength`.
- [x] **S1.7** G-SRC-2/3/5: H1−H2 (10.75 ± 1.5), tilt Δ ≤ 0.35 dB/kHz, formant drift ≤ 10 Hz. **G-SRC-4 (HNR/CPP Δ) is ADVISORY only** — recorded as skipped with reason, never a pass. — H1-H2 level subset: SRC-A median 9.30 dB, SRC-B 9.92 dB, Δ +0.61 dB (both in band; baseline in band → PASS). Tilt p95 |Δ| 0.2155 dB/kHz ≤ 0.35 → PASS. Solver max |ΔF| 0 Hz ≤ 10 Hz → PASS. G-SRC-4 ADVISORY: not run, not a pass.
- [x] **S1.8** G-SRC-6: determinism (same seed bit-identical; `Var(f0\|seed)<5¢`, `Var(timing\|seed)<1 ms`). — arm has no RNG/seed; 5/5 repeat renders bit-identical, variance exactly 0. PASS.
- [x] **S1.9** G-SRC-7: RTF degradation ≤ 10 %. — chain ratio 1.0023 (source ratio 0.55, wall-clock noisy; chain ratio is the stable one). PASS.

**Judge:**
- [x] **S1.10** G-SRC-10: the 7 Phase-B sequences through Qwen3-ASR; baseline is SRC-A's **0/7**. Any repeatable non-zero is the first real step; a repeat of 0/7 falsifies `LF_TEMPORAL_STRUCTURE_DEFICIT`. — **FAIL (first-class negative result).** SRC-A 0/7 confirmed; SRC-B 0/7 repeated (all transcripts collapse to single char '我。'/'嗯。'/'哦。', char_acc 0.000; repA=repB=True on all 7). `LF_TEMPORAL_STRUCTURE_DEFICIT` is **falsified**. Evidence: `DSS_project/src_b_asr_entry_out.json` G-SRC-10 detail + per-sequence rows. Per DR s4: close the hypothesis, do not re-open as a knob. **Domain caveat added 2026-12-10 (`MEAS-2026-12`):** the Phase-B battery is final-vowel nuclei only (450 ms each, 60 ms transitions, constant F0 = 385 Hz, **no onset/coda phonemes**), so the intended lyric is unidentifiable by construction for *any* renderer; re-scoring the S1.13 audio with the now-validated instrument reproduces 7/7 collapse at CER 1.0 on both arms (`DSS_project/measure_gword_sequence_diag_out.json`). The **A/B negative result stands** (both arms share the domain); what does **not** stand is any reading of `0/7` as "the renderer cannot produce intelligible sequences" — that has never been measured.

- [x] **S1.11** G-SRC-8: Entry Spec Gate 0 → 1 → 2 in order (any failure blocks the next). — Gate 0 self-check **PASS** (1.0/1.0 ≥ 0.80; all 14 renders finite, no clipping, duration match). Gate 1 recognition **FAIL** (best char_acc 0.0 < 0.85 on SRC-B) → blocks Gate 2. Gate 2 quick listen **COMPLETED via S1.13** (owner REJECT, 2026-12-09; PERCEPTUAL AUTHORITY; no machine proxy). Evidence: `DSS_project/src_b_asr_entry_out.json` G-SRC-8 checks.
- [ ] **S1.12** G-SRC-9 is **ADVISORY** since 2026-12-06: run the N≥5 ATTESTED panel only if the owner asks; it does not block the SRC-B verdict (PERCEPTUAL AUTHORITY).
- [x] **S1.13** Decision note: pass → propose wiring (Phase 3, separate approval); fail → **first-class negative result**, close the hypothesis, do not re-open as a knob. The verdict is the **owner's** (PERCEPTUAL AUTHORITY); the record must state `level: matched | not matched` and list any SIGNAL gate that inverted. — **Owner verdict (2026-12-09): REJECT, level: not matched** (S1.1b uncalibrated caveat). 11/11 pairs identical (intelligibility/naturalness/pleasantness all same, preference=same on all 11; mean delta B−A 0/0/0). No SIGNAL inversion (G-SRC-2 PASS; G-SRC-10/11 aligned with REJECT). Evidence: `DSS_project/listening_sessions/src_b_s1_13/src_b_listening_out.json` + `response.json` (manifest/key/sheet in same dir). **Phase 1 closed as negative result; no wiring; no knob revival.** SRC-C now unblocked by logged verdict (S2.0), separate decision.
- [ ] **S1.14** `breathiness` and `pressed_phonation` are **ADVISORY** here (DR §12.2, §12.4); neither may gate or justify SRC-B.

**Exit:** every box above has a committed evidence JSON; verdict in the DECISION_LOG.

---

## Phase 2 — SRC-C: noise phase placement only

- [ ] **S2.0** Starts **only after** Phase 1's verdict is logged. — **NOT STARTED, and blocked behind the measurement track.** On 2026-12-10 the owner chose **instrument-first**（「先做仪器+诊断，口径诊断后再定」）: `docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md` (`MEAS-2026-12`) authorizes only G_syllable / G_word calibration on real Cantonese singing; SRC-C and the goal framing (i)/(ii) are deferred until the diagnostic numbers exist. Mandatory Research Audit: `docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md` (SRC-C mechanism is 2000-era prior art; expected effect below one A/B session's resolution). **Measurement track status 2026-12-10:** Step 1 + Step 2 executed — `G_word` instrument **VALID** (real Cantonese singing CER **0.053** vs shuffled control **0.774**, determinism 42/42; gates frozen in `DSS_project/verify_gword_gsyllable_out.json`); V4 alignment degraded to event level (no independent Cantonese boundary reference). Two numbers now bracket the gap, both from the same frozen instrument: real Cantonese singing **CER 0.053** (full song) / **0.000** on the same 6 fragments, and the DSS render **CER 1.000 with 0.000 text-information gain** on the renderable full-syllable subset (`DSS_project/measure_dss_gword_yueding_out.json`, `measure_dss_gword_cls_out.json`). Scope limit: the renderer covers only ~52.5 % (`yueding`) / ~40.4 % (CLS) of syllable tokens — z/c/s/f/l, `ng` onsets, final stops p/t/k and yu/oe are outside its inventory, so this is the best case the current inventory allows. The **goal framing is resolved** by the same-day owner ruling — **overall pleasantness is the goal, an extreme physical basis is the path, the architecture stays, out-of-architecture components are not pre-excluded (case-by-case)** — while **S2.0 itself and SRC-C remain not started**. **Vowel-layer diagnosis (2026-12-10, `DSS_project/measure_vowel_identity_out.json`):** the `CER 1.000` is explained one layer below the renderer. The area functions the runtime actually feeds the waveguide reproduce the frozen **zh** geo-lib anchors to 8 Hz max error, and their F2 span across the five anchored vowels is **283 Hz against 1798 Hz** for the D-YUE-01 PolyU medians (i is −1077 Hz, o +397, u +438, e −391); `oe`/`yu` have anchors but no runtime inventory. The renderer itself follows its own geometry **13/13** (dominant band within 300 Hz of geometry F1), so the collapse to one filler happens at the **vowel-identity targets**, not in the render. That is the registered `pcf1_yue.json` limitation, now with a measured cost. Open question recorded (not answered): a textbook /i/ tube in the same solver still lands ~700 Hz low on F2, so a structural cause must be excluded before a target re-derivation is credited. **F2-reachability answer (2026-12-11, `DSS_project/analyze_vowel_f2_reachability_out.json` + `analyze_vowel_length_scaling_out.json`): the Cantonese F1/F2 space is INSIDE the certified lattice.** Two measurement defects had to be fixed first — the comparison targets were `vowel_anchor` medians whose `n` is 2 (one male + one female recording; /i/ F2 male 2219 / female 3121 / "median" 2670, a value no single tract has), and the earlier free-44 ES never left its start on /a/ and /e/. With per-sex anchors, matching tract lengths (male 0.175 m, female 0.145 m) and a 10-parameter smooth family: control arm 5/5 within 18 Hz on the frozen zh targets (201-pt search grid agrees with 2001 pts to ≤0.4 Hz); female 5/5 within 50 Hz; male 4/5 within 19 Hz, and the last one (/a/, F1 −65) hits **889.1/1328.1/2598.2 against 890/1328/2599** after re-optimising at 0.150 m — so 5/5 in both sexes at a physiological length (`reachable_f1f2_all = true`). With F1 pinned within 50 Hz, F2 reaches **1990–3581 Hz** against a largest target of 2670 Hz, so F2 has no capacity ceiling here; length alone does not close it (F2 tracks 1/L exactly, ratio 1.400, but the required lengths are 0.126 m for male /i/ and 0.26–0.30 m for /u/, /o/). The 283 Hz span is therefore a property of the certified **zh** area functions, not of the 44-segment lattice, and the audit's step-2 branch ("lattice cannot express Cantonese") is not taken. Limits: the winning profiles are physiologically extreme (non-uniqueness — audit R-B), so this is reachability, not a retarget; F3 is the residual in every arm except male /a/ at 0.150 m, and is NOT established as a limit; anchors stay coarse (`n=2`, audit R-D). Runtime tract length would be an **engine** change and needs its own decision. **Audit step-3 retarget executed (2026-12-11, `DSS_project/analyze_vowel_retarget.py` → `analyze_vowel_retarget_out.json`): all five male anchors are hit at the RUNTIME 0.175 m to max 1.6 Hz (F3 included), so the previous F3 residuals and the male-/a/ length requirement were limits of the 10-parameter family, not of the lattice or the length.** The cost is anatomical: retargeted max/min area ratio 17–25 against 3.3–6.9 certified (male /a/ 0.47 cm² at the glottal end; /i/ 0.38 cm² at 12.9 cm with an 8.6 cm² pharynx), so the fits are acoustically valid but articulatorily borderline. And the fit is **not unique**: 3 formant equations vs 44 areas leave rank 3 / a **41-dimensional null space**, and three structurally different starts all return 243/2219/3119 for /i/ with pairwise `du_l2` up to **2.35** (≈10× RMS area). Hence F1–F3 do not identify the tract and a formant match cannot certify a geometry (audit R-B is now measured, not just cited); the step-3 deliverable is a **family**, and picking a member needs an external articulatory prior plus the owner's ear. Nothing is adopted: no pcf1/engine/render/golden change, no bless, no listening claim; the female arm is not run (needs its own 0.145 m pass). Length policy is now decoupled from formant reachability — if changed at all it is an engine decision argued on articulation/perception. **Audition package built (2026-12-12, `DSS_project/audition_vowel_retarget.py` → `audition_vowel_retarget_out.json`, audio `audition/retarget_2026-12-12/`):** the owner chose to **listen** rather than add an articulatory prior or park the branch. A/B of the certified areas vs the five retargeted areas through the same production runtime (same `build_sentence`, F0, envelope; only the process-local `_a44_cache` override differs, so pcf1/engine/`kl_renderer.py`/golden are untouched), two registers (150/300 Hz), 3 tokens each, shared gain, plus `*_ABAB.wav`. Instrument check only: the arms differ by 5.9–17.9 dB mean over 400–4200 Hz, and the rendered band **change** tracks the FDTD transfer band change at r = 0.748–0.977 on 10/10 stimuli, i.e. the audio carries the new tract. Not blinded, verdict pending the owner's ear (ACCEPT/REJECT/UNDECIDED with level matched/not matched); nothing adopted, female arm still needs its own 0.145 m run. **Owner verdict 2026-12-12 (recorded in `audition_vowel_retarget_out.json` → `owner_verdict`): ACCEPT / `level: matched` — retarget sounds more like a Cantonese vowel than current, and F0 300 Hz is clearer than 150 Hz; no inverted SIGNAL gate.** Scope: the **target direction** at the steady-state vowel layer (the PolyU male anchors are a perceptually valid goal despite `n=2`), **not** the area functions — those remain one member of a 41-dim family with max/min 17–25 and nothing is adopted. Because the canonical singing register is ~340 Hz, the register the owner found clearer is the one that ships; future vowel auditions default to 300 Hz. The ear cannot separate the 41 null-space members (15 % along the null space moves F1–F3 by ≤0.03 %), so the open question is unchanged and now precise: **can a physiologically plausible tract reach these anchors, and at what residual?** A small residual gives an ear-endorsed plausible candidate for a geometric proposal; a large one falls on the audit's own falsification condition (§6, non-plane-wave content) and becomes an architecture-level decision, not tuning. **Prior-constrained retarget executed (2026-12-12, `DSS_project/analyze_vowel_prior_retarget.py` → `analyze_vowel_prior_retarget_out.json`):** the plausibility question is answered at **L3** — anatomical envelope (pharynx index 5–22 ∈ [0.6, 5.5] cm², whole tract ≤8 cm²) + bounded glottal aperture ([0.5×, 2×] certified) + oral constriction site in the vowel's place band (e,i→alveolar 31–36; o,u→velar 16–22 or labial 39–43; /a/ exempt as a low vowel) — and **all five male anchors are within 1 %** (max **16.4 Hz**, /a/ F3; /e/ and /u/ 0.1, /i/ 3.6, /o/ 4.4). So a physiological tract reaches the ear-endorsed targets; the price is bounded. Honest limits: the low/back vowels still use the bounded glottal aperture (freezing it, L4, costs /a/ **+100.8 Hz** and /o/ **+85.9 Hz**) and /a/, /o/ sit at the 8 cm² oral ceiling; the L3 ratio 13–19 is now narrow-constriction-vs-wide-pharynx (real for /i/ /u/), not a collapsed pharynx. **Owner re-audition 2026-12-12 (`audition_vowel_prior.py` → `audition_vowel_prior_out.json`, 30 wav + `listen.html`, F0 300 Hz): ACCEPT / `level: matched` — "L3 and retarget sound almost the same; both more Cantonese than current"**, no inverted SIGNAL gate; prior-vs-retarget differs by 0.66–2.85 dB (diagnostic), prior-vs-current by 6.1–18.3 dB. Scope: plausibility costs nothing audible, so **L3 is a candidate for a geometric proposal, not an adopted geometry**; writing it into pcf1 and changing the shipped sound is a separate decision needing its own DR + golden re-bless + the relevant gates. No pcf1/engine/render/golden change; female arm still needs its own 0.145 m run.
- [ ] **S2.1** Same measure/judge set as S1.5–S1.13.

---

## Phase 3 — Wiring (separate approval)

- [ ] **S3.0** Only a passing arm may be wired. One registered switch in `kl_renderer.py` (default off), `te_step_legacy` precedent.
- [ ] **S3.1** After wiring: `verify_contract.py`, `verify_render_golden.py` (default path unchanged), plus the phase gates.
- [ ] **S3.2** C++ port is **out of scope** until a candidate is promoted canonical.

---

## Phase 4 — Store refit (before any conditionality)

- [ ] **P4.0** `yueding_012_render/sample_learner_store.json` thetas are dated to the pre-te-step mapping (`source_interface.py:105`). Any rd/aspiration conditioning requires a separately registered refit first.

---

## Explicit non-goals (do not drift into these)

- No LF parameter refit inside this DR (that is the terminated arm-B identity).
- No stacking of mechanisms in one arm (ruling item 4).
- No envelope-distance gate (C1-A: source-insensitive).
- No L4/A12/D-A1 changes; no tract/geometry changes; no C++/ABI changes.
- No "one more knob" — R7/R8 and Phase A already falsified that route.
- EP-15's Perception NO-GO (0.5 vs 0.8) is **ADVISORY** since 2026-12-06; the owner's listening verdict is the quality claim (PERCEPTUAL AUTHORITY).

---

## Status board

| Phase | State | Blocker |
|:--|:--|:--|
| 0 Seam | **DONE 2026-12-06** (7/7) | — |
| 1 SRC-B | **S1.5-S1.11 done — NEGATIVE RESULT** — all STOP/SIGNAL PASS; S1.10 G-SRC-10 FAIL (0/7 repeated, `LF_TEMPORAL_STRUCTURE_DEFICIT` falsified); S1.11 Gate 0 PASS, Gate 1 FAIL (0.0 < 0.85), Gate 2 pending owner | Owner A/B listen verdict (S1.13); do not re-open the hypothesis |
| 2 SRC-C | **eligible, not started** | owner goal-framing decision per the 2026-12-09 Research Audit (`docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md`) + S2.0 |
| 3 Wiring | not started | a passing arm + principal approval |
| 4 Store refit | not started | any conditionality decision |