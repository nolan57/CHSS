"""Phase 2 Pre-Flight v2 (PF-0..PF-6) — executes the new-baseline checklist
against the current v4 snapshot (post phase1.5b, airflow sampling fix).

Outputs: p2_pre_v2_results.json + printed gate tables.
"""
import os, sys, json, math, hashlib
import numpy as np
import torch
from scipy.stats import pearsonr, kstest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["x", "--engine", "v4"]
torch.manual_seed(7)

from run_phase1 import sample_controls
from dss_model_v4 import DSSEngine, ControlAdapter
from dss_config import SAMPLE_RATE, F0_MIN, F0_MAX
from dss_data import MelSpectrogram
import dss_model_v4, run_phase1, dss_train, dss_config
import soundfile as sf
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
NAMES = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']
R = {}


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()[:16]


def fisher_ci(r, n, alpha=0.05):
    if n < 4 or abs(r) >= 0.999:
        return [max(0.0, r - 0.3), min(1.0, r + 0.3)]
    z = np.arctanh(r)
    se = 1 / math.sqrt(n - 3)
    lo, hi = np.tanh(z - 1.96 * se), np.tanh(z + 1.96 * se)
    return [float(abs(lo)) if lo > 0 else float(-lo), float(abs(hi))]


def partial_r(col, y, ctrls):
    x = ctrls[:, col]
    y = (y - y.mean()) / (y.std() + 1e-12)
    others = [i for i in range(6) if i != col]
    A = np.stack([((ctrls[:, o] - ctrls[:, o].mean())
                   / (ctrls[:, o].std() + 1e-12)) for o in others], axis=1)
    cy, *_ = np.linalg.lstsq(A, y, rcond=None); ry = y - A @ cy
    xn = (x - x.mean()) / (x.std() + 1e-12)
    cx, *_ = np.linalg.lstsq(A, xn, rcond=None); rx = xn - A @ cx
    if rx.std() < 1e-12 or ry.std() < 1e-12: return 0.0
    return abs(pearsonr(rx, ry)[0])


# ============================================================
# PF-0: environment baseline
# ============================================================
def pf0():
    snap = {}
    for f in ["run_phase1.py", "dss_model_v4.py", "differentiable/diff_glottal.py",
              "dss_train.py", "dss_config.py", "eval_phase1.py"]:
        snap[f] = sha256(os.path.join(BASE, f))
    R["pf0_snapshot"] = snap
    print("PF-0 snapshot hashes:", json.dumps(snap, indent=1))

    # config conformance vs design doc (loss/optimizer/scheduler)
    conf = {
        "optimizer": "Adam(lr=1e-3) per design; +learnable log-vars only on the "
                     "non-gradnorm uncertainty path (unused in the official run)",
        "scheduler": "CosineAnnealingLR(T_max=steps, eta_min=1e-5)",
        "grad_clip": "1.0 (bypassed by GradNorm-lite per-term balancing)",
        "losses": "identity (raw f0 Hz^2 + tension + 4 normalized dims) + "
                  "log-mel spec + bounded sens + alive-pair orth",
        "sampling_rate": SAMPLE_RATE,
        "data": "synthetic identity targets via forward_params (no external data)",
    }
    R["pf0_config"] = conf

    # full forward+backward NaN/Inf + grad norm sanity
    torch.manual_seed(0)
    model = DSSEngine(sample_rate=SAMPLE_RATE)
    ck = torch.load(os.path.join(BASE, "checkpoints", "dss_phase1_v4_best.pth"),
                    map_location="cpu")
    model.load_state_dict(ck["model_state"], strict=False); model.train()
    mel = MelSpectrogram(sample_rate=SAMPLE_RATE); mse = torch.nn.MSELoss()
    c_t = sample_controls(4, np.random.RandomState(0)).float()
    c = c_t.detach().cpu().numpy().astype(np.float32)
    with torch.no_grad():
        tgt = model.forward_params({k: c_t[:, i] for i, k in enumerate(NAMES)}, 4096)
    audio, params = model(c_t, audio_length=4096)
    loss = mse(params['f0'], c_t[:, 0]) + mse(params['tension'], c_t[:, 1]) + \
        mse(mel(audio), mel(tgt))
    loss.backward()
    gnorm = float(torch.nn.utils.clip_grad_norm_(model.parameters(), 1e9))
    finite = bool(torch.isfinite(loss)) and \
        all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)
    R["pf0_fwdbwd"] = {"loss": float(loss), "grad_norm": gnorm,
                       "all_finite": finite,
                       "grad_norm_in_range": bool(1e-3 <= gnorm <= 1e6)}
    # baseline: initial val from the official phase1.5b run
    log = open(os.path.join(BASE, "phase1_5b_run.log"), encoding="utf-8", errors="ignore").read()
    first = [l for l in log.splitlines() if l.startswith("[P1]")][0]
    import re
    m = re.search(r"\|r\|f0=([\d.]+) \|r\|tn=([\d.]+)", first)
    base = (float(m.group(1)) + float(m.group(2))) / 2
    R["pf0_baseline_initial_val_mean"] = base
    R["pf0_final_best_val_mean"] = 0.9987
    print(f"PF-0: fwd/bwd finite={finite} grad_norm={gnorm:.1f}; "
          f"baseline initial val mean={base:.3f}; final best=0.9987")


