# DSS Constraint Provenance Audit (M4 pre-work)

**Document ID:** DSS-CONSTRAINT-PROVENANCE-AUDIT-001
**Date:** 2026-10-26
**Mandate:** ruling CR-2026-10-26-003 §"研究审计提醒" — "A7 冲突的根因不是工程实现问题，而是预注册约束的来源审计缺失… 列出所有预注册门和不变量的数值来源，标注每个数值是感知实证、工程经验、还是从其他系统移植；对缺乏感知依据的数值，标注'待感知验收确认'。"
**Status:** ACTIVE — living document (update when a gate is added or a number is re-sourced)

---

## 0. Why this exists

A7 (CR-2026-10-26-002 finding) was a collision between two pre-registered constraints whose
original justifications were never recorded together. This audit closes that class of failure:
every gate constant now carries a provenance class. **Categories:**

| class | meaning |
|:--|:--|
| **PERCEPTUAL** | backed by a listening experiment with data in this repo |
| **LITERATURE-PHYSICAL** | from acoustics/phonetics literature (physical or perceptual claim) |
| **ENGINEERING-MEASURED** | calibrated from measurements of THIS system |
| **ENGINEERING-CHOSEN** | chosen by engineering judgement, no measurement or literature behind the value |
| **PORTED** | taken from another system's convention |
| **UNVERIFIED-PRIOR** | no documented basis at all — **flagged for perceptual acceptance** |

---

## 1. The audit table

### 1.1 Source / event layer

| Constant | Value | Provenance class | Source / note |
|:--|:--|:--|:--|
| `GLOTTAL_FLOW_GAIN` | 5e-4 m³/s | **LITERATURE-PHYSICAL** | relaxed-singer peak flow 0.4–0.6 L/s (source_interface.py header) |
| `A_GLOTTIS` | 5e-6 m² | **LITERATURE-PHYSICAL** | anatomical glottal area |
| `EVENT_GAIN` | 3e-4 m³/s | **PORTED + PARTIALLY VALIDATED** | annotated "P3-H1 validated", but P3-H1/H2's validated scope is **only `s` and `t`** (`DSS_Consonant_Modeling_Experiment_Plan_2026-10-10.md` GAP-P table: 9 initials listed as "event layer wired, phone outside P3-H1/H2 validated scope"). **For the other 17 primitives the value is unvalidated** |
| `STOP_FLOOR` (A16-B) | 0.3e-4 m² | **ENGINEERING-CHOSEN** | registry convention "stop floor 0.3 (A16-B)"; A16-B's own clause is about *physiological grounding of recovered geometry*, not the 0.3 value — **no measurement binds this number** → flagged |
| fricative `slit_cm2` | 0.5 cm² | **ENGINEERING-CHOSEN** | dA9 registry v0 convention; above the stop floor by construction |
| approximant constriction | 0.8 cm² | **UNVERIFIED-PRIOR** | my M2 registration, explicitly marked "registered prior, uncalibrated" |
| `ONSET_SOURCE_GAIN` | 0.005 | **ENGINEERING-CHOSEN** | closure-silencing depth; the DR's "acoustically inert" proof concerns `PhonemeState.energy`, **not this constant** → its value has no recorded basis |
| `SOURCE_RAMP_MS` | 48 | **ENGINEERING-MEASURED** | set to hold the 36 dB frame-step below the continuity bound (FE-AE-01 DR) |

### 1.2 Continuity / envelope gates (FE-AE-01)

| Constant | Value | Provenance class | Source / note |
|:--|:--|:--|:--|
| `RC_MAX_JUMP_DB` | 8.0 dB (in-window) | **ENGINEERING-MEASURED** | recalibrated from the instrument's own 7.9 dB baseline (the raw 6 dB/5 ms form was miscalibrated against F0 ripple) — recalibration recorded in the module header |
| `RC_OUTSIDE_DB` | 3.0 dB | **ENGINEERING-MEASURED** | baseline 2.6 dB |
| `RC-SLOPE` (impulse) | 6.0 dB/5 ms | **RULING-CITED, NO IN-REPO EXPERIMENT** | CR-2026-10-26-003 §2 cites perceptual research for impulse events but the experiment is not in this repo → **PENDING PERCEPTUAL CONFIRMATION** (phase 3 covers identification + abruptness, not the slope per se) |
| `BURST_ATTACK_MS` / `BURST_START_DB` | 45 ms / −30 dB | **ENGINEERING-DERIVED** | derived from RC-SLOPE (30 dB over 45 ms = 3.33 dB/5 ms) — inherits RC-SLOPE's pending status |
| `BURST_HOLD_MS` | 10 ms | **UNVERIFIED-PRIOR** | my choice; not perception- or corpus-derived |
| burst audio band | **[0, +10] dB vs vowel** | **UNVERIFIED-PRIOR** | my M3a action-item number; measured stops land at −3.2 dB → **re-registered as PENDING PERCEPTUAL CONFIRMATION**; phase 3 is the arbiter |
| `RG_ENV_TOL_DB` | 0.5 dB | **ENGINEERING-MEASURED** | FE-AE-01 era; **demoted to recorded-only** by the CR-2026-10-26-003 amendment (its invariant was voided when EVENT_GAIN became a delivered quantity) |

