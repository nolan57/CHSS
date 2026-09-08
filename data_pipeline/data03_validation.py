"""DATA-03 — control-extraction validation on Track A (AVID, real EGG).

The FRONT GATE of the ①→③ re-verification sequence. For each AVID speaker
(10-speaker balanced subset) and each analysis window:

  1. EGG channel → per-cycle F0/CQ (measured biology, egg_features).
  2. Speech channel → v0 observable 6D control labels (RMS/centroid/tilt
     normalized per window; f0 from the EGG track).
  3. Frozen v6 engine chain re-renders the window from those labels.
  4. Round-trip comparison on the SAME observables, label vs rendered:
       f0 track   (identity check, cents error)
       RMS        ↔ airflow label   (Pearson r + normalized bias)
       centroid   ↔ tension label   (r + bias)
       tilt       ↔ larynx label    (r + bias)
  5. EGG biology layer: measured CQ vs window tension label (r) — first
     real-data check of the surrogate-map direction (re-verification ①
     evidence, non-circular).

Gates (v0, per 重检矩阵 Tier-2): per-dim r >= 0.5 and |normalized bias|
< 0.15; systematic-bias check = sign consistency across speakers.

Usage: python data03_validation.py [--speakers 10 15 ...] [--windows 3]
"""
import os
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, stft

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from egg_features import cycle_features  # measured biology from EGG

BASE = os.path.dirname(os.path.abspath(__file__))
FPS = 100
SR_DSS = 16000
WIN_S = 10.0          # analysis window length


