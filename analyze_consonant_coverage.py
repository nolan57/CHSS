# -*- coding: utf-8 -*-
"""analyze_consonant_coverage: main-line item 2 first step — consonant
coverage-gap inventory (five-workstream parallel-now table, 2026-10-10).

Read-only inventory across four executable layers, each re-derived from
committed authorities (no prose sources):

  L1 conditioning  stg2_cloud_prep.PHN / PHN_DIM (58) — are all 23
                   initials expressible in the Stage-2 phoneme seam?
  L2 renderer      render_characters.INITIALS (23) vs dA9_registry.json
                   onsets (event spec) — which initials realize as a CV
                   event trajectory vs the pure-vowel fallback at
                   render_characters.render_syllable (ini_spec None path)?
  L3 physics       P3-H1/H2 validated consonant-phone scope — gate keys
                   of bb_c1_recognizer_go_nogo / bb_c1_gesture_render /
                   p3_h2_go_nogo (s/t only).
  Test layers      p7_testset.json per-initial support (dev/holdout),
                   verify_p7_1_instrument_out.json n_per_class,
                   verify_p7_2_rendered_out.json realized recall +
                   INIT_SUB_* confusion taxonomy.

Gap classes (DESCRIPTIVE — thresholds belong to the independent-experiment
design doc, not here):
  GAP-R  renderer realization gap: no onset spec -> rendered as a bare
         vowel (hard gap = true consonants; glide gap = y/w where the
         fallback is partly by design).
  GAP-P  physics validation gap: event layer wired for the phone but the
         phone is outside the P3-H1/H2 validated scope.
  GAP-T  test measurability gap: per-initial holdout support < 10
         (P7-0 registered only a group-level >= 10 bar).

Gates CINV-1..6 are STRUCTURAL consistency checks of the inventory
(re-derivation from committed evidence), not performance bars.
Writes analyze_consonant_coverage_out.json.
"""
import hashlib
import json
import os
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import render_characters as rc            # noqa: E402
import verify_p7_0_testset as p0          # noqa: E402
import stg2_cloud_prep as s2               # noqa: E402

REG_PATH = os.path.join(BASE, "dA9_registry.json")
TESTSET_PATH = os.path.join(BASE, "p7_testset.json")
P71_PATH = os.path.join(BASE, "verify_p7_1_instrument_out.json")
P72_PATH = os.path.join(BASE, "verify_p7_2_rendered_out.json")
BB_REC_PATH = os.path.join(BASE, "bb_c1_recognizer_go_nogo.json")
BB_GEST_PATH = os.path.join(BASE, "bb_c1_gesture_render.json")
H2_PATH = os.path.join(BASE, "p3_h2_go_nogo.json")
EVID_OUT = os.path.join(BASE, "analyze_consonant_coverage_out.json")

GROUP_ORDER = ("labial", "alveolar", "retroflex", "palatal", "velar",
               "glide", "zero")
GROUP_INIS = {
    "labial": ["b", "p", "m", "f"],
    "alveolar": ["d", "t", "n", "l", "z", "c", "s"],
    "retroflex": ["zh", "ch", "sh", "r"],
    "palatal": ["j", "q", "x"],
    "velar": ["g", "k", "h"],
    "glide": ["y", "w"],
}
LOW_SUPPORT_BAR = 10          # GAP-T descriptive threshold (design doc)


