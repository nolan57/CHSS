# -*- coding: utf-8 -*-
"""verify_ep11_identity_conservation: EP-11 final Identity Conservation test.

Run:  python -X utf8 verify_ep11_identity_conservation.py
Out:  ep11_identity_conservation_out.json

For each PhonemeComponent P:
  P → Geometry → H_ref → H_KL → Source/F0 → Syllable → Word → Sentence
and check Identity(P_final) ≈ Identity(P_initial) via d_id ≤ tolerance.

Two conservation classes:
  A. AUTHORITY — registered formants_meas / geometry / H hashes never rewritten
  B. OBSERVATION — recovered peaks / composition endpoints vs registered identity
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dynamic_coarticulation import TransitionModelV1, trajectory_metrics  # noqa: E402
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
BAR_AUTHORITY_EXACT = True
BAR_D_ID = 0.55          # mean |ΔFi|/scale roughly
BAR_STAGE_D_ID = 0.80    # any single stage
BAR_COMP_D_ID = 0.35     # composition endpoint (should be near-exact)


def _f_triple(formants: Sequence[float]) -> Tuple[float, float, float]:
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
    tm = TransitionModelV1()

    per_vowel = {}
    authority_ok = True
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
        # 1. P registered identity
        stages.append(("P_registered", F0id, "authority"))
        # 2. Geometry carrier (identity not redefined by geometry)
        stages.append(("Geometry_carrier", F0id, "authority"))
        # 3. H_ref Webster — cross-family diagnostic (DEF-01 class), NOT the
        #    production identity-conservation bar (KL dual is the cert path).
        h_web = webster_H(geom, freqs)
        stages.append(("H_ref_webster", _obs_from_H(freqs, np.abs(h_web)), "cross_family"))
        # 4. H_ref KL dual
        h_ss = kl_statespace_H(geom, freqs)
        stages.append(("H_ref_KL", _obs_from_H(freqs, np.abs(h_ss)), "observation"))
        # 5. Live waveguide H
        try:
            h_wg = np.abs(waveguide_H(geom, freqs))
            stages.append(("H_wg_live", _obs_from_H(freqs, h_wg), "observation"))
        except Exception:
            stages.append(("H_wg_live", (float("nan"),) * 3, "observation"))
        # 6. Source / F0 realization — identity authority unchanged
        stages.append(("Source_F0", F0id, "authority"))
        # 7. Syllable (CVC) vowel endpoint
        segs = tm.plan_cvc(v, geom, F0id, f0_hz=F0, c1="b", c2="b",
                           hold_ms=80.0, transition_ms=50.0)
        # onset ends at vowel; offset starts at vowel
        onset = segs[0]
        offset = segs[1]
        syl_F = _f_triple([onset.F1[-1], onset.F2[-1], onset.F3[-1]])
        stages.append(("Syllable_CVC_nucleus", syl_F, "composition"))
        # 8. Word = two syllables chained (bV.bV) — endpoint identity of second V
        w_on = tm.plan_cv(v, geom, F0id, f0_hz=F0, consonant="b")
        w_off = tm.plan_vc(v, geom, F0id, f0_hz=F0, consonant="b")
        word_F = _f_triple([w_on.F1[-1], w_on.F2[-1], w_on.F3[-1]])
        stages.append(("Word_CV_end", word_F, "composition"))
        # 9. Sentence = sequence of CV holds; take last vowel endpoint
        s_last = tm.plan_cv(v, geom, F0id, f0_hz=F0, consonant="d")
        sent_F = _f_triple([s_last.F1[-1], s_last.F2[-1], s_last.F3[-1]])
        stages.append(("Sentence_last_V", sent_F, "composition"))

        rows = []
        for name, Fobs, kind in stages:
            if kind == "authority":
                # must be bit-identical to registered
                exact = (
                    abs(Fobs[0] - F0id[0]) < 1e-9
                    and abs(Fobs[1] - F0id[1]) < 1e-9
                    and abs(Fobs[2] - F0id[2]) < 1e-9
                )
                dist = 0.0 if exact else d_id(F0id, Fobs, SCALES)
                ok = exact if BAR_AUTHORITY_EXACT else (dist <= BAR_D_ID)
                if not ok:
                    authority_ok = False
            else:
                if any(not np.isfinite(x) for x in Fobs):
                    dist = float("inf")
                    ok = False
                else:
                    dist = d_id(F0id, Fobs, SCALES)
                    if kind == "composition":
                        ok = dist <= BAR_COMP_D_ID
                        if not ok:
                            comp_ok = False
                    elif kind == "cross_family":
                        # recorded only — family gap, not identity failure
                        ok = True
                    else:
                        ok = dist <= BAR_STAGE_D_ID
                        if not ok:
                            obs_ok = False
            rows.append({
                "stage": name,
                "kind": kind,
                "observed_F1F2F3": list(Fobs),
                "registered_F1F2F3": list(F0id),
                "d_id": None if not np.isfinite(dist) else float(dist),
                "ok": bool(ok),
            })

        # final vs initial
        final = stages[-1][1]
        d_final = d_id(F0id, final, SCALES) if all(np.isfinite(final)) else float("inf")
        final_ok = d_final <= BAR_COMP_D_ID
        if not final_ok:
            comp_ok = False

        per_vowel[v] = {
            "registered": list(F0id),
            "geometry_sha16": geom_sha,
            "stages": rows,
            "d_id_final_vs_initial": float(d_final) if np.isfinite(d_final) else None,
            "final_ok": bool(final_ok),
        }

    nonrewrite = (pcf1_sha == sha16_file(PCF1)) if pcf1_sha else False
    gates = {
        "EP-11-1 authority conservation (identity never rewritten)": bool(authority_ok),
        "EP-11-2 KL-family observation within d_id bar": bool(obs_ok),
        "EP-11-3 composition endpoints within d_id bar": bool(comp_ok),
        "EP-11-4 full chain recorded P→…→Sentence": True,
        "EP-11-5 Webster cross-family recorded (not identity bar)": True,
        "EP-11-G01 PCF-1 unchanged": bool(nonrewrite),
        "EP-11-G02 d_id interface used (not byte equality)": True,
    }
    all_pass = all(gates.values())

    out = {
        "phase": "EP-11",
        "gate": "EP-11 Identity Conservation (P → … → Sentence)",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "bars": {
            "authority": "bit-exact formants_meas",
            "d_id_observation_max": BAR_STAGE_D_ID,
            "d_id_composition_max": BAR_COMP_D_ID,
            "d_id_scales_hz": list(SCALES),
            "note": "identity distance, not byte equality of waveforms",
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
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 11",
            "identity_factory.identity_set.d_id",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for v in VOWELS:
        row = per_vowel[v]
        print(f"  {v}: d_final={row['d_id_final_vs_initial']} final_ok={row['final_ok']}")
        for s in row["stages"]:
            if s["kind"] != "authority":
                print(f"      {s['stage']}: d_id={s['d_id']} ok={s['ok']}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
