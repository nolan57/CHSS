# ITC-v2 Candidate — Viterbi sequence assignment

**Status:** CANDIDATE only. Not acceptance. v1 frozen.

## Parameters (frozen before holdout)

| Param | Value |
|:--|:--|
| transition_scale | 0.5 |
| switch_penalty | 25.0 |
| emit_amp_gain | 0.02 |
| low_conf_margin | 30.0 |
| max_peaks/frame | 4 |

## Change vs v1

v1 = greedy nearest-peak per frame.  
v2 = full-sequence Viterbi over candidate modes (observation + transition).

## Guards

G1 endpoints · G2 geometry · G3 assignment validity · G4 sequence cost /
confidence · G5 no silent low-conf accept.

## Fresh holdout (one-shot)

shapes=['cosine', 'asym_pow15', 'plateau'] · T=96 · pairs a→i/i→u/a→u/u→i ·
F0 120/220/300/385 · α 0/0.1 · **n=96**

## v1 vs v2 aggregate

{
 "n_cells": 96,
 "v1_tracked_jumps": 13,
 "v2_tracked_jumps": 9,
 "v1_forced_like": 11,
 "v2_forced_cells": 9,
 "v2_better": 9,
 "v2_worse": 7,
 "v2_equal": 80,
 "G1_endpoints_ok": 96,
 "G2_geometry_ok": 64,
 "v2_low_conf_total": 1179
}

## Non-claims

- Not P1.3 replacement
- Not continuous-speech unlock
- No universal tracked-jumps=0 bar
- v2_worse cases reported explicitly
