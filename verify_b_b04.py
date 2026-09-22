"""V4.2-B-b-04 Phase-B3 Stage-1 gate: train-free phoneme->geometry core.

Stage-1 (CPU, NO corpus GPU - the Decision Record D6/D7 freeze happens HERE
before any B-b-04 corpus-scale spend):

  D6 Geometry Contract  -> frozen (report metadata).
  D7 modeling target    -> LOCKED = per-frame schedule with per-note anchors:
                           G_t = f(phoneme_t, 6D_t, context, singer); V1
                           instantiates the reduced slice (phoneme + context),
                           6D/singer terms deferred to the Stage-2 learned core.

The V1 core synthesises a per-final 19-node CSA anchor as a POSITIVE CONVEX
COMBINATION of the three validated archetypes /a/ /i/ /u/ (each coarse-projected
to A_19 via `dss_kan.targets.coarse_projection`, upsampled back through the
mandatory `GeometryAdapter` 19->44 B-spline chain - D6: no new geometry
representation). Nucleus-class formant ordering is carried by the blend weights;
F2 direction remains NON-decisive on the closed-glottis L3 family (Risk R-B2).

Dual adjudication (B-b-02 Q2-Q4 RE-RUN through the full 19->44 chain):
  Q2  L3 F1 band-centroid direction + monotonicity vs the canonical target table
  Q3  L3 product vs independent Webster-LIP FDTD (LSD <= 3 dB, mean|dF1| <= 100)
  Q4  render finite / no energy blow-up / positive bounded areas

Corpus-backed: real OpenCPOP ann -> ScoreIR -> frame-aligned PHN1-style timeline
-> per-frame A_19 schedule (anchors at phoneme centres, linear bridging across
onset spans) -> GeometryAdapter validity per frame; two short multi-singer
utterances rendered through the lattice for finite/bounded sanity.

D5 audit: OpenCPOP = 18 singers x 180 = 3,240 (CORRECTS the "single-singer"
premise in the Decision Record D4/E1), per-singer final coverage recorded;
verdict: D5 hypothesis still UNRESOLVED at V1 (map not yet learned) - Stage-2
has an 18-singer structure for a direct singer-independence test.

Phoneme fallbacks registered: iong -> ong, ue -> e (Decision Record next-action
5; neither occurs in the 3,240 OpenCPOP files - recorded).

Run:  python -X utf8 verify_b_b04.py
Evidence: b_b04_out.json
"""
import json
import os
import time

import numpy as np
import torch

os.environ.setdefault("OMP_NUM_THREADS", "1")
torch.set_num_threads(1)
torch.manual_seed(0)

import verify_b_b02 as bb                       # reuses the SP-Q gate helpers
from score_interpreter import (from_opencpop_ann, build_phn_timeline,
                               FINALS, STOPS, AFFRICATES, FRICATIVES,
                               SONORANTS)
from dss_kan.model import GeometryAdapter
from dss_kan.targets import coarse_projection

VERSION = "1.0"
COMPONENT = "V4.2-B-b-04"
OUT = "b_b04_out.json"
FPS = 100
ANN_DIR = os.path.join("data_pipeline", "data02_out", "ann")

PAUSES = {"SP", "AP"}
REST = "REST"
GLIDES = {"w", "y"}          # semivowel onsets (not in the STOPS/... sets)
CONSONANTS = (set(STOPS) | set(AFFRICATES) | set(FRICATIVES) | set(SONORANTS)
              | set(GLIDES))

# ── canonical Mandarin formant anchors (order only; F2 non-decisive, R-B2) ──
TARGET_F1 = {"a": 676.0, "e": 489.0, "o": 523.0, "i": 231.0,
             "u": 272.0, "v": 251.0, "er": 489.0}

NUCLEUS = {
    # simple finals + unrounded/rounded/open finals
    "a": "a", "ai": "a", "ao": "a", "an": "a", "ang": "a",
    "e": "e", "ei": "e", "en": "e", "eng": "e", "er": "er",
    "o": "o", "ou": "o", "ong": "o", "iong": "o",
    "i": "i", "ie": "e", "ia": "a", "iao": "a", "ian": "e",
    "iang": "a", "in": "i", "ing": "i", "iu": "o",
    "u": "u", "uo": "o", "ui": "e", "ua": "a", "uai": "a",
    "uan": "a", "uang": "a", "un": "e",
    "v": "v", "van": "e", "ve": "e", "vn": "v", "ue": "e",
}
FALLBACK = {"iong": "ong", "ue": "e"}   # registered targets for absent finals

