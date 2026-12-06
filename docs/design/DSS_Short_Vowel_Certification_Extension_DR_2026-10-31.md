# DSS Decision Record — Cantonese Short-Vowel Certification Extension (ɐ / ʊ / ɵ / œ / y)

**Date:** 2026-10-31
**Ruling:** Principal GO (2026-10-31) — the PHN_DIM=58 extension arc opens.
**Status:** DRAFT for principal review before any identity-chain execution.
**Background:** the yueding/012 constraint experiments registered the
approximations ɐ→a, ʊ→u, ɵ→eoi as listening-only (DR
DSS_Legacy_Write_Open_Remediation_DR_2026-10-31.md §5 note; the a-class
distribution study showed the aa geometry is systematically darker than the
sung ɐ — F2 −259 Hz). The short-vowel qualities are REAL phoneme
distinctions in Cantonese (aa/a, u/ʊ, oe/ɵ, eoi/ɵy) and their absence caps
the intelligibility and timbre work.

---

## 1. Scope

Certify the short-vowel finals missing from the certified set:

| .ds token | jyutping final | proposed key | status today |
|:--|:--|:--|:--|
| ɐ | a (at/ap/am/ai/au/an...) | `a_s` (short a) | approximated by `a` (aa) |
| ʊ | u (uk/ung/ut...) | `u_s` (short u) | approximated by `u` |
| ɵ / ɵy | eot/eoi/oe... | `eoi` exists; `oe` NEW | approximated by `eoi` |
| œ: | oe (soeng/soet...) | `oe` NEW | approximated by `eoi` |
| y: | yu (jyu/syu...) | `yu` NEW | approximated by `iu`/`u` |
| ɔ:i | oi (oi...) | `oi` NEW | words currently EXCLUDED |

## 2. Geometry derivation (the M3 chain, re-run per new final)

The CLS corpus (1657 clips, female-typical 312 Hz register) supplies the
real-singing formant targets per new final (the a-class measurement
pipeline, generalized). The a44 area function derives from the formant
targets via the established M3 chain (the same process that certified the
13 existing finals). The derivation is DATA-DRIVEN (CLS-measured), not
hand-tuned.

## 3. Identity chain (the hard locks, per D-YUE-01)

Every new final: geometry derivation → registry regen
(`yue_identity_registry.json` + `dA9_registry`) → `polyu_calibrate_vowels`
→ P1-0 → `verify_yue_p1` → EP-13. PHN_DIM=58 stays (the embedding WIDTH
is unchanged; the INVENTORY grows — verify the 58-dim projection covers
the new keys before committing).

## 4. Gates

| Gate | Content |
|:--|:--|
| SV-G1 | per-final CLS formant distribution measured (n ≥ 20 tokens) |
| SV-G2 | derived geometry renders formants inside the CLS distribution (F1/F2 within 1 sd) |
| SV-G3 | P13 identity contract passes for the new finals |
| SV-G4 | the full existing gate suite stays green (no regression on the certified 13) |
| SV-G5 | listening: the new finals A/B against the approximations (the principal judges) |

## 5. Non-goals

- No change to the 13 existing certified finals.
- No neural-layer involvement (pure geometry/identity extension).
- The a-class timbre darkening (F2 −280 Hz) is a SEPARATE question (the
  response-surface probe archived; this extension adds NEW vowels, it does
  not retune `a`).

## 6. Data budget

CLS: ɐ tokens ≈ 1000+, ʊ ≈ 300+, ɵy/œ ≈ 150+ (from the transcription scan);
the yueding cuts add 81 tokens. The measurement pipeline
(mf-LPC + the instrument cert's protocol rule) is in place.
