# DR: 19→44 F2-Compression Attribution Experiment (2026-10-05)

Status: PRE-REGISTERED (written before the experiment was run)
Head at pre-registration: 0e9ce1e
Experiment script: `DSS_project/analyze_19v44_f2_attribution.py`
Evidence: `DSS_project/analyze_19v44_f2_attribution_out.json`
Governance: diagnostic evidence only. This DR does **NOT** reopen the
19→44 upgrade (P1 VOI RETAIN_5D_DEFER; P1 retarget CLOSED != 19→44 approved).
D6 (19-node B-spline contract) and D7 (locked) are untouched; no production
code path is modified; Arm B is offline-only and never wired into production.

---

## 1. Question

What fraction of the measured mid-vowel F2 realization gap — especially the
e–o F2 separation compression (c3_re NATURAL package, commit a02c7a8,
`g1c_c3new_confusion.py`: render 355.3 Hz vs real 807.5 Hz, ratio 0.44) — is
attributable to the **19-node geometry bottleneck** (19 B-spline control
points → GeometryAdapter → 44 segments), vs what a **direct 44-segment
geometry** would preserve?

The e–o axis is the primary endpoint (it is the measured confusion axis).
Other vowels (a, i, u) are secondary; d_id and |dF2| per vowel are reported
for all five.

## 2. Data reality (recorded at pre-registration, before running)

Honest audit of what the repo actually contains:

- **Real measured geometry exists ONLY at 19 nodes.** `geo_library.npz`
  (data03_stg2_real_geo, 23,883 windows) stores `rec_a19 (N,19)` per window
  plus 44-seg *summary statistics only* (`rec_a44_min/rt_min/rt_max`).
  The qg-weighted per-vowel real geometry is `dA9_vowel_geo_lib.npz`
  (`a19`, 5 vowels; `formants_meas` = the identity authority).
- **No independently measured 44-segment area function exists anywhere in
  the repo.** Every `a44` on disk (PCF-1 `a44_cm2`, `dA9_vowel_geo_lib.npz`
  `a44`, B1 `area44_cm2_ref/inv`) is `up44(a19)`-derived — the same B-spline
  projection under test. A literal "direct 44-seg measured areas" Arm B is
  therefore **impossible** with committed data.
- PCF-1 stores both `a19_cm2` and its derived `a44_cm2` per vowel; verified
  (pre-registration) that `GeometryAdapter.up(a19)` reproduces the stored
  `a44_cm2` to ≤ 1e-6 m² and that PCF-1 `a19_cm2` == geo-lib `a19`.
- geo-lib records only coarse `rec_f0_bin` (MIDI-ish bins), **not** a
  per-vowel measured natural F0.

## 3. Arms (pre-registered)

Same evaluation instrument for every arm, same reference, machine-only
(single listener not involved):

- **Instrument (primary):** TransitionModel v2 `_WaveguideFormantSolver`
  (`dynamic_coarticulation/transition_model.py`) — runtime KL waveguide
  (TractWaveguide, unit glottal impulse, 8192 samples, float64), 80–8000 Hz
  / 10 Hz grid, envelope-maxima picker n=3 (verbatim mirror of
  `reference_acoustic.solver._formants`). Read-only import.
- **Reference (authority):** geo-lib `formants_meas` per vowel
  (dA9_vowel_geo_lib.npz; mirrored in PCF-1 `acoustic_signature`).

- **Arm A (production path, as-is):** PCF-1/geo-lib registered `a19` →
  `GeometryAdapter.up` → 44-seg → instrument → formants. No refitting: this
  is exactly what production renders.
- **Arm B (challenger, OFFLINE ONLY — 44-dof refit):** because no measured
  44-seg exists (§2), Arm B is pre-registered as the *best case a direct
  44-segment representation could do*: **44 free segment areas** initialized
  from Arm A's 44 areas, optimized against the same `formants_meas` authority
  through the validated lossy Webster packaging chain
  (`geometry_inversion.solver.chain_transfer_np` / `chain_env` /
  `env_formants`, the EP-04 packaging solver), light smoothness
  regularization, physical bounds [5e-6, 2e-3] m². The optimized areas are
  then **evaluated through the same primary instrument as Arm A**. Disclosed
  limitation: the refit objective runs on the packaging chain, not the
  waveguide; an instrument-agreement row (Arm A under both chains) is
  reported to bound this discrepancy. Arm B is an **upper bound**, not a
  production proposal.
- **Arm A2 (diagnostic only, NOT gated):** the same refit protocol applied to
  the **19 control points** (through the same B-spline projection matrix).
  Discriminates *where* a recovery lives: if Arm B recovers and Arm A2 does
  not, the limit is representational (19 dof); if Arm A2 also recovers, the
  registered geometry values (inversion), not the 19-node representation,
  carry the compression. Arm A2 is reported but does not enter the matrix.

### F0 treatment

The primary instrument is a transfer function (impulse excitation): its
formant picks are F0-independent by construction. F0 therefore enters only
the full-render cross-check (§5), which uses F0 = 385 Hz (the natural
register of the c3_re package) and additionally F0 = 120 Hz. geo-lib has no
per-vowel measured natural F0 (only coarse f0 bins) — recorded here as a
data gap; the c3_re-comparable natural F0 is 385 Hz.

## 4. Metrics (pre-registered)

- Per vowel, per arm: F1/F2/F3 (instrument pick), |dF1|, |dF2|, |dF3| vs
  `formants_meas`; `d_id` (identity_factory.identity_set.d_id, scales
  200/300/400, interface weights w_p 0.7 / w_s 0.3) vs the authority.
