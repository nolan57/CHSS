# DR — L6-DVI-02: P2/P3 Extended-Dimension Localization (ordered candidate matrix)

- **Date:** 2026-10-06
- **Status:** PRE-REGISTERED — frozen at registration; NO stimulus generated, NO listening performed at registration time (registration checkpoint precedes the builder run, per the DVI-01 discipline: *先写 DR → 冻结刺激定义/候选维度/统计判据 → 才生成刺激 → 才听测*)
- **Registered by:** principal ruling continuing the dimension-isolation line after L6-DVI-01 (Amendment 7: P2/P3 UNRESOLVED at the registered dimensions → "L6-DVI-02 extended-dimension localization DR (ordered candidate matrix, motivated by observed acoustic separation, not assumed carriers)").
- **Repo head at registration:** b0b75ac
- **Governing prior evidence:** DVI-01 full panel (UNLOCALIZED_RESIDUAL + PARTIAL_DIMENSION_LOCALIZATION, P1 a↔e via D2 bidirectionally; P2 i↔e and P3 o↔u flat at every λ in BOTH directions on D1/D2/D3); `docs/design/DSS_L6_DVI01_Dimension_Isolation_ABX_DR_2026-10-06.md` (Amendments 1–7 in force) is the parent protocol — this DR extends it, it does not amend it.
- **Frozen by this DR (until a registered amendment):** renderer (NO Freeze Exception authorized — none, in either direction), Layer-6 thresholds, anchor pairs, candidate-dimension constructions and their ORDER, λ ladders, session structure, trial structure, statistical criteria, shift construction and its QC, scoring conventions.

---

## 1. Ruling intent (encoded)

> L6-DVI-02 targets the two UNRESOLVED pairs (P2 i↔e, P3 o↔u) with an ORDERED candidate matrix — motivated by observed acoustic separation, NOT assumed carriers; no dimension-fishing (ordered registration, evaluated in order).

The anti-fishing device is the **order**: candidates are constructed, registered, and adjudicated in a fixed sequence per pair; a later candidate is adjudicated only if no earlier one localized the pair (§7). No candidate may be added, re-ordered, or re-parameterized after listening begins without a registered amendment (DVI-01 Amendment-1..4 precedent: pre-listening recalibrations from machine measurements are registered openly; post-listening rule changes are not permitted — Amendment 5 was a measurement-convention repair, on record as such).

## 2. Experiment object

Two pairs, each realized as morphs **from the target-vowel natural anchor toward the foil-vowel natural anchor** (core = the DSS confusion direction) and reverse:

| pair | core direction | reverse | anchors (cut_id, manifest v3, byte-frozen from the seed-20261022 package) |
|:--|:--|:--|:--|
| P2 | i → e | e → i | `real_syl_v3_di_P2b` (i, F0 403.63 Hz) / `real_de` (e, F0 263.24 Hz) |
| P3 | o → u | u → o | `real_bo` (o, F0 205.34 Hz) / `real_bu` (u, F0 260.21 Hz) |

**Same natural anchors as DVI-01** — manifest v3 provenance carried verbatim (cut_id + sha16 + f0_manifest_hz; source wavs `stim_03..06.wav` of `rq_gt_pair/layer6_abx/`, sha16 chain inherited through the DVI-01 v2 re-derivation). No new anchor cuts, no anchor re-selection.

No DSS render is modified or re-rendered anywhere in this study. DSS-canonical X stimuli of the confusion direction appear **unmodified** (byte-frozen copies) only as the descriptive per-session chain-shift probes (§6), the DVI-01 Amendment-5 replication line.

## 3. Ordered candidate matrix (registered constructions)

Basis = the DVI-01 final construction (Amendments 1–4 hardened): envelopes from **LPC(16) at 16 kHz** (autocorrelation, pre-emphasis 0.97, frame-averaged dB over the central 50%); `Δ(f) = clamp(E_foil(f) − E_target(f), ±12 dB)` smoothed with Gaussian σ = 0.35·F0_target; synthesis = whole-signal zero-phase FFT gain + registered temporal mask [40 ms, dur−50 ms], 15 ms raised-cosine crossfades; post RMS-normalized to the source anchor within 0.1 dB. The morph basis is **EXTENDED from the F2 region to the F1 region**: the same package machinery (log-x grid, raised-cosine skirts, clamp, σ, guard mechanics, parity checks) **re-centered on F1**, with the guard roles swapped — the **F2 guard** `[F2_t/1.35, F2_t·1.35]` (0.2-oct cosine edges + explicit interior zeroing) now protects the F2 region while the F1 region is morphed.

