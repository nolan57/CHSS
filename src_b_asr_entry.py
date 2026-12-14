# -*- coding: utf-8 -*-
"""SRC-B S1.10-S1.11: ASR intelligibility + Entry Spec gate.

Authority:
  * docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2) s4 gate table
    G-SRC-10 (sequence-level intelligibility), G-SRC-8 (Entry Spec 0->1->2)
  * docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md S1.10-S1.11
  * docs/status/DECISION_LOG.md PERCEPTUAL AUTHORITY (2026-12-06): owner listen
    is the verdict; machine gates report only, G-SRC-12 bars citing an
    inverted proxy as support.

What is measured:
  The 7 registered Phase-B sequences (DR-2 s12 / dr2_v0_ablation.py SEQS):
    回拋兆 /a-au-iu/  回拋侶 /a-au-eoi/  得不拋 /e-u-aau/
    回做侶 /ou-eoi/   兆不地 /iu-u-i/   回波不 /o-u/   地拋做 /aau-ou/
  Each rendered once with SRC-A (if_rd) and once with SRC-B (src_b_temporal)
  on the shared frozen downstream chain (render_with_source: KL waveguide,
  GLOTTAL_FLOW_GAIN, 0.8 normalisation). Rendering is deterministic
  (G-SRC-6 PASS), so a single render per arm is the registered observation;
  we still render twice per arm to *demonstrate* repeatability for S1.10.

  Each render is resampled 44.1k -> 16k and transcribed with Qwen3-ASR-1.7B
  (language="Cantonese"), exactly as dr2_v0_ablation.py P2 did. Character
  error rate (CER) via gate1_asr_baseline.cer; char accuracy = 1 - CER/len.

Gates:
  S1.10 G-SRC-10: relative to SRC-A's 0/7 baseline, any repeatable non-zero
      char accuracy on SRC-B is the first real step; 0/7 repeated falsifies
      LF_TEMPORAL_STRUCTURE_DEFICIT.
  S1.11 G-SRC-8 Entry Spec (ordered, any failure blocks the next):
      Gate 0 self-check >= 80% (all 14 renders finite, no clipping,
          duration match)   -> machine check
      Gate 1 word/char recognition >= 0.85 -> machine check (ASR char acc)
      Gate 2 quick listen >= 0.70 -> owner listen (PERCEPTUAL AUTHORITY;
          recorded here as PENDING_OWNER, not substituted by a proxy)

Run:  python -X utf8 src_b_asr_entry.py
Out:  src_b_asr_entry_out.json
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import librosa

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import tract.source_model as sm  # noqa: E402
from gate1_asr_baseline import cer  # noqa: E402
from qwen_asr import Qwen3ASRModel  # noqa: E402
from src_b_measure import (  # noqa: E402
    trajectory_for, render_source, render_with_source, source_tracks)

BASE = ROOT
SR = 44100
SR16 = 16000
RD = 1.1
AIRFLOW = 0.4
ASPIRATION = 0.02
ARM = "src_b_temporal"

HELDOUT = ROOT / "src_b_heldout_out.json"
OUT = ROOT / "src_b_asr_entry_out.json"
QWEN_MODEL = (
    "D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
    "Qwen3-ASR-1.7B")


def sha16(arr) -> str:
    return hashlib.sha256(np.ascontiguousarray(
        np.asarray(arr, dtype=np.float64)).tobytes()).hexdigest()[:16]


def char_acc(ref: str, hyp: str) -> float:
    if not ref:
        return 0.0
    return max(0.0, 1.0 - cer(ref, hyp) / len(ref))


def load_battery_phase_b():
    payload = json.loads(HELDOUT.read_text(encoding="utf-8"))
    return [it for it in payload["battery"]
            if it["kind"] == "phase_b_sequence"], payload["battery_sha256"]


def render_both(traj):
    """Render SRC-A and SRC-B, return (y_a, y_b, t_src_a, t_src_b)."""
    f0, dur_s, n_src, f0_traj = source_tracks(traj)
    spec = sm.SourceSpec(f0_t_hz=f0_traj, n_out=n_src,
                         sample_rate=SR, controls={
                             "rd": RD, "airflow": AIRFLOW,
                             "aspiration": ASPIRATION})
    u_a = sm.to_float64(sm.render_source(spec, None)).reshape(-1)
    u_b = sm.to_float64(sm.render_source(spec, ARM)).reshape(-1)
    y_a = np.asarray(render_with_source(traj, u_a), dtype=np.float64)
    y_b = np.asarray(render_with_source(traj, u_b), dtype=np.float64)
    return y_a, y_b


def to16(y):
    return librosa.resample(y, orig_sr=SR, target_sr=SR16)


def render_selfcheck(y, dur_s):
    """Gate 0 self-check items for one render."""
    y = np.asarray(y, dtype=np.float64)
    peak = float(np.abs(y).max()) if y.size else 0.0
    finite = bool(np.isfinite(y).all())
    # clipping: samples at exactly +/-1.0 (post-normalisation ceiling 0.8)
    clipped = bool((np.abs(y) >= 0.999).any())
    dur_ok = bool(abs(len(y) / SR - dur_s) < 0.05)
    rms = float(np.sqrt(np.mean(y ** 2)) + 1e-18)
    return {
        "finite": finite, "no_clip": not clipped,
        "duration_match": dur_ok, "peak": round(peak, 4), "rms": round(rms, 6),
        "ok": finite and not clipped and dur_ok,
    }


def main() -> int:
    battery, frozen_sha = load_battery_phase_b()
    assert len(battery) == 7, f"expected 7 Phase-B items, got {len(battery)}"

    # --- registry: arm known, not active until we activate ----------------
    from differentiable.source_arms_temporal import register as register_arm
    register_arm()
    sm.activate_source(ARM)
    assert ARM in sm.active_sources()

    # --- load ASR model ----------------------------------------------------
    t0 = time.perf_counter()
    asr_model = Qwen3ASRModel.from_pretrained(
        QWEN_MODEL, dtype="float32", device_map="cpu", max_new_tokens=64)
    asr_load_s = time.perf_counter() - t0

    rows = []
    t_start = time.perf_counter()
    for si, item in enumerate(battery):
        truth = item["chars"]
        traj = trajectory_for(item)
        dur_s = max(0.02, float(traj.duration_ms) / 1000.0)

        # render each arm twice to demonstrate repeatability (S1.10)
        renders = {}
        for arm_name, arm_flag in (("A", False), ("B", True)):
            ys = []
            for rep in range(2):
                y_a, y_b = render_both(traj)
                ys.append(y_b if arm_flag else y_a)
            renders[arm_name] = ys

        # ASR: each arm's first render (deterministic -> rep identical)
        asr = {}
        for arm_name in ("A", "B"):
            y16 = to16(renders[arm_name][0])
            t_asr = time.perf_counter()
            res = asr_model.transcribe(audio=(y16, SR16), language="Cantonese")
            t_asr = time.perf_counter() - t_asr
            hyp = res[0].text.strip() if res else ""
            c = cer(truth, hyp)
            acc = char_acc(truth, hyp)
            asr[arm_name] = {
                "hyp": hyp, "cer": c, "char_acc": round(acc, 4),
                "n_ref": len(truth), "n_hyp": len(hyp),
                "asr_s": round(t_asr, 3),
            }

        # repeatability: second render must be bit-identical to first
        rep_ok = {}
        for arm_name in ("A", "B"):
            rep_ok[arm_name] = bool(
                np.array_equal(renders[arm_name][0], renders[arm_name][1]))

        # Gate 0 self-check
        sc = {}
        for arm_name in ("A", "B"):
            sc[arm_name] = render_selfcheck(renders[arm_name][0], dur_s)
        gate0_pass = all(sc[a]["ok"] for a in ("A", "B"))

        rows.append({
            "si": si, "chars": truth, "truth": truth,
            "dur_s": round(dur_s, 4),
            "A": {"asr": asr["A"], "repeatable": rep_ok["A"],
                  "selfcheck": sc["A"]},
            "B": {"asr": asr["B"], "repeatable": rep_ok["B"],
                  "selfcheck": sc["B"]},
            "gate0_pass": gate0_pass,
            "delta_char_acc": round(asr["B"]["char_acc"]
                                    - asr["A"]["char_acc"], 4),
        })
        print(f"  {si+1}/7 {truth}: A acc={asr['A']['char_acc']:.3f} "
              f"hyp={asr['A']['hyp']!r} | B acc={asr['B']['char_acc']:.3f} "
              f"hyp={asr['B']['hyp']!r} | repA={rep_ok['A']} repB={rep_ok['B']}")

    # --- S1.10: G-SRC-10 --------------------------------------------------
    a_acc = [r["A"]["asr"]["char_acc"] for r in rows]
    b_acc = [r["B"]["asr"]["char_acc"] for r in rows]
    src_a_nonzero = sum(1 for x in a_acc if x > 0)
    src_b_nonzero = sum(1 for x in b_acc if x > 0)
    src_b_better = sum(1 for r in rows
                       if r["B"]["asr"]["char_acc"] > r["A"]["asr"]["char_acc"])
    src_b_repeatable_nonzero = sum(1 for r in rows
                                   if r["B"]["repeatable"]
                                   and r["B"]["asr"]["char_acc"] > 0)

    g10_pass = src_b_repeatable_nonzero > 0
    g10_note = (
        "SRC-B has repeatable non-zero intelligibility on Phase-B "
        if g10_pass else
        "SRC-B repeats 0/7 on Phase-B -> falsifies LF_TEMPORAL_STRUCTURE_DEFICIT"
    )

    # --- S1.11: G-SRC-8 Entry Spec ---------------------------------------
    gate0_items = sum(1 for r in rows if r["gate0_pass"])
    gate0_rate = gate0_items / len(rows)
    gate0_pass = gate0_rate >= 0.80

    # Gate 1: char recognition >= 0.85 on SRC-B (better arm), all 7 sequences
    gate1_best = max(b_acc)
    gate1_all = all(x >= 0.85 for x in b_acc)
    gate1_pass = gate1_all  # Entry Spec requires all sequences to clear

    # Gate 2: quick listen >= 0.70 -> owner listen, not machine-substitutable
    gate2_status = "PENDING_OWNER_LISTEN"
    gate2_note = ("Gate 2 (quick listen >= 0.70) is an owner-listening "
                  "judgment under PERCEPTUAL AUTHORITY; no machine proxy "
                  "substitutes for it. Blocked until Gate 1 passes.")

    entry_order_ok = gate0_pass and (gate1_pass if gate0_pass else False)
    # Ordered: Gate 1 only evaluated if Gate 0 passed; Gate 2 only if Gate 1 passed.
    entry_blocked = []
    if not gate0_pass:
        entry_blocked.append("Gate 0")
    if gate0_pass and not gate1_pass:
        entry_blocked.append("Gate 1")
    if gate0_pass and gate1_pass:
        entry_blocked.append("Gate 2: owner listen pending")

    # --- assemble ----------------------------------------------------------
    checks = []

    def add(name, level, ok, detail):
        checks.append({"gate": name, "level": level,
                       "pass": None if ok is None else bool(ok),
                       "detail": detail})

    add("G-SRC-10_sequence_intelligibility", "JUDGMENT", g10_pass, {
        "baseline_SRC_A_0_7": f"{src_a_nonzero}/7 nonzero",
        "SRC_B_nonzero": f"{src_b_nonzero}/7",
        "SRC_B_repeatable_nonzero": f"{src_b_repeatable_nonzero}/7",
        "SRC_B_better_than_A": f"{src_b_better}/7",
        "A_char_acc": [round(x, 4) for x in a_acc],
        "B_char_acc": [round(x, 4) for x in b_acc],
        "verdict": ("PASS: repeatable non-zero on SRC-B"
                    if g10_pass else
                    "FAIL: 0/7 repeated -> LF_TEMPORAL_STRUCTURE_DEFICIT falsified"),
        "note": g10_note,
    })
    add("G-SRC-8_entry_gate0_selfcheck", "JUDGMENT", gate0_pass, {
        "rate": round(gate0_rate, 4), "bar": 0.80,
        "items_passing": f"{gate0_items}/{len(rows)}",
        "per_item": [r["gate0_pass"] for r in rows],
    })
    add("G-SRC-8_entry_gate1_recognition", "JUDGMENT", gate1_pass, {
        "best_char_acc": round(gate1_best, 4), "bar": 0.85,
        "all_sequences_clear": gate1_all,
        "per_sequence": [round(x, 4) for x in b_acc],
        "note": "Ordered after Gate 0; not evaluated if Gate 0 fails.",
    })
    add("G-SRC-8_entry_gate2_quick_listen", "JUDGMENT", None, {
        "status": gate2_status,
        "bar": 0.70,
        "note": gate2_note,
        "blocked_by": entry_blocked,
    })

    evidence = {
        "gate": "src_b_asr_entry (S1.10-S1.11)",
        "date": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "dr": "docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2)",
        "checklist": "docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md S1.10-S1.11",
        "experiment_identity": "SRC-2026-12 Phase 1 (SRC-B ASR + Entry Spec)",
        "heldout_battery_sha256": frozen_sha,
        "n_sequences": len(battery),
        "asr_model": QWEN_MODEL,
        "asr_load_s": round(asr_load_s, 2),
        "registered_source_settings": {"rd": RD, "airflow": AIRFLOW,
                                       "aspiration": ASPIRATION},
        "chain": "render_with_source (DR-2 P2 downstream: KL waveguide, "
                 "GLOTTAL_FLOW_GAIN, 0.8 normalisation)",
        "all_pass": (g10_pass and gate0_pass and gate1_pass),
        "checks": checks,
        "sequences": rows,
        "elapsed_s": round(time.perf_counter() - t_start, 2),
    }
    def _plain(obj):
        if isinstance(obj, dict):
            return {str(k): _plain(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_plain(v) for v in obj]
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        return obj
    Path(OUT).write_text(json.dumps(_plain(evidence), indent=1,
                              ensure_ascii=False), encoding="utf-8")

    for c in checks:
        tag = ("PASS" if c["pass"] is True else
               "FAIL" if c["pass"] is False else "----")
        print("%s %-40s %s" % (tag, c["gate"], c["level"]))
    print("sequences", len(battery), "elapsed", evidence["elapsed_s"], "s")
    print("S1.10: SRC-A nonzero", src_a_nonzero, "/7 | SRC-B nonzero",
          src_b_nonzero, "/7 | SRC-B repeatable nonzero",
          src_b_repeatable_nonzero, "/7")
    print("S1.11: Gate0 rate", round(gate0_rate, 3),
          "| Gate1 best", round(gate1_best, 3),
          "| Gate2", gate2_status)
    print("Entry blocked:", entry_blocked or "none (Gate2 pending owner)")
    print("wrote", OUT.name)
    return 0 if (g10_pass and gate0_pass) else 1


if __name__ == "__main__":
    raise SystemExit(main())
