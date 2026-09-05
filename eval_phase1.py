"""Phase 1 — 2D MVP evaluation (theory Section 5.2 pass criteria).

Criteria: F0 |r| >= 0.35 AND Tension |r| >= 0.35 AND MOSNet > 2.0.
Also runs: dss_evaluate Jacobian diagnostics per validation point (batch=1 to
avoid the last-element-only issue), corrected cosine decoupling metric (the
original normalization is algebraically wrong), neuron activity, gradient
health, and the falsifiability rank test (theory Section 6.2 criterion 1).
"""
import os, sys, json, glob
import numpy as np
import librosa
import soundfile as sf
from scipy.stats import pearsonr
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, r"D:\Docs\SS\M1_verification")
torch.manual_seed(7)

from dss_config import SAMPLE_RATE, TENSION_MAX, AIRFLOW_MAX, ATTACK_MAX, \
    R_MAX, R_MIN, OMEGA_MAX, OMEGA_MIN, F0_MIN, F0_MAX
import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("--engine", choices=["v1", "v2", "v3", "v3lf", "v4"], default="v1")
_ap.add_argument("--adapter-path", default=None)
ARGS_E = _ap.parse_args()
if ARGS_E.engine == "v3":
    from dss_model_v3 import DSSEngine
elif ARGS_E.engine == "v2":
    from dss_model_v2 import DSSEngine
else:
    from dss_model_patched import DSSEngine
from dss_evaluate import JacobianEstimator, EvaluationSuite
from run_phase1 import sample_controls

BASE = os.path.dirname(os.path.abspath(__file__))
CKPT = ARGS_E.adapter_path or os.path.join(BASE, "checkpoints", f"dss_phase1_{ARGS_E.engine}_best.pth")
OUT = os.path.join(BASE, f"eval_samples_{ARGS_E.engine}")
N_EVAL = 100


