# DSS TransitionModel — Geometry-Derived Formant Path DR v1 (2026-10-05)

**Date:** 2026-10-05  
**Status:** **ADOPTED FOR IMPLEMENTATION** (sanctioned architecture change, ordered by the principal 2026-10-05)  
**Phase:** EP-09 (TransitionModel) + EP-11 (composition stages)  
**Depends on:** EP-06 H_ref freeze (`reference_acoustic`), EP-07 waveguide/KL same-family instrument, EP-09 v1 gates, EP-11 observation stages, EP-12 runtime contract  
**Supersedes (partial):** TransitionModel-v1-smoothstep **formant path only** — the smoothstep geometry path, plan_cv/vc/cvc/ccv signatures, and the identity rule are retained  
**PCF-1 status:** FROZEN / UNMODIFIED (`pcf1_canonical_phonemes.json` sha256_16 `24ed41de6c78323a`)  
**Source finding:** SS12 audit (2026-10-05): "TransitionModel formant path is a cosmetic linear blend not derived from geometry"

---

## 1. Decision

TransitionModel is bumped to **`TransitionModel-v2-geometry-derived`**. The planned
formant trajectory F1/F2/F3(t) is no longer an independent linear blend of endpoint
formants; it is **derived from the planned geometry** by evaluating each trajectory
geometry frame through the **same-family physics instrument EP-11 uses for its real
observation stages**:

```text
geometry frame g(s)  ──►  TractWaveguide impulse H(f)  ──►  envelope-maxima
(44-seg a44, m²)         (8192 samples, float64,        formant picker (n=3)
                          rfft → interp on the
                          80–8000 Hz / 10 Hz grid)
```

- Default mode: **`geometry_derived`** (v2).
- Legacy mode: **`linear_blend`** — the v1 formant path `(1-s)·fa + s·fb` including the
  `_consonant_locus` fake formant scale factors (0.85/1.10/…) — is kept behind an
  explicit `TransitionModel(mode="linear_blend")` flag **for A/B comparison only**.
  No gate uses it by default.
- The **geometry path is unchanged**: `g(s) = (1-s)·ga + s·gb` with smoothstep timing
  (`s = smoothstep(u)`), same as v1.

## 2. Motivation (SS12 finding)

In v1, the formant path `f(s) = (1-s)·fa + s·fb` is mathematically independent of the
geometry path: it interpolates the *declared* endpoint formants directly, so the
"trajectory" carries no physics. Consequently:

1. The EP-09 endpoint-identity gate was vacuous (endpoint formants equal the registered
   targets **by construction** — plan echo; repaired 2026-10-05 with an explicit caveat).
2. The EP-11 composition stages (Syllable_CVC_nucleus / Word_CV_end / Sentence_last_V)
   were BY_CONSTRUCTION assertions, and the composition bar `d_id ≤ 0.35` existed as
   metadata only.
3. `_consonant_locus` scaled formants by ad-hoc factors (0.85/1.10/…) — fake physics.

v2 makes the formant path a **measured consequence of the planned articulation**.

## 3. Identity authority clarification (PCF-1) — READ THIS FIRST

v2 is **EXECUTE-side realization planning**, NOT identity definition or inference.

- The identity authority **remains `formants_meas`** (PCF-1, frozen). The solver-derived
  formants are *realizations of the planned geometry along the trajectory* — they are
  what the planned articulation would resonate at, frame by frame.
- **Geometry does not redefine identity** (runtime contract I3). The endpoint identity
  block keeps the registered `formants_meas` as the *declared* identity; the new
  `endpoint_measured` fields record what the solver derives from the endpoint geometry,
  and the **gates** measure the distance between the two. A large distance would be a
  **geometry/identity inconsistency finding**, never a silent retarget of identity.
- `dynamic_coarticulation` MUST NOT import `reference_acoustic` or `identity_factory`
  (EP-12 forbidden scan). Therefore:
  - The waveguide instrument is invoked through the **runtime EXECUTE-side physics
    module** `tract.waveguide.TractWaveguide` (an allowed runtime import), with settings
    bit-matched to `reference_acoustic.h_family.waveguide_H` as called by EP-11's
    `H_wg_live` observation stage — so numbers are directly comparable.
  - The envelope-maxima formant picker is a **verbatim mirror** of
    `reference_acoustic.solver._formants` called with `n=3`, exactly as EP-11's
    `_obs_from_H` does (documented, mechanically checked to stay in sync by the shared
    gate numbers: the v2 vowel-endpoint d_id MUST equal the EP-11 `H_wg_live` d_id for
    the same vowel geometry, since it is the same solver on the same geometry/grid).
  - The `d_id` comparison against the registered identity is computed at **gate level**
    (verify_ep09 / verify_ep11), which legitimately import `identity_factory`.

## 4. Design

### 4.1 Per-frame solver evaluation

For every planned geometry frame `g_i` (i = 0…n-1):

1. `H(f)` via `TractWaveguide.impulse_response` with **unit impulse at the glottis,
   n_samples = 8192, float64** — identical to `h_family.waveguide_H(a44, freqs)`
   defaults.
2. Magnitude interpolated onto the reference frequency grid
   `np.arange(80.0, 8000.0 + 0.5·10.0, 10.0)` — identical to
   `ReferenceAcousticSolver().freqs` used by EP-11.
3. `db = 20·log10(|H| + 1e-12)`; formants = first 3 envelope-maxima peaks
   (`_formants(freqs, db, n=3)` mirror — same 1.0 dB local prominence rule, same ±5
   sample window).
4. Frames with fewer than 3 detectable peaks (expected only at near-closed frames) get
   **null formants (NaN)**.

