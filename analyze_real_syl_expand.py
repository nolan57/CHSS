# -*- coding: utf-8 -*-
"""analyze_real_syl_expand: EXPAND the real CV-syllable cut set from 5 to 20
cuts (4 per vowel {a,i,u,e,o}) for the n>=20-per-register syllable-level
matrix run (batch 2 of the G1-C syllable-level gate package).

Material / discipline: identical to batch 1 (analyze_real_syl_cuts.py) --
data_pipeline/data02_out (3240 acesinger clips, phone-level onset+final
labels, 48 kHz mono), stop onset {b,d,g} + bare final, vowel span >= 0.18 s,
onset span >= 0.03 s, previous phone SP/AP/START (clean boundary), each
(singer) utt used at most once across the whole set.

Expansion rule (deterministic, no hand-picking):
  * the 5 batch-1 cuts (real_ba/di/bu/de/bo) are REUSED as the rank-1 cut of
    each vowel (continuity; flagged batch1_reused, sha re-verified);
  * per vowel, 3 more cuts are taken from the remaining pool in the batch-1
    preference order (onset b > d > g, then longest vowel span, deterministic
    utt tie-break), skipping utts already used.

Per cut measured: pyin F0 (vowel span median), real F1/F2/F3 via the
registered RQD envelope-maxima picker (rq_rqd_v0) on the late-vowel window
(40-85%), plus the pre-declared smooth-200 sensitivity variant, harmonic-lock
flag (F0 > 300 Hz).

Honest gap (recorded per vowel, not forced): the corpus offers only ONE stop
onset per vowel with a clean boundary -- a/u/o admit b only, i/e admit d only
(census over all 3240 anns).  Onset diversity within a vowel is therefore 1;
this is a corpus property, not a selection choice.

Writes:
  rq_gt_pair/real_syl/real_syl_{onset}{v}_{k}.wav   (new 48 kHz cuts, k=2..4;
                                                     batch-1 names unchanged)
  rq_gt_pair/real_syl/real_syl_manifest_v2.json     (full 20-cut provenance)
  analyze_real_syl_expand_out.json                  (evidence JSON)

Run:  python -X utf8 analyze_real_syl_expand.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory.provenance import sha16_file  # noqa: E402
from analyze_real_syl_cuts import (  # noqa: E402  (batch-1 instruments, reused)
    ANN_DIR, MEAS_WIN, MIN_ONS_S, MIN_VOW_S, OK_PREV, ONSET_PREF, PAD_S,
    REAL_DIR, SR_ANALYSIS, VOWELS, est_f0_pyin, measure_formants, parse_label,
    read_wav, resample_linear, write_wav)

OUTDIR = os.path.join(BASE, "rq_gt_pair", "real_syl")
MANIFEST_V1 = os.path.join(OUTDIR, "real_syl_manifest.json")
MANIFEST_V2 = os.path.join(OUTDIR, "real_syl_manifest_v2.json")
OUT = os.path.join(BASE, "analyze_real_syl_expand_out.json")
HEAD = "4b904c4"
CUTS_PER_VOWEL = 4          # rank-1 = batch-1 reuse; ranks 2..4 new
GOVERNING_DR = ("docs/design/"
                "DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md")


def scan_candidates():
    files = sorted(f for f in os.listdir(ANN_DIR) if f.endswith(".json"))
    stops = set(ONSET_PREF)
    vows = set(VOWELS)
    cand = {v: [] for v in VOWELS}
    for fn in files:
        ann = json.load(open(os.path.join(ANN_DIR, fn), encoding="utf-8"))
        segs = parse_label(ann.get("label", ""))
        for j in range(len(segs) - 1):
            t0, t1, ph = segs[j]
            u0, u1, v = segs[j + 1]
            prev = segs[j - 1][2] if j > 0 else "START"
            if (ph in stops and v in vows and (u1 - u0) >= MIN_VOW_S
                    and (t1 - t0) >= MIN_ONS_S and prev in OK_PREV):
                cand[v].append({
                    "ann": fn, "utt": fn[:-5],
                    "onset": ph, "onset_t0": t0, "onset_t1": t1,
                    "vowel": v, "vowel_t0": u0, "vowel_t1": u1,
                    "vowel_dur": u1 - u0, "prev": prev,
                    "lyric": ann.get("transcription", ""),
                })
    return cand


def cut_and_measure(c, wav_name):
    src = os.path.join(REAL_DIR, c["utt"] + ".wav")
    if not os.path.exists(src):
        return {"vowel": c["vowel"], "error": f"missing wav {c['utt']}"}
    y, sr = read_wav(src)
    a0 = max(0.0, c["onset_t0"] - PAD_S)
    a1 = min(y.size / sr, c["vowel_t1"] + PAD_S)
    seg = y[int(a0 * sr):int(a1 * sr)].copy()
    wav_path = os.path.join(OUTDIR, wav_name)
    write_wav(wav_path, seg, sr)

    v0c = c["vowel_t0"] - a0
    v1c = c["vowel_t1"] - a0
    vow_seg = seg[max(0, int(v0c * sr)):int(v1c * sr)]
    f0 = est_f0_pyin(vow_seg, sr)

    w0 = v0c + MEAS_WIN[0] * (v1c - v0c)
    w1 = v0c + MEAS_WIN[1] * (v1c - v0c)
    meas44 = resample_linear(seg[int(w0 * sr):int(w1 * sr)], sr, SR_ANALYSIS)
    form = measure_formants(meas44, SR_ANALYSIS)
    form_s200 = measure_formants(meas44, SR_ANALYSIS, smooth_hz=200.0)
    harmonic_lock_risk = bool(f0 and math.isfinite(f0) and f0 > 300.0)

    return {
        "cut_id": f"real_{c['onset']}{c['vowel']}_{wav_name.rsplit('_', 1)[-1][:-4]}",
        "vowel": c["vowel"],
        "onset": c["onset"],
        "onset_note": ("only stop onset with a clean boundary before this "
                       "vowel in the corpus (census 2026-10-05); onset "
                       "diversity within vowel = 1"),
        "batch1_reused": False,
        "rank_within_vowel": None,
        "source_wav": os.path.relpath(src, BASE).replace("\\", "/"),
        "source_ann": os.path.relpath(
            os.path.join(ANN_DIR, c["ann"]), BASE).replace("\\", "/"),
        "lyric_context": c["lyric"],
        "prev_phone": c["prev"],
        "cut_times_src_s": [round(a0, 4), round(a1, 4)],
        "onset_span_src_s": [round(c["onset_t0"], 4), round(c["onset_t1"], 4)],
        "vowel_span_src_s": [round(c["vowel_t0"], 4), round(c["vowel_t1"], 4)],
        "vowel_dur_s": round(c["vowel_dur"], 4),
        "cut_dur_s": round(seg.size / sr, 4),
        "sr": sr,
        "wav": f"rq_gt_pair/real_syl/{wav_name}",
        "wav_sha16": sha16_file(wav_path),
        "f0_hz": round(f0, 2) if f0 and math.isfinite(f0) else None,
        "f0_method": "librosa.pyin median (vowel span)",
        "formants": form,
        "formants_smooth200": form_s200,
        "harmonic_lock_risk": harmonic_lock_risk,
        "harmonic_lock_note": ("F0 > 300 Hz: the 50 Hz-smoothed envelope can "
                               "lock onto harmonics (registered instrument "
                               "limitation); formants_smooth200 is the "
                               "pre-declared sensitivity variant"
                               if harmonic_lock_risk else
                               "F0 <= 300 Hz: registered instrument primary"),
        "formant_method": ("RQD envelope-maxima picker (rq_rqd_v0.env_db + "
                           "pick_formant_peaks, F1 200-1000 / F2 800-2500 / "
                           "F3 2000-3500), late-vowel window 40-85%, "
                           "resampled 44100"),
        "measure_window_frac": list(MEAS_WIN),
    }


def main() -> int:
    man1 = json.load(open(MANIFEST_V1, encoding="utf-8"))
    b1 = [c for c in man1["cuts"] if "error" not in c]
    assert len(b1) == 5, "batch-1 manifest must carry 5 good cuts"

    cand = scan_candidates()

    cuts = []
    used_utts = set()
    coverage = {}
    for v in VOWELS:
        # rank 1: batch-1 cut reused (sha re-verified against the file on disk)
        b1c = next(c for c in b1 if c["vowel"] == v)
        sha_now = sha16_file(os.path.join(BASE, b1c["wav"]))
        entry = dict(b1c)
        entry["batch1_reused"] = True
        entry["rank_within_vowel"] = 1
        entry["onset_note"] = (
            "batch-1 cut reused for continuity (7a19b36); only stop onset "
            "with a clean boundary before this vowel in the corpus"
            if b1c["onset"] != "b" else
            "batch-1 cut reused for continuity; b onset (matches 字辨 renders)")
        entry["sha_reverified"] = (sha_now == b1c["wav_sha16"])
        cuts.append(entry)
        used_utts.add(os.path.basename(b1c["source_wav"])[:-4])

        # ranks 2..CUTS_PER_VOWEL: batch-1 preference order over the remaining
        # pool (onset b > d > g, longest vowel, deterministic utt tie-break)
        pool = sorted(cand[v],
                      key=lambda c: (ONSET_PREF.index(c["onset"]),
                                     -c["vowel_dur"], c["utt"]))
        k = 1
        for c in pool:
            if k >= CUTS_PER_VOWEL:
                break
            if c["utt"] in used_utts:
                continue
            k += 1
            wav_name = f"real_syl_{c['onset']}{v}_{k}.wav"
            e = cut_and_measure(c, wav_name)
            if "error" in e:
                k -= 1
                continue
            e["rank_within_vowel"] = k
            e["cut_id"] = f"real_{c['onset']}{v}_{k}"
            cuts.append(e)
            used_utts.add(c["utt"])
        got = sum(1 for e in cuts if e["vowel"] == v)
        coverage[v] = {
            "n_cuts": got,
            "onsets": sorted({e["onset"] for e in cuts if e["vowel"] == v}),
            "pool_candidates": len(cand[v]),
            "pool_distinct_utts": len({c["utt"] for c in cand[v]}),
            "shortfall": max(0, CUTS_PER_VOWEL - got),
        }

    n_ok = sum(1 for e in cuts if "error" not in e)
    onset_gaps = []
    for v in VOWELS:
        ons = ",".join(coverage[v]["onsets"])
        onset_gaps.append(
            f"{v}: only '{ons}' onset(s) available with a clean boundary "
            f"(pool {coverage[v]['pool_distinct_utts']} utts)")
    manifest = {
        "role": "EXPANDED real CV-syllable cut set (20 cuts, 4 per vowel) for "
                "the n>=20-per-register syllable-level matrix run (batch 2); "
                "governed by " + GOVERNING_DR,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": HEAD,
        "batch1_block": "batch-1 5-cut set + manifest real_syl_manifest.json "
                        "(7a19b36) kept intact; its 5 cuts are reused here as "
                        "rank-1 per vowel",
        "source_corpus": man1["source_corpus"],
        "selection_rule": ("batch-1 cuts reused as rank 1; 3 more per vowel "
                           "from the remaining pool in the batch-1 preference "
                           "order (onset b > d > g, longest vowel span, "
                           "deterministic utt tie-break); utt used at most "
                           "once across the whole set; vowel >= 0.18 s, "
                           "onset >= 0.03 s, prev SP/AP/START"),
        "cuts_per_vowel_target": CUTS_PER_VOWEL,
        "coverage": coverage,
        "known_gaps": onset_gaps + [
            "onset diversity within a vowel is 1 by corpus property (a/u/o "
            "admit b only, i/e admit d only with a clean boundary); onset "
            "mismatch vs the b-onset 字辨 renders for i/e is carried over "
            "from batch 1 and recorded per cut",
        ],
        "n_cuts": n_ok,
        "cuts": cuts,
        "instrument": man1["instrument"],
    }
    with open(MANIFEST_V2, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)

    payload = {
        "gate": "expanded real CV-syllable cut set readiness (measurement "
                "only; directional, no human verdict)",
        "date": manifest["date"],
        "head": HEAD,
        "n_cuts": n_ok,
        "coverage": coverage,
        "manifest": "rq_gt_pair/real_syl/real_syl_manifest_v2.json",
        "cuts": [{k: e[k] for k in ("cut_id", "vowel", "onset", "f0_hz",
                                    "cut_dur_s", "batch1_reused", "wav",
                                    "wav_sha16") if k in e}
                 for e in cuts if "error" not in e],
        "claim_bound": f"directional machine measurement; n = {n_ok} cuts",
        "PASS": n_ok >= 15,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    for e in cuts:
        fm = e.get("formants") or {}
        print(f"{e['cut_id']}: v={e['vowel']} ons={e['onset']} "
              f"b1={e.get('batch1_reused')} F0={e.get('f0_hz')} "
              f"F1={fm.get('F1', {}) and fm['F1']['f_hz']} "
              f"F2={fm.get('F2', {}) and fm['F2']['f_hz']} "
              f"F3={fm.get('F3', {}) and fm['F3']['f_hz']}")
    for v in VOWELS:
        print("coverage", v, coverage[v])
    print("manifest ->", MANIFEST_V2)
    print("evidence ->", OUT)
    return 0 if n_ok >= 15 else 1


if __name__ == "__main__":
    raise SystemExit(main())
