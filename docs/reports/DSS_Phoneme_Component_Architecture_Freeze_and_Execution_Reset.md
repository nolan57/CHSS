# DSS Phoneme Component — Architecture Freeze & Execution Reset

**Date:** 2026-10-02 · **Status:** ADOPTED (this record)  
**Scope:** disposition of third-party review of `DSS_Phoneme_Componentization_and_Personalized_Continuous_Speech_Plan.md`; freeze of architecture contracts; reset of execution order  
**Supersedes execution order in:** `docs/reports/DSS_Phoneme_Componentization_and_Personalized_Continuous_Speech_Plan.md` §22–27 (ZW-A…H as written)  
**Does not modify:** frozen Zbio, A12 α≤0.3, L3 physics family, D6/D7 geometry contract, M6B-GAN termination, Route-B adoption, C1 evidence JSON.

**Addendum 2026-10-02 (A5 ruling):** see §8 — Acceptance Principle, IG-3 hard gate, D0–D3 ladder, status table after the A2/A5 mechanism finding.

**Addendum 2026-10-02 (D2 close):** see §9 — F1 identity track CLOSED; identity-safety contract frozen; status boundary (F2 / ZW-V1 / personalization / D3).

**Addendum 2026-10-02 (P4/P3-B freeze):** see §10 — tracker iteration STOPPED; ITC-v2 NOT promoted; P3-B Production Contract v1 (not GO); research listening package frozen as independent chain.

**Addendum 2026-10-02 (PCA phase complete):** see §11 — PCA-0/1/2 CLOSED/GATED; mainline PAUSED; D3-R2 HOLD ∥ PCA-0/1/2 CLOSED; reopen = Realization Quality Track → G1-C → re-evaluate D3-R2; Renderer FAIL ⇏ Component FAIL.

**Addendum 2026-10-03 (F0 coverage):** see §12 — production singing range **80–700 Hz**; 120 Hz **in scope** (priority diagnostic); 385 Hz = one certified regime only; phase-1 grid 100/120/160/200/250/300/385/500/600/700.

---

## 0. Disposition of the third-party opinion

| # | Third-party judgment | Disposition |
|:--|:--|:--|
| 1 | Architecture vision ≠ current execution readiness | **HOLD** — primary value of the review |
| 2 | Plan §16 assumes identity already survives the renderer | **HOLD** — false today (C0/C1 series) |
| 3 | Component selection ≠ acoustic identity guarantee | **ADOPT** as frozen principle + G1-A/B/C |
| 4 | Context contract missing | **ADOPT** as permission model (§2.2) |
| 5 | Mandatory output-side identity guard | **ADOPT interface**, not a single recipe (§2.3) |
| 6 | Canonical identity source = geo-lib / formants | **ADOPT, strengthened** (§2.1) |
| 7 | C1 handling | **ADOPT refined wording** — C1 = realization-quality track, not terminated (§2.4) |
| 8 | Execution order A′→B′→D′→C→E; narrow pilot first | **HOLD** |
| 9 | G1 naming suggestions | **ADOPT** (G1-A/B/C) |
| 10 | Personalized Component slightly over-conservative | **HOLD partial** — keep as long-term architecture goal; not current execution phase |
| 11 | Date 2026-10-03 vs system 2026-10-02 | **HOLD** — timeline defect confirmed (§0.1) |
| 12 | R2 failure does not falsify componentization | **HOLD** — physics/geometry identity PASS is motivation for taking identity out of the renderer |

**Verdict:** **ADOPT — WITH ARCHITECTURE FREEZE / EXECUTION RESET.** Not an overthrow of the componentization architecture; a conversion of the adventure into a falsifiable engineering program.

### 0.1 Date / evidence-chain correction

| Item | Finding | Action |
|:--|:--|:--|
| System clock at review | **2026-10-02** | authority for new records |
| `DSS_C1_Recipe_Decision_Record.md` labels | 2026-10-03 (header + §9–14) | **pre-dated**; file mtime 2026-10-02 |
| Action | Correct C1 record dates to **2026-10-02** (authored day) | done in this freeze |
| Effect on C1 technical content | none | evidence JSON unchanged |

---

## 1. What is retained (architecture — long-term)

These remain the product architecture. They are **not** contingent on the current R2 result:

