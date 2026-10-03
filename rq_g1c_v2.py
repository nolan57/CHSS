# -*- coding: utf-8 -*-
"""rq_g1c_v2: G1-C redo on SMOOTH 44.1 kHz renders.

INVALIDATION of prior listening packages:
  Old renders used 10 ms frame-concat (pulse/stutter). Principal confirmed
  real audio is smooth but old renders were "脉冲、突突振动" and phonemes
  were nearly unidentifiable. Therefore:
    - rq_g1c_out.json (main G1-C)           -> INVALID / CONTAMINATED
    - rq_g1c_followup_out.json (identity)   -> INVALID / CONTAMINED
    - historical known-template ABX 6/6     -> DIFFERENT CHAIN (geometry+L4), not this KL path
  New package uses continuous render @ 44.1 kHz (rq_render_44k).

Run:  python -X utf8 rq_g1c_v2.py
"""
from __future__ import annotations

import json
import os
import random
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
OUT_HTML = os.path.join(GT, "g1c_v2.html")
OUT_JSON = os.path.join(BASE, "rq_g1c_v2_ready_out.json")
SEED = 20261004
PILOT = ["a", "i", "u", "e", "o"]
F0S = [385, 120]  # 385 first — principal reports best clarity


def main() -> int:
    rng = random.Random(SEED)
    checks = []

    def check(n, ok, d=""):
        checks.append({"check": n, "ok": bool(ok), "detail": d})

    # assets
    need = []
    for v in PILOT:
        need.append(f"real_{v}.wav")
        for f0 in F0S:
            need.append(f"render_{v}_f0{f0}.wav")
    missing = [n for n in need if not os.path.exists(os.path.join(GT, n))]
    check("assets_44k_smooth", not missing, str(missing))

    # verify render sample rates are 44100
    import wave
    srs = {}
    for v in PILOT:
        p = os.path.join(GT, f"render_{v}_f0385.wav")
        with wave.open(p, "rb") as w:
            srs[v] = w.getframerate()
    check("renders_44100", all(s == 44100 for s in srs.values()), str(srs))

    trials = []
    # 1) which is real? (identity-adjacent naturalness)
    for v in PILOT:
        for f0 in F0S:
            render = f"render_{v}_f0{f0}.wav"
            real = f"real_{v}.wav"
            order = [render, real]
            if rng.random() < 0.5:
                order = [real, render]
            key = "A" if order[0].startswith("real") else "B"
            trials.append({
                "trial_id": f"which_real_{v}_{f0}",
                "type": "which_is_real",
                "question": f"Which is the real singer vowel /{v}/ ? (one is render @{f0}Hz)",
                "A": order[0], "B": order[1], "answer_key": key,
                "phoneme": v, "f0": f0,
            })
    # 2) which is target vowel? on renders only (identity)
    for f0 in F0S:
        for target, other in (("/a/", "i"), ("/i/", "u"), ("/u/", "a"),
                              ("/e/", "o"), ("/o/", "e"), ("/a/", "u")):
            fa = f"render_{target.strip('/')}_f0{f0}.wav"
            fb = f"render_{other}_f0{f0}.wav"
            files = [fa, fb]
            rng.shuffle(files)
            key = "A" if files[0] == fa else "B"
            trials.append({
                "trial_id": f"which_is_{target.strip('/')}_{f0}",
                "type": "vowel_identity",
                "question": f"Which file is /{target.strip('/')}/ @ {f0} Hz?",
                "A": files[0], "B": files[1], "answer_key": key,
                "f0": f0, "target": target,
            })
    # 3) real vs render same vowel identity (hard): which is /a/ among real+render
    for f0 in (385,):
        for target in ("a", "i", "u"):
            fa = f"render_{target}_f0{f0}.wav"
            fb = f"real_{target}.wav"
            # actually ask: do A and B sound like the same vowel?
            trials.append({
                "trial_id": f"same_vowel_{target}_{f0}",
                "type": "same_vowel",
                "question": f"A=render /{target}/ @{f0}, B=real /{target}/. Same vowel identity? (A=yes, B=no)",
                "A": fa, "B": fb, "answer_key": "A",  # expectation: same identity
                "f0": f0, "target": target,
            })

    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<title>G1-C v2 — smooth 44.1 kHz</title>",
        "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}",
        ".t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:12px;margin:10px 0}",
        "audio{width:100%;display:block;margin:4px 0}",
        "select{margin:8px 2px}</style></head><body>",
        "<h1>G1-C v2 — Smooth 44.1 kHz Renders</h1>",
        "<p>Prior G1-C is <b>INVALID</b> (10 ms pulse artifact). "
        "This sheet uses continuous waveguide @ 44.1 kHz. "
        "385 Hz is the clearer register — take your time.</p>",
    ]
    for i, t in enumerate(trials):
        parts.append("<div class='t'>")
        parts.append(f"<b>{i+1}.</b> {t['question']}<br/>")
        parts.append(f"A: <audio controls preload=\"metadata\" src=\"{t['A']}\"></audio>")
        parts.append(f"B: <audio controls preload=\"metadata\" src=\"{t['B']}\"></audio>")
        parts.append(
            f"<select id='a{i}'><option value=''>—</option>"
            f"<option>A</option><option>B</option>"
            f"<option value='unsure'>unsure</option></select>"
        )
        parts.append("</div>")
    parts.append(f"""
<button onclick="save()">Export answers</button>
<script>
function save(){{
  const n={len(trials)};
  const rows=[];
  for(let i=0;i<n;i++) rows.push({{trial_index:i, answer:(document.getElementById('a'+i)||{{}}).value||''}});
  const blob=new Blob([JSON.stringify({{answers:rows,ts:new Date().toISOString()}},null,1)],{{type:'application/json'}});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='g1c_v2_answers.json';a.click();
}}
</script></body></html>
""")
    open(OUT_HTML, "w", encoding="utf-8").write("\n".join(parts))
    json.dump({"seed": SEED, "trials": trials},
              open(os.path.join(GT, "g1c_v2_keys.json"), "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)

    payload = {
        "gate": "G1-C v2 readiness (smooth 44.1 kHz)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "invalidates": {
            "rq_g1c_out.json": "CONTAMINATED — 10ms frame-concat pulse renders",
            "rq_g1c_followup_out.json": "CONTAMINATED — same pulse artifact",
            "reason": "principal listening: real smooth, render 脉冲/突突; "
                      "identity scores uninterpretable",
        },
        "checks": checks,
        "n_trials": len(trials),
        "html": "rq_gt_pair/g1c_v2.html",
        "keys": "rq_gt_pair/g1c_v2_keys.json",
        "production_ready": False,
        "note": "Human score after answering; 385 register is primary.",
    }
    json.dump(payload, open(OUT_JSON, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("G1-C v2 ready", "PASS" if all(c["ok"] for c in checks) else "FAIL",
          "trials", len(trials))
    return 0 if all(c["ok"] for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
