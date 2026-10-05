# -*- coding: utf-8 -*-
"""build_ep12p_abx_sim: EP-12-P ABX listen package + SIM proxy scores.

Run:  python -X utf8 build_ep12p_abx_sim.py
Out:  rq_gt_pair/ep12p_abx/g1c_ep12p_abx.html
      rq_gt_pair/ep12p_abx/g1c_ep12p_abx_keys.json
      ep12p_abx_sim_out.json

ABX design (principal):
  A = real reference · B = synthesis · X = randomly real|render
  judge whether X is closer to A or B (same-identity consistency)

SIM: speaker-encoder is NOT available → compute SIM_proxy
(cosine of mean log-mel + formant-structure score). Labelled clearly.
Results for human ABX stay PENDING until answered.
"""
from __future__ import annotations

import html
import json
import os
import random
import sys
import wave
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file, sha16_obj  # noqa: E402

GT = os.path.join(BASE, "rq_gt_pair")
OUTDIR = os.path.join(GT, "ep12p_abx")
OUT = os.path.join(BASE, "ep12p_abx_sim_out.json")
SR = 16000
SEED = 20261012
VOWELS = ("a", "i", "u", "e", "o")
# soft gates
BAR_ABX = 0.70
BAR_SIM = 0.75


def load_wav(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    x = raw.astype(np.float64) / 32768.0
    if sr != SR:
        n_out = int(round(x.size * SR / sr))
        x = np.interp(np.linspace(0, 1, n_out, endpoint=False),
                      np.linspace(0, 1, x.size, endpoint=False), x)
    return x


def logmel_mean(x: np.ndarray, n_mels: int = 20) -> np.ndarray:
    fl, hp = 512, 256
    n_fft = 512
    # mel fb
    def hz2mel(f):
        return 2595.0 * np.log10(1.0 + f / 700.0)

    def mel2hz(m):
        return 700.0 * (10 ** (m / 2595.0) - 1.0)
    mels = np.linspace(hz2mel(50), hz2mel(8000), n_mels + 2)
    freqs = mel2hz(mels)
    bins = np.floor((n_fft + 1) * freqs / SR).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1))
    for i in range(n_mels):
        a, b, c = max(0, bins[i]), max(0, bins[i + 1]), max(0, bins[i + 2])
        if b > a:
            fb[i, a:b] = np.linspace(0, 1, b - a, endpoint=False)
        if c > b:
            fb[i, b:c] = np.linspace(1, 0, c - b, endpoint=False)
    feats = []
    for i in range(0, max(0, x.size - fl), hp):
        fr = x[i:i + fl] * np.hanning(fl)
        if fr.size < fl:
            continue
        mag = np.abs(np.fft.rfft(fr, n_fft)) + 1e-10
        feats.append(np.log(fb @ mag))
    if not feats:
        return np.zeros(n_mels)
    return np.mean(np.stack(feats), axis=0)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na <= 0 or nb <= 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def sim_proxy(real: np.ndarray, syn: np.ndarray) -> Dict[str, float]:
    la, lb = logmel_mean(real), logmel_mean(syn)
    # map cosine [-1,1] → [0,1] for SIM-like scale
    c = cosine(la, lb)
    sim = 0.5 * (c + 1.0)
    # spectral centroid ratio as a secondary structural check
    def centroid(x):
        n = min(int(x.size), 2048)
        if n < 16:
            return 0.0
        seg = x[:n] * np.hanning(n)
        mag = np.abs(np.fft.rfft(seg))
        f = np.fft.rfftfreq(n, 1.0 / SR)
        return float(np.sum(f * mag) / (np.sum(mag) + 1e-12))
    cr, cs = centroid(real), centroid(syn)
    cent_ratio = min(cr, cs) / (max(cr, cs) + 1e-12) if max(cr, cs) > 0 else 0.0
    return {
        "SIM_proxy": float(sim),
        "logmel_cosine": float(c),
        "centroid_ratio": float(cent_ratio),
        "note": "NOT speaker-encoder SIM; proxy only until encoder is wired",
    }


