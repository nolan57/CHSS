"""V4.0-C3: Webster-PINN tract inversion verification.

Gates (WBS C3-T1):
    T1  Gaussian init   : geometry MLP default init finite, A in (AREA_LO, AREA_HI),
                           zeta >= 0.
    T2  Convergence      : for /a/, /i/, /u/ invert canonical transfer envelope;
                           LSD <= 4 dB per vowel; zeta within 10% of ZETA_REF.
    T3  PDE/BC residual  : FDTD(recovered) vs FDTD(canonical) envelope LSD <= 5 dB
                           (independent solver, A16-A class).
    T4  Pitch stability  : LF f0=180/200/220 Hz -> invert -> recovered geometry
                           pairwise FDTD-envelope LSD <= 3 dB + F1 drift < 10%.
    T5  Determinism      : two identical inversion runs bit-identical, all finite.
    T6  Grid invariance  : continuous geometry field sampled at N=44 vs N=88 ->
                           FDTD envelope LSD <= 3 dB + F1 drift < 5% (WBS grid change).

Artifacts:
    verify_v40_c3_pinn_inversion.py
    v40_c3_results.json
"""
import json, time, os, sys
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(__file__))

from tract.webster_pinn import (
    GeometryMLP, webster_lip_transfer, smooth_env_db, invert_vowel,
    ZETA_REF, AREA_LO, AREA_HI, L, C, RHO, GAMMA, R_LIP
)
from verify_v40_c2_tract_calibration import canonical_areas
from verify_v40_c4_fdtd_webster import (
    _staggered_step, _smooth_env, solve_vowel as c4_solve_vowel,
    chain_pressure_transfer as c4_chain
)

VOWELS = ("a", "i", "u")
FT_FINE = np.arange(150.0, 3951.0, 25.0)
FT_SUB  = np.arange(200.0, 3301.0, 50.0)


def _target_env(vowel):
    """Canonical transfer envelope (real-Robin convention) for a vowel."""
    agt = torch.tensor(canonical_areas(vowel), dtype=torch.float64)
    ft = torch.tensor(FT_FINE, dtype=torch.float64)
    H = webster_lip_transfer(agt, ft, zeta=torch.tensor(ZETA_REF, dtype=torch.float64))
    _, env = smooth_env_db(H.abs().numpy(), FT_FINE)
    return env


def _band_lsd(a, fa, b, fb, lo=200.0, hi=3300.0):
    s = np.linspace(lo, hi, 800)
    ea = np.interp(s, fa, a); eb = np.interp(s, fb, b)
    ea -= ea.mean(); eb -= eb.mean()
    return float(np.sqrt(np.mean((ea - eb) ** 2)))


def _fdtd_envelope(areas, freq_grid):
    """FDTD steady-state sweep -> band-normalised envelope (dB)."""
    N = len(areas)
    dx = L / N; dt = 0.5 * dx / C
    H = np.zeros(freq_grid.shape[0])
    for k, f in enumerate(freq_grid):
        n_cyc = 4 if f < 600.0 else 2
        n = int(round(n_cyc / f / dt))
        t = np.arange(n) * dt
        p = np.zeros(N); U = np.zeros(N + 1); resp = np.zeros(n)
        for s in range(n):
            resp[s] = _staggered_step(p, U, areas, dt, dx, GAMMA, C, RHO,
                                      np.cos(2.0 * np.pi * f * t[s]))
        use = n - n // n_cyc
        t_last = t[use:]
        H[k] = np.abs(np.mean(resp[use:] * np.exp(-2j * np.pi * f * t_last))) * 2.0
    return _smooth_env(20.0 * np.log10(H + 1e-12), freq_grid[1] - freq_grid[0])


def _chain_envelope(areas, freq_grid):
    """Chain transfer envelope (numpy, independent of torch code)."""
    H = c4_chain(areas, freq_grid)
    return _smooth_env(20.0 * np.log10(H + 1e-12), freq_grid[1] - freq_grid[0])


def _lf_envelope(vowel, f0=200.0, duration=0.5):
    """LF-voiced render -> smooth spectral envelope (dB)."""
    from tract.source_interface import render_engine_16k
    areas = np.asarray(canonical_areas(vowel), dtype=np.float32)
    areas_t = torch.tensor(areas).unsqueeze(0)
    p16, _, _ = render_engine_16k(areas_t, f0=f0, duration=duration)
    p = p16[0].detach().numpy()
    N = len(p)
    spec = np.fft.rfft(p)
    freqs = np.fft.rfftfreq(N, 1.0 / 16000.0)
    mag = np.abs(spec)
    _, env = smooth_env_db(mag, freqs, sm_hz=30.0, lo=100.0, hi=4000.0)
    return freqs, env


