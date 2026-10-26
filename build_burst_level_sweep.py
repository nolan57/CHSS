# -*- coding: utf-8 -*-
"""build_burst_level_sweep: perceptual level-cap diagnostic for the stop burst.

Trigger: the v0.2 A-set diagnostic returned 3AFC place 2/12 = 0.167 (BELOW the
1/3 chance level) while L1 acoustics PASS (centroids in their registered bands,
VOT contrast 39.9 ms) and A8 confirms a 10-18 dB place spread in the burst
spectrum. Protocol §5 (L1 pass + L2 poor) says: look for the missing cue. The
measured burst is 5.9-7.7 dB below the vowel PEAK (-10..-12 dB in RMS), so the
candidate is LEVEL (masking), not spectral shape.

Design (registered here):
  - unaspirated trio only (baa1/daa1/gaa1), 3AFC (chance 1/3)
  - burst level offsets 0 / +6 / +10 / +14 dB relative to the current burst
    (0 = the production level; +14 lands the burst slightly ABOVE the vowel)
  - 3 stops x 4 levels x 2 reps = 24 trials, one shuffled sheet
  - reading: the LOWEST offset whose 3AFC accuracy CI lower bound exceeds
    1/3 is the perceptual level cap; if NO offset does, the cue is not a level
    problem (then the next hypothesis is burst spectral mapping, protocol §5
    "re-examine the stimulus design")

Run:  python -X utf8 build_burst_level_sweep.py
Out:  stop_acc_v02/LVL/{sheet.html,stim/*,keys.json}
"""
from __future__ import annotations

import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "stop_acc_v02", "LVL")
STIM = os.path.join(OUT, "stim")
SR = 44100
OFFSETS = [0, 6, 10, 14]
STOPS = [("p", "baa1", "labial"), ("t", "daa1", "alveolar"),
         ("k", "gaa1", "velar")]
OPTIONS = ["baa1", "daa1", "gaa1"]
REPS = 2
SHEET_CSS = (
    "<style>body{font:15px/1.6 system-ui;max-width:820px;margin:2em auto;"
    "padding:0 1em}audio{width:100%;margin:4px 0}"
    "label{display:inline-block;margin:4px 12px 4px 0}"
    ".t{border-top:1px solid #ddd;padding:14px 0}"
    "button{padding:8px 18px;font-size:15px}.hint{color:#666;font-size:13px}"
    "</style>")


def write_wav(path, y, sr=SR):
    y = np.asarray(y, dtype=np.float64)
    pk = np.abs(y).max() if y.size else 0.0
    if pk > 1e-9:
        y = y / pk * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    os.makedirs(STIM, exist_ok=True)
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    trials = []
    for off in OFFSETS:
        for tok, jp, place in STOPS:
            for rep in range(REPS):
                traj = rar.build_cv_trajectory(
                    {"id": tok, "class": "stop", "place": place,
                     "aspirated": False},
                    a44, f0=385.0, burst_gain_db=float(off))
                y, _b, _s = rar.render_traj(traj, f0_regime="385")
                name = f"L{off}_{jp}_{rep}.wav"
                write_wav(os.path.join(STIM, name), y)
                trials.append({"stim": "stim/" + name, "truth": jp,
                               "level_db": off, "options": list(OPTIONS),
                               "task": f"3AFC-place @ {off:+d} dB"})

    order = np.random.default_rng(201).permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        assert os.path.exists(os.path.join(OUT, t["stim"])), t["stim"]
        t["t"] = i + 1
    json.dump({"protocol": "burst level-cap sweep (v0.2 §5 diagnostic)",
               "offsets_db": OFFSETS, "chance": 1 / 3,
               "orders": [{"t": t["t"], "truth": t["truth"],
                           "level_db": t["level_db"],
                           "options": t["options"], "task": t["task"],
                           "stim": t["stim"]} for t in seq]},
              open(os.path.join(OUT, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    payload = [{"t": t["t"], "s": t["stim"], "options": t["options"]}
               for t in seq]
    js = ("const T = " + json.dumps(payload, ensure_ascii=False) + ";\n"
          "const q=document.getElementById('q');\n"
          "T.forEach(t=>{const d=document.createElement('div');"
          "d.className='t';"
          "d.innerHTML='<b>#'+t.t+'</b><br><audio controls preload=\"none\" "
          "src=\"'+t.s+'\"></audio><div>'+"
          "t.options.map(o=>'<label><input type=radio name=n'+t.t+' "
          "value=\"'+o+'\">'+o+'</label>').join('')+'</div>';"
          "q.appendChild(d);});\n"
          "function ex(){const o={};T.forEach(t=>{"
          "const r=document.querySelector('input[name=n'+t.t+']:checked');"
          "o[t.t]={answer:r?r.value:null};});"
          "const b=new Blob([JSON.stringify({trials:o},null,1)],"
          "{type:'application/json'});const a=document.createElement('a');"
          "a.href=URL.createObjectURL(b);a.download='LVL_answers.json';"
          "a.click();document.getElementById('o').textContent='exported';}\n")
    html = ("<!doctype html><meta charset='utf-8'><title>爆发电平扫描</title>"
            + SHEET_CSS +
            "<h1>爆发电平扫描（部位三选一）</h1>"
            "<p>每个音节是 baa1 / daa1 / gaa1 之一（第 1 调、元音 aa）。"
            "各题爆发响度不同，请忽略响度差异，只判断部位。</p>"
            f"<p class='hint'>共 {len(seq)} 题，机会水平 1/3。</p>"
            "<div id='q'></div><p><button onclick='ex()'>导出答案 JSON</button></p>"
            "<pre id='o'></pre><script>" + js + "</script>")
    open(os.path.join(OUT, "sheet.html"), "w", encoding="utf-8").write(html)
    print("levels:", OFFSETS, "trials:", len(seq))
    print("sheet ->", os.path.join(OUT, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
