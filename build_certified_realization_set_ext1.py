# -*- coding: utf-8 -*-
"""build_certified_realization_set_ext1: Extension Wave 1 (CV-only JUI units).

DR Amendment 8 (registered):
docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md
("Amendment 8 — CertifiedRealizationSet extension wave 1 (CV-only units)").

Principal ruling (B): the first extension wave = the 10 CV-only units of the
frozen JUI test set (jui_testset_frozen_v1.json, coda == 'none'); coda units
deferred (the render path build_cv_trajectory has NO coda support).

STRUCTURAL FINDING (enumerated BEFORE building, Amendment 8 §2): all 10
CV-only units carry DIPHTHONG nuclei — the "simplex nucleus" class is EMPTY.
The certification executed here is therefore the STATIC-TARGET variant the
wave was scoped to: the normative closed loop re-derives a 19-dof B-spline
geometry per unit against the unit's own median measured formants (the fixed
identity authority; reverse-write forbidden). This is GEOMETRY-LEVEL
READINESS only: rendering these units additionally requires a diphthong
glide trajectory (deferred to a future ruling) + per-unit registry adoption
(separate step); 6/10 onsets (ts, j, l, w) are outside the dA9 registry
onset inventory. Renderer FROZEN — no render-path change.

Protocol reused VERBATIM (R2 borrow-and-fix, D-YUE-02 precedent):
  geometry_recertification.rederive.rederive_vowel (multi-start ES) +
  geometry_recertification.certify (C1/C2/C4 bars). C3 (e-o pair rule)
  is NOT APPLICABLE for every wave-1 unit: no e-o-style pair exists
  within the wave (10 distinct nuclei) — recorded per candidate.
Search bounds: D-YUE-02 Amendment A1 x_bounds clamp (log-controls kept in
the C4-certifiable region; bars unchanged; Mandarin path bit-exact default).
Seeds: SEED_BASE + crc32('normative-closed-loop|ext1.<unit_id>|<start>') —
no collision with the Mandarin or yue-pilot label namespaces.

TARGETED RE-DERIVATION (Step 1 of principal order 3a-2-1; DR section
"Targeted re-derivation (Step 1 of 3a-2-1) — 再 (zoi) / 太 (taai)"
pre-registered 2026-10-23 BEFORE execution): the two wave-1
CERTIFICATION_FAILED units (jui_再_zoi, jui_太_taai) get a registered
second phase per unit — 8 starts (3 -> 8) under WIDENED search bounds
(x_lo log(0.3e-4) -> log(5.0e-6), the D6 physical window floor, factor 6;
x_hi unchanged) with seed labels 'normative-closed-loop|ext1r.<unit>|
<start>'. Acceptance bars UNCHANGED (C1<=0.10, C2<=0.05, C3 n/a, C4);
selection rule unchanged over the merged ext1+ext1r candidate set;
measured-median targets UNCHANGED (no re-medianing; per-token spread
diagnostic recorded per targeted unit). The other 8 units are bit-exact.

Start-0 carrier per unit (honest labels — wave-1 units have NO registered
geometry; that is what this wave produces): the nearest registered carrier
by d_id of solver picks vs the unit's measured median, among the 7 in-repo
certified carriers (PCF-1 a/i/u/e/o + pcf1_yue oe/e). Recorded for diff only.

Stage-1 INVARIANTS: the existing 5 PCF-1 vowel entries, the pcf1 sha record
and every other top-level key of certified_realization_set.json are
UNTOUCHED (the builder only ADDS the 'extension_wave_1' section; the gate
verifies the vowels-subtree sha16 recorded here matches). Wave-1 units are
NOT in PCF-1 — rendering them requires per-unit registry adoption, PENDING.

Deterministic: seeded multi-start ES + deterministic waveguide instrument.
Section rebuild == bit-identical modulo built_at_utc / runtime_s.

Run:
  python -X utf8 build_certified_realization_set_ext1.py            # patch
                                                                    # artifact
  python -X utf8 build_certified_realization_set_ext1.py --out PATH # section
                                                                    # only
Out: certified_realization_set.json (patched, default) / section JSON.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Sequence

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from geometry_recertification import certify as cert
from geometry_recertification import rederive
from geometry_recertification.rederive import DETERMINISM_STRIP_FIELDS

ARTIFACT = os.path.join(BASE, "certified_realization_set.json")
TESTSET = os.path.join(BASE, "jui_testset_frozen_v1.json")
MEAS = os.path.join(BASE, "jui_identity_measurements_raw.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
PCF1_YUE = os.path.join(BASE, "pcf1_yue.json")

DR = "docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md"
AMENDMENT = "Amendment 8 — CertifiedRealizationSet extension wave 1 (CV-only units)"
SECTION_KEY = "extension_wave_1"
SECTION_SCHEMA = "certified-realization-set-extension-wave-1-v0"

# ---- Targeted re-derivation (Step 1 of 3a-2-1; pre-registered in the DR
# BEFORE execution) ----------------------------------------------------------
TARGETED_DR_SECTION = ("Targeted re-derivation (Step 1 of 3a-2-1) — "
                       "再 (zoi) / 太 (taai) (pre-registered 2026-10-23, "
                       "BEFORE execution)")
TARGETED_UNITS = ("jui_再_zoi", "jui_太_taai")
TARGETED_N_STARTS = 8
TARGETED_LABEL_PREFIX = "ext1r"
# Registered findings (DR targeted-re-derivation §4: spread diagnostic is a
# FINDING, never a silent re-medianing; numbers deterministic against the
# sha-pinned jui_identity_measurements_raw.json).
TARGETED_FINDINGS = {
    "jui_再_zoi": (
        "DIFFUSE-TARGET FINDING (registered, not repaired): per-token F1/F2 "
        "spread is huge (rel IQR ~41/40%) and F2 is bimodal (6/6 token "
        "split: cluster A F2 ~1.6 kHz with F1 ~0.8 kHz vs cluster B F2 "
        "~2.4 kHz with F1 ~0.5 kHz); the median [612.0, 1951.5, 3270.0] "
        "sits in the inter-mode valley — the median REMAINS the authority "
        "(no re-medianing)"),
    "jui_太_taai": (
        "target TIGHT (rel IQR ~1.3/4.7/5.2%): the wave-1 failure is "
        "search-side, not target-side — the median is a well-defined "
        "formant triplet"),
}

INSTRUMENT = ("dynamic_coarticulation.transition_model."
              "_WaveguideFormantSolver (runtime KL waveguide, impulse "
              "transfer, 80-8000 Hz / 10 Hz grid, envelope-maxima picker n=3)")
REFERENCE_REGISTER_HZ = 385.0   # provenance only; solver is F0-independent

AUTHORITY = ("jui_identity_measurements_raw.json per-unit median measured "
             "formants (1984 sung corpus, <=12 tokens/unit, LPC nucleus "
             "instrument per polyu_calibrate_vowels; median-aggregated)")

# dA9_registry.json onsets inventory (render-path ini_spec capability).
ONSET_REGISTRY_MAP = {
    "h": "h", "s": "s", "tʰ": "t", "pʰ": "p",
    "ts": None, "j": None, "w": None, "l": None,
}
VOWEL_LETTERS = set("aɛeɛiɔouyɵɐœʊ")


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


def _dedup_key(a19: Sequence) -> tuple:
    return tuple(round(float(v), 12) for v in a19)


def _fmt_picks(p):
    return None if p is None else [None if x is None else round(float(x), 1)
                                   for x in p]


def _nucleus_type(nucleus: str) -> str:
    letters = [c for c in nucleus if c in VOWEL_LETTERS]
    return "DIPHTHONG" if len(letters) > 1 else "SIMPLEX"


def _spread_diag(rows) -> Dict[str, Any]:
    """Per-token spread diagnostic for a unit's measured target (diagnostic
    only — the median stays the authority; DR targeted-re-derivation §4)."""
    a = np.asarray(rows, dtype=np.float64)
    med = np.median(a, axis=0)
    q1, q3 = np.percentile(a, [25, 75], axis=0)
    return {
        "n_tokens": int(a.shape[0]),
        "median_hz": [round(float(x), 1) for x in med],
        "min_hz": [round(float(x), 1) for x in a.min(axis=0)],
        "max_hz": [round(float(x), 1) for x in a.max(axis=0)],
        "std_hz_ddof1": [round(float(x), 1) for x in a.std(axis=0, ddof=1)],
        "iqr_hz": [round(float(x), 1) for x in (q3 - q1)],
        "rel_iqr_pct": [round(float(x), 1)
                        for x in (q3 - q1) / med * 100.0],
        "rel_range_pct": [round(float(x), 1)
                          for x in (a.max(axis=0) - a.min(axis=0))
                          / med * 100.0],
    }


def _load_units() -> List[Dict[str, Any]]:
    ts = json.load(open(TESTSET, encoding="utf-8"))
    units = [u for u in ts["units"] if u.get("coda") == "none"]
    units.sort(key=lambda u: u["target_unit_id"])
    return ts, units


def _load_measurements() -> Dict[str, Dict[str, Any]]:
    return json.load(open(MEAS, encoding="utf-8"))


def _load_carriers() -> Dict[str, Dict[str, Any]]:
    """The 7 in-repo certified carriers available as start-0 priors."""
    pcf1 = json.load(open(PCF1, encoding="utf-8"))
    pcfy = json.load(open(PCF1_YUE, encoding="utf-8"))
    out = {}
    for v in ("a", "i", "u", "e", "o"):
        out[f"pcf1.{v}"] = np.asarray(
            pcf1["components"][v]["geometry"]["a19_cm2"], dtype=np.float64)
    for v in ("oe", "e"):
        out[f"pcf1_yue.{v}"] = np.asarray(
            pcfy["components"][v]["a19_cm2"], dtype=np.float64)
    return out


def main() -> int:
    t0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None,
                    help="write the extension_wave_1 SECTION ONLY to PATH "
                         "(determinism rebuild); default patches "
                         "certified_realization_set.json in place")
    ap.add_argument("--targeted-rerun", action="store_true",
                    help="registered re-run (DR 'Targeted re-derivation "
                         "(Step 1 of 3a-2-1)'): replace the existing "
                         "extension_wave_1 section with the merged rebuild")
    args = ap.parse_args()

    import torch  # noqa: F401  (adapter + waveguide are torch-backed)
    from dss_kan.model import GeometryAdapter
    from dynamic_coarticulation.transition_model import _WaveguideFormantSolver
    from identity_factory.identity_set import d_id

    # ---- read-only inputs --------------------------------------------------
    shas = {os.path.basename(p): _sha16_file(p) for p in
            (TESTSET, MEAS, PCF1, PCF1_YUE)}
    ts, units = _load_units()
    meas = _load_measurements()
    carriers = _load_carriers()

    adapter = GeometryAdapter()
    B = adapter.B.detach().cpu().numpy().astype(np.float64)  # (44, 19)
    solver = _WaveguideFormantSolver()

    # ---- Step-1 enumeration (recorded BEFORE building) ---------------------
    enumeration = []
    for u in units:
        ch = u["character"]
        m = meas[ch]
        med = np.median(np.asarray(m["meas"], dtype=np.float64), axis=0)
        nuc = u["nucleus"]
        enumeration.append({
            "target_unit_id": u["target_unit_id"],
            "character": ch,
            "phonological_form": u["phonological_form"],
            "nucleus": nuc,
            "nucleus_type": _nucleus_type(nuc),
            "onset": u["onset"],
            "onset_registry_id": ONSET_REGISTRY_MAP.get(u["onset"]),
            "render_onset_capable": ONSET_REGISTRY_MAP.get(u["onset"])
                                    is not None,
            "coda": u["coda"],
            "n_tokens": int(m["n"]),
            "measured_median_hz": [round(float(x), 1) for x in med],
        })
    n_simplex = sum(1 for e in enumeration if e["nucleus_type"] == "SIMPLEX")
    n_diph = sum(1 for e in enumeration if e["nucleus_type"] == "DIPHTHONG")
    n_zero = sum(1 for e in enumeration if e["onset"] in (None, "none", ""))
    n_onset_ok = sum(1 for e in enumeration if e["render_onset_capable"])

    # D-YUE-02 Amendment A1 search bounds (bars unchanged)
    x_lo = float(np.log(cert.C4_AREA_FLOOR) + 1e-9)
    x_hi = float(np.log(rederive.AREA_MAX))
    # Targeted re-derivation widened bounds (Step 1 of 3a-2-1; DR section
    # pre-registered 2026-10-23 BEFORE execution): control floor lowered to
    # the D6 physical window floor (factor 6 in area); x_hi unchanged.
    # Bounds are search-space only — acceptance bars UNCHANGED.
    x_lo_wide = float(np.log(rederive.AREA_MIN))

    # ---- carrier prior picks (shared solver cache) -------------------------
    carrier_picks: Dict[str, Any] = {}
    _keys = list(carriers)
    _a44s = [np.clip(B @ carriers[k],
                     rederive.AREA_MIN, rederive.AREA_MAX) for k in _keys]
    _pk = solver.formants_many([tuple(float(x) for x in a) for a in _a44s])
    carrier_picks = dict(zip(_keys, _pk))

    # ---- Phase A: multi-start re-derivation + dedupe + C1/C2/C4 ------------
    units_out: List[Dict[str, Any]] = []
    for e in enumeration:
        uid = e["target_unit_id"]
        label = f"ext1.{uid}"
        tgt = np.asarray(e["measured_median_hz"], dtype=np.float64)

        # start-0 carrier = nearest registered carrier by d_id (honest label;
        # wave-1 units have NO registered geometry — that is what this
        # wave produces, D-YUE-02 §3 precedent)
        best_k, best_d = None, None
        for k in _keys:
            p = carrier_picks[k]
            d = (float("inf") if p is None or any(x is None for x in p)
                 else float(d_id(list(p), list(tgt))))
            if best_d is None or d < best_d:
                best_k, best_d = k, d
        a19_start = carriers[best_k]

        def run_phase(phase_label: str, x_bounds, n_starts, prefix: str):
            rd = rederive.rederive_vowel(solver, B, a19_start, tgt,
                                         phase_label, x_bounds=x_bounds,
                                         n_starts=n_starts)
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
            phase_cands = []
            for i, k in enumerate(order):
                u = uniq[k]
                c = dict(u["rec"])
                picks = solver.formants(tuple(float(x) for x in c["a44"]))
                c1 = cert.check_c1(picks, tgt)
                c2 = cert.check_c2(picks, tgt)
                c4 = cert.check_c4(np.asarray(c["a19"], dtype=np.float64),
                                   c["mean_abs_d2"])
                for s in u["sources"]:
                    if s["start_index"] == 0:
                        s["start_kind"] = f"carrier_prior:{best_k}"
                phase_cands.append({
                    "candidate_id": f"{prefix}.{uid}_cand_{i:02d}",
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
                        "C3": {"applicable": False, "pass": True,
                               "min": cert.C3_EO_RATIO_MIN,
                               "note": "not_applicable: no e-o-style pair "
                                       "exists within extension wave 1 "
                                       "(10 distinct nuclei; Amendment 8)"},
                    },
                    "certified": None,  # Phase C
                })
                phase_cands[-1]["_picks"] = picks
            return phase_cands

        cands = run_phase(label, (x_lo, x_hi), None, "ext1")
        targeted = uid in TARGETED_UNITS
        if targeted:
            # Step 1 of 3a-2-1 (DR, pre-registered 2026-10-23): second
            # registered phase — 8 starts, widened control floor, ext1r
            # seed-label namespace. Bars/selection/target unchanged.
            cands += run_phase(f"{TARGETED_LABEL_PREFIX}.{uid}",
                               (x_lo_wide, x_hi), TARGETED_N_STARTS,
                               TARGETED_LABEL_PREFIX)

        # ---- Phase C: certification flags ----------------------------------
        for c in cands:
            cr = c["criteria"]
            c["certified"] = bool(cr["C1"]["pass"] and cr["C2"]["pass"]
                                  and cr["C3"]["pass"] and cr["C4"]["pass"])

        # ---- Phase D: selection (Mandarin a/i/u rule, Amendment 8) ---------
        certified = [c for c in cands if c["certified"]]
        if certified:
            sel = sorted(certified, key=lambda c: (
                c["criteria"]["C1"]["value"],
                c["criteria"]["C2"]["f2f1_rel"]
                + c["criteria"]["C2"]["f3f2_rel"],
                c["candidate_id"]))[0]
            others = [c["candidate_id"] for c in certified
                      if c["candidate_id"] != sel["candidate_id"]]
            rationale = (
                f"lowest C1 d_id ({sel['criteria']['C1']['value']}) among "
                f"{len(certified)} certified member(s); tie-breaks: C2 "
                f"residual sum, candidate_id"
                + (f"; not selected: {others}" if others else ""))
            sel_cand = sel
        else:
            sel_cand = None
            rationale = ("CERTIFICATION FINDING: no candidate passed "
                         "C1-C5 (recorded, not forced; Amendment 8; "
                         "targeted re-derivation included where executed)")

        m = meas[e["character"]]
        unit_out = {
            "target_unit_id": uid,
            "character": e["character"],
            "phonological_form": e["phonological_form"],
            "jyutping_default": next(
                u["jyutping_default"] for u in units
                if u["target_unit_id"] == uid),
            "tone": next(u["tone"] for u in units
                         if u["target_unit_id"] == uid),
            "nucleus": e["nucleus"],
            "nucleus_type": e["nucleus_type"],
            "onset": e["onset"],
            "onset_registry_id": e["onset_registry_id"],
            "render_onset_capable": e["render_onset_capable"],
            "identity_ref": {
                "authority": AUTHORITY,
                "formants_meas_median_hz": e["measured_median_hz"],
                "n_tokens": e["n_tokens"],
                "measurements_sha16": shas["jui_identity_measurements_raw.json"],
            },
            "start_carrier": {
                "a19": [float(x) for x in a19_start],
                "source": best_k,
                "start_kind": f"carrier_prior:{best_k}",
                "registered_d_id": round(best_d, 6),
                "registered_solver_picks_hz":
                    _fmt_picks(carrier_picks[best_k]),
                "note": "nearest registered carrier by d_id vs the unit's "
                        "measured median (start 0 for diff only; wave-1 "
                        "units have NO registered geometry)",
            },
            "candidates": [{k: c[k] for k in c if k != "_picks"}
                           for c in cands],
            "certified_members": [c["candidate_id"] for c in certified],
            "certified": bool(certified),
            "selected_member": {
                "candidate_id": (None if sel_cand is None
                                 else sel_cand["candidate_id"]),
                "rationale": rationale,
                "solver_picks_hz": (None if sel_cand is None
                                    else _fmt_picks(sel_cand["_picks"])),
                "criteria": (None if sel_cand is None
                             else sel_cand["criteria"]),
            },
            "provenance": {
                "instrument": INSTRUMENT,
                "dr": DR,
                "amendment": AMENDMENT,
                "rederive_label": label,
                "carrier_note": "start_carrier.* = start-0 prior for diff "
                                "only (Stage-1 geometry-level readiness); "
                                "per-unit registry adoption PENDING "
                                "(separate step)",
                "render_note": ("renderer FROZEN: this certification is "
                                "geometry-level readiness only — diphthong "
                                "glide trajectory deferred to a future "
                                "ruling" if e["nucleus_type"] == "DIPHTHONG"
                                else "renderer FROZEN: registry adoption "
                                     "pending"),
            },
        }
        if targeted:
            unit_out["target_spread_diagnostic"] = dict(
                _spread_diag(m["meas"]),
                note="per-token spread of the measured target (diagnostic "
                     "ONLY; the median stays the fixed identity authority — "
                     "no re-medianing; DR targeted re-derivation lever 4)",
                finding=TARGETED_FINDINGS[uid],
            )
            unit_out["provenance"]["targeted_rederivation"] = {
                "dr_section": TARGETED_DR_SECTION,
                "order": "Step 1 of principal order 3a-2-1",
                "phase_label": f"{TARGETED_LABEL_PREFIX}.{uid}",
                "n_starts": TARGETED_N_STARTS,
                "x_bounds_log": [round(x_lo_wide, 9), round(x_hi, 9)],
                "x_bounds_change": (
                    "x_lo log(0.3e-4)+1e-9 -> log(5.0e-6) (control floor "
                    "lowered factor 6 to the D6 physical window floor); "
                    "x_hi unchanged log(2.0e-3); search-space only — "
                    "acceptance bars UNCHANGED"),
                "seed_rule": ("SEED_BASE + crc32('normative-closed-loop|"
                              "ext1r.<target_unit_id>|<start>')"),
            }
        units_out.append(unit_out)

    # ---- assemble section ----------------------------------------------------
    section = {
        "schema": SECTION_SCHEMA,
        "dr": DR,
        "amendment": AMENDMENT,
        "ruling": ("(B) principal ruling: first extension wave = the 10 "
                   "CV-only units of the frozen JUI test set (coda == "
                   "'none'); coda units (61) deferred — the render path "
                   "has NO coda support"),
        "stage": "1 (offline geometry-level certification; production "
                 "untouched; renderer FROZEN; registry adoption is a "
                 "separate later step)",
        "built_at_utc": datetime.now(timezone.utc)
                        .strftime("%Y-%m-%dT%H:%M:%SZ"),
        "determinism_strip_fields": sorted(set(DETERMINISM_STRIP_FIELDS)),
        "wave_enumeration": {
            "source": "jui_testset_frozen_v1.json units with coda == 'none'",
            "testset_sha16": shas["jui_testset_frozen_v1.json"],
            "n_units": len(units),
            "n_simplex": n_simplex,
            "n_diphthong": n_diph,
            "n_zero_onset": n_zero,
            "n_onset_registry_capable": n_onset_ok,
            "structural_finding": (
                "ALL 10 CV-only units carry DIPHTHONG nuclei — the "
                "'simplex nucleus' class is EMPTY; the certification "
                "executed is the static-target variant (targets = each "
                "unit's median measured formants; geometry-level "
                "readiness), with diphthong glide-trajectory rendering "
                "DEFERRED to a future ruling"),
            "units": enumeration,
        },
        "authority": AUTHORITY,
        "identity_invariance": (
            "measured medians are the FIXED normative identity per unit; "
            "reverse-write forbidden (EP-00); the loop re-derives geometry "
            "candidates only"),
        "c3_note": ("C3 (e-o pair rule) NOT APPLICABLE for every wave-1 "
                    "unit: no e-o-style pair exists within the wave "
                    "(10 distinct nuclei) — per Amendment 8 the rule "
                    "applies only where a pair exists"),
        "read_only_inputs_sha16": shas,
        "base_untouched": {
            "vowels_subtree_sha16": _vowels_subtree_sha16(),
            "note": "the existing 5 PCF-1 vowel entries + pcf1 sha record "
                    "are UNTOUCHED; the gate re-verifies this sha16. "
                    "Wave-1 units are NOT in PCF-1 — per-unit registry "
                    "adoption PENDING (separate step)",
        },
        "refit_protocol": {
            "population": rederive.ES_POP,
            "generations": rederive.ES_GENS,
            "n_starts": rederive.N_STARTS,
            "bounds_m2": [rederive.AREA_MIN, rederive.AREA_MAX],
            "w_smooth": rederive.W_SMOOTH,
            "closed_floor_m2": rederive.CLOSED_FLOOR,
            "seed_base": rederive.SEED_BASE,
            "seed_rule": "SEED_BASE + crc32('normative-closed-loop|"
                         "ext1.<target_unit_id>|<start>')",
            "amendment_a1_bounds": {
                "x_bounds_log": [round(x_lo, 9), round(x_hi, 9)],
                "rule": "D-YUE-02 Amendment A1 clamp (existing optional "
                        "x_bounds parameter; bars unchanged; Mandarin "
                        "path bit-exact default)",
            },
        },
        "targeted_rederivation": {
            "dr_section": TARGETED_DR_SECTION,
            "order": "Step 1 of principal order 3a-2-1 (repo head 00b5efb)",
            "units": list(TARGETED_UNITS),
            "n_starts": TARGETED_N_STARTS,
            "label_prefix": TARGETED_LABEL_PREFIX,
            "seed_rule": ("SEED_BASE + crc32('normative-closed-loop|"
                          "ext1r.<target_unit_id>|<start>')"),
            "x_bounds_log_wave1": [round(x_lo, 9), round(x_hi, 9)],
            "x_bounds_log_widened": [round(x_lo_wide, 9), round(x_hi, 9)],
            "x_bounds_change": (
                "per-unit: x_lo log(0.3e-4)+1e-9 -> log(5.0e-6) (control "
                "floor lowered factor 6 to the D6 physical window floor); "
                "x_hi unchanged log(2.0e-3); search-space only — "
                "acceptance bars UNCHANGED"),
            "acceptance": ("UNCHANGED: C1 d_id <= 0.10, C2 spacing <= 0.05, "
                           "C3 n/a (no pair in wave 1), C4 min a19 >= "
                           "0.3e-4 + smoothness — NO threshold changes; "
                           "candidates below the C4 floor (now reachable) "
                           "FAIL C4 unchanged"),
            "selection_rule": ("unchanged (lowest C1 among certified; "
                               "tie-breaks C2 residual sum, candidate_id); "
                               "ext1 + ext1r namespaces merge per unit"),
            "target_authority": ("per-unit measured medians UNCHANGED (no "
                                 "re-medianing); per-token spread diagnostic "
                                 "recorded per targeted unit (diagnostic "
                                 "only; huge spread = registered FINDING)"),
            "stop_rule": ("if still failing after 8 widened starts -> "
                          "recorded CERTIFICATION_FAILED, wave stays 8/10 "
                          "+ 2 failed; a THIRD attempt requires a new "
                          "ruling"),
        },
        "certification_thresholds": {
            "C1_d_id_max": cert.C1_D_ID_MAX,
            "C2_spacing_rel_max": cert.C2_SPACING_REL_MAX,
            "C3_pair_ratio_min": cert.C3_EO_RATIO_MIN,
            "C3_applicability": "pair-specific: n/a in wave 1 (no pair)",
            "C4_area_floor": cert.C4_AREA_FLOOR,
            "C5": "section rebuild bit-identical modulo built_at_utc / "
                  "runtime_s",
        },
        "selection_rule": ("lowest C1 d_id among certified members "
                           "(tie-breaks: C2 residual sum, candidate_id) — "
                           "the Mandarin a/i/u rule, per Amendment 8"),
        "units": units_out,
        "runtime_s": None,  # filled below (strip field)
    }
    section["runtime_s"] = round(time.time() - t0, 1)

    if args.out:
        payload = {"schema": "certified-realization-set-ext1-section-only-v0",
                   SECTION_KEY: section}
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=1, ensure_ascii=False)
        _summary(section, args.out)
        return 0

    # ---- patch the main artifact (ADD-ONLY, or registered targeted rerun) --
    with open(ARTIFACT, encoding="utf-8") as f:
        art = json.load(f)
    if SECTION_KEY in art:
        if not getattr(args, "targeted_rerun", False):
            print(f"FAIL: {ARTIFACT} already contains '{SECTION_KEY}' — the "
                  "extension is add-only; remove the section first (registered "
                  "re-run requires a DR amendment).", file=sys.stderr)
            return 1
        # DR "Targeted re-derivation (Step 1 of 3a-2-1)" is pre-registered;
        # this mode REPLACES the section with the merged rebuild (the 8
        # previously-certified units are seed-deterministic and come out
        # bit-identical; zoi/taai gain the ext1r candidate phase).
        prev_cert = {u["target_unit_id"]: len(u.get("certified_members", []))
                     for u in art[SECTION_KEY].get("wave_enumeration", {})
                     .get("units", [])} if isinstance(
            art[SECTION_KEY].get("wave_enumeration"), dict) else {}
        print("TARGETED RERUN in force (DR pre-registered): replacing "
              f"'{SECTION_KEY}' — previously certified counts: {prev_cert}",
              file=sys.stderr)
    art[SECTION_KEY] = section
    with open(ARTIFACT, "w", encoding="utf-8") as f:
        json.dump(art, f, indent=1, ensure_ascii=False)
    _summary(section, ARTIFACT)
    return 0


def _vowels_subtree_sha16() -> str:
    """Deterministic sha16 of the main artifact's 5-vowel 'vowels' subtree
    (no wall-clock fields inside the subtree) — the base-untouched anchor
    the ext1 gate re-verifies."""
    with open(ARTIFACT, encoding="utf-8") as f:
        art = json.load(f)
    return _sha16_json(art["vowels"])


def _summary(section: Dict[str, Any], out: str) -> None:
    print("Extension wave 1 —", section["wave_enumeration"]["structural_finding"])
    print(f"  enumeration: {section['wave_enumeration']['n_units']} units, "
          f"simplex={section['wave_enumeration']['n_simplex']} "
          f"diphthong={section['wave_enumeration']['n_diphthong']} "
          f"zero_onset={section['wave_enumeration']['n_zero_onset']} "
          f"onset_registry_capable="
          f"{section['wave_enumeration']['n_onset_registry_capable']}")
    for u in section["units"]:
        sel = u["selected_member"]
        print(f"  {u['target_unit_id']:16s} nuc={u['nucleus']:5s} "
              f"n_cand={len(u['candidates'])} "
              f"n_cert={len(u['certified_members'])} "
              f"selected={sel['candidate_id']} "
              f"d_id={sel['criteria']['C1']['value'] if sel['criteria'] else None} "
              f"picks={sel['solver_picks_hz']}")
    print(f"  runtime {section['runtime_s']} s -> {out}")


if __name__ == "__main__":
    raise SystemExit(main())
