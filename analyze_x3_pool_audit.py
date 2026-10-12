# -*- coding: utf-8 -*-
"""analyze_x3_pool_audit: pre-signature audit of the X3 phase-1 real-corpus
pool (B-b-06 target-singer Cantonese singing, Clips-Lyrics SOFA TextGrids).

Owner ruling 2026-10-10 (expand-then-sign) + X3 proposal rev 2 section 2.1:
per-onset consonant counts (focus /s/), song-level independence / duplicate
segment check, alignment-confidence distribution (overall + /s/-bearing
clips), and hold-out feasibility under the song-disjoint rule
(seed 20261010; reference cap 400 / hold-out cap 100 = upper bounds).
Writes analyze_x3_pool_audit_out.json. No M1-M5 metric computation (that is
the X3 run itself, which stays LOCKED).
"""
import csv
import glob
import json
import os
import random
import re
import statistics
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
# Pool relocated 2026-10-13: the B-b-06 Cantonese pool moved from
# D:\Docs\Clips-Lyrics to D:\Docs\CLS (lyric-confirm expansion + SOFA
# re-alignment, 576 -> 1657 TextGrids). Old path kept as fallback.
LY = r"D:\Docs\CLS"
if not os.path.isdir(LY):
    LY = r"D:\Docs\Clips-Lyrics"
OUT = os.path.join(BASE, "analyze_x3_pool_audit_out.json")
SEED = 20261010
REF_CAP = 400          # upper bound, not a minimum (owner ruling)
HOLD_CAP = 100         # upper bound
CTX_MIN = 2            # >=2 labelled phonemes on each side (X3 item 1)
S_TOKEN = "s"          # fricative /s/ as it appears in the phones tier

AP = {"AP", "SP", "", "sil", "silence", "pau"}
RX = re.compile(
    r'xmin = ([0-9.eE+-]+)\s*\n\s*xmax = ([0-9.eE+-]+)\s*\n'
    r'\s*text = "([^"]*)"')


def parse_tiers(path):
    txt = open(path, encoding="utf-8", errors="replace").read()
    out = {}
    for tier in ("words", "phones"):
        i = txt.find('name = "%s"' % tier)
        if i < 0:
            out[tier] = []
            continue
        j = txt.find("item [3]", i)
        seg = txt[i:j if j > 0 else len(txt)]
        out[tier] = [(float(a), float(b), t) for a, b, t in RX.findall(seg)]
    return out["words"], out["phones"]


def load_confidences():
    conf = {}
    for fp in glob.glob(os.path.join(LY, "*", "alignment", "confidence.csv")):
        song = os.path.basename(os.path.dirname(os.path.dirname(fp)))
        with open(fp, encoding="utf-8-sig", errors="replace") as f:
            for row in csv.DictReader(f):
                name = (row.get("name") or "").strip()
                try:
                    conf[name] = float(row["confidence"])
                except (KeyError, TypeError, ValueError):
                    pass
    return conf


