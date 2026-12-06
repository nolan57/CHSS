# DSS E1/E2 — Execution Checklist v2 (tester-facing)

**Date:** 2026-10-08 · **Status:** GOVERNING (per Revised Guidance v2 §36-B)
**Normative source:** `docs/design/DSS_E1E2_Normative_Design_Record.md` (principles, decision logic, forbidden interpretations)
**Guidance:** `docs/reviews/DSS_E1E2_Perceptual_Evaluation_Revised_Guidance_v2.md`
**Conventions:** ⬜ pending · ✅ done · 🔶 in progress / routed · 🚫 by-ruling closed. Evidence JSON next to every script; pre-registration BEFORE any stimulus; no post-hoc substitution (under-filled cell = `GATE_FAIL`, stop).

---

## The 9 steps (strict order)

- ✅ **1. R1 selection** — known-residual = ≥1 literal `d`+`i` adjacency; frame `data02_out ∪ data02_out_ext`; 15 targets (5+5+5; 2 word + 2 phrase + 1 sentence per category); deterministic, no substitution. *Done (E2E-01 build; Amendments 1–2 + A2.3/A2.4 audited in the E2E-01 DR).*
- ✅ **2. G2** — builder `f0=200` render SHA-16-identical to `render_transition_16k` on 3 probes. *Done 3/3 (stimulus-integrity gate; G2 FAIL ≠ perceptual FAIL).*
- ✅ **3. Stimulus construction** — frozen B-b utterance chain (score_interpreter → schedule_19 → up44/GeometryAdapter 19→44 → render_transition_16k family); F0 = `note_midi→Hz` as f0 argument only; natural reference same-singer, 16 kHz, bandwidth parity, RMS match. *Done (55 wavs).*
- ✅ **4. Machine validation** — G1/G3/G4/G5. *Done all GREEN.*
- ✅ **5. E1 sentence listening** — Q1 reference similarity + Q2 naturalness/acceptability (two independent metrics); sentinels = attention only (identity catches forbidden). *Done (listener 001; 25/25; sentinels 3/3).*
- ✅ **6. Floor/ceiling check (measurement adequacy)** — **FAILED-adequacy: clear floor effect** (Q2 = 1.0 on all 12 non-sentinel DSS arms; usable rating range = 1 point) ⇒ **task resolution inadequate** (NOT "residual absent", NOT "residual severe").
- ✅ **7. Case A/B/C** — **Case C** (`E2E1_CASE_C` = sentence-level task unable to differentiate; floor-limited / locally inconclusive). Case A not triggered; Case B not the outcome.
- ✅ **8-scored** — **E2-01 SYNTHESIS VERDICT (2026-10-08, listener 001, directional): E2-B PRIMARY + SUB-FINDING C-1.** Session VALID (40/40, attested, sentinels 3/4). **ABX:** DSS `/di/` token **12/12 correct in both frame origins** (Wilson [0.757, 1.0]) — no stable identity residual of the /di/ token demonstrated; A/B natural preferred 6/6 `/di/`. **Route: /di/ residual branch STOPS.** **C-1 RECLASSIFIED by DR Amendment 1 (re-listening):** the counterpart pattern is better explained by **prosodic template-matching** (X shares its source frame's contour with one anchor) than identity assimilation → **measurement-validity review** (contour-matched retest), **not** product-relevance adjudication. Frozen rule: *"C-1 currently demonstrates ABX discriminability, but does not yet demonstrate phoneme-level contextual assimilation."*
- ⬜ **9. Perturbation — ONLY with a stable local residual** — conditional; not opened yet.

## 8. Local A/B + ABX (current work — pre-registration DR required first)

**Purpose (phoneme level only):** determine whether `/di/` and `/da/` show a reproducible phoneme-level perceptual residual. Never ask "which sentence is more natural" here.

| Block | Design | Measures |
|:--|:--|:--|
| **Local A/B** | preceding context → target `/di/` or `/da/` → following context (minimal necessary context; NOT an extremely short cut). Controls: singer/timbre · melody · F0 framework · surrounding phonemes · duration · energy · context · recording conditions | which realization is clearer / easier to hear |
| **ABX** | A = controlled `/di/` · B = controlled `/da/` · X = test token; "Does X sound more like A or B?" | phoneme discriminability (not preference) |

- Listener instruction (A/B): *"Focus only on the clarity and identity of the target /di/ or /da/. Do not judge the overall sentence unless it prevents you from hearing the target."*
- Validity: completeness · attestation · sentinels (attention only; **no identity-classification catches**).
- Outcomes: (1) A/B preference + ABX normal ⇒ *quality difference, not identity confusion*; (2) ABX biased to wrong category ⇒ *stronger identity-residual evidence*; (3) neither stable ⇒ *residual not established → stop the residual branch*.
- Disagreement rule: record as *"preference without demonstrated identity confusion"* / *"identity residual without strong quality preference"*; escalate to a strong residual only when **both + replication** support it.
- **Stable-residual synthesis (no single p/d gate):** direction consistency · above-chance discrimination · effect magnitude · CI · cross-listener consistency · replication.
- Listeners: N ≥ 5 = **exploratory lower bound**, never absence proof.

🔶 **E2-1:** Local A/B + ABX pre-registration DR — **REGISTERED 2026-10-13** (`docs/design/DSS_E2-1_Local_Da_Verification_DR_2026-10-13.md`; owner directive order item 5; pool feasibility audited first — `analyze_e2_1_pool_audit_out.json`: T1 identical-melody anchor pairs = 0 ⇒ third-span X design adopted to neutralize the C-1 prosodic confound per A1.3; renderer FROZEN). **Build READY_TO_LISTEN 2026-10-13 (`7c2e642`):** `build_e2_1_gate.py` → `build_e2_1_gate_out.json` G1–G5 all green (G1 third-span rule conformance 4/4 quads; G2 12/12 byte-parity probes; G3/G4 provenance+structure; G5 per **DR Amendment 1** — run-1 G5 FAIL at the inherited ±0.5 dB post-fade band preserved as `build_e2_1_gate_out_r0_fail.json`, cause = frozen 35 ms release fade × back-loaded token energy, recalibrated pre-listening with NEW within-trial spread ≤ 0.9 dB control, peak ≤ 0.95 unchanged; §3 "100 ms fades" citation corrected to 35 ms). Package `rq_gt_pair/e2_1/` (24 trials = 8 R + 16 X, 64 wavs, sheet `g1c_e2_1.html` with built-in **Export results (JSON)** button per owner directive 2026-10-13 — in-page export primary, `extract_answers_snippet.js` fallback, identical schema, zero gate modification via leak-scan-safe construction + two-pass sheet sha). Next was listening → scoring. **SCORED 2026-10-13 (`4a57cbe`):** `score_e2_1.py` → `score_e2_1_out.json` — session 001 **valid** (24/24, attested, sentinels 3/4, sheet-sha coherent); readouts: R natural /da/ preferred 3/4 · **x_da 5/8 toward A (acc 0.375, Wilson95 [0.137, 0.694] — CI includes chance, single-listener directional)** · **x_di control 8/8 (power proven)** · repeat agreement 0.875. **Descriptive candidate `E2-C_IDENTITY_RESIDUAL`** → per §9/§11: enter **product-relevance adjudication (owner)**; candidate ≠ verdict (§10 synthesis; cross-listener factor needs panel 002–005). C-1 survived A1.3 controls (not closed as artifact under this reading); E2-01 E2-B untouched (§12.7). **Audit `1d791c1`:** presented DSS tokens carry ~13–16 dB HNR deficit / ~100× flatness / ~40× HF share vs natural (noise IN the render, presentation symmetric) — owner "听不清" reading measured; BUT /da/-specific deficit NOT established (arm deltas mixed/mild) and x_di control's effective stimulus base = **2 unique contents** (pairs 2/3/4 byte-identical = corpus duplicates, cf. X3 295). **E2-2 design requirements:** content-level span dedup + direction-balanced controls (correct=A confound) + noise-source isolation (LF glottal vs waveguide vs radiation, HF-share scored).

## 9. Standing prohibitions (unchanged)

Renderer FROZEN (no change for JUI/DVI/E1-floor) · no D8/D9/D10 · D1–D7 terminal · no local optimization for JUI 3/4→4/4 · no new renderer/acoustic correction/neural component in builders · no results without committed evidence.

## Current status snapshot

| Item | State |
|:--|:--|
| E1 sentence test | floor-limited / locally inconclusive (`E2E1_CASE_C`) |
| `/di/` residual | unresolved (exploratory reproducible evidence retained) |
| E2B-1 boundary terms | **STOP-PASS 2026-10-13 (`2e71aa1`)** — damping/radiation scans bounded+repeatable, V-shaped LSD; NOT the collapse lever; E2-2/E2-3 stay unpinned |
| `/da/` comparison | **SCORED 2026-10-13 (`4a57cbe`)** — descriptive candidate `E2-C_IDENTITY_RESIDUAL`, single-listener directional (x_da 3/8 → 5/8 toward A; x_di control 8/8); next = owner product-relevance adjudication + E2-2 design (content dedup · direction-balanced controls · noise-source isolation); acoustic audit `1d791c1` confirms render-wide noise |
| Perturbation ladder | conditional (after stable residual) |
| Neural Renderer | not implemented |