### 1.3 Identity / certification

| Constant | Value | Provenance class | Source / note |
|:--|:--|:--|:--|
| `C1_D_ID_MAX` | 0.10 | **PRE-REGISTERED (DR 2026-10-05)** | `certify.py` header; the value itself is **ENGINEERING-CHOSEN** inside a pre-registered suite → flagged: identity drift bound has no perceptual anchoring recorded |
| `C2_SPACING_REL_MAX` | 0.05 | PRE-REGISTERED | same suite |
| `C3_EO_RATIO_MIN` | 0.90 | PRE-REGISTERED | same suite |
| `C4_AREA_FLOOR` | 0.3e-4 | PRE-REGISTERED | same suite (= STOP_FLOOR) |
| G-CV1 (my registration) | burst/frication centroid in band, ≥90 % | **ENGINEERING-CHOSEN** | M3 pre-registration; bands come from the registry's literature priors |
| G-CV2 | event structure | STRUCTURAL | no numeric threshold |
| G-CV3 | d_id ≤ 0.10 | **PORTED** | reuses C1 (provenance follows 1.3's flag) |
| G-CV4 | minimal-pair initial discriminability | **UNVERIFIED-PRIOR** | band not yet set (registered as "to be set BEFORE the probe runs") |
| G-CV5 | PCF1 sha + verify-suite regression | STRUCTURAL | — |
| frication windows | [30, 250] s / [30, 141] s | **MIXED** | floor 30 ms = literature (Stevens 1998); ceilings = corpus p90 (**ENGINEERING-MEASURED**) |

### 1.4 Entry-Spec / perceptual gates

| Constant | Value | Provenance class | Source / note |
|:--|:--|:--|:--|
| Gate 0 | ≥ 80 % first-listen ID | **ENGINEERING-CHOSEN** | Entry-Spec; no derivation recorded |
| Gate 1 | word ID ≥ 0.85 | **ENGINEERING-CHOSEN** | Entry-Spec |
| Gate 2 | ID ≥ 0.70 | **PERCEPTUAL-ADJACENT** | anchored to the panel era's natural-vs-render separation (human panel data exists) |
| Gate 3 | N ≥ 5 ATTESTED panel | **ENGINEERING-CHOSEN (MUSHRA convention)** | ported from the MUSHRA protocol |
| panel catch gate | 4/6 | **ENGINEERING-MEASURED** | calibrated to the principal listener's skill (documented in the DR) |
| L6 5-AFC instrument floor | 0.75 | **PERCEPTUAL** | measured instrument ceiling (retired instrument) |

### 1.5 DR-2 instrument parameters (mine)

| Constant | Value | Provenance class | Source / note |
|:--|:--|:--|:--|
| B6 harmonic window | interior 0.08–0.40 s, ±3 % band, H1–H10 | **ENGINEERING-CHOSEN** | carried from C0's registered interior window |
| V1-A "natural neighbourhood" | descriptive, no threshold | **UNVERIFIED-PRIOR** | no numeric gate was ever set — correctly descriptive |
| delivered-level requirement | = 1.0 of registered | **STRUCTURAL** | the ruling makes delivery an identity of the registration |

---

## 2. Findings and required actions

1. **Only 4 constants in the whole chain have in-repo perceptual data** (Gate 2 anchor, panel catch gate, the L6 5-AFC floor, and phase-3's acceptance bar once measured). **Everything else is engineering or literature.**
2. **`EVENT_GAIN`'s validation scope is 2/19 primitives** (s, t only). Every other onset's event level is unvalidated — the registry's per-onset `acoustic_gate` should say so explicitly rather than inheriting "P3-H1 validated".
3. **Four numbers are pure engineering choices with no recorded basis** and should carry a `PENDING PERCEPTUAL CONFIRMATION` tag: `STOP_FLOOR` 0.3 cm², `ONSET_SOURCE_GAIN` 0.005, `BURST_HOLD_MS` 10, the burst audio band [0, +10] dB (and `C1_D_ID_MAX` 0.10 as the identity-drift bound).
4. **`RC-SLOPE` 6 dB/5 ms** was cited perceptually by the ruling but is not measured in-repo → phase 3 (identification + abruptness) partially covers it; a dedicated slope-vs-perceptibility probe remains outstanding.
5. **Recommended institutional rule:** every future gate number enters its DR row WITH its provenance class. A gate may not be registered without one. This is the mechanical fix for the A7 class of failure.

## 3. What this audit does NOT do

- It does not change any threshold (all values stand as registered).
- It does not claim the engineering-chosen numbers are wrong — several may be correct; the point is that **their correctness is currently un-argued**, so a future conflict cannot be adjudicated by evidence.

---

*Signed off for M4 pre-work: this table must be attached to the M4 review.*
