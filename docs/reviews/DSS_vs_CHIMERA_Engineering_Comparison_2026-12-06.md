# DSS vs CHIMERA: engineering comparison and disposition (2026-12-06)

> **Type:** review / engineering baseline. **Scope:** compare
> `D:\docs\chimera-vocal-synth` (CHIMERA, a shipping physical-modeling voice
> synthesizer) with this repository (DSS), diagnose the engineering gap, and
> record what was adopted. **Status:** dispositions implemented same day; see
> `docs/status/DECISION_LOG.md` (2026-12-06 entries). §9 records the
> architecture-level disposition: DSS continues, CHIMERA is a donor, not a
> successor.

## 1. One-line verdict

CHIMERA proves that *physical modeling + automated goldens + external judges +
a playable surface* can ship a voice; DSS proves that *frozen contracts + gate
evidence + preserved negative results* can audit a voice to the point of
indisputability. DSS's problem was never rigor — it was that rigor had no fast
loop and no product surface.

## 2. Measured difference (2026-12-06, before the baseline pass)

| Dimension | CHIMERA | DSS |
|:--|:--|:--|
| Tracked files | 395 | 6,368 (326 policy-violating artifacts) |
| Commits | 456 (latest 2026-12-02) | 394 (latest 2026-11-02) |
| Code | 35.8k Rust + TS/TSX | ~130k Python top-level + 36k in gate scripts |
| Docs | 21 md / ~2.7k lines, in git | 305 md / 68,351 lines, **outside git** |
| Automated tests | 55 Rust integration + 21 bun + goldens | 10 `test_*.py`; 156 manual `verify_*.py` |
| CI | 2 GitHub Actions | none |
| Dependencies | `Cargo.lock` + `bun.lock` | none pinned |
| Playable surface | `bun run dev`, CLI, plugin | HTML listening pages + test executables |
| Acceptance | real data (TSP/CSD/Whisper) + owner listening | self-built gates + single-listener directional |
| Repo size | 29 MB | 126 MB |

## 3. Architecture comparison

- **CHIMERA:** one branched staggered-grid FDTD airway (96 kHz internal,
  polyphase decimation), parametric + two-mass glottis, syrinx, ventricular
  folds, flow valves; Articulatory-Phonology gesture score; same Rust code for
  wasm/AudioWorklet, native tests, CLI and plugin. No samples, no neural audio.
- **DSS:** phoneme → 19-node geometry → `GeometryAdapter` → 44-segment
  Kelly–Lochbaum waveguide + v6 LF source → `y_dsp`, plus a flow-M6 neural
  residual with `alpha <= 0.3` (A12). Webster FDTD is the independent oracle.
  The C++ `SynthesizerVoice` measures RTF 0.683 (ENG-SYS-01).

DSS's physics is not behind; it is frozen and single-chain. CHIMERA's
epilarynx / piriform / open-quotient machinery independently corroborates the
2026-11-02 DSS hypopharynx findings (+15.7 dB @3108 Hz epilarynx plateau).

## 4. Root-cause diagnosis of the gap

1. **Docs unversioned and unreadable.** A single 45,525-character decision-log
   line in `README.md` (600 KB file) carried the whole history; `docs/` had no
   git at all. No blame, no diff, no rollback, no entry point.
2. **No fast loop.** No smoke tier, no CI, no one-command check. Minimum
   verification cost was "find the right `verify_*.py` and know its runtime".
3. **Repo hygiene contradicted its own policy.** 326 tracked build artifacts
   and 126 MB pack.
4. **No playable surface.** Results lived in wav files, reports and listening
   sheets; the C++ engine was never wrapped in a player.
5. **Perceptual power gap.** Every perceptual verdict is listener-001
   directional; the N>=5 panel is scaffolded but unlistened. More single-listener
   trials cannot close this.
6. **Gate-instrument risks.** Threshold recalibration is honest but not
   separated from "loosening"; the composite gate once parsed exit codes
   instead of verdicts (fixed 2026-10-30).

## 5. Dispositions implemented 2026-12-06

