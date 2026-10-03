# -*- coding: utf-8 -*-
"""rq_g1c_c3new_build: G1-C C3_new — articulation / phoneme-agreement sheet.

Semantic split (DSS_G1C_C3_Semantic_Revision…):
  A. Articulation / Identity  → production for executable phoneme
     C3_new = intended-phoneme agreement ≥ 0.8 (matched), NOT "who is human"
  B. Realism diagnostic (old which-real / R1) → progress curve only

This builder makes the C3_new listening sheet:
  - matched conditions (natural F0 + @120 families already in rq_gt_pair / c3)
  - trial type = vowel_identity (pick a/i/u/e/o)
  - bar = 0.8 (UNCHANGED)
  - semantic_label = ARTICULATION_IDENTITY

Forbidden: bar change · render→real as PASS · β-for-C3 · centroid lever.

Writes:
  rq_gt_pair/c3new/g1c_c3new.html
  rq_gt_pair/c3new/g1c_c3new_keys.json
  rq_g1c_c3new_ready_out.json

Run:  python -X utf8 rq_g1c_c3new_build.py
"""
from __future__ import annotations

import json
import os
import random
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

GT = os.path.join(BASE, "rq_gt_pair")
C3 = os.path.join(GT, "c3")
C3NEW = os.path.join(GT, "c3new")
OUT = os.path.join(BASE, "rq_g1c_c3new_ready_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
BAR = 0.8
SEED = 20261006
SEMANTIC = "ARTICULATION_IDENTITY"


def have(path):
    return os.path.exists(path)


def main() -> int:
    os.makedirs(C3NEW, exist_ok=True)
    rng = random.Random(SEED)

    # prefer matched c3 renders; fall back to rq_gt_pair renders
    trials = []
    for v in VOWELS:
        c3r = os.path.join(C3, f"render_c3_{v}.wav")
        r120 = os.path.join(GT, f"render_{v}_f0120.wav")
        fn = f"render_c3_{v}.wav" if have(c3r) else f"render_{v}_f0120.wav"
        src = c3r if have(c3r) else r120
        if not have(src):
            continue
        # copy reference into c3new via relative href from parent
        trials.append({
            "trial_id": f"c3new_{v}",
            "type": "vowel_identity",
            "question": f"Which vowel do you hear? (intended phoneme agreement)",
            "audio": os.path.relpath(src, C3NEW).replace("\\", "/"),
            "options": VOWELS,
            "answer_key": v,
            "phoneme": v,
            "source": "c3_matched" if "c3" in fn else "render_120",
        })

    # also include @120 family explicitly tagged
    for v in VOWELS:
        r120 = os.path.join(GT, f"render_{v}_f0120.wav")
        if have(r120) and not any(t["phoneme"] == v and t["source"] == "render_120"
                                  for t in trials):
            trials.append({
                "trial_id": f"c3new_{v}_120",
                "type": "vowel_identity",
                "question": "Which vowel do you hear? (@120 render)",
                "audio": os.path.relpath(r120, C3NEW).replace("\\", "/"),
                "options": VOWELS,
                "answer_key": v,
                "phoneme": v,
                "source": "render_120",
            })

    rng.shuffle(trials)

    rows_html = []
    for i, t in enumerate(trials):
        opts = "".join(
            f"<label><input type='radio' name='q{i}' value='{o}'> {o}</label> "
            for o in t["options"]
        )
        rows_html.append(
            f"<div class='trial' data-i='{i}'>"
            f"<p><b>{t['trial_id']}</b> — {t['question']}</p>"
            f"<audio controls src=\"{t['audio']}\"></audio>"
            f"<div class='opts'>{opts}</div></div>"
        )

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>G1-C C3_new articulation</title>
<style>
body{{font-family:sans-serif;max-width:720px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.opts label{{margin-right:12px;}}
</style></head><body>
<h1>G1-C C3_new — Articulation / phoneme-agreement</h1>
<p><b>semantic_label:</b> {SEMANTIC} · <b>bar:</b> {BAR} (unchanged)</p>
<p>Task: identify the <b>intended phoneme</b> (vowel identity).
This is <b>not</b> “which recording is human”. Realism which-real is a
separate diagnostic (REALISM_TASK).</p>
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
    answers, ts:new Date().toISOString(), semantic:'{SEMANTIC}'
  }},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='g1c_c3new_answers.json'; a.click();
}}
</script>
</body></html>
"""
    with open(os.path.join(C3NEW, "g1c_c3new.html"), "w", encoding="utf-8") as f:
        f.write(html)
    keys = {"seed": SEED, "semantic_label": SEMANTIC, "bar": BAR, "trials": trials}
    with open(os.path.join(C3NEW, "g1c_c3new_keys.json"), "w", encoding="utf-8") as f:
        json.dump(keys, f, indent=1, ensure_ascii=False)

    payload = {
        "gate": "G1-C C3_new articulation sheet readiness",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "semantic_label": SEMANTIC,
        "bar": BAR,
        "bar_unchanged": True,
        "task": "intended-phoneme agreement (vowel identity), NOT which-is-human",
        "n_trials": len(trials),
        "html": "rq_gt_pair/c3new/g1c_c3new.html",
        "keys": "rq_gt_pair/c3new/g1c_c3new_keys.json",
        "historical_which_real": {
            "label": "REALISM_TASK",
            "scores_preserved": True,
            "note": "no retroactive re-grade",
        },
        "forbidden": [
            "bar change", "render→real as PASS", "β-for-C3",
            "centroid lever", "AcousticState/P1/targets reopen", "early SING-2",
        ],
        "next": "human C3_new listen → score → C1–C8 articulation suite",
        "PASS": len(trials) > 0,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("c3new trials", len(trials), "->", payload["html"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
