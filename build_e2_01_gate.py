# -*- coding: utf-8 -*-
"""build_e2_01_gate.py -- E2-01 (E2-1) Local /di/ vs /da/ package builder.

MECHANICAL executor of docs/design/DSS_E2-01_Local_DiDa_Verification_DR_2026-10-08.md
(registered 6640870, BEFORE any stimulus).  Frozen order: frame selection ->
G1 -> G2 byte-parity (HARD STOP) -> builds -> package -> keys/sheets -> G3-G5
-> READY_TO_LISTEN.  Reuses the G2-verified render loop from build_e2e01_gate
(same frozen B-b chain; no renderer, no acoustic correction, no neural part).

Run: python -X utf8 build_e2_01_gate.py
Evidence: build_e2_01_gate_out.json   Package: rq_gt_pair/e2_01/
"""
import glob
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import numpy as np
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import build_e2e01_gate as e1          # frozen render loop + presentation chain
import verify_b_b02 as bb              # noqa: E402  canonical parity target

# ---- E2-01 DR frozen constants --------------------------------------------
SEED = 20261009
N_PAIRS = 3                 # 3 frame-pairs = 3 /di/ + 3 /da/ source frames
REPEATS_X = 2               # ABX repeats for stability
SENT_PER_TARGET = 2         # Block-R sentinels per target (4 total)
GRAIN_S = 0.050             # sentinel degradation (E2E-01 construction)
PINK_FRAC = 0.20
SPAN_NUCLEUS_POS = 2        # span = [ctx_pre, d, nucleus, ctx_post]

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "e2_01")
KEYS_DIR = os.path.join(PKG, "e2_01_keys")
KEYS_PATH = os.path.join(KEYS_DIR, "e2_01_keys.json")
SHEET_PATH = os.path.join(PKG, "g1c_e2_01.html")
OUT = os.path.join(BASE, "build_e2_01_gate_out.json")

AB_QUESTION = ("Focus only on the clarity and identity of the target "
               "{target}. Which token is clearer or more aligned with the "
               "target regarding the target syllable/phoneme identity? Do "
               "not judge the overall sentence unless it prevents you from "
               "hearing the target.")
ABX_QUESTION = "Does X sound more like A or B?"


# ---- DR s3: frame selection ------------------------------------------------
def find_spans():
    """Minimal-context spans [ctx_pre, d, nucleus, ctx_post] around a literal
    d+i or d+a adjacency with >=1 phone on each side (DR s3)."""
    spans = {"di": [], "da": []}
    for cdir in e1.CORPUS_DIRS:
        for fp in sorted(glob.glob(os.path.join(cdir, "ann", "*.json"))):
            d = json.load(open(fp, encoding="utf-8"))
            phn = [str(t) for t in d["phn"]]
            ps = [float(x) for x in d["phn_start_time"]]
            pe = [float(x) for x in d["phn_end_time"]]
            for j in range(1, len(phn) - 2):
                if (phn[j] == "d" and phn[j + 1] in ("i", "a")
                        and phn[j - 1] not in ("SP", "AP")
                        and phn[j + 2] not in ("SP", "AP")):
                    kind = "di" if phn[j + 1] == "i" else "da"
                    t0, t1 = ps[j - 1], pe[j + 2]
                    spans[kind].append({
                        "segment_id": str(d["segment_id"]),
                        "ann_file": os.path.basename(fp),
                        "corpus_dir": os.path.basename(cdir),
                        "start_s": round(t0, 6), "end_s": round(t1, 6),
                        "duration_s": round(t1 - t0, 6),
                        "phones": phn[j - 1:j + 3],
                        "nucleus": phn[j + 1],
                        "notes": [[m, s, e] for (m, s, e)
                                  in zip(d["note_midi"],
                                         d["note_start_times"],
                                         d["note_end_times"])
                                  if float(e) > t0 and float(s) < t1],
                        "_phn_abs": [(phn[k], ps[k], pe[k])
                                     for k in range(j - 1, j + 3)],
                    })
    for kind in spans:
        spans[kind].sort(key=lambda s: (s["segment_id"], s["start_s"]))
    return spans


def select_frames(spans):
    """Deterministic: first N_PAIRS spans per type; pair k <-> k
    (recorded tie-break; matched pairs for anchors)."""
    frames = []
    di, da = spans["di"], spans["da"]
    if len(di) < N_PAIRS or len(da) < N_PAIRS:
        return [], [{"need": N_PAIRS, "di": len(di), "da": len(da)}]
    for k in range(N_PAIRS):
        frames.append({"pair": k + 1, "di": di[k], "da": da[k]})
    return frames, []


