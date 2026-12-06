# DSS Perceptual-Gate Methodology Review — 2026-11-10

**Document ID:** DSS-REVIEW-PERCEPTUAL-001
**Date:** 2026-11-10
**Status:** REVIEW — findings only; no code or disposition changed by this document
**Scope:** methodology of the Perceptual-Gated listening loop (2026-11-03 arc) and the pressed-axis acceptance round it governs
**Out of scope:** code style, dead code, git hygiene — except where a defect invalidates a measurement
**Verified against:** HEAD `ea0789e` + the staged 2026-11-03 arc

---

## 0. Verdict

**The round has no valid accept authority.**

`DSS_Hypopharynx_Aperiodic_Source_DR_2026-11-02.md` (DR) transfers acceptance to the `pressed_axis_p1` listening session and declares the listener verdict final (DR:209–221). That session cannot produce a valid comparison, for three independent reasons, each sufficient alone:

| # | Failure | Effect |
|:--|:--|:--|
| **1** | Stimuli are not equivalent | Reference is **+6.71 dB** louder moment-to-moment and **30 %** longer at matched integrated LUFS; candidates differ **2.57 dB** among themselves |
| **2** | Blinding is already broken | The "public" manifest names every config, including the hidden reference |
| **3** | Four of six gates measure the wrong quantity | Nothing exists for listener agreement to validate |

The machine-proxy composite that *did* run is invalid by construction — arbitrary unnormalised weights, n=1, no error model — yet it is the sole basis of `PROVISIONALLY ADOPTED: p4` (DR:204). **Both proposed accept authorities fail.** The correct state is *no adoption*, not "pending a listen".

---

## 1. Method

All headline numbers were recomputed from the shipped audio and evidence JSON during this review, not transcribed from any document. Every claim below is reproducible with §7.

Sources read in full: the technical specification (§§1–14), `DSS_Stop_Acceptance_Methodology_Freeze_2026-10-26.md` (IN FORCE), DR §9 (both instances), `verify_perceptual_gates_v1.py` + `_out.json`, `listening_protocol.py`, `build_rating_page.py`, `listening_collect.py`, `analyze_listening_agreement.py` + `_out.json`, `analyze_pressed_axis_round.py` + `_out.json`, `evaluate_pressed_arms.py` + its JSON, the `pressed_axis_p1` session tree, `listening_gate_lifecycle.json`, the anchor manifest, and criteria index §29.

---

## 2. Tier 1 — Instrument validity (fatal)

### F1. The stimuli are not equivalent

Measured from the seven shipped `pressed_axis_p1/*.wav` files (400 ms blocks, 100 ms hop, unweighted RMS; full-integrated LUFS from the manifest):

| code | arm | duration | p50 dB | momentary span | make-up gain |
|:--|:--|--:|--:|--:|--:|
| A | p1 legacy baseline | 4.965 s | −23.08 | 19.94 | −0.36 dB |
| E | p2 tefix | 4.965 s | −22.82 | 20.80 | ~0 |
| D | p3 legacy + tail | 4.965 s | −24.50 | 20.80 | −0.34 dB |
| B | p4 tefix + tail | 4.965 s | −25.39 | 21.47 | −0.14 dB |
| **C** | **real singer (hidden ref)** | **6.450 s** | **−17.24** | **11.20** | **+13.12 dB** |

Three separate confounds:

1. **Reference vs renders: +6.71 dB** in median momentary loudness *at identical integrated LUFS*. The reference's raw integrated level was −29.65 LUFS and it received +13.12 dB of gain; the renders received ≈0.3 dB. BS.1770 integrated loudness equalises the *total*, not the distribution — the reference carries long inter-phrase dips (measured momentary min −58.72 dB) while renders are dense, so equalising the integral leaves the render perceptibly quieter throughout.
2. **Reference vs renders: 30 % longer** (6.450 s vs 4.965 s). Duration is a known naturalness cue and is not held constant.
3. **Candidates vs each other: 2.57 dB spread.** This is the one that matters most, because it directly confounds the 2×2 factorial (te-repair × tail-release) that the round exists to test. The quietest arm is **B = p4** — the arm the DR provisionally adopted.

