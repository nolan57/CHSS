# -*- coding: utf-8 -*-
"""verify_voi_provenance: re-derive the P1-6 VOI decision layer from the
COMMITTED evidence and check it against the verdict block recorded there.

Context (credibility audit 2026-10-04, finding §4.2): the committed
rq_p1_6_voi_challenger_out.json verdict block was hand-augmented beyond the
schema the original script wrote. The values were consistent with the
computed rule, but the JSON was not reproducible from the script. The script
now computes the layer itself (repair R2); because the cold multi-start arm
is non-reproducible by finding (e1 55.8 unstable across starts), the
historical JSON is NOT regenerated — this gate instead re-derives the same
rule from the committed arm aggregates and verifies the recorded verdict.

PASS = every re-derived decision field matches the recorded verdict block.

Run:  python -X utf8 verify_voi_provenance.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "rq_p1_6_voi_challenger_out.json")
OUT = os.path.join(BASE, "verify_voi_provenance_out.json")

MATERIAL_GAIN_HZ = 2.0


def is_win(arm, arm_a):
    """Pre-registered technical WIN rule (0.5 Hz) — mirrors
    rq_p1_6_voi_challenger.py is_win()."""
    acoustic = (
        arm["mean_e1"] < arm_a["mean_e1"] - 0.5
        or arm["mean_e2"] < arm_a["mean_e2"] - 0.5
    ) and arm["max_e1"] <= arm_a["max_e1"] + 2.0
    collateral = (
        arm["mean_e3"] <= arm_a["mean_e3"] + 15.0
        and arm["mean_smoothness"] <= arm_a["mean_smoothness"] * 1.25 + 1e-9
        and abs(arm["mean_CSA"] - arm_a["mean_CSA"]) <= 0.2 * abs(arm_a["mean_CSA"]) + 1e-6
        and arm["positivity"]
    )
    return bool(acoustic and collateral)


def main() -> int:
    d = json.load(open(SRC, encoding="utf-8"))
    a, b, c = d["arms"]["A"], d["arms"]["B"], d["arms"]["C"]
    rec = d.get("verdict") or {}

    win_b = is_win(b, a)
    win_c = is_win(c, a)
    d_e1 = round(b["mean_e1"] - a["mean_e1"], 2)
    d_e2 = round(b["mean_e2"] - a["mean_e2"], 2)
    b_material = bool(-d_e1 >= MATERIAL_GAIN_HZ or -d_e2 >= MATERIAL_GAIN_HZ)
    c_unstable = bool(
        c["mean_e1"] - a["mean_e1"] > MATERIAL_GAIN_HZ
        or c["mean_e2"] - a["mean_e2"] > MATERIAL_GAIN_HZ
    )
    challenger_material = bool((win_b and b_material) or (win_c and not c_unstable))
    recommendation = (
        "CONTINUE_DR_19to44" if challenger_material else "RETAIN_5D_DEFER_19to44"
    )

    checks = [
        ("B_warm_technical_WIN_by_0p5_rule",
         rec.get("B_warm_technical_WIN_by_0p5_rule"), win_b),
        ("B_warm_material_gain", rec.get("B_warm_material_gain"), b_material),
        ("C_cold_unstable", rec.get("C_cold_unstable"), c_unstable),
        ("challenger_material_WIN",
         rec.get("challenger_material_WIN"), challenger_material),
        ("recommendation", rec.get("recommendation"), recommendation),
    ]
    ok_rows = [
        {"field": k, "recorded": r, "rederived": v, "match": bool(r == v)}
        for k, r, v in checks
    ]
    # the recorded B deltas must equal the committed delta_vs_A values
    dv = (d.get("delta_vs_A") or {}).get("B") or {}
    for k, dvk in (("B_d_mean_e1", "d_mean_e1"), ("B_d_mean_e2", "d_mean_e2")):
        ok_rows.append({
            "field": k, "recorded": rec.get(k), "rederived": dv.get(dvk),
            "match": bool(rec.get(k) == dv.get(dvk)),
        })
    passed = all(r["match"] for r in ok_rows)

    payload = {
        "gate": "P1-6 VOI provenance bridge (audit repair 2026-10-04 R2)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": os.path.basename(SRC),
        "method": (
            "re-derived technical WIN rule (0.5 Hz) + material-gain layer "
            "(2 Hz) from the committed arm aggregates; compared field-by-field "
            "with the recorded verdict block. No re-render: the cold "
            "multi-start arm is non-reproducible by finding."
        ),
        "material_gain_Hz": MATERIAL_GAIN_HZ,
        "checks": ok_rows,
        "script_schema_repaired": (
            "rq_p1_6_voi_challenger.py now computes the material-gain layer "
            "itself; future runs emit the full verdict schema"
        ),
        "PASS": passed,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    for r in ok_rows:
        print(("OK  " if r["match"] else "MISMATCH  "),
              r["field"], "recorded", r["recorded"], "rederived", r["rederived"])
    print("PASS", passed)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
