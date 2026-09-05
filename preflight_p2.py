"""P2 Pre-Flight 2 & 3.

PF2 (airflow gain investigation): why is the airflow identity gain 0.58?
  H1: tanh output limiter squashes the loudness axis (airflow's only audible
      signature is A0 amplitude) -> gradient starvation persists post-GradNorm.
  H2: A0 map range [0.5,1.0] is only 2x; combined with tanh the realized RMS
      range is too small for identity to converge further at this LR/steps.
  Measurements: realized A0/RMS vs control; tanh saturation fraction;
      per-term gradient norms at a training-style batch (airflow term vs
      median term).

PF3 (envelope-slope validation expansion): oversample the low-breath region
  (airflow<0.35, attack<0.35), n=40, deterministic noise; larynx -> envelope
  slope partial correlation (controlling the other 5 dims).
"""
import os, sys, json, math
import numpy as np
import torch
from scipy.stats import pearsonr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["x", "--engine", "v4"]
from run_phase1 import sample_controls
from dss_model_v4 import DSSEngine
from dss_config import SAMPLE_RATE, F0_MIN, F0_MAX
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
NAMES = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']


def env_curve(y, flo=150, fhi=5000):
    y = np.asarray(y, dtype=np.float64)
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    fr = np.fft.rfftfreq(len(y), 1 / SAMPLE_RATE)
    b = (fr >= flo) & (fr <= fhi)
    S, fr = S[b], fr[b]
    lf = np.log2(fr + 1e-9)
    win = max(int(round((1.0 / 3) / (lf[1] - lf[0])) * 2 + 1), 3)
    return fr, np.convolve(S, np.ones(win) / win, mode="same")


def env_slope(y):
    fr, Sm = env_curve(y)
    b = (fr >= 300) & (fr <= 2000)
    x = np.log2(fr[b]); yv = 10 * np.log10(Sm[b] + 1e-12)
    return float(np.polyfit(x, yv, 1)[0])


def partial_r(col, y, ctrls):
    x = ctrls[:, col]
    y = (y - y.mean()) / (y.std() + 1e-12)
    others = [i for i in range(6) if i != col]
    A = np.stack([((ctrls[:, o] - ctrls[:, o].mean())
                   / (ctrls[:, o].std() + 1e-12)) for o in others], axis=1)
    cy, *_ = np.linalg.lstsq(A, y, rcond=None); ry = y - A @ cy
    xn = (x - x.mean()) / (x.std() + 1e-12)
    cx, *_ = np.linalg.lstsq(A, xn, rcond=None); rx = xn - A @ cx
    if rx.std() < 1e-12 or ry.std() < 1e-12: return 0.0
    return abs(pearsonr(rx, ry)[0])


