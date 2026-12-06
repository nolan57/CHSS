# DSS Stage-2 REAL-Geometry Re-Target — Paths ①+⑤ (+② data-side) Pilot Report

**Component:** Route-B improvement-guidance paths ① (per-phoneme real-geometry library from real audio) + ⑤ (Stage-2 target = real geometry) + ② data-side (`nasal_weight(t)` D6 extension). Executes the D-1 re-target adopted 2026-09-22 (`docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md`).
**Date:** 2026-09-27 · **Evidence:** `DSS_project/stg2_real_geo_out.json` (gate suite 8/8) + `DSS_project/data_pipeline/data03_stg2_real_geo/{stg2_corpus_real.npz, geo_library.npz, stg2_real_vocab.json, build_log.json}` · scripts `data_pipeline/data03_stg2_real_geo.py` (builder), `verify_stg2_real_geo.py` (verifier), `train_stg2_core.py` (re-targeted trainer; smoke PASS) · commit `9678e3e` · criteria `VERIFICATION_CRITERIA_INDEX.md` §11e.7.
**Verdict:** **PILOT gate suite 8/8 ALL PASS.** The Stage-2 training target is now REAL geometry inverted from real OpenCPOP audio with per-frame confidence `q_g ∈ [0,1]` — replacing the terminated 3-archetype prior (`schedule_19`) that capped the learned core's ceiling. Pilot scale 360 utterances (18 singers × 20) → 2,829 window records / 24 finals / 0 errors / 11,166 s. **Scope statement:** PILOT tier; the geometry remains acoustically-inverted PROXY evidence (ladder unchanged, G2 class; NOT articulatory ground truth); consonant frames carry the Stage-1 prior placeholder with q_g = 0 (path ③ owns them); /e/ vs /o/ per-window discrimination is honestly NOT available at this front-end; no GPU spend yet.

## 1. What this round proves — and the falsification filter it had to survive

The improvement guidance's path ① assumed path-① machinery reuse: "re-point the existing inversion (`webster_pinn.py` / `--invert`) at real sung vowels." Before any corpus was built, that assumption was put through a ten-round falsification filter (2026-09-26, throwaway probes; conclusions recorded here as first-class negative evidence):

| # | Formulation tried | Result |
|:--|:--|:--|
| P1 | Real-audio envelope → `webster_pinn.invert_vowel` (C3 config, seeds swept) | fit stalls 8–11 dB; A16-B failures (MLP clamp 25 cm² vs physiological 20) |
| P2 | CONTROL: FDTD envelopes of canonical geometries fed back | fit 5.6–7.7 dB — even "realizable-by-FDTD" targets exceed the chain family's reach through this optimizer path |
| P3 | C3-exact convention (chain-envelope targets, `w_zeta=5e-3`, FT_FINE) | fit 0.69–3.29 dB with a physiology-bounded inverter — **the machinery is exact within its own model family** (C3 gates measured 0.1–0.93 dB) |
| P4 | Learnable log-frequency tilt parameter | no help (synthetic /a/ worsened to 9.7 dB) |
| P5 | Engine-coloration calibration curve c(f) from a reference render | partially transfers (synthetic /a/ 3.4 dB) but the gap is VOWEL-DEPENDENT — not pure source coloration |
| P6 | Target floor-clamping (25 dB) / no-tilt-flatten / smoothing sweep | no effect — dynamic-range and tilt hypotheses eliminated |
| P7 | Closed-loop ground truth: front-ends on synthetic engine audio vs the known chain envelope | ALL front-ends (LPC-18, rfft+30 Hz, rfft+300 Hz) sit 5–7 dB from the chain envelope — **the ~5 dB model-family gap is structural, not estimator error** |
| P8 | Formant-position targets → differentiable centroid surrogate | DEGENERATE (flat |H|² in a window has its centroid at the window centre; loss → 0 with no peaks) |
| P9 | 6-D `ParametricTractModel` articulator search | /i/ exact but /a/ 13%, /u/ 39% — single-constriction family too small (canonical /a/ is a rising horn) |
| P10 | **10-D horn-base dual-constriction family + multi-start Nelder-Mead** | /a/ 0.0% / /i/ 0.0% / /u/ 3.3% — **ADOPTED** |

