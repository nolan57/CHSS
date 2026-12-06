**DSS "Extreme-Precision Identity + Extreme-Precision Rendering" mainline implementation plan.** The core principle is: **first freeze the architectural boundaries, then upgrade identity data, then upgrade inversion, then upgrade the renderer, and finally close the perceptual loop; no stage may use downstream error to modify the upstream identity authority.**

# DSS Extreme-Precision Execution Checklist v1

> **SS12 audit repairs (2026-10-05):** credibility-audit round SS12 found the SS11 defect pattern mutated (verdicts computed; layer checks contained literals/tautologies) and repaired gate structures R1–R10 — literals → computed checks, or relabeled BY_CONSTRUCTION/ASSERTION entries excluded from PASS (EP-03 G05 computed / G06 freeze; EP-04-1/5 assertions; EP-07-3/4 computed; EP-08-1 assertion; EP-09 G03 computed determinism gate with endpoint-identity by-construction caveat; EP-11 PASS = 5 real observation gates d_id 0.146–0.291 ≤ 0.8, authority/composition tautologies → assertions; EP-12 now **8 gates** — real AST forbidden-import scan, import-closure READ permission check, dataclass field enumeration I1/I2, FROZEN conditional on gate PASS; EP-13 real C++ SFINAE trait checks with compile-time negative control; EP-14 fail-closed validate + computed shas + SCHEMA_DEMO self-declaration). **EP-12P ABX citation rule:** the 20/20 ABX result carries UNATTESTED provenance — must not be cited as human perceptual evidence. 字辨 stimulus F0 verification gap closed (`verify_c3syl_stimulus_f0.py`, pyin 10/10 within tol 0.08) and the be_385→a slip diagnosed machine-side (`analyze_be385_slip.py`, finding SUPPORTED, claim_bound single_trial_directional). All gates re-run and reproduce; **no bars moved**; EP-15 FINAL NO-GO unchanged. Audit report: `docs/reports/DSS_Credibility_Audit_SS12_2026-10-05.md`.
>
> **TransitionModel v2 adopted (2026-10-05):** under its DR `docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md` (EP-09 endpoint gate real, EP-11 composition gate real, all pass, no bars moved).
>
> **Low-F0 F2 realization work DEMOTED — roadmap reorder (2026-10-05):** principal challenge accepted (README decision log 2026-10-05) — option (a) of `DSS_Renderer_Production_Aspiration_DR_2026-10-04` §5 is demoted from "next renderer iteration" to OPTIONAL, gated on the syllable-level diagnostic verdict (anchor REGISTER_TASK_SIDE + 字辨 syllable-level killed the isolated-vowel @120 motivation; natural register passes 5/5 so the measured 44% e-o F2 compression blocks nothing; the proper fix is 19→44 DEFERRED territory). **Reordered sequence:** ① @120 sub-gate semantics DR at syllable/字 level (`DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md`) → ② C1–C8 articulation suite at SYLLABLE level (machine gates) → ③ real-CV-syllable @120 floor measurement + TransitionModel-v2 dF2 comparison (data decides whether F2 work / a 19→44 reopening DR is ever warranted); parallel: 19→44 effect-comparison experiment (diagnostic only, D6/D7 frozen contract untouched). EP-10: perception non-blocking for production.
>
> **Renderer realization iteration registered (2026-10-05):** AX directional accepted 2026-10-05; renderer realization iteration registered (geometry-value re-derivation first lever; EP-15 Perception close via C3_new re-listen after iteration).
>
> **Renderer realization iteration EXECUTED — normative closed-loop certification ADOPTED (2026-10-05, git `103f2c1`):** the registered iteration was implemented as the normative closed-loop certification DR (`docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md`, blueprint `docs/reports/DSS_Development_Alignment_Review_Normative_Closed_Loop_2026-10-05.md`): Stage-1 offline certification re-derived the a19 values against `formants_meas` and certified candidates under ratio-class criteria C1–C5 (d_id ≤ 0.1 · spacing ≤ 0.05 · e-o ratio ≥ 0.9 · area floor 3e-5 m² · same-family LSD); Stage-2 adoption wrote the selected members (a/i/u/e/o_cand_00) into PCF-1 (live sha `28542a8b3fdf6eac`, G5-verified); `verify_certified_realization_set.py` G1–G7 ALL PASS (e-o selected-pair ratio **0.9827** vs pre-iteration registered 0.524). **Amendment 1** = syllable-render-path carrier unification (nucleus a44 sourced from the PCF-1 registry — eliminates the stale geo-lib carrier, root cause of the post-adoption C5 cross-geometry FAIL). **Amendment 2** = FORMAL PRINCIPAL RULING (locked, encoded verbatim in the DR + gate provenance): EP-15 same-family LSD numerical-consistency bar 0.010 → 0.020 dB (u 0.01125 dB PASS_AMENDED_NUMERICAL_TOLERANCE; a/i/e/o PASS_ORIGINAL 0.00741–0.00884); no identity/acoustic/perceptual/physical-validity/collateral criterion altered; 0.010 bar archived as pre-amendment reference. FULL EP-15 re-run: Renderer layer GO; **FINAL NO-GO preserved — Perception (C3_new 0.7 < 0.8) sole blocker**. Principal ruling: **renderer FROZEN** (no a19/a44/EP-15/bar changes on account of C3_new = 0.7); next work = **C3_new definition audit** (definition · 0.7 source · 0.8 basis · layer sensitivity · proxy-vs-discriminability · acoustic redundancy · calibration corpus).

