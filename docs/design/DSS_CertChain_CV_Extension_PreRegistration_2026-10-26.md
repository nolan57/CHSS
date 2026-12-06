# DSS Certification-Chain Work Package — CV Extension Pre-Registration
# (PCF1 finals → CV full syllables; ruling DR-2-HYB-001 route 2, root fix)

**Document ID:** DSS-CERTCHAIN-CV-EXT-001 (pre-registration)

**Date:** 2026-10-26

**Status:** PRE-REGISTERED — **M2 EXECUTED 2026-10-26** (review GO); M1 arithmetic corrected; M3a split out; subsequent milestones gated on per-milestone principal go (house rule: no phase proceeds to experiment without its Research Audit; this document IS the audit).

**Authority chain:**
1. **Ruling DR-2-HYB-001** (docs/design/DSS_DR2_HYB_001_Ruling_2026-10-26.md, FINAL/in force): route 2 — "认证几何集扩展请求：PCF1 从 finals 扩展至 CV 完整音节，走既有认证管线", PRIORITIZED root fix.
2. **§5.13 gap analysis (v2.5):** BLOCKING — the word-level ASR instrument contains zero consonant instances (C1 input-completeness violated); remediation = this work package.
3. **DSS-DECISION-COMPLETE-001 v2.5** §7.10.4 change-request procedure.

**Scope boundary (binding):** this work package lives in the CERTIFICATION CHAIN (certified geometry/registry), NOT in DR-2. DR-2's frozen list is untouched; DR-2's standing assets (v1.1 source ckpt, numba fast waveguide, hybrid instrument) are consumers, not modifiers.

---

## 0. Research Audit (§5.4, mandatory pre-phase)

| Item | Content |
|:--|:--|
| Mechanism Principles | (1) Consonant identity = place × manner × phonation: closure location (area-function constriction), burst spectrum (place-determined centroid), aspiration (post-release noise), nasality (velum coupling), stridency (frication slit) — Stevens, *Acoustic Phonetics* (1998); Fant (1960). These are EVENT/structure dimensions, not formant dimensions — vowel-style d_id certification is inapplicable to closures. (2) CV coarticulation carries intelligibility: syllable onsets are the landmark carriers (Klatt 1979; Summerfield 1981 — both already registered in this DR chain). (3) Identity-preservation rule (EP2-I04/I3, registered): coarticulation moves the articulation PATH; it never redefines either phoneme's identity — CV rendering must leave the following vowel's certified formants intact (the TransitionModel v1 endpoint-identity contract already encodes this). |
| Literature Solutions | (1) The project's OWN dA9 registry v0 (dA9_registry.json): P0 minimal primitives — 6 stops (place bands [39,43] labial / [31,36] alveolar / [16,22] velar; aspiration flags; event sequences closure→burst→aspiration; predicted burst centroids), 3 nasals, 3 fricatives; codas (n/ŋ nasals, i/u glides, span_frac 0.35); medials (span_frac 0.25); coarticulation conventions (transition window min(0.6·span, 0.08 s); piecewise-linear a44 through per-phone targets; constriction overlay after trajectory assembly). ADAPT, do not reinvent (§5.2 Layer 2). (2) The events framework is ALREADY in the render path: `render_audition_runtime.build_cv_trajectory` (closure→release→vowel, ONSET_SOURCE_GAIN 0.005 log-ramp) + `KLRenderer.render` `event_source`/`event_node` meta (burst injection at a place node with EVENT_GAIN 3e-4). (3) Certification machinery: `geometry_recertification/certify.py` (C1–C5 pre-registered) + `rederive.py` (multi-start 19-dof B-spline re-derivation through the waveguide). |
| Conclusions Determinable in Advance (no experiment) | (1) Consonant certification criteria are event-structural (closure floor, burst centroid band, aspiration presence), NOT vowel-formant ratios — the certify.py C2/C3 vowel checks do not apply to closures and will not be forced onto them. (2) The identity-preservation rule makes G-CV3 (following-vowel formants preserved) a direct consequence of the registered contract, testable without new theory. (3) The corpus is 46% initial-class tokens (M1 census below) — the BLOCKING gap's production impact is quantified. |
| Questions Requiring Experimental Quantification | (1) Do the registry's predicted burst centroids survive the waveguide render (measured centroid within the registered band per place)? (2) Do CV transitions preserve the certified vowel identity under coarticulation (d_id vs the certified final, ≤ C1 threshold 0.10)? (3) Is the rendered CV set initial-discriminable by the Gate-1 instrument (minimal-pair test — §5.13 C1/C3 compliant instrument for consonants)? |
| Engineering Implementation Risk Points | (1) **Registry v0 coverage gap:** P0 covers ~55 % of corpus initial instances — MISSING: affricates ts/tsʰ (363 instances), aspirate variants tʰ/kʰ/pʰ (77), kʷ (9), glides j/w/l (474 — j is the TOP initial at 315). M1/M2 must extend the registry BEFORE derivation. (2) event_source injection is per-node (single place node) — affricates need sustained frication windows, not single bursts; the events framework must support duration-bounded frication. (3) Closure floor units: registry "0.3 (A16-B)" cm² ↔ waveguide clip 0.3e-4 m² — consistent, but the audit must assert the unit equivalence in code (dimension audit per §5.2 Layer 3). (4) The 5 ms PhonemeState stepping vs event timing — burst placement quantization. (5) §5.13 self-audit: the NEW CV instrument must itself pass C1–C5 (coverage map C5 attached to the certification DR). |

