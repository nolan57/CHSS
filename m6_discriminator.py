"""M6.0 — Discriminator for adversarial residual training.

Architecture per docs/architecture/DSS_Architecture_v3.0.md §8 (M6.0-04):

    input [B, 1, N] y_real or y_fake
        |
        Conv1D stack with strided downsampling (progressive)
        |
        Per-frame logit [B, N_frames]
        |
        + Zbio projection (concatenated, broadcast to per-frame)
        |
        Project to scalar logit [B, 1]

Design requirements:
    - Strided Conv1D for temporal downsampling (similar to PatchGAN style)
    - Spectral normalization on each conv layer (prevents discriminator blow-up)
    - Zbio conditioning via concat at bottleneck + projection to per-frame
    - Output: scalar logit per sample (real vs fake)
    - No bias in conv layers (helps spectral norm stability)

Author: DSS Project
Date: 2026-09-09
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.nn.utils import spectral_norm
from typing import Tuple


class M6Discriminator(nn.Module):
    """M6.0 Discriminator with Zbio conditioning.
    
    Time-resolved discriminator that judges realism of audio frames
    while conditioning on style (Zbio). Uses spectral normalization
    for training stability.
    
    Architecture:
        - 5 strided Conv1D layers (kernel=5, stride=2)
        - Channel progression: 1 → 16 → 32 → 64 → 128 → 256
        - Spectral normalization on each conv
        - Zbio projection broadcast over time
        - Final conv to 1-channel logit
    
    Attributes:
        z_dim: Dimension of the Zbio conditioning vector
    
    Example:
        >>> discriminator = M6Discriminator(z_dim=32)
        >>> audio = torch.randn(4, 1, 16000)  # 1 second @ 16kHz
        >>> zbio = torch.randn(4, 32)  # Style conditioning
        >>> logits = discriminator(audio, zbio)  # [4]
    """
    
    def __init__(
        self,
        z_dim: int = 32,
        n_channels: int = 1,
        hidden_channels: int = 256
    ):
        """Initialize M6Discriminator.
        
        Args:
            z_dim: Dimension of Zbio conditioning vector
            n_channels: Number of input audio channels (default: 1 for mono)
            hidden_channels: Number of channels in the deepest layer
        """
        super().__init__()
        self.z_dim = z_dim
        self.n_channels = n_channels
        self.hidden_channels = hidden_channels
        
        # Audio encoder (downsampling) - no bias for spectral norm stability
        # Channel progression: 1 → 16 → 32 → 64 → 128 → 256
        self.audio_encoder = nn.Sequential(
            # Layer 1: 1 -> 16
            spectral_norm(nn.Conv1d(n_channels, 16, kernel_size=5, stride=2, padding=2, bias=False)),
            nn.LeakyReLU(0.2),
            # Layer 2: 16 -> 32
            spectral_norm(nn.Conv1d(16, 32, kernel_size=5, stride=2, padding=2, bias=False)),
            nn.LeakyReLU(0.2),
            # Layer 3: 32 -> 64
            spectral_norm(nn.Conv1d(32, 64, kernel_size=5, stride=2, padding=2, bias=False)),
            nn.LeakyReLU(0.2),
            # Layer 4: 64 -> 128
            spectral_norm(nn.Conv1d(64, 128, kernel_size=5, stride=2, padding=2, bias=False)),
            nn.LeakyReLU(0.2),
            # Layer 5: 128 -> 256
            spectral_norm(nn.Conv1d(128, hidden_channels, kernel_size=5, stride=2, padding=2, bias=False)),
            nn.LeakyReLU(0.2),
        )
        
        # Zbio projection: project z_dim -> hidden_channels, broadcast over time
        self.zbio_proj = nn.Linear(z_dim, hidden_channels)
        
        # Final conv to single logit (after concatenating audio features with zbio)
        self.final_conv = spectral_norm(
            nn.Conv1d(hidden_channels + hidden_channels, 1, kernel_size=3, padding=1, bias=False)
        )
    
    def forward(
        self,
        audio: torch.Tensor,
        zbio: torch.Tensor
    ) -> torch.Tensor:
        """Forward pass through discriminator.
        
        Args:
            audio: [B, 1, N] input audio (real or fake)
            zbio: [B, z_dim] style conditioning vector
        
        Returns:
            logit: [B] scalar logits per sample (positive = real, negative = fake)
        """
        # Encode audio through strided convolutions
        h = self.audio_encoder(audio)  # [B, hidden_channels, T_down]
        
        # Project Zbio and broadcast over time dimension
        z_proj = self.zbio_proj(zbio)  # [B, hidden_channels]
        z_proj = z_proj.unsqueeze(-1)  # [B, hidden_channels, 1]
        z_broadcast = z_proj.expand(-1, -1, h.shape[-1])  # [B, hidden_channels, T_down]
        
        # Concatenate audio features with Zbio projection
        h_cond = torch.cat([h, z_broadcast], dim=1)  # [B, 2*hidden_channels, T_down]
        
        # Project to single logit per temporal position
        logit = self.final_conv(h_cond)  # [B, 1, T_down]
        
        # Mean-pool over time to get scalar per sample
        return logit.mean(dim=[1, 2])  # [B]
    
    def forward_per_frame(
        self,
        audio: torch.Tensor,
        zbio: torch.Tensor
    ) -> torch.Tensor:
        """Forward pass returning per-frame logits (useful for PatchGAN-style analysis).
        
        Args:
            audio: [B, 1, N] input audio
            zbio: [B, z_dim] style conditioning
        
        Returns:
            logits: [B, T_down] per-frame logits
        """
        h = self.audio_encoder(audio)  # [B, hidden_channels, T_down]
        
        z_proj = self.zbio_proj(zbio)
        z_proj = z_proj.unsqueeze(-1)
        z_broadcast = z_proj.expand(-1, -1, h.shape[-1])
        
        h_cond = torch.cat([h, z_broadcast], dim=1)
        logit = self.final_conv(h_cond)  # [B, 1, T_down]
        
        return logit.squeeze(1)  # [B, T_down]
    
    def loss_real(self, real_audio: torch.Tensor, zbio: torch.Tensor) -> torch.Tensor:
        """Compute discriminator loss on real audio.
        
        The discriminator wants high logits for real audio.
        Loss = -mean(logits) encourages logits → +∞ for real.
        
        Args:
            real_audio: [B, 1, N] real audio samples
            zbio: [B, z_dim] style conditioning
        
        Returns:
            Scalar loss value
        """
        return -self.forward(real_audio, zbio).mean()
    
    def loss_fake(self, fake_audio: torch.Tensor, zbio: torch.Tensor) -> torch.Tensor:
        """Compute discriminator loss on fake audio.
        
        The discriminator wants low logits for fake audio.
        Loss = +mean(logits) encourages logits → -∞ for fake.
        
        Args:
            fake_audio: [B, 1, N] fake/generated audio samples
            zbio: [B, z_dim] style conditioning
        
        Returns:
            Scalar loss value
        """
        return self.forward(fake_audio, zbio).mean()
    
    def loss_hinge_real(self, real_audio: torch.Tensor, zbio: torch.Tensor) -> torch.Tensor:
        """Hinge loss for real samples (more stable than sigmoid).
        
        Loss = max(0, 1 - D(x))^T * 1 encourages D(x) > 1.
        
        Args:
            real_audio: [B, 1, N] real audio samples
            zbio: [B, z_dim] style conditioning
        
        Returns:
            Scalar loss value
        """
        logits = self.forward(real_audio, zbio)
        return F.relu(1.0 - logits).mean()
    
    def loss_hinge_fake(self, fake_audio: torch.Tensor, zbio: torch.Tensor) -> torch.Tensor:
        """Hinge loss for fake samples.
        
        Loss = max(0, 1 + D(G(z)))^T * 1 encourages D(G(z)) < 1.
        
        Args:
            fake_audio: [B, 1, N] fake/generated audio samples
            zbio: [B, z_dim] style conditioning
        
        Returns:
            Scalar loss value
        """
        logits = self.forward(fake_audio, zbio)
        return F.relu(1.0 + logits).mean()
    
    def gradient_penalty(
        self,
        real: torch.Tensor,
        fake: torch.Tensor,
        zbio: torch.Tensor,
        lambda_gp: float = 10.0
    ) -> torch.Tensor:
        """WGAN-GP gradient penalty for Lipschitz constraint.
        
        Interpolates between real and fake samples, then penalizes
        gradients that deviate from norm=1.
        
        Args:
            real: [B, 1, N] real audio samples
            fake: [B, 1, N] fake/generated audio samples
            zbio: [B, z_dim] style conditioning (uses zeros for interpolation)
            lambda_gp: Weight for gradient penalty term
        
        Returns:
            Scalar gradient penalty loss
        """
        batch_size = real.shape[0]
        
        # Generate random interpolation coefficients
        alpha = torch.rand(batch_size, 1, 1, device=real.device)
        
        # Interpolate between real and fake
        interp = alpha * real + (1.0 - alpha) * fake
        interp.requires_grad_(True)
        
        # Compute discriminator output for interpolated samples
        # Use zeros for zbio to make gradient computation cleaner
        if zbio.shape[0] != batch_size:
            zbio = torch.zeros(batch_size, self.z_dim, device=real.device)
        d_interp = self.forward(interp, zbio)
        
        # Compute gradients of output w.r.t. input
        grads = torch.autograd.grad(
            outputs=d_interp.sum(),
            inputs=interp,
            create_graph=True,
            retain_graph=True,
            only_inputs=True
        )[0]
        
        # Gradient penalty: (||grad||_2 - 1)^2
        grad_norm = grads.norm(2, dim=[1, 2])  # [B]
        penalty = ((grad_norm - 1.0) ** 2).mean()
        
        return lambda_gp * penalty
    
    def compute_accuracy(
        self,
        real_audio: torch.Tensor,
        fake_audio: torch.Tensor,
        zbio: torch.Tensor
    ) -> Tuple[float, float, float]:
        """Compute discriminator accuracy at distinguishing real from fake.
        
        Args:
            real_audio: [B, 1, N] real audio samples
            fake_audio: [B, 1, N] fake/generated audio samples
            zbio: [B, z_dim] style conditioning
        
        Returns:
            Tuple of (overall_accuracy, real_accuracy, fake_accuracy)
        """
        self.eval()
        with torch.no_grad():
            real_logits = self.forward(real_audio, zbio)
            fake_logits = self.forward(fake_audio, zbio)
        
        # Real samples should have positive logits, fake should have negative
        real_correct = (real_logits > 0).float().mean().item()
        fake_correct = (fake_logits < 0).float().mean().item()
        overall_correct = (
            (real_logits > 0).float().sum() + (fake_logits < 0).float().sum()
        ) / (2 * real_logits.shape[0])
        
        return overall_correct, real_correct, fake_correct
    
    def gradient_penalty_spectral(self) -> torch.Tensor:
        """Compute spectral norm penalty (alternative to WGAN-GP).
        
        Penalizes the deviation of spectral norm from 1 for each layer.
        This is a simpler alternative to gradient penalty that doesn't
        require computing gradients w.r.t. input.
        
        Returns:
            Scalar spectral penalty loss
        """
        penalty = 0.0
        for m in self.modules():
            if isinstance(m, nn.Conv1d) and m.kernel_size[0] > 1:
                # Get the weight matrix and compute its spectral norm
                weight = m.weight.data
                # Approximate spectral norm via singular value decomposition
                try:
                    _, s, _ = torch.svd(weight.view(weight.shape[0], -1))
                    spectral_norm_val = s[0]
                    penalty = penalty + ((spectral_norm_val - 1.0) ** 2)
                except:
                    pass
        return penalty


def discriminator_loss(
    discriminator: M6Discriminator,
    real_audio: torch.Tensor,
    fake_audio: torch.Tensor,
    zbio: torch.Tensor,
    use_hinge: bool = True,
    gradient_penalty: bool = True,
    lambda_gp: float = 10.0
) -> Tuple[torch.Tensor, dict]:
    """Compute total discriminator loss with optional gradient penalty.
    
    Args:
        discriminator: M6Discriminator instance
        real_audio: [B, 1, N] real audio samples
        fake_audio: [B, 1, N] fake/generated audio samples
        zbio: [B, z_dim] style conditioning
        use_hinge: Whether to use hinge loss (default True, more stable)
        gradient_penalty: Whether to add gradient penalty
        lambda_gp: Weight for gradient penalty
    
    Returns:
        Tuple of (total_loss, loss_dict)
    """
    if use_hinge:
        loss_real = discriminator.loss_hinge_real(real_audio, zbio)
        loss_fake = discriminator.loss_hinge_fake(fake_audio, zbio)
    else:
        loss_real = discriminator.loss_real(real_audio, zbio)
        loss_fake = discriminator.loss_fake(fake_audio, zbio)
    
    total_loss = loss_real + loss_fake
    
    loss_dict = {
        "d_loss_real": loss_real.item(),
        "d_loss_fake": loss_fake.item(),
        "d_loss_total": total_loss.item(),
    }
    
    if gradient_penalty:
        gp = discriminator.gradient_penalty(real_audio, fake_audio, zbio, lambda_gp)
        total_loss = total_loss + gp
        loss_dict["d_gradient_penalty"] = gp.item()
        loss_dict["d_loss_with_gp"] = total_loss.item()
    
    return total_loss, loss_dict


# =============================================================================
# SANITY TEST
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("M6.0 Discriminator Sanity Test")
    print("=" * 60)
    
    # Configuration
    z_dim = 32
    n_samples = 4
    audio_len = 16000  # 1 second @ 16kHz
    
    # Initialize discriminator
    D = M6Discriminator(z_dim=z_dim)
    n_params = sum(p.numel() for p in D.parameters())
    print(f"\nDiscriminator parameters: {n_params:,}")
    print(f"  Audio encoder: 5 Conv1D layers with spectral normalization")
    print(f"  Channel progression: 1 → 16 → 32 → 64 → 128 → 256")
    print(f"  Zbio projection: {z_dim} → 256")
    
    # Create random test data
    audio_real = torch.randn(n_samples, 1, audio_len) * 0.1
    audio_fake = torch.randn(n_samples, 1, audio_len) * 0.1
    zbio = torch.randn(n_samples, z_dim)
    
    # Test forward pass
    print(f"\n[1] Forward Pass Test")
    print("-" * 40)
    D.eval()
    with torch.no_grad():
        logit_real = D(audio_real, zbio)
        logit_fake = D(audio_fake, zbio)
    
    print(f"  Input shape:  audio={audio_real.shape}, zbio={zbio.shape}")
    print(f"  Real logits:  {logit_real.shape} → mean: {logit_real.mean().item():.4f}")
    print(f"  Fake logits:  {logit_fake.shape} → mean: {logit_fake.mean().item():.4f}")
    
    # Test per-frame forward
    print(f"\n[2] Per-Frame Forward Test")
    print("-" * 40)
    with torch.no_grad():
        logits_frame = D.forward_per_frame(audio_real, zbio)
    print(f"  Per-frame logits: {logits_frame.shape}")
    print(f"  (downsampled from {audio_len} to {logits_frame.shape[1]} frames)")
    
    # Test gradient flow
    print(f"\n[3] Gradient Flow Test")
    print("-" * 40)
    D.train()
    audio_test = torch.randn(2, 1, audio_len, requires_grad=False)
    zbio_test = torch.randn(2, z_dim)
    logit = D(audio_test, zbio_test)
    loss = -logit.mean()  # Maximize logits
    loss.backward()
    
    has_grad = all(
        p.grad is not None and torch.isfinite(p.grad).all()
        for p in D.parameters() if p.requires_grad
    )
    grad_count = sum(1 for p in D.parameters() if p.grad is not None)
    print(f"  Parameters with gradients: {grad_count}/{len(list(D.parameters()))}")
    print(f"  Gradient flow test: {'PASS ✓' if has_grad else 'FAIL ✗'}")
    
    # Clear gradients
    D.zero_grad()
    
    # Test loss functions
    print(f"\n[4] Loss Functions Test")
    print("-" * 40)
    audio_r = torch.randn(4, 1, 16000) * 0.1
    audio_f = torch.randn(4, 1, 16000) * 0.1
    zb = torch.randn(4, z_dim)
    
    # Standard loss
    loss_real = D.loss_real(audio_r, zb)
    loss_fake = D.loss_fake(audio_f, zb)
    print(f"  Standard loss_real: {loss_real.item():.4f}")
    print(f"  Standard loss_fake: {loss_fake.item():.4f}")
    
    # Hinge loss
    hinge_real = D.loss_hinge_real(audio_r, zb)
    hinge_fake = D.loss_hinge_fake(audio_f, zb)
    print(f"  Hinge loss_real: {hinge_real.item():.4f}")
    print(f"  Hinge loss_fake: {hinge_fake.item():.4f}")
    
    # Test gradient penalty
    print(f"\n[5] Gradient Penalty Test")
    print("-" * 40)
    gp = D.gradient_penalty(audio_r, audio_f, zb)
    print(f"  Gradient penalty: {gp.item():.4f}")
    print(f"  (should be ~0-10 for reasonable inputs)")
    
    # Test discriminator loss helper
    print(f"\n[6] Discriminator Loss Helper Test")
    print("-" * 40)
    D.zero_grad()
    total_loss, loss_dict = discriminator_loss(
        D, audio_r, audio_f, zb,
        use_hinge=True,
        gradient_penalty=True
    )
    total_loss.backward()
    print(f"  Total loss: {loss_dict['d_loss_with_gp']:.4f}")
    print(f"  Components: real={loss_dict['d_loss_real']:.4f}, "
          f"fake={loss_dict['d_loss_fake']:.4f}, "
          f"gp={loss_dict['d_gradient_penalty']:.4f}")
    
    # Test accuracy computation
    print(f"\n[7] Accuracy Computation Test")
    print("-" * 40)
    overall_acc, real_acc, fake_acc = D.compute_accuracy(audio_r, audio_f, zb)
    print(f"  Overall accuracy: {overall_acc:.2%}")
    print(f"  Real accuracy: {real_acc:.2%} (should be ~50% for random)")
    print(f"  Fake accuracy: {fake_acc:.2%} (should be ~50% for random)")
    
    # Test spectral normalization
    print(f"\n[8] Spectral Normalization Check")
    print("-" * 40)
    spectral_modules = sum(
        1 for m in D.modules()
        if hasattr(m, 'weight') and hasattr(m, 'weight_v')  # SN adds weight_v and weight_bar
    )
    print(f"  Spectral norm layers: {spectral_modules}")
    
    # Device transfer test
    print(f"\n[9] Device Transfer Test")
    print("-" * 40)
    if torch.cuda.is_available():
        D_cuda = M6Discriminator(z_dim=z_dim).cuda()
        audio_cuda = audio_r.cuda()
        zbio_cuda = zb.cuda()
        with torch.no_grad():
            logits = D_cuda(audio_cuda, zbio_cuda)
        print(f"  CUDA test: {'PASS ✓' if logits.device.type == 'cuda' else 'FAIL ✗'}")
        del D_cuda
        torch.cuda.empty_cache()
    else:
        print(f"  CUDA not available, skipping GPU test")
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"  Parameters: {n_params:,}")
    print(f"  Input: [B, 1, {audio_len}] audio + [B, {z_dim}] zbio")
    print(f"  Output: [B] scalar logits")
    print(f"  Spectral norm: ENABLED")
    print(f"  Zbio conditioning: CONCAT at bottleneck")
    print(f"\n✅ Discriminator ready for adversarial training")
