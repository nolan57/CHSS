# Experiment log — one block per listening verdict

- **Location fixed 2026-12-14** (development charter 1.0 §4.1, §5 phase 0: "每次试听裁决记一个块 … 实验记录集中放在一个文件里，位置在 Phase 0 确定").
- **What this file is.** The forward record of every owner listening verdict and every experiment that produced one. The `DECISION_LOG` carries the *decisions* (what was adopted, what was falsified); this file carries the *blocks* — the problem, the exact stimuli, whether loudness was matched, the STOP failures and inverted SIGNAL gates, the verdict, the date and the listener. One verdict = one commit-visible JSON in `DSS_project/` **plus** one block here.
- **Judgment tier.** Under PERCEPTUAL AUTHORITY (2026-12-06) the owner's ear is the verdict. Machine instruments are diagnostic and ranking only; a machine number never overrides a verdict and a verdict never overrides a STOP gate.
- **Blinding is not required.** Labelled A/B is acceptable; a blind or forced-choice package is an option the owner may ask for, not a precondition.

## Block template

```
### R-N · <experiment id> · <question in one line>
- Date / listener:
- Decision: ACCEPT | REJECT | UNDECIDED        (verdict tier: JUDGMENT)
- Level: matched | not matched                 (playback-level claim; required)
- Loudness: normalised how / to what target
- Stimuli: evidence JSON + audio dir (git-ignored waves are reproducible by script)
- STOP gates: which ran, any failure (a STOP failure blocks regardless of the ear)
- SIGNAL gates: which inverted against the listener
- Answer (owner, verbatim where available):
- Scope / limits:
```

## Verdict index

| # | Date | Experiment | Verdict | Level | Evidence |
|:--|:--|:--|:--|:--|:--|
| R-1 | 2026-10-31 | Stop-acceptance deployment A/B + alveolar retune rescoring (30 trials) | deploy HEAD stack + alveolar retune | — (ranking signal only, 0/30 "cannot tell") | `docs/reports/` DR-2 arc; `DSS_project/` stop-acceptance evidence |
| R-2 | 2026-11-02 | Epilarynx / aperiodic-source full-song blind pack | epilarynx-only = candidate canonical (gain 1.0); source knobs falsified a second time; piriform negative | — | hypopharynx DR §8/§9 evidence |
| R-3 | 2026-12-06 | `pressed_axis_p1` 2×2 pack (te-step × tail release) | four arms indistinguishable → **axis OPEN**, nothing promoted | matched (and the instrument did not resolve a 20 dB change — see caveat) | `DSS_project/listening_sessions/pressed_axis_p1/` (`listening_collect_out.json`, `response.json`, `listening_sheet.md`) |
| R-4 | 2026-12-09 | SRC-B single-mechanism A/B on the frozen 40-item battery | **REJECT** — `LF_TEMPORAL_STRUCTURE_DEFICIT` falsified, no knob revival | not matched | `DSS_project/listening_sessions/src_b_s1_13/src_b_listening_out.json` |
| R-5 | 2026-12-12 | Vowel areas: certified vs sensitivity-retargeted (150 / 300 Hz) | **ACCEPT** — retarget is more Cantonese; 300 Hz clearer than 150 Hz (target direction only, no area function adopted) | matched | `DSS_project/audition_vowel_retarget_out.json` |
| R-6 | 2026-12-12 | Prior ladder: current / L0 free / L3 physiological @300 Hz | **ACCEPT** — "L3 and retarget almost the same; both more Cantonese than current" (plausibility costs nothing audible) | matched | `DSS_project/audition_vowel_prior_out.json` |
| R-7 | 2026-12-12 | Female L3 @0.145 m: current / L0 / L3 @300 Hz → **D-YUE-03** | **ACCEPT** — "L3 and retarget both more like a Cantonese vowel than current; for /e/ L3 is closer than retarget" | matched | `DSS_project/audition_vowel_prior_female_out.json` |
| R-8 | 2026-12-15 | Sentence A/B on the adopted voice (before / after D-YUE-03) | **MIXED** — block 1 vowels ACCEPT/matched ("L3 and adopted no difference; vowel pronunciation is clear and accurate"); block 2 sentences UNDECIDED/not matched ("before and after no difference, but sentences hard to distinguish") | mixed | `DSS_project/audition_yue_l3_female_carrier_out.json` |
| R-9 | 2026-12-15 | Eight compound finals (ei/ai/ui/aau/eoi/ou/au/iu) L0 vs L2-L3 vs current @0.145 m (static nucleus) | **MIXED / no blanket adoption** ("L0和Prior相近") — current better: ei,ai,aau; L0/Prior better: eoi,ou,au; none like it (L0/Prior relatively closer): ui; none like it: iu | mixed (per-final) | `DSS_project/analyze_finals_l3_ladder_out.json`, `DSS_project/audition_finals_l3_female_out.json` |

