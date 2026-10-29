# -*- coding: utf-8 -*-
"""build_posture_control: disentangle the two changes that happened between the
0.917 aspiration run and the 0.700 runs — (a) posture multiplier 0.55→0.35 and
(b) per-token burst re-calibration to PolyU values.

Measured fact that forced this: VOT is IDENTICAL at both postures
(unaspirated 23.9 ms / aspirated 63.8 ms) and the aspiration-window
harmonic-to-noise ratio is unchanged. So the acoustic aspiration cue never
degraded — the percept regression must come from something else, and the burst
re-calibration is the only other variable.

Design (24 trials, 2AFC aspiration, frozen instrument M1-M6):
  --posture 0.55   posture reverted, NEW burst bands  -> isolates the burst
  --posture 0.35   current configuration (control)

Run:
  python -X utf8 build_posture_control.py --posture 0.55 --tag B1p55
Out:  stop_acc_v02/<tag>/{sheet.html,keys.json,stim/*}
"""
from __future__ import annotations

import argparse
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

ROOT = os.path.join(BASE, "stop_acc_v02")
SR = 44100
CONVENTION = ("baa1 / daa1 / gaa1 = 不送气；paa1 / taa1 / kaa1 = 送气。"
              "送气音在释放后有一段送气噪声，声带振动更晚开始。")
PAIRS = [("baa1", "paa1"), ("daa1", "taa1"), ("gaa1", "kaa1")]
# registry token per jyutping
TOK = {"baa1": ("p", "labial", False), "paa1": ("pʰ", "labial", True),
       "daa1": ("t", "alveolar", False), "taa1": ("tʰ", "alveolar", True),
       "gaa1": ("k", "velar", False), "kaa1": ("kʰ", "velar", True)}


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


CSS = ("<style>body{font:15px/1.6 system-ui;max-width:840px;margin:2em auto;"
       "padding:0 1em}audio{width:100%;margin:4px 0}"
       "label{display:inline-block;margin:4px 12px 4px 0}"
       ".t{border-top:1px solid #ddd;padding:14px 0}"
       "button{padding:6px 14px;font-size:14px}"
       ".hint{color:#666;font-size:13px}.conv{background:#f4f4f4;padding:10px;"
       "border-radius:6px}</style>")

ROWS = ("T.forEach(function(t){var d=document.createElement('div');"
        "d.className='t';var b=document.createElement('b');"
        "b.textContent='#'+t.t;d.appendChild(b);"
        "var au=document.createElement('audio');au.controls=true;"
        "au.preload='none';au.src=t.s;d.appendChild(au);"
        "var w=document.createElement('div');"
        "t.options.forEach(function(o){var lb=document.createElement('label');"
        "var r=document.createElement('input');r.type='radio';r.name='n'+t.t;"
        "r.value=o;lb.appendChild(r);"
        "lb.appendChild(document.createTextNode(o));w.appendChild(lb);});"
        "d.appendChild(w);q.appendChild(d);});")