---

## 1. M1 (EXECUTED 2026-10-26; ARITHMETIC CORRECTED per review DR-2-REVIEW-001) — corpus initial inventory

Census over the audited 1984/CLS gamenotes corpus (1657 clips, `transcriptions-gamenotes.csv`), silence tokens excluded. **Denominator discipline (the review's correction):**

| class | tokens | share of ALL non-silence (47,851) | share of vowel+initial (35,314) |
|:--|--:|--:|--:|
| vowel/final | 19,138 | 40.0 % | 54.2 % |
| **initial-class** | **16,176** | **33.8 %** | **45.8 %** |
| coda (n/ŋ/t/k/p) | 12,537 | 26.2 % | — (excluded) |

**Correction registered:** the pre-review text said "46 % of non-silence tokens"; 46 % was in fact 16,176/(19,138+16,176) = **45.8 % — the vowel+initial denominator (codas excluded)**. The correct all-non-silence share is **33.8 %**. Both figures are now stated with their denominators; "initial+coda" = 60.0 % of all non-silence.

**Positional classification (second correction, found during M2):** `t` and `k` are ambiguous (onset vs checked coda). The first-pass census classified them as codas; the position-aware re-census (M2, `dA9_yue_cv_corpus_timing.json`) assigns them positionally. **Position-aware onset census (19 classes + 1 negligible):** ŋ 3194, n 2567, j 2378, s 2372, t 2189, ts 2152, m 2075, k 1855, h 1296, tsʰ 1229, l 1031, p 951, tʰ 736, f 635, w 577, pʰ 300, kʷ 202, kʰ 181, kʷʰ 25, m̩ 3. **(Ŋ is the most frequent onset — the first-pass ordering was wrong for the same positional reason.)**

**Two registry-authority facts (registered audit findings, M2):**
1. **`dA9_registry_v1.json` ALREADY EXISTS** with a frozen schema (`zw-registry-v1`, 2026-10-01, 11 Mandarin-pinyin onsets + ZW-00 schema gate). This pre-registration's earlier "extend dA9_registry.json → v1" was **wrong** — the correct action (executed in M2) is a PARALLEL IPA-keyed registry; the frozen v1 is byte-untouched (sha16 `0cdce0b3ae667d20` pinned in the ZW-00B gate).
2. **`analyze_consonant_coverage.py` covers MANDARIN initials** (render_characters.INITIALS, 23) — it is NOT authority for the Cantonese corpus path; the Cantonese census above is.

**Notation collision (the reason for a separate file):** v1 keys are pinyin (`b` = unaspirated, `p` = aspirated); the corpus is IPA (`p` = unaspirated, `pʰ` = aspirated). The same letter means the opposite phonation class. Overloading would make every downstream gate ambiguous.

## 1a. M2 (EXECUTED 2026-10-26) — Cantonese CV onset registry v1

**Deliverables (committed with evidence):** `build_dA9_yue_cv_registry.py` → `dA9_registry_yue_cv_v1.json` + `dA9_yue_cv_registry_build_out.json`; `dA9_yue_cv_corpus_timing.json` (position-aware corpus timing, 1657 clips); `dA9_zw00b_yue_cv_gate.py` → `dA9_zw00b_out.json` (**128/128 checks PASS**).

| | |
|:--|:--|
| schema | `zw-registry-yue-cv-v1` (frozen 2026-10-26; parallel to the untouched Mandarin `zw-registry-v1`) |
| onsets (16) | stops p/t/k/kʷ (unaspirated) + pʰ/tʰ/kʰ/kʷʰ (aspirated); affricates ts/tsʰ; fricatives s/f/h; nasals m/n/ŋ |
| approximants (3) | j / w / l — registered with an explicit `events_exemption` (the closed event set has no approximant event; realized as gliding geometry targets through the registered coarticulation machinery) |
| per-entry fields | semantic{class,place,voicing,aspirated,labialized} + gestures{constriction band/floor/slit, timing min_dur+typical+frication_window, source_constraints} + events (strength classes) + context_policy + acoustic_gate{burst/frication centroid band or lowfreq, calibrated_on, VOT_ms_min for aspirates} |
| gate | ZW-00B: 128 checks = schema/tag, notation+collision declaration, token_map bijection, per-onset structural checks, approximant exemption, no geometry vectors, no absolute gains, 19-primitive coverage, m̩-only-unregistered justification, per-entry timing provenance, and **Z9: the frozen Mandarin contract sha16 `0cdce0b3ae667d20` unchanged** |
| timing provenance | every `min_dur` carries a `timing_source`; corpus-backed values trace to `dA9_yue_cv_corpus_timing.json` (p10 floor, median typical) |

**M2 verdict: PASS.** The registry is the control contract for M3+; renderer backends may not demand changes to it (ZW-00 rule carried forward).

## 1b. Event-level re-registration (CR-2026-10-26-002 §4 item 3) — EXECUTED, **NOT ACCEPTED**

Evidence: `reregister_event_level.py` → `reregister_event_level_out.json` (commit 44f0bcc). Four axes read **separately** as the ruling requires.

| axis | result |
|:--|:--|
| **A geometry** | **PASS** — committed M3 set, band minima exact, areas physical |
| **B event states** | **PARTIAL**: stop closure/burst separation PASS (invariant 3); **nasals FAIL** — `build_cv_trajectory` has no nasal branch, so the independent velum-port state (invariant 2) does not exist |
| **C time bounds** | **FAIL** — `ts` event window 12.0 ms vs the registered frication window [30, 141] ms (affricates render as a bare burst; the frication window is unimplemented) |
| **D acoustics** | **FAIL on delivery**: unaspirated stops deliver **0.0188** of the registered EVENT_GAIN, aspirated **0.1805**, all non-stops **1.0000** (fricatives bypass the closure envelope). Audio burst-vs-vowel: stops **−11.16 dB**, ts **+5.64 dB**, s **+5.51 dB** |
| **Invariant 4 (identity)** | **PASS** — pure-vowel render hashes bit-identical |

**Audit self-correction:** the first delivery check used a global maximum, which fricatives masked the attenuated stop path; corrected to per-primitive.

### NEW FINDING A7-CONTINUITY-VS-LEVEL (decision required)

An experiment restoring the stop burst to its registered peak (renormalizing the shaped event) moved stop audio to **−3.5 dB** but **broke the pre-registered FE-AE-01 continuity bound** (`verify_render_envelope_gate`: frame jump **10.7 dB** vs the 2.3 dB bound → FAIL). The change was **reverted** and the gate re-verified PASS.

**Two pre-registered constraints are mutually exclusive for stops:** deliver the registered level **XOR** satisfy the source-ramp continuity bound. The conflict is **stop-specific** — fricatives already deliver 100 % and sit +5.5 dB in band, proving the architecture can carry the level; the coupling of the burst to the closure ramp is the problem.

| option | content |
|:--|:--|
| **(i)** | a dedicated multi-frame burst attack respecting 6 dB / 5 ms with peak = EVENT_GAIN — **recommended** (satisfies both constraints, moves no gate) |
| (ii) | amend FE-AE-01 to exempt impulse events from the source-ramp bound (DR amendment before re-execution) |
| (iii) | lower the registered level to the continuity-compatible maximum (needs a perceptual justification) |

**M4 remains HOLD.** Its work items are now precisely: nasal branch (velum state), affricate frication window, and the A7 burst-envelope decision.

### Regression guards shipped (ruling §4 item 2)
`dA9_zw00b_yue_cv_gate.py` now has Z10 (nasal closure floor, not slit), Z10b (nasal velum_port state), Z11 (/h/ glottal, no band), Z12 (A16-B floor value) — **132/132 PASS** — so the M3-caught defects cannot silently return.

## 1c. A7 phase 3 + A8 instrument audit (2026-10-26) — phase 3 INVALID as a perceptual verdict

**Phase 3 result** (`a7_phase3_out.json`): identification **5/24 = 0.208** (floor 0.90) → FAIL; **abruptness reports 0** (the phase-1 dB-linear attack is perceptually clean — that part of A7 stands); **catch consistency FALSE on all three duplicate pairs** (same audio, different answers) — the guessing signature; answers cluster on ba/pa (14/24) with da/ta/ka never chosen.

**A8 instrument audit** (`verify_a8_place_cue.py` → `a8_place_cue_out.json`), run BEFORE reading the percept per §5.13:

| gate | result |
|:--|:--|
| A8-1 burst centroid in the registered band | **FAIL** — measured 1201.5 / 1201.2 / 1200.3 Hz for p/t/k vs registered [400,1500] / [2500,4500] / [1500,2500]; **t and k outside** |
| A8-2 burst band spread ≥ 3 dB across places | **FAIL** — spread is **0.00–0.01 dB in every third-octave band** |
| A8-3 difference not confined | **FAIL** — burst-window max \|diff\| 0.44 vs >110 ms 0.014; not a pure delay (46–71 % residual after best alignment) |

**Where the cue actually is:** the **vowel-onset window 95–130 ms** carries an **8.6–9.1 dB** spread across places in 1600–3200 Hz (k strongest, p weakest) — a formant-transition / F2-locus cue arriving **~40–75 ms after the release**. The system encodes place in the vowel transition, **not in the burst**.

**Consequences:**
1. Per §5.13.2 item 3 the phase-3 instrument is **invalid for a stop-identity verdict** — the 0.208 is an instrument reading, not a perceptual verdict. G-CV1 (burst centroid per place) would fail 2/3.
2. The ruling's **phase-4 trigger does NOT apply** — the failure is coverage/fidelity, not level. Phase 4 (perceptual level-cap measurement) is **not opened**.
3. Two M4 work items become precise: **(a) a place-dependent burst spectrum** — injecting the same smooth pulse at a different node yields an identical radiated spectrum, so node position alone is not a place cue; the burst source must be place-shaped (e.g., noise burst filtered by the constriction/front cavity). **(b) impulse-length burst onset** — the 45 ms attack is fricative-length by construction; the CR-2026-10-26-003 amendment makes a fast impulse legal under the slope bound instead of the frame-jump bound.

**Positive carried forward:** A7 phase 1 proved the event *delivery* works (1.0000 of the registered level) and produces **zero abruptness reports** — the A8 failure is about the event's **spectral shape**, not its level or smoothness.

## 1d. A8 remediation (2026-10-26) — place-shaped burst; phase 3b awaiting listening

**Trigger:** the principal's listening feedback — *"发音很自然，只是难辨别不同"* (natural, just hard to distinguish). That is exactly the A8 signature: naturalness intact, discriminability absent.

**Fix:** the release burst is now **place-shaped noise** — white noise band-limited to the place's registered burst band (labial 400–1500 / alveolar 2500–4500 / velar 1500–2500 Hz, 1/3-octave raised-cosine skirts), deterministic per place (seeds 11/22/33), normalized to the registered `EVENT_GAIN` peak, carried by the unchanged phase-1 dB-linear attack envelope. Node position alone was proven NOT to be a place cue (A8), so the cue is now in the burst's spectrum by construction.

| | before | after |
|:--|:--|:--|
| burst centroid p / t / k | 1201 / 1201 / 1200 Hz | **1262 / 2550 / 1937 Hz** |
| in registered band | only p | **all three** |
| 1/3-octave spread across places | 0.00–0.01 dB | **10.2–17.7 dB** |
| A8 gates | FAIL (3/3) | **PASS (3/3)** |

**No regression:** envelope gate PASS (jump 5.2/2.2 dB; RG improved to 0.0567 dB); re-registration axes A / C / I4 still PASS with delivery 1.0000. Axis B (nasal velum state) and axis D (my un-verified [0, +10] dB audio band, measured −9.5 dB, tagged PENDING PERCEPTUAL) unchanged.

**Phase 3b listening package:** `a7_phase3b/` — same 27-trial design, new trial order (seed 20261027), place-shaped bursts. Scorer: `python -X utf8 score_a7_phase3.py a7_phase3b/a7_phase3b_answers.json --tag a7_phase3b`.

## 2. Milestones (each gated on its own principal go)

- **M2 — registry v1 freeze (certification chain):** extend dA9_registry.json → v1: affricates (class "affricate": closure + frication event window, slit 0.5 per conventions), aspirate variants (aspirated: true), kʷ (velar + labial co-constriction), glides j/w/l (approximant class: constriction near-vowel-like, no closure events; l lateral). All entries carry: place_band, event sequence, min_dur, predicted burst/frication centroid band (literature priors, marked uncalibrated per the registry's own calibration_note convention).
- **M3a — DIMENSION AUDIT (split out per review DR-2-REVIEW-001; runs FIRST, before any geometry work):** assert the cm²↔m² equivalence at every boundary of the chain (registry `floor_cm2/slit_cm2` → waveguide clip `0.3e-4 m²` → `a44` storage) with an executable unit test, plus the event-gain unit chain (EVENT_GAIN 3e-4 m³/s vs ONSET_SOURCE_GAIN dimensionless). Dimension errors are systemic bugs that would contaminate every later geometry computation — hence the review's split. **Deliverable: `verify_dA9_dimension_audit.py` + evidence JSON; M3 does not start until M3a passes.**
### M3a RESULT (EXECUTED 2026-10-26) — M3A_PASS_WITH_BLOCKING

Evidence: `verify_dA9a_dimension_audit.py` → `dA9a_dimension_audit_out.json` (7/9 checks PASS, 2 findings).

| check | result |
|:--|:--|
| A1 registry floor/slit cm² → m² | **PASS** — floor 0.3 cm² = 3e-5 m² **equals** the production clip constant; slit 0.5 > floor |
| A2 a19/a44 storage units | **PASS(range) + FINDING** — the fields named `a19_cm2`/`a44_cm2` **store m²** ([0.896, 6.226] cm² plausible; the cm² reading would be 8.965e-9 m², impossible) → **MISNOMER registered**; NOT renamed (frozen identity fields) — units assertions at consumer boundaries instead |
| A3 GeometryAdapter a19→a44 | **PASS** — median ratio 0.703, no 1e4/1e-4 jump |
| A4 impedance / flow band | **PASS** — ρc/A(1 cm²)=4.162e6 Pa·s/m³; GLOTTAL_FLOW_GAIN 5e-4 m³/s = 0.5 L/s |
| A5 event vs glottal scale | **FAIL + BLOCKING-for-M4** — delivered event 5.64e-6 m³/s (2.454 Pa) vs glottal 2199 Pa = **−59 dB**: EVENT_GAIN 3e-4 is written into `event_source` and then shaped by an envelope to 1.9 % of nominal → **parameter-vs-delivery mismatch** (the registered burst is not the audible release) |
| A5b empirical audio | **PASS** — the audio DOES carry a **−11.2 dB** release transient (closure/vowel −17.1 dB), originating from the **geometry transition**, not the event layer |
| A6 ONSET_SOURCE_GAIN | **PASS** — dimensionless 0.005, `source_gain_t` ∈ [0.005, 1.0] |
| A7 energy is metadata | **PASS** — no `energy` multiplication anywhere in kl_renderer |

**Audit self-correction registered:** the first A5 version double-applied EVENT_GAIN (it is already inside `event_source`); corrected before the verdict was read.

**Consequence:** M3 (geometry derivation) may start. M4 is **GATED** on re-registering the event level (target: burst 0..+10 dB above the glottal term ⇒ delivered |ev|_peak ≈ 5e-4..1.6e-3 m³/s at the closure floor), recorded in the registry `backend_calibration` — otherwise **G-CV1's burst-centroid gate would be measuring a geometry transient labelled as a burst**. Honest bound carried: A5 does **not** license the claim that the render has no consonant cue (A5b disproves that).

- **M3 — consonant geometry derivation:** per-initial a44 constriction profiles from the registry place bands + floors (multi-start re-derivation is NOT required for closures — constriction geometry is registry-driven by construction; the rederive.py loop applies where an optimization target exists, i.e. fricative/approximant spectra). Dimension audit: cm² ↔ m² equivalence asserted in code.
### M3 RESULT (EXECUTED 2026-10-26) — a44 derivation conformant; **as-registered a19 gate FAILS → contract-scope decision required**

Evidence: `derive_yue_cv_onset_geometry.py` → `dA9_yue_cv_onset_geometry.json` + `_out.json`.

**Review follow-up shipped:** `dss_units.py` — consumer-boundary area assertion whose message shows field name / claimed unit / actual unit / measured range / "do NOT multiply by 1e-4" (the format DR-2-REVIEW-002 required).

**Two registry defects caught by M3 (fixed; ZW-00B still 128/128):**
1. **Nasals** had the fricative slit (0.5 cm²) instead of an **oral closure** — the project's own convention (`dA9_primitives.build_score`: `class != fricative → STOP_FLOOR`) puts nasals at 0.3e-4 m² closure **plus** an open velum port (now registered as `gestures.velum_port`).
2. **/h/** (laryngeal fricative) has **no tract place band** — its constriction IS the glottis; now registered as a glottal condition (`constriction.glottal: true`) instead of a bogus band.

| gate | result |
|:--|:--|
| G-M3-2 band minima equal registry | **PASS** 19/19 (≤1e-12) |
| G-M3-2b areas physical | **PASS** |
| G-M3-2c `dA9_primitives` convention conformance | **PASS** (stop/affricate/nasal = 0.3 cm²) |
| G-M3-1b (PROPOSED) a44-convention conformance | **PASS** |
| **G-M3-1 AS REGISTERED (a19 roundtrip ≤ 5 %)** | **FAIL — max 29.5 %** |

**Roundtrip residual by place (the lesson):** labial 29.5 % (kʷ/kʷʰ/p/pʰ/m — the lip end has the largest base area), f 25.0 %, velar 17.9 % (k/ŋ), w 17.0 %, alveolar 16.4 % (t/ts/n), s 14.7 %, l 12.2 %, **j 4.9 % (passes — palatal band sits where the base area is small)**.

**CONTRACT FINDING A6-NODE-RESOLUTION (DECISION REQUIRED):** the D6/D7 19-node B-spline basis cannot represent a 4–5-segment constriction notch. **Independent confirmation:** the project's own consonant pipeline (`dA9_primitives`) never goes through a19 — it overlays `(lo,hi,floor)` directly on a44. Options: **(i)** consonant primitives defined in a44 space, a19 kept for vowels — *recommended* (matches the pre-existing convention, leaves the frozen vowel identity contract untouched); **(ii)** raise the node count for consonant geometry (contract amendment); **(iii)** softer constrictions within 19 nodes — **rejected a priori** (the floor IS the physical identity of a stop).

**The registered gate was NOT moved** (certify.py header rule); the amendment is reported as a proposal with evidence. **No M3 pass is claimed.**

- **M4 — CV trajectory assembly + event certification:** certified CV composition = initial primitive + certified final via the registered coarticulation conventions (transition window, piecewise-linear a44, constriction overlay); events (closure/burst/aspiration/frication) through the existing event_source framework, extended for duration-bounded frication. **Explicit frication-window bounds (review item), registered in the M2 registry from corpus data + literature:** fricative class `[0.030, 0.250] s`, affricate frication portion `[0.030, 0.141] s` — lower bounds from Stevens (1998) fricative-noise duration floor, upper bounds from the corpus p90 of s/f/h (0.250 s) and ts (0.141 s). Per-class `min_dur` floors use the corpus p10 (data-grounded, e.g. ts 4.6 ms → floor 10 ms; s 8.4 ms → floor 10 ms), with the source string recorded per entry.
- **M5 — certification gates (pre-registered here):**
  - **G-CV1 burst/frication centroid:** measured centroid within the registry band for ≥ 90 % of rendered instances per place.
  - **G-CV2 event structure:** closure duration ≥ registry min_dur; event sequence present in the registered order; aspiration present iff aspirated.
  - **G-CV3 following-vowel identity preservation:** the vowel's certified formants after CV coarticulation within certify.py C1 (d_id ≤ 0.10) — the identity-preservation rule made measurable. **Threshold provenance (review item): d_id ≤ 0.10 is NOT newly set — it is `certify.py` `C1_D_ID_MAX = 0.10`, the PRE-REGISTERED vowel-certification threshold (DR 2026-10-05 §3, frozen in that module's header). G-CV3 reuses the existing contract unchanged; no independent validation is required for the value itself, only for its applicability to CV-embedded vowels (that applicability IS what G-CV3 measures).**
  - **G-CV4 initial discriminability:** minimal-pair ASR probe (same final, different initials — e.g. 不/得/得t-family pairs) — the §5.13-compliant consonant instrument; pass = pairwise confusions below a pre-registered band (registered BEFORE the probe runs).
  - **G-CV5 chain regression:** PCF1 sha bump + full verify suite re-run (P1-0, verify_yue_p1 per AGENTS §21) — the extension must not disturb the 13 certified finals.
- **M6 — registry/PCF1 adoption:** new components enter PCF1 under the established component_from_pcf1/P13IdentityContract machinery (identity_gates_required mirrors G1-A/B/C); freeze record per provenance convention.
- **M7 — closure experiment:** the hybrid instrument script re-run with FULLY-DSS CV renders (no DiffSinger context): Gate-1 on the 7 sequences re-rendered end-to-end in DSS — the BLOCKING-gap remediation demonstrated on the same instrument that exposed it (§5.13 loop closed).

## 3. Deliverables

Per-milestone evidence JSONs colocated with scripts (house evidence-chain rule); certification DR section; registry/PCF1 freeze records; M7 closure report feeding back into the Entry-Spec gate chain.

## 4. Boundaries

- No DR-2 frozen-list component is modified; the DR-2 assets are consumers.
- Vowel certifications are NOT re-opened (G-CV5 guards this).
- Any threshold change to certify.py C1–C5 or the G-CV gates requires a DR amendment BEFORE re-execution (certify.py header rule).
