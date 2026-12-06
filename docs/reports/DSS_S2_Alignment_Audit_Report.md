# DSS S2 — Residual-Target Alignment Audit Report (Pre-M6.0-B Data Gate)

> **Date**: 2026-09-09 · **Scope**: S2 of the pre-GPU de-risk plan — verify that the 45,592 (real, DSS) pairs are genuinely aligned before M6.0-B trains on `residual = real − DSS`.
> **Method**: stratified sample (30 pairs per corpus, Opencpop + OpenSinger), per-pair metrics: duration delta, onset delta **after both-side leading-silence trim** (prescription semantics), f0 median-cents + contour-r (octave-guarded, jointly-voiced frames), voicing-overlap Jaccard, spectral-centroid sanity.
> **Result**: ✅ **Opencpop CLEARED (90% pass)** · ⚠ **OpenSinger CONDITIONAL (53% direct + 17% fixable by per-pair trim prescriptions → 67% usable; 30% true rejections)**. Aggregate usable pool ≈ 31k pairs — ample for M6.0-B. Two gate miscalibrations were found and fixed *by the audit itself* (env-correlation meaningless under loudness normalization; contour-r gate tightened to inversion-guard semantics).

---

## 1. Why This Audit Exists

M6.0-B trains on `residual = real − DSS`. If a pair is misaligned (time shift, pitch mismatch, duration truncation), the residual target is corrupted and the model learns garbage — and **no model-side test can detect it** (anti-shortcut tests catch model cheating, not data cheating). S2 is therefore the last data gate before GPU training.

## 2. Gate Evolution (three rounds, registered)

| Round | Gate set | Outcome | Lesson |
|:--|:--|:--|:--|
| v1 | incl. RMS-envelope correlation r > 0.6 | 0% pass | **Gate miscalibrated**: the v6 engine's CycleRMSNormalizer deliberately flattens loudness dynamics (A6) — envelope *shape* correlation is meaningless by design. Replaced by voicing-overlap Jaccard (phoneme-timing proxy, normalizer-immune). |
| v2 | + best-lag envelope correction | worse (spurious lags) | Lag search on normalizer-flattened envelopes locks onto false peaks. Reverted. |
| v3 (final) | duration <2% · onset <50 ms **after both-side trim** (trim prescription recorded) · f0 <50¢ · contour-r >0.85 (inversion guard) · voicing-Jaccard >0.6 | final numbers below | Onset offsets are a *constant leading-silence difference* — fixable by per-pair trim, not a rejection reason. |

## 3. Final Numbers (30 pairs per corpus)

| Corpus | Pass | Median f0 err | Median voicing-Jaccard | Verdict |
|:--|--:|--:|--:|:--|
| **Opencpop** | **90%** (27/30) | 32.4¢ | 0.862 | ✅ **CLEARED** |
| **OpenSinger** | 53% (16/30) direct; **+17% fixable** by applying the per-pair trim prescription (`trim_real_ms`/`trim_dss_ms` recorded per pair) → **67% usable** | 30.1¢ | 0.763 | ⚠ **CONDITIONAL** — ingestion must apply trims; 30% true rejections |
| **Pool for M6.0-B** | ≈ 3240×0.9 + 42352×~0.67 ≈ **31k pairs** | | | ample |

Failure decomposition (OpenSinger, 14 failing pairs): 5 timing-only (trim-fixable), 6 voicing collapse (Jaccard 0.25–0.47 — genuine misalignment), 4 f0 mismatch (36–86¢ — genuine). Opencpop's 3 failures: 2 contour-r marginal (0.85–0.90 band), 1 true f0 (88¢ on a low-voicing window).

## 4. Prescriptions for M6.0-B Ingestion

1. **Apply per-pair trim** from `s2_alignment_report.json` (`trim_real_ms` / `trim_dss_ms`) when building OpenSinger training pairs — converts ~17% of pairs to usable.
2. **Blacklist** `s2_alignment_blacklist.txt` (28% of the sample; regenerate the full-corpus blacklist when running the audit at scale).
3. **Run the audit at full scale** (45,592 pairs, ~hours CPU) before training; the 60-pair sample gives the gate verdict, the full run produces the final blacklist.

## 5. Registered Limitations

- 60-pair sample: binomial CI ≈ ±15% on pass rates — adequate for the 70% gate, not for per-singer conclusions.
- f0 comparison is tracker-based on both sides (no clean reference); the 16–32¢ medians include tracker noise on both signals.
- The tension↔CQ inversion-map caveat (re-verification ①) applies to the controls used in these renders and is unchanged.

## 6. Artifacts

`audit_s2_alignment.py` · `s2_alignment_report.json` (60 pairs, all metrics + trim prescriptions) · `s2_alignment_blacklist.txt` · `docs/reports/antisht_dryrun_astage_2026-09-09.json` (companion M6.0-08 dry-run).
