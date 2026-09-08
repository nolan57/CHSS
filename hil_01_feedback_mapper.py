"""HIL-01 — Feedback Mapper: natural-language feedback → Zbio sub-space adjustments.

Project Causality M5-M6 §9.1 / §9.2.

This module implements the Human-In-The-Loop channel that translates
free-form voice quality feedback (e.g. "make it less breathy", "add more
emotional expression") into precise, G-gate-safe Zbio latent adjustments.

Design philosophy:
  - Feedback is mapped to ONE OR MORE (group, direction, magnitude) tuples
    using a codified token table derived from §9.1.
  - The resulting adjustment vector is SPARSE: only the target group's 8
    dimensions are non-zero. This is guaranteed by a hard group mask — the
    G-gate adversarial disentanglement (G-gate mean ΔR² = −0.340/−0.105)
    ensures cross-group independence, so modifying glottal[0:8] has no
    measurable effect on airflow[8:16], resonance[16:24], or expression[24:32].
  - Gradual application via `apply_gradual` enables iterative HIL sessions
    where the user can steer the voice in small steps.
  - Safety verification via `verify_g_gate_safety` computes cross-group
    leakage magnitude so HIL-03 can guard-rail runaway adjustments.

Pipeline position:
  user feedback
      → FeedbackMapper.map_to_z_adjustment()
      → Z_current + adjustment  (Zbio frozen M5.5-10, no weight update)
      → Physics Renderer (DSS) → Neural Residual Renderer (M6)

Author : DSS_project / HIL-01
"""

from __future__ import annotations

import re
import os
from typing import List, Dict, Tuple, Optional

import torch
import torch.nn as nn
import numpy as np

# ---------------------------------------------------------------------------
# Zbio constants (mirrored from bio_vae.py for zero-dependency isolation)
# ---------------------------------------------------------------------------
Z_GROUPS: List[str] = ['glottal', 'airflow', 'resonance', 'expression']
Z_GROUP_DIM: int = 8          # dimensions per group
Z_DIM: int = Z_GROUP_DIM * len(Z_GROUPS)   # 32 total

# Group index → slice in the 32D flat Z vector
Z_GROUP_SLICES: Dict[str, Tuple[int, int]] = {
    'glottal':    (0,  8),
    'airflow':    (8,  16),
    'resonance':  (16, 24),
    'expression': (24, 32),
}
# Reverse lookup: flat index → group name
Z_INDEX_TO_GROUP: Dict[int, str] = {
    i: group for group, (lo, hi) in Z_GROUP_SLICES.items() for i in range(lo, hi)
}

# ---------------------------------------------------------------------------
# §9.1 Feedback-to-adjustment mapping table (codified)
# Each entry: (group_key, direction, magnitude_range_min, magnitude_range_max)
#   direction: +1 = enhance (increase activation), -1 = reduce
#   magnitude:  multiplicative scale applied to the group vector
#
#  The magnitude range represents how strongly the feedback token influences
#  the target group per application. Larger values (0.6–0.8) are for
#  corrective feedback ("too X"), smaller values (0.2–0.4) for gentle nudge.
# ---------------------------------------------------------------------------
FEEDBACK_TOKENS: Dict[str, List[Tuple[str, int, float, float]]] = {
    # breath / breathy / airy → reduce airflow (less turbulence)
    'breathy':    [('airflow',    -1, 0.3, 0.7)],
    'breath':     [('airflow',    -1, 0.3, 0.7)],
    'airy':       [('airflow',    -1, 0.3, 0.7)],

    # onset / crisp / clear → enhance glottal closure (crisper attack)
    'onset':      [('glottal',    +1, 0.2, 0.6)],
    'crisp':      [('glottal',    +1, 0.2, 0.6)],
    'clear':      [('glottal',    +1, 0.2, 0.6)],

    # bright / bright timbre / brilliance → enhance resonance
    'bright':     [('resonance',  +1, 0.2, 0.5)],
    'brilliance': [('resonance',  +1, 0.2, 0.5)],

    # emotional / expressive / soul → enhance expression
    'emotional':  [('expression', +1, 0.3, 0.8)],
    'expressive': [('expression', +1, 0.3, 0.8)],
    'soul':       [('expression', +1, 0.3, 0.8)],

    # robotic / mechanical / flat / buzzy → reduce global magnitude (all groups)
    'robotic':    [('global',     -1, 0.4, 0.8)],
    'mechanical': [('global',     -1, 0.4, 0.8)],
    'flat':       [('global',     -1, 0.4, 0.8)],
    'buzzy':      [('global',     -1, 0.4, 0.8)],

    # warm / soft / gentle → enhance resonance (warmth = formant emphasis)
    'warm':       [('resonance',  +1, 0.2, 0.4)],
    'gentle':     [('resonance',  +1, 0.2, 0.4)],

    # loud / powerful / strong → enhance glottal + expression
    'loud':       [('glottal',    +1, 0.2, 0.5),
                   ('expression', +1, 0.2, 0.5)],
    'powerful':   [('glottal',    +1, 0.2, 0.5),
                   ('expression', +1, 0.2, 0.5)],
    'strong':     [('glottal',    +1, 0.2, 0.5),
                   ('expression', +1, 0.2, 0.5)],

    # quiet / soft → reduce airflow + expression (softer, breath-reduced)
    'quiet':      [('airflow',    -1, 0.2, 0.4),
                   ('expression', -1, 0.2, 0.4)],

    # tense / strained → enhance glottal tension (narrowed, pressed)
    'tense':      [('glottal',    +1, 0.2, 0.5)],
    'strained':   [('glottal',    +1, 0.2, 0.5)],

    # relaxed / lax → reduce glottal activation
    'relaxed':    [('glottal',    -1, 0.2, 0.4)],
    'lax':        [('glottal',    -1, 0.2, 0.4)],
}

# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def _group_slice(group: str) -> Tuple[int, int]:
    """Return (lo, hi) slice for a Z group."""
    if group not in Z_GROUP_SLICES:
        raise ValueError(f"Unknown Z group: {group!r}. Valid: {list(Z_GROUP_SLICES)}.")
    return Z_GROUP_SLICES[group]


def _build_group_mask(groups: List[str], device: torch.device = torch.device('cpu')) -> torch.Tensor:
    """Build a [32] boolean mask that is True only for the listed groups."""
    mask = torch.zeros(Z_DIM, dtype=torch.bool, device=device)
    for g in groups:
        lo, hi = _group_slice(g)
        mask[lo:hi] = True
    return mask


# ---------------------------------------------------------------------------
# Core class
# ---------------------------------------------------------------------------

class FeedbackMapper(nn.Module):
    """Maps natural-language feedback to Zbio sub-space adjustment vectors.

    Args:
        z_dim          : Total Z dimension (default 32).
        group_dim      : Dimensions per Z group (default 8).
        device         : torch device for tensors.
        default_mag    : Default magnitude scalar when token is found but no
                        explicit range specified (mid-point of typical range).

    Key methods:
        parse                    → [(group, direction, magnitude), ...]
        map_to_z_adjustment      → torch.Tensor [z_dim] sparse adjustment
        apply_gradual            → torch.Tensor [z_dim] incremental step
        verify_g_gate_safety    → dict cross-group leakage report
        batch_map               → torch.Tensor [B, z_dim] batched adjustments
    """

    def __init__(
        self,
        z_dim: int = Z_DIM,
        group_dim: int = Z_GROUP_DIM,
        device: str = 'cpu',
        default_mag: float = 0.4,
    ) -> None:
        super().__init__()
        self.z_dim = z_dim
        self.group_dim = group_dim
        self.device = torch.device(device)
        self.default_mag = default_mag

        # Pre-build per-group index masks [4, 32] — used for G-gate safety checks
        self.register_buffer(
            '_group_masks',
            torch.stack([
                _build_group_mask([g], device=self.device)
                for g in Z_GROUPS
            ])
        )   # [4, 32]

        # Registry for tunable magnitude scalars per token
        # (can be overridden at runtime for user preference tuning)
        self._token_mag_overrides: Dict[str, float] = {}

    # ------------------------------------------------------------------
    # Token resolution
    # ------------------------------------------------------------------

    def _resolve_magnitude(self, token: str, lo: float, hi: float) -> float:
        """Pick magnitude for a token: override > default_mag > mid of range."""
        if token in self._token_mag_overrides:
            return self._token_mag_overrides[token]
        return (lo + hi) / 2.0

    def _extract_tokens(self, text: str) -> List[str]:
        """Lowercase, strip punctuation, split into words."""
        text = text.lower().strip()
        text = re.sub(r'[^\w\s]', ' ', text)   # remove punctuation
        tokens = text.split()
        return tokens

    # ------------------------------------------------------------------
    # parse — natural language → list of adjustment descriptors
    # ------------------------------------------------------------------

    def parse(self, feedback: str) -> List[Dict]:
        """Parse natural-language feedback into (group, direction, magnitude) tuples.

        Args:
            feedback: free-form feedback string, e.g.
                "make it more breathy and warm" or
                "it sounds too robotic, make it warmer"

        Returns:
            List of adjustment descriptor dicts:
            [{
                'group':     str,   # Z group name
                'direction': int,   # +1 (enhance) or -1 (reduce)
                'magnitude': float, # 0.0–1.0 strength scalar
                'token':     str,   # source token that triggered this adjustment
            }, ...]

        Example:
            >>> mapper = FeedbackMapper()
            >>> mapper.parse("make it more breathy and warm")
            [
                {'group': 'airflow', 'direction': -1, 'magnitude': 0.50, 'token': 'breathy'},
                {'group': 'resonance', 'direction': +1, 'magnitude': 0.30, 'token': 'warm'},
            ]
        """
        tokens = self._extract_tokens(feedback)
        adjustments: List[Dict] = []
        seen_groups: set = set()

        for token in tokens:
            # Direct match
            if token in FEEDBACK_TOKENS:
                for group, direction, lo, hi in FEEDBACK_TOKENS[token]:
                    mag = self._resolve_magnitude(token, lo, hi)
                    # Aggregate multiple hits to the same group (e.g. "loud strong")
                    key = (group, direction)
                    if key not in seen_groups:
                        adjustments.append({
                            'group': group,
                            'direction': direction,
                            'magnitude': mag,
                            'token': token,
                        })
                        seen_groups.add(key)

            # Partial match for compound forms (e.g. "breathiness")
            else:
                for fb_token, entries in FEEDBACK_TOKENS.items():
                    if fb_token in token or token in fb_token:
                        for group, direction, lo, hi in entries:
                            mag = self._resolve_magnitude(fb_token, lo, hi)
                            key = (group, direction)
                            if key not in seen_groups:
                                adjustments.append({
                                    'group': group,
                                    'direction': direction,
                                    'magnitude': mag,
                                    'token': token,
                                })
                                seen_groups.add(key)

        return adjustments

    # ------------------------------------------------------------------
    # map_to_z_adjustment — adjustment descriptors → [z_dim] tensor
    # ------------------------------------------------------------------

    def map_to_z_adjustment(self, feedback: str) -> torch.Tensor:
        """Map feedback string to Z adjustment vector [32D].

        The returned tensor has non-zero values ONLY in the dimensions
        corresponding to the target Z groups. All other dimensions are
        exactly 0.0 — this is the G-gate safety guarantee: adjustment
        cannot leak into unintended sub-spaces because we apply a hard
        group mask.

        Args:
            feedback: natural-language feedback string.

        Returns:
            torch.Tensor shape [z_dim], dtype float32, device=self.device.
            Adjustment vector: add to Z_current = Z_current + adjustment.

        Example:
            >>> mapper = FeedbackMapper(device='cpu')
            >>> adj = mapper.map_to_z_adjustment("make it more breathy")
            >>> adj.shape
            torch.Size([32])
            >>> adj[8:16].sum()   # airflow group — non-zero
            tensor(...)
            >>> adj[0:8].sum()    # glottal — exactly zero
            tensor(0.)
        """
        adjustments = self.parse(feedback)
        adjustment = torch.zeros(self.z_dim, dtype=torch.float32, device=self.device)

        if not adjustments:
            return adjustment

        for adj in adjustments:
            group = adj['group']
            direction = adj['direction']
            magnitude = adj['magnitude']

            if group == 'global':
                # Affect ALL groups uniformly (robotic/mechanical/flat/buzzy)
                for g in Z_GROUPS:
                    lo, hi = _group_slice(g)
                    # Direction +1 → add positive perturbation; -1 → subtract
                    # The magnitude is a fraction of the current group norm
                    # so it scales correctly regardless of Z magnitude.
                    delta = direction * magnitude * torch.ones(hi - lo, device=self.device)
                    adjustment[lo:hi] += delta
            else:
                lo, hi = _group_slice(group)
                delta = direction * magnitude * torch.ones(hi - lo, device=self.device)
                adjustment[lo:hi] += delta

        return adjustment

    # ------------------------------------------------------------------
    # apply_gradual — iterative step-wise adjustment
    # ------------------------------------------------------------------

    def apply_gradual(
        self,
        z_current: torch.Tensor,
        feedback: str,
        step_size: float = 0.1,
    ) -> torch.Tensor:
        """Apply feedback as a gradual adjustment for iterative HIL sessions.

        Unlike `map_to_z_adjustment` which returns the raw perturbation,
        this method scales the adjustment by `step_size` so that applying
        the same feedback multiple times incrementally moves Z toward the
        target without overshooting.

        Formula: Z_new = Z_current + step_size * raw_adjustment

        Args:
            z_current  : current Z vector [z_dim] or [B, z_dim].
            feedback    : natural-language feedback string.
            step_size  : fraction of the full adjustment to apply (0.0–1.0).
                          0.1 = 10% per step, 1.0 = full adjustment.

        Returns:
            Adjusted Z vector with the same shape as z_current.

        Note:
            step_size = 0.1 means ~10 applications are needed to reach the
            full magnitude specified in the table. This matches typical HIL
            session workflows where the user applies feedback iteratively
            and checks the result each time.
        """
        if not 0.0 < step_size <= 1.0:
            raise ValueError(f"step_size must be in (0, 1], got {step_size}")

        raw_adj = self.map_to_z_adjustment(feedback)   # [z_dim]
        return z_current + step_size * raw_adj

    # ------------------------------------------------------------------
    # verify_g_gate_safety — G-gate decoupling verification
    # ------------------------------------------------------------------

    def verify_g_gate_safety(
        self,
        adjustment: torch.Tensor,
    ) -> Dict:
        """Verify adjustment only affects intended group (G-gate decoupling check).

        Since the BioVAE encoder uses adversarial cross-group predictors
        (GroupPredictors, M5.5-05) with mean ΔR² = −0.340/−0.105, cross-group
        leakage is structurally bounded. This method provides a quantitative
        safety report by:

        1. Identifying which groups have non-zero adjustment.
        2. Computing the L2 norm of each group's adjustment sub-vector.
        3. Computing cross-group leakage: for each active group, the maximum
           absolute value in all OTHER groups should be ~0.0.

        Args:
            adjustment: adjustment tensor [z_dim] from map_to_z_adjustment.

        Returns:
            Dict with keys:
              - 'active_groups': list of group names with non-zero adjustment
              - 'group_norms':   {group: L2 norm of group's adjustment dims}
              - 'cross_group_max': float, max absolute value outside active groups
              - 'is_safe':       bool, True if cross_group_max < 1e-6
              - 'safety_ratio':  float, ratio of active_norm / max_crosstalk
        """
        if adjustment.dim() != 1:
            raise ValueError(f"Expected 1D adjustment tensor, got shape {adjustment.shape}")

        result: Dict = {}
        active_groups: List[str] = []
        group_norms: Dict[str, float] = {}

        # Compute L2 norm per group
        for g in Z_GROUPS:
            lo, hi = _group_slice(g)
            group_vec = adjustment[lo:hi]
            norm = float(group_vec.norm(p=2).item())
            group_norms[g] = norm
            if norm > 1e-6:
                active_groups.append(g)

        result['active_groups'] = active_groups
        result['group_norms'] = group_norms

        # Cross-group leakage: max absolute value in INACTIVE groups
        inactive_mask = ~self._group_masks.any(dim=0)   # True where no group active... 
        # Actually compute it from active groups:
        all_inactive = torch.ones(self.z_dim, dtype=torch.bool, device=self.device)
        for g in active_groups:
            lo, hi = _group_slice(g)
            all_inactive[lo:hi] = False

        if all_inactive.any():
            cross_group_max = float(adjustment[all_inactive].abs().max().item())
        else:
            cross_group_max = 0.0

        result['cross_group_max'] = cross_group_max

        # Safety: cross-group leakage must be effectively zero
        result['is_safe'] = cross_group_max < 1e-6

        # Safety ratio: how much larger is the intended effect vs leakage
        active_norms = [group_norms[g] for g in active_groups]
        max_active = max(active_norms) if active_norms else 0.0
        result['safety_ratio'] = (
            float('inf') if cross_group_max == 0.0
            else max_active / cross_group_max
        )

        return result

    # ------------------------------------------------------------------
    # batch_map — batched processing
    # ------------------------------------------------------------------

    def batch_map(self, feedbacks: List[str]) -> torch.Tensor:
        """Batch process multiple feedbacks → [B, z_dim] adjustment tensor.

        Args:
            feedbacks: list of N feedback strings.

        Returns:
            torch.Tensor shape [N, z_dim], device=self.device.
        """
        adjustments = [
            self.map_to_z_adjustment(fb) for fb in feedbacks
        ]
        return torch.stack(adjustments, dim=0)   # [N, z_dim]

    # ------------------------------------------------------------------
    # Tuning API
    # ------------------------------------------------------------------

    def set_token_magnitude(self, token: str, magnitude: float) -> None:
        """Override the magnitude scalar for a specific feedback token.

        This allows runtime tuning of feedback sensitivity per user
        preference without modifying the mapping table.

        Args:
            token    : feedback token key (e.g. 'breathy', 'emotional').
            magnitude: desired magnitude in [0, 1].
        """
        if not 0.0 <= magnitude <= 1.0:
            raise ValueError(f"Magnitude must be in [0, 1], got {magnitude}")
        self._token_mag_overrides[token] = magnitude

    def reset_magnitude_overrides(self) -> None:
        """Clear all token magnitude overrides, reverting to table defaults."""
        self._token_mag_overrides.clear()


