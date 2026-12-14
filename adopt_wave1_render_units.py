# -*- coding: utf-8 -*-
"""adopt_wave1_render_units: FE-W1R-01 PCF-1 v2 APPEND (carrier decision DR §6).

Appends the 8 certified wave-1 units' selected-member geometries to
pcf1_canonical_phonemes.json as NEW components (keys = ASCII jyutping finals:
ei ai ui aau ou iu au eoi).  Existing 5 components (a i u e o) are byte-
untouched (add-only; verified against certified_realization_set.json base
members before AND after the write).  Mechanics per the Amendment-1 /
normalized-closed-loop adoption precedent (commit 103f2c1): a44_cm2 =
clip(GeometryAdapter.B @ a19_cm2, 5e-6, 2e-3); identity authority
(formants_meas_median_hz) carried verbatim; per-component adoption
provenance block; top-level adoption.extensions entry additive.

Fail-closed: refuses to run if any target key already exists, if any base-5
a19 differs from its certified selected member, or if any unit is not
certified (selected_member.candidate_id null).  再 zoi / 太 taai are
CERTIFICATION_FAILED and are NOT adopted (DR §2).

Run:  python -X utf8 adopt_wave1_render_units.py [--apply]
Without --apply: dry run (writes nothing, prints the planned adoption).
"""
from __future__ import annotations
from pathlib import Path

import argparse
import collections
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
CSART = os.path.join(BASE, "certified_realization_set.json")
DR = ("docs/design/DSS_Renderer_Freeze_Exception_Registry_Adoption_"
      "Glides_DR_2026-10-24.md")
VERSION = "pcf1-wave1-adopt-2026-10-24"

# DR §4/§6 registered table: unit_id -> (pcf1 key, language, jyutping final)
UNITS = [
    ("jui_唏_hei", "ei", "hei"),
    ("jui_唯_wai", "ai", "wai"),
    ("jui_回_wui", "ui", "wui"),
    ("jui_拋_paau", "aau", "paau"),
    ("jui_侶_leoi", "eoi", "leoi"),
    ("jui_做_zou", "ou", "zou"),
    ("jui_優_jau", "au", "jau"),
    ("jui_兆_siu", "iu", "siu"),
]
BASE_VOWELS = ["a", "i", "u", "e", "o"]


