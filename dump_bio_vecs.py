"""Dump the fixed style/speaker embedding vectors (bank row 0) the exported
bio-inversion graph consumes, for the ENG-SYS-01 voice integration.

Output: cpp/bio_vecs.bin — f64 style_vec[16] + f64 speaker_vec[16].
"""
import os
import struct

import torch

BASE = os.path.dirname(os.path.abspath(__file__))
from bio_latent import BioLatentVAE

ck = torch.load(os.path.join(BASE, "checkpoints",
                             "bio_latent_v42_real_final.pth"),
                map_location="cpu", weights_only=False)
model = BioLatentVAE(
    hidden_dim=ck["args"].get("hidden", ck["args"].get("hidden_dim", 64)),
    n_speakers=ck["model"]["speaker_bank.weight"].shape[0],
    n_styles=ck["model"]["style_bank.weight"].shape[0])
model.load_state_dict(ck["model"])
style_vec = model.style_bank(torch.tensor([0])).detach().reshape(-1).numpy()
spk_vec = model.speaker_bank(torch.tensor([0])).detach().reshape(-1).numpy()
out = os.path.join(BASE, "cpp", "bio_vecs.bin")
with open(out, "wb") as f:
    f.write(style_vec.astype("float64").tobytes())
    f.write(spk_vec.astype("float64").tobytes())
print("[bio-vecs] style", style_vec.shape, "speaker", spk_vec.shape,
      "->", out)
