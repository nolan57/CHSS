# -*- coding: utf-8 -*-
"""verify_p1_0_primitive_gate: P1-0 Executable Phoneme Realization Gate.

Order (review 2026-10-03):
  P0/P1-Primitive Construction  →  P1-0  →  P1-1 Pareto …  →  regressions

This gate proves primitives EXECUTE and are REPRODUCIBLE before any
P1 retarget / PCA-R / KLRenderer / 5-vowel regression.

P1-0.1 Identity
P1-0.2 Articulatory validity
P1-0.3 Acoustic anchor validity
P1-0.4 Executable realization   (must actually execute)
P1-0.5 Renderer reproducibility (same object → same result)

Vowels execute through:
  Primitive → a44 → AcousticState → Trajectory → KLRenderer → AudioBuffer

Consonants (L1-only) execute structurally (articulation → planned area event);
full consonant audio is deferred to event-source / L2 anchors (not required here).

Writes verify_p1_0_primitive_out.json

Run:  python -X utf8 verify_p1_0_primitive_gate.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from acoustic_state import acoustic_state_from_geometry
from dss_runtime import RuntimeContext, RuntimeState
from phoneme_primitive import (
    DATA_LAYERS, HARD_RULE_19_TO_44, PRINCIPLE,
    load_inventory, p1_0_suite, build_primitive, default_l1_inventory,
)
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import ExecutionContext, ExecutablePhoneme
from kl_renderer import KLRenderer, DEFAULT_PARAMS

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "verify_p1_0_primitive_out.json")
TARGET_SR = 44100
VOWELS = ["a", "i", "u", "e", "o"]
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}


def make_vowel_renderer_fn(exe_v):
    def _run():
        traj = exe_v.execute(ExecutionContext(f0=120.0, duration_ms=200.0))
        rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44")
        rstate = RuntimeState()
        r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF))
        r.prepare(rctx, rstate)
        buf = r.render(traj, rctx, rstate)
        r.finalize()
        y = np.asarray(buf.data, dtype=np.float64)
        ok = bool(y.size > 1000 and np.isfinite(y).all() and np.abs(y).max() > 1e-4)
        return ok, {
            "n": int(y.size),
            "sha16": buf.sha16(),
            "peak": float(np.abs(y).max()) if y.size else 0.0,
        }
    return _run


def main() -> int:
    pkg = json.load(open(PCF1, encoding="utf-8"))
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()

    inv = load_inventory()

    # Attach real a44 from geo-lib / PCF-1 onto vowel primitives
    raws = {r["primitive_id"]: dict(r) for r in default_l1_inventory()}
    for v in VOWELS:
        a44 = a44_lib[v]
        raws[v]["articulation"]["a44_m2"] = tuple(float(x) for x in a44)
        inv[v] = build_primitive(raws[v])

    # Executable path for vowels (PCA-3 + KLRenderer)
    renderer_fns = {}
    exe = {}
    for v in VOWELS:
        comp = component_from_pcf1(pkg["components"][v],
                                   identity_contract=P13IdentityContract())
        exe[v] = ExecutablePhoneme(comp)
        renderer_fns[v] = make_vowel_renderer_fn(exe[v])

    suite = p1_0_suite(inv, renderer_fns=renderer_fns)

    # Extra: AcousticState vs primitive anchors (vowels)
    anchor_rows = {}
    for v in VOWELS:
        st = acoustic_state_from_geometry(v, a44_lib[v])
        ac = inv[v].acoustic
        e1 = abs(st.formant.f1_hz - ac.f1_anchor_hz) if ac.f1_anchor_hz else None
        e2 = abs(st.formant.f2_hz - ac.f2_anchor_hz) if ac.f2_anchor_hz else None
        anchor_rows[v] = {
            "AcousticState_F1F2": [st.formant.f1_hz, st.formant.f2_hz],
            "anchor_F1F2": [ac.f1_anchor_hz, ac.f2_anchor_hz],
            "e1": e1, "e2": e2,
            "identity_sha16": inv[v].sha16(),
        }

    # Hard rule evidence
    n_vowel_pass = sum(1 for r in suite["rows"] if r["primitive_id"] in VOWELS and r["PASS"])
    payload = {
        "gate": "P1-0 Executable Phoneme Realization Gate",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "principle": PRINCIPLE,
        "data_layers": DATA_LAYERS,
        "corpus_required_for_primitives": False,
        "hard_rule_19_to_44": HARD_RULE_19_TO_44,
        "pipeline_order": [
            "P0/P1 Primitive Construction",
            "P1-0 Executable Primitive Gate",
            "P1-1 Constrained Pareto Retarget",
            "P1-2 Acoustic validation",
            "P1-3 Physical/tube validation",
            "P1-4 Collateral budget",
            "P1-5 Regression (PCA-R / KLRenderer / 5-vowel)",
            "P1-6 Phase-2 decision (NOT automatic 19→44)",
        ],
        "inventory_source": "phonological knowledge (L1) + geo-lib anchors (L2 vowels)",
        "n_primitives": suite["n_primitives"],
        "n_pass": suite["n_pass"],
        "PASS": suite["PASS"],
        "rows": suite["rows"],
        "vowel_anchor_check": anchor_rows,
        "vowel_executable_n_pass": n_vowel_pass,
        "note": (
            "Consonants are L1-only here (no large corpus). L2 reference audio "
            "(e.g. PolyU male/female tokens) is calibration evidence, not a "
            "prerequisite for the object. L3 coarticulation is deferred."
        ),
        "next": (
            "With P1-0 GREEN, enter P1-1 Pareto retarget on mid-vowel a44 "
            "(formants_meas frozen). Do not authorize 19→44 from 5-vowel GREEN."
        ),
    }
    import pathlib
    pathlib.Path(OUT).write_text(
        json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("P1-0", "PASS" if suite["PASS"] else "FAIL",
          f"{suite['n_pass']}/{suite['n_primitives']}")
    print("vowels executable", n_vowel_pass, "/", len(VOWELS))
    for r in suite["rows"]:
        if not r["PASS"]:
            failed = [k for k, c in r["checks"].items() if not c["ok"]]
            print(" FAIL", r["primitive_id"], failed)
    return 0 if suite["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
