# -*- coding: utf-8 -*-
"""build_stop_acceptance_formal: formal-set builder enforcing the methodology
freeze (docs/design/DSS_Stop_Acceptance_Methodology_Freeze_2026-10-26.md).

Six mandatory features on every sheet (M1-M6):
  M1 feedback practice block (>=2 trials with "show answer")
  M2 explicit aspiration convention (or the B3 task statement)
  M3 per-trial RANDOMISED option order, recorded in keys.json
  M4 practice accuracy reported separately (soft floor 0.70, recorded only)
  M5 no feedback in the measured block
  M6 pre-registered thresholds/exclusions (see the freeze file)

Reproducibility contract (added 2026-10-26 after a real defect):
  * the shuffle seed is DETERMINISTIC (crc32 of the set name, or --seed);
    the earlier `hash(name)` form is salted per process, so every rebuild
    reshuffled and silently desynchronised sheets from their keys;
  * a BUILD FINGERPRINT is embedded in the sheet header, in keys.json and in
    the exported answers; score_formal_set.py REFUSES a mismatched build.

Sets: A-asp, A-place, B1, B2 (MCQ), B3 (carrier sentence, L4 probe).

Usage:
  python -X utf8 build_stop_acceptance_formal.py --set B2b --base B2 --reps 3
  python -X utf8 build_stop_acceptance_formal.py --set B3 --base B3 --reps 4
  python -X utf8 build_stop_acceptance_formal.py --set B1f --base B1 --reps 10 --mode formal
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
F0_MAIN, F0_DIAG = 385.0, 220.0
CONVENTION = ("baa1 / daa1 / gaa1 = 不送气；paa1 / taa1 / kaa1 = 送气。"
              "送气音在释放后有一段送气噪声，声带振动更晚开始。")

STOPS = [("p", "baa1", "labial", False), ("pʰ", "paa1", "labial", True),
         ("t", "daa1", "alveolar", False), ("tʰ", "taa1", "alveolar", True),
         ("k", "gaa1", "velar", False), ("kʰ", "kaa1", "velar", True)]
BY_LABEL = {s[1]: s for s in STOPS}
ASP_PAIRS = [("baa1", "paa1"), ("daa1", "taa1"), ("gaa1", "kaa1")]
PLACE_U = [("baa1", "daa1"), ("daa1", "gaa1"), ("baa1", "gaa1")]
PLACE_A = [("paa1", "taa1"), ("taa1", "kaa1"), ("paa1", "kaa1")]

CSS = (
    "<style>body{font:15px/1.6 system-ui;max-width:840px;margin:2em auto;"
    "padding:0 1em}audio{width:100%;margin:4px 0}"
    "label{display:inline-block;margin:4px 12px 4px 0}"
    ".t{border-top:1px solid #ddd;padding:14px 0}"
    "button{padding:6px 14px;font-size:14px}"
    ".hint{color:#666;font-size:13px;margin-left:10px}"
    ".conv{background:#f4f4f4;padding:10px;border-radius:6px}"
    ".nat{margin-top:6px}</style>")

ROWS_MCQ = (
    "T.forEach(function(t){"
    "var d=document.createElement('div');d.className='t';"
    "var b=document.createElement('b');b.textContent='#'+t.t+' ['+t.task+']';"
    "d.appendChild(b);"
    "var au=document.createElement('audio');au.controls=true;au.preload='none';"
    "au.src=t.s;d.appendChild(au);"
    "var wrap=document.createElement('div');"
    "t.options.forEach(function(o){"
    "var lb=document.createElement('label');"
    "var r=document.createElement('input');r.type='radio';"
    "r.name='n'+t.t;r.value=o;"
    "lb.appendChild(r);lb.appendChild(document.createTextNode(o));"
    "wrap.appendChild(lb);});"
    "d.appendChild(wrap);q.appendChild(d);});")

COLLECT_MCQ = (
    "var rs=document.getElementsByName('n'+t.t),val=null;"
    "for(var i=0;i<rs.length;i++){if(rs[i].checked){val=rs[i].value;break;}}"
    "o[t.t]={answer:val};")

ROWS_B3 = (
    "T.forEach(function(t){"
    "var d=document.createElement('div');d.className='t';"
    "var b=document.createElement('b');b.textContent='#'+t.t;d.appendChild(b);"
    "var au=document.createElement('audio');au.controls=true;au.preload='none';"
    "au.src=t.s;d.appendChild(au);"
    "var fl=document.createElement('div');"
    "fl.appendChild(document.createTextNode('填空：我听到 '));"
    "var inp=document.createElement('input');inp.id='f'+t.t;inp.size=6;"
    "inp.placeholder='听到的音节';fl.appendChild(inp);d.appendChild(fl);"
    "var na=document.createElement('div');na.className='nat';"
    "na.appendChild(document.createTextNode('自然度 1-7：'));"
    "var rg=document.createElement('input');rg.type='range';rg.min=1;rg.max=7;"
    "rg.value=4;rg.id='n'+t.t;"
    "var sp=document.createElement('span');sp.id='nv'+t.t;sp.textContent='4';"
    "rg.oninput=function(){sp.textContent=rg.value;};"
    "na.appendChild(rg);na.appendChild(sp);d.appendChild(na);"
    "q.appendChild(d);});")

COLLECT_B3 = (
    "o[t.t]={answer:(document.getElementById('f'+t.t).value||null),"
    "naturalness:Number(document.getElementById('n'+t.t).value)};")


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
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--base", default=None,
                    help="A-asp | A-place | B1 | B2 | B3")
    ap.add_argument("--reps", type=int, default=4)
    ap.add_argument("--mode", default="pretest", choices=["pretest", "formal"])
    ap.add_argument("--seed", type=int, default=None,
                    help="shuffle seed (default crc32 of the set name)")
    args = ap.parse_args()

    kind = args.base or {"B2b": "B2", "B1b": "B1", "B3": "B3"}.get(args.set,
                                                                 args.set)
    seed = args.seed if args.seed is not None else zlib.crc32(
        args.set.encode("utf-8"))
    rng = np.random.default_rng(seed)
    out = os.path.join(ROOT, args.set)
    stim = os.path.join(out, "stim")
    os.makedirs(stim, exist_ok=True)

    trials = []

    def add(stim_name, truth, options, task):
        opts = list(options)
        rng.shuffle(opts)                          # M3
        trials.append({"stim": "stim/" + stim_name, "truth": truth,
                       "options": opts, "task": task})

    if kind in ("A-asp", "A-place", "B1", "B2"):
        src = {"A-asp": ("A/stim", "A_%s_%d.wav"),
               "A-place": ("A/stim", "A_%s_%d.wav"),
               "B1": ("B1/stim", "B1_%s_%d.wav"),
               "B2": ("B2/stim", "B2_%s_%d.wav")}[kind]
        sdir, pat = src
        reps = args.reps
        if kind == "A-asp":
            jobs = [((lab, int(pitch), r), pair, "2AFC-aspiration")
                    for pair in ASP_PAIRS for lab in pair
                    for pitch, n in ((F0_MAIN, reps), (F0_DIAG, max(1, reps // 2)))
                    for r in range(n)]
            for (lab, pitch, r), pair, task in jobs:
                fn = pat % (lab, pitch)
                dst = f"{args.set}_{lab}_{pitch}_{r}.wav"
                shutil.copyfile(os.path.join(ROOT, sdir, fn),
                                os.path.join(stim, dst))
                add(dst, lab, pair, task)
        elif kind == "A-place":
            for series in (("baa1", "daa1", "gaa1"), ("paa1", "taa1", "kaa1")):
                for lab in series:
                    for pitch, n in ((F0_MAIN, reps), (F0_DIAG, max(1, reps // 2))):
                        for r in range(n):
                            fn = pat % (lab, int(pitch))
                            dst = f"{args.set}_{lab}_{int(pitch)}_{r}.wav"
                            shutil.copyfile(os.path.join(ROOT, sdir, fn),
                                            os.path.join(stim, dst))
                            add(dst, lab, series, "3AFC-place")
        else:
            pairs = ASP_PAIRS if kind == "B1" else PLACE_U + PLACE_A
            task = "2AFC-aspiration" if kind == "B1" else "2AFC-place"
            mod = 4 if kind == "B1" else 3
            for pair in pairs:
                for lab in pair:
                    for r in range(reps):
                        fn = pat % (lab, r % mod)
                        dst = f"{args.set}_{lab}_{r}.wav"
                        shutil.copyfile(os.path.join(ROOT, sdir, fn),
                                        os.path.join(stim, dst))
                        add(dst, lab, pair, task)

    elif kind == "B3":
        import render_audition_runtime as rar
        from phoneme_component import component_from_pcf1, P13IdentityContract
        pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                             encoding="utf-8"))

        def a44_of(key):
            c = component_from_pcf1(pkg["components"][key],
                                    identity_contract=P13IdentityContract())
            return np.asarray(c.physical.a44_cm2, dtype=np.float64)

        def syll(onset_tok, place, a44_final, asp=False, cls="stop"):
            traj = rar.build_cv_trajectory(
                {"id": onset_tok, "class": cls, "place": place,
                 "aspirated": asp}, a44_final, f0=F0_MAIN)
            y, _b, _s = rar.render_traj(traj, f0_regime="385")
            return np.asarray(y, dtype=np.float64)

        def xfade(parts, ms=20.0):
            acc = parts[0]
            for nxt in parts[1:]:
                n = min(int(ms / 1000.0 * SR), len(acc), len(nxt))
                acc = np.concatenate([
                    acc[:-n],
                    acc[-n:] * np.linspace(1, 0, n) + nxt[:n] * np.linspace(0, 1, n),
                    nxt[n:]])
            return acc

        a44_a = a44_of("a")
        wo = syll("ŋ", "velar", a44_of("o"), cls="glide")      # 我 ≈ ŋ+o
        teng = syll("tʰ", "alveolar", a44_of("e"), asp=True)   # 听到 ≈ tʰ+e
        dou = syll("t", "alveolar", a44_of("ou"))              # 到 ≈ t+ou
        for lab in ("baa1", "paa1", "daa1", "taa1", "gaa1", "kaa1"):
            tok, _jp, place, asp = BY_LABEL[lab]
            tgt = syll(tok, place, a44_a, asp=asp)
            y = xfade([wo, teng, dou, tgt])
            dst = f"B3_{lab}.wav"
            write_wav(os.path.join(stim, dst), y)
            add(dst, lab, [], "B3-carrier")
    else:
        raise SystemExit(f"unknown set kind: {kind}")

    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        if not os.path.exists(os.path.join(out, t["stim"])):
            raise SystemExit(f"missing asset {t['stim']}")
        t["t"] = i + 1

    build_id = hashlib.sha256(
        (args.set + "|" + str(seed) + "|" + str(args.reps) + "|"
         + "|".join(t["stim"] + ":" + t["truth"] + ":" + ",".join(t["options"])
                    for t in seq)).encode("utf-8")).hexdigest()[:12]

    practice = []
    seen = set()
    for t in seq:
        if t["truth"] not in seen:
            seen.add(t["truth"])
            practice.append({"stim": t["stim"], "truth": t["truth"]})
        if len(practice) >= 2:
            break

    keys = {
        "build_id": build_id, "seed": int(seed), "mode": args.mode,
        "set": args.set, "kind": kind, "per_cell_reps": args.reps,
        "convention": CONVENTION, "practice": practice,
        "practice_soft_floor": 0.70,
        "b3_note": ("B3 is an L4 naturalness probe with an APPROXIMATED "
                    "carrier (我 = ŋ+o; 听到 ≈ tʰ+e + t+ou; the certified "
                    "final set has no -ŋ coda)") if kind == "B3" else None,
        "orders": [{"t": t["t"], "truth": t["truth"], "options": t["options"],
                    "task": t["task"], "stim": t["stim"]} for t in seq],
    }
    json.dump(keys, open(os.path.join(out, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    payload = [{"t": t["t"], "s": t["stim"], "options": t["options"],
                "task": t["task"]} for t in seq]

    def practice_row(i, p):
        if kind == "B3":
            hidden = ("整句：我听到 + " + p["truth"] +
                      "（句内其余音节为近似载体，只需填最后那个目标音节）")
        else:
            hidden = "答案: " + p["truth"]
        btn = ("<button onclick=\"document.getElementById('pa" + str(i) +
               "').textContent='" + hidden + "'\">显示答案</button>")
        return ("<div class='t'><b>练习 " + str(i + 1) + "</b><br>"
                "<audio controls preload='none' src='" + p["stim"] + "'></audio>"
                + btn + "<span class='hint' id='pa" + str(i) + "'></span></div>")

    practice_html = "".join(practice_row(i, p) for i, p in enumerate(practice))

    b3_task = (
        "<p class='conv'><b>本题任务：</b>句子固定为「我听到 X」，X 是最后那个"
        "音节（baa1/paa1/daa1/taa1/gaa1/kaa1 之一）。句内其余音节是"
        "<b>近似合成载体</b>（我 = ŋ+o；听到 ≈ tʰ+e+t+ou，认证韵母集无 -ŋ "
        "韵尾），可能不像真人声——请把注意力放在<b>最后一个音节</b>，"
        "填写该音节并给整句 1–7 自然度。</p>")
    asp_task = "<p class='conv'><b>记法约定：</b>" + CONVENTION + "</p>"
    instr = ("每音节为 baa1/daa1/gaa1/paa1/taa1/kaa1 之一。" if kind != "B3"
             else "先听完整句子，填写最后那个目标音节，再给 1–7 自然度。")

    rows_js = ROWS_B3 if kind == "B3" else ROWS_MCQ
    collect = COLLECT_B3 if kind == "B3" else COLLECT_MCQ
    js = ("const BUILD=" + json.dumps(build_id) + ";"
          "const T=" + json.dumps(payload, ensure_ascii=False) + ";"
          "var q=document.getElementById('q');"
          + rows_js +
          "function ex(){var o={};T.forEach(function(t){" + collect +
          "});var b=new Blob([JSON.stringify({build:BUILD,trials:o},null,1)],"
          "{type:'application/json'});var a=document.createElement('a');"
          "a.href=URL.createObjectURL(b);"
          "a.download=" + json.dumps(args.set + "_answers.json") + ";"
          "a.click();document.getElementById('o').textContent='exported';}")

    parts = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>" + args.set + "</title>",
        CSS,
        "<h1>" + args.set + " — 粤语塞音辨听（" + args.mode + "）</h1>",
        "<p class='hint'>构建指纹 " + build_id + " · seed " + str(seed) +
        " — 导出答案会携带同一指纹，评分器据此校验表格与答案键同批。</p>",
        b3_task if kind == "B3" else asp_task,
        "<p>" + instr + "</p>",
        "<h2>练习（" + str(len(practice)) + " 题，可看答案；正式块无反馈）</h2>",
        practice_html,
        "<h2>正式（" + str(len(seq)) + " 题）</h2>",
        "<div id='q'></div>",
        "<p><button onclick='ex()'>导出答案 JSON</button></p>",
        "<pre id='o'></pre>",
        "<script>", js, "</script>",
    ]
    html = chr(10).join(parts)

    # ---- emitted-JS guards: syntax + row count (a silent JS failure once
    # showed only the practice block; 2026-10-26)
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    tmp = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                      encoding="utf-8")
    tmp.write(script)
    tmp.close()
    rc1 = subprocess.run(["node", "--check", tmp.name],
                         capture_output=True, text=True, timeout=30)
    if rc1.returncode != 0:
        os.unlink(tmp.name)
        raise SystemExit("EMITTED JS SYNTAX ERROR in " + args.set + ": "
                         + (rc1.stderr or "")[:600])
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
        raise SystemExit("EMITTED JS RENDER FAILURE in " + args.set + ": "
                         + (rc2.stderr or "")[:600])

    open(os.path.join(out, "sheet.html"), "w", encoding="utf-8").write(html)
    print(f"{args.set}: kind={kind} trials={len(seq)} reps={args.reps} "
          f"practice={len(practice)} mode={args.mode} seed={seed}")
    print(f"build_id={build_id} | JS syntax OK | JS render OK "
          f"({len(seq)} rows)")
    print("sheet ->", os.path.join(out, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
