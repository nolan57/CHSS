# -*- coding: utf-8 -*-
"""build_layer6_abx_gate: LAYER-6 ABX ANCHORED IDENTIFICATION package.

Amendment 3 (2026-10-06) of
docs/design/DSS_Layer6_AX_Joint_Unit_Perception_Gate_DR_2026-10-05.md:
the Layer-6 primary measurement object formally changes from
"cross-source same/different (AX)" to "ABX anchored identification" --
joint pronunciation unit identity identification.

Registered conclusions encoded (head 856c2d7):
  * Amendment 2 VALIDATED (duration mismatch was a real term; DSS
    canonical same-acceptance natF0 1.0 / 385 0.9 / 120 1.0,
    non-inferior all three cells).
  * AX assay INVALID/INSENSITIVE as primary criterion (timbre
    saturation: 49/50 DSS-origin trials answered 'same'; degraded 0/10
    AND foil 0/10 rejection).
  * Identification vs same-different DISSOCIATE for synthetic stimuli
    (字辨 renders-only 5-AFC identified the same vowels 5/5 @120).
  * NO renderer changes (misattribution guard); renderer FROZEN --
    renders use the adopted certified geometry via the PCF-1 carrier.

New primary task (FROZEN): "Given two natural reference joint
pronunciation units A and B, and one DSS executable joint pronunciation
unit X, the listener judges whether X belongs to A or B."  The listener
chooses between two linguistic-identity anchors heard in-trial; immune
to the timbre-same bias.  Theoretical-100% clause carries over: P(
identify target | canonical joint unit) = 1 is theoretical; GO is NOT
"DSS scores 100%" but non-inferiority to the natural control under the
pre-registered criteria + clear outperformance of the known-degraded
condition + no systematic identity confusion.

FROZEN pre-registration (DR Amendment 3, items 1-7):
  Anchor pairs: (a,e) (e,i) (u,o) (o,u) + easy control (a,u); anchors
  = manifest-v2 rank-1 cuts (exact cut recorded in the keys).
  Trials 56 (split at 28):
    dss_abx_natf0 / dss_abx_385 / dss_abx_120  x10 each (L6-A; per pair
        per pitch one X = each of the pair's two identities; side-
        balanced 15/15)
    nat_abx                                    x10 (L6-B; distinct
        tokens from anchors where available; pitch 4/3/3 across
        natF0/385/120; side-balanced 5/5)
    degraded_abx                               x10 (L6-C; 50% a19
        interpolation toward the pre-registered foil of the SOURCE
        vowel; scored against its source vowel; pitch = A-anchor pyin
        F0; duration-matched to A)
    catch                                      x6  (X = literally the A
        or B anchor token)
  Scoring: correct = chose the anchor matching X's true source vowel.
  Statistics: Wilson 95% CI per cell; primary = DSS canonical per pitch
  vs natural control at matched pitch; pass = (DSS-Nat) >= -0.15 AND
  DSS >= 0.70; sensitivity (canonical pooled - degraded pooled) >= 0.20
  else NO_VERDICT_INSENSITIVE; catches >= 5/6 per listener.
  Verdicts: LAYER6_GO / LAYER6_NO_GO /
  REGISTER_RESIDUAL_UNDER_LAYER6 / NO_VERDICT_INSENSITIVE /
  NO_VERDICT_EXECUTION_INVALID.  The 0.8 number appears in NO
  acceptance rule.

Audit conventions: fresh seed (--seed, default 20261006-A3 base
20261016), shuffled order, neutral ids lab_NN / stim_XX.wav, export
name g1c_layer6_abx_answers.json, whole-sheet leak check 0, keys
SEPARATED in rq_gt_pair/layer6_abx_keys/, SS12 listener+ts rule,
split-session markers (Part 1/Part 2 at trial 28).  Duration matching
(Amendment 2 rule carried over): every DSS-origin X matches the
A-anchor's duration within max(10%, 30 ms) via vow_ms extension.

Writes:
  rq_gt_pair/layer6_abx/g1c_layer6_abx.html   (sheet; no keys)
  rq_gt_pair/layer6_abx/stim_XX.wav           (neutral wavs)
  rq_gt_pair/layer6_abx_keys/g1c_layer6_abx_keys.json
  rq_g1c_layer6_abx_ready_out.json            (READY_FOR_HUMAN_LISTENING)

Prior packages are NOT touched.  Run: python -X utf8
build_layer6_abx_gate.py [--seed N]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402
from build_real_syl_expand_package import (  # noqa: E402
    match_rms, pitch_shift_to, read_wav, resample_linear, write_wav)

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "layer6_abx")
KEYS_DIR = os.path.join(GT, "layer6_abx_keys")
MANIFEST = os.path.join(GT, "real_syl", "real_syl_manifest_v2.json")
OUT = os.path.join(BASE, "rq_g1c_layer6_abx_ready_out.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
VOWELS = ["a", "i", "u", "e", "o"]
SR = 44100
RMS_TARGET = 0.10
F0_RATIO_TOL = 0.08

GOVERNING_DR = ("docs/design/"
                "DSS_Layer6_AX_Joint_Unit_Perception_Gate_DR_2026-10-05.md"
                " Amendment 3 (2026-10-06)")
HEAD = "856c2d7"
SEED_DEFAULT = 20261016          # fresh seed per listener session (--seed)

# ---- Amendment 2 duration-matching rule (carried over) ----
DUR_TOL_REL = 0.10
DUR_TOL_ABS_MS = 30.0
CV_CLO_MS, CV_REL_MS, CV_VOT_MS, CV_VOW_MS_BASE = 55.0, 40.0, 20.0, 150.0
CV_FIXED_MS = CV_CLO_MS + CV_REL_MS + CV_VOT_MS   # 115 ms non-vowel
CV_VOW_MS_MIN = 80.0

# ---- FROZEN pre-registration values (DR Amendment 3 items 1-7) ----
FOIL_MAP = {"a": "e", "e": "i", "i": "e", "u": "o", "o": "u"}
ANCHOR_PAIRS = [
    # (pair_id, vowel_a_side, vowel_b_side)
    ("P1", "a", "e"),
    ("P2", "e", "i"),
    ("P3", "u", "o"),
    ("P4", "o", "u"),
    ("P5", "a", "u"),          # easy control pair
]
PITCH_CONDITIONS = ["natf0", "385", "120"]
REGISTERS = {385.0: "385", 120.0: "120"}
# natural-control X tokens: rank per (pair, vowel) -- distinct from the
# rank-1 anchors and from each other where available
NAT_X_RANK = {
    ("P1", "a"): 2, ("P1", "e"): 2,
    ("P2", "e"): 3, ("P2", "i"): 2,
    ("P3", "u"): 2, ("P3", "o"): 2,
    ("P4", "o"): 3, ("P4", "u"): 3,
    ("P5", "a"): 3, ("P5", "u"): 4,
}
# natural-control pitch assignment: 4 natF0 / 3 x 385 / 3 x 120
NAT_X_PITCH = {
    ("P1", "a"): "natf0", ("P1", "e"): "385",
    ("P2", "e"): "120", ("P2", "i"): "natf0",
    ("P3", "u"): "385", ("P3", "o"): "120",
    ("P4", "o"): "natf0", ("P4", "u"): "385",
    ("P5", "a"): "120", ("P5", "u"): "natf0",
}
CATCH_SPEC = [("P1", "a"), ("P1", "b"), ("P2", "a"), ("P3", "a"),
              ("P4", "a"), ("P5", "b")]   # (pair, side): X = that side's
# anchor token itself (6 catches: 5 A-side + 1 B-side)
SPLIT_AT = 28
OPTIONS = ["a", "b"]
NON_INFERIORITY_DELTA = 0.15
ABSOLUTE_FLOOR = 0.70
SENSITIVITY_GAP_MIN = 0.20
CATCH_MIN = 5                     # of 6
REGISTERED_N = 5

CELL_N = {
    "dss_abx_natf0": 10, "dss_abx_385": 10, "dss_abx_120": 10,
    "nat_abx": 10, "degraded_abx": 10, "catch": 6,
}
PRIMARY_ENDPOINT = {
    "role": "PRIMARY endpoint (DR Amendment 3 item 4, FROZEN): DSS "
            "canonical ABX attribution accuracy per pitch condition vs "
            "the natural control at matched pitch, paired within listener",
    "cells": {
        "natf0": {"dss": "dss_abx_natf0", "natural_comparator":
                  "nat_abx pitch=natf0"},
        "385": {"dss": "dss_abx_385", "natural_comparator":
                "nat_abx pitch=385"},
        "120": {"dss": "dss_abx_120", "natural_comparator":
                "nat_abx pitch=120"},
    },
}
DECISION_RULES = {
    "non_inferiority_margin_delta": NON_INFERIORITY_DELTA,
    "absolute_floor": ABSOLUTE_FLOOR,
    "cell_go_rule": ("(DSS_acc - Nat_acc) >= -0.15 AND DSS_acc >= 0.70 "
                     "per pitch condition vs nat_abx at matched pitch; "
                     "pooled point estimates; Wilson 95% CIs reported"),
    "sensitivity_rule": ("(canonical pooled - degraded pooled) >= 0.20 "
                         "else NO_VERDICT_INSENSITIVE"),
    "verdicts": {
        "LAYER6_GO": ("non-inferiority at all three pitch conditions + "
                      "sensitivity line met"),
        "LAYER6_NO_GO": "non-inferiority fails at natF0 or 385",
        "REGISTER_RESIDUAL_UNDER_LAYER6": ("natF0 + 385 pass, only 120 "
                                           "fails"),
        "NO_VERDICT_INSENSITIVE": "sensitivity gap < 0.20",
        "NO_VERDICT_EXECUTION_INVALID": "no valid session",
    },
    "catch_compliance": f">= {CATCH_MIN}/6 per listener else session "
                        "INVALID",
    "registered_n": REGISTERED_N,
    "note_08": "the 0.8 number appears in NO acceptance rule of this gate",
}


def sha16_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()[:16]


def vowel_span_of(c, y):
    v0c = c["vowel_span_src_s"][0] - c["cut_times_src_s"][0]
    v1c = c["vowel_span_src_s"][1] - c["cut_times_src_s"][0]
    return y[max(0, int(v0c * SR)):int(v1c * SR)]


def render_cv(a44_vowel, f0, onsets_b_spec, vow_ms=CV_VOW_MS_BASE):
    """Existing word-example render path (FROZEN) at arbitrary F0."""
    from render_audition_runtime import build_cv_trajectory, render_traj
    traj = build_cv_trajectory(onsets_b_spec,
                               np.asarray(a44_vowel, dtype=np.float64),
                               f0=float(f0), clo_ms=CV_CLO_MS,
                               rel_ms=CV_REL_MS, vot_ms=CV_VOT_MS,
                               vow_ms=float(vow_ms))
    y, buf, _ = render_traj(traj, f0_regime=str(int(round(f0))))
    return y, buf


def render_cv_dur_matched(a44_vowel, f0, onsets_b_spec, a_dur_s):
    """Amendment-2 rule carried over: render with vow_ms extended so the
    total duration matches the A-anchor reference within max(10%, 30 ms)
    (clo/rel/vot fixed 55/40/20; vow clamped >= 80 ms)."""
    target_ms = a_dur_s * 1000.0
    vow = max(CV_VOW_MS_MIN, target_ms - CV_FIXED_MS)
    y, buf = render_cv(a44_vowel, f0, onsets_b_spec, vow_ms=vow)
    for _ in range(2):
        got_ms = y.size / SR * 1000.0
        err_ms = target_ms - got_ms
        tol_ms = max(DUR_TOL_ABS_MS, DUR_TOL_REL * target_ms)
        if abs(err_ms) <= tol_ms:
            break
        vow = max(CV_VOW_MS_MIN, vow + err_ms)
        y, buf = render_cv(a44_vowel, f0, onsets_b_spec, vow_ms=vow)
    got_ms = y.size / SR * 1000.0
    tol_ms = max(DUR_TOL_ABS_MS, DUR_TOL_REL * target_ms)
    return y, buf, {
        "vow_ms": round(vow, 1),
        "dur_ref_s": round(a_dur_s, 4),
        "dur_x_s": round(y.size / SR, 4),
        "dur_delta_ms": round(got_ms - target_ms, 2),
        "dur_tol_ms": round(tol_ms, 2),
        "dur_ok": bool(abs(got_ms - target_ms) <= tol_ms),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=SEED_DEFAULT,
                    help="fresh shuffle seed for THIS listener session")
    args = ap.parse_args()
    seed = args.seed

    os.makedirs(PKG, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)

    # ---- certified geometry carrier (Amendment 1) + onset registry ----
    from dss_kan.model import GeometryAdapter
    B44 = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)
    raw = json.load(open(PCF1, encoding="utf-8"))
    a19_cer, a44_cer, carrier_check = {}, {}, {}
    for v in VOWELS:
        g = raw["components"][v]["geometry"]
        a19 = np.asarray(g["a19_cm2"], dtype=np.float64)
        a44_proj = np.clip(B44 @ a19, 5.0e-6, 2.0e-3)
        a44_stored = np.asarray(g["a44_cm2"], dtype=np.float64)
        d = float(np.abs(a44_proj - a44_stored).max())
        if d > 1e-12:
            raise SystemExit(f"Amendment-1 carrier check FAILED for '{v}' "
                             f"(delta {d}) -- dual-carrier guard")
        a19_cer[v], a44_cer[v], carrier_check[v] = a19, a44_stored, d
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    spec_b = {**reg["onsets"]["b"], "id": "b"}
    pcf1_sha = sha16_file(PCF1)

    # ---- degraded geometry + FDTD solver formants (construction
    #      evidence) for the foil directions used by the anchor pairs --
    import verify_v40_c4_fdtd_webster as fdtd

    def solver_formants(a44):
        _, env_db, freqs, _ = fdtd.solve_vowel(np.asarray(a44,
                                                          dtype=np.float64))
        db = env_db - env_db.max()
        mx = [(float(freqs[i]), float(db[i]))
              for i in range(2, len(freqs) - 2)
              if db[i] >= db[i - 1] and db[i] >= db[i + 1]
              and freqs[i] >= 200.0 and db[i] >= -30.0]
        merged = []
        for fr, lv in mx:
            if merged and fr - merged[-1][0] < 200.0:
                if lv > merged[-1][1]:
                    merged[-1] = (fr, lv)
            else:
                merged.append((fr, lv))
        f1 = merged[0][0] if merged else None
        f2 = merged[1][0] if len(merged) > 1 else None
        return {"F1_hz": round(f1, 1) if f1 else None,
                "F2_hz": round(f2, 1) if f2 else None}

    deg_sources = sorted({v for _, va, vb in ANCHOR_PAIRS
                          for v in (va, vb)})
    a19_deg, a44_deg, deg_evidence = {}, {}, {}
    for v in deg_sources:
        f = FOIL_MAP[v]
        a19_deg[v] = 0.5 * (a19_cer[v] + a19_cer[f])
        a44_deg[v] = np.clip(B44 @ a19_deg[v], 5.0e-6, 2.0e-3)
        fv, fd, ff = (solver_formants(a44_cer[v]),
                      solver_formants(a44_deg[v]),
                      solver_formants(a44_cer[f]))
        lo1, hi1 = sorted(x for x in (fv["F1_hz"], ff["F1_hz"]) if x)
        lo2, hi2 = sorted(x for x in (fv["F2_hz"], ff["F2_hz"]) if x)
        deg_evidence[v] = {
            "vowel": v, "foil": f,
            "solver_formants": {"canonical_v": fv, "degraded_50pct": fd,
                                "foil": ff},
            "between_F1": bool(lo1 - 0.10 * (hi1 - lo1) <= fd["F1_hz"]
                               <= hi1 + 0.10 * (hi1 - lo1)),
            "between_F2": bool(lo2 - 0.10 * (hi2 - lo2) <= fd["F2_hz"]
                               <= hi2 + 0.10 * (hi2 - lo2)),
            "interp_rule": "a19_deg = 0.5*(a19_v + a19_foil(v)) on the "
                           "certified PCF-1 a19_cm2 vectors; "
                           "a44_deg = clip(B44 @ a19_deg, 5e-6, 2e-3)",
        }

    # ---- natural cuts (manifest v2; anchors = rank-1) ----
    man = json.load(open(MANIFEST, encoding="utf-8"))
    cuts = [c for c in man["cuts"] if "error" not in c]
    assert len(cuts) == 20
    by_vr = {(c["vowel"], c["rank_within_vowel"]): c for c in cuts}
    anchor_cuts = {}
    for pid, va, vb in ANCHOR_PAIRS:
        anchor_cuts[(pid, "a")] = by_vr[(va, 1)]
        anchor_cuts[(pid, "b")] = by_vr[(vb, 1)]
    for (pid, v), rk in NAT_X_RANK.items():
        assert (v, rk) in by_vr, (v, rk)

    stims = {}
    counter = 0

    def emit(key, y):
        nonlocal counter
        counter += 1
        name = f"stim_{counter:02d}.wav"
        write_wav(os.path.join(PKG, name), y, SR)
        stims[key] = {"wav": name, "dur_s": round(y.size / SR, 3)}
        return stims[key]

    def pyin_checked(key, y, target):
        s = stims[key]
        f0 = est_f0_pyin(y, SR)
        ratio = (f0 / target if (f0 and math.isfinite(f0) and target)
                 else None)
        s.update({
            "f0_target_hz": round(float(target), 2) if target else None,
            "f0_post_pyin_hz": round(f0, 2) if f0 and math.isfinite(f0)
            else None,
            "f0_post_ratio": round(ratio, 4) if ratio and
            math.isfinite(ratio) else None,
            "f0_ok": bool(ratio and math.isfinite(ratio)
                          and abs(ratio - 1.0) <= F0_RATIO_TOL),
        })

    # (a) 5 anchor stims: rank-1 natural cuts, resampled, RMS 0.10,
    #     NO shift (each vowel's rank-1 anchors all pairs using it)
    anchor_stim_of = {}
    for v in VOWELS:
        c = by_vr[(v, 1)]
        y, sr = read_wav(os.path.join(BASE, c["wav"]))
        yn = match_rms(resample_linear(y, sr, SR), RMS_TARGET)
        k = ("anchor", v)
        emit(k, yn)
        stims[k].update({
            "kind": "natural_anchor", "vowel": v, "cut_id": c["cut_id"],
            "rank": 1, "sha16": c["wav_sha16"],
            "f0_manifest_hz": float(c["f0_hz"]),
        })
        f0 = est_f0_pyin(vowel_span_of(c, yn), SR) or float(c["f0_hz"])
        stims[k]["f0_pyin_hz"] = round(f0, 2)
        anchor_stim_of[v] = k

    # (b) 10 natural-control X stims: distinct tokens (rank 2-4),
    #     pitch per NAT_X_PITCH (natf0 = no shift; 385/120 = batch-1/2
    #     pitch shift, duration preserved)
    for (pid, v), rk in sorted(NAT_X_RANK.items()):
        c = by_vr[(v, rk)]
        cond = NAT_X_PITCH[(pid, v)]
        y, sr = read_wav(os.path.join(BASE, c["wav"]))
        y44 = resample_linear(y, sr, SR)
        if cond == "natf0":
            yr = match_rms(y44, RMS_TARGET)
            k = ("natx", pid, v)
            emit(k, yr)
            stims[k].update({
                "kind": "natural_control", "pitch_cond": cond,
                "register": None, "vowel": v, "pair": pid,
                "cut_id": c["cut_id"], "rank": rk,
                "sha16": c["wav_sha16"],
                "f0_src_pyin_hz": round(
                    est_f0_pyin(vowel_span_of(c, y44), SR)
                    or float(c["f0_hz"]), 2),
            })
        else:
            f0_src = est_f0_pyin(vowel_span_of(c, y44), SR) \
                or float(c["f0_hz"])
            target = 385.0 if cond == "385" else 120.0
            yr, n_steps = pitch_shift_to(y44, SR, f0_src, target)
            yr = match_rms(yr, RMS_TARGET)
            k = ("natx", pid, v)
            emit(k, yr)
            stims[k].update({
                "kind": "natural_control", "pitch_cond": cond,
                "register": target, "vowel": v, "pair": pid,
                "cut_id": c["cut_id"], "rank": rk,
                "sha16": c["wav_sha16"],
                "f0_src_pyin_hz": round(f0_src, 2),
                "shift_n_semitones": n_steps,
            })
            pyin_checked(k, yr, target)

    # (c) DSS canonical renders (FROZEN path, PCF-1 carrier post
    #     Amendment 1): unique (vowel, pitch condition, duration ref =
    #     the A-anchor cut of the pair).  natf0 = the A-anchor's pyin F0.
    dss_render = {}
    for pid, va, vb in ANCHOR_PAIRS:
        aref = anchor_cuts[(pid, "a")]
        a_dur = stims[("anchor", va)]["dur_s"]
        for v in (va, vb):
            for cond in PITCH_CONDITIONS:
                rk = (v, cond, aref["cut_id"])
                if rk in dss_render:
                    continue
                f0 = (stims[("anchor", va)]["f0_pyin_hz"]
                      if cond == "natf0"
                      else (385.0 if cond == "385" else 120.0))
                y, buf, dm = render_cv_dur_matched(a44_cer[v], f0, spec_b,
                                                   a_dur)
                k = ("dss", v, cond, aref["cut_id"])
                emit(k, y)
                stims[k].update({
                    "kind": "dss_canonical", "pitch_cond": cond,
                    "vowel": v, "pair": pid, "dur_ref_cut": aref["cut_id"],
                    "render_f0_hz": round(float(f0), 2),
                    "render_path": "build_cv_trajectory + render_traj "
                                   "(word-example path, production "
                                   "F0-regime aspiration map; nucleus = "
                                   "PCF-1 carrier post Amendment 1; "
                                   "Amendment-2 duration matching to the "
                                   "A anchor via vow_ms extension)",
                    "buf_sha16": buf.sha16(), **dm,
                })
                pyin_checked(k, y, f0)
                dss_render[rk] = k

    # (d) degraded renders: 50% a19 interpolation toward the pre-
    #     registered foil of the SOURCE vowel; pitch = A-anchor pyin F0;
    #     duration-matched to the A anchor.
    deg_render = {}
    for pid, va, vb in ANCHOR_PAIRS:
        aref = anchor_cuts[(pid, "a")]
        a_dur = stims[("anchor", va)]["dur_s"]
        for v in (va, vb):
            rk = (v, aref["cut_id"])
            if rk in deg_render:
                continue
            f0 = stims[("anchor", va)]["f0_pyin_hz"]
            y, buf, dm = render_cv_dur_matched(a44_deg[v], f0, spec_b,
                                               a_dur)
            k = ("deg", v, aref["cut_id"])
            emit(k, y)
            stims[k].update({
                "kind": "dss_degraded", "pitch_cond": "natf0",
                "vowel": v, "pair": pid, "foil_vowel": FOIL_MAP[v],
                "dur_ref_cut": aref["cut_id"],
                "render_f0_hz": round(float(f0), 2),
                "render_path": "build_cv_trajectory + render_traj "
                               "(word-example path; PCF-1 carrier post "
                               "Amendment 1; 50% a19 interpolation toward "
                               f"foil {FOIL_MAP[v]}; Amendment-2 duration "
                               "matching to the A anchor)",
                "buf_sha16": buf.sha16(), **dm,
            })
            pyin_checked(k, y, f0)
            deg_render[rk] = k

    n_expected = 5 + 10 + len(dss_render) + len(deg_render)
    assert len(stims) == n_expected, (len(stims), n_expected)

    def prov(s):
        return {k: s.get(k) for k in
                ("wav", "kind", "vowel", "pair", "foil_vowel", "rank",
                 "cut_id", "sha16", "pitch_cond", "register",
                 "f0_manifest_hz", "f0_pyin_hz", "f0_src_pyin_hz",
                 "shift_n_semitones", "f0_target_hz", "f0_post_pyin_hz",
                 "f0_post_ratio", "f0_ok", "render_f0_hz", "render_path",
                 "buf_sha16", "dur_s", "dur_ref_cut", "vow_ms",
                 "dur_ref_s", "dur_x_s", "dur_delta_ms", "dur_tol_ms",
                 "dur_ok")}

    # ---- assemble 56 trials (fixed order; shuffled after) ----
    trials = []

    def add(group, pair_id, x_source, true_vowel, x_side, pitch_cond,
            a_v, b_v, x_key):
        sa, sb, sx = (stims[("anchor", a_v)], stims[("anchor", b_v)],
                      stims[x_key])
        trials.append({
            "type": "layer6_abx_identification",
            "options": OPTIONS,
            "group": group,
            "anchor_pair": pair_id,
            "x_source": x_source,
            "true_source_vowel": true_vowel,
            "x_side": x_side,
            "pitch_cond": pitch_cond,
            "audio_a": sa["wav"], "audio_b": sb["wav"],
            "audio_x": sx["wav"],
            "answer_key": x_side,
            "provenance_a": prov(sa), "provenance_b": prov(sb),
            "provenance_x": prov(sx),
        })

    # L6-A: DSS canonical x30 -- per pair per pitch: X = each of the
    # pair's two identities (side-balanced: one a-truth, one b-truth)
    for pid, va, vb in ANCHOR_PAIRS:
        for cond in PITCH_CONDITIONS:
            add("dss_abx_" + cond, pid, "dss", va, "a", cond, va, vb,
                ("dss", va, cond, anchor_cuts[(pid, "a")]["cut_id"]))
            add("dss_abx_" + cond, pid, "dss", vb, "b", cond, va, vb,
                ("dss", vb, cond, anchor_cuts[(pid, "a")]["cut_id"]))
    # L6-B: natural control x10 -- X = distinct token, side-balanced 5/5
    for pid, va, vb in ANCHOR_PAIRS:
        for v, side in ((va, "a"), (vb, "b")):
            add("nat_abx", pid, "natural", v, side,
                NAT_X_PITCH[(pid, v)], va, vb, ("natx", pid, v))
    # L6-C: known degraded x10 -- X truth = its SOURCE vowel (side =
    # the source vowel's anchor side)
    for pid, va, vb in ANCHOR_PAIRS:
        for v, side in ((va, "a"), (vb, "b")):
            add("degraded_abx", pid, "degraded", v, side, "natf0",
                va, vb, ("deg", v, anchor_cuts[(pid, "a")]["cut_id"]))
    # Catches x6 -- X = literally that side's anchor token
    for pid, side in CATCH_SPEC:
        va, vb = next((a, b) for p, a, b in ANCHOR_PAIRS if p == pid)
        v = va if side == "a" else vb
        add("catch", pid, "catch", v, side, None, va, vb, ("anchor", v))
    assert len(trials) == 56, f"expected 56 trials, got {len(trials)}"
    cell_counts = {}
    for t in trials:
        cell_counts[t["group"]] = cell_counts.get(t["group"], 0) + 1
    assert cell_counts == CELL_N, (cell_counts, CELL_N)

    # side-balance proof over the three measured cells (catches exempt)
    meas = [t for t in trials if t["group"] != "catch"]
    side_counts = {"a": sum(1 for t in meas if t["answer_key"] == "a"),
                   "b": sum(1 for t in meas if t["answer_key"] == "b")}
    assert side_counts == {"a": 25, "b": 25}, side_counts

    rng = random.Random(seed)
    rng.shuffle(trials)
    for i, t in enumerate(trials):
        t["trial_id"] = f"lab_{i + 1:02d}"

    # ---- sheet (no keys; split marker at 28; leak-safe prose) ----
    rows_html = []
    for i, t in enumerate(trials):
        if i == SPLIT_AT:
            rows_html.append(
                "<div class='split'><h2>Part 2 of 2</h2><p>You may take a "
                "break; if you continue in another sitting, keep this page "
                "open or resume with the same file — export only once, "
                "after Part 2.</p></div>")
        rows_html.append(
            f"<div class='trial' data-i='{i}' data-part='"
            f"{1 if i < SPLIT_AT else 2}'>"
            f"<p><b>{t['trial_id']}</b> — X 属于哪个参考?</p>"
            f"<div class='triple'>"
            f"<span class='side'>A</span>"
            f"<audio controls src=\"{t['audio_a']}\"></audio>"
            f"<span class='side'>B</span>"
            f"<audio controls src=\"{t['audio_b']}\"></audio>"
            f"<span class='side'>X</span>"
            f"<audio controls src=\"{t['audio_x']}\"></audio>"
            f"</div><div class='opts'>"
            f"<label><input type='radio' name='q{i}' value='a'> "
            f"X 同 A（第一个参考）</label> "
            f"<label><input type='radio' name='q{i}' value='b'> "
            f"X 同 B（第二个参考）</label></div></div>")
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Listening package</title>
<style>
body{{font-family:sans-serif;max-width:780px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.split{{background:#f4f4f8;padding:8px 16px;border-radius:8px;}}
.triple span.side{{display:inline-block;width:24px;font-weight:bold;}}
audio{{vertical-align:middle;margin-right:14px;}}
.opts label{{margin-right:16px;}}
</style></head><body>
<h1>Listening package (Part 1 of 2)</h1>
<p><b>56 items, order shuffled</b> · seed marker {seed} · answers export as
g1c_layer6_abx_answers.json</p>
<p><b>Instructions.</b> Each item plays three sung CV syllables in a fixed
order: <b>参考一 (A), 参考二 (B), then 目标 (X)</b>. A and B are two different
sung syllables — listen to both first. X is a third performance: decide
whether <b>X 的字与 A 相同还是与 B 相同</b> — X must belong to one of the two;
choose the closer identity (X 同 A / X 同 B). Judge the syllable as a whole
(onset and vowel together), not by isolating the vowel. X may be at a
different voice pitch. Answer by first impression; you may replay each
stimulus before answering. Some items deliberately repeat one of the
references as X.</p>
{''.join(rows_html)}
<p><label>Your name / listener id: <input type='text' id='listener'></label>
(required — answers without a listener id are UNATTESTED and must not be
cited)</p>
<button onclick="exportJSON()">Export answers</button>
<script>
function exportJSON(){{
  var listener=document.getElementById('listener').value.trim();
  var missing=[];
  var answers=[];
  var nodes=document.querySelectorAll('.trial');
  nodes.forEach(function(d){{
    var i=+d.dataset.i;
    var sel=d.querySelector('input:checked');
    if(!sel){{missing.push(d.querySelector('b').textContent);}}
    answers.push({{trial_index:i, answer: sel?sel.value:null}});
  }});
  if(missing.length>0){{
    alert('未答完: '+missing.join(', ')+' — 请答完所有条目后再导出');
    return;
  }}
  var blob=new Blob([JSON.stringify({{
    answers, ts:new Date().toISOString(), listener: listener||null,
    semantic:'LAYER6_ABX_RUN', seed_marker:{seed}
  }},null,2)],{{type:'application/json'}});
  var a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_layer6_abx_answers.json';
  a.click();
}}
</script>
</body></html>"""
    sheet_path = os.path.join(PKG, "g1c_layer6_abx.html")
    with open(sheet_path, "w", encoding="utf-8") as f:
        f.write(html)

    # ---- keys in a SEPARATED directory ----
    keys_path = os.path.join(KEYS_DIR, "g1c_layer6_abx_keys.json")
    with open(keys_path, "w", encoding="utf-8") as f:
        json.dump({
            "seed": seed,
            "semantic_label": "LAYER6_ABX_RUN",
            "keys_separated_from_sheet": True,
            "sheet": "rq_gt_pair/layer6_abx/g1c_layer6_abx.html",
            "governing_dr": GOVERNING_DR,
            "pre_registration_frozen_before_listening": True,
            "cell_n_registered": CELL_N,
            "primary_endpoint": PRIMARY_ENDPOINT,
            "decision_rules": DECISION_RULES,
            "provenance_rule": ("answers must declare BOTH ts and listener "
                                "(SS12); UNATTESTED answers must not be "
                                "cited as human evidence"),
            "task_definition": ("A = natural identity anchor 1, B = natural "
                                "identity anchor 2, X = DSS render / "
                                "natural recording / identity-degraded "
                                "render; answer = which anchor's "
                                "LINGUISTIC IDENTITY X belongs to"),
            "anchor_pairs": [{"pair_id": p, "a_vowel": a, "b_vowel": b,
                              "a_cut": anchor_cuts[(p, "a")]["cut_id"],
                              "b_cut": anchor_cuts[(p, "b")]["cut_id"]}
                             for p, a, b in ANCHOR_PAIRS],
            "foil_map": FOIL_MAP,
            "scoring_rule": ("correct = the listener chose the anchor "
                             "matching X's true source vowel; degraded X "
                             "is scored against its SOURCE vowel (the "
                             "identity it started from); keys record the "
                             "source vowel and the foil direction"),
            "side_balance": {
                "rule": "X's true identity appears as A half the time, B "
                        "half (per measured cell); recorded per trial as "
                        "x_side / answer_key",
                "measured_cells_counts": side_counts,
            },
            "duration_matching_amendment2_carried_over": {
                "rule": ("every DSS-origin X stimulus duration-matched to "
                         "the A-anchor within max(10% of dur_ref, 30 ms) "
                         "via vow_ms extension (clo/rel/vot fixed "
                         "55/40/20 ms, vow >= 80 ms)"),
            },
            "render_carrier": {
                "pcf1_sha16": pcf1_sha,
                "amendment1_carrier_check_max_delta": max(
                    carrier_check.values()),
                "carrier": "a44 = clip(B44 @ a19_cm2, 5e-6, 2e-3) via "
                           "GeometryAdapter; cross-checked vs stored "
                           "a44_cm2 (fail-fast)",
                "render_path": "build_cv_trajectory + render_traj "
                               "(word-example path; production F0-regime "
                               "aspiration map); RENDERER FROZEN",
            },
            "degraded_construction": {
                "rule": "a19_deg = 0.5*(a19_v + a19_foil(v)) on certified "
                        "PCF-1 a19_cm2 vectors; a44_deg = clip(B44@a19_deg,"
                        " 5e-6, 2e-3); scored against the SOURCE vowel",
                "solver_formant_evidence": deg_evidence,
            },
            "trials": trials,
        }, f, indent=1, ensure_ascii=False)

    # ---- verification ----
    dss_all = [s for s in stims.values() if s["kind"].startswith("dss")]
    f0_ok_all = [s["f0_ok"] for s in dss_all]
    ratios = [s["f0_post_ratio"] for s in dss_all if s.get("f0_post_ratio")]

    leak_tokens = ["real", "render", "cut", "floor", "120", "385", "shift",
                   "natural", "foil", "catch", "dss", "degrad", "kind",
                   "group", "answer_key", "provenance", "source",
                   "natf0", "pitch_cond", "anchor_pair", "x_side"]
    id_leaks = []
    for t in trials:
        for tok in leak_tokens:
            if tok in t["trial_id"].lower():
                id_leaks.append((t["trial_id"], tok))
            for k in ("audio_a", "audio_b", "audio_x"):
                if tok in t[k].lower():
                    id_leaks.append((t[k], tok))
    html_low = open(sheet_path, encoding="utf-8").read().lower()
    html_leaks = sorted({tok for tok in leak_tokens if tok in html_low})

    audio_ok = True
    for s in stims.values():
        try:
            with wave.open(os.path.join(PKG, s["wav"]), "rb") as w:
                if w.getnframes() <= 0:
                    audio_ok = False
        except Exception:
            audio_ok = False
    n_wavs = len([f for f in os.listdir(PKG) if f.endswith(".wav")])
    deg_between = {v: (deg_evidence[v]["between_F1"]
                       and deg_evidence[v]["between_F2"])
                   for v in deg_evidence}

    # duration-matching verification per group (DSS-origin X)
    dur_table = {}
    for grp in ("dss_abx_natf0", "dss_abx_385", "dss_abx_120",
                "degraded_abx"):
        px = [t["provenance_x"] for t in trials if t["group"] == grp]
        dur_table[grp] = {
            "n": len(px),
            "dur_ref_min_s": min(p["dur_ref_s"] for p in px),
            "dur_ref_max_s": max(p["dur_ref_s"] for p in px),
            "dur_x_min_s": min(p["dur_x_s"] for p in px),
            "dur_x_max_s": max(p["dur_x_s"] for p in px),
            "abs_delta_ms_min": min(abs(p["dur_delta_ms"]) for p in px),
            "abs_delta_ms_max": max(abs(p["dur_delta_ms"]) for p in px),
            "tol_rule": ("|dur_X - dur_ref| <= max(10% of dur_ref, 30 ms) "
                         "(Amendment-2 rule carried over)"),
            "n_ok": sum(1 for p in px if p["dur_ok"]),
            "all_ok": all(p["dur_ok"] for p in px),
        }
    dur_all_ok = all(dur_table[g]["all_ok"] for g in dur_table)

    payload = {
        "gate": ("LAYER-6 ABX anchored identification package readiness "
                 "(Amendment 3; DR " + GOVERNING_DR + "; NOT scored here)"),
        "status": "READY_FOR_HUMAN_LISTENING" if (
            audio_ok and n_wavs == len(stims) and not id_leaks
            and not html_leaks and all(f0_ok_all)
            and all(deg_between.values()) and dur_all_ok
            and side_counts == {"a": 25, "b": 25})
            else "BLOCKED",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": HEAD,
        "amendment_3_ruling": {
            "change": ("Layer-6 primary measurement object: cross-source "
                       "same/different (AX) -> ABX anchored identification "
                       "(joint pronunciation unit identity identification)"),
            "registered_conclusions": [
                "Amendment 2 VALIDATED (duration mismatch was a real "
                "term; DSS canonical 1.0/0.9/1.0, non-inferior all three)",
                "AX assay INVALID/INSENSITIVE as primary criterion "
                "(timbre saturation, 49/50 same, foil unrejectable)",
                "identification vs same-different DISSOCIATE for "
                "synthetic stimuli (字辨 5/5 evidence)",
                "NO renderer changes (misattribution guard)",
            ],
            "theoretical_100_rule": ("P(identify target | canonical joint "
                                     "unit) = 1 is the theoretical identity "
                                     "target; GO is NOT 'DSS scores 100%' "
                                     "but non-inferiority to the natural "
                                     "control + clear outperformance of "
                                     "the degraded condition + no "
                                     "systematic identity confusion"),
        },
        "pre_registration": {
            "governing_dr": GOVERNING_DR,
            "frozen_before_any_listening": True,
            "items": ["anchor pair set", "trial composition",
                      "scoring rule", "statistics", "verdict strings",
                      "listeners", "randomization"],
        },
        "n_trials": len(trials),
        "n_unique_stims": len(stims),
        "groups": cell_counts,
        "anchor_pairs": [{"pair_id": p, "a_vowel": a, "b_vowel": b,
                          "a_cut": anchor_cuts[(p, "a")]["cut_id"],
                          "b_cut": anchor_cuts[(p, "b")]["cut_id"]}
                         for p, a, b in ANCHOR_PAIRS],
        "side_balance_proof": {
            "measured_cells_a": side_counts["a"],
            "measured_cells_b": side_counts["b"],
            "per_cell": {g: {"a": sum(1 for t in trials
                                      if t["group"] == g
                                      and t["answer_key"] == "a"),
                             "b": sum(1 for t in trials
                                      if t["group"] == g
                                      and t["answer_key"] == "b")}
                         for g in sorted(CELL_N)},
        },
        "sheet": "rq_gt_pair/layer6_abx/g1c_layer6_abx.html",
        "keys": "rq_gt_pair/layer6_abx_keys/g1c_layer6_abx_keys.json",
        "keys_separated_from_sheet": True,
        "export_filename": "g1c_layer6_abx_answers.json",
        "seed": seed,
        "seed_rule": ("fresh seed per listener session (--seed); the "
                      "shipped package carries the default seed"),
        "listener_rule": ("listener-id REQUIRED at export; listener 001 "
                          "(principal) may run first, tagged "
                          "PILOT_SINGLE_LISTENER, directional; formal "
                          "verdict requires N >= 5 or a registered "
                          "reduction decision; no answer-sheet reuse"),
        "split_session": {"marker_at_trial": SPLIT_AT,
                          "parts": [1, 2], "reason": "56 > 28-trial half"},
        "construction": {
            "dss_canonical": ("word-example render path (FROZEN; PCF-1 "
                              "carrier post Amendment 1) at natF0-matched "
                              "(A-anchor pyin F0) / 385 / 120; "
                              "Amendment-2 duration matching to the A "
                              "anchor"),
            "dss_degraded": ("50% a19 interpolation toward the "
                             "pre-registered foil of the SOURCE vowel; "
                             "scored against the source vowel; pitch = "
                             "A-anchor pyin F0"),
            "natural_control": ("manifest-v2 cuts rank 2-4 (distinct "
                                "tokens from the rank-1 anchors), natf0 "
                                "unshifted / 385 / 120 via the batch-1/2 "
                                "pitch shift"),
            "catches": "X = literally the A or B anchor token",
        },
        "degraded_construction_evidence": deg_evidence,
        "degraded_between_check": (f"{sum(deg_between.values())}/"
                                   f"{len(deg_between)} foil directions "
                                   "with degraded solver F1 AND F2 between "
                                   "the canonical/foil endpoints (+/-10% "
                                   "of endpoint span)"),
        "verification": {
            "audio_files_exist_and_serve": audio_ok,
            "n_wavs_on_disk": n_wavs,
            "f0_residual_rule": f"|pyin_post/target - 1| <= {F0_RATIO_TOL} "
                                "for ALL DSS-origin renders + shifted "
                                "natural controls",
            "f0_ok_fraction": f"{sum(f0_ok_all)}/{len(f0_ok_all)}",
            "f0_ratio_min": min(ratios) if ratios else None,
            "f0_ratio_max": max(ratios) if ratios else None,
            "duration_matching": dur_table,
            "duration_matching_all_ok": dur_all_ok,
            "leak_check_ids_filenames": ("0 leaks" if not id_leaks
                                         else id_leaks),
            "leak_check_whole_sheet": ("0 leaks" if not html_leaks
                                       else f"tokens present: {html_leaks}"),
        },
        "claim_bound": ("no verdict until the pre-registered panel listens "
                        "and score_g1c_real_syl_120.py --package abx "
                        "computes the frozen rules; the principal may run "
                        "first as PILOT_SINGLE_LISTENER (directional)"),
        "prior_packages_untouched": True,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("trials", len(trials), "->", payload["sheet"])
    print("unique stims:", len(stims), "groups:", cell_counts)
    print("side balance (measured cells):", side_counts)
    print("keys (separated dir) ->", keys_path)
    print("ready-out ->", OUT)
    print("status:", payload["status"])
    print("f0 residual ok:", payload["verification"]["f0_ok_fraction"],
          "ratio range", payload["verification"]["f0_ratio_min"], "-",
          payload["verification"]["f0_ratio_max"])
    print("degraded between check:", payload["degraded_between_check"])
    print("duration matching:")
    for g, d in dur_table.items():
        print(f"  {g:15s} ref {d['dur_ref_min_s']:.3f}-"
              f"{d['dur_ref_max_s']:.3f}s X {d['dur_x_min_s']:.3f}-"
              f"{d['dur_x_max_s']:.3f}s |d| {d['abs_delta_ms_min']:.1f}-"
              f"{d['abs_delta_ms_max']:.1f}ms ok {d['n_ok']}/{d['n']}")
    print("leak ids/files:", payload["verification"]
          ["leak_check_ids_filenames"])
    print("leak sheet:", payload["verification"]["leak_check_whole_sheet"])
    return 0 if payload["status"] == "READY_FOR_HUMAN_LISTENING" else 1


if __name__ == "__main__":
    raise SystemExit(main())
