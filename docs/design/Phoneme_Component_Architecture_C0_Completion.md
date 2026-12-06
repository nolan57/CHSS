# Phoneme Component Architecture — Evaluation and C0 Completion

**Date:** 2026-10-02 · **Status:** ADOPTED (this record)  
**Evaluates:** `docs/design/Phoneme_Component_Architecture_from_Existence_and_Boundary_Localization_Experiments.md`  
**Basis:** D3 frozen three-layer result (`docs/reports/D3-R0_EXISTENCE_REPORT.md`) + structured-sensitivity local slopes ≤0.05 Hz vs 58 Hz finite NSF drift  
**Authority alignment:** freeze record `DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md` (contracts unchanged)  
**Evidence:** `DSS_project/phoneme_component_c0_out.json` (18/18 PASS) · `component_migration_v1/regression_report.json` (PASS)

> **Standing parallel state:** `D3-R2 HOLD ∥ C0 GO`  
> D3-R2 answers *whether a Renderer can be certified identity-preserving*.  
> C0 answers *how identity / physics / renderer / observable become independently replaceable objects in code*.  
> These problems are orthogonal. Do not hold Component infrastructure on NSF certification.

**Addendum 2026-10-03 (F0 coverage freeze):** see §11 — production singing range **\(F_0\in[80,700]\) Hz**; 120 Hz **must remain in scope**; 385 Hz PASS is one certified regime only; continuous coverage across the band is the product goal.

---

## 0. Evaluation of the design document

| # | Design claim | Judgment | Disposition |
|:--|:--|:--|:--|
| 1 | Registry → Component → RendererBinding → Trajectory → Audio | Correct direction | **ADOPT**; freeze diagram already inserts Identity Guard — keep it |
| 2 | Component = what it is · Renderer = how it sounds · Trajectory = how it connects | Matches freeze P1–P4 | **ADOPT**; add *Acceptance = whether identity survived* |
| 3 | `component_id` versioning (`zh.a.v1`) | Correct; language ≠ speaker | **ADOPT**; use `ns::phoneme::version` (already `canon::a::pcf1-…`) |
| 4 | Pure data + contract layer, **no NN in C0** | Correct isolation | **ADOPT** |
| 5 | \(N\) components + 1 shared renderer | Matches | **ADOPT** |
| 6 | Physics solver = Component realization source | Matches geo-lib identity authority | **ADOPT** |
| 7 | ComponentValidator at registration | Needed | **ADOPT** as `COMPONENT-G/I/P/R/V/C/D*` |
| 8 | Pluggable IdentityContract (P1.3 ≠ A5) | Critical D3 finding | **ADOPT strongly** — identity above Renderer |
| 9 | Consonant sketch (`/p/`, `/s/`) | Good shape | **HOLD** until C3/C4 |
| 10 | Directory tree under `dss/` | Conflicts with `DSS_project/` colocate rule | **REJECT layout**; modules live in `DSS_project/` |
| 11 | Phase names C0–C6 as first written | Collides with C1 recipe / gate namespace | **RENAME** (see §2); execution still gated by PCF-* |
| 12 | Missing Identity Guard / Acceptance Principle | Gap vs freeze §2.3 / §8 | **ADD** as first-class |
| 13 | Missing three-way Component contract split | Gap vs D3 mapping | **ADD** Identity / Physical / Realization |
| 14 | Missing Renderer certification ≠ Component validity | Gap vs D3-R0.1 | **ADD** certification matrix |
| 15 | Missing regime-aware Observable | Gap vs D3-R0.2 (220 Hz) | **ADD** `ObservationContext` |

**Verdict:** **ADOPT — WITH API REVISION AND EXECUTION NAMESPACE FIX.**  
The design is the correct post-D3 architectural transition. It must be completed with the freeze-record contracts (IG-*, Acceptance Principle, G1-A/B/C) and the D3 three-layer split. It does **not** overturn PCF-* evidence or frozen identity authority.

---

## 1. Frozen D3 basis (do not re-derive)

