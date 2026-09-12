"""Characterize beep artifacts: position, correlation with real envelope,
and spurious-sound fraction in quiet regions."""
import os, json, sys
import numpy as np
from scipy.io import wavfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from dss_control_stream import StreamRenderer

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
FPS = 100


def analyze(ann, real):
    with open(ann, encoding="utf-8") as f:
        doc = json.load(f)
    ctl = np.array(doc["controls"], dtype=np.float64)
    f0 = np.clip(ctl[:, 0], 60, 1200)

    class _Engine:
        sample_rate = SR
        glottal = None

    p = {
        "tension": float(np.nanmean(ctl[:, 1])),
        "airflow": float(np.nanmean(ctl[:, 2])),
        "larynx": float(np.nanmean(ctl[:, 3])),
        "omega_frac": float(np.clip((np.nanmean(ctl[:, 4]) - 0.0785) / 1.0996, 0, 1)),
        "attack": float(np.nanmean(ctl[:, 5])),
    }
    r = StreamRenderer(_Engine(), seed=123)
    n = len(f0) * (SR // FPS)
    idxs = np.linspace(0, len(f0) - 1, n)
    y = r.render(np.interp(idxs, np.arange(len(f0)), f0), p, length=n)

    # beep detection in 20ms frames
    fr = SR // 50
    nf = len(y) // fr
    frm = y[:nf * fr].reshape(nf, fr)
    rms = np.sqrt((frm ** 2).mean(axis=1))
    peak = np.abs(frm).max(axis=1)
    crest = np.where(rms > 1e-8, peak / rms, 0)
    quiet = rms < max(np.percentile(rms, 10), 1e-4)
    beeps = quiet & (crest > 3.0)
    beep_pos = np.where(beeps)[0]

    # envelope correlation with real (80ms frames)
    sr_r, d = wavfile.read(real)
    d = d.astype(np.float64)
    if d.ndim > 1:
        d = d.mean(axis=1)
    d /= np.abs(d).max() + 1e-9
    nl = min(len(d), n)
    frl = SR // 12  # ~83ms frames
    nrl = nl // frl
    rrms = np.sqrt((d[:nrl * frl].reshape(nrl, frl) ** 2).mean(axis=1))
    drms = np.sqrt((y[:nrl * frl].reshape(nrl, frl) ** 2).mean(axis=1))
    m = min(len(rrms), len(drms))
    corr = float(np.corrcoef(rrms[:m], drms[:m])[0, 1])

    # spurious sound: real quiet but DSS loud
    real_low = rrms[:m] < np.percentile(rrms[:m], 30)
    dss_loud = drms[:m] > np.percentile(drms[:m], 50)
    spur = float((real_low & dss_loud).mean())

    return len(beep_pos), corr, spur


def main():
    ann_dir = os.path.join(BASE, "data02_out_opensinger", "ann")
    real_dir = os.path.join(BASE, "data02_out_opensinger", "real")
    jfs = sorted([f for f in os.listdir(ann_dir) if f.endswith(".json")])
    step = max(1, len(jfs) // 15)
    sample = jfs[::step][:15]

    print(f"{'pair':<32} {'beeps':>5}  {'env-corr':>8}  {'spurious%':>9}  beep_pos_t")
    all_beep_pos = []
    for jf in sample:
        ann = os.path.join(ann_dir, jf)
        real = os.path.join(real_dir, jf.replace(".json", ".wav"))
        if not os.path.exists(real):
            continue
        nb, corr, spur = analyze(ann, real)
        # beep positions as time
        all_beep_pos.append(nb)
        print(f"{jf[:30]:<32} {nb:^5}  {corr:.3f}    {100*spur:>6.0f}%")

    import numpy as np
    a = np.array(all_beep_pos)
    print(f"\nsum beeps: {a.sum()}  mean env-corr across set: computed above")


if __name__ == "__main__":
    main()