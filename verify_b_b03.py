"""B-b-03 gate: phoneme track into the 100-fps DSS1 stream — score IR ->
phoneme timeline -> PHN1 binary -> C++ FrameStreamVoice consumer, end to end,
with NO trained models anywhere in the causality chain (rule-based 6D draft +
physical L3 waveguide; the C++ gate links no ONNX Runtime).

Run: python -X utf8 verify_b_b03.py
Out: b_b03_out.json  (evidence), b3_out/ (artifacts per case)
"""
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import time

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUTDIR = os.path.join(BASE, "b3_out")
GATE = os.path.join(CPP, "eng_b3_p.exe")
ASSETS = os.path.join(CPP, "ctrl_assets.bin")

sys.path.insert(0, BASE)
import score_interpreter as si

CASES = ["opencpop", "synth"]


def build_gate():
    if os.path.isfile(GATE):
        return
    import subprocess
    cmd = ("call D:\\Applications\\VisualStudio\\VC\\Auxiliary\\Build\\"
           "vcvars64.bat >nul 2>&1 && cl /nologo /O2 /std:c++17 /EHsc "
           "/utf-8 eng_b3_main.cpp /Fe:eng_b3_p.exe")
    r = subprocess.run(["cmd", "/c", cmd], cwd=CPP, capture_output=True,
                       text=True)
    if not os.path.isfile(GATE):
        raise RuntimeError("eng_b3_p.exe build failed: " + r.stdout +
                           r.stderr)


