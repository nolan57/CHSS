# -*- coding: utf-8 -*-
"""verify_yue_p1: YUE-P1/P2 + Step-4/5/7 Cantonese identity registry gate.

Authority: decision D-YUE-01 — Cantonese-primary identity profile; PolyU CLC
measurements are normative for the yue profile; zh identity is frozen geo-lib
(plan Step 7 dual-language regression asserted by ORACLE_ZH below).

Checks:
  1  registry builds from PolyU evidence (no missing sources)
  2  YUE-P1 measure-first: per-speaker M/F measurements retained
  3  YUE-P2 distribution: prototype = median + p10/p90, p10<=median<=p90
  4  coverage: 7 inventory vowels (+ syllabic m/ng) and 20 initials
  5  tone independence: canonical segment ids carry no tone digits (plan §10)
  6  Step-5 scoped resolver: (language, token) only; unknown lang raises
  7  Step-7 zh regression: resolve("zh", v) == frozen oracle, always
  8  inventory consistency: default_l1_inventory anchors == registry medians,
     authority tag = polyu_clc_reference_yue_v1
  9  determinism: two registry builds byte-identical
 10  committed registry evidence == rebuilt registry
 11  P1-0 suite still green on the flipped anchors

Writes verify_yue_p1_out.json

Run:  python -X utf8 verify_yue_p1.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_primitive import p1_0_suite  # noqa: E402
from yue_identity import (  # noqa: E402
    AUTHORITY_YUE, AUTHORITY_ZH, DECISION_ID, DEFAULT_LANGUAGE,
    LANGUAGE_ALIASES, REGISTRY_OUT_JSON, REGISTRY_VERSION,
    build_registry, load_registry, resolve, vowel_anchor,
)

OUT = os.path.join(BASE, "verify_yue_p1_out.json")

# Independent frozen oracle (pre-flip geo-lib anchors, 2026-10-03 freeze).
ORACLE_ZH = {
    "a": (645.0, 1494.0, 2651.0),
    "i": (490.0, 1593.0, 2745.0),
    "u": (462.0, 1305.0, 2769.0),
    "e": (548.0, 1481.0, 2766.0),
    "o": (580.0, 1329.0, 2709.0),
    "oe": (550.0, 1600.0, 2500.0),
    "yu": (300.0, 2100.0, 2800.0),
}
INV_VOWELS = ["a", "i", "u", "e", "o", "oe", "yu"]
INV_INITIALS = ["b", "p", "d", "t", "g", "k", "gw", "kw", "z", "c",
                "s", "f", "h", "m", "n", "ng", "l", "j", "w"]
SEG_ID_RE = re.compile(r"^yue\.(vowel|initial)\.[a-z]+$")


def _sha(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:16]


def main() -> int:
    checks = {}

    def check(name, ok, detail):
        checks[name] = {"ok": bool(ok), "detail": detail}

    reg = build_registry()
    entries = reg["entries"]

    # 1 registry builds
    check("registry_build", not reg["missing_sources"] and reg["n_entries"] > 0,
          {"n_entries": reg["n_entries"], "sources": reg["sources"],
           "missing": reg["missing_sources"], "version": reg["registry_version"]})

    vowels = {k: v for k, v in entries.items() if v["kind"] == "vowel"}
    initials = {k: v for k, v in entries.items() if v["kind"] == "initial"}

    # 2 YUE-P1 measure-first
    bad_spk = [k for k, e in vowels.items()
               if not ({"male", "female"} <= set(e["speakers"]))
               or not all(any(math_isfinite(sp.get(f)) for sp in e["speakers"].values())
                          for f in ("f1", "f2", "f3"))]
    check("yue_p1_measure_first", not bad_spk,
          {"vowels_with_M_and_F": len(vowels) - len(bad_spk),
           "bad": bad_spk})

    # 3 YUE-P2 distribution (f1/f2 identity-critical: n>=2 across speakers;
    #    f3 optional — n>=1 tolerated when LPC yields no valid F3, n recorded)
    bad_proto = []
    fn_min = {"f1": 2, "f2": 2, "f3": 1}
    for k, e in vowels.items():
        for fld, nmin in fn_min.items():
            p = e["prototype"].get(fld)
            if not p or p["n"] < nmin or not (p["p10"] <= p["median"] <= p["p90"]):
                bad_proto.append(f"{k}.{fld}")
    check("yue_p2_distribution", not bad_proto,
          {"checked": len(vowels) * 3, "bad": bad_proto,
           "f3_n_lt2": [k for k, e in vowels.items()
                        if (e["prototype"].get("f3") or {}).get("n", 0) < 2]})

    # 4 coverage
    inv_ids = {e["inventory_id"] for e in vowels.values()}
    ini_ids = {e["segment"] for e in initials.values()}
    check("coverage_inventory",
          set(INV_VOWELS) <= inv_ids and set(INV_INITIALS) <= ini_ids,
          {"vowel_entries": sorted(vowels), "n_initials": len(ini_ids),
           "missing_vowels": sorted(set(INV_VOWELS) - inv_ids),
           "missing_initials": sorted(set(INV_INITIALS) - ini_ids)})
    check("coverage_validity", all(e["valid"] for e in vowels.values()
                                   if e["inventory_id"] in INV_VOWELS),
          {"all_7_valid": all(e["valid"] for e in vowels.values()
                              if e["inventory_id"] in INV_VOWELS)})

    # 5 tone independence
    fused = [k for k, e in entries.items()
             if not SEG_ID_RE.match(e["id"]) or any(ch.isdigit() for ch in e["segment"])]
    tone_in_ref = all("jyutping" in e["reference"] for e in vowels.values())
    check("tone_independence", not fused and tone_in_ref,
          {"fused_ids": fused, "tone_stored_in_reference": tone_in_ref,
           "rule": reg["tone_independence"]})

    # 6 Step-5 scoped resolver
    r1 = resolve("yue", "aa")
    r2 = resolve("yue", "b")
    raises = []
    for lang, tok in (("zz", "aa"), ("", "aa")):
        try:
            resolve(lang, tok)
            raises.append(f"resolve({lang!r}) did not raise")
        except ValueError:
            pass
    try:
        resolve("yue", "no_such_token")
        raises.append("resolve(yue, unknown) did not raise")
    except KeyError:
        pass
    check("step5_scoped_resolver",
          r1["id"] == "yue.vowel.aa" and r1["authority"] == AUTHORITY_YUE
          and r2["id"] == "yue.initial.b" and not raises,
          {"yue_aa": r1["id"], "yue_b": r2["id"], "errors": raises})

    # 7 Step-7 zh regression (frozen oracle)
    zh_bad = []
    for tok, (f1, f2, f3) in ORACLE_ZH.items():
        z = resolve("zh", tok)
        if (z.get("f1"), z.get("f2"), z.get("f3")) != (f1, f2, f3) \
                or z["authority"] != AUTHORITY_ZH:
            zh_bad.append(tok)
    check("step7_zh_frozen_regression", not zh_bad,
          {"oracle": {k: list(v) for k, v in ORACLE_ZH.items()}, "bad": zh_bad,
           "aliases": sorted(LANGUAGE_ALIASES)})

    # 8 inventory consistency (single source of truth)
    from phoneme_primitive import default_l1_inventory  # after registry warm
    inv_rows = default_l1_inventory()
    inv_bad = []
    for raw in inv_rows:
        if raw.get("phoneme_class") != "vowel":
            continue
        pid = raw["primitive_id"]
        a = vowel_anchor(pid)
        ac = raw["acoustic"]
        if (ac["f1_anchor_hz"], ac["f2_anchor_hz"], ac["f3_anchor_hz"]) != \
                (a["f1"], a["f2"], a["f3"]):
            inv_bad.append(pid)
        if raw.get("reference", {}).get("source") != AUTHORITY_YUE:
            inv_bad.append(f"{pid}:authority={raw.get('reference', {}).get('source')}")
    check("inventory_consistency", not inv_bad,
          {"bad": inv_bad, "authority": AUTHORITY_YUE})

    # 9 determinism
    d1, d2 = _sha(build_registry()), _sha(build_registry())
    check("determinism", d1 == d2, {"sha16_a": d1, "sha16_b": d2})

    # 10 committed registry evidence
    if os.path.exists(REGISTRY_OUT_JSON):
        committed = json.load(open(REGISTRY_OUT_JSON, encoding="utf-8"))
        same = (committed.get("entries") == reg["entries"]
                and committed.get("registry_version") == REGISTRY_VERSION
                and committed.get("decision") == DECISION_ID)
        detail = {"path": os.path.relpath(REGISTRY_OUT_JSON, BASE),
                  "sha16": _sha(committed.get("entries"))}
    else:
        same, detail = False, {"path": os.path.relpath(REGISTRY_OUT_JSON, BASE),
                               "hint": "run: python -X utf8 yue_identity.py"}
    check("committed_registry_evidence", same, detail)

    # 11 P1-0 suite on flipped anchors
    suite = p1_0_suite()
    check("p1_0_suite_green", suite["PASS"],
          {"n_pass": suite["n_pass"], "n": suite["n_primitives"]})

    all_pass = all(c["ok"] for c in checks.values())
    payload = {
        "gate": "YUE-P1 Cantonese Reference Identity Gate",
        "decision": DECISION_ID,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "registry_version": REGISTRY_VERSION,
        "default_language": DEFAULT_LANGUAGE,
        "authority_yue": AUTHORITY_YUE,
        "authority_zh": AUTHORITY_ZH,
        "n_registry_entries": reg["n_entries"],
        "checks": checks,
        "PASS": all_pass,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False),
                         encoding="utf-8")
    for name, c in checks.items():
        print("[yue-p1]", "PASS" if c["ok"] else "FAIL", name)
    print("YUE-P1", "PASS" if all_pass else "FAIL",
          f"{sum(1 for c in checks.values() if c['ok'])}/{len(checks)}")
    return 0 if all_pass else 1


def math_isfinite(x) -> bool:
    if x is None:
        return False
    try:
        import math
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


if __name__ == "__main__":
    raise SystemExit(main())
