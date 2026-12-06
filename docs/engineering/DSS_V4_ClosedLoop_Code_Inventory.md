# DSS V4 Finished Product — Runtime Code Composition Inventory

**Document version:** 3.0 (2026-09-17)
**Framing:** "v4 closed loop" = the *finished product* after all V4 development is complete — a system that takes user input and generates user-accepted audio. This document lists **which code files become part of that product**, organized by runtime layer, constituent module, and generation process (how each piece is produced into the product), plus the shipped (non-plaintext) form of each component (§6).
**Product definition (Plan §3, §4.3.3, §6.6):** user input (score/lyrics + style/speaker + optional reference audio) → L1 Causal Controller → L2 Bio-State Model → L3 Physics Renderer (LF + Kelly–Lochbaum waveguide) → L4 Flow-Match Residual → `y_final = y_dsp + α·Δy` (α ≤ 0.3), wrapped with the interactive feedback services (HIL-01/03) and runtime guardrails. Ships as **Mode A** (Python scientific, full waveguide) and **Mode B** (real-time distilled student → C++ engine; trained networks exported, never rewritten).
**Method:** runtime-import closure verified by reading every candidate file's imports (read-only). Repo state: git `f613f01` + uncommitted V4.1-B1 upload/repair WIP (`check_remote_state.py`, uploader `--repair`).

---

## 1. The finished product at runtime — which file executes where

```
USER INPUT (score / lyrics / style·speaker / reference audio)
   │
   ▼
[L1 AUTHORING + CONTROL]  dss_control_stream.py  (10 ms frame API, 6D stream, f0 trajectories)
   │                        support: dss_config.py · dss_adapter_causal.py (A_bio/CausalGraph)
   │                                 · dss_adapter_v2.py (scaled_softplus) · M⁻¹ cross_talk_matrix.json
   ▼
[L2 BIO-STATE]            bio_latent/bio_vae.py   (encoder → Zbio 4×8D; Heads A/B/C)  ← weights: bio_latent ckpt
   │                        bio_latent/engine_adapter.py (Head B bio_aux → Ra/Rk/noise/ω_f2, A6-guarded)
   │                        dss_kan/model.py + bspline.py  (KAN audio→geometry/respiration, A1–A2 ✅)
   │                        dss_kan/zbio_projection.py     (geometry+respiration → Zbio under causal mask, A3 ✅)
   ▼  6D + Zbio + refined DSP params
[L3 PHYSICS RENDER]       tract/direct_control.py + tract/resonance_control.py  (6D/Zbio → B-spline cp; frozen W)
   │                        tract/tract_geometry.py (cp → area/damping profiles)
   │                        tract/source_interface.py (v6 LF flow, 86491→16k resample, engine render)
   │                        tract/waveguide.py (44+28-segment lattice) + tract/stability.py (runtime guards)
   │                        runtime helper: tract/ref_fd_solver.py (fd observables)
   │                        rollback bundle: dss_model_v6.py (v3 renderer fallback, Freeze Contract)
   ▼  y_dsp
[L4 FLOW RESIDUAL]        m6_flowmatch.py  (velocity net on m6_resnet.py trunk; 8-step Euler;
   │                        A12 α=0.3·sigmoid; A17 seeded sampling)  ← weights: production flow-M6 ckpt [GPU run pending]
   ▼
y_final  ──►  [RUNTIME SERVICES]  hil_01_feedback_mapper.py (NL feedback → Zbio adjustment)
                                   hil_03_guardrail.py (A10 monitor + auto-rollback; future scorer-v2 input)
                                   dss_api_metadata.py (render API surface)

[ASSEMBLY]  joint_graph_v42.py (V4.2-C1 ✅ structural): wires L1(frozen) → M5(trainable) →
            L3(waveguide, frozen) → flow-M6 into ONE compute graph, y_final = y_dsp + α·v —
            this module is the product's end-to-end composition object.
```

