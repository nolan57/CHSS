# -*- coding: utf-8 -*-
"""build_e2_1_gate.py -- E2-1 contour-controlled /da/ package builder.

MECHANICAL executor of docs/design/DSS_E2-1_Local_Da_Verification_DR_
2026-10-13.md (registered 2026-10-13 BEFORE any stimulus).  Frozen order:
selection -> G1 -> G2 byte-parity (HARD STOP) -> builds -> package ->
keys/sheets -> G3-G5 -> READY_TO_LISTEN.  Reuses the frozen E2-01 span
extraction (build_e2_01_gate.find_spans), the G2-verified render loop and
presentation chain (build_e2e01_gate), and the audited third-span
distinctness rule (analyze_e2_1_pool_audit melody_sig/contour_sig) verbatim.

Design (DR s3): the X token is built on a THIRD span (T_k for x_da primary,
U_k for x_di instrument-power control) whose segment, note-midi sequence AND
contour shape all differ from BOTH anchor spans -> X carries zero
whole-utterance category information; only segmental identity can drive the
ABX decision (A1.3 option 1, neutralize).  X builds are IDENTITY builds
(native nucleus; no nucleus-swap -- the frozen helper computes the swap
output and it is discarded unused, recorded in keys).

Run: python -X utf8 build_e2_1_gate.py
Evidence: build_e2_1_gate_out.json   Package: rq_gt_pair/e2_1/
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_e2_1_pool_audit as aud   # audited melody/contour signatures
import build_e2_01_gate as e01          # frozen span extraction + builds
import build_e2e01_gate as e1           # frozen render loop + presentation
import verify_b_b02 as bb               # canonical parity target

# ---- E2-1 DR frozen constants ----------------------------------------------
SEED = 20261013
N_PAIRS = 4                 # 4 anchor pairs (DR s4)
REPEATS_X = 2               # ABX repeats for stability
N_SENTINELS = 4             # one degraded /da/ sentinel per pair (DR s4)

GT = os.path.join(BASE, "rq_gt_pair")
PKG = os.path.join(GT, "e2_1")
KEYS_DIR = os.path.join(PKG, "e2_1_keys")
KEYS_PATH = os.path.join(KEYS_DIR, "e2_1_keys.json")
SHEET_PATH = os.path.join(PKG, "g1c_e2_1.html")
SNIPPET_PATH = os.path.join(PKG, "extract_answers_snippet.js")
OUT = os.path.join(BASE, "build_e2_1_gate_out.json")

GOV_DR = "docs/design/DSS_E2-1_Local_Da_Verification_DR_2026-10-13.md"

# verbatim E2-01 instructions (DR s5/s6: frozen inheritance)
AB_QUESTION = ("Focus only on the clarity and identity of the target "
               "{target}. Which token is clearer or more aligned with the "
               "target regarding the target syllable/phoneme identity? Do "
               "not judge the overall sentence unless it prevents you from "
               "hearing the target.")
ABX_QUESTION = "Does X sound more like A or B?"


# ---- DR s3: third-span selection (audited rule, verbatim) ------------------
def _key(sp):
    return (sp["segment_id"], sp["start_s"])


def select_frames_3span(spans):
    """Deterministic (DR s3/tie-breaks): anchor pairs = k-th eligible /di/
    span (sort order) <-> first unused /da/ span with distinct note-midi
    sequence; T_k/U_k = first unused span (sort order) whose segment_id,
    note-midi sequence AND contour shape all differ from BOTH anchors.
    Every span used at most once across D/A/T/U roles."""
    di, da = spans["di"], spans["da"]
    need = 2 * N_PAIRS
    if len(di) < need or len(da) < need:
        return [], [{"stage": "pool", "need": need, "di": len(di),
                     "da": len(da)}]
    used = set()
    pairs = []
    for d in di:                              # anchor /di/ spans in sort order
        if len(pairs) == N_PAIRS:
            break
        if _key(d) in used:
            continue
        for a in da:                          # first unused /da/, distinct tune
            if _key(a) in used:
                continue
            if aud.melody_sig(a) != aud.melody_sig(d):
                pairs.append((d, a))
                used.add(_key(d))
                used.add(_key(a))
                break
    if len(pairs) < N_PAIRS:
        return [], [{"stage": "anchor_pairs", "have": len(pairs),
                     "need": N_PAIRS}]
    frames = []
    for k, (d, a) in enumerate(pairs, start=1):
        t_span = u_span = None
        for a_x in da:                       # T_k: third /da/ span
            if _key(a_x) in used:
                continue
            if a_x["segment_id"] in (d["segment_id"], a["segment_id"]):
                continue
            if aud.melody_sig(a_x) in (aud.melody_sig(d), aud.melody_sig(a)):
                continue
            if aud.contour_sig(a_x) in (aud.contour_sig(d),
                                        aud.contour_sig(a)):
                continue
            t_span = a_x
            used.add(_key(a_x))
            break
        for d_x in di:                       # U_k: third /di/ span
            if _key(d_x) in used:
                continue
            if d_x["segment_id"] in (d["segment_id"], a["segment_id"]):
                continue
            if aud.melody_sig(d_x) in (aud.melody_sig(d), aud.melody_sig(a)):
                continue
            if aud.contour_sig(d_x) in (aud.contour_sig(d),
                                        aud.contour_sig(a)):
                continue
            u_span = d_x
            used.add(_key(d_x))
            break
        if t_span is None or u_span is None:
            return [], [{"stage": "third_spans", "pair": k,
                         "t_found": t_span is not None,
                         "u_found": u_span is not None}]
        frames.append({"pair": k, "di": d, "da": a, "t3": t_span,
                       "u3": u_span})
    return frames, []


def distinctness_conformance(fr):
    """DR s3 rule, measured per frame (recorded in G1 + keys)."""
    d, a, t, u = fr["di"], fr["da"], fr["t3"], fr["u3"]
    d_mel, a_mel = aud.melody_sig(d), aud.melody_sig(a)
    d_ct, a_ct = aud.contour_sig(d), aud.contour_sig(a)
    rows = {}
    for name, sp in (("T", t), ("U", u)):
        rows[name] = {
            "segment_distinct": sp["segment_id"] not in
                                 (d["segment_id"], a["segment_id"]),
            "melody_distinct": aud.melody_sig(sp) not in (d_mel, a_mel),
            "contour_distinct": aud.contour_sig(sp) not in (d_ct, a_ct),
        }
    rows["anchor_melody_distinct"] = d_mel != a_mel
    rows["ok"] = all(all(v.values() if isinstance(v, dict) else [v])
                     for v in rows.values())
    return rows


# ---- DR s3: builds (identity only; frozen helper) --------------------------
def identity_build(span, nucleus):
    """Frozen E2-01 build_pair; the NATIVE-nucleus output is the identity
    build used in this package (the swap output is computed by the frozen
    helper and discarded unused -- recorded in keys)."""
    return e01.build_pair(span)[nucleus]


def g2_probes(frames):
    """DR s14 G2: builder constant-f0 render SHA-16 == render_transition_16k
    on every rendered source sequence (A_k, T_k, U_k; stimulus-integrity
    gate)."""
    rows = []
    for fr in frames:
        for role, sp in (("A_da", fr["da"]), ("T_da", fr["t3"]),
                         ("U_di", fr["u3"])):
            segs = e01.span_segs(sp)
            seq = e1.build_seq(segs, sp["duration_s"])
            ref = np.asarray(bb.render_transition_16k(seq)).ravel()
            bld = np.asarray(e1.render_seq(
                seq, [(seq.shape[0], float(bb.F0))])).ravel()
            sha_ref = e1.sha16_bytes(ref.tobytes())
            sha_bld = e1.sha16_bytes(bld.tobytes())
            rows.append({"probe": f"pair{fr['pair']}:{role}:"
                                  f"{sp['segment_id']}",
                         "n_frames": int(seq.shape[0]),
                         "sha16_canonical": sha_ref,
                         "sha16_builder": sha_bld,
                         "byte_identical": bool(sha_ref == sha_bld)})
    return rows


# ---- DR s4-s7: trials ------------------------------------------------------
def make_trials(frames):
    """8 Block-R trials (4 frames x target /da/ + 4 sentinels) + 16 Block-X
    trials (4 x_da primary + 4 x_di control, x REPEATS_X).  Deterministic;
    seed for orders."""
    rng = np.random.RandomState(SEED)
    nats_d, nats_a, builds_a, builds_t, builds_u = {}, {}, {}, {}, {}
    for fr in frames:
        k = fr["pair"]
        nats_d[k] = e01.natural_cut(fr["di"])       # anchor A = natural /di/
        nats_a[k] = e01.natural_cut(fr["da"])       # anchor B = natural /da/
        builds_a[k] = identity_build(fr["da"], "a")  # Block-R DSS /da/
        builds_t[k] = identity_build(fr["t3"], "a")  # x_da primary X
        builds_u[k] = identity_build(fr["u3"], "i")  # x_di control X
    r_trials = []
    for fr in frames:
        k = fr["pair"]
        r_trials.append({"block": "R", "frame_kind": "da", "pair": k,
                         "target": "da", "sentinel": False,
                         "anchor": nats_a[k], "dss": builds_a[k],
                         "dss_nucleus": "a"})
    for fr in frames:    # sentinels: ADDITIONAL trials, degraded DSS /da/
        k = fr["pair"]
        r_trials.append({"block": "R", "frame_kind": "da", "pair": k,
                         "target": "da", "sentinel": True,
                         "anchor": nats_a[k], "dss": builds_a[k],
                         "dss_nucleus": "a"})
    x_trials = []
    for fr in frames:
        k = fr["pair"]
        for direction, x, xspan, xkind in (
                ("x_da", builds_t[k], fr["t3"], "da"),
                ("x_di", builds_u[k], fr["u3"], "di")):
            for rep in range(REPEATS_X):
                x_trials.append({
                    "block": "X", "pair": k, "direction": direction,
                    "repeat": rep + 1, "frame_kind": xkind,
                    "x_span_segment_id": xspan["segment_id"],
                    "anchor_a": nats_d[k], "anchor_b": nats_a[k], "x": x})
    order_r = list(range(len(r_trials)))
    order_x = list(range(len(x_trials)))
    rng.shuffle(order_r)
    rng.shuffle(order_x)
    final = [r_trials[i] for i in order_r] + [x_trials[i] for i in order_x]
    return final


def write_trials(trials):
    entries = []
    for pos, tr in enumerate(trials, start=1):
        tid = f"e2_1_t{pos:02d}"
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
                     "x_span_segment_id": tr["x_span_segment_id"],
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
            b = [f'<fieldset id="{e["trial_id"]}" data-block="R">']
            b.append('<p><b>Target: /da/</b></p>')
            for slot in ("1", "2"):
                b.append(f'<p><b>Token {slot}:</b> <audio controls '
                         f'preload="auto" '
                         f'src="{e["files"][slot]["wav"]}"></audio></p>')
            opts = "".join(
                f'<label><input type="radio" name="r_{e["trial_id"]}" '
                f'value="{v}"> Token {v}</label> ' for v in ("1", "2"))
            b.append(f'<div data-q="R"><b>Question:</b> '
                     f'{AB_QUESTION.format(target="/da/")} {opts}</div>')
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


SNIPPET_TMPL = """// e2_1 answers exporter — paste into the browser console on the OPEN
// g1c_e2_1.html page (static HTML; radio state lives only in the tab).
// Per the E2-1 DR s14 evidence schema (listener field set per session).
(() => {{
  const out = {{
    session: "e2_1",
    listener: "{listener}",
    attested: true,
    answered_sheet_sha16: "{sheet_sha}",
    timestamp_utc: new Date().toISOString(),
    answers: [],
  }};
  document.querySelectorAll("fieldset").forEach((b) => {{
    const tid = b.id;
    const kind = b.getAttribute("data-block") === "R" ? "R" : "X";
    const name = (kind === "R" ? "r_" : "x_") + tid;
    const sel = b.querySelector('input[name="' + name + '"]:checked');
    out.answers.push({{
      trial_id: tid,
      kind: kind,
      choice: sel ? sel.value : null,
    }});
  }});
  const blob = new Blob([JSON.stringify(out, null, 1)],
                        {{ type: "application/json" }});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "e2_1_answers.json";
  a.click();
}})();
"""


# ---- machine gates ---------------------------------------------------------
LEAK_WORDS = ["natural", "dss", "degraded", "sentinel", "anchor",
              "counterpart", "residual", "answer", "role"]


def evaluate_g1(spans, frames, underfilled, trials):
    conformance = [distinctness_conformance(fr) for fr in frames]
    checks = {
        "seed_is_20261013": SEED == 20261013,
        "frames_4quads": (len(frames) == N_PAIRS
                          and all({"di", "da", "t3", "u3"} <= set(fr)
                                  for fr in frames)),
        "no_underfilled": len(underfilled) == 0,
        "third_span_rule_conformance": (len(conformance) == N_PAIRS
                                        and all(c["ok"] for c in conformance)),
        "matrix_4r_4sent_16x": (
            sum(1 for t in trials if t["block"] == "R"
                and not t["sentinel"]) == 4
            and sum(1 for t in trials if t.get("sentinel")) == N_SENTINELS
            and sum(1 for t in trials if t["block"] == "X") == 16
            and sum(1 for t in trials if t.get("direction") == "x_da") == 8
            and sum(1 for t in trials if t.get("direction") == "x_di") == 8),
        "span_rule_conformance": all(
            sp["phones"][1] == "d" and sp["phones"][2] in ("i", "a")
            and len(sp["phones"]) == 4
            for fr in frames for _, sp in (("di", fr["di"]),
                                           ("da", fr["da"]),
                                           ("t3", fr["t3"]),
                                           ("u3", fr["u3"]))),
    }
    return {"ok": all(checks.values()), "checks": checks,
            "pool_sizes": {k: len(v) for k, v in spans.items()},
            "frames": [{"pair": fr["pair"],
                        "di_anchor": fr["di"]["segment_id"],
                        "da_anchor": fr["da"]["segment_id"],
                        "t3_x_da": fr["t3"]["segment_id"],
                        "u3_x_di": fr["u3"]["segment_id"],
                        "distinctness": conformance[i]}
                       for i, fr in enumerate(frames)]}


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
        "n_trials_24": len(entries) == 24,
        "block_counts": len(r_blk) == 8 and len(x_blk) == 16,
        "one_to_one": ids == sheet_ids == [f"e2_1_t{i:02d}"
                                           for i in range(1, 25)],
        "sentinels_exactly_4": sum(1 for e in r_blk if e["sentinel"]) == 4,
        "direction_counts": (sum(1 for e in x_blk
                                 if e["direction"] == "x_da") == 8
                             and sum(1 for e in x_blk
                                     if e["direction"] == "x_di") == 8),
        "questions_verbatim": (
            html.count(ABX_QUESTION) == 17
            and html.count("clearer or more aligned with the target") >= 9),
        "block_labels_present": (
            html.count('data-block="R"') == 8
            and html.count('data-block="X"') == 16),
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
    """DR s14 G5 as recalibrated by DR Amendment 1 (2026-10-13, before any
    listening): (1) finite/sr/peak<=0.95 unchanged; (2) post-fade |RMS dev|
    <= 1.0 dB (measured population max 0.878 under the frozen 35 ms release
    fade on back-loaded tokens); (3) NEW within-trial RMS spread <= 0.9 dB =
    the perceptually operative loudness-cue control; (4) pre-fade RMS exact =
    chain invariant, recorded not gated."""
    rows, ok = [], True
    for e in entries:
        for slot, a in e["files"].items():
            y, sr = e1.read_wav(os.path.join(PKG, a["wav"]))
            finite = bool(np.isfinite(y).all())
            peak = float(np.abs(y).max())
            r = e1.rms(y)
            dev = 20.0 * np.log10(max(r, 1e-12) / e1.TARGET_RMS)
            row_ok = finite and sr == 16000 and peak <= 0.95 and abs(dev) <= 1.0
            ok = ok and row_ok
            rows.append({"trial": e["trial_id"], "slot": slot,
                         "sr": int(sr), "peak": round(peak, 5),
                         "rms_dev_db": round(dev, 3), "ok": bool(row_ok)})
    by = {}
    for r in rows:
        by.setdefault(r["trial"], []).append(r["rms_dev_db"])
    spreads = {t: round(max(v) - min(v), 3) for t, v in by.items()}
    spread_ok = all(s <= 0.9 for s in spreads.values())
    return {"ok": bool(ok and spread_ok), "rows": rows,
            "criteria": {
                "amendment": "DR Amendment 1 (2026-10-13, pre-listening)",
                "abs_band_db": 1.0,
                "within_trial_spread_db": 0.9,
                "peak_max": 0.95,
                "pre_fade_rms": "exact by construction (invariant, not "
                                "gated)"},
            "within_trial_spread_db": spreads,
            "max_spread_db": max(spreads.values()) if spreads else None,
            "spread_ok": bool(spread_ok)}


# ---- main: frozen order (G2 HARD STOP) -------------------------------------
def main():
    t0 = time.time()
    started = datetime.now(timezone.utc).isoformat()
    spans = e01.find_spans()
    frames, underfilled = select_frames_3span(spans)
    trials = make_trials(frames) if frames else []
    g1 = evaluate_g1(spans, frames, underfilled, trials)
    g2_rows = g2_probes(frames) if frames else []
    g2_ok = (len(g2_rows) == 3 * N_PAIRS
             and all(r["byte_identical"] for r in g2_rows))
    gates = {
        "G1_selection": g1,
        "G2_byte_parity": {"ok": bool(g2_ok), "probes": g2_rows,
                           "wrapper_F0": float(bb.F0)},
    }
    if not (g1["ok"] and g2_ok):
        out = {"gate": "E2-1 build (DR s14)", "date": started,
               "governing_dr": GOV_DR, "seed": SEED, "gates": gates,
               "verdict": "GATE_FAIL — HARD STOP before package generation",
               "runtime_s": round(time.time() - t0, 1)}
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print("GATE_FAIL:", [k for k, v in gates.items() if not v["ok"]])
        return 1

    os.makedirs(KEYS_DIR, exist_ok=True)
    entries = write_trials(trials)
    html = sheet_html(entries)
    with open(SHEET_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    sheet_sha = e1.sha16_file(SHEET_PATH)   # pristine question-content hash
    html = e01.inject_export(html, "e2_1", sheet_sha)
    with open(SHEET_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    keys = {
        "session": "e2_1",
        "kind": "E2-1 contour-controlled /da/ verification (third-span X "
                "design; DR s4 matrix)",
        "governing_dr": GOV_DR,
        "seed": SEED,
        "executor_principle": "mechanical executor of the frozen DR; no "
                              "reinterpretation; tie-breaks recorded",
        "tie_breaks": {
            "pair_matching": "k-th eligible /di/ span (sort order) <-> "
                             "first unused /da/ span with distinct "
                             "note-midi sequence",
            "third_span_rule": "T_k/U_k = first unused span (sort order) "
                               "whose segment_id, note-midi sequence AND "
                               "contour shape all differ from BOTH anchors "
                               "(verbatim audited T3SPAN rule)",
            "span_usage": "every span used at most once across D/A/T/U "
                          "roles",
            "sentinel_rule": "per pair one ADDITIONAL Block-R trial "
                             "carries the degraded DSS /da/ token "
                             "(4 sentinels)",
            "block_order": "Block R then Block X; within-block shuffle",
            "anchor_definition": "A = natural /di/ cut (D_k); B = natural "
                                 "/da/ cut (A_k); X = DSS identity build "
                                 "on third span T_k (x_da primary) / U_k "
                                 "(x_di control)",
            "x_build_identity": "X builds are identity builds (native "
                                "nucleus; no swap) — the frozen helper "
                                "computes the swap output and it is "
                                "DISCARDED unused",
            "abx_labels": "sheet labels A/B/X only (categories recorded "
                          "here; classic ABX)",
        },
        "questions": {"R": AB_QUESTION, "X": ABX_QUESTION},
        "frames": g1["frames"],
        "trials": entries,
    }
    with open(KEYS_PATH, "w", encoding="utf-8") as f:
        json.dump(keys, f, ensure_ascii=False, indent=1)
    keys_sha = e1.sha16_file(KEYS_PATH)
    with open(SNIPPET_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(SNIPPET_TMPL.format(
            listener="001", sheet_sha=sheet_sha.upper()))
    g3 = evaluate_g3(entries, keys_sha)
    g4 = evaluate_g4(entries, html)
    g5 = evaluate_g5(entries)
    gates["G3_provenance"] = g3
    gates["G4_package_structure"] = g4
    gates["G5_audio"] = {"ok": g5["ok"], "n_rows": len(g5["rows"]),
                         "criteria": g5["criteria"],
                         "max_spread_db": g5["max_spread_db"],
                         "within_trial_spread_db":
                             g5["within_trial_spread_db"],
                         "fail_rows": [r for r in g5["rows"] if not r["ok"]],
                         "rows": g5["rows"]}
    ready = all(g["ok"] for g in gates.values())
    out = {"gate": "E2-1 build (DR s14)", "date": started,
           "governing_dr": GOV_DR, "seed": SEED, "gates": gates,
           "package": {"dir": "rq_gt_pair/e2_1",
                       "sheet": os.path.basename(SHEET_PATH),
                       "keys": "e2_1_keys/e2_1_keys.json",
                       "answer_export": os.path.basename(SNIPPET_PATH),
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
                json.dump({"gate": "E2-1 build (DR s14)",
                           "date": datetime.now(timezone.utc).isoformat(),
                           "verdict": "BUILDER_CRASH", "traceback": tb},
                          f, ensure_ascii=False, indent=1)
        finally:
            print(tb)
        sys.exit(3)
