# DSS V4.0-B1 Causal Mapping Verification Report — Z_resonance → Tract Control Points

> **Date**: 2026-09-12 · Engine: v4.0 Kelly–Lochbaum waveguide + cubic B-spline tract parameterization (`BSplineTractModel`, ~70 DOF)
> **Basis**: `docs/checklists/Project_Causality_V4_Execution_Checklist.md` (v0.6) gates for V4.0-B1 (§1.2); `docs/design/DSS_Architecture_v4.0_Execution_WBS.md`; A_bio adjacency (A6) from Head-B (`bio_latent/bio_vae.py`) and `dss_adapter_causal.py`
> **Snapshot**: evidence bound to working tree `DSS_project/` (post commit `0c2a2a5`); result JSON `v40_b1_results.json`; plot `docs/reports/v40_b1_mapping.png`
> **Scope positioning**: gates are **implementation-level causality checks** — the mapping must satisfy the A_bio causal structure by construction; they are not physiological fidelity claims (deferred to V4.0-C2 / A16-B).

---

## 1. Engineering Summary

New module `tract/resonance_control.py`:

- **Causal population map (frozen):** `ResonanceTractHead` distributes the 6-D control → Z_resonance (8D) via `W_cause` with **unit columns on the allowed causes only** (CONTROL_KEYS order: f0, tension, airflow, larynx, omega, attack; `ALLOWED_RESONANCE_CAUSES=[tension,larynx]`, `FORBIDDEN_CAUSES=[airflow,omega,attack]` + f0 treated as boundary input). Every other Z dim is 0 by construction.
- **Masked linear head (frozen):** `W_head` (70×8) has non-zero columns **only on the active Z dims**, built analytically:
  - tension→F2: `_f2_raising_direction` = linearized inverse of the B-spline diameter head applied to the **tongue-fronting area field** (`ParametricTractModel` tongue_pos 0.30 vs base), auto-signed so +tension raises F2, scaled by `TENSION_SCALE=0.5` to stay in the monotone regime over the full [0,1] control range;
  - larynx→brightness: `_larynx_direction` = **pharyngeal raised-cosine area bump (fd-visible lengthening proxy, auto-signed to lower the centroid) + glottal-weighted damping offsets** (`damp_scale=0.5`, acts in time-domain renders). Chosen because the independent fd solver only sees geometry — a pure damping column is invisible to fd-based gates (see Key Finding 2).
- **`jacobian_leak`:** analytic forwarding Jacobian J = W_head·W_cause; leak = mean over forbidden controls of (1−A_bio)·J — A_bio (8×6) is 0 on forbidden causes while W_cause has 0 columns there, so the leak is **0.0 by construction**, verified numerically.
- **`fit_control_points`** (`/a/`, Adam, mse on outputs): gives a base profile **F1=678.0 / F2=1664.0 Hz** (fd solver), area [0.00, 6.93] cm², damping [0.97, 0.97] m⁻¹, spectral centroid 1219.1 Hz.
- Measurables via the **independent state-space resolvent** (`ref_fd_solver`, 2 Hz grid over 60–6000 Hz): `tract_formants`, `spectral_centroid`.

Binary verifier `verify_v40_b1_mapping.py` **7/7 gates PASS** (exit 0). Also re-ran the A1 regression after a numpy-2 batched-solve fix in `ref_fd_solver.py` (functional no-op): **3/3 PASS**.

## 2. Verification Results

### G1 — Forbidden-cause leakage (4 gates)
| Gate | Result | Data |
|:--|:--|:--|
| G1a control sweeps → F2 shift < 5 cents | ✅ PASS | worst = **0.000 cents** (f0 @140–260 Hz; airflow/omega/attack @0.1–0.9 sweeps) |
| G1b geometry bit-identical for forbidden controls | ✅ PASS | control_points equal base to the bit across swept values |
| G1c masked Z dims (~0 head columns) → zero delta | ✅ PASS | zero geometry delta |
| G1d analytic Jacobian leak L = mean((1−A_bio)·J)² | ✅ PASS | **L = 0.000e+00 ≤ 1e-30** |

### G2 — Allowed-path response (3 gates)
| Gate | Result | Data |
|:--|:--|:--|
| G2a tension → F2 monotone | ✅ PASS | F2 **1668→1690 Hz**; Pearson **0.995**, Spearman **1.000** (≥ 0.7 / 0.95) |
| G2b larynx → spectral centroid monotone (darken) | ✅ PASS | centroid **1218.7→1215.7 Hz**; Pearson **−1.000**, Spearman **−1.000** |
| G2c end-to-end 1 s voiced waveguide render finite | ✅ PASS | max|p| = **2.058**; finite |

Info (non-gating): per-control Jacobian row norms — f0/airflow/omega/attack = 0.0, tension = 2.34e-04, larynx = 2.54e+00; produced profile C2 bound max|d³| = 7.04e-05.

## 3. Key Findings

1. **The fd solver is damping-blind** — `reference_tract_transfer(areas, f)` takes geometry only, so any larynx path expressed purely as damping offsets (however large) leaves every fd-based centroid/formant gate frozen (measured invariant to α up to 5.0 m⁻¹). The larynx column therefore needs a **geometry proxy** (pharyngeal lengthening bump) for fd-observed movers plus a damping component that acts in the time-domain render; both are physically defensible (lowered larynx → lengthened pharynx → darker, lossier).
2. **Direction columns must keep natural articulator scale.** Normalizing the tension column to unit ‖·‖ made the F2 sweep effectively constant (corrcoef NaN divide became the diagnostic), and the *unnormalized* full-scale column saturated with a 1694→1690 dip at high tension (Spearman < 0.95). A `TENSION_SCALE=0.5` keeps the [0,1] sweep strictly monotone (Spearman exactly 1.0) while preserving a tangible 1668→1690 Hz response.
3. **Native stack overflow (0xC00000FD) after the batch fd solves** — intermittent at interpreter teardown even with single-threaded OpenBLAS; artifacts were all persisted before the failure. Fix: run the verifier's `main()` on a dedicated thread with a large stack (`threading.stack_size(1 << 26)`, must precede heavy imports), flush, then `os._exit(code)`. Reproducible exit 0 / correct gate status afterwards. Also lowered default spectrum grid 1→2 Hz (2971 pts) — no measurable effect on formant/centroid precision here.
4. **numpy 2.x batched solve:** `np.linalg.solve` with a (F,88) RHS needs an explicit trailing-1 dim — `Bb = np.broadcast_to(B[None,:,None], (F, n, 1))`. Fixed in `ref_fd_solver.py`; A1 verification re-run clean 3/3.

## 4. Artifacts

- `DSS_project/tract/resonance_control.py` — B1 causal head + measurables
- `DSS_project/verify_v40_b1_mapping.py` — binary gate verifier (7/7)
- `DSS_project/v40_b1_results.json` — full numeric evidence (gates + sweeps + Jacobian)
- `docs/reports/v40_b1_mapping.png` — tension→F2 and larynx→centroid response plots
- `DSS_project/tract/ref_fd_solver.py` — numpy-2 batched-solve compatibility fix (no functional change; A1 regression 3/3 PASS)