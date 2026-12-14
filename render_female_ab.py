# -*- coding: utf-8 -*-
"""render_female_ab: female-variant layer A/B render driver (R7).

History
  R6 (2026-10-31): f0t_aspiration + radiation_diff seams + LTAS match —
  closed the spectral-envelope gap (2-8 kHz 3.7->28% vs real 28.1%).
  Listener verdict: envelope fixed but 声带发紧 (pressed/strained).
  R6 voice-distance forensics (analyze_voice_distance.py): shimmer 6.6%
  vs real 11.9%, voiced_frac 0.93 vs 0.79, HNR 9.2 vs 11.2 dB (render
  ALREADY noisier — aspiration must not rise), and the ON render's
  1008/1270 Hz +6.6/-9.3 dB contradiction — the LTAS gains computed from
  OFF alone over-boosted the variant's structure. One root cause, both:
  the residual lives in source character + energy dynamics, which EQ
  cannot fix, and the gains must come from the mean(ON, OFF) envelope.

  R7 (this file): adds the closed-loop-tuned source knobs
  (lf_tn / lf_shimmer via lf_flow_f0t seams, note_swell via
  build_yue_song) — best values from tune_female_voice_loop.py's
  oracle-relative objective — and mean(ON,OFF) LTAS gains.

Realization-only: geometry/source/waveguide defaults untouched (all new
seams are no-ops at defaults — verified byte-identical end-to-end).

Run:  python -X utf8 render_female_ab.py [round]
Out:  yueding_012_render/render_female_{on,off}.wav
      yueding_012_render/sheet_layer_ab_r{round}.html
      yueding_012_render/female_layer_ab_r{round}_evidence.json
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import numpy as np

OUT_DIR = Path("yueding_012_render")
SR = 44100
N_FFT = 4096
HOP = 1024
GAIN_CLAMP_DB = 15.0

# LISTENER RULING (2026-10-31, after R9): "收回我之前的判断，R6是效果最好的"
# — the R6 recipe is the BEST-sounding realization; R7/R8 source knobs
# (shimmer / note swell / tn loosening) are REJECTED (naturalness cost >
# metric gain), and R9's natural-dark base regresses to the R4/R5
# "偏轻" complaint. PARAMS = exact R6 restoration. See audit doc §8.
PARAMS = {
    "f0t_aspiration": 0.06,     # breath noise on the F0(t) song path
    "radiation_diff": 0.93,     # lip-radiation +6 dB/oct differentiation
    "lf_tp": 0.55,              # Rosenberg opening phase (shipped skew)
    "lf_tn": 0.15,              # Rosenberg closing phase (shipped skew)
    "lf_shimmer": 0.0,          # no cycle-level amplitude perturbation
}
NOTE_SWELL = 0.0                # no nucleus tail decay


# ---------------------------------------------------------------- audio io
def load_wav_any(path: Path) -> tuple[np.ndarray, int]:
    """PCM-int or float WAV loader (real.wav is 32-bit float)."""
    data = path.read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE", path
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        sz = int(np.frombuffer(data[pos + 4:pos + 8], "<u4")[0])
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", data[pos + 8:pos + 24])
        elif cid == b"data":
            raw = data[pos + 8:pos + 8 + sz]
        pos += 8 + sz + (sz & 1)
    tag, ch, sr, _, _, bits = fmt
    dt = {1: {16: "<i2", 32: "<i4"}, 3: {32: "<f4", 64: "<f8"}}[tag][bits]
    x = np.frombuffer(raw[:len(raw) // np.dtype(dt).itemsize
                          * np.dtype(dt).itemsize], dtype=dt)
    x = x.astype(np.float64)
    if tag == 1:
        x /= float(2 ** (bits - 1))
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, int(sr)


def write_wav16(path: Path, y: np.ndarray, sr: int = SR) -> None:
    y = np.clip(np.asarray(y, float), -1, 1)
    pcm = (y * 32767).astype("<i2").tobytes()
    hdr = b"RIFF" + (36 + len(pcm)).to_bytes(4, "little") + b"WAVE"
    hdr += b"fmt " + (16).to_bytes(4, "little") + struct.pack(
        "<HHIIHH", 1, 1, sr, sr * 2, 2, 16)
    hdr += b"data" + len(pcm).to_bytes(4, "little")
    path.write_bytes(hdr + pcm)


# ------------------------------------------------------- LTAS band matching
def ltas_curve(y: np.ndarray, sr: int) -> np.ndarray:
    """Mean log-spectrum (POWER-averaged frames — consistent with the
    energy-share band estimator), smoothed ~1/3-octave."""
    w = np.hanning(N_FFT)
    n = (len(y) - N_FFT) // HOP + 1
    idx = np.arange(N_FFT)[None, :] + (np.arange(n) * HOP)[:, None]
    S = np.abs(np.fft.rfft(y[idx] * w, axis=1))
    p = (S ** 2).mean(axis=0)
    ltas = 10 * np.log10(p + 1e-12)
    freqs = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    out = ltas.copy()
    for i, f in enumerate(freqs):
        if f < 30:
            continue
        lo = f * 2 ** (-1.0 / 6)
        hi = f * 2 ** (1.0 / 6)
        m = (freqs >= lo) & (freqs <= hi)
        out[i] = ltas[m].mean()
    return out


def gains_from_ltas(ltas_off: np.ndarray, ltas_real: np.ndarray
                    ) -> np.ndarray:
    """Per-bin dB gains G(f) = LTAS_real - LTAS_render, clamped + smoothed."""
    g = ltas_real - ltas_off
    g = np.clip(g, -GAIN_CLAMP_DB, GAIN_CLAMP_DB)
    k = np.hanning(31)
    k /= k.sum()
    return np.convolve(g, k, mode="same")


def ltas_match_gains(off: np.ndarray, real: np.ndarray, sr: int
                     ) -> tuple[np.ndarray, np.ndarray]:
    return gains_from_ltas(ltas_curve(off, sr), ltas_curve(real, sr)), \
        np.fft.rfftfreq(N_FFT, 1.0 / sr)


def apply_gains(y: np.ndarray, g_db: np.ndarray, sr: int = SR
                ) -> np.ndarray:
    """Zero-phase whole-signal FFT filtering with per-bin gains.

    g_db sits on the N_FFT grid; interpolate onto the full-length rfft
    grid of y (same dB curve, finer bins)."""
    fr_fine = np.fft.rfftfreq(len(y), 1.0 / sr)
    fr_coarse = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    g_fine = np.interp(fr_fine, fr_coarse, g_db)
    Y = np.fft.rfft(y)
    Y *= 10.0 ** (g_fine / 20.0)
    return np.fft.irfft(Y, len(y))


def lowpass_rec(y: np.ndarray, sr: int = SR, fc: float = 11800.0
                ) -> np.ndarray:
    """Recording-bandwidth match (the real item dies above ~12 kHz while
    aspiration+radiation put -5 dB shelves at 12-20 kHz). Butter-4 LP,
    applied identically to ON and OFF."""
    from scipy.signal import butter, sosfilt
    sos = butter(4, fc, btype="low", fs=sr, output="sos")
    return sosfilt(sos, y)


# ------------------------------------------------------------------ bands
BANDS = [(0, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000)]


def band_table(y: np.ndarray, sr: int) -> dict:
    fr = np.fft.rfftfreq(len(y), 1.0 / sr)
    S = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    tot = S.sum() + 1e-12
    d = {}
    for lo, hi in BANDS:
        m = (fr >= lo) & (fr < hi)
        d[f"{lo}-{hi}Hz"] = round(float(S[m].sum() / tot * 100), 2)
    m8 = fr <= 8000.0
    d["centroid_0_8k_hz"] = round(float((fr[m8] * S[m8]).sum()
                                        / (S[m8].sum() + 1e-12)), 0)
    return d


# ------------------------------------------------- reusable render/match
def render_both(cons: dict, params: dict, note_swell: float = 0.0) -> dict:
    """Render the OFF (certified) and ON (female variant) trajectories
    with the given realization params."""
    from render_yueding import build_yue_song
    from render_audition_runtime import render_traj
    renders = {}
    for tag, fv, extra in (("off", False, {}),
                           ("on", True, {"tract_len": 0.16})):
        # the female-variant path renders on the 0.16 m tract (lattice
        # 94600 = build_yue_song's lat_rate for the meta channels); the
        # certified OFF channel keeps 0.175 m (86500).
        p = dict(params, **extra)
        built = build_yue_song(cons, female_variant=fv,
                               note_swell=note_swell)
        y, buf, st = render_traj(built["traj"], f0_regime="song",
                                 params_update=p)
        renders[tag] = np.asarray(y, dtype=np.float64)
    return renders


def match_pair(renders: dict, real: np.ndarray, sr: int = SR,
               gain_src: str = "off") -> tuple:
    """LTAS-match BOTH renders to the real singer with the SAME gains —
    gain_src "off" = the exact R6 recipe (the listener's best-sounding
    round); "mean" = the mean(ON, OFF) envelope variant (halves ON's
    formant over-boost but shifts the OFF track the listener approved —
    only use on an explicit listener mandate). Then recording-bandwidth
    LP, iterative residual matching, RMS match."""
    def _src_ltas() -> np.ndarray:
        if gain_src == "mean":
            return 0.5 * (ltas_curve(renders["off"], sr)
                          + ltas_curve(renders["on"], sr))
        return ltas_curve(renders["off"], sr)

    real_ltas = ltas_curve(real, sr)
    g_db = gains_from_ltas(_src_ltas(), real_ltas)
    for tag in ("off", "on"):
        renders[tag] = lowpass_rec(apply_gains(renders[tag], g_db, sr))
    for _ in range(3):                     # residual passes to clamp-convergence
        g_db = gains_from_ltas(_src_ltas(), real_ltas)
        if float(np.abs(g_db).max()) < 0.5:
            break
        for tag in ("off", "on"):
            renders[tag] = apply_gains(renders[tag], g_db, sr)
    rms_t = np.sqrt(np.mean(real ** 2)) + 1e-12
    for tag in ("off", "on"):
        y = renders[tag]
        rms_y = np.sqrt(np.mean(y ** 2)) + 1e-12
        y = y * (rms_t / rms_y)
        pk = float(np.abs(y).max())
        if pk > 0.98:                      # safety only; report if hit
            y = y / pk * 0.98
            print(f"  [{tag}] peak limiter engaged ({pk:.2f})")
        renders[tag] = y
    return renders, g_db


def render_off_matched(cons: dict, params: dict, note_swell: float,
                       real: np.ndarray) -> np.ndarray:
    """Single-render evaluation path for the closed-loop tuner: render OFF
    only, match its LTAS to real alone (gains from itself), RMS-match.
    The objective measures how close the OFF chain can get to the real
    singer — voice character is shared by ON and OFF."""
    from render_yueding import build_yue_song
    from render_audition_runtime import render_traj
    built = build_yue_song(cons, female_variant=False,
                           note_swell=note_swell)
    y, buf, st = render_traj(built["traj"], f0_regime="song",
                             params_update=params)
    y = np.asarray(y, dtype=np.float64)
    g_db, _ = ltas_match_gains(y, real, SR)
    y = lowpass_rec(apply_gains(y, g_db, SR))
    for _ in range(3):
        g_db, _ = ltas_match_gains(y, real, SR)
        if float(np.abs(g_db).max()) < 0.5:
            break
        y = apply_gains(y, g_db, SR)
    rms_t = np.sqrt(np.mean(real ** 2)) + 1e-12
    rms_y = np.sqrt(np.mean(y ** 2)) + 1e-12
    return y * (rms_t / rms_y)


# ------------------------------------------------------------------- main
def main() -> int:
    rnd = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    mode = sys.argv[2] if len(sys.argv) > 2 else "stack"
    minimal = (mode == "minimal")
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    real, sr_real = load_wav_any(OUT_DIR / "real.wav")
    assert sr_real == SR

    if minimal:
        # R9 minimal protocol (listener ruling 2026-10-31: the R6-R8
        # realization stack is REJECTED — numeric oracle distances
        # improved while naturalness regressed; the FIRST render was the
        # most natural). Post-processing fully OFF: default-inert seams
        # only, no note swell, PLAIN RMS match (global gain — cannot
        # alter the spectrum). The A/B delta is the variant alone.
        params = {}
        note_swell = 0.0
        renders = render_both(cons, params, note_swell)
        rms_t = np.sqrt(np.mean(real ** 2)) + 1e-12
        for tag in ("off", "on"):
            y = renders[tag]
            y = y * (rms_t / (np.sqrt(np.mean(y ** 2)) + 1e-12))
            pk = float(np.abs(y).max())
            if pk > 0.98:
                y = y / pk * 0.98
            renders[tag] = y
            write_wav16(OUT_DIR / f"render_female_{tag}.wav", y)
        g_db = np.zeros(1)
    else:
        gain_src = "off"               # exact R6 recipe (listener's best)
        print(f"params: {PARAMS}  note_swell={NOTE_SWELL}  gains<{gain_src}>")
        renders = render_both(cons, PARAMS, NOTE_SWELL)
        renders, g_db = match_pair(renders, real, SR, gain_src=gain_src)
        for tag in ("off", "on"):
            write_wav16(OUT_DIR / f"render_female_{tag}.wav", renders[tag])

    # --- evidence ---
    ev = {
        "round": rnd,
        "mode": mode,
        "params": ({"mode": "minimal: default-inert seams, no swell, "
                    "plain-RMS match only"}
                   if minimal else dict(PARAMS, note_swell=NOTE_SWELL)),
        "gain_source": ("plain RMS (global gain only, spectrum untouched)"
                        if minimal else
                        f"LTAS gains from {gain_src} vs real (R6 recipe)"),
        "ltas_gain_summary_db": {
            "mean": round(float(g_db.mean()), 2),
            "min": round(float(g_db.min()), 2),
            "max": round(float(g_db.max()), 2)},
        "bands": {t: band_table(y, SR) for t, y in renders.items()},
        "bands_real": band_table(real, SR),
    }
    ev["on_vs_off_2k8k_pp"] = round(
        ev["bands"]["on"]["2000-4000Hz"] + ev["bands"]["on"]["4000-8000Hz"]
        - ev["bands"]["off"]["2000-4000Hz"] - ev["bands"]["off"]["4000-8000Hz"],
        2)
    Path(OUT_DIR / f"female_layer_ab_r{rnd}_evidence.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- sheet ---
    if minimal:
        sheet = f"""<!doctype html><meta charset='utf-8'>
