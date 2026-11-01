# -*- coding: utf-8 -*-
"""differentiable/obs_h21_env.py — WP2 (Sample Learner Ruling 2026-11-01):
the DIFFERENTIABLE envelope-referenced H2-H1 observable.

This is the Phase 2.0 FINALIZED larynx observable (Theory Framework &
Learner Design, observable registry): 1/3-octave envelope dB gap at 2f0
vs f0. Raw point-harmonic H2/H1 is formally DEPRECATED for the larynx
axis (harmonic-comb interference / cross-dim interaction) — the runtime
diagnostics may still report it, but the LEARNER LOSS uses this module.

Differentiability: the band centers come from the FROZEN f0_t constraint
grid (Ruling B2/B4) — the bin masks are constants per frame, so the
observable is differentiable w.r.t. the waveform (and hence w.r.t. the
source parameters through the operator).
"""
import math

import torch

TWO_PI = 2.0 * math.pi


class H21EnvObservable(torch.nn.Module):
    def __init__(self, sample_rate: int = 22050, n_fft: int = 2048,
                 hop: int = 512):
        super().__init__()
        self.sr = int(sample_rate)
        self.n_fft = int(n_fft)
        self.hop = int(hop)
        self.register_buffer("window",
                             torch.hann_window(self.n_fft), persistent=False)
        self.register_buffer("freqs",
                             torch.fft.rfftfreq(self.n_fft, 1.0 / self.sr),
                             persistent=False)

    def _band_power(self, S: torch.Tensor, f_lo: torch.Tensor,
                    f_hi: torch.Tensor) -> torch.Tensor:
        """Band ENERGY (sum) inside [f_lo, f_hi] per frame — the standard
        1/3-octave band level. SUM (not per-bin mean): a per-bin mean
        dilutes narrower low bands less than wider high bands, biasing
        the gap by ~3 dB at f0=320 Hz (measured in test_h21_recovery).
        S: (F, bins)."""
        m = (self.freqs[None, :] >= f_lo[:, None]) \
            & (self.freqs[None, :] < f_hi[:, None])
        return (S * m).sum(dim=1)

    def forward(self, y: torch.Tensor, f0_t: torch.Tensor):
        """y: (n,) waveform (differentiable); f0_t: (Tf,) frozen contour.
        Returns (gap_db per frame (F,), voiced mask (F,))."""
        n = y.numel()
        n_frames = max(1, (n - self.n_fft) // self.hop + 1)
        idx = torch.arange(self.n_fft)[None, :] \
            + (torch.arange(n_frames) * self.hop)[:, None]
        frames = y[idx] * self.window[None, :]
        S = torch.fft.rfft(frames, dim=1).abs() ** 2            # power
        f0_frames = f0_t.reshape(-1).to(torch.float32)
        x_src = torch.linspace(0.0, 1.0, f0_frames.numel())
        x_dst = torch.linspace(0.0, 1.0, n_frames)
        f0_fr = f0_frames[torch.floor(x_dst * (f0_frames.numel()
                                                - 1)).long()]
        f0_fr = torch.clamp(f0_fr, 40.0, 2000.0)
        # 1/3-octave band = center * [2^(-1/6), 2^(+1/6))
        lo1 = f0_fr * 2.0 ** (-1.0 / 6)
        hi1 = f0_fr * 2.0 ** (1.0 / 6)
        lo2 = 2 * f0_fr * 2.0 ** (-1.0 / 6)
        hi2 = 2 * f0_fr * 2.0 ** (1.0 / 6)
        p1 = self._band_power(S, lo1, hi1)
        p2 = self._band_power(S, lo2, hi2)
        gap_db = 10.0 * torch.log10((p2 + 1e-16) / (p1 + 1e-16))
        voiced = (f0_fr > 60.0) & (p1 > 1e-14)
        return gap_db, voiced

    @torch.no_grad()
    def scalar(self, y: torch.Tensor, f0_t: torch.Tensor) -> float:
        gap, voiced = self.forward(y, f0_t)
        v = gap[voiced]
        return round(float(v.mean()) if v.numel() else float("nan"), 2)
