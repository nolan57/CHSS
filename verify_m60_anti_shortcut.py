"""
M6.0-08 Anti-Shortcut Validation Framework
==========================================

This module validates that M6.0-ResNet doesn't take shortcuts when learning
to correct DSS engine output. It implements four key tests:

1. Identity Collapse Test: Detects if output ≈ input (model copies DSS output)
2. Zbio Sensitivity Test: Detects if correction ignores Zbio conditioning
3. Residual Magnitude Test: Detects if residual is zero or destabilizing
4. Conditional Independence Test: Detects if residual is conditionally 
   independent of Zbio given (dss_output, ground_truth)

From docs/checklists/Project_Causality_M5_M6_Execution_Checklist.md (M6.0-08):
"anti-shortcut mechanism validation — the residual renderer must learn genuine
residual features, not shortcuts that copy the DSS output or ignore Zbio context."

Usage:
    python verify_m60_anti_shortcut.py --model checkpoint.pt --data /path/to/ann

Author: DSS Project
Date: 2026-09-08
"""

import json
import argparse
from dataclasses import dataclass
from typing import Optional, Union, TYPE_CHECKING
from pathlib import Path

import torch
import torch.nn as nn
import numpy as np

# Import M6Discriminator for discriminator collapse test
try:
    from m6_discriminator import M6Discriminator
except ImportError:
    M6Discriminator = None  # Will be set if discriminator is available

if TYPE_CHECKING:
    from m6_discriminator import M6Discriminator


# =============================================================================
# TYPE DEFINITIONS
# =============================================================================

@dataclass
class TestPair:
    """A single test sample containing DSS output, ground truth, and Zbio context.
    
    Attributes:
        dss_output: The output from the DSS engine (input to M6.0-ResNet)
        ground_truth: The expected corrected output
        zbio: The Zbio conditioning vector
    """
    dss_output: torch.Tensor
    ground_truth: torch.Tensor
    zbio: torch.Tensor


@dataclass
class ValidationResult:
    """Result of a single validation test.
    
    Attributes:
        passed: Whether the test passed
        score: Primary metric for the test
        details: Additional diagnostic information
    """
    passed: bool
    score: float
    details: dict


@dataclass
class FullValidationReport:
    """Complete validation report with all test results.
    
    Attributes:
        overall_pass: Whether all tests passed
        tests: Dictionary of test name to ValidationResult
        summary: Human-readable summary string
    """
    overall_pass: bool
    tests: dict[str, ValidationResult]
    summary: str


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def compute_correlation(x: torch.Tensor, y: torch.Tensor) -> float:
    """
    Compute Pearson correlation coefficient between two tensors.
    
    Args:
        x: First tensor of shape (N, ...) or (N,)
        y: Second tensor of shape (N, ...) or (N,)
    
    Returns:
        Pearson correlation coefficient in range [-1, 1]
    
    Raises:
        ValueError: If tensors have different shapes or zero variance
    """
    # Flatten tensors for correlation computation
    x_flat = x.detach().cpu().flatten()
    y_flat = y.detach().cpu().flatten()
    
    # Check shapes match
    if x_flat.shape != y_flat.shape:
        raise ValueError(f"Shape mismatch: {x_flat.shape} vs {y_flat.shape}")
    
    # Compute means
    x_mean = x_flat.mean()
    y_mean = y_flat.mean()
    
    # Compute covariance and standard deviations
    cov = ((x_flat - x_mean) * (y_flat - y_mean)).mean()
    x_std = x_flat.std()
    y_std = y_flat.std()
    
    # Handle zero variance case
    if x_std == 0 or y_std == 0:
        return 0.0
    
    return (cov / (x_std * y_std)).item()


def compute_mutual_info(
    x: torch.Tensor, 
    y: torch.Tensor, 
    n_bins: int = 16
) -> float:
    """
    Estimate mutual information between two tensors using histogram binning.
    
    I(X; Y) = H(X) + H(Y) - H(X, Y)
    
    Args:
        x: First tensor of shape (N, ...) or (N,)
        y: Second tensor of shape (N, ...) or (N,)
        n_bins: Number of bins for histogram estimation
    
    Returns:
        Estimated mutual information in bits (natural log units)
    """
    # Flatten and move to CPU
    x_flat = x.detach().cpu().flatten().numpy()
    y_flat = y.detach().cpu().flatten().numpy()
    
    # Discretize both variables
    x_bins = np.clip(np.digitize(x_flat, np.linspace(x_flat.min(), x_flat.max(), n_bins)), 0, n_bins - 1)
    y_bins = np.clip(np.digitize(y_flat, np.linspace(y_flat.min(), y_flat.max(), n_bins)), 0, n_bins - 1)
    
    # Compute joint and marginal histograms
    joint_hist, _, _ = np.histogram2d(x_bins, y_bins, bins=n_bins)
    x_hist = joint_hist.sum(axis=1)
    y_hist = joint_hist.sum(axis=0)
    
    # Normalize to probabilities
    joint_prob = joint_hist / joint_hist.sum()
    x_prob = x_hist / x_hist.sum()
    y_prob = y_hist / y_hist.sum()
    
    # Compute entropies
    def entropy(p):
        p = p[p > 0]
        return -np.sum(p * np.log(p))
    
    h_x = entropy(x_prob)
    h_y = entropy(y_prob)
    h_xy = entropy(joint_prob.flatten())
    
    return float(h_x + h_y - h_xy)