def sha_bytes(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_phn_bin(path):
    with open(path, "rb") as f:
        blob = f.read()
    magic = blob[:4]
    T, fps = struct.unpack("<2i", blob[4:12])
    ids = np.frombuffer(blob[12:12 + 4 * T], dtype="<i4").copy()
    off = 12 + 4 * T
    n_tokens = struct.unpack("<i", blob[off:off + 4])[0]
    off += 4
    tokens = []
    for _ in range(n_tokens):
        ln = struct.unpack("<i", blob[off:off + 4])[0]
        off += 4
        tokens.append(blob[off:off + ln].decode("utf-8"))
        off += ln
    assert off == len(blob), "PHN1 trailing bytes"
    return magic, T, fps, ids, tokens


def run_case(name, ir, checks, detail):
    t0 = time.time()
    T = int(math.ceil(ir.duration() * si.FPS)) + 1
    draft = si.build_expression(ir, T)          # rule-based, trained-free
    ids, tokens, segs = si.build_phn_timeline(ir, T)

    frames_path = os.path.join(OUTDIR, f"{name}.frames.bin")
    phn_path = os.path.join(OUTDIR, f"{name}.phn.bin")
    si.export_frames_bin(draft, frames_path)
    si.export_phn_bin(ids, tokens, phn_path)

    # ── A1 backcompat: DSS1 6D contract untouched ─────────────────────────
    with open(frames_path, "rb") as f:
        hdr = f.read(16)
    magic, Tb, ncol, fps = (hdr[:4],) + struct.unpack("<3i", hdr[4:16])
    A1 = magic == b"DSS1" and ncol == 6 and fps == 100 and Tb == \
        T + (-T) % 100
    checks.append(("A1_DSS1_6D_contract_unchanged", A1,
                   f"magic={magic} T={Tb} ({T} real + pad)"))

    # ── A2 phn export deterministic (byte-identical re-export) ────────────
    si.export_phn_bin(ids, tokens, phn_path + ".2")
    A2 = sha_bytes(phn_path) == sha_bytes(phn_path + ".2")
    os.remove(phn_path + ".2")
    checks.append(("A2_PHN1_export_deterministic", A2,
                   f"sha={sha_bytes(phn_path)[:16]}"))

    # ── A3 frame-aligned IDs: id[k] == active phoneme at t=k*0.01 ─────────
    exp = []
    for k in range(T):
        t = k / si.FPS
        tok = None
        for s, e, p in segs:
            if t < s - 1e-9:
                break
            if t < e - 1e-9:
                tok = p
                break
        exp.append("SP" if tok is None else tok)
    table = {}
    for tk in exp:
        table.setdefault(tk, len(table))
    exp_ids = np.array([table[t] for t in exp], dtype=np.int32)
    # padded frames repeat the last token (DSS1 pad repeats the last 6D row)
    ids_pad = np.concatenate([np.asarray(ids, dtype=np.int32),
                              np.full(int((-T) % 100), int(ids[-1]),
                                      dtype=np.int32)])
    A3 = bool(np.array_equal(ids, exp_ids) and
              np.all(np.asarray(ids) >= 0) and
              np.all(np.asarray(ids) < len(tokens)))
    pad_n = int((-T) % 100)
    A3b = bool((pad_n == 0) or
               np.all(ids_pad[-pad_n:] == int(ids[-1])))
    checks.append(("A3_frame_aligned_phoneme_ids", A3,
                   f"n_frames={T} delta_vs_recompute={int(np.sum(ids != exp_ids))}"))
    checks.append(("A3b_ids_in_slot_range_backed", bool(A3) and A3b,
                   f"ids∈[0,{len(tokens)}) pad_repeat={pad_n}"))

    # ── C++ consumer gate ─────────────────────────────────────────────────
    gate_json = os.path.join(OUTDIR, f"{name}_gate.json")
    r = subprocess.run([GATE, "phnstream", frames_path, phn_path, ASSETS,
                        gate_json], capture_output=True, text=True,
                       timeout=900, cwd=CPP)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"gate rc={r.returncode}: {r.stderr}")
    with open(gate_json, encoding="utf-8") as f:
        g = json.load(f)
    G = g["gates"]
    # G1 parse determinism door-to-door (C++ double parse) already SHA-gated
    checks.append(("G1_phn_contract_parse", bool(G["G1_phn_contract_parse_deterministic"]),
                   f"sha16={g.get('phn_sha16')}"))
    checks.append(("G1b_codes_in_range", bool(G["G1b_phn_codes_in_range"]),
                   f"n_tokens={g.get('phn_tokens')}"))
    checks.append(("G2_runs_tile_windows", bool(G["G2_phn_runs_tile_windows"]),
                   f"windows={g.get('windows')}"))
    checks.append(("G3_stream_vs_offline_bit_identical",
                   bool(G["G3_stream_vs_offline_bit_identical"]),
                   f"sha={g.get('render_sha16_no_phn')}"))
    checks.append(("G4_6d_backward_compat", bool(G["G4_6d_backward_compat"]),
                   ""))
    checks.append(("G5_a17_determinism", bool(G["G5_a17_determinism"]), ""))
    checks.append(("G6_zero_alloc", bool(G["G6_zero_alloc"]),
                   f"delta={g.get('alloc_delta_steady_state')}"))
    checks.append(("G3z_finite_bounded", bool(G["G3z_render_finite_bounded"]),
                   f"max_abs={g.get('render_max_abs')}"))

    # ── A5 C++ decode cross-check (transport-level evidence) ───────────────
    dec = np.fromfile(os.path.join(CPP, "phn_decode.bin"), dtype="<i4")
    dec_tokens = open(os.path.join(CPP, "phn_tokens.txt"), encoding="utf-8") \
        .read().splitlines()
    A5 = bool(np.array_equal(dec, ids_pad) and dec_tokens == tokens)
    checks.append(("A5_Cpp_decode_matches_python_export", A5,
                   f"decode_T={len(dec)} tokens={len(dec_tokens)}"))

    # ── A6 timeline runs tile each window, codes/tokens valid ──────────────
    tl = open(os.path.join(CPP, "phn_timeline.txt"), encoding="utf-8") \
        .read().splitlines()
    A6 = True
    for line in tl:
        w, rest = line.split(" ", 1)
        runs = [p.strip("[]").split(",") for p in rest.strip().split("] [")]
        if not w.startswith("W") or not runs or runs[0][0] == "":
            A6 = False
            break
        prev_end = 0
        for code_s, tok_s, a_s, b_s in runs:
            code, a, b = int(code_s), int(a_s), int(b_s)
            if not (0 <= code < len(tokens)) or a != prev_end or b > 100 \
                    or tok_s != tokens[code]:
                A6 = False
                break
            prev_end = b
        if prev_end != 100:
            A6 = False
    checks.append(("A6_timeline_runs_tile_100", A6,
                   f"windows={len(tl)}"))

    # ── A7 render artifact byte-identity (Python-side double check) ─────────
    with open(os.path.join(CPP, "phn_render_with.bin"), "rb") as f:
        rw = f.read()
    with open(os.path.join(CPP, "phn_render_without.bin"), "rb") as f:
        rwo = f.read()
    with open(os.path.join(CPP, "phn_render_reference.bin"), "rb") as f:
        rr = f.read()
    A7 = rw == rwo == rr
    checks.append(("A7_render_with_without_reference_bit_equal", A7,
                   f"bytes={len(rw)}"))

    # keep per-case artifacts
    for name2 in ("phn_decode.bin", "phn_tokens.txt", "phn_timeline.txt",
                  "phn_render_with.bin", "phn_render_without.bin",
                  "phn_render_reference.bin"):
        src = os.path.join(CPP, name2)
        if os.path.exists(src):
            os.replace(src, os.path.join(OUTDIR, f"{name}__{name2}"))
    detail["T_real"] = T
    detail["T_padded"] = int(Tb)
    detail["phn_tokens"] = tokens
    detail["n_syllables"] = len(ir.syllables)
    detail["n_phn_segs"] = len(si._phn_segments(ir))
    detail["elapsed_s"] = round(time.time() - t0, 1)
    return all(ok for _, ok, _ in checks)