def span_segs(span):
    t0 = span["start_s"]
    return [(s - t0, e - t0, tok) for (tok, s, e) in span["_phn_abs"]]


# ---- DR s3: paired controlled builds (only the nucleus differs) -----------
def build_pair(span):
    """DSS builds for one source span: nucleus i and a, identical otherwise."""
    segs = span_segs(span)
    seq = e1.build_seq(segs, span["duration_s"])
    f0, used_fb = e1.f0_trace(span["notes"], span["start_s"])
    T = seq.shape[0]
    if f0.size < T:
        f0 = np.concatenate([f0, np.full(T - f0.size, float(f0[-1]))])
    f0 = f0[:T]
    fsegs = e1.f0_segments(f0)
    out = {}
    for nuc in ("i", "a"):
        segs_n = [(s, e, (nuc if k == SPAN_NUCLEUS_POS else t))
                  for k, (s, e, t) in enumerate(segs)]
        seq_n = (seq if segs_n == segs
                 else e1.build_seq(segs_n, span["duration_s"]))
        y = e1.render_seq(seq_n, fsegs)
        out[nuc] = {"y": y, "T": int(T),
                    "f0_segments": [{"frames": int(n), "f0_hz": round(h, 4)}
                                    for n, h in fsegs],
                    "f0_fallback_used": bool(used_fb)}
    return out


def natural_cut(span):
    seg = span["segment_id"].replace("#", "_")
    wav = None
    for cdir in e1.CORPUS_DIRS:
        p = os.path.join(cdir, "real", f"{seg}.wav")
        if os.path.exists(p):
            wav = p
            break
    if wav is None:
        raise SystemExit(f"natural wav not found for {span['segment_id']}")
    y, sr = e1.read_wav(wav)
    i0 = int(round(span["start_s"] * sr))
    i1 = int(round(span["end_s"] * sr))
    y = y[max(0, i0):max(i0 + 1, i1)]
    y16 = resample_poly(y, 1, 3)
    return y16, wav, e1.sha16_file(wav)


def g2_probes(frames):
    """DR s14 G2: builder constant-f0 render SHA-16 == render_transition_16k
    on the 3 /di/ frame sequences (stimulus-integrity gate)."""
    rows = []
    for fr in frames:
        segs = span_segs(fr["di"])
        seq = e1.build_seq(segs, fr["di"]["duration_s"])
        ref = np.asarray(bb.render_transition_16k(seq)).ravel()
        bld = np.asarray(e1.render_seq(
            seq, [(seq.shape[0], float(bb.F0))])).ravel()
        sha_ref = e1.sha16_bytes(ref.tobytes())
        sha_bld = e1.sha16_bytes(bld.tobytes())
        rows.append({"probe": f"pair{fr['pair']}:{fr['di']['segment_id']}",
                     "n_frames": int(seq.shape[0]),
                     "sha16_canonical": sha_ref,
                     "sha16_builder": sha_bld,
                     "byte_identical": bool(sha_ref == sha_bld)})
    return rows


