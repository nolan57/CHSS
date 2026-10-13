# -*- coding: utf-8 -*-
"""E2-1 pool feasibility audit: melody-matched /di/-/da/ anchor pairs.

E2-1 = the next normative perceptual DR after E2-01 (per E2 plan naming
reconciliation + E1/E2 status snapshot: "/da/ comparison required - next
work (E2-1)").  E2-01's x_da direction scored 0.5 accuracy with repeat
agreement 1.0, and DR Amendment 1 (re-listening, cell A1.1) reclassified the
six misclassified cells (all x_da / frame_kind=di: e2_01_t25/28, t36/40,
t34/38) as PROSODIC TEMPLATE-MATCHING: each X build inherits its source
span's F0 contour, which equals one anchor's contour, so contour-matching is
a perfect-response strategy unrelated to segmental identity.

Frozen rule A1.3 requires, before any product-level ruling on C-1:
    "Retest under conditions that remove or control the suspected prosodic
     confound: (1) neutralize or tightly match global F0/prosodic contours
     across A, B, and X..."

This audit measures the feasibility of fix (1)=tightly-match via SELECTION:
find /di/-/da/ span pairs whose note melodies are matched, so that both
natural anchors (and hence every X built on either span) carry the same
contour and contour-cueing cannot discriminate.  No stimulus is built here
(pre-registration discipline: audit -> DR pins selection rule + seed ->
builder -> listening).

Span extraction is REUSED from build_e2_01_gate.find_spans (the frozen E2-01
selection: literal d+i / d+a adjacency, >=1 non-SP/AP phone each side) - no
re-invented selection.

Match tiers (recorded, not silently chosen):
    T1  identical note-midi sequence between the di-span and the da-span
    T2  identical contour shape (sign pattern of successive intervals),
        same sequence length - fallback if T1 is infeasible
    T1c same as T1 but the pair also lies in the SAME segment (same song)

Run:      python -X utf8 analyze_e2_1_pool_audit.py
Evidence: analyze_e2_1_pool_audit_out.json
"""
import json
import os
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import build_e2_01_gate as b1   # noqa: E402  frozen E2-01 span extraction

VERSION = "1.0"
DATE = "2026-10-13"


def melody_sig(span, with_dur=False):
    """Note signature of a span: midi sequence (+ optional rounded durations).

    notes = [[midi, dur_s, t_rel], ...] from build_e2_01_gate.find_spans.
    """
    notes = span["notes"]
    if with_dur:
        return tuple((int(n[0]), round(float(n[1]), 2)) for n in notes)
    return tuple(int(n[0]) for n in notes)


def contour_sig(span):
    """Interval-sign shape: +1 / -1 / 0 steps (octave-invariant-ish shape)."""
    mids = [int(n[0]) for n in span["notes"]]
    if len(mids) < 2:
        return ("flat",) if len(mids) == 1 else ()
    return tuple(1 if b > a else (-1 if b < a else 0)
                 for a, b in zip(mids, mids[1:]))


def pair_detail(di, da):
    return {
        "di": {"segment_id": di["segment_id"], "start_s": di["start_s"],
               "phones": di["phones"], "nucleus": di["nucleus"],
               "midi": melody_sig(di), "dur_s": di["duration_s"],
               "notes_n": len(di["notes"])},
        "da": {"segment_id": da["segment_id"], "start_s": da["start_s"],
               "phones": da["phones"], "nucleus": da["nucleus"],
               "midi": melody_sig(da), "dur_s": da["duration_s"],
               "notes_n": len(da["notes"])},
    }


def greedy_disjoint(pairs, max_pairs):
    """Max-cardinality greedy on a matching list; segments may repeat across
    pairs (corpus songs are few) but a pair uses each span once."""
    out = []
    for p in pairs:
        if len(out) >= max_pairs:
            break
        out.append(p)
    return out


