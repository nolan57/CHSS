# DSS Cantonese Tier-2 T2 Analysis Gates — T2-01 / T2-03 / T2-04 Report

**Component:** Cantonese-Exclusive Physics Branch, Tier-2 analysis gates on the CAN-REC-T2 material (proposal `docs/design/Cantonese_Exclusive_Physics_Synthesis_Proposal.md` v1.1 §11; gates pre-registered in `verify_can_t2.py` docstring BEFORE first run; branch positioning: Mandarin Route-B mainline untouched).
**Date:** 2026-09-29/30 · **Evidence:** `DSS_project/can_t2_out.json` · material: 90-take user pool (`can_audio_out.json` 8/8) + Lexis N-pool (2nd speaker) · scripts `verify_can_t2.py` (extended), `can_t2_script.txt` (pre-registered recording sheet), `verify_can_audio.py` (T2 D-classes) · commits `e514968`, `b21e47b`, `f028119` · criteria `VERIFICATION_CRITERIA_INDEX.md` §11f.
**Verdict:** **T2-03 PASS (velum→oral zero, cross-vowel/speaker) · T2-01 FAIL 3/6 = register-dependent tone realization (finding) · T2-04 a/b FAIL + c PASS = duration is NOT the aa/a carrier for this speaker (finding; style-stable production) · T2-02 stays WITHDRAWN (CAN-NEG-03).** All results are findings — thresholds were pre-registered and never tuned to pass.

## 1. The CAN-REC-T2 session (2026-09-29)

Full user-pool re-record + targeted T2 material in one sitting (same room/device/voice; PERF remains the system-ID reference). 90-take pool, `verify_can_audio.py` **8/8 ALL_PASS** after gate extension (T2 naming classes with pre-registered expected-item sets; D8 cross-gate SHA-256 dupe check). Old 42-take pool archived `user_archive_20260928/`. Session incidents, both caught by gates/method:
- **CAN-052 (盒 hap2) first takes rejected**: all 3 takes zero-voiced — spectrum frication-dominant, no harmonic stack (mic handling); re-recorded same day.
- **PERF sheet anchor typo** (`ji = ji2 (史)` → 以) fixed pre-commit against the authoritative char table.

Material now held: T21 mel ×18 (si1..si6 la-la-syllable — **the 3 takes ARE the low/mid/high registers**, verified by chunk-2 f0 medians e.g. si1 158/235/286 Hz) + sp ×6 (spoken citations) · T23 nasal ×8 (user) + Lexis N-pool ×6 (pre-registered 2nd speaker) · T24 citation ×8 + continuous ×8 (4 sentences × 2 passes, no-padding discipline per CAN-NEG-03).

## 2. T2-03 — velum → oral zero, cross-vowel/speaker: **PASS**

Method: vowel window [30,60%] / coda [68,96%] of the voiced span (longest voiced rendition per file — user files hold two renditions + breathy gaps that defeat energy chunking); metric = oral-band (300–2800 Hz) RMS drop, coda vs vowel. **First-pass gate had the SIGN INVERTED** (demanded the coda be louder); diagnosed via a saam1 window dump (coda energy concentrated <300 Hz = nasal murmur — physically correct) and fixed. Lexis speaker measured with the B0 G-CAN-05-consistent whole-span antiresonance probe.

| gate | criterion | result |
|:--|:--|:--|
| a — user | drop ≤ −6 dB in ≥ 7/8 items | ✅ **8/8** (−11.1 … −26.6 dB; kong3 −20.5, saam1 −20.1) |
| b — Lexis (cross-SPEAKER) | antiresonance depth > 6 dB in ≥ 5/6 | ✅ **6/6** (21.8–65.3 dB) |
| c — cross-VOWEL | ≥ 6 dB in ≥ 5/6 contexts (aa/a/i/o/yu/oeng) | ✅ **6/6** |

**Conclusion: the velum mechanism is confirmed cross-vowel AND cross-speaker** — the first Tier-2 positive mechanism evidence on the branch.

## 3. T2-01 — tone × melody identity: FAIL 3/6 (finding)

