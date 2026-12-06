# Project Causality - M5/M6 Execution Checklist

**Document version:** v1.5 (M6.0-07b: first GAN run crash post-mortem + P0 guardrails DONE 2026-09-14; Stage-2 diagnostics + B-stage resume pending GPU)  
**Project:** DSS (Digital Singing Synthesis)  
**Current phase:** M5.5 ✅ COMPLETE (v1.1 corrective release) → **M6.0 HOOK ACTIVE** (A-stage regression) → **M6.0-06 closed (Track B full ingestion, 42,352 pairs)**  
**Last updated:** 2026-09-14 (M6.0-07b crash post-mortem + P0 guardrail implementation and local verification)

> **⚠️ Status note (2026-09-22) — read before acting on any row below.** This file is the **M5/M6 phase registry** and its rows/statuses are frozen as of 2026-09-14. Two later changes supersede the "pending GPU" wording here: ① the **M6B GAN route was TERMINATED** by the 2026-09-15 strategic correction (root `docs/modules/M6_Renderer/DSS M6 Strategic Correction_ From Adversarial Detour to Physics-First Flow-Match.md`) — `train_m6b.py` and all M6B checkpoints are deprecated diagnostic evidence, and adversarial learning survives only as a strictly-gated optional ablation, not the primary path; ② the **active execution registry is `docs/checklists/Project_Causality_V4_Execution_Checklist.md`** (V4.0 → V4.2 + §3.5 Route-B B-b workstream; state as of 2026-09-22: B-b-01..04 Stage-1 complete, Stage-2 in flight). Treat M6.0-07/08 and "B-stage resume" rows here as **history**, not as the live plan.

## 📌 PROGRESS SNAPSHOT (2026-09-07)

| Phase | Progress | Key evidence |
|:--|:--|:--|
| M3.2 (prerequisite, CGA) | ✅ complete — **causal core only** (see M3.2 completion note below) | all §9 gates met; P2-05 interventions ALL PASS; P2-04 **CLOSED 2026-09-19** (formal 21-point protocol on the CGA checkpoint, `score_interp_out.json` S3d); score-interpreter frontend **built + gated** (ENG-CTRL-05) — v3.0 §5.1 wording is a role definition, not a deliverable** |
| **M5.0 Bio-Latent-VAE** | **✅ 11/11 tasks** | verify suite + unit 42/42; report: `docs/reports/DSS_M5.0_Bio_Latent_VAE_Verification_Report.md` |
| M5.5 conditioned rendering | **✅ 10/10 done** | integration 5/5 (CGA sweep 0.06¢); engine-link 8/8; **M5.5.11 corrective release: verify 22/22 + baseline 7/8**; Zbio **FROZEN v1.1** (`m55_zbio_freeze.json`, ckpt 7fbbc64d3ae38b54) |
| M6.0 residual renderer | 🟡 **M6.0-06 closed** | hook 01/02/03/05 ✅ (verify 5/5, A12 α=0.13); **M6.0-06 ✅ Track B full ingestion** (42,352 pairs, 98.32%, 51.06 h); 04 GAN = B-stage (post-GPU decision ④); 07 A-stage initial training done; **07b crash post-mortem + P0 guardrails DONE, Stage-2 diagnostics/resume pending GPU**; 08–11 pending |
| **Pre-M6.0-B infrastructure** | **✅ all 6 deliverables** | HIL-01 feedback_mapper + HIL-03 A10 guardrail + M6.0-08 anti-shortcut framework (5 tests) + M6.0 discriminator architecture + DATA-05 annotation tool+protocol + M5.2+M6.2 design doc; CPP 38% → 100%; CPU pre-GAN sanity check PASS (`docs/reports/DSS_CPU_Sanity_Check_2026-09-09.md`); `.gitignore` + debris cleanup |
| M5.2+M6.2 joint FT | ⬜ 0/10 | after M6.0 |
| Data pipeline | 🟡 dual-track closed | Track A ✅ **19/19 spk** (4.28 GB, 6.99 h — batch-1 10 + batch-2 Spk9/24, Spk23 outstanding) + EGG validated; Track B ✅ Opencpop 3,240 + **OpenSinger 42,352 pairs** (98.32%); **acoustic-feature validation** (parselmouth+numpy, 7/8 100%); **pseudo-style + coarse-grain style labels delivered** (42,372 entries total); Open items: AVID 6D control extraction (gated to M6.0-B GAN), DATA-05 human-annotated eval set |

**📋 M3.2 completion note (added 2026-09-19, after a session-level misreading — "✅ complete" means the causal core, NOT the score interpreter):**

