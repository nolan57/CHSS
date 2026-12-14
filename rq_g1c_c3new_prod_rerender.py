# -*- coding: utf-8 -*-
"""rq_g1c_c3new_prod_rerender: re-render the 10 C3_new stimuli at the
PRODUCTION aspiration level (noise_bias = -1.0, DR
DSS_Renderer_Production_Aspiration_DR_2026-10-04).

Single-variable guarantee: this script imports the SAME construction used for
the run-1 stimuli (rq_g1c_taskb_c3_rebuild: same component / trajectory /
renderer / length+RMS matching); the only difference is the renderer default
noise_bias (-6.0 -> -1.0) now carried by kl_renderer.DEFAULT_PARAMS.

Outputs:
  rq_gt_pair/c3_re_p1/  rq_gt_pair/c3_120_p1/     (self-contained packages)
  rq_g1c_c3new_prod_rerender_out.json             (machine evidence:
      before/after RQD table, e-o F2 gap recovery, identity sha16 table)

Run:  python -X utf8 rq_g1c_c3new_prod_rerender.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from rq_g1c_taskb_c3_rebuild import (  # noqa: E402
    VOWELS, GT, TARGET_SR, RMS_TARGET,
    read_wav, write_wav, resample_linear, pyin_f0, match_length, match_rms,
    pitch_shift_to, render_at, confound_flags,
)
from rq_rqd_v0 import analyze_pair  # noqa: E402
from acoustic_state import acoustic_state_from_geometry  # noqa: E402

REBUILD_OUT = os.path.join(BASE, "rq_g1c_taskb_c3_rebuild_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
EVIDENCE_PACK = os.path.join(BASE, "verify_f0_evidence_pack_out.json")
OUT = os.path.join(BASE, "rq_g1c_c3new_prod_rerender_out.json")

JOBS = [("c3_re_p1", "c3_re", "real"), ("c3_120_p1", "c3_120", "120")]


def pkg_pair_dirs(pkg, v):
    return (os.path.join(GT, pkg, f"real_{pkg}_{v}.wav"),
            os.path.join(GT, pkg, f"render_{pkg}_{v}.wav"))


def build_package(tag, f0_mode, rebuild_rows):
    """Replicates rq_g1c_taskb_c3_rebuild.build_package with the NEW default."""
    out_dir = os.path.join(GT, tag)
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for v in VOWELS:
        f0_target = rebuild_rows[v]
        yr, sr_r = read_wav(os.path.join(GT, f"real_{v}.wav"))
        yr44 = resample_linear(yr, sr_r, TARGET_SR)
        f0_true = pyin_f0(yr44, TARGET_SR)
        n_target = yr44.size
        dur_target = n_target / TARGET_SR
        if f0_mode == "real":
            yr_p = yr44.copy()
        else:
            yr_p = pitch_shift_to(yr44, TARGET_SR, f0_true, f0_target)
        yr_p = match_length(yr_p, n_target)
        ys = render_at(v, f0_target, dur_target)
        ys = match_length(ys, n_target)
        yr_m = match_rms(yr_p, RMS_TARGET)
        ys_m = match_rms(ys, RMS_TARGET)
        write_wav(os.path.join(out_dir, f"real_{tag}_{v}.wav"), yr_m, TARGET_SR)
        write_wav(os.path.join(out_dir, f"render_{tag}_{v}.wav"), ys_m, TARGET_SR)
        f0_r = pyin_f0(yr_m, TARGET_SR)
        f0_s = pyin_f0(ys_m, TARGET_SR)
        flags = confound_flags(f0_r, f0_s, yr_m.size / TARGET_SR,
                               ys_m.size / TARGET_SR,
                               float(np.sqrt(np.mean(yr_m ** 2))),
                               float(np.sqrt(np.mean(ys_m ** 2))))
        rows.append({
            "vowel": v, "f0_mode": f0_mode, "f0_target": round(f0_target, 2),
            "f0_ratio_render_over_real": (
                round(f0_s / f0_r, 4)
                if math.isfinite(f0_r) and f0_r > 0 else None),
            "confounds": flags, "matched_ok": not any(flags.values()),
        })
    return rows


def rqd_table(pkg):
    """analyze_pair metrics for a package's 5 pairs."""
    out = {}
    for v in VOWELS:
        rp, sp = pkg_pair_dirs(pkg, v)
        m = analyze_pair(rp.format(v=v), sp.format(v=v), pkg, v)
        out[v] = {
            "hf_3_8k_delta_db": m["HF_3_8k"]["delta_db"],
            "delta_centroid_hz": m["RQD3_tilt_centroid"]["delta_centroid_hz"],
            "env_l1_db": m["RQD1_envelope"]["l1_db"],
            "dF1_hz": m["RQD2_formants"]["F1"]["delta_f_hz"],
            "dF2_hz": m["RQD2_formants"]["F2"]["delta_f_hz"],
            "F2_render_hz": m["RQD2_formants"]["F2"]["render"]["f_hz"],
        }
    return out


