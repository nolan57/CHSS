# -*- coding: utf-8 -*-
"""run_p1_p2.py — P1 (消融定权重) + P2 (aspiration-HNR 联动) + multi-init
convergence records, on the word 怕 (the blind-anchored nucleus).

Instance granularity: ONE stable nucleus (R1: tract held fixed -> the
exact LTI IR proxy). Everything is logged to
yueding_012_render/sample_learner_p1_p2_out.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import librosa
import numpy as np
import torch

from differentiable.sample_learner_engine import (
    DEFAULT_WEIGHTS, authority_per_term, comb_prominence, multi_init,
    precompute_ir, run_p1)

SR = 22050
OUT = Path("yueding_012_render")
WORD_IDX = 6                                    # 怕 (blind-anchored word)


def main() -> int:
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    s = cons["syllables"][WORD_IDX]
    t0, nuc = s["t0_s"], s["nucleus"]["dur_s"]
    f0_seg = np.array(s["f0_t"], dtype=float)
    f0_seg = f0_seg[f0_seg > 5.0]

    real, sr = librosa.load(OUT / "real.wav", sr=SR, mono=True)
    a = int((t0 + s["initial"]["dur_s"]) * SR)
    b = int((t0 + s["initial"]["dur_s"] + nuc) * SR)
    real_seg = torch.tensor(real[a:b], dtype=torch.float32)
    f0_t = torch.tensor(f0_seg, dtype=torch.float32)
    print(f"instance: w{WORD_IDX} {s['hanzi']} nucleus "
          f"{real_seg.numel() / SR * 1000:.0f} ms, f0 frames {f0_t.numel()}")

    from render_sentence_runtime import a44_of
    areas = np.asarray(a44_of(s["nucleus"]["final"]), dtype=np.float32)
    ir = precompute_ir(areas, sample_rate=SR)
    print(f"IR precomputed: {ir.numel()} taps")

    # ---- P1: 消融定权重 (11 variants = base + 5 weights x {0.5, 2.0}) --
    variants = {"base": dict(DEFAULT_WEIGHTS)}
    for k, v in DEFAULT_WEIGHTS.items():
        for mult in (0.5, 2.0):
            w = dict(DEFAULT_WEIGHTS)
            w[k] = round(v * mult, 3)
            variants[f"{k}x{mult}"] = w
    p1 = run_p1(real_seg, f0_t, ir, variants, max_iter=8)
    # selection: lowest certification-side H2-H1 distance to the REAL word
    real_gap = p1["base"]["cert_h21_env_db"]        # real anchor measured
    # the anchor is real's own gap — measure it once on real directly:
    from differentiable.sample_learner_engine import H21EnvObservable
    obs = H21EnvObservable(sample_rate=SR)
    gap_r, v_r = obs.forward(real_seg, f0_t)
    anchor = float(gap_r[v_r].mean()) if v_r.any() else 0.0
    for name in p1:
        p1[name]["cert_h21_dist_to_real"] = round(
            abs(p1[name]["cert_h21_env_db"] - anchor), 2)
    chosen = min(p1, key=lambda k: p1[k]["cert_h21_dist_to_real"])
    chosen_weights = p1[chosen]["weights"]
    print(f"P1 chosen weights: {chosen} (H2-H1 dist to real = "
          f"{p1[chosen]['cert_h21_dist_to_real']} dB; real anchor "
          f"{anchor:+.2f} dB)")

    # ---- multi-init convergence records (rd flat-region defense) -------
    mi = multi_init(real_seg, f0_t, ir, chosen_weights,
                    inits=(0.8, 1.1, 1.7), max_iter=10)
    print(f"multi-init: finals={mi['finals']} spread={mi['final_rd_spread']} "
          f"-> {mi['under_constraint_verdict']}")

    # ---- P2: aspiration-HNR linkage verification ------------------------
    base_fit = fit_asp_sweep(real_seg, f0_t, ir, chosen_weights)
    p2 = {"comb_floor_db": 4.0,
          "real_comb_2_4k_db": round(comb_prominence(
              real[a:b].astype(np.float64), SR), 2),
          "sweep": base_fit}
    print("P2 aspiration sweep (comb prominence per aspiration level):")
    for r in p2["sweep"]:
        print(f"  asp={r['aspiration']}: comb={r['comb_db']:.2f} dB "
              f"({'CLAMPED' if r['clamped'] else 'ok'})")

    # ---- per-term authority logs (airflow lesson) ------------------------
    auth = authority_per_term(real_seg, f0_t, ir,
                              {"rd": 1.1, "airflow": 0.4,
                               "aspiration": 0.05},
                              chosen_weights)
    print("per-term authority logs:")
    for pname, terms in auth.items():
        print(f"  {pname}: " + json.dumps(terms))

    out = {"instance": f"w{WORD_IDX}_{s['hanzi']}",
           "p1": {"variants": p1, "chosen": chosen,
                  "chosen_weights": chosen_weights, "real_anchor_db":
                  round(anchor, 2)},
           "multi_init": mi,
           "p2": p2,
           "authority_per_term": auth,
           "gate_status": "G0 CLOSED; P1/P2 landed; G1 first-instance "
                          "acceptance next (V2 decoupling + V3 legality)"}
    Path(OUT / "sample_learner_p1_p2_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("out ->", OUT / "sample_learner_p1_p2_out.json")
    return 0


def fit_asp_sweep(real_seg, f0_t, ir, weights):
    """P2 verification: fit at aspiration 0.02..0.12, measure the comb
    prominence; the guard must clamp levels that break the floor."""
    from differentiable.sample_learner_engine import fit_instance
    rows = []
    for asp in (0.02, 0.05, 0.08, 0.12):
        r = fit_instance(real_seg, f0_t, ir, weights,
                         {"rd": 1.1, "airflow": 0.4, "aspiration": asp},
                         max_iter=8)
        from differentiable.diff_glottal_f0t import \
            DifferentiableGlottalModelF0T
        op = DifferentiableGlottalModelF0T(
            sample_rate=SR, rd_init=r.theta_final["rd"],
            aspiration_init=r.theta_final["aspiration"])
        with torch.no_grad():
            op.airflow_raw.fill_(r.theta_final["airflow"])
            from differentiable.sample_learner_engine import _flow_and_y
            _, y = _flow_and_y(op, ir[None, None, :], f0_t,
                               real_seg.numel())
        cp = comb_prominence(y.detach().numpy(), SR)
        rows.append({"aspiration": r.theta_final["aspiration"],
                     "comb_db": round(cp, 2),
                     "clamped": bool(r.legality_violations > 0)})
    return rows


if __name__ == "__main__":
    raise SystemExit(main())
