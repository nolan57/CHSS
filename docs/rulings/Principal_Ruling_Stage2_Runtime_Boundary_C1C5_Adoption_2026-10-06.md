# Principal Ruling — Stage-2 → Runtime Boundary: C1–C5 ADOPTED / D1–D7 ACCEPTED AS PENDING LEDGER / C3 SEAM HARD HOLD (2026-10-06)

**Received:** 2026-10-06, on the §5 decision box of `docs/reports/DSS_Stage2_Runtime_IdentityInput_Contract_Disposition_2026-10-06.md`.
**Position:** fourth ruling of the VAN-01 / ①-b / Stage-2→runtime sequence (after Rev2 execution order → VAN-01 status separation → IDXMAP classification + semantics C).
**Handling:** received authority — §1 is filed verbatim and must not be edited; §2–§4 are registration apparatus. (Paste markers "编辑" from the principal's editor were omitted; ruling text otherwise exact.)

---

## 1. Ruling (verbatim)

§5 All three rulings are approved.
No further scope expansion is needed this time. Based on the registered disposition states you provided, I issue the following formal rulings:

. Adopt C1–C5 — APPROVED
C1–C5 are approved as the boundary contract between Stage-2 and the Shipping Runtime.
Specifically confirmed:
van input may exist in Stage-2;
The shipping runtime does not automatically acquire a new executable Identity as a result;
Identity registration and an input policy are mandatory prerequisites for entering the runtime;
No layer may independently assign semantics to van via implicit fallback;
The C3 seam gate remains effective.
Therefore, C1–C5 are elevated from a proposed contract to an adopted boundary contract.

. Accept D1–D7 ledger — APPROVED AS DECISION LEDGER
D1–D7 are accepted as the governing disposition ledger for subsequent actions.
However, one semantic constraint must be made explicit:
Accepting the ledger ≠ authorizing implementation of any D-item.
In other words:

```
D1–D7
  ↓
accepted as the governing decision queue
  ↓
each item remains PENDING
  ↓
must receive its own ruling before execution
```

Thus, your registered status of "all pending, nothing authorized" remains valid and is not altered by this approval.
The next item strictly enters:
D1 coverage-option adjudication
rather than direct implementation of D1.

. Confirm C3 seam hold — CONFIRMED / HARD HOLD
It is explicitly confirmed that:
m6_flowmatch.py:334 must remain unapplied until Identity registration is completed or a formally ruled input policy is obtained.
The following are prohibited:
Temporary enablement;
Substituting experimental results for a formal ruling;
Bypassing C3 via fallback;
Assuming the runtime is authorized simply because van has entered Stage-2 training;
Treating C3 as an ordinary engineering toggle.
Therefore, C3 remains the true seam gate for this phase and continues to be held.

Post-Ruling State

```
Stage-2 → Runtime Identity/Input Boundary
│
├─ C1–C5
│    └─ ADOPTED
│
├─ D1–D7
│    └─ ACCEPTED AS PENDING LEDGER
│       └─ nothing authorized
│
├─ C3 seam @ m6_flowmatch.py:334
│    └─ HARD HOLD
│       until Identity registration
│       OR ruled input policy
│
└─ next
     └─ D1 coverage-option adjudication
          ↓
        boundary closure
          ↓
        ADJ-VAN01-01 DR
```

Two Boundary Conditions Explicitly Confirmed
First, the VAN-01 C semantic ruling is not reopened.
van = training-input-space-only continues to hold.
Therefore, this adoption of C1–C5 is not a re-discussion of A/B/C, but rather a formalization of the Stage-2/runtime boundary under the already-established C ruling.
Second, ADJ-VAN01-01 remains unopened.
Its activation conditions are now clearer:
Complete the boundary disposition first → then handle the coverage-option → only after the boundary is closed should the independent DR for the frame-zip misalignment be opened.
Thus, this round can be formally closed as:
C1–C5 adopted; D1–D7 accepted/pending; C3 seam hold confirmed; next queue item is D1.

---

## 2. Registration table (directive → authority → registered status)

| # | directive (§1) | governing artifact(s) | registered status |
|:--|:--|:--|:--|
| R1 | **C1–C5 APPROVED** — elevated from proposed to **adopted boundary contract** between Stage-2 and the shipping runtime; the five specific confirmations (van may exist in Stage-2; runtime does not automatically acquire executable Identity; Identity registration + input policy are mandatory prerequisites for runtime entry; no layer may assign `van` semantics via implicit fallback; C3 remains effective) | disposition report §2 (C1–C5) + this ruling | **ADOPTED** — was `draft (awaiting approval)` |
| R2 | **D1–D7 APPROVED AS DECISION LEDGER** — accepted as the governing disposition ledger; **accepting ≠ authorizing** — every D-item stays **PENDING** and **must receive its own ruling before execution**; the registered "all pending, nothing authorized" status is explicitly reaffirmed | disposition report §3 (D1–D7) + this ruling | **ACCEPTED — PENDING LEDGER, nothing authorized** |
| R3 | **Next item = D1 coverage-option adjudication, not implementation** | disposition report §3 D1; queue | queue head = **D1 ADJUDICATION** (adjudication work only; implementation requires its own ruling) |
| R4 | **C3 seam @ `m6_flowmatch.py:334` — CONFIRMED / HARD HOLD** until Identity registration completed **or** formally ruled input policy; five prohibitions listed (temporary enablement · substituting experiments for a ruling · fallback bypass · "runtime authorized because `van` entered Stage-2 training" · treating C3 as an engineering toggle) | disposition report §2 C3 + this ruling | **HARD HOLD** — was `seam gate (draft)` |
| R5 | **Boundary condition: VAN-01 semantics-C ruling is NOT reopened** — `van = training-input-space-only` continues to hold; adoption of C1–C5 formalizes the boundary under C, it is not a re-discussion of A/B/C | third ruling + this ruling | **carried unchanged** |
| R6 | **Boundary condition: ADJ-VAN01-01 remains unopened**; activation order now explicit: boundary disposition complete → coverage-option handled → **only after boundary closure** may the frame-zip DR be opened | third ruling + this ruling | **INITIATED / NOT OPEN — order refined** |
| R7 | **No further scope expansion this time**; round formally closed: "C1–C5 adopted; D1–D7 accepted/pending; C3 seam hold confirmed; next queue item is D1" | this ruling | **ROUND CLOSED** — registration only, no execution authorized |

## 3. Formal state tree (as ruled, §1 "Post-Ruling State")

```
Stage-2 → Runtime Identity/Input Boundary
├─ C1–C5 ................. ADOPTED (boundary contract, in force)
├─ D1–D7 ................. ACCEPTED AS PENDING LEDGER (nothing authorized;
│                          each item needs its own ruling before execution)
├─ C3 seam @ m6_flowmatch.py:334 ... HARD HOLD
│                          (until Identity registration OR ruled input policy;
│                           5 prohibitions binding)
└─ next queue ............ D1 coverage-option adjudication (adjudication, not
                           implementation)
                             ↓ boundary closure
                             ↓ ADJ-VAN01-01 DR (still unopened)

unchanged: ①-a CLOSED · ①-b CLOSED/CLASSIFIED · four-path = C (not reopened)
           severity IDENTITY-INPUT CONTRACT VIOLATION · non-approvals stand
```

## 4. Derived execution order (after this ruling)

1. **D1 coverage-option adjudication** — the three options ((a) independent input slot / (b) corpus-side remap + no-merge proof / (c) audited fallback) enter *adjudication* only; D2/D3 are decided together with D1 per the disposition ledger; **no option may be implemented without its own ruling** (R2/R3). Scope limit per R7: no expansion beyond registration this round.
2. **Boundary closure** — after D1's ruling and the ledger's pending items are dispositioned, the Stage-2→runtime identity/input boundary counts as closed (C1–C5 already in force; C3 hard hold persists).
3. **ADJ-VAN01-01 DR** — may be opened only after boundary closure (R6); it remains INITIATED / NOT OPEN.
4. **Standing prohibitions (still binding):** no `PHN_DIM` / 58-slot / renderer / SP-bucket / threshold / runtime-contract change · `idx_map` non-authoritative, no regeneration · C3 five-prohibition list · VAN-01 semantics-C not reopened.

---

*Filed 2026-10-06 as received authority (fourth ruling of this sequence). Registration targets: disposition report (header/§5/footer), README (line-4 chain, doc map, decision log), external-knowledge audit §VI.7 item 6, PROJECT_ARTIFACT_INDEX, VAN-01 report §9 queue pointer. Zero code/corpus/gate/contract change; nothing beyond registration authorized this round (R7).*
