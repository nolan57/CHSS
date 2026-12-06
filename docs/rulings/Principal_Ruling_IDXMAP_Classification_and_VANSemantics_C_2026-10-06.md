# Principal Ruling — ①-b `idx_map` Classification + Four-Path `van` Semantics = C (2026-10-06)

**Received:** 2026-10-06, after the ①-b call-chain audit (evidence `DSS_project/analyze_idx_map_callchain_out.json` — 20/20 PASS) and the four-path semantics worksheet (`docs/reports/DSS_IDXMAP_Callchain_Audit_2026-10-06.md` §6).
**Scope of this ruling:** (1) formal classification of the `idx_map` seam-contract mapping; (2) formal adjudication of `van`'s four-path semantics (candidate C adopted, A rejected, B not approved); (3) boundary condition + next-step direction. This ruling authorizes **no** code, `PHN_DIM`, 58-slot, renderer, SP-bucket, threshold, or runtime-contract change.

---

## 1. Ruling (verbatim)

```text
Both items can now be adjudicated.

①-b: Formal Ruling
Classification = historical artifact inconsistent with the actual indexing system.
This is no longer a "candidate"-level description. The evidence from the 20/20 audit
is sufficient to support a formal classification:

contract idx_map
    ↓
hand-authored historical artifact
    ↓
self-inconsistent
 finals ≠ 33 listed
    ↓
 executable consumers
 gate consumers
    ↓
actual indexing authority is elsewhere:
stg2_cloud_prep.py
    ↓
 encoders → identical sidecar idx
    ↓
-slot NPZ / merge / trainer / gate

Therefore:
idx_map does not belong to the currently operational indexing authority and cannot
serve as the adjudication basis for the current runtime/training index contract.

The previous prohibitions remain in force: do not regenerate, do not revise, and do
not forcibly reinstate it as a live contract.

I recommend marking ①-b as:
CLOSED / CLASSIFIED — historical artifact, non-authoritative
rather than "fixed," because there is no live call-chain that actually requires repair.


Four-Path van: I Rule for C

Formal Semantics:
van = training-input-space-only token.
That is:

van
 │
 ├─ corpus / annotation token       YES
 ├─ Stage-2 training input          YES
 ├─ encoder input vocabulary        YES
 │
 ├─ executable phoneme Identity     NO
 ├─ PHN1 runtime Identity           NO
 ├─ geometry identity               NO
 └─ renderer phoneme realization    NO

The key reason is not "it is currently in the SP bucket, so it must be SP," but rather
the opposite:
The current four paths do not form a self-consistent executable identity contract.
The observed behavior is:

encoder
    van → SP bucket
geometry
    van → e   [train-free CURRENT BEHAVIOR]
real-geometry planner
    van → REST + qg=0
renderer
    recognizes van / openness=1.0

These four facts cannot jointly prove that van is an executable phoneme.
In particular:
Renderer "knowing van" ≠ van has acquired phoneme Identity.
Otherwise, internal renderer token recognition would be incorrectly elevated to
Identity authority.

Therefore, A Is Not Approved, Nor Is It Forcibly Reinterpreted as B

A — executable Identity: Rejected.
Because there is currently no complete closed loop of:

van → Identity → Geometry → AcousticState → Realization → renderer

Especially since the real-geometry planner explicitly states:
van → REST + qg=0
This directly conflicts with executable phoneme identity.

B — special control token: Also not approved as the current semantics.
Because the existing evidence only shows that it is treated as different special states
across different paths; it does not prove that the DSS architecture has formally defined:
van = control token
Classifying it as B would incorrectly reinterpret "current path inconsistency" as
"by design."

Therefore, the Formal State Should Now Be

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

One Important Boundary Condition

This ruling does not delete van.
It only stipulates that:
van may exist in the corpus / annotation / Stage-2 input vocabulary, but until a new
formal Identity registration is made, no runtime path may treat it as an executable
phoneme identity.
Therefore, the current van → e, van → REST, and the renderer's special recognition of
van should all be regarded as existing behaviors requiring further disposition, not as
new semantic definitions.
Likewise, do not modify PHN_DIM, the 58-slot layout, the renderer, the SP bucket, or
any runtime contract as a result of this ruling.

Next Steps

What should now proceed is the contract disposition for Stage-2 → shipping runtime,
rather than continuing to dwell on idx_map.
ADJ-VAN01-01 remains INITIATED / DR NOT OPEN. I do not recommend opening it now;
first close the identity-input boundary of VAN-01, otherwise the frame-zip defect can
easily become entangled with the input semantics of van later.

As for your question about submission: this batch of evidence/registration artifacts
may be submitted, but code and contract must remain strictly unchanged.
```

