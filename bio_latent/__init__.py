"""Bio-Latent-VAE v2 (Project Causality M5) — see bio_vae.py for the spec
mapping to docs/modules/M5_BioLatent/M5_Architecture_Design_Document_v2.0.md."""
from .bio_vae import (BioLatentVAE, A_GROUP, Z_GROUPS, Z_GROUP_DIM, Z_DIM,
                      CONTROL_KEYS, BIO_AUX_KEYS, ACOUSTIC_KEYS, RANGES,
                      VIBRATO_BAND, FRAME_RATE)
from . import losses, data

__all__ = ["BioLatentVAE", "A_GROUP", "Z_GROUPS", "Z_GROUP_DIM", "Z_DIM",
           "CONTROL_KEYS", "BIO_AUX_KEYS", "ACOUSTIC_KEYS", "RANGES",
           "VIBRATO_BAND", "FRAME_RATE", "losses", "data"]
