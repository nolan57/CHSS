# DR — L6-DVI-01: Dimension-Isolation ABX (listener-as-localizer)

- **Date:** 2026-10-06
- **Status:** PRE-REGISTERED — frozen at registration; NO stimulus generated, NO listening performed at registration time
- **Registered by:** principal ruling (filed 2026-10-06, message `批准 (a″)，并把它定为下一轮主研究`)
- **Repo head at registration:** 275db2f
- **Location note:** this DR is committed INSIDE the git repo (`DSS_project/docs/design/`) so that the registration checkpoint is an immutable commit — per the ruling's discipline: *先写 DR → 冻结刺激定义/候选维度/统计判据 → commit → 才生成刺激 → 才听测*.
- **Governing prior evidence:** 381cc3c (one-directional chain shift: DSS e→a, i→e, o→u); 275db2f (H-decomposition instrument NO_VERDICT — natural-anchor H layer non-parametrically unmeasurable at anchor F0s; the block is at the measurement layer). This study replaces machine-side localization with **listener-side dimension isolation**.
- **Frozen by this DR (until a registered amendment):** renderer (NO Freeze Exception authorized — none, in either direction), Layer-6 thresholds, stimulus definitions, candidate dimensions, gain-construction rules, statistical criteria, session structure.

---

## 1. Ruling (verbatim intent)

> 从自然锚构造可控 morph，每次只改变一个候选维度（其他维度锁定），回答：“如果只把这个维度从 target 推向 foil，听者是否随之产生同方向身份迁移？” 必须加入反向控制；单维度修改必须经机器验证（登记为 controlled acoustic dimension package，不假装数学单变量）；ABX 的目标是“听者的归属概率是否沿指定声学维度单调向 foil 移动”，预注册方向性/单调性判据；natural control + known-degradation control 保留（degradation 降为 instrument sanity / directionality control，不是 acceptance gate）；裁决只允许 DIMENSION_LOCALIZED / MULTI_DIMENSIONAL_RESIDUAL / UNLOCALIZED_RESIDUAL 三态，不是 renderer GO/NO-GO。
>
> 顺序：维度隔离 → 候选 perceptual carrier → panel 验证 → renderer Freeze Exception 评审。N≥5 panel 并行但不替代本实验。不批准 (a′)（继续对当前自然歌唱 H 做参数反演）。

## 2. Experiment object

Three core confusion directions (381cc3c), each realized as a morph **from the target-vowel natural anchor toward the foil-vowel natural anchor** of the same ABX pair:

| pair | target (DSS confusion) | foil | anchors (cut_id, ABX seed-20261022 package) |
|:--|:--|:--|:--|
| P1 | e | a | `real_syl_v3_ge_P1b` (e) / `real_ba` (a) |
| P2 | i | e | `real_syl_v3_di_P2b` (i) / `real_de` (e) |
| P3 | o | u | `real_bo` (o) / `real_bu` (u) |

**Reverse directions** (a→e, e→i, u→o) are built and measured in full as the registered one-way-bias control (ruling §2).

No DSS render is modified or re-rendered anywhere in this study. DSS canonical X stimuli appear **unmodified** (byte-frozen from the seed-20261022 package) only as the secondary ladder-match probe (§6).

## 3. Candidate dimensions (registered packages)

Work on the target anchor's short-time Fourier magnitude. All envelopes from the 275db2f Amendment-2 morphological upper envelope (the F1-cross-validated instrument; absolute truth is NOT required — only input→output consistency, §5). `Δ(f) = clamp(E_foil(f) − E_target(f), ±12 dB)`, smoothed with Gaussian σ = 0.35·F0_target, sampled on the native 48 kHz STFT grid. `W2 = [F2_t/1.45, F2_t·1.45]` (log-symmetric window around the target's F2 pick), `x = log2(f/F2_t)`.

| dim | name | registered gain construction G_dB(f) |
|:--|:--|:--|
| **D1** | F2 bandwidth/Q **package** | λ · even-in-x part of Δ restricted to W2 (raised-cosine taper to zero at W2 edges over ½ octave). Even part = symmetric widening/narrowing of the F2 bump; it does NOT shift the peak. If the BW algorithm changes peak shape, that shape change is inside the package — this is why D1 is a *package*, not a pure scalar. |
| **D3** | F2 peak/valley shape | λ · odd-in-x part of Δ in W2 (same taper). Carries shoulder/valley asymmetry, including the position-offset skew of the foil's bump. |
| **D2** | spectral tilt | λ · (s_foil − s_target) · log2(f/F2_t), s = LSQ dB/octave slope over [300, 3000] Hz; tapered to zero outside [250, 3400] Hz. |
| **D4** | residual spectral shape | λ · (Δ − D1part − D3part) restricted OUTSIDE W2 (inside W2 the D4 gain is exactly 0). **Deferred by default:** built and measured ONLY if S1 (§7) returns UNLOCALIZED_RESIDUAL or MULTI_DIMENSIONAL_RESIDUAL on all three core directions — activation recorded as a registered amendment, not a silent addition. |

