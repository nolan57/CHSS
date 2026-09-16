"""DATA-03 / V4.0-C1: waveguide corpus re-render (OpenSinger + OpenCPOP).

Re-renders the parallel corpus with the V4.0 tract waveguide instead of the v3
formant `StreamRenderer`:

    controls (6D, 100 fps)  ->  DirectControlMap (frozen, single-owner)
                             ->  BSpline geometry   (areas/damping, per frame)
                             ->  phase-continuous v6 LF glottal flow (16 kHz)
                             ->  batching 44-segment Kelly-Lochbaum waveguide
                                 (piecewise-constant tube per 10 ms frame)
                             ->  16 kHz engine timeline  ->  int16 wav

Control semantics (v0 observable column order, identical to data02b):
    [0] f0 Hz (nan -> 440 placeholder, mirrors v3 corpus)
    [1] tension  [2] airflow  [3] larynx  [4] omega  [5] attack
    airflow/attack columns of DirectControlMap.W are zero (A_GROUP), so they
    reach the LF source + output envelope but never the tract geometry.

Determinism: per-utterance LF breath-noise seeded from a stable hash of the
utterance id (numpy RandomState); float ops on CPU; self-check re-renders a
subset and compares sha256 byte-for-byte.

Gallates does not touch the v3 corpus: outputs live under a NEW root.

Usage:
  python data03_v40_waveguide_corpus.py --limit 50            # smoke
  python data03_v40_waveguide_corpus.py --full                # full corpus
  python data03_v40_waveguide_corpus.py --full --device cuda  # GPU batch
  python data03_v40_waveguide_corpus.py --dataset opensinger  # one dataset
"""
import os
import sys
import json
import glob
import hashlib
import time
import argparse
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).parent.parent.absolute()))

FPS = 100
SR = 16000
BASE = Path(__file__).parent.absolute()
OUT_ROOT = BASE / "data03_v40_out"
BLACKLIST_FILE = BASE / "s2_alignment_blacklist.txt"

VERSION = "DATA-03 V4.0-C1 waveguide v0"


# ── blacklist ───────────────────────────────────────────────────────────────
def load_blacklist():
    """Load S2 alignment blacklist (corpus, uid) set.
    Format per line: '<corpus>/<uid>.wav' (mirrors train_m6b)."""
    bl = set()
    if BLACKLIST_FILE.exists():
        with open(BLACKLIST_FILE, "r", encoding="utf-8", errors="replace") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                p = ln.replace("\\", "/")
                corpus = os.path.dirname(p) or "unknown"
                uid = os.path.splitext(os.path.basename(p))[0]
                bl.add((corpus, uid))
    return bl


# ── LF glottal flow (phase-continuous, differentiable-engine kinematics) ───
def lf_flow_continuous(f0_s, tension_s, airflow_s, omega_s, larynx_s,
                       attack_s, seed, sr=SR):
    """Phase-continuous LF volume velocity at 16 kHz (numpy, deterministic).

    Same parameter maps and DEV-1 continuity variant as
    `differentiable.diff_glottal.DifferentiableGlottalModel` (V4.0-A5), but
    driven with a per-sample f0 trajectory and a phase accumulator -- the
    corpus analogue of the v3 `StreamRenderer`, keeping glottal phase
    continuous across 10 ms control frames.
    """
    n = len(f0_s)
    f0 = np.clip(f0_s, 50.0, 1200.0)
    eps = 1e-6

    Ra = 0.1 + 0.4 * np.clip(tension_s, 0.0, 1.0)   # [0.1, 0.5]
    Re = 0.05 + 0.90 * np.clip(omega_s, 0.0, 1.0)   # [0.05, 0.95]
    Rk = 0.1 + 0.30 * np.clip(larynx_s, 0.0, 1.0)   # [0.1, 0.4]
    A0 = 0.5 + 0.50 * np.clip(airflow_s, 0.0, 1.0)  # [0.5, 1.0]

    phase = np.cumsum(f0 / sr) % 1.0

    Ra_c = np.clip(Ra, 0.05, 0.95)
    Re_c = np.clip(Re, 0.01, 0.99)
    Rk_c = np.clip(Rk, 0.01, 0.5)
    A0_c = np.clip(A0, 0.1, 2.0)

    alpha = Re_c / (1.0 - Re_c + eps)
    open_mask = (phase <= Ra_c).astype(np.float64)
    s = np.sin(0.5 * np.pi * phase / Ra_c)
    s = np.clip(s, 0.0, None)
    u_open = A0_c * s * np.power(s + eps, alpha)
    tc = np.clip((phase - Ra_c) / (1.0 - Ra_c + eps), 0.0, 1.0)
    u_close = A0_c * np.exp(-Rk_c * tc) * (1.0 - tc)
    u_h = open_mask * u_open + (1.0 - open_mask) * u_close

    # breath noise (diff_glottal EMA lowpass, deterministic per utterance)
    rng = np.random.RandomState(int(seed))
    noise = rng.randn(n).astype(np.float64)
    cutoff = 4000.0
    rc = 1.0 / (2.0 * np.pi * cutoff)
    dt = 1.0 / sr
    alpha_ema = dt / (rc + dt)
    y = np.empty_like(noise)
    acc = noise[0]
    y[0] = acc
    for t in range(1, n):
        acc = (1.0 - alpha_ema) * acc + alpha_ema * noise[t]
        y[t] = acc

    # mix weights (diff_glottal _mix_weights, +4 harmonic offset, DEFECT-FIX)
    noise_logit = 2.0 * np.clip(attack_s, 0, 1) + 2.0 * np.clip(airflow_s, 0, 1)
    harmonic_logit = 4.0 - 2.0 * np.clip(attack_s, 0, 1) - 2.0 * np.clip(airflow_s, 0, 1)
    logits = np.stack([harmonic_logit, noise_logit], axis=-1)
    logits = logits - logits.max(axis=-1, keepdims=True)
    w = np.exp(logits)
    w /= w.sum(axis=-1, keepdims=True)
    u_g = w[:, 0] * u_h + w[:, 1] * y
    return u_g.astype(np.float32)


