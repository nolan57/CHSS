# DSS Route-B Decision Record — Phoneme→Tract-Geometry (B-b) as the Lyrics Main Path

**Status:** ADOPTED as ARCHITECTURAL DIRECTION — B-b-02 Q1–Q4 PASS 2026-09-20 + **B-b-03 phoneme-track causality chain PASS end-to-end (trained-free)** + **B-b-04 Stage-1 V1 core PASS 8/8 through the mandatory 19→44 chain (2026-09-20; D6 frozen, D7 locked)** — Stage-1 of the VALIDATED IMPLEMENTATION now evidenced; the Stage-2 learned corpus core remains
**Date:** 2026-09-20 (rev 2.11 — B-b-04 Stage-1 executed; rev 2.10: B-b-03 gate executed; rev 2.9: B-b-02 gate executed; rev 2.8: third-party review incorporated)
**Authority:** Project Causality architecture review (conversation with the principal)
**File id:** 2.11 (rev 2.7 2026-09-20: supersedes v3.0 nominal "lyrics → L1 → 6D" articulation split; re-scopes V4.2-C2. Rev 2.8: adopts `docs/reviews/Third Party Assessment of DSS_RouteB_PhonemeToTractGeometry.md`. Rev 2.9: B-b-02 executed — B-b PASS Q1–Q4 6/6, B-a falsified; report `DSS_V4.2-B-b-02_SP-Q_Report.md`. Rev 2.10: B-b-03 executed — score IR → phoneme timeline → DSS1/PHN1 → C++ FrameStreamVoice causality chain PASS 2/2 cases WITHOUT trained models; G3 stream-vs-offline bit-identical, G4 6D backward-compat, G6 zero-alloc; report `DSS_V4.2-B-b-03_PhonemeTrack_Report.md`. Rev 2.11: B-b-04 Stage-1 executed — V1 train-free phoneme→geometry core PASS **8/8** through 19→44→L3 + independent Webster FDTD; **D6 frozen + D7 locked in practice**; D5 premise corrected (OpenCPOP = 18 singers); report `DSS_V4.2-B-b-04_PhonemeGeometry_Report.md`)
**Attachments:** `docs/checklists/Project_Causality_V4_Execution_Checklist.md` §3.5 (B-b-01..06 + phases B0–B4), §5 (R-B1..R-B8, superseding V4-R11..R13), version history 2.11

**Third-party review verdict (2026-09-20):** architecture direction PASS · causal-chain fix PASS · C2 suspension correct · OpenCPOP as phonetic core reasonable · OpenSinger alignment deferral reasonable · B-a-first reasonable. **Adopted corrections:** (1) B-b is a validation-gated direction — upgrade to VALIDATED IMPLEMENTATION only after B-b-02 Q1–Q4; (2) B-b-02 split into Q1 capacity / Q2 direction / Q3 physics / Q4 stability ("reachable ≠ correct"); (3) B-a = cheap falsification / lower-bound experiment, NOT a model-quality vote; (4) per-note-vs-per-frame elevated from open item to THE core modeling decision (D7); (5) Phoneme→Geometry Contract added (D6); (6) B-b complements KAN, not replaces it; (7) "single-singer sufficient" scoped to phonetic COVERAGE only (D5 = unvalidated hypothesis, risk R-B3); (8) risks re-ranked R-B1..R-B8; (9) phases B0–B4 (no corpus-scale GPU before Q-gates PASS).

---

## 1. Problem / Context

The DSS pipeline renders score melodies (6D control → L1/L2/L3 → waveform) but its **lyrics output has no phonetic articulation**: current renders are a fixed-vowel melody plus untrained-residual texture. The root cause is architectural, not a training defect:

- The **6D stream carries no phoneme** — L1 emits 6D controls only (v3.0 §4.2/§5.1; `DSS_Score_Interpreter_Input_Spec.md`), and the flow residual is conditioned on `(y_dsp, Zbio, 6D, style)` with `cond_dim = Z_DIM + CONTROL_DIM`.
- **No layer or training tensor carries phonetic identity**: the `flow_dataset_v41` tuple is `y_dsp / y_real / ctl / zbio / band / residual` — no `phn` column; `m6_flowmatch.py` has no phoneme embedding; `DSS1`/M3.3 stream is `[T,6,fps]` only.
- Therefore a no-phoneme full-corpus M6 (the V4.2-C2 Stage-1 plan) **cannot** render the specific phonemes of a score, no matter how long it trains.
- V4.1-08 (Zbio ablation does not degrade output) is consistent with weak conditioning all along.
- The user previously characterized the render as "noise"; spectral measurement (`audio_demos/`) shows a strongly **harmonic fixed-vowel skeleton** (spectral flatness 0.02–0.03, strong autocorrelation) — i.e. melody present, articulation absent — plus untrained-residual texture. This corroborates "conditioning missing", not "design outputs noise".

