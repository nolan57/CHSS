# -*- coding: utf-8 -*-
"""pcf20_p3b_b2: P3-B B2 personalization-effect measurement.

Contract: docs/design/P3-B_Production_Contract_v1.md (frozen).
  B1 — IG-3 identity safety (inherit; no redefinition)
  B2 — target-side personalization effect (strict):
       * speaker-target side only (canonical → speaker)
       * EXCLUDE loudness / tilt / F0-only / texture noise
       * repeatability across F0
       * report magnitude AND identity together
  B3 — speaker-disjoint (here: train-side speakers vs held-out speaker)

Run:  python -X utf8 pcf20_p3b_b2.py
Writes pcf20_p3b_b2_out.json
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
from dA9_render_hybrid import NSF_DIR
from dA9_r2v3_train import render_mel128, f0_chan, VOWS
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf7d_p13_ig3_instrument import ig3_f1_new, ig3_r1_r2
import verify_b_b04 as b4

OUT = os.path.join(BASE, "pcf20_p3b_b2_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
STG2 = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                    "geo_library.npz")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHA = 0.0
T = 60
QG_MIN = 0.3
MIN_WIN = 20
# B3: singer 11 used in P3 pilot (train-side); hold out a different rich singer
TRAIN_SINGERS = [11]
HOLDOUT_SINGERS = [14]  # comparable window counts


def render_kl_y16(a44_m2, f0):
    wg = TractWaveguide()
    a44 = np.clip(a44_m2.astype(np.float32), 0.3e-4, None)
    a44t = np.tile(a44[None, :], (T, 1))
    n16f = int(round(0.01 * ENGINE_RATE))
    u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, T * 160,
                     noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(T)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44t).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    y = np.concatenate(p16)[:T * n16f]
    return (y / max(1e-9, np.abs(y).max()) * 0.8).astype(np.float32)


def nsf_audio(mel, f0):
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop
    fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def speaker_components(singer_id):
    z = np.load(STG2, allow_pickle=True)
    fin, nasal, qg = z["rec_final"], z["rec_nasal"], z["rec_qg"]
    a19, forms, singer = z["rec_a19"], z["rec_formants"], z["rec_singer"]
    comps = {}
    for v in PILOT:
        m = (fin == v) & (~nasal) & (qg >= QG_MIN) & (singer == singer_id)
        n = int(m.sum())
        if n < MIN_WIN:
            return None, {"v": v, "n": n}
        w = qg[m]
        a19m = (a19[m] * w[:, None]).sum(0) / w.sum()
        comps[v] = {
            "a44_m2": np.asarray(b4.up44(a19m), dtype=np.float32),
            "formants": forms[m].mean(0).astype(np.float32),
            "n": n,
        }
    return comps, None


def render_one(a44_m2, f0, model, vi):
    y16 = render_kl_y16(a44_m2, f0)
    mp = render_mel128(y16)
    a44g = (a44_m2 * 1e4)[None, :].repeat(T, 0)
    f_s = f0_chan(np.full(100, f0), T)[0, :T]
    X = np.concatenate([a44g.T, f_s[None, :]], 0)[None]
    Z = torch.zeros(1, T, 32)
    Vt = torch.from_numpy(
        vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
    with torch.no_grad():
        mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
    Th = min(mp.shape[1], mn.shape[1])
    mel = mp[:, :Th] + ALPHA * (mn[:, :Th] - mp[:, :Th])
    return nsf_audio(mel, f0), mel


def b2_observables(mel_spk, mel_can, audio_spk, audio_can):
    """Target-side effect with confounds excluded."""
    # 1) formant offset via IG-1 soft centroid (same instrument family)
    c1s, _ = ig3_f1_new(audio_spk, 120.0)  # f0 only for harmonic labels
    c1c, _ = ig3_f1_new(audio_can, 120.0)
    # 2) RMS-normalized + tilt-removed envelope delta
    def norm_env(mel):
        e = mel.mean(axis=1)
        e = e - e.mean()
        # remove linear tilt
        x = np.arange(len(e), dtype=np.float64)
        a, b = np.polyfit(x, e, 1)
        e = e - (a * x + b)
        e = e / (np.std(e) + 1e-9)
        return e
    Th = min(mel_spk.shape[1], mel_can.shape[1])
    es = norm_env(mel_spk[:, :Th])
    ec = norm_env(mel_can[:, :Th])
    env_delta = float(np.abs(es - ec).mean())
    # 3) raw mel L1 (diagnostic only — not B2 criterion alone)
    mel_l1 = float(np.abs(mel_spk[:, :Th] - mel_can[:, :Th]).mean())
    # 4) loudness-only check: RMS of mels
    rms_s = float(np.sqrt((mel_spk ** 2).mean()))
    rms_c = float(np.sqrt((mel_can ** 2).mean()))
    return {
        "F1_spk": round(float(c1s), 1) if c1s else None,
        "F1_can": round(float(c1c), 1) if c1c else None,
        "F1_offset_hz": (round(float(c1s - c1c), 1)
                         if c1s and c1c else None),
        "tilt_removed_env_delta": round(env_delta, 5),
        "mel_L1_raw_diag": round(mel_l1, 5),
        "rms_spk": round(rms_s, 4), "rms_can": round(rms_c, 4),
        "loudness_only": bool(abs(rms_s - rms_c) < 1e-3 and env_delta < 0.05),
    }


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    canon = {v: np.asarray(lib["a44"].item()[v], dtype=np.float32)
             for v in PILOT}
    fm_lib = lib["formants_meas"].item()
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    # B2 repeatability: min |Δ| across F0 that must be exceeded
    # (data-derived later; report raw)

    sets = {}
    for label, singers in [("train_side", TRAIN_SINGERS),
                           ("holdout", HOLDOUT_SINGERS)]:
        for sid in singers:
            comps, err = speaker_components(sid)
            if comps is None:
                sets[f"{label}_{sid}"] = {"error": err}
                continue
            cells = []
            for f0 in F0S:
                for v in PILOT:
                    vi = VOWS.index(v)
                    a_spk, m_spk = render_one(comps[v]["a44_m2"], f0,
                                              model, vi)
                    a_can, m_can = render_one(canon[v], f0, model, vi)
                    c_spk, _ = ig3_f1_new(a_spk, f0)
                    c_can, _ = ig3_f1_new(a_can, f0)
                    f1m = {v: c_spk}  # trio gate below
                    cells.append({
                        "vowel": v, "f0": int(f0),
                        "B2": b2_observables(m_spk, m_can, a_spk, a_can),
                        "F1_spk": round(float(c_spk), 1),
                        "F1_can": round(float(c_can), 1),
                    })
                # B1 IG-3 on speaker trio at this f0
                trio = {}
                for v in PILOT:
                    vi = VOWS.index(v)
                    a_spk, _ = render_one(comps[v]["a44_m2"], f0, model, vi)
                    c1, _ = ig3_f1_new(a_spk, f0)
                    trio[v] = c1
                gate = ig3_r1_r2(trio, fm_lib)
                cells[-1]["B1_IG3_trio"] = gate  # attach to last; also store
                print(f"{label} s{sid} f0={f0} IG3={gate['PASS']} "
                      f"F1={ {k: round(val,1) for k,val in trio.items()} }",
                      flush=True)

            # B2 aggregate per speaker
            offsets = [c["B2"]["F1_offset_hz"] for c in cells
                       if c["B2"]["F1_offset_hz"] is not None]
            envs = [c["B2"]["tilt_removed_env_delta"] for c in cells]
            # repeatability: for each vowel, std of offset across F0
            rep = {}
            for v in PILOT:
                vs = [c["B2"]["F1_offset_hz"] for c in cells
                      if c["vowel"] == v and c["B2"]["F1_offset_hz"] is not None]
                if vs:
                    rep[v] = {
                        "mean_offset": round(float(np.mean(vs)), 1),
                        "std_offset": round(float(np.std(vs)), 1),
                    }
            sets[f"{label}_s{sid}"] = {
                "n_windows": {v: comps[v]["n"] for v in PILOT},
                "cells": cells,
                "B2_summary": {
                    "mean_abs_F1_offset": (round(float(np.mean(
                        np.abs(offsets))), 1) if offsets else None),
                    "mean_env_delta": (round(float(np.mean(envs)), 5)
                                       if envs else None),
                    "repeatability_by_vowel": rep,
                    "loudness_only_cells": sum(
                        1 for c in cells if c["B2"]["loudness_only"]),
                },
            }

    # B1 all IG-3
    b1_all = []
    for k, s in sets.items():
        if "cells" not in s:
            continue
        for c in s["cells"]:
            if "B1_IG3_trio" in c:
                b1_all.append(c["B1_IG3_trio"]["PASS"])
    b1_ok = all(b1_all) if b1_all else False

    # B2: need non-trivial target-side effect + not loudness-only
    b2_flags = []
    for k, s in sets.items():
        if "B2_summary" not in s:
            continue
        sm = s["B2_summary"]
        b2_flags.append(bool(
            (sm["mean_abs_F1_offset"] or 0) >= 15.0
            and (sm["mean_env_delta"] or 0) >= 0.1
            and sm["loudness_only_cells"] == 0))

    out = {
        "gate": "P3-B B2/B3 first speaker set",
        "contract": "docs/design/P3-B_Production_Contract_v1.md",
        "B1_rule": "IG-3 inherit; any FAIL = ABORT that cell",
        "B2_rule": "target-side; exclude loudness/tilt/F0-only/texture; "
                   "report magnitude + identity; repeatability",
        "B2_provisional_bars": {
            "note": "data-driven provisional; final bars after more speakers",
            "mean_abs_F1_offset_hz": 15.0,
            "mean_env_delta": 0.1,
            "loudness_only_cells": 0,
        },
        "B3_rule": "speaker-disjoint (train_side vs holdout)",
        "sets": sets,
        "verdict": {
            "B1_identity": "PASS" if b1_ok else "FAIL",
            "B2_effect": ("PASS" if all(b2_flags) and b2_flags
                          else "OPEN"),
            "B3_holdout": "MEASURED (bars pending)",
            "production_GO": False,
        },
        "status": {
            "P3_B": "B2_MEASURED",
            "P1_3": "UNCHANGED",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"])
    print("->", OUT)


if __name__ == "__main__":
    main()
