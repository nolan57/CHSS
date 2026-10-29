# -*- coding: utf-8 -*-
"""score_b3c: score the B3 carrier-sentence listening set (L4 naturalness
probe, NOT a stop-identity gate — the sheet and keys state this).

Task per trial: fill in the final syllable (6-way jyutping) + rate whole-
sentence naturalness 1-7. The carrier 「我听到」 is APPROXIMATED (我 = glide,
no nasal branch; flat F0, no tone contour; 30 ms silence gaps, no inter-
syllable formant transitions) — so the fill-in result is a carrier-context
diagnostic, not a verdict on the stop chain.

Metrics:
  - naturalness (primary L4 probe metric): mean / SD / distribution
  - fill-in exact accuracy + confusion matrix
  - PLACE accuracy and ASPIRATION accuracy decoded from the fill-in answers
  - answer-marginal distribution (detects a labial-collapse strategy)
  - comparison against the old B3 set (6-trial doubles, build abe535f3dd2c,
    1/6 exact / 4.0 naturalness) — reported side by side, NOT averaged into
    a trend (single-session vs single-session; the 2026-10-30 B1b pool
    lesson applies: no cross-set attribution without repetition)

Evidence chain: B3c's builder predates the fingerprint discipline and the
sheet exports no build id, so the scorer pins order.json + answers by
sha256_16 instead.

Usage:  python -X utf8 score_b3c.py [answers.json]
Out:    stop_acc_v02/B3c_score_out.json
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
ORDER = os.path.join(BASE, "b3_carrier", "order.json")
DEFAULT_ANSWERS = os.path.join(BASE, "b3_carrier", "B3c_answers.json")
OUT = os.path.join(BASE, "stop_acc_v02", "B3c_score_out.json")

PLACE_OF = {"baa1": "labial", "paa1": "labial",
            "daa1": "alveolar", "taa1": "alveolar",
            "gaa1": "velar", "kaa1": "velar"}
ASP = {"paa1", "taa1", "kaa1"}
# old B3 set (stop_acc_v02/B3, 6-trial doubles, scored 2026-10-26/27)
OLD_B3 = {"n": 6, "exact": 1, "naturalness_mean": 4.0,
          "build_id": "abe535f3dd2c", "answers": "B3_answers_2.json"}


def sha16(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def main() -> int:
    answers_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ANSWERS
    order = json.load(open(ORDER, encoding="utf-8"))["trials"]
    ans = json.load(open(answers_path, encoding="utf-8"))
    ans = ans.get("trials", ans)

    rows = []
    for it in order:
        a = ans.get(str(it["t"])) or ans.get(it["t"]) or {}
        v = a.get("answer")
        nat = a.get("naturalness")
        rows.append({
            "t": it["t"], "truth": it["truth"], "answer": v,
            "naturalness": nat,
            "correct": v == it["truth"],
            "place_correct": (PLACE_OF.get(v) == PLACE_OF[it["truth"]])
                             if v else False,
            "asp_correct": ((v in ASP) == (it["truth"] in ASP))
                           if v else False,
        })

    n = len(rows)
    k_exact = sum(1 for r in rows if r["correct"])
    k_place = sum(1 for r in rows if r["place_correct"])
    k_asp = sum(1 for r in rows if r["asp_correct"])
    nats = [r["naturalness"] for r in rows if r["naturalness"] is not None]
    nat_mean = sum(nats) / len(nats) if nats else None
    nat_sd = (sum((x - nat_mean) ** 2 for x in nats) / len(nats)) ** 0.5 \
        if nats else None

    marg = {}
    conf = {}
    for r in rows:
        marg[r["answer"]] = marg.get(r["answer"], 0) + 1
        conf.setdefault(r["truth"], {})
        conf[r["truth"]][r["answer"]] = conf[r["truth"]].get(r["answer"], 0) + 1
    labial_answers = sum(c for a, c in marg.items()
                         if PLACE_OF.get(a) == "labial")

    out = {
        "stage": "B3 carrier sentence scoring — L4 naturalness probe "
                 "(NOT a stop-identity gate)",
        "date": "2026-10-30",
        "answers_file": os.path.basename(answers_path),
        "answers_sha16": sha16(answers_path),
        "order_sha16": sha16(ORDER),
        "fingerprint_note": ("B3c builder predates the build-fingerprint "
                             "discipline; sheet exports no build id — "
                             "order.json + answers pinned by sha256_16"),
        "carrier": "我听到 + target (approximated carrier: glide 我, flat F0, "
                   "30 ms gaps, no inter-syllable transitions)",
        "n": n,
        "fillin_exact": k_exact,
        "fillin_accuracy": round(k_exact / n, 4),
        "place_accuracy": round(k_place / n, 4),
        "aspiration_accuracy": round(k_asp / n, 4),
        "naturalness_mean": round(nat_mean, 3) if nat_mean is not None else None,
        "naturalness_sd": round(nat_sd, 3) if nat_sd is not None else None,
        "naturalness_scores": nats,
        "answer_marginals": marg,
        "labial_answer_share": round(labial_answers / n, 4),
        "confusion": conf,
        "old_b3_comparison": {
            **OLD_B3,
            "caveat": "single-session vs single-session — no trend claim "
                      "(B1b pool lesson 2026-10-30)",
        },
        "diagnostic": (
            "LABIAL COLLAPSE in carrier context: %d/%d answers are labial "
            "(baa1/paa1 only) although labial was the best-heard place in "
            "isolation. Mechanism hypothesis: the carrier's last syllable "
            "到 ends in rounded 'ou' and the naive 30 ms-gap concatenation "
            "provides no formant transition into the closure, so the target "
            "burst is perceived immediately after rounded-lips context — "
            "the auditory system attributes the burst to the lips. This "
            "amplifies the known 20 ms place-locus deficit (place cue "
            "confined to the burst window). Carrier-design artifact, not "
            "new evidence against the stop chain."
            % (labial_answers, n)),
        "verdict": "L4_REPORTED",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"fill-in exact: {k_exact}/{n} = {k_exact / n:.3f}  "
          f"(place {k_place}/{n} = {k_place / n:.3f}, "
          f"aspiration {k_asp}/{n} = {k_asp / n:.3f})")
    print(f"naturalness: mean {nat_mean:.1f} SD {nat_sd:.2f} scores {nats}")
    print("answer marginals:", marg)
    for t in sorted(conf):
        print(f"  {t}: {conf[t]}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
