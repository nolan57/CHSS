# AGENTS.md — AI Singing (SS) / DSS

Verification-driven research monorepo. There is no package manager, pytest suite, lint, typecheck, or CI. Work is accepted by **gate scripts** that write evidence JSON, then by README / report updates.

## Layout (what is actually the repo)

| Path | Role |
|:--|:--|
| `D:\Docs\SS\` (cwd) | Docs + indices — **its own git repo since 2026-12-06** (docs/, README, AGENTS, the two indices). `DSS_project/` is a nested repo. |
| `DSS_project/` | **The git repo** — engine, gates, C++, data pipeline. All code work starts here. |
| `docs/` | **Single document tree (2026-10-10 reorg)** — 14 subdirs: `architecture design reports checklists runbooks reviews rulings modules engineering external_evidence status legacy protocols hygiene` |
| `docs/reports/` | Finalized stage reports (authority for past results) |
| `docs/legacy/` | Negated/superseded docs kept as evidence (VITS-era, Phase2.x, v1.9–v3.0 ladder) |
| `Diagrams_and_Visuals/` | Figures (svg/png), not markdown — unchanged by the docs reorg |
| `M1_verification/`, `M2_training/`, `M2.1_project/` | Legacy VITS path (negated; keep as evidence) |
| `OpenSiner/` | Corpus tarball only; stays outside git |

**Do not modify:** `M1_verification/vits-main/` (untouched upstream VITS clone).

## Authority order (when docs disagree)

1. Executable: gate scripts, evidence `*_out.json` / `v40_*_results.json`
2. Decision log (`docs/status/DECISION_LOG.md`; the root `README.md` keeps only the summary)
3. The development charter — `docs/rulings/DSS_Development_Charter.md` (owner-approved 2026-12-12)
4. Consolidating reports in `docs/reports/`
5. Checklists / WBS / index prose

**Read the charter before any development work.** It fixes the goal (整体好听, judged by the owner's ear), the ten principles that must not be deviated from, what the 2026-12-12 direction opened (L3 physics implementation, source layer, solvers, neural assistants, A12's numeric cap), and the old rules that are superseded (charter §6). The owner's rulings are in `DECISION_LOG` 2026-12-12 (e).

Indices (do not re-derive from memory):

- `README.md` — entry point + doc map (short since 2026-12-06)
- `docs/status/DECISION_LOG.md` — the full validation decision log (moved verbatim out of README)
- `PROJECT_ARTIFACT_INDEX.md` — every code/data/log/checkpoint and its governing doc
- `VERIFICATION_CRITERIA_INDEX.md` — every gate threshold (G0–G15, F1–F4, milestone tables)

## Commands

```bash
# Always from DSS_project/ unless noted. -X utf8 is mandatory (Windows + phoneme tokens).
cd DSS_project
python -X utf8 verify_v42_c1_joint_graph.py                 # example gate
python -X utf8 verify_kan_a2.py --quick --seed 7            # smoke where --quick exists
python -X utf8 verify_kan_a2.py --out verify_kan_a2_out.json # full suite + evidence

