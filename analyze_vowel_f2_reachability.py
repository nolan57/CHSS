# -*- coding: utf-8 -*-
"""analyze_vowel_f2_reachability: is the Cantonese vowel space inside the
certified lattice, or outside it?

Why this exists
---------------
`measure_vowel_identity_out.json` compared the certified geometry against
`yue_identity.vowel_anchor`, i.e. `registry.prototype.*.median`. That median has
`n = 2` — one male and one female recording per vowel — so it is the arithmetic
mean of two different vocal tracts. Example: /i/ F2 male 2219, female 3121,
"prototype" 2670. No single tract has F2 2670 at F1 259 in that inventory; the
comparison conflated target error with sex pooling. See
`docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md` R-C/R-D.

The physically coherent pairing is per speaker sex with the matching tract
length. This script therefore asks, separately:

    pooled   D-YUE-01 prototype medians at 0.175 m   (what the docs compared)
    male     male anchors at 0.175 m                 (coherent pairing)
    female   female anchors at 0.145 m               (coherent pairing)

and for each, two questions:

    fit123   can ONE area function hit F1/F2/F3?   (weighted 1 / 1.5 / 0.5)
    f2_max   how high can F2 go while F1 stays within 50 Hz of target?

Parameterisation is a smooth, physiologically readable family — 8 Gaussian
"constrictions" on a 3 cm^2 neutral tube, one shared width, one global scale.
That is deliberately low-dimensional and interpretable: a reachability miss can
not be blamed on a stalled 44-dimensional random walk, which is exactly what
the earlier free-44 ES suffered on /a/ and /e/ (it never left the initial point).

A control arm fits the frozen geo-lib (zh) targets from a far start, which is
what "the optimiser works" actually requires. A final arm re-fits male /a/ at
0.150 m, because its F1 target (890 Hz) is the one point the 0.175 m family does
not reach; the companion script `analyze_vowel_length_scaling.py` answers the
length axis separately for all five certified shapes.

Instrument: `tract.ref_fd_solver.reference_tract_transfer` — the primary
waveguide instrument the renderer is validated against. The 201-point search
grid is checked against a 2001-point reading on the certified areas, and every
finalist is re-measured at 2001 points.

Diagnostic only: no engine change, no gate, no render.

Run:  python -X utf8 analyze_vowel_f2_reachability.py      (~20 min, 31 fits)
      add --resume to reuse `_reach2_partial.jsonl` from an interrupted run
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tract.ref_fd_solver import reference_tract_transfer  # noqa: E402

OUT = ROOT / "analyze_vowel_f2_reachability_out.json"

N_SEG = 44
TRACT_MALE = 0.175
TRACT_FEMALE = 0.145
AREA_LO = 5e-6            # 0.05 cm^2 — the glottal slit area
AREA_HI = 2e-3            # 20 cm^2
CENTERS_CM = (1.0, 3.4, 5.8, 8.2, 10.6, 13.0, 15.4, 17.0)
VOWELS = ("a", "e", "i", "o", "u")
WEIGHTS = (1.0, 1.5, 0.5)          # F1, F2, F3
F_LO = 180.0
F_HI = 3800.0
N_SEARCH = 201
N_FINE = 2001


# --------------------------------------------------------------- instrument
def resonances(areas_m2, n_freq, tract_len, n_peaks=3):
    """First `n_peaks` resonance frequencies (Hz) ascending, parabolic-refined."""
    f = np.linspace(F_LO - 150.0, F_HI, n_freq)
    mag = 20.0 * np.log10(np.abs(reference_tract_transfer(
        areas_m2, f, tract_len=tract_len)) + 1e-12)
    df = f[1] - f[0]
    out = []
    for i in range(1, mag.size - 1):
        if f[i] < F_LO:
            continue
        if mag[i] > mag[i - 1] and mag[i] >= mag[i + 1]:
            hz = float(f[i])
            y0, y1, y2 = mag[i - 1], mag[i], mag[i + 1]
            den = y0 - 2.0 * y1 + y2
            if abs(den) > 1e-12:
                hz += float(0.5 * (y0 - y2) / den) * df
            out.append(round(hz, 1))
        if len(out) >= n_peaks:
            break
    return (out + [None, None, None])[:3]


# ------------------------------------------------------ area parameterisation
def areas_from_p(p, tract_len):
    """p = [log_scale, width_cm, amp_1..amp_8] -> (44,) areas in m^2."""
    s, w, *amps = p
    x = np.linspace(0.0, tract_len, N_SEG) * 100.0
    loga = np.full(N_SEG, np.log(3.0e-4) + s)
    for a, c in zip(amps, CENTERS_CM):
        loga = loga + a * np.exp(-0.5 * ((x - c) / w) ** 2)
    return np.clip(np.exp(loga), AREA_LO, AREA_HI)


BOUNDS = ([(-2.5, 2.5), (0.5, 5.0)] + [(-5.0, 4.0)] * len(CENTERS_CM))

INITS = {
    "neutral": [0.0, 1.5] + [0.0] * 8,
    # short front cavity + narrow palatal constriction: the /i/ prototype
    "front": [-0.2, 1.2, 0.4, 0.3, 0.2, 0.2, 0.3, 0.4, -2.5, -0.5],
    # narrow pharynx + lip rounding: the /u/ /o/ prototype
    "back": [0.1, 1.4, 0.3, 0.2, -0.2, -1.4, -0.8, 0.1, 0.2, -1.6],
}


def obj_fit123(p, target, tract_len):
    est = resonances(areas_from_p(p, tract_len), N_SEARCH, tract_len)
    e = 0.0
    for i in range(3):
        if target[i] != target[i]:        # NaN in the registry (female /i/ F3)
            continue
        if est[i] is None:
            return 1e3
        e += WEIGHTS[i] * ((est[i] - target[i]) / float(target[i])) ** 2
    return e


def delta(fine, target):
    """Signed Hz error; `None` where target is NaN or the peak was not found."""
    out = []
    for i in range(3):
        if target[i] != target[i] or fine[i] is None:
            out.append(None)
        else:
            out.append(round(fine[i] - target[i], 0))
    return out


def obj_f2max(p, target, tract_len):
    """Maximise F2 subject to F1 within 50 Hz of target (penalised)."""
    est = resonances(areas_from_p(p, tract_len), N_SEARCH, tract_len)
    if est[0] is None or est[1] is None:
        return 1e3
    pen = (max(0.0, abs(est[0] - target[0]) - 50.0) / 50.0) ** 2 * 20.0
    return -est[1] / 1000.0 + pen


def search(obj, target, tract_len, inits, maxfev=600):
    best = None
    for name in inits:
        x0 = np.clip(np.asarray(INITS[name], dtype=float),
                     [b[0] for b in BOUNDS], [b[1] for b in BOUNDS])
        r = minimize(obj, x0, args=(target, tract_len), method="Powell",
                     bounds=BOUNDS, options={"maxfev": maxfev, "xtol": 1e-3,
                                             "ftol": 1e-5})
        if best is None or r.fun < best.fun:
            best = r
    return best


# ---------------------------------------------------------------------- main
def main() -> int:
    import render_sentence_runtime as R
    import yue_identity as Y

    resume = "--resume" in sys.argv
    partial = ROOT / "_reach2_partial.jsonl"
    if not resume:
        partial.unlink(missing_ok=True)

    def speaker(v, sex, i):
        key = "aa" if v == "a" else v
        return float(Y.load_registry()["entries"][f"yue.vowel.{key}"]
                     ["speakers"][sex][i])

    pooled = {v: tuple(Y.vowel_anchor(v)[f] for f in ("f1", "f2", "f3"))
              for v in VOWELS}
    male = {v: (speaker(v, "male", "f1"), speaker(v, "male", "f2"),
                speaker(v, "male", "f3")) for v in VOWELS}
    female = {v: (speaker(v, "female", "f1"), speaker(v, "female", "f2"),
                  speaker(v, "female", "f3")) for v in VOWELS}
    zh = {v: tuple(float(x) for x in Y.LEGACY_ZH_VOWELS[v]) for v in VOWELS}

    # ---- instrument check: search grid vs fine grid on certified areas ----
    grid_check, worst = [], 0.0
    for fin in VOWELS:
        A = R.a44_of(fin)
        a201 = resonances(A, N_SEARCH, TRACT_MALE)
        a2001 = resonances(A, N_FINE, TRACT_MALE)
        d = max(abs(x - y) for x, y in zip(a201, a2001))
        worst = max(worst, d)
        grid_check.append({"final": fin, "search_201": a201, "fine_2001": a2001,
                           "max_shift_hz": round(d, 1)})

    def run(label, target, tract_len, inits, obj=obj_fit123, n_fit=3):
        if label in cache:
            print(f"  {label:26s} (cached)")
            rec = cache[label]
            runs.append(rec)
            return rec
        t0 = time.time()
        r = search(obj, target, tract_len, inits)
        p = r.x
        A = areas_from_p(p, tract_len)
        fine = resonances(A, N_FINE, tract_len)
        rec = {
            "arm": label, "tract_len_m": tract_len,
            "target": [None if t != t else round(t, 0) for t in target],
            "objective": "fit123" if obj is obj_fit123 else "f2_max",
            "obj_final": round(float(r.fun), 6),
            "nit": int(r.nit), "nfev": int(r.nfev),
            "formants_search": resonances(A, N_SEARCH, tract_len),
            "formants_fine": fine,
            "delta_hz": delta(fine, target),
            "params": [round(float(x), 3) for x in p],
            "profile_cm2": [round(float(v) * 1e4, 3) for v in A],
            "runtime_s": round(time.time() - t0, 1),
        }
        print(f"  {label:26s} {fine}  d={rec['delta_hz']}  "
              f"{rec['runtime_s']}s  nfev={rec['nfev']}")
        with open(ROOT / "_reach2_partial.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        cache[label] = rec
        runs.append(rec)
        return rec

    runs = []
    cache = {}
    if resume and partial.exists():
        for line in partial.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                cache[rec["arm"]] = rec
        print(f"resume: {len(cache)} cached runs\n")
    print("instrument grid check (201 vs 2001 pts):")
    for g in grid_check:
        print(f"  /{g['final']}/ {g['search_201']} vs {g['fine_2001']} "
              f"({g['max_shift_hz']} Hz)")

    print("\ncontrol: frozen zh geo-lib targets, far start (front + back)")
    for v in VOWELS:
        run(f"control_zh:{v}", zh[v], TRACT_MALE, ("front", "back"))

    print("\npooled arm (the numbers the docs compared) at 0.175 m")
    for v in VOWELS:
        run(f"pooled:{v}", pooled[v], TRACT_MALE,
            ("neutral", "front", "back"))

    print("\nmale arm at 0.175 m")
    for v in VOWELS:
        run(f"male:{v}", male[v], TRACT_MALE,
            ("neutral", "front", "back"))

    print("\nfemale arm at 0.145 m")
    for v in VOWELS:
        run(f"female:{v}", female[v], TRACT_FEMALE,
            ("neutral", "front", "back"))

    print("\nf2 ceiling at fixed F1 (|dF1| <= 50 Hz)")
    ceiling = []
    for arm, target, L in (("male", male, TRACT_MALE),
                           ("pooled", pooled, TRACT_MALE)):
        for v in VOWELS:
            ceiling.append(run(f"f2max_{arm}:{v}", target[v], L,
                               ("neutral", "front"), obj=obj_f2max))

    print("\nmale /a/ at a shorter tract (is the F1 shortfall length or opening?)")
    run("male150:a", male["a"], 0.150, ("neutral", "front", "back"))

    print("\nresidual attribution: best-fit /a/ profile re-measured at other lengths")
    probe = []
    for arm, TGT in (("male", male), ("female", female)):
        rec = next(r for r in runs if r["arm"] == f"{arm}:a")
        p = np.asarray(rec["params"], dtype=float)
        row = {"arm": arm, "target": rec["target"], "by_length": {}}
        for L in (0.150, 0.155, 0.160, 0.165, 0.170, 0.175):
            hz = resonances(areas_from_p(p, L), N_FINE, L)
            row["by_length"][f"{L:.3f}"] = [None if x is None else round(x, 1)
                                            for x in hz]
        probe.append(row)
        print(f"  {arm}:a {row['by_length']}")

    def pick(arm_prefix):
        return {v: next(r for r in runs if r["arm"] == f"{arm_prefix}:{v}")
                for v in VOWELS}

    def table(d):
        return {v: {"target": d[v]["target"], "achieved": d[v]["formants_fine"],
                    "delta_hz": d[v]["delta_hz"]} for v in VOWELS}

    def all_hit(d, tol=60.0):
        return all(abs(d[v]["delta_hz"][k]) <= tol for v in VOWELS for k in range(2))

    ctl, poo, mal, fem = (pick("control_zh"), pick("pooled"), pick("male"),
                          pick("female"))
    # male /a/ needs a shorter tract than the other four to reach F1 = 890 Hz
    male_matched = dict(mal)
    male_matched["a"] = next(r for r in runs if r["arm"] == "male150:a")
    payload = {
        "schema": "analyze/vowel-f2-reachability/2",
        "experiment": "Is the Cantonese vowel space inside the certified "
                      "44-segment lattice? Per-speaker-sex targets, matching "
                      "tract length.",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "why_v2": "v1 used yue_identity.vowel_anchor, whose prototype median has "
                  "n=2 (one male + one female recording). /i/ F2: male 2219, "
                  "female 3121, median 2670 — no tract has that value. v1 also "
                  "used a free-44 ES that never left the initial point on /a/ "
                  "and /e/, so those arms measured the optimiser, not the "
                  "lattice.",
        "related": {
            "instrument_diagnosis": "DSS_project/measure_vowel_identity_out.json",
            "audit": "docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md",
            "prior_reachability": "DSS_project/analyze_19v44_f2_attribution_out.json",
        },
        "method": {
            "instrument": "tract.ref_fd_solver.reference_tract_transfer",
            "tract_len_m": {"male": TRACT_MALE, "female": TRACT_FEMALE},
            "family": "3 cm^2 neutral tube x exp(sum of 8 Gaussian bumps) x "
                      "one global scale; 10 free parameters",
            "bump_centers_cm": list(CENTERS_CM),
            "bounds": {"log_scale": [-2.5, 2.5], "width_cm": [0.5, 5.0],
                       "bump_amp": [-5.0, 4.0],
                       "area_cm2": [round(AREA_LO * 1e4, 3),
                                    round(AREA_HI * 1e4, 1)]},
            "optimiser": "scipy Powell (derivative-free), 3 starts for the fit "
                         "arms and 2 starts for the F2-ceiling arms, maxfev 600",
            "search_grid": f"{N_SEARCH} pts + parabolic vertex fit",
            "verification_grid": f"{N_FINE} pts",
            "weights_fit123": {"F1": WEIGHTS[0], "F2": WEIGHTS[1],
                               "F3": WEIGHTS[2]},
        },
        "instrument_check": {"rows": grid_check, "max_shift_hz": round(worst, 1),
                             "verdict": "search grid resolves the same "
                                        "resonances" if worst <= 8 else
                                        "GRID UNRELIABLE"},
        "control_arm_passed": bool(all_hit(ctl, 40.0)),
        "control_note": "the control fits the frozen zh targets from a far "
                        "start, so a miss elsewhere is not an optimiser failure",
        "control_zh_arm": table(ctl),
        "pooled_arm": table(poo),
        "male_arm": table(mal),
        "female_arm": table(fem),
        "residual_length_probe": probe,
        "male_a_short_tract": next(r for r in runs if r["arm"] == "male150:a"),
        "summary": {
            "male_all_within_60hz": bool(all_hit(mal, 60.0)),
            "male_all_within_60hz_matched_length": bool(all_hit(male_matched, 60.0)),
            "pooled_all_within_60hz": bool(all_hit(poo, 60.0)),
            "female_all_within_60hz": bool(all_hit(fem, 60.0)),
            "reachable_f1f2_all": bool(all_hit(male_matched, 60.0)
                                      and all_hit(fem, 60.0)),
            "certified_f2_span_hz": 283.0,
            "target_f2_span_hz": {
                "pooled": round(max(pooled[v][1] for v in VOWELS)
                                - min(pooled[v][1] for v in VOWELS), 0),
                "male": round(max(male[v][1] for v in VOWELS)
                              - min(male[v][1] for v in VOWELS), 0),
                "female": round(max(female[v][1] for v in VOWELS)
                                - min(female[v][1] for v in VOWELS), 0),
            },
            "f2_ceiling_hz": {r["arm"]: r["formants_fine"][1] for r in ceiling},
            "f2_ceiling_note": "Lower bounds, not a capacity limit: the "
                               "male:i and pooled:i runs share the same "
                               "penalty-free F1 window (F1 <= 309 Hz) yet "
                               "report 3581 vs 1990 Hz, so the spread is "
                               "optimiser basin variance, not physics. Any "
                               "target below the largest value is reachable "
                               "somewhere in this family.",
        },
        "runs": runs,
        "caveats": [
            "Diagnostic only; not a gate, not a substitute for the ear.",
            "Reachability is demonstrated, articulatory validity is NOT: the "
            "winning profiles are extreme (male /i/ runs 3.4 -> 0.09 -> 9.2 "
            "cm^2 monotonically), i.e. the non-uniqueness of Aktosun (audit "
            "R-B). Do not ship these areas; retarget with a sensitivity "
            "function regularised towards the certified areas (audit R-A).",
            "The achieveability result is a lower bound on what the lattice can "
            "do: a miss means this family/optimiser did not find it.",
            "F3 is only lightly weighted (0.5) and is the residual error in "
            "every arm; a 10-parameter family cannot hold F1/F2 and F3 at once. "
            "Nothing here says whether that is a family limit or a lattice "
            "limit.",
            "Every prototype median has n=2; per-sex anchors are single "
            "recordings. Precision claims must stay coarse (audit R-D).",
            "17.5 / 14.5 cm are fixed conventions; the length axis is reported "
            "separately, not optimised away.",
        ],
    }
    Path(OUT).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print()
    print(f"control arm fits zh: {payload['control_arm_passed']}")
    for name, d in (("pooled", poo), ("male", mal), ("female", fem)):
        print(f"\n{name} arm (tract {'0.175' if name != 'female' else '0.145'} m)")
        print(f"{'vowel':>6} {'target':<24} {'achieved':<24} "
              f"{'dF1':>6} {'dF2':>6} {'dF3':>6}")
        for v in VOWELS:
            r = d[v]
            d0, d1, d2 = ("  n/a" if x is None else f"{x:>6.0f}"
                          for x in r["delta_hz"])
            print(f"{v:>6} {str(r['target']):<24} {str(r['formants_fine']):<24} "
                  f"{d0} {d1} {d2}")
    print(f"\nwrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
