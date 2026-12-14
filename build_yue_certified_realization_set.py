# -*- coding: utf-8 -*-
"""build_yue_certified_realization_set: D-YUE-02 Stage-1 yue closed-loop pilot.

DR (PRE-REGISTERED): docs/design/DSS_YUE02_Normative_Closed_Loop_Pilot_
DR_2026-10-09.md

Pilot scope: the yue front-mid pair (oe, e) — the yue analogue of the
Mandarin e-o named residual. Protocol reused VERBATIM from the executed
Mandarin normative closed loop (geometry_recertification.rederive / .certify;
R2 borrow-and-fix per the External Evidence Strategy); only the authority
(PolyU yue prototypes) and start carriers differ.

Start-0 carriers (honest labels — yue has NO registered geometry; that is
what the pilot produces):
  oe = pcf1_cantonese_ext.json OE component (0.5e+0.5o posture blend)
  e  = Mandarin PCF-1 adopted e a19 (nearest in-repo carrier prior)

STAGE-1 INVARIANTS (sha-pinned read-only, G5):
  yue registry e787dd9ef39bb074 · pcf1_cantonese_ext 50c24fd6d5546851 ·
  Mandarin PCF-1 28542a8b3fdf6eac. Nothing wired into production; render
  behavior UNCHANGED. Adoption is Stage 2 (separate DR).

Deterministic: seeded multi-start ES with yue-namespaced labels
("yue.oe"/"yue.e" — no seed collision with the Mandarin runs). Rebuild ==
bit-identical modulo DETERMINISM_STRIP_FIELDS.

Run:  python -X utf8 build_yue_certified_realization_set.py [--out PATH]
Out:  yue_certified_realization_set_pilot.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from geometry_recertification import certify as cert
from geometry_recertification import rederive
from geometry_recertification.rederive import DETERMINISM_STRIP_FIELDS

VOWELS = ["oe", "e"]                       # artifact keys
LABELS = {"oe": "yue.oe", "e": "yue.e"}    # rederive labels (seed namespace)

DR = ("docs/design/DSS_YUE02_Normative_Closed_Loop_Pilot_DR_2026-10-09.md")
DR_MANDARIN = ("docs/design/DSS_Normative_Closed_Loop_Certification_DR_"
               "2026-10-05.md")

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

OUT_DEFAULT = os.path.join(BASE, "yue_certified_realization_set_pilot.json")

INSTRUMENT = ("dynamic_coarticulation.transition_model."
              "_WaveguideFormantSolver (runtime KL waveguide, impulse "
              "transfer, 80-8000 Hz / 10 Hz grid, envelope-maxima picker n=3)")
REFERENCE_REGISTER_HZ = 385.0   # provenance only; solver is F0-independent

AUTHORITY = ("polyu_clc_reference_yue_v1 "
             "(data_pipeline/yue_identity_registry.json)")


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


def _load_yue_prototypes():
    reg = json.load(open(YUE_REG, encoding="utf-8"))
    out = {}
    for e in reg["entries"].values():
        if e.get("kind") == "vowel" and e.get("inventory_id") in VOWELS:
            p = e["prototype"]
            out[e["inventory_id"]] = np.asarray(
                [p["f1"]["median"], p["f2"]["median"], p["f3"]["median"]],
                dtype=np.float64)
    return out


def _load_start_carriers():
    ext = json.load(open(EXT_JSON, encoding="utf-8"))
    pcf1 = json.load(open(PCF1, encoding="utf-8"))
    oe = np.asarray(ext["components"]["oe"]["a19_cm2"], dtype=np.float64)
    e = np.asarray(pcf1["components"]["e"]["geometry"]["a19_cm2"],
                   dtype=np.float64)
    return {"oe": oe, "e": e}, {
        "oe": ("pcf1_cantonese_ext.json components.oe.a19_cm2 "
               "(0.5e+0.5o posture blend; the T3-r3 render carrier)"),
        "e": ("pcf1_canonical_phonemes.json components.e.geometry.a19_cm2 "
              "(Mandarin adopted carrier; nearest in-repo prior, NOT a yue "
              "registration)"),
    }


def main() -> int:
    t0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    args = ap.parse_args()

    import torch  # noqa: F401
    from dss_kan.model import GeometryAdapter
    from dynamic_coarticulation.transition_model import _WaveguideFormantSolver
    from identity_factory.identity_set import d_id

    # ---- authority + start carriers (ALL read-only) ------------------------
    reg_sha = _sha16_file(YUE_REG)
    ext_sha = _sha16_file(EXT_JSON)
    pcf1_sha = _sha16_file(PCF1)
    fm = _load_yue_prototypes()
    assert sorted(fm) == ["e", "oe"], f"missing prototypes: {sorted(fm)}"
    a19_start, start_src = _load_start_carriers()

    adapter = GeometryAdapter()
    B = adapter.B.detach().cpu().numpy().astype(np.float64)
    solver = _WaveguideFormantSolver()

    # ---- registered baseline (start-0 carriers through the instrument) ----
    reg_a44 = {v: np.clip(B @ a19_start[v], rederive.AREA_MIN,
                          rederive.AREA_MAX) for v in VOWELS}
    _reg_list = solver.formants_many(
        [tuple(float(x) for x in reg_a44[v]) for v in VOWELS])
    reg_picks = {v: p for v, p in zip(VOWELS, _reg_list)}

    auth_sep = float(abs(fm["e"][1] - fm["oe"][1]))
    reg_sep = (None if _f2(reg_picks["e"]) is None
               or _f2(reg_picks["oe"]) is None
               else abs(_f2(reg_picks["e"]) - _f2(reg_picks["oe"])))
    reg_ratio = None if reg_sep is None else reg_sep / auth_sep
    reg_did = {v: (None if reg_picks[v] is None else round(
        float(d_id(list(reg_picks[v]), list(fm[v]))), 6)) for v in VOWELS}

    # ---- Phase A: multi-start re-derivation + dedupe + C1/C2/C4 ------------
    # D-YUE-02 Amendment A1 (evidence-based, same day): Stage-1a (unconstrained
    # x, D6 floor 5e-6) sank the oe candidates' a19 min below the C4 bar
    # (3.46e-6..8.74e-6) -> 0/6 certified (artifact kept as
    # yue_certified_realization_set_pilot_s1a_c4_finding.json). Probe: with
    # the search restricted to the C4-certifiable region oe start-0 certifies
    # at d_id 0.0086, e at 0.0131/0.0072, pair ratio 0.998. A1 = clamp the ES
    # log-controls x to [log(C4_AREA_FLOOR)+1e-9, log(AREA_MAX)] at every use
    # (certification bars UNCHANGED; Mandarin path default None is bit-exact).
    x_lo = float(np.log(cert.C4_AREA_FLOOR) + 1e-9)
    x_hi = float(np.log(rederive.AREA_MAX))
    cand_by_vowel: dict = {}
    for v in VOWELS:
        rd = rederive.rederive_vowel(solver, B, a19_start[v], fm[v],
                                     LABELS[v], x_bounds=(x_lo, x_hi))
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
            # honest start-kind relabel: start 0 is the pilot carrier, not a
            # "registered" yue geometry (yue has none — that is the pilot)
            for s in u["sources"]:
                if s["start_index"] == 0:
                    s["start_kind"] = ("ext_blend" if v == "oe"
                                       else "pcf1_prior")
            cands.append({
                "candidate_id": f"yue.{v}_cand_{i:02d}",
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
                    "C3": {"applicable": True, "best_pair_ratio": None,
                           "pair_with": None, "min": cert.C3_EO_RATIO_MIN,
                           "pass": None},
                },
                "certified": None,  # Phase C
            })
            cands[-1]["_picks"] = picks
        cand_by_vowel[v] = cands

    # ---- Phase B: C3 pair eligibility (oe/e, both otherwise-passing) -------
    oe_base = [c for c in cand_by_vowel["oe"]
               if c["criteria"]["C1"]["pass"] and c["criteria"]["C2"]["pass"]
               and c["criteria"]["C4"]["pass"]]
    e_base = [c for c in cand_by_vowel["e"]
              if c["criteria"]["C1"]["pass"] and c["criteria"]["C2"]["pass"]
              and c["criteria"]["C4"]["pass"]]
    for coe in oe_base:
        for ce in e_base:
            r = cert.eo_pair_ratio(_f2(ce["_picks"]), _f2(coe["_picks"]),
                                   auth_sep)
            if r is None:
                continue
            for c in (coe, ce):
                bp = c["criteria"]["C3"]["best_pair_ratio"]
                if bp is None or r > bp:
                    c["criteria"]["C3"]["best_pair_ratio"] = round(r, 6)
                    other = ce if c is coe else coe
                    c["criteria"]["C3"]["pair_with"] = other["candidate_id"]
    for v in VOWELS:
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
    oe_cert = [c for c in cand_by_vowel["oe"] if c["certified"]]
    e_cert = [c for c in cand_by_vowel["e"] if c["certified"]]
    best = None
    for coe in oe_cert:
        for ce in e_cert:
            r = cert.eo_pair_ratio(_f2(ce["_picks"]), _f2(coe["_picks"]),
                                   auth_sep)
            if r is None:
                continue
            k = (-r, coe["criteria"]["C1"]["value"]
                 + ce["criteria"]["C1"]["value"],
                 coe["candidate_id"], ce["candidate_id"])
            if best is None or k < best[0]:
                best = (k, coe, ce, r)
    selection: dict = {}
    if best is not None:
        _, coe, ce, r = best
        common = (f"member of the max-separation certified (oe,e) pair with "
                  f"{{other}}: ratio {round(r, 6)} >= "
                  f"{cert.C3_EO_RATIO_MIN} (the yue named residual, DR §4); "
                  f"d_id oe={coe['criteria']['C1']['value']}, "
                  f"e={ce['criteria']['C1']['value']}")
        selection["oe"] = (coe, common.format(other=ce["candidate_id"]))
        selection["e"] = (ce, common.format(other=coe["candidate_id"]))
        pair = {"candidate_oe": coe["candidate_id"],
                "candidate_e": ce["candidate_id"],
                "ratio": round(r, 6)}
    else:
        finding = ("CERTIFICATION FINDING: no certified (oe,e) pair with "
                   f"separation ratio >= {cert.C3_EO_RATIO_MIN} (recorded, "
                   "not forced; DR §4)")
        selection["oe"] = (None, finding)
        selection["e"] = (None, finding)
        pair = None

    # ---- Phase E: assemble artifact ----------------------------------------
    vowels_out = {}
    for v in VOWELS:
        cands = cand_by_vowel[v]
        sel_cand, rationale = selection[v]
        certified = [c for c in cands if c["certified"]]
        vowels_out[v] = {
            "identity_ref": {
                "authority": AUTHORITY,
                "prototype_hz": [round(float(x), 1) for x in fm[v]],
                "yue_registry_sha16": reg_sha,
                "pcf1_cantonese_ext_sha16": ext_sha,
                "pcf1_sha16": pcf1_sha,
                "reference_register_hz": REFERENCE_REGISTER_HZ,
                "register_note": "waveguide impulse instrument is "
                                 "F0-independent by construction; register "
                                 "recorded for provenance only",
            },
            "start_carrier": {
                "a19": [float(x) for x in a19_start[v]],
                "source": start_src[v],
                "start_kind": ("ext_blend" if v == "oe" else "pcf1_prior"),
                "note": "yue has NO registered geometry carrier — start 0 "
                        "is the current de-facto carrier for diff only "
                        "(DR §3)",
            },
            "candidates": [{k: c[k] for k in c if k != "_picks"}
                           for c in cands],
            "certified_members": [c["candidate_id"] for c in certified],
            "selected_member": {
                "candidate_id": (None if sel_cand is None
                                 else sel_cand["candidate_id"]),
                "rationale": rationale,
                **({"paired_with": pair["candidate_e"]
                    if v == "oe" else pair["candidate_oe"]}
                   if (pair and v in ("oe", "e")) else {}),
            },
            "provenance": {
                "instrument": INSTRUMENT,
                "dr": DR,
                "dr_protocol_authority": DR_MANDARIN,
                "rederive_label": LABELS[v],
                "registered_a19": [float(x) for x in a19_start[v]],
                "registered_solver_picks_hz": _fmt_picks(reg_picks[v]),
                "registered_d_id": reg_did[v],
                "selected_solver_picks_hz": (
                    None if sel_cand is None
                    else _fmt_picks(sel_cand["_picks"])),
                "carrier_note": "registered_* fields = start-0 carrier for "
                                "diff only (Stage-1); adoption is Stage 2",
            },
        }

    artifact = {
        "schema": "yue-certified-realization-set-pilot-v0",
        "dr": DR,
        "dr_protocol_authority": DR_MANDARIN,
        "external_evidence_classification":
            "R2 borrow-and-fix (in-repo Mandarin closed-loop protocol, "
            "minimal-difference transplant: authority swap only; "
            "External Evidence Strategy 2026-10-09 §2)",
        "g1_g4_admission":
            {"G1": "PolyU prototypes fixed authority; reverse-write "
                   "forbidden; registry sha pinned",
             "G2": "identity_ref / start carrier / certified members "
                   "separated; fault attribution by contract layer",
             "G3": "machine gates d_id + C1-C5 ratio-class only; no "
                   "naturalness claim",
             "G4": "Stage-1 offline; production read-only (G5 shas); no "
                   "renderer/registry/D6 change"},
        "stage": "1 (offline pilot certification; production untouched; "
                 "adoption is Stage 2, separate DR)",
        "built_at_utc": datetime.now(timezone.utc)
                        .strftime("%Y-%m-%dT%H:%M:%SZ"),
        "determinism_strip_fields": sorted(set(DETERMINISM_STRIP_FIELDS)),
        "baseline_oe_e_separation": {
            "authority_hz": round(auth_sep, 1),
            "authority": AUTHORITY,
            "registered_separation_hz": (None if reg_sep is None
                                         else round(reg_sep, 1)),
            "registered_ratio_recomputed_live": (None if reg_ratio is None
                                                 else round(reg_ratio, 4)),
            "registered_ratio_expected": None,
            "registered_ratio_note": "first-run pilot: baseline recorded "
                                     "live only, no expected-value pin "
                                     "(DR §4)",
            "selected_pair": pair,
            "improvement_gate": "selected pair ratio >= 0.90 (DR §5.4)",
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
                         "<label>|<start>') with yue labels yue.oe / yue.e",
            "amendment_a1": {
                "x_bounds_log": [round(x_lo, 9), round(x_hi, 9)],
                "x_bounds_m2": [round(float(cert.C4_AREA_FLOOR), 12),
                                rederive.AREA_MAX],
                "rule": "ES log-controls clamped to the C4-certifiable "
                        "region at every use (init, perturbation, "
                        "candidates, selection, final a19)",
                "bars_unchanged": True,
                "evidence": "yue_certified_realization_set_pilot_s1a_c4_"
                            "finding.json (Stage-1a: 0/6 certified, oe "
                            "min_area 3.46e-6..8.74e-6 < 0.3e-4 floor)",
                "mandarin_path_bit_exact": "rederive_vowel default "
                                           "x_bounds=None (no behavior "
                                           "change for the Mandarin "
                                           "protocol)",
            },
        },
        "certification_thresholds": {
            "C1_d_id_max": cert.C1_D_ID_MAX,
            "C2_spacing_rel_max": cert.C2_SPACING_REL_MAX,
            "C3_pair_ratio_min": cert.C3_EO_RATIO_MIN,
            "C4_area_floor": cert.C4_AREA_FLOOR,
            "C5": "rebuild bit-identical modulo built_at_utc, runtime_s",
        },
        "read_only_baselines_sha16": {
            "yue_identity_registry": reg_sha,
            "pcf1_cantonese_ext": ext_sha,
            "pcf1_mandarin": pcf1_sha,
        },
        "vowels": vowels_out,
        "runtime_s": round(time.time() - t0, 1),
    }

    Path(args.out).write_text(
        json.dumps(artifact, indent=1, ensure_ascii=False), encoding="utf-8")
    # ---- console summary ---------------------------------------------------
    print("read-only shas: registry", reg_sha, "ext", ext_sha,
          "pcf1", pcf1_sha)
    print("authority sep:", round(auth_sep, 1), "Hz | registered baseline "
          "ratio (live):", reg_ratio)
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
    print("selected (oe,e) pair:", json.dumps(pair))
    print("solver evals:", artifact["solver_evals"],
          "| runtime", artifact["runtime_s"], "s ->", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
