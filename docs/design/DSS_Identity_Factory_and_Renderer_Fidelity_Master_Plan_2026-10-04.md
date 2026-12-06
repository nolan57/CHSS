# Master Plan — Extreme-Precision Identity Construction + Identity-Faithful Rendering

**Date:** 2026-10-04 · **Rev:** 3 — third-party review disposition folded in (Level-4 amendments) · **Status:** **GO WITH AMENDMENTS** (review 2026-10-04: Master Plan GO · Implementation CONDITIONAL GO · first execution phase = A0→A1→A2→A4 only; see `Third-Party_Review_of_DSS_Identity_Factory_and_Renderer_Fidelity_Master_Plan.md`) · **Parent architecture:** `Extreme_Precision_Phoneme_Identity_Construction_and_Reproducible_Phoneme_Rendering.md` (Architecture v2) · **Execution authority:** `DSS_Extreme-Precision_Execution_Checklist_v1.md` (EP-00…EP-15) · **Order:** "Constructing phoneme identity with extreme precision is fundamental, and rendering that precisely reproduces phoneme identity is the foundation… this must be achieved by leveraging all knowledge already available, and an implementation plan must be provided" · **Ground:** every claim below cites committed code/evidence; code-accurate at `DSS_project` `2e7b1cd`

### Third-party disposition (frozen)

| Item | Disposition |
|:--|:--|
| Architecture / IdentityFactory / IdentitySet / renderer fidelity contract | **GO** (absorb closed-loop as top-level principle) |
| As immediately actionable item-by-item checklist | **NO-GO** until Level-4 amendments (below) |
| First execution phase | **WP-A0 → A1 → A2 → A4** only — do **not** run B2/B3/B4/B5 in parallel with IdentityFactory |
| External literature | prior/bound/sanity-check **only** — never DSS identity targets (real corpus remains authority) |

### Level-4 amendments (binding)

1. **A-METRIC** — drop “100% real-vowel-pair separation”. Use: high within-regime discriminability + known human-confusion topology + **no artificial over-separation**.
2. **A-ANCHOR ±50 Hz** — explicitly **Identity Regression Guard** (anti-drift), **not** a precision gate. Precision tolerance is evidence-derived (uncertainty + within-cluster spread + solver residual + FD/WG agreement).
3. **A3 6-constraint inversion** — **CHALLENGER** only (baseline-3 vs 6; material information gain > added instability before PCF-2). Not the next production solver.
4. **B3 lattice refinement** — **numerical realization challenger** only; must prove **effective continuous area function / transfer operator unchanged** before production. Otherwise Geometry ≠ Renderer is re-obscured.

### Additional review constraints (from Architecture v2 + checklist)

- IdentityFactory is **offline**; Runtime never calls it (no reverse write: Renderer/Geometry/Source/Realization/Perception ─X→ Identity).
- Inversion emits **GeometryCandidateSet** (Pareto), not a single-best geometry.
- BW/Q start as **diagnostic**; F4 is **diagnostic/conditional**, not a primary identity constraint.
- PCF-1 stays frozen; PCF-2 is a new version.
- Protected surface: P0/P1 CLOSED · Runtime object model FROZEN · D-RTF CLOSED · PCF-1 FROZEN.

---

## 0. Thesis — the two conditions as *necessary*, and the loop as what makes them *sufficient*

**Standing architectural claim (accepted):** extreme-precision *construction* of phoneme identity is fundamental; extreme-precision *rendering that faithfully restores* that identity is the baseline. Together they are the **key necessary conditions** for overall architecture viability. Alone they are necessary but not sufficient — they become sufficient for feasibility **only as a closed loop**, not as two isolated capabilities:

```text
        ┌──────────────────────────────────────────────────────────────┐
        │                                                              │
        ▼                                                              │
  [DEFINE]          [REALIZE]        [MEASURE]         [COMPARE]         │
  IdentityFactory → PhonemeTrajectory→ Observation      continuous     │
  → PCF package     → Renderer        (regime-aware)    d_id metric      │
        │                                                │              │
        │            [ATTRIBUTE]  ◄──────────────────────┘              │
        │            Component validity ≠ Renderer certification        │
        │            (contract layer isolates the fault)                │
        ▼                                                               │
  [ADOPT]  PCF adoption gate / [CERTIFY] RealizationContract ───────────┘
```

