# DSS Score Interpreter — Input Format Specification

**Component:** ENG-CTRL-05 Score-interpreter frontend (architecture-L1 per the M3.2 completion-note path)
**Version:** 1.0 (2026-09-19) · **Implementation:** `DSS_project/score_interpreter.py` · **Gates:** `verify_score_interpreter.py` (S1–S3), `score_e2e_demo.py` (S4/E2E) · **Authority report:** `docs/reports/DSS_ENG-CTRL-05_Score_Interpreter_Report.md`

This document normatively specifies every input the Score interpreter accepts: the canonical internal Score IR (§2), the two supported input adapters — OpenCPOP annotation JSON (§3) and MIDI + lyrics (§4) — the phoneme inventory and classification tables (§5), timing/alignment semantics (§6), validation rules and error behavior (§7), and range constraints (§8). Everything here describes **implemented behavior**; unimplemented extensions are explicitly marked *future*.

---

## 1. Scope and positioning

The interpreter converts a monophonic singing score plus lyrics into a 6D control stream `[f0, tension, airflow, larynx_height, resonance_omega, attack]` (10 ms frames), passes the five expression dims through the **frozen M3.2 CGA**, boundary-bypasses f0 (score pitch is ground truth per M5 A_GROUP; see the authority report §3.1), and emits the M3.3 schema v1.0 stream + DSS1 flat frames consumed by `SynthesizerVoice.processBlockFrames`. Inputs are **offline files**; the interpreter is deterministic (no RNG at any stage).

---

## 2. Canonical Score IR (internal representation)

The IR is the pivot every adapter targets. It is a set of Python dataclasses (authoritative contract; no IR-JSON loader exists — *future*):

```python
@dataclass
class Note:
    midi: float            # None = rest (silence); otherwise MIDI number
    start: float           # seconds, frame-aligned downstream
    end: float             # seconds; end > start required
    velocity: float = 0.7  # normalized 0..1 (1 = loudest)

@dataclass
class Syllable:
    text: str              # display text; "SP"/"AP" = pause tokens
    initial: str           # consonant heading the onset ("" = zero-initial);
                           # for consonant runs, the MAX-attack member
    final: str             # final token; must be in FINALS for onset/quality
    start: float, end: float
    slur_group: int = -1   # -1 = owns an onset; >=0 = melisma group index

@dataclass
class ScoreIR:
    notes: [Note]          # monophonic, time-sorted, non-overlapping
    syllables: [Syllable]  # time-sorted; SP/AP pauses included
    phrases: [(start, end)]  # derived from pause gaps (adapter-specific)
    tempo_bpm: float
    name: str              # file-safe identifier (no '#'; sanitized by adapters)
```

**Semantics:**
- **Rests** are `Note(midi=None)`; pauses may also appear as `Syllable("SP"/"AP")`. Gap-based rests (no note spanning a time range) are equivalent — the expression model treats any non-note span by its gap length (§6.3).
- **Slur/melisma**: a note with no syllable overlapping it carries **no onset** (attack stays at the 0.3 baseline). `slur_group` is metadata for future use; the v1 behavior is emergent from syllable presence.
- **One-note-multi-syllable** is realized through per-phoneme timing (OpenCPOP adapter); the MIDI adapter cannot express it (§4.3).

---

## 3. Adapter A — OpenCPOP annotation JSON (recommended; lossless)

Source format: the `data02_out/ann/*.json` files exported from the Opencpop parquet shards (see `data_pipeline/data02_singing.py`). The adapter is `from_opencpop_ann(path)`.

### 3.1 Required fields

| Field | Type | Unit | Semantics | Required |
|:--|:--|:--|:--|:--|
| `note_midi` | `[float]` | MIDI number | Melody notes, time-aligned with the two time arrays. **Values ≤ 0.0 denote rests** (converted to `Note(midi=None)`). | ✓ |
| `note_start_times` | `[float]` | seconds | Note onset times; `len == len(note_midi)`. | ✓ |
| `note_end_times` | `[float]` | seconds | Note offset times; `note_start_times[i] < note_end_times[i]`. | ✓ |
| `phn` | `[str]` | — | Phoneme token sequence: initial/final tokens per §5.1, plus `SP` (short pause) and `AP` (breath pause). | ✓ |
| `phn_start_time` | `[float]` | seconds | Per-token onset; `len == len(phn)`. | ✓ |
| `phn_end_time` | `[float]` | seconds | Per-token offset. | ✓ |
| `segment_id` | str | — | Score name; `#` sanitized to `_`. | recommended |
| `tempo` | number | BPM | Carried into `tempo_bpm` (default 90 if absent). | optional |
| `transcription`, `singer`, `label` | — | — | Carried metadata; **not consumed** by v1. | optional |

### 3.2 Syllable assembly rules

1. Consecutive non-final tokens accumulate into a consonant run (`cons_buf`); the run starts at the first member's `phn_start_time`.
2. A token in `FINALS` closes the syllable: `Syllable(text=final, initial=<max-attack member of the run, tie-break first>, final=<token>, start=run start (or final start if no run), end=final end)`.
3. `SP`/`AP` flush any open run as an orphan syllable, then emit a pause syllable spanning the pause timing.
4. A trailing consonant run with no closing final becomes an orphan syllable (`initial=last member`, `final=last consonant`) — renders as an onset with no vowel quality.

