# DSS Project Progress Brief — 2026-10-06

**Scope:** Layer-6 perception-gate upgrade and the rendering-correctness remediation arc, through the L6-DVI-01 dimension-isolation listening (head `d2c5342`).
**Authority order:** executable evidence > README decision log > reports > checklists. All listening evidence is single-listener (001) directional unless tagged otherwise; renderer geometry/identity remain FROZEN throughout.

---

## 1. Executive status

```text
Arch / composition chain      : CLOSED (frozen)
EP-15 machine layers          : Identity GO · Geometry GO · H(f) Ref GO · Renderer GO (Amendment-2 tagged) · Composition GO
EP-15 Perception              : NO VERDICT — pending Layer-6 measurement on remediated stimuli
EP-15 FINAL                   : NO-GO (sole blocker: Perception)
C3_new                        : retired to renderer diagnostic (0.7 / 0.8 archived, no re-grading)
Layer 6 primary assay         : ABX anchored identification (DR Amendment 3) → dimension-isolation follow-up L6-DVI-01
Old AX assay                  : retired (insensitive branch fired twice, correctly)
Renderer amplitude path       : FE-AE-01 remediated + recertified (freeze exception, principal-ruled)
SING-2                        : WAIT
ABI                           : NOT FROZEN
```

## 2. Chronology (commits)

| Commit | Item |
|:--|:--|
| `24b0b36` | RULING A — Layer-6 AX joint-unit gate pre-registered (PR-1..12), C3_new demoted to renderer diagnostic |
| `c09096d` | AX pilot: NO_VERDICT_INSENSITIVE (degraded line 0.3 < 0.70; DSS flat 0.6) |
| `f99c6bf` | Amendment 2 — duration-matched DSS stimuli (principal defect report; G1-C INVALID_CONFOUNDED class recurrence) |
| `4564d21` | re-pilot session INVALID (catches 4/6, per-cell reversal = criterion instability) + export hard-block |
| `7538561` | ABX Amendment 3 — primary object → ABX anchored identification (L6-A..E frozen) |
| `7408a40` | ABX pilot: LAYER6_NO_GO — first valid perceptual measurement (sensitivity line met) |
| `856c2d7` | valid re-pilot: NO_VERDICT_INSENSITIVE — TIMBRE SATURATION identified (49/50 DSS-origin answered same) |
| `fe4cc77` | FREEZE EXCEPTION FE-AE-01 — closed-ONSET source attenuation (T_eff 0.30→0.92; body dominant; F1/F2/F3 ≤0.01 Hz unchanged; full regression PASS) |
| `381cc3c` | post-remediation ABX pilot — one-directional vowel-chain shift (e→a, i→e, o→u) stable in confusion matrix |
| `87c2095` | key-integrity audit — construction chain 30/30 intact (label errors excluded) |
| `430e43c` | polyu-reference audit — instrument validated on polyu itself; Cantonese-space + low-F0 LPC limits dominate |
| `275db2f` | machine localization (option a) EXECUTED → NO_VERDICT_INSTRUMENT_INVALID (H0 gate fails all four dimensions; two estimator amendments falsified) |
| `dc31420` | L6-DVI-01 dimension-isolation ABX pre-registered (checkpoint before any stimulus; (a′) rejected) |
| `92f989c` | L6-DVI-01 package built; machine gate green across 6 runs (A1–A4 hardening) |
| `3f3681c` → `b2eaa49` | first listening scored INVALID (convention S) → RE-SCORED under Amendment-5 dual convention → UNLOCALIZED_RESIDUAL (previous stereotypy diagnosis RETRACTED) |
| `d2c5342` | VAN-01 + queue 1-b evidence batch submitted (third principal ruling) |

## 3. Key findings of the day

