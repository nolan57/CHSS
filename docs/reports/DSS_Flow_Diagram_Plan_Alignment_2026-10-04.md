# Flow-Diagram ↔ v4.0 Plan ↔ Legacy Diagrams — Alignment Analysis

**Date:** 2026-10-04 · **Scope:** alignment of `docs/design/diagrams/DSS_V4_2_Executable_Object_Render_Flow.svg` (component-era executable flow) against (a) `Diagrams_and_Visuals/` legacy diagrams and (b) `docs/design/DSS_Architecture_v4.0_Plan.md` · **Method:** full-text extraction of all three legacy SVGs, section-by-section reading of the plan (incl. the 2026-10-03 §12 patch), comparison against the code-accurate flow diagram (grounded in `dss_runtime.py` / `phoneme_executable.py` / `kl_renderer.py` / `render_word_example.py` at `a258b2d`).

---

## 1. The artifacts and their eras

| Artifact | Era it depicts | Role |
|:--|:--|:--|
| `docs/design/diagrams/DSS_V4_2_Executable_Object_Render_Flow.svg` (new) | V4.2 component era (2026-10-03/04) | **current** executable render flow, code-accurate |
| `Diagrams_and_Visuals/DSS_Complete_Architecture_Diagram.svg` / `Diagrams_and_Visuals/DSS_Complete_Architecture_Diagram_v4.1_D-A1.svg` | D-A9 era (2026-09-30; the D-A1 file adds one rev banner, otherwise textually identical) | era snapshot: v3 baseline + v4 upgrade + Route-B, L4-as-primary inference |
| `Diagrams_and_Visuals/DSS_End_to_End_Flow_Diagram.svg` | same era (per-stage flow + gates; "C++ DONE" markers) | era snapshot: one-render inference loop, **16 kHz** final output |
| `DSS_Architecture_v4.0_Plan.md` §1–§11 | v4.0 planning baseline (2026-09-11, WBS v0.4 era) | plan: L1 frozen / L2 KAN bio-inversion / L3 dual-track / L4 flow-match residual |
| `DSS_Architecture_v4.0_Plan.md` §12 (v4.0-R3, 2026-10-03) | component era (patched by commit `816083a`) | **current** alignment section: hierarchical singing realization contracts |

## 2. Alignment matrix

