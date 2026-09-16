"""V4.1 — flow-matching M6 renderer smoke battery.

Gates the v4.1 primary path (DSS M6 Strategic Correction v2.1 Final):

  T1  A12 hard bound: α = α_max·sigmoid(α_raw) ∈ [0, 0.3] by construction
      (σ(a) ≤ 1 ⇒ α ≤ α_max for all finite + infinite a).
  T2  A17 seed contract: equal seed ⇒ bit-identical output; different
      seed ⇒ different draw; global torch RNG state untouched; seed=None ⇒
      entropy draw.
  T3  8-step Euler (and midpoint) produce finite, shape-correct Δy | residual
      magnitude in a sane band; two schemes' outputs are close (both solve
      the same field) but not required to match.
  T4  train_loss: fm term finite, backward computes gradients into every
      component (encoder + velocity net + alpha), band term is scalar ≥ 0.
  T5  RTF estimate: mean wall-time per second of audio @ 16 kHz over N_RUNS
      synthesis calls — records, does not gate on CPU (acceptance target
      RTF < 0.02 on GPU).

Run:  python verify_m6_flow_v41.py
Writes: v41_flow_verify.json
"""
import json
import os
import time

import numpy as np
import torch
import torch.nn as nn

PASS, FAIL = [], []
RESULTS = []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    RESULTS.append({"name": name, "pass": bool(cond), "detail": detail})
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def main():
    torch.manual_seed(0)
    from m6_flowmatch import M6FlowRenderer, PerceptualEmbedder, perceptual_loss
    model = M6FlowRenderer()
    model.eval()
    N = 16000
    SR = 16000
    y_dsp = torch.randn(1, 1, N) * 0.1
    z = torch.randn(1, N, 32) * 0.5
    c = torch.rand(1, N, 6)

    # ---------------- T1: A12 hard bound ----------------
    alpha_vals = []
    for r in [-1e9, -5.0, -0.7, 0.0, 3.0, 5.0, 1e9]:
        model.alpha_raw.data.fill_(r)
        a = float((model.max_alpha * torch.sigmoid(model.alpha_raw)).detach())
        alpha_vals.append((r, a))
    bounded = all(-1e-6 <= a <= model.max_alpha + 1e-6
                  for _, a in alpha_vals)
    check("T1 A12 α = α_max·sigmoid ∈ [0, 0.3] for ±∞/finite raw",
          bounded, " ".join(f"{r}:{a:.4f}" for r, a in alpha_vals))

    # ---------------- T2: A17 seed contract ----------------
    model.alpha_raw.data.fill_(-0.7)
    s1a = model.sample(y_dsp, z, c, steps=8, seed=7)["y_final"]
    s1b = model.sample(y_dsp, z, c, steps=8, seed=7)["y_final"]
    s2 = model.sample(y_dsp, z, c, steps=8, seed=8)["y_final"]
    equal_seed_identical = torch.equal(s1a, s1b)
    diff_seed_differs = not torch.equal(s1a, s2)
    check("T2 A17 equal seed -> bit-identical y_final",
          equal_seed_identical, f"max abs diff={float((s1a - s1b).abs().max()):.2e}")
    check("T2 A17 different seed -> different sample",
          diff_seed_differs,
          f"max abs diff={float((s1a - s2).abs().max()):.2e}")

    state_before = torch.get_rng_state().clone()
    _ = model.sample(y_dsp, z, c, steps=8, seed=7)
    state_after = torch.get_rng_state()
    check("T2 A17 seed draw leaves global torch RNG untouched",
          torch.equal(state_before, state_after))
    args, kwargs = {}, {}
    with torch.no_grad():
        ent_a = model.sample(y_dsp, z, c, steps=8, seed=None)["y_final"]
    ent_b = model.sample(y_dsp, z, c, steps=8, seed=None)["y_final"]
    check("T2 A17 seed=None -> fresh entropy draw",
          not torch.equal(ent_a, ent_b),
          f"max abs diff={float((ent_a - ent_b).abs().max()):.2e}")

    # ---------------- T3: 8-step sampling finite + sane ----------------
    eul = model.sample(y_dsp, z, c, steps=8, seed=42)
    mid = model.sample(y_dsp, z, c, steps=8, euler_scheme="midpoint", seed=42)
    dy_e, dy_m = eul["dy"], mid["dy"]
    finite = bool(torch.isfinite(dy_e).all()) and bool(torch.isfinite(dy_m).all())
    check("T3 8-step Euler + midpoint finite, aligned dims",
          finite and dy_e.shape == dy_m.shape == y_dsp.shape,
          f"euler |Δy|={float(dy_e.abs().mean()):.3f} "
          f"mid {float(dy_m.abs().mean()):.3f}")
    rel = float((dy_e - dy_m).norm() / (dy_e.norm() + 1e-9))
    check("T3 two schemes approximate the same field (rel diff < 0.5)",
          rel < 0.5, f"rel={rel:.3f}")
    dy_amp = float(dy_e.abs().max())
    alpha_m = float(model.max_alpha * torch.sigmoid(model.alpha_raw).detach())
    check("T3 residual bounded by A12 at synthesis (α·|Δy| ≤ 2× y_dsp peak)",
          alpha_m * dy_amp <= 2.0 * float(y_dsp.abs().max()),
          f"α·max|Δy|={alpha_m*dy_amp:.3f} y_dsp peak={float(y_dsp.abs().max()):.3f}")

    # ---------------- T4: train_loss + backward ----------------
    model.train()
    residual = torch.randn(1, 1, N, dtype=torch.float32) * 0.05 \
        * torch.sin(torch.arange(N, dtype=torch.float32) / 40.0)[None, None]
    loss_d = model.train_loss(y_dsp, z, c, residual, band_w=1.0, phys_w=1.0)
    fm_loss = loss_d["fm"]
    band_loss = loss_d["band"]
    phys_loss = loss_d["phys"]
    fm_loss.backward()
    groups = {"in_conv": model.in_conv.conv.weight,
              "film": model.blocks[0].film.weight,
              "velnet_in": model.vel_net.enc_blocks[0].conv1.weight,
              "alpha": model.alpha_raw}
    dead = [k for k, p in groups.items()
            if p.grad is None or float(p.grad.abs().sum()) == 0.0]
    check("T4 conditional-flow-matching loss finite + backward reaches all",
          bool(torch.isfinite(fm_loss)) and not dead,
          f"fm={float(fm_loss):.4f} band={float(band_loss):.4f} "
          f"phys={float(phys_loss):.4f} "
          f"dead: {dead if dead else 'none'}")
    model.eval()

    # ---------------- T6: per-band physical-prior branch ----------------
    pb = M6FlowRenderer(per_band=True)
    pb.eval()
    s_pb = pb.sample(y_dsp, z, c, steps=4, seed=3)["y_final"]
    pb.train()
    loss_pb = pb.train_loss(y_dsp, z, c, residual, band_w=1.0, phys_w=1.0)
    loss_pb["fm"].backward()
    pdead = [k for k, p in {"gate0": pb.band_gates[0].weight,
                            "vel_in": pb.vel_net.enc_blocks[0].conv1.weight,
                            "alpha": pb.alpha_raw}.items()
             if p.grad is None or float(p.grad.abs().sum()) == 0.0]
    check("T6 per-band conditioning runs + backward reaches gates",
          (torch.isfinite(s_pb).all()
           and torch.isfinite(loss_pb["fm"])
           and not pdead),
          f"|y_final|={float(s_pb.abs().mean()):.3f} fm={float(loss_pb['fm']):.4f} "
          f"dead: {pdead if pdead else 'none'}")
    pb.eval()

    # ---------------- T7: perceptual embedding hook (V4.1-04) -------------
    emb_empty = PerceptualEmbedder(model_type="clap", path=None)
    perc_empty = perceptual_loss(y_dsp, y_dsp + residual, emb_empty)
    check("T7 perceptual loss no-op without weights (=0.0, no crash)",
          perc_empty == 0.0 and not emb_empty.available,
          f"loss={float(perc_empty)} available={emb_empty.available}")

    class _MockEmb(nn.Module):
        def __init__(self):
            super().__init__()
            self.available = True

        def embed_audio(self, wav):
            x = wav.squeeze(1)
            return x.mean(dim=-1, keepdim=True).expand(-1, 8)

    emb_mock = _MockEmb()
    gan = y_dsp + residual
    sim = perceptual_loss(y_dsp, gan, emb_mock)
    sim2 = perceptual_loss(gan, gan, emb_mock)
    check("T7 mock embedder alignment: cosine≠0 and identical=0",
          float(sim) > 0 and abs(float(sim2)) < 1e-6,
          f"diff-cos={float(sim):.4f} same-cos={float(sim2):.4f}")

    model.train()
    lw = model.train_loss(y_dsp, z, c, residual, band_w=1.0, phys_w=1.0,
                          perceptual_w=1.0, embedder=emb_mock, y_real=gan)
    lw["perc"].backward()
    pad = [k for k, p in {"film": model.blocks[0].film.weight,
                          "alpha": model.alpha_raw}.items()
           if p.grad is None or float(p.grad.abs().sum()) == 0.0]
    check("T7 perceptual loss finite + backward reaches renderer",
          torch.isfinite(lw["perc"]) and not pad,
          f"perc={float(lw['perc']):.4f} fm={float(lw['fm']):.4f} "
          f"dead: {pad if pad else 'none'}")
    model.eval()

    # ---------------- T5: RTF estimate (record only) ----------------
    t0 = time.perf_counter()
    for _ in range(3):
        _ = model.sample(y_dsp, z, c, steps=8, seed=1)
    elapsed = (time.perf_counter() - t0) / 3
    audio_sec = N / SR
    rtf = elapsed / audio_sec
    check("T5 samples 1s audio in-process (duration recorded, CPU==unoptimized)",
          elapsed > 0, f"mean {elapsed*1000:.1f} ms/1s audio, RTF~{rtf:.3f} (CPU)")

    payload = {"results": RESULTS, "alpha_vals": dict(alpha_vals),
               "rtf_cpu": rtf, "mode": "v4.1 flow-matching M6 smoke"}
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "v41_flow_verify.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1)
    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} passed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())