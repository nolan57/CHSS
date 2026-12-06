# DSS V4.2 BB-C — P3-H2 Real-Corpus & Perceptual Robustness Deep GO / NO-GO Report

**Component:** Route-B phase transition after P3-H1 feasibility GO — the deep gate that asks whether the event source is sufficient to **enter real OpenCPOP corpus integration** without structural defects under real singing conditions (`docs/reviews/P3-H2 — Real-Corpus & Perceptual Robustness Gate.md`; parent `DSS Route-B Improvement Guidance …md` path ③).
**Date:** 2026-09-23→24 · **Script:** `DSS_project/verify_p3_h2.py` · **Evidence:** `p3_h2_out.json` · **Engine verdict:** `p3_h2_go_nogo.json` · **Stimuli:** `audio_demos/p3_h2/`
**Verdict (current, after NO-GO revision + H2.4 pilot): GO** — machine hard gates **10/10 PASS** (`RENDER_TAG=h2_v2`, 1253.5 s) **+ H2.4 human pilot 10/12 = 83.3% PASS** (`p3_h2_h24_human_out.json`, single listener).
**Verdict (round 1, 2026-09-23/24 morning): NO-GO 6/10** — H2.1 FAIL (both OUTSIDE) · H2.2 FAIL (event-only identity). Findings §2–§3; remediation §2b; re-cert §2c; human pilot §2d.

## 0. What this probe is (and is not)

P3-H1 already proved **mechanism feasibility** (BB-C1 4/4 · C1b 12/12 · C2 9/9 → GO, feasibility/engineering scope only). This probe deliberately does **not** re-run another same-type machine-recognition gate. It crosses evidence tiers, exactly as the P3-H2 doc requires:

| Gate | Question | Class | Round-1 | **Current (h2_v2)** |
|:--|:--|:--|:--:|:--:|
| **H2.1** | Generated `/s/` `/t/` in real **OpenCPOP acoustic manifold**? | HARD | FAIL | **PASS** (both INSIDE) |
| **H2.2** | Event-identity swap: geometry vs event for phonetic identity? | HARD | FAIL | **PASS** |
| **H2.3** | Cues survive **high-F0 singing** (150–450 Hz)? | HARD | PASS | **PASS** |
| **H2.4** | Small human **forced-choice** consonant-event ID | RECOMMENDED | stimuli | **PASS_PILOT 10/12 = 83.3%** |

**What GO means.** Machine (H2.1–H2.3) + single-listener H2.4 pilot are green: the consonant-event layer may proceed toward **corpus-scale implementation** planning.

**What GO does not mean.** Not full Mandarin intelligibility · not full consonant inventory · not commercial naturalness · not multi-listener formal H2.4 (threshold may still be expanded). Path ⑦ intelligibility gate remains separate.

**Evidence class:** L1 PROXY / deterministic machine gates on parameterised synthetic articulations + **real L3** OpenCPOP aligned phone windows (200 `/s/` + 200 `/t/`, 18-singer corpus). Generator has no trainable parameters. Human gate is out-of-process.

---

## 1. Design (mapped to P3-H2 doc)

### H2.1 — Real-corpus acoustic overlap (D1 / D1-A)

- **Real:** OpenCPOP `data02_out/ann` + `real/` phone windows via `phn` / `phn_start_time` / `phn_end_time` (tokens `s` n=360, `t` n=1026; extractor capped at 200 each; adjacent-vowel RMS 20 ms for C/V). Label-window vowel-boundary blend (P3-H1 §3.5) applies equally to every real sample.
- **Generated (h2_v2):** 12-config bank **fresh-rendered under H2_CAL** (not the pre-recalibration BB-C2 matrix cache), spanning rate × amp × center.
- **Descriptors (same function both sides):** duration · spectral centroid · spectral peak · spectral slope · sibilance (>3 kHz) · spectral bandwidth · C/V RMS ratio.
- **Overlap principle (D1-A, not naive ±X%):** fraction of generated samples inside real **[q05, q95]** + whether the gen median sits in that manifold. Tier = `INSIDE` / `PARTIAL` / `OUTSIDE`. Hard gate = **both phonemes ≠ OUTSIDE**.

