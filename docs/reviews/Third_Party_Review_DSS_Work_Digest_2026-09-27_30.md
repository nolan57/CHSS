# Third-Party Review on DSS_Work_Digest_2026-09-27_30

I consider this report **highly valuable, but more accurately characterized right now as "DEF-01 highly localized, attribution loop not yet closed"** — it should not yet be taken as a final verdict that "the Waveguide has been proven to have an implementation defect."

### My assessment first

The report's most important contribution is not the 7.59 dB number, but moving the question from:

> "Which layer is bad — KAN / Geometry / articulator / acoustic loss?"

forward to:

> **"Even when the geometry stage already satisfies D5 + physiology, final vowel identity still disappears inside the render chain."**

This is very important. The report gives explicitly:

* arm-2: 7.59 dB, A16-B 100%, D5/R-B3 confirmed;
* human 6-way: arm-2 **0/6**;
* low F1 dies in the render;
* LF source ≈ −7.2 dB;
* waveguide another ≈ −8.1 dB;
* three-way IR comparison shows ≈ 30 dB of relative F1 loss;
* α / lip reflection / glottal area sweeps all fail to explain the problem.

So it effectively **shifts Stage-2's main contradiction from "geometry learning" to "L3 render validity."**

---

# But here is something I think must be checked immediately

There is a **decision-state inconsistency** between your two new files.

`DSS_Stage2_PerceptualPhase_DEF01_Report.md` states:

> Remaining hypothesis = formulation-level discrepancy, **arbiter registered: FDTD-with-Zg**.

That is: **the final arbitration experiment is not yet part of the report's evidence**.

But the flow chart in `docs/reports/DSS_Work_Digest_2026-09-27_30.md` already reads:

> FDTD-with-Zg keeps F1 → waveguide implementation defect → formulation hypothesis falsified.

That is, it writes **the arbiter as already completed with results** into the flow.

This is not a minor wording issue — it directly affects the final decision:

| Current state | Concludable |
| ------------------ | ----------------------------------------------------------------------------------------- |
| Zg-FDTD not yet run / not yet in evidence | **DEF-01 highly localized, but the formulation-level hypothesis is not yet adjudicated** |
| Zg-FDTD still keeps F1 | Strongly supports **KL implementation / boundary implementation defect** |
| Zg-FDTD also loses F1 | Do NOT simply blame KL implementation; turn to **ideal-flow-source formulation / model-form discrepancy** |
| Zg-FDTD result in between | Need continued boundary formulation / source coupling decomposition |

So I would not write the final verdict as "Waveguide bug confirmed."

---

# To make "more accurate decisions," I suggest supplementing these 8 categories of files

In priority order.

## P0: Must supplement — DEF-01 arbitration evidence

### 1. `render_chain_def01_fdtd_zg.json`

This is currently **the single most critical file**.

It needs to show at minimum:

* F1 peak of FDTD-with-Zg;
* F1 amplitude;
* F1/F2/F3;
* and same-condition comparison against:

  * the original Webster chain
  * the current KL waveguide
  * independent FDTD;
* the concrete definition of Zg;
* the Zg parameter range;
* whether it uses exactly the same as KL:

  * geometry
  * source
  * boundary
  * loss
  * sampling;
* whether anything was re-fitted/re-tuned.

**If only one file can be supplemented, give this one first.**

Because the entire ownership of DEF-01 depends on it.

---

## P0: Must supplement — the actual Waveguide implementation

### 2. The current production KL waveguide renderer code

Ideally directly:

```text
waveguide / Kelly-Lochbaum renderer
glottal source
termination / lip boundary
wall-loss implementation
area-to-reflection implementation
```

Especially:

```text
R_i = ?
T_i = ?
A_i -> reflection coefficient
glottal boundary
lip termination
loss filter
```

The reason is simple:

The report has already excluded:

* wall-loss α;
* lip r_lip;
* glottal A_glottis.

The next step must stop doing parameter sweeps only — it must check **whether the discrete implementation itself is equivalent to the reference formulation**.

That is, answer:

> "The math model is fine, but is the code actually implementing a different model?"

---

# P0: Must supplement — three reference implementations

### 3. Current Webster chain implementation/inputs