Everything else in the repository (trainers, verification binaries, data pipeline, cloud ops, MATLAB, legacy dirs) is **toolchain** — it produces and certifies the files above but never executes when a user generates audio (§5).

---

## 2. Product composition by layer / module / generation process

Status: ✅ exists & gate-verified · 🟡 code/gate done, production weights or final acceptance pending · ⬜ to be created before the product exists.

### 2.1 L1 — Causal Controller (frozen; supplies the product's input API and causal machinery)

| Product file | Runtime role | Status | Generation process (how it becomes part of the product) |
|:--|:--|:--|:--|
| `DSS_project/dss_control_stream.py` | The product's **input interface**: 6D control-stream schema v1.0, 10 ms frames, sample-exact timestamps, f0-trajectory (glissando/vibrato) rendering | ✅ frozen | Built at M3.3; frozen with the control core. V4.0-D2 (⬜) will register the waveguide tract as a renderer back-end behind this same API with a full/light (Mode A/B) switch — the API itself ships unchanged. |
| `DSS_project/dss_adapter_causal.py` | CausalGraph + **A_bio adjacency** + VJP machinery — imported at runtime by `bio_vae` (L2); its mask pattern is reused by `dss_kan/zbio_projection.py` | ✅ frozen | M3.2 three-stage CGA training (`train_causal_adapter.py` → `adapter_causal_s3_final.pth`); leakage 0.000 ¢ verified. Ships as frozen code + ckpt. |
| `DSS_project/dss_adapter_v2.py` | Provides `scaled_softplus`, a **runtime import of `bio_vae.py`** | ✅ frozen | M3.2 lineage file that survives into the product purely as a dependency of the L2 package. |
| `DSS_project/dss_config.py` | Engine hyperparameters (F0_MIN/MAX etc. consumed by `bio_vae` at runtime) | ✅ frozen | Phase-1-era config, frozen with the core. |
| `cross_talk_matrix.json` (data, not code) | M⁻¹ pre-decoupling matrix applied at the adapter boundary (the only allowed cross-talk mitigation, Plan §4.1) | ✅ | Produced by `measure_cross_talk.py` (M3.2 evidence); loaded at runtime. |
| ⬜ Score→6D authoring front-end | If the product takes symbolic score/lyrics beyond programmatic streams, a front-end mapping score→6D stream is required | ⬜ | Not in any current file; either authored via `dss_control_stream` builders or a future WBS addition. Flagged as an honest gap. |

### 2.2 L2 — Bio-State Model (Zbio generation + physiological anchoring) — **KAN chain complete 2026-09-16/17**

