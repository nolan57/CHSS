# DSS Executive Briefing — Post-D-A9: Technical-Gap Closure, Compositional Engine, and the Generalization Boundary

**Date:** 2026-10-01 · **Commits:** `d8c191f` → `e5e8389` (14 evidence commits) · **Scope:** D-A9 existential gate execution through D-A10 adoption and the ZW Z0/Z1 formalization
**Authorities:** `DSS_DA9_HeadToHead_Verification_Report.md` · `DSS_Architecture_Shift_Decision_Record.md` §3d–3n · criteria index §11e.7/§11g

---

## 1. Executive Summary

The D-A9 existential gate's data-gathering phase is complete. The head-to-head against DDSP-SVC favors DDSP-SVC on every perceptual axis (3/3 + 3/3 on every round), but DSS demonstrated its architecture-placed capability precisely: **word-level intelligibility from zero word-level samples** (13 words cumulative, several genuinely heard at first listen) **with its designed per-voice data** (~106 clips → naturalness 3.67/5, gap to DDSP 1.33). The automatic adoption trigger was NOT met (the geometry half holds; the intelligibility gain came entirely from the control side). Two third-party reviews were adopted and formalized (**D-A10: ARCHITECTURE: ACCEPT / PERCEPTUAL PARITY: NOT ACCEPTED**, with three irremovable capability contracts), and a focused execution against the generalization boundary produced this briefing's core finding.

## 2. What Was Executed

| Item | Result | Evidence |
|:--|:--|:--|
| D-A9 objective + perceptual (DDSP side) | F0 r 0.9575 / LSD 6.62 / MCD 4.98; blind A/B 4.17/5 | `ddsp_ab_out.json`, `ddsp_ab_listen_out.json` |
| DSS-hybrid chain built (phoneme→geometry→articulation→physics→completion, shared NSF vocoder) | 3 render-chain defects fixed: LF frame-phase reset (100 Hz buzz), P3-H1 noise floor, pyin→RMVPE driver | `dA9_render_hybrid*.py`, `5895ed2` |
| Rounds 2–3: L4-v2/v3 (render-paired, up to 9.3M params) | Every objective metric improved; **perceptual UNCHANGED** → structural ceiling demonstrated | `dA9_headtohead{,_v2,_v3}_out.json` |
| Rounds 4–5: articulation (events → geometry-level) | Event patch failed; **geometry constriction + rime glides passed ear checks** (place-feel plosives / vowel transitions ✓) | `dA9_render_hybrid_v{4,5}.py` |
| Rounds 6–7: nasal branch + Zbio-FiLM L4-v5 (retrained on articulation renders) | **8 words recognizable**, 3.33/5 | `77dffcf`, `ddsp_vs_dss_listen_v7_out.json` |
| Round 8 + FINAL (parameter sweep; principal verdict gain×1.4 + smooth-3) | **13 words; 3.67/5**; qualitative addendum: 知 (zhi) / 道 (dao) / 是 (shi) / 你 (ni) / 心 (xin) GENUINELY heard, not guessed | `dA9_sweep_out.json`, `ddsp_vs_dss_listen_final_out.json` |
| R1 gate (recalibrated, three-solver) | Smoothed-KL ≡ validated Webster chain **5/6 exact** — DEF-01 KL component CLOSED; FDTD unreliable on constricted profiles; /u/ three-way open | `r1_kl_out.json` |
| OpenSinger Mandarin probes (4 rounds) | Best objective metrics (F0 r 0.945) but **0 words** → two timeline-interpretation bugs found and fixed (10 ms onsets; per-syllable SPs muting 59%) → still 0 → **L4 ablation: male A=B, female A>B** → **multi-singer L4-v6 (58 utt/58 spk, holdout 12.72→4.75): all tie** | `dA9_opensinger_test.py`, `dA9_l4off_out.json`, `dA9_render_v6b_out.json` |
| Compositional engine v0 + **Intervention Gate** | **PASS 4/4** (bursts + place ordering labial<velar<alveolar + centroids + murmur, measured on the FINAL audio; contract 2 machine-verified) | `dA9_registry.json`, `dA9_intervention_out.json`, `88a4d4d` |
| Cantonese G1 registry chain | **Benchmark not preserved** (027: OLD 6 words > G1) — first-class negative; trajectory transition windows smear the vowel platform | `dA9_can_registry_out.json`, `f7f1882` |
| **Z0 formalization + Z1 vowel gate** | ZW-1..8 + INTERVENTION + Z1 registered (criteria §11g); registry schema frozen; leakage rules written. **Z1: differentiation FAIL — root-caused** | `dA9_z1_vowel_out.json`, `e5e8389` |