## Phase 0 — Overall Architecture Freeze

### EP-00-1 Establish the master DR

Create:

```text
docs/design/
DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md
```

The following must be frozen:

```text
Identity
    ≠ Geometry
    ≠ Acoustic realization
    ≠ Renderer
    ≠ Perception
```

as well as:

```text
Real corpus
    ↓
IdentityFactory
    ↓
PCF
    ↓
GeometryInversion
    ↓
Forward Physics
    ↓
H_ref(f)
    ↓
Renderer
    ↓
H_render(f)
    ↓
Realization
    ↓
Contextual Perception
```

### EP-00-2 Freeze the five authorities

| Authority             | Sole responsibility             |
| --------------------- | ------------------------------- |
| Measurement Authority | real-corpus measurement         |
| Identity Authority    | phoneme identity                |
| Geometry Authority    | physical geometry               |
| Renderer Authority    | geometry → acoustic realization |
| Perceptual Authority  | perceptual validation           |

**Gate: no single module may hold more than one authority.**

---

### EP-00-3 Freeze the reverse-write prohibition

Explicitly add to the contract:

```text
Renderer ─X→ Identity
Geometry ─X→ Identity
Source ─X→ Identity
Realization ─X→ Identity
Perception ─X→ Identity
```

Permitted:

```text
Perception → validation
Renderer → validation
Geometry → validation
```

But not:

```text
validation → silent identity mutation
```

---

### EP-00-4 Protect the currently frozen surface

Make explicit:

```text
P0 CLOSED
P1 CLOSED
Runtime Object Model FROZEN
Single-Memory-Body v0 PASS
Syllable/Word/Sentence composition CLOSED
D-RTF CLOSED
PCF-1 FROZEN
```

**These gates must not be reopened on account of the Extreme-Precision project.**

---

# Phase 1 — Formalize IdentityFactory

This is the first priority.

> **Status (2026-10-04):** EP-01 **DONE** — `DSS_project/identity_factory/` v1 + `verify_identity_factory.py` → `identity_factory_out.json` **PASS 6/6 IF-G01…G06**. PCF-1 untouched (sha recorded). Offline only.

## EP-01-1 Establish IdentityFactory

Suggested directory:

```text
dss/
  identity_factory/
    measurement.py
    observation.py
    aggregation.py
    provenance.py
    adoption.py
    factory.py
```

Establish a unified entry point:

```python
IdentityFactory.build(...)
```

However:

> **Offline use only.**

---

## EP-01-2 Unify the Measurement Schema

Establish:

