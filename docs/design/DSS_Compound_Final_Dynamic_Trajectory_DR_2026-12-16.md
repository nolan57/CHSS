# DSS Compound-Final Dynamic Trajectory — Method Candidate DR/Plan (2026-12-16)

> Status: **ADOPTED (2026-12-16, R-10 owner ACCEPT).** C1 was executed as evidence, accepted blanket by the owner, and adopted into the canonical sentence path with a named golden re-bless. pcf1 files, adopted carriers, renderer defaults, `a44_of`/`LAT_RATE` and the geometry contract remain unchanged.
> Authority: `docs/rulings/DSS_Development_Charter.md` (§4.1, §4.2, principles 1/2/5/7/8/10), `docs/status/DSS_Phase1_Baseline_Conflict_List_2026-12-16.md`, `docs/status/EXPERIMENT_LOG.md` R-9 / R-8.
> Scope: representation/method for compound finals only (`ei, ai, ui, aau, eoi, ou, au, iu`). No change to adopted monophthong L3 carriers (`a/e/i/o/u`), no C++ migration, no renderer-default/length unification.

## 1. Problem (evidence)

R-9 (2026-12-15, MIXED / no blanket adoption) evaluated three static arms at 0.145 m for each compound final: `current` (zh geo-lib static profile, as shipped on the sentence path for these finals), `L0` (unconstrained 44-segment refit to PolyU targets at 0.145 m), `prior/L3` (physiological-prior refit at 0.145 m).

Observed:
- Owner global note: "L0和Prior相近" (L0 and Prior sound similar).
- Per-final: `current` better = `ei, ai, aau`; `L0/Prior` better = `eoi, ou, au`; none like it but L0/Prior relatively closer = `ui`; none like it = `iu`.
- No blanket adoption. Static-nucleus refit at 0.145 m is not a safe blanket source.

Objective context (diagnostic, not a verdict):
- All 8 finals are representable inside the frozen 19-node contract at 0.145 m within 1% formant error (L3 row; worst max|delta| 3.4 Hz; projection worst ratio 1.041–1.196). Representability is not the blocker.
- The canonical sentence path (`render_sentence_runtime.build_sentence`) renders a compound final as **one static 44-segment geometry** for the whole stable phase (40 transition frames + 200 ms stable, 1 unique shape per final). This is a static-nucleus approximation.

Conclusion: the remaining perceptual gap is not explained by 19-node representability and is not fixable by another static-nucleus parameter sweep. The method must change.

## 2. Physical / representation hypothesis

**H1 (primary).** A Cantonese compound final is a time-varying articulatory gesture, not a static vowel nucleus. Rendering it as one static geometry collapses the vowel-quality trajectory that carries final identity; therefore a geometry trajectory (dynamic, continuous) is the minimal representation change to test.

**H2 (secondary, diagnostic).** The R-9 split is consistent with target/trajectory mismatch: finals whose static current nucleus happens to sit near a perceptually acceptable compromise (`ei,ai,aau`) resist a different static nucleus, while finals needing a clearer movement/endpoint (`eoi,ou,au,ui,iu`) are not satisfied by any static nucleus.

**Falsifier for H1:** a pre-registered dynamic-trajectory candidate fails to improve or clarify owner judgment relative to the matched static control on the finals where R-9 shows "none like it"/relative preference, under the same length/F0/loudness/onset-coda conditions.

## 3. Candidate set (one set at a time)

Only one method family is authorized for the first evidence pass: **C1 = two-anchor geometry trajectory in the existing geometry space**.

| ID | Candidate | Mechanism | Status |
|:--|:--|:--|:--|
| C0 | Static current (control) | Existing single static geometry per final, exactly as current sentence path renders it | control, no change |
| C1 | Two-anchor dynamic trajectory | Render the final as a continuous interpolation between a declared onset anchor geometry and offset anchor geometry over the final's stable duration; anchors are existing/adopted geometry objects or pre-registered solved anchors; interpolation is in geometry space (a19 or a44, declared) with the existing continuous render path | candidate (evidence only) |
| C2+ | (reserved) | Multi-anchor / formant-targeted trajectory / coarticulation-conditioned gesture | NOT authorized until C1 evidence + owner ruling |

C1 is deliberately minimal: it changes representation (static -> time-varying) without adding a new renderer, new optimizer family, or new learned component. It tests H1 directly.

## 4. Per-final handling (pre-registered, no blanket adoption)

R-9 constrains per-final treatment; no final is auto-promoted.

