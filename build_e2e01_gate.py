# -*- coding: utf-8 -*-
"""build_e2e01_gate.py -- E2E-01 (E1) stimulus package builder + machine gates.

MECHANICAL EXECUTOR of docs/design/DSS_E2E01_Rendering_Evaluation_DR_2026-10-08.md
(committed 8fbfdf1; registered at repo head 716273d BEFORE any stimulus).
Principle: the DR is not reinterpreted here. Every construction is a frozen DR
rule; where the DR left a mechanical tie-break (sentinel target choice, G2 probe
choice, trial interleaving), one deterministic rule is applied and RECORDED.

Frozen order: chunk selection -> G1 -> G2 byte-parity (HARD STOP on fail) ->
natF0 rendering -> sentinels -> package -> keys/sheets -> G3/G4/G5 ->
READY_TO_LISTEN.  If G2 does not PASS, the formal E1 package is NOT generated.

Run:      python -X utf8 build_e2e01_gate.py
Evidence: build_e2e01_gate_out.json    Package: rq_gt_pair/e2e01/
"""
import glob
import hashlib
import json
import os
import sys
import time
import wave
from datetime import datetime, timezone

import numpy as np
import torch
from scipy.signal import resample_poly

os.environ.setdefault("OMP_NUM_THREADS", "1")
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import verify_b_b02 as bb                     # noqa: E402  frozen render loop
import verify_b_b04 as b4                     # noqa: E402  schedule_19 / up44
from score_interpreter import (               # noqa: E402
    FINALS, build_phn_timeline, from_opencpop_ann, midi_to_hz,
)
from tract.source_interface import (          # noqa: E402
    ENGINE_RATE, lf_flow, lf_to_lattice, resample_linear,
)

# ---- DR-frozen constants ---------------------------------------------------
# Amendment 1 (2026-10-08, ruled): known-residual rule R0 -> R1 (precedence-
# first) and sampling frame data02_out U data02_out_ext; allocation unchanged.
SEED = 20261008
TARGET_RMS = 0.10                # JUI-01 write_wav_rms convention
RELEASE_FADE_S = 0.035           # DR s5
DUR_MIN_S, DUR_MAX_S = 0.8, 8.0  # DR s3
CELL_COUNTS = {"word": 2, "phrase": 2, "sentence": 1}   # per category
CATEGORIES = ("known-residual", "mixed", "normal")
LENGTHS = ("word", "phrase", "sentence")
N_SENTINELS = 3                  # one per category (DR s7)
SENTINEL_GRAIN_S = 0.050         # 50 ms grain shuffle
SENTINEL_PINK_RMS_FRAC = 0.20    # 20% additive pink noise
G2_PROBE_LENGTH = "sentence"     # probes = the three sentence-class targets
F0_FALLBACK_HZ = 200.0           # only if a chunk carries no voiced note

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "e2e01")
KEYS_DIR = os.path.join(PKG, "e2e01_keys")
KEYS_PATH = os.path.join(KEYS_DIR, "e2e01_keys.json")
SHEET_PATH = os.path.join(PKG, "g1c_e2e01.html")
OUT = os.path.join(BASE, "build_e2e01_gate_out.json")
CORPUS_DIRS = [
    os.path.join(BASE, "data_pipeline", "data02_out"),
    os.path.join(BASE, "data_pipeline", "data02_out_ext"),   # Amendment 1
]
JUI_PKG = os.path.join(GT, "l6_jui01")
JUI_KEYS = os.path.join(GT, "l6_jui01_keys", "l6_jui01_keys.json")

# ---- helpers (JUI-01 conventions carried) ----------------------------------
def sha16_bytes(b):
    return hashlib.sha256(b).hexdigest()[:16]


def sha16_file(path):
    with open(path, "rb") as f:
        return sha16_bytes(f.read())


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return raw.astype(np.float64) / 32768.0, sr


def rms(y):
    y = np.asarray(y, dtype=np.float64).ravel()
    return float(np.sqrt(np.mean(y ** 2) + 1e-18))


def release_fade(y, sr, fade_s=RELEASE_FADE_S):
    y = np.asarray(y, dtype=np.float64).copy()
    n = max(1, int(round(fade_s * sr)))
    if y.size > n:
        y[-n:] *= np.linspace(1.0, 0.0, n)
    return y


def present_write(path, y, sr):
    """DR s5 presentation chain: RMS-normalize to TARGET_RMS (JUI-01
    write_wav_rms convention, incl. its hard peak rule) THEN 35 ms release
    fade.  No peak renorm."""
    y = np.asarray(y, dtype=np.float64)
    y = y * (TARGET_RMS / rms(y))
    peak_pre = float(np.abs(y).max())
    if peak_pre >= 0.999:
        raise SystemExit(f"peak {peak_pre:.3f} >= 0.999 after RMS match: {path}")
    y = release_fade(y, sr)
    peak = float(np.abs(y).max())
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    return {"peak_pre_fade": round(peak_pre, 5), "peak": round(peak, 5),
            "rms_target": TARGET_RMS}


