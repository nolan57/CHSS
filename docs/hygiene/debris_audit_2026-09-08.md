# DSS Project Causality — Debris Audit Report

**Date:** 2026-09-08
**Project:** DSS Project Causality Repository
**Location:** `D:\Docs\SS`

---

## Executive Summary

This report documents the current debris inventory in the DSS Project Causality repository and provides recommendations for cleanup to maintain project hygiene. The repository has accumulated **historical run logs**, **temporary batch files**, and **regeneratable artifacts** that should be managed to prevent clutter and reduce repository size.

---

## 1. Current Debris Inventory

### 1.1 Historical Log Files

| Category | Count | Est. Size | Description |
|----------|-------|-----------|-------------|
| Phase 1 run logs | 18 | ~500 KB | `phase1_*_run.log` variants (v2-v3, 3-5) |
| Phase 2 run logs | 4 | ~60 KB | `phase2_core*_run.log` |
| Eval logs | 6 | ~7 KB | `eval_v*.log` |
| Analysis logs | 5 | ~6 KB | `analyze_*.log` |
| Preflight logs | 1 | ~3 KB | `preflight_v2.log` |
| Verification logs | 3 | ~7 KB | `verify_out*.log`, `m3_verify.log` |
| Adapter/Bio logs | 5 | ~16 KB | `adapter_*.log`, `bio_latent_*.log` |
| M5.5 verification | 3 | ~3 KB | `verify_m55_*_run.log` |
| M2 training logs | 4 | ~2 MB | `train_run.log`, `verify_*.log` |
| M2.1 training logs | 3 | ~330 KB | `train_r*.log`, `verify_r1.log` |
| Data pipeline logs | 6 | ~5.5 MB | `opensinger_*.log`, `data02_*.log`, etc. |
| **Subtotal** | **58** | **~8.4 MB** | Historical run logs |

### 1.2 Root-Level Debris (Duplicates)

| File | Size | Issue |
|------|------|-------|
| `phase1_5_run.log` | ~20 KB | Duplicate of `DSS_project/phase1_5_run.log` |
| `tune_e.log` | ~1 KB | Duplicate of `DSS_project/tune_e.log` |

### 1.3 Temporary Batch JSON Files

| Pattern | Count | Description |
|---------|-------|-------------|
| `*_batch.json` | 2 | `avid_batch2_final.json`, manifest batch files |
| `*_batch_*_done.json` | 2 | `avid_batch2_done.json`, `avid_batch_done.json` |

**Note:** Manifest files (`batch_full.json`, `batch_opensinger_full.json`) are preserved.

### 1.4 Large Binary Files (Already Gitignored)

| Type | Location | Est. Size |
|------|----------|-----------|
| AVID corpus WAV | `data_pipeline/avid_Spk*.wav` | ~2.5 GB |
| OpenSinger extracted | `data_pipeline/opensinger_extracted/` | ~16 GB |
| Checkpoints | `checkpoints/`, `ckpt/` | ~500 MB |
| VITS runtime | `M1_verification/vits_runtime/` | ~477 MB |

---

## 2. Retention Recommendations

### 2.1 Files to KEEP

| Category | Rationale |
|----------|-----------|
| **Manifest files** | Reference files needed for pipeline reproducibility |
| **Recent verification logs (< 7 days)** | May be needed for debugging recent issues |
| **Core Python source files** | Project code, always keep |
| **Documentation files** | Project knowledge base |
| **Archive log documentation** | If in `ARCHIVE_LOGS.md` |

### 2.2 Files to REMOVE (Historical Debris)

| Category | Rationale |
|----------|-----------|
| **Phase 1/2 run logs** | Historical, superseded by M5/M6 pipeline |
| **Eval logs (v3, v3lf, v4)** | Deprecated engine versions |
| **Analysis logs** | One-time analysis, not needed for ongoing work |
| **Preflight logs** | Phase 2.0 preflight, superseded |
| **Verify out logs** | Redundant with structured JSON reports |
| **M2/M2.1 training logs** | Completed phases, documented in reports |
| **Data pipeline logs** | Pipeline complete, documented in reports |
| **Root-level duplicates** | No need for duplicates outside `DSS_project/` |
| **Temp batch JSONs** | Regenerated each run, not source of truth |

