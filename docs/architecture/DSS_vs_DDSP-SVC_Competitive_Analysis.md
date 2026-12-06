# DSS vs DDSP-SVC — Competitive Analysis: Borrowing Targets and the Surpass Strategy

**Status:** INFORMATIONAL ANALYSIS — no authority over any adopted decision; borrow candidates below are CANDIDATES until the principal adopts them individually.
**Date:** 2026-09-29 · **Author:** desk study (no first-hand DDSP-SVC measurements).
**External facts as of:** 2026-09-29 (repo `yxlllc/DDSP-SVC`, default branch `6.3`, active branch `6.5` pushed 2026-09-26; GitHub API stats + tag READMEs + `cn_README.md` (external repo README, not in this workspace) update log).
**Internal facts as of:** README.md decision log 2026-09-17 → 09-30, `docs/reports/`, `VERIFICATION_CRITERIA_INDEX.md`, the Route-B improvement guidance, and the C++ Phase-1 completion report.

---

## 0. Executive verdict

**DDSP-SVC and DSS are not direct competitors — they solve different tasks with the same philosophical backbone.** DDSP-SVC is singing voice *conversion*: it requires a source singer's audio at inference and ~1,000 clips of the target singer to train on, then maps source → target timbre through a cheap differentiable-DSP synthesizer refined by a neural reflow stage and an NSF-HiFiGAN vocoder at 44.1 kHz. DSS is *score-driven singing synthesis*: phoneme → tract geometry → physical waveguide → waveform, needing **no source audio and no per-singer data at all** for its core.

Both projects independently arrived at the same core idea — *anchor a small generative model to a physically-structured DSP output instead of generating from noise* — which is mutual confirmation that the DSS Route-B architecture sits on the right axis. DDSP-SVC has 3.5 years of field maturity, a pretrained ecosystem, 44.1 kHz output, and a proven per-singer adaptation workflow; DSS has zero-input synthesis, a measured physics-engine RTF of 0.0035 (285–400× real-time headroom), bit-exact streaming, a 506 KB learned core with proven singer-independence, and a verification culture with falsifications on record. Neither system has published listening-test numbers for its current main line — the quality race is genuinely open.

**Borrow verdict:** seven candidates identified (§4); the two that matter are **B3** (an NSF-HiFiGAN-class neural vocoder as the eventual 16 kHz → 44.1 kHz rendering stage — the single lever that closes DSS's largest *visible* gap) and **B4** (the per-singer adaptation bar: DDSP-SVC proves "minutes of audio" is the market expectation; DSS's planned B-b-05 should aim to beat it on data quantity because the physics core is shared).
**Surpass verdict (§5):** DSS should not aim to "beat DDSP-SVC at conversion" — it should aim to reach the perceptual quality bar SVC systems have normalized, **with none of their input requirements**, while keeping the axes DSS already leads (data cost, RTF, determinism, interpretability) permanently out of reach of a black-box SVC design.

---

## 1. DDSP-SVC fact sheet

All rows sourced from the repo's tag READMEs, the `cn_README.md` (external repo README, not in this workspace) (Chinese) update log, and the GitHub API (fetched 2026-09-29). Where the project publishes no number, that is stated rather than estimated.

### 1.1 Identity and activity

