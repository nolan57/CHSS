# -*- coding: utf-8 -*-
"""verify_yue_l3_female_carriers: gate for the adopted female L3 vowel
carriers (D-YUE-03) and for the sentence path that plays them.

DECISION_LOG 2026-12-12 (d) (f); DR docs/design/
DSS_Word_Syllable_Instrument_DR_2026-12-10.md section 8i.

Fail-closed gates:
  G1  artifact exists, schema, decision, DR ref, sex, identity length,
      five vowels adopted
  G2  carrier formula per vowel: 19 nodes, 44 segments,
      a44_cm2 == clip(GeometryAdapter.B @ a19_cm2, 5e-6, 2e-3)
      (D6/D7 geometry contract; verify_g1c Amendment-1)
  G3  anchors are the registry's female PolyU anchors (independent read of
      data_pipeline/yue_identity_registry.json); registry sha unchanged
  G4  listened before canonical: the female audition evidence records
      ACCEPT / matched on these ladder rows, and its sha is the one the
      carrier was built from
  G5  source chain: ladder + representability shas match the live files;
      a19 equals the representability proposal
  G6  runtime adoption semantics: the sentence path returns exactly these
      carriers for a/e/i/o/u and the zh profile for every other final; its
      meta channels are built on the lattice of the identity length, which
      is the lattice the renderer runs at that length
  G7  the golden render names this voice (carrier sha, length, decision)
  G8  legacy lattices unchanged: the 0.175 m / 0.16 m meta channels hash to
      the values measured on the pre-adoption module (commit 3bca335), and
      a44_of still equals the frozen canonical package
  G9  determinism: a rebuild from the source evidence serializes to the
      committed text

All files live next to this script (paths resolved from this file's own
directory). Run:  python -X utf8 verify_yue_l3_female_carriers.py
Out:  verify_yue_l3_female_carriers_out.json
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

ARTIFACT = BASE / "pcf1_yue_l3_female.json"
OUT = BASE / "verify_yue_l3_female_carriers_out.json"
LADDER = BASE / "analyze_vowel_prior_retarget_female_out.json"
REPRESENTABILITY = BASE / "analyze_l3_a19_representability_female_out.json"
AUDITION = BASE / "audition_vowel_prior_female_out.json"
CANONICAL = BASE / "pcf1_canonical_phonemes.json"
GOLDEN = BASE / "golden" / "render_baseline.json"
YUE_REG = BASE / "data_pipeline" / "yue_identity_registry.json"
B_NPY = BASE / "data_pipeline" / "bspline_44x19.npy"
YUE_REG_SHA16_FREEZE = "e787dd9ef39bb074"

DR = "docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md"
DECISION = "D-YUE-03"
SCHEMA = "pcf1-yue-l3-female/1.0"
VOWELS = ("a", "e", "i", "o", "u")
REGISTRY_KEY = {"a": "aa"}         # PolyU entry id for /a/, as in the ladder
TRACT_LEN_M = 0.145
A44_CLIP = (5.0e-6, 2.0e-3)
RUNTIME_FLOOR = 0.3e-4
A44_VS_PROPOSAL_MAX_REL = 1e-7

# Meta-channel hashes of fixed legacy timelines (see _legacy_timeline),
# measured on render_sentence_runtime.py at commit 3bca335 (2026-12-12,
# before the adoption). The adoption moves only the canonical sentence
# path; the 0.175 m research lattice and the song path's 0.16 m variant
# must not move.
LEGACY_REF_COMMIT = "3bca335"
LEGACY_REF = {
    "parametric_default": "3a831e070f847b8c",
    "yueding_variant_016": "935644890e0fee55",
    "template_default": "bc64631652a53824",
    "template_variant_016": "0963ee90bcc4f54d",
}


def _sha16_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _load(path: Path):
    """Parsed JSON, or None when the file is missing or unparseable."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _r1(x):
    return None if x is None or x != x else round(float(x), 1)


