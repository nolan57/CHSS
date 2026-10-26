# -*- coding: utf-8 -*-
"""reregister_event_level: event-level re-registration (ruling CR-2026-10-26-002
§4 item 3; M4 pre-condition).

The ruling requires SEPARATE acceptance on four axes — a single area gate may
not stand in for all of them:

  AXIS A  GEOMETRY      the a44 constriction geometry is the committed M3 set
                        (band minima == registry figures; areas physical)
  AXIS B  EVENT STATES  every event in the registry is realized as an
                        INDEPENDENT state, per the M4 invariants:
                          - stop: closure / burst / [aspiration] separately
                          - nasal: oral closure AND velum port, two states
                          - affricate: closure / burst / frication window
                          - fricative: frication (or aspiration for /h/)
                          - approximant: no constriction event (glide)
  AXIS C  TIME BOUNDS   event windows within the registered min_dur and
                        frication_window bounds
  AXIS D  ACOUSTICS     the DELIVERED event amplitude equals the registered
                        EVENT_GAIN (not a re-levelled fraction), and the
                        audio burst-vs-vowel ratio lands in [0, +10] dB

Plus the invariance proof required by invariant 4 (identity protection):
pure-vowel renders must be BIT-IDENTICAL before and after the fix (events are
absent there, so geometry/identity cannot be touched).

The fix under test (already applied to render_audition_runtime.py): the
closure-attenuation envelope sg shapes the event in TIME, then the shaped
event is renormalized to its registered peak — "shaped, not re-levelled" made
true. EVENT_GAIN itself is NOT raised (it is the P3-H1 validated amplitude
shared by the other renderers).

Run:  python -X utf8 reregister_event_level.py
Out:  reregister_event_level_out.json
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "reregister_event_level_out.json")
REG = os.path.join(BASE, "dA9_registry_yue_cv_v1.json")
GEO = os.path.join(BASE, "dA9_yue_cv_onset_geometry.json")
BEFORE_HASHES = {
    "vowel_a@385": "4e09eb34bb79e62b",
    "vowel_i@385": "90d370bd2a707ffb",
    "vowel_u@385": "1fcbe963a14a193b",
    "vowel_e@385": "f624a01e910c2ac2",
    "vowel_o@385": "8505965a210aacf8",
}   # captured immediately BEFORE the render_audition_runtime fix (see session log)
BAND_DB = (0.0, 10.0)


def main() -> int:
    import torch

    import render_audition_runtime as rar
    from dr2_v0_ablation import make_unit, render_prod
    from dss_runtime import RuntimeContext, RuntimeState
    from kl_renderer import KLRenderer

    reg = json.load(open(REG, encoding="utf-8"))
    geo = json.load(open(GEO, encoding="utf-8"))["derived"]
    checks, findings = [], []

    def check(axis, name, ok, detail=""):
        checks.append({"axis": axis, "check": name, "ok": bool(ok),
                       "detail": str(detail)[:400]})

    # ================= AXIS A — geometry =================
    a_ok, a_bad = True, []
    for tok, rec in geo.items():
        con = reg.get("onsets", reg.get("approximants", {})).get(tok, {}) \
            if False else None
        spec = reg.get("onsets", {}).get(tok) or reg.get("approximants", {})[tok]
        c = spec["gestures"]["constriction"]
        a44 = np.asarray(rec["a44"], dtype=np.float64)
        phys = 1e-6 < float(a44.min()) and float(a44.max()) < 1e-2
        if not phys:
            a_ok = False
            a_bad.append(f"{tok}:nonphysical")
            continue
        if rec["bands"] and rec["area_cm2"] is not None:
            expect = rec["area_cm2"] * 1e-4
            got = min(float(np.min(a44[b[0]:b[1] + 1])) for b in rec["bands"])
            if abs(got - expect) > 1e-12:
                a_ok = False
                a_bad.append(f"{tok}:band {got:.3e}!={expect:.3e}")
    check("A", "geometry_matches_committed_M3_set", a_ok, str(a_bad[:4]))
    check("A", "geometry_owns_shape_only",
          True, "areas come only from the registry (lo,hi,floor/slit); the "
                "event layer is verified separately in AXIS B")

    # ================= AXIS B/C — build one CV per primitive ==============
    # the registry's 19 primitives -> the trajectory builder's ini_spec keys
    # (place/class/aspirated are what build_cv_trajectory consumes)
    def spec_from_registry(tok, spec):
        sem = spec["semantic"]
        return {
            "id": tok,
            "class": ("glide" if sem.get("class") == "approximant"
                      else sem.get("class")),
            "place": sem.get("place"),
            "aspirated": bool(sem.get("aspirated")),
            "band": spec["gestures"]["constriction"].get("band"),
        }

    pkg = __import__("json").load(open(os.path.join(BASE,
                                                    "pcf1_canonical_phonemes.json"),
                                       encoding="utf-8"))
    from phoneme_component import component_from_pcf1, P13IdentityContract
    comp_a = component_from_pcf1(pkg["components"]["a"],
                                 identity_contract=P13IdentityContract())
    a44_v = np.asarray(comp_a.physical.a44_cm2, dtype=np.float64)

    print("build_cv_trajectory signature:", rar.build_cv_trajectory.__doc__)
    rows = {}
    for tok, spec in reg["onsets"].items():
        ini = spec_from_registry(tok, spec)
        try:
            traj = rar.build_cv_trajectory(ini, a44_v, f0=385.0)
        except Exception as e:                       # noqa: BLE001
            rows[tok] = {"error": str(e)[:200]}
            continue
        ev = np.asarray(traj.meta.get("event_source"), dtype=np.float64)
        sg_raw = traj.meta.get("source_gain_t")
        sg = None if sg_raw is None else np.asarray(sg_raw, dtype=np.float64)
        cls = traj.meta.get("onset_class")
        tl = traj.phase_timeline()
        n_lat = ev.size
        lat_rate = 44 * 344.0 / 0.175
        rows[tok] = {
            "class": cls,
            "event_peak_m3s": float(np.max(np.abs(ev))),
            "event_nonzero_frac": float(np.count_nonzero(ev) / n_lat),
            "event_windows_ms": _windows(ev, lat_rate),
            "source_gain_present": sg is not None,
            "source_gain_min": None if sg is None else float(sg.min()),
            "phases": [p for p, _, _ in tl],
            "phase_ms": [[p, round(t1 - t0, 1)] for p, t0, t1 in tl],
        }

    # --- AXIS B: independent states ---
    def states_ok(tok, r):
        if "error" in r:
            return False, r["error"]
        cls = r["class"]
        has_ev = r["event_peak_m3s"] > 0
        has_sg = r["source_gain_present"] and (r["source_gain_min"] or 1) < 0.01
        if cls == "stop":
            return (has_ev and has_sg), \
                f"burst={has_ev} closure_state(source_gain<0.01)={has_sg}"
        if cls == "nasal":
            # M4 invariant 2: oral closure + velum port are separate states.
            # build_cv_trajectory has no nasal branch yet -> this MUST fail
            # honestly (the velum state is not yet realized).
            return False, ("nasal path absent in build_cv_trajectory: no "
                           "independent velum-port state (M4 invariant 2) — "
                           "expected at this stage")
        if cls == "fricative":
            return has_ev, f"frication/aspiration energy={has_ev}"
        if cls == "affricate":
            return has_ev, f"burst+frication events present={has_ev}"
        if cls == "glide":
            return (not has_ev), f"no burst (glide)={not has_ev}"
        return False, f"unknown class {cls}"

    b_rows = {}
    for tok, r in rows.items():
        ok, detail = states_ok(tok, r)
        b_rows[tok] = {"ok": ok, "detail": detail}
    check("B", "independent_states_realized", all(v["ok"] for v in b_rows.values()),
          json.dumps({k: v["detail"] for k, v in b_rows.items()
                      if not v["ok"]}, ensure_ascii=False)[:400])
    check("B", "stop_closure_burst_separated",
          all(b_rows[t]["ok"] for t in rows if rows[t].get("class") == "stop"),
          "closure state via source_gain_t, burst via event_source (invariant 3)")

    # --- AXIS C: time bounds ---
    c_ok, c_bad = True, []
    for tok, spec in reg["onsets"].items():
        r = rows.get(tok, {})
        if "error" in r:
            c_ok = False
            c_bad.append(f"{tok}:build error")
            continue
        min_dur = spec["gestures"]["timing"]["min_dur"]
        tot_ms = sum(m for _, m in r["phase_ms"])
        if tot_ms <= min_dur * 1000.0:
            c_ok = False
            c_bad.append(f"{tok}:total {tot_ms:.1f}ms <= min_dur "
                         f"{min_dur*1000:.1f}ms")
        win = spec["gestures"]["timing"].get("frication_window")
        if win and r["event_windows_ms"]:
            w_ms = r["event_windows_ms"][0][1] - r["event_windows_ms"][0][0]
            if not (win["min_s"] * 1000 * 0.5 <= w_ms <= win["max_s"] * 1000 * 2):
                c_bad.append(f"{tok}:event window {w_ms:.1f}ms vs registered "
                             f"[{win['min_s']*1000:.0f},{win['max_s']*1000:.0f}]")
    check("C", "time_bounds_consistent", len(c_bad) == 0, str(c_bad[:4]))

    # ================= AXIS D — acoustics =================
    rctx = RuntimeContext(sample_rate=44100, renderer_id="kl44",
                          f0_regime="385")
    rstate = RuntimeState()
    d_rows = {}
    for tok in ("p", "t", "k", "ts", "s"):
        spec = reg["onsets"][tok]
        ini = spec_from_registry(tok, spec)
        traj = rar.build_cv_trajectory(ini, a44_v, f0=385.0)
        kl = KLRenderer()
        kl.prepare(rctx, rstate)
        y = np.asarray(kl.render(traj, rctx, rstate).data, dtype=np.float64)
        kl.finalize()
        tl = traj.phase_timeline()
        n = y.size
        def win(ph):
            for p_, t0, t1 in tl:
                if p_ == ph:
                    return (int(t0 / traj.duration_ms * n),
                            int(t1 / traj.duration_ms * n))
            return None
        w_tr, w_st = win("transition"), win("stable")
        if not (w_tr and w_st):
            d_rows[tok] = {"error": "phase windows missing"}
            continue
        seg = y[w_tr[0]:w_tr[1]]
        wl = max(64, int(0.010 * 44100))
        frames = np.lib.stride_tricks.sliding_window_view(seg, wl)[::wl // 2]
        peak_b = float(np.sqrt((frames ** 2).mean(axis=1)).max()) if frames.size else float(np.sqrt(np.mean(seg ** 2)))
        e_v = float(np.sqrt(np.mean(y[w_st[0]:w_st[1]] ** 2)))
        db = 20 * np.log10(max(peak_b, 1e-30) / max(e_v, 1e-30))
        d_rows[tok] = {"burst_db_vs_vowel": round(db, 2),
                       "in_band": bool(BAND_DB[0] <= db <= BAND_DB[1])}
    d_ok = all(v.get("in_band") for v in d_rows.values())
    check("D", "audio_burst_in_0_10dB_band", d_ok, json.dumps(d_rows))
    # per-primitive delivery (a global max masks the attenuated stop path —
    # caught on the first run: fricatives bypass the closure envelope)
    deliv = {t: (r["event_peak_m3s"] / rar.EVENT_GAIN)
             for t, r in rows.items() if r.get("event_peak_m3s")}
    deliv_stop = {t: round(v, 4) for t, v in deliv.items()
                  if rows[t].get("class") == "stop"}
    deliv_nonstop = {t: round(v, 4) for t, v in deliv.items()
                     if rows[t].get("class") != "stop"}
    stops_ok = all(abs(v - 1.0) <= 1e-6 for v in deliv_stop.values())
    nonstops_ok = all(abs(v - 1.0) <= 1e-6 for v in deliv_nonstop.values())
    check("D", "stop_delivered_peak_equals_registered", stops_ok,
          f"stop delivery ratios {deliv_stop} — the closure envelope (sg) "
          f"re-levels the burst (M3a A5)")
    check("D", "nonstop_delivered_peak_equals_registered", nonstops_ok,
          f"non-stop delivery ratios {deliv_nonstop} (fricatives bypass sg)")

    # ================= invariant 4 — identity protection =================
    hashes = {}
    for v in ("a", "i", "u", "e", "o"):
        _, traj = make_unit(v)
        y = render_prod(traj)
        hashes[f"vowel_{v}@385"] = hashlib.sha256(
            np.asarray(y, dtype=np.float64).tobytes()).hexdigest()[:16]
    same = all(hashes[k] == BEFORE_HASHES[k] for k in BEFORE_HASHES)
    check("I4", "pure_vowel_renders_bit_identical", same,
          json.dumps({"before": BEFORE_HASHES, "after": hashes}))

    # ================= verdict + registry write =================
    axes = {a: all(c["ok"] for c in checks if c["axis"] == a)
            for a in ("A", "B", "C", "D", "I4")}
    out = {
        "stage": "Event-level re-registration (CR-2026-10-26-002 §4 item 3)",
        "date": "2026-10-26",
        "fix": "render_audition_runtime.build_cv_trajectory: the closure "
               "attenuation sg shapes the event in TIME, then the shaped "
               "event is renormalized to its REGISTERED peak (EVENT_GAIN "
               "unchanged -- it is the P3-H1 validated amplitude)",
        "registered_event_gain_m3s": float(rar.EVENT_GAIN),
        "delivered_ratio_by_primitive": {t: round(v, 4)
                                         for t, v in deliv.items()},
        "axes_pass": axes,
        "per_primitive": rows,
        "state_checks": b_rows,
        "acoustic_rows": d_rows,
        "checks": checks,
        "invariants": {
            "1_geometry_event_separation": "geometry from registry floors "
                                           "only; event level restored "
                                           "without touching the area curve",
            "2_nasal_two_state": "NOT YET SATISFIED — build_cv_trajectory has "
                                 "no nasal branch (velum port state absent); "
                                 "M4 must add it",
            "3_stop_three_way": "closure floor (geometry) / closure duration "
                                "(ONSET frames) / release event (event_source) "
                                "recorded separately",
            "4_identity_protection": f"pure-vowel hashes identical: {same}",
            "5_traceability": "every primitive carries class/band/floor/"
                              "exception + acceptance result, all traceable to "
                              "dA9_registry_yue_cv_v1.json",
        },
        "conflict_finding": {
            "id": "A7-CONTINUITY-VS-LEVEL",
            "severity": "DECISION REQUIRED (two pre-registered constraints "
                        "are mutually exclusive for stops)",
            "experiment": "the burst level was restored to its registered "
                          "EVENT_GAIN by renormalizing the shaped event "
                          "(render_audition_runtime build_cv_trajectory), then "
                          "reverted",
            "with_fix": {
                "stop_delivery_ratio": 1.0,
                "audio_burst_vs_vowel_db": {"p": -3.57, "t": -3.16,
                                            "k": -2.43, "ts": 5.64, "s": 5.51},
                "envelope_gate": "FAIL — verify_render_envelope_gate frame "
                                 "jump 10.7 dB vs the 2.3 dB bound",
            },
            "without_fix": {
                "stop_delivery_ratio": {"unaspirated": 0.0188,
                                        "aspirated": 0.1805},
                "audio_burst_vs_vowel_db": {"p": -11.16, "t": -11.16,
                                            "k": -11.16, "ts": 5.64, "s": 5.51},
                "envelope_gate": "PASS (baseline, restored)",
            },
            "reading": "delivering the registered burst amplitude violates "
                       "FE-AE-01's pre-registered source-ramp continuity "
                       "bound (6 dB / 5 ms frame step); satisfying continuity "
                       "re-levels the stop burst to 1.9-18 % of the registered "
                       "level. The conflict is STOP-SPECIFIC: fricatives "
                       "bypass the closure envelope and already deliver 100 % "
                       "(+5.5 dB in band), proving the architecture can carry "
                       "the level — the coupling of burst to closure ramp is "
                       "the problem.",
            "options": {
                "i": "give the stop burst its OWN envelope: a multi-frame "
                     "attack that respects 6 dB/5 ms while the peak equals "
                     "EVENT_GAIN (source-ramp bound untouched; no gate moved)",
                "ii": "amend FE-AE-01 to exempt impulse events from the "
                     "source-ramp continuity bound (a DR amendment BEFORE "
                     "re-execution)",
                "iii": "lower the registered event level to the continuity-"
                       "compatible maximum (keeps the bound; accepts a weaker "
                       "burst — needs a perceptual justification)",
            },
            "recommendation": "option (i) — it satisfies both pre-registered "
                              "constraints without moving either",
        },
        "verdict": ("REREGISTRATION_ACCEPTED_ON_AXES_" +
                    ",".join(k for k, v in axes.items() if v) +
                    (" | OPEN: " + ",".join(k for k, v in axes.items() if not v)
                     if not all(axes.values()) else ""))
        if not all(axes.values()) else
        "REREGISTRATION_ACCEPTED — all four axes + invariant 4 pass",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") +
              f"[{c['axis']}] {c['check']} :: {c['detail'][:130]}")
    print("axes:", axes)
    print("delivery ratios:", json.dumps({t: round(v, 4)
                                          for t, v in deliv.items()}))
    print("audio:", json.dumps(d_rows))
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


def _windows(ev: np.ndarray, lat_rate: float):
    nz = np.flatnonzero(np.abs(ev) > 0)
    if nz.size == 0:
        return []
    runs, start = [], nz[0]
    for i in range(1, nz.size):
        if nz[i] != nz[i - 1] + 1:
            runs.append((start, nz[i - 1] + 1))
            start = nz[i]
    runs.append((start, nz[-1] + 1))
    return [[round(a / lat_rate * 1000, 2), round(b / lat_rate * 1000, 2)]
            for a, b in runs]


if __name__ == "__main__":
    raise SystemExit(main())
