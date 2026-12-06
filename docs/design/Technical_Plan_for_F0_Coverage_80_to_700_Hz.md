Yes. **If the architectural goal of DSS is clearly F0 = 80–700 Hz, then "harmonic spacing is too large at 120 Hz" cannot serve as the final explanation, and it certainly cannot be accepted as a partial certification.**

The fundamental solution is not to keep tuning `KLRenderer`, nor to simply make the `a44` inversion more accurate. Rather, an implicit error in the architecture must be corrected:

> **The "discrete harmonic sampling" of the sound source must not be the sole carrier of phoneme identity / formant representation.**

In other words, the **continuous transfer function of the vocal tract** and the **harmonic realization after actual F0 excitation** must be completely decoupled architecturally.

---

# 1. First, define the problem clearly

At present it is effectively:

```text
Phoneme identity
      ↓
19-node geometry
      ↓
44-node geometry
      ↓
Waveguide / FD
      ↓
LF source @ F0
      ↓
harmonics: n·F0
      ↓
formant measurement
      ↓
identity
```

When:

```text
F0 = 700 Hz
```

harmonic spacing = 700 Hz.

When:

```text
F0 = 120 Hz
```

spacing = 120 Hz.

When:

```text
F0 = 80 Hz
```

spacing = 80 Hz.

So if identity depends on:

```text
"finding F1/F2 from the harmonic peaks of the actual waveform"
```

then the architecture will naturally exhibit:

```text
F0 ↑
 ↓
harmonic density ↓
 ↓
formant observability ↓
 ↓
identity measurement unstable
```

This conflicts with the 80–700 Hz architectural goal.

---

# 2. The fundamental solution: establish a "dual-domain representation"

I suggest DSS formally adopt:

```text
                 PHONEME OBJECT
                       │
             ┌─────────┴─────────┐
             ↓                   ↓
       ACOUSTIC IDENTITY     REALIZATION
             │                   │
       continuous TF         F0 + source
             │                   │
        FD / WG response       waveform
             │                   │
       formants / envelope    harmonics
             │                   │
             └─────────┬─────────┘
                       ↓
                 PERCEPTUAL MIX
```

That is:

### Domain A: Identity / Physics Domain

describes:

> **What this phoneme itself is.**

Here one uses:

```text
H(f)
```

a continuous frequency response, rather than:

```text
H(nF0)
```

so one can directly measure:

```text
F1
F2
F3
bandwidth
Q
spectral envelope
formant spacing
```

**Independent of F0.**

---

### Domain B: Realization Domain

describes:

> **What this phoneme actually sounds like at a given F0.**

Only here is it used:

```text
F0 = 80...700
```

as well as:

```text
LF source
harmonics
voicing
noise
prosody
```

At this point a large harmonic spacing does not matter, because it is merely the natural result of realization.

---

# 3. What this actually means: formants should not be re-"discovered" from the waveform

This is the single point the current architecture most needs to correct.

It may currently implicitly contain:

```text
waveform
 ↓
spectral analysis
 ↓
formant detector
 ↓
phoneme identity
```

which should become:

```text
geometry
 ↓
continuous transfer function
 ↓
FORMANT STATE
 ↓
phoneme identity
```

and then:

```text
FORMANT STATE
      +
F0/source
      ↓
realized waveform
```

Therefore:

### 120 Hz is no longer an input constraint for formant identification.

It is merely:

### a condition of waveform realization.

---

# 4. Then how is 80–700 Hz verified?

At this point the test system should be split into two gates.

## Gate A: F0-independent acoustic identity

For example:

```text
F0 = N/A
```

directly compute:

```text
H(f), 0–8 kHz
```

and check:

```text
F1 error
F2 error
F3 error
formant spacing
bandwidth
spectral envelope
```

This gate must:

**yield the same phoneme identity at 80, 120, 200, 400 and 700 Hz alike.**

Strictly speaking:

> **This gate should not require F0 at all.**

---

## Gate B: F0 realization sweep

Then test:

```text
F0 ∈ {80, 100, 120, 150, 200, 300, 400, 500, 600, 700}
```

and check:

```text
waveform
harmonic structure
spectral tilt
loudness
perceptual similarity
```

But here it is no longer required that:

```text
waveform FFT → must re-measure F1
```

otherwise the problem circles back around again.

---

# 5. What if formants must be estimated from the real waveform?

Only then is a second-layer solution needed:

## use F0-aware continuous spectral estimation

rather than:

```text
find harmonic peak
```

One may adopt:

```text
waveform
 ↓
F0 estimation
 ↓
harmonic amplitudes
 ↓
spectral envelope reconstruction
 ↓
continuous envelope
 ↓
formant estimation
```

That is, from:

```text
A(F0)
A(2F0)
A(3F0)
...
```

back out:

```text
continuous spectral envelope E(f)
```

and then find:

