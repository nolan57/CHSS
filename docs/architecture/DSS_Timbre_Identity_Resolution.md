# DSS Timbre Identity Resolution — Whose Voice Does DSS Output, and How Is Timbre Controlled?

**Status:** INFORMATIONAL ANALYSIS — consolidates already-adopted authorities (v3.0 architecture, v4.0 plan, Route-B decision record rev 2.11, improvement guidance, competitive analysis) into one answer; adopts nothing new. Where the reconciled third-party opinion conflicts with the authority chain, the authority chain governs.
**Date:** 2026-09-29 · **Trigger:** the principal's question *"DSS 输出的是谁的音色？是通过人的调教来输出所需的音色吗？"* plus a third-party analysis combining the competitive analysis report, v3.0, and the v4.0 WBS.
**Companion docs:** `docs/architecture/DSS_vs_DDSP-SVC_Competitive_Analysis.md` (§4 B4), `docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md`, `docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md` (rev 2.11).

---

## 0. One-line answers

1. **Whose timbre today:** a **population-average physical instrument** — the frozen v6 LF glottal source + the frozen Zbio physiological space (EGG-supervised on 19 AVID speakers) + singer-average tract geometry (Stage-2 shared core, mean singer embedding for unseen singers). It is not any specific real singer, and no singer-identity input exists anywhere in the current inference chain.
2. **Can a human tune it:** **yes on *how it sings* (performance physiology), no on *who is singing* (identity)** — by design. Zbio intervention and HIL feedback adjust breathiness/tension/resonance posture (mechanisms exist and are validated); converting the voice into a *specific target singer* is deliberately routed through **training, not runtime injection** (decision D3): B-b-06 target-singer data first, then the B-b-05 per-singer adapter. Neither is built yet; both are registered next steps.

---

## 1. As-built: what determines the current output voice

| Component | Role in timbre | State | Evidence |
|:--|:--|:--|:--|
| v6 LF glottal source | source-spectrum identity ("the larynx") | frozen; v4.0 keeps it ("Source remains the verified v6 LF glottal model", `docs/design/DSS_Architecture_v4.0_Plan.md:183`); A6 authority chart maps larynx→Ra/Rk, tension→F2 position | v3.0→v4.0 baselines |
| Zbio 32-D (4×8-D) | *performance* physiology (how this phrase is sung), produced from the 6-D control stream via frozen M5 | frozen v1.1, sha256_16 `7fbbc64d3ae38b54`; EGG-supervised on 19 AVID speakers | M5.5-10 freeze; v4.0 `:22,:146` |
| Stage-2 shared phoneme→geometry core | tract shape (formants) | trained on the merged REAL-geometry corpus (94 singers / 28,892 windows); **unseen singers render with the mean trained embedding** = singer-average tract; singer-independence CONFIRMED (D5, holdout qg-L1 0.00384 vs train 0.00393) | README 2026-09-30; `gate_holdout.json` |
| L4 flow residual | micro-texture only | A12 hard bound α ≤ 0.3 — structurally cannot carry a different singer's timbre (B-a falsified at capacity) | B-b-02 report |

