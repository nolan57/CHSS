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

## 10. Explicitly rejected / out of scope

- (a′) continued parametric inversion of natural singing H — rejected by ruling (275db2f closed that path).
- Any modification to DSS renders or the renderer. Any Layer-6 gate threshold change. Declaring a renderer verdict from this study (it is NOT a renderer acceptance test).
- Replacing this experiment with the N≥5 panel (panel confirms; it does not localize).
