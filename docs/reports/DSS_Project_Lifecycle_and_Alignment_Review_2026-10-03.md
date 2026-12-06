# DSS / AI Singing — Lifecycle Review & Architecture Alignment

> **CORRIGENDUM — SUPERSEDED IN PART (Rev 3, 2026-10-05):** this document is a snapshot of 2026-10-03 (Rev 2 2026-10-04). §1–§10 are **historical**. Live status: **Rev 3 (§11, 2026-10-05)** — the EP-01..EP-15 arc executed with **FINAL NO-GO preserved** (Identity layer later UNLOCKED by d_id registration `0e9ce1e`; C3_new 0.5→0.7 INSUFFICIENT at the unmoved 0.8 bar; normative closed-loop certification adopted `103f2c1` closing the e-o F2 residual 0.524→0.9827; Perception is the **sole** remaining blocker). See the README decision log and `docs/reports/DSS_Credibility_Audit_SS12_2026-10-05.md`.

**Date:** 2026-10-03 · **Git head:** `7dfed68` (architecture + G1-C C3_new) · **Rev 2:** 2026-10-04 — parallel product thread committed as `417729a` (§10)  
**Scope:** full development lifecycle · current progress · open issues · decisions · **alignment audit**

---

## 1. Development lifecycle (condensed)

| Era | Milestone | Result |
|:--|:--|:--|
| Physics foundation | Route-B geometry · Stage-2 real geo · DEF-01 | KL formant limits localized; geometry path accepted |
| Existence / identity | D3 · PCF ladder · acceptance principle | Rep ≠ Renderer ≠ Observable |
| Component | PCA-0/1/2 certificates | **CLOSED** |
| Executable | PCA-3 trajectory (not WAV) | **8/8** |
| Runtime objects | PCA-R L0–L6 | **12/12**; C++ later |
| Product architecture | Hierarchical singing · F0 80–700 | **ADOPTED** |
| RQ / listen | 44.1 kHz continuous · G1-C v2 | 385 PASS · 120 FAIL |
| Dual-domain | AcousticState H(f) · A/B causal | **P0 CLOSED** |
| Geometry | 5-D retarget + /u/ · VOI 19→44 | **P1 CLOSED · 19→44 DEFERRED** |
| Memory bodies | Phoneme → Syllable → Word → Sentence → Singing | **composition contracts CLOSED** |
| Real singing | RS Benchmark v0 (OpenSinger + prompt) | baseline (not production) |
| G1-C semantics | C3 split articulation vs realism | **DR adopted** · C3_new sheet ready |

---

## 2. Current state (authoritative)

```text
P0 Dual-domain Identity              CLOSED
P1 Geometry / 5-D                    CLOSED
19→44                                DEFERRED (VOI RETAIN_5D)

Phoneme Runtime Object                PASS
Single-Memory-Body v0                 EXPERIMENTAL PASS
Syllable / Word / Sentence / Singing  EXPERIMENTAL PASS
SYL-C · WORD-C · SENT-C · SING-C      CLOSED
Composition semantic boundary         FROZEN

F0(t) glide                           PASS
D-RTF                                 CLOSED_ALL_MET
RRC-1 spectral (β=−1)                 DIAGNOSTICALLY VALID (not production source)

G1-C
├── identity @385 (C1)                PASS
├── which-real (R1)                   REALISM_TASK (0.4/0.6/0.0/0.8 preserved)
├── C3_new articulation               READY (bar 0.8, human listen OPEN)
└── C1–C8 articulation suite          OPEN

Real-Singing Benchmark v0             7 clips · RS-C1~0.59 · RS-C5~0.52
SING-2                                WAIT (after G1-C articulation)
ABI                                   NOT FROZEN
```

---

## 3. Architecture (aligned with code)