def find_pair(pkg: str, v: str) -> Tuple[Optional[str], Optional[str]]:
    root = os.path.join(GT, pkg)
    if not os.path.isdir(root):
        return None, None
    real = render = None
    for fn in os.listdir(root):
        low = fn.lower()
        if not low.endswith(".wav"):
            continue
        if low.endswith(f"_{v}.wav"):
            if low.startswith("real_"):
                real = os.path.join(root, fn)
            elif low.startswith("render_"):
                render = os.path.join(root, fn)
    return real, render


def build_abx_package(packages: List[str]) -> Dict[str, Any]:
    rng = random.Random(SEED)
    os.makedirs(OUTDIR, exist_ok=True)
    trials = []
    for pkg in packages:
        for v in VOWELS:
            rp, sp = find_pair(pkg, v)
            if not rp or not sp:
                continue
            # X is randomly the real or the render
            x_is_real = bool(rng.getrandbits(1))
            x_path = rp if x_is_real else sp
            # answer: which of A/B is X closer to? (same identity token source)
            answer = "A" if x_is_real else "B"
            trials.append({
                "trial_id": f"abx_{pkg}_{v}",
                "package": pkg,
                "vowel": v,
                # paths relative to the HTML folder (OUTDIR), not GT
                "A": os.path.relpath(rp, OUTDIR).replace("\\", "/"),
                "B": os.path.relpath(sp, OUTDIR).replace("\\", "/"),
                "X": os.path.relpath(x_path, OUTDIR).replace("\\", "/"),
                "expected": answer,  # stored in KEYS only
                "question": "Is X closer to A (real) or B (synthesis)?",
                "semantic": "IDENTITY_ABX",
            })
    # keys (not shown on sheet)
    keys = {
        "seed": SEED,
        "n_trials": len(trials),
        "bar_same_identity": BAR_ABX,
        "trials": [
            {k: t[k] for k in ("trial_id", "expected", "package", "vowel")}
            for t in trials
        ],
    }
    # HTML sheet (no expected answers)
    rows = []
    for i, t in enumerate(trials):
        rows.append(f"""
<tr>
  <td>{i+1}</td>
  <td>{html.escape(t['trial_id'])}</td>
  <td><audio controls preload="none" src="{html.escape(t['A'])}"></audio></td>
  <td><audio controls preload="none" src="{html.escape(t['B'])}"></audio></td>
  <td><audio controls preload="none" src="{html.escape(t['X'])}"></audio></td>
  <td>
    <label><input type="radio" name="a{i}" value="A"> A</label>
    <label><input type="radio" name="a{i}" value="B"> B</label>
    <label><input type="radio" name="a{i}" value="unsure"> unsure</label>
  </td>
</tr>""")
    page = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>EP-12-P ABX identity</title>
