# Queue ①-b — `idx_map` Call-Chain Audit + Four-Path `van` Semantics Worksheet (2026-10-06)

**Queue position:** step ①-b of the decision queue in `docs/rulings/Principal_Ruling_Rev2_Execution_Order_2026-10-06.md`, executed under the status ruling `docs/rulings/Principal_Ruling_VAN01_Status_Separation_2026-10-06.md` ("complete the call-chain audit FIRST, then classify … no premature conclusions"). The four-path semantic worksheet is the next queue item (status ruling: *semantics-gated before any runtime touch*), prepared here as decision-support only.
**Evidence (authority):** `DSS_project/analyze_idx_map_callchain_out.json` — produced by `DSS_project/analyze_idx_map_callchain.py`, **20/20 checks PASS**, ~13 s CPU, this session. Every number below is read from that JSON (file:line cites are code locations, not claims).
**Scope compliance:** read-only. No mapping, vocabulary, gate, threshold, runtime, or contract file was modified; `PHN_DIM=58`, renderer, and Layer-6 thresholds untouched. The classification in §5 was submitted as a candidate and has since been **formally adjudicated by the principal (same day)** — see §5 (①-b CLOSED / CLASSIFIED) and §6.4 (semantics = C). Repo head `b2eaa49`; this session adds only the two evidence files above (untracked additions; the Layer-6 modified/untracked pair untouched).

---

## 1. What the audit had to answer

The status ruling froze (1)-b as **OPEN — audit-first** on two confirmed facts (56/58 index disagreement; no call site consuming the contract mapping today) and one open question:

> *then classify it as either "a contract that must be fixed" or "a historical artifact inconsistent with the actual indexing system"; no premature conclusions*

An audit of a mapping means: **who produces it, who consumes it, and what index space actually propagates end-to-end.** §2–§4 answer those three, §5 assembles the classification inputs, §6 delivers the parallel queue worksheet.

## 2. The contract artifact itself

### 2.1 What `stg2_seam_contract.json → phoneme_vocab.idx_map` is

A 58-entry token→index table published inside the Stage-2 seam contract (fields `PHN_DIM: 58`, `n_initials: 23`, `n_finals: 35`, fallbacks `iong→ong`, `ue→e`, seam `REGISTERED_NOT_APPLIED`). Its order is **initials-first**: first 12 = `b,p,m,f,d,t,n,l,g,k,h,j`, then the 33 fallback-deduped finals sorted alphabetically, then `SP=56, AP=57` (check A1: the published map is exactly `INITIALS + sorted(fallback-dedup finals) + [SP, AP]`).

### 2.2 Both orderings reproduce exactly (A1–A7)

| | contract (`idx_map`) | code authority (`stg2_cloud_prep.py:48-49`) |
|:--|:--|:--|
| formula | `INITIALS` literal order + sorted finals + `[SP,AP]` | `sorted(set(INITIALS ∪ finals ∪ fallbacks)) + [SP, AP]` |
| first 12 | `b,p,m,f,d,t,n,l,g,k,h,j` | `a,ai,an,ang,ao,b,c,ch,d,e,ei,en` |
| token set | 58, identical to code (A3) | 58 |
| indices | **56/58 disagree** with code; only `SP=56, AP=57` coincide (A4) | — |
| `van` | absent (A6) | absent (A6) |

### 2.3 The contract is internally inconsistent (A5)

`n_finals: 35` is declared, but the map lists **33** finals (`35` is the pre-dedup `FINALS` literal count incl. `iong`,`ue`; the deduped inventory is 33). Totals still hold: 23 + 33 + 2 = 58 = `PHN_DIM` field = `len(idx_map)` (A7). This is the same arithmetic slip already recorded in the external-knowledge audit §VI row P ("23+35+2=60 vs actual 23+33+2=58") — i.e. **the artifact was hand-computed, not generated.**

### 2.4 Provenance — hand-authored, never scripted, never edited (B1–B4)