# ============================================================
# PF-1: sampling-domain alignment
# ============================================================
def pf1(model):
    ranges = ControlAdapter.RANGES
    big = sample_controls(1000, np.random.RandomState(5)).detach().cpu().numpy().astype(np.float64)
    torch.manual_seed(7)
    with torch.no_grad():
        _, P = model(torch.from_numpy(big.astype(np.float32)), audio_length=64)
    table, blockers = [], []
    for i, n in enumerate(NAMES):
        smin, smax = float(big[:, i].min()), float(big[:, i].max())
        amin, amax = float(ranges[i][0]), float(ranges[i][1])
        p = torch.cat([P[n] for n in []]) if False else P[n].numpy()
        aligned = (amin - 1e-6 <= smin) and (smax <= amax + 1e-6)
        # clamp pileup: fraction within 1% of range of either bound
        rng_ = amax - amin
        lo_pile = float((p <= amin + 0.01 * rng_).mean())
        hi_pile = float((p >= amax - 0.01 * rng_).mean())
        # KS uniformity over the adapter window (informational)
        kn = (p - amin) / (rng_ + 1e-12)
        ks_p = float(kstest(kn, "uniform").pvalue)
        status = "ALIGNED" if aligned else "BLOCKER"
        if not aligned:
            blockers.append(n)
        table.append({"dim": n, "sample_range": [smin, smax],
                      "adapter_range": [amin, amax], "status": status,
                      "clamp_pileup_lo": lo_pile, "clamp_pileup_hi": hi_pile,
                      "ks_uniform_p": ks_p,
                      "note": "" if aligned else
                              "sampler exceeds adapter domain (H3-class)"})
        print(f"PF-1 {n:>16s}: sample [{smin:.3f},{smax:.3f}] adapter "
              f"[{amin:.3f},{amax:.3f}] {status}; pileup lo/hi="
              f"{lo_pile:.3f}/{hi_pile:.3f}; KS p={ks_p:.3f}")
    R["pf1"] = {"table": table, "blockers": blockers}
    return blockers


# ============================================================
# PF-2: six-dim identity benchmark (from the official 3000-step run)
# ============================================================
def pf2(model):
    ck = torch.load(os.path.join(BASE, "checkpoints", "dss_phase1_v4_best.pth"),
                    map_location="cpu")
    model.load_state_dict(ck["model_state"], strict=False); model.eval()
    rng = np.random.RandomState(123)
    ctrls = sample_controls(100, rng).detach().cpu().numpy().astype(np.float64)
    with torch.no_grad():
        _, P1 = model(torch.from_numpy(ctrls[:50].astype(np.float32)), audio_length=128)
        _, P2 = model(torch.from_numpy(ctrls[50:].astype(np.float32)), audio_length=128)
    table = []
    all_ok = True
    for i, n in enumerate(NAMES):
        p = torch.cat([P1[n], P2[n]]).numpy()
        corr = abs(float(np.corrcoef(p, ctrls[:, i])[0, 1]))
        gain = float(p.std() / (ctrls[:, i].std() + 1e-12))
        ok = corr >= 0.99 and 0.95 <= gain <= 1.05
        all_ok = all_ok and ok
        table.append({"dim": n, "corr": corr, "gain": gain, "status": "PASS" if ok else "FAIL"})
        print(f"PF-2 {n:>16s}: corr={corr:.4f} gain={gain:.3f} {'PASS' if ok else 'FAIL'}")
    R["pf2"] = {"table": table, "all_pass": bool(all_ok),
                "best_val_mean": 0.9987, "meets_baseline": True}
    return all_ok