# ---------------------------------------------------------------- legacy refs
def _legacy_timeline(R, Phase):
    """Parametric-path timeline: aspirated stop, nasal onset + murmur, h,
    unaspirated stop, coda nasal (geometry values do not enter the meta)."""
    import numpy as np
    g = np.full(44, 1e-4)
    tl = R._Timeline(340.0, "LEGACY")
    tl.specs = [{"onset": "t", "final": "a"}, {"onset": "m", "final": "ei"},
                {"onset": "h", "final": "ou"}, {"onset": "b", "final": "a"}]
    clo0 = tl.frames_ms()
    tl.add(g, Phase.ONSET, 40.0, 0.15, 340.0, 0.0)
    rel = tl.frames_ms()
    tl.stop_segments.append((clo0, rel, True))
    tl.burst_events.append((rel, "alveolar", True, R._node_of("alveolar")))
    for _ in range(8):
        tl.add(g, Phase.TRANSITION, 5.0, 0.5, 340.0, 0.0)
    tl.add(g, Phase.STABLE, 180.0, 0.85, 330.0, 0.0)
    tl.nasal_segments.append((tl.frames_ms(), tl.frames_ms() + 45.0))
    tl.add(g, Phase.ONSET, 45.0, 0.3, 340.0, R.NASAL_PORT_OPEN)
    for _ in range(8):
        tl.add(g, Phase.TRANSITION, 5.0, 0.6, 340.0, 0.5 * R.NASAL_PORT_OPEN)
    tl.add(g, Phase.STABLE, 180.0, 0.85, 300.0, 0.0)
    h0 = tl.frames_ms()
    tl.add(0.9 * g, Phase.TRANSITION, 40.0, 0.4, 340.0, 0.0)
    tl.noise_events.append(
        (h0, tl.frames_ms(), "laryngeal", R._node_of("velar")))
    tl.add(g, Phase.STABLE, 180.0, 0.85, 340.0, 0.0)
    clo0 = tl.frames_ms()
    tl.add(g, Phase.ONSET, 40.0, 0.15, 340.0, 0.0)
    rel = tl.frames_ms()
    tl.stop_segments.append((clo0, rel, False))
    tl.burst_events.append((rel, "labial", False, R._node_of("labial")))
    for _ in range(8):
        tl.add(g, Phase.TRANSITION, 5.0, 0.5, 340.0, 0.0)
    tl.add(g, Phase.STABLE, 180.0, 0.85, 330.0, 0.0)
    for i in range(12):
        tl.add(g, Phase.TRANSITION, 5.0, 0.6, 330.0,
               R.NASAL_PORT_OPEN * min(1.0, (i + 1) / 12 * 1.8))
    tl.add(g, Phase.ONSET, 70.0, 0.3, 330.0, R.NASAL_PORT_OPEN)
    tl.tone_spans.append((0, tl.n_frames, 1.0, 0.98))
    return tl


def _legacy_hashes():
    import numpy as np
    import render_sentence_runtime as R
    from phoneme_executable import Phase

    def template_tl():
        tl = _legacy_timeline(R, Phase)
        n = tl.n_frames
        env = (0.3 + 0.6 * np.abs(np.sin(np.arange(n) * 0.21))).tolist()
        tl.transfer_gains = [(400.0, 600.0, -3.0), (600.0, 900.0, -9.0)]
        tl.coda_segments = [(tl.frames_ms() - 100.0, tl.frames_ms() - 30.0)]
        tl.nasal_segments.append((200.0, 245.0))
        return tl, env

    def run(tl, **kw):
        meta = dict(R._finalize_timeline(tl, **kw).meta)
        return hashlib.sha256(
            json.dumps(meta, sort_keys=True).encode()).hexdigest()[:16]

    out = {}
    out["parametric_default"] = run(_legacy_timeline(R, Phase))
    out["yueding_variant_016"] = run(
        _legacy_timeline(R, Phase), lat_rate=44 * 344.0 / 0.16)
    tl, env = template_tl()
    out["template_default"] = run(tl, envelope_base=env,
                                  extra_meta={"item": "legacy-ref"})
    tl, env = template_tl()
    out["template_variant_016"] = run(
        tl, envelope_base=env, extra_meta={"item": "legacy-ref"},
        lat_rate=44 * 344.0 / 0.16)
    return out


