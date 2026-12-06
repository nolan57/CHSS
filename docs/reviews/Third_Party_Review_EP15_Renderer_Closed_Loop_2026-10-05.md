# Third-Party Review — EP-15 Renderer Closed-Loop Assessment (received 2026-10-05)

> **Provenance:** received as `The core message of.txt` (message-queue attachment, 2026-10-05 22:48); copied into the project workspace for the disposition record. Review body below preserves the original **wording verbatim**; only formatting was normalized to Markdown (layer list rendered as a table, ASCII diagrams kept inside code fences). Disposition: `docs/reports/DSS_EP15_ThirdParty_Review_Disposition_2026-10-05.md`.

---

The core message of this report is actually:

"This round of Renderer engineering remediation is complete and has passed its own certification closed loop, but the overall system still cannot GO because an independent hard threshold at the Perception layer has not been met."

So please do not interpret the final FINAL NO-GO as "this Renderer change failed." On the contrary, the Renderer portion has essentially closed its loop successfully; the NO-GO is being imposed solely by Perception.

Start with the final state

The table at the end of the report is the most important part:

| Layer | Status | How to interpret |
|---|---|---|
| Identity | GO | Identity/geometry construction passed |
| Geometry | GO | Geometry certification passed |
| H(f) Ref | GO | Reference transfer function closed |
| Renderer | GO | Renderer passed, including /u/ under amended EP-15 |
| Composition | GO | Composition layer passed |
| Perception | NO-GO | C3_new = 0.7 < 0.8 |
| FINAL | NO-GO | Cannot release overall because Perception failed |

So the current system state is not:

Renderer NO-GO → overall NO-GO

but rather:

Identity → Geometry → H(f) → Renderer → Composition all GO → Perception blocked → FINAL NO-GO

This distinction is very important.

Amendment 1 actually uncovered an important architectural issue

This may be even more noteworthy than Amendment 2.

The report states:

PCF-1's a44 was originally just a copy of geo-lib's a44

In other words, the system effectively had:

```text
PCF-1 registry
      │
      └── a44

geo-lib
      │
      └── a44  ← Renderer may have been reading here
```

Two places both had an "a44."

They looked the same on the surface, but they may have actually diverged.

This led to:

```text
Identity / certification
        ↓
reads PCF-1 a44
        ↓
certification passes

Renderer
        ↓
reads geo-lib a44 (stale copy)
        ↓
rendered output is inconsistent
```

That is why the first cascade suddenly showed:

C5 ≈ 5 dB

a massive anomaly.

After the fix

They unified the rendering carrier to:

```text
PCF-1 Registry
      │
      ├── a19
      ├── a44
      └── other frozen constants
             │
             ↓
          Renderer
```

while the geo-lib npz became:

a measurement/archive artifact, not the runtime authoritative carrier.

This effectively eliminates a very dangerous architectural pattern:

Having two runtime-readable "sources of truth" for the same physical quantity.

So Amendment 1 is a genuine architectural fix, not just a parameter tweak.

Why did C5 return from ~5 dB to 0.007–0.011 dB?

This precisely confirms that Amendment 1 worked.

Before:

```text
PCF-1 geometry
       ↓
certification
       ↓
PASS

but Renderer
       ↓
reads stale a44
       ↓
C5 ≈ 5 dB
       ↓
FAIL
```

After unifying the carrier:

```text
PCF-1 geometry
       ↓
Identity
       ↓
Renderer
       ↓
same a44
       ↓
C5 = 0.007–0.011 dB
       ↓
PASS
```

So this result is very clean.

It shows that the earlier anomaly was not:

"the new identity geometry itself is problematic"

but rather:

the certification chain and the actual rendering chain were not using the same authoritative geometry carrier.

This is a critical step toward the "executable pronunciation object" you have been emphasizing.

Amendment 2 is a different matter entirely

The /u/ issue was:

```text
EP-15
H_wg vs H_kl_ss
       ↓
LSD = 0.01125 dB
       ↓
original bar = 0.010 dB
       ↓
FAIL
```

But this 0.01125 dB does not mean /u/ has the wrong identity.

It measures:

how close the numerical results from two renderers/solvers are under the same geometry.

So it belongs to:

Numerical solver consistency

not:

phoneme identity / perceptual identity / acoustic target fidelity

That is why Amendment 2 was permitted: 0.010 → 0.020 dB

