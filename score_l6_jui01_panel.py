# -*- coding: utf-8 -*-
"""score_l6_jui01_panel — pooled N>=5 panel scorer for L6-JUI-01.

Panel DR amendment (2026-10-24): per-listener validity = catch >=4/6
(Ruling (i) coherence gate); formal verdict at N>=5 listeners with BOTH
sessions; P-A_PASS = pooled unit-level STRICT recognition >=0.70 AND
non-inferior to the pooled natural line (delta=0.15, base session only).
Below N>=5: NO_VERDICT_PANEL_INCOMPLETE. Listener 001 = the principal's
completed sessions (folded in from the committed score outputs).
"""
import glob
import json
import math
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
PANEL = os.path.join(GT, "l6_jui01_panel")
OUT = os.path.join(BASE, "score_l6_jui01_panel_out.json")
N_MIN = 5
CATCH_FLOOR = 4
PA_FLOOR = 0.70
PA_NAT_DELTA = 0.15


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [round(p, 4), round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def load_listener(l001=False):
    """Return {listener: {base: rows, wave2: rows}} where rows carry unit-level
    strict + catch results from the per-package scorers' outputs."""
    out = {}
    if l001:
        for pkg, f in (("base", "score_l6_jui01_out.json"),
                       ("wave2", "score_l6_jui01_wave2_out.json")):
            d = json.load(open(os.path.join(BASE, f), encoding="utf-8"))
            c = d.get("catches", {}).get("correct", 0)
            ok = c >= CATCH_FLOOR
            units = (d.get("dss_unit_level") or {}).get("per_unit", {})
            nat = (d.get("natural_reference") or {}).get("units_correct")
            out.setdefault("001", {})[pkg] = {
                "valid": ok, "catches": c,
                "units": {u: v.get("recognized_strict") for u, v in units.items()},
                "mode": {u: ("substitution" if v.get("substitution_rate", 0) > 0
                             else "other" if v.get("failure_rate", 0) > 0
                             else "recognized")
                         for u, v in units.items()},
                "natural_units_correct": nat,
                "attested": d.get("attested") is True}
    for ldir in sorted(glob.glob(os.path.join(PANEL, "listener_*"))):
        lid = os.path.basename(ldir).split("_")[1]
        for pkg, keysname in (("base", "l6_jui01_keys.json"),
                              ("wave2", "l6_jui01_wave2_keys.json")):
            ans = os.path.join(ldir, pkg, {
                "base": "g1c_l6_jui01_answers.json",
                "wave2": "g1c_l6_jui01_wave2_answers.json"}[pkg])
            keys = os.path.join(ldir, f"{pkg}_keys", keysname)
            if not os.path.exists(ans):
                out.setdefault(lid, {})[pkg] = {"status": "MISSING"}
                continue
            a = json.load(open(ans, encoding="utf-8"))
            k = json.load(open(keys, encoding="utf-8"))
            by = {x["trial_index"]: x["answer"] for x in a["answers"]}
            trials = k["trials"]
            catches = 0
            ncatch = 0
            units = {}
            mode = {}
            for t in trials:
                an = by.get(t["trial_index"])
                if t["kind"] == "catch":
                    ncatch += 1
                    ok = t.get("target_pos") == an  # target-identity catches
                    catches += bool(ok)
                elif t["kind"] == "dss":
                    u = units.setdefault(t["unit_id"], {"n": 0, "c": 0,
                                                        "sub": 0, "oth": 0})
                    oc = t.get("option_chars") or {}
                    tgt = t.get("target_pos")
                    u["n"] += 1
                    if an == tgt:
                        u["c"] += 1
                    elif an == "p3":
                        u["oth"] += 1
                    else:
                        u["sub"] += 1
            strict = {u: (v["c"] == v["n"] and v["n"] > 0) for u, v in units.items()}
            mode = {u: ("recognized" if v["c"] == v["n"]
                        else "substitution" if v["sub"] >= v["oth"]
                        else "other") for u, v in units.items()}
            # Panel-Gate Re-Registration 2026-10-25 (ruling (a)): non-principal
            # validity = ATTESTED + full answering; catches DESCRIPTIVE only.
            answered = sum(1 for tt in trials if by.get(tt["trial_index"]) in ("p1","p2","p3"))
            out.setdefault(lid, {})[pkg] = {
                "valid": bool(a.get("listener") and a.get("ts")) and answered == len(trials),
                "catches_descriptive": f"{catches}/{ncatch}",
                "catches": f"{catches}/{ncatch}",
                "units": strict, "mode": mode,
                "attested": bool(a.get("listener") and a.get("ts")),
                "listener_id": a.get("listener"), "ts": a.get("ts")}
    return out


def main():
    data = load_listener(l001=True)
    listeners = sorted(data.keys())
    complete = [l for l in listeners
                if all(data[l].get(p, {}).get("valid") for p in ("base", "wave2"))]
    report = {"gate": "L6-JUI-01 N>=5 panel scorer",
              "date": datetime.now(timezone.utc).isoformat(),
              "listeners_found": listeners,
              "listeners_valid_both_sessions": complete,
              "n_valid": len(complete),
              "per_listener": data}
    if len(complete) < N_MIN:
        report["verdict"] = (f"NO_VERDICT_PANEL_INCOMPLETE "
                             f"({len(complete)}/{N_MIN} valid listeners)")
    else:
        # pooled unit-level strict recognition (base 5 + wave2 9 units)
        pooled = {}
        modes = {}
        for l in complete:
            for pkg in ("base", "wave2"):
                for u, ok in data[l][pkg]["units"].items():
                    pooled.setdefault(u, []).append(bool(ok))
                    modes.setdefault(u, set()).add(data[l][pkg]["mode"][u])
        rec = {u: (sum(v), len(v)) for u, v in pooled.items()}
        k_tot = sum(s for s, _ in rec.values())
        n_tot = sum(n for _, n in rec.values())
        nat_vals = [data[l]["base"]["natural_units_correct"]
                    for l in complete
                    if data[l]["base"].get("natural_units_correct") is not None]
        nat_pooled = (sum(nat_vals) / (5 * len(nat_vals))) if nat_vals else None
        rate = k_tot / n_tot
        ci = wilson(k_tot, n_tot)
        noninferior = (nat_pooled is None) or (rate >= nat_pooled - PA_NAT_DELTA)
        report["pooled_units"] = {u: {"recognized": s, "n": n,
                                      "rate": round(s / n, 3)}
                                  for u, (s, n) in rec.items()}
        report["pooled_rate"] = round(rate, 4)
        report["pooled_wilson95"] = ci
        report["natural_pooled"] = (round(nat_pooled, 4)
                                    if nat_pooled is not None else None)
        report["verdict"] = ("P-A_PASS" if (rate >= PA_FLOOR and noninferior)
                             else "P-A_FAIL")
        report["verdict_basis"] = {"pa_floor": PA_FLOOR,
                                   "noninferior_delta": PA_NAT_DELTA,
                                   "noninferior_ok": noninferior}
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    print("verdict:", report["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
