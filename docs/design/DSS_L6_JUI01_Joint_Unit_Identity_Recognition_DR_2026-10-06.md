# DR — L6-JUI-01: Joint-Unit Identity Recognition (target-character recognition)

- **Date:** 2026-10-06
- **Status:** PRE-REGISTERED — frozen at registration; the builder (`build_l6_jui01_gate.py`) was executed only AFTER this document was written, per the Layer-6 discipline (*先写 DR → 冻结单位集/干扰字映射/判据 → 才生成刺激 → 才听测*). No human listening has occurred; no results are claimed. **Amendment (2026-10-06, §15 appended):** the first listening session HAS since occurred and was ruled **INVALID per PR-8**; §15 registers the natF0-matched rerun design. §1–§14 are preserved as the registration record; §15 supersedes them only where it explicitly says so.
- **Registered by:** principal ruling establishing the JUI (Joint-Unit Identity) track alongside the DVI track; ruling text encoded verbatim in §1–§3, §8–§9.
- **Repo head at registration:** 155b130
- **Governing prior evidence:** PCF-1 adopted carrier (`pcf1_canonical_phonemes.json`, sha16 `28542a8b3fdf6eac`, adopted from `certified_realization_set.json`); the certified realization set (5 vowels, members a/i/u/e/o `_cand_00`); FE-AE-01 amplitude-envelope remediation (post-remediation render path = the existing path, reused unchanged); `verify_render_envelope_gate` (the envelope method reused here); natural CV-syllable manifest v2/v3 (`rq_gt_pair/real_syl/real_syl_manifest_v2.json`, `..._v3.json`); L6-DVI-01/02 dimension-isolation line (parent evidence for the DVI layer of the policy).
- **Frozen by this DR (until a registered amendment):** the unit set and its character bindings, the distractor map, the session structure (trial counts, presentation counts, catch design), the render template and register, the machine-gate list and thresholds (as recalibrated in §11), the scoring rules and validity guards, the adjudication-case semantics.
- **Renderer:** FROZEN. DSS stimuli are rendered via the existing production path only (`render_audition_runtime.build_cv_trajectory` + `render_traj`, PCF-1 adopted carrier, FE-AE-01 post-remediation). No renderer code, geometry, threshold, or freeze-exception change of any kind is authorized by this DR.

---

## 1. Ruling intent (encoded) — three responsibility layers and the formal testing policy

The ruling establishes **three responsibility layers** as the formal testing policy:

1. **Machine layer** (F1/F2/F3, H, F0, duration) — answers *"was the machine output generated correctly?"*
2. **DVI layer** (ABX + D5/D6/D7) — answers *"why does it sound like another phoneme?"*
3. **JUI layer** (target-character recognition) — answers *"is the final linguistic identity correct?"*

**Testing policy, formally (verbatim):** *"Isolated-phoneme recognition is a diagnostic tool; syllable/character recognition is linguistic-identity acceptance; word, sentence, and singing recognition are system-level acceptance."*

L6-JUI-01 is the **syllable/character recognition** rung of this policy: the linguistic-identity acceptance layer. It does not replace the machine gate (§7) or the DVI localization line (L6-DVI-01/02, untouched parallel track); it adjudicates at the level of the **complete joint linguistic unit**.

## 2. Primary question, response format, and the distractor-distance constraint

- **Primary question:** *"did you hear the target character"* — **NOT** *"which phoneme"*. No dimension labels (F1/F2/D5/D6/D7) and no phonetic jargon appear anywhere in the listening sheet (leak check enforced at build, §7/§10).
- **Response format (per trial):** the **target character** / a **phonologically DISTANT character** / **都不是 (Other)**. The Other option exists to distinguish **substitution** (listener picks the distractor character — a specific wrong identity) from **complete failure** (listener picks neither — no recoverable identity).
- **CRITICAL CONSTRAINT:** distractors must be **phonologically DISTANT — different onset AND different vowel** from the target. Near-vowel distractors would smuggle the DVI question (isolated-vowel perceptual carrier) back into the identity question; they are prohibited. The frozen map realizing this constraint is §5.
- **Sheet mechanics:** response options are rendered as **text characters** (e.g. 爸 / 地 / 都不是)； the left/right position of the two characters is randomized per trial with the target position counterbalanced across trials; 都不是 is the fixed last option. Export hard-blocks on unanswered items; listener id is required (answers without it are UNATTESTED and must not be cited).

## 3. Test unit = complete joint linguistic unit (with honesty registration)

The test unit is the **complete joint linguistic unit** (onset + vowel as one identity object), registered with the fields required by the ruling:

| target_unit_id | language | character | phonological_form | tone | canonical_identity | executable_phoneme |
|:--|:--|:--|:--|:--|:--|:--|
| jui_ba | cmn-Hans | 爸 | ba | flat — tone contour not modeled in current executable units | PCF-1 adopted component `a` (carrier sha16 `28542a8b3fdf6eac`; certified member a_cand_00) | CV syllable: onset b (dA9 registry labial stop) + vowel a, register 385 Hz |
| jui_di | cmn-Hans | 地 | di | flat — tone contour not modeled in current executable units | PCF-1 adopted component `i` (i_cand_00) | CV syllable: onset d (alveolar stop) + vowel i, register 385 Hz |
| jui_bu | cmn-Hans | 不 | bu | flat — tone contour not modeled in current executable units | PCF-1 adopted component `u` (u_cand_00) | CV syllable: onset b + vowel u, register 385 Hz |
| jui_de | cmn-Hans | 得 | de | flat — tone contour not modeled in current executable units | PCF-1 adopted component `e` (e_cand_00) | CV syllable: onset d + vowel e, register 385 Hz |
| jui_bo | cmn-Hans | 波 | bo | flat — tone contour not modeled in current executable units | PCF-1 adopted component `o` (o_cand_00) | CV syllable: onset b + vowel o, register 385 Hz |

**HONESTY (registered):** the current executable units are **CV syllables (onset + vowel) with FLAT F0 — no coda, no tone contour**. The tone field is registered as *"flat — tone contour not modeled in current executable units"* for every unit. Consequence: the **character options must not require tone discrimination** — and they do not, because every (target, distractor) pair differs in onset AND vowel (§5); a listener can always answer from segmental identity alone. The natural reference line carries the cuts' natural F0s (recorded per stimulus, uncontrolled — they are natural recordings).

## 4. Clarification 1 / Unit-Set Interpretation (dedicated registration)

**Core sentence (verbatim):** *"The number of independent canonical character-bearing units in this round is 5; 10 is the number of presentations/trials, not 10 distinct canonical units."*

Registered consequences:

1. **Canonical character-bearing realization set:** **{ba, di, bu, de, bo}** — the ONLY units with a complete evidence chain: frozen target character 爸/地/不/得/波 + certified geometry + corresponding natural reference cuts + complete DSS↔natural comparison chain. **be/do do NOT meet Mandarin CV testing requirements (no target character, no natural reference) and must NOT be forced in.**
2. **10 DSS trials = 5 certified units × 2 presentations.** The two presentations are **BYTE-IDENTICAL renders** — they are NOT independent canonical units and NOT independent identity exemplars. **No pseudoreplication: effective N = 5** (the unit, not the presentation, is the sampling unit for acceptance).
3. **Repeats are retained solely for:** first/second-presentation directional consistency, attention/fatigue effects, presentation-order effects, and per-unit stability diagnostics. They enter NO acceptance denominator as independent observations.
4. **Natural reference line:** **one matched natural reference set for the SAME 5 units** (manifest v2/v3 rank-1 cuts `real_ba`/`real_di`/`real_bu`/`real_de`/`real_bo`), one presentation per unit.
5. **Pooled acceptance is restricted to the 5 shared certified units.** No unit without the complete chain may be added to a denominator.
6. **Registration level:** this is a **DR Clarification / Unit-Set Interpretation**. It changes no threshold, no renderer, no identity registration, no stimulus parameter, and no adjudication rule — it fixes the interpretation of counts so that N is never inflated by repeated presentations.