### 2.3 Files to Potentially Archive

If disk space is not critical, consider keeping these for historical reference:

- `phase1_v4_training_log.csv`, `phase1_v5_training_log.csv`, `phase1_v6_training_log.csv` — training curves
- `verify_run.log` (2 MB) — M2 full verification log with metrics

---

## 3. Action Plan

### Step 1: Add `.gitignore` ✅
- Created comprehensive `.gitignore` covering:
  - Python artifacts (`__pycache__`, `*.pyc`, `venv/`)
  - Log files (historical patterns)
  - Model checkpoints (`.pt`, `.pth`, `.ckpt`)
  - Audio/corpus files (`.wav`, `.flac`, etc.)
  - Processed data outputs
  - Temporary batch files
  - IDE/OS artifacts

### Step 2: Run Debris Cleanup (Dry Run)
```bash
python debris_cleanup.py --dry-run --verbose
```

**Expected output:**
```
Files Found: ~58
Total Size: ~8.4 MB

BREAKDOWN BY TYPE:
  Historical phase 1 run logs: 18 files, ~500 KB
  Data pipeline logs: 6 files, ~5.5 MB
  M2 training logs: 4 files, ~2 MB
  ... (see full report)
```

### Step 3: Review and Execute
```bash
# Review the dry-run output carefully
python debris_cleanup.py --dry-run

# If satisfied, execute
python debris_cleanup.py --execute --verbose
```

### Step 4: Verify
```bash
# Check remaining debris
python debris_cleanup.py --dry-run

# Expected: 0 files, 0 MB
```

---

## 4. Files Created

| File | Purpose |
|------|---------|
| `D:\Docs\SS\.gitignore` | Git ignore rules to prevent future debris |
| `D:\Docs\SS\debris_cleanup.py` | Debris cleanup utility with dry-run mode |
| `D:\Docs\SS\docs/hygiene/debris_audit_2026-09-08.md` | This audit report |

---

## 5. Usage Instructions

### Running the Cleanup Script

```powershell
# Dry run (default) — see what would be deleted
python debris_cleanup.py

# Explicit dry run with verbose output
python debris_cleanup.py --dry-run --verbose

# List all remove patterns
python debris_cleanup.py --list

# Actually delete (requires typing 'yes' to confirm)
python debris_cleanup.py --execute --verbose
```

### Cleanup Script Safety Features

1. **Dry Run by Default**: Never deletes anything without `--execute` flag
2. **Important File Protection**: Core docs, manifests, source code always kept
3. **Recent File Protection**: Logs < 7 days old are preserved
4. **Confirmation Prompt**: Must type "yes" to confirm deletion
5. **Detailed Reporting**: Shows file count, size, and breakdown by type

---

## 6. Maintenance Recommendations

### Regular Hygiene

1. **Add `.gitignore` to git**: `git add .gitignore && git commit -m "chore: add gitignore"`
2. **Run cleanup monthly**: `python debris_cleanup.py --dry-run`
3. **Update patterns as needed**: Add new debris patterns to `REMOVE_PATTERNS`

### Before Major Milestones

1. Run full cleanup: `python debris_cleanup.py --execute --verbose`
2. Verify no regressions: Check key logs are preserved
3. Update documentation if needed

### Corpus Management

Consider using **DVC** (Data Version Control) for large files:
- AVID corpus WAV files (~2.5 GB)
- OpenSinger extracted (~16 GB)
- Checkpoints (~500 MB)

DVC allows tracking these files without committing to git.

---

## 7. Appendix: Debris Patterns

### Remove Patterns Summary

```
Phase Logs:
  phase1_*.log, phase2_*.log, eval_v*.log

Analysis Logs:
  analyze_*.log

Verification Logs:
  verify_out*.log, m3_verify.log, preflight_v*.log

Adapter/Bio-Latent Logs:
  adapter_*.log, bio_latent_*.log, tune_e.log

M5.5 Verification:
  verify_m55_*_run.log

Training Logs:
  train_run.log, verify_run.log, side_run.log, train_r*.log

Data Pipeline:
  opensinger_*.log, data02_full.log, batch*.log, avid_*.log

Temp Files:
  *_batch.json, *_batch_*_done.json
```

---

**Report Generated:** 2026-09-08
**Next Review:** After cleanup execution
