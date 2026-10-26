# -*- coding: utf-8 -*-
"""derive_yue_cv_onset_geometry: M3 of DSS-CERTCHAIN-CV-EXT-001
(principal GO per ruling DR-2-REVIEW-002).

Derives per-onset CONSTRICTION geometry for the 19 registered Cantonese
primitives on the a44 (44-segment) grid, in the project's own registered
consonant convention:

    dA9_primitives.build_score  ->  constr[k] = (lo, hi, floor)
                                    floor = STOP_FLOOR (0.3e-4 m^2) for
                                    stop/nasal; slit_cm2*1e-4 for fricatives
                                    a44 clipped at 0.3e-4 m^2

Registered rules (registry = dA9_registry_yue_cv_v1.json):
- stop / affricate / NASAL: oral closure at the place band -> floor 0.3 cm^2
  (nasals additionally carry an open velum port; M4 owns the coupling)
- fricative: slit 0.5 cm^2 at the place band
- /h/ (laryngeal fricative): the constriction IS the glottis — NO tract band
- labialized velar: velar band + labial co-constriction band
- approximant: 0.8 cm^2 (registered prior, uncalibrated — wider than the
  fricative slit, no turbulence)

Two gate readings are reported and deliberately NOT merged:

  G-M3-1  (AS REGISTERED): a19 round-trip <= 5 % — the D6/D7 19-node
          B-spline contract must represent the constriction.
  G-M3-1b (PROPOSED AMENDMENT, needs a ruling): a44-convention conformance —
          band minima exactly equal the registry figure, areas physical, and
          the construction reproduces the pre-existing dA9_primitives
          consonant convention.

The pre-registered gate is NOT moved here (certify.py header rule: threshold
changes require a DR amendment BEFORE re-execution); the amendment is reported
as a proposal with evidence.

Run:  python -X utf8 derive_yue_cv_onset_geometry.py
Out:  dA9_yue_cv_onset_geometry.json + dA9_yue_cv_onset_geometry_out.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dss_units import assert_area_m2, cm2_to_m2  # noqa: E402

REG = os.path.join(BASE, "dA9_registry_yue_cv_v1.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT_GEO = os.path.join(BASE, "dA9_yue_cv_onset_geometry.json")
OUT_EVID = os.path.join(BASE, "dA9_yue_cv_onset_geometry_out.json")

VOWEL_KEYS = ["a", "i", "u", "e", "o"]
APPROX_CM2 = 0.8
ROUNDTRIP_TOL = 0.05
A_GLOTTIS_M2 = 5e-6


def main() -> int:
    import torch
    from dss_kan.model import GeometryAdapter
    from phoneme_component import component_from_pcf1, P13IdentityContract

    reg = json.load(open(REG, encoding="utf-8"))
    pkg = json.load(open(PCF1, encoding="utf-8"))

    profs = []
    for v in VOWEL_KEYS:
        comp = component_from_pcf1(pkg["components"][v],
                                   identity_contract=P13IdentityContract())
        profs.append(assert_area_m2(comp.physical.a44_cm2, f"PCF1[{v}].a44_cm2"))
    base = np.mean(np.stack(profs), axis=0)
    assert_area_m2(base, "neutral_base_a44")

    adapter = GeometryAdapter()
    B = adapter.B.detach().cpu().numpy().astype(np.float64)

    def roundtrip(a19: np.ndarray) -> np.ndarray:
        with torch.no_grad():
            out = adapter(torch.from_numpy(a19[None, :].astype(np.float32)))
        return np.asarray(out.detach().cpu().numpy(), dtype=np.float64).reshape(-1)

    def apply(target: np.ndarray, band, area_m2: float) -> np.ndarray:
        lo, hi = int(band[0]), int(band[1])
        t = target.copy()
        t[lo:hi + 1] = area_m2
        shoulder = float(np.sqrt(max(base[lo], 1e-12) * area_m2))
        if lo - 1 >= 0:
            t[lo - 1] = min(t[lo - 1], shoulder)
        if hi + 1 < t.size:
            t[hi + 1] = min(t[hi + 1], shoulder)
        return t

    derived, rows = {}, []
    for sec in ("onsets", "approximants"):
        for tok, spec in reg.get(sec, {}).items():
            con = spec["gestures"]["constriction"]
            sem = spec["semantic"]
            bands = []
            if "band" in con:
                bands.append(list(con["band"]))
            if "co_constriction" in con:
                bands.append(list(con["co_constriction"]["band"]))

            if con.get("glottal"):
                area_cm2, kind = None, "glottal constriction (no tract band)"
            elif "floor_cm2" in con:
                area_cm2 = con["floor_cm2"]
                kind = ("nasal closure" if sem.get("class") == "nasal"
                        else "closure")
            elif "slit_cm2" in con:
                area_cm2 = con["slit_cm2"]
                kind = "fricative slit"
            elif sem.get("class") == "approximant":
                area_cm2 = APPROX_CM2
                kind = "approximant constriction (registered prior)"
            else:
                area_cm2, kind = None, "none"

            target = base.copy()
            if area_cm2 is not None:
                for band in bands:
                    target = apply(target, band, cm2_to_m2(area_cm2))
            assert_area_m2(target, f"derived[{tok}].a44")

            a19 = np.clip(np.linalg.lstsq(B, target, rcond=None)[0], 1e-7, None)
            rt = roundtrip(a19)
            denom = max(float(np.max(target)), 1e-30)
            rt_err = float(np.max(np.abs(rt - target)) / denom)

            if bands and area_cm2 is not None:
                band_min = min(float(np.min(target[b[0]:b[1] + 1])) for b in bands)
                expect = float(cm2_to_m2(area_cm2))
                band_ok = abs(band_min - expect) <= 1e-12
            else:
                band_min, band_ok = None, True

            derived[tok] = {
                "semantic_class": sem.get("class"),
                "constriction_kind": kind,
                "area_cm2": area_cm2,
                "bands": bands,
                "a19": [float(x) for x in a19],
                "a44": [float(x) for x in target],
                "a44_roundtrip": [float(x) for x in rt],
                "roundtrip_max_rel_err": rt_err,
                "band_min_m2": band_min,
                "band_matches_registry": bool(band_ok),
            }
            rows.append((tok, sem.get("class"), kind, rt_err, band_ok,
                         band_min, area_cm2))

    g1_registered = all(r[3] <= ROUNDTRIP_TOL for r in rows)
    g2_bands = all(r[4] for r in rows)
    areas_ok = all((r[6] is None) or (1e-6 < cm2_to_m2(r[6]) < 1e-2) for r in rows)
    conv_ok = all(((r[6] == 0.3) if (r[1] in ("stop", "affricate", "nasal"))
                   else True) for r in rows)
    g1b_proposed = bool(g2_bands and areas_ok and conv_ok)
    max_err = max(r[3] for r in rows)
    worst = sorted([(r[0], round(r[3], 4)) for r in rows], key=lambda t: -t[1])[:6]

    out = {
        "stage": "M3 — Cantonese CV onset constriction geometry derivation",
        "date": "2026-10-26",
        "authority": "DSS-CERTCHAIN-CV-EXT-001 M3 (principal GO, "
                     "DR-2-REVIEW-002)",
        "convention": "a44-space constriction overlay — the project's "
                      "registered consonant convention (dA9_primitives."
                      "build_score: (lo,hi,floor); STOP_FLOOR=0.3e-4 m^2; "
                      "a44 clip 0.3e-4)",
        "base_tract": "certified neutral vowel (mean of the 5 certified a44), m^2",
        "base_a44_m2": [float(x) for x in base],
        "approximant_area_prior_cm2": APPROX_CM2,
        "glottal_reference_m2": A_GLOTTIS_M2,
        "derived": derived,
        "gates": {
            "G-M3-1_AS_REGISTERED_a19_roundtrip_le_5pct": bool(g1_registered),
            "G-M3-1_max_roundtrip_rel_err": max_err,
            "G-M3-1_worst": worst,
            "G-M3-2_band_equals_registry": bool(g2_bands),
            "G-M3-2b_areas_physical": bool(areas_ok),
            "G-M3-2c_dA9_convention_conformance": bool(conv_ok),
            "G-M3-1b_PROPOSED_a44_convention_conformance": g1b_proposed,
        },
        "contract_finding": {
            "id": "A6-NODE-RESOLUTION",
            "severity": "DECISION REQUIRED (geometry contract scope)",
            "finding": "the D6/D7 19-node B-spline contract cannot represent "
                       "the registered constriction bands: best least-squares "
                       f"a19 projection leaves up to {max_err*100:.1f} % of "
                       "the max area unrepresented",
            "why": "constriction bands span 4-5 a44 segments (e.g. labial "
                   "[39,43]); a 19-node smooth B-spline basis cannot make a "
                   "notch that narrow, and the lip band is where the base "
                   "area is largest",
            "independent_confirmation": "the project's own consonant pipeline "
                                        "(dA9_primitives.build_score) does NOT "
                                        "go through a19 — it overlays "
                                        "(lo,hi,floor) directly on a44",
            "options": {
                "i": "consonant primitives defined in a44 space (the "
                     "registry's own convention); a19 kept for vowels — needs "
                     "a D6/D7 scope note",
                "ii": "raise node count for consonant geometry (e.g. 44 "
                      "controls) — a geometry-contract amendment",
                "iii": "softer constrictions within 19 nodes — violates the "
                       "registered floors (rejected a priori: the floor IS the "
                       "physical identity of a stop)",
            },
            "recommendation": "option (i) — matches the pre-existing pipeline "
                              "convention and leaves the frozen vowel identity "
                              "contract untouched",
        },
    }
    out["verdict"] = (
        "M3_GATE_FAIL_AS_REGISTERED + CONTRACT_FINDING (the a44 derivation is "
        "correct and convention-conformant; the a19-representability gate "
        "fails by construction — DECISION REQUIRED on the geometry-contract "
        "scope before M4)"
        if not g1_registered else "M3_PASS")
    json.dump({"derived": derived, "base_a44_m2": out["base_a44_m2"]},
              open(OUT_GEO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(out, open(OUT_EVID, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print(f"{'token':7} {'class':11} {'kind':34} {'rt_err':>8} {'band_min':>10} ok")
    for (tok, cls, kind, err, ok, bmin, acm) in rows:
        bs = "—" if bmin is None else f"{bmin:.2e}"
        print(f"{tok:7} {str(cls):11} {kind:34} {err:8.4f} {bs:>10} {ok}")
    print("gates:", json.dumps(out["gates"], ensure_ascii=False)[:420])
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT_EVID)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
