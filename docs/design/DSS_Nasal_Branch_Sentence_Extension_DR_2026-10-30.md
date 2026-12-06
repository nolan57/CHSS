# DSS Decision Record — Nasal Branch Extension & Full-Sentence Rendering Limit

**Date:** 2026-10-30
**Ruling:** Principal (2026-10-30, verbatim): 添加鼻音，发挥当前架构所能达到的极限，渲染出最高程度听感的完整句子.
**Status:** ADOPTED — implementation governed by this DR.
**Supersedes:** nothing. Extends V4.0-A4 (static nasal branch) to the production render path.
**Related:** `verify_v40_a4_nasal.py` (A4 gates G1–G3), `tract/tract_geometry.py` (`nasal_branch_areas`, N_NASAL=28), `docs/architecture/DSS_Decision_Record_and_Complete_Experiment_Specification_v2.5_20261026.md` §7.5, D6/D7 geometry contract.

---

## 1. Ruling scope

1. **Add nasals** — m / n / ŋ onsets and -m / -n / -ŋ codas rendered through the
   physics chain (currently nasals are downgraded to unaspirated stops:
   `render_audition_runtime.py` maps `class: nasal → stop`).
2. **Push the architecture to its limit** — sentence-level coarticulation
   (geometry blending between syllables, no silence-gap concat), Cantonese tone
   contours (F0(t)), and the nasal branch, all in ONE continuous render.
3. **Render a full sentence at maximum perceptual quality** — deliverable is a
   listening-testable sentence set (B3c-2 re-using the B3c instrument for A/B,
   plus showcase sentences).

## 2. What already exists (no new physics required)

- **Static 3-way KL junction** (`TractWaveguide.forward`, `nasal_areas`,
  `velum_idx=22`): pressure-node 3-port scattering
  `P = 2·Σ(A_i·p_i⁺)/ΣA_i`, velar-port detach below `velum_thresh=1e-9`
  (A4 G1: closed velum reduces to the 2-way oral junction).
- **Nasal tract profile** (`nasal_branch_areas`, 28 segments ≈ 11 cm at the
  oral lattice spacing; nasopharynx 7.2 cm² → nostril 0.6 cm², control points
  informed by Mermelstein 1967 / Story 2002, own construction).
- **Velar-port area scaling** (`velar_nasal_vowel(nasal_weight=…)`).
- **Time-varying render path** (`forward_varying`) — WITHOUT nasal support
  (this DR adds it).
- **Renderer meta seams** — `source_gain_t`, `event_source`, `event_node`,
  `f0_t_hz` (continuous F0 → tone contours need no new renderer code).

## 3. Changes (all additive; each with its invariant)

### 3.1 Time-varying nasal branch (`forward_varying`)

New optional argument `nasal_areas_t: (S, N_NASAL)` (lattice-rate nasal
profile rows; row 0 is the velar-port area). Semantics mirror the static
forward exactly:

- port row ≤ `velum_thresh` → nasal branch detached: NO junction override,
  nasal state rings down through wall loss, nostril radiation adds exactly 0.
- port open → 3-way pressure-node override at `velum_idx-1` (same formula as
  static), nasal lattice advances with its own coefficients (refreshed on the
  same `update_every` cadence), nostril radiation
  `(1 + r_nostril)·fn[:, -1]` sums with the lip output.

**Invariant I1 (bit-exact):** `nasal_areas_t` all-zero ⇒ output identical to
the no-nasal call (override skipped; `+0.0` radiation term is exact). Gate
N-G1.

**Invariant I2:** oral 44-seg geometry contract (D6/D7) untouched — the nasal
branch is an ADDITIVE side branch; no alternate oral representation.

### 3.2 Renderer seam (`KLRenderer.render`)

`trajectory.meta["nasal_areas_t"]`: frame-rate array (T_frames, N_NASAL),
expanded to lattice length with the same linear interpolation as the oral
geometry. Absent key ⇒ byte-identical renderer (same pattern as
`source_gain_t` / FE-AE-01).

### 3.3 Nasal consonants (m / n / ŋ)

A nasal segment is: oral closure at the place band (same bands as stops) +
velum OPEN (port ≈ 3–5·10⁻⁵ m²) + VOICED source (no closure attenuation —
unlike stops) + no burst. The murmur is the physics: voicing through the
coupled oral+nasal system; oral output carries antiformants from the side
cavity; nasal output carries the murmur. **Nasal CODAS** (listen 的 -ŋ,
金 -m): the vowel's final frames blend into the closure while voicing
continues, then release into silence/next segment without a burst.

**Invariant I3:** identity fields (a44 certified finals, identity contract)
untouched; nasal closures are rendering-path constructs like the M4 posture.

### 3.4 Sentence assembly (`render_sentence_runtime.py`, new)

- Syllables = (onset spec, final key, tone, coda). One continuous
  `PhonemeTrajectory` + meta per sentence — no per-syllable concat.
