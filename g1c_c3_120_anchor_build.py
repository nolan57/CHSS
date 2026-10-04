# -*- coding: utf-8 -*-
"""g1c_c3_120_anchor_build: option-C anchor diagnostic sheet (design doc
DSS_G1C_C3_120_Anchor_Diagnostic_2026-10-04).

10 trials, all @120 Hz, vowel_identity (a/i/u/e/o):
  5 render trials  = c3_120/render_c3_120_{v}.wav   (production renders)
  5 REAL anchors   = c3_120/real_c3_120_{v}.wav     (real speech @120, truth known)

Diagnostic only — no gate verdict, bar unmoved. Shuffled (seed 20261008).

Writes:
  rq_gt_pair/c3_120_anchor/g1c_c3_120_anchor.html
  rq_gt_pair/c3_120_anchor/g1c_c3_120_anchor_keys.json
  rq_g1c_c3_120_anchor_ready_out.json

Run:  python -X utf8 g1c_c3_120_anchor_build.py
"""
from __future__ import annotations

import json
import os
import random
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "c3_120")
OUTDIR = os.path.join(GT, "c3_120_anchor")
OUT = os.path.join(BASE, "rq_g1c_c3_120_anchor_ready_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
SEED = 20261008


def main() -> int:
    os.makedirs(OUTDIR, exist_ok=True)
    rng = random.Random(SEED)
    trials = []
    for kind, prefix, source in (
        ("render", "render_c3_120", "render_120"),
        ("real", "real_c3_120", "real_120"),
    ):
        for v in VOWELS:
            src = os.path.join(PKG, f"{prefix}_{v}.wav")
            if not os.path.exists(src):
                print("MISSING", src)
                return 1
            trials.append({
                "trial_id": f"anchor_{kind}_{v}",
                "type": "vowel_identity",
                "question": "Which vowel do you hear? (@120 Hz)",
                "audio": os.path.relpath(src, OUTDIR).replace("\\", "/"),
                "options": VOWELS,
                "answer_key": v,
                "phoneme": v,
                "stimulus_kind": kind,
                "source": source,
            })
    rng.shuffle(trials)

    rows_html = []
    for i, t in enumerate(trials):
        opts = "".join(
            f"<label><input type='radio' name='q{i}' value='{o}'> {o}</label> "
            for o in t["options"])
        rows_html.append(
            f"<div class='trial' data-i='{i}'>"
            f"<p><b>{t['trial_id']}</b> — {t['question']}</p>"
            f"<audio controls src=\"{t['audio']}\"></audio>"
            f"<div class='opts'>{opts}</div></div>")

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>C3_120 anchor diagnostic</title>
<style>
body{{font-family:sans-serif;max-width:720px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.opts label{{margin-right:12px;}}
</style></head><body>
<h1>C3_120 anchor diagnostic — e-attraction check (option C)</h1>
<p><b>type:</b> vowel identity · <b>all stimuli @120 Hz</b> · renders and
REAL speech mixed · <b>diagnostic only</b> (no gate verdict)</p>
<p>Task: identify the vowel you hear. Answer by first impression.</p>
{''.join(rows_html)}
<button onclick="exportJSON()">Export answers</button>
<script>
function exportJSON(){{
  const answers=[];
  document.querySelectorAll('.trial').forEach(d=>{{
    const i=+d.dataset.i;
    const sel=d.querySelector('input:checked');
    answers.push({{trial_index:i, answer: sel?sel.value:null}});
  }});
  const blob=new Blob([JSON.stringify({{
    answers, ts:new Date().toISOString(), semantic:'ANCHOR_DIAGNOSTIC'
  }},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_c3_120_anchor_answers.json'; a.click();
}}
</script>
</body></html>"""
    with open(os.path.join(OUTDIR, "g1c_c3_120_anchor.html"), "w",
              encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(OUTDIR, "g1c_c3_120_anchor_keys.json"), "w",
              encoding="utf-8") as f:
        json.dump({"seed": SEED, "semantic_label": "ANCHOR_DIAGNOSTIC",
                   "trials": trials}, f, indent=1, ensure_ascii=False)
    payload = {
        "gate": "C3_120 anchor diagnostic sheet readiness (option C)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_trials": len(trials),
        "groups": {"real_120": 5, "render_120": 5},
        "design_doc": ("docs/design/"
                       "DSS_G1C_C3_120_Anchor_Diagnostic_2026-10-04.md"),
        "html": "rq_gt_pair/c3_120_anchor/g1c_c3_120_anchor.html",
        "PASS": len(trials) == 10,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("anchor trials", len(trials), "->", payload["html"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
