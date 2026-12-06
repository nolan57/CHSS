# DSS Innovation-Expansion External Evidence Registry — Deep Audit Cycle 2026-10-30

**Date:** 2026-10-30 (audit run 2026-10-30/31)
**Status:** PROPOSED — every entry verified item-by-item; adoption is gated per entry below. No gate, bar, threshold, or frozen contract is modified by this registry.
**Parent:** `docs/external_evidence/DSS_External_Evidence_Strategy_2026-10-09.md` (R-scale §"R-grades")
**Produced under:** `docs/protocols/DSS_Deep_Audit_And_Innovation_Expansion_Agent_Prompt_v1_2026-10-30.md` (Phase 2 third-party verification discipline)
**Report:** `docs/reviews/DSS_DeepAudit_InnovExpand_2026-10-30.md`

**R-scale (verbatim from the strategy doc):**

| Grade | Meaning | Action |
|:--|:--|:--|
| **R1: Direct reuse** | An existing implementation solves the same problem with compatible constraints and interfaces | Integrate directly; only compatibility acceptance |
| **R2: Borrow and fix** | A mature solution exists in principle, but DSS's implementation differs | Transplant and fix; do not reinvent |
| **R3: Minimal controlled validation** | Relevant but uncertain applicability to DSS | One A/B or cross-validation with decision thresholds |
| **R4: Autonomous research** | Existing methods cannot satisfy DSS's key constraints | Scoped research with stop conditions |

---

## 1. Problem Definitions (what DSS actually fails at)

**P-A — band×posture joint dependence (registry-drift bottleneck).** Burst centroid is a joint function of burst band AND tract posture (0d50dff→97a0509 chain; README §2 2026-10-30 entries): the 0.55-posture PolyU calibration does not transfer to posture 0.35 (B1p55 attribution control, `stop_acc_v02/B1p55_score_out.json`; aspiration regression 0.917→0.792 caused by burst re-calibration, posture innocent, VOT identical 23.9/63.8 ms). Each (band, posture) point currently needs re-measurement; registered bands (p [400,1500] / t [2500,4500] / k [1500,2500] Hz, VERIFICATION_CRITERIA_INDEX §28i) predate the PolyU/compromise recalibration, so A8/L1 at HEAD fail partly on stale registration (28l: "centroids drifted out of the registered bands after the burst re-calibration / compromise re-band — same root cause; registry re-registration …").

**P-B — noise-source gap (one root problem, two ends).** DR-2 v1.1 harmonic+noise shaper V1-B scores 0/7 on consonant frames (registered gap = turbulence/noise source); E2-1 token acoustic audit (`analyze_e2_1_token_acoustics_out.json`, commit `1d791c1`) measures a render-wide internal noise floor vs natural: HNR −8.3..−11.1 dB vs +4.4..+4.9 dB (13–16 dB deficit), spectral flatness ~100×, 4–8 kHz HF share ~40×. Missing: a controlled, attributable noise-source model — its absence both starves consonant noise (V1-B 0/7) and leaves render noise unlocalized (E2-2).

**P-C — perceptual bandwidth.** All perceptual verdicts route through listener 001 (directional); N≥5 panel scaffolded but untested (README §2 2026-10-13, `0d117bf`); the 19-primitive long tail is unmeasured; ASR free transcription is a registered-invalid judge (54 conditions × 4 sources, all 0/6; `docs/architecture/DSS_Architecture_Comprehensive_Reference.md`, checklist).

---

## 2. Proposal A — Posture-Conditioned Burst-Band Transfer Surface (BB-TS)

**Core idea:** measure a small (band × posture) grid per place — e.g. 3 postures × 3 bands × 3 places = 27 points — and fit a low-dimensional centroid transfer surface (PDS-style local transfer or 2-D spline), with leave-one-posture-out validation; predict the 4th posture from 3. Registered bands become **versioned bands with applicable-posture annotations**; parameter changes trigger an A8/L1 registry-consistency self-check (kills the false-FAIL registry-drift class at the root).

### 2.1 External precedents — item-by-item verification

