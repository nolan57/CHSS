# EP-15 Third-Party Review Disposition (2026-10-05)

**Review under disposition:** `docs/reviews/Third_Party_Review_EP15_Renderer_Closed_Loop_2026-10-05.md` (received as `The core message of.txt`, 2026-10-05 22:48).
**Method:** each claim rated against committed evidence at git `0c50690` (all numbers below read live from the evidence files this round, not from memory).
**Authority note:** this disposition changes no gate, bar, frozen contract, or ruling. The review's recommendations were already registered before the review arrived (principal ruling of `103f2c1`); this record verifies that independently.

---

## 1. Claim-by-claim ratings

| # | Review claim | Evidence check | Rating |
|:--|:--|:--|:--|
| 1 | FINAL NO-GO must not be read as "the Renderer change failed" — five layers GO, Perception sole blocker: Identity → Geometry → H(f) → Renderer → Composition all GO → Perception blocked → FINAL NO-GO | `verify_ep15_final_go_out.json` (re-run 2026-10-05T14:28:52Z, committed `0c50690`): layers Identity/Geometry/H(f) Ref/Renderer/Composition PASS=True, Perception PASS=False, `FINAL_GO: false` | **ALIGNED** |
| 2 | Amendment 1's dual-carrier fix is a genuine architectural fix — it eliminates two runtime-readable "sources of truth" for the same physical quantity (PCF-1 a44 vs stale geo-lib a44 copy), not a parameter tweak | NCLS DR Amendment 1 (`docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md`): root cause (rounded copy masked dual-carrier), decision (render nucleus a44 sourced from PCF-1 registry, bit-cross-checked), geo-lib npz retained as measured archive only | **ALIGNED** |
| 3 | C5 returning from ~5 dB to 0.007–0.011 dB precisely confirms Amendment 1 worked; the anomaly was cross-carrier comparison, not bad geometry | `g1c_c1c8_syllable_out.json`: C5 PASS, reference pair = H_wg on the adopted PCF-1 carrier vs H_kl_ss recomputed from PCF-1 a44 (post-fix values per `103f2c1`: 0.0074–0.0113 dB); same-family EP-07-rev2 per-vowel LSD read live: a 0.00814 / i 0.00839 / u 0.01125 / e 0.00884 / o 0.00741 dB | **ALIGNED** |
| 4 | Amendment 2 is a numerical solver-consistency recalibration (0.010 → 0.020 dB), not identity/perception; /u/ honestly tagged PASS_AMENDED_NUMERICAL_TOLERANCE vs a/i/e/o PASS_ORIGINAL; no need to chase 0.01125 → <0.010 | Locked principal ruling encoded verbatim in the DR + gate provenance; disposition table implemented per vowel (`passed_under_original_threshold` recorded); values match live evidence exactly | **ALIGNED** |
| 5 | Do NOT adjust the 0.020 dB bar (or renderer/identity) to resolve FINAL NO-GO; freeze the renderer — no a19/a44/EP-15/bar changes on account of C3_new = 0.7 | Already the registered principal ruling of `103f2c1` (checklist header: "renderer FROZEN"); the review independently recommends the identical constraint | **ALIGNED** — no new decision required |
| 6 | Next round = audit C3_new's definition, with seven questions (definition · 0.7 source · 0.8 basis · layer sensitivity · genuine perceptual discriminability vs proxy · redundancy with earlier acoustic metrics · calibration-corpus representativeness) | Identical to the registered next-work list (Extreme-Precision checklist header: "next work = C3_new definition audit (definition · 0.7 source · 0.8 basis · layer sensitivity · proxy-vs-discriminability · acoustic redundancy · calibration corpus)") | **ALIGNED** — the seven questions map 1:1 onto the registered audit scope |
| 7 | 0.7 < 0.8 only says the currently-defined metric missed its currently-defined bar; it does not indict phoneme identity, renderer accuracy, or /u/ geometry | Consistent with the project's frozen interpretation discipline (C3_new bar 0.8 unmoved; no retroactive re-grades; identity gates C1 6/6 + Gate B 50/50 stand; EP-12 forbidden-import scans clean) | **ALIGNED** |
| 8 | "Executable pronunciation object" framing — certification chain and rendering chain now share one authoritative geometry carrier | Matches the PCA-R executable-object line (frozen contracts; `DSS_Executable_Object_Class_Description_2026-10-04.md`) — the carrier unification removes the last known dual-source exception | **ALIGNED** |

## 2. Synthesis

The review is **factually accurate on every checked number** (layer table, 0.01125 dB, disposition tags, C5 range) and **architecturally consistent** with the frozen contracts. Its two headline recommendations — (a) freeze the renderer, do not touch a19/a44/EP-15/0.020 dB on account of C3_new = 0.7, and (b) go directly to a C3_new definition audit with the seven listed questions — were **already registered** as the principal ruling at `103f2c1`, before this review was received. The review therefore functions as an **independent third-party confirmation** of the registered ruling, and adds one framing worth keeping: Amendment 1 is elevated from "cascade fix" to "architectural single-source-of-truth fix" (claim 2/8) — a characterization the DR supports but does not state as crisply.

## 3. Disposition

1. **No decision changes.** Zero gates, bars, thresholds, or frozen contracts are created, moved, or reopened by this disposition.
2. The seven-question C3_new audit scope is confirmed as the registered next work (unchanged wording); when the audit executes, it should answer exactly these seven questions and cite this review as the demand source.
3. Review filed at `docs/reviews/Third_Party_Review_EP15_Renderer_Closed_Loop_2026-10-05.md` (wording verbatim, Markdown-normalized formatting).
4. Registered in the README decision log, document map, and artifact index (this round).

## 4. Verdict

**FULLY ALIGNED — independent confirmation; no action beyond registration.** The single operational consequence: the C3_new definition audit (next work) carries this review as its demand source, and its report must explicitly answer the seven questions.