# Checklists often document exact flags/runtime; follow the report, not a guess.
# Some suites take 5–80 minutes CPU — check the report before assuming instant.
```

- Env historically: conda `soulxsinger` (Python 3.10, **PyTorch CPU-only**). Most `verify_*` are CPU. GPU training used AutoDL runbooks under `docs/runbooks/`.
- No global `python -m pytest`. “Unit tests” are `test_*.py` / gate scripts; run only the one that covers your change.
- C++ Phase-1: `DSS_project\cpp\build_eng_phase1.bat parity|fast|both` (MSVC dual-fp: `/fp:precise` vs `/fp:fast /arch:AVX2`; hardcodes `D:\Applications\VisualStudio\...vcvars64.bat`). Then the matching `verify_eng_*.py`.
- Root `debris_cleanup.py`: dry-run by default; `--execute` to delete. Prefer it over ad-hoc deletes.

There is **no** ordered `lint → typecheck → test`. After a code change: re-run the **affected** `verify_*` gate(s), commit evidence JSON with the code, update README / checklist / report if the result is new.

```bash
# Fast engineering loop (2026-12-06 baseline)
python -X utf8 verify_smoke.py                        # <1 s, no torch: contracts + repo hygiene
python -X utf8 verify_contract.py                     # ~40 s: sample-rate/determinism/A12/geometry
python -X utf8 verify_render_golden.py                # canonical render hash vs golden/
python -X utf8 verify_render_golden.py --bless        # intended sound change: renders twice, must match
python -X utf8 tools/player_server.py --open          # local playable surface (Jyutping demo)
```

## Change → check (fast loop)

| When you touch | Run (from `DSS_project/`) |
|:--|:--|
| anything at all | `python -X utf8 verify_smoke.py` |
| `kl_renderer.py`, `tract/`, `render_*.py`, `dss_runtime.py` | `verify_contract.py` then the affected `verify_*` gate |
| `tract/source_model.py` (source seam, FE-SRC-01) | `verify_source_model.py` then `verify_render_golden.py` |
| any canonical sound path (`render_sentence_runtime.py`, LF source, geometry, posture) | `verify_render_golden.py`; re-bless only for an intended change and say why in the commit |
| canonical voice carrier (`pcf1_yue_l3_female.json`, `canonical_a44_of`, `CANONICAL_TRACT_LEN`, `_finalize_timeline`) | `verify_yue_l3_female_carriers.py` then `verify_render_golden.py`; a new carrier needs a new ladder + audition with an owner ACCEPT |
| `stg2_cloud_prep.py` (PHN_DIM/vocab), `m6_resnet.py` (ALPHA_MAX, the declared residual ceiling) | `verify_smoke.py` + the owning gate (do not edit without a DR) |
| docs / indices | nothing (docs live in the parent `D:\Docs\SS` git repo) |
| `tools/player_*` | `python -X utf8 tools/player_server.py` and render one example end-to-end |

The full 156-gate acceptance suite is unchanged and still governs research results; the fast loop above only prevents silent engineering drift.

## Architecture (current main path — do not re-litigate)

**Route-B (B-b) ADOPTED (2026-09-20):** phoneme → tract geometry → **L3 physical vowels**. Authority: `docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md` (rev 2.11) + B-b-02/03/04 reports.

**Suspended / terminated (do not revive without a new decision):**

- **V4.2-C2 full-GPU no-phoneme lyric route SUSPENDED** (6D/flow tuple has no phoneme).
- **M6B GAN track TERMINATED** (2026-09-15) — negative evidence only; primary path is physics-first flow-match (`m6_flowmatch.py`).
- **B-b-04 Stage-2 corpus build TERMINATED + re-targeted** to real geometry (`DSS Route-B Improvement Guidance — …md`).

**Joint compute graph** (`joint_graph_v42.py`): L1 frozen 6-D controls → M5 `BioLatentVAE` (Zbio 32-D) → L3 frozen `DirectControlMap` + v6 LF + Kelly–Lochbaum `TractWaveguide` → `y_dsp` → L4 flow-M6, residual `y_final = y_dsp + α·v`. Contract C3 freezes the residual **form** and a **declared** ceiling, not a value: `ALPHA_MAX` is 0.3 today and must equal `phoneme_component.A12_ALPHA_MAX` (`A12_RESIDUAL` in `verify_smoke.py` / `verify_contract.py`); raising it is an L4 component decision (owner 2026-12-12 — charter §7 item 3), and code, contract and checks always change together.

**Geometry contract (D6 frozen, D7 locked):** always 19-node / B-spline → `GeometryAdapter` → 44-seg L3. No alternate geometry representation.

**Shipping control engine:** `dss_model_v6.py` (v1–v5 are history).

**Identity authority (D-YUE-01):** default profile = Cantonese (`yue`); PolyU CLC = normative for yue v1, geo-lib frozen oracle = zh; dual-language resolver `yue_identity.resolve(language, token)` (registry v1.0, 29 entries; gates: `verify_yue_p1.py` §21).

**Canonical voice (D-YUE-03, 2026-12-12):** the sentence path speaks the **female L3 voice at 0.145 m**. `render_sentence_runtime.canonical_a44_of` returns the adopted carriers of a/e/i/o/u from `pcf1_yue_l3_female.json` and falls back to the zh geo-lib profile for every other final; `render_sentence` renders at `CANONICAL_TRACT_LEN` with meta channels and bursts on that lattice. Owner verdict on the female audition: ACCEPT / matched. This lives **only** on the sentence path (golden, player, sentence demos): `a44_of`, `LAT_RATE`, `kl_renderer.DEFAULT_PARAMS["tract_len"]` and `TractWaveguide` keep 0.175 m because about fifty research scripts measured their references there, and `a44_of` still feeds the CV and song paths. Areas and length travel together — never render a 0.145 m carrier at another length. A historical pass pins the length it was heard at with `build_sentence(..., tract_len=0.175)` + `render_sentence(traj, tract_len=0.175)` (as `audition_vowel_retarget.py` does). Gate: `verify_yue_l3_female_carriers.py` (gates index §31), which also hash-freezes the 0.175 m / 0.16 m meta channels. `pcf1_yue.json` (D-YUE-02 certified `oe`/`e`, solved at 0.175 m) is not read by the sentence path.

## Hard locks (agents break these)

- **Stage-2 seams:** `PHN_DIM = 58`; the **only** permitted Stage-2 edit is the conditioning seam at `m6_flowmatch.py:334`. Geometry 19→44 stays unchanged unless a new decision record says so. The L3 **physics implementation** and the **source layer** are open since 2026-12-12 (charter §3.2); a change still lands as a decision record + log entry, with the geometry contract as the frozen interface.
- **KAN ensemble:** production `EnsembledKANResp.area` uses adopted **`arith_u`** (mean in A-space + unified clamp [−6, −0.9]). Do **not** revert to log-space mean without re-running P1 + A4 re-cert.
- **Frozen Zbio identity:** `bio_latent_final.pth` sha256_16 `7fbbc64d3ae38b54` (v1.1). Training scripts assert this; do not replace casually.
- **Cantonese-primary identity (D-YUE-01, 2026-10-09):** default `target_language` is `yue` — `dss_runtime.py` and `cpp/runtime_contract.h` are a mirrored pair, keep both in sync. The 7 vowel identity anchors come from `yue_identity.py` → `data_pipeline/yue_identity_registry.json` (authority `polyu_clc_reference_yue_v1`); `yue_identity.LEGACY_ZH_VOWELS` are the frozen geo-lib zh oracle — never edit those tuples, never use PolyU as a Mandarin target. Any identity/anchor change → regen registry + `polyu_calibrate_vowels.py` + P1-0 + `verify_yue_p1.py` + EP-13 (gates index §21).
- **Canonical voice carrier (D-YUE-03, 2026-12-12):** `pcf1_yue_l3_female.json` is adopted evidence, not a knob — its a19/a44 pairs are the 19-node projections of the tracts the owner heard. A change goes through `adopt_l3_female_carriers.py` (refuses to write without an ACCEPT on the audition evidence), then `verify_yue_l3_female_carriers.py` and a golden re-bless naming the change. Do not "unify" `a44_of`, `LAT_RATE` or the renderer default onto 0.145 m as a side effect of something else: that needs every historical experiment pinned to the length of its evidence and re-run, plus the C++ engine — it hard-codes 0.175 m / 86,491 Hz in six places (`cpp/waveguide_core.h`, `cpp/voice_engine.h`, `eng_b3_main.cpp`, `eng_voice_main.cpp`, `eng_l3_bench.cpp`, `fdtd_webster.cpp`) and renders the research voice, not the canonical one (registered, not done).
- **Shared write helper:** commit `7291e2c`'s write-open remediation left `(X).write_text(...)` on string paths; 62 scripts still carry it (13 `verify_*` gates) and crash on their evidence write after computing every check (list in the 2026-12-12 (f) decision-log entry's session report). Use `Path(x).write_text(..., encoding="utf-8")` in new code; repair the others in their own commit.
- **Git size policy:** evidence JSON / small npz / manifests **in**; corpora, `*.pth`/`*.pt` >1MB, wave dumps, C++ `.exe/.obj/.dll` **out** (see `DSS_project/.gitignore`). Oversize weights stay local; commit `*_train_log.json` / gate JSON instead.
- **Git LFS:** 13 paths are LFS-tracked (two generated reports + every blob >2 MB in history; list in `docs/engineering/LARGE_ARTIFACTS.md`). A clone needs `git lfs install` first, or those paths appear as 132-byte pointer stubs. `DSS_project` history was rewritten **twice** on 2026-12-06 for this migration (pack 126 → 88 → 58 MB): every hash changed both times, full `original`→`lfs1`→`final` chain for all 402 commits in `docs/hygiene/commit_hash_map_lfs_2026-12-06.json`; pre-rewrite bundles at `D:\Docs\DSS_project_pre_lfs_2026-12-06.bundle` (original hashes) and `D:\Docs\DSS_project_pre_lfs2_2026-12-06.bundle` (post-pass-1).
- **Evidence chain:** every accepted gate writes a committed `*_out.json` or `*_results.json` next to the script. Never claim a pass without regenerating that file.
- **Fast loop evidence:** `verify_smoke_out.json`, `verify_contract_out.json`, `verify_render_golden_out.json` and `golden/render_baseline.json` are committed. `verify_smoke.py` also enforces the git-size policy (0 tracked build artifacts / >1 MB binaries).
- **Shell scripts:** LF only (`.gitattributes`: `*.sh text eol=lf`); invoke as `bash run_autodl_setup.sh` on cloud boxes.

## Naming / file conventions

- Prefixes: `train_*`, `verify_*`, `test_*`, `eval_*`, `run_*`, `preflight_*`, `analyze_*`, `download_*`.
- Logs: `*_run.log` = console; `*_train_log.json` = curves; `*_{eval_,}results.json` / `*_out.json` = evaluation/gates; `*.tag.json` = freeze markers.
- Keep artifacts colocated with their script under `DSS_project/` (do-not-move rule). Move docs only under the `docs/` reorg rules already in the indices.

## Workflow reminders

- **Perceptual acceptance is the owner's ear** (2026-12-06, PERCEPTUAL AUTHORITY in `docs/status/DECISION_LOG.md`). A listening decision is recorded as ACCEPT / REJECT / UNDECIDED with `level: matched | not matched` and any inverted SIGNAL gate listed. Do **not** re-introduce an N≥5 panel, EP-15 MOS bar, or pre-registered-anchor requirement as a blocker without a new principal ruling. STOP gates (geometry, PHN_DIM, Zbio, determinism, golden render) still stop; A12's numeric cap left the STOP list on 2026-12-12 (owner — charter §7 item 3).
- Prefer **editing evidence + README/checklist status** over inventing new top-level markdown reports.
- Gate recalibrations are normal (oracle-relative windows, evidence-based). Record the recalibration in the gate suite and the report; do not silently loosen thresholds.
- Failed / falsified arms are first-class results — keep the negative evidence JSON and the decision-log line.
- When starting a multi-step change, read the development charter first, then re-read the relevant section of `docs/checklists/Project_Causality_V4_Execution_Checklist.md` (or the Route-B improvement guidance) for current task state before coding.
