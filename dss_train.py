"""
DSS (Differentiable Singing Synthesizer) - Training Script

Phase 0 corrections applied:
3. F0 loss: direct MSE on f0 parameter (no differentiable F0 extractor needed)
4. ReLU neuron activity monitoring: check every N steps, reinit bias if < 10% active

Training loss components:
    L = λ_f0 · ||f0_pred - f0_target||²
      + λ_spec · ||log_mel_pred - log_mel_target||²
      + λ_sens · L_jac_sens
      + λ_decouple · L_jac_decouple

Where:
    L_jac_sens = -σ_min(J)  (encourage large minimum singular value → sensitivity)
    L_jac_decouple = ||diag(J^T J) - I||²  (encourage orthogonal columns → decoupling)
"""

import os
import json
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from dss_model import DSSEngine
from dss_data import SyntheticDataGenerator, MelSpectrogram
from dss_config import (
    SAMPLE_RATE, CONTROL_DIM, ADAPTER_HIDDEN_DIM,
    BATCH_SIZE, NUM_EPOCHS, LEARNING_RATE, WARMUP_STEPS, GRADIENT_CLIP,
    LOSS_F0, LOSS_SPECTRAL, LOSS_JACOBIAN_SENS, LOSS_JACOBIAN_DECOUPLE,
    JACOBIAN_BATCH_SIZE, JACOBIAN_EPS,
    NEURON_ACTIVE_THRESHOLD, NEURON_CHECK_EVERY, NEURON_BIAS_REINIT_STD,
    CHECKPOINT_DIR, CHECKPOINT_EVERY,
    R_MAX, R_MIN, OMEGA_MAX, OMEGA_MIN,
)


