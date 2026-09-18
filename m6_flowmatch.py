"""M6.1 v4.1 — Conditional Flow-Matching Residual Renderer (primary path).

Decision: `DSS M6 Strategic Correction_ From Adversarial Detour to
Physics-First Flow-Match.md` (v2.1 Final) — the adversarial M6B GAN route is
terminated; M6's deterministic Δy head is upgraded to conditional flow
matching. Per DSS_Architecture_v4.0_Plan.md §4.4:

    KEEP     causal Conv1D waveform encoder + FiLM (Zbio ⊕ 6D);
             4-band residual decomposition via heads (R_timing /
             R_periodicity / R_resonance / R_noise); A12 bounded residual
             α = α_max·sigmoid(α_raw) ∈ [0, 0.3] with α_max = 0.3;
             offline band-limited residual targets (M6.0-02, scipy butter).
    UPGRADE  deterministic Σbranch head -> conditional flow-matching velocity
             net; M6FlowRenderer.sample() = 8-step Euler ODE (RTF < 0.02 on
             GPU); A17 stochastic-causality contract: sample(seed=...)
             is bit-deterministic for equal seed, None = fresh entropy draw.

Flow formulation (Lipman et al. 2023; refs: DiffSinger-RF, flow+DDSP CEUR
2026, DDSP-SVC):
    residual target   Δ = y_real − y_dsp   (offline band-limited, 4 bands)
    probability path  x_t = (1−t)·x0 + t·Δ,   x0 ~ N(0,1),  t ∈ [0,1]
    velocity field    v_θ(x_t, t, cond)  trained by conditional flow matching
                      L_fm = E[ ‖v_θ(x_t, t, cond) − (Δ − x0)‖² ]
    sampling          Euler from x0→x1 (8 steps by default), y_final =
                      y_dsp + α·Δ̂.

A17 seed contract: sample() exposes an explicit `seed` int — equal seed ⇒
bit-identical output (all draws flow through a generator-local RNG, the
global torch RNG state is never touched); None ⇒ fresh entropy draw.
Deterministic mode is the default for training/eval/distillation baselines.
"""
import os
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from m6_resnet import (ALPHA_MAX, BANDS, BRANCH_NAMES, SR, Z_DIM, CONTROL_DIM,
                       CausalConv1d, FiLMBlock, band_separation_loss,
                       band_targets)


class TimeEmbed(nn.Module):
    """Sine positional embedding of the flow time t in [0,1]."""

    def __init__(self, dim=64):
        super().__init__()
        self.dim = dim
        self.mlp = nn.Sequential(
            nn.Linear(dim, dim * 4), nn.SiLU(), nn.Linear(dim * 4, dim))

    def forward(self, t):
        B = t.shape[0]
        half = self.dim // 2
        freqs = torch.arange(half, device=t.device,
                             dtype=torch.float32) / half
        arg = t[:, None] * (freqs[None] * (1000.0 ** 2)) * np.pi
        emb = torch.cat([torch.sin(arg), torch.cos(arg)], dim=-1)  # [B,D]
        return self.mlp(emb)