---

## 2. Verified Evidence (code + on-disk data, 2026-09-20)

| # | Finding | Source |
| :-- | :-- | :-- |
| E1 | Phoneme-COVERAGE is sufficient in the OpenCPOP corpus: **3,240 utterances** carry per-phoneme timing (`phn`/`phn_start_time`/`phn_end_time`); **34/36 finals** covered (missing only `iong`, `ue`); 59 distinct tokens, none ≤ 5 occurrences. **CORRECTION 2026-09-20 (B-b-04 C3): the 3,240 ann = 18 singers × 180** (`data02_out/ann`, ids 1, 2, 10–25) — not single-singer; coverage conclusions unaffected | `data02_out/ann/*.json` audit (2026-09-20) |
| E2 | OpenSinger has **no phonetic timing**: `read_lab_phonemes` = whitespace-split `.lab` list (no timestamps); ann = `phonemes` sequence only; no MFA / NeMo / TextGrid / phone-durations anywhere in the repo | `data02b_opensinger.py:322-331`, ann key audit |
| E3 | "Aligned (real, dss) pairs" in the pipeline = utterance-level real↔DSS-render pairing, **not** phonetic alignment | `data02b_opensinger.py` docstring/flow; `data03_v40_waveguide_corpus.py` |
| E4 | Corpus volumes confirmed on disk: `data03_v41_band` manifests = opensinger 38,643 + opencpop 2,967 = 41,610 pairs | `data03_v41_band/*/band/manifest.json` |
| E5 | V4.2-C2 has only a **CPU smoke run** (`v42c2s1_train_log.json`: steps=30, elapsed 811 s; `train_v42_c2_smoke.json` 6/6 PASS); the full GPU acceptance run was never executed | `DSS_project/` logs + checkpoint mtimes |
| E6 | Flow-M6 conditioning has no phoneme: `cond_dim = Z_DIM + CONTROL_DIM`; training feeds `(y_dsp, zbio, ctl, residual)` only | `m6_flowmatch.py:67`, `train_m6_flow.py`, `train_v42_c2.py` |
| E7 | V4.1-08: removing Zbio does not degrade residual output (no-Zbio marginally better) — real finding on trained weights | `verify_v41b1_gates.py` evidence `v41b1_gates_out.json` |
| E8 | Target singer = private / new, **no data collected yet** (principal confirmation) | 2026-09-20 review |

---

## 3. Options Considered

| Option | Description | Verdict |
| :-- | :-- | :-- |
| A — C2 as-planned | Full-corpus, **no-phoneme** M6 joint FT (Stage-1/2) expected to deliver lyrics | **REJECTED.** Conditioning contains no phoneme (E6); physics says a phoneme-blind residual marginalizes over all phones in the corpus; cannot deliver score-specified articulation. Re-scoped to optional audio-quality baseline only |
| B-a — Phoneme-conditioned L4 | `p(Δy | y_dsp, Zbio, 6D, phn)`: add a phoneme conditioning stream to the existing flow-M6 | **CONTRAST PATH — run FIRST, purpose = CHEAP FALSIFICATION / lower-bound experiment** ("does a cheap phoneme-conditioned residual baseline exist at all?") — **NOT a model-quality vote**; B-a and B-b answer different questions. Minimal, industry-standard (DiffSinger-family); risk = A12 capacity + physics-first dilution. Gated by SP-Q (B-b-02 Q1–Q4) |
| B-b — Phoneme→tract-geometry | Phoneme stream derives vocal-tract geometry; L3 waveguide renders vowel transitions **physically**; L4 residual back to bounded micro-texture | **MAIN PATH (ADOPTED as ARCHITECTURAL DIRECTION — not yet validated).** Keeps physics-first, keeps A12 as the "*humanity gap*" bound; honors the ENG-CTRL-05B pre-registration; formant movement lives in the physical layer where the project's validation stack (A16-A/B, FDTD) already exists. **Upgrades to VALIDATED IMPLEMENTATION only after B-b-02 Q1–Q4** plus the B-b-03/B-b-04 chain |
| C — Reference-input zero-shot | SoVITS/GPT-SoVITS-style: feed a target-singer audio reference at generation time | **REJECTED.** A17 deterministic-causal pipeline has no reference-audio slot in L3; V4.1-08 shows condition vectors are the weak link; singer identity must be *trained* (per-singer adapter), never injected at runtime |
| D — Multi-singer full pretrain for transfer | Force-align OpenSinger (38,643) and pretrain a generalized singer model | **REJECTED for singer transfer.** Single-singer phonetics are sufficient (E1); MFA alignment of OpenSinger is off the critical path; would spend scarce GPU with no articulation benefit |

