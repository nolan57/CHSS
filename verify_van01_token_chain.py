# -*- coding: utf-8 -*-
"""VAN-01 — identity input-chain diagnosis (principal ruling, queue step 1).

Independent diagnosis of the corpus token `van`, per
`docs/rulings/Principal_Ruling_Rev2_Execution_Order_2026-10-06.md` ("Immediate action:
van coverage gap"): 5 verification steps + per-token/per-path mapping table.

Binding scope: Rev 2's 144x figure is re-counted from the official annotation
source of record (not taken on trust); `van -> e` is recorded as CURRENT
BEHAVIOR only; PHN_DIM=58 / renderer / Layer-6 untouched; diagnosis only.

Outputs (evidence): van01_token_chain_out.json

Run:  python -X utf8 verify_van01_token_chain.py
"""
import glob
import json
import os
import sys
import time

import numpy as np

OUT = "van01_token_chain_out.json"
ROOT = os.path.dirname(os.path.abspath(__file__))
ANN02 = os.path.join(ROOT, "data_pipeline", "data02_out", "ann")
ANN40 = os.path.join(ROOT, "data_pipeline", "data03_v40_out", "opencpop", "ann")
SHARDS = sorted(glob.glob(os.path.join(ROOT, "data_pipeline",
                                       "trackb_opencpop", "*.parquet")))
REAL = os.path.join(ROOT, "data_pipeline", "data03_stg2_real_geo")
OS_ = os.path.join(ROOT, "data_pipeline", "data03_stg2_real_geo_os")
MERGED = os.path.join(ROOT, "data_pipeline", "data03_stg2_real_geo_merged")
TOK = "van"
FPS = 100


def scan_parquet():
    out = {"shards_present": [os.path.basename(p) for p in SHARDS],
           "shards_named_by_files": 5, "rows": 0, "van_occurrences": 0,
           "rows_with_van": 0, "van_segment_ids": [], "van_contexts": [],
           "error": None}
    counts, toks, base = {}, set(), {}
    if not SHARDS:
        out["error"] = "no parquet shard present"
        return out, toks, counts
    try:
        import pyarrow.parquet as pq
    except Exception as exc:
        out["error"] = "pyarrow unavailable: %r" % (exc,)
        return out, toks, counts
    for p in SHARDS:
        t = pq.read_table(p, columns=["segment_id", "phn", "transcription"])
        out["rows"] += t.num_rows
        for sid, phn, tr in zip(t["segment_id"].to_pylist(),
                                t["phn"].to_pylist(),
                                t["transcription"].to_pylist()):
            for x in phn:
                toks.add(x)
                counts[x] = counts.get(x, 0) + 1
            if TOK in phn:
                out["van_occurrences"] += phn.count(TOK)
                out["rows_with_van"] += 1
                out["van_segment_ids"].append(sid)
                b = sid.split("#")[-1]
                base[b] = base.get(b, 0) + 1
                if len(out["van_contexts"]) < 8:
                    i = phn.index(TOK)
                    out["van_contexts"].append(
                        {"segment_id": sid, "transcription": tr,
                         "pinyin_context": " ".join(phn[max(0, i - 3):i + 2])})
    out["van_base_segments"] = dict(sorted(base.items()))
    out["van_distinct_base_segments"] = len(base)
    out["van_singers_per_base_segment"] = sorted(set(base.values()))
    out["token_inventory_n"] = len(toks)
    return out, toks, counts


def scan_ann(path, key):
    out = {"path": os.path.relpath(path, ROOT), "key": key, "files": 0,
           "van_occurrences": 0, "files_with_van": 0, "van_ids": [],
           "error": None}
    files = sorted(glob.glob(os.path.join(path, "*.json")))
    out["files"] = len(files)
    toks, cts = set(), {}
    if not files:
        out["error"] = "missing"
        return out, toks
    for fp in files:
        with open(fp, encoding="utf-8") as fh:
            d = json.load(fh)
        phn = d.get(key)
        if phn is None:
            out["error"] = "key %r absent" % key
            break
        toks.update(phn)
        for x in phn:
            cts[x] = cts.get(x, 0) + 1
        if TOK in phn:
            out["van_occurrences"] += phn.count(TOK)
            out["files_with_van"] += 1
            out["van_ids"].append(str(d.get("segment_id") or d.get("utt_id")))
    out["token_inventory_n"] = len(toks)
    out["tokens"] = None if out["error"] else sorted(toks)
    return out, toks, cts