| Item | Value |
|:--|:--|
| Task | Real-time end-to-end **singing voice conversion (SVC)** — inference takes a *source singer's* audio (file or live mic), key shift `-k`, speaker id `-id`, optional `-mix` timbre blend |
| License / created | **MIT** / 2023-03-04 |
| Activity (2026-09-29) | **2,677 stars, 285 forks, 366 commits, 40 open issues**; default branch `6.3`, active branch `6.5` pushed **2026-09-26** — actively maintained |
| Paper | **None** (no official arXiv publication; engineering project) |
| Siblings | `ReFlow-VAE-SVC` (same author, 161 stars); shallow-diffusion machinery originates from `CNChTu/Diffusion-SVC`; the "retrievable vocoder" ecosystem is the openvpi **SingingVocoders** project. Note: **no kNN feature retrieval in DDSP-SVC** (that is RVC's signature, commonly confused) |

### 1.2 Architecture evolution (from `cn_README.md` (external repo README, not in this workspace) update log + tag READMEs)

| Version (date) | What changed |
|:--|:--|
| v1.0 (2023-03-05) | Pure DDSP. Two synthesizers: **`combsub` — combtooth subtractive** (recommended) and `sins` — sinusoidal additive. Raw output quality explicitly limited; a pretrained **NSF-HiFiGAN-based enhancer** lifts it "close to SO-VITS-SVC" |
| v1.1 (2023-03-08) | Multi-speaker + timbre mixing |
| v2.0 (2023-03-21) | Real-time VST support; combsub training "greatly improved"; `sins` "no longer recommended" (trains far slower) |
| v3.0 (2023-05-13) | **Shallow diffusion** (Diff-SVC refactor; two checkpoints). ContentVec768-L12 becomes default unit embedder. VST dropped (upstream deleted). Guidance: shallow-diffusion `-kstep` "about 100~300"; quality loss when `speedup` exceeds 20; **omitting the DDSP checkpoint degrades the system to a pure diffusion model** |
| v4.0 (2023-08-15) | **RMVPE** F0 extractor ("most advanced"); **joint DDSP+diffusion training** (single model, built-in DDSP); faster train/infer; fp16 training broken, fp32/bf16 fine |
| v5.0 (2024-02-02) | Faster **FCPE** F0 extractor (same author) |
| 6.3 (current default) | Diffusion **replaced by a Rectified-Flow (reflow) model**; old checkpoints incompatible; `main_reflow.py -infer_step/-method euler|rk4/-t_start` |
| 6.5 (branch, active) | Under development (pushed 2026-09-26) |

### 1.3 Current (6.3) inference chain and shared components

**source audio → F0 extractor (RMVPE recommended; FCPE faster; CREPE historically praised for noise immunity) → frozen unit embedder (ContentVec768-L12, or HubertSoft via config edit) → DDSP synthesizer (combsub) → reflow refinement (few steps) → NSF-HiFiGAN vocoder (44.1 kHz, hop 512, 128 bins, 2025.02 release) → output.**

- Speaker handling: integer speaker folders (`n_spk`) + `-mix` blending. No continuous speaker embedding published.
- Sample rate: **44.1 kHz** default; 48 kHz only via fine-tuned openvpi SingingVocoders.
- Real-time GUI (`gui_reflow.py`): sliding window, cross-fading, **SOLA splicing**, "contextual semantic reference" for near-offline quality.

### 1.4 Training requirements (their published recipe)

- **~1,000 training clips, each ≥ 2 s**, ~10 validation clips (a clip count, not hours — roughly 30–60 min of target-singer audio).
- Default config "a 44.1 kHz high sampling rate synthesizer with an **RTX-4060**" (GTX-1660 in older tags).
- No absolute training hours published — only "orders of magnitude" faster than SO-VITS-SVC, "close to RVC".
- Preprocessing `preprocess.py`; interrupt/resume safe; TensorBoard.

### 1.5 What DDSP-SVC does **not** publish (important for fair comparison)

- **No RTF numbers anywhere** — only qualitative "real-time" claims via the GUI.
- **No MOS / listening tests / objective quality tables** — none, in any version.
- Known operational issues (e.g., 2026-01-25 issue: 6.3 multi-threaded preprocessing crashes with "Cannot re-initialize CUDA in forked subprocess").
- Their own candid limits: raw DDSP quality is limited without the enhancer/reflow stage; **Diff-SVC still wins "with very high-quality training data"** (v2.0 README).

---

## 2. Axis-by-axis comparison

DSS cells cite internal evidence files; DDSP-SVC cells cite §1. "Not comparable (NC)" marks axes where the tasks differ so fundamentally that no single winner exists.

| Axis | DDSP-SVC (evidence §1) | DSS (evidence) | Verdict |
|:--|:--|:--|:--|
| Task | SVC: source-singer audio → target timbre | Score-driven synthesis: phoneme timeline → geometry → waveform (B-b-03 chain, `docs/reports/DSS_V4.2-B-b-03_PhonemeTrack_Report.md`) | NC — different products |
| Inference inputs | Source audio + F0 + unit features + speaker id | Musical score / phoneme timeline + 6-D controls; **zero audio input** | DSS (harder task, fewer inputs) |
| Synthesis backbone | Learned combtooth-subtractive DDSP → reflow → NSF-HiFiGAN | LF glottal source + 19→44-segment Kelly–Lochbaum waveguide (bit-exact vs independent Webster FDTD, LSD ≤ 2.042 dB) + A12-bounded flow residual `y_final = y_dsp + α·v`, α ∈ [0, 0.3] | NC — DSS physical, DDSP-SVC learned-DSP |
| Generative-refinement philosophy | Shallow diffusion/reflow **from the DDSP output** (k-step 100–300; speedup > 20 degrades) | Flow-matching residual **anchored to y_dsp** with hard α bound, 8-step Euler (`joint_graph_v42.py`, V4.2-C1 28/28) | Same idea, independently — mutual confirmation |
| Conditioning | Frozen ContentVec units + F0 + speaker id | PHN_DIM=58 phoneme seam (the single permitted Stage-2 edit, `m6_flowmatch.py:334`) + Zbio 32-D bio-latent | NC |
| F0 | Extracted from source (RMVPE/FCPE/CREPE) | Score-driven (event-source chain BB-C1; corpus F0 from annotations) | NC |
| Output sample rate | **44.1 kHz** (48k via fine-tuned vocoder) | **16 kHz** (C++ engine: 86.5 kHz native waveguide → 16 kHz out, `docs/reports/DSS_ENG_Phase1_Cpp_Route_Completion_Report.md`) | **DDSP-SVC leads** — DSS's most visible gap |
| Per-target data cost | ~1,000 clips ≥ 2 s of the target singer | **Zero** for the core; Stage-2 core is 94-singer-shared with holdout qg-L1 ratio 0.98 (README 2026-09-30; `stg2_core.pt` 506 KB) | **DSS leads** (adaptation = planned B-b-05) |
| Training compute | RTX-4060-class GPU, hours (their recipe) | Stage-2 core: one rented RTX 3080 Ti session, **7 MB cloud package vs V4.1-B1's 54 GB** (README 2026-09-30) | DSS leads on the learned core; physics core is train-free |
| Measured RTF | **None published** (qualitative "real-time" only) | Physics engine **0.0035 / 0.0025 single voice (285–400× headroom)**, 16 voices 0.056, frame p95 26–52 µs, zero-alloc (ENG-SYS-03); flow sampler CPU 0.585 (C++ ORT), unified 0.683 = L3 0.004 + L2 0.679 (ENG-AI-01/02, ENG-SYS-01 round 2) | **DSS leads on evidence** — the only side publishing numbers |
| Streaming | GUI sliding window + **SOLA crossfade** (approximate splicing) | **Bit-exact stream-vs-offline** (B-b-03), zero steady-state alloc, A17 SHA-256 reproducibility (C++ report §9) | **DSS leads** |
| Quality evidence | **None published** (no MOS, no listening tests) | Equally thin on the current main line: MOSNet de-gated (A9/A10), Phase-2.5 enhancement FALSIFIED (1.23 vs 2.52 bypass), single-listener pilot 10/12 = 83.3% (P3-H2), F4 listening test NOT executed, no ASR-PER gate yet (`VERIFICATION_CRITERIA_INDEX.md`) | **Tie — both open.** This is where the race is actually decided |
| Interpretability / control | Black box (learned filters, speaker id) | Physical: 19-node tract geometry, formant-verifiable against FDTD, F1 endpoints 676/230/228 Hz (B-b-02), per-phoneme geometry with confidence q_g | **DSS leads** (structurally) |
| Speaker / timbre coverage | Any target singer via per-singer fine-tune + mixing — a proven 3.5-year workflow | Fixed source identity; per-singer adaptation registered as **B-b-05** but not built | **DDSP-SVC leads today** |
| Verification methodology | None published; users rely on community ear | Gate system G0–G15/F1–F4, evidence-JSON chain, falsifications kept as first-class results, recalibration rules | **DSS leads** (different league) |
| Ecosystem / maturity | 2,677 stars, pretrained zoo (ContentVec, RMVPE, NSF-HiFiGAN, HF base models), 3.5 years of field use, w-okada integration | Internal research project; demos under `audio_demos/` | **DDSP-SVC leads** |

---

## 3. Where the comparison is genuinely fair, and where it is not

Fair axes (both sides measurable head-to-head): CPU inference cost, package size, data cost, engineering robustness, verification transparency.
Unfair-in-our-favor axes: DSS needs no source audio — any SVC-vs-DSS "quality" comparison must remember DDSP-SVC is *given* the melody, the phoneme content, and the timing for free in the source signal, while DSS must generate them from a score.
Unfair-in-their-favor axes: 44.1 kHz vs 16 kHz output, and 3.5 years of tuning against real user complaints vs a research main line whose perceptual gates (F4, path ⑦, G15) are still open.

The honest one-sentence state of play: **DDSP-SVC is a mature product on an easier task; DSS is a verified-on-physics research system on a harder task, currently losing on bandwidth and perceptual evidence, winning on inputs, cost, speed evidence, determinism, and interpretability.**

---

## 4. Borrow candidates (CANDIDATES — none adopted by this document)

Each candidate: what they do → evidence → map to DSS → hard-lock compatibility → cost class.

### B1 — Combtooth subtractive synthesizer (`combsub`) → **low borrow value**

- **What:** their default DDSP synthesizer generates an F0-locked pulse train shaped by a learned filter; "subtractive" keeps harmonic phase structure coherent by construction. Their own ablation-style evidence: `sins` (additive) trains far slower and was dropped (v2.0).
- **Map to DSS:** DSS already has the physical version of this — an LF glottal pulse through a physical tract waveguide is the same source–filter family with *stronger* structure guarantees. The combtooth trick solves a problem (cheap phase-coherent neural synthesis) that DSS's frozen physics core does not have.
- **Verdict:** no action for the main path. Keep as a reference design if a cheap *neural* DDSP baseline arm is ever wanted for ablation.

### B2 — Shallow-refinement calibration evidence → **borrow as evidence + one cheap gate**

- **What:** their k-step guidance (100–300 of 1000), the "speedup > 20 loses quality" statement, and "omit the DDSP checkpoint → degrades to pure diffusion" (v3.0 README) are three independent data points that (a) anchoring the sampler to a structured DSP output buys quality at fixed step budget, and (b) there is a visible step-count floor.
- **Map to DSS:** direct independent support for DSS's A12 design (`y_final = y_dsp + α·v` with hard α ≤ 0.3) and its 8-step Euler choice. Their "omit the DDSP branch" observation is the external mirror of DSS's own B-a falsification (residual-only arm failed at capacity, B-b-02).
- **Candidate action (low cost):** once a production-trained M6 flow checkpoint exists, run a **step-count sweep gate** (8/4/2 steps × Euler/RK4) and register the quality-vs-step curve before locking the real-time step count — the DSS-side analogue of their k-step guidance, on our own evidence chain.
- **Hard locks:** none touched (measurement only).

### B3 — NSF-HiFiGAN-class neural vocoder as the 44.1 kHz rendering stage → **highest-value borrow (ties to G15)**

- **What:** their chain ends in a neural vocoder (NSF-HiFiGAN 44.1 kHz, source-visible conditioning) that supplies bandwidth and timbre detail the raw DSP cannot.
- **Map to DSS:** G15 (rendering layer) is pending by design. The 16 kHz ceiling is DSS's largest *visible* gap against every fielded SVC/SVS system.
- **Why the Phase-2.5 falsification does NOT rule this out (important, and easy to get wrong):** Phase 2.5 was a **7-parameter DSP post-filter chain** optimized against MOSNet — falsified at 1.23 vs 2.52 bypass, yielding hard constraint **A9: "the MOSNet gap of harmonic-buzz timbres is a timbral-distribution problem, not a post-filtering problem"** (README 2026-09-04; `docs/reports/DSS_Phase2.5_Enhancement_Layer_Report.md`). A9's own wording points *inside the timbre generator* — and a neural vocoder **trained on real singing audio, conditioned on y_dsp** is precisely a learned timbre generator, not a post-filter. A different mechanism class, not a re-run of the falsified arm.
- **Candidate action (high cost, one new decision needed):** when G15 opens, evaluate an NSF-style vocoder conditioned on the physical waveform (source-structured input, as NSF does for F0), trained on real-singing audio (OpenCPOP/OpenSinger already ingested). Decision required first: whether the vocoder sits inside `y_final` (under A12) or after it — that is an A12-scope decision for the principal, **not** to be made in this document.
- **Hard locks:** does not touch PHN_DIM, the 19→44 geometry contract, or the L3 family. A12 interplay is the open question above.

### B4 — The per-singer adaptation bar → **maps onto the already-registered B-b-05**

- **What:** their workflow (≈1,000 clips ≥ 2 s, consumer GPU, hours → a new target timbre) has set the community's expectation for what "personalization" costs.
- **Map to DSS:** README (2026-09-30) already registers **per-singer adaptation = B-b-05** as the follow-up to the confirmed singer-independent core. DDSP-SVC's contribution here is the *bar to beat*: because DSS's physics core is shared and frozen, the adapter only has to move identity in the Zbio / source-parameter space — the plausible DSS claim is **fewer clips, no GPU, physics untouched**, vs their 1,000-clip GPU recipe.
- **Candidate action:** scope B-b-05 explicitly against the DDSP-SVC bar (data quantity, compute, minutes-of-audio) so the result is quotable as a head-to-head number.
- **Hard locks:** frozen Zbio `7fbbc64d3ae38b54` means adaptation should be an *adapter on top of* Zbio conditioning, not a retrain — compatible with the freeze.

### B5 — Real-time engineering (SOLA, contextual reference) → **no borrow needed on the physics path; one niche**

- **What:** their real-time GUI achieves streaming via sliding windows + SOLA crossfade splicing — an *approximation* with audible risk at crossfades > 0.1 s (their own old-README note).
- **Map to DSS:** DSS's C++ path already exceeds this: bit-exact stream-vs-offline (B-b-03), zero steady-state allocation, RTF 0.0035. The only place SOLA-style windowing could matter is the **L2 ONNX flow sampler**, which dominates the unified RTF (0.679 of 0.683) if it must ever run chunked; the planned remedy there is ENG-SYS-02 distillation (model-side), not splicing.
- **Verdict:** record as fallback technique only; no action.

### B6 — Robust F0 extractors (RMVPE / FCPE) → **small, cheap, corpus-side**

- **What:** RMVPE (same author) is their recommended extractor for low-quality data; FCPE is the faster option.
- **Map to DSS:** relevant only to the **data pipeline** (e.g., OpenSinger windows lacking reliable F0 annotation, and the high-f0 LPC F2 noise already root-caused as CAN-NEG-02). An independent F0 cross-check would harden formant-inversion inputs.
- **Cost:** low; caveat — HuggingFace is blocked in this environment (hf-mirror available, per environment notes), so pretrained-weights retrieval needs the mirror path.

### B7 — Frozen unit-feature conditioning (ContentVec) → **evidence only, no action**

- **What:** their success conditioning on frozen ContentVec units is strong evidence that "frozen speech-representation embedder + light decoder" scales for singing.
- **Map to DSS:** only relevant to the **SUSPENDED** no-phoneme route V4.2-C2. Logged here so that if C2 is ever revisited, this is the reference design; the suspension itself stands unchanged.

### Summary table

| # | Candidate | Value | Cost | Touches hard locks? |
|:--|:--|:--|:--|:--|
| B1 | combsub subtractive synth | Low (physics already stronger) | — | No |
| B2 | Step-sweep gate (k-step analogue) | Medium (locks RTF/quality tradeoff on evidence) | Low | No |
| B3 | NSF-HiFiGAN-class vocoder for G15 / 44.1 kHz | **High** (closes the visible gap) | High | A12-scope decision needed |
| B4 | Per-singer adaptation bar (B-b-05 scoping) | **High** (head-to-head quotable) | Medium | Compatible via adapter-on-Zbio |
| B5 | SOLA streaming | Negligible (already exceeded) | — | No |
| B6 | RMVPE/FCPE corpus F0 cross-check | Small | Low | No |
| B7 | ContentVec conditioning | Evidence only | — | No (C2 stays suspended) |

---

## 5. Surpass strategy

### 5.1 Axes DSS already leads — keep them permanently out of reach

These are structural, not incremental: a black-box SVC design cannot copy them without becoming a different system.

1. **Zero-input synthesis** — no source audio, no per-singer data for the core (vs 1,000 clips + source singer).
2. **Measured speed evidence** — RTF 0.0035 physics / 0.683 unified CPU, p95 26–52 µs, zero-alloc, vs *zero published numbers* on their side.
3. **Deterministic streaming** — bit-exact stream-vs-offline and A17 SHA-256 reproducibility vs SOLA approximation.
4. **Physical interpretability** — formant-verifiable geometry (FDTD LSD ≤ 2.042 dB, |ΔF1| ≤ 20.9 Hz) vs opaque learned filters.
5. **Cost structure** — 506 KB learned core, 7 MB cloud package vs a full DDSP+reflow+vocoder checkpoint stack per singer.
6. **Verification culture** — gates, falsifications, recalibration records vs no published evaluation at all.

### 5.2 Axes DSS must close to credibly claim superiority — all already tracked

| Gap | Existing tracking | Borrow tie-in |
|:--|:--|:--|
| 16 kHz → 44.1 kHz output | G15 (rendering layer, not run) | **B3** |
| No intelligibility number | Improvement path ⑦ (ASR-PER gate) + F4 listening test | — |
| Consonant articulation at corpus scale | Improvement path ③ (P3-H2 pilot GO 2026-09-24; corpus-scale open) | — |
| High-f0 vowel discrimination (/e/\|/o/, F2) | Improvement path ⑥ + CAN-NEG-02 | **B6** (input hardening) |
| Per-singer timbre | Registered follow-up **B-b-05** | **B4** |
| Trained-M6 quality gates | ENG-AI-05 (awaiting production M6 training) | **B2** |

None of these requires departing from the adopted Route-B architecture — which is itself the strongest surpass argument: **every remaining gap is closable inside the frozen geometry/physics contract**, while DDSP-SVC cannot move toward DSS's axes without abandoning its per-singer learned-DSP design.

### 5.3 Positioning statement (proposed for external-facing use)

> DSS generates sung lyrics from a score with zero source audio and zero per-singer training data, renders them through a physically-verified vocal-tract model that is bit-exact against an independent solver, runs the physics at 285–400× real-time on CPU, and publishes every falsification. SVC systems — including DDSP-SVC — convert an existing performance and must be retrained per target voice. The reference bar SVC has set for perceptual quality is DSS's target; its input requirements are not.

---

## 6. Head-to-head empirical benchmark protocol (ARCHIVED PROPOSAL — not executed)

Purpose: replace §1.5's "nothing published" with first-hand numbers, on a corpus both systems can use. Owned by whoever executes it; nothing below has been run.

### 6.1 Setup

- **Shared corpus:** OpenCPOP (already ingested: 3,240 utts / 18 singers / 59 tokens, `data02_out/`). Content is identical across arms by construction.
- **Arms:**
  - **A (DDSP-SVC):** repo pinned to the `6.3` release tag, their published recipe (≈1,000 clips ≥ 2 s of one target singer), pretrained ContentVec + RMVPE + NSF-HiFiGAN 44.1 kHz (2025.02) via hf-mirror (HF blocked in this environment).
  - **B (DSS):** current main path (frozen physics + Stage-2 core), no target-singer data.
- **Source-singer protocol for arm A:** use one held-out OpenCPOP singer's *audio* as the SVC source (so linguistic content matches arm B's score input exactly); train arm A on a different target singer.

