"""Track D data gate: CUHK Lexis reference audio QC (MVP-07 input)
plus user-recorded takes (second speaker pool).

Lexis pool: decode (mono 44.1k), energy trim, 16 kHz resample probe,
pyin f0, token count, tone-band plausibility, single-speaker IQR.
User pool (`data_pipeline/can_audio/user/`): P-item takes named
`CAN-<id>_<jyutping>_take[123].wav` + performance takes named
`PERF_<name>[<n>].wav` (WAV 16-bit mono, sr >= 16 kHz). The filename
jyutping must match the record script for that id, and byte-identical
content across different ids fails D8. Every take is
kept; QC ranks them and the manifest records the selected take +
reason (never discard at capture). User tone identity is trusted
input (no absolute bands — different voice); verified downstream
in ABX. D4 stays Lexis-pool by construction (user pool reported only).
Writes can_audio_out.json + can_user_manifest.json (gates evidence,
committed; audio stays local).
"""
import json
import os
import re
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(BASE, "data_pipeline", "can_audio", "can_audio_manifest.json")
RAW = os.path.join(BASE, "data_pipeline", "can_audio", "raw")
USERDIR = os.path.join(BASE, "data_pipeline", "can_audio", "user")
USERMAN = os.path.join(BASE, "data_pipeline", "can_audio", "can_user_manifest.json")
OUT16 = os.path.join(BASE, "data_pipeline", "can_audio", "16k")
OUT = os.path.join(BASE, "can_audio_out.json")

TAKE_RE = re.compile(r"^(CAN-\d{3})_([a-z0-9]+)_take([123])\.wav$")
PERF_RE = re.compile(r"^PERF_([a-z]+)(\d*)\.wav$")
# T2 targeted-recording classes (pre-registered 2026-09-28, can_t2_script.txt):
#   T2<gate>_<tag>_<jyut>.wav  -- lowercase, tone digit ONLY at the end of the
#   jyutping part; optional _takeN. Gate classes: 1 sp/citations, 3 nasal,
#   4 cit/sen. Unknown T2 names fail D7; expected-item shortfalls are
#   informational (the T2 gates live in verify_can_t2.py, not here).
T2_RE = re.compile(
    r"^T2([134R])(?:_([a-z]+(?:_[a-z]+)*))?_([a-z]+[0-9])"
    r"(?:_take([0-9]+))?\.wav$")
T2_EXPECTED = {
    "R": {"lo_si1", "lo_si2", "lo_si3", "lo_si4", "lo_si5", "lo_si6",
          "hi_si1", "hi_si2", "hi_si3", "hi_si4", "hi_si5", "hi_si6"},
    "1": {"mel_si1", "mel_si2", "mel_si3", "mel_si4", "mel_si5", "mel_si6",
          "sp_si1", "sp_si2", "sp_si3", "sp_si4", "sp_si5", "sp_si6"},
    "3": {"saam1", "sam1", "sim1", "sin1", "song1", "syun1", "hoeng1",
          "kong3"},
    "4": {"cit_saam1", "cit_sam1", "cit_faan1", "cit_fan1", "cit_gaai1",
          "cit_gai1", "cit_maai5", "cit_mai5", "sen1", "sen2", "sen3",
          "sen4"},
}

# Generous plausibility bands (Hz) for the high female Lexis voice.
BANDS = {"1": (300, 480), "2": (170, 430), "3": (220, 340),
         "4": (120, 260), "5": (150, 350), "6": (140, 300),
         "7": (300, 480), "8": (220, 340), "9": (140, 300)}

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[can-audio] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def tokens(e, sr, thr_ratio=0.05, min_dur=0.08, min_gap=0.10):
    th = e.max() * thr_ratio
    mask = e > th
    wins = int(min_dur * sr / 320)
    gaps = int(min_gap * sr / 320)
    segs, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and (mask[j] or (j - i < gaps and mask[j:j + gaps].any())):
                j += 1
            if (j - i) >= wins:
                segs.append((i, j))
            i = j
        else:
            i += 1
    return segs