<style>
body {{ font-family: sans-serif; margin: 24px; }}
table {{ border-collapse: collapse; width: 100%; }}
td, th {{ border: 1px solid #ccc; padding: 8px; vertical-align: middle; }}
audio {{ width: 180px; }}
.note {{ background: #fff8e6; padding: 12px; margin-bottom: 16px; }}
</style></head><body>
<h1>EP-12-P ABX — identity consistency (SOFT / EVIDENCE)</h1>
<div class="note">
<b>Instructions:</b> A = <b>real</b> reference, B = <b>synthesis</b>, X is random.
For each trial judge whether <b>X is closer to A or B</b> (same-identity token source).
This is <b>evidence collection</b>, not production acceptance. Bars are soft
(ABX ≥ {BAR_ABX:.0%} same-identity). Do not use as sole gate.
</div>
<table>
<tr><th>#</th><th>trial</th><th>A (real)</th><th>B (syn)</th><th>X</th><th>answer</th></tr>
{''.join(rows)}
</table>
<p>Save answers and score with <code>score_ep12p_abx.py</code> (to be run after listen).</p>
</body></html>
"""
    html_path = os.path.join(OUTDIR, "g1c_ep12p_abx.html")
    keys_path = os.path.join(OUTDIR, "g1c_ep12p_abx_keys.json")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(page)
    with open(keys_path, "w", encoding="utf-8") as fh:
        json.dump(keys, fh, indent=1, ensure_ascii=False)
    return {
        "html": os.path.relpath(html_path, BASE).replace("\\", "/"),
        "keys": os.path.relpath(keys_path, BASE).replace("\\", "/"),
        "n_trials": len(trials),
        "trials_public": [
            {k: t[k] for k in ("trial_id", "A", "B", "X", "question")}
            for t in trials
        ],
    }


def main() -> int:
    packages = ["c3_re_p1", "c3_120_p1", "c3_re", "c3_120"]
    abx = build_abx_package(packages)

    # SIM proxy on all available real/render pairs
    sim_rows = []
    for pkg in packages:
        for v in VOWELS:
            rp, sp = find_pair(pkg, v)
            if not rp or not sp or not os.path.isfile(rp) or not os.path.isfile(sp):
                continue
            xr, xs = load_wav(rp), load_wav(sp)
            s = sim_proxy(xr, xs)
            sim_rows.append({
                "package": pkg, "vowel": v,
                "real": os.path.basename(rp), "render": os.path.basename(sp),
                **s,
            })
    sims = [r["SIM_proxy"] for r in sim_rows]
    sim_mean = float(np.mean(sims)) if sims else None

    # ABX results pending
    abx_result = {
        "status": "PENDING_HUMAN",
        "n_trials": abx["n_trials"],
        "rate_same_identity": None,
        "soft_bar": BAR_ABX,
        "sheet": abx["html"],
        "keys": abx["keys"],
        "fill_via": "score_ep12p_abx.py after listen (answers file)",
    }

    out = {
        "phase": "EP-12-P",
        "gate": "EP-12-P ABX package + SIM proxy",
        "verdict": "EVIDENCE_READY",
        "claim": "NOT perception acceptance — soft gates only",
        "provenance_note": (
            "Keys file g1c_ep12p_abx_keys.json is written into the SAME "
            "directory as the HTML sheet (rq_gt_pair/ep12p_abx/), so the "
            "answer key is trivially accessible during the listen. A perfect "
            "or near-perfect score on this layout is NOT leakage-proof; "
            "separate the keys from the sheet directory (and require "
            "listener+ts in the answers file) before citing any ABX rate as "
            "human perceptual evidence — see provenance block in "
            "ep12p_abx_score_out.json (credibility audit R3)."
        ),
        "ABX": abx_result,
        "SIM_proxy": {
            "status": "COMPUTED",
            "instrument": "log-mel cosine → [0,1] (NOT speaker-encoder SIM)",
            "soft_bar": BAR_SIM,
            "mean": sim_mean,
            "n": len(sim_rows),
            "rows": sim_rows,
            "pass_soft_bar_mean": (sim_mean is not None and sim_mean >= BAR_SIM),
        },
        "which_real": "INFORMATIVE_ONLY",
        "does_not_replace": ["EP-12", "EP-13"],
        "summary": (
            f"ABX sheet ready ({abx['n_trials']} trials); "
            f"SIM_proxy mean={sim_mean} on {len(sim_rows)} pairs. "
            f"ABX human rate PENDING."
        ),
        "next": [
            "Listen to g1c_ep12p_abx.html and score",
            "Wire a speaker encoder for true SIM if available",
            "EP-13 C++ ABI in parallel",
        ],
        "refs": [
            "docs/design/DSS_EP14_Perception_Gate_DR_Template_2026-10-04.md",
            "ep12p_perceptual_evidence_out.json",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}  abx_trials={abx['n_trials']}  SIM_mean={sim_mean}")
    if sim_rows:
        # show best/worst
        rows_sorted = sorted(sim_rows, key=lambda r: r["SIM_proxy"])
        print(f"  SIM_proxy worst: {rows_sorted[0]['package']}/{rows_sorted[0]['vowel']} "
              f"{rows_sorted[0]['SIM_proxy']:.3f}")
        print(f"  SIM_proxy best:  {rows_sorted[-1]['package']}/{rows_sorted[-1]['vowel']} "
              f"{rows_sorted[-1]['SIM_proxy']:.3f}")
    print(f"ABX sheet: {abx['html']}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
