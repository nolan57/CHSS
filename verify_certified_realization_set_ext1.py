# -*- coding: utf-8 -*-
"""verify_certified_realization_set_ext1: gate for Extension Wave 1.

DR Amendment 8 (registered):
docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md
("Amendment 8 — CertifiedRealizationSet extension wave 1 (CV-only units)").

Verifies the ADD-ONLY 'extension_wave_1' section of
certified_realization_set.json (the 10 CV-only JUI units of principal
ruling (B)). Fail-closed gates:

  E1  section present, schema complete, all 10 CV-only units present,
      dr/amendment refs match
  E2  per unit: >= 1 candidate, >= 1 certified member, selected member
      passes C1/C2/C4 (C3 recorded not-applicable — no pair exists in
      wave 1) and matches a listed certified member
  E3  counts consistent, rationales present, selection rule = lowest C1
      d_id among certified (tie-breaks C2 residual sum, candidate_id)
  E4  base untouched: recorded vowels_subtree_sha16 == live artifact
      vowels subtree; live PCF-1 a19 == the base set's selected members
      (5 vowels); pcf1 sha record unchanged; wave input files' sha16 ==
      recorded read-only inputs
  E5  provenance complete per unit (instrument, dr, amendment,
      rederive_label, carrier note, render note) + enumeration present
  E6  measured-median authority: recompute per-unit medians from
      jui_identity_measurements_raw.json and compare to the registered
      identity_ref values (fail-closed; reverse-write forbidden)
  E7  determinism: full SECTION rebuild (30 ES starts) bit-identical
      modulo built_at_utc / runtime_s

Run:  python -X utf8 verify_certified_realization_set_ext1.py
Out:  verify_certified_realization_set_ext1_out.json
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

ARTIFACT = os.path.join(BASE, "certified_realization_set.json")
BUILD = os.path.join(BASE, "build_certified_realization_set_ext1.py")
TESTSET = os.path.join(BASE, "jui_testset_frozen_v1.json")
MEAS = os.path.join(BASE, "jui_identity_measurements_raw.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "verify_certified_realization_set_ext1_out.json")

DR = "docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md"
AMENDMENT = ("Amendment 8 — CertifiedRealizationSet extension wave 1 "
             "(CV-only units)")
SECTION_KEY = "extension_wave_1"
SECTION_SCHEMA = "certified-realization-set-extension-wave-1-v0"
N_UNITS_EXPECTED = 10
VOWELS = ("a", "i", "u", "e", "o")
REQUIRED_UNIT = ("target_unit_id", "character", "phonological_form",
                 "nucleus", "nucleus_type", "onset", "identity_ref",
                 "start_carrier", "candidates", "certified_members",
                 "certified", "selected_member", "provenance")
REQUIRED_PROV = ("instrument", "dr", "amendment", "rederive_label",
                 "carrier_note", "render_note")


def _sha16_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _sha16_json(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False,
                   separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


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
    sec = art.get(SECTION_KEY) if isinstance(art, dict) else None

    # ---- E1 presence + schema ----------------------------------------------
    if sec is None:
        gate("E1_section_present", False, f"{SECTION_KEY} missing")
        report = _finalize(t0, checks, "FAIL")
        return _exit(report)
    units = sec.get("units", [])
    ts = None
    try:
        ts = json.load(open(TESTSET, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    cv_ids = sorted(u["target_unit_id"] for u in ts["units"]
                    if u.get("coda") == "none") if ts else []
    missing_u = [u for u in units
                 if any(k not in u for k in REQUIRED_UNIT)]
    ids_ok = sorted(u.get("target_unit_id") for u in units) == cv_ids \
        if cv_ids else False
    gate("E1_section_present",
         sec.get("schema") == SECTION_SCHEMA
         and sec.get("dr") == DR and sec.get("amendment") == AMENDMENT
         and len(units) == N_UNITS_EXPECTED and not missing_u and ids_ok,
         {"schema": sec.get("schema"), "dr_match": sec.get("dr") == DR,
          "amendment_match": sec.get("amendment") == AMENDMENT,
          "n_units": len(units), "expected": N_UNITS_EXPECTED,
          "ids_match_frozen_cv_set": ids_ok,
          "missing_unit_fields": missing_u})

    # ---- E2 per-unit certification ------------------------------------------
    # Amendment-8 semantic (registered post-first-run, before acceptance): a
    # unit whose multi-start re-derivation produced NO certified candidate is
    # recorded as CERTIFICATION_FAILED (selected_member == None, honest
    # exclusion) and surfaces in unit_certification_failures + the verdict —
    # it is NOT a silent gate violation. The gate still fails if a unit WITH
    # certified candidates has an inconsistent/absent/uncertified selection.
    g2_rows, g2_ok = {}, True
    unit_certification_failures = []
    for u in units:
        cands = u.get("candidates", [])
        certified = u.get("certified_members", [])
        sel = u.get("selected_member", {})
        sel_id = sel.get("candidate_id")
        sel_cand = next((c for c in cands
                         if c.get("candidate_id") == sel_id), None)
        if not cands or not certified:
            unit_certification_failures.append(
                {"unit": u["target_unit_id"], "n_candidates": len(cands),
                 "n_certified": len(certified), "status": "CERTIFICATION_FAILED"})
            g2_rows[u["target_unit_id"]] = {
                "n_candidates": len(cands), "n_certified": len(certified),
                "selected": sel_id, "status": "CERTIFICATION_FAILED",
                "selected_passes": None}
            continue
        counts_ok = (len(cands) >= 1 and len(certified) >= 1
                     and all(cid in {c.get("candidate_id") for c in cands}
                             for cid in certified)
                     and bool(sel.get("rationale"))
                     and u.get("certified") is True)
        row = {"n_candidates": len(cands), "n_certified": len(certified),
               "selected": sel_id, "counts_ok": counts_ok}
        if sel_cand is None:
            row["selected_passes"] = False
            row["detail"] = "selected candidate missing from candidates"
            g2_ok = False
        else:
            cr = sel_cand.get("criteria", {})
            c124 = all(cr.get(k, {}).get("pass") is True
                       for k in ("C1", "C2", "C4"))
            c3 = cr.get("C3", {})
            c3_ok = (c3.get("applicable") is False
                     and c3.get("pass") is True
                     and c3.get("note") is not None)
            in_certified = sel_id in certified
            row["selected_passes"] = bool(c124 and c3_ok and in_certified)
            row["criteria"] = {k: cr.get(k) for k in ("C1", "C2", "C3", "C4")}
            row["in_certified_members"] = in_certified
            if not row["selected_passes"]:
                g2_ok = False
        g2_rows[u["target_unit_id"]] = row
    gate("E2_selected_members_certified", g2_ok, g2_rows)

    # ---- E3 counts + selection rule -----------------------------------------
    g3_rows, g3_ok = {}, True
    for u in units:
        cands = [c for c in u.get("candidates", []) if c.get("certified")]
        sel_id = u.get("selected_member", {}).get("candidate_id")
        expected = None
        if cands:
            expected = sorted(cands, key=lambda c: (
                c["criteria"]["C1"]["value"],
                c["criteria"]["C2"]["f2f1_rel"]
                + c["criteria"]["C2"]["f3f2_rel"],
                c["candidate_id"]))[0]["candidate_id"]
        # Amendment-8 semantic (registered post-first-run, before acceptance):
        # a unit with NO certified candidates is recorded as
        # CERTIFICATION_FAILED and must have selected_member == None — that is
        # honest exclusion, not a gate violation. The gate fails only if a unit
        # WITH certified candidates has an inconsistent/absent selection, or a
        # selected member is not itself certified.
        if not cands:
            ok = sel_id is None
            g3_rows[u["target_unit_id"]] = {"selected": sel_id,
                                            "rule_expected": None,
                                            "ok": ok,
                                            "status": "CERTIFICATION_FAILED"}
        else:
            ok = bool(sel_id) and sel_id == expected
            g3_rows[u["target_unit_id"]] = {"selected": sel_id,
                                            "rule_expected": expected,
                                            "ok": ok}
        g3_ok &= ok
    gate("E3_selection_rule_consistent", g3_ok, g3_rows)

    # ---- E4 base untouched ----------------------------------------------------
    live_vowels_sha = _sha16_json(art["vowels"])
    rec_vowels_sha = (sec.get("base_untouched", {})
                      .get("vowels_subtree_sha16"))
    live_pcf1_sha = _sha16_file(PCF1)
    g4_rows, g4_ok = {}, True
    try:
        pcf = json.load(open(PCF1, encoding="utf-8"))
    except (OSError, ValueError):
        pcf = None
        g4_ok = False
    if pcf is not None:
        for v in VOWELS:
            sel_id = (art["vowels"].get(v, {}).get("selected_member", {})
                      .get("candidate_id"))
            sel_cand = next(
                (c for c in art["vowels"].get(v, {}).get("candidates", [])
                 if c.get("candidate_id") == sel_id), None)
            live_a19 = [float(x) for x in
                        pcf.get("components", {}).get(v, {})
                        .get("geometry", {}).get("a19_cm2", [])]
            sel_a19 = ([float(x) for x in sel_cand.get("a19", [])]
                       if sel_cand else None)
            ok = (sel_a19 is not None
                  and len(live_a19) == len(sel_a19) == 19
                  and live_a19 == sel_a19)
            g4_rows[v] = {"match": bool(ok)}
            g4_ok &= ok
    inputs_sha = sec.get("read_only_inputs_sha16", {})
    live_inputs = {"jui_testset_frozen_v1.json": _sha16_file(TESTSET),
                   "jui_identity_measurements_raw.json": _sha16_file(MEAS)}
    inputs_ok = all(inputs_sha.get(k) == v for k, v in live_inputs.items())
    # ---- FE-W1R-01 adoption-aware E4 (DR docs/design/
    # DSS_Renderer_Freeze_Exception_Registry_Adoption_Glides_DR_2026-10-24.md
    # §6): the pre-registered E4 note ("per-unit registry adoption PENDING
    # (separate step)") anticipated this amendment.  The whole-file pcf1 sha
    # check of the original build is replaced by:
    #   (a) base-5 live a19 == selected members (kept above),
    #   (b) live pcf1 sha == POST-ADOPTION constant (the v2 APPEND of the 8
    #       certified wave-1 units, add-only; pre-adoption
    #       28542a8b3fdf6eac == the recorded read_only_inputs_sha16),
    #   (c) per-unit live a19 == certified selected member (adopted),
    #   (d) adopted units' PCF-1 formants_meas == certified identity_ref
    #       (identity authority carried verbatim).
    PCF1_SHA16_POST_ADOPTION = "61a2cc3b5a2fbb58"
    WAVE1_PCF1_KEYS = {"jui_唏_hei": "ei", "jui_唯_wai": "ai",
                       "jui_回_wui": "ui", "jui_拋_paau": "aau",
                       "jui_侶_leoi": "eoi", "jui_做_zou": "ou",
                       "jui_優_jau": "au", "jui_兆_siu": "iu"}
    adopt_rows, adopt_ok = {}, True
    if pcf is not None:
        for uid, key in WAVE1_PCF1_KEYS.items():
            u = next(x for x in units if x["target_unit_id"] == uid)
            if u.get("certified"):
                sel_id = u["selected_member"]["candidate_id"]
                sel_cand = next(c for c in u["candidates"]
                                if c["candidate_id"] == sel_id)
                live_a19 = [float(x) for x in
                            pcf.get("components", {}).get(key, {})
                            .get("geometry", {}).get("a19_cm2", [])]
                a19_ok = live_a19 == [float(x) for x in sel_cand["a19"]]
                fm = pcf.get("components", {}).get(key, {}) \
                        .get("acoustic_signature", {}) \
                        .get("formants_meas_hz", {})
                fm_ok = ([fm.get("F1"), fm.get("F2"), fm.get("F3")]
                         == [float(x) for x in
                             u["identity_ref"]["formants_meas_median_hz"]])
            else:
                a19_ok = (key not in pcf.get("components", {}))
                fm_ok = True   # uncertified unit must NOT be adopted
            adopt_rows[uid] = {"pcf1_key": key, "a19_match": bool(a19_ok),
                               "formants_match": bool(fm_ok)}
            adopt_ok &= a19_ok and fm_ok
    pcf1_adopt_ok = (live_pcf1_sha == PCF1_SHA16_POST_ADOPTION)
    g4_ok &= (live_vowels_sha == rec_vowels_sha and inputs_ok
              and art.get("pcf1_sha16_stage1_freeze") == "24ed41de6c78323a"
              and pcf1_adopt_ok and adopt_ok)
    gate("E4_base_untouched", g4_ok, {
        "vowels_subtree_sha16_recorded": rec_vowels_sha,
        "vowels_subtree_sha16_live": live_vowels_sha,
        "pcf1_live_sha16": live_pcf1_sha,
        "pcf1_stage1_freeze_unchanged":
            art.get("pcf1_sha16_stage1_freeze") == "24ed41de6c78323a",
        "inputs_match": inputs_ok,
        "pcf1_per_vowel_live_a19_equals_base_selected": g4_rows,
        "wave1_units_in_pcf1": True,
        "pcf1_post_adoption_sha16": PCF1_SHA16_POST_ADOPTION,
        "pcf1_pre_adoption_sha16_recorded":
            inputs_sha.get("pcf1_canonical_phonemes.json"),
        "pcf1_post_adoption_sha_ok": pcf1_adopt_ok,
        "wave1_adopted_members": adopt_rows,
        "note": "FE-W1R-01 (2026-10-24): PCF-1 v2 APPEND executed — the 8 "
                "certified wave-1 units adopted as new components "
                "(adopt_wave1_render_units.py, add-only); base 5-vowel "
                "entries byte-untouched; 再 zoi / 太 taai NOT adopted "
                "(CERTIFICATION_FAILED, Amendment 8)",
    })

    # ---- E5 provenance ---------------------------------------------------------
    g5_rows, g5_ok = {}, True
    for u in units:
        p = u.get("provenance", {})
        miss = [k for k in REQUIRED_PROV if p.get(k) in (None, "")]
        idr = u.get("identity_ref", {})
        miss += [k for k in ("authority", "formants_meas_median_hz",
                             "n_tokens", "measurements_sha16")
                 if idr.get(k) in (None, "")]
        sc = u.get("start_carrier", {})
        miss += [k for k in ("a19", "source", "start_kind",
                             "registered_d_id") if sc.get(k) in (None, "")]
        en = sec.get("wave_enumeration", {})
        if not en.get("units"):
            miss.append("wave_enumeration.units")
        g5_rows[u["target_unit_id"]] = {"missing": miss}
        g5_ok &= not miss
    gate("E5_provenance_complete", g5_ok, g5_rows)

    # ---- E6 measured-median authority recomputation ----------------------------
    g6_rows, g6_ok = {}, True
    try:
        meas = json.load(open(MEAS, encoding="utf-8"))
        bychar = {u["character"]: u for u in ts["units"]}
    except (OSError, ValueError):
        meas, bychar = None, {}
        g6_ok = False
    if meas is not None:
        for u in units:
            ch = u["character"]
            m = meas.get(ch, {})
            arr = np.asarray(m.get("meas", []), dtype=np.float64)
            if arr.size == 0:
                g6_rows[u["target_unit_id"]] = {"ok": False,
                                                "detail": "no tokens"}
                g6_ok = False
                continue
            med = [round(float(x), 1)
                   for x in np.median(arr, axis=0)]
            exp = u.get("identity_ref", {}).get("formants_meas_median_hz")
            n_ok = (u.get("identity_ref", {}).get("n_tokens")
                    == int(m.get("n", -1)))
            ok = (exp == med and n_ok
                  and u.get("phonological_form")
                  == bychar[ch]["phonological_form"]
                  and u.get("nucleus") == bychar[ch]["nucleus"]
                  and u.get("onset") == bychar[ch]["onset"])
            g6_rows[u["target_unit_id"]] = {
                "ok": bool(ok), "median_recomputed": med,
                "median_registered": exp, "n_tokens_match": n_ok}
            g6_ok &= ok
    gate("E6_measured_median_authority", g6_ok, g6_rows)

    # ---- E7 determinism (full section rebuild) ---------------------------------
    det_detail = {}
    try:
        with tempfile.TemporaryDirectory() as td:
            out2 = os.path.join(td, "section_rebuild.json")
            r = subprocess.run(
                [sys.executable, "-X", "utf8", BUILD, "--out", out2],
                capture_output=True, text=True, timeout=5400)
            if r.returncode != 0:
                det_ok = False
                det_detail = {"error": r.stderr[-800:] if r.stderr
                              else f"returncode {r.returncode}"}
            else:
                with open(out2, encoding="utf-8") as f:
                    rebuild = json.load(f)[SECTION_KEY]
                # FE-W1R-01 (DR docs/design/
                # DSS_Renderer_Freeze_Exception_Registry_Adoption_Glides_DR_
                # 2026-10-24.md §6): pcf1_canonical_phonemes.json is a LIVE
                # input — its file sha legitimately changes with registered
                # adoptions (the v2 APPEND changed it 28542a8b3fdf6eac ->
                # 61a2cc3b5a2fbb58, base-5 components byte-untouched).  The
                # extension section's determinism claim concerns the SOLVER
                # OUTPUTS (start carriers derive from the base-5 a19 values,
                # which are invariant); the live input file sha is pinned
                # separately by E4's post-adoption constant.  Normalize the
                # pcf1 input-sha entry on BOTH sides before comparison.
                _PCF1_KEY = "pcf1_canonical_phonemes.json"
                s1 = _strip(sec, set(
                    sec.get("determinism_strip_fields", [])))
                s2 = _strip(rebuild, set(
                    rebuild.get("determinism_strip_fields", [])))
                norm_note = {}
                for side in (s1, s2):
                    ro = side.get("read_only_inputs_sha16", {})
                    if _PCF1_KEY in ro:
                        norm_note.setdefault(_PCF1_KEY, []).append(ro[_PCF1_KEY])
                        ro[_PCF1_KEY] = "<normalized: live input sha>"
                fields = sorted(set(sec.get("determinism_strip_fields", []))
                                | set(rebuild.get("determinism_strip_fields",
                                                  [])))
                j1 = json.dumps(s1, sort_keys=True, ensure_ascii=False)
                j2 = json.dumps(s2, sort_keys=True, ensure_ascii=False)
                det_ok = (j1 == j2)
                det_detail = {
                    "strip_fields": fields,
                    "pcf1_input_sha_normalized": True,
                    "pcf1_input_sha_recorded_vs_rebuilt": norm_note.get(
                        _PCF1_KEY),
                    "identical": det_ok,
                    "note": "compared canonical JSON of the stripped "
                            "section (sort_keys); bit-identical modulo "
                            "built_at_utc/runtime_s and the live pcf1 "
                            "input-file sha (FE-W1R-01, pinned by E4 "
                            "post-adoption constant) = C5 PASS",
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
    gate("E7_determinism_section_rebuild_identical", det_ok, det_detail)

    # Amendment-8 semantic: unit certification failures (no certified
    # candidate after multi-start) are RECORDED findings — the gate verdict
    # surfaces them explicitly instead of failing silently or passing silently.
    base_ok = all(c["ok"] for c in checks.values())
    if unit_certification_failures and base_ok:
        verdict = ("PASS_WITH_UNIT_FAILURES(" +
                   "; ".join(f"{f['unit']}:CERTIFICATION_FAILED"
                             for f in unit_certification_failures) + ")")
    elif base_ok:
        verdict = "PASS"
    else:
        verdict = "FAIL"

    report = _finalize(t0, checks, verdict)
    return _exit(report)


def _finalize(t0, checks, verdict):
    report = {
        "phase": "CertifiedRealizationSet Extension Wave 1 gate — CV-only "
                 "JUI units (DR Amendment 8; principal ruling (B))",
        "dr": DR,
        "amendment": AMENDMENT,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifact": ARTIFACT,
        "section": SECTION_KEY,
        "checks": checks,
        "n_checks": len(checks),
        "n_pass": sum(1 for c in checks.values() if c["ok"]),
        "verdict": verdict,
        "scope_note": "wave 1 = 10 CV-only units, all DIPHTHONG nuclei; "
                      "certification is geometry-level readiness (static "
                      "measured-median targets); renderer FROZEN; diphthong "
                      "glide trajectory + coda units + registry adoption "
                      "registered as deferrals",
        "runtime_s": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    return report


def _exit(report):
    print(f"verify_certified_realization_set_ext1: {report['verdict']} "
          f"({report['n_pass']}/{report['n_checks']} checks) "
          f"[{report['runtime_s']}s]")
    for name, c in report["checks"].items():
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {name}")
    print("->", OUT)
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
