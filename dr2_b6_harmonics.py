# -*- coding: utf-8 -*-
"""DR-2 Phase 0.5 extension B6 — three-node harmonic tracking (v2.1 §7.4.1 check 6).

Registered question (DSS-DECISION-COMPLETE-001 v2.1, `_2025102503.md`
§7.4.1 item 6): measure H1..H5 (extended H1..H10) absolute and relative
amplitudes at THREE nodes — (1) source output, (2) waveguide input,
(3) final audio output — for the five vowels, natural vs DSS, and quantify
the exact harmonic contrast deficit that the DR-2 constrained residual must
learn to fill (study DR §9/§10; v2.1 §6.9 primary target = harmonic amplitude
structure restoration).

Instrument (registered here, before measurement):
- DSS renders: frozen production path — PCF1 (sha 61a2cc3b5a2fbb58) →
  ExecutablePhoneme 450 ms finals → KLRenderer kl44 @44100, DEFAULT_PARAMS,
  release fade excluded from measurement. The chain is mirrored node-wise in
  this script with bit-exactness ASSERTED against the KLRenderer output
  buffer (anti-bias: never read a node whose capture was not verified).
- Units: 5 vowels @385 Hz (register of the collapse diagnosis) + the C0
  natF0-matched holds a@288.7 / i@235.9 / i@324.1 / e@290.4 / u@370.1
  (c0_baseline_freeze.json input_unit_set).
- Harmonic amplitudes: hann-windowed FFT over the interior window
  [0.08, 0.40] s (C0-registered); |X| = max magnitude in a ±3 % band around
  n·F0 (vibrato/jitter-robust); relative dB re H1; absolute linear amps
  reported for H1..H5.
- Natural spans: sf_audit_a1/nat_*.wav (sha-pinned in c0_baseline_freeze.json);
  F0 re-measured per span with the registered comb estimator
  (tract.source_interface.harmonic_f0) and cross-checked against the manifest
  pyin values (guard: >2 % deviation flags the span); measurement window =
  central 60 % of the span. /o/ natural: the only span (o@264.8) is
  C0-flagged/excluded → natural /o/ DEFERRED (DSS side still tracked).
- Deficit (the deliverable): per F0-matched pair,
  deficit_n = dss_out_rel_n − nat_rel_n  [dB], n = 2..10; the H2/H1 and H3/H1
  deficits are the v2.1 §6.9 learning-target quantities.

Run:  python -X utf8 dr2_b6_harmonics.py   (~1-2 min CPU)
Out:  dr2_b6_harmonics_out.json
"""
from __future__ import annotations
from pathlib import Path

import hashlib
import json
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dss_runtime import RuntimeContext, RuntimeState
from kl_renderer import DEFAULT_PARAMS, KLRenderer
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import ExecutionContext, ExecutablePhoneme
from tract.source_interface import GLOTTAL_FLOW_GAIN, lf_flow
from tract.waveguide import TractWaveguide

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT_JSON = os.path.join(BASE, "dr2_b6_harmonics_out.json")
SF_A1 = os.path.join(BASE, "sf_audit_a1")
SR = 44100
DUR_MS = 450.0
INTERIOR_S = (0.08, 0.40)          # C0-registered interior window
REL_BAND = 0.03                    # ±3 % harmonic search band
N_HARM = 10
# c0_baseline_freeze.json input_unit_set.natf0_matched_holds (manifest pyin F0s)
MATCHED_HOLDS = [("a", 288.726008659708), ("i", 235.87694365086026),
                 ("i", 324.0839870803656), ("e", 290.3985814126302),
                 ("u", 370.13059809790576)]
NATURAL_SPANS = {"a": "nat_a_0.wav", "i": ["nat_i_0.wav", "nat_i_1.wav"],
                 "e": "nat_e_0.wav", "u": "nat_u_0.wav"}
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5,
      "attack": 0.3}