def compute_conditional_mi(
    x: torch.Tensor, 
    y: torch.Tensor, 
    z: torch.Tensor, 
    n_bins: int = 16
) -> float:
    """
    Compute conditional mutual information I(X; Y | Z).
    
    I(X; Y | Z) = H(X | Z) - H(X | Y, Z)
               = H(X, Z) - H(Z) - H(X, Y, Z) + H(Y, Z)
    
    Tests whether X and Y are conditionally independent given Z.
    If CMI ≈ 0, X and Y are conditionally independent.
    
    Args:
        x: First tensor of shape (N, ...) or (N,)
        y: Second tensor of shape (N, ...) or (N,)
        z: Conditioning tensor of shape (N, ...) or (N,)
        n_bins: Number of bins for histogram estimation
    
    Returns:
        Estimated conditional mutual information
    """
    # Flatten and move to CPU
    x_flat = x.detach().cpu().flatten().numpy()
    y_flat = y.detach().cpu().flatten().numpy()
    z_flat = z.detach().cpu().flatten().numpy()
    
    # Compute range for binning
    x_min, x_max = x_flat.min(), x_flat.max()
    y_min, y_max = y_flat.min(), y_flat.max()
    z_min, z_max = z_flat.min(), z_flat.max()
    
    # Discretize
    x_bins = np.clip(np.digitize(x_flat, np.linspace(x_min, x_max, n_bins)), 0, n_bins - 1)
    y_bins = np.clip(np.digitize(y_flat, np.linspace(y_min, y_max, n_bins)), 0, n_bins - 1)
    z_bins = np.clip(np.digitize(z_flat, np.linspace(z_min, z_max, n_bins)), 0, n_bins - 1)
    
    # Compute joint histogram H(X, Y, Z)
    joint_xyz, _ = np.histogramdd(
        [np.stack([x_bins, y_bins, z_bins], axis=1)],
        bins=[n_bins, n_bins, n_bins]
    )
    
    # Compute joint histogram H(X, Z)
    joint_xz = np.zeros((n_bins, n_bins))
    for i in range(n_bins):
        for k in range(n_bins):
            joint_xz[i, k] = joint_xyz[i, :, k].sum()
    
    # Compute joint histogram H(Y, Z)
    joint_yz = np.zeros((n_bins, n_bins))
    for j in range(n_bins):
        for k in range(n_bins):
            joint_yz[j, k] = joint_xyz[:, j, k].sum()
    
    # Compute H(Z)
    h_z = np.zeros(n_bins)
    for k in range(n_bins):
        h_z[k] = joint_xyz[:, :, k].sum()
    h_z = h_z[h_z > 0]
    h_z = -np.sum((h_z / h_z.sum()) * np.log(h_z / h_z.sum()))
    
    # Compute H(X, Z)
    def entropy_2d(p):
        p = p.flatten()
        p = p[p > 0]
        return -np.sum((p / p.sum()) * np.log(p / p.sum()))
    
    h_xz = entropy_2d(joint_xz)
    h_yz = entropy_2d(joint_yz)
    
    # Compute H(X, Y, Z)
    joint_xyz_flat = joint_xyz.flatten()
    joint_xyz_flat = joint_xyz_flat[joint_xyz_flat > 0]
    h_xyz = -np.sum((joint_xyz_flat / joint_xyz_flat.sum()) * np.log(joint_xyz_flat / joint_xyz_flat.sum()))
    
    # Compute CMI: I(X; Y | Z) = H(X, Z) - H(Z) - H(X, Y, Z) + H(Y, Z)
    cmi = h_xz - h_z - h_xyz + h_yz
    
    return float(max(0.0, cmi))


def generate_zbio_perturbations(
    zbio_base: torch.Tensor, 
    n: int = 5,
    magnitude: float = 0.3
) -> list[torch.Tensor]:
    """
    Generate perturbed Zbio vectors around a base vector.
    
    Adds Gaussian noise to the base Zbio to create variations that
    should produce different corrections if the model is Zbio-sensitive.
    
    Args:
        zbio_base: Base Zbio tensor of shape (zbio_dim,)
        n: Number of perturbations to generate
        magnitude: Standard deviation of Gaussian noise relative to 
                   base vector norm
    
    Returns:
        List of perturbed Zbio tensors
    """
    zbio_base = zbio_base.detach().cpu()
    zbio_norm = zbio_base.norm()
    
    # Scale magnitude by vector norm
    noise_scale = magnitude * zbio_norm.item() if zbio_norm.item() > 0 else magnitude
    
    perturbations = []
    for _ in range(n):
        noise = torch.randn_like(zbio_base) * noise_scale
        perturbed = zbio_base + noise
        perturbations.append(perturbed)
    
    return perturbations


