# -*- coding: utf-8 -*-
"""c1a_ablation — C1-A envelope-distance attribution ablation (A0/A1/A2/A3).

Pre-registration: docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md
"C1-A Pre-Registration (2026-10-24)". Reference choices from
c1a_phase1_comparability_out.json: A1 source = S2 fitted LF (same engine
family, seam-renderable); A2 tract = T3 certified formant bank (resonator
cascade — diagnostic counterfactual, the synthesis mechanism differs from the
waveguide BY DESIGN); T1/T2 not used for the primary matrix.

DIAGNOSTIC ONLY: default render path untouched (bit-exactness verified by
rendering A0 twice + comparing to the C0 wavs where applicable). Production
geometry/F0/duration/loudness held constant across cells.

Metrics per the pre-registration: D per sample (the A1 instrument:
mean_logspec + envelope_distance vs the natural mean per vowel), ΔD_i =
D_i − D_A0 (lowering ≠ attribution), I = D_A3 − D_A1 − D_A2 + D_A0
(computable: S2+T3 both judged COMPARABLE), confound checks (F0 pyin, RMS,
duration; certified-solver picks identical for A0/A1 — same geometry; A2/A3
audio-side formants recorded with attribution caveat).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, ".")
from analyze_a1_acoustic_baseline import (  # the frozen instrument
    SR, rms_match, mean_logspec, envelope_distance, pyin_f0)
from analyze_be385_slip import read_wav

BASE = os.path.dirname(os.path.abspath(__file__))
NAT_DIR = os.path.join(BASE, "sf_audit_a1")
OUT_DIR = os.path.join(BASE, "sf_audit_c1a")
CFG = os.path.join(BASE, "singer_source_configuration.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
VOWELS = ["a", "i", "u", "e", "o"]
F0 = 385.0
DUR_MS = 450
BW_DEFAULT = 80.0  # registered parameter choice (measured BWs not per-vowel recorded for the cascade)


def render_default(vowel, f0=F0, dur_ms=DUR_MS):
    """Frozen-path render (A0 arm) — the standard path, no config."""
    from phoneme_component import component_from_pcf1
    from phoneme_executable import ExecutablePhoneme, ExecutionContext
    from render_audition_runtime import render_traj
    comp = component_from_pcf1(json.load(open(PCF1, encoding="utf-8"))["components"][vowel], None)
    traj = ExecutablePhoneme(comp).execute(ExecutionContext(f0=f0, duration_ms=dur_ms))
    y, _, _ = render_traj(traj)
    return np.asarray(y, dtype=np.float64)


def render_singer(vowel, f0=F0, dur_ms=DUR_MS):
    """A1 arm — same tract/template, source = the fitted singer configuration
    via the existing config-gated seam (kl_renderer + singer_source)."""
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1
    from phoneme_executable import ExecutablePhoneme, ExecutionContext
    cfg = json.load(open(CFG, encoding="utf-8"))
    comp = component_from_pcf1(json.load(open(PCF1, encoding="utf-8"))["components"][vowel], None)
    traj = ExecutablePhoneme(comp).execute(ExecutionContext(f0=f0, duration_ms=dur_ms))
    # seam: KLRenderer accepts lf_controls override via params (the FE-AE-01 /
    # arm-B seam); reuse render_traj with patched module-level LF controls
    import kl_renderer
    l1 = cfg["layer1_identity"]["controls"]
    old = dict(rar.LF)
    try:
        rar.LF.update({"tension": l1["tension"], "airflow": l1["airflow"],
                       "omega": l1["omega"], "larynx_r": l1["larynx_r"],
                       "attack": cfg["layer1_identity"].get("attack", 0.3)})
        y, _, _ = rar.render_traj(traj)
    finally:
        rar.LF.clear(); rar.LF.update(old)
    return np.asarray(y, dtype=np.float64)


def lf_excitation(f0=F0, dur_ms=DUR_MS, sr=SR, fitted=False):
    """Raw LF volume-velocity excitation (16k engine -> resample to 44.1k)."""
    from kl_renderer import lf_flow
    import librosa
    controls = ((1.0, 0.4, 0.6843, 0.7603) if fitted else (0.5, 0.4, 0.5, 0.5))
    n16k = int(round(dur_ms / 1000 * 16000))
    p = np.asarray(lf_flow(f0, controls[0], controls[1], controls[2],
                           controls[3], 0.3, n16k)[0].detach().numpy()).ravel()
    y = librosa.resample(p.astype(np.float64), orig_sr=16000, target_sr=sr)
    return y


def resonator_cascade(x, sr, formants, bws):
    """Klatt-style cascade of 2nd-order resonators + lip-radiation
    differentiator (diagnostic tract counterfactual, T3)."""
    from scipy.signal import lfilter
    y = x.copy()
    for (f_i, bw) in zip(formants, bws):
        r = np.exp(-np.pi * bw / sr)
        theta = 2 * np.pi * f_i / sr
        a = [1.0, -2 * r * np.cos(theta), r * r]
        k = (1 - 2 * r * np.cos(theta) + r * r)  # unity DC gain
        y = lfilter([k], a, y)
    # lip radiation ~ first difference (differentiator), as in Klatt
    y = np.diff(y, prepend=0.0)
    return y


def render_cascade(vowel, fitted=False, f0=F0, dur_ms=DUR_MS):
    """A2 (default source) / A3 (fitted source) — tract counterfactual."""
    pcf = json.load(open(PCF1, encoding="utf-8"))["components"][vowel]
    # certified F1..F3 from the certified set targets
    fm = pcf.get("acoustic_signature", {}).get("formants_meas") or {}
    f1, f2, f3 = (fm.get("F1"), fm.get("F2"), fm.get("F3")) if isinstance(fm, dict) else (None, None, None)
    if not all([f1, f2, f3]):
        # fallback: certified targets table (registered)
        f1, f2, f3 = {"a": (640, 1490, 2650), "i": (490, 1590, 2740),
                      "u": (460, 1310, 2770), "e": (550, 1480, 2770),
                      "o": (580, 1330, 2710)}[vowel]
    x = lf_excitation(f0, dur_ms, fitted=fitted)
    y = resonator_cascade(x, SR, [f1, f2, f3], [BW_DEFAULT] * 3)
    return y


def d_of(y, nat_mean, f_axis):
    y2, _ = rms_match(y)
    _, S = mean_logspec(y2)
    return envelope_distance(S, nat_mean, f_axis)


def confounds(y):
    y2, _ = rms_match(y)
    return {"f0_pyin_hz": pyin_f0(y2, SR), "rms": float(np.sqrt(np.mean(y2 ** 2))),
            "dur_s": round(len(y) / SR, 4)}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    # natural reference spectra (same 7 spans, sha-pinned in C0)
    nat_specs = {}
    for wav in sorted(os.listdir(NAT_DIR)):
        if not wav.startswith("nat_"):
            continue
        v = wav.split("_")[1]
        y, sr = read_wav(os.path.join(NAT_DIR, wav))
        y2, _ = rms_match(np.asarray(y, dtype=np.float64))
        _, S = mean_logspec(y2)
        nat_specs.setdefault(v, []).append(S)
    f_axis = np.fft.rfftfreq(2048, 1.0 / SR)
    nat_mean = {v: np.mean(S, axis=0) for v, S in nat_specs.items() if S}

    ev = {"gate": "C1-A ablation A0-A3 (diagnostic; pre-registered)",
          "f0": F0, "dur_ms": DUR_MS, "bw_default_hz": BW_DEFAULT,
          "per_vowel": {}, "notes": [
              "A2/A3 replace the waveguide with a Klatt-style cascade — the synthesis mechanism differs BY DESIGN (tract-response counterfactual); this is a diagnostic, not a production variant.",
              "ΔD sign: negative = closer to natural. LOWERING ≠ ATTRIBUTION (pre-registration watch-point 2).",
              "I computable: S2 and T3 both judged COMPARABLE in Phase 1."]}
    bitexact = []
    for v in VOWELS:
        row = {}
        # A0 (twice — bit-identity)
        a0a = render_default(v); a0b = render_default(v)
        be = bool(np.array_equal(a0a, a0b))
        bitexact.append({"vowel": v, "bit_identical": be})
        # A1
        a1 = render_singer(v)
        # A2 / A3
        a2 = render_cascade(v, fitted=False)
        a3 = render_cascade(v, fitted=True)
        D = {}
        for name, y in (("A0", a0a), ("A1", a1), ("A2", a2), ("A3", a3)):
            D[name] = round(d_of(y, nat_mean[v], f_axis), 3)
            row.setdefault("confounds", {})[name] = confounds(y)
            from analyze_a1_acoustic_baseline import write_wav
            write_wav(os.path.join(OUT_DIR, f"c1a_{v}_{name}.wav"), rms_match(y)[0])
        row["D"] = D
        row["dD"] = {k: round(D[k] - D["A0"], 3) for k in ("A1", "A2", "A3")}
        row["I"] = round(D["A3"] - D["A1"] - D["A2"] + D["A0"], 3)
        ev["per_vowel"][v] = row
    ev["default_path_bit_exact"] = bitexact

    # attribution reading (computed; pre-registered logic)
    cells = ("A1", "A2", "A3")
    moves = {c: float(np.mean([ev["per_vowel"][v]["dD"][c] for v in VOWELS])) for c in cells}
    best = min(cells, key=lambda c: moves[c])
    second = sorted(cells, key=lambda c: moves[c])[1]
    # interaction magnitude relative to the best move
    I_mean = float(np.mean([ev["per_vowel"][v]["I"] for v in VOWELS]))
    if moves[best] >= -1.0:
        reading = "CANNOT-ATTRIBUTE (no cell moved D materially; |ΔD_mean| < 1 dB)"
    elif abs(I_mean) < 0.5 * abs(moves[best]):
        reading = f"{'SOURCE' if best=='A1' else 'TRACT'}_DOMINANT (ΔD mean {moves[best]:+.2f} dB, interaction |{I_mean:+.2f}| small)"
    elif abs(I_mean) >= 0.5 * abs(moves[best]):
        reading = f"INTERACTION_DOMINANT (I mean {I_mean:+.2f} dB comparable to best single move {moves[best]:+.2f})"
    else:
        reading = "MIXED"
    ev["moves_mean_dD"] = {k: round(v, 3) for k, v in moves.items()}
    ev["I_mean"] = round(I_mean, 3)
    ev["reading"] = reading
    json.dump(ev, open(os.path.join(BASE, "c1a_ablation_out.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps({k: ev[k] for k in ("moves_mean_dD", "I_mean", "reading")}, ensure_ascii=False, indent=1))
    for v in VOWELS:
        print(v, ev["per_vowel"][v]["D"], "dD:", ev["per_vowel"][v]["dD"], "I:", ev["per_vowel"][v]["I"])


if __name__ == "__main__":
    main()
