"""M5.0 verification suite (design doc §12 categories A-E + M3.2 regression).

Run after training:  python verify_bio_latent.py --ckpt checkpoints/bio_latent_final.pth

Categories:
  A. Temporal coherence     — velocity/acceleration smoothness, discontinuity rate
  B. Biological plausibility — tension->closure, airflow->turbulence,
                               larynx->spectral-tilt couplings (Head B / Head C)
  C. Expressive diversity    — same controls + different pseudo-style embeddings
                               -> different bio/acoustic outcomes, pitch held
                               constant; cluster speaker-independence
  D. Latent intervention     — Z_glottal +10% -> closure up / breathiness↓ /
                               no pitch collapse; group independence
  E. Latent interpolation    — smooth transition in Z space
  F. Head A cross-talk regression (M3.2 gate) — forbidden -> f0 < 5 cents
  G. Adversarial decoupling  — permutation-baseline leakage delta-R2

M5.5.11 gate revisions (measured-corpus authority, user-approved):
  - B airflow: |r| > 0.5 (sign-invariant — the AVID corpus itself has
    airflow~turbulence r = -0.59; the measured model legitimately sweeps
    negative; L_sign anchors the LATENT polarity to the EGG target).
  - C: styles = the K=8 GMM pseudo-style embeddings (doc target bio dist
    > 0.02); NEW cluster speaker-independence gate (NMI <= permutation
    chance p95).
  - D Test2: turbulence moves DATA-CONSISTENTLY (decrease — corpus r=-0.59),
    with a magnitude floor (0.005) so noise-level mediation cannot pass.
  - D axes with no corpus support (tension~h1h2 r=-0.004, airflow~h1h2
    r=+0.017) are INFORMATIONAL — reported, not gated.

Writes bio_latent_verify.json + console PASS/FAIL per criterion.
"""
import os
import sys
import json
import argparse

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bio_latent import BioLatentVAE, data, RANGES, Z_GROUPS
from bio_latent.bio_vae import CONTROL_KEYS, BIO_AUX_KEYS, ACOUSTIC_KEYS

BASE = os.path.dirname(os.path.abspath(__file__))
NAMES = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']
FORBIDDEN_TO_F0 = [2, 3, 4, 5]          # airflow/larynx/omega/attack (A_bio col 0)
SCALE = torch.tensor([(hi - lo) / 2 for lo, hi in RANGES])

RESULTS = []
INFO = []


def check(cat, name, cond, detail="", gated=True):
    if gated:
        RESULTS.append({"category": cat, "name": name,
                        "pass": bool(cond), "detail": detail})
        tag = 'PASS' if cond else 'FAIL'
    else:
        INFO.append({"category": cat, "name": name, "detail": detail})
        tag = 'INFO'
    print(f"[{tag}] {cat} {name}" + (f"  ({detail})" if detail else ""))


def load_model(ckpt_path):
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    n_styles = ck["model"]["style_bank.weight"].shape[0]
    n_speakers = ck["model"]["speaker_bank.weight"].shape[0]
    model = BioLatentVAE(hidden_dim=ck["args"].get("hidden", 64),
                         n_styles=n_styles, n_speakers=n_speakers)
    try:
        model.load_state_dict(ck["model"])
    except RuntimeError:
        # pre-M5.5.11 checkpoints lack style_probe / spk_adv
        model.load_state_dict(ck["model"], strict=False)
    model.eval()
    return model, ck