**A1. Stevens & Blumstein 1978, "Invariant cues for place of articulation in stop consonants," JASA 64(5):1358.**
Burst-spectral shape classes (compact/diffuse/spread) carry place information.
*Same problem class:* yes (burst spectra ↔ place). *Transferable:* partially — DSS controls centroid via band, not shape classes. **R3** — supports the premise "burst spectrum encodes place", does not provide the calibration method.

**A2. Forrest, Weismer, Milenkovic & Dougall 1988, JASA 84(1) — spectral moments (centroid, variance, skew, kurtosis) of obstruents; Chodroff & Wilson (e.g. 2017) — systematic within/between-speaker covariation of stop spectral properties.**
*Same problem class:* yes — centroid is THE measured quantity in the DSS arc (A8/L1/PolyU). *Transferable:* the statistical treatment (moments as systematic functions of articulator configuration) transfers; the speaker dimension maps to DSS's posture dimension only by analogy. **R2** — borrow the moment framework and covariation premise; fix the mapping.

**A3. Tsui 2000, JASA — perception of aspiration and place of articulation in Cantonese.**
Measured acoustic cues to Cantonese aspiration; VOT is a relatively weak aspiration cue.
*Same problem class:* yes, Cantonese-specific. *Transferable:* yes as design evidence that aspiration perception leans on spectral cues (supporting burst-band work over VOT work). **R2** (Cantonese-specific, peer-reviewed; single study).

**A4. Wang, Veltkamp & Kowalski 1991, "Multivariate instrument standardization," Anal. Chem. 63(23):2750 — Piecewise Direct Standardization (PDS); Bouveresse et al. 1996 (improvements).**
Calibration transfer between instruments via local windowed transformation matrices estimated from a FEW matched transfer samples.
*Same problem class:* analog — "instrument" ↔ posture; matched transfer samples ↔ grid points measured at both postures. *Transferable:* the local-window idea fits a (band, posture) surface with sparse points; the domain (NIR spectra vs acoustic parameters) differs. **R2 as method class, R3 for domain transfer.**

**A5. Residual — no direct precedent for a joint (burst-band × tract-posture) calibration surface in stop consonants.**
Literature treats place-band calibration and posture/articulation separately. **R4 element** — scoped research with stop conditions (the LOPO PoC below IS the stop condition).

### 2.2 Disposition: **ADAPT**

Fit the transfer surface on a pre-registered grid; version the registry bands; auto-consistency check on re-registration.

**Admission gate (pre-registered PoC, before any adoption):**
1. Grid: 3 postures × 3 bands × 3 places (p/t/k); freeze measurements before fitting.
2. Pass = leave-one-posture-out predicted centroid within a pre-registered tolerance (≤ half the perceptually discriminative band width, or ≤ 2× within-posture re-measure SD, whichever is tighter) AND the transfer model beats independent per-posture recalibration on the held-out posture.
3. Fail ⇒ STOP-PASS (E2B-1 style), negative evidence kept.
**Requires:** measurement freeze + pre-registration doc; a **registry re-registration DR** if adopted (band versioning changes §28i/§28l registered values). No render-path change ⇒ no render-unfreeze DR for the PoC itself.

---

## 3. Proposal B — Attributable Three-Stage Noise-Source Chain (NS-3)

**Core idea:** a switchable, attributable noise-source injection chain at three stages — (i) glottal/aspiration, (ii) constriction turbulence (waveguide-local), (iii) radiation/lip — with physically-parameterized sources (empirical jet-noise scaling, Lighthill-informed source placement). Switch-off must be bit-exact (I1-style invariant); switch states make E2-2's "noise source isolation" executable by construction, and the constriction stage is exactly DR-2's registered turbulence gap (V1-B 0/7).

### 3.1 External precedents — item-by-item verification

**B1. Lighthill 1952, "On sound generated aerodynamically I: General theory," Proc. R. Soc. A 211:564.**
Acoustic analogy: turbulence as quadrupole source term in a linear wave equation. **R1** — foundational theory, directly the right problem class; needs scaling adaptation to low-Mach vocal-tract flow.

**B2. Shadle 1985 (MIT RLE TR) / Shadle 1991, "The effect of geometry on source mechanisms of fricative consonants."**
Mechanical/simplified-tract models: constriction geometry controls turbulence noise generation and spectra.
*Same problem class:* yes. *Transferable:* conclusions transfer; the tube+obstacle model does not (DSS = 44-seg KL lattice + event layer). **R2.**

