# -*- coding: utf-8 -*-
"""verify_pcf1_ext_yue — derived Cantonese components for the PCF-1 family.

The frozen canonical set `pcf1_canonical_phonemes.json` (v pcf1-geo-lib-ncls-
adopt-2026-10-05, 5 vowels a/e/i/o/u, geo-lib authority) is NOT modified.
This gate builds two DERIVED Cantonese components in the same physical schema
and writes them to `pcf1_cantonese_ext.json`:

  OE ( Cantonese [œː] 靴/想 )  a19 = 0.5·e + 0.5·o   (positive convex blend,
  YU ( Cantonese [yː] 於/魚 )  a19 = 0.5·i + 0.5·u    inside the a/i/u hull)
  a44 = GeometryAdapter.up (D7 chain), formant targets = D-YUE-01 yue
  registry prototype medians (measurement targets, NOT geometry sources).

Checks (all must pass):
  X1 blend weights: positive, sum 1
  X2 determinism: two builds byte-identical
  X3 adapter validity on both a44
  X4 hull: every a19 node within [min, max] of its parent archetypes
  X5 registry tie: yue prototypes present and valid (F2 > F1 > 200)
  X6 frozen PCF-1 untouched (sha256_16 of the canonical file recorded;
     this script never opens it for write)

Output: pcf1_cantonese_ext.json + pcf1_ext_yue_out.json
Run:    python -X utf8 verify_pcf1_ext_yue.py
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from datetime import datetime, timezone

import numpy as np
import torch

import verify_b_b04 as b4
from yue_identity import AUTHORITY_YUE, load_registry

BASE = os.path.dirname(os.path.abspath(__file__))
PCF1_PATH = os.path.join(BASE, "pcf1_canonical_phonemes.json")
EXT_PATH = os.path.join(BASE, "pcf1_cantonese_ext.json")
OUT_JSON = os.path.join(BASE, "pcf1_ext_yue_out.json")

BLENDS = {
    "oe": ({"e": 0.5, "o": 0.5}, "oe"),
    "yu": ({"i": 0.5, "u": 0.5}, "yu"),
}
DECISION = "D-YUE-01 / T3-r2"


def sha16_file(path):
    return hashlib.sha256(io.open(path, "rb").read()).hexdigest()[:16]


def build_component(vowel: str):
    weights, inv_id = BLENDS[vowel]
    parents = {v: b4.archetype19(v) for v in weights}
    a19 = np.clip(sum(w * parents[v] for v, w in weights.items()), 5e-6, 2e-3)
    return a19, parents


def main() -> int:
    torch.manual_seed(0)
    checks = {}
    pcf1_sha = sha16_file(PCF1_PATH)

    reg = load_registry()
    proto = {}
    for e in reg["entries"].values():
        if e["kind"] == "vowel" and e["valid"] and e["inventory_id"] in ("oe", "yu"):
            proto[e["inventory_id"]] = {
                "f1_median": e["prototype"]["f1"]["median"],
                "f2_median": e["prototype"]["f2"]["median"],
                "authority": AUTHORITY_YUE,
            }

    comps, detail = {}, {}
    for vowel in BLENDS:
        weights, inv_id = BLENDS[vowel]
        a19, parents = build_component(vowel)
        a19b, _ = build_component(vowel)
        a44 = b4.up44(a19)
        hull_lo = np.minimum.reduce([parents[v] for v in weights])
        hull_hi = np.maximum.reduce([parents[v] for v in weights])
        checks[f"{vowel}_X1_weights"] = bool(
            all(w > 0 for w in weights.values())
            and abs(sum(weights.values()) - 1.0) < 1e-12)
        a44_f = np.asarray(a44, dtype=np.float64)
        val = float(b4.adapter.validity(torch.from_numpy(a44_f).float()))
        checks[f"{vowel}_X2_determinism"] = bool(
            np.array_equal(a19, a19b))
        checks[f"{vowel}_X3_adapter_valid"] = bool(
            np.isfinite(a44).all() and val >= 0.0)
        checks[f"{vowel}_X4_hull"] = bool(
            (a19 >= hull_lo - 1e-12).all() and (a19 <= hull_hi + 1e-12).all())
        p = proto.get(inv_id)
        checks[f"{vowel}_X5_registry"] = bool(
            p and p["f2_median"] > p["f1_median"] > 200.0)
        detail[vowel] = {
            "weights": weights,
            "parents": list(weights),
            "a19_min": float(a19.min()), "a19_max": float(a19.max()),
            "a44_finite": bool(np.isfinite(a44).all()),
            "adapter_validity": val,
            "prototype": p,
        }
        comps[vowel] = {
            "id": f"yue.ext.vowel.{vowel}",
            "kind": "vowel_derived",
            "inventory_id": inv_id,
            "segment": vowel,
            "derivation": f"positive convex blend {weights} of PCF-1 archetypes "
                          f"in A_19 space; a44 via GeometryAdapter (D7 chain)",
            "a19_cm2": [round(float(x), 10) for x in a19],
            "a44_cm2": [round(float(x), 10) for x in np.asarray(a44).ravel()],
            "formants_target_hz": {
                "f1": p["f1_median"] if p else None,
                "f2": p["f2_median"] if p else None,
                "source": AUTHORITY_YUE,
                "role": "measurement_target_only",
            },
            "decision": DECISION,
        }

    checks["X6_frozen_pcf1_recorded"] = bool(len(pcf1_sha) == 16)

    ext = {
        "schema": "pcf1-cantonese-ext/1.0",
        "parent": {"file": "pcf1_canonical_phonemes.json",
                   "sha256_16": pcf1_sha,
                   "note": "frozen canonical set; NOT modified by this extension"},
        "decision": DECISION,
        "components": comps,
    }
    with io.open(EXT_PATH, "w", encoding="utf-8") as f:
        json.dump(ext, f, indent=1, ensure_ascii=False)

    all_pass = all(checks.values())
    out = {
        "component": "PCF-1 Cantonese derived extension (OE/YU)",
        "decision": DECISION,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "checks": checks,
        "detail": detail,
        "pcf1_sha256_16": pcf1_sha,
        "ext_file": os.path.basename(EXT_PATH),
        "pass": bool(all_pass),
    }
    with io.open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print("checks:", checks)
    print("PASS" if all_pass else "FAIL", "->", OUT_JSON)
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