Spec §4.1 states that differences as small as **0.5 dB** can flip naturalness judgments. Every comparison in the session violates that by 5× or more.

**The sharpest illustration:** criteria index §29 line 1724 defines G17's own loudness criterion as *"effective-LUFS spread across items must be ≤ 0.05 LU (measured 0.000)"*. That criterion **passes exactly** — all seven items sit at −16.53 LUFS — while the perceptually relevant spread is **6.71 dB**. The gate is satisfied on the statistic and violated on the percept. This is the cleanest available demonstration that the loop's loudness control is measuring the wrong quantity, and it is a defect in the *criterion*, not just this session.

### F2. Blinding is broken inside the "public" manifest

`build_rating_page.py:5` describes `session_manifest.json` as the public part — the file a listener may see. It carries `loudness_reports[code].source` with the full render path for **every** code:

| code | disclosed source |
|:--|:--|
| A | `blind_pressed_render/p1_legacy_baseline.wav` |
| E | `blind_pressed_render/p2_tefix.wav` |
| D | `blind_pressed_render/p3_legacy_tail.wav` |
| B | `blind_pressed_render/p4_tefix_tail.wav` |
| **C** | **`yueding_012_data/yueding_441_012.wav`** — the real singer |
| G | `p1_legacy_baseline.wav` — duplicate of A |
| F | `p4_tefix_tail.wav` — duplicate of B |

The manifest's `unblinding_rule` — *"open `session_key.json` only after the response file is complete"* — is therefore moot: the map was published alongside the stimuli, and it additionally announces which two items are the duplicates whose Δ constitutes the reliability measure.

Two compounding leaks:

- The seed (`20261104`) and the item order are both committed, so the code→config map is **recomputable** even with `source` removed.
- `pressed_axis_p1_machine_readout.md` — per-code signal flags that telegraph which arm is bad on which axis — is staged in the same tree, one directory from the rating page.

Given F3 below, prior-information leakage is not an alternative explanation for a future reversal; it is the default one.

### F3. The reliability instruments are blind to the error class that actually matters

The IN-FORCE methodology freeze (§0) records the decisive fact: a **single subject produced `0/24` → `22/24 = 0.917` on byte-identical audio** after nothing but instrument changes (randomised option order, written convention, practice with feedback). Its stated conclusion is that **100 % reversal can be pure instrument**, and that **duplicate items cannot detect it** because the subject's rule is internally consistent.

The protocol's entire reliability apparatus is duplicates + hidden-reference rank + (never-run) test–retest. Every one of these measures **stability**, none measures **criterion validity** — precisely the blind spot the freeze documents. Spec §4.2 concedes this in prose ("cannot detect systematic bias") and defers to an external-listener alignment check that is `TBD` in §13 and has never been run.

The loop's own governing document therefore already knows the single-listener verdict is not defensible, and the DR assigns it final authority anyway.

### F4. No gate decision exists to validate

Gate records emit `status ∈ {EVIDENCE_ONLY, UNMEASURABLE, NOT_APPLICABLE}` and every `threshold` is literally `null` (`verify_perceptual_gates_v1.py:485`). There is no PASS/FAIL anywhere in the gate layer.

Spec §11 defines loop success as agreement between **gate decisions** and listener judgments. The schema cannot express a decision. The decision rule was instead improvised inside the analyser (`analyze_listening_agreement.py:39-47`) — so the object being "validated" is not the object that was specified or built.

---

## 3. Tier 2 — Construct validity (gates measure the wrong quantity)

### C1. Tone–melody coherence computes the wrong comparison, and is saturated

`verify_perceptual_gates_v1.py:442-443` compares `render_dir_sign` to **`ref_dir_sign`** — render vs reference. Spec §8.3 requires **lexical tone direction** vs **melodic direction**. Recomputed from the shipped per-token rows:

| item | reported (render↔ref) | spec quantity (render↔lexical) |
|:--|--:|--:|
| render_baseline | 0.917 | 0.167 |
| render_p1_legacy | 0.917 | 0.250 |
| render_p2_tefix | 0.917 | 0.167 |
| render_p3_legacy_tail | 0.917 | 0.167 |
| render_p4_tefix_tail | 0.917 | 0.167 |

