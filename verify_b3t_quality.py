# -*- coding: utf-8 -*-
"""verify_b3t_quality: objective acceptance for the B3T template renders
(2026-10-31). Checks, per sentence:
  1. loudness contour: rendered per-syllable vowel-window RMS vs the
     native template's contour (feedforward target) — residual <= 3 dB
  2. crackle: click-sample count (6x local-median spike detector) == 0
  3. burst visibility: each stop's burst window is a local RMS maximum
     (burst window > neighbouring closure window) so stops articulate
  4. pitch hygiene: speech-region sub-octave F0 frames == 0
Out: verify_b3t_quality_out.json
"""
from __future__ import annotations

import json
import os
import sys

import librosa
import numpy as np
from scipy.ndimage import median_filter

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "verify_b3t_quality_out.json")

SENTENCES = {
    "nei5hai6bin1go3": ("你係邊個",
                        [("你", 0.46, 0.86), ("係", 1.00, 1.42),
                         ("邊", 1.64, 1.90), ("個", 2.24, 2.52)]),
    "nei5hai2bin1dou6": ("你喺邊度",
                         [("你", 0.46, 0.86), ("係", 1.00, 1.42),
                          ("邊", 1.64, 1.90), ("度", 2.24, 2.60)]),
}
WINDOWS = {
    "nei5hai6bin1go3": [("closure-邊", 1.55, 1.60), ("burst-邊", 1.607, 1.625),
                        ("closure-個", 2.10, 2.16), ("burst-個", 2.175, 2.195)],
    "nei5hai2bin1dou6": [("closure-邊", 1.55, 1.60), ("burst-邊", 1.607, 1.625),
                         ("closure-度", 2.10, 2.16), ("burst-度", 2.175, 2.195)],
}


def main() -> int:
    templates = json.load(open(os.path.join(
        BASE, "sentence_templates.json"), encoding="utf-8"))
    results, fails = {}, []
    for slug, (hanzi, wins) in SENTENCES.items():
        y, sr = librosa.load(os.path.join(BASE, "b3t", "stim",
                                          f"B3T_{slug}.wav"),
                             sr=22050, mono=True)
        db = lambda x: 20 * np.log10(max(float(np.sqrt(
            np.mean(np.asarray(x) ** 2))), 1e-12))

        # 1. loudness contour
        en = np.array(templates[hanzi]["energy_t"])
        ro = np.array([db(y[int(a * sr):int(b * sr)]) for _, a, b in wins])
        to = np.array([db(en[int(a / 0.005):int(b / 0.005)].mean())
                       for _, a, b in wins])
        resid = (ro - ro[-1]) - (to - to[-1])
        contour_max = float(np.abs(resid).max())

        # 2. crackle
        d = np.abs(np.diff(y))
        loc = median_filter(np.abs(y), size=int(0.02 * sr))
        clicks = int(((d > 6.0 * np.maximum(loc[:-1], 1e-5))
                      & (d > 0.005)).sum())

        # 3. burst visibility
        burst_ok = []
        for name, a, b in WINDOWS[slug]:
            if name.startswith("burst"):
                clo = name.replace("burst", "closure")
                ca, cb = next((wa, wb) for wn, wa, wb in WINDOWS[slug]
                              if wn == clo)
                burst_ok.append(db(y[int(a * sr):int(b * sr)])
                                > db(y[int(ca * sr):int(cb * sr)]))

        # 4. pitch hygiene
        f0, _, _ = librosa.pyin(y, fmin=80, fmax=500, sr=sr,
                                frame_length=2048,
                                hop_length=int(0.005 * sr), center=False)
        f0 = np.asarray(f0)
        speech = (np.arange(f0.size) * 0.005 > 0.30)
        suboct = int(((f0 < 130) & speech & ~np.isnan(f0)).sum())

        ok = (contour_max <= 3.0 and clicks == 0 and all(burst_ok)
              and suboct == 0)
        results[slug] = {
            "hanzi": hanzi,
            "contour_residual_db": [round(float(x), 2) for x in resid],
            "contour_max_abs_db": round(contour_max, 2),
            "click_samples": clicks,
            "burst_above_closure": [bool(x) for x in burst_ok],
            "suboctave_frames": suboct,
            "verdict": "PASS" if ok else "FAIL",
        }
        if not ok:
            fails.append(slug)
        print(f"{hanzi}: contour_max {contour_max:.1f} dB, clicks {clicks}, "
              f"burst>closure {burst_ok}, suboct {suboct} -> "
              f"{'PASS' if ok else 'FAIL'}")

    out = {
        "stage": "B3T objective quality acceptance",
        "date": "2026-10-31",
        "results": results,
        "verdict": ("B3T_QUALITY_PASS" if not fails else
                    f"B3T_QUALITY_FAIL ({len(fails)} sentences)"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
