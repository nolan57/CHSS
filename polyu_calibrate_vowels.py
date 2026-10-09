# -*- coding: utf-8 -*-
"""polyu_calibrate_vowels: PolyU vowel measurements -> yue identity registry L2.

Nucleus mid-50% of each syllable token → LPC formants + soft centroid.
Decision D-YUE-01: these measurements ARE the normative identity authority
for the yue profile (registry prototype = median across M/F speakers);
the geo-lib anchors remain the frozen zh identity only.

Writes:
  data_pipeline/polyu_vowel/l2_anchors.json
  data_pipeline/polyu_vowel/primitives_vowel_l2.json

Run:  python -X utf8 polyu_calibrate_vowels.py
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
from rq_track_a_f1_120 import lpc_formants as _lpc_unused  # noqa: F401  # keep import graph warm

AUD = os.path.join(BASE, "data_pipeline", "polyu_vowel")
MANIFEST = os.path.join(AUD, "manifest.json")
OUT_ANCHOR = os.path.join(AUD, "l2_anchors.json")
OUT_PRIM = os.path.join(AUD, "primitives_vowel_l2.json")
SR = 16000


def levinson(r, order):
    a = np.zeros(order + 1)
    a[0] = 1.0
    e = float(r[0])
    if e <= 0:
        return a
    for i in range(1, order + 1):
        acc = float(r[i] + np.dot(a[1:i], r[i - 1:0:-1]))
        k = -acc / max(e, 1e-18)
        prev = a.copy()
        a[i] = k
        for j in range(1, i):
            a[j] = prev[j] + k * prev[i - j]
        e = e * (1.0 - k * k)
        if e <= 0:
            break
    return a


def lpc_formants(y, sr, order=16, n_form=3):
    if y.size < int(0.05 * sr):
        return [float("nan")] * n_form
    fr = y.copy()
    fr = np.append(fr[0], fr[1:] - 0.97 * fr[:-1]) * np.hanning(len(fr))
    r = np.correlate(fr, fr, mode="full")[len(fr) - 1:len(fr) + order + 1]
    if r[0] <= 0:
        return [float("nan")] * n_form
    a = levinson(r, order)
    forms = []
    for rt in np.roots(a):
        if abs(rt) < 1e-9 or np.imag(rt) <= 0:
            continue
        freq = math.atan2(np.imag(rt), np.real(rt)) * sr / (2.0 * math.pi)
        bw = -math.log(abs(rt) + 1e-12) * sr / math.pi
        if bw < 500.0 and 150.0 < freq < 4000.0:
            forms.append((float(freq), float(bw)))
    forms.sort()
    out = [f for f, _ in forms[:n_form]]
    while len(out) < n_form:
        out.append(float("nan"))
    return out


def soft_centroid(y, sr, lo, hi, tau=0.15):
    nfft = 16384
    spec = np.abs(np.fft.rfft(y * np.hanning(y.size), n=nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (freqs >= lo) & (freqs <= hi)
    if not m.any():
        return float("nan")
    w = np.exp(np.log(spec[m] + 1e-18) / tau)
    return float((freqs[m] * w).sum() / w.sum())


def measure_nucleus(y, sr):
    n = y.size
    if n < int(0.08 * sr):
        return {}
    a = int(0.25 * n)
    b = int(0.75 * n)
    seg = y[a:b]
    forms = lpc_formants(seg, sr)
    s1 = soft_centroid(seg, sr, 250, 800)
    s2 = soft_centroid(seg, sr, 900, 2200)
    # spectral centroid
    nfft = 4096
    s = np.abs(np.fft.rfft(seg[: min(seg.size, nfft)] *
                           np.hanning(min(seg.size, nfft)), n=nfft))
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    cent = float((f * s).sum() / max(s.sum(), 1e-12))
    return {
        "dur_ms": round(1000.0 * n / sr, 1),
        "lpc_F1": forms[0], "lpc_F2": forms[1], "lpc_F3": forms[2],
        "soft_F1": s1, "soft_F2": s2,
        "spec_centroid_hz": round(cent, 1),
        "rms": float(np.sqrt(np.mean(y ** 2))),
    }


def main() -> int:
    man = json.load(open(MANIFEST, encoding="utf-8"))
    anchors = {}
    for item in man["items"]:
        letter = item["letter"]
        row = {
            "letter": letter, "ipa": item["ipa"], "token": item["token"],
            "jyutping": item["jyutping"], "inventory_id": item.get("inventory_id"),
            "speakers": {},
        }
        for gender, meta in item["files"].items():
            if not meta.get("ok") or not meta.get("file"):
                continue
            path = os.path.join(AUD, meta["file"])
            if not os.path.exists(path):
                continue
            y, sr = librosa.load(path, sr=SR, mono=True)
            feats = measure_nucleus(y, sr)
            feats["file"] = meta["file"]
            row["speakers"][gender] = feats
        vals = [v for v in row["speakers"].values() if v.get("lpc_F1")]
        if vals:
            def mean_key(k):
                xs = [v[k] for v in vals if math.isfinite(v.get(k, float("nan")))]
                return float(np.mean(xs)) if xs else None

            row["calibration"] = {
                "F1_typ": mean_key("lpc_F1"),
                "F2_typ": mean_key("lpc_F2"),
                "F3_typ": mean_key("lpc_F3"),
                "F1_range": _range(vals, "lpc_F1"),
                "F2_range": _range(vals, "lpc_F2"),
                "soft_F1_typ": mean_key("soft_F1"),
                "soft_F2_typ": mean_key("soft_F2"),
                "centroid_hz_typ": mean_key("spec_centroid_hz"),
            }
        anchors[letter] = row

    with open(OUT_ANCHOR, "w", encoding="utf-8") as f:
        json.dump({
            "role": DATA_LAYERS["L2_minimal_acoustic_anchors"],
            "principle": PRINCIPLE,
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": man.get("source"),
            "identity_authority": "polyu_clc_reference_yue_v1 (D-YUE-01)",
            "n": len(anchors),
            "anchors": anchors,
        }, f, indent=1, ensure_ascii=False)

    # Merge L2 formant ranges into matching vowel primitives (bounds only)
    prims = {}
    for raw in default_l1_inventory():
        letter = raw["primitive_id"]
        # map inventory id → PolyU letter for our five + new
        inv_to_polyu = {
            "a": "aa", "i": "i", "u": "u", "e": "e", "o": "o",
            "oe": "oe", "yu": "yu",
        }
        polyu = inv_to_polyu.get(letter)
        if polyu and polyu in anchors and anchors[polyu].get("calibration"):
            cal = anchors[polyu]["calibration"]
            raw = dict(raw)
            ac = dict(raw.get("acoustic", {}))
            # Inventory anchors already come from the yue registry (this
            # file's measurements, D-YUE-01). Attach L2 ranges / provenance
            # alongside; zh legacy anchors are reachable via resolve("zh", ..).
            ac["l2_source"] = "PolyU_Cantonese_vowels"
            ac["l2_token"] = anchors[polyu]["jyutping"]
            ac["l2_F1_typ"] = cal["F1_typ"]
            ac["l2_F2_typ"] = cal["F2_typ"]
            ac["l2_F1_range"] = cal["F1_range"]
            ac["l2_F2_range"] = cal["F2_range"]
            raw["acoustic"] = ac
            raw["reference"] = {
                "source": "PolyU_Cantonese_vowels",
                "speaker": "M+F",
                "token": anchors[polyu]["jyutping"],
                "note": "normative yue prototype source (D-YUE-01); zh stays geo-lib",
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
            "layers": "L1 phonological + L2 PolyU vowel nucleus anchors",
            "corpus_required": False,
            "identity_authority": "polyu_clc_reference_yue_v1 (D-YUE-01)",
            "n": len(prims),
            "primitives": prims,
        }, f, indent=1, ensure_ascii=False)

    n_cal = sum(1 for a in anchors.values() if a.get("calibration"))
    print("anchors", n_cal, "/", len(anchors))
    for letter, row in anchors.items():
        cal = row.get("calibration")
        if cal:
            print(letter, row["ipa"],
                  "F1", round(cal["F1_typ"] or 0, 1),
                  "F2", round(cal["F2_typ"] or 0, 1),
                  "rangeF1", cal["F1_range"])
    return 0


def _range(vals, key):
    xs = [v[key] for v in vals if math.isfinite(v.get(key, float("nan")))]
    if not xs:
        return None
    return [float(min(xs)), float(max(xs))]


if __name__ == "__main__":
    raise SystemExit(main())
