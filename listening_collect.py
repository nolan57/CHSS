# -*- coding: utf-8 -*-
"""listening_collect: validate + score a filled perceptual-gated session.

Takes a session directory produced by listening_protocol.build_session and
a filled response file (response_template.json with ratings filled in),
then produces the reliability evidence required by the spec (section 4.2):

  * intra-session duplicate agreement (fatigue/drift check),
  * hidden-reference detection (did the real-singer item stand out?),
  * optional test-retest comparison against an earlier response file,
  * session discard recommendation when consistency is below the
    PENDING_CALIBRATION threshold (advisory: recommends, never blocks).

Response scale: continuous 0-100 per dimension.

Run:  python -X utf8 listening_collect.py listening_sessions/pressed_axis_p1 \
          --response listening_sessions/pressed_axis_p1/response.json \
          [--retest earlier_response.json]
      (writes listening_collect_out.json into the session directory)
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

# PENDING_CALIBRATION (spec section 13): mean |delta| across duplicate
# pairs above which a session is recommended for discard.
DISCARD_MEAN_DELTA = 25.0
DISCARD_STATUS = "PENDING_CALIBRATION"
SCALE_MIN, SCALE_MAX = 0.0, 100.0


def load_json(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def collect(session_dir: Path, response_path: Path,
            retest_path: Path | None) -> dict:
    manifest = load_json(session_dir / "session_manifest.json")
    key = load_json(session_dir / "session_key.json")["key"]
    resp = load_json(response_path)
    ratings = resp["ratings"]
    dims = [d["key"] for d in manifest["dimensions"]]
    codes = manifest["codes"]

    missing = [(c, d) for c in codes for d in dims
               if not isinstance(ratings.get(c, {}).get(d), (int, float))]
    out_of_range = [(c, d) for c in codes for d in dims
                    if isinstance(ratings.get(c, {}).get(d), (int, float))
                    and not (SCALE_MIN <= ratings[c][d] <= SCALE_MAX)]
    complete = not missing and not out_of_range

    out: dict = {
        "schema_version": 1,
        "protocol_version": manifest["protocol_version"],
        "session_id": manifest["session_id"],
        "collected_utc": datetime.now(timezone.utc).isoformat(),
        "listener_id": resp.get("listener_id"),
        "playback": {"headphone_model": resp.get("headphone_model"),
                     "approx_spl_db": resp.get("approx_spl_db")},
        "response_file": str(response_path).replace("\\", "/"),
        "completeness": {"complete": complete,
                         "missing": missing, "out_of_range": out_of_range},
        "n_items": len(codes), "n_dims": len(dims),
        "reliability": {}, "ratings": ratings, "ranking": resp.get("ranking"),
        "notes": resp.get("notes"),
    }

    if not complete:
        out["status"] = "INCOMPLETE"
        return out

    # ---- intra-session duplicates ----------------------------------------
    name2code = {k["name"]: k["code"] for k in key}
    dups = [(k["code"], name2code[k["dup_of"]])
            for k in key if k["role"] == "duplicate"]
    dup_deltas, dup_rows = [], []
    for code, src in dups:
        for d in dims:
            delta = abs(ratings[code][d] - ratings[src][d])
            dup_deltas.append(delta)
            dup_rows.append({"pair": f"{src}/{code}", "dim": d,
                             "delta": round(delta, 1)})
    mean_dup = (round(sum(dup_deltas) / len(dup_deltas), 2)
                if dup_deltas else None)
    out["reliability"]["intra_session_duplicates"] = {
        "n_pairs": len(dups), "mean_abs_delta": mean_dup,
        "discard_threshold": DISCARD_MEAN_DELTA,
        "threshold_status": DISCARD_STATUS,
        "per_pair": dup_rows}

    # ---- hidden references ------------------------------------------------
    hidden = [k["code"] for k in key if k["role"] == "hidden_reference"]
    hidden_rows = []
    for code in hidden:
        per_dim_rank = {}
        for d in dims:
            vals = sorted(((ratings[c][d], c) for c in codes), reverse=True)
            per_dim_rank[d] = [c for _, c in vals].index(code) + 1
        hidden_rows.append({"code": code, "rank_per_dim": per_dim_rank,
                            "note": "rank 1 on a dimension = listener "
                                    "placed the real reference first"})
    out["reliability"]["hidden_reference"] = {
        "n_hidden": len(hidden), "rows": hidden_rows}

    # ---- test-retest ------------------------------------------------------
    if retest_path:
        rt = load_json(retest_path)["ratings"]
        if set(rt) >= set(codes):
            tr_deltas, tr_rows = [], []
            for c in codes:
                for d in dims:
                    delta = abs(rt[c][d] - ratings[c][d])
                    tr_deltas.append(delta)
                    tr_rows.append({"code": c, "dim": d,
                                    "delta": round(delta, 1)})
            out["reliability"]["test_retest"] = {
                "against": str(retest_path).replace("\\", "/"),
                "n_compared": len(tr_deltas),
                "mean_abs_delta": round(sum(tr_deltas) / len(tr_deltas), 2),
                "per_item": tr_rows,
                "status": "PENDING_CALIBRATION (blinded re-evaluation, "
                          "spec 4.2)"}
        else:
            out["reliability"]["test_retest"] = {
                "status": "UNMEASURABLE",
                "reason": "retest file codes do not cover this session"}

    # ---- discard recommendation (advisory) --------------------------------
    rec = False
    if mean_dup is not None:
        rec = mean_dup > DISCARD_MEAN_DELTA
    out["session_discard_recommended"] = rec
    out["status"] = "COLLECTED"
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("session_dir")
    ap.add_argument("--response", required=True)
    ap.add_argument("--retest", default=None)
    args = ap.parse_args()
    out = collect(Path(args.session_dir), Path(args.response),
                  Path(args.retest) if args.retest else None)
    dst = Path(args.session_dir) / "listening_collect_out.json"
    Path(dst).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"wrote {dst}")
    print(f"  status={out['status']} complete={out['completeness']['complete']}"
          f" discard_recommended={out.get('session_discard_recommended')}")
    rel = out.get("reliability", {})
    if "intra_session_duplicates" in rel:
        print(f"  duplicates: n={rel['intra_session_duplicates']['n_pairs']}"
              f" mean|d|={rel['intra_session_duplicates']['mean_abs_delta']}")
    return 0 if out["status"] == "COLLECTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
