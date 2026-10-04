# -*- coding: utf-8 -*-
"""g1c_c3syl_build: syllable-context identification diagnostic ("字辨").

Principal hypothesis (design doc DSS_Syllable_Context_Identification_
Diagnostic_2026-10-04.md): isolated vowels at 120 Hz sit at the real-speech
floor, but CV-syllable context (coarticulated closure->release->vowel)
should restore vowel identifiability. 10 rendered trials:
  b+{a,i,u,e,o} @120 Hz   (contested regime)
  b+{a,i,u,e,o} @385 Hz   (certified identity register, ceiling control)
Construction = the proven word-example path (build_cv_trajectory +
render_traj; kl_renderer F0-regime aspiration applies automatically).

Diagnostic only — no gate verdict, C3_new bar 0.8 unmoved.

Writes:
  rq_gt_pair/c3syl/syl_{v}_{reg}.wav
  rq_gt_pair/c3syl/g1c_c3syl.html + g1c_c3syl_keys.json
  rq_g1c_c3syl_ready_out.json

Run:  python -X utf8 g1c_c3syl_build.py
"""
from __future__ import annotations

import json
import os
import random
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
OUTDIR = os.path.join(BASE, "rq_gt_pair", "c3syl")
OUT = os.path.join(BASE, "rq_g1c_c3syl_ready_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
REGS = [("120", 120.0), ("385", 385.0)]
SEED = 20261009
SR = 44100


def write_wav(path, y, sr):
    import wave
    y32 = np.clip(y, -1.0, 1.0)
    pcm = (y32 * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def main() -> int:
    from render_audition_runtime import build_cv_trajectory, render_traj

    os.makedirs(OUTDIR, exist_ok=True)
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    onsets = reg["onsets"]
    spec = {**onsets["b"], "id": "b"}

    trials = []
    for v in VOWELS:
        for reg_name, f0 in REGS:
            wav_name = f"syl_{v}_{reg_name}.wav"
            wav_path = os.path.join(OUTDIR, wav_name)
            traj = build_cv_trajectory(
                spec, a44_lib[v], f0=f0,
                clo_ms=55.0, rel_ms=40.0, vot_ms=20.0, vow_ms=150.0)
            y, buf, _ = render_traj(traj, f0_regime=reg_name)
            write_wav(wav_path, y, SR)
            trials.append({
                "trial_id": f"c3syl_b{v}_{reg_name}",
                "type": "vowel_identity_in_syllable",
                "question": "Which vowel do you hear in the syllable? "
                            "(onset is always b)",
                "audio": wav_name,
                "options": VOWELS,
                "answer_key": v,
                "phoneme": v,
                "register": reg_name,
                "f0_hz": f0,
                "duration_s": round(y.size / SR, 3),
                "buf_sha16": buf.sha16(),
            })
    rng = random.Random(SEED)
    rng.shuffle(trials)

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
<html><head><meta charset="utf-8"><title>C3-syllable context diagnostic</title>
<style>
body{{font-family:sans-serif;max-width:720px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.opts label{{margin-right:12px;}}
</style></head><body>
<h1>C3-syllable context identification — "字辨" (@120 vs @385)</h1>
<p><b>type:</b> vowel identity <b>inside the syllable</b> (onset always
<b> + vowel) · 5 trials @120 Hz + 5 trials @385 Hz, shuffled ·
<b>diagnostic only</b></p>
<p>Task: identify the vowel you hear in the syllable. Answer by first
impression. Do not expect the register — just the vowel.</p>
{''.join(rows_html)}
<button onclick="exportJSON()">Export answers</button>
<script>
function exportJSON(){{
  const answers=[];
  document.querySelectorAll('.trial').forEach(d=>{{
    const i=+d.dataset.i;
    const sel=d.querySelector('input:checked');
    answers.push({{trial_index:i, answer: sel?sel.value:null}});
  }});
  const blob=new Blob([JSON.stringify({{
    answers, ts:new Date().toISOString(), semantic:'C3SYL_DIAGNOSTIC'
  }},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_c3syl_answers.json'; a.click();
}}
</script>
</body></html>"""
    with open(os.path.join(OUTDIR, "g1c_c3syl.html"), "w", encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(OUTDIR, "g1c_c3syl_keys.json"), "w",
              encoding="utf-8") as f:
        json.dump({"seed": SEED, "semantic_label": "C3SYL_DIAGNOSTIC",
                   "trials": trials}, f, indent=1, ensure_ascii=False)

    payload = {
        "gate": "C3-syllable context identification readiness (字辨)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_trials": len(trials),
        "registers": {"120": 5, "385": 5},
        "design_doc": ("docs/design/"
                       "DSS_Syllable_Context_Identification_Diagnostic_"
                       "2026-10-04.md"),
        "html": "rq_gt_pair/c3syl/g1c_c3syl.html",
        "PASS": len(trials) == 10,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("c3syl trials", len(trials), "->", payload["html"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
