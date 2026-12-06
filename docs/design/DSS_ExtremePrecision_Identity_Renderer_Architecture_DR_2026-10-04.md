# DSS Extreme-Precision Identity / Renderer Architecture DR

**Date:** 2026-10-04 · **Status:** **ADOPTED (architecture freeze)** · **EP id:** EP-00 (from `DSS_Extreme-Precision_Execution_Checklist_v1.md`) · **Parent:** `Extreme_Precision_Phoneme_Identity_Construction_and_Reproducible_Phoneme_Rendering.md` (Architecture v2) · **Plan:** `DSS_Identity_Factory_and_Renderer_Fidelity_Master_Plan_2026-10-04.md` (rev 3, GO WITH AMENDMENTS) · **Review:** `Third-Party_Review_of_DSS_Identity_Factory_and_Renderer_Fidelity_Master_Plan.md`

**Scope:** freeze architectural boundaries and authorities for the Extreme-Precision mainline. **Does not** change PCF-1, P0/P1, formants_meas, geometry representation, KAN, Zbio, or Runtime object model.

---

## 0. Why this DR exists

Evidence already exists as separate validated fragments (P0/P1/RQD/RRC/PCA/Runtime/G1-C). Extreme-precision work must organize them into **one production chain** that cannot overstep authority, cannot be circularly defined, is traceable, and is reproducible — so later upgrades (BW/Q, H(f), dynamic identity, 19→44 VOI, C++) never fix a downstream miss by mutating upstream identity.

---

## 1. Top-level layer split (EP-00-1)

```text
Identity ≠ Geometry ≠ Acoustic realization ≠ Renderer ≠ Perception
```

```text
Real corpus
    → IdentityFactory (offline)
    → PCF / IdentitySet
    → GeometryInversion (constrained, candidate set)
    → Forward Physics (FD / validated Webster / KL arbitration)
    → H_ref(f)
    → Renderer (KL)
    → H_render(f)
    → Realization (F0, LF, noise, phase)
    → Contextual Perception (syllable / word / sentence)
```

**Directional law:** Identity → Geometry → Physics → Waveform.  
**No downstream optimization may redefine Identity.**

---

## 2. Five authorities (EP-00-2)

| Authority | Sole responsibility | In-repo carrier (today) |
|:--|:--|:--|
| **Measurement** | real-corpus measurement | `data03_stg2_real_geo.py`, LPC/harm-env instruments |
| **Identity** | what the phoneme is | `phoneme_component` IdentitySpec + geo-lib `formants_meas` + PCF |
| **Geometry** | physical carrier (a19/a44) | PhysicalSpec / GeometryAdapter (D6/D7) |
| **Renderer** | geometry + source → audio | `kl_renderer.py` (kl44) + `tract/source_interface.py` |
| **Perceptual** | human/contextual validation | G1-C C1–C8 / C3_new / syllable-level tasks |

**Gate: no single module may hold more than one authority.**  
Component validity ≠ Renderer certification remains operational (objects, not convention).

---

## 3. Reverse-write prohibition (EP-00-3)

**Forbidden (never):**

```text
Renderer ─X→ Identity
Geometry ─X→ Identity
Source ─X→ Identity
Realization ─X→ Identity
Perception ─X→ Identity
Runtime ─X→ IdentityFactory
```

**Permitted:** Perception / Renderer / Geometry → **validation only** (IG-3 judges; FAIL → ABORT).

Real corpus remains the **identity authority**. External literature (Hillenbrand, Fant, Story, Maeda, Stevens, Lobanov, …) is **prior / bound / sanity-check only** — never a silent identity target.

---

## 4. Protected frozen surface (EP-00-4)

These gates **must not** be reopened by the Extreme-Precision project:

| Surface | State |
|:--|:--|
| P0 dual-domain identity | CLOSED |
| P1 geometry (5-D official; 19→44 DEFERRED) | CLOSED |
| Runtime object model I1–I6 | FROZEN |
| Single-Memory-Body v0 | PASS |
| Syllable/Word/Sentence composition | CLOSED |
| D-RTF (B1–B6) | CLOSED_ALL_MET |
| PCF-1 | FROZEN |
| A12 α≤0.3 engineering budget | unchanged |
| F0 product band 80–700 Hz | unchanged |
| Forbidden levers (centroid, β-for-C3, bar 0.8) | unchanged |

---

## 5. Binding amendments from third-party review

| ID | Rule |
|:--|:--|
| **AM-1** | A-METRIC: discriminability + human-confusion topology + **no artificial over-separation** (not 100% pair separation). |
| **AM-2** | A-ANCHOR ±50 Hz = **Identity Regression Guard** only; precision is evidence-derived. |
| **AM-3** | A3 6-constraint inversion = **CHALLENGER** (baseline-3 vs 6; material gain > instability). |
| **AM-4** | B3 lattice refinement = **challenger**; must prove effective area function / transfer operator unchanged. |
| **AM-5** | First execution phase = **A0 → A1 → A2 → A4** only. Do not parallel-launch B2/B3/B4/B5 with IdentityFactory. |

---

## 6. Named objects this freeze authorizes to exist (later phases)

Phase-0/1 acceptance is **formal objects**, not “code finished”:

```text
this DR
  ├── IdentityFactory v1          (offline; IF-G01…IF-G06)
  ├── Identity Schema v1          (MeasuredAcousticIdentity + ObservationContext + PhonemeIdentitySet)
  ├── PCF Adoption Gate v1
  └── Evidence Bundle Contract v1 (manifest / identity / geometry / H_ref / provenance / hashes)
```

PCF-1 is **not** modified in place. PCF-2 is a **new version** with canonical retained for Runtime determinism.

---

## 7. Inversion and metric contracts (preview)

- Inversion output = **GeometryCandidateSet** (Pareto: formants, smoothness, CSA, F3 collateral, passivity, tube validity) — not a single-best illusion.
- Objective layers: F1–F3 → BW/Q (diagnostic first) → H(f) → dynamic trajectory. Do not mix all into one scalar from day one.
- Identity metric `d_id` is declared-regime and continuous; weights derived from measured cluster distribution; recalibration is recorded in the gate suite, never silently loosened.
- F4 / zeros: **diagnostic / class-specific**, not primary identity constraints until reliability is proven.

---

## 8. GO conditions (preview of Phase-15; not executed here)

Production Registry entry requires **simultaneous** GO on:

1. Identity · 2. Geometry · 3. H_ref · 4. Renderer identity preservation · 5. Composition · 6. Contextual perception  

Cross-layer compensation is forbidden. Failure names its layer.

---

## 9. Decision

| | |
|:--|:--|
| **Architecture freeze** | **ADOPTED** |
| **PCF-1 / P0 / P1 / Runtime** | **unchanged** |
| **Next executable step** | EP-01 IdentityFactory v1 (checklist) — packaging of the existing measure→invert→verify chain + provenance/uncertainty |
| **First phase bar** | A0→A1→A2→A4 evidence JSONs; then PCF-2 candidate + Reference H(f) + R-POS/R-BW/R-SHAPE |

**Standing rule:** extreme precision = *describing the real identity space accurately*, not adding unbounded DOF or chasing envelopes. Any DOF increase must show provable information gain (VOI) before adoption.
