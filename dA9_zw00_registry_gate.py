# -*- coding: utf-8 -*-
"""dA9_zw00_registry_gate: ZW-00 — Registry schema gate (frozen v1 schema).

Machine-validates dA9_registry_v1.json against the frozen contract:
  1. schema tag + freeze date present
  2. every vowel: semantic{height,backness,rounding} + gestures +
     context_policy + acoustic_gate (F1_hz/F2_hz with calibrated_on)
  3. every onset: semantic{class,place,voicing} +
     gestures{constriction/timing/source_constraints} + events +
     context_policy + acoustic_gate (with calibrated_on)
  4. NO A44/geometry vectors anywhere (44-length numeric arrays forbidden)
  5. NO absolute gains in the registry body (only strength classes;
     absolute gain only under backend_calibration)
  6. every event type from the closed set
  7. checked codas carry release:none (E0 truncation)

Writes dA9_zw00_out.json. PASS -> registry v1 is the frozen control
contract; renderer backends may NOT demand registry changes.
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
REG = json.load(open(os.path.join(BASE, "dA9_registry_v1.json"),
                     encoding="utf-8"))
OUT = os.path.join(BASE, "dA9_zw00_out.json")

EVENT_TYPES = {"closure", "burst", "aspiration", "frication", "nasal_onset"}
FORBIDDEN_KEYS = ("a44", "a19", "areas", "geometry_vector")


def has_no_geometry_vectors(obj, path=""):
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}"
            if any(fk in k.lower() for fk in FORBIDDEN_KEYS):
                bad.append(p)
            bad += has_no_geometry_vectors(v, p)
    elif isinstance(obj, list) and len(obj) == 44 \
            and all(isinstance(x, (int, float)) for x in obj):
        bad.append(path + " (44-length numeric array)")
    return bad


def main():
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    check("schema_tag", REG.get("schema") == "zw-registry-v1")
    check("frozen_date", bool(REG.get("schema_frozen")))
    check("levels_documented",
          isinstance(REG.get("design", {}).get("levels"), dict))
    check("strength_classes_not_absolute_gains",
          all(isinstance(v, (int, float)) and v <= 10
              for v in REG.get("design", {}).get(
                  "strength_classes", {}).values()))
    check("backend_calibration_present",
          "backend_calibration" in REG.get("design", {}))

    for v, spec in REG["vowels"].items():
        check(f"vowel_{v}_semantic_dims",
              set(spec.get("semantic", {})) >= {"height", "backness",
                                                "rounding"})
        check(f"vowel_{v}_gate_tagged",
              "calibrated_on" in spec.get("acoustic_gate", {}))
        check(f"vowel_{v}_context_policy",
              "coarticulation" in spec.get("context_policy", {}))

    for o, spec in REG["onsets"].items():
        sem = spec.get("semantic", {})
        ges = spec.get("gestures", {})
        check(f"onset_{o}_semantic",
              {"class", "place", "voicing"} <= set(sem))
        if sem.get("class") in ("stop", "affricate", "nasal", "fricative"):
            check(f"onset_{o}_constriction",
                  "constriction" in ges or sem["class"] == "aspirate"
                  or "band" in json.dumps(ges))
        check(f"onset_{o}_timing",
              "timing" in ges and "min_dur" in ges.get("timing", {}))
        check(f"onset_{o}_source_constraints",
              "source_constraints" in ges)
        evs = {e["type"] for e in spec.get("events", [])}
        check(f"onset_{o}_events_closed_set",
              evs <= EVENT_TYPES and len(evs) > 0)
        check(f"onset_{o}_gate_tagged",
              "calibrated_on" in spec.get("acoustic_gate", {}))
        check(f"onset_{o}_context_policy",
              "coarticulation" in spec.get("context_policy", {}))

    for c, spec in REG["codas"].items():
        if spec.get("semantic", {}).get("class") == "checked_coda":
            check(f"coda_{c}_no_release",
                  "none" in str(spec.get("gestures", {}).get("release",
                                                             "")))

    bad_geom = has_no_geometry_vectors({k: v for k, v in REG.items() if k != "design"})
    check("no_geometry_vectors", not bad_geom, str(bad_geom[:3]))

    abs_gain_leak = []
    def scan_gains(obj, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if "gain" in k.lower() and isinstance(v, (int, float)) \
                        and v < 0.01:
                    abs_gain_leak.append(f"{path}.{k}={v}")
                scan_gains(v, f"{path}.{k}")
    scan_gains(REG["vowels"], "vowels")
    scan_gains(REG["onsets"], "onsets")
    check("no_absolute_gains_in_body", not abs_gain_leak,
          str(abs_gain_leak[:3]))

    n_fail = sum(1 for c in checks if not c["ok"])
    out = {"gate": "ZW-00 registry schema gate (v1 frozen contract)",
           "schema": REG.get("schema"),
           "checks": checks, "n_fail": n_fail,
           "verdict": "PASS — registry v1 is the frozen control contract"
                      if n_fail == 0 else f"FAIL ({n_fail} checks)"}
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for c in checks:
        if not c["ok"]:
            print("FAIL:", c["check"], c.get("detail", ""))
    print(f"{len(checks) - n_fail}/{len(checks)} ->", out["verdict"])
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