- Primary endpoint: e–o F2 separation ratio = |F2_e − F2_o| (arm) /
  |F2_e − F2_o| (formants_meas). Arm A ratio, Arm B ratio, Arm A2 ratio.
- Secondary reference (context only, not gated): the c3_re real-audio F2s
  (807.5 Hz e–o gap from `g1c_c3new_confusion_out.json`, RQD-2 picker on
  real recordings) — a different register/recording than the geo-lib
  aggregate authority; both references are reported side by side.
- 120 Hz numbers from the full-render cross-check are reported under a
  pre-registered **HARMONIC_LOCKED_LIMITATION** caveat (picker unreliable at
  120 Hz; never gated on).

## 5. Full-render cross-check (secondary, e–o only)

If runtime allows: render /e/ and /o/ for Arm A and Arm B through the full
KLRenderer (same realization params as `rq_track_a_g1c_rerender.py`:
DEFAULT_PARAMS, LF tension 0.5 / airflow 0.4 / omega 0.5 / larynx_r 0.5 /
attack 0.3, 800 ms, 44.1 kHz) at F0 = 385 and F0 = 120, then pick formants
from the rendered audio with the exact RQD-2 instrument
(`rq_rqd_v0.frame_spectra` / `env_db` / `pick_formant_peaks`,
FORMANT_SEARCH bands). The same instrument is also applied to
`real_c3_re_{e,o}.wav` and the existing `render_c3_re_{e,o}.wav` to anchor
the cross-check against the published 807.5 / 355.3 numbers. The
single-frame waveguide H remains the primary instrument; the render
cross-check strengthens attribution vs L4/source effects.

## 6. PRE-REGISTERED interpretation matrix (computed from numbers, no narrative override)

Let rA = Arm A e–o F2 separation ratio, rB = Arm B ratio (both vs
formants_meas authority).

| Outcome | Condition | Reading |
|:--|:--|:--|
| ATTRIBUTION_SUPPORTED | rB ≥ 0.8 **AND** rA ≤ 0.5 | the 19-node bottleneck carries a material share of the F2 compression; a 19→44 reopening DR becomes evidence-backed (decision still separate) |
| ATTRIBUTION_REJECTED | \|rB − rA\| < 0.1 | compression lives elsewhere (source / realization / picker); 19→44 stays deferred with stronger evidence |
| PARTIAL | otherwise | report the split (rA, rB, rA2) as quantified |

Arm A2 never enters the matrix; it only annotates the reading (§3).
PASS of the experiment = **execution validity only**: all rows finite where
the picker detected 3 formants; any non-detections reported honestly as
nulls; instrument-agreement row reported. The experiment may come out either
way; bars are referenced, never moved.

## 7. Guardrails

- No contract change: D6/D7 untouched; Geometry contract 19→44 stays as-is;
  no production module modified (read-only imports only).
- Arm B / A2 geometries are offline diagnostics in the experiment script and
  evidence JSON only; never wired into any runtime path.
- Machine experiment; no listener, no gate, no bar change.
- Evidence chain: `analyze_19v44_f2_attribution_out.json` committed next to
  the script; any README/checklist mention cites it.

## 7b. AMENDMENT 1 (2026-10-05, recorded after the first execution, before
any final reading was reported)

The first execution of the pre-registered Arm B / A2 refit protocol failed
its own execution-validity premises; evidence is preserved in the output
JSON (`pre_registered_chain_refit_attempt`):

1. The packaging-chain objective is **flat** with respect to the areas: the
   envelope-maxima picks on the 25 Hz grid are piecewise-constant, so the
   numerical gradient is exactly zero and L-BFGS-B terminates at iteration 0
   (`nit=0`, objective unchanged from init).
2. The instrument-agreement row (DR §8.3) shows the packaging chain and the
   primary waveguide instrument **disagree by 250–400 Hz on F1** for the
   same Arm A geometries (chain picks ~900–950 Hz vs waveguide ~550–670 Hz).
   Refitting on the chain and evaluating on the waveguide is therefore not
   a valid protocol; the discrepancy is not "bounded" as §3 hoped — it is
   disqualifying.

**Amended refit protocol (operative for Arm B and Arm A2):** refit directly
against the **primary instrument itself** (`_WaveguideFormantSolver`), with
a derivative-free population search (the waveguide forward is batchable, so
a population is evaluated per waveguide call):

- parameters: log-areas (44 for Arm B; 19 control points projected through
  the same B-spline matrix for Arm A2);
- objective: identical form to the pre-registered one (relative squared
  error of the 3 picked formants vs `formants_meas` + W_SMOOTH·mean(Δ²) +
  closed-floor penalty), same physical bounds [5e-6, 2e-3] m²;
- search: elitist population ES (population 12, adaptive σ on log-areas,
  init = Arm A areas / registered a19 respectively), fixed seed;
- the failed chain-refit attempt is still executed (cheap) and recorded for
  the evidence chain, but is not operative.

Everything else in this DR (arms' semantics, metrics, interpretation matrix,
guardrails, F0 treatment, cross-check) is unchanged. Arm B remains an
upper-bound diagnostic, now fitted on the same instrument it is evaluated
with — which removes the chain/waveguide mismatch from the challenger side.

## 8. Execution validity criteria

1. Arm A areas reproduce PCF-1 `a44_cm2` (adapter identity check ≤ 1e-5 m²).
2. Every arm × vowel row either has 3 finite picked formants or an explicit
   `null` + `nondetection: true`.
3. Instrument-agreement (Arm A: packaging-chain picks vs waveguide picks)
   reported per vowel.
4. The `reading` field is computed mechanically from rA/rB per §6.
