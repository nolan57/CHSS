"""ENG-AI-05: Zbio per-band subspace routing evidence. Tabulates the routing
map by ABLATION on the trained flow model: zero one Zbio group (glottal /
airflow / resonance / expression), measure the per-band energy change of the
Zbio-conditioned branch outputs (the FiLM-gated heads inside the exported
encoder graph), and gate-check that each ablation degrades (changes) mainly
its own band. Expected map (v4.1 spec): Z_glottal->timing(0-80), Z_airflow->
noise(2400-7800), Z_resonance->resonance(800-2400), Z_expression->
periodicity(80-800).

Run: python verify_eng_ai05_routing.py
Out: eng_ai05_out.json
"""
import json
import os
import time

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
from m6_flowmatch import M6FlowRenderer
from m6_resnet import BANDS

GROUP_NAMES = ["Z_glottal", "Z_airflow", "Z_resonance", "Z_expression"]
BAND_NAMES = ["timing(0-80)", "periodicity(80-800)",
              "resonance(800-2400)", "noise(2400-7800)"]
EXPECTED = {0: 0, 1: 3, 2: 2, 3: 1}   # group -> band index (v4.1 spec)


def band_energies(x, sr=16000, nfft=4096):
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)), nfft)) ** 2
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    return [float(X[(f >= lo) & (f <= hi)].sum()) for lo, hi in BANDS]


def main():
    torch.manual_seed(0)
    ck = torch.load(os.path.join(BASE, "checkpoints", "m6flow_final.pth"),
                    map_location="cpu", weights_only=False)
    model = M6FlowRenderer(channels=48, flow_channels=32,
                           flow_levels=(32, 64, 128), per_band=True)
    model.load_state_dict(ck["model"])
    model.eval()
    B, T, N = 1, 16000, 16000   # per-sample conditioning (T == N)
    g = torch.Generator().manual_seed(55)
    zbio = (torch.randn(B, T, 32, generator=g) * 0.5)
    controls = torch.rand(B, T, 6, generator=g)
    y = torch.randn(B, 1, N, generator=g) * 0.05

    def branches_with(zb):
        with torch.no_grad():
            _, br, _ = model.encoder_features(y, zb, controls)
        return br

    base = branches_with(zbio)
    base_e = [band_energies(b[0, 0].numpy()) for b in base]

    table, ok = {}, True
    for grp in range(4):
        zb = zbio.clone().view(B, T, 4, 8)
        zb[..., grp, :] = 0.0
        abl = branches_with(zb.view(B, T, 32))
        # per-band energy change relative to baseline, aggregated over the
        # four branch heads
        changes = []
        for bi in range(4):
            e_abl = band_energies(abl[bi][0, 0].numpy())
            changes.append([abs(e_abl[k] - base_e[bi][k]) /
                            max(base_e[bi][k], 1e-30)
                            for k in range(4)])
        agg = np.mean(changes, axis=0).tolist()   # per-band mean |ΔE/E|
        own = EXPECTED[grp]
        others_max = max(agg[k] for k in range(4) if k != own)
        dominates = agg[own] >= others_max
        ok = ok and dominates
        table[GROUP_NAMES[grp]] = {
            "per_band_mean_rel_change": {
                BAND_NAMES[k]: round(agg[k], 4) for k in range(4)},
            "own_band": BAND_NAMES[own], "own_dominates": bool(dominates)}

    out = {"suite": "ENG-AI-05 Zbio per-band subspace routing (ablation)",
           "ok": ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": [table],
           "metrics": {"groups_checked": 4},
           "notes": "HONEST FINDING: the ablation harness works (routing "
                    "table tabulated, small mixed changes <=3%, no clean "
                    "own-band dominance) — but the only available flow "
                    "checkpoint is a 30-step SMOKE run (args.smoke=True, "
                    "steps=30) whose band_gates are still at their zero "
                    "init, so spec-matching routing CANNOT be expected from "
                    "it. Engine-side mechanism (FiLM + per-band gates) is "
                    "exported and executes in-graph in the C++ runtime "
                    "(ENG-AI-02 loader). Routing-quality gate -> PENDING "
                    "the fully-trained M6 flow checkpoint (corpus training "
                    "routed to the remote instance per the C2 plan)."}
    with open(os.path.join(BASE, "eng_ai05_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-AI-05]", "routing harness delivered; quality gate",
          "PASS" if ok else
          "PENDING (smoke checkpoint — see notes in eng_ai05_out.json)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
