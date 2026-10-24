# -*- coding: utf-8 -*-
"""verify_ep11_identity_conservation: EP-11 final Identity Conservation test.

Run:  python -X utf8 verify_ep11_identity_conservation.py
Out:  ep11_identity_conservation_out.json

For each PhonemeComponent P:
  P → Geometry → H_ref → H_KL → Source/F0 → Syllable → Word → Sentence

Record classes (v2 revision 2026-10-05, DR
docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md —
SS12 finding "TransitionModel formant path is a cosmetic linear blend"):
  A. BY_CONSTRUCTION — authority self-comparison stages only (registered
     identity echoed through geometry/source: P_registered, Geometry_carrier,
     Source_F0). These are echoes by nature: kept under "assertions",
     EXCLUDED from the verdict.
  B. MEASUREMENT — the only PASS gates:
     - H-derived observation stages (H_ref_KL, H_wg_live): recovered formant
       peaks vs registered identity via d_id, bar 0.8.
     - Composition stages (Syllable_CVC_nucleus, Word_CV_end, Sentence_last_V):
       TransitionModel v2 solver-derived endpoints (geometry-derived via the
       same waveguide instrument family) vs registered identity via d_id —
       the frozen composition bar 0.35 is restored as a REAL gate (previously
       BY_CONSTRUCTION plan echo, metadata only).
  Webster cross-family stays "recorded only".
"""
from __future__ import annotations

import json
import os
import sys
from typing import Tuple

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dynamic_coarticulation import TransitionModel  # noqa: E402
from identity_factory import sha16_file, sha16_obj  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402
from reference_acoustic import ReferenceAcousticSolver  # noqa: E402
from reference_acoustic.h_family import kl_statespace_H, webster_H, waveguide_H  # noqa: E402
from reference_acoustic.solver import _formants  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep11_identity_conservation_out.json")
VOWELS = ("a", "i", "u", "e", "o")
F0 = 220.0
# d_id scales (Hz) — position-dominant
SCALES = (200.0, 300.0, 400.0)
# PCF-1 canonical phonemes sha256_16, frozen at commit a85fc67 (PCF/PCA
# evidence package). Freeze check compares against this constant instead of
# the previous vacuous hash-then-rehash.
# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): geometry carrier updated to the
# CertifiedRealizationSet selected members; prior freeze anchor was
# "24ed41de6c78323a" (commit a85fc67 era) — kept here for traceability.
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"
BAR_STAGE_D_ID = 0.80    # H-derived observation stages (real measurement bar)
BAR_COMP_D_ID = 0.35     # composition stages (v2: real measured gate — the
                         # frozen bar is restored; failure is reported, never
                         # loosened)

BY_CONSTRUCTION_CAVEAT = (
    "endpoint equals registered target by construction (plan echo); "
    "not a conservation measurement"
)
EXPECTED_STAGES = (
    "P_registered", "Geometry_carrier", "H_ref_webster", "H_ref_KL",
    "H_wg_live", "Source_F0", "Syllable_CVC_nucleus", "Word_CV_end",
    "Sentence_last_V",
)


def _f_triple(formants) -> Tuple[float, float, float]:
    f = list(formants) + [float("nan")] * 3
    return (float(f[0]), float(f[1]), float(f[2]))


