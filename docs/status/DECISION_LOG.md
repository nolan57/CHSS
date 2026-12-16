# DSS Decision Log (verbatim archive)

> Extracted 2026-12-06 from the single 45k-character line that used to live in
> `README.md`. This file is the full historical decision record, newest first.
> New entries go at the top of `## Entries` as their own short paragraphs with a
> date and links to the governing report / evidence JSON.
> README.md keeps only the current summary and a pointer to this file.

## Entries

## 2026-12-16 — **Adopted: the eight compound finals render as declared C1 dynamic geometry trajectories on the canonical sentence path** (R-10); golden re-blessed for the intended sound change

**Owner ear (verbatim).** 「所有C1发音最像最准！」 Recorded in `DSS_project/audition_compound_final_trajectory_out.json` → `owner_verdict`: **ACCEPT / `level: matched`**, blanket across all eight finals (`ei, ai, ui, aau, eoi, ou, au, iu`), 0.145 m / 300 Hz / 240 ms, shared per-final peak gain, HTML listening package `DSS_project/audition/compound_finals_trajectory_2026-12-16/listen.html` (56 wavs). This supersedes R-9's static-nucleus split by a **method change** (trajectory instead of refit), not by a threshold move.

**Pre-registered method (no parameter sweep).** DR `docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md` §4.1: transparent finals use the adopted female-L3 endpoint pairs `ei=e→i, ai=a→i, au=a→u, ou=o→u, iu=i→u, ui=u→i` (linear); `aau=a→u` holds 55 % then glides; `eoi=eoi_l3_static→0.5*i_L3+0.5*u_L3`, an explicitly declared front-rounded-close **proxy** accepted as heard, not an adopted carrier. Endpoints were declared in the manifest before render; no retuning after the verdict.

**What was adopted.** `render_sentence_runtime.py`: `C1_COMPOUND_FINALS`, `c1_final_geom`, `c1_final_endpoints`, `_vowel_frame_geom` and `_Timeline.add_stable_vowel`. Both the parametric and the template-driven sentence builders now interpolate the declared geometry over the stable vowel phase; incoming coarticulation / closure uses the onset anchor and nasal coda coarticulation uses the offset anchor, so the trajectory is continuous. Monophthongs `a/e/i/o/u` and every other final are unchanged. `a44_of`, `CANONICAL_LAT_RATE`, `kl_renderer.DEFAULT_PARAMS`, `TractWaveguide`, all pcf1/carrier files, the 19→44 geometry contract, `PHN_DIM=58`, Zbio and D-YUE-01/02/03 are untouched. The C++ engine remains at 0.175 m and is not part of this change.

**Golden re-bless — the intended sound change.** `golden/render_baseline.json`: `29ca16351a9506c0` → `df02d6d4485a6872` → **`1efb985abe9a6de8af6b85be7299c8ec81203c4ec301c116dfb018dea283b80a`**, two renders bit-identical at bless time. In the golden script (`m a`, `n ei`, `h ou`) `/ei/` and `/ou/` now render their declared C1 trajectories; the baseline carries a named `sound_change` field.

**Gates (all re-run for this entry).** `verify_smoke` 8/8 · `verify_contract` 7/7 · `verify_render_golden` PASS · `verify_yue_l3_female_carriers` 10/10 (G8 legacy 0.175 m / 0.16 m lattices still hash-frozen and unchanged) · `verify_c1_compound_finals` **11/11** (new gate: freezes the pre-registered anchor declaration, endpoints, `aau` hold, `eoi` proxy, both builders, named golden and untouched carrier — so the method cannot be silently retuned).

**Scope / registered gaps.** The evidence was isolated 240 ms tokens, not sentence context: the runtime generalizes the same declared anchors to sentence-path vowel portions. R-8 block-2 sentence intelligibility remains the separate open problem (this change does not claim to fix it). `eoi` remains a declared proxy hypothesis — rejection later is a negative result for that proxy, not license to silently retune. `oe`/`e` re-certification at 0.145 m is still open. Rollback = revert the adoption commit (runtime + golden return together; no frozen contract changed). Evidence: `DSS_project/analyze_compound_final_trajectory.py`, `audition_compound_final_trajectory_out.json`, `verify_render_golden_out.json`, `docs/status/EXPERIMENT_LOG.md` R-10.

## 2026-12-12 (f) — **Adopted: the female L3 vowel carriers are the canonical voice of the sentence path** (D-YUE-03); golden re-blessed for the intended change

**Owner ear (female audition, verbatim).** 「L3和retarget都比current更像，L3和retarget几乎一样，但/e/的发音，L3比retarget更像」. Recorded in `audition_vowel_prior_female_out.json` → `owner_verdict`: **ACCEPT / `level: matched`**, F0 300 Hz, 0.145 m, labelled A/B, no inverted SIGNAL gate. Regenerating that evidence reproduced the 30 heard wav files bit for bit, before and after the runtime change.

**Female ladder and 19-node representability** (`analyze_vowel_prior_retarget_female_out.json`, `analyze_l3_a19_representability_female_out.json`). L0 reaches all five female anchors (max 1.8 Hz). Under L3 `/i o u/` stay within 3.2 Hz; `/a/` sits **104.9 Hz** (8.8 %) and `/e/` **149.4 Hz** (11.8 %) off their anchors with `fit_stop: stalled_no_gain` — a constraint boundary under the L3 prior, where the male arm has only L4 `/a/` as a boundary; 6 of 25 rows do not converge. The bounded 19-node carriers reproduce those tracts (projected formants a 1079/1572/3310, e 747/2098/3338, i 278/3127/–, o 739/1100/3274, u 312/860/3061 Hz; worst per-segment projection ratio 1.41; 9 nodes at the fit floor).

**What is adopted.**
- `pcf1_yue_l3_female.json` (schema `pcf1-yue-l3-female/1.0`): `a e i o u`, each a 19-node `a19_cm2` and `a44_cm2 = clip(GeometryAdapter.B @ a19_cm2, 5e-6, 2e-3)` — the frozen D6/D7 contract and the verify_g1c Amendment-1 formula, no schema change. Built by `adopt_l3_female_carriers.py`, which refuses to write without an ACCEPT verdict on the female audition and records the sha16 of the ladder, representability and audition files, the registry anchors and the owner's verdict.
- **`/e/` is adopted as L3 as well.** This departs from the plan's "extend a/i/u/o, keep `e` certified": the certified D-YUE-02 `/e/` was solved at 0.175 m and was never heard at 0.145 m, and the owner's verdict names L3 as the better `/e/`. `pcf1_yue.json` (certified `oe`/`e`) is untouched; the sentence path never read it and still does not.
- `render_sentence_runtime.py`: `canonical_a44_of` (adopted carrier first, zh geo-lib profile for every other final, `_a44_cache` override kept for the auditions); `CANONICAL_TRACT_LEN = 0.145`; the sentence path builds its meta channels **and** synthesizes its bursts on that lattice (`CANONICAL_LAT_RATE`, 104,386 Hz). `build_sentence` / `render_sentence` / `render_sentence_calibrated` / `render_sentence_template_final` take `tract_len=None` (canonical), which is how a historical pass pins the length it was heard at (`audition_vowel_retarget.py` pins 0.175 m).

