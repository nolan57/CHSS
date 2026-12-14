# -*- coding: utf-8 -*-
"""build_certified_realization_set: Stage-1 normative closed-loop build.

DR (PRE-REGISTERED): docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md
Blueprint: docs/reports/DSS_Development_Alignment_Review_Normative_Closed_Loop_2026-10-05.md §4

For each vowel (a/i/u/e/o):
  multi-start 19-dof B-spline re-derivation against the FIXED normative
  identity (geo-lib formants_meas) on the primary waveguide instrument
  (geometry_recertification.rederive), then C1-C5 certification
  (geometry_recertification.certify) into a CertifiedRealizationSet artifact.

STAGE-1 INVARIANTS:
  - PCF-1 is READ-ONLY (its sha is recorded and must stay 24ed41de6c78323a);
    the registered values appear in the artifact FOR DIFF ONLY.
  - Nothing here is imported by any runtime module; render behavior is
    UNCHANGED. Adoption is Stage 2 (separate, later, gated).
  - Ratio-class criteria only (Master Plan §1.2 #1; no absolute-dB targets).
  - A certification failure on some vowel is a finding — recorded, never
    forced (the artifact stays valid with fewer certified members).

Deterministic: seeded multi-start ES (rederive.seed_for) + deterministic
waveguide instrument. Rebuild == bit-identical modulo DETERMINISM_STRIP_FIELDS.

Run:  python -X utf8 build_certified_realization_set.py [--out PATH]
Out:  certified_realization_set.json
"""
from __future__ import annotations
from pathlib import Path

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Sequence

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from geometry_recertification import certify as cert
from geometry_recertification import rederive
from geometry_recertification.rederive import DETERMINISM_STRIP_FIELDS

VOWELS = ["a", "i", "u", "e", "o"]
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
PCF1_SHA16_STAGE1_FREEZE = "24ed41de6c78323a"   # Stage-1 invariant

# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): PCF-1 now carries the adopted certified
# geometry (prior PCF-1 sha 24ed41de6c78323a). The RE-DERIVATION BASELINE
# stays the Stage-1 registered a19 (pre-adoption PCF-1 values, frozen here
# for rebuild determinism / C5); the same values are kept for diff in the
# artifact provenance (registered_a19).
REGISTERED_A19_STAGE1_FREEZE = {
    'a': [0.000116, 9.7e-05, 0.000111, 0.000111, 0.000114, 0.000117, 0.000127, 0.000131, 0.000146, 0.000166, 0.000193, 0.000214, 0.000249, 0.000289, 0.000324, 0.0004, 0.000449, 0.000562, 0.000465],
    'i': [0.000131, 0.000133, 0.000146, 0.000155, 0.000159, 0.000157, 0.000156, 0.000155, 0.000161, 0.000169, 0.000177, 0.00018, 0.000183, 0.000187, 0.000202, 0.00025, 0.000305, 0.000391, 0.00036],
    'u': [0.000162, 0.000171, 0.000182, 0.000187, 0.00018, 0.000161, 0.000139, 0.000122, 0.000136, 0.000167, 0.000202, 0.000225, 0.000237, 0.000238, 0.00023, 0.000257, 0.000279, 0.000369, 0.000294],
    'e': [0.000127, 0.000128, 0.000141, 0.000147, 0.000148, 0.000143, 0.000139, 0.000137, 0.000146, 0.000168, 0.000191, 0.000208, 0.000225, 0.000241, 0.000257, 0.000315, 0.000363, 0.00047, 0.000391],
    'o': [0.000131, 0.000125, 0.000139, 0.000138, 0.000134, 0.000126, 0.000118, 0.000115, 0.000128, 0.000165, 0.000206, 0.000243, 0.000273, 0.000303, 0.000313, 0.000361, 0.00039, 0.000506, 0.000381],
}
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT_DEFAULT = os.path.join(BASE, "certified_realization_set.json")

DR = "docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md"
INSTRUMENT = ("dynamic_coarticulation.transition_model."
              "_WaveguideFormantSolver (runtime KL waveguide, impulse "
              "transfer, 80-8000 Hz / 10 Hz grid, envelope-maxima picker n=3)")
REFERENCE_REGISTER_HZ = 385.0   # c3_re natural register; solver is
# F0-independent by construction — recorded for provenance only (DR §2)