## 5. Frozen distractor map (non-mutual maximal-distance)

**Constraint set (registered):** each (target, distractor) pair must differ in **onset AND vowel**; the map must be **non-mutual** (no two units choose each other); the map must **maximize the summed certified vowel-space distance** over all five assignments (the ruling's "maximal-distance map", replacing the ruling's tentative `ba→得(de)?` proposal, which was evaluated and NOT selected — see below); ties broken by lexicographic order of the distractor-pinyin sequence in registered unit order (ba, di, bu, de, bo). Distance metric (registered): `d(v1,v2) = sqrt((log2 F1₁/F1₂)² + (log2 F2₁/F2₂)²)` on the certified geo-lib measured formants (`certified_realization_set.json` → `vowels[v].identity_ref.formants_meas_hz`); onset distance is constant across all allowed pairs (b = labial stop vs d = alveolar stop, one place step, both unaspirated — every allowed pair is cross-onset by construction).

**Frozen map (derived by exhaustive enumeration in the builder; all constraint-satisfying maps and their scores recorded in the evidence JSON):**

| target | character | distractor | character | onset contrast | vowel contrast | vowel distance (certified formants, oct) |
|:--|:--|:--|:--|:--|:--|:--|
| ba | 爸 | de | 得 | b (labial) ↔ d (alveolar) | a ↔ e | 0.234 |
| di | 地 | ba | 爸 | d ↔ b | i ↔ a | 0.406 |
| bu | 不 | di | 地 | b ↔ d | u ↔ i | 0.299 |
| de | 得 | bu | 不 | d ↔ b | e ↔ u | 0.307 |
| bo | 波 | di | 地 | b ↔ d | o ↔ i | 0.358 |

Total distance 1.604 = the maximum over all constraint-satisfying maps; two maps tie at 1.604 and the registered lexicographic tie-break selects this one. **Structural finding (registered):** a distractor-reuse-free map does not exist (with bo restricted to {di, de}, a system of distinct representatives is impossible — Hall condition fails), so exactly one distractor character (地) is reused; per-trial option PAIRS remain all distinct ({爸，得} {地，爸} {不，地} {得，不} {波，地}). The ruling's tentative `ba→得(de)` IS this map's ba row — retained after evaluation; the tentative `di→爸(ba)` pairing flagged "NO" in the ruling is also retained (di→ba is on the maximal-distance path and is not mutual because ba→de).

**Per-trial option set:** `[目标字, 干扰字, 都不是]` realized as the two characters above (left/right randomized per trial, target position counterbalanced) + 都不是 fixed last.

## 6. Session design (single session, 21 trials)

| block | trials | stimuli | notes |
|:--|:--|:--|:--|
| DSS line | 10 | 5 certified units × 2 presentations, **byte-identical renders** | register **385 Hz only** (single register — first round simple); presentation order interleaved/randomized with the two presentations of a unit non-adjacent; presentation index (1/2) recorded per trial in the keys |
| Natural reference line | 5 | manifest v2/v3 rank-1 cuts `real_ba` / `real_di` / `real_bu` / `real_de` / `real_bo` — the SAME 5 units, natural line | one presentation per unit; each uses the unit's registered option pair; RMS-matched to the same 0.10 loudness |
| Catches | 6 | natural recordings whose identity is unambiguous relative to their option sets (rank-2/3 alternate cuts of the same syllables) | e.g. a natural ba cut with options 爸/地 → answer 爸； **both option orders exercised** (3 target-left / 3 target-right) |
| **Total** | **21** | | single session, single page `g1c_l6_jui01.html`; all 21 trials in one randomized order (one seed, recorded) |

- Stimulus filenames on disk are **neutral codes** (`dss_01..05.wav`, `nat_01..05.wav`, `catch_01..06.wav`); the unit identity lives only in the separated keys. This keeps the sheet leak-free even against DOM/file inspection.
- Export payload: `{semantic: 'L6_JUI01_RUN', session, listener, ts, answers:[{trial_index, answer}]}` with `answer ∈ {p1, p2, p3}` (position-coded; the character behind each position is in the keys only).
- Sheet language: the task is presented as 目标字 recognition (听音频 → 选你听到的字： 两字之一或都不是). No pinyin, no phonetic symbols, no dimension words on the sheet.

## 7. Machine gate (per stimulus, BEFORE the sheet ships)

Applies to every stimulus entering the sheet. DSS-specific checks are gated on the 5 distinct DSS renders (the 10 trials reference them byte-identically, verified by sha16); natural/catch stimuli carry the checks marked [N] with the DSS-template-specific ones recorded as not-applicable with rationale.

- **G1 provenance chain (label → render → carrier):** unit label → render call parameters (template §6, register 385) → carrier: `pcf1_canonical_phonemes.json` file sha16 re-read post-write == `28542a8b3fdf6eac`; per-vowel Amendment-1 carrier check (GeometryAdapter B44 @ a19 == stored a44, max abs diff ≤ 1e-12); onset spec source (`dA9_registry.json`) sha16; adoption chain (PCF-1 `adopted_from` = certified realization set) recorded. [N]: source cut_id + manifest v2 `wav_sha16` must equal the actual source file bytes; normalization recorded.
- **G2 F0 (DSS):** pyin median within **|f0/385 − 1| ≤ 0.08** (the FE-AE-01 RF convention). [N]: F0 recorded, not gated (natural line carries its own register).
- **G3 duration (DSS):** sample count == template **clo 55 / rel 40 / vot 20 / vow 150 ms** (265 ms) **± one 5 ms frame**. [N]: cut duration recorded from the manifest, not gated.
- **G4 onset/offset structure + envelope audibility (DSS):** burst present at release (construction event_source check) and sustained vowel energy profile — post-FE-AE-01 the vowel body must be audible. Registered checks, using the `verify_render_envelope_gate` method verbatim (5 ms RMS envelope after RMS match to 0.10; body peak from 115 ms; T_eff = frames ≥ body peak − 20 dB from 55 ms): (a) **closure ≤ body peak + 3 dB** (FE-AE-01 R-B; measured post-fix margin ≈ 17–30 dB BELOW body); (b) **global envelope maximum inside the vowel body** — carried FE-AE-01 form t ≥ 115 ms, recalibrated for this template per §11.2 (t ≥ 95 ms vowel-geometry onset AND within 1.0 dB of the ≥115 ms body-region peak); (c) **envelope effective-duration ratio recorded per stimulus** against the FE-AE-01 carried floor **0.90** — recalibrated for the 265 ms template per §11.1 (**ratio ≥ 0.85** and the template-independent fixed-time form **T_eff ≥ T_nominal − 40 ms**); (d) closure→release boundary frame jump ≤ 8.0 dB on the 15 ms envelope (FE-AE-01 RC, no new artificial transient). [N]: envelope profile recorded (peak location, T_eff over the cut), not gated — natural cuts have no render template.
- **G5 level:** **RMS loudness 0.10 matched across ALL stimuli** (DSS + natural + catches): |20·log10(rms/0.10)| ≤ 0.1 dB per stimulus; peak < 0.999 (no clipping).
- **G6 provenance sha16 recorded POST-WRITE** for every shipped wav (the Amendment-6 defect class stays closed at the source).
- **G7 presentation byte-identity:** the two presentations of each DSS unit reference the same file; sha16 recorded on both trial rows and asserted equal.
- **G8 randomization, catches, exclusion rules:** trial order from one recorded seed; option-position randomization with target-left counterbalance recorded per trial; 6 catches present; **listener exclusion rules** registered: missing listener id → UNATTESTED; incomplete answer sets → invalid (the sheet hard-blocks export); **catches < 5/6 → NO_VERDICT_SESSIONS_INVALID**; **natural reference < 4/5 → NO_VERDICT_BASELINE_UNHEALTHY**.
- **Sheet leak check = 0:** no dimension label (F1/F2/F3/D5/D6/D7), no phonetic jargon (formant/vowel/onset/bw/tilt/λ/morph/ABX/DVI), no unit-identifying filename in the sheet HTML.
- **Synthetic-responder self-test at build:** identity-perfect responder admissible (catches 6/6); always-first-position and always-Other responders inadmissible.