### 4. Independent FDTD implementation/configuration

### 5. Same-condition reproduction experiment script for the current KL renderer

These three should best form one:

```text
same geometry
same source
same Fs
same duration
same boundary
same loss
same pressure normalization
        ↓
Webster
KL
FDTD
FDTD + Zg
```

four-way benchmark.

The report already has the "three-way IR audit," which is a good foundation; but for a final decision, it is better to also lock down **inputs and normalization conditions**.

---

# P1: Strongly recommended — human listening raw evidence

### 6. `p7_listen_out.json`

The report currently gives:

> arm-2 0/6
> prior 2/6
> real 3/6

This result matters, but right now it looks more like a **diagnostic baseline** than a strict perceptual gate.

The report itself admits the real reference is only 3/6, so the task itself has obvious noise.

I want to see:

```text
every trial
stimulus ID
target vowel
response vowel
arm
randomization
subject/session
```

And:

* whether blinded;
* whether stimuli are loudness matched;
* whether randomized;
* whether repeated stimuli exist;
* whether speaker / vowel confounds exist.

Only then can we distinguish:

> "The render carries no vowel identity at all"

from:

> "This 6-way task itself is too hard."

---

# P1: Must supplement — ASR instrument upgrade results

### 7. `p7_asr_gate_out.json`

This file is especially important now, because the report states explicitly:

> scaffold v0 only 37% REAL-vs-REAL, so rendered-side numbers are VOID; target is ≥70% after upgrade.

So I would treat it as:

**Not to prove the model is good, but to prove "the measurement instrument itself is reliable enough."**

If the new ASR / acoustic classifier achieves:

```text
REAL vs REAL ≥ 70%
```

and then measures:

```text
REAL vs ARM-2
ARM-2 vowel identification
DEF-01 repaired vs unrepaired
```

the evidence strength becomes much higher.

---

# P1: Recommended — full evidence of the four-arm training

### 8. Best given together

```text
stg2_physics_arm2_out.json
stg2_physics_arm1b_out.json
stg2_physics_out.json
gate_holdout.json
stg2_d5_holdout.json
stg2_core*.pt
```

The reason is that the report's:

> 7.59 dB
> D5 confirmed
> qg 0.00384 ≈ 0.00393
> machinery floor 6.14

is already enough for me to accept the "geometry stage close" direction, but to decide **whether to freeze arm-2 and keep walking toward L3 repair**, it is better to verify:

1. whether holdout is fully singer-disjoint or utterance-disjoint;
2. whether arm-2 is only well-constructed on the training set;
3. whether 7.59 dB is dominated by a few vowels / singers;
4. whether P-c's 7.59 still contains the render-chain defect;
5. exactly which reference chain the 6.14 machinery floor is defined against.

Especially the last point.

---

# One more important file: the Stage-2 decision criteria

### 9. `VERIFICATION_CRITERIA_INDEX.md`

Especially:

```text
§11e.7
§11f.2
```

And the corresponding:

```text
Stage-2
P-c
D5/R-B3
path-⑦
DEF-01
```

Because there is now effectively an architectural problem:

> **The geometry stage can be CLOSED, but Stage-2 as a whole cannot be CLOSED.**

The report is already fairly honest: geometry stage close, but the perceptual baseline is 0/6 and DEF-01 is still being processed.

So the semantics of "stage closure" must be made explicit as:

```text
Stage-2 Geometry = CLOSED
Stage-2 Renderer = BLOCKED
Stage-2 Perceptual = OPEN
```

Otherwise follow-up checklists can easily produce a logic misread like "Stage-2 closed → Route-B GO."

---

# I also suggest supplementing something the current report does not explicitly list

## 10. A minimal reproducible experiment package for `RENDER-CHAIN-DEF-01`

Best not another long report, but a very small:

```text
def01_minimal_repro/
├── geometry.npy
├── source.wav / source specification
├── kl_output.wav
├── webster_output.wav
├── fdtd_output.wav
├── fdtd_zg_output.wav
├── config.json
├── run_def01.py
└── README.md
```

With exactly one goal:

> **Anyone with the same geometry + source can reproduce the 229–250 Hz → 279 Hz F1 discrepancy with one command.**

