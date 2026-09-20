"""E2E demo: a real OpenCPOP score -> score interpreter -> frozen CGA ->
M3.3 stream + DSS1 binary -> C++ SynthesizerVoice streamrender -> per-note
f0 table (rendered audio vs score pitch).

Run:  python score_e2e_demo.py
      python score_e2e_demo.py render   (skip interpretation, C++ render only)
Out:  score_out/<name>.{frames.bin,stream.json} + cpp/stream_render.bin
      + score_e2e_out.json
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "score_out")
ANN = os.path.join(BASE, "data_pipeline", "data02_out", "ann",
                   "acesinger_10_2044001628.json")


def f0_autocorr(x, sr=16000, f_lo=100.0, f_hi=600.0):
    x = x - x.mean()
    lag_lo, lag_hi = int(sr / f_hi), int(sr / f_lo)
    ac = np.correlate(x, x, mode="full")[len(x) - 1:]
    if lag_hi >= len(ac):
        lag_hi = len(ac) - 2
    lag = lag_lo + int(np.argmax(ac[lag_lo:lag_hi]))
    if 0 < lag < len(ac) - 1:
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        d = a - 2 * b + c
        if abs(d) > 1e-12:
            lag = lag + 0.5 * (a - c) / d
    return sr / lag


def main(render_only=False):
    import score_interpreter as si
    os.makedirs(OUT, exist_ok=True)
    if not render_only:
        ir = si.from_opencpop_ann(ANN)
        print(f"[demo] score: {ir.name}  notes={len(ir.notes)} "
              f"syllables={len(ir.syllables)} phrases={len(ir.phrases)}")
        art = si.interpret(ir, out_dir=OUT)
        print(f"[demo] exported: {art['bin']}  {art['json']}")
    name = "acesinger_10_2044001628"
    frames_path = os.path.join(OUT, name + ".frames.bin")

    # C++ render
    exe = os.path.join(CPP, "eng_voice_p.exe")
    out_json = os.path.join(CPP, "stream_p.json")
    r = subprocess.run([exe, "streamrender",
                        os.path.join(CPP, "ctrl_assets.bin"),
                        os.path.join(CPP, "ai_enc.onnx"),
                        os.path.join(CPP, "ai_vel.onnx"),
                        os.path.join(CPP, "ai_bio_enc.onnx"),
                        os.path.join(CPP, "ai_gate_ref.bin"),
                        os.path.join(CPP, "bio_vecs.bin"),
                        frames_path, out_json],
                       capture_output=True, text=True, timeout=3600,
                       cwd=CPP)
    if r.returncode != 0:
        raise RuntimeError(f"streamrender rc={r.returncode}: {r.stderr[:200]}")
    with open(out_json, encoding="utf-8") as f:
        s4 = json.load(f)
    render = np.fromfile(os.path.join(CPP, "stream_render.bin"),
                         dtype=np.float64)

    # per-note f0 table (voiced notes >= 0.25 s, interior 60%)
    ir = si.from_opencpop_ann(ANN)
    rows, worst = [], 0.0
    k = 0
    for n in ir.notes:
        if n.midi is None or n.midi <= 0:
            k += 1
            continue
        dur = n.end - n.start
        if dur < 0.25:
            k += 1
            continue
        a = int(n.start * 16000) + int(dur * 0.2 * 16000)
        b = int(n.end * 16000) - int(dur * 0.2 * 16000)
        seg = render[a:b]
        if seg.size < 1600:
            k += 1
            continue
        f0_est = f0_autocorr(seg)
        f0_ref = si.midi_to_hz(n.midi)
        cents = 1200.0 * np.log2(f0_est / f0_ref)
        worst = max(worst, abs(cents))
        rows.append({"note_idx": k, "midi": n.midi, "f0_ref": round(f0_ref, 2),
                     "f0_rendered": round(f0_est, 2),
                     "cents": round(float(cents), 1)})
        k += 1
    med_cents = float(np.median([abs(r["cents"]) for r in rows])) if rows else None
    gate = med_cents is not None and med_cents <= 50.0
    out = {"suite": "Score-interpreter E2E demo (real OpenCPOP score)",
           "ok": bool(gate and s4["ok"]),
           "date": __import__("time").strftime("%Y-%m-%d %H:%M:%S"),
           "s4_gates": s4["gates"], "s4_rtf": s4["rtf"],
           "per_note": rows,
           "median_abs_cents": med_cents,
           "gate_median_abs_cents_le_50": gate,
           "notes": "autocorr estimator on the Rosenberg+residual render; "
                    "the estimator carries its own documented bias (see "
                    "ENG-TEST-01 T3) — median across notes is the gate"}
    with open(os.path.join(BASE, "score_e2e_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"[demo] C++ S4: {s4['gates']} rtf={s4['rtf']:.3f}")
    for rrow in rows:
        print(f"  note {rrow['note_idx']:>2} midi {rrow['midi']:>5.1f} "
              f"ref {rrow['f0_ref']:>7.2f} Hz -> rendered "
              f"{rrow['f0_rendered']:>7.2f} Hz  ({rrow['cents']:+.1f} c)")
    print(f"[demo] median |cents| = {med_cents:.1f}  -> "
          f"{'PASS' if out['ok'] else 'FAIL'}")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(render_only="--render-only" in sys.argv))
