"""ENG-CTRL-05 audio demos: one render per ACCEPTED INPUT FORMAT.

  demo 1 — OpenCPOP annotation JSON (real transcribed score)
  demo 2 — MIDI file + Chinese lyrics text (.mid built here with mido,
           lyrics via pypinyin — the free-text input path)
  demo 3 — programmatic Score IR (melisma + breath + 35 ms glides)

All three run the identical pipeline: score_interpreter.interpret() ->
DSS1 frames -> cpp/eng_voice_p.exe streamrender -> 16 kHz float render ->
16-bit PCM WAV (mono, peak-normalized to 0.9).

Out: audio_demos/<name>.wav + score_demos_out.json
"""
import json
import math
import os
import struct
import subprocess
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "audio_demos")
SR = 16000
sys.path.insert(0, BASE)
import score_interpreter as si  # noqa: E402


def write_wav(path, x, sr=SR):
    peak = np.max(np.abs(x)) or 1.0
    pcm = (x / peak * 0.9 * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def render_frames(frames_path, tag):
    exe = os.path.join(CPP, "eng_voice_p.exe")
    out_json = os.path.join(CPP, f"stream_{tag}.json")
    r = subprocess.run([exe, "streamrender",
                        os.path.join(CPP, "ctrl_assets.bin"),
                        os.path.join(CPP, "ai_enc.onnx"),
                        os.path.join(CPP, "ai_vel.onnx"),
                        os.path.join(CPP, "ai_bio_enc.onnx"),
                        os.path.join(CPP, "ai_gate_ref.bin"),
                        os.path.join(CPP, "bio_vecs.bin"),
                        frames_path, out_json],
                       capture_output=True, text=True, timeout=3600, cwd=CPP)
    if r.returncode != 0:
        raise RuntimeError(f"streamrender rc={r.returncode}: {r.stderr[:200]}")
    with open(out_json, encoding="utf-8") as f:
        return json.load(f)


def f0_at(x, t0, t1, sr=SR):
    seg = x[int(t0 * sr):int(t1 * sr)]
    if seg.size < sr // 4:
        return None
    seg = seg - seg.mean()
    lag_lo, lag_hi = int(sr / 600.0), int(sr / 100.0)
    ac = np.correlate(seg, seg, mode="full")[len(seg) - 1:]
    lag = lag_lo + int(np.argmax(ac[lag_lo:lag_hi]))
    if 0 < lag < len(ac) - 1:
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        d = a - 2 * b + c
        if abs(d) > 1e-12:
            lag += 0.5 * (a - c) / d
    return sr / lag


def make_demo_mid_and_lyrics():
    """8-note original melody, 120 BPM, one note per syllable."""
    import mido
    mid = mido.MidiFile(type=0, ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
    melody = [60, 62, 64, 67, 69, 67, 64, 60]      # C4 D4 E4 G4 A4 G4 E4 C4
    dur, gap = 0.40, 0.05
    t_prev = 0
    for m in melody:
        on_t, off_t = t_prev, t_prev + dur         # mido msg.time = DELTA ticks
        track.append(mido.Message("note_on", note=m, velocity=90,
                                  time=int(round((on_t - t_prev) * 960))))
        track.append(mido.Message("note_off", note=m, velocity=0,
                                  time=int(round((off_t - on_t) * 960))))
        t_prev = off_t
        t_prev += gap
    mid_path = os.path.join(OUT, "demo2.mid")
    mid.save(mid_path)
    lyr_path = os.path.join(OUT, "demo2_lyrics.txt")
    with open(lyr_path, "w", encoding="utf-8") as f:
        f.write("月光照在海面上")
    return mid_path, lyr_path


def main():
    os.makedirs(OUT, exist_ok=True)
    demos = []

    # ── demo 1: OpenCPOP annotation JSON ─────────────────────────────────
    ann = os.path.join(BASE, "data_pipeline", "data02_out", "ann",
                       "acesinger_10_2044001628.json")
    ir1 = si.from_opencpop_ann(ann)
    art1 = si.interpret(ir1, out_dir=OUT)
    s4 = render_frames(art1["bin"], "d1")
    render = np.fromfile(os.path.join(CPP, "stream_render.bin"),
                         dtype=np.float64)
    wav1 = os.path.join(OUT, "demo1_opencpop.wav")
    write_wav(wav1, render)
    f0_1 = f0_at(render, 0.40, 0.70)
    demos.append({
        "input_format": "OpenCPOP annotation JSON (real transcribed score)",
        "source": ann, "ir_notes": len(ir1.notes),
        "ir_syllables": len(ir1.syllables),
        "stream_json": art1["json"], "frames_bin": art1["bin"],
        "wav": wav1, "duration_s": round(len(render) / SR, 2),
        "s4_gates": s4["gates"], "rtf": s4["rtf"],
        "f0_probe": {"t": "0.40-0.70 s (note midi 62 = 293.66 Hz)",
                     "hz": round(f0_1, 2) if f0_1 else None}})
    print(f"[demo1] OpenCPOP ann -> {wav1} ({s4['rtf']:.2f} RTF, "
          f"f0@probe {f0_1 and round(f0_1, 1)} Hz)")

    # ── demo 2: MIDI file + Chinese lyrics ───────────────────────────────
    mid_path, lyr = make_demo_mid_and_lyrics()
    ir2 = si.from_mid(mid_path, lyr)
    art2 = si.interpret(ir2, out_dir=OUT)
    s4 = render_frames(art2["bin"], "d2")
    render = np.fromfile(os.path.join(CPP, "stream_render.bin"),
                         dtype=np.float64)
    wav2 = os.path.join(OUT, "demo2_midi_lyrics.wav")
    write_wav(wav2, render)
    f0_2 = f0_at(render, 0.05, 0.35)          # first note C4 = 261.63
    demos.append({
        "input_format": "MIDI file + Chinese lyrics (mido + pypinyin)",
        "source": {"midi": mid_path, "lyrics": lyr},
        "ir_notes": len(ir2.notes), "ir_syllables": len(ir2.syllables),
        "syllables_pinyin": [s.text for s in ir2.syllables],
        "stream_json": art2["json"], "frames_bin": art2["bin"],
        "wav": wav2, "duration_s": round(len(render) / SR, 2),
        "s4_gates": s4["gates"], "rtf": s4["rtf"],
        "f0_probe": {"t": "0.05-0.35 s (note midi 60 = 261.63 Hz)",
                     "hz": round(f0_2, 2) if f0_2 else None}})
    print(f"[demo2] MIDI+lyrics -> {wav2} ({s4['rtf']:.2f} RTF, "
          f"f0@probe {f0_2 and round(f0_2, 1)} Hz)")

    # ── demo 3: programmatic Score IR (melisma + breath + glide) ─────────
    notes = [
        si.Note(60.0, 0.10, 0.60, 0.8),    # C4, onset "la"
        si.Note(64.0, 0.60, 1.10, 0.6),    # E4 (35 ms raised-cosine glide)
        si.Note(None, 1.10, 1.35),         # 250 ms breath
        si.Note(69.0, 1.35, 1.85, 0.5),    # A4 slur head ("a")
        si.Note(72.0, 1.85, 2.30, 0.5),    # C5 slurred (no re-onset)
    ]
    syl = [
        si.Syllable("la", "l", "a", 0.10, 0.60),
        si.Syllable("zhe", "zh", "e", 0.60, 1.10),
        si.Syllable("AP", "AP", "AP", 1.10, 1.35),
        si.Syllable("a", "", "a", 1.35, 2.30),   # spans both slurred notes
    ]
    ir3 = si.ScoreIR(notes=notes, syllables=syl,
                     phrases=[(0.10, 1.10), (1.35, 2.30)], name="demo3")
    art3 = si.interpret(ir3, out_dir=OUT)
    s4 = render_frames(art3["bin"], "d3")
    render = np.fromfile(os.path.join(CPP, "stream_render.bin"),
                         dtype=np.float64)
    wav3 = os.path.join(OUT, "demo3_ir_programmatic.wav")
    write_wav(wav3, render)
    f0_3a = f0_at(render, 0.20, 0.55)          # C4
    f0_3c = f0_at(render, 1.95, 2.25)          # C5 (slurred, no re-onset)
    demos.append({
        "input_format": "programmatic Score IR (melisma + breath + glide)",
        "source": "synthetic (score_render_demos.py demo 3)",
        "ir_notes": len(ir3.notes), "ir_syllables": len(ir3.syllables),
        "stream_json": art3["json"], "frames_bin": art3["bin"],
        "wav": wav3, "duration_s": round(len(render) / SR, 2),
        "s4_gates": s4["gates"], "rtf": s4["rtf"],
        "f0_probe": {"C4_0.20-0.55s": round(f0_3a, 2) if f0_3a else None,
                     "C5_slurred_1.95-2.25s":
                         round(f0_3c, 2) if f0_3c else None}})
    print(f"[demo3] programmatic IR -> {wav3} ({s4['rtf']:.2f} RTF, "
          f"C4 {f0_3a and round(f0_3a, 1)} Hz, "
          f"C5 {f0_3c and round(f0_3c, 1)} Hz)")

    out = {"suite": "ENG-CTRL-05 audio demos — one per accepted input format",
           "date": __import__("time").strftime("%Y-%m-%d %H:%M:%S"),
           "demos": demos,
           "notes": "renders are the ENGINE output with the 30-step smoke "
                    "flow checkpoint (robotic timbre expected — quality "
                    "gates unlock with full M6 training); WAV = 16 kHz mono "
                    "16-bit PCM, peak-normalized 0.9"}
    with open(os.path.join(BASE, "score_demos_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[demos] all three rendered -> audio_demos/ + score_demos_out.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
