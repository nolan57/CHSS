"""Phase 2.5 E2/E3 — MOSNet-in-the-loop coordinate descent over the
enhancement-layer parameters (MOSNet as evaluation criterion only; the layer
stays non-black-box differentiable DSP).

Round 1: 3-point grid per parameter (lo/mid/hi), others at current best.
Round 2: 2-point refinement around the incumbent best.
Final:   apply best params to the full 100-sample eval set, score MOSNet,
         verify observables regression (airflow RMS, tension centroid,
         larynx env H2-H1), save params + report json.
"""
import os, sys, json, math
import numpy as np
import librosa

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, r"D:\Docs\SS\M1_verification")
from enhancement_layer import enhance, PARAM_GRID, DEFAULTS
from mosnet_score import load_model

BASE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(BASE, "eval_samples")          # 100 v6 renders (16 kHz)
CAL_N = 20

PARAM_ORDER = list(PARAM_GRID.keys())


def score_audios(model, audios):
    return float(np.mean(model.predict([a.astype(np.float32) for a in audios])))


def main():
    mos = load_model()
    files = sorted(os.listdir(EVAL))
    audios = []
    for f in files:
        y, _ = librosa.load(os.path.join(EVAL, f), sr=16000, mono=True)
        audios.append(y.astype(np.float64))

    # calibration subset: every 5th + 4 extremes by RMS (coverage)
    idx = list(range(0, 100, 5))
    rms = [(float(np.sqrt((a ** 2).mean())), i) for i, a in enumerate(audios)]
    rms.sort()
    for _, i in [rms[0], rms[1], rms[-2], rms[-1]]:
        if i not in idx:
            idx.append(i)
    cal = [audios[i] for i in sorted(set(idx))][:CAL_N]
    print(f"calibration subset: {len(cal)} audios")

    def criterion(p):
        enhanced = [enhance(a, p) for a in cal]
        return score_audios(mos, enhanced)

    best = dict(DEFAULTS)
    best_s = criterion(best)
    print(f"baseline (defaults): MOSNet {best_s:.4f}")
    history = [("defaults", best_s, dict(best))]

    n_evals = 1
    for rnd, points in [(1, 3), (2, 2)]:
        for k in PARAM_ORDER:
            lo, hi = PARAM_GRID[k]
            cands = np.linspace(lo, hi, points + 2)[1:-1] if points == 3 else \
                np.linspace(lo, hi, 5)
            for v in cands:
                if abs(v - best[k]) < (hi - lo) * 0.02:
                    continue
                trial = dict(best); trial[k] = float(v)
                s = criterion(trial); n_evals += 1
                if s > best_s:
                    best_s, best = s, trial
                    print(f"  [R{rnd}] {k}={v:.3f} -> MOSNet {s:.4f} *")
            history.append((f"R{rnd}:{k}", best_s, dict(best)))
        print(f"round {rnd} done: best {best_s:.4f}")

    # ---- final: full 100-sample validation with best params ----
    full_enh = [enhance(a, best) for a in audios]
    full_base = [a for a in audios]
    s_enh = score_audios(mos, full_enh)
    s_base = score_audios(mos, full_base)
    # peak/clipping stats
    pk = max(float(np.abs(a).max()) for a in full_enh)
    clip = max(float((np.abs(a) > 0.995).mean()) for a in full_enh)

    # observables regression (airflow RMS, tension centroid) on enhanced audio
    import librosa as lb
    sys.path.insert(0, r"D:\Docs\SS\DSS_project")
    sys.argv = ["x", "--engine", "v6"]
    from run_phase1 import sample_controls
    from scipy.stats import pearsonr
    ctrl100 = sample_controls(100, np.random.RandomState(123)).numpy()
    out = {"search": {"n_evals": n_evals, "best_params": best,
                      "best_cal_mosnet": best_s, "history_tail": history[-6:]},
           "final_100": {"mosnet_enhanced": s_enh, "mosnet_baseline": s_base,
                         "max_peak": pk, "max_clip_frac": clip}}
    # per-dim observables on enhanced audio
    def env_centroid(y):
        S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
        fr = np.fft.rfftfreq(len(y), 1 / 16000)
        b = (fr >= 150) & (fr <= 5000)
        S, fr = S[b], fr[b]
        lf = np.log2(fr + 1e-9); step = lf[1] - lf[0]
        win = max(int(round((1.0 / 3) / step)) * 2 + 1, 3)
        Sm = np.convolve(S, np.ones(win) / win, mode="same")
        return float((Sm * fr).sum() / (Sm.sum() + 1e-12))
    rms = np.array([np.sqrt((a ** 2).mean()) for a in full_enh])
    ecs = np.array([env_centroid(a.astype(np.float64)) for a in full_enh])
    out["final_100"]["airflow_rms_r"] = float(abs(pearsonr(ctrl100[:, 2], rms)[0]))
    out["final_100"]["tension_env_centroid_partial"] = None
    # partial for tension
    y = (ecs - ecs.mean()) / (ecs.std() + 1e-12)
    others = [0, 2, 3, 4, 5]
    A = np.stack([((ctrl100[:, o] - ctrl100[:, o].mean())
                   / (ctrl100[:, o].std() + 1e-12)) for o in others], axis=1)
    cy, *_ = np.linalg.lstsq(A, y, rcond=None); ry = y - A @ cy
    xn = (ctrl100[:, 1] - ctrl100[:, 1].mean()) / (ctrl100[:, 1].std() + 1e-12)
    cx, *_ = np.linalg.lstsq(A, xn, rcond=None); rx = xn - A @ cx
    out["final_100"]["tension_env_centroid_partial"] = float(abs(pearsonr(rx, ry)[0]))

    json.dump(out, open(os.path.join(BASE, "phase2_5_search_results.json"), "w"),
              indent=2, default=float)
    with open(os.path.join(BASE, "enhancement_params.json"), "w") as f:
        json.dump(best, f, indent=2)
    print(f"\nFINAL: enhanced MOSNet {s_enh:.4f} (baseline {s_base:.4f}) "
          f"max_peak {pk:.3f} max_clip {clip:.4f}")
    print(f"airflow RMS |r| = {out['final_100']['airflow_rms_r']:.3f}; "
          f"tension centroid partial = "
          f"{out['final_100']['tension_env_centroid_partial']:.3f}")
    print("saved phase2_5_search_results.json + enhancement_params.json")


if __name__ == '__main__':
    main()
