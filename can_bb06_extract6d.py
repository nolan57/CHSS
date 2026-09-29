# -*- coding: utf-8 -*-
"""can_bb06_extract6d: 6D control extraction for the TARGET-SINGER corpus
(B-b-06): the 106 aligned singing clips (44.1 kHz float mono) -> per-clip
npz with the v0 observables (f0 + tension/airflow/larynx/omega/attack
proxies, FPS=100, mirroring data02b_opensinger.extract_controls_v0 math but
soundfile-based so IEEE-float wavs load correctly) + TextGrid word
boundaries + per-clip confidence.

Evidence-class decision (registered 2026-09-30): the corpus is AUDIO-ONLY,
so B-b-06 supplies (a) phonetic coverage (audit done), (b) singer-identity
adapter training material (B-b-05), (c) 6D observables — all L1-class
acoustic evidence. It does NOT supply G2 physiological ground truth
(EGG/EMA); G2 stays hardware-gated/deferred. Writes
data_pipeline/can_bb06_6d/ and can_bb06_6d_out.json.
"""
import glob
import json
import os
import re
import sys

import numpy as np
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from scipy.signal import stft as sp_stft            # noqa: E402
import librosa                                       # noqa: E402

LY = r"D:\Docs\Clips-Lyrics"
CLIPS = r"D:\Docs\dataset-tools\datasets\clips"
OUT_DIR = os.path.join(BASE, "data_pipeline", "can_bb06_6d")
OUT = os.path.join(BASE, "can_bb06_6d_out.json")

FPS = 100
SR = 16000


def extract_f0_pyin(y16, fps=FPS):
    f0, _, _ = librosa.pyin(y16, fmin=60, fmax=1200, sr=SR,
                            frame_length=1024, hop_length=SR // fps)
    return f0


def extract_6d(y16, fps=FPS):
    """v0 observables (tension=envelope centroid, airflow=RMS,
    larynx=tilt, omega=vibrato-band, attack=onset slope), all per-seq
    [0,1]-normalized."""
    frame = SR // fps
    n = len(y16) // frame
    y = y16[:n * frame]
    rms = np.array([np.sqrt(np.mean(y[i * frame:(i + 1) * frame] ** 2))
                    for i in range(n)])
    f, t, Z = sp_stft(y, fs=SR, nperseg=1024, noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    idx = np.clip((t * fps).astype(int), 0, n - 1)
    cent = ((f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12))[idx][:n]
    f_lo = (f >= 200) & (f <= 400)
    f_hi = (f >= 1600) & (f <= 3200)
    tilt = np.log2((mag[f_hi].sum(0) + 1e-12)
                   / (mag[f_lo].sum(0) + 1e-12))[idx][:n]
    return rms, cent, tilt, n


def norm01(x):
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


RX = re.compile(r'xmin = ([0-9.eE+-]+)\s*\n\s*xmax = ([0-9.eE+-]+)\s*\n'
                r'\s*text = "([^"]*)"')


def word_bounds(tg_path):
    txt = open(tg_path, encoding="utf-8", errors="replace").read()
    i = txt.find('name = "words"')
    if i < 0:
        return []
    j = txt.find("item [3]", i)
    return [(float(a), float(b), t) for a, b, t in
            RX.findall(txt[i:j if j > 0 else len(txt)])]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    tgs = sorted(glob.glob(os.path.join(LY, "*", "alignment",
                                        "*.TextGrid")))
    conf = {}
    for c in glob.glob(os.path.join(LY, "*", "alignment",
                                    "confidence.csv")):
        import csv
        for r in csv.DictReader(open(c, encoding="utf-8")):
            name = r.get("name") or r.get("clip") or r.get("file")
            val = r.get("confidence")
            if name and val:
                try:
                    conf[name[:-4] if name.endswith(".wav")
                         else name] = float(val)
                except ValueError:
                    pass

    done, fail = 0, []
    total_frames = 0
    for p in tgs:
        clip = os.path.basename(p)[:-len(".TextGrid")]
        wav = os.path.join(CLIPS, clip + ".wav")
        if not os.path.exists(wav):
            fail.append(clip + ":no-wav")
            continue
        try:
            y, sr = sf.read(wav)
            if y.ndim > 1:
                y = y.mean(axis=1)
            y16 = librosa.resample(np.asarray(y, float), orig_sr=sr,
                                   target_sr=SR)
            f0 = extract_f0_pyin(y16)
            rms, cent, tilt, n = extract_6d(y16)
            m = min(n, len(f0))
            f0 = f0[:m]
            voiced = np.isfinite(f0) & (f0 > 0)
            omega = np.full(m, np.nan)
            dv = np.diff(np.where(voiced, f0, np.nan))
            omega[:-1][np.isfinite(dv)] = np.abs(dv[np.isfinite(dv)])
            attack = np.zeros(m)
            attack[1:] = np.maximum(rms[1:] - rms[:-1], 0.0)
            ctrl = np.stack([
                norm01(np.where(voiced, f0, np.nan)),
                norm01(cent),
                norm01(tilt),
                norm01(rms),
                norm01(attack),
                norm01(omega),
            ], axis=1)                                   # [m,6]
            wb = word_bounds(p)
            np.savez_compressed(
                os.path.join(OUT_DIR, clip + ".npz"),
                f0=np.nan_to_num(f0).astype(np.float32),
                controls=ctrl.astype(np.float32),
                voiced=voiced.astype(bool),
                words=np.array([[a, b] for a, b, _ in wb],
                               dtype=np.float32),
                words_text=json.dumps([t for _, _, t in wb],
                                      ensure_ascii=False),
                confidence=np.float32(conf.get(clip, np.nan)),
            )
            done += 1
            total_frames += m
        except Exception as exc:              # noqa: BLE001
            fail.append(f"{clip}:{exc!r}"[:120])
    out = {
        "component": "B-b-06 6D control extraction (target singer, "
                     "v0 observables, FPS=100)",
        "n_clips": done, "total_frames": total_frames,
        "fail": fail,
        "evidence_class": "L1 acoustic observables — NOT G2 physiological "
                          "ground truth (audio-only corpus; G2 stays "
                          "hardware-gated/deferred); supplies adapter "
                          "training material + phonetic coverage",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print(f"[bb06-6d] {done} clips / {total_frames} frames -> {OUT_DIR} "
          f"({len(fail)} fails)")


if __name__ == "__main__":
    main()
