"""E2B-0 boundary-terms baseline reproducibility gate (E2 plan phase E2-0).

Per `docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md` section
10 (execution pre-registration, pinned 2026-10-10):

    T1  baseline render + impulse-envelope rerun bit-identical  (run-to-run)
    T2  L3 envelope vs independent Webster-LIP chain:
        max bandnorm-LSD < 3.0 dB and mean abs dF1 < 100 Hz     (inherited Q3)
    T3  all outputs finite

Fixes inputs (canonical /a/ /i/ /u/, F0=200 excitation, fixed seeds), fixes
the reference solution (Webster-LIP chain primary; time-domain FDTD
recorded), and demonstrates that the current baseline (flat lip radiation
r_lip=-0.95, fixed damping LOSS_ALPHA=0.5) is reproducible. No parameter
scans (that is E2-1); no gradient checks (that is E2-2).

Run:      python -X utf8 verify_e2b0_baseline.py
Evidence: verify_e2b0_baseline_out.json
"""
import argparse
import hashlib
import json
import time

import numpy as np
import torch

import verify_b_b02 as bb
import verify_v40_c4_fdtd_webster as fdtd
from tract.waveguide import LOSS_ALPHA, R_LIP

VERSION = "1.0"
COMPONENT = "E2B-0"
DEFAULT_OUT = "verify_e2b0_baseline_out.json"
PLAN = "docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md"
VOWELS = ("a", "i", "u")
T2_LSD_MAX = bb.Q3_LSD_MAX   # 3.0 dB, inherited verify_b_b02.py:74
T2_DF1_MAX = bb.Q3_DF1_MAX   # 100 Hz, inherited verify_b_b02.py:75


def sha16(b):
    return hashlib.sha256(b).hexdigest()[:16]


def band_lsd(a, fa, b, fb, lo=200.0, hi=3300.0):
    """Zero-mean interpolated LSD (formula from verify_stg2_real_geo.py:44-50)."""
    s = np.linspace(lo, hi, 800)
    ea = np.interp(s, fa, a)
    eb = np.interp(s, fb, b)
    ea = ea - ea.mean()
    eb = eb - eb.mean()
    return float(np.sqrt(np.mean((ea - eb) ** 2)))


def _np_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(repr(o))