**B3. Krane 2005, "Aeroacoustic production of low-frequency unvoiced speech sounds," JASA 118(1):410 (doi:10.1121/1.1862251).**
Lighthill/Howe frameworks applied to speech; source localization in the vocal tract.
*Same problem class:* yes. *Transferable:* source placement/dipole-quadrupole reasoning; not an implementation. **R2.**

**B4. Narayanan, Alwan & Haker 2000, "Noise source models for fricative consonants" (JASA; USC sail).** Computational fricative noise sources. **R2.**

**B5. Stevens 1998, *Acoustic Phonetics*, MIT Press.** Canonical treatment of noise generation at constrictions and aspiration. **R1** as textbook authority for parameter ranges.

**B6. Residual — lattice-rate, switchable, attributable source module compatible with the KL waveguide + DSS event layer: no off-the-shelf implementation.**
The DSS M4 invariant 1 assigns frication/release timing to the event layer; sources must be event-driven and additive. **R4 element** (scoped research, stop conditions below).

### 3.2 Disposition: **ADAPT**

Empirical jet-noise scaling (u^n with n calibrated) + Lighthill-informed placement; three switchable stages.

**Admission gate (three-stage isolation probe, pre-registered):**
1. Each stage switch-on must move HNR / spectral flatness / HF-share in the predicted direction by a pre-registered amount; stage attribution must reproduce the E2-1 measured render-wide signature (which stage(s) carry the 13–16 dB HNR gap and ~40× HF share).
2. Switch-off = bit-exact output (regression gate, N-G1 pattern).
3. Consonant-stage noise must move V1-B consonant-frame scoring above 0/7 in a bounded DR-2 pass (V1 class, pre-registered reading rules §5.10).
**Requires:** a **render-unfreeze DR** (E2-1/E2-2 themselves never unfreeze — the DR is the vehicle; §5.12 discipline); geometry/Stage-2/KAN/Zbio/A12 locks untouched (sources are event-layer additive). This entry advances the strategy table row "Consonant physical modeling | R2 → R4" with verified sources.

---

## 4. Proposal C — Calibrated Aligner-Score Pre-Screen Proxy (triage ONLY)

**Core idea:** calibrate a forced-alignment/GOP-style score → human-judgment mapping (with bootstrap CIs) on the FIVE already-scored human datasets (B1, B1b s1-3 pool, B1p55, B2, B2f — all with committed evidence JSONs), then use it to (a) pre-screen the 19-primitive long tail so human ears are spent near the decision boundary, (b) pre-screen N≥5 panel candidates. **Never an acceptance judge; triage and power-planning only.**

### 4.1 External precedents — item-by-item verification

**C1. Witt & Young 2000, "Phone-level pronunciation scoring and assessment for interactive language learning," Speech Communication 30:95.**
GOP: likelihood-based phone-level scoring against a KNOWN transcript (HMM forced alignment) — a constrained instrument, not free transcription. **R2** — mature, transplantable scoring machinery.

**C2. GOP→human correlation evidence: predicted disordered-speech comprehensibility from GOP scores correlates r≈0.81 with human ratings.**
*Transferable:* the calibration-to-human-ratings pattern; population/task differ (disordered speech vs synthetic singing). **R3.**

**C3. McAuliffe et al. 2017, Montreal Forced Aligner (Interspeech).** **R2** tooling; aligner has already been shown to align this system's renders in-project.

**C4. VoiceMOS Challenge 2023+ (MOS prediction of synthetic speech).**
Machine prediction of human quality judgments exists but targets quality, not phonemic correctness, and cross-domain. **R3.**

**C5. ITU-R BS.1534 (MUSHRA) + QESTRAL range-equalization-bias work.**
Panel-design methodology for the 20–30-listener formal test and N≥5 calibration (scale-use bias is a known, designable-against failure mode — directly relevant because B3 naturalness showed SD 0 slider-default behavior). **R2.**

### 4.2 Disposition: **ADAPT with hard constraints**