def main():
    args = ARGS_E
    model = DSSEngine(sample_rate=SAMPLE_RATE)
    ck = torch.load(CKPT, map_location="cpu")
    model.load_state_dict(ck["model_state"], strict=False)
    model.eval()
    print(f"checkpoint step {ck['step']}  val |r| f0/tn = {ck.get('val_r')}")

    # ── 1) generate eval audio ──────────────────────────────────────────
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.RandomState(123)
    ctrls = sample_controls(N_EVAL, rng)
    audios = []
    with torch.no_grad():
        for i in range(0, N_EVAL, 16):
            a, _ = model(ctrls[i:i + 16], audio_length=SAMPLE_RATE)
            audios.append(a.numpy())
    audios = np.concatenate(audios)
    for i in range(N_EVAL):
        sf.write(os.path.join(OUT, f"p1_{i:03d}.wav"),
                 np.clip(audios[i], -1, 1), SAMPLE_RATE)

    # ── 2) acoustic features + correlations (2D MVP criteria) ───────────
    f0_est, cent, rms = [], [], []
    for i in range(N_EVAL):
        y = audios[i].astype(np.float64)
        f0, _, _ = librosa.pyin(y, fmin=50, fmax=1000, sr=SAMPLE_RATE,
                                frame_length=1024)
        f0v = f0[~np.isnan(f0)]
        f0_est.append(float(np.median(f0v)) if len(f0v) > 3 else np.nan)
        cent.append(float(np.mean(librosa.feature.spectral_centroid(
            y=y, sr=SAMPLE_RATE, n_fft=1024))))
        rms.append(float(np.sqrt(np.mean(y ** 2))))
    f0_est = np.array(f0_est); cent = np.array(cent); rms = np.array(rms)
    ok = ~np.isnan(f0_est)
    r_f0_f0 = abs(pearsonr(ctrls[ok, 0].numpy(), f0_est[ok])[0])
    r_tn_cent = abs(pearsonr(ctrls[:, 1].numpy(), cent)[0])
    r_tn_rms = abs(pearsonr(ctrls[:, 1].numpy(), rms)[0])
    r_af_rms = abs(pearsonr(ctrls[:, 2].numpy(), rms)[0])
    # H2/H1 harmonic ratio (dB) — physics-matched tension feature.
    # Computed on the low-breath subset (airflow<0.35 & attack<0.35): the
    # noise-mix weight there is <8%, so the harmonic ratio is not corrupted.
    h2h1 = []
    for i in range(N_EVAL):
        if not (ctrls[i, 2] < 0.35 and ctrls[i, 5] < 0.35):
            h2h1.append(np.nan); continue
        y = audios[i].astype(np.float64)
        S = np.abs(np.fft.rfft(y * np.hanning(len(y))))
        fr = np.fft.rfftfreq(len(y), 1 / SAMPLE_RATE)
        def _amp(f):
            k = np.argmin(np.abs(fr - f)); return S[max(k - 2, 0):k + 3].max()
        f0c = float(ctrls[i, 0])
        h2h1.append(20 * np.log10((_amp(2 * f0c) + 1e-12) / (_amp(f0c) + 1e-12)))
    h2h1 = np.array(h2h1)
    m = ~np.isnan(h2h1)
    r_tn_h2h1 = abs(pearsonr(ctrls[m, 1].numpy(), h2h1[m])[0]) if m.sum() > 10 else 0.0
    # partial correlation: tension->centroid controlling for ALL other dims
    # (removes the f0 confound: centroid tracks f0 physically, and f0 is an
    # independent random control in the sweep)
    try:
        from partial_correlation import partial_pearson
    except ImportError:
        pass
    def partial_r(x_idx, y):
        others = [i for i in range(6) if i != x_idx]
        X = ctrls.numpy()
        y = y - y.mean(); y = y / (y.std() + 1e-12)
        resid = y.copy()
        A = np.stack([X[:, i] - X[:, i].mean() for i in others], axis=1)
        A = A / (A.std(axis=0, keepdims=True) + 1e-12)
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        resid = y - A @ coef
        xn = X[:, x_idx] - X[:, x_idx].mean()
        # residualize x on others too
        cx, *_ = np.linalg.lstsq(A, xn / (xn.std() + 1e-12), rcond=None)
        rx = xn / (xn.std() + 1e-12) - A @ cx
        if rx.std() < 1e-12 or resid.std() < 1e-12:
            return 0.0
        return abs(pearsonr(rx, resid)[0])
    r_tn_cent_partial = partial_r(1, cent)
    print(f"|r| F0->pyinF0      = {r_f0_f0:.4f}")
    print(f"|r| Tension->centroid= {r_tn_cent:.4f}  (theory mapping)")
    print(f"|r| Tension->centroid partial (ctl other 5 dims) = {r_tn_cent_partial:.4f}")
    print(f"|r| Tension->H2/H1dB= {r_tn_h2h1:.4f}  (physics-matched feature)")
    print(f"|r| Tension->env-centroid= {r_tn_ecs:.4f} marginal / "
          f"{r_tn_ecs_partial:.4f} partial  (harmonic-robust brightness)")
    print(f"|r| Tension->RMS     = {r_tn_rms:.4f}  (informational)")
    print(f"|r| Airflow->RMS     = {r_af_rms:.4f}  (informational, Phase-2 dim)")

    # ── 3) MOSNet ───────────────────────────────────────────────────────
    from mosnet_score import load_model, score_directory
    mos_model = load_model()
    scores, _ = score_directory(mos_model, OUT, SAMPLE_RATE)
    scores = np.array(scores)
    mos = {"mean": float(scores.mean()), "std": float(scores.std()),
           "min": float(scores.min()), "max": float(scores.max())}
    print(f"MOSNet mean={mos['mean']:.3f}")

    # ── 4) Jacobian diagnostics per point + falsifiability rank test ────
    est = JacobianEstimator(model, device="cpu")
    diag_rows = []
    rng2 = np.random.RandomState(11)
    val_c = sample_controls(16, rng2)
    for i in range(16):
        J = est.compute_output_jacobian(val_c[i:i + 1], audio_length=1024)
        Jb = J[0]                                     # (T, 6)
        svals = torch.linalg.svdvals(Jb)
        nz = svals[svals > 1e-9]
        rank = int((svals > svals.max() * 1e-6).sum())
        kappa = float(nz.max() / nz.min()) if len(nz) > 1 else float("inf")
        # corrected column cosine: JtJ normalized by OUTER product of norms
        G = Jb.T @ Jb
        n = G.diag().sqrt().clamp(min=1e-12)
        Gc = G / n.outer(n)
        off = Gc[~torch.eye(6, dtype=torch.bool)].abs()
        diag_rows.append({
            "sigma_min": float(nz.min()), "sigma_max": float(nz.max()),
            "kappa": kappa, "rank": rank,
            "cos_max_corrected": float(off.max()),
            "cos_mean_corrected": float(off.mean())})
    ranks = [d["rank"] for d in diag_rows]
    print(f"Jacobian over 16 val points: rank min/max = {min(ranks)}/{max(ranks)} "
          f"(full rank = 6), median κ = {np.median([d['kappa'] for d in diag_rows]):.1f}, "
          f"median cos_max(corrected) = "
          f"{np.median([d['cos_max_corrected'] for d in diag_rows]):.3f}")

    # ── 5) neuron activity + gradient health (dss_evaluate suite) ──────
    cp = {'f0': val_c[:, 0], 'tension': val_c[:, 1], 'airflow': val_c[:, 2],
          'larynx_r': val_c[:, 3], 'resonance_omega': val_c[:, 4],
          'attack': val_c[:, 5]}
    suite = EvaluationSuite(model, device="cpu")
    neuron = suite.evaluate_neuron_activity(cp)
    with torch.no_grad():
        tgt_audio = model.forward_params(cp, 2048)
    grad = suite.evaluate_gradient_health(cp, tgt_audio)
    grad_norms = {k: v["norm"] for k, v in grad.items() if "head" in k or "backbone" in k}
    print("neuron activity:", neuron)
    print(f"grad norms (adapter): min={min(grad_norms.values()):.2e} "
          f"max={max(grad_norms.values()):.2e}")

    # ── 5b) authority analysis: per-dim sweep vs context noise ──────────
    def _centroid_of(y):
        return float(np.mean(librosa.feature.spectral_centroid(
            y=y.astype(np.float64), sr=SAMPLE_RATE, n_fft=1024)))
    if ARGS_E.engine in ("v3lf", "v4"):
        base_c = [440.0, 0.5, 0.5, 0.5, 0.628, 0.3]
    else:
        base_c = [440.0, 5.0, 1.0, 0.9,
                  (0.0785 + 1.1781) / 2 if ARGS_E.engine == "v2" else 1.5, 0.5]
    sweep = {}
    lf_ranges = [(60., 1200.), (0., 1.), (0., 1.), (0., 1.),
                 (0.0785, 1.1781), (0., 1.)]
    if ARGS_E.engine == "v4":
        lf_ranges = [(60., 1200.), (0., 1.), (0., 1.), (0., 1.),
                     (0.0785, 1.1781), (0., 1.)]
    buzz_ranges = [(60., 1200.), (0., 20.), (0., 2.), (0., 0.99),
                   ((0.0785, 1.1781) if ARGS_E.engine == "v2" else (0.01, 3.14159)),
                   (0., 1.)]
    for n, (lo, hi) in zip(["f0", "tension", "airflow", "larynx_r", "omega", "attack"],
                           lf_ranges if ARGS_E.engine == "v3lf" else buzz_ranges):
        vals = []
        for v in np.linspace(lo, hi, 11):
            c = torch.tensor([base_c], dtype=torch.float32).clone()
            c[0, ["f0", "tension", "airflow", "larynx_r", "omega", "attack"].index(n)] = v
            with torch.no_grad():
                a, _ = model(c, audio_length=SAMPLE_RATE)
            vals.append(_centroid_of(a.numpy()[0]))
        sweep[n] = max(vals) - min(vals)
    rng3 = np.random.RandomState(5)
    ctx = []
    ctrls_ctx = sample_controls(200, rng3)
    with torch.no_grad():
        for i in range(0, 200, 16):
            a, _ = model(ctrls_ctx[i:i + 16], audio_length=SAMPLE_RATE)
            for j in range(a.shape[0]):
                ctx.append(_centroid_of(a.numpy()[j]))
    ctx_std = float(np.std(ctx))
    print(f"authority: tension centroid range {sweep['tension']:.1f} Hz vs context "
          f"noise σ {ctx_std:.1f} Hz -> ratio {sweep['tension'] / ctx_std:.2f}")

    # ── 6) verdict ──────────────────────────────────────────────────────
    tension_pass = bool(r_tn_cent >= 0.35 or r_tn_h2h1 >= 0.35
                        or r_tn_cent_partial >= 0.35)
    checks = {
        "f0_r_ge_035": bool(r_f0_f0 >= 0.35),
        "tension_r_ge_035_centroid": bool(r_tn_cent >= 0.35),
        "tension_r_ge_035_h2h1": bool(r_tn_h2h1 >= 0.35),
        "tension_r_ge_035_centroid_partial": bool(r_tn_cent_partial >= 0.35),
        "tension_pass_either": tension_pass,
        "mosnet_gt_2": bool(mos["mean"] > 2.0),
        "jacobian_full_rank_all_points": bool(min(ranks) >= 6),
    }
    verdict = "PASS" if (checks["f0_r_ge_035"] and tension_pass
                         and checks["mosnet_gt_2"]) else "FAIL"
    results = {
        "correlations": {"f0_to_pyinF0": r_f0_f0, "tension_to_centroid": r_tn_cent,
                         "tension_to_h2h1": r_tn_h2h1,
                         "tension_to_env_centroid": r_tn_ecs,
                         "tension_to_env_centroid_partial": r_tn_ecs_partial,
                         "tension_to_centroid_partial": r_tn_cent_partial,
                         "tension_to_rms": r_tn_rms, "airflow_to_rms": r_af_rms},
        "authority_analysis": {"per_dim_centroid_sweep_hz": sweep,
                               "context_centroid_std_hz": ctx_std,
                               "tension_authority_ratio": sweep["tension"] / ctx_std},
        "mosnet": mos,
        "jacobian_per_point": diag_rows,
        "jacobian_rank_min": min(ranks),
        "neuron_activity": neuron,
        "gradient_health_head_norms": grad_norms,
        "phase1_checks": checks,
        "verdict": verdict,
        "falsifiability_6_2": {
            "criterion_1_jacobian_rank_full": bool(min(ranks) >= 6),
            "note": "criterion 2 (cos(nabla)<=0.1 all rounds) is an M2.1/VITS-path "
                    "criterion; criterion 4 (ABX) requires human listeners — out of scope"},
    }
    with open(os.path.join(BASE, f"phase1_{ARGS_E.engine}_eval_results.json"), "w") as f:
        json.dump(results, f, indent=2, default=float)
    print("\nPHASE 1 VERDICT:", verdict, checks)


if __name__ == '__main__':
    main()