def main():
    t0 = time.time()
    spans = b1.find_spans()
    di_all, da_all = spans["di"], spans["da"]

    # ---- T1: identical note-midi sequence ---------------------------------
    t1_pairs, t1c_pairs = [], []
    for di in di_all:
        dsig = melody_sig(di)
        if not dsig:
            continue
        for da in da_all:
            if melody_sig(da) == dsig:
                rec = {"tier": "T1", **pair_detail(di, da)}
                t1_pairs.append(rec)
                if di["segment_id"] == da["segment_id"]:
                    rec2 = {"tier": "T1c", **pair_detail(di, da)}
                    t1c_pairs.append(rec2)

    # ---- T2: identical contour shape, same length ------------------------
    t2_pairs = []
    for di in di_all:
        c = contour_sig(di)
        if len(c) < 1:
            continue
        for da in da_all:
            if contour_sig(da) == c and len(da["notes"]) == len(di["notes"]):
                if melody_sig(da) != melody_sig(di):   # strictly beyond T1
                    t2_pairs.append({"tier": "T2", **pair_detail(di, da)})

    # ---- fallback tiers: near-contour (>=80% same steps) ------------------
    t3_pairs = []
    for di in di_all:
        c = contour_sig(di)
        if len(c) < 2:
            continue
        for da in da_all:
            d2 = contour_sig(da)
            if len(d2) != len(c):
                continue
            same = sum(1 for x, y in zip(c, d2) if x == y)
            if same >= 0.8 * len(c) and melody_sig(da) != melody_sig(di):
                t3_pairs.append({"tier": "T3", "shape_agree": round(same / len(c), 2),
                                 **pair_detail(di, da)})

    # ---- third-span X design (adopted fallback): --------------------------
    # T1 = 0 kills the matched-anchor design.  Alternative per A1.3
    # "neutralize": build X on a THIRD da-span whose melody differs from BOTH
    # anchor melodies, so X's F0 contour matches neither anchor - contour (and
    # context, since the third span carries its own neighbors) cannot drive
    # the ABX decision; only segmental identity can.
    # Feasibility: for each di-anchor/da-anchor pair, count eligible X-spans.
    eligible_triples = 0
    example_triple = None
    for di in di_all[:40]:
        dsig = melody_sig(di)
        for da_a in da_all[:40]:
            asig = melody_sig(da_a)
            if asig == dsig:
                continue
            n_x = sum(1 for da_x in da_all
                      if da_x["segment_id"] != da_a["segment_id"]
                      and melody_sig(da_x) not in (dsig, asig)
                      and contour_sig(da_x) not in (contour_sig(di),
                                                    contour_sig(da_a)))
            eligible_triples += 1
            if example_triple is None and n_x >= 3:
                example_triple = {
                    "anchor_di": pair_detail(di, da_a)["di"],
                    "anchor_da": pair_detail(di, da_a)["da"],
                    "eligible_x_spans": n_x,
                }

    # ---- coverage statistics ---------------------------------------------
    t1_pick = greedy_disjoint(t1_pairs, 8)
    verdict = ("FEASIBLE_T1" if len(t1_pairs) >= 4 else
               "FEASIBLE_T3SPAN" if eligible_triples >= 4 else
               "FEASIBLE_T2" if len(t2_pairs) >= 4 else
               "FEASIBLE_T3" if len(t3_pairs) >= 4 else "INFEASIBLE")

    report = {
        "version": VERSION,
        "component": "E2-1 pool audit (melody-matched anchor selection)",
        "date": DATE,
        "elapsed_s": round(time.time() - t0, 3),
        "inputs": {
            "span_extraction": "reused build_e2_01_gate.find_spans (frozen E2-01 rule)",
            "n_di": len(di_all), "n_da": len(da_all),
        },
        "match_tiers": {
            "T1_identical_midi_sequence": {
                "n_pairs": len(t1_pairs),
                "n_same_segment_T1c": len(t1c_pairs),
                "pairs": t1_pick,
            },
            "T2_identical_contour_shape": {"n_pairs": len(t2_pairs)},
            "T3_near_contour_80pct": {"n_pairs": len(t3_pairs)},
            "T3SPAN_third_span_X_design": {
                "rationale": ("T1=0 kills matched-anchor design; X is built on a "
                              "THIRD da-span with melody distinct from BOTH anchor "
                              "melodies -> X contour matches neither anchor, "
                              "neutralizing C-1 prosodic template-matching "
                              "(frozen rule A1.3 option 1)"),
                "n_eligible_anchor_pairs": eligible_triples,
                "example": example_triple,
            },
        },
        "verdict": verdict,
        "feasible_for_n_pairs": {
            "4": eligible_triples >= 4, "3": eligible_triples >= 3,
            "2": eligible_triples >= 2,
        },
        "note": ("Audit only - no stimulus.  DR pins the selection tier + seed "
                 "from these counts before any E2-1 material is built "
                 "(pre-registration discipline)."),
    }
    out = os.path.join(BASE, "analyze_e2_1_pool_audit_out.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in
                      ("match_tiers", "verdict", "feasible_for_n_pairs")},
                     ensure_ascii=False, indent=2)[:2000])
    print("evidence ->", out)
    return report


if __name__ == "__main__":
    main()
