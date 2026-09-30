# -*- coding: utf-8 -*-
"""dA9_l4v2_pipeline: background round-2 pipeline — render-paired L4 v2.

Stage A (this script, run first): for the 106 aligned B-b-06 clips:
  1. RMVPE f0 driver (same family as the val clips + DDSP-SVC)
  2. jyutping .lab from the npz words_text + shared lexicon
  3. copy wavs into one SOFA input folder (+ dict entries)
Then run SOFA cantonese alignment externally, then dA9_l4v2_render.py,
then dA9_l4v2_train.py.

Usage: python -X utf8 dA9_l4v2_pipeline.py [--stage prep|render|train]
"""
import argparse
import glob
import json
import os
import subprocess
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
DATA = os.path.join(BASE, "data_pipeline", "can_bb06_6d")
WORK = os.path.join(BASE, "data_pipeline", "dA9_l4v2")
SOFA_IN = os.path.join(WORK, "sofa_in")
LEX = os.path.join(BASE, "can_third_party", "jyut6ping3.chars.dict.yaml")
CLIPS_DIR = r"D:\Docs\dataset-tools\datasets\clips"
SOFA_PY = r"D:\Applications\miniconda3\envs\sofa\python.exe"
SOFA_CKPT = r"D:\Docs\SOFA\ckpt\cantonese\best-23-20011.ckpt"
SOFA_ROOT = r"D:\Docs\SOFA"
S2T = json.load(open(os.path.join(BASE, "data_pipeline", "dA9_val",
                                  "dA9_val_prep_out.json"),
                     encoding="utf-8"))  # noqa: F401 (reference only)

RIMES_KEYS = json.load(open(os.path.join(WORK, "rime_map.json"),
                            encoding="utf-8")) if os.path.exists(
    os.path.join(WORK, "rime_map.json")) else None


def load_lexicon():
    chars = {}
    with open(LEX, encoding="utf-8") as f:
        txt = f.read()
    i = txt.find("\n...\n")
    for line in txt[i:].splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0] and parts[0] not in chars:
            chars[parts[0]] = parts[1]
    return chars


def stage_prep():
    """RMVPE f0 + SOFA input folder for all 106 clips."""
    os.makedirs(SOFA_IN, exist_ok=True)
    sys.path.insert(0, r"D:\Docs\SoulX-Singer")
    from preprocess.tools.f0_extraction import RMVPE  # noqa: E402
    import librosa  # noqa: E402
    import soundfile as sf  # noqa: E402
    rm = RMVPE(r"D:/Docs/SoulX-Singer/pretrained_models/"
               r"SoulX-Singer-Preprocess/rmvpe/rmvpe.pt",
               is_half=False, device="cpu")
    lex = load_lexicon()
    from dA9_prep_val import S2T, jyut_to_sofa_tokens  # noqa: E402
    dict_lines = []
    seen = set()
    files = sorted(glob.glob(os.path.join(DATA, "*.npz")))
    n_f0 = n_lab = 0
    for i, fp in enumerate(files):
        clip = os.path.splitext(os.path.basename(fp))[0]
        z = dict(np.load(fp, allow_pickle=False))
        wav = os.path.join(CLIPS_DIR, clip + ".wav")
        if not os.path.exists(wav):
            print("skip", clip, "no wav")
            continue
        y, sr = sf.read(wav)
        if y.ndim > 1:
            y = y.mean(1)
        y16 = librosa.resample(y.astype(np.float64), orig_sr=sr,
                               target_sr=16000)
        f0 = rm.infer_from_audio(y16.astype(np.float32), thred=0.03)
        T = len(z["f0"])
        f0 = np.pad(f0[:T].astype(np.float32), (0, max(0, T - len(f0[:T]))))
        z["f0_pyin"] = z["f0"]
        z["f0"] = f0
        np.savez_compressed(fp, **z)
        n_f0 += 1
        # lab
        words = json.loads(str(z["words_text"])) if z.get("words_text") \
            else []
        syls = []
        for w in words:
            for ch in str(w):
                ch = S2T.get(ch, ch) if isinstance(S2T, dict) else ch
                if ch in lex:
                    syls.append(lex[ch])
        if syls:
            lab = " ".join("".join(c for c in s if not c.isdigit())
                           for s in syls)
            sf.write(os.path.join(SOFA_IN, clip + ".wav"), y, sr)
            with open(os.path.join(SOFA_IN, clip + ".lab"), "w",
                      encoding="utf-8") as f:
                f.write(lab + "\n")
            for s in syls:
                core = "".join(c for c in s if not c.isdigit())
                if core not in seen:
                    toks = jyut_to_sofa_tokens(core)
                    if toks:
                        seen.add(core)
                        dict_lines.append(f"{core}\t{' '.join(toks)}")
            n_lab += 1
        if (i + 1) % 20 == 0:
            print(f"[prep {i+1}/{len(files)}]", flush=True)
    # merge dict with the val-clip dict
    val_dict = os.path.join(BASE, "data_pipeline", "dA9_val",
                            "jyut_sofa.dict")
    if os.path.exists(val_dict):
        for line in open(val_dict, encoding="utf-8").read().splitlines():
            core = line.split("\t")[0]
            if core and core not in seen:
                seen.add(core)
                dict_lines.append(line)
    with open(os.path.join(WORK, "jyut_sofa.dict"), "w",
              encoding="utf-8") as f:
        f.write("\n".join(dict_lines) + "\n")
    print(f"[prep] f0 updated {n_f0}, labs written {n_lab}, "
          f"dict {len(dict_lines)}")


def stage_sofa():
    """SOFA cantonese alignment over the 106-clip folder."""
    subprocess.run([SOFA_PY, "-X", "utf8", "infer.py",
                    "-c", SOFA_CKPT, "-f", SOFA_IN,
                    "-g", "Dictionary",
                    "-d", os.path.join(WORK, "jyut_sofa.dict"),
                    "-if", "lab", "-of", "transcriptions", "-sc"],
                   cwd=SOFA_ROOT, check=True)


def stage_render():
    subprocess.run([sys.executable, "-X", "utf8",
                    os.path.join(BASE, "dA9_l4v2_render.py")],
                   cwd=BASE, check=True)


def stage_train():
    subprocess.run([sys.executable, "-X", "utf8",
                    os.path.join(BASE, "dA9_l4v2_train.py")],
                   cwd=BASE, check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=["prep", "sofa", "render", "train"])
    a = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    {"prep": stage_prep, "sofa": stage_sofa, "render": stage_render,
     "train": stage_train}[a.stage]()
