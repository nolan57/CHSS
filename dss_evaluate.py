"""
DSS (Differentiable Singing Synthesizer) - Evaluation Script

Phase 0 corrections applied:
- Adapted to new output structure (r, ω instead of f_c, Q)
- Added Jacobian computation with pole parameterization
- Added diagnostic metrics for neuron activity and gradient health

Evaluation metrics:
1. F0 accuracy: MSE(f0_pred, f0_target)
2. Spectral distance: MSE(log mel spec)
3. Jacobian analysis:
   - σ_min(J): minimum singular value (sensitivity)
   - κ(J): condition number (identifiability)
   - Column cosine similarity (decoupling)
4. Neuron activity report: activation ratios per layer
5. Gradient norm report: per-module gradient norms
"""

import os
import json
import torch
import torch.nn as nn
from dss_model import DSSEngine
from dss_data import MelSpectrogram, SyntheticDataGenerator
from dss_config import (
    SAMPLE_RATE, CONTROL_DIM,
    JACOBIAN_BATCH_SIZE, JACOBIAN_EPS,
    F0_MIN, F0_MAX,
    R_MAX, R_MIN, OMEGA_MAX, OMEGA_MIN,
)


# ============================================================
# Jacobian Estimator (Finite Differences)
# ============================================================
class JacobianEstimator:
    """Estimate Jacobian matrix using central finite differences.

    J[i, j] = ∂output[i] / ∂control[j]

    For efficiency, we compute the Jacobian at the output level (audio waveform)
    and also at the DSP parameter level.
    """

    def __init__(self, model, eps=JACOBIAN_EPS, device='cpu'):
        self.model = model
        self.eps = eps
        self.device = device

    def compute_output_jacobian(self, c, audio_length=1024):
        """Compute Jacobian of audio output w.r.t. control parameters.

        J[t, d] = ∂audio[t] / ∂control[d]

        Args:
            c: (batch, control_dim) - control parameters
            audio_length: int - output length
        Returns:
            J: (batch, audio_length, control_dim) - Jacobian matrix
        """
        batch_size = c.shape[0]
        n_dims = c.shape[-1]
        J = torch.zeros(batch_size, audio_length, n_dims, device=self.device)

        for d in range(n_dims):
            # Positive perturbation
            c_plus = c.clone()
            c_plus[:, d] += self.eps

            # Negative perturbation
            c_minus = c.clone()
            c_minus[:, d] -= self.eps

            with torch.no_grad():
                output_plus, _ = self.model(c_plus, audio_length=audio_length)
                output_minus, _ = self.model(c_minus, audio_length=audio_length)

            # Central difference
            J[:, :, d] = (output_plus - output_minus) / (2 * self.eps)

        return J

    def compute_dsp_jacobian(self, c):
        """Compute Jacobian of DSP parameters w.r.t. control parameters.

        This measures how well the Control Adapter maps control → DSP.
        Ideally, this should be close to identity (or at least well-conditioned).

        Args:
            c: (batch, control_dim) - control parameters
        Returns:
            J_dsp: (batch, control_dim, control_dim) - DSP Jacobian
        """
        batch_size = c.shape[0]
        n_dims = c.shape[-1]
        J_dsp = torch.zeros(batch_size, n_dims, n_dims, device=self.device)

        # Get base DSP parameters
        with torch.no_grad():
            base_params = self.model.adapter(c)

        for d in range(n_dims):
            c_plus = c.clone()
            c_plus[:, d] += self.eps
            c_minus = c.clone()
            c_minus[:, d] -= self.eps

            with torch.no_grad():
                plus_params = self.model.adapter(c_plus)
                minus_params = self.model.adapter(c_minus)

            # Jacobian of DSP params wrt control
            for k in range(n_dims):
                J_dsp[:, d, k] = (plus_params[list(base_params.keys())[k]] -
                                  minus_params[list(base_params.keys())[k]]) / (2 * self.eps)

        return J_dsp

    def compute_feature_jacobian(self, c, mel_spec, audio_length=1024):
        """Compute Jacobian of mel spectrogram w.r.t. control parameters.

        This is the most meaningful Jacobian for the theory, as it measures
        how control parameters affect the perceptually-relevant acoustic features.

        Args:
            c: (batch, control_dim) - control parameters
            mel_spec: MelSpectrogram transform
            audio_length: int - output length
        Returns:
            J_mel: (batch, n_mels, time_frames, control_dim) - mel Jacobian
        """
        batch_size = c.shape[0]
        n_dims = c.shape[-1]

        # Get base output
        with torch.no_grad():
            base_output, _ = self.model(c, audio_length=audio_length)
            base_mel = mel_spec(base_output)
            base_shape = base_mel.shape

        J_mel = torch.zeros(batch_size, base_shape[1], base_shape[2], n_dims, device=self.device)

        for d in range(n_dims):
            c_plus = c.clone()
            c_plus[:, d] += self.eps
            c_minus = c.clone()
            c_minus[:, d] -= self.eps

            with torch.no_grad():
                output_plus, _ = self.model(c_plus, audio_length=audio_length)
                output_minus, _ = self.model(c_minus, audio_length=audio_length)

                mel_plus = mel_spec(output_plus)
                mel_minus = mel_spec(output_minus)

            J_mel[:, :, :, d] = (mel_plus - mel_minus) / (2 * self.eps)

        return J_mel


