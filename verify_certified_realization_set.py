# -*- coding: utf-8 -*-
"""verify_certified_realization_set: Stage-1 gate for the normative
closed-loop certification artifact.

DR (PRE-REGISTERED, §5):
docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md

Fail-closed gates:
  G1  artifact exists, schema complete, all 5 vowels present
  G2  per vowel: >= 1 candidate, >= 1 certified member, selected member
      passes C1-C5 (C3 n/a for a/i/u; selected (e,o) pair ratio >= 0.90)
  G3  candidate / certified counts recorded and consistent
  G4  e-o improvement demonstrated: selected pair ratio >= 0.90 AND the
      registered baseline recorded (recomputed live = 0.524)
  G5  PCF-1 live a19 == selected members of the certified set (Stage-2
      adoption semantics, per-vowel value comparison, fail-closed).
      Pre-adoption (Stage 1) this gate pinned the PCF-1 sha to
      24ed41de6c78323a; after the DR-sanctioned Stage-2 ADOPTION
      (DR §1 Stage 2, 2026-10-05; prior freeze anchor 24ed41de6c78323a)
      the gate verifies that the live pcf1_canonical_phonemes.json
      geometry carrier equals the certified set's selected members.
  G6  provenance complete (instrument, DR ref, registered values, authority)
  G7  determinism: full rebuild bit-identical modulo the declared
      determinism_strip_fields (built_at_utc, runtime_s, and the
      post-adoption volatile pcf1_sha16_at_build provenance field).
      Extension sections (DR Amendment 8 'extension_wave_1' and any
      future 'extension_*') are excluded here — add-only content
      managed and determinism-gated by the ext1 gate
      (verify_certified_realization_set_ext1.py).

Stage-2 scope: PCF-1 carries the adopted certified geometry (DR-sanctioned
change to the frozen artifact); this gate certifies that the production
carrier and the OFFLINE certified artifact stay locked together.

Run:  python -X utf8 verify_certified_realization_set.py
Out:  verify_certified_realization_set_out.json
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

ARTIFACT = os.path.join(BASE, "certified_realization_set.json")
BUILD = os.path.join(BASE, "build_certified_realization_set.py")
OUT = os.path.join(BASE, "verify_certified_realization_set_out.json")

DR = "docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md"
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
# Stage-1 freeze anchor (historical, traceability only since the Stage-2
# ADOPTION of 2026-10-05 updated the PCF-1 geometry carrier per the DR).
PCF1_SHA16_STAGE1_FREEZE = "24ed41de6c78323a"
VOWELS = ("a", "i", "u", "e", "o")
C3_NOT_APPLICABLE = ("a", "i", "u")

SEL_PAIR_RATIO_MIN = 0.90
BASELINE_RATIO_EXPECTED = 0.524

REQUIRED_TOP = ("schema", "dr", "determinism_strip_fields",
                "baseline_eo_separation", "vowels",
                "refit_protocol", "certification_thresholds",
                "pcf1_sha16_stage1_freeze", "pcf1_sha16_at_build")
REQUIRED_VOWEL = ("identity_ref", "candidates", "certified_members",
                  "selected_member", "provenance")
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

    # ---- G2 + G3 per vowel -------------------------------------------------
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
            if v in C3_NOT_APPLICABLE:
                c3_ok = (cr.get("C3", {}).get("pass") is True
                         and cr.get("C3", {}).get("applicable") is False)
            else:
                c3_ok = cr.get("C3", {}).get("pass") is True
            row["selected_passes_C1_C5"] = bool(
                not missing_cr and c12c4 and c3_ok)
            row["criteria"] = {k: cr.get(k) for k in REQUIRED_CRITERIA}
            if not row["selected_passes_C1_C5"]:
                g2_ok = False
        g2_rows[v] = row
    # selected (e,o) pair ratio >= 0.90
    pair = art.get("baseline_eo_separation", {}).get("selected_pair")
    pair_ok = bool(pair and pair.get("ratio") is not None
                   and pair["ratio"] >= SEL_PAIR_RATIO_MIN
                   and pair.get("candidate_e") == g2_rows["e"]["selected"]
                   and pair.get("candidate_o") == g2_rows["o"]["selected"])
    g2_ok &= pair_ok
    gate("G2_selected_members_certified", g2_ok, g2_rows)
    gate("G3_counts_consistent", g3_ok,
         "candidates>=1, certified>=1, member ids consistent, rationale "
         "present per vowel")

    # ---- G4 e-o improvement -------------------------------------------------
    bl = art.get("baseline_eo_separation", {})
    reg_ratio = bl.get("registered_ratio_recomputed_live")
    gate("G4_eo_improvement",
         pair_ok and reg_ratio is not None
         and abs(reg_ratio - BASELINE_RATIO_EXPECTED) <= 0.01,
         {"selected_pair": pair, "registered_ratio_recomputed_live":
          reg_ratio, "registered_ratio_expected": BASELINE_RATIO_EXPECTED,
          "authority_hz": bl.get("authority_hz"),
          "min": SEL_PAIR_RATIO_MIN})

    # ---- G5 PCF-1 live a19 == selected members (Stage-2 adoption semantics) --
    live_sha = _sha16_file(PCF1)
    g5_rows, g5_ok = {}, True
    try:
        pcf = json.load(open(PCF1, encoding="utf-8"))
    except (OSError, ValueError):
        pcf = None
        g5_ok = False
    if pcf is not None:
        for v in VOWELS:
            sel_id = (vowels.get(v, {}).get("selected_member", {})
                      .get("candidate_id"))
            sel_cand = next(
                (c for c in vowels.get(v, {}).get("candidates", [])
                 if c.get("candidate_id") == sel_id), None)
            live_a19 = [float(x) for x in
                        pcf.get("components", {}).get(v, {})
                        .get("geometry", {}).get("a19_cm2", [])]
            sel_a19 = ([float(x) for x in sel_cand.get("a19", [])]
                       if sel_cand else None)
            ok = (sel_a19 is not None
                  and len(live_a19) == len(sel_a19) == 19
                  and live_a19 == sel_a19)
            g5_rows[v] = {"selected": sel_id, "match": bool(ok)}
            g5_ok &= ok
    gate("G5_pcf1_live_a19_equals_selected_members", g5_ok,
         {"live_sha16": live_sha,
          "stage1_freeze_sha16": PCF1_SHA16_STAGE1_FREEZE,
          "artifact_at_build": art.get("pcf1_sha16_at_build"),
          "artifact_stage1_freeze": art.get("pcf1_sha16_stage1_freeze"),
          "per_vowel": g5_rows})

    # ---- G6 provenance --------------------------------------------------------
    prov_ok, prov_detail = True, {}
    for v in VOWELS:
        p = vowels.get(v, {}).get("provenance", {})
        need = ("instrument", "dr", "registered_a19",
                "registered_solver_picks_hz", "registered_d_id",
                "pcf1_note")
        miss = [k for k in need if p.get(k) in (None, "",)]
        idref = vowels.get(v, {}).get("identity_ref", {})
        miss += [k for k in ("formants_meas_hz", "geo_lib_npz_sha16",
                             "pcf1_sha16", "reference_register_hz")
                 if idref.get(k) in (None, "")]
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
                # Extension Wave 1 (DR Amendment 8): 'extension_wave_1' is
                # an ADD-ONLY section managed by
                # build_certified_realization_set_ext1.py /
                # verify_certified_realization_set_ext1.py. The base builder
                # does not produce it — exclude it (and any other
                # extension_* sections) from the base-rebuild comparison;
                # its own determinism is gated by the ext1 gate.
                ext1 = art.pop("extension_wave_1", None)
                art2.pop("extension_wave_1", None)
                for k in [k for k in art if k.startswith("extension_")]:
                    art.pop(k)
                    art2.pop(k, None)
                fields = set(art.get("determinism_strip_fields", [])) | \
                    set(art2.get("determinism_strip_fields", []))
                s1 = _strip(art, fields)
                s2 = _strip(art2, fields)
                j1 = json.dumps(s1, sort_keys=True)
                j2 = json.dumps(s2, sort_keys=True)
                det_ok = (j1 == j2)
                det_detail = {
                    "strip_fields": sorted(fields),
                    "identical": det_ok,
                    "rebuild_sha16_inputs": None,
                    "note": "compared canonical JSON of the stripped "
                            "artifact (sort_keys); bit-identical modulo "
                            "wall-clock fields = C5 PASS",
                }
                if not det_ok:
                    # locate first difference for the evidence chain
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
        "phase": "CertifiedRealizationSet gate — Stage-2 adoption semantics "
                 "(G5: PCF-1 live a19 == selected members)",
        "dr": DR,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifact": ARTIFACT,
        "pcf1_sha16_stage1_freeze": PCF1_SHA16_STAGE1_FREEZE,
        "checks": checks,
        "n_checks": len(checks),
        "n_pass": sum(1 for c in checks.values() if c["ok"]),
        "verdict": verdict,
        "scope_note": "post-adoption: the production PCF-1 geometry carrier "
                      "must equal the certified set's selected members "
                      "(DR-sanctioned Stage-2 adoption, 2026-10-05; prior "
                      "Stage-1 freeze anchor 24ed41de6c78323a)",
        "runtime_s": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    return report


def _exit(report):
    print(f"verify_certified_realization_set: {report['verdict']} "
          f"({report['n_pass']}/{report['n_checks']} checks) "
          f"[{report['runtime_s']}s]")
    for name, c in report["checks"].items():
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {name}")
    print("->", OUT)
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