---

## 4. Decision (D1–D7)

- **D1 — Main path = Route B-b (phoneme → tract-geometry → L3 physical vowel rendering); status = ADOPTED ARCHITECTURAL DIRECTION, NOT a validated implementation.** Upgrade to **VALIDATED IMPLEMENTATION** is conditional on the B-b-02 four-layer gate (Q1 capacity → Q2 direction → Q3 physics → Q4 stability) and the B-b-03/B-b-04 chain. Contrast path = **B-a (phoneme-conditioned L4 residual)**; *run B-a first*.
- **D1.1 — B-a runs first as CHEAP FALSIFICATION / lower-bound experiment** (reuses flow-M6, conditioning-add only; answers "does a cheap phoneme-conditioned residual baseline exist at all?"). **It is NOT a vote between models** — B-a and B-b do not compete on quality; they answer different questions (B-a = residual baseline existence; B-b = physical articulation chain validity).
- **D2 — V4.2-C2 full-GPU lyric goal TERMINATED; Stage-1 acceptance run SUSPENDED.** Re-scoped to an optional audio-quality baseline; **no GPU spend until B-b-02**. (Only a 30-step CPU smoke exists — E5.)
- **D3 — No zero-shot / reference-conditioning (SoVITS-class).** Singer identity is trained into a per-singer adapter, never injected at generation.
- **D3.1 — B-b complements KAN; it does NOT replace it.** Responsibilities re-partitioned: **KAN = inverse geometry estimation** (`audio → geometry`, the V4.2-A1..A4/A3b-mainline role); **B-b = forward articulation control** (`phoneme → geometry` trajectory); **L3 = `geometry → physics → waveform`**; **L4 = bounded micro-texture only**. Both routes share ONE validated geometry representation (19-node/B-spline), so the two directions meet at the same interface instead of forking the architecture.
- **D4 — No multi-singer full pretraining for singer transfer.** "OpenCPOP corpus = phonetically sufficient" holds for **phonetic COVERAGE only** (E1) — **CORRECTION 2026-09-20: OpenCPOP is 18 singers × 180 = 3,240, not a single voice; the coverage premise is untouched and the 18-singer structure enables a direct D5 test at B-b-04 Stage-2**; OpenSinger alignment off critical path until the user changes the requirement.
- **D5 — Shared phoneme→geometry core + per-singer adapter = ARCHITECTURAL HYPOTHESIS, not default fact.** The phoneme→tract-geometry map is assumed singer-independent *physics*; the core is bootstrapped on OpenCPOP 3,240 aligned utterances and the **singer-independence hypothesis is explicitly tested at B-b-04** (failure → per-singer core, tracked as risk R-B3). Adapter fine-tuned when the target singer's corpus lands (B-b-06). Training regime = "phonetic completeness", not "singer generality".
- **D6 — Phoneme→Geometry Contract (mandatory before B-b-04).** Inputs: `phoneme ID, onset/offset, F0/note, 6D control, context phonemes, singer adapter`. Output: `A_19(t)` (19-node CSA) or `B-spline coefficients(t)`. Constraints: positivity, volume bounds, smoothness, no implausible jumps, L3 stability, FDTD consistency. **Output representation MUST reuse the validated 19-node/B-spline → existing GeometryAdapter → 44-segment L3 chain — Route B must NOT re-invent a geometry representation** (that would reopen the just-closed GeometryAdapter problem). Keep phoneme encoding, geometry representation, waveguide rendering, and residual generation as SEPARATE contracts, not one fused training task.
- **D7 — Modeling target = `G_t = f(phoneme_t, 6D_t, context, singer)`, NOT `G = f(phoneme)`.** The same /a/ at different F0 / neighbor phonemes / singer / phonation must NOT collapse to one geometry (pitch-dependent geometry, habitual articulation, coarticulation, singing-specific articulation all enter here). **Per-note-anchor vs per-frame-schedule is THE core modeling decision of B-b (elevated from open item §7), resolved by B-b-02 before any corpus-scale training.**

