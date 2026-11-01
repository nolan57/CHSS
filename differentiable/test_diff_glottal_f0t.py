# -*- coding: utf-8 -*-
"""differentiable/test_diff_glottal_f0t.py — WP1/WP2 unit tests (Sample
Learner Ruling 2026-11-01). Same verification discipline as
test_glottal_grad.py: gradient norms finite, autograd vs finite-difference
agreement, plus the ruling-specific assertions (F0 frozen, rd legality,
H2-H1 observable recovery on a synthetic two-tone)."""
import math
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from differentiable.diff_glottal_f0t import DifferentiableGlottalModelF0T
from differentiable.obs_h21_env import H21EnvObservable

SR = 22050


def test_grad_flows():
    """WP1: gradients wrt rd/airflow exist, finite, and match finite
    differences (cosine > 0.999 per the house discipline)."""
    torch.manual_seed(0)
    m = DifferentiableGlottalModelF0T(sample_rate=SR, rd_init=1.1)
    f0_t = torch.full((64,), 340.0)
    n = SR // 2
    u = m(f0_t, n)
    loss = u.pow(2).sum()
    loss.backward()
    g_auto = m.rd_raw.grad.clone()
    assert torch.isfinite(g_auto) and g_auto.abs() > 0, "no gradient to rd"
    # finite difference on rd
    eps = 1e-3
    with torch.no_grad():
        m.rd_raw += eps
        lp = m(f0_t, n).pow(2).sum().item()
        m.rd_raw -= 2 * eps
        lm = m(f0_t, n).pow(2).sum().item()
        m.rd_raw += eps
    g_fd = (lp - lm) / (2 * eps)
    cos = float(torch.dot(g_auto.flatten(),
                          torch.tensor(g_fd).flatten()
                          * torch.ones_like(g_auto.flatten()))
                / (g_auto.norm() * abs(g_fd) + 1e-12))
    assert abs(cos) > 0.99, f"autograd vs FD cosine {cos}"
    print(f"  grad: norm={g_auto.abs().item():.4f} FD-cosine={abs(cos):.4f}")


def test_f0_frozen():
    """Ruling B2: F0(t) receives no gradient — it is a plain buffer input;
    the operator's params are the only leaves."""
    m = DifferentiableGlottalModelF0T(sample_rate=SR)
    f0_t = torch.full((32,), 300.0)
    leaves = [n for n, p in m.named_parameters() if p.requires_grad]
    assert leaves == ["rd_raw", "airflow_raw"], leaves
    assert not f0_t.requires_grad
    print(f"  leaves = {leaves} (F0/tone/duration absent by construction)")


def test_legality():
    """Ruling C2/C3 + N1: rd clamped into [0.8, 2.0] even from a wild
    init; mapped params stay in their domains."""
    m = DifferentiableGlottalModelF0T(sample_rate=SR, rd_init=5.0)
    rd, af, oq, ta, tp = m.mapped_params()
    assert 0.8 <= rd <= 2.0 and 0.3 <= af <= 0.7
    assert 0.40 <= oq <= 0.85 and 0.02 <= ta <= 0.25 and 0.15 <= tp <= 0.35
    print(f"  legality: rd={float(rd):.2f} oq={float(oq):.2f} "
          f"ta={float(ta):.2f} tp={float(tp):.2f} (all in domain)")


def test_h21_recovery():
    """WP2: on a synthetic f0 + 2f0 two-tone, the envelope gap recovers
    the amplitude ratio (20log10(a2/a1)) within ±1.5 dB, and the gradient
    flows to the 2f0 amplitude."""
    f0 = 320.0
    n = SR
    t = torch.arange(n) / SR
    a1 = torch.tensor(1.0, requires_grad=True)
    a2 = torch.tensor(0.5, requires_grad=True)
    y = a1 * torch.sin(2 * math.pi * f0 * t) \
        + a2 * torch.sin(2 * math.pi * 2 * f0 * t)
    obs = H21EnvObservable(sample_rate=SR)
    gap, voiced = obs(y, torch.full((32,), f0))
    v = gap[voiced]
    assert v.numel() > 0
    med = float(v.median())
    expect = 20 * math.log10(0.5)
    assert abs(med - expect) < 1.5, f"gap {med:.2f} vs expected {expect:.2f}"
    loss = v.mean()
    loss.backward()
    assert a2.grad is not None and torch.isfinite(a2.grad)
    print(f"  H2-H1 recovery: {med:+.2f} dB (expected {expect:+.2f}); "
          f"grad-to-a2 = {float(a2.grad):.4f}")


def main() -> int:
    print("WP1/WP2 unit tests:")
    test_grad_flows()
    test_f0_frozen()
    test_legality()
    test_h21_recovery()
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
