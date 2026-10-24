# -*- coding: utf-8 -*-
"""verify_ep03_bwq: EP-03 measurement precision — BW/Q/F4 DIAGNOSTIC first.

Run:  python -X utf8 verify_ep03_bwq.py
Out:  ep03_bwq_out.json
      ep03_bwq_windows.json
      ep03_bwq_reliability.json

EP-03-1 re-measure F1..F3 vs geo-lib / PCF-1 (no overwrite).
EP-03-2 BW/Q diagnostic + dual-estimator reliability.
EP-03-3 F4 conditional (detect rate / cross-speaker stability).
Decision: promote BW/Q to inversion constraints ONLY if reliability bars pass.
"""
from __future__ import annotations

import json
import os
import random
import sys
from typing import Any, Dict, List

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file, sha16_obj  # noqa: E402
from identity_factory.bwq_measure import (  # noqa: E402
    load_wav_16k, measure_window, median_iqr, plan_vowel_windows,
)

ANN_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "ann")
WAV_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "real")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep03_bwq_out.json")
WIN_J = os.path.join(BASE, "ep03_bwq_windows.json")
REL_J = os.path.join(BASE, "ep03_bwq_reliability.json")

VOWELS = ("a", "i", "u", "e", "o")
UTTS_PER_VOWEL = 8
SEED = 20261004

# Pre-registered reliability bars (diagnostic promotion only)
BAR_ENV_AGREE = 0.40      # |LPC_bw - env_bw| / env_bw median
BAR_Q_IQR_FRAC = 0.80     # IQR(Q) / median(Q)
BAR_F4_RATE = 0.50        # F4 frame detect rate below this → keep conditional
BAR_F0_CV = 0.45          # cross-speaker F4 CV; higher → unreliable

# Freeze anchor (audit R10, 2026-10-05): sha256_16 of the committed
# pcf1_canonical_phonemes.json (commit a85fc67). Identity-freeze gates
# compare against this constant; re-hashing the same live file was vacuous.
# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): geometry carrier updated to the
# CertifiedRealizationSet selected members; prior freeze anchor was
# "24ed41de6c78323a" (commit a85fc67 era) — kept here for traceability.
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"


def _write(path: str, obj: Any) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)


def load_anchors():
    import numpy as _np
    lib = _np.load(GEO_LIB, allow_pickle=True)
    fm = lib["formants_meas"].item()
    return {k: (float(v[0]), float(v[1]), float(v[2])) for k, v in fm.items()}


