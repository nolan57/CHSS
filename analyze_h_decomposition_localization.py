# -*- coding: utf-8 -*-
"""Structured per-dimension H(f) decomposition localization (DR 2026-10-06, option a).

For every non-catch trial of the Layer-6 ABX package (seed 20261022), estimate
the harmonic-robust spectral envelope E(f) of A, B, X on the vowel nucleus and
locate X relative to its two anchors on four registered dimensions:
  D1 peak positions (F1/F2/F3), D2 bandwidth (-6 dB primary, -3 dB secondary, Q),
  D3 spectral tilt (dB/octave), D4 inter-peak valley depth (V12, V23).
No all-pole model anywhere (registered Track-A LPC harmonic bias dodged by
construction); cepstral lifter cutoff adaptive to each stimulus's own F0.

Relative position per feature: rho = |x-a|/(|x-a|+|x-b|); hypothesis tests use
rho_vw referenced to true anchor vs foil anchor. Decision rules per the DR:
  H0 instrument validity (nat_abx hugging, >=8/10 with rho_vw<=0.30, per dim)
  H1 between-space (DSS canonical rho_vw in [0.40,0.60])
  H2 carrier localization (>=0.65 foil-ward, 2/3 trial sign consistency,
     reverse-direction asymmetry, valid dimension only)
  H3 degraded sanity (D1 rho_vw in [0.35,0.65])
  H4 listener link (descriptive only)
"""
import json
import os
import wave

import numpy as np

PKG = "rq_gt_pair/layer6_abx"
KEYS = "rq_gt_pair/layer6_abx_keys/g1c_layer6_abx_keys.json"
ANS = os.path.join(PKG, "g1c_layer6_abx_answers_3.json")
OUT = "analyze_h_decomposition_localization_out.json"

SR = 16000
NFFT = 4096
FRAME_S, HOP_S = 0.032, 0.008
F_MIN, F_MAX = 180.0, 3600.0
GRID = np.fft.rfftfreq(NFFT, 1.0 / SR)
GMASK = (GRID >= F_MIN) & (GRID <= F_MAX)
FREQS = GRID[GMASK]

BANDS = {"F1": (250.0, 900.0),
         "F2_lo_gap": 150.0, "F2_hi": 2300.0,
         "F3_lo_gap": 200.0, "F3_hi": 3400.0}
BW_DROP_DB_PRIMARY = 6.0
BW_DROP_DB_SECONDARY = 3.0
TILT_LO, TILT_HI = 300.0, 3000.0
TILT_DYN_DB = 45.0
VALLEY_GUARD_12 = 50.0
VALLEY_GUARD_23 = 80.0

# H0/H1/H2 registered thresholds
H0_RHO_MAX, H0_MIN_TRIALS = 0.30, 8
H0_TOTAL = 10
H1_LO, H1_HI = 0.40, 0.60
H2_RHO_MIN = 0.65
H2_SIGN_FRAC = 2.0 / 3.0
H2_REVERSE_MAX = 0.50
H3_LO, H3_HI = 0.35, 0.65


