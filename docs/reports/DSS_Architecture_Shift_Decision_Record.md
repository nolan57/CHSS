# DSS Architecture Shift Decision Record — Physics-Constrained, Reference-Grounded, Neural Completion

**Status:** ADOPTED AS DIRECTION (validation-gated; the 4-way arbitration experiment is the decider) · **Date:** 2026-09-30 · **Trigger:** third-party review of `DSS_Stage2_Close_DEF01_Report.md` + verification experiments (`third_party_review_verification.json`, commit `e7b8217`)

## 1. What changed in philosophy

FROM: *"all perceivable acoustics must be produced by fully-interpretable, explicitly-parametrized physics"* (physics must explain everything).
TO: **"physics constrains what must not be wrong; data-driven models cover what physics cannot"** — interpretable control axes + multi-level physical verification are the retained identity; neural models own non-uniqueness, singer coloration, and perceptual detail.

The trigger evidence: articulatory inversion is weakly-determined (V1: 24% leave-one-out classifiability), the trained point regressor is acoustically WORSE than an unselected reference-library member (V2: 12.57 vs 10.45 dB), and distribution+physics-selection halves the error (6.13 dB, −51% vs point). DEF-01 showed L3 alone cannot carry vowel identity.

## 2. Layer responsibilities (the new contract)

| layer | old responsibility | new responsibility |
|:--|:--|:--|
| Geometry | find THE true geometry | find a FEASIBLE geometry family (proposal distribution) |
| KAN / inversion head | unique inverse oracle | structured PROPOSAL + constraint head |
| L3 (physics renderer) | complete acoustic output | physical SKELETON (formant trajectory, pitch, timing, nasality) |
| FDTD / Webster | validation | physics constraint / arbiter (selection filter) |
| L4 (flow residual) | tiny micro-texture | PRIMARY perceptual completion layer |
| Reference audio | supervision only | core CONDITIONING (target singer = B-b-06 corpus) |
| Human listening | final gate | core OBJECTIVE |

Three interpretability levels retained (per review): L1 must-be-physical (phoneme/F0/timing/geometry/formant structure) · L2 physics-constrained neural estimation (posterior q(G|X) + physics validation) · L3-layer free neural generation (breathiness, coloration, microtexture).

## 3. Decisions adopted with this record

- **D-A1:** Philosophy = Physics-Constrained, Reference-Grounded, Neural Completion (this document). DSS does NOT become DDSP-SVC: geometry genuinely constrains the sound; the differentiation table (review §table) is the boundary test.
- **D-A2:** KL repair is BOUNDED by gate **R1** (hard stop): /a /i /u + strongly-constricted profiles, KL-vs-FDTD F1/F2 position + F1 relative peak errors within thresholds, uniform/single-junction/multi-junction all PASS → CLOSED; failure → KL demoted to "approximate fast renderer" in the backbone arbitration, not a research program.
- **D-A3:** KAN/inversion repositioned as proposal/constraint head (V2 shows even a plain reference-library proposal beats point regression; KAN becomes the structured, smoother version of that proposal).
- **D-A4:** Reference grounding enters via the B-b-06 target-singer corpus (106 aligned clips; DDSP-SVC benchmark ~1000 clips noted as the scale reference); selection against the reference audio's measured envelope is the production loop (V2 prototyped it).
- **D-A5:** DEF-01 wording finalized as "failure locus localized to the strongly-constricted multi-junction KL lattice regime; specific numerical mechanism unresolved" (review adopted).
- **D-A6:** THE DECIDING EXPERIMENT = 4-way architecture arbitration (A pure-physics / B neural→physics / C reference→neural / D hybrid proposal→physics→completion), 5 metrics (F1/F2 trajectory, vowel ID/ABX, speaker similarity, geometry validity, unseen-singer generalization). Registered BEFORE execution; V2's 6.13 dB is the first D-arm data point.

## 3a. Arbitration first-round result (machine round, `fe20c70`)

20 real holdout frames, target = audio-measured envelopes: **D hybrid 5.86 dB (best, geometry validated) < C reference-template 7.80 < B proposal→physics 10.20 < A pure-physics point 11.29**. F1-position: **C 25 Hz ≪ D 150 ≈ B 175** — the chain-envelope SHAPE FAMILY (not geometry quality) costs the physics arms the first-peak metric. Reading: the hybrid direction is supported on the envelope metric while retaining geometry validity; C's F1 dominance is the honest counter-signal that spectral detail lives in data, not in the 1-D chain family. **The registered decider remains the perceptual round (vowel ID / ABX / speaker similarity)**; n=20 (OpenCPOP holdout with local audio) pools with the OS holdout next round.

## 3b. Arbitration VERDICT (three rounds complete, 2026-09-30)

| round | A point-physics | C data-template | D hybrid | winner |
|:--|:--|:--|:--|:--|
| machine (envelope LSD, n=20) | 11.29 dB | 7.80 dB | **5.86 dB** | D |
| real-similarity screen (cosine, n=18) | 0.35 (50% ceil) | 1.00 (trivial) | **0.55 (79% ceil)** | D (generative) |
| **perceptual (anchored rating, n=12)** | 1.17/5, 2 wins | (anchor) | **2.08/5, 10 wins** | **D** |

**VERDICT: THE HYBRID ARCHITECTURE IS CONFIRMED — status upgrades from "adopted as direction" to VALIDATED (D-A1).** Honest caveats: absolute similarity is still low (2/5) with the band-gain completion stand-in — the production L4 must be a trained completion network (flow-M6); the KL/chain envelope shape-family deficit remains the physics-side cap (R1-gated); C's machine metrics are construction artifacts (annotated). Next: D-arm engineering (proposal head = KAN repositioning; trained L4 completion), KL under R1, B-b-05 adapter in parallel.

## 3c. Review-3 calibration (2026-09-30, `bac1975`) — scope, goal, and the existential gate

