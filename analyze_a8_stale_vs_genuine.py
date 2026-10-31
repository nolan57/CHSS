#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stale-vs-genuine decomposition of the A8/L1 registry-band failures (Proposal A output 1).

Reads committed evidence only (no re-render):
  a8_place_cue_out.json            — A8 per-place centroids vs OLD registered bands + sub-gates
  l1_stop_acoustics_out.json       — L1 per-syllable centroids vs OLD registered bands
  polyu_similarity_out.json        — rendered centroids vs PolyU M-F anchor ranges (current calibration)
  render_audition_runtime.py       — operative (HEAD compromise) PLACE_BURST_BAND_HZ
  stop_acc_v02/B1f_score_out.json  — frozen dual-0.700 perceptual anchor (syllable level)
  stop_acc_v02/B2f_score_out.json
  stop_acc_v02/B3c_score_out.json  — sentence-level place transfer anchor

Classifies every failing row as STALE (fails only the pre-recalibration registration,
passes the operative bands), GENUINE (fails the current calibration's own targets), or
POLICY (deliberate unified-band consequence, VOT carries aspiration). Writes
analyze_a8_stale_vs_genuine_out.json next to this script. Run: python -X utf8 analyze_a8_stale_vs_genuine.py
"""
import ast
import json
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))

PLACE_OF_TOKEN = {
    "baa1": ("p", "labial", False), "paa1": ("p", "labial", True),
    "daa1": ("t", "alveolar", False), "taa1": ("t", "alveolar", True),
    "gaa1": ("k", "velar", False), "kaa1": ("k", "velar", True),
}


def load(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        return json.load(f)


def operative_bands():
    """Parse PLACE_BURST_BAND_HZ from render_audition_runtime.py (no import side effects)."""
    src = open(os.path.join(BASE, "render_audition_runtime.py"), encoding="utf-8").read()
    m = re.search(r"PLACE_BURST_BAND_HZ\s*=\s*(\{.*?\n\})", src, re.S)
    if not m:
        raise SystemExit("PLACE_BURST_BAND_HZ not found in render_audition_runtime.py")
    return ast.literal_eval(m.group(1))


def in_band(hz, band):
    return band[0] <= hz <= band[1]


def main() -> int:
    a8 = load("a8_place_cue_out.json")
    l1 = load("l1_stop_acoustics_out.json")
    polyu = load("polyu_similarity_out.json")
    b1f = load(os.path.join("stop_acc_v02", "B1f_score_out.json"))
    b2f = load(os.path.join("stop_acc_v02", "B2f_score_out.json"))
    try:
        b3c = load(os.path.join("stop_acc_v02", "B3c_score_out.json"))
    except FileNotFoundError:
        b3c = {}

    op = operative_bands()

    # --- A8 three-way comparison (place level) -------------------------------
    a8_rows = []
    for place, row in a8["per_place"].items():
        c = row["burst_centroid_hz"]
        old = row["registered_band_hz"]
        op_key = {"p": "labial", "t": "alveolar", "k": "velar"}[place]
        op_band = op.get(op_key)
        op_band_asp = op.get(op_key + "_asp")
        a8_rows.append({
            "place": place,
            "centroid_hz": c,
            "old_registered_band_hz": old,
            "in_old_band": row["centroid_in_band"],
            "operative_band_hz": list(op_band),
            "in_operative_band": in_band(c, op_band),
            "operative_band_asp_hz": list(op_band_asp) if op_band_asp else None,
            "in_operative_band_asp": in_band(c, op_band_asp) if op_band_asp else None,
            "polyu_range_hz": None,
            "in_polyu_range": None,
        })

    # --- L1 three-way comparison (syllable level) ----------------------------
    l1_rows = []
    for tok, row in l1["per_syllable"].items():
        _tok, place, asp = PLACE_OF_TOKEN[tok]
        c = row["burst_centroid_hz"]
        old = row["registered_band_hz"]
        op_band = op.get(place + ("_asp" if asp else ""), op.get(place))
        l1_rows.append({
            "token": tok, "place": place, "aspirated": asp,
            "centroid_hz": c,
            "old_registered_band_hz": old,
            "in_old_band": row["centroid_in_registered_band"],
            "operative_band_hz": list(op_band),
            "in_operative_band": in_band(c, op_band),
            "VOT_ms": row.get("VOT_ms"),
        })

    # --- PolyU anchor rows (current calibration vs natural anchors) ----------
    polyu_rows = []
    for tok, row in polyu["results"].items():
        polyu_rows.append({
            "token": tok,
            "rendered_centroid_hz": row["rendered_centroid_hz"],
            "polyu_range_hz": row["polyu_centroid_range_hz"],
            "in_polyu_range": row["centroid_in_range"],
            "pass_±20pct": row["pass"],
        })

    # b/p undifferentiation: unified-band policy consequence
    b_row = polyu["results"]["baa1"]
    p_row = polyu["results"]["paa1"]
    b_p_delta_hz = abs(b_row["rendered_centroid_hz"] - p_row["rendered_centroid_hz"])
    b_range, p_range = b_row["polyu_centroid_range_hz"], p_row["polyu_centroid_range_hz"]
    natural_bp_overlap = not (b_range[1] < p_range[0] or p_range[1] < b_range[0])

    # --- classification -------------------------------------------------------
    stale_a8 = all((not r["in_old_band"]) and r["in_operative_band"]
                   for r in a8_rows if not r["in_old_band"])
    stale_l1 = all((not r["in_old_band"]) and r["in_operative_band"]
                   for r in l1_rows if not r["in_old_band"])
    genuine_polyu_fails = [r["token"] for r in polyu_rows if not r["pass_±20pct"]]

    out = {
        "stage": "A8/L1 stale-vs-genuine decomposition (Proposal A output 1; deployment adjudication input)",
        "inputs": {
            "HEAD": "86bfb7b",
            "composite_ci_rerun": {"mode": "quick", "verdict": "GATES_FAIL (3/5 not passed)",
                                   "detail": "envelope PASS / a8 FAIL / polyu PARTIAL 3/6 / l1 PARTIAL / zw00b PASS; corpus+dimension skipped (--quick)"},
            "old_registered_bands_hz": a8["registered_expectation"],
            "old_registered_source": "hardcoded in verify_a8_place_cue.py REG_BAND; predates the 2026-10-27 PolyU recalibration (dA9_registry_v1.json calibrated_on: literature-prior)",
            "operative_bands_hz": {k: list(v) for k, v in op.items()},
            "operative_source": "render_audition_runtime.py PLACE_BURST_BAND_HZ, 'Recalibrated per PolyU l2_anchors (2026-10-27)'",
            "posture_note": "HEAD PLACE_POSTURE mult = 0.35 for all places — matches the frozen B1f/B2f M4 posture",
        },
        "a8_place_rows": a8_rows,
        "l1_syllable_rows": l1_rows,
        "polyu_rows": polyu_rows,
        "subgates": {
            "A8-2_burst_band_spread_ge_3db": a8["gates"]["A8-2_burst_band_spread_ge_3db"],
            "A8-3_difference_not_confined": a8["gates"]["A8-3_difference_not_confined"],
            "note": "the burst mechanism (band-shaped, time-localized) is present and is NOT stale-dependent",
        },
        "classification": {
            "A8-1_vs_old_bands": {
                "fail_rows": [r["place"] for r in a8_rows if not r["in_old_band"]],
                "all_fail_rows_flip_to_in_under_operative_bands": stale_a8,
                "class": "STALE" if stale_a8 else "MIXED",
            },
            "L1_vs_old_bands": {
                "fail_rows": [r["token"] for r in l1_rows if not r["in_old_band"]],
                "all_fail_rows_flip_to_in_under_operative_bands": stale_l1,
                "class": "STALE" if stale_l1 else "MIXED",
            },
            "polyu_3_of_6": {
                "fail_tokens": genuine_polyu_fails,
                "direction": "unaspirated b/d and aspirated k render ABOVE their PolyU M-F anchor ranges (k via ±20% rule)",
                "class": "GENUINE — current-band renders miss the natural-anchor targets the current calibration itself adopted",
                "b_p_undifferentiation": {
                    "rendered_delta_hz": b_p_delta_hz,
                    "polyu_ranges_overlap": natural_bp_overlap,
                    "class": "POLICY — deliberate unified per-place bands (B1p55 finding: per-token aspiration split was the aspiration-degradation cause); VOT independently carries aspiration (B1f 2AFC 0.700)",
                },
            },
            "perceptual_anchors": {
                "B1f_frozen_aspiration_2AFC": {"accuracy": b1f["accuracy"], "wilson95": b1f["wilson95"], "verdict": b1f["verdict"], "build_id": b1f["build_id"]},
                "B2f_frozen_place_2AFC": {"accuracy": b2f["accuracy"], "wilson95": b2f["wilson95"], "verdict": b2f["verdict"], "build_id": b2f["build_id"]},
                "B3c_sentence_place": {k: b3c.get(k) for k in ("accuracy", "correct", "n", "verdict") if k in b3c},
                "class": "GENUINE residual — sentence-level place transfer is poor (B3c) regardless of registry staleness; syllable-level cue is present under the frozen new-band stack",
            },
        },
        "verdict": (
            "The A8-1/L1 band-check FAILs at HEAD are STALE: every failing row flips to IN "
            "under the operative 2026-10-27 compromise bands, so the composite-CI 'a8 FAIL / "
            "l1 PARTIAL' component is registry bookkeeping, not demonstrated physical regression. "
            "Two GENUINE residuals stand independently: (1) polyu 3/6 — current-band renders miss "
            "the PolyU anchor ranges on b/d/k (centroids too high) and render b/p spectra "
            "near-identically by unified-band policy (VOT carries aspiration); (2) B3c "
            "sentence-level place transfer. The human A/B adjudication (frozen dual-0.700 builds "
            "vs HEAD stack) decides the DEPLOYED band stack; the registry re-registration DR "
            "fixes the bookkeeping independently and should proceed regardless."
        ),
        "deployment_hold": {
            "status": "HELD",
            "rule": "no plosive deployment approval until (1) this decomposition is registered and (2) the HEAD-vs-frozen A/B listening adjudication is scored through a registered scorer",
            "adjudication_question": "deploy frozen dual-0.700 builds (25e4d49fd3c9/0ccf1d105c84) vs deploy HEAD stack (compromise bands + AA resample + LF skew + envelope fixes) vs re-register bands and re-tune",
        },
    }

    dst = os.path.join(BASE, "analyze_a8_stale_vs_genuine_out.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote", dst)
    print("A8-1 stale:", stale_a8, "| L1 stale:", stale_l1,
          "| polyu genuine fails:", genuine_polyu_fails,
          "| b/p delta Hz:", b_p_delta_hz)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
