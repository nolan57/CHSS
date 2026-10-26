# -*- coding: utf-8 -*-
"""build_dA9_yue_cv_registry: M2 of DSS-CERTCHAIN-CV-EXT-001 — Cantonese CV
onset registry (v1).

WHY A SEPARATE FILE (registered audit finding, review DR-2-REVIEW-001):
`dA9_registry_v1.json` is the FROZEN Mandarin-pinyin contract (b/p = 不送气/
送气). The Cantonese corpus (1984/CLS, DiffSinger dict) uses IPA tokens where
`p` = UNASPIRATED and `pʰ` = aspirated — **the same letter means the opposite
phonation class in the two notations**. Overloading the frozen file would make
every downstream gate ambiguous. Therefore this registry is a PARALLEL,
explicitly-tagged section set, and the v1 contract stays byte-untouched.

Also registered (audit correction): the pre-existing `analyze_consonant_coverage`
inventory covers MANDARIN initials (render_characters.INITIALS, 23) — it is NOT
authority for the Cantonese corpus path; the Cantonese census (M1) is.

Design follows the v1 schema levels exactly (semantic / gestures / events with
strength classes / acoustic_gate with calibrated_on), so the ZW-00 rule set
applies unchanged; verifier = dA9_zw00b_yue_cv_gate.py.

Data provenance:
- timing: corpus-measured position-aware ph_dur (dA9_yue_cv_corpus_timing.json;
  1657 clips, onsets = non-vowel, non-syllable-final tokens)
- burst/frication centroids: literature priors, marked "literature-prior"
  (uncalibrated — the registry's own calibration_note convention)
- approximants: NO constriction event (physically: steady voiced transition);
  registered in a separate `approximants` section with the exemption stated

Run:  python -X utf8 build_dA9_yue_cv_registry.py
Out:  dA9_registry_yue_cv_v1.json + dA9_yue_cv_registry_build_out.json
"""
from __future__ import annotations

import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_REG = os.path.join(BASE, "dA9_registry_yue_cv_v1.json")
OUT_EVID = os.path.join(BASE, "dA9_yue_cv_registry_build_out.json")
TIMING = os.path.join(BASE, "dA9_yue_cv_corpus_timing.json")

PLACE_BAND = {"labial": [39, 43], "alveolar": [31, 36], "velar": [16, 22],
              "palatal": [24, 32], "laryngeal": None}

# ---- onset specs (Cantonese IPA) ------------------------------------------
# class: stop | affricate | fricative | nasal ; aspirated flag separates the
# aspiration series. floor_cm2 = A16-B stop floor; slit_cm2 = fricative slit.
ONSETS = {
    # ---- unaspirated stops (corpus: p t k kʷ) ----
    "p":   dict(cls="stop", place="labial", asp=False,
                events=["closure", "burst"], centroid=[400, 1500]),
    "t":   dict(cls="stop", place="alveolar", asp=False,
                events=["closure", "burst"], centroid=[2500, 4500]),
    "k":   dict(cls="stop", place="velar", asp=False,
                events=["closure", "burst"], centroid=[1500, 2500]),
    "kʷ":  dict(cls="stop", place="velar", asp=False, labialized=True,
                events=["closure", "burst"], centroid=[1200, 2500]),
    # ---- aspirated stops (corpus: pʰ tʰ kʰ kʷʰ) ----
    "pʰ":  dict(cls="stop", place="labial", asp=True,
                events=["closure", "burst", "aspiration"], centroid=[400, 1500]),
    "tʰ":  dict(cls="stop", place="alveolar", asp=True,
                events=["closure", "burst", "aspiration"], centroid=[2500, 4500]),
    "kʰ":  dict(cls="stop", place="velar", asp=True,
                events=["closure", "burst", "aspiration"], centroid=[1500, 2500]),
    "kʷʰ": dict(cls="stop", place="velar", asp=True, labialized=True,
                events=["closure", "burst", "aspiration"], centroid=[1200, 2500]),
    # ---- affricates (corpus: ts tsʰ) — closure + sustained frication ----
    "ts":  dict(cls="affricate", place="alveolar", asp=False,
                events=["closure", "burst", "frication"],
                centroid=[3500, 7000], friction_bounds="affricate"),
    "tsʰ": dict(cls="affricate", place="alveolar", asp=True,
                events=["closure", "burst", "frication", "aspiration"],
                centroid=[3500, 7000], friction_bounds="affricate"),
    # ---- fricatives (corpus: s f h) ----
    "s":   dict(cls="fricative", place="alveolar", asp=False,
                events=["frication"], centroid=[3500, 8000],
                friction_bounds="fricative"),
    "f":   dict(cls="fricative", place="labial", asp=False,
                events=["frication"], centroid=[1000, 5000],
                friction_bounds="fricative"),
    "h":   dict(cls="fricative", place="laryngeal", asp=False,
                events=["aspiration"], centroid=[500, 5000],
                friction_bounds="fricative"),
    # ---- nasals (corpus: m n ŋ) ----
    # nasals carry an ORAL CLOSURE at the place band (dA9_primitives: class
    # != fricative -> STOP_FLOOR) PLUS the velum port (M4 owns the coupling)
    "m":   dict(cls="nasal", place="labial", asp=False,
                events=["nasal_onset"], centroid=None, velum=True),
    "n":   dict(cls="nasal", place="alveolar", asp=False,
                events=["nasal_onset"], centroid=None, velum=True),
    "ŋ":   dict(cls="nasal", place="velar", asp=False,
                events=["nasal_onset"], centroid=None, velum=True),
}

