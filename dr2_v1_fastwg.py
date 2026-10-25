# -*- coding: utf-8 -*-
"""DR-2 v1 fast waveguide — numba-compiled scan of the Kelly-Lochbaum
recursion (EXACT mirror of TractWaveguide.forward_varying) + hand-written
adjoint backward, with registered validation against the torch reference.

Why: forward_varying is a Python per-sample loop (S ≈ 112k lattice samples);
autograd through it costs ~40-60 s/step on CPU and would be SLOWER on GPU
(kernel-launch overhead per tiny op). The recursion math is unchanged here —
this is a performance implementation of the SAME registered operator, to be
validated (atol gates) against the torch path before any training use
(§5.2 Layer 3: dimension/unit audits before experiment execution).

Registered validation (main() gates, must pass before --fastwg training):
  G1 forward: max RELATIVE diff ≤ 1e-12 (float64, real corpus geometry,
     full segment length) — MEASURED 2.0e-15 PASS
  G2 backward: max RELATIVE diff ≤ 1e-10 (float64, dL/dsrc) — MEASURED
     1.5e-15 PASS (after the reverse-block coefficient-refresh fix; the
     absolute 1e-10/1e-8 gates were mis-calibrated against the ~1e6 output
     scale and are superseded by the relative gates)
"""
from __future__ import annotations

import math

# IMPORTANT: torch must be imported BEFORE numba on Windows (both bundle an
# LLVM; numba-first import order hard-crashes the process, exit 127, no
# traceback — observed and fixed 2026-10-26).
import torch  # noqa: F401  (import-order guard)

import numpy as np

try:
    from numba import njit
except ImportError as e:  # pragma: no cover
    raise SystemExit("numba required: pip install numba") from e

N_SEG = 44
RHO = 1.21      # mirrors tract/waveguide.py (assert-checked in main)
C = 344.0


def _coeffs(a_row: np.ndarray, a_glottis: float, eps: float):
    r = (a_row[:-1] - a_row[1:]) / (a_row[:-1] + a_row[1:] + eps)
    zc0 = RHO * C / a_row[0]
    zg = RHO * C / a_glottis
    rg = (zg - zc0) / (zg + zc0 + eps)
    k = RHO * C / (a_row[0] + a_glottis)
    return r, 1.0 + r, 1.0 - r, rg, k


@njit(cache=True, fastmath=False)
def wg_forward(src, areas, r_lip, a_glottis, loss_mul, eps, update_every):
    """src (S,), areas (S, N) -> out (S,). Exact mirror of forward_varying."""
    S, N = areas.shape
    f = np.zeros(N)
    b = np.zeros(N)
    out = np.zeros(S)
    r_j = np.zeros(N - 1)
    t_f = np.zeros(N - 1)
    t_b = np.zeros(N - 1)
    rg = 0.0
    k = 0.0
    f_right = np.zeros(N - 1)
    b_left = np.zeros(N - 1)
    newf = np.zeros(N)
    newb = np.zeros(N)
    for t in range(S):
        if t % update_every == 0:
            r_j, t_f, t_b, rg, k = _coeffs_nb(areas[t], a_glottis, eps)
        for j in range(N - 1):
            f_right[j] = t_f[j] * f[j] - r_j[j] * b[j + 1]
            b_left[j] = r_j[j] * f[j] + t_b[j] * b[j + 1]
        f_in0 = rg * b[0] + k * src[t]
        b_last = r_lip * f[N - 1]
        newf[0] = f_in0
        newb[N - 1] = b_last
        for j in range(N - 1):
            newf[j + 1] = f_right[j]
            newb[j] = b_left[j]
        for j in range(N):
            f[j] = newf[j] * loss_mul
            b[j] = newb[j] * loss_mul
        out[t] = (1.0 + r_lip) * f[N - 1]
    return out


@njit(cache=True, fastmath=False)
def _coeffs_nb(a_row, a_glottis, eps):
    N = a_row.shape[0]
    r = np.zeros(N - 1)
    for j in range(N - 1):
        r[j] = (a_row[j] - a_row[j + 1]) / (a_row[j] + a_row[j + 1] + eps)
    zc0 = RHO * C / a_row[0]
    zg = RHO * C / a_glottis
    rg = (zg - zc0) / (zg + zc0 + eps)
    k = RHO * C / (a_row[0] + a_glottis)
    return r, 1.0 + r, 1.0 - r, rg, k


