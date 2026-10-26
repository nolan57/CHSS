# -*- coding: utf-8 -*-
"""build_stop_acceptance_v02: stimulus sets + sheets for the Cantonese stop
perception acceptance protocol v0.2 (frozen record:
docs/design/DSS_Stop_Perception_Acceptance_v02_Frozen_2026-10-26.md).

- Jyutping labels; aspiration and place are SEPARATE contrasts
- uniform vowel (`aa` = final `a:`), tone 1 (flat 385 Hz; 220 Hz only in A)
- A = diagnostic (2AFC aspiration / 3AFC place); B1/B2 = main acceptance;
  B3 = carrier sentence (DEFERRED); C = non-speech attention checks
- every referenced audio asset is ASSERTED to exist (the first build shipped
  'A/A_baa1_385.wav' instead of 'A/stim/A_baa1_385.wav' and browsers greyed
  the players out -- 2026-10-26)

Run:  python -X utf8 build_stop_acceptance_v02.py
"""
from __future__ import annotations

import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "stop_acc_v02")
SR = 44100
F0_MAIN = 385.0
F0_DIAG = 220.0
VOW_MS = 260.0

STOPS = [
    ("p",  "baa1", "labial",   False, "爸/巴 音；字典「爸」= p a:"),
    ("pʰ", "paa1", "labial",   True,  "怕 音；字典「怕」= pʰ a:"),
    ("t",  "daa1", "alveolar", False, "打 音但打为第 2 调 -> 合法音节 daa1"),
    ("tʰ", "taa1", "alveolar", True,  "合法音节（「塔」= taap 带 -p 韵尾）"),
    ("k",  "gaa1", "velar",    False, "家 音；字典「家」= k a:"),
    ("kʰ", "kaa1", "velar",    True,  "合法音节（字典「卡」= kaat，不采用）"),
]
BY_LABEL = {s[1]: s for s in STOPS}
ASP_PAIRS = [("baa1", "paa1"), ("daa1", "taa1"), ("gaa1", "kaa1")]
PLACE_U = [("baa1", "daa1"), ("daa1", "gaa1"), ("baa1", "gaa1")]
PLACE_A = [("paa1", "taa1"), ("taa1", "kaa1"), ("paa1", "kaa1")]

SHEET_CSS = (
    "<style>body{font:15px/1.6 system-ui;max-width:840px;margin:2em auto;"
    "padding:0 1em}audio{width:100%;margin:4px 0}"
    "label{display:inline-block;margin:4px 12px 4px 0}"
    ".t{border-top:1px solid #ddd;padding:14px 0}"
    "button{padding:8px 18px;font-size:15px}"
    ".hint{color:#666;font-size:13px}</style>")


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


