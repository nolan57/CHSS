"""V4.2-C1 — Joint compute graph: L1(frozen) -> L2(M5) -> L3(waveguide, frozen) -> L4(flow-M6).

WBS V4.2-C1: "Joint compute graph: L1(frozen) -> L2(M5 encoder + decoders)
-> L3(waveguide/DSP, frozen) -> flow-M6; verify gradient flow end-to-end incl.
through residual connection. Gate: gradient norms finite for every module;
residual connection backprops to M5."

Wiring (Plan §4.1-4.4, WBS §V4.2-C1):

    L1  Causal Controller (frozen)      -> 6D control trajectory [B,T,6]
    L2  Bio-Latent-VAE (M5)             -> Zbio [B,T,32] + refined_dsp [B,T,6]
                                           + bio_aux [B,T,4]   (trainable)
    L3  DSS physics renderer (frozen)   -> DirectControlMap(refined_dsp) areas
                                           -> v6 LF glottal source (frozen)
                                           -> Kelly-Lochbaum waveguide
                                           -> 16 kHz y_dsp [B,1,N]
    L4  Conditional flow-M6             -> alpha * v_theta(x_t, t, y_dsp, zbio, 6D)
                                           y_final = y_dsp + alpha * v   (A12)

The residual connection is the composition `y_final = y_dsp + alpha * v`.
Gradient attribution:
  * M5 Head A / decoder reaches the loss ONLY through the residual connection
    (its `refined_dsp` feeds L3 -> y_dsp -> the additive term). Detaching y_dsp
    therefore severs every decoder gradient — the structural isolation the C1
    gate asserts.
  * M5 encoder reaches the loss through BOTH the residual connection
    (y_dsp trajectory) and the Zbio conditioning of the flow field.

Frozen modules (L1 control buffer, L3 glottal + geometry + waveguide) carry no
trainable parameters; the gate asserts they never accumulate gradients.
"""
import os
import sys

import torch
import torch.nn as nn
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from bio_latent.bio_vae import BioLatentVAE, Z_DIM            # noqa: E402
from tract.direct_control import DirectControlMap             # noqa: E402
from tract.waveguide import TractWaveguide                    # noqa: E402
from tract.source_interface import (                          # noqa: E402
    ENGINE_RATE, GLOTTAL_FLOW_GAIN, lf_to_lattice, resample_linear)
from differentiable.diff_glottal import DifferentiableGlottalModel  # noqa: E402
from m6_flowmatch import M6FlowRenderer                       # noqa: E402
from m6_resnet import band_separation_loss, BANDS, SR         # noqa: E402

FRAME_RATE = 100            # 6D control / Zbio frame rate (Hz), M5 contract
CONTROL_DIM = 6
FLOW_LEVELS = (32, 64, 128)
DURATION_S = 0.032          # source/render window (512 samples @ 16 kHz)
N_SAMPLES = 512             # 16 kHz window fed to flow-M6 (2**3 * 64)


def smooth_controls(n_frames=64, seed=0):
    """Frozen 6D control trajectory [1, T, 6] (L1 stand-in, no grad).

    Deterministic, smooth (moving-average of white noise) and inside the engine
    control ranges so the frozen L3 render is well-posed."""
    g = torch.Generator().manual_seed(seed)
    raw = torch.rand(1, CONTROL_DIM, n_frames, generator=g)
    win = torch.ones(CONTROL_DIM, 1, 9) / 9.0
    sm = F.conv1d(raw, win, padding=4, groups=CONTROL_DIM)[0]   # [6, T]
    ctl = torch.zeros(1, n_frames, CONTROL_DIM)
    ctl[0, :, 0] = 160.0 + 240.0 * sm[0]                     # f0 Hz
    ctl[0, :, 1:] = sm[1:].transpose(0, 1)                   # tension..attack
    return ctl


def _upsample_traj(x, n):
    """[B, T, C] -> [B, n, C] linear resample (steady-state conditioning)."""
    return F.interpolate(x.transpose(1, 2), size=n, mode="linear",
                         align_corners=False).transpose(1, 2)


