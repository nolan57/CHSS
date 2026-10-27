# -*- coding: utf-8 -*-
"""build_b3_carrier: implement the carrier sentence 「我听到 + target」 using
CV trajectory sequencing — the minimal path to unlock the L4 naturalness layer.

Approach (registered):
  我 = ŋ + ɔ  →  nasal onset (approximated as a voiced glide with velar
                 constriction, no burst — the closest the waveguide can get
                 without a nasal branch)
  听 = tʰ + ɛ  →  aspirated alveolar stop + open-mid front vowel
  到 = t + ou  →  unaspirated alveolar stop + mid back rounded vowel
  target = stop + a:  (the 6 test stops)

Each syllable is rendered via build_cv_trajectory (certified geometry, M4
posture, impulse burst, aspiration timing). Syllables are concatenated with
30 ms closure gaps (the same pattern that works for the doubled stimuli).

The carrier is APPROXIMATED: ŋ is rendered as a glide (no velar port coupling),
the tone is flat (no Cantonese tone contour). This is stated on the sheet and
in the keys — B3 is a naturalness probe, not an identity acceptance metric.

Run:  python -X utf8 build_b3_carrier.py
Out:  b3_carrier/{sheet.html, keys.json, stim/*.wav}
"""
from __future__ import annotations

import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "b3_carrier")
STIM = os.path.join(OUT, "stim")
SR = 44100
F0 = 385.0

import render_audition_runtime as rar
from phoneme_component import component_from_pcf1, P13IdentityContract

pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                     encoding="utf-8"))

_a44_cache = {}
def a44_of(key):
    if key not in _a44_cache:
        c = component_from_pcf1(pkg["components"][key],
                                identity_contract=P13IdentityContract())
        _a44_cache[key] = np.asarray(c.physical.a44_cm2, dtype=np.float64)
    return _a44_cache[key]

def write_wav(path, y, sr=SR):
    y = np.asarray(y, dtype=np.float64)
    pk = np.abs(y).max() if y.size else 0.0
    if pk > 1e-9:
        y = y / pk * 0.85
    import wave
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())

def render_syl(onset_tok, onset_place, onset_asp, onset_cls,
               final_key, posture=True):
    """One CV syllable via the certified trajectory builder."""
    traj = rar.build_cv_trajectory(
        {"id": onset_tok, "class": onset_cls, "place": onset_place,
         "aspirated": onset_asp},
        a44_of(final_key), f0=F0, place_posture=posture)
    y, _b, _s = rar.render_traj(traj, f0_regime="385")
    return np.asarray(y, dtype=np.float64)

def concat(parts, gap_ms=30.0):
    gap = np.zeros(int(gap_ms / 1000 * SR))
    out = parts[0]
    for nxt in parts[1:]:
        out = np.concatenate([out, gap, nxt])
    return out


