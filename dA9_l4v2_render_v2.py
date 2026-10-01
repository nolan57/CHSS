# -*- coding: utf-8 -*-
"""dA9_l4v2_render_v2: batched corpus re-render with the FULL round-7
articulation schedule (stops+nasals+fricatives+glides, dA9_schedule).

Batching: frames are grouped by their event node (19/30/33/41); no-event
frames join a group with zero event rows. One waveguide call per group per
clip (~4 calls/clip instead of ~900), nasal areas passed per row.

Output: data_pipeline/dA9_l4v2/renders_v2/<clip>.npz {y16 f16, f0, a44_cm2}
        + dA9_l4v2_render_v2_out.json
"""
import csv
import glob
import json
import os
import sys
import time

import numpy as np
import torch
from scipy.signal import butter, sosfilt

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from tract.waveguide import TractWaveguide     # noqa: E402
from tract.tract_geometry import nasal_branch_areas  # noqa: E402
from dA9_render_hybrid import (                # noqa: E402
    load_models, VOCAB)
import dA9_schedule as S                       # noqa: E402

DATA = os.path.join(BASE, "data_pipeline", "can_bb06_6d")
SOFA_CSV = os.path.join(BASE, "data_pipeline", "dA9_l4v2", "sofa_in",
                        "transcriptions", "transcriptions.csv")
OUT_DIR = os.path.join(BASE, "data_pipeline", "dA9_l4v2", "renders_v2")
OUT = os.path.join(BASE, "dA9_l4v2_render_v2_out.json")
EVENT_NODES = (19, 30, 33, 41)


def band_noise_batch(n, seeds, lo=300.0, hi=7500.0):
    sos = butter(4, [lo / (LAT_RATE / 2), hi / (LAT_RATE / 2)],
                 btype="band", output="sos")
    out = np.empty((len(seeds), n), dtype=np.float32)
    for i, sd in enumerate(seeds):
        x = np.random.RandomState(int(sd)).randn(n)
        y = sosfilt(sos, x)
        out[i] = y / (np.std(y) + 1e-12)
    return out


LAT_RATE = None