def opencopop_case():
    ann = os.path.join(BASE, "data_pipeline", "data02_out", "ann",
                       "acesinger_10_2044001628.json")
    ir = si.from_opencpop_ann(ann)
    return ir


def synth_case():
    notes = [
        si.Note(60.0, 0.10, 0.60, 0.7),
        si.Note(64.0, 0.60, 1.10, 0.8),
        si.Note(None, 1.10, 1.30),
        si.Note(67.0, 1.30, 1.90, 0.6),
        si.Note(69.0, 1.90, 2.40, 0.6),
    ]
    syl = [
        si.Syllable("yi", "y", "i", 0.10, 0.60),
        si.Syllable("zhen", "zh", "en", 0.60, 1.10),
        si.Syllable("AP", "AP", "AP", 1.10, 1.30),
        si.Syllable("guang", "g", "uang", 1.30, 2.40),
    ]
    ir = si.ScoreIR(notes=notes, syllables=syl,
                    phrases=[(0.10, 1.10), (1.30, 2.40)], name="synth")
    return ir


def main():
    t0 = time.time()
    os.makedirs(OUTDIR, exist_ok=True)
    build_gate()
    results = {"ok": True, "cases": {}, "gates": {}, "notes": []}
    for name in CASES:
        ir = opencopop_case() if name == "opencpop" else synth_case()
        checks, detail = [], {}
        ok = run_case(name, ir, checks, detail)
        results["cases"][name] = {
            "ok": ok,
            "gates": {c[0]: bool(c[1]) for c in checks},
            "detail": detail,
        }
        results["gates"][name] = bool(ok)
        results["ok"] = bool(results["ok"] and ok)
        for cname, cok, cd in checks:
            print(f"[{'PASS' if cok else 'FAIL'}] {name}: {cname}"
                  + (f"  ({cd})" if cd else ""), flush=True)
    results["notes"] = [
        "B-b-03 causality chain is TRAINED-FREE: 6D stream = rule-based "
        "build_expression (no CGA/torch); phoneme track = annotation/syllable "
        "timeline; C++ gate eng_b3_p.exe links no ONNX Runtime (L3 "
        "waveguide + DirectMap + FrameStreamVoice only).",
        "PHN1 companion stream: magic + <2i [T,100] + T*<i4 codes + token "
        "table; T padded to 100-frame windows exactly like DSS1.",
        "G3 re-certs the CTRL-04 P2 parity on the REAL 100-fps DSS1 stream "
        "(FrameStreamVoice vs offline frame-ZOH bit-identical).",
        "G4/G5: the phoneme channel is consumed on the same frame grid but "
        "never perturbs the 6D render (backward-compatible), and two full "
        "with-phn runs are SHA-256 identical.",
        "Phoneme pad repeats the last token (DSS1 pad repeats the last 6D "
        "row), so k-alignment is 1:1 across the whole padded stream.",
        "OpenCPOP case uses the annotation's ground-truth per-phoneme timing; "
        "synth case exercises the syllable-derived fallback timeline.",
    ]
    results["elapsed_s"] = round(time.time() - t0, 1)
    with open(os.path.join(BASE, "b_b03_out.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1)
    print("=" * 60)
    npass = sum(1 for c, v in results["gates"].items() if v)
    print(f"RESULT: {npass}/{len(CASES)} cases passed ({results['elapsed_s']}s)")
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())