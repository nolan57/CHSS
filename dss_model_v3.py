"""DSS v3 engine — Phase 1.2 (this round's three fixes, on top of v2e).

FIX-1 (tau remap): TENSION_MAX 20 -> 4. v2 authority analysis showed the
centroid authority is concentrated in tau in [0,5] (1824->471 Hz) with the
rest dead zone; the control range now covers exactly the authority region.

FIX-2 (perceptual excitation): glottal-tilt harmonic stack. Amplitudes
  a_h ∝ h^-(1 + 0.75 * tau_n),  tau_n = tau / TENSION_MAX_V3 in [0,1]
i.e. a sawtooth-like 1/h base spectrum (glottal-flow-like, -6 dB/oct) with
tension adding up to ~9 dB/oct more tilt. The flat buzz spectrum of v2
(strong unattenuated high harmonics) is what MOSNet punishes; the 1/h base
keeps the waveform band-limited and natural while tension still owns the
centroid (verified by the pre-check sweep). H=16, anti-alias mask, peak norm
(inherited from v2e).

FIX-3 (audio-layer decoupling support): engine unchanged; run_phase1 raises
lambda_dec 0.1 -> 1.0 and the orthogonality loss stays alive-pair normalized.
"""
import torch
import torch.nn as nn
from dss_config import (CONTROL_DIM, ADAPTER_HIDDEN_DIM,
                        TENSION_MAX, AIRFLOW_MAX, ATTACK_MAX,
                        F0_MIN, F0_MAX)
from dss_model import BiquadFilter, EnvelopeGenerator
from dss_model_patched import scaled_softplus
from dss_model_v2 import OMEGA_FORMANT_MIN, OMEGA_FORMANT_MAX

TENSION_MAX_V3 = 4.0        # FIX-1
R_LO, R_HI = 0.5, 0.95      # inherited from v2e
H_HARMONICS = 16            # FIX-2


class ControlAdapter(nn.Module):
    RANGES = [(F0_MIN, F0_MAX), (0.0, TENSION_MAX_V3), (0.0, AIRFLOW_MAX),
              (R_LO, R_HI),
              (float(OMEGA_FORMANT_MIN), float(OMEGA_FORMANT_MAX)),
              (0.0, ATTACK_MAX)]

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
        tension = scaled_softplus(self.tension_head[0](h).squeeze(-1), 0.0, TENSION_MAX_V3).clamp(0.0, TENSION_MAX_V3)
        airflow = scaled_softplus(self.airflow_head[0](h).squeeze(-1), 0.0, AIRFLOW_MAX).clamp(0.0, AIRFLOW_MAX)
        larynx_r = scaled_softplus(self.larynx_head[0](h).squeeze(-1), R_LO, R_HI).clamp(R_LO, R_HI)
        omega = scaled_softplus(self.resonance_head[0](h).squeeze(-1),
                                float(OMEGA_FORMANT_MIN), float(OMEGA_FORMANT_MAX)
                                ).clamp(float(OMEGA_FORMANT_MIN), float(OMEGA_FORMANT_MAX))
        attack = scaled_softplus(self.attack_head(h).squeeze(-1), 0.0, ATTACK_MAX).clamp(0.0, ATTACK_MAX)
        return {'f0': f0, 'tension': tension, 'airflow': airflow,
                'larynx_r': larynx_r, 'resonance_omega': omega, 'attack': attack}

    def get_neuron_activity(self, x):
        h1 = self.backbone[0](x); h1r = self.backbone[1](h1)
        h2 = self.backbone[2](h1r); h2r = self.backbone[3](h2)
        h3 = self.backbone[4](h2r)
        return {'backbone_layer1': (h1r > 0).float().mean().item(),
                'backbone_layer2': (h2r > 0).float().mean().item(),
                'backbone_layer3_output': h3.abs().mean().item()}


class GlottalOscillator(nn.Module):
    """FIX-2: a_h ∝ h^-(1 + 0.75·tau_n), H=16, peak norm, anti-aliased."""
    H = H_HARMONICS

    def __init__(self, sample_rate=16000):
        super().__init__()
        self.sample_rate = sample_rate
        self.register_buffer("harmonics", torch.arange(1, self.H + 1).float())

    def forward(self, f0, length, tension):
        t = torch.arange(length, device=f0.device).float().unsqueeze(0)
        phase = 2.0 * torch.pi * f0.view(-1, 1) * t / self.sample_rate   # (B,L)
        h = self.harmonics.view(1, -1, 1)
        tau_n = (tension / TENSION_MAX_V3).clamp(0.0, 1.0)
        tilt = h.pow(-(1.0 + 0.75 * tau_n.view(-1, 1, 1)))               # (B,H,1)
        mask = (self.harmonics.view(1, -1) * f0.view(-1, 1)
                < 0.5 * self.sample_rate).float().unsqueeze(2)           # (B,H,1)
        w = tilt * mask                                             # (B,H,1)
        w = w / (w.abs().sum(dim=1, keepdim=True) + 1e-8)   # peak norm (v2e)
        wave = torch.zeros_like(phase)
        for k in range(self.H):
            wave = wave + w[:, k, 0:1] * torch.sin((k + 1) * phase)
        return wave


class DSSEngine(nn.Module):
    def __init__(self, sample_rate=16000):
        super().__init__()
        self.adapter = ControlAdapter()
        self.biquad = BiquadFilter()
        self.oscillator = GlottalOscillator(sample_rate=sample_rate)
        self.envelope = EnvelopeGenerator(sample_rate=sample_rate)
        self.sample_rate = sample_rate

    def forward(self, c, audio_length=None):
        params = self.adapter(c)
        if audio_length is None:
            audio_length = self.sample_rate
        return self.forward_params(params, audio_length), params

    def forward_params(self, params, audio_length):
        f0, tension = params['f0'], params['tension']
        airflow, larynx_r = params['airflow'], params['larynx_r']
        omega, attack = params['resonance_omega'], params['attack']
        excitation = self.oscillator(f0, audio_length, tension)
        envelope = self.envelope(attack, audio_length, f0)
        shaped = excitation * envelope
        filtered = self.biquad(shaped, larynx_r, omega)
        return filtered * airflow.unsqueeze(1)

    def get_neuron_activity(self, c):
        return self.adapter.get_neuron_activity(c)
