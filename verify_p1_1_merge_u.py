# -*- coding: utf-8 -*-
"""verify_p1_1_merge_u: merge /u/ retarget into family; P1-4/P1-5 re-check.

Writes verify_p1_1_merge_u_out.json

Run:  python -X utf8 verify_p1_1_merge_u.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from acoustic_state import acoustic_state_from_geometry
from rq_p1_1_collateral import fd_formants, metrics

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
COLLAT = os.path.join(BASE, "rq_p1_1_collateral_out.json")
U2 = os.path.join(BASE, "rq_p1_1_u_retarget2_out.json")
OUT = os.path.join(BASE, "verify_p1_1_merge_u_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
MID = ["i", "u", "e", "o"]


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    coll = json.load(open(COLLAT, encoding="utf-8"))
    u2 = json.load(open(U2, encoding="utf-8"))

    family = {
        **{v: np.asarray(coll["selected_a44_m2"][v], dtype=np.float64)
           for v in ("a", "i", "e", "o")},
        "u": np.asarray(u2["u_a44_m2"], dtype=np.float64),
    }

    rows = {}
    nse_rows = []
    for v in VOWELS:
        a0 = np.asarray(a44_lib[v], dtype=np.float64)
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        cur = metrics(a0, gt, a0)
        new = metrics(family[v], gt, a0)
        rows[v] = {"current": cur, "retarget": new, "gt": [float(x) for x in gt[:3]]}
        checks = [
            ("e1", new["e1"] <= cur["e1"] + 1.0),
            ("e2", new["e2"] <= cur["e2"] + 5.0),
            ("e3_err", new["e3"] <= cur["e3"] + 1.0),
            ("CSA", abs(new["CSA"] - cur["CSA"]) <= 0.2 * abs(cur["CSA"]) + 1e-6),
            ("smooth", new["smoothness"] <= 3.0 * cur["smoothness"] + 1e-12),
            ("amin", new["area_min"] >= 0.3e-4),
            ("relL2", new["rel_L2"] < 0.8),
        ]
        for name, ok in checks:
            nse_rows.append({"vowel": v, "metric": name, "ok": bool(ok)})

    nse_ok = sum(1 for r in nse_rows if r["ok"])
    spread = float(max(rows[v]["retarget"]["F1"] for v in MID)
                   - min(rows[v]["retarget"]["F1"] for v in MID))
    e1s = [rows[v]["retarget"]["e1"] for v in VOWELS]
    e2s = [rows[v]["retarget"]["e2"] for v in VOWELS]

    payload = {
        "gate": "P1-1 family merge + /u/ extra retarget",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "per_vowel": rows,
        "mid_F1_spread_hz": spread,
        "mean_e1": float(np.mean(e1s)),
        "mean_e2": float(np.mean(e2s)),
        "nse": {"n_ok": nse_ok, "n": len(nse_rows), "PASS": nse_ok == len(nse_rows),
                "fail": [r for r in nse_rows if not r["ok"]]},
        "family_a44_m2": {v: family[v].tolist() for v in VOWELS},
        "P1_4": "GREEN" if nse_ok == len(nse_rows) else f"OPEN ({nse_ok}/{len(nse_rows)})",
        "P1_5_5vowel": (
            "all e1 ≤ 40 Hz" if max(e1s) <= 40 else f"max e1 {max(e1s):.1f}"
        ),
        "P1_6": "HOLD — 5-vowel GREEN ≠ 19→44",
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("mid spread", round(spread, 1), "mean e1", round(payload["mean_e1"], 2),
          "mean e2", round(payload["mean_e2"], 2))
    print("NSE", nse_ok, "/", len(nse_rows), payload["P1_4"])
    for v in VOWELS:
        r = rows[v]
        print(v, "GT", r["gt"],
              "-> F1/F2/F3",
              [round(r["retarget"][k], 1) for k in ("F1", "F2", "F3")],
              "e1/e2", round(r["retarget"]["e1"], 1), round(r["retarget"]["e2"], 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
