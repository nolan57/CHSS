"""perf_instrument_baseline: T1-3a runtime baseline/instrumentation
(EarlyInsertion adoption 2026-09-18) — MEASUREMENT INFRASTRUCTURE ONLY.

No implementation change, no optimization: fixed benchmark workloads, baseline
RTF / latency / memory, and profiler hooks (cProfile top functions) recorded
once so V4.0-D3 / V4.1-C5 later inherit a ready measurement base.

Workloads (all CPU, torch, fixed seeds, 1 warmup + median of 5):
    W1  TractWaveguide impulse render        B in {1, 8, 32}, n=8192
    W2  KAN 6-member ensemble area()         (960, 96) batch
    W3  M6FlowRenderer.sample 8-step Euler   y_dsp (1,1,512) — UNTRAINED
        weights: measures the compute path shape only, NOT product quality
    W4  JointGraphV42 end-to-end forward     the product-chain composition
Memory: tracemalloc peak per workload + process RSS (psutil if installed).
RTF convention: wall-clock / audio-seconds represented by the workload.

Usage: python -X utf8 perf_instrument_baseline.py [--out perf_baseline.json]
"""
import argparse
import cProfile
import io
import json
import pstats
import sys
import time

import numpy as np
import torch

sys.path.insert(0, ".")
from tract.waveguide import TractWaveguide

RESULTS = {}
INFO = {"note": "T1-3a instrumentation only — no optimization, no mainline "
                "change; RTF = wall / audio-seconds"}


def timeit(fn, reps=5, warmup=1):
    for _ in range(warmup):
        fn()
    ts = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return float(np.median(ts)), float(np.min(ts)), float(np.max(ts))


def profile_top(fn, k=12):
    pr = cProfile.Profile()
    pr.enable()
    fn()
    pr.disable()
    s = io.StringIO()
    st = pstats.Stats(pr, stream=s).sort_stats("cumulative")
    st.print_stats(k)
    lines = [ln.rstrip() for ln in s.getvalue().splitlines()
             if ln.strip()][:k + 6]
    return lines


def rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 1e6, 1)
    except Exception:                                      # noqa: BLE001
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default="perf_baseline.json")
    args = ap.parse_args()
    torch.manual_seed(0)
    t_start = time.time()
    rss0 = rss_mb()

    # ── W1 waveguide impulse render ──────────────────────────────────────────
    wg = TractWaveguide()
    sr = wg.sample_rate
    A = torch.full((32, 44), 3.0e-4)
    for B in (1, 8, 32):
        n = 8192
        src = torch.zeros(B, n)
        src[:, 0] = 1.0
        med, mn, mx = timeit(lambda: wg.forward(A[:B], src))  # noqa: B023
        RESULTS[f"W1_waveguide_B{B}"] = {
            "render_s": med, "audio_s": n / sr,
            "rtf_median": med / (n / sr), "latency_ms": med * 1e3,
            "min_max_s": [mn, mx]}

    # ── W2 KAN ensemble inference ────────────────────────────────────────────
    try:
        from train_kan_a2 import EnsembledKANResp
        obj = torch.load("tmp_a4_ens.pt", map_location="cpu",
                         weights_only=False)
        ens = EnsembledKANResp(obj["members"])
        X = torch.randn(960, 96)
        med, mn, mx = timeit(lambda: ens.area(X))           # noqa: B023
        RESULTS["W2_kan_ensemble_960f"] = {
            "forward_s": med, "frames": 960,
            "ms_per_frame": med * 1e3 / 960, "min_max_s": [mn, mx]}
    except Exception as exc:                                # noqa: BLE001
        RESULTS["W2_kan_ensemble_960f"] = {"error": str(exc)}

    # ── W3 flow-M6 8-step sampler (UNTRAINED — compute path only) ────────────
    try:
        from m6_flowmatch import M6FlowRenderer
        m6 = M6FlowRenderer()
        m6.eval()
        nf = 64
        y = torch.randn(1, 1, nf)                # N aligned to the 64 frames
        zb = torch.randn(1, nf, 32)
        ct = torch.randn(1, nf, 6)
        med, mn, mx = timeit(
            lambda: m6.sample(y, zb, ct, steps=8, seed=0))  # noqa: B023
        RESULTS["W3_flowm6_sample8_64f"] = {
            "sample_s": med, "audio_s": nf * 0.01,
            "rtf_median": med / (nf * 0.01), "min_max_s": [mn, mx],
            "weights": "UNTRAINED random init — compute-path measurement "
                       "only, quality NOT claimed"}
    except Exception as exc:                                # noqa: BLE001
        RESULTS["W3_flowm6_sample8_64f"] = {"error": str(exc)}

    # ── W4 joint graph end-to-end forward ────────────────────────────────────
    try:
        from joint_graph_v42 import JointGraphV42
        jg = JointGraphV42(n_frames=64)
        med, mn, mx = timeit(lambda: jg.forward(seed=0))    # noqa: B023
        RESULTS["W4_joint_graph_forward"] = {
            "forward_s": med, "n_frames": 64,
            "min_max_s": [mn, mx],
            "note": "structural forward of the product chain composition "
                    "(L1 frozen -> M5 -> frozen L3 waveguide -> flow-M6)"}
        RESULTS["W4_profile_top"] = profile_top(lambda: jg.forward(seed=0))
    except Exception as exc:                                # noqa: BLE001
        RESULTS["W4_joint_graph_forward"] = {"error": str(exc)}

    src8 = torch.zeros(8, 8192)
    src8[:, 0] = 1.0
    RESULTS["W1_profile_top_B8"] = profile_top(
        lambda: wg.forward(A[:8], src8))                    # noqa: B023

    # ── memory ───────────────────────────────────────────────────────────────
    import tracemalloc
    tracemalloc.start()
    wg.forward(A[:8], src8)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    RESULTS["memory"] = {"tracemalloc_peak_mb": round(peak / 1e6, 2),
                         "tracemalloc_after_mb": round(cur / 1e6, 2),
                         "rss_start_mb": rss0, "rss_end_mb": rss_mb()}

    INFO["env"] = {"torch": torch.__version__,
                   "threads": torch.get_num_threads(),
                   "device": "cpu"}
    payload = {"suite": "T1-3a runtime baseline instrumentation",
               "date": time.strftime("%Y-%m-%d %H:%M:%S"),
               "info": INFO, "results": RESULTS,
               "elapsed_s": round(time.time() - t_start, 1),
               "disposition": "feeds V4.0-D3 / V4.1-C5; optimization itself "
                              "DEFERRED until after V4.1-B1 + FD adoption "
                              "decision + D1/D2 (rework-risk rationale)"}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, ensure_ascii=False, default=float)
    print(json.dumps({k: v for k, v in RESULTS.items()
                      if not k.endswith("profile_top")}, indent=1))
    print(f"-> {args.out} ({payload['elapsed_s']}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
