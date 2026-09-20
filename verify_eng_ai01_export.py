"""ENG-AI-01 gate: exported ONNX graphs reproduce the torch sampler within
rel tol 1e-3 (fp32), 8-step Euler, A17-seeded x0; CPU RTF recorded
(quantization path only triggers if RTF > 0.05 — measured, not assumed).

Run: python verify_eng_ai01_export.py
Out: eng_ai01_out.json
"""
import json
import os
import struct
import time

import numpy as np
import onnxruntime as ort

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
STEPS = 8


def main():
    with open(os.path.join(CPP, "ai_gate_in.bin"), "rb") as f:
        n = struct.unpack("<i", f.read(4))[0]
        y_dsp = np.frombuffer(f.read(8 * n)).reshape(1, 1, n)
        zbio = np.frombuffer(f.read(8 * n * 32)).reshape(1, n, 32)
        controls = np.frombuffer(f.read(8 * n * 6)).reshape(1, n, 6)
        x0 = np.frombuffer(f.read(8 * n)).reshape(1, 1, n)
    with open(os.path.join(CPP, "ai_gate_ref.bin"), "rb") as f:
        alpha = struct.unpack("<d", f.read(8))[0]
        dy_ref = np.frombuffer(f.read(8 * n))
        y_final_ref = np.frombuffer(f.read(8 * n))

    enc = ort.InferenceSession(os.path.join(CPP, "ai_enc.onnx"),
                               providers=["CPUExecutionProvider"])
    vel = ort.InferenceSession(os.path.join(CPP, "ai_vel.onnx"),
                               providers=["CPUExecutionProvider"])

    y32 = y_dsp.astype(np.float32)
    z32, c32 = zbio.astype(np.float32), controls.astype(np.float32)

    def euler_sample():
        h_T, band_in, cond = enc.run(None, {"y_dsp": y32, "zbio": z32,
                                            "controls": c32})
        x = x0.astype(np.float32)
        dt = np.float32(1.0 / STEPS)
        for i in range(STEPS):
            t = np.full((1,), i / STEPS, dtype=np.float32)
            inp = np.concatenate([x, y32, h_T, band_in], axis=1)
            v = vel.run(None, {"inp": inp, "t": t, "cond": cond})[0]
            x = x + dt * v
        return x[0, 0].astype(np.float64), h_T, band_in, cond

    # warm-up pass (session/allocator warm), then best-of-3 wall time
    x0_out, h_T, band_in, cond = euler_sample()
    walls = []
    for _ in range(3):
        t0 = time.perf_counter()
        x0_out, h_T, band_in, cond = euler_sample()
        walls.append(time.perf_counter() - t0)
    wall = min(walls)
    dy = x0_out

    rel_dy = float(np.linalg.norm(dy - dy_ref) /
                   max(np.linalg.norm(dy_ref), 1e-30))
    rel_yf = float(np.linalg.norm(y_final - y_final_ref) /
                   max(np.linalg.norm(y_final_ref), 1e-30))
    rtf = wall / (n / 16000.0)

    ok = rel_dy <= 1e-3 and rel_yf <= 1e-3
    quantization_required = rtf > 0.05
    out = {"suite": "ENG-AI-01 Flow-M6 ONNX export gates",
           "ok": ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": [{
               "rel_err_dy": rel_dy, "rel_err_y_final": rel_yf,
               "tol": 1e-3, "steps": STEPS, "alpha": alpha,
               "cpu_rtf_python_ort": rtf,
               "quantization_required": quantization_required}],
           "metrics": {"rel_err_dy": rel_dy, "rtf": rtf, "alpha": alpha},
           "notes": "x0 draw stays outside the graph (A17 within-engine "
                    "contract; ONNX has no seeded RNG); graphs = encoder "
                    "context + velocity field (fp32, opset 17); TracerWarning "
                    "on _pool_cond shape check is shape-static (fixed N)"
           }
    with open(os.path.join(BASE, "eng_ai01_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-AI-01]", "PASS" if ok else "FAIL",
          f"rel_dy={rel_dy:.2e} rel_yf={rel_yf:.2e} rtF={rtf:.4f}",
          "(quantization NOT required)" if not quantization_required
          else "(RTF>0.05: quantization branch required)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