def sha16_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    from dss_kan.model import GeometryAdapter
    B44 = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)

    pcf = json.load(open(PCF1, encoding="utf-8"),
                    object_pairs_hook=collections.OrderedDict)
    cset = json.load(open(CSART, encoding="utf-8"))
    wave1 = {u["target_unit_id"]: u for u in cset["extension_wave_1"]["units"]}

    pre_sha = sha16_file(PCF1)
    print(f"pcf1 pre-adoption sha16: {pre_sha}")
    if pcf.get("adoption", {}).get("extensions"):
        raise SystemExit("adoption.extensions already present — refusing "
                         "to double-apply (fail-closed)")

    # base-5 sanity (fail-closed)
    for v in BASE_VOWELS:
        sel_id = cset["vowels"][v]["selected_member"]["candidate_id"]
        sel = next(c for c in cset["vowels"][v]["candidates"]
                   if c["candidate_id"] == sel_id)
        live = [float(x) for x in pcf["components"][v]["geometry"]["a19_cm2"]]
        if live != [float(x) for x in sel["a19"]]:
            raise SystemExit(f"base vowel '{v}' a19 != certified member — "
                             "aborting (fail-closed)")

    new_components = collections.OrderedDict()
    for uid, key, jp in UNITS:
        u = wave1.get(uid)
        if u is None or not u.get("certified"):
            raise SystemExit(f"{uid}: not certified — refusing to adopt "
                             "(fail-closed; DR §2)")
        if key in pcf["components"]:
            raise SystemExit(f"component key '{key}' already exists — aborting")
        sel_id = u["selected_member"]["candidate_id"]
        sel = next(c for c in u["candidates"]
                   if c["candidate_id"] == sel_id)
        a19 = [float(x) for x in sel["a19"]]
        a44 = np.clip(B44 @ np.asarray(a19, dtype=np.float64),
                      5.0e-6, 2.0e-3)
        fm = u["identity_ref"]["formants_meas_median_hz"]
        comp = collections.OrderedDict()
        comp["component_id"] = f"canon::{key}::{VERSION}"
        comp["phoneme_id"] = key
        comp["language_id"] = "yue-Hant-HK"
        comp["speaker_id"] = "canonical"
        comp["canonical_version"] = VERSION
        comp["identity_source"] = collections.OrderedDict([
            ("authority", "certified_realization_set.json extension_wave_1"),
            ("path", "certified_realization_set.json#extension_wave_1"),
            ("upstream", "jui_identity_measurements_raw.json (1984 sung "
                         "corpus, <=12 tokens/unit, LPC nucleus instrument "
                         "per polyu_calibrate_vowels; median-aggregated)"),
            ("forbidden_authority", "CoreArtic conditional-mean targets"),
            ("coreartic_role", "estimator_only"),
        ])
        comp["geometry"] = collections.OrderedDict([
            ("contract", "D6/D7 19-node B-spline -> GeometryAdapter 44-seg"),
            ("a19_cm2", a19),
            ("a44_cm2", [float(x) for x in a44]),
            ("adoption", collections.OrderedDict([
                ("adopted_from",
                 "certified_realization_set.json#extension_wave_1"),
                ("adopted_from_sha16",
                 sha16_file(CSART)),
                ("dr", DR),
                ("freeze_exception", "FE-W1R-01"),
                ("date_utc", "2026-10-24"),
                ("selected_candidate_id", sel_id),
                ("selected_c1_d_id", sel["criteria"]["C1"]["value"]),
                ("unit_id", uid),
                ("character", u["character"]),
                ("jyutping", u["jyutping_default"]),
                ("note", "FE-W1R-01 per-unit registry adoption (PCF-1 v2 "
                         "APPEND, one-carrier principle); identity authority "
                         "(formants_meas) carried verbatim; geometry is the "
                         "certified selected member, NOT re-derived"),
            ])),
        ])
        comp["acoustic_signature"] = collections.OrderedDict([
            ("formants_meas_hz", collections.OrderedDict([
                ("F1", float(fm[0])), ("F2", float(fm[1])), ("F3", float(fm[2])),
            ])),
            ("units", "Hz"),
            ("formants_source", "extension_wave_1 identity_ref."
                                "formants_meas_median_hz (certified measured "
                                "authority, carried verbatim)"),
            ("relative_targets", {}),
            ("n_windows", 0),
        ])
        comp["renderer_binding"] = collections.OrderedDict([
            ("status", "bound"),
            ("backend", "kl44"),
            ("binding", "a19_cm2 -> clip(GeometryAdapter.B @ a19, 5e-6, "
                        "2e-3) -> build_cv_trajectory (CV render path)"),
            ("note", "FE-W1R-01: renderable via render_audition_runtime."
                     "build_cv_trajectory (+ a44_vowel_end glide); no coda "
                     "phase (CV-only unit)"),
        ])
        comp["identity_gates_required"] = collections.OrderedDict([
            ("G1-A", "routing only — never sufficient"),
            ("G1-B", "F1/F2 + physical signature in basin"),
            ("G1-C", "production ABX (PCF-5)"),
        ])
        comp["identity_guard"] = collections.OrderedDict([
            ("required", True),
            ("candidates", ["IG-1", "IG-2", "IG-3", "IG-4"]),
            ("policy", "ABORT if identity_degradation > threshold"),
        ])
        comp["context_policy"] = collections.OrderedDict([
            ("may_change", ["F0", "duration", "energy", "formant_trajectory",
                            "articulation_trajectory", "transition_timing",
                            "micro_timbre"]),
            ("must_not_change", ["phoneme_id", "canonical_identity_class",
                                 "fundamental_acoustic_identity",
                                 "articulation_constraints"]),
        ])
        comp["provenance"] = collections.OrderedDict([
            ("built_at", datetime.now(timezone.utc)
                         .strftime("%Y-%m-%dT%H:%M:%SZ")),
            ("script", "adopt_wave1_render_units.py"),
            ("freeze_record", DR),
        ])
        new_components[key] = comp
        print(f"  planned: {uid} -> components['{key}'] "
              f"({u['character']} {u['jyutping_default']}, "
              f"d_id {sel['criteria']['C1']['value']:.4f})")

    # additive top-level adoption extension (existing fields untouched)
    ext = collections.OrderedDict([
        ("schema", "pcf1-adoption-extension-v0"),
        ("freeze_exception", "FE-W1R-01"),
        ("dr", DR),
        ("date_utc", "2026-10-24"),
        ("mode", "APPEND_ONLY (existing components byte-untouched)"),
        ("previous_pcf1_sha16", pre_sha),
        ("canonical_version", VERSION),
        ("units", {uid: {"key": key, "candidate_id":
                         wave1[uid]["selected_member"]["candidate_id"]}
                   for uid, key, _ in UNITS}),
        ("a44_derivation", "a44_cm2 = clip(GeometryAdapter.B @ a19_cm2, "
                           "5e-6, 2e-3) (Amendment-1 unified-carrier "
                           "projection)"),
        ("not_adopted", {"jui_再_zoi": "CERTIFICATION_FAILED (Amendment 8)",
                         "jui_太_taai": "CERTIFICATION_FAILED (Amendment 8)"}),
    ])

    if not args.apply:
        print("DRY RUN — no file written. Re-run with --apply.")
        return 0

    pcf["components"].update(new_components)
    pcf["adoption"]["extensions"] = [ext]
    Path(PCF1).write_text(json.dumps(pcf, indent=1, ensure_ascii=False), 'utf-8')
    post_sha = sha16_file(PCF1)
    print(f"pcf1 post-adoption sha16: {post_sha}")

    # post-write verification (fail-closed)
    pcf2 = json.load(open(PCF1, encoding="utf-8"))
    for v in BASE_VOWELS:
        sel_id = cset["vowels"][v]["selected_member"]["candidate_id"]
        sel = next(c for c in cset["vowels"][v]["candidates"]
                   if c["candidate_id"] == sel_id)
        live = [float(x) for x in pcf2["components"][v]["geometry"]["a19_cm2"]]
        if live != [float(x) for x in sel["a19"]]:
            raise SystemExit(f"POST-WRITE CHECK FAILED for base '{v}'")
    for uid, key, _ in UNITS:
        u = wave1[uid]
        sel_id = u["selected_member"]["candidate_id"]
        sel = next(c for c in u["candidates"]
                   if c["candidate_id"] == sel_id)
        live = [float(x) for x in
                pcf2["components"][key]["geometry"]["a19_cm2"]]
        if live != [float(x) for x in sel["a19"]]:
            raise SystemExit(f"POST-WRITE CHECK FAILED for '{key}'")
        if [pcf2["components"][key]["acoustic_signature"]["formants_meas_hz"][k]
            for k in ("F1", "F2", "F3")] != \
                [float(x) for x in u["identity_ref"]["formants_meas_median_hz"]]:
            raise SystemExit(f"POST-WRITE formants check FAILED for '{key}'")
    print("post-write verification: base-5 a19 unchanged, 8 units adopted "
          "with certified members + verbatim formants_meas — OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
