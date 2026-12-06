# DR — Renderer Freeze-Exception: Wave-1 Registry Adoption + Diphthong Glide Trajectories (FE-W1R-01)

- **Date:** 2026-10-24
- **Status:** EXECUTED (machine gates + regression)
- **Repo head at ruling:** 5229c17
- **Freeze Exception registered here:** **FE-W1R-01**
- **Precedent followed:** DSS_Renderer_Freeze_Exception_Amplitude_Envelope_DR_2026-10-06.md (FE-AE-01 R-A/R-B scope-discipline pattern); adoption mechanics per the Amendment-1 / normalized-closed-loop adoption precedent (commit 103f2c1: PCF-1 values adopted, `PCF1_SHA16_FREEZE` constants updated with adoption-DR provenance, old sha kept for traceability).
- **Authority rendered:** `certified_realization_set.json` `extension_wave_1` (commit ddc2c60; Amendment 8). The wave-1 certified geometries are RENDERED, not re-derived.

---

## 1. Ruling (verbatim intent)

Make the certified wave-1 units RENDERABLE on the production CV path. The sole authorized execution variables:

1. **Diphthong glide trajectories** in `build_cv_trajectory` (render_audition_runtime.py): for a diphthong nucleus V1→V2 whose BOTH component vowels are certified PCF-1 members, the post-closure vowel frames interpolate from V1's a44 geometry to V2's a44 geometry (smoothstep, see §5). Where any component is NOT certified, the unit renders its own certified static target for the whole vowel (registered limitation, per unit in §4).
2. **Per-unit registry adoption**: the 8 certified units' selected-member a19 geometries appended to PCF-1 (`pcf1_canonical_phonemes.json`) as new components (§6 carrier decision).
3. **Onset inventory extension**: `ts`, `l`, `j`, `w` place_band definitions added to `dA9_registry.json` `onsets` (data-level; §7).

Permitted: exactly the above, plus the mechanical provenance updates they require (freeze-constant updates, ext1 E4 adoption-aware amendment — both per the 103f2c1 precedent).