Two independent failures in one number:

- **Wrong quantity.** It is a near-duplicate of the tone-contour dimension, not 协音. `lexical_direction` is emitted per token and then used in **no statistic**.
- **Zero variance.** 0.917 for all five items including the baseline. It contributes a constant to every composite and cannot rank anything. The `≥ 0.90` gate rubber-stamps a quantity nobody has measured.

Note the arithmetic trap: at 12 tokens, and with `TONE_DIRECTION` collapsing six tones into three directions, several tokens are classed "level" against a melody that is mostly rise/fall. The spec's quantity is *structurally hard* to score high on this material — which is itself an argument that the threshold was written for a different representation than the one implemented.

### C2. Jitter is an analyser artifact

`jitter_pct_median = 0.579` for **all six items, human singer included**. 0.579 % = 10 cents = exactly `pyin`'s default 0.1-semitone resolution. The metric reports the tracker's bin width, not the voice's perturbation.

### C3. "Six dimensions" is five signals

`verify_perceptual_gates_v1.py:305-308` assigns `hnr_db_median` and `spectral_tilt_db_per_khz` from `rec["pressed"]` into `rec["breathiness"]` verbatim. Values are identical to two decimals for every item:

| item | pressed HNR | breathiness HNR |
|:--|--:|--:|
| reference_real | 6.67 | 6.67 |
| render_p1_legacy | 5.96 | 5.96 |
| render_p2_tefix | 6.95 | 6.95 |

Pressed phonation and breathiness — the two core voice-quality dimensions, and the two that G16's description advertises separately — are one measurement counted twice. Both composites then weight HNR again. Any "6-gate" claim, including the README decision-log entry, overcounts by one.

### C4. Coda burst measures the next syllable

`m_burst = (rms_t > t1c + 0.002) & (rms_t <= t1c + 0.032)` (`:346`) opens 2 ms **after** syllable end. Where the next syllable begins immediately — which is the case for 日→天 and 不→出 in this lyric — the window captures the *onset of the following syllable*, not any release burst.

The evidence is self-indicting: the reference reads `burst_excess_db` 16.73–22.56 dB. A "no audible burst" target cannot produce 22 dB of post-closure energy; the machine readout itself notes onset contamination as the baseline. The composite's `max(0, render_max − ref_max)` clamp then yields **0.0 for all four arms** — structurally inert, and the one gate the round's narrative treats as active.

### C5. HNR is biased and not comparable to literature

`hnr_frame` divides the lagged autocorrelation by **full**-frame energy while the numerator sums only the N−lag overlapping pairs, scaling r by ≈(N−lag)/N ≈ 0.86 at 300 Hz — a low bias of roughly 4 dB. Consequence: every item, including the human singer, reads 5.94–6.95 dB, and the analyser's `> 5 dB` flag cannot be compared to Praat or to any cited literature. The pressed-axis literature audit's H1-H2 reasoning rests on values from a different instrument.

### C6. The only "anchor" present violates §4.3 discriminability

Spec §4.3 requires an anchor to be "extreme on its intended dimension and within distribution on others". The hidden reference differs from the renders on loudness (+6.71 dB), duration (30 %), and noise floor. It is an anchor in name only; it cannot isolate any dimension.

---

## 4. Tier 3 — Statistical and decision validity

### S1. The design cannot clear its own promotion bar

§3.2 requires specificity **≥ 0.75** for ADVISORY→SOFT. With n = 4 scored items, perfect specificity (4/4) gives a Wilson 95 % lower bound of **0.51**. §5.2 requires ≥5 anchors per deviation mode. The session is ~3× short of the minimum, and no amount of data quality fixes a sample this small — the gate lifecycle is structurally unreachable from this instrument.

### S2. Circularity, and a degenerate gate matrix

§11 makes success = gate↔listener agreement; §5.4 makes `CALIBRATED` depend on listener labels; §5.2/§12.6 require anchors before activation. `anchor_count = 0` in every lifecycle row.

