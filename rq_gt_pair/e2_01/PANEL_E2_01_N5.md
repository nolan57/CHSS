# E2-01 N≥5 Panel — Listener Instructions (listeners 002–005)

**Why:** the E2-01 synthesis verdict (E2-B PRIMARY + C-1) is single-listener (001) **directional** evidence. The DR §10 lists *cross-listener consistency* as one of the six synthesis factors; the E1/E2 checklist pins **N ≥ 5 = exploratory lower bound, never absence proof**. This panel upgrades the /di/ direction and supplies the cross-listener factor for the E2-1 follow-up.

**Scope discipline:** identical stimuli, identical sheet, identical instructions as listener 001. Nothing changes except the listener. No re-building, no re-randomization (seed 20261009 fixed; orders are in the keys, listener-blinded).

## Procedure (per listener, ~15 min, headphones, quiet room)

1. Open `rq_gt_pair/e2_01/g1c_e2_01.html` (same file for every listener — do NOT edit it).
2. Read the on-sheet instructions. Two blocks, strictly separate:
   - **Block R (Local A/B):** *"Focus only on the clarity and identity of the target /di/ (or /da/). Which token is clearer or more aligned with the target regarding the target syllable/phoneme identity? Do not judge the overall sentence unless it prevents you from hearing the target."* Forced choice token 1 / token 2.
   - **Block X (ABX):** *"Does X sound more like A or B?"* Forced choice A / B.
3. Answer **all 40 trials**. No pauses mid-block required; no time limit. Do not revisit earlier answers after moving on (first answer stands).
4. **Export (in-page, owner directive 2026-10-13):** scroll to the bottom of the sheet and click **Export results (JSON)**. When prompted, enter your listener ID (002–005). The browser downloads `e2_01_answers.json`; the sheet footer shows `saved … (N/40)` (an alert lists any unanswered trials — you may answer them and export again while the page stays open). The export embeds the sheet's question-content sha (`85E574D664CE8BB4`) automatically — it attests you used this sheet.
   **Fallback** (if the button/download is blocked): paste `extract_answers_snippet.js` into the browser console on the OPEN sheet page, set `listener: "00N"` first, keep `answered_sheet_sha16` unchanged. Both routes produce the identical JSON schema.
5. Save the downloaded `e2_01_answers.json` to `rq_gt_pair/e2_01/00N/e2_01_answers.json` (create the directory if absent).
6. Attestation: reply to the owner with a one-line statement — listener ID, date, headphones used, no interruptions. The JSON `attested` flag is not self-certifying without this.

## Frozen rules (inherited from the E2-01 DR; violations invalidate the session, which is then reported — never repaired)

- **No identity-classification catches exist** — sentinels (4, grossly degraded tokens in Block R) are attention-only; expected: intact token preferred.
- No post-hoc exclusion of any trial or listener.
- Do not discuss the experiment's purpose or stimuli with other listeners before your session.
- Renderer / thresholds / standing freezes are untouched by this panel; a listener session is diagnostic data, never a gate input on its own.

## Scoring (after each session)

```
python -X utf8 score_e2_01.py --answers rq_gt_pair/e2_01/00N/e2_01_answers.json
```

The scorer is listener-agnostic (`--answers` path); it writes `score_e2_01_out.json` — **rename the output per listener** (e.g. `score_e2_01_out_00N.json`) so sessions never overwrite each other. Cross-listener synthesis (six-factor, §10) is performed only when all four sessions (002–005) are scored; the single-listener 001 verdict is not retro-modified by individual sessions — synthesis is a separate registered step.

## Status

| Listener | Answers | Scored |
|:--|:--|:--|
| 001 | ✅ `001/e2_01_answers.json` | ✅ `score_e2_01_out.json` (E2-B PRIMARY + C-1) |
| 002 | ⬜ pending | ⬜ |
| 003 | ⬜ pending | ⬜ |
| 004 | ⬜ pending | ⬜ |
| 005 | ⬜ pending | ⬜ |
