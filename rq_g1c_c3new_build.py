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

import argparse
import json
import os
import random
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

GT = os.path.join(BASE, "rq_gt_pair")
C3 = os.path.join(GT, "c3")
VOWELS = ["a", "i", "u", "e", "o"]
BAR = 0.8
SEED = 20261006
SEMANTIC = "ARTICULATION_IDENTITY"


def have(path):
    return os.path.exists(path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="",
                    help="package/sheet suffix, e.g. _p1 (re-run on "
                    "production-aspiration stimuli)")
    args = ap.parse_args()
    sfx = args.suffix
    C3NEW = os.path.join(GT, f"c3new{sfx}")
    OUT = os.path.join(BASE, f"rq_g1c_c3new_ready{sfx}_out.json")
    os.makedirs(C3NEW, exist_ok=True)
    rng = random.Random(SEED)

    # stimulus validity (2026-10-04): the old c3/ package is
    # INVALID_CONFOUNDED (HPS octave defect) — C3_new must use the REBUILT
    # matched packages: c3_re{suffix} (natural F0, ratio 1.0) +
    # c3_120{suffix} (both @120). Suffix selects the stimulus generation
    # (e.g. _p1 = production-aspiration re-render).
    trials = []
    for v in VOWELS:
        re_n = os.path.join(GT, f"c3_re{sfx}", f"render_c3_re{sfx}_{v}.wav")
        r120 = os.path.join(GT, f"c3_120{sfx}", f"render_c3_120{sfx}_{v}.wav")
        legacy120 = os.path.join(GT, f"render_{v}_f0120.wav")
        for src, tid, tag in (
            (re_n, f"c3new_{v}", "c3_re_natural"),
            (r120, f"c3new_{v}_120", "c3_120_matched"),
        ):
            if not have(src):
                src = legacy120 if have(legacy120) and tag == "c3_120_matched" else None
                if src is None:
                    continue
                tag = "render_120_legacy"
            trials.append({
                "trial_id": tid,
                "type": "vowel_identity",
                "question": "Which vowel do you hear? (intended phoneme agreement)",
                "audio": os.path.relpath(src, C3NEW).replace("\\", "/"),
                "options": VOWELS,
                "answer_key": v,
                "phoneme": v,
                "source": tag,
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
  a.href=URL.createObjectURL(blob); a.download='g1c_c3new{sfx}_answers.json'; a.click();
}}
</script>
</body></html>
"""
    with open(os.path.join(C3NEW, f"g1c_c3new{sfx}.html"), "w", encoding="utf-8") as f:
        f.write(html)
    keys = {"seed": SEED, "semantic_label": SEMANTIC, "bar": BAR, "trials": trials}
    with open(os.path.join(C3NEW, f"g1c_c3new{sfx}_keys.json"), "w", encoding="utf-8") as f:
        json.dump(keys, f, indent=1, ensure_ascii=False)

    payload = {
        "gate": "G1-C C3_new articulation sheet readiness",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "semantic_label": SEMANTIC,
        "bar": BAR,
        "bar_unchanged": True,
        "task": "intended-phoneme agreement (vowel identity), NOT which-is-human",
        "n_trials": len(trials),
        "html": f"rq_gt_pair/c3new{sfx}/g1c_c3new{sfx}.html",
        "keys": f"rq_gt_pair/c3new{sfx}/g1c_c3new{sfx}_keys.json",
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