def main():
    ap = argparse.ArgumentParser(description=COMPONENT + " baseline reproducibility")
    ap.add_argument("--out", type=str, default=DEFAULT_OUT)
    args = ap.parse_args()

    t0 = time.time()
    torch.manual_seed(0)

    wg = bb.wg
    baseline_terms = {
        "r_lip": float(getattr(wg, "r_lip", R_LIP)),
        "module_r_lip": float(R_LIP),
        "loss_alpha": float(LOSS_ALPHA),
        "radiated_gain": float(1.0 + float(getattr(wg, "r_lip", R_LIP))),
        "note": "flat lip radiation (frequency-independent); fixed wall damping",
    }

    profiles = {}
    input_manifest = {}
    for v in VOWELS:
        p = np.asarray(bb.canonical_areas(v), dtype=np.float64)
        profiles[v] = p
        input_manifest[v] = {
            "sha16": sha16(np.ascontiguousarray(p).tobytes()),
            "n_seg": int(p.size),
            "min_m2": float(p.min()),
            "max_m2": float(p.max()),
            "source": "verify_b_b02.canonical_areas (code constants)",
        }
    excitation = {
        "f0_hz": float(bb.F0),
        "frames": int(bb.FRAMES),
        "frame_s": float(bb.FRAME_S),
        "speech": dict(bb.SPEECH),
        "seeds": "torch.manual_seed(0); LF noise generator seed 123 (source_interface)",
    }

    # ---- T1: run-to-run reproducibility of the baseline ----
    t1_detail = {}
    for v in VOWELS:
        seq = np.tile(profiles[v], (bb.FRAMES, 1))
        y1 = np.asarray(bb.render_transition_16k(seq))
        y2 = np.asarray(bb.render_transition_16k(seq))
        e1 = np.asarray(bb.l3_env(profiles[v]))
        e2 = np.asarray(bb.l3_env(profiles[v]))
        t1_detail[v] = {
            "render_bit_identical": bool(np.array_equal(y1, y2)),
            "impulse_env_bit_identical": bool(np.array_equal(e1, e2)),
            "render_sha16": sha16(np.ascontiguousarray(y1, dtype=np.float64).tobytes()),
            "render_finite": bool(np.isfinite(y1).all()),
            "env_finite": bool(np.isfinite(e1).all()),
            "n_samples_16k": int(y1.size),
        }
    t1_pass = all(
        d["render_bit_identical"] and d["impulse_env_bit_identical"]
        for d in t1_detail.values()
    )

    # ---- T2: baseline vs independent Webster-LIP chain (Q3 machinery) ----
    t2_detail = {}
    lsd_vals, df1_vals = [], []
    l3_f1 = {}
    for v in VOWELS:
        p = profiles[v]
        l3 = bb.l3_env(p)
        wb = bb.webster_env(p)
        lsd_v = bb.lsd(l3, wb)
        f1_l3 = bb.soft_peak(l3, *bb.F1B)
        f1_wb = bb.soft_peak(wb, *bb.F1B)
        df1 = abs(f1_l3 - f1_wb)
        lsd_vals.append(lsd_v)
        df1_vals.append(df1)
        l3_f1[v] = f1_l3
        t2_detail[v] = {
            "lsd_db": round(float(lsd_v), 3),
            "f1_l3_hz": round(float(f1_l3), 1),
            "f1_webster_hz": round(float(f1_wb), 1),
            "abs_df1_hz": round(float(df1), 1),
        }
    t2_pass = bool(
        max(lsd_vals) < T2_LSD_MAX and float(np.mean(df1_vals)) < T2_DF1_MAX
    )

    # ---- secondary reference: time-domain FDTD (recorded; finiteness-gated) ----
    fdtd_detail = {}
    fdtd_all_finite = True
    for v in VOWELS:
        peaks, env_db, freqs, H = fdtd.solve_vowel(profiles[v])
        l3 = bb.l3_env(profiles[v])
        bl = band_lsd(l3, bb.GRID, np.asarray(env_db, dtype=np.float64),
                      np.asarray(freqs, dtype=np.float64))
        finite = bool(np.isfinite(np.asarray(env_db, dtype=np.float64)).all()
                      and np.isfinite(np.asarray(H)).all())
        fdtd_all_finite = fdtd_all_finite and finite
        fdtd_detail[v] = {
            "band_lsd_200_3300_db": round(float(bl), 3),
            "fdtd_formants_hz": [round(float(x), 1) for x in np.asarray(peaks).ravel()[:3]],
            "l3_f1_softpeak_hz": round(float(l3_f1[v]), 1),
            "finite": finite,
            "status": "informational; G4-style floor-relative gate deferred to E2-3",
        }

    # ---- T3: finiteness ----
    t3_pass = bool(
        all(d["render_finite"] and d["env_finite"] for d in t1_detail.values())
        and fdtd_all_finite
    )

    verdict_pass = bool(t1_pass and t2_pass and t3_pass)
    report = {
        "version": VERSION,
        "component": COMPONENT,
        "plan": PLAN + " (section 10 pre-registration)",
        "run_info": {
            "elapsed_s": round(time.time() - t0, 2),
            "torch_threads": int(torch.get_num_threads()),
            "date": "2026-10-10",
        },
        "baseline_terms": baseline_terms,
        "inputs": {"profiles": input_manifest, "excitation": excitation},
        "reference": {
            "primary": "Webster-LIP transfer chain (tract/webster_pinn.webster_lip_transfer) via verify_b_b02 Q3 machinery",
            "secondary": "time-domain Webster FDTD (verify_v40_c4_fdtd_webster.solve_vowel)",
        },
        "gates": {
            "t1_reproducibility": {
                "pass": bool(t1_pass),
                "rule": "render + impulse envelope rerun bit-identical (np.array_equal), per vowel",
                "per_vowel": t1_detail,
            },
            "t2_reference_agreement": {
                "pass": bool(t2_pass),
                "rule": "max bandnorm-LSD < %.1f dB AND mean abs dF1 < %.0f Hz (inherited Q3)"
                        % (T2_LSD_MAX, T2_DF1_MAX),
                "lsd_max_db": round(float(max(lsd_vals)), 3),
                "lsd_per_vowel_db": {k: d["lsd_db"] for k, d in t2_detail.items()},
                "df1_mean_hz": round(float(np.mean(df1_vals)), 1),
                "tolerances": {"lsd_max_db": T2_LSD_MAX, "df1_mean_max_hz": T2_DF1_MAX},
                "per_vowel": t2_detail,
            },
            "t3_finiteness": {"pass": bool(t3_pass), "rule": "all outputs finite"},
        },
        "details": {"fdtd_secondary": fdtd_detail},
        "verdict": {
            "pass": verdict_pass,
            "phase": "E2B-0 (plan phase E2-0)",
            "next": "E2B-0 PASS unlocks E2-1 (separate radiation/damping scans)"
                    if verdict_pass else "fail -> plan section 7 (fix the instrument; no mechanism verdict)",
        },
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=_np_default)
    print(json.dumps(report["verdict"], ensure_ascii=False, indent=2))
    print("evidence -> %s" % args.out)


if __name__ == "__main__":
    main()