```text
                    ┌─────────────────────┐
                    │   Sentence Body     │
                    │  timing · F0(t)     │
                    │  prominence         │
                    └──────────┬──────────┘
                               │ refs
                    ┌──────────▼──────────┐
                    │    Word Body        │
                    │  stress · timing    │
                    └──────────┬──────────┘
                               │ refs
                    ┌──────────▼──────────┐
                    │  Syllable Body      │
                    │  transition · sched │
                    └──────────┬──────────┘
                               │ refs
                    ┌──────────▼──────────┐
                    │   Phoneme Body      │
                    │ Identity · Geometry │
                    │ Acoustic (F0-free)  │
                    │ Source · Realization│
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │      Renderer       │
                    │   (KL / AudioSpan)  │
                    └─────────────────────┘

SingingBody (on top of Sentence)
  notes · F0(t) · duration · vibrato · dynamics · phrasing
  → Realization only
```

**Invariants (tested):**

- Acoustic **F0-free** (I1) · Realization may carry F0(t) (I2)
- Composition **references**, never absorbs identity (SYL/WORD/SENT/SING-C)
- Singing ─X→ Acoustic / Identity / Geometry (SING-0)
- Identity authority = **geo-lib formants_meas** + continuous H(f)

---

## 4. Conclusions & rationale

| Conclusion | Rationale |
|:--|:--|
| Identity lives on **H(f)**, not harmonic peaks | causal A/B: old 1/5 vs new 5/5 across F0 |
| 120 Hz is a **realization regime** | not a geometry rewrite; F0≠identity |
| 5-D geometry is official | VOI 19→44: no material gain; cold unstable |
| Composition = refs + trajectory lift | SYL-C/WORD-C/SENT-C/SING-C identity audits |
| which-real is **realism**, not production identity | Case B: β improves spectrum, collapses @120 which-real |
| Real singing ≠ gold waveform | RS baseline = consistency layers |
| ABI last | semantic freeze → memory experiments → ABI |

---

## 5. Open issues

| Issue | Track | Notes |
|:--|:--|:--|
| **G1-C C3_new human listen** | product | bar 0.8; sheet ready |
| **C1–C8 articulation suite** | product | production for phoneme |
| R1 which-real | realism curve | do not drive β |
| RS-C1 F0 fidelity (~449 ¢ on prompt) | SING-2A | trajectory→source |
| RS-C6 human naturalness | later | package exists |
| oe/yu PENDING_GEOMETRY | low | independent extension |
| ABI (layout/ownership/…) | later | explicit decisions |
| Deployment ABI / GPU runtime | separate from D-RTF | name separately |

**Forbidden now:** bar change · render→real as PASS · β-for-C3 · centroid lever · AcousticState/P1 reopen · early SING-2 · rewriting CLOSED contracts.

---

## 6. Decision points

| ID | Decision | State |
|:--|:--|:--|
| D-P0 | Dual-domain identity | **DECIDED CLOSED** |
| D-P1 | 5-D official; 19→44 deferred | **DECIDED** |
| D-COMP | Composition boundary (refs only) | **FROZEN** |
| D-G1C-SEM | C3 split A articulation / B realism | **ADOPTED** |
| D-SING2 | Wait for G1-C articulation | **WAIT** |
| D-ABI | Freeze last | **NOT NOW** |

---

## 7. Alignment audit (code ↔ docs)

| Doc claim | Code / evidence | Aligned? |
|:--|:--|:--|
| P0 Acoustic F0-free | `acoustic_state.py` · I1 · evidence pack Δ=0 | **YES** |
| P1 5-D official | `rq_p1_1_*` · merge_u family | **YES** |
| 19→44 DEFERRED | `rq_p1_6_voi_challenger_out.json` | **YES** |
| Composition refs | `*_memory_body.h` + C-gates | **YES** |
| SING-0 invariant | `singing_memory_body.h` + SING-C | **YES** |
| D-RTF CLOSED_ALL_MET | `verify_cpp_rtf_product_out.json` | **YES** |
| G1-C C3_new bar 0.8 | `rq_g1c_c3new_build.py` | **YES** |
| which-real = REALISM_TASK | labels on score JSONs | **YES** |
| RS baseline not gold | `real_singing_benchmark.py` | **YES** |

**Gap:** product G1-C human listen still OPEN — docs and code both say so (not a misalignment).

---

## 8. Git provenance

