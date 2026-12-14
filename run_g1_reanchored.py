# -*- coding: utf-8 -*-
"""run_g1_reanchored.py — G1 Amendment 01 execution (actions 3+4):
re-anchored first-instance fit (multi-init + per-term authority logs),
then V2 (source-filter decoupling) + V3 (legal-domain) acceptance.
Evidence: yueding_012_render/sample_learner_g1_reanchored_out.json
"""
from __future__ import annotations

import json
from pathlib import Path

import librosa
import numpy as np
import torch

from differentiable.sample_learner_engine import (
    DEFAULT_WEIGHTS, _flow_and_y, comb_shape, fit_instance, multi_init,
    precompute_ir)
from differentiable.sample_learner_gates import (
    build_legality_table, ir_fingerprint, v2_decoupling_check,
    v3_legality_check)
from differentiable.diff_glottal_f0t import DifferentiableGlottalModelF0T

SR = 22050
OUT = Path("yueding_012_render")
WORD_IDX = 6


def main() -> int:
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    s = cons["syllables"][WORD_IDX]
    f0_seg = np.array(s["f0_t"], dtype=float)
    f0_seg = f0_seg[f0_seg > 5.0]
    f0_med = float(np.median(f0_seg))
    real, sr = librosa.load(OUT / "real.wav", sr=SR, mono=True)
    a = int((s["t0_s"] + s["initial"]["dur_s"]) * SR)
    b = int((s["t0_s"] + s["initial"]["dur_s"] + s["nucleus"]["dur_s"]) * SR)
    real_seg = torch.tensor(real[a:b], dtype=torch.float32)
    f0_t = torch.tensor(f0_seg, dtype=torch.float32)
    from render_sentence_runtime import a44_of
    areas = np.asarray(a44_of(s["nucleus"]["final"]), dtype=np.float32)
    ir = precompute_ir(areas, sample_rate=SR)
    table = build_legality_table()
    row = table[f"w{WORD_IDX}_{s['hanzi']}"]
    print(f"instance w{WORD_IDX} {s['hanzi']}  f0_med={f0_med:.1f} Hz  "
          f"classes={row['phoneme_classes']}")

    # ---- re-anchored multi-init fit (mandatory logging) ------------------
    mi = multi_init(real_seg, f0_t, ir, dict(DEFAULT_WEIGHTS),
                    inits=(0.8, 1.1, 1.7), max_iter=12)
    for r in mi["runs"]:
        print(f"  init {r['init_rd']}: theta={r['theta_final']} "
              f"loss={r['loss_final']} viol={r['legality_violations']}")
    print(f"final_rd_spread={mi['final_rd_spread']} -> "
          f"{mi['under_constraint_verdict']}")

    # ---- pick the instance closest to the real comb SHAPE ----------------
    def shape_dist(theta):
        op = DifferentiableGlottalModelF0T(sample_rate=SR, rd_init=theta["rd"],
                                           aspiration_init=theta["aspiration"])
        with torch.no_grad():
            op.airflow_raw.fill_(0.4)
            _, y = _flow_and_y(op, ir[None, None, :], f0_t, real_seg.numel())
        sy = comb_shape(y, f0_med, SR).detach().numpy()
        sr_ = comb_shape(real_seg, f0_med, SR).detach().numpy()
        return float(np.abs(sy - sr_).mean()), y.detach().numpy()

    scored = []
    for r in mi["runs"]:
        d, ynp = shape_dist(r["theta_final"])
        scored.append({"theta": r["theta_final"], "shape_dist_db": round(d, 2),
                       "y": ynp})
        print(f"  theta {r['theta_final']}: comb-shape dist = {d:.2f} dB")
    best = min(scored, key=lambda x: x["shape_dist_db"])

    # ---- V2: source-filter decoupling ------------------------------------
    def render_rd(rd):
        op = DifferentiableGlottalModelF0T(sample_rate=SR, rd_init=rd,
                                           aspiration_init=best["theta"][
                                               "aspiration"])
        with torch.no_grad():
            op.airflow_raw.fill_(0.4)
            _, y = _flow_and_y(op, ir[None, None, :], f0_t,
                               real_seg.numel())
        return y.detach().numpy()

    y_base = render_rd(best["theta"]["rd"])
    fp = ir_fingerprint(ir)
    v2 = v2_decoupling_check(y_base, render_rd(0.8), render_rd(2.0), SR,
                             f0_med, ir_fingerprint=fp,
                             ir_fingerprint_ref=fp)
    print("V2 decoupling:", v2)

    # ---- V3: legal-domain acceptance -------------------------------------
    from differentiable.sample_learner_engine import comb_prominence
    comb = comb_prominence(best["y"], SR)
    v3 = v3_legality_check(best["theta"], comb, row)
    print("V3 legality:", v3)

    g1 = {"pass": bool(v2["pass"] and v3["pass"]),
          "v2": v2, "v3": v3, "best_theta": best["theta"],
          "comb_shape_dist_db": best["shape_dist_db"],
          "note": "G1 first-instance acceptance under the re-anchored "
                  "target (Amendment 01); G2/G3 remain locked in order"}
    Path(OUT / "sample_learner_g1_reanchored_out.json").write_text(
        json.dumps({"instance": f"w{WORD_IDX}_{s['hanzi']}",
                    "reanchored": True, **mi,
                    "shape_scores": [{k: v for k, v in sc.items()
                                      if k != "y"} for sc in scored],
                    "g1": g1}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("G1 verdict:", "PASS" if g1["pass"] else "FAIL",
          "-> sample_learner_g1_reanchored_out.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