### 6.2 Measurements

| Metric class | Metric | Fair? | Notes |
|:--|:--|:--|:--|
| Cost | CPU RTF on identical machine, both arms, fp32, versions pinned | Yes | DSS C++ engine; DDSP-SVC offline `main_reflow.py` (not the GUI) |
| Cost | Wall-clock + GPU-hours to personalize to a new singer | Only after B-b-05 exists | DDSP-SVC: ~1,000-clip recipe; DSS: B-b-05 adapter budget |
| Quality (home-field) | Arm A: speaker-embedding cosine similarity (converted vs target) | A only | Their native metric |
| Quality (home-field) | Arm B: ASR phoneme/perceptual error rate vs intended lyrics (path ⑦ gate) | B only | DSS's native metric — do NOT average with A's |
| Quality (shared proxy) | UTMOS / MOSNet, evaluated at 16 kHz-resampled outputs **and** at native rate, reported separately | Partially | Resampling penalizes arm A's 44.1 kHz; report both, never blend |
| Physical grounding | FDTD LSD, formant positions vs corpus | B only | Arm A has no physical layer to check |

### 6.3 Registered pitfalls (from DSS's own negative findings)

1. **Absolute spectral matching across systems is ill-posed** — the 2026-09-27 Stage-2 pilot registered a ~5 dB model-family envelope gap; cross-system claims must use formant *positions* and perceptual metrics, never absolute LSD.
2. **Vocoder version pinning** — NSF-HiFiGAN releases differ audibly; record exact release (2025.02) + SHA in the evidence JSON.
3. **Task mismatch is the headline, not a confound** — report "given source audio" vs "from score" as part of the table, not as a footnote.
4. **License:** MIT permits internal benchmarking; publish only aggregate metrics, not their checkpoints.