# ============================================================
# Jacobian Diagnostics
# ============================================================
def compute_jacobian_diagnostics(J, eps=JACOBIAN_EPS):
    """Compute diagnostic metrics from Jacobian matrix.

    Args:
        J: (batch, time, control_dim) or (batch, n_mels, time, control_dim) - Jacobian
    Returns:
        diagnostics: dict with Jacobian metrics
    """
    if J.dim() == 4:
        # (batch, n_mels, time, control_dim) → average over mel and time
        J_flat = J.reshape(J.shape[0], -1, J.shape[-1])
    else:
        # (batch, time, control_dim)
        J_flat = J

    batch_size = J_flat.shape[0]
    n_time = J_flat.shape[1]
    n_dims = J_flat.shape[-1]

    diagnostics = {}

    for b in range(batch_size):
        J_b = J_flat[b]  # (time, control_dim)

        # Compute J^T J (control_dim, control_dim)
        JtJ = torch.bmm(J_b.transpose(0, 1).unsqueeze(0), J_b.unsqueeze(0)).squeeze(0)

        # Singular values
        svals = torch.linalg.svdvals(JtJ)

        # Condition number (use only non-zero singular values)
        nonzero_svals = svals[svals > 1e-10]
        if len(nonzero_svals) > 1:
            cond_num = nonzero_svals.max() / nonzero_svals.min()
        else:
            cond_num = float('inf')

        # Minimum singular value
        min_sval = nonzero_svals.min() if len(nonzero_svals) > 0 else 0.0

        # Column-wise cosine similarity (off-diagonal of normalized J^T J)
        col_norms = JtJ.diag().sqrt()
        col_norms = col_norms.clamp(min=1e-10)
        norm_JtJ = JtJ / col_norms.unsqueeze(0) * col_norms.unsqueeze(1)
        # Zero out diagonal
        mask = ~torch.eye(n_dims, dtype=torch.bool, device=JtJ.device)
        cos_sims = norm_JtJ[mask].abs()

        diagnostics['min_singular_value'] = min_sval.item()
        diagnostics['condition_number'] = cond_num.item()
        diagnostics['cos_sim_max'] = cos_sims.max().item()
        diagnostics['cos_sim_mean'] = cos_sims.mean().item()
        diagnostics['rank'] = len(nonzero_svals)
        diagnostics['singular_values'] = nonzero_svals.tolist()

    return diagnostics