def compute_residual_magnitude(residual: torch.Tensor) -> dict:
    """
    Compute statistics of residual magnitude.
    
    Args:
        residual: Residual tensor of shape (N, ...) or (N,)
    
    Returns:
        Dictionary with magnitude statistics
    """
    residual_flat = residual.detach().cpu().flatten()
    
    abs_residual = residual_flat.abs()
    
    return {
        "mean": abs_residual.mean().item(),
        "std": abs_residual.std().item(),
        "min": abs_residual.min().item(),
        "max": abs_residual.max().item(),
        "median": abs_residual.median().item(),
        "q25": abs_residual.quantile(0.25).item(),
        "q75": abs_residual.quantile(0.75).item(),
    }


# =============================================================================
# ANTI-SHORTCUT VALIDATOR
# =============================================================================

class AntiShortcutValidator:
    """
    Validates that M6.0-ResNet doesn't take shortcuts.
    
    Three shortcut modes this validator detects:
    1. Identity collapse: output ≈ input (model copies DSS output)
    2. Zbio-blind: correction independent of Zbio conditioning
    3. Zero residual: learns to add nothing (output = ground truth)
    
    The validator uses five complementary tests:
    - Input-output correlation test (identity collapse)
    - Zbio sensitivity test
    - Residual magnitude test
    - Conditional independence test
    - Discriminator collapse test (discriminator distinguishability)
    
    Attributes:
        model: The M6.0-ResNet model to validate
        device: Device to run validation on ('cpu' or 'cuda')
        disc: M6Discriminator for adversarial collapse detection
        disc_optim: Optimizer for discriminator
    
    Example:
        >>> model = load_m6_resnet("checkpoint.pt")
        >>> validator = AntiShortcutValidator(model, device='cuda')
        >>> test_pairs = load_test_pairs("data/ann", n=500)
        >>> report = validator.full_validation(test_pairs)
        >>> print(report.summary)
    """
    
    def __init__(self, model: nn.Module, device: str = 'cpu', z_dim: int = 32):
        """
        Initialize the AntiShortcutValidator.
        
        Args:
            model: M6.0-ResNet model to validate
            device: Device for computation ('cpu' or 'cuda')
            z_dim: Dimension of Zbio conditioning vector
        """
        self.model = model
        self.device = device
        self.model.to(device)
        self.model.eval()
        
        # Initialize discriminator for collapse test
        if M6Discriminator is not None:
            self.disc = M6Discriminator(z_dim=z_dim).to(device)
            self.disc_optim = torch.optim.Adam(self.disc.parameters(), lr=1e-4)
        else:
            self.disc = None
            self.disc_optim = None
        self.z_dim = z_dim
    
    @torch.no_grad()
    def _forward(
        self, 
        dss_output: torch.Tensor, 
        zbio: torch.Tensor
    ) -> torch.Tensor:
        """
        Forward pass through M6.0-ResNet.
        
        Args:
            dss_output: DSS engine output tensor
            zbio: Zbio conditioning tensor
        
        Returns:
            Predicted correction (residual)
        """
        dss_output = dss_output.to(self.device)
        zbio = zbio.to(self.device)
        
        # Ensure proper shapes
        if dss_output.dim() == 1:
            dss_output = dss_output.unsqueeze(0)
        if zbio.dim() == 1:
            zbio = zbio.unsqueeze(0)
        
        correction = self.model(dss_output, zbio)
        return correction.squeeze(0) if correction.shape[0] == 1 else correction
    
    def test_identity_collapse(
        self, 
        test_pairs: list[TestPair], 
        threshold: float = 0.95
    ) -> ValidationResult:
        """
        Test if output ≈ input (DSS output copied).
        
        If correlation(output, input) > threshold, model is collapsing
        to identity mapping and not learning meaningful residuals.
        
        Shortcut Mode 1: The model outputs approximately the DSS input
        unchanged, effectively learning nothing useful.
        
        Args:
            test_pairs: List of test samples containing (dss_output, ground_truth, zbio)
            threshold: Maximum acceptable correlation (default: 0.95)
        
        Returns:
            ValidationResult with passed status, correlation score, and details
        
        Raises:
            ValueError: If test_pairs is empty
        """
        if not test_pairs:
            raise ValueError("test_pairs cannot be empty")
        
        correlations = []
        max_correlations = []
        
        for pair in test_pairs:
            # Get model correction
            correction = self._forward(pair.dss_output, pair.zbio)
            
            # Compute residual: ground_truth - dss_output
            dss_flat = pair.dss_output.detach().cpu().flatten()
            gt_flat = pair.ground_truth.detach().cpu().flatten()
            correction_flat = correction.detach().cpu().flatten()
            
            # Expected residual
            expected_residual = gt_flat - dss_flat
            
            # Correlation between correction and expected residual
            if expected_residual.std() > 1e-8 and correction_flat.std() > 1e-8:
                corr = compute_correlation(correction, expected_residual)
                correlations.append(corr)
            
            # Also check: is correction similar to input (bad)?
            if dss_flat.std() > 1e-8 and correction_flat.std() > 1e-8:
                corr_input = compute_correlation(correction, pair.dss_output)
                max_correlations.append(abs(corr_input))
        
        # Check identity collapse: high correlation means copying input
        mean_corr_input = np.mean(max_correlations) if max_correlations else 0.0
        
        passed = mean_corr_input < threshold
        details = {
            "mean_correlation_with_input": float(mean_corr_input),
            "threshold": threshold,
            "n_samples": len(test_pairs),
            "n_valid_correlations": len(correlations),
            "mean_correction_quality": float(np.mean(correlations)) if correlations else None,
        }
        
        return ValidationResult(
            passed=passed,
            score=float(mean_corr_input),
            details=details
        )
    
    def test_zbio_sensitivity(
        self, 
        test_pairs: list[TestPair], 
        n_perturbations: int = 5
    ) -> ValidationResult:
        """
        Test if correction changes with Zbio conditioning.
        
        For the same (dss_output, ground_truth), apply different Zbio vectors.
        If correction is similar across all Zbio perturbations, the model
        is Zbio-blind and ignoring conditioning information.
        
        Shortcut Mode 2: The model produces the same correction regardless
        of the Zbio context vector.
        
        Args:
            test_pairs: List of test samples
            n_perturbations: Number of Zbio perturbations per sample
        
        Returns:
            ValidationResult with passed status, sensitivity score, and details
        
        Raises:
            ValueError: If test_pairs is empty
        """
        if not test_pairs:
            raise ValueError("test_pairs cannot be empty")
        
        sensitivity_scores = []
        correction_variances = []
        
        for pair in test_pairs:
            # Get correction with original Zbio
            correction_base = self._forward(pair.dss_output, pair.zbio)
            
            # Generate Zbio perturbations
            perturbations = generate_zbio_perturbations(
                pair.zbio, n=n_perturbations, magnitude=0.3
            )
            
            corrections_perturbed = []
            for perturbed_zbio in perturbations:
                correction = self._forward(pair.dss_output, perturbed_zbio)
                corrections_perturbed.append(correction.detach().cpu())
            
            # Compute variance of corrections across Zbio perturbations
            corrections_stack = torch.stack(corrections_perturbed)
            correction_var = corrections_stack.var(dim=0).mean().item()
            correction_variances.append(correction_var)
            
            # Compare to variance of correction with base Zbio
            # If model is Zbio-sensitive, perturbed corrections should differ
            base_correction_norm = correction_base.detach().cpu().norm().item()
            
            if base_correction_norm > 1e-8:
                # Normalized sensitivity: how much does perturbation change output?
                for pc in corrections_perturbed:
                    diff_norm = (pc - correction_base.detach().cpu()).norm().item()
                    sensitivity = diff_norm / base_correction_norm
                    sensitivity_scores.append(sensitivity)
        
        mean_variance = np.mean(correction_variances) if correction_variances else 0.0
        mean_sensitivity = np.mean(sensitivity_scores) if sensitivity_scores else 0.0
        
        # Threshold: sensitivity > 0.1 means model responds to Zbio changes
        passed = mean_sensitivity > 0.1
        details = {
            "mean_sensitivity_score": float(mean_sensitivity),
            "mean_correction_variance": float(mean_variance),
            "n_perturbations": n_perturbations,
            "n_samples": len(test_pairs),
            "threshold": 0.1,
        }
        
        return ValidationResult(
            passed=passed,
            score=float(mean_sensitivity),
            details=details
        )
    
    def test_residual_magnitude(
        self, 
        test_pairs: list[TestPair],
        min_magnitude: float = 0.01,
        max_magnitude: float = 2.0
    ) -> ValidationResult:
        """
        Test if residual magnitude is meaningful (not zero).
        
        If mean(|residual|) < min_magnitude, model isn't learning anything.
        If mean(|residual|) > max_magnitude, model might be destabilizing.
        
        Shortcut Mode 3: The model learns to add almost nothing to the
        DSS output, effectively predicting zero residual.
        
        Args:
            test_pairs: List of test samples
            min_magnitude: Minimum acceptable mean absolute residual
            max_magnitude: Maximum acceptable mean absolute residual
        
        Returns:
            ValidationResult with passed status, magnitude metrics, and details
        
        Raises:
            ValueError: If test_pairs is empty
        """
        if not test_pairs:
            raise ValueError("test_pairs cannot be empty")
        
        residual_magnitudes = []
        meaningful_count = 0
        
        for pair in test_pairs:
            # Get model correction
            correction = self._forward(pair.dss_output, pair.zbio)
            
            # Compute magnitude
            magnitude = correction.detach().cpu().abs().mean().item()
            residual_magnitudes.append(magnitude)
            
            # Check if meaningful (above threshold relative to expected)
            if magnitude >= min_magnitude:
                meaningful_count += 1
        
        mean_magnitude = np.mean(residual_magnitudes) if residual_magnitudes else 0.0
        fraction_meaningful = meaningful_count / len(test_pairs) if test_pairs else 0.0
        
        # Pass if magnitude is within acceptable range
        passed = min_magnitude <= mean_magnitude <= max_magnitude
        details = {
            "mean_magnitude": float(mean_magnitude),
            "min_magnitude": min_magnitude,
            "max_magnitude": max_magnitude,
            "fraction_meaningful": float(fraction_meaningful),
            "n_samples": len(test_pairs),
            "all_magnitudes": [float(m) for m in residual_magnitudes[:100]],  # Limit for report size
        }
        
        return ValidationResult(
            passed=passed,
            score=float(mean_magnitude),
            details=details
        )
    
    def test_conditional_independence(
        self, 
        test_pairs: list[TestPair], 
        n_samples: int = 100
    ) -> ValidationResult:
        """
        Test: residual ⊥ Zbio | (dss_output, ground_truth)?
        
        Uses conditional mutual information (CMI) test.
        
        If CMI ≈ 0, the residual is conditionally independent of Zbio,
        meaning the model has learned a shortcut that ignores Zbio context.
        
        Shortcut Detection: A properly conditioned model should produce
        different residuals for different Zbio values, even with the
        same (dss_output, ground_truth). If CMI is near zero, the model
        is not using Zbio information effectively.
        
        Args:
            test_pairs: List of test samples
            n_samples: Maximum samples to use for CMI estimation
        
        Returns:
            ValidationResult with passed status, CMI score, and details
        
        Raises:
            ValueError: If test_pairs is empty
        """
        if not test_pairs:
            raise ValueError("test_pairs cannot be empty")
        
        # Limit samples for computational efficiency
        samples = test_pairs[:n_samples]
        
        corrections = []
        zbios = []
        dss_outputs = []
        
        for pair in samples:
            correction = self._forward(pair.dss_output, pair.zbio)
            corrections.append(correction.detach().cpu().flatten())
            zbios.append(pair.zbio.detach().cpu().flatten())
            dss_outputs.append(pair.dss_output.detach().cpu().flatten())
        
        # Stack tensors
        corrections = torch.stack(corrections)
        zbios = torch.stack(zbios)
        dss_outputs = torch.stack(dss_outputs)
        
        # Compute conditional mutual information: I(correction; zbio | dss_output)
        # If CMI > 0, residual depends on Zbio even when conditioned on dss_output
        
        try:
            cmi = compute_conditional_mi(corrections, zbios, dss_outputs, n_bins=8)
        except Exception:
            # Fallback to simpler test if CMI computation fails
            cmi = 0.0
        
        # Threshold: CMI > 0.01 means residual is NOT conditionally independent
        # (which is what we want - residual should depend on Zbio)
        passed = cmi > 0.01
        details = {
            "cmi_score": float(cmi),
            "threshold": 0.01,
            "n_samples": len(samples),
            "interpretation": "CMI > 0 indicates residual depends on Zbio",
        }
        
        return ValidationResult(
            passed=passed,
            score=float(cmi),
            details=details
        )
    
    def test_discriminator_collapse(
        self,
        test_pairs: list[dict],
        n_epochs: int = 5
    ) -> ValidationResult:
        """
        Test: can the discriminator learn to distinguish real from generator output?
        
        If discriminator accuracy is high (>0.6), generator is producing
        detectable artifacts (not a shortcut — actually learning).
        If discriminator accuracy is ~50% (random), generator output
        is indistinguishable from real (could be mode collapse / shortcut).
        
        This is the 5th anti-shortcut test: discriminator distinguishability.
        
        Shortcut Detection: A well-trained discriminator should be able to
        distinguish real audio from generator output. If the discriminator
        cannot learn (stuck at ~50% accuracy), the generator may have
        collapsed to a mode that produces output indistinguishable from real.
        
        Args:
            test_pairs: List of test samples containing 'y_real', 'y_dss', 'zbio'
            n_epochs: Number of training epochs for discriminator
        
        Returns:
            ValidationResult with passed status, accuracy metrics, and details
        
        Raises:
            ValueError: If test_pairs is empty or discriminator not initialized
        """
        if not test_pairs:
            raise ValueError("test_pairs cannot be empty")
        
        if self.disc is None:
            return ValidationResult(
                passed=False,
                score=0.0,
                details={"error": "M6Discriminator not available"}
            )
        
        # Take a small batch of test pairs
        n_test = min(32, len(test_pairs))
        pairs = test_pairs[:n_test]
        
        real_scores = []
        fake_scores = []
        
        # Set models to appropriate modes
        self.model.eval()
        self.disc.train()
        
        for epoch in range(n_epochs):
            epoch_real_scores = []
            epoch_fake_scores = []
            
            for pair in pairs:
                # Extract audio data from pair
                # Support both dict format and TestPair dataclass
                if isinstance(pair, dict):
                    y_real = pair.get('y_real', pair.get('ground_truth'))
                    y_dss = pair.get('y_dss', pair.get('dss_output'))
                    zbio = pair.get('zbio')
                else:
                    # TestPair dataclass format
                    y_real = pair.ground_truth
                    y_dss = pair.dss_output
                    zbio = pair.zbio
                
                # Convert to tensors if needed
                if isinstance(y_real, np.ndarray):
                    y_real = torch.from_numpy(y_real)
                if isinstance(y_dss, np.ndarray):
                    y_dss = torch.from_numpy(y_dss)
                if isinstance(zbio, np.ndarray):
                    zbio = torch.from_numpy(zbio)
                
                # Add batch and channel dimensions: [N] -> [1, 1, N]
                real = y_real.unsqueeze(0).unsqueeze(0).float().to(self.device)
                fake = y_dss.unsqueeze(0).unsqueeze(0).float().to(self.device)
                zbio_tensor = zbio.unsqueeze(0).float().to(self.device)
                
                # Get generator output (y_dss + correction)
                with torch.no_grad():
                    correction = self.model(y_dss.unsqueeze(0).float().to(self.device),
                                          zbio_tensor)
                    # Handle different correction formats
                    if isinstance(correction, dict):
                        fake_audio = correction.get('y_final', correction.get('dy'))
                        if fake_audio is not None:
                            if fake_audio.dim() == 2:
                                fake_audio = fake_audio.unsqueeze(1)
                    else:
                        fake_audio = correction
                        if fake_audio.dim() == 2:
                            fake_audio = fake_audio.unsqueeze(1)
                    fake = fake_audio
                
                # Train discriminator
                self.disc_optim.zero_grad()
                
                # Use hinge loss for more stable training
                real_logit = self.disc(real, zbio_tensor)
                fake_logit = self.disc(fake.detach(), zbio_tensor)
                
                loss_real = torch.nn.functional.relu(1.0 - real_logit).mean()
                loss_fake = torch.nn.functional.relu(1.0 + fake_logit).mean()
                loss = loss_real + loss_fake
                
                # Add gradient penalty
                gp = self.disc.gradient_penalty(real, fake.detach(), zbio_tensor)
                (loss + 10.0 * gp).backward()
                self.disc_optim.step()
                
                epoch_real_scores.append(real_logit.item())
                epoch_fake_scores.append(fake_logit.item())
            
            real_scores.extend(epoch_real_scores)
            fake_scores.extend(epoch_fake_scores)
        
        # Compute accuracy: discriminator wants real > fake
        real_arr = np.array(real_scores[-n_test:])
        fake_arr = np.array(fake_scores[-n_test:])
        correct = (real_arr > fake_arr).mean()
        
        # Pass if discriminator learns to distinguish (>0.6 accuracy)
        passed = correct > 0.6
        
        # Get final model states
        self.disc.eval()
        
        return ValidationResult(
            passed=passed,
            score=float(correct),
            details={
                "discriminator_accuracy": float(correct),
                "real_score_mean": float(real_arr.mean()),
                "fake_score_mean": float(fake_arr.mean()),
                "real_score_std": float(real_arr.std()),
                "fake_score_std": float(fake_arr.std()),
                "n_epochs": n_epochs,
                "n_pairs": n_test,
                "threshold": 0.6,
                "gradient_penalty_applied": True,
                "interpretation": "accuracy > 0.6 means discriminator learned to distinguish (good). "
                                 "accuracy ~ 0.5 means generator output is indistinguishable (potential shortcut)"
            }
        )
    
    def full_validation(self, test_pairs: list[TestPair]) -> FullValidationReport:
        """
        Run all 5 tests and produce combined report.
        
        This is the main entry point for validation. It runs all shortcut
        detection tests and combines their results into a comprehensive
        validation report.
        
        Tests:
        1. identity_collapse: correlation(output, input) < threshold
        2. zbio_sensitivity: sensitivity_score > 0.1
        3. residual_magnitude: 0.01 < mean < 2.0
        4. conditional_independence: CMI > 0.01
        5. discriminator_collapse: disc_accuracy > 0.6
        
        Args:
            test_pairs: List of test samples
        
        Returns:
            FullValidationReport with overall pass/fail and individual test results
        
        Raises:
            ValueError: If test_pairs is empty
        """
        if not test_pairs:
            raise ValueError("test_pairs cannot be empty")
        
        # Run all tests
        identity_result = self.test_identity_collapse(test_pairs)
        zbio_result = self.test_zbio_sensitivity(test_pairs)
        magnitude_result = self.test_residual_magnitude(test_pairs)
        cmi_result = self.test_conditional_independence(test_pairs)
        disc_result = self.test_discriminator_collapse(test_pairs)
        
        results = {
            "identity_collapse": identity_result,
            "zbio_sensitivity": zbio_result,
            "residual_magnitude": magnitude_result,
            "conditional_independence": cmi_result,
            "discriminator_collapse": disc_result,
        }
        
        # Check overall pass: all tests must pass
        all_passed = all(r.passed for r in results.values())
        
        # Generate summary
        summary_lines = [
            "M6.0-08 Anti-Shortcut Validation Summary:",
            "",
        ]
        
        for test_name, result in results.items():
            status = "PASS [OK]" if result.passed else "FAIL [X]"
            summary_lines.append(f"  {test_name}: {status} (score={result.score:.4f})")
        
        summary_lines.append("")
        if all_passed:
            summary_lines.append("Overall: All shortcut detection tests passed.")
            summary_lines.append("M6.0-ResNet is learning genuine residuals.")
        else:
            failed_tests = [name for name, r in results.items() if not r.passed]
            summary_lines.append(f"Overall: FAILED - Shortcuts detected in: {', '.join(failed_tests)}")
            summary_lines.append("M6.0-ResNet may be taking shortcuts. Consider:")
            summary_lines.append("  - Increasing Zbio conditioning strength")
            summary_lines.append("  - Adding regularization to prevent identity collapse")
            summary_lines.append("  - Reviewing model architecture for Zbio integration")
        
        return FullValidationReport(
            overall_pass=all_passed,
            tests=results,
            summary="\n".join(summary_lines)
        )