| fact | evidence |
|:--|:--|
| introduced | commit `88abc82d` (2026-09-22, Route-B evidence batch — commit message: "Stage-2 zero-GPU prep (`stg2_seam_contract.json`, `stg2_train_contract.json`): PHN_DIM = 58 vocabulary + fallbacks") |
| last touched | commit `e6ab4237` (2026-10-05, credibility-audit R5) — added only `seam_status` / `status_note`; **`idx_map` byte-identical since introduction** (B3) |
| producing script, working tree | **none** — zero `.py` files write or format `idx_map`/`phoneme_vocab` outside the diagnosis/audit scripts (B1) |
| producing script, history | **none** — `git grep idx_map -- '*.py'` empty at *every* commit touching the contract (B2) |
| companion `stg2_train_contract.json` | carries no index mapping; zero references anywhere in code or docs |

So `idx_map` was typed into the evidence batch by hand, from the inventory lists, in inventory (initials-first) order — not derived from, and never rewritten against, the encoding order.

## 3. Call-chain inventory — producers, consumers, references (C1–C5)

### 3.1 Consumers of the contract mapping: **zero executable sites**

| consumer class | sites found | result |
|:--|--:|:--|
| code readers of `stg2_seam_contract.json` / `idx_map` | 1 file | `verify_van01_token_chain.py:118-146` — the **closed** ①-a diagnosis, reads it only to *measure* the mismatch (C1) |
| gate scripts asserting `idx_map` consistency | 0 | no `verify_*` gate ever checks the contract mapping (C2) |
| trainer / holdout gate / builders | 0 | `train_stg2_core.py` loads the npz only (`np.load:142`); no `idx_map`, no vocab-JSON read (C4) |
| documentation references | 40 sites / 8 files *(counted at audit time, before this round's own registrations)* | README (8), disposition (9), VAN-01 report (6), status ruling (5), external-knowledge audit (4), PROJECT_ARTIFACT_INDEX (4), Rev 2 ruling (3), lifecycle review (1) — **all descriptive/flagging, none a runtime consumer** (C5) |

### 3.2 The index-space consumers that *do* exist (17 verified anchor sites, C3)

| role | site | index space used |
|:--|:--|:--|
| **single authority** | `stg2_cloud_prep.py:48-49` (`PHN`/`PHN_IDX`), one-hot write `:75-79`, sidecar write `:108-110` | alphabetical + `[SP,AP]` |
| encoder-2 (shipped corpus) | `data_pipeline/data03_stg2_real_geo.py:62-63` (imports the authority), write `:428-430`, sidecar `:541-544` | authority (via import) |
| encoder-3 (OpenSinger) | `data_pipeline/data03_stg2_real_geo_os.py:53` (imports the authority), write `:204-208`, sidecar `:300-302` | authority (via import) |
| schema gate | `verify_stg2_real_geo.py:95` (corpus shape ⇔ sidecar `PHN_DIM`), `:103` (`vocab["idx"]` finals set) | sidecar `idx` (== authority) |
| corpus merge | `data_pipeline/merge_stg2_real_corpus.py:45` (PHN_DIM assert), `:70-71` (row concat) | column count guard, order preserved |
| trainer | `train_stg2_core.py:229` positional frame-pack | tensor columns |
| holdout gate | `gate_stg2_holdout.py:61` positional | tensor columns |
| hybrid renderer (Cantonese val) | `dA9_render_hybrid.py:53,96,111,177` (`VOCAB.index` on sidecar list) | sidecar list order |
| seam | `m6_flowmatch.py:334` still `torch.cat([zbio, controls], dim=-1)` | no phn path (`REGISTERED_NOT_APPLIED`) |
| **independent ID space** | `score_interpreter.py:282-310` (first-appearance table), `:524-544` (PHN1 writer) + `cpp/eng_b3_main.cpp:103,341-345` (range-check against its own table) | per-file, self-describing — never the 58-vocab (D4) |

**Call-chain result:** one producer (a script), one order (alphabetical), consumed consistently by every site that touches indices; the contract `idx_map` sits beside this chain with **no edge into it**.

## 4. What actually propagates (D1–D4)

1. **Tensors:** `stg2_corpus_real.npz` (opencpop), `stg2_corpus_real.npz` (OpenSinger), `stg2_corpus_merged.npz` all carry `phn[…, 58]` (D1).
2. **Sidecar:** `data03_stg2_real_geo/stg2_real_vocab.json` `idx`/`phn` are **identical** to the code authority (`SP=56, AP=57`) (D2) — and it is the sidecar every consumer loads (writers `stg2_cloud_prep.py:108` [local build artifact, not in git], `data03_stg2_real_geo.py:541-544`, `data03_stg2_real_geo_os.py:300-302`; readers `dA9_render_hybrid.py:53`, `dA9_prep_val.py:97`, `verify_stg2_real_geo.py:289-297`).
3. **Merge → training:** merge concatenates rows only (`:70-71`) behind a same-width assert (`:45`); trainer and holdout gate pack columns positionally — **ordering survives unchanged from builder to trained checkpoint input** (D3).
4. **Runtime:** the shipping graph still has no phoneme input (`m6_flowmatch.py:334` pre-edit), and the B-b-03 PHN1/C++ track is an independent self-describing ID space (D4).

Consequence: **every executable path uses the alphabetical order; the contract's initials-first order reaches nothing.** This upgrades ①-a's "no call site reads it" from a single-point observation to a complete producer/consumer/propagation statement.

## 5. Audit result → classification (status: ADJUDICATED 2026-10-06 — CLOSED / CLASSIFIED, historical artifact, non-authoritative)

The ruling's two categories, tested against the audit:

| category | would require | audit finding |
|:--|:--|:--|
| **"contract that must be fixed"** | a live consumer that would encode, train, gate, or ship from `idx_map` (so the 56/58 conflict can bite), or a gate asserting it | **none exists** — 0 code readers besides the closed diagnosis, 0 gates, and no producer script in any commit (B1–B2, C1–C2) |
| **"historical artifact inconsistent with the actual indexing system"** | an artifact hand-authored in a different order than the system's single authority, unreferenced by the execution chain, carrying evidence of hand-computation | **all four hold** — initials-first hand-typed table (§2), single alphabetical authority consumed end-to-end (§3.2–§4), 40 descriptive doc references only (C5), stale `n_finals: 35` field (A5) |

**Classification candidate: `historical artifact inconsistent with the actual indexing system`.** Rationale in one line: the alternative category presupposes an executable dependency, and the audit found zero in the working tree *and* in every commit that ever contained the contract.

**FORMAL RULING (2026-10-06, `docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`): classification CONFIRMED — `historical artifact inconsistent with the actual indexing system`; ①-b marked `CLOSED / CLASSIFIED — historical artifact, non-authoritative` (explicitly *not* "fixed", because no live call-chain requires repair). `idx_map` does not belong to the operational indexing authority and **cannot serve as the adjudication basis for the current runtime/training index contract.** Prohibitions in force: **do not regenerate, do not revise, do not forcibly reinstate** it as a live contract.

**Adjudication record (2026-10-06):** the principal adjudicated on this audit (ruling filed `docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`):

- **Branch taken: artifact.** Classification = historical artifact, non-authoritative; ①-b = `CLOSED / CLASSIFIED`, *not* "fixed". The must-fix branch never activates and is now affirmatively prohibited: no regeneration, no revision, no reinstatement as a live contract.
- The not-chosen branch is on record: had it been adjudicated "must-fix contract", regeneration would have required frozen-vocabulary rewrite + diff + consistency tests before any Stage-2 seam — and either branch would still have left the live index system untouched (§3–§4). The ruling adds that `idx_map` may not serve as the adjudication basis for the runtime/training index contract at all.
- Rationale on record (ruling §1): hand-authored → self-inconsistent (`n_finals ≠ 33 listed`) → 0 executable / 0 gate consumers → the actual authority is `stg2_cloud_prep.py` → encoders → identical sidecar idx → 58-slot npz / merge / trainer / gate.

`(1)-b: OPEN — audit-first → CLOSED / CLASSIFIED (historical artifact, non-authoritative), adjudicated 2026-10-06.`

## 6. Queue item: four-path `van` semantic disposition (ADJUDICATED 2026-10-06 — RULED C)

The status ruling gates the priority item (*Stage-2 → shipping runtime 断层*) on this question:

> *is `van` a genuine executable Identity, a special control token, or a token that exists only in the training input space and does not enter the phoneme runtime?*

This worksheet staged the decision and is now **adjudicated** (§6.4): candidate **C** ruled, **A rejected**, **B not approved**. Nothing in the worksheet changed anything, and the non-approvals remain binding (no `PHN_DIM` change, no renderer change, no Layer-6 threshold change, no direct move of `van` out of the SP bucket).

### 6.1 Current behavior per path (facts from ①-a, `van01_token_chain_out.json`)

| # | path | location | today's answer for `van` | implied semantic reading (today, de facto) |
|:--|:--|:--|:--|:--|
| 1 | one-hot encoders (training input) | `stg2_cloud_prep.py:78`; `data03_stg2_real_geo.py:430`; `data03_stg2_real_geo_os.py:208` | SP column 56 via silent default (enc-2 additionally mis-paired by the `ADJ-VAN01-01` zip) | "unknown → pause bucket": *no identity* |
| 2 | train-free geometry anchor | `verify_b_b04.py:83` (`"van": "e"`) | nucleus `e` | "vowel final, /e/-like": *identity exists, wrong or right* |
| 3 | real-geometry planner | `data03_stg2_real_geo.py:80` `VOWEL_LIKE` excludes `van` | skipped → REST prior, `qg=0` (115/144 REST rows) | "not a vowel": *no identity in geometry space* |
| 4 | renderer / runtime | `score_interpreter.py:49-54, :67-78` | genuine open final, openness 1.0 | "the üan final": *full identity* |

### 6.2 The three candidate semantics

**(A) Genuine executable Identity.** `van` is a real phoneme identity (the *üan* final — official-OpenCPOP, present in syllable-nucleus contexts `… y van AP`), which should behave like every other final once granted a slot.
- Under (A): path 4 is the reference behavior; path 1's SP-bucket and path 3's skip are **defects-to-align**; path 2's `e` is an approved-or-not approximation decision.
- Adopting (A) *requires* (at a later, explicitly authorized step) an identity slot — i.e. it revives option (a)/(b)/(c) of queue step 2 with `PHN_DIM` implications **that this round does not approve**.
- Evidence gap: no perceptual/labeling evidence in-house adjudicating `van` vs `e` acoustically; corpus counts (144) are too small for a data-driven merge/unmerge proof.

**(B) Special control token.** `van` is treated as a control-class symbol (like `SP`/`AP`), not an acoustic identity — e.g. its corpus role is resolved by rule rather than by identity conditioning.
- Under (B): path 1's SP-bucket is *closest* to intended; paths 2–4 are the anomalies (renderer's openness 1.0 would be over-specification).
- Adopting (B) would license a **corpus-side simplification**, but Rev 2 disposition item 1 still demands the *no-systematic-merge proof* before any remap — which the audit does not supply.
- Evidence gap: nothing in the pipeline currently *defines* `van` as control-class; this would be a new stipulation, and it conflicts with the official-OpenCPOP final status recorded in the external-knowledge audit (domain O).

