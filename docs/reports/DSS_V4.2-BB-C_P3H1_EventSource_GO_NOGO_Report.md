# DSS V4.2 BB-C1/C1b/C2 — P3-H1 Event-Source Feasibility Chain GO / NO-GO Report

**Component:** Route-B improvement-guidance path ③ (consonant closures + aperiodic source) — the "vowels via geometry, consonants via gesture + event source" feasibility probe (checklist §2.14/§2.15, `docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md` §P3-H1).
**Date:** 2026-09-22→23 · **Scripts:** `DSS_project/verify_bb_c1_event_source.py` (46.5 s CPU) · `verify_bb_c1_gesture_render.py` (50.5 s CPU) · `verify_bb_c1_recognizer.py` (8,414.3 s CPU) · **Evidence:** `bb_c1_event_source.json` · `bb_c1_gesture_render.json` · `bb_c1_recognizer.json` + frozen audit `bb_c1_recognizer_audit_nondiagnostic.json` · `bb_c1_recognizer_go_nogo.json` (GO 2026-09-23 22:34:37).
**Verdict: GO — Feasibility / Engineering Scope ONLY.** BB-C1 4/4 · BB-C1b 12/12 · BB-C2 9/9 ALL PASS. Engine: `bb_c1_recognizer_go_nogo.json`, date 2026-09-23, pass 9/9, verdict GO. **What GO means:** the tested 1-D Kelly–Lochbaum tract + localised aperiodic event-source topology **can generate physically grounded, acoustically structured, stable consonant-event contrasts for the tested Mandarin `/s/` and `/t/` configurations** (with `/a/` vowel reference). It does **not** mean: real-Mandarin-consonant acoustic/perceptual equivalence, human-perceptible intelligibility (deliberately **not** a registered gate — see §4), full Mandarin consonant-inventory coverage, singer-independent lyric intelligibility, or Route-B full-chain lyric readiness. Non-equivalences are itemised in §4. The demo WAVs are honest renders of a clean modal glottal source + event consonants, re-rendered after the P3-H1 perceptual defect-fix.

## 1. Design — expressing consonants by "gesture + localised aperiodic event source"

The Route-B guidance's feasibility claim (§P3-H1) is that consonant contrast can be produced by a **constrained aperiodic source at the constriction junction** inside the L3 waveguide, rather than by waveform-level post-filtering or glottal-boundary noise. Three gates verify the layers in order:

1. **BB-C1 — the event source is real physics, not a post-filter.** A localised aperiodic flow source enters the **Kelly–Lochbaum scattering equations** at the junction between segment `event_node` and `event_node+1` (a positive flow injects `+ρcU/(A_k + A_{k+1})` into **both** outgoing pressure waves, launching the event up- and down-stream). The implementation carries explicit sign, shape, location and velum-clash guards, and **the default-None path is bit-identical to pre-P3-H1** — the P3-H1 feature added nothing to any existing render. The gate cross-checks the event junction → lips transfer against the **independent Webster FDTD (V4.0-C4)** on a not-yet-rendered articulation (alveolar segment 37/44, front cavity 6 seg ≈ 2.4 cm): `/s/` fricative and `/t/` closed-constriction envelopes, plus a uniform-tube control.
2. **BB-C1b — the gesture renderer produces real consonant acoustics.** `/a/-/s/-/a/` and `/a/-/t/-/a/` articulated gestures at FPS=100 (closure → burst / frication → VOT → release) through the same B-b-02 render path (`render_transition_16k`) + **P3-H1 event_source at junction 37**. Acoustic-event gates **G1** (frication duration, frication centroid/spectral peak, closure duration, burst existence, VOT, C-V ratio) and **G2** (F2 transitions on both gestures), plus determinism (seed=0 re-render diff 0.0) + finite renders.
3. **BB-C2 — the renderer's consonants are *recognisable* over a perturbation matrix.** A deterministic, **linear** acoustic recogniser (G3: regularised logistic regression over transparent features — spectral flatness/aperiodicity share, spectral centroid, sibilance share, silence/closure detection, F2 band-centroid) is evaluated **grouped**: 30 configs × {/a/,/s/,/t/} = 90 samples, config as group so a test config's whole phoneme family is never used to fit the scaler/classifier. Gates R1–R6 test recognisability (FER, recall, PER, fold stability, ablation necessity, and three negative controls).