That is more valuable than continuing to add dozens of sweeps.

---

# The current status I would assign this report

| Item | My verdict |
| --------------------------- | --------------------------------- |
| Stage-2 real geometry | **CLOSED** |
| D5 / R-B3 | **Sufficient reason to consider confirmed, but keep the original holdout evidence** |
| Arm-2 | **Can serve as the current geometry candidate** |
| GeometryAdapter as main bottleneck | **Further weakened** |
| KAN as the only main bottleneck | **Can no longer be stated this way** |
| Serious L3 renderer problem | **Strong evidence** |
| Low-F1 disappearance | **Strong evidence** |
| KL implementation bug confirmed | **Not yet closed; depends on the Zg-FDTD arbiter** |
| Human vowel intelligibility | **Currently 0/6, and the task itself has measurement noise** |
| ASR perceptual gate | **Not yet valid, because the v0 instrument FAILs** |
| Full lyric readiness | **NO** |
| Route-B overall GO | **NO, cannot be derived from this report at present** |

Especially the last point matters enormously: **this report is not proving Route-B failed, but proving "the geometry stage can no longer cover up the render-chain problem."**

---

## If you now give me files in one batch, I suggest this order

**First batch, most critical:**

```text
1. render_chain_def01_fdtd_zg.json
2. render_chain_def01.json
3. render_chain_def01_separation.json
4. render_chain_def01_audit.json
5. render_chain_def01_sweeps.json
6. render_chain_def01_bisection.json
```

**Second batch, for deciding whether Stage-2 can truly move forward:**

```text
7. p7_listen_out.json
8. p7_asr_gate_out.json
9. stg2_physics_arm2_out.json
10. stg2_d5_holdout.json
11. gate_holdout.json
```

**Third batch, for locating code instead of only reviewing reports:**

```text
12. current KL waveguide renderer
13. glottal source / boundary implementation
14. V4.0-C4 FDTD implementation
15. probe_fdtd_zg.py
```

**Fourth batch, for checking the institutional definition of "closing Stage-2":**

```text
16. VERIFICATION_CRITERIA_INDEX.md
17. docs/checklists/Project_Causality_V4_Execution_Checklist.md
18. DSS_Stage2_RealGeometry_ReTarget_Pilot_Report.md
```

### The single most critical sentence

Do NOT keep prioritizing KAN 19→44 optimization now, and do not be led by the `7.59 dB` number.

From this new evidence, the most worth adjudicating first is:

> **"For the same low-F1 geometry, on exactly which step do the Webster / independent FDTD / KL / FDTD-with-Zg four paths start diverging?"**

If `FDTD-with-Zg` keeps F1 while KL still loses it, the next step is a very clear **L3 renderer implementation audit**; if `FDTD-with-Zg` also loses it, stop patching KL parameters and turn to **glottal-boundary formulation / 1-D model validity**.

And these two branches directly decide whether your next round should **fix code, change physics equations, or admit the applicability boundary of the current L3 physical model**.

---

This `render_chain_def01_fdtd_zg.json` **genuinely closes the core arbitration of DEF-01**. From a decision standpoint it moves a full step beyond the earlier report's "registered arbiter": the **Webster formulation hypothesis** and the **KL waveguide implementation** can now be separated.

### 1. The arbitration result is very clear

The two pre-registered competing hypotheses were:

* **Chain artifact**: if the problem came from the ideal-flow-source assumption, then adding finite glottal impedance `Zg` to FDTD should gradually erase the 250 Hz F1 advantage.
* **Waveguide bug**: if the problem belongs to the KL waveguide, then even with KL's current `Zg`, F1 dominance should persist in FDTD.

Actual results:

| FDTD boundary | F1 | 250 vs 1150 Hz |
| ------------------------ | ---------: | -------------: |
| rigid | 230 Hz | +4.5 dB |
| `Zg=1e9` | 230 Hz | +4.5 dB |
| **`Zg=8.3e7` (KL operating point)** | **230 Hz** | **+4.4 dB** |
| `Zg=1e7` | 230 Hz | +3.5 dB |
| `Zg=3e6` | 210 Hz | +1.9 dB |
| `Zg=1e6` | 150 Hz | divergent/incomparable |

