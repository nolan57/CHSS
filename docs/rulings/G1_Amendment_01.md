# G1 Amendment 01 — Re-anchor H2−H1: The Structural Limit Is a Pseudo-Problem

**Status:** Amendment to `Sample_Learner_Implementation_Ruling.md`. It supersedes the
"structural limit / source-only unreachable" framing from the G1 execution report and is
meant to be read together with `Sample_Learner_Implementation_Ruling.md` and
`Sample_Learner_Risk_Review_and_Verification.md`. Owner decision recorded; no success
declaration (R-6 holds).

---

## 0. Trigger

The G1 P1/P2 run surfaced a structural finding: on the certification vocal tract the
absolute human H2−H1 anchor is unreachable by source parameters alone — the cert side
stays pinned at +13.12 dB even at the pressed corner (rd=0.8), versus the human anchor
of −2.13 dB. The owner ruled:

> Reaching the human's full harmonic richness is **not necessary**. Part of that richness
> is a non-essential, out-of-singing residual — tract idiosyncrasy, capture chain, EQ
> coloration, and moment-to-moment instability. For a normalized synthesis target this is
> effectively noise. The synthesizer delivers the **skeleton of a canonical timbre**, not a
> per-sample clone of one recording.

This reframes the prior "structural limit" from a defect to be worked around into a
**pseudo-problem**: the fit was being pushed to chase a component the architecture was
never meant to own.

---

## 1. Revised Judgment

| Item | Prior framing | Amended ruling |
|---|---|---|
| "H2−H1 unreachable on frozen geometry" | Structural limit | **Correct behavior, not a limit.** The certification tract should omit speaker-specific formant amplification. |
| Absolute H2−H1 anchor | Target to be closed | **Should never have been the target.** Re-anchoring is correction-at-source, not a compromise. |
| Option 3 — re-anchor to source-controllable relative comb | Main path with heavy prerequisite | **Main path confirmed.** Prerequisite downgraded (see §2). |
| Option 1 — DR to admit formant amplification into the fit | Default reject (clone red line) | **Rejected outright.** If the richness is non-essential, there is no reason to touch the anti-clone boundary. |
| Option 2 — ×12 richer instance set | Parallel hygiene | **Retained as hygiene only.** It treats flat-region under-convergence, unrelated to richness. |
| Source/tract decomposition prerequisite | Mandatory written evidence | **Downgraded** to a one-line target-semantics statement in the store (see §2). |
| R3 — H2−H1 drowned by main STFT | OPEN, currently unmeasurable | **Still OPEN.** Re-judge only after re-anchor restores real gradient competition among loss terms. |

---

## 2. Downgraded Prerequisite — Target-Semantics Statement (not a decomposition)

No large "human H2−H1 source/tract decomposition" project is required. Record one
statement in `sample_learner_store.json`:

> **H2−H1 fit semantics:** match the **source-controllable relative comb structure**
> (spectral-tilt shape across harmonics). Do **not** chase the absolute level, and do **not**
> chase speaker-specific formant amplification. The absolute human anchor is a reference,
> not an acceptance threshold.

This is the only artifact needed before the first re-anchored fit. No proof of
unreachability is required, because unreachability is now the expected and correct outcome.

**Red line reaffirmed (N4):** re-anchoring changes *target semantics*, never adds gain.
It is forbidden to add output gain / EQ to absorb the residual level. Realization/EQ layers
stay frozen; trainable θ remains the B1 source whitelist (airflow already exited the fit set
at 0.4; θ = {rd, aspiration}).

---

## 3. Gate State After Amendment

| Gate | State | Note |
|---|---|---|
| G0 | CLOSED IN WRITING | Unchanged (R2 initial_rd=1.1; N5 same-take provenance). |
| G1 | STILL BLOCKED | The corner-clamped degenerate fit is still not admitted to acceptance — unchanged and correct. |
| G2 / G3 | LOCKED | Run in order. |

This amendment does **not** lift the G1 block. Re-anchoring changes what the fit aims at; it
does not wave the first instance through. The first re-anchored instance must still pass
V2 (source–filter decoupling) and V3 (legal-domain acceptance) before G1 closes.

---

## 4. What This Does Not Change

- **G1 remains BLOCKED.** Re-anchor is not auto-pass; corner/degenerate fits are still rejected by N1/V3.
- **N4 upheld.** No output gain to compensate the dropped richness.
- **Option 1 stays rejected.** No DR; no per-instance vocal-tract cloning.
- **R3 stays OPEN**, bound to post-re-anchor loss competition.
- **Success is recognized only by G1/G2/G3 (R-6).** The threshold does not drop.

---

## 5. Next Action (single, minimal)

1. Write the one-line target-semantics statement into `sample_learner_store.json`.
2. Re-anchor the H2−H1 objective to relative comb structure (drop the absolute-level term).
3. Re-run the first-instance fit under the re-anchored target; multi-init convergence
   logging and per-term authority logging stay mandatory.
4. Submit the re-anchored first instance to G1 (V2 + V3) for acceptance.

---

**One-line amendment:** The unreachable human richness was never a limit to beat — the
synthesizer should not own it. Re-anchor H2−H1 to source-controllable relative structure
(one-line store statement, no decomposition), reject the formant-fit DR, keep ×12 as
hygiene, keep R3 OPEN, and G1 stays BLOCKED until a re-anchored instance clears V2/V3.

---

内容由 AI 生成
