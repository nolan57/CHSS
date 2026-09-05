"""DSS Phase 1 training runner (v1..v4 engines).

Reconstructed 2026-09-04 after accidental truncation (content identical to the
post-phase1.5 state, plus the v4 airflow sampling-range fix noted inline).

Usage:
  python run_phase1.py --engine v4 --steps 3000 --gradnorm 1
"""
import os, sys, math, random, time, csv
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import argparse
ap = argparse.ArgumentParser()
ap.add_argument("--engine", choices=["v1", "v2", "v3", "v3lf", "v4", "v5", "v6"], default="v1")
ap.add_argument("--steps", type=int, default=500)
ap.add_argument("--gradnorm", type=int, default=0,
                help="1: per-term gradient balancing (v4)")
ARGS, _ = ap.parse_known_args()

if ARGS.engine == "v2":
    from dss_model_v2 import DSSEngine
    OMEGA_LO, OMEGA_HI = 0.0785, 1.1781          # formant band 200-3000 Hz
    TENSION_HI = 20.0
elif ARGS.engine == "v3":
    from dss_model_v3 import DSSEngine
    OMEGA_LO, OMEGA_HI = 0.0785, 1.1781
    TENSION_HI = 4.0                              # tau remap
elif ARGS.engine == "v3lf":
    from dss_model_v3lf import DSSEngine
    OMEGA_LO, OMEGA_HI = 0.0785, 1.1781
    TENSION_HI = 1.0                              # LF: tension in [0,1]
elif ARGS.engine == "v4":
    from dss_model_v4 import DSSEngine            # LF + vocal tract (F2 position)
    OMEGA_LO, OMEGA_HI = 0.0785, 1.1781
    TENSION_HI = 1.0
elif ARGS.engine == "v5":
    from dss_model_v5 import DSSEngine            # v4 + dynamics + post-limiter gain
    OMEGA_LO, OMEGA_HI = 0.0785, 1.1781
    TENSION_HI = 1.0
elif ARGS.engine == "v6":
    from dss_model_v6 import DSSEngine            # v5 + CycleRMSNormalizer (Module B)
    OMEGA_LO, OMEGA_HI = 0.0785, 1.1781
    TENSION_HI = 1.0
else:
    from dss_model_patched import DSSEngine
    from dss_config import OMEGA_MIN, OMEGA_MAX
    OMEGA_LO, OMEGA_HI = OMEGA_MIN, OMEGA_MAX
    TENSION_HI = 20.0
from dss_train import NeuronActivityMonitor
from dss_data import MelSpectrogram
from dss_config import (SAMPLE_RATE, JACOBIAN_EPS, LOSS_F0, LOSS_SPECTRAL,
                        LOSS_JACOBIAN_SENS, LOSS_JACOBIAN_DECOUPLE,
                        GRADIENT_CLIP, LEARNING_RATE, NEURON_CHECK_EVERY,
                        TENSION_MAX, AIRFLOW_MAX, ATTACK_MAX, R_MAX, R_MIN,
                        OMEGA_MAX, OMEGA_MIN, F0_MIN, F0_MAX)

L_MAIN = 4096      # 256 ms
L_JAC = 512
BATCH = 16
STEPS = 500
VAL_N = 64
LAMBDA_TENSION = 1.0
LAMBDA_PARAM_ALL = 1.0


def _param_ranges():
    if ARGS.engine == "v2" or ARGS.engine in ("v3lf", "v4"):
        om = (0.0785, 1.1781)
    else:
        om = (OMEGA_MIN, OMEGA_MAX)
    th = TENSION_HI
    if ARGS.engine in ("v3lf", "v4", "v5", "v6"):
        return torch.tensor([F0_MAX - F0_MIN, 1.0, 1.0, 1.0, om[1] - om[0], 1.0])
    return torch.tensor([F0_MAX - F0_MIN, th, AIRFLOW_MAX,
                         0.45, om[1] - om[0], ATTACK_MAX])


BASE = os.path.dirname(os.path.abspath(__file__))
CKPT = os.path.join(BASE, "checkpoints", f"dss_phase1_{ARGS.engine}_best.pth")


def sample_controls(n, rng):
    """Physical-scale 6D controls (same distribution as SyntheticDataGenerator)."""
    f0 = torch.clamp(torch.randn(n) * 50.0 + 440.0, F0_MIN, F0_MAX)
    t = torch.rand(n) * TENSION_HI
    if ARGS.engine in ("v4", "v5", "v6"):
        af = torch.rand(n)          # FIX: A0 map takes [0,1]; the inherited
        # AIRFLOW_MAX=2.0 range clamped half the control space (identity MSE
        # floor 0.238, realized gain 0.58) — found by P2 pre-flight.
    else:
        af = torch.rand(n) * AIRFLOW_MAX
    if ARGS.engine in ("v2", "v3"):
        r = torch.rand(n) * (0.95 - 0.5) + 0.5      # v2e resonance band
    elif ARGS.engine in ("v3lf", "v4", "v5", "v6"):
        r = torch.rand(n)                            # larynx normalized [0,1]
    else:
        r = torch.rand(n) * (R_MAX - R_MIN) + R_MIN
    w = torch.rand(n) * (OMEGA_HI - OMEGA_LO) + OMEGA_LO
    at = torch.rand(n) * ATTACK_MAX
    return torch.stack([f0, t, af, r, w, at], dim=-1)


