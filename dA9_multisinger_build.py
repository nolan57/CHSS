# -*- coding: utf-8 -*-
"""dA9_multisinger_build: build the MULTI-SINGER render->real pair corpus
for L4-v6 (the generalization-gap fix).

Selection: OpenSinger utts, balanced M/F, LYRIC-DENSE (>=10 syllables,
SP-time fraction < 40% — the round-8 lesson: intros/vocalizes are useless
pairs). Per utt: 6D + RMVPE f0 -> Mandarin schedule render (final config)
-> y16 cache; z conditioning = frozen-VAE mu (NO adapter — multi-singer
generalization; the bb05 residual stays a target-singer lever); copy the
real wav.

Writes data_pipeline/dA9_multisinger/{renders,clips,zcache}/ +
dA9_multisinger_build_out.json
"""
import csv
import glob
import json
import os
import shutil
import sys
import time

import numpy as np
import torch
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide     # noqa: E402
from dA9_render_hybrid import VOCAB, load_models  # noqa: E402
import dA9_schedule as S                       # noqa: E402
import dA9_opensinger_test as M                # noqa: E402

LABELS = r"D:\Docs\SOFA\opensinger\labels"
OUT = os.path.join(BASE, "data_pipeline", "dA9_multisinger")
OUTJ = os.path.join(BASE, "dA9_multisinger_build_out.json")
TARGET_PER_SEX = 30
MIN_SYL = 10
MAX_SP_FRAC = 0.40


def lyric_dense(phs, durs):
    n_syl = sum(1 for p in phs if p not in ("SP", "AP"))
    sp_t = sum(d for p, d in zip(phs, durs) if p in ("SP", "AP"))
    return n_syl >= MIN_SYL and (sp_t / max(sum(durs), 1e-9)) < MAX_SP_FRAC


def pick_utts(per_spk=6, max_spk=10):
    """v1 design (ZW-5): MULTI-UTT per speaker — 10 spk x 6 lyric-dense
    utts, so the completion can learn a speaker mapping (1 utt/speaker
    cannot generalize — registered negative)."""
    picked = []
    for sex in ("Man", "Woman"):
        want = per_spk * (max_spk // 2)
        got = 0
        spks = sorted(d for d in os.listdir(LABELS) if d.startswith(sex))
        for spk in spks[:6]:
            csvp = os.path.join(LABELS, spk, "transcriptions.csv")
            n_spk = 0
            for r in csv.DictReader(open(csvp, encoding="utf-8")):
                if n_spk >= per_spk:
                    break
                phs = r["ph_seq"].split()
                durs = [float(x) for x in r["ph_dur"].split()]
                if not lyric_dense(phs, durs):
                    continue
                name = r["name"]
                wavp = M.wav_of(name)
                if not wavp or not os.path.exists(wavp):
                    continue
                picked.append((spk, name, phs, durs, wavp))
                got += 1
                n_spk += 1
            if got >= want:
                break
    return picked


def main():
    os.makedirs(os.path.join(OUT, "renders_v1"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "clips_v1"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "zcache_v1"), exist_ok=True)
    S.VOCAB = VOCAB
    S.PARAMS.update({"gain_scale": 1.4})
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    sys.path.insert(0, r"D:\Docs\SoulX-Singer")
    from preprocess.tools.f0_extraction import RMVPE  # noqa: E402
    rm = RMVPE(r"D:/Docs/SoulX-Singer/pretrained_models/"
               r"SoulX-Singer-Preprocess/rmvpe/rmvpe.pt",
               is_half=False, device="cpu")
    M_rm_infer = rm.infer_from_audio

    def extract(wavp):
        import soundfile as sf
        y, sr = sf.read(wavp)
        if y.ndim > 1:
            y = y.mean(1)
        y16 = librosa.resample(np.asarray(y, float), orig_sr=sr,
                               target_sr=16000)
        f0 = M_rm_infer(y16.astype(np.float32), thred=0.03)
        from can_bb06_extract6d import extract_6d, norm01  # noqa: E402
        rms, cent, tilt, n = extract_6d(y16)
        m = min(n, len(f0), len(y16) // 160)
        f0 = np.nan_to_num(f0[:m]).astype(np.float32)
        rms, cent, tilt = rms[:m], cent[:m], tilt[:m]
        voiced = np.isfinite(f0) & (f0 > 0)
        omega = np.full(m, np.nan)
        dv = np.diff(np.where(voiced, f0, np.nan))
        omega[:-1][np.isfinite(dv)] = np.abs(dv[np.isfinite(dv)])
        attack = np.zeros(m)
        attack[1:] = np.maximum(rms[1:] - rms[:-1], 0.0)
        ctrl = np.stack([norm01(np.where(voiced, f0, np.nan)), norm01(cent),
                         norm01(tilt), norm01(rms), norm01(attack),
                         norm01(omega)], axis=1)
        return y16[:m * 160], f0, np.nan_to_num(ctrl).astype(np.float32)

    utts = pick_utts(per_spk=6, max_spk=10)
    print(f"[msl4] {len(utts)} lyric-dense utts selected", flush=True)
    rep = {"component": "multi-singer L4-v6 corpus", "utts": {}, "fail": []}
    t00 = time.time()
    for i, (spk, name, phs, durs, wavp) in enumerate(utts):
        rp = os.path.join(OUT, "renders_v1", name + ".npz")
        if os.path.exists(rp):
            continue
        try:
            y16, f0, ctrl = extract(wavp)
            T = len(f0)
            y, a44 = M.render(core, mean_emb, vae, ad, wg, phs, durs,
                              f0, ctrl, return_a44=True)
            np.savez_compressed(rp, y16=y.astype(np.float16),
                                f0=f0.astype(np.float32),
                                a44_cm2=(a44 * 1e4).astype(np.float32))
            with torch.no_grad():
                mu, _ = vae.encode(torch.from_numpy(ctrl).unsqueeze(1),
                                   torch.zeros(T, 32))
                np.savez_compressed(
                    os.path.join(OUT, "zcache_v1", name + ".npz"),
                    z=mu.squeeze(1).numpy().astype(np.float16))
            shutil.copy(wavp, os.path.join(OUT, "clips_v1", name + ".wav"))
            rep["utts"][name] = {"speaker": spk, "frames": int(T)}
        except Exception as exc:                   # noqa: BLE001
            rep["fail"].append(f"{name}:{exc!r}"[:90])
        if (i + 1) % 10 == 0:
            print(f"[msl4 {i+1}/{len(utts)}] ({time.time()-t00:.0f}s)",
                  flush=True)
    rep["n_ok"] = len(glob.glob(os.path.join(OUT, "renders_v1", "*.npz")))
    rep["total_s"] = round(time.time() - t00, 1)
    json.dump(rep, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("built", rep["n_ok"], "fails", len(rep["fail"]),
          f"in {rep['total_s']}s")


if __name__ == "__main__":
    main()
