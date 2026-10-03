# -*- coding: utf-8 -*-
"""polyu_calibrate_primitives: L2 anchors from PolyU initial tokens.

Audio is CALIBRATION EVIDENCE (Reference realization), not ground truth.
Token = /C/ + vowel + tone + speaker — measure the ONSET region only.

Writes:
  data_pipeline/polyu_initial/l2_anchors.json
  data_pipeline/polyu_initial/primitives_l2.json   (merged L1+L2)

Run:  python -X utf8 polyu_calibrate_primitives.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import librosa

from phoneme_primitive import (
    default_l1_inventory, build_primitive, p1_0_gates, DATA_LAYERS, PRINCIPLE,
)

AUD = os.path.join(BASE, "data_pipeline", "polyu_initial")
MANIFEST = os.path.join(AUD, "manifest.json")
OUT_ANCHOR = os.path.join(AUD, "l2_anchors.json")
OUT_PRIM = os.path.join(AUD, "primitives_l2.json")
SR = 22050


def measure_onset(y, sr):
    """Onset-region features (first ~80 ms after energy onset)."""
    if y.size < int(0.05 * sr):
        return {}
    # energy onset
    frame = int(0.01 * sr)
    rms = np.array([
        np.sqrt(np.mean(y[i:i + frame] ** 2) + 1e-12)
        for i in range(0, max(1, y.size - frame), frame)
    ])
    thr = 0.1 * (rms.max() + 1e-12)
    idx = int(np.argmax(rms > thr)) if (rms > thr).any() else 0
    t0 = idx * frame
    t1 = min(y.size, t0 + int(0.08 * sr))
    seg = y[t0:t1]
    if seg.size < 64:
        seg = y[: min(y.size, int(0.08 * sr))]
    # spectral centroid on onset
    n = min(seg.size, 2048)
    s = np.abs(np.fft.rfft(seg[:n] * np.hanning(n), n=4096))
    f = np.fft.rfftfreq(4096, 1.0 / sr)
    cent = float((f * s).sum() / max(s.sum(), 1e-12))
    # high-band ratio (frication / aspiration proxy)
    hi = float(s[(f >= 2000) & (f <= 8000)].sum() / max(s.sum(), 1e-12))
    lo = float(s[(f >= 0) & (f <= 1000)].sum() / max(s.sum(), 1e-12))
    # voicing proxy: autocorrelation peak in 50–400 Hz lag range on following
    # voiced stretch (if any)
    t2 = min(y.size, t1 + int(0.12 * sr))
    post = y[t1:t2]
    hnr = 0.0
    if post.size > 256:
        ac = np.correlate(post, post, mode="full")[post.size - 1:]
        ac = ac / (ac[0] + 1e-12)
        lag_lo, lag_hi = int(sr / 400), int(sr / 70)
        if lag_hi > lag_lo and lag_hi < ac.size:
            hnr = float(ac[lag_lo:lag_hi].max())
    return {
        "onset_t_ms": round(1000.0 * t0 / sr, 1),
        "onset_dur_ms": round(1000.0 * (t1 - t0) / sr, 1),
        "dur_ms": round(1000.0 * y.size / sr, 1),
        "rms": float(np.sqrt(np.mean(y ** 2))),
        "peak": float(np.abs(y).max()),
        "spec_centroid_hz": round(cent, 1),
        "high_band_ratio": round(hi, 4),
        "low_band_ratio": round(lo, 4),
        "voicing_ac_peak": round(hnr, 3),
    }


def main() -> int:
    man = json.load(open(MANIFEST, encoding="utf-8"))
    anchors = {}
    for item in man["items"]:
        letter = item["letter"]
        row = {"letter": letter, "ipa": item["ipa"], "token": item["token"],
               "jyutping": item["jyutping"], "speakers": {}}
        for gender, meta in item["files"].items():
            if not meta.get("ok") or not meta.get("file"):
                continue
            path = os.path.join(AUD, meta["file"])
            if not os.path.exists(path):
                continue
            y, sr = librosa.load(path, sr=SR, mono=True)
            feats = measure_onset(y, sr)
            feats["file"] = meta["file"]
            row["speakers"][gender] = feats
        # pooled bounds (male/female) → calibration ranges
        vals = list(row["speakers"].values())
        if vals:
            row["calibration"] = {
                # token is a full syllable (C+vowel+tone) — NOT consonant duration
                "syllable_dur_ms_typ": float(np.mean([v["dur_ms"] for v in vals])),
                "onset_window_ms": float(np.mean([v["onset_dur_ms"] for v in vals])),
                "centroid_hz_typ": float(np.mean([v["spec_centroid_hz"] for v in vals])),
                "centroid_hz_range": [
                    float(min(v["spec_centroid_hz"] for v in vals)),
                    float(max(v["spec_centroid_hz"] for v in vals)),
                ],
                "high_band_ratio_typ": float(np.mean([v["high_band_ratio"] for v in vals])),
                "voicing_ac_typ": float(np.mean([v["voicing_ac_peak"] for v in vals])),
            }
        anchors[letter] = row

    with open(OUT_ANCHOR, "w", encoding="utf-8") as f:
        json.dump({
            "role": DATA_LAYERS["L2_minimal_acoustic_anchors"],
            "principle": PRINCIPLE,
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": man.get("source"),
            "n": len(anchors),
            "anchors": anchors,
        }, f, indent=1, ensure_ascii=False)

    # Merge L2 into primitives (bounds only — do not overwrite L1 identity)
    prims = {}
    for raw in default_l1_inventory():
        letter = raw["primitive_id"]
        # map our inventory ids to PolyU letters
        # inventory uses b,p,d,t,g,k,gw,kw,z,c,s,f,h,m,n,ng,l,j,w + vowels
        # PolyU letters match those + zero
        if letter in anchors and anchors[letter].get("calibration"):
            cal = anchors[letter]["calibration"]
            raw = dict(raw)
            ac = dict(raw.get("acoustic", {}))
            # Do NOT copy syllable duration into consonant DurationModel.
            # Use L2 for spectral / onset anchors only.
            ac["burst_centroid_hz"] = cal["centroid_hz_typ"]
            ac["aspiration_ms_typ"] = (
                cal["onset_window_ms"]
                if raw.get("articulation", {}).get("release") == "aspirated"
                else ac.get("aspiration_ms_typ", 0.0)
            )
            ac["h1h2_db_typ"] = None
            ac["l2_source"] = "PolyU_Cantonese_initials"
            ac["l2_token"] = anchors[letter]["token"]
            ac["l2_centroid_range"] = cal["centroid_hz_range"]
            ac["l2_high_band_typ"] = cal["high_band_ratio_typ"]
            raw["acoustic"] = ac
            raw["reference"] = {
                "source": "PolyU_Cantonese_initials",
                "speaker": "M+F",
                "token": anchors[letter]["jyutping"],
                "note": "calibration evidence only; token is C+vowel+tone",
            }
        prim = build_primitive(raw)
        prims[letter] = {
            "primitive": prim.to_json_dict(),
            "identity_sha16": prim.sha16(),
            "P1_0": p1_0_gates(prim),
        }

    with open(OUT_PRIM, "w", encoding="utf-8") as f:
        json.dump({
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "layers": "L1 phonological + L2 PolyU anchors (bounds)",
            "corpus_required": False,
            "n": len(prims),
            "primitives": prims,
        }, f, indent=1, ensure_ascii=False)

    n_cal = sum(1 for a in anchors.values() if a.get("calibration"))
    print("anchors measured", n_cal, "/", len(anchors))
    for letter, row in list(anchors.items())[:8]:
        cal = row.get("calibration")
        if cal:
            print(letter, row["ipa"], "cent", cal["centroid_hz_typ"],
                  "range", cal["centroid_hz_range"], "hi", cal["high_band_ratio_typ"])
    n_p = sum(1 for v in prims.values() if v["P1_0"]["PASS"])
    print("primitives P1-0", n_p, "/", len(prims))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