# approximants: NO constriction event (steady voiced transition — registered
# exemption; the coarticulation machinery treats them as glide targets)
APPROXIMANTS = {
    "j": dict(place="palatal", glide="i"),
    "w": dict(place="labial", glide="u"),
    "l": dict(place="alveolar", glide=None, lateral=True),
}


def timing_for(tok: str, fallback_med: float) -> dict:
    t = TIMING_OBJ.get(tok)
    if not t:
        return {"min_dur_s": round(fallback_med / 1000.0, 4),
                "source": "class-fallback (no corpus instances)"}
    return {"min_dur_s": round(max(t["p10_ms"] / 1000.0, 0.010), 4),
            "typical_s": round(t["median_ms"] / 1000.0, 4),
            "source": f"corpus-measured (n={t['n']}, p10/median)"}


def friction_bounds(kind: str) -> dict:
    """M4 review item: explicit bounded frication-window limits, data-grounded."""
    if kind == "fricative":
        # s/f/h pooled (s dominates, n=2372+635+1296)
        return {"min_s": 0.030, "max_s": 0.250,
                "source": "corpus p10..p90 of s/f/h; literature floor 30 ms "
                          "(Stevens 1998 fricative noise duration)"}
    return {"min_s": 0.030, "max_s": 0.141,
            "source": "corpus p10..p90 of ts frication portion; Stevens 1998"}