### 6.4 Estimated effort

Arm A training fits their RTX-4060-class recipe → one AutoDL session (existing runbooks); arm A inference and all DSS-side measurements run locally (CPU). Total: roughly one benchmark round (setup + train + eval + evidence JSON + report addendum), within the existing per-round gate workflow.

---

## 7. Sources

**External (fetched 2026-09-29):** `github.com/yxlllc/DDSP-SVC` — default-branch README, `cn_README.md` (external repo README, not in this workspace) update log, tag READMEs `1.0 / 1.1 / 2.0 / 3.0 / 4.0 / 5.0` (tags; there is no 3.1), branch `6.5`; GitHub API repo stats; openvpi SingingVocoders references; public issue reports via web search. No first-hand execution of DDSP-SVC code was performed for this analysis.

**Internal:** `README.md` (decision log 2026-09-17 → 09-30); `VERIFICATION_CRITERIA_INDEX.md`; `docs/reports/DSS_V4.2-B-b-02_SP-Q_Report.md`, `DSS_V4.2-B-b-03_PhonemeTrack_Report.md`, `DSS_V4.2-B-b-04_PhonemeGeometry_Report.md`, `DSS_Stage2_RealGeometry_ReTarget_Pilot_Report.md`, `DSS_ENG_Phase1_Cpp_Route_Completion_Report.md` (incl. §9 round-2 addendum), `DSS_Phase2.5_Enhancement_Layer_Report.md`; `docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md`; `docs/design/DSS_Architecture_v4.0_Plan.md` §4.4.2 (prior DDSP-SVC references).
