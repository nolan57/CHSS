"""ENG-AI-01 quantization branch (conditional: CPU RTF > 0.05 measured).
Dynamic INT8 quantization of the velocity graph; must re-certify A17
(deterministic 5x re-run) and band-energy plausibility (<10% outside the
physiological bands), else quantization is REJECTED and the fp32 graph
stands. Rel-err vs torch is reported for transparency (the 1e-3 gate
belongs to the fp32 export; quantized accuracy is judged by the task's own
A17 + band-energy gates).

Run: python verify_eng_ai01b_quant.py
Out: eng_ai01b_out.json
"""
import json
import os
import struct
import time

import numpy as np
import onnxruntime as ort
from onnxruntime.quantization import quantize_dynamic, QuantType

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
STEPS = 8
BANDS = [(0.0, 80.0), (80.0, 800.0), (800.0, 2400.0), (2400.0, 7800.0)]


def band_energy_fraction(x, sr=16000):
    """Fraction of energy inside the physiological band union [0, 7800]."""
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / sr)
    inside = np.zeros_like(f, dtype=bool)
    for lo, hi in BANDS:
        inside |= (f >= lo) & (f <= hi)
    return float(X[inside].sum() / max(X.sum(), 1e-30))


def main():
    quantize_dynamic(os.path.join(CPP, "ai_vel.onnx"),
                     os.path.join(CPP, "ai_vel_int8.onnx"),
                     weight_type=QuantType.QInt8)
    with open(os.path.join(CPP, "ai_gate_in.bin"), "rb") as f:
        n = struct.unpack("<i", f.read(4))[0]
        y_dsp = np.frombuffer(f.read(8 * n)).reshape(1, 1, n)
        zbio = np.frombuffer(f.read(8 * n * 32)).reshape(1, n, 32)
        controls = np.frombuffer(f.read(8 * n * 6)).reshape(1, n, 6)
        x0 = np.frombuffer(f.read(8 * n)).reshape(1, 1, n)
    with open(os.path.join(CPP, "ai_gate_ref.bin"), "rb") as f:
        alpha = struct.unpack("<d", f.read(8))[0]
        dy_ref = np.frombuffer(f.read(8 * n))

    enc = ort.InferenceSession(os.path.join(CPP, "ai_enc.onnx"),
                               providers=["CPUExecutionProvider"])
    vel8 = ort.InferenceSession(os.path.join(CPP, "ai_vel_int8.onnx"),
                                providers=["CPUExecutionProvider"])
    y32, z32, c32 = (y_dsp.astype(np.float32), zbio.astype(np.float32),
                     controls.astype(np.float32))

    def sample():
        h_T, band_in, cond = enc.run(None, {"y_dsp": y32, "zbio": z32,
                                            "controls": c32})
        x = x0.astype(np.float32)
        dt = np.float32(1.0 / STEPS)
        for i in range(STEPS):
            t = np.full((1,), i / STEPS, dtype=np.float32)
            inp = np.concatenate([x, y32, h_T, band_in], axis=1)
            v = vel8.run(None, {"inp": inp, "t": t, "cond": cond})[0]
            x = x + dt * v
        return x[0, 0].astype(np.float64)

    sample()
    walls = []
    for _ in range(3):
        t0 = time.perf_counter()
        dy = sample()
        walls.append(time.perf_counter() - t0)
    rtf = min(walls) / (n / 16000.0)
    outs = [sample().tobytes() for _ in range(5)]
    a17 = all(o == outs[0] for o in outs[1:])
    rel = float(np.linalg.norm(dy - dy_ref) /
                max(np.linalg.norm(dy_ref), 1e-30))
    y_final = y_dsp[0, 0] + alpha * dy
    in_band = band_energy_fraction(y_final)
    out_frac = 1.0 - in_band

    accepted = a17 and out_frac < 0.10 and rtf < 0.585  # must beat fp32 RTF
    out = {"suite": "ENG-AI-01b INT8 dynamic quantization branch",
           "ok": True,   # branch completed; acceptance verdict inside
           "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": [{
               "int8_accepted": accepted,
               "a17_deterministic_5x": a17,
               "band_energy_outside_frac": out_frac,
               "band_gate_lt_10pct": out_frac < 0.10,
               "rel_err_dy_vs_torch_fp32": rel,
               "cpu_rtf_int8": rtf, "cpu_rtf_fp32_reference": 0.585,
               "verdict": "quantization accepted" if accepted else
                          "quantization REJECTED (fp32 graph stands)"}],
           "metrics": {"int8_rtf": rtf, "out_band_frac": out_frac},
           "notes": "RTF threshold 0.05 from the task text (GPU-oriented "
                    "M6 bar); the System hard limit RTF<=1.0 is met by the "
                    "fp32 C++ runtime already (0.585)"}
    with open(os.path.join(BASE, "eng_ai01b_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"[ENG-AI-01b] int8 rtf={rtf:.4f} rel={rel:.2e} "
          f"out_band={out_frac*100:.2f}% a17={a17} -> "
          f"{'ACCEPTED' if accepted else 'REJECTED'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