def grain_shuffle(y, sr, rng, grain_s=SENTINEL_GRAIN_S):
    n_g = max(1, int(round(grain_s * sr)))
    n = y.size
    n_full = max(1, n // n_g)
    grains = [y[i * n_g:(i + 1) * n_g] for i in range(n_full)]
    order = rng.permutation(n_full)
    parts = [grains[int(i)] for i in order]
    tail = y[n_full * n_g:]
    return np.concatenate(parts + [tail])


def pink_noise(n, rng):
    w = rng.normal(0.0, 1.0, n)
    X = np.fft.rfft(w)
    f = np.arange(X.shape[0], dtype=np.float64)
    f[0] = 1.0
    X = X / np.sqrt(f)
    return np.fft.irfft(X, n)


def sentinel_degrade(y, sr, ordinal):
    """DR s7: 50 ms grain shuffle (seeded by SEED) + 20% additive pink noise."""
    rng = np.random.RandomState(SEED + ordinal)
    y2 = grain_shuffle(np.asarray(y, dtype=np.float64), sr, rng)
    nz = pink_noise(y2.size, rng)
    nz *= (SENTINEL_PINK_RMS_FRAC * rms(y2)) / max(rms(nz), 1e-12)
    return y2 + nz

# ---- DR s3: chunk extraction, classification, deterministic selection -------
def load_chunks():
    """Chunks = maximal phone runs between consecutive SP/AP boundaries
    (DR s3), derived from the frozen chain's own segs (from_opencpop_ann ->
    build_phn_timeline)."""
    chunks = []
    for cdir in CORPUS_DIRS:
        for fp in sorted(glob.glob(os.path.join(cdir, "ann", "*.json"))):
            d = json.load(open(fp, encoding="utf-8"))
            ir = from_opencpop_ann(fp)
            t_end = float(ir.phn[-1][2])
            T_all = int(np.ceil(t_end * b4.FPS)) + 1
            _ids, _tokens, segs_all = build_phn_timeline(ir, T_all,
                                                         fps=b4.FPS)
            raw_toks = [str(t) for t in d["phn"]]
            segs_toks = [str(s[2]) for s in segs_all]
            runs, cur = [], []
            for s, e, tok in segs_all:
                if tok in ("SP", "AP"):
                    if cur:
                        runs.append(cur)
                        cur = []
                else:
                    cur.append((float(s), float(e), str(tok)))
            if cur:
                runs.append(cur)
            for ci, run in enumerate(runs):
                t0, t1 = run[0][0], run[-1][1]
                toks = [t for _, _, t in run]
                n_nuclei = sum(1 for t in toks if t in FINALS)
                pure_i = sum(1 for t in toks if t == "i")
                di_adj = sum(1 for i in range(len(toks) - 1)
                             if toks[i] == "d" and toks[i + 1] == "i")
                dur = t1 - t0
                # Amendment 1: R1 precedence-first (mixed/normal unchanged)
                if di_adj >= 1:
                    cat = "known-residual"
                elif pure_i == 1:
                    cat = "mixed"
                elif pure_i == 0:
                    cat = "normal"
                else:
                    cat = None      # >=2 pure-i w/o d+i adjacency: outside
                if n_nuclei in (2, 3):
                    length = "word"
                elif 4 <= n_nuclei <= 6:
                    length = "phrase"
                elif n_nuclei >= 7:
                    length = "sentence"
                else:
                    length = None
                eligible = (cat is not None and length is not None
                            and DUR_MIN_S <= dur <= DUR_MAX_S)
                chunks.append({
                    "key": f"{d['segment_id']}#{ci}",
                    "ann_file": os.path.basename(fp),
                    "corpus_dir": os.path.basename(cdir),
                    "ann_sha16": sha16_file(fp),
                    "segment_id": str(d["segment_id"]),
                    "singer": int(d["singer"]),
                    "chunk_index": ci,
                    "chunk_start_s": round(t0, 6),
                    "chunk_end_s": round(t1, 6),
                    "duration_s": round(dur, 6),
                    "phones": toks,
                    "n_phones": len(toks),
                    "n_nuclei": n_nuclei,
                    "pure_i_count": pure_i,
                    "d_i_adjacencies": di_adj,
                    "cat": cat,
                    "length": length,
                    "eligible": bool(eligible),
                    "segs": [(s - t0, e - t0, t) for (s, e, t) in run],
                    "notes": [[m, s, e] for (m, s, e)
                              in zip(d["note_midi"], d["note_start_times"],
                                     d["note_end_times"])
                              if float(e) > t0 and float(s) < t1],
                    "_raw_len": (len(raw_toks), len(segs_toks)),
                })
    return chunks


def select_targets(chunks):
    """DR s3: per (category, length) cell, eligible chunks sorted by
    (segment_id, chunk_start_s); singer-10 pool first, overflow pool = other
    singers ascending; no chunk twice; under-filled cell -> GATE_FAIL."""
    used, targets, pools, underfilled = set(), [], {}, []
    idx = 0
    for cat in CATEGORIES:
        for ln in LENGTHS:
            need = CELL_COUNTS[ln]
            pool = [c for c in chunks
                    if c["eligible"] and c["cat"] == cat and c["length"] == ln
                    and c["key"] not in used]
            s10 = sorted([c for c in pool if c["singer"] == 10],
                         key=lambda c: (c["segment_id"], c["chunk_start_s"]))
            rest = sorted([c for c in pool if c["singer"] != 10],
                          key=lambda c: (c["segment_id"], c["chunk_start_s"]))
            take = (s10 + rest)[:need]
            if len(take) < need:
                underfilled.append({"cell": f"{cat}/{ln}", "need": need,
                                    "got": len(take)})
            for c in take:
                used.add(c["key"])
                idx += 1
                c["target_index"] = idx
                c["cell"] = f"{cat}/{ln}"
                targets.append(c)
            pools[f"{cat}/{ln}"] = {
                "eligible": len(pool), "singer10": len(s10),
                "overflow": len(rest), "taken": [c["key"] for c in take],
            }
    return targets, underfilled, pools

# ---- DR s4: render path (verbatim frozen loop; only the f0 argument) ------
def build_seq(seg_chunk, dur_s):
    T = int(np.ceil(dur_s * b4.FPS)) + 1
    a19, _slot = b4.schedule_19(seg_chunk, T, fps=b4.FPS)
    seq = np.stack([b4.up44(a19[k]) for k in range(T)])
    return seq


def f0_trace(notes, t0, fps=b4.FPS):
    """DR s4 natF0 rule: per note, f0 = 440*2^((midi-69)/12) held over
    [note_start, note_end]; uncovered frames -> nearest voiced note (tie ->
    earlier); no voiced note in chunk -> F0_FALLBACK_HZ (recorded)."""
    voiced = []
    for m, s, e in notes:
        m = None if float(m) <= 0.0 else float(m)
        if m is None:
            continue
        voiced.append((float(s), float(e), midi_to_hz(m)))
    if not voiced:
        return np.array([F0_FALLBACK_HZ]), True
    t1 = max(e for _s, e, _h in voiced)
    T = int(np.ceil((t1 - t0) * fps)) + 1
    T = max(T, 2)
    f0 = np.zeros(T)
    for k in range(T):
        t = t0 + k / fps
        hit = None
        for s, e, hz in voiced:
            if s - 1e-9 <= t < e - 1e-9:
                hit = hz
                break
        if hit is None:
            hit = min(voiced, key=lambda v: min(abs(t - v[0]),
                                                abs(t - v[1])))[2]
        f0[k] = hit
    return f0, False


def f0_segments(f0):
    segs, cur, n = [], f0[0], 1
    for v in f0[1:]:
        if v == cur:
            n += 1
        else:
            segs.append((n, float(cur)))
            cur, n = v, 1
    segs.append((n, float(cur)))
    return segs


def render_seq(seq, seg_frames_f0):
    """Byte-exact copy of verify_b_b02.render_transition_16k's loop; the ONLY
    delta is that u_g is generated per constant-f0 segment via lf_flow (same
    v6 LF model, same SPEECH controls -- only the f0 argument varies).
    seg_frames_f0 = [(n_frames, f0_hz), ...] summing to seq.shape[0]."""
    n_frames = seq.shape[0]
    assert sum(n for n, _ in seg_frames_f0) == n_frames, "f0 segment cover"
    n_lat = int(round(bb.FRAME_S * bb.wg.sample_rate))
    u_parts = []
    for seg_n, f0v in seg_frames_f0:
        n16 = int(round(seg_n * bb.FRAME_S * ENGINE_RATE))
        u_g, _ = lf_flow(float(f0v), bb.SPEECH["tension"], bb.SPEECH["airflow"],
                         bb.SPEECH["omega"], bb.SPEECH["larynx_r"],
                         bb.SPEECH["attack"], n16)
        u_parts.append(u_g)
    u_g = torch.cat(u_parts, dim=1)
    u_lat = lf_to_lattice(u_g, bb.wg.sample_rate)
    if isinstance(u_lat, torch.Tensor):
        mu = u_lat.detach().cpu().numpy().reshape(-1)
    else:
        mu = np.asarray(u_lat).reshape(-1)
    lat_parts, ef_parts = [], []
    for i in range(n_frames):
        areas = torch.from_numpy(seq[i]).float().unsqueeze(0)
        sl = mu[i * n_lat:(i + 1) * n_lat]
        if sl.size < n_lat:
            sl = np.concatenate([sl, np.zeros(n_lat - sl.size)])
        p = bb.wg(areas, torch.from_numpy(sl).float().unsqueeze(0))
        p16 = resample_linear(p.unsqueeze(1),
                              int(round(bb.FRAME_S * ENGINE_RATE)))
        lat_parts.append(p)
        ef_parts.append(p16)
    p16_all = torch.cat(ef_parts, dim=2).squeeze(0)
    return np.asarray(p16_all.detach().cpu().numpy()).ravel()


def g2_parity(probe_targets):
    """DR s4 G2 (HARD GATE): builder's constant-f0 render at the wrapper's own
    F0 must reproduce verify_b_b02.render_transition_16k byte-identically
    (SHA-16) on the registered probe chunks."""
    rows = []
    for tgt in probe_targets:
        seq = build_seq(tgt["segs"], tgt["duration_s"])
        ref = np.asarray(bb.render_transition_16k(seq)).ravel()
        bld = np.asarray(render_seq(seq, [(seq.shape[0], float(bb.F0))])).ravel()
        sha_ref = sha16_bytes(ref.tobytes())
        sha_bld = sha16_bytes(bld.tobytes())
        rows.append({
            "probe": tgt["key"], "n_frames": int(seq.shape[0]),
            "sha16_render_transition_16k": sha_ref,
            "sha16_builder_constant_f0": sha_bld,
            "byte_identical": bool(sha_ref == sha_bld),
        })
    return rows

# ---- DR s5/s6/s7: natural arm, DSS arm, sentinels, bridge block ------------
def natural_arm(chunk):
    """DR s5: chunk's own take; 48 kHz -> 16 kHz (scipy resample_poly 1:3),
    then presentation chain."""
    seg = chunk["segment_id"].replace("#", "_")
    wav = None
    for cdir in CORPUS_DIRS:
        p = os.path.join(cdir, "real", f"{seg}.wav")
        if os.path.exists(p):
            wav = p
            break
    if wav is None:
        raise SystemExit(f"natural wav not found for {chunk['key']}")
    y, sr = read_wav(wav)
    i0 = int(round(chunk["chunk_start_s"] * sr))
    i1 = int(round(chunk["chunk_end_s"] * sr))
    y = y[max(0, i0):max(i0 + 1, i1)]
    y16 = resample_poly(y, 1, 3)
    try:
        from analyze_real_syl_cuts import est_f0_pyin
        res = est_f0_pyin(y16, 16000)
        arr = np.atleast_1d(np.asarray(res, dtype=np.float64)).ravel()
        f0_meta = {"instrument": "analyze_real_syl_cuts.est_f0_pyin",
                   "f0_pyin_hz": [round(float(v), 3) for v in arr[:32]]}
    except Exception as exc:                      # metadata only, no gating
        f0_meta = {"instrument": "unavailable", "error": str(exc)[:120]}
    return y16, wav, sha16_file(wav), f0_meta


def dss_arm(chunk):
    """DR s4: natF0 render through the frozen chain."""
    seq = build_seq(chunk["segs"], chunk["duration_s"])
    f0, used_fallback = f0_trace(chunk["notes"], chunk["chunk_start_s"])
    T = seq.shape[0]
    if f0.size < T:
        f0 = np.concatenate([f0, np.full(T - f0.size, float(f0[-1]))])
    f0 = f0[:T]
    segs = f0_segments(f0)
    y = render_seq(seq, segs)
    return y, {
        "T": int(T), "fps": int(b4.FPS),
        "f0_fallback_used": bool(used_fallback),
        "f0_segments": [{"frames": int(n), "f0_hz": round(h, 4)}
                        for n, h in segs],
        "f0_trace_sha16": sha16_bytes(np.asarray(f0, dtype=np.float64).tobytes()),
    }


def bridge_items():
    """DR s6: byte-frozen JUI-01 DSS units + paired natural cuts."""
    keys = json.load(open(JUI_KEYS, encoding="utf-8"))
    per_unit = {}
    for tr in keys.get("trials", []):
        uid = tr.get("unit_id")
        wav = tr.get("wav")
        kind = str(tr.get("kind", "")).lower()
        if not uid or not wav:
            continue
        slot = per_unit.setdefault(uid, {})
        if "natural" in kind:
            slot.setdefault("natural", wav)
        elif "dss" in kind:
            slot.setdefault("dss", wav)
    items = []
    for uid in sorted(per_unit):
        slot = per_unit[uid]
        for role in ("dss", "natural"):
            wav = slot.get(role)
            src = os.path.join(JUI_PKG, wav)
            items.append({"unit_id": uid, "role": f"jui_{role}",
                          "source_wav": wav,
                          "source_path": src,
                          "source_sha16": sha16_file(src)})
    return items


def build_package(targets):
    os.makedirs(PKG, exist_ok=True)
    os.makedirs(KEYS_DIR, exist_ok=True)
    rng = np.random.RandomState(SEED)

    # sentinel targets: DR left the choice open -> deterministic rule RECORDED:
    # the first selected target of each category (selection order).
    sentinel_keys = []
    for cat in CATEGORIES:
        for t in targets:
            if t["cat"] == cat:
                sentinel_keys.append(t["key"])
                break

    # primary trials (shuffled with SEED)
    order = list(range(len(targets)))
    rng.shuffle(order)

    primary = []
    for ti in order:
        t = targets[ti]
        y_dss, ren = dss_arm(t)
        y_nat, nat_wav, nat_sha, f0_meta = natural_arm(t)
        is_sent = t["key"] in sentinel_keys
        sent_ord = sentinel_keys.index(t["key"]) if is_sent else None
        y_dss_arm = (sentinel_degrade(y_dss, 16000, sent_ord)
                     if is_sent else y_dss)
        primary.append({
            "kind": "primary", "target": t,
            "y_nat": y_nat, "y_dss": y_dss_arm,
            "nat_src": {"wav": os.path.basename(nat_wav), "sha16": nat_sha},
            "f0_meta": f0_meta, "render": ren,
            "sentinel": ({"ordinal": sent_ord,
                          "type": "grain_shuffle50ms+pink20",
                          "grain_s": SENTINEL_GRAIN_S,
                          "pink_rms_frac": SENTINEL_PINK_RMS_FRAC,
                          "rng_seed": SEED + sent_ord} if is_sent else None),
        })

    # bridge block (10 items, byte-frozen)
    b_items = bridge_items()
    b_order = list(range(len(b_items)))
    rng.shuffle(b_order)
    bridge = []
    for bi in b_order:
        it = b_items[bi]
        bridge.append({"kind": "bridge", "item": it})

    # DR s7 interleaving (Amendment 2: primary = 15): first 9 primary, then
    # alternate primary/bridge over the remainder; leftover bridge appended
    # (deterministic; recorded)
    final = primary[:9]
    rest = []
    n_pair = min(9, len(primary) - 9, len(bridge))
    for i in range(n_pair):
        rest.append(primary[9 + i])
        rest.append(bridge[i])
    rest.extend(primary[9 + n_pair:])
    rest.extend(bridge[n_pair:])
    final.extend(rest)
    return final, sentinel_keys


def arm_counterbalance(final):
    """DR s7: Q1 arm order counterbalanced within each category
    (natural-first vs DSS-first alternate, starting natural-first)."""
    seen = {}
    for tr in final:
        if tr["kind"] != "primary":
            continue
        cat = tr["target"]["cat"]
        k = seen.get(cat, 0)
        tr["nat_first"] = (k % 2 == 0)
        seen[cat] = k + 1

# ---- package writing: wavs + keys entries + sheet -------------------------
def write_trials(final):
    entries = []
    for pos, tr in enumerate(final, start=1):
        tid = f"e2e01_t{pos:02d}"
        if tr["kind"] == "primary":
            t = tr["target"]
            a_role, b_role = (("natural", "dss") if tr["nat_first"]
                              else ("dss", "natural"))
            y_by_role = {"natural": tr["y_nat"], "dss": tr["y_dss"]}
            files = {}
            fn = f"t{pos:02d}_ref.wav"
            files["ref"] = {"role": "natural_reference", "wav": fn,
                            **present_write(os.path.join(PKG, fn),
                                            tr["y_nat"], 16000)}
            for slot, role in (("a", a_role), ("b", b_role)):
                fn = f"t{pos:02d}_{slot}.wav"
                files[slot] = {"role": role, "wav": fn,
                               **present_write(os.path.join(PKG, fn),
                                               y_by_role[role], 16000)}
            entry = {
                "trial_id": tid, "position": pos, "kind": "primary",
                "category": t["cat"], "length_class": t["length"],
                "chunk": {k: t[k] for k in (
                    "key", "ann_file", "corpus_dir", "ann_sha16", "segment_id",
                    "singer", "chunk_start_s", "chunk_end_s", "duration_s",
                    "phones", "n_phones", "n_nuclei", "pure_i_count",
                    "d_i_adjacencies", "cell", "target_index")},
                "render": tr["render"], "natural_f0_meta": tr["f0_meta"],
                "natural_source": tr["nat_src"],
                "sentinel": tr["sentinel"],
                "arms": files,
                "q1_answer_role": "natural",
                "q2_target_role": "dss",
                "nat_first": bool(tr["nat_first"]),
            }
        else:
            it = tr["item"]
            fn = f"t{pos:02d}.wav"
            data = open(it["source_path"], "rb").read()
            if sha16_bytes(data) != it["source_sha16"]:
                raise SystemExit(f"bridge source mutated: {it['source_path']}")
            with open(os.path.join(PKG, fn), "wb") as f:
                f.write(data)
            entry = {
                "trial_id": tid, "position": pos, "kind": "bridge",
                "unit_id": it["unit_id"],
                "arms": {"x": {"role": it["role"], "wav": fn,
                               "byte_frozen_copy": True,
                               "source_wav": it["source_wav"],
                               "source_sha16": it["source_sha16"]}},
                "q2_target_role": it["role"],
            }
        # G3: sha16 recorded POST-WRITE for every wav
        for slot in entry["arms"]:
            p = os.path.join(PKG, entry["arms"][slot]["wav"])
            entry["arms"][slot]["sha16"] = sha16_file(p)
        entries.append(entry)
    return entries


def sheet_html(entries):
    head = (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        '<title>session</title><style>body{font-family:sans-serif;'
        'max-width:720px;margin:24px auto;}fieldset{margin:12px 0;}'
        '</style></head><body>\n<h1>Perception session</h1>\n'
        '<p>You will hear a <b>Reference</b> and two samples '
        '(<b>Sample A</b>, <b>Sample B</b>); some trials carry a single '
        'rendering. Q1: which sample is closer to the Reference? '
        'Q2: for each rendering, as the target word/phrase heard in the '
        'Reference, does this rendering sound overall correct and natural? '
        '(1 = clearly wrong, 2 = noticeable problems, 3 = mostly acceptable, '
        '4 = good, 5 = very good).</p>\n')
    parts = [head]
    for e in entries:
        if e["kind"] == "primary":
            b = [f'<fieldset id="{e["trial_id"]}" data-kind="pair">']
            for slot, lbl in (("ref", "Reference"), ("a", "Sample A"),
                              ("b", "Sample B")):
                b.append(f'<p><b>{lbl}:</b> <audio controls preload="auto" '
                         f'src="{e["arms"][slot]["wav"]}"></audio></p>')
            b.append(f'<div data-qlabel="q1" data-q1="1"><b>Q1</b> closer '
                     f'to Reference: <label><input type="radio" '
                     f'name="q1_{e["trial_id"]}" value="a"> Sample A</label> '
                     f'<label><input type="radio" '
                     f'name="q1_{e["trial_id"]}" value="b"> Sample B</label>'
                     f'</div>')
            for slot, lbl in (("a", "Sample A"), ("b", "Sample B")):
                opts = "".join(
                    f'<label><input type="radio" name="q2_{slot}_'
                    f'{e["trial_id"]}" value="{v}"> {v}</label> '
                    for v in range(1, 6))
                b.append(f'<div data-qlabel="q2" data-q2="1"><b>Q2 {lbl}'
                         f'</b> — as the target word/phrase heard in the '
                         f'Reference, does this rendering sound overall '
                         f'correct and natural? {opts}</div>')
            b.append("</fieldset>")
            parts.append("\n".join(b))
        else:
            b = [f'<fieldset id="{e["trial_id"]}" data-kind="single">']
            b.append(f'<p><b>Rendering:</b> <audio controls preload="auto" '
                     f'src="{e["arms"]["x"]["wav"]}"></audio></p>')
            opts = "".join(
                f'<label><input type="radio" name="q2_{e["trial_id"]}" '
                f'value="{v}"> {v}</label> ' for v in range(1, 6))
            b.append(f'<div data-qlabel="q2" data-q2="1"><b>Q2</b> — as the '
                     f'target word/phrase heard in the Reference, does this '
                     f'rendering sound overall correct and natural? {opts}'
                     f'</div>')
            b.append("</fieldset>")
            parts.append("\n".join(b))
    parts.append("</body></html>")
    return "\n".join(parts)

# ---- machine gates G1/G3/G4/G5 (G2 evaluated inline, hard stop) ------------
import math   # noqa: E402
import re     # noqa: E402

LEAK_WORDS = ["sentinel", "dss", "degraded", "residual", "category",
              "grain", "pink", "answer", "jui", "catch"]


def evaluate_g1(chunks, targets, underfilled, pools):
    checks = {"seed_is_20261008": SEED == 20261008,
              "n_targets_15": len(targets) == 15}
    rule_ok = True
    for t in targets:
        cat_ok = ((t["cat"] == "known-residual"
                   and t["d_i_adjacencies"] >= 1)          # Amendment 1 (R1)
                  or (t["cat"] == "mixed" and t["pure_i_count"] == 1)
                  or (t["cat"] == "normal" and t["pure_i_count"] == 0))
        len_ok = ((t["length"] == "word" and t["n_nuclei"] in (2, 3))
                  or (t["length"] == "phrase" and 4 <= t["n_nuclei"] <= 6)
                  or (t["length"] == "sentence" and t["n_nuclei"] >= 7))
        dur_ok = DUR_MIN_S <= t["duration_s"] <= DUR_MAX_S
        rule_ok = rule_ok and cat_ok and len_ok and dur_ok
    checks["selection_rule_per_target"] = bool(rule_ok)
    alloc_ok = True
    for cat in CATEGORIES:
        got = [t["length"] for t in targets if t["cat"] == cat]
        alloc_ok = (alloc_ok and got.count("word") == 2
                    and got.count("phrase") == 2 and got.count("sentence") == 1)
    checks["allocation_2_2_1_per_category"] = bool(alloc_ok)
    checks["no_underfilled_cells"] = len(underfilled) == 0
    keys = [t["key"] for t in targets]
    checks["no_duplicate_chunks"] = len(set(keys)) == 15
    checks["segs_raw_length_consistency"] = all(
        t["_raw_len"][0] == t["_raw_len"][1] for t in chunks)
    return {"ok": all(checks.values()), "checks": checks,
            "pools": pools, "underfilled": underfilled,
            "targets": [{"key": t["key"], "index": t["target_index"],
                         "cell": t["cell"]} for t in targets]}


def evaluate_g3(entries, keys_sha):
    all_have, post_ok, n_wavs = True, True, 0
    for e in entries:
        for a in e["arms"].values():
            n_wavs += 1
            if not a.get("sha16"):
                all_have = False
            elif sha16_file(os.path.join(PKG, a["wav"])) != a["sha16"]:
                post_ok = False
    return {"ok": bool(all_have and post_ok), "n_wavs": n_wavs,
            "all_sha16_recorded_post_write": all_have,
            "post_write_recheck_match": post_ok, "keys_sha16": keys_sha}


def evaluate_g4(entries, html):
    primary = [e for e in entries if e["kind"] == "primary"]
    bridge = [e for e in entries if e["kind"] == "bridge"]
    ids = [e["trial_id"] for e in entries]
    sheet_ids = re.findall(r'<fieldset id="([^"]+)"', html)
    blocks = html.split("<fieldset")[1:]
    # kind-aware (A2.3 fix): Q1 exists only on pair trials and precedes Q2
    # there; bridge ("single") trials carry Q2 ONLY (DR s6) and must NOT
    # carry Q1.
    q_order = all(
        (b.find('data-q1="1"') != -1
         and b.find('data-q1="1"') < b.find('data-qlabel="q2"'))
        if 'data-kind="pair"' in b
        else (b.find('data-q1="1"') == -1
              and b.find('data-qlabel="q2"') != -1)
        for b in blocks)
    pkg_wavs = {f for f in os.listdir(PKG) if f.endswith(".wav")}
    key_wavs = {a["wav"] for e in entries for a in e["arms"].values()}
    ref_eq_nat = all(
        e["arms"]["ref"]["sha16"] == e["arms"]["a"]["sha16"]
        or e["arms"]["ref"]["sha16"] == e["arms"]["b"]["sha16"]
        for e in primary if e["arms"]["a"]["role"] == "natural"
        or e["arms"]["b"]["role"] == "natural")
    roles_ok = all(
        sorted([e["arms"]["a"]["role"], e["arms"]["b"]["role"]])
        == ["dss", "natural"] for e in primary)
    checks = {
        "n_trials_25": len(entries) == 25,
        "n_primary_15": len(primary) == 15,
        "n_bridge_10": len(bridge) == 10,
        "one_to_one_trial_key_sheet":
            ids == sheet_ids == [f"e2e01_t{i:02d}" for i in range(1, 26)],
        "sentinels_exactly_3": sum(1 for e in primary if e["sentinel"]) == 3,
        "sentinel_one_per_category":
            sorted(e["category"] for e in primary if e["sentinel"])
            == sorted(CATEGORIES),
        "sentinel_type_ok": all(
            e["sentinel"]["type"] == "grain_shuffle50ms+pink20"
            for e in primary if e["sentinel"]),
        "bridge_positions_after_9": all(e["position"] > 9 for e in bridge),
        "q1_before_q2": bool(q_order),
        "audio_count_55": html.count("<audio") == 55,
        "position_labels_present":
            (html.count("<b>Reference:</b>") == 15
             and html.count("<b>Sample A:</b>") == 15
             and html.count("<b>Sample B:</b>") == 15
             and html.count("<b>Rendering:</b>") == 10
             and html.count("as the target word/phrase") == 41),
        "no_sheet_leaks":
            not any(w in html.lower() for w in LEAK_WORDS),
        "wav_sets_identical": pkg_wavs == key_wavs,
        "arms_roles_registered_only": bool(roles_ok),
        "reference_equals_natural_arm_bytes":
            bool(ref_eq_nat),   # L1 consequence, recorded not hidden
    }
    return {"ok": all(v for k, v in checks.items()
                      if k != "reference_equals_natural_arm_bytes"),
            "checks": checks}


def evaluate_g5(entries):
    rows, ok = [], True
    for e in entries:
        is_bridge = e["kind"] == "bridge"
        for slot, a in e["arms"].items():
            y, sr = read_wav(os.path.join(PKG, a["wav"]))
            finite = bool(np.isfinite(y).all())
            peak = float(np.abs(y).max())
            r = rms(y)
            dev = 20.0 * math.log10(max(r, 1e-12) / TARGET_RMS)
            if is_bridge:
                # byte-frozen reuse: identity is the check, levels recorded
                row_ok = (a.get("byte_frozen_copy") is True
                          and a["sha16"] == a["source_sha16"] and finite)
            else:
                row_ok = (finite and sr == 16000 and peak <= 0.95
                          and abs(dev) <= 0.5)
            ok = ok and row_ok
            rows.append({"trial": e["trial_id"], "slot": slot,
                         "role": a["role"], "sr": int(sr),
                         "peak": round(peak, 5), "rms": round(r, 5),
                         "rms_dev_db": round(dev, 3),
                         "byte_frozen": bool(is_bridge),
                         "ok": bool(row_ok)})
    return {"ok": bool(ok), "rows": rows}

# ---- main: frozen order ----------------------------------------------------
def main():
    t_start = time.time()
    started = datetime.now(timezone.utc).isoformat()
    chunks = load_chunks()
    targets, underfilled, pools = select_targets(chunks)
    g1 = evaluate_g1(chunks, targets, underfilled, pools)

    # G2 FIRST (DR s4): hard stop before any package rendering
    probes = [t for t in targets if t["length"] == G2_PROBE_LENGTH]
    g2_rows = g2_parity(probes)
    g2_ok = (len(g2_rows) == 3 and all(r["byte_identical"] for r in g2_rows))
    gates = {
        "G1_selection": g1,
        "G2_byte_parity": {
            "ok": bool(g2_ok),
            "probe_rule": f"the {G2_PROBE_LENGTH}-class targets "
                          f"(one per category)",
            "wrapper_F0": float(bb.F0),
            "probes": g2_rows,
        },
    }
    if not (g1["ok"] and g2_ok):
        out = {"gate": "E2E-01 build (DR s10)", "date": started,
               "governing_dr":
                   "docs/design/DSS_E2E01_Rendering_Evaluation_DR_2026-10-08.md",
               "seed": SEED, "gates": gates,
               "verdict": "GATE_FAIL — HARD STOP before package generation",
               "runtime_s": round(time.time() - t_start, 1)}
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print("GATE_FAIL:", [k for k, v in gates.items() if not v["ok"]])
        return 1

    # package only after G2 PASS
    final, sentinel_keys = build_package(targets)
    arm_counterbalance(final)
    entries = write_trials(final)
    html = sheet_html(entries)
    with open(SHEET_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    keys = {
        "session": "e2e01",
        "kind": "E2E-01 E1 reference-preference + acceptability (DR s7)",
        "governing_dr":
            "docs/design/DSS_E2E01_Rendering_Evaluation_DR_2026-10-08.md",
        "registered_at_head": "716273d",
        "seed": SEED,
        "amendments": ["Amendment 1 (2026-10-08): known-residual rule R0->R1 "
                       "(precedence-first); sampling frame data02_out U "
                       "data02_out_ext; allocation 2/2/1 unchanged"],
        "executor_principle": "mechanical executor of the frozen DR; no "
                              "reinterpretation; tie-break rules recorded",
        "presentation": {"sr": 16000, "target_rms": TARGET_RMS,
                         "release_fade_s": RELEASE_FADE_S,
                         "resample_48k_to_16k":
                             "scipy.signal.resample_poly(1,3)",
                         "normalize_then_fade": True},
        "render_path": "ann chunk -> from_opencpop_ann -> build_phn_timeline "
                       "-> schedule_19 -> up44 (GeometryAdapter 19->44) -> "
                       "render_seq (verbatim render_transition_16k loop; u_g "
                       "per constant-f0 note segment via lf_flow)",
        "q2_realization": "per-sample acceptability boxes preserve blindness; "
                          "the scorer reads the box of the role named in "
                          "q2_target_role as the registered Q2 (DR s7 wording "
                          "is the measured construct)",
        "interleaving_rule": "first 9 primary, then alternate "
                             "primary/bridge, leftover bridge appended (DR s7)",
        "sentinel_target_rule": "first selected target of each category in "
                                "selection order (DR s7 left the choice open; "
                                "rule recorded)",
        "g2_probe_rule": "the three sentence-class targets",
        "trials": entries,
    }
    with open(KEYS_PATH, "w", encoding="utf-8") as f:
        json.dump(keys, f, ensure_ascii=False, indent=1)
    keys_sha = sha16_file(KEYS_PATH)

    g3 = evaluate_g3(entries, keys_sha)
    g4 = evaluate_g4(entries, html)
    g5 = evaluate_g5(entries)
    gates["G3_provenance"] = g3
    gates["G4_package_structure"] = g4
    gates["G5_audio"] = {"ok": g5["ok"], "n_rows": len(g5["rows"]),
                         "fail_rows": [r for r in g5["rows"] if not r["ok"]],
                         "rows": g5["rows"]}
    ready = all(g["ok"] for g in gates.values())
    out = {"gate": "E2E-01 build (DR s10)", "date": started,
           "governing_dr":
               "docs/design/DSS_E2E01_Rendering_Evaluation_DR_2026-10-08.md",
           "seed": SEED, "gates": gates,
           "sentinel_target_keys": sentinel_keys,
           "package": {"dir": "rq_gt_pair/e2e01",
                       "sheet": os.path.basename(SHEET_PATH),
                       "keys": "e2e01_keys/e2e01_keys.json",
                       "n_wavs": sum(len(e["arms"]) for e in entries)},
           "verdict": "READY_TO_LISTEN" if ready
                      else "GATE_FAIL — see gates",
           "runtime_s": round(time.time() - t_start, 1)}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(out["verdict"], {k: v["ok"] for k, v in gates.items()})
    return 0 if ready else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        tb = traceback.format_exc()
        try:
            with open(OUT, "w", encoding="utf-8") as f:
                json.dump({"gate": "E2E-01 build (DR s10)",
                           "date": datetime.now(timezone.utc).isoformat(),
                           "verdict": "BUILDER_CRASH", "traceback": tb},
                          f, ensure_ascii=False, indent=1)
        finally:
            print(tb)
        sys.exit(3)






