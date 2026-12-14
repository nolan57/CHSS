"""M6.0 — DSS-ResNet v2 residual renderer (hook implementation).

Architecture per docs/architecture/DSS_Architecture_v3.0.md §8 (M6.0-01/02/03):

    y_dsp [B,1,N] --CausalConv1D encoder--> h [B,N,C]
                        |
              FiLM blocks (cond = Zbio ⊕ 6D controls,
                           time-resolved at the audio frame rate)
                        |
        4 branch heads (R_periodicity / R_resonance / R_noise / R_timing)
                        |
              Δy = Σ branch_i ;  y_final = y_dsp + α·Δy

A12 (Residual Positivity + Bounded Strength, v4.1): α = α_max·sigmoid(α_raw),
α_max = 0.3 today → α ∈ [0, α_max] BY CONSTRUCTION (bounded, not monitored).
The bound is on the FORM and on the declared ceiling; the ceiling's value is a
component parameter since 2026-12-12 (charter 1.0 §7 item 3 — A12's numeric cap
is no longer a policy hard lock), so raising it is an L4 component decision that
moves this constant, phoneme_component.A12_ALPHA_MAX and the checks together.
This supersedes the earlier softplus α ≥ 0 (Plan §A12, V4.1-02):
the renderer may only ADD a bounded "humanity gap", never re-learn physics.

Band separation strategy (M6.0-02): each branch is trained against a
BAND-LIMITED RESIDUAL TARGET computed OFFLINE with scipy (r_i = bandpass
of y_real − y_dss in branch i's band). This guarantees per-band targets
without any differentiable band filter — a causal FIR/IIR inside the graph
would either delay the residual (mis-aligning it with y_dsp) or be too
wide to separate the low bands. Branch separation is then verified on the
OUTPUT spectrum (in-band energy fraction).

Bands @ 16 kHz (singing-relevant, union covers 0–8 kHz):
    R_timing       0–80 Hz      (micro-timing / slow modulation)
    R_periodicity  80–800 Hz    (f0 region: jitter, period irregularity)
    R_resonance    800–2400 Hz  (formant interaction artifacts)
    R_noise        2400–7800 Hz (aspiration / turbulence)
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

SR = 16000
BANDS = [(0.0, 80.0), (80.0, 800.0), (800.0, 2400.0), (2400.0, 7800.0)]
BRANCH_NAMES = ["R_timing", "R_periodicity", "R_resonance", "R_noise"]
Z_DIM = 32
CONTROL_DIM = 6
COND_DIM = Z_DIM + CONTROL_DIM            # 38

# A12 (v4.1): bounded-strength residual. The bound is the FORM (residual add,
# bounded sigmoid); the ceiling below is a component parameter, not a policy
# lock (charter 1.0 §7 item 3). α = α_max·sigmoid(α_raw).
ALPHA_MAX = 0.3


class CausalConv1d(nn.Module):
    """Strictly causal conv: left-pad only — output[t] sees inputs[<=t]."""

    def __init__(self, cin, cout, kernel_size=3, dilation=1):
        super().__init__()
        self.pad = (kernel_size - 1) * dilation
        self.conv = nn.Conv1d(cin, cout, kernel_size, dilation=dilation)

    def forward(self, x):                      # x: [B, C, T]
        y = F.pad(x, (self.pad, 0))
        return self.conv(y)


class FiLMBlock(nn.Module):
    """Residual causal conv block with time-resolved FiLM modulation
    (Zbio ⊕ controls -> per-sample gamma/beta). Zero-init modulation =
    stable start (AdaLN precedent); influence grows during training."""

    def __init__(self, channels, cond_dim=COND_DIM, kernel_size=3,
                 dilation=1):
        super().__init__()
        self.c1 = CausalConv1d(channels, channels, kernel_size, dilation)
        self.c2 = CausalConv1d(channels, channels, kernel_size, dilation)
        self.film = nn.Linear(cond_dim, 2 * channels)
        nn.init.zeros_(self.film.weight)
        nn.init.zeros_(self.film.bias)

    def forward(self, x, cond):                # x [B,N,C], cond [B,N,Cd]
        y = F.gelu(self.c1(x.transpose(1, 2)).transpose(1, 2))
        gb = self.film(cond)                   # [B,N,2C]
        gamma, beta = gb.chunk(2, dim=-1)
        y = y * (1.0 + gamma) + beta
        y = F.gelu(self.c2(y.transpose(1, 2)).transpose(1, 2))
        return x + y


class ResidualRenderer(nn.Module):
    """DSS-ResNet v2 hook: causal waveform encoder + FiLM conditioning +
    four-path residual decomposition."""

    def __init__(self, channels=48, n_blocks=4, z_dim=Z_DIM,
                 control_dim=CONTROL_DIM, n_branches=4):
        super().__init__()
        self.n_branches = n_branches
        self.in_conv = CausalConv1d(1, channels, kernel_size=7)
        dilations = [1, 2, 4, 8][:n_blocks] + \
            [1] * max(0, n_blocks - 4)
        self.blocks = nn.ModuleList(
            [FiLMBlock(channels, z_dim + control_dim, dilation=d)
             for d in dilations])
        # Branch heads. The R_timing branch (band 0–80 Hz) gets a WIDE
        # kernel: the trunk receptive field (~100 samples ≈ 6 ms) is shorter
        # than one 80 Hz period (12.5 ms), so a small-kernel head cannot
        # synthesize slow-dominated content — 511 taps ≈ 32 ms covers 2.5
        # periods of the band ceiling (M6.0-02 root cause, measured).
        head_kernels = [511] + [7] * (n_branches - 1)
        self.heads = nn.ModuleList(
            [CausalConv1d(channels, 1, kernel_size=k)
             for k in head_kernels])
        # A12 (v4.1): α = α_max·sigmoid(α_raw) ∈ [0, ALPHA_MAX] by construction.
        # The ceiling is a declared component parameter (charter 1.0 §7 item 3).
        # Init α_raw so α ≈ 0.1 (sigmoid ≈ 1/3).
        self.alpha_raw = nn.Parameter(torch.tensor(-0.6931472))  # α ≈ 0.1

    def forward(self, y_dsp, zbio, controls):
        """y_dsp [B,1,N]; zbio [B,N,32]; controls [B,N,6] — both already
        time-resolved to the audio sample rate. Returns dict."""
        B, _, N = y_dsp.shape
        cond = torch.cat([zbio, controls], dim=-1)          # [B,N,38]
        h = self.in_conv(y_dsp).transpose(1, 2)             # [B,N,C]
        for blk in self.blocks:
            h = blk(h, cond)
        branches = [head(h.transpose(1, 2)) for head in self.heads]
        dy = torch.stack(branches, dim=1).sum(dim=1)        # [B,1,N]
        alpha = ALPHA_MAX * torch.sigmoid(self.alpha_raw)   # ∈ [0, 0.3]
        y_final = y_dsp + alpha * dy
        return {"dy": dy, "y_final": y_final, "branches": branches,
                "alpha": alpha}


# ------------------------------------------------------------- losses
def stft_loss(y_hat, y, n_fft=1024, hop=256, eps=1e-5):
    """Log-magnitude L1 STFT loss (single resolution)."""
    def logmag(x):
        Z = torch.stft(x.squeeze(1), n_fft=n_fft, hop_length=hop,
                       win_length=n_fft,
                       window=torch.hann_window(n_fft, device=x.device),
                       return_complex=True)
        return torch.log(Z.abs() + eps)
    return (logmag(y_hat) - logmag(y)).abs().mean()


def band_separation_loss(branches, sr=SR, bands=BANDS, n_fft=1024, hop=256):
    """M6.0-02: out-of-band energy fraction per branch (STFT). Each residual
    path must concentrate its energy in its own band. Needed because the
    band-limited TARGETS are phase-random residuals — waveform L1 can only
    regress them toward the conditional mean (~0) and exerts no spectral
    shaping pressure; this term directly optimizes the decomposition
    semantics (R_bio = Σ band-limited paths). The R_timing branch (narrowest
    band, hardest) is weighted 3×."""
    fr = torch.fft.rfftfreq(n_fft, 1.0 / sr)
    win = None
    tot = 0.0
    w = [3.0] + [1.0] * (len(branches) - 1)
    for i, br in enumerate(branches):
        if win is None:
            win = torch.hann_window(n_fft, device=br.device)
        Z = torch.stft(br.squeeze(1), n_fft=n_fft, hop_length=hop,
                       win_length=n_fft, window=win, return_complex=True)
        mag = Z.abs() + 1e-8
        lo, hi = bands[i]
        m = (fr >= lo) & (fr <= hi)
        tot = tot + w[i] * (1.0 - mag[:, m, :].sum() / mag.sum())
    return tot / sum(w)


def band_targets(residual_np, sr=SR, bands=BANDS):
    """OFFLINE (numpy/scipy) band-limited residual targets — constants in
    the training graph, so no differentiable band filter is needed.
    residual_np: [N] float. Returns [n_branches, N] array."""
    from scipy.signal import butter, sosfiltfilt
    out = np.zeros((len(bands), len(residual_np)), dtype=np.float32)
    nyq = sr / 2.0
    for i, (lo, hi) in enumerate(bands):
        lo_n = max(lo / nyq, 1e-4)
        hi_n = min(hi / nyq, 0.9999)
        if lo <= 0.0:
            sos = butter(4, hi_n, btype="low", output="sos")
        else:
            sos = butter(4, [lo_n, hi_n], btype="band", output="sos")
        out[i] = sosfiltfilt(sos, residual_np).astype(np.float32)
    return out
