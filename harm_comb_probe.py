# -*- coding: utf-8 -*-
"""harm_comb_probe: per-harmonic comb comparison, real vs canonical vs
LF-RD matched render, on word 怕 (same note both sides). Diagnostic for
the +27 dB H1/H2 differential between the SOURCE spectrum (-9 to -11 dB)
and the MATCHED RENDER (+17.7 dB)."""
import json

import librosa
import numpy as np

cons = json.loads(open("yueding_012_constraints.json",
                       encoding="utf-8").read())
s6 = cons["syllables"][6]
T0 = s6["t0_s"]
NUC = s6["nucleus"]["dur_s"]


def harm_comb(path, t0, nuc, skip=0.05):
    y, sr = librosa.load(path, sr=22050, mono=True)
    a = int((t0 + skip) * sr)
    b = int((t0 + nuc - 0.05) * sr)
    seg = y[a:b]
    f0, _, _ = librosa.pyin(seg, fmin=80, fmax=600, sr=sr,
                            frame_length=1024, center=False)
    f0 = np.asarray(f0)
    f0 = f0[~np.isnan(f0)]
    f0m = float(np.median(f0))
    NF = 4096
    w = seg[:min(len(seg), NF * 3)]
    S = np.abs(np.fft.rfft(w * np.hanning(len(w))))
    frq = np.fft.rfftfreq(len(w), 1.0 / sr)
    out = []
    for k in range(1, 9):
        m = S[np.abs(frq - k * f0m) < 0.04 * f0m].max()
        out.append(float(20 * np.log10(m + 1e-12)))
    return f0m, np.array(out)


def main() -> int:
    for name, p in (("real", "yueding_012_render/real.wav"),
                    ("canonical", "yueding_012_render/"
                                  "render_original_recovered.wav"),
                    ("LFrd0.8 matched", "yueding_012_render/lf_rd_scan/"
                                        "rd_0.8.wav")):
        f0m, h = harm_comb(p, T0, NUC)
        print(f"{name:16s} f0={f0m:6.1f}  rel H1: "
              + " ".join(f"{v - h[0]:+6.1f}" for v in h[1:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
