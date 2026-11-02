# -*- coding: utf-8 -*-
"""differentiable/diff_glottal_f0t.py — WP1 (Sample Learner Implementation
Ruling 2026-11-01, CONDITIONAL GO): phase-continuous LF-RD three-phase
glottal FLOW, differentiable in (rd, airflow). F0(t) is a FROZEN buffer
(Ruling B2/B4 — no gradient path to pitch/duration/tone by construction).

Upgrade of differentiable/diff_glottal.py per the dedup audit (A4/A5):
adds the F0(t) phase-continuous mode + Rd direct control that the
certified numpy path (tract/source_interface.lf_flow_f0t_rd, 2026-11-01)
gained — now in torch so the AbsS learner differentiates through it.

Shape mapping (identical to the certified numpy version; direction
validated by the 2026-11-01 Rd scan, docstring disclosure there):
    fx      = (3 - 2 rd + sqrt(4 rd^2 - 2 rd + 5)) / (6 (1 + rd))
    oq      = clamp(1 - fx, 0.40, 0.85)                      # te/T0
    ta_frac = clamp(0.02 + 0.06 (rd - 0.8), 0.02, 0.25)      # return tau
    tp_frac = clamp(0.35 - 0.10 rd, 0.15, 0.35)              # rise time
Flow: sin^2 rise over tp -> exp hold-decay to te -> exp return after te.

Initial rd = 1.1 (G0 closure R2: blind-promoted value, unified in
writing — sample_learner_g0_closure.json). Legal domain [0.8, 2.0].
"""
import math

import torch
import torch.nn as nn

TWO_PI = 2.0 * math.pi


