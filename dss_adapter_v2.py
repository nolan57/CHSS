"""DSS Adapter v2 — Phase 1 causal decoupling (roadmap §3.2 / 1.4).

Architecture (roadmap "Shared Shallow + Independent Deep"):
    input (6D, normalized) -> shared shallow backbone (Linear 128 x2)
    -> 6 INDEPENDENT deep heads (Linear 128->16 -> ReLU -> Linear 16->1)

The independent deep heads structurally eliminate the shared-deep-layer
leakage that caused M3-001 (larynx->f0 232 cents on the shared-backbone v6
adapter). Residual cross-talk through the shallow backbone is penalized in
training (L_jac off-diagonal input-Jacobian penalty) and measured post-hoc
(cross_talk_matrix).

Identical interface/semantics to the v6 adapter (same RANGES, scaled-softplus
outputs, clamp) so the v6 DSP engine accepts it unmodified.
"""
import math
import torch
import torch.nn as nn
from dss_config import F0_MIN, F0_MAX

OMEGA_LO, OMEGA_HI = 0.0785, 1.1781
R_POLE = 0.85


def scaled_softplus(z, lo, hi, init_frac=0.5):
    ln2 = float(torch.nn.functional.softplus(torch.zeros(1)))
    return lo + (hi - lo) * init_frac * nn.functional.softplus(z) / ln2


class ControlAdapterV2(nn.Module):
    RANGES = [(F0_MIN, F0_MAX), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
              (0.0785, 1.1781), (0.0, 1.0)]
    HEAD_KEYS = ['f0', 'tension', 'airflow', 'larynx', 'omega', 'attack']

    def __init__(self, control_dim=6, hidden_dim=128, head_dim=16):
        super().__init__()
        centers = torch.tensor([(lo + hi) / 2 for lo, hi in self.RANGES])
        scales = torch.tensor([(hi - lo) / 2 for lo, hi in self.RANGES])
        self.register_buffer("in_center", centers)
        self.register_buffer("in_scale", scales)
        self.backbone = nn.Sequential(
            nn.Linear(control_dim, hidden_dim), nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim), nn.ReLU(),
        )
        # 6 INDEPENDENT deep heads (no parameter sharing between them)
        self.heads = nn.ModuleDict({
            k: nn.Sequential(nn.Linear(hidden_dim, head_dim), nn.ReLU(),
                             nn.Linear(head_dim, 1))
            for k in self.HEAD_KEYS})

    def forward(self, c):
        h = self.backbone((c - self.in_center) / self.in_scale)
        o = {k: head(h).squeeze(-1) for k, head in self.heads.items()}
        f0 = scaled_softplus(o['f0'], F0_MIN, F0_MAX, 0.32).clamp(F0_MIN, F0_MAX)
        tension = scaled_softplus(o['tension'], 0.0, 1.0).clamp(0.0, 1.0)
        airflow = scaled_softplus(o['airflow'], 0.0, 1.0).clamp(0.0, 1.0)
        larynx = scaled_softplus(o['larynx'], 0.0, 1.0).clamp(0.0, 1.0)
        omega = scaled_softplus(o['omega'], 0.0785, 1.1781).clamp(0.0785, 1.1781)
        attack = scaled_softplus(o['attack'], 0.0, 1.0).clamp(0.0, 1.0)
        return {'f0': f0, 'tension': tension, 'airflow': airflow,
                'larynx_r': larynx, 'resonance_omega': omega, 'attack': attack}

    def hidden(self, c):
        return self.backbone((c - self.in_center) / self.in_scale)

    def get_neuron_activity(self, x):
        h1 = self.backbone[0](x); h1r = self.backbone[1](h1)
        h2 = self.backbone[2](h1r); h2r = self.backbone[3](h2)
        return {'backbone_layer1': (h1r > 0).float().mean().item(),
                'backbone_layer2': (h2r > 0).float().mean().item()}


def jac_offdiag_penalty(adapter, c, dim_ranges):
    """Mean squared off-diagonal INPUT-Jacobian entries, normalized per-dim by
    the control half-range so all dims contribute on a comparable scale."""
    def f_flat(cc):
        p = adapter(cc)
        return torch.stack([p['f0'], p['tension'], p['airflow'],
                            p['larynx_r'], p['resonance_omega'],
                            p['attack']], dim=-1)
    J = torch.autograd.functional.jacobian(f_flat, c, vectorize=True)
    # (B, out, B, in): extract per-sample blocks J[b, :, b, :]
    idx = torch.arange(c.shape[0], device=c.device)
    Jd = J[idx, :, idx, :]                # (B, out, in)
    scale = torch.tensor([(hi - lo) / 2 for lo, hi in dim_ranges],
                         device=c.device)
    Jn = Jd / scale.view(1, 6)
    mask = ~torch.eye(6, dtype=torch.bool, device=c.device)
    return (Jn[:, mask] ** 2).mean()


def ortho_penalty(hidden):
    """L_ortho: batch-normalized mutual orthogonality of hidden rows."""
    H = hidden / (hidden.norm(dim=1, keepdim=True) + 1e-8)
    G = H @ H.T
    return ((G - torch.eye(G.shape[0], device=G.device)) ** 2).mean()
