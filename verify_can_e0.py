"""G-CAN-01: Jyutping compiler correctness (E0 evidence).

Gates (zero logic errors over the full lexicon + record script):
  G1 all lexicon syllables parse (tone 1-6, known onset/rime),
  G2 checkedness consistency (stop coda <=> entering 7/8/9;
      stop + tone 2/4/5 flagged pinjam, never an error),
  G3 nasal flags (-m/-n/-ng) + syllabic m/ng handling,
  G4 duration classes (CHECKED/LONG/SHORT/SYLLABIC/NEUTRAL),
  G5 record-script 62 items compile; script class matches the
      compiler's own derivation (T/C/N/L/S/P self-consistency),
  G6 determinism (two runs, identical bytes).
Writes can_e0_out.json (gate evidence, committed).
"""
import hashlib
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import can_jyutping as E0  # noqa: E402

OUT = os.path.join(BASE, "can_e0_out.json")
REC = os.path.join(BASE, "can_record_script.json")

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[can-e0] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def main():
    recs = {}
    errors = []
    for syl in E0.load_lexicon_syllables():
        try:
            recs[syl] = E0.compile_syllable(syl)
        except ValueError as e:  # noqa: BLE001
            errors.append(str(e))
    check("G1_all_parse", not errors, "n=%d errors=%d" % (len(recs), len(errors)))

    bad2, pinjam_n = [], 0
    for syl, r in recs.items():
        t, c = r["tone"], r["checkedness"]
        if c["stop_coda"]:
            if t["written"] in "136":
                if t["canonical"] != {"1": "7", "3": "8", "6": "9"}[t["written"]]:
                    bad2.append(syl)
            elif not t["pinjam_variant"]:
                bad2.append(syl)
            else:
                pinjam_n += 1
        elif t["canonical"] != t["written"] or t["pinjam_variant"]:
            bad2.append(syl)
    check("G2_checkedness", not bad2, "bad=%d pinjam=%d" % (len(bad2), pinjam_n))

    bad3 = [s for s, r in recs.items()
            if (r["nasality"]["nasal_coda"] !=
                (r["segment"]["rime"][-1:] in ("m", "n") or
                 r["segment"]["rime"].endswith("ng")) and not r["segment"]["syllabic"])
            or (r["segment"]["syllabic"] and
                ("OPEN" not in r["velum"]["states"] or
                 r["segment"]["onset"] != "SYLLABIC"))]
    check("G3_nasal_syllabic", not bad3, "bad=%d" % len(bad3))

    bad4 = []
    for s, r in recs.items():
        want = ("CHECKED" if r["checkedness"]["stop_coda"]
                else "SYLLABIC" if r["segment"]["syllabic"]
                else "LONG" if (r["segment"]["rime"].startswith("aa") or
                                r["segment"]["rime"] in ("oeng", "eoi"))
                else None)
        if want and r["duration"]["class"] != want:
            bad4.append(s)
    check("G4_duration", not bad4, "bad=%d" % len(bad4))

    script = json.load(open(REC, encoding="utf-8"))["items"]
    bad5 = []
    for it in script:
        try:
            r = E0.compile_syllable(it["jyutping"])
        except ValueError:
            bad5.append(it["id"] + ":parse")
            continue
        cls = it["class"]
        bicon = ((cls in ("C", "P")) == r["checkedness"]["stop_coda"] and
                 (cls == "N") == r["nasality"]["nasal_coda"] and
                 (cls == "S") == r["segment"]["syllabic"] and
                 (cls == "P") == r["tone"]["pinjam_variant"])
        if cls == "L":
            ok = bicon and r["duration"]["class"] in ("LONG", "SHORT")
        elif cls == "T":
            ok = bicon and not r["tone"]["pinjam_variant"]
        else:
            ok = bicon
        if not ok:
            bad5.append(it["id"] + ":" + it["jyutping"])
    check("G5_script_consistency", not bad5, "bad=%s" % bad5[:6])

    E0.main()
    h1 = hashlib.sha256(open(E0.GESTURE_OUT, "rb").read()).hexdigest()
    E0.main()
    h2 = hashlib.sha256(open(E0.GESTURE_OUT, "rb").read()).hexdigest()
    check("G6_determinism", h1 == h2, h1[:16])

    all_pass = all(c["pass"] for c in checks.values())
    json.dump({"gate": "G-CAN-01", "all_pass": all_pass, "checks": checks,
               "n_syllables": len(recs), "gesture_sha16": h1[:16],
               "tone_targets_version": E0.TONE_TARGETS_VERSION},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[can-e0] ALL_PASS=%s -> %s" % (all_pass, OUT))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