# ── T1: Gaussian initialization ─────────────────────────────────────────────
def gate_t1_gaussian_init():
    geom = GeometryMLP(seed=0)
    x = torch.linspace(0.0, 1.0, 64)
    with torch.no_grad():
        a, z = geom(x)
    a_np = a.numpy(); z_np = z.numpy()
    finite = np.all(np.isfinite(a_np)) and np.all(np.isfinite(z_np))
    in_bounds = bool(np.all(a_np > AREA_LO) and np.all(a_np < AREA_HI))
    zeta_nonneg = bool(np.all(z_np >= 0.0))
    ok = finite and in_bounds and zeta_nonneg
    detail = (f"A range [{a_np.min():.2e}, {a_np.max():.2e}] "
              f"(need ({AREA_LO:.1e}, {AREA_HI:.1e})); "
              f"zeta range [{z_np.min():.3f}, {z_np.max():.3f}] (need >= 0); "
              f"all finite={finite}")
    return {"id": "C3_T1_gaussian_init", "pass": ok, "detail": detail}


# ── T2: Inversion convergence ───────────────────────────────────────────────
def gate_t2_convergence(verbose=False):
    results = {}
    for v in VOWELS:
        t0 = time.time()
        env = _target_env(v)
        res = invert_vowel(env, FT_FINE, w_zeta=5e-3, steps=300, verbose=verbose)
        areas_rec = res["areas"].numpy()
        dt = time.time() - t0
        # LSD: recovered envelope vs target
        ft_t = torch.tensor(FT_FINE, dtype=torch.float64)
        Hrec = webster_lip_transfer(
            torch.tensor(areas_rec, dtype=torch.float64), ft_t,
            zeta=torch.tensor(float(res["zeta"]), dtype=torch.float64))
        _, env_rec = smooth_env_db(Hrec.abs().numpy(), FT_FINE)
        m = (FT_FINE >= 200.0) & (FT_FINE <= 3300.0)
        env_r = env_rec - env_rec[m].mean()
        env_t = env - env[m].mean()
        lsd = float(np.sqrt(np.mean((env_r[m] - env_t[m]) ** 2)))
        zeta_err = abs(float(res["zeta"]) - ZETA_REF) / ZETA_REF
        ok = (lsd <= 4.0) and (zeta_err <= 0.10) and np.all(np.isfinite(areas_rec))
        results[v] = {"lsd": lsd, "zeta": float(res["zeta"]),
                       "zeta_err": zeta_err, "time_s": dt, "ok": ok}
        if verbose:
            print(f"  {v}: LSD={lsd:.3f} dB, zeta={res['zeta']:.1f} "
                  f"({zeta_err*100:.1f}% off), {dt:.1f}s", flush=True)
    all_ok = all(r["ok"] for r in results.values())
    detail = "; ".join(f"{v}: lsd={r['lsd']:.3f} zeta={r['zeta']:.1f} "
                       f"err={r['zeta_err']*100:.1f}%" for v, r in results.items())
    return {"id": "C3_T2_convergence", "pass": all_ok, "detail": detail,
            "_results": results}


# ── T3: Independent FDTD solver cross-check ─────────────────────────────────
def gate_t3_independent(vowel_results=None, verbose=False):
    results = {}
    for v in VOWELS:
        env = _target_env(v)
        res = invert_vowel(env, FT_FINE, w_zeta=5e-3, steps=300)
        areas_rec = res["areas"].numpy()
        areas_can = np.asarray(canonical_areas(v), dtype=np.float64)
        env_fdtd_rec = _fdtd_envelope(areas_rec, FT_SUB)
        env_fdtd_can = _fdtd_envelope(areas_can, FT_SUB)
        lsd = _band_lsd(env_fdtd_rec, FT_SUB, env_fdtd_can, FT_SUB)
        ok = (lsd <= 5.0) and np.all(np.isfinite(env_fdtd_rec))
        results[v] = {"lsd": lsd, "ok": ok}
        if verbose:
            print(f"  {v}: FDTD(recovered) vs FDTD(canonical) LSD={lsd:.3f} dB",
                  flush=True)
    all_ok = all(r["ok"] for r in results.values())
    detail = "; ".join(f"{v}: {r['lsd']:.3f} dB" for v, r in results.items())
    return {"id": "C3_T3_pde_bc", "pass": all_ok, "detail": detail}