Agreement is therefore being measured on uncalibrated gates, using invented thresholds, against four items whose gate vectors are **identical** — all four read pressed = pass, breathiness = pass, tail = FLAG, coda = FLAG, tone = pass, coherence = pass. The gate matrix has **zero entropy**: at most one cell of each 2×2 is estimable, which is exactly the degenerate shape already present in the output (`tp = 0`, `fn = 0`, `sensitivity = null` in all six dimensions). Even with perfect ratings, this instrument would report the same numbers it reports now.

### S3. The rating scale has an unrecoverable default, colliding with the decision rule

- Untouched sliders export as **50** (`build_rating_page.py:152`).
- `state.untouched` exists in the page's JS but is **not exported** (`buildPayload`, :294-308).
- `listening_collect.py:48-53` type-checks only, so any page export is "complete" — the completeness gate is a no-op by construction.
- The decision rule is `rating < 50` (`analyze_listening_agreement.py:35`).

Together: a skipped cell is indistinguishable from a deliberate 50, and every skipped cell is silently scored as **"no problem"** — a systematic false-negative bias in the one statistic the loop rests on. The 50 cut is invented in code, appears in no registration document, and the pre-registration discipline the freeze mandates (M6) forbids choosing a criterion after seeing the design.

### S4. No error model on the composite

n = 1 render per arm. Rank 1 = 5.648, rank 2 = 5.905 — a **4.55 %** margin — with no repetitions, no confidence interval, no seed variation. An ordinal ranking is nevertheless reported, and adoption follows it. A 4.5 % gap on a hand-weighted sum of biased estimators is not a ranking; it is an ordering of noise.

### S5. "The batteries disagree / INCONCLUSIVE" is a weighting artifact

Both composites score **the same four files**. They differ only in arbitrary normalisation — the tail term is `0.002·|Δslope|` in one and `Δ/100` in the other (a ~5× difference in effective weight) — and in reference choice (`real.wav` vs `yueding_441_012.wav`). `5·dVoiced` contributes a near-constant **+1.02** to every arm: 0.2 % of the variance spread over 15–18 % of the scale.

A rank flip between two invented weightings is a statement about the weights, not the audio. **No sensitivity analysis exists**, so the round's own headline verdict — "two independent batteries disagree, INCONCLUSIVE, LOW confidence" — is uninformative, and the word "independent" overstates it: independent metric families on identical data, not independent observations.

Separately, the tail axis in one battery is referenced to **−299.6 dB/s**, i.e. a third of a dB-per-millisecond sustained across a 300 ms window — which is the boundary of the note sitting inside silence. The entire tail axis in that composite is "which arm is nearest a broken reference value".

### S6. Multiple comparisons unmanaged

Six dimensions × (sensitivity / specificity / agreement), no correction. The freeze prescribes Holm for the stop task (§3); nothing equivalent exists here. Family-wise error at α = .05 is ≈ 26 %.

### S7. The §11 hold-out rule is violated

§11 requires hold-out samples from **different songs** with near-duplicates excluded by an embedding-distance threshold. The session is four configs of one song differing by two binary switches — near-duplicates by the spec's own definition. No embedding-distance tool exists in the repo, so the exclusion rule is unimplementable as written. `holdout_sampling_rule.status = LIMITATION_RECORDED` is honest, but it means the agreement numbers cannot support §11 at all.

### S8. Order is perfectly confounded with the arm

One presentation per arm, fixed page order, all seven sliders visible simultaneously and pre-set to 50. A monotone drift (fatigue, anchoring, scale creep) maps 1:1 onto the factor levels. Only two duplicate pairs probe drift, and they cover p1 (positions 1→6) and p4 (4→7) only. §4.1's "randomised within session" does not de-confound a single presentation per item.

---

## 5. Tier 4 — Governance and record integrity

### G1. Adoption precedes its own declared authority

DR:204 records `PROVISIONALLY ADOPTED: p4`. DR:209–221 then declares the composite "corroborating SIGNAL evidence only" and the listening session the final authority. The same paragraph adopts on the composite and demotes it. Additionally, DR:197–198 credits "tail-release main effect: decisive" to the tail slope — but the tail term contributes only **0.25** of the 1.06 composite gap between rank 1 and rank 3; shimmer and H1-H2 do the work. The stated mechanism is not the operative one.