**(C) Training-input-space-only.** Phoneme tokens — `van` included — exist only as Stage-2 conditioning inputs; the shipping runtime has no phoneme path (`m6_flowmatch.py:334` pre-edit), so runtime semantics are moot **until a runtime phoneme path is itself decided**.
- Under (C): the divergence among paths 1–4 is a *training-data consistency* problem (input-space truth must be single-valued for learning), while path 4's behavior is irrelevant to training and paths 2–3 matter only as targets/gates.
- Adopting (C) does **not** resolve which single value the input space should carry — it narrows the decision to "pick one encoder/geometry answer for the training tensors," i.e. it *defers* runtime identity and *localizes* the fix to corpus+geometry targets.
- Evidence gap: `ADJ-VAN01-01` shows the input space is currently not even single-valued per frame (37.51% all-zero), so (C)'s premise "input-space truth" is itself broken until that separate DR runs.

### 6.3 Decision box (for the principal)

| decision | unlocks | still locked (binding regardless) |
|:--|:--|:--|
| pick (A), (B), or (C) — or **defer** with a stated missing evidence item | queue step 2: adjudication among the three coverage options (independent slot / corpus-side remap + no-merge proof / auditable fallback) | `PHN_DIM=58` expansion, renderer modification, Layer-6 threshold adjustment, direct `van`-out-of-SP move; `ADJ-VAN01-01` stays a separate DR; ①-a stays closed |

