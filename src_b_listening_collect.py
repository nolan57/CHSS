# -*- coding: utf-8 -*-
"""SRC-B S1.13 listening collector (Phase 1, SRC-2026-12).

Reads the owner's filled response.json, joins it to the sealed key, and writes
the S1.13 evidence JSON. This is a *recorder*, not a judge: the verdict and the
`level: matched | not matched` field come from the owner verbatim
(PERCEPTUAL AUTHORITY, 2026-12-06). No ASR/MOS/panel proxy is computed here.

Run:  python -X utf8 src_b_listening_collect.py \
          --session listening_sessions/src_b_s1_13 \
          --response listening_sessions/src_b_s1_13/response.json

Out:  <session>/src_b_listening_out.json
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

VERDICTS = {"ACCEPT", "REJECT", "UNDECIDED"}
LEVELS = {"matched", "not matched"}
DIMS = [("intelligibility", "可懂度"), ("naturalness", "自然度"),
        ("pleasantness", "好听度")]


def load(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", type=Path,
                    default=Path("listening_sessions/src_b_s1_13"))
    ap.add_argument("--response", type=Path, default=None)
    args = ap.parse_args()

    session = args.session
    response_path = args.response or (session / "response.json")
    if not response_path.exists():
        raise SystemExit(
            f"missing {response_path}; fill response_template.json first "
            f"(or export from rating_page.html)")

    manifest = load(session / "session_manifest.json")
    key = {r["item_id"]: r for r in load(
        session / "session_key_DO_NOT_PEEK.json")["key"]}
    resp = load(response_path)

    verdict = resp.get("overall_verdict")
    level = resp.get("overall_level")
    problems = []
    if verdict not in VERDICTS:
        problems.append(f"overall_verdict={verdict!r} not in {sorted(VERDICTS)}")
    if level not in LEVELS:
        problems.append(f"overall_level={level!r} not in {sorted(LEVELS)}")

    per_item = resp.get("per_item") or {}
    rows, missing = [], []
    for item in manifest["items"]:
        iid = item["item_id"]
        r = per_item.get(iid) or {}
        gaps = []
        for d, _ in DIMS:
            for arm in ("A", "B"):
                k = f"{d}_{arm}"
                v = r.get(k)
                if not isinstance(v, (int, float)) or not (0 <= v <= 100):
                    gaps.append(k)
        pref = r.get("preference")
        if pref not in {"A", "B", "same", "unclear"}:
            gaps.append("preference")
        if gaps:
            missing.append({"item_id": iid, "fields": gaps})
        # deltas: positive means B rated higher
        deltas = {}
        for d, _ in DIMS:
            a, b = r.get(f"{d}_A"), r.get(f"{d}_B")
            deltas[d] = (None if not isinstance(a, (int, float))
                         or not isinstance(b, (int, float)) else round(b - a, 2))
        preferred = None
        if pref == "A":
            preferred = key[iid]["A_is"]
        elif pref == "B":
            preferred = key[iid]["B_is"]
        rows.append({
            "item_id": iid,
            "group": item["group"],
            "duration_s": item["duration_s"],
            "A_is": key[iid]["A_is"],
            "B_is": key[iid]["B_is"],
            "ratings": {d: {"A": r.get(f"{d}_A"), "B": r.get(f"{d}_B"),
                            "delta_B_minus_A": deltas[d]} for d, _ in DIMS},
            "preference": pref,
            "preferred_arm": preferred,
            "note": r.get("note"),
        })

    n = len(rows)
    pref_counts = {"SRC-A": 0, "SRC-B": 0, "same": 0, "unclear": 0}
    for row in rows:
        if row["preferred_arm"]:
            pref_counts[row["preferred_arm"]] += 1
        else:
            pref_counts[row["preference"]] += 1
    mean_delta = {}
    for d, _ in DIMS:
        vals = [row["ratings"][d]["delta_B_minus_A"] for row in rows
                if row["ratings"][d]["delta_B_minus_A"] is not None]
        mean_delta[d] = round(sum(vals) / len(vals), 3) if vals else None

    complete = not missing and not problems
    out = {
        "schema": 1,
        "gate": "src_b_s1_13_owner_listening",
        "phase": "Phase 1 -- SRC-B (temporal structure only)",
        "session_id": manifest["session_id"],
        "collected_utc": datetime.now(timezone.utc).isoformat(),
        "response_file": str(response_path).replace("\\", "/"),
        "battery_sha256": manifest["battery_sha256"],
        "n_items": n,
        "complete": complete,
        "problems": problems + missing,
        "verdict": verdict,
        "level": level,
        "inverted_signal_gates_ack": resp.get("inverted_signal_gates_ack", []),
        "summary": {
            "preference_counts": pref_counts,
            "mean_delta_B_minus_A": mean_delta,
            "note": ("delta_B_minus_A > 0 means the B file was rated higher; "
                     "A/B -> arm mapping is in session_key_DO_NOT_PEEK.json and "
                     "joined per row below."),
        },
        "per_item": rows,
        "overall_note": resp.get("overall_note"),
    }
    out_path = session / "src_b_listening_out.json"
    Path(out_path).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    print(f"wrote {out_path}")
    print(f"complete={complete} verdict={verdict} level={level}")
    print(f"preferences={pref_counts} mean_delta={mean_delta}")
    if not complete:
        print(f"problems={out['problems']}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
