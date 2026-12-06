# Listening Protocol Runbook — Perceptual-Gated Session Operations

> Authority: `docs/engineering/Perceptual-Gated Synthesis Loop Technical Specification.md`
> (listening protocol §4, gate lifecycle §3, thresholds §5, closed loop §11).
> Executable layer: `DSS_project/listening_protocol.py` + the scripts below.
> Added 2026-11-03.

## 0. What changed vs the blind-pack method (R12)

| Blind pack (R12) | Protocol session (this runbook) |
|:--|:--|
| peak normalization 0.85 | BS.1770-4 integrated LUFS normalization + session-wide equalization (all items measured at the same effective LUFS) |
| no reference in rotation | real-singer recording enters as **hidden reference** (unmarked; role only in session key) |
| no reliability controls | **intra-session duplicate items** + optional blinded test–retest |
| ad-hoc 1–5 columns | per-dimension **0–100 continuous** ratings on the spec's dimensions |
| free-form notes only | notes kept, PLUS signal gates (`verify_perceptual_gates_v1.py`) with closed-loop agreement analysis |

Loudness thresholds (LUFS target −16), discard thresholds, and gate
thresholds are **PENDING_CALIBRATION** — advisory, never blocking.

## 1. Build a session

```bash
cd DSS_project
python -X utf8 run_perceptual_session.py     # pressed_axis_p1 (first session)
```

Outputs into `listening_sessions/<session_id>/`:

* `A.wav … X.wav` — loudness-normalized, blind-coded stimuli (local-only, sha16 pinned)
* `session_manifest.json` — public: LUFS reports (integrated / momentary / true peak), seed, reliability structure, unblinding rule
* `session_key.json` — **blind**: code → name / role / dup_of; open only after judging
* `listening_sheet.md` — human-facing sheet (0–100 per dimension)
* `response_template.json` — fill this in

## 2. Listening procedure (owner / primary listener)

1. Record playback conditions **before** starting: headphone model, approximate SPL (manifest `playback` fields / response file fields). Spec §4.1.
2. Play items in the session's randomized order; rate **every** item on **every** dimension, 0–100 continuous (0=worst, 50=neutral, 100=best). Do not try to identify repeats or the hidden reference.
3. Add artifact notes per code (压喉 / 气泡音 / clicks / 字音变形 / 截尾 …).
4. Only after all ratings are filled: open `session_key.json` and unblind.
5. Save the filled file as `response.json` in the session directory.

### 2b. HTML rating page (preferred)

```bash
python -X utf8 build_rating_page.py listening_sessions/pressed_axis_p1
```

Writes `rating_page.html` — a FULLY SELF-CONTAINED page: every stimulus
is embedded as a base64 data URI (Chromium blocks file:// audio
subresources inconsistently; an embedded page plays from any location,
no server needed). Double-click to open. The embedded build is ~4 MB,
deterministic and re-generable from the local wavs, so it stays out of
git like the wavs (`--no-embed` falls back to sibling-file sources). Features: per-code
inline players, 0-100 sliders with untouched-hints, rank conflict
resolution, localStorage autosave (reload-safe, "清除本机缓存" resets),
and a one-click **导出 response.json** (download lands in the browser's
download folder — move it into the session directory, or point
`listening_collect.py --response` at the downloaded path directly).
The generator embeds codes and dimension labels ONLY (blinding guard
fails the build if any config-revealing string appears) and regenerates
for any future session from its manifest. Browser smoke-tested:
cards/sliders/counter/rank-conflict/export/reload-restore all verified.

Session cap: keep one session ≤ ~30 min of audio; fatigue shows up as
duplicate-pair divergence (checked in step 3 of collect).

## 3. Collect + reliability

```bash
python -X utf8 listening_collect.py listening_sessions/pressed_axis_p1 \
    --response listening_sessions/pressed_axis_p1/response.json
# blinded test-retest (later session, same items re-rated):
python -X utf8 listening_collect.py listening_sessions/pressed_axis_p1 \
    --response .../response_retest.json --retest .../response.json
```

Writes `listening_collect_out.json`: completeness, intra-session duplicate
mean |Δ| (discard recommended above 25 points, PENDING), hidden-reference
rank per dimension, test–retest deltas. A discard recommendation is
advisory — the session's data is flagged, not auto-discarded.

## 4. Signal gates + closed-loop agreement

```bash
python -X utf8 verify_perceptual_gates_v1.py          # evidence: verify_perceptual_gates_v1_out.json
python -X utf8 analyze_listening_agreement.py \
    --session listening_sessions/pressed_axis_p1 \
    --gates verify_perceptual_gates_v1_out.json       # evidence: analyze_listening_agreement_out.json
```

All gates report `gate_class=ADVISORY`, `calibration_status=PENDING_CALIBRATION`;
`UNMEASURABLE` routes to manual review, `NOT_APPLICABLE` means no targets in
the material. Agreement (sensitivity/specificity) is only meaningful once a
REAL (non-selftest) response exists; `analyze_listening_agreement.py
--selftest` exists purely to exercise the machinery and is labeled
`SYNTHETIC_SELFTEST` in its evidence.

## 5. Governance files

* `listening_gate_lifecycle.json` — per-dimension class / upgrade criteria /
  owner / target date. Update `current_evidence` after every session.
* `blind_song/anchors/cantonese/manifest.json` — versioned anchor registry
  (sung anchors only; fields per spec §8/§10). Anchor wavs stay local, pinned
  by sha16, wavs excluded from git like all listening audio.
* Both are committed evidence; update them in the same commit as new session
  evidence.

## 6. Rules that do not bend

1. Judge first, unblind after (key file stays closed until ratings complete).
2. No peak limiting during normalization — transparency over loudness; the
   fairness equalization only ever attenuates.
3. Thresholds are never silently loosened; recalibrations are recorded in the
   gate script + README decision log (repo-wide rule).
4. Naturalness stays LISTENER class — no signal gate may be derived for it.