# ── utterance render ────────────────────────────────────────────────────────
def _stable_seed(uid):
    return int(hashlib.md5(uid.encode("utf-8")).hexdigest()[:8], 16)


def render_utterance(ctl, uid, device="cpu", wg=None, dcm=None):
    """Waveguide render of one utterance from its (T,6) control matrix.

    Returns the 16 kHz PCM float array of length T*SR//FPS (mirrors the v3
    corpus duration convention: len = n_frames * 160 samples).
    """
    import torch
    import torch.nn.functional as F
    from tract.waveguide import TractWaveguide
    from tract.direct_control import DirectControlMap
    from tract.source_interface import GLOTTAL_FLOW_GAIN

    if wg is None:
        wg = TractWaveguide()
    if dcm is None:
        dcm = DirectControlMap(vowel="a", seed=0)
    dcm.eval()

    ctl = np.asarray(ctl, dtype=np.float64)
    if ctl.ndim == 1:
        ctl = ctl[None]
    T = ctl.shape[0]
    n_lat = int(round(0.01 * wg.sample_rate))
    n_16k = int(round(0.01 * SR))

    # per-sample control trajectories (frame-constant -> sample)
    n_ut = T * n_16k
    xs = np.linspace(0, T - 1, n_ut)
    f0_s = np.interp(xs, np.arange(T), np.clip(ctl[:, 0], 50.0, 1200.0))
    headers = {}
    for j, key in enumerate(["tension", "airflow", "larynx_r", "omega", "attack"]):
        col = ctl[:, j + 1]
        headers[key] = np.interp(xs, np.arange(T), np.clip(col, 0.0, 1.0))

    seed = _stable_seed(uid)
    u_g = lf_flow_continuous(f0_s, headers["tension"], headers["airflow"],
                             headers["omega"], headers["larynx_r"],
                             headers["attack"], seed=seed)

    tensor_kw = dict(device=device, dtype=torch.float32)
    with torch.no_grad():
        cp = dcm.control_points(torch.as_tensor(ctl, **tensor_kw))     # (T,70)
        areas, damping = dcm.model(cp)                                 # (T,44),(T,44)

        # lattice-rate drive: resample each 160-sample 16k window -> n_lat
        w_in = torch.as_tensor(u_g.reshape(T, n_16k), **tensor_kw)[:, None]
        u_lat = F.interpolate(w_in, size=n_lat, mode="linear",
                              align_corners=False)[:, 0] * GLOTTAL_FLOW_GAIN

        p_lat = wg(areas, u_lat, damping=damping)                      # (T,n_lat)
        p16 = F.interpolate(p_lat[:, None], size=n_16k, mode="linear",
                            align_corners=False)[:, 0]                 # (T,160)
        y = p16.reshape(-1).cpu().numpy()

    # output stage (v3 amplitude calibration mirror): attack envelope +
    # RMS normalization with cap + tanh + airflow gain
    attack_s = headers["attack"]
    atk_n = max(int(float(np.mean(attack_s)) * SR), 1)
    envl = np.ones(len(y))
    envl[:atk_n] = np.linspace(0.0, 1.0, atk_n)
    y = y * envl
    e_cur = float(np.mean(y ** 2)) + 1e-12
    e_tar = (0.12 + 0.30 * float(np.mean(ctl[:, 2]))) ** 2
    gain = min(np.sqrt(e_tar / e_cur), 6.0)
    y = np.tanh(y * gain)
    y = y * (0.4 + 0.6 * float(np.mean(ctl[:, 2])))
    return y


