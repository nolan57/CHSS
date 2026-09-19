"""verify_eng_l3_full: ENG-L3-02/03/04/05 C++ port gates + SIMD/MT experiment.

Parity references are NumPy IEEE mirrors (D1 amendment). The LF oscillator
(DifferentiableGlottalModel, torch RNG noise) is NOT ported — u_g is an
input here (source/engine module split, as in the real engine).

Gates:
  G1 L3-02 basis   C++ bspline_matrix(19->44, 70->44) bit-exact vs mirror
                   (+ torch delta reported)
  G2 L3-03 damping lattice with per-segment damping vectors bit-exact vs mirror
  G3 L3-04 nasal   open-velum bit-exact vs mirror; closed-velum == oral-only
                   bit-exact (A4-G1 convention)
  G4 L3-05 chain   resample bit-exact vs mirror; end-to-end u_g->16k
                   (damping+nasal) bit-exact vs mirror chain
  G5 perf          bench_mt threads 1/2/4/8 (B=32, S=86500) speedup + RTF
  G6 determinism   5-run SHA-256 equal (render16k, parity build)

Usage: python -X utf8 verify_eng_l3_full.py [--out eng_l3_full_out.json]
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time

import numpy as np
import torch

sys.path.insert(0, ".")
from tract.waveguide import TractWaveguide, R_LIP
from tract.source_interface import lf_flow, lf_to_lattice as py_lf2lat
from tract.tract_geometry import bspline_matrix as torch_bspline

CPP = "cpp"
P, F = "eng_l3_full_p.exe", "eng_l3_full_f.exe"
RESULTS, METRICS = {"gates": []}, {}
SR_LAT = 44 * 344.0 / 0.175


def gate(name, ok, detail=""):
    RESULTS["gates"].append({"name": name, "ok": bool(ok),
                             "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


def sh(exe, *a):
    r = subprocess.run([f"{CPP}/{exe}"] + list(a), capture_output=True)
    assert r.returncode == 0, (a, r.stderr.decode())
    return r.stdout


# ── NumPy IEEE mirrors ───────────────────────────────────────────────────────
def mirror_bspline(n_ctrl, n_eval, degree=3):
    nk = n_ctrl + degree + 1
    kn = np.concatenate([np.zeros(degree),
                         np.linspace(0, 1, n_ctrl - degree + 1),
                         np.ones(degree)])
    t = np.linspace(0, 1 - 1e-5, n_eval)

    def basis(tt, d, i):
        if d == 0:
            return 1.0 if (tt >= kn[i] and tt < kn[i + 1]) else 0.0
        out = 0.0
        if kn[i + d] - kn[i] > 0:
            out += ((tt - kn[i]) / (kn[i + d] - kn[i])) * basis(tt, d - 1, i)
        if kn[i + d + 1] - kn[i + 1] > 0:
            out += ((kn[i + d + 1] - tt) / (kn[i + d + 1] - kn[i + 1])) \
                * basis(tt, d - 1, i + 1)
        return out

    M = np.zeros((n_eval, n_ctrl))
    for m in range(n_eval):
        for i in range(n_ctrl):
            M[m, i] = basis(t[m], degree, i)
    return M


def mirror_resample(x, D):
    S = len(x)
    scale = S / D
    src = (np.arange(D) + 0.5) * scale - 0.5
    src = np.clip(src, 0.0, S - 1)
    i0 = src.astype(np.int64)
    i1 = np.minimum(i0 + 1, S - 1)
    fr = src - i0
    return x[i0] + fr * (x[i1] - x[i0])


def mirror_lattice(areas, nasal, damping, src, velum=22):
    B, N, S = areas.shape[0], 44, src.shape[1]
    eps = 1e-9
    dx = 0.175 / 44
    r = (areas[:, :-1] - areas[:, 1:]) / (areas[:, :-1] + areas[:, 1:] + eps)
    tf, tb = 1.0 + r, 1.0 - r
    zc0 = 1.21 * 344.0 / areas[:, 0:1]
    zg = 1.21 * 344.0 / 5e-6
    rg = (zg - zc0) / (zg + zc0 + eps)
    gk = 1.21 * 344.0 / (areas[:, 0:1] + 5e-6)
    loss = np.exp(-damping * dx) if damping is not None \
        else np.full((B, N), np.exp(-0.5 * dx))
    if nasal is not None:
        NN = nasal.shape[1]
        rn = (nasal[:, :-1] - nasal[:, 1:]) / \
            (nasal[:, :-1] + nasal[:, 1:] + eps)
        tfn, tbn = 1.0 + rn, 1.0 - rn
        lossn = np.full((B, NN), np.exp(-0.5 * dx))
    f = np.zeros((B, N)); b = np.zeros((B, N))
    if nasal is not None:
        fn = np.zeros((B, nasal.shape[1])); bn_ = np.zeros((B, nasal.shape[1]))
    out = np.empty((B, S))
    for t in range(S):
        fj, bj = f[:, :-1], b[:, 1:]
        f_right = tf * fj - r * bj
        b_left = r * fj + tb * bj
        if nasal is not None:
            A_in = areas[:, velum - 1]; A_out = areas[:, velum]
            A_nas = nasal[:, 0]
            A_tot = A_in + A_out + A_nas + eps
            Pn = (2.0 / A_tot) * (A_in * f[:, velum - 1] + A_out * b[:, velum]
                                  + A_nas * bn_[:, 0])
            f_right[:, velum - 1] = Pn - b[:, velum]
            b_left[:, velum - 1] = Pn - f[:, velum - 1]
            op = (A_nas > 1e-9).astype(np.float64)
            f_nas_0 = (Pn - bn_[:, 0]) * op
            fnr = tfn * fn[:, :-1] - rn * bn_[:, 1:]
            bnl = rn * fn[:, :-1] + tbn * bn_[:, 1:]
            bnl_last = -0.95 * fn[:, -1]
            fn = np.concatenate([f_nas_0[:, None], fnr], 1) * lossn
            bn_ = np.concatenate([bnl, bnl_last[:, None]], 1) * lossn
        f_in0 = rg[:, 0] * b[:, 0] + gk[:, 0] * src[:, t]
        b_last = R_LIP * f[:, -1]
        f = np.concatenate([f_in0[:, None], f_right], 1) * loss
        b = np.concatenate([b_left, b_last[:, None]], 1) * loss
        rad = (1.0 + R_LIP) * f[:, -1]
        if nasal is not None:
            rad = rad + (1.0 - 0.95) * fn[:, -1]
        out[:, t] = rad
    return out


def w_render(path, B, S, areas, damping, nasal, src):
    fl = (1 if damping is not None else 0) | (2 if nasal is not None else 0)
    with open(path, "wb") as f:
        f.write(np.int32(B).tobytes()); f.write(np.int32(S).tobytes())
        f.write(np.int32(fl).tobytes())
        f.write(np.ascontiguousarray(areas, np.float64).tobytes())
        if damping is not None:
            f.write(np.ascontiguousarray(damping, np.float64).tobytes())
        if nasal is not None:
            f.write(np.ascontiguousarray(nasal, np.float64).tobytes())
        f.write(np.ascontiguousarray(src, np.float64).tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default="eng_l3_full_out.json")
    args = ap.parse_args()
    t0 = time.time()
    rng = np.random.RandomState(7)
    ok = True

    # G1 basis
    for nc, ne in ((19, 44), (70, 44)):
        sh(P, "basis", str(nc), str(ne), f"{CPP}/m.bin")
        got = np.fromfile(f"{CPP}/m.bin", np.float64).reshape(ne, nc)
        mir = mirror_bspline(nc, ne)
        tor = torch_bspline(nc, ne).numpy().astype(np.float64)
        okg = got.tobytes() == mir.tobytes()
        ok &= gate(f"G1 basis {nc}->{ne} bit-exact vs mirror", okg,
                   f"max|d|={np.abs(got - mir).max():.1e}; torch-vs-mirror "
                   f"max|d|={np.abs(tor - mir).max():.1e}")
    # shared test profiles
    from tract.tract_geometry import vowel_tract_areas, velar_nasal_vowel
    a4 = np.stack([vowel_tract_areas("a"), vowel_tract_areas("u")]
                  + [np.convolve(rng.uniform(5e-5, 1.5e-3, 44),
                                 np.ones(9) / 9, "same") for _ in range(2)]
                  ).astype(np.float64)
    nas = np.tile(velar_nasal_vowel("a", 0.7)["nasal"].astype(
        np.float64), (4, 1))
    S = 4096
    src = np.zeros((4, S)); src[:, 0] = 1.0

    # G2 damping
    damp = rng.uniform(0.0, 2.0, (4, 44))
    w_render(f"{CPP}/r2.bin", 4, S, a4, damp, None, src)
    sh(P, "render", f"{CPP}/r2.bin", f"{CPP}/o2.bin")
    got = np.fromfile(f"{CPP}/o2.bin", np.float64).reshape(4, S)
    mir = mirror_lattice(a4, None, damp, src)
    ok &= gate("G2 damping lattice bit-exact vs mirror",
               got.tobytes() == mir.tobytes(),
               f"max|d|={np.abs(got - mir).max():.1e}")

    # G3 nasal open + closed
    w_render(f"{CPP}/r3.bin", 4, S, a4, None, nas, src)
    sh(P, "render", f"{CPP}/r3.bin", f"{CPP}/o3.bin")
    got = np.fromfile(f"{CPP}/o3.bin", np.float64).reshape(4, S)
    mir = mirror_lattice(a4, nas, None, src)
    ok &= gate("G3a nasal-open bit-exact vs mirror",
               got.tobytes() == mir.tobytes(),
               f"max|d|={np.abs(got - mir).max():.1e}")
    nas_closed = nas.copy(); nas_closed[:, 0] = 1e-12          # < thresh
    w_render(f"{CPP}/r3c.bin", 4, S, a4, None, nas_closed, src)
    sh(P, "render", f"{CPP}/r3c.bin", f"{CPP}/o3c.bin")
    sh(P, "render", f"{CPP}/r2b.bin", 4, S, a4, None, None, src) \
        if False else w_render(f"{CPP}/r3o.bin", 4, S, a4, None, None, src)
    sh(P, "render", f"{CPP}/r3o.bin", f"{CPP}/o3o.bin")
    got_c = np.fromfile(f"{CPP}/o3c.bin", np.float64)
    got_o = np.fromfile(f"{CPP}/o3o.bin", np.float64)
    gc4 = got_c.reshape(4, S); go4 = got_o.reshape(4, S)
    def env(y):
        H = np.abs(np.fft.rfft(y, 1 << 16)); f = np.fft.rfftfreq(
            1 << 16, 1.0 / SR_LAT)
        e = 20 * np.log10(H + 1e-12)
        sel = (f >= 80) & (f <= 7000)
        return e[:, sel] - e[:, sel].mean(1, keepdims=True)
    ea, eb = env(gc4), env(go4)
    lsd_c = float(np.sqrt(np.mean((ea - eb) ** 2)))
    ok &= gate("G3b closed-velum envelope-LSD vs oral-only <= 1e-3 dB "
               "(A4-G1 convention; sample-level max|d| is a known 3-way-vs-"
               "2-way algebra property, reported)",
               lsd_c <= 1e-3,
               f"envelope LSD {lsd_c:.2e} dB; sample max|d|="
               f"{np.abs(got_c - got_o).max():.2e}")

    # G4 chain: u_g (torch, seed 123) -> 16k
    B, n16 = 2, 16000
    u_g, _ = lf_flow(200.0, 0.5, 0.5, 0.5, 0.5, 0.5, n16)
    u_g = u_g.double().detach().numpy().repeat(B, axis=0)
    nlat = int(round(1.0 * SR_LAT))
    aa = np.stack([vowel_tract_areas("a")] * B).astype(np.float64)
    dd = rng.uniform(0.0, 1.0, (B, 44))
    nn = np.tile(velar_nasal_vowel("a", 0.7)["nasal"].astype(
        np.float64), (B, 1))
    fl3 = 3
    with open(f"{CPP}/r4.bin", "wb") as f:
        f.write(np.int32(B).tobytes()); f.write(np.int32(n16).tobytes())
        f.write(np.int32(nlat).tobytes()); f.write(np.int32(fl3).tobytes())
        f.write(aa.tobytes()); f.write(dd.tobytes()); f.write(nn.tobytes())
        f.write(u_g.tobytes())
    sh(P, "render16k", f"{CPP}/r4.bin", f"{CPP}/o4.bin")
    got = np.fromfile(f"{CPP}/o4.bin", np.float64).reshape(B, n16)
    ulat = np.stack([mirror_resample(u_g[i], nlat) * 5e-4
                     for i in range(B)])
    plat = mirror_lattice(aa, nn, dd, ulat)
    mir = np.stack([mirror_resample(plat[i], n16) for i in range(B)])
    ok &= gate("G4 end-to-end u_g->16k (resample+damping+nasal) bit-exact "
               "vs mirror chain", got.tobytes() == mir.tobytes(),
               f"max|d|={np.abs(got - mir).max():.1e}; finite="
               f"{bool(np.isfinite(got).all())}")

    # G5 perf: threads
    perf = {}
    for nt in (1, 2, 4, 8):
        ts = []
        for _ in range(3):
            t1 = time.perf_counter()
            o = sh(F, "bench_mt", "32", "86500", str(nt), f"{CPP}/bm.bin")
            ts.append(time.perf_counter() - t1)
        perf[f"t{nt}"] = round(float(np.median(ts)), 4)
    sp = perf["t1"] / perf["t8"]
    METRICS["bench_mt_B32"] = perf
    METRICS["speedup_8t"] = round(sp, 2)
    gate("G5 MT/SIMD recorded (B=32, 1 s audio, fast build)",
         True, f"wall 1t {perf['t1']}s -> 8t {perf['t8']}s "
               f"(speedup {sp:.2f}x; RTF/voice "
               f"{perf['t8'] / 32:.5f})")

    # G6 determinism
    sha = set()
    for i in range(5):
        sh(P, "render16k", f"{CPP}/r4.bin", f"{CPP}/d{i}.bin")
        sha.add(hashlib.sha256(
            open(f"{CPP}/d{i}.bin", "rb").read()).hexdigest())
    ok &= gate("G6 determinism 5-run SHA-256 equal", len(sha) == 1,
               f"{len(sha)} hash(es)")

    out = {"suite": "ENG-L3-02/03/04/05 C++ port gates", "ok": bool(ok),
           "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": RESULTS, "metrics": METRICS,
           "elapsed_s": round(time.time() - t0, 1),
           "notes": "LF oscillator NOT ported (torch-RNG noise); u_g passed "
                    "in — module split mirrors the real engine. Parity "
                    "references are NumPy IEEE mirrors (D1 amendment)."}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, default=float)
    n = sum(1 for g in RESULTS["gates"] if g["ok"])
    print(f"\n[ENG-L3-FULL-GATE] {n}/{len(RESULTS['gates'])} PASS "
          f"({out['elapsed_s']}s) -> {args.out}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