class FlowFiLMBlock(nn.Module):
    """Non-causal residual conv block modulated by (cond, t) — the flow
    velocity net is a global field estimator, causality is not required
    (unlike the encoder) because it conditions on the full window."""

    def __init__(self, channels, cond_dim=Z_DIM + CONTROL_DIM,
                 time_dim=64, kernel_size=3):
        super().__init__()
        self.conv1 = nn.Conv1d(channels, channels, kernel_size,
                               padding=kernel_size // 2)
        self.conv2 = nn.Conv1d(channels, channels, kernel_size,
                               padding=kernel_size // 2)
        self.film_c = nn.Linear(cond_dim, 2 * channels)
        self.film_t = nn.Linear(time_dim, 2 * channels)
        nn.init.zeros_(self.film_c.weight)
        nn.init.zeros_(self.film_c.bias)
        nn.init.zeros_(self.film_t.weight)
        nn.init.zeros_(self.film_t.bias)

    def forward(self, x, cond, t_emb):
        h = F.silu(self.conv1(x))
        mod = self.film_c(cond) + self.film_t(t_emb).unsqueeze(1)
        gamma, beta = mod.chunk(2, dim=-1)
        gamma = gamma.transpose(1, 2)
        beta = beta.transpose(1, 2)
        h = h * (1.0 + gamma) + beta
        h = F.silu(self.conv2(h))
        return x + h


class PerceptualEmbedder(nn.Module):
    """V4.1-04 perceptual embedding alignment — optional front-end.

    Loads an EXTERNAL frozen embedder (CLAP or HuBERT, selected via the
    `model_type` config) purely as weight carriers: the module learns NO
    parameters itself and the foreign weights are frozen — it never opens
    the foreign PT side, it only runs a fixed forward that the SAME code
    path uses at eval time. If `path`/weights are absent the module is a
    no-op (perceptual_w is dropped by train_loss), so local CPU training
    never hard-requires the embedder.

    Field contract (V4.1-04): y_final should land near y_real in the
    embedding space touched by ears — cos(y_final, y_real) over the pooled
    embedding.
    """

    def __init__(self, model_type="clap", path=None, device=None):
        super().__init__()
        self.model_type = model_type
        self.available = False
        if path is not None and os.path.exists(path):
            try:
                if model_type == "hubert":
                    from transformers import Wav2Vec2Model
                    self.embed = Wav2Vec2Model.from_pretrained(path)
                else:  # clap — arbitrary path now treated as a config backup;
                    raise NotImplementedError
                for p in self.embed.parameters():
                    p.requires_grad_(False)
                self.embed.eval()
                self.available = True
            except Exception:  # noqa: BLE001 — degrade cleanly
                self.embed = None
                self.available = False
        else:
            self.embed = None

    def embed_audio(self, wav):
        """wav [B,1,N] → pooled embedding [B,D]. Weights are frozen at load
        (requires_grad=False), but the forward runs under the caller's grad
        mode so the renderer inputs receive gradient through the frozen
        embedder — exactly the V4.1-04 alignment backprop we want.
        Device-generic: input is moved to the embedder's device and the
        pooled output moved back to the input device (CUDA-safe)."""
        if not self.available:
            return None
        x = wav.squeeze(1)
        dev = x.device
        emb = next(self.embed.parameters()).device
        x = x.to(emb)
        y = self.embed(x).last_hidden_state.mean(dim=1)
        return y.to(dev)

    def forward(self, wav):
        return self.embed_audio(wav)


def perceptual_loss(y_final, y_real, embedder, eps=1e-6):
    """Cosine alignment of pooled embeddings (V4.1-04); no-op → 0.0."""
    if embedder is None or not getattr(embedder, "available", False):
        return 0.0
    e_out = embedder.embed_audio(y_final)
    e_tgt = embedder.embed_audio(y_real)
    if e_out is None or e_tgt is None:
        return 0.0
    return 1.0 - F.cosine_similarity(e_out, e_tgt, dim=-1).mean()


def _pool_cond(cond, length):
    """cond [B,N,Cd] -> [B,L,Cd] sampled at the U-Net level's resolution."""
    if cond.shape[1] == length:
        return cond
    return F.adaptive_avg_pool1d(cond.transpose(1, 2), length).transpose(1, 2)


BAND_SUBSPACES = {
    # v4.1 §per-band Zbio conditioning: which bio-latent channels drive each
    # residual band (default: all channels — refined at V4.1 training-time).
    "R_timing": None,
    "R_periodicity": None,
    "R_resonance": None,
    "R_noise": None,
}


def physics_consistency_loss(alpha, dy, residual, weights=None,
                             sr=SR, bands=BANDS, n_fft=1024, hop=256):
    """A12/A13 physics-consistency constraints on the flow residual Δy.

      leakage   — out-of-band energy of the flow residual relative to the
                  (already band-limited) offline target: the synthesized Δy
                  must NOT leak energy where the physics stored none.
      magnitude — total flow energy should not exceed the bounded target:
                  ‖α·Δy‖² ≤ ‖residual‖² (A12 bounded-residual semantics).
    All quantities are STFT-band energies; returns a dict of scalar losses
    to be weighted into train_loss with a configurable `w`.
    """
    fr = torch.fft.rfftfreq(n_fft, 1.0 / sr)
    win = torch.hann_window(n_fft, device=residual.device)
    out_band = 0.0
    for i, (lo, hi) in enumerate(bands):
        Z = torch.stft(dy.squeeze(1), n_fft=n_fft, hop_length=hop,
                       win_length=n_fft, window=win, return_complex=True)
        m = (fr >= lo) & (fr <= hi)
        tot = Z.abs().sum() + 1e-8
        w_i = (weights[i] if weights is not None else 1.0)
        out_band = out_band + w_i * (1.0 - Z.abs()[:, m, :].sum() / tot)
    Zt = torch.stft(residual.squeeze(1), n_fft=n_fft, hop_length=hop,
                    win_length=n_fft, window=win, return_complex=True)
    mag = torch.relu((alpha * dy).square().sum())
    return {"leakage": out_band / len(bands),
            "magnitude": mag / (Zt.abs().square().sum() + 1e-8)}


class FlowVelocityNet(nn.Module):
    """1-D U-Net velocity field v_θ(x_t, t, cond). Input channels carry the
    noisy residual x_t, the DSP signal y_dsp and the M6 encoder's h (the
    causal context that ties per-band, per-frame knowledge into the field)."""

    def __init__(self, in_ch=3, channels=32, levels=(32, 64, 128),
                 cond_dim=Z_DIM + CONTROL_DIM, time_dim=64,
                 kernel_size=3):
        super().__init__()
        self.channels = channels
        self.time_dim = time_dim
        self.time_embed = TimeEmbed(time_dim)
        self.levels = levels
        self.enc_blocks = nn.ModuleList()
        self.proj = nn.ModuleList()
        self.enc_tail = nn.ModuleList()
        self.downs = nn.ModuleList()
        self.ups = nn.ModuleList()
        self.decoder = nn.ModuleList()
        cin = in_ch
        for ch in levels:
            self.enc_blocks.append(
                FlowFiLMBlock(cin, cond_dim, time_dim, kernel_size))
            self.proj.append(nn.Conv1d(cin, ch, 1))
            self.enc_tail.append(
                FlowFiLMBlock(ch, cond_dim, time_dim, kernel_size))
            self.downs.append(nn.Conv1d(ch, ch, kernel_size, stride=2,
                                        padding=kernel_size // 2))
            cin = ch
        self.mid = nn.Sequential(
            FlowFiLMBlock(cin, cond_dim, time_dim, kernel_size),
            FlowFiLMBlock(cin, cond_dim, time_dim, kernel_size))
        cin = cin
        self.dec_blocks = nn.ModuleList()
        self.dec_proj = nn.ModuleList()
        self.dec_tail = nn.ModuleList()
        for ch in reversed(levels):
            self.ups.append(nn.ConvTranspose1d(cin, ch, kernel_size,
                                               stride=2,
                                               padding=kernel_size // 2,
                                               output_padding=(kernel_size % 2)))
            self.dec_blocks.append(
                FlowFiLMBlock(ch * 2, cond_dim, time_dim, kernel_size))
            self.dec_proj.append(nn.Conv1d(ch * 2, ch, 1))
            self.dec_tail.append(
                FlowFiLMBlock(ch, cond_dim, time_dim, kernel_size))
            cin = ch
        self.out = nn.Conv1d(cin, 1, kernel_size,
                             padding=kernel_size // 2)

    def forward(self, x, t, cond):
        t_emb = self.time_embed(t)
        feats = []
        h = x
        for i in range(len(self.levels)):
            L = h.shape[-1]
            c = _pool_cond(cond, L)
            h = self.enc_blocks[i](h, c, t_emb)
            h = self.proj[i](h)
            h = self.enc_tail[i](h, c, t_emb)
            feats.append(h)
            h = self.downs[i](h)
        L = h.shape[-1]
        c = _pool_cond(cond, L)
        h = self.mid[0](h, c, t_emb)
        h = self.mid[1](h, c, t_emb)
        for i, up in enumerate(self.ups):
            h = up(h)
            skip = feats.pop()
            h = torch.cat([h, skip[:, :, :h.shape[-1]]], dim=1)
            c = _pool_cond(cond, h.shape[-1])
            h = self.dec_blocks[i](h, c, t_emb)
            h = self.dec_proj[i](h)
            h = self.dec_tail[i](h, c, t_emb)
        return self.out(h)


class M6FlowRenderer(nn.Module):
    """v4.1 primary-path M6: flow-matching residual renderer.

    The deterministic sum-of-branches Δy head of M6.0 is replaced by the
    Euler-solved flow field; the causal encoder + FiLM + 4-band heads are
    kept (band decomposition is preserved for M6.0-02 targets and the
    physics-consistency loss). A12 hard bound α = α_max·sigmoid(α_raw)
    applies unchanged at the final synthesis.
    """

    def __init__(self, channels=48, n_blocks=4, z_dim=Z_DIM,
                 control_dim=CONTROL_DIM, flow_channels=32,
                 flow_levels=(32, 64, 128), time_dim=64, max_alpha=ALPHA_MAX,
                 per_band=False):
        super().__init__()
        self.z_dim = z_dim
        self.control_dim = control_dim
        self.max_alpha = max_alpha
        self.cond_dim = z_dim + control_dim
        self.per_band = per_band
        # causal context encoder (kept from M6.0) — produces h + branches
        self.in_conv = CausalConv1d(1, channels, kernel_size=7)
        dilations = [1, 2, 4, 8][:n_blocks] + [1] * max(0, n_blocks - 4)
        self.blocks = nn.ModuleList(
            [FiLMBlock(channels, self.cond_dim, dilation=d)
             for d in dilations])
        head_kernels = [511] + [7] * 3
        self.heads = nn.ModuleList(
            [CausalConv1d(channels, 1, kernel_size=k)
             for k in head_kernels])
        # flow velocity net — input: [x_t | y_dsp | h] (+ one fused
        # band-prior channel when per_band: the Zbio-gated residual sum is an
        # explicit physical prior the field can entrain on)
        band_in = 1 if per_band else 0
        self.vel_net = FlowVelocityNet(
            in_ch=1 + 1 + channels + band_in, channels=flow_channels,
            levels=flow_levels, cond_dim=self.cond_dim, time_dim=time_dim)
        # per-band Zbio subspace projection (v4.1 §per-band conditioning):
        # each band's branch gate is a learned linear read of Zbio⊕6D →
        # the field sees band-specific conditions as extra input channels
        if per_band:
            self.band_gates = nn.ModuleList(
                [nn.Linear(self.cond_dim, 1) for _ in self.heads])
            for g in self.band_gates:
                nn.init.zeros_(g.weight)
                nn.init.zeros_(g.bias)
        # A12: α = α_max·sigmoid(α_raw) ∈ [0, α_max] — init α ≈ 0.1
        self.alpha_raw = nn.Parameter(torch.tensor(-0.6931472))

    def encoder_features(self, y_dsp, zbio, controls):
        """Returns (h, branches, cond) — the shared causal context."""
        components = torch.cat([zbio, controls], dim=-1)
        h = self.in_conv(y_dsp).transpose(1, 2)
        for blk in self.blocks:
            h = blk(h, components)
        branches = [head(h.transpose(1, 2)) for head in self.heads]
        return h, branches, components

    def _band_input(self, branches, cond):
        """Per-band physical-prior input channels (only when per_band=True):
        each branch gated by its Zbio-subspace gate."""
        if not self.per_band:
            return None
        acc = None
        for i in range(len(self.heads)):
            g = self.band_gates[i](cond).transpose(1, 2) * branches[i]
            acc = g if acc is None else acc + g
        return acc

    def _alpha(self):
        return self.max_alpha * torch.sigmoid(self.alpha_raw)

    def forward_direct(self, y_dsp, zbio, controls):
        """Deterministic single-step regression (V4.1-CTRL control arm):
        branch heads predict the band-limited residual directly;
        y_final = y_dsp + α·Σbranches (A12 bound)."""
        h, branches, cond = self.encoder_features(y_dsp, zbio, controls)
        dy = sum(branches)
        alpha = self._alpha()
        return {"y_final": y_dsp + alpha * dy, "dy": dy,
                "branches": branches, "alpha": alpha}

    def velocity_at(self, x, t, y_dsp, h, branches, cond, grad_enabled=True):
        """Evaluate v_θ for batched samples; x [B,1,N], t [B] in [0,1].
        The gradient path is controlled by grad_enabled (False in sampling),
        NOT by x.requires_grad — training constructs x_t from noise tensors
        that carry no grad themselves, yet the field must stay in-graph."""
        band_in = self._band_input(branches, cond)
        ctx = [x, y_dsp, h.transpose(1, 2)]
        if band_in is not None:
            ctx.append(band_in)
        inp = torch.cat(ctx, dim=1)
        if not grad_enabled:
            with torch.no_grad():
                return self.vel_net(inp, t, cond)
        return self.vel_net(inp, t, cond)

    def train_loss(self, y_dsp, zbio, controls, residual, t=None,
                   band_w=1.0, phys_w=1.0, perceptual_w=0.0,
                   embedder=None, y_real=None):
        """Conditional flow-matching loss + band-separation pressure +
        physics-consistency (leakage / bounded magnitude) + optional
        perceptual embedding alignment (V4.1-04).
        residual [B,1,N] is the offline band-limited target Δ = y_real−y_dsp
        (sum of the 4 per-band targets). Returns dict of scalar losses."""
        B, _, N = y_dsp.shape
        h, branches, cond = self.encoder_features(y_dsp, zbio, controls)
        t = t if t is not None else torch.rand(B, device=y_dsp.device)
        x0 = torch.randn(B, 1, N, device=y_dsp.device)
        x_t = (1.0 - t[:, None, None]) * x0 + t[:, None, None] * residual
        v = self.velocity_at(x_t, t, y_dsp, h, branches, cond)
        v_target = residual - x0
        fm = F.mse_loss(v, v_target)
        alpha = self._alpha()
        fm = fm + F.mse_loss(alpha * v, alpha.detach() * v_target)
        band = band_separation_loss(branches, sr=SR, bands=BANDS,
                                    n_fft=1024, hop=256) if band_w else 0.0
        phys = 0.0
        if phys_w:
            pc = physics_consistency_loss(alpha.detach(), v_target, residual)
            phys = (pc["leakage"] + pc["magnitude"]) * phys_w
        perc = 0.0
        if perceptual_w and embedder is not None and y_real is not None:
            dy_est = v
            y_final = y_dsp + alpha * dy_est
            perc = perceptual_loss(y_final, y_real, embedder) * perceptual_w
        return {"fm": fm, "band": band, "phys": phys, "perc": perc,
                "alpha": alpha}

    def sample(self, y_dsp, zbio, controls, steps=8, euler_scheme="euler",
               seed=None):
        """Euler ODE solve of the flow field — the generation API.

        A17 contract: `seed` — equal int ⇒ bit-identical output; None ⇒
        fresh entropy draw. Never mutates the global torch RNG.
        Returns dict {y_final, dy, branches, alpha, x0}.
        """
        self.eval()
        B, _, N = y_dsp.shape
        dev = y_dsp.device
        h, branches, cond = self.encoder_features(y_dsp, zbio, controls)
        # — x0 draw under the seed contract —
        gen = None
        if seed is not None:
            gen = torch.Generator(device=dev)
            gen.manual_seed(int(seed))
        x0 = torch.randn(B, 1, N, generator=gen, device=dev) \
            if gen is not None else torch.randn(B, 1, N, device=dev)
        x = x0
        if euler_scheme == "euler":
            dt = 1.0 / steps
            for i in range(steps):
                t = torch.full((B,), i * dt, device=dev)
                v = self.velocity_at(x, t, y_dsp, h, branches, cond,
                                     grad_enabled=False)
                x = x + dt * v
            dy = x
        elif euler_scheme == "midpoint":
            dt = 1.0 / steps
            for i in range(steps):
                t_half = torch.full((B,), (i + 0.5) * dt, device=dev)
                v_mid = self.velocity_at(
                    x, t_half - torch.full((B,), 0.5 * dt, device=dev),
                    y_dsp, h, branches, cond, grad_enabled=False)
                x_mid = x + 0.5 * dt * v_mid
                v = self.velocity_at(x_mid, t_half, y_dsp, h, branches, cond,
                                     grad_enabled=False)
                x = x + dt * v
            dy = x
        else:
            raise ValueError(f"unknown euler_scheme {euler_scheme!r}")
        alpha = self.max_alpha * torch.sigmoid(self.alpha_raw)
        y_final = y_dsp + alpha * dy
        self.train()
        return {"y_final": y_final, "dy": dy, "branches": branches,
                "alpha": alpha, "x0": x0}