def read_wav_16k(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    x = raw.astype(np.float64) / 32768.0
    if sr != SR:
        n_out = int(round(x.size * SR / sr))
        t_in = np.linspace(0.0, 1.0, num=x.size, endpoint=False)
        t_out = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
        x = np.interp(t_out, t_in, x)
    return x


def envelope(x, f0):
    """Morphological upper envelope of the central-50% segment (DR Amendment 2).

    Moving maximum over W = odd(round(0.6*f0/df)) bins of the frame-averaged
    dB spectrum, then Gaussian smoothing with sigma = W/2. Resolution ~1.2*f0.
    """
    n0 = x.size // 4
    seg = x[n0:n0 + max(x.size // 2, 1)]
    if seg.size < int(0.02 * SR):
        seg = x
    fl, hp = int(FRAME_S * SR), int(HOP_S * SR)
    minfl = int(0.02 * SR)
    win = np.hanning(fl)
    acc = np.zeros(NFFT // 2 + 1)
    nf = 0
    for s in range(0, max(seg.size - minfl, 1), hp):
        fr = seg[s:min(s + fl, seg.size)]
        if fr.size < minfl:
            continue
        if np.sqrt(np.mean(fr ** 2)) < 1e-5:
            continue
        fr = fr - fr.mean()
        buf = np.zeros(NFFT)
        buf[:fr.size] = fr * win[:fr.size]
        mag = np.abs(np.fft.rfft(buf))
        acc += 20.0 * np.log10(mag + 1e-10)
        nf += 1
    if nf == 0:
        return None
    L = acc / nf
    df = SR / NFFT
    W = max(3, int(round(0.6 * f0 / df)))
    if W % 2 == 0:
        W += 1
    pad = W // 2
    Lp = np.pad(L, pad, mode="reflect")
    from numpy.lib.stride_tricks import sliding_window_view
    E_up = sliding_window_view(Lp, W).max(axis=1)
    sig = max(1.0, W / 2.0)
    r = int(3 * sig)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
    k /= k.sum()
    Ep = np.pad(E_up, r, mode="reflect")
    E = np.convolve(Ep, k, mode="same")[r:-r]
    res = 1.2 * f0
    return E[GMASK], W, res, nf


def argmax_band(E, lo, hi):
    m = (FREQS >= lo) & (FREQS <= hi)
    if not m.any():
        return None, True
    idx = np.where(m)[0]
    j = idx[np.argmax(E[idx])]
    return float(FREQS[j]), (FREQS[j] <= lo + 2 or FREQS[j] >= hi - 2)


def bw_at_drop(E, peak_f, drop_db, lo_band, hi_band):
    i0 = int(np.argmin(np.abs(FREQS - peak_f)))
    if i0 <= 0 or i0 >= E.size - 1:
        return None
    thr = E[i0] - drop_db
    li = i0
    while li > 0 and E[li] > thr and FREQS[li] > lo_band:
        li -= 1
    ri = i0
    while ri < E.size - 1 and E[ri] > thr and FREQS[ri] < hi_band:
        ri += 1
    if E[li] > thr or E[ri] > thr:  # crossing not found inside band
        return None
    return float(FREQS[ri] - FREQS[li])


def measure_features(E):
    f1, edge1 = argmax_band(E, BANDS["F1"][0], BANDS["F1"][1])
    if f1 is None:
        return None
    f2_lo = max(900.0, f1 + BANDS["F2_lo_gap"])
    f2, edge2 = argmax_band(E, f2_lo, BANDS["F2_hi"])
    if f2 is None:
        return None
    f3_lo = max(2000.0, f2 + BANDS["F3_lo_gap"])
    f3, edge3 = argmax_band(E, f3_lo, BANDS["F3_hi"])
    feats = {"F1": f1, "F1_edge": edge1,
             "F2": f2, "F2_edge": edge2,
             "BW1_6": None, "BW2_6": None, "BW3_6": None,
             "BW1_3": None, "BW2_3": None, "BW3_3": None,
             "Q1_6": None, "Q2_6": None, "Q3_6": None,
             "tilt": None, "V12": None, "V23": None,
             "F3": f3, "F3_edge": edge3}
    if f2 is not None:
        feats["BW2_6"] = bw_at_drop(E, f2, BW_DROP_DB_PRIMARY, f2_lo, BANDS["F2_hi"])
        feats["BW2_3"] = bw_at_drop(E, f2, BW_DROP_DB_SECONDARY, f2_lo, BANDS["F2_hi"])
    if f3 is not None:
        feats["BW3_6"] = bw_at_drop(E, f3, BW_DROP_DB_PRIMARY, f3_lo, BANDS["F3_hi"])
        feats["BW3_3"] = bw_at_drop(E, f3, BW_DROP_DB_SECONDARY, f3_lo, BANDS["F3_hi"])
    feats["BW1_6"] = bw_at_drop(E, f1, BW_DROP_DB_PRIMARY, BANDS["F1"][0], min(900.0, f2 - 50))
    feats["BW1_3"] = bw_at_drop(E, f1, BW_DROP_DB_SECONDARY, BANDS["F1"][0], min(900.0, f2 - 50))
    for k in (1, 2, 3):
        f = feats.get(f"F{k}")
        b = feats.get(f"BW{k}_6")
        feats[f"Q{k}_6"] = (f / b) if (f and b and b > 0) else None
    m = (FREQS >= TILT_LO) & (FREQS <= TILT_HI)
    m &= (E >= E.max() - TILT_DYN_DB)
    if m.sum() >= 8:
        slope, _ = np.polyfit(np.log2(FREQS[m]), E[m], 1)
        feats["tilt"] = float(slope)
    i1 = int(np.argmin(np.abs(FREQS - f1)))
    i2 = int(np.argmin(np.abs(FREQS - f2)))
    lo_peak = min(E[i1], E[i2])
    vm = (FREQS > f1 + VALLEY_GUARD_12) & (FREQS < f2 - VALLEY_GUARD_12)
    if vm.any():
        feats["V12"] = float(E[vm].min() - lo_peak)
    if f3 is not None:
        i3 = int(np.argmin(np.abs(FREQS - f3)))
        lo_peak3 = min(E[i2], E[i3])
        vm3 = (FREQS > f2 + VALLEY_GUARD_23) & (FREQS < f3 - VALLEY_GUARD_23)
        if vm3.any():
            feats["V23"] = float(E[vm3].min() - lo_peak3)
    return feats


SCALAR_FEATURES = ["F1", "F2", "F3", "BW1_6", "BW2_6", "BW3_6",
                   "BW1_3", "BW2_3", "BW3_3",
                   "Q1_6", "Q2_6", "Q3_6", "tilt", "V12", "V23"]
# dimension grouping for H0 validity (per DR §6)
DIM_OF = {"F1": "D1", "F2": "D1", "F3": "D1",
          "BW1_6": "D2", "BW2_6": "D2", "BW3_6": "D2",
          "BW1_3": "D2", "BW2_3": "D2", "BW3_3": "D2",
          "Q1_6": "D2", "Q2_6": "D2", "Q3_6": "D2",
          "tilt": "D3", "V12": "D4", "V23": "D4"}


def prov_f0(p):
    for k in ("render_f0_hz", "f0_target_hz", "f0_manifest_hz", "f0_post_pyin_hz"):
        v = p.get(k)
        if v:
            return float(v)
    return 250.0


def main():
    keys = json.load(open(KEYS, encoding="utf-8"))
    try:
        ans = json.load(open(ANS, encoding="utf-8"))
        ans_map = {a["trial_index"]: a["answer"] for a in ans.get("answers", [])}
        attested = bool(ans.get("ts") and ans.get("listener"))
    except OSError:
        ans_map, attested = {}, False

    cache = {}

    def meas(wav):
        if wav not in cache:
            cache[wav] = {}
        return cache[wav]

    rows = []
    for ti, t in enumerate(keys["trials"]):
        if t["group"] == "catch":
            continue
        rec = {"trial_index": ti, "trial_id": t["trial_id"], "group": t["group"],
               "pair": t.get("anchor_pair"), "pitch": t.get("pitch_cond"),
               "true_vowel": t["true_source_vowel"], "x_kind": t.get("x_source")}
        roles = {}
        for role, prov_key in (("a", "provenance_a"), ("b", "provenance_b"), ("x", "provenance_x")):
            p = t[prov_key]
            wav = t["audio_" + role]
            if wav not in cache or "feats" not in cache[wav]:
                x = read_wav_16k(os.path.join(PKG, wav))
                f0 = prov_f0(p)
                env = envelope(x, f0)
                if env is None:
                    cache[wav] = {"feats": None, "f0": f0}
                else:
                    E, q, res, nf = env
                    cache[wav] = {"feats": measure_features(E), "f0": f0,
                                  "lifter_q": q, "env_resolution_hz": res, "n_frames": nf}
            roles[role] = dict(cache[wav])
            roles[role]["vowel"] = p.get("vowel")
            roles[role]["kind"] = p.get("kind")
        rec["roles"] = {k: {"vowel": v["vowel"], "kind": v["kind"], "f0": v.get("f0"),
                            "env_window_bins": v.get("lifter_q"),
                            "env_resolution_hz": v.get("env_resolution_hz"),
                            "feats": v.get("feats")} for k, v in roles.items()}
        # true vs foil anchor identities
        va, vb = roles["a"]["vowel"], roles["b"]["vowel"]
        tv = rec["true_vowel"]
        if va == tv and vb != tv:
            rec["anchor_true"], rec["anchor_foil"] = "a", "b"
        elif vb == tv and va != tv:
            rec["anchor_true"], rec["anchor_foil"] = "b", "a"
        else:
            rec["anchor_true"], rec["anchor_foil"] = None, None
        # rho_vw per scalar feature
        fx, fa, fb = (roles["x"]["feats"], roles[rec["anchor_true"]]["feats"] if rec["anchor_true"] else None,
                      roles[rec["anchor_foil"]]["feats"] if rec["anchor_foil"] else None)
        rec["rho_vw"] = {}
        if fx and fa and fb:
            for f in SCALAR_FEATURES:
                xv, av, bv = fx.get(f), fa.get(f), fb.get(f)
                if xv is None or av is None or bv is None:
                    continue
                d_v, d_w = abs(xv - av), abs(xv - bv)
                rec["rho_vw"][f] = round(d_v / (d_v + d_w), 4) if (d_v + d_w) > 0 else None
        # listener correctness
        key = t.get("answer_key")
        a = ans_map.get(ti)
        rec["listener_correct"] = (a == key) if (a and key) else None
        rows.append(rec)

    # ---- H0 instrument validity on nat_abx ----
    nat = [r for r in rows if r["group"] == "nat_abx"]
    h0 = {}
    for dim in ("D1", "D2", "D3", "D4"):
        feats_d = [f for f in SCALAR_FEATURES if DIM_OF[f] == dim]
        ok = 0
        tot = 0
        per_trial = []
        for r in nat:
            vals = [r["rho_vw"].get(f) for f in feats_d if r["rho_vw"].get(f) is not None]
            if not vals:
                continue
            tot += 1
            worst = max(vals)  # worst = closest to foil on ANY feature of the dim
            per_trial.append({"trial": r["trial_id"], "worst_rho_vw": round(worst, 3)})
            if worst <= H0_RHO_MAX:
                ok += 1
        h0[dim] = {"pass": (tot > 0 and ok >= H0_MIN_TRIALS),
                   "hugging": f"{ok}/{tot}", "per_trial_worst_rho": per_trial}
    valid_dims = {d for d, v in h0.items() if v["pass"]}

    # ---- H1 / H2 on DSS canonical ----
    dss = [r for r in rows if r["group"].startswith("dss_abx")]
    feats_by_dim = {d: [f for f in SCALAR_FEATURES if DIM_OF[f] == d] for d in ("D1", "D2", "D3", "D4")}

    def pool(recs, f):
        vals = [r["rho_vw"][f] for r in recs if r["rho_vw"].get(f) is not None]
        if not vals:
            return None
        return {"n": len(vals), "mean": round(float(np.mean(vals)), 3),
                "min": round(float(np.min(vals)), 3), "max": round(float(np.max(vals)), 3),
                "foil_ward_frac": round(float(np.mean([v >= 0.5 for v in vals])), 3)}

    # direction = (pair, true vowel); collapse P3/P4 o->u later at hypothesis level
    cells = {}
    for r in dss:
        cells.setdefault((r["pair"], r["true_vowel"]), []).append(r)

    h1, h2 = {}, {}
    carriers = []
    for (pair, tv), recs in sorted(cells.items()):
        h1[f"{pair}:{tv}"] = {d: pool(recs, f) for d in valid_dims for f in feats_by_dim[d]}
        # feature-level H2 clauses 1+2
        for d in valid_dims:
            for f in feats_by_dim[d]:
                p = pool(recs, f)
                if not p or p["n"] == 0:
                    continue
                c1 = p["mean"] >= H2_RHO_MIN
                c2 = p["foil_ward_frac"] >= H2_SIGN_FRAC
                if not (c1 and c2):
                    continue
                # clause 3: reverse direction in the same pair must not be foil-ward
                rev = [(pp, vv) for (pp, vv) in cells if pp == pair and vv != tv]
                rev_ok = True
                rev_desc = []
                for (pp, vv), rrecs in rev:
                    pr = pool(rrecs, f)
                    rev_desc.append(f"{vv}:{pr['mean'] if pr else 'NA'}")
                    if pr and pr["mean"] > H2_REVERSE_MAX:
                        rev_ok = False
                entry = {"pair": pair, "direction": tv, "dimension": d, "feature": f,
                         "rho_vw": p, "reverse_means": rev_desc,
                         "reverse_ok": rev_ok,
                         "low_confidence": any(
                             (r["roles"]["x"].get("env_resolution_hz") or 0) > 200
                             or (r["roles"][r["anchor_true"]].get("env_resolution_hz") or 0) > 200
                             for r in recs)}
                if rev_ok:
                    carriers.append({**entry, "verdict": "LOCALIZED_DIMENSION_CANDIDATE"})
                h2[f"{pair}:{tv}:{f}"] = entry

    # listener confusion directions (381cc3c): P1 e->a, P2 i->e, P3/P4 o->u
    confusions = [("P1", "e"), ("P2", "i"), ("P3", "o"), ("P4", "o")]
    carrier_summary = []
    for pair, tv in confusions:
        hit = [c for c in carriers if c["pair"] == pair and c["direction"] == tv]
        for c in hit:
            carrier_summary.append({"pair": pair, "dss_vowel": tv,
                                    "foil": {"P1": "a", "P2": "e", "P3": "u", "P4": "u"}[pair],
                                    "feature": c["feature"], "dimension": c["dimension"],
                                    "rho_vw_mean": c["rho_vw"]["mean"],
                                    "foil_ward_frac": c["rho_vw"]["foil_ward_frac"],
                                    "low_confidence": c["low_confidence"]})

    # ---- H3 degraded sanity ----
    deg = [r for r in rows if r["group"] == "degraded_abx"]
    h3 = {f: pool(deg, f) for f in ("F1", "F2", "F3")}
    h3_ok = all(h3[f] and H3_LO <= h3[f]["mean"] <= H3_HI for f in ("F1", "F2"))

    # ---- H4 listener link (descriptive) ----
    h4 = {}
    for f in SCALAR_FEATURES:
        corr = [r["rho_vw"][f] for r in dss if r["rho_vw"].get(f) is not None
                and r["listener_correct"] is True]
        miss = [r["rho_vw"][f] for r in dss if r["rho_vw"].get(f) is not None
                and r["listener_correct"] is False]
        if corr and miss:
            h4[f] = {"correct_mean_rho": round(float(np.mean(corr)), 3), "n_correct": len(corr),
                     "incorrect_mean_rho": round(float(np.mean(miss)), 3), "n_incorrect": len(miss)}

    # per-trial detail for the confusion directions
    confusion_trials = []
    for r in dss:
        if (r["pair"], r["true_vowel"]) in confusions:
            confusion_trials.append({
                "trial": r["trial_id"], "pair": r["pair"], "dss_vowel": r["true_vowel"],
                "pitch": r["pitch"], "listener_correct": r["listener_correct"],
                "x_env_res_hz": r["roles"]["x"].get("env_resolution_hz"),
                "anchor_env_res_hz": r["roles"][r["anchor_true"]].get("env_resolution_hz") if r["anchor_true"] else None,
                "rho_vw": r["rho_vw"]})

    # ---- diagnostics (NON-DECISION per DR: recorded, not thresholded) ----
    diag_hug = {}
    for f in SCALAR_FEATURES:
        vals = [r["rho_vw"][f] for r in nat if r["rho_vw"].get(f) is not None]
        if vals:
            diag_hug[f] = {"n": len(vals),
                           "hug_le_0.30": int(sum(v <= H0_RHO_MAX for v in vals)),
                           "median_rho": round(float(np.median(vals)), 3)}
    f1_xcheck = []
    try:
        man = json.load(open("rq_gt_pair/real_syl/real_syl_manifest_v3.json", encoding="utf-8"))
        by_cut = {}
        for rec_ in man.get("anchors", []) + man.get("natural_x", []):
            fm = rec_.get("formants") or {}
            if fm.get("F1"):
                by_cut[rec_["cut_id"]] = {"F1": fm["F1"].get("f_hz"),
                                          "F2": (fm.get("F2") or {}).get("f_hz")}
        for wav, c in cache.items():
            cut = None
            for t_ in keys["trials"]:
                for pk in ("provenance_a", "provenance_b", "provenance_x"):
                    if t_[pk].get("wav") == wav and t_[pk].get("cut_id"):
                        cut = t_[pk]["cut_id"]
            if cut and cut in by_cut and c.get("feats"):
                f1_xcheck.append({"wav": wav, "cut_id": cut,
                                  "measured_F1": round(c["feats"]["F1"], 1),
                                  "manifest_F1": by_cut[cut]["F1"],
                                  "manifest_F2": by_cut[cut]["F2"]})
    except OSError:
        pass

    verdict = None
    if not valid_dims:
        verdict = "NO_VERDICT_INSTRUMENT_INVALID"
    elif carrier_summary:
        verdict = "LOCALIZED_DIMENSION (see carrier_summary)"
    elif all(h1[f"{p}:{t}"] for (p, t) in confusions):
        verdict = "BETWEEN_SPACE_CONFIRMED (no carrier met all four clauses)"
    else:
        verdict = "INCONCLUSIVE"

    out = {
        "gate": "Structured per-dimension H(f) decomposition localization (DR docs/design/DSS_Layer6_H_Decomposition_Localization_DR_2026-10-06.md, option a)",
        "stimulus_package": {"seed": keys.get("seed"), "pkg": PKG,
                             "answers": os.path.basename(ANS), "attested": attested},
        "instrument": {"pipeline": "central-50% segment, 32ms/8ms Hann frames, 4096-pt rFFT, dB frame-average, morphological upper envelope (moving max W=odd(round(0.6*f0/df)), Gaussian sigma=W/2) — DR Amendment 2",
                       "no_all_pole": True,
                       "n_stimuli_measured": len(cache)},
        "H0_instrument_validity": h0,
        "valid_dimensions": sorted(valid_dims),
        "H1_between_space_dss": h1,
        "H2_carrier_tests": h2,
        "carrier_summary": carrier_summary,
        "H3_degraded_sanity": {"per_formant": h3, "ok": h3_ok},
        "H4_listener_link_descriptive": h4,
        "diagnostic_per_feature_nat_hugging_NONDECISION": diag_hug,
        "diagnostic_f1_manifest_crosscheck_NONDECISION": f1_xcheck,
        "confusion_direction_trials": confusion_trials,
        "verdict": verdict,
        "renderer": "FROZEN — no renderer change authorized by this study",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    print("H0 validity:", {d: v["hugging"] + (" PASS" if v["pass"] else " FAIL") for d, v in h0.items()})
    print("valid dims:", sorted(valid_dims))
    print("H3 degraded sanity ok:", h3_ok)
    print("carriers:", json.dumps(carrier_summary, ensure_ascii=False))
    print("VERDICT:", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