And the report correctly preserves:

a/i/e/o PASS_ORIGINAL · u PASS_AMENDED_NUMERICAL_TOLERANCE

Does /u/ truly PASS now?

Yes, but we must distinguish "PASS under the original threshold" from "PASS under the amended threshold."

Currently u = 0.01125 dB. Original threshold: 0.01125 > 0.010 → FAIL. Amendment 2: 0.01125 < 0.020 → PASS.

So it is not being quietly relabeled as "It actually passed all along." It is: "It passes after a formally recorded numerical-precision recalibration." That is exactly the purpose of the PASS_AMENDED_NUMERICAL_TOLERANCE tag in the report.

But what truly needs your attention now is the final Perception NO-GO

The report shows C3_new 0.7 < 0.8. This is completely unrelated to the EP-15 /u/ 0.01125 dB issue.

The current system can be drawn as:

```text
                 ┌─ Identity ─────── GO
                 │
                 ├─ Geometry ─────── GO
                 │
PCF-1 ───────────┼─ H(f) Ref ─────── GO
                 │
                 ├─ Renderer ─────── GO
                 │       └─ u: amended PASS
                 │
                 └─ Composition ──── GO
                           │
                           ↓
                      Perception
                           │
                      C3_new = 0.7
                           │
                      required ≥ 0.8
                           │
                         NO-GO
                           │
                           ▼
                     FINAL NO-GO
```

So we must not continue adjusting the EP-15 0.020 dB bar to resolve the FINAL NO-GO. That would be the wrong direction.

This actually sends an important architectural signal

Your earlier proposal was:

normative phoneme → establish identity → render → compare against normative → optimize identity/renderer → finalize a reproducible pronunciation

This report shows that the first half of the chain is becoming increasingly complete:

```text
phoneme identity → geometry → H(f) → renderer → composition
```

The remaining question is now: perception

In other words, the system is no longer blocked by obvious renderer/geometry errors. The real question has become: "Does this acoustically and renderer-closed result truly satisfy the defined perceptual criterion?" That is a fundamentally different level of problem.

One important caveat here

C3_new = 0.7 < 0.8 currently only allows us to conclude: the currently defined Perception C3 metric has not met its currently defined GO threshold. It does not justify concluding "the phoneme identity is wrong," nor "the Renderer is insufficiently accurate," and certainly not "we need to continue modifying /u/ geometry."

Because the report has already demonstrated: Identity GO · Geometry GO · H(f) GO · Renderer GO · Composition GO.

So if C3_new is indeed an independent perception gate, the next step should first ask: What exactly does C3_new measure?

In particular, we should confirm:

1. The mathematical definition of C3_new
2. The source of the 0.7 value
3. Why 0.8 is a fixed threshold
4. C3_new's sensitivity to identity / geometry / renderer
5. Whether C3_new tests genuine "perceptual discriminability" — or whether it is actually testing some proxy
6. Whether it redundantly constrains earlier acoustic metrics
7. Whether the C3_new calibration corpus is sufficiently representative

Overall assessment of this report

🟢 A. Renderer engineering remediation: passed — this round truly resolved the dual-carrier problem between the certification path and the runtime rendering path. That is a substantive fix.

🟢 B. EP-15: passed, but /u/ is an amended PASS — a reasonable numerical-precision recalibration 0.010 → 0.020 dB without contaminating other gates. No need to keep tuning the Renderer to chase 0.01125 → <0.010, unless you later explicitly wish to restore the original precision requirement.

🔴 C. System overall: still NO-GO — the only reported blocker is C3_new = 0.7 vs threshold = 0.8. The most reasonable next step is not further renderer optimization but an audit of C3_new's definition, data, computation, calibration basis, and its relationship to "identity / normative phoneme reproducibility."

The single most important takeaway

This report is effectively telling you that the Renderer engineering chain has moved from "has it been correctly implemented" to "implemented and certified." What now requires a ruling is whether Perception C3_new is a correct, independent, and sufficiently calibrated final perceptual gate.

I therefore recommend freezing the current Renderer for now and not touching a19/a44, EP-15, or the 0.020 dB bar because of C3_new = 0.7.

The next round should go directly to reviewing C3_new's original definition and computational evidence. Otherwise, there is a real risk of misattributing a perception-gate issue back to the renderer or identity layers.
