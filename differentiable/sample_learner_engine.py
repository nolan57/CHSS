# -*- coding: utf-8 -*-
"""differentiable/sample_learner_engine.py — the AbsS fitting engine
(owner directive 2026-11-01: P1 消融定权重 + P2 aspiration-HNR 联动 land
BEFORE the first instance enters the loop; multi-init convergence records
are the ONLY defense against the rd flat-region under-constraint disguise;
authority logs are PER-LOSS-TERM because "有权限 under the full loss" is
not "真权限").

Proxy chain (exact for the fitting instance): the R1 sensitivity control
holds the tract FIXED, so the tract is a fixed linear filter — precompute
its pressure impulse response once (impulse through the certified
waveguide, radiation diff included), then the proxy is an FFT convolution
(exact LTI, fully differentiable wrt the source, millisecond evaluations).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from differentiable.diff_glottal_f0t import DifferentiableGlottalModelF0T
from differentiable.obs_h21_env import H21EnvObservable

SR = 22050
COMB_FLOOR_DB = 4.0
DEFAULT_WEIGHTS = {"L_mrstft": 1.0, "L_h21env": 0.5, "L_env": 0.3,
                   "L_smooth": 0.1, "L_tilt": 0.2}


# ------------------------------------------------------------------ IR
@torch.no_grad()
def precompute_ir(areas: np.ndarray, sample_rate: int = SR,
                  n_lat: int | None = None) -> torch.Tensor:
    """Pressure impulse response of the certified waveguide for FIXED
    areas (the waveguide is LTI for frozen geometry). Radiation
    differentiation included (far-field pressure of the lip volume
    velocity). Resampled to the proxy rate."""
    from tract.waveguide import TractWaveguide
    wg = TractWaveguide()
    if n_lat is None:
        n_lat = int(wg.sample_rate * 0.12)
    src = torch.zeros(1, n_lat)
    src[0, 0] = 1.0
    rad = wg.forward(torch.tensor(np.clip(areas, 0.3e-4, None),
                                  dtype=torch.float32)[None, :], src)
    ir = rad[0].double().numpy()
    ir = np.diff(ir, prepend=float(ir[0]) * 0.0)    # radiation diff
    g = math.gcd(int(sample_rate), int(round(wg.sample_rate)))
    from scipy.signal import resample_poly
    ir22 = resample_poly(ir, sample_rate // g,
                         int(round(wg.sample_rate)) // g)
    ir22 = ir22 / (np.abs(ir22).max() + 1e-12)
    return torch.tensor(ir22[:int(sample_rate * 0.06)], dtype=torch.float32)


# ---------------------------------------------------------------- loss
def _stft_log_mag(y: torch.Tensor, n_fft: int, hop: int) -> torch.Tensor:
    w = torch.hann_window(n_fft)
    frames = y.unfold(0, n_fft, hop)
    spec = torch.abs(torch.fft.rfft(frames * w[None, :], dim=1))
    log = torch.log10(spec + 1e-8)
    return log - log.mean(dim=1, keepdim=True)       # CMN


def _tilt(y: torch.Tensor, sr: int) -> float:
    n_fft = 4096
    seg = y[:min(y.numel(), n_fft * 4)]
    S = torch.abs(torch.fft.rfft(seg * torch.hann_window(seg.numel())))
    fr = torch.fft.rfftfreq(seg.numel(), 1.0 / sr)
    m = (fr >= 500) & (fr <= 4000)
    if int(m.sum()) < 8:
        return 0.0
    x = torch.log2(fr[m])
    yv = 20 * torch.log10(S[m] + 1e-10)
    xm = x - x.mean()
    ym = yv - yv.mean()
    return (xm * ym).sum() / ((xm * xm).sum() + 1e-12)


def comb_shape(y: torch.Tensor, f0_med: float, sr: int,
               k_lo: int = 3, k_hi: int = 8) -> torch.Tensor:
    """Re-anchored comb shape (G1 Amendment 01): per-harmonic band levels
    h_k (dB, fixed narrow masks at k·f0 from the FROZEN contour), anchored
    at H3 — shape_k = h_k - h_3 for k in [3..8]. Drops the absolute level
    AND the H1/H2 formant-magnified region; keeps the source-controllable
    upper-comb decay shape (closure sharpness + tilt). Differentiable."""
    n_fft = 4096
    seg = y[:min(y.numel(), n_fft * 4)]
    S = torch.abs(torch.fft.rfft(seg * torch.hann_window(seg.numel()))) ** 2
    fr = torch.fft.rfftfreq(seg.numel(), 1.0 / sr)
    h = []
    for k in range(1, k_hi + 1):
        m = torch.abs(fr - k * f0_med) < 0.22 * f0_med
        h.append(10.0 * torch.log10((S * m).sum() + 1e-16))
    h = torch.stack(h)
    return h[k_lo - 1:] - h[k_lo - 1]        # anchored at H3


def comb_shape_loss(y: torch.Tensor, real: torch.Tensor, f0_med: float,
                    sr: int = SR) -> torch.Tensor:
    sy = comb_shape(y, f0_med, sr)
    sr_ = comb_shape(real, f0_med, sr)
    return torch.abs(sy - sr_).mean()


def full_loss(y: torch.Tensor, real: torch.Tensor, f0_t: torch.Tensor,
              weights: dict, obs: H21EnvObservable, sr: int = SR,
              f0_med: float = 320.0, reanchored: bool = True) -> tuple:
    terms = {}
    n = min(y.numel(), real.numel())
    yp, rp = y[:n], real[:n]
    lm = 0.0
    for n_fft, hop in ((1024, 256), (512, 128)):
        a = _stft_log_mag(yp, n_fft, hop)
        b = _stft_log_mag(rp, n_fft, hop)
        m = min(a.shape[0], b.shape[0])
        lm = lm + torch.abs(a[:m] - b[:m]).mean()
    terms["L_mrstft"] = lm
    if reanchored:
        # G1 Amendment 01: relative comb structure replaces the absolute
        # H2-H1 anchor (weight key kept for the registry)
        terms["L_h21env"] = comb_shape_loss(yp, rp, f0_med, sr)
    else:
        gap_y, v_y = obs.forward(yp, f0_t)
        gap_r, v_r = obs.forward(rp, f0_t)
        anchor = gap_r[v_r].mean() if v_r.any() else gap_r.mean()
        terms["L_h21env"] = torch.abs(gap_y[v_y].mean() - anchor) \
            if v_y.any() else gap_y.abs().mean()
    win = int(0.020 * sr)
    env_y = torch.sqrt(F.avg_pool2d((yp ** 2)[None, None, :],
                                    1, win).reshape(-1) + 1e-12)
    env_r = torch.sqrt(F.avg_pool2d((rp ** 2)[None, None, :],
                                    1, win).reshape(-1) + 1e-12)
    m2 = min(env_y.numel(), env_r.numel())
    env_yn = env_y / (env_y.max() + 1e-12)
    env_rn = env_r / (env_r.max() + 1e-12)
    terms["L_env"] = torch.abs(env_yn[:m2] - env_rn[:m2]).mean()
    d1 = env_yn[1:] - env_yn[:-1]
    d2 = d1[1:] - d1[:-1]
    terms["L_smooth"] = d1.abs().mean() + 0.5 * d2.abs().mean()
    terms["L_tilt"] = torch.abs(_tilt(yp, sr) - _tilt(rp, sr))
    total = sum(weights[k] * v for k, v in terms.items()
                if k in weights and torch.is_tensor(v))
    return total, {k: (round(float(v.detach()), 4)
                       if torch.is_tensor(v) else v)
                   for k, v in terms.items()}


# ---------------------------------------------------------------- fit
@dataclass
class FitResult:
    theta_final: dict
    loss_final: float
    trace: list = field(default_factory=list)
    legality_violations: int = 0


def _flow_and_y(op, irk: torch.Tensor, f0_t: torch.Tensor, n_out: int):
    u = op(f0_t, n_out)
    yc = F.conv1d(u[None, None, :], irk, padding=irk.shape[-1] // 2)
    return u, yc[0, 0, :n_out]


def fit_instance(real_seg: torch.Tensor, f0_t: torch.Tensor, ir: torch.Tensor,
                 weights: dict, init: dict, max_iter: int = 12,
                 comb_guard: bool = True, f0_med: float = 320.0,
                 reanchored: bool = True) -> FitResult:
    """One AbsS instance (G1 Amendment 01): theta = (rd, aspiration) —
    airflow EXITED the fit set at canonical 0.4; L_h21env re-anchored to
    the relative comb shape; legality clamps + P2 comb guard live."""
    obs = H21EnvObservable(sample_rate=SR)
    irk = ir[None, None, :]
    op = DifferentiableGlottalModelF0T(
        sample_rate=SR, rd_init=float(init.get("rd", 1.1)),
        aspiration_init=float(init.get("aspiration", 0.05)))
    with torch.no_grad():
        op.airflow_raw.fill_(0.4)                   # exited fit set
    trace, violations = [], 0

    def closure():
        op.zero_grad()
        _, y = _flow_and_y(op, irk, f0_t, real_seg.numel())
        loss, terms = full_loss(y, real_seg, f0_t, weights, obs,
                                f0_med=f0_med, reanchored=reanchored)
        loss.backward()
        trace.append({"loss": round(float(loss), 4),
                      **{k: round(v, 4) for k, v in terms.items()},
                      "rd": round(float(op.rd_raw.detach()), 3),
                      "aspiration": round(float(op.aspiration_raw.detach()),
                                          3)})
        return loss

    opt = torch.optim.LBFGS([op.rd_raw, op.aspiration_raw],
                            lr=0.4, max_iter=max_iter,
                            line_search_fn="strong_wolfe")
    opt.step(closure)

    rd_v = float(torch.clamp(op.rd_raw.detach(), 0.8, 2.0))
    asp_v = float(torch.clamp(op.aspiration_raw.detach(), 0.0, 0.12))
    if not (0.8 <= float(op.rd_raw.detach()) <= 2.0):
        violations += 1
    theta = {"rd": round(rd_v, 3), "airflow": 0.4,
             "aspiration": round(asp_v, 4)}

    with torch.no_grad():
        m = DifferentiableGlottalModelF0T(sample_rate=SR, rd_init=rd_v,
                                          aspiration_init=asp_v)
        m.airflow_raw.fill_(0.4)
        _, y_final = _flow_and_y(m, irk, f0_t, real_seg.numel())
    if comb_guard:
        cp = comb_prominence(y_final.detach().numpy(), SR)
        if cp < COMB_FLOOR_DB:                     # P2: clamp aspiration
            asp_v = round(asp_v * 0.5, 4)
            theta["aspiration"] = asp_v
            violations += 1
            with torch.no_grad():
                m.aspiration_raw.fill_(asp_v)
                _, y_final = _flow_and_y(m, irk, f0_t, real_seg.numel())
    loss_final, _ = full_loss(y_final, real_seg, f0_t, weights, obs,
                              f0_med=f0_med, reanchored=reanchored)
    return FitResult(theta_final=theta,
                     loss_final=round(float(loss_final), 4),
                     trace=trace, legality_violations=violations)


def multi_init(real_seg, f0_t, ir, weights, inits=(0.8, 1.1, 1.7),
               max_iter: int = 10) -> dict:
    """rd flat-region defense (owner directive): convergence from several
    inits; the final-theta SPREAD is the under-constraint tell."""
    runs = []
    for rd0 in inits:
        r = fit_instance(real_seg, f0_t, ir, weights,
                         {"rd": rd0, "airflow": 0.4, "aspiration": 0.05},
                         max_iter=max_iter)
        runs.append({"init_rd": rd0, **vars(r)})
    finals = [r["theta_final"]["rd"] for r in runs]
    spread = round(max(finals) - min(finals), 4)
    return {"runs": runs, "finals": finals, "final_rd_spread": spread,
            "under_constraint_verdict": (
                "TIGHT — optimum real" if spread <= 0.15
                else "WIDE — flat-region under-constraint suspected; "
                     "more terms/data needed")}


def authority_per_term(real_seg, f0_t, ir, params: dict,
                       weights: dict, perturb_rel: float = 0.10) -> dict:
    """Per-loss-term authority logs (owner directive)."""
    obs = H21EnvObservable(sample_rate=SR)
    irk = ir[None, None, :]
    report = {}
    for pname, val in params.items():
        per_term = {}
        for sign in (+1.0, -1.0):
            p = dict(params)
            p[pname] = val * (1.0 + sign * perturb_rel)
            op = DifferentiableGlottalModelF0T(
                sample_rate=SR, rd_init=p["rd"],
                aspiration_init=p.get("aspiration", 0.05))
            with torch.no_grad():
                op.airflow_raw.fill_(p["airflow"])
                _, y = _flow_and_y(op, irk, f0_t, real_seg.numel())
            _, terms = full_loss(y, real_seg, f0_t, weights, obs)
            for k, v in terms.items():
                per_term.setdefault(k, []).append(v)
        report[pname] = {
            k: {"swing": round(abs(v[0] - v[1]), 4),
                "has_authority": bool(abs(v[0] - v[1]) > 1e-3)}
            for k, v in per_term.items()}
    return report


# ------------------------------------------------------------------ P1
def run_p1(real_seg, f0_t, ir, variants: dict, max_iter: int = 10) -> dict:
    """P1 消融定权重: fit under each weight variant; the selected weights
    = the variant with the lowest CERTIFICATION-side observable distance
    (envelope H2-H1 gap vs real + L_env), not the lowest training loss."""
    results = {}
    for name, w in variants.items():
        r = fit_instance(real_seg, f0_t, ir, w,
                         {"rd": 1.1, "airflow": 0.4, "aspiration": 0.05},
                         max_iter=max_iter)
        obs = H21EnvObservable(sample_rate=SR)
        op = DifferentiableGlottalModelF0T(
            sample_rate=SR, rd_init=r.theta_final["rd"],
            aspiration_init=r.theta_final["aspiration"])
        with torch.no_grad():
            op.airflow_raw.fill_(r.theta_final["airflow"])
            _, y = _flow_and_y(op, ir[None, None, :], f0_t, real_seg.numel())
        gap, voiced = obs.forward(y, f0_t)
        h21 = float(gap[voiced].mean()) if voiced.any() else float("nan")
        results[name] = {"weights": w, "loss_final": r.loss_final,
                         "theta": r.theta_final,
                         "violations": r.legality_violations,
                         "cert_h21_env_db": round(h21, 2)}
        print(f"  P1 {name:12s} loss={r.loss_final:8.4f} "
              f"theta={r.theta_final} cert_H2H1={h21:+.2f} dB "
              f"viol={r.legality_violations}")
    return results


def comb_prominence(y: np.ndarray, sr: int, f0: float = 320.0) -> float:
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    fr = np.fft.rfftfreq(len(y), 1.0 / sr)
    pk, vl = [], []
    k = 4
    while k * f0 < 4000:
        mp = np.abs(fr - k * f0) < 0.25 * f0
        mv = np.abs(fr - (k + 0.5) * f0) < 0.25 * f0
        if mp.any() and mv.any():
            pk.append(10 * math.log10(S[mp].max() + 1e-16))
            vl.append(10 * math.log10(S[mv].mean() + 1e-16))
        k += 1
    return float(np.mean(np.array(pk) - np.array(vl))) if pk else float("nan")