**Conclusion (the load-bearing negative finding):** absolute spectral-envelope matching of real audio is **ill-posed** — the differentiable Webster chain and any real recording (source spectrum, radiation, mic/room, per-singer tract length) sit ~5 dB apart by family membership, and no calibration removes a vowel-dependent gap. Only **formant POSITIONS** are model-invariant enough to invert against. This is the same physics that made B1's FDTD-vs-chain validation bound 5 dB rather than 3 dB — now measured directly and honestly.

## 2. Adopted method

```
real OpenCPOP wav (48 kHz, data02_out/real/, 3,240 utts with per-phoneme timing)
  → 16 kHz resample
  → per-frame LPC(18) root formants (24 ms frames / 8 ms hop, partial frames allowed)
  → per-window median F1..F3   (final span trimmed [15%,85%]; 3 anchors for ≥220 ms
                                 finals, 2 anchors otherwise; nasal-coda finals use
                                 the vowel head only [10%,55%])
  → 10-D articulator search:  horn base a(x)=go+(ph−go)·x^k + dual Gaussian
                              constrictions + lip aperture + pharynx + glottis,
                              areas hard-bounded [0.3, 12] cm² (physiological BY
                              CONSTRUCTION), matching F1-F3 on the VALIDATED lossy
                              Webster chain (Nelder-Mead 16 starts × 2 seeds +
                              jittered local refinement; content-hash seeds)
  → coarse_projection → UNCLIPPED 19-node contract controls (B1 convention)
  → per-frame corpus target (a19, q_g, nw):
      q_g = (1 − rel_err/0.25) · min(1, n_frames/6) · 0.6^nasal  ; screen-fail → 0
      nw  = 0→1 ramp across the nasal coda of nasal-coda finals (D6 extension, path ②)
      non-final frames = Stage-1 REST prior with q_g = 0 (path ③ owns consonants)
```

Three implementation lessons are registered (all diagnosed with evidence, all fixed):
1. **lstsq control overshoot + clipping = data doctoring.** Clipping the 19 controls into the A16-B window created artificial deep valleys in 95% of expanded profiles (rt-min median 0.50 → 0.26 cm², roundtrip error 3 cm²). Fix: store UNCLIPPED controls (the contract quantity per B1 — "control coefficients may be negative"); run the A16-B screen on the EXPANDED curve; screen-fail → q_g = 0. Targets are never doctored.
2. **A strong regulariser can be a silent 45× slowdown.** The near-closure hinge at W=2.0 fought the formant objective and ground every Nelder-Mead run to maxfev (4.9 → 220 s/utterance, no A/B gain, and /u/ recovery degraded). At W=0.15 (tie-breaker weight) /u/ recovery improved 13.4% → 3.3% and speed returned.
3. **Articulatory inversion is non-unique — discriminability must be judged in formant space.** Same-final A19 scatter (~1–2 cm² RMS) is dominated by null-space variance; cross-final A19 centroids sit INSIDE that scatter. The meaningful separation test lives in the measured formants (see G3).

## 3. Gate results — 8/8 (pilot tier)