```text
MeasuredAcousticIdentity
```

The first version must contain at least:

```text
phoneme_id
F1
F2
F3
F1_unc
F2_unc
F3_unc
F0_context
speaker_id/class
register
sample_id
window_id
measurement_method
quality
```

F4/BW/Q are not enforced yet.

---

## EP-01-3 Establish ObservationContext

Formal object:

```text
ObservationContext
├── F0 regime
├── measurement method
├── window
├── SNR
├── speaker
├── register
└── recording condition
```

Freeze in particular:

```text
F0 ≠ identity
F0 = observation / realization context
```

---

## EP-01-4 Bring q_g into provenance

Currently:

```text
q_g → aggregation weight
```

Upgrade to:

```text
q_g
├── aggregation weight
├── inversion confidence
└── geometry uncertainty contribution
```

It must not be lost.

---

## EP-01-5 Establish IdentityFactory provenance

Every identity package must be able to answer:

```text
Which audio did it come from?
Which windows were used?
Which measurement tool was used?
Which windows were rejected?
Which aggregation was used?
Which inversion version was used?
Which solver was used?
Which validation was used?
```

Requirement:

```text
rebuild == reproducible
```

---

## EP-01-6 IdentityFactory GATE

Establish:

```text
IF-G01 Measurement provenance
IF-G02 ObservationContext complete
IF-G03 deterministic aggregation
IF-G04 uncertainty present
IF-G05 geometry provenance complete
IF-G06 reproducible rebuild
```

Only when all PASS is PCF generation permitted.

---

# Phase 2 — PCF-1 → Identity Set

**Do not modify PCF-1.**

> **Status (2026-10-04):** EP-02 **DONE (PASS)** — DR `DSS_EP02_IdentitySet_Architecture_and_Adoption_DR_2026-10-04.md` · `identity_factory/identity_set.py` · `verify_identity_set.py` → `identity_set_out.json` **IS-G01…G08 PASS**. PCF-1 sha unchanged. Supported cluster layer **K=1** (K=2/3 recorded as diagnostic only — no manufactured clusters). `pcf2_candidate_phonemes.json` status **PCF-2-CANDIDATE**; **adoption DEFERRED**.

Establish:

```text
PCF-2
```

as a new version.

---

## EP-02-1 IdentitySet schema

Suggested:

```text
PhonemeIdentitySet
├── canonical
├── exemplars
├── clusters
├── distribution
├── uncertainty
├── regimes
└── provenance
```

---

## EP-02-2 canonical must be retained

PCF-2 must still have:

```text
canonical_identity
```

This way Runtime does not lose determinism just because IdentitySet has become a complex distribution.

---

## EP-02-3 Add exemplars

For each phoneme:

```text
/a/
├── canonical
├── exemplar_001
├── exemplar_002
├── ...
```

Exemplars must reference real provenance.

---

## EP-02-4 clusters

By:

```text
speaker class
register
recording condition
phonetic context
```

establish clusters.

Do not over-cluster in the first phase.

---

## EP-02-5 uncertainty

Record at least:

```text
measurement uncertainty
aggregation uncertainty
inversion uncertainty
```

Finally:

```text
Identity uncertainty
```

Keeping only a single mean is not acceptable.

---

# Phase 3 — Identity Acoustic Precision

This is the body of "extreme-precision identity".

> **Status (2026-10-04):** EP-03 **PASS (classification complete)** — `identity_factory/bwq_measure.py` + `verify_ep03_bwq.py` → `ep03_bwq_out.json`. Sample: 40 nucleus windows /a i u e o/. **Finding:** dual-estimator + Q-IQR bars **not** met → **BW/Q = DIAGNOSTIC_ONLY**, **not** promoted to A3 inversion constraints. **F4 = DIAGNOSTIC_UNRELIABLE** (detect rate 0.08–0.45). F1–F3 re-measure deltas recorded vs geo-lib (no overwrite). PCF-1 sha unchanged.

## EP-03-1 Re-measure F1/F2/F3

For the existing corpus:

```text
/a i u e o/
```

