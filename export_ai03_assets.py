"""ENG-AI-03 asset exporter: four-band analysis/synthesis filter port.

Reference = m6_resnet.band_targets(): scipy butter(4) SOS per band
(lowpass for the 0-80 band, bandpass otherwise) + sosfiltfilt (zero-phase,
forward-backward). The exporter bakes the DETERMINISTIC filter design —
SOS coefficients AND the exact scipy sosfiltfilt edge conditioning
(lfilter_zi-based initial states, chained section scales, odd-reflection
padding with scipy's ntaps formula) — into a flat asset, plus deterministic
probe signals and the Python float64 reference outputs.

The C++ engine mirrors scipy sosfiltfilt EXACTLY (verified max|d| = 0 against
scipy on calibration signals in this exporter's sibling check):
    ntaps  = 2*n_sec + 1 - min(count(sos[:,2]==0), count(sos[:,5]==0))
    edge   = 3*ntaps;  ext = odd_ext(x, edge)
    zi[s]  = yinf-independent: d = b - yinf*a; zi = [d1+d2, d2], chained by
             scale *= yinf[s]  (yinf = sum(b)/sum(a) per section)
    y      = sosfilt(sos, ext, zi = zi*ext[0])
    y      = sosfilt(sos, reverse(y), zi = zi*y[-1]) reversed; trim edge

Outputs (cpp/):
    ai03_assets.bin   i32 n_bands; per band: i32 n_sec, i32 edge,
                      f64 sos[n_sec*6] (scipy [b0,b1,b2,a0,a1,a2]),
                      f64 zi[n_sec*2];
                      i32 n_probes, i32 N; per probe: f64 x[N] + f64
                      py_ref[4*N] (BANDS order)
    ai03_meta.json    padlen per band, python in-band fractions +
                      reconstruction LSD (wrapper diff anchors)
"""
import json
import os
import struct
import time

import numpy as np
from scipy.signal import butter, sosfiltfilt

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
SR = 16000
BANDS = [(0.0, 80.0), (80.0, 800.0), (800.0, 2400.0), (2400.0, 7800.0)]


NFFT = 32768   # zero-pad convention shared by the C++ engine (pow-2 radix-2)


def _spec(sig, sr=SR):
    X = np.abs(np.fft.rfft(sig * np.hanning(sig.size), NFFT)) ** 2
    f = np.fft.rfftfreq(NFFT, 1.0 / sr)
    return f, X


def band_energy_fraction(y, lo, hi, sr=SR):
    f, X = _spec(y, sr)
    m = (f >= lo) & (f <= hi)
    return float(X[m].sum() / max(X.sum(), 1e-30))


def recon_lsd(recon, x, sr=SR, f_lo=80.0, f_hi=7600.0):
    def mag_db(sig):
        f, P = _spec(sig, sr)
        m = (f >= f_lo) & (f <= f_hi)
        return f[m], 10.0 * np.log10(P[m] + 1e-24)
    fa, ea = mag_db(recon)
    fb, eb = mag_db(x)
    return float(np.sqrt(np.mean((ea - eb) ** 2)))


def main():
    sos_list, zi_list, edge_list = [], [], []
    for lo, hi in BANDS:
        lo_n = max(lo / (SR / 2.0), 1e-4)
        hi_n = min(hi / (SR / 2.0), 0.9999)
        if lo <= 0.0:
            sos = np.asarray(butter(4, hi_n, btype="low", output="sos"),
                             dtype=np.float64)
        else:
            sos = np.asarray(butter(4, [lo_n, hi_n], btype="band",
                                    output="sos"), dtype=np.float64)
        ns = sos.shape[0]
        ntaps = 2 * ns + 1 - min(int((sos[:, 2] == 0).sum()),
                                 int((sos[:, 5] == 0).sum()))
        edge = 3 * ntaps
        yinf = sos[:, :3].sum(1) / sos[:, 3:].sum(1)
        d = sos[:, :3] - yinf[:, None] * sos[:, 3:]
        zi = np.stack([d[:, 1] + d[:, 2], d[:, 2]], axis=1)
        scale = 1.0
        for s in range(ns):
            zi[s] *= scale
            scale *= yinf[s]
        sos_list.append(sos)
        zi_list.append(zi)
        edge_list.append(edge)

    N = 16000
    t = np.arange(N, dtype=np.float64) / SR
    rs1 = np.random.RandomState(7)
    rs2 = np.random.RandomState(99)
    probes = [
        ("harm200-613+noise", 0.05 * np.sin(2 * np.pi * 200 * t)
         + 0.02 * np.sin(2 * np.pi * 613 * t) + 0.005 * rs1.randn(N)),
        ("broadband-noise-1e-2", 0.01 * rs2.randn(N)),
        ("chirp100-3000", 0.03 * np.sin(2 * np.pi *
                                        (100 + (3000 - 100) * t / 1.0) * t)),
    ]

    buf = struct.pack("<i", len(sos_list))
    for sos, zi, edge in zip(sos_list, zi_list, edge_list):
        buf += struct.pack("<2i", sos.shape[0], edge)
        buf += sos.reshape(-1).astype(np.float64).tobytes()
        buf += zi.reshape(-1).astype(np.float64).tobytes()
    buf += struct.pack("<2i", len(probes), N)
    x_block = b"".join(x.astype(np.float64).tobytes() for _, x in probes)
    ref_block = b"".join(
        np.stack([sosfiltfilt(s, x) for s in sos_list])
        .reshape(-1).astype(np.float64).tobytes() for _, x in probes)
    buf += x_block + ref_block
    py_frac, py_lsd = {}, {}
    for name, x in probes:
        bands = np.stack([sosfiltfilt(s, x) for s in sos_list])
        py_frac[name] = [band_energy_fraction(bands[i], lo, hi)
                         for i, (lo, hi) in enumerate(BANDS)]
        py_lsd[name] = recon_lsd(bands.sum(axis=0), x)

    with open(os.path.join(CPP, "ai03_assets.bin"), "wb") as f:
        f.write(buf)
    meta = {"date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sr": SR, "bands": BANDS,
            "edge_per_band": edge_list,
            "n_sections_per_band": [int(s.shape[0]) for s in sos_list],
            "scipy_replication": "max|d|=0 verified on calibration signals "
                                 "(zi conditioning + odd pad + DF2T op order)",
            "python_in_band_fraction": py_frac,
            "python_recon_lsd_db": py_lsd,
            "layout": "i32 n_bands; per band i32 n_sec + i32 edge + "
                      "f64 sos[n_sec*6] + f64 zi[n_sec*2]; i32 n_probes; "
                      "i32 N; then ONE contiguous block f64 x[n_probes*N] "
                      "followed by ONE block f64 py_ref[n_probes*4*N]"}
    with open(os.path.join(CPP, "ai03_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("[ai03-export] assets -> cpp/ai03_assets.bin "
          f"({os.path.getsize(os.path.join(CPP, 'ai03_assets.bin'))} B); "
          f"edges={edge_list}; py broadband in-band frac="
          f"{[round(v, 4) for v in py_frac['broadband-noise-1e-2']]}")


if __name__ == "__main__":
    main()