class JointGraphV42(nn.Module):
    """L1(frozen) -> L2(M5) -> L3(waveguide, frozen) -> L4(flow-M6)."""

    def __init__(self, n_frames=64, n_samples=N_SAMPLES, duration=DURATION_S,
                 seed=0, flow_channels=32, flow_levels=FLOW_LEVELS):
        super().__init__()
        self.n_frames = n_frames
        self.n_samples = n_samples
        self.duration = duration

        # ---- L1: frozen causal-controller trajectory (no parameters) ----
        self.register_buffer("controls", smooth_controls(n_frames, seed=seed))
        self.register_buffer("style_idx",
                             torch.zeros(1, dtype=torch.long))
        self.register_buffer("speaker_idx",
                             torch.zeros(1, dtype=torch.long))

        # ---- L2: M5 bio-latent VAE (trainable) ----
        self.m5 = BioLatentVAE()

        # ---- L3: frozen physics renderer ----
        self.tract = DirectControlMap(vowel="a", seed=0)     # frozen geometry
        self.wg = TractWaveguide()                           # parameter-free
        self.glottal = DifferentiableGlottalModel(sample_rate=ENGINE_RATE)
        for p in self.tract.parameters():
            p.requires_grad_(False)
        for p in self.glottal.parameters():
            p.requires_grad_(False)

        # ---- L4: conditional flow-matching residual renderer (trainable) ----
        self.m6 = M6FlowRenderer(flow_channels=flow_channels,
                                 flow_levels=tuple(flow_levels), per_band=True)

        # deterministic targets for the C1 structural joint loss
        g = torch.Generator().manual_seed(seed + 1)
        self.register_buffer("audio_target",
                             (0.2 * torch.randn(1, 1, n_samples, generator=g)))
        self.register_buffer("residual_target",
                             (0.05 * torch.randn(1, 1, n_samples, generator=g)))
        self.register_buffer("bio_target",
                             (0.5 * torch.rand(1, n_frames, 4, generator=g)))
        self.register_buffer("acoustic_target",
                             (0.1 * torch.randn(1, n_frames, 5, generator=g)))

    # ------------------------------------------------------------------ L1+L2
    def encode(self):
        """L1 -> L2: frozen controls through the M5 encoder/decoder (mu mode)."""
        return self.m5(self.controls, style=self.style_idx,
                       speaker=self.speaker_idx, sample=False)

    # ------------------------------------------------------------------ L3
    def render_dsp(self, refined):
        """L3 (frozen): refined 6D controls -> 16 kHz y_dsp [B,1,N].

        `refined` [B,T,6] is the M5 Head-A physical control prediction. The
        steady-state articulation is the window mean; the v6 LF source and the
        Kelly-Lochbaum waveguide are frozen and differentiable in `refined`.
        """
        c_rep = refined.mean(dim=1)                          # [B,6]
        areas, damping = self.tract(c_rep)                   # [B,44] m^2
        f0 = c_rep[:, 0]
        n16 = int(round(self.duration * ENGINE_RATE))
        self.glottal.noise_generator = torch.Generator().manual_seed(123)
        u_g = self.glottal(f0, c_rep[:, 1], c_rep[:, 2], omega=c_rep[:, 4],
                           larynx_r=c_rep[:, 3], attack=c_rep[:, 5],
                           n_samples=n16)                    # [B,n16]
        u_lat = lf_to_lattice(u_g, self.wg.sample_rate,
                              duration_s=self.duration) * GLOTTAL_FLOW_GAIN
        p_lat = self.wg(areas, u_lat, damping=damping)       # [B,n_lat]
        p16 = resample_linear(p_lat.unsqueeze(1), n16).squeeze(1)
        return p16[:, None, :], areas, damping               # [B,1,n16]

    # ------------------------------------------------------------------ L4
    def flow_field(self, y_dsp, zbio, controls, detach_dsp=False, seed=0):
        """L4: one flow-field evaluation + the A12 residual composition."""
        y_in = y_dsp.detach() if detach_dsp else y_dsp
        h, branches, cond = self.m6.encoder_features(y_in, zbio, controls)
        g = torch.Generator().manual_seed(seed)
        x0 = torch.randn(y_in.shape, generator=g)
        t = torch.full((y_in.shape[0],), 0.5)
        x_t = 0.5 * x0 + 0.5 * self.residual_target
        v = self.m6.velocity_at(x_t, t, y_in, h, branches, cond,
                                grad_enabled=not detach_dsp)
        alpha = self.m6._alpha()
        y_final = y_in + alpha * v                           # residual connection
        return {"y_final": y_final, "dy": v, "alpha": alpha, "x0": x0,
                "h": h, "branches": branches, "cond": cond}

    # ------------------------------------------------------------------ full
    def forward(self, detach_dsp=False, seed=0):
        out = self.encode()
        z = out["z"]                                         # [B,T,32]
        refined = out["refined_dsp"]                         # [B,T,6]
        y_dsp, areas, damping = self.render_dsp(refined)     # [B,1,N]
        zbio = _upsample_traj(z, self.n_samples)             # [B,N,32]
        ctl = _upsample_traj(self.controls, self.n_samples)  # [B,N,6]
        fl = self.flow_field(y_dsp, zbio, ctl, detach_dsp=detach_dsp, seed=seed)
        return {"y_dsp": y_dsp, "areas": areas, "damping": damping,
                "z": z, "refined": refined, "bio_aux": out["bio_aux"],
                "acoustic_pred": out["acoustic_pred"],
                "zbio": zbio, "controls": ctl, **fl}

    # --------------------------------------------------------- joint loss
    def joint_loss(self, out, band_weight=0.05, n_fft=256, hop=64):
        """Structural C1 loss exercising every trainable branch of the graph.

        Not the production L_joint (A13 weights); it is a deterministic
        surrogate built only so each module decodes a gradient. Terms:
        waveform MSE (residual connection), flow-field MSE, bio-auxiliary,
        acoustic-auxiliary and the M6 band-separation loss."""
        L = ((out["y_final"] - self.audio_target) ** 2).mean()
        L = L + 0.5 * ((out["dy"] - (self.residual_target - out["x0"])) ** 2).mean()
        L = L + ((out["bio_aux"] - self.bio_target) ** 2).mean()
        L = L + ((out["acoustic_pred"] - self.acoustic_target) ** 2).mean()
        L = L + band_weight * band_separation_loss(
            out["branches"], sr=SR, bands=BANDS, n_fft=n_fft, hop=hop)
        return L

    # --------------------------------------------------- group introspection
    def trainable_groups(self):
        """name -> list(parameters) for the C1 per-module gradient gate."""
        return {
            "m5.encoders": list(self.m5.encoders.parameters())
            + list(self.m5.to_latent.parameters()),
            "m5.head_a": list(self.m5.head_a.parameters()),
            "m5.head_b": list(self.m5.head_b.parameters()),
            "m5.head_c": list(self.m5.head_c.parameters()),
            "m5.cond": list(self.m5.cond_mlp.parameters())
            + list(self.m5.style_bank.parameters())
            + list(self.m5.speaker_bank.parameters()),
            "m6.in_conv": list(self.m6.in_conv.parameters()),
            "m6.blocks": list(self.m6.blocks.parameters()),
            "m6.heads": list(self.m6.heads.parameters()),
            "m6.band_gates": list(self.m6.band_gates.parameters()),
            "m6.vel_net": list(self.m6.vel_net.parameters()),
            "m6.alpha": [self.m6.alpha_raw],
        }

    def frozen_groups(self):
        """name -> list(parameters) that MUST stay gradient-free (L3).

        The L1 control trajectory is a non-parameter buffer; its gradient
        freedom is asserted separately on `self.controls.requires_grad`.
        """
        return {
            "l3.tract": list(self.tract.parameters()),
            "l3.glottal": list(self.glottal.parameters()),
            "l3.waveguide": list(self.wg.parameters()),
        }