## Blocks

### R-1 · stop acceptance (DR-2) · does the deployed stop stack beat the previous one?
- Date / listener: 2026-10-31 / owner.
- Decision: **deploy HEAD stack + alveolar retune** (a deployment ruling, not a PASS/FAIL verdict).
- Level: declared at the session level; ratings were a ranking signal only (0/30 "cannot tell" responses, so no difference was resolved).
- Stimuli: frozen formal sets B1f / B2f (shas in the DR-2 arc) plus the alveolar retune pairs.
- STOP gates: protocol v0.2 frozen before the session; A8 band composite FAIL decomposed as stale bookkeeping (all failures flip inside the 10-27 compromise bands; genuine residue = polyu 3/6 + B3c 4/12).
- SIGNAL gates: none inverted.
- Answer: deploy; rescore 10/10 (daa1 fixed, taa1 gap narrowed).
- Scope / limits: 30 trials, single listener; the 20–30-participant formal panel remains the decisive instrument and must be rebuilt on the r2 HEAD stack. Full report: `docs/reports/` DR-2 arc.

### R-2 · source layer · does any source-layer mechanism beat the canonical source?
- Date / listener: 2026-11-02 / owner, full songs, blind.
- Decision: **epilarynx-only = candidate canonical** (`epilarynx_gain = 1.0`); aspiration/jitter/shimmer source knobs falsified a **second** time; piriform branch negative.
- Level: pack-level loudness matching recorded in the DR.
- Stimuli: hypopharynx DR §9 blind pack (builder, keys, sheets, manifests committed; waves reproducible).
- STOP gates: gates 7/7 (hypopharynx) and 6/6 (source) in the same commit; all default-off knobs byte-invariant.
- SIGNAL gates: none inverted.
- Answer: "epilarynx-only is the only Phase-B item preferred over baseline" (naturalness 5 on the sheet).
- Scope / limits: the R12-style **formal promotion package** is still outstanding; C++ port authorization follows per DR §1.

### R-3 · pressed axis · which of te-step / tail release causes the pressed percept?
- Date / listener: 2026-12-06 / owner.
- Decision: **UNDECIDED — axis OPEN.** No arm promoted, canonical unchanged.
- Level: **matched**, with a registered caveat — the same session rated a **20 dB** 1–16 kHz change as identical, so the instrument, not the arms, is the bottleneck (audibility re-analysis: te-fix arms sit 9–21 dB below legacy across 1–16 kHz; the only perceptible axis was local level).
- Stimuli: `DSS_project/listening_sessions/pressed_axis_p1/` (A–G waves, sheet, key, response).
- STOP gates: determinism / loudness registration PASS (reliability duplicate mean |Δ| 0.07).
- SIGNAL gates: **4 of 6 invert against the listener** (pressed fn=4, breathiness fn=4, tail fp=4, coda fp=4) — recorded, not used to argue the outcome.
- Answer: the four arms tie on 5/7 dimensions and the ranking contradicts its own scores.
- Scope / limits: the pressed percept survives both the te-step repair and the tail release, so its cause is neither. Not a code task until a hypothesis is registered (no source-side compensation per DR-2 §1; no stacking).