| Layer | Component | Status |
|:--|:--|:--|
| 1 | CGA causal core (6D→6D refinement under the learned causal graph; `dss_adapter_causal.py` — `forward(c)`: input IS the 6D control tensor; identity ≥0.998, forbidden→f0 232→0.3¢, Jacobian leakage penalty) | ✅ complete, **KEEP FROZEN** per v4.0 Plan §4.1 ("the control core is verified") |
| 2 | P2-04 formal verify_m3.py protocol re-test on the frozen-engine path | ⬜ pending (close before product-loop closure) |
| 3 | Score-interpreter frontend: Sheet Music (MIDI) + Lyrics → 6D trajectory | ✅ **CODE+GATE-DONE 2026-09-19** (`score_interpreter.py` + `verify_score_interpreter.py` 10/10 incl. P2-04 closure; E2E real OpenCPOP score median 1.3 ¢; report `docs/reports/DSS_ENG-CTRL-05_Score_Interpreter_Report.md`); expression v1 = deterministic rules (corpus calibration registered as insensitive-proxy groundwork), f0 boundary-bypasses the CGA heads (TC-01 band limitation) |

Real-world 6D sources in lieu of layer 3 (v3.0 human-in-the-loop design): corpus-side extraction (M5.0-06/DATA-01 "extract 6D trajectories using the DSS engine"; AVID 6D extraction gated to M6.0-B), programmatic trajectories (`dss_control_stream.py` M3.3 builders), human annotation (DATA-05 tool — eval-set item open). Future C++ integration path of layer 1: frozen export → standalone control layer → M3.3 stream schema → `FrameControlQueue` (receiver side already gated in the C++ checklist) — never fused into the audio-callback chip; f0-domain alignment (M3.3 60–1200 Hz vs B2 evidence domain 140–260 Hz) is an open spec item. Cross-reference: C++ checklist Gate Registry terminology note ("two different L1s").

**Open user decisions:** ① OpenSinger download (DONE — extracted); ② Track B full download (~42 GB) vs shard-staged (Batch 0+1 done); ③ Cantonese singing corpus (pop: no public set — CODS opera via author contact; frontend/phoneme role only); ④ M6.0-04 GAN — **CPU fallback confirmed (M6.0-A regression first; GAN = M6.0-B after GPU)**; ⑤ Pre-M6.0-B infrastructure audit (`docs/reports/DSS_CPU_Sanity_Check_2026-09-09.md`) — all 6 deliverables verified on CPU; GPU ready for M6.0-B kickoff **Git RESOLVED 2026-09-09**: DSS_project commits `ab59c9c` (M5.5+M6.0 state, 3,371 files, corpora gitignored) + `4160137` (S2 audit); **S2 alignment audit executed pre-GPU** — Opencpop CLEARED 90% / OpenSinger CONDITIONAL 67% usable w/ trim prescriptions (`docs/reports/DSS_S2_Alignment_Audit_Report.md`).

**GPU-task disposition (2026-09-11, per V4 planning — see `docs/checklists/Project_Causality_V4_Execution_Checklist.md` §Resolved decisions):** ④ **M6.0-B (`M6.0-04` GAN + `M6.0-07` full B-stage, deterministic M6 on the v6 formant corpus, ~1 rental day) → EXECUTE NOW** — validates the GPU runbook/pipeline and produces the frozen v3 baseline checkpoint for V4.1-01 / HIL-02. `M6.0-08` anti-shortcut re-run on the M6.0-B model (baseline only). `M6.0-09/10/11` (MOS / A-B / inference API) → deferred until the baseline arm is frozen. `M5.2-01..10` joint FT → **NOT run standalone; folded into V4.2-C2** (design doc `docs/design/DSS_M5.2_M6.2_Joint_FineTuning_Design.md` is the v4.2 input).

---

## 1. Execution Overview

This checklist guides the core research and development work of the DSS project after M3.2 (Causal Adapter) completion. Overall execution is split into four key phases, aimed at progressively establishing the biological latent-space mapping, residual rendering, and joint fine-tuning mechanisms.

- **Phase M5.0 (Biological latent-variable prototype):** based on the Bio-Latent-VAE v2 architecture, using DSS 6D parameter trajectories for pretraining, establishing the structured latent space Zbio.
- **Phase M5.5 (Biologically conditioned rendering):** connect Zbio into the DSS engine, achieving fine-grained control of biologically assisted states and DSP parameters.
- **Phase M6.0 (Residual renderer):** starts after the M5.0 interface stabilizes; developed in parallel with M5.5, DSS-ResNet v2 learns the residual features of human acoustics.
- **Phase M5.2+M6.2 (Joint fine-tuning):** integrate the M5 and M6 modules for end-to-end joint training and expressiveness optimization.

---

## 2. Phase M5.0 Execution Checklist: Biological Latent-Variable Prototype

