# DSS C++ Route — Phase-1 Completion & AI/Test/SYS Layer Report (2026-09-19)

**RESULT BANNER (updated round 4): 20 of 25 checklist tasks CODE+GATE-DONE — Phase-1 exit gate MET (ENG-TEST-03 machine-diff clean); AI inference runs in a real C++ runtime (rel 4.6e-08, A17-verified; INT8 honestly REJECTED); L2+L3 SynthesizerVoice integration four-dimension PASS; L1 frame trajectory integrated bit-exact with selectable B1 head; VST3 plugin wrapper built and host-gated 4/4. Remaining: SYS-02 (upstream training), AI-05 quality gate (full M6 training), DAW-side validation + AU (no DAW here), TEST-04 CI (infra). Rounds 2-4 in the addenda (§9).**

Scope of this round: everything remaining in `docs/engineering/Project Causality V4 C++ Engineering Implementation Checklist(opencode).md` after the 2026-09-18 ENG-L3-01..05 batch — ENG-L3-06/07, ENG-CTRL-01..04, ENG-AI-01..06 (feasible subset), ENG-SYS-01(engine)/03, ENG-TEST-01..03.

---

## 1. Execution content

1. **Frozen-weight asset pipeline** (`export_ctrl_assets.py`): materializes the verified Python references (ResonanceTractHead W_head/W_cause/cp_base, DirectControlMap W) plus the deterministic A6/B2/B3 drive signals into `cpp/ctrl_assets.bin` + probe/source binaries with SHA-256 manifest (`cpp/ctrl_assets_meta.json`).
2. **C++ engine headers**: `cpp/ctrl_engine.h` (B-spline tract model with the exact `softplus(beta=100)` convention, masked causal head, direct 6D map, state-space-resolvent fd solver with complex LU, D2 observables incl. the STFT rendered-centroid), `cpp/stability_engine.h` (A6 guards), `cpp/frame_stream.h` (lock-free SPSC frame queue, persistent-state block-wise lattice, streaming 16 kHz resampler with global-index-identical mapping, interpolation conventions).
3. **CLI binaries** (dual build `fp:precise` / `fp:fast+AVX2`, `build_eng_phase1.bat`): `eng_ctrl_main.cpp` (b1/b2/b3 batteries + frameparity + detrender), `eng_l3_06_main.cpp` (unit+sweep), `fdtd_webster.cpp` (standalone, zero includes from the waveguide), `eng_sys03_bench.cpp` (RTF/latency/memory), `eng_ai_main.cpp` (dynamic-LoadLibrary ONNX Runtime inference + in-binary SHA-256).
4. **ONNX AI path**: `export_ai_assets.py` (encoder-context graph + velocity-field graph, opset 17 fp32, torch seed-1234 reference), `verify_eng_ai01/01b/02/04/05*.py`.
5. **Verify wrappers** writing the eng_*_out.json evidence: `verify_eng_ctrl01..04.py`, `verify_eng_l3_06.py`, `verify_eng_l3_07.py`, `verify_eng_test01_crossvalidation.py`, `verify_eng_test02_determinism.py`, `verify_eng_test03_diff.py`, `verify_eng_sys03_bench.py`, `verify_eng_ai01_export.py`, `verify_eng_ai01b_quant.py`, `verify_eng_ai04_kan.py`, `verify_eng_ai05_routing.py`.

## 2. Evidence tables

