"""V4.2 DEMO (no new gates) — lyric-singing samples through the VALIDATED
train-free chain, reused EXACTLY from V4.2-B-b-04 Stage-1 (verify_b_b04)
and V4.2-B-b-03 (score_interpreter/phoneme timeline).

This is a **consumer demo**, not a gate: it reuses the already-validated
phoneme->geometry core on real OpenCPOP lyric annotations (which carry the
actual per-phoneme lyric timeline + F0 note stream), upscales each single
utterance through the MANDATORY 19->44 GeometryAdapter chain, and renders it
as a 16-bit 16 kHz mono WAV with the same closed-glottis L3 family
(tract.waveguide.render_transition_16k) that passed B-b-02 Q2-Q4 + B-b-04
Q2/Q3 dual adjudication.

Chain per utterance (bit-for-bit the V4.2-B-b-04 V1 route):
    OpenCPOP ann (lyrics) -> ScoreIR -> build_phn_timeline (per-phoneme,
    real timing) -> schedule_19 (per-frame A_19: anchors at phoneme centres,
    linear bridging, D7-locked) -> GeometryAdapter 19->44 (B-spline)
    -> L3 waveguide render_transition_16k -> peak-normalized 16-bit WAV.

Outputs:
    audio_demos/lyric_<singer>_<idx>.wav   (one real lyric utterance each)
    lyric_samples_out.json                 (verbatim evidence, incl. WAV
                                            hashes + determinism)
"""
import glob
import hashlib
import json
import os
import time

import numpy as np

import verify_b_b04 as b4
import verify_b_b02 as bb

OUT = "b_b04_lyric_samples_out.json"
WAV_DIR = "audio_demos"
ANN_DIR = os.path.join("data_pipeline", "data02_out", "ann")

N_DEMO = 6
SEED = 20260920


def sha16(b):
    return hashlib.sha256(b).hexdigest()[:16]


def main():
    t0 = time.time()
    rng = np.random.RandomState(SEED)
    files = sorted(glob.glob(os.path.join(ANN_DIR, "*.json")))
    rng.shuffle(files)
    sel = files[:N_DEMO]

    samples = []
    for idx, fp in enumerate(sel):
        ir = b4.from_opencpop_ann(fp)
        T = int(np.ceil(ir.phn[-1][2] * b4.FPS)) + 1
        ids, tokens, segs = b4.build_phn_timeline(ir, T, fps=b4.FPS)
        a19, slot_ids = b4.schedule_19(segs, T, fps=b4.FPS)
        up = np.asarray([b4.up44(a19[k]) for k in range(T)])
        p16 = bb.render_transition_16k(up)
        y16 = np.asarray(p16, dtype=np.float64).ravel()
        y16 /= max(1e-9, float(np.abs(y16).max())) if np.abs(y16).max() else 1
        # scale like the validated demos (peak-normalized to 0.9)
        peak = float(np.abs(y16).max()) or 1.0
        y16 = 0.9 * y16 / peak
        wav = os.path.join(WAV_DIR,
                           f"lyric_{os.path.basename(fp).split('_')[1]}"
                           f"_{idx}.wav")
        bb.write_wav16(y16, wav, 16000)
        samples.append({
            "file": os.path.basename(fp),
            "singer": int(os.path.basename(fp).split("_")[1]),
            "lyric": ir.name,
            "phonemes": tokens,
            "T": T,
            "a19_finite": bool(np.isfinite(a19).all()),
            "a19_min_m2": float(a19.min()),
            "a19_max_m2": float(a19.max()),
            "schedule_deterministic": bool(np.array_equal(
                a19, b4.schedule_19(segs, T, fps=b4.FPS)[0])),
            "render_finite": bool(np.isfinite(y16).all()),
            "render_rms": round(float(np.sqrt(np.mean(y16 ** 2))), 4),
            "wav": wav,
            "wav_sha16": sha16(open(wav, "rb").read()),
        })

    report = {
        "component": "V4.2 lyric-singing samples (demo, reuses B-b-04 core)",
        "chain": "ann -> ScoreIR -> phn timeline -> A_19 schedule -> "
                 "19->44 GeometryAdapter -> L3 waveguide -> 16 kHz WAV",
        "validated_by": ["V4.2-B-b-02 Q2-Q4", "V4.2-B-b-03",
                          "V4.2-B-b-04 Stage-1 S1/S2/Q2/Q3/Q4"],
        "n_utterances": len(samples),
        "all_finite": bool(np.isfinite(np.asarray(
            [[s["a19_finite"], s["render_finite"]]
             for s in samples])).all() and
            all(s["a19_finite"] and s["render_finite"]
                and s["schedule_deterministic"] for s in samples)),
        "all_deterministic": bool(all(s["schedule_deterministic"]
                                      for s in samples)),
        "samples": samples,
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"[lyric-samples] {len(samples)} WAVs in {WAV_DIR}/ "
          f"-> {OUT} ({round(time.time() - t0, 1)} s)")


if __name__ == "__main__":
    main()
