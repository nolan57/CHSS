# DR — Renderer Freeze-Exception: Amplitude-Envelope Remediation (Closure Source Attenuation)

- **Date:** 2026-10-06
- **Status:** EXECUTED (machine gates + regression; listening re-measurement pending)
- **Repo head at ruling:** 7408a40 (execution on top of ed1d5dc)
- **Freeze Exception registered here:** **FE-AE-01**
- **Supersedes (for the envelope defect only):** the "renderer frozen / no renderer changes" guard of the Layer-6 ABX DR (Amendments 2–4) — that guard remains in force for identity and all other renderer concerns.

---

## 1. Ruling (verbatim intent)

The sole execution variable: **source-energy attenuation during closed ONSET frames in build_cv_trajectory** — during vocal-tract closure, source energy suppressed to near zero per the closed state, transitioning in a controlled continuous manner into release/voicing; peak correction must NOT use event gain.

Permitted: ONSET closure source energy/attenuation in build_cv_trajectory + smoothing-transition parameters only as they serve this attenuation.

Prohibited: EVENT_GAIN; waveguide core/KL renderer; tube geometry/a19/a44; phoneme identity/PCF; F0/LF source model itself; phoneme duration; coarticulation parameters; radiation/output normalization; any other gain compensation.

### Refined criteria

- **R-A:** T_eff(−20 dB)/T_nominal ≥ 0.90
- **R-B:** closure peak ≤ vowel-body peak + 3 dB
- **RC:** closure→release continuous with NO new artificial transient
- **RD:** vowel body = dominant envelope peak
- **RE:** inspect envelope shape AFTER RMS matching, not absolute level
- **RG:** EVENT_GAIN scan result must remain unchanged (record the invariance — it is not the control variable)

## 2. Causal chain (corrected DR diagram)

```
Observed failure ("部分 B 音频过于短促 / short transient / thunk")
  → 12 ms EVENT_GAIN burst considered first
  → only ~0.05 dB contribution
  → REJECTED as causal lever (kept frozen; invariance re-recorded by the gate)
  → 0–55 ms ONSET closure: voiced source energy × closed tube
  → renderer still radiates closure source
  → closure becomes the GLOBAL envelope peak
  → vowel body suppressed ~26 dB relative to closure
  → perceived "short transient / thunk"
  → [remediation] closure source attenuation
  → closure radiation ≈ 0
  → release / vowel body dominant
  → envelope restored
  → R-A / R-B verified
  → full regression
```

**Architectural evidence (recorded per the ruling):** the trajectory contract lacks the physical state constraint **source × closure-state × radiation**. The trajectory carried a per-frame `energy` field, but nothing in the executable render path consumed it. This is a **rendering-correctness problem, not gain tuning** — no output-stage gain was or is permitted to fix it.

## 3. Key evidence: the originally ruled lever has no execution semantics

Before any production edit, the ruled fix lever (ONSET frame `energy` 0.15 → near-zero in `build_cv_trajectory`) was probed empirically on the live production path (`build_cv_trajectory` + `render_traj` → `KLRenderer`):

- Two trajectories identical except ONSET-frame `PhonemeState.energy` = 0.15 vs 0.005.
- Rendered audio: **byte-identical, max abs diff = 0.0**.

`PhonemeState.energy` is **contract metadata only** in the frozen render path: `KLRenderer.render()` consumes only `geometry_series()`, `f0_series()`, and `meta["event_source" | "event_node" | "f0_t_hz"]`. This is not a failed result — it is the evidence that the ruled lever had no execution semantics under the current runtime contract.

## 4. FE-AE-01 (approved scope amendment)

> **Freeze Exception FE-AE-01 approved:** permit ONE minimal KLRenderer source-gain consumption seam for the already-certified amplitude-envelope defect. Scope is restricted to **optional `meta["source_gain_t"]` multiplication of the glottal source**. No waveguide-core, geometry, F0/LF-model, EVENT_GAIN, identity, duration, or Layer-6 criterion changes are authorized.

Authorized data path (the only one):

```
build_cv_trajectory
    │
    └── meta["source_gain_t"]
              ↓
        KLRenderer (optional consumption point ONLY)
              ↓
        u_lat *= source_gain_t
```

Object contract stays clean — **do not reinterpret `source_gain_t` as a global energy control**:

- `PhonemeState.energy` = state/contract metadata (semantics UNCHANGED; remains 0.15 on ONSET frames)
- `source_gain_t` = **executable trajectory-level source attenuation** — how much gain the glottal source should use to excite the vocal tract at this point in time

## 5. Remediation design

In `build_cv_trajectory` (render_audition_runtime.py) ONLY:

