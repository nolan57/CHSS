"""DSS v4 engine — Phase 1.4 (per Phase 1.3 verdict follow-ups).

FIX-A (centroid authority, Phase 1.3 action "引入声道模型"): a vocal-tract
formant stage cascaded after the existing resonator whose FORMANT POSITION is
tension-driven:
    omega_vt = 0.10 + 1.30 * tension_n      (250 -> 3300 Hz @ 16 kHz)
(pre-check v1: fixed F2 + tension-driven GAIN failed — the LF-Ra excitation
darkens along the same tension axis and cancels the boost, net 30 Hz.
Sweeping the formant POSITION drags the spectral centroid with it.)

FIX-B is in run_phase1 (per-head uncertainty-weighted identity losses).

Everything else inherited from v3lf: LF glottal model (continuous variant),
breath noise, softmax mix, envelope, single main resonator (pole r=0.85,
omega from control), A0 as the single loudness path.
"""
import sys, os
import torch
import torch.nn as nn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dss_config import CONTROL_DIM, ADAPTER_HIDDEN_DIM, F0_MIN, F0_MAX
from dss_model import BiquadFilter, EnvelopeGenerator
from dss_model_patched import scaled_softplus
from dss_model_v2 import OMEGA_FORMANT_MIN, OMEGA_FORMANT_MAX
from dss_model_v3lf import R_POLE, OMEGA_LO, OMEGA_HI
from differentiable.diff_glottal import DifferentiableGlottalModel

VT_OMEGA_LO, VT_OMEGA_HI = 0.10, 1.40   # F2 position sweep 250-3300 Hz
VT_R = 0.90                              # formant pole radius
VT_GAIN = 1.0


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


class DSSEngine(nn.Module):
    def __init__(self, sample_rate=16000):
        super().__init__()
        self.adapter = ControlAdapter()
        self.biquad = BiquadFilter()
        self.vt_biquad = BiquadFilter()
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

    def forward_params(self, params, audio_length):
        f0 = params['f0'].clamp(50.0, 1200.0)
        om_n = ((params['resonance_omega'] - OMEGA_LO)
                / (OMEGA_HI - OMEGA_LO)).clamp(0.0, 1.0)
        self.glottal.noise_generator.set_state(
            torch.Generator().manual_seed(123).get_state())
        # architecture-level decoupling (Phase 1.2/1.3 lesson): tension owns
        # ONLY the F2 position; the glottal tilt Ra follows larynx (voice
        # quality axis) so the two spectral axes cannot cancel each other.
        u_g = self.glottal(n_samples=audio_length, f0=f0,
                           tension=params['larynx_r'],
                           airflow=params['airflow'],
                           omega=om_n, larynx_r=params['larynx_r'],
                           attack=params['attack'])
        env = self.envelope(params['attack'], audio_length, f0)
        shaped = u_g * env
        pole_r = torch.full_like(f0, R_POLE)
        x = self.biquad(shaped, pole_r, params['resonance_omega'])
        # FIX-A: vocal-tract formant stage, tension-driven FORMANT POSITION
        vt_omega = (VT_OMEGA_LO + (VT_OMEGA_HI - VT_OMEGA_LO)
                    * params['tension'].clamp(0.0, 1.0))
        vt_r = torch.full_like(f0, VT_R)
        out = self.vt_biquad(x, vt_r, vt_omega) * VT_GAIN
        # tanh limiter: F2 sweeping over the fundamental can ring up ~5x at
        # low tension (peak 4.99 -> hard clipping); tanh bounds the output
        # while staying differentiable and preserving relative loudness.
        return torch.tanh(out)

    def get_neuron_activity(self, c):
        return self.adapter.get_neuron_activity(c)