| Product file | Runtime role | Status | Generation process |
|:--|:--|:--|:--|
| `DSS_project/bio_latent/bio_vae.py` (+ `bio_latent/__init__.py`) | Bio-Latent-VAE v2: controls+style/speaker → **Zbio 4×8D** encoder; triple decoder — Head A refined DSP, Head B bio_aux, Head C acoustic | ✅ frozen v1.1 | Trained by `train_bio_latent.py` through M5.0→M5.5.11 (weights `bio_latent_final.pth`, sha256_16 `7fbbc64d3ae38b54`; Zbio freeze v1.1); REAL-EGG v42 pretrain recovered the spk9 gap (closure MAE 3.42% < 5%, V4.2-02 data-side PASS). The product's shipping weights will come from the **V4.2-C2 joint fine-tune** (Stage-1 decoder-only → Stage-2 progressive unfreeze) with drift-rollback certification (V4.2-03/04). |
| `DSS_project/bio_latent/engine_adapter.py` | M5.5-02/03 dynamic mapping: Head-B bio_aux → engine physics (Ra, Rk, noise gain, ω_f2) with A6 guards (bio never touches A0/f0) | ✅ frozen | Interface-protocol implementation (pure numpy, latency 0.060 ms verified); recalibrated if joint FT shifts Head-B distributions. |
| `DSS_project/bio_latent/data.py` | Package data plumbing (loading, batching) used when the encoder runs | ✅ frozen | Part of the frozen v1.1 package. |
| `DSS_project/dss_kan/model.py` + `bspline.py` (+ `__init__.py`) | **KAN bio-inverter**: reference-audio spectrum → 19-node tract CSA + respiration (`GatedRespiration`), anchoring Z_resonance/Z_airflow | ✅ A1 2026-09-16 | V4.2-A1 operator (gate criteria recalibrated: LSD < 1.5 dB absolute; sub-band ≤ 1-NN oracle — original <7% bound was miscalibrated on the synthetic corpus; report `DSS_V4.2-A1_KAN_Operator_Report.md`). **A2 training complete 2026-09-17 (16/16 ALL PASS** via `train_kan_a2.py`/`verify_kan_a2.py`: MAE-CSA 1.235 ≤ 1-NN-oracle 1.238; RMSE-P 0.378 ≤ 0.52; solver LSD 2.580 ≤ oracle+0.5; ladder L1 PROXY, G1-only — G2 not claimable). Runtime dependency confirmed: imports `tract.tract_geometry.bspline_matrix`. A4 FDTD re-validation 12/12 PASS. |
| `DSS_project/dss_kan/zbio_projection.py` | **V4.2-A3 projection head (runtime)**: geometry+respiration → frozen 32-D Zbio under the A_bio-style causal mask (soft per-group input mask + causal TCN+GRU encoders + masked-Jacobian L_causal; expression slice forbidden) | ✅ A3 2026-09-17 | 19/19 ALL PASS (dual-target m55+v42; intervention contract: Z_resonance ×1.10 → posture shifts directionally, f0 boundary unchanged); report `DSS_V4.2-A3_Zbio_Projection_Report.md`. The missing L2→"reference singer anchoring" piece — now in the product. |
| `DSS_project/dss_kan/targets.py` / `targets_a2.py` | L0 synthetic battery + A2 aligned-pair targets — training/validation-side definitions that ship inside the package | ✅ | A1/A2 target builders (`targets_a2.py` new in A2 batch). |
| `bio_latent/losses.py` | *Not runtime* — ships inside the package as the loss definition for re-training/re-calibration | ✅ | M5 six-loss set (L_causal masked Jacobian; L_aux head-B bio supervision). |
| KAN inverter weights | A2-trained KAN ensemble (`train_kan_a2.py --out`) | 🟡 | Trained & gate-verified (A2 16/16); formal checkpoint registration/archive lands with the joint-FT + freeze (V4.2-C2/D5). |

### 2.3 L3 — Physics Renderer (the product's acoustic engine)

