# -*- coding: utf-8 -*-
"""build_real_syl_ax: SYLLABLE AX (same-different) joint-unit listening
package -- the redesigned instrument per
docs/design/DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md.

Motivation (README 2026-10-05 PRINCIPAL LISTENER FEEDBACK): the 5-AFC
syllable instrument measured holistic joint-unit (字) discrimination while
scoring vowel identity; its natural ceiling (0.75) sat below the 0.8 bar at
every register.  This package makes the joint unit the INTENDED strategy:
each trial plays A (always first) then X; the listener answers SAME 字
(同一个字) or DIFFERENT 字 (不同的字).  Chance = 0.5 (balanced
same/different), no 5-option guessing floor.

Cells (54 trials, single sheet, DR section 3):
  same_real   (natural_i, shift_385(i)) x10 + (natural_i, shift_120(i)) x10
  diff_real   (natural_i, shift_385(foil(i))) x10 + (natural_i,
              shift_120(foil(i))) x10  -- foil map PRE-REGISTERED from the
              observed 5-AFC confusion axes: a->e, e->i, i->e, u->o, o->u;
              rank-k cut of vowel v pairs with the rank-k cut of foil(v)
  catch       (natural_i, natural_i) identical token x4 (rank-1 cuts of
              vowels a, u, e, o; recorded in keys) -- answer SAME; basic
              task compliance
  same_render (syl_v_385, syl_v_120) x5 -- reported separately, NOT in the
  diff_render (syl_v_385, syl_w_120) x5    verdict (w = foil(v))

The 10 real cuts (2/vowel, DR section 3.1): per vowel the batch-1 rank-1
cut + the rank-2 cut of real_syl_manifest_v2.json.

Shift methods reused verbatim from batch-1/2 (build_real_syl_expand_package):
librosa pitch_shift, duration preserved, shift source = pyin vowel-span
median F0, +/-24 st clip, then RMS 0.10; post-shift pyin verified
|ratio-1| <= 0.08 for ALL shifted stimuli.  Natural stims: NO shift
(natural-control method), pyin vs manifest F0 cross-checked.

PRE-REGISTRATION: the interpretation bands (DR section 5) are pinned in the
ready-out (rq_g1c_real_syl_ax_ready_out.json) and the keys JSON BEFORE any
scoring; mirrored verbatim in score_g1c_real_syl_120.py --package ax:
    acc(nat->120) >= 0.8 AND |acc(nat->120)-acc(nat->385)| <= 0.15
                               -> REGISTER_ROBUST_UNDER_AX
    acc(nat->120) <= 0.5        -> REGISTER_RESIDUAL_UNDER_AX
    else                        -> DIRECTIONAL_NO_VERDICT
  discrimination gate: real diff-pair rejection >= 0.6 overall, else the
  verdict downgrades to DIRECTIONAL_NO_VERDICT regardless.
  chance = 0.5; catch compliance 4/4 else execution invalid.

SS12 audit rules honored (batch-1/2 conventions unchanged):
  * keys JSON in a SEPARATE directory (rq_gt_pair/real_syl_ax_keys/) with
    per-trial group {same_real, diff_real, catch, same_render, diff_render},
    register, source shas, shift amounts, post-shift pyin ratios
  * answers export requires a listener field + ts; UNATTESTED evidence must
    not be cited as human
  * trial ids + audio filenames NEUTRAL (rax_NN / stim_XX); sheet prose and
    export filename g1c_syl_ax_answers.json free of kind/register tokens
    (whole-file leak check 0)
  * NOT scored here -- the principal listens LATER; the scorer
    (score_g1c_real_syl_120.py --package ax) computes the pinned bands.

Prior packages (real_syl_120/, real_syl_expand/, real_syl_natural/) are NOT
touched.

Writes:
  rq_gt_pair/real_syl_ax/g1c_real_syl_ax.html      (sheet; no keys)
  rq_gt_pair/real_syl_ax/stim_XX.wav               (40 neutral wavs)
  rq_gt_pair/real_syl_ax_keys/g1c_real_syl_ax_keys.json
  rq_g1c_real_syl_ax_ready_out.json                (READY_FOR_HUMAN_LISTENING)

Run:  python -X utf8 build_real_syl_ax.py
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import wave
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402  (pyin; the
# batch-1 F0 instrument -- HPS octave-halves on these sung corpus cuts)
from build_real_syl_expand_package import (  # noqa: E402  (batch-1/2 methods
    match_rms, pitch_shift_to, read_wav, resample_linear, write_wav)  # reused

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "real_syl_ax")
KEYS_DIR = os.path.join(GT, "real_syl_ax_keys")
MANIFEST = os.path.join(GT, "real_syl", "real_syl_manifest_v2.json")
SYLDIR = os.path.join(GT, "c3syl")
OUT = os.path.join(BASE, "rq_g1c_real_syl_ax_ready_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
SR = 44100
REGISTERS = [385.0, 120.0]
RMS_TARGET = 0.10
SEED = 20261013            # fresh shuffle seed (20261010/11/12 used before)
HEAD = "d6faccc"
GOVERNING_DR = ("docs/design/"
                "DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md")
F0_RATIO_TOL = 0.08        # |pyin_post / target - 1| <= 0.08
NATURAL_F0_TOL = 0.08      # natural stim vs manifest F0 (no shift -> bug check)

# ---- PRE-REGISTERED stimulus design (DR sections 3.1-3.3) ----
FOIL_MAP = {"a": "e", "e": "i", "i": "e", "u": "o", "o": "u"}
CATCH_VOWELS = ["a", "u", "e", "o"]   # catch = rank-1 cuts of these vowels
OPTIONS = ["same", "different"]

# ---- PRE-REGISTERED interpretation bands (DR section 5; pinned BEFORE any
# scoring; mirrored verbatim in score_g1c_real_syl_120.py --package ax) ----
PRE_REGISTERED_BANDS = {
    "role": ("redesigned syllable listening instrument (same-different AX, "
             "joint-unit task) per " + GOVERNING_DR + " -- pinned BEFORE "
             "any scoring; mirrored in score_g1c_real_syl_120.py "
             "--package ax."),
    "task": ("A plays first, X second; listener answers SAME 字 (同一个字) "
             "or DIFFERENT 字 (不同的字); the joint unit (onset+vowel as one "
             "perceptual 字) is the explicit target of judgment; X may be "
             "at a different voice pitch"),
    "primary_endpoint": ("real same-pair acceptance rate per register: "
                         "acc(nat->120) vs acc(nat->385), n=10 per cell; "
                         "renders reported separately, NOT in the verdict"),
    "chance": 0.5,
    "bar_same_accept": 0.8,
    "gradient_tolerance": 0.15,
    "residual_ceiling": 0.5,
    "discrimination_gate": 0.6,
    "verdicts": {
        "REGISTER_ROBUST_UNDER_AX": (
            "acc(nat->120) >= 0.8 AND |acc(nat->120)-acc(nat->385)| <= "
            "0.15: the 字 survives at 120 when the task matches the joint "
            "unit; syllable-level @120 claims revive UNDER THIS INSTRUMENT "
            "(a separate recalibration note maps the old 0.8 bar)"),
        "REGISTER_RESIDUAL_UNDER_AX": (
            "acc(nat->120) <= 0.5: register effect confirmed under a valid "
            "joint-unit instrument -> the demoted low-F0 realization work "
            "reopens as a CANDIDATE (its own DR still required; "
            "geometry-value re-derivation first instrument per the 19->44 "
            "experiment)"),
        "DIRECTIONAL_NO_VERDICT": (
            "otherwise: report the gradient acc(nat->385) vs acc(nat->120) "
            "honestly; no register claim either way"),
    },
    "discrimination_gate_rule": (
        "real different-pair rejection rate (n=20) must be >= 0.6; below "
        "it the instrument is insensitive and the verdict downgrades to "
        "DIRECTIONAL_NO_VERDICT regardless of the band above"),
    "execution_rule": ("54/54 answered AND catch compliance 4/4 SAME and "
                       "ATTESTED provenance (listener+ts) required, else "
                       "NO_VERDICT_EXECUTION_INVALID (rates still "
                       "reported)"),
    "note": ("chance = 0.5 (balanced same/different); all rates "
             "directional, single listener, n=10 per real cell + 4 "
             "catches (DR section 5 claim bound)"),
}


def main() -> int:
    os.makedirs(PKG, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)
    man = json.load(open(MANIFEST, encoding="utf-8"))
    cuts = [c for c in man["cuts"] if "error" not in c]
    assert len(cuts) == 20, f"manifest v2 must carry 20 cuts, got {len(cuts)}"

    # the 10 selected cuts: rank-1 (batch-1) + rank-2 per vowel (DR section
    # 3.1, recorded verbatim)
    by_vr = {}
    for c in cuts:
        by_vr.setdefault(c["vowel"], {})[c["rank_within_vowel"]] = c
    selected = {}   # cut_id -> cut
    for v in VOWELS:
        for rank in (1, 2):
            c = by_vr[v][rank]
            selected[c["cut_id"]] = c
    assert len(selected) == 10

    # ---- build the 40 unique stimulus wavs ----
    stims = {}      # stim_key -> dict(wav, ...)
    stim_counter = 0

    def vowel_span_of(c, y):
        v0c = c["vowel_span_src_s"][0] - c["cut_times_src_s"][0]
        v1c = c["vowel_span_src_s"][1] - c["cut_times_src_s"][0]
        return y[max(0, int(v0c * SR)):int(v1c * SR)]

    # 10 natural stims (NO shift -- natural-control method)
    for v in VOWELS:
        for rank in (1, 2):
            c = by_vr[v][rank]
            y, sr = read_wav(os.path.join(BASE, c["wav"]))
            y44 = resample_linear(y, sr, SR)
            yn = match_rms(y44, RMS_TARGET)      # NO pitch shift anywhere
            f0_nat = est_f0_pyin(vowel_span_of(c, yn), SR)
            if f0_nat is None:
                f0_nat = float(c["f0_hz"])
            ratio = (f0_nat / float(c["f0_hz"])
                     if c["f0_hz"] and math.isfinite(f0_nat) else None)
            stim_counter += 1
            name = f"stim_{stim_counter:02d}.wav"
            write_wav(os.path.join(PKG, name), yn, SR)
            stims[("nat", c["cut_id"])] = {
                "wav": name, "kind": "natural", "register": None,
                "vowel": v, "cut_id": c["cut_id"], "sha16": c["wav_sha16"],
                "f0_src_pyin_hz": round(f0_nat, 2),
                "shift_n_semitones": None,
                "f0_post_pyin_hz": None, "f0_post_ratio": None,
                "f0_vs_manifest_ratio": (round(ratio, 4)
                                         if ratio and math.isfinite(ratio)
                                         else None),
                "f0_natural_ok": bool(ratio and math.isfinite(ratio)
                                      and abs(ratio - 1.0) <= NATURAL_F0_TOL),
                "dur_s": round(yn.size / SR, 3),
            }

    # 20 shifted stims (batch-1/2 shift method)
    for reg in REGISTERS:
        for v in VOWELS:
            for rank in (1, 2):
                c = by_vr[v][rank]
                y, sr = read_wav(os.path.join(BASE, c["wav"]))
                y44 = resample_linear(y, sr, SR)
                f0_src = est_f0_pyin(vowel_span_of(c, y44), SR)
                if f0_src is None:
                    f0_src = float(c["f0_hz"])
                yreg, n_steps = pitch_shift_to(y44, SR, f0_src, reg)
                yreg = match_rms(yreg, RMS_TARGET)
                stim_counter += 1
                name = f"stim_{stim_counter:02d}.wav"
                write_wav(os.path.join(PKG, name), yreg, SR)
                f0_post = est_f0_pyin(yreg, SR)   # whole stim (batch-2 check)
                ratio = (f0_post / reg if (f0_post and math.isfinite(f0_post)
                                           and reg > 0) else None)
                stims[(f"sh{int(reg)}", c["cut_id"])] = {
                    "wav": name, "kind": f"shifted_{int(reg)}",
                    "register": reg, "vowel": v, "cut_id": c["cut_id"],
                    "sha16": c["wav_sha16"],
                    "f0_src_pyin_hz": round(f0_src, 2),
                    "shift_n_semitones": n_steps,
                    "f0_post_pyin_hz": (round(f0_post, 2)
                                        if f0_post and math.isfinite(f0_post)
                                        else None),
                    "f0_post_ratio": (round(ratio, 4)
                                      if ratio and math.isfinite(ratio)
                                      else None),
                    "f0_post_ok": bool(ratio and math.isfinite(ratio)
                                       and abs(ratio - 1.0) <= F0_RATIO_TOL),
                    "dur_s": round(yreg.size / SR, 3),
                }

    # 10 render stims (字辨, copied + resampled + RMS, no shift)
    for reg in REGISTERS:
        for v in VOWELS:
            src = os.path.join(SYLDIR, f"syl_{v}_{int(reg)}.wav")
            y, sr = read_wav(src)
            y44 = resample_linear(y, sr, SR)
            yr = match_rms(y44, RMS_TARGET)
            stim_counter += 1
            name = f"stim_{stim_counter:02d}.wav"
            write_wav(os.path.join(PKG, name), yr, SR)
            stims[(f"render{int(reg)}", v)] = {
                "wav": name, "kind": f"render_{int(reg)}", "register": reg,
                "vowel": v, "cut_id": None, "sha16": None,
                "source": f"rq_gt_pair/c3syl/syl_{v}_{int(reg)}.wav",
                "shift_n_semitones": None, "f0_src_pyin_hz": None,
                "f0_post_pyin_hz": None, "f0_post_ratio": None,
                "dur_s": round(yr.size / SR, 3),
            }
    assert len(stims) == 40, f"expected 40 unique stims, got {len(stims)}"

    def prov(s):
        return {k: s[k] for k in
                ("wav", "kind", "register", "vowel", "cut_id", "sha16",
                 "source", "f0_src_pyin_hz", "shift_n_semitones",
                 "f0_post_pyin_hz", "f0_post_ratio", "f0_vs_manifest_ratio",
                 "f0_natural_ok", "f0_post_ok", "dur_s") if k in s}

    # ---- assemble the 54 trials (fixed cell order; shuffled later) ----
    trials = []

    def add(group, answer, a_key, x_key, vowel_a, vowel_x, register,
            cut_a=None, cut_x=None):
        sa, sx = stims[a_key], stims[x_key]
        trials.append({
            "type": "same_different_ax",
            "question": "A 与 X 是同一个字吗? (Are A and X the same 字?)",
            "options": OPTIONS,
            "answer_key": answer,            # keys only
            "group": group,                  # keys only
            "stimulus_group": group,
            "register": register,            # X-side register of the pair
            "vowel_a": vowel_a, "vowel_x": vowel_x,
            "cut_a": cut_a, "cut_x": cut_x,
            "audio_a": sa["wav"], "audio_x": sx["wav"],
            "provenance_a": prov(sa), "provenance_x": prov(sx),
        })

    for c in cuts:
        if c["cut_id"] not in selected:
            continue
        v = c["vowel"]
        # SAME-字 real: same token, only register differs
        for reg in REGISTERS:
            add("same_real", "same", ("nat", c["cut_id"]),
                (f"sh{int(reg)}", c["cut_id"]), v, v, reg,
                c["cut_id"], c["cut_id"])
        # DIFFERENT-字 real: foil cut of foil(v), same rank
        fc = by_vr[FOIL_MAP[v]][c["rank_within_vowel"]]
        for reg in REGISTERS:
            add("diff_real", "different", ("nat", c["cut_id"]),
                (f"sh{int(reg)}", fc["cut_id"]), v, FOIL_MAP[v], reg,
                c["cut_id"], fc["cut_id"])

    # catch: identical token, answer SAME (rank-1 cuts of CATCH_VOWELS)
    for v in CATCH_VOWELS:
        c = by_vr[v][1]
        add("catch", "same", ("nat", c["cut_id"]), ("nat", c["cut_id"]),
            v, v, None, c["cut_id"], c["cut_id"])

    # renders (reported separately, NOT in the verdict)
    for v in VOWELS:
        add("same_render", "same", ("render385", v), ("render120", v),
            v, v, 120.0)
        w = FOIL_MAP[v]
        add("diff_render", "different", ("render385", v), ("render120", w),
            v, w, 120.0)

    assert len(trials) == 54, f"expected 54 trials, got {len(trials)}"
    rng = random.Random(SEED)
    rng.shuffle(trials)
    for i, t in enumerate(trials):
        t["trial_id"] = f"rax_{i + 1:02d}"   # neutral ids, assigned post-shuffle

    # ---- sheet (no keys here; prose free of kind/register tokens) ----
    rows_html = []
    for i, t in enumerate(trials):
        opts = "".join(
            f"<label><input type='radio' name='q{i}' value='{o}'> "
            f"{'SAME 字 (同一个字)' if o == 'same' else 'DIFFERENT 字 (不同的字)'}"
            f"</label> " for o in t["options"])
        rows_html.append(
            f"<div class='trial' data-i='{i}'>"
            f"<p><b>{t['trial_id']}</b> — {t['question']}</p>"
            f"<div class='pair'>"
            f"<span class='side'>A</span>"
            f"<audio controls src=\"{t['audio_a']}\"></audio>"
            f"<span class='side'>X</span>"
            f"<audio controls src=\"{t['audio_x']}\"></audio>"
            f"</div>"
            f"<div class='opts'>{opts}</div></div>")

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Syllable listening package</title>
<style>
body{{font-family:sans-serif;max-width:760px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.pair span.side{{display:inline-block;width:24px;font-weight:bold;}}
audio{{vertical-align:middle;margin-right:18px;}}
.opts label{{margin-right:16px;}}
</style></head><body>
<h1>Syllable listening package</h1>
<p><b>task:</b> same-different judgment on sung CV syllables · 54 items,
order shuffled · <b>for the principal's listen — NOT scored, no gate
verdict</b></p>
<p><b>Instructions.</b> Each item plays two sung CV syllables (a consonant
plus a vowel), <b>A first, then X</b> — A always plays first, and X may be
sung at a different voice pitch. Decide whether <b>both are the same 字</b>
— judge the syllable as a whole (onset and vowel together, 同一个字 vs
不同的字), not by isolating the vowel. Answer by first impression; you may
replay each stimulus before answering.</p>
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
    semantic:'SYLLABLE_AX_RUN'
  }},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_syl_ax_answers.json';
  a.click();
}}
</script>
</body></html>"""
    sheet_path = os.path.join(PKG, "g1c_real_syl_ax.html")
    with open(sheet_path, "w", encoding="utf-8") as f:
        f.write(html)

    # ---- keys in a SEPARATE directory (SS12 audit requirement) ----
    keys_path = os.path.join(KEYS_DIR, "g1c_real_syl_ax_keys.json")
    with open(keys_path, "w", encoding="utf-8") as f:
        json.dump({
            "seed": SEED,
            "semantic_label": "SYLLABLE_AX_RUN",
            "keys_separated_from_sheet": True,
            "sheet": "rq_gt_pair/real_syl_ax/g1c_real_syl_ax.html",
            "provenance_rule": ("answers must declare BOTH ts and listener "
                                "(score_ep12p-style); UNATTESTED / colocated "
                                "evidence must not be cited as human evidence"),
            "pre_registered_bands": PRE_REGISTERED_BANDS,
            "stimulus_design": {
                "governing_dr": GOVERNING_DR,
                "selected_cuts": [by_vr[v][r]["cut_id"] for v in VOWELS
                                  for r in (1, 2)],
                "foil_map": FOIL_MAP,
                "foil_pairing_rule": ("rank-k cut of vowel v pairs with the "
                                      "rank-k cut of foil(v); all vowels have "
                                      "only their 2 selected cuts as foil "
                                      "sources"),
                "catch_cuts": [by_vr[v][1]["cut_id"] for v in CATCH_VOWELS],
                "render_pairs": (
                    "same_render (syl_v_385, syl_v_120) x5; diff_render "
                    "(syl_v_385, syl_w_120) x5 with the same foil map; "
                    "reported separately, NOT in the verdict"),
            },
            "trials": trials,
        }, f, indent=1, ensure_ascii=False)

    # ---- verification (this build; the sheet is NOT scored here) ----
    shifted = [s for s in stims.values() if s["kind"].startswith("shifted")]
    ratio_ok = [s["f0_post_ok"] for s in shifted]
    ratios = [s["f0_post_ratio"] for s in shifted if s["f0_post_ratio"]]
    naturals = [s for s in stims.values() if s["kind"] == "natural"]
    nat_ok = [s["f0_natural_ok"] for s in naturals]
    nat_ratios = [s["f0_vs_manifest_ratio"] for s in naturals
                  if s["f0_vs_manifest_ratio"]]

    # leak check: trial ids + filenames must not carry kind/register tokens;
    # stricter: the whole sheet must not either
    leak_tokens = ["real", "render", "cut", "floor", "120", "385", "shift",
                   "natural", "foil", "catch", "same_real", "diff_real",
                   "same_render", "diff_render", "kind", "group",
                   "answer_key", "provenance", "source"]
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

    # every wav exists, readable, non-empty; 40 files on disk
    audio_ok = True
    for s in stims.values():
        try:
            with wave.open(os.path.join(PKG, s["wav"]), "rb") as w:
                if w.getnframes() <= 0:
                    audio_ok = False
        except Exception:
            audio_ok = False
    n_wavs = len([f for f in os.listdir(PKG) if f.endswith(".wav")])

    groups = {}
    for t in trials:
        groups[t["group"]] = groups.get(t["group"], 0) + 1
    reg_split = {}
    for t in trials:
        if t["group"] in ("same_real", "diff_real"):
            key = (t["group"], int(t["register"]))
            reg_split[key] = reg_split.get(key, 0) + 1

    payload = {
        "gate": "syllable AX (same-different) joint-unit listening package "
                "readiness (redesigned instrument per " + GOVERNING_DR +
                "; NOT scored here)",
        "status": "READY_FOR_HUMAN_LISTENING" if (
            audio_ok and n_wavs == 40 and not id_leaks and not html_leaks
            and all(ratio_ok) and all(nat_ok)) else "BLOCKED",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": HEAD,
        "n_trials": len(trials),
        "n_unique_stims": len(stims),
        "groups": groups,
        "real_register_split": {f"{g}_{r}": n for (g, r), n in
                                sorted(reg_split.items())},
        "sheet": "rq_gt_pair/real_syl_ax/g1c_real_syl_ax.html",
        "keys": "rq_gt_pair/real_syl_ax_keys/g1c_real_syl_ax_keys.json",
        "keys_separated_from_sheet": True,
        "export_filename": "g1c_syl_ax_answers.json",
        "seed": SEED,
        "governing_dr": GOVERNING_DR,
        "manifest": "rq_gt_pair/real_syl/real_syl_manifest_v2.json",
        "pre_registered_bands": PRE_REGISTERED_BANDS,
        "stimulus_design": {
            "selected_cuts": [by_vr[v][r]["cut_id"] for v in VOWELS
                              for r in (1, 2)],
            "foil_map": FOIL_MAP,
            "foil_pairings_actual": [
                {"a_cut": by_vr[v][r]["cut_id"], "a_vowel": v,
                 "foil_cut": by_vr[FOIL_MAP[v]][r]["cut_id"],
                 "foil_vowel": FOIL_MAP[v]}
                for v in VOWELS for r in (1, 2)],
            "catch_cuts": [by_vr[v][1]["cut_id"] for v in CATCH_VOWELS],
            "sheet_instructions_disclose": ("sung CV syllables; A always "
                                            "first; X may be at a different "
                                            "voice pitch; question is "
                                            "whether both are the same 字 "
                                            "(onset+vowel judged as one "
                                            "unit) -- no hidden structure"),
        },
        "provenance_rule": ("listener + ts required at scoring "
                            "(SS12/score_ep12p-style); not scored here — the "
                            "principal listens LATER; no gate verdict"),
        "construction": {
            "natural": ("manifest-v2 cuts read, resampled 44100, RMS-matched "
                        "0.10, NO pitch shift (natural-control method)"),
            "shifted": ("librosa.effects.pitch_shift to 385/120 Hz, duration "
                        "preserved (batch-1 method; F0 source = pyin "
                        "vowel-span median), shift clip +/-24 st, RMS 0.10"),
            "renders": ("字辨 rq_gt_pair/c3syl/syl_{v}_{reg}.wav, resampled "
                        "44100, RMS-matched 0.10, neutral filenames"),
        },
        "verification": {
            "audio_files_exist_and_serve": audio_ok,
            "n_wavs_on_disk": n_wavs,
            "shift_residual_rule": (f"|pyin_post/register - 1| <= "
                                    f"{F0_RATIO_TOL} (pyin, whole stim; "
                                    f"batch-2 check)"),
            "shift_residual_ok_fraction": f"{sum(ratio_ok)}/{len(ratio_ok)}",
            "f0_post_ratio_min": min(ratios) if ratios else None,
            "f0_post_ratio_max": max(ratios) if ratios else None,
            "pyin_table_shifted": [
                {k: s[k] for k in ("wav", "kind", "cut_id", "vowel",
                                   "f0_src_pyin_hz", "shift_n_semitones",
                                   "f0_post_pyin_hz", "f0_post_ratio",
                                   "f0_post_ok")}
                for s in shifted],
            "natural_no_shift_check": (f"|pyin_natural/manifest_f0 - 1| <= "
                                       f"{NATURAL_F0_TOL}; nothing shifted"),
            "natural_ok_fraction": f"{sum(nat_ok)}/{len(nat_ok)}",
            "natural_vs_manifest_ratio_min": (min(nat_ratios)
                                              if nat_ratios else None),
            "natural_vs_manifest_ratio_max": (max(nat_ratios)
                                              if nat_ratios else None),
            "leak_check_ids_filenames": ("0 leaks" if not id_leaks
                                         else id_leaks),
            "leak_check_whole_sheet": ("0 leaks" if not html_leaks
                                       else f"tokens present: {html_leaks}"),
        },
        "caveats": [
            "real A/X stimuli are natural vs pitch-shifted real speech — "
            "shift artifacts possible (registered DR caveat, batch-1/2 "
            "lineage)",
            "onset is forced per vowel by the corpus (a/u/o admit b only, "
            "i/e admit d only with a clean boundary); the joint-unit framing "
            "makes this a declared property, not a hidden confound",
            "single listener expected, same-different; "
            "single_listener_directional claim bound per DR section 5",
            "n=10 per real cell gives 0.1 quantization; the band boundaries "
            "are directional, not significance tests",
        ],
        "claim_bound": ("no verdict until the principal listens and the "
                        "scorer (score_g1c_real_syl_120.py --package ax) "
                        "computes the pinned bands"),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("package trials", len(trials), "->", payload["sheet"])
    print("unique stims:", len(stims), "groups:", groups)
    print("real register split:", payload["real_register_split"])
    print("keys (separate dir) ->", keys_path)
    print("ready-out ->", OUT)
    print("status:", payload["status"])
    print("shift residual ok:", payload["verification"][
        "shift_residual_ok_fraction"],
        "ratio range", payload["verification"]["f0_post_ratio_min"],
        "-", payload["verification"]["f0_post_ratio_max"])
    print("natural no-shift ok:", payload["verification"][
        "natural_ok_fraction"],
        "ratio range", payload["verification"][
            "natural_vs_manifest_ratio_min"],
        "-", payload["verification"]["natural_vs_manifest_ratio_max"])
    print("leak check ids/filenames:", payload["verification"][
        "leak_check_ids_filenames"])
    print("leak check whole sheet:", payload["verification"][
        "leak_check_whole_sheet"])
    return 0 if payload["status"] == "READY_FOR_HUMAN_LISTENING" else 1


if __name__ == "__main__":
    raise SystemExit(main())