| Item | Flow diagram (V4.2) | Complete Architecture (D-A9 rev) | End-to-End Flow | Plan §3/§4 | Plan §12 (R3) | Verdict |
|:--|:--|:--|:--|:--|:--|:--|
| D6: 19-node/B-spline → GeometryAdapter → 44-seg | ✓ (44-seg lattice) | ✓ FROZEN box | ✓ (⑤) | ✓ (tract geometry proxy) | ✓ | **ALIGNED — all five** |
| L3 = v6 LF + KL waveguide | ✓ (4-stage chain u_lat→f_lip→p_out→norm) | ✓ | ✓ (⑦) | ✓ Track-A | ✓ "physics-grounded Component realization" | **ALIGNED** |
| PHN1 phoneme timeline / score+lyrics input | ✓ (phonology → PHN1) | ✓ (Score IR) | ✓ (②③) | implicit | ✓ (#4 score binds to Trajectory) | **ALIGNED** |
| 6D expression controls | ✓ as renderer `lf_controls` input | ✓ (L1 FROZEN produces 6D) | ✓ (④a) | ✓ L1 FROZEN | — | **ALIGNED** — flow diagram abstracts the producer (component era: trained-free rule chain per B-b-03 / L1 engine); not a contradiction |
| Route-B bypass (geometry direct to L3, around Zbio) | ✓ (no L2 drawn at all) | ✓ explicit bypass arrow | ✓ | ✗ (§3 chain still routes through L2) | ✓ (components are the route) | **ALIGNED direction; §3 view superseded by Route-B decision** |
| L2 Zbio / bio-inversion **in the render path** | ✗ absent | ✓ (Zbio conditioning into L3/L4) | ✓ (⑥) | ✓ (§4.2 KAN inverter "NEW") | ✓ (kept as asset + frozen-Zbio lock, §12.5) | **DIVERGENT** — physics render path has no L2; Zbio lives in the parallel neural/joint track. Recorded decision chain: Route-B bypass (09-20) → component era. |
| L4 neural residual **in the inference main path** | ✗ absent | ✓ "D-A1 primary … carries vowel identity per voice" + shared NSF vocoder | ✓ (⑧ `y_final = y_dsp + α·v`) | ✓ (§4.4) | **repositioned**: "A12 residual = Realization quality (not identity)", "Flow-M6/NSF = Learning skin/texture" (§12.1) | **DIVERGENT — superseded, not drifting**: M6B termination (09-15) → Route-B physics-first (09-20) → D-A9 honest non-adoption (09-30) → P0 identity-on-H(f) (10-03) → §12 repositioning (10-03). The flow diagram matches §12, not §3/§4.4. |
| Final output rate | ✓ continuous 44.1/48 kHz | ~ (NSF 44.1k listening instrument on the L4 line) | ✗ **16 kHz** (⑨) | — | ✓ (§12.2 #2 continuous, no frame concat) | **End-to-End diagram SUPERSEDED** (pulse-render fix `a42821f`/`61757a0`) |
| Identity authority | ✓ geo-lib `formants_meas` + AcousticState H(f), I1, Gate B 50/50 | "L4 carries vowel identity per voice" (D-A9 per-voice finding) | — | — | ✓ "G1≠G2 geometry — Component vs measured formants" | **DIVERGENT locus across eras** — both are recorded measurements on different tracks (dA9 chain vs component chain); citations must carry the track label. |
| Executable object layer (PCA-3 lifecycle, PCA-R objects, AcousticState, refs-only composition) | ✓ core | ✗ | ✗ | ✗ | ✓ (`render(ComponentState)`, composition layers §12.2 #1/#3) | **ALIGNED via §12** |
| Composition stack (syllable→word→sentence→singing) | ✓ | ✗ | ✗ | ✗ | ✓ (§12.2 #3, training order P0–P6 §12.3) | **ALIGNED via §12** |
| F0 coverage 80–700 + regime certificates | ✓ (glide + Gate B panel) | — | — | — | ✓ (§12.4, grid 120/385 …) | **ALIGNED via §12** |
| HIL loop / offline validation (FDTD cross-check) / KAN inverse off-path / target-singer adaptation | ✗ (out of scope) | ✓ | ✓ (⑩⑪⑫) | ✓ | — | **SCOPE difference** — the flow diagram covers the executable render path only; no contradiction |
| A12 α≤0.3 lock | n/a (no L4 in path) | ✓ | ✓ | ✓ | ✓ (§12.5 retained) | consistent |
| C++ counterpart markings | ✓ (eng_l3_full annotation) | — | ✓ ("C++ DONE") | — | — | aligned |

## 3. The decision chains behind each divergence (none is undocumented)

1. **L4 in inference → physics-first render**: `40abab3`-era M6B termination (2026-09-15, negative evidence) → Route-B ADOPTED (09-20) → D-A9 head-to-head with **honest non-adoption** (09-30: numeric convergence ≠ perceptual parity; ceiling confirmed two ways) → P0 dual-domain identity (10-03) → hierarchical singing realization ADOPTED + plan §12 patch (10-03).
2. **16 kHz → continuous 44.1/48 kHz**: pulse-render artifact invalidated and fixed (`a42821f`, `61757a0`, 10-03) → §12.2 #2.
3. **Identity locus**: D-A9 per-voice L4 finding (09-30) vs component-era geo-lib `formants_meas` authority (component freeze 10-02; P0 10-03). Different chains, both first-class measurements — "intelligibility-lives-in-L4" is a dA9-chain ablation result, not a property of the component chain.
4. **L2/Zbio out of the render path**: Route-B bypass (09-20) + component era; Zbio retained FROZEN for the neural/joint track (§12.5).

## 4. Verdict

- **Core physics & product contracts: ALIGNED across all artifacts** — D6 geometry family, L3 KL chain, PHN1, 6D controls, F0 80–700, continuous 44.1/48 kHz, no-wav-concat, composition hierarchy, `render(ComponentState)`.
- **Inference-path composition: DIVERGENT between the component-era flow diagram and the legacy diagrams / plan §3–§4.4 — and every divergence traces to a recorded decision** (§3 above). The newest plan section (§12, 2026-10-03) is the alignment anchor and matches the flow diagram.
- **Legacy status**: `Diagrams_and_Visuals/` SVGs are D-A9-era snapshots (their own rev banner says so); the End-to-End diagram's 16 kHz output and L4-as-identity lines are superseded. They remain valid as era evidence and should be cited as such.
- **Plan §3/§4.4 vs §12**: internal to the plan, §12 supersedes the L4-in-inference reading but the older text is not rewritten. Registered suggestion (not executed — historical plan doc): add a one-line "superseded-in-part by §12 + Route-B DR" note at §3/§4.4 headers. Current citation rule: for the component-era product path, cite §12 + the flow diagram; for the neural/joint track, cite §3/§4 with the D-A9 status.

## 5. Practical citation rule (effective immediately)

- **Component-era product path** (what ships): flow diagram + composition-stack diagram + plan §12 + lifecycle report.
- **Neural/joint track** (parallel, non-production): plan §3/§4 + D-A9 report + V4.1 evidence.
- **Legacy diagrams**: era snapshots; always cite with the D-A9 banner era, never as the current architecture.