# =============================================================================
# CLI INTERFACE
# =============================================================================

def load_m6_resnet(checkpoint_path: str, device: str = 'cpu') -> nn.Module:
    """
    Load M6.0-ResNet model from checkpoint.
    
    This is a placeholder implementation. Replace with actual model loading
    code that matches your M6.0-ResNet architecture.
    
    Args:
        checkpoint_path: Path to model checkpoint
        device: Device to load model on
    
    Returns:
        Loaded model in eval mode
    """
    # Placeholder: Replace with actual model class
    # Example:
    # from m6_resnet import M6ResNet
    # model = M6ResNet()
    # checkpoint = torch.load(checkpoint_path, map_location=device)
    # model.load_state_dict(checkpoint['model_state_dict'])
    
    class PlaceholderM6ResNet(nn.Module):
        """Placeholder model for demonstration."""
        def __init__(self):
            super().__init__()
            # Replace with actual architecture
            self.layer = nn.Linear(128, 128)
        
        def forward(self, dss_output: torch.Tensor, zbio: torch.Tensor) -> torch.Tensor:
            # Replace with actual forward pass
            return self.layer(dss_output)
    
    model = PlaceholderM6ResNet()
    
    # Try to load actual checkpoint
    try:
        checkpoint = torch.load(checkpoint_path, map_location=device)
        if isinstance(checkpoint, dict) and 'model_state_dict' in checkpoint:
            model.load_state_dict(checkpoint['model_state_dict'])
        else:
            model.load_state_dict(checkpoint)
    except FileNotFoundError:
        print(f"[WARNING] Checkpoint not found: {checkpoint_path}")
        print("[WARNING] Using random weights for demonstration")
    except Exception as e:
        print(f"[WARNING] Failed to load checkpoint: {e}")
        print("[WARNING] Using random weights for demonstration")
    
    model.to(device)
    model.eval()
    return model