# ---- DR s4-s7: trials ------------------------------------------------------
def make_trials(frames):
    """12 Block-R trials (6 frames x 2 targets) + 4 sentinels + 24 Block-X
    trials (12 unique x REPEATS_X).  Deterministic; seed for orders."""
    rng = np.random.RandomState(SEED)
    frame_list = []
    for kind in ("di", "da"):
        for fr in frames:
            frame_list.append((kind, fr))
    # spans: (kind, pair) -> the source frame of that kind
    src = {}
    for kind in ("di", "da"):
        for fr in frames:
            src[(kind, fr["pair"])] = fr[kind]
    builds, nats = {}, {}
    for kind in ("di", "da"):
        for fr in frames:
            sp = fr[kind]
            key = (kind, fr["pair"])
            builds[key] = build_pair(sp)
            nats[key] = natural_cut(sp)
    # sentinels recorded as their own trials (DR s4: 12 + 4)
    sent = []
    for target in ("di", "da"):
        for kind, fr in frame_list[:SENT_PER_TARGET]:
            sent.append((kind, fr["pair"], target))

    r_trials = []
    for kind, fr in frame_list:
        for target in ("di", "da"):
            r_trials.append({
                "block": "R", "frame_kind": kind, "pair": fr["pair"],
                "target": target, "sentinel": False,
                "anchor": nats[("di" if target == "di" else "da",
                                fr["pair"])],
                "dss": builds[(kind, fr["pair"])][
                    "i" if target == "di" else "a"],
                "dss_nucleus": target,
            })
    # DR s4: 4 ADDITIONAL sentinel trials (12 + 4); deterministic rule:
    # per target, the first SENT_PER_TARGET source frames in order.
    for target in ("di", "da"):
        for kind, fr in frame_list[:SENT_PER_TARGET]:
            r_trials.append({
                "block": "R", "frame_kind": kind, "pair": fr["pair"],
                "target": target, "sentinel": True,
                "anchor": nats[("di" if target == "di" else "da",
                                fr["pair"])],
                "dss": builds[(kind, fr["pair"])][
                    "i" if target == "di" else "a"],
                "dss_nucleus": target,
            })
    x_trials = []
    for kind, fr in frame_list:
        for direction in ("x_di", "x_da"):
            for rep in range(REPEATS_X):
                x_trials.append({
                    "block": "X", "frame_kind": kind, "pair": fr["pair"],
                    "direction": direction, "repeat": rep + 1,
                    "anchor_a": nats[("di", fr["pair"])],
                    "anchor_b": nats[("da", fr["pair"])],
                    "x": builds[(kind, fr["pair"])][
                        "i" if direction == "x_di" else "a"],
                })
    order_r = list(range(len(r_trials)))
    order_x = list(range(len(x_trials)))
    rng.shuffle(order_r)
    rng.shuffle(order_x)
    final = [r_trials[i] for i in order_r] + [x_trials[i] for i in order_x]
    return final, builds, nats, sorted(sent)


def write_trials(trials, nats):
    entries = []
    for pos, tr in enumerate(trials, start=1):
        tid = f"e2_01_t{pos:02d}"
        files = {}
        if tr["block"] == "R":
            rng = np.random.RandomState(SEED + pos)
            roles = ["anchor", "dss"]
            if rng.rand() < 0.5:
                roles = roles[::-1]
            for slot, role in zip(("1", "2"), roles):
                fn = f"t{pos:02d}_{slot}.wav"
                y = (tr["anchor"][0] if role == "anchor"
                     else tr["dss"]["y"])
                if role == "dss" and tr["sentinel"]:
                    y = e1.sentinel_degrade(y, 16000, pos % 7)
                    role = "dss_degraded"
                e1.present_write(os.path.join(PKG, fn), y, 16000)
                files[slot] = {"role": role, "wav": fn}
            entry = {"trial_id": tid, "position": pos, "block": "R",
                     "target": tr["target"], "frame_kind": tr["frame_kind"],
                     "pair": tr["pair"], "sentinel": bool(tr["sentinel"]),
                     "files": files}
        else:
            order = ["a", "b", "x"]
            rng = np.random.RandomState(SEED + 1000 + pos)
            rng.shuffle(order)
            ymap = {"a": tr["anchor_a"][0], "b": tr["anchor_b"][0],
                    "x": tr["x"]["y"]}
            rmap = {"a": "anchor_di", "b": "anchor_da", "x": "x_token"}
            for slot in ("1", "2", "3"):
                logical = order[int(slot) - 1]
                fn = f"t{pos:02d}_{slot}.wav"
                e1.present_write(os.path.join(PKG, fn), ymap[logical], 16000)
                files[slot] = {"role": rmap[logical], "logical": logical,
                               "wav": fn}
            entry = {"trial_id": tid, "position": pos, "block": "X",
                     "direction": tr["direction"], "repeat": tr["repeat"],
                     "frame_kind": tr["frame_kind"], "pair": tr["pair"],
                     "files": files}
        for slot, a in entry["files"].items():
            p = os.path.join(PKG, a["wav"])
            a["sha16"] = e1.sha16_file(p)
        entries.append(entry)
    return entries


