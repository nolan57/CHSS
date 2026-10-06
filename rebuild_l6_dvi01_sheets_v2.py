# -*- coding: utf-8 -*-
"""L6-DVI-01 v2 panel-sheet rebuilder — executes DR Amendments 5 item 3 + 6.

Rebuilds the six session sheets + keys with the two A5-registered sheet
fixes; STIMULUS WAVS ARE NOT RE-SYNTHESIZED — every wav is byte-verified
before being copied. Amendment 6 (metadata-only provenance-hash repair):
the v1 builder recorded sha16 values in the session keys BEFORE writing the
wav files (pre-write metadata); the SHIPPED v1 files are what the listener
actually heard and are the authoritative provenance. For every provenance
entry the shipped v1 file is existence- and valid-wav-checked, its sha16
RE-DERIVED from the shipped bytes, the v2 copy verified byte-identical
against the re-derived hash, and the decoded PCM payload hashed separately
from the RIFF container (v1 vs v2 copies) as the audio-unchanged evidence.
Both the old recorded and the re-derived hash are recorded per file in the
out JSON (transparency); v2 keys carry the re-derived sha16 fields.
  1. catches 6 -> 10 (5 target-identity + 5 foil-identity per session);
     validity bar registered as scaling with the catch count: >= ceil(5/6*n)
     (v1: 5/6, v2: 9/10 — same ~83% bar; registered here BEFORE any v2
     listening).
  2. per-trial option-order randomization (POSITION DECOY): the two options
     'X 是 A' / 'X 是 B' are rendered in a per-trial randomized order;
     radio VALUES stay a/b (label semantics unchanged — 77bc4d4 precedent).
     A listener mapping identity->label still presents as consistent values;
     a listener mapping to button POSITION now produces inconsistent values
     across trials and fails BOTH scoring conventions (machine-verified by
     the synthetic-responder self-test below).

Also machine-verifies the decoy with three synthetic responder models scored
against the v2 keys under both conventions:
  - identity_perfect   -> must be convention-I admissible (10/10 catches);
  - always_value_a     -> must be inadmissible under BOTH conventions;
  - always_first_position (value = first-rendered option) -> must be
    inadmissible under BOTH conventions (the v1 loophole class).
Gate: byte verification + leak check + self-test all pass, else GATE_FAIL.
"""
import contextlib
import hashlib
import json
import os
import shutil
import sys
import wave
from datetime import datetime, timezone

import numpy as np

GT = "rq_gt_pair"
V1_ROOT = os.path.join(GT, "l6_dvi01")
V1_KEYS = os.path.join(V1_ROOT, "l6_dvi01_keys")
V2_ROOT = os.path.join(GT, "l6_dvi01_v2")
V2_KEYS = os.path.join(V2_ROOT, "l6_dvi01_keys")
OUT = "rebuild_l6_dvi01_sheets_v2_out.json"
DR = "docs/design/DSS_L6_DVI01_Dimension_Isolation_ABX_DR_2026-10-06.md"

V2_SEED_BASE = 20261006 + 100000  # disjoint from the v1 seed markers
N_CATCH_V2 = 10
REPS = 3
LEAK_TOKENS = ("m_d1", "m_d2", "m_d3", "lambda", "bw", "tilt",
               "dim_", "morph", "even", "odd", "0.25", "0.75")


def sha16_bytes(b):
    return hashlib.sha256(b).hexdigest()[:16]


def pcm_payload(path):
    """Decode the PCM frames only (RIFF container excluded) + wav params.

    Returns (pcm_sha16, params_dict). Used as the audio-content check:
    two files with equal PCM hashes carry identical audio regardless of
    container-level metadata; this is the Amendment-6 'no audio change'
    evidence."""
    with contextlib.closing(wave.open(path, "rb")) as w:
        params = w.getparams()
        payload = w.readframes(w.getnframes())
    return (hashlib.sha256(payload).hexdigest()[:16],
            {"nchannels": params.nchannels, "sampwidth": params.sampwidth,
             "framerate": params.framerate, "nframes": params.nframes})


