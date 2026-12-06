
Based on the Phase 1.5 resolution report and the third-party evaluation, here is the execution checklist for the next stage.

### 🚀 Phase 2.0 Execution Checklist: Differentiable Dynamics & Perceptual Gate

**Objective:** Integrate differentiable vocal tract dynamics and an enhancement layer to restore perceptual quality (MOSNet) while maintaining the proven control stability of the 5D system.

**Status:** Phase 1.5 is **PASSED**. The transition from "proving control signal existence" to "proving stable convergence" is complete.
> ## 📌 EXECUTION STATUS (2026-09-04)
> - **Pre-Flight 1 (Human ABX): DEFERRED to end of Phase 2.0 by decision** — will be signed off once on the post-enhancement final timbre (one listening pass covers both the tension-discriminability and MOSNet-proxy criteria). Stimuli: `DSS_project/listen_test/`.
> - **Pre-Flight 2 (airflow gain): ✅ RESOLVED** — root cause was a sampling-range mismatch (v4 sampled airflow [0,2] vs adapter domain [0,1], clamping half the control space); fixed, 3000-step retrain reached **six-dim identity: f0 0.997, tension 1.000, airflow 1.000, larynx 1.000, omega 1.000, attack 1.000/0.99** (val mean 0.9987). New open item: tanh limiter flattens the loudness axis — airflow needs a post-limiter gain stage (folded into Core 1).
> - **Pre-Flight 3 (envelope-slope n=30): ✅ executed with a NEGATIVE result** — n=40 gives partial 0.113, retracting the n=8 preliminary 0.909 (small-sample fluke). Protocol corrected: fine-tilt axes (larynx) require controlled-context sweeps, not random scans (Axiom A5 amendment).
> - **Core 1 design brief issued** (Option A: attack-driven onset glides, no new dimension — recommended; Option B: 7th brightness dim). Awaiting decision before implementation.
> Evidence: `docs/reports/DSS_Phase2.0_PreFlight_Report.md`, `p2_preflight_results.json`; decision log: root `README.md`.
> - **Pre-Flight v2 suite (PF-0..PF-6) executed and SIGNED (2026-09-04)**: hard gates PF-0/PF-1/PF-2 all PASS (six-dim identity corr>=0.997, gain in [0.99,1.01], val mean 0.9987 >= baseline; no domain blockers). Soft gate CONDITIONAL: airflow percept-layer failure (tanh loudness squash -> Core 1 post-limiter gain) and larynx random-scan invalid (fine-shape axis -> controlled sweeps; controlled r=0.975). Core 1 may proceed.
>   Gate report: `docs/reports/DSS_Phase2.0_PreFlight_v2_Gate_Report.md`; data: `p2_pre_v2_results.json` (code snapshot hashes bound).
> - **Core 1 (vocal-tract dynamics + post-limiter gain): ✅ DELIVERED (2026-09-04)** — 3000-step GradNorm-lite run, best val mean 0.9979. Six-dim identity all pass (f0 0.997, tension/airflow/larynx/omega 1.000, attack 1.000/0.99). Airflow loudness channel restored: RMS partial **0.636 ≥ 0.5** (marginal 0.348, residual = resonance-loudness interaction; loudness normalization deferred to Core 2). Onset glides implemented, no verified axis disturbed.
> - **Larynx re-test per strategy**: controlled sweep r=**0.947** ✅ but magnitude still weak (0.08 dB/oct full range) → **Ra-range widening moves to Core 2** as planned.
> Report: `docs/reports/DSS_Phase2.0_Core1_Report.md`.
> - **Module B (Loudness Orthogonalization): ✅ DELIVERED (2026-09-04)** — CycleRMSNormalizer inserted pre-tanh (G<=6, loudness owned by airflow alone; Core-1 post-limiter gain removed as superseded). Airflow->RMS marginal |r|=**0.997** (target >=0.5 exceeded); resonance-loudness coupling severed (RMS vs tension |r|=0.016); tension guardrail partial **0.780 >=0.75** no regression; six-dim identity gains 0.99-1.00.
> - **Module D (MOSNet restoration): ❌ CORRECTED/RETRACTED (2026-09-05)** — the 2.52 score came from a mid-training checkpoint snapshot (quiet dark tones); the final converged v6 scores MOSNet **−1.43** (0% >=1.5). Control track fully passes (six-dim identity, airflow RMS 0.967); perceptual track FAILS for pure-DSP v6. **A10 logged**: MOSNet declines monotonically as identity converges. Decision point (a)/(b)/(c) stands with complete evidence. Correction detail: `docs/reports/DSS_Phase2.0_Core2_Report.md` §8.
> - **Module A/P1 (Larynx ABX): stimuli ready** (`DSS_project/abx_larynx/`, 3 contexts min/max pairs + protocol.json), human sign-off deferred as decided; branch logic (warp vs new observables) preserved. **Module C: stays deferred** per proposal.
> Core 2 report: `docs/reports/DSS_Phase2.0_Core2_Report.md`.
> - **Phase 2.5 (Enhancement Layer): ❌ FALSIFIED, layer NOT adopted (2026-09-04)** — full coordinate-descent search over the 7-param DSP post-filter chain: every viable configuration scored BELOW the un-enhanced baseline (best 1.23 vs bypass 2.52 on 100 samples), and the chain also destroyed control observables (airflow RMS |r| 0.022). New hard constraint **A9**: the MOSNet gap of harmonic-buzz timbres is a timbral-distribution problem, not a post-filtering problem. Enhancement layer params fixed to BYPASS; v6 remains the shipping engine.
> - **Decision point (needs user authorization):** (a) accept MOSNet 2.52 (>1.5 gate met) and proceed to M3 — recommended; (b) authorize a sampling-based neural enhancer (black-box, breaks the non-black-box constraint, GPU-practical); (c) DSP source-enrichment side experiments (uncertain).
> Report: `docs/reports/DSS_Phase2.5_Enhancement_Layer_Report.md`.
> - **P1 ABX RESULT (user listening): DISTINGUISHABLE** — larynx control is perceptually valid as-is; **Module A warp and Ra widening both CANCELLED** (per proposal §4 branch). New adopted observable: envelope-referenced H2−H1 (marginal 0.461 / partial 0.465, span 23.9 dB); raw point-harmonic and slope observables formally retired for larynx.