### G2. Duplicate §9 headings

The DR contains two `## 9.` sections (lines 127 and 140). The first is titled "listening PENDING" and states "**No adoption decision before the owner listen**" (DR:137–138) — now false on both counts, and in direct contradiction with §9.3.

### G3. Advisory is permanent, and knowingly so

`anchor_count = 0` in every lifecycle row; the coda place classifier is `NOT_BUILT`; §13 owners are literally `TBD`; lifecycle owners are "DSS core" (a team, not a person). §2.7 forbids advisory from being a resting place.

The `2026-11-30` target for pressed phonation requires ≥15 sung anchors *plus* a trained classifier — three weeks, no owner, no acquisition plan, and no route to either. Targets that cannot be met are a false record, not an aspiration.

### G4. One committed output is not evidence

`analyze_listening_agreement_out.json` carries `data_status: SYNTHETIC_SELFTEST`, and the synthetic collect file it reads no longer exists on disk. The committed output cannot be regenerated from the committed tree.

### G5. Percept→signal binding is undeclared and lossy

The binding exists only as `DIM_MAP` inside the analyser, across three naming layers (`coda_integrity` / `entering_tone_coda_integrity` / 入声字完整性). `naturalness` is collected in the sheet and the page but absent from `DIM_MAP`, so the one LISTENER-class dimension is silently never analysed — no warning, no count. The loop's only non-Goodhart dimension produces data that is discarded.

### G6. No sentinel anchors

§5.3 requires frozen sentinel anchors to measure pipeline drift. None exist, while this arc flipped a renderer default (`te_step_legacy`). Byte-invariance is a different control: it proves the default-off path is untouched, not that a gate boundary has stayed put.

---

## 6. Corrections to the first-pass critique

Recorded so this review is not read as stronger than the evidence supports. These claims were made during review and **withdrawn or downgraded**:

| Claim | Disposition | Why |
|:--|:--|:--|
| Coherence measures "the inherited input melody" | **Dropped** — wrong mechanism | It measures render↔reference. Conclusion (saturated, wrong quantity) stands; explanation was wrong |
| Burst became a render-vs-reference comparison | **Dropped** — wrong mechanism | The gate *is* absolute (`:362-363`). The defect is a **window** bug |
| Scale omits verbal anchors "despite citing MUSHRA" | **Dropped** | §4.2 explicitly discloses the MUSHRA departure. Page does label 0/50/100; what is missing is *audio-referenced* anchors |
| Violates freeze rule M6 | **Downgraded** | M6's binding scope is the stop-perception task, and `docs/` is not under version control — "pre-registered" is unprovable for any document here. Correct phrasing: violates the repo's pre-registration discipline |
| Rank-adjacent p4 adoption is arbitrary | **Downgraded** | DR:204 drops `dTilt` as a known non-discriminator *before* adopting, and excluding dTilt does make p4 rank 1. The error is post-hoc criterion change on an uncalibrated composite |
| G16/G17 became their own acceptance criterion | **Downgraded** | DR:213–219 explicitly demotes them. Blast radius is small: `te_step_legacy=False` was already the code default, and tail-release has no production path |
| Seed variation would change the renders | **Dropped** | The renderer is deterministic by design; the real gap is estimator error, not seed error |

---

## 7. Reproduction