# ============================================================
# Evaluation Suite
# ============================================================
class EvaluationSuite:
    """Complete evaluation suite for DSS model.

    Phase 0: Adapted to pole parameterization (r, ω) and F0 direct loss.
    """

    def __init__(self, model, device='cpu', sample_rate=SAMPLE_RATE):
        self.model = model
        self.device = device
        self.mel_spec = MelSpectrogram(sample_rate=sample_rate)
        self.jac_estimator = JacobianEstimator(model, device=device)
        self.mse = nn.MSELoss()

    def evaluate_f0_accuracy(self, control_params):
        """Evaluate F0 prediction accuracy (Phase 0: direct parameter MSE).

        Args:
            control_params: dict - control parameters including 'f0' target
        Returns:
            f0_mse: float
            f0_mae: float
        """
        c = torch.stack([
            control_params['f0'],
            control_params['tension'],
            control_params['airflow'],
            control_params['larynx_r'],
            control_params['resonance_omega'],
            control_params['attack'],
        ], dim=-1).to(self.device)

        f0_target = control_params['f0'].to(self.device)

        with torch.no_grad():
            _, params = self.model(c)
            f0_pred = params['f0']

        f0_mse = self.mse(f0_pred, f0_target).item()
        f0_mae = self.mse(f0_pred, f0_target).sqrt().item()

        return f0_mse, f0_mae

    def evaluate_spectral_distance(self, audio_pred, audio_target):
        """Evaluate spectral distance between predicted and target audio.

        Args:
            audio_pred: (batch, time) - predicted audio
            audio_target: (batch, time) - target audio
        Returns:
            spectral_mse: float
        """
        spec_pred = self.mel_spec(audio_pred)
        spec_target = self.mel_spec(audio_target)
        return self.mse(spec_pred, spec_target).item()

    def evaluate_jacobian(self, control_params, audio_length=1024):
        """Evaluate Jacobian diagnostics.

        Phase 0: Uses pole parameterization (r, ω) instead of (f_c, Q).

        Args:
            control_params: dict - control parameters
            audio_length: int - output length for Jacobian estimation
        Returns:
            jac_diagnostics: dict - Jacobian metrics
        """
        c = torch.stack([
            control_params['f0'],
            control_params['tension'],
            control_params['airflow'],
            control_params['larynx_r'],
            control_params['resonance_omega'],
            control_params['attack'],
        ], dim=-1).to(self.device)

        J = self.jac_estimator.compute_output_jacobian(c, audio_length=audio_length)
        diagnostics = compute_jacobian_diagnostics(J)

        # Add batch-averaged metrics
        return diagnostics

    def evaluate_neuron_activity(self, control_params):
        """Evaluate neuron activity report.

        Phase 0: Added for dead neuron detection.

        Args:
            control_params: dict - control parameters
        Returns:
            activations: dict - activation ratios per layer
        """
        c = torch.stack([
            control_params['f0'],
            control_params['tension'],
            control_params['airflow'],
            control_params['larynx_r'],
            control_params['resonance_omega'],
            control_params['attack'],
        ], dim=-1).to(self.device)

        with torch.no_grad():
            activations = self.model.get_neuron_activity(c)

        return activations

    def evaluate_gradient_health(self, control_params, audio_target):
        """Evaluate gradient health diagnostics.

        Checks for gradient explosion/vanishing per module.

        Args:
            control_params: dict - control parameters
            audio_target: (batch, time) - target audio
        Returns:
            grad_diagnostics: dict - gradient metrics per module
        """
        c = torch.stack([
            control_params['f0'],
            control_params['tension'],
            control_params['airflow'],
            control_params['larynx_r'],
            control_params['resonance_omega'],
            control_params['attack'],
        ], dim=-1).to(self.device)

        audio_target = audio_target.to(self.device)

        # Forward pass
        audio_pred, params = self.model(c)

        # Compute loss (F0 direct MSE)
        loss = self.mse(params['f0'], c[:, 0])

        # Backward pass
        loss.backward()

        # Collect gradient norms per module
        grad_diagnostics = {}
        for name, param in self.model.named_parameters():
            if param.grad is not None:
                grad_diagnostics[name] = {
                    'norm': param.grad.norm().item(),
                    'mean': param.grad.abs().mean().item(),
                    'max': param.grad.abs().max().item(),
                }

        # Clear gradients
        self.model.zero_grad()

        return grad_diagnostics

    def full_evaluation(self, control_params, audio_target, audio_length=1024):
        """Run full evaluation suite.

        Args:
            control_params: dict - control parameters
            audio_target: (batch, time) - target audio
            audio_length: int - output length for Jacobian
        Returns:
            report: dict - complete evaluation report
        """
        report = {}

        # 1. F0 accuracy
        f0_mse, f0_mae = self.evaluate_f0_accuracy(control_params)
        report['f0_mse'] = f0_mse
        report['f0_mae'] = f0_mae

        # 2. Spectral distance
        c = torch.stack([
            control_params['f0'],
            control_params['tension'],
            control_params['airflow'],
            control_params['larynx_r'],
            control_params['resonance_omega'],
            control_params['attack'],
        ], dim=-1).to(self.device)

        with torch.no_grad():
            audio_pred, _ = self.model(c, audio_length=audio_target.shape[-1])

        spec_dist = self.evaluate_spectral_distance(audio_pred, audio_target)
        report['spectral_distance'] = spec_dist

        # 3. Jacobian diagnostics
        jac_diag = self.evaluate_jacobian(control_params, audio_length)
        report['jacobian'] = jac_diag

        # 4. Neuron activity
        neuron_act = self.evaluate_neuron_activity(control_params)
        report['neuron_activity'] = neuron_act

        # 5. Gradient health
        grad_diag = self.evaluate_gradient_health(control_params, audio_target)
        report['gradient_health'] = grad_diag

        return report


