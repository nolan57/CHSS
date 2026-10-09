# -*- coding: utf-8 -*-
"""yue_identity: Cantonese identity registry (plan Step 4) + scoped resolver (Step 5).

Decision D-YUE-01 (README decision log, 2026-10-09):
  Cantonese is the primary / default language profile. PolyU CLC reference
  measurements become the NORMATIVE identity authority for the yue profile v1.
  Mandarin (zh) identity values are UNCHANGED — the frozen geo-lib anchors —
  and stay reachable through resolve("zh", token) (plan Step 7 dual-language
  regression: Mandarin old input -> identical identity).

Design rules (DSS_Multilingual_Dialect_Vowel_Identity_Technical_Plan.md):
  YUE-P1  measure first — per-speaker (M/F) PolyU measurements retained;
          never write a single speaker's values as canonical.
  YUE-P2  identity = distribution — prototype = median + p10/p90 bounds
          (not a single point / not a plain mean).
  §10     tone independent — canonical segment ids carry NO tone digits;
          tone lives beside the segment, never fused ("aa1" is reference
          metadata, not the identity key).
  Step 5  (language, token) -> Identity — unscoped token resolution is
          forbidden; unknown languages raise.

Authority tags:
  polyu_clc_reference_yue_v1                     — normative for yue (D-YUE-01)
  geo-lib formants_meas (frozen legacy)          — normative for zh (unchanged)
  geo-lib formants_meas (legacy fallback)        — registry input missing/invalid

Write registry evidence:  python -X utf8 yue_identity.py
  -> data_pipeline/yue_identity_registry.json
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

VOWEL_ANCHORS_JSON = os.path.join(BASE, "data_pipeline", "polyu_vowel", "l2_anchors.json")
INITIAL_ANCHORS_JSON = os.path.join(BASE, "data_pipeline", "polyu_initial", "l2_anchors.json")
REGISTRY_OUT_JSON = os.path.join(BASE, "data_pipeline", "yue_identity_registry.json")

REGISTRY_VERSION = "1.0"
DECISION_ID = "D-YUE-01"
AUTHORITY_YUE = "polyu_clc_reference_yue_v1"
AUTHORITY_ZH = "geo-lib formants_meas (frozen legacy)"
AUTHORITY_FALLBACK = "geo-lib formants_meas (legacy fallback)"

DEFAULT_LANGUAGE = "yue"
LANGUAGE_ALIASES = {
    "yue": "yue", "cantonese": "yue", "yuе": "yue",
    "zh": "zh", "cmn": "zh", "zho": "zh", "mandarin": "zh", "chinese": "zh",
}

# Step-7 frozen oracle: the pre-flip geo-lib anchors from
# phoneme_primitive.default_l1_inventory() (2026-10-03 freeze).
# These must NEVER change — the dual-language regression asserts them.
LEGACY_ZH_VOWELS: Dict[str, tuple] = {
    "a": (645.0, 1494.0, 2651.0),
    "i": (490.0, 1593.0, 2745.0),
    "u": (462.0, 1305.0, 2769.0),
    "e": (548.0, 1481.0, 2766.0),
    "o": (580.0, 1329.0, 2709.0),
    "oe": (550.0, 1600.0, 2500.0),
    "yu": (300.0, 2100.0, 2800.0),
}

VOWEL_FIELDS = {
    "f1": "lpc_F1", "f2": "lpc_F2", "f3": "lpc_F3",
    "duration_ms": "dur_ms", "spec_centroid_hz": "spec_centroid_hz",
}
INITIAL_FIELDS = {
    "centroid_hz": "spec_centroid_hz",
    "high_band_ratio": "high_band_ratio",
    "low_band_ratio": "low_band_ratio",
    "voicing_ac": "voicing_ac_peak",
    "onset_dur_ms": "onset_dur_ms",
    "duration_ms": "dur_ms",
}


def _stats(xs) -> Optional[Dict[str, Any]]:
    """YUE-P2 distribution summary: median + p10/p90 + min/max + n."""
    a = np.asarray(
        [float(x) for x in xs if x is not None and math.isfinite(float(x))],
        dtype=np.float64,
    )
    if a.size == 0:
        return None
    return {
        "median": float(np.median(a)),
        "p10": float(np.percentile(a, 10)),
        "p90": float(np.percentile(a, 90)),
        "min": float(a.min()),
        "max": float(a.max()),
        "n": int(a.size),
    }


def _mtime_key(*paths: str) -> tuple:
    out = []
    for p in paths:
        try:
            st = os.stat(p)
            out.append((p, st.st_mtime_ns, st.st_size))
        except OSError:
            out.append((p, None, None))
    return tuple(out)


_CACHE: Dict[str, Any] = {"key": None, "registry": None}


def _load_json(path: str) -> Optional[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def build_registry() -> Dict[str, Any]:
    """Step 4 — Cantonese registry from PolyU measurement evidence (YUE-P1/P2)."""
    vow = _load_json(VOWEL_ANCHORS_JSON)
    ini = _load_json(INITIAL_ANCHORS_JSON)
    entries: Dict[str, Dict[str, Any]] = {}
    sources: Dict[str, str] = {}
    missing: list = []

    if vow:
        sources["vowels"] = os.path.relpath(VOWEL_ANCHORS_JSON, BASE).replace("\\", "/")
        for letter, row in sorted(vow.get("anchors", {}).items()):
            speakers = {}
            for gender, feats in (row.get("speakers") or {}).items():
                speakers[gender] = {
                    k: feats.get(src) for k, src in VOWEL_FIELDS.items()
                    if feats.get(src) is not None
                } | ({"file": feats["file"]} if feats.get("file") else {})
            proto = {
                k: _stats([sp.get(k) for sp in speakers.values()])
                for k in VOWEL_FIELDS
            }
            ok = bool(
                proto.get("f1") and proto.get("f2")
                and proto["f1"]["median"] > 200.0
                and proto["f2"]["median"] > proto["f1"]["median"]
            )
            inv_id = row.get("inventory_id") or letter
            entries[f"yue.vowel.{letter}"] = {
                "id": f"yue.vowel.{letter}",
                "kind": "vowel",
                "segment": letter,
                "ipa": row.get("ipa"),
                "inventory_id": inv_id,
                "reference": {
                    "jyutping": row.get("jyutping"),
                    "token": row.get("token"),
                    "source": vow.get("source"),
                    "speakers": sorted(speakers),
                },
                "speakers": speakers,
                "prototype": proto,
                "valid": ok,
                "authority": AUTHORITY_YUE,
                "decision": DECISION_ID,
            }
    else:
        missing.append(os.path.relpath(VOWEL_ANCHORS_JSON, BASE).replace("\\", "/"))

    if ini:
        sources["initials"] = os.path.relpath(INITIAL_ANCHORS_JSON, BASE).replace("\\", "/")
        for letter, row in sorted(ini.get("anchors", {}).items()):
            speakers = {}
            for gender, feats in (row.get("speakers") or {}).items():
                speakers[gender] = {
                    k: feats.get(src) for k, src in INITIAL_FIELDS.items()
                    if feats.get(src) is not None
                } | ({"file": feats["file"]} if feats.get("file") else {})
            proto = {
                k: _stats([sp.get(k) for sp in speakers.values()])
                for k in INITIAL_FIELDS
            }
            ok = bool(proto.get("centroid_hz") and proto.get("onset_dur_ms"))
            entries[f"yue.initial.{letter}"] = {
                "id": f"yue.initial.{letter}",
                "kind": "initial",
                "segment": letter,
                "ipa": row.get("ipa"),
                "inventory_id": letter,
                "reference": {
                    "jyutping": row.get("jyutping"),
                    "token": row.get("token"),
                    "source": ini.get("source"),
                    "speakers": sorted(speakers),
                },
                "speakers": speakers,
                "prototype": proto,
                "valid": ok,
                "authority": AUTHORITY_YUE,
                "decision": DECISION_ID,
            }
    else:
        missing.append(os.path.relpath(INITIAL_ANCHORS_JSON, BASE).replace("\\", "/"))

    return {
        "registry_version": REGISTRY_VERSION,
        "decision": DECISION_ID,
        "authority_yue": AUTHORITY_YUE,
        "authority_zh": AUTHORITY_ZH,
        "default_language": DEFAULT_LANGUAGE,
        "sources": sources,
        "missing_sources": missing,
        "tone_independence": "segment ids carry no tone digits (plan §10)",
        "n_entries": len(entries),
        "entries": entries,
    }


def load_registry() -> Dict[str, Any]:
    key = _mtime_key(VOWEL_ANCHORS_JSON, INITIAL_ANCHORS_JSON)
    if _CACHE["registry"] is None or _CACHE["key"] != key:
        _CACHE["registry"] = build_registry()
        _CACHE["key"] = key
    return _CACHE["registry"]


def _legacy_vowel_anchor(inventory_id: str, authority: str) -> Dict[str, Any]:
    f1, f2, f3 = LEGACY_ZH_VOWELS[inventory_id]
    return {
        "entry_id": f"zh.vowel.{inventory_id}",
        "f1": f1, "f2": f2, "f3": f3,
        "authority": authority,
    }


def vowel_anchor(inventory_id: str) -> Dict[str, Any]:
    """Inventory id -> yue registry prototype anchor (median), with legacy fallback.

    Called by phoneme_primitive.default_l1_inventory() for every vowel.
    """
    reg = load_registry()
    if not reg["missing_sources"]:
        for e in reg["entries"].values():
            if e["kind"] == "vowel" and e["inventory_id"] == inventory_id:
                if e["valid"]:
                    p = e["prototype"]
                    return {
                        "entry_id": e["id"],
                        "f1": p["f1"]["median"],
                        "f2": p["f2"]["median"],
                        "f3": p["f3"]["median"],
                        "authority": AUTHORITY_YUE,
                    }
                return _legacy_vowel_anchor(inventory_id, AUTHORITY_FALLBACK)
    if inventory_id in LEGACY_ZH_VOWELS:
        return _legacy_vowel_anchor(inventory_id, AUTHORITY_FALLBACK)
    raise KeyError(f"no vowel anchor for {inventory_id!r} (registry and legacy both lack it)")


def resolve(language: str, token: str) -> Dict[str, Any]:
    """Step 5 — (language, token) -> Identity. Unscoped resolution forbidden."""
    lang = LANGUAGE_ALIASES.get(str(language).lower())
    if lang is None:
        raise ValueError(
            f"unknown language {language!r} — identity resolution is language-scoped"
        )
    if lang == "yue":
        reg = load_registry()
        for e in reg["entries"].values():
            if e["segment"] == token:
                return dict(e)
        raise KeyError(f"yue identity not found for token {token!r}")
    # zh / cmn — frozen legacy path (Step 7: identical identity forever)
    if token in LEGACY_ZH_VOWELS:
        f1, f2, f3 = LEGACY_ZH_VOWELS[token]
        return {
            "id": f"zh.vowel.{token}",
            "kind": "vowel",
            "segment": token,
            "inventory_id": token,
            "f1": f1, "f2": f2, "f3": f3,
            "authority": AUTHORITY_ZH,
            "decision": DECISION_ID,
        }
    return {
        "id": f"zh.initial.{token}",
        "kind": "initial",
        "segment": token,
        "inventory_id": token,
        "authority": AUTHORITY_ZH,
        "note": "L1 phonological identity (geo-lib authority); no formant anchor",
    }


def write_registry() -> str:
    reg = load_registry()
    payload = dict(reg)
    payload["generated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(REGISTRY_OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    return REGISTRY_OUT_JSON


if __name__ == "__main__":
    path = write_registry()
    reg = load_registry()
    print("registry", REGISTRY_VERSION, "entries", reg["n_entries"],
          "missing", reg["missing_sources"])
    print("->", path)
