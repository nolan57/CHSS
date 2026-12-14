# -*- coding: utf-8 -*-
"""SRC-2026-12 Phase 1 harness -- S1.1 held-out freeze (and later S1.4 activation).

Authority:
  * docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2, APPROVED)
    s3.2 (SRC-B = per-cycle closure / energy envelope, single mechanism),
    s3.3 (held-out list frozen BEFORE any arm render), s5.2 (serial timing)
  * docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md
    S1.1 (held-out freeze), S1.4 (activate only inside the measurement harness)

What this file does NOW (S1.1):
  Builds the SRC-B evaluation battery -- the stimuli that will be rendered
  for A/B listening and for the registered machine gates -- and freezes it
  into ``src_b_heldout_out.json`` before any arm render exists.

Why a freeze at all when SRC-B has no fitted parameters:
  The arm has no corpus fit (DR s3.2, s3.3), so the usual "train/test split"
  does not apply. What still has to be protected is *evaluation* integrity:
  the stimulus set and the decision rule are fixed first, and a REJECT closes
  the hypothesis instead of triggering a re-tune on the same items. The file
  therefore records the battery, the decision rule, and a payload hash.

Usage:
  python -X utf8 src_b_harness.py --freeze-heldout   # write the freeze
  python -X utf8 src_b_harness.py --check-healdout   # (typo-safe alias)
  python -X utf8 src_b_harness.py --check-heldout    # verify no drift

The battery is declarative: it names syllable scripts and the Phase-B word
sequences; it does not render. Rendering (S1.4+) must consume this file.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "src_b_heldout_out.json"
PCF1 = ROOT / "pcf1_canonical_phonemes.json"

EXPERIMENT_IDENTITY = "SRC-2026-12"
PHASE = "Phase 1 -- SRC-B (temporal structure only)"
SAMPLE_RATE = 44100

#: The 7 registered Phase-B sequences (DR-2 s12 / dr2_v0_ablation.py SEQS).
#: 爸侶再 stays excluded: 再 (zoi) is not in the certified PCF1 set.
PHASE_B = [
    ("回拋兆", ["ui", "aau", "iu"]),
    ("回拋侶", ["ui", "aau", "eoi"]),
    ("得不拋", ["e", "u", "aau"]),
    ("回做侶", ["ui", "ou", "eoi"]),
    ("兆不地", ["iu", "u", "i"]),
    ("回波不", ["ui", "o", "u"]),
    ("地拋做", ["i", "aau", "ou"]),
]
PHASE_B_F0 = 385.0
PHASE_B_UNIT_MS = 450.0
PHASE_B_TRANS_MS = 60.0

VOWELS = ["a", "i", "u", "e", "o"]
REGISTERS = [220.0, 340.0, 480.0]        # low / production base / high
TONES = [1, 2, 3, 4, 5, 6]
CODA_BASE = 340.0
EXTREME_BASE = [160.0, 520.0]

#: The decision rule frozen with the battery (owner-verdict era).
DECISION_RULE = {
    "authority": "PERCEPTUAL AUTHORITY (DECISION_LOG 2026-12-06) -- the owner "
                "listens and decides; no N rule",
    "verdicts": ["ACCEPT", "REJECT", "UNDECIDED"],
    "record_fields": [
        "question (SRC-A vs SRC-B, stimulus ids)",
        "level: matched | not matched",
        "verdict + date",
        "SIGNAL gates that inverted (reported, not vetoing)",
    ],
    "single_pass": "one owner listening pass per frozen battery; a REJECT "
                   "closes LF_TEMPORAL_STRUCTURE_DEFICIT for this arm instead "
                   "of triggering a depth re-tune on the same items",
    "allowed_before_the_pass": [
        "bug fixes that restore the arm to its registered parameterisation",
    ],
    "not_allowed": [
        "re-tuning depth/rate parameters after hearing the frozen items",
        "dropping items whose result is inconvenient",
        "quoting a proxy that inverted against the listener (G-SRC-12)",
    ],
}

NO_FIT_STATEMENT = (
    "SRC-B fits no parameter to any audio (DR s3.2/s3.3). The envelope depths "
    "and rates are registered constants in differentiable/source_arms_temporal.py, "
    "chosen from vocal-fold/pressure coupling reasoning, not from this battery. "
    "The battery is therefore an evaluation set, not a held-out split of a fit; "
    "the freeze protects evaluation integrity (no re-tune on heard items)."
)


def _sentence(bid, group, onset, final, tone, base_f0, coda=None, notes=""):
    syl = {"onset": onset, "final": final, "tone": int(tone), "coda": coda}
    return {
        "id": bid,
        "group": group,
        "kind": "sentence",
        "syllables": [syl],
        "base_f0": float(base_f0),
        "sample_rate": SAMPLE_RATE,
        "notes": notes,
    }


def build_battery():
    items = []

    # --- register x vowel: 15 items (tone 1 = near-level, so the arm's slow
    #     effort envelope is what has to carry the difference) --------------
    for base in REGISTERS:
        for v in VOWELS:
            items.append(_sentence(
                "RV-%d-%s" % (int(base), v), "register_vowel",
                "m", v, 1, base,
                notes="isolates vowel identity and register; level tone"))

    # --- six tones: 12 items (2 vowels) -----------------------------------
    for v in ("a", "i"):
        for tone in TONES:
            items.append(_sentence(
                "T%d-%s" % (tone, v), "tone", "m", v, tone, 340.0,
                notes="Cantonese tone contour on a sustained final"))

    # --- codas: 4 items ----------------------------------------------------
    for coda in (None, "m", "n", "ŋ"):
        items.append(_sentence(
            "C-%s" % (coda or "none"), "coda", "m", "a", 1, CODA_BASE,
            coda=coda, notes="coda inventory on /a/"))

    # --- register extremes: 2 items ---------------------------------------
    for base in EXTREME_BASE:
        items.append(_sentence(
            "RE-%d" % int(base), "register_extreme", "m", "a", 1, base,
            notes="low/high edge of the registered register range"))

    # --- the 7 registered Phase-B sequences (S1.10 set) -------------------
    for i, (chars, finals) in enumerate(PHASE_B):
        items.append({
            "id": "PB-%d-%s" % (i, chars),
            "group": "phase_b_sequence",
            "kind": "phase_b_sequence",
            "chars": chars,
            "finals": finals,
            "unit_ms": PHASE_B_UNIT_MS,
            "transition_ms": PHASE_B_TRANS_MS,
            "f0_mode": "constant",
            "f0_hz": PHASE_B_F0,
            "sample_rate": SAMPLE_RATE,
            "notes": "DR-2 s12 P2 harness (constant F0, 3 vowel units, no "
                     "onset/coda) -- the material that produced the "
                     "'uniform sustained vowel' percept",
        })

    return items


def battery_sha256(battery) -> str:
    blob = json.dumps(battery, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _payload():
    battery = build_battery()
    groups = {}
    for it in battery:
        groups[it["group"]] = groups.get(it["group"], 0) + 1
    return battery, {
        "schema": 1,
        "gate": "src_b_heldout_freeze (S1.1)",
        "experiment_identity": EXPERIMENT_IDENTITY,
        "phase": PHASE,
        "dr": "docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2)",
        "checklist": "docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md S1.1",
        "no_fit_statement": NO_FIT_STATEMENT,
        "decision_rule": DECISION_RULE,
        "n_items": len(battery),
        "groups": groups,
        "battery_sha256": battery_sha256(battery),
        "geometry_source": {
            "pcf1": str(PCF1.name),
            "pcf1_sha256": _file_sha256(PCF1) if PCF1.exists() else None,
        },
        "harness_sha256": _file_sha256(Path(__file__).resolve()),
        "excluded": [
            {"item": "爸侶再", "reason": "再 (zoi) is not in the certified "
                                         "PCF1 set (DR-2 Amendment 8)"},
        ],
        "battery": battery,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--freeze-heldout", action="store_true",
                   help="write src_b_heldout_out.json (only before any render)")
    g.add_argument("--check-heldout", "--check-healdout", dest="check",
                   action="store_true", help="verify the frozen file is intact")
    args = ap.parse_args(argv)

    battery, payload = _payload()

    if args.freeze_heldout:
        payload["frozen_utc"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
        payload["status"] = "FROZEN"
        Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False),
                       encoding="utf-8")
        print("frozen %d items -> %s" % (len(battery), OUT.name))
        print("battery_sha256", payload["battery_sha256"])
        return 0

    if not OUT.exists():
        print("FAIL: %s missing -- freeze it first" % OUT.name)
        return 1
    frozen = json.loads(OUT.read_text(encoding="utf-8"))
    ok = (frozen.get("battery_sha256") == payload["battery_sha256"]
          and frozen.get("battery") == battery
          and frozen.get("n_items") == len(battery))
    print("%s %s" % ("PASS" if ok else "FAIL",
                     "frozen battery matches the live declaration"))
    if not ok:
        print("  frozen:", frozen.get("battery_sha256"), frozen.get("n_items"))
        print("  live  :", payload["battery_sha256"], len(battery))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
