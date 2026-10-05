# -*- coding: utf-8 -*-
"""build_real_syl_120_package: real CV-syllable @120 listening package
(real cuts pitch-shifted to 120 Hz vs 字辨 renders @120).

Purpose: the real-syllable @120 floor measurement for the 字辨 follow-up
("renders only — real-syllable @120 floor unmeasured — corpus cuts
follow-up"); governed by docs/design/
DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md (§2 registers the
real-syllable anchors with the shift-artifacts caveat).

Package (10 trials, all @120, vowel_identity forced choice, shuffled):
  5 REAL trials = real CV cuts (analyze_real_syl_cuts.py manifest)
                  pitch-shifted to 120 Hz — same shift method as the anchor
                  diagnostic build (rq_g1c_taskb_c3_120_build.pitch_shift_to:
                  librosa.effects.pitch_shift, duration preserved); clip range
                  widened to ±24 st because corpus cuts sit at 205-415 Hz
                  (the anchor build's ±12 clip cannot reach 120 from there).
  5 RENDER trials = 字辨 renders rq_gt_pair/c3syl/syl_{v}_120.wav (copied).
All stimuli RMS-matched to 0.10 (anchor-build convention). Trial ids and
audio filenames are NEUTRAL (stim_XX.wav) so the sheet does not leak kind.

SS12 audit rules honored:
  * keys JSON in a SEPARATE directory from the sheet (not colocated)
  * sheet answers export requires a listener field + ts (score_ep12p-style
    provenance; UNATTESTED / colocated evidence must not be cited as human)
  * NOT scored here — the principal listens LATER; no gate verdict.

Writes:
  rq_gt_pair/real_syl_120/g1c_real_syl_120.html      (sheet; no keys)
  rq_gt_pair/real_syl_120/stim_XX.wav                (neutral local wavs)
  rq_gt_pair/real_syl_120_keys/g1c_real_syl_120_keys.json
  rq_g1c_real_syl_120_ready_out.json                 (READY_FOR_HUMAN_LISTENING)

Run:  python -X utf8 build_real_syl_120_package.py
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys_path = BASE
import sys  # noqa: E402
sys.path.insert(0, sys_path)

from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402  (pyin; the F0
# verification instrument used for the 字辨 stimulus check — the anchor
# build's HPS est_f0 octave-halves on these sung corpus cuts, verified: HPS
# 207 vs pyin 415 Hz; shifting from HPS landed 4/5 anchors at ~240 Hz, not 120)

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "real_syl_120")
KEYS_DIR = os.path.join(GT, "real_syl_120_keys")
MANIFEST = os.path.join(GT, "real_syl", "real_syl_manifest.json")
SYLDIR = os.path.join(GT, "c3syl")
OUT = os.path.join(BASE, "rq_g1c_real_syl_120_ready_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
SR = 44100
F0_TARGET = 120.0
RMS_TARGET = 0.10
SEED = 20261010
GOVERNING_DR = ("docs/design/"
                "DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md")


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
    to ±24 st — corpus cuts sit at 205-415 Hz and the anchor build's ±12 clip
    cannot reach 120 Hz from there. Shift size recorded per trial."""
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

    stims = []  # (neutral_wav, trial_meta)
    idx = 0
    for c in cuts:
        src = os.path.join(BASE, c["wav"])
        y, sr = read_wav(src)
        y44 = resample_linear(y, sr, SR)
        # F0 over the vowel span (cut-local), pyin — matches the manifest
        v0c = c["vowel_span_src_s"][0] - (c["cut_times_src_s"][0])
        v1c = c["vowel_span_src_s"][1] - (c["cut_times_src_s"][0])
        vow_seg = y44[max(0, int(v0c * SR)):int(v1c * SR)]
        f0_src = est_f0_pyin(vow_seg, SR)
        if f0_src is None:
            f0_src = float(c["f0_hz"])
        y120, n_steps = pitch_shift_to(y44, SR, f0_src, F0_TARGET)
        y120 = match_rms(y120, RMS_TARGET)
        idx += 1
        name = f"stim_{idx:02d}.wav"
        write_wav(os.path.join(PKG, name), y120, SR)
        f0_post = est_f0_pyin(y120, SR)
        stims.append({
            "wav": name, "kind": "real_cut_120",
            "vowel": c["vowel"], "onset": c["onset"],
            "answer_key": c["vowel"],
            "source": c["wav"],
            "source_sha16": c["wav_sha16"],
            "f0_src_pyin_hz": round(f0_src, 2),
            "f0_src_hps_hz": None,
            "shift_n_semitones": n_steps,
            "f0_post_shift_pyin_hz": (round(f0_post, 2)
                                      if f0_post and math.isfinite(f0_post)
                                      else None),
            "f0_shift_residual_ok": bool(
                f0_post and math.isfinite(f0_post)
                and abs(f0_post - F0_TARGET) <= 0.15 * F0_TARGET),
            "dur_s": round(y120.size / SR, 3),
        })
    for v in VOWELS:
        src = os.path.join(SYLDIR, f"syl_{v}_120.wav")
        y, sr = read_wav(src)
        y44 = resample_linear(y, sr, SR)
        y120 = match_rms(y44, RMS_TARGET)
        idx += 1
        name = f"stim_{idx:02d}.wav"
        write_wav(os.path.join(PKG, name), y120, SR)
        stims.append({
            "wav": name, "kind": "render_120",
            "vowel": v, "onset": "b", "answer_key": v,
            "source": f"rq_gt_pair/c3syl/syl_{v}_120.wav",
            "source_sha16": None,
            "f0_target_hz": F0_TARGET,
            "dur_s": round(y120.size / SR, 3),
        })

    trials = []
    for s in stims:
        trials.append({
            "trial_id": f"rs120_{s['wav'].replace('.wav', '')}",
            "type": "vowel_identity_real_floor_120",
            "question": ("Which vowel do you hear in the syllable? "
                         "(all stimuli @120 Hz)"),
            "audio": s["wav"],
            "options": VOWELS,
            "answer_key": s["answer_key"],
            "phoneme": s["vowel"],
            "stimulus_kind": s["kind"],
            "onset": s["onset"],
            "source": s["source"],
            "provenance": {k: s[k] for k in
                           ("source_sha16", "f0_src_pyin_hz",
                            "shift_n_semitones", "f0_post_shift_pyin_hz",
                            "f0_shift_residual_ok", "dur_s")
                           if k in s},
        })
    rng = random.Random(SEED)
    rng.shuffle(trials)

    # sheet (no keys here) — listener field required by the export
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
<html><head><meta charset="utf-8"><title>Real-syllable @120 floor package</title>
<style>
body{{font-family:sans-serif;max-width:720px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.opts label{{margin-right:12px;}}
</style></head><body>
<h1>Real CV-syllable @120 — floor measurement package</h1>
<p><b>type:</b> vowel identity inside the syllable · <b>all stimuli
@120 Hz</b> · real corpus cuts and renders mixed, order shuffled ·
<b>for the principal's listen — NOT scored, no gate verdict</b></p>
<p>Task: identify the vowel you hear in the syllable. Answer by first
impression.</p>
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
    semantic:'REAL_SYL_120_FLOOR'
  }},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_real_syl_120_answers.json';
  a.click();
}}
</script>
</body></html>"""
    with open(os.path.join(PKG, "g1c_real_syl_120.html"), "w",
              encoding="utf-8") as f:
        f.write(html)

    # keys in a SEPARATE directory (SS12 audit requirement)
    keys_path = os.path.join(KEYS_DIR, "g1c_real_syl_120_keys.json")
    with open(keys_path, "w", encoding="utf-8") as f:
        json.dump({
            "seed": SEED,
            "semantic_label": "REAL_SYL_120_FLOOR",
            "keys_separated_from_sheet": True,
            "sheet": "rq_gt_pair/real_syl_120/g1c_real_syl_120.html",
            "provenance_rule": ("answers must declare BOTH ts and listener "
                                "(score_ep12p-style); UNATTESTED / colocated "
                                "evidence must not be cited as human evidence"),
            "trials": trials,
        }, f, indent=1, ensure_ascii=False)

    n_real = sum(1 for s in stims if s["kind"] == "real_cut_120")
    n_rend = sum(1 for s in stims if s["kind"] == "render_120")
    shift_flags = [s["f0_shift_residual_ok"] for s in stims
                   if s["kind"] == "real_cut_120"]
    payload = {
        "gate": "real CV-syllable @120 floor package readiness",
        "status": "READY_FOR_HUMAN_LISTENING",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": "0e9ce1e",
        "n_trials": len(trials),
        "groups": {"real_cut_120": n_real, "render_120": n_rend},
        "sheet": "rq_gt_pair/real_syl_120/g1c_real_syl_120.html",
        "keys": "rq_gt_pair/real_syl_120_keys/g1c_real_syl_120_keys.json",
        "keys_separated_from_sheet": True,
        "seed": SEED,
        "governing_dr": GOVERNING_DR,
        "manifest": "rq_gt_pair/real_syl/real_syl_manifest.json",
        "machine_comparison": "analyze_real_syl_v2_df2_out.json",
        "provenance_rule": ("listener + ts required at scoring "
                            "(score_ep12p-style); not scored here — the "
                            "principal listens LATER; no gate verdict"),
        "construction": {
            "real_shift": ("librosa.effects.pitch_shift to 120 Hz, duration "
                           "preserved (anchor-build method; F0 source = pyin "
                           "vowel-span median — the anchor build's HPS "
                           "estimator octave-halves on these sung cuts and "
                           "was verified to land 4/5 anchors at ~240 Hz; "
                           "shift clip widened ±12→±24 st — corpus cuts at "
                           "205-415 Hz), RMS matched 0.10 both groups"),
            "renders": ("字辨 package rq_gt_pair/c3syl/syl_{v}_120.wav, "
                        "RMS-matched 0.10, neutral filenames"),
        },
        "shift_residual_ok": all(shift_flags) if shift_flags else None,
        "caveats": [
            "real anchors are pitch-SHIFTED real speech — shift artifacts "
            "possible (registered DR caveat)",
            "e and i cuts use d onset (no clean b+final boundary in the "
            "corpus); renders use b onset",
            "n=5/group, single listener expected, forced choice 5-AFC",
        ],
        "claim_bound": ("floor measurement for the syllable-level gate "
                        "semantics DR; directional; no gate verdict"),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("package trials", len(trials), "->", payload["sheet"])
    print("keys (separate dir) ->", payload["keys"])
    print("ready-out ->", OUT)
    print("shift residual ok:", payload["shift_residual_ok"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
