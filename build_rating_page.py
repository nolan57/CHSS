# -*- coding: utf-8 -*-
"""build_rating_page: generate the offline HTML rating page for a
perceptual-gated listening session.

Reads <session_dir>/session_manifest.json (public part: codes + dimensions
only) and writes <session_dir>/rating_page.html -- a self-contained page
(open via file://, audio files sit in the same directory) where the
listener plays each blind-coded stimulus and rates every dimension 0-100,
then exports response.json for listening_collect.py.

Blinding discipline: the page embeds codes and dimension labels ONLY --
never the session key or any code->config mapping.  Unblinding stays with
session_key.json after judging.

The page autosaves to localStorage (survives accidental reloads mid-
session) and exports exactly the schema listening_collect expects:
  {session_id, listener_id, headphone_model, approx_spl_db,
   ratings: {code: {dim: 0-100}}, ranking: [codes], notes, ...}

Run:  python -X utf8 build_rating_page.py listening_sessions/pressed_axis_p1
      [--no-embed]   reference sibling .wav files instead of embedding

By default the page EMBEDS every stimulus as a base64 data URI: Chromium
browsers block file:// audio subresources inconsistently, and an embedded
page is silent-proof -- it plays from any location with no server.  The
embedded page is deterministic and re-generable, so it stays out of git
(see .gitignore) like the wavs themselves.
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

TEMPLATE = r"""<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>盲听评分 — __SESSION_ID__</title>
<style>
  :root { color-scheme: light dark; }
  * { box-sizing: border-box; }
  body { font-family: system-ui, "Segoe UI", "Microsoft YaHei", sans-serif;
         margin: 0 auto; padding: 16px; max-width: 860px; line-height: 1.5;
         background: light-dark(#fafafa, #141414); color: light-dark(#1a1a1a, #eee); }
  h1 { font-size: 20px; margin: 0 0 4px; }
  h2 { font-size: 16px; margin: 24px 0 8px; }
  .sub { opacity: .75; font-size: 13px; margin: 0 0 16px; }
  .notice { border: 1px solid light-dark(#d0a000, #8a6d00); border-radius: 8px;
            padding: 10px 12px; font-size: 13px; margin: 10px 0;
            background: light-dark(#fff8e1, #262111); }
  .card { border: 1px solid light-dark(#ddd, #333); border-radius: 10px;
          padding: 12px 14px; margin: 14px 0; }
  .card.done { border-color: light-dark(#2e7d32, #4caf50); }
  .code-title { display: flex; align-items: center; gap: 10px; margin: 0 0 8px; }
  .code-badge { font-size: 18px; font-weight: 700; letter-spacing: 1px;
                border: 1px solid currentColor; border-radius: 6px; padding: 0 10px; }
  audio { width: 100%; height: 36px; }
  .dim { display: grid; grid-template-columns: 1fr 44px; gap: 4px 10px;
         align-items: center; margin: 8px 0; }
  .dim label { font-size: 14px; }
  .dim input[type=range] { grid-column: 1 / -1; width: 100%; }
  .dim .val { font-variant-numeric: tabular-nums; text-align: right; font-size: 14px; }
  .untouched { opacity: .55; font-size: 11px; }
  textarea, input[type=text], input[type=number], select {
      width: 100%; font: inherit; padding: 6px 8px; border-radius: 6px;
      border: 1px solid light-dark(#ccc, #444);
      background: light-dark(#fff, #1e1e1e); color: inherit; }
  .meta { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
          gap: 10px; margin: 8px 0; }
  .meta label { font-size: 13px; display: block; margin-bottom: 4px; }
  .rankrow { display: flex; align-items: center; gap: 8px; margin: 6px 0; }
  .rankrow .code-badge { font-size: 14px; padding: 0 8px; }
  .rankrow select { width: 90px; }
  .rankrow .rankname { font-size: 12px; opacity: .7; }
  .sticky { position: sticky; top: 0; z-index: 5; padding: 8px 12px; margin: 0 -16px 12px;
            background: light-dark(#fafafaee, #141414ee); backdrop-filter: blur(4px);
            border-bottom: 1px solid light-dark(#ddd, #333); display: flex;
            justify-content: space-between; align-items: center; gap: 10px; }
  button { font: inherit; padding: 8px 14px; border-radius: 8px; cursor: pointer;
           border: 1px solid light-dark(#bbb, #555);
           background: light-dark(#fff, #2a2a2a); color: inherit; }
  button.primary { background: light-dark(#1a5fb4, #4a90d9); color: #fff;
                   border-color: transparent; font-weight: 600; }
  button:disabled { opacity: .5; cursor: not-allowed; }
  #status { font-size: 13px; }
  pre { background: light-dark(#f2f2f2, #1c1c1c); padding: 10px; border-radius: 8px;
        font-size: 11px; overflow: auto; max-height: 220px; }
  .err { color: light-dark(#b3261e, #ff8a80); font-size: 13px; }
  footer { opacity: .7; font-size: 12px; margin: 24px 0 8px; }
</style>
</head>
<body>
<div class="sticky">
  <div id="status">已评 0 / __TOTAL__</div>
  <div>
    <button type="button" id="btn-clear">清除本机缓存</button>
    <button type="button" id="btn-export" class="primary">导出 response.json</button>
  </div>
</div>

<h1>盲听评分 — __SESSION_ID__</h1>
<p class="sub">__TITLE__</p>

<div class="notice"><b>协议规则：</b>每维度 0–100 连续评分（0=最差，50=中性，100=最好）。
条目顺序已随机化，其中混有<b>隐藏参考</b>与<b>重复项</b>——不要试图猜测；
逐条听完再打分，避免边听边改前面的分数。
全部填完后才允许打开 <code>session_key.json</code> 对码。</div>
<div class="notice">本页仅保存在<b>本机浏览器缓存</b>（自动保存，刷新不丢）；
打完后点右上角<b>导出 response.json</b>，把下载的文件放进本会话目录即可。</div>

<h2>播放条件（记录，spec 4.1）</h2>
<div class="meta">
  <div><label for="listener">听者 ID</label><input type="text" id="listener" placeholder="如 owner-001"></div>
  <div><label for="phones">耳机型号</label><input type="text" id="phones" placeholder="必填"></div>
  <div><label for="spl">大约听音声级 (dB SPL)</label><input type="number" id="spl" min="40" max="100" placeholder="必填"></div>
</div>

<h2>逐项评分</h2>
<div id="cards"></div>

<h2>偏好排序（1 = 最偏好；每行选一个名次，不可重复）</h2>
<div id="ranks"></div>

<h2>总体备注 / 伪影记录</h2>
<textarea id="global-notes" rows="3" placeholder="压喉、气泡音、clicks、字音变形、截尾……逐条记码"></textarea>

<h2>导出</h2>
<div>
  <button type="button" id="btn-export2" class="primary">导出 response.json</button>
  <button type="button" id="btn-copy">复制 JSON 到剪贴板</button>
</div>
<div id="export-msg" aria-live="polite" style="margin-top:8px"></div>
<pre id="json-preview" hidden></pre>

<footer>
  协议 __PROTOCOL__ · LUFS 目标 __LUFS__ dB（__LUFS_STATUS__）· 会话 __SESSION_ID__ ·
  页面只含盲码，对码只走 session_key.json（评分完成前勿开）。
</footer>

<script>
"use strict";
const SESSION = __DATA_JSON__;
const AUDIO_URIS = __AUDIO_JSON__;
const TOTAL = SESSION.codes.length * SESSION.dims.length;
const LS_KEY = "pg_rating_" + SESSION.session_id;
const state = { ratings: {}, untouched: {}, ranks: {}, notes: {}, meta: {} };
SESSION.codes.forEach(c => {
  state.ratings[c] = {}; state.untouched[c] = {};
  SESSION.dims.forEach(d => { state.ratings[c][d.key] = 50; state.untouched[c][d.key] = true; });
});

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}
function save() {
  try { localStorage.setItem(LS_KEY, JSON.stringify(state)); } catch (e) {}
}
function restore() {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (!raw) return false;
    const saved = JSON.parse(raw);
    if (!saved || !saved.ratings) return false;
    SESSION.codes.forEach(c => SESSION.dims.forEach(d => {
      const v = saved.ratings[c] && saved.ratings[c][d.key];
      if (typeof v === "number") state.ratings[c][d.key] = v;
    }));
    state.untouched = saved.untouched || state.untouched;
    state.ranks = saved.ranks || {};
    state.notes = saved.notes || {};
    state.meta = saved.meta || {};
    return true;
  } catch (e) { return false; }
}
function countFilled() {
  let n = 0;
  SESSION.codes.forEach(c => SESSION.dims.forEach(d => {
    const v = state.ratings[c][d.key];
    if (typeof v === "number" && v >= 0 && v <= 100) n += 1;
  }));
  return n;
}
function countTouched() {
  let n = 0;
  SESSION.codes.forEach(c => SESSION.dims.forEach(d => {
    if (!state.untouched[c][d.key]) n += 1;
  }));
  return n;
}
function updateStatus() {
  document.getElementById("status").textContent =
      "已动 " + countTouched() + " / " + TOTAL +
      " 项（未动项按默认 50 计）";
  SESSION.codes.forEach(c => {
    const card = document.getElementById("card-" + c);
    if (card) card.classList.toggle("done",
      SESSION.dims.every(d => !state.untouched[c][d.key]));
  });
}
function buildCards() {
  const root = document.getElementById("cards");
  SESSION.codes.forEach(code => {
    const card = el("fieldset", "card");
    card.id = "card-" + code;
    const t = el("div", "code-title");
    t.appendChild(el("span", "code-badge", code));
    const audio = document.createElement("audio");
    audio.controls = true;
    audio.preload = AUDIO_URIS[code] ? "auto" : "none";
    audio.src = AUDIO_URIS[code] || (code + ".wav");
    t.appendChild(audio);
    card.appendChild(t);
    SESSION.dims.forEach(d => {
      const row = el("div", "dim");
      const lab = el("label", null, d.label);
      lab.htmlFor = "r-" + code + "-" + d.key;
      row.appendChild(lab);
      const val = el("span", "val tabular-nums",
                     String(state.ratings[code][d.key]));
      val.id = "v-" + code + "-" + d.key;
      row.appendChild(val);
      const r = document.createElement("input");
      r.type = "range"; r.min = "0"; r.max = "100"; r.step = "1";
      r.value = String(state.ratings[code][d.key]);
      r.id = "r-" + code + "-" + d.key;
      r.addEventListener("input", () => {
        state.ratings[code][d.key] = Number(r.value);
        state.untouched[code][d.key] = false;
        val.textContent = r.value;
        const hint = document.getElementById("h-" + code + "-" + d.key);
        if (hint) hint.hidden = true;
        save(); updateStatus();
      });
      row.appendChild(r);
      if (state.untouched[code][d.key]) {
        const hint = el("div", "untouched", "默认 50（未动）— 若非中性请调整");
        hint.id = "h-" + code + "-" + d.key;
        hint.style.gridColumn = "1 / -1";
        row.appendChild(hint);
      }
      card.appendChild(row);
    });
    const note = document.createElement("textarea");
    note.rows = "1"; note.placeholder = "本条备注（伪影/位置…）";
    note.value = state.notes[code] || "";
    note.addEventListener("input", () => { state.notes[code] = note.value; save(); });
    card.appendChild(note);
    root.appendChild(card);
  });
}
function buildRanks() {
  const root = document.getElementById("ranks");
  SESSION.codes.forEach(code => {
    const row = el("div", "rankrow");
    row.appendChild(el("span", "code-badge", code));
    const sel = document.createElement("select");
    sel.id = "rank-" + code;
    sel.appendChild(el("option", null, "—"));
    for (let i = 1; i <= SESSION.codes.length; i++) {
      const o = el("option", null, String(i));
      o.value = String(i);
      sel.appendChild(o);
    }
    if (state.ranks[code]) sel.value = state.ranks[code];
    sel.addEventListener("change", () => {
      if (sel.value === "—") { delete state.ranks[code]; }
      else {
        SESSION.codes.forEach(o => {
          if (o !== code && state.ranks[o] === sel.value) delete state.ranks[o];
        });
        state.ranks[code] = sel.value;
      }
      SESSION.codes.forEach(o => {
        const s = document.getElementById("rank-" + o);
        if (s) s.value = state.ranks[o] || "—";
      });
      save();
    });
    row.appendChild(sel);
        root.appendChild(row);
  });
}
function rankingList() {
  const inv = Object.entries(state.ranks).map(([c, r]) => [Number(r), c]);
  inv.sort((a, b) => a[0] - b[0]);
  return inv.map(x => x[1]);
}
function buildPayload() {
  const payload = {
    session_id: SESSION.session_id,
    listener_id: state.meta.listener || null,
    headphone_model: state.meta.phones || null,
    approx_spl_db: (state.meta.spl === undefined || state.meta.spl === "")
      ? null : Number(state.meta.spl),
    ratings: JSON.parse(JSON.stringify(state.ratings)),
    ranking: rankingList(),
    notes: document.getElementById("global-notes").value || null,
    notes_per_code: state.notes,
    exported_at: new Date().toISOString(),
    scale: "continuous 0-100 per dimension (50 = neutral)"
  };
  return payload;
}
function doExport() {
  const msg = document.getElementById("export-msg");
  const n = countFilled();
  const untouched = [];
  SESSION.codes.forEach(c => SESSION.dims.forEach(d => {
    if (state.untouched[c][d.key]) untouched.push(c + "/" + d.key);
  }));
  if (n < TOTAL) {
    msg.textContent = "还有 " + (TOTAL - n) + " 项未评（计数器只认数值存在；" +
      "若刻意保留 50 请直接导出）。";
  } else if (untouched.length) {
    msg.textContent = "全部已评；其中 " + untouched.length +
      " 个滑杆保持默认 50 未动（如非刻意中性请回看）。";
  } else {
    msg.textContent = "全部 " + TOTAL + " 项已评，可以导出。";
  }
  const payload = buildPayload();
  const text = JSON.stringify(payload, null, 1);
  const pre = document.getElementById("json-preview");
  pre.textContent = text; pre.hidden = false;
  const blob = new Blob([text], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "response.json";
  document.body.appendChild(a); a.click(); a.remove();
}
document.getElementById("btn-export").addEventListener("click", doExport);
document.getElementById("btn-export2").addEventListener("click", doExport);
document.getElementById("btn-copy").addEventListener("click", () => {
  const text = JSON.stringify(buildPayload(), null, 1);
  const msg = document.getElementById("export-msg");
  function fallback() {
    const ta = document.createElement("textarea");
    ta.value = text; document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); msg.textContent = "已复制到剪贴板。"; }
    catch (e) { msg.textContent = "复制失败，请手动从预览框复制。"; }
    ta.remove();
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(
      () => { msg.textContent = "已复制到剪贴板。"; }, fallback);
  } else { fallback(); }
});
document.getElementById("btn-clear").addEventListener("click", () => {
  if (!confirm("清除本页在本机的全部评分缓存？（不影响已导出的文件）")) return;
  try { localStorage.removeItem(LS_KEY); } catch (e) {}
  location.reload();
});
["listener", "phones", "spl"].forEach(id => {
  const input = document.getElementById(id);
  const restored = restore();
  if (restored && state.meta[id]) input.value = state.meta[id];
  input.addEventListener("input", () => {
    state.meta[id] = input.value; save();
  });
});
const restoredFlag = restore();
buildCards(); buildRanks();
if (restoredFlag) {
  const banner = el("div", "notice",
    "已从本机缓存恢复未提交的评分（自动保存）。如非本人操作请点右上角“清除本机缓存”。");
  document.body.insertBefore(banner, document.body.children[1]);
}
document.getElementById("global-notes").addEventListener("input", save);
updateStatus();
</script>
</body>
</html>
"""


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--no-embed"]
    if len(args) != 1:
        print(__doc__)
        return 2
    session_dir = Path(args[0])
    embed = "--no-embed" not in sys.argv
    manifest = json.loads(
        (session_dir / "session_manifest.json").read_text(encoding="utf-8"))
    data = {
        "session_id": manifest["session_id"],
        "codes": manifest["codes"],
        "dims": manifest["dimensions"],
        "protocol": manifest["protocol_version"],
        "lufs": manifest["lufs_target"],
        "lufs_status": manifest["lufs_target_status"],
        "title": manifest.get("title", ""),
    }
    html = (TEMPLATE
            .replace("__SESSION_ID__", manifest["session_id"])
            .replace("__TITLE__", str(manifest.get("title", "")))
            .replace("__TOTAL__", str(len(manifest["codes"]) * len(manifest["dimensions"])))
            .replace("__PROTOCOL__", manifest["protocol_version"])
            .replace("__LUFS__", str(manifest["lufs_target"]))
            .replace("__LUFS_STATUS__", manifest["lufs_target_status"])
            .replace("__DATA_JSON__", json.dumps(data, ensure_ascii=False)))
    if embed:
        uris = {}
        for code in manifest["codes"]:
            wav = session_dir / f"{code}.wav"
            uri = "data:audio/wav;base64," + base64.b64encode(
                wav.read_bytes()).decode("ascii")
            uris[code] = uri
        html = html.replace(
            "__AUDIO_JSON__",
            json.dumps(uris, ensure_ascii=False))
    else:
        html = html.replace("__AUDIO_JSON__", "{}")
    out = session_dir / "rating_page.html"
    Path(out).write_text(html, encoding="utf-8")
    # blinding guard: the page must never carry config-revealing names
    # (checked on the final html; base64 of our wavs cannot contain the
    # underscore-bearing tokens, and letter-tokens are re-scanned too)
    for bad in ("render_p", "legacy", "tefix", "p1_", "p2_", "p3_", "p4_"):
        if bad in html:
            raise SystemExit(f"BLINDING VIOLATION: page contains {bad!r}")
    print(f"wrote {out} ({len(html)} bytes, "
          f"{len(manifest['codes'])} codes x {len(manifest['dimensions'])} dims)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