def main():
    rng = np.random.RandomState(0)
    model = DSSEngine(sample_rate=SAMPLE_RATE)
    model.train()
    mel = MelSpectrogram(sample_rate=SAMPLE_RATE)
    mse = nn.MSELoss()
    monitor = NeuronActivityMonitor()

    val_c = sample_controls(VAL_N, rng)

    @torch.no_grad()
    def target_audio(c, length):
        """Frozen ground-truth teacher: control values ARE the physical
        parameters (identity mapping), rendered by the same DSP chain with the
        adapter bypassed."""
        params_gt = {'f0': c[:, 0], 'tension': c[:, 1], 'airflow': c[:, 2],
                     'larynx_r': c[:, 3], 'resonance_omega': c[:, 4],
                     'attack': c[:, 5]}
        return model.forward_params(params_gt, length).detach()

    def jac_losses(c):
        eps = JACOBIAN_EPS
        cols = []
        for j in range(6):
            cp_, cm_ = c.clone(), c.clone()
            cp_[:, j] += eps; cm_[:, j] -= eps
            op_, _ = model(cp_, audio_length=L_JAC)
            om_, _ = model(cm_, audio_length=L_JAC)
            cols.append((op_ - om_) / (2 * eps))
        J = torch.stack(cols, dim=-1)                    # (B,T,6)
        JtJ = torch.bmm(J.transpose(1, 2), J)            # (B,6,6)
        eye = torch.eye(6, dtype=torch.bool)
        # decoupling = orthogonality only, on ALIVE column pairs (near-zero
        # columns would blow up 1/nrm^2 into NaN)
        d = torch.diagonal(JtJ, dim1=1, dim2=2)          # (B,6)
        scale = d.max(dim=1, keepdim=True).values + 1e-12
        alive = (d > 0.01 * scale).float()
        nrm = (d.abs() + 1e-12).sqrt()
        corr = JtJ / nrm.unsqueeze(2) / nrm.unsqueeze(1)
        pair = alive.unsqueeze(2) * alive.unsqueeze(1) * (~eye).float()
        off = (corr.pow(2) * pair).sum() / (pair.sum() + 1.0)
        # bounded sens surrogate: weakest/strongest column energy
        dsafe = d.clamp(min=0) + 1e-12
        l_sens = -(dsafe.min(dim=1).values / dsafe.max(dim=1).values).mean()
        l_dec = off
        return l_sens, l_dec

    @torch.no_grad()
    def val_metrics():
        """Param-identity |r| (theory 3.3 checkpoint criterion)."""
        model.eval()
        preds = []
        for i in range(0, VAL_N, BATCH):
            _, params = model(val_c[i:i + BATCH], audio_length=64)
            preds.append(torch.stack([params['f0'], params['tension']], dim=1))
        P = torch.cat(preds).numpy()
        T_ = val_c.numpy()[:, :2]
        rs = []
        for k in range(2):
            if P[:, k].std() < 1e-9 or T_[:, k].std() < 1e-9:
                rs.append(0.0)
            else:
                rs.append(abs(float(np.corrcoef(P[:, k], T_[:, k])[0, 1])))
        model.train()
        return rs, float(np.mean(rs))

    if ARGS.engine in ("v4", "v5", "v6") and not ARGS.gradnorm:
        # uncertainty path (kept for reproducibility of the phase1.4b run;
        # the phase1.5 official run uses --gradnorm 1 instead)
        log_vars = nn.Parameter(torch.zeros(6))
        opt = optim.Adam(list(model.parameters()) + [log_vars], lr=LEARNING_RATE)
    else:
        opt = optim.Adam(model.parameters(), lr=LEARNING_RATE)
    STEPS = ARGS.steps
    sched = optim.lr_scheduler.CosineAnnealingLR(opt, T_max=STEPS, eta_min=1e-5)
    rows, best_r, t0 = [], -1.0, time.time()

    for step in range(1, STEPS + 1):
        c = sample_controls(BATCH, rng)
        with torch.no_grad():
            tgt = target_audio(c, L_MAIN)
        audio_pred, params = model(c, audio_length=L_MAIN)

        l_f0 = mse(params['f0'], c[:, 0])
        l_tn = mse(params['tension'], c[:, 1])
        ranges = _param_ranges()
        pred_all = torch.stack([params['f0'], params['tension'],
                                params['airflow'], params['larynx_r'],
                                params['resonance_omega'], params['attack']], dim=1)
        l_par = (((pred_all - c) / ranges) ** 2)[:, 2:].mean()
        l_spec = mse(mel(audio_pred), mel(tgt))
        l_sens, l_dec = jac_losses(c)
        if ARGS.engine in ("v4", "v5", "v6") and not ARGS.gradnorm:
            per_dim = (((pred_all - c) / ranges) ** 2).mean(dim=0)
            terms = torch.stack([per_dim[1], per_dim[2], per_dim[3],
                                 per_dim[4], per_dim[5], l_spec])
            lv = log_vars.clamp(-2.0, 2.0)
            w = torch.exp(-lv).clamp(min=0.3)
            loss = ((w * terms + lv).sum() + l_f0
                    + LOSS_JACOBIAN_SENS * l_sens + 0.1 * l_dec)
        else:
            loss = (LOSS_F0 * l_f0 + LAMBDA_TENSION * l_tn + l_par
                    + LOSS_SPECTRAL * l_spec
                    + LOSS_JACOBIAN_SENS * l_sens + 0.1 * l_dec)

        opt.zero_grad()
        if ARGS.engine in ("v4", "v5", "v6") and ARGS.gradnorm:
            # Phase 1.5 FIX-C: GradNorm-lite per-term gradient balancing.
            # Each term backpropagated separately, gradient normalized to a
            # common norm, then accumulated: equal-share update directions,
            # total stays below the clip threshold (scales become irrelevant).
            p_list = list(model.parameters())
            for p in p_list:
                p.grad = torch.zeros_like(p)
            terms_g = [l_f0, l_tn,
                       (((pred_all - c) / ranges) ** 2)[:, 2].mean(),
                       (((pred_all - c) / ranges) ** 2)[:, 3].mean(),
                       (((pred_all - c) / ranges) ** 2)[:, 4].mean(),
                       (((pred_all - c) / ranges) ** 2)[:, 5].mean(),
                       l_spec, l_sens, 0.1 * l_dec]
            common = 1.0
            for Lt in terms_g:
                if not isinstance(Lt, torch.Tensor) or not Lt.requires_grad:
                    continue
                gs = torch.autograd.grad(Lt, p_list, retain_graph=True,
                                         allow_unused=True)
                nrm = math.sqrt(sum((g ** 2).sum().item()
                                    for g in gs if g is not None))
                if not math.isfinite(nrm) or nrm < 1e-12:
                    continue
                sc = common / nrm
                for p, g in zip(p_list, gs):
                    if g is not None:
                        p.grad += g * sc
            gn = 0.0
        else:
            if not torch.isfinite(loss):
                print(f"[P1] {step:4d} non-finite loss -> step skipped", flush=True)
                sched.step()
                continue
            loss.backward()
            gn = float(torch.nn.utils.clip_grad_norm_(model.parameters(), GRADIENT_CLIP))
            if not math.isfinite(gn):
                opt.zero_grad()
                print(f"[P1] {step:4d} non-finite grad -> step skipped", flush=True)
                sched.step()
                continue
        opt.step(); sched.step()

        if step % 20 == 0 or step == 1:
            rs, rmean = val_metrics()
            rows.append((step, float(l_f0), float(l_tn), float(l_par),
                         float(l_spec), float(l_sens), float(l_dec), rmean, gn))
            print(f"[P1] {step:4d} f0={float(l_f0):8.1f} tn={float(l_tn):6.2f} "
                  f"par={float(l_par):6.3f} spec={float(l_spec):7.3f} "
                  f"sens={float(l_sens):9.2e} dec={float(l_dec):8.2e} "
                  f"|r|f0={rs[0]:.3f} |r|tn={rs[1]:.3f} gn={gn:.1e} "
                  f"({(time.time()-t0)/step:.2f}s/step)", flush=True)
            if rmean > best_r:
                best_r = rmean
                torch.save({'step': step, 'model_state': model.state_dict(),
                            'val_r_mean': rmean, 'val_r': rs}, CKPT)
        if step % NEURON_CHECK_EVERY == 0:
            monitor.check_and_reinit(model, c.detach(), step, print)

    torch.save({'step': STEPS, 'model_state': model.state_dict()},
               CKPT.replace("_best", "_final"))
    with open(os.path.join(BASE, f"phase1_{ARGS.engine}_training_log.csv"), "w",
              newline="") as f:
        w = csv.writer(f)
        w.writerow(["step", "f0_loss", "tension_loss", "param_loss",
                    "spectral_loss", "jac_sens", "jac_decouple",
                    "val_r_mean", "grad_norm"])
        w.writerows(rows)
    print(f"Phase 1 done. best val |r| mean = {best_r:.4f}")


if __name__ == '__main__':
    main()