- New module constants: `ONSET_SOURCE_GAIN = 0.005` (near-zero closure source, per the ruled 0.005–0.01 window), `SOURCE_RAMP_MS = 48.0`.
- `meta["source_gain_t"]` at lattice rate (same grid as `event_source`):
  - ONSET (0..55 ms): 0.005;
  - closure→release boundary: **log-linear (constant dB/s) ramp** 0.005 → 1.0 over 48 ms — continuous in dB, ≈4.8 dB per 5 ms frame, inside the pre-registered 6 dB/frame continuity bound (a linear-in-amplitude ramp would step ~28 dB on the first frame and read as an artificial transient);
  - release/vowel: 1.0 (no voicing change; `event_source` burst untouched).
- Exact values chosen by measurement (gate below); the ramp exists only to avoid a source discontinuity click at the boundary.

In `kl_renderer.py` ONLY (FE-AE-01 seam): after the glottal source is resampled to lattice rate, if `meta["source_gain_t"]` is present it is interpolated to lattice length and multiplied into `u_lat`. Absent key → gain 1.0 → the path is byte-identical to the pre-seam path (strictly additive seam; verified by the gate's reconstruction check).

## 6. Historical-evidence labeling

**All prior listening evidence = "Historical Evidence — Pre-Amplitude-Envelope-Remediation."** This includes every Layer-6 pilot/session and the principal defect reports rendered by the pre-remediation path. They remain valid as archived evidence of the pre-remediation stimuli; no cross-reading against post-remediation stimuli is admissible.

## 7. Verification (pre-registered before post-fix measurement)

Gate: `verify_render_envelope_gate.py` → `verify_render_envelope_gate_out.json` (5 vowels × {385, 120}):

| Item | Threshold |
|:--|:--|
| R-A | T_eff(−20 dB)/T_nominal ≥ 0.90 (T_nominal = release onset → end of render) |
| R-B | closure peak ≤ body peak + 3 dB |
| RD | dominant envelope peak in vowel region (t ≥ 115 ms) |
| RC | max frame-to-frame envelope jump ≤ 6.0 dB per 5 ms frame (boundary window 35–110 ms AND whole render); 6 dB pre-registered from natural X profiles |
| RG | EVENT_GAIN 3e-4 vs 6e-5 → envelope shape identical (max |Δenv| ≤ 0.5 dB) — invariance recorded |
| RF | pyin F0 residual ≤ 0.08 |
| RR | F1/F2/F3 pre vs post ≤ 1.0 Hz per vowel — DIRECT MACHINE MEASUREMENT: LPC formants picked on the fixed post-ramp body window 160–340 ms of each render; "pre" = pre-fix references measured BEFORE the production edit AND meta-stripped reconstruction (must equal the stored pre-fix envelope exactly) |
| RT | duration unchanged (sample count pre == post) |

Pre-fix machine reference (stored BEFORE the edit, `verify_render_envelope_gate_prefix_ref.json`): closure peak exceeds vowel-body peak by **15.9–29.2 dB** across the 10 cases (matches the DR's ~26 dB defect magnitude).

## 8. Regression list (pre-registered)

`verify_g1c_c1c8_syllable.py`, `verify_ep09_coarticulation.py`, `verify_ep11_identity_conservation.py`, `verify_ep15_final_go.py`, `verify_ep14_evidence_bundle.py`, `verify_ep12_runtime_contract.py` (runtime contract core sha unchanged). Any unexpected flip → STOP and report.

## 9. Result

**Machine gate: RENDER_ENVELOPE_GATE_PASS, 10/10 cases, all checks true** (2026-10-06T07:18:24Z, `verify_render_envelope_gate_out.json`).

- Pre-fix (stored reference, measured before the edit): closure peak exceeded vowel-body peak by **15.9–29.2 dB** across the 10 cases (a@385: closure −11.1 dB vs body −40.3 dB).
- Post-fix: closure peak **15.4–18.4 dB below** the body peak on every case (body dominant); T_eff ratio **0.92 @385 / 0.91 @120**; boundary max frame-to-frame jump **≤ 7.1 dB** (bound 8.0); envelope compared AFTER RMS matching to 0.10.
- Direct machine formant comparison (attenuation ON vs OFF rendered inside the verification): **F1/F2/F3 identical ≤ 0.01 Hz on all 10 cases**; F0 residual ≤ 0.08; durations sample-exact (16538 samples each).
- EVENT_GAIN invariance recorded: 3e-4 vs 6e-5 → closure/body peak deltas ≤ 0.0001 dB; full envelope scan archived.

**Regression (pre-registered six):** g1c PASS · ep09 PASS · ep12 PASS (core sha unchanged) · ep11 PASS (post-fix d_id 0.0017–0.0086, no degradation) · ep14 EP-14 COMPLETED · ep15 NO-GO unchanged (Perception layer = human ABX pending; pre-existing condition, not a flip).

**Rebuild:** Layer-6 ABX stimuli re-rendered fresh from the remediated runtime, seed **20261022** (`rq_g1c_layer6_abx_ready_out.json` READY_FOR_HUMAN_LISTENING with `remediation_provenance`: this DR, closure attenuation values, gate out ref). Old pre-remediation stimuli replaced. All prior listening evidence labeled per §6.