| Commit | Role |
|:--|:--|
| `7f8ac67` | P0 + P1 closed |
| `04d9ca7` | Foundation freeze I1–I6 |
| `7710376`…`6ec8e01` | Memory bodies + SYL/WORD/SENT-C |
| `6ca9393` | Singing integrated (not production) |
| `e46fbf0`/`d4f09b6` | Real-singing benchmark |
| `7dfed68` | C3_new articulation + REALISM_TASK labels |

Uncommitted parallel thread (RTF GPU / G1-C Task-B) **left out of this docs/evidence commit** to avoid mixing product threads with architecture closure.

---

## 9. Next (only)

1. **Human C3_new** → score ≥ 0.8  
2. **C1–C8 articulation suite**  
3. R1 realism track (non-blocking)  
4. Then **SING-2A** melody/runtime (use RS baseline)  
5. ABI freeze **last**

---

## 10. Rev 2 (2026-10-04) — parallel product thread folded in (`417729a`)

The uncommitted RTF-GPU / G1-C Task-B tree deliberately left out at Rev 1 (§8) was reviewed, classified, and committed as **`417729a`** (86 files; scripts + evidence JSONs + answer packages; all wave dumps gitignored; cloud provisioning helpers credential-scrubbed to `SS_BOX_PW` env-only). Nothing in §1–§9 changed state; this addendum makes the evidence chain git-complete and records the diagnostic cascade the tree contained. All evidence regenerated 2026-10-03; commits `417729a` (fold-in) on top of `461ff93` (Rev 1).

### 10.1 What the tree contained

| Thread | Gate / finding | Evidence (now committed) |
|:--|:--|:--|
| B5 GPU L2 RTF | **0.0422 ≤ 0.05 PASS** (ORT CUDA EP, rel err 9.2e-6, a17 sha-identical) | `b5_gpu_rtf_out.json` + rollup `verify_cpp_rtf_product_out.json` |
| D-RTF rollup | **B1–B6 all PASS = CLOSED_ALL_MET** (cpp/eng re-runs: no verdict flips, hashes unchanged) | `verify_cpp_rtf_product_out.json` |
| Stimulus confounds | old which-real **INVALID_CONFOUNDED** (7/10 F0, 10/10 dur, 10/10 intensity) | `g1c_match_confounds_out.json` |
| HPS octave defect | measured real F0 ≈ ½ true → old c3/ 4/5 INVALID; rebuild ratio 1.0 all pairs | `rq_g1c_taskb_c3_rebuild_out.json` |
| Rebuilt C3 | c3_re **0.4 FAIL** · c3_120 **0.8 PASS** (pre-β) | `rq_g1c_c3_rebuilt_score_out.json` |
| v2 answers_2 (25 trials) | vowel-identity 10/12 · @385 6/6 · which-real INVALID_CONFOUNDED both registers | `rq_g1c_v2_answers2_out.json` |
| Error direction | render→real confusion (diagnostic only) | `g1c_c3_confusion_out.json` |
| F0-stratified realism | 45/45 matched; HF deficit worsens with F0 (−11.8 @120 → −20.7 @410 dB) | `rq_rqd_f0strat_out.json` + `rq_g1c_f0_strat_out.json` |
| RQD v0 | render **too dark**: HF −17.6/−11.8 dB · centroid −495/−213 Hz — architecture NOT implicated | `rq_rqd_v0_out.json` |
| HF R0–R3 attribution | darkness = source + tube transfer (R0→R1 +5..+16 dB); radiation flat (1+r_lip)=0.05; R1→R3 0.0 | `rq_hf_attrib_out.json` |
| RRC v0 (6 arms) | aspiration = only single lever closing HF (−31→+8 dB); candidate NOT adopted | `rq_rrc_v0_out.json` |
| RRC-1 calibration | **β\*=−1.0** (objective 15.9; interval [−1.5,−1.0]) — DIAGNOSTICALLY VALID, NOT production | `rq_rrc1_beta_out.json` |
| RRC-1 regression | RQD at β\*: HF +1.4 dB, L1 11.6, centroid −292 residual; **C1 identity PASS** | `rq_rrc1_regress_out.json` |
| Case B (human C3) | rrc1_nat **0.6 FAIL** · rrc1_120 **0.0 REGRESSION** ⇒ spectral ≠ perceptual | `rq_rrc1_c3_score_out.json` |
| RS benchmark v0 | executed; bench + listen page committed, clips local | `real_singing_bench/bench_out.json` |
| Word audition | manifest committed (wav local) | `audition_word/manifest.json` |