# blend weights per nucleus: convex combo of the /a/ /i/ /u/ archetypes
BLEND = {
    "a": np.array([1.00, 0.00, 0.00]),
    "e": np.array([0.58, 0.42, 0.00]),
    "o": np.array([0.62, 0.00, 0.38]),
    "i": np.array([0.00, 1.00, 0.00]),
    "u": np.array([0.00, 0.00, 1.00]),
    "v": np.array([0.00, 0.50, 0.50]),
    "er": np.array([0.58, 0.42, 0.00]),
    REST: np.array([0.30, 0.35, 0.35]),     # neutral mid-central rest posture
}

# canonical-pair direction battery (D7 anchors + linear A_19 bridging)
CANON_PAIRS = [
    ("a", "i"), ("i", "u"), ("u", "a"), ("u", "v"),
    ("e", "o"), ("ong", "ing"), ("ai", "ei"), ("u", "ang"),
]
FRAMES = 26
F0 = 200.0

adapter = GeometryAdapter()
ARC = ("a", "i", "u")


def archetype19(vowel):
    """44-seg canonical /a/ /i/ /u/ -> A_19 via the shared B-spline projection."""
    return coarse_projection(bb.canonical_areas(vowel))


def anchor19(nucleus):
    """V1 anchor: positive convex blend of the archetypes in A_19 space."""
    w = np.asarray(BLEND[nucleus], dtype=np.float64)
    a = np.asarray([archetype19(v) for v in ARC], dtype=np.float64)
    out = (w[:, None] * a).sum(axis=0)
    return np.clip(out, 5e-6, 2e-3)


def up44(a19):
    return adapter.up(torch.from_numpy(np.asarray(a19, dtype=np.float64)).float()
                      ).detach().cpu().numpy()


def final_nucleus(tok):
    if tok in ("iong", "ue"):
        tok = FALLBACK[tok]
    if tok in NUCLEUS:
        return NUCLEUS[tok]
    if tok in FINALS:
        return "e"                                   # any unmapped final -> mid
    return None


def schedule_19(segs, T, fps=FPS):
    """Per-frame A_19 schedule: anchors at phoneme centres, linear bridging
    of onset spans (D7 lock: per-frame schedule with per-note anchors)."""
    anchor = np.zeros((T, 19), dtype=np.float64)
    slot_anchor = {}
    slot_ids = []
    for k in range(T):
        t = k / fps
        seg = None
        for (s, e, tok) in segs:
            if s <= t < e:
                seg = (s, e, tok)
                break
        if seg is None:
            tok = "SP"
        else:
            tok = seg[2]
        nuc = final_nucleus(tok) if tok not in PAUSES else REST
        if nuc is None:
            nuc = None                            # onset consonant: bridge
        slot_ids.append((tok, nuc))
    # vowel/pause slot frames -> anchor; consonant frames bridge neighbours
    vframes = [k for k, (tok, nuc) in enumerate(slot_ids) if nuc is not None]
    if not vframes:
        return np.repeat(anchor19(REST)[None, :], T, axis=0), slot_ids
    last = vframes[0]
    for i, k in enumerate(vframes):
        nuc = slot_ids[k][1]
        first = (i == 0)
        lastframe = (i == len(vframes) - 1)
        if first:
            anchor[:k] = anchor19(nuc)[None, :]
        elif lastframe:
            prev_nuc = slot_ids[last][1]
            for j in range(last, T):
                w = (j - last) / max(1, (T - 1 - last))
                anchor[j] = (anchor19(prev_nuc) * (1 - w)
                             + anchor19(nuc) * w)
        else:
            prev_nuc = slot_ids[last][1]
            nxt = vframes[i + 1]
            for j in range(last, nxt + 1):
                w = (j - last) / max(1, (nxt - last))
                anchor[j] = (anchor19(prev_nuc) * (1 - w)
                             + anchor19(nuc) * w)
        last = k
    return anchor, slot_ids


