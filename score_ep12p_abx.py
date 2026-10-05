# -*- coding: utf-8 -*-
"""score_ep12p_abx: score EP-12-P ABX answers against keys.

Run:  python -X utf8 score_ep12p_abx.py --answers path/to/answers.json
Out:  ep12p_abx_score_out.json

answers.json format:
  {"answers": {"abx_c3_re_p1_a": "A", "abx_c3_re_p1_i": "B", ...}}
Unanswered / "unsure" trials are excluded from the rate.
SOFT gate only — not production acceptance.

Provenance (credibility audit R3): the output carries a computed
`provenance` block. `human_provenance` is UNATTESTED (fail-open) unless the
answers file declares BOTH `ts` and `listener`; `keys_colocated_with_sheet`
is computed from the build outputs (ep12p_abx_sim_out.json). Per the
citation_rule, UNATTESTED / colocated evidence must not be cited as human
perceptual evidence.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

KEYS = os.path.join(BASE, "rq_gt_pair", "ep12p_abx", "g1c_ep12p_abx_keys.json")
SIM_OUT = os.path.join(BASE, "ep12p_abx_sim_out.json")
OUT = os.path.join(BASE, "ep12p_abx_score_out.json")
BAR = 0.70
CITATION_RULE = ("must not be cited as human perceptual evidence unless "
                 "listener+ts present and keys separated")


def provenance_block(ans_doc: dict) -> dict:
    """Computed provenance for the ABX evidence (credibility audit R3).

    Fail-open to UNATTESTED / colocated — never assume attested.
    """
    has_ts = bool(ans_doc.get("ts"))
    has_listener = bool(ans_doc.get("listener"))
    human_provenance = "ATTESTED" if (has_ts and has_listener) else "UNATTESTED"

    # keys vs HTML sheet location, as recorded by the build output
    keys_colocated = True  # conservative default when build output is absent
    keys_path = sheet_path = None
    try:
        build = json.load(open(SIM_OUT, encoding="utf-8"))
        keys_path = build["ABX"]["keys"]
        sheet_path = build["ABX"]["sheet"]
        keys_colocated = (os.path.dirname(keys_path.replace("\\", "/")) ==
                          os.path.dirname(sheet_path.replace("\\", "/")))
    except (OSError, ValueError, KeyError):
        pass

    citable = (human_provenance == "ATTESTED" and not keys_colocated)
    return {
        "human_provenance": human_provenance,
        "answers_ts_present": has_ts,
        "listener_declared": has_listener,
        "keys_colocated_with_sheet": keys_colocated,
        "keys_path": keys_path,
        "sheet_path": sheet_path,
        "citable_as_human_evidence": citable,
        "citation_rule": CITATION_RULE,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", required=True, help="JSON with answers map")
    args = ap.parse_args()
    keys = json.load(open(KEYS, encoding="utf-8"))
    ans_doc = json.load(open(args.answers, encoding="utf-8"))
    answers = ans_doc.get("answers") or ans_doc

    n_ok = n_scored = n_unsure = 0
    per = []
    for t in keys["trials"]:
        tid = t["trial_id"]
        got = answers.get(tid)
        if got in (None, "", "unsure"):
            n_unsure += 1
            per.append({"trial_id": tid, "got": got, "expected": t["expected"],
                        "scored": False})
            continue
        n_scored += 1
        ok = (str(got).upper() == str(t["expected"]).upper())
        n_ok += int(ok)
        per.append({"trial_id": tid, "got": got, "expected": t["expected"],
                    "scored": True, "ok": ok})

    rate = (n_ok / n_scored) if n_scored else None
    out = {
        "phase": "EP-12-P",
        "gate": "EP-12-P ABX score (SOFT)",
        "verdict": "EVIDENCE_SCORED" if n_scored else "NO_SCORED_TRIALS",
        "claim": "NOT production perception acceptance",
        "n_trials": keys["n_trials"],
        "n_scored": n_scored,
        "n_unsure_or_missing": n_unsure,
        "n_correct": n_ok,
        "rate_same_source": rate,
        "soft_bar": BAR,
        "meets_soft_bar": (rate is not None and rate >= BAR),
        "listener": ans_doc.get("listener", "unspecified"),
        "pre_registered": True,
        "n_limit_note": "single-listener unless panel declared (credibility audit)",
        "provenance": provenance_block(ans_doc),
        "trials": per,
        "next": [
            "If soft bar met: keep as evidence; solidify only in EP-14 DR",
            "Add panel / more listeners before any hard claim",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(f"scored={n_scored}/{keys['n_trials']} correct={n_ok} rate={rate} "
          f"soft_bar={BAR} meets={out['meets_soft_bar']}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