The matrix axes are f0 ∈ {170, 200, 230} Hz × rate ∈ {0.75, 1.0, 1.3} × amp ∈ {0.7, 1.0, 1.4}, with 27 combinations plus 3 geometry perturbations (`geom_n = 3`; constriction center 37, /s/ depth 8e-6, /t/ depth 2.5e-6 m²).

## 2. Results

### 2.1 BB-C1 — event-junction → lips vs independent FDTD: 4/4 PASS

| test | measurement | bound | result |
|:--|:--|:--|:--:|
| E1 s-fricative | LSD 4.42 dB over [150,7000] (speech band 3.92 dB); front-cavity resonance KL [3185] vs FDTD [2274, 3805, 5331] Hz in [2000,6000] | LSD ≤ 5 dB + sibilance resonance in both solvers | ✅ |
| E2 t-closure (closed) | LSD 4.56 dB (speech band 4.52 dB); KL [3131, 4791, 5924] vs FDTD [2439, 3720, 5288] Hz | LSD ≤ 5 dB + resonance in both solvers | ✅ |
| E3 uniform-tube control | LSD 2.19 dB (speech band 2.21 dB); KL peak 480 Hz vs FDTD 481 Hz | LSD ≤ 3 dB + peaks within 5% | ✅ |
| E4 determinism + finite | KL reshape bit-identical, FDTD bit-identical, finite | both solvers deterministic + finite | ✅ |

The ≤ 5 dB window is the project's documented independent-kernel bound (V4.0-C4 T2). Sub-500 Hz static-pressure scope differences between solvers are recorded as info, not gated.

### 2.2 BB-C1b — gesture renderer acoustic events + F2: 12/12 PASS

| gate | meaning | measurement | bound | result |
|:--|:--|:--|:--|:--:|
| G1d | /s/ frication duration | 400 ms | [150, 700] ms | ✅ |
| G1e | /s/ hold centroid | 4310 Hz | [2000, 6000] Hz | ✅ |
| G1f | /s/ hold spectral peak | 4135 Hz | [1500, 5000] Hz | ✅ |
| G1g-s | /s/ C/V rms ratio | 3.81 | [0.2, 5] | ✅ |
| G2a | /s/ onset F2 | 1803 Hz | [1200, 2400] Hz | ✅ |
| G2c | /s/ return F2 | 1825 vs onset 1803 Hz | within return window | ✅ |
| G1a | /t/ closure duration | 80 ms | [40, 200] ms | ✅ |
| G1b | /t/ burst exists | burst rms 20.4 vs closure 0.000 | > 3× | ✅ |
| G1c | /t/ VOT | 50.0 ms | [10, 120] ms | ✅ |
| G1g-t | /t/ burst/vowel rms ratio | 4.74 | [0.2, 5] | ✅ |
| G2d | /t/ burst-F2 locus + return | burst F2 locus 2640 vs vowel 1817 Hz (excursion 823 ≥ 150); return \|1817→1820\| = 3 ≤ 250 Hz | excursion ≥ 150 + return ≤ 250 Hz | ✅ |
| E4 | determinism + finite | seed=0 re-render diff 0.0 | exact | ✅ |

### 2.3 BB-C2 — recogniser gates: 9/9 PASS (n = 90 + 112)

| gate | measurement | bound | result |
|:--|:--|:--|:--:|
| R1 FER_C | held-out /a/ /s/ /t/ acc = 1.000, n = 90 (confusion diagonal 30/30/30) | ≥ 0.90 | ✅ |
| R2 recall | /s/ 1.000, /t/ 1.000 | ≥ 0.85 each | ✅ |
| R3 PER | 0.000 (a,C,a 3-slot reference) | ≤ 0.10 | ✅ |
| R4 fold stability | folds [1.0,1.0,1.0,1.0,1.0], gap 0.000 | ≤ 0.15 | ✅ |
| R5a event separability | /s/ vs /t/ event-window 2-way acc 1.000 (n = 28) | ≥ 0.85 | ✅ |
| R5b-L ablation degrades | full 1.000 vs no-event **0.500** (drop 0.500) and no-constriction **0.893** (drop 0.107) | drops ≥ 0.10 each | ✅ |
| R6a event-label randomisation | pooled acc 0.500 ≤ chance+0.10 (0.60), n = 112, per-round [0.679, 0.536, 0.429, 0.357] over the location-neutral common window | ≤ 0.60 | ✅ |
| R6b amplitude-normalised | amp-norm acc 1.000 within ±0.05 of full 1.000 | within ±0.05 | ✅ |
| R6c no-F0 shortcut | f0-group accs {170: 1.000, 200: 1.000, 230: 1.000}; spread 0.000 ≤ 0.12 — **config F0 is now genuinely threaded into the renderer** (§3.2) | ≤ 0.12 | ✅ |