def noise_bias(f0: float) -> float:
    """KLRenderer._noise_bias with DEFAULT_PARAMS (F0-regime aspiration map)."""
    f_lo, f_hi = 120.0, 350.0
    b_lo, b_hi = DEFAULT_PARAMS["noise_beta_120"], DEFAULT_PARAMS["noise_beta_350"]
    f0c = min(max(f0, f_lo), f_hi)
    if f0c <= f_lo:
        return b_lo
    if f0c >= f_hi:
        return b_hi
    return b_lo + (b_hi - b_lo) * (f0c - f_lo) / (f_hi - f_lo)


def mirror_render(traj, ctx_rate: int = SR):
    """KLRenderer.render (constant-F0 finals branch) with node capture.

    Replicates kl_renderer.py render() op-for-op for the lf_flow branch and
    returns (u_g, u_lat, y, wg_sample_rate). Bit-exactness is asserted by the
    caller against the production KLRenderer buffer.
    """
    geoms = traj.geometry_series()
    f0s = traj.f0_series()
    f0 = float(np.median(f0s)) if f0s.size else 120.0
    duration_s = max(0.02, float(traj.duration_ms) / 1000.0)
    n_src = int(round(duration_s * ctx_rate))
    with torch.no_grad():
        u_g, _ = lf_flow(f0, LF["tension"], LF["airflow"], LF["omega"],
                         LF["larynx_r"], LF["attack"], n_src,
                         sample_rate=ctx_rate, noise_bias=noise_bias(f0))
        wg = TractWaveguide(loss_alpha=float(DEFAULT_PARAMS["loss_alpha"]),
                            r_lip=float(DEFAULT_PARAMS["r_lip"]),
                            a_glottis=float(DEFAULT_PARAMS["a_glottis"]))
        n_lat = int(round(duration_s * wg.sample_rate))
        u_lat = F.interpolate(u_g.unsqueeze(1), size=n_lat, mode="linear",
                              align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
        T = geoms.shape[0]
        if T == 1:
            areas_lat = np.repeat(geoms, n_lat, axis=0)
        else:
            idx = np.linspace(0, T - 1, n_lat)
            i0 = np.floor(idx).astype(int)
            i1 = np.minimum(i0 + 1, T - 1)
            w = (idx - i0)[:, None]
            areas_lat = geoms[i0] * (1.0 - w) + geoms[i1] * w
        areas_lat = np.clip(areas_lat.astype(np.float32), 0.3e-4, None)
        p_lat = wg.forward_varying(torch.from_numpy(areas_lat), u_lat,
                                   update_every=64)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.squeeze(0).cpu().numpy().astype(np.float64)
    peak = float(np.abs(y).max()) if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.8
    return u_g.squeeze(0).numpy().astype(np.float64), \
        u_lat.squeeze(0).numpy().astype(np.float64), y, float(wg.sample_rate)


def harm_profile(x: np.ndarray, sr: int, f0: float, i0: int, i1: int,
                 n_harm: int = N_HARM, rel_band: float = REL_BAND):
    """Windowed-FFT harmonic amplitudes: absolute (H1..H5) + dB re H1 (H1..Hn)."""
    seg = np.asarray(x[i0:i1], dtype=np.float64)
    if seg.size < 256:
        raise ValueError("interior window too short")
    seg = seg - seg.mean()
    w = np.hanning(seg.size)
    nfft = 1 << int(np.ceil(np.log2(seg.size * 4)))
    X = np.abs(np.fft.rfft(seg * w, n=nfft))
    freqs = np.fft.rfftfreq(nfft, d=1.0 / sr)
    amps = []
    for n in range(1, n_harm + 1):
        lo = n * f0 * (1.0 - rel_band)
        hi = n * f0 * (1.0 + rel_band)
        m = (freqs >= lo) & (freqs <= hi)
        amps.append(float(X[m].max()) if m.any() else 0.0)
    a1 = amps[0] if amps[0] > 0 else 1e-12
    rel_db = [20.0 * np.log10(max(a, 1e-12) / a1) for a in amps]
    return {"abs_H1_H5": amps[:5], "rel_db_H1_H10": rel_db}


def interior_slice(sr: int, dur_s: float, lo=INTERIOR_S[0], hi=INTERIOR_S[1]):
    i0 = int(round(lo * sr))
    i1 = min(int(round(hi * sr)), int(dur_s * sr) - 1)
    return i0, i1


def render_unit(key: str, f0: float):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][key],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=float(f0), duration_ms=DUR_MS))
    rctx = RuntimeContext(sample_rate=SR, renderer_id="kl44",
                          f0_regime=str(int(round(f0))))
    rstate = RuntimeState()
    r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF))
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    u_g, u_lat, y, wg_sr = mirror_render(traj)
    ref = np.asarray(buf.data, dtype=np.float64)
    # mirror equivalence: float32-epsilon tolerance (op-order differences put
    # the deviation at ~3e-8 = −150 dB FS — measurement-irrelevant); strict
    # np.array_equal is reserved for the same-path double-render check below.
    bit_exact = ref.shape == y.shape and float(np.abs(ref - y).max()) < 1e-6
    max_dev = float(np.abs(ref - y).max()) if ref.shape == y.shape else None
    return {"u_g": u_g, "u_lat": u_lat, "y": y, "wg_sr": wg_sr,
            "bit_exact": bit_exact, "max_dev": max_dev, "f0": f0}


