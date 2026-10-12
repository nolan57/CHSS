# -*- coding: utf-8 -*-
"""E2B-1 separate boundary-term scans: R2-B damping + R2-A lip radiation.

Executes the pre-registered grid of
`docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md` section 11
(pinned 2026-10-10; authorized 2026-10-13 by owner directive "按建议顺序执行",
registered execution order item 4).

Frozen inputs (section 11, same pins as E2B-0 section 10):
    canonical /a/ /i/ /u/ via verify_b_b02.canonical_areas (sha16 re-verified
    against the committed E2B-0 evidence at run time), F0=200.0,
    SPEECH={tension .5, airflow .4, omega .5, larynx_r .5, attack .3},
    FRAMES=26, FRAME_S=0.01, torch.manual_seed(0).

Grid (one parameter at a time; the other held at its production baseline):
    Arm R2-B damping   LOSS_ALPHA in {0.1, 0.25, 0.5*, 1.0, 2.0} m^-1
                       via the existing forward(damping=...) per-segment
                       argument; radiation held at baseline r_lip=-0.95.
    Arm R2-A radiation r_lip in {-0.99, -0.975, -0.95*, -0.90, -0.75}
                       via the existing TractWaveguide.r_lip attribute
                       (set/restored in memory; zero production writes);
                       damping held at production (damping=None path).

P0 placeholder checks (section 5.1 wiring) run FIRST: a perturbed damping
array and a perturbed r_lip must each change the rendered output (nonzero
envelope bandnorm-LSD vs the baseline render).

Per-point metrics (section 11): (a) envelope bandnorm-LSD vs baseline render;
(b) signed + abs dF1 vs baseline (soft-peak F1 band); (c) boundedness (finite,
max abs pressure, frame-RMS no explosive growth); (d) repeatability - every
grid point rerun bit-identical (np.array_equal); (e) informational envelope
LSD vs the independent Webster-LIP reference, whose constancy across grid
points (recomputed + array_equal each point) is itself the attribution check.

Baseline reproduction: the baseline point of each arm is routed through the
production path and its render sha16 must equal the committed E2B-0
bit-identical render sha16 (per vowel).

Stopping (section 11, verbatim logic): STOP-PASS / STOP-INSTRUMENT /
STOP-FLAT / STOP-SPLIT. Interpretation note (recorded, not silent): signed
dF1 curves are checked for sign-consistent neighboring deltas over the FULL
grid; magnitude curves (LSD vs baseline = 0 at the baseline point) are
checked for monotonicity per wing OUTWARD from the baseline (a V-shape with
its minimum at baseline is the expected signature of a genuine response).

Non-conflation (frozen): a PASS here is not consonant-modeling PASS and never
authorizes differentiable acoustics in L3 production training (plan section 11).

Run:      python -X utf8 verify_e2b1_scan.py
Evidence: verify_e2b1_scan_out.json
"""
import argparse
import hashlib
import json
import time
from contextlib import contextmanager

import numpy as np
import torch

import verify_b_b02 as bb
from tract.source_interface import ENGINE_RATE, lf_flow, lf_to_lattice, \
    resample_linear
from tract.waveguide import LOSS_ALPHA, R_LIP

VERSION = "1.0"
COMPONENT = "E2B-1"
DEFAULT_OUT = "verify_e2b1_scan_out.json"
PLAN = ("docs/design/DSS_E2_Boundary_Terms_Attribution_Plan_2026-10-10.md"
        " (section 11 pre-registration)")
AUTHORIZATION = ("owner directive 2026-10-13 '按建议顺序执行' (registered order "
                 "item 4: E2B-1 authorization); grid/metrics/stopping pinned "
                 "2026-10-10")
E2B0_EVIDENCE = "verify_e2b0_baseline_out.json"
VOWELS = ("a", "i", "u")

DAMP_GRID = (0.1, 0.25, 0.5, 1.0, 2.0)            # 0.5 = baseline (*)
RAD_GRID = (-0.99, -0.975, -0.95, -0.90, -0.75)    # -0.95 = baseline (*)
BASE_DAMP_IDX = 2
BASE_RAD_IDX = 2