```bash
cd DSS_project

# F1 — momentary distribution vs integrated LUFS (the 6.71 dB / 2.57 dB spreads)
python -X utf8 - <<'PY'
import soundfile as sf, numpy as np, json
m=json.load(open('listening_sessions/pressed_axis_p1/session_manifest.json',encoding='utf-8'))
for c in m['codes']:
    y,sr=sf.read(f'listening_sessions/pressed_axis_p1/{c}.wav',dtype='float64')
    if y.ndim>1: y=y.mean(1)
    w,h=int(.4*sr),int(.1*sr); n=1+(len(y)-w)//h
    db=20*np.log10(np.maximum([np.sqrt(np.mean(y[i*h:i*h+w]**2)) for i in range(n)],1e-12))
    print(c, round(len(y)/sr,3), round(np.percentile(db,50),2))
PY

# C1 — reported vs spec coherence, and C3 — pressed/breathiness duplication
python -X utf8 - <<'PY'
import json
o=json.load(open('verify_perceptual_gates_v1_out.json',encoding='utf-8'))
g={x['dimension']:x for x in o['gates']}
for name,b in g['tone_melody_coherence']['per_item'].items():
    r=[x for x in b['rows'] if x.get('status')=='OK']
    a=sum(x['render_dir_sign']==x['ref_dir_sign'] for x in r)/len(r)
    s=sum(x['render_dir_sign']==x['lexical_direction'] for x in r)/len(r)
    print(f'{name:<22} reported={a:.3f} spec={s:.3f}')
PY

# F2 — the blinding leak
python -X utf8 -c "import json;m=json.load(open('listening_sessions/pressed_axis_p1/session_manifest.json',encoding='utf-8'));[print(k,m['loudness_reports'][k]['source']) for k in m['codes']]"
```

---

## 8. Remediation

Ordered by dependency. Nothing in (b) is worth doing before (a) is recorded, because (a) is what stops the invalid conclusions from propagating.

### (a) Withdraw claims the evidence cannot carry

| # | Change | File | Acceptance test |
|:--|:--|:--|:--|
| a1 | `PROVISIONALLY ADOPTED: p4` → **no adoption**; composite invalid by construction, p4 is one candidate | DR:204 | `grep -r "PROVISIONALLY ADOPTED" docs/` empty; README/index rows updated in the same commit |
| a2 | Collapse the duplicate `## 9.`; retire the false "listening PENDING" heading | DR:127, 140 | one §9; no stale PENDING in the DR |
| a3 | Mark `pressed_axis_p1` **VOID** with reasons (stimulus mismatch, blinding, n=4) | session manifest | manifest carries `session_validity: VOID(reasons[])` |
| a4 | Mark the agreement output `NON_EVIDENCE_DEGENERATE`; add a guard refusing to score a gate matrix with <2 distinct flag columns | `analyze_listening_agreement.py:103-152` | run exits non-zero with `NO_DISCRIMINABLE_GATE_VARIANCE` |
| a5 | Strike `coherence 0.917` and "tail mean dev +38.5 dB/s corroborates forensics" as evidence | criteria index §29 (1723), lifecycle `current_evidence` | no document cites either as evidence |
| a6 | §29: G16/G17 are **instrument prototypes that issue no decision**; fix the `§2.6` mis-citation (advisory lives at §1/§3.1, not §2.6) | `VERIFICATION_CRITERIA_INDEX.md:1719-1724` | §29 contains "issues no decision"; no `§2.6` reference in that block |
| a7 | G17's loudness criterion must be restated on a distributional statistic (momentary p50 spread), not integrated LUFS spread — the current form passes at 0.000 while the percept differs by 6.71 dB | criteria index 1724 | criterion names the statistic and the measured value; 6.71 dB would fail it |

### (b) Rebuild before any further listening round