| ID | Principle |
|:--|:--|
| **P1** | Identity is Component-owned (not Neural-Renderer-owned) |
| **P2** | Reference is Adaptation (not language relearn) |
| **P3** | Renderer is Realization (not identity authority) |
| **P4** | Naturalness is Trajectory-owned (coarticulation / F0 / duration / energy / MIDI) |

Also retained: finite language phoneme registry; component versioning (`canonical_version` / `adaptation_version` / `reference_manifest`); speaker-specific components as the personalization target; shared renderer + adapters as the default realization form; continuous speech / singing as later composition planes.

**Personalization is a long-term architecture goal.** It is **deferred in execution** until identity survives the realization path — it is not abandoned and is not “cancelled by R2 failure.”

---

## 2. Frozen contracts (this record)

### 2.1 Canonical identity source

**Canonical identity targets** for any phoneme component MUST come from:

```text
geo-lib real-geometry library
+ validated formant positions (F1/F2/F3, speaker-relative / log-ratio)
+ physical solver chain (19-node → GeometryAdapter 44-seg → L3)
```

**Forbidden as identity authority:**

```text
CoreArtic learned conditional-mean targets
```

CoreArtic may re-enter only as a **target estimator / adaptation estimator / interpolator** — never as the authority that defines “what /a/ is.” Rationale: CoreArtic a44 targets flatten acoustic consequences (F1 spread ~50 Hz); putting them back as identity authority re-opens a known pathology.

Bind to existing hard locks: D6/D7 geometry contract, A12 residual cap, frozen Zbio identity.

### 2.2 Context permission model

> **Context may modify realization trajectory, but must not redefine phoneme identity.**

| Context MAY change | Context MUST NOT change |
|:--|:--|
| F0 trajectory | phoneme ID |
| duration / timing | canonical identity class |
| energy | fundamental acoustic identity signature |
| formant *trajectory* (within identity basin) | phoneme-specific articulation constraints |
| articulation trajectory / coarticulation | identity-class assignment of the component |
| transition timing / boundary smoothing | |
| micro-timbre / texture | |

Violation form `/a/ → /i/` under any context is an **identity-substitution failure**, not a coarticulation effect.

### 2.3 Identity Guard Interface (mandatory, implementation open)

Every realization / adaptation path MUST pass an **output-side identity guard** before acceptance. Freeze the **interface**, not a single recipe:

```text
IdentityGuard(component_id, output) → PASS | ABORT
if identity_degradation > threshold → ABORT adaptation / reject render
```

Registered candidate implementations (one or more; not mutually exclusive long-term):

| Guard ID | Candidate | Role |
|:--|:--|:--|
| **IG-1** | formant-distance / envelope-centroid guard (REC-K2 family) | cheap, differentiable |
| **IG-2** | physics-critic (frozen KL/FDTD consistency ≲3.2 kHz; REC-K3 family) | causal ceiling |
| **IG-3** | physical acoustic signature match (geo-lib measured) | model-invariant |
| **IG-4** | hybrid (IG-1 + IG-3, or IG-2 + ABX) | production |

Acceptance of any personalization or renderer arm requires **≥1 IG PASS** plus the independent instrument rule (training estimator ≠ sole acceptance estimator).

Do **not** promote REC-K2 or REC-K3 alone to permanent architecture; they are candidate guards under this interface.

### 2.4 C1 track redefinition

| Old role | New role |
|:--|:--|
| C1 = Identity Recovery Track | **C1 = Realization Quality Track** |

C1 is **not deleted**. Its scientific question becomes:

> Given **correct canonical identity already provided**, can neural realization improve texture / fidelity / naturalness **without erasing identity**?

C1 is **no longer responsible** for recovering phoneme identity. Identity recovery is owned by Layer A (canonical component + geo-lib targets). REC-* recipes remain valid research levers inside the realization-quality track. Evidence from the existing C1 series (r2v4–r2v8) stands as-is.

### 2.5 Identity gate split (replaces undifferentiated “G1”)

```text
G1-A  Routing Identity
      component_id == requested phoneme
      (software selection only — never sufficient)

G1-B  Acoustic Identity
      output F1/F2 + spectral/physical signature ∈ requested phoneme basin
      (machine)

G1-C  Perceptual Identity
      production-tier ABX PASS
      (human; form follows existing ZW-V1 production gate)
```