1. **Dual-carrier architectural defect (Amendment 1, 2026-10-05 carry-over):** PCF-1 a44 was a stale copy of the geo-lib carrier — certification and rendering read different truths; carrier unified to PCF-1.
2. **Rendering-correctness defect found and fixed (FE-AE-01):** closed ONSET frames radiated the voiced source at 0 dB (global peak), suppressing the vowel body by 16–29 dB — the perceptual "短促" report traced to a physical state-constraint gap (source × closure-state × radiation) in the trajectory contract. Remediated: T_eff 0.30→0.92; body dominant; F1/F2/F3 ≤0.01 Hz unchanged; full regression PASS; renderer recertified under the amended scope.
3. **Timbre saturation:** cross-origin AX same/different is unmeasurable for synthetic stimuli (49/50 same; 100% foil change unrejectable) — identification vs same-different dissociate (字辨 5/5 contrast).
4. **Duration-confound class recurrence:** fixed 0.265 s DSS stimuli vs 0.30–0.71 s natural references recreated the G1-C INVALID_CONFOUNDED defect inside Layer 6 packages — caught by the principal's listening report, fixed by Amendment-2 duration matching.
5. **One-directional vowel-chain shift, stable under re-listening:** DSS e→a, i→e, o→u (each collapsed vowel attributed to its registered foil neighbor; counterpart direction perfect) — machine formants exact (d_id 0.006) → the shift lives in non-formant dimensions; listener STANDS BY the attributions after attentive re-listening (corrected reading; only natural lab_12 accepted as error).
6. **Between-space hypothesis:** DSS render spectra sit between the two natural anchors (peaks exact; BW/tilt/valleys between) — makes single-anchor attribution degenerate for both human and crude metrics; degraded == canonical supports the shared between-space.
7. **Measurement-layer bottleneck established (275db2f):** the F2-region shape/BW/valley layer is non-parametrically unmeasurable on natural sung anchors at these F0s (H0 validity gate fails all four dimensions; two estimator amendments falsified; the corpus's own reference instrument shows the same degeneracy). DSS formant positions remain certified exact.
8. **L6-DVI-01 (a″):** single-dimension natural-anchor morphs on the three confirmed confusion directions, at up to full registered strength — all morph attribution curves flat at P=0 (convention-I scoring; nat_ctrl endpoint 6/6 proves task validity) → **UNLOCALIZED_RESIDUAL**, with the registered guardrail: flat ladder ≠ dimension irrelevance (the decomposition layer is unreliable at these F0s, so modification-target mismatch remains a live alternative).

## 4. Rulings register (2026-10-06)

1. Renderer FROZEN — FINAL NO-GO must not be read as renderer failure (Perception is the sole blocker).
2. RULING A — Layer-6 measurement-object upgrade; C3_new → renderer diagnostic.
3. Amendment 2 (locked wording) — EP-15 solver-consistency bar 0.010→0.020 dB with disposition table; no other thresholds; 0.010 archived.
4. Freeze exception — amplitude envelope remediation authorized; scope amended twice on measurement evidence (EVENT_GAIN rejected ~0.05 dB → closed-ONSET source attenuation sole variable); remediation-correctness thresholds R-A/R-B; no-collateral verification required and delivered; historical listening evidence labeled "Historical Evidence — Pre-Amplitude-Envelope-Remediation".
5. Localization rulings — (a′) parametric inversion of natural H REJECTED; (a″) L6-DVI-01 anchor-hybrid morphs APPROVED and executed; third principal ruling → VAN-01 evidence batch submitted.

## 5. Open items

| # | Item | Status |
|:--|:--|:--|
| 1 | L6-DVI-01 v2 panel-sheet rebuild **GATE_FAIL** (byte-verification sha mismatches vs the 92f989c package) | blocks re-run listening / panel |
| 2 | N≥5 panel (approved, not started) | blocked by #1 |
| 3 | Boundary D1 adjudication | awaiting principal go |
| 4 | New-instrument H-decomposition DR (different preregistered-valid estimator) | needs principal ruling — re-enters rejected territory |
| 5 | Chain-shift carrier dimension | UNLOCALIZED_RESIDUAL; modification-target mismatch remains a live alternative |
| 6 | EP-15 Perception close | pending a valid Layer-6 measurement on post-remediation stimuli |
| 7 | ABX provenance rules / glide noise param / old-history credential literal | registered, parked |

## 6. Next work (ruling-dependent)

- **Fix #1** (v2 sheet byte gate — diagnose the sha mismatches: stale reference hashes vs regeneration), then **run the N≥5 panel** on the fixed v2 sheets (approved path);
- **D1 boundary adjudication** on principal go;
- Any further H-decomposition attempt requires a **new pre-registered DR with a preregistered-valid instrument** (per 275db2f + the ruling that rejected (a′)).

## 7. Constraints in force

Renderer geometry/identity frozen; EVENT_GAIN not a variable; no threshold relaxation beyond the registered Amendment-2 disposition; cross-layer compensation forbidden; all prior listening evidence labeled "Historical Evidence — Pre-Amplitude-Envelope-Remediation" (diagnostic value only).