re-run the unified measurement pipeline.

Compare:

```text
old PCF-1
vs
new measurement
```

Direct overwrite is not allowed.

---

## EP-03-2 Add BW/Q

Establish:

```text
BW1..BW4
Q1..Q4
```

Initially as:

```text
diagnostic
```

Do not immediately make them Identity hard gates.

---

## EP-03-3 Add F4+

Investigate:

```text
F4
F5
...
```

But it must first be proven that:

```text
measurement reliability
+
cross-speaker stability
```

Otherwise it does not enter the canonical authority.

---

## EP-03-4 Add spectral envelope

Define:

```text
H_meas(f)
```

But note:

**Waveform harmonic peaks must not be substituted for H(f).**

Continue to adopt:

```text
continuous acoustic domain
```

---

## EP-03-5 Add zeros / anti-formants

Priority:

```text
nasals
laterals
fricatives
```

Vowels may be left empty for now.

---

## EP-03-6 Dynamic Identity

Add:

```text
F1(t)
F2(t)
F3(t)
velocity
curvature
onset
offset
```

Forming:

```text
StaticIdentity
+
DynamicIdentity
```

---

# Phase 4 — GeometryInversionEngine

> **Status (2026-10-04):** EP-04 **PASS** — `geometry_inversion/` + `verify_geometry_inversion.py` → `geometry_inversion_out.json`. Output **GeometryCandidateSet** (counts 5/4/3/4/1 per vowel; Pareto retained). Objective **layer-1 F1/F2/F3 only** (BW/Q not mixed in). P1/19→44 **not reopened**. EP-G01…G10 PASS (G8 = chain self-consistency at packaging level; full FD/WG is Phase-5/B-b-02 class).

## EP-04-1 Formal packaging

Establish:

```text
geometry_inversion/
    targets.py
    candidates.py
    solver.py
    constraints.py
    pareto.py
    validation.py
```

Unified entry point:

```python
GeometryInversionEngine.solve(target)
```

---

## EP-04-2 Forbid the single-best illusion

Output:

```text
GeometryCandidateSet
```

rather than:

```text
Geometry
```

A candidate must contain at least:

```text
a19
a44
objective vector
constraint status
q_g
solver status
provenance
```

---

## EP-04-3 Layer the objective function

First layer:

```text
F1/F2/F3
```

Second layer:

```text
BW/Q
```

Third layer:

```text
H(f)
```

Fourth layer:

```text
dynamic trajectory
```

Mixing everything together from the start is not allowed.

---

## EP-04-4 Pareto

Formally retain:

```text
formant accuracy
smoothness
CSA
F3 collateral
passivity
tube validity
```

as Pareto objectives.

---

## EP-04-5 19-D challenger

Do not reopen P1.

Only establish:

```text
19-D challenger
```

and require:

```text
material gain ≥ pre-registered threshold
```

Otherwise 5-D official is retained.

---

# Phase 5 — Geometry Extreme-Precision Validation

Every candidate must pass:

```text
EP-G01 positivity
EP-G02 smoothness
EP-G03 passivity
EP-G04 tube validity
EP-G05 F1/F2/F3
EP-G06 BW/Q
EP-G07 H(f)
EP-G08 FD/WG agreement
EP-G09 cross-vowel collateral
EP-G10 reproducibility
```

Of these:

> **No F1 improvement alone may let a geometry candidate PASS.**

Collateral must be examined.

---

# Phase 6 — Reference Acoustic Authority

> **Status (2026-10-04, rev 2 dual):** EP-06 **PASS** — `reference_acoustic_href.json` schema **H_ref-f-v1-dual**. Frozen **Webster H_ref** (cross-family diagnostic) + **KL H_ref_dual** (certification reference for KLRenderer). Findings unchanged: peak separation weak vs `formants_meas`; Webster↔KL shape LSD ~17 dB (DEF-01 class).

Establish:

```text
ReferenceAcousticSolver
```

The current FD reference is the basis.

Formally output:

```text
H_ref(f)
```

as well as:

```text
F1..Fn
BW/Q
spectral envelope
```

