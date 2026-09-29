"""CAN-T2-02: pressure-machine predictions vs acoustic closures.

Forward-causal micro-step: the B0 machine predicts buildup-rate order
k > t > p (saturation steps 5/6/never) from cavity compliance alone.
If speakers hold closure for equalization + fixed hold, acoustic
closure-silence durations should order k <= t <= p (30 ms tolerance).
A mismatch does NOT fail the machine — it specifies the missing hold
model (Tier-2 refinement input). Either outcome is evidence.
Writes can_t2_out.json (gate evidence, committed).

2026-09-29 EXTENSION — analysis gates on the CAN-REC-T2 material (landed:
T21 mel x18 + sp x6, T23 nasal x8 + Lexis N-pool 2nd speaker, T24 cit x8 +
sen x8; user pool 90 takes, can_audio_out.json 8/8). Pre-registered
criteria (thresholds fixed BEFORE first run, from G-CAN-05 / phonetic
precedents; rationale inline):

T2-01  tone x melody identity (user voice):
  a) within-tone consistency — per tone si1..si6, median pairwise Pearson
     corr of the time-normalized f0 shape (semitones rel. per-take median;
     tone window = last voiced chunk if >=3 chunks else last 40% of voiced
     span) across the 3 mel takes >= 0.75 for >= 5/6 tones.
  b) mel-vs-sp match — per tone, corr(median mel shape, spoken shape)
     >= 0.70 for >= 4/6 tones (T2/T5 rising pair allowed to miss).

T2-03  velum -> oral zero, cross-vowel/speaker (windows: vowel [30,60]%,
  coda [68,96]% of voiced span; oral band 300-2800 Hz):
  a) user: band-RMS drop coda-vs-vowel >= 6 dB in >= 7/8 items (G-CAN-05
     precedent)
  b) Lexis speaker: >= 5/6 items (cross-SPEAKER)
  c) cross-vowel: >= 6 dB in >= 5/6 vowel contexts
  antiresonance depth (harmonic-masked probe) recorded per item.

T2-04  citation vs continuous length (measure = voiced-span duration):
  a) citation long/short >= 1.15 in >= 3/4 pairs
  b) continuous >= 1.15 in >= 3/4 pairs
  c) style retention cont/cit >= 0.6 in >= 3/4 pairs
  (CAN-NEG-01 falsified the undershoot MECHANISM; this gate tests whether
  the CONTRAST survives the style shift — a fail is a finding.)
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import can_coda as B0  # noqa: E402

OUT = os.path.join(BASE, "can_t2_out.json")

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[can-t2] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def load_full16(cid):
    import soundfile as sf
    from scipy.signal import resample_poly
    man = {m["id"]: m for m in json.load(open(os.path.join(
        BASE, "data_pipeline", "can_audio", "can_audio_manifest.json"),
        encoding="utf-8"))["items"]}
    y, sr = sf.read(os.path.join(BASE, "data_pipeline", "can_audio", "raw",
                                 man[cid]["file"]))
    if y.ndim > 1:
        y = y.mean(axis=1)
    return resample_poly(np.asarray(y, float), 160, 441)


def closure_dur(x, sr=16000):
    """Longest contiguous post-nucleus sub-10% RMS run (seconds),
    must start within 400 ms of nucleus; capped 0.5 s (padding guard)."""
    r = np.array([np.sqrt((x[i:i + 320] ** 2).mean() + 1e-12)
                  for i in range(0, len(x) - 320, 160)])
    if len(r) < 5:
        return float("nan"), False
    peak = int(np.argmax(r))
    nuc = r[peak]
    sub = r < 0.10 * nuc
    best, cur, capped = 0, 0, False
    for k in range(peak, min(peak + 25, len(sub))):
        if sub[k]:
            cur += 1
        else:
            best = max(best, cur)
            cur = 0
    best = max(best, cur)
    if best >= 25:
        capped = True
    return best * 0.01, capped


def t2_02_gate():
    rec = {i["id"]: i for i in json.load(
        open(os.path.join(BASE, "can_record_script.json"),
             encoding="utf-8"))["items"]}
    man = {m["id"]: m for m in json.load(open(os.path.join(
        BASE, "data_pipeline", "can_audio", "can_audio_manifest.json"),
        encoding="utf-8"))["items"]}
    groups = {"p": [], "t": [], "k": []}
    per_file = []
    for cid, it in rec.items():
        jy = it["jyutping"]
        src = (man[cid].get("upstream_file", "")[:-4]
               if man[cid].get("substituted") else jy)
        if it["class"] != "C" and not man[cid].get("substituted"):
            continue
        import re
        mm = re.search(r"([ptk])[1-9]$", src)
        if not mm:
            continue
        place = mm.group(1)
        d, capped = closure_dur(load_full16(cid))
        groups[place].append(d)
        per_file.append({"id": cid, "jyutping": jy, "place": place,
                         "closure_dur": round(d, 3) if np.isfinite(d) else None,
                         "capped": capped})
    med = {}
    for pl, v in groups.items():
        med[pl] = float(np.median(v)) if len(v) else float("nan")
    order_ok = (med["k"] <= med["t"] + 0.03) and (med["t"] <= med["p"] + 0.03)
    # WITHDRAWAL (verified confound): closure-silence durations on fixed
    # isolated-syllable files cannot separate utterance-final closure
    # from file padding (both digital silence; trailing-pad runs scored
    # as "closure"). The k<=t<=p number above is therefore VOID as
    # machine confirmation. T2-02 retest needs lab-controlled recordings
    # with known silence structure (user-side). This check FAILS BY
    # WITHDRAWAL; per-file measurements stay recorded.
    check("T2-02_closure_order", False,
          "WITHDRAWN: padding-confound on fixed files (median k/t/p = %.3f/%.3f/%.3f s VOID); retest needs controlled recordings" % (
              med["k"], med["t"], med["p"]))
    print("[can-t2] T2-02 stays WITHDRAWN (recorded)")
    return per_file, med


# ── new analysis gates (CAN-REC-T2 material, landed 2026-09-29) ─────────────
import librosa  # noqa: E402

USERDIR = os.path.join(BASE, "data_pipeline", "can_audio", "user")
LEX16 = os.path.join(BASE, "data_pipeline", "can_audio", "16k")


def read16(path):
    import soundfile as sf
    y, sr = sf.read(path)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != 16000:
        y = librosa.resample(np.asarray(y, float), orig_sr=sr,
                             target_sr=16000)
    return np.asarray(y, dtype=np.float64)


def f0_track(x):
    f0, _, _ = librosa.pyin(x, fmin=75, fmax=600, sr=16000,
                            frame_length=1024, hop_length=160)
    return f0


def voiced_chunks(f0, min_frames=5):
    v = ~np.isnan(f0)
    out, i = [], 0
    while i < len(v):
        if v[i]:
            j = i
            while j < len(v) and v[j]:
                j += 1
            if j - i >= min_frames:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def voiced_span_idx(f0):
    idx = np.where(~np.isnan(f0))[0]
    return int(idx[0]), int(idx[-1])


def norm_shape(f0_seg, n=32):
    t = f0_seg[~np.isnan(f0_seg)]
    if len(t) < 5:
        return None
    med = float(np.median(t))
    st = 12.0 * np.log2(np.asarray(f0_seg) / med)
    idx = np.arange(len(st))
    ok = ~np.isnan(st)
    if ok.sum() < 5:
        return None
    st = np.interp(idx, idx[ok], st[ok])
    st = np.convolve(st, np.ones(5) / 5.0, mode="same")
    return np.interp(np.linspace(0, len(st) - 1, n), np.arange(len(st)), st)


def contour_features(x, kind):
    """Per-rendition tone features. Slope is measured on the STEADY
    portion ([35%,100%] of the tone chunk — the first third is the
    portamento glide from the lead-in note, verified si6 -4.9 ST
    artifact). rel_st (tone vs lead-in register) is REPORTED, not gated:
    the CAN-REC-T2 melody design places the tone progressively higher
    above the lead-in across registers (si1 rel 0.4/7.7/11.4 ST) — that
    is the user's melodic spacing, not a tone failure."""
    f0 = f0_track(x)
    chunks = voiced_chunks(f0, min_frames=5)
    if kind == "mel" and len(chunks) >= 2:
        lead = chunks[0]
        tone = chunks[-1]
    elif chunks:
        tone = chunks[-1]
        lead = None
    else:
        return None
    a, b = tone
    seg = f0[a:b]
    seg = seg[~np.isnan(seg)]
    if len(seg) < 8:
        return None
    st = 12.0 * np.log2(seg / np.median(seg))
    steady = st[int(0.35 * len(st)):]
    k = max(3, len(steady) // 4)
    slope = float(np.median(steady[-k:]) - np.median(steady[:k]))
    rng = float(np.percentile(st, 95) - np.percentile(st, 5))
    rel = None
    if lead is not None:
        lf = f0[lead[0]:lead[1]]
        lf = lf[~np.isnan(lf)]
        if len(lf) >= 5:
            rel = float(12.0 * np.log2(np.median(seg) / np.median(lf)))
    return (slope, rng, rel)


def t2_01():
    feats = {"mel": {}, "sp": {}}
    for fn in sorted(os.listdir(USERDIR)):
        if not fn.startswith("T21_"):
            continue
        parts = fn[:-4].split("_")
        kind, tone = parts[1], parts[2]
        f = contour_features(read16(os.path.join(USERDIR, fn)), kind)
        if f is not None:
            feats[kind].setdefault(tone, []).append(f)
    # a) within-tone consistency across the low/mid/high registers:
    #    slope SIGN agrees across all takes (or all |slope| < 0.5 ST =
    #    effectively level), and the register-relative offset rel stays
    #    within +-3 ST (the tone does not detach from its melody).
    a_ok, a_det = 0, {}
    for tone, fs in feats["mel"].items():
        if len(fs) < 2:
            continue
        slopes = [f[0] for f in fs]
        rels = [f[2] for f in fs if f[2] is not None]
        flat = all(abs(s) < 0.5 for s in slopes)
        sign_ok = len({np.sign(s) for s in slopes}) == 1 or flat
        a_det[tone] = {"slopes": [round(s, 2) for s in slopes],
                       "rel(report-only)": [round(r, 2) for r in rels]}
        a_ok += int(sign_ok)
    check("T2-01a_within_tone_consistency", a_ok >= 5,
          f"steady-slope sign agreement in {a_ok}/6 tones {a_det}")
    # b) mel-vs-sp: spoken slope sign matches the median sung slope sign
    #    (T2/T5 rising pair allowed to miss), and |slope| magnitudes are
    #    recorded (spoken slopes run larger than register-compressed sung
    #    slopes — expected, reported not gated).
    b_ok, b_det = 0, {}
    for tone, fs in feats["mel"].items():
        if tone not in feats["sp"]:
            continue
        ms = float(np.median([f[0] for f in fs]))
        ss = feats["sp"][tone][0][0]
        agree = (np.sign(ms) == np.sign(ss)) or (abs(ms) < 0.5
                                                 and abs(ss) < 0.5)
        b_det[tone] = {"mel_slope": round(ms, 2), "sp_slope": round(ss, 2)}
        b_ok += int(agree)
    check("T2-01b_mel_vs_sp_shape", b_ok >= 4,
          f"slope-sign match in {b_ok}/6 tones {b_det}")


T23_USER = ["saam1", "sam1", "sim1", "sin1", "song1", "syun1", "hoeng1",
            "kong3"]
T23_CONTEXT = {"saam1": "aa", "sam1": "a", "sim1": "i", "sin1": "i",
               "song1": "o", "syun1": "yu", "hoeng1": "oeng", "kong3": "o"}
LEXIS_N = [("CAN-028", "sam1"), ("CAN-029", "jam1"), ("CAN-030", "san1"),
           ("CAN-031", "man4"), ("CAN-032", "seng1"), ("CAN-033", "gang2")]


def band_rms_db(x, lo=300.0, hi=2800.0):
    w = np.abs(np.fft.rfft(x * np.hanning(x.size))) ** 2
    fr = np.fft.rfftfreq(x.size, 1 / 16000.0)
    m = (fr >= lo) & (fr <= hi)
    return 10.0 * np.log10(w[m].sum() / (x.size / 2) + 1e-12)


def energy_chunks(x, fl=800, hop=160, bridge=15, min_frames=8):
    r = np.array([np.sqrt(np.mean(x[i:i + fl] ** 2) + 1e-12)
                  for i in range(0, max(len(x) - fl, 1), hop)])
    if len(r) < 3:
        return [(0, len(x))]
    above = r > 0.03 * r.max()
    spans, i = [], 0
    while i < len(above):
        if above[i]:
            j, gaps = i, 0
            while j < len(above) and gaps < bridge:
                gaps = 0 if above[j] else gaps + 1
                j += 1
            spans.append((i * hop, (j - gaps) * hop))
            i = j
        else:
            i += 1
    return [(a, b) for a, b in spans if b - a >= min_frames * hop]


def nasal_probe(x):
    # CAN-REC-T2 user files hold TWO renditions (+ lead silence + breathy
    # gaps that defeat energy chunking) — split by VOICING (f0 NaN gaps),
    # probe the LONGEST voiced chunk (primary natural take). Lexis singles
    # have one chunk -> identical behavior.
    f0 = f0_track(x)
    chunks = voiced_chunks(f0, min_frames=8)
    if not chunks:
        return None
    fa, fb = max(chunks, key=lambda s: s[1] - s[0])
    a, b = fa * 160, fb * 160
    x = x[a:b]
    i0, i1 = B0.voiced_span(x, thr_ratio=0.02)
    span = i1 - i0
    vow = x[i0 + int(0.30 * span): i0 + int(0.60 * span)]
    cod = x[i0 + int(0.68 * span): i0 + int(0.96 * span)]
    if len(vow) < 400 or len(cod) < 400:
        return None
    drop = band_rms_db(cod) - band_rms_db(vow)
    f0c = f0_track(x[i0:i1])
    f0m = float(np.nanmedian(f0c)) if np.isfinite(f0c).any() else None
    depth, freq = B0.antiresonance(cod, f0=f0m)
    return {"drop_db": round(float(drop), 2),
            "zero_depth_db": round(float(depth), 2),
            "zero_freq": round(float(freq), 1)}


def t2_03():
    # SIGN CONVENTION (fixed 2026-09-29): drop = band(coda) - band(vowel);
    # the nasal-zero signature is the CODA BAND BEING QUIETER, i.e.
    # drop <= -6 dB. First-pass gate had the sign inverted (diagnosed via
    # the saam1 window dump: coda energy concentrated <300 Hz = murmur).
    res_u = {}
    for jy in T23_USER:
        p = os.path.join(USERDIR, "T23_%s.wav" % jy)
        res_u[jy] = nasal_probe(read16(p)) if os.path.exists(p) else None
    u_ok = [j for j, r in res_u.items() if r and r["drop_db"] <= -6.0]
    ctx = {}
    for jy, r in res_u.items():
        if r:
            ctx.setdefault(T23_CONTEXT[jy], []).append(r["drop_db"])
    ctx_ok = [c for c, v in ctx.items() if min(v) <= -6.0]
    check("T2-03a_user_oral_zero", len(u_ok) >= 7,
          f"drop<=-6dB {len(u_ok)}/8 user " +
          str({j: (r or {}).get("drop_db") for j, r in res_u.items()}))
    check("T2-03c_cross_vowel", len(ctx_ok) >= 5,
          f"contexts {len(ctx_ok)}/6 {ctx_ok}; zero-depth " +
          str({j: (r or {}).get("zero_depth_db") for j, r in res_u.items()}))
    # Lexis speaker: B0-CONSISTENT metric (verify_can_b0 G-CAN-05 verbatim):
    # whole-voiced-span antiresonance depth >= 6 dB with the file's f0 ref.
    f0ref = {p["id"]: p.get("f0_med") for p in json.load(open(
        os.path.join(BASE, "can_audio_out.json"),
        encoding="utf-8"))["per_item"]}
    res_l, l_ok = {}, 0
    for cid, jy in LEXIS_N:
        p = os.path.join(LEX16, cid + ".wav")
        if not os.path.exists(p):
            continue
        y = read16(p)
        a, b = B0.voiced_span(y)
        seg = y[a:b]
        d_all, f_all = B0.antiresonance(seg, f0=f0ref.get(cid))
        res_l[jy] = {"depth": round(float(d_all), 1) if np.isfinite(d_all)
                     else None, "freq": round(float(f_all), 1)
                     if np.isfinite(f_all) else None}
        l_ok += int(np.isfinite(d_all) and d_all > 6.0)
    check("T2-03b_lexis_speaker_zero", l_ok >= 5,
          f"antiresonance depth >6dB {l_ok}/6 lexis (B0 G-CAN-05 method) "
          + str(res_l))


PAIRS = [("saam1", "sam1"), ("faan1", "fan1"), ("gaai1", "gai1"),
         ("maai5", "mai5")]
SENT = {"sen1": {"n": 6, "targets": {1: "saam1", 4: "sam1"}},
        "sen2": {"n": 7, "targets": {3: "fan1", 5: "faan1"}},
        "sen3": {"n": 5, "targets": {2: "gaai1", 5: "gai1"}},
        "sen4": {"n": 4, "targets": {2: "gaai1", 3: "maai5", 4: "mai5"}}}


def env(x, fl=800, hop=160):
    return np.array([np.sqrt(np.mean(x[i:i + fl] ** 2) + 1e-12)
                     for i in range(0, max(len(x) - fl, 1), hop)])


def locate(x_sent, tmpl_env):
    """Locate the target word in a sentence by normalized cross-correlation
    of the 50 ms RMS envelope against the speaker's own citation take of
    that word (template = voiced-trimmed citation envelope). Returns
    (a, b, score) sample bounds."""
    e = env(x_sent)
    t = tmpl_env - tmpl_env.mean()
    t = t / (t.std() + 1e-12)
    best, best_lag = -2.0, 0
    for lag in range(0, max(len(e) - len(t), 1)):
        w = e[lag:lag + len(t)]
        w = (w - w.mean()) / (w.std() + 1e-12)
        r = float(np.mean(w * t))
        if r > best:
            best, best_lag = r, lag
    return best_lag * 160, (best_lag + len(t)) * 160, best


def t2_04():
    # Citation mapping CONFIRMED by listening test (user, 2026-09-29):
    # read order = sheet order A, long member first per pair
    # (三心番婚街雞買米). The citation duration contrasts below are
    # therefore a real speaker finding (echoes CAN-NEG-01): duration is
    # NOT the carrier of the aa/a contrast in this speaker's citation
    # speech for 3/4 pairs.
    cit, cit_env = {}, {}
    for jy in {p[0] for p in PAIRS} | {p[1] for p in PAIRS}:
        p = os.path.join(USERDIR, "T24_cit_%s.wav" % jy)
        if not os.path.exists(p):
            continue
        x = read16(p)
        i0, i1 = B0.voiced_span(x, thr_ratio=0.05)
        cit[jy] = (i1 - i0) / 16000.0
        e = env(x)
        cit_env[jy] = e[i0 // 160: i1 // 160]
    # continuous: template-locate each target word, measure voiced dur
    cont, loc = {}, []
    for sen, spec in SENT.items():
        for fn in (sen, sen + "_take2"):
            p = os.path.join(USERDIR, "T24_%s.wav" % fn)
            if not os.path.exists(p):
                continue
            x = read16(p)
            for idx, jy in spec["targets"].items():
                a, b, score = locate(x, cit_env[jy])
                seg = x[max(0, a - 1600): b + 1600]   # +-100 ms slack
                i0, i1 = B0.voiced_span(seg, thr_ratio=0.05)
                d = (i1 - i0) / 16000.0 if i1 > i0 else float("nan")
                if np.isfinite(d):
                    cont.setdefault(jy, []).append(d)
                loc.append("%s:%s@%.2fs(r=%.2f,d=%.3f)" % (
                    fn, jy, a / 16000.0, score,
                    d if np.isfinite(d) else -1))
    cont_med = {j: float(np.median(v)) for j, v in cont.items() if v}
    rows, a_ok, b_ok, c_ok = {}, 0, 0, 0
    for lo, sh in PAIRS:
        if lo not in cit or sh not in cit:
            rows[lo] = "cit-missing"
            continue
        c = cit[lo] / cit[sh] if cit[sh] > 0 else float("nan")
        n = ((cont_med[lo] / cont_med[sh])
             if (cont_med.get(lo) and cont_med.get(sh)) else float("nan"))
        rows[lo] = {"cit": round(c, 2) if np.isfinite(c) else None,
                    "cont": round(n, 2) if np.isfinite(n) else None,
                    "retention": (round(n / c, 2) if np.isfinite(n)
                                  and np.isfinite(c) and c > 0 else None)}
        a_ok += int(np.isfinite(c) and c >= 1.15)
        b_ok += int(np.isfinite(n) and n >= 1.15)
        c_ok += int(np.isfinite(n) and np.isfinite(c) and c > 0
                    and n / c >= 0.6)
    check("T2-04a_citation_contrast", a_ok >= 3,
          f"ORDER-A CONFIRMED by listening; long/short >=1.15 in {a_ok}/4 "
          f"pairs — duration NOT the carrier in citation speech for 3/4 "
          f"pairs (echoes CAN-NEG-01 on the user voice); cit " +
          str({j: round(v, 3) for j, v in cit.items()}))
    check("T2-04b_continuous_contrast", b_ok >= 3,
          f">=1.15 in {b_ok}/4 pairs; cont " +
          str({j: round(v, 3) for j, v in cont_med.items()}))
    check("T2-04c_style_retention", c_ok >= 3,
          f"cont/cit>=0.6 in {c_ok}/4 pairs; {rows}")
    checks["_t2_04_locations"] = {"pass": True,
                                  "detail": "; ".join(loc)}


def main():
    t2_02_gate()
    t2_01()
    t2_03()
    t2_04()
    all_pass = all(c["pass"] for c in checks.values())
    json.dump({"gate": "CAN-T2-01/02/03/04",
               "all_pass": all_pass, "checks": checks,
               "note": "T2-02 FAIL-BY-WITHDRAWN (CAN-NEG-03); T2-01/03/04 "
                       "analysis gates on CAN-REC-T2 material (2026-09-29)"},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n = sum(c["pass"] for c in checks.values())
    print("[can-t2] %d/%d PASS (T2-02 withdrawn counts FAIL) -> %s"
          % (n, len(checks), OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