COLLECT = ("var rs=document.getElementsByName('n'+t.t),val=null;"
           "for(var i=0;i<rs.length;i++){if(rs[i].checked){val=rs[i].value;"
           "break;}}o[t.t]={answer:val};")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--posture", type=float, default=0.55)
    ap.add_argument("--tag", required=True)
    args = ap.parse_args()

    out = os.path.join(ROOT, args.tag)
    stim = os.path.join(out, "stim")
    os.makedirs(stim, exist_ok=True)

    # render with the requested posture multiplier: load a patched copy of the
    # renderer module (the posture dict is a module-local constant)
    import io as _io
    src = _io.open(os.path.join(BASE, "render_audition_runtime.py"),
                   encoding="utf-8").read()
    import re
    current = re.findall(r'"mult": ([0-9.]+)', src)
    patched = re.sub(r'"mult": [0-9.]+', f'"mult": {args.posture}', src)
    tmp_mod = os.path.join(BASE, f"_tmp_rar_{args.tag}.py")
    _io.open(tmp_mod, "w", encoding="utf-8").write(patched)
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"_rar_{args.tag}", tmp_mod)
    rar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rar)
    os.remove(tmp_mod)

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    from phoneme_component import component_from_pcf1, P13IdentityContract
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    seed = zlib.crc32(args.tag.encode())
    rng = np.random.default_rng(seed)
    trials = []
    for pair in PAIRS:
        for jp in pair:
            tok, place, asp = TOK[jp]
            traj = rar.build_cv_trajectory(
                {"id": tok, "class": "stop", "place": place, "aspirated": asp},
                a44, f0=385.0, place_posture=True)
            y, _b, _s = rar.render_traj(traj, f0_regime="385")
            y = np.asarray(y, dtype=np.float64)
            for rep in range(4):
                name = f"{args.tag}_{jp}_{rep}.wav"
                write_wav(os.path.join(stim, name), y)
                opts = list(pair)
                rng.shuffle(opts)
                trials.append({"stim": "stim/" + name, "truth": jp,
                               "options": opts, "task": "2AFC-aspiration"})

    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        if not os.path.exists(os.path.join(out, t["stim"])):
            raise SystemExit(f"missing {t['stim']}")
        t["t"] = i + 1

    build_id = hashlib.sha256(
        (args.tag + "|" + str(args.posture) + "|" +
         "|".join(t["stim"] + ":" + t["truth"] + ":" + ",".join(t["options"])
                  for t in seq)).encode()).hexdigest()[:12]

    practice = []
    seen = set()
    for t in seq:
        if t["truth"] not in seen:
            seen.add(t["truth"])
            practice.append({"stim": t["stim"], "truth": t["truth"]})
        if len(practice) >= 2:
            break

    keys = {"build_id": build_id, "seed": int(seed), "mode": "pretest",
            "set": args.tag, "kind": "B1", "posture_mult": args.posture,
            "per_cell_reps": 4, "convention": CONVENTION,
            "practice": practice, "practice_soft_floor": 0.70,
            "orders": [{"t": t["t"], "truth": t["truth"],
                        "options": t["options"], "task": t["task"],
                        "stim": t["stim"]} for t in seq]}
    json.dump(keys, open(os.path.join(out, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    payload = [{"t": t["t"], "s": t["stim"], "options": t["options"],
                "task": t["task"]} for t in seq]
    practice_html = "".join(
        "<div class='t'><b>练习 " + str(i + 1) + "</b><br>"
        "<audio controls preload='none' src='" + p["stim"] + "'></audio>"
        "<button onclick=\"document.getElementById('pa" + str(i) +
        "').textContent='答案: " + p["truth"] + "'\">显示答案</button>"
        "<span class='hint' id='pa" + str(i) + "'></span></div>"
        for i, p in enumerate(practice))
    js = ("const BUILD=" + json.dumps(build_id) + ";"
          "const T=" + json.dumps(payload, ensure_ascii=False) + ";"
          "var q=document.getElementById('q');" + ROWS +
          "function ex(){var o={};T.forEach(function(t){" + COLLECT +
          "});var b=new Blob([JSON.stringify({build:BUILD,trials:o},null,1)],"
          "{type:'application/json'});var a=document.createElement('a');"
          "a.href=URL.createObjectURL(b);"
          "a.download=" + json.dumps(args.tag + "_answers.json") + ";"
          "a.click();document.getElementById('o').textContent='exported';}")
    parts = ["<!doctype html><meta charset='utf-8'>",
             f"<title>{args.tag}</title>", CSS,
             f"<h1>{args.tag} — 送气辨识（posture {args.posture}）</h1>",
             f"<p class='hint'>构建指纹 {build_id} · posture {args.posture} · "
             f"seed {seed}</p>",
             "<p class='conv'><b>记法约定：</b>" + CONVENTION + "</p>",
             "<h2>练习（2 题，可看答案；正式块无反馈）</h2>", practice_html,
             f"<h2>正式（{len(seq)} 题）</h2>", "<div id='q'></div>",
             "<p><button onclick='ex()'>导出答案 JSON</button></p>",
             "<pre id='o'></pre>", "<script>", js, "</script>"]
    html = chr(10).join(parts)

    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    tf = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                     encoding="utf-8")
    tf.write(script)
    tf.close()
    rc = subprocess.run(["node", "--check", tf.name], capture_output=True,
                        text=True, timeout=30)
    os.unlink(tf.name)
    if rc.returncode != 0:
        raise SystemExit("JS syntax error: " + (rc.stderr or "")[:400])
    open(os.path.join(out, "sheet.html"), "w", encoding="utf-8").write(html)

    print(f"{args.tag}: posture={args.posture} trials={len(seq)} "
          f"build_id={build_id}")
    print("sheet ->", os.path.join(out, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
