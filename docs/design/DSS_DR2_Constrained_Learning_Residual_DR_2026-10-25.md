# DSS DR-2 — Neural Renderer / Constrained Learning Residual (pre-registration framework)

**Authority:** docs/architecture/DSS_Decision_Record_and_Complete_Experiment_Specification_v2.5_20261026.md (DSS-DECISION-COMPLETE-001 **v2.5** — §5.13 Evaluation Instrument Coverage Completeness adopted per ruling DR-2-HYB-001; supersedes v2.4/v2.3/v2.2/v2.1/v2.0/v1.0). **Ruling of record:** docs/design/DSS_DR2_HYB_001_Ruling_2026-10-26.md (DR-2-HYB-001, FINAL/in force). **Evidence basis:** Phase B TRADITIONAL_LEVER_INSUFFICIENT (word-level instrument: natural ≈1.0, WORLD-resynthesis ≈0.9+, DSS all groups 0/8 — 9e09e8c).
**Evidentiary correction registered:** §4.3 of the decision record cites the withdrawn "cross-instrument triple consistency" in its strong form; the correct strong-form basis is the WORD-LEVEL data (isolated-syllable ASR anchors measure the instrument floor — natural syllables also fail; c758295). Conclusion unchanged; basis corrected.

## 1. Hard constraints (from the ruling; the learning module must NOT take over)
- Articulatory identity (构音身份); **F0**; **formant positions**; **phoneme boundaries**. The physics chain (a19 → a44 → PhonemeState → Kelly-Lochbaum) remains the provider of these; the learning module fills ONLY the residual between physics output and identifiable speech.

## 2. Phase 0 — WORLD equivalence comparison (diagnostic, embedded)
Five steps per §7.4 of the ruling: (S1) CheapTrick envelopes DSS-vs-natural — do e/i F2/F3 collapse toward a in the AUDIO envelope? (S2) LF excitation integrity — sub-harmonics, periodicity breaks, DC, closure overshoot vs WORLD's stable pulse+aperiodicity structure. (S3) waveguide reflection coefficients |r|<1 / interpolation stability. (S4) CV-template boundary envelope jumps. (S5) minimal isolation synthesis: (a) DSS-F0 + WORLD envelope + WORLD aperiodicity (prosody/F0 hypothesis); (b) WORLD-F0 + DSS-envelope + natural aperiodicity (envelope-carries-identity hypothesis) — both ASR-scored on the word set. Residual-arm morphology per §7.5.

## 3. DR-2 main body (defined AFTER Phase 0; sketch only)
Constrained residual: DDSP-style harmonic+noise differentiable synthesis or neural residual correction, conditioned on the physics chain outputs; training data = the 1984/CLS corpus with lyric ground truth; the four hard constraints enforced architectically (residual-only output path; identity/F0/formant/boundary controls frozen). NOT started until Phase 0 reads out and the arm morphology is pre-registered.

## 4. Acceptance — Entry-Spec four gates + generalization check
Gate 0 developer self-check (≥80% first-listen, no systematic confusion) → Gate 1 word-level ASR (Qwen3-ASR Cantonese, word ID ≥0.85) → Gate 2 rapid listen (≥0.70, 1-2 listeners) → Gate 3 formal panel (pre-registered criteria, N≥5 ATTESTED). No render enters listening without Gate 0-1 pass.

**Generalization check (v2.1 integration, per Speaker-Conditioned Glottal Source Modeling §IV.4):** in addition to the four gates, the trained prototype must be evaluated on **held-out conditions** — pitches, vowel combinations, and tones not used in fitting/calibration — before any production-integration change request. Waveform reconstruction error on fitted samples is NOT an acceptance metric (registered in the source-modeling DR); the check verifies the source configuration generates novel vocalizations rather than reproducing training segments.


## 5. Phase 0 EXECUTED (2026-10-25) — reading: EXCITATION_SPECTRAL_COLLAPSE (envelope collapse in the AUDIO, caused by source spectral decay; solver formants certified-correct)

Evidence dr2_phase0_out.json:
- **S1 (CheapTrick audio-envelope picks):** natural i resolves F2 at 2594 Hz; **DSS i/e/o/u/a ALL peak at 906 Hz in the audio envelope** — the F2 contrast has collapsed to a single low peak in the rendered audio. The audio envelope does not carry vowel identity.
- **S2 (LF excitation integrity):** harmonic amplitude pattern decays steeply (H1 0.43 → H4 0.016, i.e. F2-region harmonics ~-36 dB down); **DC offset 24% of peak** (unphysical for volume velocity — flagged); sub-harmonic band clean.
- **S3 (waveguide):** reflection coefficients all valid (max |r| 0.117 < 1) — the tract side is numerically sound, CONSISTENT with the certified solver formants being correct.
- **S4 (boundaries):** onset-strength jumps moderate (max 1.39 vs mean 0.38) — not the primary defect.
- **S5 (minimal isolation, ASR-scored):** isoA (DSS-F0 + natural envelope + natural aperiodicity) yields REAL characters in 3/8 sequences (不/啲/俇你/光明/得) — flat DSS F0 is not the killer; **isoB (natural-F0 + DSS envelope + natural aperiodicity) = ALL interjections (嗯/哦/啊) — the DSS envelope fails to carry identity even under natural excitation controls.**