def _sha16_file(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _dedup_key(a19: Sequence) -> tuple:
    return tuple(round(float(v), 12) for v in a19)


def _f2(p):
    return None if p is None or p[1] is None else float(p[1])


def _fmt_picks(p):
    return None if p is None else [None if x is None else round(float(x), 1)
                                   for x in p]


def main() -> int:
    t0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    args = ap.parse_args()

    import torch  # noqa: F401  (adapter + waveguide are torch-backed)
    from dss_kan.model import GeometryAdapter
    from dynamic_coarticulation.transition_model import _WaveguideFormantSolver
    from identity_factory.identity_set import d_id

    # ---- authority + registered carrier (BOTH read-only) ------------------
    pcf1_sha = _sha16_file(PCF1)
    geo_sha = _sha16_file(GEO_LIB)
    pcf1 = json.load(open(PCF1, encoding="utf-8"))
    z = np.load(GEO_LIB, allow_pickle=True)
    fm = {v: np.asarray(z["formants_meas"].item()[v], dtype=np.float64)
          for v in VOWELS}
    # Stage-2: base = frozen Stage-1 registered a19 (live PCF-1 now
    # carries the adopted geometry; the baseline must not move)
    a19_reg = {v: np.asarray(REGISTERED_A19_STAGE1_FREEZE[v],
                             dtype=np.float64) for v in VOWELS}

    adapter = GeometryAdapter()
    B = adapter.B.detach().cpu().numpy().astype(np.float64)  # (44, 19)

    solver = _WaveguideFormantSolver()

    # ---- registered baseline (recomputed live, for diff only) -------------
    reg_a44 = {v: np.clip(B @ a19_reg[v], rederive.AREA_MIN, rederive.AREA_MAX)
               for v in VOWELS}
    _reg_list = solver.formants_many(
        [tuple(float(x) for x in reg_a44[v]) for v in VOWELS])
    reg_picks = {v: p for v, p in zip(VOWELS, _reg_list)}

    auth_sep = float(abs(fm["e"][1] - fm["o"][1]))
    reg_sep = (None if _f2(reg_picks["e"]) is None or _f2(reg_picks["o"]) is None
               else abs(_f2(reg_picks["e"]) - _f2(reg_picks["o"])))
    reg_ratio = None if reg_sep is None else reg_sep / auth_sep
    reg_did = {v: (None if reg_picks[v] is None else round(
        float(d_id(list(reg_picks[v]), list(fm[v]))), 6)) for v in VOWELS}

    # ---- Phase A: multi-start re-derivation + dedupe + C1/C2/C4 -----------
    cand_by_vowel: dict = {}
    for v in VOWELS:
        rd = rederive.rederive_vowel(solver, B, a19_reg[v], fm[v], v)
        uniq: dict = {}
        order: list = []
        for c in rd["candidates"]:
            k = _dedup_key(c["a19"])
            if k not in uniq:
                uniq[k] = {"rec": c, "sources": []}
                order.append(k)
            uniq[k]["sources"].append({
                "start_index": c["start_index"],
                "start_kind": c["start_kind"],
                "seed": c["seed"],
                "obj_final": c["obj_final"],
            })
        cands = []
        for i, k in enumerate(order):
            u = uniq[k]
            c = dict(u["rec"])
            picks = solver.formants(tuple(float(x) for x in c["a44"]))
            c1 = cert.check_c1(picks, fm[v])
            c2 = cert.check_c2(picks, fm[v])
            c4 = cert.check_c4(np.asarray(c["a19"], dtype=np.float64),
                               c["mean_abs_d2"])
            cands.append({
                "candidate_id": f"{v}_cand_{i:02d}",
                "source": {"starts": u["sources"],
                           "obj_init": c["obj_init"],
                           "obj_final": c["obj_final"],
                           "generations": c["generations"],
                           "population": c["population"],
                           "waveguide_evals": c["waveguide_evals"]},
                "a19": c["a19"],
                "bspline_roundtrip_max_abs_m2":
                    c["bspline_roundtrip_max_abs_m2"],
                "solver_picks_hz": _fmt_picks(picks),
                "criteria": {
                    "C1": c1, "C2": c2, "C4": c4,
                    "C3": ({"applicable": True, "best_pair_ratio": None,
                            "pair_with": None, "min": cert.C3_EO_RATIO_MIN,
                            "pass": None}
                           if v in ("e", "o") else
                           {"applicable": False, "pass": True,
                            "note": "not_applicable (DR §3)"}),
                },
                "certified": None,  # Phase C
            })
            cands[-1]["_picks"] = picks
        cand_by_vowel[v] = cands

    # ---- Phase B: C3 pair eligibility (e/o, both otherwise-passing) -------
    e_base = [c for c in cand_by_vowel["e"]
              if c["criteria"]["C1"]["pass"] and c["criteria"]["C2"]["pass"]
              and c["criteria"]["C4"]["pass"]]
    o_base = [c for c in cand_by_vowel["o"]
              if c["criteria"]["C1"]["pass"] and c["criteria"]["C2"]["pass"]
              and c["criteria"]["C4"]["pass"]]
    for ce in e_base:
        for co in o_base:
            r = cert.eo_pair_ratio(_f2(ce["_picks"]), _f2(co["_picks"]),
                                   auth_sep)
            if r is None:
                continue
            for c in (ce, co):
                bp = c["criteria"]["C3"]["best_pair_ratio"]
                if bp is None or r > bp:
                    c["criteria"]["C3"]["best_pair_ratio"] = round(r, 6)
                    other = co if c is ce else ce
                    c["criteria"]["C3"]["pair_with"] = other["candidate_id"]
    for v in ("e", "o"):
        for c in cand_by_vowel[v]:
            bp = c["criteria"]["C3"]["best_pair_ratio"]
            c["criteria"]["C3"]["pass"] = bool(
                bp is not None and bp >= cert.C3_EO_RATIO_MIN)

    # ---- Phase C: certification flags --------------------------------------
    for v in VOWELS:
        for c in cand_by_vowel[v]:
            cr = c["criteria"]
            c["certified"] = bool(cr["C1"]["pass"] and cr["C2"]["pass"]
                                  and cr["C3"]["pass"] and cr["C4"]["pass"])

    # ---- Phase D: selection (pre-registered rule, DR §4) -------------------
    selection: dict = {}
    for v in ("a", "i", "u"):
        certified = [c for c in cand_by_vowel[v] if c["certified"]]
        if certified:
            sel = sorted(certified, key=lambda c: (
                c["criteria"]["C1"]["value"],
                c["criteria"]["C2"]["f2f1_rel"]
                + c["criteria"]["C2"]["f3f2_rel"],
                c["candidate_id"]))[0]
            others = [c["candidate_id"] for c in certified
                      if c["candidate_id"] != sel["candidate_id"]]
            selection[v] = (sel, (
                f"lowest C1 d_id ({sel['criteria']['C1']['value']}) among "
                f"{len(certified)} certified member(s); tie-breaks: C2 "
                f"residual sum, candidate_id"
                + (f"; not selected: {others}" if others else "")))
        else:
            selection[v] = (None,
                            "CERTIFICATION FINDING: no candidate passed "
                            "C1-C5 (recorded, not forced; DR §3)")
    # e/o: the certified pair maximizing C3 separation ratio
    e_cert = [c for c in cand_by_vowel["e"] if c["certified"]]
    o_cert = [c for c in cand_by_vowel["o"] if c["certified"]]
    best = None
    for ce in e_cert:
        for co in o_cert:
            r = cert.eo_pair_ratio(_f2(ce["_picks"]), _f2(co["_picks"]),
                                   auth_sep)
            if r is None:
                continue
            k = (-r, ce["criteria"]["C1"]["value"]
                 + co["criteria"]["C1"]["value"],
                 ce["candidate_id"], co["candidate_id"])
            if best is None or k < best[0]:
                best = (k, ce, co, r)
    if best is not None:
        _, ce, co, r = best
        common = (f"member of the max-separation certified (e,o) pair with "
                  f"{{other}}: ratio {round(r, 6)} >= "
                  f"{cert.C3_EO_RATIO_MIN} (the named residual, DR §3); "
                  f"d_id e={ce['criteria']['C1']['value']}, "
                  f"o={co['criteria']['C1']['value']}")
        selection["e"] = (ce, common.format(other=co["candidate_id"]))
        selection["o"] = (co, common.format(other=ce["candidate_id"]))
        eo_pair = {"candidate_e": ce["candidate_id"],
                   "candidate_o": co["candidate_id"],
                   "ratio": round(r, 6)}
    else:
        finding = ("CERTIFICATION FINDING: no certified (e,o) pair with "
                   "separation ratio >= "
                   f"{cert.C3_EO_RATIO_MIN} (recorded, not forced; DR §3)")
        selection["e"] = (None, finding)
        selection["o"] = (None, finding)
        eo_pair = None

    # ---- Phase E: assemble artifact ----------------------------------------
    vowels_out = {}
    for v in VOWELS:
        cands = cand_by_vowel[v]
        sel_cand, rationale = selection[v]
        certified = [c for c in cands if c["certified"]]
        vowels_out[v] = {
            "identity_ref": {
                "authority": "geo-lib formants_meas (dA9_vowel_geo_lib.npz)",
                "formants_meas_hz": [round(float(x), 1) for x in fm[v]],
                "geo_lib_npz_sha16": geo_sha,
                # Stage-2: certification provenance pins the Stage-1
                # PCF-1 sha (the sha the certification referenced)
                "pcf1_sha16": PCF1_SHA16_STAGE1_FREEZE,
                "reference_register_hz": REFERENCE_REGISTER_HZ,
                "register_note": "waveguide impulse instrument is "
                                 "F0-independent by construction; register "
                                 "recorded for provenance only",
            },
            "candidates": [{k: c[k] for k in c if k != "_picks"}
                           for c in cands],
            "certified_members": [c["candidate_id"] for c in certified],
            "selected_member": {
                "candidate_id": (None if sel_cand is None
                                 else sel_cand["candidate_id"]),
                "rationale": rationale,
                **({"paired_with": eo_pair["candidate_o"]
                    if v == "e" else eo_pair["candidate_e"]}
                   if (eo_pair and v in ("e", "o")) else {}),
            },
            "provenance": {
                "instrument": INSTRUMENT,
                "dr": DR,
                "registered_a19": [float(x) for x in a19_reg[v]],
                "registered_solver_picks_hz": _fmt_picks(reg_picks[v]),
                "registered_d_id": reg_did[v],
                "selected_solver_picks_hz": (
                    None if sel_cand is None
                    else _fmt_picks(sel_cand["_picks"])),
                "pcf1_note": "PCF-1 registered values kept FOR DIFF ONLY "
                             "(Stage 1); adoption is Stage 2",
            },
        }

    artifact = {
        "schema": "certified-realization-set-v0",
        "dr": DR,
        "stage": "1 (offline certification; PCF-1 untouched; adoption is "
                 "Stage 2)",
        "built_at_utc": datetime.now(timezone.utc)
                        .strftime("%Y-%m-%dT%H:%M:%SZ"),
        # pcf1_sha16_at_build is volatile post-adoption (live PCF-1 sha
        # changes with the adopted carrier) — excluded from C5
        "determinism_strip_fields":
            sorted(set(DETERMINISM_STRIP_FIELDS)
                   | {"pcf1_sha16_at_build"}),
        "baseline_eo_separation": {
            "authority_hz": round(auth_sep, 1),
            "authority": "geo-lib formants_meas",
            "registered_separation_hz": (None if reg_sep is None
                                         else round(reg_sep, 1)),
            "registered_ratio_recomputed_live": (None if reg_ratio is None
                                                 else round(reg_ratio, 3)),
            "registered_ratio_expected": 0.524,
            "selected_pair": eo_pair,
            "improvement_gate": "selected pair ratio >= 0.90 vs registered "
                                "0.524 (DR §5.4)",
        },
        "solver_evals": {"n_frames_evaluated": solver.n_frames_evaluated,
                         "n_cache_hits": solver.n_cache_hits},
        "refit_protocol": {
            "population": rederive.ES_POP,
            "generations": rederive.ES_GENS,
            "n_starts": rederive.N_STARTS,
            "bounds_m2": [rederive.AREA_MIN, rederive.AREA_MAX],
            "w_smooth": rederive.W_SMOOTH,
            "closed_floor_m2": rederive.CLOSED_FLOOR,
            "seed_base": rederive.SEED_BASE,
            "seed_rule": "SEED_BASE + crc32('normative-closed-loop|"
                         "<vowel>|<start>')",
        },
        "certification_thresholds": {
            "C1_d_id_max": cert.C1_D_ID_MAX,
            "C2_spacing_rel_max": cert.C2_SPACING_REL_MAX,
            "C3_eo_ratio_min": cert.C3_EO_RATIO_MIN,
            "C4_area_floor": cert.C4_AREA_FLOOR,
            "C5": "rebuild bit-identical modulo built_at_utc, "
                  "runtime_s and pcf1_sha16_at_build (post-adoption "
                  "volatile provenance)",
        },
        "pcf1_sha16_stage1_freeze": PCF1_SHA16_STAGE1_FREEZE,
        "pcf1_sha16_at_build": pcf1_sha,
        "vowels": vowels_out,
        "runtime_s": round(time.time() - t0, 1),
    }

    Path(args.out).write_text(json.dumps(artifact, indent=1, ensure_ascii=False), 'utf-8')
    # ---- console summary ---------------------------------------------------
    print("PCF-1 sha16:", pcf1_sha, "(stage-1 freeze",
          PCF1_SHA16_STAGE1_FREEZE + ")")
    print("registered e-o ratio (recomputed):", reg_ratio,
          "| authority sep:", round(auth_sep, 1), "Hz")
    for v in VOWELS:
        vo = vowels_out[v]
        sel = vo["selected_member"]["candidate_id"]
        selc = next((c for c in vo["candidates"]
                     if c["candidate_id"] == sel), None)
        print(f"  {v}: candidates={len(vo['candidates'])} "
              f"certified={len(vo['certified_members'])} "
              f"selected={sel} "
              f"d_id={selc['criteria']['C1']['value'] if selc else None} "
              f"picks={selc['solver_picks_hz'] if selc else None}")
    print("selected (e,o) pair:", json.dumps(eo_pair))
    print("solver evals:", artifact["solver_evals"],
          "| runtime", artifact["runtime_s"], "s ->", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