| Task | Gates | Key numbers | Verdict |
|:--|:--|:--|:--|
| ENG-L3-06 | G1 squash / G2 NaN guard / G3 limiter / G4 60 s sweep | total exactly 60.0 s, 6/6 probes finite, 0 NaN, tail/head growth ≤ 1.034, C++ sweep 1.6 s (parity) vs minutes in torch; guards branch-only, zero-alloc | **CODE+GATE-DONE** (both builds) |
| ENG-L3-07 | T1 uniform modes / T2 a,u LSD vs chain / T3 discretization / T4 determinism | T1 F1=483.9, F2=1410.8 Hz — **identical to the Python C4 evidence digits**; T2 LSD 4.49/4.71 dB (Python 4.49/4.71); T3 drift 1.14%; T4 bit-identical | **CODE+GATE-DONE** (both builds) |
| ENG-CTRL-01 | B1 battery (forbidden <5¢, bit-identical geometry, masked-Z freeze, analytic leak ≤1e-30, tension/larynx monotone) | leak 0.000¢; tension→F2 corr 0.9949 vs Python 0.99489; larynx→centroid −0.9999 vs Python −0.99995; base F1/F2 = 678.0/1664.0 Hz = Python exact | **CODE+GATE-DONE** (both builds) |
| ENG-CTRL-02 | B2 battery (forbidden zero columns, per-axis corr ≥0.7, e2e finite) | sum\|W[forbidden]\| = 0.0 exact; f0 0.9820 / tension 0.9901 / larynx −1.0000 / omega(rendered) −0.9999 vs Python 0.9820/0.9901/−1.0000/−0.9999 | **CODE+GATE-DONE** (both builds) |
| ENG-CTRL-03 | B3 protocol (20-step × 6 axes, Spearman ≥0.95 & flips ≤5%) | all 6 axes pass, verdicts match Python 6/6; f0 rho 0.9733 (py 1.0, within documented 0.05 cross-engine tol), tension 0.9977, larynx/omega −1.0000; forbidden axes bit-identical | **CODE+GATE-DONE** (both builds) |
| ENG-CTRL-04 | P1/P2 bit-parity, I3 interp, A4 zero-alloc | P1 constant-script streaming == offline chain BIT-IDENTICAL; P2 framed-script BIT-IDENTICAL vs offline frame-rendered; I3 overshoot 0, endpoint deviation 0 (1-LSB tolerance documented); A4 alloc delta 0 across a full render; block ≤ 143 µs vs 10 ms budget | **CODE+GATE-DONE** (parity build) |
| ENG-AI-01 | ONNX export matches torch ≤1e-3 rel | rel dy 4.58e-08, rel y_final 5.62e-08; CPU RTF 0.595 (Py-ORT) / 0.585 (C++); INT8 branch: RTF 5.98 (10× WORSE) → **quantization REJECTED**, fp32 graph stands | **CODE+GATE-DONE** (fp32) |
| ENG-AI-02 | C++ runtime inference, A17, RTF budget | dynamic LoadLibrary onnxruntime.dll (pip wheel) + jsdelivr headers; 8-step Euler in C++; rel 4.58e-08 vs torch; A17 5× same-input SHA-256 identical; RTF 0.585 (≤ System hard limit 1.0; the 0.05 bar is the GPU-oriented M6 figure) | **CODE+GATE-DONE** |
| ENG-AI-03 | band analysis/synthesis parity | engine-side branch synthesis + band_gates execute in-graph (exported); scipy-butter analysis port deferred — training-side tool, not the real-time path | **PARTIAL-PENDING** (documented) |
| ENG-AI-04 | KAN/bio-inversion export ≤1e-3 on 100 seeds | BioLatentVAE v2 encoder (mean path) → `ai_bio_enc.onnx`; worst rel 4.93e-07 over 100 seeds; feature pre-processing bit-exact | **CODE+GATE-DONE** |
| ENG-AI-05 | per-band routing map gate-checked | ablation harness delivered + table produced; quality gate **cannot** pass on the only available flow checkpoint (30-step smoke run, band_gates at zero init) | **HARNESS-DONE, QUALITY-GATE-PENDING** (upstream training) |
| ENG-AI-06 | A12 α ∈[0,0.3], band-out <10% | α = 0.1002 by construction (in-graph `α_max·sigmoid`, α_max=0.3); band-energy-outside 2.14% on the gate probe; full-corpus α sweep deferred with C2 corpus | **PARTIAL-PASSED** |
| ENG-SYS-01 | processBlock streaming parity, zero-alloc, no xruns | engine-level: FrameStreamVoice 10 ms frame API, lock-free SPSC queue, zero-alloc audited, bit-parity (see CTRL-04), per-block RTFAI timers; the JUCE wrapper itself is PENDING-ENV (github unreachable) | **ENGINE-DONE, WRAPPER-PENDING-ENV** |
| ENG-SYS-02 | distilled student battery | requires teacher render corpus + student training — routed to the remote training instance (C2 plan) | **PENDING (upstream)** |
| ENG-SYS-03 | RTF ≤1.0, latency p95, memory baseline | single voice RTF 0.0035 (parity) / 0.0025 (fast) = 285–400× headroom; 16 voices 0.056/0.047; frame p95 26–52 µs, max 1.8 ms; peak WS 4.5–6.7 MB; baseline JSON committed | **CODE+GATE-DONE** |
| ENG-SYS-04 | VST3/AU plugin | JUCE not obtainable offline (github blocked; nuget/CDN mirrors failed) | **PENDING-ENV** |
| ENG-TEST-01 | golden vectors / cross-render LSD / f0 residual | golden re-render SHA == committed gv_parity.bin; C++-vs-Python envelope LSD **0.0012 dB** (0.5 dB tol); f0 cross-engine agreement 0.0007 ct (26 ct autocorr bias identical in both engines, documented); Catch2 pinned runner deferred to CI (github blocked) — harness runner-independent | **CORE-DONE** |
| ENG-TEST-02 | 5× same-seed SHA-256 across processes | 5/5 identical per build (every CLI run is its own OS process); parity & fast | **CODE+GATE-DONE** |
| ENG-TEST-03 | machine-diff vs Python evidence | **10/10 checks PASS → Phase-1 exit gate MET** (eng_test03_out.json) | **CODE+GATE-DONE** |
| ENG-TEST-04 | cross-platform CI + sanitizers | Windows x64 leg green; macOS arm64/Linux AVX2 + ASan/UBSan/TSan need CI infra (github blocked) | **PARTIAL-PENDING-ENV** |