def make_sheet(set_dir, title, trials, seed, instruction):
    for t in trials:
        fp = os.path.join(set_dir, t["stim"])
        if not os.path.exists(fp):
            raise SystemExit(f"missing asset: {fp}")
    order = np.random.default_rng(seed).permutation(len(trials))
    seq = [trials[i] for i in order]
    payload = [{"t": i + 1, "s": t["stim"], "options": t["options"],
                "task": t["task"]} for i, t in enumerate(seq)]
    answers_name = os.path.basename(set_dir) + "_answers.json"
    js = ("const T = " + json.dumps(payload, ensure_ascii=False) + ";\n"
          "const q = document.getElementById('q');\n"
          "T.forEach(t => {\n"
          "  const d = document.createElement('div'); d.className='t';\n"
          "  d.innerHTML = '<b>#' + t.t + '</b> <span class=\"hint\">[' + "
          "t.task + ']</span><br><audio controls preload=\"none\" src=\"' + "
          "t.s + '\"></audio><div>' +\n"
          "    t.options.map(o => '<label><input type=radio name=n' + t.t + "
          "' value=\"' + o + '\">' + o + '</label>').join('') +\n"
          "    '<label style=\"color:#b00\"><input type=checkbox id=ab' + "
          "t.t + '>突兀</label>';\n"
          "  q.appendChild(d);\n"
          "});\n"
          "function ex(){const o={};T.forEach(t=>{const r=document.querySelector("
          "'input[name=n'+t.t+']:checked');o[t.t]={answer:r?r.value:null,"
          "abrupt:document.getElementById('ab'+t.t).checked};});\n"
          "const b=new Blob([JSON.stringify({trials:o},null,1)],"
          "{type:'application/json'});const a=document.createElement('a');"
          "a.href=URL.createObjectURL(b);a.download='" + answers_name + "';"
          "a.click();document.getElementById('o').textContent='exported';}\n")
    parts = ["<!doctype html><meta charset='utf-8'>",
             f"<title>{title}</title>", SHEET_CSS,
             f"<h1>{title}</h1>", f"<p>{instruction}</p>",
             f"<p class='hint'>共 {len(seq)} 题。每题听完后再选；"
             "如觉得发音突兀请勾选。</p>",
             "<div id='q'></div>",
             "<p><button onclick='ex()'>导出答案 JSON</button></p>",
             "<pre id='o'></pre>", "<script>", js, "</script>"]
    path = os.path.join(set_dir, "sheet.html")
    open(path, "w", encoding="utf-8").write("\n".join(parts))
    # the scorer needs trial-number -> truth; the sheet order IS the authority
    return path, [{"t": i + 1, "truth": t["truth"],
                   "options": t["options"], "task": t["task"],
                   "stim": t["stim"]}
                  for i, t in enumerate(seq)]


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    os.makedirs(OUT, exist_ok=True)
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    def render_stop(label, f0=F0_MAIN):
        tok, _jp, place, asp, _n = BY_LABEL[label]
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place, "aspirated": asp},
            a44, f0=f0, vow_ms=VOW_MS)
        y, _b, _s = rar.render_traj(traj, f0_regime=str(int(round(f0))))
        return np.asarray(y, dtype=np.float64)

    # A: diagnostic
    a_dir = os.path.join(OUT, "A")
    a_stim = os.path.join(a_dir, "stim")
    os.makedirs(a_stim, exist_ok=True)
    a_trials = []
    tasks = ([(p, "2AFC-aspiration") for p in ASP_PAIRS]
             + [(p, "3AFC-place")
                for p in (("baa1", "daa1", "gaa1"),
                          ("paa1", "taa1", "kaa1"))])
    for opts, kind in tasks:
        for lab in opts:
            for f0 in (F0_MAIN, F0_DIAG):
                name = f"A_{lab}_{int(f0)}.wav"
                write_wav(os.path.join(a_stim, name), render_stop(lab, f0))
                a_trials.append({"stim": "stim/" + name,
                                 "options": list(opts), "truth": lab,
                                 "task": kind})

    # B1: aspiration
    b1_dir = os.path.join(OUT, "B1")
    b1_stim = os.path.join(b1_dir, "stim")
    os.makedirs(b1_stim, exist_ok=True)
    b1_trials = []
    for pair in ASP_PAIRS:
        for lab in pair:
            for rep in range(4):
                name = f"B1_{lab}_{rep}.wav"
                write_wav(os.path.join(b1_stim, name), render_stop(lab))
                b1_trials.append({"stim": "stim/" + name,
                                  "options": list(pair), "truth": lab,
                                  "task": "2AFC-aspiration"})

    # B2: place
    b2_dir = os.path.join(OUT, "B2")
    b2_stim = os.path.join(b2_dir, "stim")
    os.makedirs(b2_stim, exist_ok=True)
    b2_trials = []
    for pair in PLACE_U + PLACE_A:
        for lab in pair:
            for rep in range(3):
                name = f"B2_{lab}_{rep}.wav"
                write_wav(os.path.join(b2_stim, name), render_stop(lab))
                b2_trials.append({"stim": "stim/" + name,
                                  "options": list(pair), "truth": lab,
                                  "task": "2AFC-place"})

    # C: attention
    c_dir = os.path.join(OUT, "C")
    c_stim = os.path.join(c_dir, "stim")
    os.makedirs(c_stim, exist_ok=True)
    for hz, lab in ((1000.0, "tone_1k"), (2000.0, "tone_2k")):
        t = np.arange(int(0.25 * SR)) / SR
        y = 0.5 * np.sin(2 * np.pi * hz * t) * np.hanning(t.size)
        write_wav(os.path.join(c_stim, f"C_{lab}.wav"), y)
    c_trials = []
    for rep in range(4):
        for lab in ("tone_1k", "tone_2k"):
            # truth MUST be one of the options (the scorer compares them
            # directly; storing the stim id here made a perfect 8/8 read as 0/8
            # -- caught 2026-10-26)
            c_trials.append({"stim": f"stim/C_{lab}.wav",
                             "options": ["1kHz", "2kHz"],
                             "truth": "1kHz" if lab == "tone_1k" else "2kHz",
                             "task": "2AFC-attention"})

    # ---- A split by task (task-mixing confound, 2026-10-26) ----
    a_asp = [t for t in a_trials if t["task"] == "2AFC-aspiration"]
    a_plc = [{**t, "stim": "../A/" + t["stim"]}
             for t in a_trials if t["task"] == "3AFC-place"]
    _, a_asp_order = make_sheet(
        a_dir, "A-送气 集 — 孤立音节诊断（二选一）", a_asp, 101,
        "同一部位内二选一（是否送气）。粤语第 1 调、元音 aa。")
    os.makedirs(os.path.join(OUT, "A_place"), exist_ok=True)
    _, a_plc_order = make_sheet(
        os.path.join(OUT, "A_place"),
        "A-部位 集 — 孤立音节诊断（三选一）", a_plc, 111,
        "同一送气条件下三选一（部位）。粤语第 1 调、元音 aa。")
    a_order = a_asp_order + a_plc_order      # legacy combined (retired)
    _, b1_order = make_sheet(b1_dir, "B1 集 — 送气最小对立（主验收）", b1_trials, 102,
               "同一部位、同一元音 aa、第 1 调；只有送气与否不同。")
    _, b2_order = make_sheet(b2_dir, "B2 集 — 部位对照（主验收）", b2_trials, 103,
               "同一送气条件、同一元音 aa、第 1 调；只有部位不同。")
    _, c_order = make_sheet(c_dir, "C 集 — 注意力检查（纯音）", c_trials, 104,
               "这些不是语音，用于检查注意力与耳机。选你听到的音高。")

    keys = {
        "protocol": "Cantonese stop acceptance v0.2 (frozen 2026-10-26)",
        "vowel": "aa (final a:)", "tone": "1 (flat 385 Hz; 220 Hz in A only)",
        "jyutping_note": "legal syllables; real-word: baa1=爸音, paa1=怕音, "
                         "gaa1=家音; daa1/taa1/kaa1 have no tone-1 real word",
        "f0_main_hz": F0_MAIN, "f0_diag_hz": F0_DIAG,
        "loudness": "peak-normalised 0.85",
        "sheets": {"native": "native_verify.html",
                   "A-asp": "A/sheet.html",
                   "A-place": "A_place/sheet.html",
                   "B1": "B1/sheet.html", "B2": "B2/sheet.html",
                   "C": "C/sheet.html"},
        "a_set_note": "A is emitted as TWO sheets (aspiration 2AFC / place "
                      "3AFC); mixing both task types in one sheet confounded "
                      "the response set (measured 2026-10-26)",
        "orders": {"A": a_order, "A-asp": a_asp_order,
                   "A-place": a_plc_order,
                   "B1": b1_order, "B2": b2_order, "C": c_order},
        "b3": "DEFERRED (carrier sentence needs sentence-level sequencing)",
    }
    json.dump(keys, open(os.path.join(OUT, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    rows = []
    for lab, (tok, jp, place, asp, note) in BY_LABEL.items():
        rel = f"A/stim/A_{lab}_{int(F0_MAIN)}.wav"
        if not os.path.exists(os.path.join(OUT, rel)):
            raise SystemExit(f"missing asset: {rel}")
        rows.append(
            "<tr><td><b>" + jp + "</b></td><td>" + place + "</td><td>" +
            ("送气" if asp else "不送气") + "</td>"
            "<td><audio controls preload='none' src='" + rel + "'></audio></td>"
            "<td><select id='v_" + jp + "'><option>未听</option>"
            "<option>正确</option><option>不对</option></select> "
            "<input id='c_" + jp + "' placeholder='若不对，应为？'/></td>"
            "<td style='font-size:12px;color:#666'>" + note + "</td></tr>")
    html = ("<!doctype html><meta charset='utf-8'><title>粤语塞音标签核验</title>"
            + SHEET_CSS +
            "<h1>粤语母语者标签核验（v0.2 §1 前置门）</h1>"
            "<p>请逐条试听：确认该音频听起来是否为标注的音节（同部位、第 1 调、"
            "元音 aa）。若不对，请写出你听到的音节（粤拼）。"
            "此表通过后才能进行正式测试。</p>"
            "<table><tr><th>标注</th><th>部位</th><th>送气</th><th>音频</th>"
            "<th>核验</th><th>说明</th></tr>" + "".join(rows) + "</table>"
            "<p><button onclick=\"ex()\">导出核验结果 JSON</button></p>"
            "<pre id='o'></pre><script>"
            "function ex(){const o={};document.querySelectorAll('select')"
            ".forEach(s=>{const k=s.id.slice(2);o[k]={verdict:s.value,"
            "heard:document.getElementById('c_'+k).value};});"
            "const b=new Blob([JSON.stringify({native_verification:o},null,1)],"
            "{type:'application/json'});const a=document.createElement('a');"
            "a.href=URL.createObjectURL(b);"
            "a.download='native_verify_answers.json';a.click();"
            "document.getElementById('o').textContent='exported';}</script>")
    open(os.path.join(OUT, "native_verify.html"), "w",
         encoding="utf-8").write(html)

    open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8").write(
        "Cantonese stop acceptance v0.2 — stimulus package\n\n"
        "native_verify.html  BLOCKING gate: a Cantonese native speaker must\n"
        "                    verify the 6 labels before any formal test.\n"
        "A/sheet.html        diagnostic (2AFC aspiration / 3AFC place)\n"
        "B1/sheet.html       main acceptance: aspiration minimal pairs\n"
        "B2/sheet.html       main acceptance: place contrasts\n"
        "C/sheet.html        attention checks (pure tones)\n"
        "B3                  DEFERRED (needs sentence-level sequencing)\n\n"
        "If the browser blocks local file audio, serve over HTTP:\n"
        "  cd stop_acc_v02 && python -m http.server 8000\n"
        "  open http://127.0.0.1:8000/native_verify.html\n")

    print("trial counts:", {"A": len(a_trials), "B1": len(b1_trials),
                            "B2": len(b2_trials), "C": len(c_trials)})
    print("sheets:", keys["sheets"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
