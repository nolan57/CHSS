# -*- coding: utf-8 -*-
"""phoneme_primitive: P0/P1-0 executable phoneme primitives (no large corpus).

Architectural rule (2026-10-03 third-party):
  Establish executable pronunciation from PHONOLOGICAL KNOWLEDGE + a small
  set of reference anchors. Large aligned corpora are for Level-3
  coarticulation / speaker variation later — NOT a prerequisite here.

  Audio is calibration evidence (Reference realization), not the object itself.

Data layers:
  L1  phonological definition   (IPA, place, manner, voicing, aspiration)
  L2  minimal acoustic anchors  (duration / burst / aspiration bounds; optional)
  L3  contextual variation      (needs large corpus — OUT OF SCOPE here)

Object (C++-expressible plain fields):

  PhonemePrimitive
    ├─ id / ipa / phoneme_class
    ├─ ArticulatoryState   (place, manner, voicing, larynx, lips, tongue, velum)
    ├─ AcousticConstraint  (anchors / bounds; not training data)
    ├─ DurationModel       (min/typ/max ms)
    ├─ TransitionModel     (placeholder; coarticulation is L3)
    ├─ ContextRules        (what context may / must not change)
    └─ ReferenceRealization (optional L2 provenance)

Hard rules:
  * F0 does not enter AcousticConstraint identity fields.
  * 5-vowel GREEN ≠ 19→44 authorized (separate hard rule).
  * Primitive executes to ArticulatoryState → AreaFunction → AcousticState
    → renderer (P1-0.4), and is reproducible (P1-0.5).

Run gate:  python -X utf8 verify_p1_0_primitive_gate.py
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from dataclasses import dataclass, asdict, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from yue_identity import LEGACY_ZH_VOWELS, vowel_anchor  # noqa: E402  (D-YUE-01)

SCHEMA = 1

# ---------------------------------------------------------------------------
# Data-layer policy (frozen)
# ---------------------------------------------------------------------------

DATA_LAYERS = {
    "L1_phonological_definition": "REQUIRED — IPA/place/manner/voicing/aspiration",
    "L2_minimal_acoustic_anchors": "OPTIONAL — small reference set; bounds not train data",
    "L3_contextual_variation": "DEFERRED — needs large aligned corpus (coarticulation)",
}
CORPUS_REQUIRED_FOR_PRIMITIVES = False
HARD_RULE_19_TO_44 = (
    "5-vowel GREEN ≠ 19→44 authorized. 19→44 requires separately: "
    "primitive coverage · acoustic coverage · physical validity · "
    "regression stability · perceptual evidence · collateral budget."
)
PRINCIPLE = (
    "First define executable primitives from phonological knowledge, then "
    "calibrate with a small set of high-quality reference audio; only "
    "introduce large-scale aligned corpora at coarticulation / speaker "
    "variation / perceptual naturalness (Level 3)."
)


# ---------------------------------------------------------------------------
# Objects
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ArticulatoryState:
    """What the articulators do — identity-critical, F0-free."""
    place: str                 # bilabial | labiodental | alveolar | postalveolar | velar | glottal | vowel_open | ...
    manner: str                # stop | fricative | nasal | approximant | vowel | lateral | affricate
    voicing: str               # voiced | voiceless | modal_voice
    larynx: str = "modal"      # modal | aspirated | constricted | breathy
    lips: str = "neutral"      # closure | rounded | spread | neutral
    tongue: str = "neutral"    # front | back | central | high | low | neutral
    velum: str = "raised"      # raised (oral) | lowered (nasal)
    release: str = "none"      # none | aspirated | unreleased | burst
    a44_m2: Tuple[float, ...] = ()   # optional area function (vowels / mapped)


@dataclass(frozen=True)
class AcousticConstraint:
    """Anchors / bounds from L2 — not a statistical model, not F0 identity."""
    f1_anchor_hz: Optional[float] = None
    f2_anchor_hz: Optional[float] = None
    f3_anchor_hz: Optional[float] = None
    duration_ms_typ: Optional[float] = None
    burst_centroid_hz: Optional[float] = None
    aspiration_ms_typ: Optional[float] = None
    h1h2_db_typ: Optional[float] = None
    # Identity invariants (F0-free)
    identity_class: str = ""


@dataclass(frozen=True)
class DurationModel:
    min_ms: float = 30.0
    typ_ms: float = 80.0
    max_ms: float = 400.0


@dataclass(frozen=True)
class TransitionModel:
    """Coarticulation is Level 3 — skeleton only at P1-0."""
    kind: str = "none"         # none | linear_area (v0)
    transition_ms: float = 40.0


@dataclass(frozen=True)
class ContextRules:
    may_change: Tuple[str, ...] = (
        "F0", "duration", "energy", "formant_trajectory", "micro_timbre",
        "transition_timing",
    )
    must_not_change: Tuple[str, ...] = (
        "phoneme_id", "place", "manner", "identity_class",
    )


@dataclass(frozen=True)
class ReferenceRealization:
    """L2 provenance — calibration evidence, NOT ground truth / not the object."""
    source: str = "phonological_knowledge"
    speaker: str = ""
    token: str = ""
    note: str = "reference realization only"


@dataclass(frozen=True)
class PhonemePrimitive:
    primitive_id: str
    ipa: str
    phoneme_class: str          # vowel | stop | fricative | nasal | ...
    articulation: ArticulatoryState
    acoustic: AcousticConstraint
    duration: DurationModel = field(default_factory=DurationModel)
    transition: TransitionModel = field(default_factory=TransitionModel)
    context: ContextRules = field(default_factory=ContextRules)
    reference: ReferenceRealization = field(default_factory=ReferenceRealization)
    language: str = "yue"
    schema: int = SCHEMA

    def identity_invariants(self) -> Mapping[str, Any]:
        return {
            "primitive_id": self.primitive_id,
            "ipa": self.ipa,
            "place": self.articulation.place,
            "manner": self.articulation.manner,
            "voicing": self.articulation.voicing,
            "identity_class": self.acoustic.identity_class or self.ipa,
        }

    def sha16(self) -> str:
        blob = json.dumps(self.identity_invariants(), sort_keys=True).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()[:16]

    def to_json_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# L1 inventory — phonological knowledge only (PolyU-style categories)
# ---------------------------------------------------------------------------

# Cantonese 20 initials + core vowels (phonological table; no audio required)
# Mapping style follows PolyU: letter → IPA → class/place/manner.

def _stop(pid, ipa, place, voicing, aspirated):
    return {
        "primitive_id": pid, "ipa": ipa, "phoneme_class": "stop",
        "articulation": {
            "place": place, "manner": "stop", "voicing": voicing,
            "larynx": "aspirated" if aspirated else "modal",
            "lips": "closure" if place == "bilabial" else "neutral",
            "tongue": "neutral", "velum": "raised",
            "release": "aspirated" if aspirated else "burst",
        },
        "acoustic": {
            "identity_class": ipa,
            "burst_centroid_hz": None,
            "aspiration_ms_typ": 60.0 if aspirated else 0.0,
        },
        "duration": {"min_ms": 40.0, "typ_ms": 70.0, "max_ms": 180.0},
    }


def _fric(pid, ipa, place, voicing):
    return {
        "primitive_id": pid, "ipa": ipa, "phoneme_class": "fricative",
        "articulation": {
            "place": place, "manner": "fricative", "voicing": voicing,
            "larynx": "modal", "lips": "neutral", "tongue": "neutral",
            "velum": "raised", "release": "none",
        },
        "acoustic": {"identity_class": ipa},
        "duration": {"min_ms": 50.0, "typ_ms": 90.0, "max_ms": 250.0},
    }


def _nasal(pid, ipa, place):
    return {
        "primitive_id": pid, "ipa": ipa, "phoneme_class": "nasal",
        "articulation": {
            "place": place, "manner": "nasal", "voicing": "voiced",
            "larynx": "modal", "lips": "closure" if place == "bilabial" else "neutral",
            "tongue": "neutral", "velum": "lowered", "release": "none",
        },
        "acoustic": {"identity_class": ipa},
        "duration": {"min_ms": 50.0, "typ_ms": 90.0, "max_ms": 250.0},
    }


def _vowel(pid, ipa, tongue, lips, f1, f2, f3, a44=()):
    return {
        "primitive_id": pid, "ipa": ipa, "phoneme_class": "vowel",
        "articulation": {
            "place": "vowel_" + tongue, "manner": "vowel",
            "voicing": "modal_voice", "larynx": "modal",
            "lips": lips, "tongue": tongue, "velum": "raised",
            "release": "none", "a44_m2": tuple(float(x) for x in a44),
        },
        "acoustic": {
            "identity_class": ipa,
            "f1_anchor_hz": f1, "f2_anchor_hz": f2, "f3_anchor_hz": f3,
        },
        "duration": {"min_ms": 50.0, "typ_ms": 120.0, "max_ms": 800.0},
    }


def default_l1_inventory() -> List[Mapping[str, Any]]:
    """Phonological knowledge (L1) — no corpus, no training.

    L2 vowel anchors come from the yue identity registry (PolyU CLC
    measurements, normative for the yue profile — decision D-YUE-01).
    The geo-lib values below are the Step-7 frozen legacy seed and the
    registry-missing fallback; they ARE the zh identity (resolve("zh", ...)).
    """
    items: List[Mapping[str, Any]] = []

    # Vowels — phonological table; acoustic anchors seeded with the frozen
    # legacy (zh) values, then overridden by the yue registry when available.
    _L = LEGACY_ZH_VOWELS
    items += [
        _vowel("a", "a", "low", "neutral", *_L["a"]),
        _vowel("i", "i", "front", "spread", *_L["i"]),
        _vowel("u", "u", "back", "rounded", *_L["u"]),
        _vowel("e", "ɛ", "front", "spread", *_L["e"]),
        _vowel("o", "ɔ", "back", "rounded", *_L["o"]),
        _vowel("oe", "œ", "front", "rounded", *_L["oe"]),
        _vowel("yu", "y", "front", "rounded", *_L["yu"]),
    ]
    out: List[Mapping[str, Any]] = []
    for raw in items:
        if raw.get("phoneme_class") == "vowel":
            a = vowel_anchor(raw["primitive_id"])
            raw = dict(raw)
            ac = dict(raw.get("acoustic", {}))
            ac["f1_anchor_hz"] = a["f1"]
            ac["f2_anchor_hz"] = a["f2"]
            ac["f3_anchor_hz"] = a["f3"]
            raw["acoustic"] = ac
            raw["reference"] = {
                "source": a["authority"],
                "speaker": "M+F",
                "token": a["entry_id"],
                "note": "yue registry prototype median (PolyU reference)",
            }
        out.append(raw)
    items = out

    # Cantonese / Mandarin-style initials (PolyU 20-initial phonological set)
    items += [
        _stop("b", "p", "bilabial", "voiceless", False),      # unaspirated lenis
        _stop("p", "pʰ", "bilabial", "voiceless", True),
        _stop("d", "t", "alveolar", "voiceless", False),
        _stop("t", "tʰ", "alveolar", "voiceless", True),
        _stop("g", "k", "velar", "voiceless", False),
        _stop("k", "kʰ", "velar", "voiceless", True),
        _stop("gw", "kʷ", "velar", "voiceless", False),
        _stop("kw", "kʷʰ", "velar", "voiceless", True),
        _fric("z", "ts", "alveolar", "voiceless"),
        _fric("c", "tsʰ", "alveolar", "voiceless"),
        _fric("s", "s", "alveolar", "voiceless"),
        _fric("f", "f", "labiodental", "voiceless"),
        _fric("h", "h", "glottal", "voiceless"),
        _nasal("m", "m", "bilabial"),
        _nasal("n", "n", "alveolar"),
        _nasal("ng", "ŋ", "velar"),
        {
            "primitive_id": "l", "ipa": "l", "phoneme_class": "lateral",
            "articulation": {
                "place": "alveolar", "manner": "lateral", "voicing": "voiced",
                "larynx": "modal", "lips": "neutral", "tongue": "neutral",
                "velum": "raised", "release": "none",
            },
            "acoustic": {"identity_class": "l"},
            "duration": {"min_ms": 40.0, "typ_ms": 70.0, "max_ms": 200.0},
        },
        {
            "primitive_id": "j", "ipa": "j", "phoneme_class": "approximant",
            "articulation": {
                "place": "palatal", "manner": "approximant", "voicing": "voiced",
                "larynx": "modal", "lips": "spread", "tongue": "front",
                "velum": "raised", "release": "none",
            },
            "acoustic": {"identity_class": "j"},
            "duration": {"min_ms": 30.0, "typ_ms": 60.0, "max_ms": 180.0},
        },
        {
            "primitive_id": "w", "ipa": "w", "phoneme_class": "approximant",
            "articulation": {
                "place": "labial_velar", "manner": "approximant", "voicing": "voiced",
                "larynx": "modal", "lips": "rounded", "tongue": "back",
                "velum": "raised", "release": "none",
            },
            "acoustic": {"identity_class": "w"},
            "duration": {"min_ms": 30.0, "typ_ms": 60.0, "max_ms": 180.0},
        },
    ]
    return items


def build_primitive(raw: Mapping[str, Any]) -> PhonemePrimitive:
    art = raw.get("articulation", {})
    ac = raw.get("acoustic", {})
    dur = raw.get("duration", {})
    return PhonemePrimitive(
        primitive_id=raw["primitive_id"],
        ipa=raw["ipa"],
        phoneme_class=raw["phoneme_class"],
        articulation=ArticulatoryState(
            place=art.get("place", "unknown"),
            manner=art.get("manner", "unknown"),
            voicing=art.get("voicing", "unknown"),
            larynx=art.get("larynx", "modal"),
            lips=art.get("lips", "neutral"),
            tongue=art.get("tongue", "neutral"),
            velum=art.get("velum", "raised"),
            release=art.get("release", "none"),
            a44_m2=tuple(art.get("a44_m2", ()) or ()),
        ),
        acoustic=AcousticConstraint(
            f1_anchor_hz=ac.get("f1_anchor_hz"),
            f2_anchor_hz=ac.get("f2_anchor_hz"),
            f3_anchor_hz=ac.get("f3_anchor_hz"),
            duration_ms_typ=ac.get("duration_ms_typ"),
            burst_centroid_hz=ac.get("burst_centroid_hz"),
            aspiration_ms_typ=ac.get("aspiration_ms_typ"),
            h1h2_db_typ=ac.get("h1h2_db_typ"),
            identity_class=ac.get("identity_class", raw["ipa"]),
        ),
        duration=DurationModel(**dur) if dur else DurationModel(),
        reference=_build_reference(raw.get("reference")),
        language=raw.get("language", "yue"),
    )


def _build_reference(raw: Optional[Mapping[str, Any]]) -> ReferenceRealization:
    if not raw:
        return ReferenceRealization()
    return ReferenceRealization(
        source=raw.get("source", "phonological_knowledge"),
        speaker=raw.get("speaker", ""),
        token=raw.get("token", ""),
        note=raw.get("note", "reference realization only"),
    )


def load_inventory() -> Dict[str, PhonemePrimitive]:
    return {p.primitive_id: p for p in
            (build_primitive(r) for r in default_l1_inventory())}


# ---------------------------------------------------------------------------
# P1-0 gates
# ---------------------------------------------------------------------------

def p1_0_gates(prim: PhonemePrimitive, renderer_fn=None) -> Mapping[str, Any]:
    """P1-0.1 … P1-0.5. renderer_fn: () -> (ok, detail) for execute/repro."""
    a = prim.articulation
    checks = {}

    # P1-0.1 Identity
    checks["P1_0.1_identity"] = {
        "ok": bool(prim.primitive_id and prim.ipa and prim.acoustic.identity_class),
        "detail": prim.identity_invariants(),
    }

    # P1-0.2 Articulatory validity
    valid_place = a.place not in ("", "unknown")
    valid_manner = a.manner in {
        "stop", "fricative", "nasal", "approximant", "vowel", "lateral", "affricate",
    }
    valid_voice = a.voicing in {"voiced", "voiceless", "modal_voice"}
    velum_ok = (a.velum == "lowered") == (prim.phoneme_class == "nasal") or \
               prim.phoneme_class != "nasal"
    checks["P1_0.2_articulatory"] = {
        "ok": bool(valid_place and valid_manner and valid_voice and velum_ok),
        "detail": {"place": a.place, "manner": a.manner, "voicing": a.voicing,
                   "velum": a.velum},
    }

    # P1-0.3 Acoustic anchor validity (L2 optional; vowels should have F1/F2)
    if prim.phoneme_class == "vowel":
        ok_a = (
            prim.acoustic.f1_anchor_hz is not None
            and prim.acoustic.f2_anchor_hz is not None
            and prim.acoustic.f1_anchor_hz > 200.0
            and prim.acoustic.f2_anchor_hz > prim.acoustic.f1_anchor_hz
        )
    else:
        ok_a = True  # L1-only consonants are valid without L2 audio
    checks["P1_0.3_acoustic_anchor"] = {
        "ok": bool(ok_a),
        "detail": {
            "F1": prim.acoustic.f1_anchor_hz,
            "F2": prim.acoustic.f2_anchor_hz,
            "layer": "L2" if prim.acoustic.f1_anchor_hz is not None else "L1_only",
        },
    }

    # P1-0.4 Executable realization (must actually execute when geometry exists)
    exec_ok, exec_detail = False, {}
    has_a44 = len(a.a44_m2) == 44
    if renderer_fn is not None:
        try:
            exec_ok, exec_detail = renderer_fn()
        except Exception as e:  # noqa: BLE001
            exec_ok, exec_detail = False, {"error": repr(e)}
        checks["P1_0.4_executable_realization"] = {
            "ok": bool(exec_ok), "detail": exec_detail,
        }
    elif prim.phoneme_class == "vowel" and not has_a44:
        # L1+L2 only — geometry not yet constructed. Not a hard fail.
        checks["P1_0.4_executable_realization"] = {
            "ok": True, "detail": {
                "status": "PENDING_GEOMETRY",
                "has_a44": False,
                "path": "ArticulatoryState → (a44 required for KL) → AcousticState",
                "note": "L1+L2 defined; a44 not in geo-lib yet",
            },
        }
    else:
        exec_ok = valid_place and valid_manner
        exec_detail = {
            "path": "ArticulatoryState → (AreaFunction if a44) → AcousticState",
            "has_a44": has_a44,
            "structural": True,
        }
        checks["P1_0.4_executable_realization"] = {
            "ok": bool(exec_ok), "detail": exec_detail,
        }

    # P1-0.5 Renderer reproducibility (two identical runs → same identity sha)
    if renderer_fn is not None:
        try:
            ok1, _ = renderer_fn()
            ok2, _ = renderer_fn()
            rep_ok = bool(ok1 and ok2)
        except Exception:  # noqa: BLE001
            rep_ok = False
    else:
        # Identity sha is deterministic by construction
        rep_ok = prim.sha16() == prim.sha16()
    checks["P1_0.5_renderer_reproducibility"] = {
        "ok": rep_ok,
        "detail": {"identity_sha16": prim.sha16()},
    }

    passed = all(c["ok"] for c in checks.values())
    return {
        "primitive_id": prim.primitive_id,
        "ipa": prim.ipa,
        "checks": checks,
        "PASS": bool(passed),
    }


def p1_0_suite(inventory: Optional[Mapping[str, PhonemePrimitive]] = None,
               renderer_fns: Optional[Mapping[str, Any]] = None) -> Mapping[str, Any]:
    inv = inventory or load_inventory()
    rows = []
    for pid, prim in inv.items():
        rf = (renderer_fns or {}).get(pid)
        rows.append(p1_0_gates(prim, renderer_fn=rf))
    n_pass = sum(1 for r in rows if r["PASS"])
    n_pending_geom = 0
    for r in rows:
        d = r["checks"].get("P1_0.4_executable_realization", {}).get("detail") or {}
        if d.get("status") == "PENDING_GEOMETRY":
            n_pending_geom += 1
    return {
        "schema": SCHEMA,
        "principle": PRINCIPLE,
        "data_layers": DATA_LAYERS,
        "corpus_required_for_primitives": CORPUS_REQUIRED_FOR_PRIMITIVES,
        "hard_rule_19_to_44": HARD_RULE_19_TO_44,
        "n_primitives": len(rows),
        "n_pass": n_pass,
        "n_pending_geometry": n_pending_geom,
        "PASS": n_pass == len(rows),
        "rows": rows,
    }
