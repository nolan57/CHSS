# Stage-2 → Shipping-Runtime Identity-Input Contract Disposition (ADOPTED — 2026-10-06)

> **ADOPTED BY PRINCIPAL RULING (2026-10-06)** — `docs/rulings/Principal_Ruling_Stage2_Runtime_Boundary_C1C5_Adoption_2026-10-06.md` (fourth ruling): **C1–C5 APPROVED** — elevated from proposed to adopted boundary contract (five specific confirmations: `van` input may exist in Stage-2 · shipping runtime does not automatically acquire executable Identity · Identity registration + input policy mandatory prerequisites for runtime entry · no layer may assign `van` semantics via implicit fallback · C3 effective) · **D1–D7 APPROVED AS DECISION LEDGER** — accepted as governing, but **accepting ≠ authorizing**: every D-item stays PENDING and must receive its own ruling before execution ("all pending, nothing authorized" reaffirmed) · **C3 seam @ `m6_flowmatch.py:334` CONFIRMED / HARD HOLD** (five prohibitions: temporary enablement · experiments substituted for a ruling · fallback bypass · "runtime authorized because `van` entered Stage-2 training" · treating C3 as an engineering toggle) · **next queue = D1 coverage-option adjudication (adjudication, not implementation)** · boundary conditions: semantics-C NOT reopened, ADJ-VAN01-01 stays unopened until boundary closure · **round closed, no scope expansion this round.**

**Queue position:** designated next step of the third principal ruling (`docs/rulings/Principal_Ruling_IDXMAP_Classification_and_VANSemantics_C_2026-10-06.md`, §1 Next Steps: *"What should now proceed is the contract disposition for Stage-2 → shipping runtime"*) and of the status ruling's priority item (Stage-2 → shipping runtime 断层, `IDENTITY-INPUT CONTRACT VIOLATION / OPEN`) — **executed and adopted, see banner above.**
**Nature:** **contract-level disposition — decision-support for the principal.** It proposes a boundary statement and an itemized ledger of decisions; it **makes no change** to code, corpus, gate, threshold, `PHN_DIM`, the 58-slot layout, the renderer, the SP bucket, or any runtime contract, and it **does not open** any DR. (Adoption changes *contract status* only — implementation of any D-item still requires its own ruling.)
**Evidence basis (all already committed/registered):** `van01_token_chain_out.json` (14/14) · `analyze_idx_map_callchain_out.json` (20/20) · `docs/reports/DSS_VAN01_Identity_Input_Chain_Diagnosis_2026-10-06.md` · `docs/reports/DSS_IDXMAP_Callchain_Audit_2026-10-06.md` · the four principal rulings. Repo head `d2c5342` (evidence batch; code/contract unchanged).

---

## 1. Where the boundary stands today (facts, no adjudication)

| side | what exists | file:line / evidence | status under ruling C |
|:--|:--|:--|:--|
| **training input space** | 58-slot one-hot `phn` tensor; `van` resolved to the SP column via the silent default | `stg2_cloud_prep.py:78`; `data03_stg2_real_geo.py:430`; `data03_stg2_real_geo_os.py:208` | input-space symbol: **YES** (in-vocabulary use is exactly what C permits) |
| **training target space** | train-free geometry anchor maps `van→e`; real-geometry planner skips `van` → REST prior, `qg=0` | `verify_b_b04.py:83`; `data03_stg2_real_geo.py:80` (`VOWEL_LIKE`) | **existing behaviors pending disposition** — explicitly *not* semantics (third ruling, boundary condition) |
| **training input truth** | encoder-2 frame-zip: 3,204/3,240 rows mis-paired, 37.51% frames all-zero (all in-vocab tokens affected) | `ADJ-VAN01-01`, evidence `van01_token_chain_out.json` | **held separately** — INITIATED / NOT OPEN; input truth is not even single-valued today |
| **model conditioning seam** | `m6_flowmatch.py:334` still `torch.cat([zbio, controls], dim=-1)` — no `phn_onehot` anywhere in committed conditioning | `stg2_seam_contract.json` `seam_status: REGISTERED_NOT_APPLIED` | **REGISTERED_NOT_APPLIED** — now additionally gated by the boundary condition (§2 C3, item D5) |
| **shipping runtime** | joint graph carries **no phoneme input at all**; renderer/score layer nonetheless *contains* `van` in its token tables | `m6_flowmatch.py:334`; `score_interpreter.py:49-54` (`van ∈ FINALS`), `:67-78` openness 1.0 | runtime is **vacuously compliant** with C today (no phn path to violate it); renderer recognition is an existing behavior, not Identity authority |
| **verification track** | PHN1 / B-b-03 phoneme stream + C++ consumer = independent self-describing per-file ID space | `score_interpreter.py:282-310, 524-544`; `cpp/eng_b3_main.cpp:103,341-345` | separate track; does not consume the 58-vocab and does not confer Identity |

