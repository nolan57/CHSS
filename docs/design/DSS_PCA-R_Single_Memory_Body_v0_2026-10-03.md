# PCA-R — Single Memory Body v0 (Experimental Integration)

**Date:** 2026-10-03 · **Status:** **EXPERIMENTAL PASS (S0–S6)**  
**Not frozen:** final ABI · allocator · serialization · cache layout · ownership ABI  
**Evidence:** `DSS_project/verify_memory_body_v0_out.json`  
**Code:** `cpp/phoneme_memory_body.h` · `cpp/eng_memory_body_main.cpp`

---

## 1. Goal (narrow)

Prove a phoneme can exist as **one addressable, verifiable, relocatable
memory body** and execute Identity → Geometry → Acoustic → Source → Realization.

**Not** the goal: freeze production C++ ABI / singing runtime in one shot.

---

## 2. Body layout (single allocation)

```text
PhonemeMemoryBody  (one 64-byte-aligned allocation)
├── Header          magic · version · byte_size · offsets · id hash
├── IdentityPOD     id · IPA · class · sha16
├── GeometryPOD     a44[44] · a19[19] · sha16
├── AcousticPOD     F1/F2/F3 · BW · Q     ← NO F0 (I1)
├── SourcePOD       LF · voicing
├── RealizationPOD  F0 · phase · F0(t) · sample_pos   ← F0 allowed (I2)
└── ScratchPOD      WG state · transient (rebind on relocate)
```

**Audio output** = external `AudioSpan` (not owned by body v1) so future
syllable/word/sentence aggregation is not prematurely locked.

**Persistent body uses offsets only** — no interior pointers. Scratch
transient pointers are cleared on relocate (`RebindTransients`).

---

## 3. Semantic isolation (must hold after packing)

```text
Identity / Acoustic     F0-independent
        │
        ▼
Realization             F0(t) · phase · sample_pos
```

Single-memory-body **must not** collapse Acoustic into F0-bearing identity.

---

## 4. Gates

| Gate | Result |
|:--|:--|
| **S0** layout (magic/version/size/offsets/no interior ptr) | **PASS** |
| **S1** contract identity + Acoustic stable across F0 120→700 | **PASS** |
| **S2** execute finite + RMS reproducible | **PASS** |
| **S3** F0(t) glide 80→700 phase-continuous | **PASS** |
| **S4** isolation (/a/↔/i/ no acoustic contamination) + 32× churn | **PASS** |
| **S5** performance (experimental body) | **PASS** RTF ≈ **0.0006** |
| **S6** relocation memcpy → bit-identical output | **PASS** |

Note: S5 is the **experimental body** cost (not production KL). Python KL
reference RTF remains ~8.5; production C++ RTF is a separate gate.

---

## 5. Relocatability

`CloneRelocated()` = memcpy + clear transient. Execute(A) == Execute(B)
bit-identical → body is a true runtime **blob**, not tied to absolute addresses.

---

## 6. After this experiment

1. **Syllable Memory Body** (next composition layer) — only if phoneme body stays valid.  
2. Do **not** freeze ABI yet.  
3. Production C++ RTF / G1-C remain the product closure threads.

**Precondition chain now satisfied for this experiment:**
P0 CLOSED · P1 5-D CLOSED · C++ PhonemeObject PASS · I1–I6 PASS ·
Python/C++ contract 1:1 · F0(t) glide PASS · G1-C READY.