def main() -> int:
    global TIMING_OBJ
    TIMING_OBJ = json.load(open(TIMING, encoding="utf-8"))
    onsets = {}
    for tok, spec in ONSETS.items():
        place = spec["place"]
        band = PLACE_BAND[place]
        if spec["cls"] in ("stop", "affricate", "nasal"):
            constriction = {"floor_cm2": 0.3}      # oral closure (A16-B)
        elif spec["cls"] == "fricative" and place == "laryngeal":
            # Cantonese /h/: the constriction IS the glottis — no tract band
            constriction = {"glottal": True,
                            "note": "laryngeal fricative: the constriction "
                                    "is the glottis itself; no tract "
                                    "place band"}
        else:
            constriction = {"slit_cm2": 0.5}       # fricative slit
        if band is not None:
            constriction = {"band": band, **constriction}
        if spec.get("labialized"):
            constriction["co_constriction"] = {"band": PLACE_BAND["labial"],
                                               "note": "labialized velar"}
        tm = timing_for(tok, 60.0)
        gestures = {
            "constriction": constriction,
            "timing": {"min_dur": tm["min_dur_s"],
                       **( {"typical_dur": tm["typical_s"]} if "typical_s" in tm else {})},
            "source_constraints": {
                "voicing": "on" if spec["cls"] == "nasal" else "off",
                **({"aspiration": "on"} if spec["asp"] else {}),
                **({"turbulence": "on"} if spec["cls"] in ("fricative", "affricate") else {}),
                "timing_source": tm["source"],
            },
        }
        if spec.get("friction_bounds"):
            gestures["timing"]["frication_window"] = friction_bounds(
                spec["friction_bounds"])
        if spec.get("velum"):
            gestures["velum_port"] = {
                "open": True,
                "note": "nasal: oral closure at the band + open velum port; "
                        "the port coupling is realized by the waveguide "
                        "velum branch (M4), not by the static primitive"}
        # EVENT_GAIN (the event level this onset will use) is only validated
        # for s/t (P3-H1/H2 scope) — per DSS-CONSTRAINT-PROVENANCE-AUDIT-001
        # §2.2 every other onset must not inherit "validated".
        _validated = tok in ("s", "t")
        gate = {"calibrated_on": "literature-prior",
                "event_level_provenance":
                    ("P3-H1 validated (s/t scope)" if _validated else
                     "UNVALIDATED for this phone — EVENT_GAIN's P3-H1 "
                     "validation covers s/t only (provenance audit §1.1)")}
        if spec["centroid"]:
            key = "burst_centroid_hz" if spec["cls"] in ("stop", "affricate") else "frication_centroid_hz"
            gate[key] = spec["centroid"]
        if spec["asp"]:
            gate["VOT_ms_min"] = 10
        onsets[tok] = {
            "semantic": {"class": spec["cls"], "place": place, "voicing": "off",
                         **({"aspirated": True} if spec["asp"] else {}),
                         **({"labialized": True} if spec.get("labialized") else {})},
            "gestures": gestures,
            "events": [{"type": e,
                        "strength": ("strong" if e == "burst" and spec["asp"]
                                     else "weak" if e == "aspiration" else "normal")}
                       for e in spec["events"]],
            "context_policy": {"left": "optional", "right": "required",
                               "coarticulation": "bounded"},
            "acoustic_gate": gate,
        }

    approximants = {}
    for tok, spec in APPROXIMANTS.items():
        tm = timing_for(tok, 90.0)
        approximants[tok] = {
            "semantic": {"class": "approximant", "place": spec["place"],
                         "voicing": "on",
                         **({"lateral": True} if spec.get("lateral") else {}),
                         **({"glide_equivalent": spec["glide"]} if spec.get("glide") else {})},
            "gestures": {
                "constriction": {"band": PLACE_BAND[spec["place"]],
                                 "note": "approximant narrowest point; no "
                                         "complete closure, no turbulence"},
                "timing": {"min_dur": tm["min_dur_s"],
                           **({"typical_dur": tm["typical_s"]} if "typical_s" in tm else {})},
                "source_constraints": {"voicing": "on", "turbulence": "off",
                                       "timing_source": tm["source"]},
            },
            "events": [],
            "events_exemption": "steady voiced transition — no constriction "
                                "event exists in the closed event set; realized "
                                "as a gliding geometry target through the "
                                "registered coarticulation machinery",
            "context_policy": {"left": "optional", "right": "required",
                               "coarticulation": "bounded"},
            "acoustic_gate": {"formant_transition": "required",
                              "calibrated_on": "pending (M5 G-CV1 only "
                                               "applies to burst/frication "
                                               "classes)"},
        }

    registry = {
        "schema": "zw-registry-yue-cv-v1",
        "schema_frozen": "2026-10-26",
        "notation": "IPA (Cantonese). NOT interchangeable with the "
                    "Mandarin-pinyin keys of dA9_registry_v1.json: there "
                    "`p` = aspirated (pinyin b=unaspirated/p=aspirated), "
                    "here `p` = UNASPIRATED and `pʰ` = aspirated.",
        "token_map": {
            "corpus_token_to_registry_key": {
                "p": "p", "t": "t", "k": "k", "kʷ": "kʷ",
                "pʰ": "pʰ", "tʰ": "tʰ", "kʰ": "kʰ", "kʷʰ": "kʷʰ",
                "ts": "ts", "tsʰ": "tsʰ", "s": "s", "f": "f", "h": "h",
                "m": "m", "n": "n", "ŋ": "ŋ", "j": "j", "w": "w", "l": "l",
            },
            "note": "identity map by construction (registry is IPA-keyed); "
                    "recorded so downstream code never re-derives it.",
        },
        "design": {
            "levels": {
                "semantic": "phonological identity — what the phoneme IS",
                "gestures": "compiler constraints (bands, timing, sources)",
                "events": "event specs with STRENGTH CLASSES",
                "acoustic_gate": "validation targets (calibrated_on tagged)",
            },
            "strength_classes": {"weak": 1, "normal": 2, "strong": 3},
            "backend_calibration": "absolute gains live in renderer backends "
                                   "(EVENT_GAIN / ONSET_SOURCE_GAIN), never here",
        },
        "coverage_extension_of": "dA9_registry_v1.json (frozen Mandarin "
                                 "contract stays byte-untouched)",
        "onsets": onsets,
        "approximants": approximants,
        "provenance": {
            "script": "build_dA9_yue_cv_registry.py",
            "milestone": "M2 of DSS-CERTCHAIN-CV-EXT-001",
            "authority": "ruling DR-2-HYB-001 route 2 + review DR-2-REVIEW-001 GO",
            "timing_source": "dA9_yue_cv_corpus_timing.json (position-aware "
                             "ph_dur over 1657 clips)",
            "centroid_source": "literature priors (uncalibrated)",
        },
    }
    json.dump(registry, open(OUT_REG, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    out = {
        "stage": "M2 — Cantonese CV onset registry v1",
        "registry": os.path.basename(OUT_REG),
        "n_onsets": len(onsets),
        "n_approximants": len(approximants),
        "classes": {"stop": sum(1 for s in ONSETS.values() if s["cls"] == "stop"),
                    "affricate": sum(1 for s in ONSETS.values() if s["cls"] == "affricate"),
                    "fricative": sum(1 for s in ONSETS.values() if s["cls"] == "fricative"),
                    "nasal": sum(1 for s in ONSETS.values() if s["cls"] == "nasal"),
                    "approximant": len(approximants)},
        "corpus_coverage": {
            "initial_instances": sum(v["n"] for v in TIMING_OBJ.values()),
            "registered": sorted(list(ONSETS) + list(APPROXIMANTS)),
            "unregistered_tokens": [k for k in TIMING_OBJ
                                    if k not in ONSETS and k not in APPROXIMANTS],
        },
        "audit_findings_registered": [
            "dA9_registry_v1.json is the frozen MANDARIN contract (b/p = "
            "unaspirated/aspirated); Cantonese IPA `p` is unaspirated — "
            "notation collision, hence a parallel file.",
            "analyze_consonant_coverage covers MANDARIN initials (23); it is "
            "not authority for the Cantonese corpus path.",
            "t/k are ambiguous (onset vs checked coda) — classification is "
            "positional (M1 census corrected accordingly).",
        ],
    }
    json.dump(out, open(OUT_EVID, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