def head_a_cross_talk(model, style=None, n_pts=21, contexts=(0.3, 0.5, 0.7)):
    """M3.2-style sweep on Head A refined outputs (center frame)."""
    f0_cents = np.zeros(6)
    rel = np.zeros((6, 6))
    T = 32
    for ctx in contexts:
        for j in range(6):
            lo, hi = RANGES[j]
            outs = []
            for v in np.linspace(lo, hi, n_pts):
                c = torch.full((1, T, 6), float(ctx) if j != 0 else 0.5)
                c[0, :, j] = float(v)
                c[..., 0] = c[..., 0].clamp(RANGES[0][0], RANGES[0][1])
                with torch.no_grad():
                    p = model(c, style=style)["refined_dsp"][:, T // 2]
                outs.append([float(p[0, k]) for k in range(6)])
            outs = np.asarray(outs)
            for i in range(6):
                if i == j:
                    continue
                drift = np.abs(outs[:, i] - outs[0, i]).max()
                if i == 0:
                    cents = 1200 * np.log2((outs[:, 0] + 1e-9) / (outs[0, 0] + 1e-9))
                    f0_cents[j] = max(f0_cents[j], float(np.abs(cents).max()))
                else:
                    rel[i, j] = max(rel[i, j],
                                    float(drift / (RANGES[i][1] - RANGES[i][0])))
    return f0_cents, rel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", type=str,
                    default=os.path.join(BASE, "checkpoints", "bio_latent_final.pth"))
    args = ap.parse_args()
    model, ck = load_model(args.ckpt)
    print(f"[verify] loaded {args.ckpt} (trained {ck['args']['steps']} steps)")
    # Fixed conditioning everywhere: random style/speaker re-draws would
    # pollute every delta measurement.
    STY = torch.zeros(64, dtype=torch.long)
    SPK = torch.ones(64, dtype=torch.long)

    torch.manual_seed(0)
    c_val, meta = data.trajectory_batch(32, T=100, seed=123)

    # ---------------- A. temporal coherence ----------------
    with torch.no_grad():
        out = model(c_val, style=STY[:32], speaker=SPK[:32])
    ref = out["refined_dsp"]
    xn = ref / SCALE.view(1, 1, -1)
    vel = (xn[:, 1:] - xn[:, :-1]).abs()
    acc = (xn[:, 2:] - 2 * xn[:, 1:-1] + xn[:, :-2]).abs()
    max_acc = float(acc.max())
    discont = float((vel > 0.2).float().mean())
    check("A", "max normalized acceleration < 0.5 (smooth trajectories)",
          max_acc < 0.5, f"max|acc|={max_acc:.3f}")
    check("A", "discontinuity rate ~ 0 (|vel|>0.2 frames < 1%)",
          discont < 0.01, f"rate={discont * 100:.3f}%")

    # ---------------- B. biological plausibility ----------------
    T = 32
    def sweep(dim, n=21):
        lo, hi = RANGES[dim]
        vals = np.linspace(lo, hi, n)
        rows = {"bio": [], "aco": []}
        for v in vals:
            c = torch.full((1, T, 6), 0.5)
            c[0, :, dim] = float(v)
            c[0, :, 0] = 440.0
            with torch.no_grad():
                o = model(c, style=STY[:1], speaker=SPK[:1])
            rows["bio"].append(o["bio_aux"][0, -1].numpy())
            rows["aco"].append(o["acoustic_pred"][0, -1].numpy())
        return vals, {k: np.asarray(v) for k, v in rows.items()}

    _, r = sweep(1)     # tension
    cq = r["bio"][:, 0]
    r_tn_cq = float(np.corrcoef(np.linspace(0, 1, 21), cq)[0, 1])
    check("B", "tension -> closure quotient coupling (r > 0.5)",
          r_tn_cq > 0.5, f"r={r_tn_cq:.3f}")

    _, r = sweep(2)     # airflow
    turb = r["bio"][:, 2]
    r_af_turb = float(np.corrcoef(np.linspace(0, 1, 21), turb)[0, 1])
    # M5.5.11: sign-invariant — the AVID corpus itself has airflow~turbulence
    # r = -0.59 (louder = more pressed = less turbulent leakage); the LATENT
    # polarity is anchored by L_sign to the EGG target, but the sweep sign
    # legitimately follows the corpus direction.
    check("B", "airflow -> turbulence coupling (|r| > 0.5, sign follows corpus)",
          abs(r_af_turb) > 0.5, f"r={r_af_turb:.3f} (corpus r=-0.59)")

    _, r = sweep(3)     # larynx
    tilt = r["aco"][:, 0]
    span = float(np.abs(tilt - tilt[0]).max())
    check("B", "larynx -> spectral tilt responds (span > 0.2 sigma)",
          span > 0.2, f"span={span:.3f}")

    # ---------------- C. expressive diversity ----------------
    # M5.5.11: style slots = GMM pseudo-style cluster embeddings (K=8,
    # speaker-normalized clustering) — no longer speaker-derived ids.
    c_fix = torch.full((1, T, 6), 0.5)
    c_fix[0, :, 0] = 440.0
    styles = torch.arange(model.n_styles)
    with torch.no_grad():
        outs = [model(c_fix, style=s.view(1), speaker=SPK[:1])
                for s in styles]
    bio_all = torch.stack([o["bio_aux"][0, -1] for o in outs])       # [K,4]
    aco_all = torch.stack([o["acoustic_pred"][0, -1] for o in outs]) # [K,5]
    f0_all = torch.stack([o["refined_dsp"][0, -1, 0] for o in outs]) # [K]
    f0_span_cents = float((1200 * (f0_all.max() / f0_all.min()).log2()).abs())
    bio_pair = float(torch.pdist(bio_all).mean())
    aco_pair = float(torch.pdist(aco_all).mean())
    # doc target (Solutions §9): pseudo-style bio distance > 0.02; the
    # corpus-calibrated between-speaker gate is reported as context.
    calib = None
    mcp = os.path.join(BASE, "data_pipeline", "measured_corpus.npz")
    if os.path.exists(mcp):
        mc = np.load(mcp, allow_pickle=True)
        mbio, mspk = mc["bio"], mc["speaker"].astype(int)
        means = np.stack([mbio[mspk == s].mean(axis=(0, 1))
                          for s in np.unique(mspk)])
        pw = np.linalg.norm(means[:, None] - means[None], axis=-1)
        calib = round(0.5 * float(pw[~np.eye(len(means), dtype=bool)].min()), 4)
    check("C", "pseudo-styles produce distinct bio states (dist > 0.02)",
          bio_pair > 0.02,
          f"{bio_pair:.4f} | calibrated between-speaker gate {calib}")
    check("C", "pseudo-styles produce distinct acoustic outcomes (dist > 0.1)",
          aco_pair > 0.1, f"{aco_pair:.4f}")
    check("C", "pitch held ~constant across styles (< 50 cents)",
          f0_span_cents < 50.0, f"{f0_span_cents:.1f} cents")
    # cluster speaker-independence (doc §9 'cluster purity against speaker'):
    # NMI(cluster, speaker) must not exceed the permutation chance p95
    scp = os.path.join(BASE, "data_pipeline", "style_clusters.npz")
    if os.path.exists(scp):
        sc = np.load(scp, allow_pickle=True)
        nmi = float(sc["nmi"])
        p95 = float(sc["nmi_chance_p95"])
        check("C", "pseudo-style clusters speaker-independent "
                   "(NMI <= chance p95)", nmi <= p95,
              f"NMI={nmi:.3f} vs chance p95={p95:.3f}")

    # ---------------- D. latent intervention (direction-based do) --------
    # Operator: the latent change induced by do(control +20%) at the control
    # level, masked to one Z group, added to z. Uniform x-scaling is NOT a
    # semantic intervention (in-group sign conventions are arbitrary).
    def latent_do(group, src_dim, frac=0.2):
        c_ref = c_val[:8].clone()
        c_do = c_ref.clone()
        lo, hi = RANGES[src_dim]
        c_do[..., src_dim] = (c_do[..., src_dim]
                              + frac * (hi - lo)).clamp(lo, hi)
        kw = dict(style=STY[:8], speaker=SPK[:8])
        dmu = (model(c_do, **kw)["mu"] - model(c_ref, **kw)["mu"]).mean(
            0, keepdim=True)
        mask = torch.zeros(32)
        mask[group * 8:(group + 1) * 8] = 1.0
        return base["z"] + dmu * mask

    with torch.no_grad():
        base = model(c_val[:8], style=STY[:8], speaker=SPK[:8])
    TESTS = [  # (group, control source, name)
        (0, 1, "Z_glottal    do(Tension+20%)"),
        (1, 2, "Z_airflow    do(Airflow+20%)"),
        (2, 3, "Z_resonance  do(Larynx+20%)"),
        (3, 4, "Z_expression do(Omega+20%)"),
    ]
    outs = {}
    for group, src, name in TESTS:
        with torch.no_grad():
            z_i = latent_do(group, src)
            outs[name] = model(c_val[:8], z_override=z_i,
                               style=STY[:8], speaker=SPK[:8])
    for name, o in outs.items():
        d = ((o["bio_aux"] - base["bio_aux"]).mean(dim=(0, 1)),
             (o["acoustic_pred"] - base["acoustic_pred"]).mean(dim=(0, 1)))
        outs[name] = d

    with torch.no_grad():
        o_g = model(c_val[:8], z_override=latent_do(0, 1),
                    style=STY[:8], speaker=SPK[:8])
    d_f0_cents = float((1200 * ((o_g["refined_dsp"][..., 0] + 1e-9)
                                / (base["refined_dsp"][..., 0] + 1e-9))
                        .log2()).abs().max())
    d_bio = (o_g["bio_aux"] - base["bio_aux"]).mean(dim=(0, 1))
    d_aco = (o_g["acoustic_pred"] - base["acoustic_pred"]).mean(dim=(0, 1))
    outs["Z_glottal    do(Tension+20%)"] = (d_bio, d_aco)
    check("D", "Test1 Z_glottal do(+20%): closure increases (data r=+0.95)",
          float(d_bio[0]) > 0.01, f"dcq={float(d_bio[0]):.4f}")
    check("D", "Test1 Z_glottal do(+20%): turbulence does NOT increase",
          float(d_bio[2]) <= 1e-6, f"dturb={float(d_bio[2]):.4f}")
    # corpus tension~h1h2 r=-0.004: no data-supported direction — informational
    check("D", "Test1 Z_glottal do(+20%): H1-H2 response (info)",
          False, f"dH1H2={float(d_aco[1]):.4f}", gated=False)
    check("D", "no pitch collapse (|d f0| < 50 cents)", d_f0_cents < 50.0,
          f"{d_f0_cents:.1f} cents")

    db_a, da_a = outs["Z_airflow    do(Airflow+20%)"]
    # corpus airflow~turbulence r=-0.59: do(Airflow+20%) must DECREASE
    # turbulence through Z_airflow; magnitude floor 0.005 rejects the
    # noise-level mediation that passed the old sign-only gate (1e-4).
    check("D", "Test2 Z_airflow do(+20%): turbulence moves, data-consistent "
               "decrease (corpus r=-0.59)",
          float(db_a[2]) < -0.005, f"dturb={float(db_a[2]):.4f}")
    # corpus airflow~h1h2 r=+0.017: no data-supported direction — informational
    check("D", "Test2 Z_airflow do(+20%): aspiration (H1-H2) response (info)",
          False, f"dH1H2={float(da_a[1]):.4f}", gated=False)
    check("D", "Test2 Z_airflow do(+20%): closure unaffected (structural)",
          float(db_a[0]) < 1e-5, f"dcq={float(db_a[0]):.5f}")

    db_r, da_r = outs["Z_resonance  do(Larynx+20%)"]
    check("D", "Test3 Z_resonance do(+20%): tract posture ↑",
          float(db_r[3]) > 0, f"dposture={float(db_r[3]):.4f}")
    check("D", "Test3 Z_resonance do(+20%): spectral tilt changes",
          abs(float(da_r[0])) > 1e-3, f"dtilt={float(da_r[0]):.4f}")
    check("D", "Test3 Z_resonance do(+20%): closure unaffected (structural)",
          float(db_r[0]) < 1e-5, f"dcq={float(db_r[0]):.5f}")

    # group independence via the same directional operator: do(Z_g) must
    # move g's OWN dims more than the OTHER group's own dims (enforced pairs
    # only; common-cause pairs excluded by design)
    OWN = {0: [("bio", 0), ("bio", 1)], 1: [("bio", 2)], 2: [("bio", 3)],
           3: [("aco", 3), ("aco", 4)]}
    # jitter/shimmer are SHARED glottal+expression dims (MASK_HEAD_C), so
    # expression has no exclusive dim: pairs involving g3 are informational.
    EXCL = {0: True, 1: True, 2: True, 3: False}
    own_ok, det = True, []
    for (g, h) in model.group_predictors.pairs:
        if g not in OWN or h not in OWN:
            continue
        dg = outs[[n for gr, _, n in TESTS if gr == g][0]]
        part = {"bio": 0, "aco": 1}
        own = float(sum(abs(dg[part[k]][i]) for k, i in OWN[g])) / len(OWN[g])
        cross = float(sum(abs(dg[part[k]][i]) for k, i in OWN[h])) / len(OWN[h])
        gate = EXCL[g] and EXCL[h]
        det.append(f"g{g}->g{h}: own={own:.4f} cross={cross:.4f}"
                   + ("" if gate else " [info]"))
        if gate and own <= cross:
            own_ok = False
    check("D", "group independence (directional own-effect dominates cross)",
          own_ok, "; ".join(det))

    # ---------------- E. latent interpolation ----------------
    with torch.no_grad():
        zA = model(c_val[:1], style=STY[:1], speaker=SPK[:1])["mu"][:, -1]
        zB = model(c_val[1:2], style=STY[:1], speaker=SPK[:1])["mu"][:, -1]
        c1 = c_val[:1]
        steps = 10
        vals = []
        for s in range(steps + 1):
            a = s / steps
            zt = (1 - a) * zA + a * zB
            o = model(c1, z_override=zt.expand(1, c1.shape[1], -1),
                      style=STY[:1], speaker=SPK[:1])
            vals.append(torch.cat([o["refined_dsp"][0, -1] / SCALE,
                                   o["bio_aux"][0, -1]]))
        V = torch.stack(vals)                      # [steps+1, 10]
        max_d2 = float((V[2:] - 2 * V[1:-1] + V[:-2]).abs().max())
    check("E", "interpolation smooth (no output jumps > 0.15/step)",
          max_d2 < 0.15, f"max|d2|={max_d2:.4f}")

    # ---------------- G. adversarial decoupling (permutation baseline) ----
    # R2 of a cond-aware predictor overstates leakage: both latents are
    # temporally smooth, so part of the predictability comes from shared
    # trajectory STRUCTURE, not cross-group information. Correction: train
    # two fresh probes per pair on held-out data —
    #   probe_real: (Z_g, cond) -> Z_h with TRUE pairing
    #   probe_perm: same, but training targets paired with SHUFFLED samples
    #               (marginals/structure/cond preserved, pairing broken)
    # delta R2 = R2_real - R2_perm  is the pairing-specific information,
    # i.e. the actual cross-group leakage. Gate on delta.
    def probe_delta_r2(mu_all, cond_all, g, h, hidden=32, steps=400,
                       seed=0, train_n=24):
        torch.manual_seed(seed)
        Zg = mu_all[:, :, g * 8:(g + 1) * 8]
        Zh = mu_all[:, :, h * 8:(h + 1) * 8]
        B = Zg.shape[0]

        cdim = cond_all.shape[-1]

        def make_probe():
            torch.manual_seed(seed)
            return torch.nn.Sequential(torch.nn.Linear(8 + cdim, hidden),
                                       torch.nn.GELU(),
                                       torch.nn.Linear(hidden, 8))

        def r2_of(probe, zg, zh, cnd):
            with torch.no_grad():
                pred = probe(torch.cat([zg.reshape(-1, 8),
                                        cnd.reshape(-1, cdim)], -1))
                tgt = zh.reshape(-1, 8)
                return float(1 - ((tgt - pred) ** 2).sum()
                             / (((tgt - tgt.mean()) ** 2).sum() + 1e-8))

        perm = torch.randperm(B, generator=torch.Generator().manual_seed(seed + 1))
        tr, te = perm[:train_n], perm[train_n:]
        r_real, r_perm = None, None
        for k in range(2):   # 0: real pairing, 1: permuted pairing
            probe = make_probe()
            optp = torch.optim.Adam(probe.parameters(), lr=2e-3)
            for _ in range(steps):
                src = Zg[tr]
                tgt = Zh[tr] if k == 0 else Zh[tr[torch.randperm(
                    train_n, generator=torch.Generator().manual_seed(seed + k))]]
                x = torch.cat([src.reshape(-1, 8),
                               cond_all[tr].reshape(-1, cdim)], -1)
                loss = ((probe(x) - tgt.reshape(-1, 8)) ** 2).mean()
                optp.zero_grad(); loss.backward(); optp.step()
            with torch.no_grad():
                pred = probe(torch.cat([Zg[te].reshape(-1, 8),
                                        cond_all[te].reshape(-1, cdim)], -1))
                tgt = Zh[te].reshape(-1, 8)
                r2v = float(1 - ((tgt - pred) ** 2).sum()
                            / (((tgt - tgt.mean()) ** 2).sum() + 1e-8))
            if k == 0:
                r_real = r2v
            else:
                r_perm = r2v
        return r_real, r_perm

    with torch.no_grad():
        o_all = model(c_val, style=STY[:32], speaker=SPK[:32])
        mu_all = o_all["mu"]
        cond_all = o_all["cond"].unsqueeze(1).expand(
            mu_all.shape[0], mu_all.shape[1], -1)
    pairs = model.group_predictors.pairs
    deltas, raws = [], []
    for (g, h) in pairs:
        r_real, r_perm = probe_delta_r2(mu_all, cond_all, g, h)
        deltas.append(r_real - r_perm)
        raws.append(r_real)
    deltas = np.asarray(deltas)
    raws = np.asarray(raws)
    worst = int(deltas.argmax())
    check("G", "adversarial decoupling: mean leakage delta-R2 < 0.05",
          float(deltas.mean()) < 0.05, f"mean={float(deltas.mean()):.4f}")
    check("G", "adversarial decoupling: max leakage delta-R2 < 0.15",
          float(deltas.max()) < 0.15,
          f"max={float(deltas.max()):.4f} at g{pairs[worst][0]}->g{pairs[worst][1]}"
          f" (raw R2 {float(raws[worst]):.3f}, perm-floor "
          f"{float(raws[worst] - deltas[worst]):.3f})")

    # ---------------- F. Head A cross-talk regression (M3.2 gate) ----------
    f0_cents, rel = head_a_cross_talk(model, style=torch.zeros(1, dtype=torch.long))
    worst_forbidden = max(f0_cents[j] for j in FORBIDDEN_TO_F0)
    check("F", "M3.2 regression: forbidden ->f0 < 5 cents (Head A refined)",
          worst_forbidden < 5.0,
          f"af={f0_cents[2]:.2f} lr={f0_cents[3]:.2f} "
          f"om={f0_cents[4]:.2f} at={f0_cents[5]:.2f} cents")

    payload = {"checkpoint": args.ckpt, "results": RESULTS, "info": INFO,
               "head_a_cross_talk_f0_cents": f0_cents.tolist(),
               "head_a_cross_talk_rel": rel.tolist(),
               "cross_group_leakage_delta_r2": deltas.tolist(),
               "cross_group_raw_r2": raws.tolist(),
               "cross_group_pairs": pairs}
    tmp = os.path.join(BASE, "bio_latent_verify.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1)
    os.replace(tmp, os.path.join(BASE, "bio_latent_verify.json"))
    n_pass = sum(1 for r in RESULTS if r["pass"])
    print("=" * 60)
    print(f"VERIFY: {n_pass}/{len(RESULTS)} passed "
          f"(+{len(INFO)} informational)")
    return 0 if n_pass == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