**Where it landed, and why not `DEFAULT_PARAMS["tract_len"]`.** The plan named the KL renderer default and a yue-first `a44_of`. A consumer scan showed both are shared with the research paths: about forty scripts render with `KLRenderer(params=dict(DEFAULT_PARAMS))` against references measured at 0.175 m, ten build meta channels on a hard-coded 0.175 m lattice (an `event_node_t` sized for another lattice raises), and `a44_of` feeds the CV and song paths, which would have rendered 0.145 m shapes on 0.175 / 0.16 m tracts (formants 17 % low). The adoption is therefore scoped to the canonical sentence path — golden, player, sentence demos — and `a44_of`, `LAT_RATE`, `kl_renderer.DEFAULT_PARAMS`, `TractWaveguide` and `kl_renderer.py` keep 0.175 m. **Verified, not argued:** the pre-adoption module (commit `3bca335`, checked out in a temporary worktree) and the live module give identical meta-channel hashes on five representative timelines (0.175 m parametric, the song path's 0.16 m variant, template mode), and `a44_of` still equals the frozen package for all 13 finals. Those hashes are frozen in the new gate (G8).

**What was heard against what ships.** The audition played the 44-segment L3 tracts; the contract stores 19 nodes. `audition_yue_l3_female_carrier.py` measures the distance at 300 Hz / 0.145 m: mean |Δ| **0.03 / 0.24 / 0.40 / 0.11 / 0.05 dB** for a/e/i/o/u (largest single band 0.8 dB) and formants within **10 Hz** — inside the band the owner just called "几乎一样" (L3 vs retarget, 0.5–3.5 dB). The same pass renders the golden sentence with the pre-adoption voice pinned and gets the old golden `29ca16351a9506c0` bit for bit, so the before/after pair in `audition/prior_female_2026-12-12/adopted/` is exactly the change the re-bless names.

**Golden re-bless — the intended sound change.** `golden/render_baseline.json`: `29ca16351a9506c0` (blessed 2026-12-06) → **`df02d6d4485a6872`**, two renders bit-identical at bless time. What changed in the sound: the canonical sentence path plays a female L3 `/a/` on a 0.145 m tract instead of the zh `/a/` on 0.175 m, and `ei` / `ou` in the script are now zh profiles at the shorter tract. The baseline carries a `canonical_voice` block (decision, length, carrier sha16) so the file names the voice it blesses.

**Gates (all re-run for this entry).** `verify_smoke` 8/8 · `verify_contract` 7/7 (now renders the sentence at the canonical length) · `verify_render_golden` PASS · `verify_yue_l3_female_carriers` (new) **10/10** · `verify_nasal_sentence` 8/8 · `verify_yue_p1` 12/12 · `verify_p1_0_primitive_gate` 26/26 · `verify_yue_certified_realization_set` — RESULT_PENDING · the player path renders one phrase end to end on the new voice.

**Registered gaps — true statements about the shipped voice, not closed here.**
1. **Eight finals at 0.145 m — ladder+audition done, NO blanket adoption (R-9, 2026-12-15, owner MIXED).** Evidence: `DSS_project/analyze_finals_l3_ladder_out.json` + `audition_finals_l3_female_out.json` (static nucleus, 300 Hz; 8/8 L0/L3 converge, 19-node projection within 1% of target). Verdict (verbatim): "L0和Prior相近，1、current更像；2、current更像；3、都不像，L0/Prior比current相对更像；4、current更像；5、L0/Prior更像；6、L0/Prior更像；7、L0/Prior更像；8、都不像" (1=ei,2=ai,3=ui,4=aau,5=eoi,6=ou,7=au,8=iu). Consequence: **no carrier/pcf1 change**. Per-final split (current wins ei/ai/aau; L0/Prior wins eoi/ou/au; none-like ui/iu) and the static-nucleus caveat mean this refit is not a safe blanket source for these compound finals. Open: per-final decision (keep current vs dynamic/trajectory treatment vs rework ui/iu); `oe`/`e` re-cert at female length still open.
2. **`/a/` and `/e/` are 105 / 149 Hz off their female anchors** under the L3 prior. The owner accepted the direction. If the ear later wants them closer, the lever is the prior (L3 physics is open, charter §3.2), not a silent threshold move.
3. **The renderer default is still 0.175 m.** Making 0.145 m the project default in `kl_renderer.DEFAULT_PARAMS`, `TractWaveguide` and the hard-coded lattice sites means pinning every historical experiment to the length its evidence was measured at and re-running each; registered as engineering work, not done in this change. The C++ engine carries the same assumption in six places (`cpp/waveguide_core.h` `kWgTractLen = 0.175`, `cpp/voice_engine.h` `sr_lat_ = 86491.43`, `eng_b3_main.cpp`, `eng_voice_main.cpp`, `eng_l3_bench.cpp`, `fdtd_webster.cpp`): DR §8i's "no C++ mirror" holds for `runtime_contract.h` only, so the C++ engine renders the 0.175 m research voice today and cannot play the canonical female voice.
4. **The R6/R7 female source layer renders at 0.16 m**, a different length from the identity tract (unchanged from (d)).
5. **Sentence-level listen (R-8, 2026-12-15, owner, MIXED):** block 1 (heard L3 vs adopted 19-node, per vowel) = **ACCEPT/matched** ("L3和adopted没有差别，元音发声清晰准确") — the 19-node projection is perceptually transparent. Block 2 (before vs after D-YUE-03, whole sentences) = **UNDECIDED/not matched** ("before和after没有差别，但句子难以辨别") — no regression from the voice change, but sentence intelligibility is not established (ceiling/clarity problem, not a before/after difference). Evidence: `DSS_project/audition_yue_l3_female_carrier_out.json` (verdict recorded), `docs/status/EXPERIMENT_LOG.md` R-8.

**Found while verifying — pre-existing, repaired.** (i) The write-open remediation of commit `7291e2c` left `(OUT).write_text(...)` on string paths: `verify_yue_p1.py` and `build_yue_certified_realization_set.py` computed every check and then crashed on the evidence write. Both are repaired (one line each). An AST scan finds the same pattern in **62 more scripts, 13 of them `verify_*` gates**; they are listed for a dedicated repair, not touched here. (ii) `verify_yue_certified_realization_set.py` G5 could not pass since the 2026-10-24 wave-1 append moved the PCF-1 freeze to `61a2cc3b…` while the pilot artifact's build-time record stays `28542a8b…`; the last committed PASS is dated 2026-10-23. Recalibrated, recorded in the gate: the live file must equal the current freeze, and the build-time record may be that freeze or the pre-append one. (iii) The same lineage reached G7: a full rebuild differs from the committed artifact in the two wall-clock fields and in **three recordings of the PCF-1 sha only** — every candidate, criterion, selection and the pair ratio are bit-identical — so those three fields are normalized for that exact old/new pair.

**Not changed by this entry.** `PHN_DIM = 58`, the 19→44 geometry contract, Zbio `7fbbc64d3ae38b54`, D-YUE-01, D-YUE-02 (`pcf1_yue.json`), `pcf1_canonical_phonemes.json`, `LEGACY_ZH_VOWELS`, `kl_renderer.py`, `tract/`, the C++ contract, determinism, the A12 code and every research gate's stored reference. Rollback = revert the adoption commit (carrier, runtime and golden return together; no frozen contract changed). Evidence: `DSS_project/pcf1_yue_l3_female.json`, `adopt_l3_female_carriers.py`, `verify_yue_l3_female_carriers_out.json`, `audition_vowel_prior_female_out.json`, `audition_yue_l3_female_carrier_out.json`, `golden/render_baseline.json`, `verify_render_golden_out.json`. DR `docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md` §8i.

## 2026-12-12 (e) — Owner rulings: **development charter approved**; standard samples named; "one step" = every physical model; **A12's numeric cap is no longer a hard lock**; self-oscillating glottis allowed; fifteen supersessions confirmed

**Rulings (owner, verbatim, 2026-12-12, answering questions 1–8 of the charter's §7):**

1. 「标准样本，粤语音素发音：D:\Docs\SS\DSS_project\data_pipeline\polyu_daily D:\Docs\SS\DSS_project\data_pipeline\polyu_initial D:\Docs\SS\DSS_project\data_pipeline\polyu_vowel；歌手人声：D:\Docs\DiffSinger\data」
2. 「一步到位的范围是指物理发声涉及所有可能模型」
3. 「A12不维持硬锁」
4. 「允许自激振荡的物理声门替代 LF-RD」
5. 「十五项旧规则的取代，逐项确认」
6. 「排除两个引擎各出一段声音再混接，把物理机制移植进 L3 层不算合并」
7. 「我的耳朵是唯一裁决者，机器仪器只做诊断和排序」
8. 「批准后让 AGENTS.md 指向这份文档」

**Confirmed by the owner, same day (verbatim):** 「「残差而非替代」和「神经不拥有身份」仍作为设计原则保留」；「音素身份的规范参数从粤语音素发音求解，歌手声部的参数从歌手人声求解，并且不得改动音素身份（但音素发音部分也可以作为逐例学习改动的构件）」；「LF-RD 保留为回退和对照」。

**What is adopted.** The development charter `docs/rulings/DSS_Development_Charter.md` (rev 1.0), and `AGENTS.md` now points to it. The charter consolidates the goal (整体好听, judged by the owner's ear — 2026-12-10, 2026-12-06), ten non-deviable principles, what stays (four-layer stack, Route-B, the 19→44 geometry contract, layer ownership, D-YUE-01, the remaining STOP locks), what the 2026-12-12 direction opens (charter §3.2), and the old rules it supersedes (charter §6).

**The direction (owner, 2026-12-12, in session; paraphrased, not verbatim).** Development method references CHIMERA; not constrained by overly rigorous audit process; the architecture stays and out-of-architecture components are not excluded; overall pleasantness on an extreme-physics basis, built in one step on currently known technology; no pursuit of generalization or real time; per-case learning; canonical parameters solved from standard Cantonese samples as the base; first-principles self-development; neural systems added as assistants until it sounds good.

**Operational reading (agent's).**

- **Standard samples, two sets.** Cantonese phoneme pronunciation: `data_pipeline/polyu_daily` (255 sentence clips + inventories), `polyu_initial` (20 initials, female/male), `polyu_vowel` (9 vowels, female/male, `l2_anchors.json`). Singer vocals: `D:\Docs\DiffSinger\data` — the material is `data\cantonese\` (CLS: 1657 aligned sung clips, 44.1 kHz, one singer, phone alignments and GAME notes, per that folder's README). Reading, confirmed by the owner: phoneme-identity parameters are solved from the first set, singer parameters from the second, under the identity constraint; the phoneme-pronunciation part may itself be revised by per-case learning (charter principle 5).
- **"One step"** = every model that physical sound production can involve, built at once — not a fixed list. Ablation-based attribution and "parameters before sequences" are unchanged.
- **A12.** The numeric cap α ∈ [0, 0.3] is no longer a hard lock or STOP gate. A12's intent (residual, not replacement; neural never owns identity) stays as a design principle, with the 2026-10-08 WHAT/HOW boundary as the neural permission line — reading confirmed by the owner. `ALPHA_MAX`, engine-contract C3 and its checks still run in code until the Phase-0 commit updates code, contract and checks together.
- **Source layer.** A self-oscillating physical glottis may replace LF-RD; LF-RD is kept as fallback and control (owner-confirmed). Black-box vocoder or diffusion sources remain excluded. RED-list item B5 of `Sample_Learner_Implementation_Ruling.md` gets a wording amendment at Phase 0.

**Superseded, confirmed item by item (charter §6, S1–S15; S16 follows from ruling 3).** S1 "no CHIMERA code, port or FDTD work" (2026-12-06 entry + Source Layer Unfreeze DR §5.4); S2 mandatory Research Audit; S3 "stop optimizing KL" / neural-primary renderer must carry vowel contrast; S4 L4 as primary perceptual completion that carries vowel identity; S5 "L3 cannot carry vowel identity" / renderer "exonerated"; S6 arm-by-arm SRC-B → SRC-C; S7 Entry-Spec ASR block, formal panel, EP-15; S8 "independent FDTD reference" naming; S9 RED B5 / L-BFGS wording; S10 D-A9 existential gate; S11 "normative pronunciation object" as the goal statement; S12 RTF hierarchy and statistical listening; S13 held-out generalization evaluation; S14 the E0–E5 roadmap; S15 B-a "falsified" wording; S16 A12 as a hard lock. The CHIMERA *swap* stays deferred; the *merge* stays excluded in the owner's sense (two engines each producing a stretch of sound, then mixing); porting physical mechanisms into L3 is not a merge.

**Not changed by this entry.** No engine code, no check, no renderer, no pcf1 edit, no render, no golden re-bless. `PHN_DIM = 58`, the 19→44 geometry contract, Zbio `7fbbc64d3ae38b54`, D-YUE-01, determinism, the golden render and repo hygiene stay frozen; the female-default sequencing of entry (d) is unchanged; SRC-B REJECT stands. Remaining Phase-0 work: `DSS_Engine_Contract.md` (C3, C5 wording) with the matching checks in one commit, the README summary line, the Sample Learner RED B5 wording, a version note on the three architecture diagrams, and the location of the experiment log.

## 2026-12-12 (d) — Owner ruling: **L3 is the official vowel-geometry scheme; the female voice becomes the project default**

**Ruling.** The owner made L3 (the prior-constrained fit of §8.3 / entry (c)) the **official scheme**, and set the **female group as the project's default voice**. This upgrades L3 from "candidate for a geometric proposal" to the adopted design direction, and changes the shipping target from the male 0.175 m voice to the female 0.145 m voice.

**Interpretation used for execution.** (i) "L3 official" means the prior-constrained L3 family and its selection rule (anatomical envelope + bounded glottal aperture + oral constriction site) are the sanctioned way to pick a tract member — not that the 41-dimensional free family is licensed. (ii) "Female default" means the canonical shipping voice is female: the female L3 vowel profiles at the female runtime length, with the male L3 profiles kept as a recorded male profile (non-default) in the same decision record. (iii) The existing female-variant **source** layer (R6/R7, rendered at a separate 0.16 m tract) is a different axis from the female **identity** geometry; it is not silently switched or retuned by this ruling, and its interaction with a 0.145 m canonical tract is an open implementation question (§8i).

**Sequencing (mandatory, not bureaucratic).** The canonical change ships only after the female identity fit exists and the owner has heard it: (1) female L1–L4 ladder at 0.145 m — running now; (2) female three-arm audition at 300 Hz (current / unconstrained / L3) with an owner verdict; (3) adoption commit: female L3 areas into the yue vowel carrier, canonical runtime length 0.145 m, golden re-bless for the intended sound change, and the affected gates (`verify_contract`, `verify_render_golden`, `verify_smoke`, plus the yue identity gates); (4) only then is "female default" true in the shipped path. Adopting the male L3 first and re-blessing twice was rejected as churn — the end state is female.

**Why the sequencing is part of the ruling.** The project's authority order requires evidence before a canonical claim, and a golden re-bless must name the intended sound change. The female L3 profiles do not exist yet; writing a canonical geometry from a male-only fit and then switching it would create two undocumented sound states. The decision is therefore recorded now, and executed as one coherent change once the female numbers and the ear are in. Nothing in pcf1, the engine, `kl_renderer.py`, the golden baseline or the C++ contract is changed by this entry.

**Carrier feasibility (checked 2026-12-12, before any write).** The canonical package does not store the 44 solver segments directly: `verify_g1c` requires `a44 = clip(GeometryAdapter.B @ a19, 5e-6, 2e-3)`. `analyze_l3_a19_representability.py` fits the best bounded 19-node vector to each L3 tract and measures the projected formants: **all five male vowels stay inside 1 % of target** (max **6.2 Hz**, /i/ F2; worst per-segment projection ratio **1.225×** on /i/, 1.08× on /a/; 5 nodes at the [3e-5, 2e-3] m² clip). So the L3 member can be carried by the frozen 19→44 contract and the Amendment-1 check without a schema change; the female arm is re-checked the same way once its ladder lands. (Numbers re-generated after the 6-iteration correction below; the earlier 16.8 Hz figure was from the under-converged L3.) This removes the main implementation risk from the adoption step but changes nothing today.

**Scope / limits unchanged.** `PHN_DIM=58`, the 19→44 geometry contract, A12 `α≤0.3`, Zbio `7fbbc64d3ae38b54`, and D-YUE-01 (Cantonese-primary) stay frozen. The anchors remain `n=2` per sex (audit R-D). The female `/i/` F3 anchor is missing in the registry (`NaN`), so the female fit is F1/F2 for /i/; that is recorded, not imputed. SRC-B REJECT / `LF_TEMPORAL_STRUCTURE_DEFICIT` stand; SRC-C and S2.1 are not started.

**Evidence this entry anticipates:** `DSS_project/analyze_l3_a19_representability_out.json` (already produced for the male arm: L3 is writable into the frozen 19-node carrier), `analyze_vowel_prior_retarget_female_out.json` (female ladder), a female audition JSON with the owner verdict, and the adoption evidence + re-blessed `golden/render_baseline.json`. DR §8i records the plan and the open 0.16 m source-layer question.

## 2026-12-12 (c) — A physiological tract reaches all five anchors: **L3 inside 1 %**, and the ear hears **no difference from L0**

**Question this closes.** Entry (b) endorsed the *direction* of the PolyU targets and left one precise question: **can an anatomically plausible tract reach these anchors, and at what residual?** A small residual would give an ear-endorsed plausible candidate; a large one would fall on the audit's own falsification condition (audit §6 — reachable set governed by non-plane-wave content), an architecture-level finding rather than tuning.

**What ran.** `DSS_project/analyze_vowel_prior_retarget.py` → `analyze_vowel_prior_retarget_out.json`. Same instrument, targets and 0.175 m as the step-3 retarget (entry 2026-12-11), with the 44 free segments progressively constrained: **L1** anatomical envelope (pharynx index 5–22 ∈ [0.6, 5.5] cm², whole tract ≤ 8 cm²); **L2** + bounded glottal aperture ([0.5×, 2×] certified — the glottis moves with phonation/register, so freezing it is not physiological); **L3** + a requirement that the narrowest supra-glottal point sit in the vowel's place band (e,i → alveolar 31–36; o,u → velar 16–22 or labial 39–43; /a/ exempt as a low vowel); **L4** + fully frozen glottis (strict control, not a candidate). Each level starts from both the certified shape and the previous level's fit, keeps the better.

**Result (converged budget; corrected 2026-12-12, see below).** Max |ΔF1,F2,F3| by level: L0 **2.2** / L1 **2.6** / L2 **2.6** / **L3 2.5** / L4 **90.1** Hz. At L3 **all five male anchors are within 1 %** and in fact within **0.13 %** — largest /o/ F3 2.5 Hz, then /a/ 2.4, /i/ 2.0, /e/ 0.9, /u/ 0.3. So the 1.6 Hz L0 fit is not required: a physiologically defensible tract reaches the same ear-endorsed targets at a residual far below the anchors' own `n=2` spread.

**Correction (same day, before any adoption).** The first run of this ladder used a fixed **6-iteration** budget, and that budget is not converged: the step is capped at `MAX_STEP = 0.30` in log-area, so a hard row crawls (the female `/u/` L0 fit needs ~50 iterations to reach its own optimum; at 6 it sat **159 Hz** off). The numbers this entry first recorded — L1 75.2 / L2 16.4 / L3 16.4 / L4 100.8 Hz, including "/o/ +85.9" — were therefore **arithmetic, not anatomy**, and are retracted. The script now stops on a test, not on a step count: `converged` (relative residual < 1e-3), `stalled_no_gain` (< 2 % relative improvement over 12 iterations ⇒ a constraint boundary) or `budget` (80-iteration cap, reported, never silently accepted); it returns the **best** iterate and stamps every row with `fit_stop`. Under it **24 of 25 rows converge** and the only boundary row is L4 /a/. The finding survives in a stronger form: the anatomical envelope itself costs nothing measurable.

**The price, stated plainly.** (i) The low vowel /a/ still uses the **bounded glottal aperture** — freezing it (L4) costs **+90.1 Hz** and saturates the 8 cm² oral ceiling (15 of 44 segments) with `stalled_no_gain`, so /a/'s F1 is still partly carried by a laryngeal parameter and that row is the one genuine boundary in the ladder. The earlier claim that **/o/** shared this dependence is **retracted**: with the converged budget /o/ freezes to within 2.3 Hz, so `+85.9 Hz` was arithmetic. (ii) At L3, /a/ and /o/ touch the 8 cm² ceiling only lightly and the largest residual is /o/ F3 **2.5 Hz**; the 1 % bar is cleared by an order of magnitude (worst relative residual /i/ **0.127 %**, then /a/ 0.11 %, /o/ 0.094 %, /u/ 0.051 %, /e/ 0.033 %). (iii) The L3 max/min ratio is 13–19 against 3.4–6.9 certified, but it is now *narrow oral constriction against a wide pharynx* — real vowel proportions (/i/ pharynx 5.5 → alveolar 0.30; /u/ pharynx 5.97 → lip 0.32; /o/ 0.60 pharyngo-velar trough + rounded lip 0.74) — **not** L0's collapsed pharynx or monotone tube. Orientation was verified rather than assumed: `tract/ref_fd_solver.py` documents `index 0 = glottis end`, so the step-3 position labels were correct, and the real L0 /a/ defect was a pharynx collapsed to ~0.5 cm², not "glottal constriction" as such.

**Owner ear (2026-12-12, second audition).** `DSS_project/audition_vowel_prior.py` → `audition_vowel_prior_out.json` + `audition/prior_2026-12-12/` (30 wav + `listen.html`, git-ignored). Three labelled arms at **F0 300 Hz** — `current`, `retarget` (L0, already accepted in (b)), `prior` (L3) — same production runtime, `build_sentence`, envelope and shared gain; only the process-local `_a44_cache` differs. Diagnostic: prior vs retarget differ by **0.66–2.85 dB** mean (largest /o/), prior vs current by **6.1–18.3 dB**. **Verdict, embedded in the JSON: ACCEPT / `level: matched` — "L3 and retarget sound almost the same; both sound more like a Cantonese vowel than current"; no inverted SIGNAL gate.** So physiological plausibility costs nothing the ear can hear: L3 carries the ear-endorsed target direction at a defensible tract. **Refinement note (same day).** The package was built from the 6-iteration L3 of the first ladder run; after the convergence correction below, the committed L3 is a different *iterate of the same family* but only **14.0 Hz** away at the worst point (/a/ F3) and **≤ 2 Hz** on the other four vowels, i.e. well below the anchors' own `n=2` spread. The JSON keeps the shapes and residuals that were actually heard; the verdict is not re-opened, and the adoption audition is the female one.

**Scope.** L3 is a **candidate for a geometric proposal, not an adopted geometry**. Nothing is written to pcf1; the shipped sound is unchanged. Making L3 (or any member) canonical and changing what ships is a separate decision requiring its own DR, a golden re-bless and the relevant gates. The anchor precision is unchanged (`n = 2` per sex, audit R-D), the female arm still needs its own 0.145 m run, and the audit's §6 falsification branch is **not** taken — the residual is small.

**Not changed:** no engine code, `kl_renderer.py` untouched, no gate, no render, no golden re-bless, no pcf1 edit, no profile adopted; `PHN_DIM=58`, 19→44 geometry, A12, Zbio, D-YUE-01 untouched; SRC-B REJECT / `LF_TEMPORAL_STRUCTURE_DEFICIT` stand; SRC-C and S2.1 not started; instrument stays diagnostic-only. Evidence: `DSS_project/analyze_vowel_prior_retarget.py`, `analyze_vowel_prior_retarget_out.json`, `audition_vowel_prior.py`, `audition_vowel_prior_out.json` (+ `audition/prior_2026-12-12/`, git-ignored); audit `docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md` §8.3; DR `docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md` §8h.

## 2026-12-12 (b) — Owner ear on the A/B: **retarget sounds more like Cantonese than current**; 300 Hz clearer than 150 Hz

**Verdict as recorded.** Decision **ACCEPT**, `level: matched`, question = "does the retargeted tract sound more like the Cantonese vowel than the certified one?", answer = "retarget sounds more like a Cantonese vowel than current"; register note: **F0 300 Hz is clearer and more vowel-like than F0 150 Hz**. Blinding: none (labelled A/B, direction question only). No inverted SIGNAL gate. The verdict is embedded in the evidence file (`audition_vowel_retarget_out.json` → `owner_verdict`), so it travels with the audio design rather than living in the log alone.

**Scope of the ACCEPT.** It endorses the **direction of the target** at the steady-state vowel layer: the PolyU male anchors are a perceptually valid goal, even though `n = 2` per sex (audit R-D). It does **not** endorse the area functions that implement them — those remain one member of a **41-dimensional solution family** with max/min area ratio 17–25, and nothing was adopted. This is the useful part: two independent instruments now agree on direction. The machine said the F2 span is 283 Hz against 1798 Hz; the ear says moving from 283 toward 1798 makes the vowel more Cantonese. The target is not an artefact of the `n = 2` anchor.

**The 300 Hz finding is not cosmetic.** The engine's canonical singing register is ~340 Hz (`build_sentence` default `base_f0=340`), so the register the owner found **clearer is the one that actually ships**, and the 150 Hz arm is the less relevant one. It also means the earlier vowel work was being judged at a register below the canonical one. Future vowel auditions default to 300 Hz (and the canonical 340), with 150 Hz kept only as a low-register probe. *Why* the low register is muddy is not established and is not claimed here; one candidate is that at F0 150 Hz the first formant of the low-F1 vowels sits inside a steep source spectrum with only one to two harmonics per formant, but that is a hypothesis, not a result.

**What the verdict does not fix.** The ear confirms the target and is silent on the anatomy — it cannot distinguish the 41 null-space members, because they are acoustically near-identical by construction (a 15 % move along the null space changes F1–F3 by ≤ 0.03 %). So the open problem is unchanged and now precisely stated: **can an anatomically plausible tract reach these anchors, and at what residual?** That is the articulatory-prior arm the owner declined earlier — declined correctly, because at that point there was no evidence the target direction was right. There is now.

**Why this matters beyond the vowel.** If a prior-constrained fit still reaches the anchors within a small residual, we get an ear-endorsed *plausible* candidate worth a geometric proposal. If it cannot — if plausibility and these formants are incompatible in the 44-segment plane-wave family — that lands directly on the audit's own falsification condition (audit §6): the reachable set would be governed by non-plane-wave content (side branches, nasal coupling, higher modes), and the finding would move from "the target was wrong" to "the lattice family is insufficient". That is an architecture-level question with evidence attached, not a tuning question, and it would need its own decision record.

**Not changed:** no engine code, `kl_renderer.py` untouched, no gate, no render, no golden re-bless, no pcf1 edit, no profile adopted; `PHN_DIM=58`, 19→44, A12, Zbio, D-YUE-01 untouched; SRC-B REJECT / `LF_TEMPORAL_STRUCTURE_DEFICIT` stand; SRC-C and S2.1 not started; instrument stays diagnostic-only; female arm still needs its own 0.145 m run. Evidence: `DSS_project/audition_vowel_retarget.py`, `audition_vowel_retarget_out.json` (+ `audition/retarget_2026-12-12/`, git-ignored); audit §8.2; DR §8g.

## 2026-12-12 — Owner chose **audition**; A/B package built for the five retargeted areas (verdict pending the ear)

**Decision.** Faced with the step-3 result — all five male anchors hit to ≤1.6 Hz, but the area function not identified (rank 3 / 41 free dims, pairwise `du_l2` up to 2.35) — the owner chose to **listen** rather than add an articulatory prior or park the branch. That matches the standing authority order: the family cannot be closed by formant arithmetic, so the cheapest informative datum is the ear.

**What was built.** `DSS_project/audition_vowel_retarget.py` → `audition_vowel_retarget_out.json` + `audition/retarget_2026-12-12/` (30 wav + `listen.html`; audio dir is git-ignored like the other listening dumps). Same production runtime, same `build_sentence`, same F0 and envelope; the **only** difference is the 44-segment area function that the runtime looks up for the final. `_a44_cache[v]` is overridden inside the process and dies with it — `pcf1`, the engine, `kl_renderer.py` and the golden render are untouched.

| element | choice | why |
|:--|:--|:--|
| token | bare syllable, onset none, tone 1 → 40 stable frames (200 ms) | the token *is* the steady-state vowel; no onset/coda/transition confound |
| registers | F0 150 Hz and 300 Hz | 150 Hz resolves F1 for all five targets; 300 Hz is the register the owner hears elsewhere |
| repeats | 3 tokens, 90 ms gaps; plus `*_ABAB.wav` (current, retarget, current, retarget) | enough duration to judge; immediate alternation for A/B |
| gain | shared peak gain per vowel/register across both arms | the A/B must not be a loudness test |

**Instrument check (diagnostic, not acceptance).** The arms are clearly distinguishable — mean |Δ| 5.9–17.9 dB over 400–4200 Hz bands — and, more importantly, the *direction* is right: the rendered band change correlates with the band change predicted by the FDTD transfer functions of the two geometries at **r = 0.748–0.977** across all 10 stimuli. So the audio really carries the new tract rather than re-tinting the old one. Absolute band-shape-vs-transfer correlation is **not** used (source harmonics and tilt dominate band energy at these F0s; it is near zero for both arms and carries no information) — only the difference between arms is meaningful.

**Status.** Listening aid only: the arms are labelled, not blinded, and the question is *direction* (closer to Cantonese?) not a preference threshold. Verdict is the owner's: ACCEPT / REJECT / UNDECIDED with `level: matched | not matched`. **No canonical change**: no pcf1 edit, no engine/render change, no golden re-bless, nothing adopted. The problems already documented for these shapes stand — max/min area ratio 17–25, /a/ constricted at the glottal end, /i/ an 8.6 cm² pharynx feeding a 0.38 cm² front tube — so an ACCEPT would licence a *proposal*, not a geometry adoption, and a REJECT closes the smoothest member of this family, not the family itself. The female arm still needs its own 0.145 m run.

**Not changed:** `PHN_DIM=58`, 19→44 geometry, A12, Zbio, D-YUE-01; SRC-B REJECT / `LF_TEMPORAL_STRUCTURE_DEFICIT` stand; SRC-C and S2.1 not started; the instrument stays diagnostic-only. Evidence: `DSS_project/audition_vowel_retarget.py`, `DSS_project/audition_vowel_retarget_out.json`; audit `docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md` §8.2; DR `docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md` §8g.

## 2026-12-11 — Audit step 3 executed: the five male PolyU vowels are hit to **1.6 Hz** at the runtime 0.175 m — and the formants do **not** identify the tract

**What ran.** `DSS_project/analyze_vowel_retarget.py` (evidence `analyze_vowel_retarget_out.json`): acoustic-sensitivity retarget of the five certified `a44_of()` areas onto the **male** D-YUE-01 anchors, with `dF/dlnA` by central differences on `tract.ref_fd_solver.reference_tract_transfer`, Gauss–Newton in log-area space, curvature penalty `‖D2·u‖²`, 44 free segments, tract length fixed at the runtime 0.175 m, final verification on 2001 frequency points. λ is swept from smoothest to least smooth; all five vowels already pass at the smoothest setting λ=0.1, so the fit is not achieved by large unfettered steps. Two complete runs reproduce every fitted number to the printed precision (only the `date` field differs).

**Result (male, 0.175 m).** Target / certified / retargeted, F1–F2–F3 in Hz:

| vowel | target | certified | retargeted | max abs Δ |
|:--|:--|:--|:--|--:|
| a | 890 / 1328 / 2599 | 637 / 1494 / 2646 | 890 / 1328 / 2599 | 0.1 |
| e | 440 / 1807 / 2665 | 552 / 1483 / 2769 | 440 / 1807 / 2665 | 0.1 |
| i | 243 / 2219 / 3119 | 493 / 1593 / 2738 | 243 / 2219 / 3119 | 0.1 |
| o | 457 / 773 / 2683 | 583 / 1334 / 2710 | 457 / 774 / 2683 | 0.4 |
| u | 315 / 884 / 2580 | 459 / 1310 / 2768 | 315 / 884 / 2581 | 1.6 |

Max relative error **0.064 %**; the achieved F2 span is 1445.7 Hz against the male target span 1445.8 Hz (bookkeeping, not independent validation).

**Two reachability caveats are now retired — as family limits.** F3 is also matched (max |ΔF3| 1.6 Hz), so the F3 residuals of the reachability arms were a limit of their 10-parameter family, not of the lattice. And with 44 free segments every male anchor — including /a/ — is reached at the **runtime** 0.175 m, so tract length is **not a formant-reachability constraint**; the earlier "male /a/ needs 0.150 m" was the family's limit. That is *not* a licence to keep 0.175 m for anatomical reasons: the /a/ solution at 0.175 m buys F1 with a **0.47 cm² glottal-end constriction**, which is a different (and less physiological) way to get the same formants than an actual 0.150 m tract. Length is now an articulation/perception and engine question, not a formant one.

**The formants are cheap; the anatomy is the constraint.** The retargeted shapes sit inside the runtime area bounds (no segment at floor or ceiling) but their max/min area ratio is **17–25** against 3.3–6.9 for the certified shapes: /a/ constricts at the glottal end (0.47 cm² @ 0.6 cm) and opens to 7.9 cm² in the mouth; /i/ is a large pharynx (8.6 cm² @ 6.6 cm) feeding a long narrow front tube with its minimum at 12.9 cm; /u/ is monotone from 9.7 cm² to a 0.39 cm² lip constriction. Only /e/ is mild (2.59 `du_l2`). These are acoustically valid and articulatorily borderline — exactly the audit R-B warning, now measured.

**R-B is now a fact, not a caveat.** Three formant equations against 44 areas leave rank 3 and a **41-dimensional null space**; a 15 % area perturbation along that space moves the formants by ≤ 0.03 %. Re-solving /i/ from three structurally different starts (certified, ±22 % smooth bump, flat geometric-mean tube) returns the **same 243 / 2219 / 3119** from all three, with pairwise log-area separation up to **2.35** (≈ 10× RMS area) and the minimum area moving between 0.38 and 0.51 cm². Therefore **F1–F3 do not identify the area function**, and a formant match cannot certify a geometry. Audit step 3's deliverable is a *solution family*; picking a member needs an external articulatory prior plus the owner's ear (step 4), not a formant-error minimum.

**Consequences.**
1. The retarget is **executed as evidence**, but **no profile is adopted**: no pcf1 edit, no engine/render change, no golden re-bless, no listening claim. `analyze_vowel_retarget_out.json` is a proposal/family record.
2. The owner-facing decision is now **which prior selects a family member** (and whether any member is worth a geometric proposal), not "can we reach the anchors" — that question is closed for the male set at 1.6 Hz.
3. Length policy is decoupled from formant reachability; if a length change is ever made it is an engine change with its own decision, and it must be argued on articulation/perception, not on F1/F2 error.
4. The female arm has not been run: it needs its own 0.145 m pass (and its own anchors) before any female-voice statement.

**Not changed:** no engine code, `kl_renderer.py` untouched, no gate, no render, no golden re-bless, no pcf1 edit; `PHN_DIM=58`, 19→44 geometry, A12, Zbio and D-YUE-01 untouched; SRC-B REJECT and `LF_TEMPORAL_STRUCTURE_DEFICIT` stand; SRC-C/S2.0 still not started; the instrument stays diagnostic-only. Evidence: `DSS_project/analyze_vowel_retarget.py`, `DSS_project/analyze_vowel_retarget_out.json`; audit `docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md` §8.1.

## 2026-12-11 — The Cantonese F1/F2 space is **inside** the certified lattice; the 283 Hz F2 span is a property of the zh area functions, not a capacity limit

**Question inherited from 2026-12-10.** The vowel diagnosis left one open item: a textbook /i/ tube in the same solver landed ~700 Hz low on F2, so a **structural** cause (tract-length / constriction model) had to be excluded before a target re-derivation could be credited. Two measurement defects had to be fixed to ask that question at all:

| defect | fix in this round |
|:--|:--|
| targets were `yue_identity.vowel_anchor` = `prototype.median`, whose `n` is **2** — one male + one female recording. /i/ F2: male 2219, female 3121, median **2670**. No single tract has F2 2670 Hz at F1 259 Hz. | per-sex anchors, each paired with its own tract length (male 0.175 m, female 0.145 m) |
| the earlier free-44 ES never left its starting point on /a/ and /e/, so those arms measured the optimiser, not the lattice | 10-parameter smooth family (3 cm² neutral tube × global scale × 8 Gaussian constrictions on a shared width), Powell, 3 starts, 201-point search grid; every finalist re-measured on 2001 points |

**Instrument.** `tract.ref_fd_solver.reference_tract_transfer`, the same solver the renderer is validated against; the 201-point search grid agrees with the 2001-point reading on all five certified areas to **≤ 0.4 Hz**. The control arm fits the frozen **zh** targets from a far start (`front` + `back` heuristics, not the answer) and lands within **≤ 18 Hz on F1/F2** (F3 ≤ 56 Hz) for 5/5 vowels — so a miss elsewhere is not the optimiser.

**Result.** Signed errors to the per-sex PolyU anchors, best of three starts, verified at 2001 points:

| arm | length | F1/F2 within 60 Hz | worst F1 | worst F2 |
|:--|--:|:--|--:|--:|
| control (frozen zh) | 0.175 m | **5/5** | −7 (/o/) | −18 (/i/) |
| pooled medians (what the docs compared) | 0.175 m | 3/5 | **−285** (/a/) | **−282** (/i/) |
| male anchors | 0.175 m | 4/5 | −65 (/a/) | +19 (/u/) |
| male anchors, /a/ at **0.150 m** | 0.150 m | **5/5** | −1 | 0 |
| female anchors | 0.145 m | **5/5** | −50 (/a/) | +19 (/a/) |

The remaining male /a/ miss is a **length** effect, not a shape limit: the same fitted profile probed at 0.150–0.175 m only moves F1 by 19 Hz, but re-optimising at 0.150 m gives **889.1 / 1328.1 / 2598.2 Hz** against **890 / 1328 / 2599** — 1 Hz on all three formants. So every one of the five anchored vowels is reachable at a length inside the adult range; `summary.reachable_f1f2_all = true`.

**F2 is not the ceiling.** Fixing F1 to within 50 Hz of target and maximising F2 reaches **1990–3581 Hz** across the five categories, against a largest target of 2670 Hz. Two runs sharing the same penalty-free F1 window report 1990 vs 3581 Hz, which shows the spread is optimiser basin variance, not physics — these are lower bounds, and any target below the largest value is inside the family's image.

**Length alone does not close it** (`analyze_vowel_length_scaling_out.json`): holding the certified shape fixed, F2 tracks 1/L exactly (0.175 → 0.125 m: observed ratio **1.400**, pure 1/L **1.400**), but the lengths that would put F2 on the anchors are 0.126 m for male /i/ (which would push F1 to 687 Hz against a 243 Hz target) and 0.26–0.30 m for /u/, /o/ — i.e. outside any adult tract. **Shape is the missing degree of freedom, and shape is reachable.**

**What this does NOT license.** The winning profiles are physiologically extreme — the male /i/ fit runs 3.4 → 0.089 → 9.2 cm² monotonically down the tract — which is exactly the non-uniqueness of Aktosun (audit R-B). This is a **reachability** result, not a retarget: do not ship these areas, and do not treat "hit 2670 Hz" as an acceptance number (audit R-D, `n = 2` anchors). The deliverable remains the audit's step 3: sensitivity-function retarget (Story 2004/2006, Kaburagi 2013, Panchapagesan & Alwan 2011) regularised towards the **certified** areas, with the unconstrained degrees of freedom reported. F3 is the residual in every arm (male /i/ −243, female /e/ −233, pooled /o/ −831) except male /a/ at 0.150 m (0 Hz), so nothing here establishes an F3 limit either — that is the next one-factor test, not a conclusion.

**Consequences.**
1. The audit's step-2 branch — "the 44-segment plane-wave lattice cannot express Cantonese point vowels" — is **not taken**. No geometry-family change, no architecture change, no frozen-contract change is implied by this round.
2. The gap is a **calibration/retarget** problem, now bounded from both sides: the zh shapes are the cause of the 283 Hz span, and the same lattice expresses a 1446 Hz (male) / 2261 Hz (female) F2 span.
3. Tract length becomes an explicit delivery parameter (0.145–0.175 m, 0.150 m for male /a/). Changing the runtime length is an **engine** change and needs its own decision — it is not part of a target retune.
4. Third independent record of the same gap: the 2025 P1.0 gate evidence already stored it as `vowel_anchor_check` — `AcousticState` vs M+F anchor e2 max **1112 Hz** (/i/) in `DSS_project/verify_p1_0_primitive_out.json`. It was never read as a finding.

**Not changed:** no engine code, `kl_renderer.py` untouched, no gate, no render, no golden re-bless; `PHN_DIM=58`, 19→44 geometry, A12, Zbio and D-YUE-01 all untouched; SRC-B REJECT and the `LF_TEMPORAL_STRUCTURE_DEFICIT` falsification stand; the instrument stays diagnostic-only (not a gate, not a substitute for the ear). Evidence: `DSS_project/analyze_vowel_f2_reachability_out.json`, `DSS_project/analyze_vowel_length_scaling_out.json`; mandatory pre-read: `docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md`.

## 2026-12-10 — The `CER 1.000` is explained one layer below the renderer: the certified area functions carry the **zh** vowel space (283 Hz of F2), not the Cantonese one (1798 Hz)

**What was tested.** `DSS_project/measure_vowel_identity.py` measures formants at three levels with separately validated instruments, read-only, no engine change:

| Level | Instrument | Validation |
|:--|:--|:--|
| geometry | FDTD reference transfer on the exact 44-seg array the runtime feeds the waveguide (`a44_of`) | exact on the uniform-tube closed form: 491.4 / 1474.3 / 2457.1 Hz → 491 / 1474 / 2457 |
| real singing | LPC 16 kHz / order 18 / 25 ms | synthetic pulse-train vowels at F0=220: mean \|ΔF1\| 34 Hz, \|ΔF2\| 55 Hz |
| render | 200-Hz band energy only | LPC is **not** applied to the render — at F0=220 the harmonic spacing (220 Hz) exceeds the F1–F2 separation, so the estimate tracks F0 (704 Hz at 220 Hz → 501 Hz at 120 Hz). An earlier 0/10 LPC identity number on the render was this artefact and is withdrawn. |

**Result 1 — the inversion is faithful.** `a44_of()` reproduces the frozen geo-lib **zh** anchors `yue_identity.LEGACY_ZH_VOWELS` to **8 Hz max absolute error** (a 637/1494 vs 645/1494; i 493/1593 vs 490/1593; u 459/1310 vs 462/1305; e 552/1483 vs 548/1481; o 583/1333 vs 580/1329). So the target→area→tract channel is not broken.

**Result 2 — the targets are the wrong language's vowel space.** Against the D-YUE-01 normative **PolyU** medians (`yue_identity.vowel_anchor`):

| vowel | tract F1/F2 | PolyU F1/F2 | ΔF1 | ΔF2 | pulled inward |
|:--|:--|:--|--:|--:|:--:|
| a | 637 / 1494 | 1037 / 1469 | −400 | +25 | no |
| e | 552 / 1483 | 642 / 1874 | −90 | **−391** | yes |
| i | 493 / 1593 | 259 / 2670 | +234 | **−1077** | yes |
| o | 583 / 1333 | 598 / 936 | −15 | **+397** | yes |
| u | 459 / 1310 | 313 / 872 | +146 | **+438** | yes |

**F2 span across the five anchored vowels: tract 283 Hz vs PolyU 1798 Hz — a 6.4× compression** (mean |ΔF2| 466 Hz). This is the registered limitation in `pcf1_yue.json` (`a/i/u/o keep the B-b-04 archetype blends … pending future pilot rounds`), now with a measured cost. `oe` and `yu` have anchors but **no runtime inventory at all**.

**Result 3 — the renderer is not the defect at this level.** All **13/13** rendered finals place their dominant 300–2600 Hz band within 300 Hz of their own geometry's F1, i.e. the rendered audio faithfully reproduces the (compressed) geometry. Against one real Cantonese singer (`yueding`), Lobanov-normalised F1/F2 nearest-neighbour identity is **3/11** (chance 0.091), F2 Spearman 0.57, F1 0.67.

**Consequence for the `1.000` CER.** With 283 Hz of F2 separation the five anchored vowels are one acoustic class; an ASR reader cannot recover text from them regardless of timing, onsets or codas. The content battery's collapse to a single filler is therefore **upstream of the renderer**, at the vowel-identity targets — which also explains why the pre-render battery (nuclei only, 450 ms steady) failed the same way.

**Open question (recorded, not answered).** A textbook /i/ tube in the same solver (17.5 cm, 3 cm², 0.3 cm² constriction at 13 cm) yields 285 / 1535 / 2477 vs the PolyU 259 / 2670 — F2 still ~700 Hz low. One configuration is not a ceiling proof, but the gap is large enough that a **structural** cause (tract-length/constriction model, not just targets) must be ruled out before any target re-derivation is claimed to close it.

**Not changed:** no engine code, no gate, no render; the instrument stays diagnostic-only; SRC-B REJECT and the `LF_TEMPORAL_STRUCTURE_DEFICIT` falsification stand. Evidence: `DSS_project/measure_vowel_identity_out.json`.

## 2026-12-10 — Owner goal ruling: **overall pleasantness is the goal, an extreme physical basis is the path**

**Decision (owner, verbatim):** 「物理优先和整体好听不是矛盾，极致的物理基础上可以建立起整体好听，整体好听依然是目标，但保持项目架构，并不完全排斥架构外的构件。」

**Operational reading:**

| | Content |
|:--|:--|
| Goal (what "done" means) | **整体好听** — judged by the owner's ear alone (PERCEPTUAL AUTHORITY, 2026-12-06). No measurement instrument, MOS bar or ASR number is an acceptance gate. |
| Path (how it is built) | Push the **physical chain** to its practical limit. Physics is the trunk, not an option. Content/identity/prosody are physical problems first. |
| Hard constraint | The project architecture stays: Route-B (phoneme → tract geometry → L3 physical vowels), 19-node → 44-seg geometry, `PHN_DIM = 58`, A12 α ∈ [0, 0.3], Zbio `7fbbc64d3ae38b54`, D-YUE-01, canonical golden render. |
| Exception channel | Out-of-architecture components (learned / concatenative / external models) are **not pre-excluded**. Each one still needs its own case: stated gap, motivation, rollback path, and a principal ruling. Nothing is slipped in silently. |

**This closes the earlier framing question.** The 2026-12-10 `MEAS-2026-12` entry deferred 「口径诊断后再定」 between (i) physical-first and (ii) overall-pleasantness. That was a false dichotomy: (ii) is the goal, (i) is how it is reached. Measurement numbers now serve *ranking and triage of work*, not the choice of a goal.

**Not changed:** every STOP gate (geometry, `PHN_DIM`, A12, Zbio, determinism, golden render); SRC-B REJECT and the `LF_TEMPORAL_STRUCTURE_DEFICIT` falsification; SRC-C / S2.0 "eligible, not started"; the content instrument stays diagnostic-only.

## 2026-12-10 — `MEAS-2026-12` Step 1 + Step 2: the content instrument is **VALID** (real CER 5.3%), and the S1.10 `0/7` is a **battery-domain artifact**

**Result (executable, evidence committed):**

| Artifact | Number |
|:--|:--|
| `measure_gword_calibration_out.json` | real Cantonese singing, 42 lines / 283 chars / 132.9 s: **CER 0.053** (micro); shuffled-same-line control **0.774**; other-line control 1.385; determinism **42/42**; white-noise control CER 1.0 (no hallucinated lyrics) |
| `verify_gword_gsyllable_out.json` | **V1 PASS** (14.6× relative, 0.721 absolute; thresholds 3× / 0.15), **V2 PASS** (0.053 ≤ 0.20), **V3 PASS** (1.0 ≥ 0.95), **V4 DEGRADED** (no independent Cantonese boundary reference: MFA ships no Cantonese acoustic model — `mfa model download acoustic cantonese` fails on 3.3.9; the only local Cantonese aligner is the SOFA checkpoint, and the existing yueding TextGrid is SOFA-derived so it cannot be its own reference) → **VERDICT: VALID**, content/event tier only, no boundary MAE |
| `measure_gword_sequence_diag_out.json` | re-scoring the S1.13 A/B audio: 7/7 phase-B sequences, both arms, collapse to 1 char, CER 1.0, len_ratio 0.333 |

**Consequence 1 — the instrument exists and has headroom.** Real singing scores 0.053; the distance to random (1.0) is 0.947. Any DSS content failure is now visible rather than saturating the scale. Authority unchanged: this is a **diagnostic** instrument; it does not gate acceptance and does not override the owner's ear (2026-10-30 ASR retirement, PERCEPTUAL AUTHORITY).

**Consequence 2 — `G-SRC-10`'s `0/7` cannot indict the renderer.** The Phase-B battery is `src_b_heldout_out.json` → `phase_b_sequence`: three **final-vowel nuclei only** (e.g. `ui / aau / iu`), 450 ms each, 60 ms transitions, **constant F0 = 385 Hz, no onset/coda phonemes**. The intended lyric is therefore unidentifiable from the audio by construction — for any renderer, human or ASR. A non-zero score was impossible. This is exactly what the Research Audit §R2 predicted (content lives in transitions/onsets/codas, not in steady-state vowel spectra).

**What survives unchanged:** the SRC-B A/B negative result. Both arms carried the same phoneme domain, so 11/11 identical ratings and 0/7-on-both-sides still falsify `LF_TEMPORAL_STRUCTURE_DEFICIT` and still close the hypothesis. SRC-B stays REJECT; SRC-C stays not started.

**What must change:** "the renderer cannot produce intelligible sequences" was **never measured**. Any future G_word/G_syllable claim requires a battery with real onsets/codas (full syllables, real durations), scored against this validated instrument. Recorded as the next measurement step, not as a renderer verdict.

**Corrected citation:** So, Xu, Cao & Mok 2025 (Interspeech, DOI 10.21437/interspeech.2025-1882) *built* two Cantonese MFA models; they are not in the official MFA model zoo (locally verified) — the audit doc has been corrected accordingly.

### Consequence 3 — the renderer's side of the number now exists (full-syllable battery)

`DSS_project/measure_dss_gword.py` builds the battery the `0/7` question actually needs: real Cantonese **syllables with onset + nucleus + coda**, restricted to what `render_sentence_runtime.build_sentence` can actually produce, then scores three arms with the frozen instrument (real singing / DSS render / same syllables shuffled).

| Arm | `yueding` fragments (n=6, has real audio) | CLS lyric fragments (n=40) |
|:--|:--:|:--:|
| real singing | **CER 0.000** (6/6 exact) | — |
| DSS render | **CER 1.000**, 6/6 collapse to one filler ("嗯") | **CER 1.000**, 39/40 "嗯", 1/40 "但系" |
| DSS, syllables shuffled | **CER 1.000**, 6/6 collapse | **CER 1.000**, 40/40 collapse |
| text-information gain (perm − dss) | **0.000** | **0.000** |

Evidence: `measure_dss_gword_yueding_out.json`, `measure_dss_gword_cls_out.json`. The renders are healthy audio (1.35 s, peak 0.80, RMS 0.163, non-silent, no NaN), and a probe across 2–10 syllables at 150 Hz / 300 Hz collapses to one filler every time — so this is not a length, register or silence artifact.

**Reading:** on material the renderer *can* produce, its output is **not distinguishable from a syllable-shuffled control** by the validated instrument — i.e. no measurable text content — against 0.000 on the same real fragments and 0.053 on real full-song singing. Diagnostic only: not a gate, not a substitute for the ear.

**Scope limit (must not be dropped when quoting this):** the renderer covers ~52.5 % of the `yueding` syllable tokens (163/305) and ~40.4 % of CLS lyric tokens (7723/19134). Missing: affricates z/c, fricatives s/f, lateral l, **all** `ng` onsets, final stops p/t/k, and the yu/oe finals. The 1.000 above is measured **inside the renderable subset**, so it is not a penalty for absent phones — it is the best case the current inventory allows.

**Recorded defect (not fixed here):** `tools/jyutping.py` maps an `ng` onset to `"?"`, but `render_sentence_runtime.build_sentence` raises `ValueError: unsupported onset: '?'` (`NASAL_PLACE` has only m/n/ŋ). The local player therefore fails on any ng-initial syllable (我 / 眼 / 屋 …), which the `"ma1 nei5 hou2"` example never exercises.

## 2026-12-10 — Owner route ruling: **instrument-first** (`MEAS-2026-12`), SRC-C stays not started

**Decision (owner, answering the audit's framing question):** 「先做仪器+诊断，口径诊断后再定」 —— 不选 (i)/(ii) 的目标口径；先把 G_syllable / G_word 仪器校准出来，结合序列归因的数值再定路线。

**DR:** `docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md`（APPROVED for the measurement track only）。

**What this authorizes:** Step 1 calibration on real Cantonese singing — ASR content scoring (Qwen3-ASR-1.7B, Cantonese), shuffled-lyric / noise controls, and forced alignment (MFA/SOFA) on `D:\Docs\target\yueding` (full song with word + phone ground truth), producing `measure_gword_calibration_out.json`. Gates are frozen only **after** Step 1, from the measured real-vs-real ceiling.

**What this does NOT authorize:** any source-layer/rendering arm; SRC-C / S2.0 stays "eligible, not started"; no renderer, geometry, A12, Zbio, D-YUE-01 change; the instrument is **diagnostic only** — not an acceptance gate, and it does not override the owner's ear (2026-10-30 ASR-retirement + PERCEPTUAL AUTHORITY unchanged).

**Known constraint recorded up front:** `nat_asr_validity_out.json` shows the same ASR collapsing on **real** audio too; `D:\Docs\CLS` holds 1,656 Cantonese TextGrids but **no local audio**; `real_singing_bench` is Mandarin and cannot serve as Cantonese validity evidence. If the real-vs-real ceiling has no headroom, the instrument is reported INVALID and no DSS G_word number may be issued.

## 2026-12-09 — Research Audit（前置强制）：序列可懂度路线「第三方做过吗」—— 有，方法层几乎全部有先作

**触发：** owner「在按推荐路线继续前，要先明确，路线上的工作是否已有第三方做过了」。按 `Research_and_Mechanism_Alignment_Pre_Requirement.md` §5.1/§5.4 执行。

**Report:** `docs/reports/DSS_Research_Audit_Sequence_Intelligibility_2026-12-09.md`（assessment-only；不改 gate / 阈值 / 冻结契约 / SRC-B REJECT）。

**Findings:**
- **R2 序列归因 = `[S]` 已判定。** 可懂度承载在过渡/landmark 与协同发音，不在源层微结构 —— 「单音节高、序列低」是可预测结果；Birkholz 2007/2013（gestural score + C-V 协同发音）、van Niekerk 2022、Kröger 2026 已给成熟解。故本项只能做「本系统偏离量」量化，不得再当假设检验。
- **R3 G_word/G_syllable = `[A]` 适配。** ASR-WER/CER 已是 SVS 常规评测（SemBridge 2026、VocalRender 2026；Krug 2021 在发音合成上即用 ASR-WER）；粤语侧有 WenetSpeech-Yue 2025、IPAPACK/CLAP-IPA 2024、MFA 粤语对齐、以及临床 CSIT/CUCHILD/失语症评估先例。**不自研指标。**
- **R4 SRC-C = `[A]` 有直接先作。** Lu & Smith 2000 (ICMC) 已做 LF + 逐周期幅度调制高斯噪声（气声）用于唱歌合成；气声感知本身信度低（Labuschagne & Ciocca 2016）。预期效应低于一轮 A/B 分辨率（SRC-B 11/11 全同已演示）。
- **决定性外部天花板。** Krug/Stone/Birkholz 2021 (SSW)：VTL-TTS（物理 SOTA，带自动 G2P）自然度 **1.51/5**；可懂度落在最差五组（该组 WER 中位 0.04–0.14、均值 0.17–0.25，**论文未单列 VTL 值，0.04 属 dfki-unit**），而神经 TTS 自然度 4.53/4.17、WER 中位 0.00。对照 D-A9：DSS 混合链路（含学习式补全）3.67/5 高于 VTL 纯物理的 1.51，但仍差 DDSP-SVC 1.33 —— 纯物理天花板低，现有分数靠学习式分量，剩余差距在控制/补全层而非源层旋钮。**并且 WER 在好的一端饱和 ⇒ 平均 WER 阈值不可作门（与 DR2 v2.5 §5.13 仪器覆盖完整性同向）。** 反向证据同时记下：VTL 作者自己把「噪声源建模」列为三条改进起点之一。

**Disposition（不改既有 ruling，只改优先级）：** SRC-C 的 S2.0 入口条件已满足（Phase 1 verdict 已落），但**不自动启动**。需 owner 先选目标口径：**(i) 物理链路内做到最好**（SRC-C 作完备性臂）或 **(ii) 整体好听**（审计 + D-A9 指向引入学习型分量/更强控制层，CHIMERA DEFERRED 重新上桌）。审计推荐的下一步是**序列级诊断 + `G_word/G_syllable` 仪器**（先做仪器有效性 real-vs-real / oracle），不是第三个源层臂。checklist S2.0 / 状态板已同步。

## 2026-12-09 — SRC-B S1.13 owner verdict: REJECT (`not matched`) — Phase 1 negative result closed

**Evidence:** `DSS_project/listening_sessions/src_b_s1_13/src_b_listening_out.json` (collector), `DSS_project/listening_sessions/src_b_s1_13/response.json` (owner), `DSS_project/listening_sessions/src_b_s1_13/session_manifest.json` (battery/seed/rebind), `DSS_project/listening_sessions/src_b_s1_13/session_key_DO_NOT_PEEK.json`.

**Verdict (PERCEPTUAL AUTHORITY, owner):** `REJECT`, `level: not matched` (playback uncalibrated; S1.1b optional, not run — caveat only, does not affect verdict). 11/11 blinded A/B pairs rated identical on intelligibility/naturalness/pleasantness (`preference = same` on all 11; mean delta B−A = 0.0/0.0/0.0). No audible improvement over SRC-A.

**SIGNAL inversions:** none. G-SRC-2 PASS (H1−H2 A 9.305 / B 9.919 dB, Δ +0.614, both in 10.75 ± 1.5 band) — not inverted. G-SRC-10 FAIL (ASR 0/7 both arms, non-discriminable) and G-SRC-11 FAIL (Entry Spec Gate 1, char_acc 0.0) — aligned with REJECT, not inverted.

**Disposition:** SRC-B Phase 1 is a **first-class negative result**. `LF_TEMPORAL_STRUCTURE_DEFICIT` remains falsified; the arm is not re-tuned and no knob is changed to revive it (DR §4). No Phase 3 wiring. SRC-C (Phase 2) is now unblocked by a logged Phase-1 verdict per S2.0, but starting it is a separate decision. T1 has not fired (one arm judged).

**On the absolute scores (interpretation note, does not change the verdict):** the 0–100 ratings have descriptive/diagnostic value only — they profile the current baseline and locate the gap. They cannot serve as comparative evidence for SRC-B (both arms scored identically) and cannot move `REJECT`. The high values come from short anchors/single syllables (`RV-220-a`, `T3-i` at 100); sequence-level intelligibility 60–90 and naturalness 70–80 are where the deficit sits, matching the ASR result (0/7 both arms).

## 2026-12-09 — SRC-B machine measurement complete: `LF_TEMPORAL_STRUCTURE_DEFICIT` falsified (first-class negative result)

**Evidence:** `DSS_project/src_b_asr_entry_out.json` (S1.10-S1.11), `DSS_project/src_b_measure_out.json` (S1.5-S1.9), `DSS_project/verify_src_b_arm_out.json` (S1.2-S1.4), `DSS_project/src_b_heldout_out.json` (S1.1).

**Result:** SRC-B (per-cycle closure/energy envelope, single mechanism; never active by default) measured against the frozen 40-item held-out battery (`battery_sha256 998da942394520e6`, frozen before any render):

- S1.5-S1.9 machine phase: all STOP/SIGNAL gates PASS — geometry zero-drift (same trajectory object both arms), solver `d_id = 0` on 5/5 vowels (max drift 0 Hz), H1−H2 SRC-A med 9.30 / SRC-B 9.92 dB (Δ +0.61, target 10.75 ± 1.5), tilt p95 |Δ| 0.2155 dB/kHz ≤ 0.35, solver formant drift 0 Hz ≤ 10 Hz, determinism 5/5 bit-identical (no RNG/seed), RTF ratio 1.0023 ≤ 1.10. G-SRC-4 HNR/CPP ADVISORY skipped with reason; G-SRC-1c FLAGGED 6/40 items (audio LPC d_id > 0.10) — recorded as pending attribution per DR s4 / A2 D2, not auto-fail.
- S1.10 G-SRC-10: **FAIL** — SRC-A 0/7 baseline confirmed; SRC-B **0/7 repeated** (all Qwen3-ASR-1.7B Cantonese transcripts collapse to single char `'我。'`/`'嗯。'`/`'哦。'`, char_acc 0.000; repeat renders bit-identical on all 7). `LF_TEMPORAL_STRUCTURE_DEFICIT` is **falsified**.
- S1.11 G-SRC-8 Entry Spec: Gate 0 self-check **PASS** (1.0/1.0 ≥ 0.80); Gate 1 recognition **FAIL** (best char_acc 0.0 < 0.85) → Gate 2 blocked; Gate 2 quick listen **PENDING_OWNER_LISTEN** (PERCEPTUAL AUTHORITY).

**Disposition:** first-class negative result. The hypothesis is closed; per DR s4 the arm is **not** re-tuned and no knob is changed to revive it. SRC-B awaited the owner's listening verdict (S1.13, PERCEPTUAL AUTHORITY); that verdict is recorded in the entry above. SRC-C was blocked on the SRC-B verdict. T1 (arm exhaustion) had not fired.

## 2026-12-06 — PERCEPTUAL AUTHORITY: owner listening is the verdict (CHIMERA's model adopted)

**Directive (owner, 2026-12-06):** adopt CHIMERA's rule — *the owner listens and
decides*. Stated reason: the acceptance criterion is one person's product
judgment ("sounds good overall"), and the panel/instrument path had become the
critical path. Speed of substantive progress outranks statistical formality.

This **supersedes** the direction entry's item 5 ("what is not adopted") and the
review's §7 first bullet, both written earlier the same day.

**What changes — the JUDGMENT tier only:**

| Before | After |
|:--|:--|
| A perceptual claim needed a pre-registered N and stopped at that N | The owner's verdict is the verdict; no N rule |
| Single-listener results labelled *directional only* | Single-listener (owner) results are decisive |
| EP-15 Perception MOS >= 0.8 was a NO-GO | ADVISORY |
| G-SRC-9 / N >= 5 ATTESTED panel was a gate | ADVISORY (available on request) |
| G-SRC-13 known-different anchor mandatory, else the session is void | RECOMMENDED ritual; absence does not void the verdict |
| G-SRC-14 LUFS target mandatory before a valid verdict | RECOMMENDED; if levels are not matched the record says so |
| S1.1b instrument recalibration blocks SRC-B | optional; does not block |

**What does not change:**

- **STOP gates still stop.** Geometry 19->44, PHN_DIM 58, A12 alpha <= 0.3, Zbio
  `7fbbc64d`, determinism, bit-exact canonical render, LFS/hygiene. That is
  contract integrity, not taste; an owner verdict cannot override it.
- **SIGNAL measurements are still taken and reported.** They lose the veto, not
  the duty to report. If a measurement contradicts the verdict, both are recorded.
- **G-SRC-12 survives as a reporting rule:** a proxy measured at zero sensitivity
  may not be cited as proof that "there is no audible difference". It is not a veto.
- **No fabricated or back-filled evidence.** This changes who judges, not what is
  measured or written down.

**Verdict record — one block per comparison, no pre-registration of thresholds:**

    question:   A vs B (or arm vs canonical)
    stimuli:    session dir / file list
    level:      matched | not matched (declared SPL if known)
    gates:      any STOP failure = cannot be judged; SIGNAL inversions listed
    verdict:    ACCEPT | REJECT | UNDECIDED
    date:       owner, listener id

The `level` and `gates` lines exist so the verdict is *informed*, not so that it
can be overruled.

**Consequence — SRC-B is unblocked now.** The instrument repair that this file
had made the blocking step (S1.1b) becomes an optional ritual; SRC-B can be
built, measured and judged by ear. SRC-C still waits for the SRC-B verdict.

**The instrument finding is kept, not erased.** `pressed_axis_p1` measured a
20 dB change at 1-16 kHz that moved no rating, and at the declared ~40 dB SPL the
discriminating band sat below threshold. That stays in the record as a caveat on
what an ear can hear on loudspeakers at that level — not as a licence to claim
"no difference". If the arms need separating, raise the level; the finding says
where the limit is, not that the limit is acceptable.

**Reversal trigger (T5, added to the direction entry):** if the same frozen pair
reverses verdict twice (test-retest instability), or an arm the owner accepted is
rejected by an external listener on delivery, this authority rule is re-opened.

## 2026-12-06 — DSS_project history rewritten twice for Git LFS (13 paths, pack 126 -> 58 MB)

**Triggers:** (1) the first push to `https://github.com/nolan57/CHSS.git` produced
a GitHub warning for `data_pipeline/s2_failure_review.html` (54.16 MB, above the
50 MB recommendation) — owner instruction: move it to LFS; (2) owner then
instructed to finish the job now rather than leave a second rewrite for later.

Both passes used the same procedure: `git bundle create` backup ->
`git lfs migrate import --include=... --everything` -> `git lfs checkout` ->
`git lfs push --all origin` -> `git push --force origin master` -> reflog
expire + `git gc --prune=now`.

**Rules are path-scoped, never extension globs** (in `DSS_project/.gitattributes`):
`<path> filter=lfs diff=lfs merge=lfs -text`.

| Pass | Paths | Uploaded | Pack |
|:--|--:|--:|:--|
| 1 | 2 generated reports (56.8 + 7.2 MB) | 64 MB / 3 objects | 126 -> 88 MB |
| 2 | 11 paths > 2 MB anywhere in history (46.7 MB distinct; 7 history-only) | 117 MB / 17 objects | 88 -> 58 MB |

Pass-2 paths: `measured_corpus.npz` (7.3), `stg2_corpus_merged.npz` (6.9),
`cpp/ai_vel.onnx` (5.9), `opensinger_full_run.log` (5.3),
`measured_corpus_v42.npz` (4.7), `stg2_corpus_real.npz` (3.4),
`avid_meta_Metadata_with_labels_SENT.csv` (3.3),
`yueding_012_render/full_dfts_geo_k.csv` (2.9), `pf3_audios_cache.npy` (2.4),
`avid_zip_index.json` (2.3), `geo_library.npz` (2.3). Full table with
"at HEAD / deleted" status: `docs/engineering/LARGE_ARTIFACTS.md` §Git LFS.

**Verification (both passes):**

- `git lfs ls-files` = exactly the migrated paths, all smudged (`*`) after
  `git lfs checkout`; working-tree sizes restored byte-sized
  (56,787,389 / 7,150,901 / 3,432,764 / 3,081,208 / 2,560,128 / 2,447,376 ...).
- **Pointer-stub trap hit both times:** `migrate` leaves 132-133-byte pointers in
  the working tree; `git lfs checkout` fixes it. Registered as a failure mode.
- Pack 126 -> 88 -> 58 MB. The 88 MB intermediate survived one `gc` because the
  stale `refs/remotes/origin/master` still pointed at pre-pass-2 commits; updating
  that ref and re-running `gc --prune=now` released the 30 MB.
- No source file reads any migrated path (grep over `*.py`: 0 hits), so no gate
  or render path is affected. `verify_smoke.py` 8/8, 0 tracked violations after
  both passes (tracked blobs are pointers; `.npz` > 1 MB that remain are
  history-only).

**Consequence — every commit hash changed twice.** `--everything` rewrote all
commits, not only those after a file was added: 401 originals -> 401 after pass 1
-> 402 after pass 2 (+ the pass-1 smoke evidence commit). Current citations:

| Cited as (pre-rewrite) | Current |
|:--|:--|
| `5b81686` (FE-SRC-01 Phase 0 seam) | `44f6c983a` |
| `e24f13b` (pressed_axis collected) | `27deaa73a` |
| `cbecb78` (audibility evidence) | `04d2d7b1b` |
| `cbad9f3` (listening toolchain) | `e05ba7085` |
| `master` after pass 2 | `e9d0651` |

- **Full chain for all 402 commits (original -> lfs1 -> final):**
  `docs/hygiene/commit_hash_map_lfs_2026-12-06.json` (verified: 0 subject/date
  mismatches at either join).
- **Pre-rewrite history preserved outside the repo:**
  `D:\Docs\DSS_project_pre_lfs_2026-12-06.bundle` (127.7 MB, original hashes)
  and `D:\Docs\DSS_project_pre_lfs2_2026-12-06.bundle` (87.6 MB, post-pass-1
  hashes). Restore with `git clone <bundle>`.
- Rule going forward: a hash cited in docs before this entry refers to the
  pre-rewrite numbering; resolve it through the map, do not "fix" it by guessing.
  Commits created after pass 2 keep their hashes.

**Clone requirement (new):** `git lfs install` before use — otherwise 13 paths
appear as pointer stubs and a reader silently sees the pointer, not the report.

**Residual, deliberately left in plain git:** everything below 2 MB — the
(1,2] MB bucket is 5 paths / 8.0 MB, the (0.5,1] MB bucket 18 paths / 12.6 MB.
They are evidence that must stay diffable, and the pack win is small. Migrating
them is a repeat of the same procedure and would rewrite history a third time.

## 2026-12-06 — DIRECTION DISPOSITION: DSS continues; the CHIMERA swap is DEFERRED (neither adopted nor closed)

**Question put to the principal:** keep improving DSS, replace it with CHIMERA
(`D:\docs\chimera-vocal-synth`), or merge the two.

**Criterion (fixed before the question was asked):** the target stated in
`docs/architecture/DSS_Architecture_v3.0.md`, with **"sounds good overall" as a
hard requirement** — layered `G_singing` acceptance is necessary, not
sufficient. The criterion is already in force in the docs (Entry Spec Gate 0->3,
V4.1-01, V4.2-05, EP-15, v4.0 §4.5 anti-loop); this entry does not add a new one.
The three candidates were: (a) continue DSS, (b) replace it with CHIMERA,
(c) run both merged. **(a) is current, (b) is deferred, (c) is excluded.**

**Disposed (owner, 2026-12-06): DEFERRED.** The swap is **neither adopted nor
closed**. DSS continues as the working line; a CHIMERA-based route stays on the
table and is re-entered only through the triggers in the next block. **MERGE is
excluded**, not deferred: the two engines carry incompatible identity contracts,
and a render that mixes them has no attribution.

1. **No swap this round; the swap remains an open option.** Route-B continues as
   the working line: phoneme -> 19-node geometry -> `GeometryAdapter` ->
   44-segment L3 Kelly-Lochbaum -> `y_dsp`, plus the bounded L4 residual
   (A12 alpha <= 0.3). All frozen contracts stand while DSS is the working line
   (PHN_DIM 58, 19->44, A12, Zbio `7fbbc64d`, C3 seam, D-YUE-01 yue default).
   Nothing in this entry forecloses replacing the engine later.
2. **Reasons the swap is not the next step (reasons, not prohibitions).** CHIMERA
   has no phoneme->geometry path, no Cantonese identity layer, and no M5/M6
   residual. A swap now would discard D-YUE-01 and the frozen identity contracts
   to buy an FDTD tract, and the comparison measured the gap in *engineering
   practice*, not in *what the engine can represent*.
3. **While deferred, CHIMERA keeps three bounded roles** (DR §5.4): (i) an
   **L3-tract experiment** once source-tract coupling evidence appears after a
   source-layer change; (ii) the **Language layer reference implementation**;
   (iii) the **criteria/paradigm donor** (`compare <run>` style goldens,
   blessed-baseline discipline).
4. **What is adopted from it is engineering only**, and it landed in the
   2026-12-06 baseline pass: versioned docs, smoke tier, golden render hash,
   engine contract, repo hygiene, playable surface.
5. **What is not adopted:** ~~owner-listens-is-the-verdict~~ — **reversed the
   same day: ADOPTED** (see the PERCEPTUAL AUTHORITY entry below). Decision
   history living only in git log is still not adopted.

**Re-entry triggers (any one re-opens the direction question; no other route
re-opens it):**

| Trigger | Condition | Who raises |
|:--|:--|:--|
| **T1** arm exhaustion | three registered parametric arms (SRC-B, SRC-C and one more) are REJECTED by the owner under the owner-verdict rule | evidence |
| **T2** coupling | source-tract coupling evidence appears after a source-layer change (the original CHIMERA L3 condition) | evidence |
| **T3** architectural gap | the perceptual gap survives the registered source/tract attempts — i.e. it is architectural, not parametric | principal, on the evidence |
| **T4** cost/roadmap | owner decides the remaining parametric route is not worth its cost | owner |
| **T5** verdict instability | the same frozen pair reverses verdict twice (test-retest), or an arm the owner accepted is rejected by an external listener on delivery | evidence |

Review point: at the next principal ruling, or when T1–T5 fires, whichever comes
first. Until then this entry authorizes **no** CHIMERA code, port or FDTD work.

**Consequence for the roadmap (while deferred):** the remaining distance to
"sounds good overall" is a **source/tract quality problem judged by the owner's
ear**, not an architecture problem. The instrument defect measured here (a 20 dB
1-16 kHz change moved no rating) is recorded as a **playback-level caveat**, not
as a blocking repair — the PERCEPTUAL AUTHORITY entry below supersedes that step.

**Registered next work after this ruling (in order, blocking links marked):**

| # | Item | Blocked by |
|:--|:--|:--|
| 1 | **SRC-B** build + measure + owner-judged (per-cycle closure/energy envelope, single mechanism) | **S1.1 held-out list** (choose before rendering; cheap) — **S1.5-S1.11 measured; S1.10 G-SRC-10 FAIL (0/7 repeated, `LF_TEMPORAL_STRUCTURE_DEFICIT` falsified); awaiting owner listen verdict (S1.13)** |
| 2 | **SRC-C** (noise OQ-phase placement), only after the SRC-B verdict | 1 |
| 3 | wiring of a passing arm (Phase 3, separate approval) + store refit | 1/2 + owner ACCEPT |
| 4 | pressed-axis localization (te-step and tail release excluded; cause unknown) | a registered hypothesis |
| 5 | epilarynx-only formal promotion package (candidate canonical) | owner listening |
| 6 | **G_word / G_syllable** instrument (§14.8 gap) — 1,657 Cantonese TextGrids at `D:\Docs\CLS` available | instrument design |
| 7 | player upgrade to static session hosting (no ruling needed; render path untouched) | nothing |
| 8 | evidence gaps carried forward: HIL (M5.2+M6.2) has code but no evidence; Track C not started; M6.0 MOS >= 0.5 unmet | — |
| 9 | optional instrument ritual S1.1b (LUFS target + known-different anchor) — **no longer blocking** | optional |
| 10 | EP-15 / N >= 5 panel — **ADVISORY**, run only on owner request | advisory |
| 11 | pack history rewrite | **done 2026-12-06** (twice, LFS) |

## 2026-12-06 — pressed_axis_p1 COLLECTED: reliability PASS, no promotion, and four of six gates invert against the listener

**Collected:** `listening_sessions/pressed_axis_p1/response.json` (listener 001,
loudspeaker, ~40 dB SPL) -> `listening_collect_out.json`: status COLLECTED,
complete, discard not recommended; intra-session duplicates mean |d| = **0.07**
(threshold 25) -> **reliability PASS**. `analyze_listening_agreement_out.json`
regenerated with `data_status = REAL`; the committed version was a
`SYNTHETIC_SELFTEST` placeholder that only exercised the machinery.

**Reading 1 — the four candidates are indistinguishable.** A (legacy),
E (te-fix), D (legacy+tail), B (te-fix+tail) tie on 5 of 7 dimensions
(pressed 0, breathiness 0, tail 100, coherence 100, naturalness 80), differ by
1 point on tone and 0 on coda; and the ranking contradicts its own scores
(G = A, F = B are byte-identical duplicates of A and B, yet are ranked 2nd vs
4th and 6th vs 7th). **No promotion; canonical unchanged.** The pressed percept
survives both the te-step repair and the tail release, so its cause is neither.

**Reading 2 — four of six gates invert against the listener.** pressed_phonation
fn = 4, breathiness fn = 4 (gate passes, listener fails 4/4 at 0);
tail_truncation fp = 4, coda_integrity fp = 4 (gate flags, listener rates
100 / 70); tone and coherence agree (tn = 4). Agreement **0.0 with opposite
direction on 4/6 dimensions**. Not a power problem (4/4, not 2/4): it is the
metric–perception misalignment the Post-C1A ruling asked to audit first.

**Consequences (DR §12):** S1.0 closed; the pressed axis stays **OPEN**.
**G-SRC-4 (HNR/CPP delta) demoted SIGNAL -> ADVISORY**; **G-SRC-12** added — a
machine proxy that disagrees with the listener on a phase's own stimuli may not
be cited as support there. **SRC-B is unblocked** (canonical unchanged, so
nothing stacks), carrying `pressed_phonation` as a non-regression item.

**Confounds recorded:** loudspeaker at ~40 dB SPL, LUFS target
PENDING_CALIBRATION, single listener, same song (spec §11 different-songs
requirement unmet). These weaken arm-vs-arm power; they do not explain the 4/4
inversion.

**Addendum — the listener's own reading, reconciled against the audio.** The
listener reported: real voice 100 everywhere; the synthetic arms share the same
defects; what actually differed was *pitch or loudness*. `analyze_pressed_axis_audibility.py`
(`pressed_axis_audibility_out.json`, one common frame set, sample-aligned)
puts numbers on that, and they overturn the first reading of §12.1:

- the te-fix arms (E/B) sit **9–21 dB below** legacy (A/D) across 1–16 kHz
  (2–4 kHz −8.8, 4–8 kHz −19.7, 8–16 kHz −18.6; whole-signal difference −11.2 dB),
  yet `breathiness` stayed at **0** and `naturalness` at **80** on every arm.
  A 20 dB change moved no rating: the four-arm tie is **instrument insensitivity**,
  not evidence of acoustic identity.
- the only measurable difference on the axes the listener named is **local level**
  (100 ms p95 = 3.1 / 5.4 / 6.0 dB for E/D/B). F0 differs by p95 <= 0.25 st
  (median 0.000), so a literal pitch difference is absent — the "pitch" is most
  likely the brightness shift from the missing HF.
- at the declared ~40 dB SPL the discriminating band is **below threshold**
  (4–8 kHz: A 15.3 dB SPL, E −4.4, real voice 19.5). The arms do differ; at this
  level the difference is inaudible.
- A's HF is not clicky: the 2–8 kHz envelope burstiness is 11.5 dB for A with no
  excursion above +20 dB (real voice 16.2). te-fix removed *sustained* HF, not
  artefacts.

**Rulings added (DR §12.4):** `breathiness` joins `pressed_phonation` as
ADVISORY (saturated); **G-SRC-13** — every session needs a pre-registered
known-different anchor that the listener can separate, or its "no difference"
verdict is void; **G-SRC-14** — the LUFS target must be calibrated before further
listening. SRC-B is unchanged in design, but its stimulus must exceed the local-level
just-noticeable difference, which is currently unmeasured, so the checklist gains
**S1.1b sensitivity calibration** ahead of the main run.

> **Superseded later the same day** by the PERCEPTUAL AUTHORITY entry: G-SRC-13/14
> are now ADVISORY (recommended ritual, absence does not void a verdict) and
> S1.1b does not block SRC-B. The audibility finding itself stands.

## 2026-12-06 — Source Layer Unfreeze DR / FE-SRC-01 (APPROVED; Phase 0 seam landed)

**Status:** **APPROVED 2026-12-06 (rev2)** — D1–D5 ruled as recommended, plus D6
(rev1's stacked arms rejected as a violation of the 2026-10-24 ruling). DR:
`docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md`. Checklist:
`docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md`. Phase 0 is
implemented and gated **7/7**; no arm is active, the production renderer is
untouched, and no quality gate is claimed.

**Why drafted:** a full re-read of `docs/architecture` (28) + `docs/design` (98)
+ `Diagrams_and_Visuals` (3) overturned three earlier readings:
1. A12 (alpha<=0.3) is **one bound on one L4 channel**, not the project's first
   decision variable — v4.1 D-A1 carries a second, separate L4 channel bounded
   by the 7.59 dB chain-family ceiling.
2. The architecture **already contains seven learnable/neural compensation
   channels across L2/L3-source/L3-tract/L4** (v4.0 Plan §4.2–§4.5, v4.1 D-A1).
   What is missing is execution, not permission: five of the seven are still
   design/plan/pending.
3. "Sounds good overall" is **already the primary criterion** in the docs
   (`Rendering_Quality_Experiment_Entry_Spec` Gate 0->3; V4.1-01 dMOS >= +0.5
   with CI lower bound > 0; V4.2-05 MOS > 3.5; EP-15 Perception the only NO-GO;
   v4.0 §4.5 anti-circularity clause). The defect is that the NO-GO was treated
   as a status line instead of a stop order.

**What the evidence points at:** the source, not the tract. DR-2 Phase 0 was
re-judged (F2_REGION_SALIENCE_DEFICIT, not excitation collapse), harmonic-
amplitude ablation NOT PASSED with FLAT/CAL peak positions identical, B7
BANDWIDTH_NORMAL ("tract side fully exonerated"), waveguide loss excluded;
PRIME SUSPECT registered as the LF source signal definition (no per-period
closure/energy envelope). The LF-RD family's own scan lands at H1-H2
17.58-18.83 dB vs 10.75 dB natural, `within_tolerance = []` (0/13), while
tilt already matches (-4.7 vs -4.92 dB/oct).

**Consequence for CHIMERA:** replacing the engine with CHIMERA's FDTD is a
tract-side upgrade at a moment when the tract has been excluded by DSS's own
audits. CHIMERA's remaining legitimate roles: Language-layer reference
implementation, donor of the `compare <run>` acceptance pattern, and an
optional L3-tract branch only if a source-tract coupling hypothesis survives.

**Requested (rev1):** freeze exception **FE-SRC-01** — reframe the frozen
object from "LF-RD single pulse family" to "source layer is replaceable", with a
`SourceModel` protocol seam, arms pre-registered, default arm byte-identical
(G-SRC-0), held-out generalization, and Gate 0-3 restored as blocking.

**Ruled 2026-12-06 (rev2):** FE-SRC-01 **GRANTED**; D1–D5 as recommended; **D6 —
rev1's arms rejected.** Verification of all 12 cited evidence items (existence +
fields) forced 8 corrections, of which two are material:
1. The 2026-10-24 principal ruling **terminated arm B as defined** and forbids
   *simultaneous* new LF + cycle-variation + noise mechanisms. rev1's "B" and
   "C" were that terminated identity and that forbidden stack. Arms are now
   **single-mechanism and serial**: SRC-B = per-cycle closure/energy envelope
   only; SRC-C = noise OQ-phase placement only; no LF refit (that stays dead).
2. **C1-A was missing from rev1.** It reads
   `SOURCE_INSENSITIVE__TRACT_COUNTERFACTUAL_FARTHER` (source swap ΔD = −0.044 dB;
   formant-cascade counterfactual +7.70 dB **away**), bounded to a 0.82 dB
   within-family contrast with the large Rosenberg contrast deferred. Consequence
   written into the DR: **envelope distance may never be a gate** here (it cannot
   see source changes), and the source hypothesis is narrowed to *temporal
   structure* — the one dimension none of the three source attempts touched.
Other corrections: the harmonic ablation JSON verdict is `PARTIAL` (P0 5/5, P1
4/5, P2 0/7), not a flat "not passed"; the F2 re-judgment lives in the DR-2
document, not in `dr2_v0_envelope_out.json`; `verify_source_aperiodic_out.json`
(7/7) and `verify_hypopharynx_geometry_out.json` (6/6) are gate **PASSes**, not
negative results; audio-LPC `d_id` over threshold is a **flag** under the
2026-10-24 instrument layering, not an auto-fail; and HNR may only be compared
as Δ against the same instrument (the −8.3…−11.1 dB and +16.97 dB figures come
from different estimators, ~25 dB apart).

**Phase 0 executed (committed with the DR):** `tract/source_model.py` —
`SourceSpec` / `SourceModel` / registry, canonical `if_rd` registered as the
default, the terminated arm-B seam kept only as the known-but-inactive
`singer_config` precedent. `verify_source_model.py` **7/7 PASS**: sample
identity across 8 parameter cases (torch.float32 `[1, n]` preserved), default
routing, fail-closed on unknown/unactivated names and reserved spec keys, source
waveform pins (`d8b0cd758baaf05a` / `d7f9d82581c7129b`), no `kl_renderer` import,
golden baseline un-re-blessed, determinism. `verify_smoke.py` 8/8 and
`verify_render_golden.py` PASS; the production renderer is untouched and no arm
is active.

## 2026-12-06 — Engineering baseline pass (docs versioned, smoke/CI, engine contract, golden render, repo hygiene, playable surface)

**Trigger:** comparison against `D:\docs\chimera-vocal-synth` (CHIMERA) found
DSS rigorous but without a fast loop, without versioned docs, and without a
playable surface. Full analysis:
`docs/reviews/DSS_vs_CHIMERA_Engineering_Comparison_2026-12-06.md`.

**Executed (all evidence committed):**
1. **Docs in git.** `D:\Docs\SS` is now a git repo (336 files: `docs/`, README,
   AGENTS, the two indices). The 45,525-character decision-log line moved
   verbatim to this file; `README.md` is an entry point again.
2. **Smoke tier + CI.** `DSS_project/verify_smoke.py` (PHN_DIM=58, A12 alpha=0.3,
   44x19 geometry, runtime defaults, determinism, canonical evidence parse,
   repo hygiene, core-module compile) runs in ~0.3 s; evidence
   `verify_smoke_out.json`. `.github/workflows/checks.yml` runs it plus
   `compileall` on every push/PR.
3. **Engine contract.** `docs/engineering/DSS_Engine_Contract.md` +
   `DSS_project/verify_contract.py` (C1 sample-rate 16/22.05/44.1/48 kHz,
   C2 determinism, C3 A12, C4 PHN_DIM, C5 geometry, C6 runtime defaults,
   C7 continuous buffer) -> **7/7 PASS**, evidence `verify_contract_out.json`.
4. **Golden render.** `DSS_project/verify_render_golden.py` +
   `golden/render_baseline.json` (sha256 `29ca16351a9506c0...`, two-run
   `--bless`); normal run **PASS** against the canonical sentence.
5. **Repo hygiene.** 48 oversize/build artifacts (43.8 MB) removed from the
   index only (files remain on disk), sha256 manifest
   `DSS_project/artifacts_manifest.json`, global ignore rules added; tracked
   violations now **0** (6321 tracked files). Pack is still 126 MB because
   history rewrite is an owner decision — see
   `docs/engineering/LARGE_ARTIFACTS.md`.
6. **Playable surface.** `DSS_project/tools/player_server.py` (localhost, one
   page, Jyutping demo inventory, offline render with cache) +
   `player_render.py` + `jyutping.py`; end-to-end HTTP test rendered
   `ma1 nei5` -> 0.616 s wav, served as `audio/wav`.
7. **Policy recorded.** Judges frozen during tuning; instrument repair and
   threshold change are separate DRs; negative results keep JSON + log line.
   See engine-contract doc §3-§6. *(The perceptual half — "perception requires
   pre-registered N" — was superseded later the same day by the PERCEPTUAL
   AUTHORITY entry: owner listening is the verdict.)*
8. **Path -> check table** added to `AGENTS.md`; artifact/gate indices updated.

**Not changed:** no renderer, model, threshold, PHN_DIM, geometry or identity
decision. This entry is engineering infrastructure only.

---

> **Last updated:** 2026-11-02 (**Hypopharynx geometry + aperiodic source PHASE A/B landed and committed (`73b71f4`): epilarynx-tube plateau amplification peak +15.7 dB@3108 Hz (Gaussian shape falsified, literal F3-F4<600Hz criterion falsified by a 36-combination sweep → anchored to the literature-standard amplification-peak criterion), piriform-sinus side branch 4778–4783 Hz, per-cycle open-quotient breathiness gating + jitter/shimmer all default-off and byte-identical (gates 7/7 + 6/6, regression C1 28/28 / P1-0 26/26 / nasal 8/8 / DFTS geometry / v40_a1 / ENG-L3 8/8 all PASS) → whole-song blind-listening keyed adjudication: source layer baseline wins outright (second source-layer falsification), epilarynx tube is the only one beating baseline → **epilarynx-only candidate canonical (epilarynx_gain=1.0)**, piriform negative interaction falsified and filed; vocal fry / pressed voice = pre-existing chain-level pressed-axis problem → DR §8/§9 forensics + 2×2 blind-listening package built and awaiting listening (`a73ec2b`); zero C++ touch, porting pending listening; security disposition 11-02 filed (`d850a9d`)** — see §2 entries) · earlier 2026-10-30 (**CANTONESE STOP ACCEPTANCE ENDGAME: formal sets B1f/B2f scored dual 0.700 L3_PASS → principal option A freezes the dual-0.700 state for the 20–30-participant formal test → B1p55 attribution control isolates burst re-calibration as the aspiration-regression cause → compromise per-place bands implemented → band×posture joint dependence discovered → B1b three-session pool on byte-identical audio 0.694 L3_FAIL — single-session 2AFC comparisons lack power, B1p55 attribution DOWNGRADED to not established → A8 FAIL / PolyU 3/6 at HEAD, open decision = human listening** — see §2 entries) · earlier 2026-10-13 (**EVIDENCE BATCH: DVI-02 scored both-pairs-UNLOCALIZED · X3 SIGNED OFF · E2B-1 STOP-PASS · E2-1 /da/ DR registered · N≥5 panel scaffolded · P7-T corpus found** — see §2 entries) · earlier 2026-10-10 (**DOCS REORG — all markdown consolidated under `docs/`**, see §2 entry) · earlier 2026-10-08 (**WHAT/HOW + E2E VALIDATION PATH ADOPTED — E0 TRIGGERED; LOCALIZATION LINE FROZEN TO TERMINAL LEDGER** (`docs/reports/DSS_WhatHow_E2E_Path_Adoption_2026-10-08.md`) — **E1 E2E Rendering Evaluation = primary next work** (Decision Box RULED: ① E1 does not wait for DVI-02 — D1-adjudication + N≥5/DVI-02 panel downgraded to parallel/close-out work, never blocking E1, never reopening localization · ② JUI-01 catch-design FROZEN at E0 — methodologically invalid for formal session-level scoring; /di/→/ba/ retained as exploratory/reproducible evidence; no rerun unless E1 shows product-relevant failure · ③ D1–D7 ledger TERMINAL — retained for traceability, no D8/D9, "no further localization stages" ≠ delete) · **Case A/B/C = the only re-entry switch** (A → targeted localization; B → stop, isolated residual ≠ product defect; C → E2 synthetic perturbation) · roadmap E0–E5 frozen (guidance-plan §10 order governs; E2 = synthetic perturbation, neural feasibility at E3) · renderer FROZEN · **Neural Renderer: no implementation before E1** · **Earlier 2026-10-06:** (**FOURTH PRINCIPAL RULING — STAGE-2→RUNTIME BOUNDARY ADOPTED; ROUND CLOSED** (`docs/rulings/Principal_Ruling_Stage2_Runtime_Boundary_C1C5_Adoption_2026-10-06.md`) — **C1–C5 APPROVED → ADOPTED BOUNDARY CONTRACT** (five confirmations: `van` may exist in Stage-2 · shipping runtime does not automatically acquire executable Identity · Identity registration + input policy are mandatory prerequisites for runtime entry · **no layer may independently assign semantics to `van` via implicit fallback** · C3 seam gate remains effective) · **D1–D7 APPROVED AS DECISION LEDGER** — accepting ≠ authorizing; every D-item stays PENDING and must receive its own ruling before execution ("all pending, nothing authorized" explicitly reaffirmed) · **C3 seam @ `m6_flowmatch.py:334` CONFIRMED / HARD HOLD** (five prohibitions: temporary enablement · experiments substituted for rulings · fallback bypass · training entry ≠ runtime authorization · C3 is not an engineering toggle) · **next queue = D1 coverage-option ADJUDICATION (not implementation)** → boundary closure → ADJ-VAN01-01 DR (still unopened; activation order now explicit) · **semantics-C NOT reopened** (adoption formalizes the boundary under the established C ruling) · **no scope expansion this round — see decision log)** · **Earlier 2026-10-06:** (**THIRD PRINCIPAL RULING RECEIVED AND REGISTERED** (`docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`) — **①-b `idx_map` CLOSED / CLASSIFIED: historical artifact, non-authoritative** (not "fixed" — no live call chain to repair; cannot serve as the adjudication basis for the runtime/training index contract; **no regeneration, no revision, no reinstatement**) · **four-path `van` semantics RULED C: training-input-space-only** (A rejected: no closed Identity loop, planner `van→REST+qg=0` conflicts, renderer "knowing `van`" ≠ Identity; B not approved: path inconsistency ≠ by design) · **boundary condition frozen:** `van` not deleted — may exist in corpus / annotation / Stage-2 input vocabulary, but **until a formal Identity registration no runtime path may treat it as executable phoneme identity**; existing `van→e` / `van→REST` / renderer recognition = existing behaviors requiring disposition, not semantics · **Stage-2 → shipping-runtime contract disposition FILED → ADOPTED SAME DAY** (`docs/reports/DSS_Stage2_Runtime_IdentityInput_Contract_Disposition_2026-10-06.md` — boundary contract C1–C5 incl. **seam gate C3** (`m6_flowmatch.py:334` stays unapplied until Identity registration or a ruled input policy) + disposition ledger D1–D7 (all pending, nothing authorized) + §5 decision box — **all three approved by the fourth ruling above**) · ADJ-VAN01-01 stays INITIATED / NOT OPEN · evidence-batch submission authorized (code/contract unchanged) — **see decision log)** · **Earlier 2026-10-06:** (①-b audit 20/20 + four-path worksheet `docs/reports/DSS_IDXMAP_Callchain_Audit_2026-10-06.md`) · **PRINCIPAL STATUS RULING ON VAN-01 RECEIVED AND REGISTERED** (`docs/rulings/Principal_Ruling_VAN01_Status_Separation_2026-10-06.md`) — the VAN-01 outcome is treated as an **executed fact, not a restatement of Rev 2**: **(1)-a token-chain diagnosis formally CLOSED** (14/14 PASS closes the diagnostic loop; not to be reopened to "clean it up in passing") · **(1)-b idx_map stays OPEN — audit-first** (complete the call-chain audit, THEN classify "contract that must be fixed" vs "historical artifact inconsistent with the actual indexing system"; no premature conclusions) · **`ADJ-VAN01-01` INITIATED as an INDEPENDENT item** — separate failure mechanism, affects all in-vocab tokens, **must not be merged into the VAN-01 fix** (folding would contaminate VAN-01's causal boundary and destroy before/after attribution); also a candidate **validation coverage-gap** issue since no gate captured it · **severity frozen as `IDENTITY-INPUT CONTRACT VIOLATION`** (not "adding a new OOV token") · **priority item = the Stage-2 → shipping runtime discontinuity**, but **semantics-gated**: before any runtime touch, `van`'s four-path semantics must be defined consistently (genuine executable Identity / special control token / training-input-space-only) — evidence proves inconsistency, not final semantics · **next step = contract-level disposition, NOT a code patch**: no PHN_DIM, renderer, or threshold change, and no direct move of `van` out of the SP bucket · frozen tree: `(1)-a CLOSED / (1)-b OPEN / Stage-2→runtime OPEN / ADJ-VAN01-01 separate DR candidate` — **see decision log) — **Prior (2026-10-06):** (**VAN-01 IDENTITY INPUT-CHAIN DIAGNOSIS EXECUTED — queue step ①-a of the principal ruling, diagnosis-only scope: `van` exists (144×, independently re-derived from the parquet source of record — 8 base segments × 18 singers; corpus token inventory 59 = frozen 58 + `van`, the ONLY token outside the vocab) and the four paths DISAGREE (encoders → silent SP bucket / train-free geometry `van→e` at `verify_b_b04.py:83` = CURRENT BEHAVIOR / real-geometry planner skips `van` → REST + qg=0 / renderer has always known `van` as an open final, openness 1.0) → classification `IDENTITY-INPUT CONTRACT VIOLATION / OPEN`; it entered the Stage-2 training flow (3,544-utterance merged corpus incl. the 144 rows) but NOT the shipping runtime (joint graph has no phoneme path); SP = pause AND rest posture AND (as used) the unknown bucket — not true silence; idx_map 56/58 index mismatches but unused at runtime = latent conflict, regeneration stays queue item ①-b; adjacent defect `ADJ-VAN01-01` (encoder-2 frame-zip misalignment: 3,204/3,240 rows, 37.51% all-zero frames) registered for a separate DR, NOT fixed here; evidence `DSS_project/van01_token_chain_out.json` 14/14 PASS; report `docs/reports/DSS_VAN01_Identity_Input_Chain_Diagnosis_2026-10-06.md` with the 59-row per-token/per-path mapping table; queue step ② (coverage-scheme ruling) now unblocked; no PHN_DIM / renderer / Layer-6 threshold / mapping change** — see decision log) — **Prior (2026-10-06):** (**PRINCIPAL RULING ON REV 2 RECEIVED AND ADOPTED IN FULL — the ruling (`docs/rulings/Principal_Ruling_Rev2_Execution_Order_2026-10-06.md`) confirms the Rev 2 addendum's direction but separates external-specification gaps / actual code defects / architectural contract conflicts, and completing an audit does NOT authorize frozen-component changes: no PHN_DIM expansion, no renderer modification, no Layer-6 threshold adjustment this round; decision queue registered = ① VAN-01 van input-chain diagnosis (independent; sample list from official OpenCPOP annotations, per-token per-path mapping table as acceptance) + idx_map seam consistency verification (parallel; regenerate from frozen vocabulary, diff report, consistency tests before any Stage-2 seam) → ② coverage-scheme ruling (van slot / corpus-side remap with no-systematic-merge proof / explicit auditable fallback) → ③ minimal fixes + FE-AE-01-template regression → ④ machine localization (per-dimension H decomposition, target AND foil sides) & N≥5 panel in parallel → ⑤ unfreeze review; all premises re-verified against shipped code at `430e43c` (silent SP default `stg2_cloud_prep.py:78`, alphabetical-vs-initials-first idx_map conflict, seam REGISTERED_NOT_APPLIED, FE-AE-01 gate PASS); Rev 2 deviations classified per the ruling's three-category table (defect/simplification/theoretical-only); disposition: `docs/reports/DSS_Rev2_Principal_Ruling_Disposition_2026-10-06.md`; zero decision changes beyond the ruling itself** — see decision log) — **Prior (2026-10-06):** (**EXTERNAL KNOWLEDGE AUDIT REV 2 — post-FE-AE-01 addendum to the executed audit (`docs/reports/DSS_External_Knowledge_Audit_2026-10-06.md` §VI): (i) rows G/H/M re-verified against shipped code — Rev 1 overstated standardness: radiation is a frequency-independent scalar 0.05·p+ where Klatt-1980 standard is velocity first-difference; closure is a 0.3 cm² fricative-scale clamp (true occlusion inexpressible; pressure-state transmission t=1+r→2 = the FE-AE-01 physics core); losses uniform scalar vs literature frequency-dependent; v6 LF is an Ra/Re/Rk LF-flavored variant, not canonical 4-param LF; (ii) FE-AE-01 defect absorbed — closure-radiation failure = the standard treatment's predicted failure mode (Klatt 1980 source gating; Stevens 1998 no oral radiation during closure; Westbury 1983 voicing decay; Birkholz/Maeda tie excitation to closure state), remediation = literature-standard fix; stop-closure rendering moves Bucket 3 → Buckets 1/2; (iii) new inventory-side domains N–P web-verified — OpenCPOP official mapping includes van (üan, standard final; 144 corpus occurrences) ⇒ **van coverage hole registered** (one-hot silently maps van→SP while geometry path maps van→e; owner decision required, PHN_DIM=58 frozen) + **idx_map ordering hazard registered** (seam contract initials-first vs frozen vocab alphabetical) + MFA-Mandarin = IPA+Chao-tone not pinyin (doc correction); tone-stripping and one-hot→embedding conditioning = OpenCPOP/DiffSinger/FastSpeech standard practice; assessment-only, zero gate/bar/contract changes, all owner decisions registered not executed** — see decision log) — **Prior (2026-10-06):** (**FE-AE-01 EXECUTED — renderer Freeze-Exception amplitude-envelope remediation: closure-source attenuation in `build_cv_trajectory` (ONSET_SOURCE_GAIN 0.005 + 48 ms log-linear release ramp) via the single FE-AE-01 KLRenderer seam; machine gate PASS 10/10 (closure was the global envelope peak, body suppressed ~26 dB → now body-dominant, formants/F0/duration unchanged by direct ON-vs-OFF measurement, EVENT_GAIN invariance recorded, EVENT_GAIN value untouched); six-gate regression clean (ep15 NO-GO unchanged, pre-existing Perception pending); Layer-6 ABX stimuli rebuilt from the remediated runtime seed 20261022; all prior listening evidence labeled Historical Evidence — Pre-Amplitude-Envelope-Remediation; EP-15 blocker unchanged** — see decision log) — **Prior (2026-10-06):** (**EXTERNAL KNOWLEDGE AUDIT EXECUTED — the standing candidate-work item from the literature-review disposition is CLOSED: `docs/reports/DSS_External_Knowledge_Audit_2026-10-06.md` delivers the A–F tracking table extended to all identity/rendering knowledge domains (A–M), every maturity-map row re-anchored to verified citations, and the master three-way classification (long-established externally / verified-in-house / genuinely-new DSS questions); assessment-only, zero decision changes, EP-15 blocker unchanged** — see decision log) — **Prior (2026-10-06):** (**EXTERNAL-LITERATURE REVIEW DISPOSITIONED — ALREADY INCORPORATED: the received analysis matches the registered a19 root-cause report near-verbatim and its consequences are largely executed (IdentitySet richer-identity frozen · 19→44 in-house falsified · provenance answered by construction · normative closed loop executed 0.9827); one standing item = external-knowledge audit A–F tracking table, registered as candidate next work pending owner decision; zero decision changes** — see decision log) — **Prior (2026-10-05):** (**C3_new DEFINITION AUDIT EXECUTED — the seven-question audit answers: the sole EP-15 blocker is NOT currently actionable as instantiated** (bar 0.8 carried-not-calibrated under the new semantic; instrument ceiling 0.75 < bar; re-listen must not run against C3_new-as-is; AX re-anchor or calibration DR are the registered options; renderer/identity freeze untouched) — see decision log) — **Prior (2026-10-05):** (**THIRD-PARTY EP-15 ASSESSMENT DISPOSITIONED — FULLY ALIGNED, zero decision changes; independent confirmation of the renderer-FROZEN ruling; registered as the demand source for the C3_new definition audit** — see decision log) — **Prior (2026-10-05):** (**AMENDMENT 2 RULED AND EXECUTED — EP-15 Renderer GO under amended numerical tolerance (0.010→0.020 dB, formal principal ruling, disposition table in gate); Perception NO-GO sole blocker, FINAL NO-GO preserved** — see decision log) — **Prior (2026-10-05):** (**ROADMAP: RENDERER REALIZATION ITERATION REGISTERED — AX directional result ACCEPTED; first lever = GEOMETRY-VALUE RE-DERIVATION; EP-15 Perception close via C3_new re-listen after the iteration** — see decision log; DIRECTION registration, not started work) — **Prior (2026-10-05):** (**19→44 F2 attribution EXECUTED — compression NOT representational · real-CV-syllable @120 package READY_FOR_HUMAN_LISTENING · G1-C C1–C8 syllable suite PASS** — see decision log; follows the ROADMAP REORDER + syllable-level gate-semantics DR registered earlier the same day) — **Prior (2026-10-05):** (**EP-15 Identity layer UNLOCKED — d_id registered + real PRODUCTION_EVIDENCE bundle; Identity GO, FINAL NO-GO unchanged** — see decision log) — **Prior (2026-10-05):** (**credibility audit SS12 EXECUTED + full-coverage repairs R1–R10** — see decision log; FINAL NO-GO unchanged) — **Prior (2026-10-04):** (**MILESTONE: product-thread fold-in committed `417729a`** — D-RTF **CLOSED_ALL_MET** B1–B6 (B5 GPU L2 **0.0422 ≤ 0.05**, ORT CUDA EP) · G1-C matched-stimulus program: HPS octave defect found → old which-real **INVALID_CONFOUNDED**, rebuilt c3_re **0.4** / c3_120 **0.8** · RRC-1 β\*=−1.0 → Case B human C3 rrc1_nat **0.6** / rrc1_120 **0.0** ⇒ **spectral repair ≠ perceptual closure** · which-real = **REALISM_TASK** (0.4/0.6/0.0/0.8 preserved, bar 0.8 unmoved) · production = **C3_new** articulation ≥0.8 — sheet READY, human listen OPEN · RQD + HF R0–R3 attribution: renderer too dark (source + tube transfer, not radiation) · SING-2 WAIT · ABI NOT FROZEN.) — **Prior (2026-10-03):** (**MILESTONE: executable + runtime + singing architecture frozen** — PCA-3 **8/8** · PCA-R **12/12** · G1-C v2 **385 PASS / 120 FAIL** · F0 **80–700 Hz** · hierarchical singing realization **ADOPTED** (V3§14/V4§12). Pulse-render bug fixed (continuous 44.1 kHz).) — **D3 3-layer record frozen: Rep≠Renderer≠Observable** — `docs/reports/D3-R0_EXISTENCE_REPORT.md`. Pipeline + observable-regime boundaries CLOSED. Structured J local ≈0 (finite map effect). **D3-R2 HOLD** until renderer-independent identity contract. Continuous LOCKED.) — `pcf30_jac_spectrum_out.json`. J_R 2–5×, J_h~0 on noise. /a/ spectrum n·F0 only; geo_ref sole a_max. D3-R2 HOLD.) — `pcf29_r03_out.json` g_i_post −8.3→−8.1 whole path; control +189 flat. Pipeline definition satisfied. D3-R2 HOLD.) — `pcf28_obs_220_out.json`. Soft centroid a602 vs peaks 322 clustered; control 120 agrees. Instrument split, not infeasibility. D3-R2 HOLD.) — `pcf27_nsf_boundary_out.json`. Control α=0 post dAi 209 PASS. Pipeline boundary not R2Head. D3-R2 HOLD.) — L1 8/8 · L2 7/8 · L3 6/8. Not production feasible. **No capacity mandate; D3-R2 HOLD.** Next: NSF boundary 300/α0.1 + observable 220 P1.3↔A5. Continuous LOCKED.) — `docs/reports/D3-R0_EXISTENCE_REPORT.md` + `pcf26_d3r01_r02_out.json`. 6 baseline + 2 constructive witnesses; NSF break 300/α0.1. Q7 production NOT proven. D3-R2 HOLD. Continuous LOCKED.) — `pcf25_d3r0_out.json` constructive existence; grade PARTIAL (audio). ε*=0 often (m0 feasible). Continuous LOCKED.) — `pcf24_d3r2_out.json`: C1 M2 2.648 PASS + A5 identity PASS. C0 identity-only; C2 fidelity-only. Capacity was a bottleneck. Peak loss λ10 fixed. C1 = freeze candidate. Continuous LOCKED.) — continuous-F0 DEV s11/s25 did not fix worst-F0 (4.9/5.9 vs bar 8). research-only scope. Continuous LOCKED. D3 track separate/open.) — dual failure: too weak → B2-3 FAIL; too strong (s12) → B1 FAIL. Magnitude ≠ acceptance. Next: continuous-F0 / speaker×F0 / research-only scope. Bars frozen; Continuous LOCKED.) — `pcf22_b2r1_out.json`: 2-bin f0cond does not fix B2-3; s12 large effect **breaks B1**. Bars unchanged. Continuous LOCKED.) — `pcf21_p3b_b2_v1_out.json` bars frozen first. B1 PASS; B2-2 non-loudness OK; B2-3 binding (worst-F0 4–6 Hz vs bar 8; s10 unstable). No bar retune. Continuous LOCKED.) — `pcf20_p3b_b2_out.json`: s11 offset 23.6/env 0.153; s14 holdout 12.1/0.115; loudness_only 0; F1-offset std noisy on i/a. Need more speakers + repeatability floor.) — no further λ tuning. Trade-off is **under current capacity** (not theoretical). D3-P1: losses must constrain resonance-peak identity on independent chain. Expressivity research (capacity→data→architecture) next if renderer work continues. State: D3 CONFIRMED · D3-R1 CLOSED/NO PARETO · P3-B contract · Continuous LOCKED.) — `pcf19_d3r1_out.json` pre-registered λ 2.5–20. Identity only @λ=10 (M2 2.687 abort); fidelity only @λ≤5 (identity FAIL). Design principle holds; capacity boundary registered.) — freeze-grade: research arm CLOSED-informative. Design principle: losses must constrain resonance peaks not only centroids. D3-R1 λ sweep next (pre-registered).) — `pcf18_d3_out.json`: peak arm a688>i424>u396 **F1_a_max PASS** vs centroid 318/477/469 FAIL. Peak M2 2.679 marginal abort. Not P1.3/promoted. Continuous LOCKED.) — freeze record §10. ITC-v2 = objective trade-off failure (G2), not “too weak.” P3-B contract ≠ GO. Listening independent of ITC/P4-B. Continuous LOCKED.) — `docs/design/P3-B_Production_Contract_v1.md` (B1 IG-3 inherit / B2 target-side effect excl. loudness·tilt·F0·noise / B3 speaker holdout). ITC-v2 NOT promoted. 9 research wavs `pcf17_*`. Continuous LOCKED. Prior ITC-v2) — `pcf16_itc_v2_out.json` fresh holdout 96 cells (cosine/asym/plateau T=96). G1 96/96; G2 64/96; low-conf 1179. v1 frozen. Continuous LOCKED. Prior class-3 diag) — `pcf15_class3_out.json`: geometry smooth; assignment forced (cost≥80) at jump sites; not genuine class-3; not reclassified class-4. ITC v1 frozen. Prior ITC v1) — `docs/design/P4-B-ITC_v1.md` + `pcf14_p4b_itc_out.json`. Not P1.3 replacement; continuous LOCKED; P3-B DEFERRED. Re-score: a→i@220 EXPLAINED; P4-B OPEN on 2 class-3 cells @120. Prior holdout) — `pcf13_holdout_out.json`: 4 pairs×3 shapes×4 F0×2α; 0 tracking failures; endpoints+geometry 96/96. Report-only; **not promoted** to P4-B instrument. Continuous LOCKED. Prior P4-C v0) — `pcf12_p4c_out.json`: i→u 4/4 P4-C PASS (F2+mel); a→i C2 fail on mode hops. F1_mode_track diagnoses **estimator mode-switch instability** at 220. Tracked F1 ≠ P1.3 replacement. Prior P4-02) — `pcf11_p4c_out.json`: i→u F1 span 17–28 Hz but F2 72–170 + mel EP 11–13 (transition real); a→i F1 187–236 + hops 3 @220 (Case A). No new thresholds. P1.3 not replaced. Prior P4-01) — `pcf10_p4b_out.json`: N=65 dense a→i@220, geometry smooth, F1 oscillates 650↔450 (jumps ±160). Do not smooth trajectory. P4-A CLOSED; P4 continuous LOCKED. Next P4-02 F2/mel-arc or dual-mode F1. Prior P4) — `pcf9_p4_out.json`: a→i@120 smooth 654→471 (jump≤60); **a→i@220 mid-path jump ~178 Hz**; i→u continuous but F1-flat (490≈462). P3-B DEFERRED research evidence. Prior P3) — `pcf8_p3_out.json`: singer-11 personal components × a/i/u × F0{120,220,300,385} × α{0,0.1}. IG-3 (P1.3) 24/24 R2 + 8/8 R1, zero ABORT. Personalization mel L1 0.058–0.795 vs canonical. `/a/-only` isolation kept. **production unlock NO.** Prior P1.3) — `pcf7d_p13_out.json`: register-safe IG-3 (soft-centroid F1, harmonic peaks demoted; **thresholds unchanged**). @220 old 322/338/328 → new 568/548/549 (R1+R2 PASS). All F0{120,220,300,385}×α{0,0.1} PASS. Not a threshold rescue (P1.2 already showed identity in mel+NSF). **P1 Identity Contract CLOSED** → P3 guarded pilot eligible. Prior P1.2) — `pcf7c_p12_out.json`: @220 NSF soft-centroid F1 **a 660 > i/u 440 (PASS)**; mel centroid also PASS; prod `env_formants` peaks FAIL (322/338/328); 2·F0 floor still FAIL (all 572). Identity is in the audio; peak extractor is register-unsafe. Do not change geometry/NSF. Next: harmonic-aware acceptance instrument + re-run IG-3. Prior P1.1) — `pcf7b_p11_out.json`: L1 physics F1_a_max True (spread 144) · L2 phys-mel True (210) · **L3 NSF+env_formants collapse (spread 16)**. Control 120 all-True. **Do NOT touch path ⑥ geometry.** G4-A/B split frozen; P3 GUARDED-PILOT-ELIGIBLE (220 excluded, IG-3 mandatory). Prior P2 G4) — `pcf7_out.json`: swap Component-/a/→/e/ geometry; **/i/ /u/ bit-identical** (ΔF1=0, mel L1=0.0) at all F0×α. /a/ moves on mel (0.33–1.18). P1 F0 matrix: IG-3 PASS 120/300/385, **FAIL 220** (F1 clustered) — basin not F0-uniform. Componentization HOLD on isolation. Prior P0–P5 route) — D3 deferred as parallel research. Route: P0 D0–D2 CLOSED → P1 Component Identity Contract (F0 matrix) → **P2 replace /a/ only, /i/u unchanged** → P3 1-speaker guarded personalization → P4 two-phoneme/continuous → P5 D3. Identity must not be purchased by speaker adaptation. Prior D0–D2 close) — freeze §9: Physics carries F1; residual erodes with cliff (observed α≤0.1); IG-3 per-register ABORT stops it (matrix 4/4). **A12 0.3 = engineering budget only; identity budget = IG-3 survivors.** IG-3 judges only (FAIL→ABORT). Status: F1 CLOSED · F2 instrument-limited FAIL · ZW-V1 NOT CLAIMED · PCF-6 LOCKED · D3 DEFERRED. Neural rendering has no unconditional identity authority. Prior D2) — `pcf5_d2_out.json`: per-register hard gate (R1 F1(a) max + R2 F1 basin ±200 Hz). α 0.0/0.1 EMIT; 0.2/0.3 ABORT. α=0.3@120 alone would false-PASS; arm ABORTS on 385. A12 0.3 = engineering budget only; identity budget = IG-3 survivors (α≤0.1). Acceptance owns truth. Arch D = executable control system. Prior D1/D0) — `pcf5_d1_out.json`: α=0 matches D0 (PASS both); **α=0.1 PASS**; **α=0.2 FAIL both**; α=0.3 mixed. Safe band α≤0.1. IG-3 post-render ABORT now mandatory. F2_order still FAIL. Next D2. Prior D0/A5 ruling) — `pcf5_d0_out.json`: geo-lib a44→KL→NSF→env_formants. F0=120 F1 a/i/u **715/480/598** (F1_a_max PASS); F0=385 **480/426/426** PASS. vs A2 neural NSF (312/475/469 FAIL). F2_order still FAIL (instrument cluster). Next D1 = phys + A12 neural residual. Prior A5 ruling) — freeze record §8: *Component owns identity. Renderer owns realization. Acceptance owns truth.* Optimization proxy ≠ physical observable ≠ perceptual acceptance (project-wide). A2 rejected as production; peak-aware loss kept as low-priority research; PCF-6 LOCKED (causal attribution). Next: D0 Physical→NSF → D1 +residual → D2 +IG-3 → D3 +peak-loss. Prior A5 FAIL) — `pcf4_a2_zwv1_indep_out.json`: ZW-V1 env_formants on NSF audio from A2 (λ=10) R2Head **FAIL** (F0=120: a 312/740 · i 475/627 · u 469/639). Root cause: IG-1 optimizes windowed soft centroid (near geo-lib targets) but envelope has no matching local maxima (mel peaks a212/i241/u299). **A2 NOT production-accepted.** Identity does not survive independent ZW-V1. **Standing architecture D** (identity on geometry/physics PASS; neural = texture + IG ABORT). PCF-6 locked. Optional research: peak-matched formant loss (deprioritized). Prior A2/PCF-3/Branch A) — `DSS_project/pcf3b_r2_ig1_out.json`: single-factor vs PCF-3 R2, λ_form=25 REC-K2 soft-centroid. **IG-1 instrument: F1_a_max PASS** (centroids a 642.5/644.6 · i 498/490 · u 476/462 — F1 almost on geo-lib targets); F2 order FAIL (i excellent; a short; u high); peak-picker M1 still FAIL (A5); **M2 ABORT 2.797>2.658** (contrast cost). R2 sensitivity is steerable for F1. Next: A2 λ rebalance / D identity-on-geometry / C IG-2. C1(a) still forbidden. Prior PCF-3) — `DSS_project/pcf3_pilot_out.json`: R0/R1/R2 same data/budget/loss/geo-lib targets, 30 ep CPU, speaker-disjoint holdout. **M2 PASS all arms** (2.477/2.476/2.513 ≤ 2.658); **M1 G1-B FAIL all arms** (F1-a-max + F2-order not met); M4: only R2 shows a44 sensitivity (peaks move) but identity order wrong; mel Δ a–i ~0.07 (R0/R1) vs ~0.33–0.48 (R2). Identity does not survive pure-L1 realization — personalization stays deferred; branch A–D registered. Prior PCF-1/2) — `DSS_project/pcf1_canonical_phonemes.json` + `pcf1_canonical_freeze_out.json`: geo-lib packaged as identity authority for /a i u e o/ (CoreArtic → estimator_only); G1-B pairwise inventory **10/10 PASS** (≥80 Hz); ZW-V1 library directions d1+d2 true on authority targets; 6 KL physics-path samples `pcf1_canon_{a,i,u}_f0{120,385}.wav`; KL envelope probe PARTIAL (F1-a-max holds; F2-order instrument-limited on raw KL — does not redefine identity). Next: PCF-3 narrow renderer pilot.) · Prior 2026-10-02 (**PHONEME COMPONENT ARCHITECTURE FREEZE + EXECUTION RESET** — `docs/reports/DSS_Phoneme_Component_Architecture_Freeze_and_Execution_Reset.md`: third-party review of the componentization plan dispositioned ADOPT-WITH-FREEZE/RESET; contracts frozen (geo-lib identity authority, context permission model, IG-* identity-guard interface, C1→Realization Quality Track, G1-A/B/C); execution reset to PCF-0…7 (narrow canonical renderer pilot before personalization); C1 record dates corrected 2026-10-03→2026-10-02 (pre-label fix).) · Prior 2026-10-02 (**C1 RECIPE DECISION + REVISED ROUTE ADOPTED, Phase 0 closed** — `docs/reports/DSS_C1_Recipe_Decision_Record.md`: central-tendency terminology repair, REC-* recipe mutex (REC-K2 formant-target pull ↔ C1b; C1a gated + ABX), V1-VOWEL-INVENTORY registered (closed CN/HK inventory coverage — not open-set generalization), third-party review dispositions + amendments A1–A5; Phase 1 = `dA9_r2v4_train.py`.) · Prior 2026-09-30 (**D-A9 HEAD-TO-HEAD COMPLETE: DSS-hybrid side built (render chain + shared NSF vocoder), objective rounds + perceptual round-2 executed — DDSP-SVC sweeps 3/3 similarity AND naturalness (5/5 vs 2/5 per clip, zero ties); DSS-v2 (render-paired L4) halved the spectral gap (LSD 37.4→18.9 dB, folded F0 r 0.94). Menu (a) capacity push EXECUTED and EXHAUSTED: L4-v3 (9.3M U-Net, native mel128, GPU) improved every objective metric (raw F0 r 0.84, correct-octave 97.5%, holdout mel L1 4.36) yet perceptual rating UNCHANGED (3/3+3/3 to DDSP, 5/5 vs 2/5, identical to round 2) — mel-L1 does not convert to naturalness; structural ceiling confirmed two ways (A12 ≤30% residual cap + two-capacity mel-delta falsification). FINAL VERDICT DATA COMPLETE (`0af6f69`/`6f20731`): round-8 sweep -> principal verdict gain1.4+smooth3; final blind A/B — DDSP still 3/3+3/3, DSS-final naturalness **3.67/5** (3/4/4, from 2.0 at rounds 2–3), gap 1.33; word intelligibility 0 → 8 → **13 words** cumulative with ZERO word-level samples (phoneme combination through articulation physics — the differentiator demonstrated). Automatic adoption trigger NOT MET (naturalness lost every round BUT geometry holds and the intelligibility gain came entirely from the control side); standing decision (b)/(c) passes to the principal with the honest package (numeric convergence != perceptual parity — REGISTERED; hand-set schedule constants; G1/G2/G3 production paths). §3m ADDENDUM (Mandarin-native probes): OpenSinger tests exposed two timeline-interpretation bugs (10ms onsets; per-syllable SPs muting 59% — both fixed, both G1 instances) and drew the generalization boundary: multi-singer L4-v6 (58 spk, 1 utt each) does NOT generalize — intelligibility is PER-VOICE learned envelope correction (in-domain L4 compensates the chain cap; physics chain alone carries no vowel identity for any voice); D-A9 capability statement finalized: per-voice data → intelligible (13 words, 3.67/5), cross-voice zero-shot OPEN. Record §3f–3m; full verification report: `docs/reports/DSS_DA9_HeadToHead_Verification_Report.md`; architecture diagram rev: `Diagrams_and_Visuals/DSS_Complete_Architecture_Diagram_v4.1_D-A1.svg`; checklist D-A9 rows + execution log; per-voice ruling `6b09e16`.** ZW review submission: `docs/reports/DSS_ZW_Review_Submission_Manifest.md` (manifest + briefing; three-backend arbitration closed — root cause = CoreArtic conditional-mean targets + renderer averaging-collapse at v0 scale; R2-v2 levers registered). (blind A/B: converted 4.17/5 vs real 4.83/5 naturalness, discrimination 5/6 n.s., converted beat the real once — `ddsp_ab_listen_out.json`; near-real at 106-clip scale; D-A9 ruling OPEN pending the DSS-hybrid side) — RectifiedFlow/ContentVec/RMVPE/NSF-HiFiGAN trained on the B-b-06 106-clip corpus (GPU, 0.287→0.134), 3 held-out val clips converted; F0 r 0.9575 · mel-LSD 6.62 dB · MCD 4.98 dB = working-SVC range (`verify_ddsp_ab.py` → `ddsp_ab_out.json`); perceptual blind A/B = registered decider PENDING principal (`ddsp_ab_listen.html`). Record: shift decision §3d.) **ARCHITECTURE SHIFT ADOPTED as direction — Physics-Constrained, Reference-Grounded, Neural Completion** (`DSS_Architecture_Shift_Decision_Record.md`, verification `third_party_review_verification.json` `e7b8217`): V1 non-uniqueness — library leave-one-out 24% (A19) = 24% (formants), chance 14%, scatter/centroid 0.59 (weakly-determined); **V2 DECISIVE — same-final reference-library candidates + physics selection beat the trained point model 12.57 → 6.13 dB (−51%; even unselected median 10.45 beats the point regressor — the conditional-mean pathology quantified)**; KL repair bounded by R1 hard-stop; KAN repositioned to proposal/constraint head; 4-way architecture arbitration registered as the decider. DEF-01 wording finalized: failure LOCUS localized, mechanism unresolved.) **arb4 VERDICT (three rounds): hybrid CONFIRMED** — machine D 5.86 dB best w/ geometry validity · real-similarity D 79% of ceiling (only generative arm close) · perceptual D 10/12 wins, 2.08 vs 1.17 /5 (absolute levels low: trained L4 completion required). Status D-A1: adopted-as-direction → VALIDATED.) **Prior:** 2026-09-30 (**Perceptual phase opened + RENDER-CHAIN-DEF-01 diagnosed to formulation level**: human listening baseline arm-2 renders 0/6 (all collapse toward /a/), prior 2/6, real 3/6 — the render chain does not yet carry vowel identity audibly; defect chain localized: low-F1 resonances die in the render (two-stage LF source −7.2 dB + waveguide −8.1 dB, budget ≈ −15 dB closes), waveguide IR F1 shifted 229–250 → 279 Hz with ~30 dB relative deficit, THREE parameter suspects falsified (α/r_lip/A_glottis sweeps), remaining hypothesis = FORMULATION discrepancy (chain ideal-flow-source vs waveguide finite-impedance glottis) with registered arbiter (FDTD-with-Zg) + theory-layer caveat (1-D plane-wave at 0.3 cm² constrictions). Also: D-LEN RESOLVED (aa/a PERCEIVABLE 24/24, quality-carried) · D-REG RESOLVED (5-point curves non-monotonic → register-binned tone table) · path-⑦ scaffold instrument-fail honestly recorded (37% real-vs-real) · B-b-06 COMPLETE (coverage 19/19 onsets + 45 finals, 6D 106 clips, G2 deferred/hardware-gated). Report: docs/reports/DSS_Stage2_PerceptualPhase_DEF01_Report.md. **DEF-01 ARBITER RESULT (addendum): formulation hypothesis FALSIFIED** — FDTD with the waveguide's own Zg (8.3e7) keeps the /u/ F1 dominance (230 Hz, +4.4 dB ≈ rigid), so the chain's ideal-flow assumption is NOT the artifact: the KL waveguide implementation carries a genuine low-frequency defect; fix locus REVISED after the convergence matrix (`516961a`): waveguide N-refinement converges to F1=286 weak; chain to 255 dominant; FDTD to 235 — **model-form divergence on sharp multi-step constrictions, 'implementation defect' WITHDRAWN** (waveguide passed the 2-segment analytic validation to ±1 Hz; loss-off falsified wall-loss). Resolution path: **physics-motivated profile smoothing** for rendering (real tracts are smooth). Third-party review decisions adopted (2026-09-30): stage semantics = Stage-2 Geometry CLOSED · Stage-2 Renderer BLOCKED (DEF-01) · Stage-2 Perceptual OPEN · Full Route-B NOT READY; DEF-01 wording = localized to the KL implementation/lattice path (specific defect not yet identified); DEF-01-KL-AUDIT five unit tests + minimal repro package are the next step; KAN/geometry optimization PAUSED (causal bottleneck).)** **Prior:** 2026-09-30 (**Stage-2 physics gate P-c FAIL = first-class finding**: LOCAL L3+FDTD re-verification of held-out predictions (`verify_stg2_physics.py`, 108 frames / 10 holdout singers): P-a A16-B 100% · P-b L3 stable 100% · **P-c FAIL — pred-vs-ref FDTD band-LSD 11.03 dB vs the terminated 3-archetype prior's 7.62 dB** (render-floor 0.4 cm² projection eliminates the 87/108 FDTD divergences; a44 range hugged the A16-B edges). Diagnosis: control-space L1 success ≠ acoustic success — non-unique control targets + conditional-mean regression land acoustically off (same root as the main-line G3 formant-space lesson). D5 singer-independence verdict UNAFFECTED (relative statement). Stage-2 close BLOCKED on the acoustic-loss redesign decision (differentiable-chain formant loss / articulator-param target). **Prior:** 2026-09-30 (**D5/R-B3 RESOLVED — singer-independence CONFIRMED**: Stage-2 learned core trained on the merged REAL-geometry corpus (3,544 utts / 94 singers / 33 finals, qg-weighted) on a rented RTX 3080 Ti; **stratified 10-speaker holdout (pre-registered `stg2_d5_holdout.json`, mean-trained-embedding protocol) matches TRAIN accuracy** — holdout qg-L1 0.00384 vs train 0.00393 (ratio 0.98, no generalization gap; raw L1 0.00734, determinism+finite PASS, neg-control recorded) → the shared phoneme→geometry core transfers to unseen singers; per-singer adaptation = B-b-05. 7 MB cloud package (physics stays local) vs V4.1-B1's 54 GB. Evidence `gate_holdout.json` + `stg2_core.pt` (506 KB). Remaining for Stage-2 close: LOCAL L3+FDTD re-verification of held-out predictions. Criteria §11e.7.) **Prior:** 2026-09-29 (Stage-2 REAL-geometry **FULL + OpenSinger chain complete**: OpenCPOP full build 3,240 utts / **23,883 windows / 33 finals** / 23.9 h / 0 errors → full-tier gate **7/8** (sole fail = G2 `vn` shortfall, n=1 window/1 singer); **OpenSinger MFA pilot** (SOFA alignment, 76 speakers × top-4) 304 utts / **5,009 windows / 33 finals** / 5.7 h / 0 errors → **8/8 PASS** (G3 18/21 + dirs 4/4; G4 6.05 ≤ 6.14 floor-relative); `vn` fixed **in merge** (OS: 20 windows / 7 singers) → merged corpus 94 singers / 28,892 windows = the Stage-2 training target; D5/R-B3 singer-independence test upgraded 18 → 94 speakers. Criteria §11e.7.) **Prior:** 2026-09-27 (Route-B improvement path ①+⑤ — **Stage-2 REAL-geometry re-target PILOT: 8/8 ALL PASS** (`verify_stg2_real_geo.py` / `stg2_real_geo_out.json`) [SS12 note 2026-10-05: original pilot evidence file was overwritten by the 2026-09-29 full-tier rerun; the 8/8 claim is not reproducible from committed evidence (committed stg2_real_geo_out.json = full-tier 7/8, sole fail G2). Live status per 09-29 entry stands.]: real OpenCPOP audio → per-window median LPC(18) formants → 10-D articulator search on the validated Webster chain (areas physiologically bounded by construction) → unclipped 19-node contract controls with **per-frame confidence q_g** (guidance §3 `(A19, confidence)`) + **nasal_weight(t)** D6 extension (path ② data-side); 360 utts × 18 singers = 2,829 windows / 24 finals / 0 errors; G0b canonical recovery a 0.0 / i 0.0 / u 3.3%; G3 singer-centroid separation 14/15 + directions 4/4 (/e/|/o/ honestly not separable — high-f0 LPC F2 noise, same root as CAN-NEG-02); G4 FDTD cross-check machinery-floor-relative 5.77 ≤ 6.14 dB; **key negative finding (first-class): absolute envelope matching of real audio is ILL-POSED** (chain-realizable targets fit 0.7-3.3 dB, every real/LPC envelope stalls 6-10 dB — the ~5 dB model-family gap behind B1's convention) → only formant POSITIONS matched; `train_stg2_core.py` re-targeted to qg-weighted loss (smoke PASS). Remaining Stage-2: full 3,240-utt build (~8-10 h, resumable) → suite at `--tier full` → cloud GPU training → `gate_stg2_holdout` D5/R-B3 verdict. Criteria §11e.7.) **Prior:** 2026-09-25/26 (Cantonese-Exclusive Physics Branch — **Tier-1 machinery close = engineering MVP GO (2026-09-25)**: MVP 6/7 (sole fail MVP-5 withdrawn) + registered negatives CAN-NEG-01/02/03; Phase0 4/4 · E0 G-CAN-01 6/6 · A0 G-CAN-02/03 structural 6/6 · B0 G-CAN-04/05 (G-CAN-06 WITHDRAWN, duration mechanism FALSIFIED) · CAN-TRACK-D 8/8 ALL_PASS (57 Lexis items + 7 pinjam × 3 = 21 user takes; CAN-056 byte-copy defect found post-gate and genuinely re-recorded; gate hardened: filename-jyutping validation + D8 cross-item SHA-256 duplicate check) — machinery scope only, physiology/decoupling/singing/perception OPEN; Tier-2 opened with **D0-pilot FAIL (CAN-NEG-02)** + T2-02 WITHDRAWN (CAN-NEG-03), T2-01/03/04 BLOCKED on user recordings; Tier-3 parked. Authority: docs/reports/DSS_Cantonese_Tier1_MVP_Report.md + docs/design/DSS_Cantonese_Branch_Index.md + criteria §11f. **Repo note (2026-09-26):** cantonese-physics-branch ff-merged into master (zero divergence/conflicts; 60 added files + .gitignore +2, zero Mandarin engine edits) — main line proceeds on master, Cantonese Tier-2 continues on the branch (can_* files only).) **Prior:** 2026-09-24 (Route-B path ③ — **P3-H2 deep GO/NO-GO = GO**: round-1 NO-GO (H2.1 OUTSIDE + H2.2 event-solo) remediated via **H2_CAL** (`RENDER_TAG=h2_v2`) → machine **10/10** (H2.1 both INSIDE · H2.2 event causal + geometry event-off 6/12 · H2.3 high-F0 clean) + **H2.4 human pilot 10/12 = 83.3% PASS_PILOT** (`p3_h2_h24_human_out.json`, single listener); corpus-scale consonant planning unblocked; still NOT full Mandarin intelligibility / inventory / Path ⑦. Authority: `docs/reports/DSS_V4.2-BB-C_P3H2_RealCorpus_Perceptual_GO_NOGO_Report.md` + `DSS_project/p3_h2_go_nogo.json`). **Prior:** 2026-09-23 (Route-B / V4.2-B-b — **BB-C1/C1b/C2 P3-H1 event-source feasibility chain ALL PASS → GO (machine gates)**: consonants via gesture + localised aperiodic event source, 6/6 • 12/12 • 9/9; **P3-H1 perceptual defect-fix** — clean modal glottal (noise_bias −6), EVENT_GAIN 3e-4, config-F0 threading, G2d recalibrated; demos re-rendered 0/90 clipped; see decision-log bullets below). **Prior:** 2026-09-22 (**lyrics main path ADOPTED**: B-b-02 SP-Q four-layer gate **B-b arm 6/6 PASS / B-a arm FALSIFIED at capacity**; B-b-03 trained-free causality chain **2/2 × 16 gates**; B-b-04 Stage-1 train-free V1 core **PASS 8/8** through the mandatory 19→44→L3 chain + independent Webster FDTD (LSD ≤ 2.042 dB) with **D6 frozen + D7 locked**; lyric-sample demonstrator 6/6 finite+deterministic. **B-b-04 Stage-2 TERMINATED + RE-TARGETED (2026-09-22)** — zero-GPU seams locked (`PHN_DIM = 58`; the ONLY Stage-2 code edit is the conditioning seam `m6_flowmatch.py:334`; geometry 19→44 + L3 family unchanged) but the corpus build (target = the 3-archetype prior) was **terminated**; Stage-2 is re-targeted to real geometry per `docs/architecture/DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics.md`. The no-phoneme V4.2-C2 full-GPU lyric route is SUSPENDED. Authority: docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md rev 2.11 + the three B-b reports + the improvement guidance) · **Prior:** 2026-09-17 (V4.2-C1 joint compute graph CODE+GATE-DONE, gate suite 28/28 ALL PASS, ladder L1 STRUCTURAL on an UNTRAINED graph, full close pending V4.1-B1 rental-GPU acceptance: `joint_graph_v42.py` wires L1(frozen 6-D controls) → M5 BioLatentVAE → L3 frozen DirectControlMap+v6 LF+Kelly–Lochbaum waveguide → flow-M6, with the A12 residual `y_final = y_dsp + α·v` bit-exact; suite `python -X utf8 verify_v42_c1_joint_graph.py` asserts gradient norms finite + non-None for every trainable module (339 params / 11 groups), frozen L1/L3 zero-grad, dL/dy_dsp 0.0201 finite+nonzero, residual attribution (detaching y_dsp severs ALL M5 Head-A grads while the M5 encoder stays reachable via Zbio), determinism + no NaN/Inf; evidence verify_v42_c1_joint_graph_out.json; report docs/reports/DSS_V4.2-C1_Joint_Graph_Report.md; V4.2-B1 FDTD-validated geometry proxy labels COMPLETE 755/800 validated (≥500), gate suite 20/20 ALL PASS, ladder L1 PROXY, G1 only / G2 not claimable: 20 held-out A2-proxy val utterances × 40 frames = 800 candidates → 755 validated (94.4%); per-frame label = physical 44-seg tract area + 19-node coarse spline CSA (cm²) + unit-L2 spectrum + u/p, validated by the independent V4.0-C4 FDTD solver (A16-B 100% + finite + F1∈[120,1600] Hz + FDTD-vs-chain LSD ≤5 dB, median 3.18 / max 4.98), per-utterance metadata + manifest breakdown, artifact sha256_16 `c7b670cb6025afec`, inversion metadata A2 geo MAE 1.227 cm² (≈ A2 1.235); suite `python -X utf8 verify_b1_geo_labels.py`, evidence verify_b1_geo_labels_out.json; report docs/reports/DSS_V4.2-B1_Geometry_Labels_Report.md; V4.2-A4 A16-A/A16-B FDTD re-validation COMPLETE 12/12 ALL PASS, ladder L1 PROXY, G1 only / G2 not claimable: A2 inverted-geometry stream re-rendered through the independent V4.0-C4 FDTD-Webster solver — A16-B screen ref/inverted 100%/100% (960/960 frames), FDTD post-render median 0.98 dB (C5 band [200,3300] Hz); corpus-calibrated window per-frame 1-NN oracle + 3.0 dB met by 93.3% ≥ 90% (strict absolute C5 ≤3 dB 86.7%, shortfall localised where the oracle render floor ~2.0 dB near closure), A2-3 repro 2.580 dB exact, subsample corr 0.980, FDTD determinism bit-identical, `--invert` chip landed (invert MAE 1.435 cm²); real-data 0.23 cm² / 1.5 dB contracts restated, deferred; suite `python -X utf8 verify_kan_a4.py --ccache tmp_a4_corpus.npz --enscache tmp_a4_ens.pt`, evidence verify_kan_a4_out.json; report docs/reports/DSS_V4.2-A4_FDTD_Revalidation_Report.md; V4.2-A3 Zbio subspace projection COMPLETE 19/19 ALL PASS, dual-target, ladder L1 PROXY, G1 supporting / G2 not claimable: projected A2 inverted geometry+respiration into frozen Zbio under A_bio causal mask, CGA soft/hard routing — held-out val |r| res/air/glot 0.997/0.900/0.994 (m55) & 0.998/0.995/0.999 (v42), Z_resonance ×1.10 intervention parity vs frozen-oracle Spearman 0.997/0.998, f0 |Δ| 0.000 c, hard-routed forbidden fraction 0.000000 ≤ 0.06% exact by construction; original directional-posture gate recalibrated to parity (frozen encoders' own +10% op is ckpt-specific in sign); deterministic bit-identical; suite `python -X utf8 verify_kan_a3.py`, evidence verify_kan_a3_out.json; report docs/reports/DSS_V4.2-A3_Zbio_Projection_Report.md; V4.2-A2 aligned-pairs KAN training COMPLETE 16/16 ALL PASS (MAE-CSA 1.235 ≤ oracle 1.238 cm², RMSE-P 0.378 ≤ 0.52 kPa AND ≤ oracle 0.473, solver LSD 2.580 ≤ oracle 2.265 + 0.5 dB, GL fractional-order + ablation, original ≤0.23 cm² gate recalibrated oracle-relative); V4.2-A1 KAN operator COMPLETE 2026-09-16 29/29 (LSD 1.440 dB < 1.5 AND ≤ oracle); V4.2-02 DATA-SIDE PASS (head-B REAL AVID EGG closure MAE 3.42% < 5%); V4-DATA-6 bridge eval COMPLETE (gates a/c FAIL, no Track B labels); V4.2-B2/V4-DATA-4 COMPLETE 2026-09-15 (AVID EGG bio-states 19 spk, REAL L3); V4-DATA-1 COMPLETE 2026-09-13; V4.1-A2 band flow targets COMPLETE 2026-09-15 (41,610 npz, verify 5/5); STRATEGIC CORRECTION — M6B GAN route terminated (v4.1 physics-first flow-match primary path, smoke 14/14); V4.0-C5 A16-A/B 4/4)
