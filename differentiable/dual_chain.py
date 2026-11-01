# -*- coding: utf-8 -*-
"""differentiable/dual_chain.py — WP3 (Sample Learner Ruling 2026-11-01):
proxy-chain / certification-chain dual-chain skeleton.

  proxy chain         torch, 22.05 kHz — produces GRADIENTS
                      (DifferentiableGlottalModelF0T -> proxy tract -> loss)
  certification chain kl_renderer, 44.1 kHz — produces SELECTION EVIDENCE
                      (gate: pitch/clicks/register + voice distance; never
                      differentiated)

Boundary (N4): the certification chain runs at the canonical realization
config (frozen); the proxy chain never includes the realization EQ. The
two chains meet only at checkpoint selection (observables), not in the
gradient path.

This skeleton fixes the interfaces; the loop integration lands with the
L-BFGS fitting engine (G1 first instance).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import torch


@dataclass
class DualChainResult:
    proxy_loss: float
    proxy_observables: dict
    certification: dict | None = None   # filled on checkpoint steps only
    notes: list = field(default_factory=list)


class DualChain:
    def __init__(self, operator, observable, geometry_provider,
                 cert_render_fn=None, cert_every: int = 25):
        """operator: DifferentiableGlottalModelF0T (torch)
        observable: H21EnvObservable (torch, differentiable)
        geometry_provider: callable -> certified tract geometry (frozen)
        cert_render_fn: callable(theta_dict) -> (y, gate_report)
                        [kl_renderer path; None until G1 wiring]"""
        self.operator = operator
        self.observable = observable
        self.geometry_provider = geometry_provider
        self.cert_render_fn = cert_render_fn
        self.cert_every = int(cert_every)
        self._step = 0

    def proxy_loss(self, f0_t: torch.Tensor, theta_extra: dict | None = None
                   ) -> torch.Tensor:
        """Differentiable proxy loss on the stable-voiced mask. The full
        multi-term loss (L_mrstft + L_h21env + L_env + L_smooth + L_tilt)
        lands here; L_h21env is wired via self.observable."""
        n = int(f0_t.numel() * 160)          # frame-to-sample ratio placeholder
        u = self.operator(f0_t, n)
        gap, voiced = self.observable(u, f0_t)
        v = gap[voiced]
        return -(v.mean() if v.numel() else gap.mean() * 0.0)

    def certification(self, theta: dict) -> dict:
        """Checkpoint-step certification via the kl_renderer chain
        (wired at G1; the realization config is frozen — N4)."""
        if self.cert_render_fn is None:
            return {"status": "not-wired (G1 pending)"}
        return self.cert_render_fn(theta)

    def step(self, f0_t: torch.Tensor, theta: dict) -> DualChainResult:
        self._step += 1
        loss = self.proxy_loss(f0_t)
        cert = None
        if self.cert_render_fn and self._step % self.cert_every == 0:
            cert = self.certification(theta)
        return DualChainResult(proxy_loss=float(loss.detach()),
                               proxy_observables={},
                               certification=cert)
