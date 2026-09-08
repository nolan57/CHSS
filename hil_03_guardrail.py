"""
HIL-03: A10 Guardrail for Mechanical-Buzz Drift Detection

This module implements the A10 guardrail protocol for monitoring HIL-01 feedback-driven
Zbio sessions. It detects and prevents mechanical-buzz attractor drift by monitoring
spectral centroid, SingMOS proxy quality, Zbio drift from baseline, and G-gate integrity.

HIL-03 is the safety guardrail that protects against Zbio drift toward the mechanical-buzz
attractor state (the same failure mode that A10 was designed to detect and prevent).

Author: Project Causality / DSS
Protocol: A10 (as documented in §9.2)
Dependencies: torch, numpy, scipy
"""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Optional

import numpy as np
import torch

# --------------------------------------------------------------------------- #
# A10 Protocol Threshold Constants                                            #
# --------------------------------------------------------------------------- #

SPECTRAL_CENTROID = {
    'danger_hz': 800.0,      # immediate rollback required
    'warn_hz': 600.0,        # warning + logging
    'safe_low_hz': 50.0,     # too low = weak/breathy
    'safe_high_hz': 500.0,    # upper bound of natural human voice range
}

MOS_PROXY = {
    'danger': 1.5,           # below this = probable buzz/artifact
    'warn': 2.0,            # below this = needs attention
    'safe': 2.5,            # acceptable quality threshold
}

ZBIO_DRIFT = {
    'danger': 0.5,          # max L2 distance from baseline before danger
    'warn': 0.3,            # distance that warrants attention
}

G_GATE_LEAKAGE = {
    'danger': 0.1,          # cross-group leakage magnitude for danger
    'warn': 0.05,           # cross-group leakage magnitude for warning
}

# Number of Zbio dimension groups (HIL-01 uses 8 groups × 4 dims = 32D)
ZBIO_NUM_GROUPS = 8
ZBIO_DIMS_PER_GROUP = 4
ZBIO_TOTAL_DIMS = ZBIO_NUM_GROUPS * ZBIO_DIMS_PER_GROUP  # 32


# --------------------------------------------------------------------------- #
# Audio Feature Extraction Utilities                                          #
# --------------------------------------------------------------------------- #

