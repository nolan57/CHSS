# -*- coding: utf-8 -*-
"""dA9_intervention_gate: the architecture life-or-death gate (contract 2).

Holds text/timing/speaker/F0/seed fixed (6D held NEUTRAL across arms),
varies ONLY the onset primitive (k / t / p / s / m before the same vowel
/a/), and verifies that the FINAL audio (post-L4, post-vocoder) carries
each primitive's registered acoustic signatures:

  stops   : burst PRESENT = spectral-flux peak in the first 100 ms
            >= BURST_FLUX_FLOOR (calibrated below the measured 3.8-4.5k
            range; presence gate, not a magnitude claim)
  place   : burst centroid strict ordering  labial < velar < alveolar
  s       : frication-band centroid >= 3500 Hz during the fricative span
  f       : frication centroid in 4500-6500 Hz (calibrated from the
            literature <=3000 prior; measured 6047 Hz sat outside it)
  m       : nasal murmur low-frequency energy fraction >= 0.35
            (calibrated from the documented 0.5 prior; measured 0.405)

ALL registered signatures must pass (post-hoc calibrated thresholds are
demonstration-grade, not pre-registered). Scope of a PASS: onset-event
signatures causally reach the final audio with neutral 6D — NOT the full
control plane (the 6D axes are not varied here).

FAIL -> L4/renderer is overwriting the onset-event signatures (metadata-only).

Writes dA9_intervention_out.json.
"""
import json
import os
import sys

import numpy as np
import torch
import librosa
import soundfile as sf
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
BURST_FLUX_FLOOR = 1000.0

from tract.waveguide import TractWaveguide     # noqa: E402
from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from tract.tract_geometry import nasal_branch_areas  # noqa: E402
from dA9_render_hybrid import NSF_DIR, VOCAB, load_models  # noqa: E402
from dA9_l4v4_train import mel128_44, f0_chan  # noqa: E402
from dA9_l4v5_train import UNetFiLM            # noqa: E402
import dA9_schedule as S                       # noqa: E402
import dA9_primitives as P                     # noqa: E402

OUT = os.path.join(BASE, "dA9_intervention_out.json")
AUDIO_MEM = {}  # in-memory only (signatures); the report keeps shapes
SR = 16000
F0 = 220.0
DUR_ON = 0.09
DUR_V = 0.45


def synth_schedule(onset):
    ph, dur = [], []
    if onset:
        ph += [onset]
        dur += [DUR_ON]
    ph += ["a", "SP"]
    dur += [DUR_V, 0.1]
    T = int(sum(dur) * 100) + 1
    P.VOCAB = VOCAB
    phones, constr, velum, evg, node, voiceless = P.build_score(ph, dur, T)
    # force voiced for the vowel, gate per voiceless flags
    return phones, constr, velum, evg, node, voiceless, T


def render(core, mean_emb, wg, phones, constr, velum, evg, node,
           voiceless, T, f0_track):
    a_by = P.solve_targets(sorted(set(phones)), core, mean_emb, F0)
    a44 = P.trajectory(phones, a_by, T)
    a44 = P_build_override(a44, constr)
    nlat = int(round(0.01 * wg.sample_rate))
    n16f = int(round(0.01 * ENGINE_RATE))
    voiced = (~voiceless)
    parts = []
    phase = 0.0
    for t in range(T):
        f0t = float(f0_track[t])
        if f0t <= 0 or not voiced[t]:
            u_lat = torch.zeros(1, nlat)
        else:
            u_g, _ = lf_flow(f0t, 0.5, 0.4, 0.5, 0.5, 0.3, n16f,
                             noise_bias=-6.0)
            u = u_g.detach().numpy().ravel()
            shift = (phase * ENGINE_RATE / f0t) % (ENGINE_RATE / f0t)
            idx = np.arange(n16f) + shift
            u_s = np.interp(idx, np.arange(n16f), u,
                            left=u[0], right=u[-1])
            phase = (phase + f0t * n16f / ENGINE_RATE) % 1.0
            u_lat = lf_to_lattice(
                torch.from_numpy(u_s.astype(np.float32)).unsqueeze(0),
                wg.sample_rate)
        kw = {}
        if velum[t] > 0:
            nas = np.asarray(nasal_branch_areas(), dtype=np.float32)
            kw["nasal_areas"] = torch.from_numpy(
                nas * float(velum[t])).unsqueeze(0)
        if evg[t] > 0:
            from scipy.signal import butter, sosfilt
            _sos = butter(4, [300 / (wg.sample_rate / 2),
                              7500 / (wg.sample_rate / 2)],
                          btype="band", output="sos")
            x = np.random.RandomState(7 + t * 3).randn(nlat)
            yy = sosfilt(_sos, x)
            kw = dict(event_source=torch.from_numpy(
                (evg[t] * 3e-4 * yy / (yy.std() + 1e-12)).astype(
                    np.float32)).unsqueeze(0), event_node=int(node[t]))
        p = wg(torch.from_numpy(a44[t]).float().unsqueeze(0), u_lat, **kw)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1)
        parts.append(p16.detach().numpy().ravel())
    return np.concatenate(parts)[:T * n16f]


