# DSS V4.2 — Singing Integration Freeze + SING-2 Split

**Milestone:** git `6ca9393` · Singing **integrated into frozen stack**; production **not** started  
**Baseline:** architecture reference `6ec8e01` (not rewritten)

---

## 1. Frozen status

| Layer / item | Status |
|:--|:--|
| P0 Identity | **CLOSED** |
| P1 5-D Geometry | **CLOSED** |
| Phoneme Runtime | **PASS** |
| Syllable | **CLOSED** |
| Word | **CLOSED** |
| Sentence | **CLOSED** |
| **SING-0 invariant** | **FROZEN** |
| **SING-C1–C11** | **CLOSED** |
| Singing Body v0 | **EXPERIMENTAL PASS** |
| G1-C @385 | **production-ready** |
| **G1-C @120** | **OPEN / product gate** |
| **SING-2** | **BLOCKED until @120 closes** |
| ABI | **NOT FROZEN** |

`BLOCKED` = product-threshold order, not a Singing architecture defect.

---

## 2. Two frozen boundaries (do not break)

```text
SING-0   Singing ─X→ Acoustic / Identity / Geometry
SENT-C   Sentence prosody ─X→ phoneme Acoustic / Identity
```

**Forbidden design pattern:**

```text
note → "sound more like singing" → modify F1/F2/F3 → Acoustic   ✗
```

Correct path:

```text
phoneme Acoustic · singing Realization · source/F0(t) → renderer → waveform
```

If sung vowels ever need formant tuning, model it as an **explicit
realization / voice-production mechanism** — never let Singing overwrite
phoneme identity.

---

## 3. SING-2 split (not monolithic)

```text
G1-C matched @120          ← ONLY product blocker now
        ↓
SING-2A  melody / runtime
        ↓
SING-2B  lyrics alignment + legato
        ↓
SING-2C  singing perceptual gate
        ↓
SING-2D  productionization
        ↓
ABI freeze
```

### SING-2A (first production investment)

Prove musical trajectory stably propagates into Realization under:

- long duration
- multiple notes
- cross-phoneme transitions

**without** altering phoneme Acoustic identity.

Only then invest in lyrics alignment, legato, perceptual quality.

---

## 4. Product priority

> **G1-C matched @120** is the true product blocker.

Once it meets the threshold: switch from architecture validation to
**SING-2A production engineering**.

---

## 5. Stack (unchanged contracts)

```text
P0/P1 → phoneme → syllable → word → sentence → singing
      → Realization → Renderer
```