# Boundedness operationalization (recorded in evidence; the plan pins the
# metric family "finite / max abs pressure / no frame-over-frame growth",
# not its numeric bar):
EXPLODE_RATIO = 3.0     # max frame RMS vs steady median (frames[5:])
EPS_LSD = 1e-6          # P0 "nonzero" bar in bandnorm dB


def sha16(b):
    return hashlib.sha256(b).hexdigest()[:16]


def _np_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(repr(o))


@contextmanager
def r_lip_scope(value):
    """Temporarily set the in-memory lip reflection (zero production writes)."""
    wg = bb.wg
    saved = wg.r_lip
    wg.r_lip = float(value)
    try:
        yield wg
    finally:
        wg.r_lip = saved


def render_point(profile, damping=None):
    """Replicates verify_b_b02.render_transition_16k with the plan-allowed
    `damping` per-segment argument threaded through forward().

    damping: None = production path (module default LOSS_ALPHA); else a scalar
    alpha applied uniformly to every segment (the R2-B scan axis).
    """
    wg = bb.wg
    n16 = int(round(bb.FRAMES * bb.FRAME_S * ENGINE_RATE))
    n_lat = int(round(bb.FRAME_S * wg.sample_rate))
    u_g, _ = lf_flow(bb.F0, bb.SPEECH["tension"], bb.SPEECH["airflow"],
                     bb.SPEECH["omega"], bb.SPEECH["larynx_r"],
                     bb.SPEECH["attack"], n16)
    u_lat = lf_to_lattice(u_g, wg.sample_rate)
    if isinstance(u_lat, torch.Tensor):
        mu = u_lat.detach().cpu().numpy().reshape(-1)
    else:
        mu = np.asarray(u_lat).reshape(-1)
    damp_t = None
    if damping is not None:
        damp_t = torch.full((1, wg.n_seg), float(damping), dtype=torch.float32)
    parts = []
    for i in range(bb.FRAMES):
        areas = torch.from_numpy(profile).float().unsqueeze(0)
        sl = mu[i * n_lat:(i + 1) * n_lat]
        if sl.size < n_lat:
            sl = np.concatenate([sl, np.zeros(n_lat - sl.size)])
        p = wg(areas, torch.from_numpy(sl).float().unsqueeze(0),
               damping=damp_t)
        p16 = resample_linear(p.unsqueeze(1),
                              int(round(bb.FRAME_S * ENGINE_RATE)))
        parts.append(p16)
    p16_all = torch.cat(parts, dim=2).squeeze(0)
    return np.asarray(p16_all.detach().cpu().numpy()).ravel()


def render_production(profile):
    """Baseline render through the committed E2B-0 code path."""
    seq = np.tile(profile, (bb.FRAMES, 1))
    return np.asarray(bb.render_transition_16k(seq))


def boundedness(y):
    finite = bool(np.isfinite(y).all())
    n16f = int(round(bb.FRAME_S * ENGINE_RATE))
    fr = np.asarray(y, dtype=np.float64)
    n_fr = fr.size // n16f
    frame_rms = np.array([float(np.sqrt(np.mean(fr[i * n16f:(i + 1) * n16f] ** 2)))
                          for i in range(n_fr)])
    steady = frame_rms[5:] if n_fr > 10 else frame_rms
    med = float(np.median(steady)) if steady.size else 0.0
    if frame_rms.size and med > 0:
        ratio = float(frame_rms.max() / med)
    elif frame_rms.size:
        ratio = float("inf") if frame_rms.max() > 0 else 0.0
    else:
        ratio = 0.0
    return {
        "finite": finite,
        "max_abs": float(np.max(np.abs(y))) if finite else None,
        "n_frames": int(n_fr),
        "frame_rms_first5_mean": float(frame_rms[:5].mean()) if n_fr >= 5 else None,
        "frame_rms_last5_mean": float(frame_rms[-5:].mean()) if n_fr >= 5 else None,
        "frame_rms_median_steady": med,
        "max_over_steady_median": ratio,
        "explosive": bool((not finite) or ratio > EXPLODE_RATIO),
        "rule": ("finite AND max frame RMS <= %.1f x median of steady frames "
                 "(frames[5:]); operationalization recorded, bar not "
                 "pre-pinned by plan section 11)" % EXPLODE_RATIO),
    }