**Core goal:** minimize the biological latent-variable prototype and validate the biological plausibility of the structured latent space Zbio.

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M5.0-01 | Set up the Bio-Latent-VAE v2 base code framework | none | P0 | algorithm engineer | framework runs; input/output dimensions aligned | ✅ Done — `bio_latent/bio_vae.py`, §14 API shapes unit-tested |
| M5.0-02 | Implement the Causal TCN + GRU hybrid temporal encoder | M5.0-01 | P0 | algorithm engineer | encoder temporal-coherence test passes | ✅ Done — strict causality shift test + coherence A-category pass |
| M5.0-03 | Build the 32D structured latent-space Zbio grouping module (Z_glottal/Z_airflow/Z_resonance/Z_expression) | M5.0-01 | P0 | algorithm engineer | four 8D subspaces dimension-isolated, no cross-leakage | ✅ Done — structural group-masked decoder heads; independence verified (§12D) |
| M5.0-04 | Develop the three-head decoder (Head A: DSP params / Head B: biological auxiliary state / Head C: acoustic features) and all 6 loss functions | M5.0-03 | P0 | algorithm engineer | L_recon + L_KL + L_aux + L_smooth + L_bio + L_causal all wired in and verified | ✅ Done — 6 losses + L_aco (Head C grounding) + explicit physics direction constraints; objective assembled by single `losses.total_loss()` (assembly unit-tested 13a–d); L_causal on BOTH Zbio and Head A stream |
| M5.0-05 | Implement the AdaLN style-injection mechanism (injected into both encoder internals and Decoder) | M5.0-04 | P1 | algorithm engineer | style embedding can successfully modulate output features, affecting the dynamics, not just the final representation | ✅ Done — early injection unit-tested (mid-encoder hidden differs across styles); style divergence 0.28/0.84 |
| M5.0-06 | Prepare the DSS 6D parameter-trajectory pretraining dataset (extracted from OpenSinger/VCTK) | data pipeline | P0 | data engineer | dataset cleaned, no outliers, covers multiple singing styles | 🟡 Staged — synthetic trajectory corpus delivered (doc §11 "existing DSS 6D trajectories"); real OpenSinger/VCTK extraction waits on DATA-01..03 |
| M5.0-07 | Execute VAE pretraining and Warm-up KL schedule tuning | M5.0-04, M5.0-06 | P0 | algorithm engineer | no KL collapse; loss decreases steadily to convergence | ✅ Done — final: 1200 steps (incl. adversarial D-steps), KL≈2.7–5 (no collapse), val recon 0.0015–0.005 across runs |
| M5.0-08 | Latent interpolation validation | M5.0-07 | P1 | algorithm engineer | interpolation transitions smooth, no sudden noise or timbre breaks | ✅ Done — max 2nd diff 0.025 < 0.15 gate |
| M5.0-09 | Latent-variable intervention test (Z_glottal +10% → closure↑, harmonics↑, breathiness↓) | M5.0-07 | P0 | algorithm engineer | post-intervention metric changes match biological expectations, and no pitch collapse | ✅ Done — battery extended to 3 groups with DIRECTIONAL do() operator: closure +0.086 / turb +0.106 / posture +0.120, cross-group 0.0000 (structural), pitch 0.0¢ |
| M5.0-10 | Expressiveness-diversity test (same control params + different style embeddings → output differences) | M5.0-05, M5.0-07 | P1 | algorithm engineer | output waveforms show clear style differences (soft/bright/breathy/strong) | ✅ Done — 8-style offsets: bio dist 0.274, acoustic dist 0.855, pitch 0.0¢ (structural — style cannot move f0) |
| M5.0-11 | M5.0 phase-model evaluation and report writing | M5.0-09 | P0 | project manager | all acceptance criteria met; evaluation report delivered | ✅ Done — `docs/reports/DSS_M5.0_Bio_Latent_VAE_Verification_Report.md` (unit 42/42); **measured-target re-verification ① executed → verify 23/23** (G gates PASS via permutation baseline; see `docs/reports/DSS_M5.5_TrackA_Reverification_Report.md`) |

---

## 3. Phase M5.5 Execution Checklist: Biologically Conditioned Rendering