**Rule:** G1-A alone never claims identity. Component binding ≠ identity realization.

---

## 3. Execution reset

### 3.1 Deferred (not cancelled)

- large-scale personalization / multi-speaker adaptation matrix
- massive phoneme expansion beyond the closed CN/HK inventory pilot set
- 3 vowels × 3 speakers × 3 architectures full matrix
- full independent renderer per phoneme
- MIDI / singing expansion phases
- large-scale corpus training for personalization

### 3.2 Immediate sequence (PCF — Phoneme Component Freeze track)

Phase IDs renamed **PCF-*** to avoid collision with ZW-00…ZW-25 (composition checklist) and backend R0/R1/R2.

```text
PCF-0   Architecture Freeze          [THIS RECORD]
PCF-1   Canonical /a i u/ Freeze     (package existing geo-lib + physics evidence)
PCF-2   Geo-lib target lock          (identity targets into component schema)
PCF-3   Narrow Renderer Pilot        (canonical speaker only; see §3.3)
PCF-4   Identity Guard integration   (IG-* on pilot outputs; ABORT path)
PCF-5   Production-tier ZW-V1        (G1-B + G1-C on pilot winner)
PCF-6   Speaker Adaptation           (only after PCF-5; with IG mandatory)
PCF-7   Continuous Composition       (bootstrap from D-A9 13-word evidence)
```

### 3.3 PCF-3 narrow renderer pilot (the only near-term training experiment)

**Not** 3×3×3. First pilot:

```text
vowels:     /a/ /i/ /u/
speaker:    canonical only
arms:       R0 shared backbone
            R1 shared + phoneme adapter
            R2 shared + phoneme head
controls:   same data · same budget · same loss · same geo-lib targets · same eval
```

**Four measurements only:**

| ID | Question | Instruments |
|:--|:--|:--|
| **M1** | Identity | F1/F2 + spectral signature + ABX (G1-B/C) |
| **M2** | Holdout | speaker-disjoint / frame-disjoint L1 + abort window |
| **M3** | Generalization | identity survives unseen realization conditions |
| **M4** | Intervention | replace `/a/` → `/i/`,`/u/` unchanged |

If M1–M4 all hold → personalization (PCF-6) is unlocked.  
If identity still collapses → do **not** scale personalization; report and branch (guard strength / target injection / REC-K1 split under realization-quality C1).

### 3.4 Naming rules (frozen)

| Namespace | Use |
|:--|:--|
| `PCF-*` | this freeze/reset execution track |
| `ZW-00…ZW-25` | composition checklist (`docs/design/DSS_ZW_…`) — unchanged |
| `REC-*` | objective/architecture recipes (C1 track) |
| `R0/R1/R2` | **backends only** (KL / physical / neural) — never recipe or arm names |
| `IG-*` | identity guards |
| `G1-A/B/C`, `M1–M4`, `G1–G4`, `C1–C7` | gates as defined in this record / plan |

---

## 4. Frozen architecture diagram

```text
        Language Phoneme Registry
                 │
                 ▼
        Canonical Component  ←── geo-lib + formants + physics
                 │                    (identity authority)
                 ▼
          Physics Identity (certified)
                 │
                 ▼
           Speaker Δ (deferred)
                 │
                 ▼
        Personal Component  ←── long-term goal
                 │
                 ▼
            Renderer (realization only)
                 │
                 ▼
         Identity Guard (IG-*)  ── ABORT on degradation
                 │
                 ▼
     Continuous Trajectory / Coarticulation
                 │
                 ▼
               Audio
```

Per-layer test question (unchanged from review, now registered):

| Layer | Core question |
|:--|:--|
| Registry | Which finite phonemes does the language have? |
| Canonical | What is this phoneme? |
| Physics | Can it be objectively verified? |
| Personalization | How does this person articulate it? *(deferred)* |
| Renderer | Can it be realized naturally? |
| Identity Guard | Was identity lost in realization? |
| Trajectory | How does it connect to the next phoneme? |

---

## 5. Three frozen principles (standing)

1. **Component selected ≠ Component realized correctly.** (G1-A ≠ G1-B/C)
2. **Renderer may realize identity; it has no authority to define identity.**
3. **Until identity passes stably through the realization path, do not scale personalization or continuous speech.**

