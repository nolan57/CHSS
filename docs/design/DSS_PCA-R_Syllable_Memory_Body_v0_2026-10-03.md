# PCA-R — Syllable Memory Body v0 (Experimental Composition)

**Date:** 2026-10-03 · **Status:** **EXPERIMENTAL PASS**  
**Question answered:** can independent phoneme bodies compose into an executable
trajectory **without mutating** Identity/Acoustic invariants? → **YES**  
**Evidence:** `verify_syllable_body_v0_out.json`  
**Code:** `cpp/syllable_memory_body.h` · `cpp/eng_syllable_body_main.cpp`

---

## 1. Layering (identity does not move up)

```text
SyllableMemoryBody
  ├── Header
  ├── Phoneme refs / offsets   → external arena (independent bodies)
  ├── Timing / duration
  ├── Transition trajectory
  └── Runtime schedule

PhonemeMemoryBody (lower layer)
  Identity · Geometry · Acoustic · Source · Realization
```

Syllable stores **timing / trajectory / relationships / scheduling** only.
No F1 / geometry duplication on the syllable layer (`Rep ≠ Renderer ≠ Observable`
holds through composition).

**Not in v0:** word semantics · sentence prosody · singing control · corpus · ABI.

---

## 2. Composition model

```text
Phoneme A ─┐
           ├── Composition → Syllable Runtime
Phoneme B ─┘
```

**Not** “phoneme mutated into half a syllable.” Arena indices + schedule select
which independent body is active; identity hashes stay on the phoneme bodies.

---

## 3. Gates

| Gate | Result |
|:--|:--|
| SYL S0 layout | **PASS** |
| compose refs independent | **PASS** |
| SYL S2 execute | **PASS** |
| **/a/ identity+acoustic not mutated** | **PASS** |
| **/i/ identity+acoustic not mutated** | **PASS** |
| layers separate (no identity dup) | **PASS** |
| SYL S6 relocate + compose | **PASS** |
| churn 16× | **PASS** |

---

## 4. Parallel product closure (do not drop)

| Thread | Status |
|:--|:--|
| C++ production RTF | **OPEN** |
| G1-C human listening | **OPEN** |

Architecture experiment (Syllable) and product closure run **in parallel**.

---

## 5. Next (ordered)

1. Word Memory Body — only after syllable composition stays valid  
2. ABI freeze **last** (semantic freeze → memory experiments → ABI)  
3. Keep C++ RTF + G1-C as product gates
