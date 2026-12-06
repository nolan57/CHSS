# DSS V4.2-B-b-03 — Phoneme-Track DSS1/C++ Causality Chain Report

**Component:** Route B-b Phase-B2 gate — score IR → phoneme timeline → DSS1/PHN1 stream → C++ `FrameStreamVoice` consumer end-to-end (checklist §3.5, Decision Record rev 2.10 §6).
**Date:** 2026-09-20 · **Evidence:** `DSS_project/b_b03_out.json` · script `verify_b_b03.py` (≤ 1 s CPU per case) · per-case C++ gate JSON `DSS_project/b3_out/{opencpop,synth}_gate.json` + binary artifacts `b3_out/`.
**Verdict:** **PASS 2/2 cases × 16 gates each.** The engineering causality chain — a score's phonemes reaching the physical L3 render through the real 100-fps binary stream and a C++ consumer — is proven **without any trained models**. Proceed to phase B3 (B-b-04 learned phoneme→geometry core).

## 1. Design: a trained-free phoneme-aware decode path through the real stream

The chain the gate must prove is exactly what B-b-04 will load onto: a phoneme-aware front end feeding the layer output contract, verified at the binary transport and C++-consumer level. Nothing in the path may depend on trained weights, so a PASS here isolates transport/causality correctness from any future model quality:

```
score IR  →  6D control        ──▶ DSS1 binary (magic "DSS1" + <3i [T,6,100] + T·6 doubles)
           →  phoneme timeline ──▶ PHN1 binary (magic "PHN1" + <2i [T,100] + T·<i4 codes + token table)
                                     │
                                     ▼
                      eng_b3_p.exe (phnstream <frames.bin> <phn.bin> <assets> <out.json>)
                         DirectMap.frames.X → L3 waveguide → FrameStreamVoice (VTF)
                                     │
                                     ▼
                  render_with/render_without/render_reference .bin → Python gates → JSON
```

- **6D control stream (DSS1)** = rule-based `build_expression` (CGA-free deterministic math; no torch, no trained L1/L2). T padded to a 100-frame multiple exactly as production DSS1 does (411 → 500; 241 → 300); the pad repeats the last 6D row.
- **Phoneme track (PHN1)** = T frame-aligned dot-level codes + a token table. OpenCPOP case uses the annotation's **ground-truth per-phoneme timing** (`phn_*` fields, 15 syllables / 26 segments incl. `SP`/`AP`); synth case exercises the **syllable-derived fallback** timeline (4 syllables / 7 segs). Padding repeats the last token (mirrors the DSS1 6D pad) so k-alignment is 1:1 across the whole padded stream.
- **C++ consumer** = `eng_b3_p.exe` links L3 waveguide + DirectMap + `FrameStreamVoice` only — **no ONNX Runtime**, so the gate has no NN in the loop. It also emits `phn_decode.bin` (raw decoded codes), `phn_tokens.txt`, and `phn_timeline.txt` (per-window run-length summaries) as transport-level cross-checks.
- **Re-duplication:** `verify_b_b03.py` re-derives the expected frame-aligned ID array from the phoneme segments independently of the files, and compares C++ decode/timeline artifacts against the Python export.

**Gates.** Python side A1–A7: A1 DSS1 6D contract unchanged · A2 PHN1 export byte-deterministic · A3 frame-aligned phoneme IDs (δ = 0 vs independent recompute) · A3b ids within token-slot range · A5 C++ decode == Python export · A6 timeline runs tile windows · A7 render-with/render-without == reference. C++ side G1–G6: G1 PHN1 contract parse + deterministic · G1b codes in range · G2 runs tile every 100-frame window · **G3 stream (FrameStreamVoice) vs offline frame-ZOH reference bit-identical** · **G4 with/without-phn renders bit-identical (6D backward compat)** · G5 two full with-phn runs SHA-identical · **G6 steady-state zero heap alloc** · G3z render finite + bounded.

## 2. Results — 2/2 cases PASS, all 16 gates each

### OpenCPOP case (annotation timing)

| key | value |
| :-- | :-- |
| T_real / T_padded | 411 / 500 (pad → 100-frame windows) |
| windows / n16 / nlat | 5 / 80,000 / 432,455 |
| phn tokens (21) | `y v l in sh i e SP t ian k ong AP h ui d g eng j iang iu` |
| PHN1 sha16 | `1eff3edde4d5b7d7` (deterministic export) |
| render sha (no-phn / with-phn) | `057b89ced2299d5a` / `057b89ced2299d5a` (identical → G4) |
| render max \|p\| / finite | 3.0785 / true |
| alloc delta (steady state) | 0 |

### Synth case (syllable fallback timing)

