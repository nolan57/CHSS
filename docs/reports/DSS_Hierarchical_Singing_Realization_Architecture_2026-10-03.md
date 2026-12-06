# DSS Hierarchical Singing Realization — Third-Party Evaluation & Architecture Adoption

**Date:** 2026-10-03 · **Status:** ADOPTED AS PRODUCT ARCHITECTURE (validation-gated execution)  
**Evaluates:** third-party “layered verifiable singing realization system” opinion  
**Basis freeze:** D3 · PCA-0/1/2 · G1-C v2 (385 PASS / 120 FAIL) · F0 coverage 80–700 Hz  
**Does not unlock:** PCA-3+ expansion, PCF-6 personalization, Continuous composition (stays staged)

---

## 0. Evaluation (claim → disposition)

| # | Claim | Judgment | Disposition |
|:--|:--|:--|:--|
| 1 | Not “lyrics → waveform big model”; layered contracts | Correct vs D3/PCA evidence | **ADOPT** as product target |
| 2 | text → phonology → components → trajectory → renderer → waveform | Matches freeze P1–P4 + PCA | **ADOPT** |
| 3 | Component is executable atom (identity/physical/articulation/source/duration/renderer) | Extends C0 schema | **ADOPT** (schema evolution) |
| 4 | `render(ComponentState)` not `render(Component)` | **Critical** — 385 vs 120 already shows regime | **ADOPT strongly** |
| 5 | F0(t) continuous, not static pitch | Required for singing | **ADOPT** (Trajectory-owned) |
| 6 | Note ↔ phoneme allocation | Required for score-driven singing | **ADOPT** |
| 7 | Syllable layer (onset/nucleus/coda/tone) | Required for zh; avoids “robot concat” | **ADOPT** |
| 8 | Never concat independent phoneme wavs | We already hit 10 ms pulse lesson | **ADOPT as hard constraint** |
| 9 | Coarticulation \(\Delta_i(t)\) never rewrites identity | Already frozen | **ADOPT** |
| 10 | Phrase trajectory / prosody stack | Needed for sentence | **ADOPT** |
| 11 | Score (MIDI/timing/velocity) at Trajectory layer | Correct for singing | **ADOPT** |
| 12 | F0 80–700 + tiers S/A/B | Already frozen §11 | **ADOPT** (consistent) |
| 13 | Multi-regime realization \(R(C,S)\) not N phoneme models | Aligns with shared renderer | **ADOPT** |
| 14 | Shared backbone + phoneme/regime/speaker adapters | Aligns with PCF-3 arms | **ADOPT** |
| 15 | Speaker after identity | P3-B research-only; PCF-6 LOCK | **ADOPT** (order) |
| 16 | Control axes F0,E,D,A,B,V,Q | Enough DOF for “human” | **ADOPT** |
| 17 | Vibrato not in Component | Prevents component pollution | **ADOPT hard rule** |
| 18 | Continuous renderer state; 44.1/48 kHz | G1-C v2 proved continuous ≫ concat | **ADOPT hard constraint** |
| 19 | Hierarchical truth (failure does not climb) | Already “Renderer FAIL ⇏ Component FAIL” | **ADOPT extended** |
| 20 | Three tracks: Realization / Linguistic / Musical | Protects causality | **ADOPT** |
| 21 | Final formula: Physics Components + Certified R + Hierarchical Composition + Musical Trajectory + Continuous Render | Product definition | **ADOPT** |
| 22 | “Don’t rush code; stage tracks” | Matches PCA freeze discipline | **ADOPT** |

**Verdict:** **ADOPT — as terminal product architecture**, not as permission to start end-to-end training or open Continuous now.

---

## 1. Frozen product definition

\[
\boxed{
\text{DSS} =
\text{Physics-grounded Phoneme Components}
+
\text{Certified Realization}
+
\text{Hierarchical Linguistic Composition}
+
\text{Continuous Musical Trajectory}
+
\text{Continuous High-rate Rendering}
}
\]

Pipeline (hard):

