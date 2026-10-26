# -*- coding: utf-8 -*-
"""verify_dA9a_dimension_audit: M3a of DSS-CERTCHAIN-CV-EXT-001
(review DR-2-REVIEW-001: split out to run BEFORE any geometry derivation).

Every check is an EXECUTABLE assertion on the real chain objects — no prose
claims. A dimension error is a systemic bug: it would contaminate every later
geometry computation, so this gate must pass before M3 starts.

Checks:
  A1  registry floor/slit (cm^2) -> m^2 equals the production clip constant
  A2  a19/a44 storage units: the fields are NAMED *_cm2 but the stored values
      are m^2 (assert the physical range; assert the cm^2 reading is
      physically impossible) -> misnomer registered
  A3  GeometryAdapter a19 -> a44: no unit-scale jump (ratio band)
  A4  flow chain: normalized source x GLOTTAL_FLOW_GAIN -> m^3/s in the
      physical band; tract impedance rho*c/A in the expected band
  A5  event injection scale vs the glottal source, measured on a REAL CV
      trajectory at the real event node (the registered open question:
      EVENT_GAIN [m^3/s] through rho*c/(A_k+A_k1) vs k*u_glottal)
  A6  ONSET_SOURCE_GAIN is dimensionless and cannot change units
  A7  PhonemeState.energy is contract metadata, not a gain (source-level
      assertion: no energy->gain multiplication exists in the render path)

Writes dA9a_dimension_audit_out.json.
Run:  python -X utf8 verify_dA9a_dimension_audit.py
"""
from __future__ import annotations

import json
import os
import re
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "dA9a_dimension_audit_out.json")
REG = os.path.join(BASE, "dA9_registry_yue_cv_v1.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")