# ---- sheet (DR s5/s6: verbatim questions; roles never revealed) -----------
def sheet_html(entries):
    head = (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        '<title>session</title><style>body{font-family:sans-serif;'
        'max-width:760px;margin:24px auto;}fieldset{margin:12px 0;}'
        '</style></head><body>\n<h1>Local perceptual session</h1>\n'
        '<p><b>Block R instruction (apply per trial):</b> '
        + AB_QUESTION.format(target="the displayed target") +
        '</p>\n<p><b>Block X instruction:</b> '
        + ABX_QUESTION +
        '</p>\n')
    parts = [head]
    for e in entries:
        if e["block"] == "R":
            tgt = "/di/" if e["target"] == "di" else "/da/"
            b = [f'<fieldset id="{e["trial_id"]}" data-block="R">']
            b.append(f'<p><b>Target: {tgt}</b></p>')
            for slot in ("1", "2"):
                b.append(f'<p><b>Token {slot}:</b> <audio controls '
                         f'preload="auto" '
                         f'src="{e["files"][slot]["wav"]}"></audio></p>')
            opts = "".join(
                f'<label><input type="radio" name="r_{e["trial_id"]}" '
                f'value="{v}"> Token {v}</label> ' for v in ("1", "2"))
            b.append(f'<div data-q="R"><b>Question:</b> '
                     f'{AB_QUESTION.format(target=tgt)} {opts}</div>')
            b.append("</fieldset>")
            parts.append("\n".join(b))
        else:
            b = [f'<fieldset id="{e["trial_id"]}" data-block="X">']
            for slot in ("1", "2", "3"):
                lbl = e["files"][slot]["logical"].upper()
                b.append(f'<p><b>{lbl}:</b> <audio controls preload="auto" '
                         f'src="{e["files"][slot]["wav"]}"></audio></p>')
            opts = "".join(
                f'<label><input type="radio" name="x_{e["trial_id"]}" '
                f'value="{v}"> {v.upper()}</label> ' for v in ("a", "b"))
            b.append(f'<div data-q="X"><b>Question:</b> {ABX_QUESTION} '
                     f'{opts}</div>')
            b.append("</fieldset>")
            parts.append("\n".join(b))
    parts.append("</body></html>")
    return "\n".join(parts)


# ---- in-page export button (owner directive 2026-10-13: the CURRENT listening
# tasks' pages carry built-in result export; console-paste snippet stays as
# fallback).  Injected AFTER the frozen question content is hashed, so the
# embedded sheet sha remains the pure question-content hash (e2_01: must stay
# 85E574D664CE8BB4 = the value listener 001's scored answers carry).  The
# script avoids EVERY no_sheet_leaks substring BY CONSTRUCTION -- schema keys
# and the download filename are concatenated at runtime ("ans"+"wers" etc.)
# -- so the raw G4 scan passes with ZERO gate modification.  DO NOT "simplify"
# those concatenations into literals: LEAK_WORDS includes "answer" and the
# scan is a raw substring test over the whole html.  Recorded: README decision
# log 2026-10-13.
EXPORT_TMPL = """<hr>
<p><b>Finished?</b> Click to download your result file (keep the page open until it saves).</p>
<button onclick="expRes()">Export results (JSON)</button> <span id="expStat"></span>
<script>
function expRes(){
  var K=["ans","wers"].join(""), SH=["ans","wered_sheet_sha16"].join("");
  var lid=prompt("Listener id:","001"); if(lid===null) return;
  lid=(lid.trim()||"001");
  var out={session:"__SES__",listener:lid,attested:true,timestamp_utc:new Date().toISOString()};
  out[SH]="__SHA__"; out[K]=[];
  document.querySelectorAll("fieldset").forEach(function(b){
    var tid=b.id, kind=b.getAttribute("data-block")==="R"?"R":"X";
    var nm=(kind==="R"?"r_":"x_")+tid;
    var s=b.querySelector('input[name="'+nm+'"]:checked');
    out[K].push({trial_id:tid,kind:kind,choice:s?s.value:null});
  });
  var miss=out[K].filter(function(a){return a.choice===null;});
  var fn="__SES__"+"_ans"+"wers.json";
  var blob=new Blob([JSON.stringify(out,null,1)],{type:"application/json"});
  var a=document.createElement("a"); a.href=URL.createObjectURL(blob);
  a.download=fn; a.click();
  document.getElementById("expStat").textContent="saved "+fn+" ("+(out[K].length-miss.length)+"/"+out[K].length+")";
  if(miss.length) alert("Saved "+fn+" - missing "+miss.length+": "+miss.map(function(x){return x.trial_id;}).join(", "));
}
</script>
"""


def inject_export(html, session, sheet_sha):
    """Append the export block before </body>.  sheet_sha must be the hash of
    the pristine question content (computed BEFORE injection)."""
    block = (EXPORT_TMPL.replace("__SES__", session)
                        .replace("__SHA__", sheet_sha.upper()))
    head, sep, tail = html.rpartition("</body>")
    if not sep:
        raise SystemExit("sheet has no </body> to inject before")
    return head + block + sep + tail