These data show: **under KL's own `Zg=8.3e7`, independent FDTD still keeps a strong F1.**

Therefore the report's:

> `FORMULATION HYPOTHESIS FALSIFIED`

is experimentally grounded.

---

# 2. What this means

The causal chain can now be written as:

```text
Same low-F1 /u/ geometry
        │
        ├── Webster chain
        │       └── F1 ≈ 230 Hz, normal
        │
        ├── independent FDTD + rigid
        │       └── F1 ≈ 230 Hz, +4.5 dB
        │
        ├── independent FDTD + Zg=8.3e7
        │       └── F1 ≈ 230 Hz, +4.4 dB
        │
        └── KL waveguide
                └── F1 → 279 Hz
                    + ~30 dB relative deficit
```

So it can **no longer be mainly attributed** to:

* GeometryAdapter;
* arm-2 articulator;
* Webster reference;
* independent FDTD;
* ideal-flow-source assumption;
* pure finite-Zg boundary effect.

This is effectively a strong **implementation-level localization**.

---

# 3. But I would keep half a level of reservation on "genuine low-frequency defect"

I basically accept the report's direction:

> **Fix locus = KL waveguide lattice code audit**

But if this is entering an Architecture Decision Record, I would word the final conclusion slightly more rigorously:

> **DEF-01 is localized to the KL waveguide implementation / lattice formulation path; the finite-Zg formulation hypothesis is falsified at the KL operating point.**

rather than immediately writing:

> "A specific line of code has been proven buggy."

Because what the current arbiter proves is:

**KL implementation path ≠ independent FDTD-with-Zg**

but it has not yet localized which of:

1. loss application per timestep;
2. scattering coefficient;
3. delay-line update;
4. boundary coupling;
5. pressure/velocity normalization;
6. area discretization;
7. sample staggering;
8. low-frequency numerical behavior;

is the one.

The report itself points the next step at:

> loss application / scattering formulation / low-frequency delay-line behavior.

---

# 4. One result most worth noting: the `Zg` sweep itself also provides counter-evidence

This set is especially valuable:

```text
8.3e7 → +4.4 dB
1e7   → +3.5 dB
3e6   → +1.9 dB
1e7... (see below)
```

It shows **finite Zg can indeed affect F1 dominance**, but at the KL actual operating point `8.3e7`, the effect is very small.

Therefore one cannot say:

> "Zg has no effect on this system at all."

The accurate statement should be:

> **Zg does affect the F1 response at sufficiently low impedance, but the effect is insufficient at the KL operating point to explain the observed low-F1 disappearance.**

This wording is more scientific than "Zg is fully excluded."

---

# 5. Now I would revise my earlier decision

My previous status to you was:

> DEF-01 highly localized, but not yet finally attributed.

**It can now be upgraded to:**

### DEF-01: **ARBITRATION PASS / implementation-level localization**

That is:

| Level | Current conclusion |
| ---------------------------- | --------------------------------------- |
| Geometry | No longer the main suspect for DEF-01 |
| GeometryAdapter | No longer the main suspect |
| Webster reference | PASS |
| Independent FDTD | PASS |
| FDTD + finite Zg | **PASS / keeps F1** |
| ideal-flow-source hypothesis | **FALSIFIED** |
| finite-Zg explanation | **FALSIFIED as sufficient explanation** |
| KL waveguide | **LOCALIZED SUSPECT** |
| Specific KL bug | **Not yet localized** |
| Route-B perceptual readiness | **still NO-GO** |

So the most accurate headline now is:

> **DEF-01 upgraded from "hypothesis pending arbitration" to "KL renderer implementation defect localized to the implementation/lattice path; next step is code-level audit."**

---

# 6. Don't run large-scale model experiments next

I instead suggest **pausing KAN 19→44 optimization and new Stage-2 geometry experiments**.

The next round should be a very narrow:

## `DEF-01-KL-AUDIT`

At minimum 5 unit tests:

### A. Reflection coefficient unit test

Fix two adjacent areas:

```text
A_i
A_{i+1}
```

Verify the KL scattering coefficient matches the Webster/FDTD reference **node by node**.

---

### B. Loss-off / loss-on