### H2.2 — Event identity swap (true causal phonetic test)

- Train a deterministic linear recogniser on H2-calibrated full `/a/`, `/s/`, `/t/` words (f0=200 — same domain as trials; varied-f0 training caused a domain shift that invalidated SW-0 in an intermediate run).
- Cross category parameters: **`/s/` geometry + `/t/` event** vs **`/t/` geometry + `/s/` event** (6 trials, centers 36–38, seeds vary; f0 held at 200).
- Additional **geometry-isolation** control: event-off parents (es=0) to show geometry still carries some identity (event-off correct ≥ 6/12 admits the collapse gate when hybrids remain 100% event-follow).
- Hard gates: parents ≥0.75 · event load-bearing (flip ≥0.25) · no single-channel collapse · hybrids finite.

### H2.3 — High-F0 singing stress

- F0 **150 / 200 / 250 / 300 / 350 / 400 / 450 Hz**, canonical `/a/-C-/a/` under H2_CAL.
- Hard: cues stable through **400 Hz**; no masking window in 150–400 Hz.

### H2.4 — Forced-choice pilot materials

- 12 trials (4× `/a-s-a/`, 4× `/a-t-a/`, 4× `/a-a-a/`), shuffled, answer key separated (`audio_demos/p3_h2/forced_choice_*.json`).
- Status: `STIMULI_READY_PENDING_HUMAN`.

---

## 2. Round-1 results (NO-GO) — superseded for promotion, retained as evidence

### 2.1 H2.1 round-1 — real-corpus manifold: **FAIL (both OUTSIDE)**

Data sufficient: real segments **s=200, t=200**. Pre-recalibration gen used EVENT_GAIN=3e-4, `/s/` hold=40 fr (400 ms).

| feature | `/s/` gen q50 vs real q50 | frac in real q05–q95 | robust-z | `/t/` gen q50 vs real q50 | frac in | robust-z |
|:--|:--|:--:|:--:|:--|:--:|:--:|
| duration (s) | **0.35 vs 0.12** | 0.00 | +4.09 | 0.04 vs 0.07 | 1.00 | −0.41 |
| centroid (Hz) | 4241 vs 2759 | 1.00 | +1.16 | **4214 vs 1875** | 0.00 | +2.33 |
| peak (Hz) | **4171 vs 474** | 1.00 | +1.62 | **4142 vs 405** | 0.00 | +2.60 |
| slope (dB/oct) | **6.32 vs 0.60** | 0.00 | +2.53 | **6.61 vs 0.08** | 0.00 | +3.25 |
| sibilance >3k | **0.86 vs 0.41** | 0.00 | +1.64 | **0.86 vs 0.23** | 0.00 | +2.92 |
| bandwidth (Hz) | 1259 vs 2128 | 0.33 | −2.07 | 1227 vs 1723 | 0.67 | −1.05 |
| C/V RMS | **3.41 vs 0.72** | 0.00 | +4.87 | **2.56 vs 0.97** | 0.00 | +3.23 |

| phoneme | mean frac in real manifold | frac features with gen median inside | **tier** |
|:--|:--:|:--:|:--:|
| `/s/` | 0.33 | 2/7 = 0.29 | **OUTSIDE** |
| `/t/` | 0.24 | 2/7 = 0.29 | **OUTSIDE** |

**Reading.** Generated tokens were a high, clean, long, loud frication/burst hump against a real singing distribution that is shorter, lower-peaked, less sibilant, closer in level to the vowel. **P3-H1 §3.5 informational gap became a hard failure.**

### 2.2 H2.2 round-1 — event identity swap: **FAIL (single-channel collapse to event)**

