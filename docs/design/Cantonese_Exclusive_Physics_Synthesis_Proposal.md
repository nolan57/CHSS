# Cantonese-Exclusive Physics-First Speech Synthesis Proposal

- **Status:** DRAFT v1.1 — direction GO per third-party review; full 5-layer build NOT approved; Tier-1 MVP scope only (E + A0 + B0)
- **Date:** 2026-09-24 (v1.1 revised 2026-09-24; Chinese sections removed, English edition retained)
- **Scope:** Cantonese phoneme → Cantonese pronunciation
- **Design constraints:** Physics-primary, data-constrained, evidence-gated · interpretable, parameterized · no real-time/generality goals; exclusivity only
- **Revision note:** v1.0 was written on "concept novelty"; v1.1 was revised per the third-party "real executability" review: ① all performance numbers downgraded from "limits" to `TARGET (unverified)`; ② conclusive claims such as "f0 curves can't do it" reframed as falsifiable hypotheses; ③ C demoted to Research Track, D gated on identifiability first; ④ added Tier structure, four-gate doctrine, G-CAN-01..06, MVP master gate, and branch positioning; ⑤ E compiler restructured per the review. The review's verdicts (strategy GO / E immediate GO / A reduced to reduced-order MVP / B high priority / EGG only after Q-NOEGG / MRI–EMA deferred) are all adopted; N1–N4 execution refinements at the end of §11 are this revision's delta over the review text.
- **Context:** the current corpus shard is 100% Mandarin; Cantonese sourcing is a separate action item (`data02_singing.py:16`); PHN_DIM=58 is a Mandarin phone inventory. The Cantonese route orthogonally extends the Mandarin Route-B mainline (§11) without touching it.

---

## 0. Framing: Strategy GO, Evidence First

**Strategic verdict (adopted): GO.** This proposal is highly consistent with DSS Physics First and orthogonally extends the existing Route-B (phoneme → tract geometry → L3 → L4 bounded microtexture) rather than replacing it. Three genuinely new contributions stand: ① mapping Cantonese's dense phonological contrasts onto interpretable physiological/aerodynamic states; ② placing tone, checkedness, nasality, length, and coarticulation in separate physics layers; ③ moving "exclusive singer" from style embedding to individual physiological parameter identification.

**Design philosophy (corrected): Physics-primary, data-constrained, evidence-gated.** v1.0's "data only auxiliary" was inaccurate — C/D are data-constrained physics. Data never generates waveform directly.

**Wording discipline (evidence-chain survival rule):** every "must/cannot/necessarily" without gate evidence is a **`HYPOTHESIS`**; every numeric target is a **`TARGET (unverified)`** with baselines TBD. Assumption → design target → misread-as-verified-ceiling → cited-by-later-reports is the standard forgery path of evidence chains; this route blocks it on day one.

**Four-gate doctrine (adopted; no gate substitutable by another):** Physics correctness → Parameter identifiability → Acoustic category correctness → Human perception/intelligibility. Existing-gate mapping: physics level = FDTD cross-checks, G-CAN-04/05 acoustic-signature gates; identifiability level = Q-T1a, D synthetic recovery, Q-NOEGG recovery; acoustic-category level = G-CAN-02/03/04/05/06, held-out prediction; perception level = Q-EAR1/2 (Tier 3), G3-style intelligibility gates. Tone identification spans levels 3–4 and must pass both.

## 1. Proposal A: Laryngeal Tone Layer (kept, reduced to reduced-order MVP)

**Kept core**: `tone → parameterized source state → acoustic signature`, with **f0 as outcome, not control**. Laryngeal-muscle physiology (`a_CT / a_TA / P_sub / v_vent → actual fold physics`) is EXPLICITLY NOT claimed at this stage — that belongs to A1. What A0 proves is the machinery chain only; tone–melody physical decoupling remains UNVALIDATED (Q-T1d DEFERRED, see below).

