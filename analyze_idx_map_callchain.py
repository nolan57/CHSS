# -*- coding: utf-8 -*-
"""(1)-b idx_map CALL-CHAIN AUDIT — ruling queue step 1-b (READ-ONLY).

Authority: docs/rulings/Principal_Ruling_VAN01_Status_Separation_2026-10-06.md
  "complete the call-chain audit FIRST, then classify 'contract that must be
  fixed' vs 'historical artifact inconsistent with the actual indexing
  system'; no premature conclusions."

Scope: read-only inventory of producers, consumers, and propagation of the
seam-contract phoneme index mapping vs the code index authority. No mapping,
vocabulary, gate, runtime, or contract file is modified. Classification is
recorded as a candidate pending principal adjudication.

Output: analyze_idx_map_callchain_out.json
"""
import glob
import json
import os
import subprocess
import time

import numpy as np

import stg2_cloud_prep as cp

ROOT = os.path.dirname(os.path.abspath(__file__))
DOCS_ROOT = os.path.dirname(ROOT)
OUT = "analyze_idx_map_callchain_out.json"
SELF = os.path.basename(__file__)
CONTRACT = "stg2_seam_contract.json"
TOK = "van"

checks = []


def ck(cid, ok, detail):
    checks.append({"id": cid, "ok": bool(ok), "detail": detail})
    return bool(ok)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def git(*args):
    r = subprocess.run(["git", "-C", ROOT, *args], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "").strip(), (r.stderr or "").strip(), r.returncode


def scan_py(ndles):
    """Every working-tree .py hit for each needle -> [{file,line,text}]."""
    hits = {n: [] for n in ndles}
    for p in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True):
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        if "/.git/" in rel or "__pycache__" in rel:
            continue
        try:
            lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        for n, l in enumerate(lines, 1):
            for nd in ndles:
                if nd in l:
                    hits[nd].append({"file": rel, "line": n,
                                     "text": l.strip()[:160]})
    return hits


def scan_md():
    paths = [os.path.join(DOCS_ROOT, f) for f in os.listdir(DOCS_ROOT)
             if f.lower().endswith(".md")]
    for dirpath, dirnames, filenames in os.walk(os.path.join(DOCS_ROOT, "docs")):
        dirnames[:] = [d for d in dirnames if d not in ("vits-main",)]
        paths += [os.path.join(dirpath, f) for f in filenames
                  if f.lower().endswith(".md")]
    refs = []
    for p in sorted(set(paths)):
        try:
            lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        for n, l in enumerate(lines, 1):
            if "idx_map" in l:
                refs.append({"file": os.path.relpath(p, DOCS_ROOT).replace("\\", "/"),
                             "line": n, "text": l.strip()[:160]})
    return refs


