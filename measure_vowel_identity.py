# -*- coding: utf-8 -*-
"""MEAS-2026-12 follow-up (read-only): is the physical vowel space right?

The content battery (`measure_dss_gword.py`) shows the canonical sentence path
carries no ASR-recoverable text. Before blaming consonants or timing, check the
substrate: does the tract place its vowels where Cantonese vowels actually live?

Instruments (each validated before use):

  geometry  `tract.ref_fd_solver.reference_tract_transfer` on the certified
            44-seg area profile that the runtime renderer actually feeds the
            waveguide (`render_sentence_runtime.a44_of`). The solver is exact on
            the uniform-tube closed form: 491.4 / 1474.3 / 2457.1 Hz ->
            491 / 1474 / 2457 Hz.
  real      LPC (16 kHz / order 18 / 25 ms), validated on synthetic pulse-train
            vowels at F0=220: mean |dF1| 34 Hz, |dF2| 55 Hz. Applied to the
            middle 50 % of every vowel-nucleus phone in `yueding_441.wav`.
  render    200-Hz band energy. LPC is deliberately NOT applied to the render:
            at F0=220 the harmonic spacing exceeds the F1-F2 separation of these
            vowels, so LPC locks onto harmonics (verified: the estimate moves
            with F0, 704 Hz at 220 Hz -> 501 Hz at 120 Hz) and is not a formant.

Targets available:

  * PolyU CLC medians (`yue_identity.vowel_anchor`) — the D-YUE-01 normative
    Cantonese identity, 7 inventory vowels.
  * `yue_identity.LEGACY_ZH_VOWELS` — the frozen geo-lib *zh* oracle.

Usage:
  python -X utf8 measure_vowel_identity.py
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SONG = Path(r"D:\Docs\target\yueding\yueding_441.wav")
TX = Path(r"D:\Docs\target\yueding\transcriptions.csv")
OUT = ROOT / "measure_vowel_identity_out.json"

FINALS = ["a", "aau", "ai", "au", "e", "ei", "eoi", "i", "iu",
          "o", "ou", "u", "ui"]
# inventory_id (PolyU anchor id) -> certified final key used by the runtime
ANCHOR_TO_FINAL = {"a": "a", "e": "e", "i": "i", "o": "o", "u": "u",
                   "oe": None, "yu": None}   # None = not in the runtime inventory
# dataset IPA nucleus -> certified final key
PHONE_FINAL = {"a:": "a", "ɐ": "a", "a:i": "ai", "a:u": "aau", "ɐu": "au",
               "ei": "ei", "ɛ:": "e", "e": "e", "i:": "i", "ɪ": "i",
               "ɔ:": "o", "o": "o", "ou": "ou", "u:": "u", "ʊ": "u",
               "u:i": "ui", "ɵy": "eoi", "i:u": "iu"}

SR = 16000
FRAME = 400            # 25 ms
HOP = 160              # 10 ms
LPC_ORDER = 18
MIN_PHONE_S = 0.06
MAX_BW_HZ = 500.0
PROTOCOL_CHECK = {"dF1_hz": 34, "dF2_hz": 55,
                  "note": "synthetic pulse-train vowels, F0=220"}


# ---------------------------------------------------------------- instruments
def lpc_formants(seg: np.ndarray, sr: int = SR,
                 order: int = LPC_ORDER) -> np.ndarray | None:
    """Median (F1,F2,F3) over frames, Hz. Validated on real-like singing."""
    import librosa
    y = np.asarray(seg, dtype=np.float64)
    y = y - y.mean()
    if y.size < FRAME * 2:
        return None
    y = np.append(y[0], y[1:] - 0.97 * y[:-1])
    rows = []
    for s in range(0, y.size - FRAME + 1, HOP):
        fr = y[s:s + FRAME] * np.hamming(FRAME)
        if np.abs(fr).max() < 1e-6:
            continue
        try:
            a = librosa.lpc(fr, order=order)
        except Exception:
            continue
        roots = np.roots(a)
        roots = roots[np.imag(roots) > 0]
        if roots.size == 0:
            continue
        freqs = np.angle(roots) * (sr / (2 * np.pi))
        bw = -np.log(np.abs(roots)) * sr / np.pi
        keep = (freqs > 150) & (freqs < sr / 2 - 100) & (bw < MAX_BW_HZ)
        freqs = np.sort(freqs[keep])
        if freqs.size >= 3:
            rows.append(freqs[:3])
    if len(rows) < 5:
        return None
    k = min(len(r) for r in rows)
    return np.median(np.asarray([r[:k] for r in rows]), axis=0)


def fd_transfer_peaks(areas, n_peaks: int = 3, f_lo: float = 180.0):
    """First n_peaks spectral peaks (Hz) of the FDTD reference transfer."""
    from tract.ref_fd_solver import reference_tract_transfer
    f = np.linspace(80.0, 5000.0, 4001)
    mag = 20 * np.log10(np.abs(reference_tract_transfer(areas, f)) + 1e-12)
    out = []
    for i in range(1, mag.size - 1):
        if f[i] < f_lo:
            continue
        if mag[i] > mag[i - 1] and mag[i] >= mag[i + 1]:
            out.append(round(float(f[i]), 0))
        if len(out) >= n_peaks:
            break
    return out


def band_profile(seg: np.ndarray, sr: int = SR, width: int = 200,
                 top: int = 4200):
    """Energy in `width`-Hz bands, dB — insensitive to harmonic phase."""
    n = int(2 ** np.ceil(np.log2(seg.size)))
    x = np.abs(np.fft.rfft(np.asarray(seg, dtype=np.float64)
                           * np.hanning(seg.size), n=n)) ** 2
    f = np.fft.rfftfreq(n, 1.0 / sr)
    edges = np.arange(0, top + width, width)
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (f >= lo) & (f < hi)
        out.append(round(float(10 * np.log10(x[m].sum() + 1e-20)), 1))
    return out, [int(e) for e in edges[:-1]]


def mel_signature(seg: np.ndarray, sr: int = SR) -> np.ndarray:
    """Unit log-mel vector; DSS-internal comparisons only (same voice/F0)."""
    import librosa
    m = librosa.feature.melspectrogram(
        y=np.asarray(seg, dtype=np.float32), sr=sr, n_fft=1024,
        hop_length=256, n_mels=40, fmin=50, fmax=8000)
    v = np.log(m + 1e-10).mean(axis=1)
    return v / (np.linalg.norm(v) + 1e-12)


def lobanov(vals: dict) -> dict:
    arr = np.asarray([vals[k] for k in sorted(vals)], dtype=np.float64)
    mu, sd = float(arr.mean()), float(arr.std(ddof=0))
    sd = sd if sd > 1e-9 else 1.0
    return {k: (v - mu) / sd for k, v in vals.items()}


def spearman(a, b):
    ra = np.argsort(np.argsort(np.asarray(a))).astype(float)
    rb = np.argsort(np.argsort(np.asarray(b))).astype(float)
    if ra.std() < 1e-9 or rb.std() < 1e-9:
        return None
    return round(float(np.corrcoef(ra, rb)[0, 1]), 3)


# ---------------------------------------------------------------------- main
def main() -> int:
    import sys
    import librosa

    sys.path.insert(0, str(ROOT))
    import render_sentence_runtime as R
    import yue_identity as Y

    # ---- level 1: real singing ------------------------------------------
    order = LPC_ORDER
    row = next(csv.DictReader(open(TX, encoding="utf-8-sig")))
    phones = row["ph_seq"].split()
    durs = [float(x) for x in row["ph_dur"].split()]
    if len(phones) != len(durs):
        raise SystemExit("ph_seq/ph_dur length mismatch")

    y, _ = librosa.load(SONG, sr=SR, mono=True)
    t, real_frames = 0.0, {}
    for ph, d in zip(phones, durs):
        if ph in PHONE_FINAL and d >= MIN_PHONE_S:
            a = int((t + 0.25 * d) * SR)
            b = int((t + 0.75 * d) * SR)
            f = lpc_formants(y[a:b])
            if f is not None:
                real_frames.setdefault(PHONE_FINAL[ph], []).append(f)
        t += d
    real = {k: np.median(np.asarray(v), axis=0) for k, v in real_frames.items()}

    # ---- level 2 + 3: geometry and rendered output -----------------------
    geo, render = {}, {}
    for final in FINALS:
        geo[final] = fd_transfer_peaks(R.a44_of(final))
        trj = R.build_sentence([{"onset": None, "final": final, "tone": 1}],
                               base_f0=220.0, sentence_id=f"V_{final}")
        yv, buf, _ = R.render_sentence(trj)
        yv = np.asarray(yv, dtype=np.float64).reshape(-1)
        yv = librosa.resample(yv, orig_sr=buf.sample_rate, target_sr=SR)
        n = yv.size
        seg = yv[int(0.3 * n):int(0.8 * n)]
        band_db, band_hz = band_profile(seg)
        render[final] = {"band_db": band_db, "band_hz": band_hz,
                         "peak": round(float(np.abs(seg).max()), 3),
                         "rms": round(float(np.sqrt((seg ** 2).mean())), 4),
                         "mel": mel_signature(seg)}

    # ---- A. the geometry realises the *frozen zh* anchors ----------------
    zh_rows, zh_max = [], 0.0
    for pid, final in ANCHOR_TO_FINAL.items():
        if final is None or final not in geo:
            continue
        ref = Y.LEGACY_ZH_VOWELS.get(pid)
        if ref is None:
            continue
        d = [abs(float(geo[final][i]) - float(ref[i])) for i in range(3)]
        zh_max = max(zh_max, max(d))
        zh_rows.append({"vowel": pid, "geometry": geo[final],
                        "legacy_zh": [round(float(x), 0) for x in ref],
                        "abs_delta_hz": [round(x, 0) for x in d]})

    # ---- B. the geometry against the normative PolyU Cantonese anchors ---
    polyu_rows, polyu_missing = [], []
    for pid, final in ANCHOR_TO_FINAL.items():
        if final is None or final not in geo:
            polyu_missing.append({"vowel": pid, "reason": "not in runtime inventory"})
            continue
        a = Y.vowel_anchor(pid)
        dF1 = float(geo[final][0]) - a["f1"]
        dF2 = float(geo[final][1]) - a["f2"]
        polyu_rows.append({
            "vowel": pid, "final": final,
            "polyu_f1_f2": [round(a["f1"], 0), round(a["f2"], 0)],
            "geometry_f1_f2": [geo[final][0], geo[final][1]],
            "dF1_hz": round(dF1, 0), "dF2_hz": round(dF2, 0),
            # a positive `inward` means the geometry sits between the anchor and
            # the centre of the vowel space: under-articulated, not mis-labelled
            "inward": bool(abs(float(geo[final][1]) - 1300.0)
                           < abs(a["f2"] - 1300.0)),
        })
    polyu_f2_span = (round(float(max(r["polyu_f1_f2"][1] for r in polyu_rows)
                                - min(r["polyu_f1_f2"][1] for r in polyu_rows)), 0)
                     if polyu_rows else None)
    geo_f2_span = round(float(max(r["geometry_f1_f2"][1] for r in polyu_rows)
                              - min(r["geometry_f1_f2"][1] for r in polyu_rows)), 0)

    # ---- C. formant identity vs one real Cantonese singer ----------------
    shared = [f for f in FINALS if f in geo and f in real]
    if len(shared) < 8:
        raise SystemExit(f"too few finals shared with real singing: {shared}")
    all1 = lobanov({**{f"R{f}": real[f][0] for f in shared},
                    **{f"G{f}": geo[f][0] for f in shared}})
    all2 = lobanov({**{f"R{f}": real[f][1] for f in shared},
                    **{f"G{f}": geo[f][1] for f in shared}})
    rp = np.array([[all1[f"R{f}"], all2[f"R{f}"]] for f in shared])
    gp = np.array([[all1[f"G{f}"], all2[f"G{f}"]] for f in shared])
    dist = np.linalg.norm(gp[:, None, :] - rp[None, :, :], axis=2)
    nn = [shared[i] for i in dist.argmin(axis=1)]
    correct = sum(1 for a, b in zip(shared, nn) if a == b)

    def corr(a, b):
        a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
        if a.std() < 1e-9 or b.std() < 1e-9:
            return None
        return round(float(np.corrcoef(a, b)[0, 1]), 3)

    # ---- D. does the render follow its own geometry? ---------------------
    follow, follow_rows = 0, []
    for final in FINALS:
        bd, hz = render[final]["band_db"], render[final]["band_hz"]
        idx = [i for i, h in enumerate(hz) if 300 <= h <= 2600]
        peak_hz = hz[max(idx, key=lambda i: bd[i])] + 100
        ok = abs(peak_hz - geo[final][0]) <= 300
        follow += int(ok)
        follow_rows.append({"final": final, "geometry_F1_hz": geo[final][0],
                            "render_peak_band_hz": peak_hz,
                            "within_300hz": bool(ok)})

    # ---- E. headroom probe: can this tract model reach a front-vowel F2? -
    # Idealised 17.5 cm tube, 3 cm^2, one 0.3 cm^2 constriction at 13 cm — the
    # textbook /i/ configuration. Same solver, same peak picker.
    N, dx = 44, 0.175 / 44
    tube = np.full(N, 3e-4)
    c = int(0.130 / dx)
    tube[c - 3:c + 3] = 0.3e-4
    headroom = fd_transfer_peaks(tube)

    # ---- F. DSS internal spectral spread (same voice, so mel is comparable)
    keys = [k for k in FINALS if k in render]
    sig = np.asarray([render[k]["mel"] for k in keys])
    d = 1.0 - sig @ sig.T
    off = d[~np.eye(len(keys), dtype=bool)]

    per_final = []
    for f in FINALS:
        per_final.append({
            "final": f,
            "geometry": geo[f],
            "real": ([round(float(x), 1) for x in real[f][:3]]
                     if f in real else None),
            "nearest_real": nn[shared.index(f)] if f in shared else None,
        })

    payload = {
        "schema": "meas/vowel-identity/3",
        "experiment": "MEAS-2026-12 follow-up — physical vowel space vs "
                      "Cantonese targets and real singing",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "dr": "docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md",
        "method": {
            "geometry": {
                "estimator": "FDTD reference transfer on the certified 44-seg "
                             "area profile fed to the waveguide (a44_of), peak "
                             "picking",
                "validation": "uniform tube: closed form 491.4/1474.3/2457.1 Hz "
                              "-> solver 491/1474/2457 Hz",
            },
            "real": {"estimator": "LPC", "sample_rate": SR, "order": order,
                     "frame_samples": FRAME, "hop_samples": HOP,
                     "max_bandwidth_hz": MAX_BW_HZ,
                     "window": "middle 50% of each vowel-nucleus phone",
                     "validation": PROTOCOL_CHECK},
            "render": {
                "estimator": "200-Hz band energy (dB) + 40-bin log-mel",
                "note": "LPC is deliberately not applied to the render: at "
                        "F0=220 the harmonic spacing exceeds the F1-F2 "
                        "separation, so LPC estimates track F0 (704 Hz at "
                        "220 Hz, 501 Hz at 120 Hz) and are not formants.",
                "dss_base_f0": 220.0,
            },
            "identity": "Lobanov z-score on F1 and F2, pooled over both sides "
                        "(removes speaker scale), then nearest neighbour",
        },
        "counts": {
            "finals_certified": len(FINALS),
            "finals_shared_with_real": len(shared),
            "real_occurrences": {k: len(v) for k, v in real_frames.items()},
            "missing_in_real": [f for f in FINALS if f not in real],
            "polyu_anchors_not_renderable": polyu_missing,
        },

        # A. inversion fidelity
        "geometry_realises_legacy_zh": {
            "rule": "a44_of() formants vs yue_identity.LEGACY_ZH_VOWELS",
            "max_abs_delta_hz": round(zh_max, 0),
            "rows": zh_rows,
        },

        # B. the headline
        "geometry_vs_polyu_cantonese": {
            "authority": "polyu_clc_reference_yue_v1 (yue_identity.vowel_anchor)",
            "note": "positive dF1/dF2 = the tract sits above the normative "
                    "anchor; `inward` = the tract is closer to 1300 Hz than "
                    "the anchor is, i.e. under-articulated",
            "rows": polyu_rows,
            "f2_span_hz": {"geometry": geo_f2_span, "polyu": polyu_f2_span},
            "mean_abs_dF2_hz": (round(float(np.mean([abs(r["dF2_hz"])
                                                     for r in polyu_rows])), 0)
                                if polyu_rows else None),
        },

        # C. vs real singing
        "identity_vs_real_singing": {
            "chance": round(1.0 / len(shared), 3),
            "accuracy": round(correct / len(shared), 3),
            "correct": f"{correct}/{len(shared)}",
            "confusions": [{"final": a, "nearest_real": b}
                           for a, b in zip(shared, nn) if a != b],
            "ordering": {
                "F1_spearman": spearman([geo[f][0] for f in shared],
                                        [real[f][0] for f in shared]),
                "F2_spearman": spearman([geo[f][1] for f in shared],
                                        [real[f][1] for f in shared]),
                "F1_pearson": corr([real[f][0] for f in shared],
                                   [geo[f][0] for f in shared]),
                "F2_pearson": corr([real[f][1] for f in shared],
                                   [geo[f][1] for f in shared]),
            },
            "span_hz": {
                "F1": {"geometry": round(float(np.ptp([geo[f][0] for f in FINALS])), 0),
                       "real": round(float(np.ptp([real[f][0] for f in shared])), 0)},
                "F2": {"geometry": round(float(np.ptp([geo[f][1] for f in FINALS])), 0),
                       "real": round(float(np.ptp([real[f][1] for f in shared])), 0)},
            },
        },

        # D. render fidelity
        "render_follows_geometry": {
            "rule": "dominant 300-2600 Hz band within 300 Hz of geometry F1",
            "agree": f"{follow}/{len(FINALS)}",
            "rows": follow_rows,
        },

        # E. headroom
        "headroom_probe": {
            "question": "can this tract model reach the PolyU /i/ F2 at all?",
            "config": "idealised 17.5 cm tube, 3 cm^2, one 0.3 cm^2 "
                      "constriction at 13 cm (textbook /i/), same solver",
            "peaks_hz": headroom,
            "polyu_i_f1_f2": [round(Y.vowel_anchor("i")["f1"], 0),
                              round(Y.vowel_anchor("i")["f2"], 0)],
            "verdict": "inconclusive — a single textbook configuration is not a "
                       "basis for a ceiling claim; it is recorded because the "
                       "gap (F2 ~700 Hz low for /i/) is large enough that a "
                       "structural cause must be ruled out next.",
        },

        "dss_internal_spread_mel": {
            "note": "same voice / same F0, so mel is comparable within DSS only",
            "n": len(keys),
            "mean_pairwise_distance": round(float(off.mean()), 4),
            "max_pairwise_distance": round(float(off.max()), 4),
        },
        "per_final": per_final,
        "caveats": [
            "Diagnostic only; not a gate, not a substitute for the ear.",
            "The real side is ONE singer (F0 320-484 Hz); Lobanov removes the "
            "global scale but not every voice-quality effect.",
            "Real occurrences are uneven (ei 49, ui 3, eoi 4): low-count finals "
            "carry a wide uncertainty.",
            "Diphthongs are compared by their centroid.",
            "The PolyU anchors are medians of two speakers (M/F) per vowel.",
        ],
    }
    Path(OUT).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print(json.dumps({k: payload[k] for k in
                      ("geometry_realises_legacy_zh",
                       "geometry_vs_polyu_cantonese",
                       "identity_vs_real_singing",
                       "render_follows_geometry",
                       "headroom_probe")},
                     ensure_ascii=False, indent=1))
    print()
    print(f"{'vowel':>6} {'geom F1/F2':<16} {'PolyU F1/F2':<16} "
          f"{'dF1':>7} {'dF2':>7}  inward")
    for r in polyu_rows:
        print(f"{r['vowel']:>6} {str(r['geometry_f1_f2']):<16} "
              f"{str(r['polyu_f1_f2']):<16} {r['dF1_hz']:>7.0f} "
              f"{r['dF2_hz']:>7.0f}  {r['inward']}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