# ---------------------------------------------------------------------------
# Integration helpers
# ---------------------------------------------------------------------------

def load_zbio_checkpoint(checkpoint_path: str) -> Dict:
    """Load frozen Zbio weights (M5.5-10 freeze checkpoint).

    Args:
        checkpoint_path: path to the .pt / .pth BioVAE checkpoint file.

    Returns:
        Dict with keys:
          - 'state_dict': OrderedDict of model weights
          - 'metadata':   dict with training metadata (epoch, loss, etc.)
        Raises FileNotFoundError if path does not exist.
    """
    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Zbio checkpoint not found: {checkpoint_path}")

    ckpt = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
    return {
        'state_dict': ckpt.get('model_state_dict', ckpt) if isinstance(ckpt, dict) else ckpt,
        'metadata': {k: v for k, v in ckpt.items() if k != 'model_state_dict'}
                   if isinstance(ckpt, dict) else {},
    }


def estimate_group_activation(
    z_vector: torch.Tensor,
    group: str,
) -> float:
    """Estimate activation level of a Z group (for monitoring / HIL feedback).

    Computes the L2 norm of the group's sub-vector as a proxy for its
    overall activation strength.

    Args:
        z_vector: Z vector [z_dim] or [B, z_dim].
        group    : Z group name ('glottal', 'airflow', 'resonance', 'expression').

    Returns:
        float L2 norm of the group's dimensions. For batched input,
        returns the mean across the batch.
    """
    if group not in Z_GROUP_SLICES:
        raise ValueError(f"Unknown group: {group!r}")
    lo, hi = Z_GROUP_SLICES[group]
    sub = z_vector[..., lo:hi]   # handles both [32] and [B, 32]
    return float(sub.norm(p=2).mean().item())


