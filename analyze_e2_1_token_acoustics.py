# -*- coding: utf-8 -*-
"""analyze_e2_1_token_acoustics.py -- acoustic audit of the E2-1 tokens.

Owner reading under test (2026-10-13, README decision log): "the core problem
is not wrong pronunciation but 'cannot hear clearly' -- render-chain SNR buries
the /da/-/di/ discriminating features, so listeners fall back to /di/."

DESCRIPTIVE AUDIT ONLY (audit-first precedent; no thresholds invented, no
PASS/FAIL -- group statistics + effect directions feed the E2-2 design focus).
Measurements are taken on the PRESENTED wavs (exactly what listener 001
heard: 16 kHz, RMS-matched, release-faded; sentinels excluded as degraded by
design; duplicate presentations deduplicated by file sha16).

Key discriminating prediction:
  symmetric-noise hypothesis  -> dss_da_third tokens ~= dss_di_third tokens on
                                 every noise metric (noise alone cannot explain
                                 the x_da/x_di accuracy asymmetry)
  asymmetric degradation      -> dss_da_third systematically noisier/weaker
                                 than dss_di_third (supports the owner reading)

Metrics (numpy-only, robust):
  hnr_db      harmonic-to-noise ratio (autocorrelation at pitch lag, voiced
              frames, per-token median)
  flatness    spectral flatness (geometric/arithmetic mean of power spectrum,
              voiced frames, median) -- higher = more noise-like
  hf_ratio    energy share 4-8 kHz of total 0-8 kHz energy (hiss/radiation
              band) -- presentation band-limited, both arms identical chain

Run: python -X utf8 analyze_e2_1_token_acoustics.py
Evidence: analyze_e2_1_token_acoustics_out.json
"""
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(BASE, "rq_gt_pair", "e2_1")
KEYS_PATH = os.path.join(PKG, "e2_1_keys", "e2_1_keys.json")
OUT = os.path.join(BASE, "analyze_e2_1_token_acoustics_out.json")

SR = 16000
WIN, HOP = 512, 160
F0_LO, F0_HI = 60.0, 400.0


def read_wav16(path):
    import wave
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return raw.astype(np.float64) / 32768.0, sr


