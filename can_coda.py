"""B0 — checked/nasal coda physical event layer (Cantonese branch).

Scope (N1): pressure-state machine + velum-state event extension.
NO sensors (B1, Tier 2).

Machines (synthetic, deterministic):
  pressure_trace(place): CLOSED -> PRESSURE_BUILD -> HELD ->
      RELEASE_TRUNCATED via dP/dt = (U_glottal - U_leak) / C_cavity,
      C per closure place (labial largest -> slowest buildup).
  velum_schedule(): CLOSED -> OPENING -> OPEN port-area trajectory +
      side-branch zero estimate fz ~ c/4L (v0 acoustic assumption).
  event_schedule(e0_record): onset event preserved from E0; coda event
      = truncation (burst False) if checked, nasal-murmur tail if nasal.

Measurement utils (run on real Lexis 16 kHz audio):
  lpc_formants, burst_ratio (offset/onset flux), closure_dip,
  antiresonance (valley depth/freq), voiced_span.
"""
import math

import numpy as np

SR = 16000
# Relative cavity compliance by closure place (v0): lips whole mouth,
# alveolar mid, velar pharynx only. Ordering (p<t<k rate) is the gate.
C_CAVITY = {"p": 1.0, "t": 0.55, "k": 0.35}
U_GLOTTAL = 1.0
U_LEAK = 0.05
P_SUB = 1.0
SCHEDULE_MS = {"CLOSED": 30.0, "PRESSURE_BUILD": 60.0, "HELD": 40.0,
               "RELEASE_TRUNCATED": 50.0}
VELUM_OPEN_MS = 120.0
C_SOUND = 34300.0  # cm/s
L_BRANCH_CM = 11.5  # effective nasal side-branch length (v0)


def pressure_trace(place, dt_s=0.01):
    """Returns (states, P_trace). P normalized to P_sub."""
    c = C_CAVITY[place]
    states, p, trace = [], 0.0, []
    order = ["CLOSED", "PRESSURE_BUILD", "HELD", "RELEASE_TRUNCATED"]
    for st in order:
        n = max(1, int(round(SCHEDULE_MS[st] / 1000.0 / dt_s)))
        for _ in range(n):
            if st == "PRESSURE_BUILD":
                p = min(P_SUB, p + (U_GLOTTAL - U_LEAK) / c * dt_s / 0.06)
            elif st == "RELEASE_TRUNCATED":
                p = max(0.0, p - p * dt_s / 0.05 - U_LEAK * dt_s / 0.06)
            states.append(st)
            trace.append(p)
    return states, np.array(trace)


def velum_schedule(nasal=True, dt_s=0.01):
    """Returns (states, area_trace, zero_freq_trace)."""
    if not nasal:
        return ["CLOSED"], np.zeros(1), np.full(1, np.nan)
    n = max(1, int(round(VELUM_OPEN_MS / 1000.0 / dt_s)))
    k = np.arange(n) / max(n - 1, 1)
    area = 0.5 - 0.5 * np.cos(np.pi * k)  # raised cosine 0 -> 1
    fz = C_SOUND / (4.0 * L_BRANCH_CM) * (1.0 - 0.25 * area)
    states = ["CLOSED"] + ["OPENING"] * (n - 1) + ["OPEN"]
    return states, area, fz


def event_schedule(e0_record):
    """E0 record -> B0 event schedule (consistency layer)."""
    r = e0_record
    sched = {"onset": r["event"]["onset"]}
    if r["checkedness"]["stop_coda"]:
        sched["coda"] = {"type": "truncation", "burst": False,
                         "place": r["checkedness"]["coda"]}
    elif r["nasality"]["nasal_coda"]:
        sched["coda"] = {"type": "nasal_murmur",
                         "coda": r["nasality"]["coda"]}
    else:
        sched["coda"] = {"type": "open"}
    return sched


def _frame_rms(x, win=320, hop=160):
    return np.array([np.sqrt((x[i:i + win] ** 2).mean() + 1e-12)
                     for i in range(0, max(len(x) - win, 1), hop)])


def voiced_span(x, sr=SR, thr_ratio=0.05):
    e = x ** 2
    idx = np.where(e > e.max() * thr_ratio)[0]
    if len(idx) == 0:
        return 0, 0
    return int(idx[0]), int(idx[-1])


def nucleus_metrics(x, sr=SR):
    """Nucleus-anchored closure/release metrics for checked codas.

    CONFOUND WARNING (verified): in fixed-duration isolated-syllable
    files, utterance-final closure silence is INDISTINGUISHABLE from
    file padding silence. Hence dip (min post-nucleus energy) and
    cutoff (nucleus-to-silence time) are VOID as closure evidence on
    such files -- they measure padding structure. What SURVIVES:
    rerise (a release burst would re-energize; padding cannot fake
    energy return) and total voiced duration. Gates must use only
    the surviving quantities; dip/cutoff stay recorded, ungated.
    Returns dict with float/nan values (nan = degenerate, listed not hidden).
    """
    r = _frame_rms(x)
    if len(r) < 5 or r.max() <= 0:
        return {"dip": float("nan"), "cutoff": float("nan"),
                "rerise": float("nan"), "burst": float("nan"),
                "dur": 0.0}
    peak = int(np.argmax(r))
    nuc = r[peak]
    post = r[peak:]
    dip = float(post.min() / (nuc + 1e-12))
    below = np.where(post < 0.10 * nuc)[0]
    if len(below):
        k = int(below[0])
        cutoff = float(k * 160 / sr)
        # Release bursts are temporally ADJACENT to closure: only the
        # 150 ms after the fall count; distant tail blips are file junk.
        win = post[k:k + 15]
        rerise = float(win.max() / (nuc + 1e-12)) if len(win) else 0.0
    else:
        cutoff, rerise = float("nan"), float("nan")
    n_fft, hop = 256, 128
    wins = [x[i:i + n_fft] * np.hanning(n_fft)
            for i in range(0, len(x) - n_fft, hop)]
    burst = float("nan")
    if len(wins) > 4:
        mag = np.abs(np.fft.rfft(wins, axis=1))
        flux = np.maximum(0.0, np.diff(np.log(mag + 1e-9), axis=0)).sum(axis=1)
        t_peak = peak * 160 / sr
        pre = flux[:max(1, int(t_peak * sr / hop))]
        postf = flux[int(t_peak * sr / hop):]
        burst = float(postf.max() / (pre.max() + 1e-12)) if len(postf) else float("nan")
    e = x ** 2
    idx = np.where(e > e.max() * 0.01)[0]
    dur = float((idx[-1] - idx[0]) / sr) if len(idx) else 0.0
    return {"dip": dip, "cutoff": cutoff, "rerise": rerise,
            "burst": burst, "dur": dur}


