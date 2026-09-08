"""M5.5-08 renderer baseline performance benchmark — held-out basis.

Closes the M5.5-08 gap list registered in the execution checklist (the
items `verify_m55_integration.py` did not cover):

  1. Head B accuracy on HELD-OUT speakers (4 & 9) — the M5.5-07 gates
     re-evaluated out-of-sample with TRUE conditioning (pseudo-style
     posteriors + speaker ids): closure MAE < 5% of range; collision MAE
     < 15% (v0 per-cycle-velocity proxy noise floor); turbulence/posture
     reported (no prior gate — first held-out measurement).
  2. Integrated-chain quality across the parameter space — 8 held-out
     windows x tension x airflow grid (in-corpus 2-98 pct ranges) rendered
     through the full chain (model -> bio_to_engine -> render_bio):
     finite, peak < 1.0, RMS within [0.005, 0.6].
  3. 60 s+ full-link long-sequence run (90 s sustained condition, TC-04
     methodology): finite + RMS drift < 10%.
  4. Checkpoint load latency (torch.load + construct + first forward),
     median of 5 trials.

Run: python verify_m55_baseline.py
Outputs: data_pipeline/m55_baseline_report.json
"""
import json
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bio_latent import BioLatentVAE
from bio_latent.engine_adapter import FPS, SR, bio_to_engine, render_bio

BASE = os.path.dirname(os.path.abspath(__file__))
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def load_model():
    ck = torch.load(os.path.join(BASE, "checkpoints", "bio_latent_final.pth"),
                    map_location="cpu", weights_only=False)
    model = BioLatentVAE(hidden_dim=ck["args"].get("hidden", 64),
                         n_styles=ck["model"]["style_bank.weight"].shape[0],
                         n_speakers=ck["model"]["speaker_bank.weight"].shape[0])
    try:
        model.load_state_dict(ck["model"])
    except RuntimeError:
        model.load_state_dict(ck["model"], strict=False)
    model.eval()
    return model