```text
F_representation ≠ ∅                         (D3-R0  CLOSED / NON-EMPTY)
R_NSF(F_representation) ⊄ F_identity         (D3-R0.1 CLOSED / PIPELINE)
h_P13 ≠ h_peak                               (D3-R0.2 CLOSED / OBSERVABLE-REGIME)
max_k |dF1/dλ| ≤ 0.05 Hz  vs  |ΔF1| ≈ 58 Hz  (structured sensitivity)
⇒ ΔF1 ≉ J_R Δm   — finite renderer map / mel re-extraction, not local anisotropy
D3-R2 HOLD  — entry = renderer-independent identity contract
```

**Design requirement derived:** the Component **must not** assume \(R(C_I)\subseteq C_I\).  
Identity Contract lives **above** the Renderer:

```text
              Component
                  │
          Identity Contract
                  │
       ┌──────────┴──────────┐
       │                     │
    Physics              Renderer
       │                     │
       └──────────┬──────────┘
                  ▼
                Audio
                  │
                  ▼
             Observables
                  │
                  ▼
          Identity Contract
```

Call shape is `component.identity_contract.validate(observation)` — **never** `renderer.validate(audio)`.  
Renderer FAIL ≠ Component invalid. Example: `NSF identity preservation = FAIL` while `/a/v1 = VALID COMPONENT`.

---

## 2. Phase naming (frozen)

Original design C0–C6 collided with C1 recipe / gate IDs. Use **PCA-*** for the architecture track; PCF-* remains execution authority for experiments.

| PCA | Content | Status |
|:--|:--|:--|
| **PCA-0 / C0** | Component Contract infrastructure (C0.1–C0.7) | **DONE** (this record) |
| **PCA-1 / C1** | `/a i u/` migration (old ≡ component) | **DONE** structural/state |
| **PCA-2 / C2** | Component certification reports | OPEN |
| **PCA-3 / C3** | sonorant / nasal expansion | LOCKED until PCA-2 |
| **PCA-4 / C4** | stop / fricative expansion | LOCKED |
| **PCA-5 / C5** | speaker adaptation | LOCKED (PCF-6 lock stands) |
| **PCA-6 / C6** | trajectory / coarticulation | LOCKED (Continuous LOCKED) |

Parallel experiment track unchanged: `PCF-*` (see freeze record).  
`D3-R2 HOLD ∥ PCA-0/1 GO` — NSF certification is **conditional**, not a blocker.

---

## 3. Three contracts (frozen mapping D3 → code)

| Contract | Question | Code object | D3 layer |
|:--|:--|:--|:--|
| **Identity** | Which phoneme is this? | `IdentityContract` (P13 / Peak / IG3, pluggable) | Representation |
| **Physical** | Do geometry / articulation constraints hold? | `PhysicalContract` | Pipeline inputs |
| **Realization** | Does this Renderer preserve identity? | `RealizationContract` → `CertificationReport` | Pipeline map |

Plus **Observable** (regime-aware): `Observable.measure(audio, ObservationContext)` where context carries **F0, signal regime, harmonic spacing, expected resolution, α**.  
Without this, the 220 Hz case again yields the false attribution `F1 estimator FAIL → phoneme FAIL`.

---

## 4. C0.1–C0.7 deliverables (implemented)

| Phase | Module | Role |
|:--|:--|:--|
| C0.1 | `phoneme_component.py` | `PhonemeComponent` / `IdentitySpec` / `PhysicalSpec` / `ArticulationSpec` / `ComponentState` / `instantiate()` |
| C0.2 | `phoneme_registry.py` | `PhonemeComponentRegistry` + mandatory register-time validation |
| C0.3 | `phoneme_component.py` | `P13IdentityContract` / `PeakIdentityContract` / `IG3SignatureContract` |
| C0.4 | `phoneme_component.py` | `PhysicalContract` (G01–G04) |
| C0.5 | `phoneme_component.py` | `Renderer` Protocol + multi `RendererBinding` |
| C0.6 | `phoneme_component.py` | `Observable` Protocol + `ObservationContext` / `Observation` |
| C0.7 | `component_validator.py` + `verify_phoneme_component_c0.py` | `COMPONENT-G/I/P/R/V/C/D*` gates + renderer certification matrix |