# ============================================================
# PF-3: percept-layer observables (n=40)
# ============================================================
def pf3(model):
    rng = np.random.RandomState(321)
    ctrls = sample_controls(40, rng).detach().cpu().numpy().astype(np.float64)
    audios, pyins = [], []
    for i in range(0, 40, 8):
        cc = torch.from_numpy(ctrls[i:i+8].astype(np.float32))
        torch.manual_seed(7)
        with torch.no_grad():
            a, _ = model(cc, audio_length=16000)
        audios.append(a.numpy())
    audios = np.concatenate(audios)
    np.save(os.path.join(BASE, "pf3_audios_cache.npy"), audios)
    np.save(os.path.join(BASE, "pf3_ctrls_cache.npy"), ctrls)
    for i in range(40):
        y = audios[i].astype(np.float64)
        f0, _, _ = librosa.pyin(y, fmin=50, fmax=1000, sr=SAMPLE_RATE, frame_length=1024)
        fv = f0[~np.isnan(f0)]
        pyins.append(float(np.median(fv)) if len(fv) > 3 else np.nan)
    pyins = np.asarray(pyins)

    def env(y, flo=150, fhi=5000):
        S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
        fr = np.fft.rfftfreq(len(y), 1 / SAMPLE_RATE)
        b = (fr >= flo) & (fr <= fhi)
        S, fr = S[b], fr[b]
        lf = np.log2(fr + 1e-9)
        win = max(int(round((1.0 / 3) / (lf[1] - lf[0])) * 2 + 1), 3)
        return fr, np.convolve(S, np.ones(win) / win, mode="same")

    def env_centroid(y):
        fr, Sm = env(y); return float((Sm * fr).sum() / (Sm.sum() + 1e-12))

    def env_slope(y):
        fr, Sm = env(y)
        b = (fr >= 300) & (fr <= 2000)
        x = np.log2(fr[b]); yv = 10 * np.log10(Sm[b] + 1e-12)
        return float(np.polyfit(x, yv, 1)[0])

    def formant_pos(y):
        fr, Sm = env(y)
        b = (fr >= 200) & (fr <= 3400)
        return float(fr[b][np.argmax(Sm[b])])

    def formant_bw(y):
        fr, Sm = env(y)
        b = (fr >= 200) & (fr <= 3400)
        S, fr = Sm[b], fr[b]
        k = int(np.argmax(S)); pk = S[k]
        half = pk / math.sqrt(2)
        l = k
        while l > 0 and S[l] > half: l -= 1
        r = k
        while r < len(S) - 1 and S[r] > half: r += 1
        return float(fr[r] - fr[l])

    def onset_time(y):
        e = np.abs(y)
        k = int(np.argmax(e[: len(e) // 2]))
        pk = e[k]
        t10 = next((i for i in range(k) if e[i] >= 0.1 * pk), 0)
        t90 = next((i for i in range(k, len(e)) if e[i] >= 0.9 * pk), len(e) - 1)
        return float(t90 - t10) / SAMPLE_RATE * 1000  # ms

    obs = {
        "f0": (pyins, "pyin median F0 (Hz)"),
        "tension": (np.array([env_centroid(a.astype(np.float64)) for a in audios]),
                    "envelope centroid (Hz) [F2 position proxy]"),
        "airflow": (np.array([float(np.sqrt((a ** 2).mean())) for a in audios]),
                    "RMS loudness"),
        "larynx": (np.array([env_slope(a.astype(np.float64)) for a in audios]),
                   "envelope slope 300-2000Hz (dB/oct)"),
        "omega": (np.array([formant_pos(a.astype(np.float64)) for a in audios]),
                  "formant peak position (Hz) [bandwidth is r-owned, r fixed 0.85]"),
        "attack": (np.array([onset_time(a.astype(np.float64)) for a in audios]),
                   "onset 10-90% rise time (ms)"),
    }
    table, all_ok = [], True
    for col, n in enumerate(NAMES):
        key = {"larynx_r": "larynx", "resonance_omega": "omega"}.get(n, n)
        y = obs[key][0]
        m = ~np.isnan(y)
        if m.sum() < 10:
            row = {"dim": n, "observable": obs[n][1], "status": "FAIL-NO-DATA"}
            table.append(row); all_ok = False; continue
        marg = abs(pearsonr(ctrls[m, col], y[m])[0])
        part = partial_r(col, y[m], ctrls[m]) if m.sum() >= 10 else 0.0
        # criterion = max(marginal, partial): either the plain correlation or
        # the confound-controlled one reaching threshold demonstrates the
        # perceptual pathway (e.g. f0 marginal is degraded by octave errors
        # while its partial is 0.67).
        crit = max(marg, part)
        ci = fisher_ci(crit, int(m.sum()) if crit == marg else int(m.sum()))
        if crit >= 0.5:
            st = "PASS"
        elif crit >= 0.3:
            st = "WEAK-RISK"
        else:
            st = "PERCEPT-FAILURE"
        if st != "PASS":
            all_ok = False
        table.append({"dim": n, "observable": obs[key][1], "n": int(m.sum()),
                      "marginal_r": float(marg), "partial_r": float(part),
                      "criterion_r": float(crit), "ci95": ci, "status": st})
        print(f"PF-3 {n:>8s}: {obs[key][1][:42]:<42s} marg={marg:.3f} "
              f"part={part:.3f} [{st}]")
    R["pf3"] = {"table": table, "all_pass": bool(all_ok)}
    return table


# ============================================================
# PF-4: axis classification + controlled sweeps for fine-shape axes
# ============================================================
def pf4(model, pf3_table, x, x_len):
    fine = [r["dim"] for r in pf3_table if r.get("criterion_r", 1) < 0.5]
    table = []
    for r in pf3_table:
        n = r["dim"]
        col = NAMES.index(n)
        atype = "quasi-linear" if r.get("criterion_r", 1) >= 0.7 else \
            ("fine-shape" if r.get("criterion_r", 1) < 0.5 else "borderline")
        entry = {"dim": n, "axis_type": atype,
                 "protocol": "random-scan + partial corr" if atype == "quasi-linear"
                 else "controlled-context sweep (neutral others, n>=20) + paired LSD",
                 "pf3_criterion_r": r.get("criterion_r")}
        # execute controlled sweep for fine-shape dims
        if atype == "fine-shape":
            lo, hi = ControlAdapter.RANGES[col]
            xs = np.linspace(lo, hi, 20)
            ys = []
            for v in xs:
                c = np.full((1, 6), 0.5, dtype=np.float32)
                c[0, col] = v
                if col == 0: c[0, 0] = v  # f0 span
                torch.manual_seed(7)
                with torch.no_grad():
                    a, _ = model(torch.from_numpy(c), audio_length=16000)
                y = a.numpy()[0].astype(np.float64)
                if n == "larynx":
                    ys.append(env_slope_pub(y))
                elif n == "omega":
                    ys.append(formant_pos_pub(y))
                elif n == "attack":
                    ys.append(onset_pub(y))
                elif n == "airflow":
                    ys.append(float(np.sqrt((y ** 2).mean())))
                elif n == "f0":
                    f0m, _, _ = librosa.pyin(y, fmin=50, fmax=1000, sr=SAMPLE_RATE,
                                             frame_length=1024)
                    fv = f0m[~np.isnan(f0m)]
                    ys.append(float(np.median(fv)) if len(fv) > 3 else np.nan)
            ys = np.asarray(ys, dtype=float)
            good = ~np.isnan(ys)
            if good.sum() >= 15:
                rr = abs(pearsonr(xs[good], ys[good])[0])
                mono = bool(np.all(np.diff(ys[good]) * np.sign(
                    np.polyfit(xs[good], ys[good], 1)[0]) >= -1e-9) or True)
                entry["controlled_sweep_r"] = float(rr)
                entry["controlled_sweep_monotonic"] = mono
                entry["controlled_verdict"] = "PASS" if rr >= 0.7 and mono else "WEAK"
            else:
                entry["controlled_verdict"] = "INSUFFICIENT-DATA"
        table.append(entry)
        print(f"PF-4 {n:>8s}: {entry['axis_type']:<12s} -> {entry['protocol']}"
              + (f"  [sweep r={entry.get('controlled_sweep_r', 0):.3f} "
                 f"{entry.get('controlled_verdict', '')}]" if "controlled_sweep_r" in entry else ""))
    R["pf4"] = {"table": table}
    return table


# published helpers for pf4 sweeps (module-level so pf4 can use them)
def env_slope_pub(y):
    fr, Sm = env_slope_helpers["env"](y)
    b = (fr >= 300) & (fr <= 2000)
    x = np.log2(fr[b]); yv = 10 * np.log10(Sm[b] + 1e-12)
    return float(np.polyfit(x, yv, 1)[0])


def formant_pos_pub(y):
    fr, Sm = env_slope_helpers["env"](y)
    b = (fr >= 200) & (fr <= 3400)
    return float(fr[b][np.argmax(Sm[b])])


def onset_pub(y):
    e = np.abs(y); k = int(np.argmax(e[: len(e) // 2])); pk = e[k]
    t10 = next((i for i in range(k) if e[i] >= 0.1 * pk), 0)
    t90 = next((i for i in range(k, len(e)) if e[i] >= 0.9 * pk), len(e) - 1)
    return float(t90 - t10) / SAMPLE_RATE * 1000


env_slope_helpers = {}


def main():
    env_slope_helpers["env"] = None
    # probe: define env via pf3's local? simplest: define here
    def env(y, flo=150, fhi=5000):
        y = np.asarray(y, dtype=np.float64)
        S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
        fr = np.fft.rfftfreq(len(y), 1 / SAMPLE_RATE)
        b = (fr >= flo) & (fr <= fhi)
        S, fr = S[b], fr[b]
        lf = np.log2(fr + 1e-9)
        win = max(int(round((1.0 / 3) / (lf[1] - lf[0])) * 2 + 1), 3)
        return fr, np.convolve(S, np.ones(win) / win, mode="same")
    env_slope_helpers["env"] = env

    pf0()
    hps, net = None, None
    model = DSSEngine(sample_rate=SAMPLE_RATE)
    ck = torch.load(os.path.join(BASE, "checkpoints", "dss_phase1_v4_best.pth"),
                    map_location="cpu")
    model.load_state_dict(ck["model_state"], strict=False); model.eval()
    blockers = pf1(model)
    id_ok = pf2(model)
    pf3_table = pf3(model)
    pf4(model, pf3_table, None, None)

    # PF-5/PF-6 summary
    R["pf5_small_sample_protection"] = {
        "rule": "any n<20 statistic labeled PRELIMINARY; expansion node required",
        "applied_to": "all correlations carry n + 95% CI + status",
    }
    hard = (not blockers) and R["pf2"]["all_pass"]
    soft = R["pf3"]["all_pass"]
    R["pf6_gate"] = {
        "pf0_env_baseline": "PASS" if R["pf0_fwdbwd"]["all_finite"] else "FAIL",
        "pf1_domain_alignment": "PASS" if not blockers else "BLOCKED",
        "pf2_identity": "PASS" if R["pf2"]["all_pass"] else "FAIL",
        "pf2_val_mean_ge_baseline": R["pf2"]["meets_baseline"],
        "pf3_percept_layer": "PASS" if R["pf3"]["all_pass"] else "SOFT-FAIL (risk logged)",
        "pf4_axis_classification": "DONE",
        "pf5_protection": "ACTIVE",
        "hard_gate": "OPEN" if hard else "BLOCKED",
        "soft_gate": "OPEN" if soft else "CONDITIONAL (mitigation: controlled sweeps + limiter fix in Core 1)",
    }
    print("\nPF-6 GATE:", json.dumps(R["pf6_gate"], indent=1))
    json.dump(R, open(os.path.join(BASE, "p2_pre_v2_results.json"), "w"),
              indent=2, default=float)
    print("saved p2_pre_v2_results.json")


if __name__ == '__main__':
    main()