def frames(y):
    n = 1 + max(0, (len(y) - WIN) // HOP)
    idx = np.arange(WIN)[None, :] + HOP * np.arange(n)[:, None]
    return y[idx]


def token_metrics(path):
    y, sr = read_wav16(path)
    assert sr == SR, sr
    fr = frames(y)
    # remove DC per frame
    fr = fr - fr.mean(axis=1, keepdims=True)
    win = np.hanning(WIN)
    e = np.sqrt(np.mean(fr ** 2, axis=1))
    # voiced gate: RMS above token's 25th percentile *and* above -35 dBFS
    thr = max(np.percentile(e, 25), 10 ** (-35 / 20))
    voiced = (e > thr) & (e > 0)
    spec = np.abs(np.fft.rfft(fr * win, axis=1)) ** 2
    freqs = np.fft.rfftfreq(WIN, 1.0 / SR)
    # --- HNR: normalized autocorrelation at the pitch lag -------------
    lag_lo = int(np.floor(SR / F0_HI))
    lag_hi = int(np.ceil(SR / F0_LO))
    ac = np.empty(len(fr))
    ac[:] = np.nan
    ac0 = np.sum(fr ** 2, axis=1)
    for lag in range(lag_lo, min(lag_hi, WIN - 1)):
        r = np.sum(fr[:, lag:] * fr[:, :-lag], axis=1) / np.maximum(
            ac0, 1e-18)
        ac = np.where(np.isnan(ac) | (r > ac), r, ac)
    r = np.clip(np.nan_to_num(ac, nan=0.0), 0.0, 0.999999)
    hnr = 10.0 * np.log10(np.maximum(r ** 2, 1e-12)
                          / np.maximum(1.0 - r ** 2, 1e-12))
    # --- spectral flatness (voiced frames) ---------------------------
    p = spec[voiced] + 1e-18
    flat = np.exp(np.mean(np.log(p), axis=1)) / np.mean(p, axis=1)
    # --- HF (4-8 kHz) energy share over the whole token --------------
    hf = float(np.sum(spec[:, (freqs >= 4000) & (freqs <= 8000)])
               / max(np.sum(spec[:, freqs <= 8000]), 1e-18))
    return {
        "duration_s": round(len(y) / SR, 3),
        "hnr_db_median": round(float(np.median(hnr[voiced])), 2),
        "flatness_median": round(float(np.median(flat)), 4),
        "hf_ratio": round(hf, 4),
        "voiced_frames": int(voiced.sum()),
    }


def main():
    keys = json.load(open(KEYS_PATH, encoding="utf-8"))
    # ---- group unique (dedup by sha16) tokens, sentinels excluded ----
    groups = {}          # group -> {sha: (label, wav)}

    def add(group, sha, label, wav):
        groups.setdefault(group, {})[sha] = (label, wav)

    for t in keys["trials"]:
        if t["block"] == "R":
            if t["sentinel"]:
                continue            # degraded by design -- excluded
            for a in t["files"].values():
                if a["role"] == "anchor":
                    add("nat_da", a["sha16"], "natural /da/ cut", a["wav"])
                elif a["role"] == "dss":
                    add("dss_da_anchor", a["sha16"],
                        "DSS /da/ identity build (A-span)", a["wav"])
        else:
            for a in t["files"].values():
                if a["role"] == "anchor_di":
                    add("nat_di", a["sha16"], "natural /di/ cut", a["wav"])
                elif a["role"] == "anchor_da":
                    add("nat_da", a["sha16"], "natural /da/ cut", a["wav"])
                elif a["role"] == "x_token":
                    g = ("dss_da_third" if t["direction"] == "x_da"
                         else "dss_di_third")
                    add(g, a["sha16"],
                        f"X build on third span ({t['direction']})",
                        a["wav"])
    # ---- dedup findings: expected unique spans vs actual unique audio ---
    # (duplicate CONTENT under distinct song IDs -- cf. X3's 295 duplicate
    # word-seq groups -- silently shrinks the effective stimulus base)
    x_inventory = {}
    for t in keys["trials"]:
        if t["block"] != "X":
            continue
        for a in t["files"].values():
            if a.get("role") == "x_token":
                x_inventory.setdefault(t["direction"], {}) \
                            .setdefault(a["sha16"], set()).add(t["pair"])
    dedup_findings = {}
    for d, m in x_inventory.items():
        expected = len({t["pair"] for t in keys["trials"]
                        if t["block"] == "X" and t["direction"] == d})
        dupes = {s[:12]: sorted(p) for s, p in m.items() if len(p) > 1}
        dedup_findings[d] = {
            "expected_unique_spans": expected,
            "actual_unique_sha16": len(m),
            "sha16_to_pairs": {s[:12]: sorted(p) for s, p in m.items()},
            "duplicate_content_sha16": dupes,
            "limitation": ("IDENTICAL X content across %d pairs -- effective "
                           "stimulus base smaller than the trial count "
                           "suggests" % max((len(p) for p in dupes.values()),
                                            default=0))
            if dupes else "no duplicate content"}

    order = ["nat_da", "nat_di", "dss_da_anchor", "dss_da_third",
             "dss_di_third"]
    metrics = {}
    for g in order:
        metrics[g] = {}
        for sha, (label, wav) in sorted(groups.get(g, {}).items()):
            m = token_metrics(os.path.join(PKG, wav))
            m["label"] = label
            metrics[g][sha] = m

    def stats(rows, key):
        v = np.array([r[key] for r in rows], dtype=float)
        return {"n": len(v), "median": round(float(np.median(v)), 4),
                "q1": round(float(np.percentile(v, 25)), 4),
                "q3": round(float(np.percentile(v, 75)), 4)}

    stat_block = {}
    for g in order:
        rows = list(metrics[g].values())
        stat_block[g] = {k: stats(rows, k)
                         for k in ("hnr_db_median", "flatness_median",
                                   "hf_ratio")}

    # ---- the discriminating comparison --------------------------------
    def med(g, k):
        return stat_block[g][k]["median"]

    comparisons = {
        "KEY_dss_da_third_vs_dss_di_third": {
            "hnr_db_delta": round(med("dss_da_third", "hnr_db_median")
                                  - med("dss_di_third", "hnr_db_median"), 3),
            "flatness_delta": round(med("dss_da_third", "flatness_median")
                                    - med("dss_di_third", "flatness_median"),
                                    4),
            "hf_ratio_delta": round(med("dss_da_third", "hf_ratio")
                                    - med("dss_di_third", "hf_ratio"), 4),
            "reading": "negative HNR delta / positive flatness-hf deltas = "
                       "/da/ third-span builds noisier than /di/ third-span "
                       "builds (supports asymmetric degradation); ~0 = noise "
                       "is symmetric across arms and cannot explain the "
                       "x_da/x_di accuracy asymmetry. "
                       "CAVEAT: rests on 4 vs 2 unique tokens (see "
                       "dedup_findings) -- directional only, and the hf_ratio "
                       "delta sign is REVERSED, so no consistent "
                       "/da/-specific noise deficit is established",
        },
        "nat_da_vs_nat_di": {
            "hnr_db_delta": round(med("nat_da", "hnr_db_median")
                                  - med("nat_di", "hnr_db_median"), 3),
            "flatness_delta": round(med("nat_da", "flatness_median")
                                    - med("nat_di", "flatness_median"), 4),
            "hf_ratio_delta": round(med("nat_da", "hf_ratio")
                                    - med("nat_di", "hf_ratio"), 4),
            "reading": "content asymmetry present in NATURAL tokens too? "
                       "(control for the DSS-vs-natural delta)",
        },
        "dss_vs_nat_within_da": {
            "hnr_db_delta_anchor_builds":
                round(med("dss_da_anchor", "hnr_db_median")
                      - med("nat_da", "hnr_db_median"), 3),
            "hnr_db_delta_third_builds":
                round(med("dss_da_third", "hnr_db_median")
                      - med("nat_da", "hnr_db_median"), 3),
            "reading": "render-vs-natural noise delta within /da/",
        },
    }

    out = {
        "audit": "E2-1 token acoustics (descriptive; no thresholds, no "
                 "PASS/FAIL -- audit-first, feeds E2-2 design focus)",
        "date": datetime.now(timezone.utc).isoformat(),
        "question_under_test": "owner reading 2026-10-13: render-chain SNR "
                               "buries /da/ discriminating features "
                               "('cannot hear clearly', not 'wrong "
                               "pronunciation')",
        "source": "presented wavs (16 kHz / RMS-matched / release-faded, "
                  "exactly as heard); sentinels excluded; dedup by sha16",
        "metrics": {"hnr_db": "autocorr-at-pitch-lag harmonic-to-noise, "
                               "voiced-frame median",
                    "flatness": "spectral flatness (geo/arith), voiced "
                                "median; higher = more noise-like",
                    "hf_ratio": "4-8 kHz energy share of 0-8 kHz"},
        "groups": metrics,
        "stats": stat_block,
        "dedup_findings": dedup_findings,
        "comparisons": comparisons,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("group stats (hnr_db / flatness / hf_ratio medians):")
    for g in order:
        s = stat_block[g]
        print(f"  {g:16s} n={s['hnr_db_median']['n']}  "
              f"hnr={s['hnr_db_median']['median']:6.2f}  "
              f"flat={s['flatness_median']['median']:.4f}  "
              f"hf={s['hf_ratio']['median']:.4f}")
    k = comparisons["KEY_dss_da_third_vs_dss_di_third"]
    print("KEY delta (da_third - di_third):", k["hnr_db_delta"],
          "hnr |", k["flatness_delta"], "flat |", k["hf_ratio_delta"], "hf")
    for d, f in dedup_findings.items():
        print(f"dedup {d}: {f['actual_unique_sha16']}/"
              f"{f['expected_unique_spans']} unique |",
              "dupes:", f["duplicate_content_sha16"] or "-")
    return 0


if __name__ == "__main__":
    sys.exit(main())