def main():
    model = DSSEngine()
    ck = torch.load(os.path.join(BASE, "checkpoints", "dss_phase1_v4_best.pth"),
                    map_location="cpu")
    model.load_state_dict(ck["model_state"], strict=False); model.eval()
    print(f"ckpt step {ck.get('step')} val_r {[round(v,3) for v in ck.get('val_r', [])]}")
    out = {"ckpt_step": ck.get("step")}

    # ---------- PF2: airflow investigation ----------
    B = 16
    c = sample_controls(B, np.random.RandomState(42)).detach().cpu().numpy().astype(np.float32)
    cb = torch.from_numpy(c)
    # instrument tanh saturation: re-run forward capturing pre-tanh output
    x, xl = None, None
    preds, tanh_hi = [], 0
    tot = 0
    with torch.no_grad():
        # capture pre-tanh by re-running internals
        params = model.adapter(cb)
        f0 = params['f0'].clamp(50.0, 1200.0)
        om_n = ((params['resonance_omega'] - 0.0785) / (1.1781 - 0.0785)).clamp(0.0, 1.0)
        model.glottal.noise_generator.set_state(
            torch.Generator().manual_seed(123).get_state())
        u_g = model.glottal(n_samples=2048, f0=f0, tension=params['larynx_r'],
                            airflow=params['airflow'], omega=om_n,
                            larynx_r=params['larynx_r'], attack=params['attack'])
        env = model.envelope(params['attack'], 2048, f0)
        shaped = u_g * env
        pr = torch.full_like(f0, 0.85)
        x1 = model.biquad(shaped, pr, params['resonance_omega'])
        vt_om = (0.10 + 1.30 * params['tension'].clamp(0.0, 1.0))
        vr = torch.full_like(f0, 0.90)
        pre = model.vt_biquad(x1, vr, vt_om) * 1.0
        frac_hi = float((pre.abs() > 2.0).float().mean())   # tanh saturation zone
        y = torch.tanh(pre)
        # realized loudness vs airflow
        af = c[:, 2]
        rms = y.pow(2).mean(dim=1).sqrt().numpy()
        r_rms = abs(pearsonr(af, rms)[0])
        print(f"PF2: pre-tanh |x|>2 fraction = {frac_hi:.4f}; "
              f"RMS vs airflow |r| = {r_rms:.3f}; RMS range [{rms.min():.3f},{rms.max():.3f}]")
        # realized A0 vs control airflow (identity of the A0 map itself)
        a0 = 0.5 + 0.5 * params['airflow'].clamp(0, 1)
        print(f"PF2: A0 realized range [{float(a0.min()):.3f},{float(a0.max()):.3f}] "
              f"vs control [{float(c[:,2].min()):.3f},{float(c[:,2].max()):.3f}]")

    # per-term gradient norms at a training-style batch (GradNorm-lite instrumented)
    model.train()
    for p in model.parameters():
        p.grad = torch.zeros_like(p)
    mse = torch.nn.MSELoss()
    rng = np.random.RandomState(7)
    cb = torch.from_numpy(sample_controls(B, rng).detach().cpu().numpy().astype(np.float32))
    from dss_data import MelSpectrogram
    mel = MelSpectrogram(sample_rate=SAMPLE_RATE)
    params_gt = {k: cb[:, i] for i, k in enumerate(NAMES)}
    with torch.no_grad():
        tgt = model.forward_params(params_gt, 4096)
    audio, params = model(cb, audio_length=4096)
    ranges = torch.tensor([1140.0, 1.0, 1.0, 1.0, 1.0996, 1.0])
    pred_all = torch.stack([params['f0'], params['tension'], params['airflow'],
                            params['larynx_r'], params['resonance_omega'],
                            params['attack']], dim=1)
    per_dim = (((pred_all - cb) / ranges) ** 2).mean(dim=0)
    terms = {
        'f0': mse(params['f0'], cb[:, 0]),
        'tension': per_dim[1], 'airflow': per_dim[2], 'larynx': per_dim[3],
        'omega': per_dim[4], 'attack': per_dim[5],
        'spec': mse(mel(audio), mel(tgt)),
    }
    p_list = list(model.parameters())
    print("PF2: per-term gradient norms (GradNorm-lite shares before normalize):")
    term_norms = {}
    for k, Lt in terms.items():
        gs = torch.autograd.grad(Lt, p_list, retain_graph=True, allow_unused=True)
        nrm = math.sqrt(sum((g ** 2).sum().item() for g in gs if g is not None))
        term_norms[k] = nrm
        print(f"  {k:>8s}: |grad|={nrm:.4e}  (MSE={float(Lt):.4f})")
    out["pf2"] = {"pre_tanh_saturation_frac": frac_hi,
                  "rms_vs_airflow_r": r_rms,
                  "term_grad_norms": term_norms,
                  "airflow_identity_mse": float(per_dim[2])}

    # ---------- PF3: envelope-slope expansion (n=40 low-breath) ----------
    n_target = 40
    g = np.random.RandomState(2026)
    rows = []
    while len(rows) < n_target:
        af, at = float(g.rand()) * 0.35, float(g.rand()) * 0.35
        f0v = float(np.clip(g.randn() * 50 + 440, 60, 1200))
        tn, lr = float(g.rand()), float(g.rand())
        w = float(g.uniform(0.0785, 1.1781))
        rows.append([f0v, tn, af, lr, w, at])
    cc = torch.from_numpy(np.asarray(rows, dtype=np.float32))
    slopes, lrs = [], []
    ctrls40 = np.asarray(rows, dtype=np.float64)
    for i in range(0, n_target, 16):
        torch.manual_seed(7)
        with torch.no_grad():
            a, _ = model(cc[i:i+16], audio_length=16000)
        an = a.numpy()
        for j in range(an.shape[0]):
            slopes.append(env_slope(an[j]))
            lrs.append(float(ctrls40[i+j, 3]))
    slopes = np.asarray(slopes); lrs = np.asarray(lrs)
    r_marg = abs(pearsonr(lrs, slopes)[0])
    r_part = partial_r(3, slopes, ctrls40)
    print(f"PF3: n={n_target} low-breath: larynx->env-slope marginal={r_marg:.3f} "
          f"partial={r_part:.3f} (phase1.5 n=8 was 0.909)")
    out["pf3"] = {"n": n_target, "marginal": r_marg, "partial": r_part}

    json.dump(out, open(os.path.join(BASE, "p2_preflight_results.json"), "w"),
              indent=2, default=float)
    print("saved p2_preflight_results.json")


if __name__ == '__main__':
    main()
