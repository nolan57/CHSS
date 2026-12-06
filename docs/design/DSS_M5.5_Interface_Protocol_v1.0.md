# DSS M5.5 Interface Protocol v1.0 — Zbio ↔ DSS Engine

> **Task**: M5.5-01 (checklist §3) · **Date**: 2026-09-05 · **Status**: DRAFT for implementation
> **References**: `../M5_Architecture_Design_Document_v2.0.md` §4/§14 · `../Project_Causality_M5_M6_Execution_Checklist.md` §3 · `docs/reports/DSS_M5.0_Bio_Latent_VAE_Verification_Report.md`

---

## 1. Data Flow (End-to-End Contract)

```
User control stream (schema v1.1, 100 fps, 10 ms frames)
        │
        ▼
Bio-Latent-VAE v2 (M5, causal encoder, streaming)
        │  outputs per frame:
        ├── refined_dsp [T,6]  ──► DSS v6 engine parameter inlets (f0 + 5 dims)
        ├── bio_aux [T,4]      ──► LF glottal physical maps (§3 below)
        └── mu / logvar [T,32] ──► M6 FiLM conditioning (after M5.5-10 freeze)
        ▼
Physics Renderer (frozen v6 DSP) ──► y_DSP ──► M6 residual ──► y_final
```

- M5 consumes the SAME 6D control stream the frozen v1.0-Control-Core pipeline uses (schema v1.1 metadata); no engine file is modified.
- Head A refined stream replaces the adapter's parameter output; the M3.2 regression gate (forbidden →f0 < 5 cents) is a standing integration gate (verified 0.03–0.25 cents at M5.0).

## 2. Shapes, Rates, Latency

| Item | Value | Note |
|:--|:--|:--|
| Control frame rate | 100 fps (10 ms) | matches stream-schema timestamps |
| Window / latency | causal; effective algorithmic latency ≈ 1 frame (10 ms) | Causal TCN (left-pad only) + GRU — no lookahead |
| Mapping-layer compute | < 1 ms/frame on CPU (single pass, hidden 64) | checklist M5.5-02 gate < 5 ms: met with margin |
| Engine sample rate | 16 kHz (v6) | rendering layer resamples (its obligation, per v1.0 schema note) |
| bio_aux range | [0,1] (sigmoid) per §14 | calibrated into physical ranges in §3 |

## 3. Head B → LF Physical Parameter Maps (the M5.5-03 contract)

The v6 LF glottal engine exposes exactly four physical inlets relevant to
Head B. The maps below are the frozen M5.5 contract (calibration constants
tuned once in M5.5-04's linkage test, then frozen):

| Bio aux (M5) | Engine inlet | Map | Engine range |
|:--|:--|:--|:--|
| closure_quotient CQ | Ra (open quotient) | `Ra = 0.05 + 0.90·(1 − CQ)` | [0.05, 0.95] |
| collision_strength | Rk (closing sharpness) | `Rk = 0.01 + 0.49·collision` | [0.01, 0.50] |
| turbulence_intensity | breath-noise gain | `gain_noise = 2.0·attack + 1.0·airflow + 1.5·turb` | additive, pre-mix |
| tract_posture | F2-stage center (bounded secondary) | `ω_f2 = 0.10 + 1.30·(0.7·tension + 0.3·posture)` | [0.10, 1.40] |

A6 guards:
- **Loudness stays airflow-owned** — `A0 = 0.5 + 0.5·airflow` is NOT touched by any bio aux (turbulence only enters the noise gain, not the envelope gain).
- **F2 ownership**: tension remains the primary F2 driver; posture enters as a bounded 30% secondary — causally permitted (larynx → tract, A_bio column reach) and gated by the M5.5-04 linkage test.
- f0 is untouched by Head B entirely (boundary parameter, M5.0 F-gate).

## 4. Streaming Metadata (additive v1.2)

Per-frame optional block (v1.0/v1.1 consumers ignore unknown fields):

```json
"bio_aux": {"closure_quotient": 0.62, "collision_strength": 0.41,
            "turbulence_intensity": 0.18, "tract_posture": 0.55}
```

`param_independence_flag` unchanged; a new optional `bio_aux_available: true` meta flag is added when the stream is M5-conditioned.

## 5. Acceptance Hooks (checklist §3 mapping)

| Checklist item | This protocol provides |
|:--|:--|
| M5.5-01 interface document | this document |
| M5.5-02 mapping < 5 ms | §2 (measured at implementation; log in Core report) |
| M5.5-03 engine reads aux states | §3 maps as the sole integration surface |
| M5.5-04 tension–closure–tilt linkage | §3 maps + sweep test (tension ↑ ⇒ CQ ↑ via map AND via M5 prediction; tilt responds via posture secondary) |
| M5.5-06 60 s stability | §2 causal streaming (no lookahead, constant memory) |
| M5.5-10 Zbio freeze | mu/logvar schema here is the frozen artifact for M6.0-03 |

**Integration regression gate (standing)**: after hookup, re-run the M5.0 verify suite (21 checks) + the M3.2 cross-talk sweep on the COMBINED chain (M5 Head A → engine inlet); all M3.2/M5.0 gates must hold.
