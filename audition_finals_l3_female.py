# -*- coding: utf-8 -*-
"""audition_finals_l3_female: three-arm audition of the eight un-adopted
compound finals at the 0.145 m identity length.

Why
---
The five monophthongs now ship female L3 carriers (D-YUE-03). The eight
compound finals `ei ai ui aau eoi ou au iu` still use their zh profiles,
selected at 0.175 m and rendered 17% shorter (~+21% formant shift). This
pass gives the owner the same three-arm A/B used for the vowels, on those
finals, so a listening decision can close the registered gap.

Arms (same runtime, syllable, F0 and shared gain):

    current    shipped zh static profile (pcf1_canonical_phonemes.json)
    l0         L0 unconstrained refit at 0.145 m to the certified formants
    prior      L2/L3 plausible refit at 0.145 m (the candidate)

`prior` is drawn from the L3 row of `analyze_finals_l3_ladder_out.json`.
For compound finals no single place band is asserted, so L2 and L3 use the
same prior set and `prior` is that plausible solution (see the ladder's
caveat). All three render through `render_sentence_runtime` with
`params_update={"tract_len": 0.145}`; only the process-local `_a44_cache`
entry for the final changes. pcf1, the engine, the renderer default and the
golden render are untouched.

This package is EVIDENCE ONLY: `owner_verdict` is empty until the owner
listens (a new EXPERIMENT_LOG block, R-9, is required on a verdict).

Run:  python -X utf8 audition_finals_l3_female.py
Out:  audition_finals_l3_female_out.json
      audition/finals_female_2026-12-14/ (git-ignored)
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

_CHUNK = 96


def _chunked_transfer(areas_m2, f_hz, tract_len=0.175):
    from tract.ref_fd_solver import reference_tract_transfer as _rtt
    f = np.asarray(f_hz, dtype=np.float64)
    out = np.empty(f.shape, dtype=np.complex128)
    for i in range(0, f.size, _CHUNK):
        out[i:i + _CHUNK] = _rtt(areas_m2, f[i:i + _CHUNK],
                                 tract_len=tract_len)
    return out


A.reference_tract_transfer = _chunked_transfer

FINALS = ("ei", "ai", "ui", "aau", "eoi", "ou", "au", "iu")
F0S = (300.0,)
TRACT = 0.145
ARMS = ("current", "l0", "prior")
PAIRS = (("prior", "current"), ("prior", "l0"), ("l0", "current"))

LADDER_JSON = ROOT / "analyze_finals_l3_ladder_out.json"
OUT_JSON = ROOT / "audition_finals_l3_female_out.json"
AUDIO_DIR = ROOT / "audition" / "finals_female_2026-12-14"

OWNER_VERDICT = {
    "date": None,
    "by": "owner",
    "decision": None,
    "level": None,
    "question": "For each of the eight compound finals, does the plausible "
                "L2/L3 refit at 0.145 m sound as much like the Cantonese "
                "final as the unconstrained L0, and more than the shipped "
                "zh profile (which was solved at 0.175 m)?",
    "answer": None,
    "blinding": "none - labelled A/B, direction question only",
    "inverted_signal_gates": [],
    "scope": "static steady-state token for each compound final (its "
             "certified LPC nucleus median formants), not a claim on the "
             "full diphthong trajectory or on word/sentence identity.",
}


def transfer_band_db(areas, tract_len):
    f = np.arange(50.0, BAND_TOP + 0.5, 1.0)
    p = np.abs(A.reference_tract_transfer(
        np.asarray(areas, dtype=float), f, tract_len=tract_len)) ** 2
    edges = np.arange(0, BAND_TOP + BAND_W, BAND_W)
    return [10.0 * np.log10(p[(f >= lo) & (f < hi)].sum() + 1e-20)
            for lo, hi in zip(edges[:-1], edges[1:])]


def render_token(R, final, areas, f0, tract_len):
    R._a44_cache[final] = np.asarray(areas, dtype=float)
    traj = R.build_sentence(
        [{"onset": None, "final": final, "tone": 1}],
        base_f0=f0, sentence_id=f"AUD_{final.upper()}")
    y, _buf, _state = R.rar.render_traj(
        traj, f0_regime="sentence", params_update={"tract_len": tract_len})
    return np.asarray(y, dtype=np.float64)


def band_delta_db(a_band, b_band):
    n = min(len(a_band), len(b_band))
    k = slice(2, n)
    return (np.asarray(b_band[k]) - np.asarray(a_band[k]))


def _r(xs):
    return [None if x is None or x != x else round(float(x)) for x in xs]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tract-len", type=float, default=TRACT)
    args = ap.parse_args()
    tract = float(args.tract_len)

    if not LADDER_JSON.exists():
        raise SystemExit(f"no ladder: {LADDER_JSON} "
                         "(run analyze_finals_l3_ladder.py)")

    import render_sentence_runtime as R

    ladder = json.loads(LADDER_JSON.read_text(encoding="utf-8"))
    l0 = {r["vowel"]: r for r in ladder["rows"] if r["level"] == 0}
    l3 = {r["vowel"]: r for r in ladder["rows"] if r["level"] == 3}
    l0_areas = {f: np.asarray(l0[f]["m2"], dtype=float) for f in FINALS}
    l3_areas = {f: np.asarray(l3[f]["m2"], dtype=float) for f in FINALS}
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    R._a44_cache.clear()
    certified = {f: np.asarray(R.a44_of(f), dtype=float).copy()
                 for f in FINALS}
    current_f = {f: resonances(certified[f], 2001, tract_len=tract)
                 for f in FINALS}

    results = []
    for f0 in F0S:
        for f in FINALS:
            arms = {"current": certified[f], "l0": l0_areas[f],
                    "prior": l3_areas[f]}
            print(f"  rendering /{f}/ @ {int(f0)} Hz, {tract} m", flush=True)

            audio, band = {}, {}
            for arm in ARMS:
                audio[arm] = render_token(R, f, arms[arm], f0, tract)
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
                p = AUDIO_DIR / f"{f}_{reg}hz_{arm}.wav"
                write_wav(p, token_train(audio[arm]))
                names[arm] = p.name
            for a, b in PAIRS:
                p = AUDIO_DIR / f"{f}_{reg}hz_ABAB_{a}_vs_{b}.wav"
                write_wav(p, abab(audio[a], audio[b]))
                names[f"abab_{a}_vs_{b}"] = p.name

            results.append({
                "final": f,
                "f0_hz": int(f0),
                "tract_len_m": tract,
                "files": names,
                "formants_hz": {
                    "current": current_f[f],
                    "l0": l0[f]["achieved_hz"],
                    "prior": l3[f]["achieved_hz"],
                    "target": l0[f]["target_hz"],
                },
                "prior_delta_vs_target_hz": l3[f]["delta_vs_target_hz"],
                "prior_max_abs_residual_hz": l3[f]["max_abs_delta_hz"],
                "prior_fit_stop": l3[f].get("fit_stop"),
                "pairs": pair_stats,
            })
            ps = pair_stats["prior_vs_current"]
            print(f"    prior vs current: mean|d| {ps['mean_abs_db']} dB, "
                  f"corr {ps['corr_delta']}; residual "
                  f"{l3[f]['max_abs_delta_hz']} Hz", flush=True)

    # ---- listening sheet ---------------------------------------------------
    lines = [f"# Audition - eight compound finals, L2/L3 / L0 / current "
             f"({tract} m, 2026-12-14)", "",
             "Same runtime, syllable, F0 and shared gain; only the static "
             "44-segment area function changes. `current` = shipped zh "
             "profile (solved at 0.175 m), `l0` = unconstrained refit at "
             "0.145 m, `prior` = plausible (L2/L3) refit at 0.145 m. "
             "ABAB = first, second, first, second.", ""]
    for f0 in F0S:
        lines += [f"## F0 {int(f0)} Hz", ""]
        for f in FINALS:
            r = next(x for x in results
                     if x["final"] == f and x["f0_hz"] == int(f0))
            fm = r["formants_hz"]
            lines += [f"### /{f}/  (current {_r(fm['current'])} -> l0 "
                      f"{_r(fm['l0'])} -> prior {_r(fm['prior'])} Hz; "
                      f"target {_r(fm['target'])})", "",
                      f"- current: `{r['files']['current']}`",
                      f"- l0: `{r['files']['l0']}`",
                      f"- prior (L2/L3): `{r['files']['prior']}`",
                      f"- ABAB prior/current: "
                      f"`{r['files']['abab_prior_vs_current']}`",
                      f"- ABAB prior/l0: "
                      f"`{r['files']['abab_prior_vs_l0']}`", ""]
    lines += ["## Verdict (owner)", "",
              "- pending - verdict fields are empty.",
              "- Question: " + OWNER_VERDICT["question"], ""]
    (AUDIO_DIR / "listen.md").write_text("\n".join(lines), encoding="utf-8")

    html = ["<!doctype html><meta charset='utf-8'>",
            "<title>DSS finals L3 audition</title>",
            "<style>body{font:14px system-ui;max-width:1120px;margin:2em auto}"
            "td{padding:6px 10px;border-bottom:1px solid #ddd}"
            "audio{height:30px}small{color:#666}</style>",
            "<h1>Eight compound finals - L2/L3 / L0 / current</h1>",
            f"<p>{tract} m, F0 300 Hz. Only the areas change. <small>current = "
            "shipped zh profile at 0.175 m; l0 = unconstrained refit; prior = "
            "plausible L2/L3 refit, both at 0.145 m.</small></p>",
            "<p>Owner verdict: <b>pending</b>.</p>"]
    html.append("<table><tr><th>final</th><th>current</th><th>l0</th>"
                "<th>prior</th><th>prior/current</th><th>prior/l0</th></tr>")
    for f in FINALS:
        r = next(x for x in results if x["final"] == f)
        html.append(
            f"<tr><td>/{f}/</td>"
            f"<td><audio controls src='{r['files']['current']}'></audio></td>"
            f"<td><audio controls src='{r['files']['l0']}'></audio></td>"
            f"<td><audio controls src='{r['files']['prior']}'></audio></td>"
            f"<td><audio controls "
            f"src='{r['files']['abab_prior_vs_current']}'></audio></td>"
            f"<td><audio controls "
            f"src='{r['files']['abab_prior_vs_l0']}'></audio></td>"
            "</tr>")
    html.append("</table>")
    (AUDIO_DIR / "listen.html").write_text("\n".join(html), encoding="utf-8")

    payload = {
        "schema": "audition/finals-l3-female/1",
        "experiment": "Three-arm audition (current / L0 / L2-L3) of the eight "
                      "un-adopted yue compound finals at F0 300 Hz and "
                      "0.145 m; same runtime, syllable and gain.",
        "authority": "PERCEPTUAL AUTHORITY - owner listening is the verdict; "
                     "the measurements here are diagnostic only.",
        "tract_len_m": tract,
        "finals": list(FINALS),
        "proposals": {"ladder": "DSS_project/analyze_finals_l3_ladder_out.json"},
        "audio_dir": str(AUDIO_DIR.relative_to(ROOT)).replace("\\", "/"),
        "design": {
            "arms": list(ARMS),
            "syllable": {"onset": None, "final": "<final>", "tone": 1},
            "frames": "static steady-state nucleus token, no onset/coda",
            "tokens_per_stimulus": TOKENS, "gap_ms": GAP_MS,
            "f0_hz": [int(x) for x in F0S],
            "normalisation": "shared peak gain across all three arms",
            "measurement": "200-Hz band energy; LPC not applied to render",
            "change_check": "Pearson corr between the rendered band change and "
                            "the FDTD transfer band change at 0.145 m, bands "
                            ">= 400 Hz",
        },
        "summary": {
            "n_stimuli": len(results),
            "prior_vs_current_mean_abs_db": {
                r["final"]: r["pairs"]["prior_vs_current"]["mean_abs_db"]
                for r in results},
            "prior_vs_l0_mean_abs_db": {
                r["final"]: r["pairs"]["prior_vs_l0"]["mean_abs_db"]
                for r in results},
            "prior_max_residual_hz": {
                r["final"]: r["prior_max_abs_residual_hz"] for r in results},
        },
        "results": results,
        "owner_verdict": OWNER_VERDICT,
        "evidence_only": True,
        "not_adopted": True,
        "notes": [
            "Static-nucleus approximation: each compound final is rendered as "
            "one steady-state token at its certified LPC nucleus median "
            "formants; the full diphthong trajectory is not claimed.",
            "This package is not an adoption: owner_verdict is empty and no "
            "pcf1 file, carrier, renderer default or golden is changed.",
        ],
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"AUDITION PASS ({len(results)} stimuli) -> {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