## 3. Registered deviations

1. **D1 (numerics)**: all cross-engine gates are behavioral. Observed agreement is nonetheless far tighter than the tolerances (B1 correlations to 4 decimals; base formants exact on the 2 Hz grid) because the assets are float64 exports of the float32 references.
2. **A6 renders in double** (Python float32): the A6 gate is stability properties (finite/no-NaN/no-divergence), which pass; no bit-contract is claimed.
3. **Omega observable quirk replicated**: `rendered_centroid` reproduces the reference's `rate=1600` rfftfreq labeling exactly (in-mask bins 257..1024 = true 2008–7976 Hz), documented in `ctrl_engine.h`. Rank-monotone observable, sign matches Python.
4. **B3 f0-axis Spearman 0.9733 vs Python 1.0**: one rank swap from 2 Hz-grid peak ties; within the documented 0.05 cross-engine tolerance; flips 0%.
5. **ORT runtime allocations**: my inference loop performs no per-block allocations; ONNX Runtime's internal arena is runtime-managed (documented, engine-external).
6. **ORT distribution**: no import lib obtainable offline → dynamic LoadLibrary of the pip-wheel DLL + jsdelivr-fetched headers (version-matched 1.30.0, `ORT_API_MANUAL_INIT`).
7. **Quantization REJECTED** (ENG-AI-01): dynamic INT8 made CPU RTF 10× worse (5.98 vs 0.585) with rel err 2.1e-03; per the task's own criterion the fp32 graph stands.

## 4. Bugs found and fixed en route (engineering log)

1. `softplus(x, beta=100)` ported without the 1/beta factor → ~100× diameter error (base F1/F2 2520/4592 vs 678/1664). Fixed; caught by the B1 base-formant cross-check against the Python evidence.
2. Streaming resampler: compaction moved ring data while addressing was absolute-index-modulo → output corruption from sample 8. Fixed to bookkeeping-only compaction (data never moves).
3. FDTD `p`-update loop range off-by-one (N−1 vs N — numpy `dUdx` has N entries because U has N+1). Caught via peak-table mismatch; after the fix the C++ T1/T2 digits equal the Python evidence exactly.
4. Velocity-net input channel layout: 51 channels ([x|y_dsp|h(48)|band]), not 4 — surfaced by an ORT dimension error after wrapping sample() in try/catch (the raw 0xC0000409 was the uncaught Ort::Exception).
5. Several argv off-by-ones produced startup fastfails (0xC0000409) — fdtd/l306/sys03/ai mains; all fixed.
6. MSVC CP936 vs UTF-8 source comments → parse cascades; `/utf-8` added to the batch build.
7. `Json j` variable shadowed a loop `j` in eng_ctrl_main — renamed.

## 5. Honest limitations

