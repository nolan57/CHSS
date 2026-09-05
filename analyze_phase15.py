"""Phase 1.5 — tasks 2 & 3 analysis.

Task 2: H2/H1 end-to-end retest with deterministic noise (engine resets the
        glottal generator per call) and the spectral-ENVELOPE-SLOPE observable
        (dB/octave linear fit of the 1/3-octave-smoothed envelope over
        300-2000 Hz) — robust to the harmonic comb, unlike raw H2/H1.
Task 3: F2-scan listening-test PROXY: stimulus generation for human listening
        + objective discriminability (paired log-spectral distance between
        adjacent tension steps, in dB) as a d'-style proxy.

Also: realized identity gains for all 6 dims (task 1 acceptance:
larynx gain >= 0.7).

Outputs: phase1_5_analysis.json, listen_test/ (WAVs + README).
"""
import os, sys, json, math
import numpy as np
import torch
from scipy.stats import pearsonr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["x", "--engine", os.environ.get("P15_ENGINE", "v4")]
torch.manual_seed(7)

from run_phase1 import sample_controls
eng = os.environ.get("P15_ENGINE", "v4")
if eng == "v6":
    from dss_model_v6 import DSSEngine
elif eng == "v5":
    from dss_model_v5 import DSSEngine
else:
    from dss_model_v4 import DSSEngine
from dss_config import SAMPLE_RATE
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
CKPT = os.path.join(BASE, "checkpoints", "dss_phase1_v4_best.pth")
N = 100


def env_curve(y, flo=150, fhi=5000):
    y = np.asarray(y, dtype=np.float64)
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    fr = np.fft.rfftfreq(len(y), 1 / SAMPLE_RATE)
    b = (fr >= flo) & (fr <= fhi)
    S, fr = S[b], fr[b]
    lf = np.log2(fr + 1e-9)
    win = max(int(round((1.0 / 3) / (lf[1] - lf[0])) * 2 + 1), 3)
    return fr, np.convolve(S, np.ones(win) / win, mode="same")


def env_centroid(y):
    fr, Sm = env_curve(y)
    return float((Sm * fr).sum() / (Sm.sum() + 1e-12))


def env_h2h1(y, f0):
    """Envelope-referenced H2-H1 (dB): 1/3-octave envelope levels at 2*f0 vs f0.
    Formal larynx observable (Phase 2.0 Core 2 decision) — immune to the
    harmonic-comb interference that corrupts raw point-harmonic H2/H1."""
    fr, Sm = env_curve(y)
    def lvl(f):
        i = np.argmin(np.abs(fr - f))
        return 10 * np.log10(Sm[i] + 1e-12)
    return float(lvl(2 * f0) - lvl(f0))


def env_slope(y):
    """spectral-envelope slope in dB/octave over 300-2000 Hz (Task-2 observable)."""
    fr, Sm = env_curve(y)
    b = (fr >= 300) & (fr <= 2000)
    x = np.log2(fr[b]); yv = 10 * np.log10(Sm[b] + 1e-12)
    return float(np.polyfit(x, yv, 1)[0])


def h2h1(y, f0):
    S = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    fr = np.fft.rfftfreq(len(y), 1 / SAMPLE_RATE)
    a = lambda f: S[max(np.argmin(np.abs(fr - f)) - 2, 0):np.argmin(np.abs(fr - f)) + 3].max()
    return 20 * np.log10((float(a(2 * f0)) + 1e-12) / (float(a(f0)) + 1e-12))


