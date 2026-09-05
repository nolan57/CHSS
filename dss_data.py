"""
DSS (Differentiable Singing Synthesizer) - Data Utilities

Provides:
- SyntheticDataGenerator: generates synthetic singing audio for MVP training
- DSSDataset: loads real audio data (placeholder for future use)
- MelSpectrogram transform for spectral loss computation
"""

import torch
import torch.nn as nn
import torchaudio
from torchaudio.transforms import MelSpectrogram as TorchaudioMelSpectrogram
from dss_config import (
    SAMPLE_RATE, CONTROL_DIM,
    MEL_N_MELS, MEL_N_FFT, MEL_HOP_LENGTH, MEL_WIN_LENGTH,
    MEL_FMIN, MEL_FMAX,
    F0_MIN, F0_MAX,
    TENSION_MAX, AIRFLOW_MAX, ATTACK_MAX,
    R_MAX, R_MIN, OMEGA_MAX, OMEGA_MIN,
)


# ============================================================
# MelSpectrogram (wrapper for spectral loss)
# ============================================================
class MelSpectrogram(nn.Module):
    """Log mel spectrogram for spectral loss computation."""

    def __init__(self, sample_rate=SAMPLE_RATE, n_mels=MEL_N_MELS,
                 n_fft=MEL_N_FFT, hop_length=MEL_HOP_LENGTH,
                 win_length=MEL_WIN_LENGTH, fmin=MEL_FMIN, fmax=MEL_FMAX):
        super().__init__()
        # torchaudio >= 2.x renamed fmin/fmax -> f_min/f_max (environment compat)
        try:
            self._mel = TorchaudioMelSpectrogram(
                sample_rate=sample_rate,
                n_mels=n_mels,
                n_fft=n_fft,
                hop_length=hop_length,
                win_length=win_length,
                fmin=fmin,
                fmax=fmax,
            )
        except TypeError:
            self._mel = TorchaudioMelSpectrogram(
                sample_rate=sample_rate,
                n_mels=n_mels,
                n_fft=n_fft,
                hop_length=hop_length,
                win_length=win_length,
                f_min=fmin,
                f_max=fmax,
            )

    def forward(self, x):
        """
        Args:
            x: (batch, time) - audio waveform
        Returns:
            log_spec: (batch, n_mels, time_frames) - log mel spectrogram
        """
        mel = self._mel(x)  # (batch, n_mels, time_frames)
        log_spec = torch.log(mel + 1e-6)  # (batch, n_mels, time_frames)
        return log_spec


# ============================================================
# SyntheticDataGenerator (for MVP training)
# ============================================================
class SyntheticDataGenerator:
    """Generate synthetic singing audio for MVP training.

    Creates simple sine-wave-based singing audio with controllable parameters.
    This is sufficient for MVP validation since the DSP engine is differentiable
    and we can verify that gradients flow correctly.

    For real data training, replace this with DSSDataset.
    """

    def __init__(self, sample_rate=SAMPLE_RATE, duration=1.0, f0_mean=440.0, f0_std=50.0):
        self.sample_rate = sample_rate
        self.duration = duration
        self.f0_mean = f0_mean
        self.f0_std = f0_std
        self.mel_spec = MelSpectrogram(sample_rate=sample_rate)

    def generate(self, batch_size=1):
        """Generate a batch of synthetic singing audio with random control parameters.

        Returns:
            audio: (batch, time) - synthesized audio
            control_params: dict - control parameters used to generate
            mel_target: (batch, n_mels, time_frames) - mel spectrogram of target
        """
        device = 'cpu'

        # Random control parameters
        f0 = torch.randn(batch_size, device=device) * self.f0_std + self.f0_mean
        f0 = f0.clamp(F0_MIN, F0_MAX)

        tension = torch.rand(batch_size, device=device) * TENSION_MAX
        airflow = torch.rand(batch_size, device=device) * AIRFLOW_MAX
        larynx_r = torch.rand(batch_size, device=device) * (R_MAX - R_MIN) + R_MIN
        resonance_omega = torch.rand(batch_size, device=device) * (OMEGA_MAX - OMEGA_MIN) + OMEGA_MIN
        attack = torch.rand(batch_size, device=device) * ATTACK_MAX

        # Convert to DSP params
        audio_length = int(self.sample_rate * self.duration)

        # Generate audio using simple sine oscillator (ground truth)
        t = torch.arange(audio_length, device=device).float()
        t = t.unsqueeze(0)  # (1, time)
        phase = 2.0 * torch.pi * f0.unsqueeze(1) * t / self.sample_rate
        audio = torch.sin(phase)

        # Add some harmonics for realism
        audio = audio + 0.3 * torch.sin(2 * phase) + 0.1 * torch.sin(3 * phase)

        # Compute mel spectrogram of target
        with torch.no_grad():
            mel_target = self.mel_spec(audio)

        control_params = {
            'f0': f0,
            'tension': tension,
            'airflow': airflow,
            'larynx_r': larynx_r,
            'resonance_omega': resonance_omega,
            'attack': attack,
        }

        return audio, control_params, mel_target

    def generate_from_params(self, params):
        """Generate audio from given control parameters.

        Args:
            params: dict - control parameters
        Returns:
            audio: (batch, time) - synthesized audio
        """
        device = params['f0'].device
        batch_size = params['f0'].shape[0]
        audio_length = int(self.sample_rate * self.duration)

        f0 = params['f0']

        t = torch.arange(audio_length, device=device).float()
        t = t.unsqueeze(0)
        phase = 2.0 * torch.pi * f0.unsqueeze(1) * t / self.sample_rate
        audio = torch.sin(phase)
        audio = audio + 0.3 * torch.sin(2 * phase) + 0.1 * torch.sin(3 * phase)

        return audio


# ============================================================
# DSSDataset (placeholder for real data)
# ============================================================
class DSSDataset(torch.utils.data.Dataset):
    """Dataset for loading real singing audio data.

    Expected directory structure:
        data/
            train/
                singer1/
                    audio1.wav
                    audio2.wav
                    ...
                singer2/
                    ...
            val/
                ...

    Each audio file should be a single-singer, unaccompanied vocal recording.
    Control parameters (F0, etc.) should be annotated in a sidecar file or
    inferred from the audio.

    Phase 0: This is a placeholder. Implement data loading logic as needed.
    """

    def __init__(self, data_dir, split='train', sample_rate=SAMPLE_RATE):
        self.data_dir = data_dir
        self.split = split
        self.sample_rate = sample_rate
        # TODO: implement data loading
        # - List all audio files in split directory
        # - Load control parameters from sidecar files or infer
        # - Apply any data augmentation
        raise NotImplementedError("DSSDataset not yet implemented. Use SyntheticDataGenerator for MVP.")

    def __len__(self):
        raise NotImplementedError

    def __getitem__(self, idx):
        raise NotImplementedError


# Data collator
def collate_fn(batch):
    """Collate function for DataLoader."""
    # batch = [(audio, params, mel), ...]
    # TODO: implement when real data is available
    return batch[0]  # placeholder: return first item
