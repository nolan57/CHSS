# -*- coding: utf-8 -*-
"""run_g2_batch.py — G2 batch acceptance (Sample Learner Ruling):
fit ALL 12 words (per-instance AbsS, re-anchored target, multi-init),
record every instance into the store (knowledge assets), run V7
same-phoneme variance clustering, V11 clicks re-probe per fitted word,
V13 legal-domain/artifact checks.

Evidence: yueding_012_render/sample_learner_g2_batch_out.json
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import librosa
import numpy as np
import torch

from differentiable.diff_glottal_f0t import DifferentiableGlottalModelF0T
from differentiable.sample_learner_engine import (
    DEFAULT_WEIGHTS, _flow_and_y, comb_shape, fit_instance, multi_init,
    precompute_ir)
from differentiable.sample_learner_gates import (
    assert_legal, build_legality_table)
from differentiable.sample_learner_harnesses import click_probe
from differentiable.sample_learner_store import SampleLearnerStore

SR = 22050
OUT = Path("yueding_012_render")


def main() -> int:
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    real, sr = librosa.load(OUT / "real.wav", sr=SR, mono=True)
    table = build_legality_table()
    store = SampleLearnerStore(path=str(OUT / "sample_learner_store.json"),
                               initial_rd=1.1)
    instances, rows = [], []
    for i, s in enumerate(cons["syllables"]):
        key = f"w{i}_{s['hanzi']}"
        f0_seg = np.array(s["f0_t"], dtype=float)
        f0_seg = f0_seg[f0_seg > 5.0]
        if len(f0_seg) < 4:
            print(f"  {key}: skipped (thin contour)")
            continue
        f0_med = float(np.median(f0_seg))
        a = int((s["t0_s"] + s["initial"]["dur_s"]) * SR)
        b = int((s["t0_s"] + s["initial"]["dur_s"]
                 + s["nucleus"]["dur_s"]) * SR)
        real_seg = torch.tensor(real[a:b], dtype=torch.float32)
        f0_t = torch.tensor(f0_seg, dtype=torch.float32)
        from render_sentence_runtime import a44_of
        areas = np.asarray(a44_of(s["nucleus"]["final"]),
                           dtype=np.float32)
        ir = precompute_ir(areas, sample_rate=SR)
        mi = multi_init(real_seg, f0_t, ir, dict(DEFAULT_WEIGHTS),
                        inits=(0.8, 1.1, 1.7), max_iter=10)

        def shape_dist(theta):
            op = DifferentiableGlottalModelF0T(
                sample_rate=SR, rd_init=theta["rd"],
                aspiration_init=theta["aspiration"])
            with torch.no_grad():
                op.airflow_raw.fill_(0.4)
                _, y = _flow_and_y(op, ir[None, None, :], f0_t,
                                   real_seg.numel())
            sy = comb_shape(y, f0_med, SR).detach().numpy()
            sr_ = comb_shape(real_seg, f0_med, SR).detach().numpy()
            return float(np.abs(sy - sr_).mean()), y.detach().numpy()

        scored = []
        for r in mi["runs"]:
            d, ynp = shape_dist(r["theta_final"])
            scored.append((d, r, ynp))
        best_d, best_r, best_y = min(scored, key=lambda x: x[0])
        theta = best_r["theta_final"]
        legality_v = assert_legal(theta, table[key])
        clicks = click_probe(best_y.astype(np.float64), SR)
        store.record(instance_id=key,
                     phoneme_key=f"nucleus:{s['nucleus']['final']}",
                     theta=theta,
                     confidence=round(1.0 / (1.0 + best_d / 10.0), 3),
                     flags=table[key]["phoneme_classes"],
                     legality="pass" if not legality_v else
                             f"violations:{legality_v}",
                     observables={"comb_shape_dist_db": round(best_d, 2),
                                  "multi_init_spread": mi["final_rd_spread"]},
                     timestamp=datetime.now().isoformat(timespec="seconds"))
        rows.append({"key": key, "final": s["nucleus"]["final"],
                     "theta": theta, "shape_dist_db": round(best_d, 2),
                     "spread": mi["final_rd_spread"],
                     "clicks": len(clicks),
                     "legal": not legality_v})
        print(f"  {key}: theta={theta} dist={best_d:.2f}dB "
              f"spread={mi['final_rd_spread']} clicks={len(clicks)} "
              f"legal={not legality_v}")

    store.save()
    # ---- V7: same-phoneme variance clustering ---------------------------
    d = store.data
    per_ph = d.get("per_phoneme_variance", {})
    v7 = {"per_phoneme": per_ph, "verdict": None}
    rd_stds = [v["rd"]["std"] for v in per_ph.values() if "rd" in v]
    if rd_stds:
        within = float(np.mean(rd_stds))
        cross = float(np.std([r["theta"]["rd"] for r in rows]))
        v7["within_phoneme_rd_std"] = round(within, 3)
        v7["cross_phoneme_rd_std"] = round(cross, 3)
        v7["verdict"] = ("CLUSTERED — rd is phoneme-conditional knowledge"
                         if within < cross else
                         "SCATTERED — no phoneme structure (under-constraint)")
    print("V7:", {k: v7[k] for k in v7 if k != "per_phoneme"})

    out = {"gate": "G2 batch acceptance",
           "n_instances": len(rows), "rows": rows, "v7": v7,
           "v11_clicks_total": sum(r["clicks"] for r in rows),
           "v13_legal_all": all(r["legal"] for r in rows),
           "store": str(OUT / "sample_learner_store.json"),
           "status": "G2 evidence recorded; V10 (A/B listen) pending; "
                     "G3 next"}
    Path(OUT / "sample_learner_g2_batch_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("out ->", OUT / "sample_learner_g2_batch_out.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