### 10.2 Status deltas vs §2 (none change a frozen contract)

- **D-RTF:** evidence chain now **git-complete** (Rev 1 §7 cited the rollup while untracked; PASS unchanged, now committed).
- **G1-C which-real (REALISM_TASK):** score set completed to **0.4 / 0.6 / 0.0 / 0.8** (c3_re / rrc1_nat / rrc1_120 / c3_120) — all preserved as realism-curve data; bar 0.8 never moved; **@120 0.8→0.0 under β\* is a realism shift, not an identity fail** (C1 PASS at both registers).
- **Renderer realization gap root-caused:** source spectrum + tube transfer darkness; aspiration β\*=−1.0 repairs spectra diagnostically but does **not** close perception (Case B). Architecture unchanged; no frozen contract touched.
- **Production gate:** first execution **C3_new articulation = 0.5 FAIL vs bar 0.8** (2026-10-04, `d0d611d`; c3_re_natural 3/5 · c3_120_matched 2/5; e↔o-dominant errors; single listener pre-registered) — **identity gates unchanged** (C1 6/6, Gate B 50/50); verdict points to renderer realization quality (RQD too-dark cascade), gate re-runs after renderer correction. See §10.5.

### 10.3 Alignment audit delta (supersedes §7 verdict basis)

All §7 rows re-verified against **committed** files at `417729a`: D-RTF row evidence now tracked; new aligned rows — matched-stimulus validity (rebuild ratio 1.0), RQD/HF/RRC-1 diagnostic labels, REALISM_TASK labels on score JSONs, RS bench execution. **Verdict: PASS.** Remaining gap unchanged: product C3_new human listen (stated identically in docs and code).

### 10.4 Reports added this round (docs/reports/, 2026-10-03)

`DSS_RQD_v0_Renderer_Quality_Diagnostic` · `DSS_HF_R0R3_Attribution_Gate` · `DSS_RRC_v0_Renderer_Correction_Sweep` · `DSS_RRC1_Aspiration_Calibration` · `DSS_RRC1_Beta_M1_Regression` · `DSS_RRC1_C3_CaseB` — plus corrigendum on `DSS_Project_Progress_Brief_2026-10-03.md` (its G1-C rows pre-date the rebuild/β/semantics chain).

### 10.5 C3_new first execution (2026-10-04, git `fabf68e` + `d0d611d`)

- **Stimulus validity fix pre-listen (`fabf68e`):** sheet originally drew renders from the old `c3/` package (INVALID_CONFOUNDED, HPS octave) — rebuilt to source from **c3_re** (natural F0, ratio 1.0) + **c3_120** (both @120); 10 trials pinned pre-listen.
- **Result: 5/10 = 0.5 FAIL vs bar 0.8 (bar unmoved)** — c3_re_natural 3/5 · c3_120_matched 2/5; principal single listener (pre-registered), 10/10 answered.
- **Error pattern:** 3/5 errors on the e↔o axis + @120 u→e, i→o; **a and i correct in every appearance**.
- **Frozen interpretation:** not an identity/architecture verdict — C1 6/6 (@385) and Gate B 50/50 stand; consistent with renderer realization quality (RQD too-dark cascade) and adjacent-pair distinctiveness compression (E2 signature). which-real stays REALISM_TASK.
- **State:** G1-C overall OPEN · C1–C8 NOT unlocked · SING-2 WAIT. Next: renderer realization correction (source+tube, production path) → re-run matched C3_new.

---

## 11. Rev 3 (2026-10-05) — EP-01..EP-15 arc · C3_new listen cascade · normative closed-loop certification (`b3ee688`…`103f2c1`)

Scope: everything since Rev 2. No frozen contract in §1–§10 changed meaning; §2 status lines below are superseded by §11.3.

