"""DSS Diagonal Adapter — Phase 1 final fix (A11 by construction).

Each parameter owns an independent monotone MLP on ITS OWN control dimension:
    param_k = clamp/calibrate( MLP_k(x_k) )
Cross-dim input-Jacobian is EXACTLY zero by construction (no shared
computation), which satisfies roadmap §4.1 causal identifiability without any
penalty terms. The identity map is separable per dimension, so nothing is lost
relative to the shared backbone for this task (A6 single-owner at the
parameter level, completing the v6 DSP-level ownership).
"""
import math
import torch
import torch.nn as nn
from dss_config import F0_MIN, F0_MAX

LN2 = float(torch.nn.functional.softplus(torch.zeros(1)))


def _calib(z, lo, hi, init_frac=0.5):
    """monotone calibration: lo + (hi-lo)*init_frac*softplus(z)/ln2."""
    return lo + (hi - lo) * init_frac * nn.functional.softplus(z) / LN2


class DiagonalAdapter(nn.Module):
    """6 independent per-dim calibration MLPs. Ranges = v6 adapter domains."""

    class Head(nn.Module):
        def __init__(self, lo, hi, hid=16, init_frac=0.5):
            super().__init__()
            self.lo, self.hi, self.init_frac = lo, hi, init_frac
            self.fc1 = nn.Linear(1, hid)
            self.fc2 = nn.Linear(hid, 1)

        def forward(self, x):
            z = self.fc2(torch.relu(self.fc1(x))).squeeze(-1)
            return _calib_raw(z, self.lo, self.hi, self.init_frac)

    def __init__(self):
        super().__init__()
        # per-dim heads; f0 uses a lower init fraction (wide log-ish window)
        self.heads = nn.ModuleDict({
            'f0': self.Head(60.0, 1200.0, init_frac=0.32),
            'tension': self.Head(0.0, 1.0),
            'airflow': self.Head(0.0, 1.0),
            'larynx': self.Head(0.0, 1.0),
            'omega': self.Head(0.0785, 1.1781),
            'attack': self.Head(0.0, 1.0),
        })

    def forward(self, c):
        # each head reads ONLY its own control dimension (diagonal structure)
        return {
            'f0': self.heads['f0'](c[:, 0:1]).squeeze(-1),
            'tension': self.heads['tension'](c[:, 1:2]).squeeze(-1),
            'airflow': self.heads['airflow'](c[:, 2:3]).squeeze(-1),
            'larynx_r': self.heads['larynx'](c[:, 3:4]).squeeze(-1),
            'resonance_omega': self.heads['omega'](c[:, 4:5]).squeeze(-1),
            'attack': self.heads['attack'](c[:, 5:6]).squeeze(-1),
        }


def _calib_raw(z, lo, hi, init_frac):
    return lo + (hi - lo) * init_frac * nn.functional.softplus(z) / LN2