R5b-X (`node_displaced` 0.929, drop 0.071) is **excluded from the ≥ 0.10 causal hard gate** by decision: the 1-D tube couples an event source at ANY junction through the constriction's transfer function, so displacement cannot isolate source location in this topology. Correct handling — recorded as diagnostic NON-DIAGNOSTIC, not evidence against source localisation, and **no threshold-lowering**:

| ablation | drop | disposition |
|:--|:--:|:--|
| no-event | 0.500 | PASS (≥ 0.10) |
| no-constriction | 0.107 | PASS (≥ 0.10) |
| node-displaced | 0.071 | NON-DIAGNOSTIC / STRUCTURALLY INAPPLICABLE — does not affect P3-H1 GO (see §3.3) |

## 3. Findings & corrections

### 3.1 Perceptual defect-fix (listening test triggered) — the demos were noise-dominated

Listening to the first demo set produced "softer but still noise-like, no distinguishable words". Root-cause chain, each verified before fixing:

1. **Glottal breath-noise floor (principal cause).** The v6 glottal flow model mixes periodic + noise via a learned-condition softmax; the fixed SPEECH airflow/attack (0.4/0.3) used by every render sits near the knee, giving **≈23% noise weight**, which the tract's high-Q resonances then amplify. Rendered-vowel mean normalised autocorrelation at the F0 lag collapsed to **≈0.19–0.24** (the glottal source itself stays ≈0.75–0.79) — i.e. the rendered "vowel" was largely filtered noise.
2. **Event gain interactions.** At the default EVENT_GAIN 4e-4, /s/ C/V → 5.08 and /t/ burst/vowel → 6.17 — both outside the [0.2, 5] band.
3. **Config F0 was dead weight.** `render_word` hardcoded **F0 = 200 Hz** for *all* matrix configs, so R6c's "f0-spread 0.0" was existing-tautological rather than a test.

**Fix (all committed with the evidence):**
- `lf_flow(noise_bias=-6, harmonic_bias=0)` in `tract/source_interface.py` — defaults unchanged, so the zero-noise-fix path is bit-identical; breath-noise softmax weight drops to ≈0.0007 and the rendered vowel autocorr rises to **≈0.93** (demo average 0.73–0.76 @ 16 kHz).
- **EVENT_GAIN 4e-4 → 3e-4** — rebalances the cleaner vowel so /s/ C/V = 3.81 and /t/ burst/vowel = 4.74, both back inside [0.2, 5].
- `render_word(..., f0=None)` + every recognizer call passes `f0=cfg["f0"]` — R6c is now a **live** test (spread 0.000, groups {170, 200, 230} all 1.000; §2.3).
- **G2d recalibrated** (documented in the verifier): for `/a/-C-/a/` with identical flanking vowels, strict downward F2 crossing is not physical; the gate now requires a **burst-F2 locus excursion ≥ 150 Hz** on top of the vowel AND a **return into a 250-Hz window of the onset vowel**. Measured excursion 823 Hz, return 3 Hz.

Demos re-rendered after the fix: **0/90 clipped**, 16 kHz; per-phoneme spectral profile is now contrastive (/a/ flat vowel ca. 2050–2070 Hz centroid; /s/ mid-hold hiss ca. 4300 Hz; /t/ silent closure → burst → vowel). Artifacts (committed): `audio_demos/bb_c1_matrix/{a,s,t}_{0..29}.wav` (90 matrix tokens, the 30 configs of §1) + `audio_demos/bb_c1_a_s_a.wav` / `bb_c1_a_t_a.wav` (canonical gesture demos at f0=200, rate=1.0, amp=1.0) — see §3.5 for what phonemes these correspond to and the informational corpus comparison.