| # | Change | File | Acceptance test |
|:--|:--|:--|:--|
| b1 | **Stimulus equivalence**: common excerpt, duration ±50 ms, active-region momentary p50 ±1 LU, asserted at build | `listening_protocol.py:206-235` | build fails unless duration spread ≤ 0.05 s **and** p50 spread ≤ 1.0 LU |
| b2 | **Real blinding**: move `source` into the key; derive codes from a secret rather than a committed seed; keep the readout outside the session tree until judging | `listening_protocol.py:247-297`, `build_rating_page.py:5` | `blind_audit.py` fails if any committed file carries a config token **or** if the map can be recomputed from seed + order |
| b3 | **Decision function in the gate**: emit `decision ∈ {PASS, FAIL, UNMEASURABLE}` + `threshold_id` / `direction` / `unit`; register every threshold; delete `DIM_MAP` | `verify_perceptual_gates_v1.py:476-568`; new `gate_preregistration.json` | `--audit` fails if any used threshold is unregistered; analyser reads only `gate["decision"]` |
| b4 | **Fix the four instruments**: burst window bounded by next-syllable `t0` else `UNMEASURABLE`; coherence per §8.3 with a threshold compatible with a 3-way representation; HNR denominator on overlapping segments; drop or replace jitter | `verify:346, 442-443, 166-174, 294-302` | `selftest_instrument` separates (ref, gain-shifted ref, degraded ref); fails on any saturation |
| b5 | **Rating instrument**: export `untouched` + `play_counts`; require explicit confirmation of a retained 50; audio-referenced 0/50/100; mandatory pre-block of 3 known-order items per dimension with feedback, void on <2/3 | `build_rating_page.py:152, 294-308`; `listening_collect.py:39-73` | export carries `untouched`; collect rejects unconfirmed cells; page cannot export before the pre-block passes |
| b6 | **Power pre-registration**: minimum n per dimension for §3.2 (n≥12 for LB 0.75; n≥20 for 0.84) and ≥5 pos/5 neg per §5.2; asserted at build | spec §5.2/§11 + registration doc | `build_session` asserts n ≥ registered minimum |
| b7 | Put `docs/` under VCS (or commit `docs_hashes.json` per evidence commit) | repo root | spec/freeze/DR/criteria-index versioned or hash-pinned |

### (c) Cheap salvage — no new data

| # | Change | Why it pays |
|:--|:--|:--|
| c1 | Add `weight_sensitivity`: Dirichlet/log-uniform draws (~20k), report top-1 probability and the flip point; generate the verdict from stability numbers | Converts "INCONCLUSIVE" into a defensible partial claim and forces "A beats B" to require top-1 ≥ 0.95 |
| c2 | One tail definition, one reference; drop the degenerate −299.6 dB/s baseline | Determines whether the battery disagreement is real or two incompatible tail definitions |
| c3 | Move `5·dVoiced` out of the sum into a reported covariate | Removes a +1.02 constant that inflates the scale |
| c4 | Recompute coherence the spec's way (0.167–0.25, §7) | One line invalidates the `≥ 0.90` gate outright |
| c5 | Promote hidden-ref rank and duplicate drift to pre-registered pass/fail; report drift as a slope over positions 1→6 | Turns two computed-but-unused numbers into the only criterion-adjacent control available |

### (d) Long-term program — cannot be faked

- **d1** Sung anchors: 15 coda (5 × 3 modes), the 9-tone fixed-pitch set, ≥100 annotated coherence syllables — plus the still-unfinalised operational definition of lexical excursion (§8.3).
- **d2** Coda place classifier ≥ 90 % (currently `NOT_BUILT`).
- **d3** External-listener alignment, 2–3 listeners per major version (§4.2, §13). Without it no single-listener verdict is defensible — which is exactly what freeze §0 demonstrates.
- **d4** Sentinel anchors frozen before the next renderer change.

---

## 9. Single highest-leverage change

**Make the comparison legal: matched stimuli plus a pre-registered criterion-calibration block.**

The freeze's reversal was a *criterion* error that self-consistent duplicates cannot see, and the only intervention that reversed it was practice plus explicit convention. On the current stimuli, that same intervention would teach **"louder/longer = better"** — training the confound rather than removing it. Stimulus matching is therefore a **precondition** of the calibration block, not a separate task.

Fixing gate variance (F4/C1–C5) is necessary but not sufficient: a perfect gate battery still cannot interpret a scale whose meaning was never anchored.

---

## 10. Open questions (need principal decision)

1. **Adoption status** — does p4 return to "no adoption" (assumed by a1), or does the provisional adoption stand with an explicit invalidity caveat?
2. **Round scope** — is another listening round in scope now, or does acceptance wait for d1/d3? If it waits, remediation reduces to (a) + (c) + document-only.
3. **Ownership** — §13 is `TBD` across the board and G3 depends on it. Anchor acquisition needs a named owner before any target date is credible.

---

*Review conducted 2026-11-10 against HEAD `ea0789e` + staged arc. All measurements recomputed from shipped artifacts; reproduction in §7. This document changes no disposition and no code.*