| Product file | Runtime role | Status | Generation process |
|:--|:--|:--|:--|
| `DSS_project/tract/source_interface.py` | LF glottal flow (v6 math kept byte-identical), 86491→16000 Hz resample, `render_engine_16k` — **the product's render entry point** | ✅ | V4.0-A5 (f0 ≤ 0.018 ¢, 16k LSD 1.053 dB; MATLAB arm 4/4). Source-frozen by design. |
| `DSS_project/tract/tract_geometry.py` | Cubic B-spline ~70-DOF control points → area+damping profiles; vowel templates; nasal-branch areas | ✅ | V4.0-A2/A4; the **calibrated control-point base** (V4.0-C2, held-out LSD gain ≥ 2 dB/vowel) is the shipped parameter set loaded at runtime. |
| `DSS_project/tract/waveguide.py` | 44-segment oral + 28-segment nasal Kelly–Lochbaum lattice with spatially-varying damping — the Mode-A forward renderer | ✅ | V4.0-A1/A3/A4 (LSD 0.000 dB vs independent resolvent). Frozen after gates; untouched by training. |
| `DSS_project/tract/direct_control.py` | Direct 6D→tract map, frozen W(70,6), single-owner axes (airflow/attack zero columns) — **runs on every frame the product renders** | ✅ | V4.0-B2 (7/7; ρ = ±1.000). Frozen linear head; ships as code+constants. |
| `DSS_project/tract/resonance_control.py` | Z_resonance→tract causal mapping head (W_head·W_cause frozen, tension→F2 / larynx→centroid analytic directions) — the L2→L3 Zbio pathway | ✅ | V4.0-B1 (7/7; leakage 0.000 ¢, analytic Jacobian leak 0). Frozen. |
| `DSS_project/tract/stability.py` | Runtime physical guards: tanh bounds, NaN/Inf nulling, anti-clip limiter — embedded in the render path | ✅ | V4.0-A6 (60 s invasive sweep clean). Ships inside the render loop. |
| `DSS_project/tract/ref_fd_solver.py` | fd formant/centroid observables — imported by the mapping heads' module (runtime helper + product self-check) | ✅ | A16-A independent-solver family; also the independent reference for KAN A1/A3/A4 gates. |
| `DSS_project/tract/__init__.py` | Package export surface | ✅ | Part of the tract package. |
| `DSS_project/dss_model_v6.py` | **Rollback renderer** (Freeze Contract: L3 → v3 renderer fallback) and v6 ΔLSD baseline; not in the v4 forward chain (the forward LF math lives in `source_interface`) | ✅ frozen | The frozen v1.0-Control-Core engine; ships with the product as the tested fallback path. |
| ⬜ Distilled tract student (V4.0-D1 / Mode B) | FIR/resonator real-time approximation of the waveguide (RTF ≤ 1.0) — replaces `waveguide.py` in Mode B after passing the 9-item V4.0-09 equivalence battery | ⬜ | Distilled from waveguide renders; the last L3 piece of the shippable product. |

### 2.4 L4 — Conditional Flow-Matching Residual

| Product file | Runtime role | Status | Generation process |
|:--|:--|:--|:--|
| `DSS_project/m6_flowmatch.py` | The product's residual renderer: CFM velocity U-Net, 8-step Euler sampler, A12 `α = 0.3·sigmoid ∈ [0, 0.3]`, per-band Zbio⊕6D FiLM gates, `physics_consistency_loss` monitor, A17 seeded sampling (same seed ⇒ bit-identical) | 🟡 code done | V4.1-A1/A3/A4 per Strategic Correction v2.1; smoke 14/14. **Product weights come from the pending rental-GPU V4.1-B1 run** (`train_m6_flow.py`; data bundles uploaded/extracting — `check_remote_state.py` expects 41,610 band npz remote-side; uploader gained `--repair` mode). |
| `DSS_project/m6_resnet.py` | Runtime **trunk** of the flow renderer: CausalConv encoder + FiLM blocks + 4-band heads + ALPHA_MAX constant (imported by `m6_flowmatch` and by `joint_graph_v42`) | ✅ retained | M6.0 hook implementation, upgraded to the A12 hard bound; trunk kept, deterministic Δy head superseded by the flow sampler. |
| ⬜ Production flow-M6 checkpoint + CTRL-arm baseline | The trained weights the product loads | ⬜ | GPU runs: V4.1-B1 (flow-M6) + V4.1-CTRL (deterministic M6 on the waveguide corpus, via `train_m6.py`) for L3-vs-L4 ΔMOS attribution; then V4.1-B5 stochastic battery + C3–C5 evals. |

Explicitly **not** in the product runtime: `m6_discriminator.py` (adversarial route terminated; optional ablation only), `train_m6b.py` (deprecated recipe).

### 2.5 End-to-end joint graph — the product's composition object (new 2026-09-17)

