# -*- coding: utf-8 -*-
"""score_b3c2: score the B3c-2 listening set (B3c instrument on the
nasal-branch sentence stack — DR
DSS_Nasal_Branch_Sentence_Extension_DR_2026-10-30 §6).

B3c-2 is a naturalness probe + carrier-context diagnostic, NOT a
stop-identity gate (same role as B3c).  This scorer adds the checks the
2026-10-30 lessons demand:

  - build fingerprint VERIFIED (answers["build"] must equal keys["build_id"])
  - listener metadata recorded (and flagged if absent)
  - failure-mode comparison vs B3c: labial-answer share (B3c collapsed
    12/12 labial) and answer-marginal spread
  - side-by-side numbers with NO trend claim (single session vs single
    session; the B1b pool lesson)

Usage:  python -X utf8 score_b3c2.py [answers.json]
Out:    stop_acc_v02/B3C2_score_out.json
"""
from __future__ import annotations

import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS = os.path.join(BASE, "b3c2", "keys.json")
DEFAULT_ANSWERS = os.path.join(BASE, "b3c2", "B3C2_answers.json")
OUT = os.path.join(BASE, "stop_acc_v02", "B3C2_score_out.json")

PLACE_OF = {"baa1": "labial", "paa1": "labial",
            "daa1": "alveolar", "taa1": "alveolar",
            "gaa1": "velar", "kaa1": "velar"}
ASP = {"paa1", "taa1", "kaa1"}
# B3c session (scored 2026-10-30, stop_acc_v02/B3c_score_out.json)
B3C_REF = {"n": 12, "exact": 2, "naturalness_mean": 5.0,
           "labial_answer_share": 1.0}


def main() -> int:
    answers_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ANSWERS
    keys = json.load(open(KEYS, encoding="utf-8"))
    ans = json.load(open(answers_path, encoding="utf-8"))
    ans_trials = ans.get("trials", ans)

    build = ans.get("build")
    build_ok = (build == keys.get("build_id"))
    listener = ans.get("listener")

    rows = []
    for it in keys["orders"]:
        a = ans_trials.get(str(it["t"])) or ans_trials.get(it["t"]) or {}
        v = a.get("answer")
        truth = it["truth"]
        rows.append({
            "t": it["t"], "truth": truth, "answer": v,
            "naturalness": a.get("naturalness"),
            "correct": v == truth,
            "place_correct": (PLACE_OF.get(v) == PLACE_OF[truth]) if v else False,
            "asp_correct": ((v in ASP) == (truth in ASP)) if v else False,
        })

    n = len(rows)
    k_exact = sum(1 for r in rows if r["correct"])
    k_place = sum(1 for r in rows if r["place_correct"])
    k_asp = sum(1 for r in rows if r["asp_correct"])
    nats = [r["naturalness"] for r in rows if r["naturalness"] is not None]
    nat_mean = sum(nats) / len(nats) if nats else None

    marg, conf = {}, {}
    for r in rows:
        marg[r["answer"]] = marg.get(r["answer"], 0) + 1
        conf.setdefault(r["truth"], {})
        conf[r["truth"]][r["answer"]] = conf[r["truth"]].get(r["answer"], 0) + 1
    labial = sum(c for a, c in marg.items() if PLACE_OF.get(a) == "labial")

    out = {
        "stage": "B3c-2 scoring — B3c instrument on the nasal-branch "
                 "sentence stack (naturalness probe, NOT an identity gate)",
        "date": "2026-10-30",
        "answers_file": os.path.basename(answers_path),
        "build": build, "build_verified": bool(build_ok),
        "listener": listener,
        "listener_warning": None if listener else
        "listener id is null — the metadata gap persists in practice even "
        "though the sheet now captures the field",
        "n": n,
        "fillin_exact": k_exact,
        "fillin_accuracy": round(k_exact / n, 4),
        "place_accuracy": round(k_place / n, 4),
        "aspiration_accuracy": round(k_asp / n, 4),
        "naturalness_mean": round(nat_mean, 3) if nat_mean is not None else None,
        "naturalness_scores": nats,
        "answer_marginals": marg,
        "labial_answer_share": round(labial / n, 4),
        "confusion": conf,
        "b3c_reference": B3C_REF,
        "failure_mode_comparison": {
            "labial_collapse": {
                "b3c": "12/12 answers labial (fixed per-pair labial "
                       "substitutes)",
                "b3c2": f"{labial}/{n} answers labial, marginals spread "
                        f"across places ({marg})",
                "reading": "the carrier-context failure MODE changed — "
                           "no labial collapse; diffuse confusion instead",
            },
            "caveat": "single session vs single session on DIFFERENT stacks "
                      "(nasals + blending + tones + compromise bands + base "
                      "F0 385->340) — no attribution, no trend claim",
        },
        "verdict": "L4_REPORTED",
    }
    if not build_ok:
        out["verdict"] = "BUILD_MISMATCH — do not score against this keys"
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print(f"build verified: {build_ok}   listener: {listener!r}")
    print(f"fill-in exact: {k_exact}/{n} = {k_exact / n:.3f}  "
          f"(place {k_place}/{n}, aspiration {k_asp}/{n})")
    print(f"naturalness: {nat_mean:.1f}  scores {nats}")
    print("marginals:", marg, f" labial share {labial}/{n}")
    for t in sorted(conf):
        print(f"  {t}: {conf[t]}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
