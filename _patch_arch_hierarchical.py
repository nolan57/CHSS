# -*- coding: utf-8 -*-
"""Append hierarchical singing realization sections to V3/V4 architecture docs."""
from pathlib import Path

V3 = Path(r"D:/Docs/SS/docs/architecture/DSS_Architecture_v3.0.md")
V4 = Path(r"D:/Docs/SS/docs/design/DSS_Architecture_v4.0_Plan.md")

ADD3 = """
---

# 14. Hierarchical Singing Realization (v3.1 product architecture — 2026-10-03)

> **Status:** ADOPTED (validation-gated). Authority: `docs/reports/DSS_Hierarchical_Singing_Realization_Architecture_2026-10-03.md`.  
> Evolves v3.0 L1–L4 causal stack into a **layered, verifiable, rollback-friendly singing realization system**. Does not delete A12 / Zbio / L3 / L4.

## 14.1 Product definition

```
DSS =
  Physics-grounded Phoneme Components
  + Certified Realization
  + Hierarchical Linguistic Composition
  + Continuous Musical Trajectory
  + Continuous High-rate Rendering
```

Hard pipeline (text never generates audio directly):

```
text / lyrics / phonology
  → Phoneme Components          (identity atoms)
  → Musical Score               (note / F0 / duration / velocity)
  → Trajectory                  (coarticulation, F0(t), E, D, register)
  → Realization                 (shared renderer + regime/speaker adapters)
  → continuous 44.1 / 48 kHz waveform
```

## 14.2 Component vs ComponentState

```
PhonemeComponent = what the phoneme IS (canonical identity atom)
ComponentState   = S(t; F0, energy, register, context, speaker_Δ, …)
```

Same `/a/` at F0=120 / 385 / 600 is **one Component**, many states.  
Target is `R(C, S)` — **not** separate `R_120(C)`, `R_385(C)` models.

G1-C v2 evidence: Component VALID ≠ every F0 regime realization-certified (385 PASS, 120 FAIL).

## 14.3 Layer ownership (hard)

| Layer | Owns | Forbidden |
|:--|:--|:--|
| Language | phonology / inventory | acoustics |
| Component | phoneme identity + physical + articulation contracts | final waveform, style |
| Score | note pitch, timing, velocity, lyric binding | phoneme identity |
| Trajectory | F0(t), E, D, Δ articulation, vibrato, breath | identity rewrite |
| Realization | texture / regime / speaker adaptation | defining phoneme |
| Acceptance | hierarchical truth | repair |

**Vibrato, emotion, register style are Trajectory/Realization — never Component fields.**

## 14.4 Linguistic hierarchy

```
phoneme → syllable (onset/nucleus/coda/tone) → word → sentence
```

Chinese: `声母 + 韵母 + 声调` re-organized under singing pitch.  
**Never** `concat(render(phoneme_i))`. Always `trajectory.plan → render(continuous)`.

Coarticulation: `X_i(t) = C_i + Δ_i(t)` with `Δ_i(t) ⇏ identity change`.

## 14.5 Musical trajectory

```
Note_k = (F0_k, T_k, E_k, Φ_k)
Trajectory(t) = [F0, E, D, A, B, V, Q]
F0(t) = F_phrase + F_syllable + F_note + vibrato
```

Singing F0 production target **80–700 Hz** (120 in scope). Multi-regime realization `R(C, F0, regime)` via shared backbone + adapters.

## 14.6 Continuous rendering (hard constraint)

- Continuous oscillator / filter state across phoneme boundaries.  
- Production rate **44.1 or 48 kHz continuous**.  
- Internal multi-rate allowed (latent → mid-rate source → HF waveform).  
- 10 ms frame-concat is **forbidden** (G1-C v1 contamination lesson).

## 14.7 Hierarchical truth

```
Physical → Component → Phoneme Realization → Syllable → Word → Sentence → Singing
```

Failure does **not** climb: e.g. F0=120 realization FAIL ⇒ not Component `/a/` invalid.

## 14.8 Layered acceptance

`G_singing = G_phoneme ∧ G_syllable ∧ G_word ∧ G_sentence ∧ G_trajectory`  
(not a single MOS).

## 14.9 Execution tracks (staged)

| Track | Scope | Note |
|:--|:--|:--|
| A Realization Quality | F0 grid 100→700 | 120 priority diagnostic |
| B Linguistic Composition | phoneme→syllable→word→sentence | no singing yet |
| C Musical Trajectory | note→F0(t)→continuous singing | after A+B |

**Still LOCKED until staged unlock:** PCA-3+ mass expansion · PCF-6 production personalization · Continuous composition mainline.

## 14.10 Relation to v3.0

v3.0 L1–L4 + A12 + Zbio freeze remain. This section **adds** Component/Score/Trajectory hierarchy **above** the causal stack and renames the product goal as singing realization (not end-to-end lyric-to-waveform).
"""

