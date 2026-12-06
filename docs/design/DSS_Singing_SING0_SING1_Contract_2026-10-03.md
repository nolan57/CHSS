# Singing Phase SING-0 / SING-1 — Contract + Minimal Executable

**Date:** 2026-10-03 · **Status:** **SING-0 FROZEN · SING-C1–C11 CLOSED**  
**Evidence:** `verify_singing_boundary_out.json`  
**Code:** `cpp/singing_memory_body.h` · `cpp/eng_singing_boundary_main.cpp`  
**Baseline:** DSS V4.2 architecture reference (`6ec8e01`) — not rewritten

---

## 1. Order (insisted)

```text
G1-C @120 (product perceptual)  ─┐
                                 ├─ parallel product
V4.2 architecture baseline      ─┘
         │
         ▼
SING-0 contract → SING-C → Singing Body v0 → SING-2 production
```

Singing is the **fifth layer** on the frozen stack — not a greenfield system.

---

## 2. SING-0 invariant (frozen)

```text
Singing → Realization
Singing ─X→ Acoustic
Singing ─X→ Identity
Singing ─X→ Geometry
```

Speech prosody vs musical trajectory:

```text
Sentence → prosody → F0(t) → Realization
Sentence → musical trajectory → note · F0(t) · duration · vibrato
             · dynamics · phrasing → Realization
```

---

## 3. SingingMemoryBody v0

```text
Header · Sentence refs · Note schedule · Pitch trajectory
Duration · Dynamics · Vibrato · Phrasing · Schedule · Scratch
```

**Not in SING-1:** production melody · full lyrics · legato engine ·
perceptual singing gate · ABI freeze.

---

## 4. SING-C1–C11

| Gate | Result |
|:--|:--|
| C1 2–4 words | PASS |
| C2 non-uniform note duration | PASS |
| C3 note ↔ syllable mapping | PASS |
| C4 F0(t) trajectory | PASS |
| C5 pitch transition | PASS |
| C6 vibrato | PASS |
| C7 dynamics → realization only | PASS |
| C8 Acoustic unchanged | PASS |
| C9 Identity unchanged | PASS |
| C10 relocate | PASS |
| C11 determinism | PASS |

---

## 5. Milestone view

```text
DSS V4.2
├── P0 / P1                    CLOSED
├── Phoneme…Sentence           CLOSED / PASS
├── G1-C @385                  PASS
├── G1-C @120                  OPEN (complete now — product)
└── Singing Phase
    ├── SING-0 contract        FROZEN
    ├── SING-C1–C11            CLOSED
    ├── Singing Body v0        EXPERIMENTAL PASS
    ├── SING-2 production      NEXT (after G1-C @120)
    └── Singing perceptual     later
```

---

## 6. SING-2 production (only after G1-C @120 + SING-1)

continuous melody · note boundaries · pitch glide · vibrato · onset/release ·
dynamics · phrasing · legato · consonant timing · vowel sustain ·
note-to-phoneme alignment · long-phrase stability · multi-syllable lyrics ·
perceptual evaluation.

Production gate: structural · identity · pitch · timing · realization ·
acoustic invariance · determinism · perceptual acceptance.
