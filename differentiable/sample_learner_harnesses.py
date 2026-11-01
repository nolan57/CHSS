# -*- coding: utf-8 -*-
"""differentiable/sample_learner_harnesses.py — WP8 + WP9 (Sample Learner
Ruling 2026-11-01). Scaffolding only (R-6: build now, judge later):

  WP8  loss-weight ablation harness: the weight registry + the ablation
       run-plan generator (the loop itself is G1-gated).
  WP9  clicks-probe + A/B harness scaffolding: the isolation click
       detector (same instrument as verify_yueding_render) + the A/B
       sheet builder skeleton. Build-only; no judging happens here.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

# ---- WP8: loss-weight registry + ablation plan -------------------------
WEIGHT_REGISTRY = {
    "L_mrstft": 1.0,     # multi-resolution STFT (global envelope/brightness)
    "L_h21env": 0.5,     # envelope-referenced H2-H1 (finalized observable)
    "L_env": 0.3,        # time-domain envelope L1 (50 ms RMS)
    "L_smooth": 0.1,     # 1st/2nd derivative penalty (anti ON-discontinuity)
    "L_tilt": 0.2,       # spectral tilt 500-4000 Hz
}


def ablation_plan(weights: dict | None = None) -> list:
    """R3: every numeric weight is provisional pending ablation — generate
    the run-plan (one variant per weight perturbation, base included)."""
    w = dict(WEIGHT_REGISTRY if weights is None else weights)
    plan = [{"name": "base", "weights": dict(w)}]
    for k, v in w.items():
        for mult in (0.5, 2.0):
            variant = dict(w)
            variant[k] = round(v * mult, 3)
            plan.append({"name": f"{k}x{mult}", "weights": variant})
    return plan


# ---- WP9: clicks probe (isolation criterion, same as the gate) ---------
def click_probe(y: np.ndarray, sr: int) -> list:
    """Isolation click detector — identical criterion to
    verify_yueding_render (diff-domain isolation). Returns click sample
    indices (empty = clean)."""
    d = np.abs(np.diff(y))
    from scipy.ndimage import median_filter
    loc = median_filter(np.abs(y), size=int(0.02 * sr))
    cand = np.where((d > 6.0 * np.maximum(loc[:-1], 1e-5))
                    & (d > 0.005))[0]
    out = []
    for n in cand:
        lo = d[max(0, n - 8):max(0, n - 3)]
        hi = d[n + 4:n + 9]
        ref = max(float(lo.max()) if lo.size else 0.0,
                  float(hi.max()) if hi.size else 0.0, 1e-5)
        if d[n] > 2.0 * ref:
            out.append(int(n))
    return out


# ---- WP9: A/B sheet builder scaffold -----------------------------------
def build_ab_sheet(out_path: str, tracks: dict, title: str,
                   questions: list, round_no: int) -> str:
    """A/B harness scaffold: tracks = {label: wav filename}. Same sheet
    pattern as the audited R11/R12 rounds; questions carry the verdict
    export. Judging is the listener's; this only builds the page."""
    audio_divs = "\n".join(
        f"<div class='t'><b>{label}</b><br>"
        f"<audio controls src='{fn}'></audio></div>"
        for label, fn in tracks.items())
    qjs = json.dumps(questions, ensure_ascii=False)
    sheet = f"""<!doctype html><meta charset='utf-8'>
<title>{title}</title>
<style>body{{font:15px/1.6 system-ui;max-width:840px;margin:2em auto;padding:0 1em}}
.t{{border-top:1px solid #ddd;padding:14px 0}}audio{{width:100%}}
.ref{{background:#eef7ee;padding:8px;border-radius:6px;margin:6px 0}}</style>
<h1>{title}</h1>
{audio_divs}
<div id='q'></div><p><button onclick='ex()'>导出裁决 JSON</button></p>
<pre id='o'></pre>
<script>
var Q={qjs};
var q=document.getElementById('q');
Q.forEach(function(qq){{
 var d=document.createElement('div');d.className='t';
 var b=document.createElement('b');b.textContent=qq.q;d.appendChild(b);
 var sel=document.createElement('select');sel.id=qq.id;
 qq.opts.forEach(function(o){{var op=document.createElement('option');
   op.textContent=o;sel.appendChild(op);}});
 d.appendChild(sel);q.appendChild(d);}});
function ex(){{
 var o={{}};Q.forEach(function(qq){{o[qq.id]=document.getElementById(qq.id).value;}});
 var b=new Blob([JSON.stringify({{round:{round_no},verdicts:o}},null,1)],{{type:'application/json'}});
 var a=document.createElement('a');a.href=URL.createObjectURL(b);
 a.download='ab_round_{round_no}.json';a.click();
 document.getElementById('o').textContent='exported';}}
</script>
"""
    Path(out_path).write_text(sheet, encoding="utf-8")
    return out_path