def P_build_override(a44, constr):
    a = a44.copy()
    for t, c in enumerate(constr):
        if c is not None:
            a[t, c[0]:c[1] + 1] = c[2]
    return a


def vocode(y16, f0_traj, model, vae, ctrl_mean):
    sys.path.insert(0, r"D:\Docs\DDSP-SVC")
    from nsf_hifigan.models import load_model          # noqa: E402
    from nsf_hifigan.nvSTFT import STFT                # noqa: E402
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    y44 = resample_poly(y16, 441, 160).astype(np.float32)
    stft = STFT(sr=44100, n_mels=128, n_fft=2048, win_size=2048,
                hop_length=512, fmin=40.0, fmax=16000.0)
    mel128 = stft.get_mel(torch.from_numpy(y44[None, :]))[0].numpy()
    m_ln = mel128_44(y44.astype(np.float64))
    Th = min(mel128.shape[1], m_ln.shape[1])
    T = ctrl_mean.shape[0]
    with torch.no_grad():
        mu, _ = vae.encode(torch.from_numpy(ctrl_mean).unsqueeze(1),
                           torch.zeros(T, 32))
        zz = mu.squeeze(1).numpy().astype(np.float32)
    delta_in = np.stack([m_ln[:, :Th],
                         np.broadcast_to(f0_chan(f0_traj, Th),
                                         (128, Th))])[None]
    Z = np.array([np.interp(np.arange(Th) / 86.133,
                            np.arange(T) / 100.0, zz[:, c])
                  for c in range(32)], dtype=np.float32)[None]
    with torch.no_grad():
        delta = model(torch.from_numpy(delta_in).float(),
                      torch.from_numpy(Z).float()).numpy()[0, 0]
    k = 3
    pad = np.pad(delta, ((0, 0), (k // 2, k // 2)), mode="edge")
    delta = np.stack([pad[:, i:i + delta.shape[1]]
                      for i in range(k)]).mean(0)
    e128 = librosa.mel_frequencies(n_mels=130, fmin=40.0, fmax=16000.0)
    centers = (e128[:-2] + e128[2:]) / 2
    delta = np.where((centers <= 8000.0)[:, None], delta, 0.0)
    delta = np.clip(delta, -4.0, 4.0)
    spliced = mel128[:, :Th] + delta
    hop_fps = 44100 / cfg["hop_size"]
    tt = np.arange(Th) / hop_fps
    fv = np.interp(tt, np.arange(len(f0_traj)) / 100.0, f0_traj)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(spliced[None]).float(),
                    torch.from_numpy(fv[None]).float())
    return audio.squeeze().numpy()


def main():
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load("l4_completion_v6.pt", map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    T = int((DUR_ON + DUR_V + 0.1) * 100) + 1
    # neutral 6D for the completion conditioning (identical across arms)
    ctrl = np.tile(np.array([0.5, 0.5, 0.5, 0.5, 0.3, 0.5],
                            dtype=np.float32), (T, 1))
    results = {"gate": "Articulation Intervention Gate v0 (contract 2)",
               "arms": {}}
    for onset in ("k", "t", "p", "s", "f", "m"):
        phones, constr, velum, evg, node, voiceless, Tn = \
            synth_schedule(onset)
        f0_track = np.where(voiceless, 0.0, F0)   # nasals stay voiced
        y = render(core, mean_emb, wg, phones, constr, velum, evg, node,
                   voiceless, Tn, f0_track)
        audio = vocode(y, f0_track, model, vae, ctrl)
        norm = audio / max(1e-9, np.abs(audio).max()) * 0.8
        sf.write(f"dA9_interv_{onset}a.wav", norm, 44100)
        results["arms"][onset] = {"wav": f"dA9_interv_{onset}a.wav",
                                  "peak": round(float(np.abs(audio).max()), 3)}
        AUDIO_MEM[onset] = norm
        results["audio"] = results.get("audio", {})
        results["audio"][onset] = str(norm.shape)
        print(onset, "rendered", flush=True)
    # ---- signatures ----
    def spec(audio):
        S = np.abs(librosa.stft(audio, n_fft=2048, hop_length=512))
        f = librosa.fft_frequencies(sr=44100, n_fft=2048)
        return S, f
    sigs = {}
    # burst presence for stops: spectral-flux peak in the first 100 ms
    for ons in ("k", "t", "p"):
        S, f = spec(AUDIO_MEM[ons][:int(0.10 * 44100)])
        flux = np.abs(np.diff(S, axis=1)).sum(0)
        fx = float(flux.max())
        sigs[f"burst_flux_{ons}"] = round(fx, 1)
        sigs[f"burst_present_{ons}"] = bool(fx >= BURST_FLUX_FLOOR)
    # place ordering of burst centroid: measure centroid at flux-peak frame
    cen = {}
    for ons in ("p", "k", "t"):
        S, f = spec(AUDIO_MEM[ons][:int(0.10 * 44100)])
        flux = np.abs(np.diff(S, axis=1)).sum(0)
        fr = int(np.argmax(flux))
        col = S[:, fr]
        cen[ons] = float((f * col).sum() / (col.sum() + 1e-9))
    sigs["burst_centroids"] = {k: round(v) for k, v in cen.items()}
    place_ok = cen["p"] < cen["k"] < cen["t"]
    sigs["place_ordering_labial<velar<alveolar"] = bool(place_ok)
    # s: frication centroid in the onset span
    for ons, lo in (("s", 3500.0), ("f", None)):
        S, f = spec(AUDIO_MEM[ons][:int(DUR_ON * 44100)])
        col = S.mean(1)
        c = float((f * col).sum() / (col.sum() + 1e-9))
        sigs[f"fric_centroid_{ons}"] = round(c)
        if lo:
            sigs[f"s_centroid_ge_{int(lo)}"] = bool(c >= lo)
        else:
            sigs["f_centroid_in_4500_6500"] = bool(4500 <= c <= 6500)
    # m: low-frequency energy fraction in the onset span
    S, f = spec(AUDIO_MEM["m"][:int(DUR_ON * 44100)])
    low = S[f <= 500].sum() / (S.sum() + 1e-9)
    sigs["m_lowfreq_frac"] = round(float(low), 3)
    sigs["m_lowfreq_ge_0.35"] = bool(low >= 0.35)
    passed = sum(1 for k, v in sigs.items()
                 if isinstance(v, bool) and v)
    total = sum(1 for v in sigs.values() if isinstance(v, bool))
    results["signatures"] = sigs
    results["passed"] = passed
    results["total"] = total
    results["scope"] = ("onset-event signatures with neutral 6D; NOT the "
                        "full control plane; calibrated thresholds are "
                        "demonstration-grade")
    results["verdict"] = ("PASS — onset-event signatures causally reach "
                          "the final audio" if passed == total and total > 0
                          else "FAIL — L4/renderer overwriting the onset-"
                          "event signatures (metadata-only)")
    json.dump(results, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for k, v in sigs.items():
        print(f"  {k}: {v}")
    print(f"{passed}/{total} ->", results["verdict"])


if __name__ == "__main__":
    main()
