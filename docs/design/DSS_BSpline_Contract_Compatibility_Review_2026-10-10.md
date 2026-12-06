# B-spline Contract-Compatibility Review (D6/D7)

**Date / Status:** 2026-10-10 — REVIEW COMPLETE · verdict **ASSESSMENT-ONLY, NOT IN THE EXECUTION QUEUE** · Path assignment: **undetermined** (Path A not established; see §5)
**Authority:** owner instruction 2026-10-10 ("B-splines should not enter execution unless demonstrated contract-compatible, or a formal DR approves contract modification")
**Parent:** `docs/external_evidence/DSS_External_Evidence_Strategy_2026-10-09.md` §6.5 · **Companion:** `docs/external_evidence/DSS_Differentiable_Acoustics_External_Registry.md` §2.3/§4
**Mode:** read-only inspection of the **actual parameterization, output mapping, and constraint-enforcement sites** — per owner requirement, class names and implementation-file existence alone are insufficient

---

## 0. The dividing line and the decision rules (owner, 2026-10-10)

**Critical question to answer first:** is the B-spline *replacing the geometric representation*, or is it performing *constrained interpolation or fitting on top of* the existing representation?

- Only the latter can prioritize **Path A** (no D6/D7 change).
- If it changes geometric degrees of freedom, knot semantics, geometric mapping, or frozen invariants, it **cannot bypass a DR** on the grounds of being "just a different interpolation method" → **Path B**.

**Two legitimate paths:**

| Path | Condition | Requirements |
|:--|:--|:--|
| **A (preferred)** | No change to the D6/D7 contract | B-spline treated as an isolated experimental candidate; demonstrate that parameterization, geometric mapping, boundary conditions, and output constraints **all comply** with the existing contract; after independent verification, request execution authorization through the existing approval process |
| **B** | Contract change required | **New DR first**, explicitly listing: conflicting clauses · rationale for modification · scope of impact · alternative constraints · rollback plan · acceptance thresholds. No experiment touching frozen constraints executes until the DR is approved and related contract updates completed |

**Execution decision rules:**

| Rule | Criteria | State |
|:--|:--|:--|
| **Execution may proceed** | Contract compatibility confirmed by code and tests; E2 or the corresponding experiment plan pre-registered; independent acceptance metrics and stopping conditions clearly defined; all required authorizations in place | not met |
| **Assessment only** | Theoretically promising, but contract compatibility, gradient validity, or independent benefit not yet demonstrated | **CURRENT STATE** |
| **Execution prohibited** | Known to violate D6/D7 with no approved DR; or violates existing hard constraints without rollback/acceptance mechanisms | applies if executed now |

Literature precedent passing, or a G1–G4 pass, **is not** DSS engineering admission.

## 1. Authority: what D6/D7 actually say

**Authority document:** `docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md`, rev 2.11 (adopted 2026-09-20).

- **D6** (`…Decision_Record.md:61`, restated §10 `:151-156`; checklist mirror `docs/checklists/Project_Causality_V4_Execution_Checklist.md:191`): output `A_19(t)` (19-node CSA) or `B-spline coefficients(t)`; constraints **positivity · volume bounds · smoothness · no implausible jumps · L3 stability · FDTD consistency**; *"Output representation MUST reuse the validated 19-node/B-spline → existing GeometryAdapter → 44-segment L3 chain — Route B must NOT re-invent a geometry representation."*
- **D7** (`:62`, checklist `:192`): modeling target `G_t = f(phoneme_t, 6D_t, context, singer)` — per-frame schedule with per-note/phoneme anchors, never `G = f(phoneme)`.
- **Machine-side freeze record:** `verify_b_b04.py:379-395` — evidence JSON pins `"status": "FROZEN 2026-09-20"` + the contract string incl. `NO new geometry representation`; D7 `"LOCKED 2026-09-20"`.
- **Repo hard lock:** `AGENTS.md` — geometry 19→44 and L3 physics family unchanged "unless a new decision record says so".

**Naming hazard found:** "D6/D7" is overloaded three ways in this repo — (A) this geometry contract · (B) `docs/design/DSS_L6_DVI02_P2P3_Extended_Dimension_DR_2026-10-06.md:47-48` D6/D7 = psychoacoustic bandwidth/depth dimensions · (C) `DSS_Stage2_Runtime_IdentityInput_Contract_Disposition_2026-10-06.md:44` D7 = identity-ledger item. All D6/D7 references must name their source document.

## 2. DSS side — the actual parameterization, mapping, and constraint sites

**Single source of truth of the operator:** `tract/tract_geometry.py:158-174` `bspline_matrix(n_control, n_eval, degree=3)`:

- **Degree:** cubic (`degree=3`, always passed by the adapter).
- **Knot vector:** clamped + uniform interior — `[0]*3 + linspace(0,1, n_control−3+1) + [1]*3` (for n=19: 3 zeros + 17 interior + 3 ones = **23 knots**); evaluation grid `t = linspace(0, 1−1e-5, n_eval)`.
- **Basis:** recursive Cox–de Boor (`tract_geometry.py:141-144`).
- **C++ mirror, bit-exact contract:** `cpp/l3_engine.h:20-22` ("mirror of tract_geometry.py"), pinned by `verify_eng_l3_full.py:8-10,167-173` **G1: `bspline_matrix(19→44, 70→44)` byte-equal (`got.tobytes() == mir.tobytes()`)**.