1. Calibration study first: score→human mapping + CIs on the 5 existing sets; pre-registered §5.13 instrument self-audit BEFORE reading any new percept.
2. Proxy output = ranked triage list + minimum-human-N estimate; a proxy score may never substitute for L3 perceptual gates.
3. **Distinction from the registered ASR ban:** the ban covers free transcription as judge (54 conditions × 4 sources, 0/6). Forced alignment against a known transcript is a different instrument class — but this distinction must be explicitly ruled by the principal BEFORE any use; until that ruling, Proposal C stays a design proposal.

---

## 5. Verification sources (accessed 2026-10-30/31)

- Tsui 2000 (Cantonese aspiration/place perception): pubmed.ncbi.nlm.nih.gov/11091821
- Lee 1997 (HKU thesis, Cantonese word-initial stop VOT development): hub.hku.hk/bitstream/10722/56255
- Chodroff — burst spectrum as stop cue; VOT covariation: eleanorchodroff.com; colincwilson.github.io
- Shadle 1985/1991 lineage: sciencedirect.com (1991, ~164 cites); Springer (articulatory-acoustic relationships, ~227 cites); Shadle 2023 refinement (PMC)
- Krane 2005 JASA 118(1):410: doi:10.1121/1.1862251; pmc.ncbi.nlm.nih.gov/articles/PMC6624065
- Lighthill 1952 context: standard aeroacoustics references (Goldstein 2008 NASA; Layton et al. on low-Mach Lighthill analogy)
- Witt & Young 2000 GOP foundation + Shi et al. Interspeech 2020 context-aware GOP: interspeech2020.org/uploadfile/pdf/Wed-3-1-8.pdf
- GOP→human comprehensibility r≈0.81: researchgate.net/publication/281177025
- PDS: Wang, Veltkamp & Kowalski 1991, Anal. Chem. 63(23):2750–2756; review: spectroscopyonline.com (Workman 2017); Bouveresse et al. 1996
- MUSHRA / BS.1534: medias.ircam.fr/x5feecb; QESTRAL range-equalization bias: iosr.uk/projects/QESTRAL
- VoiceMOS: MOS-prediction challenge (Interspeech 2023+), automatic evaluation against human MOS

*Grading honesty note: B3 naturalness SD 0 (slider default) and the B1b power finding both came from THIS project's data — they are internal evidence motivating C5/C1, not external precedents.*

---

## 6. Delta addendum — cycle 2026-10-31 (re-verification + new items)

**Scope:** delta weekly cycle; proposals A/B/C re-affirmed unchanged in core design. This addendum registers (i) newly verified external items, (ii) fresh novelty re-confirmations from re-searches dated 2026-10-31, (iii) internal-evidence deltas (motivation only). No disposition or admission gate above is altered.

### 6.1 New external items

