# -*- coding: utf-8 -*-
"""build_real_syl_expand_package: EXPANDED real-CV-syllable listening package
(batch 2) -- the matrix-firing run for the syllable-level gate semantics DR.

Purpose: satisfy the n>=20-per-register + @385-control requirement of
docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md (§3) so
the pre-registered matrix (SYLLABLE_LEVEL_PASS / REGISTER_RESIDUAL /
CHAIN_ISSUE_REGISTER_INDEPENDENT) can actually fire.  Batch 1 (7a19b36,
rq_gt_pair/real_syl_120/) measured real cuts @120 0/5 and renders @120 1/5
(chance) in a mixed-anchor package and is KEPT INTACT.

Size (user-confirmed 2026-10-05): 50 trials = 25 @120 + 25 @385; per register
20 REAL trials (all 20 cuts of real_syl_manifest_v2.json, pitch-shifted to
that register -- the SAME cut appears in both registers as separate trials:
that IS the floor-vs-control design) + 5 RENDER trials (字辨
rq_gt_pair/c3syl/syl_{v}_{reg}.wav) = 5 trials/vowel/register (4 real + 1
render).  Real-cut floor n = 20 per register, i.e. the scorer's matrix rule
(real-cut n >= 20 both registers) is satisfiable.

Construction (batch-1 methods reused verbatim):
  * real cuts: librosa.effects.pitch_shift, duration preserved, shift source
    = pyin vowel-span median F0 (the HPS octave-halving bug was found and
    fixed in batch 1), clip widened to +/-24 st, then RMS-matched 0.10;
    post-shift pyin verified with |ratio-1| <= 0.08.
  * renders: copied + resampled to 44100, RMS-matched 0.10, no shift.
  * trial ids and audio filenames NEUTRAL (stim_XX.wav / rsx_NN); the sheet
    prose AND the browser export filename are free of kind/register tokens
    too (whole-file leak check 0; the principal may rename the exported
    answers file on import -- the scorer takes --answers).

SS12 audit rules honored (batch-1 conventions):
  * keys JSON in a SEPARATE directory from the sheet
  * answers export requires a listener field + ts; UNATTESTED evidence must
    not be cited as human
  * NOT scored here -- the principal listens LATER; the scorer
    (score_g1c_real_syl_120.py --package expand) computes the pre-registered
    matrix from the exported answers.

Writes:
  rq_gt_pair/real_syl_expand/g1c_real_syl_expand.html        (sheet; no keys)
  rq_gt_pair/real_syl_expand/stim_XX.wav                     (50 neutral wavs)
  rq_gt_pair/real_syl_expand_keys/g1c_real_syl_expand_keys.json
  rq_g1c_real_syl_expand_ready_out.json                      (READY_FOR_HUMAN_LISTENING)

Run:  python -X utf8 build_real_syl_expand_package.py
"""
from __future__ import annotations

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