---

## 5. Consequences for Affected Deliverables

| Deliverable | Change |
| :-- | :-- |
| `train_v42_c2.py` / C2 Stage-1 full run | Suspended; lyric goal deleted. Optional audio-quality baseline only. Autopsy = no-phoneme conditioning |
| `flow_dataset_v41.py` | Requires a `phn` per-frame tensor (OpenCPOP path ready via `phn_*` fields; OpenSinger path needs alignment — deferred) |
| `m6_flowmatch.py` | `cond_dim` grows by `PHN_DIM` for B-a; B-b replaces the phoneme input's role with a geometry schedule (separate module) |
| `DSS1` / M3.3 stream + `frame_stream.h` / `SynthesizerVoice.processBlockFrames` | **Frame-aligned phoneme track ADDED (B-b-03 DONE 2026-09-20)** — PHN1 companion binary + embedded `phn` JSON key; consumed by the C++ `FrameStreamVoice` in `verify_b_b03.py` |
| `score_interpreter.py` / ENG-CTRL-05 | **Score-IR phoneme timeline RE-EXPORTED (B-b-03)** — rule-based `build_expression` + annotation/syllable timeline; coverage audit tied to the Score IR |
| `docs/checklists/Project_Causality_V4_Execution_Checklist.md` | §3.5 added (B-b-01..06, phases B0–B4), C2 row corrected, risks re-ranked R-B1..R-B8 (supersede V4-R11..R13), version 2.10 |
| **Phoneme→Geometry Contract (new, D6)** | Frozen before B-b-04: input/output/bounds per D6; output = 19-node/B-spline → existing GeometryAdapter → 44-seg L3; single shared geometry representation with the KAN inversion path |
| **KAN inversion path (V4.2-A1..A4)** | UNCHANGED scope = inverse `audio → geometry`; B-b output feeds the SAME `A_19`/B-spline interface KAN already emits — the two routes meet at one geometry contract, no new representation |

---

## 6. Gates, Phases & Next Actions

**B-b-02 acceptance — FOUR-layer gate on /a/↔/i/↔/u/, both arms** (the current single "reachable within bound" criterion is REJECTED as too weak — reachable ≠ correct):
- **Q1 capacity:** `‖α·Δy‖/‖y_dsp‖ < 0.3` inside A12 (`α_max = 0.3`).
- **Q2 direction:** formant movement correct + monotone / trajectory-consistent (e.g. /a/→/i/ F1↓ F2↑; /i/→/u/ F1↑/reasonable, F2↓). No pre-set unreliable absolute-Hz canon — direction + monotonicity required.
- **Q3 physics:** geometry → L3 → formants re-verified by the **independent FDTD** (L3-vs-FDTD consistency).
- **Q4 stability:** no negative area, no reflection explosion, no oscillation, no energy growth, no A12 violation.

