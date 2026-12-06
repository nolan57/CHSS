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

## Git LFS (2026-12-06) — two migration passes, 13 paths

Two history rewrites were run on the same day, both with
`git lfs migrate import --everything` (which rewrites **all** commits, not only
those after a file was added).

| Pass | Trigger | Paths | Effect |
|:--|:--|:--|:--|
| 1 | GitHub 50 MB warning on the first push | 2 generated reports | pack 126 -> 88 MB, 64 MB uploaded |
| 2 | owner: "do it now" for everything else > 2 MB | 11 paths (7 history-only) | pack 88 -> 58 MB, 117 MB uploaded |

**Pass 1 — two generated artifacts**

| Path | Size | Why |
|:--|--:|:--|
| `data_pipeline/s2_failure_review.html` | 56.8 MB | generated report; never hand-edited |
| `data_pipeline/s2_alignment_report.json` | 7.2 MB | generated alignment report |

**Pass 2 — all remaining blobs > 2 MB anywhere in history (46.7 MB distinct)**

| Path | Max size | At HEAD |
|:--|--:|:--|
| `data_pipeline/measured_corpus.npz` | 7.3 MB | deleted |
| `data_pipeline/data03_stg2_real_geo_merged/stg2_corpus_merged.npz` | 6.9 MB | deleted |
| `cpp/ai_vel.onnx` | 5.9 MB | deleted |
| `data_pipeline/opensinger_full_run.log` | 5.3 MB | deleted |
| `data_pipeline/measured_corpus_v42.npz` | 4.7 MB | deleted |
| `data_pipeline/data03_stg2_real_geo/stg2_corpus_real.npz` | 3.4 MB | deleted |
| `data_pipeline/avid_meta_Metadata_with_labels_SENT.csv` | 3.3 MB | yes |
| `yueding_012_render/full_dfts_geo_k.csv` | 2.9 MB | yes |
| `pf3_audios_cache.npy` | 2.4 MB | yes |
| `data_pipeline/avid_zip_index.json` | 2.3 MB | yes |
| `data_pipeline/data03_stg2_real_geo/geo_library.npz` | 2.3 MB | deleted |

- Tracking rules (in `DSS_project/.gitattributes`, **path-scoped, not globs**):
  `<path> filter=lfs diff=lfs merge=lfs -text`. Nothing else is pulled into LFS
  implicitly.
- **A clone needs Git LFS installed and enabled** (`git lfs install`), otherwise
  these 13 paths materialise as 132-133-byte pointer stubs and anything reading
  them silently sees the pointer. Both migrations hit this locally and were
  fixed with `git lfs checkout`.
- **Every commit hash changed twice.** The committed map
  `docs/hygiene/commit_hash_map_lfs_2026-12-06.json` carries the full chain for
  all 402 commits: `original` (pre-rewrite) -> `lfs1` (after pass 1) ->
  `final` (current). Verified pairwise: 0 subject/date mismatches.
- Pre-rewrite history is preserved outside the repo:
  `D:\Docs\DSS_project_pre_lfs_2026-12-06.bundle` (127.7 MB, original hashes)
  and `D:\Docs\DSS_project_pre_lfs2_2026-12-06.bundle` (87.6 MB, post-pass-1
  hashes). Restore with `git clone <bundle>`.
- **Still in plain git, below 2 MB:** the (1,2] MB bucket holds 5 paths / 8.0 MB
  and the (0.5,1] MB bucket 18 paths / 12.6 MB. Not migrated — evidence that
  must stay diffable, and the remaining pack win is small.
- Pack sizes after each step: 126 MB -> 88 MB -> 58 MB. Local `.git` total
  (pack + LFS store) is ~170 MB; the LFS store keeps every version of the 13
  paths by design.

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
