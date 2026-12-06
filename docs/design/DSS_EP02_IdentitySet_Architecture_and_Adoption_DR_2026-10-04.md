# DSS EP-02 — IdentitySet Architecture & Adoption DR v1

**Date:** 2026-10-04  
**Status:** **ADOPTED FOR IMPLEMENTATION** (subject to IS-G01…IS-G08)  
**Phase:** EP-02  
**Depends on:** EP-01 IdentityFactory v1 — IF-G01…G06 = 6/6 PASS (`identity_factory_out.json`)  
**Supersedes:** None  
**PCF-1 status:** FROZEN / UNMODIFIED  
**PCF-2 status:** NEW CANDIDATE VERSION ONLY  
**Source opinion:** `D:\Docs\当前和接下来的意见.md` (2026-10-04)

---

## 1. Decision

DSS extends phoneme identity from a single canonical representation to:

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

But:

```text
IdentitySet ≠ automatic identity replacement
```

IdentitySet construction is **offline identity construction / evidence organization**.

```text
PCF-1
  ├── remains frozen
  └── remains current identity authority

IdentitySet
  ▼
PCF-2 candidate
  ▼
identity regression
  ▼
adoption gate
  └── only PASS → Registry new version
```

Without adoption-gate PASS, PCF-2 SHALL NOT replace PCF-1.

**Core principle:** IdentitySet expands identity *expression*; it does not change the current identity *authority*.

---

## 2. Motivation

EP-01 proved measurement provenance, ObservationContext, deterministic aggregation, uncertainty, geometry provenance, and reproducible packages — but primarily emits **canonical identity evidence**. It cannot fully represent within-vowel variation, speaker/register variation, exemplar structure, cluster structure, or measurement distribution.

EP-02 therefore does **not** redefine phoneme identity. It builds:

> Identity distribution → canonical + exemplar + cluster representation.

---

## 3. Architectural invariants

### EP2-I01 — PCF-1 must not be modified

EP-02 SHALL NOT modify `pcf1_canonical_phonemes.json`. Any PCF-1 content change is an EP-02 scope violation.

### EP2-I02 — canonical ≠ IdentitySet

canonical = registered canonical reference. IdentitySet = canonical + real exemplars + clusters + distribution + uncertainty + regime/context.

```text
canonical ⊂ IdentitySet
IdentitySet ≠ canonical replacement
```

### EP2-I03 — Runtime read-only

Runtime MAY read IdentitySet/PCF and select an approved exemplar/cluster under registered realization policy. Runtime MUST NOT create/infer/optimize/rewrite identity, call IdentityFactory, or modify Registry.

### EP2-I04 — Geometry must not redefine Identity

Keep I3: Geometry = physical carrier; Identity = registered target. A geometry candidate that realizes some cluster more easily must not reverse-edit the identity target.

### EP2-I05 — Regime is evidence context, not a new phoneme

`/a/` under low/mid/high-F0 observation remains `phoneme_id = a`, not `a_low` / `a_mid` / `a_high`, unless a future architecture decision says otherwise.

---

## 4. IdentitySet data model (v1)

See `identity_factory/identity_set.py` (`PhonemeIdentitySet`). v1 does **not** require: full H(f), BW/Q production targets, F4 production targets, zeros, dynamic trajectories (EP-03+).

---

## 5. Canonical policy

Current canonical remains **geo-library `formants_meas`**. EP-02 forbids auto-replacing canonical with cluster centroid, window mean, speaker-normalized mean, or inversion result. Canonical change path is only: new evidence → new PCF version → identity regression → adoption gate → Registry.

---

## 6. Exemplar selection

Exemplars are **representative identity witnesses**, not averages:

- `/a/` high-F1 region · `/i/` high-F2 · `/u/` low-F1+F2 · `/e/`,`/o/` by measured F2 structure

Every exemplar keeps `observation_ref`, `q_g`, ObservationContext, provenance — never F1/F2/F3 alone.

---

## 7. Cluster construction

Clusters are **observed identity distribution**, not invented vowel subclasses. Cluster count SHALL NOT be fixed arbitrarily.

