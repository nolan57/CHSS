
# -*- coding: utf-8 -*-
"""analyze_pressed_axis_audibility: why did six clips with a 20 dB spectral
difference receive identical defect ratings?

The listener's own report ("real voice = 100 everywhere; the synthetic arms have
the same defects; what differed was pitch and loudness") is treated here as the
primary datum and tested against the audio, not against the rating sheet.

Measures, all instrument-registered in the output:
  * octave-band energy share on ONE common frame set, sample-aligned
  * difference signal vs arm A and the lag that minimises it
  * estimated band level in dB SPL at the declared playback level
  * 2-8 kHz envelope burstiness (a click detector, arm A vs the real reference)
  * local (100 ms) F0 and level deltas vs A -- the axes the listener reported

Run:  python -X utf8 analyze_pressed_axis_audibility.py
Out:  pressed_axis_audibility_out.json
"""
import os, json, hashlib, datetime
import numpy as np
import soundfile as sf
import parselmouth

SESSION = os.path.join("listening_sessions", "pressed_axis_p1")
OUT = "pressed_axis_audibility_out.json"
ARMS = ["A", "E", "D", "B", "C"]
LABEL = {"A": "legacy", "E": "tefix", "D": "legacy_tail", "B": "tefix_tail",
         "C": "reference_real"}

def sha16(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]

def load(c):
    y, sr = sf.read(os.path.join(SESSION, c + ".wav"), dtype="float64")
    if y.ndim > 1:
        y = y.mean(axis=1)
    return y, sr

def best_lag(ref, x, max_lag=2000):
    L = min(len(ref), len(x))
    best = (0, float("inf"))
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            a = x[lag:L]; b = ref[:L - lag]
        else:
            a = x[:L + lag]; b = ref[-lag:L]
        e = float(np.mean((a - b) ** 2))
        if e < best[1]:
            best = (lag, e)
    return best[0]

def shift(x, lag, n):
    if lag >= 0:
        y = np.zeros(n); m = min(n, len(x) - lag); y[:m] = x[lag:lag + m]
    else:
        y = np.zeros(n); m = min(n, len(x) + lag); y[-lag:-lag + m] = x[:m]
    return y

def band_share(y, sr, n=2048, hop=512, keep=None):
    win = np.hanning(n)
    nf = (len(y) - n) // hop + 1
    idx = range(nf) if keep is None else np.where(keep)[0]
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    acc = np.zeros(len(freqs))
    for i in idx:
        acc += np.abs(np.fft.rfft(y[i * hop:i * hop + n] * win)) ** 2
    return freqs, acc / acc.sum()

def hf_burstiness(y, sr, lo=2000.0, hi=8000.0, frame=0.010):
    spec = np.fft.rfft(y)
    f = np.fft.rfftfreq(len(y), 1.0 / sr)
    spec[(f < lo) | (f > hi)] = 0
    b = np.fft.irfft(spec, len(y))
    fl = int(frame * sr)
    nf = len(b) // fl
    env = np.sqrt((b[:nf * fl].reshape(nf, fl) ** 2).mean(axis=1))
    env = env[env > 1e-9]
    if not len(env):
        return None
    db = 20 * np.log10(env / np.median(env) + 1e-15)
    return {"crest_p99_minus_median_db": round(float(np.percentile(db, 99)), 2),
            "frac_above_median_plus_20db": round(float((db > 20).mean()), 4)}

def f0_track(y, sr):
    snd = parselmouth.Sound(y, sampling_frequency=sr)
    p = snd.to_pitch_ac(time_step=0.01, pitch_floor=75.0, pitch_ceiling=600.0)
    f0 = p.selected_array["frequency"]
    return np.where(f0 > 0, f0, np.nan), 0.01