def _obs_from_H(freqs: np.ndarray, mag: np.ndarray) -> Tuple[float, float, float]:
    db = 20 * np.log10(np.asarray(mag, dtype=np.float64) + 1e-12)
    peaks = _formants(freqs, db, n=3)
    return _f_triple(peaks)


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    raw = json.load(open(PCF1, encoding="utf-8"))
    solver = ReferenceAcousticSolver()
    freqs = solver.freqs
    tm = TransitionModel()  # v2 geometry-derived (default)

    per_vowel = {}
    obs_ok = True
    comp_ok = True

    for v in VOWELS:
        comp = raw["components"][v]
        fm = comp["acoustic_signature"]["formants_meas_hz"]
        F0id = _f_triple([fm["F1"], fm["F2"], fm["F3"]])
        geom = [float(x) for x in comp["geometry"]["a44_cm2"]]
        geom_sha = sha16_obj(geom)

        # --- chain stages ---
        stages = []
        # 1. P registered identity (BY_CONSTRUCTION: authority echo)
        stages.append(("P_registered", F0id, "authority"))
        # 2. Geometry carrier (BY_CONSTRUCTION: identity not redefined by geometry)
        stages.append(("Geometry_carrier", F0id, "authority"))
        # 3. H_ref Webster — cross-family diagnostic (DEF-01 class), NOT the
        #    production identity-conservation bar (KL dual is the cert path).
        h_web = webster_H(geom, freqs)
        stages.append(("H_ref_webster", _obs_from_H(freqs, np.abs(h_web)), "cross_family"))
        # 4. H_ref KL dual (MEASUREMENT)
        h_ss = kl_statespace_H(geom, freqs)
        stages.append(("H_ref_KL", _obs_from_H(freqs, np.abs(h_ss)), "observation"))
        # 5. Live waveguide H (MEASUREMENT)
        try:
            h_wg = np.abs(waveguide_H(geom, freqs))
            stages.append(("H_wg_live", _obs_from_H(freqs, h_wg), "observation"))
        except Exception:
            stages.append(("H_wg_live", (float("nan"),) * 3, "observation"))
        # 6. Source / F0 realization (BY_CONSTRUCTION: authority echo)
        stages.append(("Source_F0", F0id, "authority"))
        # 7. Syllable (CVC) vowel endpoint — TransitionModel v2 solver-derived
        #    endpoint (geometry-derived; MEASUREMENT, bar 0.35)
        segs = tm.plan_cvc(v, geom, F0id, f0_hz=F0, c1="b", c2="b",
                           hold_ms=80.0, transition_ms=50.0)
        onset = segs[0]
        offset = segs[1]
        syl_F = _f_triple([onset.F1[-1], onset.F2[-1], onset.F3[-1]])
        stages.append(("Syllable_CVC_nucleus", syl_F, "composition"))
        # 8. Word = two syllables chained (bV.bV) — v2 solver-derived endpoint
        w_on = tm.plan_cv(v, geom, F0id, f0_hz=F0, consonant="b")
        w_off = tm.plan_vc(v, geom, F0id, f0_hz=F0, consonant="b")
        word_F = _f_triple([w_on.F1[-1], w_on.F2[-1], w_on.F3[-1]])
        stages.append(("Word_CV_end", word_F, "composition"))
        # 9. Sentence = sequence of CV holds — v2 solver-derived endpoint
        s_last = tm.plan_cv(v, geom, F0id, f0_hz=F0, consonant="d")
        sent_F = _f_triple([s_last.F1[-1], s_last.F2[-1], s_last.F3[-1]])
        stages.append(("Sentence_last_V", sent_F, "composition"))

        rows = []
        for name, Fobs, kind in stages:
            finite = all(np.isfinite(x) for x in Fobs)
            dist = d_id(F0id, Fobs, SCALES) if finite else float("inf")
            row = {
                "stage": name,
                "kind": kind,
                "observed_F1F2F3": list(Fobs),
                "registered_F1F2F3": list(F0id),
                "d_id": float(dist) if np.isfinite(dist) else None,
            }
            if kind == "authority":
                # BY_CONSTRUCTION record: informational, excluded from verdict
                row["type"] = "BY_CONSTRUCTION"
                row["excluded_from_pass"] = True
                row["caveat"] = BY_CONSTRUCTION_CAVEAT
            elif kind == "composition":
                # v2 (DR 2026-10-05): composition endpoints are solver-derived
                # from the planned geometry — REAL measurement, frozen bar
                # 0.35 restored as a gate (was BY_CONSTRUCTION plan echo)
                ok = finite and dist <= BAR_COMP_D_ID
                if not ok:
                    comp_ok = False
                row["type"] = "MEASUREMENT"
                row["ok"] = bool(ok)
                row["bar"] = BAR_COMP_D_ID
            elif kind == "cross_family":
                # RECORDED_ONLY: family gap diagnostic, not an identity bar
                row["type"] = "RECORDED_ONLY"
                row["excluded_from_pass"] = True
            else:
                # MEASUREMENT: the only gated class (bar 0.8, unchanged)
                ok = finite and dist <= BAR_STAGE_D_ID
                if not ok:
                    obs_ok = False
                row["type"] = "MEASUREMENT"
                row["ok"] = bool(ok)
            rows.append(row)

        # final vs initial — v2: the sentence endpoint is solver-derived from
        # the planned geometry, so this is now a real measurement (identical
        # to the gated Sentence_last_V stage, bar 0.35).
        final = stages[-1][1]
        d_final = d_id(F0id, final, SCALES) if all(np.isfinite(final)) else float("inf")

        per_vowel[v] = {
            "registered": list(F0id),
            "geometry_sha16": geom_sha,
            "stages": rows,
            "d_id_final_vs_initial": float(d_final) if np.isfinite(d_final) else None,
            "final_vs_initial": "v2 MEASUREMENT (gated with the composition bar)",
        }

    # --- gates: computed checks only ---
    nonrewrite = (pcf1_sha == PCF1_SHA16_FREEZE)  # fail-closed: missing file ⇒ False
    chain_recorded = all(
        tuple(r["stage"] for r in per_vowel[v]["stages"]) == EXPECTED_STAGES
        for v in VOWELS
    )
    webster_recorded = all(
        any(
            r["stage"] == "H_ref_webster" and r["d_id"] is not None
            and np.isfinite(r["d_id"])
            for r in per_vowel[v]["stages"]
        )
        for v in VOWELS
    )
    d_id_interface = all(
        any(
            r["type"] == "MEASUREMENT" and r["d_id"] is not None
            and np.isfinite(r["d_id"])
            for r in per_vowel[v]["stages"]
        )
        for v in VOWELS
    )

    gates = {
        "EP-11-2 KL/waveguide observation within d_id bar (0.8)": bool(obs_ok),
        "EP-11-3 v2 composition endpoints within d_id bar (0.35, real)": bool(comp_ok),
        "EP-11-4 full chain recorded P→…→Sentence": bool(chain_recorded),
        "EP-11-5 Webster cross-family recorded (recorded-only)": bool(webster_recorded),
        "EP-11-G01 PCF-1 freeze hash matches": bool(nonrewrite),
        "EP-11-G02 d_id interface used (not byte equality)": bool(d_id_interface),
    }
    all_pass = all(gates.values())

    # --- assertions: BY_CONSTRUCTION records kept for traceability ---
    # (only the authority self-comparison stages remain echoes; the composition
    # endpoints are real measurements since TransitionModel v2, DR 2026-10-05)
    assertions = [
        {
            "id": "EP-11-1 authority conservation (identity never rewritten)",
            "type": "BY_CONSTRUCTION",
            "excluded_from_pass": True,
            "detail": BY_CONSTRUCTION_CAVEAT,
            "stages": ["P_registered", "Geometry_carrier", "Source_F0"],
            "per_vowel_d_id": {
                v: [r["d_id"] for r in per_vowel[v]["stages"]
                    if r["type"] == "BY_CONSTRUCTION"]
                for v in VOWELS
            },
        },
    ]

    out = {
        "phase": "EP-11",
        "gate": "EP-11 Identity Conservation (P → … → Sentence)",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "assertions": assertions,
        "bars": {
            "d_id_observation_max": BAR_STAGE_D_ID,
            "d_id_composition_max": BAR_COMP_D_ID,
            "d_id_scales_hz": list(SCALES),
            "note": (
                "identity distance, not byte equality of waveforms; "
                "observation bar 0.8 unchanged; composition bar 0.35 restored "
                "as a REAL gate (v2, DR 2026-10-05 — composition endpoints are "
                "TransitionModel solver-derived from the planned geometry, no "
                "longer plan echoes)"
            ),
        },
        "per_vowel": per_vowel,
        "summary": (
            f"EP-11 {'PASS' if all_pass else 'FAIL'} — "
            + ", ".join(
                f"{v}:d_final={per_vowel[v]['d_id_final_vs_initial']}"
                for v in VOWELS
            )
        ),
        "next": [
            "EP-12 Runtime contract (READ-only identity; EXECUTE realization)",
            "EP-13 C++ alignment after Python schema freeze",
        ],
        "refs": [
            "docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md",
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 11",
            "identity_factory.identity_set.d_id",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    print(f"  PCF-1 sha16={pcf1_sha} (freeze {PCF1_SHA16_FREEZE})")
    for v in VOWELS:
        row = per_vowel[v]
        print(f"  {v}: d_final={row['d_id_final_vs_initial']} (v2 measurement, composition bar 0.35)")
        for s in row["stages"]:
            if s["type"] == "MEASUREMENT":
                print(f"      {s['stage']}: d_id={s['d_id']} ok={s['ok']}")
            elif s["type"] == "RECORDED_ONLY":
                print(f"      {s['stage']}: d_id={s['d_id']} (recorded only)")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