```text
text / lyrics / phonology
    → Phoneme Components (identity atoms)
    → Musical Score (note / F0 / duration / velocity)
    → Trajectory (coarticulation, F0(t), energy, register, boundaries)
    → Realization (shared renderer + regime/speaker adapters)
    → continuous 44.1/48 kHz waveform
```

**Text never generates audio directly.**

---

## 2. Layer contracts (what each layer owns)

| Layer | Owns | Must not own |
|:--|:--|:--|
| Language | phoneme inventory / phonology | acoustics |
| Component | **what the phoneme is** | final waveform / style |
| Musical Score | note pitch, timing, velocity, lyrics binding | phoneme identity |
| Trajectory | F0(t), E, D, articulation Δ, vibrato, breath, register | identity rewrite |
| Realization | texture / regime / speaker adaptation | phoneme definition |
| Acceptance | truth per level (hierarchical) | repair |

---

## 3. Component vs ComponentState (critical)

```text
PhonemeComponent  = identity atom (canonical)
ComponentState    = S(t; F0, E, register, context, speaker_Δ, …)
```

Same `/a/` at F0=120 / 385 / 600 is **one Component**, many states.  
Learning target is \(R(C,S)\), not \(R_{120}(C), R_{385}(C)\) as separate models.

G1-C v2 already proved: **Component VALID ≠ every F0 regime realization-certified.**

---

## 4. Three execution tracks (do not merge early)

| Track | Content | Entry |
|:--|:--|:--|
| **A Realization Quality** | 120→160→200→250→300→385→500→600→700 regime certification | open (120 priority) |
| **B Linguistic Composition** | phoneme → syllable → word → sentence (no singing yet) | after A baseline or parallel contracts-only |
| **C Musical Trajectory** | note → F0(t) → duration → expression → continuous singing | after A+B primitives |

Tracks meet only at G-Singing composite gate.

---

## 5. Hierarchical truth (failure isolation)

```text
Physical Truth
  → Component Truth
    → Phoneme Realization Truth
      → Syllable Truth
        → Word Truth
          → Sentence Truth
            → Singing Truth
```

Example (standing): F0=120 renderer FAIL ⇒ realization FAIL at 120 ⇒ **never** Component `/a/` invalid.

---

## 6. Layered acceptance (replace single MOS)

| Gate | Checks |
|:--|:--|
| **G-Phoneme** | identity · physical · renderer regime |
| **G-Syllable** | CV transition · timing · coarticulation |
| **G-Word** | intelligibility · phoneme error · boundary naturalness |
| **G-Sentence** | prosody · timing · phrase naturalness |
| **G-Singing** | pitch · note timing · lyrics · identity · continuousness · vibrato · expression |

\[
G_{singing}=G_{phoneme}\land G_{syllable}\land G_{word}\land G_{sentence}\land G_{trajectory}
\]

---

## 7. Hard constraints (architectural)

1. Continuous realization state (oscillator/filter phase); **no phoneme wav concat**.  
2. Production render **44.1 or 48 kHz continuous**.  
3. Vibrato / emotion / register style **not** Component fields.  
4. Speaker adapter **after** canonical identity; cannot relearn `/a/`→`/i/`.  
5. F0 change never changes Component identity.  
6. 80–700 Hz production target; 120 stays in scope.  
7. Shared renderer + adapters (not per-phoneme nets).

---

## 8. Relation to current freeze

| Item | State after this record |
|:--|:--|
| PCA-0/1/2 | CLOSED (unchanged) |
| G1-C v2 385 | PASS regime (unchanged) |
| G1-C@120 | priority Track-A diagnostic |
| D3-R2 | HOLD until identity-preserving renderer cert plan |
| Continuous / PCA-3+ / PCF-6 | **still LOCKED** (staged by tracks) |
| Product architecture | **this document + V3/V4 addenda** |

---

## 9. Artifacts

| Artifact | Path |
|:--|:--|
| V3 terminal architecture | `docs/architecture/DSS_Architecture_v3.0.md` §14 |
| V4 plan alignment | `docs/design/DSS_Architecture_v4.0_Plan.md` §12 |
| F0 coverage | C0 completion §11 · freeze §12 · criteria §16 |
| G1-C v2 / 120 diag | `rq_g1c_v2_out.json` · `rq_diag_120_out.json` |
