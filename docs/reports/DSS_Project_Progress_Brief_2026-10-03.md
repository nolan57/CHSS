# DSS / AI Singing (SS) — Project Progress Brief

**Date:** 2026-10-03 · **Scope:** full development arc → current frozen state  
**Authority order:** executable evidence → README decision log → consolidating reports → checklists/indices

> **CORRIGENDUM (2026-10-04, lifecycle Rev 2):** this brief is a snapshot taken **before** the matched-stimulus rebuild, the RRC-1 β regression, and the C3 semantics revision. Superseded rows: §3 "C3 matched score (production_ready_385 true)" and §5 "@385 production_ready true; @120 C3 matched not yet run". Final state: rebuilt c3_re **0.4 FAIL** / c3_120 **0.8** (pre-β) → post-β rrc1_nat **0.6** / rrc1_120 **0.0** (Case B: spectral ≠ perceptual); all which-real scores are **REALISM_TASK** data (bar 0.8 unmoved); production gate = **C3_new articulation ≥0.8** (human listen OPEN); D-RTF **CLOSED_ALL_MET** (B1–B6 incl. B5 GPU 0.0422 ≤ 0.05). Current authority: `DSS_Project_Lifecycle_and_Alignment_Review_2026-10-03.md` §10 (Rev 2) + README decision log (git `417729a`).

---

## 1. Product architecture (frozen)

```text
text → phonology → Components → Score → Trajectory → Shared Renderer → 44.1/48 kHz
DSS = physical phoneme components
    + certified realization
    + hierarchical linguistic composition
    + continuous musical trajectory
    + continuous high-rate rendering
```

**Dual-domain identity (P0, architecture closed):**

```text
PhonemePrimitive / PhonemeComponent
        │
        ├─ Domain A: AcousticState (H(f) → F1/F2/F3)  — F0-free identity
        └─ Domain B: Realization (F0 + LF → harmonics) — 80–700 Hz
                │
                ▼
         PhonemeTrajectory → KLRenderer → AudioBuffer
```

**Norm:** *F0 SHALL NOT determine the representational resolution of phoneme identity.*

**Runtime object model (C++ later):** Component → Instance → State → Trajectory → Renderer → AudioBuffer. No phoneme→WAV; no wav concat.

---

## 2. Development process (compressed)

| Phase | What happened | Outcome |
|:--|:--|:--|
| Route-B / Stage-2 | phoneme→tract geometry→L3; real-geometry corpus; DEF-01 diagnosis | geometry path accepted; KL formant limits localized |
| D3 / PCF | representation ≠ renderer ≠ observable; peak vs centroid; NSF boundary | D3-R2 HOLD; acceptance principle frozen |
| PCA-0/1/2 | Component contract + certificates | **CLOSED** 18/18 + 30/30 |
| PCA-3 | executable phoneme (trajectory, not WAV) | **8/8** |
| PCA-R | language-agnostic Runtime objects | **12/12**; C++ deferred |
| Hierarchical singing | Track A/B/C + G-Phoneme…G-Singing | **ADOPTED** |
| RQ / G1-C | continuous 44.1 kHz (pulse bug fixed) | **385 PASS / 120 FAIL** |
| Track-A F1@120 | multi-layer instruments | double harmonic-lock + geometry residual |
| P0 dual-domain | AcousticState + Gate A/B | **ARCHITECTURE CLOSED** |
| P1 primitives | L1 phonology + PolyU L2 anchors | **P1-0 26/26** |
| P1 geometry | 5-D retarget + /u/ + VOI | **CLOSED · 19→44 DEFERRED** |

---

## 3. Current progress (authoritative status)

```text
P0 Dual-Domain Identity          ARCHITECTURE CLOSED
  AcousticState F0-invariance    ΔF1/F2/F3/BW/env = 0
  old vs new causal A/B          old 1/5 · new 5/5 (80/120/300/500/700)

Engineering F0 80–700            RTF+F0(t) EVIDENCE COMPLETE
  static F0 track                25/25 ≤50 ¢ · 0 octave errors
  realization stability          0 NaN · 0 clip
  RTF(F0) grid                   10/10 PASS (Python mean 8.54; C++ product bar below)
  F0(t) glide                    3/3 PASS · 0 octave jumps (lf_flow_f0t)
  C++ product RTF (D-RTF)        CLOSED_ALL_MET (B1–B5 all PASS; B5 GPU 0.042)

P1 Geometry                      CLOSED
  5-D retarget (official)        mean e1 4.1 · e2 6.1 · mid spread 132 Hz
  P1-4 NSE                       CLOSED 35/35
  P1-5 5-vowel                   CLOSED (o = watch item e1 15.7 / e2 23.3)
  Phase-2 regression             PASS (PCA-R · KL · FD↔WG · validity)
  P1-6 VOI 19→44                 CLOSED → RETAIN_5D_DEFER_19to44

Perceptual G1-C                  C3_new EXECUTED — FAIL 0.5
  C3_new (articulation)          5/10 = 0.5 vs bar 0.8 · nat 0.6 · @120 0.4
  errors                         e↔o ×3 · i→o · u→e  (a/i stable)
  C1 / Gate B                    unchanged (identity architecture OK)
  which-real                     REALISM_TASK (not re-graded)
  verdict                        renderer implementation quality (RQD cascade)
  state                          Arch CLOSED · G1-C OPEN · SING-2 WAIT · RRC-1 diag only
```

