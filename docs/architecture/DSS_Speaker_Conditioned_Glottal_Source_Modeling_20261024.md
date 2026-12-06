# Speaker-Conditioned Glottal Source Modeling

Yes, this is indeed a highly viable approach for DSS. Rather than attempting to uniquely recover the true physiological glottal flow from monophonic singing, the objective should be to fit a glottal source model that is valid for a specific singer and a specific corpus, and subsequently use this model to synthesize novel articulations and vocalizations.

In this context, it is essential to distinguish between two objectives:

- **Physiological Inversion:** Attempting to recover the singer's true glottal flow from a recording. This is typically an ill-posed problem without a unique solution.
- **Target Voice Fitting:** Identifying a set of glottal source parameters and their variation patterns such that the rendered output approximates the specified singer in terms of observable acoustic features and perceptual quality. This is entirely viable as an engineering objective.

Achieving the second objective does not require the first to be resolved. Even if multiple distinct combinations of glottal source and vocal tract parameters exist, they may still hold practical value as long as they produce comparable acoustic outputs within the target operational domain.

However, a critical limitation must be acknowledged: fitting existing samples does not equate to learning to correctly synthesize the singer's voice under novel pitches, vowels, tones, and phonation states. The latter necessitates additional generalization validation.

## I. The Optimal Strategy for DSS: Fitting a "Singer Source Configuration" Rather Than a Fixed Glottal Waveform

It is recommended to decompose the glottal source into three hierarchical layers:

### Layer 1: Singer Identity Parameters

Relatively stable characteristics, including glottal pulse shape tendencies, spectral tilt ranges, closure characteristics, and breathiness tendencies.

### Layer 2: Conditional Control Parameters

Variables that change with phonation conditions, including fundamental frequency (F0), vocal register, loudness, vowel articulation, phonation intensity, breathy or pressed phonation states, as well as attack and release phases.

### Layer 3: Cycle-by-Cycle Excitation

The specific output for each glottal cycle. This involves generating Liljencrants-Fant (LF) or other parametric excitations based on the preceding two layers, while incorporating data-constrained cycle-to-cycle variations and noise.

Through this approach, the system fits not a "waveform of a singer in a specific recording," but a source generator capable of accepting novel control conditions.

This aligns with existing research on speaker-specific source parameterization, LF parameter estimation, and physiological model fitting. While current methods can estimate source parameters from recordings for reconstruction or modification, limitations persist in estimating parameters for high-pitch, breathy, and complex phonation conditions.

## II. Can the System Switch to Other Specified Sample Sources Later?

Yes, but three distinct use cases must be differentiated.

| Usage Scenario | Feasibility | Practical Implication |
|---|---|---|
| Generating new lyrics for the same singer and similar phonation type | High | Utilizes the fitted source configuration to generate novel phonemes and musical notes. |
| Extending to new vocal registers, vowels, and phonation intensities for the same singer | Feasible, requires validation | Depends on condition coverage and model generalization capabilities. |
| Switching to reference samples of a different singer | Feasible, requires refitting or adaptation | Necessitates establishing a new source configuration; merely replacing a fixed waveform is insufficient. |

For instance, independent source configuration files can be established for different target singers:

**Singer A — Source Configuration** Fitted from specified reference singing, documenting parameter ranges and applicable conditions.

**Singer B — Source Configuration** Independently fitted from another set of reference singing samples.

**DSS Control Layer** Specifies phonemes, tones, F0, duration, phonation states, and the selected source configuration.

**Shared Physical Renderer** Authenticated geometry and vocal tract control remain the responsibility of DSS.

A crucial prerequisite here is that the source configuration does not equate to the singer's complete timbre. The final acoustic output also depends on vocal tract geometry, formant bandwidths, vocal tract losses, nasal coupling, lip radiation, and dynamic articulation. If the goal is to replicate a specific singer's voice, fitting the source alone may improve acoustic quality but will not necessarily reproduce the complete identity characteristics.

## III. Recommended Implementation Strategy for DSS

