# -*- coding: utf-8 -*-
"""build_layer6_ax_gate: LAYER-6 AX joint-unit ACCEPTANCE package (Ruling A).

Formally completes the Perception-layer (Layer 6) measurement-object
upgrade per docs/design/
DSS_Layer6_AX_Joint_Unit_Perception_Gate_DR_2026-10-05.md:

  Layer 6 -- Human Linguistic Identity
    Primary Acceptance Assay  = AX Joint-Unit (same-different), 字 level
    Diagnostic Assay          = C3_new isolated-vowel 5-AFC (renderer
                                diagnostic ONLY; 0.7/0.8 archived, no
                                re-grading, no threshold retuning)

The proposition under test: "Whether this executable joint pronunciation
object is still recognized by normal listeners as the target linguistic
unit (字)."  Theoretical identity of the canonical joint pronunciation
object is 100% by definition; the finite-sample experiment tests (pre-
registered rules, DR PR-9..PR-11) that there is NO systematic identity
loss beyond tolerance, against the natural canonical reference.

ALL pre-registration items (DR PR-1..PR-12) are FROZEN here BEFORE any
listening; the ready-out + keys JSON carry them; the scorer
(score_g1c_real_syl_120.py --package layer6) mirrors them verbatim.

Cells (96 trials, DR PR-4):
  same_real_385  (natural_v, shift385(v))                 x10   B1
  same_real_120  (natural_v, shift120(v))                 x10   B1
  diff_real_385  (natural_v, shift385(foil cut))          x10   B1
  diff_real_120  (natural_v, shift120(foil cut))          x10   B1
  dss_same_natf0 (natural_v cut, DSS v at that cut's pyin F0) x10  B2
  dss_same_385   (natural_v cut, DSS v at 385)            x10   B2
  dss_same_120   (natural_v cut, DSS v at 120)            x10   B2
  dss_foil_diff  (natural_v cut, DSS foil(v) at cut F0)   x10   B3
  degraded_diff  (natural_v cut, DSS 50%-interpolated render at cut F0)
                                                          x10   B4
  catch          (natural cut, same cut) identical token  x6

The 10 natural cuts = rank-1 + rank-2 per vowel of real_syl_manifest_v2.
Foil map reused verbatim (a->e, e->i, i->e, u->o, o->u), rank-k<->rank-k.
Catches: rank-1 cuts of all 5 vowels + rank-2 'a' cut.

DSS renders (renderer FROZEN): the existing word-example path
(build_cv_trajectory + render_traj, production F0-regime aspiration map),
nucleus geometry = PCF-1 carrier post Amendment 1
(a44 = clip(B44 @ a19_cm2, 5e-6, 2e-3), cross-checked vs stored a44_cm2,
fail-fast).  Degraded renders: a19_deg = 0.5*(a19_v + a19_foil(v)) on the
certified PCF-1 a19 vectors, same B-spline projection; solver (FDTD)
formants of {v, deg, foil} recorded as construction evidence.

Audit conventions (DR PR-6): fresh seed (--seed, default 20261015),
shuffled order, neutral ids lax_NN / stim_XX.wav, export name
g1c_layer6_ax_answers.json, whole-sheet leak check 0, keys SEPARATED in
rq_gt_pair/layer6_ax_keys/, SS12 listener+ts rule, split-session markers
(Part 1/Part 2, 48+48).

Writes:
  rq_gt_pair/layer6_ax/g1c_layer6_ax.html        (sheet; no keys)
  rq_gt_pair/layer6_ax/stim_XX.wav               (80 neutral wavs)
  rq_gt_pair/layer6_ax_keys/g1c_layer6_ax_keys.json
  rq_g1c_layer6_ax_ready_out.json                (READY_FOR_HUMAN_LISTENING)

Amendment 2 (2026-10-06): ALL 50 DSS-origin stimuli are duration-matched
to their paired A reference (vow_ms extension, tolerance max(10% dur_A,
30 ms)); dss_same_385/120 are per-cut (10 each); total stims 70 -> 80.
The 2026-10-05 pilot session (head c09096d) is ARCHIVED as
pilot-under-defective-stimuli; its answers file is history and is not
deleted; the re-pilot uses a fresh seed (no answer-file collision).

Prior packages are NOT touched.  Run:  python -X utf8 build_layer6_ax_gate.py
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
from build_real_syl_expand_package import (  # noqa: E402  (batch-1/2 methods)
    match_rms, pitch_shift_to, read_wav, resample_linear, write_wav)

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "layer6_ax")
KEYS_DIR = os.path.join(GT, "layer6_ax_keys")
MANIFEST = os.path.join(GT, "real_syl", "real_syl_manifest_v2.json")
OUT = os.path.join(BASE, "rq_g1c_layer6_ax_ready_out.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
VOWELS = ["a", "i", "u", "e", "o"]
SR = 44100
RMS_TARGET = 0.10
F0_RATIO_TOL = 0.08
NATURAL_F0_TOL = 0.08

GOVERNING_DR = ("docs/design/"
                "DSS_Layer6_AX_Joint_Unit_Perception_Gate_DR_2026-10-05.md")
HEAD = "c09096d"
SEED_DEFAULT = 20261006           # fresh per listener session (--seed);
                                  # refreshed for Amendment 2 re-pilot
# ---- Amendment 2 (2026-10-06): duration-matched DSS stimuli ----
# Every DSS-origin X stimulus must match its paired A reference within
# +/-10% of the A duration or +/-30 ms, whichever is larger.
DUR_TOL_REL = 0.10
DUR_TOL_ABS_MS = 30.0
CV_CLO_MS, CV_REL_MS, CV_VOT_MS, CV_VOW_MS_BASE = 55.0, 40.0, 20.0, 150.0
CV_FIXED_MS = CV_CLO_MS + CV_REL_MS + CV_VOT_MS   # 115 ms non-vowel
CV_VOW_MS_MIN = 80.0                              # validity clamp

# ---- FROZEN pre-registration values (DR PR-1..PR-11) ----
FOIL_MAP = {"a": "e", "e": "i", "i": "e", "u": "o", "o": "u"}
REGISTERS = [385.0, 120.0]
CATCH_CUTS = ["real_ba", "real_bu", "real_de", "real_bo", "real_di",
              "real_ba_2"]
SPLIT_AT = 48                     # 96 trials -> Part 1 (1..48) / Part 2
OPTIONS = ["same", "different"]
NON_INFERIORITY_DELTA = 0.15
ABSOLUTE_FLOOR = 0.70
DEGRADED_REJECT_GATE = 0.70
BASELINE_HEALTHY_GATE = 0.80
CATCH_MIN = 5                     # of 6
REGISTERED_N = 5

CELL_N = {
    "same_real_385": 10, "same_real_120": 10,
    "diff_real_385": 10, "diff_real_120": 10,
    "dss_same_natf0": 10, "dss_same_385": 10, "dss_same_120": 10,
    "dss_foil_diff": 10, "degraded_diff": 10, "catch": 6,
}
PRIMARY_ENDPOINT = {
    "role": "PRIMARY endpoint (DR PR-9, FROZEN): DSS-canonical same-字 "
            "acceptance per pitch condition vs the natural-baseline "
            "same-字 acceptance at the matched register, paired within "
            "listener",
    "cells": {
        "natf0": {"dss": "dss_same_natf0",
                  "natural_comparator": "same_real_385 + same_real_120 "
                                        "POOLED (no natF0 natural cell by "
                                        "design)"},
        "385": {"dss": "dss_same_385", "natural_comparator": "same_real_385"},
        "120": {"dss": "dss_same_120", "natural_comparator": "same_real_120"},
    },
}
DECISION_RULES = {
    "non_inferiority_margin_delta": NON_INFERIORITY_DELTA,
    "absolute_floor": ABSOLUTE_FLOOR,
    "cell_go_rule": ("(DSS_acc - Nat_acc) >= -0.15 AND DSS_acc >= 0.70, "
                     "pooled point estimates; Wilson 95% CIs and the CI of "
                     "the difference (Newcombe) reported alongside"),
    "verdicts": {
        "LAYER6_GO": "all THREE pitch conditions pass",
        "LAYER6_NO_GO": "any register fails non-inferiority (except the "
                        "385-passes-120-only-fails case)",
        "REGISTER_RESIDUAL_UNDER_LAYER6": "385 passes and ONLY 120 fails "
                                          "(licensed re-open signal for the "
                                          "demoted low-F0 work, per its own "
                                          "DR)",
    },
    "assay_validity_first": {
        "catch_compliance": f">= {CATCH_MIN}/6 per listener else session "
                            "INVALID",
        "degraded_rejection": (f">= {DEGRADED_REJECT_GATE} pooled, else "
                               "NO_VERDICT_INSENSITIVE"),
        "baseline_healthy": (f"same_real_385 pooled >= "
                             f"{BASELINE_HEALTHY_GATE}, else "
                             "NO_VERDICT_BASELINE_UNHEALTHY"),
    },
    "pilot_tag": ("PILOT_SINGLE_LISTENER / PILOT_N_BELOW_REGISTERED when "
                  "counted listeners < 5 (directional only); formal verdict "
                  "requires N >= 5 or a registered reduction decision"),
    "note_08": ("the 0.8 number does NOT appear in this DR's acceptance "
                "rules (the C3_new audit showed it was never calibrated "
                "for this paradigm); C3_new 0.7/0.8 archived as renderer-"
                "diagnostic history, no re-grading"),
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
    """Existing word-example render path (FROZEN) at arbitrary F0.

    Amendment 2: vow_ms is a parameter (default = original 150 ms
    template); clo/rel/vot stay fixed at 55/40/20 ms.
    """
    from render_audition_runtime import build_cv_trajectory, render_traj
    traj = build_cv_trajectory(onsets_b_spec, np.asarray(a44_vowel,
                                                         dtype=np.float64),
                               f0=float(f0), clo_ms=CV_CLO_MS,
                               rel_ms=CV_REL_MS, vot_ms=CV_VOT_MS,
                               vow_ms=float(vow_ms))
    y, buf, _ = render_traj(traj, f0_regime=str(int(round(f0))))
    return y, buf


def render_cv_dur_matched(a44_vowel, f0, onsets_b_spec, a_dur_s):
    """Amendment 2: render with vow_ms extended so total duration matches
    the paired A reference (clo/rel/vot fixed 55/40/20; vow clamped
    >= 80 ms).  One corrective re-render using the measured duration."""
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
        "a_ref_dur_s": round(a_dur_s, 4),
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

    # ---- degraded geometry + FDTD solver formants (construction evidence) --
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

    a19_deg, a44_deg, deg_evidence = {}, {}, {}
    for v in VOWELS:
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

    # ---- natural cuts ----
    man = json.load(open(MANIFEST, encoding="utf-8"))
    cuts = [c for c in man["cuts"] if "error" not in c]
    assert len(cuts) == 20
    by_id = {c["cut_id"]: c for c in cuts}
    for cid in CATCH_CUTS:
        assert cid in by_id, cid
    selected = {}
    for v in VOWELS:
        for c in cuts:
            if c["vowel"] == v and c["rank_within_vowel"] in (1, 2):
                selected[c["cut_id"]] = c
    assert len(selected) == 10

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

    # (a) 10 natural stims (NO shift)
    for v in VOWELS:
        for c in [c for c in cuts if c["vowel"] == v
                  and c["rank_within_vowel"] in (1, 2)]:
            y, sr = read_wav(os.path.join(BASE, c["wav"]))
            yn = match_rms(resample_linear(y, sr, SR), RMS_TARGET)
            k = ("nat", c["cut_id"])
            emit(k, yn)
            stims[k].update({
                "kind": "natural", "register": None, "vowel": v,
                "cut_id": c["cut_id"], "sha16": c["wav_sha16"],
                "f0_manifest_hz": float(c["f0_hz"]),
            })
            f0 = est_f0_pyin(vowel_span_of(c, yn), SR) or float(c["f0_hz"])
            stims[k]["f0_pyin_hz"] = round(f0, 2)
            r = f0 / float(c["f0_hz"]) if c["f0_hz"] else None
            stims[k]["f0_vs_manifest_ratio"] = (round(r, 4) if r else None)
            stims[k]["f0_natural_ok"] = bool(
                r and math.isfinite(r) and abs(r - 1.0) <= NATURAL_F0_TOL)

    # (b) 20 shifted real stims (batch-1/2 method)
    for regn in REGISTERS:
        for v in VOWELS:
            for c in [c for c in cuts if c["vowel"] == v
                      and c["rank_within_vowel"] in (1, 2)]:
                y, sr = read_wav(os.path.join(BASE, c["wav"]))
                y44 = resample_linear(y, sr, SR)
                f0_src = est_f0_pyin(vowel_span_of(c, y44), SR) \
                    or float(c["f0_hz"])
                yr, n_steps = pitch_shift_to(y44, SR, f0_src, regn)
                yr = match_rms(yr, RMS_TARGET)
                k = (f"sh{int(regn)}", c["cut_id"])
                emit(k, yr)
                stims[k].update({
                    "kind": f"shifted_{int(regn)}", "register": regn,
                    "vowel": v, "cut_id": c["cut_id"],
                    "sha16": c["wav_sha16"],
                    "f0_src_pyin_hz": round(f0_src, 2),
                    "shift_n_semitones": n_steps,
                })
                pyin_checked(k, yr, regn)

    # (c) DSS canonical renders (FROZEN path, PCF-1 carrier post Amendment 1)
    #     Amendment 2: one render PER CUT at each register, duration-matched
    #     to that cut's natural A reference (dss_same_385/120 are now
    #     per-cut: 10 stims each, not 5 per vowel).
    for f0 in REGISTERS:
        for v in VOWELS:
            for c in [c for c in cuts if c["vowel"] == v
                      and c["rank_within_vowel"] in (1, 2)]:
                a_dur = stims[("nat", c["cut_id"])]["dur_s"]
                y, buf, dm = render_cv_dur_matched(a44_cer[v], f0, spec_b,
                                                   a_dur)
                k = (f"dss{int(f0)}", c["cut_id"])
                emit(k, y)
                stims[k].update({
                    "kind": f"dss_canonical_{int(f0)}", "register": f0,
                    "vowel": v, "cut_id": c["cut_id"], "render_path":
                    "build_cv_trajectory + render_traj (word-example path, "
                    "production F0-regime aspiration map; nucleus = PCF-1 "
                    "carrier post Amendment 1; Amendment 2 duration-matched "
                    "to paired A cut via vow_ms extension)",
                    "buf_sha16": buf.sha16(), **dm,
                })
                pyin_checked(k, y, f0)

    # (d/e/f) DSS renders at per-cut natural F0: canonical / foil / degraded
    #         (Amendment 2: all duration-matched to the paired A cut)
    for v in VOWELS:
        for c in [c for c in cuts if c["vowel"] == v
                  and c["rank_within_vowel"] in (1, 2)]:
            f0 = stims[("nat", c["cut_id"])]["f0_pyin_hz"]
            a_dur = stims[("nat", c["cut_id"])]["dur_s"]
            for kind, geom in (("dssnatf0", a44_cer[v]),
                               ("dssfoil", a44_cer[FOIL_MAP[v]]),
                               ("dssdeg", a44_deg[v])):
                y, buf, dm = render_cv_dur_matched(geom, f0, spec_b, a_dur)
                k = (kind, c["cut_id"])
                emit(k, y)
                stims[k].update({
                    "kind": kind, "register": None, "vowel": v
                    if kind != "dssfoil" else FOIL_MAP[v],
                    "foil_vowel": FOIL_MAP[v] if kind != "dssnatf0" else None,
                    "degraded": kind == "dssdeg",
                    "cut_id": c["cut_id"], "render_f0_hz": f0,
                    "render_path": "build_cv_trajectory + render_traj "
                                   "(word-example path; PCF-1 carrier post "
                                   "Amendment 1; Amendment 2 duration-matched"
                                   " to paired A cut via vow_ms extension"
                                   + ("; 50% a19 interpolation toward "
                                      f"foil {FOIL_MAP[v]}"
                                      if kind == "dssdeg" else ")"),
                    "buf_sha16": buf.sha16(), **dm,
                })
                pyin_checked(k, y, f0)
    assert len(stims) == 80, f"expected 80 unique stims, got {len(stims)}"

    def prov(s):
        return {k: s.get(k) for k in
                ("wav", "kind", "register", "vowel", "foil_vowel",
                 "degraded", "cut_id", "sha16", "f0_manifest_hz",
                 "f0_pyin_hz", "f0_vs_manifest_ratio", "f0_natural_ok",
                 "f0_src_pyin_hz", "shift_n_semitones", "f0_target_hz",
                 "f0_post_pyin_hz", "f0_post_ratio", "f0_ok", "render_f0_hz",
                 "render_path", "buf_sha16", "dur_s",
                 "vow_ms", "a_ref_dur_s", "dur_x_s", "dur_delta_ms",
                 "dur_tol_ms", "dur_ok")}

    # ---- assemble 96 trials (fixed cell order; shuffled after) ----
    trials = []

    def add(group, answer, a_key, x_key, register=None):
        sa, sx = stims[a_key], stims[x_key]
        trials.append({
            "type": "layer6_ax_same_different",
            "question": "A 与 X 是同一个字吗? (Are A and X the same 字?)",
            "options": OPTIONS,
            "answer_key": answer,
            "group": group,
            "stimulus_group": group,
            "register": register,
            "audio_a": sa["wav"], "audio_x": sx["wav"],
            "provenance_a": prov(sa), "provenance_x": prov(sx),
        })

    for v in VOWELS:
        sel = [c for c in cuts if c["vowel"] == v
               and c["rank_within_vowel"] in (1, 2)]
        for c in sel:
            cid, rk = c["cut_id"], c["rank_within_vowel"]
            fc = [x for x in cuts if x["vowel"] == FOIL_MAP[v]
                  and x["rank_within_vowel"] == rk][0]
            f0 = stims[("nat", cid)]["f0_pyin_hz"]
            # B1 natural baseline
            for regn in REGISTERS:
                add(f"same_real_{int(regn)}", "same", ("nat", cid),
                    (f"sh{int(regn)}", cid), regn)
                add(f"diff_real_{int(regn)}", "different", ("nat", cid),
                    (f"sh{int(regn)}", fc["cut_id"]), regn)
            # B2 DSS canonical (Amendment 2: per-cut, duration-matched)
            add("dss_same_natf0", "same", ("nat", cid), ("dssnatf0", cid))
            add("dss_same_385", "same", ("nat", cid), ("dss385", cid), 385.0)
            add("dss_same_120", "same", ("nat", cid), ("dss120", cid), 120.0)
            # B3 DSS foil different / B4 known degraded (at the cut's F0)
            add("dss_foil_diff", "different", ("nat", cid),
                ("dssfoil", cid))
            add("degraded_diff", "different", ("nat", cid), ("dssdeg", cid))
    for cid in CATCH_CUTS:
        add("catch", "same", ("nat", cid), ("nat", cid))
    assert len(trials) == 96, f"expected 96 trials, got {len(trials)}"
    cell_counts = {}
    for t in trials:
        cell_counts[t["group"]] = cell_counts.get(t["group"], 0) + 1
    assert cell_counts == CELL_N, (cell_counts, CELL_N)

    rng = random.Random(seed)
    rng.shuffle(trials)
    for i, t in enumerate(trials):
        t["trial_id"] = f"lax_{i + 1:02d}"

    # ---- sheet (no keys; split-session markers at 48; leak-safe prose) ----
    rows_html = []
    for i, t in enumerate(trials):
        if i == SPLIT_AT:
            rows_html.append(
                "<div class='split'><h2>Part 2 of 2</h2><p>You may take a "
                "break; if you continue in another sitting, keep this page "
                "open or resume with the same file — export only once, "
                "after Part 2.</p></div>")
        opts = "".join(
            f"<label><input type='radio' name='q{i}' value='{o}'> "
            f"{'SAME 字 (同一个字)' if o == 'same' else 'DIFFERENT 字 (不同的字)'}"
            f"</label> " for o in t["options"])
        rows_html.append(
            f"<div class='trial' data-i='{i}' data-part='"
            f"{1 if i < SPLIT_AT else 2}'>"
            f"<p><b>{t['trial_id']}</b> — {t['question']}</p>"
            f"<div class='pair'>"
            f"<span class='side'>A</span>"
            f"<audio controls src=\"{t['audio_a']}\"></audio>"
            f"<span class='side'>X</span>"
            f"<audio controls src=\"{t['audio_x']}\"></audio>"
            f"</div><div class='opts'>{opts}</div></div>")
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Listening package</title>
<style>
body{{font-family:sans-serif;max-width:760px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.split{{background:#f4f4f8;padding:8px 16px;border-radius:8px;}}
.pair span.side{{display:inline-block;width:24px;font-weight:bold;}}
audio{{vertical-align:middle;margin-right:18px;}}
.opts label{{margin-right:16px;}}
</style></head><body>
<h1>Listening package (Part 1 of 2)</h1>
<p><b>96 items, order shuffled</b> · seed marker {seed} · answers export as
g1c_layer6_ax_answers.json</p>
<p><b>Instructions.</b> Each item plays two sung CV syllables (a consonant
plus a vowel), <b>A first, then X</b> — A always plays first, and X may be
at a different voice pitch, or synthesized. Decide whether <b>both are the
same 字</b> — judge the syllable as a whole (onset and vowel together,
同一个字 vs 不同的字), not by isolating the vowel. Answer by first
impression; you may replay each stimulus before answering. Some items
deliberately repeat a stimulus as itself.</p>
{''.join(rows_html)}
<p><label>Your name / listener id: <input type='text' id='listener'></label>
(required — answers without a listener id are UNATTESTED and must not be
cited)</p>
<button onclick="exportJSON()">Export answers</button>
<script>
function exportJSON(){{
  const listener=document.getElementById('listener').value.trim();
  const answers=[];
  document.querySelectorAll('.trial').forEach(d=>{{
    const i=+d.dataset.i;
    const sel=d.querySelector('input:checked');
    answers.push({{trial_index:i, answer: sel?sel.value:null}});
  }});
  const blob=new Blob([JSON.stringify({{
    answers, ts:new Date().toISOString(), listener: listener||null,
    semantic:'LAYER6_AX_RUN', seed_marker:{seed}
  }},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_layer6_ax_answers.json';
  a.click();
}}
</script>
</body></html>"""
    sheet_path = os.path.join(PKG, "g1c_layer6_ax.html")
    with open(sheet_path, "w", encoding="utf-8") as f:
        f.write(html)

    # ---- keys in a SEPARATED directory ----
    keys_path = os.path.join(KEYS_DIR, "g1c_layer6_ax_keys.json")
    with open(keys_path, "w", encoding="utf-8") as f:
        json.dump({
            "seed": seed,
            "semantic_label": "LAYER6_AX_RUN",
            "keys_separated_from_sheet": True,
            "sheet": "rq_gt_pair/layer6_ax/g1c_layer6_ax.html",
            "governing_dr": GOVERNING_DR,
            "pre_registration_frozen_before_listening": True,
            "cell_n_registered": CELL_N,
            "primary_endpoint": PRIMARY_ENDPOINT,
            "decision_rules": DECISION_RULES,
            "provenance_rule": ("answers must declare BOTH ts and listener "
                                "(SS12); UNATTESTED evidence must not be "
                                "cited as human evidence"),
            "stimulus_design": {
                "selected_cuts": sorted(selected),
                "foil_map": FOIL_MAP,
                "foil_pairing_rule": "rank-k cut of vowel v pairs with the "
                                     "rank-k cut of foil(v)",
                "catch_cuts": CATCH_CUTS,
                "split_session": {"marker_at_trial": SPLIT_AT,
                                  "parts": [1, 2]},
                "duration_matching_amendment2": {
                    "rule": ("every DSS-origin X stimulus duration-matched "
                             "to its paired A reference within max(10% of "
                             "dur_A, 30 ms) via vow_ms extension "
                             "(clo/rel/vot fixed 55/40/20 ms, vow >= 80 ms)"),
                    "per_trial_fields": ["provenance_x.vow_ms",
                                         "provenance_x.a_ref_dur_s",
                                         "provenance_x.dur_x_s",
                                         "provenance_x.dur_delta_ms",
                                         "provenance_x.dur_tol_ms",
                                         "provenance_x.dur_ok"],
                },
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
                        "PCF-1 a19_cm2 vectors; a44_deg = clip(B44@a19_deg, "
                        "5e-6, 2e-3)",
                "solver_formant_evidence": deg_evidence,
            },
            "trials": trials,
        }, f, indent=1, ensure_ascii=False)

    # ---- verification ----
    dss_all = [s for s in stims.values() if s["kind"].startswith("dss")]
    shifted = [s for s in stims.values() if s["kind"].startswith("shifted")]
    naturals = [s for s in stims.values() if s["kind"] == "natural"]
    f0_ok_all = [s["f0_ok"] for s in dss_all + shifted]
    ratios = [s["f0_post_ratio"] for s in dss_all + shifted
              if s.get("f0_post_ratio")]
    nat_ok = [s["f0_natural_ok"] for s in naturals]

    leak_tokens = ["real", "render", "cut", "floor", "120", "385", "shift",
                   "natural", "foil", "catch", "dss", "degraded", "kind",
                   "group", "answer_key", "provenance", "source", "same_",
                   "diff_", "part 2 of 2"] if False else [
        "real", "render", "cut", "floor", "120", "385", "shift", "natural",
        "foil", "catch", "dss", "degrad", "kind", "group", "answer_key",
        "provenance", "source", "same_real", "diff_real", "dss_"]
    id_leaks = []
    for t in trials:
        for tok in leak_tokens:
            if tok in t["trial_id"].lower():
                id_leaks.append((t["trial_id"], tok))
            for k in ("audio_a", "audio_x"):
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
                   for v in VOWELS}

    # ---- Amendment 2 duration verification: per-group A vs X table ----
    DSS_GROUPS = ["dss_same_natf0", "dss_same_385", "dss_same_120",
                  "dss_foil_diff", "degraded_diff"]
    dur_table = {}
    for grp in DSS_GROUPS:
        rows = [t for t in trials if t["group"] == grp]
        px = [t["provenance_x"] for t in rows]
        pa = [t["provenance_a"] for t in rows]
        dur_table[grp] = {
            "n": len(rows),
            "dur_a_min_s": min(p["dur_s"] for p in pa),
            "dur_a_max_s": max(p["dur_s"] for p in pa),
            "dur_x_min_s": min(p["dur_x_s"] for p in px),
            "dur_x_max_s": max(p["dur_x_s"] for p in px),
            "abs_delta_ms_min": min(abs(p["dur_delta_ms"]) for p in px),
            "abs_delta_ms_max": max(abs(p["dur_delta_ms"]) for p in px),
            "tol_rule": ("|dur_X - dur_A| <= max(10% of dur_A, 30 ms) "
                         "(Amendment 2)"),
            "n_ok": sum(1 for p in px if p["dur_ok"]),
            "all_ok": all(p["dur_ok"] for p in px),
            "vow_ms_min": min(p["vow_ms"] for p in px),
            "vow_ms_max": max(p["vow_ms"] for p in px),
        }
    dur_all_ok = all(dur_table[g]["all_ok"] for g in DSS_GROUPS)

    payload = {
        "gate": "LAYER-6 AX joint-unit ACCEPTANCE package readiness "
                "(Ruling A; DR " + GOVERNING_DR + "; NOT scored here)",
        "status": "READY_FOR_HUMAN_LISTENING" if (
            audio_ok and n_wavs == 80 and not id_leaks and not html_leaks
            and all(f0_ok_all) and all(nat_ok) and all(deg_between.values())
            and dur_all_ok)
            else "BLOCKED",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": HEAD,
        "layer6_redefinition": {
            "name": "Layer 6 — Human Linguistic Identity",
            "primary_acceptance_assay": "AX Joint-Unit (same-different), "
                                        "syllable/字 level",
            "diagnostic_assay": "C3_new isolated-vowel 5-AFC — renderer "
                                "diagnostic ONLY (0.7/0.8 archived, no "
                                "re-grading, no Layer-6 acceptance duty)",
            "proposition_under_test": "Whether this executable joint "
                                      "pronunciation object is still "
                                      "recognized by normal listeners as "
                                      "the target linguistic unit (字)",
            "theoretical_100_rule": "the canonical joint pronunciation "
                                    "object's target identity is defined "
                                    "as 100% preserved; finite-sample "
                                    "experiments demonstrate NO systematic "
                                    "identity loss beyond tolerance vs "
                                    "the natural canonical reference — "
                                    "never 'all listeners 100%'",
            "three_reference_lines": ["natural baseline (real sung CV "
                                      "cuts)", "DSS canonical renders",
                                      "known degraded (50% geometry "
                                      "interpolation toward the "
                                      "pre-registered foil)"],
            "end_state": "pre-register -> multi-listener -> formal "
                         "GO/NO-GO; runtime evolution path 字/syllable -> "
                         "word -> sentence -> singing",
        },
        "pre_registration": {
            "governing_dr": GOVERNING_DR,
            "frozen_before_any_listening": True,
            "items": ["PR-1 test objects", "PR-2 task definition",
                      "PR-3 pitch conditions", "PR-4 token counts/blocks",
                      "PR-5 listeners", "PR-6 randomization",
                      "PR-7 catch trials", "PR-8 exclusion criteria",
                      "PR-9 primary endpoint", "PR-10 statistical test",
                      "PR-11 GO/NO-GO rules", "PR-12 archival"],
        },
        "n_trials": len(trials),
        "n_unique_stims": len(stims),
        "groups": cell_counts,
        "amendment_2": {
            "title": "Duration-matched DSS stimuli (2026-10-06, principal "
                     "listener defect report)",
            "dr_section": GOVERNING_DR + " Amendment 2",
            "change": ("ALL 50 DSS-origin X stimuli re-rendered with vow_ms "
                       "extended so total duration matches the paired A "
                       "reference within max(10% of dur_A, 30 ms); "
                       "clo/rel/vot fixed 55/40/20 ms, vow clamped >= 80 ms; "
                       "dss_same_385/120 are now per-cut (10 each); F0 "
                       "conditions unchanged; degraded keeps 50% "
                       "interpolation at the new durations; renderer FROZEN"),
            "archived_pilot": ("listener 001 pilot session (head c09096d, "
                               "answers file already committed) stands as "
                               "PILOT_UNDER_DEFECTIVE_STIMULI — NOT deleted; "
                               "re-pilot uses a fresh seed so the answers "
                               "file cannot collide"),
        },
        "sheet": "rq_gt_pair/layer6_ax/g1c_layer6_ax.html",
        "keys": "rq_gt_pair/layer6_ax_keys/g1c_layer6_ax_keys.json",
        "keys_separated_from_sheet": True,
        "export_filename": "g1c_layer6_ax_answers.json",
        "seed": seed,
        "seed_rule": ("fresh seed per listener session (--seed); the "
                      "shipped package carries the default seed"),
        "listener_rule": ("listener-id REQUIRED at export; listener 001 "
                          "(principal) may run first, tagged "
                          "PILOT_SINGLE_LISTENER, directional; formal "
                          "verdict requires N >= 5 or a registered "
                          "reduction decision; no answer-sheet reuse"),
        "split_session": {"marker_at_trial": SPLIT_AT,
                          "parts": [1, 2], "reason": "96 > 60 trials"},
        "construction": {
            "dss_canonical": ("word-example render path (build_cv_trajectory"
                              " + render_traj, production F0-regime "
                              "aspiration map) at 385 / 120 Hz and at each "
                              "cut's pyin F0; nucleus = PCF-1 carrier post "
                              "Amendment 1; RENDERER FROZEN"),
            "dss_degraded": ("a19 50% interpolation toward the "
                             "pre-registered foil; same render path at the "
                             "cut's pyin F0"),
            "natural": ("manifest-v2 cuts, resampled 44100, RMS 0.10, NO "
                        "shift"),
            "shifted": ("batch-1/2 method (librosa pitch_shift, duration "
                        "preserved, pyin vowel-span source, +/-24 st clip, "
                        "RMS 0.10)"),
        },
        "degraded_construction_evidence": deg_evidence,
        "degraded_between_check": (f"{sum(deg_between.values())}/5 vowels "
                                   "with degraded solver F1 AND F2 between "
                                   "the canonical/foil endpoints (+/-10% of "
                                   "endpoint span)"),
        "verification": {
            "audio_files_exist_and_serve": audio_ok,
            "n_wavs_on_disk": n_wavs,
            "f0_residual_rule": f"|pyin_post/target - 1| <= {F0_RATIO_TOL} "
                                "for ALL DSS renders + shifted stims",
            "f0_ok_fraction": f"{sum(f0_ok_all)}/{len(f0_ok_all)}",
            "f0_ratio_min": min(ratios) if ratios else None,
            "f0_ratio_max": max(ratios) if ratios else None,
            "natural_no_shift_ok": f"{sum(nat_ok)}/{len(nat_ok)}",
            "duration_matching_amendment2": dur_table,
            "duration_matching_all_ok": dur_all_ok,
            "leak_check_ids_filenames": ("0 leaks" if not id_leaks
                                         else id_leaks),
            "leak_check_whole_sheet": ("0 leaks" if not html_leaks
                                       else f"tokens present: {html_leaks}"),
        },
        "claim_bound": ("no verdict until the pre-registered panel listens "
                        "and score_g1c_real_syl_120.py --package layer6 "
                        "computes the frozen rules; the principal may run "
                        "first as PILOT_SINGLE_LISTENER (directional)"),
        "prior_packages_untouched": True,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("trials", len(trials), "->", payload["sheet"])
    print("unique stims:", len(stims), "groups:", cell_counts)
    print("keys (separated dir) ->", keys_path)
    print("ready-out ->", OUT)
    print("status:", payload["status"])
    print("f0 residual ok:", payload["verification"]["f0_ok_fraction"],
          "ratio range", payload["verification"]["f0_ratio_min"], "-",
          payload["verification"]["f0_ratio_max"])
    print("degraded between check:",
          payload["degraded_between_check"])
    print("Amendment 2 duration matching:")
    for g, d in dur_table.items():
        print(f"  {g:16s} A {d['dur_a_min_s']:.3f}-{d['dur_a_max_s']:.3f}s "
              f"X {d['dur_x_min_s']:.3f}-{d['dur_x_max_s']:.3f}s "
              f"|d| {d['abs_delta_ms_min']:.1f}-{d['abs_delta_ms_max']:.1f}ms"
              f" tol<= {d['tol_rule'].split('<= ')[-1][:5]}ms ok "
              f"{d['n_ok']}/{d['n']} vow {d['vow_ms_min']}-"
              f"{d['vow_ms_max']}ms")
    print("leak ids/files:", payload["verification"]
          ["leak_check_ids_filenames"])
    print("leak sheet:", payload["verification"]["leak_check_whole_sheet"])
    return 0 if payload["status"] == "READY_FOR_HUMAN_LISTENING" else 1


if __name__ == "__main__":
    raise SystemExit(main())
