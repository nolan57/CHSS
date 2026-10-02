# -*- coding: utf-8 -*-
"""pcf1_canonical_freeze: PCF-1/PCF-2 — package geo-lib into CanonicalPhoneme
components and lock geo-lib as the identity authority.

Loads data_pipeline/dA9_vowel_geo_lib.npz (qg-weighted REAL geometry) and
writes:
  - pcf1_canonical_phonemes.json     frozen component package (schema below)
  - pcf1_canonical_freeze_out.json   evidence / gates
  - pcf1_canon_<v>_f0<f0>.wav        KL physics-path render samples (if tract loads)

Schema (per freeze record):
  CanonicalPhoneme = identity authority from geo-lib + formants + physics.
  CoreArtic conditional-mean targets are NOT identity authority.
  G1-B acoustic identity = F1/F2 basin + physical signature.
"""
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT_PKG = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT_EV = os.path.join(BASE, "pcf1_canonical_freeze_out.json")
CANONICAL_VERSION = "pcf1-geo-lib-2026-10-02"
VOWELS_PILOT = ["a", "i", "u"]
VOWELS_INVENTORY = ["a", "i", "u", "e", "o"]
F0S = [120.0, 385.0]
T_FRAMES = 60
PAIR_GAP_HZ = 80.0  # V1-VOWEL-INVENTORY pairwise bar (min gap in F1 or F2)


def load_lib():
    z = np.load(LIB, allow_pickle=True)
    return {
        "a19": z["a19"].item(),
        "a44": z["a44"].item(),
        "formants_meas": z["formants_meas"].item(),
        "n_windows": z["n_windows"].item(),
    }


def build_components(lib):
    comps = {}
    for v in VOWELS_INVENTORY:
        a19 = np.asarray(lib["a19"][v], dtype=np.float32)
        a44 = np.asarray(lib["a44"][v], dtype=np.float32)
        fm = np.asarray(lib["formants_meas"][v], dtype=np.float32)
        n = int(lib["n_windows"][v])
        comps[v] = {
            "component_id": f"canon::{v}::{CANONICAL_VERSION}",
            "phoneme_id": v,
            "language_id": "cmn-Hans",  # closed CN/HK inventory pilot set
            "speaker_id": "canonical",  # singer-general; not personal
            "canonical_version": CANONICAL_VERSION,
            "identity_source": {
                "authority": "geo-lib",
                "path": "data_pipeline/dA9_vowel_geo_lib.npz",
                "upstream": "data_pipeline/data03_stg2_real_geo/geo_library.npz",
                "forbidden_authority": "CoreArtic conditional-mean targets",
                "coreartic_role": "estimator_only",
            },
            "geometry": {
                "contract": "D6/D7 19-node B-spline -> GeometryAdapter 44-seg",
                "a19_cm2": [round(float(x), 6) for x in a19],
                "a44_cm2": [round(float(x), 6) for x in a44],
            },
            "acoustic_signature": {
                "formants_meas_hz": {
                    "F1": float(fm[0]),
                    "F2": float(fm[1]),
                    "F3": float(fm[2]) if fm.shape[0] > 2 else None,
                },
                "units": "Hz",
                "relative_targets": {
                    # A2: speaker-normalized / log-ratio form for loss
                    "log_F1": float(np.log(max(fm[0], 1.0))),
                    "log_F2": float(np.log(max(fm[1], 1.0))),
                },
                "n_windows": n,
                "qg_min": 0.3,
            },
            "renderer_binding": {
                "status": "unbound",
                "note": "PCF-3 pilot chooses shared backbone / adapter / head; "
                        "renderer is realization only (P3)",
            },
            "identity_gates_required": {
                "G1-A": "routing only — never sufficient",
                "G1-B": "F1/F2 + physical signature in basin",
                "G1-C": "production ABX (PCF-5)",
            },
            "identity_guard": {
                "required": True,
                "candidates": ["IG-1", "IG-2", "IG-3", "IG-4"],
                "policy": "ABORT if identity_degradation > threshold",
            },
            "context_policy": {
                "may_change": [
                    "F0", "duration", "energy", "formant_trajectory",
                    "articulation_trajectory", "transition_timing", "micro_timbre",
                ],
                "must_not_change": [
                    "phoneme_id", "canonical_identity_class",
                    "fundamental_acoustic_identity", "articulation_constraints",
                ],
            },
            "provenance": {
                "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "script": "pcf1_canonical_freeze.py",
                "freeze_record": "docs/reports/DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md",
            },
        }
    return comps


def inventory_gaps(comps):
    """V1-VOWEL-INVENTORY: every claimed vowel pair separates in F1 or F2."""
    pairs = []
    vs = VOWELS_INVENTORY
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            a, b = vs[i], vs[j]
            fa = comps[a]["acoustic_signature"]["formants_meas_hz"]
            fb = comps[b]["acoustic_signature"]["formants_meas_hz"]
            d1 = abs(fa["F1"] - fb["F1"])
            d2 = abs(fa["F2"] - fb["F2"])
            gap = max(d1, d2)
            pairs.append({
                "pair": f"{a}-{b}",
                "dF1": round(d1, 1),
                "dF2": round(d2, 1),
                "gap_hz": round(gap, 1),
                "pass": bool(gap >= PAIR_GAP_HZ),
            })
    return pairs


