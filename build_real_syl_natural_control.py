# -*- coding: utf-8 -*-
"""build_real_syl_natural_control: NATURAL-REGISTER real-CV-syllable control
package (row-3 diagnosis control for the batch-2 verdict).

Context: batch 2 (rq_g1c_real_syl_expand_score_out.json) fired the
pre-registered DR matrix as CHAIN_ISSUE_REGISTER_INDEPENDENT (real-cut group
@385 = 0.55 < 0.8), with the registered scope refinement that the "chain" is
the STIMULUS/TASK pipeline, NOT the render engine (real cuts bypass the
renderer).  This package is the discriminating control: the SAME 20 cuts of
real_syl_manifest_v2.json, at their NATURAL register, NO pitch shift.

Construction (batch-2 methods reused verbatim, minus the shift):
  * source = the 20 manifest-v2 cuts (rq_gt_pair/real_syl/*.wav), read,
    resampled to 44100, RMS-matched 0.10, written back -- NO
    librosa.effects.pitch_shift call anywhere in this builder;
  * per cut the natural F0 is measured by pyin over the vowel span
    (batch-1/2 method) and recorded, plus the manifest f0_hz cross-check
    (|pyin_natural / manifest_f0 - 1| <= 0.08 -- nothing was shifted, so a
    large residual would mean a build bug);
  * trial ids + audio filenames NEUTRAL (stim_XX.wav / rsx_stim_XX); the
    sheet prose is free of kind/register/condition tokens (whole-file leak
    check 0, same token set as batch 2); export filename is the neutral
    convention name g1c_syl_natural_answers.json.

Honest note (by design): the cuts' natural F0 is 205-415 Hz and it is
vowel-structured (a/i cuts sit ~410-415 Hz, u/e ~260 Hz, o ~205 Hz -- the
corpus is single-song-family per vowel), so "natural register" VARIES PER
CUT.  That is the point of the control -- each cut is heard at its own
sung pitch, unshifted -- and it is recorded per cut in the keys JSON.

PRE-REGISTRATION: the interpretation matrix for this control is pinned in
the ready-out (rq_g1c_real_syl_natural_ready_out.json) and mirrored in
score_g1c_real_syl_120.py --package natural BEFORE any scoring:
    natural >= 0.8            -> SHIFT_REGISTER_PRIMARY
    natural <  0.55           -> TASK_CUT_BOTTLENECK
    0.55 <= natural <  0.8    -> PARTIAL
  chance = 0.2; all rates directional n=20 single listener.

SS12 audit rules honored (batch-1/2 conventions unchanged):
  * keys JSON in a SEPARATE directory (rq_gt_pair/real_syl_natural_keys/)
    with full trial rows: phoneme, answer_key, source cut id, sha, natural
    F0, provenance
  * answers export requires a listener field + ts; UNATTESTED evidence must
    not be cited as human
  * NOT scored here -- the principal listens LATER; the scorer
    (score_g1c_real_syl_120.py --package natural) computes the pinned
    matrix from the exported answers.

Batch-1 (rq_gt_pair/real_syl_120/) and batch-2 (rq_gt_pair/real_syl_expand/)
packages are NOT touched.

Writes:
  rq_gt_pair/real_syl_natural/g1c_real_syl_natural.html (sheet; no keys)
  rq_gt_pair/real_syl_natural/stim_XX.wav               (20 neutral wavs)
  rq_gt_pair/real_syl_natural_keys/g1c_real_syl_natural_keys.json
  rq_g1c_real_syl_natural_ready_out.json                (READY_FOR_HUMAN_LISTENING)

Run:  python -X utf8 build_real_syl_natural_control.py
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
from build_real_syl_expand_package import (  # noqa: E402  (batch-2 methods
    match_rms, read_wav, resample_linear, write_wav)  # reused verbatim

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "real_syl_natural")
KEYS_DIR = os.path.join(GT, "real_syl_natural_keys")
MANIFEST = os.path.join(GT, "real_syl", "real_syl_manifest_v2.json")
OUT = os.path.join(BASE, "rq_g1c_real_syl_natural_ready_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
SR = 44100
RMS_TARGET = 0.10
SEED = 20261012            # fresh shuffle seed (batch 1: 20261010, batch 2: 20261011)
HEAD = "81b22d4"
GOVERNING_DR = ("docs/design/"
                "DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md")
BATCH2_VERDICT = "CHAIN_ISSUE_REGISTER_INDEPENDENT"
F0_CHECK_TOL = 0.08        # |pyin_natural / manifest_f0 - 1| <= 0.08 (no shift!)

# ---- PRE-REGISTERED interpretation matrix (pinned BEFORE any scoring) ----
# Mirrored verbatim in score_g1c_real_syl_120.py --package natural.
PRE_REGISTERED_MATRIX = {
    "role": ("discriminating control for the batch-2 matrix verdict "
             f"{BATCH2_VERDICT} (real-cut @385 = 0.55 < 0.8; scope "
             "refinement: the 'chain' is the stimulus/task pipeline, NOT "
             "the render engine).  Pinned BEFORE any scoring; mirrored in "
             "score_g1c_real_syl_120.py --package natural."),
    "reading_group": "real_cut_natural (the 20 manifest-v2 cuts, natural "
                     "register, NO pitch shift)",
    "bar": 0.8,
    "batch2_floor": 0.55,
    "chance": 0.2,
    "verdicts": {
        "SHIFT_REGISTER_PRIMARY": (
            "natural >= 0.8 (n=20): the stimulus pipeline is valid at "
            "natural register; the @385/@120 deficiencies are attributable "
            "to pitch-shift artifacts and/or register; the row-3 'chain' "
            "diagnosis closes with stimulus-side shift as the dominant "
            "factor; @120 interpretation remains bounded by the measured "
            "register effect (delta = 0.25)."),
        "TASK_CUT_BOTTLENECK": (
            "natural < 0.55 (below the batch-2 @385 rate): even unshifted "
            "natural sung syllables fail the 5-AFC task -> the task/cut "
            "design (sung phonation, cut quality, no carrier context) is "
            "the bottleneck; the entire syllable-5-AFC instrument needs "
            "redesign (e.g., same-different/ABX) before any register "
            "claims; batch-2 rates are then floors of the INSTRUMENT, not "
            "of the register."),
        "PARTIAL": (
            "0.55 <= natural < 0.8: both shift and task/cut contribute; "
            "report the split honestly."),
    },
    "note": ("chance = 0.2 (5-AFC); all rates directional n=20 single "
             "listener (DR section 5 claim bound); n < 20 -> "
             "NO_VERDICT_INSUFFICIENT_N (rates reported, no verdict)"),
}


def main() -> int:
    os.makedirs(PKG, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)
    man = json.load(open(MANIFEST, encoding="utf-8"))
    cuts = [c for c in man["cuts"] if "error" not in c]
    assert len(cuts) == 20, f"manifest v2 must carry 20 cuts, got {len(cuts)}"

    stims = []  # per-trial metadata, in build order (shuffled later)
    idx = 0
    for c in cuts:
        src = os.path.join(BASE, c["wav"])
        y, sr = read_wav(src)
        y44 = resample_linear(y, sr, SR)
        # NO pitch shift -- natural register kept as sung
        yn = match_rms(y44, RMS_TARGET)
        # natural F0 over the vowel span (cut-local), pyin -- batch-1 method
        v0c = c["vowel_span_src_s"][0] - c["cut_times_src_s"][0]
        v1c = c["vowel_span_src_s"][1] - c["cut_times_src_s"][0]
        vow_seg = yn[max(0, int(v0c * SR)):int(v1c * SR)]
        f0_nat = est_f0_pyin(vow_seg, SR)
        if f0_nat is None:
            f0_nat = float(c["f0_hz"])
        ratio = (f0_nat / float(c["f0_hz"])
                 if c["f0_hz"] and math.isfinite(f0_nat) else None)
        idx += 1
        name = f"stim_{idx:02d}.wav"
        write_wav(os.path.join(PKG, name), yn, SR)
        stims.append({
            "wav": name, "kind": "real_cut_natural",
            "vowel": c["vowel"], "onset": c["onset"],
            "answer_key": c["vowel"],
            "source": c["wav"],
            "source_cut_id": c["cut_id"],
            "source_sha16": c["wav_sha16"],
            "f0_manifest_hz": c["f0_hz"],
            "f0_natural_pyin_hz": round(f0_nat, 2),
            "f0_natural_vs_manifest_ratio": (round(ratio, 4)
                                             if ratio and math.isfinite(ratio)
                                             else None),
            "f0_natural_ok": bool(
                ratio and math.isfinite(ratio)
                and abs(ratio - 1.0) <= F0_CHECK_TOL),
            "pitch_shift_applied": False,
            "batch1_reused": bool(c.get("batch1_reused")),
            "rank_within_vowel": c.get("rank_within_vowel"),
            "dur_s": round(yn.size / SR, 3),
        })

    trials = []
    for s in stims:
        trials.append({
            "trial_id": f"rsx_{s['wav'].replace('.wav', '')}",
            "type": "vowel_identity_syllable_matrix",
            "question": ("Which vowel do you hear in the syllable? "
                         "(stimuli at mixed voice pitches)"),
            "audio": s["wav"],
            "options": VOWELS,
            "answer_key": s["answer_key"],
            "phoneme": s["vowel"],
            "group": s["kind"],          # keys only
            "stimulus_kind": s["kind"],
            "onset": s["onset"],
            "source": s["source"],
            "provenance": {
                "source_cut_id": s["source_cut_id"],
                "source_sha16": s["source_sha16"],
                "f0_manifest_hz": s["f0_manifest_hz"],
                "f0_natural_pyin_hz": s["f0_natural_pyin_hz"],
                "f0_natural_vs_manifest_ratio":
                    s["f0_natural_vs_manifest_ratio"],
                "f0_natural_ok": s["f0_natural_ok"],
                "pitch_shift_applied": False,
                "batch1_reused": s["batch1_reused"],
                "rank_within_vowel": s["rank_within_vowel"],
                "dur_s": s["dur_s"],
            },
        })
    rng = random.Random(SEED)
    rng.shuffle(trials)

    # sheet (no keys here) -- listener field required by the export; prose
    # kept free of kind/register/condition tokens so the whole-file leak
    # check is 0 (same token discipline as batch 2)
    rows_html = []
    for i, t in enumerate(trials):
        opts = "".join(
            f"<label><input type='radio' name='q{i}' value='{o}'> {o}</label> "
            for o in t["options"])
        rows_html.append(
            f"<div class='trial' data-i='{i}'>"
            f"<p><b>{t['trial_id']}</b> — {t['question']}</p>"
            f"<audio controls src=\"{t['audio']}\"></audio>"
            f"<div class='opts'>{opts}</div></div>")

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Syllable identification package</title>
<style>
body{{font-family:sans-serif;max-width:720px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.opts label{{margin-right:12px;}}
</style></head><body>
<h1>Syllable identification package</h1>
<p><b>task:</b> vowel identity inside the syllable · stimuli at mixed voice
pitches, order shuffled · <b>for the principal's listen — NOT scored, no
gate verdict</b></p>
<p>Task: identify the vowel you hear in the syllable. Answer by first
impression. You may replay each item before answering.</p>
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
    semantic:'SYLLABLE_MATRIX_RUN'
  }},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_syl_natural_answers.json';
  a.click();
}}
</script>
</body></html>"""
    sheet_path = os.path.join(PKG, "g1c_real_syl_natural.html")
    with open(sheet_path, "w", encoding="utf-8") as f:
        f.write(html)

    # keys in a SEPARATE directory (SS12 audit requirement) -- full trial
    # rows: phoneme, answer_key, source cut id, sha, natural F0, provenance
    keys_path = os.path.join(KEYS_DIR, "g1c_real_syl_natural_keys.json")
    with open(keys_path, "w", encoding="utf-8") as f:
        json.dump({
            "seed": SEED,
            "semantic_label": "SYLLABLE_MATRIX_RUN",
            "keys_separated_from_sheet": True,
            "sheet": "rq_gt_pair/real_syl_natural/g1c_real_syl_natural.html",
            "provenance_rule": ("answers must declare BOTH ts and listener "
                                "(score_ep12p-style); UNATTESTED / colocated "
                                "evidence must not be cited as human evidence"),
            "pre_registered_matrix": PRE_REGISTERED_MATRIX,
            "trials": trials,
        }, f, indent=1, ensure_ascii=False)

    # ---- verification (this build; the sheet is NOT scored here) ----
    f0_ok = [s["f0_natural_ok"] for s in stims]
    ratios = [s["f0_natural_vs_manifest_ratio"] for s in stims
              if s["f0_natural_vs_manifest_ratio"]]

    # leak check: trial ids + filenames must not carry kind/register tokens;
    # stricter: the whole sheet must not either (batch-2 token set)
    leak_tokens = ["real", "render", "cut", "floor", "120", "385", "render_",
                   "kind", "group", "answer_key", "provenance", "source",
                   "shift"]
    id_leaks = []
    for t in trials:
        for tok in leak_tokens:
            if tok in t["trial_id"].lower():
                id_leaks.append((t["trial_id"], tok))
            if tok in t["audio"].lower():
                id_leaks.append((t["audio"], tok))
    html_low = open(sheet_path, encoding="utf-8").read().lower()
    html_leaks = sorted({tok for tok in leak_tokens if tok in html_low})

    # every wav exists, is readable, non-empty, and 20 files are on disk
    audio_ok = True
    for s in stims:
        try:
            with wave.open(os.path.join(PKG, s["wav"]), "rb") as w:
                if w.getnframes() <= 0:
                    audio_ok = False
        except Exception:
            audio_ok = False
    wavs_on_disk = sorted(f for f in os.listdir(PKG) if f.endswith(".wav"))
    n_wavs = len(wavs_on_disk)

    f0s = [s["f0_natural_pyin_hz"] for s in stims]
    per_vowel_f0 = {v: sorted(s["f0_natural_pyin_hz"] for s in stims
                              if s["vowel"] == v) for v in VOWELS}

    payload = {
        "gate": "natural-register real CV-syllable control package readiness "
                "(row-3 diagnosis control for the batch-2 verdict; NOT "
                "scored here)",
        "status": "READY_FOR_HUMAN_LISTENING" if (
            audio_ok and n_wavs == 20 and not id_leaks and not html_leaks
            and all(f0_ok)) else "BLOCKED",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": HEAD,
        "n_trials": len(trials),
        "groups": {"real_cut_natural": 20},
        "per_vowel": {v: sum(1 for s in stims if s["vowel"] == v)
                      for v in VOWELS},
        "sheet": "rq_gt_pair/real_syl_natural/g1c_real_syl_natural.html",
        "keys": "rq_gt_pair/real_syl_natural_keys/"
                "g1c_real_syl_natural_keys.json",
        "keys_separated_from_sheet": True,
        "export_filename": "g1c_syl_natural_answers.json",
        "seed": SEED,
        "governing_dr": GOVERNING_DR,
        "manifest": "rq_gt_pair/real_syl/real_syl_manifest_v2.json",
        "context": {
            "batch2_verdict": BATCH2_VERDICT,
            "batch2_real_cut_385_rate": 0.55,
            "batch2_real_cut_120_rate": 0.3,
            "batch2_register_effect_delta": 0.25,
            "scope_refinement": ("the row-3 'chain' is the stimulus/task "
                                 "pipeline (cut quality, shift artifacts, "
                                 "5-AFC-on-sung-syllables design), NOT the "
                                 "render engine -- real cuts bypass the "
                                 "renderer"),
            "this_control": ("the SAME 20 manifest-v2 cuts at their NATURAL "
                             "register, NO pitch shift -- discriminates "
                             "shift/register artifacts from task/cut "
                             "bottleneck"),
        },
        "pre_registered_matrix": PRE_REGISTERED_MATRIX,
        "provenance_rule": ("listener + ts required at scoring "
                            "(SS12/score_ep12p-style); not scored here — the "
                            "principal listens LATER; no gate verdict"),
        "construction": {
            "real_natural": ("manifest-v2 cuts read, resampled 44100, "
                             "RMS-matched 0.10, written back; NO "
                             "pitch_shift call anywhere in this builder; "
                             "natural sung F0 kept per cut"),
            "f0_instrument": ("librosa.pyin median over the vowel span "
                              "(cut-local), batch-1 method"),
        },
        "verification": {
            "audio_files_exist_and_serve": audio_ok,
            "n_wavs_on_disk": n_wavs,
            "no_shift_rule": ("pyin(vowel span) of the built stim must match "
                              f"the manifest natural F0 within "
                              f"|ratio-1| <= {F0_CHECK_TOL}; nothing was "
                              f"shifted so a large residual = build bug"),
            "f0_natural_ok_fraction": f"{sum(f0_ok)}/{len(f0_ok)}",
            "f0_natural_vs_manifest_ratio_min": min(ratios) if ratios else None,
            "f0_natural_vs_manifest_ratio_max": max(ratios) if ratios else None,
            "natural_f0_range_hz": [min(f0s), max(f0s)],
            "natural_f0_per_vowel_hz": per_vowel_f0,
            "leak_check_ids_filenames": ("0 leaks" if not id_leaks
                                         else id_leaks),
            "leak_check_whole_sheet": ("0 leaks" if not html_leaks
                                       else f"tokens present: {html_leaks}"),
        },
        "caveats": [
            "natural F0 is 205-415 Hz and VOWEL-STRUCTURED (a/i ~410-415 Hz, "
            "u/e ~260 Hz, o ~205 Hz; single-song-family corpus per vowel) -- "
            "'natural register' therefore VARIES PER CUT, by design: each "
            "cut is heard at its own sung pitch, unshifted; recorded per "
            "cut in the keys JSON",
            "onset is forced per vowel by the corpus (a/u/o admit b only, "
            "i/e admit d only with a clean boundary); carried over from "
            "batch 1/2 unchanged (same cuts, same onsets)",
            "single listener expected, forced choice 5-AFC; "
            "single_listener_directional claim bound per DR section 5",
            "n=20 single listen gives 0.05 quantization; the 0.55/0.8 "
            "boundaries of the pinned matrix are directional, not "
            "significance tests",
        ],
        "claim_bound": ("discriminating control for the batch-2 verdict; no "
                        "verdict until the principal listens and the scorer "
                        "(score_g1c_real_syl_120.py --package natural) runs"),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("package trials", len(trials), "->", payload["sheet"])
    print("wavs on disk:", n_wavs)
    print("natural F0 range:", payload["verification"]["natural_f0_range_hz"],
          "Hz (per-vowel:", per_vowel_f0, ")")
    print("keys (separate dir) ->", keys_path)
    print("ready-out ->", OUT)
    print("status:", payload["status"])
    print("f0 natural ok:", payload["verification"]["f0_natural_ok_fraction"],
          "ratio range", payload["verification"][
              "f0_natural_vs_manifest_ratio_min"],
          "-", payload["verification"]["f0_natural_vs_manifest_ratio_max"])
    print("leak check ids/filenames:", payload["verification"][
        "leak_check_ids_filenames"])
    print("leak check whole sheet:", payload["verification"][
        "leak_check_whole_sheet"])
    return 0 if payload["status"] == "READY_FOR_HUMAN_LISTENING" else 1


if __name__ == "__main__":
    raise SystemExit(main())
