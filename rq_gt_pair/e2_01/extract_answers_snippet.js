// e2_01 answers exporter — paste into the browser console on the OPEN
// g1c_e2_01.html page (static HTML; radio state lives only in the tab).
// Produces e2_01_answers.json per the E2-01 DR schema.
(() => {
  const out = {
    session: "e2_01",
    listener: "001",
    attested: true,
    answered_sheet_sha16: "85E574D664CE8BB4",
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
  a.download = "e2_01_answers.json";
  a.click();
  console.log(JSON.stringify(out));
})();
