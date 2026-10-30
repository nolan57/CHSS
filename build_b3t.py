# -*- coding: utf-8 -*-
"""build_b3t: B3-Template listening set — sentences rendered on the
template-driven stack (principal ruling 2026-10-30: 不要尝试凭想象去提高
句子的听感，而必须以某个样本作为模板).

The two corpus sentences fully renderable with certified finals:
  你係邊個  nei5 hai6 bin1 go3   (n- onset, h, b+i+n coda, g)
  你喺邊度  nei5 hai2 bin1 dou6  (same classes, ou)

Sheet design: PAIRED — the native clip plays first, then OUR render; the
listener fills in what they heard in OUR render and rates it 1-7. The real
clip is the audible reference (the template), not a trial.

Run:  python -X utf8 build_b3t.py
Out:  b3t/{sheet.html, keys.json, stim/*.wav}
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import wave
import zlib

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "b3t")
STIM = os.path.join(OUT, "stim")
SR = 44100

from render_sentence_runtime import build_sentence, render_sentence

SENTENCES = [
    ("nei5hai6bin1go3", "你係邊個",
     [{"onset": "n", "final": "ei"},
      {"onset": "h", "final": "ai"},
      {"onset": "b", "final": "i", "coda": "n"},
      {"onset": "g", "final": "o"}]),
    ("nei5hai2bin1dou6", "你喺邊度",
     [{"onset": "n", "final": "ei"},
      {"onset": "h", "final": "ai"},
      {"onset": "b", "final": "i", "coda": "n"},
      {"onset": "g", "final": "ou"}]),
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
    templates = json.load(open(os.path.join(BASE, "sentence_templates.json"),
                               encoding="utf-8"))
    audio_dir = os.path.join(BASE, "data_pipeline", "polyu_daily", "audio")

    trials, ref_files = [], []
    for slug, hanzi, syls in SENTENCES:
        tmpl = templates[hanzi]
        traj = build_sentence(syls, template=tmpl, sentence_id=f"B3T_{slug}")
        print(f"    transfer comp {traj.meta.get('transfer_compensation_db')} dB")
        y, _b, _s = render_sentence(traj)
        name = f"B3T_{slug}.wav"
        write_wav(os.path.join(STIM, name), y)
        print(f"  {hanzi}: render {y.size / SR:.2f}s "
              f"(template {tmpl['duration_s']:.2f}s)", flush=True)
        # native reference clip alongside
        ref = f"ref_{tmpl['file']}"
        shutil.copyfile(os.path.join(audio_dir, tmpl["file"]),
                        os.path.join(STIM, ref))
        ref_files.append({"slug": slug, "hanzi": hanzi,
                          "render": "stim/" + name, "native": "stim/" + ref,
                          "text": tmpl["text"], "jyutping": tmpl["jyutping"]})
        for rep in range(3):
            trials.append({"stim": "stim/" + name, "truth": slug,
                           "hanzi": hanzi, "rep": rep})

    seed = zlib.crc32(b"B3T")
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        t["t"] = i + 1
        if not os.path.exists(os.path.join(OUT, t["stim"])):
            raise SystemExit(f"missing {t['stim']}")

    content_hash = hashlib.sha256()
    for t in seq:
        content_hash.update(open(os.path.join(OUT, t["stim"]), "rb").read())
    build_id = hashlib.sha256(
        ("B3T|" + "|".join(t["stim"] + f":{t['t']}" for t in seq) + "|"
         + content_hash.hexdigest()).encode()).hexdigest()[:12]

    practice = [{"stim": ref_files[0]["render"], "truth": "nei5hai6bin1go3"}]

    keys = {
        "protocol": "B3-Template — paired native-reference listening on the "
                    "template-driven sentence stack",
        "ruling": "2026-10-30 不要尝试凭想象去提高句子的听感，而必须以某个"
                  "样本作为模板",
        "build_id": build_id, "seed": int(seed), "mode": "pretest",
        "set": "B3T", "kind": "B3-Template",
        "template_source": "polyu_daily native standard-pronunciation clips",
        "sentences": ref_files,
        "convention": ("每题先播母语者原声（参考），再播合成渲染。请填入合成"
                       "渲染里你听到的句子（粤拼或汉字），并给合成渲染 1–7 "
                       "自然度分。"),
        "practice": practice, "practice_soft_floor": 0.70,
        "orders": [{"t": t["t"], "truth": t["truth"], "stim": t["stim"]}
                   for t in seq],
    }
    json.dump(keys, open(os.path.join(OUT, "keys.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)

    payload = [{"t": t["t"], "s": t["stim"], "truth": t["truth"]}
               for t in seq]
    ref_map = {r["slug"]: r for r in ref_files}
    ref_js = json.dumps({r["slug"]: {"native": r["native"],
                                     "hanzi": r["hanzi"]} for r in ref_files},
                        ensure_ascii=False)

    css = ("<style>body{font:15px/1.6 system-ui;max-width:840px;"
           "margin:2em auto;padding:0 1em}audio{width:100%;margin:4px 0}"
           ".t{border-top:1px solid #ddd;padding:14px 0}"
           ".hint{color:#666;font-size:13px}button{padding:6px 14px;"
           "font-size:14px}.conv{background:#f4f4f4;padding:10px;"
           "border-radius:6px}input[type=text]{padding:4px 8px;"
           "font-size:15px}input[type=range]{width:200px}"
           ".ref{background:#eef7ee;padding:8px;border-radius:6px;"
           "margin:6px 0}</style>")

    rows_js = (
        "var REF=" + ref_js + ";"
        "var q=document.getElementById('q');"
        "T.forEach(function(t){"
        "var d=document.createElement('div');d.className='t';"
        "var b=document.createElement('b');b.textContent='#'+t.t;"
        "d.appendChild(b);"
        "var rd=document.createElement('div');rd.className='ref';"
        "rd.appendChild(document.createTextNode('母语者原声（参考）: '"
        "+REF[t.truth].hanzi));"
        "var ra=document.createElement('audio');ra.controls=true;"
        "ra.preload='none';ra.src=REF[t.truth].native;rd.appendChild(ra);"
        "d.appendChild(rd);"
        "d.appendChild(document.createTextNode('合成渲染（请评价这个）：'));"
        "var au=document.createElement('audio');au.controls=true;"
        "au.preload='none';au.src=t.s;d.appendChild(au);"
        "var fl=document.createElement('div');"
        "fl.appendChild(document.createTextNode('听到：'));"
        "var inp=document.createElement('input');inp.type='text';"
        "inp.id='f'+t.t;inp.size=16;inp.placeholder='粤拼或汉字';"
        "fl.appendChild(inp);d.appendChild(fl);"
        "var na=document.createElement('div');"
        "na.appendChild(document.createTextNode('合成渲染自然度 1-7：'));"
        "var rg=document.createElement('input');rg.type='range';"
        "rg.min=1;rg.max=7;rg.value=4;rg.id='n'+t.t;"
        "var sp=document.createElement('span');sp.id='nv'+t.t;"
        "sp.textContent='4';"
        "rg.oninput=function(){sp.textContent=rg.value;};"
        "na.appendChild(rg);na.appendChild(sp);d.appendChild(na);"
        "q.appendChild(d);});")

    js = (
        "const BUILD=" + json.dumps(build_id) + ";"
        "const T=" + json.dumps(payload, ensure_ascii=False) + ";"
        "function ex(){var lid=document.getElementById('lid').value||null;"
        "var o={};T.forEach(function(t){"
        "o[t.t]={answer:(document.getElementById('f'+t.t).value||null),"
        "naturalness:Number(document.getElementById('n'+t.t).value)};});"
        "var b=new Blob([JSON.stringify({listener:lid,build:BUILD,"
        "trials:o},null,1)],{type:'application/json'});"
        "var a=document.createElement('a');"
        "a.href=URL.createObjectURL(b);"
        "a.download='B3T_answers.json';a.click();"
        "document.getElementById('o').textContent='exported';}")

    practice_html = "".join(
        "<div class='t'><b>练习</b>（合成渲染，可看答案）<br>"
        "<audio controls preload='none' src='" + practice[0]["stim"] +
        "'></audio>"
        "<button onclick=\"document.getElementById('pa0').textContent="
        "'答案: 你係邊個 (nei5 hai6 bin1 go3)'\">显示答案</button>"
        "<span class='hint' id='pa0'></span></div>")

    html_parts = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>B3T — 模板驱动整句听测</title>", css,
        "<h1>B3T — 模板驱动整句听测（真实样本对照）</h1>",
        "<p class='conv'><b>说明：</b>" + keys["convention"] + "</p>",
        "<p class='hint'>构建指纹 " + build_id + " · 被试编号："
        "<input type='text' id='lid' size='10' placeholder='必填'></p>",
        "<h2>练习（1 题）</h2>", practice_html,
        "<h2>正式（6 题 = 2 句 × 3 遍）</h2>", "<div id='q'></div>",
        "<p><button onclick='ex()'>导出答案 JSON</button></p>",
        "<pre id='o'></pre>",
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
        "throw new Error('rows not rendered');"
        "if(document.getElementById('q').children.length!=="
        + str(len(payload)) + ")throw new Error('wrong row count');")
    tf2 = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                      encoding="utf-8")
    tf2.write(dom_test)
    tf2.close()
    rc2 = subprocess.run(["node", tf2.name], capture_output=True,
                         text=True, timeout=30)
    os.unlink(tf2.name)
    os.unlink(tf.name)
    if rc2.returncode != 0:
        raise SystemExit("DOM render check FAILED: " + (rc2.stderr or "")[:400])
    open(os.path.join(OUT, "sheet.html"), "w", encoding="utf-8").write(html)

    open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8").write(
        "B3T — template-driven sentence stack (paired with native clips)\n"
        "6 trials (2 sentences x 3 reps), listener id captured\n"
        "Serve: junction stop_acc_v02/b3t -> ../b3t on the 8765 root\n")
    print(f"B3T: trials={len(seq)} build_id={build_id}")
    print("sheet ->", os.path.join(OUT, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