def write_wav(path, data, retries=6):
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        try:
            wavfile.write(str(path), SR, (data * 32767).astype(np.int16))
            return
        except PermissionError:
            time.sleep(0.5 + attempt * 0.5)
    wavfile.write(str(path), SR, (data * 32767).astype(np.int16))


def sha256_file(path):
    h = hashlib.sha256()
    with open(str(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ── 6D extraction for OpenCPOP (v0 observables, mirrors data02b) ────────────
def _norm(x):
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


def autocorr_f0(wav_path, fps=FPS):
    """Autocorrelation f0 (data02b fallback path, no optional deps)."""
    from scipy.signal import resample_poly
    sr, y = wavfile.read(str(wav_path))
    y = y.astype(np.float64)
    if y.ndim > 1:
        y = y.mean(axis=1)
    g = np.gcd(sr, SR)
    y = resample_poly(y, SR // g, sr // g)
    n_frames = int(len(y) / SR * fps)
    frame = SR // fps
    f0 = np.full(n_frames, np.nan)
    for i in range(n_frames):
        x = y[i * frame:(i + 1) * frame]
        x = x - x.mean()
        rms = np.sqrt(np.mean(x ** 2))
        if rms < 0.01:
            continue
        acf = np.correlate(x, x, mode="full")
        acf = acf[len(acf) // 2:]
        acf[0] = 0
        min_lag = max(int(SR / 1200), 1)
        max_lag = int(SR / 60)
        if max_lag >= len(acf):
            max_lag = len(acf) - 1
        if min_lag >= max_lag:
            continue
        search = acf[min_lag:max_lag + 1]
        if search.size == 0 or search.max() < 0.1 * acf[0]:
            continue
        peak = np.argmax(search)
        lag = min_lag + peak
        f0[i] = SR / lag if lag > 0 else np.nan
    return f0


def extract_6d_from_audio(wav_path, fps=FPS):
    """6D controls (v0 observables) from a real 16k/44.1k wav (mirrors
    data02b_opensinger.extract_controls_v0)."""
    from scipy.signal import resample_poly, stft
    sr, y = wavfile.read(str(wav_path))
    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)
    g = np.gcd(sr, SR)
    y_16k = resample_poly(y, SR // g, sr // g)

    f0_track = autocorr_f0(wav_path, fps=fps)
    n = min(len(f0_track), len(y_16k) // (SR // fps))
    frame = SR // fps

    rms = np.array([np.sqrt(np.mean(y_16k[i * frame:(i + 1) * frame] ** 2))
                    for i in range(n)])

    f, t, Z = stft(y_16k[:n * frame], fs=SR, nperseg=1024, noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    idx = np.clip((t * fps).astype(int), 0, n - 1)
    cent = (f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12)
    cent = cent[idx][:n]

    f_lo = (f >= 200) & (f <= 400)
    f_hi = (f >= 1600) & (f <= 3200)
    tilt = np.log2((mag[f_hi].sum(0) + 1e-12) / (mag[f_lo].sum(0) + 1e-12))[idx]
    tilt = tilt[:n]

    f0 = f0_track[:n]
    d2 = np.diff(f0, 2)
    d2 = d2[np.isfinite(d2)]
    vib = float(np.std(d2)) if d2.size else 0.0
    omega = np.full(n, np.clip(vib / 8.0, 0, 1))

    d_rms = np.gradient(rms)
    attack = np.clip(_norm(d_rms) * 0.5 + 0.25, 0, 1)

    f0_col = np.clip(np.nan_to_num(f0, nan=440.0), 60, 1200)[:n]
    ctl = np.stack([f0_col, _norm(cent)[:n], _norm(rms)[:n],
                    _norm(tilt)[:n], omega[:n], attack[:n]], axis=1)
    return ctl, f0_track[:n]


# ── dataset loops ───────────────────────────────────────────────────────────
def iter_opensinger():
    ann_dir = BASE / "data02_out_opensinger" / "ann"
    for f in sorted(glob.glob(str(ann_dir / "*.json"))):
        uid = Path(f).stem
        with open(f, encoding="utf-8") as fh:
            a = json.load(fh)
        yield uid, a, np.asarray(a["controls"], dtype=np.float64)


def iter_opencpop():
    real_dir = BASE / "data02_out" / "real"
    ann_dir = BASE / "data02_out" / "ann"
    for f in sorted(glob.glob(str(real_dir / "*.wav"))):
        uid = Path(f).stem
        yield uid, f, ann_dir / (uid + ".json")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int, default=0, help="max pairs per dataset (0 = all)")
    ap.add_argument("--full", action="store_true", help="full corpus (no limit)")
    ap.add_argument("--dataset", choices=["opensinger", "opencpop", "both"], default="both")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--det-pairs", type=int, default=40,
                    help="how many rendered pairs to re-render for determinism")
    ap.add_argument("--jobs", type=int, default=0, help="torch threads (0 = default)")
    args = ap.parse_args()

    import torch
    if args.jobs:
        torch.set_num_threads(args.jobs)

    from tract.waveguide import TractWaveguide
    from tract.direct_control import DirectControlMap
    wg = TractWaveguide()
    dcm = DirectControlMap(vowel="a", seed=0)
    dcm.eval()

    blacklist = load_blacklist()
    print(f"[DATA-03] S2 blacklist loaded: {len(blacklist)} pairs", flush=True)
    print(f"[DATA-03] lattice rate = {wg.sample_rate:.0f} Hz; "
          f"lattice/frame = {int(round(0.01*wg.sample_rate))}", flush=True)

    PL = {}      # per-dataset manifest: uid -> {sha256, n, dur_s, ok}
    ERR = {}     # uid -> error message
    tried = {}   # per-dataset non-blacklisted render attempts
    skipped_bl = []
    det_report = {"version": VERSION, "checks": []}

    def run_dataset(name, items, mode):
        n_items = 0
        for it in items:
            if args.limit and n_items >= args.limit and not args.full:
                break
            n_items += 1
            if mode == "opensinger":
                uid, ann, ctl = it
            else:
                uid, real_path, ann_path = it
                if (mode, uid) in blacklist:
                    skipped_bl.append((mode, uid))
                    continue
                t0 = time.time()
                try:
                    ctl, f0_track = extract_6d_from_audio(str(real_path))
                    ann = json.load(open(ann_path, encoding="utf-8"))
                except Exception as e:
                    ERR[f"{mode}/{uid}"] = f"extract: {type(e).__name__}: {e}"
                    continue
            if (mode, uid) in blacklist:
                skipped_bl.append((mode, uid))
                continue

            if mode == "opencpop":
                try:
                    f0_fin = np.asarray(f0_track, dtype=np.float64)
                    ann = {
                        "utt_id": uid, "song": "opencpop", "gender": "woman",
                        "duration_s": round(len(ctl) / FPS, 3),
                        "n_frames": len(ctl), "phonemes": ann.get("phn", []),
                        "lyrics": ann.get("transcription", ""),
                        "f0_track": [float(x) if x == x else None
                                     for x in f0_fin],
                        "controls": ctl.tolist(),
                        "voiced_frames": int(np.isfinite(f0_fin).sum()),
                        "f0_median": float(np.nanmedian(f0_fin)) if (
                            np.isfinite(f0_fin).any()) else 0.0,
                    }
                except Exception as e:
                    ERR[f"{mode}/{uid}"] = f"ann: {type(e).__name__}: {e}"
                    continue

            tried[mode] = tried.get(mode, 0) + 1
            try:
                t0 = time.time()
                y = render_utterance(ctl, f"{mode}/{uid}", device=args.device,
                                     wg=wg, dcm=dcm)
                if not np.all(np.isfinite(y)):
                    raise ValueError("render produced non-finite samples")
                rms = float(np.sqrt(np.mean(y ** 2)))
                if not (rms > 1e-4):
                    raise ValueError(f"render silent (rms={rms:.2e})")
                p = OUT_ROOT / mode / "dss" / f"{uid}.wav"
                write_wav(p, y)
                PL.setdefault(mode, {})[uid] = {
                    "sha256": sha256_file(p),
                    "n": int(len(y)), "dur_s": round(len(y) / SR, 3),
                    "render_s": round(time.time() - t0, 2),
                }
            except Exception as e:
                ERR[f"{mode}/{uid}"] = f"render: {type(e).__name__}: {e}"
                continue

            if mode == "opensinger":
                pass
            else:
                aout = OUT_ROOT / mode / "ann" / f"{uid}.json"
                aout.parent.mkdir(parents=True, exist_ok=True)
                with open(aout, "w", encoding="utf-8") as fh:
                    json.dump(ann, fh, ensure_ascii=False)
            if (n_items % 250) == 0:
                print(f"[DATA-03] {mode} progress: {n_items} scanned, "
                      f"rendered {len(PL.get(mode, {}))}", flush=True)
        return n_items

    # determinism re-render helper
    def determinism_check(mode, n, device):
        keys = list(PL.get(mode, {}).keys())[:n]
        for uid in keys:
            try:
                if mode == "opensinger":
                    ann_path = BASE / "data02_out_opensinger" / "ann" / f"{uid}.json"
                    ctl = np.asarray(json.load(open(ann_path, encoding="utf-8"))[
                        "controls"], dtype=np.float64)
                    y = render_utterance(ctl, f"{mode}/{uid}", device=device,
                                         wg=wg, dcm=dcm)
                else:
                    a = json.load(open(OUT_ROOT / mode / "ann" / f"{uid}.json",
                                       encoding="utf-8"))
                    y = render_utterance(np.asarray(a["controls"],
                                                    dtype=np.float64),
                                         f"{mode}/{uid}", device=device,
                                         wg=wg, dcm=dcm)
                tmp = OUT_ROOT / "manifests" / f"_det_{mode}_{uid}.wav"
                tmp.parent.mkdir(parents=True, exist_ok=True)
                write_wav(tmp, y)
                h1 = PL[mode][uid]["sha256"]
                h2 = sha256_file(tmp)
                os.remove(tmp)
                det_report["checks"].append({"uid": uid, "identical": h1 == h2})
            except Exception as e:
                det_report["checks"].append({"uid": uid,
                                             "identical": False,
                                             "error": f"{type(e).__name__}: {e}"})

    t_start = time.time()

    if args.dataset in ("both", "opensinger"):
        n_os = run_dataset("opensinger", iter_opensinger(), "opensinger")

    if args.dataset in ("both", "opencpop"):
        n_oc = run_dataset("opencpop", iter_opencpop(), "opencpop")

    # determinism subset re-render (bit-level)
    for mode in PL:
        det_pairs = min(args.det_pairs, len(PL[mode]))
        determinism_check(mode, det_pairs, device=args.device)

    # ── manifests ──────────────────────────────────────────────────────────
    mf = OUT_ROOT / "manifests"
    mf.mkdir(parents=True, exist_ok=True)
    total_found = {}
    rendered = {}
    fails = {}
    for mode, mp in PL.items():
        total_found[mode] = n_os if mode == "opensinger" else n_oc
        rendered[mode] = len(mp)
        fails[mode] = len([k for k in ERR if k.startswith(mode + "/")])

    manifest = {
        "title": "DATA-03 V4.0-C1 waveguide corpus",
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": VERSION,
        "lattice_rate": float(wg.sample_rate),
        "fps": FPS, "sr": SR,
        "pipeline": "data03_v40_waveguide_corpus.py",
        "total_found": total_found,
        "tried_non_blacklisted": {k: tried.get(k, 0) for k in total_found},
        "rendered": rendered,
        "failed": fails,
        "blacklisted_skipped": len(skipped_bl),
        "duration_s": round(time.time() - t_start, 1),
        "determinism": det_report,
        "checksums": PL,
    }
    with open(mf / "batch_v40.json", "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    with open(mf / "errors.json", "w", encoding="utf-8") as fh:
        json.dump(ERR, fh, ensure_ascii=False, indent=1)

    # ── gate ───────────────────────────────────────────────────────────────
    ok = True
    for mode, mp in PL.items():
        tried_n = tried.get(mode, 0)
        success = len(mp) / max(tried_n, 1)
        print(f"[DATA-03-GATE] {mode}: rendered {len(mp)}/{tried_n} "
              f"({success*100:.2f}%)", flush=True)
        if success < 0.98:
            ok = False
            print(f"[DATA-03-GATE] FAIL: {mode} success {success*100:.2f}% < 98%")
    det_ok = True
    for c in det_report["checks"]:
        if not c["identical"]:
            det_ok = False
    print(f"[DATA-03-GATE] determinism: {sum(1 for c in det_report['checks'] if c['identical'])}"
          f"/{len(det_report['checks'])} byte-identical", flush=True)
    if not det_ok:
        ok = False
        print("[DATA-03-GATE] FAIL: determinism not bit-level")
    with open(mf / "gate.json", "w", encoding="utf-8") as fh:
        json.dump({"gate": "V4.0-C1", "pass": bool(ok),
                   "success_ge_0.98": ok and all(
                       len(v) / max(tried.get(k, 0), 1) >= 0.98
                       for k, v in PL.items()),
                   "determinism_100pct": det_ok}, fh, indent=1)
    print("[DATA-03-GATE] " + ("PASS 0" if ok else "FAIL"), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())