def sha16(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def jload(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    t0 = time.time()
    reg = jload(REG_PATH)
    onsets = reg.get("onsets", {})
    testset = jload(TESTSET_PATH)
    p71 = jload(P71_PATH)
    p72 = jload(P72_PATH)
    bb_rec = jload(BB_REC_PATH)
    bb_gest = jload(BB_GEST_PATH)
    h2 = jload(H2_PATH)

    initials = list(rc.INITIALS)
    g_rec, g_gest, g_h2 = set(bb_rec.get("gates", [])), \
        set(bb_gest.get("gates", [])), set(h2.get("gates", []))

    # ---- physics scope (s/t validated; asserted from gate keys) --------
    physics_markers = {
        "bb_c1_recognizer_R2_recall_s_t": "R2_recall_s_t" in g_rec,
        "bb_c1_gesture_render_s": any(k.endswith("_s") for k in g_gest),
        "bb_c1_gesture_render_t": any(k.endswith("_t") for k in g_gest),
        "p3_h2_s": "H2.1_s_not_outside" in g_h2,
        "p3_h2_t": "H2.1_t_not_outside" in g_h2,
    }
    validated_phones = ["s", "t"]

    # ---- per-initial support from the frozen test set -----------------
    def support(split):
        c = {}
        for r in testset[split]:
            if r["nucleus"] == "UNSCORED":
                continue
            key = r["ini"] or "(zero)"
            c[key] = c.get(key, 0) + 1
        return c

    dev_n, hold_n = support("dev"), support("holdout")

    # ---- P7-1 per-class instrument n ---------------------------------
    p71_npc = p71.get("data", {}).get("n_per_class", {}) or {}
    p71_ti = p71_npc.get("tier_i", {}) or {}      # per ini_group n
    p71_tf = p71_npc.get("tier_f", {}) or {}      # per nucleus n
    # ---- P7-2 realized recall + confusion taxonomy --------------------
    p72_recall = p72.get("metrics", {}).get("per_class_recall_inigroup", {}) or {}
    taxo = p72.get("taxonomy_counts", {}) or {}

    group_sub_errors = {g: {} for g in GROUP_ORDER}
    for k, v in taxo.items():
        if k.startswith("INIT_SUB_"):
            body = k[len("INIT_SUB_"):]
            if "->" in body:
                true_g, pred_g = body.split("->", 1)
                if true_g in group_sub_errors:
                    group_sub_errors[true_g][pred_g] = \
                        group_sub_errors[true_g].get(pred_g, 0) + v

    # ---- per-initial inventory rows -----------------------------------
    per_initial = []
    for ini in initials + [""]:
        key = ini or "(zero)"
        spec = onsets.get(ini) if ini else None
        if not ini:
            render_path = "zero_initial_pure_vowel"
        elif spec:
            render_path = "cv_event_traj"
        else:
            render_path = "pure_vowel_fallback"
        hard_gap = bool(ini) and ini not in onsets and \
            ini not in GROUP_INIS["glide"]
        glide_gap = bool(ini) and ini not in onsets and \
            ini in GROUP_INIS["glide"]
        per_initial.append({
            "ini": key,
            "group": p0.INIT_GROUP.get(ini, "zero"),
            "in_l1_vocab": (not ini) or (ini in s2.PHN),
            "render_path": render_path,
            "onset_spec": None if not spec else {
                "class": spec.get("class"),
                "place": spec.get("place"),
                "aspirated": spec.get("aspirated"),
                "events": spec.get("events"),
            },
            "physics_validated": ini in validated_phones,
            "dev_n": dev_n.get(key, 0),
            "holdout_n": hold_n.get(key, 0),
            "gap_R": "hard" if hard_gap else ("glide" if glide_gap else None),
            "gap_T": (dev_n.get(key, 0) < LOW_SUPPORT_BAR or
                      hold_n.get(key, 0) < LOW_SUPPORT_BAR),
        })

    # ---- per-group rollup ---------------------------------------------
    per_group = []
    for g in GROUP_ORDER:
        rows = [r for r in per_initial if r["group"] == g]
        per_group.append({
            "group": g,
            "initials": GROUP_INIS.get(g, ["(zero)"]),
            "rendered_cv": [r["ini"] for r in rows
                            if r["render_path"] == "cv_event_traj"],
            "fallback_vowel": [r["ini"] for r in rows
                               if r["render_path"] != "cv_event_traj"],
            "holdout_n": sum(hold_n.get(r["ini"], 0) for r in rows),
            "dev_n": sum(dev_n.get(r["ini"], 0) for r in rows),
            "p7_1_instrument_n": p71_ti.get(g),
            "p7_2_recall_ini": p72_recall.get(g),
            "p7_2_sub_errors": dict(sorted(
                group_sub_errors.get(g, {}).items(),
                key=lambda x: -x[1])),
        })

    # ---- gap classes ---------------------------------------------------
    hard = [r["ini"] for r in per_initial if r["gap_R"] == "hard"]
    glide = [r["ini"] for r in per_initial if r["gap_R"] == "glide"]
    wired_unvalidated = [r["ini"] for r in per_initial
                         if r["render_path"] == "cv_event_traj"
                         and not r["physics_validated"]]
    low_t = [r["ini"] for r in per_initial
             if (r["dev_n"] < LOW_SUPPORT_BAR or
                 r["holdout_n"] < LOW_SUPPORT_BAR)]

    # ---- structural gates ----------------------------------------------
    def gate(name, ok, detail):
        return {"pass": bool(ok), "detail": detail}

    onkeys = sorted(onsets)
    g1 = (len(initials) == 23 and set(p0.INIT_GROUP) == set(initials)
          and all(i in s2.PHN for i in initials))
    g2 = (len(onkeys) == 11 and set(onkeys) <= set(initials))
    g3 = (sum(hold_n.values()) == 514 and sum(dev_n.values()) == 502
          and len(hold_n) == 24 and len(dev_n) == 24)
    g4 = (p72.get("verdict", {}).get("pass") is True
          and set(p72_recall) == set(GROUP_ORDER)
          and p72.get("data", {}).get("n_scored") == 514)
    p71_ok = (p71.get("verdict", {}).get("pass") is True
              and len(p71_ti) >= 7
              and all(isinstance(v, (int, float)) and v >= 300
                      for v in p71_ti.values())
              and all(isinstance(v, (int, float)) and v >= 300
                      for v in p71_tf.values()))
    g6 = all(physics_markers.values()) and \
        bb_rec.get("verdict") == "GO" and h2.get("verdict") == "GO"

    gates = {
        "CINV-1_initial_inventory": gate(
            "CINV-1", g1,
            f"INITIALS n={len(initials)}; INIT_GROUP covers "
            f"{len(set(p0.INIT_GROUP))}; all in L1 58-dim PHN "
            f"(PHN_DIM={s2.PHN_DIM})"),
        "CINV-2_onset_registry": gate(
            "CINV-2", g2,
            f"onsets keys n={len(onkeys)}: {onkeys}"),
        "CINV-3_testset_support": gate(
            "CINV-3", g3,
            f"dev scored={sum(dev_n.values())} distinct={len(dev_n)}; "
            f"holdout scored={sum(hold_n.values())} distinct={len(hold_n)}"),
        "CINV-4_p72_evidence_join": gate(
            "CINV-4", g4,
            f"p7_2 verdict pass; acc_ini={p72['metrics'].get('acc_ini_group')} "
            f"acc_nuc={p72['metrics'].get('acc_nucleus')}; "
            f"recall groups={sorted(p72_recall)}"),
        "CINV-5_p71_instrument": gate(
            "CINV-5", p71_ok,
            f"tier_i={p71_ti} tier_f={p71_tf} (bar 300/class)"),
        "CINV-6_physics_scope": gate(
            "CINV-6", g6,
            f"markers={physics_markers}; recognizer verdict="
            f"{bb_rec.get('verdict')}; h2 verdict={h2.get('verdict')}; "
            f"validated phones={validated_phones}"),
    }

    passed = sum(1 for g in gates.values() if g["pass"])
    out = {
        "component": "consonant-coverage-inventory",
        "plan": "README five-workstream parallel-now (2026-10-10): "
                "inventory consonant coverage gaps + design independent "
                "experiments; strategy s10 next-action 2 (consonant "
                "modeling) first step",
        "authority": {
            "initials": "render_characters.INITIALS (23)",
            "group_table": "verify_p7_0_testset.INIT_GROUP (plan s3, 7 classes)",
            "onsets": "dA9_registry.json onsets",
            "l1_vocab": "stg2_cloud_prep.PHN (PHN_DIM=%d)" % s2.PHN_DIM,
            "testset_sha16": sha16(TESTSET_PATH),
            "p7_1_sha16": sha16(P71_PATH),
            "p7_2_sha16": sha16(P72_PATH),
            "bb_recognizer_sha16": sha16(BB_REC_PATH),
            "bb_gesture_sha16": sha16(BB_GEST_PATH),
            "p3_h2_sha16": sha16(H2_PATH),
        },
        "inventory": {
            "per_initial": per_initial,
            "per_group": per_group,
        },
        "gaps": {
            "GAP_R_hard": {"n": len(hard), "initials": hard,
                           "meaning": "in INITIALS, no onset spec -> "
                                      "rendered as bare vowel"},
            "GAP_R_glide": {"n": len(glide), "initials": glide,
                            "meaning": "y/w: fallback partly by design "
                                       "(glide ~ vowel onset), no "
                                       "distinct onset event"},
            "GAP_P": {"n": len(wired_unvalidated),
                      "initials": wired_unvalidated,
                      "validated": validated_phones,
                      "meaning": "event layer wired but phone outside "
                                 "P3-H1/H2 validated scope (s/t only)"},
            "GAP_T": {"n": len(low_t), "initials": low_t,
                      "bar": f"per-initial support < {LOW_SUPPORT_BAR} in "
                             "either split (descriptive)"},
        },
        "baseline_p7_2": {
            "acc_ini_group": p72.get("metrics", {}).get("acc_ini_group"),
            "acc_nucleus": p72.get("metrics", {}).get("acc_nucleus"),
            "acc_joint": p72.get("metrics", {}).get("acc_joint"),
            "per_group_recall": p72_recall,
            "init_sub_taxonomy": dict(sorted(
                ((k, v) for k, v in taxo.items()
                 if k.startswith("INIT_SUB_")), key=lambda x: -x[1])),
        },
        "gates": gates,
        "verdict": {
            "pass": passed == len(gates),
            "phase": "C-INV-0",
            "state": "PASS" if passed == len(gates) else "FAIL",
            "n_gates": f"{passed}/{len(gates)}",
            "next": "inventory feeds main-line item 2 second step: "
                    "independent consonant experiment design "
                    "(thresholds live there, not in this inventory)",
        },
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(EVID_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"[c-inv-0] {out['verdict']['state']} "
          f"{out['verdict']['n_gates']}  evidence={os.path.basename(EVID_OUT)}")
    print(f"  GAP-R hard {len(hard)}: {hard}")
    print(f"  GAP-R glide {len(glide)}: {glide}")
    print(f"  GAP-P wired-unvalidated {len(wired_unvalidated)}: "
          f"{wired_unvalidated}")
    print(f"  GAP-T low-support {len(low_t)}: {low_t}")
    for g in per_group:
        print(f"  {g['group']:10s} hold={g['holdout_n']:3d} "
              f"instr={g['p7_1_instrument_n']} recall={g['p7_2_recall_ini']}")


if __name__ == "__main__":
    main()