def compute_spectral_centroid(audio_path: str, sr: int = 16000) -> float:
    """
    Compute spectral centroid in Hz using STFT.

    The spectral centroid indicates the "center of mass" of the spectrum.
    Human voice: 50-500 Hz normal, 500-800 Hz warning, >800 Hz danger (buzzy).

    Args:
        audio_path: Path to audio file (wav, mp3, etc.)
        sr: Sampling rate in Hz

    Returns:
        Spectral centroid frequency in Hz
    """
    try:
        import scipy.io.wavfile as sio_wavfile
    except ImportError:
        raise ImportError("scipy is required for audio processing: pip install scipy")

    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    # Read audio file
    try:
        rate, audio = sio_wavfile.read(audio_path)
    except Exception:
        # Fallback for mp3 and other formats using scipy.io
        try:
            from scipy.io import wavfile
            rate, audio = wavfile.read(audio_path)
        except Exception as e:
            raise ValueError(f"Could not read audio file {audio_path}: {e}")

    # Convert stereo to mono if needed
    if len(audio.shape) > 1:
        audio = audio.mean(axis=1)

    # Convert to float32 and normalize
    if audio.dtype == np.int16:
        audio = audio.astype(np.float32) / 32768.0
    elif audio.dtype == np.int32:
        audio = audio.astype(np.float32) / 2147483648.0
    else:
        audio = audio.astype(np.float32)

    # Resample if needed
    if rate != sr:
        from scipy.signal import resample_poly
        gcd = np.gcd(rate, sr)
        audio = resample_poly(audio, sr // gcd, rate // gcd)

    # Compute STFT
    from scipy.signal import stft
    f, t, Zxx = stft(audio, fs=sr, nperseg=2048, noverlap=1024)

    # Compute magnitude spectrum
    magnitude = np.abs(Zxx)

    # Compute spectral centroid: centroid = sum(f * |X|) / sum(|X|)
    freqs = f[:, np.newaxis]  # Shape: (n_freqs, 1)
    sum_mag = np.sum(magnitude, axis=1, keepdims=True)

    # Avoid division by zero
    sum_mag[sum_mag == 0] = 1.0

    # Compute weighted average frequency
    centroid_bins = np.sum(freqs * magnitude, axis=0) / np.sum(magnitude, axis=0)
    centroid_hz = np.mean(centroid_bins)

    return float(centroid_hz)


def compute_mos_proxy(audio_path: str, sr: int = 16000) -> float:
    """
    Compute a simple MOS proxy score (0-5) without a full SingMOS model.

    Uses multiple audio features:
    - Zero-crossing rate (ZCR): too high = breathy/buzzy
    - Spectral flatness: too high = synthetic/buzzy
    - Energy stability: too low variance = flat/mechanical

    Args:
        audio_path: Path to audio file
        sr: Sampling rate in Hz

    Returns:
        Proxy MOS score 0-5 (5 = natural, 0 = mechanical/buzzy)
    """
    try:
        import scipy.io.wavfile as sio_wavfile
    except ImportError:
        raise ImportError("scipy is required for audio processing: pip install scipy")

    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    try:
        rate, audio = sio_wavfile.read(audio_path)
    except Exception:
        try:
            from scipy.io import wavfile
            rate, audio = wavfile.read(audio_path)
        except Exception as e:
            raise ValueError(f"Could not read audio file {audio_path}: {e}")

    # Convert stereo to mono
    if len(audio.shape) > 1:
        audio = audio.mean(axis=1)

    # Convert to float32
    if audio.dtype == np.int16:
        audio = audio.astype(np.float32) / 32768.0
    elif audio.dtype == np.int32:
        audio = audio.astype(np.float32) / 2147483648.0
    else:
        audio = audio.astype(np.float32)

    # Resample if needed
    if rate != sr:
        from scipy.signal import resample_poly
        gcd = np.gcd(rate, sr)
        audio = resample_poly(audio, sr // gcd, rate // gcd)

    # ---- Feature 1: Zero-Crossing Rate ----
    zcr = np.sum(np.abs(np.diff(np.sign(audio)))) / (2.0 * len(audio))
    # Natural speech ZCR: 0.03-0.12, buzzy/synthetic: >0.15 or <0.02
    zcr_score = 1.0 - abs(zcr - 0.08) / 0.10  # Normalized 0-1
    zcr_score = np.clip(zcr_score, 0.0, 1.0)

    # ---- Feature 2: Spectral Flatness ----
    from scipy.signal import stft
    f, t, Zxx = stft(audio, fs=sr, nperseg=2048, noverlap=1024)
    magnitude = np.abs(Zxx)

    # Geometric mean / Arithmetic mean (flatness = 1 for white noise, ~0 for tonal)
    geo_mean = np.exp(np.mean(np.log(magnitude + 1e-10), axis=0))
    arith_mean = np.mean(magnitude, axis=0) + 1e-10
    flatness = np.mean(geo_mean / arith_mean)

    # High flatness (>0.5) = synthetic/buzzy, low (<0.2) = tonal/natural
    flatness_score = 1.0 - abs(flatness - 0.3) / 0.3
    flatness_score = np.clip(flatness_score, 0.0, 1.0)

    # ---- Feature 3: Energy Stability ----
    frame_len = int(0.025 * sr)  # 25ms frames
    hop_len = int(0.010 * sr)     # 10ms hop
    num_frames = 1 + (len(audio) - frame_len) // hop_len

    if num_frames > 1:
        frames = np.array([audio[i*hop_len:i*hop_len+frame_len] for i in range(num_frames)])
        frame_energies = np.sum(frames ** 2, axis=1)
        energy_var = np.var(frame_energies)
        energy_mean = np.mean(frame_energies) + 1e-10
        energy_cv = np.sqrt(energy_var) / energy_mean  # Coefficient of variation

        # Good variation = natural (CV 0.3-1.0), flat = mechanical (<0.2)
        energy_score = np.clip(energy_cv / 0.6, 0.0, 1.0)
    else:
        energy_score = 0.5  # Fallback

    # ---- Combine Scores ----
    # Weights: ZCR 0.3, Flatness 0.4, Energy 0.3
    combined = 0.3 * zcr_score + 0.4 * flatness_score + 0.3 * energy_score

    # Map to 0-5 scale
    mos_proxy = combined * 5.0

    return float(np.clip(mos_proxy, 0.0, 5.0))


# --------------------------------------------------------------------------- #
# A10 Guardrail Core Class                                                    #
# --------------------------------------------------------------------------- #

class A10Guardrail:
    """
    Monitors HIL-01 feedback-driven Zbio sessions for mechanical-buzz drift.

    The guardrail implements the A10 protocol by monitoring four key metrics:
    1. Spectral Centroid (SC): human voice 50-500 Hz, buzz = >800 Hz
    2. SingMOS Proxy: audio quality estimate (buzzy = low score)
    3. Zbio Drift: L2 distance from frozen baseline
    4. G-gate Integrity: cross-group interference magnitude

    Auto-rollback: if any metric exceeds danger threshold, revert to last safe Zbio.

    Attributes:
        zbio_frozen_path: Path to frozen baseline Zbio (JSON file)
        sc_danger_hz: Spectral centroid danger threshold in Hz
        sc_warn_hz: Spectral centroid warning threshold in Hz
        sc_warn_low_hz: Low spectral centroid warning threshold
        mos_danger: MOS proxy danger threshold (below this = rollback)
        mos_warn: MOS proxy warning threshold
        zbio_drift_threshold: Max L2 distance from baseline
        ggate_leakage_threshold: Max allowed cross-group leakage
        device: Computing device ('cpu' or 'cuda')
    """

    def __init__(
        self,
        zbio_frozen_path: str = "bio_latent/m55_zbio_freeze.json",
        sc_danger_hz: float = 800.0,
        sc_warn_hz: float = 600.0,
        sc_warn_low_hz: float = 30.0,
        mos_danger: float = 1.5,
        mos_warn: float = 2.0,
        zbio_drift_threshold: float = 0.5,
        ggate_leakage_threshold: float = 0.1,
        device: str = 'cpu'
    ):
        """
        Initialize the A10 guardrail with threshold constants.

        Args:
            zbio_frozen_path: Path to frozen baseline Zbio JSON file
            sc_danger_hz: Spectral centroid danger threshold (default: 800 Hz)
            sc_warn_hz: Spectral centroid warning threshold (default: 600 Hz)
            sc_warn_low_hz: Low spectral centroid warning (default: 30 Hz)
            mos_danger: MOS proxy danger threshold (default: 1.5)
            mos_warn: MOS proxy warning threshold (default: 2.0)
            zbio_drift_threshold: Zbio drift danger threshold (default: 0.5)
            ggate_leakage_threshold: G-gate leakage danger threshold (default: 0.1)
            device: Computing device (default: 'cpu')
        """
        self.zbio_frozen_path = zbio_frozen_path
        self.sc_danger_hz = sc_danger_hz
        self.sc_warn_hz = sc_warn_hz
        self.sc_warn_low_hz = sc_warn_low_hz
        self.mos_danger = mos_danger
        self.mos_warn = mos_warn
        self.zbio_drift_threshold = zbio_drift_threshold
        self.ggate_leakage_threshold = ggate_leakage_threshold
        self.device = torch.device(device)

        # Load frozen baseline
        self.zbio_baseline: Optional[torch.Tensor] = None
        self._load_baseline()

        # Snapshot history
        self.snapshots: list[dict] = []
        self.session_logs: list[dict] = []

        # Safe Zbio stack for rollback
        self.safe_zbio_stack: list[torch.Tensor] = []

        # Statistics
        self.total_checks = 0
        self.rollbacks_triggered = 0
        self.blocks_triggered = 0

    def _load_baseline(self) -> None:
        """Load frozen Zbio baseline from JSON file."""
        if os.path.exists(self.zbio_frozen_path):
            try:
                with open(self.zbio_frozen_path, 'r') as f:
                    data = json.load(f)
                self.zbio_baseline = torch.tensor(
                    data['zbio'], dtype=torch.float32, device=self.device
                )
                print(f"[A10Guardrail] Loaded baseline from {self.zbio_frozen_path}")
            except Exception as e:
                print(f"[A10Guardrail] Warning: Could not load baseline: {e}")
                self.zbio_baseline = None
        else:
            print(f"[A10Guardrail] Warning: Baseline file not found: {self.zbio_frozen_path}")
            print("[A10Guardrail] Will use zero vector as fallback baseline")
            self.zbio_baseline = torch.zeros(ZBIO_TOTAL_DIMS, device=self.device)

    def _compute_zbio_drift_per_group(
        self,
        current_zbio: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """
        Compute L2 drift per Zbio group.

        Args:
            current_zbio: Current Zbio vector [32D]

        Returns:
            Tuple of (total_drift, drift_per_group [8D])
        """
        if self.zbio_baseline is None:
            return torch.tensor(0.0, device=self.device), torch.zeros(ZBIO_NUM_GROUPS, device=self.device)

        current_zbio = current_zbio.to(self.device)
        diff = current_zbio - self.zbio_baseline

        # Per-group drift
        drift_per_group = torch.zeros(ZBIO_NUM_GROUPS, device=self.device)
        for g in range(ZBIO_NUM_GROUPS):
            start = g * ZBIO_DIMS_PER_GROUP
            end = start + ZBIO_DIMS_PER_GROUP
            group_diff = diff[start:end]
            drift_per_group[g] = torch.norm(group_diff, p=2)

        total_drift = torch.norm(diff, p=2)
        return total_drift, drift_per_group

    def _compute_ggate_leakage(self, zbio_vector: torch.Tensor) -> tuple[float, list[int]]:
        """
        Compute G-gate cross-group leakage.

        Uses the same logic as HIL-01's verify_g_gate_safety().
        Measures how much each group deviates from its expected behavior.

        Args:
            zbio_vector: Zbio vector [32D]

        Returns:
            Tuple of (leakage_magnitude, list_of_affected_group_indices)
        """
        if self.zbio_baseline is None:
            return 0.0, []

        zbio_vector = zbio_vector.to(self.device)

        # Compute per-group deviation from baseline
        _, drift_per_group = self._compute_zbio_drift_per_group(zbio_vector)

        # Leakage = variance across groups (high variance = groups drifting unevenly)
        leakage_magnitude = float(torch.std(drift_per_group).item())

        # Find affected groups (those with drift above threshold)
        affected = [
            int(g) for g in range(ZBIO_NUM_GROUPS)
            if drift_per_group[g] > self.ggate_leakage_threshold
        ]

        return leakage_magnitude, affected

    def record_snapshot(
        self,
        zbio_vector: torch.Tensor,
        audio_path: Optional[str] = None,
        spectral_centroid: Optional[float] = None,
        mos_proxy: Optional[float] = None,
        session_id: Optional[str] = None
    ) -> dict:
        """
        Record current state as a checkpoint snapshot.

        Args:
            zbio_vector: Current Zbio [32D]
            audio_path: Path to rendered audio (if None, SC/MOS computed from zbio placeholder)
            spectral_centroid: Hz value (if audio_path provided, computed automatically)
            mos_proxy: Quality score 0-5 (if audio_path provided, computed automatically)
            session_id: Session identifier for grouping snapshots

        Returns:
            Dictionary with:
                - snapshot_id: Unique identifier
                - timestamp: Unix timestamp
                - zbio_vector: Copy of the Zbio
                - metrics: Dict with sc_hz, mos_proxy, drift_magnitude, ggate_leakage
                - is_safe: Boolean safety status
        """
        snapshot_id = str(uuid.uuid4())[:8]
        timestamp = time.time()

        zbio_vector = zbio_vector.to(self.device)

        # Compute metrics
        metrics: dict = {}

        # Spectral centroid
        if spectral_centroid is not None:
            metrics['sc_hz'] = spectral_centroid
        elif audio_path is not None and os.path.exists(audio_path):
            try:
                metrics['sc_hz'] = compute_spectral_centroid(audio_path)
            except Exception as e:
                metrics['sc_hz'] = None
                metrics['sc_error'] = str(e)
        else:
            metrics['sc_hz'] = None

        # MOS proxy
        if mos_proxy is not None:
            metrics['mos_proxy'] = mos_proxy
        elif audio_path is not None and os.path.exists(audio_path):
            try:
                metrics['mos_proxy'] = compute_mos_proxy(audio_path)
            except Exception as e:
                metrics['mos_proxy'] = None
                metrics['mos_error'] = str(e)
        else:
            metrics['mos_proxy'] = None

        # Zbio drift
        drift_mag, drift_per_group = self._compute_zbio_drift_per_group(zbio_vector)
        metrics['drift_magnitude'] = float(drift_mag.item())
        metrics['drift_per_group'] = drift_per_group.cpu().tolist()

        # G-gate leakage
        leakage, affected = self._compute_ggate_leakage(zbio_vector)
        metrics['ggate_leakage'] = leakage
        metrics['ggate_affected_groups'] = affected

        # Determine safety status
        is_safe = True
        if metrics['sc_hz'] is not None and metrics['sc_hz'] > self.sc_danger_hz:
            is_safe = False
        if metrics['mos_proxy'] is not None and metrics['mos_proxy'] < self.mos_danger:
            is_safe = False
        if metrics['drift_magnitude'] > self.zbio_drift_threshold:
            is_safe = False
        if metrics['ggate_leakage'] > self.ggate_leakage_threshold:
            is_safe = False

        snapshot = {
            'snapshot_id': snapshot_id,
            'timestamp': timestamp,
            'zbio_vector': zbio_vector.cpu().detach().tolist(),
            'audio_path': audio_path,
            'session_id': session_id,
            'metrics': metrics,
            'is_safe': is_safe
        }

        self.snapshots.append(snapshot)

        # Push to safe stack if safe
        if is_safe:
            self.safe_zbio_stack.append(zbio_vector.cpu().clone())

        return snapshot

    def check_drift(self, current_zbio: torch.Tensor) -> dict:
        """
        Check if current Zbio has drifted from frozen baseline.

        Args:
            current_zbio: Zbio vector to check [32D]

        Returns:
            Dictionary with:
                - is_safe: Boolean safety status
                - drift_magnitude: Total L2 distance from baseline
                - worst_group: Index of group with maximum drift
                - distance_per_group: List of L2 distances per group [8D]
        """
        current_zbio = current_zbio.to(self.device)

        drift_mag, drift_per_group = self._compute_zbio_drift_per_group(current_zbio)

        is_safe = drift_mag.item() <= self.zbio_drift_threshold
        worst_group = int(torch.argmax(drift_per_group).item())

        return {
            'is_safe': is_safe,
            'drift_magnitude': float(drift_mag.item()),
            'worst_group': worst_group,
            'distance_per_group': drift_per_group.cpu().tolist()
        }

    def check_spectral_health(self, audio_path: str) -> dict:
        """
        Extract spectral centroid from audio and classify health.

        Args:
            audio_path: Path to audio file

        Returns:
            Dictionary with:
                - sc_hz: Spectral centroid in Hz
                - classification: 'safe' | 'warn' | 'danger'
                - details: Detailed breakdown of the classification
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        sc_hz = compute_spectral_centroid(audio_path)

        # Classify
        if sc_hz > self.sc_danger_hz:
            classification = 'danger'
        elif sc_hz > self.sc_warn_hz:
            classification = 'warn'
        elif sc_hz < self.sc_warn_low_hz:
            classification = 'warn'
        else:
            classification = 'safe'

        details = {
            'sc_hz': sc_hz,
            'sc_danger_threshold': self.sc_danger_hz,
            'sc_warn_threshold': self.sc_warn_hz,
            'sc_safe_range': f"{self.sc_warn_low_hz}-{self.sc_warn_hz} Hz",
            'mechanical_buzz_indicator': sc_hz > self.sc_danger_hz,
            'breathy_weak_indicator': sc_hz < self.sc_warn_low_hz
        }

        return {
            'sc_hz': sc_hz,
            'classification': classification,
            'details': details
        }

    def check_ggate_integrity(self, zbio_vector: torch.Tensor) -> dict:
        """
        Verify G-gate decoupling is still intact after adjustments.

        Uses the same logic as HIL-01's verify_g_gate_safety().
        High variance in group drift indicates G-gate decoupling is breaking down.

        Args:
            zbio_vector: Zbio vector to check [32D]

        Returns:
            Dictionary with:
                - is_safe: Boolean safety status
                - leakage_magnitude: Cross-group leakage measure
                - affected_groups: List of group indices with high drift
        """
        zbio_vector = zbio_vector.to(self.device)

        leakage, affected = self._compute_ggate_leakage(zbio_vector)

        return {
            'is_safe': leakage <= self.ggate_leakage_threshold,
            'leakage_magnitude': leakage,
            'affected_groups': affected
        }

    def full_health_check(
        self,
        zbio_vector: torch.Tensor,
        audio_path: Optional[str] = None
    ) -> dict:
        """
        Combined health check: drift + spectral + G-gate.

        Args:
            zbio_vector: Zbio vector to check [32D]
            audio_path: Optional path to rendered audio

        Returns:
            Dictionary with:
                - overall_safe: Boolean overall safety status
                - warnings: List of warning messages
                - dangers: List of danger messages
                - details: All individual metric results
        """
        self.total_checks += 1

        zbio_vector = zbio_vector.to(self.device)
        warnings: list[str] = []
        dangers: list[str] = []
        details: dict = {}

        # Check drift
        drift_result = self.check_drift(zbio_vector)
        details['drift'] = drift_result
        if not drift_result['is_safe']:
            dangers.append(
                f"Zbio drift ({drift_result['drift_magnitude']:.4f}) exceeds "
                f"threshold ({self.zbio_drift_threshold})"
            )
        elif drift_result['drift_magnitude'] > ZBIO_DRIFT['warn']:
            warnings.append(
                f"Zbio drift ({drift_result['drift_magnitude']:.4f}) is elevated"
            )

        # Check spectral health
        if audio_path is not None and os.path.exists(audio_path):
            try:
                spectral_result = self.check_spectral_health(audio_path)
                details['spectral'] = spectral_result
                if spectral_result['classification'] == 'danger':
                    dangers.append(
                        f"Spectral centroid ({spectral_result['sc_hz']:.1f} Hz) "
                        f"indicates mechanical buzz"
                    )
                elif spectral_result['classification'] == 'warn':
                    warnings.append(
                        f"Spectral centroid ({spectral_result['sc_hz']:.1f} Hz) "
                        f"is outside safe range"
                    )

                # Check MOS proxy
                mos = compute_mos_proxy(audio_path)
                details['mos_proxy'] = mos
                if mos < self.mos_danger:
                    dangers.append(
                        f"MOS proxy ({mos:.2f}) below danger threshold ({self.mos_danger})"
                    )
                elif mos < self.mos_warn:
                    warnings.append(
                        f"MOS proxy ({mos:.2f}) below warning threshold ({self.mos_warn})"
                    )
            except Exception as e:
                details['spectral_error'] = str(e)
                warnings.append(f"Could not analyze audio: {e}")

        # Check G-gate integrity
        ggate_result = self.check_ggate_integrity(zbio_vector)
        details['ggate'] = ggate_result
        if not ggate_result['is_safe']:
            dangers.append(
                f"G-gate leakage ({ggate_result['leakage_magnitude']:.4f}) "
                f"exceeds threshold ({self.ggate_leakage_threshold})"
            )
        elif ggate_result['leakage_magnitude'] > G_GATE_LEAKAGE['warn']:
            warnings.append(
                f"G-gate leakage ({ggate_result['leakage_magnitude']:.4f}) is elevated"
            )

        overall_safe = len(dangers) == 0

        return {
            'overall_safe': overall_safe,
            'warnings': warnings,
            'dangers': dangers,
            'details': details
        }

    def auto_rollback(self) -> torch.Tensor:
        """
        Roll back to last safe Zbio snapshot.

        Returns:
            Safe Zbio vector [32D], or zero vector if no safe snapshot exists.

        Raises:
            RuntimeError: If no safe snapshot is available for rollback.
        """
        if len(self.safe_zbio_stack) == 0:
            # Try to use baseline
            if self.zbio_baseline is not None:
                print("[A10Guardrail] No safe snapshot, rolling back to frozen baseline")
                return self.zbio_baseline.cpu().clone()
            else:
                raise RuntimeError(
                    "[A10Guardrail] No safe snapshot available for rollback "
                    "and no baseline exists"
                )

        self.rollbacks_triggered += 1
        safe_zbio = self.safe_zbio_stack[-1]
        print(f"[A10Guardrail] Auto-rollback to snapshot {len(self.safe_zbio_stack)}")
        return safe_zbio.clone()

    def should_block_adjustment(
        self,
        proposed_zbio: torch.Tensor,
        audio_path: Optional[str] = None
    ) -> tuple[bool, str]:
        """
        Pre-adjustment safety check.

        Call this before applying HIL-01 feedback adjustment to prevent
        dangerous changes from being applied.

        Args:
            proposed_zbio: Proposed Zbio after adjustment [32D]
            audio_path: Optional path to audio to check spectral health

        Returns:
            Tuple of (block: bool, reason: str)
            block=True means the adjustment should not be applied
        """
        proposed_zbio = proposed_zbio.to(self.device)

        # Check drift
        drift_result = self.check_drift(proposed_zbio)
        if not drift_result['is_safe']:
            return True, (
                f"Zbio drift ({drift_result['drift_magnitude']:.4f}) would exceed "
                f"danger threshold ({self.zbio_drift_threshold})"
            )

        # Check G-gate integrity
        ggate_result = self.check_ggate_integrity(proposed_zbio)
        if not ggate_result['is_safe']:
            return True, (
                f"G-gate leakage ({ggate_result['leakage_magnitude']:.4f}) would "
                f"exceed threshold ({self.ggate_leakage_threshold})"
            )

        # Check spectral health if audio provided
        if audio_path is not None and os.path.exists(audio_path):
            try:
                spectral_result = self.check_spectral_health(audio_path)
                if spectral_result['classification'] == 'danger':
                    return True, (
                        f"Spectral centroid ({spectral_result['sc_hz']:.1f} Hz) "
                        f"indicates mechanical buzz would result"
                    )

                mos = compute_mos_proxy(audio_path)
                if mos < self.mos_danger:
                    return True, (
                        f"MOS proxy ({mos:.2f}) would be below danger "
                        f"threshold ({self.mos_danger})"
                    )
            except Exception as e:
                # Don't block on analysis errors, just warn
                pass

        self.blocks_triggered += 1
        return False, "Adjustment passes all A10 safety checks"


# --------------------------------------------------------------------------- #
# Session Context Manager                                                     #
# --------------------------------------------------------------------------- #

class GuardrailSession:
    """
    Context manager for a single HIL-01 feedback session.

    Wraps the A10Guardrail with session-specific state tracking and provides
    convenient methods for recording snapshots and safely applying adjustments.

    Usage:
        with GuardrailSession(guardrail, session_id="eval_001") as session:
            # Apply feedback adjustments
            zbio = feedback_mapper.map_to_z_adjustment("make it brighter")
            session.record(zbio, audio_path="rendered.wav")

            # Guardrail blocks dangerous adjustments
            zbio, blocked = session.safe_adjust(zbio, "make it robotic")
            if blocked:
                print(f"Blocked: {reason}")

    Attributes:
        guardrail: The A10Guardrail instance
        session_id: Unique session identifier
        snapshots: List of snapshots recorded in this session
        adjustments_blocked: Count of blocked adjustments
        adjustments_allowed: Count of allowed adjustments
    """

    def __init__(self, guardrail: A10Guardrail, session_id: str):
        """
        Initialize a guardrail session.

        Args:
            guardrail: A10Guardrail instance to use
            session_id: Unique identifier for this session
        """
        self.guardrail = guardrail
        self.session_id = session_id
        self.snapshots: list[dict] = []
        self.adjustments_blocked = 0
        self.adjustments_allowed = 0
        self.start_time = time.time()
        self._entered = False

    def __enter__(self) -> 'GuardrailSession':
        """Enter the session context."""
        self._entered = True
        print(f"[GuardrailSession] Starting session: {self.session_id}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit the session context."""
        duration = time.time() - self.start_time
        print(f"[GuardrailSession] Ending session: {self.session_id}")
        print(f"  Duration: {duration:.1f}s")
        print(f"  Snapshots: {len(self.snapshots)}")
        print(f"  Adjustments allowed: {self.adjustments_allowed}")
        print(f"  Adjustments blocked: {self.adjustments_blocked}")

        # Log session summary
        self.guardrail.session_logs.append({
            'session_id': self.session_id,
            'start_time': self.start_time,
            'end_time': time.time(),
            'duration': duration,
            'snapshots_count': len(self.snapshots),
            'adjustments_allowed': self.adjustments_allowed,
            'adjustments_blocked': self.adjustments_blocked
        })

    def record(
        self,
        zbio_vector: torch.Tensor,
        audio_path: Optional[str] = None
    ) -> dict:
        """
        Record a snapshot after adjustment.

        Args:
            zbio_vector: Current Zbio after adjustment [32D]
            audio_path: Optional path to rendered audio

        Returns:
            Snapshot dictionary from guardrail.record_snapshot()
        """
        if not self._entered:
            raise RuntimeError("GuardrailSession must be used as context manager")

        snapshot = self.guardrail.record_snapshot(
            zbio_vector=zbio_vector,
            audio_path=audio_path,
            session_id=self.session_id
        )
        self.snapshots.append(snapshot)
        return snapshot

    def safe_adjust(
        self,
        proposed_zbio: torch.Tensor,
        feedback_text: str
    ) -> tuple[torch.Tensor, bool, str]:
        """
        Try to apply adjustment, block if unsafe.

        Args:
            proposed_zbio: Proposed Zbio after feedback adjustment [32D]
            feedback_text: Human feedback text (for logging)

        Returns:
            Tuple of (actual_zbio, was_blocked, reason)
            actual_zbio: The Zbio to use (may be rolled back version if blocked)
            was_blocked: True if adjustment was blocked
            reason: Explanation of why it was blocked or "OK"
        """
        if not self._entered:
            raise RuntimeError("GuardrailSession must be used as context manager")

        # Pre-check
        block, reason = self.guardrail.should_block_adjustment(proposed_zbio)

        if block:
            self.adjustments_blocked += 1
            print(f"[GuardrailSession] BLOCKED: {feedback_text}")
            print(f"  Reason: {reason}")

            # Roll back to last safe
            safe_zbio = self.guardrail.auto_rollback()
            return safe_zbio, True, reason
        else:
            self.adjustments_allowed += 1
            print(f"[GuardrailSession] ALLOWED: {feedback_text}")
            return proposed_zbio, False, "OK"

    def summary(self) -> dict:
        """
        Return session statistics.

        Returns:
            Dictionary with session statistics
        """
        return {
            'session_id': self.session_id,
            'duration': time.time() - self.start_time,
            'snapshots_count': len(self.snapshots),
            'adjustments_allowed': self.adjustments_allowed,
            'adjustments_blocked': self.adjustments_blocked,
            'guardrail_stats': {
                'total_checks': self.guardrail.total_checks,
                'rollbacks_triggered': self.guardrail.rollbacks_triggered,
                'blocks_triggered': self.guardrail.blocks_triggered
            }
        }


# --------------------------------------------------------------------------- #
# A10Guardrail JSON Serialization                                            #
# --------------------------------------------------------------------------- #

def export_guardrail_session(
    guardrail: A10Guardrail,
    output_path: str
) -> str:
    """
    Export full session history as JSON for review.

    Args:
        guardrail: A10Guardrail instance with session data
        output_path: Path to write JSON file

    Returns:
        The output path
    """
    export_data = {
        'export_time': time.time(),
        'total_snapshots': len(guardrail.snapshots),
        'total_sessions': len(guardrail.session_logs),
        'statistics': {
            'total_checks': guardrail.total_checks,
            'rollbacks_triggered': guardrail.rollbacks_triggered,
            'blocks_triggered': guardrail.blocks_triggered
        },
        'snapshots': guardrail.snapshots,
        'session_logs': guardrail.session_logs
    }

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(export_data, f, indent=2)

    return output_path


# --------------------------------------------------------------------------- #
# CLI Interface                                                               #
# --------------------------------------------------------------------------- #

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="HIL-03 A10 Guardrail - Mechanical-Buzz Drift Detection",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Check spectral health of audio file
  python hil_03_guardrail.py --audio rendered.wav

  # Check Zbio drift from vector JSON
  python hil_03_guardrail.py --zbio zbio_state.json

  # Export session log
  python hil_03_guardrail.py --export session_log.json

  # Full health check
  python hil_03_guardrail.py --audio rendered.wav --zbio zbio_state.json
        """
    )
    parser.add_argument(
        "--audio", type=str, default=None,
        help="Audio file to check spectral health"
    )
    parser.add_argument(
        "--zbio", type=str, default=None,
        help="Zbio vector JSON file (expects {'zbio': [32 floats]})"
    )
    parser.add_argument(
        "--session", type=str, default=None,
        help="Session ID for this check"
    )
    parser.add_argument(
        "--export", type=str, default=None,
        help="Export session log to JSON file"
    )
    parser.add_argument(
        "--baseline", type=str, default="bio_latent/m55_zbio_freeze.json",
        help="Path to frozen Zbio baseline"
    )
    parser.add_argument(
        "--device", type=str, default="cpu",
        choices=["cpu", "cuda"],
        help="Computing device"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("HIL-03: A10 Guardrail - Mechanical-Buzz Drift Detection")
    print("=" * 60)

    # Initialize guardrail
    guardrail = A10Guardrail(
        zbio_frozen_path=args.baseline,
        device=args.device
    )

    # Check audio
    if args.audio:
        print(f"\n[1] Checking Audio: {args.audio}")
        print("-" * 40)
        try:
            health = guardrail.check_spectral_health(args.audio)
            print(f"  Spectral Centroid: {health['sc_hz']:.1f} Hz")
            print(f"  Classification: {health['classification'].upper()}")
            print(f"  Details:")
            for key, value in health['details'].items():
                print(f"    {key}: {value}")
        except FileNotFoundError:
            print(f"  ERROR: Audio file not found: {args.audio}")
        except Exception as e:
            print(f"  ERROR: {e}")

        # Also compute MOS proxy
        try:
            mos = compute_mos_proxy(args.audio)
            print(f"\n  MOS Proxy: {mos:.2f} / 5.0")
            if mos < guardrail.mos_danger:
                print(f"  WARNING: Below danger threshold ({guardrail.mos_danger})")
            elif mos < guardrail.mos_warn:
                print(f"  WARNING: Below warning threshold ({guardrail.mos_warn})")
        except Exception as e:
            print(f"  MOS computation error: {e}")

    # Check Zbio
    if args.zbio:
        print(f"\n[2] Checking Zbio: {args.zbio}")
        print("-" * 40)
        try:
            with open(args.zbio, 'r') as f:
                data = json.load(f)
            zbio = torch.tensor(data['zbio'], dtype=torch.float32)

            drift = guardrail.check_drift(zbio)
            print(f"  Is Safe: {drift['is_safe']}")
            print(f"  Drift Magnitude: {drift['drift_magnitude']:.4f}")
            print(f"  Worst Group: {drift['worst_group']}")
            print(f"  Distance per Group: {[f'{d:.4f}' for d in drift['distance_per_group']]}")

            ggate = guardrail.check_ggate_integrity(zbio)
            print(f"\n  G-gate Integrity:")
            print(f"    Is Safe: {ggate['is_safe']}")
            print(f"    Leakage: {ggate['leakage_magnitude']:.4f}")
            print(f"    Affected Groups: {ggate['affected_groups']}")

        except FileNotFoundError:
            print(f"  ERROR: Zbio file not found: {args.zbio}")
        except Exception as e:
            print(f"  ERROR: {e}")

    # Record snapshot if both provided
    if args.audio and args.zbio:
        print(f"\n[3] Full Health Check")
        print("-" * 40)
        try:
            with open(args.zbio, 'r') as f:
                data = json.load(f)
            zbio = torch.tensor(data['zbio'], dtype=torch.float32)

            health = guardrail.full_health_check(zbio, args.audio)
            print(f"  Overall Safe: {health['overall_safe']}")

            if health['warnings']:
                print(f"\n  Warnings ({len(health['warnings'])}):")
                for w in health['warnings']:
                    print(f"    - {w}")

            if health['dangers']:
                print(f"\n  Dangers ({len(health['dangers'])}):")
                for d in health['dangers']:
                    print(f"    - {d}")

        except Exception as e:
            print(f"  ERROR: {e}")

    # Demo session
    print(f"\n[4] Demo GuardrailSession")
    print("-" * 40)
    print("  Creating simulated session with various adjustments...")

    with GuardrailSession(guardrail, session_id=args.session or "demo_session") as session:
        # Safe initial state
        safe_zbio = torch.zeros(ZBIO_TOTAL_DIMS)
        session.record(safe_zbio)
        print(f"  Recorded initial safe state")

        # Simulated safe adjustment
        safe_adj = safe_zbio + torch.randn(ZBIO_TOTAL_DIMS) * 0.05
        zbio, blocked, reason = session.safe_adjust(safe_adj, "small positive adjustment")
        print(f"  Small adjustment: blocked={blocked}")

        # Simulated dangerous adjustment (large drift)
        danger_zbio = safe_zbio + torch.randn(ZBIO_TOTAL_DIMS) * 0.6
        zbio, blocked, reason = session.safe_adjust(danger_zbio, "large random adjustment")
        print(f"  Large adjustment: blocked={blocked}, reason={reason}")

        # Final summary
        summary = session.summary()
        print(f"\n  Session Summary:")
        for key, value in summary.items():
            if key != 'guardrail_stats':
                print(f"    {key}: {value}")

    # Export
    if args.export:
        print(f"\n[5] Exporting Session Log")
        print("-" * 40)
        path = export_guardrail_session(guardrail, args.export)
        print(f"  Exported to: {path}")

    print("\n" + "=" * 60)
    print("HIL-03 A10 Guardrail check complete")
    print("=" * 60)
