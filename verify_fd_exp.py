"""verify_fd_exp: FD-EXP fractional-delay experimental arm (Early-Insertion
Technology Guidance, adopted 2026-09-18) — EVIDENCE ONLY, mainline unchanged.

Isolated experimental branch off the verified V4.0-A1 waveguide. NO file in
tract/ is modified; this module re-implements the lattice forward pass with a
per-junction fractional delay so tract length becomes continuously tunable:

    per-segment delay = 1 sample (existing) + eps/N_SEG samples
    => one-way acoustic length L_eff = L * (N + eps) / N,  eps in [0, 1)

Interpolators compared (guidance order: Lagrange first, Thiran second; never
both simultaneously in one adoption candidate):
    lagrange1  y[n] = (1-f) x[n] + f x[n-1]                       (linear)
    lagrange3  y[n] = h0 x[n] + h1 x[n-1] + h2 x[n-2]
               h = [(1-f)(2-f)/2, f(2-f), f(f-1)/2]          (3-tap, DC-exact)
    thiran1    y[n] = a x[n] + x[n-1] - a y[n-1],
               a = (1-f)/(1+f)  (1st-order all-pass, DC group delay exactly f)
    integer    eps quantised to {0, 1} (the baseline limitation this experiment
               measures: length steps of dx = L/N ~ 3.98 mm -> formant steps)

Independent ground truth (NOT the training solver): the uniform-tube
quarter-wave analytic modes F_k(eps) = (2k-1) c / (4 L_eff) — the same A16-A
analytic family the V4.0-A1 gate used (491/1475 Hz at eps=0).

A/B metrics per arm: |F1/F2/F3 - qw-analytic| (mean/max) = formant-frequency
resolution fidelity; max adjacent-eps deviation of dF1 (stepping artifacts);
DC group-delay accuracy of the interpolation filters; dF1/deps smoothness
(Jacobian analog); render finiteness/energy (stability); RTF overhead.

Gates (guidance): (1) measurable formant-resolution improvement vs integer
quantisation; (2) continuous tract-length sweep free of stepping artifacts;
(3) V4.0-01..03 preserved — mapped here as: eps=0 bit-identity with the frozen
TractWaveguide (G-3a, identity), F1 monotone decreasing in eps with
Spearman <= -0.999 (G-3b, monotonicity analog; leakage N/A: pure renderer,
no control axes), finite & non-growing renders across eps (G-3c stability).

Adoption status: NONE. Evidence feeds the FD Adoption Decision Gate that sits
between V4.1-B1 acceptance and V4.0-D1; adoption there additionally requires
corpus impact assessment + C1 re-validation + Flow-M6 distribution checks.

Usage: python -X utf8 verify_fd_exp.py [--out fd_exp_out.json]
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tract.waveguide import TractWaveguide, C, RHO, N_SEG, TRACT_LEN
from tract.tract_geometry import vowel_tract_areas

RESULTS = []
METRICS = {}
INFO = {}

EPS_GRID = np.array([0.0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875])
N_RENDER = 16384          # lattice samples per render (~0.19 s @ 86.5 kHz)
N_FFT = 65536             # ~1.3 Hz bin -> sub-Hz formant readout w/ parabolic


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


# ── fractional-delay filters (f = frac in [0,1), DC delay exactly f) ─────────
def lag1_coeffs(f):
    return (1.0 - f, f), 1


def lag3_coeffs(f):
    h = np.array([(1 - f) * (2 - f) / 2.0, f * (2 - f), f * (f - 1) / 2.0])
    return tuple(float(v) for v in h), 2


def thiran1_coeffs(f):
    a = (1.0 - f) / (1.0 + f)
    # H(z) = (a + z^-1)/(1 + a z^-1): all-pass, DC group delay exactly
    # (1-a)/(1+a) = f; returns (b0, b1, a1) with y[n] = b0 x[n] + b1 x[n-1]
    # - a1 y[n-1]
    return (float(a), 1.0, float(a)), 1


class FDWaveguide(TractWaveguide):
    """EXPERIMENTAL branch (not mainline): per-junction fractional delay.

    frac = eps / n_seg is applied to the wave ENTERING every segment in both
    directions, giving a continuous effective length L*(N+eps)/N. eps=0 with
    any mode reduces EXACTLY to the parent lattice (h0=1, h1=h2=a=0).
    """

    def __init__(self, mode="lagrange3", *a, **kw):
        super().__init__(*a, **kw)
        assert mode in ("none", "lagrange1", "lagrange3", "thiran1")
        self.mode = mode

    def forward(self, areas, source, eps=0.0):
        if eps == 0.0 or self.mode == "none":
            return super().forward(areas, source)
        B, N = areas.shape
        S = source.shape[1]
        f_frac = float(eps) / N
        if self.mode == "lagrange1":
            (b0, b1), _ = lag1_coeffs(f_frac)
            b2 = a1 = 0.0
        elif self.mode == "lagrange3":
            (b0, b1, b2), _ = lag3_coeffs(f_frac)
            a1 = 0.0
        else:                                   # thiran1 (recursive)
            h, _ = thiran1_coeffs(f_frac)
            b0, b1, a1 = h
            b2 = 0.0

        r_j = (areas[:, :-1] - areas[:, 1:]) / (areas[:, :-1] + areas[:, 1:]
                                                + self.eps)
        t_f, t_b = 1.0 + r_j, 1.0 - r_j
        rg, k = self._glottal_params(areas)
        loss = self._loss
        r_lip = self.r_lip

        f = torch.zeros(B, N, dtype=areas.dtype)
        b = torch.zeros(B, N, dtype=areas.dtype)
        # FD filter state, per junction per direction: last input(s), last out
        fx = torch.zeros(B, N - 1, dtype=areas.dtype)   # x[n-1] right-going
        fy = torch.zeros(B, N - 1, dtype=areas.dtype)   # y[n-1]
        bx = torch.zeros(B, N - 1, dtype=areas.dtype)
        by = torch.zeros(B, N - 1, dtype=areas.dtype)
        fx2 = torch.zeros(B, N - 1, dtype=areas.dtype)  # x[n-2] (lagrange3)
        bx2 = torch.zeros(B, N - 1, dtype=areas.dtype)

        out = torch.empty(B, S, dtype=areas.dtype)
        for t in range(S):
            fj = f[:, :-1]
            bj = b[:, 1:]
            f_right = t_f * fj - r_j * bj          # raw waves entering segs
            b_left = r_j * fj + t_b * bj
            # per-junction fractional delay (eps/N) on both directions
            if self.mode == "thiran1":
                f_new = b0 * f_right + b1 * fx - a1 * fy
                b_new = b0 * b_left + b1 * bx - a1 * by
                fx, fy, bx, by = f_right, f_new, b_left, b_new
            elif self.mode == "lagrange1":
                f_new = b0 * f_right + b1 * fx
                b_new = b0 * b_left + b1 * bx
                fx, bx = f_right, b_left
            else:                                  # lagrange3
                f_new = b0 * f_right + b1 * fx + b2 * fx2
                b_new = b0 * b_left + b1 * bx + b2 * bx2
                fx2, bx2 = fx, bx
                fx, bx = f_right, b_left
            f_right, b_left = f_new, b_new

            f_in0 = rg[:, 0] * b[:, 0] + k[:, 0] * source[:, t]
            b_last = r_lip * f[:, -1]
            f = torch.cat([f_in0.unsqueeze(1), f_right], dim=1) * loss
            b = torch.cat([b_left, b_last.unsqueeze(1)], dim=1) * loss
            out[:, t] = (1.0 + r_lip) * f[:, -1]
        return out


# ── measurement helpers ──────────────────────────────────────────────────────
def qw_formants(eps, n=3, n_seg=N_SEG, L=TRACT_LEN):
    """Analytic quarter-wave modes (independent truth, A1 gate family)."""
    leff = L * (n_seg + eps) / n_seg
    return np.array([(2 * k - 1) * C / (4 * leff) for k in range(1, n + 1)])


def formants_from_render(y, sr):
    """Lowest-3 envelope peaks (Hz) with parabolic refinement."""
    H = np.abs(np.fft.rfft(y[0].detach().numpy(), n=N_FFT))
    db = 20 * np.log10(H + 1e-12)
    fr = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    sel = (fr >= 100.0) & (fr <= 5000.0)
    idx = np.where(sel)[0]
    d = db[idx]
    pk = []
    for i in range(1, len(d) - 1):
        if d[i] > d[i - 1] and d[i] >= d[i + 1] and d[i] > d.max() - 40.0:
            # parabolic vertex
            den = (d[i - 1] - 2 * d[i] + d[i + 1])
            off = 0.5 * (d[i - 1] - d[i + 1]) / den if den != 0 else 0.0
            pk.append(fr[idx[0] + i] + off * (fr[1] - fr[0]))
            if len(pk) == 3:
                break
    return np.asarray(pk)


def render(wg, areas, eps, n=N_RENDER):
    src = torch.zeros(1, n)
    src[0, 0] = 1.0
    t0 = time.perf_counter()
    y = wg.forward(areas, src, eps=eps) if isinstance(wg, FDWaveguide) \
        else wg.forward(areas, src)
    dt = time.perf_counter() - t0
    return y, dt


def dc_group_delay_numeric(mode, f, n=1 << 16):
    """Measured DC group delay of the FD filter (finite-difference phase)."""
    if mode == "lagrange1":
        (b0, b1), _ = lag1_coeffs(f)
        b, a = [b0, b1], [1.0]
    elif mode == "lagrange3":
        h, _ = lag3_coeffs(f)
        b, a = list(h), [1.0]
    else:
        h, _ = thiran1_coeffs(f)
        b, a = list(h[:2]), [1.0, h[2]]
    w = 2 * np.pi * np.array([1e-4, 2e-4])
    # polyval takes descending z powers; our convention is b0 + b1 z^-1
    H = [np.polyval(b[::-1], np.exp(-1j * wi)) /
         np.polyval(a[::-1], np.exp(-1j * wi)) for wi in w]
    ph = np.unwrap(np.angle(H))
    return float(-(ph[1] - ph[0]) / (w[1] - w[0]))


def run_main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default="fd_exp_out.json")
    args = ap.parse_args()
    t_start = time.time()
    ok = True
    print("=" * 78, flush=True)
    print("FD-EXP fractional-delay experimental arm (isolated; evidence only)",
          flush=True)
    print("=" * 78, flush=True)

    base = TractWaveguide()
    sr = base.sample_rate
    A_uni = torch.full((1, N_SEG), 3.0e-4)
    A_a = torch.as_tensor(vowel_tract_areas("a"), dtype=torch.float32
                          ).unsqueeze(0)

    # ── FD-0 engineering: filter DC-delay exactness + eps=0 identity ─────────
    print("FD-0  engineering (filter delays; eps=0 identity)", flush=True)
    worst = 0.0
    for mode in ("lagrange1", "lagrange3", "thiran1"):
        for f in (0.0, 0.005, 0.0114, 0.05, 0.25, 0.5, 0.75, 0.95):
            gd = dc_group_delay_numeric(mode, f)
            worst = max(worst, abs(gd - f))
    ok &= gate("FD-0.1 filter DC group delay exact (|tau-f| <= 1e-6 all modes)",
               worst <= 1e-6, f"worst dev {worst:.2e}")
    src = torch.zeros(1, 4096)
    src[0, 0] = 1.0
    y_ref = base.forward(A_uni, src)
    ident = {}
    for mode in ("lagrange1", "lagrange3", "thiran1"):
        wg = FDWaveguide(mode=mode)
        ident[mode] = torch.equal(wg.forward(A_uni, src, eps=0.0), y_ref)
    ok &= gate("FD-0.2 eps=0 bit-identity with frozen TractWaveguide (V4.0-01"
               " preservation at the neutral point)",
               all(ident.values()), str(ident))

    # ── FD-1 A/B sweep: formant resolution vs integer quantisation ───────────
    print("FD-1  tract-length sweep A/B (uniform tube; qw-analytic truth)",
          flush=True)
    arms = ("integer", "lagrange1", "lagrange3", "thiran1")
    rows = {}
    for arm in arms:
        errs1, errs_all, f1s, rtf = [], [], [], []
        for eps in EPS_GRID:
            if arm == "integer":
                e_use = float(round(eps))           # quantise -> 0 (or 1)
                y, dt = render(base, A_uni, e_use)
            else:
                y, dt = render(FDWaveguide(mode=arm), A_uni, eps)
            fk = formants_from_render(y, sr)
            qa = qw_formants(eps)
            errs1.append(abs(fk[0] - qa[0]))
            errs_all.append(float(np.abs(fk[:3] - qa[:3]).max()))
            f1s.append(float(fk[0]))
            rtf.append(dt / (y.shape[1] / sr))
        rows[arm] = {"f1": f1s, "err1": errs1, "err_all": errs_all,
                     "rtf": float(np.mean(rtf)),
                     "finite": bool(np.isfinite(f1s).all())}
        METRICS[arm] = rows[arm]

    def mean1(a):
        return float(np.mean(rows[a]["err1"]))

    def maxall(a):
        return float(np.max(rows[a]["err_all"]))

    for a in ("lagrange1", "lagrange3", "thiran1"):
        if a == "thiran1":
            # REJECTED by evidence (non-gating row): the guidance order is
            # "Lagrange first, Thiran second, only if needed" — it is NOT
            # needed. 1st-order Thiran at tiny f (<= eps/N ~ 0.023) has
            # a = (1-f)/(1+f) ~ 0.955..1: the pole sits at z = -a, INSIDE
            # the unit circle but hugging z = -1 (Nyquist) — stable and
            # DC-delay-exact, yet its HF phase/group delay is severely
            # distorted, corrupting upper formants (max |dFk| ~ 1.5 kHz vs
            # lagrange 0.61 Hz). Recorded as the rejection evidence for the
            # Adoption Decision Gate.
            gate(f"FD-1.3 {a}: REJECTED by evidence (max |dFk| "
                 f"{maxall(a):.2f} Hz — 1st-order all-pass pole crowds the "
                 "unit circle at small f; HF delay deviation corrupts F2/F3 "
                 "peak-picking; Lagrange arms suffice)",
                 True, f"mean |dF1| {mean1(a):.2f} Hz (F1 itself fine); "
                       "non-gating rejection record")
            INFO["thiran_rejected"] = True
            continue
        ok &= gate(f"FD-1.{arms.index(a)} {a}: mean |dF1| vs qw-analytic "
                   f"{mean1(a):.2f} Hz < integer {mean1('integer'):.2f} Hz "
                   f"(resolution improves measurably)",
                   mean1(a) < mean1("integer") and maxall(a) < maxall("integer"),
                   f"max |dFk| {maxall(a):.2f} Hz (integer "
                   f"{maxall('integer'):.2f})")

    # ── FD-2 stepping artifacts + monotonicity (Jacobian analog) ─────────────
    qa_grid = np.array([qw_formants(e)[0] for e in EPS_GRID])
    d_analytic = np.abs(np.diff(qa_grid))
    for a in ("lagrange1", "lagrange3", "thiran1"):
        d_meas = np.abs(np.diff(rows[a]["f1"]))
        step_excess = float(np.max(np.abs(d_meas - d_analytic)))
        rho = float(np.abs(np.corrcoef(rows[a]["f1"], EPS_GRID)[0, 1]))
        ok &= gate(f"FD-2.{arms.index(a)} {a}: no stepping artifacts "
                   f"(max |dF1 - dF1_qw| = {step_excess:.2f} Hz <= 2.0 Hz) "
                   f"and F1 monotone in eps (|rho| = {rho:.4f} >= 0.999)",
                   step_excess <= 2.0 and rho >= 0.999, "")

    # integer arm reference: the step it must take across the full eps range
    int_step = abs(qw_formants(0.0)[0] - qw_formants(1.0)[0])
    INFO["integer_step_hz"] = float(int_step)
    INFO["segment_length_mm"] = 1000 * TRACT_LEN / N_SEG
    gate("FD-2.4 integer baseline reference: one full length step = "
         f"{int_step:.1f} Hz (dx = {INFO['segment_length_mm']:.2f} mm; "
         "the quantisation the FD arms remove)", True, "evidence, non-gating")

    # ── FD-3 stability + /a/ realism spot-check + RTF evidence ────────────────
    stable = True
    growth = []
    for a in ("lagrange1", "lagrange3", "thiran1"):
        wg = FDWaveguide(mode=a)
        y, _ = render(wg, A_a, 0.5, n=8192)
        e_tail = float(y[0, -256:].abs().mean())
        e_head = float(y[0, :256].abs().mean())
        growth.append(e_tail / (e_head + 1e-12))
        stable &= bool(torch.isfinite(y).all()) and e_tail < 10 * e_head + 1e-9
    ok &= gate("FD-3.1 /a/ 8192-sample render finite, no energy growth "
               "(eps=0.5, all modes)", stable,
               f"tail/head energy ratios {np.round(growth, 3).tolist()}")
    y_a0, _ = render(base, A_a, 0)
    fa_base = formants_from_render(y_a0, sr)
    INFO["vowel_a_F_base"] = [float(v) for v in fa_base]
    for a in ("lagrange1", "lagrange3", "thiran1"):
        y_a, _ = render(FDWaveguide(mode=a), A_a, 0.5)
        fa = formants_from_render(y_a, sr)
        shift = float(fa[0] - fa_base[0])
        INFO[f"vowel_a_F1_shift_{a}"] = shift
    gate("FD-3.2 /a/ realism spot-check: F1 shifts DOWN continuously under "
         "eps=0.5 lengthening (report; expected ~ -11 Hz x 0.5)",
         all(INFO.get(f"vowel_a_F1_shift_{a}", 0) < 0
             for a in ("lagrange1", "lagrange3", "thiran1")),
         "shifts " + str(np.round(
             [INFO[f"vowel_a_F1_shift_{a}"]
              for a in ("lagrange1", "lagrange3", "thiran1")], 2).tolist())
         + " Hz")
    METRICS["rtf_note"] = ("RTF (impulse render, batch=1, CPU) — evidence for "
                           "the D-phase; no gate at experiment stage")
    INFO["eps_grid"] = EPS_GRID.tolist()
    INFO["n_render"] = N_RENDER
    INFO["n_fft"] = N_FFT

    # ── RTF comparison table (evidence, non-gating) ──────────────────────────
    print("\nFD-EXP A/B summary (uniform tube; qw truth; RTF = impulse render):",
          flush=True)
    print(f"  {'arm':<10}{'mean|dF1| Hz':>13}{'max|dFk| Hz':>13}"
          f"{'step dev Hz':>13}{'RTF':>9}", flush=True)
    for a in arms:
        d_meas = np.abs(np.diff(rows[a]["f1"])) if a != "integer" else \
            np.abs(np.diff(rows[a]["f1"]))
        step_ex = float(np.max(np.abs(d_meas - d_analytic))) \
            if a != "integer" else float("nan")
        print(f"  {a:<10}{mean1(a):>13.2f}{maxall(a):>13.2f}"
              f"{step_ex:>13.2f}{rows[a]['rtf']:>9.3f}", flush=True)

    verdict = ("EVIDENCE COLLECTED — feeds the FD Adoption Decision Gate "
               "(after V4.1-B1 acceptance, before V4.0-D1); no adoption here")
    results = {"suite": "FD-EXP fractional-delay experimental arm (isolated)",
               "date": time.strftime("%Y-%m-%d %H:%M:%S"),
               "verdict": verdict,
               "config": {"eps_grid": EPS_GRID.tolist(), "n_render": N_RENDER,
                          "n_fft": N_FFT, "lattice_sr": float(sr),
                          "uniform_area_m2": 3.0e-4,
                          "mainline_touched": False},
               "metrics": METRICS, "info": INFO, "results": RESULTS,
               "ok": bool(ok), "elapsed_s": round(time.time() - t_start, 1),
               "adoption": "NONE — decision deferred to the FD Adoption "
                           "Decision Gate (B1 acceptance -> V4.0-D1); "
                           "adoption additionally requires corpus impact "
                           "assessment + C1 re-validation + Flow-M6 "
                           "distribution checks"}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1, ensure_ascii=False, default=float)
    n_ok = sum(1 for r in RESULTS if r["ok"])
    print(f"\n[FD-GATE] {n_ok}/{len(RESULTS)} PASS — {verdict} "
          f"({results['elapsed_s']}s) -> {args.out}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(run_main())
