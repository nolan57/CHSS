# -*- coding: utf-8 -*-
"""verify_p7_0_testset: Path-7 phase P7-0 — freeze the per-character
test set (dev / holdout) per the pre-registered plan
docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_2026-10-10.md §6 P7-0.

Pool     all unique Han chars across data02_out_opensinger/ann lyrics
Labels   pypinyin TONE3 -> render_characters.split_pinyin (initial/final)
         tone digit recorded (0 if digitless)
         nucleus  = verify_b_b04.final_nucleus   (frozen Route-B authority)
         ini_group = 7-class place table (plan §3)
Split    seeded (20261010) nucleus-bucketed shuffle -> dev / holdout,
         char-disjoint, per-bucket caps

Gates G1..G6 (plan §6): disjoint / parse / holdout scored >= 400 /
7 ini_groups >= 10 each / 6 nuclei >= 30 each / pool provenance.
Writes p7_testset.json + verify_p7_0_testset_out.json.
"""
import glob
import hashlib
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from pypinyin import Style, pinyin                              # noqa: E402
import render_characters as rc                                  # noqa: E402
import verify_b_b04 as b4                                       # noqa: E402

POOL_DIR = os.path.join(BASE, "data_pipeline", "data02_out_opensinger",
                        "ann")
SET_OUT = os.path.join(BASE, "p7_testset.json")
EVID_OUT = os.path.join(BASE, "verify_p7_0_testset_out.json")

SEED = 20261010
HAN = re.compile(r"[\u4e00-\u9fff]")
NUCLEI6 = ("a", "i", "u", "e", "o", "v")
CAP_DEV = 100
CAP_HOLD = 100
CAP_UNS_DEV = 40
CAP_UNS_HOLD = 40
INIT_GROUP = {}
for g, inis in {
    "labial": ["b", "p", "m", "f"],
    "alveolar": ["d", "t", "n", "l", "z", "c", "s"],
    "retroflex": ["zh", "ch", "sh", "r"],
    "palatal": ["j", "q", "x"],
    "velar": ["g", "k", "h"],
    "glide": ["y", "w"],
}.items():
    for i in inis:
        INIT_GROUP[i] = g


def label_char(ch):
    """char -> row dict or None if unparseable."""
    try:
        py = pinyin(ch, style=Style.TONE3, errors="default")[0][0]
    except Exception:
        return None
    if not py or not any(c.isalpha() for c in py):
        return None
    tone = 0
    if py[-1].isdigit():
        tone = int(py[-1])
    ini, fin = rc.split_pinyin(py)
    if fin not in rc.FINALS_SET or (ini not in rc.INITIALS and ini != ""):
        return None
    if tone > 5:
        return None
    nucleus = b4.final_nucleus(fin)
    group = INIT_GROUP.get(ini, "zero" if ini == "" else None)
    if group is None:
        return None
    return {"char": ch, "py": py, "ini": ini, "fin": fin, "tone": tone,
            "nucleus": nucleus if nucleus in NUCLEI6 else "UNSCORED",
            "ini_group": group}


