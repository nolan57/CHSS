# Principal Ruling — VAN-01 Status, Item Separation, Contract-Level Disposition (2026-10-06)

**Received:** 2026-10-06, immediately after VAN-01 execution (evidence `DSS_project/van01_token_chain_out.json` — 14/14 PASS; report `docs/reports/DSS_VAN01_Identity_Input_Chain_Diagnosis_2026-10-06.md`).
**Scope of this ruling:** status adjudication of VAN-01 and its side findings, strict item separation, and direction for the next step. The principal explicitly treats the VAN-01 outcome as **an executed fact, not a restatement of Rev 2**. This ruling authorizes **no** code, `PHN_DIM`, renderer, threshold, or mapping change.

---

## 1. Ruling (verbatim)

```text
Received. I will treat the VAN-01 outcome as an executed fact, not as a restatement of Rev 2.

My ruling is: (1)-a can be formally closed; (1)-b remains OPEN; ADJ-VAN01-01 must be
initiated as an independent item and must not be merged into the VAN-01 fix.

The Most Important Conclusion

What this has truly exposed is not van itself, but the fact that the same token does not
share a single Identity/Input contract across different paths:

                    van
                     │
        ┌────────────┼─────────────┐
        ↓            ↓             ↓
    encoder       geometry       renderer
        │            │             │
    SP bucket    skip → REST     knows van
        │            │
   unknown/      qg = 0
   silence

Stage-2 has already incorporated van into 3,544 training inputs, but these data did not
enter the shipping runtime. Therefore, the severity should be classified as:

IDENTITY-INPUT CONTRACT VIOLATION

rather than simply "adding a new OOV token."

Three Items Must Be Strictly Separated

1. VAN-01 / (1)-a: DONE

The 14/14 PASS is sufficient to close the diagnostic loop for this phase:

van = 144/144
The two annotation exports are consistent
58 frozen + van
The actual divergence points across the four paths have been located
The idx_map issue is confirmed as a latent contract conflict, not a current runtime
  call-site mismatch
Stage-2 inclusion has been verified
PHN_DIM / renderer / threshold / mapping were not touched

Therefore, (1)-a should not be reopened just to "clean it up in passing."

2. (1)-b: OPEN

The idx_map 56/58 mismatch has been confirmed, but there is currently no call site
consuming this contract mapping.

So the correct action is not to fix the mapping immediately, but to:

First complete the (1)-b call-chain audit, then decide whether it is a "contract that
must be fixed" or a "historical artifact inconsistent with the actual indexing system."

No premature conclusions should be drawn at this stage.

3. ADJ-VAN01-01: Independent DR

This item deserves separate isolation:

encoder-2 frame-zip misalignment
3,204 / 3,240 rows
37.51% frames all-zero
all in-vocab tokens affected

It is not the same failure mechanism as the van OOV issue.

What is especially important is:

It affects all in-vocab tokens.

If it is folded into VAN-01, it will contaminate VAN-01's causal boundary, and it may
become impossible to determine what exactly improved when the van identity/input fix is
applied later.

The fact that no gate captured it means it is no longer just a data bug, but a candidate
validation coverage gap issue.

I Recommend Freezing the Current State As

VAN-01
├─ (1)-a token-chain diagnosis      CLOSED / EXECUTED
│
├─ (1)-b idx_map regeneration       OPEN
│
├─ Stage-2 → runtime contract       OPEN
│
└─ ADJ-VAN01-01 frame-zip
       └─ separate DR candidate

The item most worthy of priority is actually the Stage-2 → shipping runtime 断层, because
it directly touches the production boundary of Identity Input. However, before touching
the runtime, the four-path semantics of van must first be defined consistently:

Is van a genuine executable Identity, a special control token, or a token that exists
only in the training input space and does not enter the phoneme runtime?

The current evidence is sufficient to show that the system's semantics for it are
inconsistent, but not sufficient to adjudicate its final semantics.

Therefore, I would not recommend modifying PHN_DIM, the renderer, or the threshold at this
point, nor directly moving van out of the SP bucket. The next step should be a
contract-level disposition, not a code patch.
```

---

## 2. Registration (where each directive is recorded)

