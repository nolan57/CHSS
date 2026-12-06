# Decision Record — DSS Hypopharynx + Aperiodic Source (2026-11-02)

**Status:** IMPLEMENTED (both phases gated; owner listening pending → preset/prompt values provisional until the listen ruling)
**Parent architecture:** Route-B (B-b) phoneme → tract geometry → L3 physical vowels; KL waveguide (`tract/waveguide.py`) + LF-RD source (`tract/source_interface.lf_flow_f0t_rd`, rd=1.1 canonical, README :633).
**Preceding decisions:** DFTS phase-2 geometry modulation (README :634, default-off byte-identical precedent); Nasal Branch Sentence Extension DR 2026-10-30 (closed-port bit-exact side-branch precedent); LF-RD source promotion (README :633).
**Scope note:** C++ engine (`cpp/`, `runtime_contract.h`) is UNTOUCHED this DR — Python-first; new knobs ride renderer params/meta (the `lf_rd` pattern), so EP-13 / SourceState / runtime contract are not affected. Porting to C++ is deferred until the owner listening confirms the acoustic benefit.

## 1. What this DR decides

Three implementation-gap repairs on the synthesis chain, all opt-in / default-off:

1. **Per-cycle open-quotient aspiration gating** (`lf_flow_f0t_rd.asp_oq_mod` + shape knobs `asp_gate_peak/asp_gate_width`) — aspiration noise modulated by the within-cycle open phase instead of frame-flat.
2. **Jitter/shimmer on the RD path** (`jitter` 30 ms-MA F0 drift; `shimmer` amplitude-RATIO drift, same caliber as `lf_flow_f0t`).
3. **Hypopharynx geometry**: epilarynx tube warp (`tract.tract_geometry.epilarynx_warp`) + piriform fossa side branch (`piriform_branch_areas`, N=5, second 3-way junction in `TractWaveguide` at `piriform_idx=4`).

## 2. Frozen-contract compliance

- D6/D7 freeze = the 19-node/B-spline → GeometryAdapter → 44-seg **representation**; both geometry features are downstream-of-adapter realization warps/branches (DFTS-phase-2 precedent). `pcf1_canonical_phonemes.json` / geo-lib a44 identity vectors are NEVER rewritten.
- New knobs ride renderer params (never `SourceState`) → EP-13 untouched.
- A12 residual branch (`m6_flowmatch.py`) untouched; all perturbations live in `y_dsp`-side source/geometry.
- Bit-exactness when off, enforced by gates: Phase A G1 (source, vs in-script pre-Phase-A reference), Phase B G1 (full renderer) + G2 (closed-port, N-G1 pattern) + G6 (DFTS default-off re-run) + N-G1 (nasal re-run) + ENG-L3 8/8 (C++ mirror unaffected).

## 3. RNG convention (fitting vs rendering)

In the differentiable twin (`differentiable/diff_glottal_f0t.py`, LBFGS Sample Learner path) **jitter/shimmer are deliberately NOT implemented** — a true-random term during fitting would inject gradient noise and make fits unreproducible. They exist only in the numpy render path, always from fixed seeds (jitter_seed=130, shimmer_seed=134). The twin mirrors the OQ gate only (plain floats, not parameters; no gradient path).

## 4. Calibration (ref_fd_solver on the frozen /a/ a44; joint order fixed: epilarynx FIRST, then piriform on that geometry)

### 4.1 Aspiration gate shape — parameterized, preset pair registered

`asp_gate_peak` (bump position as OQ fraction) × `asp_gate_width` (bump width as OQ fraction), Gaussian on within-cycle phase. Registered presets: **open** = (0.5, 0.35), **closure** = (1.0, 0.15). `verify_source_aperiodic.py` G5 records both 3–8 kHz aperiodic fractions and per-cycle profiles (distinct: L1 ≥ 0.1; argmax cycle-phase 0.354 vs 0.729). **Preset choice is an owner listening decision** (Phase A samples `render_source_aperiodic/`).

### 4.2 Epilarynx — Gaussian falsified, plateau adopted

