# Review — C3_new listen · production dark fix · @120 word/syllable (2026-10-04)

**Type:** progress/results/decision-point confirmation (read-only synthesis)  
**Authority:** execution checklist 2026-10-04 rows · `DSS_Renderer_Production_Aspiration_DR_2026-10-04.md` · score JSONs

---

## 1. Progress confirmed (three product items)

| Item | Status | Evidence |
|:--|:--|:--|
| **C3_new human listen** | **DONE** (2 runs) | `rq_g1c_c3new_score_out.json` · `rq_g1c_c3new_score_p1_out.json` |
| **Production dark/low-level fix** | **IMPLEMENTED** (machine-validated) | DR `DSS_Renderer_Production_Aspiration_DR_2026-10-04.md` · `rq_g1c_c3new_prod_rerender_out.json` · `kl_renderer.py` regime map |
| **@120 in-context discrimination** | **DONE (diagnostic)** | `g1c_c3syl_score_out.json` · `g1c_c3_120_anchor_score_out.json` |

---

## 2. Results

### 2.1 C3_new (articulation, bar 0.8 **unmoved**)

| Run | Overall | natural | @120 | Verdict |
|:--|:--|:--|:--|:--|
| **1** (pre-fix) | **5/10 = 0.5** | 3/5 = 0.6 | 2/5 = 0.4 | **FAIL** |
| **_p1** (production aspiration) | **7/10 = 0.7** | **5/5 = 1.0** | 2/5 = 0.4 | **INSUFFICIENT** (DR §5 0.5–0.8) |

- Natural register: **fix validated** (0.6 → **1.0**).  
- @120: **unchanged 0.4**; _p1 misses all answered **“e”** (i/u/o→e).  
- Error class run1: e↔o axis dominant.  
- C1 6/6 + Gate B **stand**; which-real remains **REALISM_TASK**.

### 2.2 Production darkening fix (DR adopted)

| | |
|:--|:--|
| Defect | too dark (RQD HF −17.6/−11.8 dB; centroid −495/−213 Hz) |
| Locus | source spectrum + tube transfer (R0→R1); radiation flat |
| Lever | aspiration only (RRC v0) |
| Level | **F0-regime map** β(120)=−4.4 / β(350)=−2.3 (flat −1.0 **overshot** @120 +25.9 dB → rejected) |
| Machine | c3_re HF −17.6→−5.8, L1 26.9→8.7 · c3_120 HF −11.8→−2.3 · identity sha **all-match** |
| Residual | centroid ~−292 · **e–o F2 compression NOT recovered** (0.44) |
| Perceptual | C3_new_p1 **0.7 INSUFFICIENT** → keep default; redesign to principal |

### 2.3 @120 discrimination (word/syllable context)

**A. Isolated-vowel anchor (option C)** — `g1c_c3_120_anchor_score_out.json`

| Group | Score | |
|:--|:--|:--|
| **Real** speech @120 | **2/5 = 0.4** | near chance |
| **Render** @120 | 3/5 = 0.6 | ≥ real |
| Reading | **REGISTER_TASK_SIDE** | 120 Hz vowel ID is hard **even on real speech** |
| Bias check | correct letters a,i | no button bias |
| Consequence | **@120 renderer indictment WITHDRAWN** | sub-gate semantics need DR (not more renderer tuning) |

**B. Syllable / word-level context (“字辨”)** — `g1c_c3syl_score_out.json` (b+V CV, 10 trials)

| Family | Score | Notes |
|:--|:--|:--|
| **syl @120** | **5/5 = 1.0** | a/i/u/e/o **all correct** |
| **syl @385** | **4/5 = 0.8** | only be_385 → “a” |
| Reading | **CHAIN_ISSUE_REGISTER_INDEPENDENT** | 385 not ceiling — diagnose syllable path first |
| Hypothesis (joint articulation restores ID) | **strongly supported @120** | isolated 0.4 → syl 1.0 |

v1 caveat: renders only, no real-syllable anchors; single listener.

---

## 3. Interpretation (frozen rules)

1. **Identity / architecture not implicated** — C1 6/6 stands through all listens.  
2. **Aspiration fixed darkness in the natural register** (C3_new natural 1.0).  
3. **@120 isolated-vowel ID is a register/task floor** (real 0.4) — not a pure renderer defect.  
4. **In-context (CV syllable) restores @120 ID to 1.0** — production-relevant standard is **word/syllable-level intelligibility** (matches hierarchical SYL/WORD design).  
5. **e–o F2 compression** remains a registered realization residual (not aspiration-fixable).  
6. Bar **0.8 unmoved**; no historical re-grades; bans intact.

---

## 4. Decision points (current)

| ID | Decision | State |
|:--|:--|:--|
| D-asp | Production aspiration regime map | **KEEP** (INSUFFICIENT 0.7; not REVERT; not CONFIRMED) |
| D-120-sem | @120 **isolated-vowel** sub-gate semantics | **OPEN → DR** (REGISTER_TASK_SIDE; real floor 0.4) |
| D-syl | Move @120 acceptance to **syllable/word** level? | **OPEN** — syl@120 1.0 supports; need syl@385 fix + real anchors |
| D-chain385 | Syllable path @385 4/5 | **OPEN** — diagnose before treating 120 column as final |
| D-redesign | Low-F0 formant / multi-cue / panel | **to principal** (parked per “先 C”) |
| C1–C8 | Articulation suite unlock | **NOT unlocked** (needs ≥0.8 production C3) |
| SING-2 | | **WAIT** |
| ABI | | **NOT FROZEN** |

---

## 5. Recommended next (no bar change)

1. Diagnose **syllable render @385** miss (be_385→a).  
2. **DR: @120 gate semantics** — isolated vs in-context (syl/word) after anchor result.  
3. Optional: real-syllable anchors + listener panel for statistical power.  
4. Keep production β regime map; do **not** retune β against C3.

**State:** P0/P1/Architecture **CLOSED** · G1-C **OPEN** · C3_new **0.5 / 0.7 &lt; 0.8** · SING-2 **WAIT**.
