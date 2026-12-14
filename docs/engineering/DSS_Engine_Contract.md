# DSS Engine Contract (engineering baseline)

> **Status:** current (revised 2026-12-14: C3 restated as the residual FORM with
> a declared ceiling, C5 extended to the canonical carrier/length pair — charter
> 1.0 §3.2, §7 item 3). Companion to `docs/architecture/` and the gate suites.
> This file states only what is enforced by an executable check; prose that is
> not backed by `verify_contract.py` / `verify_smoke.py` /
> `verify_render_golden.py` / `verify_yue_l3_female_carriers.py` does not belong
> here.
>
> Model: CHIMERA's `docs/rust-engine.md` (real-time contract, determinism,
> sample-rate robustness, block-size independence). DSS cannot copy its
> real-time guarantees wholesale because the Python path is offline, so the
> invariants below are the ones DSS actually depends on.

## 1. Frozen invariants

| ID | Invariant | Enforced by | Failure means |
|:--|:--|:--|:--|
| C1 | The renderer holds at 16 / 22.05 / 44.1 / 48 kHz: finite output, audible peak, duration within 15% of the trajectory | `verify_contract.py` | a device-rate change can silence or NaN the voice |
| C2 | Two identical renders are bit-identical | `verify_contract.py`, `verify_render_golden.py` | no evidence can be reproduced; stop and fix determinism first |
| C3 | Flow-M6 residual **form**: `y_final = y_dsp + alpha * dy`, `alpha = ceiling * sigmoid(alpha_raw)` so the neural contribution is an additive residual inside a **declared** ceiling — never an override. The ceiling's **value is a component parameter, not a policy lock** (charter 1.0 §7 item 3, 2026-12-12): `m6_resnet.ALPHA_MAX` must equal `phoneme_component.A12_ALPHA_MAX`, and raising it is an L4 component decision that moves the constant, the component default and this row together | `verify_contract.py`, `verify_smoke.py` (`A12_RESIDUAL`) | the residual became a compensatory override, or two different ceilings are declared in the code |
| C4 | `PHN_DIM = 58` (Stage-2 vocabulary, SP=56 / AP=57) | `verify_smoke.py` | the only permitted Stage-2 edit (conditioning seam) no longer type-checks |
| C5 | Geometry contract: 44x19 B-spline, 44-seg areas floored at 0.3e-4 m²; **on the canonical sentence path the adopted vowel carrier is rendered at its own identity length** (`pcf1_yue_l3_female.json` at `render_sentence_runtime.CANONICAL_TRACT_LEN` = 0.145 m, D-YUE-03) — areas and length travel together | `verify_contract.py`, `verify_smoke.py`, `verify_yue_l3_female_carriers.py` | 19→44 / L3 physics family changed, or a carrier is played at a length it was not solved for |
| C6 | Runtime defaults: `yue` primary, 44100 Hz, `kl44` | `verify_contract.py`, `verify_smoke.py` | D-YUE-01 identity profile or runtime ABI drift |
| C7 | One continuous float32 buffer per sentence (no per-phoneme wav concat) | `verify_contract.py` | Runtime model rule broken |
| G1 | Canonical render hash matches `golden/render_baseline.json` | `verify_render_golden.py` | the canonical sound changed without a re-bless |
| H1 | No build artifacts or >1 MB binaries tracked in git | `verify_smoke.py` | repository hygiene policy broken |

## 2. Running the checks

```bash
cd DSS_project

# every push / PR (fast, no torch):  <1 s
python -X utf8 verify_smoke.py

# before merging renderer / runtime work (torch + scipy):  ~40 s
python -X utf8 verify_contract.py

# after ANY intended sound change: re-bless twice, then verify
python -X utf8 verify_render_golden.py --bless
python -X utf8 verify_render_golden.py

# the canonical voice identity pair (carrier + identity length, C5)
python -X utf8 verify_yue_l3_female_carriers.py
```

Evidence files: `verify_smoke_out.json`, `verify_contract_out.json`,
`verify_render_golden_out.json`, and `golden/render_baseline.json`.

## 3. Change policy

- A change to a frozen invariant is a **decision**, not a bug fix: open a DR,
  record it in `docs/status/DECISION_LOG.md` (and the README summary), then
  update this file and the check in the same commit.
- A re-bless is allowed only for an intended canonical change. The commit
  message must name what changed and why (the two-run determinism check is
  mandatory, exactly as CHIMERA's `CHIMERA_BLESS=1`).
- Perceptual acceptance is **not** covered here. The owner's ear is the verdict
  (PERCEPTUAL AUTHORITY, 2026-12-06); `EP-15` / case A/B/C are advisory inputs to
  it, not a gate over it. This contract only prevents silent engineering drift.

## 4. Deliberate non-goals

- No real-time/zero-allocation guarantee on the Python path (the C++ engine
  carries the RTF evidence: `docs/reports/DSS_ENG-SYS-01_L2L3_Voice_Integration_Report.md`).
- No block-size independence test until the renderer exposes a streaming API;
  the offline `KLRenderer.render()` is the only supported entry.
- No replacement for the 156 acceptance gates; smoke/contract run **in
  addition**, never instead.
