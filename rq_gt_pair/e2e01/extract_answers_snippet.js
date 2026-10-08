// e2e01 answers exporter — paste into the browser console on the OPEN
// g1c_e2e01.html page (the sheet is static HTML; radio state lives only in
// the tab). Produces e2e01_answers.json per the registered schema.
// Sheet provenance: sha16 CE804EC902B73430 (the labeled A2.4 sheet).
(() => {
  const out = {
    session: "e2e01",
    listener: "001",
    attested: true,
    answered_sheet_sha16: "CE804EC902B73430",
    timestamp_utc: new Date().toISOString(),
    answers: [],
  };
  document.querySelectorAll("fieldset").forEach((b) => {
    const tid = b.id;
    const kind = b.getAttribute("data-kind");
    const g = (n) => b.querySelector('input[name="' + n + '"]:checked');
    if (kind === "pair") {
      const q1 = g("q1_" + tid);
      const qa = g("q2_a_" + tid);
      const qb = g("q2_b_" + tid);
      out.answers.push({
        trial_id: tid, kind: "primary",
        q1: q1 ? q1.value : null,
        q2_a: qa ? parseInt(qa.value, 10) : null,
        q2_b: qb ? parseInt(qb.value, 10) : null,
      });
    } else {
      const q2 = g("q2_" + tid);
      out.answers.push({
        trial_id: tid, kind: "bridge",
        q2: q2 ? parseInt(q2.value, 10) : null,
      });
    }
  });
  const blob = new Blob([JSON.stringify(out, null, 1)],
                        { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "e2e01_answers.json";
  a.click();
  console.log(JSON.stringify(out));
})();