def render_clip_batched(core, mean_emb, vae, ad, clip, csv_path, wg,
                        T_override=None):
    global LAT_RATE
    z = np.load(os.path.join(DATA, clip + ".npz"), allow_pickle=False)
    f0 = z["f0"].astype(np.float64)
    ctrl = np.nan_to_num(z["controls"]).astype(np.float32)
    T = len(f0) if T_override is None else T_override
    pid, glot, velum, evg, node, constr = S.build_schedule(csv_path, clip,
                                                           T)
    phn = np.zeros((T, len(VOCAB)), dtype=np.float32)
    phn[np.arange(T), pid] = 1.0
    logf0 = np.where(f0 > 0, np.log(np.maximum(f0, 1e-6)), 0.0)

    with torch.no_grad():
        _, a44 = core(torch.from_numpy(phn),
                      torch.from_numpy(logf0.astype(np.float32)).unsqueeze(1),
                      torch.zeros(T, dtype=torch.long),
                      singer_emb_override=mean_emb)
        a44 = a44.squeeze(1).numpy()
        c_t = torch.from_numpy(ctrl[:T]).unsqueeze(1)
        mu, _ = vae.encode(c_t, torch.zeros(T, 32))
        dz = ad(torch.from_numpy(ctrl[:T]))
        out = vae(c_t, style=torch.zeros(T, dtype=torch.long),
                  speaker=torch.zeros(T, dtype=torch.long),
                  z_override=(mu.squeeze(1) + dz).unsqueeze(1))
        refined = out["refined_dsp"].squeeze(1).numpy()
    a44 = S.apply_constriction(a44, constr)
    tens, airflow = refined[:, 1], refined[:, 3]
    laryn, omeg, atk = refined[:, 2], refined[:, 5], refined[:, 4]

    LAT_RATE = wg.sample_rate
    N_LAT_F = int(round(0.01 * LAT_RATE))
    n16f = int(round(0.01 * ENGINE_RATE))

    voiced = (f0 > 0) & (glot > 0)
    f0b = np.where(voiced, f0, 100.0)
    u_g, _ = lf_flow(torch.from_numpy(f0b).float(),
                     torch.from_numpy(np.where(voiced, tens, 0.5)).float(),
                     torch.from_numpy(np.where(voiced, airflow, 0.4)).float(),
                     torch.from_numpy(np.where(voiced, omeg, 0.5)).float(),
                     torch.from_numpy(np.where(voiced, laryn, 0.5)).float(),
                     torch.from_numpy(np.where(voiced, atk, 0.3)).float(),
                     n16f, noise_bias=-6.0)
    u = u_g.detach().numpy()
    period = ENGINE_RATE / np.maximum(f0b, 1e-6)
    phase = np.cumsum(np.where(voiced, f0, 0.0) * n16f / ENGINE_RATE) % 1.0
    shift = (phase * period) % period
    idx0 = np.arange(n16f)
    rows = np.empty((T, n16f), dtype=np.float32)
    for t in range(T):
        if not voiced[t]:
            rows[t] = 0.0
            continue
        rows[t] = np.interp(idx0 + shift[t], idx0, u[t],
                            left=u[t][0], right=u[t][-1])
    u_lat = lf_to_lattice(torch.from_numpy(rows), LAT_RATE)  # [T, nlat]

    nas_prof = np.asarray(nasal_branch_areas(), dtype=np.float32)
    nas_all = np.stack([nas_prof * float(v) for v in velum])  # [T, N_nas]

    groups = {}
    for t in range(T):
        g = int(node[t]) if evg[t] > 0 else 33
        groups.setdefault(g if g in EVENT_NODES else 33, []).append(t)

    p16_by_frame = [None] * T
    for g, idxs in groups.items():
        idxs = np.array(idxs)
        ev = np.zeros((len(idxs), N_LAT_F), dtype=np.float32)
        has_ev = evg[idxs] > 0
        if has_ev.any():
            seeds = 7 + idxs[has_ev] * 3
            ev[has_ev] = (evg[idxs][has_ev] * S.EVENT_GAIN)[:, None] \
                * band_noise_batch(N_LAT_F, seeds)
        kw = {}
        if g in EVENT_NODES:
            kw = dict(event_source=torch.from_numpy(ev),
                      event_node=g)
        p = wg(torch.from_numpy(a44[idxs]).float(),
               u_lat[idxs],
               nasal_areas=torch.from_numpy(nas_all[idxs]),
               **kw)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1).detach().numpy()
        for i, t in enumerate(idxs):
            p16_by_frame[t] = p16[i]
    y = np.concatenate(p16_by_frame)[:T * n16f]
    return y, a44, f0, dict(frames=int(T),
                            constr=sum(1 for c in constr if c is not None),
                            nasal=int((velum > 0).sum()),
                            events=int((evg > 0).sum()))


def main():
    import soundfile as sf  # noqa: F401
    os.makedirs(OUT_DIR, exist_ok=True)
    S.VOCAB = VOCAB
    from dA9_render_hybrid import RIME_TOKEN_TO_FINAL, FINAL_MAP
    S.RIME_TOKEN_TO_FINAL = RIME_TOKEN_TO_FINAL
    S.FINAL_MAP = FINAL_MAP
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    files = sorted(glob.glob(os.path.join(DATA, "*.npz")))
    rep = {"component": "corpus re-render v2 (full articulation schedule)",
           "clips": {}, "fail": []}
    t00 = time.time()
    for i, fp in enumerate(files):
        clip = os.path.splitext(os.path.basename(fp))[0]
        outp = os.path.join(OUT_DIR, clip + ".npz")
        if os.path.exists(outp):
            continue
        try:
            y16, a44, f0, st = render_clip_batched(core, mean_emb, vae, ad,
                                                   clip, SOFA_CSV, wg)
        except Exception as exc:                   # noqa: BLE001
            rep["fail"].append(f"{clip}:{exc!r}"[:100])
            continue
        np.savez_compressed(outp, y16=y16.astype(np.float16),
                            f0=f0.astype(np.float32),
                            a44_cm2=(a44 * 1e4).astype(np.float32))
        rep["clips"][clip] = st
        if (i + 1) % 20 == 0:
            print(f"[renderv2 {i+1}/{len(files)}] "
                  f"({time.time()-t00:.0f}s)", flush=True)
    rep["total_s"] = round(time.time() - t00, 1)
    rep["n_ok"] = len(rep["clips"])
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("rendered", rep["n_ok"], "fails", len(rep["fail"]),
          f"in {rep['total_s']}s -> {OUT_DIR}")


if __name__ == "__main__":
    main()