**Verdict of the builder:** `READY_FOR_HUMAN_LISTENING` only if every G-check passes, leaks = 0, and the self-test holds; otherwise `GATE_FAIL` (fail-closed; the package must not be listened to).

## 8. Adjudication cases (registered verbatim — the JUI×DVI reading)

The point of the JUI layer is joint reading with the DVI layer. The ruling's three cases are registered verbatim as the adjudication frame:

- **Case A — DVI shift (e.g. /i/→/e/) but JUI recognition high (~95%):** isolated-vowel perceptual-carrier offset; **joint linguistic-unit identity failure NOT demonstrated.**
- **Case B — DVI shift AND JUI low (~55%):** offset propagated to the linguistic-unit identity layer — **renderer/identity action warranted.**
- **Case C — DVI shift AND JUI ~98%:** the DVI anomaly may be **carrier-level residual rather than identity failure.**

The scorer emits the JUI-side numbers (unit-level recognition, decomposition, natural reference) formatted as the direct input to this case table; the DVI side comes from the DVI track (L6-DVI-01/02, untouched parallel track). No cross-track adjudication happens inside the JUI scorer.

## 9. P-A / P-B / P-C grounding (registered)

- **P-A = target syllable/character human recognition — the CORE acceptance rung** of the testing policy (§1): *syllable/character recognition is linguistic-identity acceptance.*
- **P-B = character → word recognition** (next rung; *word recognition is system-level acceptance*).
- **P-C = word → sentence → singing recognition** (system-level acceptance rungs).
- The ladder **aligns with the Runtime architecture**: the runtime renders complete joint linguistic units, so acceptance must be measured at the unit level first (P-A), then upward. L6-JUI-01 is the **P-A instrument, pilot stage**.
- **P-A semantics:** listener 001 single-listener run = **pilot directional** (tagged as such; cannot formalize). **Formal P-A PASS = DSS unit-level recognition ≥ 0.70 (≥ 4/5) AND DSS ≥ natural − 0.15**, on the N≥5 panel (separate track; this DR fixes the rule, the panel executes it).

## 10. Scoring (pre-registered; no thresholds changed after listening)

- **Unit-level recognition (PRIMARY, strict):** a unit is recognized iff **BOTH presentations were answered with the target character**. Per-presentation rates are **diagnostics only** (never substituted for the strict rule).
- **Pooled primary = units-both-correct / 5, with Wilson 95% CI.** Effective N = 5 (Clarification 1 — presentations are not independent observations).
- **Natural-reference recognition:** same unit-level aggregation over the SAME 5 units (one presentation per unit on the natural line, so the both-presentation rule degenerates to single-presentation correctness — recorded as such, an honest consequence of the 21-trial session design).
- **Validity guards (in evaluation order):** answers incomplete or listener id missing → UNATTESTED / invalid; **catches < 5/6 → NO_VERDICT_SESSIONS_INVALID**; **natural reference < 4/5 (0.8) → NO_VERDICT_BASELINE_UNHEALTHY**; otherwise the pilot verdict is emitted.
- **Pilot verdict (single listener):** `PILOT_DIRECTIONAL_PASS` if the formal P-A rule (§9) holds; `PILOT_DIRECTIONAL_FAIL` otherwise; `NO_RESULTS_YET` before listening. Every verdict carries the `pilot_directional` tag and the listener id.
- **Decomposition (reported per unit):** **substitution rate** = presentations choosing the DISTRACTOR character ÷ 2; **failure rate** = presentations choosing 都不是 (Other) ÷ 2. The decomposition is what distinguishes "heard a wrong character" (Case B material) from "heard nothing identifiable" (complete failure).
- **Adjudication cross-reference:** the scorer output carries the Case A/B/C table (§8) with the JUI-side numbers filled in and the DVI side marked "external — DVI track".

## 11. Registration-stage machine-run recalibration (2026-10-06, BEFORE any listening; DVI-02 §12 precedent: measured, registered openly, NO decision rule touched)

Two template-specific conflicts were measured on the frozen path during pre-registration probing / the first builder run. Both are consequences of the **265 ms template** (vow 150 ms) against criteria carried from the FE-AE-01 375 ms template; neither is a rendering defect; the renderer is untouched.

