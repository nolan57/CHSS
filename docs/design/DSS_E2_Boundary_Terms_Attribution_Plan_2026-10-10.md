# E2 Boundary-Terms Sensitivity & Attribution Plan

**Date / Status:** FROZEN 2026-10-10 — pre-registered; assessment-first; **no production code change authorized**
**Authority:** owner review 2026-10-10 of `docs/external_evidence/DSS_Differentiable_Acoustics_External_Registry.md` §4 (E2 design prescription); registry decision 2 is the entry gate
**Companion:** `docs/design/DSS_E1E2_Normative_Design_Record.md` (normative E1/E2 perceptual track — **unchanged** by this plan)
**Mode:** a sensitivity and attribution experiment with clear exit conditions — **not** an early commitment to model upgrade

---

## Naming reconciliation (read first)

- The normative E2 track (Revised Guidance v2) is **local perceptual verification**: E2-01 scored (2026-10-08, `/di/` ABX → E2-B PRIMARY); next = **E2-1 = Local A/B + ABX `/da/` pre-registration DR**. That numbering and scope are **not touched** by this plan.
- This plan's phase IDs **E2-0 … E2-5 are plan-internal** and denote the *synthetic-perturbation / sensitivity-curve* experiment class (What/How checklist §2 E2; registry §4 decision 2). They must never be executed under the normative E2 session series. If the E-track owner prefers, renumber to `E2B-0 … E2B-5` at execution registration — content unchanged.
- Perceptual readouts inside this plan (E2-4) use the normative record's protocol, never invented trials.

## 0. Purpose and non-goals

**Purpose:** determine whether boundary-term perturbations (R2-A lip radiation, R2-B damping) produce **measurable, interpretable, separately attributable** output variation, whether that variation lies inside the product-relevant perceptual band, and whether the measurement instrument has the resolution to distinguish the two mechanisms.

**Non-goals (explicit):** no re-proof of waveguide backpropagation (A1/C2/A3b stand); no port of `zeta_p` into the runtime waveguide; no damping-implementation rewrite; no production code change; no L3/geometry/identity change; no claim that either candidate improves naturalness or Mandarin pronunciation accuracy.

## 1. Objects under test (frozen definitions)

| ID | Object | Baseline (today) | Candidate family | Code seam |
|:--|:--|:--|:--|:--|
| **R2-A** | Lip-end radiation | flat gain `r_lip = −0.95` → radiated = 0.05·p+ (`tract/waveguide.py:37-38`; own attribution `radiation_is_flat_gain: true`) | frequency-dependent Robin / end-correction forms (Lu & Reiss; DSS `zeta_p` kernel exists in `tract/webster_pinn.py:162-174`, inversion path only) | boundary step of `tract/waveguide.py` |
| **R2-B** | Wall damping | fixed default `LOSS_ALPHA = 0.5 m⁻¹` (`tract/waveguide.py:40-42`) | spatially varying per-segment damping profile (Cámara et al. 2026, paper-followed) | existing `forward(damping=…)` per-segment tensor argument |

**Attribution rule (hard):** R2-A and R2-B are **scanned separately in every phase**. A joint arm exists only in E2-4 and only after both single arms pass. Simultaneous change is forbidden outside that pre-registered joint arm — an improved result must remain mechanistically attributable.

## 2. Evidence-layer discipline (owner review 2026-10-10)

**Differentiability ≠ gradient validity ≠ training integration ≠ perceptual benefit.** Each layer requires its own evidence; passing layer 1 never substitutes for layers 2–4.

| Layer | Statement | Status today |
|:--|:--|:--|
| 1. Code-level differentiability | the computation graph supports autograd | ✅ evidenced, **scope-limited** (A1/C2/A3b/C1) — does not mean production training uses it |
| 2. Gradient validity | analytic ≈ finite-difference within tolerance | ✅ for the gates that checked it (A1 G2 `cos ≥ 0.95`); not claimed elsewhere |
| 3. Training integration | production objectives actually flow through the layer | ❌ absent **by decision** (M5 pure VAE; M6 offline `y_dsp`) — a real gap, not a defect; E2 does not change this |
| 4. Perceptual benefit | change improves final naturalness / Mandarin pronunciation accuracy | ❌ **undemonstrated for both candidates** — requires independent speech and perceptual acceptance; never inferable from physics-model metrics |

