# DSS Identity Metric d_id Registration + Real Evidence Bundle DR v1 (2026-10-05)

**Date:** 2026-10-05
**Status:** **ADOPTED FOR IMPLEMENTATION** (EP-15 Identity-layer unlock batch, ordered by the principal 2026-10-05)
**Phase:** EP-14 (Evidence Bundle Contract) + EP-15 (Final GO/NO-GO, Identity layer)
**Depends on:** EP-01 IdentityFactory evidence (`identity_factory_out.json`, IF-G01…G06 PASS), EP-02 IdentitySet (`identity_set_out.json`, IS-G01…G08 PASS, `d_id` interface), EP-04 geometry inversion (`geometry_inversion_out.json` / `_sets.json`), EP-06 H_ref dual (`reference_acoustic_href.json` / `reference_acoustic_out.json`), EP-07-rev2 renderer preservation (`kl_identity_preservation_out.json`), EP-10 perceptual readiness (`ep10_perceptual_layer_out.json`), EP-11 identity conservation v2 (`ep11_identity_conservation_out.json`), EP-12 runtime contract (FROZEN), EP-14 schema v1 (`evidence_bundle.py`)
**PCF-1 status:** FROZEN / UNMODIFIED (`pcf1_canonical_phonemes.json` sha256_16 `24ed41de6c78323a`)
**Head at adoption:** 2592231 (TransitionModel v2 ADOPTED)

---

## 1. Decision

Two registrations, one batch:

1. **The `d_id` identity metric is formally registered** as the identity-distance
   metric of the Extreme-Precision pipeline — exactly as implemented in
   `identity_factory/identity_set.py::d_id` (the interface EP-11 gate G02 already
   exercises). From now on, **`identity_metric_defined`** means: the bundle's
   `identity.json` carries an `identity_metric` block conforming to §4 below.
2. **A REAL multi-phoneme evidence bundle** (`evidence_bundle/`, manifest kind
   `PRODUCTION_EVIDENCE`) is assembled from committed measurement artifacts and
   **replaces the 1-phoneme SCHEMA_DEMO bundle (`evidence_bundle_demo/`) as the
   bundle EP-14/EP-15 gate on by default**. The demo bundle keeps its role
   unchanged: **SCHEMA_DEMO** (structure example, NOT measurement evidence),
   still reachable via `verify_ep14_evidence_bundle.py --bundle-dir
   evidence_bundle_demo` and `--rebuild-demo`.

No bar is moved by this DR. The missing piece was the metric *definition*
(the EP-15 Identity layer previously reported `identity_metric: MISSING` because
no registered definition existed to package); registering it is not a verdict
loosening.

## 2. Formal definition of d_id (exactly as implemented)

Source of truth: `identity_factory/identity_set.py` (`d_id`,
`position_distance`, `spacing_distance`, `D_ID_WEIGHTS`). The DR registers the
implementation verbatim; it does not redefine it.

**Input domain:** two formant triples `f_a = (F1a, F2a, F3a)`,
`f_b = (F1b, F2b, F3b)` in Hz (finite; F1, F2 > 0 required for the spacing term;
guards use `max(F, 1.0)`).

**Normalization scales (registered values):** `s = (200.0, 300.0, 400.0)` Hz for
(F1, F2, F3) — the same tuple EP-11 uses (`SCALES` in
`verify_ep11_identity_conservation.py`). The spacing term reuses the first two
scales `s[:2] = (200.0, 300.0)` against *dimensionless ratio* differences (this
is the implemented behavior, registered as-is).

**Formula:**

```text
position_distance(f_a, f_b) = mean_i |F_ai − F_bi| / s_i          (i = 1..3)

spacing_distance(f_a, f_b)  = mean_j | (F_a(j+1)/max(F_aj,1))
                                      − (F_b(j+1)/max(F_bj,1)) | / s_j
                                                              (j = 1..2)

d_id(f_a, f_b) = w_p · position_distance + w_s · spacing_distance
               = 0.7 · position_distance + 0.3 · spacing_distance
```

**Aggregation:** weighted sum of a *mean-absolute* normalized position distance
(w_p = 0.7) and a formant-*ratio* (spacing) distance (w_s = 0.3). d_id is
**NOT** a Euclidean/L2 distance — the per-dimension terms are mean absolute,
not root-sum-square.

**Weights:** `D_ID_WEIGHTS = {"w_p": 0.7, "w_s": 0.3}` (EP-02 interface values,
now registered; `identity_set_metrics.json` records the same values).

**Range:** `[0, ∞)` — 0 only for identical triples; unbounded as formants
diverge. There is no normalization ceiling.

**Registered reference bars (REFERENCED, not redefined, not moved):**

