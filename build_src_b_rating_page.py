# -*- coding: utf-8 -*-
"""Build the self-contained SRC-B S1.13 rating page (owner listening).

Reads listening_sessions/src_b_s1_13/session_manifest.json, embeds every A/B
wav as a base64 data URI (Chromium is inconsistent with file:// audio
subresources), and writes rating_page.html. The page embeds codes/item ids and
dimension labels only -- never the arm mapping (that stays in
session_key_DO_NOT_PEEK.json).

Run:  python -X utf8 build_src_b_rating_page.py
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

SESSION = Path("listening_sessions/src_b_s1_13")


def b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def main() -> int:
    manifest = json.loads((SESSION / "session_manifest.json").read_text(encoding="utf-8"))
    cards, items = [], []
    for row in manifest["items"]:
        iid = row["item_id"]
        a = b64(SESSION / row["files"]["A"])
        b = b64(SESSION / row["files"]["B"])
        items.append((iid, row["group"], row["duration_s"]))
        cards.append(f"""
<section class="item" data-item="{iid}" data-group="{row['group']}" data-dur="{row['duration_s']}">
  <h2>{iid}</h2>
  <div class="meta">{row['group']} · {row['duration_s']}s · A/B 顺序已盲化</div>
  <div class="grid">
    <div>
      <div class="row"><strong>A</strong><button data-play="A">▶ 播放 A</button></div>
      <audio controls preload="none" src="data:audio/wav;base64,{a}"></audio>
    </div>
    <div>
      <div class="row"><strong>B</strong><button data-play="B">▶ 播放 B</button></div>
      <audio controls preload="none" src="data:audio/wav;base64,{b}"></audio>
    </div>
  </div>
  <div class="grid" style="margin-top:10px">
    <div>
      {rate_row("可懂度 A", "intelligibility_A")}
      {rate_row("可懂度 B", "intelligibility_B")}
    </div>
    <div>
      {rate_row("自然度 A", "naturalness_A")}
      {rate_row("自然度 B", "naturalness_B")}
    </div>
    <div>
      {rate_row("好听 A", "pleasantness_A")}
      {rate_row("好听 B", "pleasantness_B")}
    </div>
    <div>
      <div class="rate"><label>偏好</label>
        <button data-pref="A">A 更好</button>
        <button data-pref="B">B 更好</button>
        <button data-pref="same">一样</button>
        <button data-pref="unclear">听不出</button>
      </div>
      <textarea placeholder="备注（可懂度/自然度/好听度理由、伪影）" data-note></textarea>
    </div>
  </div>