```text
F1/F2/F3
```

This way, even when:

```text
F0 = 700 Hz
```

one can exploit envelope information spanning multiple harmonics.

But this should be a **measurement / analysis tool**, and must not become the phoneme physics representation itself.

---

# 6. Another very important architectural change: the phoneme primitive should hold "executable acoustic state"

This is completely consistent with what you were advancing earlier:

> **phoneme → executable pronunciation object**

A phoneme object should not contain only:

```text
a44
```

but should contain at least:

```text
PhonemeObject
│
├── GeometryState
│     └── a44
│
├── AcousticState
│     ├── H(f)
│     ├── F1
│     ├── F2
│     ├── F3
│     ├── bandwidth
│     └── envelope
│
├── SourceState
│     ├── F0
│     ├── LF parameters
│     ├── airflow
│     └── voicing
│
├── RealizationState
│     ├── harmonic realization
│     ├── noise realization
│     └── prosodic modulation
│
└── IdentityState
      └── phoneme identity invariants
```

In this way, the identity of:

```text
/i/
```

does not change because of:

```text
F0 = 80
```

or because of:

```text
F0 = 700
```

Only the realization changes.

---

# 7. This also explains why simply fixing 84→118 is not enough

Suppose we now perfectly fix the inversion:

```text
84 Hz → 118 Hz
```

Good.

But:

```text
F0 = 700 Hz
```

still has:

```text harmonic spacing = 700 Hz
```

so waveform peak measurement still cannot directly observe the 118 Hz formant separation.

Therefore:

> **Geometry inversion is a necessary fix, but not the fundamental fix.**

The fundamental fix is:

```text
        phoneme identity
               ↓
       continuous acoustic state
               ↓
      ┌────────┴────────┐
      ↓                 ↓
 transfer function     source/F0
      ↓                 ↓
 identity              realization
```

---

# 8. This yields a very important DSS architectural principle

I suggest writing it directly into Architecture v4.x:

> **F0 SHALL NOT determine the representational resolution of phoneme identity.**

Going further:

> **Phoneme identity SHALL be represented in a continuous acoustic/transfer-function domain independent of instantaneous F0. F0-dependent harmonic realization SHALL be treated as a downstream rendering process.**

The original document additionally states this norm in Chinese, which renders as:

> **F0 must not determine the representational resolution of phoneme identity. Phoneme identity must be represented in a continuous acoustic/transfer-function domain decoupled from instantaneous F0; F0-dependent harmonic discretization belongs solely to downstream realization/rendering.**

This is the true architectural-level solution for 80–700 Hz.

---

# 9. So how should your current 120 Hz problem be handled?

Not:

```text
❌ tune KLRenderer
❌ tune LF
❌ tune wall loss
❌ tune lip reflection
❌ accept 120 Hz partial certification
```

but in three steps:

### P0 — immediately fix the architectural boundary

move:

```text
Formant/identity measurement
```

from:

```text
realized harmonic waveform
```

to:

```text
continuous transfer function / acoustic state
```

---

### P1 — fix the geometry residual

continue investigating:

```text
118 → 84 Hz
```

to confirm:

```text
KAN 19→44 inversion
```

how much can still be recovered.

This is still an algorithmic problem.

---

### P2 — establish the 80–700 Hz realization sweep

finally verify:

```text
80
120
200
300
400
500
600
700
```

that under all F0:

```text
same phoneme object
      ↓
different waveform realization
      ↓
identity invariant
```

---

## The final architecture should be this

```text
                    PHONEME
                       │
                       ▼
              ┌─────────────────┐
              │ Executable      │
              │ Phoneme Object  │
              └────────┬────────┘
                       │
             ┌─────────┴─────────┐
             ▼                   ▼
       Geometry / TF         Source / F0
             │                   │
             ▼                   ▼
       Continuous H(f)       LF / voicing
             │                   │
             │              F0=80…700
             │                   │
             ▼                   ▼
       Identity State        Realization
             │                   │
             └─────────┬─────────┘
                       ▼
                    AUDIO
```

**One-sentence summary:**

> **120 Hz is not a renderer bug to be "fixed", but rather the exposure of the fact that the current architecture couples "phoneme identity" and "F0 harmonic realization" far too tightly. The real cure is to place phoneme identity in an F0-independent continuous acoustic/transfer-function domain, with F0 = 80–700 Hz responsible only for downstream realization.**

And the **"immediately turn the current phoneme component into an executable pronunciation object, and first freeze the C++ Runtime Object Model"** that you proposed earlier in fact fits this principle exactly: `PhonemeObject` simultaneously owns **Identity/Geometry/AcousticState** and **Source/RealizationState**, with the two interfaces kept separate. That way, later on when entering **phoneme → syllable → word → sentence → singing**, however much F0 varies, it can never turn around and change the representational resolution of the bottom-layer phoneme identity.

