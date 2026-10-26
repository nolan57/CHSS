# -*- coding: utf-8 -*-
"""build_b1b_rerun: B1 re-run instrument after the 24/24 inversion.

DIAGNOSIS (2026-10-26): the first B1 block returned 0/24 with a PERFECT
content inversion (baa1->paa1 4/4, paa1->baa1 4/4, ...) on audio that is
BYTE-IDENTICAL to the A-set files (sha256 verified) where the same listener
scored 5/6 correct at 385 Hz. Position bias is excluded (options #1/#2 chosen
12/12), the labels are correct, and the Jyutping notation had been verified
by the native gate. The only remaining class of explanation is a SESSION-LEVEL
CRITERION FLIP (a consistent but reversed response rule inside the block),
which duplicate trials cannot detect because the rule is consistent.

Instrument changes (all three are standard perception-test practice):
  1. RANDOMISE the option order per trial (defeats label-order strategies and
     makes position-based responding non-viable); the per-trial order is
     recorded in the keys.
  2. STATE the Jyutping convention on the sheet
     (baa1/daa1/gaa1 = 不送气 ; paa1/taa1/kaa1 = 送气).
  3. Add a 2-TRIAL PRACTICE BLOCK WITH FEEDBACK so the criterion is fixed
     before the measured block.

Run:  python -X utf8 build_b1b_rerun.py
Out:  stop_acc_v02/B1b/{sheet.html,keys.json,stim/*}
"""
from __future__ import annotations

import json
import os
import shutil
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "stop_acc_v02", "B1b")
STIM = os.path.join(OUT, "stim")
SRC_STIM = os.path.join(BASE, "stop_acc_v02", "B1", "stim")
PAIRS = [("baa1", "paa1"), ("daa1", "taa1"), ("gaa1", "kaa1")]
REPS = 4


def main() -> int:
    os.makedirs(STIM, exist_ok=True)
    rng = np.random.default_rng(211)

    trials = []
    for pair in PAIRS:
        for lab in pair:
            for rep in range(REPS):
                src = os.path.join(SRC_STIM, f"B1_{lab}_{rep}.wav")
                if not os.path.exists(src):
                    raise SystemExit(f"missing source stimulus: {src}")
                name = f"B1b_{lab}_{rep}.wav"
                shutil.copyfile(src, os.path.join(STIM, name))
                opts = list(pair)
                rng.shuffle(opts)                     # (1) random option order
                trials.append({"stim": "stim/" + name, "truth": lab,
                               "options": opts})
    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        assert os.path.exists(os.path.join(OUT, t["stim"])), t["stim"]
        t["t"] = i + 1

    practice = [
        {"stim": "stim/B1b_baa1_0.wav", "truth": "baa1"},
        {"stim": "stim/B1b_paa1_0.wav", "truth": "paa1"},
    ]
    json.dump({"protocol": "B1b re-run (randomised options + practice + "
                           "explicit convention)",
               "convention": "baa1/daa1/gaa1 = 不送气; paa1/taa1/kaa1 = 送气",
               "practice": practice,
               "orders": [{"t": t["t"], "truth": t["truth"],
                           "options": t["options"], "stim": t["stim"]}
                          for t in seq]},
              open(os.path.join(OUT, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    payload = [{"t": t["t"], "s": t["stim"], "options": t["options"]}
               for t in seq]
    practice_html = "".join(
        "<div class='t'><b>练习 " + str(i + 1) + "</b><br>"
        "<audio controls preload='none' src='" + p["stim"] + "'></audio>"
        "<button onclick=\"document.getElementById('pa" + str(i) +
        "').textContent='答案: " + p["truth"] + "'\">显示答案</button>"
        "<span id='pa" + str(i) + "' class='hint'></span></div>"
        for i, p in enumerate(practice))
    js = ("const T = " + json.dumps(payload, ensure_ascii=False) + ";\n"
          "const q=document.getElementById('q');\n"
          "T.forEach(t=>{const d=document.createElement('div');d.className='t';"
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
          "a.href=URL.createObjectURL(b);a.download='B1b_answers.json';"
          "a.click();document.getElementById('o').textContent='exported';}\n")
    html = ("<!doctype html><meta charset='utf-8'><title>B1b 送气辨识</title>"
            "<style>body{font:15px/1.6 system-ui;max-width:820px;margin:2em auto;"
            "padding:0 1em}audio{width:100%;margin:4px 0}"
            "label{display:inline-block;margin:4px 12px 4px 0}"
            ".t{border-top:1px solid #ddd;padding:14px 0}"
            "button{padding:6px 14px;font-size:14px}"
            ".hint{color:#666;font-size:13px;margin-left:10px}"
            ".conv{background:#f4f4f4;padding:10px;border-radius:6px}"
            "</style>"
            "<h1>B1b — 送气最小对立（随机选项顺序）</h1>"
            "<p class='conv'><b>约定（重要）：</b>"
            "baa1 / daa1 / gaa1 = <b>不送气</b>；"
            "paa1 / taa1 / kaa1 = <b>送气</b>。"
            "送气音在释放后有一段送气噪声，声带振动更晚开始。</p>"
            "<h2>练习（2 题，可看答案）</h2>" + practice_html +
            "<h2>正式（" + str(len(seq)) + " 题）</h2>"
            "<div id='q'></div>"
            "<p><button onclick='ex()'>导出答案 JSON</button></p>"
            "<pre id='o'></pre><script>" + js + "</script>")
    open(os.path.join(OUT, "sheet.html"), "w", encoding="utf-8").write(html)
    print("trials:", len(seq), "| random option order: yes | practice: 2")
    print("sheet ->", os.path.join(OUT, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