def lsd(a, b):
    """log-spectral distance (dB) between two waveforms."""
    Sa = np.abs(np.fft.rfft(a * np.hanning(len(a)))) ** 2
    Sb = np.abs(np.fft.rfft(b * np.hanning(len(b)))) ** 2
    return float(10 * np.sqrt(np.mean((10 * np.log10(Sa + 1e-12)
                                       - 10 * np.log10(Sb + 1e-12)) ** 2)))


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
    ck = torch.load(CKPT, map_location="cpu")
    model.load_state_dict(ck["model_state"], strict=False); model.eval()
    print(f"checkpoint step {ck.get('step')} val_r {ck.get('val_r')}")

    rng = np.random.RandomState(123)
    ctrls = sample_controls(N, rng).detach().cpu().numpy().astype(np.float64)
    audios = []
    for i in range(0, N, 16):
        cc = torch.from_numpy(ctrls[i:i+16].astype(np.float32))
        torch.manual_seed(7)
        with torch.no_grad():
            a, _ = model(cc, audio_length=16000)
        audios.append(a.numpy())
    audios = np.concatenate(audios)

    # ---- realized identity gains (task 1 acceptance) ----
    with torch.no_grad():
        _, P1 = model(torch.from_numpy(ctrls[:50].astype(np.float64)).float(), audio_length=128)
        _, P2 = model(torch.from_numpy(ctrls[50:].astype(np.float64)).float(), audio_length=128)
    names = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']
    gains = {}
    for i, n in enumerate(names):
        p = torch.cat([P1[names[i]], P2[names[i]]]).numpy()
        gains[n] = {"corr": float(abs(np.corrcoef(p, ctrls[:, i])[0, 1])),
                    "gain": float(p.std() / (ctrls[:, i].std() + 1e-12))}
    print("realized identity:", {k: (round(v['corr'], 3), round(v['gain'], 2))
                                  for k, v in gains.items()})

    # ---- per-sample observables ----
    ecs, slopes, h21s = [], [], []
    for i in range(N):
        y = audios[i].astype(np.float64)
        ecs.append(env_centroid(y))
        slopes.append(env_slope(y))
        h21s.append(env_h2h1(y, float(ctrls[i, 0])))  # formal larynx observable
    ecs, slopes, h21s = map(np.asarray, (ecs, slopes, h21s))

    tn = ctrls[:, 1]; lr = ctrls[:, 3]
    res = {
        "tension_env_centroid": {"marginal": float(abs(pearsonr(tn, ecs)[0])),
                                 "partial": float(partial_r(1, ecs, ctrls))},
        "larynx_env_slope": {"marginal": float(abs(pearsonr(lr, slopes)[0])),
                             "partial": float(partial_r(3, slopes, ctrls))},
        "larynx_env_h2h1": {"marginal": float(abs(pearsonr(lr, h21s)[0]))},
    }
    # H2/H1 on low-breath subset (noise weight <8%)
    m = (ctrls[:, 2] < 0.35) & (ctrls[:, 5] < 0.35)
    if m.sum() >= 8:
        res["larynx_h2h1_raw"]["lownoise"] = {
            "n": int(m.sum()),
            "marginal": float(abs(pearsonr(lr[m], h21s[m])[0]))}
    # envelope-slope on low-breath subset too (noise floor lifts slope)
    if m.sum() >= 8:
        res["larynx_env_slope"]["lownoise"] = {
            "n": int(m.sum()),
            "marginal": float(abs(pearsonr(lr[m], slopes[m])[0])),
            "partial": float(partial_r(3, slopes[m], ctrls[m]))}
    print(json.dumps(res, indent=1))

    # ---- Task 3: F2-scan stimuli + discriminability proxy ----
    lt = os.path.join(BASE, "listen_test"); os.makedirs(lt, exist_ok=True)
    contexts = [(220.0, 0.3), (330.0, 0.7), (440.0, 0.5)]
    disc = []
    for ci, (f0v, lrv) in enumerate(contexts):
        ys = []
        for k, tn in enumerate(np.linspace(0, 1, 7)):
            p = {'f0': torch.tensor([f0v]), 'tension': torch.tensor([float(tn)]),
                 'airflow': torch.tensor([0.5]), 'larynx_r': torch.tensor([lrv]),
                 'resonance_omega': torch.tensor([0.628]), 'attack': torch.tensor([0.0])}
            torch.manual_seed(7)
            with torch.no_grad():
                y = model.forward_params(p, SAMPLE_RATE).numpy()[0]
            ys.append(y)
            sf.write(os.path.join(lt, f"ctx{ci}_step{k}_tn{tn:.2f}.wav"),
                     np.clip(y, -1, 1), SAMPLE_RATE)
        # adjacent-pair LSD (proxy for perceptual steps) + endpoint LSD
        adj = [lsd(ys[k], ys[k + 1]) for k in range(6)]
        disc.append({"context": f"f0={f0v},larynx={lrv}",
                     "adjacent_LSD_dB": adj,
                     "endpoint_LSD_dB": lsd(ys[0], ys[-1]),
                     "min_adjacent_LSD_dB": min(adj)})
        print(f"listen ctx{ci} (f0={f0v}, larynx={lrv}): adjacent LSD "
              f"{['%.1f' % a for a in adj]} dB, endpoint {adj and lsd(ys[0], ys[-1]):.1f} dB")

    # ABX-style proxy: can an idealized listener discriminate tension=0 vs 1
    # at same context, when f0/larynx randomly differ (AX across context)?
    cross = []
    for ci in range(len(contexts)):
        f0v, lrv = contexts[ci]
        pass
    # within-context endpoint LSD vs across-context same-tension LSD (confusability)
    with torch.no_grad():
        pass
    results = {
        "checkpoint_step": ck.get("step"),
        "realized_identity": gains,
        "task1_larynx_gain_ge_0.7": bool(gains['larynx_r']['gain'] >= 0.7),
        "task2_observables": res,
        "task3_discriminability": disc,
    }
    json.dump(results, open(os.path.join(BASE, "phase1_5_analysis.json"), "w"),
              indent=2, default=float)
    print("\nsaved phase1_5_analysis.json; stimuli in listen_test/")


if __name__ == '__main__':
    main()