def main() -> int:
    t0 = time.time()
    checks = {}

    def gate(name, ok, detail):
        checks[name] = {"ok": bool(ok), "computed": True, "detail": detail}
        return bool(ok)

    art = _load(ARTIFACT)
    gate("G1_artifact_loadable", art is not None, str(ARTIFACT))
    if art is None:
        return _exit(_finalize(t0, checks, "FAIL"))

    import numpy as np

    comps = art.get("components", {})
    # ---- G1 schema -------------------------------------------------------
    g1 = (art.get("schema") == SCHEMA and art.get("decision") == DECISION
          and art.get("dr") == DR and art.get("sex") == "female"
          and float(art.get("identity_tract_len_m", 0.0)) == TRACT_LEN_M
          and art.get("coverage", {}).get("adopted") == list(VOWELS)
          and sorted(comps) == sorted(VOWELS))
    gate("G1_schema_complete", g1,
         {"schema": art.get("schema"), "decision": art.get("decision"),
          "dr_match": art.get("dr") == DR,
          "identity_tract_len_m": art.get("identity_tract_len_m"),
          "adopted": sorted(comps)})

    # ---- G2 carrier formula ----------------------------------------------
    from dss_kan.model import GeometryAdapter
    B = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)
    B_npy = np.load(B_NPY).astype(np.float64)
    g2_rows, g2_ok = {}, bool(
        B.shape == (44, 19) and np.array_equal(B, B_npy))
    for v in VOWELS:
        c = comps.get(v, {})
        a19 = np.asarray(c.get("a19_cm2", []), dtype=np.float64)
        a44 = np.asarray(c.get("a44_cm2", []), dtype=np.float64)
        row = {"n_a19": int(a19.size), "n_a44": int(a44.size)}
        ok = a19.size == 19 and a44.size == 44
        if ok:
            rec = np.clip(B @ a19, A44_CLIP[0], A44_CLIP[1])
            dev = float(np.max(np.abs(rec - a44) / a44))
            row.update({"max_rel_dev": dev, "a19_min_m2": float(a19.min()),
                        "a19_max_m2": float(a19.max())})
            ok = (dev <= 1e-8 and float(a19.min()) > 0.0
                  and float(a44.min()) >= A44_CLIP[0]
                  and float(a44.max()) <= A44_CLIP[1])
        row["ok"] = bool(ok)
        g2_ok &= ok
        g2_rows[v] = row
    gate("G2_carrier_formula", g2_ok,
         {"formula": "a44_cm2 == clip(GeometryAdapter.B @ a19_cm2, 5e-6, 2e-3)",
          "B_equals_bspline_npy": bool(np.array_equal(B, B_npy)),
          "per_vowel": g2_rows})

    # ---- G3 anchors from the registry ------------------------------------
    import yue_identity as Y
    reg_sha = _sha16_file(YUE_REG)
    entries = Y.load_registry()["entries"]
    g3_rows, g3_ok = {}, reg_sha == YUE_REG_SHA16_FREEZE
    for v in VOWELS:
        key = f"yue.vowel.{REGISTRY_KEY.get(v, v)}"
        spk = entries[key]["speakers"]["female"]
        anchors = [_r1(spk["f1"]), _r1(spk["f2"]), _r1(spk["f3"])]
        got = [None if x is None else round(float(x), 1)
               for x in comps.get(v, {}).get("target_hz", [])]
        row = {"registry_key": key, "registry_female_hz": anchors,
               "carrier_target_hz": got, "match": anchors == got,
               "key_named_by_carrier":
                   comps.get(v, {}).get("authority_registry_key") == key}
        g3_ok &= row["match"] and row["key_named_by_carrier"]
        g3_rows[v] = row
    gate("G3_anchors_from_registry", g3_ok,
         {"registry_sha16": reg_sha, "freeze": YUE_REG_SHA16_FREEZE,
          "per_vowel": g3_rows})

    # ---- G4 listened before canonical ------------------------------------
    aud = _load(AUDITION) or {}
    vd = aud.get("owner_verdict") or {}
    aud_rows = {r["vowel"]: r for r in aud.get("rows", [])}
    g4_rows = {}
    for v in VOWELS:
        r = aud_rows.get(v, {})
        c = comps.get(v, {})
        fhz = r.get("formants_hz") or {}
        g4_rows[v] = {
            "heard_fit_stop": r.get("prior_fit_stop"),
            "heard_formants_hz": fhz.get("prior"),
            "heard_target_hz": fhz.get("target"),
            "match": (r.get("prior_fit_stop") == c.get("fit_stop")
                      and fhz.get("prior") == c.get("achieved_hz")
                      and fhz.get("target") == c.get("target_hz")),
        }
    aud_sha = _sha16_file(AUDITION) if AUDITION.exists() else None
    g4_ok = bool(
        vd.get("decision") == "ACCEPT" and vd.get("level") == "matched"
        and vd.get("date") and vd.get("answer") and vd.get("answer_original")
        and float(aud.get("tract_len_m", 0.0)) == TRACT_LEN_M
        and [int(x) for x in (aud.get("design", {}).get("f0_hz") or [])]
        == [300]
        and art.get("listening", {}).get("owner_verdict") == vd
        and art.get("sources", {}).get("audition", {}).get("sha16") == aud_sha
        and all(x["match"] for x in g4_rows.values()))
    gate("G4_listened_before_canonical", g4_ok,
         {"audition": AUDITION.name, "audition_sha16_live": aud_sha,
          "audition_sha16_in_carrier":
              art.get("sources", {}).get("audition", {}).get("sha16"),
          "verdict": {k: vd.get(k) for k in
                      ("date", "decision", "level", "answer", "answer_original",
                       "inverted_signal_gates")},
          "per_vowel": g4_rows})

    # ---- G5 source chain ---------------------------------------------------
    src = art.get("sources", {})
    live = {
        "ladder": _sha16_file(LADDER) if LADDER.exists() else None,
        "representability": (_sha16_file(REPRESENTABILITY)
                             if REPRESENTABILITY.exists() else None),
    }
    repr_ = _load(REPRESENTABILITY) or {}
    ladder = _load(LADDER) or {}
    g5_rows = {}
    for v in VOWELS:
        prop = (repr_.get("proposal_a19_m2") or {}).get(v)
        lad = next((r for r in ladder.get("rows", [])
                    if r["vowel"] == v and r["level"] == 3), None)
        c = comps.get(v, {})
        a19_eq = bool(prop and [float(x) for x in c.get("a19_cm2", [])]
                      == [float(x) for x in prop["a19_m2"]])
        a44_dev = (max(abs(float(x) - float(y)) / float(y)
                       for x, y in zip(c.get("a44_cm2", []),
                                       prop["a44_m2"])) if prop else None)
        lad_eq = bool(lad and all(c.get(k) == lad.get(k) for k in (
            "target_hz", "achieved_hz", "delta_vs_target_hz",
            "max_abs_delta_hz", "fit_stop", "iters")))
        g5_rows[v] = {"a19_equals_proposal": a19_eq,
                      "a44_max_rel_vs_proposal": a44_dev,
                      "ladder_fields_equal": lad_eq,
                      "ok": bool(a19_eq and lad_eq and a44_dev is not None
                                 and a44_dev <= A44_VS_PROPOSAL_MAX_REL)}
    g5_ok = bool(
        all(live.values())
        and src.get("ladder", {}).get("sha16") == live["ladder"]
        and src.get("representability", {}).get("sha16")
        == live["representability"]
        and repr_.get("level") == 3
        and all(x["ok"] for x in g5_rows.values()))
    gate("G5_source_chain", g5_ok, {"live_sha16": live, "per_vowel": g5_rows})

    # ---- G6 runtime adoption semantics ------------------------------------
    import render_sentence_runtime as R
    from kl_renderer import KLRenderer, DEFAULT_PARAMS
    from dss_runtime import RuntimeContext, RuntimeState
    g6 = {"canonical_tract_len_m": R.CANONICAL_TRACT_LEN,
          "per_vowel": {}, "fallback": {}}
    g6_ok = float(R.CANONICAL_TRACT_LEN) == TRACT_LEN_M
    R._a44_cache.clear()
    for v in VOWELS:
        got = np.asarray(R.canonical_a44_of(v), dtype=np.float64)
        exp = np.clip(np.asarray(comps[v]["a44_cm2"], dtype=np.float64),
                      RUNTIME_FLOOR, None)
        g6["per_vowel"][v] = bool(got.shape == (44,) and np.array_equal(got, exp))
        g6_ok &= g6["per_vowel"][v]
    for k in art.get("coverage", {}).get("canonical_fallback", []):
        R._a44_cache.pop(k, None)
        g6["fallback"][k] = bool(np.array_equal(
            np.asarray(R.canonical_a44_of(k), dtype=np.float64),
            np.asarray(R.a44_of(k), dtype=np.float64)))
        g6_ok &= g6["fallback"][k]
    R._a44_cache.clear()
    traj = R.build_sentence(
        [{"onset": "t", "aspirated": True, "final": "a", "tone": 1},
         {"onset": None, "final": "ei", "tone": 5},
         {"onset": "h", "final": "ou", "tone": 2}],
        base_f0=340.0, sentence_id="D-YUE-03")
    lat = 44 * 344.0 / R.CANONICAL_TRACT_LEN
    n_expected = int(round(traj.duration_ms / 1000.0 * lat))
    sizes = {k: len(traj.meta[k]) for k in
             ("event_node_t", "event_source", "source_gain_t")
             if k in traj.meta}
    r = KLRenderer(params={**DEFAULT_PARAMS, "tract_len": R.CANONICAL_TRACT_LEN})
    r.prepare(RuntimeContext(sample_rate=44100, renderer_id="kl44"),
              RuntimeState())
    wg_rate = float(r._wg.sample_rate)
    coupled = bool(
        "event_node_t" in sizes and "source_gain_t" in sizes
        and all(sizes[k] == n_expected for k in
                ("event_node_t", "event_source", "source_gain_t"))
        and abs(wg_rate - lat) < 1e-6)
    research_rate_ok = bool(abs(R.LAT_RATE - 44 * 344.0 / 0.175) < 1e-6)
    g6.update({"lattice_hz_meta": lat,
               "lattice_hz_renderer_at_identity_len": wg_rate,
               "meta_channel_sizes": sizes, "expected_size": n_expected,
               "lattice_coupled": coupled,
               "research_lattice_hz_unchanged": research_rate_ok,
               "renderer_default_tract_len":
                   float(DEFAULT_PARAMS["tract_len"])})
    g6_ok &= coupled and research_rate_ok
    gate("G6_runtime_adoption_semantics", g6_ok, g6)

    # ---- G7 golden names this voice ---------------------------------------
    golden = _load(GOLDEN) or {}
    cv = golden.get("canonical_voice") or {}
    live_carrier = _sha16_file(ARTIFACT)
    g7_ok = bool(
        cv.get("decision") == DECISION
        and float(cv.get("tract_len_m", 0.0)) == TRACT_LEN_M
        and cv.get("carrier") == ARTIFACT.name
        and cv.get("carrier_sha16") == live_carrier)
    gate("G7_golden_names_the_voice", g7_ok,
         {"golden": GOLDEN.name, "golden_canonical_voice": cv,
          "carrier_sha16_live": live_carrier,
          "golden_sha256_float32": golden.get("sha256_float32")})

    # ---- G8 legacy lattices unchanged --------------------------------------
    live_hash = _legacy_hashes()
    import render_sentence_runtime as R
    from phoneme_component import component_from_pcf1, P13IdentityContract
    R._a44_cache.clear()
    pkg = _load(CANONICAL) or {}
    a44_ok = all(
        np.array_equal(
            np.asarray(R.a44_of(k), dtype=np.float64),
            np.clip(np.asarray(component_from_pcf1(
                c, identity_contract=P13IdentityContract()).physical.a44_cm2,
                dtype=np.float64), RUNTIME_FLOOR, None))
        for k, c in pkg.get("components", {}).items())
    g8_ok = bool(live_hash == LEGACY_REF and a44_ok)
    gate("G8_legacy_lattices_unchanged", g8_ok,
         {"reference_commit": LEGACY_REF_COMMIT, "live": live_hash,
          "reference": LEGACY_REF,
          "a44_of_equals_canonical_package": bool(a44_ok),
          "canonical_package_sha16": _sha16_file(CANONICAL)})

    # ---- G9 determinism -----------------------------------------------------
    import adopt_l3_female_carriers as A
    try:
        rebuilt = A.render(A.build_payload())
        committed = ARTIFACT.read_text(encoding="utf-8")
        det_ok = rebuilt == committed
        det_detail = {"identical": det_ok, "chars": [len(committed),
                                                     len(rebuilt)],
                      "note": "the carrier carries no wall-clock field; the "
                              "rebuild is in-process from the source evidence"}
    except Exception as exc:  # fail-closed
        det_ok = False
        det_detail = {"error": f"{type(exc).__name__}: {exc}"}
    gate("G9_determinism_rebuild_identical", det_ok, det_detail)

    return _exit(_finalize(
        t0, checks, "PASS" if all(c["ok"] for c in checks.values()) else "FAIL"))