*Diagrams reproduced as received (editor line-wrap artifacts preserved; the `executable consumers / gate consumers` lines denote the audit's zero-consumer finding — 0 executable, 0 gate — and `-slot NPZ` denotes the 58-slot npz).*

---

## 2. Registration (where each directive is recorded)

| # | Directive | Status | Recorded in |
|:--|:--|:--|:--|
| 1 | **①-b classification = `historical artifact inconsistent with the actual indexing system`, formal (not candidate)** — `idx_map` does not belong to the operational indexing authority and **cannot serve as the adjudication basis** for the current runtime/training index contract | **CLOSED / CLASSIFIED — historical artifact, non-authoritative** (not "fixed" — no live call-chain requires repair) | this file §1 · `docs/reports/DSS_IDXMAP_Callchain_Audit_2026-10-06.md` §5 · disposition §3 ①-b + §3.1 · audit §VI.7 item 2 · README decision log |
| 2 | **Prohibitions remain in force:** do not regenerate, do not revise, do not forcibly reinstate `idx_map` as a live contract | **BINDING** | this file §1 · audit §VI.7 item 2 |
| 3 | **Four-path `van` semantics = C: training-input-space-only** — YES corpus/annotation · Stage-2 training input · encoder input vocabulary; NO executable phoneme Identity · PHN1 runtime Identity · geometry identity · renderer realization | **RULED (C adopted)** | this file §1 · audit §VI.7 item 6 · disposition §3 · VAN-01 report §9 pointer · README decision log |
| 4 | **A rejected** — no complete closed loop `van → Identity → Geometry → AcousticState → Realization → renderer`; real-geometry planner's `van → REST + qg=0` directly conflicts with executable identity; **renderer "knowing van" ≠ Identity** (renderer token recognition must not be elevated to Identity authority) | **REJECTED** | this file §1 · audit §VI.7 item 6 |
| 5 | **B not approved as current semantics** — path inconsistency is not proof of a formally defined `van = control token`; adopting B would reinterpret "current path inconsistency" as "by design" | **NOT APPROVED** | this file §1 · audit §VI.7 item 6 |
| 6 | **Boundary condition:** ruling does not delete `van`; `van` may exist in corpus / annotation / Stage-2 input vocabulary, but **until a new formal Identity registration, no runtime path may treat it as an executable phoneme identity**; existing `van→e`, `van→REST`, renderer recognition = **existing behaviors requiring further disposition, not new semantic definitions** | **FROZEN** | this file §1 · audit §VI.7 item 6 · Stage-2→runtime contract disposition |
| 7 | **Non-approvals restated:** no `PHN_DIM` change · no 58-slot layout change · no renderer change · no SP-bucket change · no runtime-contract change as a result of this ruling | **BINDING** | this file §1 |
| 8 | **Next step = contract disposition for Stage-2 → shipping runtime** (not more `idx_map` work) | **DESIGNATED NEXT** | this file §1 · disposition §3 · README decision log |
| 9 | **ADJ-VAN01-01 remains INITIATED / DR NOT OPEN — do not open now**; first close the identity-input boundary of VAN-01, otherwise the frame-zip defect can become entangled with `van`'s input semantics | **INITIATED — NOT OPEN (hold)** | this file §1 · disposition §3.1 · audit §VI.7 item 7 |
| 10 | **Submission:** this batch of evidence/registration artifacts may be submitted; code and contract must remain strictly unchanged | **AUTHORIZED (evidence batch commit only)** | this file §1 · commit note in README decision log |

## 3. Formal state tree (as ruled)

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

## 4. Derived execution order (this ruling's own logic)

1. **①-a CLOSED · ①-b CLOSED/CLASSIFIED** — no further `idx_map` work ever (prohibited, not merely deferred).
2. **Four-path semantics = C settled** — the semantics gate on the priority item is resolved.
3. **Stage-2 → shipping runtime contract disposition** — the designated next step (contract-level, under C + the boundary condition).
4. **ADJ-VAN01-01** — held INITIATED / NOT OPEN until the VAN-01 identity-input boundary is closed; never folded into the VAN-01 lineage.

---

*Filed 2026-10-06. Registration only: README header + decision log + doc map, disposition §3/§3.1, audit §VI.7 items 2/6/7, VAN-01 report §9 pointer, PROJECT_ARTIFACT_INDEX. No code, gate, threshold, mapping, `PHN_DIM`, renderer, or frozen-contract change is made or authorized by this filing.*