### 11.1 Timeline (2026-10-04 → 2026-10-05, oldest first)

| Commit | Event | Result |
|:--|:--|:--|
| `b3ee688` | Extreme-precision arc EP-01..EP-15 executed (10-04) | all engineering gates PASS; **EP-15 FINAL NO-GO** — Identity `identity_metric` MISSING + Perception C3_new 0.5 < 0.8 |
| `d0d611d` | C3_new human listen run-1 | **0.5 FAIL** vs bar 0.8 (c3_re 3/5 · c3_120 2/5; e↔o-dominant errors; identity gates C1 6/6 + Gate B 50/50 unchanged) |
| `e6ab423` | Credibility audit SS12 + repairs R1–R10 | SS11 defect pattern found mutated; all 15 EP gates re-run and reproduce; C3_new now **computed** 0.7; FINAL NO-GO unchanged |
| `d53fe2b` + `402f0b9` | Production aspiration fix (F0-regime map β(120)=−4.4 / β(350)=−2.3) + C3_new_p1 re-listen | darkening closed (HF −17.6→−5.8 dB, no overshoot); **0.7 INSUFFICIENT** — natural 5/5 validated; @120 2/5 with convergent e-attraction; residual = F2 compression (realization), NOT aspiration-addressable |
| `715cef2` + `8e0c3d5` | C3_120 anchor diagnostic (real pitch-shifted anchors, pre-registered matrix) | **REGISTER_TASK_SIDE** — real @120 0.4 ≈ floor, e-attraction on real speech too; renderer indictment for @120 withdrawn; @120 sub-gate semantics → DR |
| `e9a661d` + `2e7b1cd` | 字辨 syllable-context identification diagnostic | CV context @120 renders **5/5** — the isolated-vowel floor is a **task property**, not a production failure; gate semantics move to syllable/字 level (DR) |
| `2a275b1` | Roadmap reorder + C1–C8 syllable suite + 19→44 F2 attribution + real-CV-syllable batch | low-F0 F2 realization work **DEMOTED** (option (a) → OPTIONAL, data-gated — own diagnostics killed its motivation); **C1–C8 syllable suite PASS**; attribution: compression NOT representational — 19-dof A2 refit fixes it (e-o ratio 0.983); 19→44 stays DEFERRED |
| `7a19b36` | real-syl-120 batch-1 listen (mixed-anchor context) | @120 collapses for BOTH groups (real 0/5, render 1/5 = chance); same renders scored 5/5 renders-only → 字辨 bounded as task-context dependent; n=5 directional |
| `81b22d4` | real-syl-120 batch-2 listen (n=20/register + @385 control) | **CHAIN_ISSUE_REGISTER_INDEPENDENT** — real @120 0.3 / @385 0.55; critical scope refinement: real cuts never pass the render chain → row-3 chain = stimulus/task pipeline; no REGISTER_RESIDUAL licensed |
| `d6faccc` | natural-register control listen (unshifted real cuts) | 0.75 **PARTIAL** — 5-AFC-on-sung-syllables instrument ceiling ≈ 0.75–0.8 for this listener; register gradient 0.75→0.55→0.30 real but task-floor-bound |
| `0b7f7b6` + `5db6e7d` | AX joint-unit task redesign + listen (54 trials, pre-registered bands) | **DIRECTIONAL_NO_VERDICT** — nat→385 1.0 vs nat→120 0.7 (gradient −0.3); valid instrument (catch 4/4, same-acceptance 1.0, different-rejection 0.65); **i@120 = sharpest damage signature** (2/2 i-cuts + a); render block different-rejection 0/5 (adjacent-vowel render pairs collapse to 'same') |
| `2592231` | TransitionModel v2 — geometry-derived formants (SS12 F-11 repair) | EP-09 endpoint gate now REAL (solver-derived, worst d_id 0.2908 ≤ 0.8); EP-11 composition stages real; EP-12 PASS/FROZEN; identity authority unchanged |
| `0e9ce1e` | d_id identity metric formally registered + REAL 5-vowel PRODUCTION_EVIDENCE bundle | **EP-15 Identity layer UNLOCKED** (d_id-v1-registered-2026-10-05; DR written before implementation); FINAL still NO-GO (Perception 0.7) |
| `103f2c1` | Normative closed-loop certification Stage 1+2 + Amendments 1–2 (10-05) | §11.2 |