| # | Directive | Status | Recorded in |
|:--|:--|:--|:--|
| 1 | **VAN-01 (1)-a token-chain diagnosis formally CLOSED** — 14/14 PASS closes the diagnostic loop for this phase; not to be reopened to "clean it up in passing" | **CLOSED / EXECUTED** | this file §1 · `docs/reports/DSS_VAN01_Identity_Input_Chain_Diagnosis_2026-10-06.md` §9 · disposition §3 · audit §VI.7 item 1 · README decision log |
| 2 | **(1)-b idx_map regeneration stays OPEN** — action = complete the **call-chain audit first**, then classify "contract that must be fixed" vs "historical artifact inconsistent with the actual indexing system"; **no premature conclusion** (56/58 mismatch + no consumer today is the confirmed fact, not a verdict) | **OPEN — audit-first, adjudicate after** | disposition §3 ①-b · audit §VI.7 item 2 · README decision log |
| 3 | **ADJ-VAN01-01 initiated as an INDEPENDENT item; must NOT be merged into the VAN-01 fix** — separate failure mechanism (frame-zip vs OOV), affects all in-vocab tokens, folding it in would contaminate VAN-01's causal boundary and destroy before/after attribution; also classified a **candidate validation coverage gap** (no gate caught it) | **INITIATED — independent item; separate DR candidate, not yet opened** | this file · disposition §3 · audit §VI.7 · README decision log · PROJECT_ARTIFACT_INDEX |
| 4 | **Severity classification frozen as `IDENTITY-INPUT CONTRACT VIOLATION`** (not "adding a new OOV token") — one token, no single Identity/Input contract across encoder / geometry / renderer paths; Stage-2 ingested it (3,544) but the data never reached the shipping runtime | **FROZEN** | this file §1 · VAN-01 report §8 · README decision log |
| 5 | **Priority item = the Stage-2 → shipping runtime 断层 (production boundary of Identity Input)** — but **gated**: before touching the runtime, the four-path semantics of `van` must be defined consistently (is `van` a genuine executable Identity, a special control token, or a training-input-space-only token?) | **OPEN — highest priority, semantics-gated** | this file · disposition §3 · audit §VI.7 |
| 6 | **Evidence shows inconsistency, not final semantics** — current evidence is sufficient to prove the semantics are inconsistent, **not** sufficient to adjudicate what `van` finally means | **REGISTERED LIMIT OF VAN-01** | VAN-01 report §9 |
| 7 | **Non-approvals restated:** no `PHN_DIM` change, no renderer change, no threshold change, **no direct move of `van` out of the SP bucket**; next step is a **contract-level disposition, not a code patch** | **BINDING** | this file · disposition §3 |

## 3. Frozen status tree (as ruled)

```text
VAN-01
├─ (1)-a token-chain diagnosis      CLOSED / EXECUTED
│
├─ (1)-b idx_map regeneration       OPEN          ← call-chain audit first, then classify
│
├─ Stage-2 → runtime contract       OPEN          ← priority item; semantics-gated
│
└─ ADJ-VAN01-01 frame-zip           OPEN          ← independent item; separate DR candidate
       └─ (validation coverage-gap candidate: no gate captured it)
```

## 4. Derived execution order (this ruling's own logic, for the queue)

1. **(1)-a CLOSED** — no work.
2. **Van four-path semantic disposition** (contract-level: Identity vs special control token vs training-input-only) — the precondition the ruling sets before any runtime touch; this is also where the coverage-scheme options (van slot / corpus-side remap with no-systematic-merge proof / auditable fallback) get adjudicated, on VAN-01 evidence.
3. **(1)-b call-chain audit** → then the must-fix-contract vs historical-artifact classification (may run in parallel with 2).
4. **Stage-2 → shipping runtime contract** work — only after 2.
5. **ADJ-VAN01-01** — independent DR lineage, started on its own; never folded into the VAN-01 fix.

---

*Filed 2026-10-06. Registration only: README decision log + doc map, disposition §3, audit §VI.7, VAN-01 report §9, PROJECT_ARTIFACT_INDEX. No code, gate, threshold, mapping, or frozen-contract change is made or authorized by this filing.*
