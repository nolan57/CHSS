# -*- coding: utf-8 -*-
"""audition_vowel_retarget: build an A/B listening package for the five
retargeted vowel area functions against the current certified ones.

What this is
------------
`analyze_vowel_retarget_out.json` holds five area functions that hit the male
PolyU anchors to <=1.6 Hz. That is a geometric proposal, not a verdict: the
formants do not identify the tract (41 free dimensions), so the only way to
know whether the proposal moves toward Cantonese is to hear it. This script
renders both arms through the production runtime -- the SAME chain, sentence
builder, F0 and envelope -- and changes nothing except the 44-segment area
function that the runtime looks up for the final.

No canonical change
-------------------
`render_sentence_runtime._a44_cache[v]` is overridden in this process only.
The process exits, the cache dies; `pcf1`, the engine, the golden render and
`kl_renderer.py` are untouched. Audio goes to `audition/retarget_2026-12-12/`
(ignored by git, like the other audition dumps).

Bench design
------------
* one bare syllable per vowel (onset None, tone 1) -> 40 stable frames, no
  onset, no coda, no transition: the token IS the steady-state vowel;
* two registers, F0 150 Hz (F1 resolvable for all five targets) and 300 Hz;
* three identical tokens per stimulus, 90 ms apart;
* `*_ABAB.wav` alternates current / retarget / current / retarget;
* every pair is peak-normalised with a SHARED gain, so the A/B is not a
  loudness test.

Measurement (diagnostic, not acceptance)
----------------------------------------
200-Hz band energy on the token (the render-side instrument of
`measure_vowel_identity.py`; LPC is deliberately not applied to the render).
Two checks, both about the *change*, not about absolute identity:

* `mean_abs_db_from_400hz` -- how much the two renders differ;
* `corr_delta` -- correlation between the rendered band change and the
  band change predicted by the FDTD transfer functions of the two geometries.
  A high value means the render moved the way the new geometry says it should,
  i.e. the audio really carries the proposal rather than the old tract.

Run:  python -X utf8 audition_vowel_retarget.py
"""
from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from measure_vowel_identity import band_profile  # noqa: E402
from tract.ref_fd_solver import reference_tract_transfer  # noqa: E402

OUT_JSON = ROOT / "audition_vowel_retarget_out.json"
AUDIO_DIR = ROOT / "audition" / "retarget_2026-12-12"
PROPOSAL_JSON = ROOT / "analyze_vowel_retarget_out.json"

VOWELS = ("a", "e", "i", "o", "u")
F0S = (150.0, 300.0)
TOKENS = 3
GAP_MS = 90
SR = 44100
PEAK = 0.85
BAND_W = 200
BAND_TOP = 4200

# ---------------------------------------------------------------- verdict
# The owner's ear, recorded 2026-12-12 on this labelled A/B. Scope is the
# direction of the TARGET at the steady-state vowel layer -- nothing here
# says the area functions are adoptable: they are one member of a 41-dim
# solution family with max/min area ratios 17-25 (analyze_vowel_retarget).
OWNER_VERDICT = {
    "date": "2026-12-12",
    "by": "owner",
    "decision": "ACCEPT",
    "level": "matched",
    "question": "does the retargeted tract sound more like the Cantonese "
                "vowel than the certified one?",
    "answer": "retarget sounds more like a Cantonese vowel than current",
    "register_note": "F0 300 Hz is clearer and more vowel-like than F0 150 Hz",
    "blinding": "none - labelled A/B, direction question only",
    "inverted_signal_gates": [],
    "scope": "target direction at the steady-state vowel layer; no claim on "
             "syllable/word identity or on the render register; no area "
             "function adopted by this verdict",
}


def write_wav(path: Path, y: np.ndarray, sr: int = SR) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1.0, 1.0) * 32767).astype(np.int16).tobytes())


