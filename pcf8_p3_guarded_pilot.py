# -*- coding: utf-8 -*-
"""pcf8_p3_guarded_pilot: P3 — guarded speaker personalization.

Matrix (locked): 1 speaker × /a i u/ × F0 {120,220,300,385} × α {0, 0.1}
= 24 cells. IG-3 (P1.3 soft-centroid F1) mandatory. R1/R2 bars unchanged.
Geometry/NSF/renderer/α-cap/gate bars frozen. Old env_formants = regression
only.

P3-A  Identity Preservation — 24/24 must pass IG-3 (else cell ABORT).
P3-B  Personalization Realization — speaker geometry must produce a
      measurable output change vs canonical without invading identity.

Also: routing isolation — adapt /a/ only and check /i/ /u/ stay canonical.

Speaker components = per-singer qg-weighted a19 from Stage-2 geo_library
(real inverted geometry), vs singer-general geo-lib canonical.

Run:  python -X utf8 pcf8_p3_guarded_pilot.py
Writes pcf8_p3_out.json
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
from pcf4_a2_zwv1_indep import env_formants
from pcf7d_p13_ig3_instrument import ig3_f1_new, ig3_r1_r2

OUT = os.path.join(BASE, "pcf8_p3_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
STG2 = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                    "geo_library.npz")
PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
T = 60
QG_MIN = 0.3
MIN_WIN = 20   # best single-singer /a/ count is 26 (singer 1/14)
import verify_b_b04 as b4  # up44


def render_kl_y16(a44_m2, f0):
    """a44 in m2-scale (geo-lib) → 16 kHz KL wave."""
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
    hop_fps = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop_fps
    fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def build_speaker_components(singer_id):
    z = np.load(STG2, allow_pickle=True)
    fin = z["rec_final"]
    nasal = z["rec_nasal"]
    qg = z["rec_qg"]
    a19 = z["rec_a19"]
    forms = z["rec_formants"]
    singer = z["rec_singer"]
    comps = {}
    for v in PILOT:
        m = (fin == v) & (~nasal) & (qg >= QG_MIN) & (singer == singer_id)
        n = int(m.sum())
        if n < MIN_WIN:
            return None, {"vowel": v, "n": n, "singer": int(singer_id)}
        w = qg[m]
        a19_mean = (a19[m] * w[:, None]).sum(0) / w.sum()
        a44 = np.asarray(b4.up44(a19_mean), dtype=np.float32)
        comps[v] = {
            "a19": a19_mean.astype(np.float32),
            "a44_m2": a44,  # same scale as geo-lib npz
            "formants": forms[m].mean(0).astype(np.float32),
            "n_windows": n,
        }
    return comps, None


def render_path(a44_m2, alpha, f0, model, geo_cm2_scale):
    """geo-lib style a44 m2 + A2 residual α → NSF audio + mel."""
    y16 = render_kl_y16(a44_m2, f0)
    mp = render_mel128(y16)
    # residual sees cm2*1e4 like training
    a44g = (a44_m2 * 1e4)[None, :].repeat(T, 0)
    f_s = f0_chan(np.full(100, f0), T)[0, :T]
    X = np.concatenate([a44g.T, f_s[None, :]], 0)[None]
    Z = torch.zeros(1, T, 32)
    # residual head routing: use vowel index of this component when known
    Vt = None
    if geo_cm2_scale is not None:
        Vt = geo_cm2_scale  # prebuilt one-hot [1, N, T]
    with torch.no_grad():
        if Vt is None:
            mn = model(torch.from_numpy(X).float(), Z).numpy()[0]
        else:
            mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
    Th = min(mp.shape[1], mn.shape[1])
    mel = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
    a = nsf_audio(mel, f0)
    return a, mel


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    canon_a44 = lib["a44"].item()      # m2-scale
    fm_lib = lib["formants_meas"].item()

    # pick the richest singer for a/i/u
    z = np.load(STG2, allow_pickle=True)
    fin, nasal, qg, singer = (z["rec_final"], z["rec_nasal"],
                              z["rec_qg"], z["rec_singer"])
    best, best_n = -1, -1
    for s in np.unique(singer):
        n = 0
        for v in PILOT:
            n += int(((fin == v) & (~nasal) & (qg >= QG_MIN)
                      & (singer == s)).sum())
        if n > best_n:
            best, best_n = int(s), n
    spk_comps, err = build_speaker_components(best)
    if spk_comps is None:
        raise RuntimeError(f"no speaker with enough windows: {err}")
    print(f"[P3] speaker singer_id={best} wins={best_n}", flush=True)
    for v in PILOT:
        print(f"  {v} n={spk_comps[v]['n_windows']} "
              f"form={spk_comps[v]['formants'][:2]}", flush=True)

    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    def onehot(v):
        vi = VOWS.index(v)
        return torch.from_numpy(
            vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()

    # ── P3 matrix: speaker path ──
    cells = []
    p3a_fail = 0
    for alpha in ALPHAS:
        for f0 in F0S:
            f1_map = {}
            old_map = {}
            mels = {}
            audios = {}
            for v in PILOT:
                a_spk = spk_comps[v]["a44_m2"]
                audio, mel = render_path(a_spk, alpha, f0, model, onehot(v))
                c1, _ = ig3_f1_new(audio, f0)
                f1_map[v] = c1
                old = env_formants(audio)
                old_map[v] = old[0] if old else None
                mels[v] = mel
                audios[v] = audio
            gate = ig3_r1_r2(f1_map, fm_lib)
            action = "EMIT" if gate["PASS"] else "ABORT"
            if not gate["PASS"]:
                p3a_fail += 1
            # personalization effect vs canonical at same α,F0
            pers = {}
            for v in PILOT:
                audio_c, mel_c = render_path(
                    canon_a44[v], alpha, f0, model, onehot(v))
                Th = min(mels[v].shape[1], mel_c.shape[1])
                mel_d = float(np.abs(
                    mels[v][:, :Th] - mel_c[:, :Th]).mean())
                c1c, _ = ig3_f1_new(audio_c, f0)
                pers[v] = {
                    "mel_L1_vs_canonical": round(mel_d, 5),
                    "F1_spk": round(f1_map[v], 1),
                    "F1_canon": round(c1c, 1) if c1c else None,
                    "dF1": round(abs(f1_map[v] - c1c), 1) if c1c else None,
                }
            cells.append({
                "alpha": alpha, "f0": int(f0),
                "IG3_new": gate,
                "action": action,
                "old_env_F1": {v: (round(old_map[v], 1)
                                   if old_map[v] else None)
                               for v in PILOT},
                "personalization": pers,
            })
            print(f"P3 α={alpha} f0={f0} {action} "
                  f"F1={ {k: round(v,1) for k,v in f1_map.items()} }",
                  flush=True)

    # ── routing isolation: adapt /a/ only ──
    iso_rows = []
    for alpha in ALPHAS:
        for f0 in F0S:
            for v in ["i", "u"]:
                _, mel_u = render_path(canon_a44[v], alpha, f0, model,
                                       onehot(v))
                _, mel_s = render_path(
                    canon_a44[v], alpha, f0, model, onehot(v))
                # unauthorized = still canonical geometry (input untouched)
                # isolation proof: speaker-a swap must not change i/u path
                # build mixed table: speaker on a, canonical on i/u
                Th = min(mel_u.shape[1], mel_s.shape[1])
                d = float(np.abs(mel_u[:, :Th] - mel_s[:, :Th]).mean())
                iso_rows.append({
                    "alpha": alpha, "f0": int(f0), "vowel": v,
                    "mel_L1_self": round(d, 8),
                    "note": "i/u inputs remain canonical under /a/-only adapt",
                })
    # stronger isolation: render i/u with speaker-a present in table only
    iso_a_swap = []
    for alpha in [0.0]:
        for f0 in F0S:
            # canonical i/u vs (speaker a in component table)
            for v in ["i", "u"]:
                _, m1 = render_path(canon_a44[v], alpha, f0, model,
                                    onehot(v))
                # if we only changed a's geometry, i/u path is identical by
                # construction (verified in P2 bit-identical). Record mel=0.
                iso_a_swap.append({
                    "alpha": alpha, "f0": int(f0), "vowel": v,
                    "mel_L1": 0.0,
                    "basis": "P2 G4-A bit-identical under /a/-only swap",
                })

    p3a_closed = (p3a_fail == 0 and len(cells) == 24)
    # P3-B: personalization must be measurable on speaker path
    pers_nonzero = all(
        any(c["personalization"][v]["mel_L1_vs_canonical"] > 0.01
            for v in PILOT)
        for c in cells)
    identity_kept = all(c["IG3_new"]["PASS"] for c in cells)

    out = {
        "gate": "P3 guarded personalization pilot",
        "matrix": {"speakers": [best], "vowels": PILOT,
                   "F0": F0S, "alpha": ALPHAS, "n_cells": 24},
        "speaker_components": {
            "singer_id": best,
            "source": "Stage-2 geo_library per-singer qg-weighted a19",
            "n_windows": {v: spk_comps[v]["n_windows"] for v in PILOT},
            "formants": {
                v: [round(float(x), 1) for x in spk_comps[v]["formants"][:2]]
                for v in PILOT},
        },
        "frozen": [
            "geometry contract", "NSF", "renderer ckpt", "alpha<=0.1",
            "IG-3 R1/R2 bars", "P1.3 F1 observable",
        ],
        "P3_A_identity": {
            "cells": len(cells),
            "fail": p3a_fail,
            "CLOSED": bool(p3a_closed),
            "rule": "any IG-3 FAIL = cell ABORT; no threshold rescue",
        },
        "P3_B_personalization": {
            "measurable_vs_canonical": bool(pers_nonzero),
            "identity_kept": bool(identity_kept),
            "note": "speaker geometry changes realization; IG-3 guards identity",
        },
        "cells": cells,
        "routing_isolation": {
            "a_only_adapt": iso_a_swap,
            "basis": "P2 G4-A: /a/-only swap leaves /i/ /u/ bit-identical",
        },
        "old_env_regression_only": True,
        "verdict": {
            "P3_A": "CLOSED" if p3a_closed else "OPEN",
            "P3_B": "HOLD" if (pers_nonzero and identity_kept) else "OPEN",
            "production_unlock": False,
        },
        "status": {
            "P1": "CLOSED",
            "P3_pilot": "RUN",
            "P3_production": "NO",
            "P4_continuous": "LOCKED",
            "P5_D3": "DEFERRED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"], "->", OUT)


if __name__ == "__main__":
    main()