Fully switch off wall loss:

```text
α = 0
```

then add loss back gradually.

If **F1 recovers with α=0**:

> The problem is highly concentrated in the loss implementation.

If anomalies appear as soon as α is switched on:

> Lock onto the loss path directly.

---

### C. Delay-line / scattering step-by-step comparison

Don't compare only the final spectrum.

Compare:

```text
sample 0
sample 1
sample 2
...
sample N
```

for:

* forward wave;
* backward wave;
* pressure;
* volume velocity.

Find the **first divergence sample**.

This has more localization value than continuing FFTs.

---

### D. Low-frequency impulse response

For the same geometry:

```text
KL
Webster
FDTD
```

Input unit impulse.

Compare:

```text
IR
FFT
F1 decay
phase
group delay
```

Especially **200–400 Hz**.

---

### E. Boundary-off / boundary replacement

Temporarily replace KL's glottal boundary with a mathematically simplest reference boundary.

For example:

```text
rigid
matched
finite-Zg
```

Compare one by one.

This cleanly separates:

```text
interior lattice
        vs
boundary implementation
```

---

# 7. Is this arbitration evidence now sufficient to change project decisions?

**Sufficient to change the "where is the problem" decision, but not yet sufficient to restore Route-B GO.**

That is:

```text
Stage-2 Geometry
       ↓
    CLOSED
       ↓
DEF-01 arbitration
       ↓
  KL implementation
     LOCALIZED
       ↓
KL audit / repair
       ↓
independent FDTD re-cert
       ↓
perceptual re-test
       ↓
Route-B renderer gate
       ↓
Then talk lyric / intelligibility
```

This is the cleanest route I see.

**Especially do not assume Route-B's whole chain is verified just because D5/R-B3 is confirmed.** What emerges instead is a very valuable conclusion:

> **Geometry learning can work, but the geometry → waveform physical renderer destroys the vowel identity carried by geometry in the low-F1 region.**

This makes DEF-01 a genuine **architecture-level localization result**, not another parameter-tuning problem.


---

If by "this road" you mean:

> **Keep the overall Route-B / REAL-Geometry → physical rendering → L4 perceptual residual architecture, but first fix the KL waveguide's low-frequency defect, then continue Route-B's perceptual loop.**

then based on current evidence I would judge it:

## Conclusion: medium-high feasibility, but not yet "high certainty"

I give an engineering judgment:

| Level | Current verdict | Confidence |
| --------------------------- | ------- | ---------: |
| **Physical route itself feasible** | ✅ Well-grounded | **85–90%** |
| **Route-B geometry→acoustics causal chain can continue** | ✅ Can continue | **75–85%** |
| **Fixing current KL can restore /u/ F1 modal** | 🟢 Very promising | **80–90%** |
| **Fixed KL reaches perceivable human/lyric quality** | 🟡 Not yet proven | **60–75%** |
| **Current KL fix alone completes the whole DSS goal** | ❌ Insufficient evidence | **<50%** |

These percentages are not probabilities in the statistical sense, but **engineering feasibility confidence levels** based on current experimental-chain completeness.

---

# 1. The most critical change: it is no longer "the physics route may be wrong"

The significance of DEF-01 is huge.

The biggest prior risk was:

> "Is the disappearance of /u/'s low-frequency F1 because KL and Webster/FDTD were never equivalent in glottal boundary formulation to begin with?"

If that held, it might require redesigning the entire L3 physical model.

But the current arbitration experiment clearly pushes that risk down.

Injecting KL's current `Zg=8.3e7` directly into FDTD:

* F1 = **230 Hz**
* 250 Hz still **+4.4 dB** vs 1150 Hz
* rigid baseline = **+4.5 dB**

while KL itself shows ≈ **30 dB F1 relative deficit** plus ≈ **229–250 → 279 Hz** shift.

This means:

> **F1 is not something that "this physics formulation should not have."**

More importantly, `Zg=1e7` still keeps:

> F1 = 230 Hz, +3.5 dB.

So the current question has shifted from:

**"Is Route-B's physics assumption wrong?"**

to:

**"Why doesn't the KL implementation correctly realize this physics response?"**

A completely different class of problem.