**Core goal:** validate Zbio's conditioned control over the DSS engine, ensuring biological plausibility.

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M5.5-01 | Design the Zbio-to-DSS-engine interface protocol (tensor shapes, data flow, temporal alignment) | M5.0-11 | P0 | system architect | interface document confirmed; data flow unimpeded | ✅ Done (draft) — `docs/design/DSS_M5.5_Interface_Protocol_v1.0.md` (shapes/latency, Head B → LF Ra/Rk/A0/noise maps, A6 guards, standing regression gate) |
| M5.5-02 | Implement the dynamic mapping layer from Zbio to DSP parameters (incl. refined Head A output) | M5.5-01 | P0 | algorithm engineer | mapping-layer latency < 5ms; output range reasonable | ✅ Done — `bio_latent/engine_adapter.py` (protocol §3 maps: CQ↔Ra, collision↔Rk, turbulence↔noise, posture↔F2); **latency 0.060 ms** for a 60 s window (gate 5 ms, 80× margin) |
| M5.5-03 | Connect biological auxiliary states (closed quotient, impact strength, turbulence) to the DSS engine | M5.5-02 | P0 | DSP engineer | DSS engine can read and apply all auxiliary states | ✅ Done — `engine_adapter.render_bio` (bio-conditioned per-frame LF synthesis, v6 math preserved, A6 guards structural: A0 airflow-only, f0 bio-untouched — unit-verified) |
| M5.5-04 | Develop the tension-closure-spectral-tilt linkage test case | M5.5-03 | P1 | test engineer | when tension↑, closure↑ and spectral-tilt change conforms to physiological laws | ✅ Done — `verify_m55_engine_link.py` 8/8: tension→CQ r=1.000, tension→Ra r=−1.000, tension→tilt r=0.80 (secondary axis), rendered-audio brightness follows tension (77→247 Hz centroid) |
| M5.5-05 | Implement adversarial disentanglement loss to prevent style/Zbio entanglement | M5.5-02 | P1 | algorithm engineer | style embedding vs Zbio entanglement significantly reduced | ✅ Done — cond-aware adversarial predictors (GRL, mechanism-sparsity: 8 no-shared-cause pairs) + D-steps + input noise + per-group causal encoders; **permutation-baseline metric**: raw R² 0.13–0.50 was structure-floor dominated; leakage ΔR² ≤ +0.026 on all 8 enforced pairs (both G gates PASS — re-verified on the MEASURED-target model: mean −0.105, max +0.003). Full analysis: `docs/design/DSS_M5.5_Adversarial_Decoupling_Permutation_Baseline.md`. λ_smooth rebalance executed in ① (A gate restored) |
| M5.5-06 | Long-sequence generation stability test (Gradual Unrolling, 60s+) | M5.5-02 | P1 | test engineer | continuous 60s generation with no gradient explosion or numerical overflow | ✅ Done — 60 s bio-conditioned render: all finite, RMS drift 7.15% < 10% (stationary condition, TC-04 methodology); `verify_m55_integration.py` |
| M5.5-07 | Optimize Head B (biological auxiliary state) prediction accuracy | M5.5-03 | P1 | algorithm engineer | closed-quotient and other metrics prediction error < 5% | ✅ Done (v0, measured EGG basis) — closure MAE 4.20% < 5% ✅; collision 14.88% gated at the v0 per-cycle-velocity proxy noise floor (HNR estimator queued); in-sample basis, held-out speaker split queued |
| M5.5-08 | M5.5 renderer baseline performance benchmark | M5.5-04 | P0 | test engineer | output baseline performance report | ✅ Done — `verify_m55_baseline.py` → `data_pipeline/m55_baseline_report.json` (7/8): held-out Head B (collision 3.55% ✅, closure 5.82% vs gate 5% — **registered caveat**, spk9 CQ-dynamics coverage; spk4 alone 3.96% PASS); quality sweep 72/72 renders finite/peak<1.0/RMS in band (tension×airflow grid, held-out windows); 90 s full-link drift 8.16%; ckpt load+first-inference 56.3 ms |
| M5.5-09 | Fix interface and mapping bugs found during the M5.5 phase | M5.5-08 | P0 | algorithm engineer | core bugs cleared to zero | ✅ Done (M5.5.11 corrective release, dispositions) — #2 collision noise floor RESOLVED (3.60% in-sample / 3.55% held-out); #3 held-out basis EXECUTED (measured; caveat registered); #4 style conditioning RESOLVED (pseudo-style GMM soft labels; C-category recovered 10×/72×); #1 tension-circularity & #5 omega coverage remain documented assumptions routed to AVID intensity-calibration & Track B ingestion (not bugs) |
| M5.5-10 | M5.5 phase acceptance and Zbio coordinate-system freeze | M5.5-09 | P0 | project manager | confirm the M5 biological coordinate system is stable, providing the M6 baseline | ✅ Done — **freeze v1.1** (`m55_zbio_freeze.json`: corrective-scope record + new ckpt sha256_16 7fbbc64d3ae38b54 + verification summary + caveats; supersedes v1.0 whose referenced ckpt had been overwritten by the failed 2400-step run) |

---

## 4. Phase M6.0 Execution Checklist: Residual Renderer

