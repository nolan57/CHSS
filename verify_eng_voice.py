"""ENG-SYS-01 (engine-level) gate wrapper: L2+L3 integrated SynthesizerVoice
— runs both builds x 2 process invocations each (cross-PROCESS determinism
in addition to the in-binary two-run check), machine-checks the four
experiment dimensions (functional / RTF / zero-alloc / determinism) plus
the f0 sanity probe.

Run: python verify_eng_voice.py [parity|fast|both]
Out: eng_voice_out.json
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")


def run_voice(exe, out):
    r = subprocess.run(
        [os.path.join(CPP, exe), "voice",
         os.path.join(CPP, "ctrl_assets.bin"),
         os.path.join(CPP, "ai_enc.onnx"), os.path.join(CPP, "ai_vel.onnx"),
         os.path.join(CPP, "ai_bio_enc.onnx"),
         os.path.join(CPP, "ai_gate_ref.bin"),
         os.path.join(CPP, "bio_vecs.bin"),
         os.path.join(CPP, out)],
        capture_output=True, text=True, timeout=3600, cwd=CPP)
    if r.returncode != 0:
        raise RuntimeError(f"{exe} rc={r.returncode}: {r.stderr[:300]}")
    with open(os.path.join(CPP, out), encoding="utf-8") as f:
        return json.load(f)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    builds = {"parity": ("eng_voice_p.exe", "voice_p.json"),
              "fast": ("eng_voice_f.exe", "voice_f.json")}
    sel = list(builds) if which == "both" else [which]
    results, metrics, all_ok = [], {}, True
    for b in sel:
        exe, raw = builds[b]
        t0 = time.time()
        d1 = run_voice(exe, raw)
        d2 = run_voice(exe, raw.replace(".json", "_run2.json"))
        el = time.time() - t0
        cross = d1["hash16"] == d2["hash16"]
        gates = dict(d1["gates"])
        gates["a17_cross_process"] = cross
        ok = all(gates.values())
        results.append({"build": b, "ok": ok, "gates": gates,
                        "in_process_a17": d1["a17_two_full_runs_identical"],
                        "cross_process_hash16": d1["hash16"],
                        "rtf_total": d1["rtf_total"],
                        "rtf_l3_only": d1["rtf_l3_only"],
                        "rtf_l2_only": d1["rtf_l2_only"],
                        "alloc_delta": d1["alloc_delta_steady_state"],
                        "f0_est_hz": d1["f0_est_hz"],
                        "max_abs": d1["max_abs"],
                        "tail_growth_worst": d1["tail_growth_worst"],
                        "peak_working_set_mb": d1["peak_working_set_mb"],
                        "elapsed_s": round(el, 1)})
        all_ok = all_ok and ok
        metrics[f"{b}_rtf"] = d1["rtf_total"]

    out = {"suite": "ENG-SYS-01 engine-level L2+L3 SynthesizerVoice "
                    "(integration experiment)",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": results, "metrics": metrics,
           "notes": "Unified memory structure (voice_engine.h): L2 "
                    "(KAN-lineage bio-inversion -> Zbio; flow-M6 encoder + "
                    "8-step Euler) + L3 (direct 6D map -> B-spline tract -> "
                    "KL lattice w/ damping) in ONE prepare()-allocated "
                    "structure; processBlock = map->source->lattice->16k -> "
                    "bio->enc->8x vel->A12 mix (y_final = y_dsp + "
                    "alpha*dy, alpha 0.1002 from the export lineage). "
                    "Rosenberg deterministic stand-in source (torch LF "
                    "oscillator unported, f0 from control, OQ from "
                    "airflow); x0 from engine-side splitmix64+Box-Muller "
                    "(A17 within-engine contract). Block = 1 s fixed "
                    "(fixed ONNX shapes; IoBinding with preallocated "
                    "in/out tensors). L3/L2 RTF split matches the plan "
                    "expectation (L3 ~0.006 vs earlier 0.0035 gate = "
                    "source-gen + per-call resample added)."}
    with open(os.path.join(BASE, "eng_voice_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-SYS-01-voice]", "PASS" if all_ok else "FAIL")
    for r in results:
        print(f"  {r['build']}: rtf={r['rtf_total']:.4f} "
              f"(l3={r['rtf_l3_only']:.4f} l2={r['rtf_l2_only']:.4f}) "
              f"alloc={r['alloc_delta']} cross-proc-a17="
              f"{r['gates']['a17_cross_process']} f0={r['f0_est_hz']:.2f}Hz")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