**Evidence the decision may cite:** ①-a `van01_token_chain_out.json` (14/14), this audit `analyze_idx_map_callchain_out.json` (20/20), external-knowledge audit §VI domains O/P, disposition item 1 (three options + their proof requirements).

**Evidence that does not yet exist:** acoustic adjudication of `van`-identity vs `e`-approximation; any semantic check in the gate suite (`G1_schema` is shape/range-only — the same coverage gap that let `ADJ-VAN01-01` through).

### 6.4 Formal ruling (2026-10-06) — C adopted, A rejected, B not approved

Filed verbatim: `docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`.

**Ruled semantics: `van` = training-input-space-only token.**

| | |
|:--|:--|
| corpus / annotation token | **YES** |
| Stage-2 training input | **YES** |
| encoder input vocabulary | **YES** |
| executable phoneme Identity | **NO** |
| PHN1 runtime Identity | **NO** |
| geometry identity | **NO** |
| renderer phoneme realization | **NO** |

- **Why C (the ruling's reasoning):** not "it is in the SP bucket, so it must be SP" — the opposite: the four paths do not form a self-consistent executable identity contract (encoder SP · geometry `e` · planner REST+qg=0 · renderer openness 1.0), so those four facts *cannot jointly prove* executable phonemehood. **Renderer "knowing `van`" ≠ `van` has acquired phoneme Identity** — internal renderer token recognition must not be elevated to Identity authority.
- **A — executable Identity: REJECTED.** No complete closed loop `van → Identity → Geometry → AcousticState → Realization → renderer`; the real-geometry planner's `van → REST + qg=0` directly conflicts with executable phoneme identity.
- **B — special control token: NOT APPROVED.** Evidence only shows *different special states across paths*, not a formally defined `van = control token`; adopting B would reinterpret "current path inconsistency" as "by design".
- **Boundary condition (frozen):** the ruling does **not** delete `van`. `van` may exist in corpus / annotation / Stage-2 input vocabulary, but **until a new formal Identity registration, no runtime path may treat it as an executable phoneme identity.** The existing `van→e`, `van→REST`, and renderer recognition are **existing behaviors requiring further disposition — not new semantic definitions.**
- **Unchanged regardless:** `PHN_DIM`, the 58-slot layout, renderer, SP bucket, and all runtime contracts.
- **Semantics gate resolved:** the priority item (*Stage-2 → shipping runtime*) is no longer semantics-gated; its **contract disposition** is the designated next step (ruling §1 Next Steps).

---

## 7. Registration & limits

- Registered here: README header + doc map + decision log, external-knowledge audit §VI.7 items 2/6/7, Rev 2 disposition §3/§3.1, PROJECT_ARTIFACT_INDEX, VAN-01 report §9 pointer (①-a remains CLOSED — the pointer records queue progress, it does not reopen the diagnosis). Third ruling filed verbatim: `docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`.
- **Not** changed: any received ruling file (filed verbatim), any code/corpus/gate/threshold/contract artifact.
- Formal state tree after adjudication (as ruled, third ruling §3):

```text
VAN-01
│
├─ ①-a token-chain diagnosis
│    └─ CLOSED
│
├─ ①-b idx_map
│    └─ CLOSED / CLASSIFIED
│       historical artifact
│       non-authoritative
│
├─ four-path van semantics
│    └─ C: training-input-space-only
│
├─ Stage-2 → shipping runtime
│    └─ OPEN
│       IDENTITY-INPUT CONTRACT VIOLATION
│
└─ ADJ-VAN01-01
     └─ INITIATED
        separate DR candidate
        NOT OPEN
```

---

*Registered 2026-10-06: README decision log + doc map, external-knowledge audit §VI.7 item 2, Rev 2 disposition §3 ①-b + §3.1 row, PROJECT_ARTIFACT_INDEX. Read-only audit + decision-support worksheet; zero code/contract/gate change. Adjudicated same day by `docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`: ①-b CLOSED / CLASSIFIED (historical artifact, non-authoritative; no regeneration/revision/reinstatement), four-path semantics RULED C, next step = Stage-2→runtime contract disposition; registrations updated to the formal state.*