**Hard-coded layer rules in code:**

```text
Registry    what phonemes exist          not sound generation
Component   what this phoneme is         not speaker texture
Physical    geometry → constraints       not language identity
Renderer    realization / texture        not define phoneme
Observable  measure under regime         not modify the model
Acceptance  judge (IG-3 ABORT)           not repair
```

---

## 5. Revised Component API (frozen)

```python
@dataclass(frozen=True)
class PhonemeComponent:
    component_id: str

    identity: IdentitySpec
    physical: PhysicalSpec
    articulation: ArticulationSpec

    identity_contract: IdentityContract
    physical_contract: PhysicalContract

    renderer_bindings: tuple[RendererBinding, ...]
```

```python
class Renderer(Protocol):
    def render(self, component, state) -> Audio: ...

class Observable(Protocol):
    def measure(self, audio, context: ObservationContext) -> Observation: ...

class RendererCertification:
    def evaluate(self, component, renderer, test_matrix) -> CertificationReport: ...
```

**Component validity ≠ Renderer certification.**  
The same `/a/` component may bind:

```text
/a.v1
 ├── PhysicsRenderer-v1   (KL / L3)
 ├── NSFRenderer-v1       (CONDITIONAL / FAIL rows at 300 α=0.1)
 └── FutureRenderer-v2
```

each with its own certification matrix (geometry compatibility / identity preservation / F0 rows / speaker adaptation). Never `Renderer = PASS` as a bare flag.

---

## 6. C1 migration — `/a i u/` acceptance line

**Criterion:** \(\mathrm{old\ pipeline} \equiv \mathrm{component\ pipeline}\) — architecture refactor, not model swap.

Artifacts (`DSS_project/component_migration_v1/`):

| File | Content |
|:--|:--|
| `a.json` `i.json` `u.json` | migrated Components |
| `migration_report.json` | registration gates |
| `regression_report.json` | old vs component equality |

Regression covers: geometry match · formants match · relative targets match · F0 grid `{120,220,300,385}` admitted · α `{0, 0.1}` admitted · state consistency · PhysicalContract on states · identity package preserved.

**Result:** `PASS` (structural + state).  
Audio bit-equality is **not** required for C1 — that is a **renderer certification** concern (PCA-2 / PCF-*), and NSF is currently **not** a certified renderer.

---

## 7. What C0 deliberately does *not* do

- No neural network in the Component layer.
- No NSF / R2Head training; no capacity expansion (`D3-R2 HOLD`).
- No claim that current NSF preserves identity.
- No personalization (PCF-6 LOCKED).
- No continuous composition (LOCKED).
- No consonant components yet (PCA-3/4).
- No silent threshold relaxation: IG-3 judges only; FAIL → ABORT.

---

## 8. Commands

```bash
cd DSS_project
python -X utf8 migrate_aiu.py
python -X utf8 verify_phoneme_component_c0.py
```

Evidence:

| Artifact | Path |
|:--|:--|
| C0 gate | `phoneme_component_c0_out.json` (18/18 PASS) |
| C1 migration | `component_migration_v1/migration_report.json` |
| C1 regression | `component_migration_v1/regression_report.json` |
| Schema | `phoneme_component.py` |
| Registry | `phoneme_registry.py` |
| Certification | `component_validator.py` |

---

## 9. PCA-2 Component Certification (CLOSED / GATED)

**Date:** 2026-10-02 · **Gate:** `verify_phoneme_component_pca2.py` **30/30 PASS** (`phoneme_component_pca2_out.json`)  
**Generator:** `certify_components.py` → `component_certificates/{a,i,u}.json` + `certification_report.json`

### 9.1 Entry gates (all HOLD)

| # | Gate | Status |
|:--|:--|:--|
| 1 | C0.1–C0.7 | PASS 18/18 |
| 2 | PCA-1 `/a i u/` migration | PASS |
| 3 | D3 evidence **bound**, not reinterpreted | PASS |
| 4 | Continuous / PCF-6 LOCKED | HOLD |