**Reading:** under ruling C the *contract* boundary is clear-cut — training input symbols on one side, executable phoneme Identity on the other — and the runtime currently crosses no boundary because it has no phoneme path. The frozen violation (`IDENTITY-INPUT CONTRACT VIOLATION`) therefore lives on the **training side**: `van` entered 3,544 training inputs while the four paths assigned it inconsistent training-space values, and the input truth itself is corrupted by `ADJ-VAN01-01`.

## 2. Boundary contract (ADOPTED — fourth ruling, 2026-10-06)

| # | rule | rationale (ruling-grounded) | current compliance |
|:--|:--|:--|:--|
| **C1** | **Domain separation.** Phoneme tokens (58 + corpus-only tokens such as `van`) are **Stage-2 input-space symbols**. The input vocabulary, the training tensors, and the annotation corpus form one contract domain; executable phoneme Identity (PHN1 runtime identity, geometry identity, renderer realization) is a **different domain** that requires its own formal registration. | third ruling, semantics = C | **compliant** — no domain crossing exists in shipped code |
| **C2** | **Identity gate.** No runtime path may treat `van` — or any token lacking a formal Identity registration — as an executable phoneme identity. Renderer token-table recognition does **not** constitute Identity. | third ruling: *"until a new formal Identity registration is made, no runtime path may treat it as an executable phoneme identity"*; *"renderer knowing van ≠ Identity"* | **compliant at runtime today** (no phn path); binding the moment any runtime phoneme path is proposed |
| **C3** | **Seam gate (consequence of C2).** Applying the Stage-2 conditioning seam (`m6_flowmatch.py:334` → `cat([zbio, controls, phn_onehot])`) would create a model path whose inference-time input includes phoneme tokens. Under C2 that application is **preconditioned**: it requires either (i) a formal Identity registration covering every token the path can receive (including `van`), or (ii) a formally ruled input policy for unregistered tokens at that seam. | derived: seam is `REGISTERED_NOT_APPLIED`; C2 forbids silent identity treatment; the seam's own contract says "registers the permission, not an applied edit" | **not applicable yet** — seam unapplied; gate recorded so it cannot be applied later without the ruling |
| **C4** | **Existing-behavior ledger.** `van→e` (train-free anchor), `van→REST+qg=0` (planner), encoder `van→SP`, renderer `van` recognition are recorded as **existing behaviors requiring further disposition** — they are neither semantics definitions nor Identity registrations. | third ruling, boundary condition verbatim | **registered by §3 below** |
| **C5** | **Prohibitions (restated).** No `PHN_DIM` change · no 58-slot layout change · no renderer change · no SP-bucket change · no runtime-contract change · **no `idx_map` regeneration/revision/reinstatement** (it is not an adjudication basis for this or any index contract). | third ruling + ①-b ruling | **binding** |

## 3. Disposition ledger — what remains to be decided (each item ruling-gated)

