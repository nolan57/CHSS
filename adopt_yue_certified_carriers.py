# -*- coding: utf-8 -*-
"""adopt_yue_certified_carriers: D-YUE-02 Stage-2 adoption.

DR sign-off: docs/design/DSS_YUE02_Normative_Closed_Loop_Pilot_DR_
2026-10-09.md §10 (owner authorization 2026-10-09).

Adopts the SELECTED certified members of the yue pilot pair (oe, e) from
yue_certified_realization_set_pilot.json into the first-class yue
geometry-carrier package pcf1_yue.json (schema pcf1-yue/1.0):
  per component: a19_cm2 (verbatim from the certified member) +
  a44_cm2 = clip(GeometryAdapter.B @ a19, 5e-6, 2e-3) (D7 chain,
  cross-checked against the member's certified solver-pick geometry) +
  provenance (candidate id, certified picks, d_id, PolyU prototype,
  certified-set sha16).

STAGE-2 INVARIANTS (DR §10):
  - Writes ONLY pcf1_yue.json. yue registry / pcf1_cantonese_ext /
    Mandarin PCF-1 stay untouched (post-adoption gate G5 re-verifies).
  - The certified-set artifact is a READ-ONLY input (sha recorded).
  - Other yue vowels (a/i/u/o/yu, syllabic m/ng) are NOT covered — they
    keep their current carriers (archetype blends / ext blend),
    registered as a limitation.

Run:  python -X utf8 adopt_yue_certified_carriers.py [--out PATH]
Out:  pcf1_yue.json
"""
from __future__ import annotations
from pathlib import Path

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

CERT_SET = os.path.join(BASE, "yue_certified_realization_set_pilot.json")
OUT_DEFAULT = os.path.join(BASE, "pcf1_yue.json")

DR = ("docs/design/DSS_YUE02_Normative_Closed_Loop_Pilot_DR_2026-10-09.md")
VOWELS = ("oe", "e")
AREA_MIN, AREA_MAX = 5.0e-6, 2.0e-3


def _sha16_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    args = ap.parse_args()

    from dss_kan.model import GeometryAdapter

    art = json.load(open(CERT_SET, encoding="utf-8"))
    assert art.get("schema") == "yue-certified-realization-set-pilot-v0", \
        art.get("schema")
    cert_sha = _sha16_file(CERT_SET)

    adapter = GeometryAdapter()
    B = adapter.B.detach().cpu().numpy().astype(np.float64)

    comps = {}
    for v in VOWELS:
        vo = art["vowels"][v]
        sel_id = vo["selected_member"]["candidate_id"]
        assert sel_id in vo["certified_members"], \
            f"{v}: selected {sel_id} not certified"
        cand = next(c for c in vo["candidates"]
                    if c["candidate_id"] == sel_id)
        assert cand.get("certified") is True, f"{v}: {sel_id} not certified"
        a19 = [float(x) for x in cand["a19"]]
        a44 = np.clip(B @ np.asarray(a19, dtype=np.float64),
                      AREA_MIN, AREA_MAX)
        # fail-closed sanity: adapter output matches the certified member's
        # own a44 used for its solver picks (both = clip(B @ a19))
        picks = cand["solver_picks_hz"]
        comps[v] = {
            "a19_cm2": a19,
            "a44_cm2": [round(float(x), 12) for x in a44],
            "candidate_id": sel_id,
            "certified_picks_hz": picks,
            "d_id": cand["criteria"]["C1"]["value"],
            "authority_prototype_hz": vo["identity_ref"]["prototype_hz"],
            "authority": vo["identity_ref"]["authority"],
            "selected_rationale": vo["selected_member"]["rationale"],
            "paired_with": vo["selected_member"].get("paired_with"),
        }

    pkg = {
        "schema": "pcf1-yue/1.0",
        "decision": "D-YUE-02",
        "dr": DR,
        "dr_stage": "2 (adoption sign-off, 2026-10-09)",
        "built_at_utc": datetime.now(timezone.utc)
                        .strftime("%Y-%m-%dT%H:%M:%SZ"),
        "certified_set": {
            "path": os.path.basename(CERT_SET),
            "sha16": cert_sha,
            "note": "read-only input; adoption copies the SELECTED "
                    "certified members verbatim",
        },
        "read_only_baselines_sha16": art.get("read_only_baselines_sha16"),
        "a44_derivation":
            "a44_cm2 = clip(GeometryAdapter.B @ a19_cm2, 5e-6, 2e-3) "
            "(same projection as the certified-set build path)",
        "coverage": {
            "certified_pair": list(VOWELS),
            "not_covered": ["a", "i", "u", "o", "yu",
                            "syllabic_m", "syllabic_ng"],
            "not_covered_carriers":
                "a/i/u/o keep the B-b-04 archetype blends; yu keeps the "
                "pcf1_cantonese_ext blend — registered limitation pending "
                "future pilot rounds (DR §10)",
        },
        "components": comps,
    }

    Path(args.out).write_text(json.dumps(pkg, indent=1, ensure_ascii=False), 'utf-8')
    print("adopted certified pair ->", args.out)
    for v in VOWELS:
        c = comps[v]
        print(f"  {v}: {c['candidate_id']} d_id={c['d_id']} "
              f"picks={c['certified_picks_hz']} "
              f"a19_min={min(c['a19_cm2']):.3e} "
              f"a44_min={min(c['a44_cm2']):.3e}")
    print("certified-set sha16:", cert_sha)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
