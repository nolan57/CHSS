# -*- coding: utf-8 -*-
"""dA9_sweep_remetric: recompute the sweep metrics with the FIXED
articulation-frame mask alignment (schedule mask @100 fps -> MCD frames
@5 ms via repeat x2). Reuses the rendered wavs.
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dA9_render_hybrid import VAL, VOCAB      # noqa: E402
import dA9_schedule as S                      # noqa: E402
from dA9_sweep import mcd_frames              # noqa: E402
from dA9_render_hybrid import RIME_TOKEN_TO_FINAL, FINAL_MAP  # noqa: E402

VAL_CSV = os.path.join(BASE, "data_pipeline", "dA9_val", "sofa",
                       "transcriptions", "transcriptions.csv")
OUT = os.path.join(BASE, "dA9_sweep_out.json")


def artic_mask(clip, T, prm):
    saved = dict(S.PARAMS)
    S.PARAMS.update(prm)
    pid, glot, velum, evg, node, constr = S.build_schedule(VAL_CSV, clip, T)
    S.PARAMS.clear()
    S.PARAMS.update(saved)
    m = (evg > 0) | (velum > 0) | np.array([c is not None for c in constr])
    d = np.convolve(m.astype(float), np.ones(5) / 5, mode="same") > 0
    return d


def main():
    S.VOCAB = VOCAB
    S.RIME_TOKEN_TO_FINAL = RIME_TOKEN_TO_FINAL
    S.FINAL_MAP = FINAL_MAP
    rep = json.load(open(OUT, encoding="utf-8"))
    for vname, res in rep["variants"].items():
        prm = res.get("params") or {}
        mcds, amcds = [], []
        for clip in VAL:
            wav = res["clips"][clip]
            z = np.load(os.path.join(BASE, "data_pipeline", "dA9_val",
                                     clip + ".npz"), allow_pickle=False)
            T = len(z["f0"])
            mask = artic_mask(clip, T, prm)
            mcds.append(mcd_frames(wav, f"real_ref_{clip}.wav"))
            amcds.append(mcd_frames(wav, f"real_ref_{clip}.wav",
                                    mask=np.repeat(mask, 2)))
        res["metrics"] = {
            "variant": vname,
            "mcd_db_mean": round(float(np.nanmean(mcds)), 2),
            "artic_mcd_db_mean": round(float(np.nanmean(amcds)), 2)}
        print(res["metrics"], flush=True)
    ranking = sorted((r["metrics"] for r in rep["variants"].values()),
                     key=lambda m: m["artic_mcd_db_mean"])
    rep["ranking_by_artic_mcd"] = ranking[:4]
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("TOP-4:", [r["variant"] for r in ranking[:4]])


if __name__ == "__main__":
    main()