I recommend adopting a pipeline of "Target Corpus Fitting + Conditioned Source Generation + Physical Vocal Tract Rendering," rather than directly training an end-to-end singer imitation model.

1. **Construct the Target Corpus:** First, select clear monophonic solo segments of a singer, ensuring coverage across various vocal registers, vowels, loudness levels, and phonation styles. Accompaniment, reverberation, compression, and mixing processing can all contaminate source estimation; these factors must be documented or controlled.

2. **Estimate Source Parameters:** Obtain initial source estimates via inverse filtering, followed by LF parameter fitting and analysis-synthesis optimization to identify parameters that reproduce the reference voice. For high-pitch regions, breathy phonation, and unreliable segments, retain low-confidence markers rather than forcing a fit.

3. **Learn the Relationship Between Parameters and Phonation Conditions:** Begin by fitting low-dimensional parameter curves or grouped parameter tables (e.g., the relationship between F0 and spectral tilt or closure characteristics). Introduce small-scale conditional models only when data demonstrates that simple models are insufficient.

4. **Integrate with the Existing Waveguide:** Retain the authenticated geometry from a19 to a44. Initially, connect the new source as an independent input to the Kelly-Lochbaum renderer to compare the differences between the original fixed LF and the fitted source.

5. **Test Generalization to Novel Conditions:** Hold out sentences, pitches, vowel combinations, and tones not used in fitting to verify whether the model merely reproduces training segments or can generate natural novel vocalizations.

It must be emphasized that inverse filtering and source parameter estimation are not error-free processes for recovering true glottal flow; high pitches, soft phonation, and source-tract interactions all affect the results.

Therefore, the final parameters should be validated by whether the synthesized output approximates the target voice, rather than by whether the parameters appear to conform to a specific physiological interpretation.

## IV. How to Validate the Efficacy of This Approach?

The initial phase does not require large-scale training. It suffices to establish three control groups:

- **A:** Current fixed-parameter LF source.
- **B:** LF parameters fitted for the specified singer.
- **C:** Group B augmented with a cycle-to-cycle variation and noise model constrained by the reference corpus.

All three groups must utilize identical lyrics, authenticated geometry, target F0, duration, loudness processing, and waveguide configurations. Comparisons should then be conducted on:

1. **Source-Related Metrics:** Spectral tilt, harmonic structure, Harmonics-to-Noise Ratio (HNR)/Cepstral Peak Prominence (CPP), and cycle-to-cycle variations.
2. **Vocal Tract-Related Metrics:** Formant positions, bandwidths, and spectral envelopes.
3. **Perceptual Evaluation:** Timbre naturalness, similarity to the target singer, and naturalness of sustained vowels and complete lyrics.
4. **Generalization:** Performance on unseen pitches, vowels, tones, glides, and codas.
5. **Articulation Preservation:** Accuracy of target words, F0 trajectories, duration, and boundary alignments.

Crucially, waveform reconstruction error on training samples must not be used as the final acceptance metric. A fit may be excellent without being able to synthesize novel lyrics; alternatively, source metrics may improve while the output still sounds like a synthetic voice.

## V. Final Conclusion

The engineering challenge that "monophonic recordings cannot uniquely invert to recover true glottal flow" can be addressed by fitting a specified singer or target corpus. However, the solution lies not in proving that the true glottal flow has been uniquely recovered, but in establishing a source generation model that is effective, controllable, and generalizable within the target application domain.

For DSS, I recommend formally defining this research topic as:

**Speaker-Conditioned Glottal Source Modeling**

The initial phase should focus on fitting a single target singer, validating the three-stage progression: Fixed LF → Singer-Specific LF → Conditioned Cycle-to-Cycle and Noise Model. Upon confirming the benefits, the framework can be expanded to multi-speaker configurations.

This approach promises to preserve DSS's interpretable physical vocal tract and authenticated geometry while upgrading the source from a "fixed default pulse" to a "generator capable of adapting to target singers and varying phonation conditions."
