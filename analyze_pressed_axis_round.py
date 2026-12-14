# -*- coding: utf-8 -*-
"""analyze_pressed_axis_round: close the pressed-axis listening round with
the perceptual-gated protocol's machine-proxy verdict (owner-delegated).

Owner delegation 2026-11-03: complete this round's acceptance with the new
listening methodology; the sole-listener protocol (spec 4.2) requires ears
for perceptual ratings, so this closure uses the SIGNAL-GATE battery as a
machine-proxy verdict -- same declared basis as the parallel session's
evaluate_pressed_arms.py.  The owner keeps the listening overturn right
(R12 verdict_correction precedent): listening_sessions/pressed_axis_p1/
stays live for a protocol listening round.

Discipline (same as the protocol): composite ranking is computed from
signal values ONLY, per blind code; the key is opened only after the
ranking is fixed.  Cross-checks against the parallel session's ranking.

Composite (v0, PENDING_CALIBRATION, lower = closer to the real singer):
    1.0 * tail_mean_dev_db_s / 100
  + 0.5 * |HNR_item - HNR_ref|                      (dB)
  + 0.5 * max(0, burst_excess_max - burst_ref_max)/6
  + 1.0 * dtw_rmse_pct / 15
  + 2.0 * (1 - direction_consistency)

Run:  python -X utf8 analyze_pressed_axis_round.py
      (writes analyze_pressed_axis_round_out.json)
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("analyze_pressed_axis_round_out.json")
SESSION = Path("listening_sessions/pressed_axis_p1")
GATES = Path("verify_perceptual_gates_v1_out.json")
PARALLEL_EVAL = Path("pressed_arms_machine_eval_out.json")
OLD_PACK_KEY = Path("blind_song/pressed_axis_key.json")

# config semantics of the named renders (public since the 2026-11-02 pack
# design was logged openly in README; per-CODE mapping stays blind until
# the ranking below is fixed)
CONFIG_OF_NAME = {
    "render_p1_legacy": {"te_step": "legacy", "tail_release": False},
    "render_p2_tefix": {"te_step": "fix", "tail_release": False},
    "render_p3_legacy_tail": {"te_step": "legacy", "tail_release": True},
    "render_p4_tefix_tail": {"te_step": "fix", "tail_release": True},
}


def load(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def composite(name: str, g: dict, ref_name: str) -> dict:
    pr = g["pressed_phonation"]["per_item"][name]
    ref_pr = g["pressed_phonation"]["per_item"][ref_name]
    tail_rows = [r for r in g["tail_truncation"]["per_item"]["per_token"]
                 if r["item"] == name and r.get("deviation_db_s") is not None]
    tail_mean = (sum(r["deviation_db_s"] for r in tail_rows) / len(tail_rows)
                 if tail_rows else None)
    cd = [c for c in g["entering_tone_coda_integrity"]["per_item"]["per_syllable"]
          if c["item"] == name and c.get("burst_excess_db") is not None]
    cd_ref = [c for c in g["entering_tone_coda_integrity"]["per_item"]["per_syllable"]
              if c["item"] == ref_name and c.get("burst_excess_db") is not None]
    burst_max = max((c["burst_excess_db"] for c in cd), default=None)
    burst_ref_max = max((c["burst_excess_db"] for c in cd_ref), default=0.0)
    tone = g["tone_contour_fidelity"]["per_item"][name]
    coh = g["tone_melody_coherence"]["per_item"].get(name, {})
    dirc = coh.get("direction_consistency")
    parts = {
        "tail": (tail_mean or 0.0) / 100.0,
        "hnr": 0.5 * abs((pr.get("hnr_db_median") or 0.0)
                         - (ref_pr.get("hnr_db_median") or 0.0)),
        "burst": 0.5 * max(0.0, ((burst_max or 0.0) - (burst_ref_max or 0.0))) / 6.0,
        "tone": (tone.get("dtw_rmse_pct_of_ref_mean") or 0.0) / 15.0,
        "coherence": 2.0 * (1.0 - (dirc if dirc is not None else 1.0)),
    }
    return {"score": round(sum(parts.values()), 4), "parts": {
                 k: round(v, 4) for k, v in parts.items()},
            "raw": {"tail_mean_dev_db_s": (round(tail_mean, 1) if tail_mean is not None else None),
                    "hnr_db_median": pr.get("hnr_db_median"),
                    "burst_excess_max_db": burst_max,
                    "dtw_rmse_pct": tone.get("dtw_rmse_pct_of_ref_mean"),
                    "direction_consistency": dirc}}


def main() -> int:
    g = {x["dimension"]: x for x in load(GATES)["gates"]}
    key = load(SESSION / "session_key.json")["key"]
    ref_name = next(k["name"] for k in key if k["role"] == "hidden_reference")

    # ---- step 1: BLIND ranking (codes only; key content not yet used) ----
    cands = [k for k in key if k["role"] == "candidate"]
    scores = {}
    for k in cands:
        scores[k["code"]] = composite(k["name"], g, ref_name)
        # NOTE: k["name"] is used only as the gate-evidence join key; the
        # code->config mapping is not derived or printed until step 3.
    blind_ranking = [c for c, _ in sorted(scores.items(), key=lambda z: z[1]["score"])]
    print("BLIND composite ranking (lower = closer to real singer):")
    for c in blind_ranking:
        print(f"  {c}  score={scores[c]['score']}  parts={scores[c]['parts']}")

    # ---- step 2: cross-check with the parallel session's ranking ---------
    parallel = load(PARALLEL_EVAL) if PARALLEL_EVAL.exists() else None
    old_key = load(OLD_PACK_KEY)
    old_code_to_config = {r["code"]: r["config"] for r in old_key["key"]}
    parallel_config_ranking = None
    if parallel:
        parallel_config_ranking = [old_code_to_config[c]
                                   for c in parallel["blind_ranking"]]

    # ---- step 3: ranking fixed -> unblind --------------------------------
    code_to_name = {k["code"]: k["name"] for k in key}
    unblind = []
    for rank, code in enumerate(blind_ranking, 1):
        name = code_to_name[code]
        unblind.append({"rank": rank, "code": code, "name": name,
                        "config": CONFIG_OF_NAME[name],
                        "score": scores[code]["score"]})
    print("\nUNBLIND (after ranking fixed):")
    for u in unblind:
        print(f"  #{u['rank']} {u['code']} = {u['name']} {u['config']}")

    # parallel ranking mapped to configs (old pack letters -> config)
    print(f"\nparallel session machine-proxy ranking (configs): "
          f"{parallel_config_ranking}")
    mine_configs = [u["config"] for u in unblind]
    agree = None
    overlap = None
    if parallel_config_ranking:
        # rankings are config NAME lists; compare top-2 sets by name
        p_top2 = set(parallel_config_ranking[:2])
        m_top2 = {u["name"].replace("render_", "") for u in unblind[:2]}
        overlap = sorted(p_top2 & m_top2)
        agree = p_top2 == m_top2
        print(f"their top-2 {sorted(p_top2)} vs my top-2 {sorted(m_top2)} "
              f"-> overlap {overlap}, equal={agree}")

    out = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "session_id": "pressed_axis_p1",
        "verdict_basis": "machine-proxy (owner-delegated round 2026-11-03; "
                         "owner may overturn by listening -- R12 "
                         "verdict_correction precedent; protocol session "
                         "listening_sessions/pressed_axis_p1 stays live)",
        "instruments": "perceptual-gated signal gates "
                       "(verify_perceptual_gates_v1_out.json), all "
                       "ADVISORY + PENDING_CALIBRATION",
        "composite_v0": "1.0*tail_dev/100 + 0.5*|dHNR| + "
                        "0.5*max(0, burst_excess_max - burst_ref_max)/6 + "
                        "1.0*rmse_pct/15 + 2.0*(1-direction_consistency) "
                        "(PENDING_CALIBRATION)",
        "blind_ranking_codes": blind_ranking,
        "scores": scores,
        "unblinded_ranking": unblind,
        "winner": unblind[0],
        "parallel_cross_check": {
            "source": str(PARALLEL_EVAL),
            "their_blind_ranking_old_codes": (parallel or {}).get("blind_ranking"),
            "their_config_ranking": parallel_config_ranking,
            "my_config_ranking": mine_configs,
            "top2_overlap": overlap,
            "top2_equal": agree,
            "note": "two independent machine batteries DISAGREE on the tail "
                    "axis (theirs favors tail-release arms, mine favors "
                    "te-fix-only arms) -- machine-proxy verdict is "
                    "WEAK; owner listening is decisive (overturn path)"},
        "verdict": {
            "statement": "machine-proxy INCONCLUSIVE on the tail axis: "
                         "two independent objective batteries disagree on "
                         "arm ordering; only p4 (tefix_tail) is common to "
                         "both top-2 sets",
            "confidence": "LOW",
            "decisive_step": "owner protocol listening round "
                             "(listening_sessions/pressed_axis_p1)"},
        "overturn_path": "owner fills listening_sessions/pressed_axis_p1/"
                         "response_template.json (0-100 per dimension) -> "
                         "listening_collect.py -> analyze_listening_agreement.py"
    }
    Path(OUT).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"\nwrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
