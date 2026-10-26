# -*- coding: utf-8 -*-
"""build_stop_acceptance_v02: stimulus sets for the Cantonese stop perception
acceptance protocol v0.2 (frozen record:
docs/design/DSS_Stop_Perception_Acceptance_v02_Frozen_2026-10-26.md).

Design constraints from the protocol:
  - Jyutping labels, Cantonese stops, aspiration x place as SEPARATE contrasts
  - uniform vowel (`aa` = final `a:`), tone 1 (flat F0 385 Hz; a 220 Hz variant
    only for the A-set diagnostic), uniform durations
  - A set = diagnostic (2AFC aspiration, 3AFC place); B1/B2 = main acceptance;
    B3 = carrier sentence + 1-7 naturalness; C = ~10 % non-speech attention
    checks that do NOT depend on the TTS quality
  - all labels must be verified by >= 1 Cantonese native speaker BEFORE any
    formal test -> this script also emits native_verify.html (BLOCKING gate)

Run:  python -X utf8 build_stop_acceptance_v02.py
Out:  stop_acc_v02/{A,B1,B2,B3,C}/sheet.html, keys.json, stim/*.wav,
      native_verify.html
"""
from __future__ import annotations

import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "stop_acc_v02")
SR = 44100
F0_MAIN = 385.0
F0_DIAG = 220.0
VOW_MS = 260.0

# (registry onset token, jyutping label, place, aspirated, real-word note)
STOPS = [
    ("p",  "baa1", "labial",   False, "爸/巴 音；字典「爸」= p a:"),
    ("pʰ", "paa1", "labial",   True,  "怕 音；字典「怕」= pʰ a:"),
    ("t",  "daa1", "alveolar", False, "打 音但打为第 2 调 -> 用合法音节 daa1"),
    ("tʰ", "taa1", "alveolar", True,  "合法音节（「塔」= taap 带 -p 韵尾，不采用）"),
    ("k",  "gaa1", "velar",    False, "家 音；字典「家」= k a:"),
    ("kʰ", "kaa1", "velar",    True,  "合法音节（字典「卡」= kʰ a: t = kaat，不采用）"),
]
BY_LABEL = {s[1]: s for s in STOPS}
NATURAL = {"baa1", "paa1", "gaa1"}
ASP_PAIRS = [("baa1", "paa1"), ("daa1", "taa1"), ("gaa1", "kaa1")]
PLACE_PAIRS_UNASP = [("baa1", "daa1"), ("daa1", "gaa1"), ("baa1", "gaa1")]
PLACE_PAIRS_ASP = [("paa1", "taa1"), ("taa1", "kaa1"), ("paa1", "kaa1")]