**Correction 1 (math is a reduced-order hypothesis only):** `T_fold = T0 + k_CT·a_CT − k_TA·a_TA` and the emergent-f0 equation must not be called "fold physics explains Cantonese tone." The real system includes at minimum: fold mass, effective stiffness, collision, glottal airflow, subglottal pressure, fold length, register transitions, nonlinear oscillation, source–filter interaction.

**Correction 2 (top risk: unidentifiability):** `a_CT↑`, `T0↑`, `P_sub↑`, `effective length↓` can all move f0. Hence "EGG + audio → three constants within 5%" is unevidenced. Execution split: **A0 (Tier 1) = LF-Rd/OQ/f0-target tone map + source-quality readouts, no muscle quadruple**; **A1 (Tier 2) = full quadruple + EGG calibration**.

**Correction 3 ("f0 curves can't do it" → falsifiable `HYPOTHESIS-H1`):** f0-trajectory-only tone control **may be insufficient** under Cantonese singing constraints to jointly hold category, quality, and melody — G-CAN-02/03 decides, no conclusions in advance.

**Q-T1 upgraded to four gates (original single gate had the logic hole: 33/22 discriminability cannot prove the multiplicative model):**
- **Q-T1a identifiability**: synthetic recovery with per-parameter error reports;
- **Q-T1b held-out tone prediction**: forward-predict f0/source trajectories vs recordings;
- **Q-T1c melody-conditioned tone preservation**: same tone across melodies A/B/C without structural collapse;
- **Q-T1d residual interaction test: DEFERRED / OPEN.** Raw-measurement tone×carrier interaction is expected (LF nonlinearity) and does NOT decide the decoupling claim; Q-T1d properly applies to fitted-model residuals, which need recordings. Current status: **A0 supports separable tone/source parameterization; tone–melody physical decoupling remains unvalidated.**

## 2. Proposal B: Syllable Aero Coupling (strong GO, top priority)

**Kept**: `dP_oral/dt = (U_glottal − U_leak) / C_cavity` (`C_cavity` by closure place), dovetailing with the validated Route-B articulatory event layer — upgrading `/t/ closure` to `closure → pressure accumulation → glottal timing → release/no-release`. Split: **B0 (Tier 1) = pressure-state + truncated-release + velum-state event extension**; **B1 (Tier 2) = intraoral-pressure/nasal-airflow sensor calibration**.

**Correction (pressure-leak claim is dangerous):** never equate "no burst" with "pressure leaks nasally/glottally" — that yields "burst-less /p t k/" instead of true checked-coda timing/pressure signatures. **Pressure must be an independent state**: `CLOSED → PRESSURE_BUILD → HELD → RELEASE_TRUNCATED` (replacing a single `closure=True`).

**Nasal correction:** -m/-n/-ng as (coupling place, zero-trajectory slope) is an excellent **parameterization hypothesis**, never a "pure physics fingerprint" — vowel context, tongue posture, velum dynamics, nasal geometry, anatomy, coarticulation, and radiation all contribute. Rigorous form: **interpretable low-dimensional discriminative parameterization on a time-varying nasal branch**. Length contrast: the v1.0 "short = duration-compressed long" model is SUPERSEDED — Tier-1 falsified duration-driven undershoot on citation speech (CAN-NEG-01). The replacement hypothesis space is `duration + target shift + articulatory undershoot + context` jointly; short vowels must be testable as **independently parameterized target trajectories** (or duration-dependent trajectories with variable target/onset/offset) — never forced to `compressed long`. G-CAN-06 currently gates the acoustic-category claim only.

## 3. Proposal C: Articulatory Manifold (mainline NO-GO → Research Track)

**Verdict: beautiful theory, mainline NO-GO.** Core risk: mistaking a mathematical description tool for a generative mechanism — data lying on a low-dimensional manifold does not entail natural trajectories are its geodesics. C must not gate Route-B progress nor serve as a "next-stage input contract"; demoted to **Research Track / optional trajectory prior**, parallel and non-blocking.

