My assessment of **Route B, especially B-b (Phoneme → Tract Geometry → L3)**, is:

> **The strategic direction of Route B is sound, and it aligns more closely with the current DSS causal/physical architecture than further advancing phonemeless C2; however, at this point it can only be positioned as "architecture main path + experimental validation path", and B-b cannot yet be regarded as a validated technical approach. The most critical thing now is not to immediately train B-b, but to first complete the B-b-02 SP-Q capacity gate, and to recast the B-a/B-b comparison from "which path is better" into a clearly falsifiable experiment.**

The Decision Record has already spelled out this boundary quite clearly: B-b is **MAIN PATH (ADOPTED)**, B-a is the contrast path, but it requires **B-a to run first**; meanwhile, the C2 full-GPU lyrics objective has been terminated, and no more GPU is being spent for the time being.

---

# 1. First Confirm: Why Route B's Change of Direction Is Correct This Time

This is not "try a different model", but resolves an **architectural gap** already confirmed by code evidence.

The current chain is actually:

```text
Score
  ↓
6D control
  ↓
L1/L2/L3
  ↓
waveform
```

But there is no:

```text
phoneme
```

entering the generation chain.

The Decision Record's evidence on this point is complete:

- 6D itself does not include phoneme;
- `flow_dataset_v41` has no `phn`;
- `m6_flowmatch.py` uses `cond_dim = Z_DIM + CONTROL_DIM`;
- C2 only has a 30-step CPU smoke, never a real full-GPU acceptance.

Therefore:

> **Continuing to train the original C2 does not solve the problem of "what phonemes the lyrics specify".**

On this point I consider the Route B Decision correct and necessary.

---

# 2. Route B's Greatest Correctness: Putting "Pronunciation" Back into the Physical Layer

B-b's core structure:

```text
phoneme
   ↓
tract geometry
   ↓
L3 waveguide
   ↓
vowel transition
   ↓
L4 bounded residual
```

This is highly consistent with the current DSS Physics First principle.

Because the core difference between vowels is, after all:

```text
phoneme
   ↓
vocal-tract configuration
   ↓
formant structure
```

rather than:

```text
phoneme
   ↓
directly let residual GAN / Flow generate the entire acoustic change
```

The Decision Record also explicitly defines B-b's rationale as:

> formant movement lives in the physical layer where A16-A/B, FDTD and other existing verification stacks already exist.

This design is Route B's strongest point.

---

# 3. But I Think the Biggest Risk Now Is: B-b Escalates a Simple Problem into a New Inverse/Forward Mapping Problem

This needs special vigilance.

Route B is not as simple as:

```text
phoneme → geometry
```

What really needs to be implemented is:

```text
phoneme
+
pitch / note
+
timing
+
coarticulation
+
possibly singer state
        ↓
tract geometry trajectory
        ↓
L3
        ↓
formants / waveform
```

That is, the real target should be close to:

Gt=f(phonemet,6Dt,context,singer)G_t = f(\text{phoneme}_t,\;6D_t,\;\text{context},\;\text{singer})

not:

G=f(phoneme)G = f(\text{phoneme})

Otherwise a new problem arises:

> Should the same /a/ have exactly the same tract geometry at different pitches, with different adjacent phonemes, from different singers, and under different phonation states?

Obviously one cannot simply assume so.

Therefore the Decision Record listing:

> **"per-note anchor vs per-frame schedule"**

as an Open Item is extremely critical.

My judgment:

### **This Open Item is not an implementation detail, but the core modeling decision of B-b.**

---

# 4. B-b-02 SP-Q Is Currently the Most Important Experiment of the Entire Route B

I strongly agree with putting B-b-02 before large-scale GPU training.

Current definition:

```text
/a/ ↔ /i/ ↔ /u/
```

Testing both:

```text
B-a:
phoneme → L4 residual

B-b:
phoneme → geometry → L3
```

And constraining:

αmax=0.3\alpha_{\max}=0.3

as well as:

∥αΔy∥∥ydsp∥<0.3\frac{\|\alpha\Delta y\|}{\|y_{dsp}\|}<0.3

This is effectively testing:

> **Whether the existing physical + residual capacity is sufficient to express basic vowel transitions.**

The Checklist has set it as P0, and explicitly requires it to be completed before any corpus-scale GPU work.

This is correct.

---

# 5. But B-b-02's Current Acceptance Criterion Is Insufficient

This is my biggest revision suggestion for Route B.

Currently:

> "transition reachable within bound"

is too weak.

Because:

```text
reachable
```

is not equal to:

```text
correct
```

For example, the model may produce /a/→/i/ within the A12 range, but:

- F1 does not drop into a reasonable region;
- F2 does not rise;
- transition timing is wrong;
- overshoot;
- geometry does not match FDTD;
- L3 disagrees with independent FDTD.

All of these could happen.

Therefore B-b-02 should ideally be split into at least four layers:

### Gate Q1: Capacity

||αΔy||/||ydsp||<0.3||\alpha\Delta y||/||y_{dsp}|| < 0.3

### Gate Q2: Direction

For example:

```text
/a/ → /i/
F1 ↓
F2 ↑
```

```text
/i/ → /u/
F1 ↑/reasonable change
F2 ↓
```

No need to pre-specify an unreliable absolute Hz value, but there must be **correct direction and monotonicity/trajectory consistency**.

### Gate Q3: Physics

geometry → L3 → formants

Then validate with independent FDTD.

### Gate Q4: Stability

No:

- negative area
- reflection explosion
- oscillation
- energy growth
- A12 violation

This way B-b-02 becomes a true capacity gate.

---

# 6. Running "B-a First" Is Reasonable, but Don't Treat It as a Competitive Vote for Route B

This is the part of the current Decision Record most prone to misunderstanding.

Current definition:

> B-b = MAIN PATH  
> B-a = CONTRAST PATH, run first.

I agree with "run B-a first", but the purpose should be clearly:

> **cheap falsification / lower-bound experiment**

rather than:

> "compare which model sounds better".

Because B-a and B-b solve different problems.

### B-a

```text
phoneme
   ↓
L4 residual
   ↓
acoustic correction
```

Pros:

- minimal modification;
- reuses Flow-M6;
- fast;
- quickly validates whether phoneme conditioning is effective.

Cons:

- pronunciation variation is still expressed mainly by learned residual;
- risks pushing articulation back into residual;
- not fully aligned with Physics First's long-term goal.

### B-b

```text
phoneme
 ↓
geometry
 ↓
physics
```

Pros:

- articulation has a clear physical interpretation;
- formant movement has an existing verification chain;
- easier to align with FDTD / L3.

Cons:

- new module;
- high data requirements;
- geometry supervision is more complex;
- target singer adaptation is not yet solved.

Therefore:

> **B-a's value is answering "is there a cheap phoneme-conditioned residual baseline"; B-b's value is answering "whether DSS's physical pronunciation chain can truly hold".**

With this definition it becomes very clear.

---

# 7. OpenCPOP 3,240: Acceptable as B-b Core Bootstrap Data

The Decision Record's data audit here is fairly solid:

- 3,240 utterances;
- 34/36 finals;
- 59 tokens;
- no token ≤5 occurrences;
- missing `iong` / `ue`;
- OpenSinger has no phoneme timing.

Therefore:

> **Using OpenCPOP for "phonetic core" training is reasonable.**

Especially D4:

> temporarily not doing forced alignment for 38,643 OpenSinger for the sake of singer transfer

I also agree.

Otherwise it's easy to end up with:

```text
for Route B
 ↓
do OpenSinger MFA first
 ↓
align 38k data
 ↓
large GPU consumption
 ↓
result: articulation itself not yet validated
```