### 3.2 The F0 tautology was a real test-design defect, now closed

Before the fix, R6c passed because every config rendered at F0 200 Hz. After threading, the same gate **still passes** but now measures the recognizer's genuine invariance: endpoint accs 1.000/1.000/1.000 at 170/200/230 Hz with spread 0.000. The recognizer truly ignores F0 because the features are duration-normalised event-window spectral moments, and vowel F2 moves little with f0 in this family.

### 3.3 R5b-X is structurally non-identifiable — recorded, not gated

Within the present 1-D topology, an event source at any junction couples through the same constriction transfer function; node displacement degrades the recognizer only partially (0.929, drop 0.071) and cannot isolate source location. This is **not** evidence that "source location is acoustically irrelevant" — under the current topology/source/features, location sensitivity is not identifiable. Formerly part of the audit run (`bb_c1_recognizer_audit_nondiagnostic.json`), now a diagnostic INFO field, excluded from the ≥ 0.10 causal gate by decision record.

### 3.4 Cache invalidation discipline

The behavioural change to the renderer required a full cache invalidation: matrix + event-realisation caches re-tagged `RENDER_TAG v1 → v2`, old v1 `.npy` files purged, all 9 recognizer gates re-run on freshly rendered audio (~8,414 s CPU). No gate result was carried over from the pre-fix corpus.

### 3.5 Claim-strength bound (informational, not a gate, not a diagnostic) — generated tokens vs real OpenCPOP phoneme acoustics

For reference, the demo syllables are **artificial CVC tokens** (`/a/-/a/-/a/`, `/a/-/s/-/a/`, `/a/-/t/-/a/`), so no word-level original audio exists for them; the **same phonemes** do occur in the real OpenCPOP corpus (48 kHz, 3,240 segments with per-phoneme alignment): 360 real `/s/` and 1,026 real `/t/` phone segments. A quick feature-level comparison (analysis script outside the repo; consonant region incl. transition vs aligned corpus phone windows; 16 kHz, band [150, 7000] Hz) is recorded **for interest only**:

| value (gen q25/med/q75 vs real q25/med/q75) | `/s/` (n=30 vs 360) | `/t/` (n=30 vs 1026) |
|:--|:--|:--|
| spectral centroid (Hz) | 4135 / 4239 / 4455 vs 1691 / 2044 / 2566 | 913 / 1921 / 1970 vs 1501 / 1698 / 2102 |
| spectral peak (Hz) | 3502 / 4099 / 4659 vs 312 / 414 / 597 | 169 / 200 / 231 vs 273 / 356 / 617 |
| sibilance share (>3 kHz) | 0.8 / 0.9 / 0.9 vs 0.2 / 0.3 / 0.4 | 0.1 / 0.2 / 0.3 vs 0.2 / 0.2 / 0.3 |
| duration (s) | 0.3 / 0.4 / 0.6 vs 0.06 / 0.09 / 0.11 | 0.1 / 0.1 / 0.2 vs 0.05 / 0.08 / 0.11 |
| C/V rms ratio | 0.3 / 1.9 / 2.1 vs 0.4 / 0.7 / 1.3 | 0.6 / 0.6 / 0.6 vs 0.8 / 1.2 / 1.4 |
| log-spectral-shape correlation | −0.785 | +0.774 |

Reading (informational only, but consequential for scope): generated `/s/` is a high, clean frication hump (centroid ≈4.2 kHz, sibilance ≈0.9) with a longer hold than typical corpus `/s/`; the corpus label windows also blend into the following vowel (their sub-1 kHz peak is largely the adjacent vowel onset), so the −0.79 shape figure reflects both true spectral differences and label-window boundary mismatch. The comparison is **not a gate and not a diagnostic** — no claim stands or falls on it. What it **does** do: it bounds claim strength. It does **not** prevent the P3-H1 feasibility GO (that GO rests on the §2 machine gates), but it prevents the stronger conclusion "the renderer already closely matches real Mandarin consonantal acoustics" — and it makes `/s/` the named priority for the next-stage real-corpus consonant verification (spectral profile, duration, energy allocation, corpus-integrated coarticulation). Generated `/t/` closure→burst→VOT sits inside the real `/t/` distribution (shape +0.77). These numbers are recorded for the future registered intelligibility gate (path ⑦, §5) and for the corpus-integrated consonant gates that must be registered in the next phase.