- **FALSIFIED:** a smooth (Gaussian) dip never produced a distinct epilarynx resonance — F3 merely slid down, no cluster formed.
- **ADOPTED:** abrupt plateau tube, `seg_lo=1, seg_hi=5, a_epi_cm2=0.25, ramp=1` → relative-amplification hump **+15.7 dB @ 3108 Hz, prominence +7.5 dB** (band floors 1.6–2.2k / 3.8–4.6k).
- **CRITERION FALSIFICATION (negative result kept per repo workflow):** the literal "F3–F4 and F4–F5 spacing < 600 Hz" cluster test is NOT reachable by epilarynx narrowing on the frozen /a/ — a 36+-combination sweep (tube length 3–10 segs × depth 0.15–0.4 cm² × ramp 0–2, plus pharynx-widening variants) bottoms out at ~850 Hz spacing. The gate pins the **amplification-hump criterion** (local max in [2.6, 3.4] kHz, prominence ≥ 5 dB) — the literature-standard singer's-formant observable — with the falsification recorded in `verify_hypopharynx_geometry.py` G4.
- Joint check: piriform notch on TOP of the adopted tube stays at **4783 Hz, −40 dB** (junction-impedance shift negligible).

### 4.3 Piriform — length sets position, port sets depth

N=5 segments (≈2.0 cm) → measured notch **4778–4783 Hz** (in the 4–5 kHz window; uncorrected quarter-wave 4325 Hz + port end correction). Depth scales with port area (−20/−24/−27 dB @ 0.2/0.3/0.45 cm²); position is length-set — retune length first. Adopted: `N_PIRIFORM=5, port 0.30 cm², piriform_idx=4`.

### 4.4 Measured-knob calibers

