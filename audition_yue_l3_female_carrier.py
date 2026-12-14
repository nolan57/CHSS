# -*- coding: utf-8 -*-
"""audition_yue_l3_female_carrier: the adopted carrier against the tract the
owner heard, and the sentence voice before / after the adoption.

Why
---
The female audition (`audition_vowel_prior_female.py`) played the 44-segment
L3 tracts, and the owner accepted them (DECISION_LOG 2026-12-12 (f)). The
geometry contract stores 19 nodes only, so the adoption
(`adopt_l3_female_carriers.py`, D-YUE-03) ships their bounded projections,
a44 = clip(B @ a19). What the canonical path plays is therefore close to,
not identical with, what was heard. This pass measures how close, and gives
the owner the A/B.

Block 1, per vowel at F0 300 Hz and 0.145 m, one shared peak gain:

    heard      the L3 tract of the audition (`prior` arm), through that
               audition's own render path
    adopted    pcf1_yue_l3_female.json through the canonical sentence path
               (canonical_a44_of -> build_sentence -> render_sentence)

Distance is 200-Hz band energy, the instrument of the three auditions. The
reference is the owner's own resolution from the previous pass, where L3 vs
retarget at 0.5-3.5 dB mean |delta| was "几乎一样".

Block 2, whole sentences: `before` is the pre-adoption voice (zh profiles on
the 0.175 m tract, pinned through `tract_len`), `after` is the canonical
path. The golden script's `before` must reproduce the pre-adoption golden
hash and its `after` the blessed one, so the pair is exactly the change the
golden re-bless names.

Run:  python -X utf8 audition_yue_l3_female_carrier.py
Out:  audition_yue_l3_female_carrier_out.json
      audition/prior_female_2026-12-12/adopted/ (git-ignored)
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from audition_vowel_retarget import (  # noqa: E402
    PEAK, abab, band_stats, corr, token_train, write_wav,
)
import audition_vowel_prior_female as F  # noqa: E402

OUT_JSON = ROOT / "audition_yue_l3_female_carrier_out.json"
AUDIO_DIR = ROOT / "audition" / "prior_female_2026-12-12" / "adopted"
CARRIER = ROOT / "pcf1_yue_l3_female.json"
GOLDEN = ROOT / "golden" / "render_baseline.json"

OLD_GOLDEN_SHA16 = "29ca16351a9506c0"   # golden/render_baseline.json before D-YUE-03
OLD_TRACT_LEN = 0.175
VOWELS = F.VOWELS
F0 = 300.0
TRACT = F.TRACT

SENTENCES = {
    "golden": {
        "text": "ma / nei / hou (the golden script)",
        "sentence_id": "GOLDEN_CANONICAL", "base_f0": 340.0,
        "syllables": [
            {"onset": "m", "final": "a", "tone": 1},
            {"onset": "n", "final": "ei", "tone": 5},
            {"onset": "h", "final": "ou", "tone": 2}],
    },
    "smoke": {
        "text": "ngo / tang / tou / ma / ma (the runtime smoke sentence)",
        "sentence_id": "SMOKE", "base_f0": 340.0,
        "syllables": [
            {"onset": "ŋ", "final": "o", "tone": 4},
            {"onset": "t", "aspirated": True, "final": "e", "tone": 1,
             "coda": "ŋ"},
            {"onset": "t", "aspirated": False, "final": "ou", "tone": 3},
            {"onset": "m", "final": "a", "tone": 4},
            {"onset": "m", "final": "a", "tone": 1}],
    },
}

# ---------------------------------------------------------------- verdict
# Left empty: the owner's ear on the carrier that actually ships and on the
# sentence voice built from it. Fill after listening, the same way as the
# three earlier passes.
OWNER_VERDICT = {
    "date": None,
    "by": "owner",
    "decision": None,
    "level": None,
    "question": "does the adopted 19-node carrier sound like the L3 you "
                "accepted, per vowel; and does the sentence voice built from "
                "it hold up against the voice before the adoption?",
    "answer": None,
    "blinding": "none - labelled A/B, direction question only",
    "inverted_signal_gates": [],
    "scope": "steady-state vowel layer for block 1; whole sentences for "
             "block 2, where the eight finals not adopted (ei, ou here) are "
             "zh profiles at the identity length and were never heard at "
             "0.145 m",
}


def _sha16(y):
    return hashlib.sha256(
        np.asarray(y, dtype=np.float64).astype(np.float32).tobytes()
    ).hexdigest()[:16]


def main() -> int:
    import render_sentence_runtime as R

    art = json.loads(CARRIER.read_text(encoding="utf-8"))
    ladder = json.loads(F.LADDER_JSON.read_text(encoding="utf-8"))
    audition = json.loads(F.OUT_JSON.read_text(encoding="utf-8"))
    l3 = {r["vowel"]: r for r in ladder["rows"] if r["level"] == 3}
    reference = audition["summary"]["prior_vs_retarget_mean_abs_db"]
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ block 1
    rows = []
    for v in VOWELS:
        heard_areas = np.asarray(l3[v]["m2"], dtype=float)
        y_heard = F.render_token(R, v, heard_areas, F0, TRACT)
        R._a44_cache.pop(v, None)
        adopted_areas = np.asarray(R.canonical_a44_of(v), dtype=float).copy()
        traj = R.build_sentence(
            [{"onset": None, "final": v, "tone": 1}],
            base_f0=F0, sentence_id=f"ADA_{v.upper()}")
        y_adopted = np.asarray(R.render_sentence(traj)[0], dtype=np.float64)

        peak = max(float(np.abs(y_heard).max()), float(np.abs(y_adopted).max()))
        gain = (PEAK / peak) if peak > 1e-9 else 1.0
        audio = {"heard": y_heard * gain, "adopted": y_adopted * gain}
        band = {k: band_stats(x) for k, x in audio.items()}
        d_render = F.band_delta_db(band["heard"][0], band["adopted"][0])
        d_transfer = F.band_delta_db(
            F.transfer_band_db(heard_areas, TRACT),
            F.transfer_band_db(adopted_areas, TRACT))
        names = {}
        for k, x in audio.items():
            p = AUDIO_DIR / f"{v}_300hz_{k}.wav"
            write_wav(p, token_train(x))
            names[k] = p.name
        p = AUDIO_DIR / f"{v}_300hz_ABAB_heard_vs_adopted.wav"
        write_wav(p, abab(audio["heard"], audio["adopted"]))
        names["abab"] = p.name

        comp = art["components"][v]
        f_heard = l3[v]["achieved_hz"]
        f_adopted = comp["projected_formants_hz"]
        rows.append({
            "vowel": v,
            "files": names,
            "heard_vs_adopted": {
                "mean_abs_db": round(float(np.mean(np.abs(d_render))), 2),
                "max_abs_db": round(float(np.max(np.abs(d_render))), 2),
                "bands_above_2db": int(np.sum(np.abs(d_render) > 2.0)),
                "corr_delta": corr(d_render, d_transfer),
            },
            "reference_l3_vs_retarget_mean_abs_db": reference[v],
            "formants_hz": {"heard_l3": f_heard, "adopted": f_adopted,
                            "target": comp["target_hz"]},
            "formant_delta_hz": [
                None if (a is None or b is None) else round(float(a - b), 1)
                for a, b in zip(f_adopted, f_heard)],
            "area_worst_ratio_adopted_over_heard": round(float(np.max(np.abs(
                np.log(np.clip(adopted_areas, 1e-9, None)
                    / np.clip(heard_areas, 1e-9, None))))), 3),
            "adopted_fit_stop": comp["fit_stop"],
        })
        ps = rows[-1]["heard_vs_adopted"]
        print(f"  /{v}/  heard vs adopted: mean|d| {ps['mean_abs_db']} dB, "
              f"max {ps['max_abs_db']} dB  (L3 vs retarget was "
              f"{reference[v]} dB)  df {rows[-1]['formant_delta_hz']} Hz")

    # ------------------------------------------------------------ block 2
    def render_before(spec):
        """The pre-adoption voice: zh profiles on the 0.175 m tract."""
        R._a44_cache.clear()
        for k in R._pkg()["components"]:
            R._a44_cache[k] = np.asarray(R.a44_of(k), dtype=float)
        traj = R.build_sentence(spec["syllables"], base_f0=spec["base_f0"],
                                sentence_id=spec["sentence_id"],
                                tract_len=OLD_TRACT_LEN)
        y = np.asarray(R.render_sentence(traj, tract_len=OLD_TRACT_LEN)[0],
                       dtype=np.float64)
        R._a44_cache.clear()
        return y

    def render_after(spec):
        R._a44_cache.clear()
        traj = R.build_sentence(spec["syllables"], base_f0=spec["base_f0"],
                                sentence_id=spec["sentence_id"])
        return np.asarray(R.render_sentence(traj)[0], dtype=np.float64)

    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    srows = []
    for name, spec in SENTENCES.items():
        y_b, y_a = render_before(spec), render_after(spec)
        peak = max(float(np.abs(y_b).max()), float(np.abs(y_a).max()))
        gain = (PEAK / peak) if peak > 1e-9 else 1.0
        audio = {"before": y_b * gain, "after": y_a * gain}
        names = {}
        for k, x in audio.items():
            p = AUDIO_DIR / f"sentence_{name}_{k}.wav"
            write_wav(p, x)
            names[k] = p.name
        p = AUDIO_DIR / f"sentence_{name}_ABAB_before_vs_after.wav"
        write_wav(p, abab(audio["before"], audio["after"]))
        names["abab"] = p.name
        row = {
            "sentence": name, "text": spec["text"], "base_f0_hz": spec["base_f0"],
            "finals": [s["final"] for s in spec["syllables"]],
            "files": names,
            "duration_s": round(float(y_a.size) / 44100.0, 3),
            "before_sha16": _sha16(y_b), "after_sha16": _sha16(y_a),
            "before_rms_dbfs": round(float(20 * np.log10(
                float(np.sqrt(np.mean(y_b ** 2))) + 1e-12)), 2),
            "after_rms_dbfs": round(float(20 * np.log10(
                float(np.sqrt(np.mean(y_a ** 2))) + 1e-12)), 2),
        }
        if name == "golden":
            row["before_equals_old_golden"] = (
                row["before_sha16"] == OLD_GOLDEN_SHA16)
            row["after_equals_blessed_golden"] = (
                row["after_sha16"] == golden["sha256_float32"][:16])
        srows.append(row)
        print(f"  sentence {name}: before {row['before_sha16']} after "
              f"{row['after_sha16']}"
              + (f" | old golden {OLD_GOLDEN_SHA16} blessed "
                 f"{golden['sha256_float32'][:16]}" if name == "golden" else ""))

    # ------------------------------------------------------------ sheet
    md = ["# Adopted carrier vs the heard L3, and the sentence voice "
          "before / after (2026-12-12)", "",
          "Block 1: F0 300 Hz, 0.145 m, one shared peak gain per vowel. "
          "`heard` = the 44-segment L3 tract of the audition; `adopted` = "
          "the 19-node carrier the canonical path plays. ABAB = heard, "
          "adopted, heard, adopted.", ""]
    for r in rows:
        ps = r["heard_vs_adopted"]
        md += [f"## /{r['vowel']}/  mean|d| {ps['mean_abs_db']} dB "
               f"(max {ps['max_abs_db']}); L3 vs retarget was "
               f"{r['reference_l3_vs_retarget_mean_abs_db']} dB", "",
               f"- heard: `{r['files']['heard']}`",
               f"- adopted: `{r['files']['adopted']}`",
               f"- ABAB: `{r['files']['abab']}`", ""]
    md += ["Block 2: whole sentences. `before` = zh profiles on 0.175 m "
           "(the voice before the adoption); `after` = the canonical path.", ""]
    for r in srows:
        md += [f"## {r['sentence']}: {r['text']}", "",
               f"- before: `{r['files']['before']}`",
               f"- after: `{r['files']['after']}`",
               f"- ABAB: `{r['files']['abab']}`", ""]
    md += ["## Verdict (owner)", "", "ACCEPT / REJECT / UNDECIDED, "
           "`level: matched | not matched`.", ""]
    Path(AUDIO_DIR / "listen.md").write_text("\n".join(md), encoding="utf-8")

    html = ["<!doctype html><meta charset='utf-8'>",
            "<title>DSS adopted carrier</title>",
            "<style>body{font:14px system-ui;max-width:1080px;margin:2em auto}"
            "td{padding:6px 10px;border-bottom:1px solid #ddd}"
            "audio{height:30px}</style>",
            "<h1>Adopted carrier vs heard L3 (300 Hz, 0.145 m)</h1>",
            "<table><tr><th>vowel</th><th>heard L3</th><th>adopted</th>"
            "<th>ABAB</th><th>mean|d| dB</th></tr>"]
    for r in rows:
        html.append(
            f"<tr><td>/{r['vowel']}/</td>"
            f"<td><audio controls src='{r['files']['heard']}'></audio></td>"
            f"<td><audio controls src='{r['files']['adopted']}'></audio></td>"
            f"<td><audio controls src='{r['files']['abab']}'></audio></td>"
            f"<td>{r['heard_vs_adopted']['mean_abs_db']}</td></tr>")
    html += ["</table>", "<h1>Sentence voice: before / after</h1>",
             "<table><tr><th>sentence</th><th>before (zh, 0.175 m)</th>"
             "<th>after (female L3, 0.145 m)</th><th>ABAB</th></tr>"]
    for r in srows:
        html.append(
            f"<tr><td>{r['sentence']}<br><small>{r['text']}</small></td>"
            f"<td><audio controls src='{r['files']['before']}'></audio></td>"
            f"<td><audio controls src='{r['files']['after']}'></audio></td>"
            f"<td><audio controls src='{r['files']['abab']}'></audio></td></tr>")
    html.append("</table>")
    Path(AUDIO_DIR / "listen.html").write_text("\n".join(html), encoding="utf-8")

    d = [r["heard_vs_adopted"]["mean_abs_db"] for r in rows]
    payload = {
        "schema": "audition/yue-l3-female-carrier/1",
        "experiment": "Distance between the heard 44-segment female L3 tracts "
                      "and the adopted 19-node carriers at F0 300 Hz and "
                      "0.145 m, plus the sentence voice before / after the "
                      "adoption (D-YUE-03).",
        "authority": "PERCEPTUAL AUTHORITY - owner listening is the verdict; "
                     "the measurements here are diagnostic only.",
        "carrier": CARRIER.name,
        "carrier_sha16": hashlib.sha256(CARRIER.read_bytes()).hexdigest()[:16],
        "audio_dir": AUDIO_DIR.relative_to(ROOT).as_posix(),
        "reference_resolution_mean_abs_db": reference,
        "summary": {
            "heard_vs_adopted_mean_abs_db": {
                r["vowel"]: r["heard_vs_adopted"]["mean_abs_db"] for r in rows},
            "max_mean_abs_db": max(d),
            "all_within_reference": bool(all(
                r["heard_vs_adopted"]["mean_abs_db"]
                <= r["reference_l3_vs_retarget_mean_abs_db"] for r in rows)),
            "max_formant_delta_hz": max(abs(x) for r in rows
                                        for x in r["formant_delta_hz"]
                                        if x is not None),
            "golden_before_reproduced": next(
                r["before_equals_old_golden"] for r in srows
                if r["sentence"] == "golden"),
            "golden_after_matches_blessed": next(
                r["after_equals_blessed_golden"] for r in srows
                if r["sentence"] == "golden"),
        },
        "block1_vowels": rows,
        "block2_sentences": srows,
        "owner_verdict": OWNER_VERDICT,
        "caveats": [
            "Listening aid, not evidence of correctness. Labelled, not "
            "blinded; the question is direction, not a preference threshold.",
            "The adopted carrier is a 19-node projection of the heard tract: "
            "close by the band measure, not the same area function.",
            "In block 2 every final outside a/e/i/o/u (ei, ou here) is a zh "
            "profile at the identity length and was never heard at 0.145 m.",
        ],
    }
    Path(OUT_JSON).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"\nwrote {OUT_JSON.name}")
    print(f"audio + listen.html -> {AUDIO_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
