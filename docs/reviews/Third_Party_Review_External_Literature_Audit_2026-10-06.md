# Third-Party Review — External Literature Basis for the a19 Geometry Error Source (received 2026-10-06)

> **Provenance:** received as `Outside the DSS proj.txt` (message-queue attachment, 2026-10-06 14:17); copied into the project workspace for the disposition record. Review body preserves the original **wording verbatim**; only formatting was normalized to Markdown. Disposition: `docs/reports/DSS_External_Literature_Review_Disposition_2026-10-06.md`.

---

Outside the DSS project, have phonetics, vocal-tract acoustics, vocal-tract inversion, and speech synthesis already studied "why registered a19 geometry produces this kind of problem," and the possible mechanisms?

Yes. Most of these issues already have an external research basis, and some are quite classical. What is genuinely newer in DSS is how it combines them into its own closed loop: 44-segment tube → a19 → forward physics → phoneme identity.

I suggest treating them separately:

| DSS's current suspected issue | Studied externally? | Maturity of external research |
|:--|:--|:--|
| Geometry inversion is non-unique / underdetermined | Yes | Well established |
| Different vocal-tract shapes can produce similar formants | Yes | Well established |
| Inverting geometry from only F1/F2/F3 is insufficient | Yes | Well established |
| Acoustic response changes after geometry averaging | Yes | Clear mathematical/experimental basis |
| Speaker/register/context variation collapsed into one canonical geometry | Yes | Well established |
| Area-function parameterization/dimensionality affects formants | Yes | Well established |
| Smoothing/regularization of area functions alters inversion results | Yes | Well established |
| Whether 19→44 / low-dimensional representation loses key acoustic modes | Yes | Extensive inverse-model / articulatory literature |
| Bias from mismatch between inverse and forward models | Yes | Classical inverse-problem issue |
| Radiation/boundary-condition effects on inversion | Yes | Well established |
| Good absolute F1/F2/F3 fit but poor vowel-space relations | Yes | Long-standing in vowel normalization / articulatory-acoustic mapping |
| Low-F0 harmonic sampling reduces formant observability | Yes | Well established |
| Using a single averaged vocal tract to represent a phoneme | Related | Extensive speaker-normalization / vowel-variability research |
| Whether "one phoneme = one fixed geometry" is reasonable | Not simply yes/no | External work clearly favors distributions/trajectories over single points |
| Using F2 separation as a geometry refit objective | Related ideas exist | DSS's specific gate/objective is its own engineering formulation |

So the phenomena DSS is seeing are not an accidental, previously unknown bug. On the contrary, external speech science has long shown: inferring vocal-tract geometry from acoustic observations is inherently a non-unique, ill-posed, strongly model-dependent inverse problem.

## The most important issue: averaging geometry

This is the item I would prioritize for external literature review.

It is tempting to assume: geometry A → F2 A, geometry B → F2 B, therefore mean(A,B) → mean(F2 A, F2 B). But for the vocal tract:

```text
area function → acoustic impedance / transfer function → resonances → F1/F2/F3
```

this mapping is nonlinear. Therefore F(mean(a)) is generally not equal to mean(F(a)).

This means that if the real singing corpus contains /e/ across speaker/register/context, producing an a19 distribution, and aggregation collapses it into a single canonical a19, the resulting canonical geometry could plausibly produce an F2 that does not actually exist in any real sample.

This is highly consistent with DSS's current observation:

```text
real geometry distribution → registered a19 → e/o F2 compression
```

So the IdentitySet / exemplar / cluster route is not "complexity for its own sake"; it has external support from inverse-problem theory and speech-variability research.

## Second key external conclusion: F1/F2/F3 cannot uniquely determine the vocal tract

This is also classical. Assume a19 → F1, F2, F3. You have only three scalar constraints, but many geometric degrees of freedom. So in general there exist a19¹, a19², a19³, … producing the same formant positions, yet differing in bandwidth, higher resonances, spectral envelope, anti-resonances, sensitivity, radiation interaction, perturbation behavior.

Thus "My F1/F2/F3 match, so the geometry must be correct" is not a sufficient condition in external acoustic research.

This supports moving from an F1/F2/F3 target toward:

```text
Identity
  ├─ F1/F2/F3
  ├─ BW/Q
  ├─ envelope
  ├─ higher resonances
  ├─ uncertainty
  └─ distribution/exemplars
```

## Third: 19→44 also has external precedent

External articulatory/acoustic modeling has long studied high-dimensional area function → low-dimensional representation, for example using PCA, spline bases, tube-section reduction, articulatory parameters, statistical shape models. So "whether low-dimensional geometry is sufficient" is itself a mature research question.

DSS's current experiment actually does something very clean:

```text
19-D production → e/o ratio 0.524
19-D refit      → e/o ratio 0.983
```

This directly answers: the current problem is not a representation-capacity failure. In other words, this external classical issue has already been addressed inside DSS by a fairly direct falsification experiment. That is why the report correctly argues against reopening 19→44 just because a geometry error is visible.

## Fourth: inverse/forward model mismatch

This is again a standard inverse-problem issue. Ideally: true system → forward F → observation y, inverted by F⁻¹. But in practice F_inverse ≠ F_production. Even small differences in boundary conditions, loss models, radiation impedance, numerical discretization, regularization, observation operators, measurement noise, resonance pickers can cause the inverse geometry to show systematic error when passed through another forward model.

That is why I previously suggested auditing: under which forward configuration was the registered a19 originally produced? This is not an arbitrary suspicion; it is a standard inverse-problem provenance check.

## Important distinction

The external literature extensively explains **why these phenomena can occur**. But no external paper can directly tell DSS: "Your /e/ and /o/ registered a19 segments 7, 11, and 15 should be changed to these specific values." That remains a DSS-specific data problem.

So the correct workflow is:

```text
External science → tells us which failure modes are plausible
       ↓
DSS experiments → identify which failure mode is active here
       ↓
derive new registered geometry
```

not: a paper says averaging geometry is problematic → therefore DSS should simply stop using mean.

## I now recommend an "external knowledge audit"

Your question is important enough to formalize. We can map each current suspicion against external literature:

- **A. Vocal-tract inverse problem** — Fant, Stevens, Story, Maeda, MR/EP-MRI vocal-tract area functions, acoustic-to-articulatory inversion
- **B. Non-uniqueness / sensitivity** — area-function perturbation, formant sensitivity functions, perturbation theory, inverse conditioning
- **C. Geometry dimensionality** — 19/20/30/40-section area functions, spline/PCA representations, articulatory-to-acoustic mappings
- **D. Averaging** — averaging vocal-tract shapes, averaging formants vs averaging geometry, speaker-normalized vowel spaces
- **E. Formant targets** — F1/F2/F3 sufficiency, BW/Q, F4+, spectral envelope, vowel-space geometry
- **F. Dynamic identity** — coarticulation, formant trajectories, locus theory, register effects

Then build a tracking table:

```text
DSS hypothesis
      │
      ├── external evidence exists?
      ├── what does literature predict?
      ├── DSS already tested it?
      ├── DSS result agrees/disagrees?
      └── remaining experiment
```

This would clarify: which risks are long-established in speech science, which have already been verified inside DSS, and which genuinely require new DSS experiments.

I would indeed recommend doing this external literature audit now, because it could directly determine which inversion objective should be used for the next Geometry-Value Re-Derivation, rather than continuing to optimize by engineering intuition alone.