### 3.3 Phrase derivation

Phrase boundaries are placed at gaps between voiced notes of **≥ 120 ms** (`min_gap=0.12 s`); `phrases` = maximal voiced spans between boundaries.

---

## 4. Adapter B — MIDI file + lyrics text

The adapter is `from_mid(mid_path, lyrics_path=None)`; requires the `mido` dependency, and `pypinyin` when lyrics are supplied (both from pypi; registered).

### 4.1 MIDI semantics

| Aspect | Rule |
|:--|:--|
| Track handling | **All tracks merged** in file order (monophony is the caller's obligation — see §7). |
| Note events | `note_on` with velocity > 0 opens a note; the matching `note_off` (or `note_on` velocity 0) closes it. Unmatched `note_on` at EOF is dropped. |
| Velocity | `velocity / 127.0` → `Note.velocity`. |
| Tempo | The **last** `set_tempo` event before/at the note stream wins → `tempo_bpm = 60e6 / tempo`. Default 120 if absent per MIDI spec, 500000 µs/qn default in code. |
| Time base | Ticks converted by the file's division via mido (seconds accumulated with `msg.time` deltas). |
| Rests | Absence of notes = gap-based rests (no explicit rest representation in MIDI). |
| Key/pitch | `note.note` (0–127) taken literally; effective rendering range §8. |

### 4.2 Lyrics semantics

1. Lyrics file: UTF-8 text; whitespace stripped; every non-space character is converted via `pypinyin.lazy_pinyin(..., errors=lambda c: None if c.isspace() else c)`; empty results filtered → an ordered pinyin list.
2. **Alignment convention (v1): the i-th voiced note receives the i-th pinyin** (1:1, in order). Surplus pinyins beyond the voiced-note count are **dropped**; surplus notes receive empty syllables (no onset). *Future:* per-syllable timing override file for melisma/one-note-multi-syllable.
3. Each pinyin is split by `_split_pinyin`: the longest prefix in the 21-initial set (`b p m f d t n l g k h j q x zh ch sh r z c s y w`) is the initial, provided the remainder is in `FINALS`; otherwise the whole string is the final with an empty initial. Unrecognized finals still render (attack 0.35, openness 0.5) but are flagged by the S2 gate inventory.

### 4.3 Known limitations (registered)

- **One-note-multi-syllable** (a note carrying several syllables) cannot be expressed — pinyin alignment is strictly 1:1 with voiced notes. Proportional duration split requires per-syllable timing (OpenCPOP-style); listed as future work.
- Phrase gaps in MIDI-derived IRs use `min_gap=0.25 s`.
- No key-signature/accidental handling beyond literal MIDI numbers.

---

## 5. Phoneme inventory and classification tables

These tables are normative for BOTH adapters (the interpreter refuses nothing unknown, but unknown tokens fall to the defaults marked *).

### 5.1 Final inventory (`FINALS`, 36 members)

`a ai an ang ao e ei en eng er i ia ian iang iao ie in ing iong iu o ong ou u ua uai uan uang ue ui un uo v van ve vn`

Tokens outside this set encountered in `phn` are treated as **initials** (consonants) unless they are `SP`/`AP`.

### 5.2 Initial classes → onset attack peak (`initial_attack`)

| Class | Members | Attack peak |
|:--|:--|:--|
| Stops | b p d t g k | 0.80 |
| Affricates | z zh j q x c ch | 0.70 |
| Fricatives | s sh f h x r | 0.60 |
| Sonorants | m n l ng | 0.40 |
| Zero-initial / vowel onset | (empty) | 0.35 |

The onset envelope decays from the peak to the 0.3 baseline with a ~35 ms time constant; onsets closer than 20 ms merge by **max** (never additive) — see §6.4.

### 5.3 Final openness classes (`final_openness`) → quality defaults

| Class | Members | Openness | Effect |
|:--|:--|:--|:--|
| Closed | i in ing u un v vn iu ui ue ve iong | 0.0 | larynx +0.0, airflow −0.0 (lowest defaults) |
| Open | any final containing nucleus a/o | 1.0 | airflow +0.10 |
| Mid-e | finals containing e | 0.6 | airflow +0.06 |
| Mid (default) | everything else (medials ia/ua/ie…) | 0.5 | — |

Exact arithmetic lives in `build_expression`; the table fixes the *class semantics* the rules consume.

---

## 6. Timing and alignment semantics (what the input controls)

### 6.1 Frame grid

The 6D output is 100 fps (10 ms frames, 160 samples @ 16 kHz); `T = ceil(duration_s × 100) + 1`. Input times in seconds land on this grid by direct indexing — inputs are **not** required to be frame-aligned.

### 6.2 f0 trajectory from notes

- Platform of each note = `midi_to_hz(midi)`.
- At every boundary between consecutive voiced notes of **different** pitch, a **raised-cosine eased transition in cents domain, total 35 ms (17.5 ms each side of the boundary)**: `f(t) = f_to · 2^((1−e(u))·Δcents/1200)`, `e(u) = 0.5(1−cos πu)` — zero-derivative at both ends. `transition_ms` is a `build_f0` parameter (default 35).
- Equal-pitch neighbors: no glide (differentiation via re-onset).
- **Rests hold the last voiced f0** (the engine source phase is continuous); a new phrase after a breath starts at its own pitch — the step at onset after a breath is intended.

### 6.3 Rests and breaths

| Gap between voiced notes | Behavior |
|:--|:--|
| ≥ 80 ms | Full breath: airflow lifts +0.15→+0.30 (ramped across the gap), larynx relaxes toward 0.50, tension decays toward the phrase baseline with τ ≈ 100 ms |
| < 80 ms | Decay only, no airflow lift |
| OpenCPOP `AP` | Breath (typically ≥ 80 ms) |
| OpenCPOP `SP` | Short pause (typically < 80 ms) |

### 6.4 Onsets, clusters, slurs

- One onset envelope per syllable start (§5.2 peak → 0.3 baseline, τ ≈ 35 ms).
- Consonant runs inside a syllable: the syllable's attack uses the **max-attack member** (tie-break: first) — never additive.
- Syllable onsets within 20 ms: envelopes merge by max (collapse to the first onset).
- Slurred/melisma notes without their own syllable: no onset envelope (attack baseline 0.3).

### 6.5 Phrase arc

`tension` follows a per-phrase raised arch (baseline 0.35 → peak ≈ 0.60 at ~70–85 % of the phrase span, `sin²` shape); breaths reset the arc to the next phrase's baseline.

---

## 7. Validation rules and error behavior

Adapters are **lenient by design** (garbage tolerated, defaults substituted) so corpus files pass; the verification gates carry the strictness. Normative behavior:

| Violation | Behavior |
|:--|:--|
| Missing required field (§3.1) | `KeyError` from the JSON access — adapter aborts |
| `len(note_midi) != len(note_start_times)` | `zip` truncates silently — **caller obligation** to pre-validate |
| Overlapping notes (polyphony) | v1 renders the earlier note's platform where indexed first; monophony is the caller's obligation (a strict polyphony check is *future*) |
| `end <= start` on a note | Zero/negative-length note: no platform frames; harmless |
| midi out of the effective singing range | Clamped into `TRAIN_RANGES[0]` (60–1200 Hz ≈ MIDI 34–84) downstream; flag via the S2 gate inventory |
| velocity out of [0, 1] | Clamped in `build_expression` |
| Unknown final token | Treated as initial/consonant; openness 0.5 default |
| Non-monotonic timestamps | Not checked — per-frame logic tolerates them; per-note fidelity gates will flag |
| DSS1 consumer side | magic/header/`fps == 100`/`ncol == 6`/`T % 100 == 0` are **hard-validated** (C++ rejects with exit 2) |

---

## 8. Range constraints (input → stream)

| Quantity | Input domain | Stream domain (TRAIN_RANGES) | Note |
|:--|:--|:--|:--|
| f0 | midi 0–127 (None = rest) | 60–1200 Hz (≈ midi 34–84) | Outside clamped; B2 evidence sub-domain 140–260 Hz flagged via `evidence_domain_note` |
| velocity | 0–1 (MIDI /127) | → airflow within [0, 1] | |
| omega | — (rule-generated) | 0.0785–1.1781 rad/sample (200–3000 Hz band) | Physical units on the stream; frac = (ω−0.0785)/1.0996 |
| All expression dims | rule-generated | [0, 1] except omega | Clamped pre-CGA; CGA heads re-clamp structurally |

---

## 9. Worked example (OpenCPOP)

Input excerpt (`acesinger_10_2044001628`): `note_midi [60.0, 62.0, …, 0.0, …]`, `phn ['y','v','l','in','sh','i','l','e','SP','t','ian',…]`.

- `note_midi 0.0` at index 4 → `Note(midi=None)` (rest).
- Tokens `'l','in'` → syllable(initial=`l` [sonorant, peak 0.40], final=`in` [closed, openness 0.0]).
- Tokens `'sh','i'` → syllable(initial=`sh` [fricative, 0.60], final=`i` [closed]).
- `'SP'` → short-pause syllable (decay only); `'AP'` → breath (full lift); phrases split at the AP.
- Rendered result for this score: **median per-note pitch error 1.3 ¢** across 7 voiced notes ≥ 0.25 s (`score_e2e_out.json`).

---

## 10. Artifacts and cross-references

- Implementation: `DSS_project/score_interpreter.py` · Gates: `verify_score_interpreter.py`, `score_e2e_demo.py`
- Authority report: `docs/reports/DSS_ENG-CTRL-05_Score_Interpreter_Report.md`
- Output-side contract: M3.3 schema v1.0 (`dss_control_stream.py`), DSS1 binary (§9 of the report), C++ consumer `cpp/frame_stream.h` + `SynthesizerVoice.processBlockFrames`
- Terminology guard: C++ checklist Gate Registry note ("two different L1s") — this module is the **architecture-L1 frontend**, upstream of the frozen M3.2 control core.
