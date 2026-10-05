# -*- coding: utf-8 -*-
"""analyze_real_syl_cuts: cut real CV syllables from the aligned acesinger
corpus (data02_out) + measure F0 / F1-F2-F3 per cut.

Material: data_pipeline/data02_out/{ann,real} — phone-level labels
(onset+final spans) over 48 kHz mono real singing clips.  This is the same
alignment family Stage-2 used (data02 labels), so no new SOFA run is needed.

Selection (deterministic, no hand-picking):
  * stop onset in {b,d,g} directly followed by bare final {a,i,u,e/o}
  * vowel span >= 0.18 s, onset span >= 0.03 s
  * previous phone is SP / AP / START (clean syllable boundary, no
    vowel->onset carryover)
  * per vowel: onset preference b > d > g (b matches the 字辨 renders),
    then the LONGEST vowel span; deterministic tie-break by utt id;
    each (singer, utt) used at most once across vowels.

Measurement:
  * F0: librosa pyin over the vowel span (median of voiced frames)
  * F1/F2/F3: the RQD-gate envelope-maxima picker (rq_rqd_v0.env_db +
    pick_formant_peaks, FORMANT_SEARCH bands) on the late-vowel window
    (40-85% of the vowel span), analysis copy resampled to 44100 Hz so the
    numbers are directly comparable with the committed rq_rqd_v0 baseline.

Known gap (reported honestly, not forced): the corpus has NO b+e and NO
b+i with a clean boundary -- e uses d onset, i uses d onset.

Writes:
  rq_gt_pair/real_syl/real_syl_{onset}{vowel}.wav   (native 48 kHz cuts)
  rq_gt_pair/real_syl/real_syl_manifest.json        (provenance + measures)
  analyze_real_syl_cuts_out.json                    (evidence JSON)

Run:  python -X utf8 analyze_real_syl_cuts.py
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

from identity_factory.provenance import sha16_file, sha16_obj  # noqa: E402
from rq_rqd_v0 import (  # noqa: E402  (registered RQD instrument)
    FORMANT_SEARCH, env_db, frame_spectra, pick_formant_peaks)

ANN_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "ann")
REAL_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "real")
OUTDIR = os.path.join(BASE, "rq_gt_pair", "real_syl")
OUT = os.path.join(BASE, "analyze_real_syl_cuts_out.json")

VOWELS = ["a", "i", "u", "e", "o"]
ONSET_PREF = ["b", "d", "g"]
OK_PREV = {"SP", "AP", "START"}
MIN_VOW_S = 0.18
MIN_ONS_S = 0.03
SR_ANALYSIS = 44100
PAD_S = 0.02          # guard pad at both cut edges
MEAS_WIN = (0.40, 0.85)  # late-vowel measurement window (fraction of vowel span)


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
    return y, sr


def write_wav(path, y, sr):
    peak = float(np.abs(y).max()) if y.size else 0.0
    if peak > 0.999:
        y = y / peak * 0.99
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def resample_linear(y, sr_from, sr_to):
    if sr_from == sr_to:
        return y.copy()
    n_out = int(round(y.size * sr_to / sr_from))
    x_old = np.linspace(0.0, 1.0, y.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    return np.interp(x_new, x_old, y).astype(np.float64)


def parse_label(label: str):
    toks = label.split()
    segs = []
    i = 0
    while i + 2 <= len(toks):
        try:
            t0 = float(toks[i]); t1 = float(toks[i + 1]); ph = toks[i + 2]
        except Exception:
            break
        segs.append((t0, t1, ph))
        i += 3
    return segs


def est_f0_pyin(y, sr):
    import librosa
    if y.size < int(0.05 * sr):
        return None
    try:
        f0, vflag, _ = librosa.pyin(
            y.astype(np.float32), fmin=60.0, fmax=800.0, sr=sr,
            frame_length=2048, center=True)
    except Exception:
        return None
    v = f0[vflag & np.isfinite(f0)]
    if v.size == 0:
        return None
    return float(np.median(v))


def measure_formants(y, sr, smooth_hz=50.0):
    """RQD-gate envelope-maxima formant picker (same instrument as rq_rqd_v0).

    smooth_hz=50.0 is the registered instrument verbatim.  smooth_hz=200 is a
    pre-declared sensitivity variant for high-F0 (harmonic-locked) tokens:
    still envelope maxima, heavier log-freq smoothing.
    """
    r = float(np.sqrt(np.mean(y ** 2))) if y.size else 0.0
    if r < 1e-9:
        return None
    y = y / r
    freqs, psd = frame_spectra(y, sr)
    db = env_db(freqs, psd, smooth_hz=smooth_hz)
    out = {}
    for name, (lo, hi) in FORMANT_SEARCH.items():
        out[name] = pick_formant_peaks(freqs, db, lo, hi)
    return out


def main() -> int:
    os.makedirs(OUTDIR, exist_ok=True)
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

    # deterministic selection: onset preference b > d > g, then longest vowel,
    # tie-break lexicographic utt; each utt used at most once
    chosen = {}
    used_utts = set()
    for v in VOWELS:
        pool = cand[v]
        if not pool:
            continue
        pool_sorted = sorted(
            pool, key=lambda c: (ONSET_PREF.index(c["onset"]),
                                 -c["vowel_dur"], c["utt"]))
        for c in pool_sorted:
            if c["utt"] not in used_utts:
                chosen[v] = c
                used_utts.add(c["utt"])
                break

    cuts = []
    for v in VOWELS:
        c = chosen.get(v)
        if c is None:
            cuts.append({"vowel": v, "error": "no candidate stop+final pair "
                                             "with clean boundary in corpus"})
            continue
        src = os.path.join(REAL_DIR, c["utt"] + ".wav")
        if not os.path.exists(src):
            cuts.append({"vowel": v, "error": f"missing wav {c['utt']}"})
            continue
        y, sr = read_wav(src)
        a0 = max(0.0, c["onset_t0"] - PAD_S)
        a1 = min(y.size / sr, c["vowel_t1"] + PAD_S)
        i0, i1 = int(a0 * sr), int(a1 * sr)
        seg = y[i0:i1].copy()
        wav_name = f"real_syl_{c['onset']}{v}.wav"
        wav_path = os.path.join(OUTDIR, wav_name)
        write_wav(wav_path, seg, sr)

        # F0 over the vowel span (cut-local time)
        v0c = c["vowel_t0"] - a0
        v1c = c["vowel_t1"] - a0
        vsr = sr
        vow_seg = seg[max(0, int(v0c * vsr)):int(v1c * vsr)]
        f0 = est_f0_pyin(vow_seg, vsr)

        # formants on the late-vowel window, resampled to 44100
        w0 = v0c + MEAS_WIN[0] * (v1c - v0c)
        w1 = v0c + MEAS_WIN[1] * (v1c - v0c)
        meas_seg = seg[max(0, int(w0 * sr)):int(w1 * sr)]
        meas44 = resample_linear(meas_seg, sr, SR_ANALYSIS)
        form = measure_formants(meas44, SR_ANALYSIS)
        form_s200 = measure_formants(meas44, SR_ANALYSIS, smooth_hz=200.0)
        harmonic_lock_risk = bool(f0 and math.isfinite(f0) and f0 > 300.0)

        cuts.append({
            "cut_id": f"real_{c['onset']}{v}",
            "vowel": v,
            "onset": c["onset"],
            "onset_note": ("b preferred for 字辨 comparability; this vowel has "
                           "no clean b+final boundary in the corpus"
                           if c["onset"] != "b" else "b onset (matches 字辨 renders)"),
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
            "harmonic_lock_note": ("F0 > 300 Hz: the 50 Hz-smoothed envelope "
                                   "can lock onto harmonics (registered "
                                   "instrument limitation, README 2026-10-05); "
                                   "formants_smooth200 is the pre-declared "
                                   "sensitivity variant"
                                   if harmonic_lock_risk else
                                   "F0 <= 300 Hz: registered instrument "
                                   "primary"),
            "formant_method": ("RQD envelope-maxima picker (rq_rqd_v0.env_db + "
                               "pick_formant_peaks, F1 200-1000 / F2 800-2500 / "
                               "F3 2000-3500), late-vowel window 40-85%, "
                               "resampled 44100"),
            "measure_window_frac": list(MEAS_WIN),
        })

    manifest = {
        "role": "real CV-syllable cut set (real-syllable @120 floor + "
                "TransitionModel-v2 dF2 comparison; README 2026-10-05 roadmap "
                "item 3; governed by docs/design/"
                "DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": "0e9ce1e",
        "source_corpus": "data_pipeline/data02_out (acesinger; phone-level "
                         "alignment ann + real 48 kHz mono wavs)",
        "selection_rule": ("stop onset {b,d,g} + bare final {a,i,u,e,o}, "
                           "vowel >= 0.18 s, prev SP/AP/START; onset preference "
                           "b > d > g; longest vowel; deterministic tie-break; "
                           "utt used once"),
        "known_gaps": [
            "no clean b+e or b+i boundary in the corpus: e and i cuts use d "
            "onset (alveolar stop); onset mismatch vs the b-onset 字辨 renders "
            "is recorded per cut",
            "single material family (acesinger corpus); the user clip "
            "(D:/Docs/output/prompt, word-level TextGrid) and OpenSinger bench "
            "clips were inventoried but not needed",
        ],
        "n_cuts": sum(1 for c in cuts if "error" not in c),
        "cuts": cuts,
        "instrument": {
            "f0": "librosa.pyin",
            "formants": "RQD envelope-maxima picker (same family as the "
                        "committed rq_rqd_v0 real/render comparison that "
                        "produced the 44% e-o F2 baseline)",
        },
    }
    man_path = os.path.join(OUTDIR, "real_syl_manifest.json")
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)

    payload = {
        "gate": "real CV-syllable cut set readiness (measurement only; "
                "directional, no human verdict)",
        "date": manifest["date"],
        "n_cuts": manifest["n_cuts"],
        "manifest": "rq_gt_pair/real_syl/real_syl_manifest.json",
        "cuts": [{k: c[k] for k in ("cut_id", "vowel", "onset", "f0_hz",
                                    "formants", "wav", "wav_sha16",
                                    "cut_dur_s") if k in c}
                 for c in cuts],
        "claim_bound": "directional machine comparison; n = "
                       f"{manifest['n_cuts']}",
        "PASS": manifest["n_cuts"] >= 5,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    for c in cuts:
        if "error" in c:
            print("MISS", c["vowel"], c["error"])
        else:
            fm = c["formants"]
            print(f"{c['cut_id']}: F0={c['f0_hz']} "
                  f"F1={fm['F1']['f_hz'] if fm['F1'] else None} "
                  f"F2={fm['F2']['f_hz'] if fm['F2'] else None} "
                  f"F3={fm['F3']['f_hz'] if fm['F3'] else None} "
                  f"({c['wav']})")
    print("manifest ->", man_path)
    return 0 if manifest["n_cuts"] >= 5 else 1


if __name__ == "__main__":
    raise SystemExit(main())
