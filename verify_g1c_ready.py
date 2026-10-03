# -*- coding: utf-8 -*-
"""verify_g1c_ready: G1-C perceptual package readiness (Thread B).

Independent of P0/P1. Validates listening assets exist and are continuous
44.1 kHz Runtime-path renders. Human listening is OUT OF SCOPE for this gate.

Writes verify_g1c_ready_out.json

Run:  python -X utf8 verify_g1c_ready.py
"""
from __future__ import annotations

import json
import os
import sys
import wave
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

GT = os.path.join(BASE, "rq_gt_pair")
OUT = os.path.join(BASE, "verify_g1c_ready_out.json")
PILOT = ["a", "i", "u", "e", "o"]
F0S = [120, 385]


def wav_info(path, kind="render"):
    try:
        with wave.open(path, "rb") as w:
            sr = w.getframerate()
            n = w.getnframes()
            ok_sr = (sr == 44100) if kind == "render" else (sr in (44100, 48000))
            return {
                "sr": sr,
                "n": n,
                "sec": round(n / max(1, sr), 3),
                "ch": w.getnchannels(),
                "ok": bool(ok_sr and n > 4410),
            }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": repr(e)}


def main() -> int:
    rows = []
    missing = []
    for v in PILOT:
        real = os.path.join(GT, f"real_{v}.wav")
        if not os.path.exists(real):
            missing.append(f"real_{v}.wav")
        rows.append({"kind": "real", "id": f"real_{v}",
                     "info": wav_info(real, kind="real") if os.path.exists(real)
                     else {"ok": False}})
        for f0 in F0S:
            name = f"render_{v}_f0{f0}.wav"
            p = os.path.join(GT, name)
            if not os.path.exists(p):
                missing.append(name)
            rows.append({"kind": "render", "id": name,
                         "info": wav_info(p) if os.path.exists(p) else {"ok": False}})

    html = os.path.join(GT, "g1c_v2.html")
    keys = os.path.join(GT, "g1c_v2_keys.json")
    n_ok = sum(1 for r in rows if r["info"].get("ok"))
    assets_ok = not missing and n_ok == len(rows)
    html_ok = os.path.exists(html)
    keys_ok = os.path.exists(keys)

    # Runtime-path audition (secondary package)
    aud = os.path.join(BASE, "audition_runtime", "manifest.json")
    aud_ok = os.path.exists(aud)
    if aud_ok:
        aman = json.load(open(aud, encoding="utf-8"))
        aud_n = aman.get("n_files", 0)
    else:
        aud_n = 0

    payload = {
        "gate": "G1-C perceptual package readiness (Thread B)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "independent_of_P0_P1": True,
        "purpose": (
            "Validate AcousticState → Realization → 44.1 kHz is ready for "
            "human G1-C. Does NOT replace listening."
        ),
        "assets": {
            "n_rows": len(rows),
            "n_ok": n_ok,
            "missing": missing,
            "rows": rows,
            "html": html_ok,
            "keys": keys_ok,
        },
        "runtime_audition": {
            "manifest": aud_ok,
            "n_files": aud_n,
            "path": "audition_runtime/ (Primitive→Trajectory→KLRenderer)",
        },
        "anchors": {
            "a_at_120": "key anchor (not the whole G1-C set)",
            "set": "a/i/u/e/o × 120/385 + real references",
        },
        "status": "READY_FOR_HUMAN_LISTENING" if (assets_ok and html_ok and keys_ok)
                  else "NOT_READY",
        "human_listening": "OPEN",
        "PASS": bool(assets_ok and html_ok and keys_ok),
        "note": (
            "Serve via local HTTP (e.g. python -m http.server) so audio tags "
            "work; file:// greys some players."
        ),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("ready", payload["status"], "assets", n_ok, "/", len(rows),
          "missing", missing)
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