| Product file | Runtime role | Status | Generation process |
|:--|:--|:--|:--|
| `DSS_project/joint_graph_v42.py` | **V4.2-C1 joint compute graph**: wires L1 (frozen control buffer) → M5 Bio-LatentVAE (Zbio + refined_dsp + bio_aux, trainable) → L3 (DirectControlMap → v6 LF → waveguide → 16 kHz y_dsp, frozen) → flow-M6 residual head, composed as `y_final = y_dsp + α·v` (A12 additive residual) | 🟡 structural | Gate suite `verify_v42_c1_joint_graph.py` **28/28 ALL PASS** (CPU structural, L1 PROXY): every trainable module gradient finite/non-None, frozen L1/L3 zero-gradient, residual-connection attribution (detaching y_dsp severs all M5 Head-A gradients — decoder reachable only through the additive residual; encoder also via Zbio conditioning), determinism, no NaN/Inf. **Structural gate on an UNTRAINED graph — synthesis quality not claimed.** Full milestone close + V4.2-C2 joint FT await the V4.1-B1 rental-GPU acceptance. Report: `docs/reports/DSS_V4.2-C1_Joint_Graph_Report.md`. |

This is the single object the product executes end-to-end: after C2 fine-tuning it becomes the shipping graph; for Mode B / C++ it is the export target decomposed into engine (compiled) + exported nets (§6).

### 2.6 Runtime services — the "user-accepted" feedback part of the product

| Product file | Runtime role | Status | Generation process |
|:--|:--|:--|:--|
| `DSS_project/hil_01_feedback_mapper.py` | Interactive channel: NL user feedback ("breathy", "brighter"…) → Zbio subspace adjustments under G-gate decoupling — the product's expressiveness control | ✅ | HIL-01 §9.1 gain table; **re-validated after joint FT (V4.2-D1, ≥ 85% agreement)** before shipping. |
| `DSS_project/hil_03_guardrail.py` | Runtime A10 guardrail: spectral-centroid alarm, quality proxy, Zbio-drift and G-gate integrity monitors, auto-rollback — keeps the product from degenerating into mechanical buzz | ✅ | Thresholds **recalibrated on the joint model (V4.2-D3)**; false-positive < 5% gate. |
| ⬜ Singing-domain scorer v2 | Quality monitor feeding the guardrail (secondary signal; never a lone acceptance metric) | ⬜ | V4.1-C1 scorer v1 on the frozen seed A/B set → v2 trained on the Expanded A/B dataset (V4.1-C2 / DATA-05 campaign); ≥ 85% human agreement. |
| `DSS_project/dss_api_metadata.py` | Render-API metadata surface (M5.5-01) | ✅ frozen | Ships as the product's API description. |
| A17 default-seed config | Deterministic-mode defaults for reproducible product renders | ⬜ (config) | Part of V4.1-B5/A17 contract wiring. |

**"User-accepted" is itself a product requirement:** the product only ships after the Tier-3 human gates pass with statistics (V4.1-01: ΔMOS ≥ +0.5, 95% CI lower bound > 0; V4.2-05: MOS > 3.5 and Δ ≥ +0.5 vs V4.1 with CI; V4.2-09: HIL ≥ 85%) — produced by `annotation_tool/data05_annotator.py` campaigns (toolchain-side).

### 2.7 Mode B / C++ real-time product (post-freeze; all files to be created)

The Python product above is Mode A. The real-time product = exported graphs + new C++ sources (ENG checklists; "trained networks are exported, never rewritten"):

