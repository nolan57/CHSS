"""ENG-AI-01/02 asset exporter: Flow-M6 (M6FlowRenderer) -> two ONNX graphs
(encoder context + velocity field), plus fixed deterministic inputs and the
torch reference sample (seed contract) for the cross-engine 1e-3 gate.

Graphs (opset 17, fp32):
    cpp/ai_enc.onnx   (y_dsp [B,1,N], zbio [B,32], controls [B,6])
                      -> (h_T [B,48,N], band_in [B,1,N], cond [B,38])
    cpp/ai_vel.onnx   (inp [B,4,N], t [B], cond [B,38]) -> v [B,1,N]
The 8-step Euler loop and the A17-seeded x0 draw stay OUTSIDE the graphs
(ONNX has no seeded RNG; the A17 bit-identity contract is within-engine).
D1: cross-engine agreement is behavioral — rel err <= 1e-3 (fp32).

Also exports:
    cpp/ai_gate_in.bin   fixed y_dsp/zbio/controls + x0(seed=1234)
    cpp/ai_gate_ref.bin  torch reference dy, alpha, y_final (8-step Euler)
    cpp/ai_gate_meta.json
And the KAN bio-inversion export is handled separately (verify_kan_*).
"""
import json
import os
import struct
import time

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")

from m6_flowmatch import M6FlowRenderer
from m6_resnet import ALPHA_MAX, CONTROL_DIM, Z_DIM


class EncWrap(torch.nn.Module):
    """encoder_features + per-band prior fusion, ONNX-friendly outputs."""

    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, y_dsp, zbio, controls):
        h, branches, cond = self.m.encoder_features(y_dsp, zbio, controls)
        band_in = self.m._band_input(branches, cond)
        return h.transpose(1, 2), band_in, cond


class VelWrap(torch.nn.Module):
    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, inp, t, cond):
        return self.m.vel_net(inp, t, cond)


def main():
    torch.manual_seed(0)
    ckpt = torch.load(os.path.join(BASE, "checkpoints", "m6flow_final.pth"),
                      map_location="cpu", weights_only=False)
    model = M6FlowRenderer(channels=48, flow_channels=32,
                           flow_levels=(32, 64, 128), per_band=True)
    model.load_state_dict(ckpt["model"])
    model.eval()

    # fixed deterministic inputs (N = 1 s @ 16 kHz; conditioning is
    # PER-FRAME [B,N,Cd], mirroring verify_m6_flow_v41.py / training)
    B, N = 1, 16000
    t16 = torch.arange(N, dtype=torch.float32) / 16000.0
    y_dsp = (0.05 * torch.sin(2 * np.pi * 200.0 * t16)
             + 0.02 * torch.sin(2 * np.pi * 613.0 * t16))[None, None, :]
    zg = torch.Generator().manual_seed(777)
    zbio = (torch.randn(1, 32, generator=zg) * 0.5).expand(B, N, 32).contiguous()
    c1 = torch.tensor([[200.0 / 1200.0, 0.5, 0.5, 0.5, 0.5,
                        0.5 / 1.1781]])
    controls = c1.expand(B, N, 6).contiguous()

    with torch.no_grad():
        ref = model.sample(y_dsp, zbio, controls, steps=8, seed=1234)
    dy_ref = ref["dy"][0, 0].numpy()
    alpha = float(ref["alpha"])
    y_final_ref = ref["y_final"][0, 0].numpy()
    x0 = ref["x0"][0, 0].numpy()

    # export the two graphs
    enc = EncWrap(model).eval()
    vel = VelWrap(model).eval()
    with torch.no_grad():
        torch.onnx.export(
            enc, (y_dsp, zbio, controls),
            os.path.join(CPP, "ai_enc.onnx"),
            input_names=["y_dsp", "zbio", "controls"],
            output_names=["h_T", "band_in", "cond"],
            dynamic_axes={"y_dsp": {0: "b", 2: "n"},
                          "zbio": {0: "b"}, "controls": {0: "b"},
                          "h_T": {0: "b", 2: "n"},
                          "band_in": {0: "b", 2: "n"}, "cond": {0: "b"}},
            opset_version=17, dynamo=False, do_constant_folding=True)
        h_T, band_in, cond = enc(y_dsp, zbio, controls)
        inp = torch.cat([torch.from_numpy(x0[None, None, :]), y_dsp, h_T,
                         band_in], dim=1)
        t0v = torch.zeros(B)
        torch.onnx.export(
            vel, (inp, t0v, cond),
            os.path.join(CPP, "ai_vel.onnx"),
            input_names=["inp", "t", "cond"],
            output_names=["v"],
            dynamic_axes={"inp": {0: "b", 2: "n"}, "t": {0: "b"},
                          "cond": {0: "b"}, "v": {0: "b", 2: "n"}},
            opset_version=17, dynamo=False, do_constant_folding=True)

    # gate binaries: fixed inputs + torch reference
    with open(os.path.join(CPP, "ai_gate_in.bin"), "wb") as f:
        f.write(struct.pack("<i", N))
        f.write(y_dsp[0, 0].numpy().astype(np.float64).tobytes())
        f.write(zbio[0].numpy().astype(np.float64).tobytes())
        f.write(controls[0].numpy().astype(np.float64).tobytes())
        f.write(x0.astype(np.float64).tobytes())
    with open(os.path.join(CPP, "ai_gate_ref.bin"), "wb") as f:
        f.write(struct.pack("<d", alpha))
        f.write(dy_ref.astype(np.float64).tobytes())
        f.write(y_final_ref.astype(np.float64).tobytes())

    meta = {"date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "ckpt": "checkpoints/m6flow_final.pth",
            "steps": 8, "seed": 1234, "alpha": alpha,
            "N": N, "B": B, "z_dim": Z_DIM, "control_dim": CONTROL_DIM,
            "alpha_max": ALPHA_MAX,
            "controls_convention": "[200Hz,0.5,0.5,0.5,0.5,0.5] / "
                                   "[1200,1,1,1,1,1.1781]",
            "graphs": ["ai_enc.onnx", "ai_vel.onnx"]}
    with open(os.path.join(CPP, "ai_gate_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(f"[ai-export] alpha={alpha:.6f} dy||·||={np.linalg.norm(dy_ref):.4f} "
          f"y_final||·||={np.linalg.norm(y_final_ref):.4f} -> cpp/ai_*.onnx")


if __name__ == "__main__":
    main()