def load_test_pairs(
    data_dir: str, 
    n: int = 500,
    dss_dim: int = 128,
    zbio_dim: int = 64
) -> list[TestPair]:
    """
    Load test pairs from annotation directory.
    
    This is a placeholder implementation. Replace with actual data loading
    code that matches your dataset format.
    
    Args:
        data_dir: Path to annotation directory
        n: Maximum number of samples to load
        dss_dim: Dimension of DSS output vectors
        zbio_dim: Dimension of Zbio vectors
    
    Returns:
        List of TestPair objects
    """
    data_path = Path(data_dir)
    
    if not data_path.exists():
        print(f"[WARNING] Data directory not found: {data_dir}")
        print("[WARNING] Generating synthetic test data")
        return generate_synthetic_test_pairs(n, dss_dim, zbio_dim)
    
    # Placeholder: Replace with actual data loading
    # Example:
    # pairs = []
    # for file in sorted(data_path.glob("*.json"))[:n]:
    #     data = json.load(open(file))
    #     pairs.append(TestPair(
    #         dss_output=torch.tensor(data['dss_output']),
    #         ground_truth=torch.tensor(data['ground_truth']),
    #         zbio=torch.tensor(data['zbio'])
    #     ))
    # return pairs
    
    print(f"[WARNING] Using synthetic test data (implement actual loading)")
    return generate_synthetic_test_pairs(n, dss_dim, zbio_dim)