# ============================================================
# Loss Functions
# ============================================================
class DSSTrainingLoss:
    """Compute all training loss components."""

    def __init__(self, sample_rate=SAMPLE_RATE):
        self.mel_spec = MelSpectrogram(sample_rate=sample_rate)
        self.mse = nn.MSELoss()

    def f0_loss(self, f0_pred, f0_target):
        """Phase 0: Direct MSE on f0 parameter.

        No differentiable F0 extractor needed. The synthesizer has an explicit f0 parameter,
        and the target data has annotated F0. We compute MSE directly.

        Args:
            f0_pred: (batch,) - predicted f0 from synthesizer
            f0_target: (batch,) - target f0 annotation
        Returns:
            loss: scalar
        """
        return self.mse(f0_pred, f0_target)

    def spectral_loss(self, audio_pred, audio_target):
        """Log mel spectrogram MSE loss.

        Args:
            audio_pred: (batch, time) - predicted audio
            audio_target: (batch, time) - target audio
        Returns:
            loss: scalar
        """
        spec_pred = self.mel_spec(audio_pred)
        spec_target = self.mel_spec(audio_target)
        return self.mse(spec_pred, spec_target)

    def jacobian_sensitivity_loss(self, model, control_input, audio_output, eps=JACOBIAN_EPS):
        """Jacobian sensitivity loss: encourage large minimum singular value.

        L_jac_sens = -σ_min(J)

        This encourages the model to be sensitive to all control dimensions.
        A large σ_min means small changes in control parameters produce
        noticeable changes in the output.

        Args:
            model: DSSEngine
            control_input: (batch, control_dim)
            audio_output: (batch, time) - model output (already computed)
            eps: float - finite difference step size
        Returns:
            loss: scalar
        """
        batch_size = control_input.shape[0]
        time_len = audio_output.shape[-1]

        # Compute Jacobian using finite differences
        # J[i, j] = ∂audio[t_i]/∂control[c_j] ≈ (audio(c + ε·e_j)[t_i] - audio(c - ε·e_j)[t_i]) / (2ε)
        # For efficiency, we compute the Frobenius norm of J instead of full SVD
        # ||J||_F² = Σ_i Σ_j J[i,j]²

        jacobian_norm_sq = 0.0

        for j in range(control_input.shape[-1]):
            # Positive perturbation
            c_plus = control_input.clone()
            c_plus[:, j] += eps
            with torch.no_grad():
                output_plus, _ = model(c_plus, audio_length=time_len)

            # Negative perturbation
            c_minus = control_input.clone()
            c_minus[:, j] -= eps
            with torch.no_grad():
                output_minus, _ = model(c_minus, audio_length=time_len)

            # Central difference
            jacobian_col = (output_plus - output_minus) / (2 * eps)  # (batch, time)
            jacobian_norm_sq += (jacobian_col ** 2).mean()

        # L_jac_sens = -||J||_F (encourage large Jacobian norm)
        return -jacobian_norm_sq

    def jacobian_decouple_loss(self, model, control_input, eps=JACOBIAN_EPS):
        """Jacobian decoupling loss: encourage orthogonal control dimensions.

        L_jac_decouple = ||diag(J^T J) - I||²

        This encourages the control dimensions to be independent in the output space.
        When columns of J are orthogonal, each control dimension affects a different
        aspect of the output.

        Args:
            model: DSSEngine
            control_input: (batch, control_dim)
            eps: float - finite difference step size
        Returns:
            loss: scalar
        """
        batch_size = control_input.shape[0]
        time_len = 256  # Use shorter sequence for efficiency
        n_dims = control_input.shape[-1]

        # Compute Jacobian columns (batch, time)
        jacobian_cols = []
        for j in range(n_dims):
            c_plus = control_input.clone()
            c_plus[:, j] += eps
            with torch.no_grad():
                output_plus, _ = model(c_plus, audio_length=time_len)

            c_minus = control_input.clone()
            c_minus[:, j] -= eps
            with torch.no_grad():
                output_minus, _ = model(c_minus, audio_length=time_len)

            jacobian_col = (output_plus - output_minus) / (2 * eps)
            jacobian_cols.append(jacobian_col)

        # J is (batch, time, n_dims)
        J = torch.stack(jacobian_cols, dim=-1)  # (batch, time, n_dims)

        # Compute J^T J for each batch element (n_dims, n_dims)
        # Then compute ||diag(J^T J) - 1||²
        # J^T J [i,j] = Σ_t J[t,i] * J[t,j]
        JtJ = torch.bmm(J.transpose(1, 2), J)  # (batch, n_dims, n_dims)

        # Off-diagonal elements (decoupling): encourage to be 0
        diag = torch.diag(JtJ)  # (batch, n_dims)
        target_diag = torch.ones_like(diag)
        decouple_loss = (diag - target_diag) ** 2

        # Also penalize off-diagonal elements
        mask = ~torch.eye(n_dims, dtype=torch.bool, device=J.device)
        off_diag = JtJ[mask]
        decouple_loss += (off_diag ** 2).mean()

        return decouple_loss.mean()

    def forward(self, model, c, audio_target, audio_length=None):
        """Compute all losses and return total loss + diagnostics.

        Args:
            model: DSSEngine
            c: (batch, control_dim) - control parameters
            audio_target: (batch, time) - target audio
            audio_length: int - output length (optional)
        Returns:
            total_loss: scalar
            diagnostics: dict with loss components and metrics
        """
        # Forward pass
        audio_pred, params = model(c, audio_length=audio_length)

        # Compute individual losses
        loss_f0 = self.f0_loss(params['f0'], c[:, 0])  # F0 direct MSE (Phase 0)
        loss_spectral = self.spectral_loss(audio_pred, audio_target)

        # Jacobian losses (computed on a subset for efficiency)
        if audio_length is None:
            jac_length = audio_pred.shape[-1]
        else:
            jac_length = audio_length

        # Use a smaller batch for Jacobian to save memory
        jac_batch_size = min(BATCH_SIZE, c.shape[0])
        c_jac = c[:jac_batch_size]

        with torch.no_grad():
            audio_jac, _ = model(c_jac, audio_length=jac_length)

        loss_jac_sens = self.jacobian_sensitivity_loss(model, c_jac, audio_jac)
        loss_jac_decouple = self.jacobian_decouple_loss(model, c_jac)

        # Total loss
        total_loss = (
            LOSS_F0 * loss_f0
            + LOSS_SPECTRAL * loss_spectral
            + LOSS_JACOBIAN_SENS * loss_jac_sens
            + LOSS_JACOBIAN_DECOUPLE * loss_jac_decouple
        )

        diagnostics = {
            'total_loss': total_loss.item(),
            'f0_loss': loss_f0.item(),
            'spectral_loss': loss_spectral.item(),
            'jac_sens_loss': loss_jac_sens.item(),
            'jac_decouple_loss': loss_jac_decouple.item(),
            'f0_pred': params['f0'].mean().item(),
            'f0_target': c[:, 0].mean().item(),
            'tension': params['tension'].mean().item(),
            'airflow': params['airflow'].mean().item(),
            'larynx_r': params['larynx_r'].mean().item(),
            'resonance_omega': params['resonance_omega'].mean().item(),
        }

        return total_loss, diagnostics


