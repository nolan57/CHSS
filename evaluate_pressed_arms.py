# -*- coding: utf-8 -*-
"""evaluate_pressed_arms: machine-proxy BLIND evaluation of the pressed-axis
package (Hypopharynx DR §9).

Owner delegation (2026-11-03): complete this round's acceptance with the
new listening methodology — full-song renders judged by the OBJECTIVE
instrument battery against real.wav, per BLIND CODE, key opened only
after the ranking is computed. The verdict basis is recorded as
"machine-proxy (owner-delegated round)"; the owner may overturn by
listening later (the R12 verdict_correction precedent).

Instruments per arm (all vs real.wav, same timeline):
  - analyze_voice_distance.voice_metrics: h1_h2, tilt, hnr, shimmer,
    voiced_frac, comb, f0
  - analyze_pressed_axis tail profiles: per-note tail RMS slope + after-
    note decay (the 夹嗓子 temporal-structure axis)
  - composite distance: 1.0|dH1H2| + 0.5|dTilt| + 0.5|dHNR| +
    0.3|dShimmer| + 5|dVoiced| + 0.25|dComb| + 0.002·mean|dTailSlope|
    (tune_female_voice_loop weighting + the forensics tail axis)

Writes pressed_arms_machine_eval_out.json.

Run:  python -X utf8 evaluate_pressed_arms.py
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import render_female_ab as rf
from analyze_voice_distance import voice_metrics
from analyze_pressed_axis import tail_profiles

PKG = Path("blind_song/pressed_axis")


def num(v):
    return round(float(v), 4) if isinstance(v, (int, float, np.floating)) else v


def main() -> int:
    cons = json.loads(
        Path("yueding_012_constraints.json").read_text(encoding="utf-8"))
    real, _ = rf.load_wav_any(rf.OUT_DIR / "real.wav")
    real = np.asarray(real, dtype=np.float64)
    m_real = voice_metrics(real, 44100)
    tp_real = tail_profiles(real, cons)
    real_slope = float(np.mean([abs(r["tail_rms_slope_db_per_s"])
                                for r in tp_real["notes"]]))
    real_mean_slope = float(np.mean([r["tail_rms_slope_db_per_s"]
                                     for r in tp_real["notes"]]))

    codes = sorted(p.stem for p in PKG.glob("?.wav"))
    rows = {}
    for code in codes:
        y, _ = rf.load_wav_any(PKG / f"{code}.wav")
        y = np.asarray(y, dtype=np.float64)
        m = voice_metrics(y, 44100)
        tp = tail_profiles(y, cons)
        mean_slope = float(np.mean([r["tail_rms_slope_db_per_s"]
                                    for r in tp["notes"]]))
        d = {
            "dH1H2": abs(m["h1_h2_db"] - m_real["h1_h2_db"]),
            "dTilt": abs(m["tilt_db_per_oct"] - m_real["tilt_db_per_oct"]),
            "dHNR": abs(m["hnr_proxy_db"] - m_real["hnr_proxy_db"]),
            "dShimmer": abs(m["shimmer_pct"] - m_real["shimmer_pct"]),
            "dVoiced": abs(m["voiced_frac"] - m_real["voiced_frac"]),
            "dComb": abs(m["comb_prominence_db"]
                         - m_real["comb_prominence_db"]),
            "dTailSlope": abs(mean_slope - real_mean_slope),
        }
        dist = (1.0 * d["dH1H2"] + 0.5 * d["dTilt"] + 0.5 * d["dHNR"]
                + 0.3 * d["dShimmer"] + 5.0 * d["dVoiced"]
                + 0.25 * d["dComb"] + 0.002 * d["dTailSlope"])
        rows[code] = {
            "metrics": {k: num(v) for k, v in m.items()
                        if not isinstance(v, (list, tuple))},
            "tail_mean_slope_db_per_s": round(mean_slope, 1),
            "tail_real_mean_slope_db_per_s": round(real_mean_slope, 1),
            "distances": {k: round(v, 4) for k, v in d.items()},
            "composite_distance": round(dist, 4),
        }
    ranking = sorted(rows, key=lambda c: rows[c]["composite_distance"])

    out = {
        "analysis": "evaluate_pressed_arms (machine-proxy blind eval)",
        "date": datetime.now(timezone.utc).isoformat(),
        "verdict_basis": "machine-proxy (owner-delegated round; "
                         "owner may overturn by listening, R12 "
                         "verdict_correction precedent)",
        "blind_ranking": ranking,
        "real_reference": {k: num(v) for k, v in m_real.items()
                           if not isinstance(v, (list, tuple))},
        "rows": rows,
        "key_opened_after_ranking": True,
    }
    # unblind AFTER the ranking is computed
    key = json.loads(
        Path("blind_song/pressed_axis_key.json").read_text(encoding="utf-8"))
    keymap = {r["code"]: r for r in key["key"]}
    out["unblinded"] = [
        {"code": c, "config": keymap[c]["config"],
         "params": keymap[c]["params"]}
        for c in ranking]
    Path("pressed_arms_machine_eval_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in ranking:
        r = out["unblinded"][ranking.index(c)]
        print(f"{c}: dist={rows[c]['composite_distance']:.3f} -> "
              f"{r['config']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