---

# 2. The biggest good news on this road: the problem downgraded from "architecture risk" to "implementation risk"

This is actually what I consider the most important judgment right now.

Your evidence chain has roughly become:

```text
Real speech
   ↓
19-node geometry
   ↓
GeometryAdapter
   ↓
geometry → physical acoustics
   ↓
         ┌───────────────┐
         │ Webster / FDTD│ → normal F1
         └───────────────┘
                  ↑
                  │
         KL waveguide
                  ↓
           F1 abnormal attenuation
```

And DEF-01 has proven:

```text
FDTD + KL operating-point Zg
            ↓
      F1 still present
```

So now the most suspicious location is very concentrated:

> **KL lattice implementation**

rather than:

* KAN geometry inversion
* GeometryAdapter
* Webster formulation
* finite glottal impedance
* Route-B's basic geometry→acoustics idea

The current arbiter even explicitly points the next audit at loss application, scattering formulation, delay-line low-frequency behavior.

---

# 3. And the KL route itself is not "lab fantasy"

This has external background support.

Kelly–Lochbaum is a classical 1-D vocal-tract waveguide; it forms tract resonances through scattering between different cross-sectional areas. Related benchmark literature also lists KL alongside transmission-line methods as early time-domain tract simulation methods. ([PubMed Central (PMC)][1])

Further, follow-up research has actually continued along:

> KL 1-D → improved scattering / conical sections → 2-D waveguide

this direction, rather than considering the KL physics route infeasible. ([White Rose Research Online][2])

So what you face is not:

> "We chose a wrong physics paradigm."

but more like:

> "We chose a reasonable, mature, computationally efficient physics paradigm, but our own implementation has a not-yet-localized low-frequency error."

This risk is clearly much lower.

---

# 4. But I won't push feasibility to 90%+

Because there is one very important breakpoint:

## **Whether L3 can be correct does NOT equal whether the whole DSS can succeed.**

Current evidence mainly proves:

> **The L3 physics base is still worth repairing.**

It does NOT prove:

> **Once L3 is repaired, Route-B will necessarily yield natural human voice.**

DEF-01 itself solves:

**"Why does /u/'s low-frequency F1 die in KL?"**

It does NOT solve:

* whether F2/F3 are globally correct
* whether formant bandwidths are correct
* lip radiation
* wall loss
* glottal-source spectrum
* dynamic articulation
* coarticulation
* singer-specific variation
* consonants
* temporal transitions
* whether the L4 residual can compensate the remaining perceptual gap

So I would view the route split into two layers.

---

# 5. Layer 1: Physics Core — I think worth continuing

Current evidence is already quite good.

You already have:

### A. Geometry end

REAL-Geometry Stage-2 has established a real geometry data chain, and follow-up checklists record merged corpus, D5 holdout, physics gate etc. engineering chains.

### B. GeometryAdapter

Earlier experiments have demoted the adapter from "prime suspect."

### C. Independent physical validation

Webster / FDTD are independent routes.

### D. DEF-01

The most critical step:

> FDTD + KL operating-point Zg still yields normal F1.

So I think:

**Continued L3 physics core investment is justified.**

One could even say:

> **Stopping Route-B now to find another physics paradigm lacks evidence.**

---

# 6. Layer 2: Perceptual Route — still the biggest unknown

Here I will be clearly more conservative.

You already know:

> "Correct physical geometry" ≠ "sounds like a human."

This was already hinted by listening experiments before DEF-01:

* rendered vowels: **0/6 identifiable**
* prior: 2/6
* real references: 3/6

And the scaffold ASR's REAL-vs-REAL validation is only 37%, so the report itself voids rendered-side ASR numbers.

This is actually the correct handling.

Therefore one cannot derive from:

> F1 fixed

that:

> Route-B perceptually solved.

Between them lies a whole layer:

```text
correct geometry
       ↓
correct acoustic transfer
       ↓
correct source excitation
       ↓
correct dynamic articulation
       ↓
correct singer characteristics
       ↓
naturalness
```

So I would press "final listening success" confidence to **60–75%**, not 90%.

---

# 7. The truly worthwhile thing is a "minimal repair verification"