from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402  (pyin; HPS
# octave-halves on these sung corpus cuts -- found and fixed in batch 1)

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "real_syl_expand")
KEYS_DIR = os.path.join(GT, "real_syl_expand_keys")
MANIFEST = os.path.join(GT, "real_syl", "real_syl_manifest_v2.json")
SYLDIR = os.path.join(GT, "c3syl")
OUT = os.path.join(BASE, "rq_g1c_real_syl_expand_ready_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
SR = 44100
REGISTERS = [120.0, 385.0]
RMS_TARGET = 0.10
SEED = 20261011            # fresh shuffle seed (batch 1 used 20261010)
HEAD = "4b904c4"
GOVERNING_DR = ("docs/design/"
                "DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md")
F0_RATIO_TOL = 0.08        # |pyin_post / target - 1| <= 0.08


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
    return y, sr


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 0.999:
        y = y / peak * 0.99
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def resample_linear(y, sr_from, sr_to):
    if sr_from == sr_to:
        return y.copy()
    n_out = int(round(y.size * sr_to / sr_from))
    x_old = np.linspace(0.0, 1.0, y.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    return np.interp(x_new, x_old, y).astype(np.float64)


def match_rms(y, rms_target):
    r = float(np.sqrt(np.mean(y ** 2))) if y.size else 0.0
    if r < 1e-9:
        return y.copy()
    return y * (rms_target / r)


def pitch_shift_to(y, sr, f0_src, f0_dst, clip=(-24.0, 24.0)):
    """Anchor-build shift method (librosa, duration preserved); clip widened
    to +/-24 st (batch-1 fix -- corpus cuts sit at 205-415 Hz)."""
    import librosa
    if not math.isfinite(f0_src) or f0_src <= 0:
        return y.copy(), 0.0
    n_steps = 12.0 * math.log2(float(f0_dst) / float(f0_src))
    n_clip = float(np.clip(n_steps, clip[0], clip[1]))
    ys = librosa.effects.pitch_shift(y.astype(np.float32), sr=sr,
                                     n_steps=n_clip)
    return np.asarray(ys, dtype=np.float64), round(n_clip, 2)


def main() -> int:
    os.makedirs(PKG, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)
    man = json.load(open(MANIFEST, encoding="utf-8"))
    cuts = [c for c in man["cuts"] if "error" not in c]
    assert len(cuts) == 20, f"manifest v2 must carry 20 cuts, got {len(cuts)}"

    stims = []  # per-trial metadata, in build order (shuffled later)
    idx = 0
    for reg in REGISTERS:
        reg_name = f"{int(reg)}"
        for c in cuts:
            src = os.path.join(BASE, c["wav"])
            y, sr = read_wav(src)
            y44 = resample_linear(y, sr, SR)
            # F0 over the vowel span (cut-local), pyin -- batch-1 method
            v0c = c["vowel_span_src_s"][0] - c["cut_times_src_s"][0]
            v1c = c["vowel_span_src_s"][1] - c["cut_times_src_s"][0]
            vow_seg = y44[max(0, int(v0c * SR)):int(v1c * SR)]
            f0_src = est_f0_pyin(vow_seg, SR)
            if f0_src is None:
                f0_src = float(c["f0_hz"])
            yreg, n_steps = pitch_shift_to(y44, SR, f0_src, reg)
            yreg = match_rms(yreg, RMS_TARGET)
            idx += 1
            name = f"stim_{idx:02d}.wav"
            write_wav(os.path.join(PKG, name), yreg, SR)
            f0_post = est_f0_pyin(yreg, SR)
            ratio = (f0_post / reg) if (f0_post and math.isfinite(f0_post)
                                        and reg > 0) else None
            stims.append({
                "wav": name, "kind": f"real_cut_{reg_name}",
                "vowel": c["vowel"], "onset": c["onset"],
                "answer_key": c["vowel"],
                "source": c["wav"],
                "source_cut_id": c["cut_id"],
                "source_sha16": c["wav_sha16"],
                "register_hz": reg,
                "f0_src_pyin_hz": round(f0_src, 2),
                "shift_n_semitones": n_steps,
                "f0_post_shift_pyin_hz": (round(f0_post, 2)
                                          if f0_post and math.isfinite(f0_post)
                                          else None),
                "f0_post_ratio": (round(ratio, 4)
                                  if ratio and math.isfinite(ratio) else None),
                "f0_shift_residual_ok": bool(
                    ratio and math.isfinite(ratio)
                    and abs(ratio - 1.0) <= F0_RATIO_TOL),
                "dur_s": round(yreg.size / SR, 3),
            })
        for v in VOWELS:
            src = os.path.join(SYLDIR, f"syl_{v}_{reg_name}.wav")
            y, sr = read_wav(src)
            y44 = resample_linear(y, sr, SR)
            yr = match_rms(y44, RMS_TARGET)
            idx += 1
            name = f"stim_{idx:02d}.wav"
            write_wav(os.path.join(PKG, name), yr, SR)
            stims.append({
                "wav": name, "kind": f"render_{reg_name}",
                "vowel": v, "onset": "b", "answer_key": v,
                "source": f"rq_gt_pair/c3syl/syl_{v}_{reg_name}.wav",
                "source_cut_id": None,
                "source_sha16": None,
                "register_hz": reg,
                "f0_target_hz": reg,
                "dur_s": round(yr.size / SR, 3),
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
            "group": s["kind"],          # real/render x register (keys only)
            "stimulus_kind": s["kind"],
            "onset": s["onset"],
            "source": s["source"],
            "provenance": {k: s[k] for k in
                           ("source_cut_id", "source_sha16", "register_hz",
                            "f0_src_pyin_hz", "shift_n_semitones",
                            "f0_post_shift_pyin_hz", "f0_post_ratio",
                            "f0_shift_residual_ok", "dur_s")
                           if k in s},
        })
    rng = random.Random(SEED)
    rng.shuffle(trials)

    # sheet (no keys here) -- listener field required by the export; prose
    # kept free of kind/register tokens so the whole-file leak check is 0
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
  a.href=URL.createObjectURL(blob); a.download='g1c_syl_expand_answers.json';
  a.click();
}}
</script>
</body></html>"""
    sheet_path = os.path.join(PKG, "g1c_real_syl_expand.html")
    with open(sheet_path, "w", encoding="utf-8") as f:
        f.write(html)

    # keys in a SEPARATE directory (SS12 audit requirement)
    keys_path = os.path.join(KEYS_DIR, "g1c_real_syl_expand_keys.json")
    with open(keys_path, "w", encoding="utf-8") as f:
        json.dump({
            "seed": SEED,
            "semantic_label": "SYLLABLE_MATRIX_RUN",
            "keys_separated_from_sheet": True,
            "sheet": "rq_gt_pair/real_syl_expand/g1c_real_syl_expand.html",
            "provenance_rule": ("answers must declare BOTH ts and listener "
                                "(score_ep12p-style); UNATTESTED / colocated "
                                "evidence must not be cited as human evidence"),
            "matrix_rule": (
                "pre-registered reading (DR section 3) computed on the "
                "REAL-CUT group (the floor instrument) per register; renders "
                "reported separately. If real-cut n per register >= 20: "
                "both >= 0.8 -> SYLLABLE_LEVEL_PASS; syl@385 < 0.8 -> "
                "CHAIN_ISSUE_REGISTER_INDEPENDENT; syl@120 in 0.6-0.8 -> "
                "DIRECTIONAL_NO_VERDICT (row-4 band, expand before "
                "concluding); else REGISTER_RESIDUAL. Real-cut n < 20 in "
                "either register -> NO_VERDICT_INSUFFICIENT_REAL_N."),
            "trials": trials,
        }, f, indent=1, ensure_ascii=False)

    # ---- verification (this build; the sheet is NOT scored here) ----
    groups = {}
    for s in stims:
        groups[s["kind"]] = groups.get(s["kind"], 0) + 1
    shifted = [s for s in stims if s["kind"].startswith("real_cut")]
    ratio_ok = [s["f0_shift_residual_ok"] for s in shifted]
    ratios = [s["f0_post_ratio"] for s in shifted if s["f0_post_ratio"]]

    # leak check: trial ids + filenames must not carry kind/register tokens;
    # stricter: the whole sheet must not either
    leak_tokens = ["real", "render", "cut", "floor", "120", "385", "render_",
                   "kind", "group", "answer_key", "provenance", "source"]
    id_leaks = []
    for t in trials:
        for tok in leak_tokens:
            if tok in t["trial_id"].lower():
                id_leaks.append((t["trial_id"], tok))
            if tok in t["audio"].lower():
                id_leaks.append((t["audio"], tok))
    html_low = open(sheet_path, encoding="utf-8").read().lower()
    html_leaks = sorted({tok for tok in leak_tokens if tok in html_low})

    # every wav exists and serves (non-empty frames, readable)
    audio_ok = True
    for s in stims:
        try:
            with wave.open(os.path.join(PKG, s["wav"]), "rb") as w:
                if w.getnframes() <= 0:
                    audio_ok = False
        except Exception:
            audio_ok = False

    payload = {
        "gate": "expanded real CV-syllable listening package readiness "
                "(matrix-firing run; NOT scored here)",
        "status": "READY_FOR_HUMAN_LISTENING" if (
            audio_ok and not id_leaks and all(ratio_ok)) else "BLOCKED",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": HEAD,
        "n_trials": len(trials),
        "n_per_register": {"120": 25, "385": 25},
        "groups": groups,
        "per_vowel_per_register": {
            f"{int(reg)}": {v: {"real": sum(
                1 for s in stims if s["kind"] == f"real_cut_{int(reg)}"
                and s["vowel"] == v), "render": sum(
                1 for s in stims if s["kind"] == f"render_{int(reg)}"
                and s["vowel"] == v)} for v in VOWELS}
            for reg in REGISTERS},
        "sheet": "rq_gt_pair/real_syl_expand/g1c_real_syl_expand.html",
        "keys": "rq_gt_pair/real_syl_expand_keys/"
                "g1c_real_syl_expand_keys.json",
        "keys_separated_from_sheet": True,
        "seed": SEED,
        "governing_dr": GOVERNING_DR,
        "manifest": "rq_gt_pair/real_syl/real_syl_manifest_v2.json",
        "matrix_firing_note": (
            "THIS is the matrix-firing run: real-cut floor n = 20 per "
            "register (>= 20 in BOTH registers) + @385 control column "
            "present, satisfying the DR section 2/3 n>=20 requirement at the "
            "package level. The pre-registered matrix is computed by "
            "score_g1c_real_syl_120.py --package expand from the exported "
            "answers; NOT scored here -- the principal listens."),
        "provenance_rule": ("listener + ts required at scoring "
                            "(SS12/score_ep12p-style); not scored here — the "
                            "principal listens LATER; no gate verdict"),
        "construction": {
            "real_shift": ("librosa.effects.pitch_shift to the register F0, "
                           "duration preserved (batch-1 method; F0 source = "
                           "pyin vowel-span median), shift clip +/-24 st, "
                           "RMS matched 0.10 both groups; the SAME 20 cuts "
                           "appear at BOTH registers as separate trials "
                           "(floor-vs-control design)"),
            "renders": ("字辨 package rq_gt_pair/c3syl/syl_{v}_{reg}.wav, "
                        "resampled 44100, RMS-matched 0.10, neutral "
                        "filenames"),
        },
        "verification": {
            "audio_files_exist_and_serve": audio_ok,
            "shift_residual_rule": f"|pyin_post/register - 1| <= "
                                   f"{F0_RATIO_TOL} (pyin, whole stim)",
            "shift_residual_ok_fraction": (f"{sum(ratio_ok)}/{len(ratio_ok)}"
                                           if ratio_ok else None),
            "f0_post_ratio_min": min(ratios) if ratios else None,
            "f0_post_ratio_max": max(ratios) if ratios else None,
            "leak_check_ids_filenames": ("0 leaks" if not id_leaks
                                         else id_leaks),
            "leak_check_whole_sheet": ("0 leaks" if not html_leaks
                                       else f"tokens present: {html_leaks}"),
        },
        "caveats": [
            "real anchors are pitch-SHIFTED real speech — shift artifacts "
            "possible (registered DR caveat)",
            "onset is forced per vowel by the corpus (a/u/o admit b only, "
            "i/e admit d only with a clean boundary); renders use b onset",
            "per vowel the 4 real cuts are 4 DIFFERENT singers performing "
            "the same clip id (acesinger_10..13_*); F0s within a vowel are "
            "close because the corpus is single-song-family at that clip",
            "single listener expected, forced choice 5-AFC; "
            "single_listener_directional claim bound per DR section 5",
        ],
        "claim_bound": ("matrix machinery for the syllable-level gate "
                        "semantics DR; no verdict until the principal "
                        "listens and the scorer runs"),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("package trials", len(trials), "->", payload["sheet"])
    print("groups:", groups)
    print("keys (separate dir) ->", keys_path)
    print("ready-out ->", OUT)
    print("status:", payload["status"])
    print("shift residual ok:", payload["verification"][
        "shift_residual_ok_fraction"],
        "ratio range", payload["verification"]["f0_post_ratio_min"],
        "-", payload["verification"]["f0_post_ratio_max"])
    print("leak check ids/filenames:", payload["verification"][
        "leak_check_ids_filenames"])
    print("leak check whole sheet:", payload["verification"][
        "leak_check_whole_sheet"])
    return 0 if payload["status"] == "READY_FOR_HUMAN_LISTENING" else 1


if __name__ == "__main__":
    raise SystemExit(main())
