#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HEAD-vs-frozen plosive deployment A/B adjudication package (blind, position-balanced).

Builds stop_acc_v02/ABdeploy/: 6 CV tokens x 5 reps paired trials.
  FROZEN arm (F): byte-stable stimuli copied from the frozen dual-0.700 build
                  stop_acc_v02/B1f/stim (build 25e4d49fd3c9, posture 0.35 +
                  per-token PolyU bands, pre-B3T-round-2 stack).
  HEAD arm   (H): rendered NOW by the HEAD render path (render_audition_runtime
                  at 86bfb7b = compromise bands + anti-alias resample + LF skew
                  + envelope fixes), same tokens, f0 385, place_posture=True,
                  burst_gain 0 dB (the frozen level-sweep optimum).
Known asymmetry, recorded in keys: render_traj is deterministic, so the HEAD arm
has ONE render per token while the frozen arm varies over its base renders.

Blind: which arm is 甲/乙 is randomized per trial (position-balanced 15/15) and
recorded only in keys.json; the scorer decodes. No naturalness slider (SD-0
lesson) — forced 3-way choice per trial + one overall preference + free text.
Listener id + timestamp captured in every export (registered metadata gap).

Deployment adjudication is the registered vehicle for the plosive deployment
decision; scoring requires the registered scorer score_stop_adjudication_ab.py.
Run: python -X utf8 build_stop_adjudication_ab.py
"""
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

ROOT = os.path.join(BASE, "stop_acc_v02")
SET = "ABdeploy"
FROZEN_SET = "B1f"
FROZEN_BUILD = "25e4d49fd3c9"
F0 = 385.0
REPS = 5

STOPS = [("p", "baa1", "labial", False, "爸"),
         ("pʰ", "paa1", "labial", True, "爬"),
         ("t", "daa1", "alveolar", False, "打"),
         ("tʰ", "taa1", "alveolar", True, "他"),
         ("k", "gaa1", "velar", False, "家"),
         ("kʰ", "kaa1", "velar", True, "卡")]

CSS = ("<style>body{font:15px/1.6 system-ui;max-width:860px;margin:2em auto;"
       "padding:0 1em}audio{width:100%;margin:4px 0}"
       "label{display:inline-block;margin:4px 12px 4px 0}"
       ".t{border-top:1px solid #ddd;padding:14px 0}"
       ".pair{display:flex;gap:18px}.pair>div{flex:1}"
       "button{padding:6px 14px;font-size:14px}"
       ".hint{color:#666;font-size:13px;margin-left:10px}"
       ".conv{background:#f4f4f4;padding:10px;border-radius:6px}</style>")


def write_wav(path, y, sr=44100):
    y = np.asarray(y, dtype=np.float64)
    pk = np.abs(y).max()
    if pk > 1e-9:
        y = y / pk * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def wav_fingerprint(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    out = os.path.join(ROOT, SET)
    stim = os.path.join(out, "stim")
    os.makedirs(stim, exist_ok=True)

    # ---- HEAD arm: render now with the HEAD render path ---------------------
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44_a = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    head_files, head_pcm = [], []
    for tok, lab, place, asp, _ch in STOPS:
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place, "aspirated": asp},
            a44_a, f0=F0, place_posture=True)
        y, _buf, _st = rar.render_traj(traj, f0_regime="385")
        dst = os.path.join(stim, f"H_{lab}.wav")
        write_wav(dst, y)
        head_files.append(f"stim/H_{lab}.wav")
        with open(dst, "rb") as f:
            head_pcm.append(f.read())
        print(f"HEAD arm rendered: H_{lab}.wav")

    head_build = hashlib.sha256(
        (SET + "|HEAD|f0=" + str(F0) + "|place_posture=True|burst_gain_db=0|"
         + "|".join(head_files)).encode("utf-8")
        + b"".join(head_pcm)).hexdigest()[:12]

    # ---- FROZEN arm: copy byte-stable stimuli from the frozen build ---------
    frozen_files, frozen_fp = {}, {}
    for tok, lab, _place, _asp, _ch in STOPS:
        for r in range(REPS):
            src = os.path.join(ROOT, FROZEN_SET, "stim", f"{FROZEN_SET}_{lab}_{r}.wav")
            if not os.path.exists(src):
                raise SystemExit(f"missing frozen asset {src}")
            dst = os.path.join(stim, f"F_{lab}_{r}.wav")
            with open(src, "rb") as a, open(dst, "wb") as b:
                b.write(a.read())
            rel = f"stim/F_{tok}_{r}.wav"
            frozen_files[rel] = src.replace("\\", "/")
            frozen_fp[rel] = wav_fingerprint(dst)

    # ---- paired, blind, position-balanced trials ----------------------------
    seed = zlib.crc32(SET.encode("utf-8"))
    rng = np.random.default_rng(seed)
    trials = []
    for tok, lab, _place, _asp, ch in STOPS:
        for r in range(REPS):
            trials.append({"tok": lab, "char": ch, "rep": r,
                           "frozen": f"stim/F_{lab}_{r}.wav",
                           "head": f"stim/H_{lab}.wav"})
    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    # position balance: first half 甲=frozen, second half 甲=head, then shuffle
    half = len(seq) // 2
    for i, t in enumerate(seq):
        t["jia_is"] = "frozen" if i < half else "head"
    rng.shuffle(seq)
    for i, t in enumerate(seq):
        t["t"] = i + 1

    build_id = hashlib.sha256(
        (SET + "|" + str(seed) + "|" + FROZEN_BUILD + "|" + head_build + "|"
         + "|".join(f"{t['t']}:{t['jia_is']}:{t['frozen']}:{t['head']}"
                    for t in seq)).encode("utf-8")).hexdigest()[:12]

    practice = [
        {"a": "stim/F_baa1_0.wav", "b": "stim/H_baa1.wav", "tok": "baa1",
         "char": "爸"},
        {"a": "stim/H_taa1.wav", "b": "stim/F_taa1_0.wav", "tok": "taa1",
         "char": "他"},
    ]

    keys = {
        "build_id": build_id,
        "seed": int(seed),
        "set": SET,
        "instrument": "HEAD-vs-frozen plosive deployment A/B adjudication (blind, position-balanced)",
        "frozen_arm": {
            "build_id": FROZEN_BUILD,
            "source_set": FROZEN_SET,
            "source_files": frozen_files,
            "sha256_16": frozen_fp,
            "stack": "posture 0.35 + per-token PolyU bands (pre-B3T-round-2 stack)",
        },
        "head_arm": {
            "build_id": head_build,
            "rendered_at_HEAD": "86bfb7b",
            "files": head_files,
            "stack": "compromise bands (2026-10-27) + AA resample + LF skew + envelope fixes",
            "asymmetry_note": ("render_traj is deterministic, so the HEAD arm has ONE render "
                                "per token while the frozen arm varies over its base renders; "
                                "token-level conclusions pool reps"),
        },
        "decision_frame": {
            "adjudication_question": ("deploy frozen dual-0.700 builds (25e4d49fd3c9/0ccf1d105c84) "
                                       "vs deploy HEAD stack vs re-register bands and re-tune"),
            "deployment_hold": ("HELD until this adjudication is scored through "
                                 "score_stop_adjudication_ab.py and the A8/L1 stale-vs-genuine "
                                 "decomposition (analyze_a8_stale_vs_genuine_out.json) is registered"),
            "reading_rule": ("per-token arm preference + 无法分辨 rate; no acceptance threshold — "
                              "this is a deployment adjudication, not an L3 gate"),
        },
        "practice": practice,
        "trials": [{"t": t["t"], "tok": t["tok"], "char": t["char"], "rep": t["rep"],
                    "jia_is": t["jia_is"], "jia": t[t["jia_is"]],
                    "yi": t["head" if t["jia_is"] == "frozen" else "frozen"]}
                   for t in seq],
    }
    json.dump(keys, open(os.path.join(out, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    payload = [{"t": t["t"], "a": t[t["jia_is"]],
                "b": t["head" if t["jia_is"] == "frozen" else "frozen"],
                "char": t["char"]} for t in seq]

    def practice_row(i, p):
        return ("<div class='t'><b>练习 " + str(i + 1) + "</b>（熟悉界面，无对错）<br>"
                "<div class='pair'>"
                "<div>甲<audio controls preload='none' src='" + p["a"] + "'></audio></div>"
                "<div>乙<audio controls preload='none' src='" + p["b"] + "'></audio></div>"
                "</div><span class='hint'>目标字：" + p["char"] + " — 两边各放一次，"
                "选更像目标字的一边；完全分不出就选「无法分辨」。</span></div>")

    practice_html = "".join(practice_row(i, p) for i, p in enumerate(practice))

    rows_js = (
        "T.forEach(function(t){"
        "var d=document.createElement('div');d.className='t';"
        "var b=document.createElement('b');b.textContent='#'+t.t+' 目标字「'+t.char+'」';"
        "d.appendChild(b);"
        "var pr=document.createElement('div');pr.className='pair';"
        "['a','b'].forEach(function(side){"
        "var w=document.createElement('div');"
        "var lab=document.createElement('b');lab.textContent=(side==='a'?'甲':'乙');"
        "w.appendChild(lab);"
        "var au=document.createElement('audio');au.controls=true;au.preload='none';"
        "au.src=t[side];w.appendChild(au);pr.appendChild(w);});"
        "d.appendChild(pr);"
        "var wrap=document.createElement('div');"
        "[['甲更像「'+t.char+'」','甲'],['乙更像「'+t.char+'」','乙'],"
        "['无法分辨','无法分辨']].forEach(function(o){"
        "var lb=document.createElement('label');"
        "var r=document.createElement('input');r.type='radio';"
        "r.name='n'+t.t;r.value=o[1];"
        "lb.appendChild(r);lb.appendChild(document.createTextNode(o[0]));"
        "wrap.appendChild(lb);});"
        "d.appendChild(wrap);q.appendChild(d);});")

    collect_js = (
        # ERRATUM 2026-10-31: build 3a1603a3ec6c emitted ex() WITHOUT `var o={}`,
        # so `o` resolved to the <pre id='o'> element (named element access) and
        # overall/listener_id/exported_at were exported nested under trials.
        # Fixed here (var o declared; meta also exported at top level). The
        # scorer decodes both schemas; the completed 001 adjudication was scored
        # under the original nested schema (see ABdeploy_score_out.json).
        "var o={};"
        "T.forEach(function(t){"
        "var rs=document.getElementsByName('n'+t.t),val=null;"
        "for(var i=0;i<rs.length;i++){if(rs[i].checked){val=rs[i].value;break;}}"
        "o[t.t]={choice:val};});"
        "o.overall={choice:(function(){var rs=document.getElementsByName('overall'),v=null;"
        "for(var i=0;i<rs.length;i++){if(rs[i].checked){v=rs[i].value;break;}}return v;})(),"
        "comment:(document.getElementById('comment').value||null)};"
        "o.listener_id=(document.getElementById('lid').value||null);"
        "o.exported_at=new Date().toISOString();")

    js = ("const BUILD=" + json.dumps(build_id) + ";"
          "const FROZEN=" + json.dumps(FROZEN_BUILD) + ";"
          "const HEADARM=" + json.dumps(head_build) + ";"
          "const T=" + json.dumps(payload, ensure_ascii=False) + ";"
          "var q=document.getElementById('q');"
          + rows_js +
          "function ex(){" + collect_js +
          "var b=new Blob([JSON.stringify({build:BUILD,frozen:FROZEN,head:HEADARM,"
          "trials:o,overall:o.overall,listener_id:o.listener_id,"
          "exported_at:o.exported_at},null,1)],{type:'application/json'});"
          "var a=document.createElement('a');a.href=URL.createObjectURL(b);"
          "a.download=" + json.dumps(SET + "_answers.json") + ";"
          "a.click();document.getElementById('o').textContent='exported';}")

    parts = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>" + SET + "</title>",
        CSS,
        "<h1>" + SET + " — 塞音部署裁定 A/B（冻结版 vs HEAD 版，盲听）</h1>",
        "<p class='hint'>构建指纹 " + build_id + " · 冻结臂 " + FROZEN_BUILD
        + " · HEAD 臂 " + head_build + " — 导出答案携带同一指纹。</p>",
        "<p class='conv'><b>任务：</b>每题两个版本（甲/乙）各放一次，都是同一个目标字的合成音节。"
        "请选<b>更像目标字</b>的一边；确实分不出就选「无法分辨」。两侧顺序每题随机。"
        "本表为部署裁定用，不计对错、无自然度打分。共 " + str(len(seq)) + " 题 + 2 练习。</p>",
        "<h2>练习（2 题，熟悉界面）</h2>",
        practice_html,
        "<h2>正式（" + str(len(seq)) + " 题）</h2>",
        "<div id='q'></div>",
        "<div class='t'><b>总评</b><br>"
        "<label><input type='radio' name='overall' value='甲'>甲整体更可部署</label>"
        "<label><input type='radio' name='overall' value='乙'>乙整体更可部署</label>"
        "<label><input type='radio' name='overall' value='无法分辨'>整体无法分辨</label><br>"
        "评语（可选）：<input id='comment' size='60'></div>",
        "<div class='t'><b>听者编号</b>（必填）：<input id='lid' size='8'> "
        "<span class='hint'>导出会自动携带时间戳；缺听者编号的导出将被评分器拒绝。</span></div>",
        "<p><button onclick='ex()'>导出答案 JSON</button></p>",
        "<pre id='o'></pre>",
        "<script>", js, "</script>",
    ]
    html = chr(10).join(parts)

    # ---- emitted-JS guards (same harness as the formal builder) -------------
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    tmp = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                      encoding="utf-8")
    tmp.write(script)
    tmp.close()
    rc1 = subprocess.run(["node", "--check", tmp.name],
                         capture_output=True, text=True, timeout=30)
    if rc1.returncode != 0:
        os.unlink(tmp.name)
        raise SystemExit("EMITTED JS SYNTAX ERROR: " + (rc1.stderr or "")[:600])
    node_src = (
        "const fs=require('fs');"
        "const js=fs.readFileSync(process.argv[1],'utf8');"
        "const want=Number(process.argv[2]);let n=0;"
        "const el=function(){return {appendChild:function(){},style:{},"
        "className:'',textContent:'',innerHTML:'',value:'4',checked:false};};"
        "const __q={appendChild:function(){n++;}};"
        "const document={createElement:el,createTextNode:function(){return {};},"
        "getElementsByName:function(){return [];},"
        "getElementById:function(i){return i==='q'?__q:null;}};"
        "eval(js);"
        "if(n!==want){console.error('rows '+n+' != trials '+want);"
        "process.exit(1);}")
    rc2 = subprocess.run(["node", "-e", node_src, tmp.name, str(len(seq))],
                         capture_output=True, text=True, timeout=30)
    os.unlink(tmp.name)
    if rc2.returncode != 0:
        raise SystemExit("EMITTED JS RENDER FAILURE: " + (rc2.stderr or "")[:600])

    open(os.path.join(out, "sheet.html"), "w", encoding="utf-8").write(html)
    print(f"{SET}: trials={len(seq)} reps={REPS} practice=2 seed={seed}")
    print(f"build_id={build_id} | frozen={FROZEN_BUILD} | head_arm={head_build}"
          f" | JS syntax OK | JS render OK ({len(seq)} rows)")
    print("sheet ->", os.path.join(out, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
