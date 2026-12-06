# Executable Phoneme Primitive Construction (P0/P1-0)

**Date:** 2026-10-03 · **Status:** **P1-0 GATE PASS (24/24)**  
**Evidence:** `DSS_project/verify_p1_0_primitive_out.json`  
**Module:** `DSS_project/phoneme_primitive.py`  
**Relation:** predecessor gate to P1 Phase-1 (not an ancillary experiment)

---

## 1. Principle (frozen)

> **First define executable primitives from phonological knowledge, then calibrate them with a small set of high-quality reference audio; only introduce large-scale aligned corpora at coarticulation / speaker variation / perceptual naturalness (Level 3).**

Audio is **Reference realization / calibration evidence**, never the object itself and never a substitute for articulatory definition.

Large aligned corpora are **not** a prerequisite for constructing phoneme pronunciation parameters for executable objects.

---

## 2. Data layers

| Layer | Content | Large corpus? | Status |
|:--|:--|:--|:--|
| **L1** | phonological definition (IPA, place, manner, voicing, aspiration) | **No** | **DONE** (24 primitives) |
| **L2** | minimal acoustic anchors (duration / burst / formant bounds; male/female refs optional) | **No** (small set) | vowels use geo-lib anchors |
| **L3** | contextual variation (coarticulation, assimilation, prosody, speaker) | **Yes** | **DEFERRED** |

---

## 3. Object model (C++-expressible)

```text
PhonemePrimitive
  ├─ id / ipa / phoneme_class / language
  ├─ ArticulatoryState   place · manner · voicing · larynx · lips · tongue · velum · release · a44
  ├─ AcousticConstraint  F1/F2/F3 anchors · burst · aspiration · identity_class
  ├─ DurationModel       min / typ / max ms
  ├─ TransitionModel     skeleton only (coarticulation = L3)
  ├─ ContextRules        may_change / must_not_change
  └─ ReferenceRealization  provenance (calibration, not GT)
```

Identity invariants exclude F0 (consistent with dual-domain `AcousticState`).

---

## 4. Pipeline order (hard)

```text
P0/P1 Primitive Construction
        │  phonology → articulatory definition → acoustic anchors
        │  → executable parameter object → context-independent realization
        ▼
P1-0  Executable Phoneme Realization Gate     ← this document
        ├─ P1-0.1 Identity
        ├─ P1-0.2 Articulatory validity
        ├─ P1-0.3 Acoustic anchor validity
        ├─ P1-0.4 Executable realization     (must actually execute)
        └─ P1-0.5 Renderer reproducibility
        ▼
P1-1  Constrained Pareto retarget
P1-2  Acoustic validation (F1 / F3 / CSA / smoothness)
P1-3  Physical / tube validation (positivity / passivity)
P1-4  Collateral budget (GREEN or approved exception)
P1-5  Regression (PCA-R · KLRenderer · 5-vowel)
P1-6  Phase-2 decision  —  NOT automatic 19→44
```

**Why P1-0 first:** without executable primitives, P1 optimizes an abstract label. Failures then cannot be attributed to primitive vs retarget vs physics vs renderer vs regression.

---

## 5. P1-0 result

| | |
|:--|--:|
| Primitives (L1 inventory) | **24** |
| P1-0 suite | **24/24 PASS** |
| Vowels executable through KLRenderer | **5/5** |
| Corpus used for primitives | **None** |

Inventory: vowels /a i u ɛ ɔ/ + initials /p pʰ t tʰ k kʰ kʷ kʷʰ ts tsʰ s f h m n ŋ l j w/ (PolyU-style phonological categories; IPA/place/manner only).

Vowels execute: Primitive → a44 → AcousticState → Trajectory → KLRenderer → continuous AudioBuffer (reproducible sha16).

Consonants are L1-structural here; L2 reference tokens (e.g. PolyU male/female) may later bound duration/burst/aspiration — still not training data.

---

## 6. Hard rule — 19→44 authorization

```text
5-vowel GREEN  ≠  19→44 authorized
```

19→44 authorization requires **separately**:

1. Primitive coverage  
2. Acoustic coverage  
3. Physical validity  
4. Regression stability  
5. Perceptual evidence  
6. Collateral budget  

Do not leap from “5 vowels work / PCA-R works” to full inversion.

---

## 7. Boundary — what this is not

| Not this | This |
|:--|:--|
| audio corpus → neural encoder → phoneme embedding | phoneme → executable articulatory object → pronunciation parameters → acoustic synthesis |
| /b/ = statistical average of samples | /b/ = labial closure + voicing/lenis timing + release + acoustic consequence |
| pyKAN fitting undefined physics | freeze primitive first; KAN only for later nonlinear maps |
| website clip = full parameter set | clip = /C/ + vowel + tone + speaker (calibration evidence) |