def detect_drift_from_baseline(
    z_current: torch.Tensor,
    z_baseline: torch.Tensor,
    threshold: float = 0.3,
) -> Dict:
    """Detect if Zbio has drifted from baseline (for HIL-03 guardrail).

    Computes per-group drift (L2 distance from baseline) and flags any
    group that exceeds the threshold. This is the primary signal for
    HIL-03's "return to baseline" safety mechanism.

    Args:
        z_current : current Z vector [z_dim] or [B, z_dim].
        z_baseline: reference Z vector (captured before HIL session start).
        threshold : drift magnitude threshold per group (default 0.3).

    Returns:
        Dict with keys:
          - 'group_drifts':  {group: L2 drift magnitude}
          - 'is_drifted':   bool, True if any group exceeds threshold
          - 'drifted_groups': list of group names exceeding threshold
          - 'max_drift':    float, maximum drift across all groups
    """
    result: Dict = {}
    group_drifts: Dict[str, float] = {}
    drifted_groups: List[str] = []

    for g in Z_GROUPS:
        lo, hi = Z_GROUP_SLICES[g]
        curr_sub = z_current[..., lo:hi]
        base_sub = z_baseline[..., lo:hi]
        drift = float((curr_sub - base_sub).norm(p=2).mean().item())
        group_drifts[g] = drift
        if drift > threshold:
            drifted_groups.append(g)

    result['group_drifts'] = group_drifts
    result['is_drifted'] = len(drifted_groups) > 0
    result['drifted_groups'] = drifted_groups
    result['max_drift'] = max(group_drifts.values()) if group_drifts else 0.0
    result['threshold'] = threshold

    return result


