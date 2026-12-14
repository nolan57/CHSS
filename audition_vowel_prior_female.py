# -*- coding: utf-8 -*-
"""audition_vowel_prior_female: three-arm audition of the female (0.145 m)
prior-constrained vowel areas.

Why
---
The owner ruled on 2026-12-12 that L3 is the official scheme and the female
group is the project default voice (DECISION_LOG 2026-12-12 (d), DR section
8i). The male audition (`audition_vowel_prior.py`) already showed the L3
plausibility cost is below the ear's resolution. The female set is a separate
fit at its own tract length (0.145 m) with its own PolyU anchors, so it needs
its own listening pass before adoption.

Arms, same runtime and instrument as the male pass:

    current    certified zh shape at 0.145 m (the shipping lookup)
    retarget   female L0, unconstrained fit at 0.145 m
    prior      female L3, plausible fit at 0.145 m (the candidate)

All three render through `render_audition_runtime.render_traj` with
`params_update={"tract_len": 0.145}`, so the only other difference is the
44-segment area function in the process-local `_a44_cache`. pcf1, the engine,
`kl_renderer.py` and the golden render are untouched. Audio goes to
`audition/prior_female_2026-12-12/` (git-ignored).

The decision question is the same, at the female register:

    does the plausible female L3 sound as much like a Cantonese vowel as the
    unconstrained female fit, and more than the certified shape?

Run:  python -X utf8 audition_vowel_prior_female.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from audition_vowel_retarget import (  # noqa: E402
    BAND_TOP, BAND_W, GAP_MS, PEAK, SR, TOKENS, abab, band_stats, corr,
    token_train, write_wav,
)
import analyze_vowel_retarget as A  # noqa: E402
from analyze_vowel_retarget import resonances  # noqa: E402

# Chunk the solver's frequency axis: the (F, 88, 88) complex matrix is ~500 MB
# at F=4151, and the transfer is element-wise in f, so chunking is exact.
_CHUNK = 96


def _chunked_transfer(areas_m2, f_hz, tract_len=0.175):
    from tract.ref_fd_solver import reference_tract_transfer as _rtt
    f = np.asarray(f_hz, dtype=np.float64)
    out = np.empty(f.shape, dtype=np.complex128)
    for i in range(0, f.size, _CHUNK):
        out[i:i + _CHUNK] = _rtt(areas_m2, f[i:i + _CHUNK],
                                 tract_len=tract_len)
    return out


A.reference_tract_transfer = _chunked_transfer  # resonances sees this

OUT_JSON = ROOT / "audition_vowel_prior_female_out.json"
AUDIO_DIR = ROOT / "audition" / "prior_female_2026-12-12"
LADDER_JSON = ROOT / "analyze_vowel_prior_retarget_female_out.json"

VOWELS = ("a", "e", "i", "o", "u")
F0S = (300.0,)
TRACT = 0.145
ARMS = ("current", "retarget", "prior")
PAIRS = (("prior", "current"), ("prior", "retarget"), ("retarget", "current"))

# ---------------------------------------------------------------- verdict
# The owner's ear, recorded 2026-12-12 on this labelled A/B (female pass), a
# separate listening decision from the male pass.
OWNER_VERDICT = {
    "date": "2026-12-12",
    "by": "owner",
    "decision": "ACCEPT",
    "level": "matched",
    "question": "does the plausible female (L3) tract still sound as much like "
                "a Cantonese vowel as the unconstrained female fit, and more "
                "than the certified shape?",
    "answer": "L3 and retarget both sound more like a Cantonese vowel than "
              "current; L3 and retarget sound almost the same, but for /e/ L3 "
              "sounds more like it than retarget",
    "answer_original": "L3和retarget都比current更像，L3和retarget几乎一样，"
                       "但/e/的发音，L3比retarget更像",
    "register_note": "F0 300 Hz (the register the owner found clearer in the "
                     "male pass); female identity tract 0.145 m",
    "blinding": "none - labelled A/B, direction question only",
    "inverted_signal_gates": [],
    "scope": "steady-state vowel layer at the female identity length; no claim "
             "on syllable/word identity. The verdict accepts the direction "
             "(L3 over retarget over current) for all five vowels and names "
             "/e/ for L3 over retarget. The 44-segment L3 tracts heard here "
             "are then written as 19-node carriers by the adoption "
             "(DECISION_LOG 2026-12-12 (f)); the acoustic distance between "
             "the heard tracts and those carriers is recorded in "
             "audition_yue_l3_female_carrier_out.json",
}


def transfer_band_db(areas, tract_len):
    """200-Hz bands from the FDTD transfer of the tract at `tract_len`."""
    f = np.arange(50.0, BAND_TOP + 0.5, 1.0)
    p = np.abs(A.reference_tract_transfer(
        np.asarray(areas, dtype=float), f, tract_len=tract_len)) ** 2
    edges = np.arange(0, BAND_TOP + BAND_W, BAND_W)
    return [10.0 * np.log10(p[(f >= lo) & (f < hi)].sum() + 1e-20)
            for lo, hi in zip(edges[:-1], edges[1:])]


def render_token(R, vowel, areas, f0, tract_len):
    R._a44_cache[vowel] = np.asarray(areas, dtype=float)
    traj = R.build_sentence(
        [{"onset": None, "final": vowel, "tone": 1}],
        base_f0=f0, sentence_id=f"AUDF_{vowel.upper()}")
    y, _buf, _state = R.rar.render_traj(
        traj, f0_regime="sentence", params_update={"tract_len": tract_len})
    return np.asarray(y, dtype=np.float64)


def band_delta_db(a_band, b_band):
    n = min(len(a_band), len(b_band))
    k = slice(2, n)
    return (np.asarray(b_band[k]) - np.asarray(a_band[k]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tract-len", type=float, default=TRACT)
    args = ap.parse_args()
    tract = float(args.tract_len)

    import render_sentence_runtime as R

    ladder = json.loads(LADDER_JSON.read_text(encoding="utf-8"))
    rows = ladder["rows"]
    l0 = {r["vowel"]: r for r in rows if r["level"] == 0}
    l3 = {r["vowel"]: r for r in rows if r["level"] == 3}
    l0_areas = {v: np.asarray(l0[v]["m2"], dtype=float) for v in VOWELS}
    l3_areas = {v: np.asarray(l3[v]["m2"], dtype=float) for v in VOWELS}
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # capture certified areas before the cache override
    R._a44_cache.clear()
    certified = {v: np.asarray(R.a44_of(v), dtype=float).copy()
                 for v in VOWELS}
    current_f = {v: resonances(certified[v], 2001, tract_len=tract)
                 for v in VOWELS}

    results = []
    for f0 in F0S:
        for v in VOWELS:
            arms = {"current": certified[v], "retarget": l0_areas[v],
                    "prior": l3_areas[v]}
            print(f"  rendering /{v}/ @ {int(f0)} Hz, {tract} m")

            audio, band = {}, {}
            for arm in ARMS:
                audio[arm] = render_token(R, v, arms[arm], f0, tract)
                band[arm] = band_stats(audio[arm])

            peak = max(np.abs(audio[a]).max() for a in ARMS)
            gain = (PEAK / peak) if peak > 1e-9 else 1.0
            for arm in audio:
                audio[arm] = audio[arm] * gain

            pair_stats = {}
            for a, b in PAIRS:
                d_render = band_delta_db(band[a][0], band[b][0])
                d_transfer = band_delta_db(transfer_band_db(arms[a], tract),
                                           transfer_band_db(arms[b], tract))
                pair_stats[f"{a}_vs_{b}"] = {
                    "mean_abs_db": round(float(np.mean(np.abs(d_render))), 2),
                    "max_abs_db": round(float(np.max(np.abs(d_render))), 2),
                    "bands_above_2db": int(np.sum(np.abs(d_render) > 2.0)),
                    "corr_delta": corr(d_render, d_transfer),
                }

            reg = f"{int(f0)}"
            names = {}
            for arm in ARMS:
                p = AUDIO_DIR / f"{v}_{reg}hz_{arm}.wav"
                write_wav(p, token_train(audio[arm]))
                names[arm] = p.name
            for a, b in PAIRS:
                p = AUDIO_DIR / f"{v}_{reg}hz_ABAB_{a}_vs_{b}.wav"
                write_wav(p, abab(audio[a], audio[b]))
                names[f"abab_{a}_vs_{b}"] = p.name

            results.append({
                "vowel": v,
                "f0_hz": int(f0),
                "tract_len_m": tract,
                "files": names,
                "formants_hz": {
                    "current": current_f[v],
                    "retarget": l0[v]["achieved_hz"],
                    "prior": l3[v]["achieved_hz"],
                    "target": l0[v]["target_hz"],
                },
                "prior_residual_hz": l3[v]["delta_vs_target_hz"],
                "prior_max_abs_residual_hz": l3[v]["max_abs_delta_hz"],
                "prior_fit_stop": l3[v].get("fit_stop"),
                "prior_shape": l3[v]["shape"],
                "pairs": pair_stats,
            })
            ps = pair_stats["prior_vs_retarget"]
            print(f"    prior vs retarget: mean|d| {ps['mean_abs_db']} dB, "
                  f"corr {ps['corr_delta']}; residual "
                  f"{l3[v]['max_abs_delta_hz']} Hz")

    # ------------------------------------------------------------ sheet
    lines = [f"# Audition - female prior vs retarget vs current "
             f"({tract} m, 2026-12-12)", "",
             "Same runtime, syllable and F0; only the 44-segment area function "
             "and the tract length change. `current` = certified zh, "
             "`retarget` = female L0 (unconstrained), `prior` = female L3 "
             "(plausible). ABAB = first, second, first, second.", ""]
    for f0 in F0S:
        lines += [f"## F0 {int(f0)} Hz", ""]
        for v in VOWELS:
            r = next(x for x in results
                     if x["vowel"] == v and x["f0_hz"] == int(f0))
            f = r["formants_hz"]
            lines += [f"### /{v}/  (current {_r(f['current'])} -> retarget "
                      f"{_r(f['retarget'])} -> prior {_r(f['prior'])} Hz; "
                      f"target {_r(f['target'])})", "",
                      f"- current: `{r['files']['current']}`",
                      f"- retarget: `{r['files']['retarget']}`",
                      f"- prior (L3): `{r['files']['prior']}`",
                      f"- ABAB prior/current: "
                      f"`{r['files']['abab_prior_vs_current']}`",
                      f"- ABAB prior/retarget: "
                      f"`{r['files']['abab_prior_vs_retarget']}`", ""]
    vd = OWNER_VERDICT
    lines += ["## Verdict (owner)", "",
              f"- {vd['date']}: **{vd['decision']}**, level `{vd['level']}`",
              f"- {vd['answer']}",
              f"- 原话：{vd['answer_original']}", ""]
    Path(AUDIO_DIR / "listen.md").write_text("\n".join(lines), encoding="utf-8")

    html = ["<!doctype html><meta charset='utf-8'>",
            "<title>DSS female prior audition</title>",
            "<style>body{font:14px system-ui;max-width:1080px;margin:2em auto}"
            "td{padding:6px 10px;border-bottom:1px solid #ddd}"
            "audio{height:30px}small{color:#666}</style>",
            "<h1>Female vowel areas - prior / retarget / current</h1>",
            f"<p>0.145 m, F0 300 Hz. Only the areas change. <small>current = "
            "certified zh; retarget = female L0 (unconstrained); prior = "
            "female L3.</small></p>",
            f"<p>Owner verdict {vd['date']}: <b>{vd['decision']}</b> "
            f"(level {vd['level']}) - {vd['answer']}</p>"]
    for f0 in F0S:
        html.append(f"<h2>F0 {int(f0)} Hz</h2>")
        html.append("<table><tr><th>vowel</th><th>current</th>"
                    "<th>retarget</th><th>prior (L3)</th>"
                    "<th>prior/current</th><th>prior/retarget</th></tr>")
        for v in VOWELS:
            r = next(x for x in results
                     if x["vowel"] == v and x["f0_hz"] == int(f0))
            html.append(
                f"<tr><td>/{v}/</td>"
                f"<td><audio controls src='{r['files']['current']}'></audio></td>"
                f"<td><audio controls src='{r['files']['retarget']}'></audio></td>"
                f"<td><audio controls src='{r['files']['prior']}'></audio></td>"
                f"<td><audio controls "
                f"src='{r['files']['abab_prior_vs_current']}'></audio></td>"
                f"<td><audio controls "
                f"src='{r['files']['abab_prior_vs_retarget']}'></audio></td>"
                "</tr>")
        html.append("</table>")
    Path(AUDIO_DIR / "listen.html").write_text("\n".join(html), encoding="utf-8")

    payload = {
        "schema": "audition/vowel-prior-female/1",
        "experiment": "Three-arm audition (current / female L0 / female L3) of "
                      "the five Cantonese vowels at F0 300 Hz and 0.145 m; "
                      "same runtime, syllable and gain.",
        "authority": "PERCEPTUAL AUTHORITY - owner listening is the verdict; "
                     "the measurements here are diagnostic only.",
        "sex": "female",
        "tract_len_m": tract,
        "proposals": {
            "ladder": "DSS_project/analyze_vowel_prior_retarget_female_out.json",
        },
        "audio_dir": str(AUDIO_DIR.relative_to(ROOT)).replace("\\", "/"),
        "design": {
            "arms": list(ARMS),
            "syllable": {"onset": None, "final": "<vowel>", "tone": 1},
            "frames": "40 stable frames, 200 ms, no onset/coda/transition",
            "tokens_per_stimulus": TOKENS, "gap_ms": GAP_MS,
            "f0_hz": [int(x) for x in F0S],
            "normalisation": "shared peak gain across all three arms",
            "measurement": "200-Hz band energy (render instrument from "
                           "measure_vowel_identity); LPC not applied to render",
            "change_check": "Pearson corr between the rendered band change and "
                            "the FDTD transfer band change at 0.145 m, bands "
                            ">= 400 Hz",
        },
        "summary": {
            "n_stimuli": len(results),
            "prior_vs_retarget_mean_abs_db": {
                r["vowel"]: r["pairs"]["prior_vs_retarget"]["mean_abs_db"]
                for r in results},
            "prior_vs_current_mean_abs_db": {
                r["vowel"]: r["pairs"]["prior_vs_current"]["mean_abs_db"]
                for r in results},
            "prior_max_residual_hz_by_vowel": {
                r["vowel"]: r["prior_max_abs_residual_hz"] for r in results},
            "prior_fit_stop_by_vowel": {
                r["vowel"]: r["prior_fit_stop"] for r in results},
        },
        "rows": results,
        "owner_verdict": OWNER_VERDICT,
        "caveats": [
            "Listening aid, not evidence of correctness: L3 is one plausible "
            "member of a non-identified solution family, not the tract.",
            "Labelled, not blinded; the verdict is about direction, not a "
            "preference threshold.",
            "The female /i/ F3 anchor is missing in the registry, so /i/ is "
            "fitted on F1/F2 only; no value is imputed.",
            "This pass renders at 0.145 m. The existing R6/R7 female-variant "
            "source layer renders at 0.16 m; the two are separate axes (DR "
            "section 8i) and this audition does not merge them.",
            "The audition itself adopts nothing: L3 runs through the runtime "
            "with a process-local area override. The carrier adoption is a "
            "separate step (DECISION_LOG 2026-12-12 (f)).",
            "`prior_fit_stop` per row: `converged` = the constraint set reaches "
            "the anchors, `stalled_no_gain`/`budget` = a boundary, so the "
            "residual shown is anatomical rather than arithmetic.",
        ],
    }
    Path(OUT_JSON).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"\nwrote {OUT_JSON}")
    print(f"audio + listen.html -> {AUDIO_DIR}")
    return 0


def _r(x):
    """Hz for the markdown sheet, tolerating missing anchors."""
    if x is None:
        return "null"
    return "[" + ", ".join("null" if y is None else f"{y:.0f}"
                           for y in x) + "]"


if __name__ == "__main__":
    raise SystemExit(main())
