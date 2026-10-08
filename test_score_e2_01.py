# -*- coding: utf-8 -*-
"""throwaway: synthetic-answers validation of score_e2_01.py"""
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS = json.load(open(os.path.join(BASE, "rq_gt_pair", "e2_01",
                                   "e2_01_keys", "e2_01_keys.json"),
                      encoding="utf-8"))

def make(mode):
    answers = []
    seen = {"di": 0, "da": 0}
    for t in KEYS["trials"]:
        if t["block"] == "R":
            if t["sentinel"]:
                slot = next(s for s, a in t["files"].items()
                            if a["role"] == "anchor")
            elif mode == "B":
                slot = next(s for s, a in t["files"].items()
                            if a["role"] == "anchor")
            elif mode == "A":
                seen[t["target"]] += 1
                want = ("anchor" if seen[t["target"]] % 2 == 1 else "dss")
                slot = next(s for s, a in t["files"].items()
                            if a["role"] == want)
            else:
                slot = next(s for s, a in t["files"].items()
                            if a["role"] == "anchor")
            answers.append({"trial_id": t["trial_id"], "kind": "R",
                            "choice": slot})
        else:
            correct = "a" if t["direction"] == "x_di" else "b"
            if mode in ("A", "B"):
                ch = correct
            elif mode == "C":
                ch = "b" if t["direction"] == "x_di" else "a"
            else:  # D: repeat-disagree
                ch = correct if t["repeat"] == 1 else (
                    "b" if correct == "a" else "a")
            answers.append({"trial_id": t["trial_id"], "kind": "X",
                            "choice": ch})
    return {"session": "e2_01", "listener": "000-synth", "attested": True,
            "answers": answers}

expect = {"A": "E2-A_NO_RESIDUAL", "B": "E2-B_PREFERENCE_DIFFERENCE_ONLY",
          "C": "E2-C_IDENTITY_RESIDUAL",
          "D": "E2-D_MEASUREMENT_INADEQUATE"}
ok = True
for mode in ("A", "B", "C", "D"):
    p = os.path.join(BASE, f"_tmp_ans2_{mode}.json")
    json.dump(make(mode), open(p, "w", encoding="utf-8"))
    subprocess.run([sys.executable, "-X", "utf8", "score_e2_01.py",
                    "--answers", p], capture_output=True)
    out = json.load(open(os.path.join(BASE, "score_e2_01_out.json"),
                         encoding="utf-8"))
    got = out["taxonomy_candidate"]
    flag = got == expect[mode]
    ok = ok and flag
    print(f"mode {mode}: got {got} expect {expect[mode]} "
          f"{'PASS' if flag else 'FAIL'}")

p = os.path.join(BASE, "_tmp_ans2_bad.json")
d = make("A")
d["answers"][0]["choice"] = None
json.dump(d, open(p, "w", encoding="utf-8"))
subprocess.run([sys.executable, "-X", "utf8", "score_e2_01.py",
                "--answers", p], capture_output=True)
out = json.load(open(os.path.join(BASE, "score_e2_01_out.json"),
                     encoding="utf-8"))
print("incomplete:", out["taxonomy_candidate"])
ok = ok and out["taxonomy_candidate"] == "NO_VERDICT_SESSION_INVALID"

for mode in ("A", "B", "C", "D", "bad"):
    os.remove(os.path.join(BASE, f"_tmp_ans2_{mode}.json"))
os.remove(os.path.join(BASE, "score_e2_01_out.json"))
print("ALL", "PASS" if ok else "FAIL")
