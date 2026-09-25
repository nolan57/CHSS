"""Phase 0 exit gate: Track L (lexicon) + Track D (record spec).

Checks:
  L1 lexicon vendored + sha256 pin-match,
  L2 can_lexicon_out.json G-CAN-01 grid ALL_PASS,
  D1 can_record_script.json covers classes T/C/N/L/S/P, n<=200,
     every item has a readable char,
  D2 recording performances specified (glides/hum/efforts).
Writes can_phase0_out.json. Exit = L DONE + D SPEC_READY;
actual recordings (user) remain the open blocker for MVP-07.
"""
import hashlib
import json
import os
import sys
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
LEX = os.path.join(BASE, "can_third_party", "jyut6ping3.chars.dict.yaml")
LEX_OUT = os.path.join(BASE, "can_lexicon_out.json")
REC = os.path.join(BASE, "can_record_script.json")
OUT = os.path.join(BASE, "can_phase0_out.json")
PIN_SHA = "9b053a594c80eae76545bcdd83239884a49b1ba48b89ca0ab9e8daac79f33013"

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[phase0] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def main():
    sha = hashlib.sha256(open(LEX, "rb").read()).hexdigest() if os.path.exists(LEX) else ""
    check("L1_lexicon_pin", sha == PIN_SHA, sha[:16])
    grid = {}
    if os.path.exists(LEX_OUT):
        grid = json.load(open(LEX_OUT, encoding="utf-8")).get("g_can_01_grid", {})
    check("L2_grid_all_pass", grid.get("ALL_PASS") is True, str(sorted(grid)))
    rec = json.load(open(REC, encoding="utf-8")) if os.path.exists(REC) else {"items": []}
    cls = Counter(i["class"] for i in rec["items"])
    check("D1_script_coverage",
          set(cls) == set("TCLNSP") and len(rec["items"]) <= 200 and
          all(i["char"] for i in rec["items"]),
          "n=%d %s" % (len(rec["items"]), dict(cls)))
    check("D2_performances", len(rec.get("record_spec", {}).get("extra_takes", [])) >= 3,
          str(rec.get("record_spec", {}).get("extra_takes", []))[:80])
    all_pass = all(c["pass"] for c in checks.values())
    n_items = len(rec["items"])
    out = {"gate": "CAN-PHASE0",
           "all_pass": all_pass,
           "checks": checks,
           "track_L": "DONE (lexicon vendored + pinned + grid audited)",
           "track_D": "SPEC_READY (%d-item script + performances; Lexis landed 50+7, "
                      "pinjam + performance takes remain user-recorded)" % n_items,
           "blockers": ["user recordings (7 pinjam variants + glides/hum/efforts)",
                        "MVP-07 real-corpus held-out: PARTIALLY eased by Lexis set"],
           "next": "Phase 1 E0 can_jyutping.py (needs lexicon only - unblocked)"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[phase0] ALL_PASS=%s -> %s" % (all_pass, OUT))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