### 9.2 Objective (frozen)

```text
D3 evidence  →  per-component certificates  →  renderer-specific certification matrix
```

**Not:** `D3 → train another model`.

### 9.3 Certificate shape

```text
ComponentCertificate
├── IdentityContract   estimator · regime · thresholds · evidence
├── PhysicalContract   geometry · constraints · evidence
├── RealizationContract renderer · per-regime matrix · overall
├── ObservableContract P1.3 · A5 · regime restrictions · ambiguity flags
└── CertificationStatus component_valid · renderer_certified · production_ready
```

### 9.4 `/a/` certificate (canonical form)

```text
Component validity     VALID
PhysicalContract       PASS
IdentityContract       PASS
ObservableContract:
    P1.3: VALID
    A5[F0=120]: usable
    A5[F0=220]: OBSERVABLE-LIMITED
NSFRenderer-v1 Realization:
    F0=120             PASS
    F0=220             OBSERVABLE-LIMITED
    F0=300 α=0.1       FAIL     (R_NSF(C_I) ⊄ C_I)
    F0=300 α=0         PASS
    F0=385             PASS
    α=0.2 / α=0.3      FAIL     (D1 cliff; A12 = engineering budget)
Renderer certification: CONDITIONAL / NOT PRODUCTION-CERTIFIED
production_ready:       False
```

**Hard rule (machine-checked):** NSF FAIL rows do **not** collapse to `/a/ = FAIL`.  
\(\boxed{\text{Component Validity} \neq \text{Renderer Certification} \neq \text{Observable Identifiability}}\)

### 9.5 PCA-2 outcome → Realization Quality Track candidates

| Regime | NSF | May enter Realization Quality Track? |
|:--|:--|:--|
| F0=120 | PASS | candidate (still needs G1-C) |
| F0=385 | PASS | candidate (still needs G1-C) |
| F0=300 α=0 | PASS | candidate |
| F0=220 | OBSERVABLE-LIMITED | **no** until observable contract upgraded |
| F0=300 α=0.1 | FAIL | **no** (pipeline boundary) |
| α≥0.2 | FAIL | **no** (residual cliff) |

This is the **only** basis for later renderer/regime admission — do not pre-certify NSF.

### 9.6 DOC-MAINTENANCE (isolated)

```text
DOC-MAINTENANCE:
    README document-map row replace (string-match miss on first patch attempt)
    STATUS: RESOLVED (context-aware re-patch applied)
    IMPACT: NONE on C0/PCA-1/PCA-2 runtime gates
```

---

## 10. Frozen state after PCA-2 — **PCA PHASE COMPLETE / MAINLINE PAUSED**

```text
D3-R0     CLOSED
D3-R0.1   CLOSED
D3-R0.2   CLOSED
D3-R1     CLOSED
D3-R2     HOLD
PCA-0     CLOSED / GATED
PCA-1     CLOSED / GATED
PCA-2     CLOSED / GATED
Continuous LOCKED
PCF-6     LOCKED
PCA-3+    LOCKED
NSF       NOT PRE-CERTIFIED
```

\[
\boxed{D3\text{-}R2\ HOLD \parallel PCA\text{-}0/1/2\ CLOSED}
\]

**Invariant:** \(\text{Renderer FAIL} \nRightarrow \text{Component FAIL}\).

**Reopen sequence (strict):** Realization Quality Track → G1-C → re-evaluate D3-R2.  
PCA-3+ stays LOCKED; next objective is **Renderer Realization Quality**, not Component identity change.

---

## 11. F0 Coverage Specification (frozen 2026-10-03)

### 11.0 PCA-3 Executable Component (2026-10-03)

Component is an **executable articulation unit**, not a mini-renderer:

```text
PhonemeComponent → ExecutionContext → PhonemeTrajectory → Renderer → wav
```