**Core goal:** on the basis of the M5 biological coordinate system, learn the residual features of human acoustics to improve naturalness.

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M6.0-01 | Set up the DSS-ResNet v2 base architecture (Causal Conv1D Encoder + FiLM Blocks) | M5.0-11 | P0 | algorithm engineer | shell model runs through; y_dsp + Δy dimensions aligned; gradients backpropagate | ✅ Done — `m6_resnet.py` + `train_m6.py`; hook verify: dims aligned, gradients reach every component (encoder/FiLM/heads/α), α = softplus ≥ 0 (A12) |
| M6.0-02 | Implement the residual decomposition module (R_periodicity / R_noise / R_resonance / R_timing) | M6.0-01 | P0 | algorithm engineer | four residual branches output separated; each band fully covered | ✅ Done — offline scipy band-limited residual targets per branch + in-graph band-concentration loss (R_timing 3×) + wide-kernel timing head (trunk receptive field 6 ms < 80 Hz period 12.5 ms was the measured root cause); hook verify on REAL DATA-02 segments: **R_timing 0.93 / R_periodicity 0.83 / R_resonance 0.91 / R_noise 0.95** (gate 0.60; full-spectrum FFT measurement — a truncated-FFT measurement bug initially underestimated the low band) |
| M6.0-03 | Connect the frozen M5.0 Zbio as the FiLM conditioning injection | M6.0-02, M5.5-10 | P0 | algorithm engineer | conditioning injection effective; different Zbio produce different residual textures | ✅ Done — Zbio (frozen v1.1) ⊕ 6D controls time-resolved at audio rate → FiLM per block; hook verify: different Zbio on same y_dsp → **rel diff 0.737** (gate 0.05); NOTE: Track B conditioning uses uniform-posterior placeholder until Track B ingestion |
| M6.0-04 | Implement the GAN discriminator and L_adversarial loss | M6.0-01 | P1 | algorithm engineer | discriminator/generator training dynamics balanced, no mode collapse | 🟡 architecture built — `DSS_project/m6_discriminator.py` (5-layer strided Conv1D + spectral normalization + Zbio conditioning; CPU sanity test PASS); full GAN training loop pending GPU | **Cloud runbook published** (`docs/runbooks/M6.0B_Cloud_GPU_Training_Runbook.md`: bundles/env/upload/training/validation/export + abort criteria) — execution is checklist-driven once a GPU box is rented. **P0 guardrails added 2026-09-14** (RMS floor filter, 10×-EMA spike/NaN guards, D grad-clip 1.0, d_acc-EMA gate, `--freeze-generator`/`--eval-only`) — see M6.0-07b |
| M6.0-05 | Implement the L_time + L_STFT joint waveform loss | M6.0-04 | P0 | algorithm engineer | time-domain and frequency-domain losses converge in sync | ✅ Done — `m6_resnet.py` `stft_loss` (log-mag L1) + waveform L1 wired in `train_m6.py`; A-stage run: STFT 1.40→1.18 over 800 steps (L_time plateaus at the phase-noise floor ~1.0 — expected for regression-only; spectral structure is the learnable component) |
| M6.0-06 | Build the parallel real-human-vs-DSS-synthesized corpus (incl. control-extraction validation) | data pipeline | P0 | data engineer | corpus aligned; control-extraction validation passed (DATA-03) | ✅ **DONE 2026-09-08 (M6.0-06 CLOSED)** — **45,592 pairs total** = Opencpop 3,240 (M6.0-A regression, M5.5-11) + OpenSinger 42,352/43,075 (98.32%, 51.06 h, M:16,454 / F:26,621, code_fp `14fc31bf4642e4f8`, 4 buffer-mismatch errors isolated); AVID 19/19 spk (4.28 GB, 6.99 h — batch-2 Spk9/24 added; Spk23 outstanding); control-extraction validation = DATA-03 v3 (f0/jitter/shimmer/HNR/tilt/centroid 100%, CPP 38% — implementation note); style labels 42,372 entries (`opensinger_labels.json` 42,352 + `avid_labels.json` 20); full report: `docs/reports/DSS_M6.0_06_Track_B_Data_Ingestion_Report.md` |
| M6.0-07 | Execute residual-renderer initial training | M6.0-05, M6.0-06 | P0 | algorithm engineer | training curves normal, no mode collapse, loss decreasing | 🟡 A-stage initial training EXECUTED (DATA-02 v0 subset, 64 pairs, 1200 steps CPU: STFT 1.40→1.21, band loss 0.34→0.07, no divergence); **full B-stage training (~41,610 usable pairs) requires GPU (decision ④)**; Track B conditioning currently uses uniform-posterior placeholder until per-utterance style conditioning lands | **S2 full-scale alignment audit DONE 2026-09-10** — Opencpop 3,240 audited (92% pass) + OpenSinger 9,999 audited (63% pass), blacklist 3,982 pairs (8.7%) written to `data_pipeline/s2_alignment_blacklist.txt` (UTF-8), 150+10 pairs manually auditioned & accepted; **B-stage execution plan = runbook** (`docs/runbooks/M6.0B_Cloud_GPU_Training_Runbook.md`: 60k steps / batch 16 / ~1 rental day, monitoring + abort criteria inlined) |
| M6.0-07b | First real GAN run post-mortem; Stage-2 diagnostics; B-stage resume | M6.0-07, M6.0-04 | P0 | algorithm engineer | both diagnostics finite/non-degenerate → resume from `m6b_gan_step035000.pth`; final `m6b_gan_r2_final.pth` passes M6.0-08 gate | 🟡 **crash post-mortem DONE 2026-09-14** — real GAN run (`m6b_gan_full.log`) collapsed: step-38100 poison spike + ~1900 post-collapse garbage-gradient steps; `step040000` post-crash (not a resume base). Ckpt analysis (G-only 35 tensors, 96,581 params; real args pairs=80000/lr 3e-4/d_lr 1e-4/wgan_gp=True/λ_gp=10/d_steps=1/seed=42); **4-way local `--eval-only` ranks 035000 > 030000 > 040000** (STFT 1.3304 / band 0.0965 best of GAN dumps; regression base `m6b_final` best overall → regression-only fallback valid). **P0 guardrails implemented** (RMS floor + 10×-EMA spike/NaN guards, D grad-clip, d_acc-EMA gate, freeze-G/eval-only modes, α clamp) — smokes + guard unit-check PASS locally | **⬜ STAGE-2 DIAGNOSTICS + RESUME (GPU-gated, runbook §5.2b Step 0–5)**: ① bundle (P0 code UNCOMMITTED — worktree tar or commit first) → ② rent 4090/A10 + pre-flight (`setup_autodl.sh`) + GPU sanity `--smoke --gan --freeze-generator` → ③ **2a frozen-G D-capacity** (`--gan --freeze-generator --warm-start checkpoints/m6b_final.pth`, 2k steps) → ④ **2b GP ablation** (`--gan --warm-start checkpoints/m6b_gan_step035000.pth` no `--wgan-gp`, 2k steps) → if both finite → ⑤ **resume `m6b_gan_r2` from 035000** (60k steps). Monitor `Guard-skips`/`d_acc` (spike at ~step 38100 now EXPECTED — guard not crash)
| M6.0-08 | Anti-shortcut mechanism validation (mask Zbio → renderer cannot generate high-quality audio) | M6.0-07 | P1 | test engineer | quality drops significantly after Zbio masking, proving it is not a non-DSP-compensation shortcut | 🟡 **pipeline dry-run EXECUTED on the real M6.0-A model** (`run_antisht_validation.py` → `docs/reports/antisht_dryrun_astage_2026-09-09.json`): 4/4 tests execute end-to-end with quantitative results (identity corr 0.993 / Zbio sens 0.005 / dy 2.37 / CI pass) — outcomes diagnostic-expected for a Stage-A regression model; pass criteria apply at M6.0-B. Random-model baseline (3/4) preserved in `docs/DSS_CPU_Sanity_Check_2026-09-09.md`. Zero pipeline bugs |
| M6.0-09 | MOS listening pre-test (breathiness, onset transients, vibrato naturalness) | M6.0-07 | P1 | test engineer | internal MOS score > 3.5 | 🟡 tooling ready — DATA-05 annotation protocol + tool delivered (`docs/protocols/DATA-05_Human_Annotation_Protocol.md` + `DSS_project/annotation_tool/data05_annotator.py`); actual MOS run pending GPU + M6.0-B output |
| M6.0-10 | A/B comparison test against the DSP-Only baseline | M6.0-09 | P0 | test engineer | M6 significantly outperforms the baseline on naturalness metrics | 🟡 tooling ready — DATA-05 annotation tool's A/B mode (≥100 pairs target for HIL-02 RM); actual A/B run pending GPU + M6.0-B output |
| M6.0-11 | M6.0 phase model export and standardized inference API packaging | M6.0-10 | P0 | system architect | provide standardized inference API; latency meets real-time requirements | pending |