def render_window(model, ctl_np, post_row, spk_id, sr=SR):
    """Full chain for one [T,6] control window -> waveform."""
    c = torch.from_numpy(ctl_np[None, ...].astype(np.float32))
    with torch.no_grad():
        o = model(c, style_probs=torch.from_numpy(post_row[None, ...]),
                  speaker=torch.tensor([spk_id]))
    eng = bio_to_engine(o["refined_dsp"][0].numpy(),
                        o["bio_aux"][0].numpy())
    T = c.shape[1]
    f0_s = np.interp(np.linspace(0, T - 1, T * SR // FPS),
                     np.arange(T), c[0, :, 0].numpy())
    return render_bio(f0_s, eng)


def main():
    model = load_model()
    mc = np.load(os.path.join(BASE, "data_pipeline", "measured_corpus.npz"))
    sc = np.load(os.path.join(BASE, "data_pipeline", "style_clusters.npz"),
                 allow_pickle=True)
    ctl, bio, spk = mc["controls"], mc["bio"], mc["speaker"].astype(np.int64)
    post = sc["posterior"].astype(np.float32)
    test = np.where(mc["split"] == "test")[0]
    report = {"held_out_speakers": sorted(set(spk[test].tolist())),
              "n_test_seqs": int(len(test))}

    # ---------- 1) Head B on HELD-OUT speakers (M5.5-08 #3) ----------
    errs = {k: [] for k in range(4)}
    with torch.no_grad():
        for i in range(0, len(test), 8):
            idx = test[i:i + 8]
            c = torch.from_numpy(ctl[idx]).float()
            o = model(c, style_probs=torch.from_numpy(post[idx]),
                      speaker=torch.from_numpy(spk[idx]))
            pred = o["bio_aux"].numpy()
            gt = bio[idx]
            for k in range(4):
                errs[k].append(np.abs(pred[..., k] - gt[..., k]))
    mae = {k: float(np.concatenate([e.ravel() for e in errs[k]]).mean())
           for k in range(4)}
    check("M5.5-08 held-out Head B closure MAE < 5% of range",
          mae[0] < 0.05, f"MAE={100 * mae[0]:.2f}% "
                         f"(in-sample was 4.20%)")
    check("M5.5-08 held-out Head B collision MAE < 15% (v0 proxy noise floor)",
          mae[1] < 0.15, f"MAE={100 * mae[1]:.2f}% "
                         f"(in-sample was 14.88%)")
    print(f"[INFO] held-out turbulence MAE={100 * mae[2]:.2f}% | "
          f"posture MAE={100 * mae[3]:.2f}% (no prior gate — first "
          f"held-out measurement)")
    report["head_b_held_out"] = {"closure_mae": mae[0],
                                 "collision_mae": mae[1],
                                 "turbulence_mae": mae[2],
                                 "posture_mae": mae[3]}

    # ---------- 2) integrated-chain quality across parameter space -------
    tn_lo, tn_hi = np.percentile(ctl[:, :, 1].ravel(), [2, 98])
    af_lo, af_hi = np.percentile(ctl[:, :, 2].ravel(), [2, 98])
    wins = test[::max(1, len(test) // 8)][:8]
    n_fin = n_peak = n_rms = 0
    n_render = 0
    peaks, rmss = [], []
    T = 300                                    # 3 s windows
    for w in wins:
        for tn_v in np.linspace(tn_lo, tn_hi, 3):
            for af_v in np.linspace(af_lo, af_hi, 3):
                cw = ctl[w, :T, :].copy()
                cw[:, 1] = tn_v
                cw[:, 2] = af_v
                y = render_window(model, cw, post[w], spk[w])
                n_render += 1
                n_fin += int(np.isfinite(y).all())
                pk = float(np.abs(y).max())
                rm = float(np.sqrt((y ** 2).mean()))
                peaks.append(pk)
                rmss.append(rm)
                n_peak += int(pk < 1.0)
                n_rms += int(0.005 < rm < 0.6)
    check(f"quality sweep ({n_render} renders, tension x airflow grid, "
          "held-out windows): all finite", n_fin == n_render)
    check("quality sweep: peak < 1.0 (no clipping) on every render",
          n_peak == n_render, f"max peak {max(peaks):.3f}")
    check("quality sweep: RMS within [0.005, 0.6] on every render",
          n_rms == n_render,
          f"RMS {min(rmss):.4f}..{max(rmss):.4f}")
    report["quality_sweep"] = {"n_renders": n_render, "finite": n_fin,
                               "max_peak": float(max(peaks)),
                               "rms_min": float(min(rmss)),
                               "rms_max": float(max(rmss)),
                               "tension_range": [float(tn_lo), float(tn_hi)],
                               "airflow_range": [float(af_lo), float(af_hi)]}

    # ---------- 3) 60 s+ full-link long sequence (90 s) ------------------
    base_seq = ctl[test[0]:test[0] + 1, :1000, :].copy()
    base_seq[0, :, 0] = 220.0                  # constant f0
    for d in (1, 2, 3, 4, 5):
        base_seq[0, :, d] = base_seq[0, :, d].mean()
    long_np = np.tile(base_seq, (1, 9, 1)).astype(np.float32)   # 9000 fr = 90 s
    t0 = time.time()
    y9 = render_window(model, long_np[0], post[test[0]], spk[test[0]])
    dt = time.time() - t0
    finite = bool(np.isfinite(y9).all())
    rms = np.sqrt(np.convolve(y9 ** 2, np.ones(SR), mode="same") / SR)
    drift = float(abs(rms[-SR:-1].mean() - rms[SR:2 * SR].mean())
                  / (rms.mean() + 1e-9))
    check("M5.5-08 90 s full-link render: all finite", finite)
    check("M5.5-08 90 s full-link render: RMS drift < 10%", drift < 0.10,
          f"drift={100 * drift:.2f}%  render {dt:.1f}s for 90s audio")
    report["long_sequence_90s"] = {"finite": finite, "rms_drift": drift,
                                   "render_s": round(dt, 2)}

    # ---------- 4) checkpoint load latency -------------------------------
    lat = []
    for _ in range(5):
        t0 = time.perf_counter()
        m = load_model()
        with torch.no_grad():
            m(torch.from_numpy(ctl[test[1]:test[1] + 1, :100, :])
              .float(), style_probs=torch.from_numpy(post[test[1]:test[1] + 1]),
              speaker=torch.tensor([spk[test[1]]]))
        lat.append((time.perf_counter() - t0) * 1000.0)
    med = float(np.median(lat))
    check("M5.5-08 checkpoint load + first-inference latency < 500 ms",
          med < 500.0, f"median {med:.1f} ms (5 trials)")
    report["load_latency_ms"] = {"median": med, "trials": lat}

    with open(os.path.join(BASE, "data_pipeline",
                           "m55_baseline_report.json"), "w") as f:
        json.dump(report, f, indent=1, default=float)
    print("=" * 60)
    n_p = len(PASS)
    print(f"RESULT: {n_p}/{n_p + len(FAIL)} passed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
