"""Check if DSS rendering is deterministic: re-render the same pair N times
and compare outputs.

Also measures 'beep' energy in quiet regions to quantify the artifact.
"""
import os, sys, json, hashlib
import numpy as np
from scipy.io import wavfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(os.path.dirname(BASE)))
from dss_control_stream import StreamRenderer

SR = 16000
FPS = 100


def load_ctl(json_path):
    with open(json_path, encoding="utf-8") as f:
        doc = json.load(f)
    ctl = np.array(doc["controls"], dtype=np.float64)
    f0 = np.clip(ctl[:, 0], 60, 1200)
    return f0, ctl


def render_from_ctl(f0, ctl, seed=123):
    class _Engine:
        sample_rate = SR
        glottal = None

    f0c = np.clip(f0, 60, 1200)
    p = {
        "tension": float(np.nanmean(ctl[:, 1])),
        "airflow": float(np.nanmean(ctl[:, 2])),
        "larynx": float(np.nanmean(ctl[:, 3])),
        "omega_frac": float(np.clip(
            (np.nanmean(ctl[:, 4]) - 0.0785) / 1.0996, 0, 1)),
        "attack": float(np.nanmean(ctl[:, 5])),
    }
    renderer = StreamRenderer(_Engine(), seed=seed)
    n_samples = len(f0c) * (SR // FPS)
    idxs = np.linspace(0, len(f0c) - 1, n_samples)
    f0_s = np.interp(idxs, np.arange(len(f0c)), f0c)
    y = renderer.render(f0_s, p, length=n_samples)
    return y


def measure_quiet_beeps(y, sr=SR, frame_ms=20):
    """Find frames where energy is low but has spurious peaks (beeps)."""
    fr = int(sr * frame_ms / 1000)
    n_frames = len(y) // fr
    frames = y[:n_frames * fr].reshape(n_frames, fr)
    rms = np.sqrt((frames ** 2).mean(axis=1))

    # quiet frames: RMS < 10th percentile
    thr = np.percentile(rms, 10)
    quiet_mask = rms < max(thr, 1e-4)

    # in quiet frames, check for high peak-to-RMS ratio (beep signature)
    peak = np.abs(frames).max(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        crest = np.where(rms > 1e-8, peak / rms, 0)

    # beep = quiet frame with crest factor > 3 (spurious spike in silence)
    beep_frames = quiet_mask & (crest > 3.0)
    n_beep = beep_frames.sum()
    total_quiet = quiet_mask.sum()

    return {
        "total_frames": n_frames,
        "quiet_frames": int(total_quiet),
        "beep_frames": int(n_beep),
        "beep_ratio": float(n_beep / max(total_quiet, 1)),
        "mean_rms_quiet": float(rms[quiet_mask].mean()) if quiet_mask.any() else 0,
        "mean_crest_quiet": float(crest[quiet_mask].mean()) if quiet_mask.any() else 0,
    }


def main():
    ann_dir = os.path.join(BASE, "data02_out_opensinger", "ann")
    jsons = sorted([f for f in os.listdir(ann_dir) if f.endswith(".json")])
    # sample 20 pairs spread across the corpus
    step = max(1, len(jsons) // 20)
    sample = jsons[::step][:20]

    N_RENDERS = 5
    results = []

    for jf in sample:
        f0, ctl = load_ctl(os.path.join(ann_dir, jf))
        renders = []
        for k in range(N_RENDERS):
            y = render_from_ctl(f0, ctl, seed=123)
            renders.append(y)

        # check determinism: all renders should be identical
        ref = renders[0]
        is_deterministic = all(np.array_equal(ref, r) for r in renders[1:])

        # check for beeps
        beep_info = measure_quiet_beeps(ref)

        # also check: does the existing DSS wav match a fresh render?
        dss_path = os.path.join(BASE, "data02_out_opensinger", "dss",
                                jf.replace(".json", ".wav"))
        if os.path.exists(dss_path):
            _, existing = wavfile.read(dss_path)
            existing = existing.astype(np.float64) / 32767
            min_len = min(len(ref), len(existing))
            match = np.allclose(ref[:min_len], existing[:min_len], atol=1e-4)
            max_diff = float(np.abs(ref[:min_len] - existing[:min_len]).max())
        else:
            match = None
            max_diff = None

        pair_name = jf.replace(".json", "")
        results.append({
            "pair": pair_name,
            "deterministic": is_deterministic,
            "matches_existing": match,
            "max_diff_vs_existing": max_diff,
            "beeps": beep_info,
        })
        status = "DET" if is_deterministic else "NON-DET"
        beep_str = f"beep:{beep_info['beep_frames']}/{beep_info['quiet_frames']}"
        match_str = f"match:{match} diff:{max_diff:.6f}" if match is not None else "no existing"
        print(f"  {pair_name}: {status} | {beep_str} | {match_str}")

    # summary
    n_det = sum(1 for r in results if r["deterministic"])
    n_match = sum(1 for r in results if r["matches_existing"] is True)
    n_beep = sum(1 for r in results if r["beeps"]["beep_frames"] > 0)
    print(f"\n=== Summary ===")
    print(f"Pairs tested: {len(results)}")
    print(f"Deterministic (same seed): {n_det}/{len(results)}")
    print(f"Matches existing DSS wav: {n_match}/{len(results)}")
    print(f"Have beep artifacts: {n_beep}/{len(results)}")
    print(f"Avg beep frames per pair: {np.mean([r['beeps']['beep_frames'] for r in results]):.1f}")


if __name__ == "__main__":
    main()