### 4.2 Closure frames and coverage

At closure the tube is nearly closed; formant detection may fail. Frames with no
detectable formants are recorded as null and **excluded from the continuity gates**.
The **coverage fraction** (detected frames / total frames) is recorded per trajectory
and aggregated — informational, not gated. The gate set is: vowel-side endpoint
detected + continuity holds over detected consecutive frames.

### 4.3 Performance and determinism

- Single-frame cost ≈ 0.06 s batched (0.57 s single). EP-09 has ~60 trajectories ×
  ~9–16 frames; evaluation is **batched over the unique geometry frames of each plan
  call** (one `TractWaveguide.forward` call per plan), with an instance-level
  **cache keyed by the exact geometry float tuple** (closure/consonant/vowel geometries
  repeat across F0 and contexts). Cache hits are bit-identical to fresh evaluation
  (verified: batched vs single impulse responses are bit-identical), so determinism
  does not depend on call order or cache state.
- v2-F0-INVARIANCE is structural (I1): the planned geometry path is F0-free
  (`f0_hz` never enters `g(s)`), so the solver-derived formant path is bit-identical
  at 120 Hz and 385 Hz.

### 4.4 `_consonant_locus` (v2)

- The **geometry constriction construction stays** (labial → last segment ≤ 1.2e-4 m²;
  alveolar → seg 28 ≤ 1.5e-4; velar → seg 12 ≤ 1.5e-4).
- The **fake formant scale factors are dropped from the v2 formant path**: consonant
  formants come from the solver on the constriction geometry (or null if undetectable).
  In `linear_blend` mode the v1 scaled factors are retained verbatim for A/B.

### 4.5 Output schema deltas

- `TransitionTrajectory.F1/F2/F3`: solver-derived values; NaN where undetected.
- `endpoint_identity.A/B`: registered `formants_meas` kept (declared identity);
  new `endpoint_measured` (solver-derived from the endpoint geometry, null if
  undetected); `mode` recorded. The d_id of `endpoint_measured` vs `formants_meas`
  is computed in the gate scripts, not in the model.
- `trajectory_metrics`: `max_frame_jump_hz` computed over **detected consecutive
  frames only** (nulls excluded); new `formant_coverage` fraction and
  `n_frames_detected`.

## 5. Pre-registered acceptance matrix (registered BEFORE running the v2 suite)

| Gate | Definition | Bar |
|:--|:--|:--|
| **v2-ENDPOINT** | Vowel-side endpoint formants (solver-derived) vs registered `formants_meas`, `d_id` with EP-11 scales (200/300/400 Hz) | **≤ 0.8** (same bar as EP-11 observation stages). Vowel-side endpoint must be *detected*; undetected ⇒ gate FAIL (fail-closed). |
| **v2-CONTINUITY** | No formant cliffs: max per-frame formant jump over **detected consecutive frames** | **≤ 80 Hz** per frame for F1/F2/F3 — the exact `BAR_MAX_JUMP_HZ` already frozen in verify_ep09. Null frames excluded. |
| **v2-F0-INVARIANCE** | Planned geometry path is F0-free by construction (I1); solver-derived identity targets identical at 120/385 Hz | identical (structural + measured) |
| **v2-DETERMINISM** | Two plans of the same condition bit-identical (`traj_sha16`) | bit-identical (as EP-09-G03) |
| **v2-COMPOSITION** | EP-11 composition stages (Syllable_CVC_nucleus, Word_CV_end, Sentence_last_V) become **real measured d_id** vs authority | **≤ 0.35** — the frozen composition bar restored as a real gate. **If it fails, report the numbers — do NOT loosen.** |
| **EP-12 compat** | No forbidden imports introduced; AST scans stay clean | `tract`/waveguide are EXECUTE-side runtime physics (already in `ALLOWED_RUNTIME_IMPORTS`); the forbidden list (`identity_factory`, `geometry_inversion`, `reference_acoustic`) is NOT weakened. |
| coverage | Fraction of frames with detectable formants (closure frames may be null) | informational, recorded per trajectory + aggregate |

Gates that stay as-is in EP-09: continuity/no-cliff (same 80 Hz bar, now null-aware),
F0-invariance, PCF-1 non-rewrite, determinism. The endpoint-identity gate loses its
"by construction (plan echo)" caveat — it becomes a real measurement.

## 6. What this does NOT change

- PCF-1 / `formants_meas` authority (PCF-1 frozen; EP-12-G01 pins the sha).
- The smoothstep geometry path, trajectory timing, and plan_* signatures.
- EP-11 authority self-comparison stages (P_registered, Geometry_carrier, Source_F0)
  remain BY_CONSTRUCTION — those are echo by nature.
- EP-11 H_ref_KL / H_wg_live observation stages and their 0.8 bar (unchanged).
- The EP-12 forbidden-import list (identity_factory / geometry_inversion /
  reference_acoustic stay forbidden for runtime modules).

## 7. Risks

- **v2-CONTINUITY may fail** if the solver-derived formant path jumps > 80 Hz between
  consecutive detected frames near constrictions. That is a legitimate physical finding
  (real coarticulated formant motion can be fast); it is reported as-is, not smoothed
  away and not loosened.
- **v2-COMPOSITION may fail** at the 0.35 bar: the EP-11 waveguide observation d_id
  values (a 0.146 / i 0.216 / u 0.291 / e 0.223 / o 0.243) sit under 0.35 but /u/ is
  within 0.06 of the bar. A failure is reported with the numbers.
- Float determinism: the solver is pure deterministic float64 torch/numpy; batching is
  verified bit-identical to single evaluation.