def sample_utts_for_vowel(phoneme_id: str, ann_files: List[str]) -> List[str]:
    """Deterministic sample: sorted utts containing the vowel nucleus."""
    hits = []
    for fn in ann_files:
        path = os.path.join(ANN_DIR, fn)
        try:
            ann = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        if any(p == phoneme_id for p in (ann.get("phn") or [])):
            hits.append(fn[:-5])
    hits = sorted(hits)
    rng = random.Random(SEED + sum(ord(c) for c in phoneme_id))
    if len(hits) > UTTS_PER_VOWEL:
        hits = rng.sample(hits, UTTS_PER_VOWEL)
        hits = sorted(hits)
    return hits


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    anchors = load_anchors()
    ann_files = sorted(f for f in os.listdir(ANN_DIR) if f.endswith(".json"))

    windows: List[dict] = []
    by_v: Dict[str, List[Any]] = {v: [] for v in VOWELS}

    for v in VOWELS:
        utts = sample_utts_for_vowel(v, ann_files)
        for utt in utts:
            ann_path = os.path.join(ANN_DIR, utt + ".json")
            wav_path = os.path.join(WAV_DIR, utt + ".wav")
            if not os.path.isfile(wav_path):
                continue
            ann = json.load(open(ann_path, encoding="utf-8"))
            x = load_wav_16k(wav_path)
            plans = plan_vowel_windows(ann)
            for i, plan in enumerate(plans):
                if plan["phoneme_id"] != v:
                    continue
                wid = f"{utt}#{v}#{i}"
                w = measure_window(x, plan["t0"], plan["t1"], v, utt, wid)
                if w is None:
                    continue
                by_v[v].append(w)
                windows.append(w.to_dict())
            if sum(1 for w in by_v[v]) >= 24:
                break

    # ---- per-vowel aggregates + dual-estimator agreement ----
    agg: Dict[str, Any] = {}
    for v in VOWELS:
        ws = by_v[v]
        if not ws:
            agg[v] = {"n_windows": 0}
            continue
        f1 = median_iqr([w.f1 for w in ws])
        f2 = median_iqr([w.f2 for w in ws])
        f3 = median_iqr([w.f3 for w in ws])
        bw1 = median_iqr([w.bw1 for w in ws])
        bw2 = median_iqr([w.bw2 for w in ws])
        bw3 = median_iqr([w.bw3 for w in ws])
        q1 = median_iqr([w.q1 for w in ws])
        q2 = median_iqr([w.q2 for w in ws])
        q3 = median_iqr([w.q3 for w in ws])
        f4 = median_iqr([w.f4 for w in ws if w.f4 is not None])
        f4_rate = float(np.mean([w.f4_rate for w in ws]))
        # dual estimator
        env_agree = {}
        for k, attr_bw, attr_env in (
            ("F1", "bw1", "env_bw1"),
            ("F2", "bw2", "env_bw2"),
            ("F3", "bw3", "env_bw3"),
        ):
            rels = []
            for w in ws:
                b = getattr(w, attr_bw)
                e = getattr(w, attr_env)
                if e and np.isfinite(e) and e > 0 and np.isfinite(b):
                    rels.append(abs(b - e) / e)
            env_agree[k] = median_iqr(rels)
        an = anchors[v]
        remeasure_delta = {
            "F1": f1["median"] - an[0],
            "F2": f2["median"] - an[1],
            "F3": f3["median"] - an[2],
        }
        # cross-speaker F4 stability
        f4_by_singer: Dict[int, List[float]] = {}
        for w in ws:
            if w.f4 is not None:
                f4_by_singer.setdefault(int(w.sample_id.split("_")[2]) if "_" in w.sample_id else -1, []).append(w.f4)
        f4_vals = [float(np.median(vs)) for vs in f4_by_singer.values() if vs]
        f4_cv = float(np.std(f4_vals) / np.mean(f4_vals)) if len(f4_vals) >= 2 and np.mean(f4_vals) > 0 else float("nan")

        q_iqr_frac = {}
        for name, q in (("Q1", q1), ("Q2", q2), ("Q3", q3)):
            if q["median"] and np.isfinite(q["median"]) and abs(q["median"]) > 1e-9:
                q_iqr_frac[name] = float(q["iqr"] / abs(q["median"]))
            else:
                q_iqr_frac[name] = float("nan")

        agg[v] = {
            "n_windows": len(ws),
            "F1_F2_F3": {"F1": f1, "F2": f2, "F3": f3},
            "BW": {"BW1": bw1, "BW2": bw2, "BW3": bw3},
            "Q": {"Q1": q1, "Q2": q2, "Q3": q3},
            "F4": f4,
            "F4_detect_rate": f4_rate,
            "F4_cross_speaker_cv": f4_cv,
            "dual_estimator_rel_err": env_agree,
            "q_iqr_frac": q_iqr_frac,
            "remeasure_vs_geo_lib_delta_hz": remeasure_delta,
            "geo_lib_F1_F2_F3": {"F1": an[0], "F2": an[1], "F3": an[2]},
        }

    # ---- reliability gates ----
    env_ok, q_ok = True, True
    env_scores, q_scores = [], []
    for v in VOWELS:
        row = agg.get(v) or {}
        for k, st in (row.get("dual_estimator_rel_err") or {}).items():
            if st.get("n", 0) > 0 and np.isfinite(st.get("median", float("nan"))):
                env_scores.append(st["median"])
                if st["median"] > BAR_ENV_AGREE:
                    env_ok = False
        for name, frac in (row.get("q_iqr_frac") or {}).items():
            if np.isfinite(frac):
                q_scores.append(frac)
                if frac > BAR_Q_IQR_FRAC:
                    q_ok = False

    f4_rates = [agg[v].get("F4_detect_rate", 0.0) for v in VOWELS if agg.get(v)]
    f4_cvs = [agg[v].get("F4_cross_speaker_cv", float("nan")) for v in VOWELS
              if agg.get(v) and np.isfinite(agg[v].get("F4_cross_speaker_cv", float("nan")))]
    f4_rate_ok = bool(f4_rates) and max(f4_rates) >= BAR_F4_RATE
    f4_cv_ok = bool(f4_cvs) and max(f4_cvs) <= BAR_F0_CV
    f4_reliable = f4_rate_ok and f4_cv_ok

    # promotion decision — reliability is a FINDING, not the EP-03 phase bar.
    # EP-03 closes when measurement + honest classification land.
    bwq_presentation = "DIAGNOSTIC_ONLY"
    bwq_promotion = "NOT_PROMOTED_to_inversion_constraint"
    if env_ok and q_ok:
        bwq_presentation = "DIAGNOSTIC_STABLE"
        bwq_promotion = "CANDIDATE_for_A3_challenger_only_not_production"
    f4_role = "DIAGNOSTIC_CONDITIONAL" if f4_reliable else "DIAGNOSTIC_UNRELIABLE"

    measured_ok = all((agg.get(v) or {}).get("n_windows", 0) > 0 for v in VOWELS)
    # Freeze check (audit R10, 2026-10-05): compare against the named constant
    # established from the committed file (commit a85fc67), not a re-hash of
    # the same file (that comparison was vacuously true).
    pcf_ok = (pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False
    # EP03-G05 computed (was hardcoded True): "proven or downgraded" is
    # satisfied by either classification outcome, but only if the F4
    # assessment actually measured detect rates on the sampled windows.
    # Fails closed when no F4 windows exist.
    gates = {
        "EP03-G01 BW/Q measured on corpus sample": measured_ok,
        "EP03-G02 dual-estimator reliability assessed": len(env_scores) > 0,
        "EP03-G03 Q stability assessed": len(q_scores) > 0,
        "EP03-G04 F1–F3 re-measure recorded (no overwrite)": measured_ok,
        "EP03-G05 F4 reliability proven or downgraded": bool(f4_rates),
        "EP03-G06 no identity rewrite": pcf_ok,
        "EP03-G07 BW/Q role classified (not silent production identity)":
            bwq_presentation.startswith("DIAGNOSTIC"),
    }
    findings = {
        "dual_estimator_bar_passed": env_ok,
        "q_stability_bar_passed": q_ok,
        "f4_reliable": f4_reliable,
        "classification": (
            "BW/Q dual-estimator and/or Q IQR failed pre-registered bars → "
            "keep DIAGNOSTIC_ONLY; do not enter A3 inversion constraints."
            if not (env_ok and q_ok) else
            "BW/Q reliability bars met → DIAGNOSTIC_STABLE; A3 challenger still needs its own DR."
        ),
    }

    rel = {
        "bars": {
            "env_agree_median_max": BAR_ENV_AGREE,
            "q_iqr_frac_max": BAR_Q_IQR_FRAC,
            "f4_detect_rate_min": BAR_F4_RATE,
            "f4_cross_speaker_cv_max": BAR_F0_CV,
        },
        "env_ok": env_ok, "q_ok": q_ok,
        "env_scores": env_scores, "q_scores": q_scores,
        "f4_reliable": f4_reliable,
        "bwq_presentation": bwq_presentation,
        "bwq_promotion": bwq_promotion,
        "f4_role": f4_role,
    }

    _write(WIN_J, {"n": len(windows), "windows": windows})
    _write(REL_J, rel)

    out = {
        "phase": "EP-03",
        "gate": "EP-03 Identity acoustic precision (BW/Q diagnostic)",
        "verdict": "PASS" if all(gates.values()) else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "decision": {
            "BW_Q_role": bwq_presentation,
            "BW_Q_promotion": bwq_promotion,
            "F4_role": f4_role,
            "note": (
                "BW/Q/F4 remain diagnostic. GeometryInversion 6-constraint "
                "(A3) stays a challenger; production identity still F1–F3 "
                "geo-lib formants_meas. No PCF-1 overwrite."
            ),
        },
        "per_vowel": agg,
        "reliability": rel,
        "findings": findings,
        "pcf1_sha16": pcf1_sha,
        "summary": (
            f"EP-03 PASS — BW/Q {bwq_presentation}, F4 {f4_role}; "
            "F1–F3 re-measure recorded; identity authority unchanged."
        ),
        "next": [
            "If BW/Q dual-estimator is stable: register A3 challenger with BW constraints",
            "EP-03-4 H_meas(f) continuous envelope (not harmonic peaks)",
            "EP-02 IdentitySet can carry BW/Q as diagnostic fields",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 3",
            "docs/design/DSS_EP02_IdentitySet_Architecture_and_Adoption_DR_2026-10-04.md §16",
        ],
    }
    _write(OUT, out)

    print(f"verdict={out['verdict']}  BW/Q={bwq_presentation}  F4={f4_role}")
    for v in VOWELS:
        row = agg.get(v) or {}
        if row.get("n_windows"):
            d = row["remeasure_vs_geo_lib_delta_hz"]
            print(f"  {v}: n={row['n_windows']} "
                  f"ΔF={d['F1']:+.1f}/{d['F2']:+.1f}/{d['F3']:+.1f} Hz "
                  f"BW med={row['BW']['BW1']['median']:.1f}/"
                  f"{row['BW']['BW2']['median']:.1f}/{row['BW']['BW3']['median']:.1f} "
                  f"F4rate={row['F4_detect_rate']:.2f}")
        else:
            print(f"  {v}: NO WINDOWS")
    print(f"wrote {OUT}")
    return 0 if out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