Closure order (standing):

> First prove a phoneme can be a certifiable component → then a person can own a personal version → only then personal components compose natural continuous speech.

---

## 6. Artifacts

| Artifact | Path |
|:--|:--|
| This freeze/reset record | `docs/reports/DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md` |
| Product plan (execution reset applied) | `docs/reports/DSS_Phoneme_Componentization_and_Personalized_Continuous_Speech_Plan.md` |
| Prior evaluation + third-party disposition text | `docs/reports/Per_Phoneme_Components_and_Continuous_Speech_Naturalness_QA.md` (appendix) |
| C1 evidence (unchanged; dates corrected) | `docs/reports/DSS_C1_Recipe_Decision_Record.md` |
| Composition track (unchanged) | `docs/design/DSS_ZW_Per_Phoneme_Component_Technical_Plan_and_Execution_Checklist.md` |

---

## 7. Reproduce / next commands

No new gate script is introduced by this record (contract freeze only). Next executable work is **PCF-1/PCF-2 packaging** of existing geo-lib evidence into the component schema, then **PCF-3** pilot design against §3.3.

```text
# evidence chain for this freeze (doc-only)
# - C1 date correction: DSS_C1_Recipe_Decision_Record.md
# - plan execution reset: DSS_Phoneme_Componentization_…_Plan.md §22+
# - README decision log entry
```

---

## 8. Addendum 2026-10-02 — A5 ruling (Acceptance Principle)

**Trigger:** PCF-3 → Branch A → A2 (λ=10) showed IG-1 soft centroids on geo-lib targets with M2 fidelity PASS, but **A5 independent ZW-V1 env_formants on NSF audio FAIL**. Mechanism: optimization of energy-weighted soft centroid ≠ formation of resonance peaks.

### 8.1 Acceptance Principle (project-wide hard rule)

```text
Optimization proxy  ≠  Physical observable  ≠  Perceptual acceptance
```

| Layer | Example | May claim |
|:--|:--|:--|
| Optimization proxy | IG-1 soft centroid / training loss | “loss moved toward target” |
| Acoustic diagnostic | mel local peaks, env_formants | “spectrum contains formants” |
| Production acceptance | ZW-V1 + G1-C ABX on final audio | “identity is realized” |

> **Every production Gate MUST run at least one independent acceptance estimator outside the training loop, after parameters are frozen.**

Phoneme identity stack (standing):

```text
training proxy → independent acoustic estimator → human perceptual gate
```

### 8.2 Identity authority (strengthened wording)

Not merely “neural renderer is not identity owner,” but:

> **Identity’s authoritative representation MUST come from an independently verifiable physical/acoustic component. The neural renderer may only realize that component under identity-preserving constraints.**

Three-word form (standing):

> **Component owns identity. Renderer owns realization. Acceptance owns truth.**

### 8.3 IG-3 as post-render hard gate (Architecture D)

```text
Component → Renderer → final audio
                ↓
     independent env_formants / signature
                ↓
              IG-3
           ┌────┴────┐
         PASS      FAIL
           │         │
         READY     ABORT   (reject output / stop adaptation)
```

IG-3 is **not** a training loss. On FAIL: **ABORT** — do not “keep training and watch the loss.”

### 8.4 Mechanism finding (registered)

| Quantity | Role | A2 result |
|:--|:--|:--|
| Soft centroid in fixed windows | IG-1 training proxy | near geo-lib F1/F2 |
| Mel local maxima | acoustic diagnostic | a212 / i241 / u299 (wrong) |
| NSF + env_formants | production instrument | F1(a) not max; F2 cluster → ZW-V1 FAIL |

> **“Formant target numbers differ” ≠ “output contains corresponding formants.”** Energy can be redistributed into a windowed centroid without forming resonance peaks.

### 8.5 Status table (frozen after A5 · updated after D2 close §9)

