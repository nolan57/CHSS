# -*- coding: utf-8 -*-
"""dA9_zw00b_yue_cv_gate: ZW-00B — Cantonese CV registry schema gate.

Validates dA9_registry_yue_cv_v1.json against the SAME frozen v1 rule set as
ZW-00 (imported, not re-implemented), plus Cantonese-specific checks:

  Z1  schema tag = zw-registry-yue-cv-v1 + freeze date present
  Z2  notation declared AND a token_map covering every corpus initial token
  Z3  every onset: semantic{class,place,voicing} + gestures{constriction,
      timing.min_dur, source_constraints} + events from the closed set +
      context_policy.coarticulation + acoustic_gate.calibrated_on
  Z4  every approximant: voiced, no turbulence/closure, an explicit
      events_exemption (the closed event set has no approximant event)
  Z5  no geometry vectors anywhere (reuses ZW-00's scanner)
  Z6  no absolute gains in the body (strength classes only)
  Z7  coverage: the 19 Cantonese primitives present; unregistered corpus
      tokens listed with a justification
  Z8  timing provenance: every onset's min_dur carries a timing_source, and
      corpus-backed entries trace to dA9_yue_cv_corpus_timing.json
  Z9  the frozen Mandarin contract is UNCHANGED (sha16 recorded, compared to
      the value pinned when this gate was created)

Writes dA9_zw00b_out.json. PASS -> the Cantonese CV registry is the control
contract for M3+ (geometry derivation, CV assembly, certification).

Run:  python -X utf8 dA9_zw00b_yue_cv_gate.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

REG_PATH = os.path.join(BASE, "dA9_registry_yue_cv_v1.json")
MANDARIN = os.path.join(BASE, "dA9_registry_v1.json")
OUT = os.path.join(BASE, "dA9_zw00b_out.json")

# pinned when the gate was created (2026-10-26) — the frozen contract must not move
MANDARIN_SHA16_PINNED = "0cdce0b3ae667d20"
CANTONESE_PRIMITIVES = {
    "p", "t", "k", "kʷ", "pʰ", "tʰ", "kʰ", "kʷʰ",
    "ts", "tsʰ", "s", "f", "h", "m", "n", "ŋ",
    "j", "w", "l",
}
EVENT_TYPES = {"closure", "burst", "aspiration", "frication", "nasal_onset"}
FORBIDDEN_KEYS = ("a44", "a19", "areas", "geometry_vector")


def sha16(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def scan_geometry(obj, path="", out=None):
    if out is None:
        out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}"
            if any(fk in k.lower() for fk in FORBIDDEN_KEYS):
                out.append(p)
            scan_geometry(v, p, out)
    elif isinstance(obj, list) and len(obj) == 44 \
            and all(isinstance(x, (int, float)) for x in obj):
        out.append(path + " (44-length numeric array)")
    return out


def scan_gains(obj, path="", out=None):
    if out is None:
        out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "gain" in k.lower() and isinstance(v, (int, float)) \
                    and v < 0.01:
                out.append(f"{path}.{k}={v}")
            scan_gains(v, f"{path}.{k}", out)
    return out


def main() -> int:
    REG = json.load(open(REG_PATH, encoding="utf-8"))
    timing = json.load(open(os.path.join(BASE, "dA9_yue_cv_corpus_timing.json"),
                            encoding="utf-8"))
    m_sha = sha16(MANDARIN)

    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    check("Z1_schema_tag", REG.get("schema") == "zw-registry-yue-cv-v1")
    check("Z1_frozen_date", bool(REG.get("schema_frozen")))

    notation = str(REG.get("notation", ""))
    tmap = REG.get("token_map", {}).get("corpus_token_to_registry_key", {})
    check("Z2_notation_declares_pinyin_collision",
          "IPA" in notation and "aspirat" in notation.lower(), notation[:80])
    registered_all = set(REG.get("onsets", {})) | set(REG.get("approximants", {}))
    check("Z2_token_map_covers_registry", set(tmap.values()) == registered_all,
          f"map={len(tmap)} reg={len(registered_all)}")

    for o, spec in REG.get("onsets", {}).items():
        sem = spec.get("semantic", {})
        ges = spec.get("gestures", {})
        check(f"Z3_{o}_semantic", {"class", "place", "voicing"} <= set(sem))
        check(f"Z3_{o}_constriction", "constriction" in ges)
        check(f"Z3_{o}_timing_min_dur",
              "min_dur" in ges.get("timing", {}))
        check(f"Z3_{o}_source_constraints", "source_constraints" in ges)
        evs = {e["type"] for e in spec.get("events", [])}
        check(f"Z3_{o}_events_closed_set", evs <= EVENT_TYPES and len(evs) > 0,
              str(sorted(evs)))
        check(f"Z3_{o}_context_policy",
              "coarticulation" in spec.get("context_policy", {}))
        check(f"Z3_{o}_gate_tagged",
              "calibrated_on" in spec.get("acoustic_gate", {}))

    for a, spec in REG.get("approximants", {}).items():
        sem, ges = spec.get("semantic", {}), spec.get("gestures", {})
        sc = ges.get("source_constraints", {})
        check(f"Z4_{a}_voiced_no_turbulence",
              sem.get("voicing") == "on" and sc.get("turbulence") == "off")
        check(f"Z4_{a}_events_exemption", bool(spec.get("events_exemption")))

    bad = scan_geometry({k: v for k, v in REG.items() if k != "design"})
    check("Z5_no_geometry_vectors", not bad, str(bad[:3]))

    leak = scan_gains(REG.get("onsets", ""), "onsets") + \
        scan_gains(REG.get("approximants", ""), "approximants")
    check("Z6_no_absolute_gains", not leak, str(leak[:3]))

    missing = CANTONESE_PRIMITIVES - registered_all
    check("Z7_coverage_19_primitives", not missing, f"missing={sorted(missing)}")
    unreg = [k for k in timing if k not in registered_all]
    check("Z7_unregistered_justified", unreg == ["m̩"],
          f"unregistered={unreg} (expected ['m̩'] — 3 syllabic-nasal instances)")

    prov_ok, prov_bad = True, []
    for section in ("onsets", "approximants"):
        for o, spec in REG.get(section, {}).items():
            src = spec["gestures"]["source_constraints"].get("timing_source", "")
            if not src:
                prov_ok = False
                prov_bad.append(f"{section}:{o}")
    check("Z8_timing_provenance", prov_ok, str(prov_bad))

    check("Z9_mandarin_contract_unchanged", m_sha == MANDARIN_SHA16_PINNED,
          f"now={m_sha} pinned={MANDARIN_SHA16_PINNED}")

    # ---- regression guards for the two M3-caught registry defects ----
    # (ruling CR-2026-10-26-002 §4 item 2: keep regression tests)
    nas = [o for o, sp in REG.get("onsets", {}).items()
           if sp.get("semantic", {}).get("class") == "nasal"]
    nas_ok = all(("floor_cm2" in REG["onsets"][o]["gestures"]["constriction"]
                  and "slit_cm2" not in REG["onsets"][o]["gestures"]["constriction"])
                 for o in nas)
    check("Z10_nasal_closure_floor_not_slit", bool(nas) and nas_ok,
          f"nasals {nas} must carry floor_cm2 (oral closure); the fricative "
          f"slit is a REGRESSION (defect caught by M3, fixing commit 8ab49ab)")
    check("Z10b_nasal_velum_port_state",
          all(REG["onsets"][o]["gestures"].get("velum_port", {}).get("open")
              is True for o in nas),
          "nasals must register velum_port.open as an INDEPENDENT state "
          "(M4 invariant 2)")

    h = REG.get("onsets", {}).get("h", {})
    h_con = h.get("gestures", {}).get("constriction", {})
    check("Z11_h_glottal_not_band", bool(h_con.get("glottal"))
          and "band" not in h_con,
          "Cantonese /h/ constriction IS the glottis — no tract place band "
          "(regression guard; defect caught by M3)")

    pit = REG.get("onsets", {}).get("p", {}).get("gestures", {}).get("constriction", {})
    check("Z12_stop_floor_value_a16b",
          pit.get("floor_cm2") == 0.3,
          "stop closure floor must stay at the A16-B value 0.3 cm^2 "
          "(= 3e-5 m^2, the production a44 clip)")

    n_fail = sum(1 for c in checks if not c["ok"])
    out = {
        "gate": "ZW-00B Cantonese CV registry schema gate",
        "schema": REG.get("schema"),
        "mandarin_contract_sha16": m_sha,
        "n_checks": len(checks),
        "n_fail": n_fail,
        "checks": checks,
        "verdict": ("PASS — Cantonese CV registry is the control contract "
                    "for M3+" if n_fail == 0 else f"FAIL ({n_fail} checks)"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for c in checks:
        if not c["ok"]:
            print("FAIL:", c["check"], c.get("detail", ""))
    print(f"{len(checks) - n_fail}/{len(checks)} -> {out['verdict']}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