**EP-02 v1 execution constraint (binding):** start with deterministic candidate comparison of **K = 1, 2, 3 only**. Treat “is there real cluster structure?” as an experimental result. Do not ship complex clustering to prove IdentitySet has value.

Keep a larger K only if it yields stable within-cluster reduction + between-cluster separation + reproducibility. If evidence does not support K > 1, then **K = 1 is a valid result**.

---

## 8. Speaker / register handling

Speaker normalization / register partition are **selection / analysis coordinates**, not new identity dimensions. `speaker_class` is cluster metadata only.

---

## 9. Continuous identity distance (interface only)

EP-02 establishes the metric interface; it does **not** freeze production weights:

```text
d_id = w_p · position_distance + w_s · spacing_distance
position_distance = normalized ΔF1/F2/F3
spacing_distance  = normalized Δ(F2/F1, F3/F2)
```

Do not fake BW/Q precision before EP-03 reliability.

---

## 10. Required EP-02 gates

| Gate | PASS condition |
|:--|:--|
| **IS-G01** | schema for canonical / exemplars / clusters / distribution / uncertainty / regime / provenance |
| **IS-G02** | PCF-1 canonical == EP-02 canonical reference (sha/values unchanged) |
| **IS-G03** | every exemplar traces exemplar → observation → corpus → IdentityFactory package |
| **IS-G04** | same input + algorithm + seed + params → bit-identical cluster assignment / package hash |
| **IS-G05** | no artificial 100% separation; real overlap allowed; structure must be evidenced |
| **IS-G06** | after EP-02: PCF-1 sha unchanged, Registry unchanged, Runtime code unchanged |
| **IS-G07** | distribution preserves N / median / IQR / quantiles; clustering does not erase variation |
| **IS-G08** | full pipeline rebuild is deterministic (assignment, cluster IDs, package contents, sha16) |

---

## 11. PCF-2 policy

EP-02 emits `pcf2_candidate_phonemes.json` with status **PCF-2-CANDIDATE** — not `pcf2_canonical_phonemes.json`. Lifecycle: PCF-1 frozen incumbent → IdentitySet → PCF-2 candidate → identity regression → adoption gate → PASS=Registry new version / FAIL=retain evidence.

---

## 12. Adoption rule

PCF-2 SHALL NOT be adopted merely for more data/clusters/fields. Minimum evidence: canonical preservation + exemplar provenance + cluster reproducibility + uncertainty preservation + identity metric sanity + no regression against PCF-1.

---

## 13. Forbidden actions (EP-02)

1. modify PCF-1 in place; 2. rewrite `formants_meas`; 3. replace canonical with cluster centroid automatically; 4. use geometry inversion to define identity; 5. call IdentityFactory from Runtime; 6. use KAN/NN to generate identity; 7. force 100% class separation; 8. introduce F4/BW/Q as mandatory production targets before EP-03; 9. reopen 19→44 merely because clusters exist; 10. use perceptual `which-real` as an identity-construction gate.

---

## 14. Evidence package

```text
identity_set_schema.json
identity_set_candidate.json
identity_set_clusters.json
identity_set_metrics.json
identity_set_provenance.json
verify_identity_set.py
identity_set_out.json
```

---

## 15. Exit criteria

Close as **EP-02 IDENTITYSET CLOSED** when IS-G01…G08 PASS, PCF-1 unchanged, and PCF-2 candidate reproducible.

Valid success state if IdentitySet does not yet show material benefit over canonical:

```text
EP-02 PASS — IdentitySet diagnostic/evidence layer
PCF-2 adoption = DEFERRED
```

---

## 16. Relationship to EP-03

```text
EP-01 → EP-02 → EP-03 BW/Q diagnostic → metric extension → A3 six-constraint inversion challenger
```

EP-02 must not assume BW/Q = production identity truth before EP-03 establishes reliability.

---

## 17. Final architectural statement

A phoneme is not one arbitrary average:

```text
Phoneme identity
= canonical reference
+ observed exemplars
+ supported clusters
+ distribution
+ uncertainty
+ regime-aware provenance
```

while preserving Identity ≠ Geometry ≠ Source ≠ Renderer ≠ Perception. IdentitySet expands the **evidence representation of identity**; it does not grant runtime permission to redefine identity.
