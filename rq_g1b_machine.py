# -*- coding: utf-8 -*-
"""rq_g1b_machine: RQ-2 machine half — G1-B / IG-3 on candidate-regime renders.

Does NOT train. Does NOT retune Component identity.

Measures the listen_rq_compare D0 renders (geo-lib → KL → NSF) with the
independent env_formants instrument and applies the frozen IG-3 bars:
  R1: F1(a) > F1(i) and F1(a) > F1(u)
  R2: |F1(v) - geo-lib F1(v)| <= 200 Hz   (per-register hard gate)

Scope: F0=120 and F0=385 only (PCA-2 certificate candidates).
Excluded regimes are NOT silently averaged in.

Human G1-C remains required before any production_ready flip.

Run:  python -X utf8 rq_g1b_machine.py
Writes rq_g1b_out.json
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

LISTEN = os.path.join(BASE, "listen_rq_compare")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "rq_g1b_out.json")
PILOT = ["a", "i", "u"]
F0S = [120.0, 385.0]
F1_TOL = 200.0  # IG-3 basin (pcf7 / freeze)


def env_formants(audio, sr=44100, t_center=0.30, n_form=2, floor_db=20.0):
    """ZW-V1 independent instrument family (numpy-only; no scipy)."""
    y = np.asarray(audio, dtype=np.float64)
    if y.size < 256:
        return []
    c = int(t_center * sr)
    half = int(0.075 * sr)  # ~150 ms window
    lo = max(0, c - half)
    hi = min(len(y), c + half)
    seg = y[lo:hi]
    if seg.size < 256:
        seg = y[: min(len(y), 2048)]
    win = np.hanning(seg.size)
    seg = seg * win
    nfft = 16384
    spec = np.abs(np.fft.rfft(seg, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    db = 20.0 * np.log10(spec + 1e-12)
    band = freqs >= 180.0
    if not band.any():
        return []
    db[freqs < 180.0] = float(db[band].min())
    k = 135
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    out = []
    for i in range(2, len(freqs) - 2):
        if (env[i] >= env[i - 1] and env[i] >= env[i + 1]
                and freqs[i] >= 180.0 and env[i] >= -floor_db):
            out.append((float(freqs[i]), float(env[i])))
    merged = []
    for fr, lv in out:
        if merged and fr - merged[-1][0] < 150.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    if len(merged) >= n_form:
        return [fr for fr, _ in merged[:n_form]]
    if merged:
        f1 = merged[0][0]
        tail = [(fr, lv) for fr, lv in out if fr >= f1 + 250.0]
        if tail:
            return [merged[0][0], max(tail, key=lambda x: x[1])[0]]
    return [fr for fr, _ in merged]


def load_wav(path):
    import wave
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        ch = w.getnchannels()
        sw = w.getsampwidth()
        raw = w.readframes(n)
    if sw == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sw == 4:
        x = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        raise ValueError(f"unsupported sampwidth {sw}")
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    return x, sr


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    fm_lib = lib["formants_meas"].item()

    rows = []
    for f0 in F0S:
        forms = {}
        for v in PILOT:
            path = os.path.join(LISTEN, f"pcf5_d0_{v}_f0{int(f0)}.wav")
            if not os.path.exists(path):
                forms[v] = []
                rows.append({"f0": f0, "phoneme": v, "ok": False, "detail": "missing wav"})
                continue
            y, sr = load_wav(path)
            # mid window of short clips
            t_c = min(0.30, max(0.05, len(y) / sr * 0.5))
            fr = env_formants(y, sr=sr, t_center=t_c, n_form=2)
            forms[v] = fr

        f1 = {v: (forms[v][0] if forms[v] else None) for v in PILOT}
        # R1 order
        r1 = (f1.get("a") is not None and f1.get("i") is not None and f1.get("u") is not None
              and f1["a"] > f1["i"] and f1["a"] > f1["u"])
        # R2 basin vs geo-lib
        basin = {}
        r2 = True
        for v in PILOT:
            if f1[v] is None:
                basin[v] = False
                r2 = False
            else:
                d = abs(f1[v] - float(fm_lib[v][0]))
                basin[v] = bool(d <= F1_TOL)
                r2 = r2 and basin[v]
        status = "PASS" if (r1 and r2) else "FAIL"
        rows.append({
            "f0": f0,
            "kind": "render_NSF",
            "F1": f1,
            "F2": {v: (forms[v][1] if len(forms[v]) > 1 else None) for v in PILOT},
            "geo_lib_F1": {v: float(fm_lib[v][0]) for v in PILOT},
            "R1_F1_a_max": bool(r1),
            "R2_basin": bool(r2),
            "basin_detail": basin,
            "IG3": status,
            "tol_f1_hz": F1_TOL,
            "instrument": "env_formants (independent; not training proxy)",
        })

    # per-register hard gate — any FAIL register → arm FAIL
    by_f0 = {r["f0"]: r for r in rows if r.get("kind") == "render_NSF"}
    all_pass = all(r.get("IG3") == "PASS" for r in by_f0.values()) and len(by_f0) == 2

    # G1-B vs certificate (must match certificate PASS rows)
    cert_match = True
    for f0 in (120.0, 385.0):
        path = os.path.join(BASE, "component_certificates", "a.json")
        with open(path, encoding="utf-8") as f:
            cert = json.load(f)
        cert_st = {x["regime"]: x["status"] for x in cert["realization"]["certified"]}
        key = f"F0={int(f0)}"
        machine = by_f0.get(f0, {}).get("IG3")
        # Certificate says PASS for these candidates; machine re-measure must agree or flag
        if cert_st.get(key) == "PASS" and machine != "PASS":
            cert_match = False

    payload = {
        "gate": "RQ-2 G1-B / IG-3 machine half (candidate regimes only)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": {"candidates": F0S, "excluded": ["220", "300_a0.1", "alpha>=0.2"]},
        "invariant": "machine FAIL on a register does not mark Component FAIL",
        "rows": rows,
        "per_register_hard_gate": all_pass,
        "agrees_with_certificate_candidates": cert_match,
        "G1C_human_required": True,
        "production_ready": False,
        "PASS": bool(all_pass and cert_match),
        "next": "human G1-C on listen_rq_compare/g1c_abx.html",
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    for r in rows:
        if r.get("kind") == "render_NSF":
            print(f"F0={int(r['f0'])} F1={r['F1']} R1={r['R1_F1_a_max']} "
                  f"R2={r['R2_basin']} IG3={r['IG3']}")
    print("rq_g1b_machine:", "PASS" if payload["PASS"] else "FAIL",
          f"hard_gate={all_pass} cert_match={cert_match}")
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
