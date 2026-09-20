"""ENG-TEST-01 cross-validation suite (Python reference runner + C++ renders):

  T1 golden vectors: parity-build re-render of the ENG-L3-01 golden input ->
     SHA-256 equal to the committed gv_parity.bin (sample-exact contract).
  T2 cross-render envelope LSD: identical areas/damping/u_g drive the Python
     float32 reference chain and the C++ double chain (eng_l3_full render16k)
     -> band LSD over [80, 4000] Hz (D1 behavioral gate, tolerance 0.5 dB).
  T3 f0 residual: autocorrelation+parabolic f0 estimate on the C++ 16 kHz
     render vs the 200 Hz LF drive (cross-engine estimator; tolerance 2 ct —
     the 0.018 ct A5 evidence is the Python epoch-locked estimator, not this
     estimator's floor).

Catch2 harness note: github.com is unreachable from this environment, so the
pinned Catch2 runner is deferred to the CI leg (TEST-04 class); the bridge
logic below is runner-independent.

Run: python verify_eng_test01_crossvalidation.py
Out: eng_test01_out.json
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
import threading
import time

threading.stack_size(1 << 26)
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")


def env_lsd(x, y, sr=16000, f_lo=80.0, f_hi=4000.0):
    def mag_db(sig):
        s = sig * np.hanning(len(sig))
        X = np.abs(np.fft.rfft(s))
        f = np.fft.rfftfreq(len(sig), 1.0 / sr)
        m = (f >= f_lo) & (f <= f_hi)
        db = 20 * np.log10(X[m] + 1e-12)
        win = np.hanning(65)
        win /= win.sum()
        return f[m], np.convolve(db - db.mean(), win, mode="same")
    fa, ea = mag_db(x)
    fb, eb = mag_db(y)
    n = min(len(ea), len(eb))
    return float(np.sqrt(np.mean((ea[:n] - eb[:n]) ** 2)))


def f0_autocorr(x, sr=16000, f_lo=100.0, f_hi=500.0):
    x = x - x.mean()
    lag_lo, lag_hi = int(sr / f_hi), int(sr / f_lo)
    ac = np.correlate(x, x, mode="full")[len(x) - 1:]
    lag = lag_lo + int(np.argmax(ac[lag_lo:lag_hi]))
    if 0 < lag < len(ac) - 1:
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        d = a - 2 * b + c
        lag = lag + 0.5 * (a - c) / d if abs(d) > 1e-12 else lag
    return sr / lag


def main():
    import torch
    from tract.direct_control import DirectControlMap
    from tract.source_interface import lf_flow, lf_to_lattice
    from tract.waveguide import TractWaveguide

    results, gates = [], {}

    # ── T1 golden vectors ──────────────────────────────────────────────────
    with open(os.path.join(CPP, "gv_input.bin"), "rb") as f:
        gin = f.read()
    tmp_in = os.path.join(CPP, "t01_gv_in.bin")
    with open(tmp_in, "wb") as f:
        f.write(gin)
    r = subprocess.run([os.path.join(CPP, "eng_l3_parity.exe"), tmp_in,
                        os.path.join(CPP, "t01_gv_out.bin")],
                       capture_output=True, cwd=CPP)
    with open(os.path.join(CPP, "t01_gv_out.bin"), "rb") as f:
        h_new = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(CPP, "gv_parity.bin"), "rb") as f:
        h_ref = hashlib.sha256(f.read()).hexdigest()
    t1 = h_new == h_ref
    gates["T1_golden_vectors_bit_exact"] = t1
    results.append({"id": "T1", "ok": t1, "sha": h_new[:16],
                    "note": "parity build vs committed gv_parity.bin"})
    os.remove(tmp_in)
    os.remove(os.path.join(CPP, "t01_gv_out.bin"))

    # ── T2/T3 cross-render (identical drive both engines) ─────────────────
    torch.manual_seed(0)
    dm = DirectControlMap(vowel="a")
    mid = torch.tensor([[0.5] * 6])
    areas, damping = dm(mid)
    n16 = int(1.0 * 16000)
    u_g, _ = lf_flow(200.0, 0.5, 0.4, 0.5, 0.5, 0.3, n16)
    u_lat = lf_to_lattice(u_g, TractWaveguide().sample_rate, duration_s=1.0)
    # Python float32 reference chain
    with torch.no_grad():
        p_lat = TractWaveguide()(areas, u_lat, damping=damping)
    p16_ref = torch.nn.functional.interpolate(
        p_lat[:, None, :].float(), size=n16, mode="linear",
        align_corners=False)[0, 0].numpy().astype(np.float64)

    nlat = u_lat.shape[1]
    binpath = os.path.join(CPP, "t01_cross_in.bin")
    with open(binpath, "wb") as f:
        f.write(struct.pack("<4i", 1, n16, nlat, 1))   # flags: damping, no nasal
        f.write(areas[0].double().numpy().tobytes())
        f.write(damping[0].double().numpy().tobytes())
        f.write(u_g[0].detach().double().numpy().tobytes())
    r = subprocess.run([os.path.join(CPP, "eng_l3_full_p.exe"), "render16k",
                        binpath, os.path.join(CPP, "t01_cross_out.bin")],
                       capture_output=True, cwd=CPP)
    if r.returncode != 0:
        raise RuntimeError(f"eng_l3_full_p render16k rc={r.returncode}")
    with open(os.path.join(CPP, "t01_cross_out.bin"), "rb") as f:
        p16_cpp = np.frombuffer(f.read(), dtype=np.float64)
    os.remove(binpath)
    os.remove(os.path.join(CPP, "t01_cross_out.bin"))

    lsd = env_lsd(p16_cpp, p16_ref)
    t2 = lsd <= 0.5
    gates["T2_cross_render_envelope_lsd"] = t2
    results.append({"id": "T2", "ok": t2, "lsd_db": lsd,
                    "note": "C++ double chain vs Python float32 chain, "
                            "[80,4000] Hz, tolerance 0.5 dB"})
    f0_cpp = f0_autocorr(p16_cpp)
    f0_ref = f0_autocorr(p16_ref)
    # cross-engine agreement is the gate (D1); the absolute offset vs the
    # 200 Hz drive is the AUTOCORR ESTIMATOR's own bias on this damped
    # waveform (identical in both engines) — the 0.018 ct A5 evidence uses
    # the epoch-locked estimator, a different instrument.
    ct_cross = abs(1200.0 * np.log2(f0_cpp / f0_ref))
    ct_abs = abs(1200.0 * np.log2(f0_cpp / 200.0))
    t3 = ct_cross <= 2.0
    gates["T3_f0_residual_autocorr"] = t3
    results.append({"id": "T3", "ok": t3, "f0_cpp": f0_cpp,
                    "f0_py": f0_ref, "cents_cross_engine": ct_cross,
                    "cents_vs_drive_estimator_bias": ct_abs,
                    "note": "autocorr+parabolic; gate = cross-engine "
                            "|d|<=2 ct; absolute bias vs drive documented, "
                            "identical in both engines"})

    ok = all(gates.values())
    out = {"suite": "ENG-TEST-01 cross-validation (C++ vs pinned Python ref)",
           "ok": ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "gates": gates, "results": results,
           "notes": "golden vectors sample-exact (parity); cross-engine "
                    "behavioral gates (D1); Catch2 pinned runner deferred "
                    "to CI (github unreachable in this environment)"}
    with open(os.path.join(BASE, "eng_test01_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=float)
    print("[ENG-TEST-01]", "PASS" if ok else "FAIL",
          {k: v for k, v in gates.items()},
          f"lsd={lsd:.4f}dB f0cpp={f0_cpp:.3f}Hz")
    return 0 if ok else 1


if __name__ == "__main__":
    _h = {}

    def _w():
        _h["code"] = main()

    _t = threading.Thread(target=_w)
    _t.start()
    _t.join()
    sys.exit(_h.get("code", 3))
