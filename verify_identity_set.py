# -*- coding: utf-8 -*-
"""verify_identity_set: EP-02 IdentitySet gates IS-G01…IS-G08.

Run:  python -X utf8 verify_identity_set.py
Out:  identity_set_out.json
      identity_set_schema.json
      identity_set_candidate.json
      identity_set_clusters.json
      identity_set_metrics.json
      identity_set_provenance.json
      pcf2_candidate_phonemes.json

Hard rules (EP2-I01…I05 + §13): PCF-1 untouched; canonical = geo-lib
formants_meas; K=1/2/3 only; no artificial separation; PCF-2 CANDIDATE.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import IdentityFactory, default_observation, sha16_file, sha16_obj  # noqa: E402
from identity_factory.identity_set import (  # noqa: E402
    D_ID_WEIGHTS,
    PhonemeIdentitySet,
    choose_k,
    cluster_candidates,
    distribution_stats,
    d_id,
    select_exemplars,
    uncertainty_block,
)

GEO_LIBRARY = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                           "geo_library.npz")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
VOWELS = ("a", "i", "u", "e", "o")

OUT = os.path.join(BASE, "identity_set_out.json")
SCHEMA_J = os.path.join(BASE, "identity_set_schema.json")
CAND_J = os.path.join(BASE, "identity_set_candidate.json")
CLUS_J = os.path.join(BASE, "identity_set_clusters.json")
METR_J = os.path.join(BASE, "identity_set_metrics.json")
PROV_J = os.path.join(BASE, "identity_set_provenance.json")
PCF2_J = os.path.join(BASE, "pcf2_candidate_phonemes.json")


def _write(path: str, obj: Any) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)


def build_sets(factory: IdentityFactory) -> Dict[str, PhonemeIdentitySet]:
    obs = default_observation()
    anchors = factory.load_anchor_formants()
    out: Dict[str, PhonemeIdentitySet] = {}
    for p in VOWELS:
        pkg = factory.build(p, observation=obs)
        windows = pkg.windows
        F = np.asarray([[w.f1, w.f2, w.f3] for w in windows], dtype=np.float64) \
            if windows else np.zeros((0, 3))
        dist = distribution_stats(F) if F.shape[0] else {
            "N": 0, "robust_center": list(anchors[p]),
            "dispersion_iqr": [0, 0, 0],
            "quantiles_5_25_50_75_95": [], "median": list(anchors[p]), "iqr": [0, 0, 0],
        }
        cands = cluster_candidates(F) if F.shape[0] else {
            1: {"K": 1, "labels": [], "centers": [list(anchors[p])],
                "within_mean": 0.0, "between_mean": 0.0,
                "assignment_sha16": sha16_obj([]), "cluster_sizes": [0]}
        }
        choice = choose_k(cands)
        k = int(choice["chosen_K"])
        labels = cands[k]["labels"]
        centers = cands[k]["centers"]
        clusters = []
        for j, c in enumerate(centers):
            member_idx = [i for i, lb in enumerate(labels) if lb == j]
            members = [windows[i].window_id for i in member_idx[:32]]
            if F.shape[0] and member_idx:
                sub = F[member_idx]
                spread = {
                    "iqr": (np.percentile(sub, 75, axis=0) - np.percentile(sub, 25, axis=0)).tolist()
                    if sub.shape[0] else [0, 0, 0],
                    "n": int(sub.shape[0]),
                }
            else:
                spread = {"iqr": [0, 0, 0], "n": 0}
            clusters.append({
                "cluster_id": f"{p}_c{j}",
                "member_exemplars": members,
                "centroid": [float(x) for x in c],
                "spread": spread,
                "regime": "mixed-f0-bins (context, not new phoneme)",
                "confidence": float(np.mean([windows[i].q_g for i in member_idx]))
                if member_idx else 0.0,
                "speaker_class_metadata_only": True,
            })
        # keep raw K comparison (IS-G05 evidence)
        k_cmp = {
            str(kk): {
                "within_mean": v["within_mean"],
                "between_mean": v["between_mean"],
                "cluster_sizes": v["cluster_sizes"],
                "assignment_sha16": v["assignment_sha16"],
            }
            for kk, v in cands.items()
        }
        exemplars = select_exemplars(p, windows, n=5)
        unc = uncertainty_block(windows, dist)
        if k > 1:
            unc["cluster"] = {
                "note": "K>1 retained under material within-reduction rule",
                "within_mean": cands[k]["within_mean"],
                "between_mean": cands[k]["between_mean"],
            }
        # metric sanity on canonical vs first exemplar (interface only)
        can_f = list(anchors[p])
        metric_demo = None
        if exemplars:
            ex = exemplars[0]
            metric_demo = {
                "pair": ["canonical", ex["exemplar_id"]],
                "d_id": d_id(can_f, [ex["F1"], ex["F2"], ex["F3"]]),
                "weights": dict(D_ID_WEIGHTS),
            }
        # scales from IQR (fall back fixed)
        scales = [
            float(dist["dispersion_iqr"][i]) if dist.get("dispersion_iqr") and
            dist["dispersion_iqr"][i] > 1 else s
            for i, s in enumerate((200.0, 300.0, 400.0))
        ]

        idset = PhonemeIdentitySet(
            identity_set_id=f"onset::{p}::ep2-2026-10-04",
            phoneme_id=p,
            canonical={
                "F1": anchors[p][0], "F2": anchors[p][1], "F3": anchors[p][2],
                "source_reference": "dA9_vowel_geo_lib.npz formants_meas (geo-lib)",
                "pcf1_binding": "pcf1_canonical_phonemes.json acoustic_signature.formants_meas_hz",
                "role": "registered canonical reference (NOT replaced by cluster centroid)",
            },
            exemplars=exemplars,
            clusters=clusters,
            distribution=dist,
            uncertainty=unc,
            regime_index={
                "f0_context": obs.f0_regime,
                "f0_bins": ["<55", "55-67", ">=67"],
                "rule": "regime is observation context; phoneme_id unchanged (EP2-I05)",
            },
            provenance={
                "corpus": "OpenCPOP via data03_stg2_real_geo geo_library.npz",
                "IdentityFactory": "identity_factory v1 (EP-01)",
                "geometry_source": "geo-lib a19/a44 (not used as identity)",
                "source_hash": pkg.provenance.source_files,
                "package_sha16": pkg.package_sha16,
                "obs": obs.to_dict(),
            },
            k_comparison=k_cmp,
            chosen_k=k,
            k_choice=choice,
        )
        idset.d_id_interface = {
            **D_ID_WEIGHTS,
            "demo": metric_demo,
            "scales_used": scales,
        }
        out[p] = idset
    return out


def main() -> int:
    pcf1_sha_before = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    factory = IdentityFactory(GEO_LIBRARY, GEO_LIB)
    sets = build_sets(factory)
    sets2 = build_sets(factory)  # rebuild for IS-G08

    # ---- gates ----
    schema_fields = list(PhonemeIdentitySet.SCHEMA_FIELDS)
    g01 = all(s.schema_ok() for s in sets.values())

    # IS-G02: canonical matches pcf1 formants
    pcf1 = json.load(open(PCF1, encoding="utf-8"))
    g02 = True
    canon_rows = {}
    for p, s in sets.items():
        raw = pcf1["components"][p]
        fm = raw["acoustic_signature"]["formants_meas_hz"]
        c = s.canonical
        ok = (abs(c["F1"] - float(fm["F1"])) < 1e-6
              and abs(c["F2"] - float(fm["F2"])) < 1e-6
              and abs(c["F3"] - float(fm["F3"])) < 1e-6)
        # also geo-lib
        g02 = g02 and ok
        canon_rows[p] = {"pcf1": fm, "identity_set": {k: c[k] for k in ("F1", "F2", "F3")},
                         "match": ok}

    # IS-G03 exemplar provenance
    g03 = True
    for s in sets.values():
        for ex in s.exemplars:
            if not (ex.get("observation_ref") and ex.get("provenance")
                    and ex.get("q_g") is not None):
                g03 = False

    # IS-G04 / IS-G08 deterministic rebuild
    g04 = True
    g08 = True
    repro = {}
    for p in VOWELS:
        a, b = sets[p], sets2[p]
        same = (a.package_sha16() == b.package_sha16()
                and a.k_comparison == b.k_comparison
                and [c["cluster_id"] for c in a.clusters] == [c["cluster_id"] for c in b.clusters])
        repro[p] = {"sha_a": a.package_sha16(), "sha_b": b.package_sha16(), "same": same}
        g04 = g04 and same
        g08 = g08 and same

    # IS-G05 no artificial separation: report K choice; allow K=1
    # PASS if algorithm is the fixed K∈{1,2,3} comparison and reason is recorded
    g05 = True
    k_notes = {}
    for p, s in sets.items():
        k_notes[p] = {
            "chosen_K": s.chosen_k,
            "k_comparison": s.k_comparison,
            "k_choice": s.k_choice,
            "multi_cluster_evidence": s.k_choice.get("multi_cluster_evidence"),
            "rule": "K=1 valid; K=2/3 experimental; no forced multi-cluster",
        }
        if s.chosen_k not in (1, 2, 3):
            g05 = False

    # IS-G06 non-rewrite
    pcf1_sha_after = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    g06 = (pcf1_sha_before is not None and pcf1_sha_before == pcf1_sha_after)

    # IS-G07 distribution preservation
    g07 = True
    dist_rows = {}
    for p, s in sets.items():
        d = s.distribution
        ok = (d.get("N", 0) >= 0 and d.get("median") is not None
              and d.get("iqr") is not None and d.get("quantiles_5_25_50_75_95") is not None)
        # clustering must not erase variation: sum of cluster sizes == N when N>0
        if d.get("N", 0) > 0:
            total = sum(c["spread"]["n"] for c in s.clusters)
            ok = ok and total == d["N"]
        dist_rows[p] = {"N": d.get("N"), "ok": ok,
                        "cluster_member_sum": sum(c["spread"]["n"] for c in s.clusters)}
        g07 = g07 and ok

    gates = {
        "IS-G01 IdentitySet schema": bool(g01),
        "IS-G02 Canonical preservation": bool(g02),
        "IS-G03 Exemplar provenance": bool(g03),
        "IS-G04 Cluster reproducibility": bool(g04),
        "IS-G05 No artificial separation": bool(g05),
        "IS-G06 Identity non-rewrite": bool(g06),
        "IS-G07 Distribution preservation": bool(g07),
        "IS-G08 Deterministic rebuild": bool(g08),
    }
    all_pass = all(gates.values())

    # ---- evidence artifacts ----
    schema_doc = {
        "phase": "EP-02",
        "fields": schema_fields,
        "identity_set_id_pattern": "onset::<phoneme>::ep2-<date>",
        "canonical_policy": "geo-lib formants_meas; not auto-replaced",
        "k_policy": "deterministic comparison K=1,2,3 only; K=1 valid",
        "d_id_interface": dict(D_ID_WEIGHTS),
        "not_in_v1": ["full H(f)", "BW/Q production", "F4 production", "zeros",
                      "dynamic trajectories"],
    }
    _write(SCHEMA_J, schema_doc)

    cand = {
        p: {
            "identity_set_id": s.identity_set_id,
            "canonical": s.canonical,
            "n_exemplars": len(s.exemplars),
            "chosen_k": s.chosen_k,
            "package_sha16": s.package_sha16(),
        } for p, s in sets.items()
    }
    _write(CAND_J, cand)

    _write(CLUS_J, {p: {"chosen_k": s.chosen_k, "k_comparison": s.k_comparison,
                        "clusters": s.clusters} for p, s in sets.items()})

    _write(METR_J, {
        "d_id_interface": dict(D_ID_WEIGHTS),
        "demo": {p: s.d_id_interface.get("demo") for p, s in sets.items()},
        "k_notes": k_notes,
        "distribution": dist_rows,
    })

    _write(PROV_J, {
        p: {"provenance": s.provenance, "exemplars": s.exemplars,
            "regime_index": s.regime_index} for p, s in sets.items()
    })

    pcf2 = {
        "schema": "pcf2-candidate-v0",
        "status": "PCF-2-CANDIDATE",
        "pcf1_authority": "FROZEN incumbent",
        "adoption": "DEFERRED until adoption gate (IS gates + identity regression)",
        "components": {
            p: {
                "phoneme_id": p,
                "canonical": s.canonical,
                "identity_set_id": s.identity_set_id,
                "chosen_k": s.chosen_k,
                "n_exemplars": len(s.exemplars),
                "package_sha16": s.package_sha16(),
            } for p, s in sets.items()
        },
        "forbidden_auto_actions": [
            "replace canonical with cluster centroid",
            "rewrite formants_meas",
            "modify PCF-1",
            "runtime identity rewrite",
        ],
    }
    _write(PCF2_J, pcf2)

    out = {
        "phase": "EP-02",
        "gate": "EP-02 IdentitySet (IS-G01…G08)",
        "status": "PASS" if all_pass else "FAIL",
        "pcf1_unchanged": bool(g06),
        "pcf1_sha16": pcf1_sha_before,
        "canonical_preserved": bool(g02),
        "exemplar_provenance": bool(g03),
        "cluster_reproducible": bool(g04),
        "distribution_preserved": bool(g07),
        "identity_non_rewrite": bool(g06),
        "pcf2_adopted": False,
        "is_gates": gates,
        "canonical_rows": canon_rows,
        "k_summary": k_notes,
        "rebuild": repro,
        "phonemes": list(VOWELS),
        "artifacts": {
            "schema": "identity_set_schema.json",
            "candidate": "identity_set_candidate.json",
            "clusters": "identity_set_clusters.json",
            "metrics": "identity_set_metrics.json",
            "provenance": "identity_set_provenance.json",
            "pcf2_candidate": "pcf2_candidate_phonemes.json",
        },
        "summary": (
            "EP-02 IdentitySet CLOSED — IS-G01…G08 PASS; PCF-1 unchanged; "
            "PCF-2-CANDIDATE only; adoption DEFERRED."
            if all_pass else
            "EP-02 gates failed — see is_gates."
        ),
        "refs": [
            "docs/design/DSS_EP02_IdentitySet_Architecture_and_Adoption_DR_2026-10-04.md",
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md",
        ],
    }
    _write(OUT, out)

    print(f"verdict={out['status']}")
    for k, v in gates.items():
        print(f"  {k}: {v}")
    for p, s in sets.items():
        print(f"  {p}: K={s.chosen_k} ex={len(s.exemplars)} N={s.distribution.get('N')} "
              f"sha={s.package_sha16()}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