### Evidence headlines

| Claim | Evidence |
|:--|:--|
| AcousticState independent of F0 | `verify_f0_evidence_pack_out.json` (Δ=0) |
| Dual-domain fixes 120 identity hole | A/B: old soft-F1 FAILs 120/300/500/700; new PASS |
| C++ product RTF bars met | `verify_cpp_rtf_product_out.json` (B1 0.668 / B2 0.003 / B3 0.055 / B4 39 µs / B5 GPU 0.042) |
| F0(t) glide continuous | `verify_eng_f0_out.json` (3/3, 0 octave jumps) |
| G1-C package ready for humans | `verify_g1c_ready_out.json` (15/15 READY) |
| G1-C C3 matched score | `rq_g1c_taskb_c3_score_out.json` (4/5 · production_ready_385 true) |
| G1-C answers_2 + validity overlay | `rq_g1c_v2_answers2_out.json` (C1 6/6 · unmatched C3 INVALID_CONFOUNDED) |
| G1-C confound measurement | `g1c_match_confounds_out.json` (10/10 dur · 7/10 F0 · 10/10 rms) |
| G1-C C1/C2/C3 + Task B design | `docs/design/DSS_G1C_Restructure_C1C2C3_TaskB_2026-10-03.md` |
| 5-vowel geometry family | `verify_p1_1_merge_u_out.json` |
| 19→44 not justified now | `rq_p1_6_voi_challenger_out.json` (warm e2 −0.58 Hz; cold e1 55.8) |
| Primitives without large corpus | `verify_p1_0_primitive_out.json` 26/26 |
| L2 calibration | PolyU 40 initials + 18 vowel tokens → onset/nucleus anchors |

---

## 4. Ongoing topics

1. **C++ product RTF (D-RTF)** — **CLOSED_ALL_MET** (B1 full-chain 0.668 / B2 L3 0.003 / B3 16-voice 0.055 / B4 p95 39 µs / **B5 GPU L2 0.042 ≤ 0.05**). GPU path = ONNX Runtime CUDA EP on the same `ai_enc`/`ai_vel` graphs (8-step Euler, AutoDL RTX 3080 Ti). CPU C++ remains 0.552 (kernel-bound) as the non-GPU reference.
2. **G1-C C3 rebuilt score (pyin-matched).** **c3_re** (both at real true F0 234–412 Hz): **2/5 (0.4) FAIL** — a/i/u wrong. **c3_120** (both @120 Hz): **4/5 (0.8) PASS** — only /u/ wrong. → **production_ready_120 true** · **production_ready_385 false**. Old c3/ 4/5 remains INVALID (octave). Evidence `rq_g1c_c3_rebuilt_score_out.json`. Note: c3_re is natural-register match, not a literal 385 Hz stimulus.
3. **/o/ watch item** — residual e1 15.7 / e2 23.3; do **not** reopen geometry for 23 Hz.

---

## 5. Open issues

| Issue | Severity | Notes |
|:--|:--|:--|
| C++ RTF D-RTF | Engineering | **CLOSED_ALL_MET** (B1–B5; B5 GPU 0.042) |
| F0(t) glide | Engineering | **PASS** (phase-continuous `lf_flow_f0t`; 0 octave jumps) |
| G1-C @120 production | Product | @385 production_ready true; @120 C3 matched not yet run |
| oe/yu PENDING_GEOMETRY | Primitive | L1+L2 done; no a44 for KL exec |
| Initials CV = segmented WG | Engineering | not full continuous coarticulation (L3) |
| D3-R2 HOLD | Architecture | renderer-independent identity contract (now partially addressed by AcousticState) |

---

## 6. Conclusions (what we can say)

