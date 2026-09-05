"""DSS v6 engine — Phase 2.0 Core 2 / Module B: Loudness Orthogonalization
(authorized revision of the Core 2 proposal, 2026-09-04).

CHANGES vs v5:
- ADDED CycleRMSNormalizer between the vocal-tract stage and the tanh limiter:
    G = sqrt(E_target / (E_curr + eps)),  G capped at G_MAX
    E_target = (RMS_LO + RMS_SPAN * airflow)^2
  The gain depends ONLY on the current energy and the airflow target — the
  resonance-to-loudness modulation path (F2 position/tension changes that used
  to ride on waveform energy) is physically severed (A6: loudness is owned by
  airflow alone).
- REMOVED the Core-1 post-limiter gain (0.4+0.6*airflow): its job is
  superseded by the normalizer; keeping both would duplicate the
  airflow->loudness pathway.
- G_MAX caps the boost so the normalized signal cannot be pushed deep into
  the tanh saturating region (peak-aware guard, per the authorized revision).

Everything else (LF glottal source, onset glides, envelope, softmax mix,
deterministic breath noise) inherited from v5.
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
VT_OMEGA_LO, VT_OMEGA_HI = 0.10, 1.40

# Module B loudness-orthogonalization constants
RMS_LO, RMS_SPAN = 0.12, 0.30       # target RMS = 0.12 .. 0.42 over airflow
G_MAX = 6.0                          # boost cap (peak-aware tanh guard)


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

        pole_r = torch.full_like(f0, R_POLE)
        x = self.biquad(shaped, pole_r, params['resonance_omega'])
        vt_om = 0.10 + 1.30 * tension
        vt_r = torch.full_like(f0, 0.90)
        x = self.biquad(x, vt_r, vt_om)

        # ---- Module B: CycleRMSNormalizer (loudness owned by airflow only) ----
        e_curr = (x ** 2).mean(dim=1, keepdim=True)
        e_target = (RMS_LO + RMS_SPAN * airflow.view(-1, 1)).clamp(min=0.02) ** 2
        g = torch.sqrt(e_target / (e_curr + 1e-12)).clamp(max=G_MAX)
        x = x * g

        return torch.tanh(x)        # A8 limiter (unchanged, after normalization)

    def get_neuron_activity(self, c):
        return self.adapter.get_neuron_activity(c)
