"""DSS v2 engine — Phase 1.1 authority fixes (this verification round's target).

CHANGE-A (tension physical authority): harmonic stack deepened from 3 fixed
harmonics (1, 0.3, 0.1) to H=12 with unit-energy normalization applied AFTER
the tension tilt  a_h ∝ h^-τ / ||h^-τ||₂.
  - τ=0 → flat 12-harmonic spectrum (bright), τ=TENSION_MAX → near-pure
    fundamental (dark): tension now owns a large share of spectral centroid.
  - Unit-energy normalization decouples tension from RMS (it moves the SPECTRUM,
    not the loudness).
  - Per-sample anti-aliasing: harmonics with h·f0 ≥ sr/2 are masked.

CHANGE-B (context-noise reduction): biquad pole angle ω restricted from
[0.01, π] (25 Hz–8 kHz) to the formant band [0.0785, 1.178] rad/sample
(200–3000 Hz @ 16 kHz), so the resonance can no longer dominate/teleport the
centroid across the whole spectrum in random-sweep evaluation.
"""
import torch
import torch.nn as nn
from dss_config import (CONTROL_DIM, ADAPTER_HIDDEN_DIM,
                        TENSION_MAX, AIRFLOW_MAX, ATTACK_MAX,
                        F0_MIN, F0_MAX)
# CHANGE-C (v2e): r limited to [0.5, 0.95] — at r=0.99 the all-pole resonator
# peak gain (~1/(1-r^2) ~ 50) combined with the bright 12-harmonic stack and
# airflow<=2 clipped 86/100 eval samples (peaks 2.2, MOSNet 0.39).
R_LO, R_HI = 0.5, 0.95
from dss_model import BiquadFilter, EnvelopeGenerator
from dss_model_patched import scaled_softplus

# 200–3000 Hz at SAMPLE_RATE=16000: ω = 2πf/sr
OMEGA_FORMANT_MIN = 2 * torch.pi * 200 / 16000    # ≈ 0.0785
OMEGA_FORMANT_MAX = 2 * torch.pi * 3000 / 16000   # ≈ 1.178


class ControlAdapter(nn.Module):
    RANGES = [(F0_MIN, F0_MAX), (0.0, TENSION_MAX), (0.0, AIRFLOW_MAX),
              (R_LO, R_HI),
              (float(OMEGA_FORMANT_MIN), float(OMEGA_FORMANT_MAX)),   # CHANGE-B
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
        tension = scaled_softplus(self.tension_head[0](h).squeeze(-1), 0.0, TENSION_MAX).clamp(0.0, TENSION_MAX)
        airflow = scaled_softplus(self.airflow_head[0](h).squeeze(-1), 0.0, AIRFLOW_MAX).clamp(0.0, AIRFLOW_MAX)
        larynx_r = scaled_softplus(self.larynx_head[0](h).squeeze(-1), R_LO, R_HI).clamp(R_LO, R_HI)
        omega = scaled_softplus(self.resonance_head[0](h).squeeze(-1),
                                float(OMEGA_FORMANT_MIN), float(OMEGA_FORMANT_MAX)).clamp(float(OMEGA_FORMANT_MIN), float(OMEGA_FORMANT_MAX))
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


class HarmonicOscillator(nn.Module):
    """CHANGE-A: H=12 harmonics, tension = decay slope τ, unit-energy weights."""
    H = 12

    def __init__(self, sample_rate=16000):
        super().__init__()
        self.sample_rate = sample_rate
        self.register_buffer("harmonics", torch.arange(1, self.H + 1).float())

    def forward(self, f0, length, tension):
        t = torch.arange(length, device=f0.device).float().unsqueeze(0)
        phase = 2.0 * torch.pi * f0.unsqueeze(1) * t / self.sample_rate
        h = self.harmonics.view(1, -1)                              # (1,H)
        tilt = h ** (-tension.unsqueeze(1))                         # (B,H)
        # anti-aliasing mask: h*f0 < Nyquist (constant wrt θ)
        mask = (h * f0.unsqueeze(1) < 0.5 * self.sample_rate).float()
        w = tilt * mask
        # CHANGE-C (v2e): PEAK normalization (÷Σ|w|): flat 12-harmonic stack
        # under unit-energy norm has peaks up to sqrt(H)~3.5 -> clipping.
        # Peak norm bounds the waveform to <= airflow * resonance gain.
        w = w / (w.abs().sum(dim=1, keepdim=True) + 1e-8)
        wave = torch.zeros_like(phase)
        for k in range(self.H):
            wave = wave + w[:, k:k + 1] * torch.sin((k + 1) * phase)
        return wave


class DSSEngine(nn.Module):
    def __init__(self, sample_rate=16000):
        super().__init__()
        self.adapter = ControlAdapter()
        self.biquad = BiquadFilter()
        self.oscillator = HarmonicOscillator(sample_rate=sample_rate)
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