**11.1 Envelope effective-duration ratio (G4c).** With vow 150 ms (voiced span T_nominal = 210 ms), the FE-AE-01 envelope effective-duration ratio measures **0.8572 uniformly on all 5 vowels** — below the 0.90 floor that FE-AE-01 calibrated on its own 375 ms template (voiced span 320 ms), where the same instrument measures **0.9218**. The mechanism is on record: the fixed 35 ms linear release fade + ~5 ms onset rise hold T_eff ≈ T_nominal − 30 ms regardless of template, so the RATIO floor is template-dependent (1 − 30/320 = 0.906 at FE-AE-01's template; 1 − 30/210 = 0.857 at this one). The audibility SUBSTANCE is intact (closure peaks 16.8–30 dB BELOW the body peak; body dominant; boundary jumps within FE-AE-01 RC). **Registered recalibration (this template only):** G4(c) evaluates **ratio ≥ 0.85 AND T_eff ≥ T_nominal − 40 ms** (the template-independent fixed-time form). The FE-AE-01 value 0.90 remains on record as the 375 ms-template floor.

**11.2 Body-dominance boundary (G4b, RD).** The carried RD boundary places the vowel region at t ≥ 115 ms (clo+rel+vot). In the frozen render path the vowel GEOMETRY is reached at **95 ms** (clo+rel; the STABLE phase covers vot+vow from 95 ms), and with the shorter 150 ms vowel the envelope plateau tops at **105 ms** for /u/ (dss_03) — 10 ms before the carried boundary — while the plateau itself is flat: the global max sits only **0.26 dB above** the ≥115 ms body-region peak, and the closure sits 30.1 dB below. The carried boundary therefore misclassifies the top of a sustained vowel plateau as a non-body event. **Registered recalibration (this template only):** RD evaluates **global max ≥ 95 ms (vowel-geometry onset = clo+rel) AND global max within 1.0 dB of the ≥115 ms body-region peak** (plateau continuity — proves the max is not an isolated transient). The carried 115 ms reading is recorded per stimulus (`rd_global_max_in_carried_boundary`) and is not a gate here.

**Common clauses:** nothing in `verify_render_envelope_gate.py` changes; no renderer change; no template change (vow 150 stands as ruled); no scoring/adjudication rule touched; the per-stimulus out JSON records raw ratio, T_eff, T_nominal, both floors, the global-max time, and the body-plateau delta. Both recalibrations are fail-closed re-parameterizations of machine criteria for a new template, registered before any listening.

## 12. Deliverables and order

1. This DR, written BEFORE any stimulus exists (registration checkpoint). ← this document
2. `build_l6_jui01_gate.py` → `rq_gt_pair/l6_jui01/` (sheet `g1c_l6_jui01.html`, neutral stimulus wavs) + separated keys `rq_gt_pair/l6_jui01_keys/` + evidence `build_l6_jui01_gate_out.json` (machine-gate table, distractor-map derivation, self-test, leaks).
3. Human listening — listener 001 pilot directional (single session, 21 trials).
4. `score_l6_jui01.py` — registered scoring §10; unit-tested on synthetic answers BEFORE any real answers are scored (`test_score_l6_jui01.py`, 4 scenarios, temp artifacts deleted).
5. Artifact-index row + README decision-log line registering the ruling, this DR, and Clarification 1 (three-layer policy + P-A/B/C + three-track parallel + unit-set interpretation).
6. Serve check (HTTP root `rq_gt_pair`, port 8783).

## 13. Explicitly out of scope / not permitted

- Any renderer, geometry, carrier, duration-template, or Layer-6 threshold change; any Freeze Exception.
- Forcing be/do (or any unit outside the certified character-bearing set) into any denominator (Clarification 1).
- Treating the 10 DSS presentations as 10 independent units, or per-presentation rates as the acceptance object (no pseudoreplication).
- Dimension-labeled or phonetic-jargon content in the listening sheet; near-vowel distractors.
- Cross-track adjudication inside the JUI scorer (Case A/B/C reading happens with the DVI track's numbers, externally).
- Substituting the N≥5 panel into this pilot (the panel is a separate parallel track and the formalization step).

## 14. Relationship to the parallel tracks

- **L6-DVI-02** (P2/P3 extended-dimension localization, `docs/design/DSS_L6_DVI02_P2P3_Extended_Dimension_DR_2026-10-06.md`) is **untouched** by this DR — the DVI layer's "why does it sound like another phoneme" instrument.
- **N≥5 panel** is a **separate track** (formalization of both DVI localization and P-A acceptance); nothing in this DR pre-loads or constrains it beyond the registered P-A rule.
- The three tracks run in parallel by ruling; Case A/B/C (§8) is the registered joint-reading frame at adjudication time.

## 15. Clarification 2 / Rerun design (2026-10-06) — natF0-matched DSS rendering

**Status: REGISTERED AMENDMENT (principal ruling, 2026-10-06), recorded BEFORE the rerun stimuli were (re)generated; repo head at amendment 3105136.** For the rerun package only, this section supersedes the §6 DSS-line field "register **385 Hz only**" and the §3 `executable_phoneme` register notes ("register 385 Hz" → per-unit natF0 per §15.2). Every other frozen element of this DR — §2 question/response format, §3 unit set and honesty registration, §4 Clarification 1, §5 distractor map, §6 session structure, §7 machine-gate list, §8 adjudication cases, §9 P-A/P-B/P-C, §10 scoring, §11 recalibrations, §13 exclusions — remains in force unchanged.

### 15.1 Ruling (encoded verbatim)

- "JUI-01 rerun: adopt natF0-matched DSS rendering. Each of the 5 certified units (ba/di/bu/de/bo) is rendered at the F0 of its paired natural reference cut (real_ba/di/bu/de/bo from manifest v2/v3 — read their recorded pyin F0: approximately ba 415, di 404-413, bu 260, de 262, bo 205 Hz — use the manifest's exact f0_hz values)."
- "Natural references remain the existing certified cuts — NO re-selection."
- "Neutral instructions (already restored — verify the sheet has no listener-behavior prompts like "果断选都不是")."
- "The first run remains INVALID per PR-8 — no backfilling or remedial scoring; the archived first-session answers stay archived."
- "The rerun resolves the identified F0/realization confound, NOT a post-hoc salvage of first-run results."
- **Registered framing (corrects the earlier performance-claim wording):** "In the INVALID first-run data, all three 都不是 responses occurred for low-F0 natural stimuli, while none appeared among the 10 DSS stimuli; this pattern suggests an F0/realization confound and therefore triggers a natF0-controlled rerun." The sentence **"385 Hz DSS is more assignable than low-F0 natural slices" must NOT be recorded as a performance claim anywhere.**

### 15.2 Unit → natF0 mapping

The render F0 of each DSS unit = the recorded pyin F0 of **its paired natural reference cut** — the manifest v2 rank-1 entry that also supplies the natural-line stimulus (single source of truth; the builder reads `f0_hz` from the manifest at build time and asserts it equals this registered table, fail-closed):

| unit | character | paired natural cut (manifest v2, rank 1) | cut sha16 | natF0 target (Hz) |
|:--|:--|:--|:--|:--|
| jui_ba | 爸 | real_ba | a7448cd1e3f46bd9 | **415.46** |
| jui_di | 地 | real_di | f0bbbf1b6c8114fc | **413.06** |
| jui_bu | 不 | real_bu | 2a4299d6544d7a66 | **260.21** |
| jui_de | 得 | real_de | 1deb5fbaa20aaeb1 | **263.24** |
| jui_bo | 波 | real_bo | 5a32d379f87a68a5 | **205.34** |

Provenance of the numbers: `rq_gt_pair/real_syl/real_syl_manifest_v2.json` → `cuts[].f0_hz` (`librosa.pyin` median over the vowel span) for exactly the five paired cuts. The manifest-v3 anchors carry the same values for ba/bu/de/bo (415.46 / 260.21 / 263.24 / 205.34); the v3 di-line anchor `real_syl_v3_di_P2b` (403.63 Hz) is **not** the paired cut — the paired natural reference for di remains the v2 rank-1 `real_di` (413.06 Hz, sha16 f0bbbf1b6c8114fc), inside the ruling's stated 404–413 Hz window. The di rank-2 cut `real_di_2` (404.8 Hz) is a catch/cut variant, not the paired reference.

### 15.3 What changes / what does not

**Changes (rerun package only):**
1. The DSS render F0: per-unit natF0 (§15.2) replaces the fixed 385 Hz register as the `build_cv_trajectory`/`render_traj` f0 argument. **No renderer code changes** — only the f0 argument value; the render path, carrier, geometry, and 265 ms template (clo 55 / rel 40 / vot 20 / vow 150) are untouched.
2. The G2 F0 gate evaluates against the per-unit natF0 target instead of 385 Hz, and the G4(c) envelope ratio floor is recalibrated for the natF0 renders (0.85 → 0.83; §15.4 — measured, pre-listening, fail-closed; the §11.1 fixed-time form is unchanged and remains the substance carrier).
3. Per-stimulus provenance records the render F0 next to the post-write sha16 (G6, augmented).
4. The sheet export payload additionally carries the package **seed** (seed-marker precedent: `score_g1c_real_syl_120.py` Amendment-4 guard, DVI-02 sheet seed marker) so the scorer's seed-mismatch guard is functional end-to-end; the node-check harness asserts it.

**Unchanged:** the unit set and characters (爸/地/不/得/波); the frozen distractor map (§5); the natural reference cuts (manifest v2 rank-1 — **no re-selection**) and the catch cuts (rank-2/3); the session structure (21 trials = 10 DSS × 2 byte-identical presentations + 5 natural + 6 catches, one randomized order); the neutral sheet instructions; the scoring rules and the formal P-A acceptance rule (§9/§10); the leak rules, hard-block export, node-checked JS, synthetic-responder self-test.

**Session seed decision:** **RETAINED at 20261006+500000 (= 20761006).** That order has never been presented to any listener (the first session ran on the pre-bump package), so it is already a fresh order for the rerun listener; no further bump.

### 15.4 Machine-gate additions for the rerun (per DSS stimulus; natural/catch checks unchanged)

- **G2 (rerun form):** pyin median F0 within **|f0/natF0 − 1| ≤ 0.08** against the unit's **own natF0 target** (§15.2), not 385 Hz.
- **G4(c) — registered recalibration for the natF0 renders (pre-listening, measured, fail-closed; DR §11 / DVI-02 §12 precedent; no renderer/template/decision-rule change):** the §11.1 ratio floor **0.85 was calibrated on the 385 Hz registration renders** (measured 0.8572 uniform there) and **does not transfer to the natF0 renders**: on the frozen path at the §15.2 F0s the instrument measures **0.8334 on ba/di/bu/de and 0.8810 on bo**. Mechanism (frame-exact, on the written stimuli): the below-(body-peak−20 dB) frames are exclusively the onset rise (55–80 ms — one 5 ms frame later than at 385 Hz, F0-regime-dependent LF pulse shape) and the final tail-fade frame (260 ms; absent on bo) — **no mid-vowel frame is below the floor** (85–255 ms continuously above), i.e. crossing-point bookkeeping, not an envelope defect; T_eff = T_nominal − 35 ms. **Registered recalibration (natF0 rerun renders only): ratio ≥ 0.83 AND the fixed-time form T_eff ≥ T_nominal − 40 ms (unchanged; passes 175/185 ms vs 170 ms).** The fixed-time form remains the substance carrier; the 0.85 registration-build value and the FE-AE-01 0.90 (375 ms template) stay on record. G4(a,b,d) as registered (§7, with the §11.2 RD form) — all pass on the natF0 renders (closure 18.9–48.8 dB below body; boundary jumps ≤ 8 dB; RD recalibrated form pass, carried 115 ms reading recorded-not-gated).
- **G5 (unchanged):** RMS 0.10 matched across ALL stimuli (|20·log10(rms/0.10)| ≤ 0.1 dB), peak < 0.999.
- **G6 (augmented):** provenance sha16 recorded POST-WRITE **with the render F0 recorded per stimulus** in the same gate block and in the separated keys.
- G1 provenance chain (now: label → render call parameters **with the per-unit natF0** → carrier), G3 duration, G7 presentation byte-identity, sheet leak check = 0, self-test, node check: all as §7.

### 15.5 First-run status (PR-8) and framing cautions

The first session remains **INVALID per PR-8**: its answers stay archived under `rq_gt_pair/l6_jui01_archive/` and must not be backfilled, re-scored, or remedially scored; the rerun is a NEW listening round on the natF0 package. The registered framing of the motivating observation is §15.1's final bullet — an F0/realization confound trigger, not a performance result.

Archive cautions (recorded so the archive is read correctly): (a) the first session's verdict of record is the README decision-log entry (catches 4/6 → NO_VERDICT_SESSIONS_INVALID); (b) the archived file `rq_gt_pair/l6_jui01_archive/score_l6_jui01_out_seed60601006.json` is a **misaligned scoring artifact, not the first session's verdict** — it was produced by scoring the archived first-session answers against the rebuilt seed-20761006 keys (its catch rows equal the rebuilt keys' catch map and its verdict, catches 2/6, contradicts the decision-log account); it stays in the archive as evidence of why the seed guard exists, and must not be cited as first-run scoring; (c) the rerun export payload's seed field makes this failure mode structurally impossible going forward.


---

## 16. Amendment — JUI unit-set wave 2 (2026-10-24): 9 newly certified/renderable units

**Status: REGISTERED AMENDMENT (principal order 2-1, decision point 2), recorded BEFORE any wave-2 stimulus was generated; repo head 3616f32.** Everything in §1–§15 remains in force for the base session and is NOT re-opened; this section extends the instrument to the newly certified/renderable Cantonese (yue) units as a SEPARATE session with its own package, keys, and scorer. The base package (`rq_gt_pair/l6_jui01/`, `rq_gt_pair/l6_jui01_keys/`) stays byte-untouched.

### 16.1 Unit set wave 2 (9 units)

Characters are taken exactly from `jui_testset_frozen_v1.json` (v1.2, 2026-10-24); verified present for all 9 — **no character-assignment ambiguity, nothing flagged, nothing frozen from `jui_testset_candidates_out.json` as a fallback**. Certification/render provenance: PCF-1 v2 sha256_16 `61a2cc3b5a2fbb58` (FE-W1R-01 APPEND of the 8 wave-1 components; base-5 byte-untouched); 再 zoi certified post-FE-W1R-01 by the registered targeted re-derivation (repo head 3616f32; `verify_certified_realization_set_ext1` 7/7 PASS, verdict `PASS_WITH_UNIT_FAILURES(jui_太_taai)`). 太 taai remains CERTIFICATION_FAILED and is excluded (per pre-registered stop rule; a third attempt requires a new ruling).

| target_unit_id | character | jyutping_default | tone | onset (dA9 id) | nucleus | render source | mode |
|:--|:--|:--|:--|:--|:--|:--|:--|
| jui_唏_hei | 唏 | hei1 | 1 | h | ei | PCF-1 v2 component `ei` | glide e→i |
| jui_唯_wai | 唯 | wai2 | 2 | w | ɐi | PCF-1 v2 component `ai` | static fallback (ɐ uncertified) |
| jui_回_wui | 回 | wui4 | 4 | w | u:i | PCF-1 v2 component `ui` | glide u→i |
| jui_拋_paau | 拋 | paau1 | 1 | p | a:u | PCF-1 v2 component `aau` | glide a→u |
| jui_侶_leoi | 侶 | leoi5 | 5 | l | ɵy | PCF-1 v2 component `eoi` | static fallback (ɵ, y uncertified) |
| jui_做_zou | 做 | zou6 | 6 | ts | ou | PCF-1 v2 component `ou` | glide o→u |
| jui_優_jau | 優 | jau1 | 1 | j | ɐu | PCF-1 v2 component `au` | static fallback (ɐ uncertified) |
| jui_兆_siu | 兆 | siu6 | 6 | s | i:u | PCF-1 v2 component `iu` | glide i→u |
| jui_再_zoi | 再 | zoi3 | 3 | ts | ɔ:i | certified member `ext1r.jui_再_zoi_cand_00` (certified_realization_set.json; NOT a PCF-1 component) | static fallback (ɔ uncertified) |

**再 zoi registered rendering path:** its nucleus ɔ:i contains uncertified ɔ → the FE-W1R-01 §4 static-fallback rule applies: the unit renders its OWN certified static target — the a19 of selected member `ext1r.jui_再_zoi_cand_00` read from `certified_realization_set.json`, projected through the Amendment-1 unified carrier (`clip(GeometryAdapter.B @ a19, 5e-6, 2e-3)`) — the identical carrier mechanics the 8 PCF-1 components use. **No PCF-1 append for zoi is authorized by this amendment** (registry edit = its own decision); the provenance chain for zoi is registered as certified unit → ext1r selected member → GeometryAdapter → render, with the certified-set sha16 recorded.

### 16.2 Render F0 (registered choice, recorded per unit)

**385.0 Hz for every unit (all 9 rows: 385.0).** The extension order's stated intent — "each unit rendered at its MEDIAN SUNG-TOKEN F0 (from `jui_identity_measurements_raw.json`)" — is **NOT executable and is corrected here before any stimulus exists**: that file carries per-token **F1/F2/F3 formants only** (the per-unit medians are the certified identity authority), and `jui_testset_frozen_v1.json` `sung_freq` is a corpus occurrence COUNT, not F0 — both verified on the record at FE-W1R-01 §3. These units have NO paired natural cuts (the 1984 sung-corpus clip audio is not present in this environment), so the natF0-matched branch (§15) is not applicable — exactly the situation FE-W1R-01 §3 already registered for the same population: **F0 register 385 Hz, natF0 matching deferred until paired natural cuts exist**. The 385 register is the one for which `ENV_RATIO_FLOOR_385_REG = 0.85` is on record (§11.1). The chosen F0 is recorded per unit in the keys and in the per-stimulus provenance (with the render F0 next to the post-write sha16, G6-augmented form).

### 16.3 Distractor map (fixed, pre-registered)

Same registered rule as §5: each (target, distractor) pair differs in **onset AND vowel** (onset = different dA9 registry id; nuclei are all distinct across the 9), the map is **non-mutual**, and it **maximizes the summed certified vowel distance** `d(v1,v2) = sqrt((log2 F1₁/F1₂)² + (log2 F2₁/F2₂)²)` on the units' certified `identity_ref.formants_meas_median_hz` (`certified_realization_set.json` extension_wave_1; zoi from the merged ext1r section); ties broken lexicographically by the distractor-jyutping sequence in registered unit order (hei, wai, wui, paau, leoi, zou, jau, siu, zoi). Derived by exhaustive enumeration (branch-and-bound DFS over all constraint-satisfying assignments): **max total 8.0345 oct, 2-way tie**, frozen map:

| target | character | distractor | character | onset contrast | vowel contrast | distance (oct) |
|:--|:--|:--|:--|:--|:--|:--|
| hei1 | 唏 | paau1 | 拋 | h (aspirate) ↔ p (labial stop) | ei ↔ a:u | 1.0444 |
| wai2 | 唯 | zou6 | 做 | w (labial-velar glide) ↔ ts (alveolar stop) | ɐi ↔ ou | 0.6766 |
| wui4 | 回 | hei1 | 唏 | w ↔ h | u:i ↔ ei | 1.0425 |
| paau1 | 拋 | zou6 | 做 | p ↔ ts | a:u ↔ ou | 0.9825 |
| leoi5 | 侶 | paau1 | 拋 | l (lateral) ↔ p | ɵy ↔ a:u | 0.9905 |
| zou6 | 做 | hei1 | 唏 | ts ↔ h | ou ↔ ei | 1.0166 |
| jau1 | 優 | hei1 | 唏 | j (palatal glide) ↔ h | ɐu ↔ ei | 1.0488 |
| siu6 | 兆 | zou6 | 做 | s (alveolar fricative) ↔ ts (alveolar stop) | i:u ↔ ou | 0.6146 |
| zoi3 | 再 | wui4 | 回 | ts ↔ w | ɔ:i ↔ u:i | 0.6180 |

Total 8.0345 = the maximum over all constraint-satisfying maps; the second tied map is recorded in the builder evidence JSON. Distractor reuse: 唏 ×3 (wui/zou/jau), 做 ×3 (wai/paau/siu), 拋 ×2 (hei/leoi), 回 ×1 (zoi) — per-trial option PAIRS remain all distinct ({唏，拋} {唯，做} {回，唏} {拋，做} {侶，拋} {做，唏} {優，唏} {兆，做} {再，回}). The close pairs the maximization avoided are on record (wai–siu 0.067, paau–jau 0.075, siu–zoi 0.167 oct — near-vowel distractors prohibited by §2 and excluded by the map). Distractor pool = the 9 wave-2 units themselves (self-contained session; no cross-set option pairs except the reused catches in §16.6).

### 16.4 Presentations

2 BYTE-IDENTICAL renders per unit (same file referenced twice, sha-asserted equal — §7 G7 form). STRICT unit-level rule carried over: a unit is recognized iff BOTH presentations were answered with the target character. **Effective N = 9; no pseudoreplication** (Clarification-1 logic per unit).

### 16.5 Natural-reference line: NOT extendable (registered limitation)

No paired natural cuts exist for any wave-2 unit, so the natural reference line has NO wave-2 counterpart and is NOT re-run. **Wave-2 session validity = catches ≥ 5/6 only** (the §10 natural-reference guard is not evaluable in this session). The base 5-unit natural line remains the registered natural ceiling reference for the BASE units; it is not a per-unit baseline for wave-2 units and must not be read as one.

### 16.6 Catches (registered choice: base catches REUSED)

The 6 catch stimuli REUSE the base session's registered catch cuts and option pairs — no wave-2-unit natural cuts exist ("where available, else reuse the base catches"): real_ba_2 (options 爸/得), real_di_2 (地/爸), real_bu_2 (不/地), real_de_2 (得/不), real_bo_2 (波/地), real_ba_3 (爸/得), with the base registered target positions p1/p2/p1/p2/p1/p2 (both option orders exercised). They are re-normalized (scale-only) to the same 0.10 RMS and re-keyed into the wave-2 keys with provenance pointing at the manifest v2 sources. The catch option characters come from the base-5 pool; registered as a cross-set attention/validity check only — they do not interact with any wave-2 option set.

### 16.7 Scoring

Wave-2 units are scored with the identical unit-level STRICT machinery (§10): per-unit both-presentations rule, substitution-vs-Other decomposition per unit, pooled rate over 9 units with Wilson 95% CI. **Wave-1/base units keep their existing results; this session does not re-score them.** P-A semantics: **directional pilot until N≥5** (registered); wave-2 verdict rule: `PILOT_DIRECTIONAL_PASS` iff wave-2 unit-level recognition ≥ 0.70 (≥ 7/9 at N=9), else `PILOT_DIRECTIONAL_FAIL`, always carrying the `pilot_directional` tag; the §9 natural-margin clause is NOT evaluable for wave-2 (no paired natural line — registered limitation) and is omitted from the wave-2 rule. Attestation, answers contract, and the seed-mismatch guard (§15.3) all carried over. A SEPARATE scorer file (`score_l6_jui01_wave2.py`) is used; the base scorer `score_l6_jui01.py` is untouched.

### 16.8 Machine gate (wave-2 builder)

Per DSS stimulus: **G1** provenance chain (certified unit → PCF-1 v2 component → render for the 8; certified unit → ext1r selected member → GeometryAdapter → render for zoi, recorded as the registered static-fallback path; live PCF-1 a19 == certified selected-member a19 asserted per component; PCF-1 sha == `61a2cc3b5a2fbb58`; dA9 registry sha recorded); **G2** F0 pyin |f0/385 − 1| ≤ 0.08; **G3** duration template clo 55 / rel 40 / vot 20 / vow 150 ms ± one 5 ms frame; **G4** envelope per §7/§11 with the FE-W1R-01 §8 amendment A1–A4 applicability forms (measured for exactly these renders): stop onsets (paau p, zou ts, zoi ts) → R-B closure ≤ body + 3 dB AND global max in the body; glide onsets (wai w, leoi l, jau j) → A4 bound 8.0 dB on closure and onset-dominance; other classes (h aspirate, s fricative) → R-B/RD recorded, not gated; effective-duration form = **ratio ≥ 0.85 OR the fixed-time form T_eff ≥ T_nominal − 40 ms** (the FE-W1R-01 gate form at this register; both values recorded; the §11.1/§15.4 floor history stays on record); **G5** RMS 0.10 ± 0.1 dB matched across ALL stimuli (DSS + catches), peak < 0.999; **G6** sha16 recorded POST-WRITE with the render F0; **G7** presentation byte-identity; **G8** 6 catches present, target-position counterbalance recorded, hard-block export, listener id required. **G-GLIDE** directional sweep evidence RECORDED for the 5 glide units (hei e→i, wui u→i, paau a→u, zou o→u, siu i→u) — certified `_WaveguideFormantSolver` per-frame trajectory across the vowel span [55, 265] ms, directional thirds + F2-sweep direction (FE-W1R-01 A1/A2 instrument and windows); static units recorded `N/A (static_fallback)` with reason. **G-ID** d_id ≤ 0.10 (glide endpoint quarters vs the certified component-vowel authorities; static body window 120–230 ms vs the unit's certified median). Sheet leak check = 0; node-checked JS (syntax + behavioral harness incl. hard-block and seed field); synthetic-responder self-test (identity-perfect admissible; position-stereotyped and always-Other inadmissible).

### 16.9 Session structure

Single session, **24 trials = 18 DSS (9 units × 2 byte-identical presentations) + 6 catches**, one randomized order (one seed, recorded): **seed 20761024** (= 20261024 + 500000; disjoint from the base JUI-01 seed 20761006, DVI-01 (+0/+1e5) and DVI-02 (+200000) seeds). The two presentations of a unit are non-adjacent. Sheet `g1c_l6_jui01_wave2.html`; neutral stimulus filenames (`w2_dss_01..09.wav`, `w2_catch_01..06.wav`); identity only in the SEPARATED keys `rq_gt_pair/l6_jui01_wave2_keys/l6_jui01_wave2_keys.json`. Export payload: semantic `L6_JUI01_RUN`, session `l6_jui01_wave2`, answers file `g1c_l6_jui01_wave2_answers.json`, seed field carried. Neutral sheet instructions (no dimension labels, no phonetic jargon, no listener-behavior prompts).

### 16.10 Explicitly out of scope (unchanged from §13, plus)

No renderer/geometry/carrier/template change (the FE-W1R-01 glide template and onset inventory are consumed as adopted, via the existing `build_cv_trajectory`/`render_traj` path only); no PCF-1 append for zoi; no re-certification and no re-medianing; 太 taai stays excluded; the base session package and base scorer stay byte-untouched (separate wave-2 builder/scorer files); treating the 18 DSS presentations as 18 independent observations (no pseudoreplication; effective N = 9).


## Catch-Design Ruling (a) EXECUTED (2026-10-24) — catches are DSS renders @385 Hz

**Ruling:** per the corrected diagnosis (all JUI catches were target-identity; the failing catches were LOW-F0 natural cuts 205-262 Hz on which the listener declines to force-classify — consistent with the whole-arc low-F0 attribution decline), the catch stimuli are rebuilt as DSS RENDERS at 385 Hz, same source and register as the main DSS stimuli (target-identity class preserved; the low-F0 confound removed from the validity gate). Scorer semantics: the target/other split machinery stays; with all-target-identity DSS catches, validity = catches ≥5/6 as before. Sheet task unchanged (都不是 remains an honest option on every trial). Seeds bumped (base 20261006+600000; wave2 20261024+700000). Historical sessions stay INVALID as recorded.

**Execution:** base package rebuilt (catch_01..06 = DSS renders of the CATCH_CUTS units @385, gate_pass 6/6, provenance catch_source=dss_render_385, pyin 385.4-387.6 within tol); wave2 package rebuilt (catches = byte-identical copies of the rebuilt base catches, gate_pass 6/6). Both READY_FOR_HUMAN_LISTENING; leaks 0; hard-block export intact.


## Catch-Gate Relaxation Ruling (i) (2026-10-24) — ≥4/6 with coherence note; first VALID JUI verdicts registered

**Ruling:** the catch validity gate relaxes from ≥5/6 to **≥4/6**, WITH a mandatory coherence note in every verdict: the DSS-catch redesign (Ruling (a)) made catch failures measure the SAME unit difficulty as the main line (verified 83436e1: failing catches = failing DSS units, both sessions). The gate's meaning is thereby re-registered: from "listener-engagement check" to "difficulty measurement" — a 4/6 catch result with catch-mainline coherence is a VALID session carrying a real measured split, not listener invalidity. **First VALID JUI verdicts (registered under this ruling):**
- **Base session (listener 001, ATTESTED): VALID.** Units: ba 爸 / bo 波 / bu 不 RECOGNIZED (2/2 each); 得 de / 地 di NOT RECOGNIZED (0/2, both SUBSTITUTED — di→ba family persists, de NEW = the e→a family extends to the character level). Natural reference line 5/5 (first full). P-A directional: 3/5.
- **Wave-2 session (listener 001, ATTESTED): VALID.** Units: 侶 leoi / 做 zou / 再 zoi / 拋 paau RECOGNIZED (2/2 each — 再 zoi, the targeted-re-derivation certified unit, renders recognizably); 優 jau / 兆 siu / 唏 hei / 唯 wai / 回 wui NOT RECOGNIZED (0/2 each, ALL answered 都不是 — non-attribution/failure class, not substitution). P-A directional: 4/9.
**Feeding the post-C1A decision gates (registered):** the listening difference IS perceptually consequential at the character level — 6/14 units recognized perfectly, 8/14 fail coherently in two distinct modes (substitution on the e/i→a confusion axes; non-attribution on the listening-quality-difficult units). Per gate 2 of the post-C1A ruling (listening distinguishes AND affects target timbre/identity): a minimal single-factor intervention on the most-likely mechanism is WARRANTED — but the mechanism ranking comes from the post-C1A re-ranked table (measurement-layer candidates first), and C1-B remains a separate pre-registration.

---

## 17. Amendment — N≥5 FORMAL PANEL (2026-10-24): P-A formalization package

**Status: REGISTERED AMENDMENT (principal order, 2026-10-24), recorded BEFORE any panel listener was recruited or any panel sheet shipped; repo head 0c0c404.** This section formalizes the N≥5 panel that §9/§14 reserved as the separate formalization track. **Nothing in §1–§16 is re-opened; the CURRENT base and wave-2 packages stay byte-untouched** (the panel reuses their stimuli byte-identically; only per-listener presentation ORDER differs). Renderer FROZEN — the panel builder performs ZERO rendering.

### 17.1 Panel composition and sessions

- **N ≥ 5 listeners = listener 001 (existing, both sessions already ATTESTED and VALID under Ruling (i)) + at least 4 new listeners (listener_002 .. listener_005).** Additional listeners (006+) may be registered by appending rows with the same seed rule — no other change.
- **Each panel listener completes BOTH sessions: base (21 trials) + wave-2 (24 trials)**, in that fixed order (base first, wave-2 second; each session in one sitting, registered instruction).
- **Listener 001's existing results are IMPORTED, not re-collected** (base `g1c_l6_jui01_answers.json` @ seed 20861006; wave-2 `g1c_l6_jui01_wave2_answers.json` @ seed 20961024; both ATTESTED under Ruling (i), VALID). Re-scoring uses the SAME registered machinery (the panel scorer imports the base/wave-2 scoring cores — machinery identity is a gate).
- **Per-listener fresh presentation orders:** seed = package seed + listener index, per session. Registered literal table (disjointness asserted at build):

| listener | base session seed | wave-2 session seed |
|:--|:--|:--|
| listener_001 | 20861006 (existing package seed — order already presented; NOT re-run) | 20961024 (existing — NOT re-run) |
| listener_002 | 20861008 | 20961026 |
| listener_003 | 20861009 | 20961027 |
| listener_004 | 20861010 | 20961028 |
| listener_005 | 20861011 | 20961029 |

  Order-derivation constraints carried unchanged from the package builders: the two byte-identical presentations of a DSS unit are non-adjacent; non-catch target positions counterbalanced (base: n_left ∈ {7,8} of 15 drawn per listener; wave-2: exact 9/9 of 18); catches keep the registered target-position pattern (p1/p2/p1/p2/p1/p2 by catch order); per-trial option left/right order re-randomized per listener; presentation_index re-computed in the per-listener final order.

### 17.2 Package structure (stimuli byte-identical; only order differs)

`rq_gt_pair/l6_jui01_panel/listener_00X/` (X = 2..5) each contain: the two per-listener sheets (`g1c_l6_jui01_panel_l00X_base.html`, `g1c_l6_jui01_panel_l00X_wave2.html`) and the SEPARATED per-listener keys (`l6_jui01_panel_l00X_keys.json`). **Audio is NOT copied**: sheets reference the current package wavs by relative path (`../../l6_jui01/dss_01.wav`, `../../l6_jui01_wave2/w2_dss_01.wav`) — byte-identity is by construction (same files), and the builder sha16-verifies every referenced wav against the CURRENT package keys (fail-closed on any mismatch). The builder performs **zero render calls**. Panel-root `rq_gt_pair/l6_jui01_panel/README.md` documents distribution (see 17.6).

- **Sheet contract (per listener, per session):** same neutral 目标字 task and instructions as the current packages (no dimension labels, no phonetic jargon, no listener-behavior prompts); the **listener id is PRE-BOUND and immutable** in the sheet (displayed; carried in the export; no free-text id field — mis-typed ids are structurally impossible); export **hard-blocks** on unanswered items; payload `{semantic: 'L6_JUI01_RUN', session: 'l6_jui01_panel_l00X_base'|'l6_jui01_panel_l00X_wave2', listener: 'listener_00X', listener_index: X, panel: 'l6_jui01_panel', ts, seed, answers}` — the `session` field carries the panel identity (the semantic stays the registered `L6_JUI01_RUN` so the imported scoring cores run UNMODIFIED on panel payloads — machinery identity with zero adapters; the session + seed + listener-binding guards provide all separation); answers filename `g1c_l6_jui01_panel_l00X_base_answers.json` / `..._wave2_answers.json`. `ts` + listener id = the **ATTESTED provenance** (an answers file without both is UNATTESTED and must not be pooled).
- **Machine gates at build (per listener, per session):** G-P1 stimulus integrity (every referenced wav sha16 == the sha16 recorded in the current package keys; counts 16 base + 15 wave-2); G-P2 trial-set identity (the per-listener trial MULTIsET equals the package trial multiset — same wavs/kinds/units/option pairs; only order and per-trial option positions differ); G-P3 order validity (non-adjacency, counterbalance records, per-listener seed disjoint from every other panel seed and both package seeds); G-P4 sheet checks (leak = 0 with the §7 token list; node-checked JS — syntax + behavioral harness incl. hard-block, seed field, listener binding; synthetic-responder self-test per sheet: identity-perfect admissible, position-stereotyped and always-Other inadmissible). Builder verdict: `READY_FOR_DISTRIBUTION` only if every gate passes; else `GATE_FAIL` (fail-closed; nothing ships).

### 17.3 Validity — Ruling-(i) gate per listener

A listener-session is valid iff the registered session guards pass with the CURRENT rulings: catches **≥ 4/6** (Ruling (i)) WITH the mandatory **catch-mainline coherence note** — the panel scorer COMPUTES the coherence statistic (among failing catches, the fraction whose unit is also a non-recognized mainline unit; `no_failures` recorded when 0) and attaches it to every verdict row; coherence is REPORTED, never a separate blocking threshold (no new numeric gate). Base sessions additionally require the natural-reference guard ≥ 4/5 (NO_VERDICT_BASELINE_UNHEALTHY otherwise). **A listener is PANEL-VALID iff BOTH sessions are valid and both answers files are ATTESTED.** Invalid/unattested listeners are recorded (first-class evidence) and excluded from pooling.

### 17.4 Pooling and the formal P-A verdict (registered rule)

- **Pooling unit:** the UNIT-level STRICT recognition result (both byte-identical presentations answered target — §10/§16.7 machinery, imported unchanged). **Pooled base rate = Σ listeners(units recognized base) / (5 · N_valid); pooled wave-2 rate = Σ(units recognized wave2) / (9 · N_valid); pooled natural rate (base only) = Σ(natural units correct) / (5 · N_valid).** Pooled Wilson 95% CIs on exactly these counts. Per-listener rates and per-unit across-listener breakdowns are reported alongside; **single-listener results stay DIRECTIONAL (tagged listener_directional)** and never enter a formal claim alone.
- **Formal verdict clauses (fixed here):**
  - **B1 (base rate):** pooled base ≥ 0.70.
  - **B2 (base non-inferiority):** pooled base ≥ pooled natural − 0.15 (the natural line exists in the base session only).
  - **W1 (wave-2 rate):** pooled wave-2 ≥ 0.70 (the non-inferiority clause is NOT EVALUABLE for wave-2 — no paired natural line, §16.5, registered).
- **`P-A_PASS` iff B1 ∧ B2 ∧ W1; else `P-A_FAIL`.** Per-session sub-verdicts (`P-A_BASE_PASS/FAIL`, `P-A_WAVE2_PASS/FAIL`) are emitted with the clauses spelled out. The verdict line cites N_valid and the pooled CIs.
- **Partial-panel guard (fail-closed):** until **≥ 5 panel-valid listeners** exist, the scorer verdict is **`NO_VERDICT_PANEL_INCOMPLETE`** — regardless of how favorable the partial pooled numbers look (a favorable partial pool is never citable as a formal result; it stays descriptive). If ≥ 5 listeners submitted but fewer than 5 are panel-valid, the verdict is likewise `NO_VERDICT_PANEL_INCOMPLETE` with a "valid-panel incomplete — recruit replacements" note.
- **No thresholds are created or moved by this amendment beyond the §9 rule it executes** (0.70 / −0.15 / ≥4/6 / ≥4/5 are all previously registered; their panel combination is fixed here before any panel data exist).

### 17.5 Scorer (`score_l6_jui01_panel.py`)

Scans listener_001 results from the CURRENT packages (re-scored through the imported base/wave-2 cores — machinery identity) and listener_002..005 from the panel dirs; emits per-listener validity + unit-level results + coherence notes, pooled rates with Wilson CIs, the clause table, and the guarded verdict. Guards carried: answers contract (semantic/session/seed per listener-session), listener binding (answers file listener id must equal the keys' registered listener), seed-mismatch guard. **Built-in self-test on synthetic answers (5 synthetic listeners, temp dir, deleted after)** must pass BEFORE any real panel answers are scored: it asserts P-A_PASS on strong synthetic data, P-A_FAIL on weak data, `NO_VERDICT_PANEL_INCOMPLETE` at N=4, and both binding/seed guards firing.

### 17.6 Distribution (pending principal go)

Panel-root `rq_gt_pair/l6_jui01_panel/README.md` (written at build): HTTP root `rq_gt_pair`, port **8783** (the registered serve convention); each listener opens their own URL (`/l6_jui01_panel/listener_00X/g1c_l6_jui01_panel_l00X_base.html` then `..._wave2.html`); completes both sessions in order; **exports both answers JSON files and saves them into their own listener dir**; the operator collects nothing by hand. Keys are not linked from any sheet. **Distribution itself awaits the principal's go** — the package is registered READY, not distributed, by this amendment.

### 17.7 Explicitly out of scope

No renderer/geometry/carrier/template change; no re-render of any stimulus; no change to the current package sheets/keys/scorers (byte-untouched); no backfilling of the archived INVALID first run (PR-8 stands); no new unit sets; no modification of the §10 strict rule, the Ruling-(i) gate, or the P-A constants (0.70 / −0.15); no cross-track DVI adjudication inside the panel scorer; no formal verdict below N=5 valid listeners.


## N≥5 Panel Design (2026-10-24) — formalization of the JUI findings

**Panel:** N≥5 listeners (001 + ≥4 new). Each listener completes BOTH sessions (base 21 + wave2 24, ~15 min total). Per-listener presentation orders (fresh seed = base package seed + listener_index); stimuli BYTE-IDENTICAL to the current packages (only order differs). ATTESTED provenance required (listener id + ts). Validity per listener per session = catch ≥4/6 with the catch-mainline coherence note (Ruling (i)).

**Formal P-A verdict (pooled, N≥5):** pooled unit-level STRICT recognition with Wilson 95% CIs; **P-A_PASS** = pooled ≥0.70 AND non-inferior to the pooled natural-reference line (δ=0.15; base session only — wave2 has no natural line, registered); otherwise **P-A_FAIL**. Below N≥5: NO_VERDICT_PANEL_INCOMPLETE. Single-listener results stay directional. Per-unit pooled table + the two-mode decomposition (substitution vs non-attribution) reported.

**Deployment:** per-listener directories rq_gt_pair/l6_jui01_panel/listener_002..005/ (sheet + answers export); keys separated; server :8783; distribution README. Panel scorer: score_l6_jui01_panel.py.


## Panel-Gate Re-Registration + Formal P-A Verdict (2026-10-25, principal ruling (a))

**Ruling (a):** for NON-PRINCIPAL listeners, session validity = ATTESTED (listener id + ts) + full answering; catch scores become DESCRIPTIVE rows (the Ruling-(i) ≥4/6 gate is PRINCIPAL-CALIBRATED — panel data showed naive listeners at 2-4/6 on the same stimuli with catch failures on the SAME units as their main-line failures, i.e. coherence holds but the threshold is skill-calibrated). The principal's own sessions retain the Ruling-(i) gate.

**FORMAL P-A VERDICT (issued under this re-registration, N=5 listeners, 8+2 sessions, all ATTESTED): P-A_FAIL.** Pooled unit-level recognition ≈ 0.34 (19/56 unit-sessions) << 0.70; non-inferiority to the natural line not approached. Confusion structure: the e/i→a substitution axis is 5/5-listener universal (de/di 0/5 each, all substitution); mode shift 001→panel (other→substitution: naive listeners force-choose onto confusion axes). Evidence: score_l6_jui01_panel_out.json (regenerated under this gate).

**Rendering-version freeze for listening:** the render state at head 64501b7 is the FROZEN baseline for all future quality comparisons; no new render enters any listening test without passing the Entry Specification gates (docs/design/DSS_Rendering_Quality_Experiment_Entry_Specification_20251025.md — Gate 0 developer self-check / Gate 1 ASR+objective pre-screen (SoulX-Singer preprocess model) / Gate 2 small-scale rapid listen / Gate 3 formal panel; adopted project-wide 2026-10-25 per the principal's ruling — applies to rendering-quality experiments mandatorily, other experiments by reference).
