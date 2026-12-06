**Scope**: Architecture L1 Frontend — Score Interpreter outputs 6D stream → **frozen M3.2 CGA** (causal refinement, weights frozen) → M3.3 schema v1.0 → C++ `processBlockFrames` (receiver side already gated). New: Interpreter core + engine per-frame f0 source (authorized).

## Stage 1 — Engine Side: Per-Frame f0/OQ Source Trajectories

1. `cpp/voice_engine.h`: Rosenberg source extended from "frame-0 f0/OQ" to per-frame trajectories — f0 linear-interpolated per-frame at 16 kHz sample columns, OQ interpolated per-frame by airflow; `processBlock` (constant-vector) behavior unchanged (constant trajectory equivalent).
2. **P3 bit-level parity reference synced update** (offline reference uses same f0 trajectory logic), full regression re-run: l1, voice integration gate (A17/RTF/zero-alloc), plugin host H1-H4 all remain PASS.

## Stage 2 — Python Frontend `score_interpreter.py`

3. **Score IR**: Notes (midi/start/end/velocity) + Syllables (text/pinyin/rhyme-type/start/end, incl. slur grouping) + Phrase/rest markers + tempo.
4. **Dual Adapters** (new deps mido + pypinyin, on PyPI, registered honestly): `.mid` + lyric text; OpenCPOP ann JSON adapter (note/phoneme durations complete, also serves as test ground-truth).
5. **f0 Trajectory @100 fps (transition curves concretized)**:
   - Note sustain = `midi_to_hz(midi)`;
   - Note-boundary transitions = **cent-domain raised-cosine easing, default 35 ms**: `f(t) = f1·2^((c1+(c2−c1)·e(t))/1200)`, `e(t)=0.5(1−cos πt)` — zero derivative at both ends (C1 continuous, no kinks, natural perception); duration configurable per-note;
   - Adjacent same-pitch notes: no f0 transition, distinguished by attack/airflow re-onset;
   - Rests/breaths: f0 holds last value (engine source continuous), no unvoiced pulse;
   - vibrato/glissando ornaments reuse M3.3 builders.
6. **Phoneme-Note Alignment Edge Cases (concretized)**:
   - **Rest breaths**: Duration ≥80 ms = full breath (airflow +0.15~0.30 lift, larynx returns to center, tension decays to phrase baseline with τ≈100 ms); <80 ms short rest = decay only, no lift;
   - **Continuous consonant clusters** (e.g., zh-zh): Syllable onset attack takes **MAX** of cluster consonants' defaults (no stacking), single attack envelope per syllable onset; inter-syllable gap <20 ms merges into single onset;
   - **Cross-phrase legato / slurs**: IR explicitly marked — phrase boundary forces breath (≥80 ms) and resets expression baseline to phrase-start defaults; slur group = first note carries syllable, subsequent notes **no re-onset** (low attack, no new envelope);
   - **Melisma (one syllable, multiple notes)**: Same as slur; **One note, multiple syllables**: Note duration split proportionally by syllable count.
7. **Deterministic Rule-Based Expression v1** (non-f0 5 dims, zero training, no RNG): Phrase arc → tension, velocity → airflow baseline, syllable onset → attack (per cluster rules above), breaths → airflow, rhyme-type small table → larynx/airflow defaults, omega = per-note vibrato depth. All clipped into TRAIN_RANGES before output.
8. **CGA-Refined Value Ranges (explicit contract)**: CGA output heads **have built-in scaled_softplus+clamp** (`dss_adapter_causal.py` `_map`, f0 (60,1200), omega (0.0785,1.1781), etc.) — refined outputs **guaranteed by construction within TRAIN_RANGES**, no soft-clamp needed; S3 gate adds assertion recheck. Confidence = refined value over Method B (`dim_confidence`) — 1.0 if in-domain; B2 evidence subdomain (f0 140–260 Hz) extrapolation does not reduce confidence, instead meta-tagged with `evidence_domain_note` (C2 calibration pending).
9. **Dual-Format Export**: M3.3 JSON (`export_stream` + Method B) + **Flat Frame Binary (explicit endianness)**: magic `"DSS1"`(4B) + `<3i` little-endian [T, 6, sr] + T×6 **f64 little-endian** — consistent little-endian convention with all existing assets (ctrl_assets.bin, etc.); magic check rejects corrupt files.
10. **Frozen CGA Application**: Draft (T,6) → `CausalRouting` (`adapter_causal_s3_final.pth`) → Refined 6D → Export.

## Stage 3 — C++ Stream Integration + Gates

11. `eng_voice_main.cpp` new `streamrender` mode: magic+header validate → load frame binary → per 1 s window `processBlockFrames` loop (~50-line loader, no JSON dependency).
12. **Gate Suite** `verify_score_interpreter.py`:
    - S1 Schema compliance (v1.0 fields, t=k·0.01, confidence domain, binary magic/endian check)
    - S2 Score fidelity: Per-note median |cents| ≤ 20¢ (excl. raised-cosine transition zones), onset alignment ≤ 10 ms, rests/breaths correct, melisma/consonant-cluster rules active
    - S3 Causal integrity: CGA identity corr ≥ 0.99/dim + do() intervention leakage < 5¢ (reuse P2-05 harness) + **P2-04 formal closure** (21-point per-dim sweep × CGA checkpoints, f0 jitter <1¢, other-dim drift <2%) + refined output domain assertion (point 8)
    - S4 End-to-end (C++): finite / A17 SHA determinism / steady-state zero-alloc / rendered f0 per-note autocorr ≤ 2% / RTF order-of-magnitude unchanged
13. **E2E Ground-Truth Demo**: Pick one OpenCPOP ann JSON as score input → full-chain render → Rendered f0 vs corpus score f0 per-note cent table.

## Stage 4 — v2 Calibration Foundation (Does Not Gate v1) + Registry

14. **Calibration Stats (granularity explicit)**: Corpus = OpenSinger 42,352 utterances + OpenCPOP 3,240 utterances (each with (T,6)@100fps control matrix); Two granularity tiers — **v2.0 Note-level** (only OpenCPOP has note timings, ~40–60k note tokens: velocity/duration/onset stats) + **v2.1 Rhyme-level** (pypinyin over all lyrics transcription, frame-level binned by rhyme type, thousands of frames/bin) + Tone-level best-effort (only where transcription carries tone marks). Output calibration JSON (per-bin mean/std/count + coverage flags); **Bins with <200 frames skip rule, fall back to defaults**.
15. Docs: `docs/reports/DSS_ENG-CTRL-05_Score_Interpreter_Report.md` (English report convention); C++ checklist add ENG-CTRL-05 line; M5/M6 checklist M3.2 three-layer table Layer 3 updated; Both indexes + memory (incl. new deps mido/pypinyin registered).

## Honest Boundaries

- Expression v1 is rule-based model (not singer-style clone); v2 calibration does not gate this round and inherits known limits of corpus proxy labels (tension←CQ uncalibrated circle already logged).
- B2 mapping f0 evidence domain 140–260 Hz treated as extrapolation outside (C2 calibration existing open item).
- Source remains Rosenberg substitute; Lyric semantics only to rhyme-type defaults (engine has no phoneme-conditioned interface, honestly scoped).
- New deps mido/pypinyin registered via PyPI.

## Sequence & Verification

Stage 1 (Engine f0 trajectories + full regression) → Stage 2 (Python frontend + S1-S3) → Stage 3 (C++ integration + S4 + E2E) → Stage 4 (Calibration foundation + registry). Estimated ~2.5–3 days local work.