| Object | Meaning |
|:--|:--|
| `PhonemeComponent` | who I am |
| `ExecutionContext` | under what F0/register/speaker/context |
| `PhonemeState` | S(t) instant |
| `PhonemeTrajectory` | how S evolves (onset→stable→offset / transition) |
| `Renderer` | trajectory → continuous 44.1/48 kHz |

API: `initialize · plan · step · transition · validate · execute`  
`execute()` returns **trajectory only**. State machine: **onset / stable / transition / offset**.  
Same `component_id` across F0=120/385/600. Gate: `verify_pca3_executable.py` **8/8**.

**Source:** third-party singing-range review (public singing F0 ~70–100 Hz bass to 600–700+ Hz soprano; extremes ~73–1397 Hz not used as product gate).  
**Product goal:** reproduce **singing**, not only adult speech / a narrow sample band.

### 11.1 Three-tier coverage

| Tier | Range | Role |
|:--|:--|:--|
| **Production target** | \(\boxed{F_0\in[80,700]\ \mathrm{Hz}}\) | product must cover; not all certified yet |
| **Phase-1 certification grid** | 100 · **120** · 160 · 200 · 250 · 300 · **385** · 500 · 600 · 700 Hz | first RQ / G1-C matrix |
| **Extended / research** | 70–80 Hz · 700–1000+ Hz | full classical later; **not** current production gate |

MIDI-adjacent snapping of grid points is allowed.

### 11.2 Regime map (Phase-1)

| Regime | Band | Representative | Status (2026-10-03) |
|:--|:--|:--|:--|
| Low (bass) | 80–100 | 80 / 100 | NOT CERTIFIED |
| **Low-mid** | **120–160** | **120** | **FAIL — priority diagnostic** (`rq_diag_120_out.json`) |
| Mid | 200–250 | 200 / 250 | NOT CERTIFIED |
| Upper-mid | 300–400 | 300 / **385** | **385 PASS (G1-C v2)**; 300 open |
| High | 500–600 | 500 / 600 | NOT CERTIFIED |
| Very-high | 650–700 | 700 | NOT CERTIFIED |

### 11.3 Hard rules

1. **120 Hz MUST remain in scope.** It is **not** excluded from production because of a FAIL.  
2. **385 Hz PASS ≠ singing renderer certified.** It is **one** perceptually accepted regime inside the target band.  
3. **F0 change must not change Component identity** (context permission model).  
4. High F0 is **not** a pitch-shift of low F0 — R1–F0 interaction (soprano R1 ~300–800 Hz) and register transitions are first-class.  
5. Final product bar is **continuous** identity + realization + perceptual continuity on \([80,700]\), not isolated PASS points.  
6. Cliffs at register transitions must be diagnosed (renderer-induced vs natural register change).

### 11.4 Current coverage model

```text
DSS Singing F0 Coverage
Target:                 80–700 Hz
Certified now:          385 Hz          PASS (G1-C v2, smooth 44.1 kHz)
Required but open:      120 Hz          FAIL (F1 collapse candidate)
                        100,160,200,250,300,500,600,700   NOT YET CERTIFIED
Out-of-core:            <80 Hz · >700 Hz   (research / extended)
```

### 11.5 Objective (standing)

\[
\boxed{
\text{Component identity}
+
\text{renderer realization}
+
\text{perceptual continuity}
\ \text{ across } 80\!-\!700\ \mathrm{Hz}
}
\]

**Not:** optimize a handful of isolated G1-C PASS points.

### 11.6 Artifacts

| Item | Path |
|:--|:--|
| 120 diagnostic | `DSS_project/rq_diag_120_out.json` |
| G1-C v2 scores | `DSS_project/rq_g1c_v2_out.json` |
| Smooth 44.1 kHz render | `rq_render_44k.py` |
| Criteria table | `VERIFICATION_CRITERIA_INDEX.md` §16 |

Authority: `docs/reports/DSS_Project_Status_and_Forward_Plan_2026-10-02.md` · freeze record §11.

Three-word form unchanged: **Component owns identity. Renderer owns realization. Acceptance owns truth.**
