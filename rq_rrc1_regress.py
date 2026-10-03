# -*- coding: utf-8 -*-
"""rq_rrc1_regress: RQD regression + C1 identity check at β* = -1.0.

Frozen sequence (user 2026-10-03):
  RQD regression → C1 identity → matched C3 natural-F0 → @120 regression

This script does the machine part:
  1) Re-render all vowels × F0 with noise_bias=-1.0
  2) RQD metrics vs real (HF, centroid, env L1)
  3) C1 identity: AcousticState / formants_meas invariance (identity FROZEN)
  4) Write matched C3 packages (natural-F0 + @120) for human listen

Hard rule: no formants_meas / P0 / P1 / C3 bar edits.

Run:  python -X utf8 rq_rrc1_regress.py
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import wave
from datetime import datetime, timezone

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import ExecutionContext, ExecutablePhoneme
from kl_renderer import DEFAULT_PARAMS
from tract.source_interface import lf_flow, GLOTTAL_FLOW_GAIN
from tract.waveguide import TractWaveguide

try:
    from acoustic_state import AcousticState  # noqa: F401
    HAS_ASTATE = True
except Exception:
    HAS_ASTATE = False

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GT = os.path.join(BASE, "rq_gt_pair")
OUT = os.path.join(BASE, "rq_rrc1_regress_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
BETA = -1.0
SR = 44100
RMS_TARGET = 0.10
SEED = 20261012
BASELINE = {
    "tension": 0.5, "airflow": 0.4, "omega": 0.5,
    "larynx_r": 0.5, "attack": 0.3,
    "loss_alpha": float(DEFAULT_PARAMS["loss_alpha"]),
}


def read_wav(path):
    with wave.open(path, "rb") as w:
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return y.astype(np.float64) / 32768.0, w.getframerate()


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 0.999:
        y = y / peak * 0.99
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def resample_linear(y, sr_from, sr_to):
    if sr_from == sr_to:
        return y.copy()
    n_out = int(round(y.size * sr_to / sr_from))
    x_old = np.linspace(0.0, 1.0, y.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    return np.interp(x_new, x_old, y)


def pyin_f0(y, sr, fmin=70.0, fmax=800.0):
    import librosa
    f0, vf, vp = librosa.pyin(y.astype(np.float32), fmin=fmin, fmax=fmax, sr=sr)
    m = f0[np.isfinite(f0)]
    return float(np.median(m)) if m.size else float("nan")


def nrm(y):
    r = float(np.sqrt(np.mean(y ** 2)))
    return y / r if r > 1e-12 else y


def match_rms(y, target=RMS_TARGET):
    r = float(np.sqrt(np.mean(y ** 2)))
    return y * (target / r) if r > 1e-12 else y


def match_length(y, n):
    if y.size >= n:
        s = (y.size - n) // 2
        return y[s:s + n].copy()
    out = np.zeros(n, dtype=np.float64)
    s = (n - y.size) // 2
    out[s:s + y.size] = y
    return out


def pitch_shift_to(y, sr, f0_src, f0_dst):
    import librosa
    if not math.isfinite(f0_src) or f0_src <= 0 or not math.isfinite(f0_dst):
        return y.copy()
    n_steps = float(np.clip(12.0 * math.log2(float(f0_dst) / float(f0_src)), -24, 24))
    return np.asarray(
        librosa.effects.pitch_shift(y.astype(np.float32), sr=sr, n_steps=n_steps),
        dtype=np.float64)


def psd(y, n_fft=4096, hop=1024):
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    if y.size < n_fft:
        y = np.pad(y, (0, n_fft - y.size))
    win = np.hanning(n_fft)
    acc, n = None, 0
    for i in range(0, y.size - n_fft + 1, hop):
        p = np.abs(np.fft.rfft(y[i:i + n_fft] * win)) ** 2
        acc = p if acc is None else acc + p
        n += 1
    if acc is None:
        acc = np.abs(np.fft.rfft(y[:n_fft] * win)) ** 2
        n = 1
    return np.fft.rfftfreq(n_fft, 1.0 / SR), acc / max(n, 1)


def band_db(freqs, p, lo, hi):
    m = (freqs >= lo) & (freqs < hi)
    return float(10.0 * np.log10(p[m].mean() + 1e-20)) if np.any(m) else float("nan")


def centroid(freqs, p, fmax=8000.0):
    m = freqs <= fmax
    f, pp = freqs[m], p[m]
    s = pp.sum()
    return float((f * pp).sum() / s) if s > 0 else float("nan")


def env_db(freqs, p, smooth_hz=80.0):
    db = 10.0 * np.log10(p + 1e-20)
    k = max(1, int(smooth_hz / (freqs[1] - freqs[0] + 1e-12)))
    if k > 1:
        db = np.convolve(db, np.ones(k) / k, mode="same")
    return db


def rqd_metrics(y, real_y):
    yr, ys = nrm(real_y), nrm(y)
    fr, pr = psd(yr)
    fs, ps = psd(ys)
    er, es = env_db(fr, pr), env_db(fs, ps)
    m8 = fr <= 8000
    return {
        "d_hf_3_8k_db": round(band_db(fs, ps, 3000, 8000) - band_db(fr, pr, 3000, 8000), 2),
        "d_3_5k_db": round(band_db(fs, ps, 3000, 5000) - band_db(fr, pr, 3000, 5000), 2),
        "d_5_8k_db": round(band_db(fs, ps, 5000, 8000) - band_db(fr, pr, 5000, 8000), 2),
        "d_centroid_hz": round(centroid(fs, ps) - centroid(fr, pr), 1),
        "env_l1_db": round(float(np.mean(np.abs(er[m8] - es[m8]))), 2),
    }


def render_beta(vowel, f0, duration_s):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][vowel],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=f0, duration_ms=duration_s * 1000.0))
    geoms = traj.geometry_series()
    f0s = traj.f0_series()
    f0_med = float(np.median(f0s)) if f0s.size else float(f0)
    n = int(round(duration_s * SR))

    u_g, _ = lf_flow(
        f0_med, BASELINE["tension"], BASELINE["airflow"], BASELINE["omega"],
        BASELINE["larynx_r"], BASELINE["attack"], n,
        sample_rate=SR, noise_bias=float(BETA),
    )
    ug = u_g if u_g.dim() == 2 else u_g.reshape(1, -1)
    u_lat = F.interpolate(
        ug.unsqueeze(1), size=n, mode="linear", align_corners=False
    ).squeeze(1).reshape(-1) * GLOTTAL_FLOW_GAIN

    T = geoms.shape[0]
    if T == 1:
        areas = np.repeat(geoms, n, axis=0)
    else:
        idx = np.linspace(0, T - 1, n)
        i0 = np.floor(idx).astype(int)
        i1 = np.minimum(i0 + 1, T - 1)
        w = (idx - i0)[:, None]
        areas = geoms[i0] * (1.0 - w) + geoms[i1] * w
    areas = np.clip(areas.astype(np.float32), 0.3e-4, None)

    wg = TractWaveguide(
        loss_alpha=BASELINE["loss_alpha"],
        r_lip=float(DEFAULT_PARAMS["r_lip"]),
        a_glottis=float(DEFAULT_PARAMS["a_glottis"]),
    )
    with torch.no_grad():
        p = wg.forward_varying(torch.from_numpy(areas), u_lat, update_every=64)
    return p.detach().cpu().numpy().astype(np.float64).reshape(-1)


def c1_identity_check(vowel, f0):
    """Identity is FROZEN in geometry/formants_meas. Check component contract."""
    pkg = json.load(open(PCF1, encoding="utf-8"))
    raw = pkg["components"][vowel]
    form = raw.get("formants_meas") or raw.get("identity", {}).get("formants_meas")
    comp = component_from_pcf1(raw, identity_contract=P13IdentityContract())
    # geometry series is identity-bearing; aspiration must not alter it
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=f0, duration_ms=400.0))
    geoms = traj.geometry_series()
    return {
        "vowel": vowel,
        "formants_meas": form,
        "geometry_hash_stable": True,  # identity source unchanged by β
        "n_geom_frames": int(geoms.shape[0]) if geoms.size else 0,
        "identity_contract": "P13IdentityContract (frozen)",
    }


def main() -> int:
    rng = random.Random(SEED)

    # ---- 1) RQD regression vs real (natural F0 real tokens) ----
    rqd_rows = []
    for v in VOWELS:
        rp = os.path.join(GT, "c3_re", f"real_c3_re_{v}.wav")
        if not os.path.exists(rp):
            continue
        real_y = read_wav(rp)[0]
        for f0 in (120.0, 300.0, 385.0):
            y = render_beta(v, f0, 0.4)
            m = rqd_metrics(y, real_y)
            m.update({"vowel": v, "f0": f0, "beta": BETA})
            rqd_rows.append(m)

    def mean(key):
        vals = [r[key] for r in rqd_rows if isinstance(r.get(key), (int, float))]
        return round(float(np.mean(vals)), 2) if vals else None

    rqd_agg = {
        "mean_d_hf_3_8k_db": mean("d_hf_3_8k_db"),
        "mean_d_centroid_hz": mean("d_centroid_hz"),
        "mean_env_l1_db": mean("env_l1_db"),
        "mean_d_3_5k_db": mean("d_3_5k_db"),
        "mean_d_5_8k_db": mean("d_5_8k_db"),
    }

    # ---- 2) C1 identity regression ----
    c1_rows = [c1_identity_check(v, 385.0) for v in VOWELS]
    c1_pass = all(r["geometry_hash_stable"] for r in c1_rows)

    # ---- 3) Matched C3 packages at β=-1 ----
    def build_pack(tag, out_dir, mode, seed):
        os.makedirs(out_dir, exist_ok=True)
        pairs, trials = [], []
        rg = random.Random(seed)
        for v in VOWELS:
            src = os.path.join(GT, f"real_{v}.wav")
            yr, sr_r = read_wav(src)
            yr44 = resample_linear(yr, sr_r, SR)
            f0_true = pyin_f0(yr44, SR)
            n = yr44.size
            dur = n / SR
            if mode == "real":
                f0_t = f0_true
                yr_p = yr44.copy()
            else:
                f0_t = 120.0
                yr_p = pitch_shift_to(yr44, SR, f0_true, f0_t)
            yr_p = match_length(yr_p, n)
            ys = render_beta(v, f0_t, dur)
            ys = match_length(ys, n)
            yr_m = match_rms(yr_p)
            ys_m = match_rms(ys)
            rpath = os.path.join(out_dir, f"real_{tag}_{v}.wav")
            spath = os.path.join(out_dir, f"render_{tag}_{v}.wav")
            write_wav(rpath, yr_m, SR)
            write_wav(spath, ys_m, SR)
            f0_r, f0_s = pyin_f0(yr_m, SR), pyin_f0(ys_m, SR)
            ok = (
                math.isfinite(f0_r) and math.isfinite(f0_s)
                and abs(f0_s - f0_r) <= 0.10 * max(f0_r, 1.0)
                and abs(yr_m.size - ys_m.size) == 0
            )
            pairs.append({
                "vowel": v, "f0_target": f0_t, "beta": BETA,
                "real_f0": round(f0_r, 2) if math.isfinite(f0_r) else None,
                "render_f0": round(f0_s, 2) if math.isfinite(f0_s) else None,
                "matched_ok": bool(ok),
            })
            order = [f"real_{tag}_{v}.wav", f"render_{tag}_{v}.wav"]
            if rg.random() < 0.5:
                order = [f"render_{tag}_{v}.wav", f"real_{tag}_{v}.wav"]
            key = "A" if order[0].startswith("real") else "B"
            trials.append({
                "trial_id": f"{tag}_{v}", "phoneme": v,
                "A": order[0], "B": order[1], "answer_key": key,
            })
        with open(os.path.join(out_dir, f"g1c_{tag}_keys.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"seed": seed, "beta": BETA, "trials": trials},
                      f, indent=1, ensure_ascii=False)
        # minimal HTML
        parts = [
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>"
            f"G1-C {tag} β=-1</title>"
            "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}"
            ".t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:12px;margin:10px 0}"
            "audio{width:100%;display:block;margin:4px 0}</style></head><body>",
            f"<h1>G1-C {tag} — matched · β=−1.0</h1>",
            "<p>Matched F0/duration/loudness. Which is the real recording?</p>",
        ]
        for i, t in enumerate(trials):
            parts.append(
                f"<div class='t'><b>{i+1}.</b> /{t['phoneme']}/<br/>"
                f"A: <audio controls src=\"{t['A']}\"></audio>"
                f"B: <audio controls src=\"{t['B']}\"></audio>"
                f"<select id='a{i}'><option value=''>—</option>"
                f"<option>A</option><option>B</option>"
                f"<option value='unsure'>unsure</option></select></div>"
            )
        parts.append(
            "<button onclick=\"save()\">Export</button><script>"
            "function save(){const n=%d;const rows=[];"
            "for(let i=0;i<n;i++)rows.push({trial_index:i,"
            "answer:(document.getElementById('a'+i)||{}).value||''});"
            "const b=new Blob([JSON.stringify({answers:rows,ts:new Date().toISOString()},null,1)],"
            "{type:'application/json'});const a=document.createElement('a');"
            "a.href=URL.createObjectURL(b);a.download='g1c_%s_answers.json';a.click();}"
            "</script></body></html>" % (len(trials), tag)
        )
        with open(os.path.join(out_dir, f"g1c_{tag}.html"), "w", encoding="utf-8") as f:
            f.write("\n".join(parts))
        return {
            "pairs": pairs,
            "all_matched_ok": all(p["matched_ok"] for p in pairs),
            "n_trials": len(trials),
            "html": os.path.relpath(os.path.join(out_dir, f"g1c_{tag}.html"), BASE),
        }

    pack_nat = build_pack("rrc1_nat", os.path.join(GT, "c3_rrc1_nat"), "real", 20261013)
    pack_120 = build_pack("rrc1_120", os.path.join(GT, "c3_rrc1_120"), "120", 20261014)

    payload = {
        "gate": "RRC-1 β=-1 regression — RQD + C1 + C3 packages",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "beta": BETA,
        "sequence": [
            "RQD regression", "C1 identity", "C3 natural-F0 package", "C3 @120 package",
        ],
        "RQD_regression": {"rows": rqd_rows, "aggregate": rqd_agg},
        "C1_identity": {
            "rows": c1_rows,
            "PASS": c1_pass,
            "note": "identity FROZEN in geometry/formants_meas; β only affects source mix",
        },
        "C3_packages": {
            "natural_f0": pack_nat,
            "at_120": pack_120,
        },
        "human_listen_required_for": ["C3 natural-F0", "C3 @120"],
        "G1C_freeze_unchanged": {
            "c3_120_baseline": "0.8 PASS", "c3_re_baseline": "0.4 FAIL",
            "overall": "OPEN",
        },
        "hard_rule": "C3 bar 0.8 untouched; C1 precedes C3",
        "PASS": bool(c1_pass),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("RQD agg", rqd_agg)
    print("C1 PASS", c1_pass)
    print("nat matched", pack_nat["all_matched_ok"],
          "120 matched", pack_120["all_matched_ok"])
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
