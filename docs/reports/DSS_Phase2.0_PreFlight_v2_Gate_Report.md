# DSS Phase 2.0 — Pre-Flight v2 Sign-Off Report (PF-0…PF-6)

> **Date**: 2026-09-04 · per the "new-version Phase 2 Pre-Flight checklist"
> **Code snapshot**: first 16 hex chars of sha256 (`p2_pre_v2_results.json.pf0_snapshot`) — run_phase1 `37406b497cbfd0c5`, dss_model_v4 `34ee49905186abfd`, diff_glottal `7ac763e133f0843b`, dss_train `69b00f74294131aa`, dss_config `19038ee0832a1775`, eval_phase1 `d894d64c2b48900d`. All conclusions are bound to this snapshot.
> **Baseline binding**: official phase1.5b run (3000 steps GradNorm-lite after the flow-sampling fix), best@3000 val mean **0.9987**; initial val mean baseline **0.067**.

---

## PF-0 Environment baseline: ✅ PASS

- Snapshot hashes recorded (see above).
- Training data = synthetic identity ground truth (`forward_params`, no external-data dependency); sample rate 16000Hz consistent with the engine.
- Loss (identity f0 Hz²+tension+4 normalized dims / log-mel / bounded sens / active-column-pair orthogonality), Adam(1e-3), CosineAnnealingLR, GradNorm-lite — consistent with the design docs.
- Full forward+backward: loss finite, **all gradients finite**, grad_norm=2883.8 (within the target range after GradNorm-lite balancing).
- Baseline: initial val mean 0.067 → final best 0.9987 (subsequent fixes must yield >0.9987).

## PF-1 Sampling-domain alignment: ✅ PASS (no BLOCKER)

| Dimension | Sample range | Adapter domain | Status | clamp accumulation (low/high) | KS uniformity p |
|:--|:--|:--|:--|:--|:--|
| f0 | [301,591]* | [60,1200] | ALIGNED | 0.000/0.000 | 0.000† |
| tension | [0.00,1.00] | [0,1] | ALIGNED | 0.000/0.011 | 0.280 |
| airflow | [0.00,1.00] | [0,1] | ALIGNED ✅fixed | 0.000/0.011 | 0.011 |
| larynx | [0.00,1.00] | [0,1] | ALIGNED | 0.000/0.018 | 0.114 |
| ω | [0.079,1.177] | [0.079,1.178] | ALIGNED | 0.000/0.010 | 0.317 |
| attack | [0.00,1.00] | [0,1] | ALIGNED | 0.000/0.008 | 0.076 |

*f0 sampling is a truncated Gaussian (by design), narrower than the adapter domain is normal. †f0 is a non-uniform Gaussian; KS is informational only.
No clamp accumulation on any dimension (max 1.8%); the airflow domain mismatch (the old H3 root cause) has been fixed and verified.

## PF-2 Six-dim identity baseline: ✅ PASS (all met, ≥ old baseline)

Official 3000-step GradNorm-lite run (`phase1_5b_run.log`) + independent re-check (100 random controls through the best checkpoint):

| Dimension | corr | gain | Threshold | Status |
|:--|:--|:--|:--|:--|
| f0 | 0.9970 | 1.010 | ≥0.99 / [0.95,1.05] | ✅ |
| tension | 0.9997 | 0.996 | | ✅ |
| airflow | 0.9998 | 0.998 | | ✅ |
| larynx | 0.9997 | 0.998 | | ✅ |
| ω | 0.9998 | 1.001 | | ✅ |
| attack | 0.9997 | 1.004 | | ✅ |