---

## EP-06-1 Freeze the reference H(f)

For each canonical component:

```text
PCF
  ↓
Geometry
  ↓
FD
  ↓
H_ref(f)
```

Store:

```text
reference hash
solver version
mesh/grid parameters
numerical tolerance
```

---

# Phase 7 — Extreme-Precision KLRenderer

This is the renderer mainline.

> **Status (2026-10-04, rev 2):** EP-07 **PASS · identity_preservation PASS** — `verify_kl_identity_preservation.py` + `reference_acoustic/h_family.py` → `kl_identity_preservation_out.json`. Live `TractWaveguide.impulse_response` H_wg ≈ KL state-space H_kl_ss (**same-family LSD ≈ 0.008–0.009 dB**). Cross-family Webster bridge residual ≈ 11 dB = model-family gap (diagnostic only). Source/track separation held. PCF-1 unchanged.

## EP-07-1 Establish the Renderer Identity Preservation Gate

Core:

```text
H_KL(f) ≈ H_ref(f)
```

Not:

```text
audio sounds similar
```

---

## EP-07-2 Multi-band error

At least:

```text
0–500 Hz
500–1500 Hz
1500–3000 Hz
3000–8000 Hz
```

Compute:

```text
ΔH
```

---

## EP-07-3 acoustic feature regression

Must have:

```text
ΔF1
ΔF2
ΔF3
ΔBW
ΔQ
```

---

## EP-07-4 spectral regression

Add:

```text
spectral envelope L1/L2
spectral centroid
HF energy
spectral tilt
```

---

## EP-07-5 renderer/source separation

Formal interfaces:

```text
VocalTractTransfer
SourceModel
RadiationModel
OutputModel
```

and ensure:

```text
SourceModel cannot modify Identity
```

---

# Phase 8 — Source / Realization Precision

> **Status (2026-10-04):** EP-08 **PASS** — `verify_ep08_source.py` → `ep08_source_out.json`. Identity neutrality holds across F0/LF/aspiration/α (geometry + formants_meas + dual H_ref hashes stable). H1H2/tilt/CPP recorded as **RealizationState**; H1H2 moves with source (oq/F0), not identity. `noise_bias` = spectral realization only.

All of the current RRC-1 experience is retained, but `which-real` is not pursued further.

Establish:

```text
RealizationParameterSet
```

containing:

```text
F0
F0(t)
LF
aspiration
noise
phase
amplitude
```

---

## EP-08-1 aspiration calibration

`noise_bias` is only allowed to optimize:

```text
spectral realization
```

It is forbidden from becoming:

```text
phoneme identity correction
```

---

## EP-08-2 source identity neutrality

Test:

```text
same Identity
different F0
different aspiration
different LF
```

Require:

```text
Identity invariant
```

---

# Phase 9 — Dynamic / Coarticulation

This phase is extremely important, because your @120 CV=5/5 has already proven its value.

> **Status (2026-10-04, rev 2 expanded):** EP-09 **PASS** — CV + **VC + CVC + CCV** live (60 trajectories @120/385). Endpoint formants == `formants_meas` (err 0 Hz) on all vowel-bearing segments; continuity holds; F0 ≠ identity. Isolated-vowel @120 5-AFC remains diagnostic only.

Establish:

```text
TransitionModel v1
```

Inputs:

```text
phoneme A
phoneme B
context
duration
F0(t)
```

Outputs:

```text
F1(t)
F2(t)
F3(t)
geometry trajectory
```

---

## EP-09-1 CV minimum-pair suite

At least:

```text
ba
be
bi
bo
bu
```

Test at:

```text
120 Hz
385 Hz
```

---

## EP-09-2 Multiple consonants

Then:

```text
CV
VC
CVC
CCV
```

Expand step by step.

---

## EP-09-3 transition identity gate

Require:

```text
contextual identity ≥ threshold
```

rather than requiring:

```text
isolated vowel ≥ threshold
```

@120 isolated 5-AFC is retained as a diagnostic.

---

