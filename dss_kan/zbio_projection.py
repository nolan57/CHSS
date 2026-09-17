"""dss_kan.zbio_projection: V4.2-A3 geometry+respiration -> Zbio projection.

Maps inverted geometry (19-node coarse CSA) + respiration (u, p) into the
frozen 32-D Zbio latent under an A_bio-style causal mask:

    - glottal slice   ( 0:8)  : tract geometry (larynx/closure config subset)
    - airflow slice   ( 8:16) : respiration channels u, p
    - resonance slice (16:24) : tract geometry (posture)
    - expression slice(24:32) : FORBIDDEN from every bio channel

The projector is the CGA pattern: a *soft* per-group input mask (allowed 0.9 /
forbidden 0.1 init, learnable) + per-group causal temporal encoders (TCN+GRU,
strictly causal like the frozen VAE), trained with

    L = MSE(z_proj, z_ref) on the allowed slices                (L_aux, group-wise)
      + lj_w * ||(1 - M) . J||^2  (masked-Jacobian penalty)     (L_causal)

where z_ref = frozen Zbio encoder mu at FIXED style/speaker conditioning on
the corpus control trajectories (deterministic supervision target), and J is
the per-frame Jacobian dz_channel / dx_bio. The expression slice receives NO
supervision and stays near 0 unless L_causal fails.

Intervention contract (gate): scale Z_resonance x1.10 -> Head-B posture shifts
directionally, Head-A f0 (boundary dim, structurally Z-free) unchanged, and the
forbidden-sensitivity fraction stays <= 0.06%.

Evidence: PROXY (FDTD-validated geometry family), ladder L1, G1 only -- the
projected Zbio inherits the frozen VAE's semantics but is NOT a human fidelity
claim (G2).
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from bio_latent.bio_vae import Z_DIM, Z_GROUP_DIM, Z_GROUPS, BioLatentVAE

GEO_N = 19                 # 19-node coarse CSA channels
RESP_N = 2                 # u, p channels
CHAN_N = GEO_N + RESP_N    # 21
GEO_SLICE = slice(0, GEO_N)
RESP_SLICE = slice(GEO_N, CHAN_N)

# group index -> Z group (mirrors freeze manifest Z_GROUPS order)
G_GLOTTAL, G_AIRFLOW, G_RESONANCE, G_EXPRESSION = 0, 1, 2, 3
Z_SLICE = {
    "glottal": slice(0, Z_GROUP_DIM),
    "airflow": slice(Z_GROUP_DIM, 2 * Z_GROUP_DIM),
    "resonance": slice(2 * Z_GROUP_DIM, 3 * Z_GROUP_DIM),
    "expression": slice(3 * Z_GROUP_DIM, Z_DIM),
}
SUPERVISED_SLICES = ("glottal", "airflow", "resonance")

# Structural allowed set [group, chan]: which bio channels may drive each Z
# group (geometry -> posture/glottal; respiration -> airflow; expression none).
ALLOWED_GROUP = {
    G_GLOTTAL: {*range(GEO_N)},
    G_AIRFLOW: {GEO_N, GEO_N + 1},
    G_RESONANCE: {*range(GEO_N)},
    G_EXPRESSION: set(),
}


def group_soft_mask() -> torch.Tensor:
    """[4, CHAN_N] soft causal mask (logits): allowed 0.9 / forbidden 0.1."""
    M = torch.full((4, CHAN_N), 0.1)
    for g, chans in ALLOWED_GROUP.items():
        for c in chans:
            M[g, c] = 0.9
    return torch.logit(M.clamp(0.02, 0.98))


class CausalTCN(nn.Module):
    """Strictly causal 1-D conv block (left-pad only, output[t] reads <=t)."""

    def __init__(self, channels, kernel_size=3, dilation=1):
        super().__init__()
        self.pad = (kernel_size - 1) * dilation
        self.conv = nn.Conv1d(channels, channels, kernel_size, dilation=dilation)

    def forward(self, x):                       # x [B, T, C]
        y = x.transpose(1, 2)
        y = F.pad(y, (self.pad, 0))
        y = self.conv(y)
        return y.transpose(1, 2)


class ProjectorGroup(nn.Module):
    """Per-group causal encoder (lightweight GroupEncoder, no conditioning)."""

    def __init__(self, chan, hidden=24):
        super().__init__()
        self.in_proj = nn.Linear(chan, hidden)
        self.tcn1 = CausalTCN(hidden, dilation=1)
        self.gru = nn.GRU(hidden, hidden, batch_first=True)
        self.tcn2 = CausalTCN(hidden, dilation=4)
        self.out = nn.Linear(hidden, Z_GROUP_DIM)

    def forward(self, x):
        h = F.gelu(self.in_proj(x))
        h = F.gelu(self.tcn1(h))
        h, _ = self.gru(h)
        h = F.gelu(self.tcn2(h))
        return self.out(h)


class ZbioProjector(nn.Module):
    """Geometry+respiration -> 32-D Zbio for the causally allowed groups.

    forward(x): x [B, T, CHAN_N] (raw area m^2, u m/s, p kPa) -> z [B, T, 32].
    the learnable soft mask trains the routing; inference uses the
    structural mask H (CGA hard routing, forbidden sensitivity structurally zero).
    """

    def __init__(self, hidden=24):
        super().__init__()
        self.register_buffer("in_center", torch.zeros(CHAN_N))
        self.register_buffer("in_scale", torch.ones(CHAN_N))
        self.a_soft = nn.Parameter(group_soft_mask())
        self.register_buffer("H", self._hard_mask())   # CGA hard routing
        self.encoders = nn.ModuleList(
            [ProjectorGroup(CHAN_N, hidden=hidden) for _ in range(4)])
        torch.manual_seed(0)
        for e in self.encoders:
            nn.init.xavier_uniform_(e.in_proj.weight, gain=0.5)
            nn.init.xavier_uniform_(e.out.weight, gain=0.5)
        torch.manual_seed(0)

    @staticmethod
    def _hard_mask() -> torch.Tensor:
        """[4, CHAN_N] structural routing used at inference (M5 CGA pattern)."""
        H = torch.zeros(4, CHAN_N)
        for g, chans in ALLOWED_GROUP.items():
            for c in chans:
                H[g, c] = 1.0
        return H

    def fit_normalization(self, x):
        """x: [S, CHAN_N] (S = all train frames). Sets in_center/in_scale."""
        with torch.no_grad():
            mu = x.mean(dim=0)
            sd = x.std(dim=0).clamp(min=1e-6)
        self.in_center.copy_(mu)
        self.in_scale.copy_(sd)

    def forward(self, x, hard=False):
        """x: [B, T, CHAN_N] -> z [B, T, 32].

        ``hard=True`` routes with the structural mask H (forbidden channels
        strictly zeroed); ``hard=False`` (training) uses the learnable soft
        mask, +10%<0 the masked-Jacobian penalty can act on."""
        xn = (x - self.in_center) / self.in_scale          # [B, T, CHAN_N]
        m = self.H if hard else torch.sigmoid(self.a_soft)
        zg = [self.encoders[g](xn * m[g]) for g in range(4)]
        return torch.cat(zg, dim=-1)


def build_projection_inputs(corpus, slc):
    """[S, CHAN_N] raw features = [log10(area19), u, p] on slice slc."""
    a = np.log10(np.clip(corpus["area19"][slc], 1e-6, None))     # [S,T,19]
    u = corpus["u"][slc][..., None]
    p = corpus["p"][slc][..., None]
    return np.concatenate([a, u, p], axis=-1)                     # [S,T,21]


def zbio_ref_codes(vae, controls, style=0, speaker=0):
    """Frozen encoder mu at FIXED conditioning -> [B, T, 32], detached, eval."""
    vae.eval()
    ctl = torch.as_tensor(controls, dtype=torch.float32)
    cond, _ = vae.condition(
        style=torch.full((ctl.shape[0],), style, dtype=torch.long),
        speaker=torch.full((ctl.shape[0],), speaker, dtype=torch.long))
    with torch.no_grad():
        mu, _ = vae.encode(ctl, cond)
    return mu


def zbio_jacobian(x, z, allow_grad=True):
    """Per-frame Jacobian J [S, Z_DIM, CHAN_N] = dz_out/dx_bio.

    x: [S, CHAN_N] requires-grad frames; z: [S, 32] computed from x.
    One VJP per output dim (32) -- memory-light, mirrors dss_adapter_causal.
    """
    rows = []
    for i in range(z.shape[-1]):
        go = torch.zeros_like(z)
        go[:, i] = 1.0
        g = torch.autograd.grad(z, x, grad_outputs=go, create_graph=allow_grad,
                                retain_graph=True)[0]
        rows.append(g)
    return torch.stack(rows, dim=1)            # [S, 32, CHAN_N]


def forbidden_mask(group_logits_sigmoid):
    """Detached hard allowed-structure [32, CHAN_N], allowed == 1."""
    h = torch.zeros(Z_DIM, CHAN_N)
    for g, chans in ALLOWED_GROUP.items():
        for c in chans:
            h[g * Z_GROUP_DIM:(g + 1) * Z_GROUP_DIM, c] = 1.0
    return h  # 1 = allowed, 0 = forbidden


def fit_zbio_projector(corpus, vae, steps=1500, seed=7, batch=8, lr=3e-3,
                       hidden=24, lj_w=5.0, select_frames=16):
    """Train a ZbioProjector per frozen VAE target; returns (proj, stats)."""
    tr = corpus["train"]
    X = build_projection_inputs(corpus, tr)                     # [S,T,21]
    z_ref = zbio_ref_codes(vae, corpus["traj"][tr])             # [S,T,32]
    S, T, _ = X.shape
    torch.manual_seed(seed)
    proj = ZbioProjector(hidden=hidden)
    proj.fit_normalization(torch.as_tensor(
        X.reshape(-1, CHAN_N), dtype=torch.float32))
    opt = torch.optim.Adam(proj.parameters(), lr=lr)
    x_all = torch.as_tensor(X, dtype=torch.float32)
    z_all = z_ref.reshape(S, T, Z_DIM)
    n_sup = len(SUPERVISED_SLICES)
    mask = forbidden_mask(None)
    rng = np.random.RandomState(seed)
    loss_hist = []
    proj.train()
    for step in range(steps):
        seqs = rng.choice(S, size=batch, replace=True)
        xb = x_all[seqs]                                        # [B,T,21]
        zb = z_all[seqs]
        z = proj(xb)
        mse = 0.0
        for name in SUPERVISED_SLICES:
            sl = Z_SLICE[name]
            mse = mse + F.mse_loss(z[..., sl], zb[..., sl]) / n_sup
        # L_causal: masked Jacobian on a few sampled frames.
        fr = rng.choice(batch * T, size=select_frames, replace=False)
        xf = xb.reshape(-1, CHAN_N)[fr].clone().requires_grad_(True)
        zf = proj(xf.unsqueeze(1)).reshape(select_frames, Z_DIM)
        J = zbio_jacobian(xf, zf)
        lb = ((1.0 - mask) * J ** 2).mean()
        loss = mse + lj_w * lb
        opt.zero_grad()
        loss.backward()
        opt.step()
        loss_hist.append(float(loss.item()))
        if step % 500 == 0:
            print(f"    proj step {step} loss {loss.item():.4f} "
                  f"mse {mse.item():.4f} lj {lb.item():.6f}")
    proj.eval()
    return proj, {"loss_hist": loss_hist, "mse_final": float(mse.item()),
                  "lj_final": float(lb.item()), "seed": seed, "steps": steps}


def intervene_resonance(z, factor=1.10):
    """z [B, T, 32]; scales ONLY the resonance slice (all 8 dims)."""
    return BioLatentVAE.intervene_group(z, G_RESONANCE, factor)


def decode_with_z(vae, controls, z, style=0, speaker=0):
    """Frozen decoder over an intervened/full z code (mu mode) -> dict."""
    vae.eval()
    ctl = torch.as_tensor(controls, dtype=torch.float32)
    zz = z.clone() if isinstance(z, torch.Tensor) else torch.as_tensor(z)
    with torch.no_grad():
        out = vae.forward(ctl, style=torch.full((ctl.shape[0],), style,
                                               dtype=torch.long),
                          speaker=torch.full((ctl.shape[0],), speaker,
                                              dtype=torch.long),
                          z_override=zz)
    return out


def cents(a, b):
    """Pitch shift in cents between two f0 arrays (log-ratio)."""
    return 1200.0 * torch.log2((a + 1e-12) / (b + 1e-12))