The architecture already owns every box except five: **anchor precision** (BW/Q/uncertainty), **cluster identity** (exemplar sets instead of singletons), a **continuous identity metric**, the **formalized factory + adoption gate**, and **renderer-internal physicality upgrades**. This plan assembles them from knowledge **inside and outside** the project. Nothing here re-derives what is frozen; nothing here re-opens a falsified path.

```text
NECESSARY (accepted)                    SUFFICIENT (this plan closes the loop)
─────────────────────                   ─────────────────────────────────────
Pillar A  identity CONSTRUCTION    ──┐
  (measured → inverted → packaged)   ├──► DEFINE → REALIZE → MEASURE → COMPARE
Pillar B  identity RESTORATION     ──┘         → ATTRIBUTE → ADOPT / CERTIFY
  (renderer realizes, never redefines)
```

---

## 1. Knowledge inventory ("leverage all knowledge already available" — in-repo + external)

### 1.0 External knowledge to leverage (outside the repo, map into A/B tracks)

These are **not** new free parameters. Each external source is either (i) a *prior / bound / sanity check* on an already-registered quantity, (ii) a *measurement protocol* that hardens an existing instrument, or (iii) a *physical law* that replaces an idealization the gates already flagged. Forbidden: importing absolute envelope targets (falsified §1.2 #1) or re-deriving frozen contracts.

| External knowledge | Source family | How it enters this plan | Track |
|:--|:--|:--|:--|
| Formant **bandwidth/Q norms** for vowels (adult M/F F1–F3 + BW) | Hillenbrand et al. 1995; Peterson & Barney 1952; classic ESPS/Praat tables | **External prior** for A1 BW/Q anchors and the `30 ≤ bw ≤ 500` LPC filter — regression check, not a replacement of geo-lib `formants_meas` | A1 |
| LPC / formant **measurement protocol** (window length vs F0; LPC order rule 2+fs/1000; median-over-stable-nucleus) | Praat/ESPS community practice; Hillenbrand & Gayvert 2005 reliability study | Hardens stage-1 measure: window length must scale with F0 (register-aware), stability selection already uses per-window `q_g` — add an external reliability bar to A-ANCHOR | A0/A1 |
| **Perturbation theory** of area functions (which tube regions move F1/F2) | Chiba & Kajiyama 1941; Flanagan; Fant 1960/1980 | Informs the 10-D articulator search Jacobian / which DOF to trust; explains why local a44 polish recovered 0 Hz (local valley) and why mid-vowel F2 is mesh-sensitive (B3 witness) | A3, B3 |
| **Quantal theory** (acoustic stability regions; identity should sit in plateaus) | Stevens 1972/2000 | Design principle for A2 clusters: prefer exemplars whose F1/F2 sit in low-sensitivity regions; explains e/o near-merge as a *quantal-adjacent* pair needing BW/Q + multi-cue, not just peak position | A2, A4 |
| **Vowel normalization / speaker space** (Lobanov z, Nearey log-mean) | Lobanov 1971; Nearey 1978/1989 | Selection rule for speaker-class clusters in A2; prevents singer-general mean collapse (§1.2 #2) with a principled transform instead of ad-hoc averages | A2 |
| **MRI / EPIMRI vocal-tract area priors** (physiological bounds, length, velum) | Story 1996/2008; Maeda 1990 PCA of tract shapes | Stage-2 inversion bounds (replaces naive gradient; CAN-NEG-02); Maeda-style low-D articulator basis can replace or regularize the 10-D search | A3, A5 |
| **Nasal pole–zero models** (side-branch anti-resonance; velum coupling) | Fant 1960/1980; Maeda | Physical form of B5 nasal branch (`nasal_weight(t)` + parallel side-branch) — zeros are the deferred A7/B5 quantity, not invented | B5, A7 |
| **Glottal-source measures** (H1–H2, H1–A1, CPP, spectral tilt) and LF parameter set | Fant; Hanson 1995; Airas; Alku | B4 maps measured `h1h2_db_typ` → LF via existing `tension→RA`; `can_tone.py` already has the instruments | B4 |
| **Lip radiation impedance** (frequency-dependent, not a scalar) | Flanagan; Fant; Morse–Ingard | B2 replaces `r_lip = −0.95`; HF R0–R3 already proved radiation is currently *flat* — this is a bounded physical upgrade, not a darkness lever | B2 |
| **Digital waveguide / KL scattering** + independent FDTD validation | Kelly–Lochbaum 1962; Cook 1989; Smith; project B-b-02 | Already in-repo as the arbitration standard; external role = treat B-b-02 LSD ≤ 2.04 dB as the *minimum* independence bar for any identity change | A3, B3 |
| **Consonant locus / noise-source models** (frication spectrum, burst place cues) | Stevens locus theory; Jakobson-Fant-Halle | External prior for P3H1 event-source placement/shape; the 90-sample matrix remains the regression base (in-repo GO) | B5 |
| **Low-F0 multi-cue vowel perception** (F1 often unresolvable; F2/tilt/duration carry ID) | Kewley-Port; Assmann; Lotto; Hirsh-Pierce | Explains the *measured* @120 isolated floor (real 2/5) without opening a renderer indictment; grounds D-120-sem → syllable-level acceptance (matches hierarchical SYL/WORD) | A4, G1-C |
| **Coarticulation / articulatory phonology** (gestural overlap, not point-to-point) | Browman & Goldstein; Öhman | Phase III TransitionModel: real-transition geometry library instead of smoothstep-only; identity constraint (two components = two IDs) already in PCA-3 `transition()` | Phase III |
| **Cantonese vowel/initial inventory + norms** | Bauer & Benedict; Zee; PolyU recognizingVowel/Initial (already downloaded) | A7 coverage table for CN/HK; L2 calibration already landed (œ/yu, pʰ/tʰ centroids) — external role is completeness + perceptual norms for pilots | A7 |
| **Perceptual evaluation method** (ABX / identification / intelligibility; panel power) | Standard SVS/phonetics practice; project C1–C8 + C3_new | Human gates stay; credibility audit already registered single-listener n-limits — external method justifies panel only when principal declares | G1-C |

**Rule for every external row:** it must land as a *field, bound, protocol, or gate bar* with a file + evidence JSON — never as an untracked narrative claim.

### 1.1 Proven capabilities (use as-is)

| Knowledge | Where it lives | Role in this plan |
|:--|:--|:--|
| Identity chain: real audio → LPC(18) roots → per-window median F1..F3 → 10-D articulator search on the **validated lossy Webster chain** → a44 → a19, per-frame confidence `q_g` | `data_pipeline/data03_stg2_real_geo.py` | factory core (kept) |
| **LPC root bandwidths are already computed and used as a validity filter (`30 ≤ bw ≤ 500`) but discarded as targets** | `data03_stg2_real_geo.py:139-145` | **unused knowledge #1** — becomes the BW/Q anchor source (§3 A1) |
| Envelope-maxima formant picker, lowest-n true order | `acoustic_state.py:_local_peak_formants` | cross-check instrument |
| harm-env P1.3 measurement **PASS @120** (low-F0 measurable path exists) | Track-A report, 2026-10-03 | per-register anchors (§3 A1) |
| Exemplar selection rules: /i/ max F2+0.3F1, /u/ min F1+F2, /a/ max F1, /e/o/ by measured F2 | P1 arbitration / E2 | cluster identity (§3 A2) |
| Exemplar targets separate through the **full chain**: E2 dF1 246–488 / dF2 344–818 Hz (female/male), machine–human consistent | E2 report (`f8b6fe2`) | proof that cluster targets survive realization |
| Triple-solver arbitration: validated Webster ↔ FD reference (`tract/ref_fd_solver.py`) ↔ KL waveguide 44-seg; B-b-02 6/6 transitions LSD ≤ 2.04 dB | B-b-02 report | mandatory verifier for any identity change |
| Full LF parameter set (go/ph/k/tp/tw/td/bp/bw/bd/la), `tension→RA` mapping, phase-continuous `lf_flow_f0t`, F0-regime aspiration map β(120)=−4.4/β(350)=−2.3 | `tract/source_interface.py`, `kl_renderer.py` | source-side precision (§4 B4) |
| H1H2 / spectral-tilt / CPP measurement functions | `can_tone.py:171-189` | source-transfer gate (§4 B4) |
| `h1h2_db_typ` anchor field in primitives (currently `None`) | `phoneme_primitive.py:102` | anchor slot already reserved |
| Event source for consonants **GO** (P3H1 4/4+12/12+9/9) + corpus-scale consonant planning **GO** (P3H2, human pilot 10/12) | P3H1/H2 reports | consonant identity realization (§4 B5) |
| `KLRenderer.render` already accepts `meta["event_source"]`/`event_node` | `kl_renderer.py:174-182` | wiring slot exists |
| Velum/oral gate PASS (T2-03), `nasal_weight(t)` D6 extension, `velar_nasal_vowel` wiring | CAN-T2 report, guidance path ② | nasal branch (§4 B5) |
| D-RTF CLOSED_ALL_MET B1–B6 (GPU L2 0.0422 ≤ 0.05) | D-RTF evidence | headroom budget for fidelity work (§4 B7) |
| PCA-3 8/8, PCA-R 12/12, runtime freeze I1–I6, ComponentValidator G01..D01 | PCA gates | object model = the loop's skeleton |
| C3_new natural **5/5** after aspiration regime map; C1 6/6 @385; Gate B 50/50 | C3_new_p1 (`402f0b9`) | perceptual baseline that fidelity work must not regress |
| Per-window determinism (content-hash seeds, deterministic Nelder-Mead) | `data03_stg2_real_geo.py` | factory must stay bit-reproducible |

### 1.2 Falsified paths (negative evidence — never retried)

1. **Absolute envelope matching is ill-posed** (~5 dB model-family gap, probed rounds 1–10): only formant **positions** — and quantities invariant to the family gap (spacings, pole ratios) — are legitimate targets. This plan adds BW/Q, which are *ratio-class* quantities, not dB targets; it does **not** chase absolute dB envelopes.
2. **Two-level mean collapse** (regression + mean geometry): singer-general means cannot be production identity. Cluster/exemplar sets only; a mean row may exist solely as the regression-comparison canonical.
3. **Naive inversion unstable** (CAN-NEG-02): inversion must stay inside the validated Webster chain with physiological bounds, never a naive gradient path.
4. **Spectral repair ≠ perceptual closure** (Case B): fixing HF via β did not fix @120 which-real; per-axis levers need their own perceptual gate.
5. **Forbidden levers stand**: centroid lever, β-for-C3, moving bar 0.8, render→real as PASS.
6. **5-AFC isolated-vowel @120 cannot discriminate** (real-speech floor 0.4): all @120 perceptual claims move to syllable/character-level tasks (semantic DR in progress).
7. **Duration is not the aa/a carrier** (T2-04); tone realization is register-binned (D-REG).

### 1.3 Deferred decisions this plan may re-open *with evidence only*

- **19→44** (VOI unmet; challenger gate `rq_p1_6_voi_challenger.py` exists) — §3 A5 recomputes VOI with richer anchors.
- **L3 coarticulation** (`TransitionModel` skeleton; smoothstep placeholder) — §5 Phase III uses the real-geometry corpus's coarticulated frames.
- **Phoneme expansion HOLD** stands until the renderer passes ZW-V1 — coverage work (§3 A7) is *factory-side* and does not violate the hold.

---

## 2. Guiding principles (inherited, not new)

1. Identity is **measured**, carried by inverted geometry, represented by forward H(f) — I3 keeps them separate; the factory strengthens the anchor, never lets geometry redefine it.
2. Every measurement declares its regime (`ObservationContext`, D3-R0.2) — F0, register, spacing. Register-blind anchors are the source of the @120 class of confusion.
3. Component validity ≠ Renderer certification (D3): the loop's fault isolation depends on this staying sharp.
4. Dual/triple-solver arbitration is mandatory for any identity-affecting change.
5. Determinism: factory output must be bit-reproducible (content-hash seeds).
6. IG-3 judges only; human gates remain; single-listener results are explicitly n-limited.

---

## 3. Track A — Identity Factory (extreme-precision construction)

### A0. Formalize the factory (pure packaging, no science change)

Name the existing three-stage offline chain as one pipeline with one evidence contract:

```text
IdentityFactory (offline tool, NOT a runtime object — Core stays clean)
  stage 1  measure      real audio → per-window (F1..F3, BW1..3, q_g, window refs)
  stage 2  invert       validated Webster chain, physiological bounds, per-window
  stage 3  verify       triple-solver arbitration + anchor match
  stage 4  package      PCF-n emit with provenance + uncertainty
  stage 5  adopt        PCF adoption gate (below) → Registry (new version id only)
```

**PCF adoption gate** (new, formal): a package enters the Registry only through — COMPONENT-G01..D01 (existing) + I3/I4 (existing) + identity regression vs the incumbent version (sha16 delta table, formant/BW deltas within registered tolerances) + DR citation. Runtime may never rewrite a registered identity (red line; §38 debt list, D-A9 injection violation).

### A1. Anchor upgrade v2 — the core precision move

Current anchor = 3 scalars (mean F1/F2/F3, n=254 windows). Upgrade, all from already-computed quantities:

- **BW1..3 + Q1..3**: median of the already-computed LPC root bandwidths per window (`data03_stg2_real_geo.py:144`), q_g-weighted per vowel; cross-checked against envelope-maxima −3 dB bandwidths on the forward H(f) (two independent estimators must agree within a registered tolerance, else the window is down-weighted).
- **F4** where SNR allows (LPC(18) supports it; accept-gate `180 ≤ fq ≤ 3600` already bounds it).
- **Uncertainty**: per-window IQR + `q_g` carried into the package as first-class fields (contract slot exists: `AcousticStateRef.bw1_hz/q1`, `env_sha16`).
- **Per-register anchors** where measurement demands it: the harm-env P1.3 path (PASS @120, Track-A) provides low-F0 measurement; anchors gain a `regime` field instead of being register-blind.
- **Anti-resonance/zeros**: deferred to the nasal/consonant phase (A7/B5) — poles first, zeros where the event-source path lands.
- **H1H2 anchor slot**: `h1h2_db_typ` filled from real-audio measurement (`can_tone.py`) — realization-side anchor, kept out of identity per I1/I2 (it is a SourceState fact, not identity).

Gate: **A-ANCHOR** — every vowel's upgraded anchor must reproduce the incumbent positions within ±50 Hz (**Identity Regression Guard / anti-drift only**; this is **not** a precision bar) while adding BW/Q/uncertainty; evidence `identity_factory_anchor_out.json`. Precision tolerances are evidence-derived (measurement uncertainty + within-cluster spread + solver residual + FD/WG agreement).

### A2. Cluster/exemplar identity sets (mean collapse → sets)

Per vowel: K exemplar clusters selected by the P1 rules + q_g weighting, each cluster carrying its own anchor record. Production identity = **set + selection rule** (per register/speaker-class), never a singer-general mean. The canonical singleton stays only as the regression anchor. E2 already proved exemplar targets survive the full chain with machine–human consistency — this generalizes that to the identity layer.

Gate: **A-CLUSTER** — between-cluster d_id separation ≥ within-cluster d_id spread for every vowel pair (the e/o pair is the named witness).

### A3. Inversion upgrade: match positions **and** bandwidths — **CHALLENGER ONLY**

The 10-D articulator search currently matches 3 constraints; with A1 it matches 6 (F1..F3, BW1..3), q_g-weighted, **per window** (solutions are never averaged — only the canonical regression row is a mean, per §1.2 #2). Still underdetermined, but the added ratio-class constraints materially shrink the feasible set (the falsification lesson: positions + ratios, not envelopes).

Gate: **A-INVERT** — triple-solver LSD ≤ 2.04 dB (B-b-02 bar, unchanged) **and** forward H(f) pole positions within the A-ANCHOR tolerances.

### A4. Continuous identity metric + evidence-based gate recalibration

Replace the 3-basin ±200 Hz scalar identity test with a **declared-regime continuous distance**:

```text
d_id(A, B) = w_p · pole-position distance (F1..F4)
           + w_s · spacing-ratio distance (F2/F1, F3/F2)
           + w_q · Q-ratio distance (Q1..Q3, once A1 lands)
```

All weights and thresholds derived from the measured cluster distribution (A2) and registered in the gate suite + criteria index — recalibration is recorded, never silently loosened (workflow rule). `AcousticState.matches()` and Gate A become special cases of `d_id`.

Gate: **A-METRIC** (amended, Level-4) — high within-regime discriminability on the anchor corpus, **known human-confusion topology** reproduced (e–o compression among the *largest* confusions; instrument must match perception's known structure, E2/c3new evidence), and **no artificial over-separation** of categories that real speech overlaps. **Do not** require mechanical 100% real-vowel-pair separation.

### A5. 19→44 VOI decision (re-open with evidence, not desire)

With 6-constraint anchors the value-of-information changes. Re-run the VOI challenger (`rq_p1_6_voi_challenger.py` path) with the upgraded anchors; the named witness case is **mid-vowel e/o F2 compression (render separation 44% of real)** — if 44 internal segments cannot express the measured e/o distinction even with BW constraints, that is the VOI evidence. Decision stays with the standing rule: adopt only if VOI + all five frozen prerequisites (coverage, acoustic coverage, physical validity, regression stability, perceptual evidence) pass.

### A6. PCF-2 freeze + adoption-gate DR

Emit `pcf2_canonical_phonemes.json` (component ids `canon::<p>::pcf2-<date>`): upgraded anchors, cluster sets, uncertainty, per-register entries, provenance chain. Freeze via the adoption gate; identity regression vs pcf1 published as a delta table. New validator gates: **IDENTITY-U01** (uncertainty present), **IDENTITY-R01** (per-register anchors where measured).

### A7. Coverage closure (factory-side; expansion HOLD untouched)

V1-VOWEL-INVENTORY closure on the closed CN/HK set: 7 vowels (incl. œ/yu from the L1 inventory) + Cantonese initials via the P3H1/H2 GO path. Nasal zeros enter with the velum/nasal-weight wiring. This is *identity construction* work — the renderer-side expansion hold (until ZW-V1) is unaffected.

---

## 4. Track B — Renderer fidelity (extreme-precision reproduction)

### B1. Make "identity reproduction" a number: transfer gates

New renderer gates, measured through the regime-aware observable layer against the anchor set:

| Gate | Measures | Bar source |
|:--|:--|:--|
| **R-POS** (exists) | rendered F1..F3 vs anchor | current HF/position gates |
| **R-BW** (new) | rendered BW1..3/Q1..3 transfer error | derived from A1 measurement noise floor |
| **R-SHAPE** (new) | `d_id(render, anchor)` per (component × regime) | A-METRIC thresholds |
| R0–R3/HF (exists) | layer attribution on regression | unchanged |

These convert "rendering that precisely reproduces identity" from an aspiration into certified cells of the existing `RealizationContract`/`CertificationReport` machinery.

### B2. Radiation impedance (bounded, renderer-internal)

Replace the scalar `r_lip = −0.95` with a proper frequency-dependent lip radiation impedance. HF R0–R3 attribution measured radiation as a flat 0.05 gain — excluded from the HF gap — so this upgrade is bounded-risk and removes a known physical idealization. Gate: R-SHAPE improves or is neutral; no identity regression; D-RTF re-checked (B7).

### B3. Internal lattice refinement (D6-safe) — **NUMERICAL CHALLENGER ONLY**

Refine the **renderer-internal realization mesh** (44 contract segments → N internal lattice segments with matched interpolation). This does **not** touch the frozen D6 19-node geometry contract or the GeometryAdapter — geometry representation unchanged; only the realization discretization. The named witness is again e/o F2 compression (mid-vowel F2 is the most mesh-sensitive quantity). Gate: B-b-02-style LSD vs independent solver + R-SHAPE; if the e/o gap closes at 44 internal segments, A5's VOI question may resolve *without* touching D6 at all.

### B4. Source-side precision (inside the registered prohibitions)

- **H1H2 control**: map `h1h2_db_typ` anchor → LF parameters via the existing `tension→RA` mapping and verify with `can_tone.py` H1H2/tilt measurements. This gives the source a *measured* target instead of the current fixed `lf_controls`.
- The aspiration regime map is frozen as-is (β-for-C3 prohibition; centroid lever forbidden). Spectral-tilt work, if any, enters only through its own pre-registered lever + perceptual gate (Case B lesson).

### B5. Nasal + consonant realization into the runtime path

Wire the GO-approved pieces: velum-lowered → parallel nasal side-branch (nasal_weight(t), T2-03 physics), constriction-localized event source for consonants (P3H1) — the `KLRenderer.render` `meta["event_source"]/event_node` slot already exists, so this is a trajectory-meta contract plus waveguide branch work. Gate: consonant identity via R-SHAPE on the event-source matrix (P3H1's 90-sample matrix as the regression base) + H2-style human pilot for the perceptual side.

### B6. Certification automation

Run the `RealizationContract` matrix mechanically: (component × F0 grid(10) × α grid × register) → `CertificationReport` cells with identity_preservation verdicts from R-POS/R-BW/R-SHAPE. This is the standing instrument that keeps "Component validity ≠ Renderer certification" operational — a renderer regression can never silently pass as an identity change.

### B7. RTF regression after every renderer change

D-RTF B1–B6 re-run after each of B2/B3/B4/B5 (current headroom: L2 0.0422 ≤ 0.05). Fidelity work that breaks real-time is rejected regardless of R-SHAPE gains.

---

## 5. Sequencing and evidence discipline

| Phase | Content | Pre-registered gate | Evidence | Depends on |
|:--|:--|:--|:--|:--|
| **I-A** | A0 factory formalization + A1 anchor v2 (BW/Q/uncertainty; F4 diagnostic) | A-ANCHOR (regression guard) | `identity_factory_anchor_out.json` | — |
| **I-B** | A2 cluster/exemplar sets + A4 continuous metric | A-CLUSTER, A-METRIC (amended) | `identity_factory_cluster_out.json` | I-A |
| **I-B′** | **FIRST PHASE EXIT** — IdentitySet / PCF-2 candidate + Reference H(f) + R-POS/R-BW/R-SHAPE on pcf1 | transfer gates only | `renderer_transfer_gates_out.json` | I-B |
| **I-C** | A3 inversion 6-constraint **challenger** (baseline-3 vs 6) | A-INVERT + material-gain | `identity_factory_invert_out.json` | I-B |
| **I-D** | B1 transfer gates (if not done in I-B′); B2/B3 **deferred challengers** | R-BW, R-SHAPE | same | I-B′ |
| **I-E** | A5 VOI decision + A6 PCF-2 freeze DR | adoption gate | PCF-2 + regression delta table | I-C (+ B3 only if geometry-preserving) |
| **II-A** | B4 H1H2 source precision | R-H1H2 (new) | `renderer_source_transfer_out.json` | I-E |
| **II-B** | B5 nasal + consonant path; A7 coverage | event-source matrix + pilots | per P3H1/H2 pattern | I-E |
| **III** | L3 coarticulation upgrade (real-transition geometry library from the corpus) | CONT gates + syllable-level G1-C DR | transition evidence | I-E, @120 syllable-DR |

Standing rules: no threshold loosening without registered recalibration; failed arms are first-class results (keep the JSON + decision-log line); every phase re-runs the affected `verify_*` gates; frozen contracts (D6/D7, KAN `arith_u`, Zbio sha, PHN_DIM=58, A12, 80–700 Hz) untouched throughout; human gates stay pre-registered, and final acceptance moves from single-listener to panel only when the principal declares it.

### 5.1 File-level execution playbook (work packages → code)

Each package is independently gateable. Paths are under `DSS_project/` unless noted. Do not start a package before its dependency evidence JSON exists.

| WP | Depends | Files (touch) | New evidence | Pass bar |
|:--|:--|:--|:--|:--|
| **WP-A0** Factory packaging | — | new `identity_factory.py` (offline CLI, **not** runtime); wrap existing `data_pipeline/data03_stg2_real_geo.py` stages 1–4 | `identity_factory_run_out.json` | bit-reproducible rerun (sha16 of package == sha16 of previous run) |
| **WP-A1** Anchor v2 | WP-A0 | `data03_stg2_real_geo.py` (stop discarding LPC BW); `acoustic_state.py` (FormantState gains BW/Q/IQR/regime); `phoneme_component.PhysicalSpec` (additive fields only) | `identity_factory_anchor_out.json` | **A-ANCHOR**: F1–F3 within ±50 Hz of incumbent (**regression guard only**); BW dual-estimator agreement; F4 diagnostic; no identity sha drift |
| **WP-A2** Cluster sets | WP-A1 | `identity_factory.py` cluster stage; exemplar rules from P1/E2; Lobanov/Nearey speaker-class transform | `identity_factory_cluster_out.json` | **A-CLUSTER**: between-cluster d_id ≥ within-cluster spread; named witness e/o |
| **WP-A3** 6-constraint invert | WP-A2 | `data03_stg2_real_geo.py` loss (F1–F3 + BW1–3); Story/Maeda bounds | `identity_factory_invert_out.json` | **CHALLENGER**: baseline-3 vs 6; A-INVERT bar + material gain > instability; **not** production by default |
| **WP-A4** Continuous d_id | WP-A2 | `acoustic_state.py` (replace 3-basin ±200 Hz with declared-regime d_id); gate suite registration | `identity_factory_metric_out.json` | **A-METRIC (amended)**: high within-regime discriminability + human-confusion topology + no artificial over-separation |
| **WP-B1** Transfer gates | WP-A1 (pcf1 anchors ok) | new `verify_renderer_transfer.py`; R-BW / R-SHAPE cells on `RealizationContract` | `renderer_transfer_gates_out.json` | R-SHAPE cells populated per (component × regime); no bar loosening |
| **WP-B2** Radiation Z(ω) | WP-B1 | `kl_renderer.py` / `tract/source_interface.py` (replace scalar `r_lip`) | `renderer_transfer_gates_out.json` (B2 cell) | R-SHAPE neutral-or-better; identity sha unchanged; D-RTF re-checked |
| **WP-B3** Lattice refine | WP-B1 | `kl_renderer` internal mesh only (**not** D6/GeometryAdapter) | same + B-b-02-style LSD | e/o F2 gap ↑ toward real; LSD within bar |
| **WP-B4** H1H2 source | WP-A1 (`h1h2_db_typ` filled) | `kl_renderer` LF controls; `can_tone.py` as verifier | `renderer_source_transfer_out.json` | **R-H1H2**: measured H1H2/tilt within registered band of anchor |
| **WP-B5** Nasal + events | WP-B2/B3 | `kl_renderer.render` `meta["event_source"]` path + nasal side-branch (T2-03 physics) | event-source matrix JSON | R-SHAPE on P3H1 90-sample base; H2-style pilot |
| **WP-C0** @120 semantics DR | syllable evidence | docs DR only (no gate code) | `docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md` | principal decision: isolated vs syl/word acceptance; bar 0.8 unmoved |
| **WP-C1** syl@385 fix | WP-C0 | `render_word_example.py` / CV composition path | `g1c_c3syl_score_out.json` re-run | syl@385 → 5/5 or named residual |
| **WP-A5** VOI 19→44 | WP-A3 + WP-B3 | `rq_p1_6_voi_challenger.py` re-run with 6-constraint anchors | VOI evidence JSON | adopt only if VOI + five frozen prerequisites all pass |
| **WP-A6** PCF-2 freeze | WP-A3/A4/A5 | `pcf2_canonical_phonemes.json` + adoption-gate DR | PCF-2 + regression delta table | Registry new version id only; runtime never rewrites |
| **WP-A7** Coverage | WP-A6 | L1 inventory → factory (œ/yu geometry; Cantonese initials via P3H1/H2) | per-item PCF entries | factory-side only; renderer expansion HOLD untouched |

**Immediate critical path (third-party ordered, 2026-10-04):**

```text
FIRST PHASE ONLY (review binding):
  WP-A0 → WP-A1 → WP-A2 → WP-A4
    → IdentitySet / PCF-2 candidate → Reference H(f) → R-POS / R-BW / R-SHAPE

Do NOT launch B2/B3/B4/B5 in parallel with IdentityFactory.

THEN (after first-phase evidence):
  WP-C0 (@120 gate semantics DR) / WP-C1 (syl@385)   — product thread, short path
  WP-A3 challenger (baseline-3 vs 6)
  WP-B1 gates on PCF-1 anchors if needed early
  WP-A5 VOI → WP-A6 PCF-2 freeze
```

**Named residual that must not be forgotten:** e–o F2 compression remains **0.44× real** after the production aspiration fix. It is *not* aspiration-fixable; it is the joint A2/A3/B3 witness (cluster geometry + inversion constraints + lattice mesh).

## 6. Explicit scope guards (what this plan does NOT do)

- Does **not** modify D6/D7 geometry representation (B3 is renderer-internal mesh only).
- Does **not** introduce runtime identity rewriting or an in-runtime inverter (factory stays offline; Registry read-only at runtime).
- Does **not** use absolute envelope dB targets (ill-posed, §1.2 #1).
- Does **not** touch the forbidden levers (centroid, β-for-C3, bar 0.8).
- Does **not** unlock phoneme expansion beyond the factory-side A7 work while the renderer-side HOLD stands.

## 7. Sufficiency argument (why the loop closes)

**Necessary conditions (accepted standing claim):**
- **A. Extreme-precision identity construction** — fundamental: if the identity target is wrong, uncertain, or register-blind, no renderer can restore it.
- **B. Extreme-precision identity-faithful rendering** — baseline: if the realization cannot restore the measured identity under regime, the object model is dead.

**Why A ∧ B alone are not enough:** without a *declared-regime measure* and *fault attribution*, a perceptual miss cannot tell you whether the factory or the renderer failed — and the project already has empirical proof of that confusion class (RQD darkness vs identity; @120 isolated floor vs renderer defect). The closed loop is what turns the two pillars into architecture viability.

Perceptual failure then decomposes uniquely by construction: the contract layer attributes any observation to **identity-construction fault** (anchor/cluster/inversion — Track A) or **realization fault** (transfer gates R-POS/R-BW/R-SHAPE — Track B), because Component validity ≠ Renderer certification is enforced by objects, not by convention. Track A makes the identity target precise and uncertainty-quantified; Track B makes the realization certified against that target per regime; the adoption gate keeps the two from contaminating each other. That decomposition is exactly what the two necessary conditions require operationally when they are promoted to a working architecture — and every instrument it needs either exists (solver arbitration, contracts, observables, C3/ZW-V1 human gates), is a packaging of already-proven components (LPC bandwidths, exemplar rules, harm-env low-F0 path, event source, nasal wiring), or is an external prior/protocol from §1.0 bound to a file + evidence JSON.