</section>""")

    html = TEMPLATE.replace("__CARDS__", "\n".join(cards))
    html = html.replace("__SESSION__", manifest["session_id"])
    html = html.replace("__SEED__", str(manifest["seed"]))
    html = html.replace("__N__", str(manifest["n_items"]))
    Path(SESSION / "rating_page.html").write_text(html, encoding="utf-8")
    print(f"wrote {SESSION / 'rating_page.html'} ({len(items)} items, audio embedded)")
    return 0


def rate_row(label: str, key: str) -> str:
    return (f'<div class="rate"><label>{label}</label>'
            f'<input type="range" min="0" max="100" step="1" value="50" data-rate="{key}">'
            f'<input type="number" min="0" max="100" step="1" value="50" data-rate="{key}">'
            f'</div>')


TEMPLATE = r"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SRC-B S1.13 · Owner A/B 听测</title>
<style>
  :root { color-scheme: dark; }
  body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0; background: #14161a; color: #e8eaed; }
  header { padding: 16px 20px; background: #1c1f24; border-bottom: 1px solid #2a2f36; position: sticky; top: 0; z-index: 2; }
  h1 { font-size: 18px; margin: 0 0 6px; }
  .sub { color: #9aa0a6; font-size: 13px; line-height: 1.5; }
  main { padding: 16px 20px 100px; max-width: 980px; }
  .item { border: 1px solid #2a2f36; border-radius: 10px; padding: 14px 16px; margin: 14px 0; background: #1a1d22; }
  .item h2 { font-size: 15px; margin: 0 0 4px; }
  .meta { color: #9aa0a6; font-size: 12px; margin-bottom: 10px; }
  .row { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; margin: 8px 0; }
  button { background: #2d333b; color: #e8eaed; border: 1px solid #3a414a; border-radius: 8px; padding: 8px 14px; cursor: pointer; font-size: 14px; }
  button:hover { background: #3a414a; }
  button.primary { background: #2f6fed; border-color: #2f6fed; }
  button.primary:hover { background: #3b7bf5; }
  button.sel { background: #1f4ea8; border-color: #2f6fed; }
  audio { width: 100%; margin-top: 6px; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  @media (max-width: 700px) { .grid { grid-template-columns: 1fr; } }
  .rate { display: flex; gap: 8px; align-items: center; margin: 4px 0; }
  .rate label { width: 84px; color: #c7cbd1; font-size: 13px; }
  input[type=range] { flex: 1; }
  input[type=number] { width: 64px; background: #14161a; color: #e8eaed; border: 1px solid #3a414a; border-radius: 6px; padding: 4px 6px; }
  textarea { width: 100%; min-height: 46px; background: #14161a; color: #e8eaed; border: 1px solid #3a414a; border-radius: 8px; padding: 8px; font-family: inherit; margin-top: 6px; box-sizing: border-box; }
  .verdict { position: fixed; bottom: 0; left: 0; right: 0; background: #1c1f24; border-top: 1px solid #2a2f36; padding: 10px 20px; display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  .verdict .grow { flex: 1; }
  code { background: #11141a; padding: 1px 5px; border-radius: 4px; }
</style>
</head>
<body>
<header>
  <h1>SRC-B S1.13 · Owner A/B 听测</h1>
  <div class="sub">
    盲测：A/B 顺序逐条随机（seed __SEED__），key 在 <code>session_key_DO_NOT_PEEK.json</code>，全部填完再看。<br>
    重点听 7 条 Phase-B 序列（1.47 s，有完整力度包络）；单音节锚点 0.31 s，差异预期很小。可反复听。<br>
    <b>level</b> = 本次播放电平是否与标定/声明一致（S1.1b 未标定 → 选 <code>not matched</code>；不影响裁决效力，只作 caveat）。
  </div>
</header>
<main>__CARDS__</main>
<div class="verdict">
  <div class="grow">
    <div class="row" style="margin:0">
      <strong>总裁决</strong>
      <button data-v="ACCEPT">ACCEPT</button>
      <button data-v="REJECT">REJECT</button>
      <button data-v="UNDECIDED">UNDECIDED</button>
      <span style="color:#9aa0a6">|</span>
      <button data-l="matched">level: matched</button>
      <button data-l="not matched">level: not matched</button>
    </div>
  </div>
  <button class="primary" id="export">导出 response.json</button>
</div>
<script>
const SESSION = "__SESSION__";
const state = {};
document.querySelectorAll(".item").forEach(el => {
  const id = el.dataset.item;
  state[id] = {
    intelligibility_A: null, intelligibility_B: null,
    naturalness_A: null, naturalness_B: null,
    pleasantness_A: null, pleasantness_B: null,
    preference: null, note: ""
  };
  el.querySelectorAll("[data-play]").forEach(btn => {
    btn.onclick = () => {
      const which = btn.dataset.play;
      const audio = el.querySelectorAll("audio")[which === "A" ? 0 : 1];
      el.querySelectorAll("audio").forEach(a => { if (a !== audio) { a.pause(); a.currentTime = 0; } });
      audio.currentTime = 0;
      audio.play();
    };
  });
  el.querySelectorAll("[data-pref]").forEach(btn => {
    btn.onclick = () => {
      state[id].preference = btn.dataset.pref;
      el.querySelectorAll("[data-pref]").forEach(b => b.classList.remove("sel"));
      btn.classList.add("sel");
    };
  });
  el.querySelector("[data-note]").oninput = e => { state[id].note = e.target.value; };
  el.querySelectorAll("[data-rate]").forEach(inp => {
    const key = inp.dataset.rate;
    inp.oninput = () => {
      const v = Number(inp.value);
      state[id][key] = v;
      el.querySelectorAll(`[data-rate="${key}"]`).forEach(o => { o.value = v; });
    };
  });
});
let overallVerdict = null, overallLevel = null;
document.querySelectorAll("[data-v]").forEach(btn => {
  btn.onclick = () => {
    overallVerdict = btn.dataset.v;
    document.querySelectorAll("[data-v]").forEach(b => b.classList.remove("sel"));
    btn.classList.add("sel");
  };
});
document.querySelectorAll("[data-l]").forEach(btn => {
  btn.onclick = () => {
    overallLevel = btn.dataset.l;
    document.querySelectorAll("[data-l]").forEach(b => b.classList.remove("sel"));
    btn.classList.add("sel");
  };
});
document.getElementById("export").onclick = () => {
  const response = {
    session_id: SESSION,
    listener_id: "owner",
    date_utc: new Date().toISOString(),
    playback: { device: null, volume_note: null },
    per_item: state,
    overall_verdict: overallVerdict,
    overall_level: overallLevel,
    inverted_signal_gates_ack: [],
    overall_note: null
  };
  const blob = new Blob([JSON.stringify(response, null, 2)], {type: "application/json"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "response.json";
  a.click();
  URL.revokeObjectURL(a.href);
};
</script>
</body>
</html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
