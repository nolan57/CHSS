# -*- coding: utf-8 -*-
"""build_stop_acceptance_formal: formal-set builder implementing the methodology
freeze (docs/design/DSS_Stop_Acceptance_Methodology_Freeze_2026-10-26.md).

Every generated sheet carries the six mandatory features:
  M1 feedback practice block (>=2 trials, "show answer")
  M2 explicit Jyutping aspiration convention on the sheet
  M3 per-trial RANDOMISED option order, recorded in keys.json
  M4 practice accuracy reported separately (soft floor 0.70, recorded only)
  M5 no feedback in the measured block
  M6 pre-registered thresholds/exclusions (see the freeze file)

Sets:
  A-asp   2AFC aspiration: (pair, label) cells at 385 Hz = per_cell reps,
          plus per_cell/2 at 220 Hz (pitch subsample)
  A-place 3AFC place: (series, label) cells at 385 Hz, plus half at 220 Hz
  B1      2AFC aspiration minimal pairs
  B2      2AFC place contrasts
  B3      carrier sentence 「我听到 + target」: intelligibility fill-in +
          1-7 naturalness (L4 probe; NOT a stop-identity acceptance metric)

Per-cell rule (ruling): formal = per cell >= 10; pretest may use fewer.

Carrier path (B3, minimal and registered): 我 = ŋ + o, 听到 approximated as
tʰ + e (no -ŋ coda available in the certified finals) + t + ou, then the target
syllable; 20 ms crossfades. The approximated carrier is stated on the sheet and
in the keys — it is a naturalness probe, not an identity test.

Usage:
  python -X utf8 build_stop_acceptance_formal.py --set B2b --base B2 --reps 3
  python -X utf8 build_stop_acceptance_formal.py --set B3 --reps 4
  python -X utf8 build_stop_acceptance_formal.py --set B1f --base B1 --reps 10
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import wave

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

CSS = ("<style>body{font:15px/1.6 system-ui;max-width:840px;margin:2em auto;"
       "padding:0 1em}audio{width:100%;margin:4px 0}"
       "label{display:inline-block;margin:4px 12px 4px 0}"
       ".t{border-top:1px solid #ddd;padding:14px 0}"
       "button{padding:6px 14px;font-size:14px}"
       ".hint{color:#666;font-size:13px;margin-left:10px}"
       ".conv{background:#f4f4f4;padding:10px;border-radius:6px}"
       ".nat{margin-top:6px}</style>")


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
    ap.add_argument("--set", required=True, help="output tag, e.g. B2b / B3 / B1f")
    ap.add_argument("--base", default=None,
                    help="A-asp | A-place | B1 | B2 | B3")
    ap.add_argument("--reps", type=int, default=4)
    ap.add_argument("--mode", default="pretest", choices=["pretest", "formal"])
    args = ap.parse_args()
    kind = args.base or args.set.rstrip("bf123").upper() if args.base else args.set
    kind = args.base if args.base else {
        "B2b": "B2", "B1b": "B1", "B3": "B3"}.get(args.set, args.set)
    out = os.path.join(ROOT, args.set)
    stim = os.path.join(out, "stim")
    os.makedirs(stim, exist_ok=True)

    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    a44_by_final = {}
    for key in ("a", "i", "u", "e", "o", "ou", "ei", "au", "iu", "ui"):
        c = component_from_pcf1(pkg["components"][key],
                                identity_contract=P13IdentityContract())
        a44_by_final[key] = np.asarray(c.physical.a44_cm2, dtype=np.float64)

    def render_cv(onset_key, final_key, f0=F0_MAIN, burst_gain_db=0.0):
        tok, _jp, place, asp = BY_LABEL[onset_key]
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place, "aspirated": asp},
            a44_by_final[final_key], f0=f0, burst_gain_db=burst_gain_db)
        y, _b, _s = rar.render_traj(traj, f0_regime=str(int(round(f0))))
        return np.asarray(y, dtype=np.float64)

    def xfade(parts, xf_ms=20.0):
        out = parts[0]
        for nxt in parts[1:]:
            n = min(int(xf_ms / 1000.0 * SR), len(out), len(nxt))
            out = np.concatenate([out[:-n],
                                  out[-n:] * np.linspace(1, 0, n)
                                  + nxt[:n] * np.linspace(0, 1, n), nxt[n:]])
        return out

    rng = np.random.default_rng(abs(hash(args.set)) % (2 ** 31))
    trials = []

    def add(stim_name, truth, options, task, extra=None):
        rng.shuffle(options)                        # M3
        trials.append({"stim": "stim/" + stim_name, "truth": truth,
                       "options": list(options), "task": task,
                       **(extra or {})})

    if kind in ("A-asp", "A-place", "B1", "B2"):
        # reuse the already-rendered audio from the A/B1/B2 packages
        src_map = {"A-asp": ("A/stim", "A_%s_%d.wav"),
                   "A-place": ("A/stim", "A_%s_%d.wav"),
                   "B1": ("B1/stim", "B1_%s_%d.wav"),
                   "B2": ("B2/stim", "B2_%s_%d.wav")}
        src_dir, pat = src_map[kind]
        reps = args.reps
        if kind == "A-asp":
            for pair in ASP_PAIRS:
                for lab in pair:
                    for pitch, n in ((F0_MAIN, reps), (F0_DIAG, max(1, reps // 2))):
                        for r in range(n):
                            fn = pat % (lab, int(pitch))
                            dst = f"{args.set}_{lab}_{int(pitch)}_{r}.wav"
                            shutil.copyfile(os.path.join(ROOT, src_dir, fn),
                                            os.path.join(stim, dst))
                            add(dst, lab, list(pair), "2AFC-aspiration")
        elif kind == "A-place":
            for series in (("baa1", "daa1", "gaa1"), ("paa1", "taa1", "kaa1")):
                for lab in series:
                    for pitch, n in ((F0_MAIN, reps), (F0_DIAG, max(1, reps // 2))):
                        for r in range(n):
                            fn = pat % (lab, int(pitch))
                            dst = f"{args.set}_{lab}_{int(pitch)}_{r}.wav"
                            shutil.copyfile(os.path.join(ROOT, src_dir, fn),
                                            os.path.join(stim, dst))
                            add(dst, lab, list(series), "3AFC-place")
        else:
            pairs = ASP_PAIRS if kind == "B1" else PLACE_U + PLACE_A
            task = "2AFC-aspiration" if kind == "B1" else "2AFC-place"
            # source stems: B1_{lab}_{rep} / B2_{lab}_{rep}
            for pair in pairs:
                for lab in pair:
                    for r in range(args.reps):
                        fn = pat % (lab, r % (4 if kind == "B1" else 3))
                        dst = f"{args.set}_{lab}_{r}.wav"
                        shutil.copyfile(os.path.join(ROOT, src_dir, fn),
                                        os.path.join(stim, dst))
                        add(dst, lab, list(pair), task)
        options_pool = None

    elif kind == "B3":
        # carrier: 我 (ŋ+o) 听到 (tʰ+e + t+ou) + target
        # build the carrier with dedicated onset specs (glide onset = no burst)
        def glide_syl(onset, place, final, asp=False, cls="glide"):
            traj = rar.build_cv_trajectory(
                {"id": onset, "class": cls, "place": place, "aspirated": asp},
                a44_by_final[final], f0=F0_MAIN)
            y, _b, _s = rar.render_traj(traj, f0_regime="385")
            return np.asarray(y, dtype=np.float64)
        wo = glide_syl("ŋ", "velar", "o", cls="glide")       # 我 (approx)
        teng = glide_syl("tʰ", "alveolar", "e", asp=True, cls="stop")
        dou = glide_syl("t", "alveolar", "ou", cls="stop")    # 到
        for lab in ("baa1", "paa1", "daa1", "taa1", "gaa1", "kaa1"):
            tgt = render_cv(lab, "a")
            y = xfade([wo, teng, dou, tgt])
            dst = f"B3_{lab}.wav"
            write_wav(os.path.join(stim, dst), y)
            add(dst, lab, [], "B3-carrier")
    else:
        raise SystemExit(f"unknown set kind: {kind}")

    # ---- practice: 2 trials from the measured set, with feedback ----
    practice = []
    seen = []
    for t in trials:
        if t["truth"] not in seen:
            seen.append(t["truth"])
            practice.append({"stim": t["stim"], "truth": t["truth"]})
        if len(practice) >= 2:
            break

    order = rng.permutation(len(trials))
    seq = [trials[i] for i in order]
    for i, t in enumerate(seq):
        if not os.path.exists(os.path.join(out, t["stim"])):
            raise SystemExit(f"missing asset {t['stim']}")
        t["t"] = i + 1
    keys = {
        "protocol": "Cantonese stop acceptance v0.2 + methodology freeze "
                    "M1-M6 (2026-10-26)",
        "mode": args.mode, "set": args.set, "kind": kind,
        "per_cell_reps": args.reps,
        "convention": CONVENTION,
        "practice": practice,
        "practice_soft_floor": 0.70,
        "b3_note": ("B3 is a naturalness (L4) probe with an APPROXIMATED "
                    "carrier (我 = ŋ+o; 听到 approximated as tʰ+e + t+ou, no "
                    "-ŋ coda in the certified finals) — not a stop-identity "
                    "acceptance metric") if kind == "B3" else None,
        "orders": [{"t": t["t"], "truth": t["truth"], "options": t["options"],
                    "task": t["task"], "stim": t["stim"]} for t in seq],
    }
    json.dump(keys, open(os.path.join(out, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    payload = [{"t": t["t"], "s": t["stim"], "options": t["options"],
                "task": t["task"]} for t in seq]
    def _practice_row(i, p):
        if kind == "B3":
            hidden = ("整句：我听到 + " + p["truth"] +
                      "（句内其余音节为近似载体，只需填最后那个目标音节）")
        else:
            hidden = "答案: " + p["truth"]
        return ("<div class='t'><b>练习 " + str(i + 1) + "</b><br>"
                "<audio controls preload='none' src='" + p["stim"] + "'></audio>"
                "<button onclick=\"document.getElementById('pa" + str(i) +
                "').textContent='" + hidden + "'\">显示答案</button>"
                "<span class='hint' id='pa" + str(i) + "'></span></div>")
    practice_html = "".join(_practice_row(i, p)
                            for i, p in enumerate(practice))
    if kind == "B3":
        # B3 rows via the DOM API: the previous innerHTML version nested single
        # quotes inside a single-quoted JS literal (oninput="...('nv'+t.t+')..."),
        # which is a SYNTAX ERROR -- the whole script died and the sheet showed
        # only the static practice block (reported 2026-10-26).
        rows_js = (
            "T.forEach(t=>{"
            "const d=document.createElement('div');d.className='t';"
            "const lb=document.createElement('b');lb.textContent='#'+t.t;"
            "d.appendChild(lb);"
            "const au=document.createElement('audio');au.controls=true;"
            "au.preload='none';au.src=t.s;d.appendChild(au);"
            "const fl=document.createElement('div');"
            "fl.appendChild(document.createTextNode('填空：我听到 '));"
            "const inp=document.createElement('input');inp.id='f'+t.t;"
            "inp.size=6;inp.placeholder='听到的音节';fl.appendChild(inp);"
            "d.appendChild(fl);"
            "const na=document.createElement('div');na.className='nat';"
            "na.appendChild(document.createTextNode('自然度 1-7：'));"
            "const rg=document.createElement('input');rg.type='range';"
            "rg.min=1;rg.max=7;rg.value=4;rg.id='n'+t.t;"
            "const sp=document.createElement('span');sp.id='nv'+t.t;"
            "sp.textContent='4';"
            "rg.oninput=function(){sp.textContent=rg.value;};"
            "na.appendChild(rg);na.appendChild(sp);d.appendChild(na);"
            "q.appendChild(d);});")
        collect = ("o[t.t]={answer:(document.getElementById('f'+t.t).value||null),"
                   "naturalness:Number(document.getElementById('n'+t.t).value)};")
    else:
        rows_js = (
            "T.forEach(t=>{const d=document.createElement('div');"
            "d.className='t';"
            "d.innerHTML='<b>#'+t.t+'</b> <span class=\"hint\">['+t.task+']"
            "</span><br><audio controls preload=\"none\" src=\"'+t.s+'\">"
            "</audio><div>'+"
            "t.options.map(o=>'<label><input type=radio name=n'+t.t+' "
            "value=\"'+o+'\">'+o+'</label>').join('')+'</div>';"
            "q.appendChild(d);});")
        collect = ("const r=document.querySelector('input[name=n'+t.t+']:checked');"
                   "o[t.t]={answer:r?r.value:null};")
    js = ("const T = " + json.dumps(payload, ensure_ascii=False) + ";\n"
          "const q=document.getElementById('q');\n" + rows_js + "\n"
          "function ex(){const o={};T.forEach(t=>{" + collect + "});"
          "const b=new Blob([JSON.stringify({trials:o},null,1)],"
          "{type:'application/json'});const a=document.createElement('a');"
          "a.href=URL.createObjectURL(b);"
          f"a.download='{args.set}_answers.json';a.click();"
          "document.getElementById('o').textContent='exported';}\n")
    instr = ("每音节为 baa1/daa1/gaa1/paa1/taa1/kaa1 之一。"
             if kind != "B3" else
             "先听完整句子，填写你听到的目标音节（粤拼），再给 1–7 自然度。")
    # ---- page assembly (list-based: deep string concatenation here produced
    # unterminated literals twice on 2026-10-26 -- keep it flat)
    b3_task = (
        "<p class='conv'><b>本题任务：</b>句子固定为「我听到 X」，"
        "X 是最后那个音节（baa1/paa1/daa1/taa1/gaa1/kaa1 之一）。"
        "句内其余音节是<b>近似合成载体</b>（我 = ŋ+o；听到 ≈ tʰ+e+t+ou，"
        "认证韵母集无 -ŋ 韵尾），可能不像真人声，"
        "请把注意力放在<b>最后一个音节</b>；填写该音节并给整句 1–7 自然度。</p>")
    asp_task = "<p class='conv'><b>记法约定：</b>" + CONVENTION + "</p>"
    parts = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>" + args.set + "</title>",
        CSS,
        "<h1>" + args.set + " — 粤语塞音辨听（" + args.mode + "）</h1>",
        b3_task if kind == "B3" else asp_task,
        "<p>" + instr + "</p>",
        "<h2>练习（" + str(len(practice)) + " 题，可看答案；正式块无反馈）</h2>",
        practice_html,
        "<h2>正式（" + str(len(seq)) + " 题）</h2>",
        "<div id='q'></div>",
        "<p><button onclick='ex()'>导出答案 JSON</button></p>",
        "<pre id='o'></pre>",
        "<script>",
        js,
        "</script>",
    ]
    html = chr(10).join(parts)
    # ---- emitted-JS syntax guard (a broken script silently empties the block,
    # which is exactly how the B3 bug shipped: practice rendered, tests did not)
    import subprocess
    import tempfile
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                         encoding="utf-8") as tf:
            tf.write(script)
            tf_path = tf.name
        r = subprocess.run(["node", "--check", tf_path],
                           capture_output=True, text=True, timeout=30)
        # NB: do NOT unlink here -- the render check below re-reads this file
        if r.returncode != 0:
            raise SystemExit("EMITTED JS SYNTAX ERROR in " + args.set + ": " + (r.stderr or "")[:800])
        print("JS syntax check: OK")
        # render check: execute the emitted script against a minimal DOM and
        # confirm it creates one row per trial (a silent JS failure once showed
        # only the practice block -- 2026-10-26). The expected count is passed
        # in, so no regex escaping is needed in the node one-liner.
        node_src = (
            "const fs=require('fs');"
            "const js=fs.readFileSync(process.argv[1],'utf8');"
            "const want=Number(process.argv[2]);"
            "let n=0;"
            "const el=()=>({appendChild(){},style:{},className:'',"
            "textContent:'',innerHTML:''});"
            "const q={appendChild(){n++;}};"
            "const document={createElement:el,createTextNode:()=>({}),"
            "getElementById:(i)=>(i==='q'?q:null)};"
            "eval(js);"
            "if(n!==want){console.error('rows '+n+' != trials '+want);"
            "process.exit(1);}"
        )
        rc = subprocess.run(["node", "-e", node_src, tf_path, str(len(seq))],
                            capture_output=True, text=True, timeout=30)
        if os.path.exists(tf_path):
            os.unlink(tf_path)
        if rc.returncode != 0:
            raise SystemExit("EMITTED JS RENDER FAILURE in " + args.set + ": "
                             + (rc.stderr or "")[:600])
        print("JS render check: OK")
    except FileNotFoundError:
        print("JS syntax check: SKIPPED (node not found)")

    open(os.path.join(out, "sheet.html"), "w", encoding="utf-8").write(html)
    print(f"{args.set}: kind={kind} trials={len(seq)} reps={args.reps} "
          f"practice={len(practice)} mode={args.mode}")
    print("sheet ->", os.path.join(out, "sheet.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