### 11.2 Normative closed-loop certification (2026-10-05, `103f2c1`)

- **Blueprint:** third-party alignment review (`docs/reports/DSS_Development_Alignment_Review_Normative_Closed_Loop_2026-10-05.md`) — verdict HIGH ALIGNMENT; the one genuine gap self-quantified: EP-11's d_id ≤ 0.8 observation bar absorbs the 0.52× e-o F2 compression — the render-vs-normative compare existed as a **diagnostic, not a certification constraint**.
- **Stage 1 (offline, PCF-1 read-only):** `geometry_recertification/` re-derived a19 per vowel against the fixed `formants_meas` identity on the runtime KL waveguide, under pre-registered ratio-class criteria C1–C5 (d_id ≤ 0.10 · spacing ≤ 0.05 · e-o pair ratio ≥ 0.90 · area floor · determinism). `certified_realization_set.json`: 5/5 vowels × 3/3 candidates certified; selected members d_id 0.0017–0.0086 (vs registered baseline 0.1457–0.2908); **e-o separation ratio 0.9827 vs registered 0.524 — the named residual CLOSED at the solver level**; gate G1–G7/8-8 PASS incl. the PCF-1-unchanged invariant.
- **Stage 2 (adoption):** PCF-1 a19 values replaced by the selected members (sha `24ed41de6c78323a` → `28542a8b3fdf6eac`; `formants_meas`/identity fields UNTOUCHED; adoption provenance per component); full dependent cascade re-run PASS (identity_factory · EP-03/04/06/07/08/09/10/11/12/13/14 · C1–C8).
- **Amendment 1:** dual-carrier root cause — pre-adoption PCF-1 a44 was a rounded copy of the geo-lib render carrier; post-adoption divergence caused a cross-geometry C5 FAIL. Fixed: syllable-render nucleus a44 now sourced from the PCF-1 registry (geo-lib npz remains the measured archive).
- **Amendment 2 (FORMAL PRINCIPAL RULING, locked wording in DR + gate):** EP-15 Renderer same-family solver-LSD bar recalibrated **0.010 → 0.020 dB** (numerical cross-solver consistency only; /u/ 0.01125 PASS_AMENDED_NUMERICAL_TOLERANCE; a/i/e/o PASS_ORIGINAL 0.00741–0.00884); zero identity/acoustic/perceptual/physical-validity/collateral criteria altered; 0.010 bar + pre-adoption values archived; FULL EP-15 re-run executed, not a silent mark.
- **EP-15 FINAL (post-iteration, full re-run):** Identity **GO** · Geometry **GO** · H(f) Ref **GO** · Renderer **GO** (amended-tagged) · Composition **GO** (d_id worst 0.0086) · Perception **NO-GO** (C3_new 0.7 < 0.8) — **sole blocker → FINAL NO-GO preserved**.
- **Principal ruling:** renderer **FROZEN** — no further a19/a44/EP-15/bar changes on account of C3_new = 0.7; next work = **C3_new definition audit** (definition · 0.7 source · 0.8 basis · layer sensitivity · proxy-vs-discriminability · acoustic redundancy · calibration corpus).

### 11.3 Status deltas vs §2 (supersedes those lines)

| §2 line | Rev 3 state |
|:--|:--|
| C3_new articulation READY (listen OPEN) | **EXECUTED: 0.5 → 0.7 INSUFFICIENT** at the unmoved 0.8 bar; AX instrument valid, i@120 damage signature |
| C1–C8 articulation suite OPEN | **PASS at syllable level** (machine gates; pre-registered semantics DR) |
| G1-C identity @385 (C1) PASS | unchanged; strengthened by C1–C8 + d_id registration |
| RRC-1 β=−1 diagnostic | unchanged; production aspiration = F0-regime map (validated natural 5/5) |
| 19→44 DEFERRED | unchanged; attribution DR adds evidence AGAINST reopening (compression not representational) |
| e-o F2 compression (named residual) | **CLOSED offline** (0.524 → 0.9827); perceptual close pending C3_new re-listen |
| EP-15 | Identity NO-GO → **GO**; FINAL **NO-GO preserved**, Perception sole blocker |
| SING-2 WAIT · ABI NOT FROZEN | unchanged |

