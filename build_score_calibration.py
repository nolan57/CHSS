"""ENG-CTRL-05 Stage 4: v2 calibration groundwork (NOT gating score-interp v1).

Granularity reality check (2026-09-19):
  * OpenSinger .lab files carry NO timestamps (plain phoneme sequences), so
    per-phoneme frame alignment is impossible — this script uses a UNIFORM
    split approximation (phoneme k of N covers frames [k/N, (k+1)/N)) and
    registers it as a PROXY.
  * OpenCPOP carries note timing but its ann JSONs have no 6D controls, so
    note-level statistics cover score STRUCTURE only (pitch/duration
    distributions), not expression.
  * No tone labels anywhere (OpenSinger phonemes are toneless).

Outputs score_calibration.json:
  final_class: per initial/final-class frame stats over the 5 expression
    dims (omega stored as frac), mean/std/count + covering flag (n >= 200)
  note_structure: OpenCPOP pitch/duration distributions
  sampled utterances count + proxy caveats.
"""
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_interpreter import FINALS, final_openness  # noqa: E402

BASE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_N = 2000
MIN_FRAMES = 200


def main():
    anns = sorted(glob.glob(os.path.join(
        BASE, "data_pipeline", "data02_out_opensinger", "ann", "*.json")))
    rng = np.random.RandomState(42)
    pick = rng.choice(len(anns), size=min(SAMPLE_N, len(anns)),
                      replace=False)
    bins = {}
    n_used = 0
    for i in pick:
        with open(anns[i], encoding="utf-8") as f:
            d = json.load(f)
        ctl = np.asarray(d.get("controls"), dtype=np.float64)
        phns = d.get("phonemes") or []
        if ctl.ndim != 2 or ctl.shape[1] != 6 or not phns:
            continue
        T = ctl.shape[0]
        # convert omega (physical) -> frac for statistics
        expr = ctl[:, 1:].copy()
        expr[:, 3] = np.clip((ctl[:, 4] - 0.0785) / 1.0996, 0.0, 1.0)
        # uniform-split proxy: phoneme k covers frames [k/N*T, (k+1)/N*T)
        n_p = len(phns)
        for p_idx, phn in enumerate(phns):
            # OpenSinger .lab tokens: initials and finals are separate
            # tokens; a final closes a syllable — openness from the final,
            # attack/airflow context belongs to the frame range of the token
            if phn in ("SP", "AP") or phn not in FINALS:
                # still bin consonant tokens by the FOLLOWING final's class
                # is impossible without lookahead alignment — skip pure
                # consonant frames (registered proxy limitation)
                continue
            a = int(p_idx * T / n_p)
            b = max(a + 1, int((p_idx + 1) * T / n_p))
            cls = ("open" if final_openness(phn) >= 0.8 else
                   "closed" if final_openness(phn) <= 0.05 else "mid")
            bins.setdefault(cls, []).append(expr[a:b])
        n_used += 1
    out_bins = {}
    for cls, chunks in sorted(bins.items()):
        arr = np.vstack(chunks)
        out_bins[cls] = {
            "n_frames": int(arr.shape[0]),
            "mean": [round(float(x), 4) for x in arr.mean(axis=0)],
            "std": [round(float(x), 4) for x in arr.std(axis=0)],
            "covering": bool(arr.shape[0] >= MIN_FRAMES),
        }
    # dims order: [tension, airflow, larynx, omega_frac, attack]
    # OpenCPOP note-structure statistics (no controls in these anns)
    note_stats = {"n_utterances": 0, "n_notes": 0, "rest_notes": 0,
                  "pitch_midi": [], "dur_s": []}
    for p in sorted(glob.glob(os.path.join(
            BASE, "data_pipeline", "data02_out", "ann", "*.json")))[:1000]:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        note_stats["n_utterances"] += 1
        for m, s, e in zip(d["note_midi"], d["note_start_times"],
                           d["note_end_times"]):
            note_stats["n_notes"] += 1
            if float(m) <= 0:
                note_stats["rest_notes"] += 1
                continue
            note_stats["pitch_midi"].append(float(m))
            note_stats["dur_s"].append(float(e) - float(s))
    pm = np.asarray(note_stats.pop("pitch_midi"))
    pd_ = np.asarray(note_stats.pop("dur_s"))
    note_stats["pitch_midi_mean"] = round(float(pm.mean()), 2) if pm.size else None
    note_stats["pitch_midi_min"] = round(float(pm.min()), 1) if pm.size else None
    note_stats["pitch_midi_max"] = round(float(pm.max()), 1) if pm.size else None
    note_stats["dur_s_mean"] = round(float(pd_.mean()), 3) if pd_.size else None
    note_stats["dur_s_p90"] = round(float(np.percentile(pd_, 90)), 3) if pd_.size else None

    out = {"suite": "ENG-CTRL-05 v2 calibration groundwork (statistics only)",
           "date": __import__("time").strftime("%Y-%m-%d %H:%M:%S"),
           "sampled_opensinger_utterances": n_used,
           "granularity": {
               "final_class": "UNIFORM-SPLIT PROXY (OpenSinger .lab has no "
                              "timestamps) — registered limitation",
               "note_level": "OpenCPOP structure only (no 6D in these anns)",
               "tone": "no tone labels in the corpora"},
           "covering_threshold_frames": MIN_FRAMES,
           "final_class_bins": out_bins,
           "opencpop_note_structure": note_stats,
           "usage": "v2 rule-model calibration consumes final_class_bins "
                    "means ONLY for classes with covering=true; bins below "
                    "the threshold never override rule defaults"}
    with open(os.path.join(BASE, "score_calibration.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"[calib] {n_used} utterances sampled; bins:")
    for cls, b in out_bins.items():
        print(f"  {cls}: n={b['n_frames']} covering={b['covering']} "
              f"mean={b['mean']}")
    print(f"[calib] opencpop notes: {note_stats['n_notes']} "
          f"(rests {note_stats['rest_notes']}), pitch "
          f"{note_stats['pitch_midi_min']}-{note_stats['pitch_midi_max']} midi")
    return 0


if __name__ == "__main__":
    sys.exit(main())