def _levinson(r, order):
    a = np.zeros(order + 1)
    e = r[0]
    a[0] = 1.0
    for i in range(1, order + 1):
        # NOTE (fixed 2026-09-25): the sum MUST start at j=1. Including
        # j=0 (a[0]*r[i] == r[i]) cancels the numerator exactly, forcing
        # k==0 for all i and zeroing every LPC coefficient. Tier-1
        # formant reads silently fell through to the spectral peak-pick
        # fallback; B0 evidence re-run below to re-certify.
        acc = sum(a[j] * r[i - j] for j in range(1, i))
        k = (r[i] - acc) / (e + 1e-12)
        a[i] = k
        for j in range(1, i):
            a[j] = a[j] - k * a[i - j]
        e *= 1.0 - k * k
    return a


def lpc_formants(x, sr=SR, order=16, bw_max=500.0, n_formants=2):
    """F1..Fn via LPC roots (whole voiced span, pre-emph 0.97).

    order 16 @16kHz (nasalized vowels need the extra poles), BW<500.
    Falls back to spectral peak-picking when LPC roots degenerate.
    n_formants=2 default preserves Tier-1 behavior EXACTLY (evidence
    invariance gated by re-running verify_can_b0 byte-identical).
    Returns tuple of length n_formants (nan-padded if both fail).
    """
    x = np.asarray(x, float)
    if len(x) < int(0.05 * sr):
        return (float("nan"), float("nan"))
    fr = x.copy()
    fr = np.append(fr[0], fr[1:] - 0.97 * fr[:-1]) * np.hanning(len(fr))
    r = np.correlate(fr, fr, mode="full")[len(fr) - 1:len(fr) + order + 1]
    out = (float("nan"), float("nan"))
    if r[0] > 0:
        a = _levinson(r / (r[0] + 1e-12), order)
        formants = []
        for rt in np.roots(np.concatenate([[1.0], -a[1:]])):
            if abs(rt) < 1e-9 or rt.imag < 0:
                continue
            freq = math.atan2(rt.imag, rt.real) * sr / (2.0 * math.pi)
            bw = -math.log(abs(rt) + 1e-12) * sr / math.pi
            if bw < bw_max and freq > 150.0:
                formants.append((freq, bw))
        formants.sort()
        if len(formants) >= n_formants:
            out = tuple(float(f[0]) for f in formants[:n_formants])
    if not np.isfinite(out).all():
        db, freq = spectrum_avg(x, sr)
        pk = []
        for k in range(1, len(db) - 1):
            if db[k] > db[k - 1] and db[k] >= db[k + 1] and freq[k] > 200:
                pk.append((db[k], freq[k]))
        pk.sort(reverse=True)
        if len(pk) >= n_formants:
            f = sorted([p[1] for p in pk[:n_formants]])
            out = tuple(float(v) for v in f)
    while len(out) < n_formants:
        out = out + (float("nan"),)
    return out[:n_formants]


def spectrum_avg(x, sr=SR, n_fft=1024):
    mags = []
    for s in range(0, max(len(x) - n_fft, 1), n_fft // 2):
        seg = x[s:s + n_fft]
        if len(seg) < n_fft:
            seg = np.pad(seg, (0, n_fft - len(seg)))
        mags.append(np.abs(np.fft.rfft(seg * np.hanning(n_fft))))
    m = np.mean(mags, axis=0)
    return 20.0 * np.log10(m + 1e-12), np.fft.rfftfreq(n_fft, 1.0 / sr)


def antiresonance(x, sr=SR, fmin=400.0, fmax=3000.0, f0=None):
    """Nasal-zero probe robust to high-f0 harmonic ripple.

    Harmonic valleys (spacing f0) masquerade as zeros. With the file's
    measured f0 (from the Track D audio gate), mask +-35 Hz around every
    harmonic, then take the deepest REMAINING valley vs the interpolated
    harmonic envelope. Without f0 the metric is unusable (documented).
    Returns (depth_dB, freq) or (nan, nan).
    """
    db, fr = spectrum_avg(x, sr)
    df = fr[1] - fr[0]
    use = db.copy()
    if f0 is not None and f0 > 0:
        # Mask half-width in HZ (not bins): 35 Hz each side.
        hw = max(1, int(round(35.0 / df)))
        h = 1
        while h * f0 < fmax + 200:
            k = int(round(h * f0 / df))
            use[max(0, k - hw):k + hw + 1] = np.nan
            h += 1
    m = (fr >= fmin) & (fr <= fmax) & np.isfinite(use)
    if not m.any():
        return (float("nan"), float("nan"))
    band, fband = use[m], fr[m]
    k = int(np.nanargmin(band))
    depth = float(np.nanmax(band) - band[k])
    return (depth, float(fband[k]))