def pct(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    k = (len(s) - 1) * p / 100.0
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def song_disjoint_split(song_tokens, seed=SEED, hold_cap=HOLD_CAP,
                        ref_cap=REF_CAP):
    """Seeded song-disjoint split: hold-out ~25% of tokens (<=hold_cap),
    reference filled greedily up to ref_cap (upper bounds, owner ruling);
    leftover songs recorded as unused pool — caps are never exceeded."""
    songs = sorted(song_tokens)
    total = sum(song_tokens.values())
    hold_target = min(hold_cap, max(20, int(0.25 * total)), max(1, total - 1))
    rng = random.Random(seed)
    rng.shuffle(songs)
    hold, n_hold = [], 0
    rest = []
    for s in songs:
        t = song_tokens[s]
        if n_hold < hold_target and n_hold + t <= hold_cap:
            hold.append(s)
            n_hold += t
        else:
            rest.append(s)
    ref, n_ref = [], 0
    for s in rest:
        t = song_tokens[s]
        if n_ref + t <= ref_cap:
            ref.append(s)
            n_ref += t
    unused = [s for s in rest if s not in set(ref)]
    # keep the reference split non-trivial: if greedy left it empty, take
    # the smallest hold-out song back (only for pathologically small pools)
    if not ref and hold:
        s = min(hold, key=lambda x: song_tokens[x])
        hold.remove(s)
        ref.append(s)
        n_hold -= song_tokens[s]
        n_ref += song_tokens[s]
    return {
        "holdout_target_tokens": int(hold_target),
        "holdout_songs": sorted(hold),
        "reference_songs": sorted(ref),
        "holdout_tokens": int(sum(song_tokens[s] for s in hold)),
        "reference_tokens": int(sum(song_tokens[s] for s in ref)),
        "pool_unused_songs": sorted(unused),
        "pool_unused_tokens": int(sum(song_tokens[s] for s in unused)),
        "disjoint": not (set(hold) & set(ref)) and not (set(hold) & set(unused))
                    and not (set(ref) & set(unused)),
        "covers_all_tokens": n_hold + n_ref
                             + sum(song_tokens[s] for s in unused) == total,
    }


def main():
    tgs = sorted(glob.glob(os.path.join(LY, "*", "alignment", "*.TextGrid")))
    conf_all = load_confidences()

    inv = Counter()
    onset_inv = Counter()
    song_tokens = defaultdict(int)      # song -> /s/ tokens (selection-rule pass)
    song_tokens_raw = defaultdict(int)  # song -> raw /s/ phones
    per_clip = {}
    s_bearing_clips = set()
    tokens = []            # every /s/ occurrence with context info
    unparsed = []
    word_seq_by_clip = {}
    phones_by_clip = {}

    for p in tgs:
        clip = os.path.basename(p)[:-len(".TextGrid")]
        song = os.path.basename(os.path.dirname(os.path.dirname(p)))
        words, phones = parse_tiers(p)
        if not phones:
            unparsed.append(clip)
            continue
        real = [(a, b, t) for a, b, t in phones if t not in AP]
        inv.update(t for _, _, t in real)
        phones_by_clip[clip] = [t for _, _, t in phones]
        word_seq_by_clip[clip] = tuple(t for _, _, t in words if t not in AP)
        # onset map: first non-AP phone of each word interval
        onset_of = {}
        for a, b, t in real:
            mid = 0.5 * (a + b)
            wi = max(range(len(words)),
                     key=lambda i: min(words[i][1], b) - max(words[i][0], a))
            onset_of.setdefault(wi, t)
        for t in onset_of.values():
            onset_inv[t] += 1
        seq = [t for _, _, t in phones]
        for i, t in enumerate(seq):
            if t != S_TOKEN:
                continue
            song_tokens_raw[song] += 1
            left = [x for x in seq[:i] if x not in AP]
            right = [x for x in seq[i + 1:] if x not in AP]
            ok = len(left) >= CTX_MIN and len(right) >= CTX_MIN
            tokens.append({
                "clip": clip, "song": song, "idx": i,
                "left": left[-CTX_MIN:], "right": right[:CTX_MIN],
                "ctx_ok": ok,
                "xmin": phones[i][0], "xmax": phones[i][1],
            })
            if ok:
                song_tokens[song] += 1
                s_bearing_clips.add(clip)
        per_clip[clip] = {"song": song, "n_phones": len(real),
                          "confidence": conf_all.get(clip)}

    # ---- selection-rule yield ----
    n_s_raw = len(tokens)
    n_s_ok = sum(1 for t in tokens if t["ctx_ok"])
    n_s_fail = n_s_raw - n_s_ok

    # ---- duplicates / independence ----
    wsongs = defaultdict(list)
    for clip, ws in word_seq_by_clip.items():
        if ws:
            wsongs[(clip.split("_")[0], ws)].append(clip)
    dup_within_song = {f"{k[0]}|{' '.join(k[1])[:40]}": v
                       for k, v in wsongs.items() if len(v) > 1}
    ph_key = defaultdict(list)
    for clip, ps in phones_by_clip.items():
        if ps:
            ph_key[tuple(ps)].append(clip)
    dup_phone_seq = {"".join(k)[:60]: v for k, v in ph_key.items()
                     if len(v) > 1}

    # ---- confidence distribution ----
    def conf_stats(vals):
        if not vals:
            return None
        return {
            "n": len(vals),
            "min": round(min(vals), 4),
            "p50": round(pct(vals, 50), 4),
            "p90": round(pct(vals, 90), 4),
            "max": round(max(vals), 4),
            "mean": round(statistics.mean(vals), 4),
            "n_lt_0.45": sum(v < 0.45 for v in vals),
            "n_lt_0.55": sum(v < 0.55 for v in vals),
            "n_ge_0.6": sum(v >= 0.6 for v in vals),
            "n_ge_0.7": sum(v >= 0.7 for v in vals),
        }

    conf_vals = [c for c in conf_all.values()]
    conf_s_vals = [conf_all[c] for c in sorted(s_bearing_clips)
                   if c in conf_all]

    # ---- hold-out feasibility ----
    split = song_disjoint_split(dict(song_tokens)) if song_tokens else None
    songs_with_ok = len(song_tokens)
    max_song = max(song_tokens.values()) if song_tokens else 0
    feasible = bool(
        split and n_s_ok > 0
        and split["disjoint"]
        and split["holdout_tokens"] <= HOLD_CAP
        and split["reference_tokens"] <= REF_CAP
        and split["holdout_tokens"] > 0
        and split["reference_tokens"] > 0
    )

    checks = {
        "pool_has_tokens": n_s_ok > 0,
        "context_rule_yield_nonzero": n_s_ok > 0,
        "song_disjoint_split_exists": bool(split and split["disjoint"]),
        "holdout_cap_respected": bool(split and split["holdout_tokens"] <= HOLD_CAP),
        "reference_cap_respected": bool(split and split["reference_tokens"] <= REF_CAP),
        "both_splits_nonempty": bool(split and split["holdout_tokens"] > 0
                                     and split["reference_tokens"] > 0),
    }

    out = {
        "component": "X3 phase-1 real-corpus pool pre-signature audit "
                     "(B-b-06 target-singer Cantonese singing)",
        "source": LY.replace("\\", "/") + " */alignment/*.TextGrid "
                  "(SOFA Cantonese, cv19 dict; pool relocated + expanded "
                  "2026-10-11..12, prior audit kept as "
                  "analyze_x3_pool_audit_out_r1_576tg.json)",
        "seed": SEED,
        "caps_note": "reference 400 / hold-out 100 are UPPER BOUNDS, "
                     "not minimums (owner ruling 2026-10-10)",
        "textgrids": len(tgs),
        "unparsed": unparsed,
        "n_clips_parsed": len(per_clip),
        "n_songs": len({c["song"] for c in per_clip.values()}),
        "total_real_phones": int(sum(inv.values())),
        "phone_inventory_top": dict(inv.most_common(15)),
        "onset_inventory": dict(onset_inv.most_common()),
        "s_tokens": {
            "raw": n_s_raw,
            "ctx_rule_pass": n_s_ok,
            "ctx_rule_fail": n_s_fail,
            "ctx_rule": f">={CTX_MIN} labelled non-AP/SP phonemes each side",
            "per_song_raw": dict(sorted(song_tokens_raw.items())),
            "per_song_pass": dict(sorted(song_tokens.items())),
            "songs_with_passing_tokens": songs_with_ok,
            "max_tokens_in_one_song": int(max_song),
            "bearing_clips": len(s_bearing_clips),
        },
        "independence": {
            "dup_wordseq_within_song_groups": len(dup_within_song),
            "dup_wordseq_examples": dict(list(dup_within_song.items())[:8]),
            "dup_phone_seq_groups": len(dup_phone_seq),
            "dup_phone_seq_examples": dict(list(dup_phone_seq.items())[:8]),
            "note": "same-song clips are correlated by design; the X3 "
                    "hold-out split is song-disjoint (never splits a song)",
        },
        "confidence": {
            "overall": conf_stats(conf_vals),
            "s_bearing_clips": conf_stats(conf_s_vals),
            "note": "SOFA confidence min_confidence=0.45 pipeline gate; "
                    "low-confidence clips flagged for the X3 INSTRUMENT branch",
        },
        "holdout_split_sim": split,
        "checks": checks,
        "verdict": "FEASIBLE" if feasible else "REVIEW_NEEDED",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print(f"[x3pool] {len(tgs)} TextGrids / {len(per_clip)} parsed / "
          f"/s/ raw {n_s_raw} pass {n_s_ok} fail {n_s_fail} across "
          f"{songs_with_ok} songs")
    if split:
        print(f"[x3pool] song-disjoint split (seed {SEED}): holdout "
              f"{split['holdout_tokens']} tok / {len(split['holdout_songs'])} "
              f"songs; reference {split['reference_tokens']} tok / "
              f"{len(split['reference_songs'])} songs; disjoint="
              f"{split['disjoint']}")
    print(f"[x3pool] verdict: {out['verdict']}  -> {OUT}")


if __name__ == "__main__":
    main()