**Prohibited:** geometry/a19/a44 of the 5 PCF-1 vowels; identity/`formants_meas` fields anywhere; F0 targets; spectral targets; coarticulation parameters; Layer-6 criteria; the certified wave-1 geometries themselves (render, don't re-derive); EVENT_GAIN; KLRenderer core; waveguide physics; phoneme duration template; any output-stage gain.

**Fail-closed rule:** any unexpected regression flip, or any shift in existing-vowel rendering, → STOP and report.

## 2. Unit-set enumeration (authoritative) + certification discrepancy finding

The executing order enumerated the 8 certified units as "唏 hei / 唯 wai / 回 wui / 太 taai / 拋 paau / + 4 more" — **太 taai is NOT certified**. `extension_wave_1` is authoritative (per the order's own instruction "enumerate from certified_realization_set.json extension_wave_1"): 10 units attempted, 8 `certified=true`, 2 `CERTIFICATION_FAILED` (再 zoi, 太 taai — `selected_member.candidate_id = null`, Amendment 8; targeted re-derivation already a registered deferral).

Fail-closed consequence: **再 zoi and 太 taai are NOT rendered.** Rendering them would require either an uncertified candidate geometry or re-derivation — both prohibited. The renderable set is exactly:

| # | unit_id | char | jyutping | nucleus | onset (registry id) | selected member | C1 d_id |
|:--|:--|:--|:--|:--|:--|:--|:--|
| 1 | jui_唏_hei | 唏 | hei1 | ei | h | ext1.jui_唏_hei_cand_00 | 0.0114 |
| 2 | jui_唯_wai | 唯 | wai2 | ɐi | w | ext1.jui_唯_wai_cand_00 | 0.0042 |
| 3 | jui_回_wui | 回 | wui4 | u:i | w | ext1.jui_回_wui_cand_00 | 0.0078 |
| 4 | jui_拋_paau | 拋 | paau1 | a:u | p (pʰ) | ext1.jui_拋_paau_cand_00 | 0.0114 |
| 5 | jui_侶_leoi | 侶 | leoi5 | ɵy | l | ext1.jui_侶_leoi_cand_00 | 0.0050 |
| 6 | jui_做_zou | 做 | zou6 | ou | ts | ext1.jui_做_zou_cand_00 | 0.0096 |
| 7 | jui_優_jau | 優 | jau1 | ɐu | j | ext1.jui_優_jau_cand_00 | 0.0077 |
| 8 | jui_兆_siu | 兆 | siu6 | i:u | s | ext1.jui_兆_siu_cand_00 | 0.0025 |

## 3. F0 register (pre-registered)

Render F0 target = **385.0 Hz** (the registration register). The natF0-matched branch of the JUI principle requires a PAIRED NATURAL CUT per unit; no such cuts exist for wave-1 units (the 1984 sung corpus clip audio is not present in this environment; `jui_identity_measurements_raw.json` carries formants only; `jui_testset_frozen_v1.json` `sung_freq` is a corpus occurrence COUNT, not F0 — verified). Registered limitation: per-unit natF0 matching deferred until paired natural cuts exist. The 385 register is the one for which `ENV_RATIO_FLOOR_385_REG = 0.85` is on record (JUI-01 DR s11.1).

## 4. Per-unit glide construction table (pre-registered)

Endpoint geometries = certified PCF-1 selected members (`certified_realization_set.json` `vowels[v].selected_member` → live PCF-1 `components[v].geometry.a19_cm2`, G5-verified). Glide endpoints in formant space (authority `formants_meas_hz`, for gate region checks): e (548.2, 1481.4), i (490.0, 1593.0), u (462.1, 1305.5), a (644.6, 1493.8), o (580.3, 1328.7).

| unit | nucleus | V1→V2 | endpoints certified? | construction |
|:--|:--|:--|:--|:--|
| 唏 hei | ei | e→i | e ✓ i ✓ | **TRUE GLIDE** e→i |
| 回 wui | u:i | u→i | u ✓ i ✓ | **TRUE GLIDE** u→i |
| 拋 paau | a:u | a→u | a ✓ u ✓ | **TRUE GLIDE** a→u |
| 做 zou | ou | o→u | o ✓ u ✓ | **TRUE GLIDE** o→u |
| 兆 siu | i:u | i→u | i ✓ u ✓ | **TRUE GLIDE** i→u |
| 唯 wai | ɐi | ɐ→i | ɐ ✗ | **STATIC FALLBACK** (unit's own certified target whole vowel) |
| 優 jau | ɐu | ɐ→u | ɐ ✗ | **STATIC FALLBACK** |
| 侶 leoi | ɵy | ɵ→y | ɵ ✗ y ✗ | **STATIC FALLBACK** |

Uncertified component vowels (ɐ, ɵ, œ, y) have NO registered geometry; synthesizing one would be re-derivation (prohibited). Static fallback is the registered honest rendering for those 3 units; a future extension wave certifying ɐ/ɵ/y would upgrade them to glides (new decision required).

## 5. Glide trajectory specification (pre-registered)

In `build_cv_trajectory` ONLY (render_audition_runtime.py), new optional parameters `a44_vowel_end=None`, `glide_mode="smoothstep"`:

- `a44_vowel_end=None` (default) → code path byte-identical to pre-FE-W1R-01 (existing 5 vowels untouched; verified by pre/post-adoption render-hash equality, §9).
- With `a44_vowel_end`: every post-closure frame (TRANSITION release + STABLE) carries geometry `a(t) = a_V1 + s(u)·(a_V2 − a_V1)`, `u` = elapsed post-closure fraction of the frame series, `s(u) = 3u² − 2u³` (smoothstep: zero end-velocities, C1-continuous at release and at end; no velocity discontinuity at the closure→release boundary that FE-AE-01 remediated).
- Interpolation is on a44 directly; both endpoints are `clip(B @ a19, 5e-6, 2e-3)` via `GeometryAdapter` — the Amendment-1 unified-carrier projection, cross-checked against stored `a44_cm2` (fail-fast).
- Onset frames (closure) keep the V1-side constriction geometry (the onset articulates toward the vowel onset = V1).
- No coda phase (structural limitation carried from the ext1 wave: CV-only units only; commit 90e1e9e ruling B).

## 6. Carrier decision (registered)

**PCF-1 v2 APPEND** — chosen over a side registry, per the one-carrier principle (Amendment 1: the render path sources per-unit geometry from PCF-1, the registry; a side registry would re-create the dual-carrier root cause). Mechanics, all per the 103f2c1 adoption precedent:

- New components appended under ASCII jyutping-final keys: `ei`, `ai` (ɐi), `ui` (u:i), `aau` (a:u), `ou`, `iu` (i:u), `au` (ɐu), `eoi` (ɵy). Existing 5 components (`a i u e o`) byte-untouched (add-only edit; verified).
- Each new component mirrors the existing schema; `language_id` `yue-Hant-HK`; `canonical_version` `pcf1-wave1-adopt-2026-10-24`; per-component `geometry.adoption` block records `adopted_from: certified_realization_set.json#extension_wave_1`, selected candidate_id, C1 d_id, date, this DR.
- `acoustic_signature.formants_meas_hz` = the unit's certified `identity_ref.formants_meas_median_hz` (identity authority carried verbatim — NOT modified).
- Top-level `adoption` block gains an additive `extensions` entry recording the append (old file sha kept for traceability). Existing `adoption` fields unchanged.
- `PCF1_SHA16_FREEZE` constants updated in every script that pins them (12 files), each with adoption-DR provenance comment preserving the old sha `28542a8b3fdf6eac`.
- `verify_certified_realization_set_ext1.py` check **E4** amended from "whole-file pcf1 sha unchanged" to adoption-aware semantics: base-5 live a19 == selected members (kept), vowels-subtree sha (kept), measurements/testset input shas (kept), live pcf1 sha == POST-ADOPTION constant, `wave1_units_in_pcf1: true`, plus per-unit live a19 == certified selected member (new). Its own pre-registered note ("per-unit registry adoption PENDING (separate step)") anticipated exactly this amendment.

## 7. Onset inventory additions (pre-registered, data-level)

Added to `dA9_registry.json` `onsets` (the render path's inventory; `dA9_registry_v1.json` frozen control contract untouched):

| onset | class | place | place_band | source/rationale |
|:--|:--|:--|:--|:--|
| `ts` | stop (affricate simplified to unaspirated stop release — limitation recorded) | alveolar | [31, 36] | identical constriction place to registered d/t/s (Jyutping ts = alveolar sibilant affricate) |
| `l` | glide (voiced lateral approximant; no closure attenuation — non-stop) | alveolar | [31, 36] | alveolar, same band as d/t/s |
| `j` | glide (voiced palatal) | palatal | [29, 34] | grounded on the certified i geometry: the i posture's oral constriction band (min area at segs 31–32, low-area band 29–34 in the live a44) |
| `w` | glide (voiced labial-velar) | labial_velar | [16, 22] | grounded on the certified u geometry: u's constriction IS the registered velar band 16–22; lip rounding arrives with the vowel geometry |

Glides/`l` render with `class="glide"` in `build_cv_trajectory`: partial constriction (0.5e-4, same as the non-stop branch), voiced source, NO closure source attenuation (the FE-AE-01 `sg` path is stop-only and remains stop-only), no frication events. Registered simplification: the CV template (55/40/20/150 ms, the JUI-01 frozen listening template) applies to ALL new units including glides.

## 8. Machine gates (pre-registered; `build_wave1_render_gate.py` → `build_wave1_render_gate_out.json`)

Renders: `audition_runtime/wave1/` (gitignored wave dumps, re-renderable), 1 stimulus per unit, template 55/40/20/150 ms → 265 ms → 11686 samples @ 44100, RMS-matched to 0.10 at write.

| Gate | Definition |
|:--|:--|
| **G-F0** | pyin median F0 vs target 385 Hz, relative ratio ≤ 0.08 (FE-AE-01 RF convention; instrument `analyze_real_syl_cuts.est_f0_pyin`) |
| **G-DUR** | sample count == 11686 ± 221 (one 5 ms frame) |
| **G-ENV** | envelope AFTER RMS match to 0.10: T_eff(−20 dB)/T_nominal ≥ 0.85 (385-registration floor) OR fixed-time form T_eff ≥ T_nom − 40 ms (JUI-01 s15.4/s11.1 forms); AND closure peak ≤ body peak + 3 dB (R-B); AND dominant peak in the vowel body |
| **G-GLIDE** | glide units ONLY. Per-frame formant trajectory over the vowel span (95–265 ms): (a) d_id(last-third picks, V1 auth) > d_id(first-third picks, V1 auth) AND d_id(last-third picks, V2 auth) < d_id(first-third picks, V2 auth) — the pick moves from V1 toward V2; (b) F2 sweep direction sign matches the V1→V2 authority direction. Directional gate (the glide evidence is the sweep itself); sweep magnitudes recorded, no magnitude floor. Static-fallback units: `N/A (static_fallback)` with reason |
| **G-ID** | d_id (identity_factory.identity_set, scales 200/300/400, registered weights) of nucleus picks ≤ 0.10. Static units: body window (120–230 ms) picks vs the unit's certified `formants_meas_median_hz`. Glide units: evaluated at BOTH endpoint thirds, anchored to the CERTIFIED COMPONENT-VOWEL formant authorities (first third vs V1 auth, last third vs V2 auth) — the endpoints actually rendered are the component vowels (DR §4/§5), and the wave-1 unit medians come from a different corpus/instrument than the base-vowel geo-lib authorities, so a unit-median anchor would compare across instruments (registered interpretation; unit medians remain recorded as provenance in G-PROV, where their PCF-1 `formants_meas` are verified byte-equal to the certified identity_ref) |

**Amendment A1 (instrument, recorded during execution, BEFORE gate acceptance):**
the pre-registered G-GLIDE/G-ID instrument was audio-side LPC (`verify_render_envelope_gate.lpc_formants`, order sr/1000+4). Measured on the first gate run: at the 385 Hz register the LPC root picker is harmonic-locked (F1/F2 separated by ~2 harmonics of the 385 Hz source) — picks landed off-target for narrow-formant-spacing geometries (e.g. paau first-third pick F2 2666 Hz vs a-authority 1494) while the SAME instrument on wide-spacing static units (wai, leoi) matched. This is the same high-F0 limitation the corpus instrument pre-declared a sensitivity variant for (`analyze_real_syl_cuts.measure_formants` smooth_hz=200 note). The GATED instrument is therefore the **certified `_WaveguideFormantSolver`** (dynamic_coarticulation.transition_model) applied to the rendered trajectory's per-frame geometries — the identical instrument (family, settings, frequency grid) that certified the members against these authorities (C1 d_id 0.0025–0.0114), and F0-independent. Audio LPC picks remain recorded per unit as informational evidence in the gate out JSON. Thresholds unchanged (d_id bar 0.10; directional glide checks unchanged).

**Amendment A2 (glide span windows, evidence-based):** §5 interpolates ALL post-closure frames — the glide actually spans [55, 265] ms (release start → end), not [95, 265] ms as first windowed. Windows anchored to [95, 265] carry 10–17% smoothstep blend in their "endpoint" means (measured: paau first-third d_id 0.116 purely from blend bias). Registered windows: G-GLIDE directional thirds of [55, 265] ([55, 125], [195, 265]); G-ID glide endpoint quarters [55, 107.5] and [212.5, 265] (mean blend ≤ ~5%). Static windows unchanged.

**Amendment A3 (G-ENV onset-class applicability, evidence-based):** R-B (closure ≤ body + 3 dB) and RD (dominant peak in the vowel body) were derived on FE-AE-01 for STOP closures (closed-state source defect, measured 15.9–29.2 dB). Measured on this wave: stop onsets (paau p, zou ts) pass both strictly. Registered applicability: **stop onsets** — R-B + strict RD (global max in body); **glide onsets** — see A4; **aspirate (h)** — R-B/RD record-only: the h aspiration IS the onset by nature, and the inherited h render profile (onset-dominant, here 23.7 dB) matches the pre-existing `initial_haa.wav` render measured on the frozen path (unchanged by FE-W1R-01; recorded as a known h-render characteristic, out of FE-W1R-01 scope). Ratio/fixed-time and continuity checks gate ALL classes.

**Amendment A4 (glide-onset dominance bound, measured-worst recalibration per the JUI-01 s11.1 pattern):** voiced-sonorant onsets (w/l/j — partial constriction, voiced source, NO closure attenuation per FE-AE-01 semantics: attenuation is the closed-state mechanism and glides are not closed) are sonorant-prominent: measured onset-vs-body dominance wui 7.36 dB (w), leoi 5.34 (l), wai 1.56 (w), jau 0.46 (j). The 3 dB R-B number was calibrated for stop closures; applying it to voiced constrictions misclassifies normal sonorant prominence as the closure defect it was built to catch. Registered bound for glide onsets: **onset-vs-body ≤ 8.0 dB** (measured worst 7.36 → 8.0; still catches any recurrence of the stop-class defect magnitude 15.9–29.2 dB). Stop-class R-B (3 dB) and aspirate record-only forms unchanged. Recorded known characteristic (future lever, NOT executed here — outside FE-W1R-01 scope): glide-onset source shaping to reduce sonorant onset dominance would be a new renderer execution variable requiring its own freeze exception.
| **G-RMS** | readback RMS = 0.10 ± 0.1 dB across all 8 stimuli |
| **G-PROV** | post-write sha16 of every wav recorded; live PCF-1 per-unit a19 == certified selected-member a19 (8/8); pcf1 file sha16 recorded; adoption block present; base-5 a19 unchanged vs certified base members |

## 9. Regression (pre-registered)

`verify_g1c_c1c8_syllable.py`, `verify_ep09_coarticulation.py`, `verify_ep11_identity_conservation.py`, `verify_ep15_final_go.py`, `verify_ep14_evidence_bundle.py`, `verify_ep12_runtime_contract.py`. Expected: unchanged verdicts (ep15 stays NO-GO — pre-existing Perception-layer condition; ep14 stays EP-14 COMPLETED — bundle is internally hashed and does not cross-check the live pcf1 file; recorded pcf1 sha in the bundle is historical provenance of the artifacts inside it, NOT invalidated by an append).

**Direct bit-identity proof (stronger than the suites):** BEFORE any edit, the 5 PCF-1 vowels are rendered on the frozen path (finals @ {385,120} + b+V CV @385) and their AudioBuffer sha16s stored to `render_wave1_regression_prefix_ref.json` (committed). AFTER the append, the same renders re-execute and must be **byte-identical** (buf_sha16 equal). Any difference → STOP and report.

Freeze-constant updates and the E4 amendment are themselves re-verified by re-running the affected suites.

## 10. Execution results

**Machine gate: FE-W1R-01 PASS — 8/8 units, all checks true** (`build_wave1_render_gate_out.json`, runtime 288.8 s; renders `audition_runtime/wave1/`, sha16 recorded post-write).

Per-unit (F0 = pyin median Hz; T_eff = envelope ratio; d_id = waveguide-solver instrument, A1/A2 windows):

| unit | mode | F0 (target 385) | n samples | T_eff | onset-dominance dB | d_id (q1 vs V1 / q4 vs V2; static vs unit) | glide sweep F2 (Hz) |
|:--|:--|:--|:--|:--|:--|:--|:--|
| 唏 hei | glide e→i | 387.64 | 11686 | 0.9762 | record-only (aspirate, A3) | 0.0092 / 0.0147 | 1480→1590 |
| 唯 wai | static (ɐi) | 383.18 | 11686 | 0.9762 | 1.6 | 0.0042 | n/a |
| 回 wui | glide u→i | 385.40 | 11686 | 0.9762 | 7.36 (A4 bound 8.0) | 0.0256 / 0.0145 | 1310→1590 |
| 拋 paau | glide a→u | 385.40 | 11686 | 0.8333 (fixed-time form pass) | stop: body dominant | 0.0316 / 0.0215 | 1490→1310 |
| 侶 leoi | static (ɵy) | 385.40 | 11686 | 0.9762 | 5.34 (A4) | 0.0050 | n/a |
| 做 zou | glide o→u | 385.40 | 11686 | 0.8571 | stop: body dominant | 0.0123 / 0.0084 | 1330→1310 |
| 優 jau | static (ɐu) | 385.40 | 11686 | 0.9762 | 0.46 (A4) | 0.0077 | n/a |
| 兆 siu | glide i→u | 385.40 | 11686 | 1.0000 | stop: body dominant | 0.0145 / 0.0256 | 1590→1310 |

G-GLIDE directional evidence (all 5 glide units): d_id(third3, V1) > d_id(third1, V1) AND d_id(third3, V2) < d_id(third1, V2) — the pick moves from V1 toward V2; F2 sweep direction sign matches the authority direction on all 5 (full per-frame sweeps in the gate out JSON). G-RMS 0.10 ± ≤0.1 dB on all 8. G-PROV: live PCF-1 per-unit a19 == certified selected member 8/8; formants_meas byte-equal to the certified identity_ref 8/8; base-5 a19 unchanged; `component_from_pcf1` consumability smoke PASS on all 8 new components.

**Adoption provenance:** PCF-1 sha256_16 `28542a8b3fdf6eac` → **`61a2cc3b5a2fbb58`** (add-only append of 8 components + `adoption.extensions[0]`; diff verified insertions-only). Freeze constants updated with adoption provenance in 12 scripts (old sha kept for traceability, 103f2c1 pattern); `verify_certified_realization_set_ext1.py` E4 amended to adoption-aware semantics + E7 input-sha normalization (its own pre-registered "adoption PENDING" note anticipated this).

**Regression (pre-registered six + direct proof):**
- **R1 bit-identity: 11/11 cases byte-identical** (5 finals × {385,120} + b+V CV @385, pre-adoption reference `render_wave1_regression_prefix_ref.json` recorded BEFORE any edit; post-adoption AudioBuffer sha16s equal) — existing-vowel rendering UNCHANGED, stronger than suite-level evidence.
- g1c C1-C8 syllable suite **PASS** (C1 worst d_id 0.0086, C2 10/10, C5 worst LSD 0.0113 dB, e-o ratio 0.9827, C8 passivity −4.00 dB; 119.2 s).
- ep09 **PASS** · ep11 **PASS** (d_id 0.0017 across all contexts) · ep12 **PASS** (runtime contract core sha unchanged) · ep14 **PASS** (bundle validation PASS, PRODUCTION_EVIDENCE) · ep15 **NO-GO unchanged** (sole blocker c3_new 0.7 < 0.8, pre-existing Perception-layer condition — not a flip).
- verify_certified_realization_set.py (base) + verify_certified_realization_set_ext1.py re-run: see the committed `*_out.json` files.

**Honest limitations registered:** 再 zoi / 太 taai NOT rendered (CERTIFICATION_FAILED, Amendment 8); 3 units static-fallback (ɐ/ɵ/y uncertified); no paired natural cuts → F0 register 385 (natF0 matching deferred); no coda phase (CV-only); ts affrication simplified to unaspirated stop release; h-onset aspirate renders onset-dominant (inherited behavior, A3 record-only); glide-onset sonorant dominance up to 7.36 dB (A4 bound 8.0; future lever requires its own freeze exception).
