"""ENG-CTRL-01..04 / ENG-L3-06 / ENG-TEST-01 asset exporter.

Materializes the FROZEN weights of the verified Python references
(tract/resonance_control.py ResonanceTractHead, tract/direct_control.py
DirectControlMap — the exact constructions the V4.0-B1/B2/B3 evidence gates
certified) plus the deterministic drive signals of the A6/B2/B3 protocols
into flat little-endian binary files the C++ engine loads at init.

D1 note: the Python references run in torch float32; the exported tensors are
cast to float64 for the C++ double engine. Cross-engine agreement is verified
by behavioral gates (cents / correlations / Spearman), never bit-exactness.
The B1/B3 "bit-identical" gates compare WITHIN the C++ engine (cp vs cp_base
under forbidden controls), which is the same within-engine A17-style contract
used by the Python evidence.

Outputs (all under cpp/):
    ctrl_assets.bin   int32 header [70, 8, 6, 44] then f64:
                      cp_base[70], W_cause[8*6] (row-major k*6+j),
                      W_head[70*8] (row-major i*8+k), W_direct[70*6] (i*6+j)
    a6_probes.bin     A6 G4 battery: int32 n_probes, then per probe:
                      int32 flags(bit0 damping, bit1 nasal), int32 n_src,
                      f64 areas_raw[44], damping?[44], nasal?[28], src[n_src]
    b3_src.bin        int32 n, f64 u_lat[n]      (0.8 s LF drive, B3/B2 omega)
    b2_src_1s.bin     int32 n, f64 u_lat[n]      (1.0 s LF drive, B2 G3)
    ctrl_assets_meta.json  section SHA256s + export timestamps
"""
import hashlib
import json
import os
import struct
import threading
import time

threading.stack_size(1 << 26)
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")