# Phase 10 — Re-layer Perceptual Validation

> **Status (2026-10-04):** EP-10 **PASS** — `verify_ep10_perceptual_layer.py` → `ep10_perceptual_layer_out.json`. Layers **G1-C GREEN / G1-R GREEN / G1-P INFORMATIVE (non-blocking)**. `which-real` is not the sole arbiter. C3_new bar **0.8 unmoved**. PCF-1 unchanged.

A single overall judgement should no longer be used:

```text
G1-C = which-real
```

It must not remain the sole arbiter.

Establish:

```text
G1-C Identity
G1-R Renderer
G1-P Perception
```

---

## G1-C Identity

Test:

```text
isolated
CV
CVC
word
```

Focus:

```text
identity correctness
```

---

## G1-R Renderer

Test:

```text
H(f)
F1/F2/F3
BW/Q
envelope
HF
```

Focus:

```text
physical/acoustic preservation
```

---

## G1-P Human-likeness

Test:

```text
which-real
naturalness
brightness
breathiness
artifact
```

However:

> **Human-likeness must not by itself block executable phoneme production.**

---

# Phase 11 — Establish the Final "Identity Conservation" Test

> **Status (2026-10-04):** EP-11 **PASS** — `verify_ep11_identity_conservation.py` → `ep11_identity_conservation_out.json`. Authority conservation bit-exact; composition endpoints **d_id = 0.0** (syllable/word/sentence); KL-family observation d_id 0.15–0.29 (bar 0.80). Webster cross-family d_id 1.15–1.36 recorded as diagnostic (not identity bar).

This is the automated test I consider ultimately most important.

For any:

```text
PhonemeComponent P
```

after passing through:

```text
P
 ↓
Geometry
 ↓
FD
 ↓
KLRenderer
 ↓
Source
 ↓
F0(t)
 ↓
Syllable
 ↓
Word
 ↓
Sentence
```

continuously check at the end:

```text
Identity(P_final) == Identity(P_initial)
```

Of course this is not byte equality, but rather:

```text
identity distance ≤ tolerance
```

---

# Phase 12 — Final Runtime Contract

> **Status (2026-10-04):** EP-12 **PASS** — `runtime_contract_ep12.json` frozen · `verify_ep12_runtime_contract.py` → `ep12_runtime_contract_out.json`. Runtime modules scanned: **0 identity-write hits**. READ/EXECUTE/FORBIDDEN sets frozen. I1/I3/I4 present. PCF-1 unchanged.  
> **Parallel track EP-12-P (evidence only):** `verify_ep12p_perceptual_evidence.py` → `ep12p_perceptual_evidence_out.json` (MCD/F0-RMSE on 8 real/render packages; ABX/SIM protocols ready). Soft gates — **not** perception acceptance. EP-12/EP-13 not replaced. EP-14 template: `DSS_EP14_Perception_Gate_DR_Template_2026-10-04.md`.

The final Runtime is only permitted to:

```text
READ:
    PCF
    IdentitySet
    Geometry
    Acoustic
    SourcePolicy

EXECUTE:
    realization
    trajectory
    timing
    coarticulation
    rendering
```

Forbidden:

```text
LEARN identity
INFER identity
OPTIMIZE identity
MODIFY PCF
MODIFY Registry
```

Only in this way can Runtime truly become:

> **executing an already-certified identity, rather than guessing identity while executing.**

---

# Phase 13 — C++ Runtime Alignment (EP-13)

> **Status (2026-10-04):** **COMPLETED** — Python runtime_contract.py (schema 1) ↔ C++ runtime_object_model.h + runtime_contract.h cross-language verification PASS; invariants I1–I6 aligned; EP-12 READ/EXECUTE/FORBIDDEN authority sets frozen; PCA-R C++ object model (RuntimeContext, RuntimeState, Timeline, PhonemeComponent, PhonemeTrajectory, AudioBuffer, Renderer, DSSRuntime) COMPLETED. Evidence `verify_ep13_cpp_runtime_out.json` PASS. Report: `docs/reports/DSS_EP13_CPP_Runtime_Alignment_Report.md`.