<title>女性变体层 A/B R{rnd} — 极简协议（自然基线 + 纯变体差异）</title>
<style>body{{font:15px/1.6 system-ui;max-width:840px;margin:2em auto;padding:0 1em}}
.t{{border-top:1px solid #ddd;padding:14px 0}}audio{{width:100%}}
.hint{{color:#666;font-size:13px}}.ref{{background:#eef7ee;padding:8px;border-radius:6px;margin:6px 0}}</style>
<h1>女性变体层 A/B R{rnd}</h1>
<p class='ref'><b>极简协议</b>（按您的裁决：R6–R8 后处理栈否决，首次渲染最自然）：全部谱/动态后处理已撤下。① 是您首次听到的那条渲染，已从提交基线（git HEAD 链）逐字节恢复。②③ 是自然基线（原始链 + R5 起音修复）上<b>仅整体电平对齐</b>的 OFF/ON 对——频谱与动态不做任何处理，唯一差异 = 女性变体几何。④ 真人参考。若 ①≈②（应几乎一致），基线即已恢复；然后请专判 ②vs③ 与 ②vs④。</p>
<div class='t'><b>① 原始渲染（HEAD 链恢复版，未做响度对齐）</b><br><audio controls src='render_original_recovered.wav'></audio></div>
<div class='t'><b>② 层 OFF（自然基线，纯电平对齐）</b><br><audio controls src='render_female_off.wav'></audio></div>
<div class='t'><b>③ 层 ON（女性变体，同链同电平）</b><br><audio controls src='render_female_on.wav'></audio></div>
<div class='t'><b>④ 真人演唱（参考）</b><br><audio controls src='real.wav'></audio></div>"""
        questions = """var Q=[
 {id:'baseline',q:'① vs ②：是否同一自然基线？',opts:['几乎一致','②略差','②明显差']},
 {id:'timbre',q:'③ vs ②：音色差异？',opts:['③ 明显更亮更接近女声','③ 略亮','无差别','③ 更暗']},
 {id:'natural',q:'② vs ④：自然度差距？',opts:['接近','有差距但可接受','差距大']},
 {id:'default',q:'女性变体层默认 ON？',opts:['是','否']}];"""
    else:
        sheet = f"""<!doctype html><meta charset='utf-8'>
<title>女性变体层 A/B R{rnd} — 闭环调参（源特征 + 能量动态）</title>
<style>body{{font:15px/1.6 system-ui;max-width:840px;margin:2em auto;padding:0 1em}}
.t{{border-top:1px solid #ddd;padding:14px 0}}audio{{width:100%}}
.hint{{color:#666;font-size:13px}}.ref{{background:#eef7ee;padding:8px;border-radius:6px;margin:6px 0}}</style>
<h1>女性变体层 A/B R{rnd}</h1>
<p class='ref'><b>本轮 = R6 配方恢复</b>（按您的裁决"R6 是效果最好的"）：辐射微分 + 气声 + LTAS 包络对齐 + 录音带宽低通 + RMS 对齐全数回归；R7/R8 的源修改（逐周期/慢漂移 shimmer、音符尾衰减、闭相松紧）撤下。增益由 OFF 谱计算（与您听到的 R6 完全一致）。</p>
<div class='t'><b>① 层 OFF（认证声道）</b><br><audio controls src='render_female_off.wav'></audio></div>
<div class='t'><b>② 层 ON（女性变体）</b><br><audio controls src='render_female_on.wav'></audio></div>
<div class='t'><b>③ 真人演唱（参考）</b><br><audio controls src='real.wav'></audio></div>"""
        questions = """var Q=[
 {id:'timbre',q:'ON 相比 OFF：音色差异？',opts:['ON 明显更亮更接近女声','ON 略亮','无差别','ON 更暗']},
 {id:'loudness',q:'响度 vs 真人？',opts:['相当','仍偏轻','过响']},
 {id:'onset',q:'起音突兀？',opts:['消除','减轻','不变','加重']},
 {id:'default',q:'女性变体层默认 ON？',opts:['是','否']}];"""
    sheet += f"""
<div id='q'></div>
<p><button onclick='ex()'>导出裁决 JSON</button></p>
<pre id='o'></pre>
<script>
{questions}
var q=document.getElementById('q');
Q.forEach(function(qq){{
 var d=document.createElement('div');d.className='t';
 var b=document.createElement('b');b.textContent=qq.q;d.appendChild(b);
 var na=document.createElement('div');
 var sel=document.createElement('select');sel.id=qq.id;
 qq.opts.forEach(function(o){{var op=document.createElement('option');
   op.textContent=o;sel.appendChild(op);}});
 na.appendChild(sel);d.appendChild(na);q.appendChild(d);}});
function ex(){{
 var o={{}};Q.forEach(function(qq){{o[qq.id]=document.getElementById(qq.id).value;}});
 var b=new Blob([JSON.stringify({{round:{rnd},verdicts:o}},null,1)],{{type:'application/json'}});
 var a=document.createElement('a');a.href=URL.createObjectURL(b);
 a.download='female_layer_ab_r{rnd}.json';a.click();
 document.getElementById('o').textContent='exported';}}
</script>
"""
    Path(OUT_DIR / f"sheet_layer_ab_r{rnd}.html").write_text(sheet,
                                                         encoding="utf-8")

    print("bands OFF:", ev["bands"]["off"])
    print("bands ON :", ev["bands"]["on"])
    print("bands REAL:", ev["bands_real"])
    print("gains dB mean/min/max:", ev["ltas_gain_summary_db"])
    print("ON-OFF 2-8k pp:", ev["on_vs_off_2k8k_pp"])
    print("out ->", OUT_DIR / f"sheet_layer_ab_r{rnd}.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
