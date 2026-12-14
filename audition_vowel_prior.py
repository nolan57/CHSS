# -*- coding: utf-8 -*-
"""audition_vowel_prior: A/B the prior-constrained (L3) vowel area functions
against the ear-endorsed retarget arm and against the current certified shapes.

Why a second audition
---------------------
`audition_vowel_retarget.py` (2026-12-12) established the direction: the
unconstrained retarget (L0, `analyze_vowel_retarget_out.json`) sounds more like
a Cantonese vowel than the current certified shape, and F0 300 Hz is clearer
than 150 Hz. Owner verdict: ACCEPT / `level: matched`.

But L0 is not adoptable: max/min area ratios 17-25, a collapsed pharynx, an
8.6 cm^2 pharynx feeding a 0.38 cm^2 front tube. `analyze_vowel_prior_retarget`
now fits the same five anchors under an anatomical prior ladder and reports the
residual each level costs. The L3 candidate (pharynx envelope + bounded glottal
aperture + oral constriction site) is the one worth hearing: does staying
physiologically defensible cost the perceptual gain the ear just endorsed?

So this script renders three arms through the production runtime -- same
sentence builder, F0, envelope; only the 44-segment area function changes:

    current    certified zh shape (the shipping lookup)
    retarget   L0, the shape the owner already accepted (control)
    prior      L3, the plausible fit (the candidate under test)

At the shipping-relevant register (F0 300 Hz). The decision question is
narrower than the first audition's:

    does `prior` still sound as Cantonese as `retarget`, or does plausibility
    cost the thing the ear liked?

No canonical change
-------------------
`render_sentence_runtime._a44_cache[v]` is overridden in this process only.
pcf1, the engine, the golden render and `kl_renderer.py` are untouched. Audio
goes to `audition/prior_2026-12-12/` (git-ignored like the other dumps).

Run:  python -X utf8 audition_vowel_prior.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from audition_vowel_retarget import (  # noqa: E402
    BAND_TOP, GAP_MS, PEAK, SR, TOKENS, abab, band_stats, corr, render_token,
    token_train, transfer_band_db, write_wav,
)

OUT_JSON = ROOT / "audition_vowel_prior_out.json"
AUDIO_DIR = ROOT / "audition" / "prior_2026-12-12"
L0_JSON = ROOT / "analyze_vowel_retarget_out.json"
L3_JSON = ROOT / "analyze_vowel_prior_retarget_out.json"

VOWELS = ("a", "e", "i", "o", "u")
F0S = (300.0,)
ARMS = ("current", "retarget", "prior")
PAIRS = (("prior", "current"), ("prior", "retarget"), ("retarget", "current"))

# ---------------------------------------------------------------- verdict
# The owner's ear, recorded 2026-12-12 on this second, labelled A/B.
OWNER_VERDICT = {
    "date": "2026-12-12",
    "by": "owner",
    "decision": "ACCEPT",
    "level": "matched",
    "question": "does the prior-constrained (L3) tract still sound as much "
                "like a Cantonese vowel as the ear-endorsed retarget, or does "
                "physiological plausibility cost the gain?",
    "answer": "L3 and retarget sound almost the same; both sound more like a "
              "Cantonese vowel than current",
    "register_note": "F0 300 Hz (shipping register); the 150 Hz muddiness noted "
                     "in the first audition was not re-tested here",
    "blinding": "none - labelled A/B, direction question only",
    "inverted_signal_gates": [],
    "scope": "the plausibility cost is below the ear's resolution at the "
             "steady-state vowel layer: L3 carries the same target direction as "
             "L0 at a physiological tract. It is a CANDIDATE, not an adopted "
             "geometry: the match still uses the bounded glottal aperture for "
             "four vowels (freezing it, L4, costs /a/ +101 Hz and /o/ +86 Hz) "
             "and, for /a/ and /o/, the 8 cm^2 oral ceiling. No area function is "
             "adopted by this verdict.",
}


def band_delta_db(a_band, b_band):
    """b - a over bands >= 400 Hz (first two bands are source energy)."""
    n = min(len(a_band), len(b_band))
    k = slice(2, n)
    return (np.asarray(b_band[k]) - np.asarray(a_band[k]))


def main() -> int:
    import render_sentence_runtime as R

    l0 = json.loads(L0_JSON.read_text(encoding="utf-8"))
    l3 = json.loads(L3_JSON.read_text(encoding="utf-8"))
    l0_areas = {k: np.asarray(v, dtype=float)
                for k, v in l0["proposal_a44_m2"].items()}
    l3_areas = {k: np.asarray(v, dtype=float)
                for k, v in l3["proposal_a44_m2_L3"].items()}
    l0_rows = {r["vowel"]: r for r in l0["rows"]}
    l3_rows = {r["vowel"]: r for r in l3["rows"] if r["level"] == 3}
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # capture certified areas before any override poisons the cache
    R._a44_cache.clear()
    certified = {v: np.asarray(R.a44_of(v), dtype=float).copy()
                 for v in VOWELS}

    results = []
    for f0 in F0S:
        for v in VOWELS:
            arms = {"current": certified[v], "retarget": l0_areas[v],
                    "prior": l3_areas[v]}
            print(f"  rendering /{v}/ @ {int(f0)} Hz")

            audio, band = {}, {}
            for arm in ARMS:
                audio[arm] = render_token(R, v, arms[arm], f0)
                band[arm] = band_stats(audio[arm])

            # shared gain across all three arms: not a loudness test
            peak = max(np.abs(audio[a]).max() for a in ARMS)
            gain = (PEAK / peak) if peak > 1e-9 else 1.0
            for arm in audio:
                audio[arm] = audio[arm] * gain

            pair_stats = {}
            for a, b in PAIRS:
                d_render = band_delta_db(band[a][0], band[b][0])
                d_transfer = band_delta_db(transfer_band_db(arms[a]),
                                           transfer_band_db(arms[b]))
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
                "files": names,
                "formants_hz": {
                    "current": l0_rows[v]["certified_formants_hz"],
                    "retarget": l0_rows[v]["retargeted_formants_hz"],
                    "prior": l3_rows[v]["achieved_hz"],
                    "target": l0_rows[v]["target_hz"],
                },
                "prior_residual_hz": l3_rows[v]["delta_vs_target_hz"],
                "prior_shape": l3_rows[v]["shape"],
                "pairs": pair_stats,
            })
            ps = pair_stats["prior_vs_retarget"]
            print(f"    prior vs retarget: mean|d| {ps['mean_abs_db']} dB, "
                  f"corr {ps['corr_delta']}; residual "
                  f"{l3_rows[v]['max_abs_delta_hz']} Hz")

    # ------------------------------------------------------------ sheet
    lines = ["# Audition - prior-constrained vs retarget vs current "
             "(2026-12-12)", "",
             "Same runtime, syllable and F0; only the 44-segment area function "
             "changes. `current` = certified zh, `retarget` = L0 (already "
             "accepted), `prior` = L3 plausible fit. ABAB = first, second, "
             "first, second.", ""]
    for f0 in F0S:
        lines += [f"## F0 {int(f0)} Hz", ""]
        for v in VOWELS:
            r = next(x for x in results
                     if x["vowel"] == v and x["f0_hz"] == int(f0))
            f = r["formants_hz"]
            lines += [f"### /{v}/  (current {f['current']} -> retarget "
                      f"{f['retarget']} -> prior {f['prior']} Hz; target "
                      f"{f['target']})", "",
                      f"- current: `{r['files']['current']}`",
                      f"- retarget (accepted): `{r['files']['retarget']}`",
                      f"- prior (L3): `{r['files']['prior']}`",
                      f"- ABAB prior/current: "
                      f"`{r['files']['abab_prior_vs_current']}`",
                      f"- ABAB prior/retarget: "
                      f"`{r['files']['abab_prior_vs_retarget']}`", ""]
    lines += ["## Verdict fields (owner)", "",
              "ACCEPT / REJECT / UNDECIDED, `level: matched | not matched`, "
              "and any inverted SIGNAL gate.", ""]
    Path(AUDIO_DIR / "listen.md").write_text("\n".join(lines), encoding="utf-8")

    html = ["<!doctype html><meta charset='utf-8'>",
            "<title>DSS prior-constrained vowel audition</title>",
            "<style>body{font:14px system-ui;max-width:1080px;margin:2em auto}"
            "td{padding:6px 10px;border-bottom:1px solid #ddd}"
            "audio{height:30px}small{color:#666}</style>",
            "<h1>Vowel areas - prior / retarget / current</h1>",
            "<p>Only the area function changes. <small>current = certified zh; "
            "retarget = L0, already accepted by ear; prior = L3 plausible fit. "
            "Nothing adopted.</small></p>"]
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
        "schema": "audition/vowel-prior/1",
        "experiment": "Three-arm audition (current / L0 retarget / L3 prior) of "
                      "the five male Cantonese vowels at F0 300 Hz, same "
                      "runtime and syllable.",
        "authority": "PERCEPTUAL AUTHORITY - owner listening is the verdict; "
                     "the measurements here are diagnostic only.",
        "proposals": {
            "retarget_L0": "DSS_project/analyze_vowel_retarget_out.json",
            "prior_L3": "DSS_project/analyze_vowel_prior_retarget_out.json",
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
                            "the FDTD transfer band change, bands >= 400 Hz",
        },
        "summary": {
            "n_stimuli": len(results),
            "prior_vs_retarget_mean_abs_db": {
                r["vowel"]: r["pairs"]["prior_vs_retarget"]["mean_abs_db"]
                for r in results},
            "prior_vs_current_mean_abs_db": {
                r["vowel"]: r["pairs"]["prior_vs_current"]["mean_abs_db"]
                for r in results},
            "prior_max_residual_hz": max(
                r["max_abs_delta_hz"] for r in
                (l3_rows[v] for v in VOWELS)),
            "prior_max_residual_hz_by_vowel": {
                v: l3_rows[v]["max_abs_delta_hz"] for v in VOWELS},
        },
        "rows": results,
        "owner_verdict": OWNER_VERDICT,
        "caveats": [
            "Listening aid, not evidence of correctness: L3 is one plausible "
            "member of a non-identified solution family, not the tract.",
            "Labelled, not blinded; the verdict is about direction and about "
            "whether plausibility costs the perceptual gain, not about a "
            "preference threshold.",
            "L3 still runs the certified runtime; no pcf1/engine/golden change.",
            "corr_delta is a coarse 200-Hz-band check; only the difference "
            "between arms is used, not absolute band shape.",
        ],
    }
    Path(OUT_JSON).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"\nwrote {OUT_JSON}")
    print(f"audio + listen.html -> {AUDIO_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