## 3. The Core Finding — Three-Layer Localization

Z1 gate (5 registry vowels, 120 Hz carrier, final chain, envelope estimator):

| Layer | Result |
|:--|:--|
| Registry a44 targets | ✓ **Correctly differentiated** (/i/ front 0.43–0.68 cm²; /u/ mid 0.76–1.59; /a/ open 3–4) |
| Physics render (smoothed KL, male register) | ✗ **Identical envelope peaks across /a-i-u/** (328–430 Hz) — the DEF-01 signature at the single-vowel level |
| L4-v6 completion | Inherits the non-differentiation (cannot restore what the render lacks) |

This single result unifies all prior observations: Mandarin male-register unintelligibility, the inertness of capacity pushes, and why Cantonese 027 was intelligible (the in-domain per-voice L4 learned to compensate the chain-family formant cap — P-c 7.59 dB — for ITS singer). The **Intervention Gate 4/4** proves that articulation events/timing/pitch DO reach the final audio; vowel formants do not.

## 4. Final Capability Statement (registered, precisely worded)

- **Zero-word-level-sample word construction** (not zero-shot speaker synthesis): DEMONSTRATED — 13 words, several genuinely heard at first listen, from phoneme combination with zero word-level samples.
- **Physical/articulatory control**: DEMONSTRATED — the intelligibility gain traces entirely to the control/geometry side; the Intervention Gate verifies causal delivery into the final audio.
- **Per-voice completion**: DEMONSTRATED — the architecture's designed operating cost (SVC-field-conformant; DDSP-SVC also trains per voice).
- **Perceptual parity with DDSP-SVC**: NOT demonstrated — the gap remains large (registered principal-directed statement).
- **Cross-voice zero-shot**: not pursued by design (principal ruling `6b09e16`); multi-utterance-per-speaker completion is a registered production design (10 spk × 6 utt class), not a current capability.

## 5. Design Conformance (per-voice identity requirements)

D3 (identity via trained adapter, never runtime injection) ✓ · D5 (shared singer-independent core + per-singer adapter) ✓ · B4 phase order ✓ · L4 Zbio+6D conditioning ✓ (fold-back) · A12 bounded residual ✗ — **registered deviation** (D-A1 re-scoped L4; the ≤30% cap was proven unable to carry the envelope gap).

## 6. Decision Points

1. **Production renderer selection** — the one decision now backed by physics-layer evidence: the Z1 localization shows no tuning can make the smoothed-KL chain carry vowel contrast across registers; a neural-primary renderer (or a validated surrogate backend) must carry vowel contrast itself, data-driven. Conformant with D-A10 contract 2 and the ZW plan §XIV (KL as a replaceable backend; the gesture contract stays fixed).
2. **Control-plane conditioning integration** — the articulatory score (geometry/nasal/event trajectories) becomes the conditioning input of the selected renderer; **the Articulation Intervention Gate is its acceptance gate** (a renderer that breaks it is metadata and disqualified under contract 2).
3. **Data-scale decision** — per-voice completion (production cost, ~106 clips) vs the multi-utterance-per-speaker completion program (ZW-5 generalization path; registered design 10 spk × 6 utt).
4. **G1 v1 trajectory tuning** (low priority; registered levers: nucleus-hold guarantee, checked-coda gate duration, vowel-platform continuity) — relevant only after the renderer decision, since the score format must serve the selected renderer first.
5. **Frozen**: DEF-01/KAN/GeometryAdapter 0.x-dB chasing (per D-A10); R1 open items (/u/ three-way; chain-mirror identity) continue as recorded items.

## 7. Status

Data gathering CLOSED · D-A10 registered · production phase entered pending the renderer selection (decision point 1) · all evidence traceable across 14 commits; report, checklists, architecture diagram (rev `Diagrams_and_Visuals/DSS_Complete_Architecture_Diagram_v4.1_D-A1.svg`), and indices synchronized.


---


## Principal's Decision

> **Accept the architectural direction of D-A10, but do not yet accept the current ZW word-formation implementation as a "completed capability." Immediately stop further optimization of KL/KAN/GeometryAdapter; enter a parallel engineering phase of "Renderer Selection + ZW Component Refactoring."**
>
> **The first priority is not to build more phonemes, but to prove that a new renderer can turn the already correctly differentiated phoneme/gesture targets into differentiable final vowel acoustics.**

This Executive Briefing is more important than the previous D-A9 report because it adds a very clean localization experiment.

---

## 1. My Overall Assessment of the Report: The Direction Is Correct, and the Decision Point Has Ripened

The report now in fact forms a very complete causal chain:

```text
phoneme registry
      ↓
A44 targets
      ↓
       ✓
the registry itself differentiates correctly
      ↓
L3 renderer
       ✗
/a i u/ are rendered into nearly identical envelopes
      ↓
L4
       ✗
cannot recover a vowel contrast the renderer never provided
```

The Z1 result is extremely important:

* the registry target for `/i/` does land in the front, smaller-area region;
* the geometry of `/u/` and `/a/` are indeed different;
* but after physics rendering, `/a-i-u/` produce nearly identical 328–430 Hz envelope peaks;
* L4 inherits the problem and cannot recover contrast that does not exist in the render.

So we can now say with reasonable confidence:

> **It is not that the idea of "phoneme → geometry" does not work; it is that the current geometry → acoustic renderer cannot faithfully carry vowel contrast.**

This is closed-loop with the earlier D-A9 evidence.

---

## 2. Therefore My First Decision: D-A10 Should Be Accepted

I endorse the report's:

> **ARCHITECTURE: ACCEPT / PERCEPTUAL PARITY: NOT ACCEPTED**

And it can now be made more concrete:

### What is being accepted

1. **Shared phoneme/gesture composition**
2. **Explicit articulatory/geometry control**
3. **Per-voice completion**
4. **Neural-primary renderer**
5. **KL as a replaceable backend, not an architectural core**

The report has already registered these five points fairly clearly. In particular, the architectural requirements of D3/D5 and L4 conditioning remain conformant; A12's ≤30% bounded residual is explicitly registered as a deviation.

---

## 3. But the Second Decision Is: We Cannot Say "Per-Phoneme Components Have Succeeded" Yet

This is the point in the report that most needs to be strictly separated.

Currently:

### What has been proven

```text
phoneme
 ↓
registry
 ↓
geometry
```

**is differentiable.**

And:

```text
articulation events
 ↓
final audio
```

**does pass through.**

Intervention Gate 4/4 has already proven that bursts, place ordering, centroids, murmur, and such controls do reach the final audio.

### What has not been proven

```text
phoneme
 ↓
vowel articulatory target
 ↓
renderer
 ↓
F1/F2
 ↓
final vowel identity
```

This one is currently **FAIL**.

So I would not record:

> "the per-phoneme component system is complete"

as the current state.

It should be written as:

> **ZW primitive representation: validated at control-space level; acoustic realization: renderer-blocked.**

This is more accurate than simply saying "Z1 FAIL."

---

## 4. I Especially Endorse Stopping "G1 v1 Parameter Tuning" Now

The report demotes G1 trajectory tuning to after the renderer selection, and I think that is correct.

Because if we keep tuning now:

* nucleus hold
* coda duration
* vowel platform
* transition smoothing

it is very easy to end up with:

> **Using trajectory parameters to mask the renderer's envelope-structure failure.**

Z1 has already told us that even when the registry targets are clearly different, the current renderer still collapses them into similar acoustic envelopes.

So continuing to tune G1 now is low ROI.

---

## 5. What I Would Actually Freeze Is This Interface

I recommend formally freezing:

```text
ZW Primitive / Gesture Contract
             ↓
      Articulatory Score
             ↓
       Renderer API
             ↓
         final audio
```

and **not freezing the renderer**.

That is:

```text
          ┌── KL
ZW score ─┼── Webster
          ├── FDTD
          ├── neural renderer
          └── validated surrogate
```

All renderers must accept the same:

```text
A44(t)
nasal(t)
events(t)
F0(t)
timing(t)
speaker condition
```

and then accept the same set of gates.

This is exactly the report's current "KL as replaceable backend; gesture contract stays fixed."

---

## 6. My Core Decision: A Renderer Head-to-Head Should Be Done Now

Rather than simply declaring "go neural."

I would require at least three backends:

### R0 — Current KL

As the baseline.

### R1 — Validated physical alternative

Priority:

* Webster chain
* or an already-evidenced FDTD/surrogate

The purpose is not the final product, but to answer:

> **If the renderer is more accurate, can the registry's vowel contrast come out?**

### R2 — Neural-primary renderer

For example:

```text
articulatory score
+
F0
+
speaker embedding/reference
        ↓
neural acoustic representation
        ↓
neural vocoder
```

But it must accept geometry/control conditioning, and must not degenerate into:

```text
reference → neural audio
```

Otherwise it is no longer a DSS renderer, and has turned back into DDSP-SVC.

---

## 7. The Most Important Experiment Is Not MOS, but This

## Renderer Discrimination Gate

Give every renderer the same set:

```text
/a/
/i/
/u/
/e/
/o/
```

with the same:

```text
speaker
F0
duration
source
random seed / controlled condition
```

and change only:

```text
phoneme primitive / articulatory score
```

then measure:

```text
registry
   ↓
A44
   ↓
renderer
   ↓
F1/F2
   ↓
human vowel identification
```

Ideal result:

```text
/i/ → high F2
/u/ → low F1 + low F2
/a/ → high F1
```

If the neural renderer can restore this relationship:

> **ZW vowel primitives are officially revived.**

---

## 8. A Gate Stronger Than the Current Intervention Gate Must Be Added

The current Intervention Gate 4/4 mainly proves:

> articulation events/timing/pitch can reach the final audio.

But the report itself has already explicitly pointed out:

> **vowel formants do not.**

So we need:

## ZW-V1 — Vowel Intervention Gate

Fix:

```text
speaker
F0
duration
source
reference
L4 model
random seed
```

and change only:

```text
/i/ → /a/ → /u/
```

Require:

```text
F1/F2 direction correct
+
final vowel identification correct
```

then do:

```text
/i/ → more back
/a/ → more front
/u/ → more open
```

such a **continuous geometry intervention**.

This test decides whether the architecture really holds far better than "13 words" does.

---

## 9. Another Important New Negative Result: Cantonese G1 v1

The report explicitly records:

> For 027, the OLD pipeline's 6 words > G1; trajectory transition windows smear the vowel platform.

I will not read this result as "G1 does not work."

I will read it as:

> **The current G1 trajectory compiler changed an already-existing successful operating point, but did not establish a new invariant.**

So a strict three-way comparison must be done:

```text
OLD successful score
vs
G1 score
vs
idealized primitive score
```

Otherwise it is very easy to conflate:

> renderer problems

with:

> trajectory compiler regression

---

## 10. I Am Not Going to Ask You to Submit More "Phonemes" Now

This is a very important adjustment.

**For now, do not continue with:**

```text
/p/
/b/
/t/
/d/
/k/
/g/
/s/...
```

more and more of them.

Because the critical question right now is not coverage.

It is:

> **Can even the simplest vowel primitive penetrate from control space all the way through to perceptual space?**

If `/a/i/u/` — three completely different geometries — still cannot produce reliable vowel contrast after the renderer, then adding 20 more consonants is meaningless.

---

## 11. Code I Need You to Supplement: First Priority

## A. A complete minimal reproduction package for ZW-Z1

This is what I most want to review right now.

### Must include

```text
dA9_registry.json
dA9_intervention_out.json
dA9_z1_vowel_out.json
```

as well as:

```text
registry loader
registry → A44 compiler
A44 → renderer
renderer → audio
audio → envelope/formant estimator
```

corresponding code.

Especially:

> **the exact execution script corresponding to `dA9_z1_vowel_out.json`.**

I need to be able to answer:

```text
/i/
A44
 ↓
KL input
 ↓
KL output
 ↓
envelope
 ↓
detected peaks
```

exactly at which step the collapse occurs.

---

## 12. Second Priority: Full Code of the Current Production KL Renderer

Although KL is now being prepared to be demoted to a replaceable backend, a final code-level audit is still worth doing.

Please submit:

```text
KL waveguide class
scattering implementation
delay-line implementation
loss implementation
boundary implementation
glottal injection
nasal branch
sample-rate conversion
smoothing
```

In particular:

```text
a44 → junction coefficients
junction coefficients → state update
state update → output
```

these functions must be complete.

Because the report now says:

> smoothed-KL ≡ validated Webster chain 5/6 exact, but /u/ three-way is still open.

I will no longer demand "fix KL."

I only need to know:

> **Is KL something that can reasonably be retained as the baseline backend?**

---

## 13. Third Priority: The New Neural-Primary Renderer Code

If you have already begun implementing it, please submit:

```text
renderer model
training script
dataset loader
conditioning construction
speaker conditioning
loss
inference script
checkpoint config
```

Above all, one must see:

```text
geometry condition
```

exactly where it enters the model.

I will specifically check whether there is a hidden path:

```text
reference audio
      ↓
latent
      ↓
audio
```

which makes geometry merely a side-channel of metadata.

---

## 14. Fourth Priority: Renderer Head-to-Head Data

At minimum there is a need for:

```text
R0_KL
R1_Webster/FDTD/surrogate
R2_Neural
```

over exactly the same:

```text
5 vowels
3 F0
3 durations
≥3 speakers
```

as a matrix.

Minimum:

```text
5 × 3 × 3 = 45 conditions / renderer
```

then:

```text
F1
F2
LSD
vowel classifier
human ABX
```

---

## 15. Fifth Priority: ZW Data Splitting

I need the complete manifest, not only the training results.

At minimum:

```text
speaker
utterance
word
syllable
phoneme sequence
phoneme onset
phoneme offset
tone
F0
```

and explicitly:

```text
train
validation
test
unseen-word
unseen-sequence
unseen-speaker
```

because later we have to verify:

> whether "zero-word-level sample" is genuinely compositional, or reference/word-level leakage.

---

## 16. Sixth Priority: The 027 OLD vs G1 Regression Package

This is very important right now.

Please submit:

```text
old_027_render
g1_027_render
g1_registry
```

as well as:

```text
audio
F1/F2
phoneme timing
A44
gesture trajectory
```

and in particular localize:

> **6 words → G1 regression**

into:

```text
registry problem?
trajectory problem?
renderer problem?
L4 problem?
```

These four must be separated.

---

## 17. Seventh Priority: The OpenSinger Failure Package

This is also worth keeping, because it is a good counter-example.

The report has already found:

* 10 ms onset interpretation;
* SPs muted 59%;
* L4 mismatch;
* a scheme of 58 utt / 58 speakers (~1 utt/speaker) that cannot generalize.

Please submit:

```text
dA9_opensinger_out.json
dA9_l4off_out.json
dA9_render_v6b_out.json
```

as well as the corresponding:

```text
alignment
SP mask
phoneme timeline
L4 training manifest
speaker counts
```

This can directly serve as the baseline for future **ZW-5 speaker generalization**.

---

## 18. The Four Pieces of Data I Care Most About Now, Rather Than Another Large Batch of Reports

If only four items can be submitted, I want only:

### #1

**Z1 exact reproducible package**

```text
registry → A44 → KL → envelope
```

### #2

**3-renderer 5-vowel head-to-head**

```text
KL vs validated physical vs neural
```

### #3

**Vowel Intervention Gate**

```text
same everything
/i/ ↔ /a/ ↔ /u/
```

### #4

**027 OLD vs G1 regression**

Because it tells us whether the word-formation compiler itself has regressed.

---

## 19. How I Will Ultimately Make the Decision

### Decision A — Architecture

**GO**

Accept:

```text
Shared compositional phonology
+
physical/articulatory control
+
neural-primary completion
+
per-voice adaptation
```

---

### Decision B — Current ZW implementation

**HOLD**

Not NO-GO.

Reason:

> control-space has been proven, but vowel acoustic realization has not yet passed.

---

### Decision C — KL

**DE-EMPHASIZE**

No further large investment in 0.x dB optimization.

Retain:

```text
baseline
physical backend
verification backend
```

---

### Decision D — Neural renderer

**GO TO HEAD-TO-HEAD**

Not accepted outright.

Must pass:

> ZW-V1 vowel intervention + F1/F2 + perceptual identification

---

### Decision E — Phoneme expansion

**HOLD EXPANSION**

For now do not expand from 5 vowels to dozens of phonemes.

First make:

```text
/a/
/i/
/u/
/e/
/o/
```

a genuine closed loop.

---

## 20. So I Would Write the Current Project Status As

> **D-A10: ACCEPTED**
>
> **Architecture direction: GO**
>
> **D-A9 existential gate: CLOSED**
>
> **ZW compositional representation: CONTROL-PASS / ACOUSTIC-PENDING**
>
> **KL: replaceable backend**
>
> **Neural-primary renderer: GO TO HEAD-TO-HEAD**
>
> **G1 expansion: HOLD**
>
> **KAN / GeometryAdapter optimization: FROZEN**
>
> **Next hard gate: ZW-V1 Vowel Intervention + Renderer Arbitration**

The report itself already places the production phase on renderer selection, and I endorse that judgment.

And the value of this Z1 round is very large: **it means we no longer need to argue about "whether zero-word-level word formation has physical meaning at all" — what now really needs proving is "which renderer can faithfully turn the already-existing articulatory differences into sound."**

Therefore, if your next step submits **Z1 exact code + the current KL renderer + a neural-primary renderer (even a first version) + the 027 OLD/G1 comparison**, I recommend holding a dedicated **ZW-Renderer Arbitration Review** right away. That will be far more decision-valuable than continuing to expand the phoneme inventory.


---

## On `dA9_registery.json`

Judging from the **P0 minimal registry** fragment currently pasted, my assessment is: **the direction is correct and it can serve as the starting point for the ZW/P0 "component semantic registry," but it cannot yet serve as the geometric specification or the acceptance specification for the production renderer.**

### What is clearly right at present

1. **Phoneme and geometry are separated**

   * `vowel` describes its target via `openness + pred_F1/F2`;
   * stops describe their components via `place + place_band + events`;
   * this conforms to the principle we established earlier: **a phoneme is a gesture/target/event specification, not a fixed A44 vector.**

2. **The 44-segment place band has a clear engineering landing point**

   ```json
   labial  [39,43]
   alveolar [31,36]
   velar [16,22]
   ```

   This gives the later gesture compiler an explicit, executable space instead of staying at the phonetic-label level.

3. **Events have already entered the registry**
   `closure | burst | aspiration | frication | nasal_onset`

   This matters because D-A9 has already proven that **10–30 ms-scale articulation events cannot be substituted by aggregate metrics such as MCD/LSD.**

4. **Vowels have explicit acoustic targets**
   For example:

   ```json
   "i": {
     "pred_F1": [230,350],
     "pred_F2": [1900,2600]
   }
   ```

   This can serve exactly as the target of the later **ZW-V1 Vowel Intervention Gate**, instead of judging PASS merely because "the geometry looks different."

---

## But There Is One Key Problem: The Registry Currently Mixes Three Different Levels

At present the following actually coexist:

| Level | Example | What it should be responsible for |
| --------- | ------------------------------------- | ------------------------- |
| Phonetic / component semantics | `place=alveolar` | defining the phoneme |
| Geometric implementation prior | `place_band=[31,36]`, `stop floor=0.3` | giving the compiler executable constraints |
| Acoustic acceptance target | `pred_F1/F2`, `burst_centroid` | verifying whether the renderer realizes the target |

**I recommend not mixing these three into one single "truth."**

In particular:

```json
"pred_F1": [650, 950]
```

should be renamed to something like:

```json
"acoustic_targets": {
  "F1_hz": [650, 950],
  "F2_hz": [1050, 1350]
}
```

and it must be made explicit:

> target ≠ a renderer guarantee; it is a gate/reference range.

Otherwise, once the renderer is swapped out, it is very easy to mistakenly treat the registry itself as the "acoustic ground truth."

---

## The 5 Things I Would Change Immediately

### 1. A vowel cannot have only `openness`

For example `/i/`:

```json
"openness": "front_close"
```

already implicitly carries two articulatory dimensions: **front + close**.

I recommend splitting it into:

```json
"gestures": {
  "height": "close",
  "backness": "front",
  "rounding": "unrounded"
}
```

and for `/u/`:

```json
"gestures": {
  "height": "close",
  "backness": "back",
  "rounding": "rounded"
}
```

Only this genuinely supports:

> phoneme → primitive composition → continuous articulatory trajectory

rather than:

> phoneme → lookup label → geometry lookup.

---

### 2. A stop must explicitly state the closure interval and the release interval

Currently:

```json
"min_dur": 0.045,
"events": ["closure","burst"]
```

is not enough.

At minimum it should be able to express:

```json
"timing": {
  "min_dur": 0.045,
  "closure_min": ...,
  "release": ...,
  "burst_window": ...
}
```

otherwise `/b/` and `/d/`, although differing in place, leave the compiler unable to define:

**when full closure occurs → when release occurs → where the burst happens → when voicing resumes.**

---

### 3. An aspirated stop should do more than merely add `"aspiration"`

For example `/p/`:

```json
["closure", "burst", "aspiration"]
```

the semantics still lack one very important constraint:

```text
voicing = off
VOT > 0
```

otherwise the renderer could produce an unintended realization that "has an aspiration event but simultaneously has a continuous periodic source."

I recommend that the event layer at least be able to express:

```json
"source_constraints": {
  "voicing": "off",
  "aspiration": "on"
}
```

---

### 4. `gain relative to EVENT_GAIN 3e-4` Should Be Kept as a Renderer Parameter, Not a Phoneme Intrinsic Property

This:

```text
gain relative to EVENT_GAIN 3e-4
```

I recommend not letting the phoneme registry directly determine the final acoustic gain.

A cleaner arrangement is:

```text
phoneme registry
        ↓
event type + strength class
        ↓
renderer/backend calibration
        ↓
actual gain
```

otherwise, when the renderer is swapped, the registry is forced to be redefined.

For example:

```json
"burst": {
  "strength": "normal"
}
```

fits the current architecture better than:

```json
"burst_gain": 3e-4
```

---

### 5. `pred_burst_centroid_hz` Should Be a Gate, Not a Hard Constraint

For example `/b/`:

```json
[400,1500]
```

`/d/`:

```json
[2500,4500]
```

This is very valuable, because it can directly verify:

> place → burst spectrum

But it should be marked as:

```json
"acoustic_gate": {
  "burst_centroid_hz": [400,1500]
}
```

rather than having the compiler forcibly generate this spectrum.

---

## The Most Critical Structure, Which I Suggest Should Ultimately Become

```text
phoneme primitive registry
        │
        ├── semantic primitives
        │      height / backness / rounding
        │      place / closure / nasal / voicing
        │
        ├── gesture constraints
        │      target
        │      range
        │      minimum duration
        │      transition
        │
        ├── event specification
        │      closure
        │      burst
        │      aspiration
        │      frication
        │      nasal_onset
        │
        └── acoustic validation targets
               F1/F2
               burst centroid
               VOT
               frication band
               nasal signature
                       ↓
                ZW compiler
                       ↓
              continuous G(t)
                       ↓
                A44 trajectory
                       ↓
             renderer arbitration
                       ↓
                  final audio
```

This is compatible with D-A10's current conclusion: **the ZW registry may freeze the "control contract," but it must not freeze the KL renderer.**

---

## One More Field That Should Be Added Right Now

I believe the field that P0 is most likely to omit, yet is most important for the follow-up experiments, is:

```json
"context_policy"
```

because `/a/` should not generate the same trajectory in every position.

At minimum there is a need for:

```json
"context_policy": {
  "left": "optional",
  "right": "optional",
  "coarticulation": "bounded"
}
```

and the actual compiler later should implement:

```text
G(t)
= G_phoneme
+ G_context
+ ΔG_bounded
```

rather than:

```text
G(t) = fixed_phoneme_geometry
```

This bears directly on the **ZW-16/17 unseen sequence / transition** we defined earlier.

---

### Current Status Assessment

| Item | Judgment |
| --------------------------------------- | ---------------------------------------------- |
| P0 registry direction | **GO** |
| Semantic primitives for the 5 vowels | **basically GO** |
| Overall framework for 6 stops / 3 nasals / 3 fricatives | **GO** |
| A specification that directly generates A44 | **NO-GO** |
| Use directly as a renderer parameter table | **NO-GO** |
| Use as the ZW compiler's semantic contract | **GO, but the schema must be completed** |
| Use as the target source for the ZW-V1 acoustic gate | **GO** |
| Expanding to more phonemes | **HOLD for now; first close the /a i u/ → /e o/ renderer loop** |

**Also, the JSON you pasted is truncated at `/d/`.** If this is part of a complete submission rather than a message truncation, I would first judge it **schema incomplete**; if it is merely truncated during pasting, please give me the remaining `stops/nasals/fricatives` portion together with the registry file, and I can review it field by field against the **ZW-00 registry gate**, and state which fields should be frozen and which should move to the compiler/renderer layer.