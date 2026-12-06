# DSS Executable Object Class Description (Python reference runtime)

**Date:** 2026-10-04 · **Status:** Reference description (descriptive, not a new freeze) · **Code-accurate at:** `DSS_project` `2e7b1cd` (clean tree) · **Companion docs:** `DSS_CPP_Runtime_Object_Model_Freeze_and_Python_Alignment_Execution_Checklist_v1.0.md` (§2 freeze list, §3–§21 per-object prose), `docs/design/diagrams/DSS_V4_2_Executable_Object_Render_Flow.svg` (dataflow), `From_PhonemeComponent_to_Executable_Phoneme_Object.md` (concept evolution)

---

## 1. Purpose and scope

This document is the **class-level description of the executable objects** — the Python reference implementation of the V4.2 runtime object model. The C++ freeze checklist (§2) says *which* objects are frozen; this document says *what each class actually is in code*: its fields, its methods/protocol, the invariants it enforces, and what it is forbidden to do.

Authority note (per AGENTS.md order): the code and its gate evidence are authoritative over this prose. If they disagree, this doc must be corrected, not the code.

Two naming facts to avoid confusion:

- **"Component"** (`PhonemeComponent`, `phoneme_component.py`) and **"Primitive"** (`PhonemePrimitive`, `phoneme_primitive.py`) are *different layers*: a Primitive is the phonological definition of a sound (L1 knowledge, no corpus); a Component is the registry-grade identity atom built from measured geometry (geo-lib `a19/a44` + `formants_meas`).
- There are **two `AcousticStateRef` classes** with different field sets: the freeze-contract one (`runtime_contract.py`, with BW/Q) and the runtime instance-ref one (`dss_runtime.py`, with `identity_sha16`). They are not interchangeable; §9.5 explains why.

## 2. Object graph at a glance

```text
                 REGISTRY LAYER                EXECUTION LAYER                RUNTIME LAYER
                 ──────────────                ────────────────               ──────────────
PhonemePrimitive ──(P1-0 gates)──┐
                                 │
pcf1_canonical_phonemes.json ────┴─> PhonemeComponent (identity atom, frozen)
                                        │  registered in PhonemeComponentRegistry
                                        │  (ComponentValidator G01..D01 gates)
                                        ▼
                                 ExecutablePhoneme  <── ExecutionContext (F0, dur, energy,
                                        │                 register, style axes — never identity)
                                        │  initialize / plan / step / transition / validate
                                        ▼
                                 PhonemeState (S(t) frames)  ──merged──> PhonemeTrajectory
                                                                            │
DSSRuntime ───────────────────────────────────────────────────────────────── ▼
  (RuntimeContext · RuntimeState · Timeline · PhonemeInstance ·         Renderer (protocol)
   SpeakerProfile · AudioBuffer · Certification)                             │
                                                                     KLRenderer (kl44)
                                                                            │
                                                                            ▼
                                                                       AudioBuffer
                                                              (single continuous buffer)

Foundation freeze composite (language-agnostic, C++-expressible):
  PhonemeObject = IdentityState + GeometryState + AcousticStateRef
                  + SourceState + RealizationState        (runtime_contract.py, I1–I6)
```

Hard boundary enforced throughout: **Phoneme ↛ WAV**. Components produce *trajectories*; only the Renderer produces a *continuous* AudioBuffer.

---

## 3. Layer A — Foundation freeze contract (`runtime_contract.py`)

Schema `CONTRACT_SCHEMA = 1`, freeze tag `DSS_V4.2_Identity_Geometry_Foundation_2026-10-03`. All classes are frozen dataclasses (immutable, plain fields only — C++-expressible by construction). Gate: `verify_runtime_contract_freeze.py`.

### 3.1 `PhonemeObject`
The language-agnostic composite of "one executable phoneme object". Fields: `identity`, `geometry`, `acoustic`, `source`, `realization`, `contract_schema`. Method `sha16()` — canonical-JSON SHA-256[:16] over the whole object; this is the freeze identity of the composite. It is the *contract shape*, not a runtime participant: the Runtime graph below does not carry a `PhonemeObject`; it carries Components and refs.

