"""Score-interpreter verification suite (plan 2026-09-19, gates S1-S3).

  S1  contract: M3.3 schema v1.0 fields, t = k*0.01 exact, confidence in
      [0,1]; DSS1 binary magic + little-endian header + value round-trip.
  S2  score fidelity (synthetic IR with known ground truth): per-note
      platform median |cents| <= 20 (35 ms raised-cosine transition zones
      excluded), onset alignment <= 10 ms, rest-breath lift rules, melisma
      no-re-onset, onset-cluster merge (emergent max in _attack_at).
  S3  causal integrity: CGA identity corr >= 0.99/dim (draft vs refined),
      refined stream within TRAIN_RANGES (structural clamp assertion),
      do() intervention leakage < 5 cents (P2-05 harness pattern), and the
      FORMAL P2-04 protocol re-run on the CGA checkpoint (21-point per-dim
      sweeps, f0 jitter < 1 cent, other-dim drift < 2% of range).

Run: python verify_score_interpreter.py
Out: score_interp_out.json
"""
import json
import math
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import score_interpreter as si

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""),
          flush=True)


def cents(f, f_ref):
    return 1200.0 * np.log2(np.maximum(f, 1e-9) / f_ref)


def synth_ir() -> si.ScoreIR:
    """Known ground truth: 4 notes (C4 0.5s -> E4 0.5s -> rest 0.2s -> G4
    0.6s melisma pair G4+A4), one breath pause, one consonant cluster
    syllable, one slurred note without its own syllable."""
    notes = [
        si.Note(60.0, 0.10, 0.60, 0.7),    # C4
        si.Note(64.0, 0.60, 1.10, 0.8),    # E4 (35 ms glide at 0.60)
        si.Note(None, 1.10, 1.30),         # rest 200 ms -> full breath
        si.Note(67.0, 1.30, 1.90, 0.6),    # G4 (syllable 1 of slur group)
        si.Note(69.0, 1.90, 2.40, 0.6),    # A4 (slurred: no own syllable)
    ]
    syl = [
        si.Syllable("yi", "y", "i", 0.10, 0.60),
        si.Syllable("zhen", "zh", "en", 0.60, 1.10),
        si.Syllable("AP", "AP", "AP", 1.10, 1.30),
        si.Syllable("guang", "g", "uang", 1.30, 2.40),   # spans both notes
    ]
    ir = si.ScoreIR(notes=notes, syllables=syl,
                    phrases=[(0.10, 1.10), (1.30, 2.40)], name="synth")
    return ir


