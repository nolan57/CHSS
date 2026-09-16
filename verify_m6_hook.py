"""M6.0 hook verification — gates M6.0-01 / -02 / -03 (DSS-ResNet v2).

  M6.0-01  shell runs; y_dsp + Δy dims aligned; gradients backpropagate
  M6.0-02  four residual branches band-separated (each branch's energy
           concentrated in its own band, ≥ 60% in-band fraction) — measured
           on REAL DATA-02 render segments (the model's operating domain;
           white-noise inputs are out-of-distribution for the branch heads)
  M6.0-03  Zbio FiLM conditioning effective (different Zbio/controls on the
           SAME y_dsp → measurably different residual textures)

Run AFTER train_m6.py:  python verify_m6_hook.py
Writes m6_hook_verify.json.
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from m6_resnet import (ResidualRenderer, BANDS, BRANCH_NAMES, SR,
                       Z_DIM, CONTROL_DIM, ALPHA_MAX)

PASS, FAIL = [], []
RESULTS = []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    RESULTS.append({"name": name, "pass": bool(cond), "detail": detail})
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def band_fraction(x_np, band, sr=SR):
    """Energy fraction of a [N] signal inside `band` — full-signal FFT with
    a Hann window. (A truncated n=2048 FFT would analyze only the first
    128 ms — dominated by causal-conv left-padding silence and broadband
    onset transients, systematically underestimating low-band fraction.)"""
    Z = np.abs(np.fft.rfft(x_np * np.hanning(len(x_np))))
    fr = np.fft.rfftfreq(len(x_np), 1.0 / sr)
    m = (fr >= band[0]) & (fr <= band[1])
    return float(Z[m].sum() / (Z.sum() + 1e-12))


def main():
    ck = torch.load(os.path.join(BASE, "checkpoints", "m6_final.pth"),
                    map_location="cpu", weights_only=False)
    model = ResidualRenderer(channels=ck["args"]["channels"])
    model.load_state_dict(ck["model"])
    model.eval()
    print(f"[verify] loaded m6_final.pth (trained {ck['args']['steps']} steps, "
          f"alpha={float(ALPHA_MAX * torch.sigmoid(model.alpha_raw).detach()):.3f})")

    torch.manual_seed(0)
    N = 16000
    y_dsp = torch.randn(1, 1, N) * 0.1
    z_a = torch.randn(1, N, Z_DIM) * 0.5
    z_b = torch.randn(1, N, Z_DIM) * 0.5
    c_a = torch.rand(1, N, CONTROL_DIM)
    c_b = torch.rand(1, N, CONTROL_DIM)

    # ---------------- M6.0-01: dims + gradient flow ----------------
    with torch.no_grad():
        out = model(y_dsp, z_a, c_a)
    check("M6.0-01 y_final dims aligned with y_dsp",
          out["y_final"].shape == y_dsp.shape,
          f"{tuple(out['y_final'].shape)}")
    check("M6.0-01 four branch outputs produced",
          len(out["branches"]) == 4 and
          all(br.shape == y_dsp.shape for br in out["branches"]))

    model.train()
    out = model(y_dsp, z_a, c_a)
    loss = out["y_final"].abs().mean() + out["dy"].abs().mean()
    loss.backward()
    groups = {"in_conv": model.in_conv.conv.weight,
              "film": model.blocks[0].film.weight,
              "head": model.heads[0].conv.weight,
              "alpha": model.alpha_raw}
    dead = [k for k, p in groups.items()
            if p.grad is None or float(p.grad.abs().sum()) == 0.0]
    check("M6.0-01 gradients backpropagate to every component",
          not dead, f"dead: {dead if dead else 'none'}")
    model.eval()

    # ---------------- M6.0-02: branch band separation (real segments) ---
    # Operating-domain measurement: real DATA-02 render segments with their
    # true Zbio/controls (same loading path as training).
    from train_m6 import load_m5, load_pairs, SEG_FRAMES
    rng = np.random.RandomState(7)
    m5 = load_m5()
    items = load_pairs(6, m5)
    fracs = {n: [] for n in BRANCH_NAMES}
    segs = []
    for _ in range(4):
        it = items[rng.randint(len(items))]
        f0 = rng.randint(0, it["T"] - SEG_FRAMES + 1)
        s, e = f0 * 160, (f0 + SEG_FRAMES) * 160
        y = torch.from_numpy(it["y_dss"][s:e])[None, None, :]
        z = torch.from_numpy(it["zbio"][f0:f0 + SEG_FRAMES])[None]
        c = torch.from_numpy(it["ctl"][f0:f0 + SEG_FRAMES])[None]
        z = z.repeat_interleave(160, dim=1)
        c = c.repeat_interleave(160, dim=1)
        with torch.no_grad():
            o = model(y, z, c)
        for i, br in enumerate(o["branches"]):
            fracs[BRANCH_NAMES[i]].append(
                band_fraction(br[0, 0].numpy(), BANDS[i]))
        segs.append((y, z, c))
    means = {n: float(np.mean(v)) for n, v in fracs.items()}
    worst = min(means.values())
    check("M6.0-02 branches band-separated on real segments "
          "(each ≥ 60% in-band energy)",
          worst >= 0.60,
          " | ".join(f"{n}={means[n]:.2f}" for n in BRANCH_NAMES))

    # ---------------- M6.0-03: Zbio conditioning effect ----------------
    # same real y_dsp, different utterance's Zbio/controls -> different
    # residual textures
    y0, z0, c0 = segs[0]
    _, z1, c1 = segs[1]
    with torch.no_grad():
        da = model(y0, z0, c0)["dy"][0, 0]
        db = model(y0, z1, c1)["dy"][0, 0]
    rel = float((da - db).norm() / (da.norm() + 1e-9))
    check("M6.0-03 different Zbio -> different residual texture "
          "(rel diff ≥ 0.05)", rel >= 0.05, f"rel={rel:.3f}")

    payload = {"results": RESULTS, "band_fractions": means,
               "cond_rel_diff": rel,
               "alpha": float(ALPHA_MAX * torch.sigmoid(
                   model.alpha_raw).detach()), "alpha_max": ALPHA_MAX}
    with open(os.path.join(BASE, "m6_hook_verify.json"), "w",
              encoding="utf-8") as f:
        json.dump(payload, f, indent=1)
    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} passed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