### 11.4 Alignment audit delta (this review, executed 2026-10-05)

Live re-verification at `103f2c1` (project env `soulxsinger`, PyTorch CPU):

| Check | Result |
|:--|:--|
| `verify_ep15_final_go.py` re-run | **reproduces**: FINAL NO-GO; 5 layers GO + Perception sole blocker; evidence date-only refresh committed |
| `verify_ep12_runtime_contract.py` re-run | **PASS 8/8**; frozen shas intact (core `19309962caf7c208`; PCF-1 adopted `28542a8b3fdf6eac`) |
| `verify_ep11_identity_conservation.py` re-run | **PASS**; post-adoption d_id 0.0017–0.0086 reproduces exactly |
| Architecture diagrams (`docs/design/diagrams/DSS_V4_2_Composition_Stack.svg`, `docs/design/diagrams/DSS_V4_2_Executable_Object_Render_Flow.svg`) | verified value/topology-free — remain accurate after the value-only geometry adoption |
| `DSS_EP15_Final_GO_NOGO_Report.md` | carried stale layer verdicts (Identity NO-GO, pre-Amendment-2 renderer) → **addendum added this round** |

**Hygiene note (registered):** EP-12's import classification resolves `torch` against the environment — running gates under a Python without torch flips EP-12-1 to FAIL. Gate re-runs must use the `soulxsinger` env. No doc claimed otherwise; recorded to prevent future false alarms.

**Verdict: PASS** — docs, code, evidence, and gates aligned at `103f2c1` (evidence-refresh commit `0c50690`).

**Post-review addendum (2026-10-05):** a third-party EP-15 assessment was received after this review and dispositioned the same day — all 8 claims rated **ALIGNED** against committed evidence, zero decision changes; it independently confirms the renderer-FROZEN ruling and is registered as the demand source for the C3_new definition audit (`docs/reviews/Third_Party_Review_EP15_Renderer_Closed_Loop_2026-10-05.md` + `docs/reports/DSS_EP15_ThirdParty_Review_Disposition_2026-10-05.md`; README decision log).

**Post-review addendum 2 (2026-10-05):** the demanded **C3_new definition audit executed** (`docs/reports/DSS_C3new_Definition_Audit_2026-10-05.md`) — the sole EP-15 blocker is **not actionable as instantiated**: bar 0.8 was carried-not-calibrated under the new semantic and the instrument ceiling (0.75, natural register) sits below it; re-listen must not run against C3_new-as-is; registered options = AX joint-unit re-anchor or calibration DR (principal ruling required). §11.6 item 1 is thereby refined: the next listen is gated on that ruling, not schedulable directly.

**Post-review addendum 3 (2026-10-06):** an external-literature review of the a19 error source was received and dispositioned (`docs/reviews/Third_Party_Review_External_Literature_Audit_2026-10-06.md` + `docs/reports/DSS_External_Literature_Review_Disposition_2026-10-06.md`) — verdict **ALREADY INCORPORATED**: the text matches the registered a19 root-cause report near-verbatim; its consequences are largely executed (IdentitySet frozen · 19→44 falsified in-house · inverse/forward provenance answered by construction · normative closed loop executed 0.9827); one standing item = external-knowledge audit (A–F tracking table) registered as candidate next work pending owner decision. Zero decision changes; frozen contracts untouched.