### R-4 · SRC-202-12 Phase 1 (SRC-B) · does per-cycle closure/energy envelope improve the frozen battery?
- Date / listener: 2026-12-09 / owner.
- Decision: **REJECT** — first-class negative result. `LF_TEMPORAL_STRUCTURE_DEFICIT` falsified; no wiring, no knob revival.
- Level: **not matched** (S1.1b calibration optional under PERCEPTUAL AUTHORITY, not run).
- Loudness: loudness-normalised with peak guard per the DR; the ~40 dB SPL caveat is registered in the verdict record.
- Stimuli: blinded 11-pair A/B, `listening_sessions/src_b_s1_13/` (final seed 20262510; manifest, key, sheet, `response.json`).
- STOP gates: G-SRC-1a/1b (solver picks identical, d_id 0), G-SRC-1c flagged 6/40 for attribution, determinism PASS.
- SIGNAL gates: none inverted — G-SRC-2 PASS and G-SRC-10/11 aligned with REJECT.
- Answer: 11/11 pairs identical (preference = same on all 11; mean delta B−A 0/0/0).
- Scope / limits: **battery-domain correction (2026-12-10)** — the Phase-B battery is final-vowel nuclei only (450 ms, 60 ms transitions, constant F0 385 Hz, no onset/coda), so the lyric was unidentifiable by construction for *any* renderer. The A/B negative stands (both arms share the domain); "the renderer cannot produce intelligible sequences" was never measured.

### R-5 · vowel target direction · do PolyU anchors beat the certified zh targets?
- Date / listener: 2026-12-12 / owner.
- Decision: **ACCEPT** — the target **direction** is perceptual (the PolyU male anchors are a valid vowel-layer goal). **No area function adopted**: the retargeted tracts are one member of a 41-dim null-space family with max/min 17–25.
- Level: matched.
- Loudness: shared gain across arms; A/B plus ABAB alternation files in the package.
- Stimuli: `audition/retarget_2026-12-12/` (git-ignored, re-renderable), `audition_vowel_retarget_out.json`. Same production runtime, same `build_sentence`, same F0/envelope; only the process-local `_a44_cache` differs. Instrument check: rendered band **change** tracks the FDTD transfer change at r = 0.748–0.977, 10/10.
- STOP gates: pcf1 / engine / `kl_renderer.py` / golden untouched by construction.
- SIGNAL gates: none inverted.
- Answer: "retarget sounds more like a Cantonese vowel than current; 300 Hz is clearer than 150 Hz."
- Scope / limits: canonical register is ~340 Hz ⇒ future vowel auditions default to **300 Hz**.

### R-6 · physiological prior ladder · what does plausibility cost at the ear?
- Date / listener: 2026-12-12 / owner.
- Decision: **ACCEPT** — plausibility is inaudible (`level: matched`); L3 becomes a candidate geometry, not yet adopted.
- Level: matched.
- Loudness: shared gain; three arms × two registers, 30 waves + `listen.html`.
- Stimuli: `audition/prior_2026-12-12/` (git-ignored), `audition_vowel_prior_out.json`, F0 300 Hz.
- STOP gates: none touched (in-process `_a44_cache` override only).
- SIGNAL gates: none inverted.
- Answer: "L3 and retarget are almost the same, both more Cantonese than current."
- Scope / limits: the package was built on the first-pass (6-step) L3 tracts; the convergence-corrected L3 differs by ≤14.0 Hz (a F3), ≤2 Hz elsewhere — the JSON keeps the tracts that were actually heard and the verdict is not re-opened. Prior vs retarget 0.66–2.85 dB; prior vs current 6.1–18.3 dB.

