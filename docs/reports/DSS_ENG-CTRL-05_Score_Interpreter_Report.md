# DSS ENG-CTRL-05 — Score-Interpreter Frontend Report (Score/MIDI + Lyrics → 6D)

**Component:** ENG-CTRL-05 (new C++-checklist row; architecture-L1 frontend per the M3.2 completion-note path), per "Project Causality V4 C++ Engineering Implementation Checklist (opencode)"
**Date:** 2026-09-19 · **Evidence:** `DSS_project/score_interp_out.json` (S1–S3), `DSS_project/score_e2e_out.json` (S4/E2E), `DSS_project/score_calibration.json` (v2 groundwork) · code **Input-format specification:** `docs/design/DSS_Score_Interpreter_Input_Spec.md` (v1.0 — Score IR, adapter schemas, phoneme inventory, validation rules). Implementation: `DSS_project/score_interpreter.py`, `verify_score_interpreter.py`, `score_e2e_demo.py`, `build_score_calibration.py`, `cpp/eng_voice_main.cpp streamrender` + `cpp/voice_engine.h` per-frame source trajectory · bridge `verify_eng_voice.py` (regression)
**Verdict:** **10/10 interpreter gates PASS (incl. formal P2-04 closure) + E2E real-score render PASS (median |1.3¢| per-note pitch error)**. The product loop now runs: Score/MIDI + Lyrics → rule-based draft 6D → frozen M3.2 CGA (expression dims; f0 boundary-bypassed) → M3.3 schema v1.0 stream + DSS1 frames → C++ SynthesizerVoice → singing audio.

## 1. Execution content

1. **Engine prerequisite (authorized)**: `processBlockFramesL3` source upgraded from frame-0 f0/OQ to **per-frame trajectories** (16 kHz linear interpolation across the frame columns c[0]/c[2]; constant frames reduce bit-exactly to the previous behavior). P3 parity reference updated to the same trajectory formula. Full regression: l1 gate PASS (P3 bit-exact), voice integration gate PASS with **unchanged A17 hash `7a4d986ba5d58b1e`** (zero regression), plugin host gates 4/4 PASS.
2. **Score IR + dual adapters** (`score_interpreter.py`): internal IR (notes/syllables/phrases/slur-groups) + `.mid` adapter (mido) + Chinese-lyrics adapter (pypinyin) + OpenCPOP ann-JSON adapter (note timing + initial/final phoneme sequence + SP/AP pause markers — the richest score metadata in the project).
3. **f0 trajectory @100 fps**: note platforms + **raised-cosine eased transitions in cents domain (35 ms, zero-derivative at both ends)**; same-pitch neighbors get no glide (re-onset via attack); rests hold f0 (source continuity).
4. **Rule-based expression v1** (non-f0 five dims, deterministic, no RNG): phrase arch → tension (τ≈100 ms decay into breaths), MIDI velocity → airflow baseline, final-class openness table → larynx/airflow, syllable onsets → attack envelopes with **cluster-MAX merge (<20 ms collapse)**, melisma/slur = no re-onset, ≥80 ms rests = full breath (airflow +0.15–0.30).
5. **Frozen CGA refinement**: the five expression dims pass through `CausalRouting` (`adapter_causal_s3_final.pth`, untouched); **f0 boundary-bypassed** (see §3.1).
6. **Dual export**: M3.3 schema v1.0 JSON (16 kHz per-sample trajectories, 10 ms frames, Method-B confidence, `evidence_domain_note`) + **DSS1 flat frames** (magic + LE i32 [T,6,fps] + f64 rows, window-padded).
7. **C++ `streamrender` mode**: DSS1 loader → whole-stream `processBlockFrames` render → S4 gates + raw render dump.
8. **v2 calibration groundwork** (not gating v1): 2000 sampled OpenSinger utterances → final-class frame statistics (44.5 万 frames; uniform-split PROXY registered), OpenCPOP note-structure statistics (13,634 notes).

## 2. Evidence

| Gate | Result |
|:--|:--|
| S1 contract | schema v1.0 fields ✓; t = k·0.01 exact ✓; confidence ∈ [0,1] ✓; DSS1 magic/endianness/round-trip ✓ |
| S2a pitch fidelity | per-note platform median **0.00 ¢** (≤ 20) on known-ground-truth IR |
| S2b onset alignment | ≤ 10 ¢ at start+20 ms ✓ |
| S2c breath | rest ≥ 80 ms → airflow lift ≥ 0.15 ✓ |
| S2d/e melisma + cluster-MAX | no re-onset on slurred notes; onsets never additive ✓ |
| S3a CGA identity | corr ≥ 0.99 on 5 expression dims (0.9966–1.0000) + f0 bypass assertion ✓ |
| S3b range | refined stream within TRAIN_RANGES (structural clamp) ✓ |
| S3c do() leakage | forbidden → f0 worst **0.025 ¢** (< 5) ✓ |
| **S3d P2-04 (formal closure)** | 21-point per-dim sweeps on the CGA checkpoint: f0 jitter ≤ **0.013 ¢** (< 1), other-dim drift ≤ **0.0046** of range (< 0.02) — **the M3.2 pending item is CLOSED** |
| S4 end-to-end (C++) | finite ✓ · A17 two-full-render SHA-256 identical ✓ · steady-state zero-alloc ✓ · RTF 0.632–0.684 ✓ |
| E2E real score | OpenCPOP `acesinger_10_2044001628` (15 notes, 3 phrases): **median per-note pitch error 1.3 ¢**, worst 5.7 ¢ (autocorr estimator) |
| v2 groundwork | 3 final-class bins covering (n = 140k/97k/207k frames); OpenCPOP 13,634 notes, pitch midi 53–77 |