`shimmer` is an AMPLITUDE RATIO (± fraction, NOT dB) — same caliber as `lf_flow_f0t` and the R6 voice-distance evidence. Measured-vs-setting checks in `verify_source_aperiodic.py` G4 (quadrature extraction against the LF flow's intrinsic ~2.5% envelope modulation).

## 5. Gate recalibrations (evidence-based, first-run corrections)

- `verify_source_aperiodic.py` G3: raw-source H1–H2 is U-shaped in Rd (and even the certified rendered chain peaks at rd=1.1, per `lf_rd_scan_out.json`) — the gate pins **mapping invariance** (per-rd |ΔH1–H2| ≤ 1.5 dB AND offset spread ≤ 0.3 dB) instead of monotonicity; measurement uses the certified `analyze_voice_distance.h1_h2` (frame+median), since whole-signal peak-bin FFT inflates H1–H2 by >20 dB under FM smear.
- `verify_hypopharynx_geometry.py` G3: impulse-peak bound is RELATIVE (≤ 2× baseline; the unit-flow delta peaks at ~7.3e4 on the baseline lattice — absolute 1e3 was wrong). G5: baseline formant anchor is the **D-YUE-01 frozen zh oracle** (±20 Hz), not the v40_a1 INFO windows (those scope the parametric `vowel_tract_areas` geometry, not the frozen pcf1 profiles).

## 6. Gates & evidence

| Gate | Result | Evidence |
|:--|:--|:--|
| `verify_source_aperiodic.py` | 7/7 PASS | `verify_source_aperiodic_out.json` |
| `verify_hypopharynx_geometry.py` | 6/6 PASS | `verify_hypopharynx_geometry_out.json` |
| Regressions: `verify_v42_c1_joint_graph` 28/28 · `verify_p1_0_primitive_gate` 26/26 · `verify_nasal_sentence` 8/8 · `verify_dfts_geometry` PASS · `verify_v40_a1_waveguide` PASS · `verify_eng_l3_full` 8/8 | all PASS | colocated `*_out.json` |

Note: `verify_p1_0_primitive_gate.py` had a pre-existing evidence-write bug (`(OUT).write_text` on a str) fixed in passing (one line) so the regression could run.

## 7. Listening packages (owner decision pending)

**FULL-SONG blind packages** (owner ruling 2026-11-02: isolated sustained
vowels are "一串没意义的波动" — judgment requires real lyrics/melody; the
earlier sustained-vowel packages were discarded):

- `run_blind_song_pack.py` renders the yueding/012 phrase (certified
  delivery path: per-word fitted rd/asp from the G2 store + measured f0
  contour, DFTS off) once per configuration through the SAME chain —
  the only delta per item is the layer under test.
- **`blind_song/phase_a_source/`** 5 items (baseline + asp_closure /
  asp_open / jitter_shimmer / closure_js) — decides the `asp_oq_mod`
  preset and whether jitter/shimmer enter the canonical render.
- **`blind_song/phase_b_geometry/`** 4 items (baseline + epilarynx /
  piriform / both) — decides whether the geometry seams enter the
  canonical render and whether C++ porting is authorized.
- Codes are seeded-shuffled (seed in the `_key.json` only — judge
  FIRST, unblind after; sha16-verified copies; source renders +
  `render_manifest.json` under `yueding_012_render/blind_song_render/`).
- The R12-style formal promotion package is produced from the
  owner-verified candidate configuration after unblinding.

### 7.1 Unblind verdict (2026-11-02, owner sheets)

Phase A ranking **E > D > C > B > A**, all five scored IDENTICALLY
(2/3/3/2/5 — discrimination below threshold, ranking signal only):
**E = baseline wins**; every source knob ranked at-or-below baseline
(jitter+shimmer last). Second independent negative result for
source-layer knobs (after the R7/R8 rejection, README :631).
**DECISION: all Phase A knobs stay default-OFF in the canonical
render; recorded as first-class negative evidence.**

Phase B ranking **D > B > C > A**: **D = epilarynx tube is the only
item preferred over baseline** (自然度 5 — the only 5 in the sheet);
piriform alone slightly below baseline; BOTH (tube+piriform) ranked
last with the lowest cleanliness score — the branch degrades the tube
acoustically despite the joint notch landing in-window (perceptual
negative interaction).
**DECISION: adopt epilarynx only (`epilarynx_gain=1.0`) as the
candidate canonical configuration; piriform stays opt-in default-OFF
with negative evidence.**

Owner note on BOTH packages: 气泡音/压喉/夹嗓子 present in the baseline
too — a pre-existing chain-level pressed-voice property (the LF-RD
axis), not introduced by these seams. Flagged for the next workstream.

## 8. Follow-up — pressed-axis forensics (2026-11-02, evidence committed `a73ec2b`)

Owner note adjudicated by measurement (`analyze_pressed_axis.py` →
`pressed_axis_forensics_out.json`), two mechanisms on the certified
delivery chain:

- **A. Return-phase step (`a_te_step_source`):** the LF-RD return phase
  restarts at 1.0 each cycle instead of continuing downward from the
  hold-end value — a per-cycle step of 0.30–0.57 × peak (rd 0.8–2.0;
  worst at the canonical rd=1.1: step_mean/peak 0.64). Candidate
  pressed/creaky-coloration mechanism at the source layer.
- **B. Tail profiles (`b_tail_profiles`):** the render **swells into
  word-ends** (e.g. 日 +1425 dB/s, 出 +1089 dB/s tail RMS slope) where
  the real singer decays (只 −600, 出 −905 dB/s). Carrier = the FE-AE-01
  `source_gain_t` seam (trajectory meta only, no code change): a
  per-note cosine decay 1.0 → 0.40 over the last 250 ms of each nucleus
  is the registered repair candidate.

## 9. Follow-up — pressed-axis blind package (built 2026-11-02, listening PENDING)

`run_blind_pressed_pack.py` (R12 full-song protocol; committed
`a73ec2b`): 2×2 factorial on the two §8 mechanisms — **te-step repair ×
tail release** — arms p1 legacy / p2 te-fix / p3 legacy+tail /
p4 te-fix+tail, all through the certified delivery chain (G2 store
rd/asp + measured f0, DFTS off, canonical geometry, epilarynx OFF since
§7.1 made it a deferred decision). Blind-coded A–D with seeded key
(`blind_song/pressed_axis_key.json`, judge first / unblind after);
renders + manifest under `yueding_012_render/blind_pressed_render/`
(wavs local-only, deterministic re-render). **No adoption decision
before the owner listen.**

## 9. Pressed-axis follow-up: LF te-step repair + tail release (2026-11-03)

Owner delegated this round's acceptance to the new listening methodology
(full-song blind + objective battery). Verdict basis: machine-proxy
(owner may overturn by listening — R12 verdict_correction precedent).

### 9.1 Forensics (`analyze_pressed_axis.py` -> `pressed_axis_forensics_out.json`)

- **te-step confirmed**: the pre-repair `lf_flow_f0t_rd` return phase
  RESTARTED at 1.0 after the hold decayed to ~0.2 — a per-period UPWARD
  step of 0.64x peak at rd=1.1 (218/218 cycles; rd sweep 0.43..0.82) —
  a fundamental-rate broadband spike train (the code-level buzz/press
  generator).
- **Word tails inverted**: real singer decays into note ends (只 -600,
  不 -517, 出 -905 dB/s); the render SWELLS (日 +1425, 天 +729, 出
  +1089) — the 夹嗓子 temporal structure.
- **Fry excluded**: F0 never below 266 Hz voiced / 187 Hz global;
  diplophonia rate ~0 both sides; sub-band f0/2 energy ~0.2% — the
  气泡音 percept is NOT physiological fry.

### 9.2 Repair (`tract/source_interface.lf_flow_f0t_rd`)

Return phase now continues downward from the hold-end value
(u_te = exp(-(te-tp)/0.30T0)); half-cosine cycle-wrap fade over the
final 4% (removes the high-rd wrap step). Post-repair te step: -0.036
(rd=1.1, normal discretization). `te_step_legacy=True` renders the
pre-repair flow — A/B arm switch, default OFF (repaired); disposition
deferred to the owner's listening overturn right.

Gates after repair: A5 3/3 (f0 +-0.02 cent), verify_eng_f0 GLIDE PASS
(0 octave jumps on all three glides — the plosive-DR instrument
landmine did NOT trip; softening direction), C1 28/28, P1-0 26/26,
verify_source_aperiodic 7/7 (G1 reference re-based to the repaired
flow, supersession recorded). Pre-repair rd scan archived
(`lf_rd_scan_out_prerepair_archive.json`). **Re-scan complete
(2026-11-03): the post-repair rd authority is FLATTER — H1-H2
17.6-18.8 dB across rd 0.8-2.0 (pre-repair 14.2-17.75; the te spike
was itself an H2-energy source), rd=1.1 -> 18.13 (was 17.75); still
zero rd within +-1 dB of the real singer's 10.75 (consistent with the
R12 non-discriminator ruling). Canonical rd stays 1.1 (no listening
basis to move it this round).**
**G2 store thetas are nominally dated by this repair** (fit against
the pre-repair mapping; refit deferred — comb target shifts).

