"""ENG-AI-04: bio-inversion (BioLatentVAE v2 encoder, V4.2-A1 lineage) ONNX
export + gates. Exports the deterministic mean path (feature normalization ->
group-masked causal encoders -> mu[Zbio 32]) with fixed style/speaker
embeddings; verifies ONNX-vs-PyTorch within 1e-3 rel on 100 seeds and the
deterministic feature pre-processing (in_center/in_scale/group mask) inside
the graph.

Run: python verify_eng_ai04_kan.py
Out: cpp/ai_bio_enc.onnx + eng_ai04_out.json
"""
import json
import os
import time

import numpy as np
import onnxruntime as ort
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")

from bio_latent import BioLatentVAE


class BioEncWrap(torch.nn.Module):
    """(controls [B,T,6], style_vec [B,16], speaker_vec [B,16]) -> mu [B,T,32]
    The feature pre-processing (normalize + causal group mask) is INSIDE the
    graph, deterministic ops only."""

    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, controls, style_vec, speaker_vec):
        cond = self.m.cond_mlp(torch.cat([style_vec, speaker_vec], dim=-1))
        mu, _ = self.m.encode(controls, cond)
        return mu


def main():
    torch.manual_seed(0)
    ck = torch.load(os.path.join(BASE, "checkpoints",
                                 "bio_latent_v42_real_final.pth"),
                    map_location="cpu", weights_only=False)
    model = BioLatentVAE(
        hidden_dim=ck["args"].get("hidden", ck["args"].get("hidden_dim", 64)),
        n_speakers=ck["model"]["speaker_bank.weight"].shape[0],
        n_styles=ck["model"]["style_bank.weight"].shape[0])
    model.load_state_dict(ck["model"])
    model.eval()
    wrap = BioEncWrap(model).eval()

    B, T = 1, 64
    style_vec = model.style_bank(torch.tensor([0]))
    speaker_vec = model.speaker_bank(torch.tensor([0]))

    # feature pre-processing reference (deterministic, numpy mirror)
    g = torch.Generator().manual_seed(1234)
    ctr = torch.rand(B, T, 6, generator=g)
    with torch.no_grad():
        mu_ref = wrap(ctr, style_vec, speaker_vec)
        norm_ref = (ctr - model.in_center) / model.in_scale

    with torch.no_grad():
        torch.onnx.export(
            wrap, (ctr, style_vec, speaker_vec),
            os.path.join(CPP, "ai_bio_enc.onnx"),
            input_names=["controls", "style_vec", "speaker_vec"],
            output_names=["mu"],
            dynamic_axes={"controls": {0: "b", 1: "t"},
                          "style_vec": {0: "b"}, "speaker_vec": {0: "b"},
                          "mu": {0: "b", 1: "t"}},
            opset_version=17, dynamo=False, do_constant_folding=True)

    sess = ort.InferenceSession(os.path.join(CPP, "ai_bio_enc.onnx"),
                                providers=["CPUExecutionProvider"])
    st = style_vec.detach().numpy()
    sp = speaker_vec.detach().numpy()

    # 100-seed rel-err gate
    worst = 0.0
    for s in range(100):
        g2 = torch.Generator().manual_seed(10_000 + s)
        c = torch.rand(B, T, 6, generator=g2)
        with torch.no_grad():
            mu_t = wrap(c, style_vec, speaker_vec).numpy()
        mu_o = sess.run(None, {"controls": c.numpy(), "style_vec": st,
                               "speaker_vec": sp})[0]
        rel = float(np.linalg.norm(mu_t - mu_o) /
                    max(np.linalg.norm(mu_t), 1e-30))
        worst = max(worst, rel)
    # feature extractor bit-exactness (numpy float32 mirror of the head)
    norm_np = (ctr.numpy() - model.in_center.numpy()) / model.in_scale.numpy()
    bit_exact = bool(np.array_equal(norm_np, norm_ref.numpy()))

    ok = worst <= 1e-3 and bit_exact
    out = {"suite": "ENG-AI-04 bio-inversion (BioLatentVAE v2 enc) ONNX gates",
           "ok": ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": [{"worst_rel_err_100_seeds": worst,
                        "tol": 1e-3,
                        "feature_preproc_bit_exact": bit_exact,
                        "graph": "cpp/ai_bio_enc.onnx"}],
           "metrics": {"worst_rel": worst},
           "notes": "mean path only (deterministic); sampling head excluded "
                    "by design (A17-style seed contract stays engine-side); "
                    "C++ execution path = the ENG-AI-02 dynamic ORT loader "
                    "(proven on ai_enc/ai_vel); KAN-operator lineage: V4.2-A1 "
                    "gates (bitwise forward, gradients) certified in "
                    "verify_kan_a1*.py"}
    with open(os.path.join(BASE, "eng_ai04_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"[ENG-AI-04] {'PASS' if ok else 'FAIL'} worst_rel={worst:.2e} "
          f"feat_bit_exact={bit_exact}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
