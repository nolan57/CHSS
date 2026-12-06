# DSS Route-B Improvement Guidance — Lifting the Geometry Ceiling to Intelligible Lyrics

**Status:** ADOPTED as ARCHITECTURAL DIRECTION — supersedes the Stage-2-as-scoped plan and redirects it before any corpus-scale GPU spend.
**Date:** 2026-09-22 · **Authority:** Project Causality architecture review (conversation with the principal).
**Supersedes:** the Stage-2 training target in `stg2_train_contract.json` / `stg2_cloud_prep.py` (target = the 3-archetype train-free prior).
**Related:** `docs/reports/DSS_RouteB_PhonemeToTractGeometry_Decision_Record.md` (rev 2.11), `docs/checklists/Project_Causality_V4_Execution_Checklist.md` §3.5.

---

## 0. Executive verdict

Route B (phoneme → tract geometry → L3 Kelly–Lochbaum waveguide → waveform) is **physically sound** — it is the standard source–filter / articulatory-synthesis chain, and the renderer half is already correct (bit-exact vs the independent FDTD, LSD ≤ 2.042 dB). The problem is **not the chain, it is the geometry generator**: the current Stage-2 is scoped to *reproduce a 3-archetype convex prior*, which caps its ceiling below intelligible lyrics and contaminates its own D5 test. The corpus build was therefore **terminated on 2026-09-22** (PID 11276, ~6 h single-core CPU, no outputs produced) and Stage-2 must be **re-targeted to real geometry before any further GPU spend.**

The guidance below records the reasons, the code-verified evidence, and the decisions that follow. It is deliberately scoped to Route B and to the physical-layer gaps that block *intelligible lyrics* — not the renderer, which is already validated.

---

## 1. Feasibility vs degree-of-achievement — the honest split