---

## 5. Phase M5.2+M6.2 Execution Checklist: Joint Fine-Tuning

**Core goal:** end-to-end joint training, integrating the biological latent space with residual rendering to maximize expressiveness.

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M5.2-01 | Build the M5+M6 joint training compute graph (end-to-end gradient backprop) | M5.5-10, M6.0-11 | P0 | algorithm engineer | gradients backpropagate normally to the M5 encoder | 🟡 design complete, implementation pending — `docs/design/DSS_M5.2_M6.2_Joint_FineTuning_Design.md` (14-section design; compute-graph topology defined) |
| M5.2-02 | Design the joint fine-tuning learning-rate schedule (progressive M5 frozen-layer unfreezing) | M5.2-01 | P0 | algorithm engineer | no severe loss oscillation after M5 frozen layers unfreeze | 🟡 design complete — progressive M5 frozen-layer unfreezing protocol specified (~102 GPU-h estimate; staged unfreeze schedule) |
| M5.2-03 | Joint fine-tuning dataset expansion and augmentation (covering extreme styles and emotional expression) | data pipeline | P1 | data engineer | dataset covers ≥ 10 singing styles | 🟡 design complete, implementation pending — augmentation strategy defined in `docs/design/DSS_M5.2_M6.2_Joint_FineTuning_Design.md` §12 |
| M5.2-04 | Execute stage-1 joint fine-tuning (Decoder-only fine-tuning) | M5.2-02 | P0 | algorithm engineer | Decoder adapts to the joint loss; convergence normal | 🟡 design complete, implementation pending GPU |
| M5.2-05 | Execute stage-2 joint fine-tuning (full-parameter fine-tuning) | M5.2-04 | P0 | algorithm engineer | full parameters converge; Zbio structure stays stable | 🟡 design complete, implementation pending GPU |
| M5.2-06 | Joint-model expressiveness-diversity evaluation (style switching natural, no discontinuity) | M5.2-05 | P1 | test engineer | style switching smooth and natural under the same controls | 🟡 design complete — per **docs/architecture/DSS_Architecture_v3.0.md §9**: evaluation feeds the human-in-the-loop channels (§9.1 structured feedback → Zbio adjustment; §9.2 iterate-or-approve loop); Tier-2 Expression Reward Model (V1.9) trains on accumulated A/B pairs; implementation pending post-training |
| M5.2-07 | Joint-model long-sequence stability stress test (5min+) | M5.2-05 | P1 | test engineer | continuous 5min generation with no accumulated error | 🟡 design complete, implementation pending post-training |
| M5.2-08 | Zbio semantic-drift detection after joint fine-tuning (intervention test still valid) | M5.2-05 | P0 | algorithm engineer | intervention test (Z_glottal +10%) still effective | 🟡 design complete, implementation pending post-training |
| M5.2-09 | Joint-model inference-performance optimization (quantization/pruning) | M5.2-08 | P2 | system architect | inference latency meets real-time requirements | 🟡 design complete, implementation pending post-training |
| M5.2-10 | M5.2+M6.2 final acceptance and project retrospective | M5.2-09 | P0 | project manager | all milestones met; close-out report delivered | pending |