def main() -> int:
    os.makedirs(STIM, exist_ok=True)

    # carrier syllables (approximated)
    wo = render_syl("ŋ", "velar", False, "glide", "o")       # 我 ≈ ŋ+ɔ
    teng = render_syl("tʰ", "alveolar", True, "stop", "e")   # 听 ≈ tʰ+ɛ
    dou = render_syl("t", "alveolar", False, "stop", "ou")   # 到 ≈ t+ou

    targets = [("baa1", "p", "labial", False),
               ("paa1", "pʰ", "labial", True),
               ("daa1", "t", "alveolar", False),
               ("taa1", "tʰ", "alveolar", True),
               ("gaa1", "k", "velar", False),
               ("kaa1", "kʰ", "velar", True)]

    for jp, tok, place, asp in targets:
        tgt = render_syl(tok, place, asp, "stop", "a")
        y = concat([wo, teng, dou, tgt])
        name = f"B3c_{jp}.wav"
        path = os.path.join(STIM, name)
        write_wav(path, y)
        dur = len(y) / SR
        print(f"  {jp}: {dur:.2f}s -> {name}")

    # ---- keys ----
    keys = {
        "protocol": "B3 carrier sentence — L4 naturalness probe (v0.2 §1)",
        "carrier": "我听到 (approximated: 我=ŋ+ɔ glide; 听=tʰ+ɛ; 到=t+ou)",
        "limitation": "no -ŋ coda in the certified finals; carrier is "
                      "approximated; tone is flat (no Cantonese contour); "
                      "nasal 我 is approximated as a glide",
        "targets": [{"jyutping": jp, "onset": tok, "place": place,
                     "aspirated": asp} for jp, tok, place, asp in targets],
        "f0_hz": F0,
    }
    json.dump(keys, open(os.path.join(OUT, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # ---- sheet ----
    import math
    target_list = [t[0] for t in targets]
    trials = []
    rng = np.random.default_rng(301)
    for rep in range(2):  # 2 reps × 6 targets = 12 trials
        for jp, tok, place, asp in targets:
            trials.append({"stim": f"stim/B3c_{jp}.wav", "truth": jp,
                           "options": target_list, "task": "fill-in + naturalness",
                           "rep": rep})
    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        t["t"] = i + 1
        fp = os.path.join(OUT, t["stim"])
        if not os.path.exists(fp):
            raise SystemExit(f"missing asset: {fp}")

    json.dump({"trials": seq},
              open(os.path.join(OUT, "order.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    css = ("<style>body{font:15px/1.6 system-ui;max-width:840px;"
           "margin:2em auto;padding:0 1em}"
           "audio{width:100%;margin:4px 0}"
           ".t{border-top:1px solid #ddd;padding:14px 0}"
           ".hint{color:#666;font-size:13px}"
           "button{padding:6px 14px;font-size:14px}"
           ".conv{background:#f4f4f4;padding:10px;border-radius:6px}"
           "input[type=text]{padding:4px 8px;font-size:15px}"
           "input[type=range]{width:200px}</style>")

    js = ("var T=" + json.dumps(seq, ensure_ascii=False) + ";\n"
          "var q=document.getElementById('q');\n"
          "T.forEach(function(t){"
          "var d=document.createElement('div');d.className='t';"
          "var b=document.createElement('b');b.textContent='#'+t.t;d.appendChild(b);"
          "var au=document.createElement('audio');au.controls=true;au.preload='none';"
          "au.src=t.stim;d.appendChild(au);"
          "var fl=document.createElement('div');"
          "fl.appendChild(document.createTextNode('填空：我听到 '));"
          "var inp=document.createElement('input');inp.type='text';"
          "inp.id='f'+t.t;inp.size=8;inp.placeholder='听到的音节';"
          "fl.appendChild(inp);d.appendChild(fl);"
          "var na=document.createElement('div');na.className='nat';"
          "na.appendChild(document.createTextNode('自然度 1-7：'));"
          "var rg=document.createElement('input');rg.type='range';"
          "rg.min=1;rg.max=7;rg.value=4;rg.id='n'+t.t;"
          "var sp=document.createElement('span');sp.id='nv'+t.t;"
          "sp.textContent='4';"
          "rg.oninput=function(){sp.textContent=rg.value;};"
          "na.appendChild(rg);na.appendChild(sp);d.appendChild(na);"
          "q.appendChild(d);});"
          "function ex(){var o={};T.forEach(function(t){"
          "o[t.t]={answer:(document.getElementById('f'+t.t).value||null),"
          "naturalness:Number(document.getElementById('n'+t.t).value)};});"
          "var b=new Blob([JSON.stringify({trials:o},null,1)],"
          "{type:'application/json'});"
          "var a=document.createElement('a');"
          "a.href=URL.createObjectURL(b);"
          "a.download='B3c_answers.json';"
          "a.click();document.getElementById('o').textContent='exported';}")

    html_parts = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>B3c — 载体句自然度探针</title>",
        css,
        "<h1>B3c — 载体句自然度探针</h1>",
        "<p class='conv'><b>说明：</b>每题一个完整句子「我听到 X」，"
        "X 是最后那个音节。句内其余音节为<b>近似合成载体</b>——"
        "可能不像真正的人声。请填入你听到的<b>最后一个音节</b>（粤拼），"
        "然后给<b>整句</b> 1–7 自然度评分。</p>",
        "<p class='hint'>共 " + str(len(seq)) + " 题。"
        "1 = 完全不自然，7 = 完全自然。</p>",
        "<div id='q'></div>",
        "<p><button onclick='ex()'>导出答案 JSON</button></p>",
        "<pre id='o'></pre>",
        "<script>", js, "</script>",
    ]
    open(os.path.join(OUT, "sheet.html"), "w", encoding="utf-8").write(
        "\n".join(html_parts))

    # JS syntax + render check
    script = "\n".join(html_parts).split("<script>", 1)[1].split("</script>", 1)[0]
    import subprocess
    import tempfile
    tf = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                     encoding="utf-8")
    tf.write(script)
    tf.close()
    rc = subprocess.run(["node", "--check", tf.name],
                        capture_output=True, text=True, timeout=30)
    os.unlink(tf.name)
    print(f"JS check: {'PASS' if rc.returncode == 0 else 'FAIL'}")

    open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8").write(
        "B3 carrier sentence — L4 naturalness probe\n"
        "12 trials (6 targets × 2 reps), fill-in + 1-7 naturalness\n"
        "Carrier is APPROXIMATED — this is stated on the sheet\n\n"
        "If the browser blocks local audio, serve over HTTP:\n"
        "  cd b3_carrier && python -m http.server 8766\n")

    print("keys  ->", os.path.join(OUT, "keys.json"))
    print("sheet ->", os.path.join(OUT, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