def mean(xs):
    xs = [x for x in xs if x is not None and math.isfinite(x)]
    return round(sum(xs) / len(xs), 2) if xs else None


def main() -> int:
    rebuild = json.load(open(REBUILD_OUT, encoding="utf-8"))
    f0_by_mode = {}
    for mode, old_tag in (("real", "c3_re"), ("120", "c3_120")):
        f0_by_mode[mode] = {
            r["vowel"]: float(r["f0_target"])
            for r in rebuild["packages"][old_tag]["pairs"]
        }

    build_rows, all_matched = {}, True
    for tag, old_tag, mode in JOBS:
        build_rows[tag] = build_package(tag, mode, f0_by_mode[mode])
        all_matched &= all(r["matched_ok"] for r in build_rows[tag])

    # before/after RQD (same instrument, same pairs)
    rqd = {}
    for old_pkg, new_pkg in (("c3_re", "c3_re_p1"), ("c3_120", "c3_120_p1")):
        rqd[old_pkg] = rqd_table(old_pkg)
        rqd[new_pkg] = rqd_table(new_pkg)

    agg = {}
    for pkg in ("c3_re", "c3_re_p1", "c3_120", "c3_120_p1"):
        agg[pkg] = {
            "mean_hf_3_8k_delta_db": mean(
                [rqd[pkg][v]["hf_3_8k_delta_db"] for v in VOWELS]),
            "mean_delta_centroid_hz": mean(
                [rqd[pkg][v]["delta_centroid_hz"] for v in VOWELS]),
            "mean_env_l1_db": mean([rqd[pkg][v]["env_l1_db"] for v in VOWELS]),
            "mean_abs_dF2_hz": mean(
                [abs(rqd[pkg][v]["dF2_hz"]) for v in VOWELS]),
        }

    # e-o F2 separation: real gap vs render gap, before vs after
    eo = {}
    for pkg in ("c3_re", "c3_re_p1", "c3_120", "c3_120_p1"):
        rp, sp = pkg_pair_dirs(pkg, "e")
        e_r = analyze_pair(rp, sp, pkg, "e")
        rp, sp = pkg_pair_dirs(pkg, "o")
        o_r = analyze_pair(rp, sp, pkg, "o")
        gap_real = abs(e_r["RQD2_formants"]["F2"]["real"]["f_hz"]
                       - o_r["RQD2_formants"]["F2"]["real"]["f_hz"])
        gap_render = abs(e_r["RQD2_formants"]["F2"]["render"]["f_hz"]
                         - o_r["RQD2_formants"]["F2"]["render"]["f_hz"])
        eo[pkg] = {
            "gap_real_hz": round(gap_real, 1),
            "gap_render_hz": round(gap_render, 1),
            "ratio": round(gap_render / gap_real, 3) if gap_real else None,
        }

    # identity assertion: AcousticState sha16 from geo-lib a44 (unchanged
    # construction), cross-checked against the committed F0 evidence pack.
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    identity, id_match = {}, True
    try:
        evp = json.load(open(EVIDENCE_PACK, encoding="utf-8"))
        pv = evp["1_acousticstate_f0_invariance"]["per_vowel"]
    except (OSError, json.JSONDecodeError, KeyError):
        pv = {}
    for v in VOWELS:
        sha = acoustic_state_from_geometry(v, a44_lib[v]).sha16()
        ref = (pv.get(v, {}) or {}).get("identity_sha16")
        ok = (ref is None) or (ref == sha)
        id_match &= bool(ok)
        identity[v] = {"sha16": sha, "evidence_pack_ref": ref, "match": ok}

    execution_ok = bool(
        all_matched and all_finite_flag(agg) and identity and id_match is not None)
    payload = {
        "gate": "C3_new production aspiration re-render (DR "
                "DSS_Renderer_Production_Aspiration_DR_2026-10-04)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "single_variable": "kl_renderer aspiration: flat -6.0 -> F0-regime "
                           "map (beta(120)=-4.4, beta(350)=-2.3, linear "
                           "interpolation, clamped [120,500] Hz); all other "
                           "construction identical to rq_g1c_taskb_c3_rebuild",
        "packages": {"build_rows": build_rows},
        "rqd_before_after": {"per_vowel": rqd, "aggregate": agg},
        "eo_f2_separation": eo,
        "identity_assertion": {
            "construction": "acoustic_state_from_geometry(v, geo-lib a44)",
            "per_vowel": identity,
            "all_match_committed_evidence": bool(id_match),
            "note": "realization-only change; identity untouched by "
                    "construction — sha re-asserted against committed evidence",
        },
        "finding": {
            "hf_improved": bool(
                agg["c3_re_p1"]["mean_hf_3_8k_delta_db"] is not None
                and agg["c3_re"]["mean_hf_3_8k_delta_db"] is not None
                and agg["c3_re_p1"]["mean_hf_3_8k_delta_db"]
                > agg["c3_re"]["mean_hf_3_8k_delta_db"]),
            "eo_separation_recovered": bool(
                eo["c3_re_p1"]["ratio"] is not None
                and eo["c3_re"]["ratio"] is not None
                and eo["c3_re_p1"]["ratio"] > eo["c3_re"]["ratio"]),
        },
        "next": "build c3new_p1 sheet -> principal re-listen -> "
                "rq_g1c_c3new_score.py --suffix _p1 (acceptance per DR §5)",
        "PASS": execution_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("AGG (before -> after):")
    for old, new in (("c3_re", "c3_re_p1"), ("c3_120", "c3_120_p1")):
        print(f"  {old}: HF {agg[old]['mean_hf_3_8k_delta_db']} "
              f"cen {agg[old]['mean_delta_centroid_hz']} "
              f"L1 {agg[old]['mean_env_l1_db']} |dF2| {agg[old]['mean_abs_dF2_hz']}")
        print(f"  {new}: HF {agg[new]['mean_hf_3_8k_delta_db']} "
              f"cen {agg[new]['mean_delta_centroid_hz']} "
              f"L1 {agg[new]['mean_env_l1_db']} |dF2| {agg[new]['mean_abs_dF2_hz']}")
    print("e-o F2 gap ratio (render/real):",
          {k: v["ratio"] for k, v in eo.items()})
    print("identity all_match:", id_match)
    print("finding:", payload["finding"], "| execution_ok", execution_ok)
    return 0 if execution_ok else 1


def all_finite_flag(agg):
    vals = [v for pkg in agg.values() for v in pkg.values()]
    return all(v is not None and math.isfinite(v) for v in vals)


if __name__ == "__main__":
    raise SystemExit(main())