| Planned product component | Contents | Certified by |
|:--|:--|:--|
| Distilled student (Python↔C++ bridge, V4.0-D1/ENG-SYS-02) | FIR/resonator tract with control axes preserved | 9-item V4.0-09 equivalence battery |
| TorchScript/ONNX exports (ENG-AI-01/04) | Flow-M6 sampler (8-step), KAN inverter + zbio projection, (+VAE encoder if ported) | rel-tol match vs torch eval; A17 SHA-256 re-certification after any quantization |
| C++ engine (ENG-L3-01..07, ENG-CTRL-01..04) | JUCE/Eigen Kelly–Lochbaum lattice, B-spline model, damping, nasal coupling, LF interface, lock-free stability guards, causal heads, frame streaming | parity-mode golden vectors; envelope LSD < 2 dB; leakage < 5 ¢; Spearman ≥ 0.95; emits `v40_b*.json` schema |
| C++ system layer (ENG-SYS-01..04) | `processBlock` streaming (zero-alloc), VST3/AU wrapper, RTF ≤ 1.0 benchmark | RTF gate; host round-trip tests |
| C++ test bridge (ENG-TEST-01..04) | Catch2 + pinned Python reference; dual parity/fast builds; CI JSON gate diffing | full matrix + sanitizers |

---

## 3. Product manifest — weights & data the finished product loads (non-code parts)

| Artifact | Produced by (toolchain) | Product use |
|:--|:--|:--|
| `checkpoints/bio_latent_final.pth` (Zbio v1.1, `7fbbc64d3ae38b54`) / `bio_latent_v42_real_final.pth` → superseded by the **joint-FT shipping ckpt** (V4.2-C2, future) | `train_bio_latent.py` | L2 encoder/heads weights |
| Production flow-M6 ckpt (future) | `train_m6_flow.py` rental-GPU run (V4.1-B1) | L4 sampler weights |
| KAN inverter + zbio-projection weights | `train_kan_a2.py` (A2 ensemble, 16/16) + `dss_kan/zbio_projection.py` training (19/19) | L2 reference-audio inversion & anchoring |
| Calibrated B-spline control-point base | V4.0-C2 calibration | L3 default tract posture |
| Frozen W matrices (B1 `W_head·W_cause`, B2 `DirectControlMap.W`) | V4.0-B1/B2 fitting | L3 mapping heads |
| `cross_talk_matrix.json` (M⁻¹) | `measure_cross_talk.py` | L1 pre-decoupling |
| Style/speaker conditioning tables (`style_clusters*` lineage) | `extract_style_clusters.py` / v42 variant | L2 style conditioning |
| Freeze-contract archive (ckpt + config + eval-set checksums, v4.0 tag) | V4.2-D5 | product provenance / reproducibility |

Training-side data (never ships, feeds the trainers): `data03_v40_out/` (41,610 waveguide pairs), `data03_v41_band/` (band targets), `measured_corpus_v42.npz` + `data03_avid_egg/` (REAL EGG), **`data03_b1_geo_labels/geo_proxy_labels_v1.npz` (V4.2-B1 ✅ 2026-09-17: 755/800 FDTD-validated geometry proxy labels ≥ 500 required; 20/20 gates)** — the formerly-missing supervision asset is now built.

---

## 4. Status roll-up: what exists today (2026-09-17) vs. what the product still needs

| Product layer | Files exist & verified | Missing before the product exists |
|:--|:--|:--|
| L1 | all 5 runtime files frozen | waveguide back-end registration in the stream API (D2); optional score→6D front-end |
| L2 | **complete chain**: bio-VAE package + engine adapter frozen; KAN operator **A1 ✅**, A2 training **16/16 ✅**, A3 projection **19/19 ✅**, A4 FDTD re-validation **12/12 ✅**; EGG REAL corpus ✅; B1 proxy labels **✅ 755/800** | joint-FT shipping weights (C2, blocked by V4.1-B1 GPU); formal KAN-ckpt archival |
| L3 | complete forward chain (8 tract files + rollback v6) gate-verified | distilled student (D1) for Mode B |
| L4 | flow renderer + trunk code-complete (smoke 14/14) | production GPU weights (B1 — bundles uploading/extracting now), CTRL-arm baseline, B5 stochastic battery, C3–C5 evals |
| Assembly | `joint_graph_v42.py` **28/28 structural PASS** | trained joint graph (weights from B1 + C2) |
| Services | HIL-01/03 + API metadata | scorer v1/v2, guardrail recalibration (D3), HIL revalidation (D1) |
| Mode B / C++ | — | entire ENG set + exports (post-freeze track) |

