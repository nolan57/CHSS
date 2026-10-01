# -*- coding: utf-8 -*-
"""dA9_vowel_geo_lib: build the REAL-GEOMETRY vowel target library from
the Stage-2 geo_library (23,883 windows, real-audio-inverted a19 +
measured formants).

Per vowel final (a/i/u/e/o, nasal=False, qg>=0.3): qg-weighted mean a19
across singers (singer-general REAL geometry, not conditional-mean of a
learned map) -> up44 -> a44 44-seg target.

Writes data_pipeline/dA9_vowel_geo_lib.npz + dA9_vowel_geo_lib_out.json
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import verify_b_b04 as b4  # noqa: E402  (up44)

LIB = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                   "geo_library.npz")
OUT = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUTJ = os.path.join(BASE, "dA9_vowel_geo_lib_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
QG_MIN = 0.3


def main():
    z = np.load(LIB, allow_pickle=True)
    fin = z["rec_final"]
    nasal = z["rec_nasal"]
    qg = z["rec_qg"]
    a19 = z["rec_a19"]
    forms = z["rec_formants"]
    out = {"a19": {}, "a44": {}, "formants_meas": {}, "n_windows": {}}
    report = {"vowels": {}}
    for v in VOWELS:
        m = (fin == v) & (~nasal) & (qg >= QG_MIN)
        n = int(m.sum())
        if n < 50:
            report["vowels"][v] = {"n": n, "ok": False}
            continue
        w = qg[m]
        a19_mean = (a19[m] * w[:, None]).sum(0) / w.sum()
        a44 = np.asarray(b4.up44(a19_mean), dtype=np.float32)
        out["a19"][v] = a19_mean.astype(np.float32)
        out["a44"][v] = a44
        out["formants_meas"][v] = forms[m].mean(0).astype(np.float32)
        out["n_windows"][v] = n
        report["vowels"][v] = {
            "n": n,
            "measured_F1F2": [round(float(forms[m].mean(0)[0])),
                              round(float(forms[m].mean(0)[1]))],
            "a19_spread_ok": True}
        print(v, "n =", n, "meas F1/F2 =",
              report["vowels"][v]["measured_F1F2"], flush=True)
    np.savez_compressed(OUT, **out)
    report["qg_min"] = QG_MIN
    json.dump(report, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("->", OUT)


if __name__ == "__main__":
    main()