---

## 8. L2 calibration from PolyU Cantonese initials (executed)

**Source:** `https://www.polyu.edu.hk/clc/cantonese/phoneticKnowledge/initial/recognizingInitial/`  
**Download:** `data_pipeline/polyu_initial/` — **40/40** male+female mp3 tokens  
**Manifest:** `polyu_initial/manifest.json` · anchors `l2_anchors.json` · merged `primitives_l2.json`

Each token is a **syllable** (/C/ + vowel + tone + speaker). Calibration uses the **onset region only**. Role = **Reference realization / L2 bounds**, not ground truth and not the primitive object.

### Measured L2 anchors (onset spectral centroid)

| Initial | IPA | centroid Hz (M/F range) | high-band ratio | reading |
|:--|:--|:--|:--|:--|
| b | p | 1291–1948 (typ 1619) | 0.14 | unaspirated stop |
| p | pʰ | 2002–3867 (typ **2934**) | **0.41** | aspirated |
| d | t | 1255–1771 (typ 1513) | 0.14 | unaspirated |
| t | tʰ | 1743–3845 (typ **2794**) | **0.38** | aspirated |
| m | m | 535–558 (typ 547) | 0.05 | nasal murmur |
| n | n | 498–679 (typ 588) | 0.07 | nasal |
| s | s | typ **8078** | high | frication |
| l | l | 1053–1117 | 0.11 | lateral |

Aspiration contrast (**p vs b**, **t vs d**) is visible in the anchors — exactly the kind of L2 bounds needed for executable consonant primitives, without any large corpus.

**Syllable duration is not copied into consonant DurationModel** (would be wrong). Only spectral / onset anchors are attached.

### P1-0 after L2

| | |
|:--|--:|
| L2 files | 40/40 |
| Initial anchors measured | 20/20 |
| P1-0 (L1+geo-lib vowels + executable path) | **24/24 PASS** |

---

## 9. L2 calibration from PolyU vowels (executed)

**Source:** `https://www.polyu.edu.hk/clc/cantonese/phoneticKnowledge/vowel/recognizingVowel/`  
**Download:** `data_pipeline/polyu_vowel/` — **18/18** (7 單韻母 + m/ng × M/F)  
**Anchors:** `polyu_vowel/l2_anchors.json` · merged `primitives_vowel_l2.json`

7 simple vowels (粵語 53 韻母 core): **aa e i o u oe yu** + syllabic **m ng**.

Nucleus mid-50% LPC (calibration only; **geo-lib formants_meas remain identity authority**):

| letter | IPA | token | L2 F1 typ | L2 F2 typ | inventory |
|:--|:--|:--|--:|--:|:--|
| aa | aː | 呀 aa1 | 1037 | 1469 | `a` |
| e | ɛː | 些 se1 | 642 | 1874 | `e` |
| i | iː | 衣 ji1 | 259 | 2670 | `i` |
| o | ɔː | 柯 o1 | 598 | 936 | `o` |
| u | uː | 烏 wu1 | 313 | 872 | `u` |
| oe | œː | 靴 hoe1 | 656 | 1594 | `oe` **(new)** |
| yu | yː | 於 jyu1 | 272 | 2087 | `yu` **(new)** |
| m / ng | m̩ / ŋ̩ | 唔 / 五 | — | — | syllabic nasals |

L2 shows the expected vowel space (front /i y/ high F2; back /u o/ low F2; open /aa/ high F1). Values are **speaker-realization bounds**, not a replacement for geo-lib targets (LPC on short teaching tokens can bias absolute Hz).

### Inventory after vowels

| | |
|:--|--:|
| L1 primitives | **26** (5+2 vowels, 20 initials incl. zero) |
| L2 vowel anchors | 9/9 |
| L2 initial anchors | 20/20 |
| **P1-0** | **26/26 PASS** |
| Fully executable (have a44) | **5** (geo-lib vowels) |
| PENDING_GEOMETRY | 2 (`oe`, `yu`) |

`oe`/`yu` are L1+L2 complete but lack a44 — P1-0.4 reports `PENDING_GEOMETRY` (not a hard fail). Full KL execution requires geometry (P1 path or later inversion).

---

## 10. Next

1. P1-1 mid-vowel a44 Pareto retarget (`formants_meas` frozen).  
2. Optional: construct a44 for `oe`/`yu` (decision: invert vs interpolate) before they enter P1-0.4 hard-exec.  
3. Score P1-0.3 consonants against measured L2 centroid ranges.  
4. L3 coarticulation stays deferred.
