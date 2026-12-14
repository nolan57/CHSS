# -*- coding: utf-8 -*-
"""analyze_listening_agreement: closed-loop gate<->listener agreement.

Spec section 11: the loop's success criterion is agreement between
automatic gate decisions and fresh listener judgments on held-out samples.
This tool consumes a collected session (listening_collect_out.json) plus
the signal-gate evidence (verify_perceptual_gates_v1_out.json) and logs
sensitivity / specificity / agreement per dimension.

Gate flags use the spec's provisional suggestions where one exists and
declared PENDING placeholders elsewhere; all are advisory until
calibrated.  Listener flag = rating < 50 on the 0-100 scale (below
neutral).

Hold-out sampling rule (spec 11) is recorded in the output; the current
material (same song, different render configs) does NOT yet satisfy the
different-songs requirement -- the limitation is carried in the evidence
rather than silently ignored.

Run:  python -X utf8 analyze_listening_agreement.py \
          --session listening_sessions/pressed_axis_p1 \
          --gates verify_perceptual_gates_v1_out.json
      [--selftest]   SYNTHETIC ratings to exercise the machinery only
      (writes analyze_listening_agreement_out.json)
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

LISTENER_FLAG_BELOW = 50.0          # rating below neutral = listener fail

# rating dim key -> (gate dimension, gate flag rule)
# every rule threshold is PENDING_CALIBRATION / advisory (spec 5.4)
DIM_MAP = {
    "pressed_phonation": ("pressed_phonation", "hnr_dev_from_ref_gt", 5.0),
    "breathiness": ("breathiness", "hnr_dev_from_ref_gt", 5.0),
    "tail_truncation": ("tail_truncation", "deviation_db_s_gt", 100.0),
    "coda_integrity": ("entering_tone_coda_integrity",
                       "burst_excess_db_gt", 3.0),
    "tone_contour": ("tone_contour_fidelity", "dtw_rmse_pct_gt", 15.0),
    "coherence": ("tone_melody_coherence", "direction_consistency_lt", 0.90),
}


def load(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def gate_flags(gates: list[dict], item: str, ref_item: str) -> dict:
    """Per-dimension gate flag for one material item (True = deviation)."""
    g = {x["dimension"]: x for x in gates}
    flags = {}
    for rdim, (gdim, rule, thr) in DIM_MAP.items():
        gate = g.get(gdim)
        if gate is None:
            flags[rdim] = None
            continue
        try:
            if rule == "hnr_dev_from_ref_gt":
                a = gate["per_item"][item]["hnr_db_median"]
                b = gate["per_item"][ref_item]["hnr_db_median"]
                flags[rdim] = None if (a is None or b is None) \
                    else abs(a - b) > thr
            elif rule == "deviation_db_s_gt":
                rows = [r for r in gate["per_item"]["per_token"]
                        if r["item"] == item and r["deviation_db_s"] is not None]
                flags[rdim] = bool(rows) and max(
                    r["deviation_db_s"] for r in rows) > thr
            elif rule == "burst_excess_db_gt":
                rows = [c for c in gate["per_item"]["per_syllable"]
                        if c["item"] == item
                        and c.get("burst_excess_db") is not None]
                flags[rdim] = bool(rows) and max(
                    c["burst_excess_db"] for c in rows) > thr
            elif rule == "dtw_rmse_pct_gt":
                v = gate["per_item"][item].get("dtw_rmse_pct_of_ref_mean")
                flags[rdim] = None if v is None else v > thr
            elif rule == "direction_consistency_lt":
                v = gate["per_item"].get(item, {}).get("direction_consistency")
                flags[rdim] = None if v is None else v < thr
        except (KeyError, TypeError):
            flags[rdim] = None
    return flags


def confusion(gate_flag: bool | None, listener_fail: bool) -> str | None:
    if gate_flag is None:
        return None
    if gate_flag and listener_fail:
        return "tp"
    if gate_flag and not listener_fail:
        return "fp"
    if not gate_flag and listener_fail:
        return "fn"
    return "tn"


def analyze(session_dir: Path, gates_path: Path,
            synthetic: bool = False,
            collect_file: str = "listening_collect_out.json") -> dict:
    gates = load(gates_path)["gates"]
    coll = load(session_dir / collect_file)
    key = load(session_dir / "session_key.json")["key"]
    ratings = coll["ratings"]
    ref_item = next((k["name"] for k in key
                     if k["role"] == "hidden_reference"), "reference_real")
    # duplicates and the hidden reference are reliability probes; score
    # agreement on unique source items only (dup_of entries collapse)
    scored_items, seen = [], set()
    for k in key:
        if k["role"] == "duplicate" or k["name"] in seen:
            continue
        seen.add(k["name"])
        if k["role"] == "hidden_reference":
            continue          # real singer is the reference, not a candidate
        scored_items.append((k["code"], k["name"]))
    per_dim: dict = {rd: {"tp": 0, "fp": 0, "fn": 0, "tn": 0,
                          "unmeasurable": 0, "rows": []}
                     for rd in DIM_MAP}
    for code, name in scored_items:
        gf = gate_flags(gates, name, ref_item)
        for rd, flag in gf.items():
            if rd not in ratings.get(code, {}):
                continue
            lst = ratings[code][rd] < LISTENER_FLAG_BELOW
            cell = confusion(flag, lst)
            if cell is None:
                per_dim[rd]["unmeasurable"] += 1
            else:
                per_dim[rd][cell] += 1
            per_dim[rd]["rows"].append({"item": name, "code": code,
                                        "gate_flag": flag,
                                        "listener_fail": lst,
                                        "rating": ratings[code][rd]})
    summary = {}
    for rd, c in per_dim.items():
        sens = (c["tp"] / (c["tp"] + c["fn"])
                if (c["tp"] + c["fn"]) else None)
        spec = (c["tn"] / (c["tn"] + c["fp"])
                if (c["tn"] + c["fp"]) else None)
        acc = ((c["tp"] + c["tn"]) /
               (c["tp"] + c["tn"] + c["fp"] + c["fn"])
               if (c["tp"] + c["tn"] + c["fp"] + c["fn"]) else None)
        summary[rd] = {"sensitivity": sens, "specificity": spec,
                       "agreement": acc,
                       "counts": {k: c[k] for k in ("tp", "fp", "fn", "tn",
                                                    "unmeasurable")}}
    return {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "session_id": coll["session_id"],
        "data_status": ("SYNTHETIC_SELFTEST" if synthetic
                        else ("REAL" if coll.get("status") == "COLLECTED"
                              else "INCOMPLETE")),
        "listener_flag_rule": f"rating < {LISTENER_FLAG_BELOW:.0f} "
                              "(below neutral on 0-100)",
        "gate_flag_rules": {rd: {"rule": rule, "threshold": thr,
                                 "status": "PENDING_CALIBRATION"}
                            for rd, (_, rule, thr) in DIM_MAP.items()},
        "holdout_sampling_rule": {
            "required": "different songs and different parameter regions "
                        "than the anchor set; near-duplicates excluded by "
                        "embedding-distance threshold (spec 11)",
            "current_material": "same song (yueding/012), different render "
                                "configurations - DOES NOT yet satisfy the "
                                "different-songs requirement",
            "status": "LIMITATION_RECORDED"},
        "per_dimension": summary,
        "n_scored_items": len(scored_items),
    }


def write_readout(session_dir: Path, gates_path: Path, out_path: Path) -> int:
    """Machine-side signal readout per blind code (NO config names).

    Listener-bias control: this file is POST-JUDGING material (same
    discipline as session_key.json) -- per-code signal values could prime
    the sole listener's ratings.  It never maps codes to configurations;
    unblinding goes through session_key.json only.
    """
    gates = load(gates_path)["gates"]
    key = load(session_dir / "session_key.json")["key"]
    mani = load(session_dir / "session_manifest.json")
    ref_item = next((k["name"] for k in key
                     if k["role"] == "hidden_reference"), "reference_real")
    lines = [f"# 机器信号判读 — {mani['session_id']}",
             "",
             f"> **评分完成前不要打开本文件**（与 session_key.json 同纪律；"
             f"逐码信号值可能引导听感）。本文件不含码→配置映射，对码只走 session_key.json。",
             "",
             f"门证据：`verify_perceptual_gates_v1_out.json`（全部 ADVISORY + "
             f"PENDING_CALIBRATION；以下是信号侧证据，**不是听测判定**）。",
             ""]
    g = {x["dimension"]: x for x in gates}
    for k in key:
        if k["role"] == "hidden_reference":
            label = "hidden_reference（真人原唱）"
        elif k["role"] == "duplicate":
            label = f"duplicate（重复项，源 = 码 {name2code_local(key, k['dup_of'])}）"
        else:
            label = "candidate"
        lines.append(f"## 码 {k['code']} — {label}")
        lines.append("")
        if k["role"] == "duplicate":
            lines.append("（与源码同一音频的重复呈现，用于会话内一致性检验，不参与排名。）")
            lines.append("")
            continue
        name = k["name"]
        if k["role"] == "candidate":
            fl = gate_flags(gates, name, ref_item)
            lines.append("| 维度 | 机器标记（advisory） |")
            lines.append("|:--|:--|")
            for rd, flag in fl.items():
                lines.append(f"| {rd} | {'FLAG（超 PENDING 阈）' if flag else 'pass（未超）'} |")
            lines.append("")
        pr = g["pressed_phonation"]["per_item"].get(name, {})
        tl = g["tail_truncation"]["per_item"]["per_token"]
        tl_rows = [r for r in tl if r["item"] == name]
        cd = [c for c in g["entering_tone_coda_integrity"]["per_item"]["per_syllable"]
              if c["item"] == name]
        tn = g["tone_contour_fidelity"]["per_item"].get(name, {})
        co = g["tone_melody_coherence"]["per_item"].get(name, {})
        lines.append(f"- HNR 中位 {pr.get('hnr_db_median')} dB · 谱倾斜 "
                     f"{pr.get('spectral_tilt_db_per_khz')} dB/kHz · jitter "
                     f"{pr.get('jitter_pct_median')}% · shimmer "
                     f"{pr.get('shimmer_db_median')} dB")
        if name == ref_item:
            lines.append("- （参考轨：tail/coda 以下数值即参考基线）")
        if tl_rows:
            devs = [r["deviation_db_s"] for r in tl_rows
                    if r.get("deviation_db_s") is not None]
            if devs:
                lines.append(f"- 词尾斜率偏差 vs 参考：均值 {round(sum(devs)/len(devs),1)} dB/s，"
                             f"最大 {max(devs)} dB/s（正 = 比真人衰减慢/膨胀）")
        if cd:
            bs = [c.get("burst_excess_db") for c in cd
                  if c.get("burst_excess_db") is not None]
            lines.append(f"- 入声字（{len(cd)} 个）burst_excess："
                         f"{bs if bs else 'UNMEASURABLE'} dB（真人参考自身 17–22 dB = "
                         f"下一音节起音污染基线，PENDING）")
        if tn.get("status") == "OK":
            lines.append(f"- F0 DTW-RMSE {tn.get('dtw_rmse_pct_of_ref_mean')}% ref mean · "
                         f"r {tn.get('f0_corr_log')} · register 压缩 "
                         f"{tn.get('register_compression_pct')}%")
        if co:
            lines.append(f"- 协音方向一致性 {co.get('direction_consistency')} "
                         f"（{co.get('n_tokens')} token）")
        lines.append("")
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out_path} (POST-JUDGING readout)")
    return 0


def name2code_local(key: list[dict], name: str) -> str:
    return next((k["code"] for k in key if k["name"] == name), "?")


def selftest(session_dir: Path, gates_path: Path) -> dict:
    """SYNTHETIC ratings, seeded, clearly labeled -- machinery check only."""
    rng = np.random.default_rng(7)
    gates = load(gates_path)["gates"]
    key = load(session_dir / "session_key.json")["key"]
    dims = list(DIM_MAP)
    ratings = {}
    ref_item = next((k["name"] for k in key
                     if k["role"] == "hidden_reference"), "reference_real")
    for k in key:
        if k["role"] == "hidden_reference":
            base = 78.0
        else:
            gf = gate_flags(gates, k["name"], ref_item)
            n_bad = sum(1 for v in gf.values() if v is True)
            base = 40.0 + 12.0 * n_bad
        ratings[k["code"]] = {d: float(np.clip(
            rng.normal(base, 4.0), 0, 100)) for d in dims}
    fake = {"session_id": load(session_dir / "session_manifest.json")["session_id"],
            "listener_id": "SYNTHETIC", "ratings": ratings,
            "status": "COLLECTED"}
    # separate file: the real session directory stays clean
    Path(session_dir / "listening_collect_out_synthetic.json").write_text(
        json.dumps(fake, ensure_ascii=False, indent=1), encoding="utf-8")
    return analyze(session_dir, gates_path, synthetic=True,
                   collect_file="listening_collect_out_synthetic.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--gates", default="verify_perceptual_gates_v1_out.json")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--readout", default=None,
                    help="write per-code machine signal readout md ("
                         "POST-JUDGING material, no config names)")
    args = ap.parse_args()
    sd, gp = Path(args.session), Path(args.gates)
    if args.readout:
        return write_readout(sd, gp, Path(args.readout))
    out = (selftest(sd, gp) if args.selftest
           else analyze(sd, gp, synthetic=False))
    dst = Path("analyze_listening_agreement_out.json")
    Path(dst).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"wrote {dst}  data_status={out['data_status']}")
    for rd, s in out["per_dimension"].items():
        print(f"  {rd:<20} sens={s['sensitivity']} spec={s['specificity']}"
              f" acc={s['agreement']} counts={s['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