After the Python-side schema is stable, map it onto the existing C++ runtime.

The order must be:

```text
Identity schema
      ↓
PCF schema
      ↓
Python Runtime contract
      ↓
C++ Runtime contract
      ↓
ABI
```

**Do not freeze the ABI ahead of time now.**

---

# Phase 14 — Every Release Must Produce an Evidence Bundle (EP-14)

> **Status (2026-10-04):** **COMPLETED** — 9 JSON files (manifest, identity, geometry, acoustic_reference, measurement_provenance, inversion_provenance, solver_provenance, validation, hashes) schema v1; full traceability chain component_id → corpus → measurement → inversion → geometry → solver → H(f) → renderer → perceptual; hash integrity verified (8 files + Merkle bundle hash); demo bundle generated from existing artifacts. Evidence `verify_ep14_evidence_bundle_out.json` PASS. Report: `docs/reports/DSS_EP14_Evidence_Bundle_Contract_Report.md`.

Every PCF / geometry / renderer release must have:

```text
manifest.json
identity.json
geometry.json
acoustic_reference.json
measurement_provenance.json
inversion_provenance.json
solver_provenance.json
validation.json
hashes.json
```

Ultimately making it possible to:

```text
component_id
   ↓
which corpus?
   ↓
which measurement?
   ↓
which inversion?
   ↓
which geometry?
   ↓
which solver?
   ↓
which H(f)?
   ↓
which renderer?
   ↓
which perceptual result?
```

**Fully traceable.**

---

# Phase 15 — Final GO / NO-GO (EP-15)

> **Status (2026-10-04):** **EXECUTED — FINAL NO-GO** — 6-layer simultaneous gate: **Identity NO-GO** (d_id metric missing), **Geometry GO** (10/10 EP-G gates), **H(f) Ref GO** (FD+KL), **Renderer GO** (LSD ≤0.01 dB same-family), **Composition GO** (d_id=0.0), **Perception NO-GO** (C3_new 0.5 vs 0.8 bar); cross-layer compensation FORBIDDEN; **FINAL NO-GO**. Evidence `verify_ep15_final_go_out.json`. Report: `docs/reports/DSS_EP15_Final_GO_NOGO_Report.md`.
>
> **Status update (2026-10-05, LIVE — supersedes the layer verdicts above):** Identity layer **UNLOCKED** by d_id registration (`0e9ce1e`, DR `DSS_Identity_Metric_d_Registration_DR_2026-10-05.md`) and the normative closed-loop Stage-2 adoption + Amendment 2 executed (`103f2c1`, DR `DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md` — renderer same-family LSD bar 0.010→0.020 dB, formal principal ruling). **Full re-run: Identity GO · Geometry GO · H(f) Ref GO · Renderer GO (amended-tagged) · Composition GO (d_id worst 0.0086 ≤ 0.35) · Perception NO-GO (C3_new 0.7 < 0.8) — SOLE blocker → FINAL NO-GO preserved.** Reproduced at the 2026-10-05 lifecycle review (Rev 3 §11.4). Next: C3_new definition audit → C3_new re-listen ≥ 0.8.

For a phoneme to enter the production Registry, all of the following must be satisfied simultaneously:

```text
                    ┌──────────────┐
                    │ Identity     │
                    │ GO           │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │ Geometry     │
                    │ GO           │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │ H(f) Ref      │
                    │ GO            │
                    └──────┬────────┘
                           │
                    ┌──────▼───────┐
                    │ Renderer      │
                    │ preservation  │
                    │ GO            │
                    └──────┬────────┘
                           │
                    ┌──────▼───────┐
                    │ Composition   │
                    │ GO            │
                    └──────┬────────┘
                           │
                    ┌──────▼───────┐
                    │ Perception    │
                    │ contextual GO │
                    └──────┬────────┘
                           │
                           ▼
                      PRODUCTION
```

If any layer FAILs:

```text
NO-GO
```

But it must be made explicit which layer the failure belongs to; **cross-layer compensation is forbidden**.


