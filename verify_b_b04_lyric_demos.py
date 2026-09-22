"""V4.2-B-b-04 lyric-singing DEMO samples (train-free, reuse-bb only).

Turns 8 REAL OpenCPOP lyric annotations (actual Chinese lyrics + per-phoneme
timing) into actual 16 kHz singing WAVs through the EXACT B-b-04 Stage-1
validated train-free chain — no new code path:

    ann(lyric, phn timing) -> build_phn_timeline -> schedule_19 (D7 anchors,
    per-frame A_19) -> up44 (mandatory 19->44 GeometryAdapter B-spline) ->
    render_transition_16k (validated L3 closed-glottis render, 16 kHz) ->
    write_wav16.

This is DEMO ONLY: same determinism gates, zero trained params (V1 core).
WAVs land in audio_demos/lyric_*.wav alongside the B-b-02/B-b-04 archetype
transition demos.

Run:  python -X utf8 verify_b_b04_lyric_demos.py
Evidence: b_b04_lyric_demos.json    Artifacts: audio_demos/lyric_*.wav
"""
import glob
import json
import os
import time

import numpy as np

import verify_b_b04 as b4
import verify_b_b02 as bb

FPS = b4.FPS                              # 100 fps frame grid (D6/D7)
N_WANT = 10                               # how many utterance examples

os.makedirs("audio_demos", exist_ok=True)


def lyric_timeline(slots, T, fps=FPS):
    """Per-frame A_19 lyric schedule - exactly b4.schedule_19's contract
    (anchors at phoneme centres + linear bridging over onset spans)."""
    a19, _ = b4.schedule_19(slots, T, fps=fps)
    return a19


def main():
    t0 = time.time()
    files = sorted(glob.glob(os.path.join(b4.ANN_DIR, "*.json")))
    rng = np.random.RandomState(20260920)
    rng.shuffle(files)
    sel = files[:N_WANT]

    demos = []
    for k, fp in enumerate(sel):
        with open(fp, encoding="utf-8") as f:
            ann = json.load(f)
        singer = ann.get("singer")
        lyric = ann.get("lyric", "") or (ann.get("transcription") or "")
        # score IR + phoneme/nucleus timeline (B-b-04 build_phn_timeline)
        ir = b4.from_opencpop_ann(fp)
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1 if ir.phn else 1
        ids, tokens, segs = b4.build_phn_timeline(ir, T, fps=FPS)
        a19 = lyric_timeline(segs, T, fps=FPS)
        # mandatory 19 -> 44 -> L3 render (validated chain)
        up = np.asarray([b4.up44(a19[t]) for t in range(T)])
        p = b4.render_schedule(up)            # bb.render_transition_16k
        path = os.path.join("audio_demos",
                            f"lyric_{singer}_{ann.get('segment_id','x')}.wav")
        bb.write_wav16(p, path, bb.ENGINE_RATE)
        demos.append({
            "index": k, "singer": singer,
            "segment": ann.get("segment_id"),
            "lyric": lyric, "n_frames": int(T),
            "finite": bool(np.isfinite(p).all()),
            "rms": float(np.sqrt(np.mean(np.asarray(p) ** 2))),
            "max_abs": float(np.abs(p).max()),
            "wav": path,
        })

    ver = {"n_demos": len(demos),
           "all_finite": bool(all(d["finite"] for d in demos)),
           "ok": bool(len(demos) == N_WANT
                      and all(d["finite"] and np.isfinite(d["rms"])
                              and np.isfinite(d["max_abs"])
                              for d in demos))}
    report = {"version": "1.0", "component": "V4.2-B-b-04-lyric-demos",
              "run_info": {"script": os.path.basename(__file__),
                           "fps": FPS, "n_examples": N_WANT,
                           "engine_rate": bb.ENGINE_RATE,
                           "elapsed_s": round(time.time() - t0, 1)},
              "demos": demos, "verdict": ver}
    with open("b_b04_lyric_demos.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({"verdict": ver}, indent=2))
    print(f"wavs -> audio_demos/lyric_*.wav  ({len(demos)})")
    print(f"evidence -> b_b04_lyric_demos.json  ({round(time.time()-t0,1)} s)")


if __name__ == "__main__":
    main()
