# -*- coding: utf-8 -*-
"""verify_yue_certified_realization_set: gate for the yue closed-loop
certification pilot artifact (D-YUE-02).

DR (PRE-REGISTERED §5 + Stage-2 sign-off §10):
docs/design/DSS_YUE02_Normative_Closed_Loop_Pilot_DR_2026-10-09.md

Fail-closed gates:
  G1  artifact exists, schema complete, both vowels (oe, e) present,
      DR ref matches
  G2  per vowel: >= 1 candidate, >= 1 certified member, selected member
      passes C1-C5 (C3 applies to BOTH oe and e — pair members); the
      selected (oe,e) pair ratio >= 0.90 and names the two selections
  G3  candidate / certified counts recorded and consistent; rationales
      present
  G4  pair improvement: registered baseline ratio recorded live (not
      None, first-run: no expected-value pin) AND selected pair ratio
      >= 0.90
  G5  Stage-2 ADOPTION SEMANTICS (DR §10, mirror of the Mandarin
      post-adoption gate): live pcf1_yue.json per-component a19_cm2 ==
      the certified set's selected members (fail-closed value
      comparison) AND the certified-set sha recorded in the carrier
      package matches the live artifact AND the three frozen read-only
      baselines (yue registry e787dd9ef39bb074 / pcf1_cantonese_ext
      50c24fd6d5546851 / Mandarin PCF-1 28542a8b3fdf6eac) are unchanged
      since DR time — adoption wrote only pcf1_yue.json. PCF-1 lineage
      (2026-12-12 repair): the live file must equal the current freeze
      61a2cc3b5a2fbb58 (wave-1 append, 2026-10-24); the pilot's build-time
      record may be that freeze or the pre-append 28542a8b3fdf6eac
  G6  provenance complete (instrument, DR ref, registered carriers + live
      baseline picks + registered d_id, authority)
  G7  determinism: full rebuild bit-identical modulo the declared
      determinism_strip_fields (built_at_utc, runtime_s) and, since
      2026-12-12, modulo the three PCF-1 sha records when they read
      28542a8b3fdf6eac in the committed artifact and 61a2cc3b5a2fbb58 in the
      rebuild (same wave-1 lineage as G5)

Post-Stage-2 scope: certification + adoption locked together; the
production carrier (pcf1_yue.json) must equal the certified selected
members (DR-sanctioned adoption, owner authorization 2026-10-09).

Run:  python -X utf8 verify_yue_certified_realization_set.py
Out:  verify_yue_certified_realization_set_out.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

ARTIFACT = os.path.join(BASE, "yue_certified_realization_set_pilot.json")
BUILD = os.path.join(BASE, "build_yue_certified_realization_set.py")
OUT = os.path.join(BASE, "verify_yue_certified_realization_set_out.json")

DR = ("docs/design/DSS_YUE02_Normative_Closed_Loop_Pilot_DR_2026-10-09.md")
YUE_REG = os.path.join(BASE, "data_pipeline", "yue_identity_registry.json")
YUE_REG_SHA16_FREEZE = "e787dd9ef39bb074"
EXT_JSON = os.path.join(BASE, "pcf1_cantonese_ext.json")
EXT_SHA16_FREEZE = "50c24fd6d5546851"
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"
# The pilot artifact was built on 2026-10-09 against the pre-FE-W1R-01
# PCF-1. The wave-1 append moved the live file; the artifact's build-time
# record keeps the sha it was built against (G5).
PCF1_SHA16_AT_PILOT_BUILD = "28542a8b3fdf6eac"
PCF1_YUE = os.path.join(BASE, "pcf1_yue.json")   # Stage-2 adopted carrier

VOWELS = ("oe", "e")
SEL_PAIR_RATIO_MIN = 0.90

REQUIRED_TOP = ("schema", "dr", "determinism_strip_fields",
                "baseline_oe_e_separation", "vowels",
                "refit_protocol", "certification_thresholds",
                "read_only_baselines_sha16")
REQUIRED_VOWEL = ("identity_ref", "start_carrier", "candidates",
                  "certified_members", "selected_member", "provenance")
REQUIRED_CRITERIA = ("C1", "C2", "C3", "C4")


def _sha16_file(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _strip(obj, fields):
    if isinstance(obj, dict):
        return {k: (None if k in fields else _strip(v, fields))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strip(v, fields) for v in obj]
    return obj


def main() -> int:
    t0 = time.time()
    checks = {}

    def gate(name, ok, detail):
        checks[name] = {"ok": bool(ok), "computed": True, "detail": detail}
        return bool(ok)

    art = None
    try:
        with open(ARTIFACT, encoding="utf-8") as f:
            art = json.load(f)
    except (OSError, ValueError):
        art = None
    gate("G1_artifact_loadable", art is not None, str(ARTIFACT))
    if art is None:
        report = _finalize(t0, checks, "FAIL")
        return _exit(report)

    # ---- G1 schema completeness -------------------------------------------
    missing_top = [k for k in REQUIRED_TOP if k not in art]
    vowels = art.get("vowels", {})
    missing_v = [v for v in VOWELS
                 if v not in vowels
                 or any(k not in vowels[v] for k in REQUIRED_VOWEL)]
    gate("G1_schema_complete",
         not missing_top and not missing_v and art.get("dr") == DR,
         f"missing_top={missing_top} missing_vowel_fields={missing_v} "
         f"dr_match={art.get('dr') == DR}")

    # ---- G2 + G3 per vowel (C3 applies to BOTH — pair members) ------------
    g2_rows, g2_ok, g3_ok = {}, True, True
    for v in VOWELS:
        vo = vowels.get(v, {})
        cands = vo.get("candidates", [])
        certified = vo.get("certified_members", [])
        sel = vo.get("selected_member", {})
        sel_id = sel.get("candidate_id")
        sel_cand = next((c for c in cands
                         if c.get("candidate_id") == sel_id), None)
        counts_ok = (len(cands) >= 1 and len(certified) >= 1
                     and all(cid in {c.get("candidate_id") for c in cands}
                             for cid in certified)
                     and bool(sel.get("rationale")))
        g3_ok &= counts_ok
        row = {"n_candidates": len(cands), "n_certified": len(certified),
               "selected": sel_id, "counts_ok": counts_ok}
        if sel_cand is None:
            row["selected_passes_C1_C5"] = False
            row["detail"] = "selected candidate missing from candidates"
            g2_ok = False
        else:
            cr = sel_cand.get("criteria", {})
            missing_cr = [k for k in REQUIRED_CRITERIA if k not in cr]
            c12c4 = all(cr.get(k, {}).get("pass") is True
                        for k in ("C1", "C2", "C4"))
            c3_ok = (cr.get("C3", {}).get("pass") is True
                     and cr.get("C3", {}).get("applicable") is True)
            row["selected_passes_C1_C5"] = bool(
                not missing_cr and c12c4 and c3_ok)
            row["criteria"] = {k: cr.get(k) for k in REQUIRED_CRITERIA}
            if not row["selected_passes_C1_C5"]:
                g2_ok = False
        g2_rows[v] = row
    # selected (oe,e) pair ratio >= 0.90, names both selections
    pair = art.get("baseline_oe_e_separation", {}).get("selected_pair")
    pair_ok = bool(pair and pair.get("ratio") is not None
                   and pair["ratio"] >= SEL_PAIR_RATIO_MIN
                   and pair.get("candidate_oe") == g2_rows["oe"]["selected"]
                   and pair.get("candidate_e") == g2_rows["e"]["selected"])
    g2_ok &= pair_ok
    gate("G2_selected_members_certified", g2_ok, g2_rows)
    gate("G3_counts_consistent", g3_ok,
         "candidates>=1, certified>=1, member ids consistent, rationale "
         "present per vowel")

    # ---- G4 oe-e improvement (first-run: no expected-value pin) -----------
    bl = art.get("baseline_oe_e_separation", {})
    reg_ratio = bl.get("registered_ratio_recomputed_live")
    gate("G4_oe_e_improvement",
         pair_ok and reg_ratio is not None,
         {"selected_pair": pair, "registered_ratio_recomputed_live":
          reg_ratio, "registered_ratio_expected":
          bl.get("registered_ratio_expected"),
          "registered_ratio_note": bl.get("registered_ratio_note"),
          "authority_hz": bl.get("authority_hz"),
          "min": SEL_PAIR_RATIO_MIN})

    # ---- G5 Stage-2 adoption semantics (DR §10) + read-only invariants ------
    # (a) three frozen baselines unchanged (adoption wrote only pcf1_yue.json)
    live = {"yue_identity_registry": _sha16_file(YUE_REG),
            "pcf1_cantonese_ext": _sha16_file(EXT_JSON),
            "pcf1_mandarin": _sha16_file(PCF1)}
    freeze = {"yue_identity_registry": YUE_REG_SHA16_FREEZE,
              "pcf1_cantonese_ext": EXT_SHA16_FREEZE,
              "pcf1_mandarin": PCF1_SHA16_FREEZE}
    art_ro = art.get("read_only_baselines_sha16", {})
    # The live file must equal the current freeze. The build-time record
    # must be that freeze or, for PCF-1 only, the pre-append file the pilot
    # was built against: three-way equality failed structurally from the
    # 2026-10-24 wave-1 append until 2026-12-12 (never a carrier change).
    accepted_at_build = {"pcf1_mandarin": {PCF1_SHA16_FREEZE,
                                           PCF1_SHA16_AT_PILOT_BUILD}}
    g5_ro = all(live[k] == freeze[k]
                and art_ro.get(k) in accepted_at_build.get(k, {freeze[k]})
                for k in freeze)
    # (b) carrier package == certified selected members (value comparison)
    g5_rows, g5_carrier = {}, False
    try:
        pkg = json.load(open(PCF1_YUE, encoding="utf-8"))
    except (OSError, ValueError):
        pkg = None
    if pkg is not None:
        g5_carrier = (
            pkg.get("schema") == "pcf1-yue/1.0"
            and pkg.get("dr") == DR
            and pkg.get("certified_set", {}).get("sha16") == _sha16_file(
                ARTIFACT))
        for v in VOWELS:
            sel_id = (vowels.get(v, {}).get("selected_member", {})
                      .get("candidate_id"))
            sel_cand = next(
                (c for c in vowels.get(v, {}).get("candidates", [])
                 if c.get("candidate_id") == sel_id), None)
            comp = pkg.get("components", {}).get(v, {})
            live_a19 = [float(x) for x in comp.get("a19_cm2", [])]
            sel_a19 = ([float(x) for x in sel_cand.get("a19", [])]
                       if sel_cand else None)
            ok = (sel_a19 is not None
                  and len(live_a19) == len(sel_a19) == 19
                  and live_a19 == sel_a19)
            g5_rows[v] = {"selected": sel_id, "candidate_id":
                          comp.get("candidate_id"), "match": bool(ok)}
            g5_carrier &= ok
    g5_ok = bool(g5_ro and g5_carrier)
    gate("G5_adoption_and_read_only_invariants", g5_ok,
         {"carrier_package": str(PCF1_YUE),
          "carrier_equals_selected_members": g5_carrier,
          "per_vowel": g5_rows,
          "read_only": {"live": live, "freeze_at_dr": freeze,
                        "artifact_at_build": art_ro, "ok": g5_ro}})

    # ---- G6 provenance --------------------------------------------------------
    prov_ok, prov_detail = True, {}
    for v in VOWELS:
        p = vowels.get(v, {}).get("provenance", {})
        need = ("instrument", "dr", "registered_a19",
                "registered_solver_picks_hz", "registered_d_id",
                "carrier_note")
        miss = [k for k in need if p.get(k) in (None, "")]
        idref = vowels.get(v, {}).get("identity_ref", {})
        miss += [k for k in ("authority", "prototype_hz",
                             "yue_registry_sha16", "reference_register_hz")
                 if idref.get(k) in (None, "")]
        sc = vowels.get(v, {}).get("start_carrier", {})
        miss += [k for k in ("a19", "source", "start_kind")
                 if sc.get(k) in (None, "")]
        prov_detail[v] = {"missing": miss}
        prov_ok &= not miss
    gate("G6_provenance_complete", prov_ok, prov_detail)

    # ---- G7 determinism (full rebuild, modulo strip fields) -------------------
    det_detail = {}
    try:
        with tempfile.TemporaryDirectory() as td:
            out2 = os.path.join(td, "rebuild.json")
            r = subprocess.run(
                [sys.executable, "-X", "utf8", BUILD, "--out", out2],
                capture_output=True, text=True, timeout=3600)
            if r.returncode != 0:
                det_ok = False
                det_detail = {"error": r.stderr[-800:] if r.stderr
                              else f"returncode {r.returncode}"}
            else:
                with open(out2, encoding="utf-8") as f:
                    art2 = json.load(f)
                fields = set(art.get("determinism_strip_fields", [])) | \
                    set(art2.get("determinism_strip_fields", []))
                s1 = _strip(art, fields)
                s2 = _strip(art2, fields)
                # PCF-1 lineage: the pilot was built on 2026-10-09 against
                # the pre-wave-1 PCF-1; the 2026-10-24 append (add-only) moved
                # the live file, so a rebuild records the new sha where the
                # committed artifact records the old one. Normalized for that
                # exact pair only, and only while the live file equals the
                # current freeze. Every other byte must match.
                lineage_paths = (
                    ("read_only_baselines_sha16", "pcf1_mandarin"),
                    ("vowels", "e", "identity_ref", "pcf1_sha16"),
                    ("vowels", "oe", "identity_ref", "pcf1_sha16"),
                )
                live_pcf1 = _sha16_file(PCF1)
                lineage_ok = live_pcf1 == PCF1_SHA16_FREEZE
                normalized = []
                for path in lineage_paths:
                    v1, v2 = s1, s2
                    for k in path[:-1]:
                        v1, v2 = v1[k], v2[k]
                    if v1[path[-1]] == v2[path[-1]]:
                        continue
                    if (lineage_ok and v1[path[-1]] == PCF1_SHA16_AT_PILOT_BUILD
                            and v2[path[-1]] == PCF1_SHA16_FREEZE):
                        normalized.append("/".join(path))
                    else:
                        lineage_ok = False
                if normalized:
                    for path in lineage_paths:
                        if "/".join(path) in normalized:
                            v1, v2 = s1, s2
                            for k in path[:-1]:
                                v1, v2 = v1[k], v2[k]
                            v1[path[-1]] = v2[path[-1]] = "PCF1_LINEAGE"
                j1 = json.dumps(s1, sort_keys=True)
                j2 = json.dumps(s2, sort_keys=True)
                det_ok = (j1 == j2) and lineage_ok
                det_detail = {
                    "strip_fields": sorted(fields),
                    "identical": det_ok,
                    "pcf1_lineage": {
                        "normalized_fields": normalized,
                        "live_pcf1_sha16": live_pcf1,
                        "committed_records": PCF1_SHA16_AT_PILOT_BUILD,
                        "rebuild_records": PCF1_SHA16_FREEZE,
                        "ok": lineage_ok,
                    },
                    "note": "compared canonical JSON of the stripped "
                            "artifact (sort_keys); bit-identical modulo "
                            "wall-clock fields and the PCF-1 lineage fields "
                            "= C5 PASS",
                }
                if not det_ok:
                    for i, (a, b) in enumerate(zip(j1, j2)):
                        if a != b:
                            det_detail["first_diff_at"] = i
                            det_detail["ctx1"] = j1[max(0, i - 80):i + 80]
                            det_detail["ctx2"] = j2[max(0, i - 80):i + 80]
                            break
                    det_detail["len1"], det_detail["len2"] = len(j1), len(j2)
    except Exception as exc:  # fail-closed
        det_ok = False
        det_detail = {"error": f"{type(exc).__name__}: {exc}"}
    gate("G7_determinism_rebuild_identical", det_ok, det_detail)

    report = _finalize(t0, checks,
                       "PASS" if all(c["ok"] for c in checks.values())
                       else "FAIL")
    return _exit(report)


def _finalize(t0, checks, verdict):
    report = {
        "phase": "Yue certified-realization-set gate — Stage-2 adoption "
                 "semantics (G5: pcf1_yue live a19 == selected members "
                 "+ three frozen read-only shas)",
        "dr": DR,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifact": ARTIFACT,
        "carrier_package": PCF1_YUE,
        "checks": checks,
        "n_checks": len(checks),
        "n_pass": sum(1 for c in checks.values() if c["ok"]),
        "verdict": verdict,
        "scope_note": "post-adoption (DR §10, owner authorization "
                      "2026-10-09): the production yue carrier "
                      "(pcf1_yue.json) must equal the certified set's "
                      "selected members for the pilot pair (oe, e); "
                      "registry/ext/Mandarin-PCF-1 stay read-only; "
                      "uncertified yue vowels keep their prior carriers "
                      "(registered limitation)",
        "runtime_s": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    return report


def _exit(report):
    print(f"verify_yue_certified_realization_set: {report['verdict']} "
          f"({report['n_pass']}/{report['n_checks']} checks) "
          f"[{report['runtime_s']}s]")
    for name, c in report["checks"].items():
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {name}")
    print("->", OUT)
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