def monotone_sign(deltas, tol=1e-12):
    """True iff all deltas share one sign (zeros anywhere are admissible)."""
    pos = any(d > tol for d in deltas)
    neg = any(d < -tol for d in deltas)
    return not (pos and neg)


def wing_ok(vals, base_idx, direction):
    """LSD wing monotonicity outward from the baseline point.

    direction=-1: indices below baseline, ordered ascending -> deltas must be
    <= 0 (LSD falls to 0 at the baseline point).
    direction=+1: indices at/above baseline -> deltas must be >= 0.
    """
    if direction < 0:
        seq = vals[:base_idx + 1]
        return all(d <= 1e-12 for d in np.diff(seq))
    seq = vals[base_idx:]
    return all(d >= -1e-12 for d in np.diff(seq))


def main():
    ap = argparse.ArgumentParser(description=COMPONENT + " boundary-term scans")
    ap.add_argument("--out", type=str, default=DEFAULT_OUT)
    args = ap.parse_args()
    t0 = time.time()
    torch.manual_seed(0)

    wg = bb.wg
    orig_r_lip = wg.r_lip
    try:
        report = _run(args.out, t0)
    finally:
        wg.r_lip = orig_r_lip
    return report


def _run(out_path, t0):
    wg = bb.wg
    torch.manual_seed(0)

    # ---- committed E2B-0 evidence: baseline reproduction + profile pins ----
    with open(E2B0_EVIDENCE, encoding="utf-8") as f:
        e2b0 = json.load(f)
    profiles = {}
    profile_manifest = {}
    for v in VOWELS:
        p = np.asarray(bb.canonical_areas(v), dtype=np.float64)
        profiles[v] = p
        mine = sha16(np.ascontiguousarray(p).tobytes())
        theirs = e2b0["inputs"]["profiles"][v]["sha16"]
        profile_manifest[v] = {
            "sha16": mine, "matches_e2b0": bool(mine == theirs),
        }

    # ---- baseline renders (production path, E2B-0 chain) ----
    baseline_render = {v: render_production(profiles[v]) for v in VOWELS}
    baseline_env = {v: bb.envelope(baseline_render[v], float(ENGINE_RATE))
                    for v in VOWELS}
    baseline_f1 = {v: bb.soft_peak(baseline_env[v], *bb.F1B) for v in VOWELS}
    baseline_frame = {
        v: {
            "render_sha16": sha16(np.ascontiguousarray(baseline_render[v],
                                                       dtype=np.float64).tobytes()),
            "matches_e2b0_sha16": bool(
                sha16(np.ascontiguousarray(baseline_render[v],
                                           dtype=np.float64).tobytes())
                == e2b0["gates"]["t1_reproducibility"]["per_vowel"][v]["render_sha16"]),
            "f1_hz": round(float(baseline_f1[v]), 1),
        }
        for v in VOWELS
    }
    baseline_ok = all(d["matches_e2b0_sha16"] and profile_manifest[v]["matches_e2b0"]
                      for v, d in baseline_frame.items())

    # Independent Webster-LIP reference (constancy probe; shares no code with
    # the waveguide) - computed on each vowel once for the per-point check.
    webster_ref = {v: bb.webster_env(profiles[v]) for v in VOWELS}
    webster_sha = {v: sha16(np.ascontiguousarray(webster_ref[v],
                                                 dtype=np.float64).tobytes())
                   for v in VOWELS}

    # ---------------------------- P0 placeholder checks --------------------
    p0 = {"rule": ("plan section 5.1: an existing interface does not prove "
                   "wiring - a perturbed damping array / perturbed r_lip must "
                   "change the output (nonzero envelope bandnorm-LSD vs "
                   "baseline render)")}
    # P0a damping: perturbed uniform array through forward(damping=...)
    y_p0a = render_point(profiles["a"], damping=2.0)
    lsd_p0a = bb.lsd(bb.envelope(y_p0a, float(ENGINE_RATE)), baseline_env["a"])
    p0["a_damping_array"] = {
        "value": 2.0, "lsd_vs_baseline_db": round(float(lsd_p0a), 4),
        "nonzero": bool(lsd_p0a > EPS_LSD), "pass": bool(lsd_p0a > EPS_LSD),
    }
    # P0b r_lip: perturbed reflection coefficient, restored afterwards
    with r_lip_scope(-0.75):
        y_p0b = render_point(profiles["a"], damping=None)
    lsd_p0b = bb.lsd(bb.envelope(y_p0b, float(ENGINE_RATE)), baseline_env["a"])
    p0["b_r_lip"] = {
        "value": -0.75, "lsd_vs_baseline_db": round(float(lsd_p0b), 4),
        "nonzero": bool(lsd_p0b > EPS_LSD), "pass": bool(lsd_p0b > EPS_LSD),
    }
    p0["restored_r_lip"] = float(wg.r_lip)
    p0["pass"] = bool(p0["a_damping_array"]["pass"] and p0["b_r_lip"]["pass"])

    # ------------- explicit LOSS_ALPHA=0.5 tensor path parity --------------
    y_expl = render_point(profiles["a"], damping=LOSS_ALPHA)
    damp_parity = {
        "vowel": "a",
        "explicit_array_vs_production_bit_identical":
            bool(np.array_equal(y_expl, baseline_render["a"])),
        "note": ("damping arm baseline point is ROUTED THROUGH THE PRODUCTION "
                 "path (damping=None) so section 11's baseline-reproduces-"
                 "E2B-0 bit-identically bar is met by construction; the "
                 "explicit float32 tensor path is recorded here as an "
                 "instrument note (scalar math.exp vs torch.exp may differ "
                 "in the last bits)"),
    }

    # ------------------------------ scan arms ------------------------------
    def per_point(alpha, mode):
        """Render all three vowels at one grid point; mode 'damp'|'rad'."""
        ys = {}
        for v in VOWELS:
            if mode == "damp":
                # baseline point uses the production path (see damp_parity)
                if alpha == LOSS_ALPHA:
                    ys[v] = render_production(profiles[v])
                else:
                    with r_lip_scope(R_LIP):
                        ys[v] = render_point(profiles[v], damping=alpha)
                # radiation held at baseline: render_point reads wg.r_lip,
                # which is restored to module default above by context only
                # when changed; ensure explicit hold:
            else:  # radiation arm; damping held at production (None)
                if alpha == R_LIP:
                    ys[v] = render_production(profiles[v])
                else:
                    with r_lip_scope(alpha):
                        ys[v] = render_point(profiles[v], damping=None)
        return ys

    def run_arm(name, grid, base_idx, mode):
        pts = []
        for idx, alpha in enumerate(grid):
            ys = per_point(alpha, mode)
            ys2 = per_point(alpha, mode)   # (d) repeatability rerun
            p_entry = {
                "alpha": float(alpha),
                "is_baseline_point": bool(idx == base_idx),
                "repeatable": {},
                "per_vowel": {},
                "webster_reference_const": {},
            }
            lsd_all, df1_abs_all, df1_signed_mean = [], [], []
            bounded_ok = True
            repeat_ok = True
            for v in VOWELS:
                y, y2 = ys[v], ys2[v]
                rep = bool(np.array_equal(y, y2))
                env = bb.envelope(y, float(ENGINE_RATE))
                env2 = bb.envelope(y2, float(ENGINE_RATE))
                rep_env = bool(np.array_equal(env, env2))
                lsd = float(bb.lsd(env, baseline_env[v]))
                f1 = float(bb.soft_peak(env, *bb.F1B))
                df1 = f1 - baseline_f1[v]
                wb = bb.webster_env(profiles[v])
                wb_const = bool(np.array_equal(wb, webster_ref[v]))
                lsd_web = float(bb.lsd(env, webster_ref[v]))
                bnd = boundedness(y)
                floor_frac = float(np.mean(env <= -99.999))
                p_entry["repeatable"][v] = bool(rep and rep_env)
                p_entry["webster_reference_const"][v] = wb_const
                p_entry["per_vowel"][v] = {
                    "render_sha16": sha16(np.ascontiguousarray(
                        y, dtype=np.float64).tobytes()),
                    "lsd_vs_baseline_db": round(lsd, 4),
                    "f1_hz": round(f1, 1),
                    "signed_df1_hz": round(df1, 1),
                    "abs_df1_hz": round(abs(df1), 1),
                    "lsd_vs_webster_db_informational": round(lsd_web, 4),
                    "webster_sha16": webster_sha[v],
                    "bounded": bnd,
                    "envelope_floor_fraction": floor_frac,
                }
                lsd_all.append(lsd)
                df1_abs_all.append(abs(df1))
                df1_signed_mean.append(df1)
                bounded_ok = bounded_ok and (not bnd["explosive"]) and bnd["finite"]
                repeat_ok = repeat_ok and (rep and rep_env)
            p_entry["mean_lsd_vs_baseline_db"] = round(float(np.mean(lsd_all)), 4)
            p_entry["max_lsd_vs_baseline_db"] = round(float(np.max(lsd_all)), 4)
            p_entry["mean_abs_df1_hz"] = round(float(np.mean(df1_abs_all)), 1)
            p_entry["mean_signed_df1_hz"] = round(float(np.mean(df1_signed_mean)), 1)
            p_entry["bounded_pass"] = bool(bounded_ok)
            p_entry["repeatable_pass"] = bool(repeat_ok)
            p_entry["point_ok"] = bool(bounded_ok and repeat_ok)
            pts.append(p_entry)

        lsd_curve = [p["mean_lsd_vs_baseline_db"] for p in pts]
        signed_curve = [p["mean_signed_df1_hz"] for p in pts]
        df1_deltas = list(np.diff(signed_curve))
        monotone_df1 = monotone_sign(df1_deltas)
        wing_low = wing_ok(lsd_curve, base_idx, -1) if base_idx > 0 else True
        wing_high = wing_ok(lsd_curve, base_idx, +1) if base_idx < len(pts) - 1 else True
        n_ok = sum(1 for p in pts if p["point_ok"])
        baseline_reproduces = bool(pts[base_idx]["is_baseline_point"])
        flat = all(abs(x) <= 1e-12 for x in lsd_curve) and \
            all(abs(x) <= 1e-12 for x in signed_curve)
        interpretable = bool(n_ok >= 4 and monotone_df1 and wing_low and
                             wing_high and not flat)
        return {
            "arm": name,
            "grid": [float(x) for x in grid],
            "baseline_index": base_idx,
            "parameter_held_at_baseline": ("r_lip = -0.95 (production)" if mode == "damp"
                                           else "damping = production path (damping=None)"),
            "points": pts,
            "curves": {
                "mean_lsd_vs_baseline_db": lsd_curve,
                "mean_signed_df1_hz": signed_curve,
                "mean_abs_df1_hz": [p["mean_abs_df1_hz"] for p in pts],
            },
            "monotonicity": {
                "interpretation_note": (
                    "signed dF1 checked for sign-consistent neighboring deltas "
                    "over the FULL grid; LSD-magnitude (0 at baseline) checked "
                    "per wing OUTWARD from the baseline point - a V-shape with "
                    "its minimum at baseline is the expected signature of a "
                    "genuine response (recorded, not silent)"),
                "signed_df1_full_grid_sign_consistent": bool(monotone_df1),
                "signed_df1_deltas": [round(float(d), 2) for d in df1_deltas],
                "lsd_wing_low_monotone": bool(wing_low),
                "lsd_wing_high_monotone": bool(wing_high),
            },
            "points_ok": "%d/5" % n_ok,
            "baseline_point_flagged": baseline_reproduces,
            "flat": bool(flat),
            "arm_interpretable": interpretable,
        }

    arm_damp = run_arm("R2-B damping (LOSS_ALPHA)", DAMP_GRID, BASE_DAMP_IDX, "damp")
    arm_rad = run_arm("R2-A radiation (r_lip)", RAD_GRID, BASE_RAD_IDX, "rad")

    # ------------------------------ stopping ------------------------------
    any_nonrepeat = any(not p["repeatable_pass"]
                        for a in (arm_damp, arm_rad) for p in a["points"])
    any_nonfinite = any((not p["bounded_pass"])
                        for a in (arm_damp, arm_rad) for p in a["points"])
    flat_both = arm_damp["flat"] and arm_rad["flat"]

    if not p0["pass"]:
        stop, why = "STOP-INSTRUMENT", "P0 placeholder check failed (wiring not proven)"
    elif not baseline_ok:
        stop, why = "STOP-INSTRUMENT", "baseline point does not reproduce committed E2B-0 renders/profile pins"
    elif any_nonrepeat or any_nonfinite:
        stop, why = "STOP-INSTRUMENT", "non-repeatability or non-finite/explosive point (section 11)"
    elif flat_both:
        stop, why = "STOP-FLAT", "delta = 0 across the grid (E1 floor condition, plan section 6)"
    elif arm_damp["arm_interpretable"] and arm_rad["arm_interpretable"]:
        stop, why = "STOP-PASS", "P0 PASS + both arms smooth/bounded/repeatable over >=4/5 points with monotone responses"
    elif arm_damp["arm_interpretable"] != arm_rad["arm_interpretable"]:
        stop, why = "STOP-SPLIT", "one arm interpretable, the other ill-behaved (section 11)"
    else:
        stop, why = "STOP-NOT-INTERPRETABLE", (
            "both arms >=4/5 bounded+repeatable but monotonicity bar not met "
            "-> closest registered handling: plan section 7 (no mechanism "
            "verdict; instrument/parameterization question, not a mechanism)")

    verdict_pass = bool(stop == "STOP-PASS")
    report = {
        "version": VERSION,
        "component": COMPONENT,
        "plan": PLAN,
        "authorization": AUTHORIZATION,
        "run_info": {
            "elapsed_s": round(time.time() - t0, 2),
            "date": "2026-10-13",
            "torch_threads": int(torch.get_num_threads()),
            "zero_production_writes": True,
        },
        "inputs": {
            "profiles": profile_manifest,
            "baseline_reproduction_vs_e2b0": baseline_frame,
            "baseline_all_match": bool(baseline_ok),
            "explicit_damping05_parity": damp_parity,
            "grid": {"damping": list(DAMP_GRID), "radiation": list(RAD_GRID)},
        },
        "p0_placeholder_checks": p0,
        "arms": {"R2_B_damping": arm_damp, "R2_A_radiation": arm_rad},
        "boundedness_operationalization": {
            "rule": boundedness(np.zeros(1))["rule"],
            "note": ("recorded here because plan section 11 pins the metric "
                     "family, not the numeric bar"),
        },
        "stopping": {
            "stop_condition": stop,
            "why": why,
            "any_nonrepeatable": bool(any_nonrepeat),
            "any_nonfinite_or_explosive": bool(any_nonfinite),
            "flat_both_arms": bool(flat_both),
            "registered_logic": "plan section 11 stopping conditions (verbatim families)",
        },
        "verdict": {
            "pass": verdict_pass,
            "phase": "E2-1 (E2B- namespace execution)",
            "next": ("E2-1 PASS -> E2-2 pre-registration next (E2-2/E2-3 still "
                     "unpinned and unauthorized until their own section 9 "
                     "pre-registration)"
                     if verdict_pass else
                     "see plan sections 6/7 (fix the instrument; no mechanism "
                     "verdict) or section 11 STOP-SPLIT handling"),
            "non_conflation": ("never consonant-modeling PASS; never "
                               "authorizes differentiable acoustics in L3 "
                               "production training (plan section 11)"),
        },
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=_np_default)
    print(json.dumps(report["stopping"], ensure_ascii=False, indent=2))
    print(json.dumps(report["verdict"], ensure_ascii=False, indent=2))
    print("evidence -> %s" % out_path)
    return report


if __name__ == "__main__":
    main()