**Q-G1 wording fix:** diffusion-map `d = 13` implies at most "current low-dimensional parameterization hypothesis rejected," never "manifold hypothesis falsified" — dimensionality can rise from true DOFs, coverage, noise, motor state, temporal embedding, sensor modality, or coarticulation. A red line of scientific wording.

**N2 (zero-hardware precursor):** pre-rtMRI, allow one cheap research line — acoustic-only low-dimensional trajectory prior as an **optional, ablated, switchable regularizer** for the Route-B planner. Math stays alive, mainline takes no hardware debt.

## 4. Proposal D: Physiological Twin (conditional GO, identifiability first)

**Kept insight**: single-singer joint inversion (`θ_anatomy` shared, `u(t)` per-utterance) — personalization as physical parameter identification, DSS-aligned.

**Correction 1: drop "fails fully on anyone else."** Exclusivity needs no non-transferability; graded form: `θ_target` measurably affects resonance, source behavior, articulation, timbre (reported per-item, with per-item transfer decay). "Twin–self < self–self" stays as `TARGET (unverified)`, never an established claim.

**Correction 2 (top problem: ill-posed; DSS-style identifiability gate goes first):** split **D0 (Tier 2) = audio-only inversion, answering "can individual parameters be stably recovered at all" first**; **D1 (Tier 2) = audio + EGG**; full twin to Tier 3. D0's first experiment is synthetic recovery — known θ → forward → audio → inverse → θ̂ — with per-item errors (tract length, area function, source parameters, nasal coupling). This Q-NOEGG-shaped experiment is the **most keepable, most front-loadable experiment in the whole proposal**.

## 5. Proposal E: Immediate GO (least controversial part)

**Verdict: build now.** `Jyutping → phonological structure → gesture score → physical parameters` needs no EGG/MRI/EMA/FEM and is natively compatible with current Route-B. **Restructured E0 compiler (adopted verbatim, no four-layer over-abstraction in v1):** Jyutping → Phonological Compiler (Segment / Tone / Duration / Checkedness / Nasality / Context) → Gesture Score (Laryngeal state / Oral constriction / Pressure state / Velum state / Event source) → Physical Renderer.

## 6. Target-Hypothesis Table (all former "limits" downgraded)

| Item | TARGET (unverified) | Baseline |
|---|---|---|
| 9-tone ID under melody | ≥97% | TBD (human baseline and current ceilings alike unmeasured; 98–99%/80% must not be cited as facts) |
| -p/-t/-k ABX indistinguishable | p>0.3 | TBD |
| -m/-n/-ng 3-way | ≥99% | TBD |
| Zero-shot edge syllables | ≥90% | TBD (C is Research Track; frozen till Tier 3) |
| Anatomy-length/area/OQ recovery | <5% / itemized / <0.05 | Q-NOEGG measures first; nothing enters design docs before evidence |
| Q-EAR1 indistinguishable / MUSHRA ≥85 | Not pre-assumable | Tier-3 research targets |

**Discipline note**: no number enters architecture docs without a gate evidence ID.

## 7. Individual Resource Ranking (kept; EGG decision deferred)

| Rank | Proposal | Bottleneck | Cost |
|---|---|---|---|
| 1 | E0 compiler | Time only (lexicons/literature public) | ≈0 |
| 2 | A0 minimal laryngeal model | Code + digitized literature curves | ≈0 (EGG deferred to A1, bought on Q-NOEGG outcome) |
| 3 | B0 event extension | Code + existing FDTD stack | GPU rental |
| 4 | D0 audio-only inversion | PINN + joint-inversion compute | AutoDL rental |
| 5→ | A1/B1 sensors, C precursor, D1/full twin | EGG/pressure/nasal-flow purchase, checkup MRI, collaboration beamtime | Released per Q-NOEGG and Tier gates |

Substance unchanged (C hardest, E easiest); the change is **EGG demoted from upfront purchase to post-Q-NOEGG upgrade**, and A0/B0/D0 all start zero-hardware.