1. **Identity does not belong on harmonic peaks.** P0 dual-domain is a causal fix (A/B), not a test rewrite.  
2. **120 Hz is not a renderer bug and not a final physics limit** — it exposed identity/F0 coupling. With identity on H(f), 120 is a realization regime.  
3. **Executable phonemes do not need a large aligned corpus** at L1/L2; PolyU tokens are calibration evidence.  
4. **5-D geometry retarget is sufficient** for the P1 objective under frozen `formants_meas`.  
5. **19→44 is DEFERRED, not FAILED** — no material VOI under current targets/constraints.

---

## 7. Rationale (why these choices)

| Choice | Rationale |
|:--|:--|
| formants_meas frozen | avoid moving goalposts; geometry error ≠ target rewrite |
| AcousticState no F0 | prevent C++ Runtime from reintroducing coupling |
| 5-D not 19→44 | DOF 19 gave −0.58 Hz e2 and cold instability; complexity not paid for |
| /o/ watch, no re-loop | family contract already met; avoid DOF creep for one residual |
| Wave dumps out of git | size policy; regenerate via scripts |
| P1 retarget ≠ 19→44 GO | governance rule (formal) |

---

## 8. Decision points (current / next)

| ID | Decision | State |
|:--|:--|:--|
| D-P1 | Official P1 geometry = 5-D family | **DECIDED** |
| D-1944 | 19→44 inversion | **DEFERRED** (reopen only via VOI-19→44 + material bar) |
| D-RTF | RTF acceptance bars for C++ | **CLOSED_ALL_MET** (B1 0.668 / B2 0.003 / B3 0.055 / B4 39 µs / B5 GPU 0.042) |
| D-F0T | F0(t) glide in KLRenderer | **PASS** (`lf_flow_f0t`; 3/3 glides, 0 octave jumps) |
| D-G1C | production perceptual bar | **split** — @120 **PASS** (0.8) · c3_re/natural-register **FAIL** (0.4) · C1 PASS |
| D-oeu | a44 for oe/yu | **OPEN** (low priority) |

---

## 9. Hard locks (do not break)

- `PHN_DIM=58` Stage-2 seam; geometry 19→44 contract unless new DR  
- KAN ensemble `arith_u`  
- frozen Zbio sha16 `7fbbc64d3ae38b54`  
- A12 α ∈ [0, 0.3]  
- **P1 retarget CLOSED ≠ 19→44 approved**  
- **5-vowel GREEN ≠ 19→44 authorized**  
- Python must follow the C++ Runtime object model (PCA-R)  
- Evidence chain: every accepted gate writes committed `*_out.json`

---

## 10. Provenance (repo vs external docs)

| Class | Where | What |
|:--|:--|:--|
| **Repository-tracked evidence** | `DSS_project/*_out.json` + `verify_*`/`rq_*` gates | executable proof (git `7f8ac67`+) |
| **External authoritative docs** | `D:\Docs\SS\docs/design/` · `docs/reports/` | freezes, contracts, governance |
| **Listening media** | gitignored (`audition*`, `*.wav`, PolyU mp3s) | regeneratable via scripts |

**Rule:** a Git commit is not by itself the contract. Runtime / PCA-R / G1-C freezes
must cite **commit SHA + external freeze doc path**.  
**Current freeze doc:** `docs/design/DSS_V4.2_Identity_Geometry_Foundation_Freeze_2026-10-03.md`  
**Contract code:** `DSS_project/runtime_contract.py` (PhonemeObject I1–I6).

---

## 11. Artifact map (this round)

| Path | Role |
|:--|:--|
| `acoustic_state.py` | Domain A identity |
| `kl_renderer.py` + `tract/waveguide.py` forward_varying | Domain B continuous render |
| `phoneme_primitive.py` + `verify_p1_0_primitive_gate.py` | P1-0 primitives |
| `verify_f0_coverage*.py` / `verify_f0_evidence_pack.py` | P0 gates |
| `verify_eng_f0.py` | RTF(F0) grid + F0(t) glide |
| `verify_cpp_rtf_product.py` | D-RTF product C++ RTF bars |
| `verify_g1c_ready.py` + `rq_gt_pair/g1c_v2.html` | G1-C human listen package |
| `rq_p1_1_*` / `verify_p1_*` | P1 retarget + closure |
| `rq_p1_6_voi_challenger.py` | 19→44 VOI |
| `polyu_*` + `data_pipeline/polyu_*` | L2 calibration |
| `render_audition_runtime.py` + `audition_runtime/` | Runtime-path audition |
| `docs/design/DSS_P1_Geometry_DR_Closure_2026-10-03.md` | P1 close authority |
| `docs/design/DSS_F0_Coverage_Dual_Domain_Identity_2026-10-03.md` | P0 status tree |