**Adapter:** `dss_kan/model.py:128-159` `GeometryAdapter(nn.Module)` — input `a19` = 19 **CSA values in m², glottis→lips**; a fixed `(44×19)` basis buffer; `up(a19) = einsum("ij,...j->...i", B, a19)`; `validity(a44)` = finite ∧ `>0` ∧ `min ≥ 5e-6` ∧ `max ≤ 2e-3` m². Inverse direction shares the same matrix: `dss_kan/targets.py:54-59` `lstsq(B, area_44)`.

**Control-point semantics:** `a19` are **B-spline control coefficients (projection coefficients), not literal point samples** — documented and gated by GADJ-EXP (`verify_gadj_exp.py:10-13`: the current adapter is `a44 → lstsq(B) → a19 → B → a44_rec`, an orthogonal projection onto `span(B)` with a *fixed information ceiling*; a point-sample reinterpretation was tested there and gated).

**Producers of a19 (three, all feeding the same `up()`):** KAN inverse head (`dss_kan/model.py:3-5,28-29`, log10-area, clamped `verify_kan_a1.py:227,250`) · least-squares projection of a 44 profile (`targets.py:54-59`) · Route-B archetype blend with hard clamp `np.clip(out, 5e-6, 2e-3)` (`verify_b_b04.py:116-121`).

**Topology vs the freeze:**

- The same `bspline_matrix` **also runs inside frozen L3** — `BSplineTractModel` (`tract_geometry.py:176-192`, 70-DOF = 30 oral + 10 sublingual + 30 damping) maps 70→44 inside `DirectControlMap`; changing the operator therefore hits **both** the D6 representation **and** the L3 family + C++ parity gate.
- `GeometryAdapter` lives in `dss_kan/`, **outside** the C1-2 frozen parameter set (`joint_graph_v42.py:218-228`: only `l3.tract / l3.glottal / l3.waveguide` are `requires_grad=False`), but **inside** the D6 representation lock — two locks, different clauses.
- Consumer of a44: `TractWaveguide` (`tract/waveguide.py:77-85`, `(B, N_SEG)` areas, glottis end index 0).

**Constraint enforcement map:**

| Constraint | Where enforced | Gate |
|:--|:--|:--|
| Positivity + physiological window `[5e-6, 2e-3] m²` | anchor clamp (`verify_b_b04.py:120-121`), `GeometryAdapter.validity` (`model.py:148-155`), softplus construction (`tract_geometry.py:221-226`), KAN output clamps | S1/S2/Q4/C2 (`verify_b_b04.py:212-252,329-341`), `verify_b_b02.py:354-389` (`amin>0`, `amax≤9.5e-4`), A16-B (`verify_kan_a4.py:23,90-94`, incl. `RENDER_FLOOR=1e-5` cubic-undershoot note), GADJ `G-A7` (`verify_gadj_exp.py:32-38`) |
| No implausible jumps / smoothness | 2nd-difference refit weight 1e-4 (certification DR); step/C2 readouts | `verify_b_b02.py` `step_ok`; `frame_stage_max_da19`; A2 `verify_v40_a2_spline.py:6-12` C2-continuity (70-DOF); GADJ `G-A8` no-new-oscillation |
| FDTD consistency | independent Webster-LIP FDTD comparison | `verify_b_b02.py:74-75,320` Q3: `Q3_LSD_MAX=3.0` dB, `Q3_DF1_MAX=100` Hz |
| Round-trip / information ceiling | 44→19→44 mean rel < 5% | S1 (`verify_b_b04.py:212-213`), GADJ `G-A1` |
| Determinism | rebuild bit-identical; GADJ `G-A10` | C2 (`verify_b_b04.py:353-358`), `verify_gadj_exp.py` |
| L3 frozen params | `requires_grad=False` / `grad is None` | C1-2 (`verify_v42_c1_joint_graph.py:147-159`) |
| **Knot ordering** | **no explicit assertion anywhere** — knots are *constructed* clamped/uniform and pinned only bit-exactly by the G1 mirror gate | **GAP** |
| **Monotonicity of a19/a44** | **no monotonic-area constraint exists** (monotone direction checks exist only acoustically: Q2 F1) | **GAP** |

## 3. Candidate side — what is actually known about Cámara et al. 2026's parameterization

- Claim: **"cubic B-spline tract parameterization"** (DAFx 2026, arXiv:2606.04943); **code not found** (searched 2026-10-10 — registry §2.3).
- The **actual knot vector, DOF count, control semantics, and output mapping are unverified** — with code absent and no parameterization extract from the paper registered, there is nothing inspectable beyond the family name.
- The 30–38% LSD reduction claim is measured on *copy-synthesis of sygyt overtone singing* — a different task; registered as motivation only, non-transferable (registry §2.3).

## 4. Compatibility analysis — applying the dividing line