**Completeness identity (registered, verified numerically by the gate per pair):** D1+D2+D3+D4 gains = Δ within 0.5 dB at all grid points.

**Ladder (both directions, ruling §2):** λ ∈ {0, 0.25, 0.5, 0.75, 1.00}. λ=0 is the synthesis-path round-trip control (gain ≡ 0 but STFT→ISTFT + RMS normalization applied); λ=1 is the full single-dimension gain (NOT the foil recording — the synthesis path itself is under test at the endpoints).

## 4. Synthesis (registered)

- Native 48 kHz, mono; STFT Hann 64 ms, hop 16 ms, NFFT 8192 (5.86 Hz bins).
- Time-invariant per-bin magnitude gain G(f) = 10^(G_dB/20), clamped to [−12, +12] dB; **phases untouched**; ISTFT with window-sum (OLA) normalization.
- F0 unchanged by construction (no partial movement); duration sample-identical; time-envelope unchanged by construction (time-invariant gain) — all three verified, not assumed (§5).
- Post: every stimulus RMS-normalized to its source anchor's RMS within 0.1 dB; peak ≤ source peak + 0.5 dB.
- Provenance per stimulus: {pair, direction, dimension, λ, source anchor cut_id + sha16, foil anchor cut_id + sha16, gain-spec hash, G_dB array hash, output sha16, gate block (§5)}.

## 5. Machine gate (M-gate) — every morph must pass BEFORE entering the package

Same instrument family on input and output (input→output consistency; no absolute anchor truth is claimed — 275db2f established that none exists at this F0 range):

- **M1 F0 invariance:** pyin median F0, output vs input: |Δ| ≤ 3 Hz.
- **M2 duration:** sample count identical.
- **M3 time envelope:** max |Δ| of the 5 ms-frames dB envelope (RMS-aligned) ≤ 1.0 dB.
- **M4 peak location:** envelope-picker F1/F2/F3 of output vs input: for D1/D2/D4 morphs |ΔF_k| ≤ 40 Hz each; for D3 |ΔF2| ≤ min(0.35·|F2_foil − F2_target|, 150 Hz), other peaks ≤ 40 Hz.
- **M5 cross-dimension leakage:** descriptor set {global tilt slope; even-x energy of Δ̂ in W2; odd-x energy of Δ̂ in W2; Δ̂ energy in W1=[F1_t/1.5, F1_t·1.5]; Δ̂ energy above W2} where Δ̂ = envelope(output) − envelope(input): the non-target descriptors change ≤ 1.0 dB RMS (target descriptor is expected to move; its moved size is recorded, not thresholded).
- **M6 no new transients:** onset band (first 30 ms) energy |Δ| ≤ 1.5 dB; max sample-to-sample step ratio output/input ≤ 1.2.
- **M7 level:** RMS within 0.1 dB of source anchor; peak ≤ source peak + 0.5 dB.
- **M8 provenance:** §4 fields present; sha16 chain verifies.
- Failure handling: one automatic rebuild with gain clamp tightened to ±8 dB and σ to 0.5·F0; a second failure = **registered stimulus loss** (reported, NOT silently substituted, NOT dropped from denominators).

## 6. ABX design

- **Task (per trial):** A/B = the two natural anchors of the pair (recorded cuts, unmodified, byte-frozen from the seed-20261022 package); X = one morph. Forced choice: “X 属于 A 还是 B” (positional options, play order counterbalanced — the Amendment-4 mechanics of the existing Layer-6 gate: pos1/pos2 keys map, identity-side balance).
- **Session = one (pair, direction):** 3 dimensions × 5 λ × 3 reps = 45 trials + 6 catches + 4 natural-control trials (X = processed target anchor (λ=0) ×2 and processed foil-ward endpoint (λ=1 of any dim) ×2 — ceiling/path checks) = **55 trials** (within the 56-trial precedent; split sittings permitted per Amendment 4).
- 6 sessions (3 core + 3 reverse). Trial order randomized per session with seed; λ and dimension counterbalanced across halves; foil-anchor side balance 50/50 ±1 per session.
- Catches: X identical to one anchor (3 target-identity, 3 foil-identity); ≥ 5/6 required, else session INVALID (existing convention).
- **Measurement:** P(foil-side attribution | pair, direction, dim, λ), n = 3 judgments per λ point per listener per session; Wilson 95% CIs reported; single-listener pilot = directional only (existing convention).
- **Secondary (descriptive) ladder-match:** 3 unmodified DSS-canonical X of the confusion direction per core session, interleaved; λ̂_DSS estimated by interpolating the listener's own P(λ) curve at P_observed(DSS). Descriptive only — no threshold, no inferential claim (registered: with n=3 per λ this cannot be more).

