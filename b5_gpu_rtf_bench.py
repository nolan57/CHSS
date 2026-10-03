# -*- coding: utf-8 -*-
"""B5 GPU L2 RTF bench — ONNX Runtime CUDA EP, same graphs as ENG-AI-02.

Mirrors cpp/eng_ai_main.cpp sample path:
  enc(y_dsp, zbio, controls) -> h_T, band_in, cond
  8-step Euler: x += dt * vel(inp, t, cond), dt=1/8
  RTF = best_wall / (N/16000)

Writes b5_gpu_rtf_out.json.

Run (on GPU box):  python -X utf8 b5_gpu_rtf_bench.py --dir /root/b5_gpu
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import time
from datetime import datetime, timezone


def load_gate(in_path, ref_path):
    with open(in_path, "rb") as f:
        (n,) = struct.unpack("<i", f.read(4))
        N = int(n)
        yd = struct.unpack("<%dd" % N, f.read(8 * N))
        zb = struct.unpack("<%dd" % (N * 32), f.read(8 * N * 32))
        ct = struct.unpack("<%dd" % (N * 6), f.read(8 * N * 6))
        x0 = struct.unpack("<%dd" % N, f.read(8 * N))
    with open(ref_path, "rb") as f:
        (alpha,) = struct.unpack("<d", f.read(8))
        dy_ref = struct.unpack("<%dd" % N, f.read(8 * N))
        yf_ref = struct.unpack("<%dd" % N, f.read(8 * N))
    return {
        "N": N, "yd": yd, "zb": zb, "ct": ct, "x0": x0,
        "alpha": alpha, "dy_ref": dy_ref, "yf_ref": yf_ref,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=".")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--timed", type=int, default=5)
    ap.add_argument("--a17", type=int, default=3)
    ap.add_argument("--provider", default="cuda")
    ap.add_argument("--out", default="b5_gpu_rtf_out.json")
    args = ap.parse_args()

    import numpy as np
    import onnxruntime as ort

    d = args.dir
    enc_p = os.path.join(d, "ai_enc.onnx")
    vel_p = os.path.join(d, "ai_vel.onnx")
    g = load_gate(os.path.join(d, "ai_gate_in.bin"),
                  os.path.join(d, "ai_gate_ref.bin"))
    N = g["N"]
    dur = N / 16000.0

    providers = []
    if args.provider == "cuda":
        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
    elif args.provider == "trt":
        providers = ["TensorrtExecutionProvider", "CUDAExecutionProvider",
                     "CPUExecutionProvider"]
    else:
        providers = ["CPUExecutionProvider"]

    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    so.intra_op_num_threads = 1
    so.inter_op_num_threads = 1

    enc = ort.InferenceSession(enc_p, so, providers=providers)
    vel = ort.InferenceSession(vel_p, so, providers=providers)
    active = enc.get_providers()

    y32 = np.asarray(g["yd"], dtype=np.float32).reshape(1, 1, N)
    z32 = np.asarray(g["zb"], dtype=np.float32).reshape(1, N, 32)
    c32 = np.asarray(g["ct"], dtype=np.float32).reshape(1, N, 6)
    x0 = np.asarray(g["x0"], dtype=np.float32)

    def sample():
        h_T, band_in, cond = enc.run(
            ["h_T", "band_in", "cond"],
            {"y_dsp": y32, "zbio": z32, "controls": c32})
        x = x0.copy()
        dt = 1.0 / args.steps
        for i in range(args.steps):
            t = np.asarray([i / float(args.steps)], dtype=np.float32)
            inp = np.empty((1, 51, N), dtype=np.float32)
            inp[0, 0, :] = x
            inp[0, 1, :] = y32[0, 0]
            inp[0, 2:50, :] = h_T[0]
            inp[0, 50, :] = band_in[0, 0]
            v = vel.run(["v"], {"inp": inp, "t": t, "cond": cond})[0]
            x = x + dt * v[0, 0]
        return x, h_T, band_in, cond

    # warm-up
    x, *_ = sample()
    walls = []
    for _ in range(args.timed):
        t0 = time.perf_counter()
        x, *_ = sample()
        walls.append(time.perf_counter() - t0)
    best = min(walls)
    rtf = best / dur

    sha = hashlib.sha256(x.astype(np.float32).tobytes()).hexdigest()
    a17_ok = True
    for _ in range(args.a17):
        x2, *_ = sample()
        h2 = hashlib.sha256(x2.astype(np.float32).tobytes()).hexdigest()
        a17_ok = a17_ok and (h2 == sha)

    dy_ref = np.asarray(g["dy_ref"], dtype=np.float64)
    yf_ref = np.asarray(g["yf_ref"], dtype=np.float64)
    yd = np.asarray(g["yd"], dtype=np.float64)
    alpha = float(g["alpha"])
    xd = x.astype(np.float64)
    rel_dy = float(np.sqrt(np.sum((xd - dy_ref) ** 2) /
                           max(np.sum(dy_ref ** 2), 1e-30)))
    yf = yd + alpha * xd
    rel_yf = float(np.sqrt(np.sum((yf - yf_ref) ** 2) /
                           max(np.sum(yf_ref ** 2), 1e-30)))

    bar = 0.05
    payload = {
        "gate": "B5 GPU L2 RTF (ONNX Runtime, 8-step Euler)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provider": args.provider,
        "ort_version": ort.__version__,
        "active_providers": list(active),
        "device_note": "same graphs as ENG-AI-02 (ai_enc/ai_vel); product L2 path",
        "N": N,
        "duration_s": dur,
        "steps": args.steps,
        "walls_s": [round(w, 6) for w in walls],
        "best_wall_s": round(best, 6),
        "rtf": round(rtf, 6),
        "bar": bar,
        "rel_err_dy_vs_torch_ref": rel_dy,
        "rel_err_y_final_vs_torch_ref": rel_yf,
        "a17_sha256_identical": bool(a17_ok),
        "sha256_16": sha[:16],
        "PASS": bool(rtf <= bar and a17_ok and rel_dy <= 1e-2),
        "note": (
            "GPU-oriented M6 bar B5 (RTF<=0.05). "
            "CPU C++ reference was 0.552 (kernel-bound)."
        ),
    }
    out_path = os.path.join(d, args.out)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1)
    print(json.dumps({k: payload[k] for k in
                      ("provider", "active_providers", "rtf", "bar",
                       "rel_err_dy_vs_torch_ref", "a17_sha256_identical",
                       "PASS")}, indent=1))
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