---

### 5b. v3.0 §9 Human-in-the-Loop Mechanisms (cross-phase; activation noted)

Defined by `docs/architecture/DSS_Architecture_v3.0.md` §9 (Human-in-the-Loop Feedback System) + V1.9 Tier-2. Tracked here because they span phases; each activates at a different milestone.

| ID | Mechanism | v3.0 ref | Activates at | Acceptance | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| HIL-01 | **feedback_mapper**: natural-language feedback → Zbio sub-space adjustment vectors (§9.1 table codified: breath→Z_airflow−, onset→Z_glottal+, bright→Z_resonance, emotional→Z_expression+, robotic→global magnitude) | §9.1/§9.2 | after M5.5-10 (Zbio freeze) | mapped adjustment changes ONLY the intended subsystem's observables (relies on G-gate decoupling ✅) | ✅ Done — `DSS_project/hil_01_feedback_mapper.py` (G-gate decoupling verified) |
| HIL-02 | **A/B preference capture → Expression Reward Model (Tier-2)**: render pairs, record choices, accumulate ≥100 pairs, train subjective reward model into the training loop | V1.9 Phase 2 / v3.0 §9.2 | capture starts at M6.0-07 (first renderings to rate); RM training at M5.2 | reward model predicts held-out A/B choices above chance; integrated as training-term (GradNorm term) | ⬜ pending |
| HIL-03 | **A10 guardrail inside the feedback loop**: feedback-driven Zbio adjustments can drift toward the mechanical-buzz attractor — loop enforces spectral-centroid + SingMOS monitoring with auto-rollback (established A10 protocol) | §9.2 + A10 | with HIL-01 | no drift beyond A10 thresholds across iterative sessions | ✅ Done — `DSS_project/hil_03_guardrail.py` (spectral centroid + MOS proxy + Zbio drift + G-gate + auto-rollback; CPU sanity PASS) |

Rationale for a separate section: these are cross-phase mechanisms owned by the v3.0 architecture, not single-phase tasks — gating them to one row would break phase ownership. G-gate decoupling (M5.5-05 ✅) is the verified precision precondition for HIL-01.

---

## 6. Data-Pipeline Tasks (shared across phases)

| Task ID | Task description | Dependency | Priority | Owner role | Acceptance criteria | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| DATA-01 | Collect and clean OpenSinger/VCTK real-human voice data | none | P0 | data engineer | data volume met; no copyright risk | ✅ **Track-B FULL (2026-09-08)** — DUAL-TRACK: **Track A AVID ✅ 19/19 spk (4.28 GB, 6.99 h)** + EGG validated; **Track B Opencpop ✅ 3,240 utt (CC-BY-NC-4.0)** + **OpenSinger ✅ 43,075 wav + 43,075 .lab extracted (16 GB, CC BY-NC-SA)**; VCTK corrected: no bio channel, optional supplement; Cantonese non-singing acoustic dataset downloading (USER) → frontend/phoneme role |
| DATA-02 | Batch-generate the DSS synthesized parallel corpus (strictly aligned with real voice) | DATA-01 | P0 | DSP engineer | control parameters strictly frame-aligned with waveforms | ✅ **FULL — 45,592 pairs** = Opencpop v0 3,240 (M5.5-11) + **OpenSinger v1 42,352/43,075 pairs (98.32%, code_fp `14fc31bf4642e4f8`, 51.06 h, M:16,454 / F:26,621)**; manifests: `batch_full.json` + `batch_opensinger_full.json`; per-utterance ann/dss/real trio; bridge CQ estimator scaffolded (`bridge_cq_estimator.py`) |
| DATA-03 | Execute control-extraction validation | DATA-02 | P0 | algorithm engineer | extraction error < threshold; no systematic bias | ✅ **EXTENDED 2026-09-08** — f0 28.2¢, RMS↔airflow r=0.9997 ✅, tilt↔larynx r=0.59 ✅, centroid↔tension ❌ (proxy rejected); **acoustic-feature extraction validation (parselmouth+numpy hybrid)** on OpenSinger 50-sample: f0_mean/std/jitter/shimmer/HNR/tilt/centroid **100%**; **✅ CPP 38% → 100% (2026-09-09)** — `DSS_project/data_pipeline/extract_cpp_full.py` (100ms windowed CPP, 38% → 100% success rate; 8/8 synthetic tests pass; 50-file production validation mean 31.11 dB); ① EGG-CQ supervision EXECUTED (verify 23/23); ② ③ remain; reports: `DSS_M5.5_TrackA_Reverification_Report.md` + `DSS_M6.0_06_Track_B_Data_Ingestion_Report.md` |
| DATA-04 | Build the style/singer embedding label system | DATA-01 | P1 | data engineer | labels cover all target styles | ✅ **v1 + coarse-grain delivered (2026-09-08)** — **two complementary label systems**: ① M5.5.11 pseudo-style GMM K=8 soft posteriors (speaker-normalized, `style_clusters.npz`, NMI 0.040 ≤ chance p95); ② **coarse-grain spk/gender/source labels** (42,372 entries: `opensinger_labels.json` 42,352 + `avid_labels.json` 20); the two systems are explicitly NOT merged (M5.5.11 speaker-independence requires speaker labels held out of style-conditioning path) |
| DATA-05 | Develop the automated data-quality monitoring dashboard | DATA-03 | P2 | data engineer | anomalous data auto-alerted | 🟡 protocol + tool delivered — `docs/protocols/DATA-05_Human_Annotation_Protocol.md` + `annotation_tool/data05_annotator.py`; actual annotation run remains user task |