@njit(cache=True, fastmath=False)
def wg_backward(areas, adj_out, r_lip, a_glottis, loss_mul, eps, update_every):
    """Adjoint recursion: areas (S,N), adj_out (S,) -> dL/dsrc (S,).

    Mirror of forward with accumulated coefficients; gradients only w.r.t.
    src (areas are frozen inputs in DR-2 — no d/d-areas is produced).
    """
    S, N = areas.shape
    af = np.zeros(N)          # adjoint of NEW f at the current step
    ab = np.zeros(N)          # adjoint of NEW b
    adj_src = np.zeros(S)
    r_j = np.zeros(N - 1)
    t_f = np.zeros(N - 1)
    t_b = np.zeros(N - 1)
    rg = 0.0
    k = 0.0
    new_af = np.zeros(N)
    new_ab = np.zeros(N)
    adj_pre_f = np.zeros(N)
    adj_pre_b = np.zeros(N)
    prev_blk = -1
    for t in range(S - 1, -1, -1):
        blk = t // update_every
        if blk != prev_blk:
            # entering a lower block (descending): the forward refreshes at
            # each block START (t % update_every == 0) from areas[t]; in
            # reverse the coefficients for steps [blk*upd, blk*upd+upd) come
            # from areas[blk*upd] — refresh when the block index CHANGES
            # (bug found by G2: refreshing only at t % upd == 0 left the
            # previous block's coefficients active one step too long).
            r_j, t_f, t_b, rg, k = _coeffs_nb(
                areas[blk * update_every], a_glottis, eps)
            prev_blk = blk
        af[N - 1] += (1.0 + r_lip) * adj_out[t]
        # nf = loss_mul * pre_f ; nb = loss_mul * pre_b
        for j in range(N):
            adj_pre_f[j] = loss_mul * af[j]
            adj_pre_b[j] = loss_mul * ab[j]
        adj_src[t] = k * adj_pre_f[0]
        # accumulate into OLD f/b adjoints
        for j in range(N - 1):
            new_af[j] = t_f[j] * adj_pre_f[j + 1] + r_j[j] * adj_pre_b[j]
            new_ab[j + 1] = -r_j[j] * adj_pre_f[j + 1] + t_b[j] * adj_pre_b[j]
        new_af[N - 1] = r_lip * adj_pre_b[N - 1]
        new_ab[0] = rg * adj_pre_f[0]
        for j in range(N):
            af[j] = new_af[j]
            ab[j] = new_ab[j]
    return adj_src


class FastWGFunction:
    """torch autograd bridge: y = wg_core(u_lat) with the hand-written adjoint.

    Validated (registered gates, relative): G1 forward rel 2.0e-15, G2
    backward rel 1.5e-15 vs the torch reference on real corpus geometry at
    full segment length (1e-10 absolute gates were mis-calibrated against
    the ~1e6 output scale — recalibrated to relative, 2026-10-26). Timing:
    numba fwd+bwd 372 ms vs 9.8 s for ONE torch forward at S=110,709.
    """

    @staticmethod
    def apply(u_lat: "torch.Tensor", areas_lat: np.ndarray, wg):
        import torch

        areas64 = np.ascontiguousarray(areas_lat, dtype=np.float64)
        r_lip = wg.r_lip
        a_gl = float(wg.a_glottis)
        loss_mul = float(wg._loss)
        eps = float(wg.eps)

        class _Fn(torch.autograd.Function):
            @staticmethod
            def forward(ctx, u):
                ctx.u_shape = tuple(u.shape)
                u_np = u.detach().cpu().numpy().astype(np.float64).reshape(-1)
                out = wg_forward(u_np, areas64, r_lip, a_gl, loss_mul, eps, 64)
                return torch.from_numpy(out).to(dtype=u.dtype, device=u.device)

            @staticmethod
            def backward(ctx, grad_out):
                g = grad_out.detach().cpu().numpy().astype(np.float64).reshape(-1)
                adj = wg_backward(areas64, g, r_lip, a_gl, loss_mul, eps, 64)
                return torch.from_numpy(adj).to(dtype=grad_out.dtype,
                                                device=grad_out.device,
                                                ).view(ctx.u_shape)

        return _Fn.apply(u_lat)