def token_train(y: np.ndarray, gap_ms: int = GAP_MS,
                n: int = TOKENS) -> np.ndarray:
    gap = np.zeros(int(SR * gap_ms / 1000.0), dtype=y.dtype)
    out = []
    for i in range(n):
        if i:
            out.append(gap)
        out.append(y)
    return np.concatenate(out)


def abab(a: np.ndarray, b: np.ndarray, gap_ms: int = GAP_MS) -> np.ndarray:
    gap = np.zeros(int(SR * gap_ms / 1000.0), dtype=a.dtype)
    out = []
    for i, seg in enumerate((a, b, a, b)):
        if i:
            out.append(gap)
        out.append(seg)
    return np.concatenate(out)


def transfer_band_db(areas, width: int = BAND_W, top: int = BAND_TOP):
    """Same 200-Hz bands, but from the FDTD transfer function of the tract."""
    f = np.arange(50.0, top + 0.5, 1.0)
    p = np.abs(reference_tract_transfer(np.asarray(areas, dtype=float), f)) ** 2
    edges = np.arange(0, top + width, width)
    return [10.0 * np.log10(p[(f >= lo) & (f < hi)].sum() + 1e-20)
            for lo, hi in zip(edges[:-1], edges[1:])]


def corr(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.std() < 1e-9 or b.std() < 1e-9:
        return None
    return round(float(np.corrcoef(a, b)[0, 1]), 3)


# The male passes (retarget / prior) solve and hear their areas on the
# 0.175 m tract. The sentence path's default voice became female (0.145 m)
# on 2026-12-12 (D-YUE-03), so this pass pins the length it was heard at.
MALE_TRACT_LEN = 0.175


def render_token(R, vowel: str, areas, f0: float) -> np.ndarray:
    R._a44_cache[vowel] = np.asarray(areas, dtype=float)
    traj = R.build_sentence(
        [{"onset": None, "final": vowel, "tone": 1}],
        base_f0=f0, sentence_id=f"AUD_{vowel.upper()}",
        tract_len=MALE_TRACT_LEN)
    y, _buf, _state = R.render_sentence(traj, tract_len=MALE_TRACT_LEN)
    return np.asarray(y, dtype=np.float64)


def band_stats(y: np.ndarray):
    # the token, not the train: one stable 200 ms segment
    seg = y[: int(0.200 * SR)]
    bd, hz = band_profile(seg, sr=SR, width=BAND_W, top=BAND_TOP)
    return bd, [int(h) for h in hz]


def main() -> int:
    import render_sentence_runtime as R

    prop = json.loads(PROPOSAL_JSON.read_text(encoding="utf-8"))
    proposals = {k: np.asarray(v, dtype=float)
                 for k, v in prop["proposal_a44_m2"].items()}
    rows = {r["vowel"]: r for r in prop["rows"]}
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # capture the certified areas BEFORE any override poisons the cache
    R._a44_cache.clear()
    certified = {v: np.asarray(R.a44_of(v), dtype=float).copy()
                 for v in VOWELS}

    results = []
    for f0 in F0S:
        for v in VOWELS:
            row = rows[v]
            arms = {"current": certified[v], "retarget": proposals[v]}
            f_geom = {
                "current": row["certified_formants_hz"],
                "retarget": row["retargeted_formants_hz"],
            }
            print(f"  rendering /{v}/ @ {int(f0)} Hz "
                  f"(du_l2 {row['change']['du_l2']})")

            audio, band = {}, {}
            for arm in ("current", "retarget"):
                audio[arm] = render_token(R, v, arms[arm], f0)
                band[arm] = band_stats(audio[arm])

            # shared gain so the A/B is not a loudness comparison
            peak = max(np.abs(audio["current"]).max(),
                       np.abs(audio["retarget"]).max())
            gain = (PEAK / peak) if peak > 1e-9 else 1.0
            for arm in audio:
                audio[arm] = audio[arm] * gain

            bd_c, _hz = band["current"]
            bd_r, _hz = band["retarget"]
            tb_c = transfer_band_db(arms["current"])
            tb_r = transfer_band_db(arms["retarget"])

            n = min(len(bd_c), len(bd_r), len(tb_c), len(tb_r))
            # vowels live above 400 Hz; the first two bands are source energy
            k = slice(2, n)
            d_render = np.asarray(bd_r[k]) - np.asarray(bd_c[k])
            d_transfer = np.asarray(tb_r[k]) - np.asarray(tb_c[k])

            stats = {
                "render_band_db": {"current": bd_c, "retarget": bd_r},
                "transfer_band_db": {"current": tb_c, "retarget": tb_r},
                "mean_abs_db_from_400hz": round(
                    float(np.mean(np.abs(d_render))), 2),
                "max_abs_db_from_400hz": round(
                    float(np.max(np.abs(d_render))), 2),
                "bands_above_2db": int(np.sum(np.abs(d_render) > 2.0)),
                "corr_delta": corr(d_render, d_transfer),
            }

            reg = f"{int(f0)}"
            names = {}
            for arm in ("current", "retarget"):
                p = AUDIO_DIR / f"{v}_{reg}hz_{arm}.wav"
                write_wav(p, token_train(audio[arm]))
                names[arm] = p.name
            p = AUDIO_DIR / f"{v}_{reg}hz_ABAB.wav"
            write_wav(p, abab(audio["current"], audio["retarget"]))
            names["abab"] = p.name

            own_wins = None
            results.append({
                "vowel": v,
                "f0_hz": int(f0),
                "files": names,
                "geometry": {
                    "current_f1f2f3_hz": [None if x is None else round(x, 1)
                                          for x in f_geom["current"]],
                    "retarget_f1f2f3_hz": [None if x is None else round(x, 1)
                                           for x in f_geom["retarget"]],
                    "target_f1f2f3_hz": row["target_hz"],
                    "du_l2": row["change"]["du_l2"],
                },
                "render": stats,
                "render_pair_distinguishable": bool(
                    stats["mean_abs_db_from_400hz"] >= 1.0),
            })
            print(f"    mean|d| {stats['mean_abs_db_from_400hz']} dB | "
                  f"corr_delta {stats['corr_delta']} | "
                  f"du_l2 {row['change']['du_l2']}")

    # ------------------------------------------------------------ sheet
    lines = ["# Audition — retargeted vowel areas vs current (2026-12-12)", ""]
    lines += ["Same runtime, same syllable, same F0; only the 44-segment area "
              "function changes. `ABAB` = current, retarget, current, "
              "retarget.", ""]
    for f0 in F0S:
        lines += [f"## F0 {int(f0)} Hz", ""]
        for v in VOWELS:
            r = next(x for x in results
                     if x["vowel"] == v and x["f0_hz"] == int(f0))
            g = r["geometry"]
            lines += [f"### /{v}/  (current {g['current_f1f2f3_hz']} -> "
                      f"retarget {g['retarget_f1f2f3_hz']} Hz; target "
                      f"{g['target_f1f2f3_hz']})", "",
                      f"- current: `{r['files']['current']}`",
                      f"- retarget: `{r['files']['retarget']}`",
                      f"- A/B alternating: `{r['files']['abab']}`", ""]
    lines += ["## Verdict fields (owner)", "",
              "ACCEPT / REJECT / UNDECIDED, `level: matched | not matched`, "
              "and any inverted SIGNAL gate.", ""]
    Path(AUDIO_DIR / "listen.md").write_text("\n".join(lines), encoding="utf-8")

    html = ["<!doctype html><meta charset='utf-8'>",
            "<title>DSS vowel retarget audition</title>",
            "<style>body{font:14px system-ui;max-width:980px;margin:2em auto}"
            "td{padding:6px 10px;border-bottom:1px solid #ddd}"
            "audio{height:30px}small{color:#666}</style>",
            "<h1>Vowel area retarget — A/B</h1>",
            "<p>Same runtime and syllable; only the 44-segment area function "
            "changes. ABAB = current, retarget, current, retarget. "
            "<small>current = certified zh shape, retarget = PolyU male anchors "
            "at the runtime length; nothing adopted.</small></p>"]
    for f0 in F0S:
        html.append(f"<h2>F0 {int(f0)} Hz</h2>")
        html.append("<table><tr><th>vowel</th><th>current</th>"
                    "<th>retarget</th><th>A/B</th></tr>")
        for v in VOWELS:
            r = next(x for x in results
                     if x["vowel"] == v and x["f0_hz"] == int(f0))
            html.append(
                f"<tr><td>/{v}/</td>"
                f"<td><audio controls src='{r['files']['current']}'></audio></td>"
                f"<td><audio controls src='{r['files']['retarget']}'></audio></td>"
                f"<td><audio controls src='{r['files']['abab']}'></audio></td>"
                "</tr>")
        html.append("</table>")
    Path(AUDIO_DIR / "listen.html").write_text("\n".join(html), encoding="utf-8")

    payload = {
        "schema": "audition/vowel-retarget/1",
        "experiment": "A/B audition of the five retargeted 44-segment vowel "
                      "areas against the current certified areas, same runtime "
                      "and syllable, two F0 registers.",
        "authority": "PERCEPTUAL AUTHORITY — owner listening is the verdict; "
                     "the measurements here are diagnostic only and are not "
                     "acceptance gates.",
        "proposal": "DSS_project/analyze_vowel_retarget_out.json",
        "audio_dir": str(AUDIO_DIR.relative_to(ROOT)).replace("\\", "/"),
        "design": {
            "syllable": {"onset": None, "final": "<vowel>", "tone": 1},
            "frames": "40 stable frames, 200 ms, no onset/coda/transition",
            "tokens_per_stimulus": TOKENS, "gap_ms": GAP_MS,
            "f0_hz": [int(x) for x in F0S],
            "normalisation": "shared peak gain per vowel/F0 across the two arms",
            "measurement": "200-Hz band energy (render instrument from "
                           "measure_vowel_identity); LPC not applied to render",
            "change_check": "Pearson corr between the rendered band change and "
                            "the FDTD transfer band change, bands >= 400 Hz",
        },
        "summary": {
            "n_stimuli": len(results),
            "all_pairs_distinguishable": all(r["render_pair_distinguishable"]
                                            for r in results),
            "mean_abs_db_from_400hz_min": min(
                r["render"]["mean_abs_db_from_400hz"] for r in results),
            "mean_abs_db_from_400hz_max": max(
                r["render"]["mean_abs_db_from_400hz"] for r in results),
            "corr_delta_min": min(
                [r["render"]["corr_delta"] for r in results
                 if r["render"]["corr_delta"] is not None] or [None]),
            "corr_delta_max": max(
                [r["render"]["corr_delta"] for r in results
                 if r["render"]["corr_delta"] is not None] or [None]),
        },
        "rows": results,
        "owner_verdict": OWNER_VERDICT,
        "caveats": [
            "Listening aid, not evidence of correctness: the retargeted "
            "profiles are one member of a 41-dimensional solution family, not "
            "an identified tract.",
            "The A/B was not blinded: the files are labelled. The verdict is "
            "about direction (closer to Cantonese?), not a preference "
            "threshold.",
            "The registered verdict is directional: it endorses the PolyU "
            "anchor as a perceptual goal at the vowel layer, not the area "
            "functions that implement it.",
            "No canonical change: the a44 cache override lives and dies in "
            "this process; pcf1/engine/golden are untouched.",
            "corr_delta is a coarse 200-Hz-band check; band quantisation and "
            "F0 harmonic spacing limit it. It only asks whether the render "
            "moved in the geometry's direction.",
            "The absolute band shape is not compared against the transfer "
            "shape: at 150-300 Hz F0 the band energies are dominated by the "
            "source harmonics and tilt, so that correlation is near zero for "
            "both arms and carries no information. Only the difference "
            "between the two arms is used.",
        ],
    }
    Path(OUT_JSON).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"\nwrote {OUT_JSON}")
    print(f"audio + listen.html -> {AUDIO_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