## 8. FEM Pathway (layered verdict)

Layer-A 1D Webster-FEM: Tier-1 tooling (natural Webster-PINN upgrade, desktop-seconds). Layers-B/C 3D fine structure and fold-solid FEM: **deferred to Tier 3**, pending Q-NOEGG and B0 event-layer results. Free FEniCSx + Gmsh kept. Three walls (area–length duality / source–filter entanglement / absolute scale) and ladders (dispersion fixes length / EGG-or-constraint-battery / nasal–oral contrasts + glides + global damping) kept as Tier-2 inputs; D0 first tests how far inversion goes with no fine FEM.

## 9. Q-NOEGG: The #1 Hardware-Decision Experiment

Known anatomy → forward FEM → synthetic audio → inverse → recovered anatomy (itemized errors), then held-out tone/vowel/consonant/pitch prediction. Fail → buy no hardware. Pass → audio-only vs audio+EGG A/B, then purchase decision. Decision tree:

```
                 ┌──────────────┐
                 │ Q-NOEGG      │
                 │ identifiability
                 └──────┬───────┘
                        ↓
                EGG worth buying?
                  /           \
                NO             YES
                │               │
          audio-only       audio + EGG
                │               │
                └───────┬───────┘
                        ↓
                  individual model
                        ↓
                    Digital Twin
```

Constraint battery (GCI/ZFF, H1*–H2*/CPP/tilt, swept glides, 9-tone multi-condition, humming, effort grading, Sundberg covariation) and the joint objective kept as D0/A1 ammunition; high-register sparsity, split-domain freezing, and posterior-variance outputs kept as honest boundaries.

## 10. Donor + Ear Pathway (Tier-3 research, off mainline)

Full protocol kept (donor skeleton, target-only dry voice, eight knobs, pairwise preference optimization, four disciplines), status-marked **Tier-3 research**: mainline never depends on it. Gate definitions kept (Tier-3 targets, never cited as capability claims early): **Q-EAR1 (anchor gate)** 30–50 phone×tone anchor syllables ABX (n≥5 native listeners), human/synth discrimination not significantly above chance (p>0.1); **Q-EAR2 (sentence gate)** untuned full sentences MUSHRA similarity ≥85 (human reference = 100); **Q-EAR3 (cross gate)** ear-tuned vs algorithm-inverted parameters agree on anatomy θ within tolerance — the cheapest future independent-replication evidence. Tuner requirement (native Cantonese + trained ears) already satisfied by the principal — not a bottleneck; ABX acceptance still needs ≥5 independent native listeners.

## 11. Restructured Route: Tiers, MVP Chain, Six Experiments, Master Gate, Branch Position

### Tier split (adopted)

