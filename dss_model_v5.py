"""DSS v5 engine — Phase 2.0 Core 1 (per the confirmed execution plan).

DELIVERABLE 1 (mandatory): post-limiter airflow-exclusive gain.
  The tanh limiter (A8) flattened the loudness axis: airflow's only audible
  signature is amplitude, which tanh compresses (RMS vs airflow |r|=0.25).
  After the limiter, airflow owns an exclusive gain stage
      out *= 0.4 + 0.6 * airflow
  restoring the loudness channel outside the limiter's reach (A6/A8 remedy).

DELIVERABLE 2: vocal-tract dynamics — attack-driven onset glides.
  F1 (main resonator) and F2 (vocal-tract stage) start from onset targets and
  glide to their sustain targets over attack seconds via a differentiable
  smoothstep; BiquadFilter recursion runs with per-sample coefficients.
  Single-owner pathways preserved (A6): omega->F1 position, tension->F2
  position, larynx->Ra/Rk, airflow->A0 + output gain, attack->envelope +
  glide duration + noise mix.

Everything else inherited from v4 (LF glottal source, breath noise, softmax
mix, tanh limiter, deterministic breath-noise seed).
"""
import sys, os, math
import torch
import torch.nn as nn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dss_config import CONTROL_DIM, ADAPTER_HIDDEN_DIM, F0_MIN, F0_MAX
from dss_model import BiquadFilter, EnvelopeGenerator
from dss_model_patched import scaled_softplus
from dss_model_v2 import OMEGA_FORMANT_MIN, OMEGA_FORMANT_MAX
from differentiable.diff_glottal import DifferentiableGlottalModel

OMEGA_LO, OMEGA_HI = float(OMEGA_FORMANT_MIN), float(OMEGA_FORMANT_MAX)
R_POLE = 0.85
VT_OMEGA_LO, VT_OMEGA_HI = 0.10, 1.40     # F2 position sweep (v4, verified)
GAIN_MIN, GAIN_SPAN = 0.4, 0.6            # DELIVERABLE 1


class ControlAdapter(nn.Module):
    RANGES = [(F0_MIN, F0_MAX), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
              (OMEGA_LO, OMEGA_HI), (0.0, 1.0)]

    def __init__(self, control_dim=CONTROL_DIM, hidden_dim=ADAPTER_HIDDEN_DIM):
        super().__init__()
        self.control_dim = control_dim
        centers = torch.tensor([(lo + hi) / 2 for lo, hi in self.RANGES])
        scales = torch.tensor([(hi - lo) / 2 for lo, hi in self.RANGES])
        self.register_buffer("in_center", centers)
        self.register_buffer("in_scale", scales)
        self.backbone = nn.Sequential(
            nn.Linear(control_dim, hidden_dim), nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim), nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )
        self.f0_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.tension_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.airflow_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.larynx_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.resonance_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.attack_head = nn.Linear(hidden_dim, 1)

    def forward(self, c):
        h = self.backbone((c - self.in_center) / self.in_scale)
        f0 = scaled_softplus(self.f0_head[0](h).squeeze(-1), F0_MIN, F0_MAX, 0.32).clamp(F0_MIN, F0_MAX)
        tension = scaled_softplus(self.tension_head[0](h).squeeze(-1), 0.0, 1.0).clamp(0.0, 1.0)
        airflow = scaled_softplus(self.airflow_head[0](h).squeeze(-1), 0.0, 1.0).clamp(0.0, 1.0)
        larynx = scaled_softplus(self.larynx_head[0](h).squeeze(-1), 0.0, 1.0).clamp(0.0, 1.0)
        omega = scaled_softplus(self.resonance_head[0](h).squeeze(-1), OMEGA_LO, OMEGA_HI).clamp(OMEGA_LO, OMEGA_HI)
        attack = scaled_softplus(self.attack_head(h).squeeze(-1), 0.0, 1.0).clamp(0.0, 1.0)
        return {'f0': f0, 'tension': tension, 'airflow': airflow,
                'larynx_r': larynx, 'resonance_omega': omega, 'attack': attack}

    def get_neuron_activity(self, x):
        h1 = self.backbone[0](x); h1r = self.backbone[1](h1)
        h2 = self.backbone[2](h1r); h2r = self.backbone[3](h2)
        h3 = self.backbone[4](h2r)
        return {'backbone_layer1': (h1r > 0).float().mean().item(),
                'backbone_layer2': (h2r > 0).float().mean().item(),
                'backbone_layer3_output': h3.abs().mean().item()}


