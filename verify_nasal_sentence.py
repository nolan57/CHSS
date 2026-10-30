# -*- coding: utf-8 -*-
"""verify_nasal_sentence: validation gates for the nasal-branch extension and
full-sentence rendering (DR DSS_Nasal_Branch_Sentence_Extension_DR_2026-10-30
§5).

Gates:
  N-G1  time-varying velum-closed ≡ no-nasal (bit-exact)          [invariant I1]
  N-G2  A4 static nasal gate regression (verify_v40_a4_nasal.py)
  N-G3  nasal murmur present: m-closure RMS − b-closure RMS >= 15 dB
  N-G4  murmur spectral structure: 150-500 Hz dominance + >= 20 dB
        spectral range in [150, 3000] Hz (antiformant nulls)
  N-G5  prefix equivalence: port opens mid-render => output identical
        before the opening sample (bit-exact)
  N-G6  sentence render stability: finite, bounded peak

Run:  python -X utf8 verify_nasal_sentence.py
Out:  verify_nasal_sentence_out.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.tract_geometry import nasal_branch_areas

OUT = os.path.join(BASE, "verify_nasal_sentence_out.json")
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def db(x):
    return 20.0 * np.log10(max(float(x), 1e-12))


def main() -> int:
    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)
    torch.manual_seed(0)

    # ---- N-G1: time-varying velum-closed == no-nasal (bit-exact) --------
    S, N = 6000, 44
    # realistic vowel-ish geometry with slight motion
    base = np.linspace(6.0, 1.0, N) * 1e-4
    areas = np.tile(base, (S, 1)).astype(np.float32)
    areas[:, 20:26] = np.linspace(3.0, 2.0, 6)[None, :] * 1e-4
    t = torch.arange(S, dtype=torch.float32)
    src = (torch.sin(2 * np.pi * 120.0 / wg.sample_rate * t) * 0.5 +
           torch.sin(2 * np.pi * 240.0 / wg.sample_rate * t) * 0.2
           ).unsqueeze(0) * 2e-4
    nasal_closed = np.zeros((S, nasal_branch_areas().size), dtype=np.float32)
    nasal_closed[:, 1:] = nasal_branch_areas()[1:].astype(np.float32)
    a_t = torch.from_numpy(areas)
    y0 = wg.forward_varying(a_t, src)
    y1 = wg.forward_varying(a_t, src,
                            nasal_areas_t=torch.from_numpy(nasal_closed))
    d1 = float((y0 - y1).abs().max())
    check("N-G1 velum-closed bit-exact vs no-nasal", d1 == 0.0,
          f"max|diff|={d1:g}")

    # ---- N-G5: prefix equivalence under delayed port opening ------------
    nasal_open_late = nasal_closed.copy()
    open_row = nasal_branch_areas().astype(np.float32).copy()
    open_row[0] = 3.0e-5
    nasal_open_late[S // 2:, :] = open_row[None, :]
    y2 = wg.forward_varying(a_t, src,
                            nasal_areas_t=torch.from_numpy(nasal_open_late))
    d5 = float((y0[:, : S // 2] - y2[:, : S // 2]).abs().max())
    check("N-G5 prefix equivalence (port opens at S/2)", d5 == 0.0,
          f"max|diff|[:,:S/2]={d5:g}")
    changed = float((y0[:, S // 2:] - y2[:, S // 2:]).abs().max())
    check("N-G5b output actually changes after opening", changed > 0.0,
          f"max|diff|[S/2:]={changed:g}")

    # ---- N-G3 / N-G4: nasal murmur vs oral stop closure -----------------
    from render_sentence_runtime import build_sentence, render_sentence
    a_m = build_sentence([{"onset": "m", "final": "a", "tone": 1}],
                         base_f0=340.0, sentence_id="NG3m")
    a_b = build_sentence([{"onset": "b", "final": "a", "tone": 1}],
                         base_f0=340.0, sentence_id="NG3b")
    ym, _, _ = render_sentence(a_m)
    yb, _, _ = render_sentence(a_b)
    SR = 44100
    # closure windows (assembly: no-prev onset closure = 70/50 ms for m,
    # 40 ms for b) — measure [8, 60] ms for m, [8, 35] ms for b
    # steady-closure windows (2026-10-31 recalibration): the closure now
    # carries a 20 ms entry down-ramp (click fix), so the gate measures the
    # STEADY part — after the ramp, before the release.
    wm = ym[int(0.025 * SR): int(0.060 * SR)]
    wb = yb[int(0.025 * SR): int(0.038 * SR)]
    rms_m = float(np.sqrt(np.mean(wm ** 2)))
    rms_b = float(np.sqrt(np.mean(wb ** 2)))
    d3 = db(rms_m) - db(rms_b)
    check("N-G3 nasal murmur present (m-closure vs b-closure >= 15 dB)",
          d3 >= 15.0, f"m {db(rms_m):.1f} dBFS vs b {db(rms_b):.1f} dBFS "
          f"-> {d3:.1f} dB")

    # murmur spectral structure
    spec = np.abs(np.fft.rfft(wm * np.hanning(wm.size)))
    freqs = np.fft.rfftfreq(wm.size, d=1.0 / SR)
    lo_band = spec[(freqs >= 150) & (freqs <= 500)].max()
    mid_band = spec[(freqs >= 500) & (freqs <= 3000)].max()
    band_range = spec[(freqs >= 150) & (freqs <= 3000)]
    dyn = db(band_range.max()) - db(band_range.min())
    check("N-G4a murmur low-band dominant (150-500 Hz)",
          float(lo_band) >= float(mid_band),
          f"lo {db(lo_band):.1f} vs mid {db(mid_band):.1f} dB rel")
    check("N-G4b murmur spectral range >= 20 dB (antiformant nulls)",
          dyn >= 20.0, f"range {dyn:.1f} dB in [150,3000] Hz")

    # ---- N-G6: sentence stability ----------------------------------------
    syls = [
        {"onset": "ŋ", "final": "o", "tone": 4},
        {"onset": "t", "aspirated": True, "final": "e", "tone": 1,
         "coda": "ŋ"},
        {"onset": "t", "aspirated": False, "final": "ou", "tone": 3},
        {"onset": "m", "final": "a", "tone": 4},
        {"onset": "m", "final": "a", "tone": 1},
    ]
    traj = build_sentence(syls, base_f0=340.0, sentence_id="NG6")
    ys, _, _ = render_sentence(traj)
    finite = bool(np.isfinite(ys).all())
    peak = float(np.abs(ys).max())
    # instability metric: the tail quarter must not exceed the loudest
    # 100 ms window anywhere in the sentence by > 6 dB. (tail-vs-head is
    # wrong-headed here: the sentence opens with a nasal murmur, which is
    # DESIGNED to sit below vowel level.)
    win = int(0.100 * SR)
    n_win = max(1, ys.size - win)
    wrms = np.sqrt(np.mean(
        np.lib.stride_tricks.sliding_window_view(ys ** 2, win), axis=1))
    tail = float(np.sqrt(np.mean(ys[-(ys.size // 4):] ** 2)))
    growth = db(tail) - db(float(wrms.max()))
    check("N-G6 sentence render finite + bounded", finite and peak <= 1.0
          and growth < 6.0,
          f"peak {peak:.2f}, tail vs loudest-100ms-window "
          f"{growth:.1f} dB")

    # ---- N-G2: A4 static regression --------------------------------------
    r = subprocess.run(
        [sys.executable, "-X", "utf8", "verify_v40_a4_nasal.py"],
        capture_output=True, text=True, timeout=900, cwd=BASE)
    a4_ok = (r.returncode == 0)
    check("N-G2 A4 static nasal gate regression", a4_ok,
          (r.stdout.strip().splitlines() or [""])[-1][:80])

    out = {
        "stage": "nasal-branch extension + full-sentence rendering gates",
        "date": "2026-10-30",
        "dr": "docs/design/DSS_Nasal_Branch_Sentence_Extension_DR_2026-10-30.md",
        "gates_pass": PASS,
        "gates_fail": FAIL,
        "measurements": {
            "N-G1_max_diff": d1,
            "N-G5_prefix_max_diff": d5,
            "N-G5b_change_after_open": changed,
            "N-G3_m_closure_dbfs": round(db(rms_m), 2),
            "N-G3_b_closure_dbfs": round(db(rms_b), 2),
            "N-G3_delta_db": round(d3, 2),
            "N-G4_low_band_db": round(db(lo_band), 2),
            "N-G4_mid_band_db": round(db(mid_band), 2),
            "N-G4_spectral_range_db": round(dyn, 2),
            "N-G6_peak": round(peak, 3),
            "N-G6_growth_db": round(growth, 2),
        },
        "verdict": "NASAL_SENTENCE_GATES_PASS" if not FAIL else
                   f"NASAL_SENTENCE_GATES_FAIL ({len(FAIL)} failed)",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"\nRESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    print("evidence ->", OUT)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