def catch_threshold(n):
    return 99 if n <= 0 else max(5, -(-5 * n // 6))  # ceil(5n/6)


def score_conventions(trials, answer_of):
    """Score synthetic answers against v2 trial keys under both conventions.
    answer_of(t) -> 'a'/'b'. Returns (s_ok, s_n, i_ok, i_n, b_used,
    b_on_tgt_catch)."""
    s_ok = s_n = i_ok = i_n = b_used = b_on_tgt_catch = 0
    for t in trials:
        if t["kind"] != "catch":
            continue
        an = answer_of(t)
        s_n += 1
        if an == t["answer_key"]:
            s_ok += 1
        foil_id = (t["answer_key"] == t["foil_pos"])
        i_n += 1
        if (an == "b") == foil_id:
            i_ok += 1
        if an == "b":
            b_used += 1
            if not foil_id:
                b_on_tgt_catch += 1
    return s_ok, s_n, i_ok, i_n, b_used, b_on_tgt_catch


def admissible(conv, thr):
    s_ok, s_n, i_ok, i_n, b_used, b_on_tgt = conv
    if s_n and s_ok >= thr:
        return "S"
    if i_n and i_ok >= thr and b_used >= 1 and b_on_tgt == 0:
        return "I"
    return None


def main():
    os.makedirs(V2_ROOT, exist_ok=True)
    os.makedirs(V2_KEYS, exist_ok=True)
    sessions_out = []
    all_pass = True
    for kf in sorted(os.listdir(V1_KEYS)):
        if not kf.endswith("_keys.json"):
            continue
        k1 = json.load(open(os.path.join(V1_KEYS, kf), encoding="utf-8"))
        sid = k1["session"]
        sdir1 = os.path.join(V1_ROOT, sid)
        sdir2 = os.path.join(V2_ROOT, sid)
        os.makedirs(sdir2, exist_ok=True)
        rng = np.random.default_rng(V2_SEED_BASE + len(sessions_out))

        # ---- 1. Amendment-6 provenance repair + byte-verify + copy ----
        # The v1 keys' sha16 fields recorded PRE-WRITE hashes; the shipped
        # v1 files (the listened bytes) are the authoritative provenance.
        # Per entry: verify the shipped v1 file exists and is a valid wav,
        # re-derive sha16 from the SHIPPED bytes, copy, then verify the v2
        # copy byte-identical against the RE-DERIVED hash, and compare the
        # decoded PCM payload (v1 vs v2 copy) as the no-audio-change
        # evidence. Both hashes recorded per file in the out JSON.
        prov = k1["morph_provenance"]
        prov_entries = [("morph", name, rec["sha16"])
                        for name, rec in sorted(prov.items())]
        prov_entries.append(("anchor_target", k1["anchor_target"]["wav"],
                             k1["anchor_target"]["sha16"]))
        prov_entries.append(("anchor_foil", k1["anchor_foil"]["wav"],
                             k1["anchor_foil"]["sha16"]))
        prov_entries += [("dss", d["wav"], d["sha16"])
                         for d in k1.get("dss_probes", [])]
        byte_fail = []
        prov_repair = {}
        for role, name, recorded in prov_entries:
            src = os.path.join(sdir1, name)
            if not os.path.exists(src):
                byte_fail.append(f"missing {name}")
                continue
            try:
                pcm1, params1 = pcm_payload(src)
            except (wave.Error, EOFError) as exc:
                byte_fail.append(f"invalid wav {name} ({exc.__class__.__name__})")
                continue
            raw = open(src, "rb").read()
            rederived = sha16_bytes(raw)
            # pre-fix v2 copy (pre-repair run artifact), where present
            pre = None
            dst = os.path.join(sdir2, name)
            if os.path.exists(dst):
                praw = open(dst, "rb").read()
                try:
                    ppcm, _ = pcm_payload(dst)
                except (wave.Error, EOFError):
                    ppcm = None
                pre = {"sha16": sha16_bytes(praw), "pcm_sha16": ppcm,
                       "size_bytes": len(praw)}
            with open(dst, "wb") as f:
                f.write(raw)
            craw = open(dst, "rb").read()
            try:
                pcm2, params2 = pcm_payload(dst)
            except (wave.Error, EOFError) as exc:
                byte_fail.append(f"v2 copy invalid wav {name} "
                                 f"({exc.__class__.__name__})")
                continue
            if not (sha16_bytes(craw) == rederived and len(craw) == len(raw)
                    and pcm2 == pcm1 and params2 == params1):
                byte_fail.append(f"copy mismatch {name}")
                continue
            prov_repair[name] = {
                "role": role,
                "sha16_recorded_v1": recorded,
                "sha16_rederived": rederived,
                "repair": ("stale_recorded_superseded" if recorded != rederived
                           else "matched"),
                "size_bytes": len(raw),
                "wav_params": params1,
                "pcm_sha16": pcm1,
                "v2_copy": {"size_bytes": len(craw),
                            "sha16": sha16_bytes(craw),
                            "pcm_sha16": pcm2,
                            "pcm_identical": pcm2 == pcm1},
                "pre_fix_v2_copy_reading": pre,
            }
        # every v1 trial must reference only repair-verified wavs
        for t in k1["trials"]:
            for role in ("audio_a", "audio_b", "audio_x"):
                if t[role] not in prov_repair:
                    byte_fail.append(f"unverified ref {t[role]} in {t['trial_id']}")

        # v2 keys carry the RE-DERIVED sha16 fields (Amendment 6); the stale
        # v1-recorded value is kept alongside wherever it differs.
        def repaired(rec, name):
            r = dict(rec)
            r["sha16"] = prov_repair[name]["sha16_rederived"]
            if prov_repair[name]["sha16_recorded_v1"] != r["sha16"]:
                r["sha16_v1_recorded_stale"] = \
                    prov_repair[name]["sha16_recorded_v1"]
            return r

        prov_v2 = {name: repaired(rec, name) for name, rec in prov.items()}
        anchor_t_v2 = repaired(k1["anchor_target"], k1["anchor_target"]["wav"])
        anchor_f_v2 = repaired(k1["anchor_foil"], k1["anchor_foil"]["wav"])
        dss_v2 = [repaired(d, d["wav"]) for d in k1.get("dss_probes", [])]
        n_stale = sum(1 for v in prov_repair.values()
                      if v["repair"] == "stale_recorded_superseded")

        # ---- 2. rebuild trial list: same morphs/nat/dss, catches 6->10 ----
        morph_trials = []
        for name, rec in sorted(prov.items()):
            for _ in range(REPS):
                morph_trials.append({"kind": "morph", "x": name,
                                     "dim": rec["dim"], "lam": rec["lam"]})
        nat_trials = [{"kind": "nat_ctrl", "x": t["audio_x"], "dim": t["dim"],
                       "lam": t["lam"]} for t in k1["trials"] if t["kind"] == "nat_ctrl"]
        catch_trials = []
        wav_t = k1["anchor_target"]["wav"]
        wav_f = k1["anchor_foil"]["wav"]
        tv, fv = k1["anchor_target"]["vowel"], k1["anchor_foil"]["vowel"]
        for _ in range(N_CATCH_V2 // 2):
            catch_trials.append({"kind": "catch", "x": wav_t, "identity": tv})
            catch_trials.append({"kind": "catch", "x": wav_f, "identity": fv})
        dss_trials = [{"kind": "dss", "x": t["audio_x"], "pitch": t.get("pitch")}
                      for t in k1["trials"] if t["kind"] == "dss"]
        all_trials = morph_trials + nat_trials + catch_trials + dss_trials
        rng.shuffle(all_trials)

        # ---- 3. per-trial fields: side alternation (v1 mechanics) + opt_order ----
        n_items = len(all_trials)
        opt_seq = ["ab"] * (n_items // 2) + ["ba"] * (n_items - n_items // 2)
        rng.shuffle(opt_seq)
        trials = []
        tid = 0
        for t, opt_order in zip(all_trials, opt_seq):
            tid += 1
            play_ab = (tid % 2 == 1)
            a_wav, b_wav = (wav_t, wav_f) if play_ab else (wav_f, wav_t)
            pos1_v = tv if play_ab else fv
            pos2_v = fv if play_ab else tv
            foil_pos = "b" if play_ab else "a"
            entry = {"trial_id": f"{sid}_t{tid:02d}", "kind": t["kind"],
                     "audio_a": a_wav, "audio_b": b_wav, "audio_x": t["x"],
                     "pos1_vowel": pos1_v, "pos2_vowel": pos2_v,
                     "foil_pos": foil_pos, "target_vowel": tv, "foil_vowel": fv,
                     "play_order": "AB" if play_ab else "BA",
                     "opt_order": opt_order}
            if t["kind"] == "morph":
                entry.update(dim=t["dim"], lam=t["lam"], answer_key=None)
            elif t["kind"] == "nat_ctrl":
                entry.update(dim=t["dim"], lam=t["lam"])
                entry["answer_key"] = None if t["lam"] == 1.0 else \
                    ("a" if foil_pos == "b" else "b")
            elif t["kind"] == "catch":
                entry["identity"] = t["identity"]
                entry["answer_key"] = "a" if (t["identity"] == pos1_v) else "b"
            else:
                entry["pitch"] = t["pitch"]
                entry["answer_key"] = foil_pos
                entry["answer_key_note"] = "descriptive only (chain-shift hypothesis)"
            trials.append(entry)

        # ---- 4. sheet html with option-order randomization ----
        rows_html = []
        for i, t in enumerate(trials):
            p1, p2 = (t["audio_a"], t["audio_b"]) if t["play_order"] == "AB" \
                else (t["audio_b"], t["audio_a"])
            opts = (f"<label><input type='radio' name='q{i}' value='a'> X 是 A</label> "
                    f"<label><input type='radio' name='q{i}' value='b'> X 是 B</label>") \
                if t["opt_order"] == "ab" else \
                   (f"<label><input type='radio' name='q{i}' value='b'> X 是 B</label> "
                    f"<label><input type='radio' name='q{i}' value='a'> X 是 A</label>")
            rows_html.append(
                f"<div class='trial' data-i='{i}'>"
                f"<p><b>{t['trial_id']}</b> — X 属于 A 还是 B?</p>"
                f"<div class='triple'>"
                f"<span class='side'>A</span><audio controls src=\"{p1}\"></audio>"
                f"<span class='side'>B</span><audio controls src=\"{p2}\"></audio>"
                f"<span class='side'>X</span><audio controls src=\"{t['audio_x']}\"></audio>"
                f"</div><div class='opts'>{opts}</div></div>")
        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>L6-DVI-01 v2 {sid}</title>
<style>
body{{font-family:sans-serif;max-width:780px;margin:24px auto;}}
.trial{{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;}}
.triple span.side{{display:inline-block;width:64px;font-weight:bold;}}
audio{{vertical-align:middle;margin-right:14px;}}
.opts label{{margin-right:16px;}}
</style></head>
<body>
<h1>L6-DVI-01 维度隔离听测 · {sid} · panel 版 v2</h1>
<p><b>{n_items} 题</b> · seed marker {V2_SEED_BASE + len(sessions_out)} · 导出文件名 {sid}_answers.json</p>
<p><b>说明。</b>每题播放三个音节：<b>A、B，然后 X</b>。两个参考是不同的音节，先各听一遍；
<b>哪个参考先播每题不同</b>。X 是第三个样本：判断 <b>X 的字与 A 相同还是与 B 相同</b> ——
X 必属于二者之一，选更接近的那个。把音节作为一个整体判断（onset 与韵母一起），不要只
孤立韵母。X 的音高可能与参考不同。凭第一直觉作答；作答前可以重播任意样本。有些
题目中 X 就是某个参考的重复。</p>
{''.join(rows_html)}
<p><label>Your name / listener id: <input type='text' id='listener'></label>
(required — answers without a listener id are UNATTESTED and must not be cited)</p>
<button onclick="exportJSON()">Export answers</button>
<script>
function exportJSON(){{
  var listener=document.getElementById('listener').value.trim();
  var missing=[];
  var answers=[];
  var nodes=document.querySelectorAll('.trial');
  nodes.forEach(function(d){{
    var i=+d.dataset.i;
    var sel=d.querySelector('input:checked');
    if(!sel){{missing.push(d.querySelector('b').textContent);}}
    answers.push({{trial_index:i, answer: sel?sel.value:null}});
  }});
  if(missing.length>0){{
    alert('未答完: '+missing.join(', ')+' — 请答完所有条目后再导出');
    return;
  }}
  var blob=new Blob([JSON.stringify({{
    answers, ts:new Date().toISOString(), listener: listener||null,
    semantic:'L6_DVI01_RUN', package_version:'v2', session:'{sid}',
    seed_marker:{V2_SEED_BASE + len(sessions_out)}
  }},null,2)],{{type:'application/json'}});
  var a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='{sid}_answers.json';
  a.click();
}}
</script>
</body></html>"""
        with open(os.path.join(sdir2, f"{sid}.html"), "w", encoding="utf-8") as f:
            f.write(html)

        # ---- 5. synthetic-responder self-test (position-decoy verification) ----
        thr = catch_threshold(sum(1 for t in trials if t["kind"] == "catch"))
        conv_ident = score_conventions(
            trials, lambda t: ("b" if t["answer_key"] == t["foil_pos"] else "a"))
        conv_ava = score_conventions(trials, lambda t: "a")
        conv_afp = score_conventions(
            trials, lambda t: t["opt_order"][0])  # always first-rendered button
        selftest = {
            "catch_threshold": thr,
            "identity_perfect": {"S": conv_ident[0], "I": conv_ident[2],
                                 "admissible": admissible(conv_ident, thr)},
            "always_value_a": {"S": conv_ava[0], "I": conv_ava[2],
                               "admissible": admissible(conv_ava, thr)},
            "always_first_position": {"S": conv_afp[0], "I": conv_afp[2],
                                      "admissible": admissible(conv_afp, thr)},
        }
        st_pass = (selftest["identity_perfect"]["admissible"] == "I"
                   and selftest["always_value_a"]["admissible"] is None
                   and selftest["always_first_position"]["admissible"] is None)

        low = html.lower()
        leaks = sorted({tok for tok in LEAK_TOKENS if tok in low})
        krec = {"session": sid, "pair": k1["pair"], "direction": k1["direction"],
                "core": k1["core"], "seed": V2_SEED_BASE + len(sessions_out),
                "package_version": "v2",
                "governing_dr": DR,
                "amendments_in_force": "Amendments 1-6 (A5 item-3 sheet fixes: "
                                       "option-order position decoy + catches 6->10; "
                                       "A6 metadata-only provenance-hash repair: "
                                       "sha16 fields below re-derived from the "
                                       "shipped v1 files — the listened bytes; "
                                       "audio bytes unchanged, PCM-payload-verified; "
                                       "validity bar scaled to "
                                       "ceil(5/6*n_catches) = 9/10)",
                "registered_at_head": "dc31420",
                "v1_package": "92f989c (listener-001 pilot data stays with v1 keys)",
                "provenance_repair": {
                    "amendment": "Amendment 6 (metadata-only provenance-hash repair)",
                    "note": "v1 key sha16 fields recorded pre-write hashes; the "
                            "shipped v1 files are the authoritative provenance; "
                            "sha16 fields in THIS file are re-derived from the "
                            "shipped v1 files; audio bytes unchanged (PCM-payload "
                            "hashes v1 vs v2 copies identical — see "
                            "rebuild_l6_dvi01_sheets_v2_out.json per_file table)",
                    "n_files": len(prov_repair),
                    "n_stale_repaired": n_stale},
                "stimulus_losses": k1["stimulus_losses"],
                "anchor_target": anchor_t_v2,
                "anchor_foil": anchor_f_v2,
                "envelope_picks": k1["envelope_picks"],
                "morph_provenance": prov_v2,
                "gate_blocks": k1["gate_blocks"],
                "dss_probes": dss_v2,
                "trials": trials,
                "completeness_identity_max_err_db":
                    k1["completeness_identity_max_err_db"],
                "completeness_identity_max_err_db_linear_grid_recorded_only":
                    k1["completeness_identity_max_err_db_linear_grid_recorded_only"]}
        with open(os.path.join(V2_KEYS, kf), "w", encoding="utf-8") as f:
            json.dump(krec, f, ensure_ascii=False, indent=1)

        n_catch = sum(1 for t in trials if t["kind"] == "catch")
        n_foil_catch = sum(1 for t in trials if t["kind"] == "catch"
                           and t["answer_key"] == t["foil_pos"])
        opt_balance = sum(1 for t in trials if t["opt_order"] == "ab")
        sess_pass = (not byte_fail) and (not leaks) and st_pass
        if not sess_pass:
            all_pass = False
        sessions_out.append({"session": sid, "n_trials": n_items,
                             "n_catches": n_catch,
                             "n_foil_identity_catches": n_foil_catch,
                             "opt_order_ab": opt_balance,
                             "n_morph_stimuli": len(prov),
                             "byte_verified": not byte_fail,
                             "byte_failures": byte_fail,
                             "provenance_repair": {
                                 "n_files": len(prov_repair),
                                 "n_stale_recorded_repaired": n_stale,
                                 "n_matched_as_recorded": len(prov_repair) - n_stale,
                                 "pcm_identity_all_files": all(
                                     v["v2_copy"]["pcm_identical"]
                                     for v in prov_repair.values()),
                                 "per_file": prov_repair},
                             "sheet_leaks": leaks,
                             "synthetic_responder_selftest": selftest,
                             "selftest_pass": st_pass,
                             "session_pass": sess_pass})

    out = {"gate": "L6-DVI-01 v2 panel-sheet rebuild — DR Amendment 5 item 3 "
                   "(option-order position decoy + catches 6->10) + Amendment 6 "
                   "metadata-only provenance-hash repair (sha16 re-derived from "
                   "the shipped v1 files — the listened bytes; audio bytes "
                   "unchanged, PCM-payload-verified per file; NO re-synthesis)",
           "date": datetime.now(timezone.utc).isoformat(),
           "governing_dr": DR,
           "v2_seed_base": V2_SEED_BASE,
           "validity_bar": ">= ceil(5/6 * n_catches); v1 = 5/6, v2 = 9/10",
           "amendment_6_provenance_repair": {
               "registered_in": DR + " §16",
               "root_cause": "v1 builder (build_l6_dvi01_gate.py) recorded "
                             "sha16 values in the session keys BEFORE writing "
                             "the wav files (pre-write metadata); the shipped "
                             "v1 files are what the listener actually heard "
                             "and are the authoritative provenance — a "
                             "RECORDING defect, not an audio defect",
               "repair": "metadata-only: sha16 fields re-derived from the "
                         "shipped v1 file bytes; v2 byte-verification runs "
                         "against the re-derived hashes; v1 files and all "
                         "audio bytes untouched",
               "audio_unchanged_evidence": "per file: size + decoded PCM "
                                           "payload sha16 (container excluded) "
                                           "identical between v1 shipped and "
                                           "v2 copy; where a pre-fix v2 copy "
                                           "existed, its PCM reading is "
                                           "recorded as "
                                           "pre_fix_v2_copy_reading",
               "cross_session_facts": "stim_01..06 shared-file copies: "
                                      "byte-identical across the 2 sessions "
                                      "containing each (s1/s2, s3/s4, s5/s6); "
                                      "dss_120/385/natf0.wav differ across "
                                      "s1/s3/s5 BY DESIGN — each session's "
                                      "DSS probe is that pair's own vowel at "
                                      "120/385/nat F0 (same filename, "
                                      "per-session content)",
               "repo_head_at_run": "ac49fbd"},
           "sessions": sessions_out,
           "all_sessions_pass": all_pass,
           "verdict": None}
    out["verdict"] = ("PACKAGE_V2_READY_FOR_PANEL" if all_pass else "GATE_FAIL")
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    for s in sessions_out:
        print(s["session"], "trials:", s["n_trials"], "catches:", s["n_catches"],
              "(foil-id", str(s["n_foil_identity_catches"]) + ")",
              "opt_ab:", s["opt_order_ab"],
              "byte:", s["byte_verified"],
              "stale_repaired:", s["provenance_repair"]["n_stale_recorded_repaired"],
              "pcm_id:", s["provenance_repair"]["pcm_identity_all_files"],
              "leaks:", s["sheet_leaks"],
              "selftest:", s["selftest_pass"],
              {m: v["admissible"] for m, v in
               s["synthetic_responder_selftest"].items() if m != "catch_threshold"})
    print("VERDICT:", out["verdict"])
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