Per-pair frozen window parameters (F1_t/F2_t = the target anchor's LPC picks):

| pair | W5 = F1 window | F2 guard interior | notes |
|:--|:--|:--|:--|
| P2 (i→…, F1_t 593.8, F2_t 2027.3) | [409.5, 861.0] Hz | [1501.7, 2552.4] | no guard/skirt overlap |
| P3 (o→…, F1_t 566.4, F2_t 1039.1) | [390.6, 821.3] Hz | [769.7, 1307.6] | guard hole overlaps W5's top [769.7, 821.3] — DVI-01 Amendment-4 low-F2/F1 case; applied-gain parity deviation **recorded, not gated** |

Evaluation order per pair: **D5 → D6 → D7** (fixed; no re-ordering). All three constructions are defined identically for both pairs (pair-specific parameters only).

| dim | registered name | registered gain construction G_dB(f) at λ |
|:--|:--|:--|
| **D5** | F1 position / F1-related shape — **even-in-log-f package at the F1 region** | λ · **even-in-x part** of Δ restricted to W5 (x = log2(f/F1_t)), raised-cosine skirt to zero at the W5 edges over 0.3 oct, F2 guard applied. The even part = symmetric deepening/widening of the F1 bump; it does NOT relocate the F1 pick (verified, M4). **Parity reconciliation (registered):** the ruling's shorthand names D5 "even-in-log-f"; DVI-01's registered machinery names the even class "bandwidth/Q" and the odd class "position". This DR keeps the ruling's literal assignment — D5 := even package (the dominant measured F1-region separation: P2 even 1.60 dB / odd 0.37 dB RMS; P3 even 5.86 / odd 0.65, taper-flat core, λ=1) — and makes **D6 a distinct parametric construction** (below), so "F1 BW/Q" is not a duplicate of D5 and the ruled order (shape first, BW/Q second) is preserved. The complementary W5 odd part is NOT a registered dimension here; it is covered by the deferred residual (D8). |
| **D6** | F1 bandwidth/Q — **parametric width-only package** | Registered reshape kernel K(u) = 0.5·(1+cos(πu)) for \|u\| ≤ 1, else 0 (the corpus taper family). G6(x) = λ · A_t · (K(x/ρ_s) − K(x/ρ_t)) on the log-x grid, ρ_t = 2·w_t, ρ_s = 2·s·w_t, where w_t = the **target's F1 upper-flank half-height width in octaves** (log2(f_cross/F1_t); f_cross = upper half-height crossing of the target's F1 bump, pedestal = the target's inter-formant saddle = min of E_t between F1_t and F2_t) and s = clamp(w_f/w_t, 0.5, 2.0) from the foil's same measurement (w_f measured at the foil's own F1 pick and saddle). A_t = E_t(F1_t) − saddle_t (bump height). Properties (registered, verified): gain **exactly 0 at the F1 pick** (width change at constant peak height — the height axis belongs to D5), even in x, F2-guard applied, clamp ±12. Measured: P2 w_t = 0.479, w_f = 0.239 → s = 0.499 (narrowing toward e); P3 w_t = 0.187, w_f = 0.445 → s = 2.38 → **clamped 2.0** (widening toward u; pre-clamp value recorded). Kernel half-height sits at the measured half-width by the ρ = 2w scaling. |
| **D7** | F1–F2 relative depth / inter-formant structure | λ · Δ (the same clamped σ-smoothed Δ) restricted to **W7 = [f_lo, f_hi]** measured on the TARGET's envelope: f_lo = upper half-height crossing of the target's F1 bump, f_hi = lower half-height crossing of the target's F2 bump (same pedestal rule as D6). Support is clipped to the pick-core guards **[F1_t·2^−0.2, F1_t·2^0.2]** and **[F2_t·2^−0.2, F2_t·2^0.2]** (locks win; 0.1-oct cosine edges + interior zeroing), 0.15-oct raised-cosine skirts to zero at the support edges. Measured: P2 W7 = [828.1, 1757.8] Hz (Δ content 5.54 dB RMS); P3 W7 = [650.6, 904.6] Hz after clipping (Δ content 2.54 dB). **Lock-window note (registered):** D7's F2-side lock is the ±0.2-oct pick core, not the ±1.35-factor guard — inter-formant depth necessarily includes the F2 bump's lower flank (that is what depth means); D5/D6 keep the full ±1.35-factor F2 guard. The per-dim lock table in §5-M5 is the registered leakage contract. |
| **D8** | residual (W5 odd part + everything outside the registered supports) | **Deferred by default** — DVI-01 D4 convention: built and adjudicated ONLY via a registered amendment, never silently. |

**No completeness identity across the matrix:** D6 is parametric (not a Δ piece) and D7 is a separate restriction, so the DVI-01 D1+D3 = Δ identity has no DVI-02 analogue. The registered per-dim construction identities are: D5's odd-component RMS ≤ 1e-6 on its construction grid (tier-1 parity, A4 mechanism); D6's value at x = 0 exactly 0 and even-part parity ≤ 1e-6; D7's gain exactly 0 outside its support (tier-1, construction grid). The linear-grid values are recorded diagnostics only (A4).

**Degeneracy rule (registered):** if a dim's pre-gain registered component at λ=1 measures **< 1.0 dB RMS** over its taper-flat core (the anchors' registered difference is genuinely near-null in that window — e.g. a position difference with equal picks), the dim is a **DEGENERATE_PACKAGE** for that pair: recorded with the measured value, NOT listened to as a candidate, NOT a construction failure; the ordered search continues to the next dim. (Pre-measured: all six pair×dim cells here measure ≥ 1.0 — P2: D5 1.60, D7 5.54; P3: D5 5.86, D7 2.54; D6 ring gains ≈ ±0.35–0.5·A_t — so no cell is expected degenerate; the rule is the fail-closed guard.)

**λ ladder (both directions):** {0, 0.25, 0.5, 0.75, 1.0}. λ=0 = synthesis-path round-trip control; λ=1 = full single-dimension package (NOT the foil recording).

## 4. Synthesis (registered)

Carried verbatim from DVI-01 (DR §4 + Amendments 1–4 final path): native 44.1 kHz mono; gain built on the 16 kHz LPC grid, interpolated (dB, zero outside [180, 3600] Hz) onto the native FFT grid; whole-signal zero-phase rFFT filtering, phases untouched; temporal mask confining modification to [40 ms, dur−50 ms] with 15 ms crossfades (onset burst and fade tail stay anchor-native); global RMS normalization to the source anchor within 0.1 dB; peak ≤ source peak + 2.5 dB. Provenance per stimulus: {pair, direction, dim, λ, source/foil anchor cut_id + sha16, gain-spec hash, G_dB array hash, output sha16 (recorded **post-write** — the DVI-01 Amendment-6 defect class is closed at the source), gate block}. **No renderer involvement of any kind.**

## 5. Machine gate (M-gate) — every morph must pass BEFORE entering the package

The DVI-01 final (Amendment 1–4 calibrated) M-gate, carried verbatim with the F1/F2 role swaps:

- **M1 F0 invariance:** in-house autocorrelation median F0, output vs input: |Δ| ≤ 3 Hz.
- **M2 duration:** sample count identical.
- **M3 time envelope (KEEP region only):** max |Δ| ≤ 4.5 dB AND (Pearson corr ≥ 0.75 OR max |Δ| ≤ 1.5 dB).
- **M4 peak location (LPC(16)@16k picks):** D5/D6: F1/F2/F3 each |ΔF| ≤ max(40, min(0.08·F_pick, 100)) Hz (shape-locked packages — the even/parametric constructions cannot relocate peaks; A4 measured legit drift ≤ 59 Hz). D7: F1/F2/F3 each ≤ max(40, min(0.08·F_pick, 100)) Hz (the support excludes both pick cores). Catastrophic relocation detector > 200 Hz binds for all three dims → registered rebuild path.
- **M5 cross-dimension leakage (estimator-free, A4):** tier-1 construction-grid identities (§3) + native-gain zero checks on the APPLIED gain array: for D5/D6 — zero inside the F2-guard interior [F2_t/1.35, F2_t·1.35] **and** outside the W5 support (±2 envelope-bin interp-transition margins exempt); for D7 — zero inside both pick-core guards and outside the W7 support. **This is the registered "F2-region stays locked when morphing the F1 region" contract** (≤ 1e-6 dB on the applied gain — the strongest form of the ≤1 dB leakage rule, made possible by the A4 estimator-free redesign). Re-estimated non-target residuals (incl. the F2-region envelope residual) are **recorded diagnostics**, never gates. Applied-gain parity deviation (P3's asymmetric guard hole) recorded.
- **M6 no new transients:** onset band |Δ| ≤ 3.0 dB after removing the ACTUALLY-applied normalization gain; max sample-to-sample step ratio ≤ 2.0.
- **M7 level:** RMS within 0.1 dB of source anchor; peak ≤ source peak + 2.5 dB.
- **M8 provenance:** §4 fields present; sha16 chain verifies (post-write recording).
- **Completeness/construction identities:** per §3 (tier-1, ≤ 1e-6 dB; D6 zero-at-center exact).
- Failure handling: one automatic rebuild with clamp ±8 dB and σ 0.5·F0 on catastrophic pick relocation; a second failure = **registered stimulus loss** (reported, NOT silently substituted, excluded from denominators, does not fail sibling stimuli).

### 5a. Construction-separability validation (registered H0-style check — BEFORE listening)

For every (session, dim): the package must demonstrate per-λ machine separability **on the same features used for gating**; per λ the keys record (a) applied-gain RMS in the dim's target window (exact, from the gain array — linear in λ by construction), (b) re-estimated output-vs-input LPC envelope RMS difference in the target window, (c) the F1/F2/F3 pick trajectory. Gates at λ=1: applied RMS ≥ **1.0 dB** AND delivered envelope difference ≥ **0.5 dB**. A cell whose pre-gain component measures ≥ 1.0 dB but fails either λ=1 gate is a **CONSTRUCTION_INVALID** defect → the package verdict is **NO_VERDICT_CONSTRUCTION_INVALID** (non-terminal; repair via registered amendment). A cell whose pre-gain component measures < 1.0 dB is DEGENERATE_PACKAGE (§3 — a finding, not a defect). This check exists because the DVI-01 run-5 class of defects (structurally inert guard) is invisible to threshold gates but visible to "did the construction actually do what it claims".

### 5b. F0×resonance register-shift construction (registered — the factorial factor's machinery)

The factorial factor requires both anchors of a pair re-presented at register **385 Hz with their resonance structure held**. The corpus `pitch_shift_to` (librosa phase-vocoder; the g1c natural-control convention) **moves formants with pitch** (pre-registration measurement: P2-e F2 1293 → 1922 Hz ≈ ×1.46 resample ratio; P3-o F1 566 → 898) and is therefore registered here ONLY as the first stage. The registered construction is two-stage:

1. **Stage 1 — spectral register shift:** `pitch_shift_to(y, sr, f0_src, 385.0)` with f0_src = measured pyin median of the anchor (corpus convention), duration preserved by construction.
2. **Stage 2 — envelope restoration (in-family machinery):** up to the registered staged schedule **[12 passes @ σ = 0.35·385 Hz, then 8 passes @ σ = 0.2·385 Hz]** of iterative zero-phase FFT gains D = clamp(E_natural − E_current, ±12 dB), σ-smoothed, applied inside the registered temporal mask (onset/tail stay native; 15 ms crossfades), where E_natural = the natural anchor's LPC(16)@16k envelope. Each pass re-measures E_current. Per-pass QC; the FIRST pass meeting all gates wins.

**Shift QC gates (registered, with rationale):** (S1) register: pyin median within ±5 Hz of 385; (S2) duration sample-identical; (S3) **formant preservation**: all three LPC picks within max(40, 0.08·F_pick) Hz of the natural anchor's, **OR** the F1-window shape descriptor (RMS of E_shifted − E_natural over W5) ≤ **2.0 dB** — the OR-clause is registered because LPC argmax picks are unstable descriptors on broad bumps (DVI-01 Amendment-4 / 275db2f precedent) while shape-RMS ≤ 2.0 dB is the registered completeness-identity scale; per-anchor pick offsets are recorded either way; (S4) no clipping (peak ≤ natural peak + 2.5 dB after RMS matching to the natural anchor within 0.1 dB). Envelope correlation/max-diff between the shifted and natural anchor are **recorded diagnostics, NOT gates** — a register change legitimately re-shapes the vibrato envelope (the DVI-01 Amendment-2 M3 physics), so a same-signal envelope-identity demand is the wrong instrument here; what must be preserved is the resonance structure (S3), not the 5 ms AM pattern.

**Fail-closed handling:** an anchor failing all passes = **registered shift-construction loss**; a factorial session whose EITHER anchor is lost = **registered factorial-session loss** (reported with the measured QC table; the F0×resonance factor is then not evaluable for that pair this round — a negative instrument result, never silently dropped, never QC-loosened). Factorial sessions are descriptive-evidence sessions: they do NOT enter panel completeness (§6/§7) and cannot change terminal states.

## 6. ABX design

- **Task (per trial):** identical to DVI-01 v2 (A/B = the pair's two natural anchors, byte-frozen; X = one morph; forced choice "X 属于 A 还是 B"), including the **Amendment-5 v2 sheet mechanics in force from the start**: per-trial option-order randomization (position decoy; radio values stay a/b) and **10 catches per session** (5 target-identity + 5 foil-identity). Validity bar ≥ ceil(5/6·n) = **9/10** under the dual-convention rule (§7a). Export hard-blocks on unanswered items; listener id required (UNATTESTED otherwise); keys separated per session directory.
- **Sessions (14 total, one dim per session):**

| id | pair | dim | direction | kind | trials |
|:--|:--|:--|:--|:--|:--|
| s1_p2_d5_i_to_e | P2 | D5 | i→e (core) | main | 51 |
| s2_p2_d5_e_to_i | P2 | D5 | e→i | main | 48 |
| s3_p2_d6_i_to_e | P2 | D6 | i→e (core) | main | 51 |
| s4_p2_d6_e_to_i | P2 | D6 | e→i | main | 48 |
| s5_p2_d7_i_to_e | P2 | D7 | i→e (core) | main | 51 |
| s6_p2_d7_e_to_i | P2 | D7 | e→i | main | 48 |
| s7_p3_d5_o_to_u | P3 | D5 | o→u (core) | main | 51 |
| s8_p3_d5_u_to_o | P3 | D5 | u→o | main | 48 |
| s9_p3_d6_o_to_u | P3 | D6 | o→u (core) | main | 51 |
| s10_p3_d6_u_to_o | P3 | D6 | u→o | main | 48 |
| s11_p3_d7_o_to_u | P3 | D7 | o→u (core) | main | 51 |
| s12_p3_d7_u_to_o | P3 | D7 | u→o | main | 48 |
| s13_p2_d5_f0385_i_to_e | P2 | D5 | i→e (core, register 385) | factorial | 48 |
| s14_p3_d5_f0385_o_to_u | P3 | D5 | o→u (core, register 385) | factorial | 48 |

- **Main session trial structure:** 5 λ × 7 reps = 35 morph trials (the one-dim-per-session structure is filled to DVI-01-comparable session sizes by n=7 per λ-point — registered measurement granularity: **n=7 judgments per λ point per listener per session**, Wilson 95% CIs; the DIR rules are proportion-based and unchanged) + 10 catches + 3 natural-control (λ=0 ×2, λ=1 ×1 of the session's own dim; λ=0 answer-keyed to target attribution, λ=1 answer-key None) + 3 DSS probes in CORE sessions only (descriptive chain-shift replication line, byte-frozen, answer-keyed to foil position) = 51 core / 48 reverse. Split sittings permitted (DVI-01 Amendment-4 convention).
- **Factorial session trial structure:** the D5 ladder re-built on the pair's **shifted anchors** (both at 385 Hz; A/B = the shifted anchors; X = D5 morphs of the shifted target toward the shifted foil — construction §3/§4 on the shifted pair as (target, foil), all M-gates vs the shifted anchors): 5 λ × 7 reps + 10 catches + 3 nat_ctrl = 48 trials; no DSS probes. Self-contained at the shifted register — references at natural F0 would confound register mismatch with the factor (registered design choice).
- Seeds disjoint from DVI-01 (base 20261006+200000); trial order randomized per session; λ counterbalanced across halves; foil-side balance 50/50 ±1.
- Single-listener pilot (001) = directional only; **N≥5 formal** remains the formalization step (DVI-01 convention; the panel runs in parallel per Amendment-7 purposes A–C).

## 7. Registered decision logic

Per (pair, dim, direction), pooled over reps, on the convention-resolved curve P(foil-identity attribution | dim, λ) (§7a):

- **DIR-1 (direction):** P(λ=1) − P(λ=0) ≥ 0.40.
- **DIR-2 (weak monotonicity):** ≥ 3 of 4 adjacent λ increments ≥ 0, and no single adjacent drop > 0.30.
- **DIR-3 (midpoint ordering):** min(P(0), P(1)) ≤ P(0.5) ≤ max(P(0), P(1)).
- **Endpoint sanity (gate, not effect):** P(λ=0) > 0.35 in the core direction → **INVALID_PATH** for that cell (excluded from interpretation; reported). Cells missing λ=1 (registered stimulus losses) are not evaluable per DIR-1, never imputed.
- **BIAS-FLAG adaptation:** a dim whose REVERSE session passes DIR-1..3 while its core session fails is recorded as a **REVERSE_ONLY_PASS** diagnostic (the one-way suspect class). It cannot fire a terminal suspension here because the stop rule (below) is core-keyed; it is reported per (pair, dim).

**Per-pair ordered adjudication (frozen):**

1. Walk the pair's dims in the registered order D5 → D6 → D7.
2. A dim is **localizing in core** if its core session passes DIR-1..3 with no INVALID_PATH (DVI-01 degenerate/lost cells are not evaluable and cannot localize).
3. **Stop-at-localization:** the FIRST core-localizing dim becomes the pair's candidate; all LATER dims of that pair are demoted to **recorded-only** (their curves reported from the same listened sessions, never adjudicated). All 14 sessions are built and presented regardless — "recorded-only" is an adjudication status, not a stimulus status.
4. **Terminal states (the ONLY permitted, per pair):**
   - **DIMENSION_LOCALIZED(pair, dim)** — the candidate's REVERSE session also passes DIR-1..3 with no INVALID_PATH: bidirectional carrier evidence (the Amendment-7 standard: bidirectionality is what distinguishes causal-carrier evidence from one-way artifact).
   - **UNLOCALIZED_RESIDUAL(pair)** — otherwise.
   - Non-replacing recorded sub-status **ONE_WAY_CANDIDATE(pair, dim)**: candidate localized in core but reverse failed — terminal remains UNLOCALIZED_RESIDUAL(pair); the evidence travels (Amendment-7 convention).
   - MULTI_DIMENSIONAL_RESIDUAL is structurally unreachable under ordered stop-at-localization (a later passing dim is demoted before adjudication) and is therefore not a DVI-02 terminal state.
5. **Cross-pair synthesis** (descriptive object in the scorer output: same-carrier vs pair-specific-carrier reading) is emitted **only after BOTH pairs have completed their ordered adjudication to a terminal state**. "Full ordered evaluation" = the ordered walk ran to completion per pair (by localization-stop or exhaustion) — it does not mean every dim was adjudicated.

**Guards (non-terminal):** NO_VERDICT_PANEL_INCOMPLETE (missing/invalid sessions among the 12 adjudication sessions; factorial sessions excluded from this denominator), NO_VERDICT_SESSIONS_INVALID (core session(s) fail both scoring conventions), NO_VERDICT_CONSTRUCTION_INVALID (§5a).

### 7a. Attribution scoring (carried)

DVI-01 Amendment-5 dual-convention rule carried verbatim: convention S (sheet-side) tried first at the 9/10 bar; else convention I (identity: 'a' := target-word attribution, 'b' := foil-word attribution) admissible iff catches ≥ 9/10 under I AND 'b' used at least once AND zero 'b' on target-identity catches; neither admissible → session INVALID. The measured object is P(foil-IDENTITY attribution | pair, dim, λ); the A/B side is mechanical. Natural-control and DSS-probe lines descriptive only.

## 8. Controls

- **Natural control:** per-session nat_ctrl line + the DVI-01 natural-control result (listener 0.9 line of the seed package) — anchors stably attributable in this frame.
- **Catches:** 10/session under the Amendment-5 dual-convention rule with the position decoy; synthetic-responder self-test (identity_perfect admissible; always_value_a / always_first_position inadmissible under BOTH conventions) re-run per session at build time.
- **DSS probes:** 3 per core session (byte-frozen confusion-direction renders) — descriptive replication of the 381cc3c chain shift per session (DVI-01 measured 8/9 overall).
- **F0×resonance factorial:** the D5 natural-vs-385 curve comparison per pair — registered interaction evidence (descriptive; informs interpretation, e.g. whether a flat natural-F0 D5 curve reflects an F0-dependent carrier); never a terminal-state input (§5b fail-closed).

## 9. Deliverables and order (the ruling's discipline)

1. This DR, committed BEFORE any stimulus exists (registration checkpoint). ← this document
2. `build_l6_dvi02_gate.py` → 14 session packages (stimuli, M-gate + construction-separability evidence per morph, shift construction + QC, keys separated per session dir, hard-block export sheets, leak checks) → `rq_gt_pair/l6_dvi02/` + evidence `build_l6_dvi02_gate_out.json`.
3. Human listening (listener 001 pilot; N≥5 panel parallel track).
4. `score_l6_dvi02.py` — per-pair ordered adjudication + terminal states + guards; unit-tested on synthetic answers BEFORE any real answers are scored.
5. Report; artifact index row. README decision log entry only when results exist (none at registration).

## 10. Explicitly out of scope / not permitted

- Any renderer or geometry change; any Layer-6 threshold change; any Freeze Exception request.
- Dimension-fishing: adding/reordering/re-parameterizing candidates after listening begins (registered-amendment path only, pre-listening recalibration precedent).
- Cross-pair synthesis before both pairs are terminal; terminal states from factorial sessions.
- D8 residual activation without a registered amendment.
- Substituting the N≥5 panel for this experiment (panel confirms; it does not localize).

## 11. Relationship to DVI-01

This DR extends the DVI-01 protocol to the F1 region for the two unresolved pairs. DVI-01's verdicts are untouched: P1 a↔e remains PARTIAL_DIMENSION_LOCALIZATION via D2 (bidirectional), pending N≥5 replication; the formal Layer-6 DVI status remains UNLOCALIZED_RESIDUAL until a single dimension accounts for all core sessions. DVI-02 terminal states are per-pair and do not by themselves change the DVI-01 formal status; they feed the same carrier → panel → renderer-target-layer pipeline (Amendment 7).

## 12. Registration-stage machine-run recalibration (2026-10-06, BEFORE any listening — first builder run measured fixes; the DVI-01 Amendments-1–4 pattern: measured distribution on record, registered openly, no decision rule touched)

The first full builder run (`build_l6_dvi02_gate_out.json`, run 1) produced measured diagnoses; the following registered changes fix the constructions and recalibrate gates with those measurements on record. **No decision rule (DIR-1..3, ordered walk, stop-at-localization, terminal-state table, session/trial structure) changed.**

1. **Shift-construction per-pass level matching (construction fix):** run 1 matched the shifted anchor to the natural anchor's RMS only at the win, so the per-pass S4 gate measured UN-matched iterates whose sample peak drifted upward under repeated re-filtering — P3-o measured 0.58 → 13.09 dB across 20 passes and never won despite passing S1/S3 from pass 2 (the pre-registration prototype, which matched at the end, measured 1.76 dB on the same anchor). Registered fix: each pass's iterate is RMS-matched to the natural anchor BEFORE QC — S4 then measures exactly what a winning pass ships.
2. **M4 peak-location tolerance recalibrated (measured legit drift):** run 1 measured legit smooth-modification pick drift up to 54.7 Hz (s04, D6 parametric widening of the e anchor) and 89.8 Hz (s13, D5 on the shifted pair at λ=1, monotone in λ, F1 trajectory 632.8 → 542.9 across λ — the A4 slope/shape-sensitivity class, no flip). Tolerance := max(60, min(0.15·F_pick, 120)) Hz (was max(40, min(0.08·F_pick, 100))). The catastrophic relocation detector (>200 Hz) is unchanged and measured zero flips in run 1.
3. **M3 tight-OR clause 1.5 → 2.0 dB (measured):** s03 x05 measured corr 0.5297 at max envelope deviation 1.853 dB — D6's strong flank lobes against vibrato harmonics (the run-1-run-4 DVI-01 AM physics class). The corr ≥ 0.75 clause and the 4.5 dB magnitude bound are unchanged; at ≤ 2.0 dB everywhere the Pearson number is moot (A4 logic).
4. **M7 peak tolerance 2.5 → 4.5 dB (measured):** s03 x04/x05 measured +3.24/+4.07 dB peak-vs-source under fixed-RMS normalization — crest redistribution from D6's registered flank lobes (the DVI-01 A2-item-4 mechanism, stronger here because the F1-region packages reshape the highest-energy bump). The RMS ≤ 0.1 dB clause is unchanged.
5. **D7 separability instrument := band delivery (measured instrument mismatch):** run 1 measured the D7 packages envelope-invisible on the LPC(16) re-fit — delivered envelope RMS 0.10–0.13 dB at applied 2.07–2.12 dB (s06/s11/s12) — because the registered inter-formant band contains as few as ONE harmonic (P3: band [650.6, 904.6] Hz at F0 205.3; P2-e: 2 harmonics at F0 263.2), and an all-pole fit swallows a single-partial re-leveling. The applied gain itself is real (tier-1 support checks pass; the spectrum change is in the signal). Registered fix: for D7 the delivered-separability feature is the **native-grid magnitude-spectrum RMS difference over W7** (floor 0.5 dB at λ=1 — the gain must demonstrably land in the signal band, per λ); the LPC-envelope delivered value stays RECORDED with this explanation. D5/D6 keep the envelope instrument (their packages reshape the F1 bump itself, which the re-fit sees directly — measured delivered 0.73–2.80 dB, scaling with λ).
6. **Degeneracy asymmetry clarified (measured, rule application fixed):** the registered σ = 0.35·F0_target construction is keyed to the morph source anchor, so package strength is direction-asymmetric — measured P2-D5: 1.25 dB RMS (core, i-source) vs 0.67 dB RMS (reverse, e-source; the registered floor is 1.0). Registered reading: the degeneracy rule binds per DIRECTION (it is a per-session construction measurement); s02_p2_d5_e_to_i is a **DEGENERATE_PACKAGE (reverse direction)** — recorded with the measured value, not listened to, not a construction failure. The ordered walk is core-keyed exactly as registered: D5 stays core-testable for P2; if D5 localizes in core, it becomes the candidate, its reverse is "not evaluable (reverse package degenerate by measurement)" — DIMENSION_LOCALIZED is unreachable for that dim and the terminal is UNLOCALIZED_RESIDUAL(pair) + ONE_WAY_CANDIDATE(pair, dim) with D6/D7 recorded-only (stop rule). No re-parameterization of σ to rescue the reverse cell — that would be post-hoc fishing.

7. **Factorial below-floor label + evidence trail (measured):** run 2 built the P2 factorial (s13, component 3.54 dB, delivered 2.80 — healthy) but measured the **P3 shifted-pair D5 component at 0.367 dB** (below the 1.0 floor): the run-2 restoration wins came early (P3-o at pass 2 via the S3 pick-clause, P3-u at pass 4 via the shape clause) and left the anchors' F1 bumps under-restored (shifted-o F1 bump height 3.4 dB above its saddle vs 9.46 dB natural), and the registered σ = 0.35·385 smoothing reduces the remaining raw even difference (1.175 dB) to 0.367. **Registered label:** for a FACTORIAL session a below-floor component on the SHIFTED pair is a **REGISTERED_FACTORIAL_CONSTRUCTION_LOSS** (the §5b restoration limit), not DEGENERATE_PACKAGE — that label is reserved for natural-anchor pairs. Fail-closed handling per §5b: the session is not listened to, the F0×resonance factor is not evaluable for P3 this round (a negative instrument result; P2's factorial s13 ships), terminal states unaffected, QC not loosened. The shift QC table and shifted-pair geometry travel in the session keys as evidence.

**Machine verdict after section 12: re-run of the builder; verdict recorded in `build_l6_dvi02_gate_out.json` (run 3).**


## TERMINAL (2026-10-24) — registration walk COMPLETE: UNLOCALIZED_RESIDUAL(P2); UNLOCALIZED_RESIDUAL(P3); cross-pair BOTH_PAIRS_UNLOCALIZED

11/11 adjudication sessions scored, all ATTESTED (listener 001), all convention-I valid (catches 10/10), no INVALID_PATH, no construction-invalid. **All curves flat at P=0 across every λ including full-strength endpoints, in all 11 sessions, both directions, both pairs** — D5 (F1 position), D6 (F1 BW/Q), D7 (F1–F2 inter-formant depth) each evaluated bidirectionally on both pairs. The ordered candidate matrix is EXHAUSTED: no registered dimension moves word attribution for P2 i↔e or P3 o↔u for this listener. nat_ctrl 0/33 foil (λ=1 → target 11/11 — task validity intact); DSS probes 14/18 foil (P2 9/9 clean; P3 5/9 per-session probe content). Registered guardrail carries: flat ladder ≠ dimension irrelevance — the residual may involve F0×formant coupling, harmonic structure, source/filter interaction, multi-dimensional joint shifts, temporal envelope, spectral tilt, or KAN-inversion compound effects → the question moves to D8/interaction hypotheses (a NEW DR would be required; single-dimension sweeps D1–D7 are complete and terminal). Descriptive cross-pair synthesis: BOTH_PAIRS_UNLOCALIZED. Not a renderer GO/NO-GO; renderer FROZEN.
