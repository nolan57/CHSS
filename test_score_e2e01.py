# -*- coding: utf-8 -*-
"""throwaway: synthetic-answers validation of score_e2e01.py"""
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS = json.load(open(os.path.join(BASE, "rq_gt_pair", "e2e01",
                                   "e2e01_keys", "e2e01_keys.json"),
                      encoding="utf-8"))

def make_answers(q2_dss_by_cat, sentinel_ok=True, complete=True):
    answers = []
    for t in KEYS["trials"]:
        if t["kind"] == "primary":
            nat_slot = next(s for s in ("a", "b")
                            if t["arms"][s]["role"] == "natural")
            dss_slot = next(s for s in ("a", "b")
                            if t["arms"][s]["role"] == "dss")
            is_sent = t["sentinel"] is not None
            spec = q2_dss_by_cat[t["category"]]
            per_cat = spec if isinstance(spec, list) else [spec] * 4
            idx = [tt for tt in KEYS["trials"]
                   if tt.get("category") == t.get("category")
                   and tt["kind"] == "primary"
                   and tt["sentinel"] is None]
            pos = idx.index(t) if t in idx else 0
            q2_dss = 1 if (is_sent and sentinel_ok) else \
                per_cat[pos % len(per_cat)]
            q2_nat = 5
            if is_sent and not sentinel_ok:
                q2_dss = 4
            rec = {"trial_id": t["trial_id"], "kind": "primary",
                   "q1": nat_slot if (not is_sent or sentinel_ok) else dss_slot,
                   "q2_a": q2_nat if nat_slot == "a" else q2_dss,
                   "q2_b": q2_nat if nat_slot == "b" else q2_dss}
            if not complete:
                rec["q1"] = None
            answers.append(rec)
        else:
            answers.append({"trial_id": t["trial_id"], "kind": "bridge",
                            "q2": 4 if t["arms"]["x"]["role"] == "jui_dss"
                            else 5})
    return {"session": "e2e01", "listener": "000-synth", "attested": True,
            "answers": answers}

cases = {
    "B": {"known-residual": 4, "mixed": 4, "normal": 4},
    "A": {"known-residual": 2, "mixed": 3, "normal": 4},
    "C": {"known-residual": 2, "mixed": 2, "normal": 3},
    "BAND": {"known-residual": 3, "mixed": 3, "normal": [4, 3, 4, 3]},
}
expect = {"B": "E2E1_CASE_B", "A": "E2E1_CASE_A", "C": "E2E1_CASE_C",
          "BAND": "E2E1_DIRECTIONAL_BAND"}
ok = True
for name, spec in cases.items():
    p = os.path.join(BASE, f"_tmp_ans_{name}.json")
    json.dump(make_answers(spec), open(p, "w", encoding="utf-8"))
    subprocess.run([sys.executable, "-X", "utf8", "score_e2e01.py",
                    "--answers", p], capture_output=True)
    out = json.load(open(os.path.join(BASE, "score_e2e01_out.json"),
                         encoding="utf-8"))
    got = out["verdict"]
    flag = got == expect[name]
    ok = ok and flag
    print(f"case {name}: got {got} expect {expect[name]} "
          f"delta={out['readout']['delta_normal_minus_residual']} "
          f"{'PASS' if flag else 'FAIL'}")

# invalid sessions
p = os.path.join(BASE, "_tmp_ans_bad1.json")
json.dump(make_answers(cases["B"], sentinel_ok=False),
          open(p, "w", encoding="utf-8"))
subprocess.run([sys.executable, "-X", "utf8", "score_e2e01.py",
                "--answers", p], capture_output=True)
out = json.load(open(os.path.join(BASE, "score_e2e01_out.json"),
                     encoding="utf-8"))
print("sentinel-fail:", out["verdict"], "sent:", out["validity"]["sentinel_detected"])
ok = ok and out["verdict"] == "NO_VERDICT_SESSION_INVALID"

p = os.path.join(BASE, "_tmp_ans_bad2.json")
json.dump(make_answers(cases["B"], complete=False),
          open(p, "w", encoding="utf-8"))
subprocess.run([sys.executable, "-X", "utf8", "score_e2e01.py",
                "--answers", p], capture_output=True)
out = json.load(open(os.path.join(BASE, "score_e2e01_out.json"),
                     encoding="utf-8"))
print("incomplete:", out["verdict"])
ok = ok and out["verdict"] == "NO_VERDICT_EXECUTION_INVALID"

for name in list(cases) + ["bad1", "bad2"]:
    os.remove(os.path.join(BASE, f"_tmp_ans_{name}.json"))
os.remove(os.path.join(BASE, "score_e2e01_out.json"))
print("ALL", "PASS" if ok else "FAIL")