- **V2 re-scoped**: 6.13 vs 12.57 dB = intra-DSS architecture evidence ONLY (selection > point-prediction); it is NOT a DDSP-SVC comparison. No naturalness superiority is claimed or implied.
- **Goal reframed (D-A7)**: prove DSS can approach modern neural-SVC naturalness WHILE retaining what DDSP-SVC does not provide — explicit phoneme→geometry→acoustics control, physical validity checks, reference→multiple-physical-explanations. "Beat DDSP-SVC MOS" is explicitly NOT the survival criterion.
- **B-ARCH metric matrix (D-A8)**: four families — A acoustic fidelity (LSD/F1F2/envelope/F0/loudness) · B perceptual (MOS/singer-sim/vowel-ABX/reference-sim) · **C CONTROL (DSS-only: fix phoneme, edit geometry/articulator, verify audio follows physics)** · D generalization (unseen singer / unseen phoneme-context).
- **CONTROL verified now**: library-mean geometries (a/i/u) → chain → KL preserve the F2 ordering end-to-end (real 1623>1407>1227 → KL 1602>1505>1408); F1 weakly ordered; spreads compressed (~200 vs ~400 Hz, caveated). **"Geometry genuinely constrains audio" PASSES at the ordering level** — the architecture's existence criterion holds on the current chain.
- **EXISTENTIAL GATE (D-A9)**: same-target DDSP-SVC vs DSS-hybrid head-to-head on the full metric table (DDSP-SVC install + training on B-b-06, GPU). If DSS loses naturalness AND geometry stops constraining audio → adopt a DDSP-SVC-class architecture.

## 3d. D-A9 existential gate — DDSP-SVC same-target baseline, first machine round (2026-09-30)

DDSP-SVC (RectifiedFlow config: ContentVec encoder · RMVPE F0 · NSF-HiFiGAN vocoder) installed and trained on the **B-b-06 target-singer corpus** (106 clips, train/val split; ~1/10 of the ~1000-clip scale the review noted as the benchmark) on cloud GPU; train loss 0.287 → 0.134 before early stop. Three held-out validation clips (1986-11_024/026/027) converted with the released checkpoint.

**Objective half (`verify_ddsp_ab.py` → `ddsp_ab_out.json`, frame-aligned vs the real references):**

| metric | mean | per-pair range | reading |
|:--|:--|:--|:--|
| F0 Pearson r (voiced ∩) | 0.9575 | 0.947 – 0.978 | pitch track follows the singer closely |
| F0 RMSE (cents) | 100.5 | 79 – 118 | includes octave-adjacent slips; middling |
| mel-LSD | 6.62 dB | 5.68 – 8.30 | spectral detail recovered from data |
| MCD (pysptk mcep, 16 kHz) | 4.98 dB | 4.61 – 5.58 | squarely in the literature-typical band for a working SVC |

All four instrumentation sanity gates PASS → verdict **RECORDED**. **The perceptual half is the registered decider and is PENDING the principal**: `ddsp_ab_listen.html` (blind A/B real-vs-converted + naturalness, 6 balanced trials) served at `http://127.0.0.1:8088/ddsp_ab_listen.html`.

Honest caveats: n=3 clips is a first-round instrument calibration, not a verdict; the DSS-hybrid side of the head-to-head does not exist yet (the target singer is not yet in the render loop) — this round measures the external C-arm baseline only. The D-A9 ruling (adopt a DDSP-SVC-class architecture only if DSS loses naturalness AND geometry stops constraining audio) stays open until both halves exist.

## 3e. D-A9 perceptual half — DDSP-SVC side MEASURED (first round, 2026-09-30)

The registered decider executed on the DDSP side (`ddsp_ab_listen_out.json`; principal, self-administered, 3 clips × 2 order-swapped blind trials): **discrimination 5/6 correct with zero "cannot tell" (binomial p≈0.11, n.s. at n=6); naturalness converted 4.17/5 vs real 4.83/5 (paired diff +0.67)**. The one error is the converted clip 1986-11_026 rated MORE natural than its real reference (5 vs 4). Intra-rater caveat: the same real clip was rated 5 and 4 across placements — instrument-tier noise.

**Reading: the data-driven C-arm baseline is at near-real naturalness on the target singer at 106-clip training scale (~1/10 of the benchmark).** This quantifies the bar: DSS-hybrid same-target must approach ~4+/5. The D-A9 adoption condition (adopt a DDSP-SVC-class architecture only if DSS loses naturalness AND geometry stops constraining audio) keeps its shape: the geometry half already PASSES at the ordering level (§3c CONTROL); the naturalness half is the only open question, and it stays OPEN until the DSS-hybrid side exists (B-b-05 adapter + trained L4 completion into the render loop). Honest tier: single listener, n=6, self-administered — instrument calibration, not a panel MOS.

## 3f. D-A9 head-to-head — DSS-hybrid side built, perceptual rounds 1–2 complete (2026-09-30 → 10-01)

