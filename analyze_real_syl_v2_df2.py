# -*- coding: utf-8 -*-
"""analyze_real_syl_v2_df2: real CV-syllable formants vs TransitionModel-v2
predictions vs the linear-blend-era render package (directional, n=5).

Executes README 2026-10-05 roadmap item 3 ("real-CV-syllable @120 floor
measurement + TransitionModel-v2 dF2 comparison"), governed by
docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md.

For each real CV cut (analyze_real_syl_cuts.py manifest):
  (a) real measured F1/F2/F3  — RQD envelope-maxima picker (primary) +
      pre-declared smooth-200 sensitivity variant for harmonic-locked tokens
  (b) TransitionModel-v2 prediction — plan_cv(onset, registered PCF-1 vowel
      geometry + formants_meas, f0 = cut's measured F0); the vowel-endpoint
      prediction is endpoint_identity["B"]["endpoint_measured"] (solver-
      derived through the runtime KL waveguide, same instrument as EP-11)
  (c) d_id(identity_set, scales 200/300/400) between the v2-predicted vowel
      endpoint and the REAL measured formants
  (d) e-o F2 separation: real cuts vs the 字辨 render package (syl_e/syl_o
      measured with the SAME picker, both registers) vs the v2 predictions;
      the committed c3_re baseline (gap_real 807.5 / render 355.3, ratio
      0.44, rq_g1c_c3new_prod_rerender_out.json) is carried as reference.

Directional finding (computed, not asserted):
  v2_prediction_closer_to_real = mean d_id(v2 endpoint, real)
                                 < mean d_id(render nucleus, real)
  claim_bound: directional, n = 5 cuts, single material family.

Run:  python -X utf8 analyze_real_syl_v2_df2.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dynamic_coarticulation.transition_model import TransitionModel  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402
from rq_rqd_v0 import (  # noqa: E402  (registered RQD instrument)
    FORMANT_SEARCH, env_db, frame_spectra, pick_formant_peaks)

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
MANIFEST = os.path.join(BASE, "rq_gt_pair", "real_syl",
                        "real_syl_manifest.json")
SYLDIR = os.path.join(BASE, "rq_gt_pair", "c3syl")
BASELINE = os.path.join(BASE, "rq_g1c_c3new_prod_rerender_out.json")
OUT = os.path.join(BASE, "analyze_real_syl_v2_df2_out.json")
D_ID_SCALES = (200.0, 300.0, 400.0)  # EP-11 identity-distance scales
SR = 44100
# render nucleus measurement window: the 字辨 build places a vow_ms=150 ms
# vowel at the end of each syllable; measure the last 140 ms minus a 10 ms
# trailing guard -> [dur-0.150+0.020, dur-0.010]
REN_WIN_OFF = (0.020, 0.010)
VOW_MS = 150.0


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
    return y, sr


def ftrip(d):
    if not d:
        return None
    vals = [d[k]["f_hz"] if d.get(k) else None for k in ("F1", "F2", "F3")]
    return vals if all(v is not None for v in vals) else None


def measure(y, sr, smooth_hz=50.0):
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


def did(a, b):
    if a is None or b is None:
        return None
    return round(float(d_id(list(map(float, a)), list(map(float, b)),
                            D_ID_SCALES)), 4)


def main() -> int:
    man = json.load(open(MANIFEST, encoding="utf-8"))
    pcf = json.load(open(PCF1, encoding="utf-8"))
    model = TransitionModel()  # v2 geometry_derived default
    baseline = None
    if os.path.exists(BASELINE):
        baseline = json.load(open(BASELINE, encoding="utf-8"))[
            "eo_f2_separation"]

    # --- render-package nucleus formants (same picker, both registers) ----
    rend = {}
    for reg in ("120", "385"):
        for v in ("a", "i", "u", "e", "o"):
            p = os.path.join(SYLDIR, f"syl_{v}_{reg}.wav")
            if not os.path.exists(p):
                continue
            y, sr = read_wav(p)
            dur = y.size / sr
            w0 = dur - VOW_MS / 1000.0 + REN_WIN_OFF[0]
            w1 = dur - REN_WIN_OFF[1]
            seg = y[int(w0 * sr):int(w1 * sr)]
            rend[(v, reg)] = {
                "formants": ftrip(measure(seg, sr)),
                "formants_smooth200": ftrip(measure(seg, sr, 200.0)),
                "window_s": [round(w0, 4), round(w1, 4)],
                "wav": f"rq_gt_pair/c3syl/syl_{v}_{reg}.wav",
            }

    # --- v2 predictions + comparisons per cut -----------------------------
    rows = []
    d_v2, d_ren385, d_ren120 = [], [], []
    d_v2_s, d_ren385_s = [], []
    real_f2, v2_f2, ren_f2, ren_f2_120 = {}, {}, {}, {}
    for c in man["cuts"]:
        if "error" in c:
            rows.append({"cut_id": c.get("cut_id", "?"), "vowel": c["vowel"],
                         "error": c["error"]})
            continue
        v = c["vowel"]
        comp = pcf["components"][v]
        geom = [float(x) for x in comp["geometry"]["a44_cm2"]]
        fm = comp["acoustic_signature"]["formants_meas_hz"]
        fm_v = (float(fm["F1"]), float(fm["F2"]), float(fm["F3"]))
        f0 = float(c["f0_hz"]) if c.get("f0_hz") else 120.0
        tr = model.plan_cv(v, geom, fm_v, f0_hz=f0,
                           consonant=c["onset"], transition_ms=60.0)
        v2_end = tr.endpoint_identity["B"]["endpoint_measured"]
        real_p = ftrip(c["formants"])
        real_s = ftrip(c["formants_smooth200"])
        r385 = rend.get((v, "385"), {}).get("formants")
        r120 = rend.get((v, "120"), {}).get("formants")
        row = {
            "cut_id": c["cut_id"],
            "vowel": v,
            "onset": c["onset"],
            "f0_hz": c["f0_hz"],
            "harmonic_lock_risk": c.get("harmonic_lock_risk"),
            "real_formants_hz": real_p,
            "real_formants_smooth200_hz": real_s,
            "registered_formants_meas_hz": [round(x, 1) for x in fm_v],
            "v2_endpoint_prediction_hz": ([round(x, 1) for x in v2_end]
                                          if v2_end else None),
            "render_nucleus_385_hz": r385,
            "render_nucleus_120_hz": r120,
            "d_id_v2_vs_real": did(v2_end, real_p),
            "d_id_v2_vs_real_smooth200": did(v2_end, real_s),
            "d_id_v2_vs_registered": did(v2_end, list(fm_v)),
            "d_id_render385_vs_real": did(r385, real_p),
            "d_id_render120_vs_real": did(r120, real_p),
        }
        rows.append(row)
        if v2_end and real_p:
            d_v2.append(row["d_id_v2_vs_real"])
        if v2_end and real_s:
            d_v2_s.append(row["d_id_v2_vs_real_smooth200"])
        if r385 and real_p:
            d_ren385.append(row["d_id_render385_vs_real"])
        if r120 and real_p:
            d_ren120.append(row["d_id_render120_vs_real"])
        if r385 and real_s:
            rs385s = rend.get((v, "385"), {}).get("formants_smooth200")
            if rs385s:
                d_ren385_s.append(did(rs385s, real_s))
        if real_p:
            real_f2[v] = real_p[1]
            if real_s:
                real_f2[v + "_s200"] = real_s[1]
        if v2_end:
            v2_f2[v] = float(v2_end[1])
        if r385:
            ren_f2[v] = float(r385[1])
        if r120:
            ren_f2_120[v] = float(r120[1])

    # --- e-o F2 separation -------------------------------------------------
    def gap(d, hi="e", lo="o"):
        if hi in d and lo in d:
            return round(abs(d[hi] - d[lo]), 1)
        return None

    eo = {
        "real_cuts_primary_hz": gap(real_f2),
        "real_cuts_smooth200_hz": gap(real_f2, "e_s200", "o_s200"),
        "v2_endpoint_prediction_hz": gap(v2_f2),
        "render_package_385_hz": gap(ren_f2),
        "render_package_120_hz": gap(ren_f2_120),
        "committed_c3_re_baseline": baseline.get("c3_re") if baseline else None,
    }
    eo["render_vs_real_ratio_385"] = (
        round(eo["render_package_385_hz"] / eo["real_cuts_primary_hz"], 3)
        if eo["render_package_385_hz"] and eo["real_cuts_primary_hz"] else None)
    eo["v2_vs_real_ratio"] = (
        round(eo["v2_endpoint_prediction_hz"] / eo["real_cuts_primary_hz"], 3)
        if eo["v2_endpoint_prediction_hz"] and eo["real_cuts_primary_hz"]
        else None)
    if eo["v2_endpoint_prediction_hz"] and eo["real_cuts_primary_hz"] \
            and eo["render_package_385_hz"]:
        eo["v2_gap_err_hz"] = round(
            abs(eo["v2_endpoint_prediction_hz"] - eo["real_cuts_primary_hz"]), 1)
        eo["render_gap_err_hz"] = round(
            abs(eo["render_package_385_hz"] - eo["real_cuts_primary_hz"]), 1)

    summary = {
        "n_cuts": len([r for r in rows if "error" not in r]),
        "mean_d_id_v2_vs_real": round(float(np.mean(d_v2)), 4) if d_v2 else None,
        "mean_d_id_render385_vs_real": (round(float(np.mean(d_ren385)), 4)
                                        if d_ren385 else None),
        "mean_d_id_render120_vs_real": (round(float(np.mean(d_ren120)), 4)
                                        if d_ren120 else None),
        "mean_d_id_v2_vs_real_smooth200": (round(float(np.mean(d_v2_s)), 4)
                                           if d_v2_s else None),
        "mean_d_id_render385_vs_real_smooth200": (
            round(float(np.mean(d_ren385_s)), 4) if d_ren385_s else None),
    }
    if summary["mean_d_id_v2_vs_real"] is not None \
            and summary["mean_d_id_render385_vs_real"] is not None:
        summary["v2_prediction_closer_to_real"] = bool(
            summary["mean_d_id_v2_vs_real"]
            < summary["mean_d_id_render385_vs_real"])
    if summary["mean_d_id_v2_vs_real_smooth200"] is not None \
            and summary["mean_d_id_render385_vs_real_smooth200"] is not None:
        summary["v2_prediction_closer_to_real_smooth200"] = bool(
            summary["mean_d_id_v2_vs_real_smooth200"]
            < summary["mean_d_id_render385_vs_real_smooth200"])
    if eo.get("v2_gap_err_hz") is not None and eo.get("render_gap_err_hz") is not None:
        summary["v2_eo_gap_closer_to_real"] = bool(
            eo["v2_gap_err_hz"] < eo["render_gap_err_hz"])

    payload = {
        "gate": "real CV-syllable formants vs TransitionModel-v2 vs render "
                "package (directional machine comparison — NO gate verdict, "
                "no human-listening claim)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": "0e9ce1e",
        "governing_dr": ("docs/design/"
                         "DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05"
                         ".md (§2 real-syllable anchors; README 2026-10-05 "
                         "roadmap item 3)"),
        "instrument": {
            "real_and_render_formants": ("RQD envelope-maxima picker "
                                         "(rq_rqd_v0), primary smooth 50 Hz + "
                                         "pre-declared smooth-200 sensitivity "
                                         "for harmonic-locked tokens"),
            "v2_prediction": ("TransitionModel-v2 geometry_derived "
                              "plan_cv vowel endpoint (solver = runtime KL "
                              "waveguide impulse, EP-11 instrument)"),
            "d_id": "identity_factory.identity_set.d_id, scales (200,300,400)",
        },
        "caveats": [
            "n=5 cuts, single corpus family (acesinger); directional only",
            "e and i cuts use d onset (no clean b+final boundary in corpus); "
            "renders use b onset — onset mismatch recorded per cut",
            "high-F0 cuts (ba 415 Hz, di 413 Hz) are harmonic-lock risk on the "
            "primary picker; sensitivity variant reported alongside",
            "render comparison uses the 字辨 c3syl package nucleus (last 150 ms "
            "vowel), measured with the same picker",
        ],
        "rows": rows,
        "eo_f2_separation": eo,
        "summary": summary,
        "claim_bound": (f"directional, n={summary['n_cuts']}; no gate verdict; "
                        "human floor measured later via the listening package"),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    for r in rows:
        if "error" in r:
            print("MISS", r["vowel"], r["error"])
            continue
        print(f"{r['cut_id']}: real {r['real_formants_hz']} "
              f"v2 {r['v2_endpoint_prediction_hz']} "
              f"ren385 {r['render_nucleus_385_hz']} | "
              f"d_v2 {r['d_id_v2_vs_real']} "
              f"d_ren385 {r['d_id_render385_vs_real']}")
    print("e-o F2:", json.dumps(eo))
    print("summary:", json.dumps(summary))
    print("->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