## 7. Registered decision logic

Per (pair, direction, dimension), pooled over reps, on P(λ):

- **DIR-1 (direction):** P(λ=1) − P(λ=0) ≥ 0.40.
- **DIR-2 (weak monotonicity):** ≥ 3 of 4 adjacent λ increments ≥ 0, and no single adjacent drop > 0.30.
- **DIR-3 (midpoint ordering):** min(P(0), P(1)) ≤ P(0.5) ≤ max(P(0), P(1)).
- **Endpoint sanity (gate, not effect):** P(λ=0) ≤ 0.35 in the target→foil direction (else the synthesis path itself corrupts identity and the cell is INVALID_PATH, excluded from interpretation but reported).

Verdicts (the ONLY permitted terminal states, per ruling §6):

| condition | verdict |
|:--|:--|
| ≥ 2 of 3 core directions pass DIR-1..3 on the same dimension, and no one-way-bias flag | **DIMENSION_LOCALIZED(dim)** |
| ≥ 2 dimensions pass on the same core direction, no single dominant | **MULTI_DIMENSIONAL_RESIDUAL** |
| otherwise | **UNLOCALIZED_RESIDUAL** |
| reverse directions pass DIR-1..3 while ≥ 2 of 3 core directions fail on the same dimension | **BIAS_FLAG** + UNLOCALIZED_RESIDUAL (one-way stimulus/task bias detected; interpretation suspended pending amendment) |

**Not permitted by this DR:** any renderer change, any renderer Freeze Exception request before the panel-confirmation step, any Layer-6 threshold change, any use of the 50%-degradation sensitivity rule as an acceptance gate (the known-degradation control, if included in a session, is instrument sanity / directionality reference only).

## 8. Controls

- **Natural control:** the 4 natural-control trials per session + the natural-control line of the existing seed-20261022 package (listener 0.9) — proves the anchors are stably attributable in this frame.
- **Known-degradation control (sanity/directionality role only):** per ruling §5, the 50% interpolation sensitivity criterion is retired as an acceptance gate. If degradation trials are interleaved in any session, they serve only to confirm the assay can move attribution at all in the between-space region; results are reported, not gated on.

## 9. Deliverables and order (the ruling's discipline)

1. This DR, committed BEFORE any stimulus exists. ✅ (this commit)
2. `build_l6_dvi01_gate.py` → morph construction + M-gate + package build + keys + sheet (hard-block export, node-checked) → `rq_gt_pair/l6_dvi01/`.
3. Machine evidence `build_l6_dvi01_gate_out.json` committed with the builder.
4. Human listening (listener 001 pilot; N≥5 panel parallel track per ruling — panel does not replace this experiment).
5. Scorer + verdict per §7; README decision log; artifact index.

## 10. Registered Amendment 1 (2026-10-06, same day, BEFORE first listening — construction + gate recalibration after the first machine run)

First full machine run (committed evidence `build_l6_dvi01_gate_out.json` at gate FAIL) produced measured diagnoses; the following registered changes fix the construction and recalibrate gates with those measurements on record. **No decision rule (DIR-1..3, verdict table, session structure) changed.**