---

#### 🎯 Pre-Flight Checks (High Priority)

These tasks should be completed or initiated in parallel before the main Phase 2.0 training begins.

1. **Human ABX Sign-off for Tension Control**
    
    - **Goal:** Formally validate the `listen_test/` stimulus set.
    - **Action:** Conduct an informal listening test to confirm that the 38dB Log-Spectral Distance (LSD) translates to clear perceptual differences for a human listener.
    - **Success Criteria:** Listener can reliably distinguish adjacent steps in the tension scan, confirming the objective proxy is valid.
2. **Airflow Gain Investigation**
    
    - **Goal:** Address the remaining open item (gain = 0.58).
    - **Action:** Analyze the gradient norms for the airflow head during Phase 1.5 training. Check if it's still suffering from gradient starvation despite GradNorm-lite.
    - **Hypothesis:** The airflow dimension may require a dedicated loss weight adjustment or a longer, separate training phase.
3. **Expand Envelope Slope Validation Set**
    
    - **Goal:** Increase statistical confidence in the larynx control metric.
    - **Action:** Expand the low-breath subset evaluation from n=8 to n=30+.
    - **Method:** Use deterministic noise and oversample the low-breath region in the validation set to ensure the 0.909 partial correlation is robust.

---

#### 🛠️ Core Phase 2.0 Implementation

These are the main engineering tasks for the phase.

1. **Integrate Differentiable Vocal Tract Dynamics**
    
    - **Goal:** Move beyond static formants to a dynamic, physically-plausible vocal tract model.
    - **Action:** Implement a differentiable filter (e.g., LPC or a formant synthesizer with time-varying coefficients) that can be controlled by the `resonance` and `brightness` dimensions.
    - **Constraint:** Adhere to **Axiom 6 (Single-Pathway Ownership)**. Ensure new dimensions have architecturally distinct pathways to prevent the recurrence of structural coupling.
2. **Develop the Perceptual Enhancement Layer**
    
    - **Goal:** Bridge the gap between the clean DSP output and the natural speech distribution expected by MOSNet.
    - **Action:** Design a lightweight, differentiable post-filter.
    - **Critical Constraint:** **Avoid black-box neural networks** for this layer to preserve the deterministic debuggability of the DSS framework. Consider differentiable signal processing blocks (e.g., a neural excitation filter, a differentiable noise shaper).
3. **Re-activate the MOSNet Perceptual Gate**
    
    - **Goal:** Restore the primary perceptual quality metric.
    - **Action:** Once the enhancement layer is integrated, re-run the MOSNet evaluation.
    - **Success Criteria:** MOSNet score recovers from the paused state (~0.53) to a target > 0.75, indicating the output is now perceptually plausible.

---

#### ⚙️ Methodological & Architectural Mandates

These rules, derived from Phase 1.5 axioms, must be followed throughout Phase 2.0.

- **Optimizer Rule (from Axiom 4):**
    
    - **Mandate:** The **GradNorm-lite** strategy is now mandatory for all multi-head training.
    - **Reason:** Static loss weighting and global gradient clipping are proven to cause "loss-scale-clip starvation." Each loss term's gradient must be normalized independently before summation.
- **Observable Rule (from Axiom 5):**
    
    - **Mandate:** Use **Envelope Slope** (300-2000Hz) as the primary objective for glottal quality (larynx) control.
    - **Deprecation:** Point-wise spectral metrics like raw H2/H1 and Spectral Centroid are deprecated for control tasks due to harmonic-comb interference.
- **Output Rule (from Axiom 8):**
    
    - **Mandate:** A final output limiter (e.g., `tanh`) is required to prevent control-axis gain coupling from polluting loudness metrics.

---

#### ⚠️ Risk Mitigation & Future Planning

- **Risk: Computational Cost of GradNorm-lite**
    
    - **Observation:** The current implementation requires 9 back-propagations per step, increasing training time.
    - **Mitigation:** Evaluate more efficient gradient surgery methods like **PCGrad** as a potential replacement in a future phase to reduce computational overhead.
- **Risk: Enhancement Layer Instability**
    
    - **Observation:** Adding a new learnable layer could introduce new training instabilities.
    - **Mitigation:** Keep the enhancement layer as simple and constrained as possible. Monitor gradient flow into this new layer closely.
- **Future: Full 6D System**
    
    - **Plan:** The integration of `airflow` and the finalization of `resonance`/`brightness` will be the focus of Phase 2.1 and beyond. The architectural principles established here (A4, A5, A6) will be critical for their successful integration.