# ── T4: Pitch stability ─────────────────────────────────────────────────────
def gate_t4_pitch_stability(verbose=False):
    """Recovered geometry must be pitch-stable: FDTD envelopes of the three
    pitch-recovered geometries agree pairwise (LSD <= 3 dB) and the dominant
    (F1) formant drifts < 10% across f0 in {180, 200, 220} Hz."""
    results = {}
    for v in VOWELS:
        fdtd_envs = {}
        for f0 in (180, 200, 220):
            try:
                lf_freqs, lf_env = _lf_envelope(v, f0=f0, duration=0.5)
                res = invert_vowel(lf_env, lf_freqs, w_zeta=5e-3, steps=300)
                areas_rec = res["areas"].numpy()
                fdtd_envs[f0] = _fdtd_envelope(areas_rec, FT_SUB)
                if verbose:
                    print(f"  {v} f0={f0} done", flush=True)
            except Exception as e:
                fdtd_envs[f0] = None
                if verbose:
                    print(f"  {v} f0={f0}: FAILED {e}", flush=True)
        if len(fdtd_envs) < 3 or any(e is None for e in fdtd_envs.values()):
            results[v] = {"ok": False, "detail": "render/invert failed",
                           "lsd_pairs": {}, "f1_drift": 1.0}
            continue
        # A: pairwise FDTD envelope agreement
        pairs = [(180, 200), (180, 220), (200, 220)]
        lsd_pairs = {f"{a}-{b}": _band_lsd(fdtd_envs[a], FT_SUB,
                                           fdtd_envs[b], FT_SUB)
                     for a, b in pairs}
        max_lsd = max(lsd_pairs.values())
        # B: F1 (dominant peak) drift
        from scipy.signal import find_peaks
        f1s = []
        for f0 in (180, 200, 220):
            idx, _ = find_peaks(fdtd_envs[f0], distance=3, prominence=1.0)
            if len(idx) > 0:
                top = idx[int(np.argmax(fdtd_envs[f0][idx]))]
                f1s.append(float(FT_SUB[top]))
        f1_drift = (max(f1s) - min(f1s)) / (np.mean(f1s) + 1e-6) if len(f1s) == 3 else 1.0
        ok = (max_lsd <= 3.0) and (f1_drift <= 0.10)
        results[v] = {"lsd_pairs": {k: round(x, 3) for k, x in lsd_pairs.items()},
                       "max_lsd": round(max_lsd, 3), "f1_values": [round(x) for x in f1s],
                       "f1_drift": round(f1_drift, 3), "ok": ok}
    all_ok = all(r["ok"] for r in results.values())
    detail = "; ".join(
        f"{v}: max_pair_lsd={r.get('max_lsd', 'NA')} "
        f"F1_drift={r.get('f1_drift', 'NA')}"
        for v, r in results.items())
    return {"id": "C3_T4_pitch_stability", "pass": all_ok, "detail": detail}


# ── T5: Determinism ──────────────────────────────────────────────────────────
def gate_t5_determinism():
    env = _target_env("a")
    r1 = invert_vowel(env, FT_FINE, w_zeta=5e-3, steps=100, seed=42)
    r2 = invert_vowel(env, FT_FINE, w_zeta=5e-3, steps=100, seed=42)
    a1 = r1["areas"].numpy(); a2 = r2["areas"].numpy()
    z1 = r1["zeta"]; z2 = r2["zeta"]
    bit_id = bool(np.array_equal(a1, a2)) and (z1 == z2)
    finite = bool(np.all(np.isfinite(a1)) and np.all(np.isfinite(a2)))
    loss_match = r1["loss"] == r2["loss"]
    ok = bit_id and finite and loss_match
    detail = (f"bit-identical areas={bit_id}, zeta={z1==z2}, "
              f"loss_log={loss_match}, finite={finite}")
    return {"id": "C3_T5_determinism", "pass": ok, "detail": detail}


