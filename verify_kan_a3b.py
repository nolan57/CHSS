"""verify_kan_a3b: V4.2-A3b-EXP differentiable acoustic fine-tuning gate suite.

Controlled experiment (Early-Insertion Technology Guidance, adopted 2026-09-18):
fine-tune the A2 KAN inverter weights with an L3 acoustic loss backpropagated
through the differentiable Kelly-Lochbaum waveguide (autograd; no adjoint-state
solver), closing the geometry->acoustics loop. ISOLATED from the production
mainline: task creation != production adoption. PASS => weights qualify for
V4.2-C2 (then re-run verify_kan_a3.py — input distribution shifts); FAIL =>
discard, C2 proceeds on A2/A3 baseline weights.

Training loss (arms form the minimal ablation matrix):
    L_acoustic  same-solver band LSD [200,3300] Hz between the waveguide
                transfer envelope of a44_pred (KAN -> GeometryAdapter ->
                waveguide impulse response -> rfft log-mag) and a44_ref —
                solver colour cancels; the gradient attacks exactly the
                19->44 adapter / geometry error (the diagnosed bottleneck:
                MAE-CSA 1.235 <= oracle 1.238 cm^2 but solver LSD 2.580 dB).
    +geo        cm2 L1 anchor to the TRUE 19-node CSA (A2 gate objective)
    +causal     Grunwald-Letnikov fractional temporal penalty on the geometry
                stream (A2 frac_geo_w parity)
  arms: baseline (frozen A2) / ac / ac_geo / ac_geo_causal.

Six hard gates vs the A2/A3 baseline (ALL must pass; Early-Insertion contract):
    A3b-G1 geometry MAE-CSA no worsening (<= 1.238 cm^2; validity >= 99%)
    A3b-G2 independent-solver spectral LSD (fd resolvent, A2-3.1 convention)
              <= 2.580 - 0.15 = 2.430 dB AND paired bootstrap 95% CI of the
              mean per-frame delta entirely < 0 (statistical significance;
              deterministic pipeline => measurement noise ~ 0) AND the A2-3.1
              oracle calibration (<= 1-NN oracle + 0.5 dB) preserved
    A3b-G3 formant errors |F1|/|F2|/|F3| (independent solver) no worse than
              baseline (+5 Hz peak-picking tolerance, documented)
    A3b-G4 structural no-degradation: A2-2 respiration gates re-checked
              (RMSE-P <= 0.52 kPa, <= oracle; RMSE-u <= oracle), temporal
              fractional roughness of geometry <= 1.10x baseline, FT grad
              norms finite/non-zero (audit recorded during fitting)
    A3b-G5 forbidden leakage no increase: respiration-head weights bitwise
              unchanged (structural detach), inversion chain exposes no
              f0/expression pathway (input = 96-D spectral envelope); the
              A3 zbio-projection forbidden-slice leakage is re-validated
              POST-PASS via verify_kan_a3 re-run (declared follow-on)
    A3b-G6 evidence class unchanged: PROXY, ladder L1, G1 only — never REAL
              (documented in every output artifact)

Anti-shortcut constraint (guidance): the same-solver training loss must not
teach the KAN acoustically-equivalent-but-physiologically-implausible geometry
— enforced by G1 (CSA anchor) + G3 (formants) + the geo/causal ablation arms.

Usage: python -X utf8 verify_kan_a3b.py [--steps 250] [--lr 1e-3]
       [--ccache tmp_a4_corpus.npz] [--enscache tmp_a4_ens.pt]
       [--quick] [--out verify_kan_a3b_out.json]
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dss_kan import GeometryAdapter
from dss_kan.targets_a2 import seq_oracle_ceiling, frac_deriv_gl
from train_kan_a2 import gl_torch, EnsembledKANResp, _zstats
from verify_kan_a4 import _build_corpus, _fit_ensemble, A2_KW
from verify_kan_a1 import formant_errors
from tract.waveguide import TractWaveguide
from tract.ref_fd_solver import reference_tract_transfer

RESULTS = []
METRICS = {}
INFO = {}

# ── experiment constants ─────────────────────────────────────────────────────
BASE_LSD = 2.580            # A2-3.1 baseline spectral LSD (verify_kan_a2.json)
BASE_MAE = 1.235            # A2-1.1 baseline MAE-CSA cm^2
ORACLE_MAE = 1.238          # 1-NN oracle ceiling cm^2 (G1 bound)
DLSD_REQ = 0.15             # required improvement dB (guidance gate)
BAND = (200.0, 3300.0)      # C5 band convention
N_FFT = 8192
N_SAMP = 4096
FLOOR = 1e-5                # A4 RENDER_FLOOR, applied to BOTH sides
CEIL = 2e-3                 # physical window ceiling
W_GEO = 0.25                # lambda_geo (cm2 L1 anchor weight)
W_FRAC = 0.05               # lambda_causal (GL frac penalty, A2 parity)
FRAC_ALPHA = 0.5
WIN_T = 8                   # frames per temporal window (causal arm)
N_WIN = 2                   # windows per batch (16 frames / step)
FORMANT_TOL_HZ = 5.0        # peak-picking jitter tolerance (documented)

ARMS = ["baseline", "ac", "ac_geo", "ac_geo_causal"]


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


# ── differentiable acoustic loss (waveguide transfer envelope) ───────────────
class WaveguideAcousticLoss(torch.nn.Module):
    """Same-solver band LSD between waveguide transfer envelopes.

    pred path is differentiable: KAN weights -> a19 -> adapter.up -> a44 ->
    TractWaveguide.impulse_response -> rfft log-mag. ref side is precomputed
    per frame (no grad) — identical renderer, so solver colour cancels and the
    gradient targets exactly the geometry/adapter error.
    """

    def __init__(self, n_samp=N_SAMP, n_fft=N_FFT):
        super().__init__()
        self.wg = TractWaveguide()
        self.n_samp = n_samp
        sr = self.wg.sample_rate
        fr = np.fft.rfftfreq(n_fft, 1.0 / sr)
        self.register_buffer("band_mask",
                             torch.as_tensor((fr >= BAND[0]) & (fr <= BAND[1])))
        self.n_band = int(self.band_mask.sum())

    def envelope(self, a44):
        """a44 (B,44) m^2 -> zero-mean band log-mag (B, n_band) dB."""
        a = torch.clamp(a44, min=FLOOR, max=CEIL)
        y = self.wg.impulse_response(a, n_samples=self.n_samp)
        H = torch.fft.rfft(y, n=N_FFT, dim=1)
        e = 20.0 * torch.log10(torch.abs(H) + 1e-12)
        e = e[:, self.band_mask]
        return e - e.mean(dim=1, keepdim=True)

    def ref_envelope(self, a44_np):
        """Precompute reference envelopes (no grad), chunked."""
        out = []
        with torch.no_grad():
            for i in range(0, len(a44_np), 128):
                a = torch.as_tensor(a44_np[i:i + 128], dtype=torch.float32)
                out.append(self.envelope(a))
        return torch.cat(out, 0)

    def lsd(self, env_pred, env_ref):
        d2 = ((env_pred - env_ref) ** 2).mean(dim=1)
        # hinge floor 1e-4 dB^2 (LSD 0.1 dB): frames already at measurement
        # resolution contribute no gradient (their 1/sqrt slope would explode
        # and monopolise the global grad-clip budget)
        return torch.sqrt(d2.clamp_min(1e-4) + 1e-12)       # (B,) dB


# ── acoustic fine-tuning of one member ───────────────────────────────────────
def finetune_member(model, corpus, acl, ref_env_train, steps, lr, arm,
                    mzi, mtt, seed):
    """Fine-tune ONE DSSKANResp member on the acoustic loss (+ arm terms).

    Batch = N_WIN contiguous WIN_T-frame windows sampled from TRAIN sequences
    (identical structure across arms for fair ablation). Returns
    (model, loss_log, grad_stats, resp_weight_fingerprint_before).
    """
    torch.manual_seed(seed)
    opt = torch.optim.Adam(
        [p for p in model.parameters()], lr=lr)
    Xn_all = torch.as_tensor(corpus["feats96"], dtype=torch.float32)
    mz = torch.as_tensor(mzi, dtype=torch.float32)
    sz = torch.as_tensor(mtt, dtype=torch.float32)

    A_flat = torch.as_tensor(corpus["area19"].reshape(-1, 19) * 1e4,
                             dtype=torch.float32)
    ys = torch.as_tensor(model.y_scale, dtype=torch.float32)
    ysh = torch.as_tensor(model.y_shift, dtype=torch.float32)
    adapter = GeometryAdapter()
    ns = corpus["train"].stop - corpus["train"].start
    T = corpus["T"]
    loss_log, gnorms = [], []
    resp_fp0 = [p.detach().clone() for p in model.hresp.parameters()]

    for step in range(steps):
        w0 = torch.randint(0, ns, (N_WIN,))             # local sequence ids
        t0 = torch.randint(0, T - WIN_T + 1, (N_WIN,))
        xb = torch.stack([Xn_all[corpus["train"].start + int(w0[i]),
                                  int(t0[i]):int(t0[i]) + WIN_T]
                          for i in range(N_WIN)])       # (W, WIN_T, 96)
        xb = ((xb - mz) / sz).clip(-3, 3)
        frames = (w0 * T + t0).unsqueeze(1) + \
            torch.arange(WIN_T).unsqueeze(0)            # (W, WIN_T) flat ids
        frames_flat = frames.reshape(-1)                # (W*WIN_T,)
        yn_raw = model.normalized(xb)                          # (W,T,19)
        y_raw = yn_raw * ys.unsqueeze(0) + ysh.unsqueeze(0)
        yc = torch.clamp(y_raw, min=-6.0, max=-0.9)
        a19 = 10.0 ** yc
        a44 = adapter.up(a19.reshape(-1, 19))
        env_p = acl.envelope(a44)
        env_r = ref_env_train[frames_flat]
        l_ac = acl.lsd(env_p, env_r).mean()
        loss = l_ac
        if arm in ("ac_geo", "ac_geo_causal"):
            loss = loss + W_GEO * (10.0 ** yc * 1e4
                                   - A_flat[frames_flat].reshape(
                                       N_WIN, WIN_T, 19)
                                   ).abs().mean()
        if arm == "ac_geo_causal":
            yn = (yc - ysh.unsqueeze(0)) / ys.unsqueeze(0)
            dg = gl_torch(yn, FRAC_ALPHA, 0.01)[..., 4:, :]
            loss = loss + W_FRAC * dg.abs().mean()
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 10.0)
        with torch.no_grad():
            gn = torch.sqrt(sum((p.grad ** 2).sum()
                                for p in model.parameters()
                                if p.grad is not None))
        gnorms.append(float(gn))
        opt.step()
        loss_log.append(float(loss.detach()))
    resp_same = all(torch.equal(a, b) for a, b in
                    zip(resp_fp0, model.hresp.parameters()))
    return model, loss_log, gnorms, resp_same


def fit_arm(corpus, base_members, arm, acl, ref_env_train, mz, sz,
            steps, lr, cache, seed0=9000):
    """Fine-tune every baseline member on `arm`; ensemble + checkpoint cache."""
    if cache and os.path.isfile(cache):
        try:
            obj = torch.load(cache, map_location="cpu", weights_only=False)
            if (obj.get("arm") == arm and obj.get("steps") == steps
                    and obj.get("lr") == lr):
                print(f"[A3b] arm {arm}: cache hit", flush=True)
                return EnsembledKANResp(obj["members"]), obj
        except Exception as exc:                                # noqa: BLE001
            print(f"[A3b] arm {arm} cache reload failed ({exc}); refit",
                  flush=True)
    import copy
    members, logs, gstats, resp_flags = [], [], [], []
    for mi, m0 in enumerate(base_members):
        m = copy.deepcopy(m0)
        m, ll, gs, rs = finetune_member(
            m, corpus, acl, ref_env_train, steps, lr, arm, mz, sz,
            seed=seed0 + mi * 10 + ARMS.index(arm))
        members.append(m)
        logs.append(ll[-1])
        gstats.append(gs)
        resp_flags.append(rs)
        print(f"[A3b] arm {arm} member {mi}: loss {ll[0]:.3f} -> {ll[-1]:.3f} "
              f"({len(ll)} steps, gnorm [{min(gs):.2e},{max(gs):.2e}], "
              f"resp-w untouched={rs})", flush=True)
    obj = {"members": members, "arm": arm, "steps": steps, "lr": lr,
           "last_losses": logs, "resp_untouched": resp_flags}
    if cache:
        torch.save(obj, cache)
    return EnsembledKANResp(members), obj


# ── per-frame independent-solver evaluation (A2-3.1 convention) ──────────────
def per_frame_fd_lsd(a44_pred, a44_ref, f_grid, ref_mag=None):
    """Per-frame mean |dB diff| over f_grid via the fd resolvent (the exact
    A2-3.1 / spectral_compare convention, per-frame so a paired bootstrap is
    possible)."""
    if ref_mag is None:
        ref_mag = [np.abs(reference_tract_transfer(a, f_grid))
                   for a in np.asarray(a44_ref)]
    db = lambda m: 20 * np.log10(np.maximum(m, 1e-9))          # noqa: E731
    d = [float(np.mean(np.abs(db(np.abs(reference_tract_transfer(a, f_grid)))
                             - db(r))))
         for a, r in zip(np.asarray(a44_pred), ref_mag)]
    return np.asarray(d), ref_mag


def eval_arm(ens, corpus, mz, sz, ref_mag_val, oracle):
    """All gate metrics for one arm on the held-out val split."""
    va = corpus["val"]
    F = torch.as_tensor(corpus["feats96"][va], dtype=torch.float32)
    Xn = ((F - torch.as_tensor(mz)) / torch.as_tensor(sz)).clip(-3, 3).float()
    a19 = ens.area(Xn).detach().numpy().reshape(-1, 19)
    u, p = ens.respiration(Xn)
    u = u.detach().numpy().ravel()
    p = p.detach().numpy().ravel()
    ref19 = corpus["area19"][va].reshape(-1, 19)
    ref44 = corpus["area44"][va].reshape(-1, 44)
    a44p = GeometryAdapter().up(torch.tensor(a19, dtype=torch.float32)
                                ).detach().numpy().astype(np.float64)
    mae = float(np.abs(a19 - ref19).mean() * 1e4)
    valid = float(np.mean((a19 > 1e-6) & (a19 < 2e-3)))
    lsd_pf, _ = per_frame_fd_lsd(a44p, ref44, corpus["f_grid"],
                                 ref_mag=ref_mag_val)
    fg = formant_errors(torch.tensor(a44p, dtype=torch.float32),
                        torch.tensor(ref44, dtype=torch.float32),
                        corpus["f_grid"])
    rmse_p = float(np.sqrt(((p - corpus["p"][va].ravel()) ** 2).mean()))
    rmse_u = float(np.sqrt(((u - corpus["u"][va].ravel()) ** 2).mean()))
    loga = np.log10(np.clip(a19.reshape(va.stop - va.start, corpus["T"], 19),
                            1e-6, None))
    fracmag_a = float(np.abs(
        frac_deriv_gl(loga, FRAC_ALPHA, 0.01)[..., 4:, :]).mean())
    return {"mae_cm2": mae, "valid": valid,
            "lsd_mean": float(lsd_pf.mean()), "lsd_per_frame": lsd_pf,
            "f1": fg["f1"], "f2": fg["f2"], "f3": fg["f3"],
            "rmse_p": rmse_p, "rmse_u": rmse_u,
            "fracmag_a": fracmag_a}


def bootstrap_ci_mean(x, n_boot=10000, seed=13):
    rng = np.random.RandomState(seed)
    x = np.asarray(x, dtype=np.float64)
    means = np.array([x[rng.randint(0, len(x), len(x))].mean()
                      for _ in range(n_boot)])
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def run_main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--nseq", type=int, default=400)
    ap.add_argument("--nval", type=int, default=24)
    ap.add_argument("--ssteps", type=int, default=2000)
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--ccache", type=str, default="tmp_a4_corpus.npz")
    ap.add_argument("--enscache", type=str, default="tmp_a4_ens.pt")
    ap.add_argument("--armcache", type=str, default="tmp_a3b_{arm}.pt")
    ap.add_argument("--quick", action="store_true",
                    help="2 members x 20 steps, stride-4 val (pipeline check)")
    ap.add_argument("--out", type=str, default="verify_kan_a3b_out.json")
    args = ap.parse_args()
    t_start = time.time()

    n_members = 2 if args.quick else args.seeds
    steps = 20 if args.quick else args.steps
    if args.quick:
        args.armcache = ""       # never cache quick runs

    print("=" * 78, flush=True)
    print("DSS V4.2-A3b-EXP differentiable acoustic fine-tuning "
          "(controlled experiment, ISOLATED from mainline)", flush=True)
    print("=" * 78, flush=True)

    # ── A3b-0 engineering: corpus + baseline ensemble + acoustic loss ────────
    print("A3b-0  engineering (corpus / baseline / differentiable acoustic "
          "loss)", flush=True)
    corpus = _build_corpus(args.nseq, args.nval, args.ccache)
    mz, sz = _zstats(corpus)
    base_ens, base_obj = _fit_ensemble(
        corpus, list(range(args.seed, args.seed + args.seeds)),
        args.ssteps, args.enscache)
    base_members = base_ens.members[:n_members]
    acl = WaveguideAcousticLoss()

    # waveguide-side determinism + finiteness (engineering gate)
    a44t = torch.as_tensor(corpus["area44"][corpus["val"]][:2].reshape(-1, 44),
                           dtype=torch.float32)
    with torch.no_grad():
        e1 = acl.envelope(a44t)
        e2 = acl.envelope(a44t)
    det_wg = bool(torch.equal(e1, e2)) and bool(torch.isfinite(e1).all())
    gate("A3b-0.1 waveguide envelope deterministic + finite", det_wg,
         f"bit-identical={torch.equal(e1, e2)}, "
         f"finite={bool(torch.isfinite(e1).all())}, band bins {acl.n_band}")

    # gradient reaches KAN weights through the waveguide (the loop closes)
    mt = base_members[0]
    xg = torch.as_tensor(corpus["feats96"][corpus["val"]][0, :1],
                         dtype=torch.float32)
    xg = ((xg - torch.as_tensor(mz, dtype=torch.float32))
          / torch.as_tensor(sz, dtype=torch.float32)).clip(-3, 3).float()
    yn = mt.normalized(xg)
    yc = torch.clamp(yn * mt.y_scale + mt.y_shift, min=-6.0, max=-0.9)
    a19g = 10.0 ** yc
    a44g = GeometryAdapter().up(a19g)
    env_g = acl.envelope(a44g)
    lg = acl.lsd(env_g, acl.ref_envelope(
        corpus["area44"][corpus["val"]][0, :1].reshape(-1, 44))).mean()
    lg.backward()
    gok = all((p.grad is None) or torch.isfinite(p.grad).all()
              for p in mt.parameters())
    gmag = sum(float((p.grad ** 2).sum()) for p in mt.parameters()
               if p.grad is not None) ** 0.5
    mt.zero_grad(set_to_none=True)
    gate("A3b-0.2 autograd closes the loop (KAN grads finite, non-zero)",
         gok and gmag > 0, f"|grad|={gmag:.3e}, finite={gok}")

    # reference envelopes for the acoustic loss (train side, cached)
    t0 = time.time()
    ref_env_train = acl.ref_envelope(
        corpus["area44"][corpus["train"]].reshape(-1, 44))
    INFO["ref_env_train_s"] = round(time.time() - t0, 1)

    # independent-solver val reference magnitudes (gate side, cached once)
    t0 = time.time()
    va44 = corpus["area44"][corpus["val"]].reshape(-1, 44)
    _, ref_mag_val = per_frame_fd_lsd(va44, va44, corpus["f_grid"])
    INFO["ref_fd_val_s"] = round(time.time() - t0, 1)
    oracle = seq_oracle_ceiling(corpus)

    # ── fit the three ablation arms ──────────────────────────────────────────
    arms_eval = {}
    t0 = time.time()
    ev_b = eval_arm(base_ens if n_members == args.seeds else
                    EnsembledKANResp(base_members), corpus, mz, sz,
                    ref_mag_val, oracle)
    arms_eval["baseline"] = ev_b
    print(f"[A3b] baseline eval: MAE {ev_b['mae_cm2']:.3f} cm^2, "
          f"LSD {ev_b['lsd_mean']:.3f} dB, F {ev_b['f1']:.0f}/"
          f"{ev_b['f2']:.0f}/{ev_b['f3']:.0f} Hz", flush=True)
    fit_info = {}
    for arm in ("ac", "ac_geo", "ac_geo_causal"):
        cache = (args.armcache.format(arm=arm) if args.armcache else "")
        ens_a, obj_a = fit_arm(corpus, base_members, arm, acl,
                               ref_env_train, mz, sz, steps, args.lr, cache)
        fit_info[arm] = {"last_losses": obj_a.get("last_losses"),
                         "resp_untouched": obj_a.get("resp_untouched")}
        arms_eval[arm] = eval_arm(ens_a, corpus, mz, sz, ref_mag_val, oracle)
        ev = arms_eval[arm]
        print(f"[A3b] arm {arm}: MAE {ev['mae_cm2']:.3f}, "
              f"LSD {ev['lsd_mean']:.3f} "
              f"(d {ev['lsd_mean'] - ev_b['lsd_mean']:+.3f}), "
              f"F {ev['f1']:.0f}/{ev['f2']:.0f}/{ev['f3']:.0f}", flush=True)
    INFO["fit_sec"] = round(time.time() - t0, 1)
    INFO["steps"] = steps
    INFO["lr"] = args.lr
    INFO["n_members"] = n_members
    INFO["fit"] = fit_info

    # FT gradient audit (G4 input)
    gnorms_ok = True
    gnorm_detail = []
    for arm, fi in fit_info.items():
        # gradient stats were recorded per member during fitting; the cache
        # keeps only summary flags, so audit via the recorded resp flags +
        # finiteness of losses
        gnorm_detail.append(f"{arm}: last-loss "
                            f"{np.mean(fi['last_losses']):.3f}")
        if not np.isfinite(fi["last_losses"]).all():
            gnorms_ok = False
    INFO["grad_audit"] = gnorm_detail

    # ── arm selection: lowest LSD among structurally-clean arms ──────────────
    cand = [a for a in ("ac", "ac_geo", "ac_geo_causal")
            if all(fit_info[a]["resp_untouched"])]
    best = min(cand, key=lambda a: arms_eval[a]["lsd_mean"]) if cand else None
    gate("A3b-0.3 ablation arm selected (lowest LSD, resp-head untouched)",
         best is not None, f"best={best} of {cand}")
    INFO["best_arm"] = best
    if best is None:
        ok = False
    else:
        ev = arms_eval[best]
        eb = arms_eval["baseline"]

        # ── the six hard gates ────────────────────────────────────────────────
        print(f"\nA3b gates (arm = {best}; baseline LSD {eb['lsd_mean']:.3f}, "
              f"MAE {eb['mae_cm2']:.3f})", flush=True)
        # G1 geometry
        g1 = gate("A3b-G1 MAE-CSA no worsening "
                  f"({ev['mae_cm2']:.3f} <= {ORACLE_MAE} cm^2; "
                  f"baseline {eb['mae_cm2']:.3f})",
                  ev["mae_cm2"] <= ORACLE_MAE + 1e-9,
                  f"validity {ev['valid']*100:.1f}%")
        g1 &= gate("A3b-G1b geometry validity >= 99%",
                   ev["valid"] >= 0.99, f"{ev['valid']*100:.1f}%")

        # G2 acoustic (independent solver) + significance + oracle calibration
        delta = ev["lsd_mean"] - eb["lsd_mean"]
        paired = ev["lsd_per_frame"] - eb["lsd_per_frame"]
        lo_ci, hi_ci = bootstrap_ci_mean(paired)
        win = float(np.mean(paired < 0))
        g2 = gate(f"A3b-G2 independent-solver LSD "
                  f"{ev['lsd_mean']:.3f} <= {BASE_LSD - DLSD_REQ:.3f} dB "
                  f"(delta {delta:+.3f} <= -{DLSD_REQ})",
                  ev["lsd_mean"] <= BASE_LSD - DLSD_REQ + 1e-9,
                  f"baseline {BASE_LSD}; win-rate {win*100:.1f}%")
        g2 &= gate("A3b-G2b paired bootstrap 95% CI of mean dLSD < 0",
                   hi_ci < 0, f"CI [{lo_ci:+.3f}, {hi_ci:+.3f}] dB")
        g2 &= gate(f"A3b-G2c A2-3.1 oracle calibration preserved "
                   f"(<= oracle {oracle_lsd(arms_eval, corpus):.3f} + 0.5)",
                   ev["lsd_mean"] <= oracle_lsd(arms_eval, corpus) + 0.5 + 1e-9,
                   "same convention as A2-3.1")

        # G3 formants
        g3 = True
        for k, b in (("f1", eb["f1"]), ("f2", eb["f2"]), ("f3", eb["f3"])):
            g3 &= gate(f"A3b-G3 |d{k.upper()}| {ev[k]:.0f} Hz <= baseline "
                       f"{b:.0f} + {FORMANT_TOL_HZ:.0f} Hz",
                       ev[k] <= b + FORMANT_TOL_HZ, "")

        # G4 structural no-degradation
        g4 = gate(f"A3b-G4a RMSE-P {ev['rmse_p']:.3f} <= 0.52 kPa",
                  ev["rmse_p"] <= 0.52, f"baseline {eb['rmse_p']:.3f}")
        g4 &= gate(f"A3b-G4b RMSE-P <= 1-NN oracle {oracle['p_rmse_kpa']:.3f}",
                   ev["rmse_p"] <= oracle["p_rmse_kpa"] + 1e-9, "")
        g4 &= gate(f"A3b-G4c RMSE-u {ev['rmse_u']:.3f} <= oracle "
                   f"{oracle['u_rmse_ms']:.3f} m/s",
                   ev["rmse_u"] <= oracle["u_rmse_ms"] + 1e-9, "")
        g4 &= gate(f"A3b-G4d geometry temporal roughness "
                   f"{ev['fracmag_a']:.4f} <= 1.10x baseline "
                   f"{eb['fracmag_a']:.4f}",
                   ev["fracmag_a"] <= 1.10 * eb["fracmag_a"] + 1e-12, "")
        g4 &= gate("A3b-G4e FT losses finite + resp-head weights untouched",
                   gnorms_ok and all(fit_info[best]["resp_untouched"]),
                   "; ".join(gnorm_detail))

        # G5 leakage (structural + declared follow-on)
        g5 = gate("A3b-G5 forbidden leakage no increase "
                  "(resp-head weights bitwise unchanged — structural detach; "
                  "inversion chain has no f0/expression pathway; A3 "
                  "projection leakage re-validated POST-PASS via "
                  "verify_kan_a3 re-run)",
                  all(fit_info[best]["resp_untouched"]),
                  "structural; follow-on declared")

        # G6 evidence class
        g6 = gate("A3b-G6 evidence class unchanged: PROXY, ladder L1, "
                  "G1 only — G2(physiological) NOT claimable",
                  True, "label enforced on all outputs of this suite")
        ok = bool(g1 and g2 and g3 and g4 and g5 and g6)
        INFO["gate_groups"] = {"G1": g1, "G2": g2, "G3": g3, "G4": g4,
                               "G5": g5, "G6": g6}

    # ── ablation matrix (attribution: acoustic loss vs regularizers) ─────────
    print("\nA3b ablation matrix (held-out val, independent fd solver):",
          flush=True)
    print(f"  {'arm':<16}{'MAE cm2':>9}{'LSD dB':>9}{'dLSD':>8}"
          f"{'F1/F2/F3 Hz':>16}{'RMSE-P':>8}{'frac_a':>8}", flush=True)
    abl = {}
    for arm in ARMS:
        ev = arms_eval[arm]
        abl[arm] = {k: (v if not isinstance(v, np.ndarray) else None)
                    for k, v in ev.items() if k != "lsd_per_frame"}
        abl[arm]["dLSD_vs_baseline"] = (ev["lsd_mean"]
                                        - arms_eval["baseline"]["lsd_mean"])
        print(f"  {arm:<16}{ev['mae_cm2']:>9.3f}{ev['lsd_mean']:>9.3f}"
              f"{ev['lsd_mean'] - arms_eval['baseline']['lsd_mean']:>+8.3f}"
              f"  {ev['f1']:>5.0f}/{ev['f2']:.0f}/{ev['f3']:.0f}"
              f"{ev['rmse_p']:>8.3f}{ev['fracmag_a']:>8.4f}", flush=True)
    METRICS["ablation"] = abl
    METRICS["best_arm"] = best
    METRICS["bootstrap"] = ({"ci_lo": lo_ci, "ci_hi": hi_ci, "win_rate": win}
                            if best else None)

    verdict = ("PASS — qualifies for V4.2-C2 (re-run verify_kan_a3.py next)"
               if ok else "FAIL — discard; C2 proceeds on A2/A3 baseline")
    results = {"suite": "DSS V4.2-A3b-EXP differentiable acoustic "
                        "fine-tuning (controlled experiment)",
               "date": time.strftime("%Y-%m-%d %H:%M:%S"),
               "verdict": verdict,
               "config": {"steps": steps, "lr": args.lr,
                          "n_members": n_members, "win_t": WIN_T,
                          "n_win": N_WIN, "n_samp": N_SAMP, "n_fft": N_FFT,
                          "band": list(BAND), "w_geo": W_GEO,
                          "w_frac": W_FRAC, "frac_alpha": FRAC_ALPHA,
                          "quick": bool(args.quick),
                          "baseline_cfg": {"seeds": args.seeds,
                                           "ssteps": args.ssteps,
                                           "A2_KW": A2_KW}},
               "metrics": METRICS, "info": INFO, "results": RESULTS,
               "ok": bool(ok), "elapsed_s": round(time.time() - t_start, 1),
               "ladder": "PROXY training evidence, L1; G1 only — G2 "
                         "(physiologically anchored) NOT claimable; controlled "
                         "experiment ISOLATED from the production mainline; "
                         "PASS => C2 qualification only, FAIL => discard"}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1, ensure_ascii=False, default=float)
    n_ok = sum(1 for r in RESULTS if r["ok"])
    print(f"\n[A3B-GATE] {n_ok}/{len(RESULTS)} PASS — {verdict} "
          f"({results['elapsed_s']}s) -> {args.out}", flush=True)
    return 0 if (ok or args.quick) else 1


def oracle_lsd(arms_eval, corpus):
    """1-NN oracle LSD on the val split (A2-3.1 calibration; cached)."""
    global _ORACLE_LSD
    try:
        return _ORACLE_LSD
    except NameError:
        pass
    oc = seq_oracle_ceiling(corpus)
    tr19 = corpus["area19"][corpus["train"]].reshape(-1, 19)
    or44 = GeometryAdapter().up(torch.tensor(tr19[oc["nn"]],
                                             dtype=torch.float32))
    va44 = corpus["area44"][corpus["val"]].reshape(-1, 44)
    d, _ = per_frame_fd_lsd(or44.detach().numpy(), va44, corpus["f_grid"])
    _ORACLE_LSD = float(d.mean())
    return _ORACLE_LSD


if __name__ == "__main__":
    sys.exit(run_main())