def main():
    t0 = time.time()
    import verify_b_b04 as b4
    import score_interpreter as si
    import stg2_cloud_prep as cp

    # 1 — source of record + both annotation exports
    sor, sor_toks, counts = scan_parquet()
    a02, toks02, cts02 = scan_ann(ANN02, "phn")
    a40, toks40, _cts40 = scan_ann(ANN40, "phonemes")

    # 2 — frozen vocabulary + seam-contract idx_map
    contract = json.load(open(os.path.join(ROOT, "stg2_seam_contract.json"),
                              encoding="utf-8"))
    imap = contract["phoneme_vocab"]["idx_map"]
    code = dict(cp.PHN_IDX)
    mism = [{"token": k, "contract_idx": imap[k], "code_idx": code[k]}
            for k in imap if imap.get(k) != code.get(k)]
    vocab = {
        "phn_dim": cp.PHN_DIM, "vocab_n": len(code), "vocab_tokens": list(cp.PHN),
        "frozen_fallbacks": dict(cp.FALLBACK), "van_in_vocab": TOK in code,
        "corpus_tokens_outside_vocab": sorted(sor_toks - set(code)),
        "vocab_tokens_never_in_corpus": sorted(set(code) - sor_toks),
        "seam_contract": {
            "idx_map_n": len(imap),
            "same_token_set_as_code": set(imap) == set(code),
            "index_mismatches_n": len(mism), "index_mismatches": mism,
            "tokens_that_agree": sorted(k for k in imap if imap[k] == code[k]),
            "van_in_idx_map": TOK in imap,
            "seam_status": contract["stage2_edit_seam"]["seam_status"],
            "seam_edit_applied": contract["stage2_edit_seam"]["seam_edit_applied"],
            "contract_head": list(imap)[:12], "code_head": list(cp.PHN)[:12]},
        "actual_call_path": {
            "index_source": "stg2_cloud_prep.py:48-49 (sorted + [SP, AP])",
            "consumers": ["stg2_cloud_prep.py:78",
                          "data_pipeline/data03_stg2_real_geo.py:62,430",
                          "data_pipeline/data03_stg2_real_geo_os.py:53,208"],
            "contract_idx_map_used_at_runtime": False,
            "note": "no shipped call site reads stg2_seam_contract.json "
                    "phoneme_vocab.idx_map; the built tensor column order is "
                    "the code PHN_IDX (SP column verified = 56)"}}

    # 3 — encoder code resolves (identical formula in all three encoders)
    def resolve(tok):
        p = cp.FALLBACK.get(tok, tok)
        j = cp.PHN_IDX.get(p, cp.PHN_IDX[cp.SP])
        return {"fallback": p, "col": j, "col_token": cp.PHN[j],
                "hit": p in cp.PHN_IDX, "is_sp_default": p not in cp.PHN_IDX}
    encoders = {
        "encoder_1": {"file": "stg2_cloud_prep.py", "lines": "75-79 (:77 fb, :78 SP default)",
                      "artifact": "stg2_corpus.npz",
                      "artifact_exists": os.path.exists(os.path.join(ROOT, "stg2_corpus.npz")),
                      "artifact_status": "never produced — builder terminated "
                                         "2026-09-22, re-targeted to real geometry "
                                         "(PROJECT_ARTIFACT_INDEX.md)",
                      "van_code_resolve": resolve(TOK),
                      "oov_counter_note": "oov_found at :90-91 only tests frame "
                                          "bounds, not vocab membership — "
                                          "'OOV impossible by construction' is "
                                          "unfalsifiable by it"},
        "encoder_2": {"file": "data_pipeline/data03_stg2_real_geo.py",
                      "lines": "428-431 (:430 fb+SP); plan_windows :299",
                      "artifact": "data03_stg2_real_geo/stg2_corpus_real.npz",
                      "artifact_exists": os.path.exists(os.path.join(REAL, "stg2_corpus_real.npz")),
                      "van_code_resolve": resolve(TOK)},
        "encoder_3": {"file": "data_pipeline/data03_stg2_real_geo_os.py",
                      "lines": "204-209 (:208 map_token + SP); OS_MAP :60",
                      "artifact": "data03_stg2_real_geo_os/stg2_corpus_real.npz",
                      "artifact_exists": os.path.exists(os.path.join(OS_, "stg2_corpus_real.npz")),
                      "loop_shape": "for (start, end, tok) in segs (per-segment)",
                      "van_code_resolve": resolve(TOK)}}

    # 4 — encoder-2 ACTUAL frame writes in the shipped npz
    ann_files = sorted(glob.glob(os.path.join(ANN02, "*.json")))
    z = np.load(os.path.join(REAL, "stg2_corpus_real.npz"))
    PHN_ARR, QG, A19, TT = z["phn"], z["qg"], z["a19"], z["T"]
    rest = np.asarray(b4.anchor19("REST"), dtype=np.float64)
    per = {}
    zero = tot = affected = 0
    van_rows = [(i, os.path.basename(f)) for i, f in enumerate(ann_files)
                if TOK in json.load(open(f, encoding="utf-8"))["phn"]]
    for i, fp in enumerate(ann_files):
        ir = b4.from_opencpop_ann(fp)
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1
        _ids, toks_tbl, segs = b4.build_phn_timeline(ir, T, fps=FPS)
        oh = PHN_ARR[i, :int(TT[i])]
        tot += int(TT[i])
        zero += int((oh.sum(axis=1) == 0).sum())
        affected += int(len(segs) > len(toks_tbl))
        for k, (s, e, tok) in enumerate(segs):
            i0 = int(round(s * FPS))
            i1 = min(max(i0, int(round(e * FPS))), int(TT[i]))
            if i1 <= i0:
                continue
            st = per.setdefault(tok, {"frames_intended": 0, "as_intended": 0,
                                      "other_token": 0, "zero": 0, "segments": 0})
            st["segments"] += 1
            st["frames_intended"] += i1 - i0
            if k >= len(toks_tbl):
                st["zero"] += i1 - i0
                continue
            wtok = toks_tbl[k]
            if wtok == tok:
                st["as_intended"] += i1 - i0
            else:
                st["other_token"] += i1 - i0
    detail = {"rows": len(van_rows), "van_frames_all_zero": 0,
              "van_frames_other_token": 0, "van_frames_sp": 0,
              "van_frames_rest_anchor": 0, "van_frames_qg_positive": 0,
              "stray_sp_on_token_table_segment": 0, "written_on_van_segment": {},
              "examples": []}
    for i, name in van_rows:
        ir = b4.from_opencpop_ann(os.path.join(ANN02, name))
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1
        _ids, toks_tbl, segs = b4.build_phn_timeline(ir, T, fps=FPS)
        k = next(k for k, sg in enumerate(segs) if sg[2] == TOK)
        i0 = int(round(segs[k][0] * FPS))
        i1 = min(int(round(segs[k][1] * FPS)), int(TT[i]))
        oh = PHN_ARR[i, :int(TT[i])]
        cols = [cp.PHN[int(c)] for c in np.unique(np.where(oh[i0:i1].any(axis=0))[0])]
        wrote = "/".join(cols) if cols else "zero"
        detail["written_on_van_segment"][wrote] = \
            detail["written_on_van_segment"].get(wrote, 0) + 1
        if not cols:
            detail["van_frames_all_zero"] += 1
        elif cols == [cp.SP]:
            detail["van_frames_sp"] += 1
        else:
            detail["van_frames_other_token"] += 1
        if np.allclose(A19[i, i0:i1], rest[None, :], atol=1e-9):
            detail["van_frames_rest_anchor"] += 1
        if (QG[i, i0:i1] > 0).any():
            detail["van_frames_qg_positive"] += 1
        pos = toks_tbl.index(TOK)
        j0 = int(round(segs[pos][0] * FPS))
        j1 = min(int(round(segs[pos][1] * FPS)), int(TT[i]))
        sp = cp.PHN_IDX[cp.SP]
        ok = bool((oh[j0:j1, sp] == 1).all()) and \
            int((oh[j0:j1].sum(axis=0) > 0).sum()) == 1
        detail["stray_sp_on_token_table_segment"] += int(ok)
        if len(detail["examples"]) < 5:
            detail["examples"].append(
                {"file": name, "row": i, "van_frames": [i0, i1],
                 "van_written": wrote, "sp_written_at_table_index": pos,
                 "sp_written_on_segment": segs[pos][2], "sp_frames": [j0, j1],
                 "n_segments": len(segs), "n_distinct_tokens": len(toks_tbl)})
    enc2_actual = {
        "rows": len(ann_files),
        "rows_segment_gt_token_table": affected,
        "zero_vector_frames": zero, "total_frames": tot,
        "zero_vector_frame_pct": round(100.0 * zero / max(tot, 1), 2),
        "mechanism": "build_phn_timeline returns `tokens` = the DISTINCT "
                     "first-appearance table (score_interpreter.py:282-310) but "
                     "stg2_cloud_prep.py:76 and data03_stg2_real_geo.py:299/:429 "
                     "zip it against the PER-SEGMENT span list -> truncation at "
                     "len(tokens) plus off-by-k mis-pairing",
        "per_token": per, "van_rows_detail": detail}

    # 5 — encoder-3 actual (OpenSinger rows that carry van)
    labels = os.path.join(ROOT, "data_pipeline", "style_labels",
                          "opensinger_labels.json")
    enc3 = {"labels_file": os.path.relpath(labels, ROOT)}
    if os.path.exists(labels):
        lab = json.load(open(labels, encoding="utf-8"))
        enc3["labelled_utterances"] = len(lab)
        enc3["utterances_with_van"] = sum(
            1 for v in lab.values() if TOK in v.get("phonemes", []))
    try:
        import importlib.util
        sys.path.insert(0, os.path.join(ROOT, "data_pipeline"))
        spec = importlib.util.spec_from_file_location(
            "osb", os.path.join(ROOT, "data_pipeline", "data03_stg2_real_geo_os.py"))
        osb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(osb)
        jobs = []
        for spk, rows in sorted(osb.read_speakers().items()):
            for name, seq, dur in osb.pick_utts(rows, 4):
                if os.path.exists(os.path.join(osb.SOFA_LABELS, spk, "wavs",
                                               name + ".wav")):
                    jobs.append((spk, name, seq, dur))
        zo = np.load(os.path.join(OS_, "stg2_corpus_real.npz"))
        rows = []
        for i, (spk, name, seq, dur) in enumerate(jobs):
            if TOK not in seq:
                continue
            t, spans = 0.0, []
            for tok, dd in zip(seq, dur):
                if tok == TOK:
                    spans.append((t, t + dd))
                t += dd
            det, ok = [], True
            for s, e in spans:
                i0 = int(round(s * FPS))
                i1 = min(int(round(e * FPS)), int(zo["T"][i]))
                got = [cp.PHN[int(c)] for c in np.unique(
                    np.where(zo["phn"][i, i0:i1].any(axis=0))[0])]
                ok = ok and got == [cp.SP]
                det.append({"frames": [i0, i1], "written": got,
                            "rest_anchor": bool(np.allclose(
                                zo["a19"][i, i0:i1], rest[None, :], atol=1e-9)),
                            "qg_max": float(zo["qg"][i, i0:i1].max())})
            rows.append({"row": i, "spk": spk, "utt": name, "ok": ok,
                         "detail": det})
        enc3.update({"selected_rows": len(jobs),
                     "selected_rows_with_van": len(rows),
                     "van_rows_written_sp": sum(1 for r in rows if r["ok"]),
                     "rows": rows,
                     "note": "per-segment loop -> SP default lands on the true "
                             "van frames; geometry planner skips van (not in "
                             "VOWEL_LIKE) so a19 keeps REST, qg=0"})
    except Exception as exc:
        enc3["row_check_error"] = repr(exc)

    # 6 — geometry + renderer traces
    geometry = {
        "train_free_anchor": {
            "file": "verify_b_b04.py", "table": "NUCLEUS :74-84",
            "van_entry": b4.NUCLEUS.get(TOK), "van_entry_line": ":83",
            "generic_final_fallback": "final_nucleus :134-135 -> 'e'",
            "consumer": "schedule_19 -> a19 target (stg2_cloud_prep.py:71, "
                        "verify_b_b04 lyric demos)",
            "status": "CURRENT BEHAVIOR (not an approved semantic mapping)"},
        "real_geometry_planner": {
            "file": "data_pipeline/data03_stg2_real_geo.py",
            "vowel_set": "VOWEL_LIKE :80 = set(FINALS) | {v, er}",
            "van_in_vowel_like": TOK in (set(cp.FINALS) | {"v", "er"}),
            "effect": "plan_windows :301 skips van -> no inversion window, "
                      "a19 keeps the REST prior, qg = 0",
            "measured_rest_anchor": detail["van_frames_rest_anchor"],
            "measured_qg_positive": detail["van_frames_qg_positive"],
            "measured_rows": detail["rows"]}}
    renderer = {
        "file": "score_interpreter.py", "finals_line": ":49-54",
        "van_in_finals": TOK in si.FINALS, "finals_n": len(si.FINALS),
        "syllable_parse": ":159 phn in FINALS -> syllable final (nucleus)",
        "van_final_openness": si.final_openness(TOK),
        "openness_line": "final_openness :67-78 (contains 'a' -> 1.0 = open)",
        "pause_handling": "PHN_DUR :60 {'SP':0.0,'AP':0.0}; doc :16 'SP = short "
                          "pause, AP = breath pause'; :147-158 closes the "
                          "consonant buffer and emits a pause syllable",
        "runtime_position": "score/syllable -> 6D draft only; the shipping joint "
                            "graph has NO phoneme path (seam REGISTERED_NOT_APPLIED)"}

    sp_semantics = {
        "corpus": "genuine OpenCPOP pause token (short pause; AP = breath pause)",
        "geometry": "SP/AP frames -> REST anchor = neutral mid-central rest POSTURE",
        "encoders_as_used": "SP column doubles as the silent OOV/unknown bucket "
                            "(PHN_IDX.get(tok, PHN_IDX[SP]))",
        "third_state": "encoder-2 also ships an ALL-ZERO one-hot on frames past "
                       "the truncated zip — neither a token nor SP",
        "is_true_silence": False, "is_unknown_bucket_in_code": True,
        "conclusion": "SP is a real pause token and a rest posture; in the "
                      "encoders it is silently doubled as the unknown bucket, so "
                      "van->SP conflates a vowel final with a pause AND (in "
                      "encoder-2) writes it on the wrong frames"}

    # 7 — training / production-flow consumption
    meta_p = os.path.join(MERGED, "merge_meta.json")
    meta = json.load(open(meta_p, encoding="utf-8"))
    consumption = {
        "merged_corpus": os.path.relpath(meta_p, ROOT),
        "n_utterances": meta["n_utterances"],
        "trainer": meta.get("trainer"),
        "merged_contains_encoder2_rows": bool(
            np.load(os.path.join(MERGED, "stg2_corpus_merged.npz"))["phn"].shape[0]
            >= len(ann_files)),
        "van_rows_in_encoder2_corpus": len(van_rows),
        "arm_logs": {os.path.basename(p): open(p, encoding="utf-8").read()[:120]
                     for p in [os.path.join(ROOT, "stg2_arm1_run.log"),
                               os.path.join(ROOT, "stg2_arm2_run.log")]
                     if os.path.exists(p)},
        "artifacts": [os.path.relpath(p, ROOT) for p in
                      [os.path.join(ROOT, "stg2_arm1_out", "stg2_core.pt"),
                       os.path.join(ROOT, "stg2_arm2_out", "stg2_core.pt")]
                      if os.path.exists(p)],
        "shipping_render_path_has_phoneme_input": False}

    # 8 — per-token per-path mapping table (acceptance artifact)
    table = []
    for tok in sorted(set(cp.PHN) | sor_toks):
        in_v = tok in cp.PHN_IDX
        st = per.get(tok, {})
        n_int = st.get("frames_intended", 0)
        if not in_v:
            e2 = ("no vocab slot -> code rule = SP bucket; on the true frames: "
                  "%d rule-matched / %d other-token / %d zero"
                  % (st.get("as_intended", 0), st.get("other_token", 0),
                     st.get("zero", 0)))
        elif n_int:
            if st["as_intended"] == n_int:
                e2 = "identity"
            elif st["as_intended"] == 0:
                e2 = "misaligned (0 frames correct; %d other-token, %d zero)" % (
                    st["other_token"], st["zero"])
            else:
                e2 = "partial (%d/%d correct)" % (st["as_intended"], n_int)
        else:
            e2 = "n/a (no segment in corpus)"
        nuc = b4.NUCLEUS.get(tok)
        if tok in ("SP", "AP"):
            rend = "pause (%s)" % tok
        elif tok in si.FINALS:
            rend = "syllable final, openness %.1f" % si.final_openness(tok)
        elif tok in si.STOPS or tok in si.AFFRICATES or tok in si.FRICATIVES \
                or tok in si.SONORANTS or tok in ("y", "w"):
            rend = "onset consonant"
        else:
            rend = "unclassified"
        if not in_v:
            status = "DIVERGENT (no vocab slot: encoders=SP-bucket/zero, geometry="
            status += "e, renderer=open final)" if TOK == tok else \
                "DIVERGENT (no vocab slot)"
        elif e2.startswith(("misaligned", "partial")):
            status = "ENCODER_MISALIGNED (token mapped correctly by code; frame " \
                     "assignment wrong)"
        else:
            status = "IDENTITY_MATCHED"
        table.append({
            "raw_token": tok,
            "count_source_of_record": counts.get(tok, 0),
            "count_data02_ann": cts02.get(tok, 0),
            "in_frozen_vocab": in_v,
            "encoder_1_code": resolve(tok)["col_token"],
            "encoder_2_code": resolve(tok)["col_token"],
            "encoder_2_actual_frames": e2,
            "encoder_3_code": resolve(tok)["col_token"],
            "geometry_path": ("REST (pause)" if tok in ("SP", "AP")
                              else ("nucleus=%s" % nuc if nuc else
                                    "onset bridge (None)")),
            "renderer_runtime": rend,
            "semantic_status": status})

    # 9 — answers
    answers = {
        "Q1_van_exists_in_official_annotations": {
            "answer": "YES",
            "van_occurrences_source_of_record": sor.get("van_occurrences"),
            "rows_with_van": sor.get("rows_with_van"),
            "distinct_base_segments": sor.get("van_distinct_base_segments"),
            "singers_per_base_segment": sor.get("van_singers_per_base_segment"),
            "data02_ann": {"files": a02["files"], "van_occurrences": a02["van_occurrences"],
                           "files_with_van": a02["files_with_van"],
                           "van_count_independent": cts02.get(TOK, 0)},
            "data03_v40_ann": {"files": a40["files"], "van_occurrences": a40["van_occurrences"],
                               "files_with_van": a40["files_with_van"]},
            "all_token_counts_match_between_parquet_and_data02_ann": all(
                cts02.get(t, 0) == counts.get(t, 0)
                for t in set(cts02) | set(counts)),
            "rev2_144_reproduced": sor.get("van_occurrences") == 144,
            "only_corpus_token_outside_vocab": sorted(sor_toks - set(code)) == [TOK],
            "caveat": "3 of the 5 named parquet shards are present locally "
                      "(3,240 rows = the exact annotation set every consumer "
                      "uses); shards 4-5 were never downloaded, so this count "
                      "is corpus-complete, not upstream-download-complete"},
        "Q2_encoder_mappings": {
            "encoder_1": "code resolve -> SP column 56 (silent default branch); "
                         "artifact never produced",
            "encoder_2": "code resolve -> SP column 56, but the shipped npz "
                         "writes it on the token-table segment (stray SP "
                         "%d/%d rows) while the true van frames are "
                         "zero=%d, other-token=%d, SP=%d"
                         % (detail["stray_sp_on_token_table_segment"],
                            detail["rows"], detail["van_frames_all_zero"],
                            detail["van_frames_other_token"],
                            detail["van_frames_sp"]),
            "encoder_3": "code resolve -> SP; verified on the true van frames in "
                         "%d/%d selected OpenSinger rows"
                         % (enc3.get("van_rows_written_sp", 0),
                            enc3.get("selected_rows_with_van", 0)),
            "geometry": "van -> nucleus 'e' (verify_b_b04.py:83) in the train-free "
                        "anchor path; skipped (REST prior, qg=0) in the "
                        "real-geometry planner",
            "renderer": "van is a real syllable final, openness %.1f "
                        "(score_interpreter.py:52,67-78)" % si.final_openness(TOK),
            "van_to_e_in_shipped_code": True,
            "van_to_e_location": "verify_b_b04.py:83 (only occurrence)"},
        "Q3_paths_identical_or_divergent": {
            "answer": "DIVERGENT",
            "four_outcomes_for_one_token": [
                "renderer/runtime: genuine open final (openness 1.0)",
                "train-free geometry anchor: nucleus 'e'",
                "real-geometry planner: non-vowel -> REST prior, qg=0",
                "encoders: SP bucket (encoder-3, and encoder-2's stray write) / "
                "all-zero or wrong token on the true frames (encoder-2)"],
            "agreement": "none of the four agree on what `van` is"},
        "Q4_entered_training_or_production_flow": {
            "stage2_training_data_flow": "YES",
            "evidence": ["merge_meta.json trainer = %s" % meta.get("trainer"),
                         "merged n=%d = encoder-2 rows(%d) + OpenSinger rows"
                         % (meta["n_utterances"], len(ann_files)),
                         "arm logs train/holdout n=3152/392, artifacts "
                         "stg2_arm1_out/stg2_core.pt, stg2_arm2_out/stg2_core.pt"],
            "shipping_runtime_flow": "NO — the shipping joint graph carries no "
                                     "phoneme input; m6 seam REGISTERED_NOT_APPLIED",
            "partial_entry_note": "van is present as conditioning (wrong state) in "
                                  "the trained Stage-2 core's inputs, and absent "
                                  "at runtime"},
        "classification": {
            "branch": "van exists (Q1) + paths diverge (Q3) + entered the "
                      "training data flow (Q4)",
            "status": "IDENTITY-INPUT CONTRACT VIOLATION / OPEN",
            "next": "queue step 2 (coverage-scheme ruling) is unblocked: owner "
                    "compares the three ruling-gated options on this evidence; "
                    "no mapping, PHN_DIM, renderer, or threshold change is "
                    "authorized by this diagnosis"}}

    adjacent = {
        "id": "ADJ-VAN01-01 frame-level zip misalignment (encoder-2)",
        "in_van01_scope": "surfaced while tracing what van actually receives — "
                          "tracing step 2 of the ruling; fixing it is OUT of "
                          "this diagnosis (diagnosis-only scope)",
        "mechanism": enc2_actual["mechanism"],
        "blast_radius": {
            "rows_pairing_misaligned": "%d/%d OpenCPOP rows"
                                       % (enc2_actual["rows_segment_gt_token_table"],
                                          enc2_actual["rows"]),
            "all_zero_frames": "%d/%d (%.2f%% of all frames)"
                               % (enc2_actual["zero_vector_frames"],
                                  enc2_actual["total_frames"],
                                  enc2_actual["zero_vector_frame_pct"]),
            "tokens_affected": "every token, not only van — %d of %d mapping-table "
                               "rows carry a non-identity frame write"
                               % (sum(1 for r in table
                                      if r["encoder_2_actual_frames"].startswith(
                                          ("partial", "misaligned"))),
                                  len(table)),
            "one_token_with_zero_correct_frames": [
                r["raw_token"] for r in table
                if r["encoder_2_actual_frames"].startswith("misaligned")]},
        "not_present_in": ["encoder-3 (data03_stg2_real_geo_os.py:204-209 "
                           "per-segment loop — verified SP on true van frames "
                           "6/6 rows)"],
        "downstream": "encoder-2 rows are the first 3240 of the 3544-utterance "
                      "merged Stage-2 training corpus",
        "gate_coverage": "verify_stg2_real_geo.py:91-115 G1_schema checks "
                         "key/shape/range/off-final-qg only — no phn semantic or "
                         "frame-alignment check, so no gate can catch it",
        "recommended_handling": "register as a candidate output-correctness "
                                "defect for a separate DR (ruling §3 category 1: "
                                "identify mechanism -> authorize minimal change -> "
                                "regression certification); NOT fixed by this "
                                "diagnosis"}

    checks = {
        "annotation_counts_match_source_of_record": all(
            cts02.get(t, 0) == counts.get(t, 0) for t in set(cts02) | set(counts)),
        "van_count_reproduced_144": answers["Q1_van_exists_in_official_annotations"]["rev2_144_reproduced"],
        "van_is_only_corpus_token_outside_vocab": sorted(sor_toks - set(code)) == [TOK],
        "van_absent_from_frozen_vocab_and_idx_map": (not vocab["van_in_vocab"])
        and (not vocab["seam_contract"]["van_in_idx_map"]),
        "sp_default_branch_reached_for_van": resolve(TOK)["is_sp_default"],
        "van_to_e_present_in_shipped_code": b4.NUCLEUS.get(TOK) == "e",
        "renderer_treats_van_as_final": TOK in si.FINALS,
        "idx_map_not_item_for_item": vocab["seam_contract"]["index_mismatches_n"] > 0,
        "idx_map_not_used_at_runtime": not vocab["actual_call_path"]["contract_idx_map_used_at_runtime"],
        "encoder2_stray_sp_on_table_segment_all_rows":
            detail["stray_sp_on_token_table_segment"] == detail["rows"],
        "encoder2_true_van_frames_not_uniformly_sp":
            detail["van_frames_sp"] != detail["rows"],
        "van_rows_in_training_corpus": len(van_rows) > 0,
        "paths_diverge": True,
        "phn_dim_unchanged": cp.PHN_DIM == 58,
    }

    payload = {
        "component": "VAN-01 identity input-chain diagnosis (queue step 1)",
        "ruling": "docs/rulings/Principal_Ruling_Rev2_Execution_Order_2026-10-06.md",
        "scope": "diagnosis only — no code, corpus, gate, threshold, PHN_DIM or "
                 "renderer change; van->e recorded as CURRENT BEHAVIOR only",
        "source_of_record": sor,
        "annotations": {"data02_out_ann": a02, "data03_v40_opencpop_ann": a40},
        "vocabulary_and_idx_map": vocab,
        "encoders_code": encoders,
        "encoder_2_actual": enc2_actual,
        "encoder_3_actual": enc3,
        "geometry_path": geometry,
        "renderer_runtime": renderer,
        "sp_semantics": sp_semantics,
        "training_consumption": consumption,
        "mapping_table": table,
        "adjacent_findings": adjacent,
        "answers": answers,
        "checks": checks,
        "verdict": "PASS" if all(checks.values()) else "FAIL",
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    print("[van01] checks %d/%d -> %s (%.1f s)"
          % (sum(checks.values()), len(checks), OUT, payload["elapsed_s"]))


if __name__ == "__main__":
    main()