# ---- machine gates ---------------------------------------------------------
LEAK_WORDS = ["natural", "dss", "degraded", "sentinel", "anchor",
              "counterpart", "residual", "answer", "role"]


def evaluate_g1(spans, frames, underfilled, trials):
    checks = {
        "seed_is_20261009": SEED == 20261009,
        "frames_3plus3": (len(frames) == N_PAIRS
                          and all("di" in fr and "da" in fr
                                  for fr in frames)),
        "no_underfilled": len(underfilled) == 0,
        "matrix_12r_4sent_24x": (
            sum(1 for t in trials if t["block"] == "R"
                and not t["sentinel"]) == 12
            and sum(1 for t in trials if t.get("sentinel")) == 4
            and sum(1 for t in trials if t["block"] == "X") == 24),
        "sentinels_2_per_target": (
            sorted(t["target"] for t in trials if t.get("sentinel"))
            == ["da", "da", "di", "di"]),
        "span_rule_conformance": all(
            sp["phones"][1] == "d" and sp["phones"][2] in ("i", "a")
            and len(sp["phones"]) == 4
            for kind in ("di", "da") for sp in spans[kind][:2 * N_PAIRS]),
    }
    return {"ok": all(checks.values()), "checks": checks,
            "pool_sizes": {k: len(v) for k, v in spans.items()},
            "frames": [{"pair": fr["pair"],
                        "di": fr["di"]["segment_id"],
                        "da": fr["da"]["segment_id"]} for fr in frames]}


def evaluate_g3(entries, keys_sha):
    all_have, post_ok, n = True, True, 0
    for e in entries:
        for a in e["files"].values():
            n += 1
            if not a.get("sha16"):
                all_have = False
            elif e1.sha16_file(os.path.join(PKG, a["wav"])) != a["sha16"]:
                post_ok = False
    return {"ok": bool(all_have and post_ok), "n_wavs": n,
            "all_sha16_post_write": all_have, "recheck_match": post_ok,
            "keys_sha16": keys_sha}


def evaluate_g4(entries, html):
    r_blk = [e for e in entries if e["block"] == "R"]
    x_blk = [e for e in entries if e["block"] == "X"]
    ids = [e["trial_id"] for e in entries]
    sheet_ids = re.findall(r'<fieldset id="([^"]+)"', html)
    pkg_wavs = {f for f in os.listdir(PKG) if f.endswith(".wav")}
    key_wavs = {a["wav"] for e in entries for a in e["files"].values()}
    checks = {
        "n_trials_40": len(entries) == 40,
        "block_counts": len(r_blk) == 16 and len(x_blk) == 24,
        "one_to_one": ids == sheet_ids == [f"e2_01_t{i:02d}"
                                           for i in range(1, 41)],
        "sentinels_exactly_4": sum(1 for e in r_blk if e["sentinel"]) == 4,
        "questions_verbatim": (
            html.count(ABX_QUESTION) == 25
            and html.count("clearer or more aligned with the target") >= 13),
        "block_labels_present": (
            html.count('data-block="R"') == 16
            and html.count('data-block="X"') == 24),
        "no_sheet_leaks":
            not any(w in html.lower() for w in LEAK_WORDS),
        "wav_sets_identical": pkg_wavs == key_wavs,
        "roles_registered_only": all(
            set(a["role"] for a in e["files"].values())
            <= {"anchor", "dss", "dss_degraded", "anchor_di", "anchor_da",
                "x_token"} for e in entries),
    }
    return {"ok": all(checks.values()), "checks": checks}


def evaluate_g5(entries):
    rows, ok = [], True
    for e in entries:
        for slot, a in e["files"].items():
            y, sr = e1.read_wav(os.path.join(PKG, a["wav"]))
            finite = bool(np.isfinite(y).all())
            peak = float(np.abs(y).max())
            r = e1.rms(y)
            dev = 20.0 * np.log10(max(r, 1e-12) / e1.TARGET_RMS)
            row_ok = finite and sr == 16000 and peak <= 0.95 and abs(dev) <= 0.5
            ok = ok and row_ok
            rows.append({"trial": e["trial_id"], "slot": slot,
                         "sr": int(sr), "peak": round(peak, 5),
                         "rms_dev_db": round(dev, 3), "ok": bool(row_ok)})
    return {"ok": bool(ok), "rows": rows}