**"Average voice", stated precisely:** the 94-singer corpus averaged the *geometry map* (tract behavior), not the glottal identity — the larynx side is a single fixed physical model whose physiological range is spanned by Zbio (trained on AVID's 19 speakers). No speaker/singer embedding exists in the main-path conditioning: flow-M6 conditions on Zbio ⊕ 6-D ⊕ PHN_DIM=58 phoneme seam only; the known `flow_dataset_v41.py` gender hardcode is explicitly deferred "until the per-singer adapter is built" (decision record `:107`).

---

## 2. The three timbre-control layers (design → build status)

### Layer 1 — Automatic timbre acquisition from a target singer's vocals (the "whose voice" layer)

- **Vision:** v3.0 §1.1 — the user provides "a target singer's dry vocal recording (as the timbral and stylistic reference)" (v3.0 `:16`).
- **v4.0 machinery:** the V4.2 "Bio Inversion & Joint FT" phase (v4.0 `:265`): KAN audio→geometry inversion (A1/A2), Zbio-subspace projection under the A_bio causal mask (A3), FDTD re-validation (A4/B1), EGG anchoring (B2), joint graph (C1).
- **As-built status (supersedes the plan-time estimates):** A1 **29/29** (LSD 1.440 dB, 2026-09-16), A2 **16/16** (oracle-relative calibration), A3 **19/19** (intervention parity Spearman 0.997/0.998), A4 **12/12** (`--invert` chip, invert MAE 1.435 cm²), B1 **20/20** (755/800 validated labels), B2 closure MAE 3.42% < 5%, C1 **28/28** — all closed 2026-09-16/17. The inversion machinery was then **re-targeted at real sung audio** (improvement path ①): real-geometry corpus built (pilot 8/8 on 2026-09-27; full OpenCPOP 7/8 + OpenSinger 8/8 on 2026-09-29) and the shared core trained with D5 confirmed (2026-09-30).
- **The critical architectural constraint the third party missed:** at *generation time* there is **no reference-audio slot** — Route-B decision **D3** (decision record `:47,:57`): reference-input zero-shot (SoVITS-class) is **REJECTED**; *"singer identity must be **trained** (per-singer adapter), never injected at runtime"* (rationale: the A17 causal pipeline has no L3 reference slot; V4.1-08 showed condition vectors are the weak link). So the correct one-sentence statement of Layer 1 is: **target-singer dry vocals → (offline) KAN inversion + alignment → per-singer adapter training (B-b-05) → the engine then sings in that timbre** — the reference audio feeds *training/supervision*, never inference.
- **Ordering constraint (B4 in the decision record `:94`):** **B-b-06 target-singer data FIRST** (dry vocal + lyrics + forced alignment + 6-D), **then B-b-05 adapter**; "B-b-05 NOT claimable before B-b-06". B-b-06 is an external acquisition prerequisite — it is the binding blocker for target-singer timbre.

### Layer 2 — Interactive human tuning (HIL)

- v3.0 §9: structured feedback → Zbio subspace adjustment ("Too much breath on this note" → decrease Z_airflow turbulence; "Tone not bright enough" → adjust Z_resonance formants; v3.0 `:701-711`). v4.0 keeps the loop (`:100,:118`) and gates it: **V4.2-09: NL feedback → Zbio adjustment → expected perceptual change, ≥ 85% agreement** (v4.0 `:307`).
- **Status:** HIL-01 `feedback_mapper` is implemented (eligible to activate since the Zbio freeze); the ≥85% re-validation gate has **not been run**. This layer adjusts *performance* dimensions; it is not a singer-identity converter.

### Layer 3 — Direct Zbio subspace intervention (developer/advanced use)

- Four independently intervenable 8-D subspaces (Z_glottal / Z_airflow / Z_resonance / Z_expression), with the v3.0 Test-4 contract (Z_glottal +10% ⇒ closure ↑, harmonics strengthen, no pitch collapse; v3.0 `:542-544`).
- **Status: usable today.** A3 validated intervention direction-parity vs the frozen oracle; A17 guarantees same controls + same Zbio + same seed ⇒ bit-identical output, so tuning is reproducible. Effective range = performance physiology within the AVID-anchored space; it cannot step outside that space to a new singer's anatomy.

---

## 3. Reconciliation of the third-party analysis (claim → verdict)

| # | Third-party claim | Verdict | Grounds |
|:--|:--|:--|:--|
| 1 | "Now: an average timbre learned from 94 singers, not any specific singer" | **Correct in conclusion, imprecise in mechanism** | The 94-singer corpus averaged the *geometry* (tract) map; the glottal/source identity is a single frozen physical model (v6 LF + Zbio trained on AVID 19). "Average voice" = fixed source physiology + singer-average tract (§1). |
| 2 | v3.0 §6.3.1 says the AdaLN style/speaker conditioning "is not built yet" | **Quote partly fabricated / status stale** | The AdaLN *design* text exists (v3.0 `:378`), but the sentence "This is not built yet" **does not appear in v3.0**; implementing AdaLN conditioning is a v3.0 *roadmap item* (`:769`). In any case the design was **superseded**: the built conditioning is Zbio ⊕ 6-D FiLM in flow-M6 (+ the PHN_DIM=58 phoneme seam). No speaker embedding in the main path. |
| 3 | "Path A: reference vocal → KAN inversion → Zbio → engine → that singer's timbre, at generation time" | **Wrong at runtime — violates D3** | Reference audio is training-side only (corpus/supervision/adapter); the A17 causal pipeline has no inference-time reference slot. The trained route is B-b-06 → B-b-05 (decision record `:57,:94`). |
| 4 | V4.2 is future work (~8–10 weeks + ~250 GPU-h); A1 is "SYNTHETIC L0, implementation correctness only" | **Outdated — superseded by execution** | The L0/L1 labels were plan-time evidence-ladder positions (v4.0 `:155-158`). Executed reality: A1 29/29 with FDTD-anchored LSD 1.440 dB (L1 PROXY), A2/A3/A4/B1/B2/C1 all closed 2026-09-16/17; the inversion was then re-targeted at real sung audio and the real-geometry core trained (D5 confirmed 2026-09-30). The ~250 GPU-h figure described the *original* V4.2 joint-FT scope; the no-phoneme C2 route was SUSPENDED (2026-09-22) in favor of Route-B. |
| 5 | "Validated only on synthetic/proxy data, not yet proven on real singers" | **Direction right, severity outdated — and now has a sharper successor** | Real-singing inversion **has** been run at corpus scale (94 singers / 28,892 windows). What remains honestly open: (a) absolute envelope matching is ill-posed (~5 dB model-family gap) so only formant positions are matched; (b) **P-c physics gate FAIL (2026-09-30)**: predicted-vs-reference FDTD band-LSD 11.03 dB — control-point L1 regression drifts in acoustic space; decision menu registered (formant-space loss retrain / 10-D articulator targets / accept-and-record); (c) /e/\|/o/ F2 non-separable at high f0; (d) no real-audio front-end for the A3 projection ladder position L2 yet. |
| 6 | Watch milestones "C6 full-chain naturalness" and "D1 HIL re-validation" | **Correct in spirit; renumbered** | They are **V4.2-05** (full-chain MOS > 3.5, ≥ +0.5 vs V4.1, 95% CI > 0) and **V4.2-09** (HIL ≥ 85%). On the *current* main line the binding sequence for timbre is: **B-b-06 acquisition → B-b-05 adapter → F4 listening test / path ⑦ / V4.2-05 / V4.2-09** (plus the P-c acoustic-loss decision). |
| 7 | DDSP-SVC contrast ("proven per-singer workflow vs DSS not built") | **Confirmed** | Already registered as borrow candidate **B4** in the competitive analysis: B-b-05 should aim to beat the ~1,000-clip / consumer-GPU bar, since the physics core is shared and frozen (adaptation moves identity in Zbio/source space only). |

---

## 4. The authoritative path to target-singer timbre (consolidated — nothing new adopted)

1. **B-b-06 — target-singer data acquisition** (dry vocal + pinyin lyrics + forced alignment + 6-D). External prerequisite; the only hard blocker. Parallel-track per the decision record `:94`.
2. **B-b-05 — per-singer adapter** on the Zbio/source side; physics and the shared geometry core stay frozen (D5 confirmed transfer). Scope it against the **B4 bar** (beat DDSP-SVC's data/compute cost; quotable head-to-head number).
3. **P-c acoustic-space decision** (registered menu ①formant-loss retrain ②articulator-target ③accept-and-record) — needed so per-singer geometry is acoustically faithful, not just control-point-accurate.
4. **Perceptual closure of the timbre claim:** F4 listening test (never executed), improvement path ⑦ intelligibility gate, V4.2-05 full-chain MOS, V4.2-09 HIL ≥ 85%.
5. **Bandwidth/timbre-fidelity lever:** G15 rendering layer / 44.1 kHz (competitive-analysis candidate B3; A12-scope decision pending) — affects perceived timbre quality, orthogonal to identity.

**Standing constraints that any timbre work must respect:** D3 (trained, never runtime-injected identity); A12 (α ≤ 0.3 — residual cannot carry identity); A9 (timbre is fixed inside the generator, not by post-filtering); frozen Zbio `7fbbc64d3ae38b54` (adaptation = adapter on top, not retrain); D6 geometry contract (19-node → 44-seg unchanged).

---

## 5. Sources

**Internal:** `docs/architecture/DSS_Architecture_v3.0.md` (§1.1 vision `:16`; AdaLN design `:378`, roadmap `:769`; §9 HIL `:701-733`; Test 4 `:542-544`); `docs/design/DSS_Architecture_v4.0_Plan.md` (layer table `:22-24`; input diagram `:60-105`; LF source kept `:183`; evidence ladder `:155-158`; V4.2 phase `:265`; gates V4.2-05 `:303`, V4.2-09 `:307`); `docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md` (option C rejected `:47`; D3 `:57`; D5 `:60,:105`; B4 ordering `:94`; speaker-handling deferral `:107`); `docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md`; `docs/architecture/DSS_vs_DDSP-SVC_Competitive_Analysis.md` (§4 B4, §5.2); README decision log 2026-09-16→09-30 (V4.2 A/B/C closures, Stage-2 real-geometry chain, D5 resolution, P-c FAIL).

**Third-party opinion:** principal-provided analysis (2026-09-29) combining the competitive analysis, v3.0, and the v4.0 WBS — reconciled claim-by-claim in §3.
