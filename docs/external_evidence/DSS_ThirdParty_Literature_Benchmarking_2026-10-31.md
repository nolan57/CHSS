# DSS Third-Party Literature & External Research Benchmarking — 2026-10-31 (rev 2)

**Task:** comprehensive, evidence-grounded third-party literature benchmarking of the Deep Audit & Innovation Expansion cycle (parent: `docs/reviews/DSS_DeepAudit_InnovExpand_2026-10-30.md` + `DSS_DeepAudit_InnovExpand_2026-10-31.md`; registry: `docs/external_evidence/DSS_InnovExpand_External_Registry_2026-10-30.md`).
**Method:** every citation verified against a live web source this cycle — publisher page, ISCA/ACL/AAAI archive, PubMed, arXiv, Crossref DOI, official ITU PDF, or repository. ITU standards (BS.1534-3, BS.1116-3, P.800, P.85, P.808) were verified from the **full primary PDFs**, not summaries. The registry's R1/R2/R3 citations were **not** treated as sufficient — they were re-verified item by item; **citation corrections are in §8** (three of them are corrections of THIS report's own rev-1 claims, marked †). Verification tiers:
- **[V+]** verified this cycle, primary text or abstract read;
- **[V]** verified this cycle, bibliographic details + snippet-level core finding;
- **[DERIVED]** explicit in-house calculation (binomial power illustration, §2 Claim 10) — **not a citation**; shown for planning only.

**Repo evidence audited:** DSS_project HEAD `86bfb7b`; gate evidence JSONs verified on disk (`stop_acc_v02/B1b_pool_out.json`, `B1f/B2f_score_out.json`, `analyze_e2_1_token_acoustics_out.json`, `all_gates_out.json`, `b3t/B3T_answers.json`, `vowel_transfer_table.json`).

**Rev-2 changes (external review 2026-10-31):** scoped the Maurer-2014 F0 finding to vowel-anchor validity only (no plosive-intelligibility generalization); repositioned Zee-2003 as a cross-validation *reference anchor set*, not replacement candidates; corrected the BS.1534-3 listener-count reading (upper guideline, not a hard ≥20 floor) and added the "not BS.1534-3 formal grade" labeling rule for internal instruments; downgraded SingMOS-Pro to *potential cross-domain competitor* after confirming it covers Mandarin+Japanese only (no Cantonese); added the explicit power-recompute requirement for 2AFC (no literature table ≠ adequate n); verified and upgraded all six previously-[R] items (§9).

---

## 1. Literature mapping (by domain)

### 1.1 Domain A — Perceptual evaluation methodology

**A-01. ITU-R BS.1534-3 (10/2015), "Method for the subjective assessment of intermediate quality levels of coding systems" (MUSHRA).** [V+ — full PDF]
https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1534-3-201510-I!!PDF-E.pdf
Verified from the primary text: continuous 0–100 scale with five interval labels (Excellent/Good/Fair/Poor/Bad; scale typically ≥10 cm); **standard anchor = 3.5 kHz low-pass, mid-quality anchor = 7 kHz**; hidden reference + hidden anchors mandatory; ≤12 signals per trial; **mandatory training phase** (§5.2); post-screening excludes assessors who rate the hidden reference <90 on >15% of items or the mid anchor >90 on >15% (§4.1.2). **Listener count: §4.2 says "data from no more than 20 assessors are often sufficient" — under tight experimental control. ~20 is an upper guideline under control, not a hard ≥20 floor; looser control needs more.** †(rev-1 said "≥20 required" — corrected.) Most importantly for DSS, §2 states: *it is ideal that listener scores range between 20–80 MUSHRA points; if the majority of conditions fall in 80–100 the results may be invalid*, and lists likely causes of compressed scoring: **naive assessors, non-critical content, or inappropriate test choice**. Transfer: this is a standard-level rule that directly classifies the B3/B3T SD-0 instruments as invalid-grade, and defines exactly what the remediated instrument must contain.

**A-02. ITU-R BS.1116-3 (02/2015), "Methods for the subjective assessment of small impairments in audio systems."** [V+ — full PDF]
https://www.itu.int/rec/R-REC-BS.1116-3-201502-I
**Double-blind TRIPLE-stimulus with hidden reference** (known reference "A" always available; hidden reference + test object randomly on "B"/"C") — †not a "2-in-5" design (rev-1 corrected; the five-stimulus description was wrong). Continuous 5-grade impairment scale 1.0–5.0, reported as SDG vs the hidden reference; expert listeners; "data from 20 subjects are often sufficient" (§3.3); sessions ≤10–15 trials / 20–30 min; warns (citing Poulton 1992) that pre-defined intermediate anchor labels can themselves bias grading. Transfer: the small-difference standard — relevant only for near-transparent build comparisons; the Poulton caveat also cuts against over-anchoring DSS's remediated instrument.

**A-03. ITU-T P.800 (08/1996) and ITU-T P.85 (06/1994 + Amdt 1, 2013).** [V+ — full PDFs]
P.800 defines ACR/DCR/CCR and MOS — and **requires NAIVE listeners** (Annex B.4.4: random from the normal user population, no quality-work involvement, no recent test participation) — the deliberate opposite of the trained-panel standards. P.85's verified attribute set for synthetic speech: overall impression, **listening effort**, **comprehension problems**, articulation, **pronunciation** (no anomalies → very annoying), speaking rate, **voice pleasantness**, acceptance; each message presented twice (comprehension questions, then ratings). Transfer: the P7-T layered instrument should map its layers onto P.85 vocabulary; note the P.800-vs-BS.1534 naive/trained split when choosing which standard an instrument claims to follow.