| # | item | today's behavior | disposition options (none authorized now) | recommendation (adopted with the contract; each D-item still needs its own ruling) |
|:--|:--|:--|:--|:--|
| **D1** | input-space treatment of `van` frames (queue step 2's three coverage options, reframed under C) | silent SP default (encoders) | (a) independent input slot → `PHN_DIM` change: **prohibited this round**; (b) corpus-side remap → requires the no-systematic-merge proof + conflicts with "no direct move of `van` out of the SP bucket": **prohibited this round**; (c) codified auditable fallback (make the silent default explicit/auditable without moving `van`): still a code change → requires authorization | **defer to a dedicated ruling round**; keep behavior as-is under C5. When reopened, (c) is the only option compatible with C5 as written |
| **D2** | geometry train-free anchor `van→e` | nucleus `e` target generation | retain as documented target-generator behavior vs. align with whatever D1 decides | **register as existing behavior**; decide together with D1 (single decision, not two) |
| **D3** | planner `van` skip → REST, `qg=0` | no inversion window | same as D2 | **register as existing behavior**; decide together with D1 |
| **D4** | renderer `van` recognition (openness 1.0) | renderer frozen, always knew `van` | no action — renderer FROZEN (Rev 2 ruling §3) | **no action**; becomes material only when a runtime phoneme path is proposed (→ C2/C3) |
| **D5** | Stage-2 seam `m6_flowmatch.py:334` | `REGISTERED_NOT_APPLIED` | apply now / apply later / never | **do not apply** until C3's precondition (Identity registration or ruled input policy) is satisfied — this is the *new* gate the semantics ruling adds |
| **D6** | `ADJ-VAN01-01` frame-zip | INITIATED / NOT OPEN | open its own DR / keep holding | **keep holding** (third ruling: close the identity-input boundary first). Its eventual DR is a **prerequisite** for any future claim that training input truth is single-valued |
| **D7** | formal Identity registration for `van` (the only route to A, later) | does not exist | new ruling + evidence package (would also lift C2 for the registered scope) | **not started**; out of scope here |

**What this ledger deliberately does *not* do:** it does not pick D1's option (the three coverage options remain the principal's adjudication on VAN-01 evidence with the no-merge proof requirement), does not authorize any of them, and does not modify any behavior — consistent with "existing behaviors requiring further disposition, not new semantic definitions."

## 4. Verification implications (registered observations — no gate change made or requested)

1. **Coverage gap stands:** `verify_stg2_real_geo.py:91-115` G1_schema checks keys/shapes/ranges/off-final-qg only — no phoneme-semantic or frame-alignment check (why `ADJ-VAN01-01` passed). Adding such a check is **not** requested here; it belongs to the ADJ DR (ruling: coverage-gap classification).
2. **Evidence chain for this disposition:** nothing new was measured — every fact is already in committed `*_out.json` evidence (14/14 + 20/20) or in a filed ruling.
3. **Boundary-compliance spot checks (facts recorded):** seam pre-edit (`m6_flowmatch.py:334`), `idx_map` non-authoritative (①-b ruling), PHN1 track self-describing (D4 of the audit).

## 5. Decision box — RESOLVED (fourth ruling, 2026-10-06)

| # | decision asked | ruling |
|:--|:--|:--|
| 1 | **Adopt boundary contract C1–C5** (incl. the seam gate C3) | **APPROVED — ADOPTED** (with five specific confirmations, incl. "no layer may independently assign semantics to `van` via implicit fallback") |
| 2 | **Accept the disposition ledger D1–D7 as registered** (all pending, nothing authorized) | **APPROVED AS DECISION LEDGER** — accepting ≠ authorizing; each D-item remains PENDING and must receive its own ruling before execution; registered "all pending, nothing authorized" explicitly reaffirmed |
| 3 | **Confirm D5: seam stays unapplied until C3 precondition** | **CONFIRMED / HARD HOLD** — `m6_flowmatch.py:334` stays unapplied until Identity registration or a formally ruled input policy; five prohibitions binding (temporary enablement · experiments for rulings · fallback bypass · training-entry ≠ runtime authorization · C3 is not an engineering toggle) |

**After these three (now ruled):** the queue reads `①-a CLOSED · ①-b CLOSED/CLASSIFIED · four-path = C (not reopened) · Stage-2→runtime = boundary contract C1–C5 ADOPTED · D1–D7 accepted as pending ledger · C3 HARD HOLD · ADJ-VAN01-01 held (open only after boundary closure)`. Next queue item: **D1 coverage-option adjudication** — adjudication only (proof requirements and non-approvals unchanged); implementation of any option requires its own ruling.

---

*Filed 2026-10-06 as the third ruling's designated next step; **adopted the same day** by `docs/rulings/Principal_Ruling_Stage2_Runtime_Boundary_C1C5_Adoption_2026-10-06.md` (C1–C5 adopted · D1–D7 accepted as pending ledger · C3 hard hold confirmed · round closed). Registration: README line-4 chain + doc map + decision log, external-knowledge audit §VI.7 item 6, PROJECT_ARTIFACT_INDEX, VAN-01 report §9. Zero code/corpus/gate/contract change; no DR opened; adoption changes contract status only — implementation of any D-item still requires its own ruling (fourth ruling, R2/R3).*
