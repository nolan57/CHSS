# -*- coding: utf-8 -*-
"""score_b1b_pool: pool the B1b sessions and quantify BETWEEN-SESSION noise.

Why this instrument exists (2026-10-30): the B1b stimuli are byte-identical
across sessions (built 2026-10-26 21:30, never re-rendered — file mtimes and
build_b1b_rerun.py, which only assembles the sheet, prove this). Three sessions
on the SAME audio now read 0.917 / 0.667 / 0.500. That spread means single-
session 24-trial 2AFC comparisons cannot support cross-config attribution:
the B1p55 ruling ("burst re-calibration is the primary cause", 0.917 vs 0.792)
compares two single sessions whose difference (0.125) is smaller than the
demonstrated session SD.

Outputs (evidence chain):
  - per session: accuracy, Wilson CI, option-position counts, and the
    aspiration signal measures P(aspirated | truth aspirated) vs
    P(aspirated | truth unaspirated) — the bias-free discrimination view
  - pooled: trial-pooled Wilson CI + a session-level (cluster) interval that
    respects within-session correlation (trials in one session are not
    independent)
  - strategy diagnostics: fixed-choice-per-pair detection (a listener who
    always answers the same member of each place pair scores exactly 0.500
    with zero aspiration information) and position bias
  - verdicts: the L3 floors applied to the pooled trial rate AND to the mean
    of session accuracies (both reported; neither silently loosened)

Usage:
  python -X utf8 score_b1b_pool.py
Out:  stop_acc_v02/B1b_pool_out.json
"""
from __future__ import annotations

import json
import math
import os

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS = os.path.join(BASE, "stop_acc_v02", "B1b", "keys.json")
SESSIONS = [
    ("s1", os.path.join(BASE, "stop_acc_v02", "B1b", "B1b_answers.json"),
     "2026-10-26"),
    ("s2", os.path.join(BASE, "stop_acc_v02", "B1b", "B1b_answers_2.json"),
     "2026-10-27"),
    ("s3", os.path.join(BASE, "stop_acc_v02", "B1b", "B1b_answers_3.json"),
     "2026-10-30"),
]
OUT = os.path.join(BASE, "stop_acc_v02", "B1b_pool_out.json")
FLOOR, CI_FLOOR = 0.70, 0.55
ASP = {"paa1", "taa1", "kaa1"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(p, 4), round((c - half) / den, 4), round((c + half) / den, 4))


