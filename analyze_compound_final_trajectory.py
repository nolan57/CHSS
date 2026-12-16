# -*- coding: utf-8 -*-
"""analyze_compound_final_trajectory: evidence-only C0/C1 audition for the
eight compound finals (DSS Compound-Final Dynamic Trajectory DR 2026-12-16).

This script builds OFFLINE listening evidence. It does NOT modify pcf1,
carriers, renderer defaults, canonical runtime, or golden.

Arms (per final, same length/F0/gain/syllable frame):
  current      C0 control: shipped zh static profile (a44_of), rendered at 0.145 m
  l0_static    reference: L0 unconstrained refit at 0.145 m (R-9 arm)
  l3_static    reference: L3/prior refit at 0.145 m (R-9 arm)
  c1_diph      C1 candidate: two-anchor dynamic geometry trajectory (declared)

Dynamic trajectory (C1): linear interpolation in a44 space over the stable
vowel portion (240 ms = 48 frames @ 5 ms). Onset/offset anchors are declared
per final in ANCHORS and recorded in the output manifest. No parameter sweep.

Run:  python -X utf8 analyze_compound_final_trajectory.py
Out:  audition_compound_final_trajectory_out.json
      audition/compound_finals_trajectory_2026-12-16/  (git-ignored wavs)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent

from audition_vowel_retarget import (  # noqa: E402
    BAND_TOP, BAND_W, PEAK, TOKENS, abab, band_stats, corr, token_train, write_wav,
)
import analyze_vowel_retarget as A  # noqa: E402
from analyze_vowel_retarget import resonances  # noqa: E402
from phoneme_executable import (  # noqa: E402
    ExecutionContext, Phase, PhonemeState, PhonemeTrajectory,
)
from render_audition_runtime import render_traj  # noqa: E402
import render_sentence_runtime as R  # noqa: E402

TRACT = 0.145
F0 = 300.0
DUR_MS = 240.0
FRAME_MS = 5.0
N_FRAMES = int(DUR_MS / FRAME_MS)  # 48
FINALS = ("ei", "ai", "ui", "aau", "eoi", "ou", "au", "iu")

LADDER_JSON = ROOT / "analyze_finals_l3_ladder_out.json"
FEMALE_CARRIER = ROOT / "pcf1_yue_l3_female.json"
OUT_JSON = ROOT / "audition_compound_final_trajectory_out.json"
AUDIO_DIR = ROOT / "audition" / "compound_finals_trajectory_2026-12-16"

# Pre-registered anchor declaration (DR 2026-12-16 §4.1). Endpoints use adopted
# female L3 carriers unless explicitly marked as proxy/declared.
# shape: "linear" = onset->offset over full duration
#        "hold_glide" = hold onset for hold_ratio, then glide to offset
ANCHORS = {
    "ei":  {"onset": "e", "offset": "i", "shape": "linear", "hold_ratio": 0.0,
            "rationale": "transparent diphthong [ei]: adopted e_L3 -> i_L3"},
    "ai":  {"onset": "a", "offset": "i", "shape": "linear", "hold_ratio": 0.0,
            "rationale": "transparent diphthong [ai]: adopted a_L3 -> i_L3"},
    "au":  {"onset": "a", "offset": "u", "shape": "linear", "hold_ratio": 0.0,
            "rationale": "transparent diphthong [au]: adopted a_L3 -> u_L3"},
    "ou":  {"onset": "o", "offset": "u", "shape": "linear", "hold_ratio": 0.0,
            "rationale": "transparent diphthong [ou]: adopted o_L3 -> u_L3"},
    "iu":  {"onset": "i", "offset": "u", "shape": "linear", "hold_ratio": 0.0,
            "rationale": "transparent diphthong [iu]: adopted i_L3 -> u_L3; R-9 none-like -> trajectory rework hypothesis"},
    "ui":  {"onset": "u", "offset": "i", "shape": "linear", "hold_ratio": 0.0,
            "rationale": "transparent diphthong [ui]: adopted u_L3 -> i_L3; R-9 none-like -> trajectory rework hypothesis"},
    "aau": {"onset": "a", "offset": "u", "shape": "hold_glide", "hold_ratio": 0.55,
            "rationale": "long [a:] nucleus then [u] glide: adopted a_L3 hold 55% -> u_L3; timing declared (not swept)"},
    "eoi": {"onset": "eoi_l3_static", "offset": "iu_front_round_proxy", "shape": "linear", "hold_ratio": 0.0,
            "rationale": "Jyutping eoi [ɵy]: onset = l3_static_eoi nucleus (solved from eoi targets, best available [ɵ]-like anchor); offset = 0.5*i_L3+0.5*u_L3 as front-rounded close proxy for [y]. PROXY — endpoint not an adopted carrier; declared before render, not tuned."},
}


def load_carriers():
    d = json.loads(FEMALE_CARRIER.read_text(encoding="utf-8"))
    return {k: np.asarray(v["a44_cm2"], dtype=np.float64) for k, v in d["components"].items()}


def load_ladder():
    d = json.loads(LADDER_JSON.read_text(encoding="utf-8"))
    l0 = {r["vowel"]: np.asarray(r["m2"], dtype=np.float64) for r in d["rows"] if r["level"] == 0}
    l3 = {r["vowel"]: np.asarray(r["m2"], dtype=np.float64) for r in d["rows"] if r["level"] == 3}
    return d, l0, l3


def resolve_anchor(name, carriers, l3_static):
    if name in carriers:
        return carriers[name].copy(), f"adopted_female_l3:{name}"
    if name == "eoi_l3_static":
        return l3_static["eoi"].copy(), "l3_static_refit:eoi@0.145m"
    if name == "iu_front_round_proxy":
        # declared proxy for [y]: front close + rounded close, equal blend
        a = 0.5 * carriers["i"] + 0.5 * carriers["u"]
        return a.astype(np.float64), "proxy:0.5*i_L3+0.5*u_L3(front-rounded-close)"
    raise KeyError(name)


def make_trajectory(areas_seq, tract_len):
    frames = []
    for k, g in enumerate(areas_seq):
        frames.append(PhonemeState(
            component_id="dyn", phase=Phase.STABLE, t_ms=k * FRAME_MS,
            geometry=tuple(float(x) for x in np.asarray(g, dtype=np.float64)),
            f0=F0, energy=0.85, source="voiced"))
    return PhonemeTrajectory(
        component_id="dyn", duration_ms=len(frames) * FRAME_MS, frames=frames,
        context=ExecutionContext(f0=F0, duration_ms=len(frames) * FRAME_MS,
                                 energy=0.85, register="neutral", speaker_id="female"),
        kind="steady", meta={})


def render_static(a44, tract_len):
    areas_seq = [np.asarray(a44, dtype=np.float64)] * N_FRAMES
    traj = make_trajectory(areas_seq, tract_len)
    y, _buf, _state = render_traj(traj, f0_regime="sentence",
                                  params_update={"tract_len": tract_len})
    return np.asarray(y, dtype=np.float64)


def render_c1(onset, offset, shape, hold_ratio, tract_len):
    areas_seq = []
    for k in range(N_FRAMES):
        t = k / max(1, N_FRAMES - 1)
        if shape == "hold_glide":
            if t <= hold_ratio:
                u = 0.0
            else:
                u = (t - hold_ratio) / max(1e-9, (1.0 - hold_ratio))
        else:  # linear
            u = t
        u = float(np.clip(u, 0.0, 1.0))
        areas_seq.append((1.0 - u) * onset + u * offset)
    traj = make_trajectory(areas_seq, tract_len)
    y, _buf, _state = render_traj(traj, f0_regime="sentence",
                                  params_update={"tract_len": tract_len})
    return np.asarray(y, dtype=np.float64), areas_seq


def transfer_band_db(areas, tract_len):
    f = np.arange(50.0, BAND_TOP + 0.5, 1.0)
    p = np.abs(A.reference_tract_transfer(np.asarray(areas, dtype=float), f,
                                          tract_len=tract_len)) ** 2
    edges = np.arange(0, BAND_TOP + BAND_W, BAND_W)
    return [10.0 * np.log10(p[(f >= lo) & (f < hi)].sum() + 1e-20)
            for lo, hi in zip(edges[:-1], edges[1:])]


def band_delta(a, b):
    n = min(len(a), len(b))
    k = slice(2, n)
    return np.asarray(b[k]) - np.asarray(a[k])


def main():
    carriers = load_carriers()
    ladder, l0, l3 = load_ladder()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    R._a44_cache.clear()
    current = {f: np.asarray(R.a44_of(f), dtype=np.float64).copy() for f in FINALS}

    results = []
    for fin in FINALS:
        spec = ANCHORS[fin]
        onset, onset_src = resolve_anchor(spec["onset"], carriers, l3)
        offset, offset_src = resolve_anchor(spec["offset"], carriers, l3)
        arms_geom = {
            "current": current[fin],
            "l0_static": l0[fin],
            "l3_static": l3[fin],
        }
        print(f"  {fin}: render C0/C1 + refs", flush=True)

        audio = {}
        for name, geom in arms_geom.items():
            audio[name] = render_static(geom, TRACT)
        audio["c1_diph"], c1_seq = render_c1(onset, offset, spec["shape"], spec["hold_ratio"], TRACT)

        # shared gain across all arms for this final
        peak = max(float(np.max(np.abs(v))) for v in audio.values())
        gain = (PEAK / peak) if peak > 1e-9 else 1.0
        for k in audio:
            audio[k] = audio[k] * gain

        # diagnostics
        band = {k: band_stats(v) for k, v in audio.items()}
        pairs = {}
        for a, b in [("c1_diph", "current"), ("c1_diph", "l3_static"), ("l3_static", "current")]:
            d_render = band_delta(band[a][0], band[b][0])
            d_xfer = None
            # for c1 use midpoint geometry for transfer diagnostic
            if a == "c1_diph" and b in arms_geom:
                mid = c1_seq[len(c1_seq)//2]
                d_xfer = band_delta(transfer_band_db(mid, TRACT), transfer_band_db(arms_geom[b], TRACT))
            elif a in arms_geom and b in arms_geom:
                d_xfer = band_delta(transfer_band_db(arms_geom[a], TRACT), transfer_band_db(arms_geom[b], TRACT))
            pairs[f"{a}_vs_{b}"] = {
                "mean_abs_db": round(float(np.mean(np.abs(d_render))), 3),
                "max_abs_db": round(float(np.max(np.abs(d_render))), 3),
                "bands_above_2db": int(np.sum(np.abs(d_render) > 2.0)),
                "corr_delta_render_vs_transfer_mid": None if d_xfer is None else corr(d_render, d_xfer),
            }

        # formant track at onset/mid/offset for dynamic arm
        idxs = {"onset": 0, "mid": len(c1_seq)//2, "offset": len(c1_seq)-1}
        c1_formants = {pos: resonances(c1_seq[i], 2001, tract_len=TRACT) for pos, i in idxs.items()}
        static_formants = {name: resonances(g, 2001, tract_len=TRACT) for name, g in arms_geom.items()}

        # files
        names = {}
        for arm in ["current", "l0_static", "l3_static", "c1_diph"]:
            p = AUDIO_DIR / f"{fin}_300hz_{arm}.wav"
            write_wav(p, token_train(audio[arm]))
            names[arm] = p.name
        for a, b in [("c1_diph", "current"), ("c1_diph", "l3_static"), ("l0_static", "current")]:
            p = AUDIO_DIR / f"{fin}_300hz_ABAB_{a}_vs_{b}.wav"
            write_wav(p, abab(audio[a], audio[b]))
            names[f"abab_{a}_vs_{b}"] = p.name

        results.append({
            "final": fin,
            "f0_hz": F0,
            "tract_len_m": TRACT,
            "duration_ms": DUR_MS,
            "anchor_declaration": {
                "onset": spec["onset"], "offset": spec["offset"],
                "onset_source": onset_src, "offset_source": offset_src,
                "shape": spec["shape"], "hold_ratio": spec["hold_ratio"],
                "rationale": spec["rationale"],
            },
            "formants_hz": {
                **static_formants,
                "c1_diph_onset": c1_formants["onset"],
                "c1_diph_mid": c1_formants["mid"],
                "c1_diph_offset": c1_formants["offset"],
            },
            "pairs": pairs,
            "files": names,
        })
        print(f"    c1_vs_current mean|dB|={pairs['c1_diph_vs_current']['mean_abs_db']} max|dB|={pairs['c1_diph_vs_current']['max_abs_db']}", flush=True)

    # listening sheet
    lines = [
        "# Compound-final trajectory audition (C0/C1, evidence only, 2026-12-16)",
        "",
        "DR: docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md",
        "Question: does a declared two-anchor dynamic geometry trajectory (C1) sound more like the Cantonese final than the static controls, under matched length/F0/gain/duration?",
        "No carrier/pcf1/golden change. Owner verdict required before any adoption.",
        "",
    ]
    for r in results:
        f = r["final"]
        ad = r["anchor_declaration"]
        lines += [
            f"## /{f}/",
            f"- anchors: {ad['onset']} -> {ad['offset']} ({ad['shape']}, hold={ad['hold_ratio']})",
            f"- onset source: {ad['onset_source']}",
            f"- offset source: {ad['offset_source']}",
            f"- rationale: {ad['rationale']}",
            f"- current: `{r['files']['current']}`  l0: `{r['files']['l0_static']}`  l3: `{r['files']['l3_static']}`  c1: `{r['files']['c1_diph']}`",
            f"- ABAB c1/current: `{r['files']['abab_c1_diph_vs_current']}`",
            f"- ABAB c1/l3: `{r['files']['abab_c1_diph_vs_l3_static']}`",
            f"- ABAB l0/current: `{r['files']['abab_l0_static_vs_current']}`",
            "",
        ]
    lines += ["## Verdict (owner, per final)", "Record in EXPERIMENT_LOG as R-10 when collected.", ""]
    (AUDIO_DIR / "listen.md").write_text("\n".join(lines), encoding="utf-8")

    out = {
        "schema": "dss_compound_final_trajectory_audition_v1",
        "date": "2026-12-16",
        "evidence_only": True,
        "not_adopted": True,
        "dr": "docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md",
        "baseline": "docs/status/DSS_Phase1_Baseline_Conflict_List_2026-12-16.md",
        "question": "Does C1 two-anchor dynamic geometry trajectory improve/clarify compound-final identity vs static controls at 0.145 m?",
        "method": {
            "candidate_set": "C1 only (C0 controls + l0/l3 static references)",
            "tract_len_m": TRACT,
            "f0_hz": F0,
            "duration_ms": DUR_MS,
            "frame_ms": FRAME_MS,
            "normalisation": "shared peak gain per final across all arms",
            "render": "render_audition_runtime.render_traj, f0_regime=sentence, tract_len=0.145",
            "no_changes": ["pcf1", "carrier", "renderer_default", "canonical_runtime", "golden", "contract"],
        },
        "anchors": ANCHORS,
        "source_files": {
            "ladder": str(LADDER_JSON.name),
            "female_carriers": str(FEMALE_CARRIER.name),
        },
        "results": results,
        "owner_verdict": {"status": "PENDING", "per_final": {}},
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT_JSON}")
    print(f"wavs  {AUDIO_DIR}")


if __name__ == "__main__":
    main()
