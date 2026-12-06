# Work Digest — 2026-09-27 → 09-30: Stage-2 Real-Geometry Close, Perceptual Phase, and RENDER-CHAIN-DEF-01

**Scope:** 2026-09-27 → 09-30, 35 commits in `DSS_project` (9678e3e..717a8f0, ~168 files, +7.7k lines), in one page: code, data, evidence, reports, checklists, and the process flow that ties them together. All paths relative to `DSS_project/` unless noted; documents live in `D:\Docs\SS`.

## 1. Code files

| File | Role |
|:--|:--|
| `data_pipeline/data03_stg2_real_geo.py` | OpenCPOP real-geometry builder (LPC formants → 10-D articulator search → a19 + qg + nw) |
| `data_pipeline/data03_stg2_real_geo_os.py` | OpenSinger MFA-source adapter (phone map, audio-f0, top-K sampling) |
| `data_pipeline/merge_stg2_real_corpus.py` | merged training corpus (94 singers, f0-source flag) |
| `train_stg2_core.py` | Stage-2 trainer: qg-weighted L1, arm-1 formant loss, arm-1b barrier, arm-2 CoreArtic head |
| `gate_stg2_holdout.py` | D5/R-B3 stratified holdout gate (mean-embedding protocol) |
| `verify_stg2_real_geo.py` | 8-gate suite for the real-geometry corpora (`--tier pilot/full`, `--lib-dir`, `--out`) |
| `verify_stg2_physics.py` | LOCAL L3+FDTD dual adjudication of held-out predictions |
| `deploy_stg2_d5.py`, `fix_box_numpy.py`, `run_stg2_chain.sh` | cloud ops artifacts |
| `verify_can_audio.py` | Cantonese audio gate + T2/T2REG naming classes |
| `verify_can_t2.py` | T2-01/02/03/04 analysis gates |
| `can_bb06_audit.py`, `can_bb06_extract6d.py` | B-b-06 coverage audit + 6D extraction |
| `can_t2reg_fit.py` | D-REG 5-point realization-curve fit |
| `dlen_perceptual_check.html` | D-LEN 2AFC listening instrument |
| `can_t2_script.txt`, `can_t2reg_script.txt`, `can_perf_script.txt` | pre-registered recording sheets |
| `probe_fdtd_zg.py` | DEF-01 arbiter (FDTD with finite glottal Zg) |

## 2. Data & evidence (committed)

| Path | Content |
|:--|:--|
| `data_pipeline/data03_stg2_real_geo/` | OpenCPOP full corpus (3,240 utts / 23,883 windows / 33 finals) + `geo_library.npz` |
| `data_pipeline/data03_stg2_real_geo_os/` | OpenSinger pilot corpus (304 utts / 76 speakers / 5,009 windows) |
| `data_pipeline/data03_stg2_real_geo_merged/` | merged training corpus (3,544 utts / 94 singers, 6.9 MB) |
| `data_pipeline/can_bb06_6d/` | target-singer 6D observables (106 clips / 47,783 frames) |
| `stg2_real_geo_out.json`, `stg2_os_pilot_out.json`, `stg2_physics_out.json` (+ arm variants), `gate_holdout.json`, `stg2_core*.pt`, `stg2_d5_holdout.json` | Stage-2 gate/train evidence |
| `can_audio_out.json`, `can_t2_out.json`, `dlen_perceptual_out.json`, `can_t2reg_fit.json`, `can_bb06_audit.json`, `can_bb06_6d_out.json` | Cantonese-side evidence |
| `p7_asr_gate_out.json`, `p7_listen_out.json`, `render_chain_def01{,_separation,_audit,_sweeps,_bisection,_fdtd_zg}.json` | path-⑦ + DEF-01 evidence chain |
| external inputs | `D:\Docs\SOFA\opensinger` (MFA alignment), `D:\Docs\records` (user takes), `D:\Docs\dataset-tools\datasets\clips` + `D:\Docs\Clips-Lyrics` (target singer) |

## 3. Reports & checklists (D:\Docs\SS)