def main():
    t0 = time.time()
    results = {"gates": {}}

    # ── build synthetic IR + real OpenCPOP IR ─────────────────────────────
    ir = synth_ir()
    T = int(math.ceil(ir.duration() * si.FPS)) + 1
    draft = si.build_expression(ir, T)
    refined = si.apply_cga(draft)
    art = si.interpret(ir, out_dir=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "score_out"))

    # ── S1: contract ──────────────────────────────────────────────────────
    with open(art["json"], encoding="utf-8") as f:
        doc = json.load(f)
    meta = doc["meta"]
    s1_meta = (meta["schema_version"] == "v1.0" and
               meta["sample_rate"] == 16000 and
               meta["timestamp_alignment"] == "sample_exact")
    ts = [fr["t"] for fr in doc["frames"]]
    grid_ok = all(abs(ts[i] - i * 0.01) < 1e-9 for i in range(len(ts)))
    conf = np.array([fr["control_confidence"] for fr in doc["frames"]])
    conf_ok = bool(np.all(conf >= 0.0) and np.all(conf <= 1.0))
    with open(art["bin"], "rb") as f:
        blob = f.read()
    magic = blob[:4]
    T_b, ncol, fps = struct.unpack("<3i", blob[4:16])
    vals = np.frombuffer(blob[16:16 + 8 * T_b * ncol], dtype="<f8") \
        .reshape(T_b, ncol)
    pad = (-T) % 100
    bin_ok = (magic == b"DSS1" and ncol == 6 and fps == 100 and
              T_b == T + pad and not np.isnan(vals).any() and
              np.array_equal(vals[:T], refined) and
              (pad == 0 or np.array_equal(vals[T:],
                                          np.repeat(refined[-1:], pad,
                                                    axis=0))))
    s1 = s1_meta and grid_ok and conf_ok and bin_ok
    check("S1 schema v1.0 + t-grid + confidence + DSS1 binary round-trip",
          s1, f"frames={len(ts)} magic={magic} T={T_b}")
    results["gates"]["S1_contract"] = bool(s1)

    # ── S2: score fidelity (draft column 0 vs ground truth) ───────────────
    f0 = draft[:, 0]
    times = np.arange(T) / si.FPS
    worst_note_cents = 0.0
    for n in [n for n in ir.notes if n.midi is not None]:
        target = si.midi_to_hz(n.midi)
        # platform frames: inside the note, outside the 35 ms transition
        mask = [(times[k] >= n.start + 0.020) and (times[k] <= n.end - 0.020)
                for k in range(T)]
        idx = [k for k in range(T) if mask[k] and n.start <= times[k] < n.end]
        if not idx:
            continue
        med = float(np.median(np.abs(cents(f0[idx], target))))
        worst_note_cents = max(worst_note_cents, med)
    s2_pitch = worst_note_cents <= 20.0
    check("S2a per-note platform median |cents| <= 20",
          s2_pitch, f"worst={worst_note_cents:.2f} cents")

    # onset alignment: at note.start + 20 ms (past the half transition) the
    # pitch must be within 10 cents of the target
    onset_ok = True
    for n in [n for n in ir.notes if n.midi is not None]:
        k = int(round((n.start + 0.020) * si.FPS))
        if k < T and abs(cents(f0[k], si.midi_to_hz(n.midi))) > 10.0:
            onset_ok = False
    check("S2b onset alignment <= 10 cents at start+20 ms", onset_ok)

    # rest breath: airflow lift >= 0.15 somewhere in the 200 ms rest
    rest_mask = (times >= 1.10) & (times < 1.30)
    s2_breath = bool(np.max(draft[rest_mask, 2]) - 0.30 >= 0.15)
    check("S2c rest-breath airflow lift >= 0.15 (>=80 ms rest)", s2_breath)

    # melisma: the slurred note (1.90-2.40) carries no onset envelope ->
    # attack stays at baseline there (vs the onset peak at 1.30)
    slur_mask = (times >= 1.95) & (times < 2.35)
    onset_mask = (times >= 1.30) & (times < 1.36)
    s2_melisma = (float(np.max(draft[slur_mask, 5])) <= 0.35 and
                  float(np.max(draft[onset_mask, 5])) >= 0.5)
    check("S2d melisma no-re-onset (attack baseline on slurred note)",
          s2_melisma)

    # consonant-cluster merge: onset envelopes within 20 ms take the max
    # (emergent in _attack_at) — probe with two tight syllables
    ir2 = synth_ir()
    ir2.syllables.append(si.Syllable("zhi", "zh", "i", 1.295, 1.30))
    d2 = si.build_expression(ir2, T)
    k = int(1.31 * si.FPS)
    s2_cluster = d2[k, 5] <= max(draft[k, 5], 0.85) + 1e-9
    check("S2e onset-cluster MAX (no additive stacking)", s2_cluster)
    s2 = s2_pitch and onset_ok and s2_breath and s2_melisma and s2_cluster
    results["gates"]["S2_score_fidelity"] = bool(s2)

    # ── S3: causal integrity ──────────────────────────────────────────────
    # identity per dim
    id_corr = []
    for j in range(1, 6):   # expression dims through the causal graph
        a, b = draft[:, j], refined[:, j]
        sa, sb = np.std(a), np.std(b)
        c = float(np.corrcoef(a, b)[0, 1]) if sa > 1e-12 and sb > 1e-12 else 1.0
        id_corr.append(c)
    f0_bypass = bool(np.array_equal(refined[:, 0], draft[:, 0]))
    s3_id = all(c >= 0.99 for c in id_corr) and f0_bypass
    check("S3a CGA identity corr >= 0.99/dim (5 expr dims) + f0 boundary "
          "bypass", s3_id,
          " ".join(f"{c:.4f}" for c in id_corr) + f" f0_bypass={f0_bypass}")

    # structural range assertion (CGA heads clamp by construction)
    in_range = all(
        bool(np.all(refined[:, j] >= lo - 1e-9) and
             np.all(refined[:, j] <= hi + 1e-9))
        for j, (lo, hi) in enumerate(si.TRAIN_RANGES))
    check("S3b refined stream within TRAIN_RANGES (structural clamp)",
          in_range)

    # do() intervention leakage (P2-05 pattern on the CGA)
    import torch
    from dss_adapter_causal import CausalRouting
    ck = torch.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "checkpoints", "adapter_causal_s3_final.pth"),
                    map_location="cpu", weights_only=False)
    model = CausalRouting()
    model.load_state_dict(ck["model"])
    model.eval()
    mid = torch.tensor([[440.0, 0.5, 0.5, 0.5, 0.6283, 0.5]])
    with torch.no_grad():
        base = model.forward_matrix(mid)[0].numpy()
    worst_f0_drift = 0.0
    for j in (1, 2, 3, 5):
        x = mid.clone()
        lo, hi = si.TRAIN_RANGES[j]
        x[0, j] = lo + 0.7 * (hi - lo)
        with torch.no_grad():
            out = model.forward_matrix(x)[0].numpy()
        worst_f0_drift = max(worst_f0_drift,
                             abs(1200.0 * math.log2(max(out[0], 1e-9) /
                                                    max(base[0], 1e-9))))
    s3_leak = worst_f0_drift < 5.0
    check("S3c do() forbidden -> f0 leakage < 5 cents", s3_leak,
          f"worst={worst_f0_drift:.4f} cents")

    # P2-04 formal protocol: 21-point per-dim sweeps through the CGA
    p2_04 = True
    p2_detail = []
    for j in range(6):
        lo, hi = si.TRAIN_RANGES[j]
        sweep = np.linspace(lo, hi, 21)
        xs = np.tile(np.array([[440.0, 0.5, 0.5, 0.5, 0.6283, 0.5]],
                              dtype=np.float32), (21, 1))
        xs[:, j] = sweep
        with torch.no_grad():
            ys = model.forward_matrix(torch.tensor(xs)).numpy()
        f0_jit = float(np.max(ys[:, 0]) - np.min(ys[:, 0]))
        drifts = [float(np.max(np.abs(ys[:, d] - ys[0, d])) /
                        (si.TRAIN_RANGES[d][1] - si.TRAIN_RANGES[d][0]))
                  for d in range(6) if d != j]
        f0_ok = f0_jit < 1.0
        drift_ok = all(d < 0.02 for d in drifts)
        if j == 0:
            # sweeping f0: f0 follows the sweep; only other-dim drift applies
            p2_04 = p2_04 and drift_ok
            p2_detail.append(f"axis0 drift_max={max(drifts):.4f}")
        else:
            p2_04 = p2_04 and f0_ok and drift_ok
            p2_detail.append(f"axis{j} f0_jit={f0_jit:.3f}c "
                             f"drift_max={max(drifts):.4f}")
    check("S3d P2-04 formal protocol re-run on CGA (closed)", p2_04,
          "; ".join(p2_detail))
    s3 = s3_id and in_range and s3_leak and p2_04
    results["gates"]["S3_causal_integrity"] = bool(s3)

    out = {"suite": "Score-interpreter verification (S1-S3)",
           "ok": bool(all(results["gates"].values())),
           "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "gates": results["gates"],
           "identity_corr": id_corr,
           "p2_04_detail": p2_detail,
           "worst_note_cents": worst_note_cents,
           "notes": "draft 6D = rule-based expression v1 (deterministic); "
                    "refined = frozen M3.2 CGA (adapter_causal_s3_final); "
                    "exports = M3.3 schema v1.0 JSON + DSS1 flat frames for "
                    "the C++ streamrender path; P2-04 closed = canonical "
                    "21-point decouple protocol on the CGA checkpoint"}
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "score_interp_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed "
          f"({time.time() - t0:.1f}s)")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
