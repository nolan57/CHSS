# -*- coding: utf-8 -*-
"""build_b3c2: B3c-2 — the B3c instrument re-rendered on the nasal-branch
sentence stack (DR DSS_Nasal_Branch_Sentence_Extension_DR_2026-10-30 §6).

Same 12-trial instrument as B3c (我听到 + 6 stop targets, fill-in + 1-7
naturalness, 2 reps, randomized order, practice block) so the B3c session
(0.167 exact / 5.0 naturalness / labial collapse) is the A/B reference.
NOT a single-variable experiment and not one: relative to B3c the stack
gains (a) nasal branch (我=ŋ onset, 听=-ŋ coda), (b) coarticulation
blending (no 30 ms silence gaps), (c) tone contours, (d) HEAD compromise
burst bands. The question is the ABSOLUTE intelligibility/naturalness of
the new stack; attribution is the formal panel's job.

Also renders 3 showcase sentences exercising nasal onsets / codas / tones:
  你好吗    n+ei(5)  h+ou(2)  m+a(3)
  我听到妈妈  ŋ+o(4)  tʰ+e+ŋ(1)  t+ou(3)  m+a(4)  m+a(1)
  你听到我   n+ei(5)  tʰ+e+ŋ(1)  t+ou(3)  ŋ+o(4)

Answers export now carries LISTENER METADATA (listener id field) — the
gap registered by the 2026-10-30 B1b pool finding.

Run:  python -X utf8 build_b3c2.py
Out:  b3c2/{sheet.html, keys.json, stim/*.wav}
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import wave
import zlib

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "b3c2")
STIM = os.path.join(OUT, "stim")
SR = 44100
BASE_F0 = 340.0

from render_sentence_runtime import build_sentence, render_sentence

CONVENTION = ("每题是一个完整句子「我听到 X」，X 是最后那个音节。"
              "请填入你听到的最后一个音节（粤拼），并给整句 1–7 自然度分。"
              "粤拼约定：b/d/g 不送气，p/t/k 送气。")

TARGETS = [
    ("baa1", {"onset": "b", "aspirated": False, "final": "a", "tone": 1}),
    ("paa1", {"onset": "p", "aspirated": True, "final": "a", "tone": 1}),
    ("daa1", {"onset": "d", "aspirated": False, "final": "a", "tone": 1}),
    ("taa1", {"onset": "t", "aspirated": True, "final": "a", "tone": 1}),
    ("gaa1", {"onset": "g", "aspirated": False, "final": "a", "tone": 1}),
    ("kaa1", {"onset": "k", "aspirated": True, "final": "a", "tone": 1}),
]
CARRIER = [{"onset": "ŋ", "final": "o", "tone": 4},
           {"onset": "t", "aspirated": True, "final": "e", "tone": 1,
            "coda": "ŋ"},
           {"onset": "t", "aspirated": False, "final": "ou", "tone": 3}]

SHOWCASE = [
    ("nei5hou2maa3", "你好吗", [
        {"onset": "n", "final": "ei", "tone": 5},
        {"onset": "h", "final": "ou", "tone": 2},
        {"onset": "m", "final": "a", "tone": 3}]),
    ("ngotengdou3maa4maa1", "我听到妈妈", [
        {"onset": "ŋ", "final": "o", "tone": 4},
        {"onset": "t", "aspirated": True, "final": "e", "tone": 1,
         "coda": "ŋ"},
        {"onset": "t", "aspirated": False, "final": "ou", "tone": 3},
        {"onset": "m", "final": "a", "tone": 4},
        {"onset": "m", "final": "a", "tone": 1}]),
    ("nei5tengdou3ngo5", "你听到我", [
        {"onset": "n", "final": "ei", "tone": 5},
        {"onset": "t", "aspirated": True, "final": "e", "tone": 1,
         "coda": "ŋ"},
        {"onset": "t", "aspirated": False, "final": "ou", "tone": 3},
        {"onset": "ŋ", "final": "o", "tone": 4}]),
]


def write_wav(path, y):
    y = np.asarray(y, dtype=np.float64)
    pk = np.abs(y).max() if y.size else 0.0
    if pk > 1e-9:
        y = y / pk * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> int:
    os.makedirs(STIM, exist_ok=True)

    trials = []
    for jp, tgt in TARGETS:
        syls = CARRIER + [tgt]
        traj = build_sentence(syls, base_f0=BASE_F0,
                              sentence_id=f"B3C2_{jp}")
        y, _b, _s = render_sentence(traj)
        name = f"B3C2_{jp}.wav"
        write_wav(os.path.join(STIM, name), y)
        dur = y.size / SR
        print(f"  {jp}: {dur:.2f}s -> {name}", flush=True)
        for rep in range(2):
            trials.append({"stim": "stim/" + name, "truth": jp, "rep": rep})

    showcase_files = []
    for slug, hanzi, syls in SHOWCASE:
        traj = build_sentence(syls, base_f0=BASE_F0, sentence_id=f"SC_{slug}")
        y, _b, _s = render_sentence(traj)
        name = f"SC_{slug}.wav"
        write_wav(os.path.join(STIM, name), y)
        showcase_files.append({"file": "stim/" + name, "hanzi": hanzi,
                               "duration_s": round(y.size / SR, 2)})
        print(f"  showcase {hanzi}: {y.size / SR:.2f}s -> {name}", flush=True)

    # ---- order: deterministic shuffle (crc32 seed), fingerprint ----------
    seed = zlib.crc32(b"B3C2")
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        t["t"] = i + 1
        fp = os.path.join(OUT, t["stim"])
        if not os.path.exists(fp):
            raise SystemExit(f"missing {fp}")

    # fingerprint: trial order AND rendered-audio content — a re-render
    # with different timings MUST produce a different build_id (v1 scored
    # answers must not be scorable against v2 keys)
    content_hash = hashlib.sha256()
    for t in seq:
        with open(os.path.join(OUT, t["stim"]), "rb") as f:
            content_hash.update(f.read())
    build_id = hashlib.sha256(
        ("B3C2|" + "|".join(t["stim"] + f":{t['t']}" for t in seq) + "|"
         + content_hash.hexdigest()).encode()).hexdigest()[:12]

    # practice: first occurrence of one unaspirated + one aspirated target
    practice, seen = [], set()
    for jp, _tgt in TARGETS:
        key = " unaspirated" if jp[0] in "bdg" else " aspirated"
        if key not in seen:
            seen.add(key)
            practice.append({"stim": f"stim/B3C2_{jp}.wav", "truth": jp})
        if len(practice) >= 2:
            break

    keys = {
        "protocol": "B3c-2 — B3c instrument on the nasal-branch sentence "
                    "stack (fill-in + naturalness)",
        "build_id": build_id, "seed": int(seed), "mode": "pretest",
        "set": "B3C2", "kind": "B3c-2",
        "base_f0": BASE_F0,
        "stack": {"nasal_branch": True, "coarticulation_blending": True,
                  "tone_contours": True,
                  "burst_bands": "HEAD compromise per-place bands"},
        "ab_reference": "b3_carrier (B3c): 0.167 exact / 5.0 naturalness / "
                        "labial collapse",
        "convention": CONVENTION,
        "practice": practice, "practice_soft_floor": 0.70,
        "targets": [{"jyutping": jp} for jp, _ in TARGETS],
        "showcase": showcase_files,
        "limitation": "nasal profile = A4 static approximation (not "
                      "certified); tone registers approximated; sentence "
                      "set is 我听到 + target as in B3c",
        "orders": [{"t": t["t"], "truth": t["truth"], "stim": t["stim"]}
                   for t in seq],
    }
    json.dump(keys, open(os.path.join(OUT, "keys.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)

    # ---- sheet --------------------------------------------------------
    payload = [{"t": t["t"], "s": t["stim"]} for t in seq]
    practice_html = "".join(
        "<div class='t'><b>练习 " + str(i + 1) + "</b><br>"
        "<audio controls preload='none' src='" + p["stim"] + "'></audio>"
        "<button onclick=\"document.getElementById('pa" + str(i) +
        "').textContent='答案: " + p["truth"] + "'\">显示答案</button>"
        "<span class='hint' id='pa" + str(i) + "'></span></div>"
        for i, p in enumerate(practice))
    showcase_html = "".join(
        "<div class='t'><b>" + s["hanzi"] + "</b> <span class='hint'>"
        + str(s["duration_s"]) + "s</span><br>"
        "<audio controls preload='none' src='" + s["file"] + "'></audio>"
        "</div>" for s in showcase_files)

    js = (
        "const BUILD=" + json.dumps(build_id) + ";"
        "const T=" + json.dumps(payload) + ";"
        "function ex(){var lid=document.getElementById('lid').value||null;"
        "var o={};T.forEach(function(t){"
        "o[t.t]={answer:(document.getElementById('f'+t.t).value||null),"
        "naturalness:Number(document.getElementById('n'+t.t).value)};});"
        "var b=new Blob([JSON.stringify({listener:lid,build:BUILD,"
        "trials:o},null,1)],{type:'application/json'});"
        "var a=document.createElement('a');"
        "a.href=URL.createObjectURL(b);"
        "a.download='B3C2_answers.json';a.click();"
        "document.getElementById('o').textContent='exported';}")

    css = ("<style>body{font:15px/1.6 system-ui;max-width:840px;"
           "margin:2em auto;padding:0 1em}audio{width:100%;margin:4px 0}"
           ".t{border-top:1px solid #ddd;padding:14px 0}"
           ".hint{color:#666;font-size:13px}button{padding:6px 14px;"
           "font-size:14px}.conv{background:#f4f4f4;padding:10px;"
           "border-radius:6px}input[type=text]{padding:4px 8px;"
           "font-size:15px}input[type=range]{width:200px}</style>")

    rows_js = (
        "var q=document.getElementById('q');"
        "T.forEach(function(t){"
        "var d=document.createElement('div');d.className='t';"
        "var b=document.createElement('b');b.textContent='#'+t.t;"
        "d.appendChild(b);"
        "var au=document.createElement('audio');au.controls=true;"
        "au.preload='none';au.src=t.s;d.appendChild(au);"
        "var fl=document.createElement('div');"
        "fl.appendChild(document.createTextNode('填空：我听到 '));"
        "var inp=document.createElement('input');inp.type='text';"
        "inp.id='f'+t.t;inp.size=8;inp.placeholder='听到的音节';"
        "fl.appendChild(inp);d.appendChild(fl);"
        "var na=document.createElement('div');"
        "na.appendChild(document.createTextNode('自然度 1-7：'));"
        "var rg=document.createElement('input');rg.type='range';"
        "rg.min=1;rg.max=7;rg.value=4;rg.id='n'+t.t;"
        "var sp=document.createElement('span');sp.id='nv'+t.t;"
        "sp.textContent='4';"
        "rg.oninput=function(){sp.textContent=rg.value;};"
        "na.appendChild(rg);na.appendChild(sp);d.appendChild(na);"
        "q.appendChild(d);});")

    html_parts = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>B3c-2 — 载体句（鼻支整句栈）</title>", css,
        "<h1>B3c-2 — 载体句听辨（鼻支 + 连读 + 声调）</h1>",
        "<p class='conv'><b>说明：</b>" + CONVENTION + "</p>",
        "<p class='hint'>构建指纹 " + build_id + " · 被试编号："
        "<input type='text' id='lid' size='10' placeholder='必填'>"
        "（导出时会随答案一起保存）</p>",
        "<h2>练习（2 题，可看答案；正式块无反馈）</h2>", practice_html,
        "<h2>正式（12 题）</h2>", "<div id='q'></div>",
        "<p><button onclick='ex()'>导出答案 JSON</button></p>",
        "<pre id='o'></pre>",
        "<h2>附加：展示句（不计分，自由听）</h2>",
        "<p class='hint'>以下句子展示了新渲染栈的鼻音声母/韵尾与声调："
        "你会听到完整的多音节句子。</p>", showcase_html,
        "<script>", js, rows_js, "</script>",
    ]
    html = "\n".join(html_parts)
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    tf = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                     encoding="utf-8")
    tf.write(script)
    tf.close()
    rc = subprocess.run(["node", "--check", tf.name], capture_output=True,
                        text=True, timeout=30)
    if rc.returncode != 0:
        os.unlink(tf.name)
        raise SystemExit("JS syntax error: " + (rc.stderr or "")[:400])
    # mini-DOM render check (B3 lesson): the script must actually render
    # the 12 formal rows into #q under a stub document — catches TDZ /
    # runtime errors that --check cannot see.
    dom_prelude = (
        "function mkEl(){return {children:[],style:{},value:'',"
        "textContent:'',className:'',type:'',min:0,max:0,id:'',size:0,"
        "placeholder:'',controls:false,preload:'',src:'',"
        "appendChild:function(c){this.children.push(c);},"
        "addEventListener:function(){}};}"
        "const registry={};"
        "const document={createElement:function(){return mkEl();},"
        "createTextNode:function(s){var e=mkEl();e.textContent=s;return e;},"
        "getElementById:function(id){if(!registry[id]){registry[id]=mkEl();"
        "registry[id].id=id;}return registry[id];}};")
    dom_test = dom_prelude + script + (
        "\nif(!document.getElementById('q').children.length)"
        "throw new Error('formal rows not rendered');"
        "if(document.getElementById('q').children.length!=="
        + str(len(payload)) + ")throw new Error('wrong row count');")
    tf2 = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                      encoding="utf-8")
    tf2.write(dom_test)
    tf2.close()
    rc2 = subprocess.run(["node", tf2.name], capture_output=True,
                         text=True, timeout=30)
    os.unlink(tf2.name)
    if rc2.returncode != 0:
        raise SystemExit("DOM render check FAILED: "
                         + (rc2.stderr or "")[:400])
    open(os.path.join(OUT, "sheet.html"), "w", encoding="utf-8").write(html)

    open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8").write(
        "B3c-2 — nasal-branch sentence stack (A/B vs b3_carrier B3c)\n"
        "12 scored trials + 3 showcase sentences; listener id captured\n"
        "Serve: the 8765 server root is stop_acc_v02; a junction\n"
        "  stop_acc_v02/b3c2 -> ../b3c2 exposes this set the same way\n"
        "  b3_carrier is exposed.\n")

    print(f"B3C2: trials={len(seq)} build_id={build_id}")
    print("sheet ->", os.path.join(OUT, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