**Critical path (unchanged, now nearly unblocked):** V4.1-B1 rental-GPU run (data side complete; upload/extraction verified by `check_remote_state.py`) → V4.1 gates + CTRL arm → V4.2-C2 joint FT on `joint_graph_v42.py` → C3–C6 + HIL D1–D3 → freeze D5 → Mode B/C++.

---

## 5. Explicitly NOT part of the finished product (development toolchain only)

These files **produce or certify** the product but never execute at user-generation time:

| Group | Files (counts) | Role in producing the product |
|:--|:--|:--|
| Trainers | `train_bio_latent.py`, `train_m6_flow.py`, `train_m6.py` (CTRL arm), `train_kan_a2.py`, `train_causal_adapter.py`, `train_diag_adapter.py`, `train_adapter_v2.py`, `dss_train.py` | produce every weight the product loads |
| Verification binaries | `verify_v40_*` (13), `verify_v41_*` (2), `verify_m6_flow_v41.py`, `verify_m3.py`, `verify_m55_*` (4), `verify_bio_latent.py`, `verify_m60_anti_shortcut.py`, `verify_m6_hook.py`, `verify_causal_intervention.py`, `verify_revid3_real.py`, `verify_kan_a1..a4.py` (4), `verify_b1_geo_labels.py`, `verify_v42_c1_joint_graph.py`, `run_antisht_validation.py`, `verify_A5_LF_Interface.m` | certify each product component; their JSON evidence is the freeze-contract record |
| Data pipeline | `data_pipeline/` 34 files (corpus build, 6D extraction, band targets, EGG corpus, **geometry proxy labels `data03_b1_geometry_labels.py`**, S2 audit, QA) | build the corpora/targets the trainers consume; at runtime the flow model carries its band structure internally |
| Human-campaign tooling | `annotation_tool/data05_annotator.py` | produces the A/B datasets behind Tier-3 gates and scorer training |
| Cloud-ops | `setup_autodl.sh`, `run_autodl_setup.sh`, `upload_autodl*.py` (now with `--repair`), `check_remote_state.py`, `launch_upload.cmd`, `v41b1_bundle*` | run the rental-GPU stages |
| Offline validation track | `tract/webster_pinn.py` (DDSP stabilizer explicitly removed at inference), FDTD inside `verify_v40_c4_fdtd_webster.py` | A16-A validation of L3/geometry — never in the render graph |
| Negated / deprecated / legacy | M1 VITS (8 files), M2 (6), M2.1 (5), engine v1–v5 lineage (7) + adapter lineage (5), `train_m6b.py`, `m6_discriminator.py` (ablation-only), `bridge_cq_estimator.py` (failed gates, locked), `enhancement_layer.py`/`tune_enhancement.py` (A9), `differentiable/diff_glottal.py` (LF math reference — replicated inside `source_interface`, not imported), phase harnesses (8), tmp_* smoke intermediates | evidence trails |

---

## 6. Shipped form — how each product component exists in the deliverable (no plaintext source)

The Python repo is the **source of truth that produces** the product; it never ships itself. Each runtime component from §2 materializes in one of the following forms. The governing rule is already fixed by the C++ checklists: **trained networks are exported, never rewritten; algorithmic DSP is re-implemented in compiled C++**.