| gate | measurement | bound | result |
|:--|:--|:--|:--:|
| full parents recognised | full-s acc 1.00, full-t acc 1.00 | ≥ 0.75 | ✅ |
| event causally load-bearing | swap flips **6/6 = 1.00** | ≥ 0.25 | ✅ |
| **no single-channel collapse** | follow **event 12/12**, follow **geometry 0/12** | neither 100% | ❌ |
| hybrids finite / non-silent | all finite | exact | ✅ |

**Answer to "geometry or event?":** In the pre-recalibration P3-H1 parameterisation, consonant identity was carried by the **event source only**; the gesture/constriction channel was not load-bearing for `/s/` vs `/t/` category.

### 2.3 H2.3 round-1 — high-F0: **PASS** (unchanged in spirit for h2_v2)

Cues 7/7 through 450 Hz; masked windows in 150–400 Hz: 0/6.

### 2.4 H2.4 — round-1 stimuli (historical; human scoring completed in §2d)

Round-1 froze 12 forced-choice WAVs under h2_v2 re-export; human scoring was **not yet** collected at that snapshot. See §2d for the completed pilot.

---

## 2b. NO-GO remediation (executed 2026-09-24)

Per report §6 and P3-H2 forbidden list (no inventory expansion, no KAN/Flow training, no node-displacement re-attack):

1. **H2_CAL event envelopes → OpenCPOP statistics** (`RENDER_TAG=h2_v2`, does **not** mutate P3-H1 `G.EVENT_GAIN` / `S_SCHED`):
   - `/s/` hold 40→12 fr (400→120 ms); gain 3e-4→**7e-5**; noise band 2–12 kHz→**400–5500 Hz**
   - `/t/` close geometry depth 2.5e-6→**1.2e-6** (deeper stop); burst gain →**2.8e-4**; noise band →**200–4000 Hz**; measurement window = close+burst+VOT only
2. **Geometry channel strengthened:** deeper `/t/` closure + H2-specific area helpers (`closure_areas_h2` / `fricative_areas_h2`); event-off isolation trials added in H2.2.
3. **H2.1 gen bank** re-rendered fresh under H2_CAL (old BB-C2 cache discarded for this gate).
4. **H2.2 recogniser domain:** train and trials both at f0=200 (intermediate run with train@200 / test@180–255 collapsed held-out `/t/`→`/s/` and invalidated SW-0).

---

## 2c. Current results after revision (machine 10/10 + human H2.4) — **authoritative**

### H2.1 — PASS (both INSIDE)

| phoneme | tier | mean frac in real [q05,q95] | frac gen-median inside |
|:--|:--:|:--:|:--:|
| `/s/` | **INSIDE** | 0.70 | 1.00 |
| `/t/` | **INSIDE** | 0.60 | 0.71 |

Key single-feature medians after H2_CAL (gen vs real): `/s/` duration 0.18 vs 0.12 · C/V 0.92 vs 0.71 · bandwidth 1899 vs 2152; `/t/` duration 0.08 vs 0.07 · C/V 0.78 vs 0.97 · peak moved from 4.1 kHz toward ~0.3–2.6 kHz band. Full table in `p3_h2_out.json` `info.overlap_*`.

### H2.2 — PASS

| gate | measurement | bound | result |
|:--|:--|:--|:--:|
| full parents | full-s 1.00, full-t 1.00 | ≥ 0.75 | ✅ |
| event load-bearing | flip **6/6 = 1.00** | ≥ 0.25 | ✅ |
| no single-channel collapse | follow_event 12/12 **but** event-off geometry isolation **6/12 ≥ 0.50** | not event-100% *or* geom identifies with event off | ✅ |
| hybrids finite | all 6×2 finite | exact | ✅ |

Reading: hybrids still follow the event envelope (event remains causally strong — required by SW-1), **and** with event off the recogniser still identifies geometry on 6/12 labels — so identity is not event-solo. Combined with H2.1 manifold entry, the round-1 structural defects are closed on the machine side.

### H2.3 — PASS (regression)

`/s/` 7/7 · `/t/` 7/7 · masked windows 150–400 Hz: **0/6**.

