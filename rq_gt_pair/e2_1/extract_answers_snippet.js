// e2_1 answers exporter — paste into the browser console on the OPEN
// g1c_e2_1.html page (static HTML; radio state lives only in the tab).
// Per the E2-1 DR s14 evidence schema (listener field set per session).
(() => {
  const out = {
    session: "e2_1",
    listener: "001",
    attested: true,
    answered_sheet_sha16: "5276F09CF12A7402",
    timestamp_utc: new Date().toISOString(),
    answers: [],
  };
  document.querySelectorAll("fieldset").forEach((b) => {
    const tid = b.id;
    const kind = b.getAttribute("data-block") === "R" ? "R" : "X";
    const name = (kind === "R" ? "r_" : "x_") + tid;
    const sel = b.querySelector('input[name="' + name + '"]:checked');
    out.answers.push({
      trial_id: tid,
      kind: kind,
      choice: sel ? sel.value : null,
    });
  });
  const blob = new Blob([JSON.stringify(out, null, 1)],
                        { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "e2_1_answers.json";
  a.click();
})();