| Final | R-9 owner result | C1 handling rule | Adoption rule |
|:--|:--|:--|:--|
| ei | current better | C0 = current (control). C1 only as an explicitly-labelled diagnostic arm; do not replace current without owner ACCEPT. | keep current unless owner ACCEPTs C1 over C0 |
| ai | current better | same as ei | same |
| aau | current better | same as ei | same |
| eoi | L0/Prior better | C1 diagnostic anchors selected from physically-motivated endpoints (declared before render); compare C0 vs C1; also keep an L0/Prior-static reference arm for disambiguation only | owner ACCEPT required; no auto-pick L0 vs Prior |
| ou | L0/Prior better | same as eoi | same |
| au | L0/Prior better | same as eoi | same |
| ui | none like it (L0/Prior relatively closer) | C1 is the primary rework candidate; anchors/timing must be declared; include C0 + L0/Prior-static references | no adoption unless owner ACCEPT |
| iu | none like it | same as ui | same |

Disambiguation rule: where R-9 says "L0/Prior more like it" but not which, the next listen must present the relevant arms labelled and record a per-final preference/ACCEPT; "similar" is not adoption.

### 4.1 Anchor declaration table (must be finalized before render)

Endpoints below use existing adopted female-L3 carriers (`pcf1_yue_l3_female.json`: a/e/i/o/u @0.145 m) where the final is a transparent diphthong of those vowels. Where an endpoint is not an adopted carrier, the anchor must be declared explicitly (named source + rationale) before rendering; "guessing" is forbidden.

| Final | Proposed onset -> offset anchor | Anchor source status | Notes |
|:--|:--|:--|:--|
| ei | `e_L3` -> `i_L3` | both adopted | straightforward diphthong |
| ai | `a_L3` -> `i_L3` | both adopted | straightforward |
| au | `a_L3` -> `u_L3` | both adopted | straightforward |
| ou | `o_L3` -> `u_L3` | both adopted | straightforward |
| iu | `i_L3` -> `u_L3` | both adopted | owner rejected all static arms; trajectory is the rework hypothesis |
| ui | `u_L3` -> `i_L3` | both adopted | owner rejected all static arms; trajectory is the rework hypothesis |
| aau | `a_L3` -> `u_L3` (long-a nucleus then u glide) | both adopted, **timing/weighting must be declared** | not the same as `au`; onset dwell/ratio is part of the hypothesis |
| eoi | `eoi_l3_static` -> `0.5*i_L3+0.5*u_L3` (front-rounded-close proxy) | onset = solved L3 eoi nucleus @0.145 m (reference, not adopted carrier); offset = declared proxy (not an adopted carrier) | Cantonese [oey]: proxy is explicit and non-tuned. Manifest records sources. If owner rejects, proxy endpoint is a recorded negative hypothesis, not silently retuned. |

No anchor in this table is adopted by writing it here; it is a pre-registration of the *candidates to test*. The final column values used by any render script must be copied into the evidence manifest.

## 5. Variables / controls / invariants

**Controlled (fixed within a comparison):**
- identity tract length 0.145 m (sentence/canonical context) and the same length used for all arms in that comparison;
- sample rate / render path / loudness normalization used by the audition builder;
- F0 contour, duration, onset/coda context, tone, syllable frame;
- same final token and same surrounding phonetic context within one A/B set;
- no change to monophthong carriers, D-YUE-01 anchors, `PHN_DIM`, geometry contract, A12 residual form/declared ceiling, Zbio.

**Independent variable (one method change):** static geometry vs C1 dynamic trajectory (and, inside C1, only the pre-declared anchor pair + timing law for that final).

**Not allowed in this pass:** parameter sweeps over many timing/anchor variants per final; renderer-default/`a44_of`/LAT_RATE length unification; golden/pcf1/canonical carrier edits; new learned model; C++ changes.

## 6. Evidence to produce (before any owner listen / any adoption)

Offline, reproducible, no runtime-default changes:

1. **Anchor declaration table** (per final): onset anchor, offset anchor, source (existing adopted carrier / L3 solved anchor / declared hypothesis), and the physical/phonetic rationale. Written before rendering.
2. **Trajectory render script/output (evidence-only):** renders C0 and C1 (and reference arms named above) as labelled wavs under `DSS_project/audition/` (git-ignored) plus a committed JSON manifest (paths, anchors, timing, length, F0, normalization, hashes/sizes).
3. **Static-vs-dynamic diagnostic numbers** (SIGNAL, not verdict): per-arm formant track summary (F1/F2/F3 at onset/mid/offset), geometry delta norm over time, and 200 Hz band delta/corr vs C0 where useful. No threshold-as-pass.
4. **19-node contract check** for any geometry written as a carrier candidate: `a44 = clip(B @ a19, 5e-6, 2e-3)` representability/max-segment-ratio recorded (same contract as existing gates).
5. **Listening package manifest** with the §4 per-final arm list and a verdict template (ACCEPT/REJECT/UNDECIDED + level + per-final note + answer_original).

All evidence files land in `DSS_project/` and are committed; wavs stay untracked.

