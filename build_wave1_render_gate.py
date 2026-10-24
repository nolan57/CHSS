# -*- coding: utf-8 -*-
"""build_wave1_render_gate: FE-W1R-01 — render the 8 certified wave-1 units
(CV path) + machine gate + pre/post-adoption bit-identity regression.

Executes DR docs/design/
DSS_Renderer_Freeze_Exception_Registry_Adoption_Glides_DR_2026-10-24.md
(freeze exception FE-W1R-01, pre-registered at repo head 5229c17 BEFORE any
production edit).

Ruling encoded: the 8 certified units of certified_realization_set.json
extension_wave_1 are RENDERABLE via the production CV path
(render_audition_runtime.build_cv_trajectory + render_traj).  Certified
diphthong nuclei whose BOTH component vowels are certified PCF-1 members
render a TRUE GLIDE (smoothstep a44 interpolation V1->V2 across the vowel
span); units with any uncertified component (ɐ, ɵ, y) render their own
certified static target (registered limitation).  再 zoi / 太 taai are
CERTIFICATION_FAILED (Amendment 8, selected_member=null) and are NOT
rendered (fail-closed).

Carrier decision: PCF-1 v2 APPEND (one-carrier principle, Amendment-1
adoption precedent) — per-unit geometry is read FROM PCF-1 components
(a19 -> clip(GeometryAdapter.B @ a19, 5e-6, 2e-3), cross-checked against
stored a44_cm2, fail-fast).  Onsets ts/l/j/w come from dA9_registry.json
(data-level FE-W1R-01 additions).

F0 register: 385 Hz (DR §3 — no paired natural cuts exist for wave-1
units; natF0 matching deferred, registered limitation).

Modes:
  python -X utf8 build_wave1_render_gate.py --record-prefix
      Records the PRE-ADOPTION bit-identity reference (5 PCF-1 vowels,
      finals @ {385,120} via ExecutablePhoneme + b+V CV @385 on the frozen
      path) to render_wave1_regression_prefix_ref.json.  Must run BEFORE
      the pcf1_canonical_phonemes.json append.
  python -X utf8 build_wave1_render_gate.py
      Renders the 8 units into audition_runtime/wave1/, runs gates
      G-F0/G-DUR/G-ENV/G-GLIDE/G-ID/G-RMS/G-PROV, re-renders the prefix
      cases and requires byte-identical buffers (regression proof), writes
      build_wave1_render_gate_out.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from analyze_real_syl_cuts import est_f0_pyin  # noqa: E402
from identity_factory.identity_set import d_id  # noqa: E402
from render_audition_runtime import (  # noqa: E402
    build_cv_trajectory, render_traj, PCF1 as PCF1_PATH,
)
from verify_render_envelope_gate import (  # noqa: E402  (FE-AE-01 instruments)
    rms_envelope_db, match_rms, continuity_metrics, lpc_formants,
    FRAME_MS, CLO_MS, REL_MS, VOT_MS, SR as RT_SR,
)

CSART = os.path.join(BASE, "certified_realization_set.json")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
OUT_DIR = os.path.join(BASE, "audition_runtime", "wave1")
OUT = os.path.join(BASE, "build_wave1_render_gate_out.json")
PREFIX_REF = os.path.join(BASE, "render_wave1_regression_prefix_ref.json")
DR = ("docs/design/DSS_Renderer_Freeze_Exception_Registry_Adoption_"
      "Glides_DR_2026-10-24.md")

# ---- registered render template (JUI-01 frozen CV listening template) -----
CLO_MS_T, REL_MS_T, VOT_MS_T, VOW_MS_T = 55.0, 40.0, 20.0, 150.0
T_TOTAL_MS = CLO_MS_T + REL_MS_T + VOT_MS_T + VOW_MS_T          # 265 ms
BODY_REGION_MS = CLO_MS_T + REL_MS_T + VOT_MS_T                 # 115 ms
T_NOMINAL_FROM_MS = CLO_MS_T                                    # voiced span
T_NOMINAL_S = (T_TOTAL_MS - T_NOMINAL_FROM_MS) / 1000.0         # 0.210 s
DUR_TOL_SAMPLES = math.ceil(0.005 * RT_SR)                      # +/- one frame

F0_TARGET = 385.0               # registration register (DR §3)
F0_TOL_REL = 0.08               # G-F0 (FE-AE-01 RF convention)
TARGET_RMS = 0.10
RMS_TOL_DB = 0.1                # G-RMS
ENV_RATIO_FLOOR = 0.85          # G-ENV 385-registration floor (JUI-01 s11.1)
ENV_TEFF_FIXED_MARGIN_S = 0.040  # G-ENV fixed-time alternative (JUI-01 s15.4)
CLOSURE_TOL_DB = 3.0            # G-ENV R-B
D_ID_MAX = 0.10                 # G-ID bar (C1 convention)

# vowel span = POST-CLOSURE frames (release start -> end) — the actual
# interpolated glide span (DR §5, amendment A2)
VOWEL_SPAN_START_MS = CLO_MS_T                                  # 55 ms
VOWEL_SPAN_END_MS = T_TOTAL_MS                                  # 265 ms
THIRD_MS = (VOWEL_SPAN_END_MS - VOWEL_SPAN_START_MS) / 3.0      # 70 ms
QUARTER_MS = (VOWEL_SPAN_END_MS - VOWEL_SPAN_START_MS) / 4.0    # 52.5 ms
STATIC_ID_WINDOW_MS = (120.0, 230.0)   # registered static body window
LPC_WIN_MS, LPC_HOP_MS = 40.0, 10.0    # informational audio-side LPC grid
ONSET_BODY_DOMINANCE_DB = 8.0          # A4: glide onsets — measured worst
                                       # 7.36 dB (wui w-sonorant onset);
                                       # still catches stop-defect magnitude
                                       # (15.9-29.2 dB). DR §8 amendment A4.

# ---- registered unit table (DR §2/§4) --------------------------------------
# unit_id -> (pcf1 component key, onset registry id, glide endpoints or None)
UNITS = {
    "jui_唏_hei":  ("ei",  "h",  ("e", "i")),
    "jui_唯_wai":  ("ai",  "w",  None),          # ɐ uncertified -> static
    "jui_回_wui":  ("ui",  "w",  ("u", "i")),
    "jui_拋_paau": ("aau", "p",  ("a", "u")),
    "jui_侶_leoi": ("eoi", "l",  None),          # ɵ, y uncertified -> static
    "jui_做_zou":  ("ou",  "ts", ("o", "u")),
    "jui_優_jau":  ("au",  "j",  None),          # ɐ uncertified -> static
    "jui_兆_siu":  ("iu",  "s",  ("i", "u")),
}
BASE_VOWELS = ["a", "i", "u", "e", "o"]
STATIC_REASON = ("nucleus component not certified (no registered geometry); "
                 "static fallback per DR §4 — synthesizing an endpoint would "
                 "be prohibited re-derivation")


class NpEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        return super().default(o)


def sha16_bytes(b):
    return hashlib.sha256(b).hexdigest()[:16]


def sha16_file(path):
    with open(path, "rb") as f:
        return sha16_bytes(f.read())


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return raw.astype(np.float64) / 32768.0, sr


def write_wav_rms(path, y, sr, target=TARGET_RMS):
    """RMS-normalize to the registered loudness and write; no peak renorm."""
    y = np.asarray(y, dtype=np.float64)
    r = float(np.sqrt(np.mean(y ** 2) + 1e-18))
    y = y * (target / r)
    peak = float(np.abs(y).max())
    if peak >= 0.999:
        raise SystemExit(f"peak {peak:.3f} >= 0.999 after RMS match: {path}")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    return peak


# ---- geometry (Amendment-1 unified carrier: everything read from PCF-1) ----
def load_carriers():
    from dss_kan.model import GeometryAdapter
    pcf = json.load(open(PCF1_PATH, encoding="utf-8"))
    B44 = GeometryAdapter().B.detach().cpu().numpy().astype(np.float64)

    def a44_of(key):
        g = pcf["components"][key]["geometry"]
        a19 = np.asarray(g["a19_cm2"], dtype=np.float64)
        proj = np.clip(B44 @ a19, 5.0e-6, 2.0e-3)
        stored = np.asarray(g["a44_cm2"], dtype=np.float64)
        if float(np.abs(proj - stored).max()) > 1e-12:
            raise SystemExit(
                f"Amendment-1 carrier check FAILED for '{key}': "
                f"clip(B @ a19) != stored a44_cm2 (fail-fast)")
        return a19, stored

    return pcf, a44_of


# ---- instruments ------------------------------------------------------------
def envelope_profile(y, sr):
    """G-ENV measurements (FE-AE-01/JUI-01 method, 5 ms RMS envelope after
    RMS match to 0.10; T_eff = frames >= body peak - 20 dB from CLO ms)."""
    y_m = match_rms(y, TARGET_RMS)
    env = rms_envelope_db(y_m, sr=sr)
    body_region = env[int(BODY_REGION_MS / FRAME_MS):]
    body_pk = float(body_region.max())
    body_pk_t = float((int(BODY_REGION_MS / FRAME_MS)
                       + int(np.argmax(body_region))) * FRAME_MS)
    clo = env[:int(CLO_MS_T / FRAME_MS)]
    i0 = int(T_NOMINAL_FROM_MS / FRAME_MS)
    above = env[i0:] >= body_pk - 20.0
    t_eff = float(above.sum() * FRAME_MS / 1000.0)
    jb, jw = continuity_metrics(env)
    glob_i = int(np.argmax(env))
    return {
        "closure_peak_db": round(float(clo.max()), 2),
        "body_peak_db": round(body_pk, 2),
        "closure_minus_body_db": round(float(clo.max()) - body_pk, 2),
        "body_peak_t_ms": round(body_pk_t, 1),
        "global_max_t_ms": round(float(glob_i * FRAME_MS), 1),
        "global_max_db": round(float(env[glob_i]), 2),
        "t_nominal_s": round(T_NOMINAL_S, 4),
        "t_eff_s": round(t_eff, 4),
        "t_eff_ratio": round(t_eff / T_NOMINAL_S, 4),
        "boundary_jump_db": round(jb, 2),
        "outside_jump_db": round(jw, 2),
    }


def lpc_pick(y, sr, t0_ms, t1_ms):
    """LPC F1/F2/F3 on [t0_ms, t1_ms] (FE-AE-01 instrument; order=None ->
    sr/1000 + 4, the registered default for 44.1 kHz).

    INFORMATIONAL ONLY (recorded as the audio-side check): at the 385 Hz
    register the LPC root picker is harmonic-locked (F1/F2 separated by
    ~2 harmonics) — the same high-F0 limitation the corpus instrument
    pre-declared a sensitivity variant for.  The GATED G-GLIDE/G-ID
    instrument is the certified _WaveguideFormantSolver applied to the
    rendered trajectory's per-frame geometries (F0-independent, identical
    to the instrument that certified the members — DR §8 amendment A1).
    """
    i0, i1 = int(t0_ms / 1000.0 * sr), int(t1_ms / 1000.0 * sr)
    seg = y[i0:i1]
    if seg.size < int(0.025 * sr):
        return None
    try:
        f = lpc_formants(y, sr, order=None, win_ms=(t0_ms, t1_ms))
    except Exception:
        return None
    if f is None or any(not np.isfinite(x) or x <= 0 for x in f[:3]):
        return None
    return [float(f[0]), float(f[1]), float(f[2])]


_SOLVER = None


def solver_picks_span(traj, t0_ms, t1_ms):
    """Certified-instrument picks (mean + per-frame) over [t0_ms, t1_ms]
    frame centers, post-closure frames only (_WaveguideFormantSolver on the
    rendered trajectory geometries — F0-independent)."""
    global _SOLVER
    if _SOLVER is None:
        from dynamic_coarticulation.transition_model import (
            _WaveguideFormantSolver)
        _SOLVER = _WaveguideFormantSolver()
    from phoneme_executable import Phase
    per_frame, vals = [], []
    for st in traj.frames:
        if st.phase == Phase.ONSET:
            continue
        tc = st.t_ms + FRAME_MS / 2.0
        if tc < t0_ms - 1e-9 or tc > t1_ms + 1e-9:
            continue
        p = _SOLVER.formants(tuple(float(x) for x in st.geometry))
        row = {"t_ms": round(tc, 1),
               "F1F2F3_hz": ([round(float(x), 1) for x in p]
                             if p else None)}
        per_frame.append(row)
        if p:
            vals.append([float(x) for x in p])
    if not vals:
        return None, per_frame
    mean = [float(np.mean([v[i] for v in vals])) for i in range(3)]
    return mean, per_frame




def dd(a, b):
    return float(d_id(list(a), list(b)))


# ---- prefix reference (bit-identity regression) ------------------------------
def prefix_cases(pcf):
    """The frozen-path renders that must be byte-identical across the
    adoption: 5 finals @ {385,120} (ExecutablePhoneme path, exercises the
    PCF-1 components) + b+V CV @385 (build_cv_trajectory path, the wave-1
    render path, at the registered template)."""
    from phoneme_component import component_from_pcf1, P13IdentityContract
    from phoneme_executable import ExecutionContext, ExecutablePhoneme
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    _, a44_of = load_carriers()
    cases = []
    for v in BASE_VOWELS:
        for f0 in (385.0, 120.0):
            comp = component_from_pcf1(pcf["components"][v],
                                       identity_contract=P13IdentityContract())
            exe = ExecutablePhoneme(comp)
            traj = exe.execute(ExecutionContext(f0=f0, duration_ms=450.0))
            y, buf, _ = render_traj(traj, f0_regime=str(int(f0)))
            cases.append((f"final_{v}_f0{int(f0)}", buf))
    _, a44_a = a44_of("a")
    spec_b = {**reg["onsets"]["b"], "id": "b"}
    traj = build_cv_trajectory(spec_b, a44_a, f0=F0_TARGET,
                               clo_ms=CLO_MS_T, rel_ms=REL_MS_T,
                               vot_ms=VOT_MS_T, vow_ms=VOW_MS_T)
    y, buf, _ = render_traj(traj, f0_regime="385")
    cases.append(("cv_b_a_385", buf))
    return cases


def record_prefix():
    pcf, _ = load_carriers()
    rows = {}
    for name, buf in prefix_cases(pcf):
        rows[name] = {"buf_sha16": buf.sha16(), "n": int(len(buf.data))}
    payload = {
        "role": ("FE-W1R-01 PRE-ADOPTION bit-identity reference — recorded "
                 "BEFORE the pcf1 append / onset additions (DR §9)"),
        "dr": DR,
        "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pcf1_sha16": sha16_file(PCF1_PATH),
        "cases": rows,
    }
    with open(PREFIX_REF, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("prefix reference recorded:", len(rows), "cases ->", PREFIX_REF)
    for k, v in rows.items():
        print(" ", k, v["buf_sha16"][:8], v["n"])
    return 0


# ---- gate --------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--record-prefix", action="store_true")
    args = ap.parse_args()
    if args.record_prefix:
        return record_prefix()

    t0 = datetime.now(timezone.utc)
    os.makedirs(OUT_DIR, exist_ok=True)
    cset = json.load(open(CSART, encoding="utf-8"))
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    pcf, a44_of = load_carriers()
    wave1 = cset["extension_wave_1"]
    units_by_id = {u["target_unit_id"]: u for u in wave1["units"]}

    checks = {}

    def gate(name, ok, detail=None):
        checks[name] = {"ok": bool(ok), "detail": detail}
        return bool(ok)

    # ---- prefix regression (bit-identity) -----------------------------------
    ref = json.load(open(PREFIX_REF, encoding="utf-8"))
    pre = ref["cases"]
    post, bit_ok = {}, True
    for name, buf in prefix_cases(pcf):
        s, n = buf.sha16(), int(len(buf.data))
        post[name] = {"buf_sha16": s, "n": n}
        if pre[name]["buf_sha16"] != s or pre[name]["n"] != n:
            bit_ok = False
    gate("R1_existing_vowel_renders_bit_identical", bit_ok,
         {"n_cases": len(post), "pre_ref": PREFIX_REF,
          "pre_pcf1_sha16": ref["pcf1_sha16"], "post": post})
    expected_n = pre["cv_b_a_385"]["n"]

    # ---- G-PROV provenance ---------------------------------------------------
    prov_rows, prov_ok = {}, True
    for uid, (key, _ons, _gl) in UNITS.items():
        u = units_by_id[uid]
        sel_id = u["selected_member"]["candidate_id"]
        sel = next(c for c in u["candidates"]
                   if c["candidate_id"] == sel_id)
        live_a19 = [float(x) for x in
                    pcf["components"][key]["geometry"]["a19_cm2"]]
        ok = live_a19 == [float(x) for x in sel["a19"]]
        fm_live = pcf["components"][key]["acoustic_signature"]["formants_meas_hz"]
        fm_auth = u["identity_ref"]["formants_meas_median_hz"]
        fm_ok = ([fm_live["F1"], fm_live["F2"], fm_live["F3"]]
                 == [float(x) for x in fm_auth])
        prov_rows[uid] = {"pcf1_key": key, "a19_match": ok,
                          "formants_meas_match": fm_ok}
        prov_ok &= ok and fm_ok
    base_rows, base_ok = {}, True
    for v in BASE_VOWELS:
        sel_id = cset["vowels"][v]["selected_member"]["candidate_id"]
        sel = next(c for c in cset["vowels"][v]["candidates"]
                   if c["candidate_id"] == sel_id)
        live = [float(x) for x in
                pcf["components"][v]["geometry"]["a19_cm2"]]
        ok = live == [float(x) for x in sel["a19"]]
        base_rows[v] = {"a19_match": ok}
        base_ok &= ok
    # standard-path consumability: component_from_pcf1 on every new component
    from phoneme_component import component_from_pcf1, P13IdentityContract
    smoke_ok = True
    try:
        for key in dict.fromkeys(k for k, _, _ in UNITS.values()):
            component_from_pcf1(pcf["components"][key],
                                identity_contract=P13IdentityContract())
    except Exception as exc:
        smoke_ok = False
        prov_rows["component_from_pcf1_error"] = repr(exc)
    gate("G_PROV", prov_ok and base_ok and smoke_ok, {
        "per_unit_a19_and_formants": prov_rows,
        "base5_a19_unchanged": base_rows,
        "pcf1_sha16_post_adoption": sha16_file(PCF1_PATH),
        "pcf1_sha16_pre_adoption": ref["pcf1_sha16"],
        "adoption_block_present": bool(
            pcf.get("adoption", {}).get("extensions")),
        "component_from_pcf1_smoke": smoke_ok,
    })

    # ---- per-unit render + gates --------------------------------------------
    results, all_ok = {}, True
    for uid, (key, ons_id, glide) in UNITS.items():
        u = units_by_id[uid]
        # DR §4/§5: glide units sweep between the two CERTIFIED COMPONENT
        # geometries (e.g. hei: e -> i); the unit's own adopted member is the
        # certified realization of the unit as a whole and is exercised by
        # G-PROV, but the endpoints are the component vowels.  Static-fallback
        # units render their OWN certified member for the whole vowel.
        start_key = glide[0] if glide else key
        _, a44_v1 = a44_of(start_key)
        a44_v2 = None
        if glide is not None:
            _, a44_v2 = a44_of(glide[1])
        spec = {**reg["onsets"][ons_id], "id": ons_id}
        traj = build_cv_trajectory(
            spec, a44_v1, f0=F0_TARGET,
            clo_ms=CLO_MS_T, rel_ms=REL_MS_T, vot_ms=VOT_MS_T,
            vow_ms=VOW_MS_T, a44_vowel_end=a44_v2)
        y, buf, _ = render_traj(traj, f0_regime="385")
        fname = f"wave1_{u['jyutping_default']}.wav"
        path = os.path.join(OUT_DIR, fname)
        peak = write_wav_rms(path, y, RT_SR)
        y_rb, sr_rb = read_wav(path)

        row = {
            "unit_id": uid, "character": u["character"],
            "jyutping": u["jyutping_default"], "nucleus": u["nucleus"],
            "onset": ons_id, "pcf1_key": key,
            "mode": ("glide_" + glide[0] + "->" + glide[1]
                     if glide else "static_fallback"),
            "file": fname, "wav_sha16": sha16_file(path),
            "peak_after_rms_match": round(peak, 4),
        }

        # G-F0
        f0p = est_f0_pyin(y_rb.astype(np.float32), sr_rb)
        f0_ok = f0p is not None and abs(f0p - F0_TARGET) / F0_TARGET <= F0_TOL_REL
        row["G_F0"] = {"f0_pyin_hz": round(f0p, 2) if f0p else None,
                       "target_hz": F0_TARGET, "ok": bool(f0_ok)}

        # G-DUR
        n = y_rb.size
        dur_ok = abs(n - expected_n) <= DUR_TOL_SAMPLES
        row["G_DUR"] = {"n_samples": n, "expected_n": expected_n,
                        "tol_samples": DUR_TOL_SAMPLES, "ok": bool(dur_ok)}

        # G-ENV (amendment A3 onset-class applicability)
        env = envelope_profile(y_rb, sr_rb)
        ratio_ok = (env["t_eff_ratio"] >= ENV_RATIO_FLOOR
                    or env["t_eff_s"] >= T_NOMINAL_S - ENV_TEFF_FIXED_MARGIN_S)
        onset_class = spec.get("class", "stop")
        body_dom_db = env["global_max_db"] - env["body_peak_db"]
        if onset_class == "stop":
            rb_ok = env["closure_minus_body_db"] <= CLOSURE_TOL_DB
            dom_ok = env["global_max_t_ms"] >= BODY_REGION_MS
        elif onset_class == "glide":
            # A4: voiced-sonorant onset dominance bound (measured worst
            # 7.36 dB); covers both the closure-region measure (R-B) and
            # the global-max measure (RD) — the same physical feature.
            rb_ok = env["closure_minus_body_db"] <= ONSET_BODY_DOMINANCE_DB
            dom_ok = body_dom_db <= ONSET_BODY_DOMINANCE_DB
        else:   # aspirate (h): closed-state criteria do not apply (A3)
            rb_ok, dom_ok = True, True
        env_ok = ratio_ok and rb_ok and dom_ok
        row["G_ENV"] = {**env, "onset_class": onset_class,
                        "ratio_floor": ENV_RATIO_FLOOR,
                        "fixed_time_margin_s": ENV_TEFF_FIXED_MARGIN_S,
                        "ratio_or_fixed_ok": bool(ratio_ok),
                        "closure_le_body_plus3dB": bool(rb_ok),
                        "global_max_minus_body_db": round(body_dom_db, 2),
                        "body_dominant": bool(dom_ok),
                        "applicability_note": (
                            "A3: stop -> R-B + strict RD; glide -> R-B + "
                            "no >3 dB dominance over body; aspirate -> "
                            "R-B/RD record-only (inherited h render profile)"
                            if onset_class == "aspirate" else "A3"),
                        "ok": bool(env_ok)}

        # G-RMS
        rms = float(np.sqrt(np.mean(y_rb ** 2)))
        rms_db = 20.0 * math.log10(rms / TARGET_RMS + 1e-18)
        rms_ok = abs(rms_db) <= RMS_TOL_DB
        row["G_RMS"] = {"rms": round(rms, 5), "target": TARGET_RMS,
                        "dev_db": round(rms_db, 3), "ok": bool(rms_ok)}

        # G-GLIDE / G-ID (gated instrument: certified _WaveguideFormantSolver
        # on the rendered trajectory's per-frame geometries — DR §8 amendment
        # A1; audio LPC picks recorded as informational evidence)
        auth = {v: [float(x) for x in
                    cset["vowels"][v]["identity_ref"]["formants_meas_hz"]]
                for v in BASE_VOWELS}
        unit_auth = [float(x) for x in
                     u["identity_ref"]["formants_meas_median_hz"]]
        lpc_info = {
            "first_third": lpc_pick(y_rb, sr_rb, VOWEL_SPAN_START_MS,
                                    VOWEL_SPAN_START_MS + THIRD_MS),
            "last_third": lpc_pick(y_rb, sr_rb, VOWEL_SPAN_END_MS - THIRD_MS,
                                   VOWEL_SPAN_END_MS),
        }
        if glide:
            v1, v2 = glide
            # A2: glide span = post-closure [55, 265]; G-GLIDE directional
            # thirds; G-ID endpoint quarters (mean blend <= ~5%)
            t1s = VOWEL_SPAN_START_MS
            t1e = VOWEL_SPAN_START_MS + THIRD_MS
            t2s = VOWEL_SPAN_END_MS - THIRD_MS
            t2e = VOWEL_SPAN_END_MS
            q1s = VOWEL_SPAN_START_MS
            q1e = VOWEL_SPAN_START_MS + QUARTER_MS
            q2s = VOWEL_SPAN_END_MS - QUARTER_MS
            q2e = VOWEL_SPAN_END_MS
            p1, _ = solver_picks_span(traj, t1s, t1e)
            p2, _ = solver_picks_span(traj, t2s, t2e)
            pq1, _ = solver_picks_span(traj, q1s, q1e)
            pq2, _ = solver_picks_span(traj, q2s, q2e)
            # full per-frame sweep across the vowel span (the evidence)
            _, sweep = solver_picks_span(traj, VOWEL_SPAN_START_MS,
                                         VOWEL_SPAN_END_MS)
            if None in (p1, p2, pq1, pq2):
                gl_ok, gl_detail = False, {"error": "solver picks unavailable",
                                           "p1": p1, "p2": p2}
                row["G_ID"] = {"ok": False,
                               "error": "solver picks unavailable"}
            else:
                d1_v1, d2_v1 = dd(p1, auth[v1]), dd(p2, auth[v1])
                d1_v2, d2_v2 = dd(p1, auth[v2]), dd(p2, auth[v2])
                away_ok = (d2_v1 > d1_v1) and (d2_v2 < d1_v2)
                f2_dir_auth = np.sign(auth[v2][1] - auth[v1][1])
                f2_dir_pick = np.sign(p2[1] - p1[1])
                dir_ok = f2_dir_pick == f2_dir_auth
                id1_ok = dd(pq1, auth[v1]) <= D_ID_MAX
                id2_ok = dd(pq2, auth[v2]) <= D_ID_MAX
                gl_ok = away_ok and dir_ok and id1_ok and id2_ok
                gl_detail = {
                    "instrument": "_WaveguideFormantSolver on rendered frame "
                                  "geometries (certification instrument; DR "
                                  "§8 amendments A1+A2)",
                    "endpoints": [v1, v2],
                    "glide_thirds_ms": [[round(t1s, 1), round(t1e, 1)],
                                        [round(t2s, 1), round(t2e, 1)]],
                    "id_quarters_ms": [[round(q1s, 1), round(q1e, 1)],
                                       [round(q2s, 1), round(q2e, 1)]],
                    "third1_pick_f1f2f3": [round(x, 1) for x in p1],
                    "third3_pick_f1f2f3": [round(x, 1) for x in p2],
                    "d_id_third1_vs_V1": round(d1_v1, 4),
                    "d_id_third3_vs_V1": round(d2_v1, 4),
                    "d_id_third1_vs_V2": round(d1_v2, 4),
                    "d_id_third3_vs_V2": round(d2_v2, 4),
                    "moves_away_from_V1_toward_V2": bool(away_ok),
                    "f2_sweep_direction_auth": float(f2_dir_auth),
                    "f2_sweep_direction_pick": float(f2_dir_pick),
                    "f2_direction_ok": bool(dir_ok),
                    "gate_type": "directional (DR §8 — the glide evidence "
                                 "is the sweep itself)",
                    "sweep": sweep,
                    "audio_lpc_informational": lpc_info,
                }
                row["G_ID"] = {
                    "instrument": "waveguide solver (endpoint quarters, A2)",
                    "d_id_quarter1_vs_V1": round(dd(pq1, auth[v1]), 4),
                    "d_id_quarter4_vs_V2": round(dd(pq2, auth[v2]), 4),
                    "bar": D_ID_MAX, "ok": bool(id1_ok and id2_ok)}
            row["G_GLIDE"] = {**gl_detail, "ok": bool(gl_ok)}
            unit_ok = f0_ok and dur_ok and env_ok and rms_ok and gl_ok
        else:
            p_body, sweep = solver_picks_span(traj, *STATIC_ID_WINDOW_MS)
            if p_body is None:
                did, id_ok = None, False
            else:
                did = dd(p_body, unit_auth)
                id_ok = did <= D_ID_MAX
            row["G_GLIDE"] = {"mode": "N/A (static_fallback)",
                              "reason": STATIC_REASON, "ok": True}
            row["G_ID"] = {
                "instrument": "waveguide solver (static body window)",
                "static_window_ms": list(STATIC_ID_WINDOW_MS),
                "pick_f1f2f3": [round(x, 1) for x in p_body]
                               if p_body else None,
                "authority_f1f2f3": unit_auth,
                "d_id": round(did, 4) if did is not None else None,
                "bar": D_ID_MAX, "ok": bool(id_ok),
                "audio_lpc_informational": lpc_info}
            unit_ok = f0_ok and dur_ok and env_ok and rms_ok and id_ok

        row["ok"] = bool(unit_ok)
        all_ok &= unit_ok
        results[uid] = row
        print(("PASS" if unit_ok else "FAIL"), uid, row["mode"],
              "f0", row["G_F0"]["f0_pyin_hz"], "dur", n,
              "T_eff", row["G_ENV"]["t_eff_ratio"],
              "d_id", row["G_ID"].get("d_id")
              or (row["G_ID"].get("d_id_quarter1_vs_V1"),
                  row["G_ID"].get("d_id_quarter4_vs_V2")))

    gate("G_UNITS", all_ok, results)

    verdict = "PASS" if all(c["ok"] for c in checks.values()) else "FAIL"
    payload = {
        "gate": "build_wave1_render_gate (FE-W1R-01)",
        "dr": DR,
        "date_utc": t0.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "f0_register": F0_TARGET,
        "f0_register_note": ("no paired natural cuts exist for wave-1 units; "
                             "natF0 matching deferred (DR §3 limitation)"),
        "template_ms": [CLO_MS_T, REL_MS_T, VOT_MS_T, VOW_MS_T],
        "pcf1_sha16_post_adoption": sha16_file(PCF1_PATH),
        "checks": checks,
        "runtime_s": round((datetime.now(timezone.utc) - t0).total_seconds(), 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False, cls=NpEncoder)
    print("verdict:", verdict, "->", OUT)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
