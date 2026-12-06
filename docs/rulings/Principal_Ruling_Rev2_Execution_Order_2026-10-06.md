Ruling: The Rev 2 addendum is on the right track, but “external specification gaps,” “actual code defects,” and “architectural contract conflicts” must be handled separately. Completing the audit does not automatically authorize changes to frozen components.
I recommend executing the current decision queue in the following order.
. Immediate action: van coverage gap
This is an actual coverage issue on the identity input chain and should take priority over acoustic parameter optimization.
However, I do not approve directly mapping van to e, nor do I approve directly expanding PHN_DIM=58. These two options risk introducing identity confusion and breaking the frozen interface, respectively.
First, run an independent VAN-01 diagnosis:
Reconstruct the full sample list and context for van from the official OpenCPOP annotations.
Trace the complete mapping of van from the raw pinyin token through both one-hot encoders, the geometry path, and the renderer.
Verify whether van→SP truly occurs silently, and whether van→e actually exists in the current shipped code.
Check whether SP represents true silence, an unknown token, or some other special state.
Verify whether the Stage-2 idx_map is item-for-item consistent with the frozen vocabulary, and confirm whether the actual call path uses this mapping.
Acceptance criteria: Produce a per-token, per-path mapping对照 table that can demonstrate whether the two paths yield identical or different semantic outcomes for each input.
Only then compare the three options:
Add an independent van identity slot and formally assess the interface upgrade impact;
Use a verified corpus-side remapping, while preserving the original labels and traceability;
Use an explicit, auditable fallback strategy, restricted to an approved scope of application.
Corpus-side remapping must not be treated as inherently lossless; it must be proven that it does not systematically merge distinct finals.
. idx_map: perform seam consistency checks first
This is an interface risk independent of van and can be handled in parallel.
Treat the frozen vocabulary as the sole semantic ground truth.
Regenerate the mapping rather than manually editing individual indices.
Verify each token’s name, index, dimensionality, and special-token handling.
Produce a diff report between the old and new mappings.
Require mapping consistency tests to pass before any Stage-2 seam is applied.
Two things must be distinguished here: regenerating the mapping file does not mean approval to change the frozen dimension; a sorting discrepancy also does not necessarily prove that a runtime mismatch has already occurred. The production call path and actual tensor outputs must also be checked.
. Renderer: remain frozen; the acoustic audit only supplies candidate targets
Rev 2’s re-verification of scalar radiation, closure clamping, loss modeling, and the LF variant is valuable, but not every implementation deviation from the canonical model should be automatically classified as a defect requiring repair.
I recommend classifying them into three categories:
表格
下载为表格
导出为图片
Category	Handling
Defects confirmed to affect output correctness	Open a separate DR, quantify impact, and request a minimal fix
Differences from the canonical model that are intentional simplifications	Document the deviation, scope, and verification requirements
Currently only theoretical concerns, lacking internal DSS evidence	Keep OPEN; do not unfreeze
FE-AE-01 has already demonstrated the correct procedure: first identify the actual failure mechanism, then authorize the minimal change, and finally execute regression certification. This process should continue to be followed.
. Vowel chain shift: machine localization and N≥5 panel in parallel
The previously registered directional residual e→a / i→e / o→u should be retained, but the fact that the external audit identified model differences in BW/Q, spectral tilt, etc. does not justify immediately attributing the shift to any one of them.
Machine localization needs to compare full-spectrum differences on both the target and foil sides, and verify whether candidate dimensions actually pull the DSS stimulus closer to the foil. The N≥5 panel should test whether this directional confusion recurs across listeners.
Only after these two lines of evidence converge should a single-variable Freeze Exception be requested.
. Rev 2 documentation acceptance
I recommend defining the final acceptance of this round’s report as the following four items:
Retain the original Rev 1 conclusions; mark Rev 2 additions with an independent version identifier.
Link every external claim to a verifiable source, and specify whether it supports theoretical background, implementation specification, or a concrete defect judgment.
For each code defect, provide the actual shipped-code location, reproduction conditions, and impact path.
Give each pending decision item a clear status, and avoid miswriting audit conclusions as already-approved code changes.
Final execution order:
VAN-01 input-chain tracing + idx_map seam verification → coverage-scheme ruling → necessary minimal fixes and regression → acoustic localization and panel in parallel → unfreeze review
This round does not approve expanding PHN_DIM, modifying the renderer, or adjusting Layer-6 thresholds. First eliminate ambiguity in the identity input chain, then proceed to address the already-measured acoustic residuals.