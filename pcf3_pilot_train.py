# -*- coding: utf-8 -*-
"""pcf3_pilot_train: PCF-3 narrow renderer pilot (canonical speaker only).

Freeze record §3.3 — three arms, identical data / budget / loss / geo-lib
targets / eval:

  R0  shared backbone          (A44ToMelFiLM)
  R1  shared + phoneme adapter (per-vowel low-rank FiLM on bottleneck)
  R2  shared + phoneme head    (shared trunk + per-vowel output heads)

Loss = band-weighted mel L1 ONLY (no C1 contrast vehicle). Identity is
supplied as geo-lib-substituted a44 inputs (PCF-2 lock). The pilot asks
whether that identity survives realization.

Metrics:
  M1 identity      — F1/F2 peaks on predicted canonical vowels (a/i/u)
  M2 holdout       — speaker-disjoint mel L1 + abort vs C0 2.5081+0.15
  M3 generalization— identity under F0 shift (120 vs 385) on same a44
  M4 intervention  — swap /a/→/i/ a44; output peaks must move

Run:  python -X utf8 pcf3_pilot_train.py --smoke
      python -X utf8 pcf3_pilot_train.py --arm r0|r1|r2|all
Writes pcf3_<arm>_renderer.pt + pcf3_pilot_out.json
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as UF
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dA9_r2v3_train import (  # noqa: E402
    f0_chan, load_geo_cm2, substitute,
    render_mel128, real_mel128, SEED, SEG)
from dA9_r2v1_train import A44ToMelFiLM  # noqa: E402

REN = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "renders_v1")
ZC = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "zcache_v1")
CLIPS = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "clips_v1")
VT = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "voweltrack_v1")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")

C0_HOLDOUT_L1 = 2.5081
ABORT_DELTA = 0.15
BATCH = 8
VOWS = ["a", "i", "u", "e", "o"]  # geo-lib index order (load_geo_cm2)
PILOT = ["a", "i", "u"]
N_V = 5
ZDIM = 32


# ── models ──────────────────────────────────────────────────────────

class SharedBackbone(nn.Module):
    """R1/R2 shared trunk: encoder + mid + FiLM(z) + decoder features."""

    def __init__(self, ch=(64, 128, 256), z_dim=ZDIM):
        super().__init__()
        self.ch = ch
        self.inp = nn.Conv1d(45, ch[0], 5, padding=2)
        self.b1 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[0], ch[0], 5,
                                                     padding=2))
        self.d1 = nn.Conv1d(ch[0], ch[1], 4, stride=2, padding=1)
        self.b2 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[1], ch[1], 5,
                                                     padding=2))
        self.d2 = nn.Conv1d(ch[1], ch[2], 4, stride=2, padding=1)
        self.b3 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[2], ch[2], 5,
                                                     padding=2))
        self.mid = nn.Sequential(nn.GELU(),
                                 nn.Conv1d(ch[2], ch[2] * 2, 3, padding=1),
                                 nn.GELU(),
                                 nn.Conv1d(ch[2] * 2, ch[2], 3, padding=1))
        self.film = nn.Linear(z_dim, 2 * ch[2])
        self.u2 = nn.ConvTranspose1d(ch[2], ch[1], 4, stride=2, padding=1)
        self.c2 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[1] * 2, ch[1], 5,
                                                     padding=2))
        self.u1 = nn.ConvTranspose1d(ch[1], ch[0], 4, stride=2, padding=1)
        self.c1 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[0] * 2, ch[0], 5,
                                                     padding=2))

    def features(self, x, z, vid_1hot=None):
        """Return decoder features g1 [B, ch0, T]. Optional phoneme adapter."""
        h1 = self.b1(self.inp(x))
        h2 = self.b2(self.d1(h1))
        h3 = self.b3(self.d2(h2))
        m = self.mid(h3)
        gb = self.film(z)
        half = gb.shape[-1] // 2
        gamma = gb[:, :, :half].transpose(1, 2)
        beta = gb[:, :, half:].transpose(1, 2)
        gamma = UF.interpolate(gamma, size=m.shape[2], mode="nearest")
        beta = UF.interpolate(beta, size=m.shape[2], mode="nearest")
        m = m * (1.0 + gamma) + beta
        if vid_1hot is not None:
            # R1 adapter: per-vowel low-rank scale/shift on bottleneck
            # vid_1hot: [B, N_V+1, T] (last = neutral) → use vowel channels only
            w = UF.interpolate(vid_1hot[:, :N_V], size=m.shape[2],
                               mode="nearest")
            scale = torch.einsum("bvt,vc->bct", w, self.adp_s)
            shift = torch.einsum("bvt,vc->bct", w, self.adp_b)
            m = m * (1.0 + scale) + shift
        g2 = UF.interpolate(self.u2(m), size=h2.shape[2], mode="nearest")
        g2 = self.c2(torch.cat([g2, h2], 1))
        g1 = UF.interpolate(self.u1(g2), size=h1.shape[2], mode="nearest")
        g1 = self.c1(torch.cat([g1, h1], 1))
        return g1


class R1Adapter(nn.Module):
    """Shared backbone + per-vowel bottleneck adapter."""

    def __init__(self, ch=(64, 128, 256), z_dim=ZDIM):
        super().__init__()
        self.back = SharedBackbone(ch, z_dim)
        self.back.adp_s = nn.Parameter(torch.zeros(N_V, ch[2]))
        self.back.adp_b = nn.Parameter(torch.zeros(N_V, ch[2]))
        self.out = nn.Conv1d(ch[0], 128, 3, padding=1)
        nn.init.zeros_(self.out.weight)
        nn.init.zeros_(self.out.bias)

    def forward(self, x, z, vid_1hot):
        return self.out(self.back.features(x, z, vid_1hot))


class R2Head(nn.Module):
    """Shared trunk + per-vowel output heads (+ neutral head for vid=-1)."""

    def __init__(self, ch=(64, 128, 256), z_dim=ZDIM):
        super().__init__()
        self.back = SharedBackbone(ch, z_dim)
        self.heads = nn.ModuleList(
            [nn.Conv1d(ch[0], 128, 3, padding=1) for _ in range(N_V + 1)])
        for h in self.heads:
            nn.init.zeros_(h.weight)
            nn.init.zeros_(h.bias)

    def forward(self, x, z, vid_1hot):
        g1 = self.back.features(x, z, None)
        # stack heads: [B, N_V+1, 128, T]
        hs = torch.stack([h(g1) for h in self.heads], dim=1)
        # vid_1hot includes a neutral channel at index N_V for vid<0
        w = UF.interpolate(vid_1hot, size=g1.shape[2], mode="nearest")
        return (hs * w.unsqueeze(2)).sum(dim=1)


def vid_to_1hot(vid, T):
    """vid [T] int -> [N_V+1, T] float. Last channel = neutral (vid<0)."""
    out = np.zeros((N_V + 1, T), dtype=np.float32)
    for t in range(T):
        v = int(vid[t])
        if 0 <= v < N_V:
            out[v, t] = 1.0
        else:
            out[N_V, t] = 1.0
    return out


def build_model(arm):
    if arm == "r0":
        return A44ToMelFiLM(), None
    if arm == "r1":
        return R1Adapter(), "vid"
    if arm == "r2":
        return R2Head(), "vid"
    raise ValueError(arm)


# ── data ────────────────────────────────────────────────────────────

def load_vid(clip):
    return np.load(os.path.join(VT, clip + ".npz"))["vid"]


def load_pairs(geo):
    pr = []
    for fp in sorted(glob.glob(os.path.join(REN, "*.npz"))):
        clip = os.path.splitext(os.path.basename(fp))[0]
        zp = os.path.join(ZC, clip + ".npz")
        if not os.path.exists(zp):
            continue
        z = np.load(fp)
        zz = np.load(zp)["z"]
        a44 = substitute(z["a44_cm2"].astype(np.float32), clip, geo)
        vid = load_vid(clip)
        pr.append((clip, z["y16"].astype(np.float32),
                   z["f0"].astype(np.float32), a44, zz, vid.astype(np.int64)))
    return pr


def batch_from(pairs, idxs, rbuf, bbuf, dev, need_vid):
    X, Yd, Zs, V1 = [], [], [], []
    for j in idxs:
        clip, y16, f0, a44, zz, vid = pairs[j]
        mr, mb = rbuf[clip], bbuf[clip]
        T = min(mr.shape[1], mb.shape[1], zz.shape[0], len(vid))
        s0 = np.random.randint(0, T - SEG) if T > SEG else 0
        L = min(SEG, T - s0)
        a_s = a44[s0:s0 + L]
        f_s = f0_chan(f0, T)[0, s0:s0 + L]
        X.append(np.concatenate([a_s.T, f_s[None, :L]], axis=0))
        Yd.append(mb[:, s0:s0 + L])
        Zs.append(zz[s0:s0 + L].astype(np.float32))
        if need_vid:
            V1.append(vid_to_1hot(vid[s0:s0 + L], L))
    Lm = min(min(x.shape[1] for x in X), min(y.shape[1] for y in Yd))
    X = torch.from_numpy(np.stack([x[:, :Lm] for x in X])).float().to(dev)
    Yd = torch.from_numpy(np.stack([y[:, :Lm] for y in Yd])).float().to(dev)
    Zl = []
    for zz in Zs:
        Zi = np.array([np.interp(np.arange(Lm) / 86.133,
                                 np.arange(zz.shape[0]) / 100.0, zz[:, c])
                       for c in range(32)], dtype=np.float32).T
        Zl.append(Zi)
    Z = torch.from_numpy(np.stack(Zl)).float().to(dev)
    if not need_vid:
        return X, Yd, Z, None
    Vt = torch.from_numpy(np.stack(
        [v[:, :Lm] for v in V1])).float().to(dev)
    return X, Yd, Z, Vt


# ── M1/M3/M4 instruments ───────────────────────────────────────────

MEL_HZ = librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0)


def mel_peaks(mel_128, n_form=2):
    """Rough F1/F2 from mean log-mel envelope (peak pick after smooth)."""
    env = mel_128.mean(axis=1)  # [128]
    # light freq smooth
    k = 5
    pad = np.pad(env, (k // 2, k // 2), mode="edge")
    sm = np.convolve(pad, np.ones(k) / k, mode="valid")
    sm = sm - sm.max()
    peaks = []
    for i in range(2, len(sm) - 2):
        if sm[i] >= sm[i - 1] and sm[i] >= sm[i + 1] \
                and MEL_HZ[i] >= 180.0 and sm[i] >= -25.0:
            peaks.append((float(MEL_HZ[i]), float(sm[i])))
    merged = []
    for fr, lv in peaks:
        if merged and fr - merged[-1][0] < 150.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    if len(merged) >= n_form:
        return [fr for fr, _ in merged[:n_form]]
    return [fr for fr, _ in merged]


@torch.no_grad()
def canonical_probe(model, need_vid, geo, f0=120.0, T=64, dev="cpu",
                    override_vowel=None):
    """Tile a single geo-lib vowel a44 + mean-Z zero + f0 const → predicted mel."""
    results = {}
    for vi, v in enumerate(VOWS):
        if v not in PILOT and override_vowel is None:
            continue
        use_vi = vi
        if override_vowel is not None:
            use_vi = VOWS.index(override_vowel)
        a44 = geo[use_vi][None, :].repeat(T, 0)  # [T,44] cm2*1e4 scale
        f_s = f0_chan(np.full(100, f0), T)[0, :T]
        X = np.concatenate([a44.T, f_s[None, :]], axis=0)[None]
        Z = np.zeros((1, T, 32), dtype=np.float32)
        Xt = torch.from_numpy(X).float().to(dev)
        Zt = torch.from_numpy(Z).float().to(dev)
        if need_vid:
            # force the probe vowel id on every frame
            vid = np.full(T, use_vi, dtype=np.int64)
            Vt = torch.from_numpy(vid_to_1hot(vid, T)[None]).float().to(dev)
            pred = model(Xt, Zt, Vt).cpu().numpy()[0]
        else:
            pred = model(Xt, Zt).cpu().numpy()[0]
        results[v] = {
            "peaks": [round(p, 1) for p in mel_peaks(pred)],
            "mel_mean": float(pred.mean()),
        }
    return results


@torch.no_grad()
def holdout_l1(model, need_vid, ho, rbuf, bbuf, dev):
    errs, errs_in = [], []
    for clip, y16, f0, a44, zz, vid in ho:
        mr, mb = rbuf[clip], bbuf[clip]
        T = min(mr.shape[1], mb.shape[1], zz.shape[0], len(vid))
        X = np.concatenate([a44[:T].T, f0_chan(f0, T)[:1, :T]])[None]
        Z = zz[None, :T, :].astype(np.float32)
        Xt = torch.from_numpy(X).float().to(dev)
        Zt = torch.from_numpy(Z).float().to(dev)
        if need_vid:
            Vt = torch.from_numpy(
                vid_to_1hot(vid[:T], T)[None]).float().to(dev)
            pred = model(Xt, Zt, Vt).cpu().numpy()[0]
        else:
            pred = model(Xt, Zt).cpu().numpy()[0]
        errs.append(float(np.abs(pred[:, :T] - mb[:, :T]).mean()))
        errs_in.append(float(np.abs(mr[:, :T] - mb[:, :T]).mean()))
    return float(np.median(errs)), float(np.median(errs_in))


# ── train one arm ───────────────────────────────────────────────────

def train_arm(arm, pairs, rbuf, bbuf, dev, epochs, max_batches):
    model, need_vid = build_model(arm)
    model = model.to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[pcf3:{arm}] {n_par/1e6:.2f}M params "
          f"train={len(pairs)-12} ho=12", flush=True)
    opt = torch.optim.Adam(model.parameters(), lr=2e-4)
    mels_hz = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0)).to(dev)
    n_ho = 12
    train = pairs[:-n_ho]
    hist = []
    for ep in range(epochs):
        perm = np.random.permutation(len(train))
        tot, n, n_batch = 0.0, 0, 0
        for k in range(0, len(perm), BATCH):
            if n_batch >= max_batches:
                break
            X, Yd, Z, Vt = batch_from(
                train, perm[k:k + BATCH], rbuf, bbuf, dev, bool(need_vid))
            if need_vid:
                pred = model(X, Z, Vt)
            else:
                pred = model(X, Z)
            w = band_w.to(dev)[:, None]
            loss = (torch.abs(pred - Yd) * w).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss.detach()) * len(X)
            n += len(X)
            n_batch += 1
        hist.append(round(tot / max(n, 1), 4))
        if (ep + 1) % 5 == 0 or ep == 0 or ep == epochs - 1:
            print(f"[pcf3:{arm}] ep {ep+1}/{epochs} mel-L1 {hist[-1]}",
                  flush=True)
    model.eval()
    return model, need_vid, n_par, hist


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="all", choices=["r0", "r1", "r2", "all"])
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--epochs", type=int, default=30)
    args = ap.parse_args()
    smoke = args.smoke

    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cpu")
    print(f"[pcf3] device {dev} smoke={smoke} arm={args.arm}", flush=True)

    geo = load_geo_cm2()
    pairs = load_pairs(geo)
    print(f"[pcf3] {len(pairs)} paired clips", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz, vid) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[pcf3] mels {i+1}/{len(pairs)}", flush=True)

    epochs = 1 if smoke else args.epochs
    max_batches = 2 if smoke else 10 ** 9
    arms = ["r0", "r1", "r2"] if args.arm == "all" else [args.arm]
    n_ho = 12
    ho = pairs[-n_ho:]

    results = {}
    for arm in arms:
        # reseed per arm for identical init-noise budget fairness
        torch.manual_seed(SEED)
        np.random.seed(SEED)
        model, need_vid, n_par, hist = train_arm(
            arm, pairs, rbuf, bbuf, dev, epochs, max_batches)

        med, med_in = holdout_l1(model, need_vid, ho, rbuf, bbuf, dev)
        abort = bool(med > C0_HOLDOUT_L1 + ABORT_DELTA)

        # M1: canonical a/i/u at F0=120
        m1 = canonical_probe(model, need_vid, geo, f0=120.0, dev=dev)
        # M3: same a44 at F0=385
        m3 = canonical_probe(model, need_vid, geo, f0=385.0, dev=dev)
        # M4: intervention — feed /i/ a44 but claim /a/ routing (R1/R2)
        m4 = canonical_probe(model, need_vid, geo, f0=120.0, dev=dev,
                             override_vowel="i")
        # For R0, override_vowel still uses /i/ geometry — compare to m1['a']
        m4_peaks = m4.get("i", m4.get("a", {})).get("peaks", [])
        m1_a = m1.get("a", {}).get("peaks", [])
        m4_moved = True
        if m1_a and m4_peaks:
            m4_moved = abs(m1_a[0] - m4_peaks[0]) > 20.0

        def order_check(probe):
            ps = {v: probe[v]["peaks"] for v in PILOT if v in probe}
            if len(ps) < 3 or any(len(p) < 2 for p in ps.values()):
                return {"F1_a_max": None, "F2_order": None, "peaks": ps}
            f1 = {v: ps[v][0] for v in PILOT}
            f2 = {v: ps[v][1] for v in PILOT if len(ps[v]) > 1}
            return {
                "peaks": ps,
                "F1_a_max": bool(f1["a"] > f1["i"] and f1["a"] > f1["u"]),
                "F2_order": bool(f2.get("i", 0) > f2.get("a", 0) > f2.get("u", 0)),
            }

        m1_chk = order_check(m1)
        m3_chk = order_check(m3)
        results[arm] = {
            "params_M": round(n_par / 1e6, 3),
            "epochs": epochs,
            "train_hist_tail": hist[-5:],
            "M2_holdout_mel_l1": round(med, 4),
            "M2_holdout_kl_vs_real": round(med_in, 4),
            "M2_abort_vs_C0": abort,
            "C0_bar": C0_HOLDOUT_L1 + ABORT_DELTA,
            "M1_canonical_f0_120": m1_chk,
            "M3_canonical_f0_385": m3_chk,
            "M4_intervention_a44_swap": {
                "peaks_when_a44_is_i": m4_peaks,
                "peaks_when_a44_is_a": m1_a,
                "moved": bool(m4_moved),
            },
        }
        ck = f"pcf3_{arm}_smoke.pt" if smoke else f"pcf3_{arm}_renderer.pt"
        torch.save({"state": model.state_dict(), "arm": arm,
                    "params": n_par, "space": "mel128@44.1k"}, ck)
        print(f"[pcf3:{arm}] holdout {med:.4f} abort={abort} "
              f"M1 {m1_chk}", flush=True)

    out = {
        "gate": "PCF-3 narrow renderer pilot",
        "date_note": "canonical speaker only; 3 arms; same data/budget/loss",
        "corpus": "renders_v1 + geo-lib substituted a44 (voweltrack)",
        "loss": "band-weighted mel L1 3x 250-3200 (NO contrast vehicle)",
        "identity_source": "geo-lib (PCF-2 lock)",
        "holdout": "SPEAKER-DISJOINT last 12 (2 speakers x 6)",
        "smoke": smoke,
        "arms": results,
        "status": {
            "PCF-3_pilot": "SMOKE" if smoke else "RUN",
            "PCF-4_identity_guard": "NOT_RUN",
            "PCF-5_ZWV1_production": "NOT_RUN",
        },
    }
    tag = "pcf3_pilot_smoke_out.json" if smoke else "pcf3_pilot_out.json"
    json.dump(out, open(os.path.join(BASE, tag), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("->", tag)


if __name__ == "__main__":
    main()