**A6. Zue 1976, "Acoustic characteristics of stop consonants: a controlled study," Sc.D. thesis, MIT (DSpace; DTIC ADA034600).** Controlled CV grid over place × vowel; burst spectral peaks + VOT across contexts — the published design template for measuring a small grid instead of isolated points. *Same problem class:* yes. *Transferable:* grid-design discipline. **R2** (feeds Proposal A's grid pre-registration).

**A7. Sussman, McCaffrey & Matthews 1991, JASA 90(3):1309 (locus equations; lineage Lindblom 1963).** Per-place linear regression of onset cues across vowel contexts — the established precedent for "fit a per-place regression from a small context grid, interpolate elsewhere". *Same problem class:* method-class analog (context normalization by regression, not burst-band calibration). **R2.**

**A8. Chodroff & Wilson 2018, Linguistics Vanguard — cross-talker predictability of stop cue values (burst COG, VOT covary predictably).** Extends A2: cue values at unmeasured configurations are predictable from partial measurements — the closest published precedent to the transfer-surface premise. **R2.**

**A9. Alwan et al. 2011, JASA — plosive/fricative place perception; burst peak RELATIVE to following-vowel formants outperforms absolute peak frequencies.** Supports parameterizing the registry per posture/context rather than as absolute bands. **R3.**

**B7. Birkholz et al. 2006, "Noise Sources and Area Functions for the Synthesis of Voiceless Fricatives" (vocaltractlab.de).** Constriction-placed noise sources in articulatory synthesis — a direct implementation pattern for NS-3 stage (ii). **R2.**

**B8. Stevens 1971, "Airflow and turbulence noise for fricative and stop consonants," JASA 50(2).** Canonical aeroacoustic treatment of constriction noise generation; parameter-range authority alongside Stevens 1998 (B5). **R1** as authority.

**B9. Yoshinaga et al. 2020, J. Sound and Vibration — aeroacoustic modeling of /s/.** Modern low-Mach vocal-tract jet-noise modeling. **R3** (domain-adjacent; single-sound scope).

**B10. Wang, Takaki & Yamagishi 2019, Neural Source-Filter waveform models (ICASSP, arXiv:1810.11946) + cyclic-noise follow-up.** Voiced/unvoiced source swap + shaped periodic noise — the published architecture pattern for a switchable harmonic+noise branch (the class DR-2 V1-B instantiates). **R2.**

**C6. Wester, Valentini-Botinhao & Henter 2015, Interspeech:3476 — "Are we using enough listeners? No!"** Typical TTS listener panels are underpowered; ~30+ listeners for reliable system contrasts. Directly quantifies the B1b pool lesson externally; supports formal-test sizing and C's triage motivation. **R1** (methodology guidance).

**C7. Naderi et al. 2020 (arXiv:2003.11300) + ITU-T P.808.** Votes-per-condition reliability in crowdsourced listening; screener/honeypot design patterns for the 20–30-listener panel. **R2.**

**C8. UTMOS (Saeki et al. 2022, arXiv:2204.02152) / NISQA (Mittag et al. 2021, ICASSP).** MOS-prediction proxies as machine pre-screens — precedented for QUALITY, not phonemic correctness; extends C4. **R3.**

**D1. Plessix 2006, Geophys. J. Int. 167:495 (adjoint-state review) + PyTorch gradcheck docs.** Finite-difference gradient verification is standard practice in adjoint methods; gradcheck recipe (float64, h-sweep, O(h²) convergence, relative-error ~1e-6–1e-4 before float noise) is the acceptance recipe for any future differentiable-acoustics parameter validation. **R1.** *Context:* fresh search found NO differentiable-DSP paper performing rigorous FD gradient verification (Südholt et al. 2023 validate via recovery/self-consistency only) — DSS's A1-style analytic-vs-FD checks (cos ≥ 0.95) already exceed field practice; citation armor for the Differentiable Acoustics registry domain.

### 6.2 Novelty re-confirmations (re-searched 2026-10-31)

1. **A5 stands (R4):** no published leave-one-context-out regression predicting stop burst cues at unseen (context/band × posture) grid points was found; closest remain locus equations (A7) and cross-talker covariation (A8).
2. **B6 stands (R4):** no dedicated published work on systematic ablation-based attribution of rendered noise to synthesis stages was found; Lighthill's eighth-power law, while standard aeroacoustics, was not found applied numerically to fricative/sibilant synthesis.
3. **C remains a novel instrument (gated):** no published use of forced-aligner confidence as a calibrated human-judgment pre-screener was found. The C4.2 hard constraint (explicit principal ruling before any use) is unchanged.

### 6.3 Internal-evidence deltas (motivation only, not precedents)

1. **B3T round-2 stage-local root-causing (`5524e67`/`86bfb7b`):** four crackle/tick sources eliminated stage-locally (closure-entry step, burst attack onset, envelope-less h event, lattice→44.1k linear-interp aliasing → `resample_poly`). Renders carry stage-local, findable artifacts — but locating them required manual archaeology, which is precisely the cost NS-3's attributable-by-construction chain removes.
2. **`vowel_transfer_table.json` (`5524e67`):** measured cross-vowel radiation-efficiency spread 18.5 dB broadband (per-final F0 dependence only 5–12 dB) — direct measured bound on the radiation stage's contribution magnitude (NS-3 stage iii; also E2-2-relevant).
3. **`b3t/B3T_answers.json` (uncommitted, cycle observation):** listener 001, naturalness 5/5 uniform — the SD-0 slider-default scale-use failure mode PERSISTS in the newest instrument; C5's anchored-scale remediation remains unapplied.
