# -*- coding: utf-8 -*-
"""adopt_l3_female_carriers: write the female L3 vowel carriers (D-YUE-03).

Why
---
The owner made L3 the official vowel scheme and the female group the
project's default voice (DECISION_LOG 2026-12-12 (d)), listened to the female
three-arm audition at 300 Hz and accepted it ((f): L3 and retarget both sound
more like a Cantonese vowel than current, and /e/ sounds more like it in L3
than in retarget). This script turns the heard L3 tracts into the canonical
carrier format and nothing else.

What it writes
--------------
pcf1_yue_l3_female.json, schema pcf1-yue-l3-female/1.0: a/e/i/o/u, each a
19-node vector a19_cm2 and the 44 segments the runtime plays,

    a44_cm2 = clip(GeometryAdapter.B @ a19_cm2, 5e-6, 2e-3)

(the verify_g1c Amendment-1 carrier formula; D6/D7 19-node geometry
contract). The 19-node vectors are the proposals of
analyze_l3_a19_representability_female_out.json verbatim: the best bounded
19-node carrier for each heard L3 tract at 0.145 m. a44 is recomputed from
the stored (9-significant-digit) a19 so the pair is self-consistent; the
deviation from the proposal's a44 is recorded per vowel.

Not
---
* Not a length change to any other path. The carriers are valid only at the
  identity length 0.145 m; `render_sentence_runtime.canonical_a44_of` is the
  only reader and renders at CANONICAL_TRACT_LEN.
* Not a change to pcf1_canonical_phonemes.json (read-only, sha-frozen by
  verify_yue_certified_realization_set G5), pcf1_yue.json (the D-YUE-02
  certified oe/e pair), LEGACY_ZH_VOWELS, or any gate's stored reference.
* Not a listening claim: the verdict is the owner's and is copied here, not
  made here. The script refuses to write without an ACCEPT verdict on the
  female audition evidence (listen before canonical, charter P8).

Run:  python -X utf8 adopt_l3_female_carriers.py
Out:  pcf1_yue_l3_female.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "pcf1_yue_l3_female.json"
LADDER = ROOT / "analyze_vowel_prior_retarget_female_out.json"
REPRESENTABILITY = ROOT / "analyze_l3_a19_representability_female_out.json"
AUDITION = ROOT / "audition_vowel_prior_female_out.json"
CANONICAL = ROOT / "pcf1_canonical_phonemes.json"
B_SPLINE = ROOT / "data_pipeline" / "bspline_44x19.npy"

DECISION = "D-YUE-03"
DR = "docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md"
DECISION_LOG = "docs/status/DECISION_LOG.md 2026-12-12 (d) (f)"
SCHEMA = "pcf1-yue-l3-female/1.0"
SEX = "female"
TRACT_LEN_M = 0.145
LEVEL = 3
LEVEL_NAME = "L3 + oral constriction site in the vowel's place band"
VOWELS = ("a", "e", "i", "o", "u")
REGISTRY_KEY = {"a": "aa"}       # PolyU entry id for /a/, as in the ladder
A44_CLIP = (5.0e-6, 2.0e-3)      # canonical carrier clip (verify_g1c Amendment-1)
RUNTIME_FLOOR = 0.3e-4           # render_sentence_runtime.a44_of clip (m^2)
CERTIFIED_NOT_ROUTED = ("oe", "e")   # pcf1_yue.json, D-YUE-02 (certified at
                                     # 0.175 m; the sentence path never read it)
A19_FLOOR = 3.0e-5               # representability fit bound (m^2)


def _sha16_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _r9(x) -> float:
    """9 significant digits, the precision the proposal a19 is stored at."""
    return float(f"{float(x):.9g}")


def _r1(x):
    """Hz rounded as the ladder stores it; the registry's missing anchor
    stays null."""
    return None if x is None or x != x else round(float(x), 1)


def build_payload() -> dict:
    """The carrier document, from the source evidence. Deterministic: no
    wall-clock field, so two builds serialize to the same text."""
    import yue_identity as Y
    from dss_kan.model import GeometryAdapter

    ladder = json.loads(LADDER.read_text(encoding="utf-8"))
    repr_ = json.loads(REPRESENTABILITY.read_text(encoding="utf-8"))
    aud = json.loads(AUDITION.read_text(encoding="utf-8"))
    canonical = json.loads(CANONICAL.read_text(encoding="utf-8"))

    # ---- fail-closed inputs --------------------------------------------
    vd = aud.get("owner_verdict") or {}
    if not (vd.get("decision") == "ACCEPT" and vd.get("date")
            and vd.get("answer")):
        raise SystemExit(
            "refusing to write: the female audition evidence carries no "
            "ACCEPT verdict (listen before canonical, charter P8)")
    for name, doc in (("ladder", ladder), ("representability", repr_),
                      ("audition", aud)):
        if doc.get("sex") != SEX or float(doc.get("tract_len_m")) != TRACT_LEN_M:
            raise SystemExit(
                f"refusing to write: {name} is not the female 0.145 m arm "
                f"(sex={doc.get('sex')!r} tract_len_m={doc.get('tract_len_m')!r})")
    if repr_.get("level") != LEVEL or repr_.get("ladder") != LADDER.name:
        raise SystemExit("refusing to write: the representability file is "
                         "not the L3 projection of this ladder")
    lad_rows = {r["vowel"]: r for r in ladder["rows"] if r["level"] == LEVEL}
    rep_rows = {r["vowel"]: r for r in repr_["rows"]}
    aud_rows = {r["vowel"]: r for r in aud["rows"]}
    missing = [v for v in VOWELS
               if v not in lad_rows or v not in rep_rows
               or v not in repr_["proposal_a19_m2"] or v not in aud_rows]
    if missing:
        raise SystemExit(f"refusing to write: no complete chain for {missing}")

    B = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)
    reg = Y.load_registry()["entries"]

    components = {}
    for v in VOWELS:
        prop = repr_["proposal_a19_m2"][v]
        a19 = [float(x) for x in prop["a19_m2"]]
        if len(a19) != 19:
            raise SystemExit(f"/{v}/: a19 has {len(a19)} nodes, not 19")
        a44 = [_r9(x) for x in np.clip(B @ np.asarray(a19, dtype=np.float64),
                                       A44_CLIP[0], A44_CLIP[1])]
        dev = max(abs(x - float(y)) / float(y)
                  for x, y in zip(a44, prop["a44_m2"]))
        if dev > 1e-7:
            raise SystemExit(f"/{v}/: a44 drifted from the proposal by {dev:g}")
        row, rep = lad_rows[v], rep_rows[v]
        key = f"yue.vowel.{REGISTRY_KEY.get(v, v)}"
        spk = reg[key]["speakers"][SEX]
        anchors = [_r1(spk["f1"]), _r1(spk["f2"]), _r1(spk["f3"])]
        if anchors != [None if x is None else round(float(x), 1)
                       for x in row["target_hz"]]:
            raise SystemExit(f"/{v}/: ladder target is not the registry's "
                             f"female anchor ({anchors})")
        heard = aud_rows[v]
        if (heard["prior_fit_stop"] != row.get("fit_stop")
                or heard["formants_hz"]["prior"] != row["achieved_hz"]
                or heard["formants_hz"]["target"] != row["target_hz"]):
            raise SystemExit(f"/{v}/: the audition heard other L3 rows")
        components[v] = {
            "candidate_id": f"yue.l3f.{v}",
            "a19_cm2": a19,
            "a44_cm2": a44,
            "a44_vs_proposal_max_rel": dev,
            "ladder_level": LEVEL,
            "ladder_level_name": LEVEL_NAME,
            "target_hz": row["target_hz"],
            "achieved_hz": row["achieved_hz"],
            "delta_vs_target_hz": row["delta_vs_target_hz"],
            "max_abs_delta_hz": row["max_abs_delta_hz"],
            "rel_err_max": row["rel_err_max"],
            "within_1pct": row["within_1pct"],
            "fit_stop": row["fit_stop"],
            "iters": row["iters"],
            "fit_budget": row["fit_budget"],
            "shape": row["shape"],
            "constriction": row["constriction"],
            "projected_formants_hz": rep["projected_formants_hz"],
            "projection_log_rms": rep["projection_log_rms"],
            "projection_worst_ratio": rep["projection_worst_ratio"],
            "a19_at_floor": rep["a19_at_floor"],
            "a19_at_ceil": rep["a19_at_ceil"],
            "n_a44_below_runtime_floor": int(np.sum(
                np.asarray(a44, dtype=np.float64) < RUNTIME_FLOOR)),
            "authority": "polyu_clc_reference_yue_v1 female speaker anchors "
                         "(data_pipeline/yue_identity_registry.json)",
            "authority_registry_key": key,
        }

    fallback = sorted(set(canonical["components"]) - set(VOWELS))
    payload = {
        "schema": SCHEMA,
        "decision": DECISION,
        "dr": DR,
        "decision_log": DECISION_LOG,
        "dr_stage": "adoption (2026-12-12)",
        "scheme": "L3 (anatomical envelope + bounded glottal aperture + "
                  "oral constriction site)",
        "sex": SEX,
        "identity_tract_len_m": TRACT_LEN_M,
        "render_rule": "valid only when rendered at identity_tract_len_m; "
                       "areas and length travel together "
                       "(render_sentence_runtime.CANONICAL_TRACT_LEN)",
        "a44_derivation": "a44_cm2 = clip(GeometryAdapter.B @ a19_cm2, "
                          "5e-6, 2e-3) (verify_g1c Amendment-1)",
        "units_note": "the fields are NAMED a19_cm2/a44_cm2 but STORE m^2 "
                      "(pcf1 convention, verify_dA9a A2-MISNOMER)",
        "bounds_m2": {"a19_fit_floor": A19_FLOOR, "a44_clip": list(A44_CLIP),
                      "runtime_floor": RUNTIME_FLOOR},
        "sources": {
            "ladder": {"path": LADDER.name, "sha16": _sha16_file(LADDER)},
            "representability": {"path": REPRESENTABILITY.name,
                                 "sha16": _sha16_file(REPRESENTABILITY)},
            "audition": {"path": AUDITION.name, "sha16": _sha16_file(AUDITION)},
            "canonical_package": {"path": CANONICAL.name,
                                  "sha16": _sha16_file(CANONICAL),
                                  "role": "fallback for every final not "
                                          "adopted here; read-only"},
            "b_spline": {"path": B_SPLINE.relative_to(ROOT).as_posix(),
                         "sha16": _sha16_file(B_SPLINE)},
        },
        "listening": {
            "evidence": AUDITION.name,
            "owner_verdict": vd,
        },
        "coverage": {
            "adopted": list(VOWELS),
            "canonical_fallback": fallback,
            "canonical_fallback_note": "these finals keep their zh geo-lib "
                                       "shapes and are rendered at the "
                                       "identity length; none of them was "
                                       "heard at 0.145 m (registered gap)",
            "certified_not_routed": list(CERTIFIED_NOT_ROUTED),
            "certified_not_routed_note": "pcf1_yue.json stays the D-YUE-02 "
                                         "certified pair, solved at 0.175 m; "
                                         "the sentence path does not read it",
        },
        "summary": {
            "fit_stop": {v: components[v]["fit_stop"] for v in VOWELS},
            "max_abs_delta_vs_target_hz": {v: components[v]["max_abs_delta_hz"]
                                           for v in VOWELS},
            "projected_formants_hz": {v: components[v]["projected_formants_hz"]
                                      for v in VOWELS},
            "n_a19_at_floor": sum(components[v]["a19_at_floor"] for v in VOWELS),
        },
        "components": components,
        "notes": [
            "The owner heard the 44-segment L3 tracts. The 19-node carriers "
            "here are their bounded projections; the formants of clip(B @ a19) "
            "are in projected_formants_hz and the acoustic distance between "
            "the heard tracts and these carriers is recorded in "
            "audition_yue_l3_female_carrier_out.json.",
            "/a/ and /e/ are constraint-boundary results (stalled_no_gain): "
            "the residual is anatomical under the L3 prior, not arithmetic, "
            "and the owner's verdict accepts the direction anyway.",
            "The female /i/ F3 anchor is missing in the registry; /i/ is "
            "fitted on F1/F2 only and no value is imputed.",
            "Anchors stay n=2 per sex (audit R-D); Hz agreement is not "
            "precision evidence about the speakers.",
        ],
    }
    return payload


def render(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=1) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    payload = build_payload()
    Path(args.out).write_text(render(payload), encoding="utf-8", newline="\n")
    s = payload["summary"]
    print(f"wrote {args.out}")
    for v in VOWELS:
        f = payload["components"][v]["projected_formants_hz"]
        print(f"  /{v}/  {s['fit_stop'][v]:16s} max|d| {s['max_abs_delta_vs_target_hz'][v]:6.1f} Hz  "
              f"F {[None if x is None else round(x) for x in f]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