# ============================================================
# Main evaluation script
# ============================================================
if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Evaluate DSS model')
    parser.add_argument('--checkpoint', type=str, required=True, help='Path to checkpoint file')
    parser.add_argument('--device', type=str, default='cuda' if torch.cuda.is_available() else 'cpu')
    parser.add_argument('--audio-length', type=int, default=1024)
    parser.add_argument('--batch-size', type=int, default=1)
    parser.add_argument('--output', type=str, default='./eval_report.json')

    args = parser.parse_args()

    # Load model
    model = DSSEngine(sample_rate=SAMPLE_RATE)
    checkpoint = torch.load(args.checkpoint, map_location=args.device)
    model.load_state_dict(checkpoint['model_state'])
    model.to(args.device)
    model.eval()

    print(f"Loaded checkpoint from: {args.checkpoint}")
    print(f"Step: {checkpoint.get('step', 'N/A')}")
    print(f"Device: {args.device}")

    # Initialize evaluation suite
    eval_suite = EvaluationSuite(model, device=args.device)

    # Generate evaluation data
    data_gen = SyntheticDataGenerator(sample_rate=SAMPLE_RATE)
    audio_target, control_params, mel_target = data_gen.generate(batch_size=args.batch_size)

    # Run evaluation
    report = eval_suite.full_evaluation(control_params, audio_target, args.audio_length)

    # Print report
    print("\n" + "=" * 60)
    print("DSS EVALUATION REPORT")
    print("=" * 60)

    print(f"\n--- F0 Accuracy ---")
    print(f"  MSE: {report['f0_mse']:.6f}")
    print(f"  MAE: {report['f0_mae']:.6f}")

    print(f"\n--- Spectral Distance ---")
    print(f"  MSE: {report['spectral_distance']:.6f}")

    print(f"\n--- Jacobian Diagnostics ---")
    jac = report['jacobian']
    print(f"  Min singular value: {jac['min_singular_value']:.6f}")
    print(f"  Condition number: {jac['condition_number']:.4f}")
    print(f"  Rank: {jac['rank']}")
    print(f"  Max |cos similarity|: {jac['cos_sim_max']:.4f}")
    print(f"  Mean |cos similarity|: {jac['cos_sim_mean']:.4f}")
    print(f"  Singular values: {[f'{v:.4f}' for v in jac['singular_values']]}")

    print(f"\n--- Neuron Activity ---")
    for layer, ratio in report['neuron_activity'].items():
        status = "OK" if ratio >= 0.10 else "DEAD"
        print(f"  {layer}: {ratio:.4f} [{status}]")

    print(f"\n--- Gradient Health ---")
    for name, metrics in report['gradient_health'].items():
        print(f"  {name}: norm={metrics['norm']:.4f}, mean={metrics['mean']:.4f}, max={metrics['max']:.4f}")

    # Save report
    with open(args.output, 'w') as f:
        json.dump(report, f, indent=2, default=float)
    print(f"\nReport saved to: {args.output}")