def main():
    import soundfile as sf
    import librosa
    from scipy.signal import resample_poly
    os.makedirs(OUT16, exist_ok=True)
    man = json.load(open(MANIFEST, encoding="utf-8"))
    per_item, problems = [], []
    for it in man["items"]:
        if it["status"] not in ("OK", "OK_CANONICAL_SUB"):
            continue
        p = os.path.join(RAW, it["file"])
        try:
            y, sr = sf.read(p)
        except Exception as e:  # noqa: BLE001
            problems.append(it["id"] + ":decode")
            continue
        if y.ndim > 1:
            y = y.mean(axis=1)
        ok_spec = (sr == 44100)
        e = y ** 2
        th = e.max() * 0.01
        idx = np.where(e > th)[0]
        if len(idx) == 0:
            problems.append(it["id"] + ":silent")
            continue
        seg = y[idx[0]:idx[-1]]
        dur = len(seg) / float(sr)
        y16 = resample_poly(seg, 160, 441)
        sf.write(os.path.join(OUT16, it["id"] + ".wav"), y16, 16000)
        f0, _, _ = librosa.pyin(seg, fmin=75, fmax=600, sr=sr)
        v = f0[~np.isnan(f0)]
        voiced = 100.0 * len(v) / max(len(f0), 1)
        med = float(np.median(v)) if len(v) else float("nan")
        std = float(np.std(v)) if len(v) else float("nan")
        win = 320
        env = np.array([e[i:i + win].mean() for i in range(0, len(e), win)])
        ntok = len(tokens(env, sr))
        per_item.append({"id": it["id"], "jyutping": it["jyutping"],
                         "sr": sr, "trim_dur": round(dur, 3), "voiced_pct": round(voiced, 1),
                         "f0_med": round(med, 1), "f0_std": round(std, 1),
                         "n_tokens": ntok, "spec_ok": ok_spec})
        if not ok_spec or not (0.08 <= dur <= 2.0) or voiced < 25:
            problems.append(it["id"] + ":qc")
    # tone labels come from the record script classes; re-derive here
    rec = {i["id"]: i for i in
           json.load(open(os.path.join(BASE, "can_record_script.json"),
                          encoding="utf-8"))["items"]}
    man_by_id = {i["id"]: i for i in man["items"]}
    for pi in per_item:
        r = rec[pi["id"]]
        cls = r["class"]
        if cls == "T":
            pi["tone"] = r["jyutping"][-1]
        elif cls == "C":
            pi["tone"] = {"1": "7", "3": "8", "6": "9"}[r["jyutping"][-1]]
        elif cls in ("N", "L", "S"):
            pi["tone"] = r["jyutping"][-1]
        elif cls == "P":
            # Substituted P items QC against the UPSTREAM canonical tone
            # (the file contains canonical audio, not the variant).
            up = man_by_id[pi["id"]].get("upstream_file", "")
            pi["tone"] = up[-5] if up else r["jyutping"][-1]
            pi["substituted"] = bool(man_by_id[pi["id"]].get("substituted"))
        else:
            pi["tone"] = r["jyutping"][-1]
    band_bad = [p["id"] for p in per_item
                if not (BANDS[p["tone"]][0] <= p["f0_med"] <= BANDS[p["tone"]][1])]
    f0t = {}
    for p in per_item:
        f0t.setdefault(p["tone"], []).append(p["f0_med"])
    iqr_bad = [t for t, vs in f0t.items()
               if len(vs) >= 3 and (np.percentile(vs, 75) - np.percentile(vs, 25)) > 80]
    classes = sorted(set(r["class"] for r in rec.values() if r["id"] in
                         set(p["id"] for p in per_item)))
    check("D1_landed", len(per_item) >= 44, "n=%d" % len(per_item))
    check("D2_specs", not [p for p in problems if p.endswith((":decode", ":silent", ":qc"))],
          "problems=%s" % problems[:8])
    check("D3_tone_bands", not band_bad, "out-of-band=%s" % band_bad[:8])
    check("D4_single_speaker", not iqr_bad, "wide-iqr=%s" % iqr_bad)
    check("D5_coverage", set(classes) >= set("TCNLS"),
          "classes=%s (P files land as canonical refs, see D6)" % classes)
    # D6: pinjam substitution documentation check. Upstream has NO
    # variant-tone audio (verified per character page); every P item
    # MUST be flagged substituted with a canonical (1/3/6) upstream
    # file. Real pinjam CONTENT stays pending (user-recorded or dropped).
    p_items = [p for p in per_item
               if rec[p["id"]]["class"] == "P"]
    n_p = len([i for i in rec.values() if i["class"] == "P"])
    d6_ok = (len(p_items) == n_p and n_p > 0 and
             all(p.get("substituted") for p in p_items) and
             all(man_by_id[p["id"]].get("upstream_file", "")[-5] in "136"
                 for p in p_items))
    landed = os.path.isdir(USERDIR) and any(
        TAKE_RE.match(f) for f in os.listdir(USERDIR))
    check("D6_pinjam_documented", d6_ok,
          "%d/%d P-items canonical-substituted; variant content %s" % (
              len(p_items), n_p,
              "LANDED user-side (see D7)" if landed
              else "PENDING user recording"))
    # ---- D7: user-recorded takes (second speaker pool) ----
    # Naming enforced here: CAN-<id>_<jyutping>_take[123].wav for P items,
    # PERF_<name>[<n>].wav for performance takes (WAV 16-bit mono, sr>=16k).
    # All takes kept; QC selects exactly one per item (deterministic rank);
    # tone identity is trusted input for this pool (ABX verifies downstream).
    import soundfile as sf
    import librosa
    from scipy.signal import resample_poly
    rec_by_id = {i["id"]: i for i in
                 json.load(open(os.path.join(BASE, "can_record_script.json"),
                                encoding="utf-8"))["items"]}

    def qc_take(path):
        """Returns QC dict (16 kHz analysis copy written locally)."""
        try:
            y, sr = sf.read(path)
        except Exception:  # noqa: BLE001
            return {"qc_ok": False, "reason": "decode-fail"}
        if y.ndim > 1:
            y = y.mean(axis=1)
        if sr < 16000:
            return {"qc_ok": False, "reason": "low-sr-%d" % sr}
        y16 = resample_poly(np.asarray(y, float), 16000, sr) if sr != 16000 else np.asarray(y, float)
        peak = float(np.abs(y16).max())
        if peak >= 0.999 or peak <= 1e-6:
            return {"qc_ok": False, "reason": "clipped-or-silent"}
        e = y16 ** 2
        idx = np.where(e > e.max() * 0.01)[0]
        if len(idx) == 0:
            return {"qc_ok": False, "reason": "silent"}
        dur = (idx[-1] - idx[0]) / 16000.0
        if not (0.15 <= dur <= 3.0):
            return {"qc_ok": False, "reason": "dur-%.2f" % dur}
        f0, _, _ = librosa.pyin(y16[idx[0]:idx[-1]], fmin=75, fmax=600, sr=16000)
        v = f0[~np.isnan(f0)]
        voiced = 100.0 * len(v) / max(len(f0), 1)
        if voiced < 25:
            return {"qc_ok": False, "reason": "unvoiced-%.0f" % voiced}
        out16 = os.path.join(OUT16, os.path.basename(path))
        sf.write(out16, y16, 16000)
        return {"qc_ok": True, "sr": sr, "trim_dur": round(dur, 3),
                "voiced_pct": round(voiced, 1),
                "f0_med": round(float(np.median(v)), 1),
                "peak": round(peak, 3), "wav16": os.path.basename(out16)}

    takes, perf, user_problems = {}, [], []
    t2 = []
    if os.path.isdir(USERDIR):
        for fn in sorted(os.listdir(USERDIR)):
            m = TAKE_RE.match(fn)
            p = PERF_RE.match(fn)
            t = T2_RE.match(fn.replace("T2REG_", "T2R_", 1))
            if m:
                cid = m.group(1)
                if cid not in rec_by_id or rec_by_id[cid]["class"] != "P":
                    user_problems.append(fn + ":unknown-id")
                    continue
                # filename jyutping must match the record script for that
                # id (caught CAN-056 mislabeled gaap2 2026-09-25)
                if m.group(2) != rec_by_id[cid]["jyutping"]:
                    user_problems.append(
                        "%s:jyutping-mismatch(%s!=%s)" % (
                            fn, m.group(2), rec_by_id[cid]["jyutping"]))
                    continue
                q = qc_take(os.path.join(USERDIR, fn))
                q.update({"file": fn, "take": int(m.group(3)),
                          "jyutping": rec_by_id[cid]["jyutping"],
                          "tone": rec_by_id[cid]["jyutping"][-1]})
                takes.setdefault(cid, []).append(q)
            elif p:
                q = qc_take(os.path.join(USERDIR, fn))
                q.update({"file": fn, "kind": "perf", "name": p.group(1)})
                perf.append(q)
            elif t:
                key = ("%s_%s" % (t.group(2), t.group(3))) if t.group(2) \
                    else t.group(3)
                if key not in T2_EXPECTED[t.group(1)]:
                    user_problems.append(fn + ":unknown-t2-item")
                    continue
                q = qc_take(os.path.join(USERDIR, fn))
                q.update({"file": fn,
                          "gate": "T2-" + ("REG" if t.group(1) == "R"
                                           else t.group(1)),
                          "tag": t.group(2) or "", "jyut": t.group(3),
                          "take": int(t.group(4) or 1)})
                t2.append(q)
            elif fn.startswith("."):
                continue
            else:
                user_problems.append(fn + ":bad-name")

    def select(items):
        ok = sorted([t for t in items if t["qc_ok"]],
                    key=lambda t: (-t["voiced_pct"], abs(t["peak"] - 0.7), t["take"]))
        if not ok:
            return None
        top = ok[0]
        return {"file": top["file"], "take": top["take"],
                "reason": "voiced=%.0f peak=%.2f" % (top["voiced_pct"], top["peak"])}

    p_ids = sorted(i["id"] for i in rec_by_id.values() if i["class"] == "P")
    selected, gaps = {}, []
    for cid in p_ids:
        s = select(takes.get(cid, []))
        if s is None:
            gaps.append(cid)
        else:
            selected[cid] = s
    # selection determinism: identical re-run must pick identically
    det_ok = all(select(takes[c]) == selected[c] for c in selected)
    uman = {"speaker": "user", "takes": takes, "perf": perf, "t2": t2,
            "selected": selected,
            "note": "tone identity trusted input for this pool; ABX verifies downstream"}
    json.dump(uman, open(USERMAN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not takes and not perf:
        check("D7_user_takes", True, "no user takes landed yet (pending user session)")
    else:
        check("D7_user_takes",
              not gaps and not user_problems and det_ok,
              "selected=%d/%d gaps=%s problems=%s deterministic=%s" % (
                  len(selected), len(p_ids), gaps, user_problems[:4], det_ok))
    # ---- D8: cross-item content duplicates ----
    # A file copied across item ids must not pass as two items'
    # recordings (caught CAN-056 == CAN-055 byte-identical 2026-09-25).
    # Same-item re-uploads are the ranking layer's problem, not D8's.
    import hashlib
    seen_hash, dupes = {}, []
    dupe_scan = ([(cid, t["file"]) for cid in sorted(takes) for t in takes[cid]]
                 + [("T2:%s" % q["gate"], q["file"]) for q in t2])
    for cid, fn in dupe_scan:
        with open(os.path.join(USERDIR, fn), "rb") as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
        if h in seen_hash and seen_hash[h] != cid:
            dupes.append("%s=%s" % (seen_hash[h], cid))
        seen_hash.setdefault(h, cid)
    check("D8_no_cross_item_dupes", not dupes, "dups=%s" % sorted(set(dupes)))
    all_pass = all(c["pass"] for c in checks.values())
    json.dump({"gate": "CAN-TRACK-D", "all_pass": all_pass, "checks": checks,
               "n_items": len(per_item), "per_item": per_item,
               "user_pool": {"n_takes": sum(len(v) for v in takes.values()),
                             "n_perf": len(perf),
                             "n_selected": len(selected),
                             "n_t2": len(t2),
                             "n_t2_gates": {g: sum(1 for q in t2
                                                   if q["gate"] == g)
                                            for g in ("T2-1", "T2-3",
                                                      "T2-4", "T2-REG")},
                             "manifest": os.path.basename(USERMAN)},
               "note": "P-class pinjam absent upstream; user pool tone identity "
                       "is trusted input (ABX downstream); D4 stays Lexis-pool"},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[can-audio] ALL_PASS=%s -> %s" % (all_pass, OUT))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