### 9.3 Factorial blind verdict (2x2: te-repair x tail-release)

`run_blind_pressed_pack.py` -> 4 arms (full song, certified chain);
`evaluate_pressed_arms.py` machine-proxy composite vs real.wav
(tune-loop weights + tail-slope axis):

| rank | code | arm | dH1H2 | dTilt | dHNR | dComb | dTail | dist |
|:--|:--|:--|--:|--:|--:|--:|--:|--:|
| 1 | B | legacy+tail | 0.50 | **4.06** | 1.50 | 2.20 | 55.6 | **5.648** |
| 2 | C | tefix+tail | **0.33** | 7.65 | **0.00** | **0.20** | **8.6** | 5.905 |
| 3 | A | legacy | 0.73 | 4.03 | 1.50 | 1.60 | 181 | 6.709 |
| 4 | D | tefix | 0.44 | 7.65 | 0.00 | 0.30 | 229 | 7.143 |

- **Tail-release main effect: decisive** (both tail arms lead; tail
  slope distance 181 -> 8.6/55.6).
- **te-repair improves 5/7 components** (H1-H2 CLOSER to real, HNR
  parity, comb parity 0.2, tail interaction, shimmer); loses only
  dTilt — the axis R12 proved non-discriminating (and whose residual
  gap lives in the realization layer: no radiation_diff one-octave-dark
  shelf in this chain).
- **PROVISIONALLY ADOPTED: p4 configuration** (te repair default +
  tail-release candidate via the FE-AE-01 source_gain_t seam, cosine
  1.0 -> 0.40 over the last 250 ms of each nucleus) — p3's 0.26
  composite lead is tilt-driven, recorded with the non-discriminator
  caveat.
- **GOVERNING INSTRUMENT UPGRADE (2026-11-03): the Perceptual-Gated
  protocol session `listening_sessions/pressed_axis_p1/`** (7 items =
  4 arms + hidden real-singer reference + 2 intra-session duplicates,
  LUFS -16 normalized, 0-100 continuous scales, spec
  `docs/engineering/Perceptual-Gated Synthesis Loop Technical
  Specification.md`) **supersedes the ad-hoc pack and this machine
  composite as the accept authority** — byte-identity to the p1-p4
  renders verified at build; the old pack was reblinded (its code ->
  config chain surfaced during handover). The machine-proxy result
  stands as corroborating SIGNAL evidence only; the listener verdict
  via listening_collect/analyze_listening_agreement is final. Te-step
  legacy switch disposition and the render.wav promotion follow that
  verdict, together with the deferred epilarynx decision.