**Mechanistic reading (converges with D1-0's single-harmonic-carrier finding):** the waveguide transfer function carries the correct formants (certified d_id 0.006), but the LF source's steep spectral decay leaves ~no energy in the F2 harmonic region — the resonance cannot amplify harmonics that are not there. The audio-envelope collapse is EXCITATION-CAUSED. Per §7.5 this lands between rows: envelope collapsed (S1/S5-isoB) with excitation distortion as the cause (S2) — the DR-2 residual arm should be **excitation-spectral restoration** (restore high-harmonic energy / F2-region carriers), constrained by the hard rules (identity/F0/formant-position/boundaries from the physics chain). Note honestly: arm B's fitted LF (tension 1.0) produced an even STEEPER tilt — consistent with its failure; the traditional lever space never included excitation high-frequency energy.


## 6. Phase 0.5 EXECUTED (2026-10-25, v2.0 §7.4.0/§7.4.1) — data audit PASS; energy account: hypothesis PARTIAL (i-vowel directly confirmed)

Evidence dr2_phase05_out.json (+ sf_audit_phase05/ wavs, gitignored):
- **A — Training-data audit: PASS.** 1984/CLS = 1657 SUNG clips (acesinger gamenotes), phoneme-level cross-checked alignment + word/lyric tiers, vocal range ~205–450 Hz — singing corpus matching the target task; no speech-only mismatch. Supervision suitable.
- **B1 — normalization:** the −36 dB figure = H4/H1 relative to the strongest harmonic (windowed-FFT peak).
- **B2/B3 — waveguide gain:** |H| at F2 ≈ |H| at F1 for i/e/a (−0.41/+0.14/+1.24 dB) — the F2 resonance EXISTS (equal-gain, not missing) but cannot compensate a source already −36 dB down there; the tract side is confirmed NOT the collapse site.
- **B4 — DC origin:** the Fant LF volume-velocity pulse naturally carries a non-zero mean (no per-period mean removal in lf_flow); lip-radiation differentiator removes DC at the output — a SIGNAL-DEFINITION property, not an injection bug; flagged for §7.6 engineering review; not the collapse cause.
- **B5 — controlled excitation HF boost (first-difference, +6 dB/oct, same tract/F0):** **i RESTORED — audio-envelope F2 pick moves 906 → 1562 Hz ≈ certified 1590** (i is the worst confusion victim); e/a NOT restored under this crude uniform boost (still 906). Computed reading per pre-registered rule: **EXCITATION_HYPOTHESIS_PARTIAL (1/3)**.

**Root-cause label status (per §6.4):** OBSERVED OUTPUT_ENVELOPE_COLLAPSE stands; HYPOTHESIS EXCITATION_SPECTRAL_COLLAPSE = **PARTIAL — directly confirmed on the critical vowel /i/ (the e/i→a axis' worst victim), unconfirmed on /e//a/ under a single crude uniform boost**. Honest bound: a +6 dB/oct uniform pre-emphasis is the crudest possible intervention; per-harmonic amplitude restoration (exactly what the §6.7 constrained-DDSP arm learns) remains the proper test. The DR-2 prototype proceeds per §6.7 (constrained DDSP harmonic+noise source, offline only) with the residual defined as excitation-spectral restoration, trained on the audited corpus under the §6.5 allow/prohibit/frozen lists.


## 7. DR-2 Offline Prototype v0 (pre-registered 2026-10-25, before implementation)

**Scope (§6.6):** offline sandbox; production untouched (default path bit-exact verified before/after); no production Neural Renderer unfreeze.

**v0 architecture (§6.7 constrained DDSP, minimal instantiation):** excitation = harmonic oscillator bank at the physics-chain F0 with PER-HARMONIC AMPLITUDES derived from the corpus (the allowed "harmonic amplitude residuals" of §6.5); noise branch DEFERRED to v1 (registered); geometry/waveguide/boundaries/identity all from the frozen chain (prohibited lists untouched — no F0/boundary/identity learning, no free spectral filter).

**Amplitude derivation (calibration, not training — v0):** per vowel, from the A1 natural spans: harmonic amplitudes A_n = natural spectrum at n·F0, divided by the frozen waveguide's |H(f)| at those frequencies for the vowel's CERTIFIED geometry (i.e., the source profile the frozen tract needs to reproduce the natural harmonic structure). BOUNDS (§6.5 "bounded"): A_n clamped to [−60, 0] dB relative to H1 of the profile.

**Pass criteria (pre-registered):** (P1) envelope restoration — the S1 CheapTrick picks show an F2-region peak near the certified F2 (±250 Hz) for ≥3/5 vowels (i was already 1 via the crude boost); (P2) Gate-1 movement — the word-sequence ASR char rate > 0 on at least one sequence (any non-zero movement vs the frozen 0.000); (P3) default-path bit-exactness holds. Failure of P1 with P2=0 → the harmonic-residual arm's v0 form is insufficient (escalate to trained v1 or re-examine). Pass → Gate 0 (principal self-check on the v0 renders) before any wider listening.


## 8. Prototype v0 attempt #1 — INVALID (implementation defect; arm NOT tested)

Evidence dr2_v0_envelope_out.json + the requested-vs-rendered profile audit: the oscillator-bank excitation was NOT faithfully delivered — requested near-flat i profile (H1..H10 ≈ 0 dB) vs rendered −3/−11.4/−5.4/−17.6 dB: the render path applies additional processing between lf_flow and the waveguide (aspiration noise injection per the F0-regime map, energy weighting, and/or normalization) that corrupts the harmonic profile. P1 1/5 is therefore an INSTRUMENT-DELIVERY failure, not an arm verdict — registered per the anti-bias rules (never read a number whose input was not verified delivered).

**New mandatory gate P0 (added to the v0 pass criteria):** requested-vs-rendered harmonic profile must match within ±2 dB per harmonic before ANY P1/P2 reading. Fix path (next attempt): locate the aspiration/energy stages in kl_renderer between lf_flow and waveguide injection; either disable them for the pure-harmonic diagnostic or compose the oscillator bank AFTER them (inject at the true source node). Then re-run P0 → P1 → P2.


## 9. v0c formant cascade diagnostic EXECUTED (2026-10-25) — diagnostic evidence only, NOT root-cause final judgment (v2.1 §6.8)

Evidence: `v0c_picks.json` (committed; stimulus wavs `sf_audit_dr2v0/v0c_*.wav` local-only, gitignored). Pure formant cascade: certified formant positions injected directly into a cascade path bypassing the LF source and waveguide mapping, to measure whether F2 positions are recoverable at the audio output.

| Vowel | F2 pickup | Certified F2 | Deviation | Judgment (v2.1) |
|:--|:--|:--|:--|:--|
| /i/ | 1547 | 1590 | 43 Hz | PASS |
| /e/ | 1547 | 1480 | 67 Hz | PASS |
| /a/ | 906 | 1490 | 584 | FAIL |
| /u/ | 1156 | 1310 | 154 | **PENDING** (intermediate — not classifiable as clear failure or recovery) |
| /o/ | 906 | 1330 | 424 | FAIL |

**Root-cause labels per v2.1 §6.4 (now 4):** OUTPUT_ENVELOPE_COLLAPSE (OBSERVED) and EXCITATION_SPECTRAL_COLLAPSE (HYPOTHESIS, PARTIAL per §6) stand; v0c adds VOWEL_DEPENDENT_FORMANT_PICKUP_FAILURE (OBSERVED) and INSUFFICIENT_HARMONIC_CONTRAST (HYPOTHESIS — NOT upgraded to confirmed cause; requires the §10 ablation).

**Interpretation discipline (binding, per v2.1 §6.8.4):**
1. Pickup failure ≠ formant absence — the 906 Hz peak for /a//o/ may be F1-dominance, an F1/F2 merged-peak pickup artifact, or harmonic-sampling; direct per-harmonic measurement at source / waveguide-input / output is required before any single-cause attribution (→ §7.4.1 check 6 / B6).
2. i/e F2-position success ≠ full vowel-identity recovery — bandwidth, F3, tilt, harmonic ratios, and dynamics remain open dimensions.
3. "a-family overlap" is a descriptive reading, not a root-cause conclusion; it must not be cited as one.
4. Metric implication: bare F2 peak-picks are NOT a valid discriminator for /a//o//u/ — the harmonic-residual arm is judged by word-level ASR + P0 profile audit, with F2 pickup as a supporting (not sole) signal.

**Learning-target refinement (v2.1 §6.9):** primary = harmonic amplitude structure restoration (H2/H3 and F2-region contrast); secondary = F2-adjacent harmonic energy on /a//o//u/; **formant positions explicitly excluded from learning** (v0c confirms positions are delivered correctly for i/e; positions stay physics-chain-owned).

**Convergence:** consistent with D1-0 (385 Hz vowel identity carried almost entirely by H1/H2 amplitude — c758295) and Phase 0.5 B5 (/i/ restored 906→1562 Hz by source-side HF boost; /e//a/ not restored by a crude uniform boost — per-harmonic restoration is the proper test).


## 10. MANDATORY pre-training gate — Harmonic Amplitude Ablation (v2.1 §6.10; must pass before ANY DR-2 training)

**Design (change amplitude only, not structure):** fixed = F0, phase strategy, vocal tract geometry, certified formants, phoneme boundaries, duration; only varied = constrained harmonic amplitude envelope (specifically H2/H3 and F2-region energy); forbidden = improving results by moving F0, changing certified formants, or changing phoneme boundaries.

**Success:** harmonic-amplitude-only change restores /a//o//u/ distinguishability (F2 pickup accuracy AND ASR identification) → strong evidence for harmonic amplitude restoration as the primary learning target; training may proceed.

**Failure fallback (in order; do NOT expand DR-2 degrees of freedom):** (1) waveguide loss/dissipation at F2-adjacent frequencies; (2) formant bandwidth parameters (not position); (3) envelope estimator accuracy at low SNR; (4) peak-pickup algorithm validity (is 906 Hz real?); (5) DC offset chain; (6) LF source signal definition at waveguide input. Only after exhausting this path — and with explicit change-request approval — may training proceed with expanded scope.

**Relationship to v0 attempt #1:** the ablation IS the corrected P1/P2 test — the per-vowel corpus-derived amplitude calibration in `dr2_v0_envelope_out.json` stands and is the amplitude envelope to be ablated. Precondition: P0 profile-delivery gate passes (attempt #1 failed delivery, not the arm). Status: **EXECUTED 2026-10-25 — NOT PASSED (P2=0); §6.10.4 fallback engaged** (§12 below).


## 11. Phase 0.5 extension B6 EXECUTED (2026-10-25, v2.1 §7.4.1 check 6) — three-node harmonic tracking

Evidence `dr2_b6_harmonics_out.json` (script `dr2_b6_harmonics.py`, committed; production mirror verified ≤3e-8 = −150 dB FS vs the KLRenderer buffer; same-path double renders bit-identical).

**Three-node chain (all vowels, F0-matched holds + @385):** the LF source is vowel-independent (H2/H1 −9.0 dB, H3/H1 −18.3 dB everywhere); the resample+gain hop is transparent (wg_input ≈ source); ALL shaping happens in the waveguide. The tract DOES boost 2·F0 (which lands at/near certified F1 460–645 for a/i/e) to +5..+8 dB re H1 in the audio — while for /u/ (2·F0=740 in the F1–F2 valley) H2 stays at −17.4 dB.

**Natural comparison (F0-matched 1-1 pairs; vibrato-aware per-frame instrument: pyin F0(t), 80 ms hann / adaptive hop, ±6 % harmonic band, per-harmonic median dB; nat_i_0's single-window comb F0 dev 5.5 % triggered the registered guard → the trajectory-aware instrument replaced it pre-verdict):** natural sung vowels are strongly H1-dominant (H2/H1 −0.8 (u) … −29.5 dB (i@324)) with a ~29 dB BETWEEN-VOWEL H2/H1 spread.

**Deficits (DSS audio rel − natural rel, matched F0; negative = DSS weaker):**

| pair | H2/H1 | H3/H1 | H4/H1 |
|:--|:--|:--|:--|
| a@288.7 ↔ nat_a_0 | **+28.2** | +10.7 | +5.4 |
| i@235.9 ↔ nat_i_0 | **+22.8** | +11.8 | +7.0 |
| i@324.1 ↔ nat_i_1 | **+21.0** | +10.0 | +9.5 |
| e@290.4 ↔ nat_e_0 | **+24.0** | +5.3 | +24.3 |
| u@370.1 ↔ nat_u_0 | **−16.6** | −8.7 | −9.2 |

(/o/ natural DEFERRED — the only natural /o/ span is C0-flagged/excluded.)

**Reading:** the harmonic mismatch is a vowel-dependent PATTERN mismatch, not a uniform HF deficit — DSS carries far TOO MUCH H2/H1 on a/i/e (the tract boosts the F1 shoulder that the natural singer's source leaves weak) and too LITTLE on u (H2–H5 all weak). This is consistent with B5's failure of the uniform +6 dB/oct boost on e/a: a uniform tilt cannot fix a pattern mismatch. It REFINES the v2.1 §6.9 primary target: the residual arm must restore the per-vowel harmonic PATTERN (as the CAL profiles attempt), not add broadband HF energy.


## 12. Harmonic Amplitude Ablation EXECUTED (2026-10-25, v2.1 §6.10) — verdict: NOT PASSED, fallback engaged

Evidence `dr2_v0_ablation_out.json` (script `dr2_v0_ablation.py`, committed; arms PROD/FLAT/CAL per §10; wavs `sf_audit_dr2v0/v0b_*.wav` local).

**P0 (delivery) — PASS, all 5 vowels, max dev ≤ 0.01 dB.** The attempt-#1 defect is fixed by the registered path: the oscillator bank is composed as a WAVEFORM past lf_flow's aspiration/energy/normalization stages and fed at the true source node; the audio harmonic profile equals CAL+transfer exactly (LTI chain verified). Attempt #1's "corrupted excitation" is thereby explained and closed.

**P1 instrument re-registration (registered finding):** the S1/B5-era pick numbers (906 → 1562) came from an UNPERSISTED ad-hoc picker that could NOT be reproduced — cheaptrick (harvest/const-F0), mcep-24 and smoothed-envelope variants all fail to yield any 906 peak on the phase05 anchor wavs. The pick instrument is re-registered inside `dr2_v0_ablation.py` (cheaptrick const-F0 envelope, interior mean, prominence ≥ 3 dB, F1-band [250,900] / F2-band [1000,2200] argmax; anchors measured in-run: boost_i_ctrl → F2-band 1572, boost_i_hf → 1572).

**P1 (F2-band pick within ±250 Hz of certified) — CAL arm 4/5** (a 1507✓ / i 1550✓ / u 1163✓ / e 1550✓ / o 1077✗ by 2 Hz). **DECISIVE control: the FLAT arm picks are identical to CAL for u/e/o** — F2-band peak POSITION is tract-determined; the source amplitude pattern does not move it. And the PROD (frozen, unmodified) arm itself shows in-band F2 peaks for a/i/e (1529/1572/1507 — within ~100 Hz of certified). **Consequence: the v2.1 §6.4 OBSERVED label OUTPUT_ENVELOPE_COLLAPSE as stated ("all vowels concentrated around 906 Hz single peak") does NOT replicate under the persisted instrument — it was largely a pick-instrument artifact; what is real is the F2-region SALIENCE deficit (B6: F2-region harmonics −17..−46 dB re H1; u/o lack any F2-band peak in PROD). Re-qualification of the OBSERVED label is registered for the principal's ruling.**

**P2 (word-level ASR, 7 Phase-B sequences, 爸侶再 excluded — 再 not in certified PCF1) — 0/7 for the CAL-bank arm AND 0/7 for the PROD re-anchor** (CAL: 嗯。×6, 啊！×1 — one uniform sustained-vowel percept; PROD: 啦/我/哦/啊/嗯 — varied interjections; both 0.000 char rate). One implementation bug was caught and fixed in-run before any P2 reading was taken: `seq_bank` initially fed dB values as linear amplitudes → SILENT renders → the first "uniform 係。" outputs were silence transcription and were DISCARDED (anti-bias rule applied).

**Verdict (§6.10.3): ablation gate NOT PASSED** — harmonic-amplitude-only change restores F2-band peak positions (4/5, and FLAT shows the tract does that anyway) but does NOT restore word-level distinguishability (P2 0). Per §6.10.4: DR-2 degrees of freedom are NOT expanded; the fallback checklist status:

1. Waveguide loss/dissipation at F2 — **excluded** (B2/B3 equal-gain; Phase B C-arm 0/8).
2. Formant bandwidth parameters — **OPEN** (never directly tested; next diagnostic candidate).
3. Envelope estimator accuracy — addressed (persisted instrument registered; estimator behaves as expected under verified sources).
4. Peak-pickup validity — **CONFIRMED deficient** (the 906-era instrument; re-registered above).
5. DC offset chain — excluded (B4: signal-definition property, lip differentiator removes it).
6. LF source signal definition at waveguide input — **PRIME SUSPECT**: the static sine bank carries no glottal-pulse temporal structure (no per-period closure/energy envelope, no consonant onsets); the P2 failure (uniform sustained-vowel percept) points at the missing time-domain structure rather than the static spectral pattern.

**Registered conclusion:** the v0 harmonic-residual arm's STATIC-bank form is insufficient as the DR-2 vehicle (study DR §7 pre-registered branch "P2=0 → escalate to trained v1 or re-examine"). Per §6.10.4 any scope expansion (e.g., trained v1 with learned excitation waveform incl. temporal structure) requires the fallback checklist completion (item 2 open) AND an explicit principal change request. Production Neural Renderer remains NOT unfrozen; default path untouched (diagnostic arms only).

**§12.1 v2.2 ruling mirror (2026-10-25):** the principal approved v2.2 — the OBSERVED label reclassification (OUTPUT_ENVELOPE_COLLAPSE → **F2_REGION_SALIENCE_DEFICIT**) is now RULED (no longer pending); EXCITATION_SPECTRAL_COLLAPSE superseded; two HYPOTHESIS labels added — LF_TEMPORAL_STRUCTURE_DEFICIT (primary suspect; Klatt 1979 / Summerfield 1981 spectral-transition landmarks; Titze 1994 nonlinear source-filter coupling) and BANDWIDTH_PARAMETER_ANOMALY (next diagnostic). All ad-hoc pickers retired; the persisted band-argmax instrument is project-instrument. seq_bank bug recorded as implementation deviation (Research Audit §5.2 Layer 3), not "mechanism unknown". Fallback initiated: **bandwidth diagnostic FIRST**, with a Research Audit (below) per the mandatory pre-requirement; if bandwidth is normal → trained v1 evaluation goes to the principal as a change request.


## 13. Research Audit — Bandwidth Diagnostic (v2.2 §5.4 mandatory pre-phase, before execution)

| Item | Content |
|:--|:--|
| Mechanism Principles | Source-filter theory (Fant 1960): the formant bandwidth is set by tract losses (wall viscosity/thermal/radiation) and shapes the resonance's sharpness and valley depth; a formant peak passes only harmonics within ~±BW/2 of its center. At F0 = 385 Hz (harmonic spacing 385 Hz), a normal BW (≈50–150 Hz) puts AT MOST ONE harmonic on the F2 peak — bandwidth anomalies would need to be pathological (>~300 Hz) to wash out F2 salience. Source-filter separation: BW is a tract-side parameter, independent of source spectrum (the FLAT≡CAL pick identity of §12 is the same mechanism). |
| Literature Solutions | de Krom 1993 (JSHR 36, 1034–1047): bandwidth and spectral-tilt effects are separable; increased F1 bandwidth is a breathiness correlate, distinct from broad-band tilt. Kent & Read 2018 review (PMC6002811): measured speech vowel bandwidths ≈ 12–60 Hz (+ measurement tolerance). Fant: BW ≈ 50 Hz near-constant for mid formants. Sundberg (singer's formant work): sung vowels show somewhat broader BW plus a clustered ~3 kHz singer's-formant region. Fleischer et al. 2015: measured vs computed BW agreement methodology. |
| Conclusions Determinable in Advance (no experiment) | (1) BW is tract-side, source-independent — no experiment to "verify". (2) BW affects only the 1–2 harmonics nearest each formant, never a broad band (de Krom 1993) — a uniform HF deficit cannot be BW-caused (already excluded by B6's pattern-mismatch reading). (3) With BW in the normal 50–200 Hz range, F2 peak POSITION salience is intact at 385 Hz spacing — consistent with §12's FLAT/CAL/PROD pick findings. |
| Questions Still Requiring Experimental Quantification | THIS system's actual F1/F2/F3 bandwidths under the certified geometry + loss_alpha = 0.15 (the only unmeasured tract-side parameter) — one signal-analysis probe, no model training: does any formant show anomalous BW (>~200 Hz, or F2-peak flattening)? |
| Engineering Implementation Risk Points | Probe must traverse the IDENTICAL downstream chain as production (interpolate→lattice × GLOTTAL_FLOW_GAIN → wg.forward_varying → back); transfer estimated by output÷input division (global peak-normalization cancels); smoothing width registered (50 Hz) BEFORE reading; BW read at −3 dB (and −6 dB reported) around the certified F1/F2/F3 centers. |

**Exemption note (§5.3):** the mechanism conclusions (1)-(3) are adopted as preregistration premises without experiment; the quantification probe runs because §5.3 explicitly requires measuring this system's specific deviation values.


## 14. B7 Bandwidth Diagnostic EXECUTED (2026-10-25, v2.2 fallback item 2) — BANDWIDTH_NORMAL, fallback checklist COMPLETE

Evidence `dr2_b7_bandwidth_out.json` (script `dr2_b7_bandwidth.py`, committed). Linear sine sweep 100→5000 Hz through the IDENTICAL production downstream chain, per-vowel certified geometry; |H| by output÷input division; 50 Hz smoothing before reading; −3 dB widths around the certified centers.

**Instrument catch (registered):** the first run used the C0 interior window [0.08, 0.40] s — a 0.45 s linear sweep passes F1 (460–645 Hz) at t≈35–60 ms, so the window contained NO sweep energy below ~970 Hz and the F1 division reads were ring/leakage garbage (an apparent "LF shelf" at 125–175 Hz — an artifact, retracted). Window corrected to the full record before any verdict reading; only the corrected run's numbers are valid.

**Results (corrected run — all 15 formant reads valid):**

| vowel | F1 meas/cert (BW) | F2 meas/cert (BW) | F3 meas/cert (BW) |
|:--|:--|:--|:--|
| a | 635.9 / 644.6 (69.3 Hz) | 1494.2 / 1493.8 (68.6) | 2646.2 / 2650.5 (81.4) |
| i | 493.2 / 490.0 (51.8) | 1593.1 / 1593.0 (64.9) | 2737.4 / 2744.8 (71.0) |
| u | 457.9 / 462.1 (54.8) | 1310.2 / 1305.5 (55.2) | 2767.0 / 2769.3 (69.0) |
| e | 551.8 / 548.2 (60.6) | 1483.1 / 1481.4 (62.9) | 2768.7 / 2766.2 (78.4) |
| o | 582.4 / 580.3 (66.6) | 1333.7 / 1328.7 (74.0) | 2709.8 / 2709.3 (102.6) |

Every formant center lands within **≤ 8 Hz** of its certified value; every bandwidth sits in **52–103 Hz** — squarely literature-normal (speech ≈12–60 Hz, Kent & Read 2018 review / Fant ≈50 Hz; sung vowels broader; anomaly threshold 200 Hz); F2/F3 prominences 17–23 dB — no flattening anywhere.

**Verdict: BANDWIDTH_NORMAL — BANDWIDTH_PARAMETER_ANOMALY excluded.** The tract side is now fully exonerated on all three registered parameters: formant positions (certified solver d_id 0.006), gains (B2/B3 equal-gain), and bandwidths (B7). **Fallback checklist COMPLETE:** (1) loss — excluded; (2) bandwidth — excluded (this section); (3) estimator — addressed (persisted instrument); (4) pickup validity — confirmed deficient, ad-hoc pickers retired, persisted instrument registered; (5) DC — excluded (B4); (6) LF temporal structure — remains the PRIMARY SUSPECT (static-bank P2 failure: no per-period closure/energy envelope, no consonant onsets; Klatt 1979 / Summerfield 1981 landmark literature).

**Per the v2.2 §7.10.6 ruling:** with bandwidth normal, the next decision is the **trained-v1 change request** (learned excitation waveform incl. temporal structure, offline only, under the §7.5 allow/prohibit/frozen lists) — PRINCIPAL DECISION. Production Neural Renderer remains NOT unfrozen.

**§14.1 v2.3 ruling mirror (2026-10-25):** the principal approved v2.3 — B7 archived (v2.3 §7.11), BANDWIDTH_PARAMETER_ANOMALY = **EXCLUDED**, and the **trained-v1 change request APPROVED with conditions** (§7.11.4): (1) training-data audit complete before training [SATISFIED — dr2_phase05_out.json: 1984/CLS = 1657 SUNG clips, phoneme-aligned, PASS]; (2) all Entry-Spec gates, none bypassed; (3) offline isolated prototype only; (4) production integration = separate change request; (5) if word-level ASR stays at the P2 ablation baseline (0/7), fallback re-examined — DOF NOT expanded beyond the approved scope. LF_TEMPORAL_STRUCTURE_DEFICIT is the sole remaining primary suspect. v2.2 edition marked Superseded.


## 15. Research Audit — Trained v1 (v2.3 §7.11.4 + §5.4 mandatory pre-phase, before pre-registration)

| Item | Content |
|:--|:--|
| Mechanism Principles | (1) Word-level intelligibility is carried by temporal/segmental structure — spectral transitions as landmarks, consonant onsets, per-cycle amplitude modulation (Klatt 1979; Summerfield 1981) — the registered P2-failure explanation. (2) Source-filter theory: the excitation waveform's per-period shape (closure, skewing, aspiration timing) determines both harmonic amplitudes AND the temporal micro-structure; a static sinusoid bank has neither. (3) Nonlinear source-filter coupling (Titze 1994): real phonation's rich harmonic structure arises with tract back-pressure — in DSS the frozen waveguide provides that coupling during training if gradients flow THROUGH it, so a source-side learned module trained end-to-end inherits the coupling rather than having to model it. |
| Literature Solutions | (1) **NSF** (Wang, Takaki & Yamagishi 2019, arXiv:1904.12088; ICASSP 2019 arXiv:1810.11946): sine-based excitation generated from F0 → neural shaping → waveform; the canonical learned-excitation framework. (2) **Neural Harmonic-plus-Noise Waveform Model** (Wang et al., SSW 2019): NSF + noise branch — matches the registered §7.7 harmonic+noise arm. (3) **GlotNet** (Juvela et al., Interspeech 2018): neural raw-waveform glottal excitation. (4) **GOLF** (Yu et al. 2024, TISMIR / arXiv:2306.17252): glottal-flow source + differentiable filters for SINGING — closest domain precedent. (5) **DDSP** (Engel et al. 2020): learned harmonic amplitudes + filtered noise. **Adaptation (prioritized over reinvention, §5.2 Layer 2):** v1 = NSF-style sine-excitation-from-F0 → SMALL neural shaper → u_g at the true source node → FROZEN waveguide. The DSS twist on NSF: NSF's neural FILTER is REPLACED by the frozen physical waveguide — the network shapes the SOURCE waveform only, architecturally enforcing the prohibition list (no learned spectral filter, no formant ownership). |
| Conclusions Determinable in Advance (no experiment) | (1) Neural shaping of F0-conditioned sine excitation can carry glottal-like temporal structure (NSF + GlotNet + GOLF — ≥2 peer-reviewed precedents, exemption condition 2). (2) End-to-end training through the frozen waveguide is signal-flow-feasible: TractWaveguide is part of the existing differentiable joint graph (joint_graph_v42.py precedent). (3) A source-side shaper cannot move F0 beyond the commanded bank by construction beyond jitter-scale (phase-locked to input) — monitoring still registered. |
| Questions Still Requiring Experimental Quantification | (1) Does the trained excitation move word-level ASR ABOVE the §7.11.4 condition-5 baseline (P2 = 0/7)? (2) Does it generalize to held-out pitches/vowels/tones (study DR §4 generalization check)? (3) How much of the F2_REGION_SALIENCE_DEFICIT (+21..+28 dB a/i/e; −16.6 u) does trained temporal structure close, measured with the persisted B6 harmonic instrument? |
| Engineering Implementation Risk Points | (1) **no_grad audit**: production render wraps the waveguide in `torch.no_grad()` — the training loop must call forward_varying OUTSIDE no_grad; verify gradients flow end-to-end before the first training step (dimension audit per §5.2 Layer 3). (2) Prohibition audit: the shaper must be time-domain source-side — no output-side convolution acting as a spectral filter after the waveguide (architecture-enforced, checked by a unit test on the module graph). (3) F0-ownership monitoring: rendered-output F0 vs commanded (harmonic_f0) must stay within jitter scale — a registered gate metric. (4) Loss: multi-resolution STFT on the waveguide OUTPUT vs the natural corpus audio (no explicit source target — per §7.5 the acquisition method is documented as "none; output-domain supervision through the frozen physical chain", uncertainty = none claimed on source ground truth). (5) Prototype isolation: new module + train script; default production path untouched; P0-style bit-exactness re-verified before/after each session. |

**Exemption note (§5.3):** determinable-advance conclusions (1)-(3) are preregistration premises; the training run itself is the quantification experiment (§7.11.4 condition 5 defines its baseline).

### 15.1 Theoretical Dimension Expansion — LF_TEMPORAL_STRUCTURE_DEFICIT (v2.4 §5.9, BEFORE any training)

Per v2.4 §5.9 the primary-suspect composite "LF temporal structure" is decomposed and evaluated on the three axes (system coverage / literature support / independent verifiability):

| Sub-Dimension | System Coverage | Literature Support | Independently Verifiable? |
|:--|:--|:--|:--|
| Glottal pulse shape (closure slope, open quotient, velocity peak) | Static source, fixed shape | **High** (Titze 1994) — determines harmonic roll-off | Yes — per-period waveform metrics; B6 harmonic instrument |
| Inter-cycle perturbation (jitter/shimmer) | **Not modeled** | High (singer identity/expressiveness) | Yes — jitter/shimmer estimators on rendered vs natural |
| Source-tract coupling (nonlinear interaction) | Waveguide frozen, no coupling during inference; **training-time gradient flow THROUGH the waveguide gives the shaper coupling-experience** (§15 mechanism) | High (Titze 1988/1994) | Partial — indirectly via harmonic structure changes |
| Radiation impedance feedback | Simplified terminal boundary (r_lip) | Medium | Partial — via formant BW/position (B7 instrument) |
| Time-varying tract properties | Geometry interpolation present; waveguide frozen | **High** (Summerfield 1981 — transitions carry intelligibility) | Yes — forced alignment / transition metrics |
| Turbulence/noise source | **NOT MODELED (harmonic source only)** | **High** (fricatives/aspirates = consonant intelligibility core) | Yes — aperiodicity/HNR band analysis |
| Sub-harmonics/nonlinearities | Not modeled | Medium (forte/voiceless transitions) | Yes — sub-harmonic band analysis (S2 instrument) |

**Coverage-gap registration (§5.9 Rule):** **turbulence/noise source** has HIGH literature support and ZERO system coverage → registered as a KNOWN COVERAGE GAP. The v1 experiment design must account for the possibility that this gap (not pulse shape) is the true consonant-intelligibility bottleneck — the §5.10 failure-interpretation rule below is the designated detector. Inter-cycle perturbation and sub-harmonics are likewise zero-coverage (lower literature priority). The registered arm-B/Phase-B evidence (fitted LF still 0/8) is consistent with pulse-shape-only correction being insufficient.

## 16. Trained v1 Pre-Registration (per v2.3 §7.11.4 "approval initiates v1 preregistration"; amended per v2.4 §5.10/§5.11)

**Scope:** offline prototype (§7.6); isolated module; production Neural Renderer NOT unfrozen; default render path bit-exact before/after every session (P0 precedent).

**Architecture (adapted NSF; §7.5 lists enforced architecturally):**
- Input: the frozen physics chain's per-frame F0(t), geometry trajectory, phoneme/phase timeline (identity/boundaries are INPUTS, never learned).
- Source bank: sine excitation at F0(t) (the §6.10-proven bank, now phase-continuous with the chain's F0 trajectory).
- Learned shaper: small dilated-conv/GRU network conditioned on (bank phase/F0 context, frame-level phonation context) → per-sample multiplicative + additive shaping of the bank → u_g(t). NO layers after the waveguide; no learned filter touching the output path.
- Frozen waveguide: TractWaveguide with certified geometry + DEFAULT_PARAMS (gradients flow through it during training — no_grad stripped in the training path only).
- Training data: the audited 1984/CLS corpus (1657 sung clips, phoneme-aligned; PASS per dr2_phase05_out.json). Loss: multi-resolution STFT between rendered output and the aligned natural audio; no source-domain target (documented per §7.5).

**Pass criteria (pre-registered):**
- V1-A (mechanism): trained excitation's rendered audio harmonics close the B6 pattern deficit directionally (a/i/e H2 moves toward natural; u H2-H5 rises) — measured with the persisted B6 harmonic instrument.
- V1-B (word-level, §7.11.4 condition 5): word-sequence ASR char rate > 0 on the 7 Phase-B sequences (baseline 0/7 both arms) — any non-zero movement.
- V1-C (F0 ownership): rendered F0 within jitter scale of commanded on all eval renders.
- V1-D (isolation): production default path bit-exact before/after.
- Failure of V1-B → per condition 5: fallback re-examined, DOF NOT expanded beyond approved scope; results archived either way (negative evidence first-class).

**Acceptance path:** V1 pass → Entry-Spec Gate 0 self-check → Gate 1 (word-level ASR ≥ 0.85) → Gate 2 → Gate 3; generalization check on held-out conditions before any production-integration change request (study DR §4).

**§16.1 v2.4 amendments (mandatory, adopted with the v2.4 change text):**
- **Sub-metrics (§5.10):** no aggregated metric is a sole acceptance criterion. Every V1-B success claim reports the five sub-metrics — vowel distinguishability (vowel classification accuracy), consonant distinguishability (consonant classification accuracy), syllable boundary clarity (forced-alignment score vs annotation), F0 trajectory trackability (extraction success + jitter), speaker identity recognizability (embedding similarity) — and any sub-metric failure triggers a dimension-localized diagnostic write-up per §5.10's failure-interpretation rule (e.g., vowels improve but consonants do not → turbulence/noise coverage gap is the bottleneck → next intervention = neural noise model, NOT further harmonic tuning).
- **Parallel path (§5.11):** **Path A — pre-trained model one-shot inference** (DiffSinger/NSF pre-trained weights inferring the Phase-B test sentences, compared against the static-source baseline) is registered as the approved parallel path for the v1 training period: cost very low (inference only ≤10% of training cost), independent signal (tests whether the learning-excitation direction is fundamentally correct), bounded scope (one inference pass over the 7 sequences + the frozen anchor set, go/no-go = any real-character output), no production risk (frozen list untouched). Path B (parametric glottal model + neural correction) is registered as a CANDIDATE — medium cost, requires principal cost justification before activation. Parallel-path results are mandatory in the same DR entry as V1 results.

**§16.2 Path A EXECUTED (2026-10-25) — PATH_A_GO.** Evidence `dr2_path_a_inference.py` + `dr2_path_a_out.json` (committed; wavs local). Pre-trained DiffSinger Cantonese ONNX chain (the production voicebank used by `_tools/render_test_song.py`: variance B dur+pitch → variance A breathiness/voicing → acoustic depth 0.6 → NSF-HiFiGAN; CPU, no training, no weight changes, frozen list untouched) inferring the SAME 7 Phase-B sequences (one note G4 392 Hz flat, 0.45 s/syllable, durations PREDICTED by the variance model): **real characters appear in 6/7 sequences under the Gate-1 instrument (Qwen3-ASR Cantonese)** — 回波浪 (回+波), 会做泪 (做), 笑不的 (不), 得得得 (得×3), 地波中 (地+波), 汇报是 (0) — while EVERY DSS arm on the same sequences emits uniform interjections only (Phase-B 0/8; ablation PROD 0/7, CAL-bank 0/7). Archived per-row with raw ASR strings; char_rate figures are punctuation-penalized edit distances (conservative). **Reading (the §5.11 purpose): independent information gain confirmed — the learning-excitation direction is fundamentally correct; the DSS defect is not an inherent ceiling of "synthesis on this instrument".**
- **Architecture-level fallback (§5.12):** framework ARMED, not triggered — trigger conditions (all-hypothesis exhaustion / primary-fail + no-parallel-success / external paradigm shift) are currently unmet. If triggered, the feasibility study (option catalog 2–3 alternatives + compatibility analysis + maturity tracking + go/no-go) is opened as a new pre-registration; execution still requires a formal change request; Production Neural Renderer stays frozen until then.

**§16.3 Trained-v1 bounded first pass EXECUTED (2026-10-25/26) — V1-B FAIL (0/7), condition-5 trigger registered, DOF NOT expanded; V1-C PASS; V1-A directional.** Evidence `dr2_v1_source.py` + `dr2_v1_train_log.json` + `dr2_v1_eval_out.json` (committed; ckpt local-only per size policy).

Implementation per §16 (adapted NSF): phase-locked sine bank from corpus gamenote F0 + phoneme embeddings → 5-layer dilated-conv shaper → per-sample gain + bounded additive residual; source-side ONLY (prohibition unit test locks the module graph — nothing after the waveguide); trained END-TO-END THROUGH THE FROZEN WAVEGUIDE (production no_grad stripped; smoke audit: gradients finite+nonzero on ALL shaper params through the frozen tract; §5.2 Layer-3 dimension audit PASS). Data: audited 1984/CLS gamenotes (1657 clips; ph_dur + note MIDI → F0 frames; vowel tokens → certified a44 via the registered VOWEL_KEY map, else neutral geometry; clips 0–399 train / 400+ held-out). Loss: multi-resolution STFT log-mag L1 on unit-RMS signals (no source target — documented per §7.5).

Results (400 CPU steps, ~7h wall — the waveguide backward through the 112k-sample lattice graph is the per-step cost):
- **Training:** loss 50.9 → ~20 range (noisy per-segment, clear downward trend).
- **V1-B (word-level): 0/7** — all sequences transcribe 嗯。 (uniform interjection; identical failure mode to the ablation arms). **§7.11.4 condition 5 fires factually: word-level ASR did not move above the 0/7 baseline → fallback re-examination registered; DOF NOT expanded.**
- **V1-A (harmonic pattern): 4/5 vowels moved toward the natural H1-dominant morphology** — a −14.4 (PROD −2.5, natural −23.1), i −31.8 (PROD −16.5, natural −29.5), e −15.1 (PROD −10.2, natural −17.1); u moved away (−25.2 vs PROD −19.4). The shaper learned corpus-like source tilt/closure structure directionally.
- **V1-C (F0 ownership): PASS — 0.0 Hz deviation on all 5 vowels** (phase-locked bank; prohibition list intact).
- **V1-D (isolation): production path untouched** (tree clean; the training script writes only its own ckpt/log/eval; deterministic double-render previously proven in B6).

**Reading (per §5.10 discipline):** undertrained bounded pass, NOT a mechanism falsification — the loss trend, V1-A directional movement, and Path A GO (real characters 6/7 from the same direction) show the pipeline works end-to-end; 400 CPU steps are simply insufficient for identity carrying. **Fallback re-examination options (PRINCIPAL DECISION):** (a) extended training at proper scale on GPU (AutoDL runbooks; same approved scope — NOT a DOF expansion); (b) Path B activation (parametric glottal model + neural correction — registered candidate; no waveguide-backward, ~order-of-magnitude cheaper per step); (c) hybrid pre-training (shaper on Path-A-style targets, then fine-tune through the waveguide). Parallel-path rule (§5.11) satisfied: Path A results recorded in the same DR entry (§16.2).

**§16.4 Scale-up engineering: numba-compiled waveguide scan (2026-10-26) — GPU transfer REJECTED on mechanism grounds, 10k-step run launched.** The principal provided an AutoDL RTX 4090 box (24 GB; SSH key installed; 128 cores). Pre-transfer audit (§5.2 Layer 3) found `TractWaveguide.forward_varying` is a **Python per-sample loop (S ≈ 112k lattice iterations of tiny tensor ops)** — transferring it to CUDA would be SLOWER than CPU (kernel-launch overhead ~15 µs × 112k × ~6 ops ≈ >10 s per forward) — the GPU route is mechanically inapplicable to the scan-bound cost. Solution: `dr2_v1_fastwg.py` — numba-compiled forward + hand-written **adjoint backward** of the EXACT same recursion (math mirrored op-for-op; no semantic change), with registered validation gates:
- **G1 forward: max relative diff 2.0e-15** vs the torch reference (float64, real corpus geometry, full segment length) — PASS (the originally-registered absolute 1e-10 gate was mis-calibrated against the ~1e6 output scale; superseded by relative gates, recorded).
- **G2 backward: max relative diff 1.5e-15** vs torch.autograd — PASS, after catching TWO registered defects: (1) the refresh-variable naming bug (`r` assigned, `r_j` consumed — reflection coefficients silently zero); (2) the reverse-block coefficient-refresh bug (descending re-entry refreshed only at `t % upd == 0`, leaving the previous block's coefficients active one step too long — abs grad error 60,671 → 9.3e-10 after the fix). Both are §5.2-Layer-3 implementation deviations caught by the validation gates BEFORE any training read.
- **Timing: numba fwd+bwd 372 ms vs 9.8 s for ONE torch forward** at S=110,709 (~150× including the torch backward) → measured training pace **~0.38 s/step** (vs ~64 s/step on the torch path).
- End-to-end fast smoke: render consistency vs the reference path 2.8e-05 (float32-epsilon); gradients finite+nonzero on all shaper params.
- **Windows numba/torch coexistence notes (registered):** flaky exit-127 hard crashes with no traceback were traced to process-level issues distinct from the math (import-order and cache races); the working recipe = import torch before numba + file-redirected runs; recorded for reproduction.
- **10,000-step training launched** (`--steps 10000 --fastwg`, clips 0–399 train / 400+ held-out, same registered design otherwise). GPU box: retained (key installed) for future batch-parallel or Path-B workloads; NOT used for this scan-bound run.

**§16.5 10k-step result (2026-10-26, commit 5f27b96) — V1-A harmonic morphology reaches the natural neighborhood on a/i/u; V1-B STILL 0/7 → the §5.9 coverage gap is the localized bottleneck.** Training loss 50.9 → ~15–20 stable. Eval (persisted instruments):
- **V1-A:** H2/H1 @385 = a **−17.7** (PROD −2.5, natural −23.1), i **−15.0** (natural −14.6), u **−8.0** (natural −0.8, PROD −19.4), e −2.0 (natural −17.1 — moved away), o −17.4 (no natural /o). Three of four measured vowels now sit in the natural neighborhood — the shaper has learned corpus-like per-vowel source morphology.
- **V1-C: F0 ownership exact (0.0 Hz, all 5).**
- **V1-B: 0/7** (啊！/嗯。 uniform interjections). 
- **§5.10 sub-metric decomposition:** F0 trackability PASS; harmonic morphology PASS (a/i/u); **consonant distinguishability FAIL** — the uniform sustained-vowel percept carries no segmental contrast. Per the §5.10 failure-interpretation rule (registered in v2.4 §5.10 verbatim: "vowels improve but consonants do not → noise source deficiency → add a neural noise model rather than continuing to tune the harmonic source"), the operative bottleneck is the **§5.9-registered coverage gap: turbulence/noise source (high literature support, ZERO system coverage)**. The bounded additive residual (±0.3 tanh) cannot carry consonant bursts.
- **Next (within the §7.7 registered architecture — NOT a DOF expansion): v1.1 = trained harmonic shaper + bounded source-side noise branch** ("limited periodicity and aperiodicity residuals" is on the §7.5 allowed list; harmonic+noise was the §7.7 selection all along, deferred at v0/v1-first-pass). The 10k harmonic checkpoint is retained as the v1.1 init.

**§16.6 v1.1 noise branch EXECUTED (2026-10-26, commit 05bc681) — V1-B still 0/7; STRUCTURAL CAVEAT registered: the eval instrument carries NO consonant frames.** v1.1 = harmonic shaper (10k ckpt warm-start) + bounded source-side noise branch (0.3-sigmoid amplitude; deterministic per-(clip,seg) noise; the FROZEN waveguide supplies the formant filtering of the noise — the physically correct aspiration/frication path). Results: loss → 14.4; **V1-B 0/7** (哦/嗯 uniform); V1-A mixed (i −15.3 stable at natural −14.6; e improved −2.0 → −28.9 toward natural −17.1; a/u degraded +2.9/−13.6 — joint re-balancing perturbation from the new head); V1-C F0 exact.

**STRUCTURAL CAVEAT (reframes V1-B):** the 7 Phase-B eval sequences are built from certified PCF1 **FINAL components only** — the rendered chains contain ZERO consonant frames (the certified geometry set covers finals; consonant geometry is a certification-chain coverage gap, NOT a DR-2 learning matter), while Path A's success partly came from DiffSinger rendering FULL syllables (initials+finals from the voicebank dictionary). This is consistent with the human panel recognizing some finals-only renders (2–5/5) while ASR requires syllable onsets (Klatt 1979; Summerfield 1981 — the registered literature). **Therefore V1-B's 0/7 across ALL v1 variants measures the instrument's finals-only ceiling as much as source quality; the §5.9 rule ("the gap may be the true bottleneck even if the primary path succeeds on its own dimensions") is now CONFIRMED on TWO registered gaps** (noise source + consonant geometry).

**Principal decision menu:**
1. **Re-scope the word-level instrument** to CV-carrying renders — requires consonant geometry (outside DR-2's frozen constraints → change request) OR adopt Path-A-style full-syllable rendering as the comparison instrument (no frozen-list change: DiffSinger renders, DSS source swapped in on the vowel spans — a hybrid-instrument change request).
2. **Path B activation** (parametric glottal model + neural correction).
3. **§5.12 trigger assessment: NOT MET** — Path A succeeded, so "primary-fail + no-parallel-success" does not hold; the architecture-level feasibility study stays armed-not-triggered.

ckpt path collision registered: the v1.0 harmonic checkpoint was overwritten at `dr2_v1_ckpt.pt` by the v1.1 run (v1.0 artifacts preserved in git history 5f27b96; ckpts are local-only per size policy).

**§16.8 RULING DR-2-HYB-001 (2026-10-26, FINAL/in force; verbatim archive docs/design/DSS_DR2_HYB_001_Ruling_2026-10-26.md):**

**Findings (binding):** DSS source quality PASSES (hybrid-instrument ASR 0/7 → 4/7 with real characters 得/做/不); finals-only ceiling = the confirmed blocker; harmonic training direction CORRECT (V1-A morphology ↔ V1-B recognized vowels, dual verification); the v1.1 noise branch is NOT the current bottleneck; NO source-side retuning is warranted (any such proposal must first overturn this ruling's factual basis). Path A's success RE-ATTRIBUTED to full-syllable rendering (with initials), not architecture.

**Methodology affirmations:** §5.10 decomposition, §5.9 pre-registered gap recall, §5.11 Path A as the independent reference frame, and the pre-training audit discipline (G1/G2 gates caught two implementation bugs before any training read; numba ~150× enabled 10k-scale training). **Registered疏漏:** instrument coverage completeness was not a mandatory audit item — institutionalized as §5.13 (v2.5), with §5.13.5 archiving the finals-only trap as the canonical case.

**Effect clauses (in force from 2026-10-26):**
1. finals-only sequences are RETIRED as word-intelligibility acceptance instruments; every future V1-B-style evaluation uses consonant-carrying full-syllable sequences (hybrid instrument or post-extension certified geometry).
2. The hybrid instrument (`dr2_hybrid_instrument.py`) is the interim Gate-1 instrument.
3. Standing DR-2 assets: the trained v1.1 source checkpoint, the validated numba fast waveguide (~0.3 s/step), the hybrid instrument script.

**Approved routes:** transition = hybrid instrument (immediate, DR-2 scope); root fix = certification-chain change request (PCF1 finals → CV full syllables, PRIORITIZED, outside DR-2); fallback (if certification stalls) = simplified consonant burst model (noise envelope + spectral tilt, no full geometry certification). §5.12 architecture-level study stays ARMED-NOT-TRIGGERED (Path A succeeded).

**Route-2 initiation (2026-10-26, principal GO):** the certification-chain work package is PRE-REGISTERED — docs/design/DSS_CertChain_CV_Extension_PreRegistration_2026-10-26.md (DSS-CERTCHAIN-CV-EXT-001: Research Audit per §5.4; M1 corpus census EXECUTED — 33.8 % initial-class tokens, 18 distinct initials, registry-v0 coverage ~55 % with affricates/aspirates/kʷ/glides missing; milestones M2–M7 with pre-registered gates G-CV1..G-CV5; M7 = the §5.13 loop-closure experiment — fully-DSS CV renders re-scored on the same instrument that exposed the BLOCKING gap). Execution gated on per-milestone principal go.

**§16.7 Hybrid instrument EXECUTED (2026-10-26, commit b42474f) — HYB_GO: the DSS source carries vowel identity in consonant context.** Principal ruling (option 1, quoted in the ruling message): DiffSinger variance generates full-syllable duration+pitch for the 7 sequences WITH initials; the DSS v1.1 source renders the vowel spans through the FROZEN waveguide; consonant spans stay DiffSinger; same sequences re-scored. Evidence `dr2_hybrid_instrument.py` + `dr2_hybrid_instrument_out.json` (committed; wavs local).

| sequence | ASR (hybrid) | real-char hits | | finals-only v1.1 |
|:--|:--|:--|:--|:--|
| 回拋兆 | 我唔識。 | 0 | | 哦。 |
| 回拋侶 | 我。 | 0 | | 哦。 |
| 得不拋 | **得**。 | **1** | | 嗯。 |
| 回做侶 | 我**做**。 | **1** | | 嗯。 |
| 兆不地 | 是快啲 | 0 | | 嗯。 |
| 回波不 | 我**不**乱 | **1** | | 嗯。 |
| 地拋做 | 啲。 | 0 | | 嗯。 |

**4/7 sequences with real characters (得/做/不 — exactly the vowels e/ou/u whose 10k-trained harmonic morphology reached the natural neighborhood in V1-A), vs finals-only 0/7 uniform interjections, vs the full-DiffSinger ceiling (Path A) 6/7-with-characters.**

**Attribution per the ruling's logic: ASR > 0 → the DSS source carries vowel identity in consonant context — the missing ingredient was consonant rendering, NOT source quality.** The finals-only ceiling registered in §16.6 is confirmed as the blocker. Frozen list untouched (DiffSinger audio = instrument context only; the DSS chain renders exactly as registered).

**Consequence:** the production word-level Gate-1 path requires consonant-carrying rendering — the **consonant-geometry certification gap is now THE bottleneck for the production chain** (a certification-chain matter outside DR-2's scope). Registered follow-ups for the principal: (a) extend the certified geometry set to consonant articulations (certification-chain change request), or (b) adopt the hybrid context as the interim instrument for Gate-1 pre-screens. The trained v1.1 source ckpt is the standing DR-2 asset for either path.


---

## ARC SUMMARY (2026-10-27) — Cantonese Stop Acceptance Development

**Commit range:** 4304b44 to 37e1878 (25+ commits). **Briefing:** docs/reports/DSS_Stop_Acceptance_Development_Briefing_2026-10-27.md.

**What was accomplished:**
- B2 place identification: 0.778, withdrawn, M4 posture fix implemented, acoustic locus gate 4/4 PASS, perceptual test pending
- Aspiration: 0.917 stable (VOT fix + perceptual confirmation)
- Automated chain: L1 + ForcedAligner + ASR, reusable in ~5 min
- 4 instrument defects found and fixed (shuffle determinism, task mixing, label domain, ASR picker)
- 1 architectural gap identified (place cue confined to 20 ms without whole-tract posture)
- numba fast waveguide: 150x speedup, G1/G2 validated
- Methodology freeze M1-M6; constraint provenance audit; ForcedAligner as supplementary instrument
- Governing documents evolved through v2.2 -> v2.3 -> v2.4 -> v2.5

**Pending principal decision:**
1. B2 place re-test with M4 posture (listening required)
2. B3 carrier sentence naturalness (L4 probe)
3. Formal test 20-30 participants (aspiration ready, place pending)
4. CV geometry certification chain (M2-M7, outside DR-2 scope)

**Known limitations:**
- ASR domain gap: free transcription cannot judge physically-modeled renders
- The M4 posture is a rendering-path parameter, not a certified geometry change
- F2/F3 shows no cross-place difference in the steady vowel
- 4 engineering-chosen constants lack perceptual basis (flagged PENDING PERCEPTUAL CONFIRMATION)

### B1p55 Attribution Finding (2026-10-27)

The burst band re-calibration (per-token, PolyU-derived) is identified as the **primary cause of the aspiration perceptual regression** (0.917 to 0.792), not the posture change. VOT is identical at both postures (23.9/63.8 ms). The per-token bands create too much within-pair spectral difference, confusing the aspiration judgment that should be carried by VOT alone. Recommendation: use a compromise band per place pair.