### 3.2 `IdentityState`
What the phoneme **is**: `primitive_id`, `ipa`, `phoneme_class`, `identity_class`, optional `identity_sha16`. Forbidden fields (schema-enforced): `f0`, `harmonic_peak_*`, `waveform_*` — identity must not depend on harmonic-peak observability (invariant I4) nor carry F0 (I1's identity-side twin).

### 3.3 `GeometryState`
Articulatory carrier: `n_seg` (=44), `a44_m2`, optional `a19_m2`, `geometry_sha16`. Must **not** contain identity targets (`formants_meas`, `gt_f1`, …) — geometry realizes identity, it does not redefine it (I3).

### 3.4 `AcousticStateRef` (contract version)
Domain-A acoustic identity handle, F0-free: `f1_hz/f2_hz/f3_hz`, `bw1_hz`, `q1`, `env_sha16`. Forbidden: `f0_hz`, `f0_series` (I1). Full transfer-function state lives in `acoustic_state.AcousticState` (§4); this ref is the contract-side projection.

### 3.5 `SourceState`
Glottal/excitation realization parameters: `f0_hz`, `f0_series_hz`, `tension`, `airflow`, `omega`, `larynx_r`, `attack`, `voicing`, `noise_bias`. This is the first layer where F0 legally appears.

### 3.6 `RealizationState`
How it sounds at F0: `f0_hz`, `f0_t_ms`/`f0_t_hz` (time-varying F0), `alpha` (A12 residual budget), `register`, `renderer_id` (default `kl44`), `continuous=True`. May carry F0 freely (I2); must never redefine identity.

### 3.7 `check_invariants(obj)`
Returns the per-invariant PASS/FAIL verdict block `{I1..I6, PASS, phoneme_sha16, contract_schema, foundation_freeze}`:

| Invariant | Statement |
|:--|:--|
| I1 | AcousticState contains no instantaneous F0 |
| I2 | RealizationState may contain F0 / F0(t) |
| I3 | GeometryState does not redefine the frozen identity target |
| I4 | IdentityState does not depend on harmonic-peak observability |
| I5 | Phoneme ↛ WAV; continuous AudioBuffer only (structural at this layer) |
| I6 | P1 retarget CLOSED ≠ 19→44 approved (governance constant) |

---

## 4. Layer B — Continuous acoustic identity (`acoustic_state.py`)

Implements the F0-coverage architectural norm (Technical_Plan_for_F0_Coverage_80_to_700_Hz.md §8): *F0 shall not determine the representational resolution of phoneme identity.* Domain A (this layer) = "what this phoneme is"; Domain B (renderer) = "how it sounds at F0". Frozen constants: `F0_COVERAGE_HZ = (80, 700)`, `F0_SWEEP_GRID`, `F1_BASIN_TOL_HZ = 200`, analysis grid 80–8000 Hz @ 2 Hz.

### 4.1 `FormantState`
F0-independent formant vector: `f1_hz/f2_hz/f3_hz`, `bw1..bw3_hz`, `q1..q3`, `spacing_f2_f1_hz`, `spacing_f3_f2_hz`. Method `as_tuple()`.

### 4.2 `AcousticState`
The continuous identity carrier of a Component: `component_id`, `formant: FormantState`, coarse envelope `env_freqs_hz/env_db` (every 20 Hz — identity shape, not a waveform), `n_nodes` (=44), `geometry_sha16`, `source` (`fd_transfer`), `schema`.
Methods:
- `identity_invariants()` — the field set that must not change with F0/speaker/style (component_id, F1/F2/F3, F2−F1 spacing, geometry_sha16, n_nodes);
- `sha16()` — identity hash over exactly those invariants;
- `matches(other, f_tol_hz=1.0)` — same component_id + geometry_sha16 and F1/F2/F3 within tolerance.

### 4.3 Module functions
- `acoustic_state_from_geometry(component_id, a44_m2)` — Domain A derivation: FD-solver transfer H(f) (`tract.ref_fd_solver`) → dB envelope → **lowest-frequency local maxima** (true F1..F3 order, not peak-amplitude picking) with −3 dB bandwidths → Q factors → spacings. No F0 argument exists.
- `acoustic_state_from_pcf1(raw)` — builds it from a PCF-1 canonical entry (`geometry.a44_cm2`; the field name says cm2, values are m² — geo-lib convention).
- `gate_a_identity(state, gt_f1f2, ...)` — Gate A on Domain-A state: F1/F2 finite, F1/F2 within basin (200 Hz), invariants stable.

---

## 5. Layer C — Primitive layer (`phoneme_primitive.py`)

Executable phoneme primitives from phonological knowledge + minimal anchors; **no corpus required** (`CORPUS_REQUIRED_FOR_PRIMITIVES = False`). Data layers: L1 phonological definition (required), L2 minimal acoustic anchors (optional, bounds not training data), L3 contextual variation (deferred — large corpus territory). Gate: `verify_p1_0_primitive_gate.py`.

### 5.1 `PhonemePrimitive`
Frozen composite: `primitive_id`, `ipa`, `phoneme_class`, plus the five sub-states below and `language` (default `"yue"` — the L1 inventory is Cantonese), `schema`. Methods: `identity_invariants()` (id, IPA, place, manner, voicing, identity_class), `sha16()`, `to_json_dict()`.

### 5.2 `ArticulatoryState`
What the articulators do — identity-critical, F0-free: `place`, `manner`, `voicing`, `larynx` (modal/aspirated/constricted/breathy), `lips`, `tongue`, `velum` (raised=oral / lowered=nasal), `release` (none/aspirated/unreleased/burst), optional `a44_m2` area function.

### 5.3 `AcousticConstraint`
L2 anchors/bounds — not a statistical model, no F0 identity: optional `f1/f2/f3_anchor_hz`, `duration_ms_typ`, `burst_centroid_hz`, `aspiration_ms_typ`, `h1h2_db_typ`, `identity_class`.

### 5.4 `DurationModel` / `TransitionModel` / `ContextRules` / `ReferenceRealization`
- `DurationModel`: `min/typ/max_ms` (default 30/80/400).
- `TransitionModel`: coarticulation skeleton — `kind` (`none` | `linear_area`), `transition_ms` (real coarticulation is Level 3).
- `ContextRules`: `may_change` (F0, duration, energy, formant_trajectory, micro_timbre, transition_timing) vs `must_not_change` (phoneme_id, place, manner, identity_class) — the per-primitive version of the context permission model.
- `ReferenceRealization`: L2 provenance — calibration *evidence*, explicitly not ground truth and not the object.

### 5.5 Inventory + gates
`default_l1_inventory()` — 7 vowels (a/i/u/e/ɔ/œ/y with geo-lib F1/F2/F3 anchors) + Cantonese 20-initial set (stops incl. aspirated pairs, fricatives, nasals, lateral, approximants) as plain dicts; `build_primitive()`/`load_inventory()` construct the objects.
`p1_0_gates()` — P1-0.1 identity, P1-0.2 articulatory validity, P1-0.3 acoustic-anchor validity (vowels need F1<F2), P1-0.4 executable realization (PENDING_GEOMETRY allowed for L1+L2-only vowels), P1-0.5 reproducibility (deterministic sha16). `p1_0_suite()` runs all. Hard rule carried here: **5-vowel GREEN ≠ 19→44 authorized**.

---

## 6. Layer D — Component + three contracts (`phoneme_component.py`)

C0.1 schema — frozen data + contract layer, **no NN**. Standing basis: D3 (`F_representation ≠ ∅`; renderer not subset of identity; `h_P13 ≠ h_peak`), so *Component validity ≠ Renderer certification*.

### 6.1 Frozen constants
`GEOMETRY_CONTRACT` ("D6/D7 19-node B-spline → GeometryAdapter 44-seg"), `N_A19=19`, `N_A44=44`, `MIN_AREA_CM2=0.3e-4`, `A12_ALPHA_MAX=0.3`, `IDENTITY_SAFE_ALPHA_OBS=0.1`, `IDENTITY_AUTHORITY="geo-lib"`, `FORBIDDEN_IDENTITY_AUTHORITY="CoreArtic conditional-mean targets"`, `RENDERER_BACKENDS` frozenset, `PHONEME_CLASSES` frozenset, `COMPONENT_ID_RE` = `^(ns)::(phoneme)::(version)$`, D3 standing-state dict, `ACCEPTANCE_PRINCIPLE` (optimization proxy ≠ physical observable ≠ perceptual acceptance; IG-3 judges only, FAIL → ABORT).

### 6.2 Specs (all frozen dataclasses)
- `IdentitySpec` — `language`, `phoneme`, `phoneme_class`, `features`, `authority` (geo-lib), `forbidden_authority`, `coreartic_role="estimator_only"`. Language identity, not speaker texture.
- `PhysicalSpec` — `contract`, `a19_cm2`, `a44_cm2`, `source`, `formants_meas_hz {F1,F2,F3}` (the identity authority), `relative_targets`, `n_windows`, `nodes=44`.
- `ArticulationSpec` — the constraints realization must satisfy: `min_area_cm2`, `passivity`, `valid_f0_range=(80,700)` (2026-10-03 singing coverage freeze), `f0_phase1_grid` (10 points 100–700), `a12_alpha_max=0.3`, `identity_safe_alpha_obs=0.1`, and the **context permission model** `context_may_change` vs `context_must_not_change` (phoneme_id / canonical_identity_class / fundamental_acoustic_identity / articulation_constraints).
- `RendererBinding` — one realization backend bound to the component (`backend` ∈ RENDERER_BACKENDS, `status`: unbound|bound|certified|conditional|fail, `role="realization_only"`). A component may have many.
- `ObservationContext` / `Observation` — D3-R0.2 regime-aware measurement: every observable is measured *under a declared regime* (F0, signal_regime, harmonic_spacing, expected_resolution, alpha, register); never a bare `get_f1(audio)`. `Observation` adds `contract_id`, `values`, `identifiable`, `grade` (diagnostic|acoustic|production).
- `CertificationCell` / `CertificationReport` — per-test cells (PASS|CONDITIONAL|FAIL|OBSERVABLE-LIMITED|NOT_CERTIFIED) rolled into a per (renderer, component) report with `identity_preservation` / `geometry_compatibility` / `speaker_adaptation` — never a bare PASS/FAIL of the Component.

### 6.3 Contract classes (pluggable, `evaluate()`/`validate()`/`explain()`)
- `IdentityContract` (base) — "which phoneme is this?", above the Renderer. Implementations:
  - `P13IdentityContract` — soft-centroid/P1.3 family, `grade=diagnostic`, F1/F2 basin check (training-proxy only, never production acceptance);
  - `PeakIdentityContract` — h_peak family (A5/env_formants), `grade=acoustic`, F1(a) > F1(i), F1(a) > F1(u) order check;
  - `IG3SignatureContract` — post-render signature vs `formants_meas` within tolerance + R1 order, `grade=production`, **judges only** (IG-3).
- `PhysicalContract` — geometry/articulation constraints: G01 a19=19/a44=44, G02 min-area floor, G03 passivity + F0-range sanity, G04 state-level F0-in-range + area-floor (when a state is supplied).
- `RealizationContract` — "does Renderer R preserve Component identity?": folds a test matrix into a `CertificationReport`; different renderers may earn different certifications.
- Registry of contracts: `CONTRACT_BY_ID` (+ `A5PeakContract` alias), `get_identity_contract(name)`.

### 6.4 Protocols
`Observable.measure(audio, context) -> Observation`; `Renderer.render(component, state)` (component-layer protocol; the runtime-layer protocol in §9.6 supersedes it on the execution path).

### 6.5 `PhonemeComponent` (frozen)
The identity atom: `component_id` (ns::phoneme::version), `identity`, `physical`, `articulation`, `identity_contract`, `physical_contract`, `renderer_bindings`, `version`, `speaker_id` (default canonical), `identity_gates=("G1-A","G1-B","G1-C")`, `realization_contract`, `provenance`. Properties `phoneme`, `language`; `to_json_dict()` serializes contract *objects* as their ids. No NN fields anywhere in this layer.

### 6.6 `ComponentState` + `instantiate()`
`ComponentState` — the physical realization source state: `component_id`, `geometry` (a44 tuple), `f0`, `duration_ms`, optional `control` map, `alpha`, `note`. Still no audio, no NN.
`instantiate(component, f0, duration_ms, alpha)` — the **gated constructor**: raises on F0 outside `valid_f0_range` (80–700), non-positive duration, `alpha` above the A12 cap, or geometry below the min-area floor. This is where the singing-coverage and A12 hard locks are mechanically enforced at object creation.

### 6.7 Loaders
`component_from_pcf1(raw, identity_contract=None)` — wraps a PCF-1 canonical package entry into a `PhonemeComponent` (P13 contract by default); numbers come from evidence, never re-derived.

---

## 7. Layer E — Registry (`phoneme_registry.py`)

Division of labor (module docstring, normative): Registry = "which phonemes exist"; Component = "what this phoneme is"; Renderer = "how it sounds"; Trajectory = "how it enters continuous speech".

### 7.1 `RegistrationResult`
`component_id`, `ok`, `gates[]` (`{name, ok, detail}`), convenience `n_pass`/`n_total`.

### 7.2 `PhonemeComponentRegistry`
In-memory registry with **mandatory registration validation** — nothing becomes REGISTERED without passing the validator. Constructor takes `language` (default `cmn-Hans`). Methods:
- `register(component, validator=None)` — validates via `ComponentValidator`, appends to the registration log (kept even for failures = negative evidence), enforces unique `component_id`, indexes by id and by bare phoneme;
- `get(phoneme, language=None, version=None)` — resolves candidates, filters, returns the **latest registered** by stable insertion order (default resolution rule);
- `get_by_id`, `resolve(language, phonemes)` (sequence → components), `list`, `list_ids`, `registration_log`.

### 7.3 `ComponentValidator`
Registration-time gates, all required before REGISTERED:

| Gate | Checks |
|:--|:--|
| COMPONENT-G01 | a19=19 & a44=44, finite, positive |
| COMPONENT-G02 | a44 ≥ min-area floor |
| COMPONENT-G03 | passivity + valid F0 range (0 < lo < hi) |
| COMPONENT-I01 | authority=geo-lib, forbidden_authority recorded, identity contract present, F1 ∈ [50,1500], F2 ∈ [200,4000] |
| COMPONENT-P01 | `PhysicalContract.evaluate` PASS |
| COMPONENT-R01 | every renderer binding's backend ∈ RENDERER_BACKENDS |
| COMPONENT-V01 | component_id matches ns::phoneme::version and phoneme field agrees |
| COMPONENT-C01 | context model: `phoneme_id` must-not-change, `F0` may-change, sets disjoint |
| COMPONENT-D01 | identity + physical + realization contracts present, ≥1 renderer binding |

---

## 8. Layer F — Execution / PCA-3 (`phoneme_executable.py`)

**The Component is not a mini-renderer.** It generates *trajectory state*; the Renderer makes audio. Hard rules (module docstring, normative): Component NEVER outputs WAV; `execute()` returns a trajectory only; F0/speaker/register change the ExecutionContext, never `component_id`; vibrato/emotion live on trajectory/context, not identity; continuous state — no per-phoneme wav concat.

### 8.1 `Phase` (enum)
`ONSET` → `STABLE` → `TRANSITION` → `OFFSET`.

### 8.2 `ExecutionContext`
"How to articulate **now** — not identity": `f0` (required), `duration_ms` (default 200), `energy` (0.8), `register` (modal|falsetto|chest|head), `speaker_id`, `alpha` (A12 residual budget), `context_left/context_right` (neighbor phonemes), and the **style axes — trajectory-owned, never Component fields**: `vibrato_rate_hz`, `vibrato_depth_cents`, `breath`, `note` (musical score binding map).

### 8.3 `PhonemeState`
Instantaneous state S(t): `component_id`, `phase`, `t_ms`, `geometry` (a44), `f0`, `energy`, optional `articulation` (low-D articulator coords), `source` (voiced|fricated|silence|mixed), `alpha`, `register`. `with_updates(**kw)` returns a new state (functional update — states are replaced, not mutated in place by the component).

### 8.4 `PhonemeTrajectory`
The Renderer's input — not WAV: `component_id` (or `a->b` for transitions), `duration_ms`, `frames: List[PhonemeState]`, the governing `context`, `kind` (steady|transition), `meta` map. Methods: `geometry_series()` → (T, N) array, `f0_series()`, `phase_timeline()` (merged phase runs as `(phase, t0, t1)`).

### 8.5 `ExecutablePhoneme`
Component wrapped as the executable articulation unit. Constructor: `component`, `frame_ms=10.0`, `onset_frac=offset_frac=0.15`, internal `PhysicalContract`. Protocol (the five-method API the C++ freeze inherits):

| Method | Semantics |
|:--|:--|
| `initialize(context)` → PhonemeState | validate context, `instantiate()` geometry, state at t=0 / ONSET |
| `plan(duration_ms, context)` → PhonemeTrajectory | steady hold: ONSET (energy ramp-up) → STABLE (full energy, geometry held) → OFFSET (ramp-down), frame grid `duration/frame_ms` |
| `step(state, dt_ms, context)` → PhonemeState | advance within a phase; geometry held; F0/energy/alpha/register pulled from context |
| `transition(next, state, context, duration_ms=None)` → PhonemeTrajectory | coarticulation C_i→C_j: smoothstep (u²(3−2u)) interpolation between the two a44 geometry vectors; identity of both components untouched — contextual deviation moves the trajectory, never the identity |
| `validate(state)` → contract result | PhysicalContract + state-F0-in-range |

`execute(context)` = primary API = `plan(context.duration_ms, context)`.
Context gate `_check_context`: F0 must be inside the component's `valid_f0_range` (80–700 coverage) and `alpha ≤ a12_alpha_max`, else `ValueError` — same locks as `instantiate()`, enforced per call.

### 8.6 `plan_sequence(units, contexts, transition_ms=60)`
Word-level composition helper: per phoneme `plan()` + inter-phoneme `transition()` with neighbor phonemes recorded in `context_left/right`. Still no wav — output is a list of trajectories.

---

## 9. Layer G — Runtime / PCA-R (`dss_runtime.py`)

Language-agnostic Runtime object model; Runtime-Model-First → Python reference → verification → C++ later. Schema matrix (`RUNTIME/COMPONENT/TRAJECTORY/RENDERER_API/OBSERVABLE/CERTIFICATION_SCHEMA = 1`). **Forbidden in Core** (plugin/adapter only): LLM, GAN, specific NN, KAN, DSP backend, GPU, vocoder, framework.

### 9.1 `RuntimeContext` (frozen)
Read-only environment for a run — **not mutable audio state**: `sample_rate` (44100), `audio_format` ("f32_mono"), `target_language`, `speaker_id`, `style_id`, `renderer_id` ("kl44"), `f0_regime`, `random_seed`, `certification_policy` ("IG-3_judges_only"). Contrast with RuntimeState: *configuration vs progress*.

### 9.2 `ContinuityState` / `RuntimeState`
- `ContinuityState` — the cross-call continuity ledger: `oscillator_phase`, `source_phase`, `filter_memory`, `energy`, `f0`, `articulation`, `last_component_id`, `last_t_ms`.
- `RuntimeState` — where the run has reached, **not configuration**: `current_time_ms`, `current_frame`, `global_f0/global_energy`, and state maps (`phrase_state`, `speaker_state`, `source_state`, `filter_state`, `renderer_state`), `articulation_state`, embedded `continuity`. `snapshot()/restore()` round-trip it (§40 snapshot/restore basis).

### 9.3 `Timeline`
Unified global ms timeline — every layer maps here: `add(t_ms, kind, ref, **meta)` and `span(kind)`; `duration_ms` tracks the max.

### 9.4 `PhonemeInstance`
Registry component + instance identity **on the timeline** — the Registry/Instance separation (checklist §23) made concrete: `instance_id`, `component_id`, `phoneme`, `start_ms`, `duration_ms`, `execution` (per-instance context dict), `acoustic: AcousticStateRef` (runtime ref).

### 9.5 `AcousticStateRef` (runtime version)
Domain-A identity handle the Runtime graph carries so C++ can own the same fields: `component_id`, `f1/f2/f3_hz`, `geometry_sha16`, `identity_sha16`. Deliberately narrower than the full `AcousticState` (no BW/Q/envelope here) and different from the contract-layer ref (§3.4) which carries BW/Q instead of identity hash.

### 9.6 `Renderer` protocol + `NullRenderer`
`prepare(ctx, state)` / `render(trajectory, ctx, state) -> AudioBuffer` / `finalize()`. Not the identity authority. `NullRenderer` is the skeleton renderer: silence of correct length, for object-model tests.

### 9.7 `AudioBuffer`
Continuous audio only — never a concat of isolated phoneme wavs: `sample_rate`, `data` (f32 mono), `channels`; `append()` (concatenates into the single continuous buffer), `duration_s()`, `sha16()` (content hash — the golden-test handle).

### 9.8 `SpeakerProfile`
Speaker realization style: `speaker_id`, `formant_offsets`, `spectral_tilt`, `breathiness`, `vibrato_style`; carries its own permission model — `may_change` (tilt, loudness, breath, vibrato, formant_offset) vs `must_not_change` (**phoneme_id, canonical_identity_class**). Identity rewrite via speaker profile is forbidden.

### 9.9 `Certification`
`name`, `status`, `detail` — attached to the runtime via `DSSRuntime.certify()`.

### 9.10 Linguistic composition (skeleton objects)
`Syllable` (`onset/nucleus/coda/tone`, start/duration, `instances` → instance ids), `Word` (`syllables`), `Sentence` (`words`), `SingingNote` (`note_id`, `pitch`, `start_ms/duration_ms`, `velocity`, `lyric`, `phoneme_allocation`). Pure structure; they group PhonemeInstances on the Timeline — they never concatenate audio.

### 9.11 `DSSRuntime`
Lifecycle controller: `initialize(ctx)` → `load_plan(plan)` → `prepare()` → `step(dt)` / `render(...)` → `finalize()`. Holds ctx/state/timeline/buffer/renderer + the instance/syllable/word/sentence/note tables + speaker + certifications. `prepare()` materializes plan items (`kind`: phoneme|syllable|word|sentence|note) into the tables and Timeline events; `render()` delegates to the renderer with a trajectory and appends the returned audio to the single `AudioBuffer` (trajectory-less calls append silence of the requested length); `snapshot()/restore()` cover state + timeline; `certify()` records gate outcomes. It implements **no phoneme physics, no neural renderer, no LLM**.

### 9.12 `continuity_gates(trajectory)`
CONT-gate checks on a trajectory: CONT-04 F0 continuity (Δ ≤ 50 Hz/frame), CONT-06 articulation continuity (‖Δa44‖ < 5e-4), CONT-05 energy continuity (Δ ≤ 0.5/frame), CONT-01 phase-label continuity (trivially true in the current planner).

---

## 10. Layer H — Renderer (`kl_renderer.py`)

`KLRenderer` implements the `dss_runtime.Renderer` protocol exactly (`renderer_id="kl44"`). Hard rules: input is a PhonemeTrajectory (never a phoneme wav); output is one continuous AudioBuffer; it does not define identity; DSP backends (LF source, waveguide) stay behind this plugin boundary.

- **`DEFAULT_PARAMS`** — calibrated realization-only knobs, never geo-lib a44/formants_meas: `loss_alpha=0.15`, `r_lip=−0.95`, `a_glottis=8e-6`, and the **F0-regime aspiration map** `noise_beta_120=−4.4`, `noise_beta_350=−2.3` (DR DSS_Renderer_Production_Aspiration_DR_2026-10-04 §5 rev 2; flat β=−1.0 overshot at 120 Hz — aspiration requirement is F0-dependent).
- Constructor: `params` overrides, `lf_controls` (tension 0.5, airflow 0.4, omega 0.5, larynx_r 0.5, attack 0.3), lazy `_wg: TractWaveguide`.
- `_noise_bias(f0)` — linear interpolation between the two calibrated anchors, clamped to [120, 500] Hz; optional flat `params["noise_bias"]` override for diagnostic sweeps.
- `render(trajectory, ctx, state)` — the realization path:
  1. trajectory → geometry series (T×44) + F0 series;
  2. continuous LF source: `lf_flow` at median F0, or **phase-continuous** `lf_flow_f0t` when F0 varies (or `meta["f0_t_hz"]` supplied) — LF phase continuity is a D-A9 render-chain fix;
  3. resample glottal flow to the waveguide lattice rate (`GLOTTAL_GAIN`);
  4. expand frame geometries to lattice length (linear inter-frame interpolation, floor 0.3e-4 m²) and run `wg.forward_varying` (lattice update every 64 samples; optional `event_source`/`event_node` from `meta` for consonant bursts);
  5. resample pressure to `ctx.sample_rate`, peak-normalize to 0.8;
  6. append to one AudioBuffer; write continuity bookkeeping into `RuntimeState` (f0, energy, last_component_id) — state, not configuration.
- `finalize()` drops the waveguide. `smoke()` (module main) is the object-model smoke: PCF-1 /a/ → Component → ExecutablePhoneme → trajectory → KLRenderer → AudioBuffer sanity.

**RendererState note (checklist §20):** there is no separate `RendererState` class in code. The freeze concept is realized as (a) `RuntimeState.renderer_state` map + `ContinuityState` for cross-call continuity and (b) renderer-internal state (`KLRenderer._wg`, params, lf_controls) behind the plugin boundary. When C++ ABI freezing reaches the Renderer (checklist §46 — Renderer migrates last, via adapter), this must either stay implicit or be promoted to an explicit class.

---

## 11. Cross-cutting invariants (who enforces what)

| Invariant / lock | Enforced by |
|:--|:--|
| I1 AcousticState F0-free | `runtime_contract.check_invariants` (schema: forbidden fields on `AcousticStateRef`) |
| I2 Realization may carry F0 | same (presence legal) |
| I3 Geometry ≠ identity authority | same (forbidden fields on `GeometryState`) |
| I4 Identity ≠ harmonic peaks | same (forbidden fields on `IdentityState`) |
| I5 Phoneme ↛ WAV | structural: components emit trajectories; `AudioBuffer` append-only continuous; planner APIs have no wav return |
| F0 ∈ 80–700 Hz coverage | `ArticulationSpec.valid_f0_range` → `instantiate()`, `ExecutablePhoneme._check_context`, PhysicalContract G04 |
| A12 α ≤ 0.3 (obs-safe 0.1) | `ArticulationSpec` → `instantiate()`, `_check_context` |
| Min area 0.3e-4 m² | `instantiate()`, COMPONENT-G02, PhysicalContract G02, KL render clip |
| component_id = ns::phoneme::version | `COMPONENT_ID_RE` → COMPONENT-V01 |
| Registry/Instance separation | `PhonemeComponentRegistry` (shared frozen components) vs `PhonemeInstance` (timeline identity) |
| State ≠ Configuration | `RuntimeContext` (frozen) vs `RuntimeState` (mutable, snapshot/restore) |
| Speaker/style cannot rewrite identity | `SpeakerProfile.must_not_change`, `ExecutionContext` ownership of F0/style, `context_must_not_change` |
| Identity sha16s | `PhonemeObject.sha16`, `AcousticState.sha16` (identity invariants), `PhonemePrimitive.sha16`, `AudioBuffer.sha16` (content) |

## 12. Checklist §2 core-object freeze ↔ code mapping

| Checklist object | Code realization |
|:--|:--|
| Runtime | `DSSRuntime` |
| RuntimeContext | `dss_runtime.RuntimeContext` |
| RuntimeState | `dss_runtime.RuntimeState` (+ `ContinuityState`) |
| Timeline | `dss_runtime.Timeline` |
| PhonemeComponent | `phoneme_component.PhonemeComponent` |
| PhonemeInstance | `dss_runtime.PhonemeInstance` |
| ExecutionContext | `phoneme_executable.ExecutionContext` |
| PhonemeState | `phoneme_executable.PhonemeState` |
| Trajectory | `phoneme_executable.PhonemeTrajectory` |
| Syllable / Word / Sentence / SingingNote | `dss_runtime` dataclasses (§9.10) |
| Renderer | `dss_runtime.Renderer` protocol; concrete: `kl_renderer.KLRenderer`, `NullRenderer` |
| RendererState | **no dedicated class** — `RuntimeState.renderer_state` + `ContinuityState` + renderer internals (§10 note) |
| SpeakerProfile | `dss_runtime.SpeakerProfile` |
| AudioBuffer | `dss_runtime.AudioBuffer` |
| Certification | `dss_runtime.Certification` |

Objects outside Core by design (adapter/plugin only): LLM, GAN, NN architectures, KAN, DSP backends (LF source, `TractWaveguide`), GPU, vocoders — the KLRenderer is itself the adapter that keeps the waveguide/LF behind the Core boundary.

## 13. Gates covering these classes

| Gate / script | Covers |
|:--|:--|
| `verify_runtime_contract_freeze.py` | Layer A PhonemeObject + I1–I6 |
| `verify_p1_0_primitive_gate.py` | Layer C primitives (P1-0.1–0.5) |
| `verify_pca3_executable.py` | Layer F execution protocol, transitions, context gates |
| `verify_pca_r.py` | Layer G runtime object model |
| `kl_renderer.py` (smoke main) | Layers F→H end-to-end object path |
| `render_audition_runtime.py` | Primitive→Trajectory→time-varying KLRenderer audition path |

Evidence JSONs for these live next to the scripts in `DSS_project/` (evidence chain rule); this document adds no new gate and changes no threshold.