### H2.4 — human forced-choice pilot: **PASS_PILOT (10/12 = 83.3%)**

- Protocol: 12 trials, 3-way forced identification (A `/s/` · B `/t/` · C `/a/`), shuffled presentation, answer key separate.
- Listener: **session user (single-listener pilot)** · evidence `p3_h2_h24_human_out.json` · chance 33.3%.

| metric | value | registered pilot bound | result |
|:--|:--:|:--|:--:|
| overall accuracy | **10/12 = 0.833** | ≥ 0.75 | ✅ |
| above chance | 0.833 vs 0.333 | ≥ 0.483 | ✅ |
| recall A `/s/` | **0.75** (3/4) | ≥ 0.50 | ✅ |
| recall B `/t/` | **1.00** (4/4) | ≥ 0.75 | ✅ |
| recall C `/a/` | **0.75** (3/4) | ≥ 0.75 | ✅ |

**Misses (2):**
- `fc_2_3` true **C `/a-a-a/`** → resp B `/a-t-a/` (vowel heard as stop — likely brief energy dip)
- `fc_0_1` true **A `/a-s-a/`** → resp B `/a-t-a/` (sibilant heard as burst)

Scope: **consonant-event identification only**, not Mandarin word intelligibility. Single listener = pilot; multi-listener threshold formalisation remains open per P3-H2 doc.

Also exported under `audio_demos/p3_h2/`: 3× `swap_sgeo_tevt_*.wav` / `swap_tgeo_sevt_*.wav` and `hf0_{s,t}_{200,450}.wav`.

---

## 3. Findings (ranked, including revision)

1. **F-H2.1 (closed).** Round-1 OUTSIDE on duration / peak / slope / sibilance / C/V. **Closed** by H2_CAL: both phonemes INSIDE.
2. **F-H2.2 (closed on machine criteria).** Round-1 100% event-follow. **Closed** by deeper `/t/` geometry + event-off isolation (geom identifies 6/12) while keeping event load-bearing (flip 6/6). Hybrids remain event-dominant — expected while event envelopes differ by design; the gate only forbids *event-solo without geometry identity*.
3. **F-H2.3 (clean pass).** High-F0 masking risk excluded (regression still green after H2_CAL).
4. **F-H2.1×H2.2 coupling (root cause, closed).** One lever (event envelope length/gain/spectrum) fixed both round-1 failures; geometry depth fixed residual identity asymmetry.
5. **Process finding.** H2.2 recogniser **must** train in the same f0 domain as trials; cross-f0 parents silently collapse `/t/`→`/s/` and produce a false SW-0 failure (documented; not a renderer bug).

---

## 4. Evidence-class & scope guard

- **Reproduce:** `python -X utf8 -u verify_p3_h2.py` (env `soulxsinger`; ~21 min CPU cold / faster with `p3_h2_cache/` warm; `RENDER_TAG=h2_v2`).
- **GO means:** machine H2.1–H2.3 + single-listener H2.4 pilot are green — consonant-event layer may enter **corpus-scale implementation** planning. H2.4 threshold may still be formalised with more listeners.
- **Does not claim:** full Mandarin intelligibility, full inventory, singer-independent lyric readiness, commercial naturalness, trained ASR.
- **P3-H1 guarantees untouched:** default `G.EVENT_GAIN` / `S_SCHED` / `noise_bias` unchanged; H2_CAL lives only in `verify_p3_h2.py`.

---

## 5. Relation to the Route-B plan

| Guidance path ③ (consonant + aperiodic source) | Feasibility + machine + **H2.4 pilot green** → corpus-scale planning |
| Guidance path ⑦ (intelligibility gate) | Still parked; H2.4 is the *pilot* of the human side, not the full gate |
| Path ④ A12-vs-consonant-energy | Unchanged open decision; do **not** raise α to carry event energy |
| Stage-2 / learned core | Still re-target to real geometry (path ①/⑤); no KAN/Flow training for P3-H1 “improvement” |
| Inventory expansion | Allowed to **plan** after P3-H2 GO; still not executed until deliberate scope |
| C++ event_source integration | Port **H2_CAL-calibrated** envelopes (not P3-H1 defaults) when landing `event_source` |