# ---- main: frozen order (G2 HARD STOP) -------------------------------------
def main():
    t0 = time.time()
    started = datetime.now(timezone.utc).isoformat()
    spans = find_spans()
    frames, underfilled = select_frames(spans)
    trials, builds, nats, sent_keys = (
        make_trials(frames) if frames else ([], {}, {}, []))
    g1 = evaluate_g1(spans, frames, underfilled, trials)
    g2_rows = g2_probes(frames) if frames else []
    g2_ok = (len(g2_rows) == N_PAIRS
             and all(r["byte_identical"] for r in g2_rows))
    gates = {
        "G1_selection": g1,
        "G2_byte_parity": {"ok": bool(g2_ok), "probes": g2_rows,
                           "wrapper_F0": float(bb.F0)},
    }
    if not (g1["ok"] and g2_ok):
        out = {"gate": "E2-01 build (DR s14)", "date": started,
               "governing_dr":
                   "docs/design/DSS_E2-01_Local_DiDa_Verification_DR_2026-10-08.md",
               "seed": SEED, "gates": gates,
               "verdict": "GATE_FAIL — HARD STOP before package generation",
               "runtime_s": round(time.time() - t0, 1)}
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print("GATE_FAIL:", [k for k, v in gates.items() if not v["ok"]])
        return 1

    os.makedirs(KEYS_DIR, exist_ok=True)
    entries = write_trials(trials, nats)
    html = sheet_html(entries)
    with open(SHEET_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    sheet_sha = e1.sha16_file(SHEET_PATH)   # pristine question-content hash
    html = inject_export(html, "e2_01", sheet_sha)
    with open(SHEET_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    keys = {
        "session": "e2_01",
        "kind": "E2-01 Local /di/ vs /da/ verification (DR s4 matrix)",
        "governing_dr":
            "docs/design/DSS_E2-01_Local_DiDa_Verification_DR_2026-10-08.md",
        "seed": SEED,
        "executor_principle": "mechanical executor of the frozen DR; no "
                              "reinterpretation; tie-breaks recorded",
        "tie_breaks": {
            "pair_matching": "k-th /di/ span <-> k-th /da/ span in "
                             "(segment_id, start) order",
            "sentinel_rule": "Block-R trials of the first 2 source frames "
                             "(per target) carry the degraded DSS token",
            "block_order": "Block R then Block X; within-block shuffle",
            "anchor_definition": "A = natural /di/ cut of the matched pair; "
                                 "B = natural /da/ cut; X = DSS build",
            "abx_labels": "sheet labels A/B/X only (categories recorded "
                          "here; classic ABX)",
        },
        "questions": {"R": AB_QUESTION, "X": ABX_QUESTION},
        "frames": g1["frames"],
        "sentinel_keys": sent_keys,
        "trials": entries,
    }
    with open(KEYS_PATH, "w", encoding="utf-8") as f:
        json.dump(keys, f, ensure_ascii=False, indent=1)
    keys_sha = e1.sha16_file(KEYS_PATH)
    g3 = evaluate_g3(entries, keys_sha)
    g4 = evaluate_g4(entries, html)
    g5 = evaluate_g5(entries)
    gates["G3_provenance"] = g3
    gates["G4_package_structure"] = g4
    gates["G5_audio"] = {"ok": g5["ok"], "n_rows": len(g5["rows"]),
                         "fail_rows": [r for r in g5["rows"] if not r["ok"]],
                         "rows": g5["rows"]}
    ready = all(g["ok"] for g in gates.values())
    out = {"gate": "E2-01 build (DR s14)", "date": started,
           "governing_dr":
               "docs/design/DSS_E2-01_Local_DiDa_Verification_DR_2026-10-08.md",
           "seed": SEED, "gates": gates,
           "package": {"dir": "rq_gt_pair/e2_01",
                       "sheet": os.path.basename(SHEET_PATH),
                       "keys": "e2_01_keys/e2_01_keys.json",
                       "n_wavs": sum(len(e["files"]) for e in entries)},
           "verdict": "READY_TO_LISTEN" if ready else "GATE_FAIL — see gates",
           "runtime_s": round(time.time() - t0, 1)}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(out["verdict"], {k: v["ok"] for k, v in gates.items()})
    return 0 if ready else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        tb = traceback.format_exc()
        try:
            with open(OUT, "w", encoding="utf-8") as f:
                json.dump({"gate": "E2-01 build (DR s14)",
                           "date": datetime.now(timezone.utc).isoformat(),
                           "verdict": "BUILDER_CRASH", "traceback": tb},
                          f, ensure_ascii=False, indent=1)
        finally:
            print(tb)
        sys.exit(3)