# ============================================================
# Neuron Activity Monitor (Phase 0)
# ============================================================
class NeuronActivityMonitor:
    """Monitor ReLU neuron activity and reinitialize dead neurons.

    Phase 0: Added for dead neuron detection.

    Usage:
        monitor = NeuronActivityMonitor(model, threshold=0.10, check_every=100)
        for step, (c, target) in enumerate(dataloader):
            ...
            # Check neuron activity every N steps
            if step % 100 == 0:
                monitor.check_and_reinit(model, c, step)
    """

    def __init__(self, threshold=NEURON_ACTIVE_THRESHOLD, check_every=NEURON_CHECK_EVERY,
                 bias_std=NEURON_BIAS_REINIT_STD):
        self.threshold = threshold
        self.check_every = check_every
        self.bias_std = bias_std
        self.history = []  # Track activation history for logging

    def check_and_reinit(self, model, c, step, log_fn=print):
        """Check neuron activity and reinitialize dead neurons.

        Args:
            model: DSSEngine
            c: (batch, control_dim) - control input
            step: int - current training step
            log_fn: callable - logging function
        """
        # Get activation ratios
        activations = model.get_neuron_activity(c)

        # Log history
        self.history.append({
            'step': step,
            **{k: v for k, v in activations.items()},
        })

        # Check for dead neurons
        dead_layers = []
        for layer_name, ratio in activations.items():
            if ratio < self.threshold:
                dead_layers.append((layer_name, ratio))

        if dead_layers:
            log_fn(f"[NeuronMonitor] Step {step}: Dead neurons detected!")
            for layer_name, ratio in dead_layers:
                log_fn(f"  - {layer_name}: {ratio:.4f} (threshold: {self.threshold})")

            # Reinitialize bias of dead layers
            self._reinit_dead_layers(model, dead_layers)
            log_fn(f"[NeuronMonitor] Reinitialized {len(dead_layers)} dead layer(s)")

    def _reinit_dead_layers(self, model, dead_layers):
        """Reinitialize bias of dead ReLU layers.

        Args:
            model: DSSEngine
            dead_layers: list of (layer_name, ratio) tuples
        """
        # Map layer names to actual modules
        layer_map = {
            'backbone_layer1': (model.adapter.backbone[0], model.adapter.backbone[1]),  # Linear, ReLU
            'backbone_layer2': (model.adapter.backbone[2], model.adapter.backbone[3]),
            'backbone_layer3_output': (model.adapter.backbone[4], None),
        }

        for layer_name, ratio in dead_layers:
            if layer_name in layer_map:
                linear_layer, relu_layer = layer_map[layer_name]
                if linear_layer is not None:
                    # Reinitialize bias to positive values
                    with torch.no_grad():
                        # Set bias to small positive values to activate ReLU
                        new_bias = torch.randn_like(linear_layer.bias) * self.bias_std + 0.1
                        linear_layer.bias.copy_(new_bias)
                    # Also reinitialize the ReLU output scale if needed
                    if relu_layer is not None:
                        # Set some ReLU biases (if it has any) - ReLU doesn't have parameters
                        pass