def _finalize(t0, checks, verdict):
    report = {
        "phase": "Yue L3 female carrier gate (D-YUE-03): the adopted "
                 "carriers, their listening evidence, and the sentence path "
                 "that plays them",
        "dr": DR,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifact": ARTIFACT.name,
        "checks": checks,
        "n_checks": len(checks),
        "n_pass": sum(1 for c in checks.values() if c["ok"]),
        "verdict": verdict,
        "scope_note": "post-adoption (DECISION_LOG 2026-12-12 (f)): the "
                      "canonical sentence path plays the female L3 carriers "
                      "at 0.145 m; a/e/i/o/u are adopted, every other final "
                      "keeps its zh profile at the identity length "
                      "(registered gap: not heard at 0.145 m); pcf1_yue.json, "
                      "pcf1_canonical_phonemes.json, a44_of and the KL "
                      "renderer default are read-only here",
        "runtime_s": round(time.time() - t0, 1),
    }
    Path(OUT).write_text(json.dumps(report, indent=1, ensure_ascii=False),
                   encoding="utf-8", newline="\n")
    return report


def _exit(report):
    print(f"verify_yue_l3_female_carriers: {report['verdict']} "
          f"({report['n_pass']}/{report['n_checks']} checks) "
          f"[{report['runtime_s']}s]")
    for name, c in report["checks"].items():
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {name}")
    print("->", OUT.name)
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
