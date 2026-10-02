# -*- coding: utf-8 -*-
"""rebuild_listen_pages: fix audio playback (double-quoted src, preload) and
print a note for local HTTP serving.
"""
from __future__ import annotations

import os
import random
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
LISTEN = os.path.join(BASE, "listen_rq_compare")

CSS = """
body{font-family:-apple-system,'Segoe UI',sans-serif;margin:24px;background:#0f1115;color:#e8eaed}
h1{font-size:20px} .sub{color:#9aa0a6;font-size:13px;margin-bottom:18px}
.t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:10px;padding:14px 16px;margin:12px 0}
audio{width:100%;margin-top:6px;display:block}
select,button{margin:8px 4px 0 0;padding:6px 10px;border-radius:6px;border:1px solid #2a2f3a;background:#0f1115;color:#eee}
.tag{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;margin-right:6px}
.pass{background:#1b5e20;color:#c8e6c9}.cand{background:#0d47a1;color:#bbdefb}
.real{background:#4a148c;color:#e1bee7}.obs{background:#e65100;color:#ffe0b2}
"""


def audio(path: str) -> str:
    # double quotes + preload=metadata so the control enables after metadata load
    return f'<audio controls preload="metadata" src="{path}"></audio>'


def page(title: str, body: str, export_n: int | None = None) -> str:
    export_js = ""
    if export_n is not None:
        export_js = f"""
<button onclick="save()">Export answers JSON</button>
<script>
function save(){{
  const n={export_n};
  const rows=[];
  for(let i=0;i<n;i++) rows.push({{trial_index:i, answer:(document.getElementById('a'+i)||{{}}).value||''}});
  const blob=new Blob([JSON.stringify({{answers:rows,ts:new Date().toISOString()}},null,1)],{{type:'application/json'}});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='g1c_followup_answers.json';a.click();
}}
</script>
"""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{title}</title><style>{CSS}</style></head>
<body>
{body}
{export_js}
<p class="sub">If players stay grey, open this folder via local HTTP (see listen_server.txt) instead of file://.</p>
</body></html>
"""


def main() -> int:
    # --- index ---
    rows = [
        ('<span class="tag cand">RQ CANDIDATE</span> F0=120 Physics+NSF vs Real', [
            ("Render /a/ @120", "pcf5_d0_a_f0120.wav", "pass"),
            ("Render /i/ @120", "pcf5_d0_i_f0120.wav", "pass"),
            ("Render /u/ @120", "pcf5_d0_u_f0120.wav", "pass"),
            ("Real clip 027", "real_ref_1986-11_027.wav", "real"),
        ]),
        ('<span class="tag cand">RQ CANDIDATE</span> F0=385 Physics+NSF', [
            ("Render /a/ @385", "pcf5_d0_a_f0385.wav", "pass"),
            ("Render /i/ @385", "pcf5_d0_i_f0385.wav", "pass"),
            ("Render /u/ @385", "pcf5_d0_u_f0385.wav", "pass"),
            ("Real clip 024", "real_ref_1986-11_024.wav", "real"),
        ]),
        ('<span class="tag obs">PHYSICS-ONLY</span> KL path', [
            ("KL /a/ @120", "pcf1_canon_a_f0120.wav", "obs"),
            ("KL /i/ @120", "pcf1_canon_i_f0120.wav", "obs"),
            ("KL /u/ @120", "pcf1_canon_u_f0120.wav", "obs"),
            ("Static /a/ research", "pcf17_static_a.wav", "obs"),
        ]),
    ]
    body = [
        "<h1>listen_rq_compare — Render vs Real</h1>",
        '<div class="sub">PCA-2 admission regimes · Renderer FAIL ≠ Component FAIL · production_ready=false until G1-C</div>',
    ]
    for title, items in rows:
        body.append('<div class="t">')
        body.append(f"<div>{title}</div><div>")
        for label, fn, tag in items:
            body.append(f'<div style="margin:10px 0"><span class="tag {tag}">{label}</span>{audio(fn)}</div>')
        body.append("</div></div>")
    open(os.path.join(LISTEN, "index.html"), "w", encoding="utf-8").write(
        page("listen_rq_compare", "\n".join(body))
    )

    # --- followup identity (seeded keys unchanged) ---
    rng = random.Random(20261003)
    trials = []
    for f0 in (385, 120):
        va = f"pcf5_d0_a_f0{f0}.wav"
        vi = f"pcf5_d0_i_f0{f0}.wav"
        vu = f"pcf5_d0_u_f0{f0}.wav"
        for target, f_a, f_b in (
            ("/a/", va, vi), ("/i/", vi, va), ("/a/", va, vu),
            ("/u/", vu, va), ("/i/", vi, vu),
        ):
            files = [f_a, f_b]
            rng.shuffle(files)
            key = "A" if files[0] == f_a else "B"
            trials.append({
                "trial_id": f"which_is_{target.strip('/')}_{f0}",
                "question": f"Which file is the rendered {target} @ F0={f0}?",
                "A": files[0], "B": files[1], "answer_key": key,
                "f0": f0, "target": target,
            })
    body = [
        "<h1>G1-C follow-up — which file is the target vowel?</h1>",
        '<div class="sub">Identity isolation @385 (historical ABX 6/6) and @120. Choose A / B / unsure.</div>',
    ]
    for i, t in enumerate(trials):
        body.append('<div class="t">')
        body.append(f"<b>{i+1}.</b> {t['question']}<br/>")
        body.append(f"A: {audio(t['A'])}")
        body.append(f"B: {audio(t['B'])}")
        body.append(
            f"<select id='a{i}'><option value=''>—</option>"
            f"<option>A</option><option>B</option>"
            f"<option value='unsure'>unsure</option></select>"
        )
        body.append("</div>")
    open(os.path.join(LISTEN, "g1c_followup.html"), "w", encoding="utf-8").write(
        page("G1-C follow-up identity", "\n".join(body), export_n=len(trials))
    )
    # keep keys
    import json
    json.dump({"seed": 20261003, "trials": trials},
              open(os.path.join(LISTEN, "g1c_followup_keys.json"), "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)

    # --- original abx sheet (regenerate with double-quoted src) ---
    rng = random.Random(20261002)
    abx = []
    for v in ["a", "i", "u"]:
        for f0 in [120.0, 385.0]:
            render = f"pcf5_d0_{v}_f0{int(f0)}.wav"
            real = "real_ref_1986-11_027.wav" if f0 < 300 else "real_ref_1986-11_024.wav"
            order = [render, real]
            if rng.random() < 0.5:
                order = [real, render]
            abx.append({
                "question": f"Which is the real singer? (render /{v}/ @{int(f0)})",
                "A": order[0], "B": order[1],
            })
        va, vi = "pcf5_d0_a_f0120.wav", "pcf5_d0_i_f0120.wav"
        order = [va, vi]
        if rng.random() < 0.5:
            order = [vi, va]
        abx.append({
            "question": "Does A sound like /a/ and B like /i/?",
            "A": order[0], "B": order[1],
        })
    body = [
        "<h1>G1-C ABX — Realization Quality Track</h1>",
        '<div class="sub">Candidates 120/385 only · listening = realization quality</div>',
    ]
    for i, t in enumerate(abx):
        body.append('<div class="t">')
        body.append(f"<b>Trial {i+1}</b> · {t['question']}<br/>")
        body.append(f"A: {audio(t['A'])}")
        body.append(f"B: {audio(t['B'])}")
        body.append(
            f"<select id='a{i}'><option value=''>—</option>"
            f"<option>A</option><option>B</option>"
            f"<option value='unsure'>unsure</option></select>"
        )
        body.append("</div>")
    open(os.path.join(LISTEN, "g1c_abx.html"), "w", encoding="utf-8").write(
        page("G1-C ABX", "\n".join(body), export_n=len(abx))
    )

    note = f"""listen_rq_compare local server
Generated {datetime.now(timezone.utc).isoformat()}

If <audio> controls are grey under file://, serve this folder:

  cd D:\\Docs\\SS\\DSS_project\\listen_rq_compare
  python -m http.server 8765 --bind 127.0.0.1

Then open:
  http://127.0.0.1:8765/index.html
  http://127.0.0.1:8765/g1c_followup.html
"""
    open(os.path.join(LISTEN, "listen_server.txt"), "w", encoding="utf-8").write(note)
    print("rebuilt index/g1c_abx/g1c_followup with double-quoted audio src")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
