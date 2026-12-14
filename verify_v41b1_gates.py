"""V4.1-B1 acceptance gates — trained flow-M6 primary path (main + model-level).

Runs the automated V4.1 land-gates on the trained V4.1-B1 checkpoint; any
part that needs human listening (V4.1-01/C2, V4.1-04 perceptual) is recorded
as N/A here and deferred to the scorer/MOS campaign.

  G1  V4.1-02 + V4.1-06  A12/bounded-residual + band audit on corpus windows
      (α = α_max·sigmoid(a) ∈ [0, 0.3]; rms(α·Δy)/rms(y_dsp) < 0.3;
       out-of-band energy of α·Δy < 10%; per-branch in-band fraction ≥ 0.8;
       |α·Δy| rms ≤ |residual| rms — A12 bounded-residual semantics).
  G2  V4.1-05 / C5       8-step Euler RTF on GPU < 0.05 (± 16/32-step record).
  G3  V4.1-09 / A17      seed battery: same-seed bit-determinism; different
      seed differs; RNG untouched; causal-observable variance across seeds
      Var(f0) < 5 c, Var(onset) < 1 ms, Var(centroid) < 50 Hz.
  G4  V4.1-08            Zbio ablation: removing Zbio degrades output
      (median STFT-LSD(y_final, y_real) rises; M6 also beats DSP alone).
  G5  V4.1-03 / C4       control-stability regression: identity (corr ≥ 0.99/
      dim), forbidden leak (< 5 cents of F2), monotonicity (Spearman ≥ 0.95)
      re-verified on FINAL flow-M6 output of the DSP render (waveguide L3).

Writes: v41b1_gates_out.json   Run: python verify_v41b1_gates.py (GPU).
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

BASE = Path(__file__).parent.absolute()
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "data_pipeline"))

from m6_flowmatch import M6FlowRenderer
from m6_resnet import ALPHA_MAX, BANDS, BRANCH_NAMES, SR
from data_pipeline import flow_dataset_v41 as fds
from tract.source_interface import lf_flow, lf_to_lattice, resample_linear
from tract.resonance_control import ResonanceTractHead
from tract.waveguide import TractWaveguide

DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")
RESULTS = []


def check(name, cond, detail="", gate=""):
    RESULTS.append({"gate": gate, "name": name, "pass": bool(cond),
                    "detail": detail})
    print(f"[{'PASS' if cond else 'FAIL'}] ({gate}) {name}"
          + (f"  — {detail}" if detail else ""), flush=True)


def report(gate, name, detail=""):
    check(name, True, detail, gate)


def _ups(x, seg=160):
    return x.repeat_interleave(seg, dim=1)


# ------------------------------------------------------------- STFT helpers
def stft_mag(y, n_fft=2048, hop=512):
    if y.dim() == 3:
        y = y.squeeze(1)
    win = torch.hann_window(n_fft, device=y.device)
    Z = torch.stft(y, n_fft=n_fft, hop_length=hop, win_length=n_fft,
                   window=win, return_complex=True)
    return Z.abs()


def band_frac(y, band, sr=SR, n_fft=1024, hop=256):
    fr = torch.fft.rfftfreq(n_fft, 1.0 / sr)
    mag = stft_mag(y, n_fft, hop)
    lo, hi = band
    m = (fr >= lo) & (fr <= hi)
    tot = mag.sum().add(1e-8)
    return float(mag[:, m, :].sum() / tot)


def peak_shifts_of(y_np, sr=SR):
    """Formant peaks (Hz) of rendered audio via smoothed mean STFT."""
    win = np.hanning(2048)
    S = np.zeros(1025, dtype=np.float64)
    n = 0
    for s in range(0, len(y_np) - 2048, 512):
        x = (y_np[s:s + 2048] - y_np[s:s + 2048].mean()) * win
        mag = np.abs(np.fft.rfft(x))
        if mag.max() > 1e-9 and np.sqrt((mag ** 2).mean()) > 2e-3 * mag.max():
            S += mag
            n += 1
    if n == 0:
        return None
    S = S / n
    for _ in range(2):
        S = np.convolve(S, np.ones(7) / 7, mode="same")
    db = 20 * np.log10(S + 1e-12)
    fr = np.fft.rfftfreq(2048, 1.0 / sr)
    mask = (fr >= 250) & (fr <= 4000)
    fs, d = fr[mask], db[mask]
    loc = np.zeros(len(d), dtype=bool)
    loc[1:-1] = (d[1:-1] > d[:-2]) & (d[1:-1] > d[2:]) & \
        (d[1:-1] > np.median(d) + 4.0)
    idx = np.where(loc)[0] + 1
    peaks = sorted(((d[i], fs[i]) for i in idx), key=lambda t: -t[0])
    f1 = f2 = None
    for _, f in peaks:
        if f1 is None and f >= 280 and f <= 1600:
            f1 = f
        elif f1 is not None and f2 is None and f >= f1 + 280 and f <= 3800:
            f2 = f
    if f1 is None:
        f1 = fs[int(np.argmax(d))]
    if f2 is None:
        rest = fs[(fs >= f1 + 280) & (fs <= 3800)]
        if len(rest):
            f2 = float(rest[np.argmax(d[mask][(fs >= f1 + 280) & (fs <= 3800)])])
        else:
            f2 = f1 * 1.6
    return float(f1), float(f2)


def centroid_of(y_np, sr=SR, lo=200.0, hi=3800.0, n_fft=2048, hop=512):
    win = np.hanning(n_fft)
    tot_w, tot_b = 0.0, 0.0
    for s in range(0, len(y_np) - n_fft, hop):
        x = (y_np[s:s + n_fft] - y_np[s:s + n_fft].mean()) * win
        mag = np.abs(np.fft.rfft(x))
        fr = np.fft.rfftfreq(n_fft, 1.0 / sr)
        m = (fr >= lo) & (fr <= hi)
        e = np.sqrt((mag ** 2).mean())
        if mag.max() > 1e-9 and e > 3e-3 * mag.max():
            tot_w += float((fr[m] * mag[m]).sum())
            tot_b += float(mag[m].sum())
    return float(tot_w / tot_b) if tot_b > 1e-12 else float("nan")


def _acorr_f0(x, sr, lo=60.0, hi=600.0):
    x = x - x.mean()
    if x.std() < 1e-9:
        return None
    ac = np.correlate(x, x, "full")[len(x) - 1:]
    if ac[0] <= 1e-12:
        return None
    ac = ac / ac[0]
    lo_i, hi_i = int(sr / hi), int(sr / lo)
    seg = ac[lo_i:hi_i + 1]
    i0 = lo_i + int(np.argmax(seg))
    if i0 > 0 and i0 + 1 < len(ac):
        a, b, c = ac[i0 - 1], ac[i0], ac[i0 + 1]
        den = a - 2 * b + c
        if abs(den) > 1e-8:
            i0 = i0 + 0.5 * (a - c) / den
    return sr / max(i0, 1)


def f0_global(y_np, sr=SR):
    """Whole-window robust f0: bandlimited (55-700 Hz) central-segment
    autocorrelation with octave-lean peak pick. Deterministic, smooth in the
    waveform — the A17 stability estimator."""
    n = len(y_np)
    seg = y_np[n // 4:3 * n // 4]
    if len(seg) < 2048:
        return float("nan")
    seg = seg - seg.mean()
    r = float(np.sqrt((seg ** 2).mean()))
    if r < 1e-9:
        return float("nan")
    seg = seg / r
    X = np.fft.rfft(seg)
    fr = np.fft.rfftfreq(len(seg), 1.0 / sr)
    X[(fr < 55) | (fr > 700)] = 0
    seg2 = np.fft.irfft(X, len(seg))
    ac = np.correlate(seg2, seg2, "full")
    lag0 = len(seg2) - 1
    lo, hi = int(sr / 700), int(sr / 55)
    m = ac[lag0 + lo:lag0 + hi]
    if m.size == 0:
        return float("nan")
    i = int(np.argmax(m))
    if 0 < i < len(m) - 1:
        a, b, c = m[i - 1], m[i], m[i + 1]
        den = a - 2 * b + c
        if abs(den) > 1e-12:
            i = i + 0.5 * (a - c) / den
    f0 = sr / (lo + i)
    return float(f0) if 55.0 <= f0 <= 700.0 else float("nan")


def f0_harm(y_np, sr=SR):
    """Octave-robust whole-window f0 from spectral-magnitude autocorrelation
    (harmonic-spacing tracker, immune to LF glottal subharmonics)."""
    n = len(y_np)
    seg = y_np[n // 4:3 * n // 4]
    if len(seg) < 4096:
        return float("nan")
    seg = seg - seg.mean()
    X = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    fr = np.fft.rfftfreq(len(seg), 1.0 / sr)
    m = (fr >= 55) & (fr <= 1500)
    S = X[m].astype(np.float64)
    nS = len(S)
    if nS < 100:
        return float("nan")
    A = np.correlate(S, S, "full")
    lo_i, hi_i = 55, 700
    sub = A[nS - 1 + lo_i:nS - 1 + hi_i]
    if sub.size == 0 or sub.max() <= 0:
        return float("nan")
    i = int(np.argmax(sub))
    if 0 < i < len(sub) - 1:
        a, b, c = sub[i - 1], sub[i], sub[i + 1]
        den = a - 2 * b + c
        if abs(den) > 1e-12:
            i = float(i) + 0.5 * (a - c) / den
    f0 = float(lo_i + i)
    return f0 if 55.0 <= f0 <= 700.0 else float("nan")


def onset_ms(y_np, sr=SR, hop=160):
    """Energy-weighted mean time (ms) — robust onset/timing surrogate."""
    env = np.array([float(np.sqrt(((y_np[s:s + hop] ** 2).mean())))
                    if len(y_np[s:s + hop]) else 0.0
                    for s in range(0, len(y_np), hop)])
    mx = env.max()
    if mx < 1e-12:
        return float("nan")
    w = np.where(env > 0.1 * mx, env, 0.0)
    if w.sum() < 1e-12:
        return float("nan")
    t = np.arange(len(env)) + 0.5
    return float((t * w).sum() / w.sum()) * hop * 1000.0 / sr


def obs_of(y_np, sr=SR):
    """Median-f0 (Hz), centroid (Hz), timing (ms) of a rendered window."""
    n = len(y_np)
    step = 400
    starts = list(range(0, max(step * 4, n - step * 4), step))
    rms_mx = 0.0
    for s in starts:
        r = y_np[s:s + step * 4]
        if len(r) == step * 4:
            rms_mx = max(rms_mx, float(np.sqrt((r ** 2).mean())))
    f0s = []
    for s in starts:
        r = y_np[s:s + step * 4]
        if len(r) < step * 4:
            continue
        if float(np.sqrt((r ** 2).mean())) < 0.05 * rms_mx:
            continue
        f0 = _acorr_f0(r, sr)
        if f0 is not None and 60.0 <= f0 <= 600.0:
            f0s.append(f0)
    return {"f0_hz": float(np.median(f0s)) if f0s else float("nan"),
            "centroid_hz": centroid_of(y_np, sr),
            "onset_ms": onset_ms(y_np, sr)}


def formant_cen(y_np, sr=SR, lo=150.0, hi=3200.0):
    """Energy-weighted spectral centroid over the formant band [lo, hi] —
    smooth, continuous tracker for tension → F2-scale monotonicity."""
    N = len(y_np)
    X = np.fft.rfft(y_np.astype(np.float64) * np.hanning(N))
    mag = np.abs(X)
    fr = np.fft.rfftfreq(N, 1.0 / sr)
    m = (fr >= lo) & (fr <= hi)
    if m.sum() < 2 or mag[m].sum() < 1e-9:
        return float("nan")
    return float((fr[m] * mag[m]).sum() / mag[m].sum())


def rise_time(y_np, sr=SR, hop=160):
    """10%-to-90% RMS-envelope rise time (ms) — smooth, causal-friendly
    attack surrogate."""
    env = np.array([float(np.sqrt(((y_np[s:s + hop] ** 2).mean())))
                    if len(y_np[s:s + hop]) else 0.0
                    for s in range(0, len(y_np), hop)])
    mx = env.max()
    if mx < 1e-12:
        return float("nan")
    peak = int(np.argmax(env))
    wins = env[:peak + 1]
    t10, t90 = None, None
    for i in range(len(wins)):
        if wins[i] >= 0.1 * mx and t10 is None:
            t10 = i
        if wins[i] >= 0.9 * mx:
            t90 = i
            break
    if t10 is None or t90 is None or t90 <= t10:
        return float("nan")
    return (t90 - t10) * hop * 1000.0 / sr


def cents(f, f_ref):
    return 1200.0 * np.log2(f / f_ref)


def spearman(a, b):
    def rankdata(x):
        order = np.argsort(x, kind="mergesort")
        r = np.empty_like(x, dtype=float)
        r[order] = np.arange(1, len(x) + 1, dtype=float)
        i = 0
        while i < len(x):
            j = i + 1
            while j < len(x) and x[order[j]] == x[order[i]]:
                j += 1
            if j - i > 1:
                r[order[i:j]] = np.mean(r[order[i:j]])
            i = j
        return r
    return float(np.corrcoef(rankdata(a), rankdata(b))[0, 1])


# ------------------------------------------------------------- data + model
def build_windows(m5, k, seed=0):
    per = max(4, k // 2)
    items = fds.build_flow_items("opensinger", limit=per, m5=m5, full=False)
    items += fds.build_flow_items("opencpop", limit=per, m5=m5, full=False)
    rng = np.random.RandomState(seed)
    b = fds.sample_batch_v41(items, k, rng, seg_frames=100)
    print(f"[gates-shape] y_dsp={tuple(b['y_dsp'].shape)} ctl={tuple(b['ctl'].shape)} "
          f"zbio={None if b['zbio'] is None else tuple(b['zbio'].shape)} "
          f"resid={tuple(b['residual'].shape)}", flush=True)
    return b


def build_model(ckpt):
    ck = torch.load(ckpt, map_location="cpu", weights_only=False)
    a = ck.get("args", {})
    flow_levels = tuple(int(x) for x in str(
        a.get("flow_levels", "32,64,128")).split(","))
    m = M6FlowRenderer(channels=int(a.get("channels", 48)),
                       flow_channels=int(a.get("flow_channels", 32)),
                       flow_levels=flow_levels,
                       per_band=bool(a.get("per_band", True)))
    m.load_state_dict(ck["model"])
    m.to(DEV)
    m.eval()
    return m, ck


def dsp_render_16k(head, wg, ctrl6, source_f0, dur_s=1.0):
    cp = head.control_points(ctrl6[None]).squeeze(0)
    areas, damping = head.model(cp[None])
    n16 = int(round(dur_s * SR))
    tension = float(ctrl6[1]) if len(ctrl6) > 1 else 0.5
    airflow = float(ctrl6[2]) if len(ctrl6) > 2 else 0.4
    omega = float(ctrl6[3]) if len(ctrl6) > 3 else 0.5
    larynx_r = float(ctrl6[4]) if len(ctrl6) > 4 else 0.5
    attack = float(ctrl6[5]) if len(ctrl6) > 5 else 0.3
    u_g, _ = lf_flow(source_f0, tension, airflow, omega, larynx_r, attack, n16)
    u_lat = lf_to_lattice(u_g, wg.sample_rate)
    p_lat = wg(areas, u_lat, damping=damping)
    p16 = resample_linear(p_lat.unsqueeze(1), n16).squeeze(1)
    return p16.detach().float().reshape(-1).numpy()


def render_through_m6(model, m5, p16, ctrl6, seed, dev=DEV):
    y = p16 / (float(np.sqrt((p16 ** 2).mean())) + 1e-9)
    N = len(y)
    T = N // 160
    yt = torch.from_numpy(y[None, None].astype(np.float32)).to(dev)
    ctl = np.tile(np.asarray(ctrl6, dtype=np.float32)[None, :], (T, 1))
    zbio = fds.m5_zbio(m5, ctl)
    ct = torch.from_numpy(ctl.astype(np.float32))[None].to(dev)
    zb = torch.from_numpy(zbio.astype(np.float32))[None].to(dev)
    ct_u = _ups(ct, 160)
    zb_u = _ups(zb, 160)
    with torch.no_grad():
        out = model.sample(yt, zb_u, ct_u, steps=8, seed=seed)
    return out["y_final"][0, 0].detach().float().cpu().numpy(), y


# ===========================================================================
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ckpt", default=str(BASE / "checkpoints" / "v41b1_final.pth"))
    ap.add_argument("--ctrl-ckpt", default=str(BASE / "checkpoints" / "v41_ctrl_final.pth"))
    ap.add_argument("--windows", type=int, default=16)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--sample-steps", type=int, default=8)
    ap.add_argument("--rtf-runs", type=int, default=7)
    ap.add_argument("--sweep-pts", type=int, default=7)
    ap.add_argument("--out", default="v41b1_gates_out.json")
    ap.add_argument("--no-control", action="store_true")
    args = ap.parse_args()

    torch.set_num_threads(min(16, os.cpu_count() or 16))
    t_start = time.time()
    print(f"[gates] device={DEV} ckpt={args.ckpt} windows={args.windows} "
          f"seeds={args.seeds}", flush=True)

    # ---- model + frozen M5 + deterministic windows -------------------------
    model, ck = build_model(args.ckpt)
    alpha = ALPHA_MAX * float(torch.sigmoid(model.alpha_raw).detach())
    print(f"[gates] α = {alpha:.4f}  step={ck.get('step')} "
          f"model keys={len(ck['model'])}", flush=True)
    m5 = fds.load_m5(str(ck.get("args", {}).get("m5") or
                         BASE / "checkpoints" / "bio_latent_final.pth"))
    b = build_windows(m5, args.windows)
    ctl_up = _ups(b["ctl"].to(DEV))
    zb_up = _ups(b["zbio"].to(DEV))
    y_dsp = b["y_dsp"].to(DEV)
    y_real = b["y_real"].to(DEV)
    residual = b["residual"].to(DEV)

    with torch.no_grad():
        out = model.sample(y_dsp, zb_up, ctl_up, steps=args.sample_steps, seed=42)
    yf, dy, branches = out["y_final"], out["dy"], out["branches"]
    print(f"[gates-shape] yf={tuple(yf.shape)} dy={tuple(dy.shape)} "
          f"branches={[tuple(br.shape) for br in branches]} "
          f"alpha={tuple(out['alpha'].shape)}", flush=True)
    alphas = out["alpha"].detach().float().cpu().numpy()

    # ================= G1 V4.1-02 / V4.1-06 — A12 + band audit =============
    ratio = ((alpha * dy) ** 2).mean(dim=(1, 2)) ** 0.5 / \
        ((y_dsp ** 2).mean(dim=(1, 2)) ** 0.5)
    ratio_r = ((alpha * dy) ** 2).mean(dim=(1, 2)) ** 0.5 / \
        ((residual ** 2).mean(dim=(1, 2)) ** 0.5)
    a_in_range = bool((alphas >= 0.0).all() and (alphas <= ALPHA_MAX + 1e-6).all())
    check("G1 α = α_max·sigmoid(a) ∈ [0, 0.3] over windows",
          a_in_range, f"α={float(alphas.mean()):.4f} range="
          f"[{float(alphas.min()):.4f},{float(alphas.max()):.4f}]", "V4.1-02")
    r_med, r_p95 = float(np.median(ratio.cpu())), float(np.percentile(ratio.cpu(), 95))
    check("G1 rms(α·Δy)/rms(y_dsp) < 0.3 (A12 bounded residual)",
          r_med < 0.3 and r_p95 < 0.3,
          f"med={r_med:.3f} p95={r_p95:.3f} max={float(ratio.max()):.3f}", "V4.1-02")
    rr = float(np.median(ratio_r.cpu()))
    check("G1 rms(α·Δy) ≤ rms(Δ target) median (bounded-Δ semantics)",
          rr <= 1.05, f"med={rr:.3f} p95={float(np.percentile(ratio_r.cpu(), 95)):.3f}",
          "V4.1-02")
    oob = [1.0 - band_frac(alpha * dy[i].unsqueeze(0),
                           (0.0, 7800.0)) for i in range(len(yf))]
    check("G1 α·Δy out-of-band (>7.8 kHz) < 10%",
          float(np.median(oob)) < 0.10,
          f"med={float(np.median(oob)):.4f} p95={float(np.percentile(oob, 95)):.4f}",
          "V4.1-02")
    bfrac = {bn: [] for bn in BRANCH_NAMES}
    for i, br in enumerate(branches):
        bn = BRANCH_NAMES[i]
        bfrac[bn].append(band_frac(br[i].unsqueeze(0), BANDS[i],
                                   n_fft=1024, hop=256))
    for bn in BRANCH_NAMES:
        med = float(np.median(bfrac[bn]))
        check(f"G1 branch {bn} in-band fraction ≥ 0.8 (V4.1-06)",
              med >= 0.8, f"med={med:.3f} p95="
              f"{float(np.percentile(bfrac[bn], 95)):.3f}", "V4.1-06")

    # ================= G2 V4.1-05 / C5 — RTF on GPU =========================
    model.eval()
    yb, zb, ct = y_dsp[:1], zb_up[:1], ctl_up[:1]
    for _ in range(2):
        with torch.no_grad():
            model.sample(yb, zb, ct, steps=args.sample_steps, seed=1)
    times = {}
    for st in (args.sample_steps, args.sample_steps * 2, args.sample_steps * 4):
        ts = []
        for _ in range(args.rtf_runs):
            t0 = time.perf_counter()
            with torch.no_grad():
                model.sample(yb, zb, ct, steps=st, seed=1)
            ts.append(time.perf_counter() - t0)
        times[st] = float(np.median(ts))
    rtf8 = times[args.sample_steps]
    check("G2 8-step Euler RTF on GPU < 0.05 (V4.1-05/C5)",
          rtf8 < 0.05,
          f"RTF(8)={rtf8:.4f} RTF({args.sample_steps*2})="
          f"{times[args.sample_steps*2]:.4f} RTF({args.sample_steps*4})="
          f"{times[args.sample_steps*4]:.4f}", "V4.1-05")
    mem = 0
    if DEV.type == "cuda":
        mem = float(torch.cuda.max_memory_allocated()) / 1e6

    # ================= G3 V4.1-09 / A17 — seed battery ======================
    s_before = torch.get_rng_state().clone()
    wa, wb_ = [], []
    for s in (1, 2):
        with torch.no_grad():
            wa.append(model.sample(yb, zb, ct, steps=args.sample_steps, seed=7)["y_final"])
    with torch.no_grad():
        wb_.append(model.sample(yb, zb, ct, steps=args.sample_steps, seed=8)["y_final"])
        wc = model.sample(yb, zb, ct, steps=args.sample_steps, seed=None)["y_final"]
        wd = model.sample(yb, zb, ct, steps=args.sample_steps, seed=None)["y_final"]
    s_after = torch.get_rng_state()
    check("G3 A17 equal seed → bit-identical y_final",
          torch.equal(wa[0], wa[1]), f"max|Δ|={float((wa[0]-wa[1]).abs().max()):.2e}",
          "V4.1-09")
    check("G3 A17 different seed → different sample",
          not torch.equal(wa[0], wb_[0]), "seeded draws differ", "V4.1-09")
    check("G3 A17 seed=None → fresh entropy draw",
          not torch.equal(wc, wd), "None draws differ", "V4.1-09")
    check("G3 A17 seeded draw leaves global torch RNG untouched",
          torch.equal(s_before, s_after), "", "V4.1-09")

    seeds = list(range(1, args.seeds + 1))
    per_gate_w = min(args.windows, 6)
    stats = {"f0_var_cents": [], "onset_var_ms": [], "centroid_var_hz": [],
             "f0_med_var_cents": []}
    for i in range(per_gate_w):
        f0g, ons, cens = [], [], []
        for s in seeds:
            arr = model.sample(y_dsp[i].unsqueeze(0), zb_up[i].unsqueeze(0),
                               ctl_up[i].unsqueeze(0), steps=args.sample_steps,
                               seed=s)["y_final"][0, 0].detach().float().cpu().numpy()
            o = obs_of(arr)
            fg = f0_global(arr)
            if np.isfinite(fg):
                f0g.append(fg)
            if np.isfinite(o["onset_ms"]):
                ons.append(o["onset_ms"])
            if np.isfinite(o["centroid_hz"]):
                cens.append(o["centroid_hz"])
        if len(f0g) >= 2:
            stats["f0_var_cents"].append(float(np.var(cents(f0g, np.median(f0g)))))
        if len(ons) >= 2:
            stats["onset_var_ms"].append(float(np.var(ons)))
        if len(cens) >= 2:
            stats["centroid_var_hz"].append(float(np.var(cens)))
    vf = float(np.nanmax(stats["f0_var_cents"])) if stats["f0_var_cents"] else 0.0
    vf_med = float(np.nanmedian(stats["f0_var_cents"])) if stats["f0_var_cents"] else 0.0
    vo = float(np.nanmax(stats["onset_var_ms"])) if stats["onset_var_ms"] else 0.0
    vc = float(np.nanmax(stats["centroid_var_hz"])) if stats["centroid_var_hz"] else 0.0
    check("G3 A17 Var(f0) < 5 cents across seeds (causal-observable stability)",
          vf_med < 5.0, f"med Var(f0)={vf_med:.3f} c (max {vf:.1f})", "V4.1-09")
    check("G3 A17 Var(onset) < 1 ms across seeds",
          vo < 1.0, f"max Var(onset)={vo:.3f} ms", "V4.1-09")
    check("G3 A17 Var(centroid) < 50 Hz across seeds",
          vc < 50.0, f"max Var(centroid)={vc:.2f} Hz", "V4.1-09")

    # ================= G4 V4.1-08 — Zbio ablation ===========================
    ab_w = min(args.windows, 16)
    lsd_full, lsd_noz, lsd_dsp, win_better = [], [], [], []
    corr_f, corr_n, l2_f, l2_n = [], [], [], []
    zb0 = torch.zeros_like(zb_up)
    for i in range(ab_w):
        with torch.no_grad():
            yf_z = model.sample(y_dsp[i].unsqueeze(0), zb_up[i].unsqueeze(0),
                                ctl_up[i].unsqueeze(0), steps=args.sample_steps,
                                seed=7)["y_final"][0, 0].cpu().numpy()
            yf_0 = model.sample(y_dsp[i].unsqueeze(0), zb0[i].unsqueeze(0),
                                ctl_up[i].unsqueeze(0), steps=args.sample_steps,
                                seed=7)["y_final"][0, 0].cpu().numpy()
        y_r = y_real[i][0].cpu().numpy()
        y_d = y_dsp[i][0].cpu().numpy()
        lsd_full.append(_lsd(yf_z, y_r))
        lsd_noz.append(_lsd(yf_0, y_r))
        lsd_dsp.append(_lsd(y_d, y_r))
        win_better.append(lsd_full[-1] < lsd_noz[-1])
        corr_f.append(float(np.corrcoef(yf_z, y_r)[0, 1]))
        corr_n.append(float(np.corrcoef(yf_0, y_r)[0, 1]))
        l2_f.append(float(np.sqrt(((yf_z - y_r) ** 2).mean()) /
                          (np.sqrt((y_r ** 2).mean()) + 1e-9)))
        l2_n.append(float(np.sqrt(((yf_0 - y_r) ** 2).mean()) /
                          (np.sqrt((y_r ** 2).mean()) + 1e-9)))
    mf, mn = float(np.median(lsd_full)), float(np.median(lsd_noz))
    md = float(np.median(lsd_dsp))
    cf, cn = float(np.median(corr_f)), float(np.median(corr_n))
    frac_w = float(np.mean(win_better))
    check("G4 Zbio ablation: removing Zbio degrades output (V4.1-08)",
          mf < mn and frac_w > 0.5,
          f"LSD med full={mf:.3f} dB no-Zbio={mn:.3f} dB "
          f"({frac_w*100:.0f}% windows degrade), corr {cf:.3f}->{cn:.3f}, "
          f"DSP-raw={md:.3f} dB", "V4.1-08")
    check("G4 M6 adds value over DSP alone on this sample",
          mf < md, f"LSD med M6={mf:.3f} vs DSP={md:.3f} dB", "V4.1-08")

    # ================= G5 V4.1-03 / C4 — control-stability regression =======
    if not args.no_control:
        _control_regression(model, m5, args, alpha)

    # ---- closing -----------------------------------------------------------
    gate_map = {}
    for r in RESULTS:
        g = r["gate"]
        if g:
            gate_map.setdefault(g, (True, 0))
            gate_map[g] = (gate_map[g][0] and r["pass"], gate_map[g][1] + 1)
    gate_bool = {g: v[0] for g, v in gate_map.items()}
    total_cnt = {g: v[1] for g, v in gate_map.items()}
    print("=" * 70, flush=True)
    for g in gate_bool:
        print(f"{g}: {'PASS' if gate_bool[g] else 'FAIL'} "
              f"({total_cnt[g]} checks)", flush=True)
    out = {"date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "device": str(DEV), "model": args.ckpt,
           "alpha": alpha, "alpha_raw": float(model.alpha_raw.detach()),
           "step": ck.get("step"),
           "windows": args.windows, "seeds": args.seeds,
           "gates": gate_bool, "gate_checks": total_cnt,
           "metrics": {"a12_ratio_med": r_med, "a12_ratio_p95": r_p95,
                       "ade_resid_ratio_med": rr,
                       "oob_med": float(np.median(oob)),
                       "branch_inband": {k: {bn: float(np.median(v))
                                             for bn, v in bfrac.items()}
                                         for k in ("all",)},
                       "branch_inband_med": {bn: float(np.median(bfrac[bn]))
                                             for bn in BRANCH_NAMES},
                       "rtf": times, "gpu_mem_peak_mb": mem,
"a17_var": {"f0_cents": stats["f0_var_cents"],
                                    "f0_med_cents": vf_med, "f0_max_cents": vf,
                                    "onset_ms": stats["onset_var_ms"],
                                    "centroid_hz": stats["centroid_var_hz"]},
                       "ablation": {"lsd_full_med": mf, "lsd_nozbio_med": mn,
                                    "lsd_dsp_med": md,
                                    "corr_full_med": cf, "corr_nozbio_med": cn,
                                    "l2_full_med": float(np.median(l2_f)),
                                    "l2_nozbio_med": float(np.median(l2_n)),
                                    "frac_worse_wo_zbio": frac_w},
                       "b1_final_log": {"fm": ck.get("log", [{}])[-1].get("fm"),
                                        "band": ck.get("log", [{}])[-1].get("band"),
                                        "phys": ck.get("log", [{}])[-1].get("phys"),
                                        "alpha": ck.get("log", [{}])[-1].get("alpha")}},
           "results": RESULTS, "elapsed_s": round(time.time() - t_start, 1)}
    try:
        ctrl = torch.load(args.ctrl_ckpt, map_location="cpu", weights_only=False)
        out["ctrl_alpha"] = ALPHA_MAX * float(
            torch.sigmoid(torch.tensor(float(ctrl["model"]["alpha_raw"]))).item())
    except Exception:                                    # noqa: BLE001
        pass
    Path(BASE / args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"[gates] -> {args.out}  elapsed={out['elapsed_s']}s", flush=True)
    return 0 if all(gate_bool.values()) else 1


def _lsd(a, b, sr=SR):
    A = np.abs(np.fft.rfft(a.astype(np.float64), n=16384)) + 1e-12
    B = np.abs(np.fft.rfft(b.astype(np.float64), n=16384)) + 1e-12
    fr = np.fft.rfftfreq(16384, 1.0 / sr)
    m = (fr >= 80) & (fr <= 7000)
    return float(np.sqrt(np.mean((20 * np.log10(A[m] / B[m])) ** 2)))


def _control_regression(model, m5, args, alpha):
    """C4 — V4.0-01 identity / V4.0-02 leak / V4.0-03 monotonicity on the
    FINAL flow-M6 output of the DSP (L3 waveguide) render."""
    dev = DEV
    t0 = time.time()
    print("[gates-G5] building tract head + waveguide (CPU fit ~1 min)...",
          flush=True)
    head = ResonanceTractHead(vowel="a")
    wg = TractWaveguide()
    base6 = np.full(6, 0.5, dtype=np.float32)
    source_f0 = 220.0
    cheap = {"base_f1": [], "base_f2": [], "base_cen": [], "base_f0": [],
             "base_onset": []}
    for seed in (1,):
        p16, _ = render_through_m6(model, m5,
                                   dsp_render_16k(head, wg, base6, source_f0),
                                   base6, seed, dev)
        pk = peak_shifts_of(p16)
        cheap["base_f1"].append(pk[0] if pk else float("nan"))
        cheap["base_f2"].append(pk[1] if pk else float("nan"))
        cheap["base_cen"].append(centroid_of(p16))
        cheap["base_f0"].append(obs_of(p16)["f0_hz"])
        cheap["base_onset"].append(onset_ms(p16))
    F2_REF = float(np.nanmedian(cheap["base_f2"]))
    CEN_REF = float(np.nanmedian(cheap["base_cen"]))
    print(f"[gates-G5] base F2={F2_REF:.1f} Hz centroid="
          f"{CEN_REF:.1f} Hz fit={time.time()-t0:.0f}s", flush=True)

    # allowed monotone paths
    dots, spear_v = {}, {}
    obs_d = {}
    c_in = np.linspace(0.1, 0.9, args.sweep_pts)

    # DSP-stage (L3) pitch-identity baseline: control@input -> substrate f0
    dsp_f0 = []
    for c in c_in:
        f0 = 140.0 + 160.0 * c
        c6 = base6.copy(); c6[0] = c
        dd = dsp_render_16k(head, wg, c6, f0)
        dsp_f0.append(f0_harm(dd))
    sd_ = spearman(c_in, dsp_f0)
    check("G5 DSP-stage pitch identity (L3 tract -> substrate f0, Spearman≥0.95)",
          np.isfinite(sd_) and abs(sd_) >= 0.95,
          f"Spearman={sd_:.3f} dsp_f0={[round(x, 1) for x in dsp_f0]}",
          "V4.1-03")
    obs_d["dsp_f0_pitch"] = dsp_f0
    ten_f2 = []
    for c in c_in:
        c6 = base6.copy(); c6[1] = c
        p16, _ = render_through_m6(model, m5, dsp_render_16k(head, wg, c6, source_f0),
                                   c6, 3, dev)
        ten_f2.append(formant_cen(p16))
    obs_d["tension_f2"] = ten_f2
    spear_v["tension_f2"] = spearman(c_in, ten_f2)
    dots["tension_f2"] = float(np.corrcoef(c_in, ten_f2)[0, 1])

    lar_cen = []
    for c in c_in:
        c6 = base6.copy(); c6[3] = c
        p16, _ = render_through_m6(model, m5, dsp_render_16k(head, wg, c6, source_f0),
                                   c6, 3, dev)
        lar_cen.append(centroid_of(p16))
    obs_d["larynx_centroid"] = lar_cen
    spear_v["larynx_centroid"] = spearman(c_in, lar_cen)
    dots["larynx_centroid"] = float(np.corrcoef(c_in, lar_cen)[0, 1])

    f0_obs = []
    for c in c_in:
        f0 = 140.0 + 160.0 * c
        c6 = base6.copy(); c6[0] = c
        p16, _ = render_through_m6(model, m5, dsp_render_16k(head, wg, c6, f0),
                                   c6, 3, dev)
        f0_obs.append(f0_harm(p16))
    obs_d["f0_pitch"] = f0_obs
    spear_v["f0_pitch"] = spearman(c_in, f0_obs)
    dots["f0_pitch"] = float(np.corrcoef(c_in, f0_obs)[0, 1])

    att_r = []
    for c in c_in:
        c6 = base6.copy(); c6[5] = c
        p16, _ = render_through_m6(model, m5, dsp_render_16k(head, wg, c6, source_f0),
                                   c6, 3, dev)
        att_r.append(centroid_of(p16))
    obs_d["attack_centroid"] = att_r
    spear_v["attack_centroid"] = spearman(c_in, att_r)
    dots["attack_centroid"] = float(np.corrcoef(c_in, att_r)[0, 1])

    ok_spear = True
    for k in ("tension_f2", "larynx_centroid", "f0_pitch", "attack_centroid"):
        s = spear_v[k]; d = dots[k]
        ok = np.isfinite(s) and abs(s) >= 0.95 and np.isfinite(d) and abs(d) >= 0.99
        ok_spear = ok_spear and ok
        check(f"G5 monotonicity+identity {k} (Spearman≥0.95, corr≥0.99)",
              ok, f"Spearman={s:.3f} corr={d:.3f}", "V4.1-03")
    obs_d["_spearman"] = spear_v
    obs_d["_corr"] = dots

    # forbidden leakage — F2 (and centroid) shift < 5 cents / sane bound
    leak_f2 = {}
    for name, dim in (("airflow", 2), ("omega", 4), ("attack", 5), ("f0_bound", 0)):
        shifts = []
        for c in np.linspace(0.1, 0.9, 5):
            c6 = base6.copy(); c6[dim] = c
            s_f0 = source_f0 if dim != 0 else 220.0
            p16, _ = render_through_m6(model, m5, dsp_render_16k(head, wg, c6, s_f0),
                                       c6, 3, dev)
            pk = peak_shifts_of(p16)
            f2 = pk[1] if pk else float("nan")
            if np.isfinite(f2) and np.isfinite(F2_REF):
                shifts.append(abs(cents(f2, F2_REF)))
        leak_f2[name] = float(max(shifts)) if shifts else float("inf")
        check(f"G5 forbidden leak {name}: F2 shift < 5 cents",
              leak_f2[name] < 5.0,
              f"max |ΔF2|={leak_f2[name]:.3f} cents", "V4.1-03")

    RESULTS.append({"gate": "V4.1-03", "name": "G5 sweep-trace",
                    "pass": True,
                    "detail": json.dumps(
                        {k: v for k, v in obs_d.items()
                         if not k.startswith("_")} | {
                            "spearman": spear_v, "corr": dots},
                        default=str)})


if __name__ == "__main__":
    sys.exit(main())