## 7. Stop / acceptance conditions

**STOP (hard):** any edit touches frozen contracts without a DR+owner decision (geometry schema, `PHN_DIM`, Zbio, D-YUE-01 anchors, C1/C2/C4/C6/C7, golden unless intended+named). Any claim of improvement without owner verdict.

**NO-GO for adoption:** owner does not ACCEPT; or C1 is worse/unclear vs C0 on the target final; or evidence is not reproducible.

**GO for a single-final adoption candidate (still not adopted):** owner gives ACCEPT (with level) for that specific final's labelled arm, evidence JSON records it, and a separate adoption DR names the exact carrier/render-path change. Golden re-bless happens only in that adoption commit and only if the canonical render changes.

**Automatic non-actions:** no batch adoption across finals; no "L0/Prior similar" -> pick one silently; no default-path switch.

## 8. Execution order (charter §4.1)

1. Land this DR/plan + Phase 1 closeout doc (docs only).  <- this step
2. Build anchor declaration table (per final) and a small evidence-only render script for C0/C1 (+ named references). No pcf1/renderer/golden edits.
3. Run script, commit manifest/diagnostics JSON. Confirm smoke/contract/golden unchanged.
4. Prepare listening package; collect owner verdict per final (EXPERIMENT_LOG R-10+).
5. Only after per-final ACCEPT: draft adoption DR for that final alone.

## 9. What this DR does not decide

- No decision on `ei/ai/aau` replacement (R-9 keeps current).
- No decision on `eoi/ou/au` L0 vs Prior.
- No decision on `ui/iu` final form.
- No sentence-intelligibility fix (C-01 remains separate).
- No C++ / 0.175 m migration.
- No source-layer / female-source 0.16 m reconciliation.

## 10. Files

- This DR: `docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md`
- Phase 1 closeout: `docs/status/DSS_Phase1_Baseline_Conflict_List_2026-12-16.md`
- Evidence script (offline, no canonical-path change): `DSS_project/analyze_compound_final_trajectory.py`
- Evidence manifest (committed): `DSS_project/audition_compound_final_trajectory_out.json`
- Listening package (git-ignored wavs + listen.md): `DSS_project/audition/compound_finals_trajectory_2026-12-16/`

## 11. Evidence pass (2026-12-16, executed)

`python -X utf8 analyze_compound_final_trajectory.py` rendered 8 finals x 4 arms (current/l0_static/l3_static/c1_diph) + 3 ABAB pairs per final = 56 wavs, at 0.145 m / 300 Hz / 240 ms / shared per-final peak gain. No pcf1/carrier/runtime-default/golden/contract changes. Smoke 8/8 after generation.

Diagnostics (SIGNAL, not verdict): C1 moves formants over time as declared (e.g. ei onset 747/2098/3338 -> offset 278/3127/None; ui onset 312/860/3061 -> offset 278/3127/None). Mean|band-delta| c1 vs current ranges 7.1 dB (ei) to 37.6 dB (au) (200 Hz bands >=400 Hz; diagnostic only).

**eoi caveat (declared):** offset is proxy `0.5*i_L3+0.5*u_L3` (front-rounded close), not an adopted carrier. This is a recorded hypothesis; owner rejection of eoi C1 is a negative result for this proxy, not license to silently retune.

## 12. Execution result (2026-12-16, ADOPTED)

**Owner verdict: ACCEPT / matched (blanket, all 8 C1).** Verbatim 「所有C1发音最像最准！」 → `DSS_project/audition_compound_final_trajectory_out.json` `owner_verdict`, `docs/status/EXPERIMENT_LOG.md` R-10. No carrier/pcf1 was edited; the adopted artifact is the **runtime rendering method**, not a new carrier file.

**Adoption commit content.** `render_sentence_runtime.py` gained `C1_COMPOUND_FINALS`, `c1_final_geom`, `c1_final_endpoints`, `_vowel_frame_geom`, `_Timeline.add_stable_vowel`; parametric and template builders both render the declared trajectories; incoming coarticulation uses the onset anchor and nasal-coda coarticulation the offset anchor. Golden `df02d6d4485a6872` → `1efb985abe9a6de8` (named `sound_change` field). Gates: smoke 8/8, contract 7/7, golden PASS, `verify_yue_l3_female_carriers` 10/10, new `verify_c1_compound_finals` 11/11 (anchor freeze). Decision log 2026-12-16.

**Not changed:** pcf1/carrier files, `a44_of`, `LAT_RATE`, renderer default, `TractWaveguide`, 19→44 geometry, `PHN_DIM`, Zbio, D-YUE-01/02/03, C++ engine. Open: isolated-token evidence only (sentence intelligibility R-8 block 2 still open); `eoi` proxy is a recorded non-carrier hypothesis; `oe`/`e` re-cert at 0.145 m.