from tract.resonance_control import ResonanceTractHead
from tract.direct_control import DirectControlMap
from tract.stability import AREA_HI, AREA_LO, DAMP_HI, DAMP_LO
from tract.tract_geometry import velar_nasal_vowel, vowel_tract_areas
from tract.source_interface import lf_flow, lf_to_lattice
from tract.waveguide import TractWaveguide, SR_LATTICE


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    os.makedirs(CPP, exist_ok=True)
    meta = {"date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "dtype": "float64 little-endian", "sections": {}}

    torch.manual_seed(0)
    print("[export] building ResonanceTractHead (B1) ...", flush=True)
    head = ResonanceTractHead(vowel="a")
    print("[export] building DirectControlMap (B2/B3) ...", flush=True)
    dm = DirectControlMap(vowel="a")

    cp_base = head.cp_base.detach().numpy().astype(np.float64)
    w_cause = head.W_cause.detach().numpy().astype(np.float64)      # (8,6)
    w_head = head.W_head.detach().numpy().astype(np.float64)        # (70,8)
    w_direct = dm.W.detach().numpy().astype(np.float64)             # (70,6)
    # cp_base equality between the two constructions (both seed-0 fits)
    assert np.array_equal(cp_base, dm.cp_base.detach().numpy()), \
        "cp_base mismatch between B1 head and B2 map"

    buf = struct.pack("<4i", 70, 8, 6, 44)
    buf += cp_base.tobytes()
    buf += w_cause.reshape(-1).tobytes()   # row-major C order by default
    buf += w_head.reshape(-1).tobytes()
    buf += w_direct.reshape(-1).tobytes()
    with open(os.path.join(CPP, "ctrl_assets.bin"), "wb") as f:
        f.write(buf)
    meta["sections"]["ctrl_assets.bin"] = {
        "sha256": sha(buf), "bytes": len(buf),
        "layout": "i32[70,8,6,44] + cp_base[70] + W_cause[8*6] "
                  "+ W_head[70*8] + W_direct[70*6] (f64, row-major)"}

    # ── A6 G4 probe battery (exact construction of verify_v40_a6_stability) ──
    wg = TractWaveguide()
    dur = 10.0

    def build_voiced(duration, f0, airflow=0.8):
        n16 = int(round(duration * 16000))
        g, _ = lf_flow(torch.tensor([f0]), 0.5, airflow, 0.5, 0.5, 0.3, n16)
        return lf_to_lattice(g, wg.sample_rate, duration_s=duration)

    def build_noise(duration, amp, seed):
        torch.manual_seed(seed)
        return amp * torch.randn(1, int(round(duration * wg.sample_rate)))

    def build_impulse_train(duration, rate_hz=10.0):
        src = torch.zeros(1, int(round(duration * wg.sample_rate)))
        step = int(round(wg.sample_rate / rate_hz))
        src[0, ::step] = 1.0
        return src

    T = torch.float32
    ok_a = torch.from_numpy(vowel_tract_areas("a")).float().unsqueeze(0)
    ok_u = torch.from_numpy(vowel_tract_areas("u")).float().unsqueeze(0)
    nas_open = torch.from_numpy(
        velar_nasal_vowel("a", nasal_weight=1.0)["nasal"]).float().unsqueeze(0)
    nas_closed = torch.from_numpy(
        velar_nasal_vowel("a", 0.0)["nasal"]).float().unsqueeze(0)
    raw_alt = torch.tensor([[1e3 if i % 2 else -1e3 for i in range(44)]]).float()
    raw_alt2 = torch.tensor([[1e-8 if i % 3 else 1e1 for i in range(44)]]).float()
    damp_zero = torch.zeros(1, 44, dtype=T)
    damp_max = torch.full((1, 44), 2.0, dtype=T)
    damp_raw = torch.full((1, 44), -50.0, dtype=T)

    probes = [
        {"label": "alt-extreme-impulse", "areas": raw_alt,
         "src": build_impulse_train(dur), "damp": damp_max,
         "nasal": None},
        {"label": "a-noise-1e-3", "areas": ok_a,
         "src": build_noise(dur, 1e-3, 7), "damp": None, "nasal": None},
        {"label": "u-driven-700Hz", "areas": ok_u,
         "src": build_voiced(dur, 700.0), "damp": damp_zero, "nasal": None},
        {"label": "occluded-60Hz", "areas": raw_alt2,
         "src": build_voiced(dur, 60.0, airflow=1.0), "damp": damp_raw,
         "nasal": None},
        {"label": "uniform-wide-nasal", "areas":
         torch.full((1, 44), 25e-4, dtype=T),
         "src": build_voiced(dur, 200.0), "damp": damp_zero,
         "nasal": nas_open},
        {"label": "closed-velum-alt-damp", "areas":
         torch.tensor([[1e4, -1e4] * 22]).float(),
         "src": build_noise(dur, 5e-4, 99), "damp": damp_max,
         "nasal": nas_closed},
    ]
    pb = struct.pack("<i", len(probes))
    for pr in probes:
        src = pr["src"].detach().double().reshape(-1).numpy()
        flags = (1 if pr["damp"] is not None else 0) | \
                (2 if pr["nasal"] is not None else 0)
        pb += struct.pack("<2i", flags, src.size)
        pb += pr["areas"].double().reshape(-1).numpy().tobytes()
        if pr["damp"] is not None:
            pb += pr["damp"].double().reshape(-1).numpy().tobytes()
        if pr["nasal"] is not None:
            pb += pr["nasal"].double().reshape(-1).numpy().tobytes()
        pb += src.tobytes()
    with open(os.path.join(CPP, "a6_probes.bin"), "wb") as f:
        f.write(pb)
    meta["sections"]["a6_probes.bin"] = {
        "sha256": sha(pb), "bytes": len(pb), "n_probes": len(probes),
        "labels": [p["label"] for p in probes],
        "note": "sources replicated deterministically (lf_flow seeds its own "
                "generator with 123; noise seeds 7/99; impulse train "
                "RNG-free). areas/damping exported RAW (out-of-range on "
                "purpose) — the C++ engine applies the tanh squash itself."}

    # ── B3/B2 omega-axis rendered-centroid drive (0.8 s) + B2 G3 drive (1 s) ──
    u_g, _ = lf_flow(200.0, 0.5, 0.4, 0.5, 0.5, 0.3, int(0.8 * 16000))
    u_lat = lf_to_lattice(u_g, SR_LATTICE, duration_s=0.8).detach() \
        .double().reshape(-1).numpy()
    b3 = struct.pack("<i", u_lat.size) + u_lat.tobytes()
    with open(os.path.join(CPP, "b3_src.bin"), "wb") as f:
        f.write(b3)
    meta["sections"]["b3_src.bin"] = {"sha256": sha(b3), "n": int(u_lat.size)}

    u_g2, _ = lf_flow(200.0, 0.5, 0.4, 0.5, 0.5, 0.3, int(1.0 * 16000))
    u_lat2 = lf_to_lattice(u_g2, SR_LATTICE, duration_s=1.0).detach() \
        .double().reshape(-1).numpy()
    b2 = struct.pack("<i", u_lat2.size) + u_lat2.tobytes()
    with open(os.path.join(CPP, "b2_src_1s.bin"), "wb") as f:
        f.write(b2)
    meta["sections"]["b2_src_1s.bin"] = {"sha256": sha(b2),
                                         "n": int(u_lat2.size)}

    meta["constants"] = {"sr_lattice": float(SR_LATTICE),
                         "area_lo": AREA_LO, "area_hi": AREA_HI,
                         "damp_lo": DAMP_LO, "damp_hi": DAMP_HI,
                         "tension_scale": 0.5, "len_scale": 0.005,
                         "omega_damp_scale": 0.9}
    with open(os.path.join(CPP, "ctrl_assets_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("[export] done -> cpp/ctrl_assets.bin (%d B), a6_probes.bin (%d B), "
          "b3_src.bin (%d), b2_src_1s.bin (%d)" %
          (len(buf), len(pb), len(b3), len(b2)))


if __name__ == "__main__":
    _h = {}

    def _worker():
        _h["code"] = main()

    _t = threading.Thread(target=_worker, daemon=False)
    _t.start()
    _t.join()
    raise SystemExit(_h.get("code", 3))