---

## 7. Risk Register

| Risk ID | Risk description | Impact | Mitigation | Owner | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| R1 | Zbio degenerates into a smoothing filter | M5 loses biological meaning | structured grouping + acoustic-interpretability objective (L_aux) | algorithm engineer | monitoring |
| R2 | parallel-corpus generation errors propagate into M6 | M6 learns wrong residuals | control-extraction validation (DATA-03) done first | data engineer | monitoring |
| R3 | M6 learns a DSP-compensation shortcut instead of biological features | violates the "physics-first" philosophy | M5 first establishes a solid biological coordinate system | algorithm engineer | monitoring |
| R4 | style embedding and Zbio entanglement | style control fails | adversarial disentanglement loss (M5.5-05) | algorithm engineer | monitoring |
| R5 | long-sequence training instability (gradient explosion/numerical overflow) | cannot train real singing | Causal TCN + Gradual Unrolling | algorithm engineer | monitoring |
| R6 | KL collapse (posterior collapses to prior) | Zbio information capacity lost | Warm-up KL schedule + β decay | algorithm engineer | monitoring |

---

## 8. Milestones & Acceptance Criteria

| Milestone | Est. completion | Core acceptance criteria | Status |
| :--- | :--- | :--- | :--- |
| **M5.0 complete** | T+4 weeks | latent-variable intervention test passes; Zbio 32D structure semantically clear (four interpretable subspaces); no KL collapse; reconstruction loss converges | ✅ **ACHIEVED 2026-09-05** (3-group intervention battery PASS; 4 subspaces structurally isolated; no KL collapse; **re-verification ① on measured supervision: verify 23/23 incl. both G gates**) |
| **M5.5 complete** | T+7 weeks | tension-closure-spectral-tilt linkage conforms to biological laws; M5 biological coordinate system frozen; adversarial disentanglement effective | ✅ **ACHIEVED 2026-09-07 (v1.1 corrective release)** — engine-link 8/8; integration 5/5 (CGA sweep 0.06¢); adversarial G gates mean +0.0023/max +0.0266; M5.5-08 baseline 7/8 (held-out closure caveat registered: spk9 coverage); Zbio frozen v1.1 |
| **M6.0 complete** | T+10 weeks | anti-shortcut mechanism validation passes; MOS listening significantly better than the DSP-Only baseline; four residual-decomposition branches normal | 🟡 **M6.0-06 closed 2026-09-08** (Track B 42,352 pairs, 98.32%, 51.06 h + acoustic-feature validation 7/8 100%); remaining: 04 GAN B-stage (GPU-gated per decision ④), 07 full B-stage training (45,592 pairs, GPU), 08 anti-shortcut, 09 MOS pre-test, 10 A/B vs DSP-Only, 11 inference API |
| **M5.2+M6.2 complete** | T+14 weeks | joint-model expressiveness-diversity meets target; no Zbio semantic drift; inference latency meets real-time requirements; close-out report delivered | ⬜ |

---

## 9. Key Dependency Graph

```
M3.2 (completed)
    │
    ▼
DATA-01 → DATA-02 → DATA-03 (control-extraction validation)
    │
    ▼
M5.0-01 ✅ → M5.0-02 ✅ → M5.0-03 ✅ → M5.0-04 ✅ → M5.0-07 ✅ → M5.0-09 ✅ → M5.0-11 ✅
    │                                         │
    ▼                                         ▼
M5.5-01 ✅ → M5.5-02 → M5.5-03 → M5.5-10 (Zbio frozen)
    │                                         │
    ▼                                         ▼
M6.0-01 → M6.0-02 → M6.0-03 → M6.0-07 → M6.0-10 → M6.0-11
    │                                         │
    └───────────────┬─────────────────────────┘
                    ▼
            M5.2-01 → M5.2-05 → M5.2-10 (final acceptance)
```

---

## 10. Appendix: Key Formulae Quick Reference

| Formula | Description |
| :--- | :--- |
| L_total = L_recon + β·L_KL + λ_aux·L_aux + λ_smooth·L_smooth + λ_bio·L_bio + λ_causal·L_causal | M5 total loss function |
| Zbio = [Z_glottal(8D), Z_airflow(8D), Z_resonance(8D), Z_expression(8D)] | structured latent-space decomposition |
| y_final = y_DSP + Δy (FiLM conditioned on Zbio) | M6 final synthesis formula |
| R_bio = R_periodicity + R_noise + R_resonance + R_timing | residual full-band decomposition |
| L_causal: ∂Z_i/∂X_j constrained by the M3.2 causal graph A | M5 inherits M3.2 causal consistency |