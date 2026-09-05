"""DSS patched model — MINIMAL fixes over dss_model.py, each tagged with the
defect it repairs. Original file left untouched as Phase-0 evidence.

FIX-1 (crash): ControlAdapter heads received h[:, i] of shape (B,) into
       Linear(hidden,1) -> RuntimeError for any batch>1. The original model
       cannot forward a batch at all. Fix: heads take the full hidden vector h.
FIX-2 (F0 deadzone): softplus(init)≈0.69 << F0_MIN=60 -> clamp(60,1200) zeroes
       the gradient permanently; F0 is unlearnable. Fix: scaled-softplus heads
           out = lo + (hi-lo) * init_frac * softplus(z) / softplus(0)
       initialized at init_frac of the range, monotone, no clamp deadzone
       (softplus never saturates; clamp kept only as a safety bound).
FIX-3 (tension physics): original engine implemented tension as a global gain
       exp(-tension*0.1) (amplitude-only). Theory defines tension as the
       HARMONIC DECAY SLOPE (τ: amplitude_h ∝ h^-τ). Fix: oscillator emits
       3 harmonics with weights h^-tension (matching the synthetic target's
       fixed (1, 0.3, 0.1) stack), engine step-7 global decay removed.
Everything else (pole-parameterized biquad, envelope, airflow gain, neuron
monitoring) is identical to the original.
"""
import torch
import torch.nn as nn
from dss_config import (CONTROL_DIM, ADAPTER_HIDDEN_DIM,
                        R_MAX, R_MIN, OMEGA_MAX, OMEGA_MIN,
                        TENSION_MAX, AIRFLOW_MAX, ATTACK_MAX,
                        F0_MIN, F0_MAX)
from dss_model import BiquadFilter, EnvelopeGenerator

LN2 = float(torch.nn.functional.softplus(torch.zeros(1)))  # 0.6931


def scaled_softplus(z, lo, hi, init_frac=0.5):
    """Monotone map R -> (lo, hi), initialized at lo + init_frac*(hi-lo).
    No clamp deadzone: softplus' > 0 everywhere, -> 1 for large |z|."""
    return lo + (hi - lo) * init_frac * nn.functional.softplus(z) / LN2


class ControlAdapter(nn.Module):
    # physical ranges per control dim (f0, tension, airflow, r, omega, attack)
    RANGES = [(F0_MIN, F0_MAX), (0.0, TENSION_MAX), (0.0, AIRFLOW_MAX),
              (R_MIN, R_MAX), (OMEGA_MIN, OMEGA_MAX), (0.0, ATTACK_MAX)]

    def __init__(self, control_dim=CONTROL_DIM, hidden_dim=ADAPTER_HIDDEN_DIM):
        super().__init__()
        self.control_dim = control_dim
        # FIX-2b: normalize physical-scale inputs (f0~440 would otherwise blow
        # up backbone activations and push heads far outside their windows)
        centers = torch.tensor([(lo + hi) / 2 for lo, hi in self.RANGES])
        scales = torch.tensor([(hi - lo) / 2 for lo, hi in self.RANGES])
        self.register_buffer("in_center", centers)
        self.register_buffer("in_scale", scales)
        self.backbone = nn.Sequential(
            nn.Linear(control_dim, hidden_dim), nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim), nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )
        # FIX-1: heads consume the FULL hidden vector (same param names/shapes
        # as original heads, so checkpoints stay layout-compatible)
        self.f0_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.tension_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.airflow_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.larynx_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.resonance_head = nn.Sequential(nn.Linear(hidden_dim, 1), nn.Softplus())
        self.attack_head = nn.Linear(hidden_dim, 1)

    def forward(self, c):
        h = self.backbone((c - self.in_center) / self.in_scale)
        # FIX-2: scaled softplus keeps every head inside its window at init
        f0 = scaled_softplus(self.f0_head[0](h).squeeze(-1), F0_MIN, F0_MAX, 0.32).clamp(F0_MIN, F0_MAX)
        tension = scaled_softplus(self.tension_head[0](h).squeeze(-1), 0.0, TENSION_MAX).clamp(0.0, TENSION_MAX)
        airflow = scaled_softplus(self.airflow_head[0](h).squeeze(-1), 0.0, AIRFLOW_MAX).clamp(0.0, AIRFLOW_MAX)
        larynx_r = scaled_softplus(self.larynx_head[0](h).squeeze(-1), R_MIN, R_MAX).clamp(R_MIN, R_MAX)
        omega = scaled_softplus(self.resonance_head[0](h).squeeze(-1), OMEGA_MIN, OMEGA_MAX).clamp(OMEGA_MIN, OMEGA_MAX)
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


class Oscillator(nn.Module):
    """FIX-3: 3-harmonic oscillator with tension-controlled decay slope."""
    HARMONIC_BASE = [1.0, 0.3, 0.1]   # matches SyntheticDataGenerator target stack

    def __init__(self, sample_rate=16000):
        super().__init__()
        self.sample_rate = sample_rate

    def forward(self, f0, length, tension):
        t = torch.arange(length, device=f0.device).float().unsqueeze(0)
        phase = 2.0 * torch.pi * f0.unsqueeze(1) * t / self.sample_rate
        wave = torch.zeros_like(phase)
        for h, base in enumerate(self.HARMONIC_BASE, start=1):
            amp = base * (float(h) ** (-tension)).unsqueeze(1)   # h^-τ
            wave = wave + amp * torch.sin(h * phase)
        return wave


class DSSEngine(nn.Module):
    def __init__(self, sample_rate=16000):
        super().__init__()
        self.adapter = ControlAdapter()
        self.biquad = BiquadFilter()
        self.oscillator = Oscillator(sample_rate=sample_rate)
        self.envelope = EnvelopeGenerator(sample_rate=sample_rate)
        self.sample_rate = sample_rate

    def forward(self, c, audio_length=None):
        params = self.adapter(c)
        if audio_length is None:
            audio_length = self.sample_rate
        return self.forward_params(params, audio_length), params

    def forward_params(self, params, audio_length):
        """DSP chain from explicit physical parameters (adapter bypassed).
        Serves as the frozen ground-truth teacher: control c IS the physical
        parameter vector, so audio_gt = forward_params(c)."""
        f0, tension = params['f0'], params['tension']
        airflow, larynx_r = params['airflow'], params['larynx_r']
        omega, attack = params['resonance_omega'], params['attack']
        excitation = self.oscillator(f0, audio_length, tension)
        envelope = self.envelope(attack, audio_length, f0)
        shaped = excitation * envelope
        filtered = self.biquad(shaped, larynx_r, omega)
        return filtered * airflow.unsqueeze(1)     # FIX-3: no global decay

    def get_neuron_activity(self, c):
        return self.adapter.get_neuron_activity(c)