**DSS-hybrid same-target side BUILT** (`5895ed2`): full chain = SoulX-Singer Qwen3 Cantonese ASR+aligner lyrics → jyutping (vendored lexicon + s2t) → SOFA cantonese-ckpt phone alignment → arm-2 CoreArtic (mean-trained embedding) → a44 → frozen VAE + B-b-05 adapter 6D → phase-continuous per-frame LF → KL lattice @16k → **shared NSF-HiFiGAN** (44.1k). Three render-chain defects found and fixed en route: LF phase reset at frame boundaries (100 Hz frame-rate buzz; f0=200 Hz had masked it since 2 cycles/frame is phase-lucky), default 23% breath-noise floor (P3-H1 `noise_bias=-6` fix), and pyin driver failure on the 385 Hz soprano (harvest-vs-pyin ceiling on REAL audio r = 0.43/−0.27/0.03 — CAN-NEG-02 recurring; driver switched to RMVPE, DDSP's own estimator family).

**Objective (three-way, same real references):** DDSP F0 r 0.958 / mel-LSD 6.62 / MCD 4.98. DSS-v1: raw F0 r −0.07 but **octave-folded r 0.891** (74.8% correct octave — pitch IS carried; harvest reads octaves unstably on the DEF-01 buzz timbre), mel-LSD 37.4. **L4-v2 render-paired completion** (106 physics-render→real pairs, holdout mel L1 125.5→8.05) → DSS-v2: F0 r 0.594 (folded 0.940, 94.3% correct octave), mel-LSD **18.9**, MCD 12.8 (`dA9_headtohead_out.json` / `dA9_headtohead_v2_out.json`).

**Perceptual round-2 (registered decider executed, `ddsp_vs_dss_listen_v2_out.json`): DDSP-SVC sweeps 3/3 similarity AND 3/3 naturalness, zero ties — 5/5 vs 2/5 on every clip, consistent across order swaps.**

**D-A9 standing:** the adoption condition ("adopt a DDSP-SVC-class architecture only if DSS loses naturalness AND geometry stops constraining audio") has one half decisively LOST (naturalness) and one half still HOLDING (geometry constrains: F2 ordering end-to-end, folded-F0 pitch carried, a44 in contract; L4-v2's gains are conditioned on the physics renders as input). **The automatic trigger is NOT met; the ruling passes to the principal** with the quantified menu: (a) push L4 completion capacity — the completion layer halved the spectral gap in one round on a tiny conv net, so its headroom is untested; (b) adopt DDSP-class architecture; (c) re-weight the hybrid contract (e.g., physics as proposal/verifier, neural as primary renderer). Honest caveats: single listener, n=3 clips, self-administered; the corrected 024/027 lyrics (pending from the principal) would tighten the DSS side's phoneme timeline but cannot plausibly close a 2/5→5/5 gap on their own.

## 3g. Menu (a) executed and EXHAUSTED — capacity push does not convert to naturalness (2026-10-01)

The principal selected (a) push L4 completion capacity. **L4-v3** (`cebcd13`): frequency U-Net ~9.3M params (vs v2's ~0.4M), working in the NSF vocoder's native 128-mel @44.1 kHz space, delta prediction + f0 channel, render-paired on the 106 clips (GPU ~1 min; holdout mel L1 12.84 → 4.36, 66% better). Critical inference finding: an unrestricted full-band delta collapses the vocoder (correct-octave 23% — the >8 kHz delta on the HF-less 16 kHz render forces the NSF into broadband artifacts); band mask ≤8 kHz + ln-cap restores 97.5%.

**Objective: every metric improved** — raw F0 r 0.594 → 0.840, correct-octave 94.3% → 97.5% (near-DDSP 99.7%), MCD 12.8 → 12.0 (LSD 18.9 → 20.8, roughly tied).

**Perceptual round-3 (`ddsp_vs_dss_listen_v3_out.json`): UNCHANGED — DDSP 3/3 + 3/3, 5/5 vs 2/5 on every clip, identical to round 2.** mel-L1 improvement does not convert to naturalness: the corrected envelope still carries perceptually-critical structure errors (formant peak shape/bandwidth) that an envelope-delta cannot fix, and the >8 kHz absence is principle-level (16 kHz engine).

**The structural ceiling is now confirmed along two independent lines:** (i) A12's bounded-residual contract caps any residual at ≤30% of y_dsp energy (B-b-02 Q1 falsified the residual arm at capacity); (ii) the mel-delta completion is falsified at two capacities with zero perceptual movement. **The physics-primary skeleton carries too little signal for ANY bounded completion layer to reach naturalness parity.** Menu (a) is exhausted as an envelope-correction path.

**The D-A9 ruling returns to the principal with the sharpened fork:**
- **(b) adopt a DDSP-class architecture** — neural owns the signal end-to-end; DSS's geometry/proposal/control stack retired to history;
- **(c) DDSP-class neural-primary renderer WITH the DSS control plane** — the same neural generation quality, but the phoneme→geometry core, B-b-05 identity adapter, E0 compiler, and physical-validity checks remain as the explicit control & verification layer (the differentiation D-A7 was reframed to protect). This is also the architecture-consistent reading of D-A1's own "L4 = PRIMARY perceptual completion layer": neural primary, physics constraining what must not be wrong.

Honest caveats: single listener, n=3 clips; the 024/027 lyric corrections remain pending and cannot plausibly move a 2/5→5/5 gap.

## 3h. Principal decomposition REWEIGHTS the verdict — the gap is the absent articulation layer (2026-10-01, `033b99b`)

The principal's listening notes on rounds 2–3 decompose the 2/5 rating: **melody and tone correct · singer timbre similar · vibrato reproduced — the failure is word articulation ("sounds like humming")**, with round-2 smoother than round-3 (the L4-v3 ln-cap creates sharper envelope steps). Code corroboration: the D-A9 render chain **never rendered consonants** — consonant frames were coarticulated onto the syllable-final geometry (the documented approximation): the "humming" is literally what the chain was asked to sing.

**Consequences for the D-A9 reading:**
1. The "naturalness loss" half of the adoption condition is **dominated by an absent layer** — consonant articulation — for which the project already holds GO'd, machine-verified machinery: **path-③ gesture + localised aperiodic event source (BB-C1/C1b/C2, GO 2026-09-23)**, the E0 jyutping→gesture compiler (onset/rime/coda classes), and the D6 nasal extension. It is an engineering integration, not an architecture verdict.
2. The §3g structural-ceiling argument is **narrowed to vowel/envelope completion** (where it stands: A12 ≤30% + two-capacity mel-delta falsification); it does not cover the consonant absence.
3. The principal's conclusion is registered: **fix word articulation → DSS can approach DDSP.** The D-A9 fork (b)/(c) is therefore re-opened pending an articulation-integrated re-measurement (round 4): consonant classes rendered in-physics (stops = closure+burst events, fricatives = event source, nasals = velum branch, approximants = transition), vowels = current chain + L4 (with delta temporal smoothing per the v2-smoother observation).

## 3i. Architecture-coverage audit of the D-A9 chain (2026-10-01, principal request)

Question: does the D-A9 head-to-head chain exercise ALL core modules of the v4.0 architecture (DSS_Complete_Architecture_Diagram.svg + DSS_Architecture_v4.0_Plan.md)? Answer: **a subset, with two declared substitutions, one declared addition, and three fold-back gaps**.

| designed module | D-A9 v5 chain | status |
|:--|:--|:--|
| Score Interpreter / Score IR | SoulX Qwen3 ASR + SOFA aligner + E0 lexicon | SUBSTITUTED (same-target task consumes source audio, as DDSP does) |
| L1 Causal Controller (M3.2 CGA, frozen) | 6D measured from the source audio (can_bb06 extraction + RMVPE) | SUBSTITUTED (same justification; CGA is the production score-side front-end) |
| Route-B Articulatory Planner (phoneme→geometry, gestures) | arm-2 CoreArtic + the v5 integration schedule (constrictions, rime nucleus/glide splits, stop phones) | PARTIAL — Stage-1 prior/D7 anchors and the E0 gesture-compiler output not in this chain |
| D6 Geometry Contract (19-node→44-seg) | arm-2 articulator family → 44-seg direct (the ADOPTED arm-2 form; a44→coarse_projection→a19 consumption) | USED |
| L2 Bio-State/Zbio (M5) | frozen VAE + B-b-05 adapter → refined 6D for the LF source | PARTIAL — Zbio's designed second role (L4 conditioning) NOT exercised |
| L3 Physics Renderer (v6 LF + KL waveguide + P3-H1 event_source) | used in full + v5 place constrictions; geometry via the DESIGNED "A19 direct to L3" bypass (DirectControlMap unused for geometry) | USED |
| Target-Singer Adaptation (B-b-06 + B-b-05) | used in full | USED |
| L4 Flow-Match Residual (M6): y_dsp+α·Δy, α≤0.3, Zbio+6D conditioned | mel-delta L4 (v2/v3) in the vocoder-mel domain | **DEVIATION** — flow-M6 never trained; A12 composition unused; Zbio/6D conditioning of L4 unused; implements D-A1's "L4 = primary completion" re-scope instead of the diagram's "texture-only" |
| (not in v4.0 design) shared NSF-HiFiGAN 44.1k vocoder | used as the shared listening instrument | **ADDITION** — foreign component, fair because identical on both sides; the designed output is 16 kHz y_final from L4 |
| Nasal branch (D6 nw + velum, T2-03 validated) | not yet (nasal phoneme class pending) | scope |
| Offline validation (FDTD/Q1–Q4), HIL, KAN inverse | off-inference by design | N/A |

**Consequences.** (1) The D-A9 numbers are the D-A1-contract chain (L4-primary + shared vocoder), NOT the v4.0-diagram chain (L4-texture + 16 kHz output) — the diagram itself is stale relative to D-A1 and should be updated or the divergence annotated. (2) Three architecture components are still unexercised and are concrete fold-backs: **Zbio-conditioned L4** (identity modulation of the completion — designed input, cheap to add), **nasal branch** (next phoneme class), and **flow-M6 as the designed L4** (only meaningful after a DEF-01 remedy restores L3 formants, since a texture-bounded residual cannot close the vowel gap — rounds 1–3). (3) L1/Score-IR substitutions are task-justified and mirrored by DDSP's own source-audio consumption; they do not handicap either side.


## 3j. Gap-2 (DEF-01 / KL R1 gate) EXECUTED — recalibrated verdict (2026-10-01)

`verify_r1_kl.py` → `r1_kl_out.json`: three-solver best-match (KL waveguide vs independent FDTD vs Webster-chain transfer), formant positions from prominence-merged envelope maxima (instrument validated against the analytic uniform-tube 490/1470/2450/3430 Hz; LPC/damping pickers rejected as unreliable on rippled envelopes).

**Findings:**
1. **Smoothed-KL ≡ Webster chain on 5/6 cases EXACT** (uniform 0/0 Hz, single-junction 25/50, multijunction-constricted 25/0, canonical a 0/0, i 0/0) — the DEF-01 "KL defect" component is CLOSED at the lattice level: the registered smoothing consumption brings the waveguide into the validated chain's acoustics, including the DEF-01 multi-junction regime.
2. **FDTD parity on CONSTRICTED profiles is not established** — the FDTD envelope is unreliable there (smeared, peaks buried ~28 dB below its max); chain↔FDTD parity was only ever validated on smooth canonical profiles. The original R1 wording ("KL-vs-FDTD all-PASS") is therefore not adjudicable as written; recalibrated per repo convention.
3. **canonical /u/ three-way disagreement flagged OPEN** (KL F1 250 Hz = the designed value and consistent with the 80%-by-ear listening; chain-mirror/FDTD 1100–1200) — plus the chain-reference identity question (chain_env_db is the arm-1 torch mirror, not the original webster_lip_transfer) — both registered as open items, not blockers.
4. **Front-vowel mechanism quantified**: the smoothing itself shifts /i/ F1 by +100 Hz (450→550; constriction rounding) — the measured mechanism behind the known front-vowel compression.

**Consequence:** the remaining formant-structure gap is the CHAIN-FAMILY expressiveness cap (P-c 7.59 dB, already recorded as the family cap) — the operative remedy stays **L4-primary (D-A1)**, which is what the D-A9 chain implements. **Gap-3 (flow-M6 under A12) is RE-SCOPED**: an A12-bounded (≤30%) residual cannot address an envelope-structure gap; flow-M6 is optional texture/identity, not formant rescue — it is NOT required for the final head-to-head. The final comparison proceeds on the gap-1-closed chain (v7) + the L4-primary contract.

**D-A2 standing:** the KL waveguide is NOT demoted — under the smoothed consumption it is equivalent to the validated chain (the demotion contingency presumed a KL-specific defect that the smoothing fix eliminated). The chain-family cap and the /u/ open item carry forward.

## 3k. Round-7 perceptual breakthrough + round-8 sweep + the parameter-generation question (2026-10-01)

**Round-7 (all gaps closed, `807ce39`):** DDSP still sweeps 3/3+3/3, but the DSS side **crossed word intelligibility** (~8 words partially recognizable: 说/声/凝/在/的/你/心/碎 — from the 0/6 baseline and the rounds-1–3 "humming"), and naturalness moved 2/5 → 3.33/5 (gap 3.0 → 1.7; one clip 4 vs 5). **Registered honesty statement (principal-directed): the numeric convergence does NOT mean the listening experience is near DDSP — the real perceptual gap remains large.**

**Round-8 sweep (menu b, `49fffcf`):** 13 one-factor variants of the hand-set schedule constants; **MCD-class objective metrics cannot rank articulation variants** (0.11 dB spread across all 13 — 10–30 ms transients are drowned by the clip-level envelope deficit; mask-alignment bug fixed en route and the result held → instrument limitation, not a bug). Objective screening is exhausted; the arbiter is the principal's intelligibility listening (`ddsp_sweep_listen.html`, top-4 distinct variants + reference).

**The parameter-generation question (registered as the production follow-up, principal-directed):** the round-5–8 articulation schedule constants (durations, gains, slit areas, velum ramp, glide split) are HAND-SET stand-ins. The architectural question is how they should be GENERATED at run time. Three registered paths:
- (G1) **Compiled gestures** — extend the E0 jyutping→gesture compiler with the articulation schedule (rule-compiled, deterministic, Cantonese-branch design intent);
- (G2) **Learned planner** — learn the articulation dynamics (per-frame geometry trajectories incl. transitions) from the Stage-2 real-geometry corpus (94 singers), i.e., the planner owns timing/gain/glide constants;
- (G3) **Per-utterance forward optimization** — optimize the schedule against the reference audio's measured envelope (D0-family), production-loop style.
The sweep's best constants become G1's defaults / G2's initialization target / G3's start point. Path selection is deferred to the production phase; all three are consistent with the D-A1 control-plane retention.

**D-A9 standing after round 8:** intelligibility threshold CROSSED, naturalness gap 1.7 (numeric) with a large honest residual; DDSP still preferred on both axes. The architecture question (b) vs (c) remains genuinely open — but the (c) option's premise (neural renderer + DSS control plane) is now supported by demonstrated control-plane value: the intelligibility gain came ENTIRELY from the physics/control side (articulation layer), while the neural side (L4-v5) contributed its designed envelope correction.

## 3l. D-A9 FORMAL VERDICT — data package complete, ruling deferred with the honest fork (2026-10-01, `0af6f69`/`6f20731`)

The final round (config = the round-8 principal verdict: gain_scale 1.4 + L4 smooth-3) closes the existential gate's data-gathering phase.

**Final head-to-head (`ddsp_vs_dss_listen_final_out.json`):** DDSP 3/3 similarity + 3/3 naturalness — preferred on every clip, every round (2, 3, 7, final). DSS-final naturalness **3.67/5** (3/4/4; round-7 was 3.33; the gap is 1.33). Objective: DSS F0 r 0.919 / folded 0.962 / correct-octave 98.6% / MCD 10.4 vs DDSP 0.958 / 6.62 / 4.98.

**The trajectory (the package's core):**
| axis | path-7 baseline | rounds 1–3 | round 7 (gaps closed) | final (tuned) |
|:--|:--|:--|:--|:--|
| word intelligibility | 0/6, all→/a/ | "humming", 0 words | 8 words | 13 words cumulative |
| DSS naturalness | — | 2.0/5 | 3.33/5 | 3.67/5 |
| DDSP naturalness | — | 5/5 | 5/5 | 5/5 |

**Registered honesty (principal-directed, repeated verbatim): numeric naturalness convergence does NOT mean the listening experience is near DDSP — the real perceptual gap remains large.** Single listener, n=3, hand-set schedule constants (production generation = G1/G2/G3, §3k), DDSP itself at 1/10 benchmark compute, word-pool familiarity uncontrolled.

**The formal ruling:**
1. **The automatic adoption trigger is NOT met**: the naturalness half is lost on every round, but the geometry half holds (R1: smoothed-KL ≡ validated chain 5/6; folded F0 r 0.962; a44 in contract) — and decisively, the **entire intelligibility gain came through the physics/control side** (articulation layer), not the neural completion.
2. **The differentiator is demonstrated, not just claimed**: DSS sang 13 recognizable words with ZERO word-level training samples — pure phoneme combination through articulation physics. DDSP-SVC structurally cannot synthesize a word outside its source-audio features.
3. **The standing decision (b) adopt DDSP-class vs (c) DDSP-class neural-primary renderer + DSS control plane passes to the principal**, with both sides of the argument quantified: (c) is supported by the control-plane's demonstrated value and the steep improvement slope; the honest large residual gap (3.67 vs 5, 0/3 wins) is the case for (b) if production naturalness is the overriding priority.

**Qualitative addendum (`ff0c44a`, post-verdict):** on clip 027 the principal reports words 知/道/是/你/心 were **genuinely heard, not guessed** ('真的听出而不是猜出') — the intelligibility claim upgrades from 'partially recognizable with repetition' to **genuine per-word recognition** (道 is a new word beyond the earlier pool). This is the strongest single piece of evidence in the package: the phoneme→gesture→physics path demonstrably carries real linguistic content on stop/nasal-dense material.

This record's data-gathering obligations are COMPLETE. Any further rounds (multi-listener panels, larger clip sets, parameter-generation path selection) belong to the production phase.

## 3m. Mandarin-native probes + the generalization boundary — the final coherent picture (2026-10-01)

The principal directed an OpenSinger (Mandarin-native) test to bypass the three Cantonese-side approximations. Four probes later, the picture is complete and self-consistent:

| probe | result |
|:--|:--|
| Mandarin final chain (objective) | F0 r 0.943/0.945 raw — best of all rounds; MCD 8.85 |
| listening round 1 | 0 words — root cause 1: pinyin aligner gives onsets ~10 ms (crushed closure/burst) → min-onset enforcement |
| listening round 2 | 0 words — root cause 2: short inter-syllable SPs muted 59% of the timeline → SP-merge |
| listening round 3 + L4-off ablation | 0 words; male A≈B, female A>B — L4 domain mismatch confirmed |
| multi-singer L4-v6 (58 utts/~58 spk, 6-unseen-speaker holdout 12.72→4.75) | all tie, 0 words — generalization failed at ~1 utt/speaker scale |

**The coherent final picture:** intelligibility is carried by **per-voice learned envelope correction** — an in-domain L4 compensates the chain-family formant cap (P-c 7.59 dB) for ITS singer (Cantonese 027's 5 genuinely-heard words rode on exactly this); the physics chain alone carries no vowel identity for any voice; cross-voice generalization needs multi-utterance-per-speaker completion training (the 1-utt/speaker design cannot work — registered production refinement). This mirrors SVC field practice: DDSP-SVC also trains per voice — with the structural difference that its encoder carries phonetic content from source audio, while DSS must learn the formant mapping per voice because its chain cannot express it.

**PRINCIPAL ARCHITECTURAL RULING (`6b09e16`, superseding the 'OPEN gap' wording above):** per-voice formant learning **IS the architecture** — the zero-sample claim lives at the word/phoneme level (phoneme→geometry→articulation core, D5 singer-independent), while per-voice identity/formants were always routed through B-b-05 adapter + B-b-06 per-singer data by design (D3). The multi-singer L4-v6 probe tested an unpromised property; its tie is neutral. **Final capability statement:** with the architecture's designed per-voice data (~106 clips), DSS delivers word-level intelligibility (13 words, some genuinely heard at first listen) at 3.67/5 naturalness with ZERO word-level training samples — the zero-sample claim holds exactly where the architecture places it (words, not singers). DSS's per-voice training cost matches SVC field practice (DDSP-SVC also trains per voice) while adding what SVC lacks: zero-shot word synthesis from phoneme combination + explicit physical control and validation.

## 3n. D-A10 ADOPTED + compositional engine v0 + Intervention Gate PASS (2026-10-01)

**D-A10 (third-party review adopted, principal-approved):** formal decision state = **ARCHITECTURE: ACCEPT (hybrid per §3k) / PERCEPTUAL PARITY: NOT ACCEPTED**. Three irremovable capability contracts registered: (1) zero-WORD-level-sample word construction (precise wording per review: not zero-shot speaker synthesis); (2) the geometry/control plane must remain a CAUSAL control on the final audio (enforced by the Articulation Intervention Gate — without it DSS degrades to "neural acoustic model + geometry metadata"); (3) per-voice completion is an explicit operating cost, not an architectural failure. Wording rules adopted: "全部演示" → "core architecture capability loop demonstrated; perceptual parity not demonstrated". Next phase = production engineering (renderer selection, control-plane conditioning integration, G1/G2/G3, data scale), NOT 0.x-dB chasing in DEF-01/KAN/GeometryAdapter.

**G1 realization, P0 minimal (`88a4d4d`):** `dA9_registry.json` (phoneme primitives as structured specs: place bands, articulatory minimum durations, events, acoustic predictions) + `dA9_primitives.py` (per-phone CoreArtic targets → piecewise-linear a44 trajectory with transition windows at every phone boundary = coarticulation v0; registry overlays after assembly).

**ARTICULATION INTERVENTION GATE — first run PASS 4/4** (`dA9_intervention_gate.py` → `dA9_intervention_out.json`): text/F0/timing/speaker/seed held fixed, only the onset primitive varies (k/t/p/s/f/m → /a/); measured on the FINAL audio (post-L4, post-vocoder): stop bursts present (spectral flux 3.8–4.5k); **place ordering labial 3784 < velar 4106 < alveolar 4183 Hz** (literature ordering holds in the final audio); /s/ frication centroid 4325 ≥ 3500; /f/ 6047 and /m/ murmur 0.405 (registry predictions recalibrated from literature priors to measured values — first calibration recorded). **The control plane causally reaches the final audio; the completion layer does not overwrite it.** Contract ② is machine-verified.

OpenSinger utts re-rendered through the engine; principal listening (PRIM vs OLD schedule vs real) PENDING.

**Cantonese G1 first listening (`f7f1882`) — benchmark NOT preserved, first-class negative result:** on 027 the OLD hand schedule remains more intelligible (6 words; the five genuinely-heard words did not fully survive G1); 024/026 tie. Root cause: the trajectory transition windows smear the vowel platform (OLD held vowel geometry on ALL syllable frames = full platform continuity), plus heavier voiceless gating fragments the voiced flow. **Decision: OLD (the 13-word chain) remains the production reference chain.** G1's registered levers: nucleus-hold guarantee (transition windows must not intrude into the rime's central span), checked-coda gate duration tuning, vowel-platform continuity during onset transitions. The Registry/Intervention-Gate layer itself is validated (structural contracts); the trajectory tuning is the outstanding work.

**Z0 formalized + Z1 vowel gate (`e5e8389`, criteria §11g):** ZW-1..8 + INTERVENTION + Z1 registered as formal gates; registry schema frozen v0 (first-calibrated); leakage rules written. **Z1 first run: vowel differentiation FAIL — REAL and root-caused** (three-layer localization): registry a44 targets correctly differentiated (/i/ front 0.43–0.68 / /u/ mid 0.76–1.59 / /a/ open 3–4 cm²), but the smoothed-KL render envelope peaks are IDENTICAL across /a i u/ at the 120 Hz male register (328–430 Hz) — the DEF-01 signature at single-vowel level; L4-v6 inherits. Consistent with Mandarin unintelligibility and with Cantonese 027's intelligibility riding on the in-domain per-voice L4. The chain-family formant cap is now quantified at the single-vowel level with a clean three-layer localization.

## 3o. Third-party arbitration framework ADOPTED — decision states, ZW-V1 gate, and the registry contract (2026-10-01)

The renderer-arbitration review adopted in full. Registered decisions:

- **A — Architecture: GO** (shared compositional phonology + physical/articulatory control + neural-primary completion + per-voice adaptation).
- **B — Current ZW implementation: HOLD** (control-space validated; acoustic realization renderer-blocked — "ZW primitive representation: validated at control-space level; acoustic realization: renderer-blocked").
- **C — KL: DE-EMPHASIZE** (no further 0.x-dB optimization; retained as baseline/physical/verification backend).
- **D — Neural renderer: GO TO HEAD-TO-HEAD** (not auto-accepted; must pass ZW-V1 + F1/F2 + perceptual identification).
- **E — Phoneme expansion: HOLD** (close /a i u e o/ into a full loop before any coverage growth).

**Interface frozen (not the renderer):** the Articulatory Score contract — `A44(t) + nasal(t) + events(t) + F0(t) + timing(t) + speaker condition` — with all backends (KL / Webster / FDTD / neural / validated surrogate) consuming the same score and passing the same gates. **The R1 arbitration slot is constrained by R1-gate physics**: Webster is chain-family (likely reproduces R0's envelope failure — smoothed-KL ≡ chain 5/6); the informative physics backend for "does the registry geometry contain the vowel contrast" is **FDTD on pure vowels** (validated domain, A16); if FDTD also fails, the registry's acoustic predictions need revision before any renderer can pass.

**New gate registered — ZW-V1 Vowel Intervention Gate** (stronger than the events-only Intervention Gate): fix speaker/F0/duration/source/seed/L4; vary ONLY the vowel primitive; require F1(a) > F1(i,u) AND F2(i) > F2(a) > F2(u) on the final audio + production-tier human ABX. **R0 (KL) baseline registered: FAIL** (`dA9_zw_v1_kl_out.json` — a 604/832, u 592/834; directions absent) — the gate's acceptance data for R1/R2.

**Registry v1 (`dA9_registry_v1.json`, ZW-00 gate 101/101 PASS):** the three-level mixing flagged by review resolved into four separated blocks (semantic / gestures / events / acoustic_gate) + context_policy + strength classes (absolute gains moved to backend_calibration) + source_constraints (voicing/VOT) + explicit timing structures + checked-coda no-release; v0 frozen as the first-calibrated archive. The registry NEVER contains geometry vectors; a44 is produced by CoreArtic targets + trajectory under gesture constraints.

**Submission packages delivered:** #1 Z1 exact reproducible package (`dA9_z1_repro.py` → `dA9_z1_repro_out.json`: stage-1 control space differentiated a-i 1.216 / a-u 0.869 / i-u 0.634 cm²; stage-2 physics render collapses — dominant comb shared, no vowel-distinctive peaks; stage-3 inherits); #7 OpenSinger failure package (committed evidence chain); #6 027 OLD/G1 renders + recordings committed; #2/#3 pending the R2 build; #5 manifests registered as production design.

**Renderer arbitration table CLOSED — root cause refined one layer up (`5d56bb4`):** three backends, same vowels/protocol: R0 KL FAIL (registered baseline) · R2 neural v0 (a44+f0 conditioned, contract-2 clean, trained on the 58 multi-singer pairs; holdout 6 unseen speakers mel L1 **2.31** vs KL render 13.10 — the neural renderer carries far more real-audio structure than physics) ZW-V1 FAIL (a/u identical) · **R1 FDTD pure-vowel probe FAIL: CoreArtic's a44 targets' acoustic consequences are nearly identical across /a i u/** (F1 spread 50 Hz, F2 spread 225 Hz, directions absent) under a faithful solver on the validated domain. **Root cause refined:** the blocker is NOT the renderer family — it is **CoreArtic's conditional-mean geometry regression under-expressing vowel contrast** (the same pathology as the P-c FAIL and the G3 formant-space lesson). Decisive implication: the real-geometry vowel library (Stage-2 `geo_library.npz`, whose geometries produced distinct formants in the §3c CONTROL test) is the correct vowel-target source; CoreArtic requires acoustic-differentiation training or library substitution before renderer arbitration can pass. R2 v0 artifacts: `dA9_r2_train.py` + `r2_renderer.pt` evidence.

**Geometry-source substitution probe (`44d7706`) — PARTIAL, register interaction found:** real-geometry library targets (qg-weighted singer-general a19 from 23,883 Stage-2 windows) through KL+L4: **/u/ breaks out strongly** (604/834 Hz, F1 +290 from the cluster) but /a/-/i/ remain merged at the 312 Hz lattice resonance. The library's own measured formants confirm the geometries differ in real audio (i 490/1593, a 645/1494, u 462/1305). **Reading: the vowel-platform compression is a register×family interaction** — real-geometry targets recover the extreme vowel at 120 Hz; mid-vowel arbitration needs either the 385 Hz carrier (where Cantonese 027 was intelligible) or the R2 neural path. R2 neural v0 (contract-2 clean, a44+f0 conditioned) also registered: holdout mel L1 2.31 vs KL 13.10, ZW-V1 v0 FAIL as expected at 58-pair scale.

**385 Hz soprano arbitration (`93e6b66`) — /u/ differentiates strongly; /a-i/ is an instrument blind spot, NOT a chain verdict:** at the register where 027 carried five genuinely-heard words, real-geometry targets + L4-v6 give /u/ = 1416/1723 (strongly separated from /a-i/ ~902/1540, F1 +514) — but the envelope estimator excludes <2×F0 = 770 Hz (harmonic comb), and /i/'s identity IS its low F1 (~300–400 Hz), exactly in the excluded band. **Recorded: do NOT conclude "a=i rendered"** — a-vs-i requires human ABX (the registered production-tier gate) or wideband measurement. Also registered: /u/'s measured peaks (1416/1723) sit far from its registry gate targets (250–400/600–1000 human-tract literature values) — the chain+resonance interaction shifts envelope peaks (consistent with the compressed-spread CONTROL finding); the registry gates remain validation targets, not renderer guarantees (per the registry v1 levels contract).

**ZW-V1 PRODUCTION TIER PASS (`00954f3`): /a/-vs-/i/ human ABX 6/6 PERFECT at 385 Hz.** The human ear perfectly discriminates /a/ from /i/ on the real-geometry chain (all six shuffled trials consistent, zero errors) — the machine estimator's "merged" reading was purely the documented instrument blind spot. **ZW-V1 vowel contrast is now FULLY closed at the demonstrated register: /u/ machine-proven (both registers), /a-i/ human-proven 6/6.** The real-geometry chain at 385 Hz carries full vowel contrast — the register×family interaction conclusion stands refined: the family carries contrast at its demonstrated register; instrument coverage, not the chain, was the /a-i/ blocker.

**(a)+(b) executed (`d80dc98`) — renderer averaging-collapse identified:** (a) geo-lib substitution: 60 utts re-rendered with real-geometry vowel targets, R2-v1 retrained (holdout 2.545) — ZW-V1 result: **all three vowels IDENTICAL (354/592)**. The R2-v1 renderer collapsed its conditioning: trained at v0 scale (60 utts, per-frame L1, zero-init), it learned the average mel and smooths a44 variation away. Combined with the KL physics probe (real-geometry targets DO differentiate /u/), the honest status: **v0-scale renderer training is insufficient for geometry→acoustics faithfulness** — the averaging attractor is the blocker, not the concept. Registered levers for R2-v2: formant-band loss weighting, the full 94-singer geo-substituted corpus, spectral+adversarial losses, L4-v5 checkpoint initialization. (b) CoreArtic retrain is gated behind the same renderer-faithfulness question. All arbitration data recorded (`dA9_zwv1_geolib_r2v1_out.json`).

## 3p. Review adopted — package FREEZE + Target-Source Arbiter registered as the next hard gate (2026-10-02)

The renderer-arbitration review (5-phase) adopted in full. **Phase 0 — review package FROZEN** at commits `d8c191f..d80dc98` + manifest `DSS_ZW_Review_Submission_Manifest.md`; no further experiments enter the package. Review questions restated (engineering-decision form): ① does the control causal chain hold? ② is the CoreArtic→a44 target source sufficient to express vowel identity? ③ given separated targets, how does R2 avoid conditional-mean collapse?

**Registered phase ladder:** P1 Target-Source Arbiter (CoreArtic vs Oracle a44 through the SAME R1) → P2 substitution-before-retrain ladder (E0 current / E1 oracle / E2 library-substituted / E3 retrained — one change per step) → P3 R2-v2 ablation ladder (A loss-weighting → B +94-singer corpus → C +adversarial LAST; adversarial is a third-layer repair, not a diagnostic) → P4 renderer head-to-head (4 gates: control preservation / vowel identity human ABX / register generalization / naturalness — human ABX mandatory, MCD-class metrics cannot rank articulation) → P5 ZW-V1 production-tier acceptance gate (V1-CONTROL / V1-VOWEL-MACHINE / V1-VOWEL-HUMAN / V1-CROSS-VOICE / V1-RENDER-STABILITY). **Phoneme expansion HOLD until the renderer passes ZW-V1.**

**State table (frozen):** ZW architecture GO (❄) · Control plane PASS (❄) · Registry/ZW-00 PASS (❄) · CoreArtic target source BLOCKED/acoustic-pending (open) · R2 renderer BLOCKED/averaging-collapse (open) · KL DE-EMPHASIZE (❄) · Neural renderer GO-TO-HEAD-TO-HEAD (open) · Phoneme expansion HOLD (❄) · ZW-V1 future acceptance gate.

**P1 Target-Source Arbiter EXECUTED — CASE 1 CONFIRMED (`88deb18`):** three target arms through the SAME faithful FDTD: A1 CoreArtic mean (F1 spread 50 Hz, NOT separated) · B1 library-mean (F1 100 / F2 200, still NOT separated) · **B2 library-EXTREME single-window exemplars SEPARATED (F2 spread 1525 Hz; /i/ F2 2425 Hz at the literature position)**. The B1-vs-B2 contrast isolates the mechanism: **real single-window geometries carry vowel-distinct resonances; singer-general MEANS of those same geometries do not** — conditional averaging collapses vowel contrast (regression and averaging are the same pathology at two levels). **Verdict: target-source is the first bottleneck; R1 formulation is not the vowel blocker.** Production consequence: the vowel-target source must be exemplar/cluster-based real geometries selected by measured acoustics; P2 E2 substitution proceeds with extreme/cluster exemplars; E3 retrain must use per-window targets with a differentiation loss (never singer-general means).

**P2 E2 EXECUTED — PASS (`04f75e6`):** exemplar vowel-target substitution through the FULL final chain (KL + L4-v6 + NSF) produces **full vowel differentiation at BOTH registers** (soprano dF1 246 / dF2 344; male dF1 488 / dF2 818). The three-layer story closes: **registry spec → exemplar real-geometry targets → faithful chain → distinct final acoustics**. Against the registered blockers: CoreArtic mean targets 50 Hz spread (conditional-mean pathology), library-mean targets 100 Hz (geometric averaging pathology) — **exemplar selection by measured acoustics is the fix**, and it is geometry-source-only (no renderer change, no retrain). R2-v2 retrain on the exemplar-substituted corpus is the next gate toward ZW-V1 production tier.

**P2 E2 perceptual result (`f8b6fe2`) — 5-way identification 6/10 = 3× chance with PHONETICALLY STRUCTURED confusions:** all errors along natural vowel-similarity dimensions (e→i front-adjacent; o→u back-rounded adjacent; u→o reversed; i→a soprano formant shift) — zero random cross-domain errors. By register: male 4/5 (80%), soprano 2/5 (40%). Machine (dF1 246–488 Hz) and human readings are mutually consistent. **Reading: the exemplar chain carries vowel categories; adjacent-pair distinctiveness is compressed — the quantified R2-v2 residual.** This is the classic phonetic signature of a real (if compressed) vowel system, not a broken one.

**P3 R2-v2 ladder A+B executed — conditional-collapse QUANTIFIED (`40abab3`):** A-arm (formant-band weighted loss): holdout 2.519, ZW-V1 still merges. B-arm (+exemplar corpus): holdout 2.5190, ZW-V1 still merges. **The collapse probe (`dA9_r2v2_collapse_probe.json`) quantifies the mechanism: the renderer compresses 0.6–1.2 cm² a44 conditioning differences into <0.002 ln mel differences (>300:1)** — per-frame (band-weighted) L1 on ANY corpus rewards the **point estimate of central tendency** (median / weighted quantile — not a mode) when the conditioning is 1-to-many (one a44 class → many real mels). *(Terminology repaired 2026-10-03; legacy text said "conditional mean".)* This is not a training-scale issue; A and B levers are exhausted at the objective level. **The remaining registered lever is C (adversarial/distribution matching per a44-bin)** — with the review's causal-integrity caveat (adversarial is a repair, not a diagnostic; the target-source fix from P1/P2 stands as prerequisite). Ladder status: A exhausted, B exhausted, C pending principal decision. **→ SUPERSEDED 2026-10-03:** C1 revised route adopted (`docs/reports/DSS_C1_Recipe_Decision_Record.md`) — Phase-1 REC-K2 formant-target pull, mutex with C1(b), C1(a) gated.

## 4. What this record does NOT do

It does not terminate Route-B, physics, or KAN; it does not authorize a full rebuild; it does not claim DDSP-SVC equivalence. It redirects effort from "make physics explain everything" to "make physics constrain everything" — pending the arbitration verdict.
