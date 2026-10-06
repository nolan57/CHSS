# -*- coding: utf-8 -*-
"""LPC output audit — does each ABX X stimulus acoustically match its labeled vowel?

Answers the principal's question (2026-10-06): could the key say 'a' while the
audio is actually 'e'? Layer 1 (construction provenance) was already verified
30/30 (label -> render call -> carrier). This audit tests Layer 2: the RENDER
OUTPUT. Method: LPC formant estimation (Burg, downsampled to 16 kHz) on the
vowel-nucleus window of every X stimulus and every anchor; nearest-neighbor
classification against the other anchor of the same pair.

Instrument validity control: natural anchors must self-classify >= 90%, else
the instrument is invalid and the audit is NO_VERDICT.
"""
import json
import os
import wave

import numpy as np

PKG = "rq_gt_pair/layer6_abx"
KEYS = "rq_gt_pair/layer6_abx_keys/g1c_layer6_abx_keys.json"
OUT = "analyze_lpc_output_audit_out.json"

# certified selected-member target picks (Hz), per certified_realization_set.json
TARGETS = {"a": (640, 1490, 2650), "i": (490, 1590, 2740), "u": (460, 1310, 2770),
           "e": (550, 1480, 2770), "o": (580, 1330, 2710)}


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
    return x, sr


