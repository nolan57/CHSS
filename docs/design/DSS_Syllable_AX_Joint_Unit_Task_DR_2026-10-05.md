# DSS — Syllable AX (Same-Different) Joint-Unit Listening Instrument

**Type:** Decision Record (perceptual-layer instrument redesign)
**Date:** 2026-10-05
**Status:** ADOPTED — governs the AX/same-different syllable package built under this DR; nothing has been listened to at the time of writing (the interpretation bands in §5 are PRE-REGISTERED before any exposure)
**Supersedes (perceptual layer only):** the 5-AFC syllable instrument of `DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md` §2–3 is superseded-by-redesign for measurement duty; its machine gates (C1–C8 syllable suite) STAND UNCHANGED
**Sibling entry:** README decision log 2026-10-05 "PRINCIPAL LISTENER FEEDBACK REGISTERED — SYLLABLE 5-AFC INSTRUMENT MEASURED THE WRONG PERCEPTUAL UNIT"
**Does not change:** any machine bar · P0 · P1 geometry (D6/D7 frozen) · the render engine · the 5-AFC packages and scores as recorded history (no re-grading) · the batch-1/2/natural verdicts as measured

---

## 1. Motivation

The pre-registered principal listener (001) reported, and the sheet audit confirmed, that across all three syllable 5-AFC sessions the listener's actual strategy was **holistic joint-unit (字) discrimination** — onset+vowel perceived as one gestalt — not vowel isolation. The 5-AFC instrument scored vowel identity, so its construct validity as a vowel-identity measure is weakened, and it carries an unavoidable 5-option guessing floor (chance 0.2). Its measured rates stand as holistic-unit floors: natural 0.75, @385 0.55, @120 0.30 (monotone register gradient, Δ=0.45); the 5-AFC instrument's natural ceiling (0.75) sits below the 0.8 bar at every register, so it can never certify syllable-level claims for this listener.

This DR adopts the redesign the feedback pointed to: a **same-different (AX) task on sung CV syllables in which the joint unit (onset+vowel as one perceptual 字) is the EXPLICIT target of judgment**. Benefits, pre-registered here:

- The intended strategy and the scored construct coincide — holistic 字 perception is what the task asks about.
- The guessing floor drops from 0.2 to **0.5** (balanced same/different), removing the 5-AFC floor artifact.
- Register (voice pitch) is a known, declared nuisance dimension rather than a hidden confound: the instructions state that A/X may differ in pitch and that the question is whether both are the **same 字**.

## 2. Task definition

Each trial plays stimulus **A**, then stimulus **X** (two stimuli per trial; **A is always first**). The listener answers:

- **SAME 字 (同一个字)** — both are the same syllable/字, or
- **DIFFERENT 字 (不同的字)** — they are different 字.

**Sheet instructions (no hidden structure this time):** the listener is told that the stimuli are sung CV syllables (consonant + vowel), that A always plays first and X may be at a different voice pitch/register, and that the question is whether **both are the same 字** — judging the syllable as a whole (onset + vowel together), not isolating the vowel. Per-pair A/X playback with a replay control per stimulus (batch sheet conventions reused).

## 3. Stimulus design (fixed, pre-registered)

Sources: `rq_gt_pair/real_syl/real_syl_manifest_v2.json` (20 real CV cuts, 4/vowel, natural F0 205–415 Hz) and the 字辨 renders `rq_gt_pair/c3syl/syl_{v}_{120,385}.wav` (b+V, 5 vowels × 2 registers). Builder: `build_real_syl_ax.py`; shift method reused verbatim from batch-1/2 (librosa pitch_shift, duration preserved, shift source = pyin vowel-span median F0, ±24 st clip, RMS 0.10; post-shift pyin verified |ratio−1| ≤ 0.08).

### 3.1 The 10 real cuts (2 per vowel)

Per vowel: the **batch-1 rank-1 cut** (continuity) + the **rank-2 cut**:

| Vowel | Cut 1 (rank-1, batch-1) | Cut 2 (rank-2) | Natural F0 (manifest, Hz) |
|:--|:--|:--|:--|
| a | `real_ba` (sha16 `a7448cd1e3f46bd9`) | `real_ba_2` (`a39bfccca514445d`) | 415.46 |
| i | `real_di` (`f0bbbf1b6c8114fc`) | `real_di_2` (`04306d9ff486c62c`) | 413.06 / 404.8 |
| u | `real_bu` (`2a4299d6544d7a66`) | `real_bu_2` (`c4e1c7c1edbe2dad`) | 260.21 |
| e | `real_de` (`1deb5fbaa20aaeb1`) | `real_de_2` (`6946fe55c6bc9caa`) | 263.24 / 259.47 |
| o | `real_bo` (`5a32d379f87a68a5`) | `real_bo_2` (`cd9cc51dabf59028`) | 205.34 / 207.73 |

For each cut, three rendered versions: **natural** (no shift, natural control method) and **pitch-shifted to 385 Hz** and **to 120 Hz** (batch-1/2 shift method).

### 3.2 Trial cells (54 trials, single sheet, shuffled, fresh seed)

| Cell | Pair | n |
|:--|:--|:--|
| SAME-字 real, nat→385 | (natural_i, shift_385(i)) — same token, register differs | 10 |
| SAME-字 real, nat→120 | (natural_i, shift_120(i)) — same token, register differs | 10 |
| DIFFERENT-字 real, nat→385 | (natural_i, shift_385(foil(i))) | 10 |
| DIFFERENT-字 real, nat→120 | (natural_i, shift_120(foil(i))) | 10 |
| Catch | (natural_i, natural_i) — identical token, answer SAME | 4 |
| SAME-字 render | (syl_v_385, syl_v_120) | 5 |
| DIFFERENT-字 render | (syl_v_385, syl_w_120), w = foil(v) | 5 |
| **Total** | | **54** |

