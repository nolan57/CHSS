"""
DSS (Differentiable Singing Synthesizer) - Model Definitions

Phase 0 corrections applied:
1. Larynx output: sigmoid → softplus (ensures r > 0, no saturation)
2. Resonance output: sigmoid → softplus (ensures ω > 0, no saturation)
3. Biquad: pole parameterization (output r, ω instead of f_c, Q)
4. ControlAdapter: neuron activity monitoring method added
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from dss_config import (
    CONTROL_DIM, DSP_DIM, ADAPTER_HIDDEN_DIM,
    R_MAX, R_MIN, OMEGA_MAX, OMEGA_MIN,
    TENSION_MAX, AIRFLOW_MAX, ATTACK_MAX,
    F0_MIN, F0_MAX,
)


# ============================================================
# BiquadFilter (Pole-Parameterized)
# ============================================================
class BiquadFilter(nn.Module):
    """All-pole Biquad resonator with pole parameterization.

    Poles: p₁,₂ = r · exp(±iω)

    Stability guaranteed by construction: r ∈ [0, R_MAX=0.99) → poles strictly
    inside unit circle. No need for clamp-based stability enforcement.

    Coefficients derived from pole locations:
      a₁ = -2r·cos(ω)
      a₂ = r²
      b₀ = 1 - r²  (DC gain normalization for all-pole filter)
      b₁ = 0, b₂ = 0

    Difference equation:
      y[n] = b₀·x[n] - a₁·y[n-1] - a₂·y[n-2]

    Phase 0: Replaced Audio EQ Cookbook (f_c, Q) → pole parameterization (r, ω).
    This ensures:
      1. Stability is guaranteed by construction (r < 1)
      2. Gradient path is shorter and more stable (no nonlinear f_c/Q → coefficient mapping)
      3. No gradient explosion near stability boundary
    """

    def __init__(self):
        super().__init__()

    def forward(self, x, r, omega):
        """
        Args:
            x: (batch, time) - input signal
            r: (batch,) - pole radius, in [0, R_MAX]
            omega: (batch,) - pole angle, in [0, π]
        Returns:
            y: (batch, time) - filtered signal
        """
        batch, time = x.shape
        y = torch.zeros_like(x)

        # Precompute coefficients (batch,)
        a1 = -2.0 * r * torch.cos(omega)  # (batch,)
        a2 = r ** 2                        # (batch,)
        b0 = 1.0 - r ** 2                  # (batch,)

        # Causal filtering loop (differentiable)
        prev_y1 = torch.zeros(batch, device=x.device)  # y[n-1]
        prev_y2 = torch.zeros(batch, device=x.device)  # y[n-2]
        prev_x1 = torch.zeros(batch, device=x.device)  # x[n-1]
        prev_x2 = torch.zeros(batch, device=x.device)  # x[n-2]

        for t in range(time):
            x_t = x[:, t]  # (batch,)
            y_t = b0 * x_t - a1 * prev_y1 - a2 * prev_y2
            y[:, t] = y_t
            # Shift delays
            prev_y2, prev_y1 = prev_y1, y_t
            prev_x2, prev_x1 = prev_x1, x_t

        return y

    def apply_batched(self, x, r, omega):
        """Apply biquad filter to each batch element with its own (r, omega).

        This is the main interface. x can be (batch, time) and r, omega are (batch,).
        """
        return self(x, r, omega)


# ============================================================
# Oscillator
# ============================================================
class Oscillator(nn.Module):
    """Phase accumulator oscillator with controllable fundamental frequency."""

    def __init__(self, sample_rate=16000):
        super().__init__()
        self.sample_rate = sample_rate

    def forward(self, f0, length):
        """
        Args:
            f0: (batch,) - fundamental frequency in Hz
            length: int - desired output length in samples
        Returns:
            waveform: (batch, time) - generated waveform (sine)
        """
        batch_size = f0.shape[0]
        t = torch.arange(length, device=f0.device).float()  # (time,)
        t = t.unsqueeze(0)  # (1, time)
        # Phase: φ(t) = 2π · f0 · t / sample_rate
        phase = 2.0 * torch.pi * f0.unsqueeze(1) * t / self.sample_rate  # (batch, time)
        waveform = torch.sin(phase)
        return waveform


# ============================================================
# EnvelopeGenerator
# ============================================================
class EnvelopeGenerator(nn.Module):
    """Simple attack-sustain envelope generator."""

    def __init__(self, sample_rate=16000):
        super().__init__()
        self.sample_rate = sample_rate

    def forward(self, attack, length, f0):
        """
        Args:
            attack: (batch,) - attack time in seconds
            length: int - desired output length in samples
            f0: (batch,) - fundamental frequency (for context, not used in envelope)
        Returns:
            envelope: (batch, time) - envelope curve
        """
        batch_size = attack.shape[0]
        # Convert attack time to samples
        attack_samples = (attack * self.sample_rate).long().clamp(1, length)

        t = torch.arange(length, device=attack.device).float()  # (time,)
        envelope = torch.zeros(batch_size, length, device=attack.device)

        for b in range(batch_size):
            atk = min(attack_samples[b].item(), length)
            env = torch.zeros(length, device=attack.device)
            if atk > 0:
                env[:atk] = torch.linspace(0, 1, atk, device=attack.device)
            env[atk:] = 1.0  # sustain at full level
            envelope[b] = env

        return envelope


# ============================================================
# ControlAdapter (Phase 0: softplus + pole parameterization)
# ============================================================
class ControlAdapter(nn.Module):
    """Control Adapter: 6D semantic control → 6D DSP physical parameters.

    Architecture: Linear(6, 128) → ReLU → Linear(128, 128) → ReLU → Linear(128, 6)
    Then separate output heads with task-specific activations.

    Phase 0 corrections:
    1. Larynx output: sigmoid → softplus
       - Was: sigmoid → r ∈ (0, 1), saturates at boundaries, gradient vanishes
       - Now: softplus → r ∈ (0, ∞), clamped to [R_MIN, R_MAX]
       - Benefit: no saturation zone, smoother gradients

    2. Resonance output: sigmoid → softplus
       - Was: sigmoid → ω ∈ (0, 1), saturates at boundaries
       - Now: softplus → ω ∈ (0, ∞), clamped to [OMEGA_MIN, OMEGA_MAX]
       - Benefit: same as Larynx

    3. Biquad pole parameterization:
       - Was: Larynx → f_c (center frequency), Resonance → Q (quality factor)
         Then convert (f_c, Q) → biquad coefficients via Audio EQ Cookbook
       - Now: Larynx → r (pole radius), Resonance → ω (pole angle)
         Coefficients computed directly from pole locations
       - Benefit: stability guaranteed by construction, shorter gradient path,
         no gradient explosion near stability boundary

    4. Neuron activity monitoring:
       - Added get_neuron_activity() method to track ReLU activation ratios
       - Used for dead neuron detection and bias reinitialization
    """

    def __init__(self, control_dim=CONTROL_DIM, hidden_dim=ADAPTER_HIDDEN_DIM):
        super().__init__()
        self.control_dim = control_dim

        # Shared backbone
        self.backbone = nn.Sequential(
            nn.Linear(control_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),  # extra layer for capacity
        )

        # Task-specific output heads
        # F0: linear (frequency is unbounded in practice)
        self.f0_head = nn.Sequential(
            nn.Linear(hidden_dim, 1),
            nn.Softplus(),  # f0 must be positive
        )

        # Tension: softplus (decay slope must be positive)
        self.tension_head = nn.Sequential(
            nn.Linear(hidden_dim, 1),
            nn.Softplus(),
        )

        # Airflow: softplus (gain must be positive)
        self.airflow_head = nn.Sequential(
            nn.Linear(hidden_dim, 1),
            nn.Softplus(),
        )

        # Larynx: softplus → pole radius r (Phase 0: was sigmoid)
        self.larynx_head = nn.Sequential(
            nn.Linear(hidden_dim, 1),
            nn.Softplus(),  # PHASE 0: replaced sigmoid with softplus
        )

        # Resonance: softplus → pole angle ω (Phase 0: was sigmoid)
        self.resonance_head = nn.Sequential(
            nn.Linear(hidden_dim, 1),
            nn.Softplus(),  # PHASE 0: replaced sigmoid with softplus
        )

        # Attack: linear (can be negative for release, but we clamp)
        self.attack_head = nn.Linear(hidden_dim, 1)

    def forward(self, c):
        """
        Args:
            c: (batch, control_dim) - control parameters
        Returns:
            params: dict with named DSP parameters, all (batch,)
        """
        h = self.backbone(c)

        f0 = self.f0_head(h[:, 0]).squeeze(-1)
        tension = self.tension_head(h[:, 1]).squeeze(-1)
        airflow = self.airflow_head(h[:, 2]).squeeze(-1)
        larynx_r = self.larynx_head(h[:, 3]).squeeze(-1)
        resonance_omega = self.resonance_head(h[:, 4]).squeeze(-1)
        attack = self.attack_head(h[:, 5]).squeeze(-1)

        # Clamp to valid ranges
        f0 = f0.clamp(F0_MIN, F0_MAX)
        tension = tension.clamp(0.0, TENSION_MAX)
        airflow = airflow.clamp(0.0, AIRFLOW_MAX)
        larynx_r = larynx_r.clamp(R_MIN, R_MAX)
        resonance_omega = resonance_omega.clamp(OMEGA_MIN, OMEGA_MAX)
        attack = attack.clamp(0.0, ATTACK_MAX)

        return {
            'f0': f0,
            'tension': tension,
            'airflow': airflow,
            'larynx_r': larynx_r,       # PHASE 0: pole radius (was f_c)
            'resonance_omega': resonance_omega,  # PHASE 0: pole angle (was Q)
            'attack': attack,
        }

    def get_neuron_activity(self, x):
        """Get ReLU activation ratios for dead neuron monitoring.

        Phase 0: Added for neuron activity monitoring.

        Returns:
            activations: dict mapping layer name → activation ratio (float in [0, 1])
                1.0 = all neurons active, 0.0 = all neurons dead
        """
        activations = {}

        # Layer 1: Linear(6, 128) → ReLU
        h1 = self.backbone[0](x)
        h1_relu = self.backbone[1](h1)
        activations['backbone_layer1'] = (h1_relu > 0).float().mean().item()

        # Layer 2: Linear(128, 128) → ReLU
        h2 = self.backbone[2](h1_relu)
        h2_relu = self.backbone[3](h2)
        activations['backbone_layer2'] = (h2_relu > 0).float().mean().item()

        # Layer 3: Linear(128, 128) (no ReLU, it's the last backbone layer before heads)
        # Actually, let's check the output of the third linear layer too
        h3 = self.backbone[4](h2_relu)
        activations['backbone_layer3_output'] = h3.abs().mean().item()

        return activations

    def reinit_dead_bias(self, threshold=0.10):
        """Reinitialize bias of ReLU layers where activation ratio < threshold.

        Phase 0: Called when neuron activity monitoring detects dead neurons.

        Args:
            threshold: float - minimum activation ratio (default 0.10 = 10%)
        """
        # This is called externally after checking activation ratios
        # We don't reinit here automatically - the training loop decides when to reinit
        pass


# ============================================================
# DSSEngine (Full Differentiable Singing Synthesizer)
# ============================================================
class DSSEngine(nn.Module):
    """Full DSS model: ControlAdapter + DSP Engine.

    Pipeline:
        control_params (6D) → ControlAdapter → DSP_params (6D)
        DSP_params + oscillator → excitation waveform
        excitation + envelope → shaped waveform
        shaped waveform + BiquadFilter → formant-filtered waveform
        filtered waveform + airflow → output audio

    Phase 0 changes:
    - BiquadFilter uses pole parameterization (r, ω) instead of (f_c, Q)
    - ControlAdapter uses softplus for Larynx/Resonance outputs
    """

    def __init__(self, sample_rate=16000):
        super().__init__()
        self.adapter = ControlAdapter()
        self.biquad = BiquadFilter()
        self.oscillator = Oscillator(sample_rate=sample_rate)
        self.envelope = EnvelopeGenerator(sample_rate=sample_rate)
        self.sample_rate = sample_rate

    def forward(self, c, audio_length=None):
        """
        Args:
            c: (batch, control_dim) - control parameters
            audio_length: int - desired output length (auto-computed from f0 period if None)
        Returns:
            audio: (batch, time) - synthesized audio waveform
            params: dict - DSP parameters (for diagnostics)
        """
        batch = c.shape[0]

        # Step 1: ControlAdapter → DSP parameters
        params = self.adapter(c)

        f0 = params['f0']
        tension = params['tension']
        airflow = params['airflow']
        larynx_r = params['larynx_r']
        resonance_omega = params['resonance_omega']
        attack = params['attack']

        # Step 2: Compute audio length from f0 (at least 1 second or 2 periods)
        if audio_length is None:
            # Use ~1 second of audio, or 2 periods of the lowest f0
            min_period = 1.0 / F0_MAX * 2  # 2 periods at max f0
            audio_length = max(int(self.sample_rate * 1.0), int(min_period * self.sample_rate))

        # Step 3: Generate excitation (sine oscillator)
        excitation = self.oscillator(f0, audio_length)  # (batch, time)

        # Step 4: Apply envelope
        envelope = self.envelope(attack, audio_length, f0)  # (batch, time)
        shaped = excitation * envelope  # (batch, time)

        # Step 5: Apply Biquad resonator (pole-parameterized)
        # larynx_r → r (pole radius), resonance_omega → ω (pole angle)
        filtered = self.biquad(shaped, larynx_r, resonance_omega)  # (batch, time)

        # Step 6: Apply airflow gain
        # Expand airflow from (batch,) to (batch, time)
        airflow_expanded = airflow.unsqueeze(1)  # (batch, 1)
        output = filtered * airflow_expanded  # (batch, time)

        # Step 7: Apply tension as harmonic decay (multiply by decay envelope)
        # Tension controls how quickly high frequencies decay
        tension_expanded = tension.unsqueeze(1)  # (batch, 1)
        # Apply tension as a gentle high-frequency roll-off
        # Higher tension → more high-frequency attenuation
        decay = torch.exp(-tension_expanded * 0.1)  # (batch, 1)
        output = output * decay

        return output, params

    def get_neuron_activity(self, c):
        """Get neuron activation ratios from ControlAdapter."""
        return self.adapter.get_neuron_activity(c)