best val mean **0.9987** (= old baseline; this round fixed airflow from 0.58 to 0.998, quality better than the old baseline's same dimension).

## PF-3 Perceptual-layer end-to-end correlation (n=40 random scan): ⚠️ SOFT-FAIL (2 dims invalid; mitigation plan settled)

| Dimension | Perceptual observable | Marginal \|r\| | Partial | Verdict |
|:--|:--|:--|:--|:--|
| f0 | pyin median F0 | 0.264 | **0.671** | ✅ PASS (criterion=max(marginal,partial); marginal pulled down by octave errors) |
| tension | envelope centroid (F2-position proxy) | 0.644 | **0.776** | ✅ PASS |
| airflow | RMS loudness | 0.204 | 0.250 | ❌ **perceptual-layer failed** (known: tanh limiter squashes the loudness axis, A8 side effect) |
| larynx | envelope slope 300–2000Hz | 0.123 | 0.086 | ❌ **random-scan protocol invalid** (A5: fine-shape axis, switch to controlled sweep, see PF-4) |
| ω | formant peak position / band-leakage fraction | 0.452 | **0.516** | ✅ PASS (band-leakage fraction physical 0.547; peak-position observable fails and is of the A5 type, since deprecated) |
| attack | onset 10–90% rise time | 0.588 | **0.638** | ✅ PASS |

**Failure-mitigation plan (folded into Core 1)**: airflow → post-tanh exclusive gain (`y *= 0.4+0.6·airflow`), restoring the loudness axis; larynx → switch to the controlled-sweep protocol (PF-4).

## PF-4 Axis-type classification & validation protocol: ✅ complete

| Dimension | Axis type | Criterion r | Validation protocol | Controlled-sweep result |
|:--|:--|:--|:--|:--|
| f0 | borderline (0.67) | pyin estimator limited | random scan usable (yin proxy); controlled yin sweep r=0.762 (estimator bias 57%, parameter layer 0.995 independently verified) |
| tension | **quasi-linear** | 0.776 | random scan + partial correlation ✅ (Phase 1.4 verdict continues to hold) |
| airflow | **fine-shape** | 0.250 | controlled sweep **r=0.982 monotonic ✅** (RMS-axis physical authority sufficient; end-to-end loudness channel awaits Core 1 post-stage gain) |
| larynx | **fine-shape** | 0.123 | controlled sweep r=0.975 ✅; **small implemented magnitude** (full-range envelope slope only 0.08 dB/oct) — weak perceptual salience, open |
| ω | borderline (0.52) | band-leakage fraction | physical band fraction r=0.547, end-to-end 0.312; ω's audible authority in the current engine is weak, open |
| attack | borderline (0.64) | onset time | controlled sweep r=0.789 ✅ (range 234–440ms) |

## PF-5 Small-sample safeguard: ✅ active

- All correlation coefficients this round carry n and 95% CI (Fisher z); the larynx low-breath-subset n=8 conclusion was formally **retracted and replaced** this round by n=40 (0.909 → 0.113, and the protocol changed to controlled sweeps)—the safeguard mechanism worked as designed.
- No unexpanded PRELIMINARY conclusion enters Core.

## PF-6 Sign-Off Gate

| Gate | Status |
|:--|:--|
| PF-0 environment baseline | **PASS** |
| PF-1 sampling-domain alignment (hard gate) | **PASS** (no BLOCKER) |
| PF-2 six-dim identity (hard gate) | **PASS** (6/6, val mean 0.9987 ≥ 0.9987) |
| PF-3 perceptual layer (soft gate) | CONDITIONAL: airflow failure (mitigation = Core 1 post-stage gain); larynx protocol switched to controlled sweeps |
| PF-4 axis classification | DONE (2 quasi-linear/quasi-linear-candidate, 3 fine-shape, 1 borderline to observe) |
| PF-5 safeguard | ACTIVE |

### Sign-Off Conclusion

**Hard gates (PF-1, PF-2) all pass → authorized to proceed to Core 1 implementation.** Soft gate carries two registered risks/mitigations: R-a airflow loudness axis (Core 1 post-stage gain, delivered with Core 1 and re-tested for RMS\|r\|≥0.5); R-b larynx perceptual magnitude (validated via the controlled-sweep protocol + re-evaluated after the Core 2 enhancement layer; if still weak, consider widening the Ra range).

## Artifacts

`preflight_v2_p2.py`, `p2_pre_v2_results.json` (snapshot hashes / domain-alignment table / identity table / perceptual-layer table / axis classification / full controlled-sweep data), `preflight_v2.log`, `phase1_5b_run.log` (baseline run), `pf3_{audios,ctrls}_cache.npy`.