| Bar | Value | Registered in | Used for |
|:--|:--|:--|:--|
| observation | d_id ≤ 0.80 | EP-11 (`BAR_STAGE_D_ID`) | H-derived observation stages vs registered identity |
| composition | d_id ≤ 0.35 | EP-11 v2 (`BAR_COMP_D_ID`, DR `DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md`) | solver-derived composition endpoints vs registered identity |

EP-02's `status: INTERFACE_ONLY_not_production` flag is superseded by this
registration: the metric definition is now production-registered. The *weights*
remain the EP-02 values (0.7/0.3) — no re-weighting occurred.

## 3. What "identity_metric_defined" means from now on

EP-15 Layer 1 (Identity) check `identity_metric_defined` is **computed** (never
asserted) as PASS iff the bundle's `identity.json` carries an `identity_metric`
block with:

- `name` = "d_id", `version`, `definition_dr` (pointer to this DR),
  `input_domain`, `normalization_scales` (the registered (200, 300, 400) Hz
  tuple), `weights`, `range` — all present;
- `per_phoneme`: one entry per bundled phoneme, each a **finite** float
  `d_id` value plus an explicit statement of what it compares;
- `pairwise_matrix`: phoneme×phoneme `d_id` between the phonemes' registered
  anchors — **square** (rows = columns = the per-phoneme key set), diagonal 0,
  all values finite;
- `computed_from`: provenance pointers (committed source files + their
  sha256_16 + the implementing module) — non-empty and **resolvable** (the
  pointed-to files exist in the repo);
- all numeric values finite.

**Exact semantics of each per-phoneme value (registered here, no ambiguity):**

- `per_phoneme[p].d_id_canonical_vs_window_aggregate`
  = `d_id(anchor_p, window_aggregate_p)` where `anchor_p` is the phoneme's
  **registered canonical anchor triple** (PCF-1 / geo-lib `formants_meas`:
  `identity_factory_out.json → per_package[p].measured.{f1,f2,f3}`, identical to
  `pcf1_canonical_phonemes.json → components[p].acoustic_signature.formants_meas_hz`)
  and `window_aggregate_p` is the **IdentityFactory deterministic window
  aggregate triple** for the same phoneme package
  (`identity_factory_out.json → per_package[p].window_aggregate_hz`, aggregated
  over `n_windows` measured corpus windows). I.e. each value measures how far
  the *registered anchor* sits from the *aggregated measurement* of that
  phoneme's real corpus package. It is NOT a distance to a cluster centroid
  (chosen_K = 1 for all five phonemes; EP-02 records no multi-cluster
  centroid).
- `pairwise_matrix[p][q]` = `d_id(anchor_p, anchor_q)` — distance between two
  phonemes' registered anchors. **Informational only: NO separation bar is
  registered** (§7).

## 4. `identity_metric` block schema (normative)

```json
{
  "name": "d_id",
  "version": "d_id-v1-registered-2026-10-05",
  "definition_dr": "docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md",
  "input_domain": "formant triple (F1, F2, F3) in Hz",
  "normalization_scales_hz": [200.0, 300.0, 400.0],
  "weights": {"w_p": 0.7, "w_s": 0.3},
  "formula": "<§2 formula text>",
  "aggregation": "weighted mean-absolute position (0.7) + spacing/ratio (0.3); NOT L2",
  "range": "[0, inf)",
  "registered_reference_bars": {
    "observation_max": 0.8,
    "composition_max": 0.35,
    "role": "referenced from EP-11; not defined or moved here"
  },
  "per_phoneme": {
    "<p>": {
      "d_id_canonical_vs_window_aggregate": <finite float>,
      "compares": "<exact §3 statement>",
      "anchor_F1F2F3_hz": [...], "window_aggregate_hz": [...],
      "n_windows": <int>, "package_sha16": "<IdentityFactory package sha16>"
    }
  },
  "pairwise_matrix": {"<p>": {"<q>": <finite float>}},
  "computed_from": {"<source file>": "<sha256_16>", "...": "...",
                    "metric_implementation": "identity_factory/identity_set.py:d_id"},
  "status": "REGISTERED_2026-10-05"
}
```

## 5. Real evidence bundle (`evidence_bundle/`, kind PRODUCTION_EVIDENCE)

Assembled **only from committed artifacts** (no gate re-execution, no new
measurement, no fabrication where a value is absent — absent values are `null`
with the reason recorded):

