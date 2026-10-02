# P4-B Instrument Tracking Contract (P4-B-ITC) v1

**Date:** 2026-10-02 · **Status:** ADOPTED (candidate instrument for P4-B only)

## Role (hard scope)

Detect whether **non-geometric, mode-switch discontinuities** occur in the
acoustic F1 observable along a continuous phoneme trajectory.

| In scope | Out of scope |
|:--|:--|
| P4 trajectory acceptance | P1.3 IG-3 identity production gate |
| F1_mode_track as P4-B observable candidate | replacement of production F1 |
| failure classification | universal `tracked_jumps = 0` bar |

**Continuous Speech remains LOCKED. P3-B remains DEFERRED. P1.3 unchanged.**

## Input

- Same frozen rendered trajectory (geo-lib geometry, A2 residual α∈{0,0.1}, NSF)
- No geo-lib / identity target used in mode assignment
- No adaptive retuning on holdout or rescore

## Assignment

- `continuity_cost_hz = 80` (frozen)
- nearest-peak continuity assignment (pcf12 algorithm, unmodified)

## Required (hard)

1. **Endpoint identity** = PASS (F1 basin ±200 vs geo-lib)
2. **Geometry continuity** = PASS (no trajectory kink)
3. **tracking_failures = 0**

## Observable

- **F1_mode_track(t)** — primary P4-B tracking observable
- **raw soft-centroid F1** — retained as regression / comparison

## Failure classification (P4-B v1)

| Class | Meaning | P4-B |
|:--|:--|:--|
| 1 | geometry discontinuity | **FAIL** |
| 2 | tracker failure | **FAIL** |
| 3 | unexplained tracked acoustic discontinuity | **FAIL** |
| 4 | explained raw-observable mode switch | **NOT FAIL** (instrument-explained) |
| clean | no raw/track jumps | PASS |

## Evidence

| Batch | Result |
|:--|:--|
| DEV (discovery) | a→i@220 N=65: raw 12 switches / tracked 0 |
| HOLDOUT (96 cells) | raw **178** → tracked **8**; never worse (65/0/31); failures 0; endpoints+geo 96/96 |

Residual 8 tracked jumps (all F0=120) = real forced breaks — **not** hidden.

## Explicit non-claims

- Not a proof that all future trajectories have zero jumps
- Not a P1.3 production identity instrument
- Not a continuous-speech unlock