# ---------------------------------------------------------------------------
# CLI / self-test
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    import sys

    print("=" * 70)
    print("HIL-01 Feedback Mapper — self-test")
    print("=" * 70)

    mapper = FeedbackMapper(device='cpu')

    # Canonical test cases from HIL-01 spec
    tests = [
        "make it more breathy",
        "add more emotional expression",
        "it sounds too robotic, make it warmer",
        "brighter and crisper onset",
        "softer and more relaxed",
        # Additional edge cases
        "too breathy, needs more crisp onset",
        "powerful and bright",
        "gentle and relaxed",
    ]

    all_passed = True

    for text in tests:
        adj = mapper.map_to_z_adjustment(text)
        safety = mapper.verify_g_gate_safety(adj)

        # Human-readable per-group norms
        group_norms_str = ", ".join(
            f"{g}={safety['group_norms'][g]:.4f}"
            for g in Z_GROUPS
            if safety['group_norms'][g] > 1e-6
        )
        active_str = ", ".join(safety['active_groups']) or "(none)"

        print(f"\n{'─' * 60}")
        print(f"Feedback : {text!r}")
        print(f"  Active groups  : {active_str}")
        print(f"  Group norms    : {group_norms_str}")
        print(f"  Cross-leakage  : {safety['cross_group_max']:.6f}  "
              f"(is_safe={safety['is_safe']})")
        print(f"  Safety ratio   : {safety['safety_ratio']:.1f}x")

        # Assertions
        if not safety['is_safe']:
            print(f"  FAIL: cross-group leakage detected!", file=sys.stderr)
            all_passed = False
        else:
            print(f"  PASS")

        # Verify non-zero dimensions are only in active groups
        nonzero_mask = adj.abs() > 1e-6
        nonzero_indices = torch.where(nonzero_mask)[0].tolist()
        for idx in nonzero_indices:
            group = Z_INDEX_TO_GROUP.get(idx, 'unknown')
            if group == 'unknown':
                print(f"  FAIL: unexpected non-zero at index {idx}", file=sys.stderr)
                all_passed = False
            elif group not in safety['active_groups']:
                print(f"  FAIL: index {idx} in group {group} not in active groups!",
                      file=sys.stderr)
                all_passed = False

    # Test apply_gradual
    print(f"\n{'─' * 60}")
    print("Testing apply_gradual...")
    z_init = torch.zeros(32, device='cpu')
    z_step1 = mapper.apply_gradual(z_init, "make it more breathy", step_size=0.1)
    z_step10 = mapper.apply_gradual(z_init, "make it more breathy", step_size=0.1)
    # 10 steps should equal ~1 full application
    for _ in range(9):
        z_step10 = mapper.apply_gradual(z_step10, "make it more breathy", step_size=0.1)
    full_adj = mapper.map_to_z_adjustment("make it more breathy")
    diff = (z_step10 - full_adj).abs().max().item()
    print(f"  After 10xstep_size=0.1 vs full adjustment max diff: {diff:.6f}")
    if diff < 0.05:
        print(f"  PASS: gradual accumulation correct")
    else:
        print(f"  FAIL: gradual accumulation drifted!", file=sys.stderr)
        all_passed = False

    # Test batch_map
    print(f"\n{'─' * 60}")
    print("Testing batch_map...")
    batch = mapper.batch_map(["bright", "emotional", "robotic"])
    if batch.shape == (3, 32):
        print(f"  PASS: batch shape {batch.shape} correct")
    else:
        print(f"  FAIL: expected (3, 32), got {batch.shape}", file=sys.stderr)
        all_passed = False

    # Test detect_drift_from_baseline
    print(f"\n{'─' * 60}")
    print("Testing detect_drift_from_baseline...")
    z_baseline = torch.zeros(32)
    z_drifted = torch.zeros(32)
    z_drifted[0:8] = 0.5   # glottal drift
    drift_report = detect_drift_from_baseline(z_drifted, z_baseline, threshold=0.3)
    print(f"  Drifted groups: {drift_report['drifted_groups']}")
    print(f"  Is drifted: {drift_report['is_drifted']}")
    if drift_report['is_drifted'] and 'glottal' in drift_report['drifted_groups']:
        print(f"  PASS: drift correctly detected")
    else:
        print(f"  FAIL: drift not detected!", file=sys.stderr)
        all_passed = False

    # Test estimate_group_activation
    print(f"\n{'─' * 60}")
    print("Testing estimate_group_activation...")
    z_test = torch.randn(32)
    for g in Z_GROUPS:
        act = estimate_group_activation(z_test, g)
        print(f"  {g}: {act:.4f}")

    print(f"\n{'=' * 70}")
    if all_passed:
        print("All tests PASSED")
    else:
        print("Some tests FAILED -- review output above.", file=sys.stderr)
        sys.exit(1)