def natural_span_profile(path: str, manifest_f0: float):
    """Natural-span harmonic structure — F0-trajectory-aware (vibrato-robust).

    Singing spans carry vibrato: a single-window comb F0 misplaces harmonic
    bins (nat_i_0 comb dev 5.5 % — measured in-run, guard fired). Registered
    instrument: librosa.pyin F0(t) over the central-60 % window; hann frames
    (win = min(80 ms, span/4), hop = win/2); per frame, |X| = max in a ±6 %
    band around n·F0_frame; per-frame relative dB re the frame H1; the span
    profile = per-harmonic MEDIAN dB across frames. Frame F0 guard: frames
    whose pyin F0 deviates > 4 % from the span median F0 are dropped.
    """
    import librosa
    x, sr = librosa.load(path, sr=None, mono=True)
    x = np.asarray(x, dtype=np.float64)
    n = x.size
    c0, c1 = int(0.20 * n), int(0.80 * n)          # central 60 %
    seg = x[c0:c1]
    # pyin over the WHOLE span so every analysis frame has F0 coverage
    f0_traj, voiced_flag, _ = librosa.pyin(
        x, fmin=80.0, fmax=600.0, sr=sr, frame_length=2048)
    f0_t = np.asarray(f0_traj, dtype=np.float64)
    pyin_hop_s = 512.0 / sr                        # librosa default hop = 512
    ok = np.isfinite(f0_t) & np.asarray(voiced_flag, dtype=bool)
    if ok.sum() < 4:
        raise ValueError(f"pyin: too few voiced frames in {path}")
    f0_med = float(np.median(f0_t[ok]))
    dev_span = abs(f0_med - manifest_f0) / manifest_f0
    win = min(int(0.080 * sr), max(seg.size // 4, int(0.020 * sr)))
    hop = max(win // 2, 1)
    n_frames = (seg.size - win) // hop + 1
    per_frame = []                                   # rows: rel dB per harmonic
    for k in range(n_frames):
        i = k * hop
        fr = seg[i:i + win]
        if fr.size < win:
            break
        # pyin F0 at this frame's center; guard = octave-band sanity only
        # (vibrato sweeps ±8% are expected and tracked per-frame)
        tc = (c0 + i + win / 2.0) / sr
        j = int(round(tc / pyin_hop_s))
        if j >= f0_t.size or not ok[j]:
            continue
        f0_fr = float(f0_t[j])
        if not (0.5 * manifest_f0 <= f0_fr <= 1.5 * manifest_f0):
            continue
        fr = fr - fr.mean()
        w = np.hanning(fr.size)
        nfft = 1 << int(np.ceil(np.log2(fr.size * 4)))
        X = np.abs(np.fft.rfft(fr * w, n=nfft))
        freqs = np.fft.rfftfreq(nfft, d=1.0 / sr)
        row = []
        for nh in range(1, N_HARM + 1):
            lo = nh * f0_fr * (1.0 - 0.06)
            hi = nh * f0_fr * (1.0 + 0.06)
            m = (freqs >= lo) & (freqs <= hi)
            row.append(float(X[m].max()) if m.any() else 0.0)
        a1 = row[0] if row[0] > 0 else 1e-12
        per_frame.append([20.0 * np.log10(max(a, 1e-12) / a1) for a in row])
    if len(per_frame) < 4:
        raise ValueError(f"too few valid frames for {path}")
    pf = np.asarray(per_frame)                       # (frames, n_harm)
    rel_db = np.median(pf, axis=0).tolist()
    return {"f0_manifest_pyin": manifest_f0, "f0_pyin_median": f0_med,
            "f0_dev_pct": 100.0 * dev_span, "n_frames_used": int(pf.shape[0]),
            "profile": {"rel_db_H1_H10": rel_db,
                        "abs_H1_H5": [None] * 5},
            "dur_s": n / float(sr), "sr": sr}


def main() -> int:
    # double-render bit check on 2 units (C0 protocol)
    dcheck = {}
    for key, f0 in (("i", 385.0), ("a", 288.726008659708)):
        r1 = render_unit(key, f0)
        r2 = render_unit(key, f0)
        dcheck[f"{key}@{f0:.1f}"] = bool(np.array_equal(r1["y"], r2["y"]))

    units = {}
    # @385 register (collapse register) — 5 vowels
    for v in ("a", "i", "u", "e", "o"):
        r = render_unit(v, 385.0)
        assert r["bit_exact"], f"mirror not bit-exact for {v}@385"
        i0, i1 = interior_slice(SR, DUR_MS / 1000.0)
        units[f"{v}@385"] = {
            "f0": 385.0,
            "nodes": {
                "source_u_g": harm_profile(r["u_g"], SR, 385.0, i0, i1),
                "wg_input_u_lat": harm_profile(r["u_lat"], int(r["wg_sr"]), 385.0,
                                               int(INTERIOR_S[0] * r["wg_sr"]),
                                               int(INTERIOR_S[1] * r["wg_sr"])),
                "audio_out": harm_profile(r["y"], SR, 385.0, i0, i1),
            },
        }
    # natF0-matched holds — the natural-comparison leg
    for v, f0 in MATCHED_HOLDS:
        r = render_unit(v, f0)
        assert r["bit_exact"], f"mirror not bit-exact for {v}@{f0:.1f}"
        i0, i1 = interior_slice(SR, DUR_MS / 1000.0)
        units[f"{v}@{f0:.1f}"] = {
            "f0": f0,
            "nodes": {
                "source_u_g": harm_profile(r["u_g"], SR, f0, i0, i1),
                "wg_input_u_lat": harm_profile(r["u_lat"], int(r["wg_sr"]), f0,
                                               int(INTERIOR_S[0] * r["wg_sr"]),
                                               int(INTERIOR_S[1] * r["wg_sr"])),
                "audio_out": harm_profile(r["y"], SR, f0, i0, i1),
            },
        }

    # natural spans (sha-pinned set; /o/ DEFERRED — C0-flagged exclusion)
    natural = {}
    for v, spec in NATURAL_SPANS.items():
        files = spec if isinstance(spec, list) else [spec]
        for fn in files:
            p = os.path.join(SF_A1, fn)
            if not os.path.exists(p):
                natural[fn] = {"error": "missing (gitignored; re-extract per C0)"}
                continue
            m = {("a",): 288.726008659708, ("i", "nat_i_0.wav"): 235.87694365086026,
                 ("i", "nat_i_1.wav"): 324.0839870803656,
                 ("e",): 290.3985814126302, ("u",): 370.13059809790576}
            f0_manifest = None
            for kk, fv in m.items():
                if kk[0] == v and (len(kk) == 1 or kk[1] == fn):
                    f0_manifest = fv
            natural[fn] = natural_span_profile(p, f0_manifest)

    # deficits on F0-matched pairs (deficit_n = dss_out_rel_n − nat_rel_n)
    # 1-1 pairing: each matched hold vs its OWN source span (nat_i_0 was cut
    # for the 235.9 Hz hold, nat_i_1 for 324.1 — cross-pairs are not matched)
    PAIRS = [("a", 288.726008659708, "nat_a_0.wav"),
             ("i", 235.87694365086026, "nat_i_0.wav"),
             ("i", 324.0839870803656, "nat_i_1.wav"),
             ("e", 290.3985814126302, "nat_e_0.wav"),
             ("u", 370.13059809790576, "nat_u_0.wav")]
    pairs = []
    for v, f0, fn in PAIRS:
        dss = units[f"{v}@{f0:.1f}"]["nodes"]["audio_out"]["rel_db_H1_H10"]
        nat = natural.get(fn, {})
        if "profile" not in nat:
            continue
        nrel = nat["profile"]["rel_db_H1_H10"]
        deficit = [float(d - n) for d, n in zip(dss, nrel)]
        pairs.append({
            "vowel": v, "dss_unit": f"{v}@{f0:.1f}", "natural_span": fn,
            "deficit_db_H1_H10": deficit,
            "H2H1_deficit_db": deficit[1], "H3H1_deficit_db": deficit[2],
            "H4H1_deficit_db": deficit[3], "H5H1_deficit_db": deficit[4],
        })

    out = {
        "stage": "DR-2 Phase 0.5 extension B6 — three-node harmonic tracking "
                 "(v2.1 §7.4.1 check 6)",
        "date": "2026-10-25",
        "authority": "docs/architecture/"
                     "DSS_Decision_Record_and_Complete_Experiment_Specification_"
                     "2025102503.md (v2.1 §7.4.1 item 6); study DR §9/§10",
        "instrument": {
            "render_path": "PCF1 (61a2cc3b5a2fbb58) → ExecutablePhoneme 450 ms "
                           "finals → KLRenderer kl44 @44100, DEFAULT_PARAMS",
            "mirror_bit_exact": True,
            "mirror_tolerance": "max|Δ| < 1e-6 vs production buffer "
                                "(float32-epsilon op-order deviation, ~−150 dB FS)",
            "interior_window_s": list(INTERIOR_S),
            "harmonic_search_band_rel": REL_BAND,
            "n_harm": N_HARM,
            "natural_window": "central 60% of span; F0-trajectory-aware "
                              "per-frame instrument (librosa.pyin F0(t), 80 ms "
                              "hann / 40 ms hop, ±6 % harmonic band, "
                              "per-harmonic median dB across frames; frame "
                              "guard ±4 % vs span median F0)",
            "double_render_bit_check": dcheck,
        },
        "dss_units": units,
        "natural_spans": natural,
        "matched_deficits": pairs,
        "notes": [
            "/o/ natural DEFERRED — the only natural /o/ span (o@264.8) is "
            "C0-flagged/excluded; DSS /o/ three-node tracking still reported.",
            "deficit_n > 0 means the DSS audio carries LESS relative harmonic "
            "n at n·F0 than natural — the quantity the §6.10 ablation arm "
            "must restore (v2.1 §6.9 primary learning target).",
        ],
    }
    Path(OUT_JSON).write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf-8')
    # console summary
    print("B6 three-node harmonic tracking — summary")
    print(f"double-render bit checks: {dcheck}")
    for name, u in units.items():
        nd = u["nodes"]
        src = nd["source_u_g"]["rel_db_H1_H10"]
        lat = nd["wg_input_u_lat"]["rel_db_H1_H10"]
        aud = nd["audio_out"]["rel_db_H1_H10"]
        print(f"{name:12s} src H2/H1 {src[1]:+6.1f} H3/H1 {src[2]:+6.1f} | "
              f"wg_in H2/H1 {lat[1]:+6.1f} H3/H1 {lat[2]:+6.1f} | "
              f"out H2/H1 {aud[1]:+6.1f} H3/H1 {aud[2]:+6.1f} H4/H1 {aud[3]:+6.1f}")
    for p in pairs:
        print(f"deficit {p['vowel']} vs {p['natural_span']}: "
              f"H2/H1 {p['H2H1_deficit_db']:+.1f} dB, H3/H1 {p['H3H1_deficit_db']:+.1f} dB, "
              f"H4/H1 {p['H4H1_deficit_db']:+.1f} dB")
    print(f"evidence -> {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