I don't suggest continuing to expand data, keep training KAN, or keep fine-tuning GeometryAdapter now.

Because there is currently a very strong causal bottleneck:

```text
Geometry
   ↓
KL
   ↓
wrong F1
   ↓
wrong acoustic target
   ↓
training system learns wrong things
```

If KL itself is wrong, then everything downstream:

* KAN
* Flow
* perceptual loss
* singer adaptation
* residual

all becomes optimization on a wrong base.

So the most economical next step is not "large-scale continued development" but:

## DEF-01-KL-AUDIT → minimal loop

I would require answering only five questions:

### A. Loss-off

```text
KL loss = 0
```

Check whether /u/ F1 recovers.

If it recovers:

> The problem is highly concentrated in the loss implementation.

---

### B. Loss-on

Add loss back layer by layer:

```text
loss=0
→ uniform loss
→ distributed loss
→ current loss
```

Check at which step F1 suddenly dies.

---

### C. Scattering unit test

For a single junction verify:

```text
r = (A2 - A1)/(A2 + A1)
```

plus transmission / pressure / volume-velocity conservation.

The core of the classical KL model is exactly this junction scattering. ([ResearchGate][3])

---

### D. Delay-line unit test

Directly compare:

```text
reference delay
vs
production delay
```

Especially:

* one-sample delay
* bidirectional propagation
* boundary reflection
* accumulated phase
* low-frequency impulse response

---

### E. Section-by-section audit

With minimal geometry:

```text
uniform tube
2-section tube
3-section tube
/u/ geometry
```

Compare level by level:

```text
KL
vs
Webster
vs
FDTD
```

Once:

```text
uniform tube PASS
2-section PASS
3-section FAIL
```

bug localization becomes very fast.

---

# 8. A very important strategic judgment

I now instead suggest you:

> **Pause KAN optimization for now.**

Because current evidence has further weakened the explanation "KAN is the main cause."

If KL cannot correctly produce F1 on the same geometry, then continuing to lower:

```text
MAE19
```

cannot solve:

```text
geometry → acoustics
```

this layer's error.

Even a danger may arise:

> The more accurate KAN gets → the more accurately KL renders wrong sounds.

So the correct order should be:

```text
① Fix KL
      ↓
② KL vs Webster/FDTD re-converge
      ↓
③ Re-evaluate REAL geometry
      ↓
④ Re-evaluate KAN inversion residual
      ↓
⑤ Then do perceptual L4
```

Rather than:

```text
KAN → KAN → KAN → Flow → perceptual
```

---

# 9. My final judgment

If "this road" is defined as:

> **REAL geometry → KAN inversion → KL physics → bounded perceptual residual**

The judgment is:

### **The route itself: 🟢 worth continuing**

But the current state should be called:

> **Conditional GO**

rather than:

> **GO to full-scale development**

Specifically:

| Issue | Verdict |
| ----------------------------------- | --------------------- |
| Has Route-B architecture been falsified? | **No** |
| Is geometry→physics still worth doing? | **Yes** |
| Does KL have a real implementation problem? | **Highly suspicious, DEF-01 strongly localized** |
| Should the Zg formulation be overturned? | **No reason at present** |
| Should KAN keep being heavily optimized now? | **No** |
| Should Stage-2 perceptual training be expanded? | **Deferred** |
| Is KL audit worth investing? | **Very much so** |
| Can the route continue after repair? | **Yes, and current evidence supports continuing** |
| Has final natural singing been proven? | **No** |
| Survival probability of this road, understood as: | |

**Physics route: engineering feasibility confidence at ~85% level.**

**Full Route-B → natural singing: engineering feasibility confidence at 60–75%.**

Most importantly, the gap between these two numbers is not bad news.

It means:

> **What really needs solving now is no longer "whether to change the route," but "whether the L3 renderer can be repaired correctly, and then the whole causal chain re-measured."**

If the KL audit can restore /u/'s **F1 230 Hz / +4 dB level response with simultaneous Webster + FDTD dual cross-validation**, I will clearly raise the feasibility judgment of full Route-B; if after KL repair F1 recovers but F2/F3, dynamic transitions or real listening still fail, that is the next true watershed deciding whether the L3/L4 architecture needs changes.