| key | value |
| :-- | :-- |
| T_real / T_padded | 241 / 300 |
| windows / n16 / nlat | 3 / 48,000 / 259,473 |
| phn tokens (8) | `SP y i zh en AP g uang` |
| PHN1 sha16 | `7a48d56254498d0b` |
| render sha (no-phn / with-phn) | `34946a11e4104d62` / `34946a11e4104d62` (identical → G4) |
| render max \|p\| / finite | 2.9953 / true |
| alloc delta (steady state) | 0 |

Both cases: **G3 stream-vs-offline bit-identical** (FrameStreamVoice through the real 100-fps DSS1 stream reproduces the offline frame-ZOH reference byte-for-byte — re-certs the CTRL-04 P2 parity on the production stream format), **G5 two full with-phn run SHAs identical** (A17 determinism), **G6 alloc delta = 0** after warmup (steady-state decode + render performs no heap allocations).

## 3. Findings

1. **G3's root cause was a frame-segmentation bug in the parity reference, not the engine.** The offline reference must segment **flat `kVoiceFrameLat` (865) with only the FINAL frame of the whole stream trimmed** — exactly `n = (off + kFrameLat <= nlat) ? kFrameLat : (int)(nlat - off)` from `SynthesizerVoice.processBlockFramesL3` — NOT 865/856 alternating at each window boundary. The waveguides compare bit-identical ONLY when the stream and reference consume the identical sample sequence; any per-window trim mismatch desynced them and broke G3.
2. **The parity waveguide must be allocated at `kFrameLatSamples` (865), not at full `nlat`.** Internal waveguide state (and thus the generated samples) depends on the allocated tube length — allocating the reference at 432,455 samples silently changed every reflection. Same-size reservation is a hard requirement for any stream-vs-offline bit-parity gate.
3. **G6 (zero-alloc) has four setup rules learned the hard way.** (a) Every buffer used after the warmup snapshot — the three output vectors and the timeline string — must be **declared and `.reserve()`d BEFORE the `alloc_after_warmup` snapshot**; allocating them after the snapshot makes the gate fail by construction. (b) Timeline run strings must be accumulated into a stack buffer (`char buf[4096]` + `append`) so `std::string` never re-allocates steady-state. (c) The steady-state histogram is measured AFTER warmup frames. (d) The operator-new alloc *recorder* must be a fixed array (`size_t g_alloc_sizes[65536]`), not a `std::vector` — a vector recorder recurses into `operator new` and overflows the stack. The recorder is active only in the gate build (`eng_b3_p.exe`); it is measurement instrumentation, not a production path change.
4. **PHN1 padding repeats the last token**, mirroring DSS1's last-row 6D pad; both are consumed on the same 100-frame window grid, so the phoneme channel is 1:1 with 6D across the padded stream and every window boundary is aligned.
5. **The phoneme channel is provably non-perturbing to 6D renders (G4)** — max \|p\| with and without the phoneme file are identical to the reference and the render SHAs are equal. This is the backward-compatibility contract that lets B-b-04 add the phoneme→geometry trigger without breaking any existing 6D-only consumer. (G4 measured on the 6D-maintained DirectMap/L3 path; B-b-04's geometry override will consciously INtroduce perturbation — that will be gated separately.)

## 4. Evidence-class & scope guard

- Evidence class **L1 PROXY** (deterministic engineering chain; no trained models, no statistics). Contents of `b_b03_out.json` + `b3_out/*` (gate JSONs, decode/timeline text, four render binaries, PHN1, frames) reproduce every number in §2 and every boolean gate read.
- Scope: the stream/transport/causal layer of B-b only. It deliberately does NOT validate phoneme→geometry quality (that is B-b-04's job, gated at Q2/Q3/Q4 there), and the embedded `phn` JSON key here is a verification convenience — the canonical long-lived representation is the PHN1 binary consumed by `SynthesizerVoice.processBlockFrames`/`FrameStreamVoice`.
- Build/environment: MSVC `cl /nologo /O2 /std:c++17 /EHsc /utf-8 eng_b3_main.cpp /Fe:eng_b3_p.exe` under vcvars64; run via `python -X utf8 verify_b_b03.py` (UTF-8 code path exercised by the OpenCPOP annotation tokens, e.g. `jiɑng`).

## 5. Next actions

1. **B-b-04 (phase B3)** — shared phoneme→geometry core on OpenCPOP 3,240 with independent-FDTD + L3 dual adjudication; Geometry Contract (D6) frozen before GPU spend; per-note/per-frame decision (D7) already locked at B-b-02. This gate unblocks that spend on the causality side: the phoneme track, the C++ consumer contract, and the backward-compat guarantee are all now proven.
2. Register the G3 bug class (waveguide parity requires equal allocation + identical frame segmentation) as a standing engineering rule for every future stream-vs-offline bit-parity gate.