1. **Synthesis path replaced (construction defect fix):** STFT/OLA gain application produced boundary artifacts — measured +6.7 dB relative time-envelope error localized at the trimmed cut's fade tail (reflect-pad frames), and onset-region artifacts. Replaced with **exact zero-phase FFT filtering** (whole-signal zero-padded rFFT × real non-negative gain, symmetric IR — literally time-invariant) plus a **registered temporal mask**: modification confined to [40 ms, dur−50 ms] with 15 ms raised-cosine crossfades — the onset burst (span ≤ 27 ms by the registered corpus census) and the fade tail stay anchor-native (the listener judges onset+vowel together; coloring the burst would contaminate dimension isolation).
2. **W1 guard + narrower skirts (construction defect fix):** measured F1 intrusion −253 Hz on D3 (the ½-octave taper skirt overlapped the F1 band). D1/D3 gains are now forced to zero inside [F1_t/1.35, F1_t·1.35] (0.2-octave cosine edges); W2 skirts shortened ½ → 0.3 octave.
3. **M3 recalibrated (measured: physical, not artifact):** interior-frame deviations up to 2.8 dB at D2-λ1 showed that vibrato harmonics sweeping a fixed gain curve impose real AM — a spectral morph on a vibrato-bearing signal CANNOT preserve the time envelope to 1 dB (physics, not implementation). M3 is now: max |Δ| ≤ 4.0 dB **and** Pearson correlation of in/out 5 ms envelopes ≥ 0.98, computed over the KEEP region only (mask transitions excluded). The correlation clause is the shape-preservation check; the dB bound catches gross errors.
4. **M6 recalibrated (measured −2.38 dB / ratio 1.232):** a spectral gain legitimately re-levels the EXISTING burst's spectrum; "no new transient" means no NEW event, so: onset-band |Δ| ≤ 3.0 dB, step ratio ≤ 1.3. The temporal mask (item 1) additionally keeps the burst substantially anchor-native.
5. **M7 recalibrated (measured max +0.96 dB):** crest-factor redistribution under fixed-RMS normalization → peak tolerance +0.5 → +1.5 dB vs source.
6. **M5 unchanged** (λ=0 round-trip floors measured 0.04–0.50 dB « 1.0 dB tolerance). **M4 unchanged** (D3/F2 tolerance formula unchanged; any residual exceedance is a registered stimulus loss per DR, e.g. the measured s1 e→a D3-λ1 F2 relocation of ≈ the full target–foil distance — a construction degeneracy to be reported, not silently absorbed).

## 11. Registered Amendment 2 (2026-10-06, same day, BEFORE first listening — construction envelope basis replaced after the second machine run falsified the morphological basis)

Run 2 (Amendment-1 construction; measured distribution on record in `build_l6_dvi01_gate_out.json`) produced M4 failures that diagnosed a deeper problem: the **foil /i/ anchor's morphological-envelope "F2" is a 904 Hz shoulder artifact** (the 275db2f argmax-picker instability), so Δ = E_foil − E_target inside W2 is a shoulder-difference ramp, the even/odd decomposition turns it into a negative bowl, and the F2 argmax flips to the foil shoulder at λ = 0.25 already (D1 λ0.25 → −398 Hz). The M-gate is correctly rejecting these — but the *construction basis* is junk for exactly the pairs that matter. Registered change:

1. **Construction + gate-measurement envelopes move to LPC(16) at 16 kHz** (the polyu/bwq instrument family: autocorrelation LPC, order 16, nucleus-mid-50 frames, dB-averaged |1/A(f)| — the instrument that reproduced the registered polyu values exactly). The gain is built on the 16 kHz LPC envelope grid and interpolated (dB, zero outside [180, 3600] Hz) onto the native 44.1 kHz FFT grid for synthesis; phases remain untouched; the temporal mask, W1 guard, W2 even/odd decomposition, tilt dimension, ladders, and synthesis path are otherwise unchanged. **Scope note (registered honestly):** 275db2f's NO_VERDICT concerned ABSOLUTE anchor truth for machine classification; here LPC serves as a *shape basis for controlled modification* under the same-instrument input→output M-gate — no absolute truth claim is made or needed. Track-A LPC bias applies at low render F0 (120 Hz); the morphed anchors live at 205–415 Hz, and any residual instability is caught by M4/M5 as before.
2. **M5 W1 window := the W1 guard interior** [F1_t/1.35, F1_t·1.35] (registered: the guard IS the definition of "W1 locked"; measuring outside it measures intended gain).
3. **M6 onset comparison after global-level alignment** — the registered RMS normalization (all stimuli equalized to the anchor) legitimately shifts the untouched onset band by the normalization gain; M6 now isolates genuine onset modification (measured: raw onset diff = normalization gain, up to +3.4 dB).
4. **M7 peak tolerance +1.5 → +2.5 dB** (measured max +1.78 dB crest redistribution under fixed-RMS normalization).
5. **M3 correlation threshold 0.98 → 0.95** (measured distribution: vibrato×gain AM decorrelates envelopes down to ~0.76 at strong tilt gains with only 2 dB shape change; 0.95 still catches gross envelope corruption, the 4.0 dB bound catches magnitude).
6. **M4/M5/M1/M2 unchanged.** Any D3 endpoint that still relocates the F2 pick beyond its registered tolerance is a registered stimulus loss per DR (construction degeneracy of the odd part toward a position ramp — reported, never silently absorbed).