| Product component (from §2) | Shipped form | Protection / integrity layers |
|:--|:--|:--|
| **Neural nets** — L2 bio-VAE (encoder/heads), KAN inverter + `zbio_projection`, L4 flow-M6 sampler, scorer v2 | **Exported inference graphs**: TorchScript `.pt` or ONNX, loaded by LibTorch / ONNX Runtime in the C++ engine (ENG-AI-01/02/04/05). Optional FP16/INT8 **only if** RTF > 0.05, and quantization re-certifies A17. | Weights are the IP: encrypted serialization (AES) + license-key decryption at load, model watermarking optional. Note an ONNX file strips Python source but the weights remain extractable — encryption/licensing is the real protection layer, not the export format. |
| **DSP / physics engine** — `tract/` chain (waveguide lattice, B-spline geometry, LF interface, stability guards), mapping heads, L1 frame streaming (`dss_control_stream` semantics), the joint graph's frozen L1/L3 path | **Compiled C++17/20** inside the JUCE/Eigen engine (ENG-L3-01..07, ENG-CTRL-01..04, ENG-SYS-01); dual builds — parity (serial IEC-60559, no FMA) for debugging, fast (SIMD/FMA, FTZ/DAZ) for release. | Native compiled code = no plaintext; symbol stripping, optional commercial obfuscator, anti-debug, code signing (mandatory for macOS notarization). Zero-allocation audio-thread rules enforced at build time. |
| **Frozen parameters** — W matrices (B1/B2), calibrated B-spline cp base, M⁻¹ `cross_talk_matrix`, style/speaker tables, A17 default-seed config | **Binary resources** embedded in the plugin/app bundle (flatbuffer/npz-binary/baked C++ constant arrays), or signed sidecar config files. | Small and trivially extractable if plaintext — encrypt if treated as IP; sha256 manifest per artifact (the project's existing checksum convention) for tamper detection. |
| **Runtime services** — HIL-01 NL feedback mapper, HIL-03 guardrail (+scorer-v2 input) | Either (a) compiled in-process C++ modules of the engine/plugin, or (b) **server-side services** behind an API if the product is cloud-hosted. | Option (b) is the strongest protection: code never leaves your servers, users receive only the API. Guardrail thresholds ship as signed, version-pinned config. |
| **Anti-tamper / self-verification** (new, product-level) | Startup golden-vector self-test: embedded parity-mode golden vectors + A17 same-seed output hash; a tampered engine fails the hash and refuses to render. | Direct reuse of the project's existing disciplines (A17 bit-determinism, `v40_b*.json` gate schemas, sha256 manifests) as runtime integrity checks. |
| **Distribution vehicles** | VST3/AU plugin bundles (ENG-SYS-04), standalone JUCE app, or server deployment (Mode A chain as a private service). | Code signing + notarization; installer signatures; license activation. In server mode nothing client-side exists to reverse. |
| **Everything else (§5)** — trainers, verify binaries, data pipeline, corpora, runbooks, freeze-contract archive | **Never ships.** Remains in the private repo as the product's provenance. | — |

**Data-licensing constraint on what may ship at all:** OpenSinger is CC BY-NC-SA (no commercial redistribution — training-data use only, stays internal); AVID is CC-BY-4.0 (attribution). Neither corpus may be embedded in a distributed product; only trained weights derived from them (with the license review done at freeze time, V4.2-D5) go out.

**Two-layer summary:**

1. **Client product (plugin/app):** compiled C++ engine + exported encrypted model graphs + binary parameter resources + startup self-test — zero Python, zero plaintext.
2. **Server product (optional):** the full Mode-A Python chain runs on private infrastructure; end users get an audio API — the strongest form of "not plaintext": the code is never delivered at all.

---

### Maintenance

- Reflects repo state 2026-09-17 (git `f613f01` + uncommitted V4.1-B1 upload/repair WIP: `check_remote_state.py`, `repair_*.log`, tmp_* smoke intermediates). Refresh at: V4.1-B1 GPU completion, V4.2-C2 joint FT, V4.2-D5 freeze.
- Related indexes: `docs/checklists/Project_Causality_V4_Execution_Checklist.md` (component status), `PROJECT_ARTIFACT_INDEX.md` (artifact detail), `VERIFICATION_CRITERIA_INDEX.md` (gate criteria).