| # | Recommendation | Implementation |
|:--|:--|:--|
| 1 | Version the docs, split the decision log | new git repo at `D:\Docs\SS` (336 files); `docs/status/DECISION_LOG.md` holds the 45k-char archive; README is an entry point again |
| 2 | Smoke tier + CI | `DSS_project/verify_smoke.py` (8 checks, 0.3 s), `.github/workflows/checks.yml` (smoke + compileall on every push) |
| 3 | Golden render baseline | `DSS_project/verify_render_golden.py` + `golden/render_baseline.json`; two-run `--bless` like `CHIMERA_BLESS=1` |
| 4 | Engine contract doc + tests | `docs/engineering/DSS_Engine_Contract.md` + `verify_contract.py` (C1–C7, 37 s) |
| 5 | Repo slimming | 48 oversize artifacts index-excluded (43.8 MB), `artifacts_manifest.json` with sha256, global ignores; 0 violations |
| 6 | Minimal player | `DSS_project/tools/player_server.py` (localhost, offline render, cache) + `player_render.py` + `jyutping.py` |
| 7 | Freeze judges / power | policy recorded in the engine-contract doc §3 and below |
| 8 | Path → check table | `AGENTS.md` "Change -> check" table |

## 6. Policy now in force

- **Judges are frozen during tuning.** A threshold change is an instrument
  repair with its own DR; it never rides along with a tuning experiment.
- **Perception is decided by the owner's ear** (changed later on 2026-12-06:
  CHIMERA's owner-listens-is-the-verdict model was adopted — `DECISION_LOG`,
  PERCEPTUAL AUTHORITY entry). The panel rule stated here earlier the same day
  was retired: N >= 5 and EP-15 are ADVISORY, single-listener verdicts are
  decisive. STOP gates still stop, and SIGNAL measurements are still reported.
- **Instrument repair != gate loosening.** Both are recorded, but in separate
  entries with separate evidence.
- **Negative results keep their JSON and their decision-log line.**

## 7. What was deliberately NOT copied

- ~~Owner-listens-is-the-verdict (CHIMERA's model): DSS needs the statistical
  panel.~~ — **initially not copied, adopted later the same day** (PERCEPTUAL
  AUTHORITY entry in `DECISION_LOG`). Kept here as history: the first read was
  that DSS needed the statistical panel; the owner's ruling is that one person's
  product judgment *is* the criterion and the panel had become the bottleneck.
- Decision history in git log only: DSS's rulings are an asset; they were
  indexed, not deleted.
- History rewrite to shrink the pack: needs owner approval (changes every hash).

## 8. Next leverage (not done here)

1. Run the N>=5 / 20–30 participant panel on the frozen stimuli.
2. Back-fill the player with a C++/wasm fast path (RTF 0.683 already measured).
3. Add golden hashes to the C++ `eng_*` binaries once their build is
   reproducible on CI.

## 9. Direction disposition (2026-12-06) — DSS continues; the swap is DEFERRED

This section records the architecture-level answer that §5 intentionally left
open: *should DSS be replaced by CHIMERA?* Full ruling:
`docs/status/DECISION_LOG.md` (2026-12-06 direction ruling).

**Disposed: DEFERRED.** DSS continues as the working line; a CHIMERA-based
route is neither adopted nor closed, and is re-entered only through the
registered triggers T1–T4 in the decision log. **Merge is excluded** (the two
engines carry incompatible identity contracts and a mixed render has no
attribution).

Reasons the swap is not the next step — reasons, not prohibitions:

- CHIMERA has no phoneme -> geometry path, no Cantonese identity layer, and no
  M5/M6 residual; swapping now would trade the frozen identity contracts
  (D-YUE-01, PHN_DIM 58, 19->44, A12) for an FDTD tract.
- This comparison's own numbers do not support a swap either: §2 measures the
  gap in *engineering practice* (docs, CI, goldens, hygiene, surface), not in
  *what the engine can represent*.

**Three bounded roles CHIMERA keeps** (mirrors
`docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md` §5.4):

| Role | Condition | Status |
|:--|:--|:--|
| L3-tract experiment | only if source-tract coupling evidence appears after a source-layer change | **not triggered** — C1-A measured the tract counterfactual *further* away (+7.70 dB) |
| Language-layer reference | independent implementation for the §14.3 Language layer | registered, not started |
| Criteria/paradigm donor | `compare <run>` goldens, blessed-baseline discipline | **adopted** (this pass) |

**Because the direction question is deferred pending T1–T5, §8's three items are
still not the critical path.** The critical path is now the **owner's ear on the
next arm**: under the PERCEPTUAL AUTHORITY ruling (same day, later), the
press-axis instrument finding is a caveat on playback level, not a blocking
repair. The N ≥ 5 panel in §8 item 1 is ADVISORY. See the decision-log direction
entry for the ordered next-work table.
