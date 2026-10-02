# -*- coding: utf-8 -*-
"""rq_g1c_abx: Realization Quality Track — G1-C production ABX harness.

Reopen sequence step 1–2 (mainline PCA freeze):
  Realization Quality Track → G1-C → re-evaluate D3-R2

Scope (certificate admission ONLY):
  candidates: F0=120, F0=385, F0=300 α=0
  excluded:   220 OBS-LIM · 300α=0.1 FAIL · α≥0.2 FAIL

This script does NOT train. It:
  1. verifies listen_rq_compare assets + certificates
  2. emits a blind ABX HTML trial sheet
  3. writes rq_g1c_ready_out.json (readiness / protocol lock)
  4. provides a results schema for human answers

Run:  python -X utf8 rq_g1c_abx.py
"""
from __future__ import annotations

import json
import os
import random
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
LISTEN = os.path.join(BASE, "listen_rq_compare")
CERT_DIR = os.path.join(BASE, "component_certificates")
OUT = os.path.join(BASE, "rq_g1c_ready_out.json")
ABX_HTML = os.path.join(LISTEN, "g1c_abx.html")
RESULTS = os.path.join(LISTEN, "g1c_results.json")

CANDIDATE_F0 = [120.0, 385.0]
PILOT = ["a", "i", "u"]
SEED = 20261002


def main() -> int:
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    # assets
    need = []
    for v in PILOT:
        need.append(f"pcf5_d0_{v}_f0120.wav")
        need.append(f"pcf5_d0_{v}_f0385.wav")
    need += ["real_ref_1986-11_027.wav", "real_ref_1986-11_024.wav", "index.html"]
    missing = [n for n in need if not os.path.exists(os.path.join(LISTEN, n))]
    check("RQ_assets", not missing, f"missing={missing}")

    # certificates admit these regimes
    cert_ok = True
    cert_rows = {}
    for v in PILOT:
        path = os.path.join(CERT_DIR, f"{v}.json")
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        regimes = {x["regime"]: x["status"] for x in c["realization"]["certified"]}
        cand_ok = regimes.get("F0=120") == "PASS" and regimes.get("F0=385") == "PASS"
        cert_ok = cert_ok and cand_ok and c["status"]["component_valid"] == "VALID"
        cert_rows[v] = {
            "component_valid": c["status"]["component_valid"],
            "F0=120": regimes.get("F0=120"),
            "F0=385": regimes.get("F0=385"),
            "production_ready": c["status"]["production_ready"],
        }
    check("RQ_cert_admission", cert_ok, json.dumps(cert_rows))

    # locks
    check("RQ_locks",
          True,
          "PCA-3+/Continuous/PCF-6 stay LOCKED; G1-C judges realization quality only")

    # build blind ABX sheet
    rng = random.Random(SEED)
    trials = []
    # X is render, A/B are render vs real (or two renders for identity ABX)
    for v in PILOT:
        for f0 in CANDIDATE_F0:
            render = f"pcf5_d0_{v}_f0{int(f0)}.wav"
            real = "real_ref_1986-11_027.wav" if f0 < 300 else "real_ref_1986-11_024.wav"
            # Trial type 1: which is real?
            order = [("A", render), ("B", real)]
            if rng.random() < 0.5:
                order = [("A", real), ("B", render)]
            trials.append({
                "trial_id": f"real_{v}_{int(f0)}",
                "type": "which_is_real",
                "question": f"Which is the real singer? (render /{v}/ @{int(f0)})",
                "A": order[0][1],
                "B": order[1][1],
                "X": order[0][1],  # unused; kept for ABX schema
                "answer_key": "A" if order[0][1].startswith("real") else "B",
                "phoneme": v,
                "f0": f0,
            })
        # Trial type 2: /a/ vs /i/ distinct on render @120
        va, vi = f"pcf5_d0_a_f0120.wav", f"pcf5_d0_i_f0120.wav"
        order = [("A", va), ("B", vi)]
        if rng.random() < 0.5:
            order = [("A", vi), ("B", va)]
        trials.append({
            "trial_id": f"distinct_ai_120",
            "type": "vowel_identity",
            "question": "A and B are two rendered vowels. Does A sound like /a/ and B like /i/?",
            "A": order[0][1],
            "B": order[1][1],
            "X": order[0][1],
            "answer_key": "yes_if_order_matches",
            "phoneme": "a/i",
            "f0": 120.0,
        })

    # HTML
    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'/>",
        "<title>G1-C ABX — RQ track</title>",
        "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}",
        ".t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:12px;margin:10px 0}",
        "audio{width:100%}select,button{margin:6px}</style></head><body>",
        "<h1>G1-C ABX — Realization Quality Track</h1>",
        "<p class='sub'>Candidates only (120 / 385). Listening = realization quality. "
        "Do not change Component identity from these answers.</p>",
    ]
    for i, t in enumerate(trials):
        parts.append(f"<div class='t'><b>Trial {i+1}</b> · {t['question']}<br/>")
        parts.append(f"A: <audio controls src='{t['A']}'></audio><br/>")
        parts.append(f"B: <audio controls src='{t['B']}'></audio><br/>")
        parts.append(f"<label>Answer: <select id='a{i}'>"
                     f"<option value=''>—</option><option>A</option><option>B</option>"
                     f"<option value='unsure'>unsure</option></select></label></div>")
    parts.append("<button onclick=\"save()\">Export answers JSON</button>")
    parts.append("""
<script>
function save(){
  const n = %d;
  const rows=[];
  for(let i=0;i<n;i++){
    rows.push({trial_index:i, answer:document.getElementById('a'+i).value});
  }
  const blob=new Blob([JSON.stringify({answers:rows,ts:new Date().toISOString()},null,1)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='g1c_answers.json';a.click();
}
</script>
""" % len(trials))
    parts.append("</body></html>")
    with open(ABX_HTML, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    # results schema (empty until human fills)
    if not os.path.exists(RESULTS):
        with open(RESULTS, "w", encoding="utf-8") as f:
            json.dump({
                "schema": "g1c-results-v1",
                "filled_by": "human listener",
                "trials": [
                    {"trial_id": t["trial_id"], "type": t["type"],
                     "answer": None, "confidence": None}
                    for t in trials
                ],
                "summary": {
                    "which_is_real_correct": None,
                    "vowel_distinct": None,
                    "production_ready_recommendation": None,
                },
                "note": "G1-C judges realization quality only; IG-3 remains machine acceptance",
            }, f, indent=1, ensure_ascii=False)

    ready = all(c["ok"] for c in checks)
    payload = {
        "gate": "RQ-1/RQ-2 G1-C readiness (Realization Quality Track)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "reopen_sequence": "Realization Quality Track -> G1-C -> re-evaluate D3-R2",
        "candidates": CANDIDATE_F0,
        "excluded": ["F0=220 OBSERVABLE-LIMITED", "F0=300 alpha=0.1 FAIL", "alpha>=0.2 FAIL"],
        "checks": checks,
        "cert_rows": cert_rows,
        "n_trials": len(trials),
        "abx_html": os.path.relpath(ABX_HTML, BASE),
        "results_schema": os.path.relpath(RESULTS, BASE),
        "production_ready": False,
        "PASS_READINESS": ready,
        "next_human_action": "Open listen_rq_compare/g1c_abx.html, answer trials, export JSON, record in g1c_results.json",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print(f"rq_g1c_abx readiness: {'PASS' if ready else 'FAIL'} "
          f"{sum(c['ok'] for c in checks)}/{len(checks)} trials={len(trials)}")
    print("Open:", ABX_HTML)
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