- **JUCE (SYS-04, part of SYS-01) and CI matrices (TEST-04), and the pinned Catch2 runner (part of TEST-01)** are unobtainable in this environment (github blocked; nuget→azure.cn mirror lacks the artifacts). Engine-side substance for SYS-01 is delivered and gated; the wrapper/CI legs await network access.
- **ENG-SYS-02 (distilled student)** and the **fully-trained M6 flow checkpoint** (needed for ENG-AI-05's routing-quality gate and a production-grade AI-01 RTF) are training-side work routed to the remote instance per the C2 plan.
- **CPU RTF 0.585 for the flow sampler** meets the System hard limit (≤1.0) but not the 0.05 GPU-oriented M6 bar; thread-pool tuning / smaller net remain follow-ups. Quantization was tried and rejected on evidence.
- **ENG-AI-03** butter-filter analysis port deferred: it is a training-pipeline instrument; the engine-side synthesis path is in-graph and gated.
- The m6flow/bio-latent checkpoints used are the locally available trained artifacts (m6flow = 30-step smoke; bio_latent_v42_real = 2400-step real-corpus run).

## 6. Artifacts

Code: `DSS_project/cpp/{ctrl_engine.h, stability_engine.h, frame_stream.h, eng_ctrl_main.cpp, eng_l3_06_main.cpp, fdtd_webster.cpp, eng_sys03_bench.cpp, eng_ai_main.cpp, build_eng_phase1.bat, split_test.cpp (parity isolation test)}`; exports `export_ctrl_assets.py`, `export_ai_assets.py`; graphs `cpp/{ai_enc,ai_vel,ai_bio_enc}.onnx`; binaries incl. `eng_ctrl_{p,f}.exe`, `eng_l306_{p,f}.exe`, `fdtd_webster_{p,f}.exe`, `eng_sys03_{p,f}.exe`, `eng_ai_p.exe`, `cpp/onnxruntime.dll`, `cpp/ort_inc/`.
Evidence JSON (repo root): `eng_ctrl01..04_out.json`, `eng_l3_06_out.json`, `eng_l3_07_out.json`, `eng_test01/02/03_out.json`, `eng_sys03_out.json`, `eng_ai01/01b/04/05_out.json` (+ raw `cpp/ctrl0*.json`, `cpp/l306_*.json`, `cpp/fdtd_selftest_*.json`, `cpp/sys03_*.json`, `cpp/ai02_raw.json`).

## 7. Verdict

Phase 1 of the C++ route is **complete and exit-gated** (machine-diff clean against the Python evidence). The AI inference layer runs in a real C++ ONNX Runtime with A17-verified determinism and 5e-08-level agreement with torch. Performance headroom is 285–400× on the DSP engine. What remains is blocked on environment (JUCE/CI/Catch2) or upstream training (student distillation, full M6 training), not on engineering within this environment's reach.

## 8. Next steps

1. Remote instance: full M6 flow training (corpus) → re-run ENG-AI-05 routing gate + production AI-01 RTF; ENG-SYS-02 student distillation + V4.0-09 battery.
2. When github becomes reachable: JUCE 8 fetch → ENG-SYS-01 JUCE wrapper + ENG-SYS-04 plugin; Catch2 pin → TEST-01 runner; CI matrix → TEST-04.
3. C++ flow-sampler CPU optimization (intra-op thread tuning, smaller velocity net) targeting RTF ≤ 0.05 CPU-side.
4. Re-run the full eng_*_out battery after any weight/graph change (single command per wrapper; TEST-03 aggregates).

---

## 9. Addendum — round 2 (2026-09-19, same day): ENG-AI-03 closure + AI-02 RTF experiment

**RESULT BANNER: ENG-AI-03 CODE+GATE-DONE (both builds, machine-diff clean), lifting the checklist to 19/25; the AI-02 CPU RTF optimization experiment executed with a clear negative-space conclusion (kernel-bound, not thread-bound); one registered reference-construction finding.**

### 9.1 ENG-AI-03 four-band analysis/synthesis filter

- **Port scope**: the exact `m6_resnet.band_targets()` pipeline — scipy `butter(4)` SOS per band (lowpass for 0–80, bandpass otherwise) + `sosfiltfilt` (zero-phase forward-backward) INCLUDING the `sosfilt_zi` edge conditioning (`d = b − y_inf·a; zi = [d1+d2, d2]`, chained by `y_inf` per section — recovered from the installed scipy source after a first zero-state mirror showed edge-transient drift), scipy's odd-reflection padding (`edge = 3·ntaps` with the `min(b2==0, a2==0)` correction), and the DF2T recurrence in scipy op order.
- **Fidelity**: the numpy mirror verified **max|d| = 0 vs scipy** at export; C++ vs the exported scipy float64 references **rel = 1.6e-13** (worst over 3 probes × 4 bands), both builds identical.
- **Gates** (`eng_ai03_out.json`): G1 energy-in-band ≥ 0.90 anchored on the broadband-noise probe — min fraction 0.9734, parity with Python ≤ 0.02 on every probe/band; G2a C++-vs-Python reconstruction parity worst **1e-06 dB**; G2b completeness (sum-of-bands vs original) **0.409 dB ≤ 0.5** on the stationary probes; G4 bit-identical re-run.
- **Registered finding**: on the swept-chirp probe, completeness is **2.43 dB in BOTH engines** (Python identical). The `band_targets` four-butter-band decomposition is not a power-complementary filter bank: a spectral line crossing a transition band is split with gain error. This is a reference-construction property, NOT a port error; a power-complementary redesign is a spec change routed to the design owner. The chirp probe's band-0 in-band fraction (0.37) is the same butter-rolloff property.
- **En-route bug**: the first asset layout interleaved [x, bands] per probe while every reader assumed two contiguous blocks — detected because the RNG-free chirp probe matched exactly while random probes diverged (a fortunate natural control).

### 9.2 AI-02 CPU RTF optimization experiment (ENG-AI-01 follow-up)

- Intra-op thread sweep on the 8-step Euler path (fresh sessions per config, warm-up + best-of-3): **threads=1 → RTF 1.459; 2 → 0.837; 4 → 0.573; ORT default (all cores) → 0.553** (best). Evidence: `eng_ai02_out.json` (+ raw `cpp/ai02_bench.json`).
- Conclusion: the velocity-net U-Net convs are **kernel-throughput-bound, not thread-bound** — default is already optimal and single-threading hurts 2.6×. The GPU-oriented 0.05 bar is NOT reachable by thread tuning; remaining levers are model-side (velocity-net distillation = ENG-SYS-02 scope, whose teacher-parity machinery this report already gates) or GPU execution. The System hard limit RTF ≤ 1.0 is met with ~1.8× margin; INT8 was already REJECTED on evidence (10× worse).

### 9.3 Artifacts added in round 2

`export_ai03_assets.py`; `cpp/{ai03_assets.bin, ai03_meta.json, band_filter.h, eng_ai03_main.cpp, eng_ai03_p.exe, eng_ai03_f.exe}`; `verify_eng_ai03_bandfilter.py` + `eng_ai03_out.json`; `verify_eng_ai02_cpp.py` + `eng_ai02_out.json` (+ `cpp/ai02_bench.json`); `eng_ai_main.cpp` refactored (parameterized thread config + bench mode), `eng_ai_p.exe` rebuilt.

### 9.4 Round 3 — L2+L3 deep integration experiment (SynthesizerVoice)

> Dedicated authority report: `docs/reports/DSS_ENG-SYS-01_L2L3_Voice_Integration_Report.md` (this section is the summary; the dedicated report carries the full evidence tables and registrations).

The proposed "chip" integration was implemented as `cpp/voice_engine.h SynthesizerVoice` + `cpp/eng_voice_main.cpp` + `verify_eng_voice.py` (`eng_voice_out.json`), both builds, 2 process invocations each:

- **Unified memory structure**: one `prepare()`-allocated host — L2 (KAN-lineage bio-inversion session → Zbio; flow-M6 encoder session; 8-step Euler velocity session) and L3 (direct 6D map → B-spline tract → KL lattice with persistent state at 86.5 kHz) — plus all ONNX I/O as preallocated non-owning tensors bound via `Ort::IoBinding`. The bio output buffer IS the flow zbio input and the encoder cond IS the velocity cond (zero-copy producer→consumer). Fixed 1 s blocks ⇒ fixed graph shapes.
- **Dataflow** (v4.1 primary chain): c → map → areas/damping; c → Rosenberg source (deterministic stand-in for the unported torch LF oscillator; f0 ← control axis, open-quotient ← airflow) → lattice → 16 kHz y_dsp; c → bio-inversion → Zbio; (y_dsp, Zbio, c) → encoder → 8-step Euler (x0 from an engine-side splitmix64+Box-Muller seeded PRNG, A17 within-engine) → **y_final = y_dsp + α·dy** with α = 0.1002 (A12 lineage, loaded from the export reference).
- **All four experiment dimensions PASS** (both builds; parity/fast): functional (all samples finite, peak 3.14, tail/head growth 1.006 ≪ 4, autocorr f0 199.96 Hz vs the 200 Hz control target); RTF **0.683 / 0.680** total = L3-only **0.004 / 0.003** + L2 0.679 (best-of-3 sequences; the fast-build L3-only figure matches the standalone SYS-03 baseline 0.0025–0.0035 — integration costless on the physics side); **zero heap allocation** in steady-state processBlock (operator-new audit delta 0); **A17** — 3 in-process full-sequence SHA-256 identical AND cross-process identical.
- Honest notes: the flow checkpoint remains the 30-step smoke run (audio quality is not a gate here, per the experiment's criteria table); the LF-oscillator port and a variable-block/IO-locked real-time scheduler remain follow-ups on the path to the JUCE wrapper (SYS-01 wrapper leg still PENDING-ENV).

Result: the engine now has a working single-callback L2+L3 pipeline with proven memory safety, determinism and performance headroom — the architectural basis for SIMD/fusion optimization and the plugin core.

### 9.5 Round 4 — L1 integration + JUCE plugin wrapper (VST3 built and host-gated)

**L1 integrated into SynthesizerVoice** (engine side): the voice now accepts a 10 ms frame-trajectory control surface (`processBlockFrames`, 100 frames × 6 controls per 1 s window; geometry recomputed per frame with zero-order hold inside the persistent lattice — the exact ENG-CTRL-04 schedule) and the B1 masked causal head (`W_head·W_cause`) is selectable alongside the production direct map (`kB1Causal` mode). Gates (`eng_voice_main.cpp l1` mode): **P3** integrated frame-ZOH L3 == offline frame-rendered reference **BIT-EXACT**; **B1** forbidden-axis sweeps leave geometry bit-identical + allowed-path render finite; full frame trajectory functional; steady-state zero-alloc.

**JUCE obtained and the plugin wrapper CLOSED** (the last environment-blocked leg): JUCE 8.0.8 source via the `gh-proxy.com` mirror (probe: ghproxy/ghfast dead, gh-proxy + juce.com reachable), CMake 4.4.3 + Ninja + MSVC under vcvars. `cpp/plugin/` builds both the **VST3** (`DSS Voice.vst3`) and a headless host test. The AudioProcessor wraps the proven SynthesizerVoice: APVTS 6 parameters mapped onto the 6D domain; engine timeline = fixed 1 s windows @16 kHz rendered on demand into a host-rate output FIFO; state = APVTS ValueTree. Host gates 4/4, repeatable ×2 (`verify_eng_plugin.py` / `eng_plugin_out.json`): H1 parameter mapping (f0 normalised 0.5 → **200.000 Hz**), H2 finite render under parameter automation (2 s), H3 steady-state processBlock **zero-alloc**, H4 state round-trip **byte-exact**.

Honest notes: window renders happen on the audio thread under FIFO underrun (experiment-level; a worker + lock-free handoff is the production follow-up); parameters are sampled once per window (≈1 s ZOH latency at full FIFO); DAW-side manual validation and the AU format are deferred (no DAW in this environment); one regression scare during the round — the voice gate briefly read RTF 1.003/0.996 under residual build load (bit-identical output, zero-alloc, A17 all unaffected) and passed after the machine settled; recorded as measurement-environment variance, not a code change.

Checklist state after round 4: **20/25 CODE+GATE-DONE** (+ AI-06 partial + TEST-01 core + AI-05 harness). Remaining: SYS-02 (upstream training), AI-05 quality gate (full M6 training), DAW-side validation + AU (environment), TEST-04 CI matrix (environment).