def generate_synthetic_test_pairs(
    n: int = 500,
    dss_dim: int = 128,
    zbio_dim: int = 64,
    seed: int = 42
) -> list[TestPair]:
    """
    Generate synthetic test pairs for validation.
    
    Creates realistic-looking test data where:
    - DSS output is somewhat different from ground truth
    - Zbio provides conditioning information
    - A "shortcut-taking" model would fail the tests
    
    Args:
        n: Number of test pairs to generate
        dss_dim: Dimension of DSS output vectors
        zbio_dim: Dimension of Zbio conditioning vectors
        seed: Random seed for reproducibility
    
    Returns:
        List of synthetic TestPair objects
    """
    torch.manual_seed(seed)
    np.random.seed(seed)
    
    pairs = []
    for i in range(n):
        # Create base signal
        dss_output = torch.randn(dss_dim) * 0.5
        
        # Create Zbio conditioning (correlated with the correction needed)
        zbio = torch.randn(zbio_dim) * 0.3
        zbio[:zbio_dim//4] = dss_output[:zbio_dim//4] * 0.5  # Some correlation
        
        # Create ground truth with meaningful residual
        true_residual = torch.randn(dss_dim) * 0.2
        true_residual[:dss_dim//2] += zbio[:dss_dim//2] * 0.3  # Zbio-dependent residual
        ground_truth = dss_output + true_residual
        
        pairs.append(TestPair(
            dss_output=dss_output,
            ground_truth=ground_truth,
            zbio=zbio
        ))
    
    return pairs


def validation_callback(
    epoch: int, 
    model: nn.Module, 
    test_pairs: list[TestPair],
    device: str = 'cpu'
) -> FullValidationReport:
    """
    Validation callback for use during M6.0 training.
    
    Called every N epochs during M6.0-B training to detect shortcuts early.
    
    Args:
        epoch: Current epoch number
        model: Model to validate
        test_pairs: Validation test pairs
        device: Device for computation
    
    Returns:
        Validation report
    
    Example:
        >>> for epoch in range(100):
        ...     train_step(model, data)
        ...     if epoch % 10 == 0:
        ...         report = validation_callback(epoch, model, val_pairs)
        ...         if not report.overall_pass:
        ...             print(f"Shortcut detected at epoch {epoch}!")
        ...             adjust_training(model)
    """
    validator = AntiShortcutValidator(model, device=device)
    report = validator.full_validation(test_pairs)
    
    if not report.overall_pass:
        print("\n[WARNING] Epoch {}: shortcut detected!".format(epoch))
        print(report.summary)
        # Could trigger: learning rate reduction, regularization increase,
    else:
        print(f"[INFO] Epoch {epoch}: validation passed")
    
    return report


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="M6.0-08 Anti-Shortcut Validation Framework",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate with synthetic data
  python verify_m60_anti_shortcut.py --model checkpoint.pt --n-samples 100

  # Validate with real data
  python verify_m60_anti_shortcut.py --model checkpoint.pt --data data/ann --n-samples 500

  # Save report to file
  python verify_m60_anti_shortcut.py --model checkpoint.pt --output report.json

  # Use GPU for validation
  python verify_m60_anti_shortcut.py --model checkpoint.pt --device cuda
        """
    )
    
    parser.add_argument(
        "--model", 
        type=str, 
        required=True,
        help="Path to M6.0-ResNet checkpoint"
    )
    parser.add_argument(
        "--data", 
        type=str, 
        default="data02_out_opensinger/ann",
        help="Annotation directory (default: data02_out_opensinger/ann)"
    )
    parser.add_argument(
        "--output", 
        type=str, 
        default=None,
        help="Output report path (default: None, print to stdout)"
    )
    parser.add_argument(
        "--n-samples", 
        type=int, 
        default=500,
        help="Number of test samples (default: 500)"
    )
    parser.add_argument(
        "--device", 
        type=str, 
        default="cpu",
        choices=["cpu", "cuda"],
        help="Device for computation (default: cpu)"
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("M6.0-08 ANTI-SHORTCUT VALIDATION FRAMEWORK")
    print("=" * 60)
    print(f"\nConfiguration:")
    print(f"  Model: {args.model}")
    print(f"  Data: {args.data}")
    print(f"  Samples: {args.n_samples}")
    print(f"  Device: {args.device}")
    
    # Load model
    print("\nLoading model...")
    model = load_m6_resnet(args.model, device=args.device)
    print("Model loaded successfully")
    
    # Load test data
    print("\nLoading test data...")
    test_pairs = load_test_pairs(
        args.data, 
        n=args.n_samples,
        dss_dim=128,
        zbio_dim=64
    )
    print(f"Loaded {len(test_pairs)} test pairs")
    
    # Run validation
    print("\nRunning validation...")
    validator = AntiShortcutValidator(model, device=args.device)
    report = validator.full_validation(test_pairs)
    
    # Print report
    print("\n" + "=" * 60)
    print("M6.0-08 ANTI-SHORTCUT VALIDATION REPORT")
    print("=" * 60)
    print(f"\nOverall: {'PASS [OK]' if report.overall_pass else 'FAIL [X]'}")
    print(f"\nTest Results:")
    for test_name, result in report.tests.items():
        status = 'PASS' if result.passed else 'FAIL'
        print(f"  {test_name}: {status} (score={result.score:.4f})")
        if not result.passed:
            print(f"    Details: {result.details}")
    
    print(f"\n{report.summary}")
    
    # Save report
    if args.output:
        report_dict = {
            "overall_pass": report.overall_pass,
            "tests": {
                name: {
                    "passed": r.passed,
                    "score": r.score,
                    "details": r.details
                }
                for name, r in report.tests.items()
            },
            "summary": report.summary
        }
        with open(args.output, 'w') as f:
            json.dump(report_dict, f, indent=2, default=str)
        print(f"\nReport saved to: {args.output}")
    
    print("\n" + "=" * 60)
    print("VALIDATION COMPLETE")
    print("=" * 60)


# =============================================================================
# ACCEPTANCE CRITERIA (from M6.0-08)
# =============================================================================
"""
M6.0-08 Acceptance Criteria:
- identity collapse test: correlation < 0.9 (not copying input)
- zbio sensitivity: sensitivity_score > 0.1 (responds to Zbio)
- residual magnitude: 0.01 < mean < 2.0 (learning meaningful residuals)
- conditional independence: CMI > 0.01 (not conditionally independent)
- discriminator_collapse: disc_accuracy > 0.6 (discriminator can learn to distinguish)
"""