def main():
    wav, sr = {}, {}
    for c in ARMS:
        wav[c], sr[c] = load(c)
    n = min(len(wav[c]) for c in ARMS)
    for c in ARMS:
        wav[c] = wav[c][:n]

    res = {"schema_version": 1,
           "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "session": "pressed_axis_p1",
           "instrument": {
               "band_share": "10*log10(band power / total power), Hann 2048 @ 512 hop, one common frame set (top 60% energy frames of arm A)",
               "difference": "RMS of (arm - A) relative to RMS of A; lag is the integer sample shift minimising the difference",
               "band_spl_estimate": "declared overall SPL + band share dB (sum of shares = 1 by construction)",
               "burstiness": "2-8 kHz bandpassed signal, 10 ms RMS envelope, p99 - median in dB",
               "local": "100 ms windows, F0 in semitones and broadband level in dB, vs arm A on the same window",
               "f0": "Praat autocorrelation, 0.01 s step, floor 75 Hz, ceiling 600 Hz"},
           "wav_sha16": {c: sha16(os.path.join(SESSION, c + ".wav")) for c in ARMS}}

    # ---- difference vs A ----
    for c in ARMS:
        if c == "A":
            continue
        lag = best_lag(wav["A"], wav[c])
        al = shift(wav[c], lag, n)
        rel = 20 * np.log10(np.sqrt(np.mean((al - wav["A"]) ** 2)) + 1e-12) \
            - 20 * np.log10(np.sqrt(np.mean(wav["A"] ** 2)) + 1e-12)
        res.setdefault("difference_vs_A", {})[c] = {"lag_samples": int(lag),
                                                    "diff_rms_rel_A_db": round(float(rel), 2)}
        wav[c + "_aligned"] = al

    # ---- band shares on a common frame set ----
    nfft, hop = 2048, 512
    nf = (n - nfft) // hop + 1
    win = np.hanning(nfft)
    fr = np.stack([wav["A"][i * hop:i * hop + nfft] for i in range(nf)])
    rms = np.sqrt((fr ** 2).mean(axis=1))
    keep = rms > np.percentile(rms, 40)

    edges = [0, 125, 250, 500, 1000, 2000, 4000, 8000, 16000, 22050]
    table = {}
    for c in ARMS:
        y = wav["A"] if c == "A" else wav[c + "_aligned"]
        freqs, share = band_share(y, sr[c], nfft, hop, keep)
        row = {}
        for a, b in zip(edges[:-1], edges[1:]):
            m = (freqs >= a) & (freqs < b)
            row["%d-%d" % (a, b)] = round(float(10 * np.log10(share[m].sum() + 1e-15)), 2)
        row["lts_centroid_hz"] = round(float((freqs * share).sum()), 1)
        table[c] = row
    res["band_share_db"] = {"frame_set": int(keep.sum()), "bands": ["%d-%d" % (a, b) for a, b in zip(edges[:-1], edges[1:])], "arms": table}
    res["band_delta_vs_A_db"] = {
        c: {k: round(table[c][k] - table["A"][k], 2) for k in table["A"]}
        for c in ARMS if c != "A"}

    # ---- audibility at the declared playback level ----
    resp = json.load(open(os.path.join(SESSION, "response.json"), encoding="utf-8"))
    spl = float(resp.get("approx_spl_db") or 40.0)
    res["playback"] = {"approx_spl_db": spl,
                       "headphone_model": resp.get("headphone_model"),
                       "band_spl_estimate": {c: {k: round(spl + v, 1) for k, v in table[c].items() if k.startswith(("500", "1000", "2000", "4000", "8000"))} for c in ARMS}}

    # ---- HF burstiness (click detector) ----
    res["hf_burstiness_2_8k"] = {c: hf_burstiness(wav[c], sr[c]) for c in ARMS}

    # ---- local F0 and level deltas vs A (the axes the listener reported) ----
    local = {}
    for c in ARMS:
        if c == "A":
            continue
        y = wav[c + "_aligned"]
        f0a, step = f0_track(wav["A"], sr["A"])
        f0b, _ = f0_track(y, sr[c])
        m = min(len(f0a), len(f0b))
        f0a, f0b = f0a[:m], f0b[:m]
        both = np.isfinite(f0a) & np.isfinite(f0b)
        st = 12 * np.log2(f0b[both] / f0a[both]) if both.sum() else np.array([0.0])
        fl = int(0.100 * sr["A"])
        nw = n // fl
        la = np.array([20 * np.log10(np.sqrt(np.mean(wav["A"][i * fl:(i + 1) * fl] ** 2)) + 1e-12) for i in range(nw)])
        lb = np.array([20 * np.log10(np.sqrt(np.mean(y[i * fl:(i + 1) * fl] ** 2)) + 1e-12) for i in range(nw)])
        dl = lb - la
        local[c] = {
            "f0_co_voiced_frames": int(both.sum()),
            "f0_delta_st_median": round(float(np.median(st)), 4),
            "f0_delta_st_p95_abs": round(float(np.percentile(np.abs(st), 95)), 3),
            "f0_delta_st_max_abs": round(float(np.abs(st).max()), 3),
            "level_delta_db_median": round(float(np.median(dl)), 3),
            "level_delta_db_p95_abs": round(float(np.percentile(np.abs(dl), 95)), 3),
            "level_delta_db_max_abs": round(float(np.abs(dl).max()), 3),
        }
    res["local_deltas_vs_A"] = local

    json.dump(res, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", OUT)
    print("playback SPL %.0f dB" % spl)
    print("%-9s" % "band" + "".join("%8s" % c for c in ARMS))
    for k in table["A"]:
        print("%-9s" % k + "".join("%8.1f" % table[c][k] for c in ARMS))
    print()
    for c in ARMS:
        if c == "A":
            continue
        print("%s vs A: diff %+6.2f dB, lag %d, F0 med %+.3f st p95 %.2f, level p95 %.2f dB"
              % (c, res["difference_vs_A"][c]["diff_rms_rel_A_db"], res["difference_vs_A"][c]["lag_samples"],
                 local[c]["f0_delta_st_median"], local[c]["f0_delta_st_p95_abs"], local[c]["level_delta_db_p95_abs"]))
    print()
    print("HF burstiness:", json.dumps(res["hf_burstiness_2_8k"], ensure_ascii=False))

if __name__ == "__main__":
    main()