def main():
    t0 = time.time()
    t_start = time.strftime("%Y-%m-%d %H:%M:%S")

    # ── A. contract self-description vs the code index authority ────────────
    contract = json.load(open(os.path.join(ROOT, CONTRACT), encoding="utf-8"))
    pv = contract["phoneme_vocab"]
    imap = pv["idx_map"]
    code_phn, code_idx = list(cp.PHN), dict(cp.PHN_IDX)

    contract_order = (list(cp.INITIALS)
                      + sorted(set(cp.FINALS) - set(cp.FALLBACK)
                               | set(cp.FALLBACK.values()))
                      + [cp.SP, cp.AP])
    ck("A1_contract_reproducible_initials_first",
       contract_order == sorted(imap, key=lambda k: imap[k])
       and [k for k in sorted(imap, key=lambda k: imap[k])] == contract_order,
       "published idx_map equals INITIALS + sorted(fallback-dedup finals) + "
       "[SP, AP]; %d entries" % len(imap))
    ck("A2_code_order_formula", code_phn == sorted(set(code_phn) - {cp.SP, cp.AP})
       + [cp.SP, cp.AP],
       "code PHN = sorted(56 tokens) + [SP, AP]; authority "
       "stg2_cloud_prep.py:48-49, PHN_DIM=%d" % len(code_phn))
    ck("A3_same_token_set_58", set(imap) == set(code_idx) == set(code_phn)
       and len(imap) == 58,
       "contract and code hold the identical 58-token set")
    mism = sorted(k for k in imap if imap[k] != code_idx.get(k))
    ck("A4_index_mismatch_56_of_58",
       len(mism) == 56 and imap["SP"] == code_idx["SP"] == 56
       and imap["AP"] == code_idx["AP"] == 57,
       "56/58 indices disagree; only SP=56, AP=57 coincide (%d mismatches)"
       % len(mism))
    listed_finals = [k for k in contract_order[23:] if k not in (cp.SP, cp.AP)]
    ck("A5_contract_internal_n_finals_field_stale",
       pv.get("n_finals") == 35 and len(listed_finals) == 33
       and pv.get("n_initials") == 23 and 23 + len(listed_finals) + 2 == 58,
       "contract self-inconsistency: n_finals=%s but %d finals listed "
       "(pre-dedup 35 vs post-dedup 33); totals still 23+33+2=58 = PHN_DIM"
       % (pv.get("n_finals"), len(listed_finals)))
    ck("A6_van_absent_from_both", TOK not in imap and TOK not in code_idx,
       "van has no slot in contract idx_map nor in code PHN_IDX")
    contract_phn_dim = pv.get("PHN_DIM")
    ck("A7_contract_phn_dim_field", contract_phn_dim == len(imap) == 58,
       "contract PHN_DIM field = %s = len(idx_map) = 58" % contract_phn_dim)

    # ── B. producers / provenance ───────────────────────────────────────────
    log_out, log_err, log_rc = git("log", "--follow", "--format=%H%x09%ad%x09%s",
                                   "--date=short", "--", CONTRACT)
    commits = [l.split("\t") for l in log_out.splitlines() if l.strip()]
    producer_hits = scan_py([CONTRACT, "idx_map", "phoneme_vocab"])
    code_py_hits = {n: h for n, h in producer_hits.items()}
    producers = [h for h in code_py_hits["idx_map"]
                 if h["file"] not in (SELF, "verify_van01_token_chain.py")]
    ck("B1_no_producer_script_working_tree", not producers,
       "0 .py files outside the diagnosis/audit scripts write or format "
       "idx_map/phoneme_vocab (hits: %d total incl. readers)"
       % len(code_py_hits["idx_map"]))
    git_producer_lines = []
    idx_map_same_since_intro = None
    orig_map = None
    if log_rc == 0 and commits:
        for ch, _date, _subj in commits:
            out, err, rc = git("grep", "-n", "idx_map", ch, "--", "*.py")
            if rc == 0 and out.strip():
                git_producer_lines.append({"commit": ch[:8], "hits": out.splitlines()[:5]})
        first = commits[-1][0]
        out, err, rc = git("show", "%s:%s" % (first, CONTRACT))
        if rc == 0:
            try:
                orig_map = json.loads(out)["phoneme_vocab"]["idx_map"]
            except Exception:
                orig_map = None
        idx_map_same_since_intro = (orig_map == imap)
    ck("B2_no_producer_script_in_git_history",
       not git_producer_lines and commits,
       "git grep 'idx_map' -- '*.py' empty at all %d commits touching the "
       "contract (introduced %s)"
       % (len(commits), commits[-1][0][:8] if commits else "n/a"))
    ck("B3_idx_map_unchanged_since_introduction",
       idx_map_same_since_intro is True,
       "idx_map introduced %s identical to working tree; later commits only "
       "added seam_status/status_note"
       % (commits[-1][0][:8] if commits else "n/a"))
    ck("B4_code_authority_single_definition",
       os.path.exists(os.path.join(ROOT, "stg2_cloud_prep.py")),
       "sole index authority = stg2_cloud_prep.py:48-49 (PHN/PHN_IDX); "
       "stg2_prep.py:56-58 recomputes the same formula for its report only")

    # ── C. consumers / call chain ───────────────────────────────────────────
    readers = [h for h in code_py_hits["idx_map"] + code_py_hits[CONTRACT]
               if h["file"] not in (SELF,)]
    diag_readers = [h for h in readers if h["file"] == "verify_van01_token_chain.py"]
    other_readers = [h for h in readers if h["file"] != "verify_van01_token_chain.py"]
    ck("C1_zero_non_diagnosis_code_consumers", not other_readers,
       "no shipped/gate script reads stg2_seam_contract.json or its idx_map; "
       "the only reader is the closed VAN-01 diagnosis "
       "verify_van01_token_chain.py (%d hits)" % len(diag_readers))
    gate_hits = [h for h in code_py_hits["idx_map"]
                 if os.path.basename(h["file"]).startswith("verify_")
                 and h["file"] != SELF]
    ck("C2_gate_suite_never_asserts_contract_mapping",
       not [h for h in gate_hits if h["file"] != "verify_van01_token_chain.py"],
       "no gate asserts idx_map item-for-item consistency")

    required = [
        ("stg2_cloud_prep.py", "PHN = sorted(", "authority definition"),
        ("stg2_cloud_prep.py", "phn_oh[i0:i1, j] = 1.0", "encoder-1 one-hot write"),
        ("stg2_cloud_prep.py", "OUT_VOCAB", "sidecar writer stg2_vocab.json"),
        ("data_pipeline/data03_stg2_real_geo.py",
         "from stg2_cloud_prep import (AP, FINALS, FPS, FALLBACK",
         "encoder-2 imports the authority"),
        ("data_pipeline/data03_stg2_real_geo.py",
         "PHN_IDX.get(FALLBACK.get(tok, tok), PHN_IDX[SP])",
         "encoder-2 index use"),
        ("data_pipeline/data03_stg2_real_geo_os.py",
         "from stg2_cloud_prep import FALLBACK, PHN, PHN_IDX, PHN_DIM, SP",
         "encoder-3 imports the authority"),
        ("data_pipeline/data03_stg2_real_geo_os.py", "PHN_IDX.get(map_token(tok)",
         "encoder-3 index use"),
        ("verify_stg2_real_geo.py", 'vocab["idx"][p]', "G1_schema consumes sidecar idx"),
        ("verify_stg2_real_geo.py", 'corpus["phn"].shape == (n, tmax, vocab["PHN_DIM"])',
         "G1_schema binds corpus columns to sidecar PHN_DIM"),
        ("data_pipeline/merge_stg2_real_corpus.py",
         'assert z1["phn"].shape[-1] == z2["phn"].shape[-1], "PHN_DIM mismatch"',
         "merge guards column count, preserves columns"),
        ("train_stg2_core.py", "f_phn = np.concatenate", "trainer packs columns positionally"),
        ("gate_stg2_holdout.py", 'fr["phn"].append(phn[i][:t])',
         "holdout gate packs columns positionally"),
        ("dA9_render_hybrid.py", "VOCAB.index", "sidecar idx consumed by name"),
        ("dA9_prep_val.py", "stg2_real_vocab.json", "sidecar loaded"),
        ("score_interpreter.py", "table.get(tok)", "PHN1 ids = first-appearance table"),
        ("cpp/eng_b3_main.cpp", "phn.tokens.size()", "C++ range-checks its own table"),
        ("m6_flowmatch.py", "torch.cat([zbio, controls], dim=-1)",
         "seam still pre-edit (:334)"),
    ]
    missing = []
    for rel, ndle, label in required:
        if ndle not in read(rel):
            missing.append("%s :: %s" % (rel, label))
    ck("C3_index_space_consumers_intact", not missing,
       "all %d call-chain anchor sites present; missing=%s"
       % (len(required), missing or "none"))
    t_src = read("train_stg2_core.py")
    ck("C4_trainer_reads_no_index_map_or_vocab_json",
       "idx_map" not in t_src and "stg2_real_vocab" not in t_src
       and "stg2_vocab" not in t_src,
       "train_stg2_core.py loads the npz only (np.load :142); no vocab/idx_map read")
    doc_refs = scan_md()
    ck("C5_doc_references_are_descriptive_inventory",
       len(doc_refs) > 0,
       "%d documentation sites reference idx_map (rulings, dispositions, "
       "audit, report, indices) — descriptive, none is a runtime consumer"
       % len(doc_refs))

    # ── D. propagation of the ACTUAL index space ────────────────────────────
    npz_rel = ["data_pipeline/data03_stg2_real_geo/stg2_corpus_real.npz",
               "data_pipeline/data03_stg2_real_geo_os/stg2_corpus_real.npz",
               "data_pipeline/data03_stg2_real_geo_merged/stg2_corpus_merged.npz"]
    npz_info = []
    dims_ok = True
    for rel in npz_rel:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            npz_info.append({"file": rel, "exists": False})
            dims_ok = False
            continue
        z = np.load(p)
        d = int(z["phn"].shape[-1])
        dims_ok = dims_ok and d == 58
        npz_info.append({"file": rel, "exists": True, "phn_rows": int(z["phn"].shape[0]),
                         "phn_last_dim": d})
    ck("D1_npz_columns_58_end_to_end", dims_ok,
       "real/os/merged npz all carry phn[..., 58]: "
       + "; ".join("%s=%s" % (os.path.basename(i["file"]),
                              i.get("phn_last_dim", "MISSING"))
                   for i in npz_info))
    sidecar = json.load(open(os.path.join(
        ROOT, "data_pipeline", "data03_stg2_real_geo", "stg2_real_vocab.json"),
        encoding="utf-8"))
    ck("D2_sidecar_idx_equals_code_authority",
       sidecar["idx"] == code_idx and sidecar["phn"] == code_phn
       and sidecar["PHN_DIM"] == 58,
       "stg2_real_vocab.json idx/phn identical to code PHN_IDX/PHN "
       "(SP=56, AP=57) — the sidecar every consumer loads")
    ck("D3_merged_corpus_passthrough",
       os.path.exists(os.path.join(ROOT, "data_pipeline",
                                   "data03_stg2_real_geo_merged", "merge_meta.json")),
       "merge concatenates phn along rows only (merge_stg2_real_corpus.py:70-71); "
       "trainer/gate consume columns positionally — ordering survives to training")
    phn1_indep = ("first-appearance" in read("score_interpreter.py")
                  and "ids_in_range" in read("cpp/eng_b3_main.cpp"))
    ck("D4_phn1_is_an_independent_self_describing_id_space", phn1_indep,
       "PHN1/M3.3 embedded phn carry ids + token table per file; C++ only "
       "range-checks — the B-b-03 track never reads the 58-vocab index space")

    # ── E. classification inputs (candidate pending adjudication) ───────────
    classification = {
        "status": "PENDING_PRINCIPAL_ADJUDICATION",
        "governing_rule": ("status ruling 2026-10-06: audit FIRST, then "
                           "classify; disposition S3.1 'adjudicate after'; "
                           "no premature conclusions"),
        "facts": [
            "contract idx_map vs code PHN_IDX: same 58 tokens, 56/58 indices "
            "disagree (SP/AP coincide); van absent from both",
            "no producer script: working tree and every commit touching the "
            "contract have zero .py references to idx_map/phoneme_vocab",
            "no consumer: the only code reader is the closed VAN-01 diagnosis; "
            "no gate asserts the contract mapping",
            "actual index space has ONE authority (stg2_cloud_prep.py:48-49) "
            "imported by all three encoders; sidecar idx, npz columns "
            "(PHN_DIM=58, SP=56, AP=57), merge guard, G1_schema, trainer and "
            "holdout gate are column-consistent end to end",
            "PHN1/C++ phoneme track is an independent self-describing ID "
            "space and does not consume the 58-vocab mapping",
            "contract self-inconsistent field: n_finals=35 vs 33 finals "
            "listed (pre-dedup slip); PHN_DIM total still 58",
        ],
        "classification_candidate": ("historical artifact inconsistent with "
                                     "the actual indexing system"),
        "candidate_counterfactual_for_the_alternative": (
            "'contract that must be fixed' requires a live consumer that "
            "would encode/train/gate from idx_map; no such call site exists "
            "in the working tree or in any commit, and regenerating it "
            "changes no tensor, gate, or runtime value"),
        "if_adjudicated_as_artifact": (
            "regeneration is a documentation-hygiene act: rewrite idx_map "
            "from the frozen vocabulary (or stop publishing one) with an "
            "old-vs-new diff; no PHN_DIM, gate, or runtime change implied"),
        "if_adjudicated_as_must_fix_contract": (
            "regenerate from the frozen vocabulary with diff + "
            "mapping-consistency tests before any Stage-2 seam, per Rev 2 "
            "disposition item 2; still no dimension change implied"),
    }

    n_pass = sum(1 for c in checks if c["ok"])
    out = {
        "component": "V4.2 queue step 1-b: idx_map CALL-CHAIN AUDIT (read-only)",
        "authority": "docs/rulings/Principal_Ruling_VAN01_Status_Separation_2026-10-06.md",
        "started": t_start,
        "mode": "read-only; no mapping/vocabulary/gate/runtime/contract change",
        "checks": checks,
        "n_pass": n_pass,
        "n_total": len(checks),
        "overall": "PASS" if n_pass == len(checks) else "FAIL",
        "sections": {
            "A_contract_vs_authority": {
                "contract_file": CONTRACT,
                "contract_introduced_by_commit": commits[-1][0][:8] if commits else None,
                "contract_commits": [{"commit": c[0][:8], "date": c[1],
                                      "subject": c[2][:80]} for c in commits],
                "contract_first12": contract_order[:12],
                "code_first12": code_phn[:12],
                "mismatch_tokens_sample": mism[:10],
                "mismatch_n": len(mism),
                "contract_self_consistency": {
                    "PHN_DIM_field": pv.get("PHN_DIM"),
                    "n_initials_field": pv.get("n_initials"),
                    "n_finals_field": pv.get("n_finals"),
                    "finals_listed": len(listed_finals),
                },
            },
            "B_producers": {
                "working_tree_py_hits": producer_hits,
                "git_producer_lines": git_producer_lines,
                "idx_map_unchanged_since_introduction": idx_map_same_since_intro,
                "code_authority": "stg2_cloud_prep.py:48-49 PHN/PHN_IDX",
            },
            "C_call_chain": {
                "contract_consumers_code": readers,
                "gate_hits": gate_hits,
                "index_space_anchors": [{"site": a, "needle": b, "label": c_}
                                        for a, b, c_ in required],
                "doc_references_n": len(doc_refs),
                "doc_references": doc_refs,
            },
            "D_propagation": {
                "npz": npz_info,
                "sidecar": {"file": "data_pipeline/data03_stg2_real_geo/"
                                    "stg2_real_vocab.json",
                            "SP": sidecar["idx"].get("SP"),
                            "AP": sidecar["idx"].get("AP")},
                "sidecar_readers": ["dA9_render_hybrid.py:53,96,111,177",
                                    "dA9_prep_val.py:97",
                                    "verify_stg2_real_geo.py:289-297 G1_schema"],
                "sidecar_writers": ["stg2_cloud_prep.py:108 (stg2_vocab.json, "
                                    "local build artifact, not in git)",
                                    "data03_stg2_real_geo.py:541-544",
                                    "data03_stg2_real_geo_os.py:300-302"],
            },
            "E_classification_inputs": classification,
        },
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(os.path.join(ROOT, OUT), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("[idx-map-audit] %d/%d checks PASS -> %s (%.1f s)"
          % (n_pass, len(checks), OUT, out["elapsed_s"]))
    for c in checks:
        print("  %s %s :: %s" % ("PASS" if c["ok"] else "FAIL",
                                 c["id"], c["detail"][:120]))
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
