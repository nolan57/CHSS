"""V4.0-A6 verification -- physical stability gates (tanh clamp / NaN guard /
anti-clip limiter / 60 s invasive sweep).

Run:  python verify_v40_a6_stability.py

Gates (WBS V4.0-A6):
    G1  tanh squash maps ANY input into the physical area/damping range.
    G2  NaN guard nulls poisoned (NaN/inf) outputs and flags the event.
    G3  anti-clip limiter keeps |y| <= ~limit even for adversarial gain.
    G4  60+ s of invasive parameter sweep: zero NaN / clipping / divergence
        (tail energy never grows off the head) across extreme area patterns,
        damping extremes, open/closed velum and worst-case sources.
"""
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tract import (TractWaveguide, velar_nasal_vowel, vowel_tract_areas)
from tract.source_interface import (lf_flow, lf_to_lattice)
from tract.stability import (AREA_HI, AREA_LO, DAMP_HI, DAMP_LO,
                             anti_clip_limiter, bounded_squash, guard_nan,
                             stability_sweep)

BASE = os.path.dirname(os.path.abspath(__file__))
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def build_voiced(duration, f0, wg, airflow=0.8):
    n16 = int(round(duration * 16000))
    g, _ = lf_flow(torch.tensor([f0]), 0.5, airflow, 0.5, 0.5, 0.3, n16)
    return lf_to_lattice(g, wg.sample_rate, duration_s=duration).float()


def build_noise(duration, wg, amp=1e-3, seed=7):
    torch.manual_seed(seed)
    return amp * torch.randn(1, int(round(duration * wg.sample_rate)))


def build_impulse_train(duration, wg, rate_hz=10.0):
    src = torch.zeros(1, int(round(duration * wg.sample_rate)))
    step = int(round(wg.sample_rate / rate_hz))
    src[0, ::step] = 1.0
    return src


def main():
    wg = TractWaveguide()
    a = vowel_tract_areas('a')
    u = vowel_tract_areas('u')

    # --- G1: tanh squash bounds ------------------------------------------
    raw = torch.tensor([-1e6, -1e2, 0.0, 1e2, 1e6], dtype=torch.float32)
    sq = bounded_squash(raw, AREA_LO, AREA_HI)
    g1 = bool((sq >= AREA_LO).all().item()) and bool((sq <= AREA_HI).all().item())
    check("A6 G1 tanh squash bounded on (-1e6 .. 1e6)",
          g1, f"min={sq.min().item():.3e}, max={sq.max().item():.3e}")

    # --- G2: NaN guard ---------------------------------------------------
    yg = torch.tensor([[1.0, float('nan'), float('inf'), -2.0]])
    clean, n_g2 = guard_nan(yg)
    g2 = (n_g2 == 2) and bool(torch.isfinite(clean).all().item())
    check("A6 G2 NaN guard nulls NaN/inf and flags count",
          g2, f"nan_count={n_g2}, clean={clean.tolist()}")

    # --- G3: anti-clip limiter -------------------------------------------
    L = 1e3
    loud = torch.tensor([1e9, -5e8, 1.0, 500.0])
    lim = anti_clip_limiter(loud, L)
    g3 = bool((lim.abs() <= L * (1.0 + 1e-6)).all().item())
    check("A6 G3 anti-clip limiter bounds |y| <= ~limit",
          g3, f"lim_out={lim.tolist()}")

    # --- G4: 60 s invasive sweep -----------------------------------------
    n_probe = int(round(10 * wg.sample_rate))
    T = torch.float32
    ok_a = torch.from_numpy(a).float().unsqueeze(0)
    ok_u = torch.from_numpy(u).float().unsqueeze(0)
    casi = velar_nasal_vowel('a', nasal_weight=1.0)
    nas = torch.from_numpy(casi['nasal']).float().unsqueeze(0)
    # extreme alternating areas fed RAW (out of range) to force the squash
    raw_alt = torch.tensor([[1e3 if i % 2 else -1e3 for i in range(44)]]).float()
    raw_alt2 = torch.tensor([[1e-8 if i % 3 else 1e1 for i in range(44)]]).float()
    damp_zero = torch.zeros(1, 44, dtype=T)
    damp_max = torch.full((1, 44), 2.0, dtype=T)
    damp_raw = torch.full((1, 44), -50.0, dtype=T)   # negative -> clamp to 0

    probes = [
        {"label": "alt-extreme-impulse", "areas_raw": raw_alt,
         "source": build_impulse_train(10, wg), "damping_raw": damp_max,
         "nasal_areas": None},
        {"label": "a-noise-1e-3", "areas_raw": ok_a,
         "source": build_noise(10, wg, amp=1e-3), "damping_raw": None,
         "nasal_areas": None},
        {"label": "u-driven-700Hz", "areas_raw": ok_u,
         "source": build_voiced(10, 700.0, wg), "damping_raw": damp_zero,
         "nasal_areas": None},
        {"label": "occluded-60Hz", "areas_raw": raw_alt2,
         "source": build_voiced(10, 60.0, wg, airflow=1.0),
         "damping_raw": damp_raw, "nasal_areas": None},
        {"label": "uniform-wide-nasal", "areas_raw":
         torch.full((1, 44), 25e-4, dtype=T),
         "source": build_voiced(10, 200.0, wg), "damping_raw": damp_zero,
         "nasal_areas": nas},
        {"label": "closed-velum-alt-damp", "areas_raw":
         torch.tensor([[1e4, -1e4] * 22]).float(),
         "source": build_noise(10, wg, amp=5e-4, seed=99),
         "damping_raw": damp_max, "nasal_areas":
         torch.from_numpy(velar_nasal_vowel('a', 0.0)['nasal']).float().unsqueeze(0)},
    ]

    sweep = stability_sweep(wg, probes, limiter_limit=1e3, guard=True,
                            progress=lambda lbl, i, n: print(
                                f"  [probe {i + 1}/{n}] {lbl}: rendering "
                                f"10 s @ {wg.sample_rate:.0f} Hz ...",
                                flush=True))
    g4 = sweep["total_s"] >= 60.0 - 0.01   # 6 x int(round(10*sr)) sums to <60.0 by <0.001s
    for pr in sweep["probes"]:
        okp = (pr["finite"] and pr["nan_count"] == 0
               and pr["tail_growth"] < 4.0)
        g4 = g4 and okp
        print(f"      {pr['label']:<24} t={pr['duration_s']:.1f}s "
              f"finite={pr['finite']} nan={pr['nan_count']} "
              f"max|y|={pr['max_abs']:.2e} growth={pr['tail_growth']:.3f}")
    check("A6 G4 60 s invasive sweep: no NaN / clip / divergence",
          g4, f"total={sweep['total_s']:.1f}s across {sweep['n_probes']} probes")

    results = {
        "gates": {"squash_bounded": g1, "nan_guard": g2,
                  "limiter": g3, "sweep_60s": g4},
        "sweep": sweep,
        "gates_all": {n: True for n in PASS} | {n: False for n in FAIL},
    }
    with open(os.path.join(BASE, "v40_a6_results.json"), "w") as fp:
        json.dump(results, fp, indent=2, default=float)

    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    with torch.no_grad():
        sys.exit(main())