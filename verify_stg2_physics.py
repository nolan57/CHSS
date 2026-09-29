# -*- coding: utf-8 -*-
"""verify_stg2_physics: LOCAL L3 + independent-FDTD re-verification of the
trained Stage-2 core's HELD-OUT predictions (B-b-04 Q3 dual adjudication —
the final physics gate for Stage-2 close).

Material: the stratified 10-speaker D5 holdout (stg2_d5_holdout.json),
trained core stg2_core.pt (mean-trained-embedding protocol, as in
gate_stg2_holdout.py). Sampling (pre-registered, seed 20260930): per
holdout singer up to 3 utterances (deterministic stride), per utterance
up to 4 frames with q_g >= 0.3 (real-geometry frames), evenly spaced.

Per sampled frame, three geometries through the SAME validated chain
(19-node -> GeometryAdapter -> 44-seg):
  pred  = trained core prediction      ref   = REAL-geometry target
  prior = b4.anchor19(final_nucleus)   (the TERMINATED 3-archetype target —
                                         the baseline the re-target must beat)
Gates (pre-registered before run):
  P-a  A16-B physiological screen on pred a44 >= 90% of sampled frames
  P-b  L3 renders on pred geometry: 100% finite, growth-bounded
  P-c  median FDTD band-LSD[200,3300](pred, ref) <= median (prior, ref)
       — the learned core must acoustically BEAT the terminated prior
       (the re-target's value proposition); absolute medians + F1 errors
       reported.
Writes stg2_physics_out.json.
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import verify_b_b04 as b4                     # noqa: E402
import verify_v40_c4_fdtd_webster as fdtd     # noqa: E402
from tract.source_interface import render_engine_16k  # noqa: E402

CORPUS = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo_merged",
                      "stg2_corpus_merged.npz")
HOLDOUT = os.path.join(BASE, "stg2_d5_holdout.json")
CKPT = os.path.join(BASE, "stg2_core.pt")
OUT = os.path.join(BASE, "stg2_physics_out.json")

FT_FINE = np.arange(150.0, 3951.0, 25.0)
LSD_BAND = (200.0, 3300.0)
SEED = 20260930
PER_SINGER_UTTS = 3
PER_UTT_FRAMES = 4
QG_MIN = 0.3

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[stg2-phys] %s %s %s" % ("PASS" if ok else "FAIL", name, detail),
          flush=True)


def band_lsd(a, fa, b, fb, lo=200.0, hi=3300.0):
    s = np.linspace(lo, hi, 800)
    ea = np.interp(s, fa, a) - np.interp(s, fa, a).mean()
    eb = np.interp(s, fb, b) - np.interp(s, fb, b).mean()
    return float(np.sqrt(np.mean((ea - eb) ** 2)))


def env_formants(env, n=3):
    from scipy.signal import find_peaks
    m = (FT_FINE >= LSD_BAND[0]) & (FT_FINE <= LSD_BAND[1])
    idx, _ = find_peaks(env[m], distance=6, prominence=1.5)
    return sorted(FT_FINE[m][idx])[:n]


def a16b(a44):
    return bool(np.isfinite(a44).all() and (a44 > 0).all()
                and a44.min() >= 5e-6 and a44.max() <= 2e-3)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", default=CKPT)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--arm2", action="store_true",
                    help="ckpt is a CoreArtic head: predict a44 via "
                         "artic_area, convert to the a19 contract with "
                         "coarse_projection before the L3/FDTD gates")
    args = ap.parse_args()
    z = np.load(CORPUS)
    phn, f0 = z["phn"], z["f0"]
    singer, a19, qg = z["singer"], z["a19"], z["qg"]
    T = z["T"]
    hcfg = json.load(open(HOLDOUT, encoding="utf-8"))
    heldout = tuple(hcfg["heldout_merged_ids"])

    ck = torch.load(args.ckpt, map_location="cpu")
    from train_stg2_core import Core, CoreArtic
    arm2 = args.arm2 or ck.get("arm") == "artic"
    if arm2:
        model = CoreArtic(ck["phn_dim"], singer_dim=ck["singer_dim"])
    else:
        model = Core(ck["phn_dim"], singer_dim=ck["singer_dim"])
    model.load_state_dict(ck["state"])
    model.eval()

    rng = np.random.RandomState(SEED)
    utt_ids = list(range(len(singer)))
    sample = []                                  # (utt_idx, frame_idx)
    for s in heldout:
        utts = [i for i in utt_ids if singer[i] == s]
        if not utts:
            continue
        utts.sort()
        take = utts[::max(1, len(utts) // PER_SINGER_UTTS)][:PER_SINGER_UTTS]
        for ui in take:
            t = int(T[ui])
            elig = [k for k in range(t) if qg[ui, k] >= QG_MIN]
            if not elig:
                continue
            pick = np.linspace(0, len(elig) - 1,
                               min(PER_UTT_FRAMES, len(elig))).astype(int)
            for k in [elig[p] for p in pick]:
                sample.append((ui, k))
    n_singers_sampled = len({int(singer[u]) for u, _ in sample})
    print(f"[stg2-phys] sampled {len(sample)} frames from "
          f"{n_singers_sampled} holdout singers", flush=True)

    trained_ids = sorted(set(singer.tolist()) - set(heldout))
    mean_emb = model.singer_emb(
        torch.tensor(trained_ids)).mean(0).detach()

    # batch-predict all sampled frames (per-utterance forward)
    from dss_kan.targets import coarse_projection
    preds = {}
    for ui in sorted(set(u for u, _ in sample)):
        t = int(T[ui])
        with torch.no_grad():
            xp = torch.from_numpy(phn[ui, :t]).float()          # (t, 58)
            xf = torch.from_numpy(f0[ui, :t]).float().reshape(-1, 1)
            out = model(xp, xf,
                        torch.zeros(t, dtype=torch.long),
                        singer_emb_override=mean_emb)
            if arm2:
                a44_p = out[1].numpy()                    # (t, 44) m2
                preds[ui] = np.clip(
                    np.stack([coarse_projection(r) for r in a44_p]),
                    5e-6, 2e-3)                           # (t, 19) contract
            else:
                preds[ui] = out.numpy()                   # (t, 19)

    fin_finals = {"a", "o", "e", "i", "u", "v", "ai", "ei", "ui", "ao",
                  "ou", "iu", "ie", "ve", "er", "ia", "ua", "uo", "uai",
                  "uan", "iang", "iao", "ian", "ang", "eng", "ing", "ong",
                  "an", "en", "in", "un", "vn", "uang"}
    from stg2_cloud_prep import PHN  # vocabulary order
    phn_index = {p: i for i, p in enumerate(PHN)}

    rows, n_a16b, n_l3, n_div = [], 0, 0, 0
    lsds_pred, lsds_prior, f1_errs = [], [], []
    for ui, k in sample:
        a19_ref = a19[ui, k]
        a19_prd = np.clip(preds[ui][k], 5e-6, 2e-3)
        # frame's final -> terminated prior target
        active = np.where(phn[ui, k] > 0.5)[0]
        final = next((PHN[i] for i in active
                      if PHN[i] in fin_finals), None)
        nuc = b4.final_nucleus(final) if final else "REST"
        a19_pri = np.asarray(b4.anchor19(nuc), dtype=np.float64).reshape(19)

        a44_p = np.asarray(b4.up44(a19_prd.reshape(1, -1))[0])
        a44_r = np.asarray(b4.up44(a19_ref.reshape(1, -1))[0])
        a44_b = np.asarray(b4.up44(a19_pri.reshape(1, -1))[0])

        scr = a16b(a44_p)
        n_a16b += int(scr)

        # L3 render stability on the predicted geometry: finite + no
        # energy growth (last-quarter vs first-quarter RMS <= 2.0; the
        # absolute peak scales with the geometry's resonance gain and is
        # recorded, not gated)
        try:
            p16, _, _ = render_engine_16k(
                torch.tensor(a44_p, dtype=torch.float32).unsqueeze(0),
                f0=200.0, duration=0.3)
            pv = p16[0].detach().numpy()
            q = len(pv) // 4
            g1 = np.sqrt(np.mean(pv[:q] ** 2))
            g2 = np.sqrt(np.mean(pv[-q:] ** 2))
            l3_ok = bool(np.isfinite(pv).all() and g2 <= 2.0 * max(g1, 1e-9))
        except Exception:                     # noqa: BLE001
            l3_ok = False
        n_l3 += int(l3_ok)

        _, e_p, f_p, _ = fdtd.solve_vowel(a44_p)
        _, e_r, f_r, _ = fdtd.solve_vowel(a44_r)
        _, e_b, f_b, _ = fdtd.solve_vowel(a44_b)
        if not np.isfinite(e_p).all():
            n_div += 1                        # FDTD divergence on pred:
            continue                          # recorded, excluded (A4 rule)
        l_p = band_lsd(e_p, f_p, e_r, f_r)
        l_b = band_lsd(e_b, f_b, e_r, f_r)
        lsds_pred.append(l_p)
        lsds_prior.append(l_b)
        fr = env_formants(e_r, n=2)
        fp = env_formants(e_p, n=2)
        if len(fr) >= 1 and len(fp) >= 1:
            f1_errs.append(abs(fp[0] - fr[0]) / fr[0])
        rows.append({"singer": int(singer[ui]), "utt": ui, "frame": k,
                     "a16b": scr, "l3": l3_ok,
                     "lsd_pred": round(l_p, 2), "lsd_prior": round(l_b, 2),
                     "f1_ref": round(fr[0]) if fr else None,
                     "f1_pred": round(fp[0]) if fp else None})

    mp = float(np.median(lsds_pred))
    mb = float(np.median(lsds_prior))
    check("P-a_a16b_screen_pred", n_a16b >= 0.9 * len(sample),
          f"A16-B pass {n_a16b}/{len(sample)} "
          f"({100.0 * n_a16b / max(len(sample), 1):.1f}%)")
    check("P-b_l3_render_stable", n_l3 == len(sample),
          f"L3 finite+bounded {n_l3}/{len(sample)}")
    check("P-c_pred_beats_prior_fdtd", mp <= mb,
          f"median FDTD band-LSD pred-vs-ref {mp:.2f} dB <= "
          f"prior-vs-ref {mb:.2f} dB (the terminated 3-archetype target); "
          f"F1 rel-err median "
          f"{float(np.median(f1_errs)) if f1_errs else float('nan'):.3f}; "
          f"fdtd-diverged frames excluded {n_div}")
    json.dump({"component": "Stage-2 LOCAL L3+FDTD physics re-verification "
                            "(B-b-04 Q3)",
               "sampled_frames": len(sample),
               "gates": {k: v["pass"] for k, v in checks.items()},
               "details": checks, "per_frame": rows},
              open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[stg2-phys] -> {OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