class DifferentiableGlottalModelF0T(nn.Module):
    """Per-instance AbsS source operator (Ruling section 0).

    Gradient parameters: rd_raw, airflow_raw (legal domain via clamp —
    C2/C3). F0(t) enters as a frozen buffer; duration/tone never appear
    as tensors with requires_grad (B2/B3/B4).
    """

    def __init__(self, sample_rate: int = 22050, rd_init: float = 1.1,
                 aspiration_init: float = 0.05,
                 asp_oq_mod: float = 0.0, asp_gate_peak: float = 1.0,
                 asp_gate_width: float = 0.30):
        super().__init__()
        self.sample_rate = int(sample_rate)
        self.rd_raw = nn.Parameter(torch.tensor(float(rd_init)))
        self.airflow_raw = nn.Parameter(torch.tensor(0.4))
        # source-layer breath level (B1 whitelist); the realization-layer
        # EQ stays frozen (N4). Legal domain [0, 0.12] (C2).
        self.aspiration_raw = nn.Parameter(torch.tensor(float(aspiration_init)))
        # Per-cycle open-quotient aspiration gate (Phase A DR 2026-11-02).
        # Plain floats, NOT parameters: no gradient path, no fitting
        # surface. RNG CONVENTION (Phase A DR §fit): this twin is the
        # LBFGS fitting operator — jitter/shimmer are deliberately NOT
        # implemented here (a true-random term would inject gradient
        # noise and make fits unreproducible); they live only in the
        # numpy render path (tract/source_interface.lf_flow_f0t_rd).
        # Defaults keep the fitted path byte-identical.
        self.asp_oq_mod = float(asp_oq_mod)
        self.asp_gate_peak = float(asp_gate_peak)
        self.asp_gate_width = float(asp_gate_width)

    # ---- legal-domain mapping (C2/C3; identical to the certified numpy) --
    def mapped_params(self):
        rd = torch.clamp(self.rd_raw, 0.8, 2.0)
        af = torch.clamp(self.airflow_raw, 0.3, 0.7)
        fx = (3.0 - 2.0 * rd + torch.sqrt(4.0 * rd * rd - 2.0 * rd + 5.0)) \
            / (6.0 * (1.0 + rd))
        oq = torch.clamp(1.0 - fx, 0.40, 0.85)
        ta = torch.clamp(0.02 + 0.06 * (rd - 0.8), 0.02, 0.25)
        tp = torch.clamp(0.35 - 0.10 * rd, 0.15, 0.35)
        return rd, af, oq, ta, tp

    def forward(self, f0_t: torch.Tensor, n_samples: int) -> torch.Tensor:
        """f0_t: (T,) frozen constraint contour (Hz; <=5 treated voiced —
        the constraint json carries the singer contour, unvoiced spans are
        outside the fitting mask at the loss layer). Returns (n_samples,)
        glottal FLOW."""
        sr = float(self.sample_rate)
        f0 = f0_t.reshape(-1).to(torch.float32)
        n_grid = f0.numel()
        if n_grid < 2:
            f0 = torch.full((max(2, n_grid),), 340.0)
            n_grid = f0.numel()
        x_src = torch.linspace(0.0, 1.0, n_grid)
        x_dst = torch.linspace(0.0, 1.0, int(n_samples))
        f0_n = f0[torch.floor(x_dst * (n_grid - 1)).long()]
        f0_n = torch.clamp(f0_n, 40.0, 2000.0)

        rd, af, oq, ta_frac, tp_frac = self.mapped_params()
        T0 = 1.0 / f0_n
        te = oq * T0
        tau = torch.clamp(ta_frac, min=0.02) * T0
        tp = torch.clamp(tp_frac, min=0.15) * T0

        phase = torch.cumsum(TWO_PI * f0_n / sr, dim=0)
        t_cyc = torch.remainder(phase / TWO_PI, 1.0) * T0

        safe_tp = torch.clamp(tp, min=1e-6)
        safe_tau = torch.clamp(tau, min=1e-6)
        rise = torch.sin(0.5 * math.pi * torch.clamp(t_cyc / safe_tp, 0.0,
                                                     1.0)) ** 2
        hold = torch.exp(-(t_cyc - tp).clamp(min=0.0)
                         / torch.clamp(0.30 * T0, min=1e-6))
        ret = torch.exp(-(t_cyc - te).clamp(min=0.0) / safe_tau)

        u = torch.where(t_cyc < tp, rise,
                        torch.where(t_cyc < te, hold, ret))
        u = u * (0.5 + 0.5 * af)
        # source-layer aspiration (B1): lowpassed noise mixed on the voiced
        # flow — VECTORALIZED FIR lowpass (a Python EMA loop would detach
        # the aspiration gradient); deterministic (seeded) so fits are
        # reproducible.
        asp = torch.clamp(self.aspiration_raw, 0.0, 0.12)
        if float(asp.detach()) > 1e-6:
            gen = torch.Generator().manual_seed(123)
            noise = torch.randn(u.shape[0], generator=gen)
            n_f = 31
            m = torch.arange(n_f) - (n_f - 1) / 2
            kern = torch.sinc(2.0 * 3500.0 / sr * m) \
                * torch.hann_window(n_f)
            kern = kern / kern.sum()
            lp = torch.nn.functional.conv1d(
                noise[None, None, :], kern[None, None, :],
                padding=n_f // 2)[0, 0]
            lp = lp / (lp.std() + 1e-9)
            if self.asp_oq_mod > 0.0:
                # per-cycle open-quotient gate — vectorized twin of the
                # numpy path (tract/source_interface.lf_flow_f0t_rd):
                # Gaussian bump on within-cycle phase at mu = peak*OQ,
                # sigma = width*OQ, blended against the frame-flat level.
                x_cyc = torch.remainder(phase / TWO_PI, 1.0)
                mu = self.asp_gate_peak * oq
                sig = torch.clamp(self.asp_gate_width * oq,
                                  min=2.0 * f0_n / sr + 1e-12)
                gate = torch.exp(-0.5 * ((x_cyc - mu) / sig) ** 2)
                gate = (1.0 - self.asp_oq_mod) + self.asp_oq_mod * gate
                lp = lp[:u.shape[0]] * gate
            u = u + asp * lp[:u.shape[0]] * (u.std() + 1e-9)
        return u

    @torch.no_grad()
    def effective(self) -> dict:
        rd, af, oq, ta, tp = self.mapped_params()
        return {"rd": round(float(rd), 3), "airflow": round(float(af), 3),
                "oq": round(float(oq), 3), "ta_frac": round(float(ta), 3),
                "tp_frac": round(float(tp), 3),
                "asp_oq_mod": round(self.asp_oq_mod, 3)}