1. **D6 does not freeze "B-spline" as a family name; it freezes THE validated chain** — the exact `bspline_matrix` operator semantics (cubic, clamped-uniform knots, fixed eval grid, 19 control coefficients, `(44×19)` mapping), pinned bit-exactly against the C++ mirror by gate G1, with the identical operator also running 70→44 *inside* frozen L3.
2. Therefore a candidate "cubic B-spline parameterization" is in exactly one of two states:
   - **Operator-identical** (same degree, knots, grid, control semantics) → the experiment has **no delta to evaluate** — vacuous, not an experiment;
   - **Any difference** (degree, knot placement, DOF/free knots, evaluation grid, control-point meaning, output mapping) → it **changes the frozen operator** → collides with D6's "MUST reuse the validated chain / NOT re-invent" clause, breaks the 70→44 shared operator inside L3, breaks C++ G1 parity, and invalidates every gate listed in §2 → **Path B territory (new DR)**.
3. **Constrained interpolation on top of the existing representation** (i.e., only producing different `a19` coefficient values while keeping the operator) is Path A-eligible — but that is the **status quo** (three a19 producers already compete there) and is **not** what Cámara et al. propose; their proposal, as described, is a parameterization change.
4. **Evidence gap:** the candidate's actual parameterization is unverified (code ✗, no paper extract registered). Per the owner's rule, the Path A/B distinction cannot be made from the family name — so **Path A is not established**, and the admission status defaults to *assessment-only*; executing now would fall under *execution prohibited* (known D6/D7 touch without an approved DR).
5. **Related precedent:** a prior reinterpretation of this operator's semantics (point-sample vs projection coefficients) was already run through the GADJ-EXP battery and gated with an explicit information-ceiling finding (`verify_gadj_exp.py:10-13`) — precedent that parameterization-*semantics* changes in this exact spot are treated as experiments requiring their own gates, not as free variation.

## 5. Verdict and disposition

- **B-spline is NOT in the execution queue.** The R2 candidate queue remains exactly **radiation (R2-A) + damping (R2-B)** — unchanged; B-spline was never part of it (registry §4 decision 2).
- **Status = assessment-only** under decision rule 2 (§0); lifts only when either:
  - **Path A:** candidate parameterization evidence (paper equations and/or code) is registered → operator-level compatibility matrix vs `bspline_matrix` (degree, knots, grid, control semantics, output window) → all rows "identical" = vacuous / any row "differs" = route flips to Path B → independent verification → authorization via existing approval process; **or**
  - **Path B:** a new DR is written and approved with the owner's six required contents (conflicting clauses · rationale · scope of impact · alternative constraints · rollback plan · acceptance thresholds) + contract updates completed.
- **Rationale retained:** "a literature precedent has passed" must never be re-read as "DSS engineering admission has been granted".

## 6. Proposed admission gates (owner's six) — PROPOSED, DO NOT EXIST, NOT PASSED

> These are **proposed execution gates**. They do not imply that these gates currently exist in DSS or have already been passed. **Namespace:** distinct from the strategy §5 G1–G4 architectural-admission gates and from the `VERIFICATION_CRITERIA_INDEX` G0–G15 family; executing under these labels requires their own pre-registration.

| Proposed gate | What must be demonstrated | If not met |
|:--|:--|:--|
| **G1. Contract compatibility** | Does not violate D6/D7 geometric definitions, boundaries, and invariants | Execution prohibited, or a new DR is required |
| **G2. Parameter identifiability** | Control points, knots, and spline order do not introduce unidentifiable degrees of freedom | Restrict the parameter space or redesign |
| **G3. Geometric validity** | Outputs satisfy positive area, knot ordering, smoothness, and established geometric constraints | Candidate rejected |
| **G4. Numerical stability** | Forward pass, gradients, and finite-difference cross-validation meet pre-registered tolerances | Cannot enter training |
| **G5. Independent benefit** | Improves target metrics on an independent hold-out set without degrading other hard metrics — *"it is more flexible, therefore better" is not accepted* | Argument rejected |
| **G6. Execution authorization** | Experiment scope, data, metrics, stopping conditions, and rollback plan documented and approved | Remains assessment-only |

**G2 and G3 are especially important:** local control is the advantage of B-splines, but the added degrees of freedom may also produce geometric oscillations, local overfitting, or violations of existing nodal geometric constraints. DSS-side hooks already exist to build them on: GADJ `G-A8` (no new oscillation), A16-B window screen, S1 round-trip, positivity/window gates (§2) — **but the gates-as-such are not yet defined or run.** Note also the two enforcement gaps found in §2 (no explicit knot-ordering assertion, no monotonicity constraint): a G3 implementation would need to close them first.

---

*Review complete: 2026-10-10 · mode: assessment-only (read-only inspection, zero code/gate/contract changes)*
*Verdict: not in execution queue · Path A not established (candidate parameterization unverified) · Path B requires an approved DR*
*Related: strategy §6.5 (rev. 2026-10-10 rev2) + §5.5 binding note · registry §2.3/§3/§4 · Route-B DR rev 2.11 D6/D7 · verify_b_b04.py freeze record*