def write_wav(path, y, sr=SR):
    y = np.asarray(y, dtype=np.float64)
    pk = np.abs(y).max() if y.size else 0.0
    if pk > 1e-9:
        y = y / pk * 0.85                      # uniform peak normalisation
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    os.makedirs(OUT, exist_ok=True)
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    def render_stop(label: str, f0: float = F0_MAIN):
        tok, _jp, place, asp, _note = BY_LABEL[label]
        spec = {"id": tok, "class": "stop", "place": place,
                "aspirated": asp}
        traj = rar.build_cv_trajectory(spec, a44, f0=f0, vow_ms=VOW_MS)
        y, _b, _s = rar.render_traj(traj, f0_regime=str(int(round(f0))))
        return np.asarray(y, dtype=np.float64), traj

    def render_seq(labels, f0=F0_MAIN):
        """Concatenate syllables (carrier sentences) with 20 ms crossfades."""
        if not labels:
            return np.zeros(0)
        parts = []
        for lab in labels:
            y, _ = render_stop(lab, f0)
            parts.append(y)
        out = parts[0]
        for nxt in parts[1:]:
            xf = int(0.020 * SR)
            n = min(xf, len(out), len(nxt))
            out = np.concatenate([out[:-n], out[-n:] * np.linspace(1, 0, n)
                                  + nxt[:n] * np.linspace(0, 1, n), nxt[n:]])
        return out

    sets = {}

    # ---------------- A: diagnostic ----------------
    a_rows, a_stim = [], os.path.join(OUT, "A", "stim")
    os.makedirs(a_stim, exist_ok=True)
    for f0 in (F0_MAIN, F0_DIAG):
        for lab in BY_LABEL:
            y, _ = render_stop(lab, f0)
            name = f"A_{lab}_{int(f0)}.wav"
            write_wav(os.path.join(a_stim, name), y)
            a_rows.append({"stim": name, "label": lab, "f0": f0})
    sets["A"] = {"dir": os.path.join(OUT, "A"), "stim_dir": a_stim,
                 "items": a_rows,
                 "tasks": [
                     {"type": "2AFC_aspiration", "options": ["baa1", "paa1"]},
                     {"type": "2AFC_aspiration", "options": ["daa1", "taa1"]},
                     {"type": "2AFC_aspiration", "options": ["gaa1", "kaa1"]},
                     {"type": "3AFC_place", "options": ["baa1", "daa1", "gaa1"]},
                     {"type": "3AFC_place", "options": ["paa1", "taa1", "kaa1"]},
                 ],
                 "role": "diagnostic (no uniform threshold)"}

    # ---------------- B1: aspiration minimal pairs ----------------
    b1_stim = os.path.join(OUT, "B1", "stim")
    os.makedirs(b1_stim, exist_ok=True)
    b1_rows = []
    for pair in ASP_PAIRS:
        for lab in pair:
            for rep in range(4):
                y, _ = render_stop(lab)
                name = f"B1_{lab}_{rep}.wav"
                write_wav(os.path.join(b1_stim, name), y)
                b1_rows.append({"stim": name, "label": lab, "pair": list(pair),
                                "rep": rep})
    sets["B1"] = {"dir": os.path.join(OUT, "B1"), "stim_dir": b1_stim,
                  "items": b1_rows, "task": "2AFC (same place, aspiration)",
                  "pairs": [list(p) for p in ASP_PAIRS],
                  "role": "main acceptance — aspiration"}

    # ---------------- B2: place contrasts ----------------
    b2_stim = os.path.join(OUT, "B2", "stim")
    os.makedirs(b2_stim, exist_ok=True)
    b2_rows = []
    for pair in PLACE_PAIRS_UNASP + PLACE_PAIRS_ASP:
        for lab in pair:
            for rep in range(3):
                y, _ = render_stop(lab)
                name = f"B2_{lab}_{rep}.wav"
                write_wav(os.path.join(b2_stim, name), y)
                b2_rows.append({"stim": name, "label": lab, "pair": list(pair),
                                "rep": rep})
    sets["B2"] = {"dir": os.path.join(OUT, "B2"), "stim_dir": b2_stim,
                  "items": b2_rows, "task": "2AFC (same aspiration, place)",
                  "pairs": [list(p) for p in PLACE_PAIRS_UNASP + PLACE_PAIRS_ASP],
                  "role": "main acceptance — place"}

    # ---------------- B3: carrier sentence + naturalness ----------------
    b3_stim = os.path.join(OUT, "B3", "stim")
    os.makedirs(b3_stim, exist_ok=True)
    # 我 聽到 __ : ŋɔ: / tʰɛ:ŋ / tɔu  — built from registered onsets + finals
    # 我 聽到 = ŋɔ: + tʰɛ:ŋ + tɔu (legal syllables; no hanzi claim) — the
    # carrier needs arbitrary final+onset sequencing which the current builder
    # does not expose, so B3 is DEFERRED per the protocol's tolerance clause.
    CARRIER_DEFERRED = True
    b3_rows = []
    for lab in ("baa1", "paa1", "daa1", "taa1", "gaa1", "kaa1"):
        # carrier syllables are NOT synthesised yet (see CARRIER_DEFERRED)
        b3_rows.append({"stim": None, "label": lab,
                        "deferred": "carrier sentence rendering not yet "
                                    "supported (sentence-level phoneme "
                                    "sequencing with tones)"})
    sets["B3"] = {"dir": os.path.join(OUT, "B3"), "items": b3_rows,
                  "task": "fill-in + 1-7 naturalness",
                  "role": "context recovery + naturalness",
                  "status": "DEFERRED — see note"}

    # ---------------- C: attention checks (non-speech) ----------------
    c_stim = os.path.join(OUT, "C", "stim")
    os.makedirs(c_stim, exist_ok=True)
    c_rows = []
    for i, (hz, lab) in enumerate(((1000.0, "tone_1k"), (2000.0, "tone_2k"))):
        t = np.arange(int(0.25 * SR)) / SR
        y = 0.5 * np.sin(2 * np.pi * hz * t) * np.hanning(t.size)
        name = f"C_{lab}.wav"
        write_wav(os.path.join(c_stim, name), y)
        c_rows.append({"stim": name, "label": lab})
    sets["C"] = {"dir": os.path.join(OUT, "C"), "stim_dir": c_stim,
                 "items": c_rows,
                 "task": "2AFC on pure tones (independent of TTS quality)",
                 "role": "attention / exclusion",
                 "target_share": "~10 % of the formal trial count"}

    # ---------------- keys ----------------
    keys = {
        "protocol": "Cantonese stop perception acceptance v0.2 (frozen "
                    "2026-10-26)",
        "vowel": "aa (final a:)", "tone": "1 (flat F0 385 Hz; 220 Hz only in A)",
        "jyutping_note": "all A/B items are LEGAL SYLLABLES; real-word "
                         "correspondence: baa1=爸音, paa1=怕音, gaa1=家音; "
                         "daa1/taa1/kaa1 have no matched tone-1 real word "
                         "(see the frozen record §1)",
        "f0_main_hz": F0_MAIN, "f0_diag_hz": F0_DIAG,
        "loudness": "peak-normalised to 0.85 (uniform)",
        "sets": {k: {kk: vv for kk, vv in v.items()
                     if kk not in ("stim_dir",)} for k, v in sets.items()},
    }
    json.dump(keys, open(os.path.join(OUT, "keys.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # ---------------- native verification sheet (BLOCKING) ----------------
    rows_html = []
    for lab in BY_LABEL:
        tok, jp, place, asp, note = BY_LABEL[lab]
        fn = f"A/{lab}_{int(F0_MAIN)}.wav".replace(f"A/{lab}_",
                                                   f"A/A_{lab}_")
        rows_html.append(
            f"<tr><td><b>{jp}</b></td><td>{place}</td>"
            f"<td>{'送气' if asp else '不送气'}</td>"
            f"<td><audio controls src='{fn}'></audio></td>"
            f"<td><select id='v_{jp}'><option>未听</option><option>正确</option>"
            f"<option>不对</option></select> "
            f"<input id='c_{jp}' placeholder='若不对，应为？'/></td>"
            f"<td style='font-size:12px;color:#666'>{note}</td></tr>")
    html = ("<!doctype html><meta charset='utf-8'><title>粤语塞音标签核验</title>"
            "<style>body{font:15px/1.6 system-ui;max-width:1000px;margin:2em auto}"
            "table{border-collapse:collapse;width:100%}td,th{border:1px solid "
            "#ddd;padding:6px}audio{width:180px}</style>"
            "<h1>粤语母语者标签核验（v0.2 §1 前置门）</h1>"
            "<p>请逐条试听：确认该音频听起来是否为标注的音节（同部位、第 1 调、元音 aa）。"
            "若不对，请在最后一列写出你听到的音节（粤拼）。此表通过后才能进行正式测试。</p>"
            "<table><tr><th>标注</th><th>部位</th><th>送气</th><th>音频</th>"
            "<th>核验</th><th>说明</th></tr>" + "".join(rows_html) + "</table>"
            "<p><button onclick='ex()'>导出核验结果 JSON</button></p>"
            "<pre id='o'></pre><script>"
            "function ex(){const o={};document.querySelectorAll('select').forEach(s=>{"
            "const k=s.id.slice(2);o[k]={verdict:s.value,"
            "heard:document.getElementById('c_'+k).value};});"
            "const b=new Blob([JSON.stringify({native_verification:o},null,1)],"
            "{type:'application/json'});const a=document.createElement('a');"
            "a.href=URL.createObjectURL(b);a.download='native_verify_answers.json';"
            "a.click();document.getElementById('o').textContent='exported';}</script>")
    open(os.path.join(OUT, "native_verify.html"), "w", encoding="utf-8").write(html)

    open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8").write(
        "Cantonese stop acceptance v0.2 — stimulus package\n"
        "A/D  diagnostic (2AFC aspiration, 3AFC place)\n"
        "B1   main acceptance: aspiration minimal pairs (4 reps each)\n"
        "B2   main acceptance: place contrasts (3 reps each)\n"
        "B3   DEFERRED (carrier sentence needs sentence-level sequencing)\n"
        "C    attention checks (pure tones, independent of TTS)\n\n"
        "BLOCKING GATE: native_verify.html must be completed by >= 1 Cantonese\n"
        "native speaker before any formal test (protocol v0.2 §1).\n")

    print("built sets:", {k: len(v.get("items", [])) for k, v in sets.items()})
    print("keys     ->", os.path.join(OUT, "keys.json"))
    print("verify   ->", os.path.join(OUT, "native_verify.html"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