**Phases (third-party review 2026-09-20).**
- **B0 — DONE:** C2 autopsy + phoneme-coverage audit (C2 original route CLOSED).
- **B1 — DONE 2026-09-20:** **B-b-02 SP-Q** — **B-b arm PASS Q1–Q4 on all 6 /a/↔/i/↔/u/ transitions; B-a arm FALSIFIED at capacity** (`docs/reports/DSS_V4.2-B-b-02_SP-Q_Report.md`); Q2 gates on the F1 trace (F2 non-decisive on the closed-glottis L3 family → R-B2); crafted `/i/` geometry corrected.
- **B2 — DONE 2026-09-20:** **B-b-03** — score IR → phoneme timeline → DSS1/C++ engineering causality chain proven end-to-end WITHOUT trained models (2/2 cases × 16 gates PASS: frame-aligned ids, PHN1 byte-determinism, G3 stream-vs-offline bit-identical, G4 with/without-phn backward-compat, G5 SHA-determinism, G6 zero-alloc; `docs/reports/DSS_V4.2-B-b-03_PhonemeTrack_Report.md`).
- **B3 — Stage-1 DONE 2026-09-20, Stage-2 NEXT:** **B-b-04** — OpenCPOP 3,240 phoneme→geometry; **V1 train-free core PASS 8/8** through the mandatory 19→44→L3 chain + **independent Webster FDTD** (LSD ≤ 2.042 dB); **D6 frozen + D7 locked** (per-frame A_19 schedule + per-note anchors); D5 premise corrected (18 singers); Stage-2 = learned core `f(phoneme_t, 6D_t, context, singer)` + direct D5 split test (`DSS_V4.2-B-b-04_PhonemeGeometry_Report.md`).
- **B4:** **B-b-06 target-singer data FIRST** (dry vocal + lyrics + forced alignment + 6D), then **B-b-05 per-singer adapter**. B-b-05 NOT claimable before B-b-06.
- Do NOT start B-b-04 corpus-scale GPU until B-b-03 causality chain is proven — **DONE 2026-09-20**, and D6 frozen / D7 locked — **BOTH MET at B-b-04 Stage-1 (2026-09-20)**.

**Next actions, in order: 1)** B-b-02 Q1–Q4 both arms — **DONE 2026-09-20** (B-b PASS 6/6, B-a falsified; `DSS_V4.2-B-b-02_SP-Q_Report.md`); **2)** B-b-03 DSS1 phoneme track (C++ consumer contract) — **DONE 2026-09-20** (`DSS_V4.2-B-b-03_PhonemeTrack_Report.md`; DSS1 stream + PHN1 companion + embedded `phn` JSON; C++ `eng_b3_p.exe` consumes without ONNX); **3)** Geometry Contract (D6) + per-note/per-frame decision (D7) — **D7 locked at B-b-02, D6 frozen before B-b-04 GPU spend**; **4)** B-b-04 shared phoneme→geometry core on OpenCPOP 3,240. **5)** Register `iong`/`ue` fallbacks (`ong`/`e`) in the phoneme inventory until a phonetic-complete target corpus earns them. **6)** B-b-06 acquisition parallel-track (external).

---

## 7. Open Items

- **Per-note-anchor vs per-frame-schedule → RESOLVED as a decision, not an open detail (D7):** locked empirically at B-b-02 (decision taken; scheduling surface lands in the B-b-04 core).
- **Coarticulation (R-B5):** context-phoneme influence on the geometry trajectory is undefined — to be defined via the Geometry Contract's context-phoneme input at B-b-04 (de-scoped from B-b-02).
- **D5 singer-independence (R-B3): RESOLVED 2026-09-30 — CONFIRMED.** The re-targeted Stage-2 core (REAL-geometry targets, merged 94-singer corpus) generalizes to 10 unseen singers at train accuracy (stratified holdout pre-registered in `stg2_d5_holdout.json`, mean-embedding protocol: holdout qg-L1 0.00384 vs train 0.00393; `gate_holdout.json`). D5 holds at the shared-core level; per-singer adaptation remains B-b-05/B-b-06 scope. Original text: whether the phoneme→geometry core transfers to the target singer is an open HYPOTHESIS, explicitly tested at B-b-04.
- Whether the audio-quality baseline (SUSPENDED C2) is ever wanted locally — parked; requires the user's call before any GPU spend.
- `flow_dataset_v41.py` gender hardcode (`opensinger`/`opencpop` → `"man"`) — revisit speaker/zbio handling when the per-singer adapter is built.
- **Embedded `phn` JSON key (B-b-03) is a verification convenience** on the DSS1 stream; the canonical long-lived representation remains the PHN1 companion binary consumed by the C++ `SynthesizerVoice.processBlockFrames`/`FrameStreamVoice` contract. Decide whether to keep the embedded key in production DSS1 or gate it off once B-b-04 lands.

---

## 8. Division of Labor with KAN / V4.2

Route B is NOT a replacement for the KAN inversion stack — it re-partitions V4.2 into two directions that meet at ONE geometry interface:

```text
             ┌──── audio ────┐
             │               ▼
 phoneme → geometry ← KAN inversion        (KAN  = inverse:   audio → geometry)
    │             │
    │             ▼
    └──────────→ L3                         (B-b  = forward:  phoneme → geometry trajectory)
                  │
                  ▼
               waveform                     (L3 = geometry → physics; L4 = bounded micro-texture only)
```

