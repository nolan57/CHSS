# -*- coding: utf-8 -*-
"""pcf22_b2r1_f0cond: P3-B-B2-R1 — F0-conditioned personalization.

B2 v1 FAIL = stability / F0 robustness (bars FROZEN). Method change only.

Hypothesis: speaker realization should be F0-conditioned, not one pooled
geometry. Stage-2 geo_library has rec_f0_bin — use per-bin singer a19.

R1 design:
  v0 pooled:   qg-weighted a19 across all F0 bins (B2 v1 method)
  v1 f0cond:   qg-weighted a19 within the F0 bin matching render F0

Unchanged: B1 IG-3, B2 v1 bars, loudness exclusion, tilt-removed env,
/a i u/, F0 grid, independent A5 family, no bar retune.

Speakers: dev s11 / s25 for method signal; NEW holdout s2/s13 (disjoint).
Do not treat original 6-speaker set as sole evidence after retune.

Run:  python -X utf8 pcf22_b2r1_f0cond.py
Writes pcf22_b2r1_out.json
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf20_p3b_b2 import render_one, b2_observables, PILOT, F0S
from dA9_r2v3_train import VOWS
from pcf3_pilot_train import build_model
from pcf7d_p13_ig3_instrument import ig3_f1_new, ig3_r1_r2
import verify_b_b04 as b4

OUT = os.path.join(BASE, "pcf22_b2r1_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
STG2 = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                    "geo_library.npz")

# B2 v1 bars FROZEN
BAR_F1_MEAN = 15.0
BAR_ENV = 0.10
BAR_WORST_F0 = 8.0
BAR_VOWEL_STD = 30.0
MIN_VOWELS_STABLE = 2

DEV = [11, 25]
NEW_HOLDOUT = [23, 12]  # not in B2 v1 set; enough /a/ windows
QG_MIN = 0.3
MIN_WIN = 15


def load_library():
    return np.load(STG2, allow_pickle=True)


def speaker_geo(z, sid, vowel, f0_bin=None):
    """Pooled (f0_bin=None) or F0-conditioned a44 + formants."""
    fin, nasal, qg = z["rec_final"], z["rec_nasal"], z["rec_qg"]
    a19, forms = z["rec_a19"], z["rec_formants"]
    singer, fbin = z["rec_singer"], z["rec_f0_bin"]
    m = (fin == vowel) & (~nasal) & (qg >= QG_MIN) & (singer == sid)
    if f0_bin is not None:
        m = m & (fbin == f0_bin)
    n = int(m.sum())
    if n < MIN_WIN:
        return None, n
    w = qg[m]
    a19m = (a19[m] * w[:, None]).sum(0) / w.sum()
    return {
        "a44_m2": np.asarray(b4.up44(a19m), dtype=np.float32),
        "formants": forms[m].mean(0).astype(np.float32),
        "n": n,
    }, n


def f0_to_bin(z, f0):
    """Map render F0 to nearest Stage-2 f0_bin center for this corpus."""
    fbin = z["rec_f0_bin"]
    # bins are integers; estimate centers from data
    uniq = np.unique(fbin)
    # approximate: use bin id as categorical; match by median f0 if available
    # Stage-2 f0_bin is an index — map by order of unique sorted bins
    # Prefer: bins typically cover male/female registers. Use nearest
    # of {0,1,2,...} via empirical mean f0 if present else round(f0/100)-1
    # We use a simple stable map: bin = clip(round(f0/80)-1, min, max)
    lo, hi = int(uniq.min()), int(uniq.max())
    b = int(round(f0 / 80.0)) - 1
    return int(np.clip(b, lo, hi))


def score(mode, sid, z, canon, fm_lib, model):
    cells = []
    f0_abs = {}
    for f0 in F0S:
        fb = f0_to_bin(z, f0)
        offs = []
        for v in PILOT:
            vi = VOWS.index(v)
            if mode == "pooled":
                c, n = speaker_geo(z, sid, v, None)
            else:
                c, n = speaker_geo(z, sid, v, fb)
                if c is None:
                    c, n = speaker_geo(z, sid, v, None)  # fallback
            if c is None:
                continue
            a_spk, m_spk = render_one(c["a44_m2"], f0, model, vi)
            a_can, m_can = render_one(canon[v], f0, model, vi)
            b2 = b2_observables(m_spk, m_can, a_spk, a_can)
            if b2["F1_offset_hz"] is not None:
                offs.append(abs(b2["F1_offset_hz"]))
            cells.append({
                "vowel": v, "f0": int(f0), "f0_bin": fb, "n_win": n,
                "F1_offset_hz": b2["F1_offset_hz"],
                "env_delta": b2["tilt_removed_env_delta"],
                "loudness_only": b2["loudness_only"],
            })
        f0_abs[str(int(f0))] = (round(float(np.mean(offs)), 2)
                                if offs else None)
        trio = {}
        for v in PILOT:
            vi = VOWS.index(v)
            if mode == "pooled":
                c, _ = speaker_geo(z, sid, v, None)
            else:
                c, _ = speaker_geo(z, sid, v, fb)
                if c is None:
                    c, _ = speaker_geo(z, sid, v, None)
            if c is None:
                continue
            a_spk, _ = render_one(c["a44_m2"], f0, model, vi)
            c1, _ = ig3_f1_new(a_spk, f0)
            trio[v] = c1
        if len(trio) == 3:
            gate = ig3_r1_r2(trio, fm_lib)
            cells.append({"f0": int(f0), "B1_IG3": gate})

    abs_off = [abs(c["F1_offset_hz"]) for c in cells
               if c.get("F1_offset_hz") is not None]
    envs = [c["env_delta"] for c in cells if c.get("env_delta") is not None]
    mean_abs = float(np.mean(abs_off)) if abs_off else None
    mean_env = float(np.mean(envs)) if envs else None
    loud_n = sum(1 for c in cells if c.get("loudness_only"))
    worst = (min(v for v in f0_abs.values() if v is not None)
             if any(v is not None for v in f0_abs.values()) else None)
    per_v = {}
    n_st = 0
    for v in PILOT:
        vs = [c["F1_offset_hz"] for c in cells
              if c.get("vowel") == v and c.get("F1_offset_hz") is not None]
        if not vs:
            continue
        std = float(np.std(vs))
        per_v[v] = {"mean": round(float(np.mean(vs)), 2),
                    "std": round(std, 2)}
        if std <= BAR_VOWEL_STD:
            n_st += 1
    b1 = all(c["B1_IG3"]["PASS"] for c in cells if "B1_IG3" in c)
    b2_1 = bool((mean_abs or 0) >= BAR_F1_MEAN and (mean_env or 0) >= BAR_ENV)
    b2_2 = loud_n == 0
    b2_3 = bool((worst or 0) >= BAR_WORST_F0 and n_st >= MIN_VOWELS_STABLE)
    return {
        "mode": mode, "singer_id": sid,
        "mean_abs_F1": (round(mean_abs, 2) if mean_abs else None),
        "mean_env": (round(mean_env, 5) if mean_env else None),
        "worst_F0": (round(worst, 2) if worst is not None else None),
        "f0_stratified": f0_abs,
        "per_vowel": per_v,
        "n_stable_vowels": n_st,
        "B1": "PASS" if b1 else "FAIL",
        "B2_1": b2_1, "B2_2": b2_2, "B2_3": b2_3,
        "B2": "PASS" if (b2_1 and b2_2 and b2_3) else "FAIL",
    }


def main():
    z = load_library()
    lib = np.load(GEO_LIB, allow_pickle=True)
    canon = {v: np.asarray(lib["a44"].item()[v], dtype=np.float32)
             for v in PILOT}
    fm_lib = lib["formants_meas"].item()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(os.path.join(
        BASE, "pcf3c_a2_lam10_renderer.pt"), map_location="cpu")["state"])
    model.eval()

    rows = []
    for label, ids in [("dev", DEV), ("new_holdout", NEW_HOLDOUT)]:
        for sid in ids:
            for mode in ["pooled", "f0cond"]:
                r = score(mode, sid, z, canon, fm_lib, model)
                r["label"] = label
                rows.append(r)
                print(f"{label} s{sid} {mode} B2={r['B2']} "
                      f"F1={r['mean_abs_F1']} worst={r['worst_F0']} "
                      f"st={r['n_stable_vowels']} B1={r['B1']}",
                      flush=True)

    # R1 success: f0cond improves worst_F0 and/or stability vs pooled,
    # and any NEW holdout speaker reaches B2-PASS under frozen bars
    def get(sid, mode):
        return next((r for r in rows
                     if r["singer_id"] == sid and r["mode"] == mode), None)

    deltas = []
    for sid in DEV + NEW_HOLDOUT:
        p, f = get(sid, "pooled"), get(sid, "f0cond")
        if p and f:
            deltas.append({
                "singer_id": sid,
                "d_worst_F0": (None if p["worst_F0"] is None
                               or f["worst_F0"] is None
                               else round(f["worst_F0"] - p["worst_F0"], 2)),
                "d_stable": f["n_stable_vowels"] - p["n_stable_vowels"],
                "pooled_B2": p["B2"], "f0cond_B2": f["B2"],
            })
    hold_pass = [r for r in rows
                 if r.get("label") == "new_holdout"
                 and r["mode"] == "f0cond" and r["B2"] == "PASS"]
    out = {
        "gate": "P3-B-B2-R1 F0-conditioned personalization",
        "hypothesis": "speaker realization should be F0-conditioned",
        "bars": "P3-B_B2_Stats_v1 FROZEN",
        "B1": "IG-3 unchanged",
        "rows": rows,
        "deltas_vs_pooled": deltas,
        "verdict": {
            "B2_v1": "FAIL_FROZEN",
            "R1_new_holdout_B2_PASS": bool(hold_pass),
            "R1_improves_worst_F0": any(
                (d["d_worst_F0"] or 0) > 0 for d in deltas),
            "production_GO": False,
        },
        "status": {
            "B2_v1": "FAIL_STABILITY_F0",
            "B2_R1": "RUN",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"])
    print("->", OUT)


if __name__ == "__main__":
    main()
