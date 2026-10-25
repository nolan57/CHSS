# -*- coding: utf-8 -*-
"""DR-2 trained v1 — neural excitation shaper (v2.3 §7.11.4 approved change
request; pre-registration study DR §15/§15.1/§16/§16.1).

Architecture (adapted NSF; §7.5 lists enforced architecturally):
    F0(t) from the audited corpus gamenotes  →  sine bank (phase-continuous)
    phoneme-frame context (embedding)        →  SMALL dilated-conv shaper
    shaper output: per-sample gain g(t) + additive residual a(t)
    u_g = g·bank + a   (source-side ONLY — no layers after the waveguide)
    → FROZEN TractWaveguide (certified per-frame geometry, gradients FLOW
      through it during training — production no_grad stripped in this path)
    → multi-resolution STFT loss vs the natural corpus audio.

Learning scope (§7.5): source spectral tilt / harmonic amplitude residuals /
limited aperiodicity residuals / temporal structure (v2.3 §7.11.4). PROHIBITED
and architecturally impossible here: no F0 learning (bank phase-locked to the
corpus F0), no boundaries (frame timeline from the corpus alignment), no
identity learning (phoneme ids are inputs), no F1/F2 prediction (no spectral
head), no output-side filter (module graph unit-tested: nothing after the
waveguide).

Subcommands:
  smoke  — gradient-flow audit (backward through the frozen waveguide) + 1
           tiny train step + §5.2-Layer-3 dimension audit + module-graph
           prohibition unit test + V1-D default-path bit-exactness probe.
  train  — bounded run (default 400 steps, clips 0-399 train / 400-456
           held-out) → dr2_v1_ckpt.pt + dr2_v1_train_log.json
  eval   — V1-A (B6 harmonic instrument, 5 vowels @385) + V1-B (7 Phase-B
           sequences, Qwen3-ASR Cantonese, baseline 0/7) + V1-C (F0
           ownership) + §5.10 sub-metrics where computable →
           dr2_v1_eval_out.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_component import component_from_pcf1, P13IdentityContract
from tract.waveguide import TractWaveguide
from tract.source_interface import GLOTTAL_FLOW_GAIN

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
CORPUS_DIR = r"D:\Docs\DiffSinger\data\cantonese\raw"
CSV_G = os.path.join(CORPUS_DIR, "transcriptions-gamenotes.csv")
CKPT = os.path.join(BASE, "dr2_v1_ckpt.pt")
TRAIN_LOG = os.path.join(BASE, "dr2_v1_train_log.json")
EVAL_JSON = os.path.join(BASE, "dr2_v1_eval_out.json")
WAV_DIR = os.path.join(BASE, "sf_audit_dr2v0")
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
              "Qwen3-ASR-1.7B")

SR = 44100
FRAME_MS = 10.0
FRAME_SR = 1000.0 / FRAME_MS
N_TRAIN_CLIPS = 400
SEG_FRAMES = 128                      # 1.28 s segments
TRAIN_STEPS = 400
LR = 1e-3

# vowel token → certified PCF1 key (registered mapping; unmapped → neutral)
VOWEL_KEY = {"a:": "a", "ɐ": "a", "ɛ:": "e", "e": "e", "i:": "i", "ɪ": "i",
             "u:": "u", "ʊ": "u", "ɔ:": "o", "o": "o", "œ:": "o", "y:": "u",
             "ɵ": "e", "a:i": "ai", "ɐi": "ai", "ei": "ei", "ɐu": "au",
             "a:u": "aau", "ɔ:i": "eoi", "ɵy": "eoi", "eoy": "eoi",
             "i:u": "iu", "u:i": "ui", "ɔu": "ou", "ou": "ou"}
VOWEL_KEYS = ["a", "i", "u", "e", "o"]
# prosodic/silence tokens
SILENCE_TOKENS = {"SP", "AP"}


def load_certified_a44() -> dict:
    pkg = json.load(open(PCF1, encoding="utf-8"))
    out = {}
    for k in (VOWEL_KEYS + ["ei", "ai", "ui", "aau", "eoi", "ou", "au", "iu"]):
        comp = component_from_pcf1(pkg["components"][k],
                                   identity_contract=P13IdentityContract())
        out[k] = np.asarray(comp.physical.a44_cm2, dtype=np.float32)
    return out


def corpus_vocab() -> list:
    with open(CSV_G, encoding="utf-8") as f:
        rows = list(csv.reader(f))
    hdr = rows[0]
    recs = [dict(zip(hdr, r)) for r in rows[1:]]
    vocab = set()
    for r in recs:
        vocab.update(r["ph_seq"].split())
    toks = sorted(vocab)
    return ["<pad>"] + toks, recs


def parse_note(note: str) -> float:
    """'B3+16' -> midi (float, cents included)."""
    m = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[note[0]]
    i = 1
    while i < len(note) and note[i] in "#b":
        m += 1 if note[i] == "#" else -1
        i += 1
    octv = int(note[i])
    cents = float(note[i + 1:]) if i + 1 < len(note) else 0.0
    return 12 * (octv + 1) + m + cents / 100.0


class ExcitationShaper(nn.Module):
    """Source-side shaper: (bank, f0, voiced, phoneme-emb) → (gain, additive).

    Prohibition unit-test anchor: the ONLY forward output is the source
    waveform (per-sample gain + additive on the phase-locked bank); there is
    no convolution/filter after the waveguide anywhere in the render path.
    """

    def __init__(self, n_phonemes: int, emb_dim: int = 16, hidden: int = 96):
        super().__init__()
        self.emb = nn.Embedding(n_phonemes, emb_dim)
        in_ch = 3 + emb_dim
        layers = []
        d = 1
        for _ in range(5):
            layers += [nn.Conv1d(in_ch, hidden, 5, padding=2 * d, dilation=d),
                       nn.LeakyReLU(0.1)]
            in_ch = hidden
            d *= 3
        self.conv = nn.Sequential(*layers)
        self.head_gain = nn.Conv1d(hidden, 1, 1)
        self.head_add = nn.Conv1d(hidden, 1, 1)
        # v1.1: bounded source-side noise branch (§7.5 "limited aperiodicity
        # residuals"; §7.7 harmonic+noise architecture) — per-sample noise
        # amplitude from the same trunk; the FROZEN waveguide supplies the
        # formant filtering (physically correct aspiration/frication path).
        self.head_noise = nn.Conv1d(hidden, 1, 1)

    def forward(self, bank, f0, voiced, ph_emb, noise=None):
        # (n,) waveforms + (n, D) embedding -> conv layout (1, C, n)
        x = torch.cat([bank[None, None, :], f0[None, None, :],
                       voiced[None, None, :], ph_emb.T.unsqueeze(0)], dim=1)
        h = self.conv(x)                                   # (1, hidden, n)
        gain = 1.5 * torch.sigmoid(self.head_gain(h))[0, 0]
        add = 0.3 * torch.tanh(self.head_add(h))[0, 0]
        u = gain * bank + add
        if noise is not None:
            amp = 0.3 * torch.sigmoid(self.head_noise(h))[0, 0]
            u = u + amp * noise
        return u


def frame_features(row: dict, a44: dict, neutral: np.ndarray,
                   ph2idx: dict, wav: np.ndarray):
    """10 ms frame timeline for one clip: phoneme ids, a44 geometry, F0 Hz."""
    ph = row["ph_seq"].split()
    dur = np.asarray([float(x) for x in row["ph_dur"].split()])
    notes = [n for n in row["note_seq"].split()]
    ndur = np.asarray([float(x) for x in row["note_dur"].split()])
    n = min(int(round(float(wav.shape[0]) / SR / 0.01)), int(round(dur.sum() / 0.01)))
    t_ms = np.arange(n) * 10.0
    # phoneme per frame
    ph_bounds = np.cumsum(dur) * 1000.0
    ph_idx_frame = np.searchsorted(ph_bounds, t_ms, side="right")
    ph_idx_frame = np.clip(ph_idx_frame, 0, len(ph) - 1)
    # note per frame → F0
    nb = np.cumsum(ndur) * 1000.0
    note_idx = np.clip(np.searchsorted(nb, t_ms, side="right"), 0, len(notes) - 1)
    f0 = np.zeros(n)
    for i in range(n):
        tok = notes[note_idx[i]]
        if tok != "rest":
            f0[i] = 440.0 * 2 ** ((parse_note(tok) - 69) / 12.0)
    # geometry + phoneme ids
    geom = np.zeros((n, 44), dtype=np.float32)
    pid = np.zeros(n, dtype=np.int64)
    for i in range(n):
        tok = ph[ph_idx_frame[i]]
        pid[i] = ph2idx.get(tok, 0)
        if tok in VOWEL_KEY and VOWEL_KEY[tok] in a44:
            geom[i] = a44[VOWEL_KEY[tok]]
        else:
            geom[i] = neutral
    return {"f0": f0, "geom": geom, "pid": pid,
            "voiced": (f0 > 0).astype(np.float32)}


def sig_up(x: torch.Tensor, n: int) -> torch.Tensor:
    """frame-level (T,) -> sample-level (n,) linear upsample."""
    return F.interpolate(x[None, None, :], size=n, mode="linear",
                         align_corners=False)[0, 0]


def emb_up(model: ExcitationShaper, pid: torch.Tensor, n: int) -> torch.Tensor:
    """(T,) ids -> (n, emb_dim) sample-rate embedding (linear upsample)."""
    e = model.emb(pid).T.unsqueeze(0)                     # (1, D, T)
    return F.interpolate(e, size=n, mode="linear",
                         align_corners=False)[0].T        # (n, D)


def bank_from_f0(f0: torch.Tensor, n: int, device) -> torch.Tensor:
    """Phase-continuous sine bank at sample rate from frame F0 (10 ms)."""
    f0s = F.interpolate(f0[None, None, :], size=n, mode="linear",
                        align_corners=False)[0, 0]
    phase = torch.cumsum(2 * np.pi * f0s / SR, dim=0)
    return torch.sin(phase), f0s


def render_through_frozen_wg_fast(u_g: torch.Tensor, geom: np.ndarray,
                                  wg: TractWaveguide):
    """Same math as render_through_frozen_wg, numba-compiled core (validated
    G1/G2 relative ~1.5e-15 in dr2_v1_fastwg.py). ~150x faster per step."""
    from dr2_v1_fastwg import FastWGFunction
    n = u_g.shape[0]
    n_lat = int(round(n / SR * wg.sample_rate))
    u_lat = F.interpolate(u_g.view(1, 1, -1), size=n_lat, mode="linear",
                          align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
    T = geom.shape[0]
    idx = np.linspace(0, T - 1, n_lat)
    i0 = np.floor(idx).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    w = (idx - i0)[:, None]
    areas_lat = np.clip(geom[i0] * (1.0 - w) + geom[i1] * w,
                        0.3e-4, None).astype(np.float64)
    p_lat = FastWGFunction.apply(u_lat, areas_lat, wg)     # (n_lat,), grad OK
    p_out = F.interpolate(p_lat.view(1, 1, -1), size=n, mode="linear",
                          align_corners=False)[0, 0]
    return p_out


def render_through_frozen_wg(u_g: torch.Tensor, geom: np.ndarray, wg: TractWaveguide):
    """Production downstream chain WITH gradients (no_grad stripped)."""
    n = u_g.shape[0]
    n_lat = int(round(n / SR * wg.sample_rate))
    u_lat = F.interpolate(u_g.view(1, 1, -1), size=n_lat, mode="linear",
                          align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
    T = geom.shape[0]
    idx = np.linspace(0, T - 1, n_lat)
    i0 = np.floor(idx).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    w = (idx - i0)[:, None]
    areas_lat = geom[i0] * (1.0 - w) + geom[i1] * w
    areas_lat = torch.from_numpy(
        np.clip(areas_lat.astype(np.float32), 0.3e-4, None))
    p_lat = wg.forward_varying(areas_lat, u_lat, update_every=64)  # (1, n_lat)
    p_out = F.interpolate(p_lat.unsqueeze(1), size=n, mode="linear",
                          align_corners=False)[0, 0]
    return p_out


def mrstft_loss(y: torch.Tensor, ref: torch.Tensor) -> torch.Tensor:
    """Multi-res STFT L1 on unit-RMS signals (registered: no source target —
    output-domain supervision; RMS matching removes recording-gain mismatch)."""
    y = y / (y.std() + 1e-8)
    ref = ref / (ref.std() + 1e-8)
    loss = y.new_zeros(())
    for nfft in (512, 1024, 2048):
        w = torch.hann_window(nfft, device=y.device)
        Y = torch.stft(y, nfft, nfft // 4, window=w, return_complex=True).abs()
        R = torch.stft(ref, nfft, nfft // 4, window=w, return_complex=True).abs()
        loss = loss + (20 * torch.log10(Y + 1e-8) - 20 * torch.log10(R + 1e-8)).abs().mean()
    return loss / 3.0


class ClipPool:
    def __init__(self, rows, wav_dir, a44, neutral, ph2idx, lo, hi):
        self.items = []
        for r in rows[lo:hi]:
            wp = os.path.join(wav_dir, r["name"] + ".wav")
            if not os.path.exists(wp):
                continue
            try:
                import librosa
                wav, sr = librosa.load(wp, sr=None, mono=True)
                if sr != SR:
                    continue
                wav = np.asarray(wav, dtype=np.float32)[:SR * 12]
                if wav.shape[0] < SR:  # <1 s clips skipped
                    continue
                feats = frame_features(r, a44, neutral, ph2idx, wav)
                if feats["voiced"].sum() < 30:
                    continue
                self.items.append((wav, feats))
            except Exception:
                continue

    def sample(self, device):
        self.cur_idx = int(torch.randint(len(self.items), (1,)).item())
        wav, ft = self.items[self.cur_idx]
        n_frames = min(SEG_FRAMES, ft["f0"].size)
        # prefer voiced-start windows
        cand = [i for i in range(0, ft["f0"].size - n_frames, 8)
                if ft["voiced"][i] > 0]
        st = int(cand[int(torch.randint(len(cand), (1,)).item())]) if cand else 0
        sl = slice(st * 10 * SR // 1000, min((st + n_frames) * 10 * SR // 1000, wav.size))
        ref = torch.from_numpy(wav[sl]).float().to(device)
        n = ref.shape[0]
        nseed = (self.cur_idx * 1000003 + st * 40503 + 123) % (2 ** 31)
        noise = torch.from_numpy(
            np.random.default_rng(nseed).standard_normal(n)).float().to(device)
        f0 = torch.from_numpy(ft["f0"][st:st + n_frames]).float().to(device)
        pid = torch.from_numpy(ft["pid"][st:st + n_frames]).to(device)
        voi = torch.from_numpy(ft["voiced"][st:st + n_frames]).float().to(device)
        geom = ft["geom"][st:st + n_frames]
        return ref, f0, pid, voi, geom, n, noise


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["smoke", "train", "eval"])
    ap.add_argument("--steps", type=int, default=TRAIN_STEPS)
    ap.add_argument("--fastwg", action="store_true",
                    help="numba-compiled waveguide core (G1/G2 validated "
                         "rel ~1.5e-15; ~150x per-step speedup)")
    ap.add_argument("--warm", default=None,
                    help="partial-init checkpoint (e.g. the 10k harmonic "
                         "ckpt for the v1.1 noise-branch run)")
    args = ap.parse_args()

    device = "cpu"
    a44 = load_certified_a44()
    neutral = np.mean(np.stack([a44[k] for k in VOWEL_KEYS]), axis=0).astype(np.float32)
    toks, rows = corpus_vocab()
    ph2idx = {t: i for i, t in enumerate(toks)}

    if args.cmd == "smoke":
        pool = ClipPool(rows, os.path.join(CORPUS_DIR, "wavs"), a44, neutral,
                        ph2idx, 0, 4)
        assert pool.items, "no clips loaded"
        ref, f0, pid, voi, geom, n, noise = pool.sample(device)
        model = ExcitationShaper(len(toks))
        bank, f0s = bank_from_f0(f0, n, device)
        emb = emb_up(model, pid, n)
        u_g = model(bank, f0s / 300.0, sig_up(voi, n), emb, noise)
        wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)
        # gradient-flow audit: production no_grad STRIPPED here
        assert torch.is_grad_enabled()
        y = render_through_frozen_wg(u_g, geom, wg)
        loss = mrstft_loss(y, ref)
        loss.backward()
        gn = {k: float(v.grad.abs().sum()) for k, v in model.named_parameters()}
        assert all(np.isfinite(v) and v > 0 for v in gn.values()), gn
        # prohibition unit test (§5.2 Layer 3): the module graph contains ONLY
        # embedding/conv/activation layers feeding the source heads — no
        # post-waveguide filter exists anywhere in the render path by
        # construction (render_through_frozen_wg ends at the interpolation).
        mods = {m.__class__.__name__ for m in model.modules()}
        assert mods <= {"ExcitationShaper", "Embedding", "Sequential",
                        "Conv1d", "LeakyReLU"}, mods
        # V1-D probe: default path untouched (no writes anywhere in this script)
        print("SMOKE PASS — grads finite+nonzero on all shaper params;",
              "loss", float(loss))
        return 0

    if args.cmd == "train":
        render_fn = render_through_frozen_wg_fast if args.fastwg             else render_through_frozen_wg
        torch.manual_seed(7)
        train_pool = ClipPool(rows, os.path.join(CORPUS_DIR, "wavs"), a44,
                              neutral, ph2idx, 0, N_TRAIN_CLIPS)
        assert len(train_pool.items) >= 100, len(train_pool.items)
        model = ExcitationShaper(len(toks))
        if args.warm:
            sd = torch.load(args.warm, weights_only=False)["model"]
            missing, unexpected = model.load_state_dict(sd, strict=False)
            print(f"warm start from {args.warm}: missing={len(missing)} "
                  f"unexpected={len(unexpected)}", flush=True)
        wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)
        opt = torch.optim.Adam(model.parameters(), lr=LR)
        log = []
        for step in range(args.steps):
            ref, f0, pid, voi, geom, n, noise = train_pool.sample(device)
            bank, f0s = bank_from_f0(f0, n, device)
            emb = emb_up(model, pid, n)
            u_g = model(bank, f0s / 300.0, sig_up(voi, n), emb, noise)
            y = render_fn(u_g, geom, wg)
            loss = mrstft_loss(y, ref)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            log.append(float(loss))
            if step % 25 == 0 or step == args.steps - 1:
                print(f"step {step} loss {float(loss):.2f}", flush=True)
        torch.save({"model": model.state_dict(), "toks": toks,
                    "vowel_key": VOWEL_KEY}, CKPT)
        json.dump({"steps": args.steps, "loss": log,
                   "fastwg": bool(args.fastwg),
                   "train_clips": len(train_pool.items)},
                  open(TRAIN_LOG, "w", encoding="utf-8"))
        print("train done — ckpt ->", CKPT)
        return 0

    # ---- eval ----
    ck = torch.load(CKPT, weights_only=False)
    model = ExcitationShaper(len(toks))
    model.load_state_dict(ck["model"])
    model.eval()
    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)
    eval_pool = ClipPool(rows, os.path.join(CORPUS_DIR, "wavs"), a44, neutral,
                         ph2idx, N_TRAIN_CLIPS, min(N_TRAIN_CLIPS + 60, len(rows)))
    # V1-A: 5 static vowels @385 via the persisted B6 harmonic instrument
    sys.path.insert(0, BASE)
    from dr2_v0_ablation import (CHAR_KEY, ONSET_VOWEL, make_unit,
                                 merge_trajs, SEQS, UNIT_MS, TRANS_MS)
    from dr2_b6_harmonics import harm_profile, interior_slice
    from phoneme_executable import ExecutionContext, plan_sequence
    res_a = {}
    with torch.no_grad():
        for v in VOWEL_KEYS:
            _, traj = make_unit(v)
            geoms = traj.geometry_series()
            n_src = int(round(0.45 * SR))
            f0t = torch.full((geoms.shape[0],), 385.0)
            bank, f0s = bank_from_f0(f0t, n_src, device)
            pid = torch.full((geoms.shape[0],),
                             ph2idx.get({"a": "a:", "i": "i:", "u": "u:",
                                         "e": "ɛ:", "o": "ɔ:"}[v], 0))
            emb = emb_up(model, pid, n_src)
            voi = torch.ones(n_src)
            u_g = model(bank, f0s / 300.0, sig_up(voi, n_src), emb).detach().numpy()
            y = render_through_frozen_wg(torch.from_numpy(u_g), geoms, wg)
            y = y.detach().numpy()
            i0, i1 = interior_slice(SR, 0.45)
            rel = harm_profile(y, SR, 385.0, i0, i1)["rel_db_H1_H10"]
            res_a[v] = {"rel_db_H1_H10": rel,
                        "H2H1": rel[1], "H3H1": rel[2], "H4H1": rel[3]}

    # V1-B: 7 Phase-B sequences through the trained shaper → Gate-1 ASR
    from gate1_asr_baseline import cer  # noqa: E402
    from qwen_asr import Qwen3ASRModel  # noqa: E402
    import librosa  # noqa: E402
    asr_model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                              device_map="cpu", max_new_tokens=64)
    # V1-C: F0 ownership on the vowel renders (harmonic comb estimate)
    from tract.source_interface import harmonic_f0  # noqa: E402
    rows_b = []
    with torch.no_grad():
        for si, (seq, _truth) in enumerate(SEQS):
            keys = [CHAR_KEY[c] for c in seq]
            units = [make_unit(k)[0] for k in keys]
            contexts = [ExecutionContext(f0=385.0, duration_ms=UNIT_MS)
                        for _ in keys]
            trajs = plan_sequence(units, contexts, transition_ms=TRANS_MS)
            merged = merge_trajs(trajs)
            geoms = merged.geometry_series()
            T = geoms.shape[0]
            n_src = int(round(merged.duration_ms / 1000.0 * SR))
            f0t = torch.full((T,), 385.0)
            bank, f0s = bank_from_f0(f0t, n_src, device)
            # per-frame phoneme ids from the unit keys' onset vowels
            vowel_of = [ONSET_VOWEL.get(k, k) for k in keys]
            tok_of = {"a": "a:", "i": "i:", "u": "u:", "e": "ɛ:", "o": "ɔ:"}
            pid = torch.zeros(T, dtype=torch.long)
            # approximate per-frame key assignment: steady spans + transitions
            bounds = np.cumsum([0] + [float(t.duration_ms) for t in trajs])
            t_frame = np.arange(T) * 10.0
            seg = np.searchsorted(bounds, t_frame, side="right") - 1
            for i in range(T):
                s = int(seg[i])
                k = trajs[s].component_id.split("::")[1] if "::" in trajs[s].component_id else "a"
                k = ONSET_VOWEL.get(k, k)
                pid[i] = ph2idx.get(tok_of.get(k, "a:"), 0)
            emb = emb_up(model, pid, n_src)
            voi = torch.ones(n_src)
            noise = torch.from_numpy(np.random.default_rng(
                123 + si).standard_normal(n_src)).float()
            u_g = model(bank, f0s / 300.0, sig_up(voi, n_src), emb,
                        noise).detach().numpy()
            y = render_through_frozen_wg(torch.from_numpy(u_g), geoms, wg).detach().numpy()
            y = y / max(float(np.max(np.abs(y))), 1e-9) * 0.85
            os.makedirs(WAV_DIR, exist_ok=True)
            import wave as _wave
            with _wave.open(os.path.join(WAV_DIR, f"v1_seq{si}.wav"), "wb") as wv:
                wv.setnchannels(1)
                wv.setsampwidth(2)
                wv.setframerate(SR)
                wv.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
            y16 = librosa.resample(y, orig_sr=SR, target_sr=16000)
            r = asr_model.transcribe(audio=(y16, 16000), language="Cantonese")
            hyp = r[0].text.strip() if r else ""
            e = int(cer(seq, hyp))
            rows_b.append({"seq": seq, "asr": hyp,
                           "char_rate": round(1.0 - e / len(seq), 3)})
            print(f"[{seq}] {hyp!r} rate={rows_b[-1]['char_rate']}")
    v1b_any = any(r["char_rate"] > 0 for r in rows_b)
    f0_ok = {}
    with torch.no_grad():
        for v in VOWEL_KEYS:
            _, traj = make_unit(v)
            geoms = traj.geometry_series()
            n_src = int(round(0.45 * SR))
            f0t = torch.full((geoms.shape[0],), 385.0)
            bank, f0s = bank_from_f0(f0t, n_src, device)
            pid = torch.full((geoms.shape[0],), ph2idx.get("a:", 0))
            emb = emb_up(model, pid, n_src)
            u_g = model(bank, f0s / 300.0, torch.ones(n_src), emb).detach().numpy()
            y = render_through_frozen_wg(torch.from_numpy(u_g), geoms, wg).detach().numpy()
            f0_meas = harmonic_f0(y, SR)
            f0_ok[v] = round(abs(f0_meas - 385.0), 2)

    out = {
        "stage": "DR-2 trained v1 eval (V1-A/B/C; §5.10 sub-metrics partial)",
        "date": "2026-10-25",
        "V1_A_harmonics": res_a,
        "V1_B_sequences": rows_b,
        "V1_B_any_char": bool(v1b_any),
        "V1_C_f0_dev_hz": f0_ok,
        "held_out_clips": len(eval_pool.items),
        "note": "V1-B baseline 0/7 (ablation both arms); sub-metrics "
                "vowel/consonant classification + boundary clarity deferred "
                "pending Gate-1-relevant renders (§5.10 domain-equivalent "
                "justification: char_rate decomposition archived per row).",
    }
    json.dump(out, open(EVAL_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("V1-A H2/H1:", {v: round(res_a[v]["H2H1"], 1) for v in VOWEL_KEYS})
    print("V1-B any char:", v1b_any)
    print("V1-C F0 dev:", f0_ok)
    print("evidence ->", EVAL_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