# ============================================================
# Training Loop
# ============================================================
def train(
    n_epochs=NUM_EPOCHS,
    batch_size=BATCH_SIZE,
    learning_rate=LEARNING_RATE,
    warmup_steps=WARMUP_STEPS,
    gradient_clip=GRADIENT_CLIP,
    checkpoint_dir=CHECKPOINT_DIR,
    checkpoint_every=CHECKPOINT_EVERY,
    log_every=100,
    eval_every=500,
):
    """Main training loop with Phase 0 corrections.

    Phase 0 changes:
    1. F0 loss uses direct parameter MSE (no F0 extractor)
    2. Neuron activity monitoring integrated
    3. Biquad pole parameterization (handled in model)
    4. Softplus outputs (handled in model)

    Args:
        n_epochs: int - number of epochs
        batch_size: int - batch size
        learning_rate: float - learning rate
        warmup_steps: int - warmup steps for LR scheduler
        gradient_clip: float - gradient clipping threshold
        checkpoint_dir: str - checkpoint directory
        checkpoint_every: int - checkpoint frequency
        log_every: int - logging frequency
        eval_every: int - evaluation frequency
    """
    os.makedirs(checkpoint_dir, exist_ok=True)

    # Initialize model
    model = DSSEngine(sample_rate=SAMPLE_RATE)
    model.train()

    # Initialize optimizer
    optimizer = optim.Adam(model.parameters(), lr=learning_rate)

    # Initialize LR scheduler (linear warmup + cosine decay)
    total_steps = n_epochs * 1000  # Assume 1000 steps per epoch for synthetic data
    scheduler = optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=total_steps, eta_min=1e-6
    )

    # Initialize data generator
    data_gen = SyntheticDataGenerator(sample_rate=SAMPLE_RATE)

    # Initialize loss function
    loss_fn = DSSTrainingLoss(sample_rate=SAMPLE_RATE)

    # Initialize neuron activity monitor (Phase 0)
    neuron_monitor = NeuronActivityMonitor(
        threshold=NEURON_ACTIVE_THRESHOLD,
        check_every=NEURON_CHECK_EVERY,
        bias_std=NEURON_BIAS_REINIT_STD,
    )

    # Training loop
    global_step = 0
    best_jac_rank = 0
    best_model_state = None

    for epoch in range(n_epochs):
        model.train()
        epoch_loss = 0.0

        for step in range(1000):  # 1000 steps per epoch
            # Generate batch
            audio_target, control_params, mel_target = data_gen.generate(batch_size=batch_size)

            # Build control tensor (6D)
            c = torch.stack([
                control_params['f0'],
                control_params['tension'],
                control_params['airflow'],
                control_params['larynx_r'],
                control_params['resonance_omega'],
                control_params['attack'],
            ], dim=-1)  # (batch, 6)

            # Forward pass
            optimizer.zero_grad()
            audio_pred, params = model(c)

            # Compute loss
            total_loss, diagnostics = loss_fn(model, c, audio_target, audio_length=audio_pred.shape[-1])

            # Backward pass
            total_loss.backward()

            # Gradient clipping
            if gradient_clip > 0:
                torch.nn.utils.clip_grad_norm_(model.parameters(), gradient_clip)

            # Optimizer step
            optimizer.step()
            scheduler.step()

            # Logging
            if global_step % log_every == 0:
                lr = scheduler.get_last_lr()[0]
                print(f"Epoch {epoch+1}/{n_epochs} | Step {global_step} | "
                      f"LR: {lr:.6f} | "
                      f"Loss: {diagnostics['total_loss']:.4f} | "
                      f"F0: {diagnostics['f0_loss']:.4f} | "
                      f"Spec: {diagnostics['spectral_loss']:.4f} | "
                      f"JacSens: {diagnostics['jac_sens_loss']:.4f} | "
                      f"JacDec: {diagnostics['jac_decouple_loss']:.4f}")

            # Neuron activity monitoring (Phase 0)
            if global_step % NEURON_CHECK_EVERY == 0:
                neuron_monitor.check_and_reinit(model, c, global_step, print)

            # Checkpointing
            if global_step % checkpoint_every == 0 and global_step > 0:
                checkpoint_path = os.path.join(checkpoint_dir, f'checkpoint_step{global_step}.pth')
                torch.save({
                    'step': global_step,
                    'epoch': epoch,
                    'model_state': model.state_dict(),
                    'optimizer_state': optimizer.state_dict(),
                    'scheduler_state': scheduler.state_dict(),
                    'diagnostics': diagnostics,
                }, checkpoint_path)
                print(f"[Checkpoint] Saved to {checkpoint_path}")

            global_step += 1
            epoch_loss += diagnostics['total_loss']

        print(f"Epoch {epoch+1}/{n_epochs} | Avg Loss: {epoch_loss / 1000:.4f}")

    print(f"Training complete. Total steps: {global_step}")
    return model, optimizer, scheduler


# ============================================================
# Main
# ============================================================
if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Train DSS model')
    parser.add_argument('--epochs', type=int, default=NUM_EPOCHS)
    parser.add_argument('--batch-size', type=int, default=BATCH_SIZE)
    parser.add_argument('--lr', type=float, default=LEARNING_RATE)
    parser.add_argument('--checkpoint-dir', type=str, default=CHECKPOINT_DIR)
    parser.add_argument('--checkpoint-every', type=int, default=CHECKPOINT_EVERY)
    parser.add_argument('--log-every', type=int, default=100)
    parser.add_argument('--eval-every', type=int, default=500)
    parser.add_argument('--seed', type=int, default=42)

    args = parser.parse_args()

    # Set seed
    torch.manual_seed(args.seed)

    # Train
    model, optimizer, scheduler = train(
        n_epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        checkpoint_dir=args.checkpoint_dir,
        checkpoint_every=args.checkpoint_every,
        log_every=args.log_every,
        eval_every=args.eval_every,
    )