- **Coarticulation blending:** adjacent syllables overlap ~50 ms — the vowel
  tail of syllable i linearly blends into the constriction of syllable i+1
  (this restores the F2-transition-into-closure channel whose absence caused
  the B3c labial collapse). Stop closures are the blend target; voicing is
  continuous across voiced↔voiced boundaries.
- **Tone contours:** Cantonese 6 tones as F0 registers relative to the
  sentence base F0 (t1 1.00 flat, t2 0.72→1.02 rising, t3 0.88 flat,
  t4 0.80→0.58 falling, t5 0.66→0.80, t6 0.74 flat), delivered through the
  existing `meta["f0_t_hz"]` path.
- **Velum schedule:** per-frame port area — closed during oral segments,
  ramp open ~25 ms before a nasal closure, open during it, ramp closed into
  the release. No nasalized-vowel targets (minimal-scope ruling).

**Invariant I4:** event/geometry separation (M4 invariant 1) preserved —
bursts stay in `event_source`, velum/geometry in frames, envelopes in
`source_gain_t`.

## 4. Registered approximations (honest limits)

1. Nasal profile = A4 static approximation, **not certified geometry**; the
   certified chain remains the identity authority for ORAL segments only.
   Nasal identity is literature-informed approximation (flagged in keys).
2. `velum_idx=22` fixed (A4 default) for all three nasal places; per-place
   port position is a refinement NOT taken in this ruling.
3. No nasalized vowels, no nasal-fricative (∿) mapping, no semivowel
   nasalization.
4. Tone registers are approximations of the Cantonese six-tone system (no
   tone sandhi, no intonation overlay).

## 5. Validation gates (`verify_nasal_sentence.py`)

| Gate | Content | Threshold |
|:--|:--|:--|
| N-G1 | time-varying velum-closed ≡ no-nasal | max abs diff == 0 |
| N-G2 | A4 static gate regression | re-run `verify_v40_a4_nasal.py` PASS |
| N-G3 | nasal murmur present: m-closure RMS − b-closure RMS | ≥ 15 dB |
| N-G4 | murmur spectral structure: low-band (150–500 Hz) peak + spectral min/max range ≥ 20 dB (antiformant nulls) | both |
| N-G5 | prefix equivalence: port opens mid-render ⇒ output identical before the opening sample | max abs diff == 0 |
| N-G6 | 6-s render finite, no energy growth | isfinite + bounded |
| Regression | `run_all_gates.py` composite | unchanged verdict |

## 6. Deliverable instrument

- **B3c-2:** 我听到 + 6 stop targets, same 12-trial fill-in + naturalness
  instrument as B3c (M1–M6, randomized order, practice block, build
  fingerprint) — direct A/B against the B3c session (0.167 exact, 5.0
  naturalness, labial collapse).
- **Showcase:** sentences exercising nasal onsets, codas and tones
  (e.g. 你好吗 n-/∅/-m; 我听到妈妈 m-onsets + ŋ coda), rendered at the same
  stack, published on the sheet for the principal.

## 7. Frozen-list note (§7.5)

The §7.5 freeze protects the identity-bearing chain from LEARNING takeover.
This DR is a principal-ruled PHYSICS extension (waveguide capability), does
not admit any learned component into the render path, and leaves the oral
geometry contract and the DR-2 frozen list intact.


## 8. ADDENDUM (2026-10-30, principal ruling): template-driven prosody — no imagined tuning

**Ruling (verbatim):** 不要尝试凭想象去提高句子的听感，而必须以某个样本作为模板.

**Trigger:** the B3c-2 iterations (v1 muffle fix → v2 pulse-feel parametric
retune) were hand-valued from verbal feedback. The principal cancelled that
method: prosody values must come from a REAL sample, not from imagination.

**Adopted (§3.4 superseded where it conflicts):**
1. `extract_sentence_template.py` — for a polyu_daily native clip
   (standard-pronunciation reference corpus): ForcedAligner per-syllable
   spans, pyin F0(t), RMS envelope → `sentence_templates.json`.
2. `build_sentence(..., template=...)` / `_build_from_template` — per-syllable
   DURATIONS, the F0 CONTOUR and the AMPLITUDE ENVELOPE are measured values;
   our contribution is the certified GEOMETRY (identity) and the structural
   sub-split of each aligned span (closure/transition/vowel/coda by fixed
   proportions — articulatory structure, not listening-tuned numbers).
3. The parametric path is UNCHANGED for the gates (v3 hand-tuned values
   REVERTED; gates re-verified 8/8).
4. First templates: 你係邊個 (2.72 s, F0 med 215.6 Hz) and 你喺邊度 (2.92 s,
   208.3 Hz) — the only corpus sentences fully renderable with certified
   finals + supported nasal codas (screened over all 59 polyu_daily
   sentences). Instrument: `build_b3t.py` — PAIRED sheet (native clip first
   as audible reference, then our render; fill-in + naturalness on ours).

**Provenance note:** measured prosody is deterministic extraction (no
learning); §7.5 remains untouched — the F0/boundary constraints govern the
NEURAL residual, not a ruled physical-template rendering path.