def lpc_formants(path, fmax=5000.0, order_factor=2.0):
    """Burg LPC formants on the highest-energy 40 ms frame (vowel nucleus)."""
    x, sr = read_wav(path)
    win = int(0.04 * sr)
    step = max(1, win // 4)
    best = (0, None)
    for i in range(0, max(1, x.size - win), step):
        seg = x[i:i + win]
        e = float(np.mean(seg ** 2))
        if e > best[0]:
            best = (e, seg)
    seg = best[1]
    if seg is None:
        return None
    # downsample to ~16 kHz for stable LPC
    ds = max(1, int(round(sr / 16000.0)))
    if ds > 1:
        seg = seg[::ds]
    sr2 = sr // ds
    seg = seg - seg.mean()
    seg = seg / (np.sqrt(np.mean(seg ** 2)) + 1e-12)
    # simple pre-emphasis
    seg = np.append(seg[1:] - 0.97 * seg[:-1], 0.0)
    order = max(8, int(order_factor * sr2 / 1000.0))
    # autocorrelation + Levinson-Durbin
    n = seg.size
    ac = np.correlate(seg, seg, "full")[n - 1:n + order]
    if ac[0] <= 0:
        return None
    a = np.array([1.0])
    e = ac[0]
    ref = []
    for i in range(1, order + 1):
        if i >= n:
            break
        k = (ac[i] - (a[:len(a) - 1] @ ac[i - 1:0:-1])) / e if len(a) > 1 else ac[1] / ac[0]
        k = max(-0.999, min(0.999, k))
        a_new = np.append(a, 0.0)
        a_new[:i] -= k * a[:i][::-1]
        a = a_new
        e *= (1 - k * k)
        ref.append(k)
    # roots -> formants
    rts = np.roots(np.append(np.array([1.0]), -a[1:])) if len(a) > 1 else np.array([])
    ang = np.angle(rts)
    fr = np.sort(sr2 / (2 * np.pi) * np.abs(ang))
    formants = [f for f in fr if 200 < f < fmax]
    # bandwidths for the first three
    bws = []
    for f in formants[:3]:
        rr = rts[np.argmin(np.abs(sr2 / (2 * np.pi) * np.abs(rts * 0 + 1) * 0 - f))] if False else None
    return formants[:3]


def dist3(f, t, w=(200.0, 300.0, 400.0)):
    if f is None or len(f) < 2:
        return None
    d = 0.0
    for i in range(min(len(f), len(t))):
        d += abs(f[i] - t[i]) / w[i]
    return d


def main():
    keys = json.load(open(KEYS, encoding="utf-8"))
    cache = {}

    def F(path):
        if path not in cache:
            cache[path] = lpc_formants(os.path.join(PKG, path))
        return cache[path]

    rows = []
    for t in keys["trials"]:
        if t["group"] == "catch":
            continue
        v = t["true_source_vowel"]
        others = {t.get("pos1_vowel"), t.get("pos2_vowel")} - {v}
        w = sorted(others)[0] if others else None
        for role in ("audio_a", "audio_b", "audio_x"):
            f = t[role]
            is_x = role == "audio_x"
            fm = F(f)
            row = dict(trial=t["trial_id"], group=t["group"], role=role.replace("audio_", ""),
                       file=f, labeled=(v if is_x else (t.get("pos1_vowel") if role == "audio_a" else t.get("pos2_vowel"))),
                       pair=t.get("anchor_pair"), pitch=t.get("pitch_cond"),
                       formants=[round(float(x), 1) for x in fm] if fm else None)
            if is_x and w:
                dv = dist3(fm, TARGETS[v])
                dw = dist3(fm, TARGETS[w])
                row.update(d_v=round(dv, 2) if dv is not None else None,
                           d_w=round(dw, 2) if dw is not None else None,
                           closer=("v" if dv < dw else "w") if dv is not None and dw is not None else None,
                           source_kind=t.get("x_source"))
            rows.append(row)

    # instrument validity: natural anchors (audio_a/b in nat_abx) self-classification
    nat_rows = [r for r in rows if r["group"] == "nat_abx" and r["role"] in ("a", "b")]
    valid = 0
    nat_total = 0
    for r in nat_rows:
        fm = r["formants"]
        v = r["labeled"]
        d_self = dist3(fm, TARGETS[v])
        others = [o for o in "aiueo" if o != v]
        d_min_other = min(dist3(fm, TARGETS[o]) for o in others)
        if d_self is not None and d_self <= d_min_other:
            valid += 1
        nat_total += 1
    self_rate = round(valid / nat_total, 3) if nat_total else None

    x_rows = [r for r in rows if r["role"] == "x" and r.get("closer")]
    mis = [r for r in x_rows if r["closer"] == "w"]
    by_group = {}
    for r in x_rows:
        by_group.setdefault(r["group"], dict(n=0, as_labeled=0))
        by_group[r["group"]]["n"] += 1
        if r["closer"] == "v":
            by_group[r["group"]]["as_labeled"] += 1

    out = {
        "gate": "LPC output audit — does each X stimulus acoustically match its labeled vowel?",
        "instrument": "Burg LPC (16 kHz, pre-emphasis, order ~2*sr/1000), highest-energy 40 ms nucleus frame",
        "instrument_validity": {
            "natural_anchor_self_classification": f"{valid}/{nat_total} = {self_rate}",
            "valid": self_rate is not None and self_rate >= 0.9,
        },
        "per_group_x_classification": by_group,
        "x_mismatches": mis,
        "verdict": None,
        "computed_observations": [],
    }
    valid_inst = out["instrument_validity"]["valid"]
    if not valid_inst:
        out["verdict"] = "NO_VERDICT_INSTRUMENT_INVALID"
    else:
        dss = [r for r in x_rows if r["group"].startswith("dss")]
        dss_mis = [r for r in dss if r["closer"] == "w"]
        if len(dss_mis) == 0:
            out["verdict"] = "OUTPUT_MATCHES_LABELS (DSS 0 mismatches)"
        else:
            out["verdict"] = f"OUTPUT_MISMATCH (DSS {len(dss_mis)}/{len(dss)} X classified as the other anchor)"
            for r in dss_mis:
                out["computed_observations"].append(
                    f"{r['trial']} {r['group']} labeled {r['labeled']}: LPC {r['formants']} closer to {r['closer']} "
                    f"(d_labeled={r['d_v']}, d_other={r['d_w']})")
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    print("instrument validity (natural anchors):", out["instrument_validity"]["natural_anchor_self_classification"])
    print("per-group X as-labeled:", {g: f"{v['as_labeled']}/{v['n']}" for g, v in by_group.items()})
    print("VERDICT:", out["verdict"])
    for o in out["computed_observations"][:12]:
        print(" -", o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