### R-7 · female default voice · is the female L3 tract the better Cantonese voice at 0.145 m?
- Date / listener: 2026-12-12 / owner.
- Decision: **ACCEPT → adopted (D-YUE-03).** `pcf1_yue_l3_female.json` is the canonical voice of the sentence path; `/e/` is adopted as L3 too.
- Level: matched.
- Loudness: shared gain; three arms (current / L0 / L3) at F0 300 Hz, 0.145 m.
- Stimuli: `audition/prior_female_2026-12-12/` (git-ignored), `audition_vowel_prior_female_out.json`. The adoption record `adopt_l3_female_carriers.py` refuses to write without this verdict, and hashes the file it read.
- STOP gates: none touched by the audition; the adoption then re-blessed the golden (`29ca16351a9506c0` → `df02d6d4485a6872`) as an intended change and passed smoke 8/8, contract 7/7, golden, `verify_yue_l3_female_carriers` 10/10, nasal 8/8, `verify_yue_p1` 12/12, P1-0 26/26, certified realization set 8/8.
- SIGNAL gates: none inverted.
- Answer (verbatim): 「L3和retarget都比current更像，L3和retarget几乎一样，但/e/的发音，L3比retarget更像」.
- Scope / limits: what was heard are the 44-segment L3 tracts; what ships are their 19-node carriers, 0.03–0.40 dB and ≤10 Hz away (inside the band the owner called "几乎一样"). Registered gaps (at the time): eight finals unheard at 0.145 m, `/a/` `/e/` 105/149 Hz off their female anchors, no sentence heard on the new voice yet (R-8 below closes the sentence question).

### R-8 · adopted voice at sentence level (D-YUE-03 carrier) · first sentence listen
- Date / listener: 2026-12-15 / owner.
- Question: does the adopted 19-node carrier sound like the L3 that was accepted, per vowel; and does a whole sentence built on it hold up against the voice before the adoption?
- Stimuli: `DSS_project/audition_yue_l3_female_carrier_out.json` → `audition/prior_female_2026-12-12/adopted/` (block 1 per-vowel heard/adopted/ABAB; block 2 golden + smoke sentences, before/after/ABAB).
- Block 1 (vowels, heard L3 vs adopted 19-node): **ACCEPT, level `matched`.** Answer (verbatim): "L3和adopted没有差别，元音发声清晰准确". Confirms the 19-node projection is perceptually transparent (consistent with the 0.03–0.40 dB / ≤10 Hz distance).
- Block 2 (sentences, before vs after D-YUE-03): **UNDECIDED, level `not matched`.** Answer (verbatim): "before和after没有差别，但句子难以辨别". No regression from the D-YUE-03 voice change; but sentence intelligibility is not established by this listen (a ceiling/clarity problem, not a before/after difference).
- Scope / limits: block 2 is the first sentence-level listen on the new voice; `ei` / `ou` in the golden sentence are zh profiles at 0.145 m and were never heard at that length. The "no difference" on block 2 means the D-YUE-03 carrier did not harm sentences, not that sentences are good.