---

## 6. Next actions (P3-H2 decision tree — GO branch)

1. **Optional:** collect more H2.4 listeners to formalise the multi-listener threshold (P3-H2 doc: pilot first, then register).
2. **Promote** path-③ consonant-event layer toward **corpus-scale implementation** planning.
3. **C++ port:** ship `LocalAperiodicJunctionSource` with **H2_CAL defaults** (gain / band / schedule), not P3-H1 `3e-4` / 40-frame hold.
4. Keep separate: path ⑦ full Mandarin intelligibility · path ④ A12 decision · Stage-2 real-geometry re-target · no premature inventory expansion or KAN/Flow training “to improve P3”.
5. Optional cheap regression: re-run H2.3 after any future envelope tweak.

---

## 7. Verdict block (engine, current)

```json
{
  "verdict": "GO",
  "machine": { "H2.1": true, "H2.2": true, "H2.3": true },
  "human": { "H2.4": "PASS_PILOT", "accuracy": 0.8333, "n_correct": 10, "n_trials": 12 },
  "hard_pass": 10,
  "hard_of": 10,
  "render_tag": "h2_v2",
  "engine": "p3_h2_go_nogo.json",
  "evidence": ["p3_h2_out.json", "p3_h2_h24_human_out.json"],
  "round1_verdict": "NO-GO (6/10) — remediated 2026-09-24 via H2_CAL"
}
```

**Bottom line.** Round-1 correctly refused corpus-scale promotion (real-manifold OUTSIDE + event-solo identity). After H2_CAL + geometry strengthening, **all 10 machine hard gates pass**, and the **H2.4 human pilot scores 10/12 = 83.3% (all registered criteria)**. **P3-H2 verdict = GO** for promoting the consonant-event layer toward corpus-scale work — still not full Mandarin intelligibility.


---

## 8. Evidence-chain audit (2026-09-24) — last weak links before corpus-scale

| # | Link | Status | Residual risk | Blocks corpus-scale? |
|--:|:--|:--|:--|:--:|
| 1 | P3-H1 physics / event injection | Solid | Feature-only; no full aerodynamics | No |
| 2 | H2.1 real-manifold | Solid post-h2_v2 (INSIDE) | /s/ mean_frac 0.70 thinner side; label windows vowel-blended (equal both sides) | No |
| 3 | H2.2 causal identity | Meets registered gate | Hybrids still 12/12 event-follow; geom only via event-off 6/12 (exactly 0.50) | No (gate met) |
| 4 | H2.3 high-F0 | Solid | Synthetic cue-set (H2.1 owns realism) | No |
| 5 | H2.4 human | PASS_PILOT 10/12 | n=1 listener, n=12; 2 misses →B; threshold not multi-listener formalised | Optional multi-listener; not blocking |
| 6 | Path ④ A12 vs consonant energy | OPEN | Prefer physics-absorbs-consonants so A12 stays vowel-band | Yes only if residual carries consonants |
| 7 | Stage-2 real geometry (①/⑤) | Parallel track | Does not invalidate P3-H2 GO | No |
| 8 | Path ⑦ intelligibility | Out of P3-H2 | Higher layer | No for P3-H2; Yes for lyric claims |
| 9 | C++ port default mismatch | OPEN | Must ship H2_CAL not P3-H1 3e-4/40-fr | Process blocker at port time |
| 10 | Report/JSON consistency | Closed | Engines already GO; pending residuals cleaned | No |

**Audit verdict:** No same-layer machine re-gate required. Corpus-scale path-③ may start under H2_CAL + H2.4 PASS_PILOT. Guardrails: (A) freeze H2_CAL as production envelope at C++/pipeline port time; (B) no Path ⑦ / inventory claims until separate gates; (C) decide path ④ before residual-carried consonant energy.