def try_render_samples(lib):
    """Physics-path KL samples from geo-lib a44 (no neural L4). Best-effort."""
    samples = []
    try:
        import torch
        from tract.waveguide import TractWaveguide
        from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
        import soundfile as sf
    except Exception as e:
        return {"status": "SKIP", "reason": f"import failed: {e}"}, samples

    try:
        wg = TractWaveguide()
        nlat = int(round(0.01 * wg.sample_rate))
        n16f = int(round(0.01 * ENGINE_RATE))
        for v in VOWELS_PILOT:
            a44 = np.clip(lib["a44"][v].astype(np.float32), 0.3e-4, None)
            for f0 in F0S:
                a44t = np.tile(a44[None, :], (T_FRAMES, 1))
                u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3,
                                 T_FRAMES * 160, noise_bias=-6.0)
                u = u_g.detach().numpy().ravel()
                rows = np.stack([u[t * n16f:(t + 1) * n16f]
                                 for t in range(T_FRAMES)])
                u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
                p = wg(torch.from_numpy(a44t).float(), u_lat)
                p16 = torch.nn.functional.interpolate(
                    p.unsqueeze(1), size=n16f, mode="linear",
                    align_corners=False).squeeze(1).detach().numpy()
                y = np.concatenate(p16)[:T_FRAMES * n16f]
                peak = float(np.max(np.abs(y)) + 1e-12)
                y = (y / peak * 0.7).astype(np.float32)
                fname = f"pcf1_canon_{v}_f0{int(f0)}.wav"
                sf.write(os.path.join(BASE, fname), y, int(ENGINE_RATE))
                samples.append({
                    "file": fname,
                    "vowel": v,
                    "f0_hz": f0,
                    "sr": int(ENGINE_RATE),
                    "backend": "R0-KL-physical",
                    "duration_s": round(len(y) / float(ENGINE_RATE), 3),
                })
        return {"status": "OK", "n": len(samples)}, samples
    except Exception as e:
        return {"status": "FAIL", "reason": str(e)}, samples


def main():
    lib = load_lib()
    comps = build_components(lib)
    pairs = inventory_gaps(comps)

    # pairwise pilot identity (a/i/u) and full inventory coverage
    pilot_pairs = [p for p in pairs
                   if p["pair"].split("-")[0] in VOWELS_PILOT
                   and p["pair"].split("-")[1] in VOWELS_PILOT]
    g1b_pilot = all(p["pass"] for p in pilot_pairs)
    g1b_inventory = all(p["pass"] for p in pairs)

    # F1 direction for ZW-V1 style (a max) on library targets
    f1 = {v: comps[v]["acoustic_signature"]["formants_meas_hz"]["F1"]
          for v in VOWELS_PILOT}
    f2 = {v: comps[v]["acoustic_signature"]["formants_meas_hz"]["F2"]
          for v in VOWELS_PILOT}
    d1 = f1["a"] > f1["i"] and f1["a"] > f1["u"]
    d2 = f2["i"] > f2["a"] > f2["u"]

    render_status, samples = try_render_samples(lib)

    pkg = {
        "schema": "canonical-phoneme-v0",
        "canonical_version": CANONICAL_VERSION,
        "identity_authority": "geo-lib",
        "coreartic_role": "estimator_only",
        "frozen_contracts": [
            "geo-lib + formants + physics = identity authority",
            "CoreArtic conditional-mean NOT identity authority",
            "context may modify trajectory only, not phoneme identity",
            "Identity Guard (IG-*) mandatory on realization/adaptation",
            "G1-A never sufficient for identity claim",
        ],
        "components": comps,
        "speaker_delta": {
            "status": "deferred",
            "note": "PCF-6 personalization; long-term architecture goal",
        },
    }
    with open(OUT_PKG, "w", encoding="utf-8") as f:
        json.dump(pkg, f, ensure_ascii=False, indent=1)

    ev = {
        "gate": "PCF-1/2 Canonical Freeze + Geo-lib Target Lock",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "canonical_version": CANONICAL_VERSION,
        "source_npz": "data_pipeline/dA9_vowel_geo_lib.npz",
        "n_windows": {v: int(lib["n_windows"][v]) for v in VOWELS_INVENTORY},
        "library_measured_F1F2": {
            v: [round(float(comps[v]["acoustic_signature"]["formants_meas_hz"]["F1"])),
                round(float(comps[v]["acoustic_signature"]["formants_meas_hz"]["F2"]))]
            for v in VOWELS_INVENTORY
        },
        "G1-B_pairwise": {
            "bar_hz": PAIR_GAP_HZ,
            "pairs": pairs,
            "pilot_a_i_u_pass": bool(g1b_pilot),
            "inventory_a_i_u_e_o_pass": bool(g1b_inventory),
        },
        "ZW_V1_library_directions": {
            "F1_a_max": bool(d1),
            "F2_i_a_u_order": bool(d2),
            "note": "on geo-lib measured formants (identity authority), "
                    "not on collapsed R2 audio",
        },
        "identity_source_lock": {
            "authority": "geo-lib",
            "coreartic": "estimator_only",
            "forbidden_as_identity": True,
        },
        "render_samples": render_status,
        "samples": samples,
        "package": os.path.basename(OUT_PKG),
        "status": {
            "PCF-1_canonical_package": "DONE",
            "PCF-2_target_lock": "DONE",
            "PCF-3_renderer_pilot": "NOT_RUN",
            "personalization": "DEFERRED",
        },
    }
    with open(OUT_EV, "w", encoding="utf-8") as f:
        json.dump(ev, f, ensure_ascii=False, indent=1)

    print("package ->", OUT_PKG)
    print("evidence ->", OUT_EV)
    print("G1-B pilot", g1b_pilot, "inventory", g1b_inventory)
    print("lib F1", f1, "F2", f2, "d1", d1, "d2", d2)
    print("render", render_status)


if __name__ == "__main__":
    main()
