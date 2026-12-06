# -*- coding: utf-8 -*-
"""player_render.py - render one demo phrase to a local wav file.

Called as a subprocess by tools/player_server.py so the HTTP server never
holds the torch/scipy import. Input is the parsed sentence spec (see
tools/jyutping.py) so the server can validate cheaply without torch.

  python -X utf8 tools/player_render.py --spec '[{"onset":"m","final":"a","tone":1}]' --out out.wav
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, help="JSON list of syllable dicts")
    ap.add_argument("--out", required=True)
    ap.add_argument("--base-f0", type=float, default=340.0)
    args = ap.parse_args()

    t0 = time.time()
    spec = json.loads(args.spec)
    from render_sentence_runtime import build_sentence, render_sentence
    import render_audition_runtime as rar
    import numpy as np

    traj = build_sentence(spec, base_f0=args.base_f0, sentence_id="PLAYER")
    y, buf, _state = render_sentence(traj)
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    if y.size == 0 or not np.isfinite(y).all():
        raise SystemExit("render produced no finite audio")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    rar.write_wav(args.out, y, int(buf.sample_rate))
    print(json.dumps({
        "ok": True,
        "wav": os.path.abspath(args.out),
        "sample_rate": int(buf.sample_rate),
        "seconds": round(float(y.size) / float(buf.sample_rate), 3),
        "peak": round(float(np.abs(y).max()), 4),
        "elapsed_s": round(time.time() - t0, 2),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