This would again deviate from the current critical path.

---

# 8. But "OpenCPOP Single Singer Is Sufficient" Holds Only for the Phonetic Core

There is one sentence in the Decision Record that needs careful interpretation:

> single-singer corpus is phonetically sufficient.

**It holds for "phoneme coverage".**

But it cannot be extended to:

> Single-singer data is sufficient to train the final singer-independent phoneme→geometry model.

Because B-b's geometry may also include:

- speaker anatomical differences;
- habitual articulation;
- pitch-dependent geometry;
- phonation state;
- coarticulation;
- singing-specific articulation.

So D5's:

> shared phoneme→geometry core + per-singer adapter

is a reasonable architectural assumption, but **has not been validated by data**.

This should be an explicit risk of B-b-04, not a default fact.

---

# 9. B-b-06 Is Route B's True External Critical Path

The Checklist is well written here:

> target-singer data acquisition is external hard prerequisite.

Because now:

```text
OpenCPOP
    ↓
can train phonetic core
```

But:

```text
target singer
    ↓
no data yet
```

Therefore the final product path is actually:

```text
B-b-01
  ↓
B-b-02
  ↓
B-b-03
  ↓
B-b-04
  ↓
        ┌──────────────┐
        │              │
        ▼              ▼
OpenCPOP core      target singer
                     B-b-06
                        ↓
                     B-b-05
                        ↓
                    final system
```

That is:

> **B-b-04 can proceed before target-singer data arrives; B-b-05 cannot pretend to complete early.**

The Decision Record already explicitly states B-b-05 "not claimable before B-b-06".

This is a correct project boundary.

---

# 10. Route B Can Actually Connect Well with the Earlier KAN Inversion Problem

This is, I think, a significant potential benefit of this revision.

We previously concluded:

> The main current error source points to KAN 19-node inversion.

Now that Route B has emerged, the two routes can actually be re-divided:

### Current KAN

```text
audio → geometry
```

Solves:

> **inverse geometry estimation**

### Route B

```text
phoneme → geometry
```

Solves:

> **forward articulation control**

The two together actually form:

```text
             ┌──── audio ────┐
             │               ▼
phoneme → geometry ← KAN inversion
   │             │
   │             ▼
   └──────────→ L3
                 │
                 ▼
              waveform
```

Therefore Route B **does not replace KAN**.

Instead, it may make the whole V4.2 responsibility division clearer:

- KAN: invert biological geometry from observations;
- B-b: generate geometry trajectory from phonetic intent;
- L3: turn geometry into physical acoustics;
- L4: only responsible for bounded micro-texture.

Causally, this is much clearer than the original:

```text
6D → Flow residual → waveform
```

---

# 11. But There Is an Interface Problem That Must Be Resolved Early: KAN's 19-Node Geometry and B-b's Geometry Output Must Be Unified

This is what I suggest the next Checklist version must add.

Currently there is:

```text
KAN → 19-node CSA
```

while B-b:

```text
phoneme → tract geometry
```

It must be specified what B-b's output actually is:

### Option A

```text
B-b → 19-node CSA
       ↓
existing GeometryAdapter
       ↓
44-segment
```

### Option B

```text
B-b → 44-segment geometry
```

### Option C

```text
B-b → continuous B-spline coefficients
       ↓
44-segment
```

Given the current project state, I lean toward:

> **B-b's output should align with the currently validated 19-node/B-spline geometry representation, then uniformly enter the existing L3 adapter.**

The reason is simple:

**Do not reinvent a geometry representation on the side within Route B.**

This would reopen the GeometryAdapter problem that has just been basically closed.

---

# 12. I Suggest Adding a "Geometry Contract" to Route B

This is the item most worth adding to the current Decision Record.

Define:

```text
Phoneme → Geometry Contract
```

Specifying at least:

### Input

```text
phoneme ID
phoneme onset/offset
F0 / note
6D control
context phonemes
singer adapter
```