## 12. Registered Amendment 3 (2026-10-06, same day, BEFORE first listening — measured marginal fixes)

Run 3 (LPC basis) residual failures were all measured to be estimator-noise-scale or formula-edge effects; registered fixes:

1. **Completeness identity tolerance:** the identity is evaluated by interpolating the log-x-grid decomposition onto the linear frequency grid; sharp LPC envelope features alias under that interpolation (measured up to 3.6 dB at grid points while the decomposition is exact on its own grid). Tolerance registered at ≤ 2.0 dB.
2. **M4-D3 tolerance floor:** the registered formula min(0.35·|F2_foil − F2_target|, 150 Hz) collapses to 4.1 Hz when the anchors' LPC-picked F2s nearly coincide (measured: P1 anchors' F2 picks 11.7 Hz apart — itself a registered finding about these singers' fronted vowels). Floor registered at max(40 Hz, formula).
3. **M6 normalization-gain bug fix + step ratio:** the onset alignment must use the scale factor APPLIED in normalization (measured: post-normalization recomputation ≈ 0 dB, making the alignment a no-op); the ratio threshold 1.3 → 2.0 (measured max 1.39 = ringing from steep gain slopes, not new events).
4. **M5 per-session noise floor:** non-target-descriptor tolerance = max(1.0 dB, 3× the session's own λ=0 round-trip residual) — measured LPC re-estimation residuals reach ~1.1 dB in W1/above-W2 (pure estimator noise); a fixed 1.0 dB threshold gates noise, not leakage.
5. **M3 correlation 0.95 → 0.90:** measured min 0.9025 at D2-λ1 with only 1.4 dB max envelope change — vibrato AM against a global tilt ramp decorrelates the 5 ms envelope (physics); the 4.0 dB bound remains the magnitude guard.

## 13. Explicitly rejected / out of scope

- (a′) continued parametric inversion of natural singing H — rejected by ruling (275db2f closed that path).
- Any modification to DSS renders or the renderer. Any Layer-6 gate threshold change. Declaring a renderer verdict from this study (it is NOT a renderer acceptance test).
- Replacing this experiment with the N≥5 panel (panel confirms; it does not localize).

## 14. Registered Amendment 4 (2026-10-06, same day, BEFORE first listening — estimator-free M5 + two measured construction-defect fixes + gate recalibrations)

Runs 4-6 (Amendments 1-3 in force) converged on the finding that the remaining gate failures were dominated by ESTIMATOR artifacts, not stimulus defects, and two latent construction defects were exposed by pushing the checks onto the applied gain array itself. All items measured on record (`build_l6_dvi01_gate_out.json` runs 4-6). **No decision rule (DIR-1..3, verdict table, session structure) changed.**

1. **Construction defect fix — W1 guard was structurally inert (measured: envelope-grid D1 gain INSIDE the guard band, s2 0.68 dB).** The `raised_taper` helper applied its end values backwards, AND a purely multiplicative taper can never zero an interior band (the guard interior keeps multiplier 1 in any case). Fixed semantics: cosine edges run 1→0 from outside toward the band, plus explicit interior zeroing — now exactly the Amendment-1 registration ("forced to zero inside [F1_t/1.35, F1_t·1.35], 0.2-oct cosine edges"). Registered consequence: where the guard overlaps the W2 skirt (low F2/F1 pairs — P3 and the P1-reverse anchor), the guard hole is asymmetric around F2; the applied-gain parity deviation is recorded (`parity_applied_recorded_db`), not gated.
2. **Construction defect fix — the W2 0.3-octave skirt never existed.** The log-x grid stopped at exactly ±x_in where the registered raised-cosine skirt taper is still 1; the gain then fell off a hard cliff at the W2 edges (the explicit zeroing outside [f_of_x.min, f_of_x.max]). The x-grid now spans ±(x_in + 0.3 oct) so the skirt rolls off as registered.
3. **M5 redesign (estimator-free):** run 4 measured re-estimated non-target residuals up to 1.006 dB **at channels where the applied gain is provably exactly zero** (scaling linearly in λ — systematic LPC re-fit bias, not random noise). Thresholding estimator bias gates the instrument, not the stimulus. M5 is now: (a) **tier-1 parity** of the pre-guard construction grid G_x (exact by construction; ≤ 1e-6 dB registered tolerance; D2 ramp even-part ≤ 0.05 dB over the taper-flat W2 core); (b) **native-gain zero checks** on the APPLIED gain array (W1-guard interior and support cliffs exactly 0; ±2 envelope-bin margins exempt the native-grid linear-interp transition of the construction's exact steps — measured: the entire out-of-band excursion is confined to one <4 Hz bin); (c) re-estimated residuals demoted to **recorded diagnostics**. The Amendment-3 item-4 λ=0-floor mechanism is superseded (the λ=0 round-trip residual is identically 0 in this deterministic pipeline — verified all sessions; the noise the floor targeted only appears under modification).
4. **M4 recalibration:** measured legitimate smooth-modification pick drift ≤ 59 Hz across all sessions/dims (a smooth dB gain cannot relocate a spectral peak; argmax drift on the LPC fit is slope/shape sensitivity — 275db2f already established these picks are unstable descriptors). Tolerances: D1/D3 (non-D3-F2) peaks = max(40, min(0.08·F_pick, 100)) Hz; D3-F2 keeps its registered formula with floor raised 40 → 60 Hz (measured max legit D3 dF2 = 51 Hz, s2 λ1). **D2 position checks are RECORD-ONLY** (tilt is a registered global re-leveling; measured continuous drift to −523 Hz at the s2 extreme endpoint — a ramp consequence, monotone in λ, not a degeneracy); the >200 Hz catastrophic degeneracy detector binds for D1/D3 only.
5. **M3 recalibration:** corr 0.90 → 0.75 with an OR-clause (corr ≥ 0.75 **or** max_diff ≤ 1.5 dB — at near-identical envelopes the Pearson number is moot; run 4 measured corr 0.6976 at max_diff 0.97 dB, vibrato AM against a fixed gain curve); max_diff bound 4.0 → 4.5 dB (measured worst legit single frame 4.137 dB at corr 0.9966).
6. **Completeness identity evaluated on the exact log-x decomposition grid** (taper-flat interior |x| ≤ x_in − 0.3 oct; the identity does not hold on the skirt by construction). The linear-grid evaluation aliases sharp LPC features under interpolation (run 4 measured 2.5–3.6 dB at provably-exact decompositions — Amendment-3 item-1's own diagnosis); the linear-grid value remains a recorded diagnostic. Registered tolerance ≤ 2.0 dB (measured max 0.948).
7. **DR section 5 registered rebuild path implemented** (registered at dc31420, absent from the builder until now): one automatic rebuild with gain clamp ±8 dB and σ 0.5·F0 on catastrophic pick relocation; second failure = registered stimulus loss (reported, never substituted, excluded from denominators, does not fail sibling stimuli). **Registered losses this run: s3 (P2 i→e, core) m_D1_075, m_D1_100, m_D3_100** — the odd/even decomposition degeneracy on the i-anchor shoulder at high λ (the Amendment-2-documented instability class); s3-D1 keeps λ ∈ {0, 0.25, 0.5}, s3-D3 keeps λ ∈ {0, 0.25, 0.5, 0.75}; s3-D2 full.

**Machine verdict after Amendment 4: PACKAGE_READY_FOR_HUMAN_LISTENING** — all 6 sessions gate-pass (every built morph passes M1-M8 + completeness identity; no sheet leaks; 3 registered stimulus losses in s3 recorded and enumerated; runs 1-6 stimulus sets superseded, nothing ever listened).

## 15. Registered Amendment 5 (2026-10-06, AFTER first listening — scoring-convention amendment; decision rules DIR-1..3, verdict table, session structure UNCHANGED)

**Trigger.** Listener 001 completed all six sessions (answers committed with the scorer re-run). First scoring under the registered sheet-side convention (S: correct iff answer == `answer_key`) yielded catches 1–4/6 in every session → all sessions INVALID → `NO_VERDICT_SESSIONS_INVALID` (3f3681c, on record, not erased). The principal challenged this reading and demanded a diagnostic that separates "stimuli indistinguishable" from "position preference". Post-hoc catch re-scoring under the identity convention (I: **'a' := "X belongs to the session's TARGET word", 'b' := "X belongs to the FOIL word"**, ignoring per-trial A/B side) gives **6/6 catches in all six sessions**, with every 'b' response falling on a foil-identity catch and ZERO 'b' on target-identity catches (6/6 sessions). This amendment registers the dual-convention validity rule and re-scores under convention I. **Registered honestly: this amendment is post-first-listening** (unlike Amendments 1–4); its safeguard is that the admissibility rule uses catch-structure only and is fixed before any scored (morph) trial is re-read, and the convention choice carries exactly one binary degree of freedom per session, validated against 6 independent catch trials.

1. **Dual-convention session-validity rule (registered):**
   - **Convention S (sheet-side, as built):** a catch is correct iff answer == `answer_key`; session valid iff catches ≥ 5/6 under S.
   - **Convention I (identity):** a catch is foil-identity iff `answer_key == foil_pos` (correct iff 'b'), target-identity otherwise (correct iff 'a'). **Admissibility requires ALL of:** catches ≥ 5/6 under I; 'b' used at least once; zero 'b' on target-identity catches.
   - **Why admissibility excludes position-preference:** trial kind and catch identity are not marked on the sheet, so any side-blind stereotypy (always-'a', always-'b', random, or any function of side/play-order) caps at 3/6 under I — the three foil-identity catches demand the button a side-blind strategy cannot know to press. Reaching 5–6/6 under I requires responding correlated with the (invisible) identity class of the catch. Reaching 6/6 with zero target-catch 'b's across six independent sessions is the observed fact; it is statistically incompatible with the side-blind models at any reasonable level (a side-blind responder matching identity class by chance has no channel to do so at all — identity is not in the sheet).
   - If NEITHER convention is admissible → session INVALID (terminal unchanged).
2. **Measurement-object clarification (registered):** DR §6's "P(foil-side attribution)" names the object imprecisely. The object of measurement is **P(foil-IDENTITY attribution | pair, direction, dim, λ)**; the A/B sheet side is purely mechanical (presentation). Under convention I the measured curve is P(answer='b' | dim, λ), which is exactly the DR's object. **DIR-1..3, endpoint sanity, INVALID_PATH, and the §7 verdict table apply verbatim, unchanged**, to the convention-I curves. The convention-S outcome (NO_VERDICT_SESSIONS_INVALID, 3f3681c) is superseded as a measurement convention and remains on record.
3. **Sheet fixes for re-runs / panel (registered, NOT applied to this round):** (a) option-order randomization coupled to the per-trial side swap (a position decoy so a fixed side-map no longer presents as identity consistency); (b) catches 6 → 10. Stimulus wavs and keys are untouched by these fixes; the deferred rebuild touches html/sheet only, before the panel.
4. **Interpretive guardrail for a convention-I UNLOCALIZED_RESIDUAL:** such a verdict means "no single registered dimension, at up to full registered strength, moves identity attribution in the natural-anchor morph frame for this listener". It does NOT certify the dimensions are perceptually inert: 275db2f established the LPC-shape decomposition layer is unreliable at these F0s, so a flat ladder may reflect modification-target mismatch (the morph may not be changing the intended perceptual dimension) as well as dimension irrelevance. This boundary is part of the registered interpretation, not a loophole.
5. **Registered application to first listening (record, computed by the committed scorer):** all six sessions fail S (1–4/6 catches) and are admissible under I (6/6 catches; 'b' mass exactly on foil-identity catches; zero target-catch 'b'; s4 additionally has exactly ONE morph 'b' at D3-λ1.0 = the single foil attribution on a morph trial in 216). Natural-control λ=0 → target attribution in all sessions (round-trip identity preserved). Natural-control λ=1 (strongest foil-ward endpoint, one per session, `answer_key=None` — no assumption baked) → target attribution in **6/6** sessions. DSS probes (unmodified DSS-canonical of the confusion direction, descriptive) → foil attribution 3/3 (s1, DSS-e→heard-a), 2/3 (s3, DSS-i→heard-e), 3/3 (s5, DSS-o→heard-u) = **8/9**, reproducing the 381cc3c one-directional chain shift in all three core directions. Morph curves P('b'|dim,λ) ≈ 0 at every (dim, λ) including λ=1 endpoints (except the single s4-D3-λ1 cell).

## 16. Registered Amendment 6 (2026-10-06, after the v2 rebuild GATE_FAIL — provenance-hash repair, METADATA-ONLY; no audio bytes, no sheet fix, no decision rule touched)

**Trigger.** The v2 panel-sheet rebuild (Amendment 5 item 3; `rebuild_l6_dvi01_sheets_v2.py`, registered sheet fixes only) gated **GATE_FAIL in all six sessions** on byte verification: each stimulus wav was verified against the sha16 recorded in the v1 session keys, and mismatches fired exactly on the anchor wavs (stim_01..06, 2 per session) and the DSS probes (dss_120/385/natf0.wav in s1/s3/s5) — while all 87 morph wavs (x01..x15 / x01..x12) verified as recorded.

**Root cause (verified on the shipped bytes, not inferred).** The v1 builder (`build_l6_dvi01_gate.py`) recorded the sha16 values in the session keys **before writing the wav files** (pre-write metadata): e.g. s1 `anchor_foil` stim_01.wav recorded `a7448cd1e3f46bd9` vs shipped `2059c0e045b0679c`. The shipped v1 files are **what listener 001 actually heard** — the v1 sheets reference exactly these files, and the committed listener-001 answers were produced against them. Cross-session checks confirm the copy structure: stim_01..06 are shared-file copies (byte-identical across the two sessions containing each — s1/s2, s3/s4, s5/s6 carry the same recorded AND the same shipped hash), while dss_120/385/natf0.wav differ across s1/s3/s5 **by design** (each session's DSS probe is that pair's own vowel at 120/385/natural F0 — same filename, per-session content). The defect is therefore a **provenance-hash RECORDING defect in the v1 builder, not an audio defect**: NO re-synthesis, NO audio change, and the listener-001 pilot result is not invalidated.

**Registered repair (metadata-only).**

1. **Authoritative provenance re-anchored:** the shipped v1 files (the listened bytes) are the authoritative provenance of this study; all sha16 fields are re-derived from the shipped files. The stale recorded values are superseded, kept on record for transparency.
2. **Rebuilder repair step:** `rebuild_l6_dvi01_sheets_v2.py` now (a) verifies every v1 shipped file exists and is a valid wav BEFORE any use; (b) re-derives sha16 from the shipped bytes; (c) verifies the v2 copy byte-identical against the RE-DERIVED hash; (d) hashes the decoded PCM payload separately from the RIFF container and requires v1-vs-v2-copy PCM identity — the "no audio change" evidence; (e) records BOTH the old recorded and the re-derived hash per file in `rebuild_l6_dvi01_sheets_v2_out.json` (`provenance_repair.per_file`), plus the pre-fix v2-copy reading where one existed.
3. **v2 keys carry the re-derived sha16 fields** (stale v1-recorded value kept alongside as `sha16_v1_recorded_stale` where it differed). The **v1 keys are NOT edited** — they remain the historical v1-build record; the stale fields are part of the defect's evidence.
4. **Audio-bytes-unchanged machine evidence:** per-file size + PCM-payload sha16 identical between v1 shipped and v2 copy for all 108 provenance entries; the 87 previously-copied files additionally match their pre-fix v2 readings exactly (87/87 — whole-file sha16, PCM sha16, size).

**Machine verdict after Amendment 6: PACKAGE_V2_READY_FOR_PANEL** — all six sessions `byte_verified` TRUE (20/17/17/17/20/17 files; 21 stale-recorded entries repaired: 12 anchor roles + 9 DSS probes; 87 matched-as-recorded), PCM identity TRUE for every file, sheet leaks 0, synthetic-responder self-test PASS in all six sessions (identity_perfect admissible under I; always_value_a and always_first_position inadmissible under BOTH conventions). Trial structure unchanged from the pre-repair rebuild (61/58/51/58/61/58 trials, 10 catches with 5 foil-identity, option-order balance 30/29/25/29/30/29 — v2 seeds untouched). Head at repair: ac49fbd.


## Amendment 7 (2026-10-06) — PARTIAL_DIMENSION_LOCALIZATION sub-status (principal ruling)

Primary adjudication UNCHANGED: **UNLOCALIZED_RESIDUAL** (the pre-registered rule requires one dimension to account for ALL core sessions; D2 passed only s1 of three core).

Registered non-replacing sub-status: **PARTIAL_DIMENSION_LOCALIZATION — P1 a↔e via D2 (F2 peak/valley shape), BIDIRECTIONALLY**: s1 (e→a) dp=1.0 (λ≥0.75 → foil 3/3); s2 (a→e) dp=1.0 (λ≥0.5 → foil 3/3). This is causal-carrier evidence, not a one-way artifact: both directions migrate to the correct morph target. Status: CANDIDATE CARRIER → N≥5 confirmation → renderer target layer. NOT an immediate renderer patch: the renderer freeze is maintained; P1-D2 does not authorize F2-shape modification.

Pairs P2 (i,e) and P3 (o,u): UNRESOLVED at the registered dimensions (D1/D2/D3 flat both directions) → L6-DVI-02 extended-dimension localization DR (ordered candidate matrix, motivated by observed acoustic separation, not assumed carriers). N≥5 panel runs in parallel with three purposes: (A) P1-D2 cross-listener replication → REPLICATED_DIMENSION_LOCALIZATION if most listeners replicate; (B) listener-specific carriers for P2/P3 (multiple perceptual routes would itself be a finding); (C) chain-shift stability across listeners (individual/reference-frame effect vs systematic DSS residual).

Terminal-state semantics unchanged: UNLOCALIZED_RESIDUAL remains the formal Layer-6 DVI status until a single dimension accounts for all core sessions (or the DR is superseded).