## 3. Registered deviations & findings

1. **f0 boundary-bypass of the CGA (load-bearing architectural decision)**: the E2E initially FAILED at median +220 ¢ — the CGA f0 head (scaled_softplus calibrated on the training distribution, TC-01 band [425, 600] Hz) distorts absolute pitch outside its band (233 Hz was dragged to ~265 Hz). Per the M5 A_GROUP semantics f0 is a **boundary signal**; the interpreter therefore bypasses the CGA f0 head (f0 = score ground truth) and routes only the five expression dims through the causal graph. S3a asserts the bypass. This also explains why the S3a correlation gate alone is insufficient: correlation measures shape, not gain — the range/gain failure mode is caught by the E2E per-note table.
2. **Corpus proxy-labels are final-class-insensitive**: calibration statistics show open vs closed finals differ by ~0.002 in mean tension — the extracted 6D labels (acoustic-proxy, percentile-normalized) carry essentially no articulation-class signal. This validates the "rule-based v1 + registered limitations" route and is recorded for v2 (learned calibration would inherit the insensitivity).
3. **Uniform-split PROXY**: OpenSinger `.lab` has no timestamps, so final-class frame binning uses a uniform phoneme-to-frame split (registered; real alignment needs per-phoneme timing which only OpenCPOP has, and those anns carry no 6D).
4. **B2 sub-domain extrapolation**: the direct-map evidence domain is f0 140–260 Hz; scores render across TRAIN_RANGES with the `evidence_domain_note` meta flag (C2 calibration remains the pending closure).
5. **melisma emergence**: slurred-note no-re-onset is emergent (attack envelopes exist only where syllables exist), verified in S2d.

## 4. Honest limitations

- Expression v1 is a deterministic rule model — phrasing follows the encoded rules, not any singer's style; v2 calibration does not gate this round and inherits the proxy-label limitations above.
- The glottal source remains the Rosenberg deterministic stand-in (torch LF oscillator port still a separate task).
- **Lyric pronunciation is carried by the L4 NEURAL RESIDUAL by architecture, not by this chain — the demos therefore render melody + voice quality on a fixed vowel ("music without words")**: the 6D interface (pitch + expression only), M5 (encodes 6D — cannot infer phonemes), and the L3 geometry (B2 map, expression axes only) carry no phoneme information; the training pairs `Δ = y_real − y_6D-skeleton` are where the entire phonetic content lives, and flow-M6 learns to restore it. With the local 30-step smoke checkpoint the residual is untrained, so the causal skeleton renders bare — intended behavior, not a defect. Route A (main line): remote M6 full training → hot-swap ONNX → E2E intelligibility re-check. **Route B pre-registered** as ENG-CTRL-05B (C++ checklist): explicit phoneme→tract-geometry interface driven by the Score-IR phoneme timeline (already carried), trigger-gated on route A's outcome; lyrics semantics in this round reach final-class defaults only (expression shading, not articulation).
- New dependencies `mido` + `pypinyin` (pypi) — registered in the environment record.
- P2-04 closed via the CGA-specific harness; the frozen-engine full verify_m3.py protocol (TC-01..05 battery on the v6 engine) remains a historical record, superseded for the CGA by S3d.

## 5. Artifacts

`DSS_project/score_interpreter.py`, `verify_score_interpreter.py`, `score_e2e_demo.py`, `build_score_calibration.py`, `score_out/{synth,acesinger_*}.{frames.bin,stream.json}`, `score_interp_out.json`, `score_e2e_out.json`, `score_calibration.json`, `cpp/stream_render.bin`; engine changes `cpp/voice_engine.h` + `cpp/eng_voice_main.cpp` (trajectory source + streamrender).

## 6. Verdict

**PASS.** The score-interpreter frontend closes Layer-3 of the M3.2 completion table: the product can now sing from a score (MIDI/lyrics or OpenCPOP annotations) through the frozen causal core into the C++ engine, with per-note pitch fidelity at the estimator's noise floor, verified causal integrity, and the formally-closed P2-04. What remains from the completion table is Layer 2 (P2-04 = now closed) and the fully-trained M6 checkpoint for production expression quality.

## 7. Next steps

1. Remote M6 full training → re-run E2E with the production flow checkpoint (audio-quality gates unlock; AI-05 routing gate).
2. v2 expression calibration if the proxy-label insensitivity is acceptable for coarse style (or wait for measured 6D data per the C2/G2 plan).
3. LF-oscillator C++ port (replaces the Rosenberg stand-in; f0 trajectory plumbing already in place).
4. Plugin: map APVTS automation → score events (currently ZOH parameters), enabling in-DAW score playback.