### Output

```text
A19(t)
```

or explicitly:

```text
B-spline coefficients(t)
```

### Must Satisfy

```text
positivity
volume bounds
smoothness
no implausible jumps
L3 stability
FDTD consistency
```

Then:

```text
Route B
   ↓
Geometry Contract
   ↓
existing L3
```

This way Route B won't conflate:

> phoneme encoding, geometry representation, waveguide rendering, residual generation

— four things into one training task.

---

# 13. Current Route B Risk Ranking

I would re-rank the current risks as:

|Risk|Severity|Current Status|
|---|--:|---|
|**R-B1: whether B-b can express correct vowel transitions within A12**|🔴|B-b-02 unvalidated|
|**R-B2: phoneme→geometry output parameterization unclear**|🔴|per-note/per-frame undecided|
|**R-B3: OpenCPOP core → target singer transfer**|🔴|B-b-06 not yet acquired|
|**R-B4: geometry interface with existing 19→44 chain**|🟠|contract should be specified|
|**R-B5: coarticulation**|🟠|not yet defined|
|**R-B6: L4 residual vs B-b geometry responsibility conflict**|🟠|bounded residual gate needed|
|OpenSinger alignment|🟡|can be deferred|
|C2 full GPU|🟢|correctly paused|

This guides B-b implementation more directly than the current R11/R12/R13.

---

# 14. Final Route B Execution Path, as I Suggest

### Phase B0 — Completed

```text
C2 architecture autopsy
+
phoneme coverage audit
```

Conclusion:

**C2 original path closed.**

---

### Phase B1 — Do Immediately Now

```text
B-b-02 SP-Q
```

Two arms:

```text
B-a:
phoneme → L4

B-b:
phoneme → geometry → L3
```

Only do `/a/i/u/`.

**No corpus-scale training.**

---

### Phase B2 — After SP-Q PASS

First complete:

```text
B-b-03
```

Getting:

```text
Score IR
 ↓
phoneme timeline
 ↓
DSS1 / C++
```

through.

The main validation here is the **engineering causal chain**, don't add complex training prematurely.

---

### Phase B3

```text
B-b-04
OpenCPOP 3,240
phoneme → geometry
```

Using:

```text
independent FDTD
+
L3
```

dual adjudication.

---

### Phase B4

Target singer:

```text
B-b-06
```

Must first obtain:

```text
dry vocal
+
lyrics
+
forced alignment
+
6D
```

Then only after:

```text
B-b-05
per-singer adapter
```

---

# Final Conclusion

My overall assessment of this Route B revision:

> **Architecture direction: PASS.**  
> **Causal chain repair: PASS.**  
> **C2 paused: correct.**  
> **OpenCPOP as phonetic core: reasonable.**  
> **OpenSinger alignment deferred: reasonable.**  
> **B-a as cheap contrast first: reasonable.**  
> **B-b as long-term main path: has sufficient architectural justification, but is still a "to-be-validated main path", not a proven route.**

What truly needs revision is not Route B's big direction, but hardening it from:

> **"we decided to adopt phoneme → geometry"**

further into:

> **"B-b-02 → B-b-03 → B-b-04 is a falsifiable experimental chain; only after passing the four-layer gate of capacity, direction, physics, and stability does B-b upgrade from ADOPTED ARCHITECTURAL DIRECTION to VALIDATED IMPLEMENTATION."**

In particular, I suggest **not starting B-b-04's large-scale GPU training now**. First make B-b-02 into a very small, very hard experiment.

Because the biggest unknown in Route B is no longer "is there phoneme data" — that problem is basically solved: OpenCPOP 34/36 finals, 59 tokens, and no rare tokens.

**The real unknown is: under A12's limited residual capacity and the existing L3 physical chain, can `phoneme → geometry` actually produce a correct, stable, verifiable vowel trajectory.**

This one question is what B-b-02 should answer first.