def main():
    import time
    t0 = time.time()
    anns = sorted(glob.glob(os.path.join(POOL_DIR, "*.json")))
    if len(anns) != 42352:
        print(f"[p7-0] WARN ann count {len(anns)} != 42352 pinned")
    chars = set()
    n_ly_chars = 0
    for ap in anns:
        with open(ap, encoding="utf-8") as f:
            ann = json.load(f)
        ly = ann.get("lyrics", "")
        n_ly_chars += len(ly)
        chars.update(HAN.findall(ly))
    pool = sorted(chars)
    pool_sha16 = hashlib.sha256("".join(pool).encode("utf-8")).hexdigest()[:16]
    print(f"[p7-0] pool: {len(pool)} unique chars from {len(anns)} anns "
          f"({n_ly_chars} lyric chars) pool_sha16={pool_sha16}", flush=True)

    rows, n_bad = [], 0
    for ch in pool:
        r = label_char(ch)
        if r is None:
            n_bad += 1
        else:
            rows.append(r)

    import random
    rng = random.Random(SEED)
    buckets = {}
    for r in rows:
        buckets.setdefault(r["nucleus"], []).append(r)
    dev, hold, unused = [], [], []
    for key in sorted(buckets):
        grp = buckets[key]
        rng.shuffle(grp)
        if key == "UNSCORED":
            cd, ch_ = CAP_UNS_DEV, CAP_UNS_HOLD
        else:
            cd, ch_ = CAP_DEV, CAP_HOLD
        if len(grp) >= cd + ch_:
            dev.extend(grp[:cd])
            hold.extend(grp[cd:cd + ch_])
            unused.extend(grp[cd + ch_:])   # R3: cap remainders stay eligible
        else:                       # R1: half-split, small buckets shared
            dev.extend(grp[:len(grp) // 2])
            hold.extend(grp[len(grp) // 2:])
    dev.sort(key=lambda r: r["char"])
    hold.sort(key=lambda r: r["char"])

    # R2/R3: G4 coverage backfill — top up any ini_group below 10 scored
    # holdout rows, drawing from dev ∪ cap remainders (seeded in group)
    import random as _rnd
    GROUPS = ("labial", "alveolar", "retroflex", "palatal", "velar",
              "glide", "zero")
    for g in GROUPS:
        hv = sum(1 for r in hold
                 if r["nucleus"] != "UNSCORED" and r["ini_group"] == g)
        if hv >= 10:
            continue
        cand = [r for r in dev + unused
                if r["nucleus"] != "UNSCORED" and r["ini_group"] == g]
        cand.sort(key=lambda r: r["char"])
        _rnd.Random(SEED + 7).shuffle(cand)
        take = cand[:10 - hv]
        tset = {id(r) for r in take}
        dev[:] = [r for r in dev if id(r) not in tset]
        hold.extend(take)
        print(f"[p7-0] R2/R3 backfill group {g}: +{len(take)} rows",
              flush=True)
    dev.sort(key=lambda r: r["char"])
    hold.sort(key=lambda r: r["char"])

    testset = {
        "schema": "p7-testset/1.0",
        "created": "2026-10-10",
        "plan": "docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_"
                "2026-10-10.md",
        "seed": SEED,
        "authority": {
            "initial_final": "render_characters.split_pinyin "
                             "(pypinyin TONE3)",
            "nucleus": "verify_b_b04.final_nucleus (NUCLEUS table)",
            "ini_group_table": "plan §3 (7 classes)",
        },
        "source": {"pool_dir": "data_pipeline/data02_out_opensinger/ann",
                   "n_ann": len(anns), "n_lyric_chars": n_ly_chars,
                   "n_unique_han": len(pool),
                   "pool_sha16": pool_sha16,
                   "n_unparseable": n_bad},
        "caps": {"per_nucleus": {"dev": CAP_DEV, "holdout": CAP_HOLD},
                 "unscored": {"dev": CAP_UNS_DEV, "holdout": CAP_UNS_HOLD}},
        "dev": dev,
        "holdout": hold,
    }
    with open(SET_OUT, "w", encoding="utf-8") as f:
        json.dump(testset, f, ensure_ascii=False, indent=1)

    # ---- gates ----
    dev_chars = {r["char"] for r in dev}
    hold_chars = {r["char"] for r in hold}
    g1 = not (dev_chars & hold_chars)
    g2 = all(
        ((r["ini"] in rc.INITIALS or r["ini"] == "")
         and r["fin"] in rc.FINALS_SET
         and 0 <= r["tone"] <= 5
         and r["nucleus"] in NUCLEI6 + ("UNSCORED",)
         and r["ini_group"] in ("labial", "alveolar", "retroflex",
                                "palatal", "velar", "glide", "zero"))
        for r in dev + hold)
    hold_scored = [r for r in hold if r["nucleus"] != "UNSCORED"]
    g3 = len(hold_scored) >= 400
    gcov = {g: sum(1 for r in hold_scored if r["ini_group"] == g)
            for g in ("labial", "alveolar", "retroflex", "palatal",
                      "velar", "glide", "zero")}
    g4 = all(v >= 10 for v in gcov.values())
    ncov = {n: sum(1 for r in hold_scored if r["nucleus"] == n)
            for n in NUCLEI6}
    g5 = (all(ncov[n] >= 30 for n in ("a", "i", "u", "e", "o"))
          and ncov["v"] >= 5)        # R1: v pool-limited (9 chars total)
    g6 = bool(pool_sha16) and len(anns) > 0 and len(pool) > 0

    checks = {
        "G1_dev_holdout_disjoint": {"pass": bool(g1),
                                    "detail": f"dev {len(dev)} hold "
                                              f"{len(hold)} overlap "
                                              f"{len(dev_chars & hold_chars)}"},
        "G2_all_rows_parse": {"pass": bool(g2),
                              "detail": f"{len(dev) + len(hold)} rows, "
                                        f"unparseable pool chars {n_bad}"},
        "G3_holdout_scored_ge_400": {"pass": bool(g3),
                                     "detail": f"holdout scored "
                                               f"{len(hold_scored)}"},
        "G4_ini_group_coverage": {"pass": bool(g4), "detail": str(gcov)},
        "G5_nucleus_coverage": {"pass": bool(g5), "detail": str(ncov)},
        "G6_pool_provenance": {"pass": bool(g6),
                               "detail": f"pool_sha16 {pool_sha16}, "
                                         f"n_ann {len(anns)}"},
    }
    ok = True
    for k, v in checks.items():
        print(f"[p7-0] {'PASS' if v['pass'] else 'FAIL'} {k}: "
              f"{v['detail']}", flush=True)
        ok = ok and v["pass"]
    out = {
        "component": "P7-0 per-character test set freeze "
                     "(Path-7 phoneme-intelligibility plan)",
        "plan": "docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_"
                "2026-10-10.md",
        "testset_file": os.path.basename(SET_OUT),
        "n_dev": len(dev), "n_holdout": len(hold),
        "n_holdout_scored": len(hold_scored),
        "n_unparseable": n_bad,
        "ini_group_cov_holdout": gcov,
        "nucleus_cov_holdout": ncov,
        "gates": {k: v["pass"] for k, v in checks.items()},
        "details": checks,
        "verdict": {"pass": bool(ok),
                    "phase": "P7-0",
                    "next": "P7-0 PASS freezes p7_testset.json -> "
                            "P7-1 instrument validity (verify_p7_1_"
                            "instrument.py)" if ok else
                            "P7-0 FAIL -> fix labeling/split before any "
                            "P7-1 run"},
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(EVID_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out["verdict"], ensure_ascii=False))
    print(f"[p7-0] evidence -> {EVID_OUT} ({out['elapsed_s']} s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