Method (after two measurement iterations — raw-shape correlation is destroyed by vibrato phase noise on level tones, and the tone window must exclude the portamento glide from the lead-in note): **steady-portion slope** ([35%,100%] of the tone chunk, in ST) + register-relative offset (reported, not gated — the user's melody design places the tone progressively higher above the lead-in across registers, si1 rel 0.4/7.7/11.4 ST; that spacing is theirs, not a tone failure).

| tone | steady slopes (low/mid/high ST) | verdict |
|:--|:--|:--|
| si1 high level | +0.4 / +0.9 / **−1.8** | high-register DROOP — the level tone sags as pitch rises |
| si2 rising | +6.25 / +3.1 / +1.45 | ✅ survives all registers (magnitude compresses — register compression) |
| si3 mid level | +0.5 / −0.2 / +0.15 | ✅ level (marginal sign noise) |
| si4 low falling | −1.55 / −7.3 / −7.8 | ✅ survives |
| si5 low rising | +1.15 / −7.75 / −1.75 | unstable across registers |
| si6 low level | −2.65 / −5.95 / −5.3 | **transforms to a consistent FALL in singing** (spoken slope 0.0) |

Gate a (within-tone slope-sign agreement ≥ 5/6): **3/6 FAIL**. Gate b (mel-vs-sp slope-sign ≥ 4/6): **3/6 FAIL**. **Finding: tone realization is register-dependent in singing** — rising/falling contour tones survive (compressed), level tones distort (si1 droop, si6 fall-transform), si5 unstable. Directly path-⑥-relevant: the renderer's tone machinery (f0-target map) must be register-aware; spoken citations alone do not predict sung tone shapes.

## 4. T2-04 — citation vs continuous length: a/b FAIL + c PASS (finding)

Reading order **A confirmed by listening test** (sheet order, long member first: 三心番婚街雞買米) — the mapping is the pre-registered one. Measure: voiced-span duration; continuous targets located by **citation-envelope cross-correlation** (energy-valley syllable splitting falsified on connected speech — all 8 sentences mis-segmented; template location found every target).

| pair (long/short) | citation long/short | continuous long/short | retention |
|:--|:--|:--|:--|
| saam1 三 / sam1 心 | 0.76 | 0.74 | 0.97 |
| faan1 番 / fan1 婚 | 0.89 | 0.88 | 0.99 |
| gaai1 街 / gai1 雞 | 0.71 | 0.63 | 0.89 |
| maai5 買 / mai5 米 | 1.15 | 0.96 | 0.83 |

Gate a (citation contrast ≥ 1.15 in ≥ 3/4): **1/4 FAIL**. Gate b (continuous): **0/4 FAIL**. Gate c (style retention ≥ 0.6): **4/4 PASS**. **Finding: duration is NOT the carrier of the aa/a contrast in this speaker's production — in EITHER style — but the production is style-stable** (the per-pair pattern reproduces across styles with retention 0.83–0.99). This extends CAN-NEG-01 (duration mechanism falsified on the Lexis voice) to the user's voice and to continuous speech. **Consequence: the length machinery cannot be duration-driven for this speaker; the contrast, if perceptually present, must be carried by vowel QUALITY (formants) — a length-machinery re-spec decision is registered** (to be resolved with the path-④ A12 decision).

## 5. Registered negatives and decisions opened

- **CAN-T2-01-F1 (neg): register-dependent tone realization** — si1 droop / si6 fall-transform / si5 instability; si2/si4 survive.
- **CAN-T2-04-F1 (neg): duration is not the aa/a carrier** (user voice, both styles; style-stable).
- **Decision D-LEN (open): length machinery re-spec** — quality-based (formant) contrast target; pairs with the path-④ A12-vs-consonant-energy decision.
- **Decision D-REG (open): register-aware tone targets** — f0-target map needs a register dimension (path ⑥).

## 6. Scope statement

Single-voice model-facing material (user) + one reference speaker (Lexis); machinery + acoustic-signature evidence only — no perceptual claims (the user pool's tone identity remains "trusted input, ABX downstream"); T2-02 remains withdrawn; no Mandarin-path modification; thresholds pre-registered, failures recorded as findings.
