# -*- coding: utf-8 -*-
"""player_server.py - the smallest playable surface for the DSS render stack.

One local HTML page, one text box, one play button. It renders a phrase with
the canonical Cantonese sentence path (render_sentence_runtime) in a
subprocess and serves the wav back. Rendering is offline (~10-20 s per short
phrase on CPU); the page shows progress instead of pretending to be real time.

  python -X utf8 tools/player_server.py [--port 8765] [--open]
  -> http://127.0.0.1:8765/

Input is Jyutping limited to the demo inventory (tools/jyutping.py prints it).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from jyutping import INVENTORY, parse_text  # noqa: E402

OUT_DIR = os.path.join(ROOT, "tools", "player_out")
EXAMPLE = "ma1 nei5 hou2"
LOCK = threading.Lock()

PAGE = """<!doctype html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DSS Player</title>
<style>
:root{--bg:#0b0f14;--fg:#dfe7ef;--dim:#7d8b99;--line:#1e2a36;--accent:#5ad2b2}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;display:flex;
min-height:100vh;align-items:center;justify-content:center}
main{width:min(760px,92vw);padding:32px}
h1{font-size:18px;font-weight:600;letter-spacing:.04em;margin:0 0 6px}
p.sub{color:var(--dim);margin:0 0 24px;font-size:13px}
textarea{width:100%;height:84px;background:#0e141b;color:var(--fg);
border:1px solid var(--line);border-radius:8px;padding:12px;font:inherit;resize:vertical}
.row{display:flex;gap:10px;margin-top:12px;flex-wrap:wrap;align-items:center}
button{background:var(--accent);color:#062019;border:0;border-radius:8px;
padding:10px 18px;font:inherit;font-weight:600;cursor:pointer}
button.ghost{background:transparent;color:var(--dim);border:1px solid var(--line);font-weight:400}
button:disabled{opacity:.45;cursor:wait}
audio{width:100%;margin-top:18px}
#status{color:var(--dim);font-size:13px;margin-top:14px;min-height:20px;white-space:pre-wrap}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.chip{font-size:12px;color:var(--dim);border:1px solid var(--line);border-radius:999px;
padding:4px 10px;cursor:pointer}.chip:hover{color:var(--fg);border-color:var(--accent)}
small{color:var(--dim)}
</style></head><body><main>
<h1>DSS PLAYER</h1>
<p class="sub">粤拼示例 &middot; 物理渲染链（yueding/012 constraint render + KL44）&middot; 离线渲染约 10-20 秒</p>
<textarea id="text" spellcheck="false">__EXAMPLE__</textarea>
<div class="chips" id="chips"></div>
<div class="row">
  <button id="go">渲染并播放</button>
  <button class="ghost" id="stop">停止</button>
  <label><small>基频</small> <input id="f0" type="number" value="340" min="120" max="700" step="10" style="width:70px;background:#0e141b;color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:6px"></label>
</div>
<audio id="audio" controls></audio>
<div id="status"></div>
<p style="margin-top:26px"><small id="inv"></small></p>
</main><script>
const $=s=>document.querySelector(s);
const examples=["ma1 nei5 hou2","dei6 wui4 gei2 si4","ngo5 ji1 ma1"];
const chips=$("#chips");
for(const e of examples){const b=document.createElement("span");b.className="chip";
b.textContent=e;b.onclick=()=>{$("#text").value=e};chips.appendChild(b)}
$("#stop").onclick=()=>{$("#audio").pause()};
$("#go").onclick=async()=>{
  const text=$("#text").value.trim(), f0=Number($("#f0").value)||340;
  if(!text)return;
  $("#go").disabled=true;$("#status").textContent="正在渲染 "+text+" …（CPU，约 10-20 秒）";
  try{
    const r=await fetch("/api/render",{method:"POST",headers:{"content-type":"application/json"},
      body:JSON.stringify({text,base_f0:f0})});
    const d=await r.json();
    if(!r.ok)throw new Error(d.error||("HTTP "+r.status));
    $("#status").textContent="完成 · "+d.seconds+" s · "+d.syllables.join(" ") ;
    $("#audio").src=d.url+"?v="+d.sha.slice(0,8);
    await $("#audio").play();
  }catch(e){$("#status").textContent="失败："+e.message}
  finally{$("#go").disabled=false}
};
fetch("/api/health").then(r=>r.json()).then(d=>{$("#inv").textContent="inventory: "+d.inventory});
</script></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "DSSPlayer/1.0"

    def log_message(self, fmt, *a):
        sys.stderr.write("[player] " + (fmt % a) + "\n")

    def _send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.replace("__EXAMPLE__", EXAMPLE), "text/html; charset=utf-8")
        elif self.path == "/api/health":
            self._send(200, json.dumps({"ok": True, "inventory": INVENTORY}))
        elif self.path.startswith("/audio/"):
            name = self.path.split("?", 1)[0][len("/audio/"):]
            if not re.fullmatch(r"[0-9a-f]{16,64}\.wav", name):
                self._send(400, json.dumps({"error": "bad name"}))
                return
            p = os.path.join(OUT_DIR, name)
            if not os.path.exists(p):
                self._send(404, json.dumps({"error": "not found"}))
                return
            self._send(200, open(p, "rb").read(), "audio/wav")
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if self.path != "/api/render":
            self._send(404, json.dumps({"error": "not found"}))
            return
        try:
            n = int(self.headers.get("content-length", "0"))
            req = json.loads(self.rfile.read(n) or b"{}")
            text = str(req.get("text", "")).strip()
            f0 = float(req.get("base_f0", 340.0))
            if not (80.0 <= f0 <= 1000.0):
                raise ValueError("base_f0 must be in 80..1000")
            spec = parse_text(text)
        except Exception as e:
            self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False))
            return

        key = hashlib.sha256(json.dumps({"spec": spec, "f0": f0}, sort_keys=True).encode()).hexdigest()
        name = key[:24] + ".wav"
        path = os.path.join(OUT_DIR, name)
        os.makedirs(OUT_DIR, exist_ok=True)
        with LOCK:
            if not os.path.exists(path):
                cmd = [sys.executable, "-X", "utf8",
                       os.path.join(ROOT, "tools", "player_render.py"),
                       "--spec", json.dumps(spec, ensure_ascii=False),
                       "--out", path, "--base-f0", str(f0)]
                r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
                if r.returncode != 0 or not os.path.exists(path):
                    self._send(500, json.dumps(
                        {"error": "render failed", "detail": (r.stderr or r.stdout)[-500:]},
                        ensure_ascii=False))
                    return
        self._send(200, json.dumps({
            "ok": True,
            "url": "/audio/" + name,
            "sha": key,
            "syllables": [t for t in text.split()],
            "seconds": round(os.path.getsize(path) / (44100 * 2), 3),
        }, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--open", action="store_true")
    args = ap.parse_args()
    url = "http://127.0.0.1:%d/" % args.port
    if args.open:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    print("DSS player ->", url)
    print("inventory:", INVENTORY)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