ADD4 = """
---

# 12. Hierarchical Singing Realization alignment (v4.0-R3 — 2026-10-03)

Aligns v4.0 layer upgrades with the adopted product architecture  
(`docs/reports/DSS_Hierarchical_Singing_Realization_Architecture_2026-10-03.md`).

## 12.1 What v4.0 already provides

| v4.0 asset | Role in hierarchical architecture |
|:--|:--|
| L3 waveguide / Webster / FDTD | Physics-grounded Component realization |
| KAN inverse + A16-A/B | Identity/physical truth (proxy ladder) |
| A12 residual | Realization quality (not identity) |
| A17 seed contract | Deterministic continuous render |
| Flow-M6 / NSF | Learning skin / texture |
| G1≠G2 geometry | Component vs measured formants |

## 12.2 New contracts adopted into v4.0 scope

1. **`render(ComponentState)`** — F0/register/context enter **state**, not new Components.  
2. **Continuous 44.1/48 kHz** as production render requirement (no frame concat).  
3. **Syllable / word / sentence composition layers** above phoneme components.  
4. **Musical score** binds to Trajectory (note ↔ phoneme allocation).  
5. **Regime adapters** for F0 bands inside 80–700 Hz (not per-phoneme nets).  
6. **Hierarchical gates** G-Phoneme … G-Singing (replaces single-MOS production).

## 12.3 Training order (replaces “one big model”)

```
P0 Component inventory
P1 Isolated phoneme realization (regime-certified)
P2 Syllable (onset–nucleus–coda transitions)
P3 Word (no wav concat)
P4 Sentence prosody
P5 Singing notes (MIDI + phoneme allocation)
P6 Continuous singing
```

## 12.4 F0 coverage (unchanged)

Production **80–700 Hz**; phase-1 grid 100/120/160/200/250/300/385/500/600/700;  
120 in scope; 385 = one certified regime only.

## 12.5 Locks retained

A12 α≤0.3 · frozen Zbio · D6/D7 · PCF-6 personalization order · D3-R2 HOLD until renderer-independent identity certification plan.

## 12.6 Three tracks

**A** Realization Quality (F0 grid) · **B** Linguistic Composition · **C** Musical Trajectory — meet at G-Singing.
"""


def insert_before(text: str, marker: str, block: str) -> str:
    if marker not in text:
        raise SystemExit(f"marker not found: {marker[:60]}")
    if "Hierarchical Singing Realization" in text and "14.1 Product definition" in text:
        return text  # already
    return text.replace(marker, block + "\n" + marker, 1)


def main():
    t3 = V3.read_text(encoding="utf-8")
    if "Hierarchical Singing Realization (v3.1" not in t3:
        t3 = insert_before(
            t3,
            "*This document represents the consolidated, final architecture of the DSS v3.0",
            ADD3,
        )
        Path(V3).write_text(t3, encoding="utf-8")
        print("V3 ok", len(t3))
    else:
        print("V3 skip")

    t4 = V4.read_text(encoding="utf-8")
    if "Hierarchical Singing Realization alignment" not in t4:
        t4 = insert_before(
            t4,
            "*This document is a planning artifact.",
            ADD4,
        )
        Path(V4).write_text(t4, encoding="utf-8")
        print("V4 ok", len(t4))
    else:
        print("V4 skip")


if __name__ == "__main__":
    main()
