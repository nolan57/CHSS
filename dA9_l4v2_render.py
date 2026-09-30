# -*- coding: utf-8 -*-
"""dA9_l4v2_render: batch physics renders of the 106 aligned B-b-06 clips
through the SAME chain as dA9_render_hybrid.py (SOFA timeline -> arm-2
CoreArtic mean-emb -> 6D via frozen VAE + bb05 adapter -> phase-continuous
per-frame LF -> KL lattice, vectorized over frames) -> 64-mel @16k cache.

Output: data_pipeline/dA9_l4v2/renders/<clip>.npz {mel64, y16_len}
        + dA9_l4v2_render_out.json
"""
import csv
import glob
import json
import os
import sys
import time

import numpy as np
import torch
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from tract.waveguide import TractWaveguide     # noqa: E402
from dA9_render_hybrid import (                # noqa: E402
    load_models, build_timeline, VOCAB, RIME_TOKEN_TO_FINAL, FINAL_MAP)
from dA9_render_hybrid import mel64_16k        # noqa: E402
import soundfile as sf                         # noqa: E402

DATA = os.path.join(BASE, "data_pipeline", "can_bb06_6d")
SOFA_CSV_GLOB = os.path.join(BASE, "data_pipeline", "dA9_l4v2", "sofa_in",
                             "transcriptions", "transcriptions.csv")
OUT_DIR = os.path.join(BASE, "data_pipeline", "dA9_l4v2", "renders")
OUT = os.path.join(BASE, "dA9_l4v2_render_out.json")


def render_clip_fast(core, mean_emb, vae, ad, phn, logf0, ctrl, wg):
    T = len(logf0)
    with torch.no_grad():
        _, a44 = core(torch.from_numpy(phn),
                      torch.from_numpy(logf0.astype(np.float32)).unsqueeze(1),
                      torch.zeros(T, dtype=torch.long),
                      singer_emb_override=mean_emb)
        a44 = a44.squeeze(1)
        c_t = torch.from_numpy(ctrl.astype(np.float32)).unsqueeze(1)
        mu, _ = vae.encode(c_t, torch.zeros(T, 32))
        dz = ad(torch.from_numpy(ctrl.astype(np.float32)))
        out = vae(c_t, style=torch.zeros(T, dtype=torch.long),
                  speaker=torch.zeros(T, dtype=torch.long),
                  z_override=(mu.squeeze(1) + dz).unsqueeze(1))
        refined = out["refined_dsp"].squeeze(1).numpy()
    tens, airflow = refined[:, 1], refined[:, 3]
    laryn, omeg, atk = refined[:, 2], refined[:, 5], refined[:, 4]

    f0 = np.exp(logf0) * (logf0 > 0)
    n16f = int(round(0.01 * ENGINE_RATE))
    nlatf = int(round(0.01 * wg.sample_rate))
    # batched LF: (B=T, n16f); unvoiced rows ~ zero via airflow=0+f0 clamp
    f0b = np.where(f0 > 0, f0, 100.0)
    u_g, _ = lf_flow(torch.from_numpy(f0b).float(),
                     torch.from_numpy(tens).float(),
                     torch.from_numpy(airflow).float(),
                     torch.from_numpy(omeg).float(),
                     torch.from_numpy(laryn).float(),
                     torch.from_numpy(atk).float(),
                     n16f, noise_bias=-6.0)
    u = u_g.detach().numpy()                           # [T, n16f]
    # phase-continuous framing (vectorized fractional shift per row)
    idx0 = np.arange(n16f)
    phase = np.cumsum(np.where(f0 > 0, f0, 0.0) * n16f / ENGINE_RATE) % 1.0
    period = np.where(f0 > 0, ENGINE_RATE / np.maximum(f0, 1e-6), 1.0)
    shift = (phase * period) % period
    rows = []
    for t in range(T):
        if f0[t] <= 0:
            rows.append(np.zeros(n16f, dtype=np.float32))
            continue
        rows.append(np.interp(idx0 + shift[t], idx0, u[t],
                              left=u[t][0], right=u[t][-1]))
    u = np.stack(rows)
    u[f0 <= 0, :] = 0.0
    u_lat = lf_to_lattice(torch.from_numpy(u), wg.sample_rate)
    p = wg(a44.detach(), u_lat.detach())               # [T, nlatf] batched
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    return np.concatenate(p16)[:T * n16f], a44.numpy()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    rows = {}
    for r in csv.DictReader(open(SOFA_CSV_GLOB, encoding="utf-8")):
        rows[r["name"]] = r
    core, mean_emb, vae, ad, _l4 = load_models()
    wg = TractWaveguide()
    files = sorted(glob.glob(os.path.join(DATA, "*.npz")))
    rep = {"component": "L4-v2 paired corpus render (106 clips)",
           "clips": {}, "fail": []}
    t00 = time.time()
    for i, fp in enumerate(files):
        clip = os.path.splitext(os.path.basename(fp))[0]
        if clip not in rows:
            rep["fail"].append(clip + ":no-alignment")
            continue
        outp = os.path.join(OUT_DIR, clip + ".npz")
        if os.path.exists(outp) and "y16" in np.load(outp).files:
            continue
        z = np.load(fp, allow_pickle=False)
        f0 = z["f0"].astype(np.float64)
        ctrl = z["controls"].astype(np.float32)
        T = len(f0)
        phn_ids = build_timeline(clip, T, csv_path=SOFA_CSV_GLOB)
        phn = np.zeros((T, len(VOCAB)), dtype=np.float32)
        phn[np.arange(T), phn_ids] = 1.0
        logf0 = np.where(f0 > 0, np.log(np.maximum(f0, 1e-6)), 0.0)
        t0 = time.time()
        try:
            y16, a44 = render_clip_fast(core, mean_emb, vae, ad,
                                        phn, logf0, ctrl, wg)
        except Exception as exc:                       # noqa: BLE001
            rep["fail"].append(f"{clip}:{exc!r}"[:100])
            continue
        np.savez_compressed(outp, y16=y16.astype(np.float16),
                            f0=f0.astype(np.float32),
                            a44_cm2=(a44 * 1e4).astype(np.float32))
        rep["clips"][clip] = {"frames": T,
                              "render_s": round(time.time() - t0, 1),
                              "finite": bool(np.isfinite(y16).all())}
        if (i + 1) % 20 == 0:
            print(f"[render {i+1}/{len(files)}] "
                  f"({time.time()-t00:.0f}s)", flush=True)
    rep["total_s"] = round(time.time() - t00, 1)
    rep["n_ok"] = len(rep["clips"])
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("rendered", rep["n_ok"], "fails", len(rep["fail"]),
          f"in {rep['total_s']}s -> {OUT_DIR}")


if __name__ == "__main__":
    main()
