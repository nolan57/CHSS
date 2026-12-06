# Large artifacts: index-excluded files (policy + manifest)

> **Generated:** 2026-12-06. Authority: `AGENTS.md` → Git size policy and
> `DSS_project/.gitignore`. Manifest: `DSS_project/artifacts_manifest.json`.

## What changed

The 2026-12-06 audit found **326 tracked build artifacts / oversize binaries**
(`.exe`, `.obj`, `.pdb`, `.ilk`, `.dll`, `.onnx`, `.pyc`, and
`.pth/.pt/.npz/.bin` > 1 MB). They were removed **from the index only**
(`git rm --cached`); every file is still on disk and listed with its sha256 in
`artifacts_manifest.json` (48 entries, 43.8 MB).

The tree now tracks 0 policy violations; `verify_smoke.py` enforces this on
every push.

## What is intentionally kept

- Checkpoints **<= 1 MB** (`checkpoints/*.pth`, `*.pt`) stay in git — they are
  the frozen evidence chain (`bio_latent_final.pth` sha256_16
  `7fbbc64d3ae38b54`) and the policy cap allows them.
- Small `.npz` / gate JSON / manifests stay in git.
- The manifest itself, gate evidence and train logs stay in git.

## Git LFS (2026-12-06) — two tracked artifacts migrated

The baseline pass left two **generated** artifacts tracked in plain git. GitHub
flagged the larger one on the first push (54.16 MB, above the 50 MB
recommendation). Both were migrated to **Git LFS**, with a history rewrite:

| Path | Size | Why |
|:--|--:|:--|
| `data_pipeline/s2_failure_review.html` | 56.8 MB | generated report; never hand-edited |
| `data_pipeline/s2_alignment_report.json` | 7.2 MB | generated alignment report |

- Tracking rule (in `DSS_project/.gitattributes`, path-scoped, not a glob):
  `<path> filter=lfs diff=lfs merge=lfs -text`
- **A clone needs Git LFS installed and enabled** (`git lfs install`), otherwise
  these two files materialise as 133-byte pointer stubs and anything reading
  them silently sees the pointer.
- History was rewritten (`git lfs migrate import --everything`), so **every
  commit hash changed**. The pre-rewrite history is preserved outside the repo
  as `D:\Docs\DSS_project_pre_lfs_2026-12-06.bundle` (127.7 MB, `git bundle`),
  and the old→new hash map for all 401 commits is committed at
  `docs/hygiene/commit_hash_map_lfs_2026-12-06.json`.
- Still in plain git and above 2 MB (deliberately, so evidence stays diffable):
  `.npz` caches (26 MB total), `.csv` 9.6 MB, generated `.json` 9.6 MB, one
  `.onnx` 6.2 MB. Extending the migration is a one-command repeat of the same
  procedure.

## Restoring a removed file

The file is already in the working tree. For a fresh clone, use the manifest
to identify what is missing:

```bash
python -X utf8 -c "import json;d=json.load(open('artifacts_manifest.json'));print(d['count'],d['total_bytes'])"
```

Regeneration sources (when available):

| Class | Source |
|:--|:--|
| OpenSinger / AVID corpora (`*.npz`) | `data_pipeline/download_*.py`, `avid_zenodo.py`, `data02_singing.py` |
| Stage-2 merged corpus | `stg2_cloud_prep.py` / `stg2_prep.py` + the registered cloud run |
| ONNX runtime assets (`cpp/*.onnx`) | exported by the registered AI-03 pipeline; also used by `eng_voice_*` |
| C++ binaries (`cpp/*.exe`) | `cpp/build_eng_phase1.bat parity\|fast\|both` |
| Python caches (`*.pyc`) | never needed; regenerate on import |

If a removed file has **no** regeneration path, back it up outside git before
deleting the local copy. The manifest is the authoritative list.

## History note

The pack is still ~126 MB because the objects remain in history. Shrinking it
requires a history rewrite (`git filter-repo` / BFG) and a force-push, which is
**deliberately not done automatically** — it changes every commit hash. Treat it
as a separate, owner-approved maintenance action.
