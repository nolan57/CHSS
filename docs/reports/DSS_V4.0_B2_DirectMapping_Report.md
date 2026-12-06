# DSS V4.0-B2 Direct Single-Owner 6D → Tract Mapping Verification Report

> **Date**: 2026-09-12 · Engine: v4.0 Kelly–Lochbaum waveguide + cubic B-spline tract parameterization (`BSplineTractModel`, ~70 DOF)
> **Basis**: `docs/checklists/Project_Causality_V4_Execution_Checklist.md` (v0.7) gates for V4.0-B2 (§1.2); `A_GROUP` adjacency (`bio_latent/bio_vae.py:58`); `docs/design/DSS_Architecture_v4.0_Execution_WBS.md`
> **Snapshot**: evidence bound to working tree `DSS_project/` (post commit `5d361bd`); result JSON `v40_b2_results.json`; plot `docs/reports/v40_b2_axes.png`
> **Scope positioning**: implementation-level per-axis causality checks — each tract-owning control axis must be a single-owner of its tract effect (A_GROUP-consistent); physiological fidelity deferred to V4.0-C2 / V4.1-C4.

---

## 1. Engineering Summary

New module `tract/direct_control.py`:

- **`DirectControlMap`** — frozen linear head `W` (70 DOF × 6 control axes) applied to the B1 base control points (`fit_control_points`, /a/):
  - **f0 (Hz, 140–260) → tract LENGTH scaling**: area-profile re-sampling at a ×1.10 tube-length warp (the smooth /a/ profile drawn over a slightly longer tube) → `_area_to_dof_delta` linearized inversion; auto-signed so positive f0 RAISES F1 (shortened-tract proxy); `LEN_SCALE=0.005` per-Hz keeps the effect at +8 Hz per 100 Hz pitch (mild, physical). Observable: **fd F1** (monotone up).
  - **tension → articulation (F2 raise)**: B1's tongue-fronting direction `TENSION_SCALE=0.5`; observable: **fd F2**.
  - **larynx → pharyngeal height + damping**: B1's `_larynx_direction` (pharyngeal lengthening proxy + glottal damping); observable: **fd spectral centroid**.
  - **omega → damping**: `OMEGA_DAMP_SCALE=0.9` (keeps `softplus(cp + 0.5) ≤ 2.0` within the A6 stability ceiling `DAMP_HI=2.0`). The fd solver takes geometry only and is damping-blind, so the omega axis is gated on a **time-domain rendered** observable: `rendered_centroid` = long-term spectral centroid (STFT, Hann-2048) of the 0.8 s LF-excited waveguide output. Observable: **rendered centroid** (monotone down).
  - **airflow / attack**: zero columns (A_GROUP: airflow/expression only). Observable: geometry bit-identical to base.

- `jacobian()` returns the analytic `W` (70 × 6); columns 2 and 5 (airflow/attack) are identically zero.

A1-log deferral (canonical /a/ formant range) is out of B2 scope; B2's four axes are all monotone and measurable on the existing `/a/` base.

## 2. Verification Results

### G1 — Forbidden columns (2 gates)
| Gate | Result | Data |
|:--|:--|:--|
| G1a airflow/attack W-columns exactly zero | ✅ PASS | sum\|W[:,2,5]\| = 0.000e+00 |
| G1b forbidden-only vectors leave geometry bit-identical | ✅ PASS | cp(airflow=0.7) ≡ cp(attack=0.7) ≡ cp_base |

### G2 — Per-axis monotone partial correlations (4 gates, others frozen at mid = 0.5)
| Gate | Result | Data |
|:--|:--|:--|
| G2a f0 → fd F1 (length warp) | ✅ PASS | F1 **704→712 Hz**; Pearson **0.982**, Spearman **1.000** |
| G2b tension → fd F2 | ✅ PASS | F2 **1664→1686 Hz**; Pearson **0.990**, Spearman **1.000** |
| G2c larynx → fd centroid (darken) | ✅ PASS | centroid **1253.9→1249.5 Hz**; Pearson **−1.000**, Spearman **−1.000** |
| G2d omega → rendered centroid (darken) | ✅ PASS | centroid **293.5→292.5 Hz**; Pearson **−1.000**, Spearman **−1.000** |

### G3 — End-to-end (1 gate)
| Gate | Result | Data |
|:--|:--|:--|
| G3 1 s voiced render finite (all axes at mid) | ✅ PASS | max\|p\| = **2.010**; finite |

Info (non-gating): produced profile C2 |d³| = 7.118e-05; W column norms — f0: 0.015, tension: 0.001, larynx: 2.543, omega: 0.016, airflow: 0.0, attack: 0.0.

## 3. Key Findings

1. **f0 per-Hz scaling**: f0 is in Hz (140–260), not [0,1]; a unit column times 200 produces an absurd 200× offset that destroys the profile. `LEN_SCALE=0.005` (offset = 1.0 at f0=200) gives a **physically mild +8 Hz F1 per +100 Hz pitch** (smooth, monotone, Spearman exactly 1.0). The B2 acceptance (`corr ≥ 0.7`) is comfortably met with 0.982/1.000.
2. **fd damping-blind**: the resolvent `reference_tract_transfer(areas, f)` takes geometry only — every damping-axis gate needs a **time-domain rendered** observable. The waveguide's long-term spectral centroid (Hann-2048 STFT) is deterministic (seed-0 LF source) and shows a clean monotone-down centroid (293.5→292.5 Hz) over the full A6-compliant damping range; Spearman −1.000.
3. **A6 cap enforces honesty**: the damping column is clamped to `softplus(offset+0.5) ≤ DAMP_HI=2.0 m⁻¹`, capping `OMEGA_DAMP_SCALE=0.9`. A larger scale would increase the centroid span (e.g., scale 2.0 → 204→196 Hz in the probe) but breaches the stability envelope — deliberately disallowed.
4. **Single-owner semantics per A_GROUP**: omega is expression-only (`A_GROUP row omega = [0,0,0,1]`), meaning its tract-level effect is restricted to **damping** (not geometry/articulation). The direct map encodes this structurally (zero on all other A_GROUP-disjoint controls via zero columns), and the gates verify it (G1).

## 4. Artifacts

- `DSS_project/tract/direct_control.py` — B2 single-owner direct mapping head + `rendered_centroid`
- `DSS_project/verify_v40_b2_direct.py` — binary gate verifier (7/7)
- `DSS_project/v40_b2_results.json` — full numeric evidence (G1–G3 + sweeps)
- `docs/reports/v40_b2_axes.png` — 4-axis response plots (f0→F1, tension→F2, larynx→centroid, omega→rendered centroid)