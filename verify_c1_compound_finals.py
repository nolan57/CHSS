# -*- coding: utf-8 -*-
"""verify_c1_compound_finals: freeze the adopted C1 compound-final method.

Adoption: R-10 owner ACCEPT 2026-12-16 (「所有C1发音最像最准！」).
DR: docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md
Evidence: audition_compound_final_trajectory_out.json
Decision log: 2026-12-16.

This gate protects the pre-registered method from silent retuning: the anchor
declaration, trajectory endpoints, hold shape, both sentence builders and the
named golden re-bless are checked against frozen values. It is not a listening
test and does not claim sentence intelligibility (R-8 block 2 remains open).

Run:  python -X utf8 verify_c1_compound_finals.py
Out:  verify_c1_compound_finals_out.json
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent

import render_sentence_runtime as R

OUT = ROOT / "verify_c1_compound_finals_out.json"
GOLDEN = ROOT / "golden" / "render_baseline.json"
CARRIER = ROOT / "pcf1_yue_l3_female.json"
GOLDEN_SHA16 = "1efb985abe9a6de8"
CARRIER_SHA16 = "aadd5fa4ed714545"

# Frozen from DR §4.1 / audition_compound_final_trajectory_out.json (declared
# BEFORE render). Changing any field here is a new sound change, not a fix.
EXPECTED = {
    "ei":  {"onset": "e", "offset": "i", "shape": "linear", "hold_ratio": 0.0},
    "ai":  {"onset": "a", "offset": "i", "shape": "linear", "hold_ratio": 0.0},
    "au":  {"onset": "a", "offset": "u", "shape": "linear", "hold_ratio": 0.0},
    "ou":  {"onset": "o", "offset": "u", "shape": "linear", "hold_ratio": 0.0},
    "iu":  {"onset": "i", "offset": "u", "shape": "linear", "hold_ratio": 0.0},
    "ui":  {"onset": "u", "offset": "i", "shape": "linear", "hold_ratio": 0.0},
    "aau": {"onset": "a", "offset": "u", "shape": "hold_glide", "hold_ratio": 0.55},
    "eoi": {"onset": "eoi_l3_static", "offset": "iu_front_round_proxy",
            "shape": "linear", "hold_ratio": 0.0},
}


def check(results, name, ok, detail):
    results.append({"check": name, "pass": bool(ok), "detail": detail})
    print(("  PASS " if ok else "  FAIL ") + name + ": " + str(detail)[:200])


def main():
    r = []
    declared = {k: dict(v) for k, v in R.C1_COMPOUND_FINALS.items()}
    check(r, "C1_DECLARE_FROZEN", declared == EXPECTED,
          "8 finals, onset/offset/shape/hold exactly as pre-registered")

    # endpoints must equal the declared anchors; eoi's offset is the declared
    # proxy, not an adopted carrier.
    ep_ok = True
    ep_detail = {}
    for fin, spec in EXPECTED.items():
        a0, a1 = R.c1_final_endpoints(fin)
        g0, g1 = R.c1_final_geom(fin, 0.0), R.c1_final_geom(fin, 1.0)
        ok = (np.allclose(g0, a0) and np.allclose(g1, a1)
              and g0.shape == (44,) and np.isfinite(g0).all())
        ep_ok &= bool(ok)
        ep_detail[fin] = bool(ok)
    check(r, "C1_ENDPOINTS", ep_ok, ep_detail)

    # transparent finals move; aau holds the onset through 55% then glides.
    dyn = {}
    for fin in ("ei", "ai", "au", "ou", "iu", "ui"):
        dyn[fin] = not np.allclose(R.c1_final_geom(fin, 0.0),
                                   R.c1_final_geom(fin, 1.0))
    dyn["aau_hold"] = np.allclose(R.c1_final_geom("aau", 0.0),
                                  R.c1_final_geom("aau", 0.5))
    dyn["aau_glides"] = not np.allclose(R.c1_final_geom("aau", 0.0),
                                        R.c1_final_geom("aau", 1.0))
    check(r, "C1_DYNAMIC_SHAPE", all(dyn.values()), dyn)

    proxy = 0.5 * R.canonical_a44_of("i") + 0.5 * R.canonical_a44_of("u")
    check(r, "C1_EOI_PROXY_DECLARED",
          np.allclose(R.c1_final_endpoints("eoi")[1], proxy),
          "offset = 0.5*i_L3+0.5*u_L3 (declared proxy; not an adopted carrier)")

    non = {}
    for fin in ("a", "e", "i", "o", "u", "oe", "m", "ŋ"):
        non[fin] = R.c1_final_geom(fin, 0.5) is None
    check(r, "C1_NON_C1_UNCHANGED", all(non.values()), non)

    # parametric builder: C1 stable phase moves, monophthong stays constant,
    # and a rebuild is bit-identical.
    def stable(fin):
        tr = R.build_sentence([{"onset": None, "final": fin, "tone": 1}])
        return [np.asarray(f.geometry, dtype=np.float64)
                for f in tr.frames if f.phase == R.Phase.STABLE]

    s_ei, s_ei2, s_a = stable("ei"), stable("ei"), stable("a")
    check(r, "C1_PARAMETRIC_MOVES",
          len(s_ei) > 2 and not np.allclose(s_ei[0], s_ei[-1]),
          f"ei stable frames={len(s_ei)}")
    check(r, "C1_MONOPHTHONG_CONSTANT",
          len(s_a) > 2 and all(np.allclose(g, s_a[0]) for g in s_a),
          f"a stable frames={len(s_a)}")
    check(r, "C1_DETERMINISTIC",
          len(s_ei) == len(s_ei2) and all(np.allclose(x, y)
                                        for x, y in zip(s_ei, s_ei2)),
          "two build_sentence runs identical")

    src = (ROOT / "render_sentence_runtime.py").read_text(encoding="utf-8")

    def segment(sig, nxt):
        i = src.find(sig)
        j = src.find(nxt, i + 1)
        return src[i:j] if i != -1 and j != -1 else ""

    para = segment("def build_sentence(", "def _build_from_template(")
    templ = segment("def _build_from_template(", "def _render_at(")
    check(r, "C1_BOTH_BUILDERS",
          "add_stable_vowel" in para and "_vowel_frame_geom" in templ,
          "parametric uses add_stable_vowel; template uses _vowel_frame_geom")

    gold = json.loads(GOLDEN.read_text(encoding="utf-8"))
    check(r, "C1_GOLDEN_NAMED",
          "C1" in gold.get("sound_change", "")
          and gold["sha256_float32"].startswith(GOLDEN_SHA16),
          f"sound_change + hash {gold['sha256_float32'][:16]}")

    carrier_sha = hashlib.sha256(CARRIER.read_bytes()).hexdigest()[:16]
    check(r, "C1_CARRIER_UNTOUCHED",
          carrier_sha == CARRIER_SHA16
          and gold["canonical_voice"]["carrier_sha16"] == CARRIER_SHA16
          and gold["canonical_voice"]["tract_len_m"] == 0.145,
          f"female L3 carrier sha16 {carrier_sha}, 0.145 m, D-YUE-03 intact")

    n = len(r)
    passed = sum(x["pass"] for x in r)
    out = {
        "schema": "dss_c1_compound_finals_v1",
        "date": "2026-12-16",
        "decision": "R-10 owner ACCEPT 2026-12-16 (all C1 most like/most accurate)",
        "dr": "docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md",
        "evidence": "audition_compound_final_trajectory_out.json",
        "scope": "adopted rendering method; not a listening test; R-8 block 2 open",
        "verdict": passed == n,
        "passed": passed,
        "total": n,
        "checks": r,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nC1 GATE {'PASS' if out['verdict'] else 'FAIL'} ({passed}/{n}) -> {OUT}")
    return 0 if out["verdict"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