class TVBiquadFilter(nn.Module):
    """Time-varying all-pole biquad (pole parameterization, per-sample coeffs).
    r/omega: (B, T) coefficient trajectories; recursion identical to
    dss_model.BiquadFilter but with sample-wise coefficients."""

    def forward(self, x, r, omega):
        B, T = x.shape
        a1 = -2.0 * r * torch.cos(omega)            # (B,T)
        a2 = r ** 2
        b0 = 1.0 - r ** 2
        y = torch.zeros_like(x)
        prev_y1 = torch.zeros(B, device=x.device)
        prev_y2 = torch.zeros(B, device=x.device)
        for t in range(T):
            y_t = b0[:, t] * x[:, t] - a1[:, t] * prev_y1 - a2[:, t] * prev_y2
            y[:, t] = y_t
            prev_y2, prev_y1 = prev_y1, y_t
        return y


class DSSEngine(nn.Module):
    def __init__(self, sample_rate=16000):
        super().__init__()
        self.adapter = ControlAdapter()
        self.biquad = TVBiquadFilter()
        self.envelope = EnvelopeGenerator(sample_rate=sample_rate)
        self.glottal = DifferentiableGlottalModel(sample_rate=sample_rate,
                                                  min_f0=50.0, max_f0=1200.0)
        self.glottal.noise_generator = torch.Generator().manual_seed(123)
        self.sample_rate = sample_rate

    def forward(self, c, audio_length=None):
        params = self.adapter(c)
        if audio_length is None:
            audio_length = self.sample_rate
        return self.forward_params(params, audio_length), params

    def _glide(self, start, sustain, attack, length):
        """smoothstep onset glide: start -> sustain over attack seconds."""
        t = torch.arange(length, device=attack.device).float().unsqueeze(0)
        dur = (attack.clamp(min=0.02) * self.sample_rate).view(-1, 1)
        frac = (t / dur).clamp(0.0, 1.0)
        s = frac * frac * (3.0 - 2.0 * frac)        # smoothstep
        return start + (sustain - start) * s        # (1,T) or (B,T)

    def forward_params(self, params, audio_length):
        f0 = params['f0'].clamp(50.0, 1200.0)
        tension = params['tension'].clamp(0.0, 1.0)
        airflow = params['airflow'].clamp(0.0, 1.0)
        attack = params['attack'].clamp(0.0, 1.0)
        om_n = ((params['resonance_omega'] - 0.0785) / (1.1781 - 0.0785)).clamp(0.0, 1.0)

        self.glottal.noise_generator.set_state(
            torch.Generator().manual_seed(123).get_state())
        u_g = self.glottal(n_samples=audio_length, f0=f0,
                           tension=params['larynx_r'],
                           airflow=airflow,
                           omega=om_n, larynx_r=params['larynx_r'],
                           attack=attack)
        env = self.envelope(attack, audio_length, f0)
        shaped = u_g * env

        # DELIVERABLE 2: onset glides. F1 glides from band low edge to the
        # controlled omega; F2 glides from low edge to the tension-mapped
        # position. Sustain targets are exactly the v4 verified mapping.
        B = f0.shape[0]
        t = torch.arange(audio_length, device=f0.device).float().unsqueeze(0)
        dur = (attack.clamp(min=0.02) * self.sample_rate).view(-1, 1)
        frac = (t / dur).clamp(0.0, 1.0)
        s = frac * frac * (3.0 - 2.0 * frac)                     # (1,T)
        f1_t = (OMEGA_LO + (params['resonance_omega'] - OMEGA_LO).unsqueeze(1) * s).clamp(0.01, math.pi - 0.01)
        f2_sus = 0.10 + 1.30 * tension
        f2_t = (0.10 + (f2_sus - 0.10).unsqueeze(1) * s).clamp(0.02, 1.40)
        r1 = torch.full_like(f0, R_POLE).unsqueeze(1).expand(B, audio_length)
        r2 = torch.full_like(f0, 0.90).unsqueeze(1).expand(B, audio_length)

        x = self.biquad(shaped, r1, f1_t)            # main resonator (F1 glide)
        x = self.biquad(x, r2, f2_t)                 # vocal-tract stage (F2 glide)
        out = torch.tanh(x)                          # A8 limiter (unchanged)
        # DELIVERABLE 1: post-limiter airflow-exclusive gain
        return out * (GAIN_MIN + GAIN_SPAN * airflow).unsqueeze(1)

    def get_neuron_activity(self, c):
        return self.adapter.get_neuron_activity(c)