**Feasibility (sound, not a bet).** Phoneme → tract area function → formants → audible vowel is the acoustic theory of speech production (Fant's source–filter model). The tract area function determines formants monotonically (F1 ← tongue height / pharyngeal constriction, F2 ← constriction location, F3 ← tongue tip); the Kelly–Lochbaum waveguide is the correct discretized transmission-line realization. The project has already proven the hard half of this: `tract/waveguide.py` is bit-exact against the independent Webster FDTD, and the score → phoneme-timeline → C++ engine causality chain runs with zero trained parameters (B-b-03).

**Degree of achievement (still near zero for the stated goal).** The gates that passed — B-b-02 (6/6), B-b-03 (2/2 × 16), B-b-04 Stage-1 (8/8) — are all **chain-correctness** gates: "does the renderer faithfully render the geometry it is given". None of them is an **intelligibility** gate: no test anywhere measures whether a listener or an ASR recognizes the intended phoneme in the output. The user's own characterization ("melody present, articulation absent") is unchanged by B-b — the output is a fixed-vowel skeleton driven by a phoneme schedule, not intelligible lyrics. This gap is the whole point of the guidance.

**Three blockers stand between "chain correct" and "intelligible"** (developed in §4):

1. **The representational ceiling** — all 36 Mandarin finals are collapsed onto a 2-simplex (the convex hull of three /a/ /i/ /u/ archetypes).
2. **No consonant articulation** — consonants are interpolated *bridges* between vowel anchors, not closures/constrictions; there is no aperiodic (frication/burst/aspiration) source anywhere.
3. **No pitch/context-dependent geometry** — the D7 target `G_t = f(phoneme_t, 6D_t, context, singer)` is only half-wired, and nasality (present in the renderer) is not in the geometry contract.

---

## 2. Decision D-1 — terminate the Stage-2 corpus build (target is wrong)

**Decision:** the in-flight `stg2_cloud_prep.py` run was terminated on 2026-09-22. The Stage-2 training target must be **re-specified to real geometry** before any corpus is rebuilt or any GPU is rented.

**Reasons (evidence-backed):**

1. **The target is the ceiling.** The training target is `a19 = schedule_19(segs, T, fps=FPS)` (`stg2_cloud_prep.py:71`), and `schedule_19`'s anchors are `anchor19(nucleus)` = a *positive convex blend of the three archetypes* (`verify_b_b04.py:116-119`; `BLEND` weights at `:87-88`; archetypes at `:13-14`). The learned core is asked to "REPRODUCE this deterministic geometry" (`stg2_cloud_prep.py:10`), so its output lives inside the same 2-simplex — it **cannot** represent rounded/unrounded minimal pairs, retroflex, nasal finals, or apical vowels, no matter how long it trains (improvement path 5 blocked by construction).
2. **The D5 test is contaminated.** The D5/R-B3 question is singer-independence of the *phoneme→geometry map*. But the prior `schedule_19` is singer-independent **by construction** (it never reads a singer term), so a model that merely reproduces it is trivially singer-independent and yields **no R-B3 verdict**. The one independent value Stage-2 was supposed to deliver is nullified by the target choice.
3. **The corpus cannot be re-used.** `stg2_cloud_prep.py` stores only `phn` / `f0` / `singer` / `T` / `a19` (one-hot phoneme, log-F0, singer id, length, and the prior geometry). It carries **no real audio and no real geometry**, so it cannot support a re-targeted Stage-2 even if the build had completed.

---

## 3. Code-verified coverage of the improvement paths

This table is the evidentiary core: for each path it records what already exists in the repository (with `file:line`) and what is missing. Two of the seven paths are **already half-built** — their cost is wiring, not construction — which materially lowers the effort estimate.

| # | Improvement path | Already present in the repo | Missing | Cost class |
|:--|:--|:--|:--|:--|
| 1 | Per-phoneme area-function library inverted from real sung audio | `tract/webster_pinn.py` (V4.0-C3 inversion); `verify_kan_a4.py --invert` chip (audio → 19-node geometry) | The machinery is pointed at the **A2 proxy corpus** for KAN inversion, not at real sung vowels as a per-phoneme library | **Low — re-target existing machinery** |
| 2 | Nasality in the geometry contract (D6) | **Renderer already complete**: `tract/tract_geometry.py:45 velar_nasal_vowel(vowel, nasal_weight)` (velar-port opening 0→1); `tract/waveguide.py:86-87 nasal_areas / velum_idx`, `:95 velum_thresh`; validated A4 (GDP 5.988 dB /ã/) | `schedule_19` outputs only oral `A_19` — **no `nasal_weight`/velum parameter in the forward path** (D6 contract output is `A_19(t)` only, decision record line 61) | **Low — wiring only** |
| 3 | Consonant closures + aperiodic (frication/burst/aspiration) source | LF source has only "deterministic breath noise" (`dss_model_v6.py:19`, `tract/source_interface.py:291-294` — a small aperiodic glottal component); `m6_flowmatch.py:173 R_noise` is a **Zbio band feature**, not a tract-injected frication source | No place-of-articulation → closure-node map; no turbulence source at the constriction; no burst/aspiration transient | **High — construction from scratch** |
| 4 | A12 bound vs consonant energy | `m6_resnet.py:109` — `α = α_max·sigmoid(α_raw) ∈ [0, 0.3]` by construction; B-a already showed the residual reaches ≤ 30% of any target at this cap | No phoneme-conditional carve-out for consonant closures/transients | **Medium — design decision** |
| 5 | Stage-2 target = real geometry, not the prior | `stg2_cloud_prep.py:71` target = `schedule_19` (the prior) | Real-geometry target (depends on path 1) | **Low — re-target (follows path 1)** |
| 6 | Pitch-dependent geometry (D7) | `stg2_cloud_prep.py` feeds `f0_log` as a **model input** | The target `schedule_19` is generated at fixed f0 = 200 Hz and carries no pitch variation; no high-pitch training data; no F1 ≥ f0 formant-tuning rule | **Medium** |
| 7 | Phoneme-intelligibility acceptance gate | none (MOSNet / CLAP / HuBERT are quality/perceptual, not phoneme recognition) | An ASR phoneme-error-rate gate and/or the HIL listening gate measuring "is the intended phoneme perceived" | **Medium — new gate** |

**Key reading of the table:** paths 1 (inversion library) and 2 (nasality) have their *engines already built* — the work is **re-targeting the inversion machinery at real sung audio** and **wiring `velar_nasal_vowel`'s `nasal_weight` into the geometry schedule**. The genuinely-from-scratch items are path 3 (aperiodic source) and path 7 (intelligibility gate).

---

## 4. The seven improvement paths (reason · evidence · decision)

### 4.1 Path 1 — Invert a per-phoneme area-function library from real audio

- **Reason:** the 3-archetype convex hull is the representational ceiling (§2.1). Real Mandarin vowels occupy a much larger region; the cheapest way to span it without articulatory hardware (EMA/MRI/ultrasound) is to invert real sung vowels to area functions using machinery the project already validates.
- **Evidence:** `tract/webster_pinn.py` (V4.0-C3, 6/6) and the `--invert` chip (`verify_kan_a4.py`, A16-B 100%, invert MAE 1.435 cm² on the proxy corpus) already perform audio → 19-node geometry. The inversion is real; only its *input corpus* is proxy.
- **Decision:** re-point the inversion at real OpenCPOP sung vowels to build a per-final area-function table (the 34/36 covered finals), then feed that table into `anchor19`/`BLEND` — replacing the hand-written 3-archetype weights with data-driven targets.

### 4.2 Path 2 — Add nasality to the D6 geometry contract

- **Reason:** ~1/4 of the Mandarin finals are nasal (an/ang/en/eng/in/ing/ong/un/ün). With a velum-closed oral-only `A_19`, they are physically indistinguishable from their oral counterparts — a first-order intelligibility failure.
- **Evidence:** the renderer already has `velar_nasal_vowel(vowel, nasal_weight)` and the waveguide already consumes `nasal_areas` + `velum_idx` (`tract/tract_geometry.py:45`, `tract/waveguide.py:86-87`). What is missing is purely the *forward* connection: `schedule_19` emits no `nasal_weight`.
- **Decision:** extend D6 so the geometry output is `{A_19(t), nasal_weight(t)}`, and drive `nasal_weight` from the final's nasality class. This is wiring, not construction — it reuses the A4-validated nasal branch.

### 4.3 Path 3 — Consonant closures + aperiodic source in the physical layer

- **Reason:** lyrics are mostly consonant–vowel syllables; consonants carry the word identity. Currently consonants are interpolated *bridges* (`verify_b_b04.py` "onset consonant: bridge"), not articulations, and the source is LF-periodic only — so /b/ (bilabial closure), /s/ (frication), /m/ (oral closure + velum open) cannot be produced, and the A12-bounded residual cannot carry their energy either (§5).
- **Evidence (absence):** the only aperiodic element anywhere is glottal breath noise (`dss_model_v6.py:19`); `R_noise` is a conditioning feature (`m6_flowmatch.py:173`), not a tract-injected turbulence source. No place-of-articulation → closure-node mapping exists.
- **Decision:** this is a **scope expansion** from vowel synthesis to full articulatory synthesis — the single largest remaining item. It needs (a) a consonant place-of-articulation → closure-node map (lips/alveolar/velum), (b) closure + release trajectories (which *are* the coarticulation D7 asks for), and (c) an aperiodic excitation injected at the constriction junction (standard articulatory-synthesis technique; the waveguide's scattering junctions already admit a noise injection point).

### 4.4 Path 4 — Resolve the A12 bound vs consonant energy (explicit decision)

- **Reason:** B-a showed the phoneme-conditioned residual reaches ≤ 30% of any target at `α ≤ 0.3` (B-b-02 Q1 falsification). So energy the waveguide cannot produce (frication, bursts) has *nowhere to go* — the physics layer can't make it (no source) and the residual can't add it (bound).
- **Evidence:** `m6_resnet.py:109`; B-b-02 Q1 "cap min(0.3, 0.3·‖y_base‖/‖Δy‖) reaches ≤ 30%".
- **Decision:** either the physical layer absorbs consonants (path 3), **or** A12 gets a **phoneme-conditional carve-out** — a higher `α` ceiling during consonant closure/transient frames, still bounded during vowels. This must be an explicit architecture change, not an implicit drift; it is recorded here as an open decision resolved by path 3's outcome.

### 4.5 Path 5 — Re-target Stage-2 to real geometry

- **Reason:** the current target is the prior (D-1). A learned core that reproduces the prior inherits its ceiling.
- **Evidence:** `stg2_cloud_prep.py:7` (`f_theta(...) → A_19[t]` geometry target), `:10` ("REPRODUCE this deterministic geometry"), `:71` (`a19 = schedule_19`).
- **Decision:** after path 1 produces a real area-function library, the Stage-2 target becomes the real per-frame geometry (inverted from audio, with `nasal_weight`). The `f0_log` and `singer` inputs stay; only the target changes. D-1 stands: no corpus rebuild until the target is re-specified.

### 4.6 Path 6 — Pitch-dependent geometry (D7 is first-order, not refinement)

- **Reason:** the classic singing problem — at high pitch the fundamental crosses F1 and the vowel identity collapses (the soprano problem). A fixed-geometry /a/ with F1 ≈ 676 Hz is unintelligible once f0 approaches that. This is *not* a refinement; it is why "melody present, articulation absent" persists at high notes even with phonemes.
- **Evidence:** the target is generated at fixed f0 = 200 Hz (`schedule_19` holds global f0 constant per the B-b-04 report §1); `f0_log` exists only as a model input with no pitch-varied target to learn against.
- **Decision:** add an explicit F1 ≥ f0 formant-tuning term (open the jaw / raise the larynx to follow pitch) or train on pitch-varied data so the learned core moves F1 with f0. Track as a first-class requirement, not an open item.

### 4.7 Path 7 — Add a phoneme-intelligibility acceptance gate

- **Reason:** every gate so far is a chain-correctness gate. "Intelligible lyrics" currently has no measurement, so the route can advance without ever approaching its own goal.
- **Evidence (absence):** no ASR / phoneme-error-rate / recognition gate exists in the repo; MOSNet and the CLAP/HuBERT hooks measure quality/perception, not phoneme identity.
- **Decision:** add an end-to-end phoneme-intelligibility gate — an ASR phoneme-error-rate over rendered lyric samples, and/or the architecture's own human-in-the-loop listening gate — as the *acceptance* criterion for "lyrics are intelligible". This is the missing link between "chain correct" and "goal achieved".
- **Status (2026-10-10): v1 BUILT, measurement layer complete.** The absence evidence above is historical (as of 2026-09-22). Frozen pre-registered plan `docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_2026-10-10.md` (§10 execution record, revisions R1–R7): **P7-0** hold-out char testset frozen (dev 504 / holdout 517) · **P7-1** leakage-proof real group-CV instrument PASS (nucleus 6-class 0.739 ≥0.70, ini_group 7-class 0.639 ≥0.55; the prior 0.714 scaffold number falsified) · **P7-2** rendered-holdout baseline recorded with instrumentation gates green (scorable 514/514): accuracy **below chance** — nucleus 0.119 vs 0.167, ini_group 0.099 vs 0.143, joint 0.014 — driven by (a) renderer `ONSETS` registry covering only 11 of 23 initials and (b) rendered vowels landing off the real-singer manifold: **the geometry ceiling named in this document is now quantified and falsifiable**. Evidence: `verify_p7_0_testset_out.json`, `verify_p7_1_instrument_out.json`, `verify_p7_2_rendered_out.json`. Acceptance layer remains registered-open: **P7-3** (owner-set thresholds), **P7-H** (HIL listening), **P7-S** (CER), **P7-F** (full finals), **P7-T** (tone — blocked on a time-aligned tone-labelled corpus).

---

## 5. The A12-vs-consonant-energy tension (recorded as an explicit decision point)

The A12 hard bound `α ∈ [0, 0.3]` protects physics-first by capping the residual. B-b-02 already showed the residual at this cap reaches ≤ 30% of any target, which is *correct behavior for vowels* but *cannot host consonant energy*. This leaves three coherent positions:

- **(A) Physics absorbs consonants** (path 3) — the waveguide + an injected aperiodic source produce closures/frication natively; A12 stays as-is. **Preferred**, because it keeps the "physics-first, bounded micro-texture residual" principle intact.
- **(B) A12 gets a phoneme-conditional carve-out** — higher `α` only during consonant closure/transient frames, still bounded during vowels. Acceptable but weakens the principled bound.
- **(C) Both** — aperiodic source for the deterministic part, a small carve-out for the residual texture.

This is a real architecture decision, not an implementation detail. It is recorded here so it is resolved **explicitly** at the path-3 design, not left to drift.

---

## 6. Cost/leverage summary

| Path | Leverage | Cost | Order |
|:--|:--|:--|:--|
| 1 — invert real per-phoneme library | High (lifts the ceiling) | Low (re-target existing `--invert`) | **first** |
| 2 — nasality into D6 | High (¼ of finals) | Low (wire existing `velar_nasal_vowel`) | **second** |
| 5 — re-target Stage-2 | High (unblocks training) | Low (follows path 1) | third (after 1) |
| 7 — intelligibility gate | High (makes the goal measurable) | Medium (new gate) | parallel |
| 6 — pitch-dependent geometry | High (singing-specific) | Medium | with 5 |
| 4 — A12 vs consonant energy | Medium (decision) | Low (design) | with 3 |
| 3 — consonant closures + aperiodic source | High (the real gap) | **High (from scratch)** | last, largest |

The cheap, high-leverage moves are **1 then 2**, both of which re-use already-validated machinery. They re-specify the geometry space and contract that Stage-2 should learn against — which is exactly why the current corpus build (built on the 3-archetype prior) was terminated rather than allowed to finish.

---

## 7. Honest limitations

- **No intelligibility number exists.** Everything in this document rests on the physical claim that a correct area function + aperiodic source yields an intelligible phone; until path 7 exists, "achieved" is undefined.
- **Real-articulatory data is still absent.** Path 1's inversion is acoustic → geometry; it does **not** supply the physiological ground truth (G2 evidence class) that real EMA/MRI/ultrasound would. The inversion library is a **proxy-improvement**, not a substitute for B-b-06 articulatory acquisition.
- **Path 3 is a genuine scope expansion** into full articulatory synthesis; its effort is the dominant unknown in this guidance.
- **The singer-independence question (R-B3) remains open and is now deferred** — it cannot be meaningfully tested until the geometry target is real (D-1 reason 2).

---

## 8. Next actions (ordered)

1. **Path 1** — re-point `webster_pinn.py` / `--invert` at real OpenCPOP sung vowels; build the per-final area-function table (34/36 finals + `iong`/`ue` fallbacks).
2. **Path 2** — extend D6 to `{A_19(t), nasal_weight(t)}`; wire `velar_nasal_vowel` into `schedule_19`.
3. **Path 5** — re-specify the Stage-2 target to real geometry (from 1/2), **then** rebuild the corpus and rent GPU.
4. **Path 7** — stand up the phoneme-intelligibility gate so "lyrics are intelligible" becomes measurable.
5. **Path 4 decision** — resolve A12-vs-consonant-energy explicitly at the path-3 design (A/B/C in §5).
6. **Path 6** — add F1 ≥ f0 formant tuning (or pitch-varied training data) as a first-class D7 requirement.
7. **Path 3** — design consonant closures + the injected aperiodic source (the largest item; do not start before 1–2, because its place-of-articulation map depends on the real geometry representation).
8. **B-b-06** — target-singer articulatory/acoustic acquisition remains the external hard prerequisite for G2 evidence and for the D5/R-B3 verdict.


---

Integrating the "other side's view" you provided and the just-uploaded **Route-B Improvement Guidance**, my assessment is:

> **The other side has captured Route B's real technical difficulty, but escalating "consonant difficulty" further into "a single-source source–filter is fundamentally wrong" is overreaching.**
>
> Your Guidance, on the other hand, is basically correct in direction and more consistent with DSS's current evidence chain than the other side's view: **first unseal the geometry representation space from the "three-archetype prior," then add nasality, pitch dependence, and consonant articulation / aperiodic sources one by one; at the same time, a real intelligibility gate must be added.**
>
> What genuinely needs correcting is that the Guidance still has several statements that "jump directly from physical plausibility to guaranteed success."

---

# 1. Overall Conclusion First

I would merge the two sides' views into the following judgment:

|Question|Combined Judgment|
|---|---|
|Is Route B's basic `phoneme → geometry → L3` idea sound?|**Yes**|
|Can the current three-archetype convex prior alone yield complete lyrics?|**No**|
|Is the geometry generator the biggest current problem?|**Yes, but not the whole problem**|
|Should nasality enter the geometry contract?|**Yes — and it is a mandatory, low-cost, high-reward item**|
|Can consonants be solved simply by "changing the geometry shapes"?|**No**|
|Is a second non-glottal source needed?|**Strongly worth researching for fricatives/plosives/aspiration; but the specific topology cannot be treated as an established fact yet**|
|Is "single-source glottal source–filter" "fundamentally wrong"?|**Too absolute a claim**|
|Can the A12 ≤0.3 bound let the residual handle consonants?|**Current evidence does not support it; the physical layer should carry the main consonant events first**|
|Should corpus-scale GPU run immediately?|**No**|
|Should the real-geometry target be rebuilt first?|**Yes**|
|Should a phoneme intelligibility gate be added?|**Must**|
|Is "dedicated user + offline + hybrid physics/learning" guaranteed to succeed?|**Cannot conclude that; it is currently just a reasonable product/research hypothesis**|
|Is B-b-06 still important?|**Very important, but not the current first blocker**|

This is consistent with the Guidance's core conclusion: what should actually be done now is **lifting the geometry representation ceiling, not continuing to train the wrong Stage-2 target**. The document has explicitly defined the current three-archetype prior as a ceiling, and terminated the corpus build for that reason.

---

# 2. The Other Side's Most Valuable Point: It Pointed Out There Is a "Second Wall Behind the Geometry Problem"

This is the core I think needs to be absorbed into Route B.

Your Guidance currently writes the three blockers as:

1. Representational ceiling;
2. No consonant articulation;
3. No pitch/context-dependent geometry.

This is actually already highly consistent with the other side's view.

This point in particular is very important:

> **Changing Stage-2 from the three-archetype prior to real geometry does not mean Route B is solved.**

Because:

```text
phoneme
   ↓
real A19 geometry
   ↓
L3 waveguide
   ↓
waveform
```

first can only solve:

> "What vocal-tract structure should this phoneme correspond to?"

But consonants still have:

```text
geometry
+ closure/release
+ constriction location
+ temporal gesture
+ aperiodic excitation
+ aspiration/burst/frication
```

In other words, **the Geometry Ceiling is the first wall, not the last wall.**

The Guidance itself has actually acknowledged this quite clearly:

> Path 3 is an expansion from vowel synthesis to full articulatory synthesis, and is the largest scope expansion in the entire remaining work.

So it would be wrong if someone read "Path 1 succeeds → Route B succeeds."

---

# 3. But "Single-Source Topology Itself Is Wrong" — I Disagree with This Framing

This is where I think the other side's view most needs to be downgraded.

It says:

> Plosives/fricatives prove that "single-source topology itself is wrong."

Strictly speaking, the current DSS evidence can only support:

> **The current single LF/glottal-source implementation is insufficient to express complete consonant events.**

That is not the same as:

> **Source–filter / single-source acoustic topology is fundamentally wrong.**

Because what you actually lack now is:

```text
glottal excitation
+
closure / constriction dynamics
+
non-periodic excitation
```

not that the source–filter theoretical framework itself is invalid.

In fact, your own Guidance has already taken a more cautious engineering phrasing:

> Currently there is only glottal breath noise; there is no place-of-articulation → closure-node map, and no turbulence source / burst / aspiration transient.

That is **the evidence-level-correct statement**.

So I suggest the Decision Record / Checklist should not write:

> "Single-source source–filter is fundamentally wrong for consonants."

It should write:

> **"The current single glottal excitation + oral area-function implementation is insufficient to express non-periodic consonant events such as plosives, fricatives, and aspiration; Route B therefore needs an explicit articulation-event and non-periodic excitation mechanism."**

This absorbs the other side's view without overstepping the evidence.

---

# 4. The Other Side's Most Correct Judgment: Consonant Information Lives Mainly in "Events/Transitions", Not Steady States

This should formally enter Route B.

If the current B-b design is only:

```text
phoneme → target geometry
```

that is actually not enough.

It should be upgraded to:

```text
phoneme
+ context
+ pitch
+ timing
        ↓
gestural / articulatory trajectory
        ↓
A19(t)
+ nasal_weight(t)
+ closure/constriction state
+ source-event controls
        ↓
L3
```

In other words, **Route B should not be just a "phoneme lookup table."**

This matches D7 in the Guidance: the document explicitly states the real target should be

`G_t = f(phoneme_t, 6D_t, context, singer)`

and currently only half is wired up.

At the same time, Path 6 points out that pitch-dependent geometry is a first-class requirement, not a later refinement.

So I suggest making this interface even more explicit:

G_t = f(P_t,\; P_{t-1},P_{t+1},\; F0_t,\; timing_t,\; singer,\; style)

rather than:

G_t=f(P_t)

This is a change very worth pinning down in the next Route B architecture version.

---

# 5. The Other Side's "Dual-Source" Suggestion: Direction Worth Adopting, But Not Writable as Established Architecture Yet

It proposes:

> Place the second source at the narrowest cross-section, using band-passed noise + front-cavity resonance filtering.

**As an experimental hypothesis, I agree.**

But the current evidence can still only support:

> "Constriction-localized aperiodic excitation needs to be researched."

It cannot yet directly support:

> "The second source must be located at the narrowest cross-section and must use a particular band-pass filter."

Because that is a **specific implementation hypothesis**.

Your own Guidance has actually already reserved the correct experimental space for this:

> Path 3 needs to build closure/release trajectories and aperiodic excitation at the constriction junction; this is a from-scratch scope expansion.

So I suggest changing "dual-source topology" to:

### Hypothesis P3-H1

> Injecting a constrained aperiodic source at the constriction junction recovers burst/frication/aspiration cues better than glottal-source + geometry alone.

Then run the minimal experiment:

```text
H0:
glottal source + geometry

H1:
glottal source + geometry
+ local aperiodic source
```

Measuring only:

- burst presence;
- VOT;
- frication spectral centroid;
- spectral peak;
- consonant/vowel energy ratio;
- phoneme recognition.

**Don't do a full turbulence model right from the start.**

This would fit DSS's established discipline:

> Hypothesis → Prototype → Controlled Ablation → Gate → Adoption

---

# 6. On A12, the Two Sides' Views Are Actually Highly Agreed, and It Is a Very Important Architectural Signal

Your uploaded Guidance explicitly states:

> A12 `α ∈ [0,0.3]` is reasonable for vowels, but the current residual cannot carry consonant energy.

This is very important.

Because if:

```text
physics = vowel skeleton
residual = all missing details
```

then consonants will certainly fail.

Especially when:

```text
Δy_target
```

can far exceed:

```text
0.3 · ||y_base||
```

the residual itself becomes hard-clipped by the architecture.

So I agree with the Guidance's current priority:

### Preference A

> **Physics absorbs consonants.**

That is:

```text
L3 physical layer
    ├── geometry
    ├── closure
    ├── constriction
    ├── burst
    ├── aspiration
    └── frication
            ↓
      major acoustic structure

L4 residual
    ↓
micro-texture
```

rather than:

```text
L3
 ↓
L4 residual
 ↓
"help manufacture an /s/"
```

The latter would directly violate the current Physics-First architecture principle.

---

# 7. The Other Side's "Large-Scale Physics, Small-Scale Learning" — a Good Principle, but Don't Absolutize It

I basically agree with:

> Large-scale structure to physics, small-scale texture to learning.

It nicely explains why B-a should not be responsible for large-scale changes like `/a/ → /u/`.

But it needs to be treated as an **architectural principle, not a mathematical theorem**.

Because some "mesoscale" perceptual structures, e.g.:

- frication spectral envelope;
- burst spectral shaping;
- aspiration envelope;
- fine F2 transitions;
- singer-specific consonant coloration;

may not cleanly fall under "small scale."

So I would define three levels:

### Level 1 — Physical causal structure

Must be carried by physics / explicit control:

- tract geometry;
- closure;
- constriction location;
- nasal coupling;
- gross formants;
- timing;
- VOT;
- major source events.

### Level 2 — Parametric perceptual structure

Parameterized models may assist:

- frication spectral envelope;
- burst shaping;
- aspiration spectrum;
- singer-specific corrections.

### Level 3 — Micro texture

L4 may learn:

- micro-timbre;
- breath texture;
- stochastic fine structure;
- tiny voicing perturbation.

This is better suited to DSS than a simple "large/small-scale binary split."

---

# 8. My Judgment on "After Giving Up Generality, Going Offline, and Using Dedicated Users, Success Is Likely": Needs Significant Downgrade

This is the part of the other side's view I most disagree with.

It actually made a leap:

> Remove generality + remove realtime + dedicated calibration → "quite likely to succeed."

Current DSS evidence is insufficient to support that probability judgment.

Because the Guidance itself very honestly writes out three limitations:

1. **No intelligibility number;**
2. **No real articulatory ground truth;**
3. **Path 3 is a genuine scope expansion.**

Those three conditions precisely mean:

> **We cannot yet know whether "offline + dedicated" is sufficient to solve the problem.**

It only reduces the problem's difficulty.

So it should be written as:

> "Giving up realtime and generality significantly enlarges the feasible design space, but cannot replace the consonant mechanism, the real geometry target, or intelligibility validation."

That is the extent the current evidence can support.

---

# 9. "Dedicated User" Does Not Eliminate the Inverse Problem — It Actually Creates a New Critical One

The other side itself actually touched on this point, but I think it should be elevated to a formal risk.

If you want:

```text
target singer
   ↓
personalized tract
```

and you do not have:

- MRI;
- EMA;
- ultrasound;
- articulatory corpus;

then you still need:

```text
audio
 ↓
geometry inversion
 ↓
personalized geometry
```

And your current evidence on KAN inversion already shows:

> **audio → 19-node geometry is itself a significant error source.**

So:

> "Dedicated user" is not a free difficulty reduction.

It turns the problem from:

```text
universal phoneme → geometry
```

into:

```text
specific singer audio
        ↓
specific geometry
        ↓
specific phoneme geometry map
```

In other words, **personalization reduces the complexity of the forward mapping but increases the importance of calibration / inverse estimation.**

This is fully consistent with the Guidance's limitation: audio → geometry inversion is a proxy improvement, not equivalent to real physiological ground truth.

---

# 10. Therefore, I Suggest Redrawing Route B's Technical Route as "Four Layers" Instead of Today's Simple Three

Currently:

```text
phoneme
   ↓
geometry
   ↓
L3
   ↓
L4
```

is no longer enough to express the real problem.

The final architecture I suggest:

```text
                 ┌──────────────────────────────┐
                 │ Linguistic / Score control   │
                 │ phoneme + timing + pitch     │
                 │ + context + style            │
                 └──────────────┬───────────────┘
                                ↓
                 ┌──────────────────────────────┐
                 │ Articulatory Planner         │
                 │                              │
                 │ vowel target                 │
                 │ consonant gesture            │
                 │ closure/constriction         │
                 │ nasal state                  │
                 │ pitch-dependent adaptation   │
                 └──────────────┬───────────────┘
                                ↓
                 ┌──────────────────────────────┐
                 │ Physical Excitation + L3     │
                 │                              │
                 │ A19(t)                       │
                 │ nasal_weight                 │
                 │ closure                      │
                 │ local aperiodic source       │
                 │ burst / aspiration / frication│
                 └──────────────┬───────────────┘
                                ↓
                         Kelly–Lochbaum
                                ↓
                 ┌──────────────────────────────┐
                 │ L4 bounded residual          │
                 │ micro-texture only           │
                 └──────────────┬───────────────┘
                                ↓
                              waveform
```

This structure basically unifies both sides' views and the existing Guidance.

---

# 11. For the Most Important Order, I Would Slightly Adjust the Guidance

The order the Guidance currently gives:

> Path 1 → Path 2 → Path 5 → Path 7 → Path 4/6 → Path 3.

Is generally correct.

But if the goal is explicitly called **"intelligible lyrics"**, I suggest changing the execution level to:

### Gate 0: Build the intelligibility measurement first

Don't wait until the end to have it.

At minimum, first do:

```text
phoneme → audio → ASR/phoneme recognizer
```

Even if the first gate version is crude.

Otherwise, after Path 1, 2, and 5 are done, you still won't know:

> "Exactly how far away from intelligibility are we?"

The Guidance has correctly pointed out that there is currently no phoneme-recognition gate.

---

### Gate 1: Real-geometry ceiling

Then:

```text
Path 1
real sung vowel → geometry
```

First prove that:

> Real data can indeed open up the 3-archetype ceiling.

This is currently the cheapest high-value experiment.

---

### Gate 2: Nasality

```text
A19 + nasal_weight
```

This is a low-cost item with almost no reason not to do.

---

### Gate 3: Real Stage-2 target

Confirm:

```text
real geometry
↓
Stage-2
↓
geometry reconstruction
```

rather than continuing:

```text
Stage-2
↓
reproduce prior
```

This is precisely the root cause for the current corpus build being terminated.

---

### Gate 4: Minimal consonant prototype

This is where the other side's genuinely hard problem begins:

Don't do full Mandarin first.

Only do:

```text
/a/
/i/
/u/

+
/p/
/t/
/k/
/s/
/ʃ/
/m/
```

At minimum covering:

- bilabial closure;
- alveolar closure;
- velar closure;
- frication;
- nasal.

Then:

```text
H0 = geometry only
H1 = geometry + closure
H2 = geometry + closure + aperiodic source
```

Judged directly by intelligibility / acoustic cues.

This step will be more valuable than continuing to expand Stage-2.

---

# 12. The Most Critical Change: Upgrade "Path 3" from a "Later-Stage Feature" to an "Independent Technical Route"

I would even go further and upgrade the current:

> Path 3 — consonant closures + aperiodic source

as an independent route:

> **Route B-C: Consonant Event Physics**

Because it is no longer an ordinary geometry extension.

It has its own:

- representation;
- source topology;
- timing;
- numerical stability;
- A12 interaction;
- acoustic gates;
- intelligibility gates.

The Guidance itself has acknowledged it as:

> "scope expansion from vowel synthesis to full articulatory synthesis"

and the largest uncertainty item.

That means it should not be buried behind B-b-04 as an ordinary feature.

---

# 13. On "Surpassing the SPASM/VocalTractLab Ceiling" — Cannot Be Written This Way Yet

This is another clearly over-inferred claim in the other side's view.

At most we can currently say:

> DSS is attempting to build a different, more physically constrained individualized singing-articulation route.

But we cannot yet say:

> "It has already surpassed the SPASM/VocalTractLab research ceiling."

The reason is simple:

The Guidance itself currently still acknowledges:

- no intelligibility number;
- no real articulatory ground truth;
- consonant source not yet implemented;
- singer independence not yet validated.

Therefore "surpassing the ceiling" should be treated as a **future outcome claim**, not the current architecture rationale.

---

# 14. I Would Ultimately Compress Both Sides' Views into a New "Route B Core Proposition"

The most accurate version, I think, is neither:

> **"Generate lyrics with a physical model."**

nor:

> **"Physics is no longer enough; the neural network needs to fill in."**

but:

> ### Route B Core Proposition
>
> **Use explicit articulation states and a physical tract model to carry the perceptible linguistic structure; use a constrained non-periodic source to express the consonant events that the traditional single-source tract model lacks; and use a bounded learned residual to carry micro-timbre; all three must pass per-phoneme intelligibility and independent physical verification together.**

This sentence retains the valuable parts of both sides.

---

# 15. Final Decision Recommendations

If I were to do an architecture review of Route B right now, I would give the following status:

### 🟢 Keep

- Route B main route;
- phoneme → geometry → L3;
- Physics First;
- 19-node/B-spline as the current geometry interface;
- real-geometry replacement;
- D6 nasal extension;
- pitch-dependent geometry;
- B-b-06 target singer acquisition;
- A12's 0.3 hard bound for vowel residuals.

### 🟡 Should Be Upgraded to Explicit Experimental Hypotheses

- local aperiodic source;
- dual-source topology;
- closure-node mapping;
- gestural score;
- F1 ≥ F0 tuning;
- singer-specific geometry calibration;
- consonant-specific A12 carve-out.

### 🔴 Not Claimable Now

- Route B can already generate intelligible lyrics;
- single-source source–filter is "theoretically wrong";
- dedicated + offline → "likely to succeed";
- already surpasses SPASM/VocalTractLab;
- real-audio inversion equals physiological ground truth;
- B-b-04's chain correctness equals linguistic success.

The Guidance itself also explicitly acknowledges: the current B-b-02, B-b-03, and B-b-04 passed **chain-correctness**, not intelligibility; there is not even an intelligibility number yet.

---

## The Final One-Line Takeaway

**The other side's view should be "absorbed," but not "taken wholesale."**

Its most important contribution is elevating the problem from:

> "How do we make the 3 vowel archetypes better?"

to:

> **"How do we build a real articulatory event model — especially consonant closure + non-periodic excitation + timing?"**

And the most important contribution of your new Guidance is first cutting the earlier wrong target:

> **Don't keep training a Stage-2 that can only learn the three-archetype prior. First use real sung audio to open up the geometry ceiling.**

So I suggest DSS's current route is not "choose one of two," but:

**Real Geometry Ceiling → Nasality/Pitch → Intelligibility Gate → Minimal Consonant Event Prototype → Aperiodic Source → Gestural Timing → Full Route-B corpus.**

Among these, what truly determines whether Route B can finally cross from "**melody present, articulation absent**" to "**lyrics intelligible**" is no longer KAN itself, but **Consonant Event Physics after the Geometry Ceiling is lifted**. And at this stage there is still no evidence of success, so it should be treated as the largest independent technical risk of the next phase, not a solved problem.

---

If the goal is not "make Route B look more like an articulatory synthesizer" but to **truly push it all the way to "intelligible lyrics"**, my approach would be fairly concrete:

> **Don't try to solve everything with a bigger geometry generator.**
>
> I would turn Route B into a layered system of **"articulatory gesture planner + physical tract + event source + bounded residual,"** and drive iteration with a per-phoneme intelligibility gate.
>
> The core strategy: **vowels via geometry, consonants via gesture + event source, and L4 responsible only for texture.**

This is consistent with the direction of the Guidance you uploaded, but I would further concretize "how to succeed." The current document already states clearly: the three-archetype prior is a ceiling, real geometry should become the Stage-2 target, and consonant closure / aperiodic source is the largest unresolved item.

---

# 1. First Principle: Don't Learn `phoneme → waveform` Directly

I would first decompose the goal into:

```text
Lyrics / phonemes
     │
     ▼
┌──────────────────────┐
│ Articulatory Planner │
│                      │
│ vowel target         │
│ consonant gesture    │
│ timing               │
│ pitch adaptation     │
│ nasal state          │
└──────────┬───────────┘
           │
           ▼
┌────────────────────────────┐
│ Physical Vocal-Tract State │
│                            │
│ A19(t)                     │
│ nasal_weight(t)            │
│ closure/constriction(t)    │
│ source-event parameters    │
└───────────┬────────────────┘
            │
            ▼
┌────────────────────────────┐
│ L3 Physics Renderer        │
│                            │
│ Kelly–Lochbaum             │
│ + glottal source           │
│ + local event source       │
└───────────┬────────────────┘
            │
            ▼
┌──────────────────────┐
│ L4 bounded residual  │
│ micro-texture only   │
└──────────┬───────────┘
           ▼
         audio
```

This is, to me, the most critical architectural change.

**Don't let a KAN/Transformer/Flow "guess everything" on its own.**

---

# 2. Step One: Actually Break the Geometry Ceiling

This must be done first, because the current Stage-2 target is itself a three-archetype convex prior.

Your document has already proven:

```text
Stage-2 target
    =
schedule_19(...)
    =
3 archetypes convex combination
```

So continuing to train it is meaningless; it will never produce the real Mandarin vowel space.

My approach:

### 2.1 Build from real OpenCPOP audio:

```text
phoneme
+
F0
+
singer
+
context
+
time
        ↓
real sung audio
        ↓
audio → A19 inversion
        ↓
real geometry library
```

Don't train complex models first.

Directly build an empirical geometry distribution:

```text
34 finals
×
pitch bins
×
context bins
×
speaker/singer
```

---

# 3. But I Won't Treat "audio → A19" as Ground Truth Directly

This is very important.

Your current:

```text
audio → Webster/PINN → A19
```

is only **proxy geometry**.

The Guidance itself explicitly acknowledges it cannot replace real articulatory ground truth.

Therefore I would give it a:

> **Geometry Confidence**

e.g.:

qg∈[0,1]q_g \in [0,1]

jointly determined by:

- inversion residual;
- FDTD consistency;
- formant reconstruction;
- geometry validity;
- temporal smoothness.

So the training target is no longer:

```text
A19 = ground truth
```

but:

```text
(A19, confidence)
```

Low-confidence samples should not be trained with the same weight as high-confidence samples.

---

# 4. Step Two: Don't Learn "Phoneme Shapes", Learn "Articulatory Gestures"

This is the core of solving consonants.

For example, for `/t/`, I would not define:

```text
/t/ → a fixed A19
```

but define:

```text
/t/ →
    alveolar closure
        ↓
    hold
        ↓
    release
        ↓
    aspiration/voicing transition
        ↓
    vowel
```

That is:

P→G(t)P \rightarrow G(t)

rather than:

P→GP \rightarrow G

where `G(t)` is a **gestural / articulatory trajectory**.

---

# 5. Each Consonant Needs Only a Few Interpretable Parameters

This can dramatically reduce learning difficulty.

For example:

### /p/

```text
place = bilabial
closure = 1
hold = 25 ms
release = 3 ms
burst_strength
aspiration_strength
VOT
```

### /t/

```text
place = alveolar
closure = 1
hold
release
burst_band
burst_strength
VOT
```

### /k/

```text
place = velar
closure
hold
release
burst_band
VOT
```

### /s/

```text
place = alveolar
constriction_degree
constriction_duration
frication_strength
frication_band
front-cavity resonance
```

### /m/

```text
bilabial closure
+
velum_open
+
nasal branch
```

This turns a phoneme from:

```text
a few hundred-dimensional waveform problem
```

into:

```text
~5–10 physical/perceptual control variables
```

This is where I believe DSS genuinely has a chance to succeed.

---

# 6. Step Three: Make "Consonant Events" a Formal L3 Input

This is the largest modification of the whole approach.

Currently:

```text
L3(A19)
```

I would change it to:

```text
L3(
    A19,
    nasal_weight,
    closure_state,
    constriction_state,
    event_source
)
```

where:

### `closure_state`

c(t)∈[0,1]c(t)\in[0,1]

controls:

```text
open → constrict → closed → release
```

For complete occlusion, don't force the area to converge to 0.

Go directly into:

```text
closed boundary condition
```

to avoid numerical instability.

This is consistent with the "closure + release trajectories" proposed by the Guidance.

---

# 7. Step Four: I Would Genuinely Add a Second Source Class — But Not "Simulating Real Turbulence"

Here I basically adopt the other side's view.

**No Navier–Stokes.**

That would lead the project into a dead end.

I would define:

s(t)=sglottal(t)+sevent(t)s(t)=s_{glottal}(t)+s_{event}(t)

where:

### Glottal source

Continue using the current LF/Rosenberg-class source.

Responsible for:

```text
voiced vowels
voiced consonants
```

### Event source

Newly add:

```text
burst
aspiration
frication
```

But it is a **parameterized stochastic source**, not a CFD turbulence solver.

---

# 8. How to Design the Event Source

I'd start from the simplest form:

se(t)=A(t)⋅N(t)∗Hplace(f)s_e(t)=A(t)\cdot N(t)\ast H_{place}(f)

where:

- `N(t)` = band-limited noise / transient;
- `A(t)` = event envelope;
- `H_place` = place-specific spectral shaping.

For example:

```text
/p t k/
    → transient burst

/f s ʃ x/
    → sustained band-limited noise

/p t k/ + aspiration
    → noise envelope after release

/m n ŋ/
    → no frication source
    → nasal coupling
```

Note:

> **This is not "cheating."**

It is explicitly parameterizing the physical processes you cannot solve in real time.

What truly matters is:

```text
source location
+
timing
+
spectral constraints
+
energy bounds
```

which must be interpretable and measurable.

---

# 9. Step Five: Upgrade "Phoneme Timing" to a Gestural Score

This is, in my view, the most directly adoptable idea from the other side.

For example `/ta/`:

```text
time →

/t/
| closure | hold | release |
                    \
                     \____ /a/
```

rather than:

```text
/t/ ─────────────> /a/
```

Concretely, it can be defined:

```text
G(t) =
[
  constriction_degree,
  constriction_location,
  closure_state,
  nasal_weight,
  burst_envelope,
  aspiration_envelope,
  voicing_weight
]
```

Each variable has:

```text
onset
peak
offset
```

So the whole system natively has:

**coarticulation.**

---

# 10. Step Six: Don't Let the Network Learn Coarticulation by Itself

Initially, I wouldn't even let the neural network learn this.

First use deterministic gestural primitives:

```text
gesture_C
+
gesture_V
```

via overlap:

G(t)=wC(t)GC+wV(t)GVG(t)=w_C(t)G_C+w_V(t)G_V

to produce the CV transition.

Then let the learned model learn:

```text
context → gesture parameters
```

rather than:

```text
context → waveform
```

This will be far more stable.

---

# 11. Step Seven: High Pitch Must Be Handled Separately

This matters especially for "singing."

If:

F0≈F1F_0 \approx F_1

vowel identification degrades visibly.

So I would make:

```text
F1 >= F0
```

a **soft constraint / objective**:

Lpitch=max(0,F0−F1+ϵ)L_{pitch} = \max(0,F_0-F_1+\epsilon)

and only allow the model to change F1 through:

```text
jaw
tongue
pharynx
```

corresponding geometry variables.

Not by directly modifying the waveform.

This keeps singing-specific adaptation in the physical layer.

The Guidance has already correctly defined pitch-dependent geometry as a first-class requirement.

---

# 12. Step Eight: Don't Retrain a Network for Nasality

This is simple.

You already have:

```text
velar_nasal_vowel(vowel, nasal_weight)
```

and the waveguide already has:

```text
nasal_areas
velum_idx
```

So just extend:

```text
D6 output:
{
    A19(t),
    nasal_weight(t)
}
```

That's all.

This is also the low-cost, high-reward path the current Guidance explicitly points to.

---

# 13. Step Nine: L4 Must Never Again Be Responsible for "Manufacturing Consonants"

I would write this as an architecture invariant:

> **L4 residual shall not be the sole carrier of phoneme identity.**

That is:

```text
If L3 has no /s/
L4 is not allowed to conjure up /s/ from nothing

If L3 has no /t/ closure
L4 is not allowed to conjure up /t/ from nothing
```

L4 may:

```text
✓ fine-tune frication texture
✓ breath texture
✓ singer-specific coloration
✓ micro voicing variation
```

but may not:

```text
✗ vowel identity
✗ closure identity
✗ major burst
✗ primary frication
✗ major F1/F2
```

Only then does A12's 0.3 bound actually mean something.

---

# 14. Step Ten: Don't Directly Train the Full 34/36 Finals + All Consonants

This is where I most want to change the execution method.

Use a **phoneme-stepped curriculum**:

### Stage C0 — Vowels

```text
/a i u/
```

Goals:

- geometry;
- F1/F2;
- pitch adaptation.

---

### Stage C1 — Nasal

```text
/a/ → /an/
```

Verify:

- nasal pole/zero;
- nasal spectral change;
- intelligibility.

---

### Stage C2 — Stops

```text
/p t k/
```

Verify only:

- closure;
- release;
- burst;
- VOT.

---

### Stage C3 — Nasal consonants

```text
/m n ŋ/
```

Verify:

- closure;
- nasal coupling;
- transition.

---

### Stage C4 — Fricatives

```text
/f s ʃ/
```

This is the first genuinely high-risk gate.

Verify:

- spectral centroid;
- spectral peak;
- frication duration;
- C/V ratio;
- phoneme recognition.

---

### Stage C5 — Affricates

```text
/ts tʂ tɕ/
```

Because:

```text
closure
→ burst
→ frication
```

is a composite event.

---

### Stage C6 — Full Mandarin

Finally:

```text
34/36 finals
+
full onset inventory
+
tone
+
singing pitch
+
coarticulation
```

This is much safer than directly doing the Stage-2 corpus.

---

# 15. The Most Critical Success Criterion: Stop Using MOS as the First Gate

I would add a real:

# `V4.2-RB-INTELLIGIBILITY`

comprising at least four layers:

### G1 — Acoustic event gate

e.g. for /t/:

```text
closure duration
burst existence
VOT
burst spectral centroid
```

### G2 — Formant transition gate

e.g.:

```text
F2 locus
ΔF2
transition duration
```

### G3 — ASR/phoneme gate

Input:

```text
known intended phoneme sequence
```

Output:

```text
recognized phoneme sequence
```

Compute:

PERPER

and:

FERFER

---

### G4 — Human listening gate

Ultimately, someone must listen.

Because:

> ASR recognizing ≠ humans necessarily finding it natural.

But:

> Humans consistently recognizing ≈ at least proving the linguistic cue exists.

So HIL should become the final gate.

The current Guidance has already clearly stated: the existing gates are all chain-correctness, with no phoneme-recognition gate.

---

# 16. I Would Adopt a "Three-Level Definition of Success"

Don't demand naturalness from the start.

### Level A — Intelligible

A human can understand:

> "ta / sa / ma ..."

This is the first goal.

### Level B — Controllable

Can independently control:

```text
closure duration
VOT
burst
frication
place
nasality
F1/F2
```

This is DSS's real physical value.

### Level C — Natural

Only then start optimizing:

```text
singer-specific texture
micro-timbre
coarticulation
prosody
```

These three levels cannot be reversed.

---

# 17. If I Had to Allocate R&D Resources Now, I'd Split Them Like This

|Module|Resource Priority|Reason|
|---|--:|---|
|Real geometry library|★★★★★|Current ceiling|
|Intelligibility gate|★★★★★|Without it, success cannot be judged|
|Gestural planner|★★★★★|Solves the consonant "event" problem|
|Aperiodic event source|★★★★★|The truly missing source|
|Nasality|★★★★☆|Renderer already exists, very low cost|
|Pitch-dependent geometry|★★★★☆|Required for singing|
|Consonant closure|★★★★★|Core of linguistic identity|
|L4 residual|★★☆☆☆|Later stage|
|Bigger KAN|★☆☆☆☆|Not currently the main problem|
|pykan/efficient_kan|★☆☆☆☆|Unrelated to the core bottleneck|
|More complex CFD turbulence|★☆☆☆☆|Should not enter the main route|
|Direct acoustic backprop|★☆☆☆☆|A3b already gave negative evidence|

---

# 18. I Wouldn't Jump Straight to a "Big Model" Either

The first Articulatory Planner can be very small:

```text
Input:
    phoneme
    previous phoneme
    next phoneme
    F0
    duration
    singer embedding

Output:
    vowel geometry target
    constriction location
    constriction degree
    closure timing
    VOT
    burst strength
    aspiration strength
    frication strength
    nasal weight
```

It can even start as:

```text
lookup table
+
linear interpolation
+
small MLP
```

Only after this **interpretable baseline** passes the intelligibility gate is it worth adding KAN/Flow/Transformer.

This is very important:

> **Don't use a neural network to solve a physical-control interface that hasn't been clearly defined yet.**

---

# 19. Ultimately I'd Turn Route B's Success Path into This Closed Loop

```text
                 ┌──────────────────┐
                 │ phoneme + score  │
                 └────────┬─────────┘
                          ↓
                ┌───────────────────┐
                │ Gestural Planner  │
                └────────┬──────────┘
                         ↓
          ┌──────────────────────────────┐
          │ Physical articulatory state  │
          │                              │
          │ A19                         │
          │ nasal_weight                │
          │ closure/constriction        │
          │ event timing                │
          └──────────────┬───────────────┘
                         ↓
             ┌─────────────────────┐
             │ L3 + Event Sources  │
             │                     │
             │ glottal             │
             │ burst               │
             │ aspiration          │
             │ frication           │
             └──────────┬──────────┘
                        ↓
                 physical waveform
                        ↓
              ┌───────────────────┐
              │ L4 micro-texture  │
              │ α ≤ 0.3           │
              └────────┬──────────┘
                       ↓
                     audio
                       ↓
       ┌─────────────────────────────────┐
       │ independent validation          │
       │                                 │
       │ F1/F2 / VOT / burst / spectrum  │
       │ ASR / PER / HIL                 │
       └───────────────┬─────────────────┘
                       ↓
                 PASS / FAIL
                       │
             ┌─────────┴──────────┐
             │                    │
            PASS                 FAIL
             │                    │
             ↓                    ↓
       unlock next class      fix one layer
```

This is, in my view, a **truly controllable success path**.

---

# 20. The Most Important Execution Order

If we started tomorrow, I wouldn't rent GPU first.

I would do:

**P0 — Establish intelligibility baseline**

→ **P1 — Real OpenCPOP vowel geometry inversion**

→ **P2 — D6 nasality**

→ **P3 — Real-geometry Stage-2**

→ **P4 — Gestural primitives**

→ **P5 — `/p t k/` closure + burst prototype**

→ **P6 — `/m n ŋ/` nasal closure**

→ **P7 — `/f s ʃ/` local aperiodic source**

→ **P8 — Pitch-dependent geometry**

→ **P9 — Coarticulation**

→ **P10 — Full Mandarin**

→ **P11 — Target singer calibration**

→ **P12 — L4 micro-texture**

Among these, **P5/P7 are the real make-or-break gates**.

If:

```text
/p t k/
```

can reliably reach intelligibility,

and:

```text
/s ʃ/
```

passes spectrum + human/ASR gate,

then I would consider Route B to have crossed its biggest technical risk.

If `/s/` simply cannot form a recognizable cue in the current 1D waveguide + parameterized source no matter what, then don't keep piling on KAN, Flow, or bigger models; instead explicitly judge:

> **The 1D physical layer has reached its structural boundary; a front-cavity/radiation model or localized source/filter augmentation is needed.**

That is the hard stop.

---

## Final Assessment

**I believe Route B has a realistic path to success, but the key to success is not "training a stronger phoneme→geometry network."**

The real solution is:

> **Real geometry lifts the ceiling → gestural representation carries timing → L3 carries the large-scale acoustic structure → a constriction-localized parameterized source carries burst/frication/aspiration → L4 carries only micro-texture → each level validates with independent physics + a phoneme intelligibility gate.**

This way, even if `/s/`, affricates, etc. ultimately prove that the 1D KL model has structural limitations, you will know very precisely **which layer failed, why, and what to add next.**

Instead of falling into the cycle of "swap KAN / swap Flow / enlarge the model / add loss" while still not knowing why the lyrics remain unintelligible.

**So I would formally define the next phase's core R&D project as: `Route-B Articulatory Event Layer`, rather than continuing to call it "Stage-2 Geometry Training."** This is the key step from the current "three-archetype geometry reconstruction" truly toward "intelligible lyrics."

---

If you're asking about the **entire DSS project ultimately achieving "singable, controllable, physics chain sound, with verifiable Chinese lyric intelligibility"** rather than just getting one module to work, my current judgment is:

> **The current success probability is roughly 55%–70%, with my central estimate around 60%.**
>
> But this number is not a statistical probability; it is an engineering judgment based on the current evidence chain, remaining technical risks, and the wrong routes already closed.

More importantly: **I don't think this is a project where "the model isn't capable enough, so it's only 60%," but rather one where "the architectural direction basically holds, yet there are two structural make-or-break gates that have not yet been experimentally validated."**

### Why I Land at ~60%

Quite a lot has already been solved / essentially closed:

|Component|My Judgment|
|---|---|
|L3 Kelly–Lochbaum / FDTD physical rendering|**High confidence**|
|44-segment waveguide|**High confidence**|
|19→44 GeometryAdapter itself|**No longer the main bottleneck**|
|A3b acoustic backprop|**Wrong direction already ruled out experimentally**|
|M6 GAN|**Wrong route already closed**|
|B-spline KAN base operator|**Usable, but not yet fully frozen**|
|Route B overall architecture|**Reasonable**|
|OpenCPOP data as first-phase data source|**Feasible, with coverage gaps**|
|Vowel/sonorant-class geometry modeling|**Fairly high success probability**|
|Nasalization|**Relatively controllable engineering-wise**|
|Full Chinese phoneme intelligibility|**No evidence yet**|
|Stops / fricatives|**Biggest unknown**|
|Target singer generalization|**Not truly validated yet**|

So what really decides the project's success now is no longer "is KAN big enough," "should we switch to pykan," or "is L3 correct."

It is:

> **Whether the physical tract model can cross from a "vowel resonator" to a "consonant event system."**

Your latest Route-B guidance itself explicitly states that the current Stage-2's 3-archetype convex prior has a representational ceiling: the 36 Mandarin finals are compressed into a very limited vowel archetype set, and there are currently no true consonant mechanisms such as closure, constriction, or aperiodic sources.

This is also why I won't give 80% or 90%.

---

## This Is Where the Probability Truly Forks

I'd split the project into three levels.

### Level One: a "Physically Correct Singing-Voice System"

I give:

**~80–90%**

Because this level already has fairly strong evidence.

The L3 renderer has already been validated against the independent FDTD; Route B's `phoneme → tract geometry → L3` main chain has no obvious fatal structural error. The problem you face now is more that **the input geometry lacks enough information**, not that the renderer is wrong. The existing guidance also locates the problem in the geometry generator's ceiling.

So:

> **"Producing a physically correct singing voice" is not what worries me most.**

---

### Level Two: "Phoneme Recognizability"

I give:

**~55–70%**

This is the most critical band for the whole project.

Because vowels aren't hard:

`/a/ /i/ /u/`

can be produced via tract geometry + formant structure.

But with:

`/p t k/`

you need:

- closure
- hold
- release
- burst
- aspiration
- VOT

and with:

`/f s ʃ/`

you need:

- constriction
- constriction location
- local noise source
- spectral shaping
- temporal envelope

None of these are naturally expressible by a plain `A19(t)`.

Therefore I endorse the structure you're now taking:

```text
phoneme
   ↓
gestural / articulatory planner
   ↓
A19(t)
nasal_weight(t)
closure(t)
constriction(t)
event_source(t)
   ↓
L3 physical renderer
   ↓
L4 bounded micro-texture
```

rather than continuing:

```text
phoneme
   ↓
KAN
   ↓
A19
   ↓
L3
```

**The former has a chance to cross the ceiling; the latter will most likely hit a wall.**

---

## Level Three: "Complete Chinese Lyrics Intelligible + Singable + Target Singer"

I currently give:

**~40–60%**

This is lower than the previous two, not because the architecture is necessarily wrong, but because experiments are **lacking**.

In particular, three things have yet to be genuinely proven:

### 1. Whether /p t k/ can produce stable, recognizable events

This is the first make-or-break gate.

If:

```text
/p/ = closure → burst → VOT → vowel
/t/ = closure → burst → VOT → vowel
/k/ = closure → burst → VOT → vowel
```

can stably produce recognizable differences under an independent solver, then the architecture crosses a very large threshold.

---

### 2. Whether /s ʃ/ can produce genuine frication cues inside the physical chain

This is, in my view, **the biggest technical risk of the entire project.**

Because you are not doing an ordinary neural vocoder.

If you allowed:

> "The network directly generates an /s/ sound"

the problem would be much easier.

But your goal is:

> **Let the tract physics model itself explain the main acoustic structure of /s/.**

Then there must be some:

```text
constriction
     +
local aperiodic source
     +
front-cavity filtering
```

mechanism.

This is also why I don't think you should keep increasing KAN capacity indefinitely.

If `/s/`'s acoustic signature simply does not exist in the expressible space of the current forward model, then:

> **100× KAN capacity won't solve it either.**

This is a genuine architectural identifiability problem.

---

# So I'd Give the Project Three Conditional Probabilities

If I were doing an internal project review right now, I'd write:

### Scenario A — Keep the current route, without an articulatory event layer

**Success probability: ~25–40%**

That is:

```text
phoneme → KAN → geometry → L3 → L4
```

Keep optimizing.

I don't think this route can reach full Chinese-lyric intelligibility.

The reason is not that KAN is too weak, but that the current Stage-2 representational ceiling has already been identified.

---

### Scenario B — Add an articulatory/gesture + event layer

That is:

```text
phoneme + F0 + timing + context
            ↓
    Articulatory Planner
            ↓
 A19 + nasal + closure + constriction
            ↓
      L3 + event source
            ↓
       L4 texture
```

**Success probability: ~55–70%**

This is the main route I currently regard as most realistic.

It's not "guaranteed to succeed," but at least it makes the system's **expressible space cover the target problem**.

---

### Scenario C — Ultimately allow physics shell + learned calibration

That is, not demanding:

> 100% of acoustic phenomena be explained by analytic physics.

but:

```text
linguistic control
   ↓
articulatory state
   ↓
physics
   ↓
learned local calibration
   ↓
microtexture
```

with the explicit restriction:

> L4 must not carry phoneme identity.

If this engineering definition is allowed, then I believe ultimately achieving:

**intelligible + controllable + physically explained + singable**

can reach a probability of:

**~65–75%**

But "naturalness at commercial-system level" still cannot be given such a high number.

---

# What I Think Deserves Attention Is Not "60%" But This Curve

Currently:

```text
overall project
████████████░░░░░░░░  ~60%
```

But it is not smooth growth.

What is likely to actually happen:

```text
P0 vowel baseline
       ↓
P1 real geometry inversion
       ↓
P2 nasality
       ↓
P3 real Stage-2
       ↓
P4 gesture primitives
       ↓
P5 /p t k/
       ↓
P6 nasals
       ↓
P7 /f s ʃ/
```

Among these, **P5 and P7 are two experiments with extremely high information gain.**

### If P5 PASSES

My overall judgment rises to:

**~65–75%**

Because it shows:

> geometry + temporal gesture + event source + L3

this mechanism genuinely can express consonant events.

### If P5 PASSES but P7 FAILS

The project may still succeed, but the scope of success must be redefined:

> Vowels + nasals + stops + sonorants

can hold;

but full Chinese phoneme coverage does not yet hold.

In that case I would not recommend continuing to pile on KAN.

---

### If P7 /s/ also PASSES

That would be a very important milestone.

Because it means:

```text
vowel resonance
+
nasality
+
closure events
+
frication events
```

already basically cover the main physical categories of the Chinese phonetic system.

At that point I would raise the project's success probability to:

**~75–85%**

What remains is mostly:

- coarticulation
- singing-specific pitch dependence
- singer adaptation
- timing
- naturalness
- dataset coverage

rather than fundamental architecture survival.

---

# Conversely, What Would Make Me Drop the Probability Below 20%?

There is one very specific situation:

> **/s ʃ/ cannot produce a stable, recognizable acoustic cue in the real physical chain no matter what.**

If, after reasonable:

- constriction geometry
- local source
- front-cavity effect
- timing
- spectral shaping

it still cannot pass independent solver + ASR/PER + human listening,

then I would conclude:

> **The current L3 topology / source model is a structural bottleneck.**

At that point it should stop.

Not continue:

- enlarging KAN
- increasing spline order
- switching to pykan
- adding Flow
- adding acoustic backprop
- adding L4 capacity

but re-evaluate the acoustic topology.

This is actually one of the project's biggest advantages:

**You have already built a good mechanism for "stopping model-piling upon failure."**

---

# My Final Judgment

If I must write a number for the project committee today, I would write:

> **The engineering success probability of the current Route B whole-project reaching "intelligible Chinese singing + controllable + physics chain sound" is currently around 60%, with a reasonable range of 55–70%.**

But I would not interpret it as "there's still a 40% chance of failure."

A more accurate description is:

> **60% assumes continuing on the current architecture and strictly executing the make-or-break gates P0→P7.**

And this number is **highly updatable**:

|Experiment Result|My Update to Overall Success Probability|
|---|--:|
|Real OpenCPOP geometry inversion succeeds|↑ 5–10 pp|
|Nasality D6 succeeds|↑ 3–5 pp|
|/p t k/ acoustic + intelligibility PASS|↑ 10–15 pp|
|/s ʃ/ acoustic + intelligibility PASS|**↑ 15–20 pp**|
|Singer adaptation PASS|↑ 5–10 pp|
|/p t k/ FAIL|↓ 10–20 pp|
|/s ʃ/ FAIL and not fixable by a local source|**↓ 25–40 pp**|
|Continuing to rely on Stage-2 three-archetype geometry|**↓ a lot**|

So if you asked me where the project's **most worthwhile next spend of compute/development time** is, the answer is not continuing to optimize KAN.

It is to quickly build one very small, very hard experiment:

> **Do only `/a/ → /s/ → /a/` and `/a/ → /t/ → /a/`, requiring independent FDTD + acoustic event gates + PER/recognition tests to all pass.**

The value of this experiment could be an order of magnitude higher than training dozens more KAN checkpoints.

Because it directly answers the project's most central question:

> **"Does this physical tract architecture actually have the capacity to express genuine Chinese consonants?"**

If the answer is **yes**, I would significantly raise my judgment of the project's final success; if **no**, the project should stop early and decisively rather than keep piling on models.

---

## Q&A

How should the G3 PER/recognition gate be implemented for the minimum /a/→/s/→/a/ and /a/→/t/→/a/ experiment?self-contained closed-set recognizer？build a 3-way phoneme classifier over acoustic features of the rendered audio (aperiodicity, spectral centroid,formant slope),cross-validated on multiple rendered repeats -> PER/FER. No downloads, deterministic, phoneme-level?


Yes. For this **minimum /a/→/s/→/a/ and /a/→/t/→/a/** experiment, I would implement G3 as a **self-contained, deterministic, closed-set acoustic recognizer**, with one important modification:

> **Do not make the recognizer depend on the same handcrafted feature assumptions that the experiment is trying to validate.**

So I would use the proposed `aperiodicity + spectral centroid + formant slope` features, but make G3 a **small, transparent temporal classifier**, not a generic ML classifier whose capacity could hide failures.

## Recommended G3 design

### 1. Task definition

Each rendered sequence has exactly three phoneme regions:

```text
/a/        /s/ or /t/        /a/
|----------|------------------|
      C event window
```

The closed set is:

```text
{ /a/, /s/, /t/ }
```

But the actual experiment should have **two levels of recognition**:

### G3-A: consonant identity

Given the middle region:

```text
/a s a/ → s
/a t a/ → t
```

Measure:

```text
FER_C = incorrect consonant predictions / total consonant tokens
```

This is the primary gate.

### G3-B: whole sequence

Given the entire utterance:

```text
/a s a/ → a-s-a
/a t a/ → a-t-a
```

Measure:

```text
PER = phoneme errors / reference phonemes
```

This catches a pathological case where the middle consonant is recognizable only because the classifier knows where the middle region is.

---

# 2. Don't train on the test render

This is the most important methodological point.

If the purpose is to establish that the **physics-generated /s/ and /t/** are actually distinguishable, don't do:

```text
generate 100 /a-s-a/
generate 100 /a-t-a/
↓
random train/test split
```

because repeated renders from the same deterministic parameterization are not independent samples.

Instead, create **independent perturbation axes**.

For example:

```text
phoneme     F0       duration       intensity       geometry variation
/s/         180      ±10%           ±2 dB           ±small
/t/         180      ±10%           ±2 dB           ±small
```

and generate several deterministic seeds/configurations.

Then use **grouped cross-validation**:

```text
Group = utterance configuration / parameter set
```

Never put variants from the same group into both train and test.

---

# 3. Feature set

I'd use three feature families, but explicitly separate **event features** from **vowel features**.

### A. Aperiodicity

For each short-time frame:

```text
HNR / periodicity proxy
spectral flatness
zero-crossing rate
aperiodic energy ratio
```

You don't need all four initially.

A robust minimal vector is:

```text
R_ap
spectral_flatness
```

The important question for `/s/` is:

> Does aperiodic energy appear during the constriction interval?

---

### B. Spectral shape

Use:

```text
spectral centroid
spectral bandwidth
spectral flatness
high-frequency / total-energy ratio
```

For `/s/`, the high-frequency distribution is much more informative than centroid alone.

I'd therefore make:

```text
HF_ratio = E[4–8 kHz] / E[0.3–8 kHz]
```

a first-class feature.

Don't extend this to >8 kHz initially; your current Route-B scope does not need it.

---

### C. Formant trajectory

For the surrounding `/a/`:

```text
F1(t)
F2(t)
ΔF1
ΔF2
```

but don't use absolute F1/F2 as the main consonant discriminator.

Use transition features:

```text
F1_slope_before
F2_slope_before
F1_slope_after
F2_slope_after
F2_locus_proxy
```

This matters particularly for `/t/`.

---

# 4. Use a temporal representation

I would **not** collapse the entire consonant to one feature vector.

Represent the middle interval as normalized time:

```text
τ = 0 ... 1
```

and sample, say:

```text
20 frames
```

per consonant interval.

So one example becomes approximately:

```text
20 × [
    aperiodicity,
    spectral_flatness,
    centroid,
    HF_ratio,
    F1,
    F2,
    ΔF1,
    ΔF2
]
```

Then use a very small classifier.

---

# 5. Classifier: keep it deliberately boring

For the first gate, I would use:

> **regularized logistic regression or linear discriminant analysis**

rather than CNN/RNN/Transformer.

Why?

Because G3 is supposed to answer:

> **Is there enough acoustic evidence in the rendered signal to distinguish the phonemes?**

not:

> How powerful a neural recognizer can I train?

A linear/low-capacity classifier makes the gate much harder to game.

A reasonable hierarchy is:

```text
G3-0  deterministic feature extraction
G3-1  logistic regression
G3-2  grouped cross-validation
G3-3  held-out render evaluation
```

If logistic regression cannot distinguish `/s/` and `/t/`, that's valuable evidence.

---

# 6. But don't train the classifier only on your own synthetic output

This is where I would slightly change your proposal.

If you train:

```text
classifier ← rendered /a s a/ + rendered /a t a/
```

and test on held-out rendered audio, you are measuring:

> **synthetic separability**

not necessarily phonetic validity.

That is still useful, but it should be named correctly.

I'd therefore have two sub-gates.

### G3-S: Synthetic separability

```text
Train/test:
rendered data only
```

Question:

> Can the physical renderer generate acoustically separable `/s/` and `/t/`?

### G3-P: Phonetic plausibility

If a small real reference set is available later:

```text
real /a-s-a/
real /a-t-a/
```

use it **only as an external reference**, not to train the renderer.

Question:

> Do the synthetic acoustic cues fall in the same broad feature region as real phonemes?

This second gate can be deferred.

It should **not block the minimum no-download experiment**.

---

# 7. The deterministic experiment matrix

I would make the first experiment very small.

For each:

```text
/a s a/
/a t a/
```

generate, for example:

```text
N = 30 independent deterministic configurations
```

vary:

```text
F0
consonant duration
vowel duration
overall amplitude
small geometry perturbation
```

with fixed seeds.

Then:

```text
20 groups → development
10 groups → final held-out test
```

or 5-fold grouped CV if you want the first estimate immediately.

The critical rule is:

> **The test group must never influence feature normalization, hyperparameter selection, or classifier fitting.**

---

# 8. Add a negative control

This is essential.

Run the same G3 recognizer on a deliberately crippled version:

```text
/a s a/ with event source disabled
/a t a/ with closure/burst disabled
```

If the recognizer still gets 95–100% accuracy, you've discovered that G3 is exploiting some irrelevant artifact.

For example:

```text
phoneme label
     ↓
amplitude difference
```

instead of:

```text
/s/ → aperiodic HF energy
/t/ → closure + burst + transition
```

So G3 should have an **ablation suite**:

|Condition|Expected information|
|---|---|
|Full renderer|primary|
|no event source|`/s/` should degrade|
|no closure/burst|`/t/` should degrade|
|shuffled temporal order|transition-sensitive features should degrade|
|amplitude-normalized|removes trivial loudness cue|
|F0-normalized|removes pitch shortcut|

This makes the gate substantially stronger.

---

# 9. G3 should not only report PER

I'd require a small report:

```text
G3
├── consonant FER
├── whole-sequence PER
├── confusion matrix
├── fold mean ± std
├── held-out accuracy
├── /s/ aperiodicity/HF effect
├── /t/ closure/burst effect
├── F2 transition effect
└── ablation results
```

For example:

```text
                 predicted
             a      s      t
reference a  ...
         s  ...
         t  ...
```

The most important cells are:

```text
s → t
t → s
```

because they tell you whether the physical mechanisms produce distinct consonant identities.

---

# 10. Proposed hard gate

For this **minimum experiment**, I would avoid setting an artificially high PER requirement before seeing the distribution.

I'd define the gate in layers:

### G3-PASS

All of:

```text
1. held-out consonant accuracy ≥ 90%
2. /s/ and /t/ both have recall ≥ 85%
3. whole-sequence PER ≤ 10%
4. performance stable across grouped folds
5. full renderer > relevant ablation
6. confusion is not explained by amplitude/F0 shortcut
```

But I'd make one distinction:

**90% should be a provisional engineering gate, not a claim that 90% equals human intelligibility.**

The real purpose at this stage is:

> **demonstrate that the physical chain creates a robust acoustic distinction between two fundamentally different consonant mechanisms.**

---

# 11. One more gate is particularly important for `/s/`

For `/s/`, I would add an explicit **event-presence gate** before recognition:

```text
Aperiodic-event detection:
energy during target constriction
---------------------------------
total energy
```

and:

```text
HF_ratio(s) > HF_ratio(a)
```

with a statistically robust effect across repeats.

Otherwise the classifier might recognize `/s/` from some accidental geometry artifact.

For `/t/`, similarly:

```text
closure → low/near-zero source energy
       →
release burst
       →
post-release aspiration/voicing
```

should be visible in the waveform/STFT.

Thus:

> **G3 recognition should never be the only evidence.**

It is the final compact recognition gate sitting on top of explicit acoustic-event gates.

---

# Recommended final G3 architecture

I would freeze the minimum implementation as:

```text
                    rendered waveform
                           │
             ┌─────────────┴─────────────┐
             │                           │
       event features               transition
             │                           │
    ┌────────┼────────┐             ┌────┴────┐
    │        │        │             │         │
 aperiod.  HF ratio  centroid      F1       F2 slope
    │        │        │             │         │
    └────────┴────────┴─────────────┴─────────┘
                           │
                    temporal pooling
                           │
                logistic regression
                           │
             ┌─────────────┴─────────────┐
             │                           │
       consonant FER                 whole PER
             │                           │
             └─────────────┬─────────────┘
                           │
                     G3 PASS/FAIL
```

with:

```text
NO external model
NO pretrained ASR
NO downloads
NO neural recognizer
NO random frame split
NO train/test leakage
```

That is exactly the kind of **self-contained, deterministic G3** I would want for the `/a/→/s/→/a/` and `/a/→/t/→/a/` feasibility experiment.

And I would explicitly name the result **“synthetic closed-set phoneme separability”**, not “proof of intelligibility.” The latter requires a subsequent external-real-data or human-listening gate. This distinction is consistent with the Route-B guidance's warning that the current gates establish chain correctness rather than intelligibility.

---

Where should the aperiodic event source be injected for this feasibility probe? (The doc's P3-H1: constrained aperiodic source at the constriction junction.)

For this **P3-H1 feasibility probe**, I would inject the aperiodic source **at the modeled constriction junction inside the L3 waveguide**, not at the glottal/source boundary and not as a waveform-level post-filter.

The conceptual topology should be:

```text
                 glottal source
                      │
                      ▼
      ┌─────────────────────────────────┐
      │        L3 Kelly–Lochbaum        │
      │                                 │
      │  A19[0] ... A19[k-1] ... A19[43]│
      │                    ▲            │
      │                    │            │
      │              constriction       │
      │                    │            │
      │              + s_event(t)       │
      │                    │            │
      └────────────────────┼────────────┘
                           │
                           ▼
                       radiation
```

### More precisely: inject it at the **junction associated with the minimum-area constriction**

For the probe, define:

```text
k_c = argmin_k A_k(t)
```

or, preferably, use the **planned articulatory constriction location** rather than recomputing it from a noisy predicted area function.

Then inject a **pressure/volume-velocity perturbation at that junction**, depending on how your existing Kelly–Lochbaum implementation represents traveling waves.

I would **not** implement:

```text
waveform = L3(glottal)
waveform += noise
```

because that tests a generic noise mixer, not the hypothesis in P3-H1.

Nor:

```text
glottal_source += noise
```

because that makes the source effectively global and cannot establish that the constriction is responsible for the frication.

---

## For `/s/`

The intended causal chain is:

```text
A19 constriction
       ↓
very small constriction area
       ↓
local event source at junction
       ↓
upstream/downstream wave propagation
       ↓
front-cavity filtering
       ↓
aperiodic /s/-like spectrum
```

So the source should have at least:

```text
s_event(t) =
    envelope(t)
  × stochastic_component(t)
  × spectral_shaping
```

with parameters controlled by the articulatory state:

```text
constriction_degree
constriction_location
event_strength
event_band
event_duration
```

For this **minimum feasibility experiment**, I would keep the stochastic source deliberately simple. You are testing whether the topology can produce the required acoustic phenomenon, not attempting to model turbulence accurately.

---

# Important: use a source/sink pair, not an arbitrary additive pressure

There is a subtle implementation issue here.

A Kelly–Lochbaum junction has two traveling-wave directions. An event source should therefore enter the **junction scattering equations** as a localized excitation, rather than simply modifying one outgoing sample.

Conceptually:

```text
incoming waves
      ↓
┌──────────────────┐
│ junction scatter │ ← s_event(t)
└────────┬─────────┘
         │
    outgoing waves
```

This preserves the fact that the generated disturbance propagates in **both directions**.

For example, abstractly:

```text
p⁺_L, p⁻_R
     │
     ▼
 [ junction ]
     ▲
 s_event
     │
     ▼
p⁻_L, p⁺_R
```

The exact sign/normalization should follow your existing L3 wave-variable convention; I would **not invent a new pressure/velocity convention just for P3-H1**.

---

# What about `/t/`?

This is actually useful because it gives you a different test of the same injection mechanism.

For `/t/`:

```text
closure
   ↓
constriction/closure
   ↓
event accumulation
   ↓
release
   ↓
short burst
   ↓
aspiration/voicing transition
```

The event source should therefore be **gated by the release state**.

Something like:

```text
s_event(t)
    = 0                 during closure
    = burst_envelope    at release
    = aspiration        immediately after release
```

rather than continuously injecting noise throughout `/t/`.

That gives you an important causal distinction:

```text
/s/ : sustained local aperiodic source
/t/ : transient release event
```

If both `/s/` and `/t/` become distinguishable under this topology, that's much stronger evidence than simply training a classifier to separate two arbitrary noise patterns.

---

# Where I would NOT put it

### ❌ Glottal source

```text
glottis → noise → L3
```

This tests source noise, not constriction-generated frication.

### ❌ After L3

```text
L3 → add_noise() → output
```

This bypasses the tract and front-cavity filtering.

### ❌ At every junction

```text
noise[k] for every k
```

This destroys the localization hypothesis.

### ❌ Directly inside the geometry

Don't perturb:

```text
A_k ← A_k + noise
```

The event source is an **acoustic excitation**, not geometry noise.

---

# The minimum P3-H1 implementation I'd freeze

For the first probe, I would make exactly one new L3 primitive:

```text
LocalAperiodicJunctionSource
```

with:

```text
location      : k_c
enabled       : bool
amplitude     : bounded
envelope      : deterministic
band          : bounded
seed          : fixed
```

and:

```text
L3(
    A19,
    glottal_source,
    event_source=None
)
```

rather than changing the whole renderer architecture.

For `/s/`:

```text
event_source.location = k_s
event_source.envelope = sustained
```

For `/t/`:

```text
event_source.location = k_t
event_source.envelope = short_release_burst
```

with **all other L3 parameters held as constant as possible**.

---

## One particularly important experimental control

Run:

```text
A: full P3-H1
B: same constriction, event source OFF
C: event source ON, constriction removed
D: event source ON, location displaced
```

The expected causal signature is approximately:

```text
A: strong /s/ or /t/ cue
B: cue collapses
C: much weaker/incorrect cue
D: acoustic spectrum changes
```

If **C produces the same result as A**, the experiment has not demonstrated that the constriction junction matters.

If **D produces essentially the same result as A**, the source location is probably not doing meaningful physical work.

That is why I would regard **source localization + ablation** as part of P3-H1 itself, rather than merely an implementation detail.

The Route-B guidance describes Path 3 as requiring an aperiodic excitation **at the constriction junction** and treats this as a scope expansion from vowel synthesis toward full articulatory synthesis.

So for the minimum `/a-s-a/` / `/a-t-a/` probe, I would keep the intervention **surgical**: one localized junction source, no CFD, no new global source topology, and no L4 involvement. The question is simply whether **localized excitation + constriction + existing L3 propagation** can generate the necessary consonant acoustic event.

---

