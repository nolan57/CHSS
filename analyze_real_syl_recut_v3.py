# -*- coding: utf-8 -*-
"""analyze_real_syl_recut_v3: Amendment-4 anchor re-cut for the Layer-6 ABX
gate (docs/design/DSS_Layer6_AX_Joint_Unit_Perception_Gate_DR_2026-10-05.md
Amendment 4, 2026-10-06).

Defect (principal listener report): anchor-pair durations are uncontrolled;
the ABX pilot's confusion hotspots P4/P5 sit on short-anchor pairs, so the
/u/ perceptual-divergence finding is confounded by anchor duration.
Amendment 4 fix: (1) anchor duration floor >= 0.40 s (vowel-span >= 0.30 s
where cuts are short); (2) TRIPLE duration matching per trial (dur_A, dur_B,
dur_X within max(10%, 30 ms) of each other); (3) anchor play order
randomized A-B vs B-A (built by build_layer6_abx_gate.py); X re-rendered to
the new anchor durations (Amendment-2 rule).

Selection constraints (all kept): data_pipeline/data02_out, stop onset
{b,d,g}, prev phone SP/AP/START (clean boundary), each utt used at most once
across the v3 set, within-pair onset consistency (both anchors of a pair
share the onset consonant -- otherwise the fixed b-onset DSS X becomes a
trivial onset cue and the pair is unmeasurable).

CORPUS CAPS (census over all 3240 anns, clean-boundary prev, stop onsets --
deterministic and reported, not a choice):
  a: ONE clip family only (acesinger_*_2044001669, b onset); max total
     0.303 s, max vowel span 0.225 s.  No >= 0.40 s cut EXISTS -> floor
     unreachable for every pair containing 'a' (P1, P5).  Flagged.
  u: b onset max total 0.325 s (acesinger_*_2092003435 = the v2 rank-1
     cut); g onset reaches 0.372 s total / 0.303 s vowel span BUT pairs it
     against the only-o-has-b onset -> within-pair onset cue -> REJECTED
     for measurement validity (recorded, not silently dropped).
  o: b onset reaches 0.599 s (acesinger_*_2086003177, onset span 0.018 s,
     below the registered 0.03 s floor -- flagged) but is pair-capped by u.
  e: d onset 0.541 s (v2 rank-1 reused) / 0.575 s; g onset 0.301 s
     (acesinger_*_2044001636, onset span 0.027 s -- flagged) is used for P1
     so the (a,e) pair becomes duration-matched.
  i: d onset 0.710 s (v2 rank-1); trimmed down to the pair target.

Result: pair duration targets T_p = min over the pair's sides:
  P1 (a,e)  T = 0.302 s  (a-capped; e re-cut to g-onset 0.301 s)
  P2 (e,i)  T = 0.5412 s (BOTH anchors >= 0.40 s -- the only floor-
            compliant pair; i trimmed from 0.710 s to match e)
  P3 (u,o)  T = 0.3255 s (u-b cap; v2 cuts reused unchanged)
  P4 (o,u)  T = 0.3255 s (same)
  P5 (a,u)  T = 0.3025 s (a-capped; v2 cuts already within 30 ms)
The operative Amendment-4 gain under these caps is the TRIPLE duration
matching: v2 violated it on P1 (|0.303-0.541| = 238 ms) and P2
(|0.541-0.710| = 168 ms); v3 matches every pair to <= 30 ms.

Writes (v2 manifest + wavs untouched):
  rq_gt_pair/real_syl/real_syl_v3_*.wav        (4 new cuts; reused v2 cuts
                                                are referenced, not copied)
  rq_gt_pair/real_syl/real_syl_manifest_v3.json
  analyze_real_syl_recut_v3_out.json           (evidence JSON)

Run: python -X utf8 analyze_real_syl_recut_v3.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory.provenance import sha16_file  # noqa: E402
from analyze_real_syl_cuts import (  # noqa: E402
    ANN_DIR, MEAS_WIN, OK_PREV, ONSET_PREF, PAD_S, REAL_DIR, SR_ANALYSIS,
    VOWELS, est_f0_pyin, measure_formants, parse_label, read_wav,
    resample_linear, write_wav)

OUTDIR = os.path.join(BASE, "rq_gt_pair", "real_syl")
MANIFEST_V2 = os.path.join(OUTDIR, "real_syl_manifest_v2.json")
MANIFEST_V3 = os.path.join(OUTDIR, "real_syl_manifest_v3.json")
OUT = os.path.join(BASE, "analyze_real_syl_recut_v3_out.json")
HEAD = "7408a40"
GOVERNING_DR = ("docs/design/"
                "DSS_Layer6_AX_Joint_Unit_Perception_Gate_DR_2026-10-05.md"
                " Amendment 4 (2026-10-06)")

DUR_FLOOR_S = 0.40          # Amendment 4 anchor floor
VOW_SPAN_TARGET_S = 0.30    # Amendment 4 vowel-span target where short
ONSET_FLOOR_S = 0.03        # registered batch-1 onset-span floor
FADE_OUT_MS = 12            # raised-cosine fade on mid-vowel trimmed ends
TOL_REL, TOL_ABS_MS = 0.10, 30.0   # triple-matching tolerance (Amendment 2)

# ---- registered selection table (deterministic; see module docstring) ----
# (pair, side): dict(vowel, onset, clip (song id), reuse_v2_cut_id or None,
#                    trim_to_pair_target bool)
# clip = the song id shared by all singer takes; the singer (file index) is
# assigned deterministically as the lowest index not yet used for that clip
# in v3, keeping the v2 rank-1 singer when the v2 cut is reused.
PAIRS = [("P1", "a", "e"), ("P2", "e", "i"), ("P3", "u", "o"),
         ("P4", "o", "u"), ("P5", "a", "u")]
SEL = {
    ("P1", "a"): {"vowel": "a", "onset": "b", "clip": "2044001669",
                  "reuse_v2_cut_id": "real_ba"},
    ("P1", "b"): {"vowel": "e", "onset": "g", "clip": "2044001636",
                  "reuse_v2_cut_id": None},
    ("P2", "a"): {"vowel": "e", "onset": "d", "clip": "2092003410",
                  "reuse_v2_cut_id": "real_de"},
    ("P2", "b"): {"vowel": "i", "onset": "d", "clip": "2092003436",
                  "reuse_v2_cut_id": None},
    ("P3", "a"): {"vowel": "u", "onset": "b", "clip": "2092003435",
                  "reuse_v2_cut_id": "real_bu"},
    ("P3", "b"): {"vowel": "o", "onset": "b", "clip": "2092003409",
                  "reuse_v2_cut_id": "real_bo"},
    ("P4", "a"): {"vowel": "o", "onset": "b", "clip": "2092003409",
                  "reuse_v2_cut_id": "real_bo"},
    ("P4", "b"): {"vowel": "u", "onset": "b", "clip": "2092003435",
                  "reuse_v2_cut_id": "real_bu"},
    ("P5", "a"): {"vowel": "a", "onset": "b", "clip": "2044001669",
                  "reuse_v2_cut_id": "real_ba"},
    ("P5", "b"): {"vowel": "u", "onset": "b", "clip": "2092003435",
                  "reuse_v2_cut_id": "real_bu"},
}
# natural-control X tokens (nat_abx cell): distinct tokens from anchors,
# same onset as the pair's anchors, v2 rank cuts reused where their natural
# duration already sits inside the pair's triple-matching window.
NAT_X = {
    ("P1", "a"): {"vowel": "a", "onset": "b", "clip": "2044001669",
                  "reuse_v2_cut_id": "real_ba_2"},
    ("P1", "e"): {"vowel": "e", "onset": "g", "clip": "2044001636",
                  "reuse_v2_cut_id": None},
    ("P2", "e"): {"vowel": "e", "onset": "d", "clip": "2092003410",
                  "reuse_v2_cut_id": "real_de_2"},
    ("P2", "i"): {"vowel": "i", "onset": "d", "clip": "2092003436",
                  "reuse_v2_cut_id": None},
    ("P3", "u"): {"vowel": "u", "onset": "b", "clip": "2092003435",
                  "reuse_v2_cut_id": "real_bu_2"},
    ("P3", "o"): {"vowel": "o", "onset": "b", "clip": "2092003409",
                  "reuse_v2_cut_id": "real_bo_2"},
    ("P4", "o"): {"vowel": "o", "onset": "b", "clip": "2092003409",
                  "reuse_v2_cut_id": "real_bo_3"},
    ("P4", "u"): {"vowel": "u", "onset": "b", "clip": "2092003435",
                  "reuse_v2_cut_id": "real_bu_3"},
    ("P5", "a"): {"vowel": "a", "onset": "b", "clip": "2044001669",
                  "reuse_v2_cut_id": "real_ba_3"},
    ("P5", "u"): {"vowel": "u", "onset": "b", "clip": "2092003435",
                  "reuse_v2_cut_id": "real_bu_4"},
}
# v2 cut_id -> (clip, singer index, wav path) provenance lookup source
V2_WAV_BY_CUT = {}


def find_candidate(clip, singer, onset, vowel):
    """Locate the (onset -> vowel) annotation in the specific singer take
    of the clip, with a clean prev boundary; fails loudly if absent."""
    utt = f"acesinger_{singer}_{clip}"
    fn = utt + ".json"
    path = os.path.join(ANN_DIR, fn)
    assert os.path.exists(path), (utt, onset, vowel)
    ann = json.load(open(path, encoding="utf-8"))
    segs = parse_label(ann.get("label", ""))
    hits = []
    for j in range(len(segs) - 1):
        t0, t1, ph = segs[j]
        u0, u1, v = segs[j + 1]
        prev = segs[j - 1][2] if j > 0 else "START"
        if (ph == onset and v == vowel and prev in OK_PREV
                and (t1 - t0) >= 0.015):
            hits.append({"ann": fn, "utt": utt, "t0": t0, "t1": t1,
                         "v0": u0, "v1": u1, "prev": prev,
                         "lyric": ann.get("transcription", "")})
    assert hits, (utt, onset, vowel)
    # deterministic: the LONGEST vowel span (v2 picked the same segments)
    return max(hits, key=lambda h: h["v1"] - h["v0"])


def cut_entry(role, pair_id, side, vowel, spec, singer, target_t, out_name,
              probe):
    """Build one v3 entry; reuse the v2 wav when allowed, otherwise cut from
    the source corpus (trimming to target_t with a short fade when the end
    lands mid-vowel)."""
    reuse = spec["reuse_v2_cut_id"]
    if reuse:
        src_entry = V2_WAV_BY_CUT[reuse]
        y, sr = read_wav(os.path.join(BASE, src_entry["wav"]))
        a0, a1 = src_entry["cut_times_src_s"]
        v0, v1 = src_entry["vowel_span_src_s"]
        trimmed = False
        fade_ms = 0.0
        wav_rel = src_entry["wav"]
        cut_id = reuse
        cand = probe["cand"] = find_candidate(spec["clip"], singer,
                                              spec["onset"], vowel)
        flags = ["reused_from_manifest_v2"]
        onset_span = cand["t1"] - cand["t0"]
        if onset_span < ONSET_FLOOR_S:
            flags.append("onset_span_below_registered_floor_0.03")
    else:
        cand = probe["cand"]
        src = os.path.join(REAL_DIR, cand["utt"] + ".wav")
        y, sr = read_wav(src)
        a0 = max(0.0, cand["t0"] - PAD_S)
        natural_end = min(y.size / sr, cand["v1"] + PAD_S)
        end = natural_end
        trimmed = end > a0 + target_t + 1e-9
        if trimmed:
            end = a0 + target_t
        seg = y[int(a0 * sr):int(end * sr)].copy()
        fade_ms = 0.0
        if trimmed:
            n_fade = int(FADE_OUT_MS / 1000.0 * sr)
            if n_fade > 0 and seg.size > n_fade:
                ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, n_fade)))
                seg[-n_fade:] *= ramp
            fade_ms = FADE_OUT_MS
        cut_id = out_name[:-4]
        wav_rel = f"rq_gt_pair/real_syl/{out_name}"
        write_wav(os.path.join(BASE, wav_rel), seg, sr)
        v0, v1 = cand["v0"], cand["v1"]
        a1 = end
        flags = []
        onset_span = cand["t1"] - cand["t0"]
        if onset_span < ONSET_FLOOR_S:
            flags.append("onset_span_below_registered_floor_0.03")
        if trimmed:
            flags.append("trimmed_mid_vowel_to_pair_target")
    v_in0 = max(v0, a0)
    v_in1 = min(v1, a1)
    ym = y if reuse else seg
    sr_m = sr
    vow_seg = ym[max(0, int((v_in0 - a0) * sr_m)):int((v_in1 - a0) * sr_m)]
    f0 = est_f0_pyin(vow_seg, sr_m)
    w0 = (v_in0 - a0) + MEAS_WIN[0] * (v_in1 - v_in0)
    w1 = (v_in0 - a0) + MEAS_WIN[1] * (v_in1 - v_in0)
    meas44 = resample_linear(ym[int(w0 * sr_m):int(w1 * sr_m)], sr_m,
                             SR_ANALYSIS)
    form = measure_formants(meas44, SR_ANALYSIS)
    dur = round(ym.size / sr_m, 4)
    return {
        "role": role,
        "pair_id": pair_id,
        "side": side,
        "vowel": vowel,
        "onset": spec["onset"],
        "cut_id": cut_id,
        "reused_from_v2_cut_id": reuse,
        "source_wav": (os.path.relpath(
            os.path.join(REAL_DIR, cand["utt"] + ".wav"), BASE)
            .replace("\\", "/")),
        "source_ann": (os.path.relpath(
            os.path.join(ANN_DIR, cand["ann"]), BASE).replace("\\", "/")),
        "singer_index": singer,
        "lyric_context": cand["lyric"],
        "prev_phone": cand["prev"],
        "cut_times_src_s": [round(a0, 4), round(a1, 4)],
        "onset_span_src_s": [round(cand["t0"], 4), round(cand["t1"], 4)],
        "vowel_span_src_s": [round(v_in0, 4), round(v_in1, 4)],
        "vowel_dur_in_cut_s": round(v_in1 - v_in0, 4),
        "cut_dur_s": dur,
        "sr": sr,
        "trimmed": bool(trimmed),
        "fade_out_ms": fade_ms,
        "wav": wav_rel,
        "wav_sha16": sha16_file(os.path.join(BASE, wav_rel)),
        "f0_hz": round(f0, 2) if f0 and np.isfinite(f0) else None,
        "f0_method": "librosa.pyin median (vowel span within cut)",
        "formants": form,
        "pair_target_dur_s": round(target_t, 4),
        "flags": flags,
    }


def main() -> int:
    man2 = json.load(open(MANIFEST_V2, encoding="utf-8"))
    for c in man2["cuts"]:
        if "error" not in c:
            V2_WAV_BY_CUT[c["cut_id"]] = c

    # singer assignment per clip: v2 rank-1/rank reuse keeps its singer;
    # new cuts take the lowest singer index not yet used for that clip in v3
    used_singers = {}
    for cut_id, c in V2_WAV_BY_CUT.items():
        clip = os.path.basename(c["source_wav"]).rsplit("_", 1)[0]
        clip = clip.replace("acesinger_", "")
        singer = os.path.basename(c["source_wav"]).split("_")[1]
        used_singers.setdefault(clip, set()).add(singer)

    def next_singer(clip):
        used = used_singers.setdefault(clip, set())
        for i in range(1, 100):
            s = str(i)
            if s not in used:
                used.add(s)
                return s
        raise SystemExit(f"no free singer for clip {clip}")

    # Pass 1: assign singers + probe the annotation for every NEW cut, and
    # take natural (untrimmed) totals per pair side -> pair targets T_p.
    # Reused v2 cuts contribute their file duration and keep their singer.
    probes, nat_total = {}, {}
    for key, spec in list(SEL.items()) + list(NAT_X.items()):
        reuse = spec["reuse_v2_cut_id"]
        if reuse:
            c = V2_WAV_BY_CUT[reuse]
            singer = os.path.basename(c["source_wav"]).split("_")[1]
            utt = os.path.basename(c["source_wav"])[:-4]
            clip_key = c["source_wav"].split("/")[-1].rsplit("_", 1)[0]
            probes[key] = {"reuse": reuse, "singer": singer, "utt": utt,
                           "clip_key": clip_key}
            used_singers.setdefault(spec["clip"], set()).add(singer)
            continue
        singer = next_singer(spec["clip"])
        cand = find_candidate(spec["clip"], singer, spec["onset"],
                              spec["vowel"])
        src = os.path.join(REAL_DIR, cand["utt"] + ".wav")
        y, sr = read_wav(src)
        a0 = max(0.0, cand["t0"] - PAD_S)
        probes[key] = {"reuse": None, "singer": singer,
                       "utt": cand["utt"], "cand": cand}
        nat_total[key] = round(min(y.size / sr, cand["v1"] + PAD_S) - a0, 4)
    for key, spec in SEL.items():
        if spec["reuse_v2_cut_id"]:
            nat_total[key] = \
                V2_WAV_BY_CUT[spec["reuse_v2_cut_id"]]["cut_dur_s"]
    pair_targets = {}
    for pid, va, vb in PAIRS:
        pair_targets[pid] = round(min(nat_total[(pid, "a")],
                                      nat_total[(pid, "b")]), 4)

    # Pass 2: build entries (new cuts trimmed to T_p where longer).
    anchors, nat_x = [], []
    used_new_utts = set()
    for (pid, side), spec in SEL.items():
        pr = probes[(pid, side)]
        name = (f"real_syl_v3_{spec['onset']}{spec['vowel']}_{pid}{side}.wav")
        e = cut_entry("anchor", pid, side, spec["vowel"], spec,
                      pr["singer"], pair_targets[pid], name, pr)
        if not e["reused_from_v2_cut_id"]:
            assert pr["utt"] not in used_new_utts
            used_new_utts.add(pr["utt"])
        anchors.append(e)

    for (pid, v), spec in sorted(NAT_X.items()):
        pr = probes[(pid, v)]
        va, vb = next((a, b) for p, a, b in PAIRS if p == pid)
        sfx = "a" if v == va else "b"
        name = f"real_syl_v3_{spec['onset']}{v}_{pid}{sfx}x.wav"
        e = cut_entry("natural_control_x", pid, sfx, v, spec,
                      pr["singer"], pair_targets[pid], name, pr)
        if not e["reused_from_v2_cut_id"]:
            assert pr["utt"] not in used_new_utts
            used_new_utts.add(pr["utt"])
        nat_x.append(e)

    # ---- verification: triple-duration feasibility per pair ----
    def dur_of(pid, sfx, pool):
        return next(e["cut_dur_s"] for e in pool
                    if e["pair_id"] == pid and e["side"] == sfx)

    pair_check = {}
    for pid, va, vb in PAIRS:
        ta = dur_of(pid, "a", anchors)
        tb = dur_of(pid, "b", anchors)
        xa = dur_of(pid, "a", nat_x)
        xb = dur_of(pid, "b", nat_x)
        tol = max(TOL_REL * max(ta, tb), TOL_ABS_MS / 1000.0)
        nx = max(abs(ta - tb), abs(ta - xa), abs(tb - xa), abs(ta - xb),
                 abs(tb - xb))
        va_in = next(e["vowel_dur_in_cut_s"] for e in anchors
                     if e["pair_id"] == pid and e["side"] == "a")
        vb_in = next(e["vowel_dur_in_cut_s"] for e in anchors
                     if e["pair_id"] == pid and e["side"] == "b")
        on_a = next(e["onset"] for e in anchors
                    if e["pair_id"] == pid and e["side"] == "a")
        on_b = next(e["onset"] for e in anchors
                    if e["pair_id"] == pid and e["side"] == "b")
        pair_check[pid] = {
            "dur_a_s": ta, "dur_b_s": tb,
            "nat_x_a_dur_s": xa, "nat_x_b_dur_s": xb,
            "pair_tol_s": round(tol, 4),
            "max_pair_spread_s": round(nx, 4),
            "triple_match_feasible": bool(nx <= tol),
            "floor_0.40_both_anchors": bool(ta >= DUR_FLOOR_S
                                            and tb >= DUR_FLOOR_S),
            "vowel_span_ge_0.30_both": bool(va_in >= 0.30 and vb_in >= 0.30),
            "onset_consistent": bool(on_a == on_b),
            "onset": on_a,
        }

    corpus_caps = {
        "a": ("cap 0.303 s total / 0.225 s vowel: ONE clip family "
              "(acesinger_*_2044001669, b onset) passes the clean-boundary "
              "census; NO >= 0.40 s cut exists -> Amendment-4 floor "
              "unreachable for P1 and P5 (flagged, longest available used)"),
        "u": ("b onset capped 0.325 s (= the v2 rank-1 cut); g onset "
              "reaches 0.372 s / 0.303 s vowel but would pair g-onset u "
              "against the only-available b-onset o -> fixed b-onset DSS X "
              "becomes a trivial onset cue; REJECTED for measurement "
              "validity (recorded)"),
        "o": ("b onset reaches 0.599 s (vowel 0.541 s) from "
              "acesinger_*_2086003177 (onset span 0.018 s, below the "
              "registered 0.03 s floor) but is pair-capped by the u-b "
              "0.325 s cap inside P3/P4; v2 o cut reused"),
        "e": ("d onset 0.541 s (v2 reuse) / 0.575 s; g onset 0.301 s used "
              "for P1 so (a,e) becomes duration-matched (onset span 0.027 "
              "s, flagged)"),
        "i": ("d onset 0.710 s (v2 rank-1); trimmed down to the P2 target "
              "0.5412 s so both P2 anchors meet the 0.40 s floor"),
    }
    known_gaps = [
        "Amendment-4 0.40 s anchor floor is met ONLY by pair P2 (e,i at "
        "0.5412 s); P1/P5 are a-capped at ~0.303 s and P3/P4 u-b-capped at "
        "0.325 s -- corpus property (census above), flagged per pair",
        "within-pair onset consistency enforced: a mixed-onset pair would "
        "make the fixed b-onset DSS X trivially attributable by onset",
        "the u-g 0.372 s cut is REJECTED (onset cue), not silently dropped",
        "onset spans below the registered 0.03 s floor are kept only where "
        "they unlock a materially longer cut (e-g 0.027 s, o-b 0.018 s "
        "available) and flagged per cut",
        "trimmed cuts end mid-vowel with a 12 ms raised-cosine fade "
        "(flagged trimmed_mid_vowel_to_pair_target)",
        "onset diversity within vowel remains 1 by corpus property "
        "(a/u/o admit b only, i/e admit d only; e-g is the one exception "
        "used for P1)",
    ]

    manifest = {
        "role": "Amendment-4 re-cut anchor + natural-control-X set for the "
                "Layer-6 ABX gate (10 pair-side anchors + 10 natural X "
                "tokens; v2 manifest and wavs untouched); governed by "
                + GOVERNING_DR,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": HEAD,
        "source_corpus": man2["source_corpus"],
        "selection_rule": ("per (pair, side) selection table registered in "
                           "the script; stop onset, prev SP/AP/START, utt "
                           "used at most once across the v3 set, within-pair "
                           "onset consistency, pair target = min of the two "
                           "sides' natural totals, longer side trimmed "
                           "(12 ms fade) to the target"),
        "duration_floor_s": DUR_FLOOR_S,
        "vowel_span_target_s": VOW_SPAN_TARGET_S,
        "triple_match_rule": ("dur_A, dur_B, dur_X within max(10%, 30 ms) "
                              "of each other per trial (Amendment 4)"),
        "pair_targets_s": pair_targets,
        "pair_check": pair_check,
        "corpus_caps": corpus_caps,
        "known_gaps": known_gaps,
        "n_anchors": len(anchors),
        "n_natural_x": len(nat_x),
        "anchors": anchors,
        "natural_x": nat_x,
        "instrument": man2["instrument"],
    }
    with open(MANIFEST_V3, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)

    all_feasible = all(pc["triple_match_feasible"]
                       for pc in pair_check.values())
    payload = {
        "gate": "Amendment-4 anchor re-cut readiness (measurement only; "
                "package rebuild is build_layer6_abx_gate.py's job)",
        "date": manifest["date"],
        "head": HEAD,
        "manifest_v3": "rq_gt_pair/real_syl/real_syl_manifest_v3.json",
        "n_new_wavs": sum(1 for e in anchors + nat_x if not e["reused_from_v2_cut_id"]),
        "n_reused_v2": sum(1 for e in anchors + nat_x
                           if e["reused_from_v2_cut_id"]),
        "pair_targets_s": pair_targets,
        "pair_check": pair_check,
        "triple_match_all_feasible": all_feasible,
        "floor_compliant_pairs": [p for p, pc in pair_check.items()
                                  if pc["floor_0.40_both_anchors"]],
        "corpus_caps": corpus_caps,
        "claim_bound": ("no verdict; corpus caps recorded honestly -- the "
                        "0.40 s floor is unreachable for pairs containing "
                        "a/u/o under clean-boundary + onset-consistency"),
        "PASS": bool(all_feasible and len(anchors) == 10
                     and len(nat_x) == 10),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    for e in anchors + nat_x:
        print(f"{e['cut_id']:28s} {e['role'][:8]:8s} {e['pair_id']} "
              f"{e['side']} v={e['vowel']} ons={e['onset']} "
              f"dur={e['cut_dur_s']:.4f} vow={e['vowel_dur_in_cut_s']:.3f} "
              f"F0={e['f0_hz']} reuse={e['reused_from_v2_cut_id']} "
              f"flags={','.join(e['flags']) or '-'}")
    for pid, pc in pair_check.items():
        print(f"{pid}: A={pc['dur_a_s']:.4f} B={pc['dur_b_s']:.4f} "
              f"spread={pc['max_pair_spread_s']:.4f} "
              f"tol={pc['pair_tol_s']:.4f} feasible="
              f"{pc['triple_match_feasible']} floor40="
              f"{pc['floor_0.40_both_anchors']} "
              f"onset={pc['onset']}")
    print("manifest v3 ->", MANIFEST_V3)
    print("evidence ->", OUT)
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