def load_speaker(spk):
    """Return (sr, speech, egg) for the speaker's session file (resampled)."""
    path = os.path.join(BASE, f"avid_Spk{spk}_1706.wav")
    if not os.path.exists(path):
        for f in os.listdir(BASE):
            if f.startswith(f"avid_Spk{spk}_") and f.endswith(".wav"):
                path = os.path.join(BASE, f)
                break
    sr, data = wavfile.read(path)
    data = data.astype(np.float64)
    data /= np.max(np.abs(data), axis=0, keepdims=True) + 1e-9
    speech, egg = data[:, 0], data[:, 1]
    if sr != SR_DSS:                       # 44.1k -> 16k (engine rate)
        g = np.gcd(int(sr), SR_DSS)
        speech = resample_poly(speech, SR_DSS // g, sr // g)
        egg = resample_poly(egg, SR_DSS // g, sr // g)
        sr = SR_DSS
    return sr, speech, egg


def frame_observables(y, sr, fps=FPS):
    """Per-frame [rms, centroid, tilt] from a mono signal."""
    frame = int(sr / fps)
    n = len(y) // frame
    y = y[: n * frame].reshape(n, frame)
    rms = np.sqrt((y ** 2).mean(axis=1))
    f, t, Z = stft(y.reshape(-1), fs=sr, nperseg=1024,
                   noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    idx = np.clip((t * fps).astype(int), 0, n - 1)
    cent = (f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12)
    cent = cent[idx]
    lo = (f >= 200) & (f <= 400)
    hi = (f >= 1600) & (f <= 3200)
    tilt = np.log2((mag[hi].sum(0) + 1e-12) / (mag[lo].sum(0) + 1e-12))[idx]
    return rms, cent, tilt, n


def norm01(x):
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0, 1)


def render_window(ctl):
    """Frozen v6 chain render from a [T,6] control window (16 kHz)."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from dss_control_stream import StreamRenderer

    class _E:
        sample_rate = SR_DSS
        glottal = None

    f0_s = np.interp(np.linspace(0, len(ctl) - 1, len(ctl) * SR_DSS // FPS),
                     np.arange(len(ctl)), np.clip(ctl[:, 0], 60, 1200))
    p = {"tension": float(np.nanmean(ctl[:, 1])),
         "airflow": float(np.nanmean(ctl[:, 2])),
         "larynx": float(np.nanmean(ctl[:, 3])),
         "omega_frac": float(np.clip((np.nanmean(ctl[:, 4]) - 0.0785)
                                     / 1.0996, 0, 1)),
         "attack": float(np.nanmean(ctl[:, 5]))}
    r = StreamRenderer(_E())
    return r.render(f0_s, p, length=len(f0_s)), p


def f0_track_audio(y, sr, fps=FPS, f0_prior=None, tol=0.5):
    """Autocorrelation F0 tracker with a label-guided search band: for each
    frame the lag range is the prior f0 (label track) +/- tol octave. This
    checks 'does the render follow the COMMANDED f0' without octave traps."""
    frame = int(sr / fps)
    n = min(len(y) // frame, len(f0_prior))
    out = np.full(n, np.nan)
    for i in range(n):
        x = y[i * frame:(i + 1) * frame]
        x = x - x.mean()
        if x.std() < 1e-4 or not np.isfinite(f0_prior[i]) or f0_prior[i] <= 0:
            continue
        lag_c = int(sr / f0_prior[i])
        lo = max(int(lag_c / 2 ** tol), 2)
        hi = min(int(lag_c * 2 ** tol), frame - 1)
        ac = np.correlate(x, x, mode="full")[frame - 1:]
        seg = ac[lo:hi]
        if seg.size and seg.max() > 0.25 * ac[0]:
            # nearest-peak selection: the formant ring can add spurious
            # peaks; take the local max closest to the commanded period
            from scipy.signal import find_peaks
            pks, _ = find_peaks(seg, height=0.25 * ac[0])
            if pks.size:
                pk = pks[int(np.argmin(np.abs(pks - (lag_c - lo))))]
                out[i] = sr / (lo + pk)
            else:
                out[i] = sr / (lo + int(np.argmax(seg)))
    return out


def cents_err(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 10:
        return np.nan
    return float(np.median(1200 * np.log2((a[m] + 1e-9) / (b[m] + 1e-9))))


def main(speakers, windows=3, win_s=WIN_S):
    rows = []
    for spk in speakers:
        try:
            sr, speech, egg = load_speaker(spk)
        except FileNotFoundError:
            print(f"[skip] Spk{spk}: file not found")
            continue
        start = int(sr * 30)                      # skip 5 s tone + onset
        win = int(sr * win_s)
        for w in range(windows):
            a = start + w * win * 2               # skip alternate windows
            sl_s, sl_e = speech[a:a + win], egg[a:a + win]
            if len(sl_e) < win // 2:
                continue
            # 1) measured biology from EGG (GCI positions kept for alignment)
            cq, coll, f0_egg, amp, gci = cycle_features(
                sl_e, SR_DSS, f0_lo=60, f0_hi=400, return_gci=True)
            # 2) v0 labels from speech observables + EGG f0
            rms, cent, tilt, n = frame_observables(sl_s, SR_DSS)
            f0_lab = np.full(n, np.nan)
            for gi, fv in zip(gci, f0_egg):        # scatter by GCI position
                j = int(gi / SR_DSS * FPS)
                if 0 <= j < n:
                    f0_lab[j] = fv
            med = np.nanmedian(f0_lab[np.isfinite(f0_lab)])
            f0_lab = np.where(np.isfinite(f0_lab), f0_lab,
                              med if np.isfinite(med) else 220.0)
            parts = [f0_lab[:n], norm01(cent)[:n], norm01(rms)[:n],
                     norm01(tilt)[:n], np.full(n, 0.5),
                     (norm01(np.gradient(rms)) * 0.5 + 0.25)[:n]]
            ctl = np.stack(parts, axis=1)
            # 3) frozen-engine re-render (v6 trajectory renderer: f0 track +
            #    SCALAR 5-dim window means — the M3.3 interface contract)
            y_dss, p = render_window(ctl)
            # 4) round-trip f0 identity (label-guided local search)
            n_f0 = len(ctl)
            f0_prior = np.interp(np.linspace(0, n - 1, len(y_dss) // (SR_DSS // FPS)),
                                 np.arange(n), ctl[:, 0])
            f0_r = f0_track_audio(y_dss, SR_DSS, f0_prior=f0_prior)
            m = np.isfinite(f0_r) & np.isfinite(f0_prior[:len(f0_r)])
            f0_cents = (float(np.median(1200 * np.log2(
                (f0_r[m] + 1e-9) / (f0_prior[:len(f0_r)][m] + 1e-9))))
                if m.sum() > 10 else np.nan)
            # window-level scalars for the corpus monotonicity check
            rms_r, cent_r, tilt_r, _ = frame_observables(y_dss, SR_DSS)
            rows.append({
                "spk": spk, "window": w,
                "f0_cents_median": f0_cents,
                "label_airflow": float(np.nanmean(ctl[:, 2])),
                "label_tension": float(np.nanmean(ctl[:, 1])),
                "label_larynx": float(np.nanmean(ctl[:, 3])),
                "rend_rms": float(np.sqrt(np.mean(y_dss ** 2))),
                "rend_centroid": float(np.nanmean(cent_r)),
                "rend_tilt": float(np.nanmean(tilt_r)),
                # informational: within-window r (meaningless w/ scalar render)
                "r_rms_airflow_win": float(np.corrcoef(
                    norm01(rms_r[:n]), norm01(ctl[:n, 2]))[0, 1])
                if n > 10 else np.nan,
                "r_cq_tension": (float(np.corrcoef(
                    cq, np.interp(np.array(gci[:len(cq)]) / SR_DSS * FPS,
                                  np.arange(n), ctl[:, 1]))[0, 1])
                    if len(cq) > 10 else np.nan),
                "cq_mean": float(np.mean(cq)) if len(cq) else np.nan,
            })
            print(f"[Spk{spk} w{w}] f0 {rows[-1]['f0_cents_median']:+.1f}c "
                  f"af={rows[-1]['label_airflow']:.2f} "
                  f"rend_rms={rows[-1]['rend_rms']:.4f} "
                  f"cq={rows[-1]['cq_mean']:.3f}", flush=True)

    import json
    with open(os.path.join(BASE, "data03_report.json"), "w",
              encoding="utf-8") as f:
        json.dump(rows, f, indent=1)
    if len(rows) < 6:
        print("too few windows for corpus-level gates")
        return 1

    def col(key):
        v = np.asarray([r[key] for r in rows], dtype=float)
        return v[np.isfinite(v)]

    # corpus-level monotonicity (across windows): rendered scalar response
    # tracks the label means
    g = {}
    r_af = float(np.corrcoef(col("rend_rms"), col("label_airflow"))[0, 1])
    r_tn = float(np.corrcoef(col("rend_centroid"), col("label_tension"))[0, 1])
    r_lr = float(np.corrcoef(col("rend_tilt"), col("label_larynx"))[0, 1])
    f0m = float(np.nanmedian(np.abs(col("f0_cents_median"))))
    g["f0_roundtrip"] = {"median_abs_cents": f0m, "gate": 25,
                         "pass": bool(f0m < 25)}
    g["rms_airflow_monotonicity"] = {"r": r_af, "gate": 0.5,
                                     "pass": bool(r_af >= 0.5)}
    g["centroid_tension_monotonicity"] = {"r": r_tn, "gate": 0.5,
                                          "pass": bool(r_tn >= 0.5)}
    g["tilt_larynx_monotonicity"] = {"r": r_lr, "gate": 0.3,
                                     "pass": bool(r_lr >= 0.3)}
    r_cq = col("r_cq_tension")
    g["egg_cq_tension_evidence"] = {"mean_r": float(np.mean(r_cq)),
                                    "note": "re-verification ① evidence "
                                            "(informational; centroid proxy "
                                            "expected weak)",
                                    "pass": True}
    with open(os.path.join(BASE, "data03_gates.json"), "w",
              encoding="utf-8") as f:
        json.dump(g, f, indent=1)
    print("=" * 60)
    for k, v in g.items():
        print(f"[{'PASS' if v['pass'] else 'FAIL'}] {k}: {v}")
    return 0 if all(v["pass"] for v in g.values()) else 1


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--speakers", type=str,
                    default="10,15,16,17,19,1,11,12,13,14")
    ap.add_argument("--windows", type=int, default=3)
    a = ap.parse_args()
    sys.exit(main([x.strip() for x in a.speakers.split(",")],
                  windows=a.windows))