**A-04. ITU-T P.808 (06/2021), crowdsourced subjective evaluation; Naderi & Cutler 2020 (Interspeech 2020, arXiv:2005.08138); Naderi et al. 2020 (QoMEX 2020, arXiv:2003.11300).** [V+ — standard PDF + abstracts]
P.808 mechanics verified: **≥8 ratings per stimulus, 96 votes per condition, one gold-standard + one trapping (catch) question per 10 stimuli**, qualification→training→rating workflow with environment/headphone checks. The two Naderi papers are distinct: arXiv:2005.08138 = open-source P.808 implementation + validation vs lab P.800; arXiv:2003.11300 = effect of **vote count** on reliability/validity (registry C7's citation is correct as-is; rev-1's §8 correction row #9 is retracted — see † in §8). Transfer: the E1E2 "sentinel" row should adopt the concrete P.808 ratio (1 gold + 1 trap per 10 stimuli) and the ≥8-ratings floor for any crowdsourced-style instrument.

**A-05. Wester, Valentini-Botinhao & Henter 2015, "Are we using enough listeners? No! — An empirically-supported critique of Interspeech 2014 TTS evaluations," Interspeech 2015, pp. 3476–3480, DOI 10.21437/Interspeech.2015-689.** [V+ — abstract]
>60% of Interspeech-2014 TTS papers based conclusions on tests with **fewer than 20 listeners**; re-analysis of Blizzard Challenge 2013 shows a MOS naturalness test reaches a **stable significance level only above ~30 listeners**; too few listeners changes rank order and significance patterns. Transfer: the decisive external anchor for the B1b power finding — single-session 2AFC (24 trials, N=1) and the N≥5 interim panel are directional instruments only; the 20–30-participant formal panel is the minimum decisive instrument.

**A-06. Green & Swets 1966, *Signal Detection Theory and Psychophysics* (Wiley); Macmillan & Creelman 2005, *Detection Theory: A User's Guide*, 2nd ed. (Lawrence Erlbaum, ISBN 0-8058-4231-4).** [V]
Existence/publishers verified via standard bibliographic records; the 2AFC bias-cancellation and d′ = √2·Φ⁻¹(p) relations are textbook-standard content (not page-verified this session). **No canonical peer-reviewed audio/speech paper tabulating 2AFC statistical power by trial count was found** — the nearest verified items are de la Prida et al. 2021 (Applied Acoustics 182:108186, protocol-power comparison) and Düvel & Kopiez 2022 (Behavior Research Methods 54(5):2334–2350, PMC9579092: power analysis is routinely skipped in SDT-style tests; 2AFC holds a slight power advantage over A-Not-A; gives sample-size tables). Transfer: DSS's "single-session 24-trial 2AFC has no power" is literature-*consistent* but literature-*unquantified* — and the correct operational consequence is to **recompute power in-house under the registered Wilson-CI / mixed-effects machinery** (§2 Claim 10, §3.1), not to assume the current sample size from silence.

**A-07. Schoeffler et al. 2018, "webMUSHRA — A Comprehensive Framework for Web-based Listening Tests," Journal of Open Research Software 6(1):8, DOI 10.5334/jors.187; code github.com/audiolabs/webMUSHRA.** [V — Crossref]
†(rev-1 said "144th AES Convention" — corrected; the circulating JAES attribution resolves to an unrelated paper.) Lab-vs-web equivalence: Schoeffler, Stöter, Edler & Herre, WAC 2015 ("web-based experiments lead to comparable results as laboratory experiments" — numbers MEDIUM-confidence). Transfer: ready-made BS.1534-compliant vehicle for panel bring-up (002–005) and the formal instrument: forced-position sliders, anchors, hidden-reference logic, AB/ABX modes.

**A-08. MUSHRA bias literature (Zieliński / Rumsey / Bech; QESTRAL).** [V]
Verified venues: Zieliński, Rumsey & Bech, "On Some Biases Encountered in Modern Audio Quality Listening Tests (Part 1): Review," JAES 56(6), 2008 (~269 cites; no DOI registered; exact pages unverified); Zieliński, "(Part 2): Selected Graphical Examples and Discussion," JAES 64(1/2):55–74, 2016, DOI 10.17743/jaes.2015.0094; Zieliński, "Potential biases in MUSHRA listening tests," AES 122nd Convention, 2007 (Surrey repository record). QESTRAL = "Quality Evaluation of Spatial Transmission and Reproduction using an Artificial Listener" (Surrey/Aalborg; AES convention paper series). **Range equalization bias:** listeners redistribute ratings so the stimulus set spans a similar scale portion regardless of absolute quality; anchor-set composition shifts item scores — absolute scores are not comparable across tests with different anchor sets. **Quantified effect size: not accessible in any full text this cycle** (AES paywalled) — the phenomenon is demonstrated, the magnitude unquantified. Transfer: predicts the SD-0/compressed-scale failure and prescribes the remediation class (anchors + stimulus-set design); DSS should not quote an effect-size number for it.

**A-09. Listener expertise.** [V+ — Olive full text]
**Olive 2003, "Differences in Performance and Preference of Trained versus Untrained Listeners in Loudspeaker Tests: A Case Study," JAES 51(9):806–825**: 256 untrained vs 12 trained listeners; trained listeners most discriminating and reliable, mean F-ratios **3–27× higher** than all untrained categories; trained-panel preferences generalized to the untrained population; quotes Bech's earlier result that one trained listener ≈ seven untrained in statistical confidence. Adjacent: Rumsey, Zieliński, Kassier & Bech 2005, JASA 117(6):3832–3840, DOI 10.1121/1.1904305 (experienced vs naive ratings relationships). Chan 2006 (PubMed 16139475): training improves detection of subtle voice-quality differences. Transfer: supports trained panels for the formal test and caps what listener-001-only results can mean (N=1, untrained).

**A-10. VoiceMOS Challenge 2023 — Cooper, Huang, Tsao, Wang, Toda & Yamagishi, "The VoiceMOS Challenge 2023: Zero-shot Subjective Speech Quality Prediction for Multiple Domains," IEEE ASRU 2023, arXiv:2310.02640.** [V+ — abstract]
†(rev-1 said "Interspeech 2023" — corrected; the overview paper is the ASRU one.) Ten teams, three tracks (zero-shot TTS + singing voice conversion); findings: sub-track predictability differed greatly; singing-voice-converted samples were *not* as hard to predict as expected; diverse training data + listener information drove zero-shot success. Transfer: establishes both feasibility and domain-sensitivity of machine quality proxies on synthetic singing.

**A-11. MOS-prediction proxies (all re-verified this cycle).** [V+ — abstracts]
- **UTMOS** — Saeki, Xin, Nakata, Koriyama, Takamichi & Saruwatari, "UTMOS: UTokyo-SaruLab System for VoiceMOS Challenge 2022," **Interspeech 2022**, arXiv:2204.02152 (†rev-1's "the arXiv number appears incorrect" is **retracted** — 2204.02152 verifies; the venue is Interspeech 2022, and rev-1's "Odyssey" association was wrong). SSL-feature ensemble; won main + OOD tracks of VoiceMOS 2022; widely adopted as TTS auto-eval; follow-ups note high-score underestimation.
- **NISQA** — Mittag, Naderi, Chehadi & Möller, **Interspeech 2021** (†not ICASSP), arXiv:2104.09494: MOS + four dimensions (Noisiness, Coloration, Discontinuity, Loudness); 81 datasets, >13,000 files.
- **DNSMOS P.835** — Reddy, Gopal & Cutler, ICASSP 2022, pp. 886–890, DOI 10.1109/ICASSP43922.2022.9747498, arXiv:2110.01763: SIG/BAK/OVRL from crowdsourced ratings; PCC 0.94–0.98 on its evaluation set.
None of the three abstracts states an explicit OOD limitation; the OOD problem is documented empirically by the VoiceMOS challenges. Transfer: coarse triage signals at best; never acceptance judges.

**A-12. SingMOS (Tang et al. 2024, arXiv:2406.10911; HF `TangRain/SingMOS`: 6,583 Chinese & Japanese clips, 9.07 h, 16/24 kHz; GitHub `South-Twilight/SingMOS` incl. SingMOS-Pro, arXiv:2510.01812).** [V]
**Language coverage verified: Chinese (Mandarin) and Japanese only — no Cantonese coverage found.** SingMOS-Pro adds separate "lyrics MOS" (pronunciation clarity) and "melody MOS" tracks. Transfer: because DSS's renders are **Cantonese singing from a physical synthesis chain**, SingMOS/Pro is a **cross-domain, out-of-distribution instrument** for DSS — a *potential competitor* whose transfer must be tested, not assumed; it is not a drop-in baseline. This scopes its role in Proposal C's comparison (§4, §5-ii.3).

### 1.2 Domain B — Cantonese phonetics, vowels, stops, corpora

**B-01. Zee 2003, "Frequency Analysis of the Vowels in Cantonese from 50 Male and 50 Female Speakers," Proc. 15th ICPhS, Barcelona, 1117–1120.** [V+ — full text incl. all tables]
100 native HK Cantonese speakers, 18 monosyllables in carrier sentence, 5 reps, 9,000 tokens, pitch-synchronous LPC at vowel midpoint. Full F1/F2/F3 tables with SDs for the **7 long vowels [i y ɛ œ a ɔ u]** (male /a/ 805.5/1241.0; female /a/ 1019.1/1487.6 Hz; etc.), plus half-long (centralized, Lindblom undershoot) and 4 short vowels. **Population caveat (rev-2, per external review): speakers are 18–21-year-old university students recorded under CityU lab conditions — age cohort, recording conditions, and dialect-variant mix may differ from DSS's target-singer population. Treat Zee 2003 as a REFERENCE ANCHOR SET for cross-validation of the D-YUE-01 registry — check for systematic offsets before any re-registration decision — NOT as replacement values.** Transfer: the canonical peer-reviewed external cross-check for the 7-vowel identity registry, including the sex split the anchor table may need.

**B-02. Lee & Zee 2003, "Cantonese," J. IPA 33(1):109–112 (Illustrations of the IPA); Zee 1999, "Chinese (Hong Kong Cantonese)," Handbook of the IPA (CUP); Zee 2000, ISCSLP 2000.** [V]
Inventory authority: 6 tones, 11 vowels (7 long + 4 short); (C)V:S vowels undershoot canonical targets; short-vowel center values are not representative of quality. Transfer: governs how anchor vowels may be sampled across duration/posture — the same transfer problem as the burst-band registry, one layer up.

**B-03. Tsui & Ciocca 2000, "Perception of aspiration and place of articulation of Cantonese initial stops by normal and sensorineural hearing-impaired listeners," Int. J. Language & Communication Disorders 35(4):507–525 (PMID 11091821).** [V+]
**Presence of aspiration noise is the important aspiration cue; VOT is a weak cue; place is perceived mainly from formant transitions + release-burst information.** Transfer: the direct peer-reviewed basis for DSS's choice of burst spectral measures over VOT for Cantonese place, and for treating VOT as an independent aspiration contrast. Registry A3 mis-attributes venue as JASA (§8).

**B-04. Clumeck, Barton, Macken & Huntington 1981, "The aspiration contrast in Cantonese word-initial stops," J. Chinese Linguistics 9(2):210–225.** [V]
Adult Cantonese unaspirated stops short-lag vs aspirated long-lag, no category overlap. Transfer: categorical separation assumption behind the aspiration 2AFC contrast.

**B-05. Chodroff, Bradshaw & Livesay 2023, "Subsegmental representation in child speech production: structured variability of stop consonant voice onset time in American English and Cantonese," J. Child Language 50(5):1245–1273.** [V+]
Cantonese adult aspirated-stop VOT ≈ **70–90 ms** (/tʰ, kʰ/); talker-specific /tʰ/–/kʰ/ means strongly correlated ("target uniformity") in both languages. Transfer: (i) gives the VOT window the burst-band gating must respect; (ii) empirically supports cross-cue covariation in **Cantonese** — the transfer-surface premise (Proposal A) has Cantonese-grounded support on the VOT side.

**B-06. Francis, Ciocca, Wong & Chan 2006, "Is fundamental frequency a cue to aspiration in initial stops?" JASA 120(5):2884–2895.** [V+]
Aspiration perturbs onset f0 only ~10 ms after voicing onset; listeners *can* use onset f0 but only beyond naturally produced ranges — speaker-controlled cue enhancement. Transfer: aspiration calibration must be per-voice; synthesized cue values must not assume fixed cross-speaker values.

**B-07. Stevens & Blumstein 1978, "Invariant cues for place of articulation in stop consonants," JASA 64(5):1358–1368.** [V]
Burst spectral **shape classes** (diffuse-falling = labial; diffuse-rising = alveolar; compact = velar) carry place. Transfer: supports the premise "burst spectrum encodes place"; DSS's centroid-band parameterization is a coarser relative of the shape classes. Note the velar "compact" class is the least context-invariant — relevant to the fixed k-band [1500,2500].

**B-08. Zue 1976, "Acoustic Characteristics of Stop Consonants: A Controlled Study," Sc.D. thesis, MIT / Lincoln Laboratory TR-523 (DTIC ADA034600).** [V]
Controlled CV grid over place × vowel; burst frequency + formant-transition direction as perceptually important cues; the design template for measuring small grids. **Exact burst-peak Hz ranges could not be extracted from the primary text this cycle** — the registered bands p [400,1500] / t [2500,4500] / k [1500,2500] Hz must be treated as DSS-internal calibrations *consistent in spirit* with the labial-low/alveolar-high/velar-mid literature, not as published constants. Transfer: grid-design discipline for BB-TS pre-registration.

**B-09. Forrest, Weismer, Milenkovic & Dougall 1988, "Statistical analysis of word-initial voiceless obstruents: Preliminary data," JASA 84(1):115–123.** [V]
Spectral moments (centroid, variance, skew, kurtosis) of obstruent noise as systematic descriptors. Transfer: the centroid IS the DSS-measured quantity; moments framework transfers.

**B-10. Chodroff & Wilson 2014 (JASA 136(5):2762–2772, burst spectrum ↔ voicing); 2017 (J. Phonetics 61:30–47, VOT covariation across talkers); 2018 (Linguistics Vanguard 4(s1), cross-talker predictability of stop cues incl. burst COG).** [V]
Stop cue values covary **predictably across talkers**; partial measurements predict other cues. Transfer: the closest published precedent to the transfer-surface premise — predictability across talkers (analog: postures). Registry A8's usage stands.

**B-11. Alwan, Jiang & Chen 2011, "Perception of place of articulation for plosives and fricatives in noise," Speech Communication 53(2):195–209.** [V+ — full text]
Defines burst cues **relative to vowel-formant prominences** (pA23/pA45 = burst/noise peak in F2–F3 and F4–F5 regions); relative cues work in quiet but degrade under broadband noise, where formant-onset measures dominate. **The paper never tests absolute burst peak frequency, so "relative beats absolute" is a design characterization, not a head-to-head result.** Transfer: validates registering burst peaks relative to the 7 vowel anchors rather than as absolute bands; cautions about noise robustness. Registry A9 mis-attributes venue as JASA and overstates the finding (§8).

**B-12. Sussman, McCaffrey & Matthews 1991, "An investigation of locus equations as a source of relational invariance for stop place categorization," JASA 90(3):1309–1325; Lindblom 1963, "Spectrographic study of vowel reduction," JASA 35(11):1773–1781.** [V]
Per-place linear regression of onset cues across vowel contexts; slope/intercept cluster by place. **No locus-equation study for Cantonese was found** (only weak-venue coarticulation work). Transfer: method-class precedent for "fit per-place regression from a small context grid, interpolate elsewhere" — exactly BB-TS's method shape; a Cantonese locus-equation baseline would itself be a novel contribution.

**B-13. Corpora:** HKCanCor (Luke & Wong 2015, J. Chinese Linguistics; ~30 h conversational, POS-tagged) [V]; **MDCC** (Yu et al. 2022, arXiv:2201.02419; 73.6 h clean read speech — *not* "Ho & Lee") [V+]; Mozilla Common Voice yue (v27: 307 h recorded / 211 h validated, CC0) [V]; "PolyU Corpus of Spoken Chinese (Cantonese)" v1.3 (2015) is the only public referent found for the project's "PolyU CLC" authority label — acronym expansion unconfirmed [V]. **No public "MICA" Cantonese singing corpus and no "CUMS" Cantonese-Mandarin songs corpus were found.** Transfer: for acoustic calibration, MDCC (clean read) is the usable external burst/vowel statistics source; none of these provide *sung* Cantonese with phonetic alignments — the project's own aligned corpus remains its differentiator.

**B-14. Maurer, Mok, Friedrichs & Dellwo 2014, "Intelligibility of high-pitched vowel sounds in the singing and speaking of a female Cantonese opera singer," Interspeech 2014, 2132–2133.** [V+ — abstract page]
**Scope (rev-2, per external review): this is a study of sung/spoken CANTONESE VOWEL identification from ONE professional female opera singer (six long vowels, 172 high-pitched syllables, F0 ~560–860 Hz, 26 listeners). Finding: all six vowels >80% identified up to ~700 Hz; /i a ɔ u/ stay >80% up to ~820–860 Hz. It is NOT a plosive/burst intelligibility result and must not be cited as a general ceiling for consonant perception at high F0. Its correct DSS use: an empirical constraint on whether the VOWEL ANCHORS remain valid at high singing F0 — above ~700 Hz the anchor vowels themselves degrade, so formant-relative burst parameterization (which reads bursts against vowel-formant structure, per B-11) cannot be assumed valid unchanged at high F0. Any extension to plosive perception is an INFERENCE via Tsui & Ciocca's finding that place perception leans on formant transitions + burst (B-03), not a literature result.** Transfer: annotate the identity registry with a vowel-anchor validity envelope in F0; treat n=1 singer as a limitation.

**B-15. Sung Cantonese tone:** Mok 2012 (Speech Prosody; musical training sharpens tone perception) [V]; **Schellenberg & Gick 2020, "Microtonal Variation in Sung Cantonese," Phonetica 77(2):83–106** [V] — 12 choral singers convey lexical tone via within-note microtonal F0 variation. Transfer: tone lives in the F0 path; segmental calibration and tone-melody governance can be layered separately (consistent with the P7-T layered instrument design).

**B-16. Cantonese sibilants:** Yu 2016, JASA 139(4) — Cantonese /s/ spectrum varies systematically with vowel context and individual [V]; Cheng 2022 (Laboratory Phonology) — HK Cantonese consonant mergers incl. /s–ʃ/ [V]. Transfer: the vowel-context regression logic must extend to sibilants (X3's `/s/` gate), and speaker-subgroup spectral targets warn against single-band registration.

### 1.3 Domain C — TTS/SVS architectures, proxy metrics, forced alignment

**C-01. Kelly & Lochbaum 1962, "Speech Synthesis," Proc. 4th ICA, Copenhagen, G42.** [V]
First software implementation of the vocal tract as a piecewise-cylindrical transmission line with scattering junctions; the "Kelly–Lochbaum vocal tract" (see also JASA 2000 retrospective "The meaning of the Kelly–Lochbaum acoustic-tube model"; Välimäki et al. on conical-section improvements). Transfer: the DSS L3 waveguide's direct ancestor; known accuracy limits (cylindrical segmentation) motivate but do not require geometry changes (D6/D7 lock).

**C-02. Wang, Takaki & Yamagishi 2019, "Neural Source-Filter-Based Waveform Model for Statistical Parametric Speech Synthesis," ICASSP 2019** [V]; **+ harmonic-plus-noise NSF with trainable maximum voice frequency (2019/20); + cyclic-noise source signals, Interspeech 2020** [V].
Explicit harmonic source + shaped noise branch with voiced/unvoiced switching. Transfer: the published architecture class that DR-2's V1-B harmonic+noise shaper instantiates; the registered 0/7 consonant-frame gap corresponds to the literature's known weakness of fixed-shaped noise branches for consonants — supporting NS-3's physically-parameterized noise rather than learned shape alone.

**C-03. Klatt 1980, "Software for a cascade/parallel formant synthesizer," JASA 67(3):971–995; Klatt & Klatt 1990, "Analysis, synthesis, and perception of voice quality variations among female and male talkers," JASA 87(2):820–857, DOI 10.1121/1.398945; Fant 1960, *Acoustic Theory of Speech Production* (Mouton, 's-Gravenhage, DOI 10.1515/9783110873429); Fant, Liljencrants & Lin 1985, "A four-parameter model of glottal flow," STL-QPSR 4/1985:1–13.** [V — verified this cycle; previously [R]]
The classical switchable-source architectures (cascade/parallel branches with independent aspiration/frication noise; Klatt & Klatt's voice-quality/breathiness parametrization incl. H1–H2 and spectral tilt) and the LF glottal model DSS already uses. Transfer: authority for where noise branches attach and how aspiration/breathiness parameters behave; NS-3's three-stage design is a modernization, not a contradiction, of this lineage. These are Proposal-B load-bearing references — now bibliographically verified (§9).

**C-04. DiffSinger (Liu, Li, Ren, Chen & Zhao, AAAI-36, pp. 11020–11028, DOI 10.1609/aaai.v36i10.21350) + community ecosystem (MoonInTheRiver/DiffSinger; OpenUtau/openvpi with jyutping Cantonese phoneme support).** [V+ — full text]
†(rev-1 said "MUSHRA-style evaluation" — corrected per full text: DiffSinger used **MOS with 18 qualified listeners** on PopCS — GT 4.30±0.09 vs DiffSinger 3.85±0.11 — plus **CMOS** for ablations and a separate AMT TTS-MOS with 10 testers.) Shallow-diffusion SVS; the open community implementation supports Cantonese phoneme sets for the parallel Path-A reference frame. Transfer: (i) **SVS papers standardly use MOS/CMOS, not MUSHRA** — DSS's planned anchored instrument should be explicitly labeled against which standard it claims grade (MUSHRA-grade formal vs MOS-style informal); (ii) Path A's DiffSinger baseline is well-precedented; (iii) the ASR-ban vs aligner-labeling distinction holds.

**C-05. Matcha-TTS (Mehta et al., ICASSP 2024, arXiv:2309.03199) — Optimal-Transport Conditional Flow Matching.** [V]
OT-CFM/rectified-flow TTS with ODE sampling; Voicebox (NeurIPS 2023) is the larger-scale sibling [registry-carried]. Transfer: the M6 flow-matching residual is squarely inside the current mainstream; novelty is not in flow matching itself but in its *bounded residual on a physical DSP render* (§4).

**C-06. DDSP (Engel et al., ICLR 2020, arXiv:2001.04643).** [V]
Differentiable harmonic-plus-filtered-noise synthesizer with learned interpretable controls. Transfer: the closest ML precedent for an explicit, controllable noise component in a differentiable chain; NS-3 differs by physically-parameterized (not learned) noise and lattice-rate placement.

**C-07. SOFA — Singing-Oriented Forced Aligner (github.com/qiuqiao/SOFA).** [V]
Community attention-based forced aligner for singing (DiffSinger labeling ecosystem); outputs attention-based confidence used to find unreliable alignment segments; used in recent singing-research theses (e.g., Hughes 2025, Univ. of York MPhil). **No peer-reviewed validation paper for SOFA itself was found.** Transfer: DSS's "SOFA confidence p50 0.505 → INSTRUMENT branch" discipline is sound engineering practice, but the confidence score's validity is community folklore, not certified — pin the repo commit/model version in the registry (§3.3, §5).

**C-08. Witt & Young 2000, "Phone-level pronunciation scoring and assessment for interactive language learning," Speech Communication 30(2–3):95–108.** [V]
GOP: likelihood-based phone scoring against a **known transcript** via HMM forced alignment. Transfer: the instrument-class definition DSS's Proposal C relies on — constrained scoring, not free transcription.

**C-09. Fontan et al. 2015, "Predicting disordered speech comprehensibility from Goodness of Pronunciation scores," SLaTE 2015 (ACL Anthology W15-5108).** [V]
GOP-based predicted comprehensibility correlates **r ≈ 0.81** with human ratings **for dysarthric speech**. Transfer: the calibration-to-human pattern works — in a different population, task, and speaking mode; the registry's R3 grade is correct. Registry C2 cited this without author attribution (§8).

**C-10. McAuliffe et al. 2017, "Montreal Forced Aligner: Trainable Text-Speech Alignment Using Kaldi," Interspeech 2017, 498–502.** [V]
Trainable open-source forced alignment. Transfer: the fallback aligner class; in-project alignment of DSS renders is already demonstrated.

**C-11. NeMo Forced Aligner (NVIDIA; token-level confidence for data-cleaning pipelines); Wav2TextGrid (Kadambi et al., arXiv:2411.08842).** [V]
**Established published/engineering practice: alignment confidence filters TRAINING DATA.** No published use of aligner confidence *calibrated to human judgments* for perceptual-evaluation triage was found. Transfer: bounds Proposal C's novelty precisely (§4).

**C-12. WER-as-intelligibility-proxy: "Evaluating Speech Synthesis by Training Recognizers on Synthetic Speech" (arXiv:2310.00706) and Interspeech 2024 confidence-interval work on ASR-based TTS evaluation.** [V]
ASR-WER on synthetic speech is a widely used intelligibility proxy **with documented domain-robustness caveats**. Transfer: DSS's registered ASR free-transcription ban (0/6 over 54 conditions × 4 sources) is consistent with the literature's out-of-domain collapse; the ban is defensible and the known-transcript distinction (C-08/C-09) is literature-clean.

### 1.4 Domain D — Aeroacoustic noise sources, vocal posture, calibration transfer

**D-01. Lighthill 1952, "On sound generated aerodynamically I. General theory," Proc. R. Soc. A 211:564–587 (+ Part II 1954, 222:1–32).** [V]
The acoustic analogy: turbulence as quadrupole sources in a linear wave equation; jet-noise velocity scaling. Transfer: NS-3's theoretical foundation; the registry's "needs low-Mach scaling adaptation" caveat is correct.

**D-02. Shadle 1985, *The Acoustics of Fricative Consonants*, MIT RLE TR-506; Shadle 1991, "The effect of source geometry on source mechanisms in fricative consonants," J. Phonetics 19:409–424.** [V]
Constriction geometry controls turbulence-noise generation and spectra (mechanical tract models). Transfer: constriction-placed, geometry-driven noise = NS-3 stage (ii); tube-model apparatus does not transfer, conclusions do.

**D-03. Krane 2005, "Aeroacoustic production of low-frequency unvoiced speech sounds," JASA 118(1):410–427.** [V+]
Lighthill/Howe frameworks applied to speech; vortical/jet-flow source reasoning localized in the tract. Transfer: source-placement discipline for NS-3 stages.

**D-04. Stevens 1971, "Airflow and turbulence noise for fricative and stop consonants: static considerations," JASA 50(4):1180–1192 (registry says 50(2) — corrected); Stevens 1993, "Models for the production and acoustics of stop consonants," Speech Communication; Stevens 1998, *Acoustic Phonetics*, MIT Press (Current Studies in Linguistics 30, ISBN 9780262194044) [V — book verified this cycle; previously [R]].** [V]
Quasi-steady aeroacoustics of constriction noise (Reynolds-number, pressure, constriction-size parameter ranges); the stop-production model lineage; textbook parameter authority. Transfer: NS-3's parameter-range authority; Stevens 1993 additionally supports place-dependent stop acoustics modeling (relevant to Proposal A's posture dimension).

**D-05. Narayanan & Alwan 2000, "Noise source models for fricative consonants," IEEE Trans. Speech and Audio Processing 8(3):328–344 (registry says JASA — corrected; Haker co-authored the 1994/95 MRI studies, not this one).** [V]
Computational fricative noise sources as functions of flow conditions and tract geometry. Transfer: the computational source-model pattern for NS-3 stage (ii).

**D-06. Sinder & Flanagan, "Synthesis of fricative sounds using an aeroacoustic noise generation model" (JASA) and related ICASSP-era articulatory synthesis work.** [V]
Aeroacoustic source model combined with vocal-tract wave propagation in a working synthesizer. Transfer: **the closest published end-to-end precedent for NS-3** (physics-based noise + waveguide propagation); DSS's delta = three-stage switchability + attribution-by-construction + bit-exact invariants.

**D-07. Birkholz 2006, "Noise Sources and Area Functions for the Synthesis of Voiceless Fricatives" (vocaltractlab.de; also Birkholz & Jackèl, Rostocker Informatik Berichte 30:17–30); Birkholz 2013 (C-V coarticulation for articulatory synthesis).** [V]
Constriction-placed noise sources + enhanced area functions in an articulatory synthesizer; the 2013 work names the open problem of predicting noise-source position/strength/spectral shape. Transfer: direct implementation pattern for NS-3 stage (ii) in a segment-lattice synthesizer; also documents the difficulty BB-TS is attacking on the burst side.

**D-08. Yoshinaga, Nozaki & Wada 2019, "Aeroacoustic analysis on individual characteristics in sibilant fricative production," JASA 146(2):1239 (registry's "2020, J. Sound and Vibration" is a mis-citation); Yoshinaga 2018 PhD (Osaka U.); Guasch et al. 2020 (computational aeroacoustics of sibilants).** [V]
Modern low-Mach vocal-tract jet-noise modeling for /s/. Transfer: modernizes the Lighthill lineage for the exact sound class X3 phase-1 targets; individual-geometry dependence supports per-voice calibration.

**D-09. Sundberg 1974 (spoken vs sung vowels, JASA 55; "Articulatory interpretation of the 'singing formant'," JASA); Sundberg 1987, *The Science of the Singing Voice* (Northern Illinois Univ. Press).** [V]
Sung vowels differ systematically from spoken (lowered F2); singer's formant from larynx lowering/pharynx clustering. Transfer: "posture" in DSS is a scientifically grounded parameter class; sung/spoken posture differences warn that speech-derived calibrations do not transfer to the singing register unmodified — reinforcing BB-TS's posture conditioning.

**D-10. Yanagisawa, Estill, Kmucha & Leder 1989, "The contribution of aryepiglottic constriction to 'ringing' voice quality — a videolaryngoscopic study with acoustic analysis," J. Voice 3(4):342–346.** [V]
Videolaryngoscopic evidence that epilaryngeal ("twang") constriction shapes voice quality — peer-reviewed anchor for the Estill-style "vocal posture" concept. Transfer: supports posture as a governed, physically-meaningful control surface (DSS M4 posture parameter), not merely a tuning knob.

**D-11. Wang, Veltkamp & Kowalski 1991, "Multivariate Instrument Standardization," Analytical Chemistry 63(20):2750–2756, DOI 10.1021/ac00023a016 (registry says 63(23) — corrected); Wang & Kowalski 1992, "Calibration transfer and instrument drift correction," Applied Spectroscopy.** [V]
Piecewise Direct Standardization: local windowed transformation matrices from a few matched transfer samples; plus drift-correction follow-up. Transfer: the method-class template for BB-TS (matched grid points → local transfer); **no PDS application to acoustic/audio calibration was found** — the domain transfer is genuinely untested (R3).

**D-12. Governance lineage: Mitchell et al. 2019, "Model Cards for Model Reporting," FAT* '19, pp. 220–229; Gebru et al. 2021, "Datasheets for Datasets," CACM 64(12); Sculley et al. 2015, "Hidden Technical Debt in Machine Learning Systems," NIPS 2015, pp. 2503–2511.** [V]
Structured versioned documentation artifacts for models/datasets; systemic risks of undeclared dependencies and silent drift. Transfer: the DSS versioned-band registry + applicable-posture annotations + A8/L1 consistency self-check is a domain-specific instance of exactly this lineage — "adapted from prior art," not novel in kind (§4).

**D-13. Plessix 2006, "A review of the adjoint-state method for computing the gradient of a functional with geophysical applications," Geophysical Journal International 167(2):495–503, DOI 10.1111/j.1365-246X.2006.02978.x; PyTorch gradcheck docs.** [V — verified this cycle; previously [R]]
FD gradient verification as standard adjoint practice. Transfer: registry D1's acceptance recipe for differentiable-acoustics validation; consistent with what this cycle could verify (no differentiable-DSP paper performing rigorous FD verification was found).

---

## 2. Gap analysis — claim by claim

Format: (a) what literature confirms; (b) what it contradicts/qualifies; (c) what remains unstudied; (d) does DSS's operational definition match.

**Claim 1 — "Burst spectral centroid/band carries place of articulation" (A8; registered bands p [400,1500] / t [2500,4500] / k [1500,2500] Hz).**
(a) Confirmed: Stevens & Blumstein 1978 (shape classes), Zue 1976 (controlled study), Forrest et al. 1988 (moments), Tsui & Ciocca 2000 (Cantonese place from release-burst + transitions).
(b) Qualified: the literature supports spectral **shape/moments** and **formant-relative** measures; absolute centroid bands per place are a DSS-internal convention — Zue 1976's exact ranges were not extractable, and Alwan et al. 2011 parameterizes relative to vowel formants, not absolute Hz. Velar place is the least context-invariant (B-07), which DSS's fixed k-band does not encode.
(c) Unstudied: burst-centroid bands as a function of tract posture; anything at singing F0.
(d) Definition match: partial — DSS's centroid is a first spectral moment (Forrest-compatible) but the registration is absolute-Hz rather than formant-relative; Alwan et al. 2011 suggests re-parameterizing (§5-i).

**Claim 2 — "Aspiration perception in Cantonese leans on noise presence; VOT is weak" (B1p55 finding; same-place unified bands + VOT-as-independent-contrast recommendation).**
(a) Confirmed directly by Tsui & Ciocca 2000 (Cantonese, normal-hearing listeners) [V+].
(b) Qualified: Francis et al. 2006 shows onset-f0 *can* act as a cue beyond natural ranges — cue enhancement is speaker-dependent; Chodroff et al. 2023 gives adult aspirated VOT ≈ 70–90 ms — VOT must still be rendered inside that window for naturalness even if it is not the primary perceptual discriminator.
(c) Unstudied: aspiration-cue weighting in *sung* Cantonese (no literature at all).
(d) Match: yes — DSS's operational definition (VOT identical 23.9/63.8 ms across configs; aspiration regression attributed to burst recalibration) is compatible with the literature's cue hierarchy, with the caveat that the B1p55 attribution itself was later downgraded by the B1b pool result (the *protocol* was underpowered, not the cue model wrong).

**Claim 3 — "Band×posture joint dependence; each point needs re-measurement" (P-A).**
(a) Confirmed in spirit: stop cues covary systematically across talkers/configurations and are *predictable* from partial measurements (Chodroff & Wilson 2017/2018); sung vs spoken posture differences are systematic (Sundberg 1974); vowel formants shift with tract size (Zee 2003; Khouw & Ciocca 2002 lineage).
(b) Qualified: the literature establishes predictability **across talkers and contexts**, not across DSS's synthetic "posture" parameter specifically; "each point needs re-measurement" is a project-internal observation, not a literature finding — the literature actually predicts the opposite (that a fitted model should transfer).
(c) Unstudied: the joint (burst-band × posture) surface itself (R4 — §4).
(d) Match: the operational grid (3 postures × 3 bands × 3 places) matches Zue-style controlled-grid discipline [V]; the LOPO validation criterion is DSS-original with no published analogue to compare against.

**Claim 4 — "Registered bands predate recalibration → composite CI manufactures false FAILs" (§2.3).**
(a) Confirmed as a *governance* failure class: Sculley et al. 2015 (undeclared consumers, silent dependency drift); model-cards lineage (Mitchell 2019) exists precisely to bind model/version/evaluation-metadata together.
(b) Contradicts: nothing — no literature defends unversioned calibration registries.
(c) Unstudied: acoustic-calibration registries specifically are not a published object (§4, Proposal A).
(d) Match: yes — DSS's fix (versioned bands with applicable-posture annotations + consistency self-check) is the model-card/MLflow pattern applied to acoustic calibration; literature-supported as class, novel as instance.

**Claim 5 — "Noise-source gap: HNR deficit 13–16 dB, flatness ~100×, HF share ~40×; V1-B 0/7" (P-B, E2-1).**
(a) Confirmed as expected physics: classical and modern synthesizers attribute consonant realism to constriction-turbulence sources (Klatt 1980; Shadle 1991; Narayanan & Alwan 2000; Birkholz 2006; Sinder & Flanagan); NSF's shaped-noise branches are known to under-render consonant noise relative to physical sources.
(b) Qualified: HNR as a *quality* metric is more standard in voice-quality literature than in synthesis QA; the specific multi-metric signature (HNR + flatness + HF-share) is DSS's own diagnostic; no external study reproduces these exact magnitudes.
(c) Unstudied: stage-local attribution of rendered noise in any published synthesizer (Claim 7).
(d) Match: the operational definition (render-wide measurements vs natural reference) matches the E2-1 registered caveats (descriptive, control=2 stimuli, A-bias confound) — the literature supports treating it as directional evidence, exactly as the audit does.

**Claim 6 — "Radiation stage contributes 18.5 dB cross-vowel spread" (vowel_transfer_table.json).**
(a) Confirmed in kind: radiation efficiency depends on lip aperture/tract configuration; formant-radiation variation across vowels is textbook (Fant 1960; Stevens 1998).
(b) Qualified: 18.5 dB broadband is a DSS-measured quantity with no published comparable; per-final F0 dependence 5–12 dB is consistent with the literature's F0-formant interaction expectations but not externally benchmarked.
(c) Unstudied: radiation-stage noise injection in waveguide synthesizers as a separate, switchable stage.
(d) Match: operational definition (per-final broadband efficiency) is DSS-specific; fine as internal evidence, must not be presented as literature-derived.

**Claim 7 — "Noise-source attribution should be executable by construction (three-stage chain), not by ablation archaeology" (NS-3).**
(a) Confirmed in lineage: every cited synthesis architecture places noise sources at identifiable stages (Klatt 1980; NSF; Birkholz 2006), enabling source-isolation experiments in principle; aeroacoustics gives stage-specific source mechanisms (Lighthill; Shadle; Krane).
(b) Qualified: no published work performs **systematic ablation-based attribution of rendered noise to synthesis stages against measured render-wide signatures** — the closest are Birkholz's source-modeling studies (model-validation, not attribution gates) and Sinder & Flanagan (end-to-end synthesis, no attribution gate).
(c) Unstudied: the attribution-by-construction + bit-exact switch-off invariant as an acceptance mechanism.
(d) Match: DSS's three stages (glottal/aspiration, constriction, radiation) map cleanly onto the literature's source taxonomy; the bit-exact switch-off (N-G1 pattern) is a DSS governance invention with no external precedent — a strength, not a gap.

**Claim 8 — "Aligner-score ↔ human judgment calibration is feasible" (Proposal C; r≈0.81 anchor).**
(a) Confirmed: Fontan et al. 2015 (GOP→human comprehensibility r≈0.81, disordered speech); GOP machinery mature (Witt & Young 2000); alignment-confidence data filtering is established practice (NeMo NFA; Wav2TextGrid).
(b) Qualified: the r≈0.81 population (dysarthric speakers, clinician comprehensibility constructs) differs from synthetic *singing*; SingMOS/Pro is a competing machine proxy for singing pronunciation clarity **but covers Mandarin+Japanese only — cross-domain for Cantonese and unproven on physical-synthesis renders**; SOFA's confidence has no peer-reviewed validation.
(c) Unstudied: aligner confidence **calibrated to human judgments** as an evaluation-triage instrument (as opposed to training-data cleaning) — nothing published was found.
(d) Match: DSS's triage-only framing with hard "never an acceptance judge" constraint is well-aligned with the literature's known failure modes (out-of-domain proxies; UTMOS high-score underestimation; ASR judges diverge from humans).

**Claim 9 — "ASR free transcription is an invalid judge" (0/6 over 54 conditions × 4 sources).**
(a) Confirmed: WER-proxy literature documents recognizer-domain sensitivity; out-of-domain recognizer collapse on synthetic/singing audio is a recognized failure mode (arXiv:2310.00706; Interspeech 2024 CI work).
(b) Qualified: the literature still uses ASR-WER as a *proxy* in-domain; the DSS ban is stricter than field practice — defensible given the domain gap, but the correct literature framing is "invalid *as a judge for this domain*," not "invalid instrument class."
(c) Unstudied: WER-proxy validity specifically for Cantonese synthetic singing.
(d) Match: yes, with the framing caveat; the known-transcript GOP/MFA distinction is literature-clean (Witt & Young 2000 vs free transcription).

**Claim 10 — "Single-session 2AFC has no statistical power" (B1b pool 0.694 [0.581, 0.789], session SD 0.210).**
(a) Confirmed in class: Wester et al. 2015 (underpowered TTS panels are the norm; stable significance needs >30 listeners for MOS); Düvel & Kopiez 2022 (power analysis routinely skipped in SDT tests); SDT texts (bias/trial-count/d′ relations).
(b) Qualified: **no published 2AFC power table for speech-quality tests exists** — and, per external review (rev-2), the absence of a literature table does **not** mean the current sample sizes are adequate; it means DSS must **recompute power in-house under the registered Wilson-CI / mixed-effects logistic machinery** and pre-register the result.
(c) Unstudied: minimal-trial × minimal-listener power tables for synthesis 2AFC screening (open methods question; DSS could publish one).
(d) Match: yes — B1b is the quantification. **[DERIVED] planning illustration, not a citation** (binomial, one-sided α=0.05, pass-threshold trials): n=16 (≥12) → power 0.29 at true p=0.65 / 0.45 at p=0.70; n=24 (≥17) → 0.36 / 0.56; n=48 (≥31) → 0.59 / 0.84; n=72 (≥44) → 0.79 / 0.96. A 24-trial single-session instrument has <60% power even against a p=0.70 listener (2AFC d′ ≈ 1.09); small effects (p=0.60, d′ ≈ 0.72) need ~96+ trials for even 59% power. This is consistent with the observed B1b session spread (0.917/0.667/0.500 on byte-identical audio).

**Claim 11 — "20–30 listeners formal / N≥5 interim panel" (P7-T; §5.13).**
(a) Confirmed: Wester 2015 (>30 for stable significance; >60% of TTS papers used <20); BS.1534-3/BS.1116-3 ("no more than 20 assessors often sufficient" under tight control; post-screening rules).
(b) Qualified: **the "≥20 trained listeners" figure is an upper guideline under tight control, not a hard floor** (A-01); what the standards do hard-require for formal grade is the training phase, hidden reference/anchors, and post-screening. N≥5 interim can support instrument bring-up and proxy calibration only — never acceptance — and must be labeled "not BS.1534-3 formal grade" until it meets the full design.
(c) Unstudied: optimal interim-panel sizing for proxy calibration (Proposal C's bootstrap-CI approach is a reasonable answer with no external benchmark).
(d) Match: yes, with the training/anchor gap flagged as the main open item before formal deployment.

**Claim 12 — "SD-0 slider-default scale-use failure" (B3 5.0/7 SD 0; B3T 5/5 uniform).**
(a) Confirmed and *standardized*: BS.1534-3 §2 itself declares results possibly invalid when the majority of conditions score 80–100 and attributes compressed scoring to naive assessors, non-critical content, or inappropriate test choice; QESTRAL/Zeiliński's range-equalization bias is the documented mechanism; note SVS papers standardly use MOS/CMOS (DiffSinger: 18 qualified listeners), so DSS should state explicitly which design its instrument claims.
(b) Contradicts: nothing — an unanchored 7-point slider with a default at 4 is a known-bad instrument by standard text.
(c) Unstudied: nothing material; this is settled methodology.
(d) Match: DSS's planned remediation (anchored scales + hidden reference/fillers, applied to ALL instruments before the 164-question formal test) matches the standard; the remaining gap is simply that it is unapplied. One caution from BS.1116-3 (Poulton 1992): anchor labels themselves can bias grading — anchor wording should be pre-registered, not improvised.

**Claim 13 — "Freeze-build deployment with sha guards; evidence JSON colocated with scripts" (governance).**
(a) Confirmed in class: model cards/datasheets/MLflow-style versioning + hidden-tech-debt discipline (Mitchell 2019; Gebru 2021; Sculley 2015).
(b) Qualified: field practice does not bind *acoustic gate thresholds* to *build fingerprints* the way DSS does; DSS's coupling is stricter than published ML governance.
(c) Unstudied: no published governance spec for "render freeze + listening adjudication as the unfreeze vehicle."
(d) Match: yes; DSS exceeds field practice in auditability; the cost is exactly the registry-drift class of failures now observed — which is the argument for versioning, not against freezing.

**Claim 14 — "Voice register/gender mismatch (17.5 cm male-typical geometry vs template F0 208–216 Hz)" (B3T ruling need).**
(a) Confirmed in kind: sung vs spoken vowel articulation differs systematically (Sundberg 1974); the 208–216 Hz template F0 is well below the ~700 Hz level at which Maurer's single-singer data show vowel identification starting to degrade — so the mismatch is a *register-consistency* issue, not an intelligibility-floor violation.
(b) Qualified: no literature directly addresses matched (tract-length, F0-register) template consistency for synthetic singing identity; Maurer 2014 is one singer and vowels only.
(c) Unstudied: perception of register/gender coherence in synthetic singing voices.
(d) Match: DSS's "needs a principal ruling" disposition is right; the literature supplies constraint sets (tract length ↔ formant scaling; vowel-anchor F0 envelope) but no decision rule.

---

## 3. Methodology cross-check — DSS protocols vs established best practice

**3.1 2AFC (v0.2 formal sets B1f/B2f; M1–M6 methodology freeze).**
Strengths vs literature: forced-choice format minimizes bias (Green & Swets 1966; Macmillan & Creelman 2005); feedback practice blocks before formal blocks (M1) match psychophysical practice; **Wilson 95% CIs (Wilson 1927, JASA 22(158):209–212) + Holm correction + subject/item-stratified mixed-effects logistic (methodological anchor: Barr et al. 2013, JML 68(3):255–278 — the standard maximal-random-effects citation) are current best practice**, even though no speech-test-specific methodological paper prescribes exactly this combination; build-fingerprint guards exceed field norms.
Weaknesses the literature predicts: (i) **single-session, N=1 instruments have no power** — proven internally (B1b) and consistent with Wester 2015 and the [DERIVED] binomial illustration (Claim 10); **required action: pre-register a power computation under the Wilson-CI / mixed-effects machinery before the formal test — the absence of a literature table is a reason to compute, not a comfort**; (ii) **listener metadata was missing** from B1b exports — violates P.808-style auditability; must be captured in all future exports (B3c-2 exports already capture listener id); (iii) the L3 floor (0.70 / CI lower 0.55) with 60 trials per set is honest but n=1 precision cannot support sentence-level claims — the claim lock already restricts this correctly; (iv) no pre-registered degenerate-response rule existed for B1b s3 — M1–M6 should add one before the formal test.

**3.2 MUSHRA-style naturalness instruments (B3, B3T).**
Failures vs BS.1534-3: no anchors, no hidden reference, untrained single listener, slider default left at 4 → SD 0 (B3/B3T). BS.1534-3 §2's own text classifies majority-80–100 scoring as possibly invalid with naive assessors listed as a cause — the B3/B3T instruments are invalid-grade by standard text, not merely suboptimal. Remediation (mandatory training phase, hidden reference, 3.5k/7k-style anchors, ≤12 signals/trial, post-screening rules, range-equalization-aware stimulus sets — QESTRAL) is registered as C5 remediation and **remains unapplied**. webMUSHRA (JORS 6(1):8) provides the mechanics. **Grade labeling (rev-2): internal adjudications, bring-up tests, and pre-experiments need not implement the full BS.1534-3 design, but every instrument version must state explicitly whether it is "BS.1534-3 formal grade" or "pre-formal (directional only)" — and pre-formal results must never feed acceptance verdicts.** The 164-question formal test should be run at formal grade; the P.85 attribute list supplies the naturalness/prosody vocabulary; P.808 supplies sentinel ratios if any part is crowdsourced.

**3.3 SOFA confidence (alignment instrument).**
The INSTRUMENT-branch discipline (p50 0.505 degraded → write real instrument branch; segment-level dedup mandatory) is sound. Literature check: alignment-confidence-based **data cleaning is established** (NeMo NFA; Wav2TextGrid), but **SOFA itself has no peer-reviewed validation** — its confidence score is community tooling. Requirements before further reliance: pin the SOFA repo commit + model version + language pack in the registry; treat the confidence distribution as an internal instrument property, re-baselined per corpus expansion (already done: 0.485→0.505).

**3.4 GOP/MFA scoring (Proposal C instrument class).**
The known-transcript vs free-transcription distinction is literature-clean (Witt & Young 2000 vs WER-proxy practice). The GOP→human calibration pattern has one strong external anchor (Fontan 2015, r≈0.81) in a different population. Protocol requirements the literature imposes: bootstrap CIs on the score→human mapping (planned), out-of-domain warning (UTMOS underestimates high scores; proxies degrade cross-domain; SingMOS/Pro has no Cantonese coverage), and a pre-registered "triage-only" contract to prevent proxy creep.

**3.5 Freeze-build deployment governance.**
Arbiter-approved frozen builds (sha `25e4d49fd3c9`/`0ccf1d105c84`), evidence JSON colocated with scripts, committed gate evidence, pre-registration locks — all exceed published ML-governance practice (model cards/datasheets/MLflow do not bind gate thresholds to build hashes). The observed cost — stale-registry false FAILs — is the documented "hidden technical debt" failure mode (Sculley 2015), and the versioned-registry mechanism (Proposal A) is the documented cure. One gap: no versioned **instrument** registry yet (listener metadata, scale versions, SOFA/model versions are scattered); §5 recommends one.

**3.6 Panel bring-up (002–005).**
Scaffolded with stimuli+keys but no answers; no practice-record capture yet; SD-0 remediation unapplied. Literature-implied sequence: instrument self-audit (§5.13) → anchored-scale + sentinel + practice-block instrument (BS.1534-3 mechanics via webMUSHRA; P.808 sentinel ratios; P.85 attributes) → bring-up on the **final instrument version** → proxy calibration → formal test at formal grade. The current plan follows this order; the literature adds the grade-labeling rule (§3.2) and the insistence that bring-up use the final version, not a draft.

---

## 4. Prior-art novelty assessment — Proposals A/B/C

### Proposal A — Posture-Conditioned Burst-Band Transfer Surface (BB-TS) + versioned registry
**Verdict: PARTIAL PRECEDENT (method class) / NOVEL (joint object). Novelty claim stands with sharpened framing.**
- Direct precedent: **none found** — no published (burst-band × tract-posture) calibration surface, no LOPO-validated acoustic-parameter transfer model for stops.
- Partial precedents: cross-talker cue predictability (Chodroff & Wilson 2018 — predictability across *talkers*); locus equations (Sussman 1991 — per-place regression across *vowel contexts*); PDS calibration transfer (Wang 1991 — local transfer matrices from few matched samples, spectroscopy domain only); Zue 1976 (grid-design discipline); Alwan 2011 (formant-relative parameterization); Zee 2003 (external anchor tables).
- Closest adjacent work: Chodroff & Wilson 2018. **Delta:** they observe covariation/predictability across talkers post hoc; BB-TS *builds a predictive surface with pre-registered tolerance and registry-governed versioning* on a synthetic system where "posture" is a controlled parameter, and couples it to a self-checking versioned registry. The registry half is "adapted from prior art" (model-cards/MLflow lineage, D-12); the surface half is "novel contribution beyond prior art" (R4 element as graded — correct).
- Risk to the novelty claim: frame it as *the first* transfer surface for **synthetic-stop burst calibration across tract postures**, not as "no precedent for cue regression" (locus equations would falsify the broader phrasing).

### Proposal B — Attributable Three-Stage Noise-Source Chain (NS-3)
**Verdict: PARTIAL PRECEDENT (each stage) / NOVEL (attribution-gated switchable chain). Novelty claim stands.**
- Direct precedent for the full design: **none found** — no published switchable three-stage noise chain with bit-exact switch-off and measured-signature attribution gates.
- Partial precedents: Klatt 1980 (switchable noise branches); NSF harmonic+noise + cyclic noise (C-02, switchable source architecture, learned shapes); Birkholz 2006 (constriction-placed sources in a segment-based synthesizer); Narayanan & Alwan 2000 (computational source models); Sinder & Flanagan (aeroacoustic source + wave propagation in one synthesizer — the closest end-to-end system); Lighthill/Shadle/Krane/Stevens (source physics); DDSP (explicit differentiable noise component).
- Closest adjacent: Sinder & Flanagan + Birkholz. **Delta:** neither couples stage switchability to (i) a measured render-wide noise signature that each stage's switch-on must reproduce, (ii) bit-exact switch-off as a regression invariant, or (iii) an ablation-attribution acceptance gate. Those three are DSS's contribution — governance-shaped novelty, consistent with the audit's "executable by construction" framing.
- Caution: the *u^n jet-noise scaling* is textbook (Lighthill/Stevens); the R4 element is the integration and the gate, not the scaling law — keep the claim scoped that way.

### Proposal C — Calibrated Aligner-Score Pre-Screen Proxy
**Verdict: PARTIAL PRECEDENT / NOVEL (narrow, exactly as the registry gates it). Novelty claim stands but its competitor set is now precisely scoped.**
- Direct precedent for "aligner confidence calibrated to human judgment for evaluation triage": **none found.**
- Partial precedents: GOP→human r≈0.81 (Fontan 2015 — disordered speech); alignment-confidence data cleaning (NeMo NFA; Wav2TextGrid — training data, not evaluation); machine quality proxies incl. singing (UTMOS, SingMOS/Pro, VoiceMOS 2023 — quality/naturalness, not phonemic-correctness triage); Wester 2015 (power-planning motivation).
- Closest adjacent work: **SingMOS-Pro (arXiv:2510.01812) lyrics-MOS** — but **verified to cover Mandarin + Japanese only (no Cantonese)**, so for DSS it is a **potential cross-domain competitor, not a validated baseline**: any use would be out-of-distribution on two axes (language: yue; system family: physical/DSP chain vs the SVS/VC systems in its training data).
- **Required comparison design (rev-2, per external review): any Proposal C calibration study must run the three-way proxy comparison — (1) SingMOS-Pro lyrics-MOS (cross-domain; test whether it transfers at all before crediting it), (2) UTMOS (speech-domain quality proxy), (3) the current SOFA-aligner score (the in-house candidate)** — each calibrated score→human on the five scored human sets, evaluated on boundary-concentration utility (does the proxy concentrate human ears near the decision boundary better than random ordering?), not correlation alone. Without the three-way run, the claim "aligner score beats available proxies" is untested.
- The instrument-class ruling (known-transcript alignment ≠ banned ASR free transcription) is literature-supported (C-08/C-09/C-12) but remains a principal decision under DSS governance — correctly still gated.

---

## 5. Actionable recommendations (prioritized)

### (i) Literature-backed changes to adopt immediately
1. **Apply C5 remediation to ALL instruments before any further percept collection** (mandatory training phase, hidden reference, 3.5k/7k-style anchors, fillers/sentinels at the P.808 ratio, post-screening rules; webMUSHRA as reference implementation). BS.1534-3 §2 makes the SD-0 instruments invalid-grade by standard text; this is pure best practice, no project-specific research required — and the **grade-labeling rule** (§3.2) must accompany it.
2. **Capture listener metadata (id, timestamp, practice record) in every answer export** — P.808/webMUSHRA make it standard. Add a pre-registered degenerate-response rule to M1–M6 (B1b s3 showed the need).
3. **Cross-validate — do not replace — the 7-vowel anchor table against Zee 2003** (50M/50F tables with SDs, freely downloadable). First test whether discrepancies are a **systematic offset** (age cohort/recording-conditions/dialect-variant mismatch will shift values as a set) vs random scatter; only a systematic-offset finding enters the versioned-registry DR as a re-registration candidate. Zee 2003 is a reference anchor set from an 18–21-year-old student cohort, not the DSS target population.
4. **Parameterize burst bands relative to following-vowel formant structure** (Alwan et al. 2011 pattern) in the registry re-registration DR — the versioned registry (Proposal A's mechanism, adopted from the model-cards lineage) should store (band, posture, vowel-context) with applicable-posture annotations and trigger the A8/L1 consistency self-check on any parameter change.
5. **Pin external tool versions in the registry** (SOFA repo commit/model; MFA version; any proxy model) — alignment-confidence validity is community-level, not certified; version pinning converts it into auditable evidence.
6. **Keep VOT as an independent aspiration contrast** (Tsui & Ciocca 2000; render aspirated VOT inside the ~70–90 ms adult Cantonese window per Chodroff et al. 2023 / Clumeck et al. 1981) — the same-place-unified-band recommendation stands, with the VOT window added as a render constraint.
7. **Pre-register a power computation for the formal test** under the Wilson-CI / mixed-effects machinery (Claim 10b) — no literature table exists; compute, don't assume.

### (ii) Proposals requiring PoC before adoption (already admission-gated; keep)
1. **BB-TS LOPO PoC (A)** — pre-registered 3×3×3 grid, measurement freeze, LOPO tolerance = min(half perceptually-discriminative band width, 2× within-posture re-measure SD), must beat per-posture recalibration on the held-out posture. Literature adds one requirement: report the surface against the **Chodroff & Wilson 2018 cross-talker covariation expectation** as a sanity prior (cue values should transfer more smoothly than independent re-measurement implies).
2. **NS-3 three-stage isolation probe (B)** — after the render-unfreeze DR, only if E-line stays product-relevant. Literature adds: benchmark stage-(ii) output spectra against **Birkholz 2006 / Narayanan & Alwan 2000 / Stevens 1971** predicted ranges, and cite Sinder & Flanagan as the closest system precedent in the probe's pre-registration. (The Proposal-B-critical references are now bibliographically verified — §9.)
3. **Aligner calibration study (C)** — after the principal's instrument-class ruling, with the **mandatory three-way proxy comparison** (SingMOS-Pro cross-domain / UTMOS / SOFA score) and boundary-concentration utility as the criterion (§4).

### (iii) Claims the literature undermines — downgrade or correct
1. **Downgrade "relative burst peaks beat absolute peaks" (registry A9) to design-support only** — Alwan et al. 2011 never runs the head-to-head; it defines relative cues and shows their noise-robustness profile. The re-parameterization recommendation (§5-i.4) survives; the "outperforms" wording does not.
2. **Correct venue/attribution errors** (full list in §8) — including two rev-1 self-corrections (†): BS.1534-3's listener count is an upper guideline under tight control, not a hard ≥20 floor; BS.1116 is triple-stimulus, not 2-in-5; webMUSHRA is JORS 6(1):8, not JAES; **DiffSinger used MOS/CMOS, not MUSHRA**; UTMOS's arXiv:2204.02152 is correct (venue: Interspeech 2022); registry C7's arXiv:2003.11300 is a real, correctly-characterized paper (QoMEX 2020, votes-per-condition reliability) — rev-1's proposed retraction is withdrawn.
3. **Stop treating the registered p/t/k bands as literature constants** — they are DSS-internal calibrations consistent in spirit with Zue 1976/Stevens & Blumstein 1978; any doc that cites them as externally derived should be corrected (28i/28l already frames them as registered-internal; keep it that way).
4. **Downgrade "each (band, posture) point needs re-measurement" (P-A framing)** — the literature predicts cue *predictability* across configurations (Chodroff & Wilson 2018); the re-measurement burden is a property of the current calibration *process*, not of the acoustics. This strengthens Proposal A's motivation.
5. **Do not generalize listener-001 verdicts** — beyond the internal B1b evidence, the expertise literature (Olive 2003: trained listeners 3–27× more reliable; BS.1534-3 §2 lists naive assessors as a compression cause) shows single-untrained-listener results are bring-up evidence only.
6. **Do not cite Maurer 2014 as a plosive/singing intelligibility ceiling** — it bounds *vowel-anchor validity* at high F0 in one singer; nothing more (B-14).

### (iv) Open research questions requiring new experiments
1. **Sung-Cantonese consonant intelligibility** — no literature exists (only vowels: Maurer 2014). DSS's formal test + X3 diagnostic will generate the first data of this kind; publishable.
2. **(Band × posture) burst-cue transfer in synthesis** — no literature; the BB-TS PoC is the experiment.
3. **Aligner-confidence→human-judgment calibration for synthesis evaluation triage** — no literature; the Proposal C calibration study is the experiment (with the three-way proxy comparison).
4. **Minimal-trial × minimal-listener power tables for 2AFC synthesis screening** — no published table found; DSS's B1b/B1f arc plus the [DERIVED] binomial illustration is already half the study.
5. **Stage-attribution of rendered noise vs measured render-wide signatures** — no literature; NS-3's isolation probe is the experiment.
6. **Register-coherence perception in synthetic singing (tract length vs F0 register)** — no literature; the pending voice-register ruling should record its evidence base as a first data point.
7. **Cantonese locus equations** — no dedicated study found; a by-product of BB-TS grid measurement (onset-F2 vs target-F2 regressions per place) would fill a phonetics gap at near-zero marginal cost.

---

## 6. Beyond the baseline — extensions combining literature with DSS evidence

Prioritized by decision-bottleneck resolution, not novelty for its own sake. Classification per extension: **[S]** supported by prior art, **[A]** adapted from prior art, **[N]** novel beyond prior art.

**E-1. Anchored perceptual instrument program (panel calibration) — NON-OPTIONAL PREREQUISITE. [S/A]** — *Improves:* the perceptual bandwidth bottleneck (every verdict currently routes through listener 001; SD-0 persists in B3T; BS.1534-3 §2 classifies the current instruments invalid-grade). *Adopts:* BS.1534-3 anchors/hidden-reference/training-phase/post-screening, P.808 sentinel ratios, QESTRAL range-equalization design, P.85 attribute vocabulary, webMUSHRA tooling [S]; adapted to DSS's port-8765 frozen-build deployment and §5.13 self-audit [A]. *New risk:* over-fitting the instrument to the bring-up panel; anchor choice needs a principled definition (DSS's degraded-render analog of the 3.5k anchor must itself be versioned); Poulton-1992-style over-anchoring bias. *Evidence needed:* bring-up test pass on listeners 002–005 with the final instrument version; scale-use distribution (SD > 0, 20–80-point usage per BS.1534-3 §2) recorded as instrument evidence. *Governance:* instrument DR under the existing §5.13 self-audit; no render changes; **apply before the 164-question formal test — highest priority, blocks the most decisions**.

**E-2. Versioned acoustic registry with applicable-posture annotations + consistency self-check. [A/N]** — *Improves:* eliminates the registry-drift false-FAIL class now blocking the A8/L1 adjudication (audit §2.2/2.3). *Basis:* model-cards/MLflow governance [A]; the acoustic-domain instance (versioned bands + posture annotations + auto-consistency on parameter change) is DSS-original [N]. *New risk:* governance overhead per re-registration; version proliferation. *Evidence needed:* replay the 28i/28l status history under the versioned registry as a dry-run (show the false-FAIL would not have fired). *Governance:* the already-queued registry re-registration DR is the vehicle; adopt before the plosive deployment adjudication.

**E-3. BB-TS transfer surface. [N core / A method]** — *Improves:* converts per-point re-measurement into an uncertainty-quantified model; feeds the stale-vs-genuine decomposition the adjudication needs. *Basis:* locus-equation/covariation/PDS method class [A]; the joint surface + LOPO gate [N]. *New risk:* extrapolation beyond the measured grid; silent adoption without registry update. *Evidence needed:* the pre-registered LOPO PoC (tolerances already specified); fail ⇒ STOP-PASS with negative evidence retained. *Governance:* measurement freeze + pre-registration doc; registry DR if adopted; no render-path change — **second priority, unblocks the same decision as E-2**.

**E-4. NS-3 attributable noise chain. [A physics / N gate]** — *Improves:* one root problem, two ends — V1-B 0/7 consonant gap and E2-2 noise localization; removes manual archaeology (B3T's four crackle sources cost). *Basis:* Klatt/NSF/Birkholz/Narayanan-Alwan/Sinder source placement [A — key references now verified, §9]; the attribution gate + bit-exact invariants [N]. *New risk:* render-freeze breach if the probe leaks into production; double-render maintenance. *Evidence needed:* three-stage isolation probe reproducing E2-1's measured signature; V1-class bounded pass under §5.10 reading rules. *Governance:* render-unfreeze DR first; **third priority — sequenced behind the E2-1 product-relevance adjudication** (if the E-line loses product relevance, this drops).

**E-5. Calibrated aligner pre-screen. [N narrow]** — *Improves:* human-ear allocation on the 19-primitive long tail and panel candidate screening. *Basis:* GOP/Fontan/NFA precedent class [A]; the human-triage calibration [N]. *New risk:* proxy creep into acceptance; SOFA confidence's unvalidated provenance; SingMOS-Pro's cross-domain (no-Cantonese) status. *Evidence needed:* the **three-way proxy calibration** (SingMOS-Pro lyrics-MOS / UTMOS / SOFA score) on the 5 scored human sets with bootstrap CIs and boundary-concentration utility. *Governance:* principal instrument-class ruling first (design-only until then) — **fourth priority; cheap, but its value depends on E-1/E-3 fixing the measurement side first**.

**E-6. F0-aware identity-anchor governance. [S evidence / A application]** — *Improves:* prevents silent invalidation of **vowel-anchor**-relative burst calibration in the singing register. *Basis:* Maurer et al. 2014's vowel-identification ceiling (~700 Hz safe, one singer) [S]; DSS's 208–216 Hz template F0 is currently comfortably inside it, but the anchor table's validity envelope is unregistered. *Scope guard (rev-2):* this constrains **vowel anchors only** — it is not a plosive-intelligibility ceiling. *New risk:* none material (documentation-level). *Evidence needed:* one anchor re-validation sweep at singing-register F0 (the 164-trial formal stimuli can double as the stimulus set). *Governance:* annotate the registry with the valid-F0 envelope; folds into the E-2 registry DR.

**E-7. External anchor cross-validation (Zee 2003). [S]** — *Improves:* the identity authority's external defensibility; fills the "PolyU CLC" public-referent gap. *Basis:* Zee 2003 tables [S]. *Role (rev-2):* **reference anchor set for cross-validation** — first check for systematic offset (cohort/recording-condition/dialect mismatch), then decide whether anything enters the versioned-registry DR; no direct replacement, no re-freeze by default. *Evidence needed:* comparison table (DSS anchors vs Zee 2003 male/female means ± SD) with a pre-registered tolerance for what counts as systematic. *Governance:* note in the D-YUE-01 record; independent of the DR queue — **can run immediately, zero render impact**.

---

## 7. Bottom line

The audit's three proposals survive external benchmarking with **correctly scoped novelty** — A's surface and B's attribution gate are genuinely without published precedent; C is novel but its competitor set is now precisely scoped (SingMOS/Pro: Mandarin+Japanese only, cross-domain for DSS; UTMOS: quality-not-phonemics; SOFA: unvalidated community tooling — the three-way comparison is mandatory before any proxy claim). The literature *adds* three things the audit missed: (1) **BS.1534-3 §2's own invalidity rule** for compressed/SD-0 scoring — the current instruments are not merely suboptimal but invalid-grade by standard text, which hardens the case for E-1 as a non-optional prerequisite; (2) a **grade-labeling discipline** separating formal-grade from pre-formal instruments; and (3) a **vowel-anchor F0 validity envelope** (~700 Hz, one singer, vowels only — scoped, not a plosive result). The literature *removes* several over-readings: "≥20 trained" as a hard floor, the "relative-beats-absolute" reading of Alwan 2011, DiffSinger-as-MUSHRA precedent, and — from this report's own rev 1 — the Odyssey/2-in-5/webMUSHRA-venue misattributions (†). It corrects nine citation details in the registry (§8) and verifies all six previously-[R] items (§9). Nothing here justifies unlocking any hard lock in §5 of the audit; everything strengthens the three queued DRs (registry re-registration, render-unfreeze-for-probe, instrument-class ruling) and the non-optional instrument remediation.

---

## 8. Citation corrections to `DSS_InnovExpand_External_Registry_2026-10-30.md`

| # | Registry item | As cited | Verified |
|:--|:--|:--|:--|
| 1 | A3 (Tsui) | "Tsui 2000, JASA" | **Tsui & Ciocca 2000, Int. J. Language & Communication Disorders 35(4):507–525** (PMID 11091821 matches) [V+] |
| 2 | A8 (Chodroff) | "Chodroff & Wilson 2018, Linguistics Vanguard" | stands [V]; drop any "JASA 2017 'two varieties'" conflation — the 2017 J.Phonetics paper is the VOT-covariation one |
| 3 | A9 (Alwan) | "Alwan et al. 2011, JASA — relative beats absolute" | **Alwan, Jiang & Chen 2011, Speech Communication 53(2):195–209**; "beats" is a design characterization, not a head-to-head result [V+] |
| 4 | B4 (Narayanan) | "Narayanan, Alwan & Haker 2000, JASA" | **Narayanan & Alwan 2000, IEEE Trans. SAP 8(3):328–344** (Haker co-authored the 1994/95 MRI studies) [V] |
| 5 | B8 (Stevens 1971) | "JASA 50(2)" | **JASA 50(4):1180–1192** [V] |
| 6 | B9 (Yoshinaga) | "Yoshinaga et al. 2020, J. Sound and Vibration" | **Yoshinaga, Nozaki & Wada 2019, JASA 146(2):1239** [V] |
| 7 | B10 (NSF) | "arXiv:1810.11946 + cyclic-noise follow-up" | ICASSP 2019 verified; cite the specific cyclic-noise paper (Interspeech 2020 lineage) rather than "follow-up" [V] |
| 8 | C2 (GOP r≈0.81) | no authors given ("researchgate 281177025") | **Fontan et al. 2015, SLaTE, ACL W15-5108** [V] |
| 9 | C7 (Naderi) | "arXiv:2003.11300" | †**stands — no correction** (rev-1 proposed retraction withdrawn): arXiv:2003.11300 = Naderi, Hößfeld, Hirth, Metzger, Möller & Zequeira Jiménez, QoMEX 2020, "Impact of the Number of Votes on the Reliability and Validity…" — exactly the votes-per-condition claim. Distinct paper: Naderi & Cutler, Interspeech 2020, arXiv:2005.08138 (P.808 open-source implementation + validation) [V+] |
| 10 | C8 (UTMOS) | "arXiv:2204.02152" | †**stands — no correction** (rev-1 proposed retraction withdrawn): arXiv:2204.02152 = Saeki et al., "UTMOS: UTokyo-SaruLab System for VoiceMOS Challenge 2022," **Interspeech 2022** (won main + OOD tracks of VoiceMOS 2022). Clarify venue only — it is not an Odyssey paper [V+] |
| 11 | A4 (PDS) | "Anal. Chem. 63(23):2750" | **63(20):2750–2756, DOI 10.1021/ac00023a016** [V] |

Registry items verified as cited: A1 (Stevens & Blumstein 1978) [V]; A2 (Forrest 1988; Chodroff & Wilson) [V]; A6 (Zue 1976, MIT/DTIC ADA034600) [V — exact Hz ranges not extractable; bands are DSS-internal calibrations]; A7 (Sussman 1991 — exact title says "stop place **categorization**") [V]; B1 (Lighthill 1952, 211:564) [V]; B2 (Shadle 1985 RLE TR-506; 1991 J. Phonetics 19:409–424) [V]; B3 (Krane 2005, 118(1):410) [V]; B5 (Stevens 1998, MIT Press) [V — upgraded from [R], §9]; B7 (Birkholz 2006, vocaltractlab.de) [V]; C1 (Witt & Young 2000, 30(2–3):95–108) [V]; C3 (MFA, Interspeech 2017, 498–502) [V]; C4 (VoiceMOS 2023 — venue: ASRU 2023, not Interspeech) [V+]; C5 (BS.1534-3 + QESTRAL-lineage JAES papers) [V+]; C6 (Wester 2015, pp. 3476–3480) [V+].

---

## 9. Previously-[R] items — same-day verification record + Proposal-B impact

All six items carried as [R] in rev 1 were bibliographically verified the same day (external review requirement). None remains [R].

| Item | Citation (verified) | Proposal-B impact | Status |
|:--|:--|:--|:--|
| Klatt 1980 | "Software for a cascade/parallel formant synthesizer," JASA 67(3):971–995 | **Critical** — the switchable-source branch taxonomy NS-3 modernizes; stage placement authority | [V] |
| Klatt & Klatt 1990 | JASA 87(2):820–857, DOI 10.1121/1.398945 | **High** — aspiration/breathiness noise parametrization (H1–H2, spectral tilt) for stage (i) parameter ranges | [V] |
| Fant 1960 | *Acoustic Theory of Speech Production*, Mouton, DOI 10.1515/9783110873429 | Background (source-filter theory frame) | [V] |
| Fant, Liljencrants & Lin 1985 | "A four-parameter model of glottal flow," STL-QPSR 4/1985:1–13 | **High** — the LF source DSS already renders; stage-(i) boundary condition | [V] |
| Stevens 1998 | *Acoustic Phonetics*, MIT Press, Current Studies in Linguistics 30, ISBN 9780262194044 | **Critical** — parameter-range authority for constriction/aspiration noise (with Stevens 1971) | [V] |
| Plessix 2006 | Geophys. J. Int. 167(2):495–503, DOI 10.1111/j.1365-246X.2006.02978.x | Background (differentiable-acoustics domain, registry D1) | [V] |

**Caveat carried forward:** bibliographic verification confirms these works exist as cited and are the right problem class; page-level parameter values (e.g., Klatt's branch gain tables, Stevens' turbulence formulas) were **not** extracted from the primary texts this cycle. Any NS-3 pre-registration that quotes numeric parameter ranges from them must include a page-level extraction pass first — do not quote numbers from secondary sources.

---

## Appendix — Master table of cited works

| ID | Authors (year) | Title | Venue | Relevance to DSS | Tier |
|:--|:--|:--|:--|:--|:--|
| A-01 | ITU-R (2015) | Method for the subjective assessment of intermediate quality levels of coding systems (MUSHRA) | ITU-R BS.1534-3 | Formal-test mechanics; §2 compressed-scoring invalidity rule; ~20-assessor upper guideline | [V+] |
| A-02 | ITU-R (2015) | Methods for the subjective assessment of small impairments in audio systems | ITU-R BS.1116-3 | Triple-stimulus hidden-reference small-difference tests; Poulton anchor-bias caution | [V+] |
| A-03 | ITU-T (1996; 1994+2013) | P.800 (ACR/DCR/CCR, naive listeners); P.85 (TTS attributes) | ITU-T P.800 / P.85 | Attribute vocabulary for P7-T; naive-vs-trained panel split | [V+] |
| A-04 | ITU-T (2021); Naderi & Cutler (2020); Naderi et al. (2020) | P.808 crowdsourced evaluation; open-source implementation; votes-per-condition reliability | ITU-T P.808; arXiv:2005.08138; arXiv:2003.11300 | Sentinel ratios (1 gold + 1 trap/10); ≥8 ratings/stimulus; 96 votes/condition | [V+] |
| A-05 | Wester, Valentini-Botinhao & Henter (2015) | Are we using enough listeners? No! | Interspeech 2015, 3476–3480 | >30 listeners for stable significance; >60% of TTS papers <20 | [V+] |
| A-06 | Green & Swets (1966); Macmillan & Creelman (2005); de la Prida et al. (2021); Düvel & Kopiez (2022) | SDT foundations; protocol-power comparison; A-Not-A power analysis | Wiley; Erlbaum; Applied Acoustics 182:108186; Behav Res Methods 54(5):2334 | 2AFC bias/d′ theory; power-analysis practice | [V] |
| A-07 | Schoeffler et al. (2018); Schoeffler et al. (2015) | webMUSHRA; web-vs-lab MUSHRA equivalence | JORS 6(1):8, DOI 10.5334/jors.187; WAC 2015 | Reference implementation for bring-up + formal test | [V] |
| A-08 | Zieliński, Rumsey & Bech (2008; 2016); Zieliński (2007) | On Some Biases… Parts 1–2; Potential biases in MUSHRA listening tests | JAES 56(6); JAES 64(1/2):55–74; AES 122nd Conv. | Range-equalization bias mechanism for SD-0 | [V] |
| A-09 | Olive (2003); Rumsey et al. (2005); Chan (2006) | Trained vs untrained listeners; experienced-vs-naive relationships; training methods | JAES 51(9):806; JASA 117(6):3832; J. Voice (PubMed 16139475) | Trained listeners 3–27× more reliable; 1 trained ≈ 7 untrained | [V+] |
| A-10 | Cooper, Huang, Tsao, Wang, Toda & Yamagishi (2023) | The VoiceMOS Challenge 2023 | IEEE ASRU 2023, arXiv:2310.02640 | SVS-track MOS prediction state of the art | [V+] |
| A-11 | Saeki et al. (2022); Mittag et al. (2021); Reddy et al. (2022) | UTMOS; NISQA; DNSMOS P.835 | Interspeech 2022 (arXiv:2204.02152); Interspeech 2021 (arXiv:2104.09494); ICASSP 2022 (arXiv:2110.01763) | MOS-proxy precedents + OOD caveats | [V+] |
| A-12 | Tang et al. (2024; 2025) | SingMOS; SingMOS-Pro (lyrics-MOS / melody-MOS) | arXiv:2406.10911; arXiv:2510.01812 | Mandarin+Japanese only — cross-domain potential competitor for C | [V] |
| B-01 | Zee (2003) | Frequency Analysis of the Vowels in Cantonese from 50 Male and 50 Female Speakers | Proc. 15th ICPhS, 1117–1120 | Reference anchor set (cross-validation, not replacement) for the 7 vowel anchors | [V+] |
| B-02 | Lee & Zee (2003); Zee (1999); Zee (2000) | Cantonese (Illustrations of the IPA); Handbook chapter; ISCSLP formants | J. IPA 33(1); CUP; ISCSLP 2000 | Inventory authority; vowel undershoot / short-vowel caution | [V] |
| B-03 | Tsui & Ciocca (2000) | Perception of aspiration and place of articulation of Cantonese initial stops | IJLCD 35(4):507–525 | Aspiration=noise presence, VOT weak; place from burst+transitions | [V+] |
| B-04 | Clumeck et al. (1981) | The aspiration contrast in Cantonese word-initial stops | J. Chinese Linguistics 9(2) | Categorical VOT separation in adults | [V] |
| B-05 | Chodroff, Bradshaw & Livesay (2023) | Subsegmental representation…VOT in American English and Cantonese | J. Child Language 50(5) | Cantonese aspirated VOT ≈70–90 ms; target uniformity | [V+] |
| B-06 | Francis, Ciocca, Wong & Chan (2006) | Is fundamental frequency a cue to aspiration in initial stops? | JASA 120(5):2884 | f0-aspiration cue enhancement is speaker-dependent | [V+] |
| B-07 | Stevens & Blumstein (1978) | Invariant cues for place of articulation in stop consonants | JASA 64(5):1358 | Burst spectral shape ↔ place (premise support) | [V] |
| B-08 | Zue (1976) | Acoustic Characteristics of Stop Consonants: A Controlled Study | MIT Sc.D. / LL TR-523, DTIC ADA034600 | Controlled-grid template; bands are DSS-internal, not published constants | [V] |
| B-09 | Forrest et al. (1988) | Statistical analysis of word-initial voiceless obstruents | JASA 84(1):115 | Spectral-moment framework (centroid) | [V] |
| B-10 | Chodroff & Wilson (2014; 2017; 2018) | Burst spectrum as a cue…; Structure in talker-specific phonetic realization; Predictability of stop consonant phonetics across talkers | JASA 136(5); J. Phonetics 61; Linguistics Vanguard 4(s1) | Cross-talker cue predictability — closest precedent to BB-TS | [V] |
| B-11 | Alwan, Jiang & Chen (2011) | Perception of place of articulation for plosives and fricatives in noise | Speech Communication 53(2):195 | Formant-relative burst cues (pA23/pA45); noise robustness profile | [V+] |
| B-12 | Sussman et al. (1991); Lindblom (1963) | Locus equations as relational invariance for stop place categorization; Spectrographic study of vowel reduction | JASA 90(3):1309; JASA 35(11):1773 | Per-place regression precedent; no Cantonese locus study exists | [V] |
| B-13 | Luke & Wong (2015); Yu et al. (2022); Mozilla | HKCanCor; MDCC; Common Voice yue | J. Chinese Ling.; arXiv:2201.02419; CC0 | External Cantonese data landscape; none sung+aligned | [V/V+] |
| B-14 | Maurer, Mok, Friedrichs & Dellwo (2014) | Intelligibility of high-pitched vowel sounds…female Cantonese opera singer | Interspeech 2014, 2132 | Vowel-anchor F0 validity envelope (~700 Hz; one singer; vowels only) | [V+] |
| B-15 | Mok (2012); Schellenberg & Gick (2020) | Tone merging/musical training; Microtonal variation in sung Cantonese | Speech Prosody 2012; Phonetica 77(2):83 | Tone carried in F0 path; layered instrument support | [V] |
| B-16 | Yu (2016); Cheng (2022) | Vowel-dependent variation in Cantonese /s/; consonant mergers | JASA 139(4); Lab. Phonology | Sibilant context regression; speaker-subgroup caution | [V] |
| C-01 | Kelly & Lochbaum (1962) | Speech Synthesis | Proc. 4th ICA, Copenhagen, G42 | L3 waveguide ancestor | [V] |
| C-02 | Wang, Takaki & Yamagishi (2019; +2020) | Neural source-filter waveform model; harmonic+noise; cyclic noise | ICASSP 2019; Interspeech 2020 lineage | Switchable harmonic+noise architecture pattern (V1-B class) | [V] |
| C-03 | Klatt (1980); Klatt & Klatt (1990); Fant (1960); Fant, Liljencrants & Lin (1985) | Formant synthesizer software; voice quality; source-filter theory; LF-model | JASA 67(3):971; JASA 87(2):820; Mouton; STL-QPSR 4:1–13 | Classical source taxonomy; LF authority; Proposal-B critical | [V] |
| C-04 | Liu et al. (2022) | DiffSinger: Singing Voice Synthesis via Shallow Diffusion Mechanism | AAAI-36, 11020–11028, DOI 10.1609/aaai.v36i10.21350 | SVS MOS/CMOS practice (not MUSHRA); Path-A baseline; Cantonese ecosystem | [V+] |
| C-05 | Mehta et al. (2024) | Matcha-TTS: A Fast TTS Architecture with Conditional Flow Matching | ICASSP 2024 | Flow-matching mainstream context for M6 | [V] |
| C-06 | Engel et al. (2020) | DDSP: Differentiable Digital Signal Processing | ICLR 2020 | Differentiable harmonic+noise precedent | [V] |
| C-07 | qiuqiao/SOFA (community) | SOFA: Singing-Oriented Forced Aligner | GitHub (no peer-reviewed validation found) | DSS's alignment-confidence instrument; version-pin required | [V] |
| C-08 | Witt & Young (2000) | Phone-level pronunciation scoring…interactive language learning | Speech Communication 30(2–3):95 | GOP instrument class (known transcript) | [V] |
| C-09 | Fontan et al. (2015) | Predicting disordered speech comprehensibility from GOP scores | SLaTE 2015, ACL W15-5108 | GOP→human r≈0.81 anchor (different population) | [V] |
| C-10 | McAuliffe et al. (2017) | Montreal Forced Aligner | Interspeech 2017, 498 | Fallback aligner; in-project alignment demonstrated | [V] |
| C-11 | NVIDIA NeMo NFA; Kadambi et al. (2025) | Token-level-confidence data cleaning; Wav2TextGrid | docs/arXiv:2411.08842 | Established: confidence filters training data (not evaluation) | [V] |
| C-12 | (2023; 2024) | ASR-based TTS evaluation; confidence intervals for ASR-TTS eval | arXiv:2310.00706; Interspeech 2024 | WER-proxy caveats; supports the ASR-ban framing | [V] |
| D-01 | Lighthill (1952; 1954) | On sound generated aerodynamically I (II) | Proc. R. Soc. A 211:564 (222:1) | Aeroacoustic foundation for NS-3 | [V] |
| D-02 | Shadle (1985; 1991) | The Acoustics of Fricative Consonants; effect of source geometry… | MIT RLE TR-506; J. Phonetics 19:409 | Geometry-driven constriction noise (stage ii) | [V] |
| D-03 | Krane (2005) | Aeroacoustic production of low-frequency unvoiced speech sounds | JASA 118(1):410 | Lighthill/Howe applied to speech; source placement | [V+] |
| D-04 | Stevens (1971; 1993; 1998) | Airflow and turbulence noise…; Models for stop consonants; Acoustic Phonetics | JASA 50(4):1180; Speech Communication; MIT Press | Parameter-range authority; place-dependent stop acoustics | [V] |
| D-05 | Narayanan & Alwan (2000) | Noise source models for fricative consonants | IEEE Trans. SAP 8(3):328 | Computational source models (stage ii) | [V] |
| D-06 | Sinder & Flanagan (1990s) | Synthesis of fricative sounds using an aeroacoustic noise generation model | JASA / ICASSP-era | Closest end-to-end physics-noise + waveguide precedent | [V] |
| D-07 | Birkholz (2006; 2013) | Noise Sources and Area Functions for the Synthesis of Voiceless Fricatives; C-V coarticulation | vocaltractlab.de; RIB 30 | Constriction-placed sources in segment-based synthesis | [V] |
| D-08 | Yoshinaga, Nozaki & Wada (2019) | Aeroacoustic analysis on individual characteristics in sibilant fricative production | JASA 146(2):1239 | Modern /s/ aeroacoustics; per-geometry dependence | [V] |
| D-09 | Sundberg (1974; 1987) | Spoken vs sung vowels; singing formant; The Science of the Singing Voice | JASA; NIU Press | Posture as scientific parameter; sung≠spoken calibration | [V] |
| D-10 | Yanagisawa, Estill, Kmucha & Leder (1989) | Contribution of aryepiglottic constriction to 'ringing' voice quality | J. Voice 3(4):342 | Peer-reviewed anchor for "vocal posture" | [V] |
| D-11 | Wang, Veltkamp & Kowalski (1991); Wang & Kowalski (1992) | Multivariate instrument standardization (PDS); calibration transfer & drift correction | Anal. Chem. 63(20):2750; Applied Spectroscopy | Local transfer matrices from few matched samples (BB-TS method) | [V] |
| D-12 | Mitchell et al. (2019); Gebru et al. (2021); Sculley et al. (2015) | Model Cards; Datasheets for Datasets; Hidden Technical Debt | FAT* '19; CACM 64(12); NIPS 2015 | Governance lineage for the versioned registry | [V] |
| D-13 | Plessix (2006) | A review of the adjoint-state method… | Geophys. J. Int. 167(2):495 | FD gradient verification standard (D1 recipe) | [V] |
| S-01 | Wilson (1927); Barr et al. (2013) | Probable inference, the law of succession; Random effects structure — keep it maximal | JASA 22(158):209; JML 68(3):255 | Statistical anchors for DSS's Wilson-CI + mixed-effects design | [V] |

*No relevant literature found (explicit negatives):* sung-Cantonese **consonant** intelligibility; Cantonese locus equations; (band × posture) burst calibration surfaces; aligner-confidence→human calibration for evaluation triage; 2AFC trial-count power tables for synthesis tests; stage-attribution noise gates; PDS applied to acoustic calibration; differentiable-DSP papers with rigorous FD gradient verification; a public referent expanding "PolyU CLC" as an acronym; peer-reviewed validation of SOFA; Cantonese coverage in SingMOS/SingMOS-Pro.