def main() -> int:
    keys = json.load(open(KEYS, encoding="utf-8"))
    orders = keys["orders"]

    per_session, pooled_rows = [], []
    for name, path, date in SESSIONS:
        if not os.path.exists(path):
            raise SystemExit(f"missing answers file: {path}")
        ans = json.load(open(path, encoding="utf-8"))
        ans = ans.get("trials", ans)
        rows, pos = [], {0: 0, 1: 0}
        sig = {"asp_asp": [0, 0], "asp_unasp": [0, 0]}  # [n_asp_answer, n]
        for it in orders:
            v = (ans.get(str(it["t"])) or ans.get(it["t"]) or {}).get("answer")
            idx = it["options"].index(v) if v in it["options"] else None
            if idx in pos:
                pos[idx] += 1
            correct = v == it["truth"]
            rows.append(correct)
            cell = sig["asp_asp" if it["truth"] in ASP else "asp_unasp"]
            cell[0] += 1 if v in ASP else 0
            cell[1] += 1
            pooled_rows.append((name, it, v, correct))
        k = sum(rows)
        n = len(rows)
        pa, na = sig["asp_asp"]
        pu, nu = sig["asp_unasp"]
        # fixed-choice-per-PLACE-pair: for each place pair (labial / alveolar
        # / velar), is the answer constant across all its trials? A listener
        # doing this scores exactly 0.500 with zero aspiration information.
        pair_of = {"baa1": "labial", "paa1": "labial",
                   "daa1": "alveolar", "taa1": "alveolar",
                   "gaa1": "velar", "kaa1": "velar"}
        pair_answers = {}
        for it in orders:
            v = (ans.get(str(it["t"])) or ans.get(it["t"]) or {}).get("answer")
            pair_answers.setdefault(pair_of[it["truth"]], set()).add(v)
        fixed_pairs = sorted(p for p, vs in pair_answers.items() if len(vs) == 1)
        per_session.append({
            "session": name, "date": date,
            "answers_file": os.path.basename(path),
            "n": n, "correct": k, "accuracy": round(k / n, 4),
            "wilson95": list(wilson(k, n)[1:]),
            "option_position_counts": pos,
            "p_asp_given_asp": round(pa / na, 4) if na else None,
            "p_asp_given_unasp": round(pu / nu, 4) if nu else None,
            "fixed_choice_pairs": fixed_pairs,
            "degenerate_strategy": len(fixed_pairs) == 3,
        })

    # pooled trials
    k_all = sum(1 for _, _, _, c in pooled_rows if c)
    n_all = len(pooled_rows)
    pooled = wilson(k_all, n_all)

    # session-level (cluster) interval: sessions are the exchangeable units;
    # with 3 clusters only a wide t-interval is honest
    accs = [s["accuracy"] for s in per_session]
    m = sum(accs) / len(accs)
    if len(accs) > 1:
        sd = math.sqrt(sum((a - m) ** 2 for a in accs) / (len(accs) - 1))
        se = sd / math.sqrt(len(accs))
        tcrit = 4.303  # t(2, 0.975)
        cluster_ci = [max(0.0, m - tcrit * se), min(1.0, m + tcrit * se)]
    else:
        sd, cluster_ci = None, [m, m]

    verdict_pooled = ("L3_PASS" if pooled[0] >= FLOOR and pooled[1] >= CI_FLOOR
                      else "L3_FAIL")
    verdict_session_mean = ("L3_PASS" if m >= FLOOR and cluster_ci[0] >= CI_FLOOR
                            else "L3_FAIL")

    out = {
        "stage": "B1b pooled multi-session (identical stimuli, 0.55 posture + "
                 "pre-PolyU burst bands, byte-identical since 2026-10-26)",
        "date": "2026-10-30",
        "stimuli_note": ("all sessions ran on the byte-identical stim built "
                         "2026-10-26 21:30; file mtimes unchanged; "
                         "build_b1b_rerun.py re-renders nothing — the "
                         "'posture 0.35' label for s2 in commit 0aed686 was a "
                         "record error"),
        "per_session": per_session,
        "pooled": {"n": n_all, "correct": k_all, "accuracy": pooled[0],
                   "wilson95": [pooled[1], pooled[2]],
                   "verdict": verdict_pooled},
        "session_level": {"n_sessions": len(accs), "mean_accuracy": round(m, 4),
                          "sd": round(sd, 4) if sd is not None else None,
                          "t_interval95": [round(x, 4) for x in cluster_ci],
                          "verdict": verdict_session_mean},
        "noise_implication": (
            f"between-session SD {sd:.3f} on identical audio exceeds several "
            "cross-config differences previously treated as findings "
            "(0.917 vs 0.792 = 0.125; 0.792 vs 0.700 = 0.092); single-session "
            "24-trial comparisons cannot support config attribution — the "
            "B1p55 'burst bands guilty' ruling is DOWNGRADED to not "
            "established, and the 20-30 participant formal panel is the only "
            "instrument with adequate power"),
        "metadata_gap": ("answer exports carry no listener id, timestamp or "
                         "practice-block record; sessions cannot be attributed "
                         "to listeners and post-hoc exclusion rules cannot be "
                         "pre-registered retroactively — listener metadata "
                         "must be captured by future exports"),
        "exclusion_policy": ("no session excluded: the M1-M6 freeze has no "
                             "pre-registered degenerate-response exclusion "
                             "rule, so s3's fixed-choice strategy is reported "
                             "as an observation, not a basis for removal"),
        "floors": {"accuracy": FLOOR, "ci_lower": CI_FLOOR},
        "verdict": ("B1B_POOL_FAIL" if verdict_pooled == "L3_FAIL" else
                    "B1B_POOL_PASS"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for s in per_session:
        flag = " [FIXED-CHOICE STRATEGY]" if s["degenerate_strategy"] else ""
        print(f"  {s['session']} ({s['date']}): {s['correct']}/{s['n']} = "
              f"{s['accuracy']:.3f} CI95 {s['wilson95']} "
              f"P(asp|asp)={s['p_asp_given_asp']} "
              f"P(asp|unaspi)={s['p_asp_given_unasp']}{flag}")
    print(f"pooled: {k_all}/{n_all} = {pooled[0]:.3f} CI95 "
          f"[{pooled[1]:.3f}, {pooled[2]:.3f}] -> {verdict_pooled}")
    print(f"session-level: mean {m:.3f} SD {sd:.3f} t95 "
          f"[{cluster_ci[0]:.3f}, {cluster_ci[1]:.3f}] -> "
          f"{verdict_session_mean}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