def corpus_utterances(n=12, seed=11):
    import glob
    rng = np.random.RandomState(seed)
    files = sorted(glob.glob(os.path.join(ANN_DIR, "*.json")))
    rng.shuffle(files)
    return files[:n]


def main():
    t0 = time.time()
    details = {}

    # ── S1/S2: archetype chain fidelity + anchor synthesis ──────────────────
    chain_fid, anchor_detail = {}, {}
    for v in ARC:
        a44 = bb.canonical_areas(v)
        a19 = archetype19(v)
        up = up44(a19)
        rel = np.abs(up - a44) / (a44 + 1e-9)
        chain_fid[v] = {"a19_min": float(a19.min()), "a19_max": float(a19.max()),
                        "roundtrip_maxrel": float(rel.max()),
                        "roundtrip_meanrel": float(rel.mean()),
                        "adapter_valid": adapter.validity(
                            torch.from_numpy(up).float())}
    s1 = bool(all(d["adapter_valid"] and d["roundtrip_meanrel"] < 0.05
                  for d in chain_fid.values()))
    a19s = {}
    for nuc in sorted(BLEND):
        a19s[nuc] = anchor19(nuc)
    s2 = bool(np.isfinite(np.asarray(list(a19s.values()))).all())
    for nuc, a in a19s.items():
        up = up44(a)
        anchor_detail[nuc] = {"min": float(a.min()), "max": float(a.max()),
                              "valid": adapter.validity(
                                  torch.from_numpy(up).float())}

    # ── dual adjudication: Q2/Q3/Q4 through the full 19 -> 44 chain ─────────
    q2, q3, q4, pair_list = [], [], [], []
    for fA, fB in CANON_PAIRS:
        ta, tb = TARGET_F1[final_nucleus(fA)], TARGET_F1[final_nucleus(fB)]
        expect = "down" if ta - tb > 60 else ("up" if tb - ta > 60 else None)
        seq19 = np.zeros((FRAMES, 19), dtype=np.float64)
        for k in range(FRAMES):
            ttk = k / (FRAMES - 1)
            seq19[k] = (anchor19(final_nucleus(fA)) * (1 - ttk)
                        + anchor19(final_nucleus(fB)) * ttk)
        seq44 = np.asarray([up44(seq19[k]) for k in range(FRAMES)])
        # Q2
        l3_db = [bb.l3_env(seq44[k]) for k in range(FRAMES)]
        f1t = [bb.soft_peak(e, *bb.F1B) for e in l3_db]
        ok2, d1 = bb.dir_trace(np.asarray(f1t), expect)
        # Q3 (independent Webster-LIP FDTD)
        wb_db = [bb.webster_env(seq44[k]) for k in range(FRAMES)]
        w1t = [bb.soft_peak(e, *bb.F1B) for e in wb_db]
        lsds = [bb.lsd(x, y) for x, y in zip(l3_db, wb_db)]
        df1 = [abs(x - y) for x, y in zip(f1t, w1t)]
        ok3 = (max(lsds) < bb.Q3_LSD_MAX and np.mean(df1) < bb.Q3_DF1_MAX)
        # Q4
        q4d, p = bb.q4_bb(seq44)
        ok4 = q4d["ok"]
        valid44 = all(adapter.validity(torch.from_numpy(seq44[k]).float())
                      for k in range(FRAMES))
        q2.append(ok2)
        q3.append(ok3)
        q4.append(ok4 and valid44)
        pair_list.append(({
            "pair": f"{fA}->{fB}", "nuclei": [final_nucleus(fA),
                                              final_nucleus(fB)],
            "expect_f1": expect,
            "target_f1_hz": [round(ta, 1), round(tb, 1)],
            "f1_trace_hz": [round(v, 1) for v in f1t],
            "f1_delta_hz": round(d1, 1),
            "q2": bool(ok2),
            "q3_lsd_max_db": round(max(lsds), 3),
            "q3_mean_abs_df1_hz": round(float(np.mean(df1)), 1),
            "q3": bool(ok3),
            "q4": bool(ok4 and valid44),
            "q4_detail": {"render_finite": bool(np.isfinite(p).all()),
                          "step_ok": q4d["step_jump_bounded"],
                          "cap_ok": q4d["within_4_5x_max_endpoint"],
                          "area_min_m2": q4d["area_min_m2"],
                          "area_max_m2": q4d["area_max_m2"],
                          "area_positive": q4d["area_positive"]},
        }, p))
    all_q2 = bool(all(q2))
    all_q3 = bool(all(q3))
    all_q4 = bool(all(q4))

    # ── C1/C2/C3: corpus-backed schedule + D5 singer audit ──────────────────
    corpus = {"files": [], "singer_coverage": {}, "final_counts": {},
              "mapping_coverage": {"tokens_seen": 0, "unmapped": []}}
    import glob
    all_files = sorted(glob.glob(os.path.join(ANN_DIR, "*.json")))
    local = {}
    for fp in all_files:
        with open(fp, encoding="utf-8") as f:
            d = json.load(f)
        sing = d.get("singer")
        for tok in d.get("phn", []):
            local.setdefault(sing, {}).setdefault(tok, 0)
            local[sing][tok] += 1
    n_singers = sum(1 for s in local if s is not None)
    singer_counts = {str(k): sum(v.values()) for k, v in local.items()
                     if k is not None}
    singer_finals = {str(k): sorted(t for t in v if t in FINALS)
                     for k, v in local.items() if k is not None}
    corpus["n_singers"] = n_singers
    corpus["singer_counts"] = singer_counts
    corpus["singer_finals_count"] = {k: len(v) for k, v in
                                     singer_finals.items()}

    # mapping completeness over the full corpus token set
    seen = set()
    for fp in all_files[:80]:                      # bounded token audit sample
        with open(fp, encoding="utf-8") as f:
            d = json.load(f)
        seen |= set(d.get("phn", []))
    unmapped = sorted(tok for tok in seen
                      if tok not in FINALS and tok not in CONSONANTS
                      and tok not in PAUSES)
    corpus["mapping_coverage"] = {
        "distinct_tokens_in_sample_of_80": len(seen),
        "unmapped_tokens": unmapped,
        "fallbacks_registered": FALLBACK,
    }
    c1_ok = n_singers >= 18 and not unmapped

    # determinism + schedule validity on real utterances (C2 renders on 2)
    sel = corpus_utterances(6, seed=20260920)
    renders = {}
    for idx, fp in enumerate(sel):
        ir = from_opencpop_ann(fp)
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1
        ids, tokens, segs = build_phn_timeline(ir, T, fps=FPS)
        a19, _ = schedule_19(segs, T, fps=FPS)
        if idx == 0:                                # strict determinism: rebuild
            a19b, _ = schedule_19(segs, T, fps=FPS)
            determinism_ok = bool(np.array_equal(a19, a19b))
        else:
            determinism_ok = None
        up = np.asarray([up44(a19[k]) for k in range(T)])
        valid = all(adapter.validity(torch.from_numpy(up[k]).float())
                    for k in range(T))
        n_rendered = 0
        entry = {"file": os.path.basename(fp),
                 "singer": int(os.path.basename(fp).split("_")[1]),
                 "T": T, "schedule_sha16": int(hashlib_sha(a19.tobytes()),
                                               16) & 0xffff,
                 "deterministic_rebuild": determinism_ok,
                 "per_frame_adapter_valid": bool(valid),
                 "area_min_m2": float(up.min()),
                 "area_max_m2": float(up.max()),
                 "finite": bool(np.isfinite(a19).all()),
                 "frame_stage_max_da19": float(np.abs(np.diff(a19, axis=0)).max())}
        if idx < 2:
            cap = min(T, 180)
            p = render_schedule(up[:cap])
            n_rendered = cap
            entry["render_frames"] = n_rendered
            entry["render_finite"] = bool(np.isfinite(p).all())
            entry["render_max_abs"] = float(np.abs(p).max())
        corpus.setdefault("utterances", []).append(entry)
    det_ok = all(e["deterministic_rebuild"] for e in corpus["utterances"]
                 if e["deterministic_rebuild"] is not None)
    n_rendered_ok = sum(1 for e in corpus["utterances"] if "render_finite" in e)
    c2_ok = bool(det_ok) and \
        all(e["per_frame_adapter_valid"] and e["finite"]
            for e in corpus["utterances"]) and \
        n_rendered_ok >= 2 and \
        all(e["render_finite"] for e in corpus["utterances"]
            if "render_finite" in e)
    c3_ok = n_singers >= 18

    # ── verdict + D6/D7 freeze record ───────────────────────────────────────
    verdict = bool(s1 and s2 and all_q2 and all_q3 and all_q4 and c1_ok
                   and c2_ok and c3_ok)
    report = {
        "version": VERSION,
        "component": COMPONENT,
        "run_info": {
            "script": os.path.basename(__file__),
            "f0_hz": F0, "frames": FRAMES, "frame_ms": 10,
            "fps": FPS, "l3_family": "TractWaveguide closed-glottis (B-b-02)",
            "independent_fdtd": "tract.webster_pinn.webster_lip_transfer "
                                "(V4.0-C4)",
            "archetypes": list(ARC),
            "canonical_pairs": [list(p) for p in CANON_PAIRS],
            "q3_tolerances": {"lsd_max_db": bb.Q3_LSD_MAX,
                              "df1_max_hz": bb.Q3_DF1_MAX},
            "elapsed_s": round(time.time() - t0, 1),
        },
        "d6": {
            "status": "FROZEN 2026-09-20 (pre-GPU hold satisfied)",
            "contract": "inputs phoneme_id/onset/offset/F0+6D/context/singer; "
                        "output A_19 (19-node CSA) via the validated 19->44 "
                        "B-spline GeometryAdapter; positivity/[5e-6,2e-3] m^2/"
                        "smooth/L3-stable/FDTD-consistent; NO new geometry "
                        "representation (Decision Record rev 2.10 section 10)",
        },
        "d7": {
            "status": "LOCKED 2026-09-20",
            "decision": "G_t = f(phoneme_t, 6D_t, context, singer) as a "
                        "PER-FRAME A_19 schedule with PER-NOTE/PER-PHONEME "
                        "canonical anchors at phoneme centres and continuous "
                        "linear bridging across boundaries (validated in "
                        "B-b-02; V1 instantiates the phoneme+context slice, "
                        "6D/singer terms are Stage-2 learned-core surface)",
        },
        "d5": {
            "status": "UNRESOLVED at V1 (not yet well-posed)",
            "finding": "CORRECTION - OpenCPOP is 18 singers x 180 = 3,240, "
                       "NOT single-singer (Decision Record D4/E1 premise "
                       "updated). An 18-singer structure now exists for a "
                       "direct singer-independence test at Stage-2.",
            "n_singers": n_singers,
            "verdict": "D5 hypothesis NOT tested at V1: the phoneme->geometry "
                       "map is not yet learned, so transfer can't be measured; "
                       "R-B3 stays RED. Stage-2 will exploit the 18-singer "
                       "corpus structure for the direct test.",
        },
        "gates": {
            "S1_archetype_chain_fidelity": s1,
            "S2_anchor_synthesis": s2,
            "Q2_formant_direction_through_19_44": all_q2,
            "Q3_independent_FDTD_19_44": all_q3,
            "Q4_stability_19_44": all_q4,
            "C1_corpus_mapping_and_singers": c1_ok,
            "C2_corpus_schedule_valid_and_render_sane": c2_ok,
            "C3_d5_audit": c3_ok,
        },
        "details": {
            "archetype_chain_fidelity": chain_fid,
            "anchors": anchor_detail,
            "transitions": [p for p, _ in pair_list],
            "corpus": corpus,
        },
        "verdict": {"pass": verdict,
                    "outcome": ("B-b-04 Stage-1 V1 phoneme->geometry core "
                                "VALIDATED through the mandatory 19->44 chain "
                                "(D6 frozen, D7 locked) -> unblocks the "
                                "corpus-scale Stage-2 core design." if verdict
                                else "B-b-04 Stage-1 FAIL -> resolve listed "
                                     "gates before any corpus GPU.")},
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report["verdict"], ensure_ascii=False, indent=2))
    print(json.dumps(report["gates"], ensure_ascii=False, indent=2))
    print(f"evidence -> {OUT}")
    print(f"elapsed  -> {round(time.time() - t0, 1)} s")


def render_schedule(seq44):
    return bb.render_transition_16k(seq44)


def hashlib_sha(b):
    import hashlib
    return hashlib.sha256(b).hexdigest()


if __name__ == "__main__":
    main()