## 3. Phases (pre-registered; entry = registry §4 decision 2 E2-gate)

| Phase | Experiment content | Pass criteria |
|:--|:--|:--|
| **E2-0** | Fix inputs, reference solution, and existing baseline | Baseline is reproducible (repeat runs within pinned run-to-run tolerance) |
| **E2-1** | Scan damping and radiation parameters **separately** | Output response is stable and interpretable (smooth/bounded response, no NaN or explosion, repeatable across re-runs) |
| **E2-2** | Compare automatic gradients with finite differences | Consistent within pre-registered tolerances |
| **E2-3** | Cross-geometry validation using an **independent reference solution** | Agreement within pre-registered tolerance across geometry families, pitches, and phoneme categories — in-sample improvement is **not** a substitute for generalization |
| **E2-4** | Joint evaluation of acoustic and perceptual metrics | Does not violate existing non-degradation constraints (render readouts C1–C4; identity `d_id` untouched; perceptual readout via the normative E1/E2 protocol) |
| **E2-5** | Submit an independent decision record | Clearly state **PASS**, **FAIL**, or **insufficient evidence** |

**Entry:** E2-0 may start only after this plan is frozen (done) and execution pre-registration pins the remaining numeric tolerances (§9). **Exit:** any phase fail routes to §7.

## 4. R2-A specific checks (frequency-dependent lip radiation)

1. The frequency-response difference between the existing flat gain and each candidate radiation model.
2. The candidate model's impact on **formant positions, peak magnitudes, spectral tilt, and LSD**.
3. Stability across different vocal-tract geometries, different pitches, and different phoneme categories.
4. Whether gradients are bounded, numerically stable, and consistent with an independent reference solution.
5. **LSD reduction alone is insufficient:** a model may improve overall spectral error while damaging formant structure or introducing systematic bias across geometry families.

## 5. R2-B specific checks (configurable damping)

1. Whether the `damping` argument actually affects forward computation — a **placeholder check** (perturb → output must change; an existing interface does not prove the parameter is wired).
2. Whether damping changes produce repeatable, interpretable output differences.
3. Whether gradients agree with finite-difference results.
4. Whether any improvement is independent of changes to the radiation model (attribution rule, §1).

## 6. Instrument-power note (E1 floor condition Δ = 0)

When an experiment produces insufficient output variation, boundary-term contribution **cannot be attributed**. That does **not** mean the candidate mechanisms are ineffective — it means the current experiment lacks discriminative power. E2's sensitivity curves are designed first to confirm whether the **measurement instrument can distinguish these mechanisms**. A floor / insufficient-resolution outcome routes to *fix the instrument*, never to a mechanism verdict (same rule as KAN registry §4.1 rule 4 and registry §4 exit row 3).

## 7. Exit conditions (E2-5 decision record)

| Outcome | Condition | Consequence |
|:--|:--|:--|
| **PASS** (either candidate, separately attributable) | interpretable response + gradient validity + cross-geometry stability + no non-degradation violation | Owner decides whether to open the **L3 boundary-term DR** (radiation first — code available, kernel exists; then damping) |
| **FAIL** | no interpretable/attributable response, or any constraint violated | Close that candidate; preserve evidence; baseline (flat gain + fixed damping) and R1 armor stay |
| **Insufficient evidence** | instrument cannot discriminate (floor, noise, tolerance unpinned) | Fix the instrument and re-register; **no mechanism conclusion, no L3 experiment** |

## 8. Execution constraints (retained verbatim intent — owner review)

1. **Completion of this assessment does not constitute authorization for production implementation.**
2. **Any change involving L3 must first pass a new decision record**, clearly specifying change scope, freeze-contract impact, rollback conditions, and acceptance thresholds.
3. **Boundary:** nothing in this plan demonstrates that either candidate will improve final naturalness or the accuracy of Mandarin pronunciation. That claim requires independent speech and perceptual acceptance and **cannot be inferred from physics-model metrics**.

## 9. Tolerance pre-registration policy