# ── T6: Grid invariance (continuous geometry field, N44 vs N88) ──────────────
def gate_t6_grid_invariance(verbose=False):
    """The continuous GeometryMLP must be grid-stable: sampling the SAME
    recovered field at N=44 and N=88 segments, then rendering each via the
    independent FDTD, must hold F1 drift < 5% and envelope LSD <= 3 dB
    (mirrors C4-T3 discretization tolerance)."""
    from scipy.signal import find_peaks
    results = {}
    for v in VOWELS:
        env = _target_env(v)
        res = invert_vowel(env, FT_FINE, w_zeta=5e-3, steps=250)
        geom = res["geom"]
        envs = {}
        for n_seg in (44, 88):
            areas_np = np.asarray(geom.sample(n_seg=n_seg), dtype=np.float64)
            envs[n_seg] = _fdtd_envelope(areas_np, FT_SUB)
        lsd = _band_lsd(envs[44], FT_SUB, envs[88], FT_SUB)
        f1s = {}
        for n_seg in (44, 88):
            idx, _ = find_peaks(envs[n_seg], distance=3, prominence=1.0)
            f1s[n_seg] = float(FT_SUB[idx[int(np.argmax(envs[n_seg][idx]))]])
        f1_drift = abs(f1s[44] - f1s[88]) / (0.5 * (f1s[44] + f1s[88]) + 1e-6)
        ok = (lsd <= 3.0) and (f1_drift <= 0.05)
        results[v] = {"lsd": round(lsd, 3), "f1_44": int(f1s[44]),
                       "f1_88": int(f1s[88]),
                       "f1_drift": round(f1_drift, 4), "ok": ok}
        if verbose:
            print(f"  {v}: N44-vs-N88 LSD={lsd:.3f} dB, F1 {f1s[44]:.0f}->"
                  f"{f1s[88]:.0f} Hz (drift {f1_drift*100:.2f}%)", flush=True)
    all_ok = all(r["ok"] for r in results.values())
    detail = "; ".join(f"{v}: lsd={r['lsd']} F1_drift={r['f1_drift']*100:.1f}%"
                       for v, r in results.items())
    return {"id": "C3_T6_grid_invariance", "pass": all_ok, "detail": detail}


# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    t_start = time.time()
    print("=" * 72)
    print("V4.0-C3: Webster-PINN tract inversion verification")
    print("=" * 72, flush=True)

    tests = []
    for gate_fn, label in [
        (gate_t1_gaussian_init,   "T1 Gaussian init"),
        (lambda: gate_t2_convergence(verbose=True), "T2 Convergence"),
        (lambda: gate_t3_independent(verbose=True), "T3 Independent FDTD"),
        (gate_t4_pitch_stability, "T4 Pitch stability"),
        (gate_t5_determinism,     "T5 Determinism"),
        (lambda: gate_t6_grid_invariance(verbose=True), "T6 Grid invariance"),
    ]:
        print(f"\n--- {label} ---", flush=True)
        t0 = time.time()
        result = gate_fn()
        dt = time.time() - t0
        result["elapsed_s"] = round(dt, 1)
        tests.append(result)
        status = "PASS" if result["pass"] else "FAIL"
        print(f"[{status}] {result['detail']}", flush=True)

    elapsed = round(time.time() - t_start, 1)
    gates = {t["id"]: t["pass"] for t in tests}
    all_pass = all(gates.values())
    verdict = "PASS" if all_pass else "FAIL"

    print("\n" + "=" * 72)
    print(f"[C3-GATE] {sum(gates.values())}/{len(gates)} PASS ({elapsed:.1f}s) -> {verdict}")
    print("=" * 72, flush=True)

    results = {
        "verifier": "verify_v40_c3_pinn_inversion.py",
        "component": "V4.0-C3",
        "version": "1.0",
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "tests": [{k: v for k, v in t.items() if k != "_results"} for t in tests],
        "gates": gates,
        "summary": {
            "pass": all_pass,
            "pass_count": sum(gates.values()),
            "of": len(gates),
            "elapsed_s": elapsed,
        },
        "info": {
            "zeta_ref": ZETA_REF,
            "area_lo": AREA_LO,
            "area_hi": AREA_HI,
            "n_seg": 64,
            "inversion_steps": 300,
            "w_zeta": 5e-3,
        },
        "artifact": "v40_c3_results.json",
    }

    out = os.path.join(os.path.dirname(__file__), "v40_c3_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=1, default=str)
    print(f"\nResults written to {out}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())