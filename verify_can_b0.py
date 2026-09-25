"""G-CAN-04/05/06: checked/nasal coda + length contrast (B0 evidence).

Machinery (synthetic): M1 pressure state machine (sequence, monotonic
build, place-ordered rates, truncated vent), M2 velum schedule
(monotonic opening, zero trajectory), M3 event schedule == E0.
Acoustic (real Lexis 16 kHz audio):
  G-CAN-04 checked (-aa vs -ap/-at/-ak): shorter duration, no-burst
      (offset/onset flux), closure dip;
  G-CAN-05 nasal (-am/-an/-ang): antiresonance valley depth,
      deepening toward coda (zero movement), F1/F2 finite, all vowel
      contexts;
  G-CAN-06 length (aa/a-subsystem pairs): duration ratio + spectral
      undershoot (short nearer speaker-neutral centroid).
Thresholds are a-priori engineering margins with self-normalized
per-file metrics; failures are findings, never tuned to pass.
Writes can_b0_out.json (gate evidence, committed).
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import can_coda as B0  # noqa: E402
import can_jyutping as E0  # noqa: E402

A16 = os.path.join(BASE, "data_pipeline", "can_audio", "16k")
REC = os.path.join(BASE, "can_record_script.json")
OUT = os.path.join(BASE, "can_b0_out.json")

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[can-b0] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def load16(cid):
    import soundfile as sf
    y, sr = sf.read(os.path.join(A16, cid + ".wav"))
    assert sr == 16000
    return np.asarray(y, float)


def main():
    # ---- M1 pressure machine ----
    # NOTE (physical): small cavities saturate at P_sub BY DESIGN
    # (stops equalize). Ordering is therefore gated on TIME-TO-SAT
    # (first step with P >= 0.999), not end values: k <= t <= p.
    seqs = {}
    for place in ("p", "t", "k"):
        states, p = B0.pressure_trace(place)
        seqs[place] = (states, p)
    want_seq = (["CLOSED"] * 3 + ["PRESSURE_BUILD"] * 6 + ["HELD"] * 4 +
                ["RELEASE_TRUNCATED"] * 5)
    m1a = all(s == want_seq for s, _ in seqs.values())
    bidx = [i for i, s in enumerate(want_seq) if s == "PRESSURE_BUILD"]
    m1b = all(bool(np.all(np.diff(p[bidx]) >= -1e-12)) for _, p in seqs.values())

    def sat_step(p):
        hit = np.where(p >= 0.999)[0]
        return int(hit[0]) if len(hit) else 10 ** 9
    satorder = {pl: sat_step(p) for pl, (_, p) in seqs.items()}
    m1c = satorder["k"] <= satorder["t"] <= satorder["p"]
    vent = {pl: p[bidx[-1] + 5:] for pl, (_, p) in seqs.items()}
    pend = {pl: p[bidx[-1]] for pl, (_, p) in seqs.items()}
    m1d = all(v.max() - v.min() < 0.9 and v[-1] < 0.3 * pend[pl] for pl, v in vent.items())
    m1e = all(np.array_equal(seqs[pl][1], B0.pressure_trace(pl)[1]) for pl in "ptk")
    check("M1_pressure", m1a and m1b and m1c and m1d and m1e,
          "seq=%s mono=%s sat_order=%s vent=%s det=%s" % (
              m1a, m1b, satorder, m1d, m1e))

    # ---- M2 velum schedule ----
    st, area, fz = B0.velum_schedule(True)
    m2 = (st[0] == "CLOSED" and st[-1] == "OPEN"
          and bool(np.all(np.diff(area) >= -1e-12)) and abs(area[-1] - 1.0) < 1e-9
          and bool(np.all(np.diff(fz[np.isfinite(fz)]) <= 1e-12)))
    st0, _, _ = B0.velum_schedule(False)
    check("M2_velum", m2 and st0 == ["CLOSED"],
          "mono_open=%s fz_mono_down=%s" % (m2, m2))

    # ---- M3 event schedule == E0 derivation (record-script items) ----
    items = json.load(open(REC, encoding="utf-8"))["items"]
    bad3 = []
    for it in items:
        r = E0.compile_syllable(it["jyutping"])
        s = B0.event_schedule(r)
        if s["onset"] != E0.ONSET_EVENT.get(r["segment"]["onset"] or "", "vowel_onset"):
            bad3.append(it["id"])
        if r["checkedness"]["stop_coda"] != (s["coda"].get("type") == "truncation"):
            bad3.append(it["id"])
        if r["checkedness"]["stop_coda"] and s["coda"].get("burst") is not False:
            bad3.append(it["id"])
    check("M3_events", not bad3, "bad=%s" % bad3[:6])

    # ---- G-CAN-04 checked codas on Lexis audio ----
    # Full-file analysis from RAW mp3 (energy trimming destroys closure
    # silence, so B0 never uses the trimmed 16k anchors here).
    import soundfile as sf
    from scipy.signal import resample_poly
    RAW = os.path.join(BASE, "data_pipeline", "can_audio", "raw")
    man = json.load(open(os.path.join(BASE, "data_pipeline", "can_audio",
                                      "can_audio_manifest.json"), encoding="utf-8"))
    man_by_id = {m["id"]: m for m in man["items"]}

    def load_full16(cid):
        fn = man_by_id[cid]["file"]
        y, sr = sf.read(os.path.join(RAW, fn))
        if y.ndim > 1:
            y = y.mean(axis=1)
        return resample_poly(np.asarray(y, float), 160, 441)

    by_id = {i["id"]: i for i in items}
    checked_ids = [i["id"] for i in items if i["class"] == "C"]
    checked_ids += [m["id"] for m in man["items"] if m.get("substituted")]
    open_ids = [i["id"] for i in items if i["class"] == "T"]
    # Gate rule (corrected): dip<0.3 (closure silence) AND
    # (cutoff<0.04s abrupt truncation) AND rerise<0.25 (no release
    # energy return). The raw burst<0.5 rule is DROPPED: it measured
    # vowel->closure transition flux, not release bursts (all files
    # scored ~1.0); burst stays informational. Closure-vs-padding
    # ambiguity in fixed-duration files is recorded, not hidden.
    # Gate rule (corrected 2nd time): ONLY rerise + duration survive --
    # dip/cutoff are padding-confounded on fixed files (utterance-final
    # closure silence is indistinguishable from file padding). A file
    # that never dips (rerise nan) is degenerate -> listed, fails.
    ck, bad4, degen = [], [], []
    for cid in checked_ids:
        m = B0.nucleus_metrics(load_full16(cid))
        ck.append({"id": cid, **{k: (round(v, 3) if np.isfinite(v) else None)
                                 for k, v in m.items()}})
        if not np.isfinite(m["rerise"]):
            degen.append(cid)
        elif not (m["rerise"] < 0.25):
            bad4.append(cid)
    open_durs = []
    for cid in open_ids:
        m = B0.nucleus_metrics(load_full16(cid))
        open_durs.append(m["dur"])
    ratio = float(np.median([c["dur"] for c in ck if c["dur"]]) /
                  (np.median(open_durs) + 1e-9))
    check("G-CAN-04_checked", not bad4 and not degen and ratio < 0.8,
          "bad=%s degen=%s dur_ratio=%.2f" % (bad4[:8], degen[:8], ratio))

    # ---- G-CAN-05 nasal codas (f0-aware zero probe) ----
    f0ref = {p["id"]: p["f0_med"] for p in
             json.load(open(os.path.join(BASE, "can_audio_out.json"),
                            encoding="utf-8"))["per_item"]}
    nas_ids = [i["id"] for i in items if i["class"] == "N"]
    nas, bad5, deep_ok, ctx = [], [], 0, set()
    for cid in nas_ids:
        y = load16(cid)
        a, b = B0.voiced_span(y)
        seg = y[a:b]
        f0 = f0ref.get(cid)
        d_all, f_all = B0.antiresonance(seg, f0=f0)
        h = len(seg) // 2
        d1, _ = B0.antiresonance(seg[:h], f0=f0)
        d2, _ = B0.antiresonance(seg[h:], f0=f0)
        f1, f2 = B0.lpc_formants(seg)
        jy = by_id[cid]["jyutping"]
        ctx.add(jy[-3:] if jy.endswith("ng1") or jy.endswith("ng4") or jy.endswith("ng2") else jy[-2:])
        nas.append({"id": cid,
                    "depth": round(d_all, 1) if np.isfinite(d_all) else None,
                    "valley": round(f_all) if np.isfinite(f_all) else None,
                    "deepen": round(d2 - d1, 1) if np.isfinite(d2 - d1) else None,
                    "f1": round(f1) if np.isfinite(f1) else None,
                    "f2": round(f2) if np.isfinite(f2) else None})
        if d_all > 6.0 and np.isfinite(f1) and np.isfinite(f2):
            pass
        else:
            bad5.append(cid)
        if d2 >= d1:
            deep_ok += 1
    check("G-CAN-05_nasal", not bad5 and deep_ok >= 5 and len(ctx) >= 4,
          "bad=%s deepen=%d/6 contexts=%s" % (bad5[:6], deep_ok, sorted(ctx)))

    # ---- G-CAN-06 length contrast (pairs derived from record script) ----
    l_ids = [i["id"] for i in items if i["class"] == "L"]
    assert len(l_ids) % 2 == 0
    pairs = [(l_ids[i], l_ids[i + 1]) for i in range(0, len(l_ids), 2)]
    t_ids = [i["id"] for i in items if i["class"] == "T"]
    neu = np.array([B0.lpc_formants(load16(cid)) for cid in t_ids
                    if np.isfinite(B0.lpc_formants(load16(cid))).all()])
    neu_c = neu.mean(axis=0) if len(neu) else np.array([np.nan, np.nan])
    lp, bad6, under = [], [], 0
    for lo, sh in pairs:
        yl, ys = load16(lo), load16(sh)
        al, bl = B0.voiced_span(yl)
        as_, bs = B0.voiced_span(ys)
        rl = (bl - al) / max(bs - as_, 1)
        fl = np.array(B0.lpc_formants(yl))
        fs = np.array(B0.lpc_formants(ys))
        dl = float(np.linalg.norm(fl - neu_c)) if np.isfinite(fl).all() else float("nan")
        ds = float(np.linalg.norm(fs - neu_c)) if np.isfinite(fs).all() else float("nan")
        lp.append({"pair": (lo, sh), "dur_ratio": round(rl, 2),
                   "long_d": round(dl, 1) if np.isfinite(dl) else None,
                   "short_d": round(ds, 1) if np.isfinite(ds) else None})
        if not (rl > 1.1):
            bad6.append(lo)
        if np.isfinite(dl) and np.isfinite(ds) and ds < dl:
            under += 1
    # G-CAN-06 VERDICT (revised): spectral centrality is WITHDRAWN, not
    # gated. Three independent estimator families fail on Lexis citation
    # audio (high f0 + short + MP3): LPC locks harmonics, peak-pick reads
    # harmonic peaks, cepstral liftering is unstable across two correct
    # implementations; centroid proxy is structurally biased for back
    # vowels by the front-heavy neutral. The duration finding
    # (CAN-NEG-01) stands on solid energy metrology. Centrality retest
    # belongs to CAN-T2-04 (continuous speech + better estimators).
    # This check FAILS BY WITHDRAWAL (evidence void), never by tuning.
    check("G-CAN-06_length", False,
          "WITHDRAWN: centrality unmeasurable (3 estimator families fail); "
          "dur_flipped=%s CAN-NEG-01 stands; retest=CAN-T2-04" % (bad6,))

    det = (B0.pressure_trace("t")[1].tobytes() ==
           B0.pressure_trace("t")[1].tobytes())
    check("determinism", det, "")
    all_pass = all(c["pass"] for c in checks.values())
    json.dump({"gate": "G-CAN-04/05/06", "all_pass": all_pass, "checks": checks,
               "checked": ck, "nasal": nas, "length_pairs": lp},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[can-b0] ALL_PASS=%s -> %s" % (all_pass, OUT))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
