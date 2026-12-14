# -*- coding: utf-8 -*-
"""g1c_c3new_confusion: low-cost corroboration for the C3_new 0.5 FAIL.

Diagnostic only — no gate change, no bar change. Two pre-registered questions:

  Q1 (masking hypothesis)  do the WRONGLY identified trials show larger
      render-vs-real spectral deltas (HF 3-8k, centroid, env L1, |dF1|/|dF2|)
      than the correctly identified ones?  RQD v0 says the render is too
      dark; darkness should mask identity where it is largest.
  Q2 (stimulus-ambiguity)  is the render-side separation of the confused
      pair (e, o — 3/5 errors on this axis) smaller than the real-side
      separation, i.e. did darkening/compression make the STIMULI
      themselves less distinguishable?

Instrument = rq_rqd_v0.analyze_pair (same loudness-normalised envelope /
centroid / peak-pick formant measures used by the RQD gate).

Run:  python -X utf8 g1c_c3new_confusion.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
GT = os.path.join(BASE, "rq_gt_pair")

from rq_rqd_v0 import analyze_pair  # noqa: E402

KEYS = os.path.join(GT, "c3new", "g1c_c3new_keys.json")
ANSW = os.path.join(GT, "c3new", "g1c_c3new_answers.json")
SCORE = os.path.join(BASE, "rq_g1c_c3new_score_out.json")
OUT = os.path.join(BASE, "g1c_c3new_confusion_out.json")

PKG = {"c3_re_natural": ("c3_re", "real_c3_re_{v}.wav", "render_c3_re_{v}.wav"),
       "c3_120_matched": ("c3_120", "real_c3_120_{v}.wav", "render_c3_120_{v}.wav")}
VOWELS = ["a", "i", "u", "e", "o"]
CONFUSED_PAIR = ("e", "o")  # 3/5 errors on this axis (pre-registered)


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main() -> int:
    keys = json.load(open(KEYS, encoding="utf-8"))["trials"]
    answers = json.load(open(ANSW, encoding="utf-8"))
    score = json.load(open(SCORE, encoding="utf-8"))
    amap = {a["trial_index"]: a.get("answer") for a in answers["answers"]}

    # ---- per-trial join + acoustic deltas ----
    rows, all_finite = [], True
    for i, t in enumerate(keys):
        ans = amap.get(i)
        correct = bool(ans == t["answer_key"])
        pkg, rpat, spat = PKG[t["source"]]
        rp = os.path.join(GT, pkg, rpat.format(v=t["phoneme"]))
        sp = os.path.join(GT, pkg, spat.format(v=t["phoneme"]))
        m = analyze_pair(rp, sp, t["source"], t["phoneme"])
        cen = fnum(m["RQD3_tilt_centroid"]["delta_centroid_hz"])
        hf = fnum(m["HF_3_8k"]["delta_db"])
        l1 = fnum(m["RQD1_envelope"]["l1_db"])
        dF1 = fnum(m["RQD2_formants"]["F1"]["delta_f_hz"])
        dF2 = fnum(m["RQD2_formants"]["F2"]["delta_f_hz"])
        vals = [cen, hf, l1, dF1, dF2]
        all_finite &= all(v is not None for v in vals)
        rows.append({
            "i": i, "trial_id": t["trial_id"], "package": t["source"],
            "phoneme": t["answer_key"], "answer": ans, "correct": correct,
            "hf_3_8k_delta_db": hf, "delta_centroid_hz": cen,
            "env_l1_db": l1, "dF1_hz": dF1, "dF2_hz": dF2,
        })

    # ---- Q1: wrong vs correct delta magnitudes ----
    def grp(correct, fn):
        vals = [fn(r) for r in rows if r["correct"] is correct and fn(r) is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    q1 = {
        "mean_abs_centroid_delta_wrong": grp(False, lambda r: abs(r["delta_centroid_hz"])),
        "mean_abs_centroid_delta_correct": grp(True, lambda r: abs(r["delta_centroid_hz"])),
        "mean_hf_delta_wrong": grp(False, lambda r: r["hf_3_8k_delta_db"]),
        "mean_hf_delta_correct": grp(True, lambda r: r["hf_3_8k_delta_db"]),
        "mean_abs_dF2_wrong": grp(False, lambda r: abs(r["dF2_hz"])),
        "mean_abs_dF2_correct": grp(True, lambda r: abs(r["dF2_hz"])),
    }
    masking = bool(
        q1["mean_abs_centroid_delta_wrong"] is not None
        and q1["mean_abs_centroid_delta_correct"] is not None
        and q1["mean_abs_centroid_delta_wrong"] > q1["mean_abs_centroid_delta_correct"]
    )
    dark_wrong = bool(
        q1["mean_hf_delta_wrong"] is not None
        and q1["mean_hf_delta_correct"] is not None
        and q1["mean_hf_delta_wrong"] < q1["mean_hf_delta_correct"]
    )

    # ---- Q2: e/o pair separation, render vs real ----
    pair_table = []
    for pkg in PKG:
        per = {}
        for v in VOWELS:
            rp = os.path.join(GT, PKG[pkg][0], PKG[pkg][1].format(v=v))
            sp = os.path.join(GT, PKG[pkg][0], PKG[pkg][2].format(v=v))
            m = analyze_pair(rp, sp, pkg, v)
            per[v] = {f: {"real": m["RQD2_formants"][f]["real"]["f_hz"],
                          "render": m["RQD2_formants"][f]["render"]["f_hz"]}
                      for f in ("F1", "F2", "F3")}
        v1, v2 = CONFUSED_PAIR
        for f in ("F1", "F2", "F3"):
            gr = abs(per[v1][f]["real"] - per[v2][f]["real"])
            gd = abs(per[v1][f]["render"] - per[v2][f]["render"])
            pair_table.append({
                "package": pkg, "pair": f"{v1}-{v2}", "formant": f,
                "gap_real_hz": gr, "gap_render_hz": gd,
                "compressed": bool(gd < gr),
                "ratio": round(gd / gr, 3) if gr else None,
            })
    eo_rows = [p for p in pair_table if p["pair"] == "e-o"]
    eo_f2 = [p for p in eo_rows if p["formant"] == "F2"]
    eo_compression = bool(eo_f2) and all(p["compressed"] for p in eo_f2)

    # ---- confusion matrix (descriptive) ----
    cm = {}
    for r in rows:
        if not r["correct"]:
            k = f"{r['phoneme']}->{r['answer']}"
            cm[k] = cm.get(k, 0) + 1

    execution_ok = bool(len(rows) == 10 and all_finite)
    payload = {
        "gate": "C3_new confusion-direction corroboration (diagnostic only)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_score": "rq_g1c_c3new_score_out.json (0.5 FAIL, bar unmoved)",
        "note": ("n=5 per family, single listener — directional evidence, "
                 "not a gate; no bar/verdict change"),
        "rows": rows,
        "confusion_matrix_wrong": cm,
        "Q1_wrong_vs_correct": q1,
        "Q1_findings": {
            "masking_wrong_deltas_larger": masking,
            "dark_wrong_hf_lower": dark_wrong,
        },
        "Q2_eo_pair_separation": pair_table,
        "Q2_findings": {
            "eo_F2_compressed_both_packages": eo_compression,
        },
        "finding": {
            "summary": (
                "corroborated" if (masking or dark_wrong or eo_compression)
                else "not corroborated"
            ),
            "criterion": (
                "any of: wrong-trial deltas larger (masking) / wrong-trial HF "
                "lower (dark) / e-o render separation compressed (ambiguity)"
            ),
            "note": ("diagnostic only; PASS below = execution validity, "
                     "not a quality verdict"),
        },
        "PASS": execution_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("confusion:", cm)
    print("Q1:", json.dumps(q1))
    print("Q1 findings: masking", masking, "| dark_wrong", dark_wrong)
    for p in pair_table:
        if p["pair"] == "e-o":
            print(f"  e-o {p['formant']} [{p['package']}]: real {p['gap_real_hz']} Hz"
                  f" vs render {p['gap_render_hz']} Hz"
                  f" -> {'COMPRESSED' if p['compressed'] else 'not compressed'}"
                  f" (ratio {p['ratio']})")
    print("finding:", payload["finding"]["summary"], "| execution_ok", execution_ok)
    return 0 if execution_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