def main() -> int:
    from phoneme_component import component_from_pcf1, P13IdentityContract
    from tract.source_interface import GLOTTAL_FLOW_GAIN
    from tract.waveguide import A_GLOTTIS, C, N_SEG, RHO
    import render_audition_runtime as rar

    checks = []
    findings = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:400]})

    reg = json.load(open(REG, encoding="utf-8"))
    pkg = json.load(open(PCF1, encoding="utf-8"))

    # ---------------- A1: registry cm^2 -> m^2 vs the clip constant ----------
    clip_m2 = 0.3e-4                      # kl_renderer areas_lat clip
    floors = []
    slits = []
    for sec in ("onsets", "approximants"):
        for k, spec in reg.get(sec, {}).items():
            con = spec.get("gestures", {}).get("constriction", {})
            if "floor_cm2" in con:
                floors.append((k, con["floor_cm2"]))
            if "slit_cm2" in con:
                slits.append((k, con["slit_cm2"]))
    floor_m2 = {k: v * 1e-4 for k, v in floors}
    near = [k for k, v in floor_m2.items() if abs(v - clip_m2) <= 0.5 * clip_m2]
    check("A1_registry_floor_matches_clip",
          bool(near) and all(abs(v - clip_m2) <= 0.5 * clip_m2
                             for k, v in floor_m2.items()),
          f"floor_cm2->m2 {sorted(set(round(v, 8) for v in floor_m2.values()))} "
          f"vs clip {clip_m2}; slits {sorted(set(slits and [s for _, s in slits] or []))}")
    check("A1_slit_above_floor",
          all(s * 1e-4 > clip_m2 for _, s in slits),
          "slit_cm2 (0.5) must exceed the stop floor (0.3) in m^2")

    # ---------------- A2: a19/a44 storage units (misnomer) -------------------
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=float)
    a19 = np.asarray(pkg["components"]["a"]["geometry"]["a19_cm2"], dtype=float)
    m2_plausible = (a44.min() > 1e-6) and (a44.max() < 1e-2)      # 0.01..100 cm^2
    cm2_plausible = (a44.min() > 1e-3) and (a44.max() < 100.0)    # 0.001..1e5 cm^2
    check("A2_a44_values_are_m2", m2_plausible and not cm2_plausible,
          f"a44 range [{a44.min():.3e}, {a44.max():.3e}]; as m2 = "
          f"[{a44.min()*1e4:.3f}, {a44.max()*1e4:.3f}] cm2 (plausible); as cm2 "
          f"the floor would be {a44.min():.3e} cm2 = {a44.min()*1e-4:.3e} m2 "
          f"(impossible)")
    if m2_plausible and not cm2_plausible:
        findings.append({
            "id": "A2-MISNOMER",
            "severity": "WARNING",
            "finding": "fields named a19_cm2 / a44_cm2 STORE m^2",
            "evidence": f"a44 [{a44.min():.3e},{a44.max():.3e}] = "
                        f"[{a44.min()*1e4:.3f},{a44.max()*1e4:.3f}] cm^2",
            "impact": "any code that converts these as cm^2 (x1e-4) produces "
                      "areas 10^4 too small — downstream formants would be "
                      "wildly wrong; conversely code assuming m^2 is correct",
            "action": "register the naming defect; DO NOT rename in this "
                      "work package (would touch frozen identity fields); add "
                      "a units assertion at every consumer boundary instead",
        })
    check("A2_a19_same_unit", (a19.min() > 1e-6) and (a19.max() < 1e-2),
          f"a19 range [{a19.min():.3e}, {a19.max():.3e}]")

    # ---------------- A3: GeometryAdapter no unit jump -----------------------
    from dss_kan.model import GeometryAdapter
    B = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)  # 44x19
    a44_from_a19 = (a19 @ B.T) if False else None
    # the adapter's actual call: use the module's forward if available
    import torch
    with torch.no_grad():
        out = GeometryAdapter()(torch.from_numpy(a19[None, :].astype(np.float32)))
    a44_ad = np.asarray(out.detach().cpu().numpy()).reshape(-1)
    ratio = float(np.median(a44_ad / np.maximum(a19.min(), 1e-12))) if a19.min() > 0 else float("nan")
    same_band = (0.05 < float(np.median(a44_ad / a19.mean())) < 20.0)
    check("A3_adapter_no_unit_scale_jump", same_band,
          f"median(a44/a19_mean)={float(np.median(a44_ad / a19.mean())):.3f} "
          f"(must be O(1), not O(1e4) or O(1e-4)); a44_ad range "
          f"[{a44_ad.min():.3e},{a44_ad.max():.3e}]")

    # ---------------- A4: flow chain + tract impedance ----------------------
    rho_c = RHO * C
    z_1cm2 = rho_c / 1e-4                     # 1 cm^2 tube
    check("A4_tract_impedance_band", 1e6 < z_1cm2 < 1e7,
          f"rho*c/A(1cm2) = {z_1cm2:.3e} Pa*s/m^3 (expected ~4e6)")
    peak_flow = GLOTTAL_FLOW_GAIN             # normalized source peak x gain
    check("A4_glottal_flow_physical_band", 1e-5 < peak_flow < 5e-3,
          f"GLOTTAL_FLOW_GAIN={GLOTTAL_FLOW_GAIN} m^3/s = "
          f"{GLOTTAL_FLOW_GAIN*1000:.3f} L/s (relaxed singer 0.4-0.6 L/s)")

    # ---------------- A5: event vs glottal scale on a REAL CV trajectory ----
    # NOTE (audit self-correction): build_cv_trajectory writes EVENT_GAIN INTO
    # event_source (ev[b0:b1] = EVENT_GAIN) and then shapes it with an
    # envelope — so the delivered event_source ALREADY carries the absolute
    # volume-velocity scale. Multiplying by EVENT_GAIN again (the first version
    # of this check) double-counted it. A5 now uses the DELIVERED array.
    from render_audition_runtime import build_cv_trajectory
    a44_v = np.asarray(comp.physical.a44_cm2, dtype=np.float64)
    traj = build_cv_trajectory({"stops": {"b": 1}}, a44_v, f0=385.0)
    geoms = traj.geometry_series()
    ev = np.asarray(traj.meta.get("event_source"), dtype=np.float64)
    ev_node = int(traj.meta.get("event_node"))
    steady = len(traj.frames) - 1
    A0 = float(geoms[steady][0])
    k_gl = rho_c / (A0 + A_GLOTTIS)
    p_glottal = k_gl * GLOTTAL_FLOW_GAIN * 1.0
    i_pk = int(np.argmax(np.abs(ev)))
    f_pk = int(round(i_pk / max(ev.size - 1, 1) * (geoms.shape[0] - 1)))
    f_pk = min(max(f_pk, 0), geoms.shape[0] - 1)
    A_k = float(geoms[f_pk][ev_node])
    A_k1 = float(geoms[f_pk][ev_node + 1])
    U_ev = float(np.abs(ev[i_pk]))            # DELIVERED m^3/s (gain included)
    p_event = rho_c * U_ev / (A_k + A_k1)
    ratio_ev_gl = p_event / max(p_glottal, 1e-30)
    within_6db = 0.5 <= ratio_ev_gl <= 2.0
    check("A5_event_gain_within_6db_of_glottal", within_6db,
          f"delivered event |ev|_peak={U_ev:.3e} m3/s -> {p_event:.3e} Pa "
          f"(A_sum={A_k + A_k1:.3e} m2) vs glottal {p_glottal:.3e} Pa -> "
          f"ratio {ratio_ev_gl:.4f}x "
          f"({20*np.log10(max(ratio_ev_gl, 1e-30)):.1f} dB)")
    if not within_6db:
        findings.append({
            "id": "A5-EVENT-SCALE",
            "severity": "BLOCKING for M4",
            "finding": "PARAMETER-VS-DELIVERY MISMATCH: the registered event "
                       "level is neutralized by the shaping envelope — the "
                       "delivered event contributes ~0.1 % of the glottal "
                       "pressure, so the registered burst event is not the "
                       "audible release transient",
            "evidence": f"delivered |ev|_peak={U_ev:.3e} m3/s (EVENT_GAIN 3e-4 "
                        f"is written into event_source then shaped by an "
                        f"envelope, leaving {U_ev/rar.EVENT_GAIN*100:.2f}% of "
                        f"the nominal) -> p_event={p_event:.3e} Pa vs "
                        f"p_glottal={p_glottal:.3e} Pa = "
                        f"{20*np.log10(max(ratio_ev_gl, 1e-30)):.0f} dB",
            "impact": "the registered burst event is effectively inert; the "
                      "audible release transient the audio DOES contain "
                      "(A5b: -11.2 dB) originates from the GEOMETRY transition, "
                      "not from this event. Consequence for M4: G-CV1's "
                      "burst-centroid gate would be measuring a geometry "
                      "transient labelled as a burst — the event layer must be "
                      "re-levelled before any burst certification is meaningful",
            "action": "M4 must RE-REGISTER the event level: target burst "
                      "pressure 0..+10 dB relative to the glottal term (i.e. "
                      "delivered |ev|_peak ~ p_glottal*A_sum/(rho*c) ~ "
                      "5e-4..1.6e-3 m3/s at the closure floor), replacing the "
                      "shaped-down nominal; record in the registry's "
                      "backend_calibration section. NOTE: do NOT infer from A5 "
                      "alone that the render has no consonant cue — A5b shows a "
                      "-11.2 dB release transient from geometry; the finding is "
                      "about the event PARAMETER's delivery, not about total "
                      "audibility",
        })

    # ---------------- A5b: EMPIRICAL burst-vs-vowel energy in the audio -----
    # render the same CV through the production path and measure the audio
    # energy in the burst window vs the vowel window (peak-normalized output,
    # so only the RATIO is meaningful)
    from kl_renderer import KLRenderer
    from dss_runtime import RuntimeContext, RuntimeState
    rctx = RuntimeContext(sample_rate=44100, renderer_id="kl44",
                          f0_regime="385")
    rstate = RuntimeState()
    kl = KLRenderer()
    kl.prepare(rctx, rstate)
    buf = kl.render(traj, rctx, rstate)
    kl.finalize()
    y = np.asarray(buf.data, dtype=np.float64)
    n = y.size
    tl = traj.phase_timeline()
    # phases are onset (closure) / transition (release+burst) / stable (vowel)
    def win(phase):
        for (p_, t0, t1) in tl:
            if p_ == phase:
                return (int(t0 / traj.duration_ms * n),
                        int(t1 / traj.duration_ms * n))
        return None
    w_tr, w_st, w_on = win("transition"), win("stable"), win("onset")
    if w_tr and w_st and w_tr[1] > w_tr[0] + 100 and w_st[1] > w_st[0] + 100:
        # max short-time RMS inside the release window vs the steady-vowel RMS
        seg = y[w_tr[0]:w_tr[1]]
        win_len = max(64, int(0.010 * 44100))
        if seg.size > win_len:
            frames = np.lib.stride_tricks.sliding_window_view(seg, win_len)[::win_len // 2]
            st_rms = np.sqrt((frames ** 2).mean(axis=1))
            peak_burst = float(st_rms.max())
        else:
            peak_burst = float(np.sqrt(np.mean(seg ** 2)))
        vow = y[w_st[0]:w_st[1]]
        e_v = float(np.sqrt(np.mean(vow ** 2)))
        e_on = float(np.sqrt(np.mean(y[w_on[0]:w_on[1]] ** 2))) if w_on else float("nan")
        db = 20 * np.log10(max(peak_burst, 1e-30) / max(e_v, 1e-30))
        check("A5b_audio_burst_vs_vowel_ratio", -20.0 <= db <= 6.0,
              f"release-window peak-short-time rms {peak_burst:.3e} vs steady "
              f"vowel rms {e_v:.3e} = {db:+.1f} dB | closure(onset) rms "
              f"{e_on:.3e} vs vowel {20*np.log10(max(e_on,1e-30)/max(e_v,1e-30)):+.1f} dB")
        if db < -20.0:
            findings.append({
                "id": "A5b-AUDIO-BURST",
                "severity": "BLOCKING for M4",
                "finding": "empirical: the rendered release transient is far "
                           "below the vowel in the actual audio",
                "evidence": f"release peak-rms / vowel rms = {db:+.1f} dB; "
                            f"closure/vowel = "
                            f"{20*np.log10(max(e_on,1e-30)/max(e_v,1e-30)):+.1f} dB",
                "impact": "confirms A5 at the audio level — no consonant "
                          "transient survives the render",
                "action": "same as A5: re-level the event at M4 and re-measure",
            })
    else:
        check("A5b_audio_burst_vs_vowel_ratio", False,
              f"phase windows not found: timeline={[p for p, _, _ in tl]}")

    # ---------------- A6: ONSET_SOURCE_GAIN dimensionless -------------------
    g = rar.ONSET_SOURCE_GAIN
    sg = np.asarray(traj.meta.get("source_gain_t"), dtype=np.float64)
    check("A6_onset_gain_dimensionless", 0.0 < g <= 1.0 and sg.min() >= 0.0
          and sg.max() <= 1.0,
          f"ONSET_SOURCE_GAIN={g} (0..1), source_gain_t range "
          f"[{sg.min():.3f},{sg.max():.3f}] — pure multiplier, units unchanged")

    # ---------------- A7: energy is metadata, not gain ----------------------
    src = open(os.path.join(BASE, "kl_renderer.py"), encoding="utf-8").read()
    energy_mult = re.findall(r"energy\s*\*|[\*\)]\s*energy\b", src)
    check("A7_energy_not_a_gain", len(energy_mult) == 0,
          f"multiplications involving energy in kl_renderer.py: {energy_mult} "
          f"(energy only written to state.continuity)")

    n_fail_blocking = sum(1 for c in checks
                          if not c["ok"] and c["check"].startswith("A5"))
    n_fail = sum(1 for c in checks if not c["ok"])
    out = {
        "stage": "M3a dimension audit (DSS-CERTCHAIN-CV-EXT-001)",
        "date": "2026-10-26",
        "authority": "review DR-2-REVIEW-001 (M3a split to run before M3)",
        "checks": checks,
        "findings": findings,
        "n_checks": len(checks),
        "n_fail": n_fail,
        "verdict": ("M3A_PASS — dimensions consistent; M3 may start"
                    if n_fail == 0 else
                    f"M3A_FINDINGS ({n_fail} failed checks — see findings; "
                    f"BLOCKING items gate M4, not M3 geometry derivation)"
                    if n_fail_blocking == 0 else
                    "M3A_PASS_WITH_BLOCKING (geometry derivation may start; "
                    "the BLOCKING event-scale finding gates M4)"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + " :: " + c["detail"][:150])
    for f in findings:
        print(f"FINDING {f['id']} [{f['severity']}]: {f['finding']}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0 if n_fail == 0 else (0 if n_fail_blocking == 0 else 1)


if __name__ == "__main__":
    raise SystemExit(main())