| Document | Update |
|:--|:--|
| `docs/reports/DSS_Stage2_RealGeometry_ReTarget_Pilot_Report.md` | new — pilot 8/8 |
| `docs/reports/DSS_Stage2_PerceptualPhase_DEF01_Report.md` | new — four-arm close, human baseline, DEF-01 chain |
| `docs/reports/DSS_Cantonese_Tier2_T2_Gates_Report.md` | new — T2 gates measured |
| `README.md` | banner (09-27/29/30) + decision-log entries + doc-map rows |
| `VERIFICATION_CRITERIA_INDEX.md` | §11e.7 (+17th update), §11f.2 |
| `PROJECT_ARTIFACT_INDEX.md` | §1.9/§1.10 rows |
| `docs/checklists/Project_Causality_V4_Execution_Checklist.md` | §3.5 B-b-04/R-B3 rows |
| `docs/checklists/Cantonese_Physics_Branch_Checklist.md` + `docs/design/DSS_Cantonese_Branch_Index.md` | T2/DEF rulings, recording sessions |

## 4. Process flow

```mermaid
flowchart TD
    subgraph S2["Stage-2 REAL-geometry (main line)"]
        A[pilot build 360 utts<br/>verify_stg2_real_geo 8/8] --> B[OpenCPOP full 3,240<br/>+ OpenSinger MFA pilot 304/76sp]
        B --> C[merged corpus 94 singers<br/>D5 stratified holdout pre-registered]
        C --> D[train 30 epochs<br/>D5 RESOLVED holdout=train]
        D --> E[physics gate: P-a/P-b PASS<br/>P-c FAIL 11.03 vs prior 6.76]
        E --> F{decision meeting<br/>4 rulings}
        F --> G[four-arm retrain]
        G --> H[arm-2 CoreArtic ADOPTED<br/>7.59 dB + A16-B 100%<br/>geometry stage closed<br/>accept-and-record]
    end
    subgraph CANTO["Cantonese branch"]
        I[CAN-REC-T2 session<br/>90-take pool 8/8] --> J[T2 gates measured<br/>T2-03 PASS · T2-01/04 findings]
        J --> K[D-LEN RESOLVED 24/24 perceivable<br/>D-REG RESOLVED binned table]
        L[target-singer material] --> M[B-b-06 COMPLETE<br/>audit 19/19 onsets · 6D 106 clips · G2 deferred]
    end
    H --> N[path-7 perceptual phase]
    K --> N
    M -.->|adapter next| N
    N --> O[ASR scaffold: instrument FAIL<br/>37% real-vs-real]
    N --> P[human listening baseline<br/>arm-2 renders 0/6]
    P --> Q[RENDER-CHAIN-DEF-01<br/>low-F1 dies in render]
    Q --> R[separation: LF −7.2 dB<br/>+ waveguide −8.1 dB]
    R --> S[3-way IR audit: F1 30 dB deficit]
    S --> T[sweeps: α / r_lip / A_glottis<br/>ALL falsified]
    T --> U[arbiter: FDTD-with-Zg keeps F1<br/>→ waveguide implementation defect<br/>formulation hypothesis FALSIFIED]
    U -.->|fix + re-listen vs 0/6| P
```

**One-line arc:** the geometry stage closed with its two structural wins (D5 singer-independence, physiology by construction) and one honest cap (static-frame LSD), the perceptual phase then measured what LSD could not — rendered vowels are not yet identifiable (0/6) — and seven committed diagnostic steps localized that failure to a low-frequency defect inside the KL waveguide implementation, with the formulation-level alternative experimentally falsified.

## 5. Addendum — same-day continuation after the digest snapshot (2026-09-30, post-`717a8f0`)

After this digest was frozen, the same day continued in three steps:

1. **Third-party review #4 adopted** (all five points; DEF-01 wording finalized to "failure locus localized … mechanism unresolved"; arm-2 semantic fixed as constrained parameterization, not inverse estimator; resource discipline: Stage-2/CoreArtic/DEF-01 FROZEN). Recorded in `docs/reports/DSS_Stage2_Close_DEF01_Report.md` §7a.
2. **4-way architecture arbitration completed three rounds → hybrid CONFIRMED** (machine D 5.86 dB best with geometry validity · real-similarity D 79% of ceiling, only generative arm · perceptual D 10/12 wins at 2.08 vs 1.17/5). Philosophy adopted: **Physics-Constrained, Reference-Grounded, Neural Completion**; status `DSS_Architecture_Shift_Decision_Record.md` §3a–3c (adopted-as-direction → VALIDATED), D-A1..D-A9 registered.
3. **D-A9 existential gate opened its first machine round**: DDSP-SVC (RectifiedFlow config) deployed + trained on the B-b-06 target-singer corpus (106 clips, cloud GPU, loss 0.287→0.134), 3 held-out val clips converted; objective half **RECORDED** (`verify_ddsp_ab.py` → `ddsp_ab_out.json`: F0 r 0.9575 · mel-LSD 6.62 dB · MCD 4.98 dB); perceptual blind A/B (`ddsp_ab_listen.html`) executed same day — **DDSP side MEASURED at near-real naturalness (converted 4.17/5 vs real 4.83/5; discrimination 5/6 n.s.; converted beat the real once)** (`ddsp_ab_listen_out.json`). D-A9 ruling stays OPEN pending the DSS-hybrid side. Shift record §3d–3e.
4. **D-A9 head-to-head executed end-to-end (09-30 → 10-01, `5895ed2`/`6a7128a`)**: DSS-hybrid same-target side built (SoulX-Singer Qwen3 Cantonese ASR+aligner → jyutping → SOFA cantonese alignment → arm-2 + bb05 → phase-continuous LF + KL lattice → shared NSF-HiFiGAN; three render defects fixed: LF frame-phase reset buzz, P3-H1 noise floor, pyin→RMVPE driver); L4-v2 render-paired completion trained on 106 clips (holdout L1 125.5→8.05). Objective: DSS-v2 LSD 18.9 dB (halved from 37.4; DDSP 6.6), folded F0 r 0.94. **Perceptual round-2: DDSP sweeps 3/3 similarity + 3/3 naturalness (5/5 vs 2/5, zero ties)** — naturalness half of the adoption condition lost, geometry half holds, ruling passes to the principal. Shift record §3f.
5. **D-A9 round 3 — menu (a) executed and exhausted (10-01, `cebcd13`)**: L4-v3 capacity push (9.3M U-Net, native mel128 space, GPU ~1 min on the user-provided box) improved every objective metric (raw F0 r 0.594→0.840, correct-octave 94.3%→97.5%, holdout mel L1 12.84→4.36) but the perceptual rating is UNCHANGED (DDSP 3/3+3/3, 5/5 vs 2/5, identical to round 2) — mel-L1 does not convert to naturalness; combined with A12's ≤30% residual cap, the physics-primary skeleton structurally cannot reach naturalness parity via a bounded completion layer. Fork to the principal: (b) adopt DDSP-class vs (c) DDSP-class renderer WITH the DSS control plane. Shift record §3g.
7. **D-A9 rounds 4–8 + FINAL VERDICT DATA (10-01, `77dffcf`/`4e90c46`/`0af6f69`/`6f20731`, record §3h–3l)**: principal decomposition reweighted the verdict (gap = absent articulation, not skeleton); geometry-level articulation integrated (4 consonant classes + rime glides); R1 recalibrated (smoothed-KL ≡ chain 5/6 — DEF-01 KL-component CLOSED; FDTD unreliable on constricted profiles; /u/ open); parameter sweep (13 variants — MCD cannot rank articulation; principal picked gain1.4+smooth3). FINAL: DDSP 3/3+3/3 stands; DSS intelligibility 0→13 words with zero word-level samples; naturalness 2.0→3.67/5 (gap 1.33); automatic adoption trigger NOT MET; (b)/(c) decision to the principal with the honest package.
6. **D-A9 reweighted by the principal's listening decomposition (10-01, `033b99b`)**: melody/tone correct, timbre similar, vibrato reproduced — the failure is word articulation ('humming'; consonants were never rendered). Gap = absent path-③ articulation layer (GO'd machinery), not a skeleton falsification; ceiling argument narrowed to vowel completion. Fix articulation → approach DDSP; fork (b)/(c) re-opened pending round 4. Shift record §3h.


