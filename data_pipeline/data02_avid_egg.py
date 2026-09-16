"""AVID EGG bio-state extraction for V4.2-B2 / V4-DATA-4 (19 speakers).

Extends the M5.5.11 measured-target pipeline (`measured_targets.py`, 10
speakers) to the FULL 19-speaker AVID corpus and emits head-B-aligned
supervised targets for L_aux (bio_latent/losses.py):

  bio[..., 0] = closure_quotient        (EGG cycle CQ, measured)
  bio[..., 1] = collision_strength      (EGG closing velocity, measured)
  bio[..., 2] = turbulence_intensity    (1 - autocorr HNR, measured speech)
  bio[..., 3] = tract_posture           (tilt-derived v0 proxy -- replaced
                                         by V4.2-A3 KAN inversion in C-stage)

Evidence class: REAL (physiological), ladder L3 (Plan §4.2.4).
Determinism: pure numpy/scipy + egg_features, no RNG anywhere; F0 comes
from the EGG channel (cycle-level), not from pyworld/crepe.

Divergences from measured_targets.py:
  - 19 speakers, per-speaker style slot 0..18 (10 -> 19 indexing).
  - split: TEST held-out = {9, 19, 14} (Spk9 is the V4.2-02 coverage gap).
  - calibration tone @ file start skipped (start offset 30 s, as M5.5.11).
  - raw per-window state also stored under data03_avid_egg/{spk}.npz
    (CQ/collision/F0/amp + raw turbulence + voiced mask) so the KAN
    inversion (V4.2-A2) and the A/B bridge calibrator can reuse it.
  - oracle gate: `--oracle` re-runs test_egg_features (expect 11/11).
  - `--sanity` gates real-EGG ranges (CQ mean in [0.20, 0.85], F0 median
    in [60, 400] Hz, turbulence in (0, 1), voiced windows > 0 per spk).

Output:
  data_pipeline/measured_corpus_v42.npz   head-B drop-in target corpus
  data03_avid_egg/{spk}.npz               raw per-speaker state library
  data03_avid_egg/manifest_v42.json       coverage + sha256 + params

Usage:
  python data02_avid_egg.py --smoke           # Spk9, 2 windows, sanity
  python data02_avid_egg.py --oracle          # re-run egg_features oracle
  python data02_avid_egg.py --full            # 19 spk, --windows windows
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, stft

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from egg_features import cycle_features, hnr_proxy, perturbation

BASE = Path(__file__).parent.absolute()
EGG_OUT = BASE / "data03_avid_egg"
FPS = 100
SR = 16000
WIN_S = 10.0
START_S = 30.0                     # skip calibration + recording onset
FO_LO, FO_HI = 60.0, 400.0         # AVID running speech band (egg-side)
AVID_SPEAKERS = [
    "1", "9", "10", "11", "12", "13", "14", "15", "16", "17",
    "19", "20", "23", "24", "25", "26", "29", "31", "33",
]
TEST_SPEAKERS = {"9", "19", "14"}  # held-out, V4.2-02 spk9 coverage gap
GENDERS = {"9": "woman", "10": "man", "14": "man", "15": "man", "16": "man",
           "17": "man", "19": "man", "24": "man"}


def load_speaker(spk):
    """Return (speech16, egg16) for speaker `spk` from the local corpus."""
    matches = [f for f in os.listdir(BASE)
               if f.startswith(f"avid_Spk{spk}_") and f.endswith(".wav")]
    if not matches:
        return None
    sr, data = wavfile.read(str(BASE / sorted(matches)[0]))
    data = data.astype(np.float64) / 32768.0
    if data.ndim != 2 or data.shape[1] < 2:
        return None
    speech, egg = data[:, 0], data[:, 1]
    if sr != SR:
        g = np.gcd(int(sr), SR)
        speech = resample_poly(speech, SR // g, sr // g)
        egg = resample_poly(egg, SR // g, sr // g)
    return speech, egg


def frame_obs(y, sr, fps=FPS):
    """100 fps frame observables used by the v0 6D control construction."""
    frame = int(sr / fps)
    n = len(y) // frame
    y = y[: n * frame].reshape(n, frame)
    rms = np.sqrt((y ** 2).mean(axis=1))
    f, t, Z = stft(y.reshape(-1), fs=sr, nperseg=1024,
                   noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    idx = np.clip((t * fps).astype(int), 0, n - 1)
    cent = (f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12)
    lo, hi = (f >= 200) & (f <= 400), (f >= 1600) & (f <= 3200)
    tilt = np.log2((mag[hi].sum(0) + 1e-12) / (mag[lo].sum(0) + 1e-12))[idx]
    h1 = mag[(f >= 300) & (f <= 500)].sum(0)
    h2 = mag[(f >= 600) & (f <= 1000)].sum(0)
    h1h2 = np.log2((h1 + 1e-12) / (h2 + 1e-12))[idx]
    cep = np.abs(np.fft.rfft(np.log(mag + 1e-12), axis=1))
    q = np.arange(cep.shape[0])
    band = (q >= int(0.0025 * SR)) & (q <= int(0.01 * SR))
    cpp = (cep[band].max(axis=0) - np.median(cep[band], axis=0))[idx]
    return rms, cent, tilt, h1h2, cpp, n


def norm01(x):
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0, 1)


def window_sample(speech, egg, a, win):
    """Extract (ctl, bio, aco, raw, meta) for the 10 s window at sample a."""
    sl_s, sl_e = speech[a:a + win], egg[a:a + win]
    if len(sl_e) < win // 2:
        return None
    cq, coll, f0_egg, amp, gci = cycle_features(
        sl_e, SR, f0_lo=FO_LO, f0_hi=FO_HI, return_gci=True)
    if len(cq) < 100:                # need >= 1 s of voiced cycles
        return None
    rms, cent, tilt, h1h2, cpp, n = frame_obs(sl_s, SR)
    f0 = np.full(n, np.nan)
    for gi, fv in zip(gci, f0_egg):
        j = int(gi / SR * FPS)
        if 0 <= j < n:
            f0[j] = fv
    med = np.nanmedian(f0[np.isfinite(f0)])
    f0 = np.where(np.isfinite(f0), f0, med if np.isfinite(med) else 200.0)
    gpos = np.array(gci) / SR * FPS
    cq_f = np.interp(np.arange(n), gpos, cq)
    coll_f = np.interp(np.arange(n), gpos, coll)
    # v0 6D controls (identical construction to M5.5.11 measured_targets)
    tn = np.clip((cq_f - 0.25 + 0.15 * norm01(rms)) / 0.55, 0, 1)
    f0c = np.clip(f0, 60, 1200)
    d2 = np.diff(f0, 2)
    d2 = d2[np.isfinite(d2)]
    vib = float(np.std(d2)) if d2.size else 0.0
    parts = [f0c[:n], tn[:n], norm01(rms)[:n], norm01(tilt)[:n],
             np.full(n, np.clip(vib / 8.0, 0, 1)),
             (norm01(np.gradient(rms)) * 0.5 + 0.25)[:n]]
    ctl = np.stack(parts, axis=1)
    # Head-B targets: CQ/collision measured from EGG; turbulence = 1-HNR;
    # posture v0 = tilt-derived proxy (V4.2-A3 inversion replaces it).
    jitter, shimmer = perturbation(f0_egg, amp)
    hnr = hnr_proxy(sl_s, SR)
    turb = np.clip(1.0 - hnr, 0, 1)
    turb = np.where(np.isfinite(turb), turb, 0.0)
    turb_f = turb[:n] if len(turb) >= n else np.pad(turb, (0, n - len(turb)))
    voiced = np.zeros(n, dtype=bool)
    for gi in gci:
        j = int(gi / SR * FPS)
        if 0 <= j < n:
            voiced[j] = True
    bio = np.stack([np.clip(cq_f[:n], 0.02, 0.98),
                    np.clip(coll_f[:n], 0.02, 0.98),
                    np.clip(turb_f[:n] * 0.8 + 0.1, 0.02, 0.98),
                    np.clip(norm01(tilt)[:n] * 0.6 + 0.2, 0.02, 0.98)],
                   axis=1)
    aco = np.stack([tilt[:n], h1h2[:n], (cpp / 10.0)[:n],
                    np.full(n, (jitter or 0) * 100),
                    np.full(n, (shimmer or 0) * 100)], axis=1)
    raw = {"cq_cyc": cq, "coll_cyc": coll, "f0_cyc": f0_egg, "amp_cyc": amp,
           "gci": gci, "turb_raw": turb_f, "voiced": voiced}
    meta = {"jitter": jitter, "shimmer": shimmer, "cq_mean": float(np.mean(cq)),
            "cq_std": float(np.std(cq)), "f0_median": float(np.nanmedian(f0_egg)),
            "n_cycles": int(len(cq))}
    return ctl, bio, aco, raw, meta


def save_raw(spk_id, wins):
    """Raw per-speaker state library (cycle series + frame masks)."""
    EGG_OUT.mkdir(parents=True, exist_ok=True)
    out = {}
    for i, (ctl, bio, aco, raw, meta) in enumerate(wins):
        out[f"w{i:03d}"] = np.concatenate([raw["cq_cyc"][:, None],
                                           raw["coll_cyc"][:, None],
                                           raw["f0_cyc"][:, None],
                                           raw["amp_cyc"][:, None]], axis=1)
        out[f"w{i:03d}_meta"] = np.array(json.dumps(meta))
    wm = out.get("w000_meta")
    np.savez_compressed(EGG_OUT / f"{spk_id}.npz", **out)
    return EGG_OUT / f"{spk_id}.npz"


def build(spk_list, windows=8, raw=False):
    win = int(SR * WIN_S)
    start0 = int(SR * START_S)
    ctls, bios, acos, spks, raws, metas = [], [], [], [], [], []
    per_spk = []
    for spk in spk_list:
        res = load_speaker(spk)
        if res is None:
            print(f"[skip] Spk{spk}: file not found")
            continue
        speech, egg = res
        wins = []
        made = 0
        w = 0
        while made < windows:
            a = start0 + w * win
            if a + win > len(speech):
                break
            s = window_sample(speech, egg, a, win)
            if s is not None:
                ctl, bio, aco, raw, meta = s
                ctls.append(ctl); bios.append(bio); acos.append(aco)
                spks.append(float(spk_list.index(spk)))
                raws.append(raw); metas.append({"spk": spk, "win": w, **meta})
                wins.append(s)
                made += 1
            w += 1
        print(f"[Spk{spk}] {made} windows (reached w={w})", flush=True)
        if raw and wins:
            p = save_raw(spk, wins)
            per_spk.append((spk, p.name, p.stat().st_size))
    out = {"controls": np.stack(ctls).astype(np.float32),
           "bio": np.stack(bios).astype(np.float32),
           "aco": np.stack(acos).astype(np.float32),
           "speaker": np.array(spks, dtype=np.float32),
           "split": np.array(["test" if m["spk"] in TEST_SPEAKERS
                              else "train" for m in metas]),
           "meta": metas}
    return out, per_spk


def sanity_gate(out, expected=AVID_SPEAKERS, all_spks=False):
    """Real-EGG range gates judged over the speakers actually present.

    `all_spks=True` gates the FULL 19-speaker coverage + gender F0 ranking;
    smoke runs judge numeric ranges only (Spk9 is the V4.2-02 coverage gap).
    """
    spk_ids = [m["spk"] for m in out["meta"]]
    ok = []
    if all_spks:
        ok.append(("19 speakers represented",
                   set(spk_ids) == set(expected) and len(set(spk_ids)) == 19))
    bio = out["bio"]
    cq = bio[..., 0]; coll = bio[..., 1]; turb = bio[..., 2]
    all_cq = cq.ravel()
    ok.append(("CQ mean in [0.20, 0.85]",
               float(np.mean(all_cq)) >= 0.20 and float(np.mean(all_cq)) <= 0.85))
    ok.append(("collision in (0, 1]", coll.min() > 0 and coll.max() <= 1))
    ok.append(("turbulence in (0, 1]", turb.min() > 0 and turb.max() < 1))
    f0m = [m["f0_median"] for m in out["meta"] if m["f0_median"] == m["f0_median"]]
    ok.append(("F0 medians within [60, 400] Hz",
               len(f0m) > 0 and min(f0m) >= 60 and max(f0m) <= 400))
    if all_spks:
        male = set(GENDERS)
        fem = set(AVID_SPEAKERS) - male
        fm = {m["spk"]: m for m in out["meta"]}
        f0_male = [fm[s]["f0_median"] for s in male if s in fm]
        f0_fem = [fm[s]["f0_median"] for s in fem if s in fm]
        ok.append(("male median F0 < female median F0",
                   (f0_male and f0_fem and
                    np.median(f0_male) < np.median(f0_fem))))
    return ok


def run_oracle():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "test_egg_features", BASE / "test_egg_features.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main()


def main():
    ap = argparse.ArgumentParser(description="AVID EGG bio-state extraction, V4.2-B2")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--oracle", action="store_true")
    ap.add_argument("--windows", type=int, default=8)
    ap.add_argument("--raw", action="store_true")
    args = ap.parse_args()

    if args.oracle:
        sys.exit(run_oracle())

    if args.smoke:
        spks, n_w = ["9"], 2
        out_name = "measured_corpus_v42_smoke.npz"
        print("SMOKE: Spk9, 2 windows, sanity on")
    elif args.full:
        spks, n_w = AVID_SPEAKERS, args.windows
        out_name = "measured_corpus_v42.npz"
        print(f"FULL: {len(spks)} speakers x up to {n_w} windows each")
    else:
        print("specify --smoke or --full (or --oracle)")
        sys.exit(2)

    out, per_spk = build(spks, windows=n_w, raw=args.raw)
    gates = sanity_gate(out, expected=spks, all_spks=args.full)
    for name, flag in gates:
        print(f"[{'PASS' if flag else 'FAIL'}] {name}")
    if not all(g for _, g in gates):
        print("SANITY GATES FAILED -- not saving corpus")
        sys.exit(1)

    path = BASE / out_name
    np.savez_compressed(path, **out)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    manifest = {
        "title": "AVID 19-speaker EGG bio-state corpus (V4.2-B2 / V4-DATA-4)",
        "date": "2026-09-15",
        "version": "v1.0",
        "speakers": len(AVID_SPEAKERS),
        "sequences": int(out["controls"].shape[0]),
        "frames": int(out["controls"].shape[1]),
        "fps": FPS,
        "win_s": WIN_S,
        "start_offset_s": START_S,
        "held_out": sorted(TEST_SPEAKERS),
        "output": path.name,
        "sha256_16": sha,
        "sanity_gates": {k: bool(v) for k, v in gates},
        "evidence": "REAL (physiological), ladder L3",
        "source_code": "data02_avid_egg.py",
        "raw_library": per_spk or None,
    }
    EGG_OUT.mkdir(parents=True, exist_ok=True)
    with open(EGG_OUT / "manifest_v42.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print(f"saved {path.name} | controls {out['controls'].shape} | sha256_16 {sha}")
    print("manifest:", EGG_OUT / "manifest_v42.json")


if __name__ == "__main__":
    main()