# -*- coding: utf-8 -*-
"""build_a7_phase3_listening: phase 3 of ruling CR-2026-10-26-003 — stop
identification / abruptness acceptance.

Stimuli: the six Cantonese stops /p t k pʰ tʰ kʰ/ + vowel /a/, rendered by the
LIVE production path with the phase-1 dB-linear burst attack. Two pitches
(220 / 385 Hz) x two repetitions = 24 trials, shuffled deterministically, plus
3 duplicate-pair attention catches (same audio served twice far apart) -> 27
trials.

Acceptance (pre-registered, from the ruling): identification >= 90 % and NO
"abrupt / click-like" report. The scorer also reports the place-confusion
matrix (labial / alveolar / velar x unaspirated / aspirated) because the
ruling's phase-4 trigger depends on WHICH confusion appears if it fails.

Run:  python -X utf8 build_a7_phase3_listening.py
Out:  a7_phase3/{sheet.html, keys.json, README.txt, stim/*.wav}
"""
from __future__ import annotations

import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("--tag", default="a7_phase3")
_ap.add_argument("--seed", type=int, default=20261026)
_args, _ = _ap.parse_known_args()
TAG = _args.tag
OUT_DIR = os.path.join(BASE, TAG)
STIM_DIR = os.path.join(OUT_DIR, "stim")
KEY_PATH = os.path.join(OUT_DIR, "keys.json")
SHEET = os.path.join(OUT_DIR, "sheet.html")

STOPS = [("p", "ba", "unaspirated labial"), ("pʰ", "pa", "aspirated labial"),
         ("t", "da", "unaspirated alveolar"), ("tʰ", "ta", "aspirated alveolar"),
         ("k", "ga", "unaspirated velar"), ("kʰ", "ka", "aspirated velar")]
F0S = (220.0, 385.0)
REPS = 2
LABELS = ["ba", "pa", "da", "ta", "ga", "ka"]


def write_wav(path, y, sr=44100):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    os.makedirs(STIM_DIR, exist_ok=True)
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    rng = np.random.default_rng(_args.seed)
    trials = []
    for (tok, label, desc), f0 in [(s, f) for s in STOPS for f in F0S]:
        for rep in range(REPS):
            spec = {"id": tok, "class": "stop", "place": {
                "p": "labial", "pʰ": "labial", "t": "alveolar",
                "tʰ": "alveolar", "k": "velar", "kʰ": "velar"}[tok],
                "aspirated": tok.endswith("ʰ")}
            traj = rar.build_cv_trajectory(spec, a44, f0=f0)
            y, _buf, _st = rar.render_traj(traj, f0_regime=str(int(round(f0))))
            name = f"{tok}_{int(f0)}_{rep}.wav"
            write_wav(os.path.join(STIM_DIR, name), y)
            trials.append({"stim": name, "truth": label, "stop": tok,
                           "f0": f0, "desc": desc})

    # duplicate-pair attention catches: reuse 3 existing renders far apart
    catches = []
    for j in (0, 7, 14):
        src = trials[j]
        name = f"catch_{src['truth']}_{src['f0']}.wav"
        import shutil
        shutil.copyfile(os.path.join(STIM_DIR, src["stim"]),
                        os.path.join(STIM_DIR, name))
        catches.append({"stim": name, "truth": src["truth"],
                        "stop": src["stop"], "f0": src["f0"],
                        "desc": src["desc"], "catch": True})

    all_trials = trials + catches
    order = rng.permutation(len(all_trials))
    shuffled = [all_trials[i] for i in order]
    for i, t in enumerate(shuffled):
        t["trial"] = i + 1
    json.dump({"instrument": "A7 phase 3 — stop identification",
               "acceptance": {"identification_min": 0.90,
                              "abruptness": "no abrupt/click reports"},
               "labels": LABELS, "trials": shuffled},
              open(KEY_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    html = ["<!doctype html><meta charset='utf-8'>",
            "<title>A7 phase 3 — stop identification</title>",
            "<style>body{font:15px/1.6 system-ui;max-width:760px;margin:2em auto;"
            "padding:0 1em}audio{width:100%}label{display:inline-block;margin:"
            "4px 10px 4px 0}button{padding:8px 18px;font-size:15px}"
            ".t{border-top:1px solid #ddd;padding:12px 0}</style>",
            "<h1>A7 phase 3 — 粤语塞音辨识</h1>",
            "<p>听每个音节，选择你听到的是哪一个（ba/pa 是双唇，da/ta 是齿龈，"
            "ga/ka 是软腭；带 p/t/k 的为送气）。共 27 题（含重复项，用于注意力检查）。"
            "每题听完再做选择；若感觉发音<b>突兀/爆音异常</b>，勾选该题的「突兀」框。</p>",
            "<div id='q'></div><p><button onclick='done()'>导出答案 JSON</button></p>",
            "<pre id='out'></pre>",
            "<script>",
            "const TAG_ANSWERS = '' + '''", json.dumps({"labels": LABELS}, ensure_ascii=False), ";",
            "const T = ", json.dumps([{"t": t["trial"], "s": t["stim"]}
                                      for t in shuffled]), ";",
            "let ans = {};",
            "const q = document.getElementById('q');",
            "T.forEach(t => {",
            "  const d = document.createElement('div'); d.className = 't';",
            "  d.innerHTML = `<b>#${t.t}</b><br><audio controls src='stim/${t.s}'>",
            "  </audio><div>` + K.labels.map(l =>",
            "    `<label><input type=radio name=n${t.t} value=${l}>${l}</label>`).join('') +",
            "    `<label style='color:#b00'><input type=checkbox id=ab${t.t}>突兀</label></div>`;",
            "  q.appendChild(d);",
            "});",
            "function done(){",
            "  T.forEach(t => { const r = document.querySelector(`input[name=n${t.t}]:checked`);",
            "    ans[t.t] = {answer: r ? r.value : null,",
            "               abrupt: document.getElementById('ab'+t.t).checked}; });",
            "  const blob = new Blob([JSON.stringify({trials: ans}, null, 1)],",
            "                        {type:'application/json'});",
            "  const a = document.createElement('a'); a.href = URL.createObjectURL(blob);",
            f"  a.download = '{TAG}_answers.json'; a.click();",
            "  document.getElementById('out').textContent = 'exported a7_phase3_answers.json';",
            "}",
            "</script>"]
    open(SHEET, "w", encoding="utf-8").write("\n".join(html))
    open(os.path.join(OUT_DIR, "README.txt"), "w", encoding="utf-8").write(
        "A7 phase 3 listening package\n"
        "1. open sheet.html in a browser\n"
        "2. listen to every trial and pick ba/pa/da/ta/ga/ka\n"
        "3. tick 突兀 only if a burst sounds abrupt/click-like\n"
        "4. export -> a7_phase3_answers.json, then run:\n"
        "   python -X utf8 score_a7_phase3.py a7_phase3_answers.json\n")
    print(f"{len(shuffled)} trials ({len(trials)} main + {len(catches)} catches)")
    print("sheet  ->", SHEET)
    print("keys   ->", KEY_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