## 4. Evidence-class & scope guard

- **Evidence class L1 PROXY / deterministic** — zero trainable parameters, no statistics beyond the pooling of R6a's 4 realisation rounds; every boolean and number derives from the three verifiers + evidence JSON. Reproduce: `python -X utf8 -u verify_bb_c1_event_source.py`, `python -X utf8 -u verify_bb_c1_gesture_render.py`, `python -X utf8 -u verify_bb_c1_recognizer.py` (≈ 140 min CPU; needs identical environment for cache keys).
- **What GO means.** "The 1-D physical tract + parameterised event sources **can generate physically grounded, acoustically structured consonant-event contrasts for the tested Mandarin `/s/` and `/t/` configurations**" — the P3-H1 feasibility claim — is machine-gate-proven **for those tested configurations only**. It is **not** any of the following:
  - **not** acoustic or perceptual equivalence to real Mandarin consonants (see §3.5 — the real-corpus `/s/` distance is large and would have to be closed before any such claim),
  - **not** trained-model recognition (G3 is a deterministic linear classifier by design),
  - **not** MOS / human listening (V4.1-01/04/07),
  - **not** R6a/R6b-style randomisation against a *human* reference (pooled EP 0.5 is at chance by construction — the negative-control design),
  - **not** full Mandarin consonant-inventory coverage (only `/a/`, `/s/`, `/t/` tested),
  - **not** singer-independent lyric intelligibility or Route-B full-chain lyric readiness (Stage-2 corpus integration + path ④ energy question remain open, §5).
- **Human intelligibility is a reported, not registered, criterion.** The demo WAVs are physical-scale renders (peaks ≈1 per write, peak-normalised to headroom 0.9) of a clean modal glottal source + event consonants; they now honestly reflect the model. Statement of scope remains the checklist §2.15 verdict and `bb_c1_recognizer_go_nogo.json`'s `note`.
- **P3-H1 removes no existing guarantee:** `event_node=None` is bit-identical to pre-P3-H1 (verifier asserts it); the default glottal/noise path is unchanged (`noise_bias` defaults to 0); v1-style renders are unaffected.

## 5. Relation to the Route-B plan

- This closes the feasibility side of **improvement-guidance path ③ (consonant closures + aperiodic source)**; it does **not** claim the full implementation — corpus-integrated consonants, aerodynamics, and the A12-vs-consonant-energy question (path ④) remain. Phase boundary: P3-H1 transitions from "mechanism feasibility probe" to "real-corpus integration & scale verification".
- The next phase must **register real-corpus consonant acoustic/intelligibility gates**, with `/s/` as the priority phoneme (§3.5) — spectral profile, duration, energy allocation, and coarticulation in continuous text — before any claim that the renderer matches (not just contrasts) real Mandarin consonants.
- The guidance's ⑦ **phoneme-intelligibility gate** is the place where listening-test criteria would be *registered*; per the decision record this stays open/parked and is not now loaded onto GO.
- Stage-2 (learned corpus core) and B-b-06/05 (target singer + adapter) proceed on their existing schedules; the §3 fixes are self-contained and do not alter `PHN_DIM`, the `m6_flowmatch.py:334` seam, geometry 19→44, or the L3 family.

## 6. Next actions

1. Freeze the GO/NO-GO record: `bb_c1_recognizer_go_nogo.json` is the engine artifact (done 2026-09-23); propagate to the improvement-guidance status table.
2. Reserve the §3.1 listening evidence as the reference sample for a future registered intelligibility gate (path ⑦).
3. Register the phase-transition gates: real-corpus consonant acoustic/intelligibility verification for `/s/` first (spectral profile, duration, energy, coarticulation — §3.5), before any real-phoneme-equivalence claim.
4. Before any corpus-scale consonant work: resolve A12-vs-consonant-energy (path ④) so consonants keep full-scale budget, and scope how fricative/burst noise will ride the L3 solver at scale (path ③).