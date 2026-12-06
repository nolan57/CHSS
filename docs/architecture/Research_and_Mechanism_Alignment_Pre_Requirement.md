# Research and Mechanism Alignment Pre-Requirement (Mandatory)

## 5.1 Total Principle

Before initiating any new phase, new experiment, or new fix proposal, a **Research Audit** must be completed to confirm whether third-party literature / mechanisms / principles can predetermine the cause or technical solution. Where mechanisms already yield definitive conclusions, **no redundant experimentation is permitted**; where mature solutions already exist in prior work, **adaptation on top of prior art is prioritized** over development from scratch.

---

## 5.2 Three-Layer Alignment in Research Audit

### Layer 1: Mechanism Principle Alignment

- Confirm whether the phenomenon in question has already been settled in acoustics / perception / signal processing theory (e.g., source-filter theory, nonlinear source-filter coupling, spectral transitions and landmark perception, etc.)
- Where mechanisms can already determine causal direction (e.g., "F2 peak position is determined by the vocal tract, independent of source spectrum"), that conclusion is **directly adopted as a preregistration premise**, and no experiment is conducted to "verify" it
- The experimental objective is narrowed from "verify the mechanism" to "quantify the specific deviation of this system under that mechanism"

### Layer 2: Literature Solution Alignment

- Search third-party literature for mature solutions to equivalent problems (e.g., de Krom 1993 on bandwidth vs. source slope differentiation, ASR dependency on consonant onsets, etc.)
- Where a literature solution is transferable, **adaptation is prioritized over reinvention**; where the decision is made not to adopt, the rationale must be documented in the DR
- No experiment may be initiated without awareness of relevant literature

### Layer 3: Engineering Implementation Alignment

- Confirm whether the system implementation is consistent with mechanism principles (e.g., whether the waveguide inadvertently introduces source-filter coupling, whether dimension conversions are correct)
- Engineering bugs (e.g., the seq_bank dB-to-linear conversion error) do not constitute "mechanism unknown"; they are **implementation deviations from mechanism** and must be caught via dimension audits and unit tests before experiment execution

---

## 5.3 Conditions for Experiment Exemption

Any of the following conditions permits **skipping experimentation and directly adopting the conclusion as a DR premise**:

1. The conclusion is a foundational theory in acoustics / perception (e.g., source-filter separation principle)
2. The conclusion is consistently reported in >= 2 peer-reviewed publications, and the experimental conditions are analogous to this system
3. The conclusion can be directly proven via mathematical derivation or signal-flow analysis (e.g., the F2 peak positions of FLAT and CAL must necessarily be identical)

**The following cases still require experimentation**:

- The need to **quantify** this system's specific deviation values (e.g., H2/H1 mismatch of +21 to +28 dB)
- The need to **falsify** pseudo-artifacts from this system's historical instruments/implementations (e.g., the 906 Hz anchor)
- The need to **exclude** erroneous readings caused by engineering bugs
- Contradictory conclusions in the literature that require arbitration under this system's conditions

---

## 5.4 Research Audit Deliverables

Before each new phase begins, the DR must include a new **Section X.Y Research Audit** subsection containing:

| Item | Content |
|:--|:--|
| Mechanism Principles | List the core theories supporting or refuting the hypothesis, with citations |
| Literature Solutions | List transferable third-party solutions, with citations |
| Conclusions Determinable in Advance | Explicitly state which conclusions require no experimental validation |
| Questions Still Requiring Experimental Quantification | Explicitly define the boundary of experimentation's independent value |
| Engineering Implementation Risk Points | List items requiring dimension audits / unit tests |

**No phase may proceed to experiment execution without an attached Research Audit.**

---

## 5.5 Retroactive Application

This principle takes effect from v2.2 and is **retroactively applied to existing DR-2 sections**:

- **Section 6.4 Root-Cause Labels**: Supplement citations to de Krom (1993) and source-filter theory; when requalifying the "906 collapse" as "F2-region saliency deficit," explicitly annotate the mechanistic basis
- **Section 6.10 Ablation Gate**: Supplement perception literature citations on "word-level intelligibility dependency on consonant onsets," explaining why the P2 failure was mechanistically expected
- **Subsequent Bandwidth Diagnostic**: First consult literature to confirm the bandwidth-to-harmonics influence range, then decide whether to run the experiment

---

## Execution Guidance

1. **Integrate this section directly into v2.2** as the methodological cornerstone of DR-2
2. **Synchronously update the README decision log**, registering this principle as a "project-level development discipline"
3. **Before initiating any subsequent new phase** (B7 bandwidth diagnostic, trained v1 evaluation, etc.), first write a Research Audit subsection and obtain approval before execution