- KAN (V4.2-A1..A4 mainline): inverse geometry estimation from observed audio.
- B-b: forward articulation control from phonetic intent to a geometry trajectory.
- Both share the validated 19-node/B-spline geometry representation; the B-b-03/04 Geometry Contract (D6) is the seam.

---

## 9. Risk Ranking (R-B1..R-B8) — supersedes V4-R11..R13

| Risk | Severity | Status / Mitigation |
| :-- | :--: | :-- |
| **R-B1 — B-b must express CORRECT vowel transitions within A12** ("reachable" ≠ "correct": direction, timing, overshoot, geometry-vs-FDTD, L3-vs-FDTD) | 🔴 | B-b-02 four-layer gate Q1–Q4 before any corpus-scale B training; α_max re-spec = explicit architecture change |
| **R-B2 — phoneme→geometry output parametrization unclear** (per-note vs per-frame; A_19 vs B-spline) | 🔴 | Geometry Contract (D6) + decision locked at B-b-02 (D7) |
| **R-B3 — OpenCPOP core → target-singer transfer** (D5 hypothesis unvalidated; B-b-06 no data) | 🔴 | advance core on OpenCPOP 3,240; D5 tested at B-b-04; B-a contrast standby |
| **R-B4 — geometry interface vs the existing 19→44 GeometryAdapter chain** | 🟠 | reuse validated 19-node/B-spline → existing GeometryAdapter; no re-invention (D6) |
| **R-B5 — coarticulation undefined** | 🟠 | define via Geometry Contract context-phoneme input at B-b-04; de-scoped from B-b-02 |
| **R-B6 — L4 residual vs B-b geometry responsibility conflict** | 🟠 | bounded residual gate; L4 = micro-texture only (ENG-CTRL-05B) |
| OpenSinger alignment (no phoneme timing) | 🟡 | deferred — acceptable (D4) |
| C2 full-GPU lyric goal | 🟢 | suspended correctly (D2) — do not re-open |

*Supersession: V4-R11 capacity → hardened as R-B1; V4-R12 target-data → R-B3; V4-R13 coverage → RESOLVED by B-b-01 (34/36 finals). Added R-B2/R-B4/R-B5/R-B6; trailing rows carry the former 🟡/🟢 items.*

---

## 10. Phoneme→Geometry Contract (D6) — spec summary

**Inputs:** `phoneme ID · phoneme onset/offset · F0/note · 6D control · context phonemes · singer adapter`
**Output:** `A_19(t)` (19-node CSA) or `B-spline coefficients(t)` — MUST be the validated 19-node/B-spline representation, emitted once and consumed by the existing GeometryAdapter → 44-seg L3.
**Constraints:** positivity · volume bounds · smoothness · no implausible jumps · L3 stability · FDTD consistency.
**Purpose:** keep phoneme encoding, geometry representation, waveguide rendering, and residual generation as SEPARATE contracts — Route B must not fuse them into one training task, and must not re-invent the geometry representation.

---

## 11. References

- `docs/checklists/Project_Causality_V4_Execution_Checklist.md` §3.5 (B-b-01..06, phases B0–B4), §5 (R-B1..R-B8), v2.10
- Third-party evaluation: `docs/reviews/Third Party Assessment of DSS_RouteB_PhonemeToTractGeometry.md` (project root, 2026-09-20)
- `docs/architecture/DSS_Architecture_v3.0.md` §4.2/§5.1; `DSS_Architecture_v4.0_Plan.md` (L4 `p(Δy | y_dsp, Zbio, 6D, style)`, A12 §52)
- `DSS_Score_Interpreter_Input_Spec.md` (§3 per-phoneme timing, §5 phoneme inventory)
- `m6_flowmatch.py` / `train_m6_flow.py` / `train_v42_c2.py` / `flow_dataset_v41.py` / `data02b_opensinger.py`
- `verify_v41b1_gates.py` evidence (V4.1-08), `v42c2s1_train_log.json` (C2 smoke)
- Prior analysis reports: `DSS_ENG-CTRL-05_Score_Interpreter_Report.md` (§6 lyric attribution), `DSS_ENG_Phase1_Cpp_Route_Completion_Report.md`