| Bundle section | Real source (committed) |
|:--|:--|
| identity phonemes ×5 (a/i/u/e/o) | `identity_factory_out.json` (per_package: formants_meas anchor, uncertainties, n_windows, window aggregate, IF gates, package sha16) + `pcf2_candidate_phonemes.json` / `identity_set_out.json` (IdentitySet package sha16, identity_set_id, chosen_K=1) |
| `identity_metric` block | computed at build time by `identity_factory.identity_set.d_id` per §3/§4 |
| geometry per phoneme | `geometry_inversion_sets.json` (candidates a44/a19, objective vectors, constraint status, q_g, Pareto ids, single-best-forbidden policy) + `geometry_inversion_out.json` (EP-G01…G10 per-vowel gates, best_rel_err) |
| acoustic reference per phoneme | `reference_acoustic_href.json` (Webster primary solver/mesh/tolerance, H_ref formant peaks, mag_db/env sha16s, geometry_sha16, KL dual + certification rule) + `reference_acoustic_out.json` (EP-06 gates, deterministic rebuild, cross-check LSD) |
| measurement provenance | `identity_factory_out.json` sources (`data_pipeline/data03_stg2_real_geo/geo_library.npz`, `dA9_vowel_geo_lib.npz`), per-phoneme window counts, LPC18-root-median method, multi-opencpop speaker class |
| inversion provenance per phoneme | `geometry_inversion_sets.json` engine/constraints/objective layers + `geometry_inversion_out.json` residuals |
| solver provenance | Webster (`webster-lossy-chain-v1`, EP-06 primary) + KL (`kl-state-space-resolvent-v1`, EP-06 certification dual) with real cross-check LSDs |
| validation per phoneme | EP-G01…G10 (geometry_inversion_out), renderer preservation = EP-07-rev2 same-family `H_wg_vs_H_kl_ss` LSD + multi-band errors, identity conservation = EP-11 v2 real d_id values, perceptual readiness = EP-10 (G1-C GREEN / G1-R GREEN / G1-P INFORMATIVE) |

Honesty markers: manifest `kind="PRODUCTION_EVIDENCE"`, `demo=false`,
`provenance="PRODUCTION_EVIDENCE_COMMITTED_ARTIFACTS"`, plus
`source_provenance` mapping every consumed source file to its sha256_16.
The hash chain (existing mechanism) covers all 9 content files.

**Fields intentionally `null` in the real bundle** (absent from committed
artifacts — recorded, not fabricated): `f0_hz` (only an f0 *context* string is
committed; bins live in the geo-lib npz), `bw1..bw3`, `q1..q3` (EP-03 BW/Q is
DIAGNOSTIC_ONLY, not part of the identity package), full `H_ref` frequency/magnitude
arrays (only envelope sha16s + formant peaks are committed; curves are
recomputable deterministically, EP06-G02), `selected_candidate_id`
(single-best-forbidden policy).

## 6. Pre-registered acceptance (written before implementation ran)

1. **EP-14 validates the real bundle with 0 errors** (`verify_ep14_evidence_bundle.py`
   default → `evidence_bundle/`, kind recorded in the out JSON). The demo
   bundle must still validate via `--bundle-dir evidence_bundle_demo`.
2. **EP-15 Identity layer computes `identity_metric_defined = PASS` from the
   real bundle**: metric block present, per-phoneme values finite, pairwise
   matrix square + finite, provenance non-empty and resolvable.
3. **`phoneme_completeness` reflects the real phoneme count**: all PCF-1 vowels
   present in the committed identity_factory evidence — expected set
   **{a, i, u, e, o} (5 phonemes)**; the gate reports the actual set found.
4. **Informational, NOT a gate:** the real per-phoneme d_id values and the
   minimum off-diagonal pairwise separation are reported in the gate output and
   the batch report. **No separation bar is registered or gated** (§7).
5. **FINAL GO/NO-GO must remain NO-GO** (Perception: C3_new articulation
   0.7 < 0.8, unchanged, `rq_g1c_c3new_score_p1_out.json`). Identity flipping
   NO-GO → GO is the expected outcome and is NOT a verdict loosening: the
   layer's only missing piece was the registered metric definition.

### 6.1 Pre-registered EP-15 check adaptations (required by the real bundle; each is a defect fix against stale demo-era code, not a bar move)

- **Check 5.1 `identity_conservation` (Composition):** the old criterion
  demanded `composition_d_id == 0.0` exactly — a BY_CONSTRUCTION plan-echo
  artifact of the v1 demo, never a registered bar. It is replaced by the
  **registered composition bar d_id ≤ 0.35** (EP-11 v2, DR 2026-10-05), applied
  to the real EP-11 v2 measurement values. The KL-family ≤ 0.80 criterion is
  unchanged.
- **Check 3.2 `reference_complete` (H(f) Ref):** full H(f) arrays are not
  committed (git size policy); the real H_ref is committed as solver/mesh/
  tolerance + formant peaks + envelope sha16s + deterministic-rebuild evidence
  (`reference_acoustic_href.json`, EP06-G02). The check accepts either embedded
  arrays **or** the committed-envelope representation (reference_sha16 +
  envelope sha16s + resolvable source pointer).