- **Tier 1 (now)**: E0 compiler + A0 minimal reduced-order laryngeal model + B0 checked/nasal event layer — forming the **Cantonese Physics MVP**: `Jyutping → Gesture Compiler (E) → laryngeal + oral + velum states (A0/B0) → physical renderer → waveform`.
- **Tier 2 (causal order: E0 → D0 → A1/B1 → D1)**: D0 (audio-only inversion — recoverability first, BEFORE any EGG purchase per Q-NOEGG) → A1 (EGG calibration, targeted at breaking D0's source/tract ambiguities) + B1 (minimal pressure experiment first: predicted -p/-t/-k trajectories vs measured proxy, NOT a full aero build) → D1 (audio + EGG). Tier-2 upgrades the evidence class from correlational-acoustic to **forward-causal physical**: `physical state → renderer → predicted signature vs real signature`. Entry rule: no 97/99-style numeric chasing; the four pre-registered gates are CAN-T2-01 (tone×melody identity), CAN-T2-02 (pressure→codas), CAN-T2-03 (velum→zero, cross-vowel/speaker), CAN-T2-04 (citation-vs-continuous length mechanism).
- **Tier 3 (research)**: C manifold, full twin, FEM layers B/C, ear preference optimization. C rides alongside as a research branch, never a mainline dependency.

### MVP chain

```
                 ┌───────────────┐
                 │ Jyutping      │
                 └───────┬───────┘
                         ↓
                ┌─────────────────┐
                │ Gesture Compiler│
                │       E         │
                └───────┬─────────┘
                         ↓
          ┌─────────────┼─────────────┐
          ↓             ↓             ↓
     Laryngeal       Oral/Stop      Velum/Nasal
       A0               B0             B0
          │             │              │
          └─────────────┼──────────────┘
                         ↓
                  Physical Renderer
                         ↓
                  acoustic gates
                         ↓
                  perceptual gates
                         ↓
               Cantonese-specific GO
```

### Six hard Phase-1 experiments (adopted, reuse notes folded in)

- **G-CAN-01 compiler correctness**: 9 tones, checked tones, -p/-t/-k, -m/-n/-ng, long/short vowels, syllabic m/ng, pinjam changed tones — zero logic errors.
- **G-CAN-02 tone identifiability**: same syllable across tones, physical source model vs f0-only baseline — **no presumed winner**.
- **G-CAN-03 melody conflict**: same tone across melodies A/B/C, tone-identity preservation (the true core experiment of A).
- **G-CAN-04 checked coda**: -aa/-ap/-at/-ak contrasted on duration/closure/pressure/release/spectral transition (reuse P3 articulatory-event methods).
- **G-CAN-05 nasal coda**: -am/-an/-ang on nasal coupling, zero movement, F1/F2, antiresonances, held-out vowels.
- **G-CAN-06 length contrast**: fixed target geometry, vary only duration and relaxation τ, verify undershoot emergence.

### Cantonese Physics MVP Gate (Phase-1 master gate, qualitative GO conditions)

All required simultaneously: ① 9-tone compilation logic-error-free; ② no structural tone-identity collapse under melody change; ③ stably producible checked-coda acoustic signatures for -p/-t/-k; ④ stably producible nasal signatures for -m/-n/-ng; ⑤ verifiable duration→undershoot relation for aa/a; ⑥ independent acoustic/physical verification passed; ⑦ no catastrophic mismatch on at least one real Cantonese held-out corpus. No 97/99/90 as Phase-1 master criteria.

### Master verdict table (adopted)

| Dimension | Verdict |
|---|---|
| Strategic direction | GO |
| DSS Physics First consistency | High |
| E compiler | Immediate GO |
| A laryngeal physics | GO, but reduced-order MVP (A0 first) |
| B stop/nasal codas | Strong GO, high priority |
| C manifold | Research only |
| D digital twin | Conditional GO, identifiability first |
| FEM full stack | Deferred (Tier 3) |
| EGG purchase | Q-NOEGG first, then decide |
| MRI/EMA | Deferred, never a mainline prerequisite |
| 97/99/90 numbers | All downgraded to target/hypothesis |
| Declare "Cantonese exclusive physics system established" | NO |
| Build Cantonese Physics MVP | Clear GO |

### Branch position (adopted)

Mandarin Route-B mainline untouched; this proposal stands as **`Cantonese-Exclusive Physics Branch`**, sharing L3/FDTD/physical-validation infrastructure, owning its phonological compiler, gesture states, and Cantonese-specific gates. No "system established" declarations — only the MVP gate counts.

### N1–N4 execution refinements (this revision's delta over the review text)

- **N1**: A0 pinned to LF-Rd/OQ/f0-target tone map (with source-quality readouts), no muscle quadruple; B0 pinned to pressure-state-machine + velum event layer; D0 pinned to audio-only synthetic recovery first. Zero fuzzy items in Tier 1.
- **N2**: C's zero-hardware precursor (acoustic-only low-dim trajectory prior, optional regularizer, ablation gate) keeps the math alive.
- **N3**: all numbers kept but relabeled TARGET + baselines TBD — ambition and discipline both.
- **N4**: ear pathway Tier-3'd, but Q-EAR3 defined and kept (cheapest future independent replication).