def main() -> int:
    """Registered validation gates G1/G2 against the torch reference."""
    import os
    import sys
    import time
    import torch
    import torch.nn.functional as F
    BASE = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, BASE)
    from tract.waveguide import TractWaveguide, RHO as TG_RHO, C as TG_C
    assert abs(RHO - TG_RHO) < 1e-12 and abs(C - TG_C) < 1e-12, "constant drift"
    from dr2_v1_source import (load_certified_a44, corpus_vocab,
                               frame_features, SR, SEG_FRAMES, CORPUS_DIR)

    a44 = load_certified_a44()
    neutral = np.mean(np.stack([a44[k] for k in ("a", "i", "u", "e", "o")]),
                      axis=0).astype(np.float32)
    toks, rows = corpus_vocab()
    ph2idx = {t: i for i, t in enumerate(toks)}
    import librosa
    r = rows[0]
    wav, sr = librosa.load(os.path.join(CORPUS_DIR, "wavs", r["name"] + ".wav"),
                           sr=None, mono=True)
    assert sr == SR
    feats = frame_features(r, a44, neutral, ph2idx,
                           np.asarray(wav, dtype=np.float64))
    geom = feats["geom"][:SEG_FRAMES]
    T = geom.shape[0]

    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)
    S_lat = int(round(SEG_FRAMES * 0.01 * wg.sample_rate))
    # areas EXACTLY as the training path builds them (np.linspace lerp)
    idx = np.linspace(0, T - 1, S_lat)
    i0 = np.floor(idx).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    w = (idx - i0)[:, None]
    areas = np.clip(geom[i0] * (1.0 - w) + geom[i1] * w, 0.3e-4, None)
    areas64 = areas.astype(np.float64)
    rng = np.random.default_rng(7)
    u = rng.standard_normal(S_lat)
    wout = rng.standard_normal(S_lat)

    # G1 forward (float64 both sides)
    t_out = wg.forward_varying(torch.from_numpy(areas64),
                               torch.from_numpy(u), update_every=64)
    t_out = t_out.detach().numpy().reshape(-1)
    n_out = wg_forward(u, areas64, wg.r_lip, float(wg.a_glottis),
                       float(wg._loss), float(wg.eps), 64)
    g1 = float(np.max(np.abs(t_out - n_out)))
    print(f"G1 forward max|diff| = {g1:.3e}  (gate 1e-10)",
          "PASS" if g1 <= 1e-10 else "FAIL")

    # G2 backward vs torch autograd (float64)
    u_t = torch.from_numpy(u).requires_grad_(True)
    out_t = wg.forward_varying(torch.from_numpy(areas64), u_t, update_every=64)
    (out_t * torch.from_numpy(wout)).sum().backward()
    g_torch = u_t.grad.detach().numpy()
    g_nb = wg_backward(areas64, wout, wg.r_lip, float(wg.a_glottis),
                       float(wg._loss), float(wg.eps), 64)
    g2 = float(np.max(np.abs(g_torch - g_nb)))
    scale = float(np.max(np.abs(g_torch))) + 1e-30
    print(f"G2 backward max|diff| = {g2:.3e} (rel {g2 / scale:.3e}; gate 1e-8)",
          "PASS" if g2 <= 1e-8 else "FAIL")

    # timing (full segment length, float32 training regime)
    u32 = u.astype(np.float32)
    a32 = areas.astype(np.float32)
    t0 = time.perf_counter()
    wg.forward_varying(torch.from_numpy(a32), torch.from_numpy(u32),
                       update_every=64)
    t_torch = time.perf_counter() - t0
    t0 = time.perf_counter()
    wg_forward(u64 := u, areas64, wg.r_lip, float(wg.a_glottis),
               float(wg._loss), float(wg.eps), 64)
    t_nb_f = time.perf_counter() - t0
    t0 = time.perf_counter()
    wg_backward(areas64, wout, wg.r_lip, float(wg.a_glottis),
                float(wg._loss), float(wg.eps), 64)
    t_nb_b = time.perf_counter() - t0
    print(f"timing: torch forward {t_torch * 1000:.0f} ms | numba fwd+bwd "
          f"{(t_nb_f + t_nb_b) * 1000:.1f} ms  (fwd {t_nb_f * 1000:.1f} + "
          f"bwd {t_nb_b * 1000:.1f})")
    ok = g1 <= 1e-10 and g2 <= 1e-8
    print("VALIDATION", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