**Post-review addendum 4 (2026-10-06):** the standing item is **EXECUTED** — `docs/reports/DSS_External_Knowledge_Audit_2026-10-06.md`. The A–F tracking table is delivered per the reviewer's five-column template and extended per the owner's instruction to all knowledge domains of phoneme identity construction + correct-rendering reproduction (A–M). Every maturity-map row is re-anchored to citations verified by web search (incl. Mermelstein 1967 — direct inversion failed exactly on the /u/ symmetric-component class, the same vowel as the Layer-6 perceptual divergence; Rice & Öhman 1976 — bandwidths nearly orthogonal to that ambiguity). Master classification: (1) long-established externally — no re-derivation; (2) verified-in-house with configuration-specific numbers, now externally anchored; (3) genuinely new DSS questions = the EP-15 instrument-semantics ruling, the /u/ BW/Q/envelope decomposition, register-conditioned identity carriers, consonant event reproduction. Literature agrees with every committed DSS result; zero gate/bar/contract changes; EP-15 blocker unchanged (a ruling, not a research question).

**Post-review addendum 5 (2026-10-06):** the Rev 2 addendum (§VI of the same report, post-FE-AE-01) was ruled on by the principal the same day — ruling filed at `docs/rulings/Principal_Ruling_Rev2_Execution_Order_2026-10-06.md`, disposition `docs/reports/DSS_Rev2_Principal_Ruling_Disposition_2026-10-06.md`. **Ruling adopted in full, zero contradictions with committed evidence** (premises re-verified against shipped code at `430e43c`). Headline: an audit is not an authorization — external-specification gaps, actual code defects, and architectural contract conflicts are handled separately; the van coverage hole is real and first in priority, but the van→e mapping and PHN_DIM=58 expansion are NOT approved a priori (independent VAN-01 diagnosis with a per-token per-path mapping table comes first, then a ruling-gated option comparison); idx_map seam-consistency verification runs in parallel (regenerate from the frozen vocabulary, diff, consistency tests before any Stage-2 seam; the verified initials-first-vs-alphabetical discrepancy has caused no runtime scramble because the seam is REGISTERED_NOT_APPLIED); the renderer stays FROZEN with Rev 2 deviations classified confirmed-defect(Closed: FE-AE-01)/intentional-simplification/theoretical-only; the vowel chain shift is localized by machine per-dimension H decomposition (target AND foil sides) and an N≥5 panel in parallel before any single-variable Freeze Exception; the decision queue is VAN-01 + idx_map → coverage-scheme ruling → minimal fixes + FE-AE-01-template regression → localization & panel in parallel → unfreeze review. Binding scope limits this round: no PHN_DIM expansion, no renderer modification, no Layer-6 threshold adjustment. The queue is registered, not executed.

### 11.5 Git provenance (this round, oldest first)

`b3ee688` EP-01..EP-15 arc · `5ad34f4` post-commit gate re-runs (verdicts reproduce) · `e6ab423` SS12 audit + repairs · `a02c7a8` C3_new 0.5 corroboration · `fabf68e` C3_new stimulus-source fix · `d0d611d` C3_new 0.5 FAIL · `d53fe2b` production aspiration + _p1 package · `402f0b9` C3_new_p1 0.7 · `715cef2`/`8e0c3d5` anchor diagnostic REGISTER_TASK_SIDE · `e9a661d`/`2e7b1cd` 字辨 5/5 @120 · `a258b2d`/`4b904c4` audit-repair cascade · `2a275b1` roadmap reorder + C1-C8 PASS + attribution + real-CV batch · `dafca0b`/`81b22d4` batch-2 CHAIN_ISSUE · `48e4d60`/`d6faccc` natural control 0.75 · `0b7f7b6`/`5db6e7d` AX DIRECTIONAL_NO_VERDICT · `2592231` TransitionModel v2 · `0e9ce1e` d_id registered + real bundle · `103f2c1` normative closed-loop certification + Amendments 1-2.

### 11.6 Next (only) — supersedes §9

1. **C3_new definition audit** (principal-ruling next work) — then **C3_new re-listen >= 0.8** (human gate; the sole EP-15 blocker)
2. Optional: AX cell expansion (n >= 20) if more listener signal is wanted before the re-listen
3. SING-2 stays WAIT until EP-15 GO; ABI freeze last

**Forbidden now (unchanged):** bar change · render-to-real as PASS · beta-for-C3 · centroid lever · AcousticState/P1 reopen · 19-to-44 reopening without a new DR · rewriting CLOSED contracts · any EP-15 threshold change beyond the Amendment-2 numerical recalibration.