A is always the natural-register (or 385-render) member of the pair; X carries the register change.

### 3.3 Pre-registered foil map (from the observed 5-AFC confusion axes)

**a→e, e→i, i→e, u→o, o→u** — the axes on which the natural-control listen actually missed (a→e ×2, o→u ×3; formant-adjacent pairs). Each cut's foil is a cut of the foil vowel. Pairing rule (all vowels have exactly their 2 selected cuts available as foil sources, so the "other cut of the foil vowel" rule applies): **rank-k cut of vowel v pairs with the rank-k cut of foil vowel f(v)**. Actual pairings, recorded verbatim:

| A-side cut (vowel) | Foil cut (vowel) |
|:--|:--|
| real_ba (a) | real_de (e) |
| real_ba_2 (a) | real_de_2 (e) |
| real_de (e) | real_di (i) |
| real_de_2 (e) | real_di_2 (i) |
| real_di (i) | real_de (e) |
| real_di_2 (i) | real_de_2 (e) |
| real_bu (u) | real_bo (o) |
| real_bu_2 (u) | real_bo_2 (o) |
| real_bo (o) | real_bu (u) |
| real_bo_2 (o) | real_bu_2 (u) |

### 3.4 Audit conventions (carried unchanged)

Neutral trial ids/filenames; neutral export name **`g1c_syl_ax_answers.json`**; fresh shuffle seed; RMS 0.10; **keys in a SEPARATED directory** `rq_gt_pair/real_syl_ax_keys/` with per-trial group ∈ {`same_real`, `diff_real`, `catch`, `same_render`, `diff_render`}, register, source shas, shift amounts, post-shift pyin ratios; listener-id + ts required at export; whole-sheet leak check **0**; SS12 rule: UNATTESTED answers must not be cited as human evidence.

## 4. Primary endpoint

**The real same-pair acceptance rate per register**: acc(nat→120) vs acc(nat→385), n=10 per cell. This is the instrument question the 5-AFC package could not answer: does the 字 survive at 120 Hz when the task matches the joint unit? Renders are reported **separately and never enter the verdict**. Catch compliance must be **4/4**, else the execution is invalid and no verdict is computed.

## 5. PRE-REGISTERED interpretation bands (pinned BEFORE any listening)

Chance = 0.5 (balanced same/different). All rates directional, single listener, n=10 per real cell + 4 catches.

| Observation | Verdict | Consequence |
|:--|:--|:--|
| acc(nat→120) ≥ 0.8 **AND** \|acc(nat→120) − acc(nat→385)\| ≤ 0.15 | **REGISTER_ROBUST_UNDER_AX** | The 字 survives at 120 when the task matches the joint unit; syllable-level @120 claims **revive UNDER THIS INSTRUMENT** (a separate recalibration note maps the old 0.8 bar onto this instrument; the 5-AFC @120 ceiling stays retired) |
| acc(nat→120) ≤ 0.5 | **REGISTER_RESIDUAL_UNDER_AX** | Register effect confirmed under a valid joint-unit instrument → the demoted low-F0 realization work **reopens as a CANDIDATE** (its own DR still required; geometry-value re-derivation first instrument per the 19→44 experiment) |
| otherwise | **DIRECTIONAL_NO_VERDICT** | Report the gradient acc(nat→385) vs acc(nat→120) honestly; no register claim either way |

**Discrimination check (instrument sensitivity gate):** the overall real different-pair rejection rate (DIFFERENT answered on diff_real trials, n=20) must be **≥ 0.6**; below it the instrument cannot distinguish same from different 字 and any verdict is **downgraded to DIRECTIONAL_NO_VERDICT regardless of the band above** (the rate is reported with the downgrade reason).

**Execution validity:** 54/54 answered; catch compliance 4/4 SAME; ATTESTED provenance (listener + ts). Any failure → no verdict (rates still reported).

## 6. Relationship to the old DR

- **Machine gates unchanged:** the C1–C8 syllable-suite semantics of `DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md` stand exactly as written; this DR governs the **PERCEPTUAL layer instrument only**.
- **No re-grading:** the 5-AFC packages (batch-1 `real_syl_120/`, batch-2 `real_syl_expand/`, natural control `real_syl_natural/`) and their score JSONs remain as recorded history; their verdicts are re-labeled (per the README feedback entry) as holistic-unit floors of a superseded instrument, not invalidated.
- The bands above replace the §3 5-AFC matrix for future perceptual claims; a REGISTER_ROBUST_UNDER_AX or REGISTER_RESIDUAL_UNDER_AX verdict is the only route by which syllable-level @120 perceptual claims move from this point.

## 7. Provenance

| Artifact | Role |
|:--|:--|
| This DR | AX instrument authority + pre-registered bands |
| README decision log 2026-10-05 "PRINCIPAL LISTENER FEEDBACK…" | motivation (joint-unit strategy; wrong-unit finding) |
| `DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md` | 5-AFC syllable semantics (machine gates stand; perceptual layer superseded-by-redesign) |
| `build_real_syl_ax.py` + `rq_gt_pair/real_syl_ax/` + `rq_gt_pair/real_syl_ax_keys/` + `rq_g1c_real_syl_ax_ready_out.json` | package + separated keys + ready-out (READY_FOR_HUMAN_LISTENING; NOT scored here) |
| `score_g1c_real_syl_120.py --package ax` | scorer computing the §5 bands |
| `real_syl_manifest_v2.json` + `rq_gt_pair/c3syl/syl_{v}_{reg}.wav` | stimulus sources |