### R-9 · eight compound finals at 0.145 m (static nucleus) — MIXED, no blanket adoption
- Date / listener: 2026-12-15 / owner.
- Question: for each of `ei ai ui aau eoi ou au iu`, does the plausible L2/L3 refit at 0.145 m sound as much like the Cantonese final as the unconstrained L0, and more than the shipped zh profile (solved at 0.175 m)?
- Evidence: `DSS_project/analyze_finals_l3_ladder_out.json` + `DSS_project/audition_finals_l3_female_out.json` → `DSS_project/audition/finals_female_2026-12-14/` (48 wavs, static nucleus token, 300 Hz, three arms current/L0/prior). L0 and L3 both converge for all 8 (max|delta| L3 0.3–3.4 Hz); 19-node projection of L3 stays within 1% of target for all 8 (max|delta| 1.8–9.7 Hz, worst aau F3 -9.7 Hz, proj ratio 1.041–1.196). Evidence only.
- Verdict (verbatim): "L0和Prior相近，1、current更像；2、current更像；3、都不像，L0/Prior比current相对更像；4、current更像；5、L0/Prior更像；6、L0/Prior更像；7、L0/Prior更像；8、都不像".
- Per-final (1=ei,2=ai,3=ui,4=aau,5=eoi,6=ou,7=au,8=iu): current better = `ei, ai, aau`; L0/Prior better = `eoi, ou, au`; none like it (L0/Prior relatively closer than current) = `ui`; none like it = `iu`. L0 and Prior perceived similar overall.
- Decision consequence: **no adoption, no carrier/pcf1 change.** The result splits by final (not a uniform "refit helps" or "current wins"), and two finals (`ui, iu`) are rejected in all arms. Because the stimuli are static-nucleus approximations of compound/diphthong finals (and SITE was empty, so L2/L3 = same prior set), this does NOT falsify the L3 method; it shows this static-nucleus @0.145 m refit is not a safe blanket carrier source for these finals. Next step requires a per-final decision (keep current vs. a dynamic/trajectory treatment vs. rework `ui/iu`) — not a bulk adopt.
- Scope / limits: static nucleus only, no onset/coda/tone glide, no sentence context; `ei/ou` appear in the golden sentence but this was isolated-token evidence.


### R-10 · eight compound finals C1 dynamic trajectory (0.145 m) — ACCEPT/matched (blanket, per owner)
- Date / listener: 2026-12-16 / owner.
- Question: does a declared two-anchor dynamic geometry trajectory (C1) sound more like the Cantonese final than the static controls, under matched length/F0/gain/duration?
- Evidence: `DSS_project/audition_compound_final_trajectory_out.json` + `DSS_project/audition/compound_finals_trajectory_2026-12-16/` (listen.html, 56 wavs; 8 finals x 4 arms current/l0_static/l3_static/c1_diph + ABAB, 0.145 m, 300 Hz, 240 ms). Pre-registered anchors (DR `docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md`): ei=e->i, ai=a->i, au=a->u, ou=o->u, iu=i->u, ui=u->i (linear), aau=a->u hold_glide 55%, eoi=eoi_l3_static->0.5*i_L3+0.5*u_L3 (proxy, declared). No pcf1/carrier/golden/runtime change in evidence pass.
- Verdict (verbatim): "所有C1发音最像最准！"
- Decision consequence: **ACCEPT (blanket, per-final all C1).** Owner judged all 8 C1 arms most like/most accurate. This supersedes R-9's static-nucleus split for these finals by method change (dynamic trajectory). Adoption is a named canonical runtime/golden change (compound finals rendered as declared C1 trajectories in sentence path) — recorded as intended sound change; golden re-blessed only for that named change. `eoi` proxy endpoint accepted as heard (declared, non-tuned); `aau` hold_glide 55% accepted as declared.
- Scope / limits: isolated-token 240 ms evidence (no sentence context/onset-coda coarticulation beyond render path). Runtime adoption generalizes the same declared anchors to sentence-path vowel portions; sentence-level intelligibility remains the separate open issue (R-8 C-01).
- Adoption / gates (2026-12-16): owner ACCEPT recorded in `audition_compound_final_trajectory_out.json` (`owner_verdict`); C1 wired into `render_sentence_runtime.py` (parametric + template paths); golden re-blessed `df02d6d4485a6872` → `1efb985abe9a6de8af6b85be7299c8ec81203c4ec301c116dfb018dea283b80a` as a named sound change. Smoke 8/8, contract 7/7, golden PASS, `verify_yue_l3_female_carriers` 10/10, `verify_c1_compound_finals` 11/11 (anchor freeze). Decision log 2026-12-16.
## Maintenance

Append a block when a verdict arrives; add the index row in the same commit. Do not edit an existing block to match a later reading — a re-listen is a new block (R-N+1) that cites the old one, exactly as the Sample Learner ruling's method rule M1 requires.