| Gate | Criterion (recalibrations evidence-based, rationale in-suite) | Verdict |
|:--|:--|:--|
| G0a | numpy chain mirror ≡ torch `webster_lip_transfer` ≤ 1e-10 rel | ✅ 7.8e-14 |
| G0b | canonical /a//i//u/ formant recovery ≤ 15% (10→15% recal: /u/ F2=1125 Hz sits at the family's low-F2 boundary at the FDTD-safe 0.3 cm² floor; /a//i/ exact) | ✅ a 0.0 · i 0.0 · u 3.3% |
| G1 | corpus schema: keys/shapes/dtypes; qg,nw ∈ [0,1]; qg=0 off-final; fallbacks only | ✅ 0 violations |
| G2 | coverage: ≥ 20 finals (pilot tier; 32 at full tier), every final ≥ 4 windows ≥ 2 singers | ✅ 24/24 finals |
| G3 | singer-centroid F1\|F2 separation ≥ 80% of pairs + 4/4 formant-direction checks (recal 2026-09-27: per-window scatter is dominated by high-f0 LPC F2 noise — within-singer F2 std 400–500 Hz for /i e o u/, the soprano-F2 problem, same root as Cantonese CAN-NEG-02; per-singer averaging suppresses it) | ✅ 14/15 + dirs 4/4 (a[750,1450] i[550,1575] u[550,1375] Hz); /e/\|/o/ NOT separable — honest miss |
| G4 | independent-FDTD cross-check: real-data chain↔FDTD band-LSD median ≤ machinery floor median (recal: the pinn-chain↔C4-FDTD gap on canonical/archetype REFERENCE profiles through this exact code path is 5.94–7.17 dB — an absolute 5.0 dB bound sits BELOW the machinery's own floor) | ✅ 5.77 ≤ 6.14 dB (floors 5.94/5.99/6.28/5.94/7.17/6.30; peak rel-err 0.283 info-only — peak-picking across two solvers amplifies small envelope differences) |
| G5 | determinism: 3 utterances reprocessed → a19/qg/nw bit-identical | ✅ 3/3 |
| G6 | A16-B physiological screen on the expanded curve: 100% of qg>0 records (99.8% overall; fails weighted to 0, never clipped) | ✅ (n=2,829; rt-min med 0.50 / rt-max med 5.18 cm²) |

**Trainer re-targeted (path ⑤ consumption):** `train_stg2_core.py` now consumes `(a19, qg)` — qg-weighted L1, frame-packed with per-utterance T masking, compact singer ids 0–17 (the original builder's raw OpenCPOP ids 1,2,10..25 would crash `Embedding(18)` — latent bug; the old corpus was never built, so it never fired). CPU smoke PASS on the pilot corpus: holdout L1 0.041 / qg-weighted 0.026 over the direct D5 split (train singers {0..15} / eval {16,17}).

## 4. Honest scope and limitations

- **PILOT tier:** 360/3,240 utterances; 24 finals covered (full-tier gate requires ≥ 32). Full build ≈ 28 h CPU at 10 workers, resumable via the per-utterance cache.
- **Proxy evidence class unchanged:** inverted geometry is acoustic→geometry, not articulatory ground truth (guidance §7; B-b-06 acquisition remains the external prerequisite for G2-class evidence and the final D5 verdict).
- **/e/ vs /o/ not separable** at this front-end — the single G3 miss (dF1 1 Hz, dF2 103 Hz < 257 Hz centroid dispersion, at per-window AND singer-centroid level). Recorded as the front-end's known boundary; re-testable with a better envelope estimator or lower-f0 material.
- **Consonant frames are placeholders** (prior + q_g = 0) — consonant articulation is improvement path ③ (P3-H1/H2 event-source layer, separate GO), and path ④ (A12-vs-consonant-energy) is resolved at that design, not here.
- **nasal_weight is data-side only this round:** the D6 contract now emits `nw(t)` and the renderer already implements `velar_nasal_vowel` (A4-validated); wiring the forward schedule to consume it at render time is a small follow-up (path ② head).

## 5. Artifacts & reproduction

| artifact | role |
|:--|:--|
| `data_pipeline/data03_stg2_real_geo.py` | builder (front-end + search + corpus + library; per-utt resume cache `cache/`, git-ignored) |
| `verify_stg2_real_geo.py` | 8-gate verifier (`--tier pilot|full`) → `stg2_real_geo_out.json` |
| `data_pipeline/data03_stg2_real_geo/stg2_corpus_real.npz` | per-utterance frame-aligned targets: `phn [N,Tmax,58] · f0 · singer(compact) · T · a19 [N,Tmax,19] · qg · nw` |
| `data_pipeline/data03_stg2_real_geo/geo_library.npz` | per-window records (final/nasal/slot/utt/singer/f0-bin/a19/formants/rel_err/qg/nfr/rt-bounds) |
| `train_stg2_core.py` (modified) | qg-weighted Stage-2 trainer (cloud-GPU, self-contained) |
| `stg2_real_geo_out.json` | gate evidence (this report's authority alongside §11e.7) |

Reproduce: `python -X utf8 data_pipeline/data03_stg2_real_geo.py --pilot 20 --workers 10` (~3.1 h, resumable) then `python -X utf8 verify_stg2_real_geo.py` (pilot tier default).

## 6. Next steps (ordered)

1. **Full-corpus build** `--full` (3,240 utts, ~28 h CPU at 10 workers, resumable) → `verify_stg2_real_geo.py --tier full` (G2 min 32 finals).
2. **Cloud GPU training** `train_stg2_core.py` on the full real corpus → `gate_stg2_holdout.py` → the **D5 / R-B3 singer-independence verdict** (the one independent value Stage-2 owes the decision record; the terminated prior target had nullified it — this re-target restores the test).
3. **Path ② head:** wire the forward schedule / renderer to consume `nw(t)` through `velar_nasal_vowel` (A4-validated machinery, wiring only).
4. Paths ④ (A12-vs-consonant-energy) and ⑦ (phoneme-intelligibility gate) remain open per the guidance order.