- Tolerances are pinned **before** the phase that consumes them; E2-2 / E2-3 cannot run unpinned.
- In-repo precedents to inherit or consciously deviate from: A1 G2 analytic-vs-finite-difference `cos ≥ 0.95` (`verify_v40_a1_waveguide.py:12`); independent-FDTD cross-check `formant rel err ≤ 15% (first 3)` and `band-LSD [200,3300] median ≤ 5 dB` (`verify_stg2_real_geo.py` G4, B1 convention).
- Radiation/damping-specific tolerances (response-smoothness bounds, per-geometry formant/LSD deltas, gradient-consistency bounds tighter than A1's) are **owned by the execution pre-registration** — deliberately not invented in this frozen plan.
- Metric classes follow strategy §6.6 (revised 2026-10-10): numerical-inversion / physical-consistency / perceptual — scored separately; the perceptual class is never inferred from the other two.

## 10. Execution Pre-Registration — E2B-0 / phase E2-0 (pinned 2026-10-10)

**Namespace:** execution adopts the **E2B-** prefix (per §Naming-reconciliation): this phase runs as `E2B-0`, distinct from the normative perceptual series (E2-01 scored; E2-1 = `/da/` pending). Pinned after an instrument dry-run confirmed the inherited tolerances are met by the baseline inputs (values recorded in the evidence JSON; dry-run LSDs: a 0.769 / i 2.039 / u 1.780 dB, ΔF1 1.5 / 0.3 / 44.9 Hz).

| Item | Pinned value |
|:--|:--|
| Script / evidence | `DSS_project/verify_e2b0_baseline.py` → `DSS_project/verify_e2b0_baseline_out.json` |
| Frozen inputs | canonical `/a/ /i/ /u/` 44-seg profiles via `verify_b_b02.canonical_areas` (sha16 recorded per vowel) · excitation `F0=200.0`, `SPEECH={tension 0.5, airflow 0.4, omega 0.5, larynx_r 0.5, attack 0.3}`, `FRAMES=26`, `FRAME_S=0.01`, seeds (`torch.manual_seed(0)`; LF noise seed 123) |
| Baseline (system under test) | current production boundary terms recorded at run time: flat lip radiation `r_lip = −0.95` (radiated gain 0.05·p+) and fixed damping `LOSS_ALPHA = 0.5` |
| Reference solution (primary, gated) | independent Webster-LIP transfer chain `tract/webster_pinn.webster_lip_transfer` — envelope compare via the B-b-02 Q3 machinery (`verify_b_b02.l3_env / webster_env / lsd / soft_peak`); shares no code with the waveguide |
| Reference solution (secondary, recorded) | time-domain Webster FDTD `verify_v40_c4_fdtd_webster.solve_vowel` (import precedent `verify_stg2_real_geo.py:212`) — values + finiteness recorded; G4-style `formant ≤15% / band-LSD ≤5 dB` **floor-relative evaluation deferred to E2-3** (recalibration note `verify_stg2_real_geo.py:192-199`) |
| **T1 reproducibility** | full baseline render rerun **bit-identical** (`np.array_equal`) **and** impulse-envelope rerun bit-identical, per vowel (precedents: `stg2_prep.py:96-102`; `verify_v40_c4_fdtd_webster.py` T4) |
| **T2 reference agreement** | inherited B-b-02 Q3 thresholds: `max bandnorm-LSD < 3.0 dB` **and** `mean abs ΔF1 < 100 Hz` across the three vowels (`verify_b_b02.py:74-75`) |
| **T3 finiteness** | all render / envelope / FDTD outputs finite |
| **Pass** | T1 ∧ T2 ∧ T3 → E2B-0 PASS unlocks E2-1. **Fail** routes to plan §7 (fix the instrument; no mechanism verdict) |
| Phase scope | E2-0 only — **no parameter scans** (that is E2-1), no gradient checks (E2-2); damping and radiation values are *recorded*, not scanned |

## 11. Execution Pre-Registration — E2-1 separate scans (grid, metrics, stopping) — pinned 2026-10-10, **AUTHORIZED 2026-10-13 → EXECUTED, `STOP-PASS` / E2-1 PASS** (owner directive 2026-10-13 "按建议顺序执行", registered order item 4; evidence `DSS_project/verify_e2b1_scan_out.json`, commit `2e71aa1`)

Owner ruling (README decision log 2026-10-10): E2-1 pre-registration is prepared **in parallel** with the X3 approval materials; this is an execution-order recommendation, **not an approval to run**. The run itself remains gated (registry §4 decision 2 + owner authorization). Phase E2-1 = scan **damping and radiation separately** (hard attribution rule, §3; joint arm only after both singles produce interpretable responses).

**Scope boundary (frozen):** E2-1 scans only the two **existing scalar parameters** — no production code change, no frequency-dependent radiation *form* (Robin/end-correction implementations remain §8 DR territory), no `zeta_p` port, no damping rewrite.

| Item | Pinned value |
|:--|:--|
| Script / evidence (proposed) | `DSS_project/verify_e2b1_scan.py` → `DSS_project/verify_e2b1_scan_out.json` (namespace **E2B-** per §Naming-reconciliation) |
| Frozen inputs | same canonical `/a/ /i/ /u/` + excitation/seeds pins as §10 (E2B-0 chain; sha16 re-verified at run time) |
| **Arm R2-B damping scan** | `LOSS_ALPHA ∈ {0.1, 0.25, 0.5*, 1.0, 2.0}` m⁻¹ (\*baseline), one parameter at a time, radiation held at baseline; **P0 placeholder check first**: `forward(damping=…)` with perturbed array must change output (nonzero Δ envelope) — an existing interface does not prove wiring (§5.1) |
| **Arm R2-A radiation scan** | flat-gain axis `r_lip ∈ {−0.99, −0.975, −0.95*, −0.90, −0.75}` (radiated gain (1+r_lip) ∈ {0.01, 0.025, 0.05\*, 0.10, 0.25}), damping held at baseline |
| Per-point metrics (response curve) | (a) envelope bandnorm-LSD vs **baseline render** (response magnitude); (b) mean abs ΔF1 vs baseline; (c) boundedness: finite outputs, max abs pressure bounded, no frame-over-frame growth; (d) **repeatability: every grid point rerun bit-identical** (T1 discipline); (e) recorded informational: envelope bandnorm-LSD vs the independent Webster-LIP reference (does not move with the scanned waveguide parameter — its constancy is itself an attribution check) |
| Smoothness/interpretability bar (proposed, §9 owner) | response metric continuous in the parameter (no NaN/explosion), neighboring-point deltas same sign or zero (monotone within noise), baseline point reproduces E2B-0 values bit-identically |
| **Stopping conditions** | **STOP-PASS** = P0 placeholder PASS + both arms' curves smooth/bounded/repeatable over ≥4/5 points → E2-1 PASS → E2-2 **pre-registration** next (E2-2/E2-3 still unpinned and unauthorized until their own §9 pre-registration) · **STOP-INSTRUMENT** = NaN/explosion/non-repeatability, or **STOP-FLAT** (Δ=0 across the grid — the E1 floor condition §6) → fix the instrument, **no mechanism verdict** (§6/§7) · **STOP-SPLIT** = one arm interpretable, the other ill-behaved → record the attribution split; ill-behaved arm closes per §7, good arm alone proceeds to E2-2 pre-registration |
| Budget (proposal) | CPU-only, 10 grid points × 3 vowels × rerun on the E2B-0 chain (baseline = 31 s full) → **< 1 h CPU, no GPU, zero production writes** |
| Non-conflation (owner, frozen) | E2-1 gradient/response PASS is **not** consonant-modeling PASS and **never** justifies integrating differentiable acoustics into L3 production training — that requires a separate DR with the L3 freeze hard lock maintained (§8). X3 (real-vs-synthetic consonant diagnostics) determines *which acoustic phenomena need explaining*; E2-1 determines *whether existing physical parameters can stably control them* — passing one says nothing about the other |
| Phase scope | E2-1 scans only; no gradient checks (E2-2), no cross-geometry evaluation (E2-3), no perceptual claims (E2-4), no production implementation (§8) |

---

*Frozen: 2026-10-10 · assessment-first · no production code change authorized*
*Related: registry §4 decisions 2–4 + exit table · strategy §6.5/§6.6 (revised 2026-10-10) · KAN registry §4.1 rule 4 (floor → fix instrument, not a mechanism verdict)*
*No zeta_p port, no damping rewrite, no backprop re-proof is required or authorized by this plan.*
