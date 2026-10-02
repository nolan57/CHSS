# -*- coding: utf-8 -*-
"""rq_g1c_followup: focused identity trials at F0=385 (historical ABX 6/6 register)
and clearer /a/ vs /i/ prompts at 120. No training. Human only.

Run:  python -X utf8 rq_g1c_followup.py
"""
from __future__ import annotations

import json
import os
import random
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
LISTEN = os.path.join(BASE, "listen_rq_compare")
OUT_HTML = os.path.join(LISTEN, "g1c_followup.html")
OUT_JSON = os.path.join(BASE, "rq_g1c_followup_out.json")
SEED = 20261003


def main() -> int:
    rng = random.Random(SEED)
    trials = []
    # Identity ABX-style: X is a rendered vowel, A/B are the two candidate labels
    # via two files; ask which file is /a/
    for f0 in (385, 120):
        va = f"pcf5_d0_a_f0{f0}.wav"
        vi = f"pcf5_d0_i_f0{f0}.wav"
        vu = f"pcf5_d0_u_f0{f0}.wav"
        for pair, label in (((va, vi), "a_i"), ((va, vu), "a_u"), ((vi, vu), "i_u")):
            order = [pair[0], pair[1]]
            rng.shuffle(order)
            key = order.index(pair[0])  # 0 => A is first of pair (the "target first")
            # Better: ask "which file is /X/?" with target vowel
            # Rebuild as which_is_vowel
            pass
        # simpler explicit trials
        for target, f_a, f_b in (
            ("/a/", va, vi),
            ("/i/", vi, va),
            ("/a/", va, vu),
            ("/u/", vu, va),
            ("/i/", vi, vu),
        ):
            files = [f_a, f_b]
            rng.shuffle(files)
            key = "A" if files[0] == f_a else "B"
            trials.append({
                "trial_id": f"which_is_{target.strip('/')}_{f0}",
                "question": f"Which file is the rendered {target} @ F0={f0}?",
                "A": files[0],
                "B": files[1],
                "answer_key": key,
                "f0": f0,
                "target": target,
            })

    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'/>",
        "<title>G1-C follow-up — vowel identity @385 / 120</title>",
        "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}",
        ".t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:12px;margin:10px 0}",
        "audio{width:100%}</style></head><body>",
        "<h1>G1-C follow-up — which file is the target vowel?</h1>",
        "<p>Earlier: real-vs-render 6/6, identity @120 all unsure. "
        "This sheet isolates <b>vowel identity</b> at the historical 385 Hz register "
        "and at 120. Choose A or B; use Unsure if you cannot tell.</p>",
    ]
    for i, t in enumerate(trials):
        parts.append(f"<div class='t'><b>{i+1}.</b> {t['question']}<br/>")
        parts.append(f"A: <audio controls src='{t['A']}'></audio><br/>")
        parts.append(f"B: <audio controls src='{t['B']}'></audio><br/>")
        parts.append(f"<select id='a{i}'><option value=''>—</option>"
                     f"<option>A</option><option>B</option>"
                     f"<option value='unsure'>unsure</option></select></div>")
    parts.append(f"""
<button onclick="save()">Export</button>
<script>
function save(){{
  const n={len(trials)};
  const rows=[];
  for(let i=0;i<n;i++) rows.push({{trial_index:i, answer:document.getElementById('a'+i).value}});
  const blob=new Blob([JSON.stringify({{answers:rows,ts:new Date().toISOString()}},null,1)],{{type:'application/json'}});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='g1c_followup_answers.json';a.click();
}}
</script></body></html>
""")
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    # store keys separately (not in the HTML)
    keys_path = os.path.join(LISTEN, "g1c_followup_keys.json")
    with open(keys_path, "w", encoding="utf-8") as f:
        json.dump({"seed": SEED, "trials": trials}, f, indent=1, ensure_ascii=False)

    payload = {
        "gate": "G1-C follow-up identity sheet",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_trials": len(trials),
        "html": "listen_rq_compare/g1c_followup.html",
        "keys": "listen_rq_compare/g1c_followup_keys.json",
        "reason": "main G1-C: which_is_real 6/6 but vowel_identity @120 0/3 unsure; "
                  "need identity isolation at 385 (historical ABX 6/6 register)",
        "production_ready": False,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("wrote", OUT_HTML, "trials", len(trials))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