- **Check 3.3 `solver_provenance` (H(f) Ref):** required solver set changes
  from the demo's stand-in label `{"FD", "KL"}` to the **registered dual-policy
  pair `{"Webster", "KL"}`** (Webster primary + KL certification,
  `reference_acoustic_href.json → dual_policy`). No FD-solver evidence exists
  in the pipeline; requiring "FD" would demand a fabricated entry.

**Addendum (2026-10-05, after the first real-bundle EP-15 run, before any
verdict was forced):** two further demo-era check-code defects surfaced as
computed failures on the real bundle. Both contradict *committed registered
policy*, so they are amended here before the check code is touched:

- **Check 2.2 `candidates_complete` (Geometry):** it demanded
  `selected_candidate_id` for every phoneme, but the registered EP-04 output
  policy is **`single_best_forbidden`** (geometry gate "EP-04-2
  GeometryCandidateSet (not single-best)"; `geometry_inversion_sets.json →
  policy.single_best_forbidden: true`). Demanding a selected candidate would
  require violating registered policy. The check now accepts either a selected
  candidate (demo) or the committed single-best-forbidden policy record (real).
- **Check 3.5 `cross_solver_agreement` (H(f) Ref):** it string-matched only
  demo-era keys ("FD_vs_KL"/"KL_vs_FD"). The registered real same-family
  cross-solver agreement is **H_wg vs H_kl_ss** (EP-07-rev2, bar-registered
  pair; recorded per phoneme in `solver_provenance →
  same_family_H_wg_vs_H_kl_ss_shape_lsd_db`). The check now accepts the
  registered pair key as well.

### 6.2 Expected layer table (pre-registered)

| Layer | Before (demo input) | After (real bundle) |
|:--|:--|:--|
| Identity | NO-GO (`identity_metric` MISSING) | **GO** (expected flip) |
| Geometry | GO | GO |
| H(f) Ref | GO (demo stand-ins) | GO (real committed representation) |
| Renderer | GO (demo stand-ins) | GO (real EP-07-rev2 values) |
| Composition | GO (demo `0.0` echo) | GO (real EP-11 v2 values, bar 0.35) |
| Perception | NO-GO (0.7 < 0.8) | NO-GO (unchanged) |
| **FINAL** | **NO-GO** | **NO-GO** (preserved) |

If any layer lands differently, the computed result is reported as a finding —
no bar is touched to force the expected table.

## 7. Open questions (registered, NOT gated)

- **Pairwise separation bar:** whether a minimum inter-phoneme d_id (anchor
  pairwise) should become a gate. Registering one now would be inventing a
  threshold without perceptual calibration — deferred. Data for the decision is
  recorded informationally by the builder/gates.
- **Weights status:** w_p/w_s = 0.7/0.3 are the EP-02 interface values, now
  registered as-is; a data-driven re-weighting would require a new decision
  record (P1 + A4-style re-cert analog for EP-11 bars).

## 8. Non-goals

- PCF-1 is untouched (`formants_meas` remains the sole identity authority;
  `d_id` measures distances, it never redefines identity — runtime contract I3
  and EP-12 forbidden-import scan unaffected: `evidence_bundle.py` /
  `build_evidence_bundle.py` are packaging scripts, not runtime modules, and
  are not in `verify_ep12`'s `RUNTIME_MODULES`/`EXEC_PATH_MODULES` scan list).
- No gate threshold (0.8 / 0.35 / 0.01 dB / C3_new 0.8 / α ≤ 0.3) is moved.
- The demo bundle stays byte-for-byte a SCHEMA_DEMO (its role and manifest
  markers unchanged).

## 9. Refs

- `identity_factory/identity_set.py` (d_id implementation)
- `verify_ep11_identity_conservation.py` (bars 0.8 / 0.35, scales)
- `identity_factory_out.json`, `identity_set_out.json`,
  `identity_set_metrics.json`, `pcf2_candidate_phonemes.json`,
  `pcf1_canonical_phonemes.json` (sha16 `24ed41de6c78323a`)
- `geometry_inversion_out.json` / `_sets.json`, `reference_acoustic_href.json`,
  `reference_acoustic_out.json`, `kl_identity_preservation_out.json`,
  `ep10_perceptual_layer_out.json`, `ep11_identity_conservation_out.json`
- `evidence_bundle.py`, `build_evidence_bundle.py`,
  `verify_ep14_evidence_bundle.py`, `verify_ep15_final_go.py`
- `docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md`
  (composition bar 0.35 restored as real gate)
- `docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md` §EP-14/EP-15