| Item | Status |
|:--|:--|
| Physics/geometry carries identity | **HOLD** (F1 track CLOSED 2026-10-02) |
| IG-1 as identity **acceptance** | **REJECT** |
| A2 as production scheme | **REJECT** (research-only) |
| Neural renderer independently defines identity | **REJECT** |
| Neural renderer as constrained realization | **CONTINUE** (gated by IG-3) |
| Identity Guard (esp. IG-3 post-render) | **MANDATORY** (judges-only; FAIL→ABORT) |
| PCF-6 personalization | **LOCKED** (protects causal attribution) |
| Peak-aware formant loss (D3) | **DEFERRED / RESEARCH** |
| Component architecture | **strengthened** — executable F1 safety contract |

PCF-6 lock rationale: if canonical identity cannot be independently confirmed through realization, speaker adaptation adds an unattributable degree of freedom (canonical vs adaptation vs renderer vs context).

### 8.6 Next experimental question + D-ladder

**Not** “how to make A2 better.” Instead:

> **What minimal mechanism lets canonical physical identity survive neural realization and be detected by an independent acceptance estimator?**

```text
D0  Physical → NSF baseline          (identity through physics+shared vocoder)
D1  Physical + neural residual
D2  D1 + identity guard (IG-3 ABORT)
D3  D2 + peak-aware loss   (research; only if D1/D2 identity fails)
```

All steps pass the **same** independent gates: `env_formants` + ZW-V1 directions.

**Research branch (kept):** single-factor `centroid loss vs peak-aware loss`, same geometry/renderer/data/optimizer, accept only with independent `env_formants`. If peak-loss also fails → problem is beyond loss definition (parameterization / physical conditioning / output constraint).

### 8.7 Artifacts for this addendum

| Artifact | Path |
|:--|:--|
| A5 independent gate | `DSS_project/pcf4_a2_zwv1_indep.py` + `pcf4_a2_zwv1_indep_out.json` |
| Mel vs NSF diagnostic | `pcf4_a2_mel_vs_nsf_diag.json` |
| A2 (claim downgraded) | `pcf3c_a2_lam10_out.json` |
| D0 ladder entry | `DSS_project/pcf5_d0_phys_nsf.py` |

---

## 9. Addendum 2026-10-02 — D0–D2 close · F1 identity-safety contract

**Status of the D-ladder (F1 track):**

| Step | Result |
|:--|:--|
| **D0** Physical → NSF | **CLOSED** — F1 identity survives both registers |
| **D1** + A12 residual | **CLOSED** — residual erodes identity; cliff between α 0.1–0.2 |
| **D2** + IG-3 abort | **CLOSED** — erosion → deterministic ABORT; matrix 4/4 vs D1 |
| **D3** peak-aware loss | **DEFERRED / RESEARCH** (not a production condition) |

### 9.1 Frozen contracts (this close)

1. **A12 `α ≤ 0.3` = residual engineering budget, NOT identity budget.**
2. **Identity budget = whatever survives IG-3** (post-render, independent `env_formants`). Observed safe band **α ≤ 0.1 under the tested protocol only** — not a mathematical global bound. Speaker / phoneme / F0 / renderer / residual / NSF may move the cliff.
3. **IG-3 is invariant; α=0.1 is evidence.**
4. **IG-3 only judges; it does not repair.** FAIL → **ABORT**. Never: retrain → relax threshold → declare PASS.
5. **Per-register hard gate** — any protected register FAIL → arm ABORT. Aggregate scores must not average a good register over a broken one (α=0.3@120 vs @385 is the registered counterexample).

### 9.2 Status boundary (do not overclaim)

```text
F1 identity track     PASS / CLOSED
F2 ordering           FAIL / instrument-limited (not claimed)
Full ZW-V1            NOT CLAIMED
Personalization       LOCKED (PCF-6)
D3 peak-loss          DEFERRED / RESEARCH
```

Architecture D has crossed **from architectural hypothesis to executable safety contract on the F1 identity track** — not full ZW-V1.

### 9.3 Standing operational rule

> **Neural rendering has no unconditional authority over phoneme identity.**  
> It must pass: Physical identity → independent observation → IG-3 → EMIT / ABORT.

Three-word form unchanged: **Component owns identity. Renderer owns realization. Acceptance owns truth.**

### 9.4 D0–D2 propositions (what was actually proved)

| Step | Proves |
|:--|:--|
| D0 | Physical identity **exists after NSF** (not theory-only) |
| D1 | Neural residual **erodes** identity with a cliff (observed safe α≤0.1) |
| D2 | Erosion is **detectable and stoppable** by independent acceptance |

D2 is what turns Architecture D into an engineering system.

### 9.5 Artifacts

| Artifact | Path |
|:--|:--|
| D0 | `pcf5_d0_phys_nsf.py` · `pcf5_d0_out.json` |
| D1 | `pcf5_d1_phys_residual.py` · `pcf5_d1_out.json` |
| D2 | `pcf5_d2_ig3.py` · `pcf5_d2_out.json` |

---

## 10. Addendum 2026-10-02 — P4 tracker stop · P3-B contract · listen package

### 10.1 Current state (frozen)

| Item | State | Explanation |
|:--|:--|:--|
| P1.3 IG-3 | **CLOSED / production** | identity F1 acceptance instrument |
| P3-A | **CLOSED** | identity safety proven |
| P3-B | **DEFERRED** → Contract v1 | production boundary written; **not GO** |
| P4-A | **CLOSED** | endpoint identity |
| P4-B | **OPEN / PARTIAL** | no forced closure via tracker optimization |
| P4-C | **PARTIAL** | depends on P4-B; does not block P3-B/D3 |
| ITC-v1 | **FROZEN diagnostic** | trajectory diagnosis only |
| ITC-v2 | **NOT PROMOTED** | 13→9 real, but not acceptance-grade |
| Continuous Speech | **LOCKED** | not unlocked by P3-B or listening |

**ITC-v2 judgment (standing):** the issue is **not** “insufficient performance” but **objective trade-off failure** — reduces mode-switching at the cost of geometry consistency (G2 64/96). A sequence optimizer that breaks G2 cannot be a general acceptance instrument.

### 10.2 P3-B Contract v1 — freeze refinements

- **B2 strict:** speaker-target side only; exclude loudness / tilt / F0-only / texture noise; repeatability required; report **magnitude + identity** together.
- **B3:** **speaker-disjoint** evaluation mandatory (no single-speaker grid as “generalization”).
- **Unlock = B1 + B2 + B3 + A5.** Contract written ≠ production GO.

### 10.3 Research listening package (frozen, independent)

| # | Sample |
|:--|:--|
| 01–02 | `a→i @220` α=0 / 0.1 |
| 03–04 | `a→i @120` α=0 / 0.1 |
| 05–06 | `i→u @220` α=0 / 0.1 |
| 07–09 | static `/a/` `/i/` `/u/` |

**Independence rule:** listening does **not** feed  
“sounds bad → change ITC → redefine P4-B → iterate.”  
Perceptual chain runs parallel to numerical ITC diagnostics.  
Even if the 220 cliff has no audible correlate, that does **not** auto-close P4-B.

### 10.4 Roadmap (frozen)

```text
Tracker iteration → STOP
    ├─ P3-B Contract v1 (B1/B2/B3)
    └─ Research listening (independent)
              ↓
             D3
              ↓
   Continuous Speech  LOCKED
```

Guard: never label “P3-B contract written” as “P3-B production GO.”

### 10.5 D3 / D3-R1 close + D3-P1 (2026-10-02)

| Item | State |
|:--|:--|
| D3 mechanism | **CONFIRMED** |
| D3-R1 λ sweep | **CLOSED** |
| Pareto-feasible λ | **NONE** |
| Peak-aware production | **NO** |
| Current R2Head capacity | **INSUFFICIENT** |

**D3-P1 (project principle):** Renderer optimization losses must constrain identity-relevant resonance structure observable on the independent rendering chain. Windowed energy centroids alone are insufficient. Independent A5 remains authoritative.

**Trade-off wording:** observable identity–fidelity trade-off **under current capacity/configuration** — not a theoretical impossibility. Remaining DOF: capacity / data / architecture.

**λ-tuning STOP** until those DOF are redefined. P3-B independent of D3-R1.

### 10.6 P3-B B2-R1 close + P3-B-P1 (2026-10-02)

| Item | State |
|:--|:--|
| B2 v1 | **FAIL / FROZEN** (stability / F0) |
| B2-R1 discrete f0_bin | **NEGATIVE / negated branch** |
| B1 | **PASS\*** — \*s12 over-effect identity fail |
| Production GO | **FALSE** |
| Continuous / tracker | **LOCKED / STOPPED** |

**Dual failure:** too weak → B2-3 FAIL · too strong → B1 FAIL.

**P3-B-P1:** Personalization magnitude is **not** an acceptance objective. Production requires bounded, repeatable, speaker-disjoint effect across the predefined F0 domain while preserving canonical identity.

**Next (method, not bars):** continuous-F0 adaptation · speaker×F0 interaction · or research-only personalization scope.

---

## 11. Addendum 2026-10-02 — PCA phase complete · mainline PAUSED

**Trigger:** PCA-2 Component Certification closed (gate 30/30). Principal freeze.

### 11.1 Formal state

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

### 11.2 Architectural outcome (standing)

Evidence chain:

```text
D3 evidence → ComponentCertificate → Renderer Certification Matrix
```

**not** `D3 evidence → retraining → Component validity`.

Three-layer separation on `/a/` (and all pilot components):

```text
Component validity       VALID
Physical / Identity      PASS
Observable               P1.3 VALID · A5@220 OBSERVABLE-LIMITED
NSF realization          conditional (120 PASS · 220 OBS-LIM · 300α0 PASS · 300α.1 FAIL · 385 PASS · α≥.2 FAIL)
Renderer certification   CONDITIONAL / NOT PRODUCTION-CERTIFIED
production_ready         FALSE
```

**Project-level invariant:**

\[
\boxed{\text{Renderer FAIL} \nRightarrow \text{Component FAIL}}
\]

### 11.3 Realization Quality Track admission (objectified)

| Candidates | Excluded |
|:--|:--|
| F0=120 · F0=385 · F0=300 α=0 | F0=220 (observable-limited) · F0=300 α=0.1 (pipeline) · α≥0.2 (residual cliff) |

Next-stage objective = **Renderer Realization Quality**, not Component identity modification.

### 11.4 Reopen sequence (strict)

\[
\boxed{\text{Realization Quality Track} \rightarrow G1\text{-}C \rightarrow \text{re-evaluate } D3\text{-}R2}
\]

While paused there is **no reason** to expand: PCA-3+, Continuous, PCF-6, NSF production certification, R2Head capacity, new personalization routes.

### 11.5 Artifacts

| Artifact | Path |
|:--|:--|
| Status + forward plan | `docs/reports/DSS_Project_Status_and_Forward_Plan_2026-10-02.md` |
| C0/PCA-2 completion | `docs/design/Phoneme_Component_Architecture_C0_Completion.md` |
| C0 gate | `phoneme_component_c0_out.json` (18/18) |
| PCA-2 gate | `phoneme_component_pca2_out.json` (30/30) |
| Certificates | `component_certificates/` |
| Criteria | `VERIFICATION_CRITERIA_INDEX.md` §15 |


---

## 12. Addendum 2026-10-03 — Singing F0 coverage freeze

### 12.1 Production target

\\[
\\boxed{F_0 \\in [80,\\,700]\\ \\mathrm{Hz}}
\\]

Singing product coverage — **not** speech-only / sample-band-limited.

### 12.2 Phase-1 certification grid

`	ext
100 · 120 · 160 · 200 · 250 · 300 · 385 · 500 · 600 · 700 Hz
`

| Regime | Band | Status 2026-10-03 |
|:--|:--|:--|
| Low | 80–100 | NOT CERTIFIED |
| Low-mid | 120–160 | **120 FAIL — priority diagnostic** |
| Mid | 200–250 | NOT CERTIFIED |
| Upper-mid | 300–400 | **385 PASS** |
| High | 500–600 | NOT CERTIFIED |
| Very-high | 650–700 | NOT CERTIFIED |

Extended research: 70–80 · 700–1000+ (not production gate).

### 12.3 Hard rules

1. **120 Hz must remain in production scope** despite FAIL.
2. **385 Hz PASS ≠ singing renderer certified** (one regime only).
3. F0 change must not redefine Component identity.
4. High F0 is not pitch-shift of low F0 (R1–F0 interaction; register transitions).
5. Ultimate bar: continuous identity + realization + perception on [80,700].

### 12.4 Coverage model

`	ext
Target:        80–700 Hz
Certified:     385 Hz PASS
Required open: 120 Hz FAIL · others NOT YET CERTIFIED
Out-of-core:   <80 · >700
`
